#!/usr/bin/env python3
"""Tek model ve panel kıyası: yayımlanan ham kayıtlar ve puanlama dosyasından tabloları hesaplar.

    python scripts/kiyas.py [--veri docs/kiyas] [--json]
    python scripts/kiyas.py --veri docs/kiyas/zor        (ikinci, daha zor örnek)

Hiçbir model çağrılmaz. Girdi:
- `<veri>/kosu-N/`: bir koşunun kayıtları (mapping.json, reviews/<etiket>.json, editor.json, kullanim.jsonl),
- `<veri>/puanlama.yaml`: her bulgunun ve her editör kaydının elle yapılmış sınıflandırması
  (kurallar: `<veri>/puanlama-kurallari.md`).

Puanlama dosyasında bir bulgunun sınıfı şunlardan biridir:
    {anahtar: [1, 2]}        bilinen sorun(lar)
    {ek: [<kısa ad>, ...]}   anahtarda olmayan geçerli bulgu(lar); aynı ad = aynı sorun (adlar: `ekler` bölümü)
    {yanlis: "<neden>"}      yanlış alarm
    {tartismali: "<neden>"}  hiçbirine açıkça girmeyen
`anahtar` ile `ek` aynı bulguda birlikte olabilir.

Bilinen sorun sayısı ve kritik olanlar puanlama dosyasının başında verilebilir (`anahtar_sayisi`, `kritik`);
verilmezse ilk örneğin değerleri kullanılır (7 sorun; kritik 1 ve 2).
"""
from __future__ import annotations

import argparse
import itertools
import json
import pathlib
import sys

import yaml

ANAHTAR = (1, 2, 3, 4, 5, 6, 7)
KRITIK = (1, 2)
SINIFLAR = ("anahtar", "ek", "yanlis", "tartismali")


class PuanlamaHatasi(ValueError):
    pass


