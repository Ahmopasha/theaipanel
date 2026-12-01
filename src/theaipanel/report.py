"""Editörün JSON'undan editor.md ve decisions.yaml üretimi."""
from __future__ import annotations

import pathlib

import yaml

from .dil import _, deger

SEVERITY_ORDER = {"kritik": 0, "major": 1, "minor": 2}
SEV_SHORT = {"kritik": "K", "major": "M", "minor": "m"}

# Bu kadar kısa süren hakem yanıtı "kısa yanıt" diye işaretlenir. Ölçüm (2026-10, 16 Gemini çağrısı): tam inceleme
# 572–596 sn ve ~50k düşünme jetonu; yedek model 16–82 sn ve çoğunda 0 düşünme jetonu. Öteki hakemler en az 237 sn.
QUICK_REPLY_S = 120
_OUTCOME_TEXT = {"tamam": ("tamam", "done"), "bicim": ("bicim hatasi", "format error"),
                 "kesinti": ("kesinti", "interrupted"), "kota": ("kota", "quota"),
                 "kimlik": ("kimlik dogrulama", "authentication"), "diger": ("hata", "error")}


def schema_value(value: str) -> str:
    """Türkçe raporların eski yazımını korur, İngilizce gösterimde şema değerini çevirir."""
    return _(value, deger(value))


def quick_reply(m: dict) -> bool:
    """Rapor veren son deneme QUICK_REPLY_S'den kısa mı sürdü?"""
    durations = m.get("attempt_durations") or []
    return bool(m.get("ok") and durations and durations[-1] < QUICK_REPLY_S)


def durations_text(m: dict) -> str:
    """Tek deneme: '573 sn'; birden çok: '881+22 sn' (toplam, yanıtın süresi gibi okunmasın)."""
    durations = m.get("attempt_durations") or [m.get("duration_s") or 0]
    return "+".join(f"{d:.0f}" for d in durations) + _(" sn", " s")


def call_flags(m: dict) -> list[str]:
    """Çağrının olağan dışı olduğunu gösteren bilgi işaretleri (kalite hükmü değil)."""
    return (([_("yedek model", "fallback model")] if m.get("fallback_used") else [])
            + ([_("kisa yanit", "short response")] if quick_reply(m) else []))


def attempt_lines(mapping: dict) -> list[str]:
    """Olağan dışı hakem çağrılarının deneme dökümü (tek denemede gelen olağan raporlar listelenmez)."""
    lines = []
    for lb, m in mapping.items():
        flags = call_flags(m)
        if m.get("ok") and not flags and (m.get("attempts") or 1) == 1:
            continue
        steps = []
        for i, a in enumerate(m.get("attempt_log") or [], 1):
            tokens = a.get("thinking_tokens")
            thinking = _(f" · dusunme {tokens} jeton", f" · {tokens} reasoning tokens") if tokens is not None else ""
            outcome = a["outcome"]
            unit = _("sn", "s")
            steps.append(f"{i}) {a.get('model') or '?'} · {a['duration_s']:.0f} {unit}{thinking} · "
                         f"{_(*_OUTCOME_TEXT.get(outcome, (outcome, outcome)))}")
        result = (_("rapor geldi", "report received") if m.get("ok") else
                  _("RAPOR YOK, hakem eksik sayildi", "NO REPORT, reviewer counted as missing"))
        suffix = f" ({', '.join(flags)})" if flags else ""
        lines.append(f"- **{lb}** ({m['reviewer']}): {'; '.join(steps) or durations_text(m)} → {result}{suffix}")
    return lines


def assign_plan_ids(editor: dict) -> dict[str, str]:
    """Kabul edilen kayıtlara önem sırasıyla P-01, P-02 … verir. {ledger_id: plan_id}"""
    accepted = sorted((it for it in editor["items"] if it["decision"] == "kabul"),
                      key=lambda it: (SEVERITY_ORDER[it["severity"]], it["ledger_id"]))
    return {it["ledger_id"]: f"P-{i:02d}" for i, it in enumerate(accepted, 1)}


