"""continue: kapıdaki kararları işler, revizörü çalıştırır, sonraki turu başlatır ya da bitirir."""
from __future__ import annotations

import datetime
import pathlib
import re
import shutil


from . import asama, gunluk, kararlar
from .asama import Asama
from .adapters import call_with_retry, make_adapter
from .brief import brief_path, pending_version, sync_brief_copies, word_limit_for_round
from .dil import _, deger, istem
from .cikti import Yonerge, yonerge
from .config import gosterim_yolu
from .fark import birlesik_fark, fark_metni
from .gitops import commit_path
from .ledger import (add_user_items, apply_editor, apply_user, eylem_degisti, next_ledger_no, onaylanan_eylem,
                     stop_state, uygulama_isle)
from .prompts import render_with_section
from .quotes import author_marker_lines, author_markers
from .length import budget_note, check_length, count_words, growth_budget, length_record
from .shorten import load_protected, present, reported_sentences, shorten, update_protected
from .report import assign_plan_ids
from .round import (ROUND_GLOB, runs_dir, blocking_severities, load_json, load_reviews, load_run, read,
                    recover_gate, rerun_failed_reviews, round_dir, round_no, run_editor, run_reviews, sha256,
                    bekleyenleri_kabul_et, onay_bekleyen_planlar, update_round_meta, write_json)
from .summary import write_summary


GateError = kararlar.GateError

# run.json'daki bekleme kayıtları: çalışmanın aşaması (asama.py); geçişler yalnız asama.ayarla ile yapılır.
BEKLEME_ANAHTARLARI = asama.BEKLEME_ANAHTARLARI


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
            or (runs_dir() / name).exists() or pathlib.Path(name).exists():
        return name
    adlar = {re.escape(name), re.escape(slugify(name))}
    desen = re.compile(r"\d{4}-\d{2}-\d{2}_(?:" + "|".join(adlar) + r")(?:-\d+)?")
    try:
        uyanlar = sorted(d.name for d in runs_dir().iterdir() if d.is_dir() and desen.fullmatch(d.name))
    except OSError:
        return name
    if len(uyanlar) > 1:
        raise FileNotFoundError(_(f"'{name}' adına birden çok çalışma uyuyor: {', '.join(uyanlar)}. Tam adı yazın.",
                                  f"several works match '{name}': {', '.join(uyanlar)}. Give the full name."))
    return uyanlar[0] if uyanlar else name


def resolve_run(name: str) -> pathlib.Path:
    name = kisa_ad_coz(name)
    p = pathlib.Path(name)
    for cand in (p, runs_dir() / name, runs_dir() / p.name):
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
    from .fs import atomik_yaz_metin
    path.parent.mkdir(exist_ok=True)
    atomik_yaz_metin(path, text)


# --- kararlar -----------------------------------------------------------------
def parse_decisions(rd: pathlib.Path, editor: dict, *, auto: bool = False,
                    ledger: list[dict] | None = None,
                    bekleyen_olabilir: bool = False) -> tuple[list[dict], list[dict], list[dict]]:
    """Tur klasöründeki decisions.yaml'ı okuyup doğrular (kurallar: kararlar.dogrula)."""
    return kararlar.dogrula(kararlar.oku(rd), editor, tur=round_no(rd),
                            orch_items=load_json(rd / "round.json", {}).get("orchestrator_items") or [],
                            ledger=ledger, auto=auto, bekleyen_olabilir=bekleyen_olabilir)


def plan_text(approved: list[dict]) -> str:
    label = istem("Yapılacak", "Action")
    blocks = []
    for a in approved:
        lines = [f"{a['id']} [{a['severity']}] ({a['ledger_id']}) {a['title']}",
                 istem(f"  Yer: {a['location'] or 'belirtilmemis'}", f"  Location: {a['location'] or 'unspecified'}"),
                 f"  {label}: {a['action']}"]
        if a.get("eylem_degisti"):
            # Başlık editörün ilk önerisinden kalma olabilir (ör. "Saati 11 yap"); yazar eylemi değiştirdi.
            lines.append(istem(f"  Dikkat: yazar bu maddenin eylemini değiştirerek onayladı. Başlık ilk öneriyi "
                               f"anlatıyor olabilir; geçerli olan yalnızca \"{label}\" satırıdır.",
                               f"  Note: the author changed this item's action before approving it. The title may "
                               f"describe the first suggestion; only the \"{label}\" line counts."))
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
           draft: str | None = None, tag: str = "", budget: int | None = None) -> str:
    """Onaylı planı uygular; revize metni döndürür (plan boşsa taslak aynen).
    tag: aynı turdaki ek revizyonlar (yazar bilgisi sonradan girildiğinde) için dosya eki.
    budget: düzeltmeden sonra metnin en fazla kaç kelime olabileceği (isteme uzunluk payı olarak girer)."""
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
    prompt = render_with_section(
        "reviser", {"draft_filename": name, "brief": read(brief_path(run_dir, n)), "plan": plan_text(approved)},
        "length_budget", budget_note(count_words(draft), budget, word_limit_for_round(meta, n)),
        before=("\n## Görev tanımı", "\n## Onaylı plan"))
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
             "sikilastirma": _("sıkılaştırma", "tightening"),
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
    diff = birlesik_fark(before, after, fromfile=f"{rd.name}/{name}", tofile=_(f"sonraki/{name}", f"next/{name}"))
    (rd / filename).write_text("".join(diff), encoding="utf-8")
    return sum(1 for ln in diff if ln[:1] in "+-" and ln[:3] not in ("+++", "---"))


# --- uygulama sonucu ------------------------------------------------------------------
_RAPOR_SATIRI = re.compile(r"^\s*[-*]?\s*(P-[A-Za-z0-9-]+)\s*:\s*(uygulanamad[ıi]|uygulanmad[ıi]|not applied|failed|"
                           r"uygulad[ıi]m|uyguland[ıi]|applied)\b", re.I | re.M)


def cumlesi_bulunmayanlar(rapor: str, maddeler: list[dict], sonra: str) -> dict[str, list[str]]:
    """Düzelticinin raporladığı ama düzeltilmiş metinde bulunmayan cümleler: kayıt kimliği → cümleler.
    Düzeltici her madde için eklediği ya da değiştirdiği cümlenin son hâlini bildirir (`P-01 cümle: «...»`);
    o cümle metinde yoksa "uygulandı" beyanını metin doğrulamıyor demektir."""
    kimlik = {m["id"]: m["ledger_id"] for m in maddeler}
    eksik: dict[str, list[str]] = {}
    for pid, cumle in reported_sentences(rapor or ""):
        if pid in kimlik and not present(cumle, sonra):
            eksik.setdefault(kimlik[pid], []).append(cumle)
    return eksik


def madde_durumlari(rapor: str, maddeler: list[dict], once: str, sonra: str) -> dict[str, str]:
    """Düzelticinin her madde için sonucu: kayıt kimliği → uygulandi | uygulanamadi | dogrulanamadi.
    Kullanıcının kabulü, düzelticinin uygulaması ve doğrulama ayrı kayıtlardır: düzeltici başarıyla dönmesi maddenin
    uygulandığını göstermez. Taslak hiç değişmediyse hiçbir madde uygulanmış sayılmaz; raporda "uygulanamadı" denen
    madde açık kalır; raporda sonucu olmayan madde (değişikliğin hangi maddeye ait olduğu bilinmiyor) doğrulanamadı.
    Düzeltici "uygulandı" deyip bir cümle bildirdiyse ve o cümle düzeltilmiş metinde yoksa beyanı metin doğrulamıyor:
    yalnızca o madde doğrulanamadı sayılır (öteki maddeler etkilenmez). Cümle bildirilmeyen maddede (ör. silme) bu
    denetim yapılamaz; beyan olduğu gibi alınır."""
    if once == sonra:
        return {m["ledger_id"]: "uygulanamadi" for m in maddeler}
    bildirilen: dict[str, str] = {}
    for pid, sonuc in _RAPOR_SATIRI.findall(rapor or ""):
        olumsuz = sonuc.lower().startswith(("uygulanamad", "uygulanmad", "not applied", "failed"))
        # Aynı madde için çelişen satırlar: olumsuz olan geçerli (uygulandığı gösterilemedi).
        if olumsuz or pid not in bildirilen:
            bildirilen[pid] = "uygulanamadi" if olumsuz else "uygulandi"
    durumlar = {m["ledger_id"]: bildirilen.get(m["id"], "dogrulanamadi") for m in maddeler}
    for lid in cumlesi_bulunmayanlar(rapor, maddeler, sonra):
        if durumlar.get(lid) == "uygulandi":
            durumlar[lid] = "dogrulanamadi"
    return durumlar


