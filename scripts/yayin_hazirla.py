#!/usr/bin/env python3
"""Geliştirme deposundan yayımlanacak temiz bir depo hazırlar (görev 010).

    python scripts/yayin_hazirla.py [--hedef yayin] [--desenler <dosya>] [--zorla] [--wheel-yok]

- Kaynak: geliştirme deposunun commit'lenmiş son hâli (`git archive HEAD`). Commit'lenmemiş değişiklik varsa durur.
- DISLANANLAR yayına girmez (geliştirme ekibi kayıtları, demo çıktıları, yayın klasörünün kendisi).
- Hedef yoksa oluşturulur ve `git init -b main` yapılır; varsa ve git deposuysa `.git/` korunup içerik yenilenir.
  **Commit yapılmaz, push yapılmaz**: ilk commit'i ve kimliği kullanıcı seçer.
- Kişisel iz taraması: ev dizini yolları, e-posta adresleri, anahtar biçimleri ve (verilirse) kullanıcıya özel desenler.
  Bulgular yalnızca dosya:satır ve desen sınıfıyla basılır; eşleşen metnin kendisi basılmaz.
- Son olarak `pip wheel --no-deps` ile (derleme araçları için ağ gerekir) paket kurulabilirliği ve wheel içindeki veri dosyaları denetlenir.

Çıkış kodları: 0 temiz, 1 kişisel iz bulundu ya da wheel denetimi başarısız, 2 kullanım/ön koşul hatası.
"""
from __future__ import annotations

import argparse
import io
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

# Yayına girmeyen yollar (depo köküne göre; klasörler "/" ile biter).
DISLANANLAR = ("ekip/", ".demo/", "yayin/", ".venv/", "build/", "dist/", ".claude/")
_DISLANAN_PARCALAR = (".egg-info",)          # herhangi bir yol parçasının sonu

# Yayına girmesine izin verilen e-posta alan adları / adresleri (araç ve örnek adresleri).
# ".example" ve ".invalid" uzantıları RFC 2606 ile ayrılmıştır; gerçek bir adres olamazlar (kıyas metinlerinde geçer).
EPOSTA_IZINLI = ("example.com", "example.org", "example", "invalid", "users.noreply.github.com", "noreply@anthropic.com")

_YERLESIK = {
    # /Users/<ad>, /home/<ad>, C:\Users\<ad>, C:/Users/<ad> — yer tutucular (<ad>, $USER, {..}) hariç.
    "ev-dizini-yolu": re.compile(r"(?:/Users/|/home/|[A-Za-z]:[\\/]+Users[\\/]+)(?![<$\{])[A-Za-z0-9._-]+"
                                 r"(?=[/\\\s\"'`)\]]|$)", re.I),
    "e-posta": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "anahtar-bicimi": re.compile(r"(?:\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}"
                                 r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|glpat-[A-Za-z0-9_-]{20,}"
                                 r"|xox[baprs]-[A-Za-z0-9-]{10,})|-----BEGIN [A-Z ]*PRIVATE KEY-----)"),
}
# İçeriği ne olursa olsun yayına girmemesi gereken dosya türleri (anahtar ve sertifika kapları).
_YUKSEK_RISKLI = {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".ppk"}


def _git(repo: pathlib.Path, *args: str, binary: bool = False):
    res = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=not binary, timeout=120)
    if res.returncode != 0:
        err = res.stderr if not binary else res.stderr.decode("utf-8", "replace")
        raise RuntimeError(f"git {' '.join(args)}: {err.strip()}")
    return res.stdout


def dislanan_mi(yol: str) -> bool:
    if any(yol == d.rstrip("/") or yol.startswith(d) for d in DISLANANLAR):
        return True
    return any(parca.endswith(_DISLANAN_PARCALAR) for parca in yol.split("/"))


def eposta_izinli(adres: str) -> bool:
    a = adres.lower()
    for izin in EPOSTA_IZINLI:
        if "@" in izin:                      # tam adres: yalnızca birebir
            if a == izin:
                return True
        elif a.endswith("@" + izin) or a.endswith("." + izin):
            return True
    return False


def desenleri_oku(dosya: pathlib.Path | None) -> list[str]:
    if dosya is None:
        return []
    satirlar = dosya.read_text(encoding="utf-8").splitlines()
    return [s.strip() for s in satirlar if s.strip() and not s.strip().startswith("#")]


