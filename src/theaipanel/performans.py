"""Kim ne yaptı: çalışma başına (ya da birden çok çalışmada) rol ve model başına performans raporu.

Kaynaklar yalnızca çalışma klasöründeki kayıtlardır; hiçbir model çağrılmaz:
- `tur-NN/mapping.json`: o turda hangi etiketin (A, B …) hangi hakem ve model olduğu,
- `tur-NN/reviews/<etiket>.json`: hakemin bulguları (derece, alıntının metinde olup olmadığı),
- `ledger.json`: bulguların birleştiği kayıtlar ve sizin kararlarınız,
- `tur-NN/editor.json`: editörün önerileri,
- `kullanim.jsonl`: her model çağrısının süresi, başarısı ve token sayıları.

Bir kaydın sonucu (hakemin o kayda katkısı için):
- kabul: son kararınız kabul; ya da sizin kararınız olmadan çözüldü (otomatik karar adımı ya da başka düzeltme),
- ret: son kararınız ret,
- elendi: editör reddetti ve siz bunu değiştirmediniz,
- açık: henüz karar yok.
"""
from __future__ import annotations

import collections
import datetime
import json
import pathlib
import re
from html import escape

from .dil import _

SEVS = ("kritik", "major", "minor")
SONUCLAR = ("kabul", "ret", "elendi", "acik")
ROL_SIRASI = ("hakem", "imla", "editor", "duzeltici", "bagimsiz", "diger")
MARKA = {"claude": "Claude", "codex": "Codex", "agy": "Gemini", "kimi": "Kimi", "ollama": "Ollama",
         "sahte": "Sahte", "fake": "Sahte"}
DEPO = "github.com/Ahmopasha/theaipanel"


def rol_adi(rol: str) -> str:
    return {"hakem": _("Hakem", "Reviewer"), "imla": _("Yazım denetçisi", "Spelling checker"),
            "editor": _("Editör", "Editor"), "duzeltici": _("Düzeltici", "Reviser"),
            "bagimsiz": _("Bağımsız hakem", "Holdout reviewer"), "diger": _("Diğer", "Other")}.get(rol, rol)


def marka(adaptor: str | None) -> str:
    return MARKA.get(adaptor or "", adaptor or "")


