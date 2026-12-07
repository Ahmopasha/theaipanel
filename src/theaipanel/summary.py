"""summary.md: tur başına bir satır + hakem başına katkı tablosu."""
from __future__ import annotations

import json
import pathlib
import re

from .dil import _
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


def reviewer_contributions(run_dir: pathlib.Path) -> dict[str, dict]:
    """Hakem başına (tüm turlar): editörün kabul ettiği kayıtlara bağlanan bulgu sayısı ve
    bunlardan yalnızca o hakemin dile getirdiği kayıtlara ait olanlar."""
    stats: dict[str, dict] = {}
    for _, rd in _rounds(run_dir):
        mapping = _load(rd / "mapping.json")
        for m in mapping.values():
            s = stats.setdefault(m["reviewer"], {"model": m["model"], "accepted": 0, "unique": 0, "findings": 0})
            s["model"] = m["model"] or s["model"]
        for lb, m in mapping.items():
            rv = _load(rd / "reviews" / f"{lb}.json")
            if rv:
                stats[m["reviewer"]]["findings"] += len(rv["findings"])
        editor = _load(rd / "editor.json")
        if not editor:
            continue
        for it in editor["items"]:
            # Derece düşürme kuralı kararı kullaniciya_sor'a çevirmiş olabilir; editörün asıl kararı sayılır.
            if it.get("editor_decision", it["decision"]) != "kabul":
                continue
            labels = {fid.split("-")[0] for fid in it["merged_from"]}
            for fid in it["merged_from"]:
                who = mapping.get(fid.split("-")[0], {}).get("reviewer")
                if who:
                    stats[who]["accepted"] += 1
                    stats[who]["unique"] += len(labels) == 1
    return stats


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
        rounds = _rounds(run_dir)
        n = rounds[-1][0] if rounds else 1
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

    lines += [_('## Hakem katkısı (tüm turlar)', '## Reviewer contributions (all rounds)'), "",
              _('| Hakem | Model | Toplam bulgu | Editörün kabul ettiği | Yalnızca o hakemin bulduğu |',
                '| Reviewer | Model | Total findings | Accepted by the editor | Raised by this reviewer alone |'),
              "|---|---|---|---|---|"]
    for who, s in reviewer_contributions(run_dir).items():
        lines.append(f"| {who} | {s['model'] or '?'} | {s['findings']} | {s['accepted']} | {s['unique']} |")
    lines += ["", _("*Editörün kabul ettiği: kabul edilen kayıtlara bağlanan bulguları. Yalnızca o hakemin "
                     "bulduğu: bunlardan, kayda başka hiçbir hakemin bulgusu bağlanmamış olanlar.*",
                     "*Accepted by the editor: findings linked to accepted items. Raised by this reviewer alone: "
                     "accepted findings whose items have no findings from other reviewers.*"), ""]

    lines += _call_quality(run_dir)
    open_items = [e for e in ledger if e["status"] in ("acik", "beklemede")]
    if meta.get("finished") and open_items:
        noted = _plans_with_author_note(run_dir)
        missing, unverified = [], []
        for e in open_items:
            last = e["history"][-1] if e["history"] else {}
            question = (last.get("plan") or {}).get("author_input_needed")
            lacks = (question and not last.get("author_input")) or (last.get("round"), last.get("plan_id")) in noted
            line = (f"- {e['id']} [{schema_value(e['severity'])}, {schema_value(e['status'])}] {e['title']}"
                    + (f" — {_('beklenen bilgi', 'input needed')}: {question}" if lacks and question else ""))
            (missing if lacks or not last.get("applied") else unverified).append(line)
        if missing:
            lines += [_('## Yazar bilgisi olmadan açık bırakıldı', '## Left open without author input'), ""] + missing + [""]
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
