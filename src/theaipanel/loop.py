"""continue: kapıdaki kararları işler, revizörü çalıştırır, sonraki turu başlatır ya da bitirir."""
from __future__ import annotations

import datetime
import difflib
import os
import pathlib
import shutil

import yaml

from . import gunluk
from .adapters import call_with_retry, make_adapter
from .brief import brief_path, pending_version, sync_brief_copies, word_limit_for_round
from .dil import _, deger, istem
from .config import gosterim_yolu
from .gitops import commit_path
from .ledger import add_user_items, apply_editor, apply_user, next_ledger_no, stop_state
from .prompts import render
from .quotes import author_markers
from .length import check_length, count_words, length_record
from .shorten import load_protected, present, shorten, update_protected
from .report import assign_plan_ids
from .round import (ROUND_GLOB, RUNS_DIR, blocking_severities, load_json, load_reviews, load_run, read,
                    recover_gate, rerun_failed_reviews, round_dir, round_no, run_editor, run_reviews, sha256,
                    bekleyenleri_kabul_et, kararlar_yazildi, onay_bekleyen_planlar, update_round_meta, write_json)
from .summary import write_summary


class GateError(Exception):
    """decisions.yaml eksik ya da hatalı: kullanıcının düzeltmesi gerekiyor."""


_STALLED_REASONS = (
    ("açık kritik/önemli kayıtlar var", "critical or major records remain open"),
    ("çözülmemiş salınım var", "an oscillation remains unresolved"),
)


def kisa_ad_coz(name: str) -> str:
    """`yedek` gibi kısa bir ad, çalışmalar klasöründe tek bir `<tarih>_yedek` (ya da `-2` …) klasörüne uyuyorsa
    o klasörün adını döndürür; birden çok uyuyorsa hangisinin kastedildiğini sorar. Yol ya da tam ad olduğu gibi kalır."""
    import re
    from .round import slugify
    if not name or any(ayrac in name for ayrac in "/\\~") or name.startswith(".") \
            or (RUNS_DIR / name).exists() or pathlib.Path(name).exists():
        return name
    adlar = {re.escape(name), re.escape(slugify(name))}
    desen = re.compile(r"\d{4}-\d{2}-\d{2}_(?:" + "|".join(adlar) + r")(?:-\d+)?")
    try:
        uyanlar = sorted(d.name for d in RUNS_DIR.iterdir() if d.is_dir() and desen.fullmatch(d.name))
    except OSError:
        return name
    if len(uyanlar) > 1:
        raise FileNotFoundError(_(f"'{name}' adına birden çok çalışma uyuyor: {', '.join(uyanlar)}. Tam adı yazın.",
                                  f"several works match '{name}': {', '.join(uyanlar)}. Give the full name."))
    return uyanlar[0] if uyanlar else name


def resolve_run(name: str) -> pathlib.Path:
    name = kisa_ad_coz(name)
    p = pathlib.Path(name)
    for cand in (p, RUNS_DIR / name, RUNS_DIR / p.name):
        if (cand / "run.json").exists():
            return cand.resolve()
    raise FileNotFoundError(_(f"çalışma bulunamadı ya da henüz başlatılmamış: {name}",
                              f"Work not found or not started yet: {name}"))


def latest_round(run_dir: pathlib.Path) -> int:
    """Taslağı yazılmış en son tur. Taslağı olmayan klasör, yarıda kalmış bir hazırlıktır; o tur
    henüz etkin değildir ve önceki turun kararları yeniden işlenir."""
    return max(round_no(d) for d in run_dir.glob(ROUND_GLOB) if any(d.glob("draft.*")))


def write_draft(path: pathlib.Path, text: str) -> None:
    """Taslağı geçici dosyaya yazıp atomik olarak yerine koyar: yarım taslak hiçbir zaman görünmez."""
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# --- kararlar -----------------------------------------------------------------
def parse_decisions(rd: pathlib.Path, editor: dict, *, auto: bool = False,
                    ledger: list[dict] | None = None,
                    bekleyen_olabilir: bool = False) -> tuple[list[dict], list[dict], list[dict]]:
    """(onaylı plan maddeleri, kullanıcı kararları, kullanıcının kendi maddeleri). Hatalıysa GateError.
    Plan maddesinde `decision` boşsa (kullanıcı henüz seçmedi): auto kapıda editörün önerisi (kabul) uygulanır;
    bekleyen_olabilir (arayüzde ara kayıt) madde atlanır; aksi hâlde hata."""
    try:
        doc = yaml.safe_load(read(rd / "decisions.yaml")) or {}
    except yaml.YAMLError as e:
        yer = getattr(e, "problem_mark", None)
        satir = _(f" (satır {yer.line + 1})", f" (line {yer.line + 1})") if yer is not None else ""
        raise GateError(_(f"{gosterim_yolu(rd / 'decisions.yaml')} okunamadı: YAML biçimi bozuk{satir}. Dosyayı düzeltin "
                          f"(girintiye ve parantezlere bakın) ya da kararları web arayüzünde verin.",
                          f"{gosterim_yolu(rd / 'decisions.yaml')} could not be read: invalid YAML{satir}. Fix the file "
                          f"(check indentation and brackets) or decide in the web interface.")) from None
    if not isinstance(doc, dict):
        raise GateError(_(f"{gosterim_yolu(rd / 'decisions.yaml')} beklenen biçimde değil (en üstte anahtarlar olmalı).",
                          f"{gosterim_yolu(rd / 'decisions.yaml')} is not in the expected shape (top-level keys expected)."))
    items = {it["ledger_id"]: it for it in editor["items"]}
    errors, approved, user = [], [], []
    plan_ids = assign_plan_ids(editor)
    orch = {o["ledger_id"]: o for o in (load_json(rd / "round.json", {}).get("orchestrator_items") or [])}
    plan_ids.update({lid: o["plan_id"] for lid, o in orch.items()})
    next_no = len(plan_ids) + 1

    def check_severity(entry, where, lid):
        sev = entry.get("severity") or items[lid]["severity"]
        if sev not in ("kritik", "major", "minor"):
            errors.append(_(f"{where}: severity 'kritik', 'major' ya da 'minor' olmalı (şu an: {sev!r})",
                            f"{where}: severity must be 'kritik', 'major' or 'minor' (currently {sev!r})"))
        return sev

    ledger_idx = {x["id"]: x for x in ledger or []}

    def check_duplicate(entry, where, lid):
        """duplicate_of: I-xxx → hedef kayıttaki son kullanıcı kararı bu kayda uygulanır."""
        target = str(entry["duplicate_of"]).strip()
        t = ledger_idx.get(target)
        decided = [h for h in (t or {}).get("history", []) if h.get("user_decision")]
        if t is None or target == lid:
            errors.append(_(f"{where}: duplicate_of geçersiz ({target!r})",
                            f"{where}: invalid duplicate_of ({target!r})"))
            return None
        if not decided:
            errors.append(_(f"{where}: duplicate_of {target} için daha önce verilmis bir kullanıcı kararı yok",
                            f"{where}: the author has yet to decide on duplicate_of {target}"))
            return None
        return {"ledger_id": lid, "decision": decided[-1]["user_decision"], "duplicate_of": target,
                "note": entry.get("note"), "severity": entry.get("severity") or items[lid]["severity"]}

    def check_decision(entry, where):
        d = entry.get("decision")
        if d not in ("kabul", "ret"):
            errors.append(_(f"{where}: decision 'kabul' ya da 'ret' olmalı (şu an: {d!r})",
                            f"{where}: decision must be 'kabul' or 'ret' (currently {d!r})"))
            return None
        return d

    for e in doc.get("plan") or []:
        lid = e.get("ledger_id")
        where = f"plan {e.get('id')} ({lid})"
        if lid in orch:
            items.setdefault(lid, {"severity": orch[lid]["severity"], "title": orch[lid]["title"],
                                   "decision": "kabul", "orchestrator": True})
        if lid not in items or items[lid]["decision"] != "kabul":
            errors.append(_(f"{where}: editörün kabul ettiği bir kayıt değil",
                            f"{where}: the editor did not accept this record"))
            continue
        if e.get("duplicate_of"):
            dup = check_duplicate(e, where, lid)
            if dup:
                user.append(dup)
            continue
        if e.get("decision") is None and (auto or bekleyen_olabilir):
            if bekleyen_olabilir and not auto:
                check_severity(e, where, lid)
                user.append({"ledger_id": lid, "bekliyor": True})     # yalnızca "eksik madde" denetimi için
                continue
            e = {**e, "decision": "kabul"}                          # auto kapı: editörün önerisi uygulanır
        d = check_decision(e, where)
        sev = check_severity(e, where, lid)
        if d is None:
            continue
        if d == "kabul" and not str(e.get("action") or "").strip():
            errors.append(_(f"{where}: action boş", f"{where}: action is empty"))
            continue
        user.append({"ledger_id": lid, "decision": d, "note": e.get("note"), "plan_id": plan_ids[lid],
                     "severity": sev})
        if d == "kabul":
            approved.append(_plan_item(plan_ids[lid], e, items[lid]))

    for e in doc.get("ask") or []:
        lid = e.get("ledger_id")
        where = f"ask {lid}"
        if lid not in items or items[lid]["decision"] != "kullaniciya_sor":
            errors.append(_(f"{where}: editörün size sorduğu bir kayıt değil",
                            f"{where}: the editor did not ask you about this record"))
            continue
        if e.get("duplicate_of"):
            dup = check_duplicate(e, where, lid)
            if dup:
                user.append(dup)
            continue
        if e.get("decision") is None and auto:
            continue  # gate: auto → yanıtsız sorular beklemede kalır
        d = check_decision(e, where)
        sev = check_severity(e, where, lid)
        if d is None:
            continue
        if d == "kabul" and not str(e.get("action") or "").strip():
            errors.append(_(f"{where}: kabul edildi ama action boş. Uygulanacak değişikliği `action` "
                            f"alanına yazın ya da `decision: ret` yapın.",
                            f"{where}: accepted with an empty action. Enter the change in `action` or set `decision: ret`."))
            continue
        entry = {"ledger_id": lid, "decision": d, "note": e.get("note"), "severity": sev}
        if d == "kabul":
            pid = f"P-{next_no:02d}"
            next_no += 1
            entry.update(plan_id=pid, plan={"action": e["action"], "location": e.get("location") or ""})
            approved.append(_plan_item(pid, e, items[lid]))
        user.append(entry)

    new_items = []
    ledger_no = next_ledger_no(ledger or [], editor)
    for i, e in enumerate(doc.get("user_items") or [], 1):
        where = f"user_items #{i}"
        if not isinstance(e, dict) or not str(e.get("action") or "").strip():
            errors.append(_(f"{where}: action boş", f"{where}: action is empty"))
            continue
        sev = e.get("severity") or "minor"
        if sev not in ("kritik", "major", "minor"):
            errors.append(_(f"{where}: severity 'kritik', 'major' ya da 'minor' olmalı (şu an: {sev!r})",
                            f"{where}: severity must be 'kritik', 'major' or 'minor' (currently {sev!r})"))
            continue
        action, location = str(e["action"]).strip(), str(e.get("location") or "").strip()
        n_round = round_no(rd)
        prev = next((x for x in ledger or [] if x.get("source") == "kullanici" and x["first_round"] == n_round
                     and x["history"][0]["plan"]["action"] == action), None)
        if prev:  # continue yeniden çalıştırıldı: aynı kimlikleri kullan
            lid, pid = prev["id"], prev["history"][0]["plan_id"]
        else:
            lid, pid = f"I-{ledger_no:03d}", f"P-{next_no:02d}"
            ledger_no += 1
        next_no += 1
        title = str(e.get("title") or "").strip() or (action[:77] + "..." if len(action) > 80 else action)
        new_items.append({"ledger_id": lid, "plan_id": pid, "title": title, "severity": sev,
                          "plan": {"action": action, "location": location}, "note": e.get("note")})
        approved.append({"id": pid, "ledger_id": lid, "severity": sev,
                         "title": istem(f"{title} (kullanıcı)", f"{title} (author)"),
                         "action": action, "location": location, "author_question": None, "author_input": "",
                         "note": str(e.get("note") or "").strip()})

    answered = {u["ledger_id"] for u in user}
    for lid, it in items.items():
        if it["decision"] == "kabul" and lid not in answered and not any(lid in x for x in errors):
            errors.append(_(f"{lid}: decisions.yaml'da plan maddesi yok", f"{lid}: missing plan item in decisions.yaml"))
        if (it["decision"] == "kullaniciya_sor" and not auto and lid not in answered
                and not any(lid in x for x in errors)):
            errors.append(_(f"{lid}: editör bu kaydı size sordu ama decisions.yaml'daki ask listesinde yok; "
                            f"kaydı geri ekleyip decision: kabul ya da ret yazın",
                            f"{lid}: the editor asked you about this record and it is missing from the ask list in "
                            f"decisions.yaml. Add it back and set decision to kabul or ret"))
    if errors:
        raise GateError(_("decisions.yaml'da düzeltilmesi gerekenler:\n  - ", "Fix these issues in decisions.yaml:\n  - ")
                        + "\n  - ".join(errors))
    user = [u for u in user if not u.get("bekliyor")]
    for u in user:
        match = next((a for a in approved if a["ledger_id"] == u["ledger_id"]), None)
        if match and match.get("author_input"):
            u["author_input"] = match["author_input"]
    return approved, user, new_items