def tara(kok: pathlib.Path, ozel: list[str], atlanan: list[str] | None = None) -> list[tuple[str, int, str]]:
    """(dosya, satır, desen sınıfı) listesi; satır 0 dosya adının kendisidir. Eşleşen metin döndürülmez.
    Metin olmayan (NUL baytı içeren) dosyalar taranmaz ve `atlanan`'a eklenir."""
    bulgular = []
    ozel_rx = [re.compile(re.escape(d), re.I) for d in ozel]
    for p in sorted(kok.rglob("*")):
        if ".git" in p.relative_to(kok).parts or p.is_symlink() or not p.is_file():
            continue
        rel = p.relative_to(kok).as_posix()
        for i, rx in enumerate(ozel_rx, 1):
            if rx.search(rel):
                bulgular.append((rel, 0, f"kullanici-deseni-{i}"))
        if p.suffix.lower() in _YUKSEK_RISKLI:
            bulgular.append((rel, 0, "yuksek-riskli-dosya"))
            continue
        try:
            veri = p.read_bytes()
        except OSError:
            bulgular.append((rel, 0, "okunamadi"))
            continue
        if b"\x00" in veri[:8192]:
            if atlanan is not None:
                atlanan.append(rel)
            continue
        metin = veri.decode("utf-8", errors="replace")
        for no, satir in enumerate(metin.splitlines(), 1):
            for sinif, rx in _YERLESIK.items():
                for m in rx.finditer(satir):
                    if sinif == "e-posta" and eposta_izinli(m.group(0)):
                        continue
                    bulgular.append((rel, no, sinif))
                    break
            for i, rx in enumerate(ozel_rx, 1):
                if rx.search(satir):
                    bulgular.append((rel, no, f"kullanici-deseni-{i}"))
    return bulgular


def disa_aktar(kaynak: pathlib.Path, hedef: pathlib.Path) -> list[str]:
    """HEAD'i hedefe yazar (DISLANANLAR hariç); hedefteki eski dosyaları siler, .git/'i korur. Yazılan yolları döndürür."""
    arsiv = _git(kaynak, "archive", "--format=tar", "HEAD", binary=True)   # silmeden önce: arşiv alınamazsa dokunma
    for p in sorted(hedef.iterdir()):
        if p.name == ".git":
            continue
        shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
    yazilan = []
    with tarfile.open(fileobj=io.BytesIO(arsiv)) as tar:
        dusen = [u.name for u in tar.getmembers() if not dislanan_mi(u.name) and not (u.isfile() or u.isdir())]
        if dusen:
            print(f"Not: dosya ya da klasor olmayan {len(dusen)} arsiv uyesi (or. sembolik bag) yayina alinmadi: "
                  + ", ".join(dusen[:10]))
        uyeler = [u for u in tar.getmembers() if not dislanan_mi(u.name) and (u.isfile() or u.isdir())]
        for u in uyeler:
            hedef_yol = (hedef / u.name).resolve()
            if hedef.resolve() not in hedef_yol.parents and hedef_yol != hedef.resolve():
                raise RuntimeError(f"arsivde hedef disina cikan yol: {u.name}")
        tar.extractall(hedef, members=uyeler, filter="data")
        yazilan = [u.name for u in uyeler if u.isfile()]
    return yazilan


def wheel_denetle(kok: pathlib.Path) -> list[str]:
    """Wheel derlenir; eksik veri dosyalarının listesini döndürür (boşsa tamam)."""
    # Web arayüzünün dosyaları kaynak ağacından okunur: alt klasörler (ör. ui/static/sayfalar/) de wheel'e girmeli.
    statik = sorted(p.relative_to(kok / "src").as_posix()
                    for p in (kok / "src" / "theaipanel" / "ui" / "static").rglob("*") if p.is_file())
    gerekli = [*statik, "theaipanel/veri/varsayilanlar.yaml", "theaipanel/veri/istemler/reviewer.md",
               "theaipanel/veri/semalar/review.json", "theaipanel/veri/olcutler/genel.md",
               "theaipanel/veri/olcutler/akademik.md", "theaipanel/veri/olcutler/teknik-rehber.md",
               "theaipanel/veri/olcutler/robot-izi.md",
               "theaipanel/veri/sablonlar/brief.md", "theaipanel/veri/ornekler/vitrin/metin.md",
               "theaipanel/veri/ornekler/config-sahte.yaml", "theaipanel/veri/dogrulanmis-surumler.json",
               "theaipanel/veri/onerilen-modeller.yaml", "theaipanel/veri/ornekler/vitrin/cevap-anahtari.md"]
    with tempfile.TemporaryDirectory(prefix="theaipanel-wheel-") as tmp:
        kopya = pathlib.Path(tmp) / "kaynak"          # derleme artıkları (build/, *.egg-info) hedefe düşmesin
        shutil.copytree(kok, kopya, ignore=shutil.ignore_patterns(".git"))
        res = subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-q",
                              "-w", tmp, str(kopya)], capture_output=True, text=True, timeout=600)
        if res.returncode != 0:
            return [f"pip wheel başarısız: {res.stderr.strip()[-300:]}"]
        wheels = list(pathlib.Path(tmp).glob("theaipanel-*.whl"))
        if not wheels:
            return ["wheel üretilmedi"]
        with zipfile.ZipFile(wheels[0]) as z:
            adlar = set(z.namelist())
        return [g for g in gerekli if g not in adlar]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Temiz yayin deposu hazirlar (commit/push yapmaz).")
    ap.add_argument("--kaynak", default=str(pathlib.Path(__file__).resolve().parent.parent),
                    help="gelistirme deposu (varsayılan: bu betigin deposu)")
    ap.add_argument("--hedef", default="yayin", help="yayin klasörü (goreli ise kaynaga göre; varsayılan: yayin)")
    ap.add_argument("--desenler", help="kullanıcıya özel desen dosyası (satır başına bir metin; depoya girmez)")
    ap.add_argument("--zorla", action="store_true", help="commit'lenmemis değişiklik ya da dolu hedef klasorde devam et")
    ap.add_argument("--wheel-yok", action="store_true", help="wheel denetimini atla")
    args = ap.parse_args(argv)

    try:
        return _calistir(args)
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        print(f"Durduruldu: {e}")
        return 2