def _uygulama_ozeti(maddeler: list[dict], durumlar: dict[str, str], out=print, *, rapor: str = "",
                    sonra: str = "") -> None:
    """Uygulanamayan ve doğrulanamayan maddeleri ekrana yazar. rapor ve sonra verilirse doğrulanamayanlar nedenine
    göre ayrılır: düzeltici sonuç bildirmedi / bildirdiği cümle metinde yok."""
    cumlesiz = set(cumlesi_bulunmayanlar(rapor, maddeler, sonra)) if rapor else set()
    gruplar = (
        ("uygulanamadi", False, _("uygulanamadı (madde açık kalıyor)", "not applied (the item stays open)")),
        ("dogrulanamadi", False, _("doğrulanamadı (düzeltici bu madde için sonuç bildirmedi)",
                                   "unverified (the reviser reported no result for this item)")),
        ("dogrulanamadi", True, _("doğrulanamadı (düzeltici uyguladığını bildirdi ama bildirdiği cümle metinde yok; "
                                  "madde açık kalıyor, sonraki hakemlerden denetlemeleri istenecek)",
                                  "unverified (the reviser reported it as applied but the reported sentence is "
                                  "missing from the draft; the item stays open and the next reviewers will be "
                                  "asked to check it)")),
    )
    for durum, cumle_yok, metin in gruplar:
        adlar = [f"{m['id']} ({m['ledger_id']})" for m in maddeler
                 if durumlar.get(m["ledger_id"]) == durum and (m["ledger_id"] in cumlesiz) == cumle_yok]
        if adlar:
            out(f"  {metin}: {', '.join(adlar)}")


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
    out(yonerge(f"Bilgileri {rel}/decisions.yaml → ilgili maddenin author_input alanına yazıp "
          f"theaipanel continue {run_dir.name} çalıştırın.",
          f"Enter the information in author_input for the relevant item in {rel}/decisions.yaml, then run "
          f"theaipanel continue {run_dir.name}."))
    out(yonerge(f"Bilgi vermeden bitirmek için: theaipanel finish {run_dir.name}",
          f"To finish without supplying the information: theaipanel finish {run_dir.name}"))
    return 0


def resume_author_input(run_dir: pathlib.Path, cfg: dict, out=print) -> bool:
    """Bekleme durumunda girilen yazar bilgilerini uygular. True → normal akışa dönülebilir.
    Kararlar olağan karar adımıyla aynı yoldan doğrulanır (defterle: tekrar bağları geçerli sayılır) ve deftere
    olağan yoldan işlenir: kullanıcı bekleme sırasında eylemi değiştirdiyse defterde de yenisi görünür."""
    meta = load_run(run_dir)
    info = meta["awaiting_author"]
    n = info["round"]
    rd = round_dir(run_dir, n)
    editor = load_json(rd / "editor.json")
    ledger = load_json(run_dir / "ledger.json", [])
    approved, user, _new_items = parse_decisions(rd, editor, auto=meta["gate"] == "auto", ledger=ledger)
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
        apply_user(ledger, n, [u for u in user if u["ledger_id"] in rejected]
                   or [{"ledger_id": lid, "decision": "ret"} for lid in rejected])
        write_json(run_dir / "ledger.json", ledger)
        _kararlar_gunlugu(run_dir, rd, n, [{"ledger_id": lid, "decision": "ret"} for lid in rejected], [],
                          adim="yazar_bilgisi")
    k = info.get("resumes", 0) + 1
    tag = f"-yazar{k}"
    durumlar: dict[str, str] = {}
    if filled:
        draft_path = round_dir(run_dir, n + 1) / f"draft{meta['draft_suffix']}"
        before = read(draft_path)
        after = revise(run_dir, n, filled, cfg, out=out, draft=before, tag=tag,
                       budget=duzeltme_payi(run_dir, n, before, filled, cfg))
        report_protection(run_dir, n, filled, rd / f"revision{tag}.md", after, out)
        tutarlilik_denetimi(run_dir, n, rd / f"revision{tag}.md", filled, before, after, out)
        changed = write_diff(rd, before, after, meta["draft_name"], filename=f"changes{tag}.diff")
        write_draft(draft_path, after)
        durumlar = madde_durumlari(read(rd / f"revision{tag}.md"), filled, before, after)
        out(_(f"  {changed} satır değişti → {rd.name}/changes{tag}.diff",
              f"  {changed} lines changed → {rd.name}/changes{tag}.diff"))
        _uygulama_ozeti(filled, durumlar, out, rapor=read(rd / f"revision{tag}.md"), sonra=after)
    ledger = load_json(run_dir / "ledger.json", [])
    filled_ids = {a["ledger_id"] for a in filled}
    apply_user(ledger, n, [u for u in user if u["ledger_id"] in filled_ids])
    uygulama_isle(ledger, n, durumlar)
    for e in ledger:
        if e["id"] in filled_ids:
            next(h for h in e["history"] if h["round"] == n).update(awaiting_author=False)
    write_json(run_dir / "ledger.json", ledger)
    if filled:
        _kararlar_gunlugu(run_dir, rd, n, [{"ledger_id": a["ledger_id"], "decision": "kabul"} for a in filled], [],
                          adim="yazar_bilgisi")
    if remaining:
        asama.ayarla(meta, Asama.YAZAR_BILGISI, dict(info, items=remaining, resumes=k))
    else:
        asama.ayarla(meta, Asama.TUR)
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


def duzeltme_payi(run_dir: pathlib.Path, n: int, taslak: str, maddeler: list[dict], cfg: dict) -> int | None:
    """Bu düzeltmeden sonra metnin en fazla kaç kelime olabileceği (ayar kapalıysa ya da madde yoksa None)."""
    return growth_budget(count_words(taslak), len(maddeler), cfg.get("growth"))


