"""Ayarlar API'si: rolleri, modelleri ve dili tarayıcıdan düzenleme (görev 014).

Kullanıcı yapılandırmasının yalnızca rol ve genel anahtarları değişir; diğer anahtarlar korunur. Yazmadan önce
yedek alınır ve dosya atomik yazılır; doğrulamanın son adımı her rol için gerçek bir adaptör kurmaktır.
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import threading
import time

import yaml

from .. import config
from ..adapters import ADAPTERS, catalog, make_adapter
from ..gorevler import GOREVLER, gecerli, gorev_adi
from ..dil import _
from .hatalar import HataTuru, HizmetHatasi

DEGER = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._/-]{0,199}$")     # baştaki '-' yok: CLI bayrağı gibi okunamaz
KIMLIK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,59}$")
ROL_ANAHTARLARI = ("reviewers", "editor", "reviser", "holdout")
GENEL = ("max_rounds", "min_reviewers", "gate", "keep_awake")
_model_onbellek: dict[tuple, list | None] = {}
_kilit = threading.Lock()            # model önbelleği
_kayit_kilidi = threading.Lock()     # aynı anda tek ayar kaydı (okuma-yedek-yazma-yeniden yükleme)


def _hata(mesaj_tr: str, mesaj_en: str, alan: str):
    raise HizmetHatasi(HataTuru.ISLENEMEZ, _(mesaj_tr, mesaj_en), alan=alan)


def _kurulu(info, bins: dict) -> str | None:
    if info.name == "sahte":
        return "sahte"
    if info.yerlesik:
        return "yerlesik" if ADAPTERS[info.name].kurulu_mu() else None
    yol = bins.get(info.name) if info.name in bins else info.bin_name
    if not isinstance(yol, str) or not yol:
        return None
    bulunan = shutil.which(os.path.expanduser(yol))      # tam yol ya da PATH'teki komut; dizin/izinsiz dosya değil
    return bulunan if bulunan and pathlib.Path(bulunan).is_file() else None


def _bilinen_modeller() -> dict:
    try:
        veri = yaml.safe_load((config.DATA_DIR / "bilinen-modeller.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return veri if isinstance(veri, dict) else {}


def _model_eforu(adaptor: str, model: str) -> str | None:
    """Modelin adına gömülü efor (yalnızca agy: gemini-4-neon-high → high)."""
    if adaptor != "agy":
        return None
    from ..adapters.agy import model_effort
    return model_effort(model)


def model_listesi(cls, yol: str | None, onerilen: dict | None, cfg: dict | None = None) -> tuple[list, str]:
    """[[ad, açıklama, efor|None], ...] ve kaynak ("cli" | "paket"). Önerilen model listede yoksa başa eklenir."""
    ad = cls.info.name
    cli = _api_modelleri(cls, cfg or {}) if cls.info.yerlesik else _modeller(cls, yol)
    if cli:
        liste, kaynak = [[m[0], m[1] if len(m) > 1 else m[0]] for m in cli], "cli"
    else:
        ham = _bilinen_modeller().get(ad) or []
        liste = [[str(m[0]), str(m[1]) if len(m) > 1 else str(m[0])] for m in ham
                 if isinstance(m, (list, tuple)) and m and DEGER.fullmatch(str(m[0]))]
        kaynak = "paket"
    oneri = (onerilen or {}).get("model")
    if oneri and oneri not in [m[0] for m in liste]:
        liste.insert(0, [oneri, oneri])
    return [[m, aciklama, _model_eforu(ad, m)] for m, aciklama in liste], kaynak


_api_onbellek: dict = {}
API_BASARI_SURESI, API_HATA_SURESI, API_TOPLAM_SURE = 600, 60, 8


def _api_modelleri(cls, cfg: dict) -> list | None:
    """Yerleşik (API) adaptörlerin model listesi; sonuç süreli önbellekte (başarı 10 dk, başarısızlık 1 dk) tutulur,
    böylece Ayarlar her açılışta ağ isteği beklemez."""
    getir = getattr(cls, "list_models_cfg", None)
    if getir is None:
        return None
    bolum = cfg.get(cls.info.name) if isinstance(cfg.get(cls.info.name), dict) else {}
    anahtar = (cls.info.name, str(bolum.get("base_url")), str(bolum.get("api_key_env")))
    simdi = time.monotonic()
    with _kilit:
        kayit = _api_onbellek.get(anahtar)
        if kayit and simdi - kayit[0] < (API_BASARI_SURESI if kayit[1] else API_HATA_SURESI):
            return kayit[1]
    sonuc: list = []

    def _getir():
        try:
            sonuc.append([list(m) for m in (getir(cfg) or [])] or None)
        except Exception:
            sonuc.append(None)

    is_parcacigi = threading.Thread(target=_getir, daemon=True)
    is_parcacigi.start()
    is_parcacigi.join(API_TOPLAM_SURE)            # yavaş sunucu Ayarlar'ı toplam süreden uzun bekletmesin
    liste = sonuc[0] if sonuc else None
    with _kilit:
        _api_onbellek[anahtar] = (time.monotonic(), liste)
    return liste


def _modeller(cls, yol: str | None) -> list | None:
    if not yol or not getattr(cls.info, "models_args", None):
        return None
    anahtar = (cls.info.name, yol)
    with _kilit:
        if anahtar in _model_onbellek:
            return _model_onbellek[anahtar]
    try:                                    # alt süreç kilit dışında: diğer istekler beklemez
        liste = [list(m) for m in (cls.list_models(yol) or [])] or None
    except Exception:                       # alınamazsa serbest metne düşülür; geçici hata önbelleğe yazılmaz
        return None
    with _kilit:
        _model_onbellek[anahtar] = liste
    return liste


def _rol_disari(e: dict | None, holdout: bool = False) -> dict | None:
    if not isinstance(e, dict) or not e.get("adapter"):
        return None
    info = getattr(ADAPTERS.get(e.get("adapter")), "info", None)
    anahtar = info.effort_key if info else "effort"
    r = {"adapter": e.get("adapter"), "model": e.get("model"),
         "effort": e.get(anahtar) or e.get("effort") or e.get("reasoning_effort")}
    if holdout:
        r["enabled"] = bool(e.get("enabled"))
    return r


def hedef_yol(uyg) -> pathlib.Path:
    """GET'in gösterdiği ve PUT'un yazdığı yol aynıdır."""
    return pathlib.Path(uyg.cfg.get("_config_path") or uyg.config_yolu or config.DEFAULT_CONFIG).expanduser()


def ayarlar_bilgisi(cfg: dict, uyg=None) -> dict:
    bins = cfg.get("bins") or {}
    onerilen = config.recommended_models()
    adaptorler = []
    for info in catalog():
        cls = ADAPTERS[info.name]
        yol = _kurulu(info, bins)
        liste, kaynak = model_listesi(cls, yol, onerilen.get(info.name), cfg)
        adaptorler.append({
            "ad": info.name, "marka": info.brand, "kurulu": yol is not None, "eforlar": list(info.efforts or info.effort_choices),
            "efor_anahtari": info.effort_key, "yasak_eforlar": sorted(info.forbidden_efforts),
            "revizor_olabilir": info.can_edit, "modeller": liste, "model_listesi_kaynagi": kaynak,
            "onerilen": onerilen.get(info.name), "veri_notu": info.note(ek=config.ek_env(cfg, info.name)),
            "anahtar": info.anahtarlar(config.ek_env(cfg, info.name))[0], "kurulum": info.install_url,
            "uc_nokta": cls.configured_endpoint(cfg),
            "efor_var": not info.yerlesik, "yerel": info.yerlesik,
            "model_listesi_notu": cls.model_list_note(cfg) if info.yerlesik and kaynak != "cli" else None,
            "yapilandirma": cls.config_status(cfg)})
    hakemler = []
    for r in cfg.get("reviewers") or []:
        d = _rol_disari(r)
        if d:
            hakemler.append({"id": r.get("id"), **d, "enabled": r.get("enabled", True) is not False,
                             "gorev": r.get("gorev") or ""})
    return {"yol": str(hedef_yol(uyg)) if uyg is not None else (cfg.get("_config_path") or str(config.DEFAULT_CONFIG)),
            "adaptorler": adaptorler,
            "hakem_gorevleri": [{"ad": "", "etiket": gorev_adi(None)},
                                *({"ad": g, "etiket": gorev_adi(g)} for g in GOREVLER)],
            "ayarlar": {"reviewers": hakemler, "editor": _rol_disari(cfg.get("editor")),
                        "reviser": _rol_disari(cfg.get("reviser")),
                        "holdout": _rol_disari(cfg.get("holdout"), holdout=True),
                        "max_rounds": cfg.get("max_rounds"), "min_reviewers": cfg.get("min_reviewers"),
                        "gate": cfg.get("gate"), "keep_awake": cfg.get("keep_awake", True) is not False}}


def _rol(gelen, alan: str, bins: dict, *, revizor=False, holdout=False) -> dict:
    if not isinstance(gelen, dict):
        _hata("rol nesne olmalı", "role must be an object", alan)
    ad = gelen.get("adapter")
    if ad in (None, ""):
        _hata("bir araç seçin", "select an adapter", f"{alan}.adapter")
    if ad not in ADAPTERS:
        _hata("bilinmeyen araç", "unknown adapter", f"{alan}.adapter")
    info = ADAPTERS[ad].info
    if "enabled" in gelen and not isinstance(gelen["enabled"], bool):
        _hata("enabled true ya da false olmali", "enabled must be true or false", f"{alan}.enabled")
    kapali_holdout = holdout and gelen.get("enabled") is not True
    if _kurulu(info, bins) is None and not kapali_holdout:   # kapalı son sınav hakemi kurulu olmasa da saklanabilir
        _hata(f"{info.brand} kurulu değil", f"{info.brand} is not installed", f"{alan}.adapter")
    if revizor and not info.can_edit:
        _hata(f"{info.brand} düzeltici olamaz", f"{info.brand} cannot be the reviser", f"{alan}.adapter")
    sonuc = {"adapter": ad}
    for anahtar in ("model", "effort"):
        v = gelen.get(anahtar)
        if v in (None, ""):
            continue
        if not isinstance(v, str) or not DEGER.fullmatch(v):
            _hata(f"geçersiz {anahtar}", f"invalid {anahtar}", f"{alan}.{anahtar}")
    model, efor = gelen.get("model") or None, gelen.get("effort") or None
    if efor is not None:
        efor = efor.lower()
        if efor in info.forbidden_efforts:
            _hata(f"bu çaba düzeyi kullanılamaz: {efor}", f"effort not allowed: {efor}", f"{alan}.effort")
        if info.efforts and efor not in info.efforts:
            _hata(f"çaba düzeyi {', '.join(info.efforts)} olmalı", f"effort must be one of {', '.join(info.efforts)}",
                  f"{alan}.effort")
    if model:
        sonuc["model"] = model
    if efor:
        sonuc[info.effort_key] = efor
    if revizor:
        sonuc["edit"] = True
    if holdout:
        sonuc["enabled"] = gelen.get("enabled") is True
    return sonuc


def _dogrula(gelen: dict, cfg: dict) -> dict:
    if not isinstance(gelen, dict):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("geçersiz gövde", "invalid body"))
    bins = cfg.get("bins") or {}
    hakemler = gelen.get("reviewers")
    if not isinstance(hakemler, list) or not hakemler:
        _hata("en az bir hakem gerekli", "at least one reviewer is required", "reviewers")
    yeni_hakemler, kimlikler = [], set()
    for i, h in enumerate(hakemler):
        alan = f"reviewers.{i}"
        if not isinstance(h, dict):
            _hata("hakem nesne olmalı", "reviewer must be an object", alan)
        kimlik = h.get("id")
        if not isinstance(kimlik, str) or not KIMLIK.fullmatch(kimlik) or kimlik in (".", ".."):
            _hata("geçersiz hakem kimliği", "invalid reviewer id", f"{alan}.id")
        if kimlik in kimlikler:
            _hata("hakem kimliği tekrarlanıyor", "duplicate reviewer id", f"{alan}.id")
        kimlikler.add(kimlik)
        gorev = h.get("gorev") or None
        if not gecerli(gorev):
            _hata("bilinmeyen hakem görevi", "unknown reviewer task", f"{alan}.gorev")
        yeni_hakemler.append({"id": kimlik, **_rol(h, alan, bins), "enabled": h.get("enabled") is not False,
                              **({"gorev": gorev} if gorev else {})})
    etkin = sum(1 for h in yeni_hakemler if h["enabled"])
    if not etkin:
        _hata("en az bir etkin hakem gerekli", "at least one enabled reviewer is required", "reviewers")
    # Editör ve revizör boş bırakılabilir (yarım kurulum kaydedilebilir; çalışma başlatmak için ikisi de gerekir).
    sonuc = {"reviewers": yeni_hakemler,
             "editor": None if gelen.get("editor") is None else _rol(gelen.get("editor"), "editor", bins),
             "reviser": None if gelen.get("reviser") is None else _rol(gelen.get("reviser"), "reviser", bins,
                                                                      revizor=True),
             "holdout": None if gelen.get("holdout") is None else _rol(gelen.get("holdout"), "holdout", bins,
                                                                      holdout=True)}
    mr, mn = gelen.get("max_rounds"), gelen.get("min_reviewers")
    if not isinstance(mr, int) or isinstance(mr, bool) or not 1 <= mr <= 20:
        _hata("max_rounds 1-20 arasında olmalı", "max_rounds must be 1-20", "max_rounds")
    if not isinstance(mn, int) or isinstance(mn, bool) or not 1 <= mn <= etkin:
        _hata(f"min_reviewers 1-{etkin} arasında olmalı", f"min_reviewers must be 1-{etkin}", "min_reviewers")
    if gelen.get("gate") not in ("manual", "auto"):
        _hata("geçersiz karar adımı modu", "invalid gate mode", "gate")
    if gelen.get("keep_awake") is None:          # eski sayfa alanı göndermediyse varsayılan: açık
        gelen = {**gelen, "keep_awake": True}
    if not isinstance(gelen.get("keep_awake"), bool):
        _hata("uyku ayarı açık ya da kapalı olmalı", "the sleep setting must be on or off", "keep_awake")
    sonuc.update({k: gelen.get(k) for k in GENEL})
    # Son adım: her rol için gerçek adaptör kurulabilmeli (efor/model kuralları adaptörün kendisinde de denetlenir).
    deneme = dict(cfg, **{k: v for k, v in sonuc.items() if k in ROL_ANAHTARLARI})
    # Yapılandırma yüklenirken yalnızca o an kullanılan CLI'ların yolu çözülür; Ayarlar'da yeni seçilen (ör. editör
    # olarak Kimi) bir CLI'ın yolu da burada bulunur, yoksa kurulu olduğu halde "bulunamadi" denirdi.
    deneme["bins"] = dict(bins)
    for info in catalog():
        if info.name not in deneme["bins"] and info.bin_name and _kurulu(info, bins):
            deneme["bins"][info.name] = _kurulu(info, bins)
    roller = [*((f"reviewers.{i}", h) for i, h in enumerate(yeni_hakemler)),
              *((k, sonuc[k]) for k in ("editor", "reviser", "holdout") if sonuc[k])]
    for alan, e in roller:
        if alan == "holdout" and e.get("enabled") is not True and _kurulu(ADAPTERS[e["adapter"]].info, bins) is None:
            continue
        try:
            make_adapter(e, deneme)
        except (ValueError, KeyError) as ex:
            print(f"theaipanel ui: ayar doğrulama ({alan}): {ex}")      # ayrıntı yalnızca terminale
            _hata(f"bu rol bu ayarlarla kurulamadı: {ex}", f"this role cannot be set up with these settings: {ex}", alan)
    return sonuc


def _yaz(yol: pathlib.Path, icerik: bytes, *, uzerine: bool) -> None:
    """0600 izinli geçici dosyaya yazılır, sonra atomik yerine konur (izin penceresi yok)."""
    from ..fs import atomik_yaz
    atomik_yaz(yol, icerik, izin=0o600, uzerine=uzerine)


def ayarlari_kaydet(govde: dict, uyg) -> dict:
    with _kayit_kilidi:
        return _ayarlari_kaydet(govde, uyg)


def _ayarlari_kaydet(govde: dict, uyg) -> dict:
    yeni = _dogrula((govde or {}).get("ayarlar"), uyg.cfg)
    hedef = hedef_yol(uyg)
    if hedef.is_symlink():
        raise HizmetHatasi(HataTuru.CAKISMA, _("yapılandırma dosyası sembolik bağ; elle düzenleyin",
                               "the configuration file is a symlink; edit it by hand"))
    eski_bayt = hedef.read_bytes() if hedef.is_file() else None
    try:
        eski = (yaml.safe_load(eski_bayt) if eski_bayt else None) or {}
    except yaml.YAMLError:
        raise HizmetHatasi(HataTuru.CAKISMA, _("yapılandırma dosyası bozuk; elle düzeltin", "the configuration file is broken; fix it by hand")) \
            from None
    if not isinstance(eski, dict):
        raise HizmetHatasi(HataTuru.CAKISMA, _("yapılandırma dosyası bozuk; elle düzeltin", "the configuration file is broken; fix it by hand"))
    onceki_degerler = {k: eski.get(k) for k in ROL_ANAHTARLARI + GENEL}
    for k in ROL_ANAHTARLARI + GENEL:
        if yeni.get(k) is None:
            eski.pop(k, None)
        else:
            eski[k] = yeni[k]
    baslik = _(f"# The AI Panel yapılandırması (web arayüzünden kaydedildi; önceki sürüm: {hedef.name}.bak).\n",
               f"# The AI Panel configuration (saved from the web interface; previous version: {hedef.name}.bak).\n")
    icerik = (baslik + yaml.safe_dump(eski, allow_unicode=True, sort_keys=False)).encode("utf-8")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if eski_bayt is not None:
        _yaz(hedef.with_name(hedef.name + ".bak"), eski_bayt, uzerine=True)
    _yaz(hedef, icerik, uzerine=eski_bayt is not None)
    try:
        uyg.yapilandirmayi_yenile(hedef)
    except Exception as e:                       # yeni dosya yüklenemiyorsa eskisine dön
        if eski_bayt is not None:
            _yaz(hedef, eski_bayt, uzerine=True)
        print(f"theaipanel ui: yeni yapılandırma yüklenemedi: {e}")
        raise HizmetHatasi(HataTuru.CAKISMA, _("yeni yapılandırma yüklenemedi; önceki sürüm geri yüklendi",
                               "the new configuration could not be loaded; the previous version was restored")) from None
    from .. import gunluk
    with gunluk.kaynak("arayuz"):
        gunluk.ekle(hedef.parent, "ayarlar_kaydedildi", dosya=gunluk.AYAR_DOSYASI, yapilandirma=hedef.name,
                    degisen=[k for k in (*ROL_ANAHTARLARI, *GENEL) if onceki_degerler.get(k) != eski.get(k)])
    print(_(f"Ayarlar kaydedildi: {hedef}" + (f" (yedek: {hedef.name}.bak)" if eski_bayt is not None else ""),
            f"Settings saved: {hedef}" + (f" (backup: {hedef.name}.bak)" if eski_bayt is not None else "")))
    return ayarlar_bilgisi(uyg.cfg, uyg)


# --- çalışmaya özel ayarlar --------------------------------------------------------------------------
def calisma_ayarlarini_dogrula(gelen, cfg: dict) -> dict:
    """Yeni çalışma ya da çalışmanın Ayarlar sayfası için: doğrulanmış ayarlar (CALISMA_ANAHTARLARI)."""
    sonuc = _dogrula(gelen, cfg)
    return {k: sonuc.get(k) for k in config.CALISMA_ANAHTARLARI}


def varsayilan_ayarlar(cfg: dict) -> tuple[dict, dict]:
    """Yeni çalışmanın Ayarlar adımı için başlangıç: en son oluşturulan çalışmanın ayarları, yoksa genel
    yapılandırma. (birleşik cfg, kaynak bilgisi) döndürür."""
    from .. import round as rnd
    from ..arsiv import COP_ADI
    kok = pathlib.Path(rnd.runs_dir())
    adaylar = []
    if kok.is_dir():
        for d in kok.iterdir():
            yol = d / config.CALISMA_AYARI
            if d.name != COP_ADI and not d.is_symlink() and d.is_dir() and yol.is_file() and not yol.is_symlink():
                adaylar.append((yol.stat().st_mtime, d))
    for _zaman, d in sorted(adaylar, reverse=True):
        try:
            kendi = config.calisma_ayarlari(d)
        except config.CalismaAyariBozuk:
            continue                      # bozuk dosya başlangıç önerisi olamaz; bir öncekine bakılır
        if kendi:
            return config.work_config(cfg, d), {"kaynak": "son_calisma", "calisma": d.name}
    return cfg, {"kaynak": "genel", "yol": cfg.get("_config_path") or str(config.DEFAULT_CONFIG)}


def yeni_calisma_ayarlari(cfg: dict) -> dict:
    birlesik, kaynak = varsayilan_ayarlar(cfg)
    return {**ayarlar_bilgisi(birlesik), **kaynak}


_KAYIT_ALANLARI = ("gate", "max_rounds")     # başlamış çalışmada geçerli değerleri run.json'da


def _calisma_kaydi(run_dir: pathlib.Path) -> dict:
    from .. import round as rnd
    try:
        return rnd.load_run(run_dir) if (run_dir / "run.json").is_file() else {}
    except (OSError, ValueError):
        return {}


def _ayar_surumu(run_dir: pathlib.Path) -> str:
    """Sayfanın gördüğü ayarların sürümü: ayarlar.yaml ve çalışma kaydındaki karar modu ile tur sınırı."""
    import hashlib
    import json
    yol = run_dir / config.CALISMA_AYARI
    ham = yol.read_bytes() if yol.is_file() and not yol.is_symlink() else b""
    meta = _calisma_kaydi(run_dir)
    kayit = json.dumps({k: meta.get(k) for k in _KAYIT_ALANLARI}, sort_keys=True).encode()
    return hashlib.sha256(ham + b"\0" + kayit).hexdigest()


def calisma_ayarlari_bilgisi(ad: str, cfg: dict, isler) -> dict:
    """Çalışmanın ayarları. Başlamış çalışmada karar modu ve tur sınırının geçerli değeri çalışma kaydındadır
    (run.json): sayfa onu gösterir; ayarlar.yaml farklıysa "celiski" alanı farkı söyler."""
    from .calismalar import calisma_yolu, kilitli_mi
    run_dir = calisma_yolu(ad)
    # Gösterilen ayarlar ile sürüm aynı içerikten olmalı: sürüm okumadan önce ve sonra alınır; arada başka bir sekme
    # kaydettiyse yeniden okunur. Yoksa eski ayarlar yeni sürümle gösterilir ve sonraki kayıt araya gireni ezer.
    for _deneme in range(5):
        surum = _ayar_surumu(run_dir)
        birlesik = config.work_config(cfg, run_dir)
        meta = _calisma_kaydi(run_dir)
        if _ayar_surumu(run_dir) == surum:
            break
    else:
        raise HizmetHatasi(HataTuru.CAKISMA, _("ayarlar okunurken sürekli değişiyor; sayfayı yenileyin",
                                               "the settings keep changing while being read; reload the page"),
                           kod="degisti")
    celiski = []
    if meta:
        for k in _KAYIT_ALANLARI:
            if k in meta and birlesik.get(k) != meta.get(k):
                celiski.append({"alan": k, "ayar_dosyasi": birlesik.get(k), "calisma_kaydi": meta.get(k)})
        birlesik = {**birlesik, **{k: meta[k] for k in _KAYIT_ALANLARI if k in meta}}
    kilitli = isler.calisiyor_mu(ad) or kilitli_mi(run_dir)
    return {**ayarlar_bilgisi(birlesik), "yol": str(run_dir / config.CALISMA_AYARI),
            "kendi_ayari": config.calisma_ayarlari(run_dir) is not None, "kilitli": kilitli,
            "celiski": celiski, "surum": surum}


def calisma_ayarlarini_kaydet(ad: str, govde: dict, cfg: dict, isler) -> dict:
    """Yalnızca bu çalışmanın ayarları değişir. İş sürerken reddedilir (409); kaydetme çalışma kilidi altında."""
    from .. import gunluk
    from ..kilit import Kilitli, calisma_kilidi
    from .. import round as rnd
    from .calismalar import calisma_yolu
    run_dir = calisma_yolu(ad)
    if isler.calisiyor_mu(ad):
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor; ayarlar iş bitince değiştirilebilir",
                               "the work is running; you can change its settings when it stops"), kod="calisiyor")
    yeni = calisma_ayarlarini_dogrula((govde or {}).get("ayarlar"), cfg)
    beklenen = (govde or {}).get("surum")
    eski_sayfa = _("Bu çalışmanın ayarları siz bu sayfadayken değişti; kaydedilmedi. Sayfayı yenileyip yeniden deneyin.",
                   "This work's settings changed while you were on this page; not saved. Reload the page and try "
                   "again.")
    # Sayfanın gördüğü sürüm zorunlu: sürümsüz bir kayıt, başka bir sekmenin (ya da MCP'nin) kaydını görmeden ezerdi.
    if not isinstance(beklenen, str):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("sayfanın gördüğü ayar sürümü eksik; sayfayı yenileyin",
                                                      "the page's settings version is missing; reload the page"),
                           kod="surum_eksik")
    if beklenen != _ayar_surumu(run_dir):
        raise HizmetHatasi(HataTuru.CAKISMA, eski_sayfa, kod="degisti")
    try:
        with calisma_kilidi(run_dir):
            if beklenen != _ayar_surumu(run_dir):
                raise HizmetHatasi(HataTuru.CAKISMA, eski_sayfa, kod="degisti")
            eski = config.calisma_ayarlari(run_dir) or {k: cfg.get(k) for k in config.CALISMA_ANAHTARLARI}
            config.calisma_ayarlarini_yaz(run_dir, yeni)
            meta_yolu = run_dir / "run.json"
            if meta_yolu.is_file():           # tur sayısı ve kapı modu çalışma kaydında da tutulur
                meta = rnd.load_run(run_dir)
                meta["max_rounds"], meta["gate"] = max(yeni["max_rounds"], 1), yeni["gate"]
                from ..jsonx import write_json
                write_json(meta_yolu, meta)
            degisen = [k for k in config.CALISMA_ANAHTARLARI if eski.get(k) != yeni.get(k)]
            if degisen:
                with gunluk.kaynak("arayuz"):
                    gunluk.ekle(run_dir, "ayarlar_degisti", degisen=degisen)
    except Kilitli:
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor; ayarlar iş bitince değiştirilebilir",
                               "the work is running; you can change its settings when it stops"), kod="calisiyor") \
            from None
    return calisma_ayarlari_bilgisi(ad, cfg, isler)
