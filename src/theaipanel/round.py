"""Bir tur: paralel hakemler → alıntı doğrulama → editör → editor.md + decisions.yaml."""
from __future__ import annotations

import concurrent.futures
import contextvars
import datetime
import hashlib
import json
import pathlib
import random
import re
import shutil
import string
import time

from .adapters import call_with_retry, make_adapter
from .adapters.base import kesilince_durdur
from .brief import brief_path, word_limit_for_round
from .config import find_rubric
from .dil import _, istem
from . import gunluk
from .gitops import commit_path
from .jsonx import load_schema, write_json
from .prompts import language, render, render_with_section
from .length import check_length, count_words, length_note, length_record, parse_word_limit
from .quotes import quote_verified
from .ledger import (apply_editor, enforce_downgrade_rule, next_ledger_no, reviewer_rules_text, stop_state,
                     user_decided_text)
from .report import (assign_plan_ids, durations_text, quick_reply, stop_lines, write_decisions,
                     write_editor_md)

# Her çalışma (run) kendi klasöründe: <works_dir>/<tarih>_<ad>/ (works_dir: uygulama bağlamı, uygulama.kur).
def runs_dir() -> pathlib.Path:
    """Çalışmalar klasörü (uygulama bağlamından)."""
    from .uygulama import calismalar_klasoru
    return calismalar_klasoru()