def buyume_denetimi(run_dir: pathlib.Path, n: int, once: str, sonra: str, maddeler: list[dict], cfg: dict,
                    out=print) -> str:
    """Düzeltmeden sonra kelime sayısını büyüme payıyla karşılaştırır. Pay aşıldıysa düzelticiden eklediklerini
    sıkılaştırmasını ister (`growth.tighten_calls` kadar; 0 ise yalnızca uyarır). Korunan cümleler silinirse
    sıkılaştırma uygulanmaz. Sonucu round.json'a (growth) ve düzeltme raporuna yazar; geçerli metni döndürür."""
    rd = round_dir(run_dir, n)
    pay = duzeltme_payi(run_dir, n, once, maddeler, cfg)
    if pay is None:
        return sonra
    ilk, yeni = count_words(once), count_words(sonra)
    kayit = {"before": ilk, "after": yeni, "budget": pay, "items": len(maddeler)}
    if yeni <= pay:
        update_round_meta(rd, growth=kayit)
        return sonra
    out(_(f"  UYARI: düzeltme metni {ilk} kelimeden {yeni} kelimeye çıkardı; {len(maddeler)} madde için pay "
          f"en fazla {pay} kelime.",
          f"  WARNING: the revision grew the text from {ilk} to {yeni} words; the budget for {len(maddeler)} "
          f"item(s) is {pay} words."))
    deneme = int((cfg.get("growth") or {}).get("tighten_calls", 1) or 0)
    metin = sonra
    if deneme > 0:
        madde = {"id": "S-01", "ledger_id": _("orkestratör", "orchestrator"), "severity": "minor",
                 "title": istem("Düzeltmede eklenen metni sıkılaştır", "Tighten the text added by the revision"),
                 "location": istem("Bu düzeltmede eklenen ya da değişen yerler", "Places added or changed by this revision"),
                 "author_input": None, "author_question": None, "note": None}

        def eylem(kelime: int, hedef: int, sinir: int) -> str:
            return istem(
                f"Son düzeltme metni {ilk} kelimeden {kelime} kelimeye çıkardı; onaylı maddeler için pay en fazla "
                f"{sinir} kelime. Metni en fazla {hedef} kelimeye indir. Yalnızca son düzeltmede eklenen ya da "
                f"değişen yerleri sıkılaştır: maddelerin istemediği başlık, tablo, liste, örnek ve tekrarları çıkar, "
                f"uzun açıklamaları tek cümleye indir. Maddelerle eklenen bilgiyi ve korunacak cümleleri koru; "
                f"düzeltmeden önce de metinde olan yerlere dokunma.",
                f"The last revision grew the text from {ilk} to {kelime} words; the budget for the approved items "
                f"is {sinir} words. Bring the text down to at most {hedef} words. Tighten only what the last "
                f"revision added or changed: remove headings, tables, lists, examples and repetition the items did "
                f"not ask for, and cut long explanations to one sentence. Keep the information added by the items "
                f"and the protected sentences; do not touch text that was there before the revision.")

        res = shorten(run_dir, n, sonra, madde, pay,
                      lambda items, draft, tag: revise(run_dir, n, items, cfg, out=out, draft=draft, tag=tag), out,
                      target=pay, tag="-sikilastirma", max_calls=deneme, action_fn=eylem)
        kayit.update(tighten={"status": res["status"], "calls": res["calls"], "words": res["words"]})
        if res["status"] != "protected_failed":
            metin = res["text"]
    son = count_words(metin)
    kayit["final"] = son
    update_round_meta(rd, growth=kayit)
    if son > pay:
        satir = _(f"UYARI: metin düzeltmeden sonra {son} kelime; pay {pay} kelimeydi (düzeltmeden önce {ilk}). "
                  f"Eklenenleri değişiklik dökümünde gözden geçirin; gerekiyorsa sonraki turda kısaltma isteyin.",
                  f"WARNING: the text is {son} words after the revision; the budget was {pay} (before: {ilk}). "
                  f"Review the additions in the diff and ask for shortening in the next round if needed.")
    else:
        satir = _(f"BİLGİ: düzeltme payı aşmıştı ({yeni} kelime, pay {pay}); eklenenler sıkılaştırıldı, metin "
                  f"şimdi {son} kelime.",
                  f"INFO: the revision exceeded the budget ({yeni} words, budget {pay}); the additions were "
                  f"tightened and the text is now {son} words.")
    out(f"  {satir}")
    _append(rd / "revision.md", satir)
    return metin


def tutarlilik_denetimi(run_dir: pathlib.Path, n: int, rapor: pathlib.Path, maddeler: list[dict], once: str,
                        sonra: str, out=print) -> list[dict]:
    """Düzelticinin raporunu metnin önceki ve sonraki hâliyle karşılaştırır (tutarlilik.py; model çağırmaz).
    Uyuşmazlıkları ekrana, düzeltme raporuna ve round.json'a (tutarlilik) yazar; hiçbir şeyi değiştirmez."""
    from . import tutarlilik
    if not maddeler:
        return []
    bulgular = tutarlilik.denetle(read(rapor), maddeler, once, sonra)
    rd = round_dir(run_dir, n)
    onceki = [b for b in load_json(rd / "round.json", {}).get("tutarlilik") or [] if b.get("rapor") != rapor.name]
    update_round_meta(rd, tutarlilik=onceki + [dict(b, rapor=rapor.name) for b in bulgular])
    if bulgular:
        out(_(f"  Tutarlılık denetimi: {len(bulgular)} uyarı (ayrıntı {rd.name}/{rapor.name})",
              f"  Consistency check: {len(bulgular)} warning(s) (see {rd.name}/{rapor.name})"))
        for b in bulgular:
            out(f"    - {b['mesaj']}")
        with open(rapor, "a", encoding="utf-8") as f:
            f.write("\n".join(tutarlilik.satirlar(bulgular)) + "\n")
    return bulgular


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
    asama.ayarla(meta, Asama.KISALTMA, {"round": n, "plan_id": item["id"], "ledger_id": item["ledger_id"],
                                        "missing": res["missing"]})
    meta["son_gecis"] = n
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
    out(yonerge(f"Seçenekler ({rel}/decisions.yaml → {item['id']}):", f"Options ({rel}/decisions.yaml → {item['id']}):"))
    out(yonerge("  - decision: ret  → kısaltmadan vazgeç, döngü devam etsin",
                "  - decision: ret  → skip shortening and continue the review loop"))
    out(yonerge("  - action'i düzenleyip (or. neyin kısaltılacağını belirterek) kabul bırakın → kısaltma yeniden denenir",
                "  - edit action (for example, specify what to shorten) and keep decision: kabul → retry shortening"))
    out(yonerge(f"Sonra: theaipanel continue {run_dir.name}", f"Then: theaipanel continue {run_dir.name}"))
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
    asama.ayarla(meta, Asama.TUR)
    write_json(run_dir / "run.json", meta)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name} r{n:02d}: kısaltma kararı uygulandı",
                           f"{run_dir.name} r{n:02d}: shortening decision applied"))
    if load_json(rd / "round.json", {}).get("final"):
        reason = _("kısaltma kararı sonrası çalışma bitti (son tur)", "work ended after the shortening decision (final round)")
        return final_length_gate(run_dir, n, draft_path, reason, cfg, out, neden="kisaltma_sonrasi")
    return None


# --- ana akış -----------------------------------------------------------------
def finish_run(run_dir: pathlib.Path, cfg: dict, out=print) -> int:
    """panel finish: run'ı açık maddelerle bitirir; son taslak en son üretilen taslaktır. Aşama tek yerden okunur
    (asama.oku): son kabulde kabul, görev tanımı beklerken incelenmeden bitirme, diğerlerinde açık maddelerle bitirme."""
    meta = load_run(run_dir)
    simdiki, bilgi = asama.oku(meta)
    if simdiki is Asama.BITTI:
        out(read(run_dir / "summary.md"))
        return 0
    if simdiki is Asama.SON_KABUL:  # son kabul: panelin kendi bitiş nedeniyle biter
        accept = bilgi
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
    if simdiki is Asama.BRIEF_BEKLIYOR:
        pending = bilgi
        asama.ayarla(meta, Asama.TUR)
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
    uzun = simdiki is Asama.BITIS_KISALTMASI
    asama.ayarla(meta, Asama.TUR)                  # bekleyen her adım kullanıcı isteğiyle kapanır
    if uzun:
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
                      out=print, *, neden: str | None = None) -> int:
    """Bitiş: son taslak sınırı aşıyorsa korunan cümle denetimli kısaltma (hedef = sınırın kendisi).
    Sınıra inilirse run biter; inilemezse bitmez ve kullanıcıya sorulur (awaiting_final_length).
    Bitiş aşaması (bağımsız hakem, son kabul) başlamadan run.json'a yazılır: kesilirse continue yeni bir hakem
    turu açmaz, buradan sürer. neden: bitiş nedeninin makine kodu (durma_kurali, tur_siniri, degisiklik_yok, ...)."""
    meta = load_run(run_dir)
    if not meta.get("bitis_asamasi"):
        asama.ayarla(meta, Asama.SON_DENETIM, {"round": n, "final_draft": final_draft.relative_to(run_dir).as_posix(),
                                               "reason": reason, "neden": neden})
        write_json(run_dir / "run.json", meta)
    pending = pending_version(meta, n)
    if pending:
        return brief_pending_gate(run_dir, n, pending, final_draft, reason, out)
    limit = word_limit_for_round(meta, n)          # bitirilen turun brief'indeki sınır
    text = read(final_draft)
    words = count_words(text)
    if not limit or words <= limit:
        return conclude(run_dir, final_draft, reason, cfg, out, neden=neden)
    ledger = load_json(run_dir / "ledger.json", [])
    rec = length_record(ledger)
    if rec and any(h.get("user_decision") == "ret" for h in rec["history"]):
        out(_(f"UYARI: son taslak {words}/{limit} kelime; kısaltmayı daha önce reddettiniz, çalışma bitiyor.",
              f"WARNING: the final draft is {words}/{limit} words. You previously declined shortening, so the work is ending."))
        return conclude(run_dir, final_draft, reason, cfg, out, neden=neden)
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
        asama.ayarla(meta, Asama.BITIS_KISALTMASI, {
            "round": n, "final_draft": final_draft.relative_to(run_dir).as_posix(), "reason": reason, "neden": neden,
            "status": "cagri_hatasi", "words": words, "missing": []})
        write_json(run_dir / "run.json", meta)
        write_summary(run_dir)
        out(_(f"{e}\nBitiş kısaltması yapılamadı.", f"{e}\nFinal shortening could not run."))
        out(yonerge(f"Tekrar denemek için: theaipanel continue {run_dir.name}",
                    f"To retry: theaipanel continue {run_dir.name}"))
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
        return conclude(run_dir, final_draft, reason, cfg, out, neden=neden)
    meta = load_run(run_dir)
    asama.ayarla(meta, Asama.BITIS_KISALTMASI, {
        "round": n, "final_draft": final_draft.relative_to(run_dir).as_posix(), "reason": reason, "neden": neden,
        "status": res["status"], "words": res["words"], "missing": res["missing"]})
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
    out(yonerge(f"Seçenekler: theaipanel continue {run_dir.name} (bitiş kısaltmasını yeniden dener) ya da "
          f"theaipanel finish {run_dir.name} (sınır aşılmış hâliyle bitirir).",
          f"To retry final shortening, run theaipanel continue {run_dir.name}. To finish over the limit, run "
          f"theaipanel finish {run_dir.name}."))
    return 6


