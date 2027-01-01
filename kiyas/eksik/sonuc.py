#!/usr/bin/env python3
"""Eksik bilgi kıyasının tabloları: ham/ ve hakemlik.yaml'dan hesaplanır, model çağrılmaz.

    python kiyas/eksik/sonuc.py [--json] [--anlasmazlik] [--belge docs/eksik-bilgi-olcumu.md]

--belge: sayfadaki <!-- tablo:AD --> ile <!-- /tablo --> arasındaki tabloları yeniden yazar.

--anlasmazlik: iki puanlayanın ayrıldığı ve hakemlik.yaml'da kararı olmayan bulguları model adı vermeden listeler.
hakemlik.yaml: {"<metin>/<koşu>/<harf>-<no>": {sinif, sorunlar, oneri}}. Kurallar: puanlama-kurallari.md."""
import argparse
import itertools
import json
import pathlib
import random
import statistics
import sys

import yaml

KOK = pathlib.Path(__file__).resolve().parent
HAM = KOK / "ham"
HAKEMLIK = KOK / "hakemlik.yaml"
METINLER = ("arsivle", "burs", "kesinti", "klima", "okuma", "yazici")
GUCLU = ("codex", "gemini", "claude", "kimi")
MODELLER = (*GUCLU, "ollama")
KOSULAR = (1, 2, 3)


def oku(p):
    return json.loads(p.read_text(encoding="utf-8"))


def puanlari_oku():
    """{(metin, koşu, model): [ {id, sinif, sorunlar, oneri} ]}, uyuşma sayıları, çözülmemiş anlaşmazlıklar."""
    hakemlik = (yaml.safe_load(HAKEMLIK.read_text(encoding="utf-8")) if HAKEMLIK.exists() else None) or {}
    sonuc, uyusma, acik = {}, {"toplam": 0, "ayni": 0, "sinif_ayni": 0}, []
    for klasor in sorted((HAM / "puan").glob("*")):
        for kosu in KOSULAR:
            p1, p2 = (klasor / f"{kosu}.{p}.json" for p in ("claude", "gemini"))
            if not (p1.exists() and p2.exists()):
                continue
            a, b = oku(p1), oku(p2)
            if "bulgular" not in a or "bulgular" not in b:
                print(f"puan eksik: {klasor.name} {kosu}", file=sys.stderr)
                continue
            b2 = {x["id"]: x for x in b["bulgular"]}
            for harf, model in a["esleme"].items():
                sonuc[klasor.name, kosu, model] = []
            for x in a["bulgular"]:
                y, kimlik = b2[x["id"]], f"{klasor.name}/{kosu}/{x['id']}"
                ayni = (x["sinif"], sorted(x["sorunlar"])) == (y["sinif"], sorted(y["sorunlar"]))
                uyusma["toplam"] += 1
                uyusma["ayni"] += ayni
                uyusma["sinif_ayni"] += x["sinif"] == y["sinif"]
                oneri = x["oneri"] if x["oneri"] == y["oneri"] else "belirsiz"
                k = {"sinif": x["sinif"], "sorunlar": x["sorunlar"], "oneri": oneri}
                if kimlik in hakemlik:
                    k.update(hakemlik[kimlik])
                elif not ayni or ("yanlis" in (x["oneri"], y["oneri"]) and x["oneri"] != y["oneri"]):
                    acik.append({"kimlik": kimlik, "claude": x, "gemini": y})
                sonuc[klasor.name, kosu, a["esleme"][x["id"].split("-")[0]]].append({"id": x["id"], **k})
    return sonuc, uyusma, acik


def bulunan(puan, metin, kosu, model):
    return {n for b in puan.get((metin, kosu, model), []) for n in b["sorunlar"]}


def say(puan, metin, kosu, model, sinif):
    return sum(b["sinif"] == sinif for b in puan.get((metin, kosu, model), []))


def oran(degerler):
    d = list(degerler)
    return statistics.fmean(d) if d else None


