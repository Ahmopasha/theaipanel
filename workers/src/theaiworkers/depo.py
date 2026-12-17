"""Kullanıcının deposundaki dosyalar: güvenli yol, okuma, özet ve (yalnız uygulama kapısında) yazma.

Kurallar: yol deponun içinde kalır, `..` ya da mutlak yol olamaz, `.git` klasörüne girilmez, yolun hiçbir parçası
sembolik bağ olamaz. Gizli bilgi taşıması olası dosyalar (.env, anahtar dosyaları) hiçbir modele gönderilmez.
Hiçbir program çalıştırılmaz: HEAD bilgisi `.git` dosyalarından okunur."""
from __future__ import annotations

import fnmatch
import hashlib
import os
import pathlib
import stat

from .taban import _, c

MAX_DOSYA = 256 * 1024           # bir dosyanın en büyük hâli (bayt)

# Gizli bilgi taşıması olası dosyalar: modele hiç gönderilmez (adı küçük harfe çevrilerek karşılaştırılır).
HASSAS_DESENLER = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_dsa*", "id_ecdsa*",
                   "id_ed25519*", ".netrc", ".npmrc", ".pypirc", "credentials*", "*.keystore", "*.jks",
                   "secrets.*", ".git-credentials")


class DepoHatasi(ValueError):
    """Yol ya da dosya kurala uymuyor."""


def kok_bul(yol) -> pathlib.Path:
    """Verilen klasörü içeren git deposunun kökü (`.git` klasörü ya da dosyası olan ilk üst klasör)."""
    p = pathlib.Path(yol).expanduser().resolve()
    if not p.is_dir():
        raise DepoHatasi(_(f"klasör yok: {p}", f"no such folder: {p}"))
    for d in (p, *p.parents):
        if (d / ".git").exists():
            return d
    raise DepoHatasi(_(f"{p} bir git deposunda değil", f"{p} is not inside a git repository"))


def head(kok: pathlib.Path) -> str | None:
    """HEAD'in işaret ettiği commit (yalnız okuma; git komutu çalıştırılmaz). Bulunamazsa None."""
    git = kok / ".git"
    try:
        if git.is_file():                                  # worktree ya da alt modül: "gitdir: <yol>"
            icerik = git.read_text(encoding="utf-8").strip()
            if not icerik.startswith("gitdir:"):
                return None
            git = (kok / icerik.split(":", 1)[1].strip()).resolve()
            # gitdir yalnız bu deponun içine ya da bir üst deponun .git klasörüne (worktree, alt modül) işaret edebilir.
            if not any(p.name == ".git" for p in (git, *git.parents)) and kok.resolve() not in (git, *git.parents):
                return None
        bas = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not bas.startswith("ref:"):
            return bas[:64] or None
        ref = bas.split(":", 1)[1].strip()
        for yer in (git, _ortak_git(git)):
            if (yer / ref).is_file():
                return (yer / ref).read_text(encoding="utf-8").strip()[:64] or None
            paket = yer / "packed-refs"
            if paket.is_file():
                for satir in paket.read_text(encoding="utf-8").splitlines():
                    parca = satir.split(" ")
                    if len(parca) == 2 and parca[1] == ref:
                        return parca[0]
    except (OSError, UnicodeError):
        return None
    return None


def _ortak_git(git: pathlib.Path) -> pathlib.Path:
    try:
        ortak = (git / "commondir").read_text(encoding="utf-8").strip()
        return (git / ortak).resolve()
    except OSError:
        return git


def hassas_mi(goreli: str) -> bool:
    ad = pathlib.PurePosixPath(goreli).name.lower()
    return any(fnmatch.fnmatchcase(ad, d) for d in HASSAS_DESENLER)