def brief_pending_gate(run_dir: pathlib.Path, n: int, version: dict, final_draft: pathlib.Path, reason: str,
                       out=print) -> int:
    """Panel bitmek üzere ama brief'in tur n'den sonra geçerli bir sürümü hiçbir turda incelenmedi
    (tur sınırı dolduğu için yeni tur açılamıyor). Run bitmez; kullanıcı açıkça seçer."""
    meta = load_run(run_dir)
    asama.ayarla(meta, Asama.BRIEF_BEKLIYOR, {"round": n, "version": version["version"], "reason": reason,
                                              "final_draft": final_draft.relative_to(run_dir).as_posix()})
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
    out(yonerge(f"  - theaipanel continue {run_dir.name} --brief-round  → max_rounds bir artar, tur {n + 1} "
          f"görev tanımı v{v} ile çalışır",
          f"  - theaipanel continue {run_dir.name} --brief-round  → increase max_rounds by one and review brief v{v} "
          f"in round {n + 1}"))
    out(yonerge(f"  - theaipanel finish {run_dir.name}  → görev tanımı v{v} incelenmeden, tur {n}'in değerlendirmesiyle bitirir",
          f"  - theaipanel finish {run_dir.name}  → finish with the round {n} review and leave brief v{v} unreviewed"))
    return 8


def conclude(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str, cfg: dict, out=print, *,
             neden: str | None = None) -> int:
    """Panelin kendi bitişi (durma kuralı, max_rounds, değişiklik yok). gate: auto → hemen biter;
    manual → son-kabul.md yazılır ve run kullanıcının kabulünü bekler (theaipanel finish).
    Son sınav hakemi bu çalışmada açıksa önce o çalışır (sonucu son-kabul.md'de görünür)."""
    from .holdout import maybe_run_at_conclusion
    maybe_run_at_conclusion(run_dir, final_draft, cfg, out)
    if load_run(run_dir)["gate"] == "auto":
        finish(run_dir, final_draft, reason, cfg, out)
        return 0
    return request_final_acceptance(run_dir, final_draft, reason, out, neden=neden, cfg=cfg)


def _fenced_text(text: str) -> list[str]:
    text = text.rstrip()
    if not text:
        return [_("(değişiklik yok)", "(no changes)"), ""]
    # Metnin kendi kod çitleri (```), farkı saran çiti kapatmasın: çit, metindeki en uzun çitten uzun seçilir.
    longest = max((len(m.group(1)) for m in re.finditer(r"(?m)^[ +-]? {0,3}(`{3,})", text)), default=2)
    fence = "`" * (longest + 1)
    return [f"{fence}diff", text, fence, ""]


def _fenced(path: pathlib.Path) -> list[str]:
    return _fenced_text(read(path))


def bastan_sona_fark(run_dir: pathlib.Path, final_draft: pathlib.Path) -> str | None:
    """İlk metin (tur 1'in taslağı) ile son taslak arasındaki fark: bütün turlardaki düzeltmelerin, kısaltmaların ve
    son kabuldeki elle düzenlemelerin toplamı. Son turun farkı tek başına önceki turlarda değişeni göstermez.
    Değişiklik yoksa ''; ilk taslak okunamıyorsa None."""
    meta = load_run(run_dir)
    first = round_dir(run_dir, 1) / f"draft{meta['draft_suffix']}"
    try:
        before, after = read(first), read(final_draft)
    except (OSError, UnicodeDecodeError):
        return None
    rel = lambda p: p.relative_to(run_dir).as_posix()
    return fark_metni(before, after,
                      fromfile=_(f"ilk metin ({rel(first)})", f"first text ({rel(first)})"),
                      tofile=_(f"son taslak ({rel(final_draft)})", f"final draft ({rel(final_draft)})"))


def write_final_review(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str,
                       cfg: dict | None = None) -> pathlib.Path:
    """son-kabul.md: ilk metinden son taslağa bütün fark, son revizyonun ve kısaltmaların öncesi/sonrası farkı,
    korunan cümlelerin durumu, kalan [YAZAR] işaretleri ve açık maddeler.
    cfg: çalışmanın ayarları (bağımsız hakemin sonucu etkin rol ayarına göre seçilir); verilmezse okunur."""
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

    # Önce bütünün farkı: yalnızca son turun farkı, önceki turlarda değişeni göstermez.
    whole = bastan_sona_fark(run_dir, final_draft)
    if whole is not None:
        L += [_("## Baştan sona: ilk metin → son taslak", "## Start to finish: first text → final draft"), "",
              _("Bütün turlardaki değişikliklerin toplamı. Aşağıdaki 1. ve 2. bölüm yalnızca son turu gösterir.",
                "The sum of the changes from every round. Sections 1 and 2 below show only the last round."), ""]
        L += _fenced_text(whole) if whole else [_("İlk metin ile son taslak aynı: hiçbir değişiklik yok.",
                                                   "The first text and the final draft are identical."), ""]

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

    L += son_tur_uygulama_satirlari(run_dir, son_tur_uygulamalari(run_dir, final_draft))
    tutarsiz = rmeta.get("tutarlilik") or []
    if tutarsiz:
        L += [_("**Tutarlılık denetimi** (son düzeltmede düzelticinin raporu ile metin şu yerlerde uyuşmuyor; panel "
                "hiçbirini kendiliğinden değiştirmedi, kabul etmeden önce bakın):",
                "**Consistency check** (in the last revision the reviser's report and the text disagree in these "
                "places; the panel changed none of them, check before accepting):"), ""]
        L += [f"- {b['mesaj']}" for b in tutarsiz] + [""]
    buyume = rmeta.get("growth") or {}
    if buyume.get("final", 0) > buyume.get("budget", 0) > 0:
        L += [_(f"**Uzunluk:** son düzeltme metni {buyume['before']} kelimeden {buyume['final']} kelimeye çıkardı; "
                f"{buyume['items']} onaylı madde için pay {buyume['budget']} kelimeydi. Eklenenleri yukarıdaki "
                f"farkta gözden geçirin.",
                f"**Length:** the last revision grew the text from {buyume['before']} to {buyume['final']} words; "
                f"the budget for {buyume['items']} approved item(s) was {buyume['budget']} words. Review the "
                f"additions in the diff above."), ""]

    markers = author_marker_lines(text)
    L += [_("## 4. Kalan [YAZAR] işaretleri", "## 4. Remaining [YAZAR] markers"), ""]
    if markers:
        L += [_(f"Doldurmanız ya da silmeniz gereken {len(markers)} alan (açıklamalı `[YAZAR: ...]` ve yalın "
                f"`[YAZAR]`):",
                f"{len(markers)} field(s) for you to fill in or delete (annotated `[YAZAR: ...]` and bare "
                f"`[YAZAR]`):"), ""]
    L += ([f"- {m}" for m in markers] or [_("Yok.", "None.")]) + [""]
    open_items = [e for e in load_json(run_dir / "ledger.json", []) if e["status"] in ("acik", "beklemede")]
    L += [_("## 5. Açık ya da beklemede kayıtlar", "## 5. Open or pending records"), ""]
    L += [f"- {e['id']} [{deger(e['severity'])}, {deger(e['status'])}] {e['title']}" for e in open_items] or [_("Yok.", "None.")]
    from .holdout import final_review_lines
    holdout = final_review_lines(run_dir, final_draft, cfg)
    if holdout:
        L += [""] + holdout
    path = run_dir / "son-kabul.md"
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    return path


