"""EVREN API anahtarının saklandığı yer: ortam değişkeni, macOS Anahtar Zinciri ya da yalnızca kullanıcının okuyabildiği
bir dosya. Anahtar yapılandırmaya (config.yaml) hiçbir zaman yazılmaz.

Sıra: (1) ortam değişkeni (ör. EVREN_API_KEY) tanımlıysa o; (2) macOS'ta Anahtar Zinciri (hizmet "theaipanel",
hesap değişkenin adı); (3) `<yapılandırma klasörü>/anahtarlar/<DEĞİŞKEN>` dosyası. Dosya sembolik bağlantıysa, başka
bir kullanıcıya aitse ya da grup/başkaları okuyabiliyorsa reddedilir. Bulunan anahtar yalnızca bu sürecin ortamına
konur; panel onu her zamanki gibi yalnızca EVREN istek sürecine verir, CLI'lara geçirmez.

`theaipanel anahtar evren` anahtarı kaydeder: macOS'ta `security` aracı anahtarı terminalde kendisi sorar (anahtar
panelin sürecinden ve komut satırından geçmez); öteki sistemlerde gizli girişle sorulur ve dosyaya 0600 izinle yazılır.
Panel anahtarı hiçbir zaman ekrana basmaz.
"""
from __future__ import annotations

import getpass
import os
import pathlib
import re
import stat
import subprocess
import sys

from .dil import _

HIZMET = "theaipanel"
MAX_BOYUT = 4096
_AD = re.compile(r"EVREN[A-Z0-9_]{0,59}")
SON_KAYNAK: dict[str, str] = {}      # değişken adı → "ortam" | "anahtar-zinciri" | "dosya" (doctor için; değer değil)


def _depo_kapali() -> bool:
    return os.environ.get("THEAIPANEL_ANAHTAR_DEPOSU") == "0"


def anahtar_dosyasi(ad: str) -> pathlib.Path:
    from .config import USER_CONFIG_DIR
    return pathlib.Path(USER_CONFIG_DIR) / "anahtarlar" / ad


def _zincirden_oku(ad: str) -> str | None:
    if sys.platform != "darwin" or _depo_kapali():
        return None
    try:
        p = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", HIZMET, "-a", ad, "-w"],
                           capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    deger = p.stdout.strip()
    return deger if p.returncode == 0 and deger else None


def dosya_sorunu(yol: pathlib.Path) -> str | None:
    """Dosya anahtar için güvenli değilse nedeni (metin), güvenliyse None."""
    try:
        st = os.lstat(yol)
    except FileNotFoundError:
        return None
    except OSError as e:
        return str(e)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        return _(f"{yol} duzenli bir dosya degil (sembolik baglanti olamaz)", f"{yol} is not a regular file (no symlinks)")
    if os.name != "nt":
        if st.st_uid != os.getuid():
            return _(f"{yol} baska bir kullaniciya ait", f"{yol} belongs to another user")
        if st.st_mode & 0o077:
            return _(f"{yol} baskalarinca okunabilir; `chmod 600 {yol}` calistirin",
                     f"{yol} is readable by others; run `chmod 600 {yol}`")
    if st.st_size > MAX_BOYUT:
        return _(f"{yol} cok buyuk", f"{yol} is too large")
    return None


