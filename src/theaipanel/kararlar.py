"""Karar adımının kararları (decisions.yaml): geçerli bir karar belgesinin tek tanımı.

Doğrulama saf işlevlerdedir: belge (sözlük) ve editörün çıktısı alınır, dosya okunmaz. Komut satırı, web arayüzü
ve ajan araçları (MCP) aynı kuralları buradan kullanır. Dosya okuma ve yazma en dışta (`oku`, `atomik_yaz`).
"""
from __future__ import annotations

import pathlib

import yaml

from .config import gosterim_yolu
from .dil import _, istem
from .fs import atomik_yaz_metin
from .ledger import next_ledger_no
from .report import assign_plan_ids

KARARLAR = ("kabul", "ret")
ONEMLER = ("kritik", "major", "minor")


class GateError(Exception):
    """decisions.yaml eksik ya da hatalı: kullanıcının düzeltmesi gerekiyor."""


def _hata(satirlar: list[str]) -> GateError:
    return GateError(_("decisions.yaml'da düzeltilmesi gerekenler:\n  - ", "Fix these issues in decisions.yaml:\n  - ")
                     + "\n  - ".join(satirlar))


class _TekAnahtarliYukleyici(yaml.SafeLoader):
    """Aynı eşlemede iki kez yazılmış anahtarı reddeder (ör. bir maddede iki `decision`): YAML'ın olağan davranışı
    sonuncuyu sessizce kabul etmektir; kararda bu, kullanıcının gördüğünden başka bir kararın uygulanması demektir."""


def _tek_anahtarli_esleme(loader, node, deep=False):
    gorulen = set()
    for anahtar_dugumu, _deger in node.value:
        anahtar = loader.construct_object(anahtar_dugumu, deep=deep)
        try:
            tekrar = anahtar in gorulen
        except TypeError:
            continue
        if tekrar:
            raise yaml.constructor.ConstructorError(
                None, None, _(f"'{anahtar}' anahtarı aynı yerde iki kez yazılmış", f"key '{anahtar}' appears twice"),
                anahtar_dugumu.start_mark)
        gorulen.add(anahtar)
    return loader.construct_mapping(node, deep=deep)


_TekAnahtarliYukleyici.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _tek_anahtarli_esleme)


def metinden(metin: str, yol: pathlib.Path | None = None) -> dict:
    """decisions.yaml metninden belge; YAML bozuksa, bir anahtar iki kez yazılmışsa ya da biçim yanlışsa GateError."""
    ad = gosterim_yolu(yol) if yol is not None else "decisions.yaml"
    try:
        doc = yaml.load(metin, Loader=_TekAnahtarliYukleyici) or {}
    except yaml.constructor.ConstructorError as e:
        yer = getattr(e, "problem_mark", None)
        satir = _(f" (satır {yer.line + 1})", f" (line {yer.line + 1})") if yer is not None else ""
        raise GateError(_(f"{ad}: {e.problem}{satir}. Her maddeye tek karar yazın.",
                          f"{ad}: {e.problem}{satir}. Give each item one decision.")) from None
    except yaml.YAMLError as e:
        yer = getattr(e, "problem_mark", None)
        satir = _(f" (satır {yer.line + 1})", f" (line {yer.line + 1})") if yer is not None else ""
        raise GateError(_(f"{ad} okunamadı: YAML biçimi bozuk{satir}. Dosyayı düzeltin "
                          f"(girintiye ve parantezlere bakın) ya da kararları web arayüzünde verin.",
                          f"{ad} could not be read: invalid YAML{satir}. Fix the file "
                          f"(check indentation and brackets) or decide in the web interface.")) from None
    if not isinstance(doc, dict):
        raise GateError(_(f"{ad} beklenen biçimde değil (en üstte anahtarlar olmalı).",
                          f"{ad} is not in the expected shape (top-level keys expected)."))
    return doc


def oku(rd: pathlib.Path) -> dict:
    yol = rd / "decisions.yaml"
    return metinden(yol.read_text(encoding="utf-8"), yol)


def serbest_metin(doc: dict) -> str:
    """Karar belgesinde kullanıcının yazabildiği ve düzelticiye (sağlayıcıya) giden serbest metinler: veri koruması
    bütün girişlerde (web, MCP, komut satırı) bunu tarar."""
    parcalar = []
    for bolum in ("plan", "ask", "user_items"):
        for m in doc.get(bolum) or []:
            if isinstance(m, dict):
                parcalar += [str(m.get(k) or "") for k in ("action", "note", "author_input", "title", "location")]
    return "\n".join(parcalar)