def son_tur_uygulamalari(run_dir: pathlib.Path, final_draft: pathlib.Path,
                         blocking=("kritik", "major")) -> dict[str, list[str]]:
    """Son taslağı üreten turda yazarın kabul ettiği maddelerin akıbeti, üç ayrı liste (hiçbiri ötekinin yerine
    sayılmaz):
    - "sinanmayan": metne işlendiği gösterildi ama hiçbir hakem turu görmedi (yalnızca kritik/önemli maddeler);
    - "dogrulanamayan": düzeltici uyguladığını bildirdi ya da sonuç bildirmedi, panel metinde doğrulayamadı
      (her önem derecesi: yazar kabul etti ama metinde olmayabilir);
    - "uygulanamayan": düzeltici uygulayamadığını bildirdi ya da taslak hiç değişmedi (her önem derecesi).
    Her satır maddenin kimliğini, başlığını ve yazar eylemi değiştirdiyse onayladığı eylemi taşır."""
    n = round_no(final_draft.parent) - 1
    sonuc: dict[str, list[str]] = {"sinanmayan": [], "dogrulanamayan": [], "uygulanamayan": []}
    for e in load_json(run_dir / "ledger.json", []):
        h = next((h for h in e.get("history", []) if h["round"] == n), None)
        if not h or h.get("user_decision") != "kabul" or e.get("source") == "orkestrator":
            continue
        satir = f"{h.get('plan_id') or '?'} ({e['id']}, {deger(e['severity'])}) {e['title']}"
        if eylem_degisti(h):
            satir += _(f" — onayladığınız eylem: {onaylanan_eylem(h)['action']}",
                       f" — the action you approved: {onaylanan_eylem(h)['action']}")
        if h.get("uygulama") == "dogrulanamadi":
            sonuc["dogrulanamayan"].append(satir)
        elif h.get("uygulama") == "uygulanamadi":
            sonuc["uygulanamayan"].append(satir)
        elif h.get("applied") and e["severity"] in blocking:
            sonuc["sinanmayan"].append(satir)
    return sonuc


def unverified_changes(run_dir: pathlib.Path, final_draft: pathlib.Path,
                       blocking=("kritik", "major")) -> list[str]:
    """Son taslağı üreten turda metne işlendiği gösterilen ama hiçbir hakemin görmediği kritik/önemli plan maddeleri.
    İşlendiği doğrulanamayan maddeler burada sayılmaz (son_tur_uygulamalari → "dogrulanamayan")."""
    return son_tur_uygulamalari(run_dir, final_draft, blocking)["sinanmayan"]


def son_tur_uygulama_satirlari(run_dir: pathlib.Path, durum: dict[str, list[str]]) -> list[str]:
    """son-kabul.md için: son turda kabul edilen maddelerin üç ayrı listesi (boş olan yazılmaz)."""
    L: list[str] = []
    if durum.get("dogrulanamayan"):
        L += [_("**Metne işlendiği doğrulanamayan maddeler** (kabul ettiniz; düzeltici uyguladığını bildirdi ya da "
                "sonuç bildirmedi, ama panel değişikliği metinde doğrulayamadı. Son taslakta kendiniz denetleyin; "
                "eksikse son taslağı düzenleyin):",
                "**Items whose application could not be verified** (you accepted them; the reviser reported them "
                "as applied or reported no result, but the panel could not confirm the change in the text. Check "
                "the final draft yourself and edit it if the change is missing):"), ""]
        L += [f"- {u}" for u in durum["dogrulanamayan"]] + [""]
    if durum.get("uygulanamayan"):
        L += [_("**Uygulanamayan maddeler** (kabul ettiniz ama düzeltici uygulayamadı; metinde yoklar, madde açık "
                "kaldı):",
                "**Items that were not applied** (you accepted them but the reviser could not apply them; they are "
                "missing from the text and the item stays open):"), ""]
        L += [f"- {u}" for u in durum["uygulanamayan"]] + [""]
    if durum.get("sinanmayan"):
        L += [_("**Hakemlerce sınanmayan kritik/önemli değişiklikler** (son turda metne işlendi ama hiçbir hakem "
                f"görmedi; doğrulama turu için `theaipanel continue {run_dir.name} --verify-round`):",
                "**Unverified critical or major changes** (written into the text in the last round but not yet "
                f"seen by a reviewer; to verify run `theaipanel continue {run_dir.name} --verify-round`):"), ""]
        L += [f"- {u}" for u in durum["sinanmayan"]] + [""]
    return L


def request_final_acceptance(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str, out=print, *,
                             neden: str | None = None, cfg: dict | None = None) -> int:
    """gate: manual → run bitmez; son-kabul.md yazılır, kullanıcı theaipanel finish ile kabul eder."""
    write_final_review(run_dir, final_draft, reason, cfg)
    meta = load_run(run_dir)
    uygulama = son_tur_uygulamalari(run_dir, final_draft)
    from .holdout import etkin_rol_izi
    # Son kabul raporu sonradan (ör. son taslak düzenlenince) ayarlar elde olmadan yeniden yazılabilir: bağımsız
    # hakemin hangi rol ayarıyla seçildiği kayıtta durur. Ayar verilmediyse önceki kayıt korunur.
    onceki_iz = (meta.get("awaiting_final_acceptance") or {}).get("holdout_rol_izi")
    rol_izi = etkin_rol_izi(run_dir, cfg) if cfg is not None else onceki_iz
    asama.ayarla(meta, Asama.SON_KABUL, {"final_draft": final_draft.relative_to(run_dir).as_posix(), "reason": reason,
                                         "neden": neden,
                                         "sha256": sha256(final_draft),
                                         "unverified": uygulama["sinanmayan"],
                                         "dogrulanamayan": uygulama["dogrulanamayan"],
                                         "uygulanamayan": uygulama["uygulanamayan"],
                                         "holdout_rol_izi": rol_izi,
                                         "requested": datetime.datetime.now().isoformat(timespec="seconds")})
    write_json(run_dir / "run.json", meta)
    gunluk.ekle(run_dir, "son_kabul_istendi", tur=round_no(final_draft.parent), neden=reason)
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name}: son kabul bekleniyor ({reason})",
                           f"{run_dir.name}: awaiting final acceptance ({reason})"))
    for diff in last_revision_diffs(run_dir, final_draft):
        rel = diff.relative_to(run_dir).as_posix()
        out(_(f"\n--- Son düzeltmenin diff'i: {rel}", f"\n--- Latest revision diff: {rel}"))
        out(read(diff).rstrip() or _("(değişiklik yok)", "(no changes)"))
    markers = author_marker_lines(read(final_draft))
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
    out(_(f"Önce {rel}'yi okuyun (ilk metinden son taslağa bütün fark, son düzeltmenin ve kısaltmanın farkı, "
          f"korunan cümleler).",
          f"First read {rel} (the full first-to-final diff, revision and shortening diffs, protected sentences)."))
    if info.get("dogrulanamayan"):
        out(_(f"Kabul ettiğiniz {len(info['dogrulanamayan'])} maddenin metne işlendiği doğrulanamadı (son taslakta "
              f"kendiniz denetleyin):",
              f"{len(info['dogrulanamayan'])} item(s) you accepted could not be verified in the text (check the "
              f"final draft yourself):"))
        for u in info["dogrulanamayan"]:
            out(f"  - {u}")
    if info.get("uygulanamayan"):
        out(_(f"Kabul ettiğiniz {len(info['uygulanamayan'])} madde uygulanamadı (metinde yok, madde açık kaldı):",
              f"{len(info['uygulanamayan'])} item(s) you accepted were not applied (missing from the text; the "
              f"item stays open):"))
        for u in info["uygulanamayan"]:
            out(f"  - {u}")
    if info.get("unverified"):
        out(_(f"Son turda metne işlenen {len(info['unverified'])} kritik/önemli madde hiçbir hakem turunda sınanmadı:",
              f"The last round applied {len(info['unverified'])} critical or major item(s) still awaiting review:"))
        for u in info["unverified"]:
            out(f"  - {u}")
        out(yonerge(f"Bir doğrulama turu için: theaipanel continue {run_dir.name} --verify-round "
              f"(max_rounds bir artar, son taslak hakemlere gider)",
              f"For a verification round: theaipanel continue {run_dir.name} --verify-round "
              f"(increases max_rounds by one and sends the final draft to reviewers)"))
    out(yonerge(f"Kabul için: theaipanel finish {run_dir.name}", f"To accept: theaipanel finish {run_dir.name}"))
    return 0


