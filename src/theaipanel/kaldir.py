"""`theaipanel uninstall`: `integrate`'in kurduklarını geri alır; isterseniz ayarları ve çalışmaları da kaldırır.

Hiçbir şey kalıcı olarak silinmez: klasörler Çöp Sepeti'ne taşınır (macOS ~/.Trash, Linux freedesktop çöp kutusu),
değişen her yapılandırma dosyasının önce zaman damgalı bir yedeği alınır. Önce bulunanlar listelenir ve onay sorulur.
Ayarlar ve çalışmalar yalnızca `--data` ile ve ayrı bir onayla kaldırılır; süren bir çalışma varsa kaldırılmaz.
Eklentiler (plugin) ve panelin kendisi bu komutla kaldırılmaz: kaldırma komutları sonda yazılır.
"""
from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
import shutil
import sys
import time
import urllib.parse
from typing import Callable

from . import config
from .dil import _
from .entegre import (ARAC_SIRASI, MARKA, SUNUCU_ADI, _baglanti_mi, _calistir, _toml_oku, _yaz_atomik, agy_ayar_dosyasi,
                      beceri_klasoru, bin_bul, claude_ayar_dosyasi, codex_ayar_dosyasi, ev, kimi_mcp_dosyasi, yedekle)


@dataclasses.dataclass
class Oge:
    aciklama: str                          # kullanıcıya gösterilen satır
    kaldir: Callable[[], str]              # yapar, sonucu anlatan satırı döndürür (hata: OSError/RuntimeError)


# --- Çöp Sepeti ---------------------------------------------------------------------------------------------------

def _cop_klasoru() -> tuple[pathlib.Path, pathlib.Path | None]:
    """(dosyalar klasörü, bilgi klasörü). macOS'ta bilgi klasörü yoktur."""
    if sys.platform == "darwin":
        return ev() / ".Trash", None
    veri = pathlib.Path(os.environ.get("XDG_DATA_HOME") or ev() / ".local" / "share")
    return veri / "Trash" / "files", veri / "Trash" / "info"


