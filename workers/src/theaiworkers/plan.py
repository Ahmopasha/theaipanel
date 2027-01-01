"""Ekip planı: biçim, kural tabanlı risk denetimi ve onay ekranında gösterilen özet.

Üç kurma yolu (a: kullanıcı hazır verir, b: birlikte konuşarak, c: masaüstü programı tasarlar) aynı biçimi üretir
ve aynı denetimden geçer. Denetim iki tür sonuç verir: hata (plan onaylanamaz) ve uyarı (riskli, gereksiz ya da
pahalı olabilecek nokta; kullanıcı bilerek onaylayabilir).

    yol: a | b | c
    bolumler:
      - id: B1
        baslik: kısa ad
        aciklama: işçinin yapacağı iş
        olcut: bölüm ne olunca bitti sayılır  # kısa bitiş ölçütü; eski planlarda yoktur, yoksa yalnız uyarılır
        dosyalar: [src/paket/modul.py]       # bölümün değiştirebileceği dosyalar (yeni dosya da olabilir)
        riskler: [bilinen tuzaklar]           # isteğe bağlı
    ekip:
      yonetici: {arac: claude, model: ..., gorev: ...}   # isteğe bağlı (bölümleme ve plan incelemesi)
      isciler:
        - {arac: codex, model: ..., gorev: ..., bolumler: [B1]}
      danisman: {arac: claude, model: ..., gorev: ...}   # önerilir; işçilerden başka sağlayıcı
    riskler: [plan genelindeki riskler]
    test_onerisi: "python -m unittest ..."             # yalnız gösterilir; panel çalıştırmaz
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re

from . import depo
from .taban import _, c

YOLLAR = ("a", "b", "c")
ROL_ALANLARI = ("arac", "model", "gorev", "effort", "reasoning_effort")
_BOLUM_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,15}$")
MAX_BOLUM = 12
MAX_OLCUT = 500                    # bir bölümün "bu olunca bitti" ölçütü (karakter)
UYARI_BOLUM = 8                    # bundan çok bölüm: maliyet uyarısı
MAX_ISTEM = 400 * 1024             # bir işçiye giden dosyaların toplamı (bayt)
MAX_METIN = 8000                   # bir açıklama ya da görev tanımı (karakter)


class PlanHatasi(ValueError):
    def __init__(self, hatalar: list[str]):
        super().__init__("; ".join(hatalar))
        self.hatalar = hatalar


def _metin(v, alan: str, hatalar: list[str], zorunlu: bool = True) -> str | None:
    if v is None or (isinstance(v, str) and not v.strip()):
        if zorunlu:
            hatalar.append(_(f"{alan} boş", f"{alan} is empty"))
        return None
    if not isinstance(v, str):
        hatalar.append(_(f"{alan} metin olmalı", f"{alan} must be text"))
        return None
    if len(v) > MAX_METIN:
        hatalar.append(_(f"{alan} çok uzun (en çok {MAX_METIN} karakter)", f"{alan} is too long (max {MAX_METIN})"))
        return None
    return v.strip()


def _liste(v, alan: str, hatalar: list[str]) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        hatalar.append(_(f"{alan} metin listesi olmalı", f"{alan} must be a list of text"))
        return []
    return [x.strip() for x in v if x.strip()][:50]


def _rol(v, alan: str, hatalar: list[str], gorev_zorunlu: bool = True) -> dict | None:
    if v is None:
        return None
    if not isinstance(v, dict):
        hatalar.append(_(f"{alan} bir nesne olmalı", f"{alan} must be an object"))
        return None
    bilinmeyen = sorted(set(v) - set(ROL_ALANLARI) - {"bolumler"})
    if bilinmeyen:
        hatalar.append(_(f"{alan}: bilinmeyen alan {', '.join(bilinmeyen)}", f"{alan}: unknown field {', '.join(bilinmeyen)}"))
    rol = {"arac": _metin(v.get("arac"), f"{alan}.arac", hatalar),
           "model": _metin(v.get("model"), f"{alan}.model", hatalar, zorunlu=False),
           "gorev": _metin(v.get("gorev"), f"{alan}.gorev", hatalar, zorunlu=gorev_zorunlu)}
    for k in ("effort", "reasoning_effort"):
        if v.get(k) is not None:
            rol[k] = _metin(v.get(k), f"{alan}.{k}", hatalar)
    if rol["arac"] and rol["arac"] not in c.ADAPTERS:
        hatalar.append(_(f"{alan}: bilinmeyen araç {rol['arac']!r} (bilinenler: {', '.join(sorted(c.ADAPTERS))})",
                         f"{alan}: unknown tool {rol['arac']!r} (known: {', '.join(sorted(c.ADAPTERS))})"))
    return rol


def duzenle(ham) -> dict:
    """Biçimi denetler ve planı tek biçime getirir. Biçim hatasında PlanHatasi (bütün hatalarla)."""
    h: list[str] = []
    if not isinstance(ham, dict):
        raise PlanHatasi([_("plan bir nesne olmalı", "the plan must be an object")])
    bilinmeyen = sorted(set(ham) - {"yol", "bolumler", "ekip", "riskler", "test_onerisi"})
    if bilinmeyen:
        h.append(_(f"bilinmeyen alan: {', '.join(bilinmeyen)}", f"unknown field: {', '.join(bilinmeyen)}"))
    yol = ham.get("yol")
    if yol not in YOLLAR:
        h.append(_("yol a, b ya da c olmalı", "yol must be a, b or c"))
    bolumler = []
    ham_b = ham.get("bolumler")
    if not isinstance(ham_b, list) or not ham_b:
        h.append(_("en az bir bölüm gerekli", "at least one section is required"))
        ham_b = []
    if len(ham_b) > MAX_BOLUM:
        h.append(_(f"en çok {MAX_BOLUM} bölüm", f"at most {MAX_BOLUM} sections"))
    for i, b in enumerate(ham_b[:MAX_BOLUM], 1):
        alan = _(f"bölüm {i}", f"section {i}")
        if not isinstance(b, dict):
            h.append(_(f"{alan} bir nesne olmalı", f"{alan} must be an object"))
            continue
        bid = b.get("id")
        if not isinstance(bid, str) or not _BOLUM_ID.match(bid):
            h.append(_(f"{alan}: id harf/rakamla başlamalı (ör. B1)", f"{alan}: id must start with a letter/digit (e.g. B1)"))
            bid = None
        dosyalar = []
        for y in _liste(b.get("dosyalar"), f"{alan}.dosyalar", h):
            try:
                dosyalar.append(depo.yol_dogrula(y))
            except depo.DepoHatasi as e:
                h.append(f"{alan}: {e}")
        if not dosyalar:
            h.append(_(f"{alan}: en az bir dosya gerekli", f"{alan}: at least one file is required"))
        olcut = _metin(b.get("olcut"), f"{alan}.olcut", h, zorunlu=False)
        if olcut and len(olcut) > MAX_OLCUT:
            h.append(_(f"{alan}.olcut çok uzun (en çok {MAX_OLCUT} karakter): kısa bir bitiş ölçütü yazın",
                       f"{alan}.olcut is too long (max {MAX_OLCUT}): write a short completion criterion"))
        bolumler.append({"id": bid, "baslik": _metin(b.get("baslik"), f"{alan}.baslik", h),
                         "aciklama": _metin(b.get("aciklama"), f"{alan}.aciklama", h), "olcut": olcut,
                         "dosyalar": sorted(set(dosyalar)), "riskler": _liste(b.get("riskler"), f"{alan}.riskler", h)})
    kimlikler = [b["id"] for b in bolumler if b["id"]]
    for k in sorted({k for k in kimlikler if kimlikler.count(k) > 1}):
        h.append(_(f"bölüm kimliği iki kez: {k}", f"section id used twice: {k}"))
    ekip = ham.get("ekip")
    if not isinstance(ekip, dict):
        h.append(_("ekip gerekli", "ekip (the team) is required"))
        ekip = {}
    bilinmeyen = sorted(set(ekip) - {"yonetici", "isciler", "danisman"})
    if bilinmeyen:
        h.append(_(f"ekip: bilinmeyen alan {', '.join(bilinmeyen)}", f"ekip: unknown field {', '.join(bilinmeyen)}"))
    isciler = []
    ham_i = ekip.get("isciler")
    if not isinstance(ham_i, list) or not ham_i:
        h.append(_("en az bir işçi gerekli", "at least one worker is required"))
        ham_i = []
    for i, v in enumerate(ham_i, 1):
        alan = _(f"işçi {i}", f"worker {i}")
        rol = _rol(v, alan, h)
        if rol is None:
            continue
        rol["bolumler"] = _liste(v.get("bolumler"), f"{alan}.bolumler", h)
        for bid in rol["bolumler"]:
            if bid not in kimlikler:
                h.append(_(f"{alan}: bilinmeyen bölüm {bid}", f"{alan}: unknown section {bid}"))
        isciler.append(rol)
    for bid in kimlikler:
        atanan = sum(bid in r["bolumler"] for r in isciler)
        if atanan == 0:
            h.append(_(f"{bid} bölümüne işçi atanmadı", f"no worker is assigned to section {bid}"))
        elif atanan > 1:
            h.append(_(f"{bid} bölümüne birden çok işçi atandı", f"section {bid} has more than one worker"))
    sahip: dict[str, str] = {}
    for b in bolumler:
        for y in b["dosyalar"]:
            if y in sahip and b["id"]:
                h.append(_(f"{y} iki bölümde: {sahip[y]} ve {b['id']} (iki bölüm aynı dosyaya dokunamaz)",
                           f"{y} is in two sections: {sahip[y]} and {b['id']} (two sections cannot touch one file)"))
            sahip.setdefault(y, b["id"])
    plan = {"yol": yol, "bolumler": bolumler,
            "ekip": {"yonetici": _rol(ekip.get("yonetici"), _("yönetici", "manager"), h, gorev_zorunlu=False),
                     "isciler": isciler,
                     "danisman": _rol(ekip.get("danisman"), _("danışman", "advisor"), h, gorev_zorunlu=False)},
            "riskler": _liste(ham.get("riskler"), "riskler", h),
            "test_onerisi": _metin(ham.get("test_onerisi"), "test_onerisi", h, zorunlu=False)}
    if h:
        raise PlanHatasi(h)
    return plan


def ozet(plan: dict) -> str:
    return hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def isci(plan: dict, bid: str) -> dict:
    return next(r for r in plan["ekip"]["isciler"] if bid in r["bolumler"])


def roller(plan: dict) -> list[tuple[str, dict]]:
    """(rol etiketi, rol) çiftleri: yönetici, işçiler, danışman."""
    sonuc = []
    if plan["ekip"].get("yonetici"):
        sonuc.append((_("yönetici", "manager"), plan["ekip"]["yonetici"]))
    for r in plan["ekip"]["isciler"]:
        sonuc.append((_(f"işçi ({', '.join(r['bolumler'])})", f"worker ({', '.join(r['bolumler'])})"), r))
    if plan["ekip"].get("danisman"):
        sonuc.append((_("danışman", "advisor"), plan["ekip"]["danisman"]))
    return sonuc


def veri_notu(arac: str, cfg: dict) -> str:
    """Metnin gittiği yer; çağrılar abonelik yerine bir API anahtarından ücretlendirilecekse onu da söyler."""
    sinif = c.ADAPTERS.get(arac)
    return sinif.info.note(ek=c.ek_env(cfg, arac)) if sinif is not None else arac


def adaptor_girdisi(rol: dict) -> dict:
    """Panelin make_adapter'ına verilen kayıt."""
    girdi = {"adapter": rol["arac"], "model": rol.get("model")}
    for k in ("effort", "reasoning_effort"):
        if rol.get(k):
            girdi[k] = rol[k]
    return girdi