def _by_severity(items):
    return sorted(items, key=lambda it: (SEVERITY_ORDER[it["severity"]], it["ledger_id"]))


_LEGACY = object()  # author_input_needed alanı eklenmeden önceki editör çıktıları


def _author_fields(plan: dict | None) -> dict:
    """Yazar bilgisi gereken maddeler için author_question + boş author_input.
    Eski editör çıktılarında alan yok → her maddeye boş author_input konur."""
    if not plan:
        return {}
    question = plan.get("author_input_needed", _LEGACY)
    if question is _LEGACY:
        return {"author_question": None, "author_input": ""}
    return {"author_question": question, "author_input": ""} if question else {}


def write_decisions(path: pathlib.Path, n: int, editor: dict, plan_ids: dict, run_name: str,
                    orch_items: list[dict] | None = None) -> None:
    plan, ask = [], []
    for it in _by_severity(editor["items"]):
        base = {"ledger_id": it["ledger_id"], "severity": it["severity"], "title": it["title"]}
        p = it["plan"]
        if it["decision"] == "kabul":
            plan.append({"id": plan_ids[it["ledger_id"]], **base,
                         "action": p["action"], "location": p["location"], **_author_fields(p),
                         "decision": "kabul", "duplicate_of": None, "note": ""})
        elif it["decision"] == "kullaniciya_sor":
            extra = ({"reviewer_severity": it["reviewer_severity"], "editor_decision": it["editor_decision"]}
                     if it.get("reviewer_severity") else {})
            ask.append({**base, **extra, "oscillation": it["oscillation"], "rationale": it["rationale"],
                        "action": p["action"] if p else "", "location": p["location"] if p else "",
                        **_author_fields(p), "decision": None, "duplicate_of": None, "note": ""})
    for o in orch_items or []:
        plan.append({"id": o["plan_id"], "ledger_id": o["ledger_id"], "severity": o["severity"],
                     "title": o["title"], "source": "orkestrator", "action": o["action"],
                     "location": o["location"], "decision": "kabul", "note": ""})
    header = _(
        f"# Tur {n} kararlari. Once editor.md'yi okuyun, sonra bu dosyayi duzenleyin ve\n"
        f"#   theaipanel continue {run_name}\n"
        f"# calistirin.\n"
        f"# plan: editorun kabul ettigi maddeler. Uygulanmasini istemediginizi `decision: ret` yapin;\n"
        f"#       action/location'i duzeltebilirsiniz.\n"
        f"# ask:  editorun size sordugu kayitlar. Her birine `decision: kabul` ya da `decision: ret`\n"
        f"#       yazin. Kabul ettiginizde `action` uygulanir: bossa doldurun (editor plan onerdiyse\n"
        f"#       dolu gelir; gerekirse duzeltin). Bos action ile kabul edilen kayit continue'yu durdurur.\n"
        f"# author_input: author_question'daki bilgiyi (yalnizca sizin bildiginiz) buraya yazin;\n"
        f"#       bos birakirsaniz revizor metne [YAZAR: ...] notu birakir.\n"
        f"# severity: her kaydin derecesini degistirebilirsiniz (kritik | major | minor); defter ve\n"
        f"#       durma kurali sizin sectiginiz dereceyle hesaplanir. reviewer_severity olan kayitlarda\n"
        f"#       editor bir hakemin kritik/major bulgusunu minor'a indirdi; son dereceyi siz secin.\n"
        f"# duplicate_of: I-xxx yazarsaniz bu kayit o kaydin tekrari sayilir ve o kayda verdiginiz son karar\n"
        f"#       (kabul/ret) otomatik uygulanir; decision ve action yok sayilir.\n"
        f"# note: istege bagli aciklamaniz; deftere islenir. Kabul edilen maddelerde (plan, ask, user_items)\n"
        f"#       revizore de 'Yazarin notu' olarak iletilir; ret'lerde yalnizca deftere islenir ve sonraki\n"
        f"#       turlarda hakemlere ret gerekcesi olarak gosterilir.\n"
        "# user_items: kendi plan maddeleriniz. Her biri icin action (zorunlu), location ve istege bagli\n"
        "#       title, severity (varsayilan minor), note. Ornek:\n"
        "#         - action: \"Ozet'teki ... ifadesini ... olarak netlestir.\"\n"
        "#           location: \"Ozet, 2. cumle\"\n",
        f"# Round {n} decisions. Read editor.md, edit this file, then run:\n"
        f"#   theaipanel continue {run_name}\n"
        "# plan: items the editor accepted. To reject an item, set `decision: ret`.\n"
        "#       You can edit action and location.\n"
        "# ask: items the editor asks you to decide. Set each `decision: kabul` or `decision: ret`.\n"
        "#       Accepted items use the `action` field. Fill it in if blank, or edit the proposed action.\n"
        "#       An accepted item with an empty action stops continue.\n"
        "# author_input: answer the author_question here with information only you know.\n"
        "#       If left blank, the reviser adds a [YAZAR: ...] note to the text.\n"
        "# severity: you can change each item's severity (kritik | major | minor). The ledger and stopping rule\n"
        "#       use the severity you choose. For items with reviewer_severity, the editor downgraded a reviewer's\n"
        "#       critical/major finding to minor. You choose the final severity.\n"
        "# duplicate_of: enter I-xxx to reuse that item's most recent decision (kabul/ret).\n"
        "#       The decision and action fields of the duplicate are ignored.\n"
        "# note: your optional explanation, recorded in the ledger. For accepted items (plan, ask, user_items),\n"
        "#       the reviser also sees it as an author note. For rejected items, later reviewers see it as the\n"
        "#       reason for rejection.\n"
        "# user_items: your own plan items. Each needs action, and can include location, title,\n"
        "#       severity (default: minor), and note. Example:\n"
        '#         - action: "Clarify the wording in the abstract."\n'
        '#           location: "Abstract, second sentence"\n')
    body = yaml.safe_dump({"round": n, "plan": plan, "ask": ask, "user_items": []}, allow_unicode=True,
                          sort_keys=False, width=100)
    path.write_text(header + body, encoding="utf-8")