def _guvenli_hedef(kaynak: pathlib.Path, hedef: pathlib.Path) -> str | None:
    """Hedef kaynağın kendisi, kaynağın bir atası, ev dizini ya da kök olamaz (içeriği silinir)."""
    if hedef == kaynak or hedef in kaynak.parents:
        return "hedef kaynak deponun kendisi ya da onu iceren bir klasör olamaz"
    if hedef == pathlib.Path.home().resolve() or hedef == pathlib.Path(hedef.anchor):
        return "hedef ev dizini ya da kok dizin olamaz"
    if hedef.exists() and not hedef.is_dir():
        return "hedef bir dosya"
    return None


def _calistir(args) -> int:
    if not hasattr(tarfile, "data_filter"):
        print("Bu Python surumunde guvenli arsiv acma (tarfile data_filter) yok; Python 3.10.12+ kullanın.")
        return 2
    kaynak = pathlib.Path(args.kaynak).resolve()
    hedef = pathlib.Path(args.hedef)
    hedef = (hedef if hedef.is_absolute() else kaynak / hedef).resolve()
    sorun = _guvenli_hedef(kaynak, hedef)
    if sorun:
        print(f"Geçersiz hedef: {hedef} ({sorun})")
        return 2
    desen_dosyasi = pathlib.Path(args.desenler).expanduser() if args.desenler else None
    if desen_dosyasi is not None and not desen_dosyasi.is_file():
        print(f"Desen dosyası yok: {desen_dosyasi}")
        return 2
    try:
        kirli = _git(kaynak, "status", "--porcelain", "--untracked-files=no").strip()
    except (RuntimeError, OSError) as e:
        print(f"Kaynak bir git deposu değil ya da git calismiyor: {e}")
        return 2
    if kirli and not args.zorla:
        print("Gelistirme deposunda commit'lenmemis değişiklik var; önce commit edin (ya da --zorla).")
        return 2

    yeni = not hedef.exists()
    if hedef.exists() and not (hedef / ".git").is_dir() and any(hedef.iterdir()) and not args.zorla:
        print(f"Hedef boş değil ve bir git deposu değil: {hedef} (--zorla ile icerigi silinir)")
        return 2
    hedef.mkdir(parents=True, exist_ok=True)
    yazilan = disa_aktar(kaynak, hedef)
    if not (hedef / ".git").is_dir():
        subprocess.run(["git", "init", "-q", "-b", "main", str(hedef)], check=True, timeout=60)
    print(f"Yayin klasörü {'olusturuldu' if yeni else 'guncellendi'}: {hedef} ({len(yazilan)} dosya)")

    ozel = desenleri_oku(desen_dosyasi)
    if desen_dosyasi is None:
        print("Not: --desenler verilmedi; yalnizca yerlesik desenler (ev dizini yolu, e-posta, anahtar) tarandi.")
    atlanan: list[str] = []
    bulgular = tara(hedef, ozel, atlanan)
    if atlanan:
        print(f"Not: metin olmayan {len(atlanan)} dosya taranmadi: " + ", ".join(atlanan[:10]))
    if bulgular:
        print(f"KISISEL IZ: {len(bulgular)} bulgu (eslesen metin gösterilmez):")
        for rel, no, sinif in bulgular:
            print(f"  {rel}:{no}  [{sinif}]")
    else:
        print("Kisisel iz taramasi temiz.")

    eksik = [] if args.wheel_yok else wheel_denetle(hedef)
    if eksik:
        print("Wheel denetimi başarısız:")
        for e in eksik:
            print(f"  eksik: {e}")
    elif not args.wheel_yok:
        print("Wheel derlendi; veri dosyaları tamam.")
    print("Commit yapılmadı. İlk commit'i ve kimliginizi GitHub Desktop'ta seçin.")
    return 1 if bulgular or eksik else 0


if __name__ == "__main__":
    sys.exit(main())