def finish(run_dir: pathlib.Path, final_draft: pathlib.Path, reason: str, cfg: dict, out=print, *,
           show_diffs: bool = True) -> None:
    from .holdout import is_enabled, last_result, note
    meta = load_run(run_dir)
    markers = author_markers(read(final_draft))
    from .holdout import holdout_cfg
    # Etkin rol ayarının sonucu: hakem A → B → A diye değiştirildiyse B'nin raporu A'nın sonucu diye yazılmaz.
    holdout_rec = last_result(run_dir, final_draft, entry=holdout_cfg(cfg))
    asama.ayarla(meta, Asama.BITTI)                     # biten çalışmada bekleme kalmaz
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
        for m in author_marker_lines(read(final_draft)):
            out(f"  - {m}")
    out(_(f"\nÇalışma bitti: {reason}. Son metin: {final_text}", f"\nWork finished: {reason}. Final text: {final_text}"))
    if silent:
        out(_("\nHakem geri bildirimi:", "\nReviewer feedback:"))
        for line in silent_reviewer_lines(silent):
            out(line if line.startswith("- ") else "  " + line)
    from . import ilk_izlenim
    out(Yonerge("\n" + ilk_izlenim.satir()))           # web ve MCP kendi bitiş ekranında gösterir


def kapi_celiskisi(run_dir: pathlib.Path, meta: dict) -> list[str]:
    """Çalışma kaydı (run.json) ile çalışmanın ayar dosyası (ayarlar.yaml) arasındaki farklar (gate, max_rounds).
    Eski sürümlerde başlangıçtaki komut satırı seçenekleri ayar dosyasına yazılmıyordu; böyle bir çalışmada iki kayıt
    çelişirse karar adımı kendiliğinden geçilmez, kullanıcıya gösterilir."""
    from .config import CalismaAyariBozuk, calisma_ayarlari
    try:
        kendi = calisma_ayarlari(run_dir) or {}
    except CalismaAyariBozuk:
        return []
    return [k for k in ("gate", "max_rounds") if k in kendi and kendi[k] != meta.get(k)]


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
    bu olmadan dokunulmamış decisions.yaml uygulanmaz.
    Çalışmanın aşaması tek yerden okunur (asama.oku): eski run.json'da birden çok bekleme kaydı kalmışsa da öncelik
    sırası durum ekranıyla aynıdır."""
    meta = load_run(run_dir)
    simdiki, bilgi = asama.oku(meta)
    if simdiki is Asama.BITTI:
        out(read(run_dir / "summary.md"))
        return 0
    if simdiki is Asama.SON_KABUL:
        if not verify_round:
            return final_acceptance_message(run_dir, bilgi, out)
        accept = bilgi
        asama.ayarla(meta, Asama.TUR)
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
        simdiki, bilgi = Asama.TUR, None
    if sync_brief_copies(run_dir):
        out(_("BİLGİ: yarım kalan görev tanımı güncellemesi tamamlandı (input/brief.md en son sürümle eşitlendi).",
              "INFO: the interrupted brief update is complete (input/brief.md now matches the latest version)."))
    auto = meta["gate"] == "auto"
    celiski = kapi_celiskisi(run_dir, meta)
    if auto and celiski:
        auto = False
        out(_(f"UYARI: çalışmanın kaydı ile ayar dosyası çelişiyor ({', '.join(celiski)}); karar adımı kendiliğinden "
              f"geçilmiyor. Ayarları web arayüzünde (çalışmanın Ayarlar sayfası) gözden geçirin.",
              f"WARNING: the work's record and its settings file disagree ({', '.join(celiski)}); the gate is not "
              f"passed automatically. Review the work's settings in the web interface."))
    forced = None  # awaiting_decision: aynı turun kararları yeniden işlenir
    if simdiki is Asama.BRIEF_BEKLIYOR:
        info = bilgi
        if not brief_round:
            return brief_pending_message(run_dir, info, out)
        asama.ayarla(meta, Asama.TUR)
        meta["max_rounds"] = max(meta["max_rounds"], info["round"] + 1)
        write_json(run_dir / "run.json", meta)
        gunluk.ekle(run_dir, "brief_ek_tur", tur=info["round"] + 1, surum=info["version"],
                    max_rounds=meta["max_rounds"])
        commit_path(run_dir, _(f"{run_dir.name}: görev tanımı v{info['version']} için ek tur (max_rounds {meta['max_rounds']})",
                               f"{run_dir.name}: extra round for brief v{info['version']} (max_rounds {meta['max_rounds']})"))
        out(_(f"max_rounds {meta['max_rounds']} oldu; tur {info['round'] + 1} görev tanımı v{info['version']} ile çalışıyor.",
              f"max_rounds is now {meta['max_rounds']}. Round {info['round'] + 1} will use brief v{info['version']}."))
    elif simdiki is Asama.KARAR_BEKLIYOR:
        info = bilgi
        if sha256(round_dir(run_dir, info["round"]) / "decisions.yaml") == info["decisions_sha256"]:
            return decision_message(run_dir, info, out)
        forced = info["round"]
    elif simdiki in (Asama.BITIS_KISALTMASI, Asama.SON_DENETIM):
        info = bilgi
        if simdiki is Asama.SON_DENETIM:
            # Bitiş aşaması (bağımsız hakem, son kabul) yarıda kaldı: yeni hakem turu açılmaz, oradan sürer.
            out(_("Yarıda kalan bitiş aşaması sürüyor (yeni hakem turu açılmıyor).",
                  "Resuming the interrupted finishing step (no new review round)."))
        return final_length_gate(run_dir, info["round"], run_dir / info["final_draft"], info["reason"], cfg, out,
                                 neden=info.get("neden"))
    elif simdiki is Asama.KISALTMA:
        try:
            code = resume_shortening(run_dir, cfg, out)
        except GateError as e:
            out(str(e))
            out(yonerge(f"Düzeltip yeniden çalıştırın: theaipanel continue {run_dir.name}",
                        f"Fix the issue and rerun: theaipanel continue {run_dir.name}"))
            return 4
        except RuntimeError as e:
            out(str(e))
            out(yonerge(f"Tekrar denemek için: theaipanel continue {run_dir.name}",
                        f"To retry: theaipanel continue {run_dir.name}"))
            return 1
        if code is not None:
            return code
    elif simdiki is Asama.YAZAR_BILGISI:
        try:
            if not resume_author_input(run_dir, cfg, out):
                return 0
        except GateError as e:
            out(str(e))
            out(yonerge(f"Düzeltip yeniden çalıştırın: theaipanel continue {run_dir.name}",
                        f"Fix the issue and rerun: theaipanel continue {run_dir.name}"))
            return 4
        except RuntimeError as e:
            out(str(e))
            out(yonerge(f"Tekrar denemek için: theaipanel continue {run_dir.name}",
                        f"To retry: theaipanel continue {run_dir.name}"))
            return 1
    while True:
        n = forced or latest_round(run_dir)
        forced = None
        rd = round_dir(run_dir, n)
        if n > 1 and not (rd / "mapping.json").exists():
            # Önceki turun geçişi (sıradaki aşama) kaydedilmiş ama run.json'a işlenmeden kesilmiş olabilir: hakemler
            # yeniden çağrılmadan önce o geçiş tamamlanır (ör. son tur bittiyse bitiş aşaması sürer).
            sonuc = _yarim_gecis(run_dir, n - 1, cfg, out)
            if sonuc is not None:
                return sonuc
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
                _hakem_bekleme(run_dir, {"round": n, "got": got, "need": need})
                return quorum_message(run_dir, n, mapping, got, need, out)
        partial_reviewers = False
        if not (rd / "editor.json").exists():
            if run_editor(run_dir, n, cfg, out=out) is None:
                got = len(load_reviews(rd))
                if not got:
                    _hakem_bekleme(run_dir, {"round": n, "got": 0,
                                             "need": min(int(cfg.get("min_reviewers") or 1),
                                                         len(load_json(rd / "mapping.json", {})))})
                what = (_("Editör başarısız", "Editor failed") if got else
                        _("Hiçbir hakem rapor vermedi", "No reviewer submitted a report"))
                out(_(f"{what}; ayrıntı {gosterim_yolu(rd)}.", f"{what}. See {gosterim_yolu(rd)} for details."))
                out(yonerge(f"Tekrar denemek için: theaipanel continue {run_dir.name}",
                            f"To retry: theaipanel continue {run_dir.name}"))
                return 1
            _hakem_bekleme(run_dir, None)
            if not auto:
                return gate_message(run_dir, n, out)

        # Kapı geçildi: kullanıcı kararlarını işle ve revize et. Editörün önerisi kendiliğinden uygulanmaz:
        # kullanıcı her plan maddesine karar vermiş, dosyayı düzenlemiş ya da --accept-all demiş olmalı.
        # Önce karar belgesinin bütünü: geçersiz değer (ör. `RET`) ya da çelişen kararlar varsa hiçbir şey
        # uygulanmaz, toplu kabul de dosyayı değiştirmez.
        try:
            kararlar.belgeyi_denetle(kararlar.oku(rd))
        except GateError as e:
            out(str(e))
            out(yonerge(f"Düzeltip yeniden çalıştırın: theaipanel continue {run_dir.name}",
                        f"Fix the issue and rerun: theaipanel continue {run_dir.name}"))
            return 4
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
            out(yonerge(f"Düzeltip yeniden çalıştırın: theaipanel continue {run_dir.name}",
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
            after = revise(run_dir, n, normal, cfg, out=out, budget=duzeltme_payi(run_dir, n, before, normal, cfg))
            durumlar = (madde_durumlari(read(rd / "revision.md"), normal, before, after) if normal else {})
            if normal:
                report_protection(run_dir, n, normal, rd / "revision.md", after, out)
                after = buyume_denetimi(run_dir, n, before, after, normal, cfg, out)
                tutarlilik_denetimi(run_dir, n, rd / "revision.md", normal, before, after, out)
            short = None
            if shortening:
                short = run_shortening(run_dir, n, after, shortening[0], cfg, out)
                if short["status"] != "protected_failed":
                    write_diff(rd, after, short["text"], meta["draft_name"], filename="changes-kisaltma.diff")
                    after = short["text"]
                    durumlar[shortening[0]["ledger_id"]] = "uygulandi"
        except RuntimeError as e:
            write_summary(run_dir)
            commit_path(run_dir, _(f"{run_dir.name} r{n:02d}: düzeltme başarısız",
                                   f"{run_dir.name} r{n:02d}: revision failed"))
            out(str(e))
            out(yonerge(f"Tekrar denemek için: theaipanel continue {run_dir.name}",
                        f"To retry: theaipanel continue {run_dir.name}"))
            return 1
        changed = write_diff(rd, before, after, meta["draft_name"])
        out(_(f"  {changed} satır değişti → {rd.name}/changes.diff", f"  {changed} lines changed → {rd.name}/changes.diff"))
        _uygulama_ozeti(normal, durumlar, out, rapor=read(rd / "revision.md") if normal else "", sonra=after)
        nd = round_dir(run_dir, n + 1)
        next_draft = nd / f"draft{meta['draft_suffix']}"
        # Sıradaki aşama, taslak yazılmadan ÖNCE bu turun kaydına yazılır (tek kayıt: hangi taslağa ait olduğu
        # özetiyle). Taslak ile run.json arasında kesilirse continue hakemleri yeniden çağırmaz; bu geçişi tamamlar.
        gecis = {"tur": n, "taslak_sha256": metin_ozeti(after), "uygulama": durumlar}
        blockers = state["open_blocking"] + [x for x in state["oscillating"] if x not in state["open_blocking"]]
        pending = pending_version(meta, n)
        if short and short["status"] == "protected_failed":
            gecis.update(asama="kisaltma", madde=shortening[0], kisaltma=short)
        elif waiting:
            gecis.update(asama="yazar_bilgisi", bilgi={"round": n, "items": waiting})
        elif not final and after == before and blockers:
            detail = _(*(_STALLED_REASONS[0] if state["open_blocking"] else _STALLED_REASONS[1]))
            gecis.update(asama="karar_bekliyor", bilgi={
                "round": n, "open_blocking": blockers,
                "reason": _(f"metin değişmedi ama {detail}", f"the draft did not change but {detail}"),
                "decisions_sha256": sha256(rd / "decisions.yaml")})
        elif pending and n < meta["max_rounds"] and (state["stop"] or after == before):
            gecis.update(asama="tur", brief_surumu=pending["version"])
        elif state["stop"]:
            gecis.update(asama="bitis", neden="durma_kurali",
                         reason=_(f"durma kuralı tur {n}'de sağlandı", f"the stopping rule was met in round {n}"))
        elif n >= meta["max_rounds"]:
            gecis.update(asama="bitis", neden="tur_siniri",
                         reason=_(f"max_rounds ({meta['max_rounds']}) doldu",
                                  f"max_rounds ({meta['max_rounds']}) was reached"))
        elif after == before:
            gecis.update(asama="bitis", neden="degisiklik_yok",
                         reason=_("onaylı değişiklik yok; yeni tur anlamsız", "no approved changes warrant another round"))
        else:
            gecis.update(asama="tur")
        update_round_meta(rd, gecis=gecis)
        write_draft(next_draft, after)
        sonuc = _gecisi_uygula(run_dir, n, gecis, cfg, out)
        if sonuc is not None:
            return sonuc
        meta = load_run(run_dir)
        # Sonraki tur: döngünün başı hakemleri ve editörü çalıştırır.


def metin_ozeti(metin: str) -> str:
    import hashlib
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def _gecisi_uygula(run_dir: pathlib.Path, n: int, gecis: dict, cfg: dict, out=print) -> int | None:
    """Tur n'in düzeltmesinden sonraki geçiş (gecis kaydı, round.json): defterdeki uygulama sonuçları, run.json'daki
    aşama ve kullanıcıya ileti. Tekrar çalıştırılabilir: kesintiden sonra aynı kayıtla yeniden çağrılır.
    None → sonraki hakem turu; aksi hâlde çıkış kodu."""
    meta = load_run(run_dir)
    next_draft = round_dir(run_dir, n + 1) / f"draft{meta['draft_suffix']}"
    ledger = load_json(run_dir / "ledger.json", [])
    uygulama_isle(ledger, n, gecis.get("uygulama") or {})
    write_json(run_dir / "ledger.json", ledger)
    tur = gecis.get("asama")
    if tur == "kisaltma":
        return shortening_blocked(run_dir, n, gecis["madde"], gecis["kisaltma"], out)
    if tur == "yazar_bilgisi":
        asama.ayarla(meta, Asama.YAZAR_BILGISI, gecis["bilgi"])
    elif tur == "karar_bekliyor":
        asama.ayarla(meta, Asama.KARAR_BEKLIYOR, gecis["bilgi"])
    elif tur == "bitis":
        asama.ayarla(meta, Asama.SON_DENETIM, {"round": n, "final_draft": next_draft.relative_to(run_dir).as_posix(),
                                               "reason": gecis["reason"], "neden": gecis["neden"]})
    else:
        asama.ayarla(meta, Asama.TUR)
    meta["son_gecis"] = n
    write_json(run_dir / "run.json", meta)
    write_summary(run_dir)
    commit_path(run_dir, f"{run_dir.name} r{n:02d}: revision")
    if tur == "yazar_bilgisi":
        return awaiting_message(run_dir, gecis["bilgi"]["items"], n, out)
    if tur == "karar_bekliyor":
        return decision_message(run_dir, meta["awaiting_decision"], out)
    if tur == "bitis":
        return final_length_gate(run_dir, n, next_draft, gecis["reason"], cfg, out, neden=gecis["neden"])
    if gecis.get("brief_surumu"):
        # Bitmek için tur n'in değerlendirmesi yetmez: yeni brief'i hiçbir hakem görmedi.
        v = gecis["brief_surumu"]
        out(_(f"Görev tanımı v{v} henüz hiçbir turda incelenmedi; panel bitmiyor, tur {n + 1} bu sürümle çalışıyor.",
              f"Brief v{v} has yet to be reviewed. The panel will review it in round {n + 1}."))
    return None


def _yarim_gecis(run_dir: pathlib.Path, n: int, cfg: dict, out=print) -> int | None:
    """Tur n'in geçişi kaydedildi ama run.json'a işlenmeden kesildiyse tamamlar. None → olağan akış sürer."""
    gecis = load_json(round_dir(run_dir, n) / "round.json", {}).get("gecis")
    meta = load_run(run_dir)
    if not isinstance(gecis, dict) or gecis.get("tur") != n or meta.get("son_gecis") == n:
        return None
    taslak = round_dir(run_dir, n + 1) / f"draft{meta['draft_suffix']}"
    if metin_ozeti(read(taslak)) != gecis.get("taslak_sha256"):
        rel = gosterim_yolu(taslak)
        out(_(f"Tur {n} kesintiyle yarıda kaldı ve {rel} sonradan değişti; panel yazdığı taslağı tanıyamadığı için "
              f"devam etmiyor. Değişikliği geri alın ya da çalışmayı bitirin.",
              f"Round {n} was interrupted and {rel} changed afterwards; the panel does not recognise the draft it "
              f"wrote, so it does not continue. Undo the change or finish the work."))
        out(yonerge(f"Açık maddelerle bitirmek için: theaipanel finish {run_dir.name}",
                    f"To finish with open records: theaipanel finish {run_dir.name}"))
        return 1
    out(_(f"Tur {n} kesintiyle yarıda kalmıştı; kaydedilen sonraki adım tamamlanıyor (hakemler yeniden çağrılmıyor).",
          f"Round {n} was interrupted; completing the recorded next step (reviewers are not called again)."))
    return _gecisi_uygula(run_dir, n, gecis, cfg, out)


def _hakem_bekleme(run_dir: pathlib.Path, bilgi: dict | None) -> None:
    """Asgari hakem sayısı sağlanmadı (bilgi) ya da sağlandı (None): durum run.json'da açıkça tutulur."""
    meta = load_run(run_dir)
    if bilgi is None and "awaiting_reviewers" not in meta:
        return
    asama.ayarla(meta, Asama.TUR if bilgi is None else Asama.HAKEM_EKSIK, bilgi)
    write_json(run_dir / "run.json", meta)