def baslik(metin: str) -> str:
    """Dosyanın başındaki açıklama satırları (yeniden yazarken korunur)."""
    return "".join(x for x in metin.splitlines(keepends=True) if x.startswith("#"))


def yaz_metni(baslik_: str, doc: dict) -> str:
    return baslik_ + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=100)


def atomik_yaz(rd: pathlib.Path, metin: str) -> None:
    """Geçici dosyaya yazıp yerine koyar: okuyucu yarım dosya görmez, hata olursa eski dosya kalır."""
    atomik_yaz_metin(rd / "decisions.yaml", metin)


def bos_mu(deger) -> bool:
    return deger is None or (isinstance(deger, str) and not deger.strip())


def belge_hatalari(doc: dict) -> list[str]:
    """Editörün çıktısından bağımsız biçim denetimi (toplu kabulden ve uygulamadan önce):
    - plan, ask ve user_items liste olmalı; öğeleri sözlük;
    - decision yalnızca boş, `kabul` ya da `ret` (küçük harf; `RET`, `Kabul`, `evet` geçersiz);
    - aynı plan maddesi (id ya da kayıt) ve aynı soru iki kez yazılamaz; bir kayıt hem planda hem soruda olamaz.
    Hatalı belge hiç uygulanmaz ve toplu kabul onu değiştirmez."""
    hatalar: list[str] = []
    kayitlar: dict[str, str] = {}
    for bolum, anahtar in (("plan", "id"), ("ask", "ledger_id")):
        liste = doc.get(bolum)
        if liste is None:
            continue
        if not isinstance(liste, list):
            hatalar.append(_(f"{bolum}: liste olmalı", f"{bolum}: must be a list"))
            continue
        gorulen: set[str] = set()
        for i, m in enumerate(liste, 1):
            if not isinstance(m, dict):
                hatalar.append(_(f"{bolum} #{i}: madde biçimi bozuk", f"{bolum} #{i}: the item is malformed"))
                continue
            kim = str(m.get(anahtar)) if m.get(anahtar) is not None else f"#{i}"
            yer = f"{bolum} {kim}" + (f" ({m.get('ledger_id')})" if bolum == "plan" and m.get("ledger_id") else "")
            d = m.get("decision")
            if not bos_mu(d) and d not in KARARLAR:
                hatalar.append(_(f"{yer}: decision yalnızca 'kabul' ya da 'ret' olabilir, küçük harfle (şu an: {d!r}). "
                                 f"Karar vermediyseniz boş bırakın.",
                                 f"{yer}: decision can only be 'kabul' or 'ret', in lower case (currently {d!r}). "
                                 f"Leave it empty if you have not decided."))
            if kim in gorulen:
                hatalar.append(_(f"{yer}: bu madde dosyada birden çok kez var; her maddeye tek karar yazın",
                                 f"{yer}: this item appears more than once; give each item one decision"))
            gorulen.add(kim)
            lid = m.get("ledger_id")
            if lid is not None:
                lid = str(lid)
                if lid in kayitlar:
                    hatalar.append(_(f"{yer}: {lid} kaydı dosyada birden çok kez var ({kayitlar[lid]} ile çakışıyor)",
                                     f"{yer}: record {lid} appears more than once (conflicts with {kayitlar[lid]})"))
                else:
                    kayitlar[lid] = yer
    kendi = doc.get("user_items")
    if kendi is not None and not isinstance(kendi, list):
        hatalar.append(_("user_items: liste olmalı", "user_items: must be a list"))
    return hatalar


def belgeyi_denetle(doc: dict) -> None:
    hatalar = belge_hatalari(doc)
    if hatalar:
        raise _hata(hatalar)


def bekleyen_plan_kimlikleri(doc: dict) -> list[str]:
    """Kararı gerçekten boş olan (ve tekrar bağı olmayan) plan maddeleri. Geçersiz değerler boş sayılmaz."""
    return [str(m["id"]) for m in doc.get("plan") or []
            if isinstance(m, dict) and m.get("id") and bos_mu(m.get("decision"))
            and bos_mu(m.get("duplicate_of"))]


