"""Karar günlüğü (Y2): her çalışmada yalnızca ekleme yapılan `gunluk.jsonl`.

Kapı kararları, brief güncellemeleri, son sınav ayarı, son kabul ve bitiş; ne zaman, hangi tur ve nereden
(komut satırı ya da web arayüzü) yapıldığıyla kaydedilir. Hiçbir kod yolu dosyayı yeniden yazmaz: kayıtlar
yalnızca sona eklenir.

Her kayıt bir öncekinin sha256 özetini taşır (`onceki`). Bu kurcalamayı engellemez (dosya kullanıcınındır) ama
görünür kılar: aradan bir satır silinir ya da değiştirilirse `dogrula` zincirin kırıldığı kaydı söyler.

Günlük model çağrılarına gönderilmez; yalnızca yerel kayıttır.
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import json
import os
import pathlib
import stat
import sys
import threading
from contextvars import ContextVar

DOSYA = "gunluk.jsonl"
_kaynak: ContextVar[str] = ContextVar("gunluk_kaynak", default="cli")


@contextlib.contextmanager
def kaynak(ad: str):
    """Bu blokta yazılan kayıtların kaynağı (ör. "arayuz")."""
    jeton = _kaynak.set(ad)
    try:
        yield
    finally:
        _kaynak.reset(jeton)


def _ozet(satir: bytes) -> str:
    return hashlib.sha256(satir.rstrip(b"\r\n")).hexdigest()


_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_yazma_kilidi = threading.Lock()          # aynı süreçteki iş parçacıkları (paralel hakemler) için


def _ac(yol: pathlib.Path, bayraklar: int) -> int:
    """Sembolik bağı izlemeden açar ve normal dosya olduğunu doğrular."""
    if yol.is_symlink():                  # O_NOFOLLOW olmayan platformlar için de
        raise OSError(f"{yol.name} sembolik bağ")
    fd = os.open(yol, bayraklar | _NOFOLLOW, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(f"{yol.name} normal dosya değil")
    except BaseException:
        os.close(fd)
        raise
    return fd


def _hepsini_oku(fd: int) -> bytes:
    os.lseek(fd, 0, os.SEEK_SET)
    parcalar = []
    while True:
        p = os.read(fd, 1 << 16)
        if not p:
            return b"".join(parcalar)
        parcalar.append(p)


@contextlib.contextmanager
def _surec_kilidi(fd: int):
    """Süreçler arası (komut satırı + arayüz) dosya kilidi; Windows'ta yalnızca iş parçacığı kilidi."""
    if os.name == "nt":
        yield
        return
    import fcntl
    fcntl.flock(fd, fcntl.LOCK_EX)
    try:
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)


def guvenli_ekle(yol: pathlib.Path, kayit_yap) -> dict | None:
    """kayit_yap(önceki_satır | None) → dict; kilit altında son satırı okuyup yeni kaydı ekler.
    Dosya yalnızca sona eklenir (O_APPEND), 0600, sembolik bağ izlenmez. Yazılamazsa uyarı basar, None döner."""
    try:
        with _yazma_kilidi:
            fd = _ac(yol, os.O_RDWR | os.O_APPEND | os.O_CREAT)
            try:
                with _surec_kilidi(fd):
                    if os.name != "nt":
                        os.fchmod(fd, 0o600)
                    icerik = _hepsini_oku(fd)
                    satirlar = [x for x in icerik.splitlines() if x.strip()]
                    kayit = kayit_yap(satirlar[-1] if satirlar else None)
                    satir = (json.dumps(kayit, ensure_ascii=False) + "\n").encode("utf-8")
                    if icerik and not icerik.endswith(b"\n"):
                        satir = b"\n" + satir           # yarım kalmış son satıra yapışmasın
                    while satir:                       # kısmi yazmada kalanı da yaz
                        satir = satir[os.write(fd, satir):]
                    return kayit
            finally:
                os.close(fd)
    except OSError as e:
        print(f"UYARI: kayıt dosyasına yazılamadı ({yol}): {e}", file=sys.stderr)
        return None


AYAR_DOSYASI = "ayar-gunlugu.jsonl"   # yapılandırma klasöründe: arayüzden kaydedilen ayarlar


def ekle(run_dir: pathlib.Path, olay: str, *, dosya: str = DOSYA, **alanlar) -> dict | None:
    """Günlüğe bir kayıt ekler. Yazılamazsa çalışmayı durdurmaz, uyarı basar."""
    def yap(onceki):
        return {"at": datetime.datetime.now().isoformat(timespec="seconds"), "olay": olay, "kaynak": _kaynak.get(),
                **{k: v for k, v in alanlar.items() if v is not None},
                "onceki": _ozet(onceki) if onceki else None}
    return guvenli_ekle(pathlib.Path(run_dir) / dosya, yap)


def _satirlar(run_dir: pathlib.Path, dosya: str) -> list[bytes]:
    try:
        fd = _ac(pathlib.Path(run_dir) / dosya, os.O_RDONLY)
    except OSError:
        return []
    try:
        return [x for x in _hepsini_oku(fd).splitlines() if x.strip()]
    finally:
        os.close(fd)