def ilk_tur(run_dir: pathlib.Path, cfg: dict, out=print) -> int:
    """İlk tur: hakemler, sonra her girişte (komut satırı, web, MCP) aynı ilerleme kuralı (continue_run): asgari
    hakem sayısı (min_reviewers) sağlanmadan editör çalışmaz; manual kapıda karar adımında durur."""
    run_reviews(run_dir, 1, cfg, out=out)
    rd = round_dir(run_dir, 1)
    if not load_reviews(rd):
        _hakem_bekleme(run_dir, {"round": 1, "got": 0,
                                 "need": min(int(cfg.get("min_reviewers") or 1), len(load_json(rd / "mapping.json", {})))})
        out(_(f"Tur 1: hiçbir hakem rapor vermedi; editör çalıştırılmadı. Ayrıntı: {gosterim_yolu(rd)}.",
              f"Round 1: no reviewer submitted a report, so the editor did not run. Details: {gosterim_yolu(rd)}."))
        out(yonerge(f"Tekrar denemek için: theaipanel continue {run_dir.name}",
                    f"To retry: theaipanel continue {run_dir.name}"))
        return 1
    return continue_run(run_dir, cfg, out=out)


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
    out(yonerge(f"Seçenekler ({rel}/decisions.yaml): kaydı reddedin (decision: ret) ya da action'i düzelticinin "
          f"uygulayabileceği biçimde yeniden yazın; sonra theaipanel continue {run_dir.name}",
          f"Options ({rel}/decisions.yaml): reject the record (decision: ret) or rewrite action so the reviser can "
          f"apply it. Then run theaipanel continue {run_dir.name}."))
    out(yonerge(f"Açık maddelerle bitirmek için: theaipanel finish {run_dir.name}",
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
    out(yonerge("Seçenekler:", "Options:"))
    out(yonerge(f"  - theaipanel continue {run_dir.name} --retry-reviewers  → eksik hakemleri yeniden çağırır",
                f"  - theaipanel continue {run_dir.name} --retry-reviewers  → retry missing reviewers"))
    out(yonerge(f"  - theaipanel continue {run_dir.name} --partial-reviewers    → bu turu gelen {got} raporla sürdürür",
          f"  - theaipanel continue {run_dir.name} --partial-reviewers  → continue this round with {got} report(s)"))
    return 9


def onay_bekliyor_message(run_dir: pathlib.Path, n: int, bekleyen: list[str], out=print) -> int:
    """decisions.yaml'a dokunulmamış: editörün planı kullanıcı onayı olmadan uygulanmaz."""
    rel = gosterim_yolu(round_dir(run_dir, n))
    out(_(f"\nKarar adımı (tur {n}): editörün planındaki {len(bekleyen)} maddeye ({', '.join(bekleyen)}) henüz karar "
          f"vermediniz; hiçbir şey uygulanmadı.",
          f"\nDecision gate (round {n}): you have not decided on {len(bekleyen)} item(s) in the editor's plan "
          f"({', '.join(bekleyen)}). Nothing was applied."))
    out(yonerge(f"Seçenekler:\n"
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
    out(yonerge(f"\nKarar adımı (tur {n}): önce {rel}/editor.md'yi okuyun, gerekirse {rel}/decisions.yaml'i düzenleyin.",
          f"\nDecision gate (round {n}): read {rel}/editor.md, then edit {rel}/decisions.yaml if needed."))
    out(yonerge(f"Sonra: theaipanel continue {run_dir.name}   (kararı boş kalan maddelerin hepsini kabul etmek için: "
          f"theaipanel continue {run_dir.name} --accept-all)",
          f"Then: theaipanel continue {run_dir.name}   (to accept every item still without a decision: "
          f"theaipanel continue {run_dir.name} --accept-all)"))
    return 0