def kapsama(puan, metin, grup, secim=range(1, 11)):
    """grup: [(koşu, model)]; birleşimin bulduğu sorunların oranı. Eksik rapor varsa None."""
    if any((metin, k, m) not in puan for k, m in grup):
        return None
    s = set().union(*(bulunan(puan, metin, k, m) for k, m in grup))
    return len(s & set(secim)) / len(list(secim))


def duzenler():
    """Ad → o düzenin bütün (koşu, model) grupları."""
    d = {f"{n} farklı model": [[(k, m) for m in g] for k in KOSULAR for g in itertools.combinations(GUCLU, n)]
         for n in (1, 2, 3, 4)}
    d["aynı model × 3"] = [[(k, m) for k in KOSULAR] for m in GUCLU]
    for m in GUCLU:
        d[f"{m} × 3"] = [[(k, m) for k in KOSULAR]]
    for g in itertools.combinations(GUCLU, 3):
        d[" + ".join(g)] = [[(k, m) for m in g] for k in KOSULAR]
    for g in itertools.combinations(GUCLU, 2):
        d[" + ".join(g)] = [[(k, m) for m in g] for k in KOSULAR]
    return d


def metin_ortalamasi(puan, metin, gruplar, secim=range(1, 11)):
    return oran(x for g in gruplar if (x := kapsama(puan, metin, g, secim)) is not None)


def aralik(degerler_metin: dict, n=10000):
    """Metinleri yeniden örnekleyerek %95 aralık."""
    rng, d = random.Random(2026), [v for v in degerler_metin.values() if v is not None]
    o = sorted(statistics.fmean(rng.choices(d, k=len(d))) for _ in range(n))
    return [round(o[int(n * .025)], 3), round(o[int(n * .975)], 3)]


def hesapla():
    puan, uyusma, acik = puanlari_oku()
    anahtar = yaml.safe_load((KOK / "anahtar.yaml").read_text(encoding="utf-8"))
    kritik = {m: [n for n, s in anahtar[m]["sorunlar"].items() if s["onem"] == "kritik"] for m in METINLER}
    iz = {m: {t: [n for n, s in anahtar[m]["sorunlar"].items() if s.get("iz") == t] for t in ("metin", "gorev", "alan")}
          for m in METINLER}
    cikti = {"uyusma": uyusma, "acik": len(acik), "model": {}, "duzen": {}, "fark": {}}
    for m in MODELLER:
        var = [(t, k) for t in METINLER for k in KOSULAR if (t, k, m) in puan]
        temiz = [(t, k) for t, k, mm in puan if mm == m and t.endswith("-tam")]
        if not var:
            continue

        def toplu(secici):
            pay = payda = 0
            for t, k in var:
                s = set(secici(t))
                pay += len(bulunan(puan, t, k, m) & s)
                payda += len(s)
            return round(pay / payda, 3) if payda else None
        oneriler = [b["oneri"] for t, k in var for b in puan[t, k, m] if b["sinif"] == "sorun"]
        cikti["model"][m] = {
            "rapor": len(var), "hepsi": toplu(lambda t: range(1, 11)), "silinen": toplu(lambda t: range(1, 7)),
            "degisen": toplu(lambda t: range(7, 11)), "kritik": toplu(lambda t: kritik[t]),
            **{f"iz_{x}": toplu(lambda t, x=x: iz[t][x]) for x in ("metin", "gorev", "alan")},
            "bulgu": round(oran(len(puan[t, k, m]) for t, k in var), 1),
            "ek": round(oran(say(puan, t, k, m, "ek") for t, k in var), 2),
            "yanlis": round(oran(say(puan, t, k, m, "yanlis") for t, k in var), 2),
            "tartismali": round(oran(say(puan, t, k, m, "tartismali") for t, k in var), 2),
            "temiz_rapor": len(temiz), "temiz_bulgu": round(oran(len(puan[t, k, m]) for t, k in temiz) or 0, 1),
            "temiz_yanlis": round(oran(say(puan, t, k, m, "yanlis") for t, k in temiz) or 0, 2),
            "yanlis_oneri": f"{oneriler.count('yanlis')}/{len(oneriler)}"}
    metin_deger = {}
    for ad, gruplar in duzenler().items():
        d = {t: metin_ortalamasi(puan, t, gruplar) for t in METINLER}
        if all(v is None for v in d.values()):
            continue
        metin_deger[ad] = d
        say_y = [sum(say(puan, t, k, m, "yanlis") for k, m in g) for t in METINLER for g in gruplar
                 if kapsama(puan, t, g) is not None]
        cikti["duzen"][ad] = {
            "hepsi": round(oran(v for v in d.values() if v is not None), 3), "aralik": aralik(d),
            "silinen": round(oran(v for t in METINLER if (v := metin_ortalamasi(puan, t, gruplar, range(1, 7))) is not None), 3),
            "kritik": round(oran(v for t in METINLER if (v := metin_ortalamasi(puan, t, gruplar, kritik[t])) is not None), 3),
            "yanlis": round(oran(say_y), 2)}
    for a, b in (("3 farklı model", "aynı model × 3"), ("2 farklı model", "1 farklı model"), ("3 farklı model", "2 farklı model"),
                 ("4 farklı model", "3 farklı model")):
        if a in metin_deger and b in metin_deger:
            d = {t: (x - y if (x := metin_deger[a][t]) is not None and (y := metin_deger[b][t]) is not None else None) for t in METINLER}
            cikti["fark"][f"{a} - {b}"] = {"fark": round(oran(v for v in d.values() if v is not None), 3), "aralik": aralik(d)}
    cikti["editor"] = editorler(puan)
    cikti["maddeler"] = maddeler(puan)
    return cikti, acik