def oku(run_dir: pathlib.Path, son: int | None = None, *, dosya: str = DOSYA) -> list[dict]:
    """Kayıtlar (bozuk satırlar atlanır); son verilirse yalnızca son kayıtlar."""
    kayitlar = []
    for s in _satirlar(run_dir, dosya):
        try:
            k = json.loads(s)
        except ValueError:
            continue
        if isinstance(k, dict):
            kayitlar.append(k)
    return kayitlar[-son:] if son else kayitlar


def dogrula(run_dir: pathlib.Path, *, dosya: str = DOSYA) -> dict:
    """Zincir denetimi: {"kayit": sayı, "saglam": bool, "kirik": ilk kırık kaydın sırası (1'den) ya da None}."""
    satirlar = _satirlar(run_dir, dosya)
    onceki = None
    for i, s in enumerate(satirlar, 1):
        try:
            k = json.loads(s)
        except ValueError:
            return {"kayit": len(satirlar), "saglam": False, "kirik": i}
        beklenen = _ozet(onceki) if onceki is not None else None
        if not isinstance(k, dict) or k.get("onceki") != beklenen:
            return {"kayit": len(satirlar), "saglam": False, "kirik": i}
        onceki = s
    return {"kayit": len(satirlar), "saglam": True, "kirik": None}


_OLAYLAR = {
    "calisma_basladi": ("çalışma başladı", "work started"),
    "tur_basladi": ("tur başladı", "round started"),
    "kararlar_kaydedildi": ("kararlar kaydedildi", "decisions saved"),
    "kararlar_uygulandi": ("kararlar uygulandı", "decisions applied"),
    "hepsi_kabul": ("editörün planının hepsi kabul edildi", "the whole editor plan accepted"),
    "brief_guncellendi": ("görev tanımı güncellendi", "brief updated"),
    "brief_ek_tur": ("görev tanımı için ek tur", "extra round for the brief"),
    "dogrulama_turu": ("doğrulama turu açıldı", "verification round opened"),
    "son_sinav": ("bağımsız hakem", "holdout reviewer"),
    "son_kabul_istendi": ("son kabul istendi", "final acceptance requested"),
    "son_kabul_verildi": ("son kabul verildi", "final acceptance given"),
    "son_taslak_duzenlendi": ("son taslak elle düzenlendi", "final draft edited by hand"),
    "bitti": ("çalışma bitti", "work finished"),
    "kota_asildi": ("kullanım sınırı aşıldı", "usage limit reached"),
    "ayarlar_kaydedildi": ("ayarlar kaydedildi", "settings saved"),
    "sinir_asimi_onaylandi": ("kullanım sınırı bu seferlik aşıldı", "usage limit overridden for this run"),
}


def satir(k: dict) -> str:
    """Bir kaydın tek satırlık okunur özeti (arayüz dilinde)."""
    from .dil import _
    ad = _(*_OLAYLAR.get(k.get("olay"), (k.get("olay"), k.get("olay"))))
    parcalar = [str(k.get("at", "")).replace("T", " "), ad]
    if k.get("tur"):
        parcalar.append(_(f"tur {k['tur']}", f"round {k['tur']}"))
    if k.get("kabul") is not None or k.get("ret") is not None:
        parcalar.append(_(f"kabul {len(k.get('kabul') or [])}, ret {len(k.get('ret') or [])}",
                          f"accepted {len(k.get('kabul') or [])}, rejected {len(k.get('ret') or [])}"))
    if "acik" in k:
        parcalar.append(_("açıldı", "on") if k["acik"] else _("kapatıldı", "off"))
    if k.get("surum"):
        parcalar.append(f"v{k['surum']}")
    if isinstance(k.get("sinirlar"), dict):
        from .kullanim import sinir_adi
        parcalar.append(", ".join(f"{sinir_adi(a)} {v[0]}/{v[1]}" for a, v in k["sinirlar"].items()
                                  if isinstance(v, list) and len(v) == 2))
    if k.get("neden"):
        parcalar.append(str(k["neden"]))
    kaynak_adi = {"cli": _("komut satırı", "command line"), "arayuz": _("web arayüzü", "web interface")}
    parcalar.append(f"({kaynak_adi.get(k.get('kaynak'), k.get('kaynak'))})")
    return _temiz(" | ".join(str(p) for p in parcalar if p))


def _temiz(metin: str) -> str:
    """Elle düzenlenmiş günlükten gelebilecek denetim karakterlerini (ANSI vb.) ve satır sonlarını ayıklar."""
    return "".join(ch if ch.isprintable() else " " for ch in metin)


def markdown(kayitlar: list[dict], zincir: dict) -> str:
    """Arayüzün "Karar günlüğü" sekmesi: en yeni kayıt üstte."""
    from .dil import _
    satirlar = [_("# Karar günlüğü", "# Decision log"), "",
                _(f"Yalnızca ekleme yapılan kayıt ({DOSYA}); en yeni üstte.",
                  f"Append-only record ({DOSYA}); newest first."), ""]
    if not zincir.get("saglam"):
        satirlar += [_(f"UYARI: zincir {zincir.get('kirik')}. kayıtta kırık (kayıt silinmiş ya da değiştirilmiş).",
                       f"WARNING: the chain breaks at record {zincir.get('kirik')} (a record was removed or changed)."), ""]
    satirlar += [f"- {satir(k)}" for k in reversed(kayitlar)] or [_("(okunabilir kayıt yok)", "(no readable records)")]
    return "\n".join(satirlar) + "\n"
