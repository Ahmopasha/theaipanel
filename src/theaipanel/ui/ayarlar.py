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
from ..adapters.base import endpoint_host
from ..dil import _
from .api import ApiHatasi

DEGER = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._/-]{0,199}$")     # baştaki '-' yok: CLI bayrağı gibi okunamaz
KIMLIK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,59}$")
ROL_ANAHTARLARI = ("reviewers", "editor", "reviser", "holdout")
GENEL = ("max_rounds", "min_reviewers", "gate", "report_language", "ui_language", "keep_awake")
_model_onbellek: dict[tuple, list | None] = {}
_kilit = threading.Lock()            # model önbelleği
_kayit_kilidi = threading.Lock()     # aynı anda tek ayar kaydı (okuma-yedek-yazma-yeniden yükleme)


def _hata(mesaj_tr: str, mesaj_en: str, alan: str):
    raise ApiHatasi(422, _(mesaj_tr, mesaj_en), alan=alan)


def _kurulu(info, bins: dict) -> str | None:
    if info.name == "sahte":
        return "sahte"
    if info.yerlesik:
        return "yerlesik"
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
            "onerilen": onerilen.get(info.name), "veri_notu": info.note(), "kurulum": info.install_url,
            "uc_nokta": cls.configured_endpoint(cfg),
            "efor_var": not info.yerlesik,
            "model_listesi_notu": cls.model_list_note(cfg) if info.yerlesik and kaynak != "cli" else None,
            "yapilandirma": cls.config_status(cfg)})
    hakemler = []
    for r in cfg.get("reviewers") or []:
        d = _rol_disari(r)
        if d:
            hakemler.append({"id": r.get("id"), **d, "enabled": r.get("enabled", True) is not False})
    return {"yol": str(hedef_yol(uyg)) if uyg is not None else (cfg.get("_config_path") or str(config.DEFAULT_CONFIG)),
            "adaptorler": adaptorler,
            "ayarlar": {"reviewers": hakemler, "editor": _rol_disari(cfg.get("editor")),
                        "reviser": _rol_disari(cfg.get("reviser")),
                        "holdout": _rol_disari(cfg.get("holdout"), holdout=True),
                        "max_rounds": cfg.get("max_rounds"), "min_reviewers": cfg.get("min_reviewers"),
                        "gate": cfg.get("gate"), "report_language": cfg.get("report_language"),
                        "ui_language": cfg.get("ui_language"), "keep_awake": cfg.get("keep_awake", True) is not False,
                        "evren": _evren_disari(cfg)}}


def _evren_disari(cfg: dict) -> dict:
    """EVREN bölümü: adres ve anahtar DEĞİŞKENİNİN ADI. Anahtarın değeri asla okunmaz/gönderilmez."""
    from ..adapters.evren import _ayarlar, _guvenli_adres, degisken_adi_gecerli
    adres, degisken = _ayarlar(cfg)
    # Geçersiz değerler geri gösterilmez (adreste kullanıcı bilgisi, değişken alanında anahtarın kendisi olabilir);
    # sorun listesi neyin yanlış olduğunu söyler.
    return {"base_url": adres if adres and _guvenli_adres(adres) else "",
            "api_key_env": degisken if degisken_adi_gecerli(degisken) else ""}


def _evren(gelen) -> dict | None:
    """None: istemci göndermedi (dosyadaki değer korunur)."""
    from ..adapters.evren import VARSAYILAN_ADRES, VARSAYILAN_ANAHTAR_DEGISKENI, _DEGISKEN_ADI, _guvenli_adres
    if gelen is None:
        return None
    if not isinstance(gelen, dict):
        _hata("evren nesne olmali", "evren must be an object", "evren")
    adres = gelen.get("base_url")
    if adres in (None, ""):
        adres = VARSAYILAN_ADRES                       # boş: EVREN'in bilinen API adresi
    elif not isinstance(adres, str) or len(adres) > 500 or not _guvenli_adres(adres.strip()) \
            or endpoint_host(adres.strip()) in (None, "?") or any(c.isspace() for c in adres.strip()):
        _hata("EVREN adresi https:// ile baslayan gecerli bir adres olmali (http yalnizca localhost icin)",
              "the EVREN address must be a valid https:// address (http only for localhost)", "evren.base_url")
    else:
        adres = adres.strip()
    degisken = gelen.get("api_key_env")
    degisken = VARSAYILAN_ANAHTAR_DEGISKENI if degisken in (None, "") else degisken
    if not isinstance(degisken, str) or not _DEGISKEN_ADI.fullmatch(degisken):
        _hata("anahtar degiskeninin adi gecersiz (ornek: EVREN_API_KEY)",
              "invalid key variable name (example: EVREN_API_KEY)", "evren.api_key_env")
    return {"base_url": adres, "api_key_env": degisken}