def tahmini_cagri(plan: dict) -> dict:
    """Her bölüme bir işçi çağrısı, varsa bir danışman çağrısı; biçim hatasında her biri en çok bir kez yinelenir."""
    en_az = len(plan["bolumler"]) + (1 if plan["ekip"].get("danisman") else 0)
    return {"en_az": en_az, "en_cok": 2 * en_az}


def girdiler(gorev: dict | None, plan: dict) -> list[dict]:
    """Modellere giden serbest metinler ve kimin aldığı: görev tanımı, bölüm başlığı/açıklaması/ölçütü/riskleri,
    rollerin görev tanımları. Veri taraması ve Kapı 1 ekranı bu listeyi kullanır; istemler (istemler.py) aynı alanlardan
    kurulur. Dosya içerikleri ayrıca (dosya adlarıyla) taranır."""
    danisman = plan["ekip"].get("danisman")
    dan = [_("danışman", "advisor")] if danisman else []
    etiket = {}                                       # bölüm → onu yapan işçinin etiketi (roller() ile aynı)
    for r in plan["ekip"]["isciler"]:
        for bid in r["bolumler"]:
            etiket[bid] = _(f"işçi ({', '.join(r['bolumler'])})", f"worker ({', '.join(r['bolumler'])})")
    liste = []
    if gorev is not None:
        metin = f"{gorev.get('baslik') or ''}\n{gorev.get('aciklama') or ''}".strip()
        if metin:
            liste.append({"ad": _("görev tanımı", "task text"), "alicilar": sorted(set(etiket.values())) + dan,
                          "metin": metin})
    for b in plan["bolumler"]:
        parca = [b["baslik"] or "", b["aciklama"] or ""]
        if b.get("olcut"):
            parca.append(_(f"Bu olunca bitti: {b['olcut']}", f"Done when: {b['olcut']}"))
        parca += [f"- {x}" for x in b["riskler"]]
        liste.append({"ad": _(f"{b['id']} açıklaması", f"{b['id']} text"), "alicilar": [etiket[b["id"]]] + dan,
                      "metin": "\n".join(x for x in parca if x)})
    for r in plan["ekip"]["isciler"]:
        if r.get("gorev"):
            e = _(f"işçi ({', '.join(r['bolumler'])})", f"worker ({', '.join(r['bolumler'])})")
            liste.append({"ad": _(f"{e} rol tanımı", f"{e} role text"), "alicilar": [e], "metin": r["gorev"]})
    if danisman and danisman.get("gorev"):
        liste.append({"ad": _("danışman rol tanımı", "advisor role text"), "alicilar": dan, "metin": danisman["gorev"]})
    return liste