def _finding_index(reviews: dict[str, dict]) -> dict[str, dict]:
    return {f["id"]: f for r in reviews.values() for f in r["findings"]}


def _qv(v) -> str:
    return _(*{True: ("alinti dogrulandi", "quote verified"), False: ("ALINTI TASLAKTA YOK", "QUOTE NOT IN DRAFT"),
               None: ("alinti yok", "no quote")}[v])


def _sources(it: dict, findings: dict) -> list[str]:
    lines = []
    for fid in it["merged_from"]:
        f = findings.get(fid)
        if f:
            confidence = _("guven", "confidence")
            lines.append(f"  - {fid} [{schema_value(f['severity'])}, {confidence} {schema_value(f['confidence'])}, "
                         f"{_qv(f['quote_verified'])}]: "
                         f"{f['problem']}")
    return lines


def _item_block(it: dict, findings: dict, plan_id: str | None = None) -> list[str]:
    head = f"### {plan_id + ' · ' if plan_id else ''}{it['ledger_id']} — {it['title']}"
    lines = [head]
    if it.get("prior_user_decision") and it["decision"] == "kullaniciya_sor":
        prior = schema_value(it["prior_user_decision"])
        lines.append(_(f"**Daha once karar verdiniz** ({prior}). Editor yeni bir kanit gordugu "
                       f"icin yeniden soruyor; gerekceye bakin.",
                       f"**You decided on this before** ({prior}). The editor found new evidence and is asking again. "
                       f"See the rationale."))
    if it.get("reviewer_severity"):
        before, after = schema_value(it["reviewer_severity"]), schema_value(it["severity"])
        decision = schema_value(it["editor_decision"])
        lines.append(_(f"**Derece dusuruldu:** hakem {before} dedi, editor {after} yapti "
                       f"(editorun karari: {decision}). Kural geregi size soruluyor: son dereceyi "
                       f"decisions.yaml → severity'de secin.",
                       f"**Severity downgraded:** the reviewer rated it {before}, the editor rated it {after} "
                       f"(editor decision: {decision}). Choose the final severity in decisions.yaml → severity."))
    labels = [schema_value(it["severity"]), it["category"],
              _("yeni", "new") if it["is_new"] else _("defterde var", "in the ledger")]
    if it["oscillation"]:
        labels.append(_("SALINIM", "OSCILLATION"))
    if it.get("reopened"):
        labels.append(_("YENIDEN ACILDI", "REOPENED"))
    lines += [f"*{' · '.join(labels)}*", ""]
    if it["plan"]:
        lines.append(f"- **Plan:** {it['plan']['action']}")
        lines.append(f"- **{_('Yer', 'Location')}:** {it['plan']['location']}")
        if it["plan"].get("author_input_needed"):
            lines.append(f"- **{_('Yazardan beklenen bilgi', 'Author input needed')}:** {it['plan']['author_input_needed']} "
                         f"(decisions.yaml → author_input)")
    lines.append(f"- **{_('Gerekce', 'Rationale')}:** {it['rationale'] or '—'}")
    src = _sources(it, findings)
    if src:
        lines.append(_("- **Kaynak bulgular:**", "- **Source findings:**"))
        lines += src
    lines.append("")
    return lines


