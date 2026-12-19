"""Bulgu defteri (ledger.json) ve durma kuralı — deterministik işleme.

Defter editöre gösterildiği için hakem kimliği içermez: `raised_by` yalnızca o
turun A-2, C-1 gibi bulgu kimliklerini tutar (etiketler her tur yeniden karılır).
"""
from __future__ import annotations

import re

from .dil import istem

EDITOR_STATUS = {"kabul": "acik", "ret": "reddedildi", "kullaniciya_sor": "beklemede"}
USER_STATUS = {"kabul": "acik", "ret": "reddedildi"}


def _by_id(ledger: list[dict]) -> dict[str, dict]:
    return {e["id"]: e for e in ledger}


def _history(entry: dict, n: int) -> dict:
    for h in entry["history"]:
        if h["round"] == n:
            return h
    h = {"round": n}
    entry["history"].append(h)
    return h


def apply_editor(ledger: list[dict], n: int, editor: dict, plan_ids: dict[str, str]) -> list[dict]:
    """Editörün tur-n kararlarını deftere işler (tekrar çalıştırılabilir)."""
    idx = _by_id(ledger)
    for it in editor["items"]:
        e = idx.get(it["ledger_id"])
        if e is not None and e.get("source") == "orkestrator":
            continue  # uzunluk kaydını yalnızca orkestratör yönetir
        if e is None:
            e = {"id": it["ledger_id"], "first_round": n, "title": it["title"], "severity": it["severity"],
                 "category": it["category"], "status": None, "history": []}
            ledger.append(e)
            idx[e["id"]] = e
        closed_resolved = it["decision"] == "ret" and e["status"] == "cozuldu" and e["first_round"] < n
        reopened = it["decision"] != "ret" and e["status"] == "cozuldu" and e["first_round"] < n
        e.update(title=it["title"], severity=it["severity"], category=it["category"],
                 status="cozuldu" if closed_resolved else EDITOR_STATUS[it["decision"]])
        h = _history(e, n)
        h.update(raised_by=it["merged_from"], editor_decision=it["decision"], rationale=it["rationale"],
                 oscillation=it["oscillation"], plan=it["plan"], plan_id=plan_ids.get(it["ledger_id"]))
        if reopened:
            h["reopened"] = True
    for lid in editor["resolved"]:
        if lid in idx and idx[lid].get("source") != "orkestrator":
            idx[lid]["status"] = "cozuldu"
            _history(idx[lid], n).update(editor_decision="cozuldu")
    ledger.sort(key=lambda e: e["id"])
    return ledger


def apply_user(ledger: list[dict], n: int, decisions: list[dict]) -> list[dict]:
    """decisions: [{ledger_id, decision, plan_id?, note?, author_input?, plan?}] — kullanıcının kararları."""
    idx = _by_id(ledger)
    for d in decisions:
        e = idx[d["ledger_id"]]
        e["status"] = USER_STATUS[d["decision"]]
        h = _history(e, n)
        h["user_decision"] = d["decision"]
        if d["decision"] == "ret" and h.get("oscillation"):
            # Salınımın reddi = geri alma isteği reddedildi; önceki düzeltme metinde kalır.
            e["status"] = "cozuldu"
            h["oscillation_rejected"] = True
        if d.get("duplicate_of"):
            target = idx.get(d["duplicate_of"], {})
            h["duplicate_of"] = d["duplicate_of"]
            e["status"] = "reddedildi" if d["decision"] == "ret" else target.get("status", "acik")
        if d.get("severity") and d["severity"] != e["severity"]:
            h["user_severity"] = d["severity"]
            e["severity"] = d["severity"]
        if d.get("note"):
            h["user_note"] = d["note"]
        # plan: editörün önerisi; user_plan: kullanıcının onayladığı (gerekirse değiştirdiği) eylem. İkisi ayrı tutulur.
        for key in ("author_input", "plan_id", "plan", "user_plan"):
            if d.get(key):
                h[key] = d[key]
        if d["decision"] == "kabul" and d.get("plan_id"):
            # Düzeltici başarıyla çalışınca True olur (mark_applied); öncesinde kanıt yok.
            h["applied"] = False
    return ledger


