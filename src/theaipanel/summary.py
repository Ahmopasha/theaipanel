"""summary.md: tur başına bir satır + hakem başına katkı tablosu."""
from __future__ import annotations

import json
import pathlib
import re

from .dil import _
from .ledger import eylem_degisti, onaylanan_eylem
from .length import count_words
from .report import QUICK_REPLY_S, call_flags, quick_reply, schema_value

SEVS = ("kritik", "major", "minor")


def _load(p: pathlib.Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _rounds(run_dir: pathlib.Path) -> list[tuple[int, pathlib.Path]]:
    out = []
    for d in sorted(run_dir.glob("tur-*")):
        if (d / "mapping.json").exists():
            out.append((int(d.name.split("-")[1]), d))
    return out


def silent_reviewers(run_dir: pathlib.Path) -> list[dict]:
    """Çalıştığı turların hiçbirinde rapor veremeyen hakemler (ör. her turda zaman aşımı ya da 503).

    Bir turda en az bir kez rapor veren hakem listeye girmez. Her öge: id, adapter, model, tur sayısı ve son hata."""
    seen: dict[str, dict] = {}
    for _n, d in _rounds(run_dir):
        for m in (_load(d / "mapping.json", {}) or {}).values():
            rid = m.get("reviewer")
            if not rid:
                continue
            e = seen.setdefault(rid, {"id": rid, "adapter": m.get("adapter"), "model": m.get("model"),
                                      "rounds": 0, "ok": False, "last_error": None})
            e["rounds"] += 1
            e["ok"] = e["ok"] or bool(m.get("ok"))
            if not m.get("ok") and m.get("error"):
                e["last_error"] = str(m["error"])[:200]
    return [{k: v for k, v in e.items() if k != "ok"} for e in seen.values() if not e["ok"]]


def silent_reviewer_lines(entries: list[dict]) -> list[str]:
    """Rapor vermeyen hakemler için kullanıcıya ayrı geri bildirim (öneri; karar kullanıcınındır)."""
    lines = []
    for e in entries:
        ne = f"{e['id']} ({e.get('adapter') or '?'})"
        hata = _(f" Son hata: {e['last_error']}.", f" Last error: {e['last_error']}.") if e.get("last_error") else ""
        lines.append(_(f"- {ne} bu çalışmanın {e['rounds']} turunun hiçbirinde rapor veremedi.{hata}",
                       f"- {ne} produced no report in any of this work's {e['rounds']} round(s).{hata}"))
    if lines:
        lines.append(_("Bu hakemi sonraki çalışmaların ayarlarından çıkarmayı düşünebilirsiniz; karar sizin.",
                       "You may want to remove this reviewer from the settings of future works; the choice is yours."))
    return lines


def _basliklar() -> tuple[str, str]:
    return _("## Kısaca", "## In short"), _("## Ayrıntılı rapor", "## Detailed report")


def kisa_ozet(run_dir: pathlib.Path) -> list[str]:
    """Birkaç satırlık özet: durum, kaç tur, madde listesinin dökümü, metnin uzunluğu ve bakılması gereken uyarılar.
    Ayrıntı (tur tablosu, kim ne yaptı, model ve efor, kullanım) summary.md'nin "Ayrıntılı rapor" bölümündedir."""
    meta = _load(run_dir / "run.json", {}) or {}
    ledger = _load(run_dir / "ledger.json", []) or []
    rounds = _rounds(run_dir)
    lines: list[str] = []
    try:
        from .hizmet import durum as drm
        from .kilit import kilitli_mi
        d = drm.durum(run_dir)
        if d == "yarim" and kilitli_mi(run_dir):       # başka bir pencerede sürüyor: yarıda kalmış değil
            d = "calisiyor"
        lines.append(f"- **{_('Durum', 'Status')}:** {drm.mesaj(d, run_dir)}")
    except Exception:           # özet yalnızca bilgidir: durum okunamazsa öteki satırlar yine yazılır
        pass
    biten = sum(1 for _n, rd in rounds if (rd / "editor.json").exists())
    sayim = {st: sum(e.get("status") == st for e in ledger) for st in ("cozuldu", "reddedildi", "acik", "beklemede")}
    if ledger:
        lines.append(_(f"- **İnceleme:** {biten} tur tamamlandı. Madde listesinde {len(ledger)} kayıt var: "
                       f"{sayim['cozuldu']} çözüldü, {sayim['reddedildi']} reddedildi, {sayim['acik']} açık, "
                       f"{sayim['beklemede']} beklemede.",
                       f"- **Review:** {biten} round(s) completed. The ledger has {len(ledger)} record(s): "
                       f"{sayim['cozuldu']} resolved, {sayim['reddedildi']} rejected, {sayim['acik']} open, "
                       f"{sayim['beklemede']} pending."))
    else:
        lines.append(_(f"- **İnceleme:** {biten} tur tamamlandı; madde listesi boş.",
                       f"- **Review:** {biten} round(s) completed; the ledger is empty."))
    sonek = str(meta.get("draft_suffix", ".md"))
    ilk = word_count(rounds[0][1] / f"draft{sonek}") if rounds else "—"
    son_yol = meta.get("final_draft") or (meta.get("awaiting_final_acceptance") or {}).get("final_draft")
    son = word_count(run_dir / son_yol) if son_yol else (word_count(rounds[-1][1] / f"draft{sonek}") if rounds else "—")
    if isinstance(ilk, int) and isinstance(son, int):
        if ilk and son != ilk:
            oran = round(abs(son - ilk) * 100 / ilk)
            yon = _("daha uzun", "longer") if son > ilk else _("daha kısa", "shorter")
            lines.append(_(f"- **Metin:** ilk hâli {ilk} kelime, güncel taslak {son} kelime (%{oran} {yon}).",
                           f"- **Text:** {ilk} words at the start, {son} words now ({oran}% {yon})."))
        else:
            lines.append(_(f"- **Metin:** {son} kelime; uzunluğu değişmedi.", f"- **Text:** {son} words; length unchanged."))
    uyarilar = []
    isaretler = meta.get("remaining_author_markers") or []
    if meta.get("finished") and isaretler:
        uyarilar.append(_(f"son metinde doldurmanız gereken {len(isaretler)} [YAZAR] notu kaldı",
                          f"{len(isaretler)} [YAZAR] note(s) remain in the final text for you to fill in"))
    for n, rd in rounds:
        tur = _load(rd / "round.json", {}) or {}
        b = tur.get("growth") or {}
        if b.get("final", 0) > b.get("budget", 0) > 0:
            uyarilar.append(_(f"tur {n} düzeltmesi metni {b['before']} kelimeden {b['final']} kelimeye çıkardı "
                              f"(pay {b['budget']})",
                              f"the round {n} revision grew the text from {b['before']} to {b['final']} words "
                              f"(budget {b['budget']})"))
        if tur.get("tutarlilik"):
            uyarilar.append(_(f"tur {n} düzeltmesinde düzelticinin raporu ile metin {len(tur['tutarlilik'])} yerde "
                              f"uyuşmuyor (`{rd.name}/revision.md`)",
                              f"in the round {n} revision the reviser's report and the text disagree in "
                              f"{len(tur['tutarlilik'])} place(s) (`{rd.name}/revision.md`)"))
    if uyarilar:
        lines.append(f"- **{_('Bakmanız gerekenler', 'Things to check')}:** " + "; ".join(uyarilar) + ".")
    if meta.get("finished") and meta.get("final_text"):
        lines.append(_(f"- **Son metin:** `{meta['final_text']}`", f"- **Final text:** `{meta['final_text']}`"))
    return lines


def kisa_ve_ayrinti(text: str) -> tuple[str | None, str]:
    """summary.md metnini (kısa özet, ayrıntılı rapor) olarak ayırır; eski biçimde kısa özet yoktur (None)."""
    for kisa, ayrinti in (("## Kısaca", "## Ayrıntılı rapor"), ("## In short", "## Detailed report")):
        i, j = text.find(f"\n{kisa}\n"), text.find(f"\n{ayrinti}\n")
        if 0 <= i < j:
            # Kısa özetin üstündeki uyarı kutusu (kalan [YAZAR] notları) ayrıntılı raporun başında kalır.
            ust = "\n".join(text[:i].split("\n")[1:]).strip()
            return text[i + len(kisa) + 2:j].strip(), (ust + "\n\n" if ust else "") + text[j + len(ayrinti) + 2:].strip()
    return None, text


def write_summary(run_dir: pathlib.Path) -> str:
    meta = _load(run_dir / "run.json")
    ledger = _load(run_dir / "ledger.json", [])
    lines = [f"# {_('Özet', 'Summary')} — {run_dir.name}", ""]
    markers = meta.get("remaining_author_markers") or []
    if meta.get("finished") and markers:
        lines += [_(f"> **UYARI:** Son taslakta {len(markers)} [YAZAR] işareti kaldı; metin bu hâliyle "
                    f"gönderilmeye hazır değil.",
                    f"> **WARNING:** The final draft still has {len(markers)} [YAZAR] markers. "
                    f"The text is not ready to submit."), ">"]
        lines += [f"> - {m}" for m in markers] + [""]
    kisa, ayrinti = _basliklar()
    lines += [kisa, "", *kisa_ozet(run_dir), "", ayrinti, ""]
    if meta.get("finished"):
        final = run_dir / meta["final_draft"]
        final_text = f" → {_('son metin', 'final text')}: `{meta['final_text']}`" if meta.get("final_text") else ""
        words = word_count(final)
        lines.append(_(f"**Durum:** bitti — {meta.get('finish_reason')}. Son taslak: `{meta.get('final_draft')}` "
                       f"({words} kelime){final_text}",
                       f"**Status:** finished — {meta.get('finish_reason')}. Final draft: `{meta.get('final_draft')}` "
                       f"({words} words){final_text}"))
    elif meta.get("awaiting_final_acceptance"):
        info = meta["awaiting_final_acceptance"]
        words = word_count(run_dir / info["final_draft"])
        lines.append(_(f"**Durum:** son kabul bekleniyor — {info['reason']}. Son taslak: `{info['final_draft']}` "
                       f"({words} kelime). `son-kabul.md`'yi okuyup kabul için `theaipanel finish {run_dir.name}`.",
                       f"**Status:** awaiting final acceptance — {info['reason']}. Final draft: `{info['final_draft']}` "
                       f"({words} words). Read `son-kabul.md`, then run `theaipanel finish {run_dir.name}` to accept."))
    elif meta.get("awaiting_brief_review"):
        info = meta["awaiting_brief_review"]
        lines.append(_(f"**Durum:** karar bekleniyor — görev tanımı v{info['version']} hiçbir turda incelenmedi "
                       f"(tur {info['round']}: {info['reason']}). Yeni sürümle ek tur için "
                       f"`theaipanel continue {run_dir.name} --brief-round`; incelemeden bitirmek için "
                       f"`theaipanel finish {run_dir.name}`.",
                       f"**Status:** awaiting a decision — brief v{info['version']} has not been reviewed "
                       f"(round {info['round']}: {info['reason']}). For another round with the new version, run "
                       f"`theaipanel continue {run_dir.name} --brief-round`. To finish without a review, run "
                       f"`theaipanel finish {run_dir.name}`."))
    elif meta.get("awaiting_author"):
        info = meta["awaiting_author"]
        items = ", ".join(w["plan_id"] + "/" + w["ledger_id"] for w in info["items"])
        lines.append(_(f"**Durum:** yazar bilgisi bekleniyor (tur {info['round']}) — {items}. "
                       f"Bilgiyi decisions.yaml → author_input'a yazıp `theaipanel continue {run_dir.name}`; "
                       f"bilgisiz bitirmek için `theaipanel finish {run_dir.name}`.",
                       f"**Status:** awaiting author input (round {info['round']}) — {items}. "
                       f"Enter your answers in decisions.yaml → author_input and run `theaipanel continue {run_dir.name}`. "
                       f"To finish without answering, run `theaipanel finish {run_dir.name}`."))
    elif meta.get("awaiting_decision"):
        info = meta["awaiting_decision"]
        ids = ", ".join(info["open_blocking"])
        path = f"tur-{info['round']:02d}/decisions.yaml"
        lines.append(_(f"**Durum:** karar bekleniyor (tur {info['round']}) — {info['reason']}: {ids}. {path}'da kaydı "
                       f"reddedin ya da action'i yeniden yazıp `theaipanel continue {run_dir.name}`; "
                       f"açık maddelerle bitirmek için `theaipanel finish {run_dir.name}`.",
                       f"**Status:** awaiting a decision (round {info['round']}) — {info['reason']}: {ids}. Reject the "
                       f"item or edit its action in {path}, then run `theaipanel continue {run_dir.name}`. "
                       f"To finish with open items, run `theaipanel finish {run_dir.name}`."))
    else:
        from .hizmet import durum as drm
        rounds = _rounds(run_dir)
        n = rounds[-1][0] if rounds else 1
        if drm.durum(run_dir) == "yarim":
            lines.append(_(f"**Durum:** tur {drm.etkin_tur(run_dir)} tamamlanmadı; yarıda kaldıysa sürdürmek için "
                           f"`theaipanel continue {run_dir.name}`",
                           f"**Status:** round {drm.etkin_tur(run_dir)} is not finished; if it was interrupted, resume "
                           f"with `theaipanel continue {run_dir.name}`"))
        else:
            lines.append(_(f"**Durum:** devam ediyor — tur {n} karar adımında (`theaipanel continue {run_dir.name}`)",
                           f"**Status:** in progress — round {n} awaiting decisions (`theaipanel continue {run_dir.name}`)"))
    limit = meta.get("word_limit")
    versions = meta.get("brief_versions") or []
    brief = ""
    if versions:
        last = versions[-1]
        brief = _(f" · **görev tanımı:** v{last['version']} (tur {last['from_round']}'den itibaren)",
                  f" · **brief:** v{last['version']} (from round {last['from_round']})")
    limit_text = _(f"{limit} kelime", f"{limit} words") if limit else _("yok", "none")
    lines += [f"**{_('Ölçüt', 'Rubric')}:** {meta['rubric']} · **max_rounds:** {meta['max_rounds']} "
              f"· **gate:** {meta['gate']} · **{_('uzunluk sınırı', 'word limit')}:** {limit_text}{brief}", ""]

    lines += [_('| Tur | Hakem kararları | Yeni K/M/m | Açık K/M | Çözülen | Eksik hakem | Süre | Kelime |',
                '| Round | Reviewer verdicts | New C/M/m | Open C/M | Resolved | Missing reviewers | Time | Words |'),
              "|---|---|---|---|---|---|---|---|"]
    for n, rd in _rounds(run_dir):
        mapping = _load(rd / "mapping.json")
        editor = _load(rd / "editor.json")
        rmeta = _load(rd / "round.json", {})
        verdicts = []
        for m in mapping.values():
            verdict = schema_value(m["verdict"]) if m.get("verdict") else _("EKSİK", "MISSING")
            flags = call_flags(m)
            verdicts.append(f"{m['reviewer']}: {verdict}" + (f" ({', '.join(flags)})" if flags else ""))
        missing = sum(not m["ok"] for m in mapping.values())
        if editor:
            new = [it for it in editor["items"] if it["is_new"] and it["decision"] != "ret"]
            new_kmm = "/".join(str(sum(it["severity"] == s for it in new)) for s in SEVS)
            resolved = str(len(editor["resolved"]))
        else:
            new_kmm, resolved = "—", "—"
        state = rmeta.get("stop_after_user") or rmeta.get("stop_at_editor")
        open_km = _open_km(ledger, state, editor)
        total = sum(rmeta.get(k) or 0 for k in ("reviews_wall_s", "editor_s", "reviser_s"))
        words = word_count(rd / f"draft{meta['draft_suffix']}")
        unit = _("sn", "s")
        lines.append(f"| {n} | {', '.join(verdicts)} | {new_kmm} | {open_km} | {resolved} | {missing} | "
                     f"{total:.0f} {unit} | {words} |")
    lines += ["", _("*Yeni K/M/m: bu turda açılan ve editörün reddetmediği kayıtlar. "
                     "Açık K/M: turun karar adımından sonra açık ya da beklemede kritik/önemli kayıt sayısı. "
                     "Kelime: o turda incelenen taslağın kelime sayısı ([YAZAR] işaretleri hariç).*",
                     "*New C/M/m: items opened this round that the editor did not reject. Open C/M: critical/major "
                     "items still open or pending after decisions. Words: the draft's word count in that round, "
                     "excluding [YAZAR] markers.*"), ""]

    from . import performans
    lines += performans.markdown(performans.hesapla(run_dir))

    lines += _call_quality(run_dir)
    open_items = [e for e in ledger if e["status"] in ("acik", "beklemede")]
    if meta.get("finished") and open_items:
        noted = _plans_with_author_note(run_dir)
        # Dört ayrı durum, dört ayrı başlık: yazar bilgisi beklenen, metne işlendiği doğrulanamayan, uygulanamayan ve
        # metne işlenip hakemlerce görülmeyen. Kabul edilmemiş açık kayıtlar (ör. yanıtsız soru) ilk grupta kalır.
        missing, doubtful, failed, unverified = [], [], [], []
        for e in open_items:
            last = e["history"][-1] if e["history"] else {}
            question = (last.get("plan") or {}).get("author_input_needed")
            lacks = (question and not last.get("author_input")) or (last.get("round"), last.get("plan_id")) in noted
            line = (f"- {e['id']} [{schema_value(e['severity'])}, {schema_value(e['status'])}] {e['title']}"
                    + (f" — {_('beklenen bilgi', 'input needed')}: {question}" if lacks and question else ""))
            if last.get("user_decision") == "kabul" and eylem_degisti(last):
                line += _(f" — onayladığınız eylem: {onaylanan_eylem(last)['action']}",
                          f" — the action you approved: {onaylanan_eylem(last)['action']}")
            if lacks:
                missing.append(line)
            elif last.get("uygulama") == "dogrulanamadi":
                doubtful.append(line)
            elif last.get("uygulama") == "uygulanamadi":
                failed.append(line)
            elif last.get("applied"):
                unverified.append(line)
            else:
                missing.append(line)
        if missing:
            lines += [_('## Yazar bilgisi olmadan açık bırakıldı', '## Left open without author input'), ""] + missing + [""]
        if doubtful:
            lines += [_('## Kabul edildi, metne işlendiği doğrulanamadı',
                        '## Accepted, application could not be verified'), "",
                      _('*Düzeltici uyguladığını bildirdi ya da sonuç bildirmedi; panel değişikliği metinde '
                        'doğrulayamadı. Son metinde kendiniz denetleyin.*',
                        '*The reviser reported these as applied or reported no result; the panel could not confirm '
                        'the change in the text. Check the final text yourself.*'), ""]
            lines += doubtful + [""]
        if failed:
            lines += [_('## Kabul edildi, uygulanamadı', '## Accepted, not applied'), "",
                      _('*Düzeltici bu maddeleri uygulayamadı; son metinde yoklar.*',
                        '*The reviser could not apply these items; they are missing from the final text.*'), ""]
            lines += failed + [""]
        if unverified:
            lines += [_('## Son düzeltmede uygulandı, hakemlerce doğrulanmadı',
                        '## Applied in the final revision without reviewer verification'), "",
                      _('*Run bu düzeltmeden sonra bittiği için bu kayıtları kapatacak bir hakem turu olmadı.*',
                        '*The run ended after this revision, before reviewers could verify and close these items.*'), ""]
            lines += unverified + [""]
    lines += model_effort_table(run_dir)
    counts = {st: sum(e["status"] == st for e in ledger) for st in ("acik", "beklemede", "cozuldu", "reddedildi")}
    lines += [_('## Madde listesi', '## Ledger'), "", " · ".join(f"{schema_value(k)}: {v}" for k, v in counts.items()), ""]
    if meta.get("holdout_note"):
        lines += [f"**{_('Bağımsız hakem', 'Holdout review')}:** {meta['holdout_note']}", ""]
    if meta.get("finished") and meta.get("silent_reviewers"):
        lines += [_('## Hiç rapor vermeyen hakemler', '## Reviewers that never reported'), ""]
        lines += silent_reviewer_lines(meta["silent_reviewers"]) + [""]
    from .kullanim import satirlar as kullanim_satirlari
    kullanim = kullanim_satirlari(run_dir)
    if kullanim:
        lines += kullanim + [""]
    text = "\n".join(lines)
    (run_dir / "summary.md").write_text(text, encoding="utf-8")
    return text


def _call_quality(run_dir: pathlib.Path) -> list[str]:
    """Hakem başına: kaç turda olağan çağrı, yedek model, kısa yanıt ya da eksik rapor oldu."""
    stats: dict[str, dict] = {}
    for _n, rd in _rounds(run_dir):
        for m in _load(rd / "mapping.json").values():
            s = stats.setdefault(m["reviewer"], {"tur": 0, "yedek": 0, "kisa": 0, "eksik": 0})
            s["tur"] += 1
            s["yedek"] += bool(m.get("fallback_used"))
            s["kisa"] += quick_reply(m)
            s["eksik"] += not m["ok"]
    if not any(s["yedek"] or s["kisa"] or s["eksik"] for s in stats.values()):
        return []
    lines = [_('## Hakem çağrılarının niteliği (tüm turlar)', '## Reviewer call quality (all rounds)'), "",
             _('| Hakem | Tur | Yedek model | Kısa yanıt | Rapor yok |',
               '| Reviewer | Rounds | Fallback model | Short response | No report |'), "|---|---|---|---|---|"]
    lines += [f"| {who} | {s['tur']} | {s['yedek']} | {s['kisa']} | {s['eksik']} |" for who, s in stats.items()]
    return lines + ["", _(f"*Kısa yanıt: rapor veren deneme {QUICK_REPLY_S} sn altında. Bilgi amaçlıdır; kalite hükmü "
                          f"değildir, raporun kapsamını ayrıca kontrol edin.*",
                          f"*Short response: the attempt that produced the report took less than {QUICK_REPLY_S} s. "
                          f"Check the report's coverage separately.*"), ""]


def _plans_with_author_note(run_dir: pathlib.Path) -> set[tuple[int, str]]:
    """Revizörün '[YAZAR] notu bıraktığı' plan maddeleri: {(tur, P-xx)} (revision*.md raporlarından)."""
    out = set()
    for rep in run_dir.glob("tur-*/revision*.md"):
        n = int(rep.parent.name.split("-")[1])
        for m in re.finditer(r"(P-\d+):\s*not b[ıi]rak[ıi]ld[ıi]", rep.read_text(encoding="utf-8")):
            out.add((n, m.group(1)))
    return out


def _me(model, effort) -> str:
    return f"{model or '?'} / {effort or '?'}"


def model_effort_table(run_dir: pathlib.Path) -> list[str]:
    """Tur başına her rolün modeli ve eforu (karşılaştırma için)."""
    rows = []
    for n, rd in _rounds(run_dir):
        mapping = _load(rd / "mapping.json") or {}
        rev = " · ".join(f"{m['reviewer']}: {_me(m.get('model'), m.get('effort'))}"
                         for m in sorted(mapping.values(), key=lambda m: m["reviewer"]))
        ed = _load(rd / "editor_call.json")
        rmeta = _load(rd / "round.json", {})
        revisers = sorted({_me(v.get("model"), v.get("effort")) for k, v in rmeta.items()
                           if k.startswith("reviser") and isinstance(v, dict)})
        rows.append(f"| {n} | {rev} | {_me(ed.get('model'), ed.get('effort')) if ed else '—'} | "
                    f"{', '.join(revisers) or '—'} |")
    if not rows:
        return []
    return [_('## Modeller ve çaba düzeyleri', '## Models and effort'), "",
            _('| Tur | Hakemler (model / çaba düzeyi) | Editör | Düzeltici |', '| Round | Reviewers (model / effort) | Editör | Reviser |'),
            "|---|---|---|---|", *rows, "",
            _("*Çaba düzeyi '?' ise o turun kaydında çaba düzeyi alanı yoktu (bu özellikten önceki turlar).*",
              "*Effort marked '?' means the round has no recorded effort (rounds before this feature).*"), ""]


def word_count(path: pathlib.Path) -> int | str:
    """[YAZAR: ...] işaretleri hariç (uzunluk denetimiyle aynı sayım)."""
    return count_words(path.read_text(encoding="utf-8")) if path.exists() else "—"


def _open_km(ledger: list[dict], state: dict | None, editor: dict | None) -> str:
    """Önem derecesi o turun editör kararından alınır (sonraki turlar değiştirebilir)."""
    if not state:
        return "—"
    ids = set(state["open_blocking"])
    sev = {e["id"]: e["severity"] for e in ledger}
    sev.update({it["ledger_id"]: it["severity"] for it in (editor or {}).get("items", [])})
    return f"{sum(sev.get(i) == 'kritik' for i in ids)}/{sum(sev.get(i) == 'major' for i in ids)}"