def cope_tasi(yol: pathlib.Path) -> pathlib.Path:
    """yol'u Çöp Sepeti'ne taşır (adı çakışırsa zaman damgası ve sayı eklenir); yeni yeri döndürür."""
    dosyalar, bilgi = _cop_klasoru()
    dosyalar.mkdir(parents=True, exist_ok=True)
    damga = time.strftime("%Y%m%d-%H%M%S")
    for n in range(100):
        ad = f"{yol.name}-{damga}" + ("" if n == 0 else f"-{n}")
        hedef = dosyalar / ad
        if hedef.exists() or hedef.is_symlink():
            continue
        if bilgi is not None:
            bilgi.mkdir(parents=True, exist_ok=True)
            try:
                fd = os.open(bilgi / f"{ad}.trashinfo", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write("[Trash Info]\nPath=" + urllib.parse.quote(str(yol.resolve())) + "\nDeletionDate="
                        + time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
        shutil.move(str(yol), str(hedef))
        return hedef
    raise OSError(_(f"Çöp Sepeti'nde yer açılamadı: {yol}", f"could not find a free name in the Trash for {yol}"))


# --- integrate'in kurdukları ----------------------------------------------------------------------------------------

def _bizim_beceri_mi(klasor: pathlib.Path) -> bool:
    beceri = klasor / "SKILL.md"
    if klasor.is_symlink() or not beceri.is_file():
        return False
    try:
        bas = beceri.read_text(encoding="utf-8")[:400]
    except (OSError, UnicodeError):
        return False
    return re.search(rf"^name:\s*['\"]?{SUNUCU_ADI}['\"]?\s*$", bas, re.M) is not None


def _json_oku(yol: pathlib.Path) -> dict | None:
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return veri if isinstance(veri, dict) else None


def _json_kaydi_var(yol: pathlib.Path) -> bool:
    veri = _json_oku(yol)
    sunucular = (veri or {}).get("mcpServers")
    return isinstance(sunucular, dict) and SUNUCU_ADI in sunucular


def _codex_kaydi_var(yol: pathlib.Path) -> bool:
    try:
        metin = yol.read_text(encoding="utf-8")
    except OSError:
        return False
    try:
        ayr = _toml_oku(metin)
    except ValueError:
        ayr = None
    if ayr is not None:
        return SUNUCU_ADI in (ayr.get("mcp_servers") or {})
    return re.search(rf"^\s*\[mcp_servers\.{SUNUCU_ADI}\]", metin, re.M) is not None


def mcp_kaydi_var(arac: str) -> bool:
    """`integrate`'in yazdığı kullanıcı düzeyindeki MCP kaydı (eklentinin getirdiği sunucu sayılmaz)."""
    if arac == "claude":
        return _json_kaydi_var(claude_ayar_dosyasi())
    if arac == "codex":
        return _codex_kaydi_var(codex_ayar_dosyasi())
    if arac == "agy":
        return _json_kaydi_var(agy_ayar_dosyasi())
    return _json_kaydi_var(kimi_mcp_dosyasi())


def _mcp_kaldir(arac: str, bin_yolu: str | None) -> str:
    ayar = {"claude": claude_ayar_dosyasi, "codex": codex_ayar_dosyasi, "agy": agy_ayar_dosyasi,
            "kimi": kimi_mcp_dosyasi}[arac]()
    bag = _baglanti_mi(ayar)
    if bag:
        raise RuntimeError(bag)
    yedek = yedekle(ayar)
    ek = _(f" (yedek: {yedek.name})", f" (backup: {yedek.name})") if yedek else ""
    if arac == "kimi":
        veri = _json_oku(ayar) or {}
        (veri.get("mcpServers") or {}).pop(SUNUCU_ADI, None)
        _yaz_atomik(ayar, json.dumps(veri, ensure_ascii=False, indent=2) + "\n")
        return _(f"MCP kaydı silindi: {ayar}", f"MCP registration removed: {ayar}") + ek
    if not bin_yolu:
        raise RuntimeError(_(f"{MARKA[arac]} komutu bulunamadı; kaydı elle silin: {ayar}",
                             f"the {MARKA[arac]} command was not found; remove the entry by hand: {ayar}"))
    sil = {"claude": [bin_yolu, "mcp", "remove", "--scope", "user", SUNUCU_ADI],
           "codex": [bin_yolu, "mcp", "remove", SUNUCU_ADI],
           "agy": [bin_yolu, "mcp", "remove", SUNUCU_ADI]}[arac]
    kod, cikti = _calistir(sil)
    if kod != 0 or mcp_kaydi_var(arac):
        raise RuntimeError(_(f"MCP kaydı silinemedi: {cikti[-300:]}", f"could not remove the MCP registration: {cikti[-300:]}"))
    return _("MCP kaydı silindi: ", "MCP registration removed: ") + " ".join(sil[1:]) + ek


def entegre_ogeleri(cfg: dict) -> list[Oge]:
    ogeler: list[Oge] = []
    gorulen: set[pathlib.Path] = set()
    for arac in ARAC_SIRASI:
        klasor = beceri_klasoru(arac) / SUNUCU_ADI
        if klasor not in gorulen and _bizim_beceri_mi(klasor):
            gorulen.add(klasor)
            kullanan = " + ".join(MARKA[a] for a in ARAC_SIRASI if beceri_klasoru(a) / SUNUCU_ADI == klasor)
            ogeler.append(Oge(_(f"{kullanan}: beceri klasörü {klasor}", f"{kullanan}: skill folder {klasor}"),
                              lambda k=klasor: _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(k))))
        if mcp_kaydi_var(arac):
            ogeler.append(Oge(_(f"{MARKA[arac]}: MCP kaydı ({SUNUCU_ADI})", f"{MARKA[arac]}: MCP registration ({SUNUCU_ADI})"),
                              lambda a=arac: _mcp_kaldir(a, bin_bul(a, cfg))))
    return ogeler


# --- ayarlar ve çalışmalar ------------------------------------------------------------------------------------------

def veri_ogeleri(cfg: dict) -> tuple[list[Oge], list[str]]:
    """(öğeler, engeller). Engel varsa (süren çalışma) hiçbir veri kaldırılmaz."""
    from .kilit import kilitli_mi
    ogeler: list[Oge] = []
    engeller: list[str] = []
    calisma = pathlib.Path(cfg.get("works_dir") or config.expand(config.DEFAULT_WORKS_DIR))
    if calisma.is_dir() and not calisma.is_symlink():
        suren = [d.name for d in sorted(calisma.iterdir()) if d.is_dir() and kilitli_mi(d)]
        if suren:
            engeller.append(_(f"Süren çalışma var: {', '.join(suren)}. Bitmesini bekleyin.",
                              f"A work is running: {', '.join(suren)}. Wait for it to finish."))
        adet = sum(1 for d in calisma.iterdir() if d.is_dir() and not d.name.startswith("."))
        ogeler.append(Oge(_(f"Çalışmalar: {calisma} ({adet} çalışma)", f"Works: {calisma} ({adet} works)"),
                          lambda: _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(calisma))))
    ayar = config.USER_CONFIG_DIR
    if ayar.is_dir() and not ayar.is_symlink():
        ogeler.append(Oge(_(f"Ayarlar: {ayar} (ayar dosyası, kendi ölçütleriniz, doğrulama kayıtları)",
                            f"Settings: {ayar} (config file, your rubrics, verification records)"),
                          lambda: _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(ayar))))
    onbellek = pathlib.Path(config.expand(config.default_isolation_root())).parent
    if onbellek.is_dir() and not onbellek.is_symlink() and onbellek.name == "theaipanel":
        ogeler.append(Oge(_(f"Önbellek: {onbellek} (ön denetim sonuçları, geçici çağrı klasörleri)",
                            f"Cache: {onbellek} (preflight results, temporary call folders)"),
                          lambda: _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(onbellek))))
    return ogeler, engeller


# --- eklentiler (yalnızca bildirilir) -------------------------------------------------------------------------------