def _plan_item(pid: str, e: dict, item: dict) -> dict:
    return {"id": pid, "ledger_id": e["ledger_id"], "severity": e.get("severity") or item["severity"],
            "title": item["title"],
            "action": str(e["action"]).strip(), "location": str(e.get("location") or "").strip(),
            "author_question": e.get("author_question"),
            "author_input": str(e.get("author_input") or "").strip(),
            "note": str(e.get("note") or "").strip()}


def plan_text(approved: list[dict]) -> str:
    label = istem("Yapılacak", "Action")
    blocks = []
    for a in approved:
        lines = [f"{a['id']} [{a['severity']}] ({a['ledger_id']}) {a['title']}",
                 istem(f"  Yer: {a['location'] or 'belirtilmemis'}", f"  Location: {a['location'] or 'unspecified'}"),
                 f"  {label}: {a['action']}"]
        if a["author_input"]:
            lines.append(istem(f"  Yazarın verdiği bilgi (bunu kullan): {a['author_input']}",
                               f"  Information from the author (use this): {a['author_input']}"))
        elif a["author_question"]:
            lines.append(istem(f"  Yazar bilgisi YOK: gereken yere [YAZAR: {a['author_question']}] notu bırak.",
                               f"  Author information missing: leave [YAZAR: {a['author_question']}] where needed."))
        if a.get("note"):
            lines.append(istem(f"  Yazarın notu (uygularken dikkate al): {a['note']}",
                               f"  Author's note (consider when applying): {a['note']}"))
        if a.get("protected"):
            lines.append(istem("  Korunacak cümleler (onaylı maddelerle eklendi; harfi harfine koru, silme, değiştirme):",
                               "  Protected sentences (added by approved items, keep them verbatim):"))
            lines += [f"    - «{s}»" for s in a["protected"]]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


# --- revizyon -----------------------------------------------------------------
def revise(run_dir: pathlib.Path, n: int, approved: list[dict], cfg: dict, out=print, *,
           draft: str | None = None, tag: str = "") -> str:
    """Onaylı planı uygular; revize metni döndürür (plan boşsa taslak aynen).
    tag: aynı turdaki ek revizyonlar (yazar bilgisi sonradan girildiğinde) için dosya eki."""
    meta = load_run(run_dir)
    rd = round_dir(run_dir, n)
    if draft is None:
        draft = read(rd / f"draft{meta['draft_suffix']}")
    if not approved:
        (rd / f"revision{tag}.md").write_text(_("Onaylı plan maddesi yok; taslak değişmedi.\n",
                                               "There were no approved plan items. The draft is unchanged.\n"),
                                             encoding="utf-8")
        return draft
    name = meta["draft_name"]
    # Demo adaptörü eylem satırını sabit etiketle ayrıştırır.
    prompt = render("reviser", {"draft_filename": name, "brief": read(brief_path(run_dir, n)),
                                "plan": plan_text(approved)})
    (rd / "prompts").mkdir(exist_ok=True)
    (rd / "prompts" / f"reviser{tag}.md").write_text(prompt, encoding="utf-8")
    out(_(f"Düzeltici çalışıyor ({len(approved)} madde)...", f"Running reviser ({len(approved)} item(s))..."))
    # Revizör her zaman düzenleme kipinde çağrılır (elle yazılan YAML'da edit eksik olsa da); dosya
    # düzenleyemeyen adaptör bu kipte precheck'te reddedilir.
    reviser = {**cfg["reviser"], "edit": True}
    res = call_with_retry(make_adapter(reviser, cfg), prompt, cfg["timeouts"]["reviser"],
                          retries=cfg.get("retries", 1), raw_dir=rd / "raw", label=f"reviser{tag}",
                          files={name: draft}, keep_workdir=True)
    prev = (load_json(rd / "round.json", {}).get("reviser_s") or 0) if tag else 0
    update_round_meta(rd, reviser_s=round(prev + res.duration_s, 2),
                      **{f"reviser{tag}": {"model": res.model, "effort": res.effort, "ok": res.ok,
                                           "error": res.error, "attempts": res.attempts, "usage": res.usage}})
    if not res.ok:
        raise RuntimeError(_(f"düzeltici başarısız: {res.error}", f"reviser failed: {res.error}"))
    extra = [f for f in res.workdir_files if f != name]
    revised = (pathlib.Path(res.workdir_copy) / name).read_text(encoding="utf-8")
    kinds = {"yazar": _("yazar bilgisi", "author input"), "kisaltma": _("kısaltma", "shortening"),
             "bitis": _("bitiş kısaltması", "final shortening")}
    kind = next((v for k, v in kinds.items() if tag.strip("-").startswith(k)), "")
    title = (_("düzeltme raporu", "revision report") if not tag else
             _(f"ek düzeltme raporu ({tag.strip('-')}, {kind})", f"additional revision report ({tag.strip('-')}, {kind})"))
    report = [_(f"# Tur {n} — {title}", f"# Round {n} — {title}"), "", res.text.strip(), ""]
    if extra:
        report += [_(f"UYARI: düzeltici çalışma klasöründe fazladan dosya bıraktı (yok sayıldı): {extra}",
                     f"WARNING: the reviser left extra files in the working directory (ignored): {extra}"), ""]
    if revised == draft:
        report += [_("UYARI: taslak değişmedi.", "WARNING: the draft is unchanged."), ""]
    (rd / f"revision{tag}.md").write_text("\n".join(report), encoding="utf-8")
    out(_(f"  düzeltici: tamam · {res.duration_s:.0f} sn · deneme {res.attempts}",
          f"  reviser: done · {res.duration_s:.0f} s · attempt {res.attempts}"))
    return revised


