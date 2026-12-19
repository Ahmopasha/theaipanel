"""Son sınav (holdout) hakemi: döngüde hiç kullanılmayan bir model son taslağı bir kez inceler.

- Varsayılan kapalı. Çalışma başına açılır (`run.json` → `holdout.enabled`, `theaipanel holdout <çalışma> --on`)
  ya da config'te bütün çalışmalar için (`holdout.enabled`, önerilmez).
- Açıksa panelin kendi bitişinde (`loop.conclude`), son kabulden ÖNCE çalışır; sonucu `son-kabul.md`'de görünür.
  `--now` ile istenen anda elle de çalıştırılır.
- Hakemle aynı istem şablonu, şema ve alıntı doğrulaması. Girdi: son taslak, o turun brief'i, ölçüt ve yazarın
  önceki kararları ("Çalışma kuralları"). Hakem/editör raporları asla girmez.
- Bulgular yalnızca raporlanır (`holdout/`): deftere, kapıya ve metne dokunmaz; döngü yeniden başlamaz.
- Başarısızlık çalışmayı durdurmaz; not düşülür.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib

from .adapters import call_with_retry, make_adapter
from .brief import brief_path, word_limit_for_round
from .dil import _, deger
from .gitops import commit_path
from .jsonx import load_schema, write_json
from .ledger import reviewer_rules_text
from .length import count_words, length_note
from .prompts import language, render_with_section
from .round import annotate_review, load_json, load_run, read, round_dir, round_no, sha256

LABEL = "H"
SEV_ORDER = {"kritik": 0, "major": 1, "minor": 2}


def holdout_cfg(cfg: dict) -> dict:
    return cfg.get("holdout") or {}


def is_enabled(meta: dict, cfg: dict) -> bool:
    """Çalışmanın kendi ayarı config'e üstün gelir (çalışmada kapatılabilir)."""
    own = (meta.get("holdout") or {}).get("enabled")
    return bool(holdout_cfg(cfg).get("enabled")) if own is None else bool(own)


def set_enabled(run_dir: pathlib.Path, on: bool) -> dict:
    meta = load_run(run_dir)
    meta["holdout"] = {"enabled": on, "set": datetime.datetime.now().isoformat(timespec="seconds")}
    write_json(run_dir / "run.json", meta)
    from . import gunluk
    gunluk.ekle(run_dir, "son_sinav", acik=on)
    commit_path(run_dir, _(f"{run_dir.name}: bağımsız hakem {'açıldı' if on else 'kapatıldı'}",
                           f"{run_dir.name}: holdout reviewer {'enabled' if on else 'disabled'}"))
    return meta


def current_final_draft(run_dir: pathlib.Path) -> pathlib.Path:
    """Bitmiş çalışmada son taslak; son kabul bekleyende onun taslağı; yoksa en son turun taslağı."""
    from .loop import latest_round
    meta = load_run(run_dir)
    for rel in (meta.get("final_draft"), (meta.get("awaiting_final_acceptance") or {}).get("final_draft")):
        if rel and (run_dir / rel).exists():
            return run_dir / rel
    n = latest_round(run_dir)
    return round_dir(run_dir, n) / f"draft{meta['draft_suffix']}"


def istem_ozeti(istem: str) -> str:
    return hashlib.sha256(istem.encode("utf-8")).hexdigest()