ROUND_GLOB = "tur-*"


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def sha256(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def round_dir(run_dir: pathlib.Path, n: int) -> pathlib.Path:
    return run_dir / f"tur-{n:02d}"


def round_no(path: pathlib.Path) -> int:
    """tur-03 → 3"""
    return int(path.name.split("-")[1])


def load_json(p: pathlib.Path, default=None):
    return json.loads(read(p)) if p.exists() else default


def update_round_meta(rd: pathlib.Path, **kw) -> dict:
    meta = load_json(rd / "round.json", {})
    meta.update(kw)
    write_json(rd / "round.json", meta)
    return meta


def plan_kimlikleri(rd: pathlib.Path) -> list[str]:
    """decisions.yaml'daki plan maddelerinin kimlikleri (dosya bozuksa boş)."""
    import yaml
    try:
        doc = yaml.safe_load(read(rd / "decisions.yaml")) or {}
    except (OSError, yaml.YAMLError):
        return []
    plan = doc.get("plan") if isinstance(doc, dict) else None
    return [str(m["id"]) for m in plan or [] if isinstance(m, dict) and m.get("id")]


KARAR_BICIMI = 2   # 0.9.1: plan maddelerinde `decision` boş başlar; editörün önerisi kullanıcı kararından ayrı


def _plan_maddeleri(rd: pathlib.Path) -> list[dict] | None:
    import yaml
    try:
        doc = yaml.safe_load(read(rd / "decisions.yaml")) or {}
    except (OSError, yaml.YAMLError):
        return None
    plan = doc.get("plan") if isinstance(doc, dict) else None
    return [m for m in plan or [] if isinstance(m, dict) and m.get("id")]


def kararlar_yazildi(rd: pathlib.Path, onaylanan: list[str] | None = None) -> None:
    """Panelin (ya da arayüzün) yazdığı decisions.yaml'ın özetini ve kullanıcının açıkça karar verdiği plan
    maddelerini kaydeder. onaylanan None → yeni üretilen dosya: henüz hiçbir plan maddesi onaylanmadı."""
    meta = load_json(rd / "round.json", {})
    onceki = [] if onaylanan is None else list(meta.get("onaylanan_planlar") or [])
    ek = {"kararlar_bicimi": KARAR_BICIMI} if onaylanan is None else {}
    update_round_meta(rd, kararlar_sha256=sha256(rd / "decisions.yaml"),
                      onaylanan_planlar=sorted(set(onceki) | set(onaylanan or [])), **ek)


def _oneriyle_ayni(m: dict, editor: dict, orch: dict) -> bool:
    """0.8.0–0.9.0 biçimi: madde editörün dosyaya yazdığı öneriyle aynı mı (kullanıcı ona dokunmadı mı)?"""
    lid = m.get("ledger_id")
    it = next((x for x in editor.get("items") or [] if x.get("ledger_id") == lid), None)
    if it is not None:
        oneri = {"action": (it.get("plan") or {}).get("action"), "location": (it.get("plan") or {}).get("location"),
                 "severity": it.get("severity")}
    elif lid in orch:
        oneri = {k: orch[lid].get(k) for k in ("action", "location", "severity")}
    else:
        return False
    return (m.get("decision") == "kabul" and not m.get("duplicate_of") and not str(m.get("note") or "").strip()
            and not str(m.get("author_input") or "").strip()
            and all(str(m.get(k) or "") == str(v or "") for k, v in oneri.items()))


def onay_bekleyen_planlar(rd: pathlib.Path) -> list[str]:
    """Kullanıcının henüz açıkça karar vermediği plan maddeleri. Karar dosyanın içeriğinden okunur: yorum, boşluk
    ya da satır sonu değişikliği karar sayılmaz.
    - 0.9.1 biçimi: `decision` boş olan (ve tekrar bağı olmayan) maddeler.
    - 0.8.0–0.9.0 biçimi (editörün önerisi `decision: kabul` olarak yazılmıştı): kullanıcının seçmediği ve
      öneriden farkı olmayan maddeler.
    - 0.8.0'dan eski çalışmalar: boş (eski davranış)."""
    meta = load_json(rd / "round.json", {})
    if not (rd / "decisions.yaml").exists():
        return []
    plan = _plan_maddeleri(rd)
    if plan is None:
        return []
    if meta.get("kararlar_bicimi", 0) >= KARAR_BICIMI:
        from .kararlar import bekleyen_plan_kimlikleri
        return bekleyen_plan_kimlikleri({"plan": plan})
    if not meta.get("kararlar_sha256"):
        return []
    onayli = set(meta.get("onaylanan_planlar") or [])
    if sha256(rd / "decisions.yaml") == meta["kararlar_sha256"]:
        return [str(m["id"]) for m in plan if str(m["id"]) not in onayli]
    editor = load_json(rd / "editor.json", {}) or {}
    orch = {o.get("ledger_id"): o for o in meta.get("orchestrator_items") or []}
    return [str(m["id"]) for m in plan if str(m["id"]) not in onayli and _oneriyle_ayni(m, editor, orch)]


def bekleyenleri_kabul_et(rd: pathlib.Path, bekleyen: list[str]) -> None:
    """Açık toplu kabul (`continue --accept-all`): yalnızca karar bekleyen plan maddeleri kabul edilir; daha önce
    verilmiş ret ve kabuller ile dosyanın başındaki açıklamalar korunur."""
    from . import kararlar
    metin = read(rd / "decisions.yaml")
    doc = kararlar.metinden(metin, rd / "decisions.yaml")
    kararlar.belgeyi_denetle(doc)                       # geçersiz belge toplu kabulle değiştirilmez
    hedef = {str(k) for k in bekleyen}
    for m in doc.get("plan") or []:
        if isinstance(m, dict) and str(m.get("id")) in hedef and kararlar.bos_mu(m.get("decision")):
            m["decision"] = "kabul"
    kararlar.atomik_yaz(rd, kararlar.yaz_metni(kararlar.baslik(metin), doc))
    kararlar_yazildi(rd, list(hedef))


def slugify(name: str) -> str:
    table = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = re.sub(r"[^a-z0-9]+", "-", name.translate(table).lower()).strip("-")
    return s[:40] or "taslak"


# --- run oluşturma ------------------------------------------------------------
def new_work_dir(name: str) -> pathlib.Path:
    """<works_dir>/<YYYY-MM-DD>_<ad>; ad doluysa -2, -3 … eklenir. Klasörü oluşturmaz."""
    base = f"{datetime.date.today().isoformat()}_{slugify(name)}"
    kok = runs_dir()
    work = kok / base
    i = 2
    while work.exists():
        work = kok / f"{base}-{i}"
        i += 1
    return work


def create_run(draft: pathlib.Path, brief: pathlib.Path, rubric: str, cfg: dict,
               max_rounds: int, gate: str, run_dir: pathlib.Path | None = None) -> pathlib.Path:
    """Çalışma klasöründe run'ı başlatır. Girdi olarak YALNIZCA taslak, brief ve ölçüt kopyalanır;
    istemler bunlardan kurulur. run_dir verilmezse works_dir altında yeni bir klasör açılır.
    Klasörün üstünde metin.<uzantı> ve brief.md bulunur (yoksa kopyalanır)."""
    rubric_path = find_rubric(rubric)
    if rubric_path is None:
        from .config import rubric_names
        available = ", ".join(rubric_names()) or _("yok", "none")
        raise FileNotFoundError(_(f"ölçüt yok: {rubric} (mevcut: {available})",
                                  f"Rubric not found: {rubric} (available: {available})"))
    if run_dir is None:
        run_dir = new_work_dir(draft.stem)
    run_dir.mkdir(parents=True, exist_ok=True)
    if (run_dir / "run.json").exists():
        raise FileExistsError(_(f"bu çalışma zaten başlatılmış: {run_dir.name} "
                                f"(devam için: theaipanel continue {run_dir.name})",
                                f"This work has already started: {run_dir.name} "
                                f"(to continue: theaipanel continue {run_dir.name})"))
    for src, top in ((draft, run_dir / f"metin{draft.suffix or '.md'}"), (brief, run_dir / "brief.md")):
        if not top.exists():
            shutil.copyfile(src, top)
    inp = run_dir / "input"
    inp.mkdir(exist_ok=True)
    shutil.copyfile(draft, inp / draft.name)
    shutil.copyfile(brief, inp / "brief.md")
    shutil.copyfile(rubric_path, inp / f"rubric-{rubric}.md")
    r1 = round_dir(run_dir, 1)
    r1.mkdir(exist_ok=True)
    shutil.copyfile(draft, r1 / f"draft{draft.suffix or '.md'}")
    write_json(run_dir / "run.json", {
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "source": {"draft": str(draft), "brief": str(brief)},
        "draft_name": draft.name, "draft_suffix": draft.suffix or ".md",
        "rubric": rubric, "max_rounds": max_rounds, "gate": gate,
        "word_limit": parse_word_limit(brief.read_text(encoding="utf-8")),
        "inputs": {p.name: sha256(p) for p in sorted(inp.iterdir())},
    })
    write_json(run_dir / "ledger.json", [])
    # Girdiler denetlendi, ilk çağrı henüz yapılmadı: etkin ayarlar şimdi bu çalışmaya kaydedilir (daha önce
    # kaydedilmişse o geçerli). Sonraki genel ayar değişiklikleri bu çalışmayı etkilemez.
    from .config import calisma_ayarlari, calisma_ayarlarini_sabitle, calisma_ayarlarini_yaz
    calisma_ayarlarini_sabitle(cfg, run_dir)
    # Başlangıçta etkin değerler bir kez belirlenir ve iki kayda da yazılır: komut satırındaki --gate ve
    # --max-rounds ayar dosyasında da görünür (web'in gösterdiği, motorun kullandığı ve onayda yer alan aynı olur).
    kendi = calisma_ayarlari(run_dir)
    if kendi is not None and (kendi.get("gate") != gate or kendi.get("max_rounds") != max_rounds):
        calisma_ayarlarini_yaz(run_dir, {**kendi, "gate": gate, "max_rounds": max_rounds})
    from .sahiplik import isaretle
    isaretle(run_dir)
    gunluk.ekle(run_dir, "calisma_basladi", olcut=rubric, kapi=gate, max_rounds=max_rounds)
    return run_dir


def load_run(run_dir: pathlib.Path) -> dict:
    return json.loads(read(run_dir / "run.json"))


def run_inputs(run_dir: pathlib.Path, n: int) -> dict[str, str]:
    meta = load_run(run_dir)
    return {
        "document": read(round_dir(run_dir, n) / f"draft{meta['draft_suffix']}"),
        "brief": read(brief_path(run_dir, n)),           # o turda geçerli brief sürümü
        "rubric": read(run_dir / "input" / f"rubric-{meta['rubric']}.md"),
    }


# --- hakemler -----------------------------------------------------------------
def run_reviews(run_dir: pathlib.Path, n: int, cfg: dict, out=print) -> dict:
    rd = round_dir(run_dir, n)
    for sub in ("prompts", "raw", "reviews"):
        (rd / sub).mkdir(exist_ok=True)
    inputs = run_inputs(run_dir, n)
    schema = load_schema("review")
    limit = word_limit_for_round(load_run(run_dir), n)
    # Tur 2'den itibaren: kullanıcının önceki kararları (hakem/editör raporları değil).
    rules = reviewer_rules_text(load_json(run_dir / "ledger.json", []), n)
    prompt = render_with_section("reviewer", {
        "length_note": length_note(limit, count_words(inputs["document"])),
        "schema": json.dumps(schema, ensure_ascii=False, indent=2),
        "report_language": language(cfg), **inputs}, "working_rules", rules)

    # Turun koşulları (kod, config, şema, istem, roller, CLI sürümleri) ve sürüm bekçisi (2026-11-27).
    from .conditions import api_key_notice, drift_warning, endpoint_notice, snapshot
    cond = snapshot(cfg)
    update_round_meta(rd, conditions=cond)
    from .kullanim import uyarilar
    for line in (drift_warning(cond["version_drift"]) + endpoint_notice(cond["endpoints"]) + api_key_notice(cfg)
                 + uyarilar(run_dir, cfg)):
        out(line)
    if not (rd / "mapping.json").exists():
        gunluk.ekle(run_dir, "tur_basladi", tur=n, adresler=cond["endpoints"] or None,
                    yarim_kalan=True if (rd / "assignment.json").exists() else None)

    from .config import rol_hatalari
    if rol_hatalari(cfg):                       # girişler bunu önce kendi iletisiyle bildirir; burası son güvence
        raise ValueError("; ".join(rol_hatalari(cfg)))
    reviewers = [r for r in cfg["reviewers"] if r.get("enabled")]
    from .gorevler import hakem_istemi
    # Tamamlanmış rapor yalnızca aynı gerçek girdiyle (hakemin istemi: taslak, görev tanımı, ölçüt, çalışma
    # kuralları) ve aynı rol ayarıyla yeniden kullanılır; kesintiden sonra taslak değiştiyse hakem yeniden çağrılır.
    assigned, reuse = _assignment(rd, reviewers, hashlib.sha256(inputs["brief"].encode("utf-8")).hexdigest(), out,
                                  istem_ozeti=lambda e: istem_ozeti(hakem_istemi(prompt, e, inputs["document"])))
    todo = {lb: e for lb, e in assigned.items() if lb not in reuse}
    istemler = {lb: hakem_istemi(prompt, e, inputs["document"]) for lb, e in todo.items()}   # görevli hakemin istemi farklıdır
    for label in sorted(todo):
        (rd / "prompts" / f"{label}.md").write_text(istemler[label], encoding="utf-8")

    t0 = time.monotonic()
    if reuse:
        labels = ", ".join(sorted(reuse))
        out(_(f"Tur {n}: yarım kalan hakem turu sürüyor; tamamlanmış raporlar korunuyor ({labels}).",
              f"Round {n}: resuming interrupted reviews with completed reports retained ({labels})."))
    out(_(f"Tur {n}: {len(todo)} hakem paralel çalışıyor...",
          f"Round {n}: {len(todo)} reviewers running in parallel..."))
    mapping = dict(reuse)
    if todo:
        mapping.update(_call_reviewers(rd, todo, istemler, inputs["document"], cfg, out))
    mapping = dict(sorted(mapping.items()))
    write_json(rd / "mapping.json", mapping)
    update_round_meta(rd, reviews_wall_s=round(time.monotonic() - t0, 1))
    commit_path(run_dir, f"{run_dir.name} r{n:02d}: reviews")
    return mapping


def istem_ozeti(istem: str) -> str:
    return hashlib.sha256(istem.encode("utf-8")).hexdigest()


def rol_izi(e: dict) -> str:
    """Hakemin rol ayarı (araç, model, çaba, yedek model, görev): yeniden kullanım buna da bağlıdır."""
    alanlar = {k: e.get(k) for k in ("id", "adapter", "model", "effort", "reasoning_effort", "fallback_model",
                                     "fallback_effort", "gorev")}
    return hashlib.sha256(json.dumps(alanlar, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _assignment(rd: pathlib.Path, reviewers: list[dict], brief_sha: str, out=print,
                istem_ozeti=None) -> tuple[dict, dict]:
    """Etiket → hakem eşlemesi çağrılardan ÖNCE assignment.json'a yazılır; tur yarıda kesilip yeniden
    başlarsa aynı eşleme kullanılır ve başarılı çağrı kaydı (calls/<etiket>.json) ile raporu olan
    etiketler yeniden çağrılmaz. (atanan, yeniden kullanılan etiket → mapping kaydı) döndürür.
    Eşlemeyle bağlanamayan eski raporlar raw/eski-raporlar/ altına taşınır, editöre gitmez.
    Atama turun brief'ine bağlıdır (brief_sha256); brief farklıysa eski çağrılar kullanılmaz."""
    by_id = {r["id"]: r for r in reviewers}
    doc = load_json(rd / "assignment.json")
    if (doc is None or sorted((doc.get("labels") or {}).values()) != sorted(by_id)
            or doc.get("brief_sha256") != brief_sha):
        labels = list(string.ascii_uppercase[:len(reviewers)])
        random.SystemRandom().shuffle(labels)
        doc = {"labels": {lb: r["id"] for lb, r in zip(labels, reviewers)}, "brief_sha256": brief_sha}
        shutil.rmtree(rd / "calls", ignore_errors=True)  # eski eşlemenin çağrı kayıtları geçersiz
        write_json(rd / "assignment.json", doc)
    saved = doc["labels"]
    assigned = {lb: by_id[rid] for lb, rid in saved.items()}
    reuse = {}
    for lb, rid in saved.items():
        call = load_json(rd / "calls" / f"{lb}.json")
        if call and call.get("reviewer") == rid and call.get("ok") and (rd / "reviews" / f"{lb}.json").exists():
            # Eski kayıtta (istem özeti yok) ya da girdi/rol değiştiyse rapor yeniden kullanılmaz.
            if istem_ozeti is not None and (call.get("istem_sha256") != istem_ozeti(assigned[lb])
                                            or call.get("rol_izi") != rol_izi(assigned[lb])):
                continue
            reuse[lb] = call
    stale = [p for p in sorted((rd / "reviews").glob("*.json")) if p.stem not in reuse]
    if stale:
        dest = rd / "raw" / "eski-raporlar"
        dest.mkdir(parents=True, exist_ok=True)
        for p in stale:
            p.replace(dest / p.name)
        out(_(f"  eşleme kaydı olmayan {len(stale)} eski rapor editöre gitmeyecek: {rd.name}/raw/eski-raporlar/",
              f"  {len(stale)} old reports without an assignment will be excluded: {rd.name}/raw/eski-raporlar/"))
    return assigned, reuse


def rerun_failed_reviews(run_dir: pathlib.Path, n: int, cfg: dict, out=print) -> dict:
    """Başarısız (eksik) hakemleri aynı etiketle ve aynı istemle yeniden çağırır; başarılıları
    olduğu gibi bırakır. Editörden önce çağrılmalı (editör gelen raporları tartar)."""
    rd = round_dir(run_dir, n)
    mapping = load_json(rd / "mapping.json")
    by_id = {r["id"]: r for r in cfg["reviewers"]}
    failed = [lb for lb, m in mapping.items() if not m["ok"]]
    assigned = {lb: by_id[mapping[lb]["reviewer"]] for lb in failed if mapping[lb]["reviewer"] in by_id}
    for lb in failed:
        if lb not in assigned:
            reviewer = mapping[lb]["reviewer"]
            out(_(f"  {lb}: hakem {reviewer} config'te yok; yeniden çağrılmadı",
                  f"  {lb}: reviewer {reviewer} is missing from the config and was skipped"))
    if not assigned:
        return mapping
    prompts = {lb: read(rd / "prompts" / f"{lb}.md") for lb in assigned}
    tags = {lb: f"-r{mapping[lb].get('reruns', 0) + 1}" for lb in assigned}
    labels = ", ".join(sorted(assigned))
    out(_(f"Tur {n}: eksik {len(assigned)} hakem yeniden çağrılıyor ({labels})...",
          f"Round {n}: retrying {len(assigned)} missing reviewers ({labels})..."))
    fresh = _call_reviewers(rd, assigned, prompts, run_inputs(run_dir, n)["document"], cfg, out, tags)
    for lb, m in fresh.items():
        mapping[lb] = dict(m, reruns=mapping[lb].get("reruns", 0) + 1)
    write_json(rd / "mapping.json", mapping)
    commit_path(run_dir, f"{run_dir.name} r{n:02d}: eksik hakemler yeniden")
    return mapping


def _call_reviewers(rd: pathlib.Path, assigned: dict, prompts: dict, document: str, cfg: dict, out,
                    tags: dict | None = None) -> dict:
    """Hakemleri paralel çağırır; raporları reviews/ altına yazar, etiket → kayıt döndürür."""
    schema = load_schema("review")
    (rd / "calls").mkdir(exist_ok=True)

    def one(label):
        entry = assigned[label]
        # Hakeme özgü zaman aşımı ve yedek model (ör. Gemini: ilk deneme high, kesilirse medium).
        fallback = ((lambda: make_adapter(dict(entry, model=entry["fallback_model"],
                                               effort=entry.get("fallback_effort")), cfg))
                    if entry.get("fallback_model") else None)
        adaptor = make_adapter(entry, cfg)
        if entry.get("gorev") == "imla":          # satır yanıtı panelde rapor şemasına çevrilir
            from .gorevler import GorevliAdaptor
            adaptor = GorevliAdaptor(adaptor, document)
            if fallback is not None:
                yedek = fallback
                fallback = lambda: GorevliAdaptor(yedek(), document)    # noqa: E731
        return label, call_with_retry(
            adaptor, prompts[label], entry.get("timeout") or cfg["timeouts"]["reviewer"],
            schema=schema, retries=cfg.get("retries", 1), raw_dir=rd / "raw",
            label=label + (tags or {}).get(label, ""), fallback=fallback)

    mapping = {}
    with concurrent.futures.ThreadPoolExecutor(len(assigned)) as pool, kesilince_durdur():
        # Her hakem kendi bağlam kopyasıyla: kullanım kaydı ve sınırlar (kullanim.py) iş parçacığına geçsin.
        futures = [pool.submit(contextvars.copy_context().run, one, lb) for lb in assigned]
        for fut in concurrent.futures.as_completed(futures):
            label, res = fut.result()
            entry = assigned[label]
            mapping[label] = {
                "reviewer": entry["id"], "adapter": entry["adapter"], "model": res.model, "effort": res.effort,
                "ok": res.ok, "error": res.error, "attempts": res.attempts,
                "duration_s": res.duration_s, "attempt_durations": res.attempt_durations,
                "attempt_log": res.attempt_log, "usage": res.usage,
                **({"fallback_used": True} if res.fallback_used else {}),
                "istem_sha256": istem_ozeti(prompts[label]), "rol_izi": rol_izi(entry),
            }
            if res.ok:
                review = annotate_review(label, res.data, document)
                write_json(rd / "reviews" / f"{label}.json", review)
                mapping[label]["verdict"] = review["verdict"]
            else:
                (rd / "reviews" / f"{label}.json").unlink(missing_ok=True)  # önceki denemeden kalmasın
            write_json(rd / "calls" / f"{label}.json", mapping[label])     # raporla eşleşen tamamlanma kaydı
            status = _("tamam", "done") if res.ok else _(f"EKSİK ({res.error})", f"MISSING ({res.error})")
            if res.fallback_used:
                status += _(f" · yedek model {res.model}", f" · fallback model {res.model}")
            flag = _(" · kısa yanıt", " · short response") if res.ok and quick_reply(mapping[label]) else ""
            attempts = _("deneme", "attempts")
            out(f"  {label}: {status}{flag} · {durations_text(mapping[label])} · {attempts} {res.attempts}")
    return dict(sorted(mapping.items()))


def annotate_review(label: str, review: dict, document: str) -> dict:
    """Her bulguya id (A-1 …) ve quote_verified ekler."""
    review = json.loads(json.dumps(review))
    for i, f in enumerate(review["findings"], 1):
        f["id"] = f"{label}-{i}"
        f["quote_verified"] = quote_verified(f.get("quote"), document)
    review["findings"] = [dict(id=f.pop("id"), **f) for f in review["findings"]]
    return review


def load_reviews(rd: pathlib.Path) -> dict[str, dict]:
    """Turun raporları. mapping.json varsa yalnızca orada başarılı görünen etiketlerin raporları
    yüklenir (yarıda kalan bir turdan kalmış, başka hakeme ait bir dosya editöre gitmesin)."""
    mapping = load_json(rd / "mapping.json")
    paths = sorted((rd / "reviews").glob("*.json"))
    if mapping is not None:
        paths = [p for p in paths if (mapping.get(p.stem) or {}).get("ok")]
    return {p.stem: json.loads(read(p)) for p in paths}


# --- editör -------------------------------------------------------------------
def editor_validator(reviews: dict[str, dict], ledger: list[dict]):
    finding_ids = {f["id"] for r in reviews.values() for f in r["findings"]}
    ledger_ids = {e["id"] for e in ledger}
    open_ids = {e["id"] for e in ledger if e.get("status") in ("acik", "beklemede")}
    orch_ids = {e["id"] for e in ledger if e.get("source") == "orkestrator"}

    def validate(data: dict) -> str | None:
        errs, seen = [], set()
        # Her hakem bulgusu bir karara bağlanmalı (kabul/ret/soru ya da başka kayda birleştirme);
        # orkestratörün uzunluk kaydına bağlanan bulgular da kapsanmış sayılır.
        covered = {fid for it in data["items"] for fid in it["merged_from"]}
        uncovered = sorted(finding_ids - covered, key=lambda x: (x.split("-")[0], int(x.split("-")[1])))
        if uncovered:
            errs.append(istem(f"hiçbir kayda bağlanmayan bulgular {uncovered} (her bulgu bir items kaydının "
                              f"merged_from'unda olmalı)",
                              f"unlinked findings {uncovered} (include each finding in an items entry's merged_from)"))
        # Çözülen bir kaydı yeniden getiren bulgunun reddedilmesi meşrudur; çelişki yalnızca
        # aynı turda hem kabul edilip (ya da sorulup) hem çözüldü sayılan kayıttır.
        both = sorted({it["ledger_id"] for it in data["items"] if it["decision"] != "ret"}
                      & set(data["resolved"]) - orch_ids)
        if both:
            errs.append(istem(f"hem items hem resolved içinde olan kayıtlar {both}",
                              f"entries appearing in both items and resolved {both}"))
        # Bir bulgu birden çok kayda bölünebilir, ama kayıtlardan biri onu reddedip öbürü kabul
        # edemez (ya da soramaz): bulgunun akıbeti çelişkili olur.
        fate = {}
        for it in data["items"]:
            for fid in it["merged_from"]:
                fate.setdefault(fid, {}).setdefault(it["decision"] == "ret", []).append(it["ledger_id"])
        other = istem("diğer", "other")
        split = sorted(f"{fid} (ret: {', '.join(d[True])}; {other}: {', '.join(d[False])})"
                       for fid, d in fate.items() if len(d) == 2)
        if split:
            errs.append(istem(f"aynı bulgu hem reddedilip hem kabul edilmis/sorulmus: {split}; "
                              f"bulguyu tek karara bağlayın",
                              f"conflicting decisions for the same finding: {split}; use one decision per finding"))
        for it in data["items"]:
            lid = it["ledger_id"]
            if lid in seen:
                errs.append(istem(f"{lid} birden fazla kez var", f"{lid} appears more than once"))
            seen.add(lid)
            unknown = [x for x in it["merged_from"] if x not in finding_ids]
            if unknown:
                errs.append(istem(f"{lid}: bilinmeyen bulgu kimlikleri {unknown}",
                                  f"{lid}: unknown finding IDs {unknown}"))
            if it["decision"] == "kabul" and not it["plan"]:
                errs.append(istem(f"{lid}: kabul edildi ama plan yok", f"{lid}: accepted without a plan"))
            if it["is_new"] and lid in ledger_ids:
                errs.append(istem(f"{lid}: is_new=true ama madde listesinde var", f"{lid}: is_new=true but already in the ledger"))
            if not it["is_new"] and lid not in ledger_ids:
                errs.append(istem(f"{lid}: is_new=false ama madde listesinde yok", f"{lid}: is_new=false but missing from the ledger"))
        bad_resolved = [x for x in data["resolved"] if x not in open_ids]
        if bad_resolved:
            errs.append(istem(f"resolved içinde açık olmayan kayıtlar {bad_resolved}",
                              f"entries in resolved that are not open {bad_resolved}"))
        return "; ".join(errs)[:500] or None
    return validate


def run_editor(run_dir: pathlib.Path, n: int, cfg: dict, out=print) -> dict | None:
    rd = round_dir(run_dir, n)
    inputs = run_inputs(run_dir, n)
    reviews = load_reviews(rd)
    mapping = json.loads(read(rd / "mapping.json"))
    ledger = json.loads(read(run_dir / "ledger.json"))
    missing = [lb for lb, m in mapping.items() if not m["ok"]]
    if not reviews:
        out(_("Hiçbir hakem raporu gelmedi; editör çalıştırılmıyor.",
              "No reviewer reports received. Skipping the editor."))
        return None
    missing_note = (istem(f"Bu turda {len(mapping)} hakemden {len(missing)} tanesinin raporu eksik "
                          f"(zaman aşımı ya da geçersiz çıktı); yalnızca gelen {len(reviews)} rapor aşağıda.",
                          f"This round is missing {len(missing)} of {len(mapping)} reviewer reports "
                          f"(timeout or invalid output). Only the {len(reviews)} received reports are below.")
                    if missing else istem(f"Bu turda {len(reviews)} hakemin hepsinin raporu geldi.",
                                          f"All {len(reviews)} reviewer reports were received this round."))
    schema = load_schema("editor")
    limit = word_limit_for_round(load_run(run_dir), n)
    rec = length_record(ledger)
    prompt = render("editor", {
        "user_decided": user_decided_text(ledger),
        "length_note": length_note(limit, count_words(inputs["document"]), rec["id"] if rec else None, editor=True),
        "round": n, "missing_note": missing_note,
        "schema": json.dumps(schema, ensure_ascii=False, indent=2),
        "ledger": json.dumps(ledger, ensure_ascii=False, indent=2) if ledger else istem("[] (boş: ilk tur)",
                                                                                      "[] (empty: first round)"),
        "reviews": json.dumps(reviews, ensure_ascii=False, indent=2),
        "report_language": language(cfg), **inputs})
    (rd / "prompts" / "editor.md").write_text(prompt, encoding="utf-8")

    out(_("Editör çalışıyor...", "Editor running..."))
    res = call_with_retry(make_adapter(cfg["editor"], cfg), prompt, cfg["timeouts"]["editor"],
                          schema=schema, validate=editor_validator(reviews, ledger),
                          retries=cfg.get("retries", 1), raw_dir=rd / "raw", label="editor")
    meta = {"model": res.model, "effort": res.effort, "ok": res.ok, "error": res.error,
            "attempts": res.attempts, "duration_s": res.duration_s, "usage": res.usage}
    write_json(rd / "editor_call.json", meta)
    update_round_meta(rd, editor_s=res.duration_s)
    if not res.ok:
        out(_(f"  editör BAŞARISIZ: {res.error}", f"  editor FAILED: {res.error}"))
        commit_path(run_dir, f"{run_dir.name} r{n:02d}: editör başarısız")
        return None
    out(_(f"  editör: tamam · {res.duration_s:.0f} sn · deneme {res.attempts}",
          f"  editor: done · {res.duration_s:.0f} s · attempts {res.attempts}"))
    write_json(rd / "editor_raw.json", res.data)
    return finalize_editor(run_dir, n, cfg, out)


def finalize_editor(run_dir: pathlib.Path, n: int, cfg: dict, out=print) -> dict:
    """editor_raw.json → derece düşürme kuralı → editor.json → kapı dosyaları."""
    rd = round_dir(run_dir, n)
    editor = load_json(rd / "editor_raw.json")
    ledger = load_json(run_dir / "ledger.json", [])
    downgraded = enforce_downgrade_rule(editor, load_reviews(rd), blocking_severities(cfg), ledger=ledger, n=n)
    if downgraded:
        ids = ", ".join(downgraded)
        out(_(f"  dereceyi düşürülen kayıtlar size soruluyor: {ids}",
              f"  downgraded items awaiting your decision: {ids}"))
    write_json(rd / "editor.json", editor)
    render_gate(run_dir, n, cfg)
    commit_path(run_dir, f"{run_dir.name} r{n:02d}: editör")
    return editor


def recover_gate(run_dir: pathlib.Path, n: int, cfg: dict, out=print) -> bool:
    """Editörden sonra kesinti olduysa eksik kapı dosyalarını editörü yeniden çağırmadan üretir.
    Var olan decisions.yaml'a (kullanıcı kararlarına) dokunmaz. True → bir şey yeniden üretildi."""
    rd = round_dir(run_dir, n)
    if not (rd / "editor.json").exists():
        if not (rd / "editor_raw.json").exists():
            return False
        out(_(f"Tur {n}: editör çıktısı var ama işlenmemiş; karar adımı dosyaları yeniden üretiliyor.",
              f"Round {n}: regenerating decision files from unprocessed editor output."))
        finalize_editor(run_dir, n, cfg, out)
        return True
    missing = [f for f in ("decisions.yaml", "editor.md") if not (rd / f).exists()]
    if not missing:
        return False
    files = ", ".join(missing)
    out(_(f"Tur {n}: eksik karar adımı dosyaları yeniden üretiliyor: {files}",
          f"Round {n}: regenerating missing decision files: {files}"))
    render_gate(run_dir, n, cfg, overwrite_decisions=False)
    commit_path(run_dir, f"{run_dir.name} r{n:02d}: karar adımı dosyaları yeniden üretildi")
    return True


def blocking_severities(cfg: dict) -> tuple[str, ...]:
    return tuple((cfg.get("stop_rule") or {}).get("blocking_severities") or ("kritik", "major"))


def render_gate(run_dir: pathlib.Path, n: int, cfg: dict, overwrite_decisions: bool = True) -> dict:
    """Editör kararlarını deftere işler, durma kuralını hesaplar; editor.md, decisions.yaml
    ve summary.md'yi üretir. Kullanıcı kararlarından önce çağrılır.
    overwrite_decisions=False: var olan decisions.yaml korunur (kesinti sonrası yeniden üretim)."""
    from .summary import write_summary

    rd = round_dir(run_dir, n)
    editor = load_json(rd / "editor.json")
    ledger = load_json(run_dir / "ledger.json", [])
    # Bu turdan önceki durum (yeniden gelen kapalı kayıtları ayırt etmek için); yeniden üretimde korunur.
    prior_status = load_json(rd / "round.json", {}).get("prior_status") or {e["id"]: e["status"] for e in ledger}
    update_round_meta(rd, prior_status=prior_status)  # defter değişmeden önce: kesintide doğru kalsın
    plan_ids = assign_plan_ids(editor)
    for it in editor["items"]:
        if prior_status.get(it["ledger_id"]) == "cozuldu" and it["decision"] != "ret":
            it["reopened"] = True  # yalnızca editor.md için
    apply_editor(ledger, n, editor, plan_ids)
    meta = load_run(run_dir)
    words = count_words(read(rd / f"draft{meta['draft_suffix']}"))
    limit = word_limit_for_round(meta, n)
    orch = check_length(ledger, n, words, limit, f"I-{next_ledger_no(ledger, editor):03d}",
                        blocking_severities(cfg)[-1])
    orch_items = []
    if orch:
        orch["plan_id"] = f"P-{len(plan_ids) + 1:02d}"
        next(e for e in ledger if e["id"] == orch["ledger_id"])["history"][-1]["plan_id"] = orch["plan_id"]
        orch_items.append(orch)
    write_json(run_dir / "ledger.json", ledger)
    state = stop_state(ledger, n, editor, blocking_severities(cfg))
    update_round_meta(rd, stop_at_editor=state, prior_status=prior_status, orchestrator_items=orch_items,
                      length={"words": words, "limit": limit})
    if overwrite_decisions or not (rd / "decisions.yaml").exists():
        write_decisions(rd / "decisions.yaml", n, editor, plan_ids, run_dir.name, orch_items)
        kararlar_yazildi(rd)
    write_editor_md(rd / "editor.md", n, editor, plan_ids, load_reviews(rd), load_json(rd / "mapping.json"),
                    load_json(rd / "editor_call.json"),
                    stop=stop_lines(state, n, meta["max_rounds"]), prior_status=prior_status,
                    orch_items=orch_items, length={"words": words, "limit": limit})
    write_summary(run_dir)
    return state