def write_diff(rd: pathlib.Path, before: str, after: str, name: str, filename: str = "changes.diff") -> int:
    diff = list(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                     fromfile=f"{rd.name}/{name}", tofile=_(f"sonraki/{name}", f"next/{name}")))
    (rd / filename).write_text("".join(diff), encoding="utf-8")
    return sum(1 for ln in diff if ln[:1] in "+-" and ln[:3] not in ("+++", "---"))


# --- yazar bilgisi bekleme ----------------------------------------------------------
def waiting_for_author(open_blocking: list[str], editor: dict, approved: list[dict]) -> list[dict]:
    """Açık kritik/önemli kayıtların HEPSİ yalnızca yazar bilgisi bekliyorsa (bu turun planı
    author_input_needed soruyor ve kullanıcı author_input'u boş bıraktı) onları döndürür; değilse []."""
    if not open_blocking:
        return []
    items = {it["ledger_id"]: it for it in editor["items"]}
    by_lid = {a["ledger_id"]: a for a in approved}
    waiting = []
    for lid in open_blocking:
        a, it = by_lid.get(lid), items.get(lid)
        question = ((it or {}).get("plan") or {}).get("author_input_needed")
        if not (a and question and not a["author_input"]):
            return []
        waiting.append({"ledger_id": lid, "plan_id": a["id"], "severity": a["severity"],
                        "title": a["title"], "question": question})
    return waiting


def awaiting_message(run_dir: pathlib.Path, waiting: list[dict], n: int, out=print) -> int:
    rel = gosterim_yolu(round_dir(run_dir, n))
    out(_("\nYazar bilgisi bekleniyor: açık kritik/önemli kayıtların hepsi yalnızca sizin bilginizi bekliyor.",
          "\nAwaiting author input: all open critical or major records are waiting only for your input."))
    out(_("Yeni hakem turu başlatılmadı. Eksik bilgiler:", "No new review round started. Missing information:"))
    for w in waiting:
        out(f"  - {w['plan_id']} · {w['ledger_id']} [{deger(w['severity'])}] {w['title']}\n"
            + _(f"      Soru: {w['question']}", f"      Question: {w['question']}"))
    out(_(f"Bilgileri {rel}/decisions.yaml → ilgili maddenin author_input alanına yazıp "
          f"theaipanel continue {run_dir.name} çalıştırın.",
          f"Enter the information in author_input for the relevant item in {rel}/decisions.yaml, then run "
          f"theaipanel continue {run_dir.name}."))
    out(_(f"Bilgi vermeden bitirmek için: theaipanel finish {run_dir.name}",
          f"To finish without supplying the information: theaipanel finish {run_dir.name}"))
    return 0


def resume_author_input(run_dir: pathlib.Path, cfg: dict, out=print) -> bool:
    """Bekleme durumunda girilen yazar bilgilerini uygular. True → normal akışa dönülebilir."""
    meta = load_run(run_dir)
    info = meta["awaiting_author"]
    n = info["round"]
    rd = round_dir(run_dir, n)
    editor = load_json(rd / "editor.json")
    approved, _user, _new_items = parse_decisions(rd, editor, auto=meta["gate"] == "auto")
    waiting_ids = {w["ledger_id"] for w in info["items"]}
    approved_ids = {a["ledger_id"] for a in approved}
    filled = [a for a in approved if a["ledger_id"] in waiting_ids and a["author_input"]]
    rejected = [lid for lid in waiting_ids if lid not in approved_ids]  # kullanıcı sonradan ret dedi
    remaining = [w for w in info["items"]
                 if w["ledger_id"] in approved_ids and w["ledger_id"] not in {a["ledger_id"] for a in filled}]
    if not filled and not rejected:
        awaiting_message(run_dir, remaining, n, out)
        return False
    if rejected:
        ledger = load_json(run_dir / "ledger.json", [])
        apply_user(ledger, n, [{"ledger_id": lid, "decision": "ret"} for lid in rejected])
        write_json(run_dir / "ledger.json", ledger)
        _kararlar_gunlugu(run_dir, rd, n, [{"ledger_id": lid, "decision": "ret"} for lid in rejected], [],
                          adim="yazar_bilgisi")
    k = info.get("resumes", 0) + 1
    tag = f"-yazar{k}"
    if filled:
        draft_path = round_dir(run_dir, n + 1) / f"draft{meta['draft_suffix']}"
        before = read(draft_path)
        after = revise(run_dir, n, filled, cfg, out=out, draft=before, tag=tag)
        report_protection(run_dir, n, filled, rd / f"revision{tag}.md", after, out)
        changed = write_diff(rd, before, after, meta["draft_name"], filename=f"changes{tag}.diff")
        write_draft(draft_path, after)
        out(_(f"  {changed} satır değişti → {rd.name}/changes{tag}.diff",
              f"  {changed} lines changed → {rd.name}/changes{tag}.diff"))
    ledger = load_json(run_dir / "ledger.json", [])
    for e in ledger:
        for a in filled:
            if e["id"] == a["ledger_id"]:
                h = next(h for h in e["history"] if h["round"] == n)
                h.update(author_input=a["author_input"], applied=True, awaiting_author=False)
    write_json(run_dir / "ledger.json", ledger)
    if filled:
        _kararlar_gunlugu(run_dir, rd, n, [{"ledger_id": a["ledger_id"], "decision": "kabul"} for a in filled], [],
                          adim="yazar_bilgisi")
    if remaining:
        meta["awaiting_author"] = dict(info, items=remaining, resumes=k)
    else:
        meta.pop("awaiting_author")
    write_json(run_dir / "run.json", meta)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name} r{n:02d}: yazar bilgisi ({len(filled)} uygulandı, {len(rejected)} ret)",
                           f"{run_dir.name} r{n:02d}: author input ({len(filled)} applied, {len(rejected)} rejected)"))
    if remaining:
        awaiting_message(run_dir, remaining, n, out)
        return False
    return True


def _kararlar_gunlugu(run_dir: pathlib.Path, rd: pathlib.Path, n: int, user: list[dict], new_items: list[dict], *,
                      otomatik: bool = False, adim: str | None = None) -> None:
    """Deftere işlenen kullanıcı kararlarını karar günlüğüne ekler (defter yazıldıktan sonra)."""
    karar = rd / "decisions.yaml"
    gunluk.ekle(run_dir, "kararlar_uygulandi", tur=n, adim=adim,
                kabul=sorted({u["ledger_id"] for u in user if u.get("decision") == "kabul"}),
                ret=sorted({u["ledger_id"] for u in user if u.get("decision") == "ret"}),
                kendi_maddeler=[m["ledger_id"] for m in new_items] or None,
                otomatik=True if otomatik else None,
                decisions_sha256=sha256(karar) if karar.is_file() else None)


# --- kısaltma ---------------------------------------------------------------------
def _append(path: pathlib.Path, line: str) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def report_protection(run_dir: pathlib.Path, n: int, approved: list[dict], report: pathlib.Path, text: str,
                      out=print) -> None:
    """Bir revizyonun (normal ya da yazar bilgisiyle ek) raporladığı cümleleri korunan listeye işler;
    uyarı ve bilgileri ekrana ve revizyon raporuna yazar."""
    for kind, msg in update_protected(run_dir, n, approved, read(report), text):
        label = _("UYARI", "WARNING") if kind == "uyari" else _("BİLGİ", "INFO")
        out(f"  {label}: {msg}")
        _append(report, f"{label}: {msg}")


def run_shortening(run_dir: pathlib.Path, n: int, text: str, item: dict, cfg: dict, out=print) -> dict:
    limit = word_limit_for_round(load_run(run_dir), n)
    rd = round_dir(run_dir, n)
    out(_(f"Kısaltma: {item['id']} ({item['ledger_id']})", f"Shortening: {item['id']} ({item['ledger_id']})"))
    # Kullanıcının kısaltma maddesine eklediği talimat, orkestratörün ürettiği metin çıkarılarak korunur.
    default = next((o["action"] for o in load_json(rd / "round.json", {}).get("orchestrator_items") or []
                    if o["ledger_id"] == item["ledger_id"]), "")
    user_extra = " ".join(item["action"].replace(default, " ").split()) if default else ""
    res = shorten(run_dir, n, text, item, limit,
                  lambda items, draft, tag: revise(run_dir, n, items, cfg, out=out, draft=draft, tag=tag), out,
                  user_extra=user_extra)
    update_round_meta(rd, shortening={**{k: res[k] for k in ("status", "missing", "calls", "words")},
                                      "dropped_before": [e["sentence"] for e in res.get("dropped", [])]})
    return res