def _json(p: pathlib.Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return default


def _turlar(run_dir: pathlib.Path) -> list[tuple[int, pathlib.Path]]:
    out = []
    for d in sorted(run_dir.glob("tur-*")):
        m = re.fullmatch(r"tur-(\d+)", d.name)
        if m and d.is_dir():
            out.append((int(m.group(1)), d))
    return out


def _ayarlar(run_dir: pathlib.Path) -> tuple[dict[str, str], dict[str, str]]:
    """Çalışmanın ayarlar.yaml'ından: (hakem kimliği → görev, ör. imla) ve (rol → araç) eşlemeleri."""
    try:
        import yaml
        ayar = yaml.safe_load((run_dir / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
    except Exception:
        return {}, {}
    if not isinstance(ayar, dict):
        return {}, {}
    gorev = {}
    for h in ayar.get("reviewers") if isinstance(ayar.get("reviewers"), list) else []:
        if isinstance(h, dict) and h.get("id") and h.get("gorev"):
            gorev[str(h["id"])] = str(h["gorev"])
    araclar = {}
    for rol, anahtar in (("editor", "editor"), ("duzeltici", "reviser"), ("bagimsiz", "holdout")):
        e = ayar.get(anahtar)
        if isinstance(e, dict) and isinstance(e.get("adapter"), str):
            araclar[rol] = e["adapter"]
    return gorev, araclar


def _bos_satir(rol: str, kimlik: str, adaptor: str | None) -> dict:
    return {"rol": rol, "id": kimlik, "adaptor": adaptor, "marka": marka(adaptor), "model": None,
            "_modeller": collections.Counter(), "turlar": 0, "rapor": 0,
            "bulgu": 0, **{s: 0 for s in SEVS}, "alinti_var": 0, "alinti_dogru": 0,
            "kayit": 0, **{s: 0 for s in SONUCLAR}, "tek_basina": 0, "tek_kabul": 0,
            "oneri": 0, "oneri_kabul": 0, "oneri_ret": 0, "sorulan": 0, "eledigi": 0,
            "karar_bekleyen": 0, "ek_bilgi": 0,
            "sure_s": 0.0, "cagri": 0, "basarisiz": 0, "yeniden_deneme": 0,
            "token": 0, "token_bilinmeyen": 0, "maliyet_usd": 0.0, "calisma": 1, "model_tahmini": False}


def kayit_sonucu(e: dict) -> str:
    """Bir defter kaydının son durumu: kabul, ret, elendi ya da acik."""
    kararlar = [h.get("user_decision") for h in e.get("history") or [] if h.get("user_decision")]
    if kararlar:
        return "kabul" if kararlar[-1] == "kabul" else "ret"
    durum = e.get("status")
    if durum == "reddedildi":
        return "elendi"
    if durum == "cozuldu":
        return "kabul"
    return "acik"


def _etiket_tabani(etiket: str) -> str:
    e = re.sub(r"\.try\d+$", "", str(etiket or ""))
    e = re.sub(r"-\d{8}-\d{6}$", "", e)          # bağımsız hakem etiketindeki zaman damgası
    e = re.sub(r"-r\d+$", "", e)                  # yeniden çağrılan hakem
    return e


def hesapla(run_dir: pathlib.Path) -> dict:
    """Bir çalışmanın raporu: {"calisma", "turlar", "kayit", "sure_s", "satirlar": [...], ...}.
    Satırlar rol, kimlik, araç ve modele göre ayrılır: aynı hakem kimliği turlar arasında model değiştirdiyse
    her model kendi satırında, kendi süresiyle görünür."""
    run_dir = pathlib.Path(run_dir)
    meta = _json(run_dir / "run.json", {}) or {}
    gorev, rol_araclari = _ayarlar(run_dir)
    satirlar: dict[tuple, dict] = {}
    etiketten: dict[tuple[int, str], tuple] = {}   # (tur, etiket) → satır anahtarı
    editor_turu: dict[int, tuple] = {}             # tur → editör satırının anahtarı

    def satir(rol: str, kimlik: str, adaptor: str | None, model: str | None = None) -> tuple:
        anahtar = (rol, kimlik, adaptor or None, model or None)
        s = satirlar.get(anahtar)
        if s is None:
            s = satirlar[anahtar] = _bos_satir(rol, kimlik, adaptor)
            if model:
                s["_modeller"][model] += 1
        return anahtar

    from . import kullanim
    cagrilar = list(kullanim.oku(run_dir))
    # Kayıtta model yazmıyorsa (eski çalışma) o turun kullanım kaydındaki model kullanılır.
    kayit_modeli: dict[tuple, str] = {}
    for k in cagrilar:
        if k.get("model"):
            kayit_modeli.setdefault((k.get("tur"), _etiket_tabani(k.get("etiket"))), k["model"])

    bulgu_sahibi: dict[tuple[int, str], tuple] = {}   # (tur, "A-2") → satır anahtarı
    yedek_sure: dict[tuple, dict] = {}
    turlar = _turlar(run_dir)
    tur_sayisi = 0
    for n, rd in turlar:
        mapping = _json(rd / "mapping.json")
        if not isinstance(mapping, dict):
            continue
        tur_sayisi = max(tur_sayisi, n)
        for lb, m in mapping.items():
            if not isinstance(m, dict):
                continue
            rid = str(m.get("reviewer") or lb)
            rol = "imla" if gorev.get(rid) == "imla" else "hakem"
            anahtar = satir(rol, rid, m.get("adapter"), m.get("model") or kayit_modeli.get((n, lb)))
            s = satirlar[anahtar]
            etiketten[(n, lb)] = anahtar
            s["turlar"] += 1
            yedek = yedek_sure.setdefault(anahtar, {"sure_s": 0.0, "cagri": 0, "basarisiz": 0})
            yedek["sure_s"] += float(m.get("duration_s") or 0)
            yedek["cagri"] += int(m.get("attempts") or 1)
            yedek["basarisiz"] += int(m.get("attempts") or 1) - (1 if m.get("ok") else 0)
            rapor = _json(rd / "reviews" / f"{lb}.json") if m.get("ok") else None
            if not isinstance(rapor, dict):
                continue
            s["rapor"] += 1
            for f in rapor.get("findings") or []:
                if not isinstance(f, dict):
                    continue
                s["bulgu"] += 1
                if f.get("severity") in SEVS:
                    s[f["severity"]] += 1
                if f.get("quote"):
                    s["alinti_var"] += 1
                    s["alinti_dogru"] += bool(f.get("quote_verified"))
                if f.get("id"):
                    bulgu_sahibi[(n, str(f["id"]))] = anahtar
        editor = _json(rd / "editor.json")
        if isinstance(editor, dict):
            call = _json(rd / "editor_call.json", {}) or {}
            model = call.get("model") or kayit_modeli.get((n, "editor"))
            onceki = editor_turu[max(editor_turu)] if editor_turu else None
            if not model and onceki:                      # model bilgisi yoksa önceki turun editörü sayılır
                anahtar = onceki
            else:
                anahtar = satir("editor", "editor", call.get("adapter") or rol_araclari.get("editor"), model)
            editor_turu[n] = anahtar
            satirlar[anahtar]["turlar"] += 1
            yedek = yedek_sure.setdefault(anahtar, {"sure_s": 0.0, "cagri": 0, "basarisiz": 0})
            yedek["sure_s"] += float(call.get("duration_s") or 0)
            yedek["cagri"] += int(call.get("attempts") or 1)
            yedek["basarisiz"] += int(call.get("attempts") or 1) - (1 if call.get("ok", True) else 0)

    # Defter: her kayıt, bulgusu kayda bağlanan her hakeme bir kez sayılır.
    defter = _json(run_dir / "ledger.json", []) or []
    sonuc_sayisi = collections.Counter()
    kayit_sayisi = 0
    for e in defter if isinstance(defter, list) else []:
        if not isinstance(e, dict) or e.get("source") in ("orkestrator", "kullanici"):
            continue
        kayit_sayisi += 1
        sonuc = kayit_sonucu(e)
        sonuc_sayisi[sonuc] += 1
        katkida = set()
        for h in e.get("history") or []:
            for fid in h.get("raised_by") or []:
                anahtar = bulgu_sahibi.get((h.get("round"), str(fid)))
                if anahtar is None:          # rapor dosyası yoksa etiketten bul
                    anahtar = etiketten.get((h.get("round"), str(fid).split("-")[0]))
                if anahtar:
                    katkida.add(anahtar)
        for anahtar in katkida:
            s = satirlar[anahtar]
            s["kayit"] += 1
            s[sonuc] += 1
            if len(katkida) == 1:
                s["tek_basina"] += 1
                s["tek_kabul"] += sonuc == "kabul"
        # Editörün önerileri (kaydın her turundaki kararı, o turun editör satırına) ve sizin kararınız.
        son_oneri = None
        for h in e.get("history") or []:
            anahtar = editor_turu.get(h.get("round"))
            if anahtar is None:
                continue
            s = satirlar[anahtar]
            k = h.get("editor_decision")
            if k == "kabul":
                s["oneri"] += 1
                if h.get("user_decision") == "kabul":
                    s["oneri_kabul"] += 1
                elif h.get("user_decision") == "ret":
                    s["oneri_ret"] += 1
            elif k == "kullaniciya_sor":
                s["sorulan"] += 1
            elif k == "ret":
                s["eledigi"] += 1
            if k in ("kabul", "kullaniciya_sor"):
                son_oneri = (anahtar, h)
        # Karar bekleyen öneri ve ek bilgi isteyen öneri (editör raporundaki sayaçla aynı kural).
        if son_oneri and sonuc == "acik" and not son_oneri[1].get("user_decision"):
            s = satirlar[son_oneri[0]]
            s["karar_bekleyen"] += 1
            if (son_oneri[1].get("plan") or {}).get("author_input_needed"):
                s["ek_bilgi"] += 1

    # Kullanım kaydı: süre, çağrı, yeniden deneme, token. Kayıt, o turdaki satıra (rol, araç, model) yazılır.
    kayitli = set()
    gorulen_cagri: dict[tuple, int] = collections.Counter()
    for k in cagrilar:
        taban = _etiket_tabani(k.get("etiket"))
        n = k.get("tur")
        if taban == "editor":
            anahtar = editor_turu.get(n) or satir("editor", "editor", k.get("adaptor"), k.get("model"))
        elif taban.startswith("reviser"):
            anahtar = satir("duzeltici", "duzeltici", k.get("adaptor"), k.get("model"))
        elif k.get("rol") == "bagimsiz" or ("rol" not in k and n is None and taban in ("H", "son-sinav")):
            # Eski kayıtlarda rol yok: tura bağlı olmayan "H" bağımsız hakemdir; turdaki "H" kimlikli bir hakemdir.
            anahtar = satir("bagimsiz", "bagimsiz", k.get("adaptor"), k.get("model"))
        else:
            anahtar = etiketten.get((n, taban)) or satir("diger", taban or "?", k.get("adaptor"), k.get("model"))
        # Her deneme kendi modeline yazılır: ilk model başarısız olup yedek model sonuç verdiyse ilk denemenin
        # süresi, çağrısı ve hatası yedek modele değil ilk modele aittir.
        if k.get("model") and anahtar[3] and k["model"] != anahtar[3]:
            anahtar = satir(anahtar[0], anahtar[1], k.get("adaptor") or anahtar[2], k["model"])
        s = satirlar[anahtar]
        if not k.get("model"):
            s["model_tahmini"] = True          # kayıtta model yok: satırın modeli turun kaydından tahmin edildi
        if k.get("adaptor") and not s["adaptor"]:
            s["adaptor"], s["marka"] = k["adaptor"], marka(k["adaptor"])
        if k.get("model") and not s["_modeller"]:
            s["_modeller"][k["model"]] += 1
        kayitli.add(anahtar)
        s["sure_s"] += float(k.get("sure_s") or 0)
        s["cagri"] += 1
        s["basarisiz"] += not k.get("ok")
        gorulen_cagri[(anahtar, n, k.get("etiket", "").split(".try")[0])] += 1
        if k.get("girdi") is None and k.get("cikti") is None:
            s["token_bilinmeyen"] += 1
        s["token"] += (k.get("girdi") or 0) + (k.get("cikti") or 0)
        s["maliyet_usd"] += k.get("maliyet_usd") or 0.0
    for (anahtar, _n, _e), adet in gorulen_cagri.items():
        satirlar[anahtar]["yeniden_deneme"] += adet - 1
    for anahtar, y in yedek_sure.items():       # kullanım kaydı olmayan eski çalışmalar
        if anahtar not in kayitli and anahtar in satirlar:
            s = satirlar[anahtar]
            s["sure_s"], s["cagri"], s["basarisiz"] = y["sure_s"], y["cagri"], max(0, y["basarisiz"])
            s["yeniden_deneme"] = max(0, y["cagri"] - s["turlar"])
    for anahtar, s in satirlar.items():
        if anahtar[0] in ("duzeltici", "bagimsiz"):
            s["turlar"] = len({n for (a, n, _e) in gorulen_cagri if a == anahtar})

    sure = None
    try:
        bas = datetime.datetime.fromisoformat(meta["created"])
        son = datetime.datetime.fromisoformat(meta.get("finished") or meta["created"])
        sure = max(0.0, (son - bas).total_seconds()) if meta.get("finished") else None
    except (KeyError, TypeError, ValueError):
        pass
    return {"calisma": run_dir.name, "calisma_sayisi": 1, "turlar": tur_sayisi, "kayit": kayit_sayisi,
            "sonuclar": {s: sonuc_sayisi[s] for s in SONUCLAR}, "bitti": bool(meta.get("finished")),
            "gecen_sure_s": sure, "satirlar": _sirala([_bitir(s) for s in satirlar.values()])}


def _bitir(s: dict) -> dict:
    modeller = s.pop("_modeller")
    if modeller:
        s["model"] = modeller.most_common(1)[0][0]
    s["sure_s"] = round(s["sure_s"], 1)
    s["maliyet_usd"] = round(s["maliyet_usd"], 4)
    return s


def _sirala(satirlar: list[dict]) -> list[dict]:
    def anahtar(s):
        return (ROL_SIRASI.index(s["rol"]) if s["rol"] in ROL_SIRASI else 99, -s["kabul"], -s["tek_kabul"],
                -s["bulgu"], s["marka"], s.get("model") or "")
    return sorted(satirlar, key=anahtar)


_TOPLANAN = ("turlar", "rapor", "bulgu", *SEVS, "alinti_var", "alinti_dogru", "kayit", *SONUCLAR, "tek_basina",
             "tek_kabul", "oneri", "oneri_kabul", "oneri_ret", "sorulan", "eledigi", "karar_bekleyen", "ek_bilgi",
             "sure_s", "cagri", "basarisiz",
             "yeniden_deneme", "token", "token_bilinmeyen", "maliyet_usd", "calisma")


def birlestir(raporlar: list[dict]) -> dict:
    """Birden çok çalışmanın raporu: aynı rol, araç ve model tek satırda toplanır."""
    satirlar: dict[tuple, dict] = {}
    sonuclar = collections.Counter()
    for r in raporlar:
        sonuclar.update(r.get("sonuclar") or {})
        for s in r["satirlar"]:
            anahtar = (s["rol"], s["adaptor"], s.get("model"))
            t = satirlar.get(anahtar)
            if t is None:
                kimlik = s["id"] if s["rol"] in ("hakem", "imla") else s["rol"]
                t = satirlar[anahtar] = {**{k: 0 for k in _TOPLANAN}, "rol": s["rol"], "id": kimlik,
                                         "adaptor": s["adaptor"], "marka": s["marka"], "model": s.get("model"),
                                         "model_tahmini": False}
            for k in _TOPLANAN:
                t[k] += s.get(k) or 0
            t["model_tahmini"] = t["model_tahmini"] or bool(s.get("model_tahmini"))
    for t in satirlar.values():
        t["sure_s"] = round(t["sure_s"], 1)
        t["maliyet_usd"] = round(t["maliyet_usd"], 4)
    return {"calisma": None, "calismalar": [r["calisma"] for r in raporlar], "calisma_sayisi": len(raporlar),
            "turlar": sum(r["turlar"] for r in raporlar), "kayit": sum(r["kayit"] for r in raporlar),
            "sonuclar": {s: sonuclar[s] for s in SONUCLAR}, "bitti": all(r.get("bitti") for r in raporlar),
            "gecen_sure_s": None, "satirlar": _sirala(list(satirlar.values()))}


def tum_calismalar(kok: pathlib.Path, *, arsiv_dahil: bool = False) -> list[pathlib.Path]:
    """works_dir altında en az bir turu çalışmış (mapping.json'u olan) çalışmalar, eskiden yeniye."""
    from .arsiv import arsivde_mi
    out = []
    try:
        adaylar = sorted(pathlib.Path(kok).iterdir())
    except OSError:
        return []
    for d in adaylar:
        if d.is_symlink() or not d.is_dir() or not (d / "run.json").is_file():
            continue
        if not arsiv_dahil and arsivde_mi(d):
            continue
        if any(d.glob("tur-*/mapping.json")):
            out.append(d)
    return out


# ---------------------------------------------------------------- metin biçimleri

def sure_yaz(saniye: float | None) -> str:
    if saniye is None:
        return "—"
    saniye = int(round(saniye))
    if saniye < 60:
        return _(f"{saniye} sn", f"{saniye} s")
    dk, sn = divmod(saniye, 60)
    if dk < 60:
        return _(f"{dk} dk {sn:02d} sn", f"{dk} min {sn:02d} s") if dk < 10 else _(f"{dk} dk", f"{dk} min")
    sa, dk = divmod(dk, 60)
    return _(f"{sa} sa {dk:02d} dk", f"{sa} h {dk:02d} min")


def _bin(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _oran(pay: int, payda: int) -> str:
    return f"%{round(100 * pay / payda)}" if payda else "—"


def ad(s: dict) -> str:
    model = s.get("model")
    if model and s.get("model_tahmini"):
        model += _(" (tahmini)", " (estimated)")
    parcalar = [x for x in (s.get("marka"), model) if x]
    return " · ".join(parcalar) or (s.get("id") or "?")


def baslik(r: dict) -> str:
    if r.get("calisma"):
        return r["calisma"]
    return _(f"{r['calisma_sayisi']} çalışma", f"{r['calisma_sayisi']} works")


def markdown(r: dict, *, baslik_satiri: bool = True) -> list[str]:
    """Kim ne yaptı tablosu (summary.md, status, report ve kopyalama için)."""
    hakemler = [s for s in r["satirlar"] if s["rol"] in ("hakem", "imla")]
    digerleri = [s for s in r["satirlar"] if s["rol"] not in ("hakem", "imla")]
    out = []
    if baslik_satiri:
        out += [_("## Kim ne yaptı", "## Who did what"), ""]
    ozet = _(f"{baslik(r)} · {r['turlar']} tur · {r['kayit']} madde", f"{baslik(r)} · {r['turlar']} rounds · "
             f"{r['kayit']} items")
    if r.get("gecen_sure_s"):
        ozet += _(f" · baştan sona {sure_yaz(r['gecen_sure_s'])}", f" · start to finish {sure_yaz(r['gecen_sure_s'])}")
    out += [ozet, ""]
    if hakemler:
        out += [_("| Hakem | Bulgu (K/Ö/k) | Madde | Kabul | Ret | Editör eledi | Açık | Yalnız o buldu · kabul ettiğiniz | "
                  "Alıntı metinde var | Süre | Çağrı (yeniden) |",
                  "| Reviewer | Findings (C/M/m) | Items | Accepted | Rejected | Dropped by editor | Open | "
                  "Found alone · you accepted | Quote in text | Time | Calls (retries) |"),
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in hakemler:
            rol = _(" (yazım)", " (spelling)") if s["rol"] == "imla" else ""
            durum = rapor_durumu(s)
            bulgu_hucre = (f"{s['bulgu']} ({s['kritik']}/{s['major']}/{s['minor']})"
                           + (f" — {durum}" if durum else ""))
            out.append(f"| {ad(s)}{rol} | {bulgu_hucre} | {s['kayit']} | "
                       f"{kabul_yaz(s)} | {s['ret']} | {s['elendi']} | {s['acik']} | "
                       f"{s['tek_basina']} · {s['tek_kabul']} | {_oran(s['alinti_dogru'], s['alinti_var'])} | "
                       f"{sure_yaz(s['sure_s'])} | {s['cagri']} ({s['yeniden_deneme']}) |")
        out.append("")
    if digerleri:
        out += [_("| Rol | Model | Ne yaptı | Süre | Çağrı (yeniden) |", "| Role | Model | What it did | Time | "
                  "Calls (retries) |"), "|---|---|---|---|---|"]
        for s in digerleri:
            out.append(f"| {rol_adi(s['rol'])} | {ad(s)} | {is_ozeti(s)} | {sure_yaz(s['sure_s'])} | "
                       f"{s['cagri']} ({s['yeniden_deneme']}) |")
        out.append("")
    out += [_("*Madde: hakemin bulgusunun bağlandığı kayıtlar (birkaç hakem aynı kayda bağlanabilir). Kabul: son "
              "kararınız kabul ya da sizin kararınız olmadan çözüldü; oran, karar verilen maddeler üzerindendir. Editör "
              "eledi: editör reddetti, siz değiştirmediniz. Yalnız o buldu: kayda başka hakemin bulgusu bağlanmadı; "
              "yanındaki sayı bunlardan kabul ettikleriniz. Aynı hakem kimliği başka bir modelle çalıştıysa her model "
              "ayrı satırdadır. Süre: modelin çağrılarda geçirdiği toplam süre.*",
              "*Items: ledger items the reviewer's findings were linked to (several reviewers can share one). "
              "Accepted: your last decision was accept, or it was resolved without your decision; the rate is over "
              "decided items. Dropped by editor: the editor rejected it and you did not change that. Found alone: no "
              "other reviewer's finding was linked to it; the second number is how many of those you accepted. If the "
              "same reviewer id ran with another model, each model has its own row. Time: total time spent in the "
              "model's calls.*"), ""]
    return out


def karar_ozeti(s: dict) -> str:
    """Editör raporuyla aynı özet: kaç öneri kararınızı bekliyor, kaçı için ek bilgi gerekiyor."""
    parcalar = []
    if s.get("karar_bekleyen"):
        parcalar.append(_(f"{s['karar_bekleyen']} öneri kararınızı bekliyor",
                          f"{s['karar_bekleyen']} proposals await your decision"))
    if s.get("ek_bilgi"):
        parcalar.append(_(f"{s['ek_bilgi']} öneri için ek bilgi gerekiyor",
                          f"{s['ek_bilgi']} proposals need more information from you"))
    return ". ".join(parcalar)


def rapor_durumu(s: dict) -> str:
    """Hakem satırında madde yoksa nedenini söyler: rapor gelmedi mi, bulgu mu yok, bulgular maddeye mi bağlanmadı."""
    if s["rol"] not in ("hakem", "imla") or s["kayit"]:
        return ""
    if not s["rapor"]:
        return _("rapor alınamadı", "no report received")
    if not s["bulgu"]:
        return _("inceleme tamamlandı, bulgu yok", "review complete, no findings")
    return _("bulgular bir maddeye bağlanmadı", "findings not linked to an item")


def kabul_yaz(s: dict) -> str:
    """Kabul hücresi: kararların hepsi açıksa oran yerine 'Karar bekleniyor'."""
    if s["kayit"] and s["acik"] >= s["kayit"]:
        return _("Karar bekleniyor", "Awaiting decision")
    return f"{s['kabul']} ({_oran(s['kabul'], s['kayit'] - s['acik'])})"


def is_ozeti(s: dict) -> str:
    if s["rol"] == "editor":
        metin = _(f"{s['turlar']} turda {s['oneri']} düzeltme önerdi, {s['oneri_kabul']} tanesini kabul ettiniz; "
                  f"{s['sorulan']} maddede kararı size bıraktı, {s['eledigi']} bulguyu eledi",
                  f"proposed {s['oneri']} fixes in {s['turlar']} rounds, you accepted {s['oneri_kabul']}; "
                  f"left {s['sorulan']} to your decision, dropped {s['eledigi']}")
        ozet = karar_ozeti(s)
        return metin + (". " + ozet if ozet else "")
    if s["rol"] == "duzeltici":
        return _(f"{s['turlar']} turda kabul edilen düzeltmeleri metne uyguladı",
                 f"applied accepted fixes to the text in {s['turlar']} rounds")
    if s["rol"] == "bagimsiz":
        return _("son metni önceki raporları görmeden inceledi", "reviewed the final text without earlier reports")
    return "—"


# ---------------------------------------------------------------- paylaşılabilir görsel (SVG)

# Renkler DESIGN.md paletinden (açık ve koyu tema ayrı seçilmiş; renk körlüğü ve kontrast denetlendi). Görsel paylaşıldığı
# yerde CSS değişkeni okuyamaz, bu yüzden değerler burada sabittir. "cubuk_yazi": çubuk üstündeki sayının rengi.
TEMALAR = {
    "acik": {"yuzey": "#ffffff", "yazi": "#182c34", "ikincil": "#4c626b", "cizgi": "#d1dade",
             "renk": {"kabul": "#106662", "ret": "#8e3036", "elendi": "#93a5ad", "acik": "#d6962a"},
             "cubuk_yazi": {"kabul": "#ffffff", "ret": "#ffffff", "elendi": "#182c34", "acik": "#182c34"}},
    "koyu": {"yuzey": "#1b292f", "yazi": "#e4eef0", "ikincil": "#afc1c8", "cizgi": "#42565f",
             "renk": {"kabul": "#4fb3a7", "ret": "#d9616c", "elendi": "#8a9ea6", "acik": "#e3a540"},
             "cubuk_yazi": {"kabul": "#132828", "ret": "#132828", "elendi": "#132828", "acik": "#132828"}},
}
# Marka simgesi (plugin/assets/icon.png ile aynı geometri): üç hakem ve editör çubuğu.
SIMGE_ZEMIN, SIMGE_ON, SIMGE_VURGU = "#164e63", "#f4f7f6", "#f6bd60"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def sonuc_adi(s: str) -> str:
    return {"kabul": _("kabul", "accepted"), "ret": _("ret", "rejected"), "elendi": _("editör eledi", "dropped"),
            "acik": _("açık", "open")}[s]


def _kisalt(metin: str, n: int) -> str:
    return metin if len(metin) <= n else metin[: n - 1] + "…"


def _simge(x: float, y: float, boy: float) -> str:
    """Marka simgesi; (x, y) sol üst köşe, boy kenar uzunluğu (512 birimlik çizimden ölçeklenir)."""
    k = boy / 512
    parcalar = [f'<rect x="{x}" y="{y}" width="{boy}" height="{boy}" rx="{96 * k:.1f}" fill="{SIMGE_ZEMIN}"/>']
    for cx in (136, 256, 376):
        parcalar.append(f'<circle cx="{x + cx * k:.1f}" cy="{y + 190 * k:.1f}" r="{46 * k:.1f}" fill="{SIMGE_ON}"/>')
    parcalar.append(f'<rect x="{x + 96 * k:.1f}" y="{y + 300 * k:.1f}" width="{320 * k:.1f}" height="{72 * k:.1f}" '
                    f'rx="{36 * k:.1f}" fill="{SIMGE_VURGU}"/>')
    return '<g aria-hidden="true">' + "".join(parcalar) + "</g>"


def svg(r: dict, *, tarih: str | None = None, tema: str = "acik") -> str:
    """LinkedIn gibi yerlerde paylaşılabilecek kart (1200 piksel genişlik); tema: "acik" ya da "koyu"."""
    t = TEMALAR.get(tema, TEMALAR["acik"])
    YAZI, IKINCIL, CIZGI, YUZEY, RENK = t["yazi"], t["ikincil"], t["cizgi"], t["yuzey"], t["renk"]
    hakemler = [s for s in r["satirlar"] if s["rol"] in ("hakem", "imla")]
    digerleri = [s for s in r["satirlar"] if s["rol"] in ("editor", "duzeltici", "bagimsiz")]
    W, sol, sag = 1200, 64, 64
    satir_h, ust = 92, 250
    y_digerleri = ust + len(hakemler) * satir_h + 24
    H = max(630, y_digerleri + len(digerleri) * 34 + 110)
    tarih = tarih or datetime.date.today().isoformat()
    e = escape
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         f'font-family="{e(FONT)}" role="img" aria-label="{e(_("Kim ne yaptı", "Who did what"))}">',
         f'<rect width="{W}" height="{H}" fill="{YUZEY}"/>',
         _simge(W - sag - 64, 48, 64),
         f'<text x="{sol}" y="92" font-size="44" font-weight="700" fill="{YAZI}">'
         f'{e(_("Kim ne yaptı?", "Who did what?"))}</text>']
    alt = _(f"{baslik(r)} · {r['turlar']} tur · {r['kayit']} madde", f"{baslik(r)} · {r['turlar']} rounds · "
            f"{r['kayit']} items")
    if r.get("gecen_sure_s"):
        alt += _(f" · baştan sona {sure_yaz(r['gecen_sure_s'])}", f" · start to finish {sure_yaz(r['gecen_sure_s'])}")
    p.append(f'<text x="{sol}" y="134" font-size="22" fill="{IKINCIL}">{e(alt)}</text>')
    # Açıklama (lejant): renk tek başına anlam taşımasın diye adıyla.
    x = sol
    for snc in SONUCLAR:
        p.append(f'<rect x="{x}" y="166" width="16" height="16" rx="4" fill="{RENK[snc]}"/>')
        etiket = sonuc_adi(snc)
        p.append(f'<text x="{x + 24}" y="180" font-size="18" fill="{IKINCIL}">{e(etiket)}</text>')
        x += 24 + len(etiket) * 9 + 28
    p.append(f'<line x1="{sol}" y1="206" x2="{W - sag}" y2="206" stroke="{CIZGI}" stroke-width="1"/>')
    en_cok = max([s["kayit"] for s in hakemler] + [1])
    cubuk_x, cubuk_w = 360, 280
    for i, s in enumerate(hakemler):
        y = ust + i * satir_h
        p.append(f'<text x="{sol}" y="{y}" font-size="26" font-weight="700" fill="{YAZI}">{e(s["marka"] or s["id"])}'
                 + (f'<tspan font-size="18" font-weight="400" fill="{IKINCIL}"> {e(_("yazım", "spelling"))}</tspan>'
                    if s["rol"] == "imla" else "") + '</text>')
        p.append(f'<text x="{sol}" y="{y + 28}" font-size="17" fill="{IKINCIL}">{e(_kisalt(s.get("model") or "", 34))}</text>')
        # Yığılmış çubuk: kayıtların sonucu; parçalar arasında 2 piksel boşluk, uçlar yuvarlak.
        cx = cubuk_x
        olcek = cubuk_w / en_cok
        parcalar = [(snc, s[snc]) for snc in SONUCLAR if s[snc]]
        for j, (snc, adet) in enumerate(parcalar):
            w = max(2.0, adet * olcek - (2 if j < len(parcalar) - 1 else 0))
            p.append(f'<rect x="{cx:.1f}" y="{y - 20}" width="{w:.1f}" height="28" rx="4" fill="{RENK[snc]}">'
                     f'<title>{e(sonuc_adi(snc))}: {adet}</title></rect>')
            if w >= 30:
                renk = t["cubuk_yazi"][snc]
                p.append(f'<text x="{cx + w / 2:.1f}" y="{y}" font-size="16" font-weight="600" fill="{renk}" '
                         f'text-anchor="middle">{adet}</text>')
            cx += w + 2
        if not parcalar:
            p.append(f'<text x="{cubuk_x}" y="{y}" font-size="16" fill="{IKINCIL}">'
                     f'{e(rapor_durumu(s) or _("madde yok", "no items"))}</text>')
        bekliyor = bool(s["kayit"]) and s["acik"] >= s["kayit"]
        kabul = ("—", _("karar bekleniyor", "awaiting decision")) if bekliyor else (str(s["kabul"]), _("kabul", "accepted"))
        sayilar = [(str(s["bulgu"]), _("bulgu", "findings")), kabul,
                   (f'{s["tek_basina"]}·{s["tek_kabul"]}', _("yalnız o · kabul", "alone · accepted")),
                   (sure_yaz(s["sure_s"]), _("model süresi", "model time"))]
        for (deger, etiket), sx in zip(sayilar, (740, 870, 1000, W - sag)):
            p.append(f'<text x="{sx}" y="{y}" font-size="{22 if sx == W - sag else 24}" font-weight="700" '
                     f'fill="{YAZI}" text-anchor="end">{e(deger)}</text>')
            p.append(f'<text x="{sx}" y="{y + 26}" font-size="14" fill="{IKINCIL}" text-anchor="end">'
                     f'{e(etiket)}</text>')
        p.append(f'<line x1="{sol}" y1="{y + 50}" x2="{W - sag}" y2="{y + 50}" stroke="{CIZGI}" stroke-width="1"/>')
    for i, s in enumerate(digerleri):
        y = y_digerleri + i * 34
        p.append(f'<text x="{sol}" y="{y}" font-size="18" fill="{YAZI}"><tspan font-weight="700">'
                 f'{e(rol_adi(s["rol"]))}</tspan><tspan fill="{IKINCIL}"> · {e(_kisalt(ad(s), 60))} · {e(sure_yaz(s["sure_s"]))}'
                 f'</tspan></text>')
        if s["rol"] == "editor":
            oneri, kabul = s["oneri"], s["oneri_kabul"]
            metin = _(f"{oneri} öneri, {kabul} kabul", f"{oneri} proposals, {kabul} accepted")
            if s.get("karar_bekleyen"):
                metin += _(f", {s['karar_bekleyen']} kararınızı bekliyor", f", {s['karar_bekleyen']} awaiting you")
            p.append(f'<text x="{W - sag}" y="{y}" font-size="18" fill="{IKINCIL}" text-anchor="end">'
                     f'{e(metin)}</text>')
    p.append(f'<text x="{sol}" y="{H - 40}" font-size="18" font-weight="700" fill="{YAZI}">The AI Panel'
             f'<tspan font-weight="400" fill="{IKINCIL}"> · {e(DEPO)}</tspan></text>')
    alt_not = _("Kararlar yazarın; sayılar çalışma kayıtlarından",
                "Decisions are the author's; numbers from the work records")
    p.append(f'<text x="{W - sag}" y="{H - 40}" font-size="16" fill="{IKINCIL}" text-anchor="end">'
             f'{e(alt_not)} · {e(tarih)}</text>')
    p.append("</svg>")
    return "\n".join(p)
