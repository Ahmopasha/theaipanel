"""Çalışma koşulları ve CLI sürüm bekçisi (2026-11-27).

- `snapshot(cfg)`: bir turun hangi koşullarda koştuğunu kaydeder (round.json → `conditions`): panel kodunun
  commit'i ve kirli olup olmadığı, config/şema/istem şablonlarının sha256'sı, rollerin model/efor/süresi,
  CLI sürümleri ve doğrulanmış sürümlerden sapma.
- Sürüm bekçisi: gerçek CLI testlerinin (`PANEL_REAL=1`) geçtiği sürümler
  paketle gelen `veri/dogrulanmis-surumler.json` ve kullanıcının kendi doğruladıkları
  (`~/.config/theaipanel/dogrulanmis-surumler.json`) birleştirilerek okunur. Kurulu sürüm farklıysa `preflight`
  ve her hakem turu uyarır; yalıtım bir CLI güncellemesiyle sessizce bozulabilir (ör. agy 1.5.12'de hakem çağrı klasörüne yazabiliyordu). `theaipanel verify` testleri çalıştırır,
  geçerse kurulu sürümleri doğrulanmış olarak yazar.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess

from . import __version__
from .config import PACKAGE_DIR, PROMPTS_DIR, SCHEMAS_DIR, SHIPPED_VERIFIED_FILE, USER_VERIFIED_FILE, ek_env
from .dil import _

VERIFIED_FILE = USER_VERIFIED_FILE      # theaipanel verify buraya yazar
# `theaipanel verify --tools`: seçilmeyen rolün gerçek testi bu gerekçelerle atlanır; başka gerekçeyle atlanan test
# doğrulamayı engeller. Testler ve komut aynı metni buradan alır (biri değişip öteki kalırsa kayıt hiç yapılmazdı).
ATLAMA_HAKEM_DEGIL = "seçilen araç hakem değil"
ATLAMA_DUZELTICI_DEGIL = "düzeltici seçilen araçlar arasında değil"
_VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+.][0-9A-Za-z.]+)?")
_cache: dict[str, str | None] = {}
_cache_kimlik: dict[str, tuple] = {}


def _sha(path: pathlib.Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _kimlik(bin_path: str) -> tuple:
    """İkilinin gerçek dosyası ve değişme zamanı. Güncelleme (ör. Homebrew bağlantıyı yeni sürüme çevirir) kimliği
    değiştirir; böylece uzun süre açık kalan web arayüzü ya da MCP sunucusu eski sürümü hatırlamaz."""
    try:
        gercek = os.path.realpath(bin_path)
        st = os.stat(gercek)
        return gercek, st.st_mtime_ns, st.st_size
    except OSError:
        return bin_path, None, None


def cli_version(bin_path: str | None) -> str | None:
    """`<ikili> --version` çıktısındaki ilk sürüm (ikili değişmedikçe bir kez sorulur)."""
    if not bin_path:
        return None
    kimlik = _kimlik(bin_path)
    if _cache_kimlik.get(bin_path) != kimlik:
        _cache.pop(bin_path, None)
        _cache_kimlik[bin_path] = kimlik
    if bin_path not in _cache:
        try:
            from .adapters.base import sirsiz_env
            out = subprocess.run([bin_path, "--version"], stdin=subprocess.DEVNULL, capture_output=True, env=sirsiz_env(),
                                 text=True, timeout=30)
            m = _VERSION.search(out.stdout + " " + out.stderr) if out.returncode == 0 else None
            _cache[bin_path] = m.group(0) if m else None
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            _cache[bin_path] = None
    return _cache[bin_path]


def roles(cfg: dict) -> dict[str, dict]:
    """Etkin hakemler, editör, revizör ve (kuruluysa) son sınav hakemi."""
    out = {r["id"]: r for r in cfg.get("reviewers", []) if r.get("enabled")}
    out.update({role: cfg[role] for role in ("editor", "reviser") if cfg.get(role)})
    holdout = cfg.get("holdout") or {}
    if holdout.get("adapter") and (cfg.get("bins") or {}).get(holdout["adapter"]):
        out["holdout"] = holdout
    return out


def sinanan_araclar(cfg: dict) -> set[str]:
    """`theaipanel verify`ın gerçek testlerinin sınadığı araçlar: açık hakemler, (kuruluysa) bağımsız hakem ve
    düzeltici. Editörün ayrı gerçek testi yoktur; yalnız editör olan bir aracın sürümü doğrulanmış yazılmaz."""
    araclar = {r.get("adapter") for r in cfg.get("reviewers") or [] if isinstance(r, dict) and r.get("enabled", True)}
    holdout = cfg.get("holdout") or {}
    if holdout.get("adapter") and (cfg.get("bins") or {}).get(holdout["adapter"]):
        araclar.add(holdout["adapter"])
    araclar.add((cfg.get("reviser") or {}).get("adapter"))
    return {a for a in araclar if a}


def used_clis(cfg: dict) -> list[str]:
    """Gerçek CLI'lar (sahte adaptörün sürümü ve yalıtım doğrulaması yoktur)."""
    from .adapters import ADAPTERS
    return sorted({e["adapter"] for e in roles(cfg).values()
                   if e["adapter"] != "sahte" and (cfg.get("bins") or {}).get(e["adapter"])
                   and not getattr(getattr(ADAPTERS.get(e["adapter"]), "info", None), "yerlesik", False)})