def shortening_blocked(run_dir: pathlib.Path, n: int, item: dict, res: dict, out=print) -> int:
    """Korunan cümle iki denemede de silindi: kısaltma uygulanmadı, kullanıcıya sorulur."""
    ledger = load_json(run_dir / "ledger.json", [])
    for e in ledger:
        if e["id"] == item["ledger_id"]:
            e["status"] = "beklemede"
            next(h for h in e["history"] if h["round"] == n).update(applied=False, shortening_blocked=res["missing"])
    write_json(run_dir / "ledger.json", ledger)
    meta = load_run(run_dir)
    meta["awaiting_shortening"] = {"round": n, "plan_id": item["id"], "ledger_id": item["ledger_id"],
                                   "missing": res["missing"]}
    write_json(run_dir / "run.json", meta)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name} r{n:02d}: kısaltma durduruldu (korunan cümle)",
                           f"{run_dir.name} r{n:02d}: shortening blocked (protected sentence)"))
    rel = gosterim_yolu(round_dir(run_dir, n))
    out(_("\nKısaltma uygulanmadı: düzeltici iki denemede de korunan cümleleri sildi:",
          "\nShortening was discarded because the reviser removed protected sentences in both attempts:"))
    for s in res["missing"]:
        out(f"  - «{s}»")
    out(_("Diğer onaylı maddeler uygulandı; yeni hakem turu başlatılmadı.",
          "The other approved items were applied. No new review round started."))
    out(_(f"Seçenekler ({rel}/decisions.yaml → {item['id']}):", f"Options ({rel}/decisions.yaml → {item['id']}):"))
    out(_("  - decision: ret  → kısaltmadan vazgeç, döngü devam etsin",
          "  - decision: ret  → skip shortening and continue the review loop"))
    out(_("  - action'i düzenleyip (or. neyin kısaltılacağını belirterek) kabul bırakın → kısaltma yeniden denenir",
          "  - edit action (for example, specify what to shorten) and keep decision: kabul → retry shortening"))
    out(_(f"Sonra: theaipanel continue {run_dir.name}", f"Then: theaipanel continue {run_dir.name}"))
    return 5


def resume_shortening(run_dir: pathlib.Path, cfg: dict, out=print) -> int | None:
    """None → normal akışa dönülebilir; aksi hâlde çıkış kodu."""
    meta = load_run(run_dir)
    info = meta["awaiting_shortening"]
    n = info["round"]
    rd = round_dir(run_dir, n)
    editor = load_json(rd / "editor.json")
    ledger = load_json(run_dir / "ledger.json", [])
    approved, user, _new_items = parse_decisions(rd, editor, auto=meta["gate"] == "auto", ledger=ledger)
    item = next((a for a in approved if a["ledger_id"] == info["ledger_id"]), None)
    draft_path = round_dir(run_dir, n + 1) / f"draft{meta['draft_suffix']}"
    if item is None:  # kullanıcı reddetti
        apply_user(ledger, n, [u for u in user if u["ledger_id"] == info["ledger_id"]])
        write_json(run_dir / "ledger.json", ledger)
        _kararlar_gunlugu(run_dir, rd, n, [u for u in user if u["ledger_id"] == info["ledger_id"]], [],
                          adim="kisaltma")
        out(_(f"Kısaltma reddedildi ({info['plan_id']}); döngü devam ediyor.",
              f"Shortening rejected ({info['plan_id']}). Continuing the review loop."))
    else:
        before = read(draft_path)
        res = run_shortening(run_dir, n, before, item, cfg, out)
        if res["status"] == "protected_failed":
            return shortening_blocked(run_dir, n, item, res, out)
        write_draft(draft_path, res["text"])
        write_diff(rd, before, res["text"], meta["draft_name"], filename="changes-kisaltma.diff")
        for e in ledger:
            if e["id"] == info["ledger_id"]:
                e["status"] = "acik"
                next(h for h in e["history"] if h["round"] == n).update(applied=True)
        write_json(run_dir / "ledger.json", ledger)
        _kararlar_gunlugu(run_dir, rd, n, [{"ledger_id": info["ledger_id"], "decision": "kabul"}], [], adim="kisaltma")
    meta = load_run(run_dir)
    meta.pop("awaiting_shortening")
    write_json(run_dir / "run.json", meta)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name} r{n:02d}: kısaltma kararı uygulandı",
                           f"{run_dir.name} r{n:02d}: shortening decision applied"))
    if load_json(rd / "round.json", {}).get("final"):
        reason = _("kısaltma kararı sonrası çalışma bitti (son tur)", "work ended after the shortening decision (final round)")
        return final_length_gate(run_dir, n, draft_path, reason, cfg, out)
    return None


# --- ana akış -----------------------------------------------------------------
def finish_run(run_dir: pathlib.Path, cfg: dict, out=print) -> int:
    """panel finish: run'ı açık maddelerle bitirir; son taslak en son üretilen taslaktır."""
    meta = load_run(run_dir)
    if meta.get("finished"):
        out(read(run_dir / "summary.md"))
        return 0
    accept = meta.pop("awaiting_final_acceptance", None)
    if accept:  # son kabul: panelin kendi bitiş nedeniyle biter
        final_draft = run_dir / accept["final_draft"]
        if sha256(final_draft) != accept["sha256"]:
            out(_(f"BİLGİ: {accept['final_draft']} son-kabul.md yazıldıktan sonra değişmiş; değişmiş hâli kabul ediliyor.",
                  f"INFO: {accept['final_draft']} changed after son-kabul.md was written. Accepting the updated draft."))
        meta["final_accepted"] = datetime.datetime.now().isoformat(timespec="seconds")
        write_json(run_dir / "run.json", meta)
        gunluk.ekle(run_dir, "son_kabul_verildi", taslak=accept["final_draft"], sha256=sha256(final_draft))
        out(_("Son kabul verildi.", "Final draft accepted."))
        finish(run_dir, final_draft, accept["reason"], cfg, out, show_diffs=False)
        return 0
    pending = meta.pop("awaiting_brief_review", None)
    if pending:
        write_json(run_dir / "run.json", meta)
        out(_(f"UYARI: görev tanımı v{pending['version']} hiçbir turda incelenmedi; kullanıcı isteğiyle eski "
              f"değerlendirmeyle bitiriliyor.",
              f"WARNING: no round reviewed brief v{pending['version']}. Finishing with the previous review as requested."))
        reason = _(f"{pending['reason']}; görev tanımı v{pending['version']} incelenmeden kullanıcı isteğiyle bitirildi",
                   f"{pending['reason']}, finished as requested without review of brief v{pending['version']}")
        finish(run_dir, run_dir / pending["final_draft"], reason, cfg, out)
        return 0
    n = latest_round(run_dir)
    final_draft = round_dir(run_dir, n) / f"draft{meta['draft_suffix']}"
    meta.pop("awaiting_author", None)
    meta.pop("awaiting_decision", None)
    if meta.pop("awaiting_final_length", None):
        out(_("UYARI: son taslak uzunluk sınırını aşıyor; kullanıcı isteğiyle bitiriliyor.",
              "WARNING: the final draft exceeds the word limit. Finishing as requested."))
    write_json(run_dir / "run.json", meta)
    finish(run_dir, final_draft, _("kullanıcı tarafından bitirildi (panel finish)", "finished by the author (panel finish)"),
           cfg, out)
    return 0


def last_revision_diffs(run_dir: pathlib.Path, final_draft: pathlib.Path) -> list[pathlib.Path]:
    """Son taslağı üreten turun diff'leri (changes.diff ve varsa changes-yazarN.diff)."""
    k = round_no(final_draft.parent)
    rd = round_dir(run_dir, k - 1)
    if k < 2 or not rd.exists():
        return []
    main = [rd / "changes.diff"] if (rd / "changes.diff").exists() else []
    return main + sorted(rd.glob("changes-yazar*.diff"))