def reraised_preserved(editor: dict, prior_status: dict[str, str]) -> list[dict]:
    """Kullanıcının daha önce karar verdiği, kapalı bir kayıt yeniden geldi ve editör kararı korudu."""
    return [it for it in editor["items"] if it.get("prior_user_decision") and it["decision"] == "ret"
            and prior_status.get(it["ledger_id"]) in ("cozuldu", "reddedildi")]


def stop_lines(state: dict, n: int, max_rounds: int) -> list[str]:
    if state["stop"]:
        return [_("**Durma kurali: SAGLANDI.** Acik kritik/major kayit, bu turda kabul edilmis yeni "
                  "kritik/major kayit ve cozulmemis salinim yok. Onayladiginiz plan uygulanip run bitecek.",
                  "**Stopping rule: MET.** There are no open critical/major items, newly accepted critical/major "
                  "items, or unresolved oscillations. Your approved plan will be applied and the run will end.")]
    reasons = []
    for key, label in (("open_blocking", _("acik/beklemede kritik-major", "open/pending critical or major items")),
                       ("new_blocking", _("bu turda yeni kabul edilen kritik-major",
                                          "newly accepted critical or major items")),
                       ("oscillating", _("cozulmemis salinim", "unresolved oscillation"))):
        if state[key]:
            reasons.append(f"{label}: {', '.join(state[key])}")
    last = (_(f" Bu tur max_rounds ({max_rounds}) sinirinda: plan uygulanip run bitecek.",
              f" This is the last round (max_rounds: {max_rounds}). The plan will be applied and the run will end.")
            if n >= max_rounds else _(f" continue: plan uygulanir, tur {n + 1} baslar.",
                                     f" Run continue to apply the plan and start round {n + 1}."))
    if state["oscillating"] and not (state["open_blocking"] or state["new_blocking"]):
        last += _(" Salinima kapida karar verirseniz (kabul ya da ret) durma kurali yeniden degerlendirilir; "
                  "baska engel olmadigi icin plan uygulanip run biter.",
                  " If you accept or reject the oscillating item at this step, the stopping rule is checked again. "
                  "With no other blockers, the plan is applied and the run ends.")
    return [f"**{_('Durma kurali: saglanmadi', 'Stopping rule: unmet')}** ({'; '.join(reasons)}).{last}"]