def yol_dogrula(goreli) -> str:
    """Görece yolu POSIX biçimine getirir; kurala uymayan yolu reddeder (dosyaya bakmadan)."""
    if not isinstance(goreli, str) or not goreli.strip():
        raise DepoHatasi(_("boş yol", "empty path"))
    if "\\" in goreli or "\x00" in goreli:
        raise DepoHatasi(_(f"geçersiz yol: {goreli!r}", f"invalid path: {goreli!r}"))
    p = pathlib.PurePosixPath(goreli)
    if p.is_absolute() or goreli.startswith("~"):
        raise DepoHatasi(_(f"mutlak yol kabul edilmez: {goreli}", f"absolute paths are not accepted: {goreli}"))
    parcalar = [x for x in p.parts if x != "."]
    if not parcalar or any(x == ".." for x in parcalar):
        raise DepoHatasi(_(f"depo dışına çıkan yol: {goreli}", f"path leaves the repository: {goreli}"))
    if parcalar[0] == ".git" or ".git" in parcalar:
        raise DepoHatasi(_(f".git klasörüne dokunulmaz: {goreli}", f"the .git folder is off limits: {goreli}"))
    if hassas_mi(goreli):
        raise DepoHatasi(_(f"gizli bilgi taşıyabilecek dosya modele gönderilmez: {goreli}",
                           f"a file that may hold secrets is never sent to a model: {goreli}"))
    return "/".join(parcalar)


def tam_yol(kok: pathlib.Path, goreli: str) -> pathlib.Path:
    """Deponun içindeki mutlak yol; yolun var olan hiçbir parçası sembolik bağ olamaz."""
    goreli = yol_dogrula(goreli)
    yol = kok
    for parca in goreli.split("/"):
        yol = yol / parca
        if yol.is_symlink():
            raise DepoHatasi(_(f"sembolik bağ izlenmez: {goreli}", f"symbolic links are not followed: {goreli}"))
    kok_r = kok.resolve()
    if kok_r != yol.parent.resolve() and kok_r not in yol.parent.resolve().parents:
        raise DepoHatasi(_(f"depo dışına çıkan yol: {goreli}", f"path leaves the repository: {goreli}"))
    return yol


def oku(kok: pathlib.Path, goreli: str) -> str | None:
    """Dosyanın metni; dosya yoksa None (yeni dosya). İkili, çok büyük ya da normal olmayan dosya reddedilir."""
    yol = tam_yol(kok, goreli)
    try:
        fd = os.open(yol, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        return None
    except OSError as e:
        raise DepoHatasi(_(f"{goreli} okunamadı: {e}", f"could not read {goreli}: {e}")) from e
    try:
        bilgi = os.fstat(fd)
        if not stat.S_ISREG(bilgi.st_mode):
            raise DepoHatasi(_(f"{goreli} normal dosya değil", f"{goreli} is not a regular file"))
        if bilgi.st_size > MAX_DOSYA:
            raise DepoHatasi(_(f"{goreli} çok büyük ({bilgi.st_size} bayt; sınır {MAX_DOSYA})",
                               f"{goreli} is too large ({bilgi.st_size} bytes; limit {MAX_DOSYA})"))
        with os.fdopen(fd, "rb") as f:
            fd = None
            veri = f.read(MAX_DOSYA + 1)
    finally:
        if fd is not None:
            os.close(fd)
    if b"\x00" in veri:
        raise DepoHatasi(_(f"{goreli} ikili dosya; yalnız metin dosyaları", f"{goreli} is binary; text files only"))
    try:
        return veri.decode("utf-8")
    except UnicodeDecodeError as e:
        raise DepoHatasi(_(f"{goreli} UTF-8 değil", f"{goreli} is not UTF-8")) from e


def ozet(metin: str | None) -> str | None:
    return None if metin is None else hashlib.sha256(metin.encode("utf-8")).hexdigest()


def yaz(kok: pathlib.Path, goreli: str, metin: str) -> None:
    """Uygulama kapısında: dosyayı atomik yazar; eksik üst klasörleri (deponun içinde) açar."""
    yol = tam_yol(kok, goreli)
    ust = yol.parent
    eksik = []
    while not ust.exists():
        eksik.append(ust)
        ust = ust.parent
    for d in reversed(eksik):
        d.mkdir()
    yol = tam_yol(kok, goreli)                             # klasörler açıldıktan sonra yeniden denetlenir
    c.atomik_yaz_metin(yol, metin)                          # var olan dosyanın izni korunur


def sil(kok: pathlib.Path, goreli: str) -> None:
    """Yalnız geri almada: uygulamanın yeni açtığı dosyayı siler (sembolik bağ ve depo dışı reddedilir)."""
    yol = tam_yol(kok, goreli)
    try:
        bilgi = yol.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISREG(bilgi.st_mode):
        raise DepoHatasi(_(f"{goreli} normal dosya değil", f"{goreli} is not a regular file"))
    yol.unlink()
