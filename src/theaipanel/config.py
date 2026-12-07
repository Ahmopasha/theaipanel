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
            raise FileNotFoundError(f"yapilandirma dosyasi yok: {cfg_path}")
        cfg["_config_path"] = None
    cfg["bins"] = {k: resolve_bin_path(v) for k, v in (cfg.get("bins") or {}).items()}
    cfg["isolation_root"] = expand(cfg.get("isolation_root") or default_isolation_root())
    cfg["works_dir"] = expand(cfg.get("works_dir") or DEFAULT_WORKS_DIR)
    return _rolleri_hazirla(cfg)


def _rolleri_hazirla(cfg: dict) -> dict:
    """Kullanılan adaptörlerin CLI yolları, EVREN anahtar değişkeninin gizlenmesi ve anahtarın yüklenmesi."""
    bins = dict(cfg.get("bins") or {})
    names = _bin_names()
    for kind in _used_adapters(cfg):
        if kind in _yerlesik():
            bins[kind] = sys.executable               # CLI değil: panelin kendi Python'u (bins'te verilse de)
        elif kind == "sahte":
            bins.setdefault(kind, sys.executable)
        elif kind in names and not bins.get(kind):
            bins[kind] = shutil.which(names[kind])
    cfg["bins"] = bins
    from .adapters.base import gizli_degisken_ekle
    evren = cfg.get("evren") if isinstance(cfg.get("evren"), dict) else {}
    gizli_degisken_ekle(evren.get("api_key_env"))       # EVREN anahtarı öteki CLI süreçlerine geçmesin
    if "evren" in _used_adapters(cfg):                  # anahtar ortamda yoksa Anahtar Zinciri'nden ya da dosyadan
        from .anahtar import ortama_yukle
        from .adapters.evren import VARSAYILAN_ANAHTAR_DEGISKENI
        ortama_yukle(evren.get("api_key_env") or VARSAYILAN_ANAHTAR_DEGISKENI)
    return cfg


# --- çalışmaya özel ayarlar ------------------------------------------------------------------------
# Her çalışma kendi rol ve genel ayarlarını <çalışma>/ayarlar.yaml'da tutar; bir çalışmanın ayarı başka hiçbir
# çalışmayı etkilemez. Dosya yoksa (eski çalışma) genel yapılandırma kullanılır; ilk işten önce kopyalanır.
CALISMA_AYARI = "ayarlar.yaml"
CALISMA_ANAHTARLARI = ("reviewers", "editor", "reviser", "holdout", "max_rounds", "min_reviewers", "gate",
                       "report_language", "keep_awake", "evren")


def calisma_ayarlari(run_dir) -> dict | None:
    """Çalışmanın kendi ayarları (yalnızca CALISMA_ANAHTARLARI); dosya yoksa ya da bozuksa None."""
    yol = pathlib.Path(run_dir) / CALISMA_AYARI
    if not yol.is_file() or yol.is_symlink():
        return None
    try:
        veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError):
        return None
    return {k: veri[k] for k in CALISMA_ANAHTARLARI if k in veri} if isinstance(veri, dict) else None


def work_config(cfg: dict, run_dir) -> dict:
    """Genel yapılandırma + çalışmanın kendi ayarları (varsa). Komut satırı, arayüz ve MCP aynı yolu kullanır."""
    kendi = calisma_ayarlari(run_dir)
    if not kendi:
        return cfg
    birlesik = {**cfg, **kendi}
    if isinstance(cfg.get("evren"), dict) and isinstance(kendi.get("evren"), dict):
        birlesik["evren"] = {**cfg["evren"], **{k: v for k, v in kendi["evren"].items() if v}}
    if cfg.get("_uyku_izni"):                                   # komut satırındaki --allow-sleep sürer
        birlesik["keep_awake"] = False
    if cfg.get("_kapi_elle"):                                   # MCP'den başlayan çalışmada kapı hep elle
        birlesik["gate"] = "manual"
    birlesik["_calisma_ayari"] = str(pathlib.Path(run_dir) / CALISMA_AYARI)
    return _rolleri_hazirla(birlesik)


def calisma_ayarlarini_yaz(run_dir, ayarlar: dict) -> None:
    """Yalnızca CALISMA_ANAHTARLARI yazılır (anahtar ya da gizli değer yazılmaz); atomik."""
    yol = pathlib.Path(run_dir) / CALISMA_AYARI
    veri = {k: ayarlar.get(k) for k in CALISMA_ANAHTARLARI if k in ayarlar}
    if isinstance(veri.get("evren"), dict):
        veri["evren"] = {k: veri["evren"].get(k) for k in ("base_url", "api_key_env")}
    gecici = yol.with_name(f".{CALISMA_AYARI}.{os.getpid()}.tmp")
    gecici.write_text("# Bu calismanin ayarlari (yalnizca bu calismayi etkiler).\n"
                      + yaml.safe_dump(veri, allow_unicode=True, sort_keys=False), encoding="utf-8")
    os.replace(gecici, yol)


def calisma_ayarlarini_sabitle(cfg: dict, run_dir) -> bool:
    """Çalışmanın ayar dosyası yoksa genel yapılandırmadan oluşturur (sonraki genel değişiklikler onu etkilemez).
    Oluşturduysa True."""
    if (pathlib.Path(run_dir) / CALISMA_AYARI).exists():
        return False
    calisma_ayarlarini_yaz(run_dir, {k: cfg.get(k) for k in CALISMA_ANAHTARLARI if k in cfg})
    return True


def has_roles(cfg: dict) -> bool:
    return bool([r for r in cfg.get("reviewers") or [] if r.get("enabled")]) and bool(cfg.get("editor")) \
        and bool(cfg.get("reviser"))


def rubric_dirs() -> list[pathlib.Path]:
    """Ölçütlerin arandığı klasörler; önce kullanıcınınki."""
    return [USER_RUBRICS_DIR, RUBRICS_DIR, RUBRICS_DIR / "en"]


def find_rubric(name: str) -> pathlib.Path | None:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        return None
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
        return {f"olcut {p.name}": p.read_text(encoding="utf-8")}
    except (OSError, UnicodeDecodeError):
        return {}


def rubric_names() -> list[str]:
    """Geçerli bütün ölçüt adları (her iki dildeki paket ölçütleri dahil)."""
    return sorted({p.stem for d in rubric_dirs() if d.is_dir() for p in d.glob("*.md")})


def shown_rubric_names() -> list[str]:
    """Seçim listelerinde gösterilenler: kullanıcının ölçütleri ve paket ölçütlerinin yalnızca arayüz dilindeki kopyası
    (Türkçe "genel" ile İngilizce "general" aynı ölçüttür; ikisi birden listelenmez). Öteki ad yine geçerlidir."""
    from . import dil
    paket = RUBRICS_DIR / "en" if dil.current() == "en" else RUBRICS_DIR
    return sorted({p.stem for d in (USER_RUBRICS_DIR, paket) if d.is_dir() for p in d.glob("*.md")})