UYGULAMA_DURUMLARI = ("uygulandi", "uygulanamadi", "dogrulanamadi")


def _duz(metin) -> str:
    return " ".join(str(metin or "").split())


def onaylanan_eylem(h: dict) -> dict:
    """Bir tur kaydında yazarın onayladığı eylem: {"action", "location"}. Yazar editörün önerisini değiştirerek
    onayladıysa `user_plan` budur; yoksa (eski kayıt, yazarın kendi maddesi, panelin maddesi) `plan`.
    Karardan SONRAKİ her aşama (düzeltici, sonraki hakemler, bağımsız hakem, editör, son kabul, özet) eylemi
    buradan okur: editörün ilk önerisi (`plan`) yalnızca geçmişi anlamak içindir."""
    kaynak = h.get("user_plan") or h.get("plan") or {}
    return {"action": _duz(kaynak.get("action")), "location": _duz(kaynak.get("location"))}


def eylem_degisti(h: dict) -> bool:
    """Yazar, editörün önerdiği eylemi değiştirerek mi onayladı? (Yer değişikliği de sayılır.)"""
    plan, kendi = h.get("plan") or {}, h.get("user_plan")
    if not kendi or not _duz(plan.get("action")):
        return False
    return (_duz(kendi.get("action")), _duz(kendi.get("location"))) != (_duz(plan.get("action")),
                                                                         _duz(plan.get("location")))


def onayli_madde_metni(e: dict, h: dict, *, kisalt=None, ara: str = "") -> str:
    """Kabul edilmiş bir maddenin, kararın sonraki aşamalarında gösterilen tek satırlık metni: başlık ve yazarın
    onayladığı eylem. Eylem başlıkla aynıysa yinelenmez; yazar eylemi değiştirdiyse bu açıkça yazılır (başlık
    editörün ilk önerisini anlatıyor olabilir). kisalt: metni kısaltan işlev (hakem istemi için); ara: başlıktan
    hemen sonra gelen ek (ör. " (tur 2)")."""
    kisalt = kisalt or (lambda metin: metin)
    eylem = onaylanan_eylem(h)
    baslik = _duz(e.get("title")) + ara
    if not eylem["action"] or eylem["action"] == _duz(e.get("title")):
        return baslik
    metin = kisalt(eylem["action"])
    metin += "" if metin.endswith((".", "!", "?", "…")) else "."
    yer = istem(f" Yer: {kisalt(eylem['location'])}.", f" Location: {kisalt(eylem['location'])}.") \
        if eylem["location"] else ""
    if eylem_degisti(h):
        return istem(f"{baslik}. Yazar, önerilen düzeltmeyi değiştirerek onayladı; geçerli olan yazarın onayladığıdır: "
                     f"{metin}{yer}",
                     f"{baslik}. The author changed the suggested correction before approving it; the approved "
                     f"version is the one that counts: {metin}{yer}")
    return istem(f"{baslik}. Onaylanan düzeltme: {metin}{yer}", f"{baslik}. Approved correction: {metin}{yer}")


def mark_applied(ledger: list[dict], n: int, ledger_ids) -> list[dict]:
    """Uygulandığı doğrulanan maddeler (ör. kısaltma: panel metni kendisi denetler)."""
    return uygulama_isle(ledger, n, {lid: "uygulandi" for lid in ledger_ids})


def uygulama_isle(ledger: list[dict], n: int, durumlar: dict[str, str]) -> list[dict]:
    """Düzelticinin her madde için sonucu (madde_durumlari): kullanıcının kabulü, düzelticinin uygulaması ve
    hakemlerin doğrulaması ayrı kayıtlardır. `applied` yalnızca uygulandığı gösterilen maddede True olur;
    "uygulanamadi" madde açık kalır, "dogrulanamadi" maddenin değişikliği bir maddeye bağlanamadı (yine açık).
    Tekrar çalıştırılabilir (kesintiden sonra aynı sonuç yeniden yazılır)."""
    for e in ledger:
        durum = durumlar.get(e["id"])
        if durum in UYGULAMA_DURUMLARI:
            h = _history(e, n)
            h["uygulama"] = durum
            h["applied"] = durum == "uygulandi"
    return ledger


