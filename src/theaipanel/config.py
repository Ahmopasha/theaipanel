"""Yapılandırma: paket varsayılanları + kullanıcı yapılandırması.

- Paket varsayılanları kodla gelir: `veri/varsayilanlar.yaml`.
- Kullanıcı yapılandırması `$THEAIPANEL_HOME/config.yaml` ya da platformun yapılandırma dizinindedir.
  Kullanıcının değerleri varsayılanların üzerine yazılır.
- Çalışmalar kullanıcının seçtiği klasörde durur (`works_dir`).
- CLI ikilileri (`bins`) yazılmamışsa PATH'te aranır.
"""
from __future__ import annotations

import logging
import os
import pathlib
import re
import shutil
import sys

import yaml

from . import surec
from .dil import _


def gosterim_yolu(p) -> str:
    """Kullanıcıya yazılan yol: çalışılan klasörün içindeyse göreli; değilse ev klasöründekiler ~/ ile; ötekiler tam.
    Ev klasöründe çalışırken de ~/ yazılır (`.config/...` gibi göreli bir yol kafa karıştırır)."""
    p = pathlib.Path(p)
    try:
        tam = p.resolve()
    except OSError:
        tam = p
    ev = pathlib.Path.home()
    try:
        ev_tam = ev.resolve()
    except OSError:
        ev_tam = ev
    try:
        cwd = pathlib.Path.cwd().resolve()
    except OSError:
        cwd = None
    if cwd is not None and cwd != ev_tam:
        try:
            return str(tam.relative_to(cwd))
        except ValueError:
            pass
    for kok in (ev_tam, ev):
        try:
            return "~/" + str(tam.relative_to(kok)) if tam != kok else "~"
        except ValueError:
            continue
    return str(p)

PACKAGE_DIR = pathlib.Path(__file__).resolve().parent
DATA_DIR = PACKAGE_DIR / "veri"
PROMPTS_DIR = DATA_DIR / "istemler"          # hakem, editör, revizör istemleri
RUBRICS_DIR = DATA_DIR / "olcutler"           # değerlendirme ölçütleri (paketle gelen)
TEMPLATES_DIR = DATA_DIR / "sablonlar"        # brief şablonu
SCHEMAS_DIR = DATA_DIR / "semalar"            # JSON şemaları
EXAMPLES_DIR = DATA_DIR / "ornekler"          # örnek yapılandırmalar ve örnek metin
DEFAULTS_FILE = DATA_DIR / "varsayilanlar.yaml"
RECOMMENDED_MODELS_FILE = DATA_DIR / "onerilen-modeller.yaml"
SHIPPED_VERIFIED_FILE = DATA_DIR / "dogrulanmis-surumler.json"


def user_config_dir() -> pathlib.Path:
    if os.environ.get("THEAIPANEL_HOME"):
        return pathlib.Path(os.environ["THEAIPANEL_HOME"]).expanduser()
    if surec.is_windows():
        base = os.environ.get("APPDATA") or "~/AppData/Roaming"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or "~/.config"
    return pathlib.Path(base).expanduser() / "theaipanel"


def default_isolation_root() -> str:
    if surec.is_windows():
        base = os.environ.get("LOCALAPPDATA") or "~/AppData/Local"
        return str(pathlib.Path(base).expanduser() / "theaipanel" / "calls")
    return "~/.cache/theaipanel/calls"


USER_CONFIG_DIR = user_config_dir()
DEFAULT_CONFIG = USER_CONFIG_DIR / "config.yaml"
USER_RUBRICS_DIR = USER_CONFIG_DIR / "olcutler"         # kullanıcının kendi ölçütleri (paketinkini ezer)
USER_VERIFIED_FILE = USER_CONFIG_DIR / "dogrulanmis-surumler.json"
DEFAULT_WORKS_DIR = "~/theaipanel-calismalar"

_LOGGER = logging.getLogger(__name__)
_RECOMMENDATION_VALUE = re.compile(r"[A-Za-z0-9._/-]+")


def _bin_names() -> dict[str, str]:
    # Adaptör tabanı yapılandırma sabitlerini kullanır.
    from .adapters import catalog

    return {info.name: info.bin_name for info in catalog() if info.bin_name is not None}


def _yerlesik() -> set[str]:
    from .adapters import catalog

    return {info.name for info in catalog() if info.yerlesik}


def __getattr__(name: str):
    if name == "BIN_NAMES":
        return _bin_names()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def expand(path: str | None) -> str | None:
    return os.path.expanduser(path) if path else path