def eklenti_komutlari() -> list[str]:
    satirlar: list[str] = []
    # Pazar yerinin adı kurulduğu zamana göre değişir (eski kurulumlar "theaipanel", yenileri "ahmopasha"):
    # kurulu anahtar neyse onu yazarız. Pazar yeri aynı yerdeki başka eklentilerle paylaşılabileceği için kaldırılmaz.
    kurulu = _json_oku(ev() / ".claude" / "plugins" / "installed_plugins.json") or {}
    for anahtar in sorted(k for k in (kurulu.get("plugins") or {}) if k.startswith(f"{SUNUCU_ADI}@")):
        satirlar.append(_(f"Claude Code: oturumda /plugin uninstall {anahtar}",
                          f"Claude Code: in a session /plugin uninstall {anahtar}"))
    try:
        codex = codex_ayar_dosyasi().read_text(encoding="utf-8")
    except OSError:
        codex = ""
    for anahtar in sorted(set(re.findall(rf'^\[plugins\."({SUNUCU_ADI}@[^"]+)"\]', codex, re.MULTILINE))):
        satirlar.append(f"Codex: codex plugin remove {anahtar}")
    def var_mi(kosul) -> bool:          # okunamayan klasör (izin) kaldırma listesini bozmasın
        try:
            return bool(kosul())
        except OSError:
            return False
    if var_mi(lambda: (ev() / ".gemini" / "config" / "plugins" / SUNUCU_ADI).is_dir()):
        satirlar.append("Antigravity: agy plugin uninstall theaipanel")
    kimi = ev().joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon", "runtime",
                         "kimi-code", "home", "plugins", "managed")
    if var_mi(lambda: any(kimi.glob(f"{SUNUCU_ADI}@*"))):
        satirlar.append(_("Kimi masaüstü: Plugins sayfasından kaldırın",
                          "Kimi desktop: remove it on the Plugins page"))
    return satirlar


# --- akış -----------------------------------------------------------------------------------------------------------

def _onay(soru: str, girdi) -> bool:
    try:
        return girdi(soru).strip().lower() in ("e", "evet", "y", "yes")
    except EOFError:
        return False


def _uygula(ogeler: list[Oge], out) -> bool:
    hata = False
    for oge in ogeler:
        try:
            out("  " + oge.kaldir())
        except (OSError, RuntimeError) as e:
            hata = True
            out("  " + _(f"YAPILAMADI: {oge.aciklama}: {e}", f"FAILED: {oge.aciklama}: {e}"))
    return hata


def calistir(cfg: dict, *, veri: bool = False, goster: bool = False, evet: bool = False,
             girdi=input, out=print) -> int:
    entegre = entegre_ogeleri(cfg)
    veriler, engeller = veri_ogeleri(cfg) if veri else ([], [])
    out(_("integrate ile kurulanlar:", "Installed by integrate:"))
    for o in entegre:
        out(f"  - {o.aciklama}")
    if not entegre:
        out("  " + _("yok", "none"))
    if veri:
        out(_("Ayarlar ve çalışmalar:", "Settings and works:"))
        for o in veriler:
            out(f"  - {o.aciklama}")
        if not veriler:
            out("  " + _("yok", "none"))
        for e in engeller:
            out("  " + e)

    hata = False
    if goster:
        out(_("(--dry-run: hiçbir şey değiştirilmedi)", "(--dry-run: nothing was changed)"))
    else:
        if entegre:
            if evet or _onay(_("Bunlar kaldırılsın mı? Klasörler Çöp Sepeti'ne taşınır, ayar dosyalarının yedeği "
                               "alınır. [e/H]: ",
                               "Remove these? Folders go to the Trash; config files are backed up first. [y/N]: "), girdi):
                hata |= _uygula(entegre, out)
            else:
                out(_("Vazgeçildi; integrate kurulumuna dokunulmadı.", "Cancelled; the integrate install was left alone."))
        if veriler and engeller:
            out(_("Ayarlar ve çalışmalar kaldırılmadı.", "Settings and works were not removed."))
            hata = True
        elif veriler:
            # Ayrı onay: --yes bunu geçmez, çalışmalarınız yalnızca açıkça "evet" derseniz taşınır.
            if _onay(_("Ayarlarınız ve BÜTÜN çalışmalarınız Çöp Sepeti'ne taşınsın mı? [e/H]: ",
                       "Move your settings and ALL your works to the Trash? [y/N]: "), girdi):
                hata |= _uygula(veriler, out)
            else:
                out(_("Vazgeçildi; ayarlara ve çalışmalara dokunulmadı.", "Cancelled; settings and works were left alone."))

    eklentiler = eklenti_komutlari()
    out("\n" + _("Panelin kendisini ve eklentilerini kaldırmak için (bu komut bunları yapmaz):",
                 "To remove the panel itself and its plugins (this command does not do that):"))
    for satir in eklentiler:
        out(f"  {satir}")
    if not veri:
        out("  " + _("Ayarlar ve çalışmalar için: theaipanel uninstall --data",
                     "For settings and works: theaipanel uninstall --data"))
    out("  " + _("En son panelin kendisi: pipx uninstall theaipanel", "Last, the panel itself: pipx uninstall theaipanel"))
    return 1 if hata else 0