def write_editor_md(path: pathlib.Path, n: int, editor: dict, plan_ids: dict, reviews: dict,
                    mapping: dict, editor_meta: dict, stop: list[str] | None = None,
                    prior_status: dict[str, str] | None = None, orch_items: list[dict] | None = None,
                    length: dict | None = None) -> None:
    findings = _finding_index(reviews)
    items = _by_severity(editor["items"])
    asked = [it for it in items if it["decision"] == "kullaniciya_sor"]
    accepted = [it for it in items if it["decision"] == "kabul"]
    preserved = reraised_preserved(editor, prior_status or {})
    preserved_ids = {it["ledger_id"] for it in preserved}
    rejected = [it for it in items if it["decision"] == "ret" and it["ledger_id"] not in preserved_ids]
    missing = [lb for lb, m in mapping.items() if not m["ok"]]
    weak = [f"{lb}: {', '.join(flags)}" for lb, m in mapping.items() if (flags := call_flags(m))]
    missing_note = f" ({_('eksik', 'missing')}: {', '.join(missing)})" if missing else ""
    weak_note = f" — {_('olagan disi cagrilar', 'unusual calls')}: {'; '.join(weak)}" if weak else ""
    resolved = f" · {_('cozuldu', 'resolved')}: {', '.join(editor['resolved'])}" if editor["resolved"] else ""
    round_verdict = schema_value(editor["round_verdict"])

    L = [_(f"# Tur {n} — editor raporu", f"# Round {n} — editor report"), "",
         f"**{_('Tur karari', 'Round verdict')}:** {round_verdict}  ",
         f"**{_('Hakem raporlari', 'Reviewer reports')}:** {len(mapping) - len(missing)}/{len(mapping)} "
         f"{_('geldi', 'received')}{missing_note}{weak_note}  ",
         _(f"**Kayitlar:** {len(asked)} size soruluyor · {len(accepted)} kabul · {len(rejected)} ret",
           f"**Items:** {len(asked)} for your decision · {len(accepted)} accepted · {len(rejected)} rejected")
         + resolved, "",
         *(stop + [""] if stop else []),
         *([f"**{_('Uzunluk', 'Length')}:** {length['words']} / {length['limit']} "
            + _("kelime ([YAZAR] haric)", "words (excluding [YAZAR])")
            + (_(" — **sinir asildi**", " — **over the limit**") if length["words"] > length["limit"] else ""), ""]
           if length and length.get("limit") else []),
         _("## Editorun notu", "## Editor's note"), "", editor["notes_for_user"] or "—", ""]

    empty = _("Yok.", "None.")
    L += [_('## 1. Size sorulanlar', '## 1. Items for your decision'), ""]
    L += [ln for it in asked for ln in _item_block(it, findings)] or [empty, ""]
    if asked:
        L += [_('> decisions.yaml → `ask` altinda her kayda `decision: kabul` ya da `ret` yazin.',
                '> In decisions.yaml → `ask`, set each item to `decision: kabul` or `decision: ret`.'), ""]
    L += [_('## 2. Kabuller (revizyon plani)', '## 2. Accepted items (revision plan)'), ""]
    L += [ln for it in accepted for ln in _item_block(it, findings, plan_ids[it["ledger_id"]])]
    for o in orch_items or []:
        L += [f"### {o['plan_id']} · {o['ledger_id']} — {o['title']}",
              f"*{schema_value(o['severity'])} · {_('uzunluk · orkestrator', 'length · orchestrator')}*", "",
              f"- **Plan:** {o['action']}", f"- **{_('Yer', 'Location')}:** {o['location']}",
              _("- **Gerekce:** Orkestratorun kelime sayimi. Taslak sinira inene kadar bu kayit durma kuralini tutar.",
                "- **Rationale:** The orchestrator counted the words. This item blocks the stopping rule until the "
                "draft meets the limit."), ""]
    if not accepted and not orch_items:
        L += [empty, ""]
    L += [_('## 3. Retler', '## 3. Rejected items'), ""]
    L += [ln for it in rejected for ln in _item_block(it, findings)] or [empty, ""]

    if preserved:
        L += [_('## Bilgi: yeniden gelen kayitlar — kararınız korundu',
                '## Raised again — your decisions were retained'), ""]
        for it in preserved:
            prior = schema_value(it["prior_user_decision"])
            sources = ", ".join(it["merged_from"]) or "—"
            L.append(f"- **{it['ledger_id']} — {it['title']}** ({_('onceki kararınız', 'previous decision')}: {prior}; "
                     f"{_('getiren', 'raised by')}: {sources}). {it['rationale']}")
        L.append("")
    L += [_('## 4. Hakem kararlari ve A/B/C eslemesi', '## 4. Reviewer verdicts and A/B/C assignments'), "",
          _("| Etiket | Hakem | Model | Efor | Karar | Bulgular K/M/m | Dogrulanmayan alinti | Sure | Deneme |",
            "| Label | Reviewer | Model | Effort | Verdict | Findings C/M/m | Unverified quotes | Time | Attempts |"),
          "|---|---|---|---|---|---|---|---|---|"]
    for lb, m in mapping.items():
        r = reviews.get(lb)
        if r:
            counts = {s: sum(f["severity"] == s for f in r["findings"]) for s in SEV_SHORT}
            kmm = "/".join(str(counts[s]) for s in SEV_SHORT)
            bad = sum(f["quote_verified"] is False for f in r["findings"])
            flags = call_flags(m)
            verdict = schema_value(r["verdict"]) + (f" ({', '.join(flags)})" if flags else "")
        else:
            kmm, bad, verdict = "—", "—", f"{_('EKSIK', 'MISSING')}: {m['error']}"
        L.append(f"| {lb} | {m['reviewer']} | {m['model'] or '?'} | {m.get('effort') or '?'} | {verdict} | {kmm} | "
                 f"{bad} | {durations_text(m)} | {m['attempts']} |")
    L.append(f"| — | editor | {editor_meta['model'] or '?'} | {editor_meta.get('effort') or '?'} | "
             f"{round_verdict} | — | — | {editor_meta['duration_s']:.0f} {_('sn', 's')} | {editor_meta['attempts']} |")
    L.append("")
    details = attempt_lines(mapping)
    if details:
        L += [_('**Hakem cagrilari — olagan disi denemeler:**', '**Reviewer calls — unusual attempts:**'), "",
              *details, "",
              _(f"*Yedek model ve kisa yanit ({QUICK_REPLY_S} sn alti) bilgi amaclidir, tek basina kalite hukmu degildir. "
                f"Bu raporlarda, ozellikle 'kabul' kararinda, raporun kapsamini (bulgular, ele alinan bolumler) ayrica kontrol edin.*",
                f"*Fallback models and short responses (under {QUICK_REPLY_S} s) are recorded for reference. "
                f"Check the findings and sections covered, especially when the reviewer recommends acceptance.*"), ""]

    linked = {fid for it in editor["items"] for fid in it["merged_from"]}
    unlinked = [f for f in findings.values() if f["id"] not in linked]
    if unlinked:
        L += [_('## Ek: editorun hicbir kayda baglamadigi bulgular', '## Appendix: findings the editor did not link'), ""]
        L += [f"- {f['id']} [{schema_value(f['severity'])}]: {f['problem']}" for f in unlinked] + [""]
    unverified = [f for f in findings.values() if f["quote_verified"] is False]
    if unverified:
        L += [_('## Ek: taslakta birebir bulunamayan alintilar', '## Appendix: quotes without an exact match'), ""]
        L += [f"- {f['id']}: \"{f['quote']}\"" for f in unverified] + [""]
    L += [_('## Hakem ozetleri', '## Reviewer summaries'), ""]
    for lb, r in reviews.items():
        L += [f"**{lb}** ({schema_value(r['verdict'])}): {r['summary']}", ""]
    path.write_text("\n".join(L), encoding="utf-8")