def stop_state(ledger: list[dict], n: int, editor: dict, blocking=("kritik", "major")) -> dict:
    """Durma kuralı: üç koşul da sağlanırsa stop=True. Defterin o anki hâlinden
    hesaplanır: editörden sonra (kullanıcı kararları öncesi) ve continue'da (sonrası)."""
    open_blocking = [e["id"] for e in ledger
                     if e["severity"] in blocking and e["status"] in ("acik", "beklemede")]
    new_blocking = [e["id"] for e in ledger
                    if e["first_round"] == n and e["severity"] in blocking and e["status"] == "acik"]
    idx = _by_id(ledger)
    # Kapıda kullanıcının karar verdiği (kabul ya da ret) salınım çözülmüş sayılır.
    oscillating = [it["ledger_id"] for it in editor["items"] if it["oscillation"]
                   and idx.get(it["ledger_id"], {}).get("status") not in ("reddedildi", "cozuldu")
                   and not _history_get(idx.get(it["ledger_id"]), n).get("user_decision")]
    return {"stop": not (open_blocking or new_blocking or oscillating),
            "open_blocking": open_blocking, "new_blocking": new_blocking, "oscillating": oscillating}


def _history_get(entry: dict | None, n: int) -> dict:
    return next((h for h in (entry or {}).get("history", []) if h["round"] == n), {})


def prior_user_decision(entry: dict | None, n: int) -> str | None:
    """Kullanıcının bu turdan önceki son kararı (kabul/ret) ya da None."""
    decided = [h for h in (entry or {}).get("history", []) if h["round"] < n and h.get("user_decision")]
    return decided[-1]["user_decision"] if decided else None


def add_user_items(ledger: list[dict], n: int, items: list[dict]) -> list[dict]:
    """decisions.yaml → user_items: kullanıcının kendi plan maddeleri deftere 'kullanici' kaynağıyla girer."""
    existing = {e["id"] for e in ledger}
    for it in items:
        if it["ledger_id"] in existing:
            continue
        ledger.append({"id": it["ledger_id"], "first_round": n, "title": it["title"], "severity": it["severity"],
                       "category": "kullanici", "status": "acik", "source": "kullanici",
                       "history": [{"round": n, "raised_by": ["kullanici"], "editor_decision": None,
                                    "rationale": istem("Kullanıcının kendi plan maddesi.", "The author's own plan item."),
                                    "oscillation": False,
                                    "plan": it["plan"], "plan_id": it["plan_id"], "user_decision": "kabul",
                                    "applied": False, **({"user_note": it["note"]} if it.get("note") else {})}]})
    ledger.sort(key=lambda e: e["id"])
    return ledger


def user_decided_text(ledger: list[dict]) -> str:
    """Editör istemi için: kullanıcının karar verdiği kayıtlar (kimlik, başlık, karar)."""
    lines = []
    for e in ledger:
        decided = [h for h in e["history"] if h.get("user_decision")]
        if decided:
            h = decided[-1]
            dup = (istem(f", {h['duplicate_of']} kaydının tekrarı", f", duplicate of {h['duplicate_of']}")
                   if h.get("duplicate_of") else "")
            # Yazar eylemi değiştirerek onayladıysa editör de yazarın onayladığını görür (başlık ilk öneridir).
            kendi = ""
            if h["user_decision"] == "kabul" and eylem_degisti(h):
                eylem = onaylanan_eylem(h)
                yer = istem(f" (yer: {eylem['location']})", f" (location: {eylem['location']})") \
                    if eylem["location"] else ""
                kendi = istem(f"; yazar düzeltmeyi değiştirerek onayladı, geçerli eylem: «{eylem['action']}»{yer}",
                              f"; the author changed the correction before approving it, the approved action is: "
                              f"«{eylem['action']}»{yer}")
            lines.append(istem(f"- {e['id']} — {e['title']} — karar: {h['user_decision']} (tur {h['round']}{dup}); "
                               f"durum: {e['status']}{kendi}",
                               f"- {e['id']} — {e['title']} — decision: {h['user_decision']} (round {h['round']}{dup}), "
                               f"status: {e['status']}{kendi}"))
    return "\n".join(lines) or istem("Henüz yok.", "None yet.")