def final_length_gate(run_dir: pathlib.Path, n: int, final_draft: pathlib.Path, reason: str, cfg: dict,
                      out=print) -> int:
    """Bitiş: son taslak sınırı aşıyorsa korunan cümle denetimli kısaltma (hedef = sınırın kendisi).
    Sınıra inilirse run biter; inilemezse bitmez ve kullanıcıya sorulur (awaiting_final_length)."""
    meta = load_run(run_dir)
    pending = pending_version(meta, n)
    if pending:
        return brief_pending_gate(run_dir, n, pending, final_draft, reason, out)
    limit = word_limit_for_round(meta, n)          # bitirilen turun brief'indeki sınır
    text = read(final_draft)
    words = count_words(text)
    if not limit or words <= limit:
        return conclude(run_dir, final_draft, reason, cfg, out)
    ledger = load_json(run_dir / "ledger.json", [])
    rec = length_record(ledger)
    if rec and any(h.get("user_decision") == "ret" for h in rec["history"]):
        out(_(f"UYARI: son taslak {words}/{limit} kelime; kısaltmayı daha önce reddettiniz, çalışma bitiyor.",
              f"WARNING: the final draft is {words}/{limit} words. You previously declined shortening, so the work is ending."))
        return conclude(run_dir, final_draft, reason, cfg, out)
    check_length(ledger, n, words, limit, f"I-{next_ledger_no(ledger):03d}")
    rec = length_record(ledger)
    write_json(run_dir / "ledger.json", ledger)
    out(_(f"\nBitiş denetimi: son taslak {words} kelime, sınır {limit}. Kısaltma (hedef {limit}) çalışıyor...",
          f"\nFinal length check: the draft has {words} words and the limit is {limit}. Shortening to {limit} words..."))
    item = {"id": "P-SON", "ledger_id": rec["id"], "severity": rec["severity"], "title": rec["title"],
            "action": "", "location": istem("Tüm metin", "Entire draft"), "author_question": None, "author_input": ""}
    rd = round_dir(run_dir, n)
    try:
        res = shorten(run_dir, n, text, item, limit,
                      lambda items, draft, tag: revise(run_dir, n, items, cfg, out=out, draft=draft, tag=tag), out,
                      target=limit, tag="-bitis")
    except RuntimeError as e:   # revizör çağrısı başarısız (ör. kullanım sınırı): bitiş kısaltması yeniden denenir
        meta = load_run(run_dir)
        meta["awaiting_final_length"] = {"round": n, "final_draft": final_draft.relative_to(run_dir).as_posix(),
                                         "reason": reason, "status": "cagri_hatasi", "words": words, "missing": []}
        write_json(run_dir / "run.json", meta)
        write_summary(run_dir)
        out(_(f"{e}\nBitiş kısaltması yapılamadı. Tekrar denemek için: theaipanel continue {run_dir.name}",
              f"{e}\nFinal shortening could not run. To retry: theaipanel continue {run_dir.name}"))
        return 1
    update_round_meta(rd, final_shortening={**{k: res[k] for k in ("status", "missing", "calls", "words")},
                                            "before": words,
                                            "dropped_before": [e["sentence"] for e in res.get("dropped", [])]})
    if res["status"] == "ok":
        write_draft(final_draft, res["text"])
        write_diff(rd, text, res["text"], meta["draft_name"], filename="changes-bitis.diff")
        out(_(f"\n--- Bitiş kısaltmasının diff'i: {rd.name}/changes-bitis.diff ({words} → {res['words']} kelime)",
              f"\n--- Final shortening diff: {rd.name}/changes-bitis.diff ({words} → {res['words']} words)"))
        out(read(rd / "changes-bitis.diff").rstrip() or _("(değişiklik yok)", "(no changes)"))
        check_length(ledger, n, res["words"], limit, rec["id"])
        write_json(run_dir / "ledger.json", ledger)
        meta = load_run(run_dir)
        meta.pop("awaiting_final_length", None)
        write_json(run_dir / "run.json", meta)
        return conclude(run_dir, final_draft, reason, cfg, out)
    meta = load_run(run_dir)
    meta["awaiting_final_length"] = {"round": n, "final_draft": final_draft.relative_to(run_dir).as_posix(),
                                     "reason": reason, "status": res["status"], "words": res["words"],
                                     "missing": res["missing"]}
    write_json(run_dir / "run.json", meta)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name}: bitiş kısaltması başarısız ({res['status']})",
                           f"{run_dir.name}: final shortening failed ({res['status']})"))
    why = (_("korunan cümleler silinmeden sınıra inilemedi", "meeting the limit would remove protected sentences")
           if res["status"] == "protected_failed"
           else _(f"{res['calls']} denemede sınıra inilemedi ({res['words']}/{limit})",
                  f"the limit was still exceeded after {res['calls']} attempts ({res['words']}/{limit})"))
    out(_(f"\nÇalışma bitmedi: {why}.", f"\nWork still open: {why}."))
    for s in res["missing"]:
        out(_(f"  silinen korunan cümle: «{s}»", f"  removed protected sentence: «{s}»"))
    out(_(f"Seçenekler: theaipanel continue {run_dir.name} (bitiş kısaltmasını yeniden dener) ya da "
          f"theaipanel finish {run_dir.name} (sınır aşılmış hâliyle bitirir).",
          f"To retry final shortening, run theaipanel continue {run_dir.name}. To finish over the limit, run "
          f"theaipanel finish {run_dir.name}."))
    return 6


def brief_pending_gate(run_dir: pathlib.Path, n: int, version: dict, final_draft: pathlib.Path, reason: str,
                       out=print) -> int:
    """Panel bitmek üzere ama brief'in tur n'den sonra geçerli bir sürümü hiçbir turda incelenmedi
    (tur sınırı dolduğu için yeni tur açılamıyor). Run bitmez; kullanıcı açıkça seçer."""
    meta = load_run(run_dir)
    meta["awaiting_brief_review"] = {"round": n, "version": version["version"], "reason": reason,
                                     "final_draft": final_draft.relative_to(run_dir).as_posix()}
    write_json(run_dir / "run.json", meta)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name}: görev tanımı v{version['version']} incelenmedi, karar bekleniyor",
                           f"{run_dir.name}: brief v{version['version']} unreviewed, awaiting decision"))
    return brief_pending_message(run_dir, meta["awaiting_brief_review"], out)


def brief_pending_message(run_dir: pathlib.Path, info: dict, out=print) -> int:
    v, n = info["version"], info["round"]
    out(_(f"\nÇalışma bitmedi: görev tanımı v{v} tur {n + 1}'den itibaren geçerli, ama hiçbir hakem turu bu sürümü "
          f"görmedi. Tur {n}'in değerlendirmesi eski görev tanımına göre ({info['reason']}); yeni şartların "
          f"sağlandığı sınanmadı.",
          f"\nWork still open: brief v{v} takes effect in round {n + 1} and has yet to be reviewed. Round {n} used "
          f"the previous brief ({info['reason']}), so the new requirements still need verification."))
    out(_("Seçenekler:", "Options:"))
    out(_(f"  - theaipanel continue {run_dir.name} --brief-round  → max_rounds bir artar, tur {n + 1} "
          f"görev tanımı v{v} ile çalışır",
          f"  - theaipanel continue {run_dir.name} --brief-round  → increase max_rounds by one and review brief v{v} "
          f"in round {n + 1}"))
    out(_(f"  - theaipanel finish {run_dir.name}  → görev tanımı v{v} incelenmeden, tur {n}'in değerlendirmesiyle bitirir",
          f"  - theaipanel finish {run_dir.name}  → finish with the round {n} review and leave brief v{v} unreviewed"))
    return 8


def conclude(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str, cfg: dict, out=print) -> int:
    """Panelin kendi bitişi (durma kuralı, max_rounds, değişiklik yok). gate: auto → hemen biter;
    manual → son-kabul.md yazılır ve run kullanıcının kabulünü bekler (theaipanel finish).
    Son sınav hakemi bu çalışmada açıksa önce o çalışır (sonucu son-kabul.md'de görünür)."""
    from .holdout import maybe_run_at_conclusion
    maybe_run_at_conclusion(run_dir, final_draft, cfg, out)
    if load_run(run_dir)["gate"] == "auto":
        finish(run_dir, final_draft, reason, cfg, out)
        return 0
    return request_final_acceptance(run_dir, final_draft, reason, out)


def _fenced(path: pathlib.Path) -> list[str]:
    text = read(path).rstrip()
    return ["```diff", text, "```", ""] if text else [_("(değişiklik yok)", "(no changes)"), ""]