def denetle(plan: dict, kok: pathlib.Path, cfg: dict, gorev: dict | None = None) -> dict:
    """Kural tabanlı denetim. Dosyaları okur (yalnız metin; hiçbir şey çalıştırmaz). gorev verilirse görev tanımı da
    modele giden metinler arasında listelenir ve taranır."""
    hatalar: list[str] = []
    uyarilar: list[str] = []
    dosyalar: dict[str, str | None] = {}
    icerikler: dict[str, str] = {}
    for b in plan["bolumler"]:
        toplam = 0
        for y in b["dosyalar"]:
            try:
                metin = depo.oku(kok, y)
            except depo.DepoHatasi as e:
                hatalar.append(f"{b['id']}: {e}")
                continue
            dosyalar[y] = depo.ozet(metin)
            if metin is None:
                uyarilar.append(_(f"{b['id']}: {y} henüz yok; işçi yeni dosya olarak yazacak.",
                                  f"{b['id']}: {y} does not exist yet; the worker will create it."))
            else:
                icerikler[y] = metin
                toplam += len(metin.encode("utf-8"))
        if toplam > MAX_ISTEM:
            hatalar.append(_(f"{b['id']}: dosyalar bir işçiye göndermek için çok büyük ({toplam} bayt; sınır {MAX_ISTEM}). "
                             "Bölümü ikiye ayırın.",
                             f"{b['id']}: the files are too large for one worker ({toplam} bytes; limit {MAX_ISTEM}). "
                             "Split the section."))
    olcutsuz = [b["id"] for b in plan["bolumler"] if not b.get("olcut")]
    if olcutsuz:
        uyarilar.append(_(f"Bitiş ölçütü yok ({', '.join(olcutsuz)}): bölümün ne olunca bitti sayılacağını kısaca "
                          "yazın (olcut); yoksa danışman bölümün tamamlanıp tamamlanmadığını söyleyemez.",
                          f"No completion criterion ({', '.join(olcutsuz)}): say briefly when the section counts as "
                          "done (olcut); without it the advisor cannot say whether it is complete."))
    if len(plan["bolumler"]) > UYARI_BOLUM:
        uyarilar.append(_(f"{len(plan['bolumler'])} bölüm: her biri ayrı model çağrısı; maliyet ve süre artar.",
                          f"{len(plan['bolumler'])} sections: each is a separate model call; cost and time grow."))
    roller_ = roller(plan)
    c.arac_yollarini_hazirla(cfg, {r["arac"] for _e, r in roller_ if r["arac"] in c.ADAPTERS})
    for etiket, r in roller_:
        sinif = c.ADAPTERS.get(r["arac"])
        if sinif is None:
            continue
        if not r.get("model"):
            uyarilar.append(_(f"{etiket}: model seçilmedi; aracın varsayılan modeli kullanılır.",
                              f"{etiket}: no model chosen; the tool's default model is used."))
        if sinif.info.bin_name is not None and not (cfg.get("bins") or {}).get(r["arac"]):
            hatalar.append(_(f"{etiket}: {sinif.info.brand} bulunamadı (PATH'te yok, config.yaml → bins.{r['arac']} tanımlı değil).",
                             f"{etiket}: {sinif.info.brand} not found (not on PATH, config.yaml → bins.{r['arac']} not set)."))
    danisman = plan["ekip"].get("danisman")
    isci_araclari = {r["arac"] for r in plan["ekip"]["isciler"]}
    if danisman is None:
        uyarilar.append(_("Danışman yok: yamayı ikinci bir model incelemeyecek; risk notu çıkmaz.",
                          "No advisor: no second model reviews the patch; there will be no risk notes."))
    elif danisman["arac"] in isci_araclari:
        uyarilar.append(_(f"Danışman işçilerle aynı sağlayıcıdan ({danisman['arac']}); başka bir sağlayıcı aynı hataya "
                          "daha az düşer.",
                          f"The advisor uses the same provider as a worker ({danisman['arac']}); another provider is "
                          "less likely to share its blind spots."))
    if not plan.get("test_onerisi"):
        uyarilar.append(_("Test önerisi yok: yamayı uygulamadan önce hangi testle deneyeceğinizi belirleyin. "
                          "Panel testleri çalıştırmaz.",
                          "No test suggestion: decide which test you will run before applying the patch. "
                          "The panel does not run tests."))
    for y in dosyalar:
        if pathlib.PurePosixPath(y).parts[0] in (".github", ".gitlab", ".circleci") or \
                pathlib.PurePosixPath(y).name in ("Makefile", "setup.py", "pyproject.toml", "package.json", "conftest.py"):
            uyarilar.append(_(f"{y} derleme ya da test sırasında kod çalıştırır; yamasını uygulamadan önce okuyun.",
                              f"{y} runs code during builds or tests; read its patch before applying it."))
    alicilar = []
    for etiket, r in roller_:
        alicilar.append({"rol": etiket, "arac": r["arac"], "model": r.get("model"), "veri": veri_notu(r["arac"], cfg)})
    serbest = girdiler(gorev, plan)
    metinler = {y: m for y, m in icerikler.items()}
    for g in serbest:
        metinler[g["ad"]] = g["metin"]
    return {"hatalar": hatalar, "uyarilar": uyarilar, "dosyalar": dosyalar, "alicilar": alicilar,
            "girdiler": serbest, "veri": c.veri_taramasi(metinler, cfg), "gorunmez": c.gorunmez.tara(metinler),
            "tahmini_cagri": tahmini_cagri(plan)}