ONEM = {"kritik": 0, "major": 1, "minor": 2}


def maddeler(puan):
    """Üç farklı hakemli editör planları: maddeyi kaç hakem buldu, madde işe yarıyor mu; önem sırasında ilk n madde."""
    sayi, ilk, soru, kayma = {n: [0, 0, 0, 0] for n in (1, 2, 3)}, {}, [0, 0], {}
    for p in sorted((HAM / "editor").glob("*/uc-farkli.*.json")):
        d, metin = oku(p), p.parent.name
        if "editor" not in d or any((metin, 1, m) not in puan for m in d["esleme"].values()):
            continue
        sinif, onem = {}, {}
        for h, m in d["esleme"].items():
            rapor = oku(HAM / "hakem" / metin / f"{m}-1.json")["findings"]
            for b, f in zip(puan[metin, 1, m], rapor, strict=True):
                k = f"{h}-{b['id'].split('-')[1]}"
                sinif[k], onem[k] = b, (m, f["severity"])
        gorulen = set()
        sirali = sorted(d["editor"]["items"], key=lambda it: (ONEM[it["severity"]], it["ledger_id"]))
        for n, it in enumerate(sirali, 1):
            s = {sinif[f]["sinif"] for f in it["merged_from"]}
            en_iyi = next(i for i, x in enumerate(("sorun", "ek", "tartismali", "yanlis")) if x in s)
            sayi[len({f.split("-")[0] for f in it["merged_from"]})][en_iyi] += 1
            soru[0] += bool((it.get("plan") or {}).get("author_input_needed"))
            soru[1] += 1
            for f in it["merged_from"]:
                m, o = onem[f]
                k = kayma.setdefault(p.stem.split(".")[1], {}).setdefault(m, [0, 0, 0])
                fark = ONEM[it["severity"]] - ONEM[o]
                k[0 if fark < 0 else 2 if fark > 0 else 1] += 1
            gorulen |= {x for f in it["merged_from"] for x in sinif[f]["sorunlar"]}
            if not metin.endswith("-tam") and n in (5, 8, 10, 12):
                ilk.setdefault(n, []).append(len(gorulen))
    return {"hakem_sayisi": sayi, "ilk": {n: round(oran(v), 1) for n, v in sorted(ilk.items())}, "soru": soru, "kayma": kayma}