def write_final_review(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str) -> pathlib.Path:
    """son-kabul.md: son revizyonun ve kısaltmaların öncesi/sonrası farkı, korunan cümlelerin durumu,
    kalan [YAZAR] işaretleri ve açık maddeler."""
    meta = load_run(run_dir)
    k = round_no(final_draft.parent)
    rd = round_dir(run_dir, k - 1)
    text = read(final_draft)
    words, limit = count_words(text), word_limit_for_round(meta, max(k - 1, 1))
    rmeta = load_json(rd / "round.json", {}) if rd.exists() else {}
    rel = lambda p: p.relative_to(run_dir).as_posix()
    limit_text = _(f", sınır {limit}", f", limit {limit}") if limit else ""
    over_limit = _(" — SINIR AŞILDI", " — OVER LIMIT") if limit and words > limit else ""
    L = [_(f"# Son kabul — {run_dir.name}", f"# Final acceptance — {run_dir.name}"), "",
         _(f"**Panelin bitiş nedeni:** {reason}  ", f"**Why the panel stopped:** {reason}  "),
         _(f"**Son taslak:** `{rel(final_draft)}` ({words} kelime{limit_text}{over_limit})  ",
           f"**Final draft:** `{rel(final_draft)}` ({words} words{limit_text}{over_limit})  "),
         _(f"**Kabul:** `theaipanel finish {run_dir.name}` → çalışma \"bitti\" olur ve son taslak "
           f"`son-metin{meta['draft_suffix']}` olarak kopyalanır.",
           f"**Accept:** `theaipanel finish {run_dir.name}` → marks the work as finished and copies the final draft "
           f"to `son-metin{meta['draft_suffix']}`."), "",
         _("Kabul etmeden önce aşağıdaki farkları okuyun. Özellikle kısaltma, onaylı plan maddelerinin dışında "
           "metin silebilir. Bir değişikliği istemiyorsanız son taslağı elle düzeltip sonra kabul edin (web arayüzünde: "
           "\"Son taslağı düzenle\" düğmesi).",
           "Read the diffs below before accepting. Shortening can remove text beyond the approved plan items. "
           "If you want to undo a change, edit the final draft before accepting."), ""]

    L += [_("## 1. Son düzeltme (onaylı maddeler)", "## 1. Latest revision (approved items)"), ""]
    if (rd / "changes.diff").exists():
        both = (rd / "changes-kisaltma.diff").exists()
        suffix = _(" (aşağıdaki kısaltma dahil)", " (includes the shortening below)") if both else ""
        L += [_(f"`{rel(rd / 'changes.diff')}` — tur {k - 1} taslağı → sonraki taslak{suffix}",
                f"`{rel(rd / 'changes.diff')}` — round {k - 1} draft → next draft{suffix}"), ""] + _fenced(rd / "changes.diff")
        for p in sorted(rd.glob("changes-yazar*.diff")):
            L += [_(f"`{rel(p)}` — yazar bilgisiyle ek düzeltme", f"`{rel(p)}` — additional revision with author input"),
                  ""] + _fenced(p)
    else:
        L += [_("Son taslak bir düzeltmeyle üretilmedi.", "The final draft was produced without a revision."), ""]

    L += [_("## 2. Kısaltma", "## 2. Shortening"), ""]
    shortened = False
    for name, what, key in (("changes-kisaltma.diff", _("turdaki kısaltma (plan maddesi)", "round shortening (plan item)"),
                             "shortening"),
                            ("changes-bitis.diff", _("bitiş kısaltması (otomatik)", "final shortening (automatic)"),
                             "final_shortening")):
        if (rd / name).exists():
            shortened = True
            info = rmeta.get(key) or {}
            stat = (_(f" — {info.get('before', '?')} → {info['words']} kelime",
                      f" — {info.get('before', '?')} → {info['words']} words") if info.get("words") else "")
            L += [f"`{rel(rd / name)}` — {what}{stat}", ""] + _fenced(rd / name)
    if not shortened:
        L += [_("Kısaltma yapılmadı.", "No shortening was done."), ""]

    L += [_("## 3. Korunan cümleler", "## 3. Protected sentences"), ""]
    protected = load_protected(run_dir)
    if protected:
        L += [_("| Durum | Madde | Tur | Cümle |", "| Status | Item | Round | Sentence |"), "|---|---|---|---|"]
        for e in protected:
            ok = present(e["sentence"], text)
            status = _("metinde", "present") if ok else _("**EKSİK**", "**MISSING**")
            L.append(f"| {status} | {e['plan_id']} | {e['round']} | «{e['sentence']}» |")
        L.append("")
    else:
        L += [_("Korunan cümle kaydı yok.", "No protected sentences recorded."), ""]
    dropped = [s for key in ("shortening", "final_shortening") for s in (rmeta.get(key) or {}).get("dropped_before", [])]
    if dropped:
        L += [_("Kısaltmadan önce metinde bulunmadığı için listeden düşenler:",
                "Removed from the list because they were missing before shortening:"), ""]
        L += [f"- «{s}»" for s in dropped] + [""]

    unverified = unverified_changes(run_dir, final_draft)
    if unverified:
        L += [_("**Hakemlerce sınanmayan kritik/önemli değişiklikler** (son turda uygulandı; doğrulama turu için "
                f"`theaipanel continue {run_dir.name} --verify-round`):",
                "**Unverified critical or major changes** (applied in the last round, to verify run "
                f"`theaipanel continue {run_dir.name} --verify-round`):"), ""]
        L += [f"- {u}" for u in unverified] + [""]

    markers = author_markers(text)
    L += [_("## 4. Kalan [YAZAR] işaretleri", "## 4. Remaining [YAZAR] markers"), ""]
    L += ([f"- {m}" for m in markers] or [_("Yok.", "None.")]) + [""]
    open_items = [e for e in load_json(run_dir / "ledger.json", []) if e["status"] in ("acik", "beklemede")]
    L += [_("## 5. Açık ya da beklemede kayıtlar", "## 5. Open or pending records"), ""]
    L += [f"- {e['id']} [{deger(e['severity'])}, {deger(e['status'])}] {e['title']}" for e in open_items] or [_("Yok.", "None.")]
    from .holdout import final_review_lines
    holdout = final_review_lines(run_dir, final_draft)
    if holdout:
        L += [""] + holdout
    path = run_dir / "son-kabul.md"
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    return path


def unverified_changes(run_dir: pathlib.Path, final_draft: pathlib.Path,
                       blocking=("kritik", "major")) -> list[str]:
    """Son taslağı üreten turda uygulanıp hiçbir hakemin görmediği kritik/major plan maddeleri."""
    n = round_no(final_draft.parent) - 1
    found = []
    for e in load_json(run_dir / "ledger.json", []):
        h = next((h for h in e.get("history", []) if h["round"] == n), None)
        if (h and h.get("applied") and h.get("user_decision") == "kabul" and e["severity"] in blocking
                and e.get("source") != "orkestrator"):
            found.append(f"{h.get('plan_id') or '?'} ({e['id']}, {deger(e['severity'])}) {e['title']}")
    return found


def request_final_acceptance(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str, out=print) -> int:
    """gate: manual → run bitmez; son-kabul.md yazılır, kullanıcı theaipanel finish ile kabul eder."""
    write_final_review(run_dir, final_draft, reason)
    meta = load_run(run_dir)
    meta["awaiting_final_acceptance"] = {"final_draft": final_draft.relative_to(run_dir).as_posix(), "reason": reason,
                                         "sha256": sha256(final_draft),
                                         "unverified": unverified_changes(run_dir, final_draft),
                                         "requested": datetime.datetime.now().isoformat(timespec="seconds")}
    write_json(run_dir / "run.json", meta)
    gunluk.ekle(run_dir, "son_kabul_istendi", tur=round_no(final_draft.parent), neden=reason)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name}: son kabul bekleniyor ({reason})",
                           f"{run_dir.name}: awaiting final acceptance ({reason})"))
    for diff in last_revision_diffs(run_dir, final_draft):
        rel = diff.relative_to(run_dir).as_posix()
        out(_(f"\n--- Son düzeltmenin diff'i: {rel}", f"\n--- Latest revision diff: {rel}"))
        out(read(diff).rstrip() or _("(değişiklik yok)", "(no changes)"))
    markers = author_markers(read(final_draft))
    if markers:
        out(_(f"\nUYARI: son taslakta {len(markers)} [YAZAR] işareti kaldı:",
              f"\nWARNING: {len(markers)} [YAZAR] marker(s) remain in the final draft:"))
        for m in markers:
            out(f"  - {m}")
    return final_acceptance_message(run_dir, meta["awaiting_final_acceptance"], out)


def final_acceptance_message(run_dir: pathlib.Path, info: dict, out=print) -> int:
    rel = gosterim_yolu(run_dir / "son-kabul.md")
    out(_(f"\nSon kabul bekleniyor: {info['reason']}. Çalışma henüz bitmedi.",
          f"\nAwaiting final acceptance: {info['reason']}. The work is still open."))
    out(_(f"Önce {rel}'yi okuyun (son düzeltmenin ve kısaltmanın farkı, korunan cümleler).",
          f"First read {rel} (revision and shortening diffs, protected sentences)."))
    if info.get("unverified"):
        out(_(f"Son turda uygulanan {len(info['unverified'])} kritik/önemli madde hiçbir hakem turunda sınanmadı:",
              f"The last round applied {len(info['unverified'])} critical or major item(s) still awaiting review:"))
        for u in info["unverified"]:
            out(f"  - {u}")
        out(_(f"Bir doğrulama turu için: theaipanel continue {run_dir.name} --verify-round "
              f"(max_rounds bir artar, son taslak hakemlere gider)",
              f"For a verification round: theaipanel continue {run_dir.name} --verify-round "
              f"(increases max_rounds by one and sends the final draft to reviewers)"))
    out(_(f"Kabul için: theaipanel finish {run_dir.name}", f"To accept: theaipanel finish {run_dir.name}"))
    return 0


def finish(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str, cfg: dict, out=print, *,
           show_diffs: bool = True) -> None:
    from .holdout import is_enabled, last_result, note
    meta = load_run(run_dir)
    markers = author_markers(read(final_draft))
    holdout_rec = last_result(run_dir, final_draft)
    meta.update(finished=datetime.datetime.now().isoformat(timespec="seconds"), finish_reason=reason,
                final_draft=final_draft.relative_to(run_dir).as_posix(), remaining_author_markers=markers,
                holdout_note=(note(holdout_rec) if holdout_rec else
                              _("açık ama bu taslak için çalışmadı", "enabled but did not run for this draft")
                              if is_enabled(meta, cfg) else _("kapalı", "off")))
    from .summary import silent_reviewers, silent_reviewer_lines
    silent = silent_reviewers(run_dir)
    if silent:
        meta["silent_reviewers"] = silent
    final_text = run_dir / f"son-metin{meta.get('draft_suffix') or final_draft.suffix}"
    shutil.copyfile(final_draft, final_text)
    meta["final_text"] = final_text.name
    write_json(run_dir / "run.json", meta)
    gunluk.ekle(run_dir, "bitti", neden=reason, son_metin=final_text.name, sha256=sha256(final_text))
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name}: bitti ({reason})", f"{run_dir.name}: finished ({reason})"))
    for diff in last_revision_diffs(run_dir, final_draft) if show_diffs else []:
        rel = diff.relative_to(run_dir).as_posix()
        out(_(f"\n--- Son düzeltmenin diff'i: {rel}", f"\n--- Latest revision diff: {rel}"))
        out(read(diff).rstrip() or _("(değişiklik yok)", "(no changes)"))
    if markers:
        out(_(f"\nUYARI: son taslakta {len(markers)} [YAZAR] işareti kaldı:",
              f"\nWARNING: {len(markers)} [YAZAR] marker(s) remain in the final draft:"))
        for m in markers:
            out(f"  - {m}")
    out(_(f"\nÇalışma bitti: {reason}. Son metin: {final_text}", f"\nWork finished: {reason}. Final text: {final_text}"))
    if silent:
        out(_("\nHakem geri bildirimi:", "\nReviewer feedback:"))
        for line in silent_reviewer_lines(silent):
            out(line if line.startswith("- ") else "  " + line)