def _json(p: pathlib.Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _ekler(kayit: dict) -> set:
    ek = kayit.get("ek") or []
    return {ek} if isinstance(ek, str) else set(ek)


def _sinif(kayit, yer: str, ekler: dict | None = None, anahtarlar=ANAHTAR) -> dict:
    if not isinstance(kayit, dict) or not any(k in kayit for k in SINIFLAR):
        raise PuanlamaHatasi(f"{yer}: sınıf yok (anahtar, ek, yanlis ya da tartismali bekleniyor)")
    bilinmeyen = set(kayit) - set(SINIFLAR) - {"not"}
    if bilinmeyen:
        raise PuanlamaHatasi(f"{yer}: bilinmeyen alan {sorted(bilinmeyen)}")
    anahtar = kayit.get("anahtar") or []
    if any(a not in anahtarlar for a in anahtar):
        raise PuanlamaHatasi(f"{yer}: anahtar numarası 1-{len(anahtarlar)} olmalı")
    if ekler is not None and _ekler(kayit) - set(ekler):
        raise PuanlamaHatasi(f"{yer}: tanımsız ek bulgu adı {sorted(_ekler(kayit) - set(ekler))}")
    if ("yanlis" in kayit or "tartismali" in kayit) and (anahtar or "ek" in kayit):
        raise PuanlamaHatasi(f"{yer}: yanlış alarm ya da tartışmalı bulgu başka sınıfla birlikte olamaz")
    return kayit


def kosu_oku(klasor: pathlib.Path, puan: dict, ekler: dict | None = None, anahtarlar=ANAHTAR) -> dict:
    """Bir koşunun kayıtlarını puanlamayla birleştirir; eksik ya da fazla puanlamada hata verir."""
    ad = klasor.name
    mapping = _json(klasor / "mapping.json")
    hakemler = {}
    for etiket, bilgi in sorted(mapping.items()):
        dosya = klasor / "reviews" / f"{etiket}.json"
        if not bilgi.get("ok") or not dosya.exists():
            hakemler[etiket] = {"arac": bilgi["adapter"], "model": bilgi["model"], "yanit": False, "sure_s": None,
                                "anahtar": set(), "ek": set(), "yanlis": 0, "tartismali": 0, "bulgu": 0}
            continue
        bulgular = _json(dosya).get("findings") or []
        puanlar = (puan.get("hakemler") or {}).get(etiket) or {}
        kimlikler = [b["id"] for b in bulgular]
        if set(kimlikler) != set(puanlar):
            raise PuanlamaHatasi(f"{ad} hakem {etiket}: puanlanan bulgular raporla aynı değil "
                                 f"(rapor {sorted(kimlikler)}, puanlama {sorted(puanlar)})")
        h = {"arac": bilgi["adapter"], "model": bilgi["model"], "yanit": True, "sure_s": bilgi.get("duration_s"),
             "anahtar": set(), "ek": set(), "yanlis": 0, "tartismali": 0, "bulgu": len(bulgular)}
        for kimlik in kimlikler:
            s = _sinif(puanlar[kimlik], f"{ad} {kimlik}", ekler, anahtarlar)
            h["anahtar"] |= set(s.get("anahtar") or [])
            h["ek"] |= _ekler(s)
            h["yanlis"] += "yanlis" in s
            h["tartismali"] += "tartismali" in s
        hakemler[etiket] = h

    editor = _json(klasor / "editor.json")
    epuan = puan.get("editor") or {}
    kayitlar = {it["ledger_id"]: it for it in editor.get("items") or []}
    if set(kayitlar) != set(epuan):
        raise PuanlamaHatasi(f"{ad} editör: puanlanan kayıtlar raporla aynı değil "
                             f"(rapor {sorted(kayitlar)}, puanlama {sorted(epuan)})")
    plan = {"anahtar": set(), "ek": set(), "yanlis": 0, "tartismali": 0, "madde": 0}
    reddedilen = {"anahtar": set(), "ek": set()}
    for lid, it in kayitlar.items():
        s = _sinif(epuan[lid], f"{ad} {lid}", ekler, anahtarlar)
        hedef = reddedilen if it.get("decision") == "ret" else plan
        hedef["anahtar"] |= set(s.get("anahtar") or [])
        hedef["ek"] |= _ekler(s)
        if hedef is plan:
            plan["madde"] += 1
            plan["yanlis"] += "yanlis" in s
            plan["tartismali"] += "tartismali" in s

    birlesim = {"anahtar": set().union(*(h["anahtar"] for h in hakemler.values())),
                "ek": set().union(*(h["ek"] for h in hakemler.values())),
                "yanlis": sum(h["yanlis"] for h in hakemler.values()),
                "tartismali": sum(h["tartismali"] for h in hakemler.values()),
                "bulgu": sum(h["bulgu"] for h in hakemler.values())}
    # Hakemlerin bulduğu ama plana girmeyen gerçek sorunlar: editör açıkça reddetti ya da kayıt hiç oluşmadı.
    elenen = {"anahtar": birlesim["anahtar"] - plan["anahtar"], "ek": birlesim["ek"] - plan["ek"]}
    elenen["acik_ret"] = {"anahtar": elenen["anahtar"] & reddedilen["anahtar"], "ek": elenen["ek"] & reddedilen["ek"]}

    kullanim = [json.loads(s) for s in (klasor / "kullanim.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    return {"ad": ad, "hakemler": hakemler, "birlesim": birlesim, "plan": plan, "elenen": elenen,
            "kullanim": kullanim, "son_metin": puan.get("son_metin") or {}, "istenmeyen": puan.get("istenmeyen") or [],
            "kararlar": puan.get("kararlar") or "", "reddedilen_madde": puan.get("reddedilen_madde") or ""}


def kaynak(kosu: dict) -> dict:
    """Çağrı sayıları ve süreler. Hakemler paralel çalışır: duvar saati en yavaş hakem + editör (+ düzeltici)."""
    def rol(etiket: str) -> str:
        ad = etiket.split(".")[0]
        return ad if ad in ("editor", "reviser") else "hakem"

    out = {"deneme": len(kosu["kullanim"]), "basarisiz": sum(not k["ok"] for k in kosu["kullanim"])}
    sureler = {}
    for k in kosu["kullanim"]:
        if k["ok"]:
            sureler.setdefault(rol(k["etiket"]), {})[k["etiket"].split(".")[0]] = k["sure_s"]
    hakem = sureler.get("hakem") or {}
    out["hakem_s"] = dict(sorted(hakem.items()))
    out["editor_s"] = sum((sureler.get("editor") or {}).values())
    out["duzeltici_s"] = sum((sureler.get("reviser") or {}).values())
    out["panel_duvar_s"] = (max(hakem.values()) if hakem else 0) + out["editor_s"]
    return out


def model_ozeti(kosular: list[dict]) -> dict:
    """Aynı modelin koşulardaki denemeleri: koşu başına bulunan sorunlar ve denemelerin birleşimi."""
    out = {}
    for k in kosular:
        for h in k["hakemler"].values():
            m = out.setdefault((h["arac"], h["model"]), {"kosular": [], "birlesim": set(), "ek": set(), "yanlis": 0,
                                                         "tartismali": 0, "yanit": 0, "sureler": []})
            if not h["yanit"]:
                m["kosular"].append(None)
                continue
            m["yanit"] += 1
            if h["sure_s"] is not None:
                m["sureler"].append(h["sure_s"])
            m["kosular"].append(sorted(h["anahtar"]))
            m["birlesim"] |= h["anahtar"]
            m["ek"] |= h["ek"]
            m["yanlis"] += h["yanlis"]
            m["tartismali"] += h["tartismali"]
    return out


def uclu_kiyas(kosular: list[dict], kritik=KRITIK) -> dict:
    """Üç hak: aynı modele üç deneme mi, üç farklı modele birer deneme mi? (ek çağrı gerektirmez)

    - aynı model: üç koşunun hepsinde yanıt veren her model için üç denemesinin birleşimi,
    - farklı modeller: her koşuda yanıt veren hakemlerin her üçlüsünün birleşimi.
    Ölçü: bilinen sorunlardan bulunanların sayısı (ortalama, en az, en çok)."""
    def ozet(sayilar: list[int]) -> dict | None:
        if not sayilar:
            return None
        return {"n": len(sayilar), "ortalama": round(sum(sayilar) / len(sayilar), 2), "en_az": min(sayilar),
                "en_cok": max(sayilar)}

    ayni = [len(m["birlesim"]) for m in model_ozeti(kosular).values() if m["yanit"] == len(kosular) == 3]
    farkli, farkli_kritik = [], []
    for k in kosular:
        yanitlar = [h for h in k["hakemler"].values() if h["yanit"]]
        for uclu in itertools.combinations(yanitlar, 3):
            b = set().union(*(h["anahtar"] for h in uclu))
            farkli.append(len(b))
            farkli_kritik.append(len(b & set(kritik)))
    ayni_kritik = [len(m["birlesim"] & set(kritik)) for m in model_ozeti(kosular).values()
                   if m["yanit"] == len(kosular) == 3]
    return {"ayni_model": ozet(ayni), "farkli_modeller": ozet(farkli), "ayni_model_kritik": ozet(ayni_kritik),
            "farkli_modeller_kritik": ozet(farkli_kritik)}


def hesapla(veri: pathlib.Path) -> dict:
    puanlama = yaml.safe_load((veri / "puanlama.yaml").read_text(encoding="utf-8")) or {}
    anahtarlar = tuple(range(1, int(puanlama.get("anahtar_sayisi") or len(ANAHTAR)) + 1))
    kritik = tuple(puanlama.get("kritik") or KRITIK)
    if any(k not in anahtarlar for k in kritik):
        raise PuanlamaHatasi(f"kritik sorun numaraları 1-{len(anahtarlar)} arasında olmalı")
    kosular = []
    for klasor in sorted(p for p in veri.glob("kosu-*") if p.is_dir()):
        puan = (puanlama.get("kosular") or {}).get(klasor.name)
        if puan is None:
            raise PuanlamaHatasi(f"{klasor.name}: puanlama.yaml'da yok")
        kosular.append(kosu_oku(klasor, puan, puanlama.get("ekler"), anahtarlar))
    return {"kosular": kosular, "modeller": model_ozeti(kosular), "uclu": uclu_kiyas(kosular, kritik),
            "anahtar": anahtarlar, "kritik": kritik}


def _n(kume) -> str:
    return ", ".join(str(x) for x in sorted(kume)) or "yok"


def _kritik(kume, kritik=KRITIK) -> int:
    return len(set(kume) & set(kritik))


def _olcek(sonuc: dict) -> tuple[int, tuple]:
    """(bilinen sorun sayısı, kritik sorun numaraları)."""
    return len(sonuc.get("anahtar") or ANAHTAR), tuple(sonuc.get("kritik") or KRITIK)


def tablo(sonuc: dict) -> str:
    """Yayımlanan sayfadaki tabloların Markdown metni."""
    from theaipanel.performans import marka
    n, kr = _olcek(sonuc)
    L = []
    for k in sonuc["kosular"]:
        L += [f"### {k['ad'].replace('kosu-', 'Koşu ')}", "",
              f"| Kim | Bilinen {n} sorundan | Kritik {len(kr)}'den | Bulduğu sorunlar | Geçerli ek | Yanlış alarm | "
              f"Tartışmalı |",
              "|---|---|---|---|---|---|---|"]
        for h in sorted(k["hakemler"].values(), key=lambda h: (h["arac"], h["model"])):
            ad = f"Tek hakem: {marka(h['arac'])} ({h['model']})"
            if not h["yanit"]:
                L.append(f"| {ad} | yanıt yok | | | | | |")
                continue
            L.append(f"| {ad} | {len(h['anahtar'])} | {_kritik(h['anahtar'], kr)} | {_n(h['anahtar'])} | {len(h['ek'])} | "
                     f"{h['yanlis']} | {h['tartismali']} |")
        b, p = k["birlesim"], k["plan"]
        L.append(f"| **Bütün hakemler birlikte** | **{len(b['anahtar'])}** | **{_kritik(b['anahtar'], kr)}** | "
                 f"{_n(b['anahtar'])} | {len(b['ek'])} | {b['yanlis']} | {b['tartismali']} |")
        L.append(f"| **Editörün planı** ({p['madde']} madde) | **{len(p['anahtar'])}** | **{_kritik(p['anahtar'], kr)}** | "
                 f"{_n(p['anahtar'])} | {len(p['ek'])} | {p['yanlis']} | {p['tartismali']} |")
        L.append("")
    return "\n".join(L)


def ozet_tablo(sonuc: dict) -> str:
    """Üç koşunun özeti: model başına her koşuda bulunan bilinen sorun sayısı ve denemelerin birleşimi."""
    from theaipanel.performans import marka
    kosular = sonuc["kosular"]
    n, kr = _olcek(sonuc)
    bas = " | ".join(k["ad"].replace("kosu-", "Koşu ") for k in kosular)
    L = [f"| Kim | {bas} | Denemelerin birleşimi | Kritik {len(kr)}'den (birleşim) | Geçerli ek (birleşim) | Yanlış alarm | "
         f"Tartışmalı | Ortalama süre |", "|---|" + "---|" * (len(kosular) + 6)]
    for (arac, model), m in sorted(sonuc["modeller"].items()):
        ad = f"Tek hakem: {marka(arac)} ({model})"
        if not m["yanit"]:
            L.append(f"| {ad} | " + " | ".join("yanıt yok" for _k in kosular) + " | | | | | | |")
            continue
        hucre = " | ".join("yanıt yok" if x is None else f"{len(x)}/{n}" for x in m["kosular"])
        sure = round(sum(m["sureler"]) / len(m["sureler"])) if m["sureler"] else 0
        L.append(f"| {ad} | {hucre} | {len(m['birlesim'])}/{n} | {_kritik(m['birlesim'], kr)} | {len(m['ek'])} | "
                 f"{m['yanlis']} | {m['tartismali']} | {sure} sn |")
    for baslik, anahtar in (("Bütün hakemler birlikte", "birlesim"), ("Editörün planı", "plan")):
        hucre = " | ".join(f"{len(k[anahtar]['anahtar'])}/{n}" for k in kosular)
        b = set().union(*(k[anahtar]["anahtar"] for k in kosular))
        ek = set().union(*(k[anahtar]["ek"] for k in kosular))
        sure = round(sum(kaynak(k)["panel_duvar_s"] for k in kosular) / len(kosular))
        sure_h = f"{sure} sn" if anahtar == "plan" else ""
        L.append(f"| **{baslik}** | {hucre} | {len(b)}/{n} | {_kritik(b, kr)} | {len(ek)} | "
                 f"{sum(k[anahtar]['yanlis'] for k in kosular)} | {sum(k[anahtar]['tartismali'] for k in kosular)} | "
                 f"{sure_h} |")
    return "\n".join(L)


def kaynak_tablo(sonuc: dict) -> str:
    """Koşu başına bulgu ve madde sayıları, çağrılar ve süreler."""
    L = ["| Koşu | Hakem bulgusu | Plan maddesi | Başarılı çağrı (hakem + editör) | Başarısız deneme | "
         "En yavaş hakem + editör | Düzeltici |", "|---|---|---|---|---|---|---|"]
    for k in sonuc["kosular"]:
        ka = kaynak(k)
        L.append(f"| {k['ad'].replace('kosu-', '')} | {k['birlesim']['bulgu']} | {k['plan']['madde']} | "
                 f"{len(ka['hakem_s'])} + 1 | {ka['basarisiz']} | {round(ka['panel_duvar_s'])} sn | "
                 f"{round(ka['duzeltici_s'])} sn |")
    return "\n".join(L)


def _duz(o):
    if isinstance(o, (set, frozenset)):
        return sorted(o, key=str)
    if isinstance(o, dict):
        return {(" / ".join(k) if isinstance(k, tuple) else k): _duz(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_duz(x) for x in o]
    return o


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Tek model ve panel kıyasının tablolarını hesaplar (model çağrılmaz).")
    ap.add_argument("--veri", default=str(pathlib.Path(__file__).resolve().parent.parent / "docs" / "kiyas"))
    ap.add_argument("--json", action="store_true", help="bütün hesabı JSON olarak yazar")
    a = ap.parse_args(argv)
    try:
        sonuc = hesapla(pathlib.Path(a.veri))
    except PuanlamaHatasi as e:
        print(f"puanlama hatası: {e}", file=sys.stderr)
        return 1
    if a.json:
        for k in sonuc["kosular"]:
            k["kaynak"] = kaynak(k)
            del k["kullanim"]
        print(json.dumps(_duz(sonuc), ensure_ascii=False, indent=2))
    else:
        print("### Üç koşunun özeti\n\n" + ozet_tablo(sonuc) + "\n\n" + tablo(sonuc) + "### Kaynak\n\n"
              + kaynak_tablo(sonuc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