def rol_izi(entry: dict) -> str:
    """Bağımsız hakemin rol ayarı (araç, model, çaba, yedek model): sonucun yeniden kullanımı buna da bağlıdır."""
    alanlar = {k: entry.get(k) for k in ("adapter", "model", "effort", "reasoning_effort", "fallback_model",
                                         "fallback_effort")}
    return hashlib.sha256(json.dumps(alanlar, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _kaydin_istem_ozeti(run_dir: pathlib.Path, rec: dict) -> str | None:
    """Kaydın gönderdiği istemin özeti. Eski kayıtlarda (0.12.3.1 öncesi) alan yok: saklanan istem dosyasından okunur."""
    if rec.get("istem_sha256"):
        return rec["istem_sha256"]
    try:
        return istem_ozeti((run_dir / "holdout" / f"prompt-{rec['at']}.md").read_text(encoding="utf-8"))
    except (OSError, KeyError, UnicodeDecodeError):
        return None


def last_result(run_dir: pathlib.Path, final_draft: pathlib.Path | None = None, *,
                entry: dict | None = None, iz: str | None = None) -> dict | None:
    """Son holdout kaydı. final_draft verilirse yalnızca bu taslağın BUGÜNKÜ incelemesiyle aynı girdiyi görmüş kayıt:
    taslak aynı olsa da görev tanımı, ölçüt ya da yazarın kararları değiştiyse (gönderilecek istem farklıysa) eski
    rapor bu taslağın sonucu sayılmaz; geçmişte (holdout_runs, holdout/report-*.json) kalır. entry (rol ayarı) ya da
    iz (rol_izi) verilirse rol ayarı (araç, model, çaba) da aynı olmalıdır: hakem A → B → A diye değiştirildiyse
    A'nın sonucu olarak B'nin raporu dönmez. Yeniden kullanma, son kabul raporu ve bitiş özeti aynı seçimi yapar."""
    runs = load_run(run_dir).get("holdout_runs") or []
    if final_draft is not None:
        digest = sha256(final_draft)
        runs = [r for r in runs if r.get("draft_sha256") == digest]
        if runs:
            try:
                guncel = istem_ozeti(build_prompt(run_dir, final_draft))
            except (OSError, ValueError, KeyError):     # istem kurulamıyor (ör. dosya eksik): eşleşme gösterilemez
                guncel = None
            runs = [r for r in runs if guncel and _kaydin_istem_ozeti(run_dir, r) == guncel]
        if entry is not None:
            iz = rol_izi(entry)
        if iz is not None:
            runs = [r for r in runs if r.get("rol_izi") in (None, iz)]     # eski kayıtta rol izi yok
    return runs[-1] if runs else None


def etkin_rol_izi(run_dir: pathlib.Path, cfg: dict | None = None) -> str | None:
    """Bu çalışmada şu an geçerli bağımsız hakem ayarının izi. cfg (çalışmanın ayarları) verilirse ondan; verilmezse
    son kabul istenirken kaydedilen izden (run.json → awaiting_final_acceptance.holdout_rol_izi). İkisi de yoksa
    None: rol süzülmez (eski çalışmalar)."""
    if cfg is not None:
        entry = holdout_cfg(cfg)
        return rol_izi(entry) if entry.get("adapter") else None
    return (load_run(run_dir).get("awaiting_final_acceptance") or {}).get("holdout_rol_izi")


def one_al(run_dir: pathlib.Path, rec: dict) -> None:
    """Yeniden kullanılan kayıt en son çalıştırma değilse (arada başka bir rol çalıştı), `holdout/holdout.md` ve
    `report.json` o son çalıştırmanın raporunu taşır. Gösterilen sonuçla dosyalar aynı olsun diye bu kaydın
    raporundan yeniden yazılır; öteki rapor `report-<zaman>.json` olarak geçmişte kalır."""
    runs = load_run(run_dir).get("holdout_runs") or []
    if not rec.get("ok") or not rec.get("report") or (runs and runs[-1].get("at") == rec.get("at")):
        return
    review = load_json(run_dir / rec["report"], None)
    if not isinstance(review, dict):
        return
    write_json(run_dir / "holdout" / "report.json", review)
    write_holdout_md(run_dir, review, rec)


def build_prompt(run_dir: pathlib.Path, final_draft: pathlib.Path, cfg: dict | None = None) -> str:
    meta = load_run(run_dir)
    k = round_no(final_draft.parent)
    document = read(final_draft)
    limit = word_limit_for_round(meta, k)
    rules = reviewer_rules_text(load_json(run_dir / "ledger.json", []), k)
    return render_with_section("reviewer", {
        "length_note": length_note(limit, count_words(document)),
        "schema": json.dumps(load_schema("review"), ensure_ascii=False, indent=2),
        "report_language": language(cfg),
        "document": document,
        "brief": read(brief_path(run_dir, k)),
        "rubric": read(run_dir / "input" / f"rubric-{meta['rubric']}.md"),
    }, "working_rules", rules)


def run_holdout(run_dir: pathlib.Path, final_draft: pathlib.Path, cfg: dict, out=print) -> dict | None:
    """Son taslağı bir kez inceletir; holdout/ altına yazar, run.json → holdout_runs'a ekler."""
    entry = holdout_cfg(cfg)
    if not entry.get("adapter"):
        raise ValueError(_("config.yaml → holdout.adapter tanımlı değil", "config.yaml → holdout.adapter is not set"))
    hd = run_dir / "holdout"
    (hd / "raw").mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    prompt = build_prompt(run_dir, final_draft, cfg)
    (hd / f"prompt-{stamp}.md").write_text(prompt, encoding="utf-8")
    who = entry.get("model") or entry["adapter"]
    draft = final_draft.relative_to(run_dir)
    out(_(f"Bağımsız hakem çalışıyor ({who}, {draft})...", f"Running holdout reviewer ({who}, {draft})..."))
    try:
        res = call_with_retry(make_adapter(entry, cfg), prompt, entry.get("timeout") or cfg["timeouts"]["reviewer"],
                              schema=load_schema("review"), retries=cfg.get("retries", 1),
                              raw_dir=hd / "raw", label=f"{LABEL}-{stamp}")
        if res.attempts == 0:   # kullanım sınırı: çağrı yapılmadı; sonuç sayılmaz, sonra yeniden denenebilir
            out(_("  bağımsız hakem çalışmadı: ", "  holdout did not run: ") + (res.error or ""))
            return None
        ok, error, model, effort = res.ok, res.error, res.model, res.effort
        record_extra = {"attempts": res.attempts, "duration_s": res.duration_s, "attempt_log": res.attempt_log}
    except (ValueError, RuntimeError, OSError) as e:   # ör. istem argüman sınırını aşıyor
        res, ok, error, model, effort = None, False, str(e)[:300], entry.get("model"), entry.get("effort")
        record_extra = {}
    # istem_sha256 ve rol_izi: bu sonucun hangi görev (görev tanımı, ölçüt, yazar kararları) ve hangi rol ayarıyla
    # üretildiği. Taslak aynı kalsa da biri değişirse sonuç yeniden kullanılmaz (last_result).
    record = {"at": stamp, "draft": final_draft.relative_to(run_dir).as_posix(), "draft_sha256": sha256(final_draft),
              "istem_sha256": istem_ozeti(prompt), "rol_izi": rol_izi(entry),
              "adapter": entry["adapter"], "model": model, "effort": effort, "ok": ok, "error": error,
              **record_extra}
    if ok:
        review = annotate_review(LABEL, res.data, read(final_draft))
        write_json(hd / f"report-{stamp}.json", review)
        write_json(hd / "report.json", review)
        record["verdict"] = review["verdict"]
        record["counts"] = {s: sum(f["severity"] == s for f in review["findings"]) for s in SEV_ORDER}
        record["report"] = f"holdout/report-{stamp}.json"
        write_holdout_md(run_dir, review, record)
        record["md"] = "holdout/holdout.md"
    meta = load_run(run_dir)
    meta.setdefault("holdout_runs", []).append(record)
    write_json(run_dir / "run.json", meta)
    commit_path(run_dir, _(f"{run_dir.name}: bağımsız hakem ({'tamam' if ok else 'başarısız'})",
                           f"{run_dir.name}: holdout reviewer ({'done' if ok else 'failed'})"))
    out(_("  bağımsız hakem: ", "  holdout: ") + note(record))
    return record


def note(record: dict | None) -> str:
    if not record:
        return _("çalışmadı", "did not run")
    who = f"{record.get('model') or record.get('adapter')}" + (f" / {record['effort']}" if record.get("effort") else "")
    if not record.get("ok"):
        return _(f"{who}: BAŞARISIZ ({record.get('error')})", f"{who}: FAILED ({record.get('error')})")
    c = record.get("counts") or {}
    return _(f"{who}: {deger(record['verdict'])} · {c.get('kritik', 0)} kritik, {c.get('major', 0)} önemli, "
             f"{c.get('minor', 0)} küçük ({record.get('md')})",
             f"{who}: {deger(record['verdict'])} · {c.get('kritik', 0)} critical, {c.get('major', 0)} major, "
             f"{c.get('minor', 0)} minor ({record.get('md')})")


def write_holdout_md(run_dir: pathlib.Path, review: dict, record: dict) -> pathlib.Path:
    findings = sorted(review["findings"], key=lambda f: SEV_ORDER.get(f["severity"], 9))
    L = [_("# Bağımsız hakem", "# Holdout reviewer"), "",
         _(f"**Model:** {record.get('model')} / {record.get('effort') or '?'} · **Taslak:** `{record['draft']}` "
           f"(sha256 {record['draft_sha256'][:12]}) · **Tarih:** {record['at']}  ",
           f"**Model:** {record.get('model')} / {record.get('effort') or '?'} · **Draft:** `{record['draft']}` "
           f"(sha256 {record['draft_sha256'][:12]}) · **Date:** {record['at']}  "),
         _(f"**Karar:** {deger(review['verdict'])}", f"**Verdict:** {deger(review['verdict'])}"), "",
         _("Bu hakem döngüde hiç kullanılmadı ve diğer modellerin raporlarını görmedi. Son taslağı görev tanımınız, "
           "ölçütünüz ve önceki kararlarınızla birlikte değerlendirdi. Bulguları madde listesini, karar adımını ve "
           "metni değiştirmez; döngü kendiliğinden yeniden başlamaz. Bir bulguyu işlemek isterseniz ayrıca karar verin.",
           "This reviewer took no part in the review loop and did not see the other models' reports. It assessed "
           "the final draft together with your brief, your rubric and your earlier decisions. The findings leave "
           "the ledger, decision gate and draft untouched. To act on a finding, make a separate decision."), "",
         _("## Özet", "## Summary"), "", review.get("summary") or "-", ""]
    if review.get("strengths"):
        L += [_("## Güçlü yanlar", "## Strengths"), ""] + [f"- {s}" for s in review["strengths"]] + [""]
    L += [_("## Bulgular", "## Findings"), ""]
    if not findings:
        L += [_("Bulgu yok.", "No findings."), ""]
    for f in findings:
        qv = {True: _("alıntı metinde", "quote verified"), False: _("**alıntı metinde YOK**", "**quote not found**"),
              None: _("alıntı yok", "no quote")}[f.get("quote_verified")]
        confidence = f.get("confidence") or "-"
        L += [_(f"### {f['id']} · {deger(f['severity'])} · {f.get('category') or '-'} · güven {deger(confidence)}",
                f"### {f['id']} · {deger(f['severity'])} · {f.get('category') or '-'} · confidence {deger(confidence)}"),
              "",
              _("- **Yer:** ", "- **Location:** ") + (f.get("location") or "-"),
              _(f"- **Alıntı** ({qv}): «{f.get('quote') or ''}»", f"- **Quote** ({qv}): «{f.get('quote') or ''}»"),
              _("- **Sorun:** ", "- **Problem:** ") + (f.get("problem") or "-"),
              _("- **Öneri:** ", "- **Suggestion:** ") + (f.get("suggestion") or "-"), ""]
    path = run_dir / "holdout" / "holdout.md"
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    return path


def maybe_run_at_conclusion(run_dir: pathlib.Path, final_draft: pathlib.Path, cfg: dict, out=print) -> None:
    """loop.conclude'dan: açıksa ve bu taslak, bu görev (görev tanımı, ölçüt, yazar kararları) ve bu rol ayarı için
    henüz çalışmadıysa bir kez çalıştırır. Görev ya da rol değiştiyse eski rapor geçmişte kalır, hakem yeniden çalışır.
    Aynı rolün eski sonucu yeniden kullanılıyorsa `holdout.md` o sonucun raporuna çevrilir (one_al)."""
    if not is_enabled(load_run(run_dir), cfg):
        return
    onceki = last_result(run_dir, final_draft, entry=holdout_cfg(cfg))
    if onceki:
        one_al(run_dir, onceki)
        return
    try:
        run_holdout(run_dir, final_draft, cfg, out)
    except Exception as e:  # son sınav çalışmanın bitişini engellememeli
        out(_(f"UYARI: bağımsız hakem çalıştırılamadı: {e}", f"WARNING: the holdout reviewer could not run: {e}"))


def final_review_lines(run_dir: pathlib.Path, final_draft: pathlib.Path, cfg: dict | None = None) -> list[str]:
    """son-kabul.md bölümü (yalnızca bu taslak ve etkin rol ayarı için bir sonuç varsa)."""
    rec = last_result(run_dir, final_draft, iz=etkin_rol_izi(run_dir, cfg))
    if not rec:
        return []
    L = [_("## 6. Bağımsız hakem (holdout)", "## 6. Holdout reviewer"), "", note(rec), ""]
    if rec.get("ok"):
        review = load_json(run_dir / rec["report"], {})
        serious = [f for f in review.get("findings", []) if f["severity"] in ("kritik", "major")]
        L += [f"- {f['id']} [{deger(f['severity'])}] {f.get('location') or ''}: {f.get('problem') or ''}"
              for f in serious]
        L += ["", _(f"Ayrıntı: `{rec['md']}`. Bulgular madde listesine işlenmedi; işlemek isterseniz ayrıca karar verin.",
                    f"Details: `{rec['md']}`. The findings are outside the ledger. Make a separate decision to act on them."),
              ""]
    return L