_FINDING_ID = re.compile(r"\b(?![IP]-)[A-Z]-\d+\b")  # hakem bulgu kimlikleri (A-1, C-7); I-/P- değil
RULE_TEXT_MAX = 400


def _for_reviewer(text: str) -> str:
    """Hakem istemi için: bulgu kimlikleri (başka hakemlerin varlığını ele verir) çıkarılır, kısaltılır."""
    text = " ".join(_FINDING_ID.sub(istem("bir bulgu", "a finding"), text or "").split())
    return text if len(text) <= RULE_TEXT_MAX else text[:RULE_TEXT_MAX].rsplit(" ", 1)[0] + " ..."


def reviewer_rules_text(ledger: list[dict], n: int) -> str:
    """Hakem istemi için "çalışma kuralları": kullanıcının n. turdan önce verdiği kararlar
    (reddedilen ve kabul edilen kayıtlar) ve yazarın verdiği bilgiler. Hakem raporları ve editör
    raporu girmez; yalnızca kullanıcının karar verdiği kayıtlar. Karar yoksa ''.
    Kabul edilen bir düzeltme yalnızca metne işlendiği gösterildiyse "işlendi" diye bildirilir; işlendiği
    doğrulanamayanlar ayrı başlıkta, hakemin denetlemesi istenerek verilir."""
    rejected, accepted, unverified, info = [], [], [], []
    for e in ledger:
        if e.get("source") == "orkestrator":
            continue
        past = [h for h in e["history"] if h["round"] < n]
        decided = [h for h in past if h.get("user_decision")]
        for h in past:
            if h.get("author_input"):
                info.append(f"- {e['title']}: {' '.join(str(h['author_input']).split())}")
        if not decided:
            continue
        h = decided[-1]
        if h["user_decision"] == "ret":
            if h.get("user_note"):
                why = _for_reviewer(h["user_note"])
            elif h.get("editor_decision") in ("ret", "kullaniciya_sor") and h.get("rationale"):
                why = _for_reviewer(h["rationale"])
            else:  # editör kabul etmişti, yazar reddetti: editörün kabul gerekçesi ret gerekçesi değildir
                why = istem("yazar belirtmedi", "the author gave no reason")
            rejected.append(istem(f"- {e['title']} (tur {h['round']}). Gerekçe: {why}",
                                   f"- {e['title']} (round {h['round']}). Reason: {why}"))
        elif e["status"] != "reddedildi" and (h.get("applied") or e["status"] == "cozuldu"):
            # Hakeme başlık değil, yazarın onayladığı eylem gider: yazar editörün önerisini değiştirmiş olabilir.
            accepted.append("- " + onayli_madde_metni(e, h, kisalt=_for_reviewer, ara=istem(
                f" (tur {h['round']})", f" (round {h['round']})")))
        elif e["status"] != "reddedildi" and h.get("uygulama") == "dogrulanamadi":
            # Düzeltici uyguladığını bildirdi ya da sonuç bildirmedi; metin doğrulamadı. Hakeme "işlendi" denmez.
            # Hakem neyi denetleyeceğini bilsin: denetlenecek hedef yazarın onayladığı eylem ve yerdir.
            unverified.append("- " + onayli_madde_metni(e, h, kisalt=_for_reviewer, ara=istem(
                f" (tur {h['round']})", f" (round {h['round']})")))
    if not (rejected or accepted or unverified or info):
        return ""
    lines = [istem("## Çalışma kuralları (yazarın önceki turlardaki kararları)",
                   "## Working rules (author decisions from previous rounds)"),
             istem("Bu metin daha önce incelendi ve yazar bazı öneriler hakkında karar verdi. Aşağıdakiler yazarın "
                   "onayladığı çalışma kurallarıdır; incelemende bunlara uy.",
                   "This text has already been reviewed and the author decided on some suggestions. Follow the "
                   "author's rules below in your review."), ""]
    if rejected:
        lines += [istem("### Yazarın reddettiği öneriler", "### Suggestions rejected by the author"),
                  istem("Bunları yeniden önerme. Yeni bir kanıtın varsa bulgunun \"problem\" alanında \"Yeni kanıt:\" "
                        "diye açıkça belirt; yoksa bu konuları bulgu olarak yazma.",
                        "Do not suggest these again. If you have new evidence, identify it explicitly with "
                        "\"New evidence:\" in the finding's \"problem\" field. Otherwise omit these findings."),
                  *rejected, ""]
    if accepted:
        lines += [istem("### Yazarın onayladığı ve metne işlenen düzeltmeler",
                        "### Corrections approved by the author and applied to the draft"),
                  istem("Bunların geri alınmasını önerme. Düzeltmenin kendisinde yeni bir hata görürsen bildir.",
                        "Do not suggest undoing these corrections. Report any new error in a correction itself."),
                  *accepted, ""]
    if unverified:
        lines += [istem("### Yazarın onayladığı ama metne işlendiği doğrulanamayan düzeltmeler",
                        "### Corrections approved by the author whose application could not be verified"),
                  istem("Yazar bunları onayladı ama panel metne işlendiklerini doğrulayamadı. Her birinin metinde "
                        "gerçekten yapılıp yapılmadığını denetle. Yapılmamışsa ya da eksik yapılmışsa bulgu olarak "
                        "bildir; yapılmışsa bir şey yazma.",
                        "The author approved these, but the panel could not verify that they were applied. Check "
                        "whether each one was really made in the text. Report a finding if it is missing or "
                        "incomplete. Otherwise omit it."),
                  *unverified, ""]
    if info:
        lines += [istem("### Yazarın verdiği bilgiler", "### Information supplied by the author"),
                  istem("Bunları doğru kabul et; aksini gösteren bir kanıtın yoksa sorgulama.",
                        "Treat this as accurate unless you have evidence to the contrary."), *info, ""]
    return "\n".join(lines).rstrip() + "\n"


