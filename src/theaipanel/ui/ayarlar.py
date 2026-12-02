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

import yaml

from .. import config
from ..adapters import ADAPTERS, catalog, make_adapter
from ..dil import _
from .api import ApiHatasi

DEGER = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._/-]*$")     # baştaki '-' yok: CLI bayrağı gibi okunamaz
KIMLIK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,59}$")
ROL_ANAHTARLARI = ("reviewers", "editor", "reviser", "holdout")
GENEL = ("max_rounds", "min_reviewers", "gate", "report_language", "ui_language")
_model_onbellek: dict[tuple, list | None] = {}
_kilit = threading.Lock()            # model önbelleği
_kayit_kilidi = threading.Lock()     # aynı anda tek ayar kaydı (okuma-yedek-yazma-yeniden yükleme)


def _hata(mesaj_tr: str, mesaj_en: str, alan: str):
    raise ApiHatasi(422, _(mesaj_tr, mesaj_en), alan=alan)


def _kurulu(info, bins: dict) -> str | None:
    if info.name == "sahte":
        return "sahte"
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


def model_listesi(cls, yol: str | None, onerilen: dict | None) -> tuple[list, str]:
    """[[ad, açıklama, efor|None], ...] ve kaynak ("cli" | "paket"). Önerilen model listede yoksa başa eklenir."""
    ad = cls.info.name
    cli = _modeller(cls, yol)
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
        liste, kaynak = model_listesi(cls, yol, onerilen.get(info.name))
        adaptorler.append({
            "ad": info.name, "marka": info.brand, "kurulu": yol is not None, "eforlar": list(info.efforts),
            "efor_anahtari": info.effort_key, "yasak_eforlar": sorted(info.forbidden_efforts),
            "revizor_olabilir": info.can_edit, "modeller": liste, "model_listesi_kaynagi": kaynak,
            "onerilen": onerilen.get(info.name), "veri_notu": info.note(), "kurulum": info.install_url,
            "uc_nokta": info.endpoint()})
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
                        "ui_language": cfg.get("ui_language")}}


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
    sonuc.update({k: gelen.get(k) for k in GENEL})
    # Son adım: her rol için gerçek adaptör kurulabilmeli (efor/model kuralları adaptörün kendisinde de denetlenir).
    deneme = dict(cfg, **{k: v for k, v in sonuc.items() if k in ROL_ANAHTARLARI})
    roller = [*((f"reviewers.{i}", h) for i, h in enumerate(yeni_hakemler)),
              *((k, sonuc[k]) for k in ("editor", "reviser", "holdout") if sonuc[k])]
    for alan, e in roller:
        if alan == "holdout" and e.get("enabled") is not True and _kurulu(ADAPTERS[e["adapter"]].info, bins) is None:
            continue
        try:
            make_adapter(e, deneme)
        except (ValueError, KeyError) as ex:
            print(f"theaipanel ui: ayar dogrulama ({alan}): {ex}")      # ayrıntı yalnızca terminale
            _hata("bu rol bu ayarlarla kurulamadi (model ya da efor)", "this role cannot be set up with these settings "
                  "(model or effort)", alan)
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
                    degisen=[k for k in ROL_ANAHTARLARI + GENEL if onceki_degerler.get(k) != eski.get(k)])
    print(_(f"Ayarlar kaydedildi: {hedef}" + (f" (yedek: {hedef.name}.bak)" if eski_bayt is not None else ""),
            f"Settings saved: {hedef}" + (f" (backup: {hedef.name}.bak)" if eski_bayt is not None else "")))
    return ayarlar_bilgisi(uyg.cfg, uyg)