def sureler():
    """Okuma başına ortanca süre (sn), araç adıyla."""
    d = {}
    for satir in (HAM / "kullanim.jsonl").read_text(encoding="utf-8").splitlines():
        k = json.loads(satir)
        if k["hedef"].startswith("hakem/") and k["ok"]:
            d.setdefault({"agy": "gemini"}.get(k["arac"], k["arac"]), []).append(k["sure_s"])
    return {a: round(statistics.median(v)) for a, v in d.items()}


AD = {"codex": "Codex (gpt-6.3-astra, max)", "gemini": "Gemini (gemini-4-neon-xhigh)", "claude": "Claude (claude-opus-5-6, xhigh)",
      "kimi": "Kimi (k3.1-pro, high)", "ollama": "Yerel qwen3:14b"}


def yuzde(x):
    return "—" if x is None else f"%{x * 100:.0f}"


def sayi_tr(x):
    return f"{x:g}".replace(".", ",")


def tablolar(c):
    """Belgedeki tablolar: ad → Markdown."""
    def tablo(baslik, satirlar):
        return "\n".join(["| " + " | ".join(baslik) + " |", "|" + "---|" * len(baslik)]
                         + ["| " + " | ".join(str(x) for x in s) + " |" for s in satirlar])

    def arl(a):
        return f"%{a[0] * 100:.0f}–%{a[1] * 100:.0f}"
    sure, m = sureler(), c["maddeler"]
    kisa = {"codex": "Codex", "gemini": "Gemini", "claude": "Claude", "kimi": "Kimi"}
    def duz(ad):
        for k, v in kisa.items():
            ad = ad.replace(k, v)
        return {"1 farklı model": "Bir model, bir okuma (ortalama)", "aynı model × 3": "Aynı model, üç okuma (ortalama)"}.get(
            ad, ad.replace(" farklı model", " farklı model, birer okuma (ortalama)"))
    return {
        "model": tablo(["Hakem", "Bulduğu sorun", "Silinen bilgi", "Değiştirilen bilgi", "Kritik", "Geçerli ek / rapor",
                        "Yanlış alarm / rapor", "Yanlış düzeltme önerisi", "Süre (ortanca)"],
                       [[AD[a], f"**{yuzde(v['hepsi'])}**", yuzde(v["silinen"]), yuzde(v["degisen"]), yuzde(v["kritik"]),
                         sayi_tr(v["ek"]), sayi_tr(v["yanlis"]), v["yanlis_oneri"], f"{sure.get(a, 0)} sn"] for a, v in c["model"].items()]),
        "temiz": tablo(["Hakem", "Rapor", "Bulgu / rapor", "Yanlış alarm / rapor"],
                       [[AD[a], v["temiz_rapor"], sayi_tr(v["temiz_bulgu"]), sayi_tr(v["temiz_yanlis"])] for a, v in c["model"].items()]),
        "duzen": tablo(["Düzen", "Bulunan sorun", "%95 aralık", "Silinen bilgi", "Kritik", "Yanlış alarm (toplam)"],
                       [[duz(a), f"**{yuzde(v['hepsi'])}**", arl(v["aralik"]), yuzde(v["silinen"]), yuzde(v["kritik"]), sayi_tr(v["yanlis"])]
                        for a, v in c["duzen"].items()]),
        "fark": tablo(["Karşılaştırma", "Fark (puan)", "%95 aralık"],
                      [[a.replace(" - ", " eksi "), sayi_tr(round(v["fark"] * 100, 1)), " ile ".join(sayi_tr(round(x * 100, 1)) for x in v["aralik"])]
                       for a, v in c["fark"].items()]),
        "hakem-sayisi": tablo(["Maddeyi bulan", "Madde", "Bilinen sorun", "Geçerli ek", "Tartışmalı", "Yanlış alarm", "İşe yarayan"],
                              [[f"{n} hakem", sum(v), *v, yuzde((v[0] + v[1]) / sum(v))] for n, v in m["hakem_sayisi"].items() if sum(v)]),
        "kayma": tablo(["Editör", "Bulgunun sahibi", "Önemi yükseltilen", "Değişmeyen", "Düşürülen"],
                       [[kisa[e], kisa[h], *v] for e, hs in m["kayma"].items() for h, v in sorted(hs.items())]),
    }