def next_ledger_no(ledger: list[dict], editor: dict | None = None) -> int:
    ids = [e["id"] for e in ledger] + [it["ledger_id"] for it in (editor or {}).get("items", [])]
    return max((int(i.split("-")[1]) for i in ids), default=0) + 1


def enforce_downgrade_rule(editor: dict, reviews: dict[str, dict], blocking=("kritik", "major"),
                           ledger: list[dict] | None = None, n: int | None = None) -> list[str]:
    """Editör, bir hakemin kritik/major bulgusunu çizginin altına indirdiyse kayıt kullaniciya_sor olur;
    son dereceyi kullanıcı kapıda seçer. editor'ü yerinde değiştirir; etkilenen kayıtları döndürür.
    Eklenen alanlar: editor_decision (editörün asıl kararı), reviewer_severity (en yüksek hakem derecesi).
    Kullanıcının daha önce karar verdiği kayıtlar muaftır: editörün kararı korunur (prior_user_decision)."""
    rank = {"kritik": 0, "major": 1, "minor": 2}
    findings = {f["id"]: f for r in reviews.values() for f in r["findings"]}
    changed = []
    idx = _by_id(ledger or [])
    for it in editor["items"]:
        prior = prior_user_decision(idx.get(it["ledger_id"]), n) if n is not None else None
        if prior:
            it["prior_user_decision"] = prior
            continue
        sevs = [findings[fid]["severity"] for fid in it["merged_from"] if fid in findings]
        top = min(sevs, key=rank.__getitem__) if sevs else None
        if top in blocking and it["severity"] not in blocking:
            it["reviewer_severity"] = top
            it["editor_decision"] = it["decision"]
            if it["decision"] != "kullaniciya_sor":
                it["decision"] = "kullaniciya_sor"
                changed.append(it["ledger_id"])
    return changed