def continue_run(run_dir: pathlib.Path, cfg: dict, out=print, *, retry_reviewers: bool = False,
                 brief_round: bool = False, verify_round: bool = False, partial_reviewers: bool = False,
                 accept_all: bool = False) -> int:
    """retry_reviewers: editör henüz çalışmadıysa eksik (başarısız) hakemleri yeniden çağırır.
    Hiçbir hakem rapor vermediyse bu kendiliğinden yapılır.
    brief_round: incelenmemiş brief sürümü yüzünden bekleyen run'da max_rounds'u bir artırıp o
    sürümle yeni tur açar.
    verify_round: son kabul beklenirken son taslak için bir doğrulama turu açar (max_rounds bir artar).
    partial_reviewers: başarılı hakem sayısı min_reviewers'ın altındayken turu gelenlerle sürdürür.
    accept_all: karar adımında editörün planındaki, henüz karar verilmemiş bütün maddeleri kabul eder (açık onay);
    bu olmadan dokunulmamış decisions.yaml uygulanmaz."""
    meta = load_run(run_dir)
    if meta.get("finished"):
        out(read(run_dir / "summary.md"))
        return 0
    if meta.get("awaiting_final_acceptance"):
        if not verify_round:
            return final_acceptance_message(run_dir, meta["awaiting_final_acceptance"], out)
        accept = meta.pop("awaiting_final_acceptance")
        k = round_no((run_dir / accept["final_draft"]).parent)
        meta["max_rounds"] = max(meta["max_rounds"], k)
        meta.setdefault("revoked_final_acceptance", []).append(dict(accept, revoked_by="dogrulama-turu"))
        write_json(run_dir / "run.json", meta)
        gunluk.ekle(run_dir, "dogrulama_turu", tur=k, max_rounds=meta["max_rounds"])
        if (run_dir / "son-kabul.md").exists():
            (run_dir / "son-kabul.md").replace(run_dir / f"son-kabul.iptal-dogrulama-tur{k:02d}.md")
        commit_path(run_dir, _(f"{run_dir.name}: doğrulama turu (tur {k}, max_rounds {meta['max_rounds']})",
                               f"{run_dir.name}: verification round (round {k}, max_rounds {meta['max_rounds']})"))
        out(_(f"Son kabul iptal edildi; tur {k} son taslağı doğruluyor (max_rounds {meta['max_rounds']}).",
              f"Final acceptance revoked. Round {k} will verify the final draft (max_rounds {meta['max_rounds']})."))
    if sync_brief_copies(run_dir):
        out(_("BİLGİ: yarım kalan görev tanımı güncellemesi tamamlandı (input/brief.md en son sürümle eşitlendi).",
              "INFO: the interrupted brief update is complete (input/brief.md now matches the latest version)."))
    auto = meta["gate"] == "auto"
    forced = None  # awaiting_decision: aynı turun kararları yeniden işlenir
    if meta.get("awaiting_brief_review"):
        info = meta["awaiting_brief_review"]
        if not brief_round:
            return brief_pending_message(run_dir, info, out)
        meta.pop("awaiting_brief_review")
        meta["max_rounds"] = max(meta["max_rounds"], info["round"] + 1)
        write_json(run_dir / "run.json", meta)
        gunluk.ekle(run_dir, "brief_ek_tur", tur=info["round"] + 1, surum=info["version"],
                    max_rounds=meta["max_rounds"])
        commit_path(run_dir, _(f"{run_dir.name}: görev tanımı v{info['version']} için ek tur (max_rounds {meta['max_rounds']})",
                               f"{run_dir.name}: extra round for brief v{info['version']} (max_rounds {meta['max_rounds']})"))
        out(_(f"max_rounds {meta['max_rounds']} oldu; tur {info['round'] + 1} görev tanımı v{info['version']} ile çalışıyor.",
              f"max_rounds is now {meta['max_rounds']}. Round {info['round'] + 1} will use brief v{info['version']}."))
    if meta.get("awaiting_decision"):
        info = meta["awaiting_decision"]
        if sha256(round_dir(run_dir, info["round"]) / "decisions.yaml") == info["decisions_sha256"]:
            return decision_message(run_dir, info, out)
        forced = info["round"]
    if meta.get("awaiting_final_length"):
        info = meta["awaiting_final_length"]
        return final_length_gate(run_dir, info["round"], run_dir / info["final_draft"], info["reason"], cfg, out)
    if meta.get("awaiting_shortening"):
        try:
            code = resume_shortening(run_dir, cfg, out)
        except GateError as e:
            out(_(f"{e}\nDüzeltip yeniden çalıştırın: theaipanel continue {run_dir.name}",
                  f"{e}\nFix the issue and rerun: theaipanel continue {run_dir.name}"))
            return 4
        except RuntimeError as e:
            out(_(f"{e}\nTekrar denemek için: theaipanel continue {run_dir.name}",
                  f"{e}\nTo retry: theaipanel continue {run_dir.name}"))
            return 1
        if code is not None:
            return code
    if meta.get("awaiting_author"):
        try:
            if not resume_author_input(run_dir, cfg, out):
                return 0
        except GateError as e:
            out(_(f"{e}\nDüzeltip yeniden çalıştırın: theaipanel continue {run_dir.name}",
                  f"{e}\nFix the issue and rerun: theaipanel continue {run_dir.name}"))
            return 4
        except RuntimeError as e:
            out(_(f"{e}\nTekrar denemek için: theaipanel continue {run_dir.name}",
                  f"{e}\nTo retry: theaipanel continue {run_dir.name}"))
            return 1
    while True:
        n = forced or latest_round(run_dir)
        forced = None
        rd = round_dir(run_dir, n)
        if not (rd / "mapping.json").exists():
            run_reviews(run_dir, n, cfg, out=out)
        elif not (rd / "editor.json").exists() and not (rd / "editor_raw.json").exists():
            mapping = load_json(rd / "mapping.json")
            if any(not m["ok"] for m in mapping.values()) and (retry_reviewers or not load_reviews(rd)):
                rerun_failed_reviews(run_dir, n, cfg, out=out)
        retry_reviewers = False
        if recover_gate(run_dir, n, cfg, out=out) and not auto:
            return gate_message(run_dir, n, out)
        if not (rd / "editor.json").exists() and not (rd / "editor_raw.json").exists() and not partial_reviewers:
            mapping = load_json(rd / "mapping.json", {})
            got = len(load_reviews(rd))
            need = min(int(cfg.get("min_reviewers") or 1), len(mapping))
            if 0 < got < need:
                return quorum_message(run_dir, n, mapping, got, need, out)
        partial_reviewers = False
        if not (rd / "editor.json").exists():
            if run_editor(run_dir, n, cfg, out=out) is None:
                what = (_("Editör başarısız", "Editor failed") if load_reviews(rd) else
                        _("Hiçbir hakem rapor vermedi", "No reviewer submitted a report"))
                out(_(f"{what}; ayrıntı {rd}. Tekrar denemek için: theaipanel continue {run_dir.name}",
                      f"{what}. See {rd} for details. To retry: theaipanel continue {run_dir.name}"))
                return 1
            if not auto:
                return gate_message(run_dir, n, out)

        # Kapı geçildi: kullanıcı kararlarını işle ve revize et. Editörün önerisi kendiliğinden uygulanmaz:
        # kullanıcı her plan maddesine karar vermiş, dosyayı düzenlemiş ya da --accept-all demiş olmalı.
        bekleyen = [] if auto else onay_bekleyen_planlar(rd)
        if bekleyen and accept_all:
            bekleyenleri_kabul_et(rd, bekleyen)
            gunluk.ekle(run_dir, "hepsi_kabul", tur=n, plan=bekleyen)
        elif bekleyen:
            return onay_bekliyor_message(run_dir, n, bekleyen, out)
        editor = load_json(rd / "editor.json")
        try:
            ledger = load_json(run_dir / "ledger.json", [])
            approved, user, new_items = parse_decisions(rd, editor, auto=auto, ledger=ledger)
        except GateError as e:
            out(str(e))
            out(_(f"Düzeltip yeniden çalıştırın: theaipanel continue {run_dir.name}",
                  f"Fix the issue and rerun: theaipanel continue {run_dir.name}"))
            return 4
        apply_editor(ledger, n, editor, assign_plan_ids(editor))
        apply_user(ledger, n, user)
        add_user_items(ledger, n, new_items)
        write_json(run_dir / "ledger.json", ledger)
        _kararlar_gunlugu(run_dir, rd, n, user, new_items, otomatik=auto)
        state = stop_state(ledger, n, editor, blocking_severities(cfg))
        # İncelenmemiş brief sürümü varsa durma kuralı tur n'i son tur yapmaz (sonraki tur onu inceler).
        brief_next = bool(pending_version(meta, n)) and n < meta["max_rounds"]
        final = (state["stop"] and not brief_next) or n >= meta["max_rounds"]
        waiting = [] if final else waiting_for_author(state["open_blocking"], editor, approved)
        if waiting:
            wait_ids = {w["ledger_id"] for w in waiting}
            approved = [a for a in approved if a["ledger_id"] not in wait_ids]
            for e in ledger:
                if e["id"] in wait_ids:
                    next(h for h in e["history"] if h["round"] == n).update(applied=False, awaiting_author=True)
            write_json(run_dir / "ledger.json", ledger)
        update_round_meta(rd, stop_after_user=state, final=final, awaiting_author=[w["ledger_id"] for w in waiting])

        orch_ids = {o["ledger_id"] for o in load_json(rd / "round.json", {}).get("orchestrator_items") or []}
        normal = [a for a in approved if a["ledger_id"] not in orch_ids]
        shortening = [a for a in approved if a["ledger_id"] in orch_ids]
        before = read(rd / f"draft{meta['draft_suffix']}")
        try:
            after = revise(run_dir, n, normal, cfg, out=out)
            if normal:
                report_protection(run_dir, n, normal, rd / "revision.md", after, out)
            short = None
            if shortening:
                short = run_shortening(run_dir, n, after, shortening[0], cfg, out)
                if short["status"] != "protected_failed":
                    write_diff(rd, after, short["text"], meta["draft_name"], filename="changes-kisaltma.diff")
                    after = short["text"]
        except RuntimeError as e:
            write_summary(run_dir)
            commit_path(run_dir, _(f"{run_dir.name} r{n:02d}: düzeltme başarısız",
                                   f"{run_dir.name} r{n:02d}: revision failed"))
            out(_(f"{e}\nTekrar denemek için: theaipanel continue {run_dir.name}",
                  f"{e}\nTo retry: theaipanel continue {run_dir.name}"))
            return 1
        changed = write_diff(rd, before, after, meta["draft_name"])
        nd = round_dir(run_dir, n + 1)
        next_draft = nd / f"draft{meta['draft_suffix']}"
        write_draft(next_draft, after)
        out(_(f"  {changed} satır değişti → {rd.name}/changes.diff", f"  {changed} lines changed → {rd.name}/changes.diff"))
        if short and short["status"] == "protected_failed":
            return shortening_blocked(run_dir, n, shortening[0], short, out)
        blockers = state["open_blocking"] + [x for x in state["oscillating"] if x not in state["open_blocking"]]
        stalled = (not waiting and not final and after == before and blockers)
        meta = load_run(run_dir)
        meta.pop("awaiting_decision", None)
        if waiting:
            meta["awaiting_author"] = {"round": n, "items": waiting}
        if stalled:
            detail = _(*(_STALLED_REASONS[0] if state["open_blocking"] else _STALLED_REASONS[1]))
            meta["awaiting_decision"] = {
                "round": n, "open_blocking": blockers,
                "reason": _(f"metin değişmedi ama {detail}", f"the draft did not change but {detail}"),
                "decisions_sha256": sha256(rd / "decisions.yaml")}
        write_json(run_dir / "run.json", meta)
        write_summary(run_dir)
        commit_path(run_dir, f"{run_dir.name} r{n:02d}: revision")

        if waiting:
            return awaiting_message(run_dir, waiting, n, out)
        if stalled:
            return decision_message(run_dir, meta["awaiting_decision"], out)
        pending = pending_version(meta, n)
        if pending and n < meta["max_rounds"] and (state["stop"] or after == before):
            # Bitmek için tur n'in değerlendirmesi yetmez: yeni brief'i hiçbir hakem görmedi.
            out(_(f"Görev tanımı v{pending['version']} henüz hiçbir turda incelenmedi; panel bitmiyor, "
                  f"tur {n + 1} bu sürümle çalışıyor.",
                  f"Brief v{pending['version']} has yet to be reviewed. The panel will review it in round {n + 1}."))
            continue
        if state["stop"]:
            reason = _(f"durma kuralı tur {n}'de sağlandı", f"the stopping rule was met in round {n}")
            return final_length_gate(run_dir, n, next_draft, reason, cfg, out)
        if n >= meta["max_rounds"]:
            reason = _(f"max_rounds ({meta['max_rounds']}) doldu", f"max_rounds ({meta['max_rounds']}) was reached")
            return final_length_gate(run_dir, n, next_draft, reason, cfg, out)
        if after == before:
            reason = _("onaylı değişiklik yok; yeni tur anlamsız", "no approved changes warrant another round")
            return final_length_gate(run_dir, n, next_draft, reason, cfg, out)
        # Sonraki tur: döngünün başı hakemleri ve editörü çalıştırır.