def _dosyadan_oku(ad: str) -> str | None:
    if _depo_kapali():
        return None
    yol = anahtar_dosyasi(ad)
    if not yol.exists() and not yol.is_symlink():
        return None
    sorun = dosya_sorunu(yol)
    if sorun:
        print(_(f"Uyari: anahtar dosyasi kullanilmadi: {sorun}", f"Warning: key file not used: {sorun}"), file=sys.stderr)
        return None
    try:
        fd = os.open(yol, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())                    # açılan dosyanın kendisi denetlenir (yarış yok)
            if not stat.S_ISREG(st.st_mode) or (os.name != "nt" and (st.st_uid != os.getuid() or st.st_mode & 0o077)):
                return None
            deger = f.read(MAX_BOYUT + 1).decode("utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return deger or None


def ortama_yukle(ad: str) -> str | None:
    """Değişken süreçte yoksa Anahtar Zinciri'nden ya da dosyadan yükler; kaynağı döndürür (değeri değil)."""
    if not isinstance(ad, str) or not _AD.fullmatch(ad):
        return None
    if os.environ.get(ad):
        SON_KAYNAK[ad] = "ortam"
        return "ortam"
    for kaynak, okuyucu in (("anahtar-zinciri", _zincirden_oku), ("dosya", _dosyadan_oku)):
        deger = okuyucu(ad)
        if deger:
            os.environ[ad] = deger
            SON_KAYNAK[ad] = kaynak
            return kaynak
    return None


# --- theaipanel anahtar ---------------------------------------------------------------------
def kaydet(ad: str, *, dosyaya: bool = False, out=print) -> int:
    if not _AD.fullmatch(ad):
        out(_("gecersiz degisken adi (EVREN ile baslamali)", "invalid variable name (must start with EVREN)"))
        return 2
    if sys.platform == "darwin" and not dosyaya:
        out(_(f"Anahtar Zinciri'ne kaydediliyor (hizmet {HIZMET}, hesap {ad}). Anahtari asagida iki kez girin; "
              f"ekranda gorunmez.",
              f"Saving to the Keychain (service {HIZMET}, account {ad}). Enter the key twice below; it is not shown."))
        try:   # -w son argüman ve değersiz: security anahtarı terminalde kendisi sorar
            kod = subprocess.run(["/usr/bin/security", "add-generic-password", "-U", "-s", HIZMET, "-a", ad,
                                  "-l", f"The AI Panel {ad}", "-w"]).returncode
        except OSError as e:
            out(str(e))
            return 1
        out(_("Kaydedildi." if kod == 0 else "Kaydedilemedi.", "Saved." if kod == 0 else "Could not save."))
        return 0 if kod == 0 else 1
    if not sys.stdin.isatty():
        out(_("Anahtar yalnizca terminalden girilir.", "The key can only be entered in a terminal."))
        return 2
    deger = getpass.getpass(_("Anahtar (gorunmez): ", "Key (hidden): ")).strip()
    if not deger or deger != getpass.getpass(_("Tekrar: ", "Again: ")).strip():
        out(_("Anahtarlar bos ya da ayni degil; kaydedilmedi.", "The keys are empty or differ; not saved."))
        return 1
    yol = anahtar_dosyasi(ad)
    yol.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if yol.is_symlink():
        out(_(f"{yol} sembolik baglanti; kaydedilmedi", f"{yol} is a symbolic link; not saved"))
        return 1
    gecici = yol.with_name(f".{ad}.{os.getpid()}.tmp")
    fd = os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(deger + "\n")
    os.replace(gecici, yol)
    out(_(f"Kaydedildi: {yol} (yalnizca sizin okuyabildiginiz dosya)", f"Saved: {yol} (readable only by you)"))
    return 0


def sil(ad: str, out=print) -> int:
    if not _AD.fullmatch(ad):
        out(_("gecersiz degisken adi (EVREN ile baslamali)", "invalid variable name (must start with EVREN)"))
        return 2
    silindi = False
    if sys.platform == "darwin":
        p = subprocess.run(["/usr/bin/security", "delete-generic-password", "-s", HIZMET, "-a", ad],
                           capture_output=True, text=True)
        silindi |= p.returncode == 0
    yol = anahtar_dosyasi(ad)
    if yol.is_file() or yol.is_symlink():
        yol.unlink()
        silindi = True
    out(_("Silindi." if silindi else "Kayitli anahtar yok.", "Deleted." if silindi else "No saved key."))
    return 0


def durum(ad: str, out=print) -> int:
    """Anahtarın nereden okunacağını söyler; değeri hiçbir zaman göstermez."""
    if not _AD.fullmatch(ad):        # ad alanına yanlışlıkla anahtar yapıştırılmış olabilir: tekrarlanmaz
        out(_("gecersiz degisken adi (EVREN ile baslamali)", "invalid variable name (must start with EVREN)"))
        return 2
    kaynaklar = []
    if os.environ.get(ad):
        kaynaklar.append(_("ortam degiskeni", "environment variable"))
    if _zincirden_oku(ad):
        kaynaklar.append(_("Anahtar Zinciri", "Keychain"))
    yol = anahtar_dosyasi(ad)
    if yol.exists() or yol.is_symlink():
        sorun = dosya_sorunu(yol)
        kaynaklar.append(_(f"dosya {yol}", f"file {yol}") + (f" ({sorun})" if sorun else ""))
    out(_(f"{ad}: ", f"{ad}: ") + (", ".join(kaynaklar) if kaynaklar else _("tanimli degil", "not set"))
        + (_(" (ilk siradaki kullanilir)", " (the first one is used)") if len(kaynaklar) > 1 else ""))
    return 0 if kaynaklar else 1