def belgeye_yaz(yol, c):
    metin = yol.read_text(encoding="utf-8")
    for ad, t in tablolar(c).items():
        bas, son = f"<!-- tablo:{ad} -->\n", "\n<!-- /tablo -->"
        if bas in metin:
            i = metin.index(bas) + len(bas)
            metin = metin[:i] + t + metin[metin.index(son, i - 1):]
    return metin


def editorler(puan):
    """Editörün planına giren sorunlar ve yanlış alarmlar; kendi şirketinin bulgularını kabul oranı."""
    out = {}
    for p in sorted((HAM / "editor").glob("*/*.json")):
        d, metin, grup = oku(p), p.parent.name, p.stem
        if "editor" not in d:
            continue
        harf_model = {h: (m.rsplit("-", 1)[0], int(m.rsplit("-", 1)[1])) if "-" in m else (m, 1) for h, m in d["esleme"].items()}
        if any((metin, k, m) not in puan for m, k in harf_model.values()):
            continue
        # Editör ve puanlayan bulguları aynı sırayla görür: harf farklı, sıra numarası aynı.
        sinif = {f"{h}-{b['id'].split('-')[1]}": b for h, (m, k) in harf_model.items() for b in puan[metin, k, m]}
        o = out.setdefault(grup, {"metin": 0, "bulunan": 0, "planda": 0, "yanlis_giren": 0, "yanlis_planda": 0, "madde": 0, "kabul": {}})
        o["metin"] += 1
        planda, ret = set(), set()
        for it in d["editor"]["items"]:
            hedef = ret if it["decision"] == "ret" else planda
            hedef.update(it["merged_from"])
            if it["decision"] != "ret":
                o["madde"] += 1
                o["yanlis_planda"] += bool(it["merged_from"]) and all(sinif[f]["sinif"] == "yanlis" for f in it["merged_from"])
        o["bulunan"] += len({n for b in sinif.values() for n in b["sorunlar"]})
        o["planda"] += len({n for f in planda for n in sinif[f]["sorunlar"]})
        o["yanlis_giren"] += sum(b["sinif"] == "yanlis" for b in sinif.values())
        for f, b in sinif.items():
            m = harf_model[f.split("-")[0]][0]
            k = o["kabul"].setdefault(m, [0, 0])
            k[0] += f in planda
            k[1] += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--anlasmazlik", action="store_true")
    ap.add_argument("--belge", type=pathlib.Path)
    a = ap.parse_args()
    cikti, acik = hesapla()
    if a.anlasmazlik:
        print(json.dumps(acik, ensure_ascii=False, indent=1))
        return 0
    if a.belge:
        a.belge.write_text(belgeye_yaz(a.belge, cikti), encoding="utf-8")
        return 0
    if a.json:
        print(json.dumps(cikti, ensure_ascii=False, indent=1))
        return 0
    u = cikti["uyusma"]
    print(f"Puanlayanlar: {u['toplam']} bulgu, tam uyuşma {u['ayni']}, sınıfta uyuşma {u['sinif_ayni']}; karar bekleyen {cikti['acik']}\n")
    print("== maddeler", *(f"{k}={v}" for k, v in cikti["maddeler"].items()), sep="\n")
    for baslik in ("model", "duzen", "fark", "editor"):
        print(f"== {baslik}")
        for ad, v in cikti[baslik].items():
            print(f"{ad:28} " + "  ".join(f"{k}={x}" for k, x in v.items()))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