def _rol(gelen, alan: str, bins: dict, *, revizor=False, holdout=False) -> dict:
    if not isinstance(gelen, dict):
        _hata("rol nesne olmali", "role must be an object", alan)
    ad = gelen.get("adapter")
    if ad in (None, ""):
        _hata("bir adaptor secin", "select an adapter", f"{alan}.adapter")
    if ad not in ADAPTERS:
        _hata("bilinmeyen adaptor", "unknown adapter", f"{alan}.adapter")
    info = ADAPTERS[ad].info
    if "enabled" in gelen and not isinstance(gelen["enabled"], bool):
        _hata("enabled true ya da false olmali", "enabled must be true or false", f"{alan}.enabled")
    kapali_holdout = holdout and gelen.get("enabled") is not True
    if _kurulu(info, bins) is None and not kapali_holdout:   # kapalı son sınav hakemi kurulu olmasa da saklanabilir
        _hata(f"{info.brand} kurulu degil", f"{info.brand} is not installed", f"{alan}.adapter")
    if revizor and not info.can_edit:
        _hata(f"{info.brand} revizor olamaz", f"{info.brand} cannot be the reviser", f"{alan}.adapter")
    sonuc = {"adapter": ad}
    for anahtar in ("model", "effort"):
        v = gelen.get(anahtar)
        if v in (None, ""):
            continue
        if not isinstance(v, str) or not DEGER.fullmatch(v):
            _hata(f"gecersiz {anahtar}", f"invalid {anahtar}", f"{alan}.{anahtar}")
    model, efor = gelen.get("model") or None, gelen.get("effort") or None
    if efor is not None:
        efor = efor.lower()
        if efor in info.forbidden_efforts:
            _hata(f"bu efor kullanilamaz: {efor}", f"effort not allowed: {efor}", f"{alan}.effort")
        if info.efforts and efor not in info.efforts:
            _hata(f"efor {', '.join(info.efforts)} olmali", f"effort must be one of {', '.join(info.efforts)}",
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
        raise ApiHatasi(400, _("gecersiz govde", "invalid body"))
    bins = cfg.get("bins") or {}
    hakemler = gelen.get("reviewers")
    if not isinstance(hakemler, list) or not hakemler:
        _hata("en az bir hakem gerekli", "at least one reviewer is required", "reviewers")
    yeni_hakemler, kimlikler = [], set()
    for i, h in enumerate(hakemler):
        alan = f"reviewers.{i}"
        if not isinstance(h, dict):
            _hata("hakem nesne olmali", "reviewer must be an object", alan)
        kimlik = h.get("id")
        if not isinstance(kimlik, str) or not KIMLIK.fullmatch(kimlik) or kimlik in (".", ".."):
            _hata("gecersiz hakem kimligi", "invalid reviewer id", f"{alan}.id")
        if kimlik in kimlikler:
            _hata("hakem kimligi tekrarlaniyor", "duplicate reviewer id", f"{alan}.id")
        kimlikler.add(kimlik)
        yeni_hakemler.append({"id": kimlik, **_rol(h, alan, bins), "enabled": h.get("enabled") is not False})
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
        _hata("max_rounds 1-20 arasinda olmali", "max_rounds must be 1-20", "max_rounds")
    if not isinstance(mn, int) or isinstance(mn, bool) or not 1 <= mn <= etkin:
        _hata(f"min_reviewers 1-{etkin} arasinda olmali", f"min_reviewers must be 1-{etkin}", "min_reviewers")
    if gelen.get("gate") not in ("manual", "auto"):
        _hata("gecersiz kapi modu", "invalid gate mode", "gate")
    if gelen.get("report_language") not in ("tr", "en"):
        _hata("gecersiz rapor dili", "invalid report language", "report_language")
    if gelen.get("ui_language") not in ("tr", "en", "auto"):
        _hata("gecersiz arayuz dili", "invalid interface language", "ui_language")
    if gelen.get("keep_awake") is None:          # eski sayfa alanı göndermediyse varsayılan: açık
        gelen = {**gelen, "keep_awake": True}
    if not isinstance(gelen.get("keep_awake"), bool):
        _hata("uyku ayari acik ya da kapali olmali", "the sleep setting must be on or off", "keep_awake")
    sonuc.update({k: gelen.get(k) for k in GENEL})
    sonuc["evren"] = _evren(gelen.get("evren"))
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
            print(f"theaipanel ui: ayar dogrulama ({alan}): {ex}")      # ayrıntı yalnızca terminale
            _hata(f"bu rol bu ayarlarla kurulamadi: {ex}", f"this role cannot be set up with these settings: {ex}", alan)
    return sonuc


def _yaz(yol: pathlib.Path, icerik: bytes, *, uzerine: bool) -> None:
    """0600 izinli geçici dosyaya yazılır, sonra atomik yerine konur (izin penceresi yok)."""
    gecici = yol.with_name(f".{yol.name}.{os.getpid()}.{threading.get_ident()}")
    fd = os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(icerik)
        if uzerine or not yol.exists():
            os.replace(gecici, yol)
        else:
            raise FileExistsError(str(yol))
    finally:
        gecici.unlink(missing_ok=True)


def ayarlari_kaydet(govde: dict, uyg) -> dict:
    with _kayit_kilidi:
        return _ayarlari_kaydet(govde, uyg)


def _ayarlari_kaydet(govde: dict, uyg) -> dict:
    yeni = _dogrula((govde or {}).get("ayarlar"), uyg.cfg)
    hedef = hedef_yol(uyg)
    if hedef.is_symlink():
        raise ApiHatasi(409, _("yapilandirma dosyasi sembolik bag; elle duzenleyin",
                               "the configuration file is a symlink; edit it by hand"))
    eski_bayt = hedef.read_bytes() if hedef.is_file() else None
    try:
        eski = (yaml.safe_load(eski_bayt) if eski_bayt else None) or {}
    except yaml.YAMLError:
        raise ApiHatasi(409, _("yapilandirma dosyasi bozuk; elle duzeltin", "the configuration file is broken; fix it by hand")) \
            from None
    if not isinstance(eski, dict):
        raise ApiHatasi(409, _("yapilandirma dosyasi bozuk; elle duzeltin", "the configuration file is broken; fix it by hand"))
    onceki_degerler = {k: eski.get(k) for k in ROL_ANAHTARLARI + GENEL}
    for k in ROL_ANAHTARLARI + GENEL:
        if yeni.get(k) is None:
            eski.pop(k, None)
        else:
            eski[k] = yeni[k]
    onceki_degerler["evren"] = eski.get("evren")
    if yeni.get("evren") is not None:
        eski["evren"] = {**(eski.get("evren") if isinstance(eski.get("evren"), dict) else {}), **yeni["evren"]}
    baslik = _(f"# The AI Panel yapilandirmasi (web arayuzunden kaydedildi; onceki surum: {hedef.name}.bak).\n",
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
        print(f"theaipanel ui: yeni yapilandirma yuklenemedi: {e}")
        raise ApiHatasi(409, _("yeni yapilandirma yuklenemedi; onceki surum geri yuklendi",
                               "the new configuration could not be loaded; the previous version was restored")) from None
    from .. import gunluk
    with gunluk.kaynak("arayuz"):
        gunluk.ekle(hedef.parent, "ayarlar_kaydedildi", dosya=gunluk.AYAR_DOSYASI, yapilandirma=hedef.name,
                    degisen=[k for k in (*ROL_ANAHTARLARI, *GENEL, "evren") if onceki_degerler.get(k) != eski.get(k)])
    print(_(f"Ayarlar kaydedildi: {hedef}" + (f" (yedek: {hedef.name}.bak)" if eski_bayt is not None else ""),
            f"Settings saved: {hedef}" + (f" (backup: {hedef.name}.bak)" if eski_bayt is not None else "")))
    return ayarlar_bilgisi(uyg.cfg, uyg)


# --- çalışmaya özel ayarlar --------------------------------------------------------------------------
def calisma_ayarlarini_dogrula(gelen, cfg: dict) -> dict:
    """Yeni çalışma ya da çalışmanın Ayarlar sayfası için: doğrulanmış ayarlar (CALISMA_ANAHTARLARI)."""
    if isinstance(gelen, dict) and "ui_language" not in gelen:
        # Arayüz dili genel bir ayardır; çalışmanın ayar formunda yoktur, doğrulama için mevcut değer kullanılır.
        gelen = {**gelen, "ui_language": cfg.get("ui_language") or "auto"}
    sonuc = _dogrula(gelen, cfg)
    if sonuc.get("evren") is None:
        sonuc["evren"] = {k: (cfg.get("evren") or {}).get(k) for k in ("base_url", "api_key_env")}
    return {k: sonuc.get(k) for k in config.CALISMA_ANAHTARLARI}


def varsayilan_ayarlar(cfg: dict) -> tuple[dict, dict]:
    """Yeni çalışmanın Ayarlar adımı için başlangıç: en son oluşturulan çalışmanın ayarları, yoksa genel
    yapılandırma. (birleşik cfg, kaynak bilgisi) döndürür."""
    from .. import round as rnd
    from ..arsiv import COP_ADI
    kok = pathlib.Path(rnd.RUNS_DIR)
    adaylar = []
    if kok.is_dir():
        for d in kok.iterdir():
            yol = d / config.CALISMA_AYARI
            if d.name != COP_ADI and not d.is_symlink() and d.is_dir() and yol.is_file() and not yol.is_symlink():
                adaylar.append((yol.stat().st_mtime, d))
    for _zaman, d in sorted(adaylar, reverse=True):
        if config.calisma_ayarlari(d):
            return config.work_config(cfg, d), {"kaynak": "son_calisma", "calisma": d.name}
    return cfg, {"kaynak": "genel", "yol": cfg.get("_config_path") or str(config.DEFAULT_CONFIG)}


def yeni_calisma_ayarlari(cfg: dict) -> dict:
    birlesik, kaynak = varsayilan_ayarlar(cfg)
    return {**ayarlar_bilgisi(birlesik), **kaynak}


def calisma_ayarlari_bilgisi(ad: str, cfg: dict, isler) -> dict:
    from .api import calisma_yolu, kilitli_mi
    run_dir = calisma_yolu(ad)
    birlesik = config.work_config(cfg, run_dir)
    kilitli = isler.calisiyor_mu(ad) or kilitli_mi(run_dir)
    return {**ayarlar_bilgisi(birlesik), "yol": str(run_dir / config.CALISMA_AYARI),
            "kendi_ayari": config.calisma_ayarlari(run_dir) is not None, "kilitli": kilitli}


def calisma_ayarlarini_kaydet(ad: str, govde: dict, cfg: dict, isler) -> dict:
    """Yalnızca bu çalışmanın ayarları değişir. İş sürerken reddedilir (409); kaydetme çalışma kilidi altında."""
    from .. import gunluk
    from ..kilit import Kilitli, calisma_kilidi
    from .. import round as rnd
    from .api import calisma_yolu
    run_dir = calisma_yolu(ad)
    if isler.calisiyor_mu(ad):
        raise ApiHatasi(409, _("calisma su an calisiyor; ayarlar is bitince degistirilebilir",
                               "the work is running; you can change its settings when it stops"), kod="calisiyor")
    yeni = calisma_ayarlarini_dogrula((govde or {}).get("ayarlar"), cfg)
    try:
        with calisma_kilidi(run_dir):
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
        raise ApiHatasi(409, _("calisma su an calisiyor; ayarlar is bitince degistirilebilir",
                               "the work is running; you can change its settings when it stops"), kod="calisiyor") \
            from None
    return calisma_ayarlari_bilgisi(ad, cfg, isler)