def _plan_item(pid: str, e: dict, item: dict) -> dict:
    # eylem_degisti: yazar editörün önerdiği eylemi değiştirerek onayladı. Başlık editörün ilk önerisini anlatıyor
    # olabilir; düzeltici istemi bu durumda geçerli olanın "Yapılacak" satırı olduğunu açıkça söyler (loop.plan_text).
    onerilen = " ".join(str((item.get("plan") or {}).get("action") or "").split())
    return {"id": pid, "ledger_id": e["ledger_id"], "severity": e.get("severity") or item["severity"],
            "title": item["title"],
            "eylem_degisti": bool(onerilen) and onerilen != " ".join(str(e["action"]).split()),
            "action": str(e["action"]).strip(), "location": str(e.get("location") or "").strip(),
            "author_question": e.get("author_question"),
            "author_input": str(e.get("author_input") or "").strip(),
            "note": str(e.get("note") or "").strip()}


def dogrula(doc: dict, editor: dict, *, tur: int, orch_items: list[dict] | None = None,
            ledger: list[dict] | None = None, auto: bool = False,
            bekleyen_olabilir: bool = False) -> tuple[list[dict], list[dict], list[dict]]:
    """(onaylı plan maddeleri, kullanıcı kararları, kullanıcının kendi maddeleri). Hatalıysa GateError.
    Saf işlev: dosya okumaz. Plan maddesinde `decision` boşsa (kullanıcı henüz seçmedi): auto kapıda editörün
    önerisi (kabul) uygulanır; bekleyen_olabilir (arayüzde ara kayıt) madde atlanır; aksi hâlde hata.
    Panelin eklediği maddeler (kısaltma, orch_items) editörün kararına değil kendi kaynaklarına göre denetlenir."""
    belgeyi_denetle(doc)
    items = {it["ledger_id"]: it for it in editor["items"]}
    errors, approved, user = [], [], []
    plan_ids = assign_plan_ids(editor)
    orch = {o["ledger_id"]: o for o in orch_items or []}
    plan_ids.update({lid: o["plan_id"] for lid, o in orch.items()})
    for lid, o in orch.items():
        # Editör aynı kayda ret demiş olsa da (ör. uzunluk bulgusu) panelin kendi maddesi geçerlidir.
        items[lid] = {"severity": o["severity"], "title": o["title"], "decision": "kabul", "orchestrator": True}
    next_no = len(plan_ids) + 1

    def check_severity(entry, where, lid):
        sev = entry.get("severity") or items[lid]["severity"]
        if sev not in ONEMLER:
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
        if d not in KARARLAR:
            errors.append(_(f"{where}: decision 'kabul' ya da 'ret' olmalı (şu an: {d!r})",
                            f"{where}: decision must be 'kabul' or 'ret' (currently {d!r})"))
            return None
        return d

    for e in doc.get("plan") or []:
        lid = e.get("ledger_id")
        where = f"plan {e.get('id')} ({lid})"
        if lid not in items or items[lid]["decision"] != "kabul":
            errors.append(_(f"{where}: editörün kabul ettiği bir kayıt değil",
                            f"{where}: the editor did not accept this record"))
            continue
        if e.get("duplicate_of"):
            dup = check_duplicate(e, where, lid)
            if dup:
                user.append(dup)
            continue
        if bos_mu(e.get("decision")) and (auto or bekleyen_olabilir):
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
        kayit = {"ledger_id": lid, "decision": d, "note": e.get("note"), "plan_id": plan_ids[lid], "severity": sev}
        if d == "kabul":
            # Kullanıcının onayladığı eylem, editörün önerisinden ayrı saklanır (düzelticiye giden budur).
            kayit["user_plan"] = {"action": str(e["action"]).strip(), "location": str(e.get("location") or "").strip()}
            approved.append(_plan_item(plan_ids[lid], e, items[lid]))
        user.append(kayit)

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
        if bos_mu(e.get("decision")) and auto:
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
            entry.update(plan_id=pid, plan={"action": e["action"], "location": e.get("location") or ""},
                         user_plan={"action": str(e["action"]).strip(),
                                    "location": str(e.get("location") or "").strip()})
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
        if sev not in ONEMLER:
            errors.append(_(f"{where}: severity 'kritik', 'major' ya da 'minor' olmalı (şu an: {sev!r})",
                            f"{where}: severity must be 'kritik', 'major' or 'minor' (currently {sev!r})"))
            continue
        action, location = str(e["action"]).strip(), str(e.get("location") or "").strip()
        prev = next((x for x in ledger or [] if x.get("source") == "kullanici" and x["first_round"] == tur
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
        raise _hata(errors)
    user = [u for u in user if not u.get("bekliyor")]
    for u in user:
        match = next((a for a in approved if a["ledger_id"] == u["ledger_id"]), None)
        if match and match.get("author_input"):
            u["author_input"] = match["author_input"]
    return approved, user, new_items