def resolve_bin_path(bin_path: str | None) -> str | None:
    """Windows'ta eksik ikili yolu için PATHEXT sırasıyla .exe ve .com dener."""
    bin_path = expand(bin_path)
    if not surec.is_windows() or not bin_path:
        return bin_path
    path = pathlib.Path(bin_path)
    extensions = (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(";")
    suffix = path.suffix.lower()
    if path.is_file() or (suffix and suffix in {extension.lower() for extension in extensions}):
        return bin_path
    for extension in extensions:
        if extension.lower() in (".exe", ".com"):
            candidate = bin_path + extension
            if pathlib.Path(candidate).is_file():
                return candidate
    return bin_path


def _valid_recommendation_value(value: object) -> bool:
    return isinstance(value, str) and value != "-" and _RECOMMENDATION_VALUE.fullmatch(value) is not None


def recommended_models() -> dict:
    """Sihirbazın geçerli model önerilerini okur."""
    try:
        data = yaml.safe_load(RECOMMENDED_MODELS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError, yaml.YAMLError) as error:
        _LOGGER.debug("Model önerileri okunamadı: %s (%r)", RECOMMENDED_MODELS_FILE, error)
        return {}
    if not isinstance(data, dict):
        _LOGGER.debug("Model önerileri dosyasında marka eşlemesi yok: %s", RECOMMENDED_MODELS_FILE)
        return {}
    valid = {}
    for name, entry in data.items():
        if (isinstance(name, str) and isinstance(entry, dict)
                and _valid_recommendation_value(entry.get("model"))
                and ("effort" not in entry or _valid_recommendation_value(entry["effort"]))):
            valid[name] = entry
        else:
            _LOGGER.debug("Geçersiz model önerisi atlandı: %r", name)
    return valid


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def ek_env(cfg: dict | None, arac: str | None) -> tuple[str, ...]:
    """`pass_env`'de bu araç için adı yazılmış ortam değişkenleri (tek ad da yazılabilir); biçimi bozuksa yok sayılır."""
    bolum = (cfg or {}).get("pass_env")
    adlar = bolum.get(arac) if isinstance(bolum, dict) else None
    if isinstance(adlar, str):
        adlar = [adlar]
    return tuple(a.strip() for a in adlar if isinstance(a, str) and a.strip()) if isinstance(adlar, list) else ()


def _used_adapters(cfg: dict) -> set[str]:
    entries = [r for r in cfg.get("reviewers") or []]
    entries += [cfg[k] for k in ("editor", "reviser", "holdout") if isinstance(cfg.get(k), dict)]
    return {e["adapter"] for e in entries if e.get("adapter")}


def load_config(path: str | os.PathLike | None = None, *, allow_missing: bool = False) -> dict:
    """Varsayılanlar + kullanıcı yapılandırması. Kullanıcı dosyası yoksa yalnızca varsayılanlar
    (rol tanımı içermez; `theaipanel init` örnek yapılandırma yazar). Açıkça seçilen dosya yoksa
    `allow_missing=True` verilmediği sürece hata verir."""
    with open(DEFAULTS_FILE, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg_path = pathlib.Path(path).expanduser() if path else DEFAULT_CONFIG
    if cfg_path.is_file():
        with open(cfg_path, encoding="utf-8") as f:
            cfg = _merge(cfg, yaml.safe_load(f) or {})
        cfg["_config_path"] = str(cfg_path)   # çalışma koşulu kaydı (conditions.snapshot) için
    else:
        if path and not allow_missing:
            raise FileNotFoundError(f"yapılandırma dosyası yok: {cfg_path}")
        cfg["_config_path"] = None
    cfg["bins"] = {k: resolve_bin_path(v) for k, v in (cfg.get("bins") or {}).items()}
    cfg["isolation_root"] = expand(cfg.get("isolation_root") or default_isolation_root())
    cfg["works_dir"] = expand(cfg.get("works_dir") or DEFAULT_WORKS_DIR)
    return _rolleri_hazirla(cfg)


def _rolleri_hazirla(cfg: dict, ek_turler=()) -> dict:
    """Kullanılan adaptörlerin CLI yolları. ek_turler: panel rolleri dışında kullanılacak adaptörler (TheAIWorkers)."""
    bins = dict(cfg.get("bins") or {})
    names = _bin_names()
    for kind in _used_adapters(cfg) | set(ek_turler):
        if kind in _yerlesik():
            bins[kind] = sys.executable               # CLI değil: panelin kendi Python'u (bins'te verilse de)
        elif kind == "sahte":
            bins.setdefault(kind, sys.executable)
        elif kind in names and not bins.get(kind):
            bins[kind] = shutil.which(names[kind])
    cfg["bins"] = bins
    return cfg


def arac_yollarini_hazirla(cfg: dict, turler) -> dict:
    """Verilen adaptörlerin CLI yollarını bulur (PATH ya da bins); kardeş ürünler kendi rolleri için çağırır."""
    return _rolleri_hazirla(cfg, turler)


# --- çalışmaya özel ayarlar ------------------------------------------------------------------------
# Her çalışma kendi rol ve genel ayarlarını <çalışma>/ayarlar.yaml'da tutar; bir çalışmanın ayarı başka hiçbir
# çalışmayı etkilemez. Dosya yoksa (eski çalışma) genel yapılandırma kullanılır; ilk işten önce kopyalanır.
CALISMA_AYARI = "ayarlar.yaml"
CALISMA_ANAHTARLARI = ("reviewers", "editor", "reviser", "holdout", "max_rounds", "min_reviewers", "gate",
                       "keep_awake")


class CalismaAyariBozuk(ValueError):
    """Çalışmanın ayar dosyası var ama okunamıyor: genel ayarlarla sessizce devam edilmez."""

    def __init__(self, yol: pathlib.Path, neden: str):
        super().__init__(_(f"Bu çalışmanın ayar dosyası okunamadı: {gosterim_yolu(yol)} ({neden}). Dosyayı düzeltin "
                           f"ya da silin (silerseniz çalışma bir sonraki işte genel ayarları kopyalar).",
                           f"This work's settings file could not be read: {gosterim_yolu(yol)} ({neden}). Fix or "
                           f"delete it (if deleted, the work copies the general settings at the next step)."))
        self.yol = yol


def calisma_ayarlari(run_dir) -> dict | None:
    """Çalışmanın kendi ayarları (yalnızca CALISMA_ANAHTARLARI); dosya yoksa None, varsa ama bozuksa
    CalismaAyariBozuk (okunamayan dosya ile hiç oluşturulmamış dosya aynı sayılmaz)."""
    yol = pathlib.Path(run_dir) / CALISMA_AYARI
    if yol.is_symlink():
        raise CalismaAyariBozuk(yol, _("sembolik bağlantı", "symbolic link"))
    if not yol.exists():
        return None
    try:
        veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as e:
        raise CalismaAyariBozuk(yol, str(getattr(e, "strerror", None) or e)) from None
    except yaml.YAMLError:
        raise CalismaAyariBozuk(yol, _("YAML biçimi bozuk", "invalid YAML")) from None
    if not isinstance(veri, dict):
        raise CalismaAyariBozuk(yol, _("beklenen biçimde değil", "not in the expected shape"))
    return {k: veri[k] for k in CALISMA_ANAHTARLARI if k in veri}


ROL_AYARLARI = ("reviewers", "editor", "reviser", "holdout")


def bos_rol_ayari(run_dir) -> bool:
    """Başlamamış çalışmanın ayar dosyasında roller boş mu (kurulumdan önceki bir denemede yazılmış olabilir)?
    Öyleyse roller dosyadan değil genel yapılandırmadan alınır; çalışma başlarken yeniden sabitlenir."""
    if (pathlib.Path(run_dir) / "run.json").exists():
        return False
    try:
        kendi = calisma_ayarlari(run_dir)
    except CalismaAyariBozuk:
        return False
    return bool(kendi) and any(k in kendi for k in ROL_AYARLARI) and not has_roles(kendi)


def work_config(cfg: dict, run_dir) -> dict:
    """Genel yapılandırma + çalışmanın kendi ayarları (varsa). Komut satırı, arayüz ve MCP aynı yolu kullanır."""
    kendi = calisma_ayarlari(run_dir)
    if kendi and bos_rol_ayari(run_dir):
        kendi = {k: v for k, v in kendi.items() if k not in ROL_AYARLARI}
    if not kendi:
        return cfg
    birlesik = {**cfg, **kendi}
    if cfg.get("_uyku_izni"):                                   # komut satırındaki --allow-sleep sürer
        birlesik["keep_awake"] = False
    if cfg.get("_kapi_elle"):                                   # MCP'den başlayan çalışmada kapı hep elle
        birlesik["gate"] = "manual"
    birlesik["_calisma_ayari"] = str(pathlib.Path(run_dir) / CALISMA_AYARI)
    return _rolleri_hazirla(birlesik)


def calisma_ayarlarini_yaz(run_dir, ayarlar: dict) -> None:
    """Yalnızca CALISMA_ANAHTARLARI yazılır (anahtar ya da gizli değer yazılmaz); atomik."""
    from .fs import atomik_yaz_metin
    veri = {k: ayarlar.get(k) for k in CALISMA_ANAHTARLARI if k in ayarlar}
    atomik_yaz_metin(pathlib.Path(run_dir) / CALISMA_AYARI,
                     "# Bu çalışmanın ayarları (yalnızca bu çalışmayı etkiler).\n"
                     + yaml.safe_dump(veri, allow_unicode=True, sort_keys=False))


def calisma_ayarlarini_sabitle(cfg: dict, run_dir) -> bool:
    """Çalışmanın etkin ayarlarını kaydeder (sonraki genel değişiklikler onu etkilemez). İlk model çağrısından önce,
    çalışma kilidi altında çağrılır. Roller tanımlı değilse hiçbir şey sabitlenmez: kurulumdan önceki başarısız bir
    deneme boş rolleri çalışmaya yazmaz. Daha önce boş rollerle yazılmış dosya, çalışma henüz başlamadıysa
    yenilenir. Oluşturduysa True; dosya bozuksa CalismaAyariBozuk."""
    run_dir = pathlib.Path(run_dir)
    if not has_roles(cfg):
        return False
    kendi = calisma_ayarlari(run_dir)
    if kendi is not None and (has_roles({**cfg, **kendi}) or (run_dir / "run.json").exists()):
        return False
    calisma_ayarlarini_yaz(run_dir, {k: cfg.get(k) for k in CALISMA_ANAHTARLARI if k in cfg})
    return True


def rol_hatalari(cfg: dict) -> list[str]:
    """Elle yazılmış ayarda da web'deki kurallar: hakem kimlikleri benzersiz ve dolu olmalı. Aynı kimlikli iki hakem
    tek hakem gibi eşlenir (biri iki kez çağrılır, öteki hiç); bu yüzden hiçbir girişte çalışma başlamaz."""
    hatalar, gorulen = [], set()
    for i, r in enumerate(cfg.get("reviewers") or [], 1):
        kimlik = r.get("id") if isinstance(r, dict) else None
        if not isinstance(kimlik, str) or not kimlik.strip():
            hatalar.append(_(f"{i}. hakemin kimliği (id) yok", f"reviewer #{i} has no id"))
        elif kimlik in gorulen:
            hatalar.append(_(f"hakem kimliği tekrarlanıyor: {kimlik} (her hakemin id'si farklı olmalı)",
                             f"duplicate reviewer id: {kimlik} (each reviewer needs its own id)"))
        else:
            gorulen.add(kimlik)
    return hatalar


def has_roles(cfg: dict) -> bool:
    return bool([r for r in cfg.get("reviewers") or [] if r.get("enabled")]) and bool(cfg.get("editor")) \
        and bool(cfg.get("reviser"))


def rubric_dirs() -> list[pathlib.Path]:
    """Ölçütlerin arandığı klasörler; önce kullanıcınınki."""
    return [USER_RUBRICS_DIR, RUBRICS_DIR]


# Paket ölçütlerinin İngilizce adları: aynı ölçütün Türkçesine gider.
RUBRIC_ALIASES = {"general": "genel", "academic": "akademik", "technical-guide": "teknik-rehber",
                  "natural-voice": "robot-izi"}


def find_rubric(name: str) -> pathlib.Path | None:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        return None
    if not (USER_RUBRICS_DIR / f"{name}.md").is_file():
        name = RUBRIC_ALIASES.get(name, name)
    for d in rubric_dirs():
        p = d / f"{name}.md"
        if p.is_file():
            return p
    return None


def user_rubric_text(name: str) -> dict[str, str]:
    """Kullanıcının kendi ölçütü seçildiyse {etiket: içerik} (veri koruması taraması için); paketle gelen ölçüt
    taranmaz, o bizim metnimizdir."""
    p = find_rubric(name)
    if p is None or p.parent != USER_RUBRICS_DIR:
        return {}
    try:
        return {f"ölçüt {p.name}": p.read_text(encoding="utf-8")}
    except (OSError, UnicodeDecodeError):
        return {}


def rubric_names() -> list[str]:
    """Geçerli bütün ölçüt adları (eski takma adlar dahil)."""
    return sorted({p.stem for d in rubric_dirs() if d.is_dir() for p in d.glob("*.md")} | set(RUBRIC_ALIASES))


def shown_rubric_names() -> list[str]:
    """Seçim listelerinde gösterilenler: kullanıcının ve paketin ölçütleri (takma adlar gösterilmez)."""
    return sorted({p.stem for d in rubric_dirs() if d.is_dir() for p in d.glob("*.md")})