def decision_message(run_dir: pathlib.Path, info: dict, out=print) -> int:
    """Açık kritik/önemli kayıt varken metin değişmedi: yeni tur anlamsız, run da bitmemeli."""
    n = info["round"]
    rel = gosterim_yolu(round_dir(run_dir, n))
    ledger = {e["id"]: e for e in load_json(run_dir / "ledger.json", [])}
    detail = info["reason"].split(" ama ")[-1].split(" but ")[-1]
    detail = next((_(*pair) for pair in _STALLED_REASONS if detail in pair), detail)
    out(_(f"\nKarar bekleniyor (tur {n}): onaylı maddeler uygulandı ama metin değişmedi; "
          f"{detail}. Çalışma bitmedi, yeni hakem turu başlatılmadı.",
          f"\nAwaiting decision (round {n}): the draft stayed the same after applying approved items and {detail}. "
          f"The work is still open. No new review round started."))
    for lid in info["open_blocking"]:
        e = ledger.get(lid, {})
        status = deger(e.get("status", "?"))
        out(f"  - {lid} [{deger(e.get('severity', '?'))}] {e.get('title', '')} "
            + _(f"(durum: {status})", f"(status: {status})"))
    out(_(f"Seçenekler ({rel}/decisions.yaml): kaydı reddedin (decision: ret) ya da action'i düzelticinin "
          f"uygulayabileceği biçimde yeniden yazın; sonra theaipanel continue {run_dir.name}",
          f"Options ({rel}/decisions.yaml): reject the record (decision: ret) or rewrite action so the reviser can "
          f"apply it. Then run theaipanel continue {run_dir.name}."))
    out(_(f"Açık maddelerle bitirmek için: theaipanel finish {run_dir.name}",
          f"To finish with open records: theaipanel finish {run_dir.name}"))
    return 7


def quorum_message(run_dir: pathlib.Path, n: int, mapping: dict, got: int, need: int, out=print) -> int:
    """Gelen hakem raporu asgari sayının altında: editör çalıştırılmaz, kullanıcı seçer."""
    out(_(f"\nTur {n}: {len(mapping)} hakemden yalnızca {got} rapor geldi (asgari {need}, config min_reviewers). "
          f"Editör çalıştırılmadı.",
          f"\nRound {n}: {got} of {len(mapping)} reviewer reports arrived (minimum {need}, config min_reviewers). "
          f"The editor did not run."))
    for lb, m in sorted(mapping.items()):
        if not m["ok"]:
            out(f"  - {lb} ({m['reviewer']}): {m.get('error') or _('rapor yok', 'no report')}")
    out(_("Seçenekler:", "Options:"))
    out(_(f"  - theaipanel continue {run_dir.name} --retry-reviewers  → eksik hakemleri yeniden çağırır",
          f"  - theaipanel continue {run_dir.name} --retry-reviewers  → retry missing reviewers"))
    out(_(f"  - theaipanel continue {run_dir.name} --partial-reviewers    → bu turu gelen {got} raporla sürdürür",
          f"  - theaipanel continue {run_dir.name} --partial-reviewers  → continue this round with {got} report(s)"))
    return 9


def onay_bekliyor_message(run_dir: pathlib.Path, n: int, bekleyen: list[str], out=print) -> int:
    """decisions.yaml'a dokunulmamış: editörün planı kullanıcı onayı olmadan uygulanmaz."""
    rel = gosterim_yolu(round_dir(run_dir, n))
    out(_(f"\nKarar adımı (tur {n}): editörün planındaki {len(bekleyen)} maddeye ({', '.join(bekleyen)}) henüz karar "
          f"vermediniz; hiçbir şey uygulanmadı.",
          f"\nDecision gate (round {n}): you have not decided on {len(bekleyen)} item(s) in the editor's plan "
          f"({', '.join(bekleyen)}). Nothing was applied."))
    out(_(f"Seçenekler:\n"
          f"  - {rel}/decisions.yaml'da her maddeye `decision: kabul` ya da `decision: ret` yazın, sonra: "
          f"theaipanel continue {run_dir.name}\n"
          f"  - kararı boş kalan maddelerin hepsini kabul etmek için (retleriniz korunur): "
          f"theaipanel continue {run_dir.name} --accept-all\n"
          f"  - ya da kararları web arayüzünde verin: theaipanel ui",
          f"Options:\n"
          f"  - set `decision: kabul` or `decision: ret` for each item in {rel}/decisions.yaml, then run "
          f"theaipanel continue {run_dir.name}\n"
          f"  - to accept every item still without a decision (your rejections are kept): "
          f"theaipanel continue {run_dir.name} --accept-all\n"
          f"  - or decide in the web interface: theaipanel ui"))
    return 4


def gate_message(run_dir: pathlib.Path, n: int, out=print) -> int:
    rd = round_dir(run_dir, n)
    rel = gosterim_yolu(rd)
    out(_(f"\nKarar adımı (tur {n}): önce {rel}/editor.md'yi okuyun, gerekirse {rel}/decisions.yaml'i düzenleyin.",
          f"\nDecision gate (round {n}): read {rel}/editor.md, then edit {rel}/decisions.yaml if needed."))
    out(_(f"Sonra: theaipanel continue {run_dir.name}   (kararı boş kalan maddelerin hepsini kabul etmek için: "
          f"theaipanel continue {run_dir.name} --accept-all)",
          f"Then: theaipanel continue {run_dir.name}   (to accept every item still without a decision: "
          f"theaipanel continue {run_dir.name} --accept-all)"))
    return 0