def gorunmez_ekrani(bulgular: list[dict] | None) -> list[str]:
    """Onay ekranlarındaki görünmez karakter uyarısı (bulgu yoksa boş)."""
    if not bulgular:
        return []
    return ["", c.gorunmez.baslik()] + [f"  {x}" for x in c.gorunmez.satirlar(bulgular)] + [
        f"  {c.gorunmez.aciklama()}", _("  Onaylarsanız metin bu karakterlerle birlikte, olduğu gibi gönderilir.",
                                        "  If you approve, the text is sent as it is, with these characters.")]


def ekran(gorev: dict, plan: dict, denetim: dict) -> str:
    """Kapı 1'de gösterilen metin (Türkçe ya da İngilizce, çağıranın diline göre)."""
    s = [_(f"Görev: {gorev.get('baslik')}", f"Task: {gorev.get('baslik')}"),
         _(f"Depo: {gorev.get('depo')}  (başlangıç: {(gorev.get('head') or 'commit yok')[:12]})",
           f"Repository: {gorev.get('depo')}  (base: {(gorev.get('head') or 'no commit')[:12]})"),
         _(f"Kurma yolu: {plan['yol']}", f"Set up by path: {plan['yol']}"), "",
         _("Bölümler:", "Sections:")]
    for b in plan["bolumler"]:
        r = isci(plan, b["id"])
        s.append(f"  {b['id']} · {b['baslik']} → {r['arac']}{' / ' + r['model'] if r.get('model') else ''}")
        s.append(_(f"     dosyalar: {', '.join(b['dosyalar'])}", f"     files: {', '.join(b['dosyalar'])}"))
        s.append(_(f"     bu olunca bitti: {b.get('olcut') or '(yazılmadı)'}",
                   f"     done when: {b.get('olcut') or '(not given)'}"))
        for risk in b["riskler"]:
            s.append(_(f"     risk: {risk}", f"     risk: {risk}"))
    s.append(_("  (Bir bölümü ya da ölçütünü değiştirmek isterseniz onaylamayın; planı düzeltip yeniden verin.)",
               "  (To change a section or its criterion, do not approve; edit the plan and submit it again.)"))
    s += ["", _("Kim ne alır:", "Who receives what:")]
    for a in denetim["alicilar"]:
        s.append(f"  {a['rol']}: {a['arac']}{' / ' + a['model'] if a.get('model') else ''}. {a['veri']}")
    if denetim.get("girdiler"):
        s += ["", _("Modellere giden metinler (dosya içeriklerine ek olarak; olduğu gibi gönderilir):",
                    "Texts sent to the models (besides the file contents; sent as shown):")]
        for g in denetim["girdiler"]:
            s.append(f"  [{g['ad']} → {', '.join(g['alicilar'])}]")
            s += [f"    {satir}" for satir in g["metin"].splitlines()]
    t = denetim["tahmini_cagri"]
    s.append(_(f"Tahmini model çağrısı: {t['en_az']} (yinelemelerle en çok {t['en_cok']}).",
               f"Estimated model calls: {t['en_az']} (at most {t['en_cok']} with retries)."))
    if plan.get("riskler") or denetim["uyarilar"]:
        s += ["", _("Riskler ve uyarılar:", "Risks and warnings:")]
        s += [f"  - {x}" for x in plan.get("riskler") or []]
        s += [f"  - {x}" for x in denetim["uyarilar"]]
    s += gorunmez_ekrani(denetim.get("gorunmez"))
    if denetim["veri"]:
        s += ["", _("VERİ KORUMA: aşağıdaki satırlar korunan veri olabilir; onaylarsanız gönderilir:",
                    "DATA GUARD: these lines may be protected data; if you approve they are sent:")]
        for v in denetim["veri"]:
            for no, satir in (v["desen"] + v["tablo"])[:5]:
                s.append(f"  {v['ad']}:{no}: {satir}")
    if plan.get("test_onerisi"):
        s += ["", _(f"Test önerisi (panel çalıştırmaz): {plan['test_onerisi']}",
                    f"Suggested test (the panel does not run it): {plan['test_onerisi']}")]
    s += ["", _("Panel kod ya da test çalıştırmaz, commit ve push yapmaz.",
                "The panel runs no code or tests and makes no commit or push.")]
    return "\n".join(s)