def installed_versions(cfg: dict) -> dict[str, str | None]:
    return {cli: cli_version(cfg["bins"][cli]) for cli in used_clis(cfg)}


def _read_json(path: pathlib.Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_verified(path: pathlib.Path | None = None) -> dict:
    """Doğrulanmış sürümler: paketle gelen matris + kullanıcının kendi doğruladıkları (kullanıcınınki üstün).
    path verilirse yalnızca o dosya."""
    if path is not None:
        return _read_json(path)
    shipped = {k: v for k, v in _read_json(SHIPPED_VERIFIED_FILE).items() if not k.startswith("_")}
    return {**shipped, **_read_json(VERIFIED_FILE)}


def drift(cfg: dict, installed: dict | None = None, verified: dict | None = None) -> list[str]:
    """Doğrulanmış sürümden farklı ya da hiç doğrulanmamış CLI'lar için uyarı satırları."""
    installed = installed_versions(cfg) if installed is None else installed
    verified = load_verified() if verified is None else verified
    lines = []
    for cli, ver in installed.items():
        known = (verified.get(cli) or {}).get("version")
        if ver is None:
            lines.append(_(f"{cli}: sürüm okunamadı", f"{cli}: could not read the version"))
        elif known is None:
            lines.append(_(f"{cli} {ver}: gerçek testlerle hiç doğrulanmadı",
                           f"{cli} {ver}: never verified with real CLI tests"))
        elif known != ver:
            lines.append(_(f"{cli}: {known} → {ver} (doğrulanmış sürümden farklı)",
                           f"{cli}: {known} → {ver} (differs from the verified version)"))
    return lines


def drift_warning(lines: list[str]) -> list[str]:
    if not lines:
        return []
    return [_("UYARI: CLI sürümü doğrulanmış sürümden farklı; hakem yalıtımı (yazma, okuma, ağ) yeni sürümde "
              "sınanmadı:",
              "WARNING: CLI version differs from the verified version. Reviewer isolation (write, read, network) "
              "is untested on the installed version:"),
            *[f"  - {ln}" for ln in lines],
            _("  Yalıtımı sınayıp kaydetmek için: theaipanel verify  (gerçek CLI testleri, kullanım hakkı harcar)",
              "  Run theaipanel verify to test and record isolation (real CLI tests, uses quota)."),
            "  " + kaynak_kurulum_notu()]


def kaynak_kurulum_notu() -> str:
    """`verify` testleri pakete girmez (tests/ klasörü): pipx ya da pip ile kurulan panelde çalışmaz."""
    return _("verify yalnızca kaynak depodan kurulumda çalışır; pipx ya da pip ile kurulan pakette bu testler yoktur "
             "(depoyu indirip içinde `pip install -e .` ile kurun, bkz. CONTRIBUTING.md).",
             "verify runs only from a source checkout; the pipx or pip package does not include these tests "
             "(clone the repository and install it with `pip install -e .`, see CONTRIBUTING.md).")


def record_verified(cfg: dict, path: pathlib.Path | None = None, only: set[str] | None = None) -> dict:
    path = path or VERIFIED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    data = load_verified(path)
    today = datetime.date.today().isoformat()
    for cli, ver in installed_versions(cfg).items():
        if ver and (only is None or cli in only):
            data[cli] = {"version": ver, "verified": today, "by": "PANEL_REAL=1 gerçek CLI testleri"}
    from .fs import atomik_yaz_metin
    atomik_yaz_metin(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return data


def _git(*args: str) -> str | None:
    try:
        from .adapters.base import sirsiz_env
        out = subprocess.run(["git", "-C", str(PACKAGE_DIR), *args], capture_output=True, text=True, timeout=30,
                             env=sirsiz_env())
        return out.stdout.strip() if out.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def endpoints(cfg: dict) -> dict[str, dict]:
    """Ortamda sağlayıcı adresi değiştirilmiş kullanılan CLI'lar: {cli: {"env", "host"}}."""
    from .adapters import ADAPTERS
    out = {}
    for cli in sorted({e.get("adapter") for e in roles(cfg).values() if e.get("adapter")}):
        cls = ADAPTERS.get(cli)
        ep = cls.configured_endpoint(cfg) if cls is not None else None
        if ep:
            out[cli] = ep
    return out


def api_keys(cfg: dict) -> dict[str, list[str]]:
    """Abonelik yerine bir anahtarla çalışacak kullanılan CLI'lar: {cli: [değişken adı]} (değer asla)."""
    from .adapters import ADAPTERS
    out = {}
    for cli in sorted({e.get("adapter") for e in roles(cfg).values() if e.get("adapter")}):
        cls = ADAPTERS.get(cli)
        kullanilan = cls.info.anahtarlar(ek_env(cfg, cli))[0] if cls is not None else []
        if kullanilan:
            out[cli] = kullanilan
    return out


def api_key_notice(cfg: dict) -> list[str]:
    from .adapters import ADAPTERS
    return [_("Not: ", "Note: ") + ADAPTERS[cli].info.anahtar_notu(ek_env(cfg, cli)) for cli in api_keys(cfg)]


def endpoint_notice(eps: dict) -> list[str]:
    notlar = []
    for cli, ep in eps.items():
        yerel = ep["host"].split(":")[0] in ("127.0.0.1", "localhost", "[::1]", "::1")
        if "." in ep["env"] and yerel:       # ör. Ollama: metin bu bilgisayarda kalır
            notlar.append(_(f"Not: {cli} bu bilgisayarda çalışıyor ({ep['host']}); metin bilgisayarınızdan çıkmaz.",
                            f"Note: {cli} runs on this computer ({ep['host']}); the text does not leave it."))
        elif "." in ep["env"]:               # yapılandırmadan gelen adres (ör. <adaptör>.base_url): adaptörün kendi yeri
            notlar.append(_(f"Not: {cli} metni {ep['host']} adresine gönderiyor ({ep['env']}).",
                            f"Note: {cli} sends text to {ep['host']} ({ep['env']})."))
        else:
            notlar.append(_(f"Not: {cli} metni varsayılan sağlayıcıya değil {ep['host']} adresine gönderiyor "
                            f"({ep['env']} tanımlı).",
                            f"Note: {cli} sends text to {ep['host']}, not the default provider ({ep['env']} is set)."))
    return notlar


def snapshot(cfg: dict) -> dict:
    """Turun koşulları: kod, yapılandırma, şemalar, istem şablonları, roller ve CLI sürümleri."""
    installed = installed_versions(cfg)
    dirty = _git("status", "--porcelain", "--", ".")   # yalnızca kaynak klasöründen kurulduysa
    role_info = {}
    for name, e in roles(cfg).items():
        role_info[name] = {k: e[k] for k in ("adapter", "model", "effort", "reasoning_effort", "timeout",
                                             "fallback_model", "fallback_effort") if e.get(k) is not None}
    return {
        "at": datetime.datetime.now().isoformat(timespec="seconds"),
        "panel_version": __version__,
        "panel_commit": _git("rev-parse", "HEAD"),
        "panel_dirty": bool(dirty) if dirty is not None else None,
        "config_sha256": _sha(pathlib.Path(cfg["_config_path"])) if cfg.get("_config_path") else None,
        "schemas_sha256": {p.name: _sha(p) for p in sorted(SCHEMAS_DIR.glob("*.json"))},
        "prompts_sha256": {p.relative_to(PROMPTS_DIR).as_posix(): _sha(p) for p in sorted(PROMPTS_DIR.rglob("*.md"))},
        "roles": role_info,
        "timeouts": cfg.get("timeouts"),
        "retries": cfg.get("retries"),
        "cli_versions": installed,
        "version_drift": drift(cfg, installed),
        "endpoints": endpoints(cfg),
        "api_keys": api_keys(cfg),
    }
