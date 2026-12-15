"""Çalışmaları arşivleme ve silme (çöp kutusu).

- Arşivlemek çalışmayı yalnızca listeden gizler: klasöre `.arsivlendi` işareti konur, dosyalar yerinde kalır.
- Silmek çalışma klasörünü `works_dir/.cop/` altına taşır. Çöp kutusundaki çalışma `COP_GUN` gün içinde geri
  alınabilir; süre dolunca kalıcı olarak silinir. Çöp kutusundan hemen kalıcı silmek ayrı bir istektir.
- Çalışan (kilidi tutulan) bir çalışma arşivlenemez ve silinemez.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import shutil

from .dil import _
from .kilit import Kilitli, calisma_kilidi

ARSIV_ISARETI = ".arsivlendi"
COP_ADI = ".cop"
COP_BILGISI = ".silinme.json"
COP_GUN = 30
_COP_AD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}__\d{8}-\d{6}(?:-\d+)?$")
_AD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")      # çalışma adı (hizmet katmanıyla aynı kural)


class ArsivHatasi(Exception):
    pass


def _kok() -> pathlib.Path:
    from . import round as rnd
    return pathlib.Path(rnd.runs_dir())


def cop_klasoru() -> pathlib.Path:
    return _kok() / COP_ADI


def arsivde_mi(run_dir: pathlib.Path) -> bool:
    return (pathlib.Path(run_dir) / ARSIV_ISARETI).is_file()


def _bos_mu(run_dir: pathlib.Path) -> None:
    """Klasör panelin çalışması ve şu an bir işte değilse döner; değilse ArsivHatasi."""
    from .sahiplik import neden_degil
    neden = neden_degil(run_dir)
    if neden:
        raise ArsivHatasi(_(f"bu klasör panelin çalışması değil ({neden}); dokunulmadı",
                            f"this folder is not a panel work ({neden}); left alone"))
    if not (pathlib.Path(run_dir) / "run.json").exists() and not (pathlib.Path(run_dir) / ".kilit").exists():
        return                                   # başlamamış çalışma: kilit dosyası oluşturmadan
    try:
        with calisma_kilidi(run_dir):
            pass
    except Kilitli:
        raise ArsivHatasi(_("çalışma şu an çalışıyor; bitince yeniden deneyin",
                            "the work is running; try again when it stops")) from None


def arsivle(run_dir: pathlib.Path) -> None:
    run_dir = pathlib.Path(run_dir)
    _bos_mu(run_dir)
    (run_dir / ARSIV_ISARETI).write_text(datetime.datetime.now().isoformat(timespec="seconds") + "\n",
                                         encoding="utf-8")


def arsivden_cikar(run_dir: pathlib.Path) -> None:
    (pathlib.Path(run_dir) / ARSIV_ISARETI).unlink(missing_ok=True)


def sil(run_dir: pathlib.Path) -> str:
    """Çalışmayı çöp kutusuna taşır; çöp kutusundaki adı döndürür."""
    run_dir = pathlib.Path(run_dir)
    # Çöp kutusundaki ad bu kurala uymazsa öğe listelenmez, geri alınamaz ve temizlenmez: taşımadan önce reddedilir.
    if not _AD.fullmatch(run_dir.name) or ".." in run_dir.name:
        raise ArsivHatasi(_("bu adla çalışma çöp kutusuna taşınamaz; dokunulmadı",
                            "a work with this name cannot be moved to the trash; left alone"))
    _bos_mu(run_dir)
    cop = cop_klasoru()
    cop.mkdir(parents=True, exist_ok=True)
    simdi = datetime.datetime.now()
    taban = f"{run_dir.name}__{simdi:%Y%m%d-%H%M%S}"
    hedef, i = cop / taban, 1
    while hedef.exists():
        i += 1
        hedef = cop / f"{taban}-{i}"
    run_dir.rename(hedef)
    (hedef / COP_BILGISI).write_text(json.dumps({"ad": run_dir.name, "silinme": simdi.isoformat(timespec="seconds")},
                                                ensure_ascii=False) + "\n", encoding="utf-8")
    return hedef.name


def _cop_ogesi(ad: str) -> pathlib.Path:
    if not isinstance(ad, str) or not _COP_AD.fullmatch(ad):
        raise ArsivHatasi(_("çöp kutusunda böyle bir çalışma yok", "no such work in the trash"))
    yol = cop_klasoru() / ad
    if yol.is_symlink() or not yol.is_dir():
        raise ArsivHatasi(_("çöp kutusunda böyle bir çalışma yok", "no such work in the trash"))
    return yol


def _silinme_kaydi(yol: pathlib.Path) -> tuple[str, datetime.datetime] | None:
    """Çöp öğesinin silinme kaydı (.silinme.json): (ad, silinme); yoksa ya da bozuksa None."""
    kayit = yol / COP_BILGISI
    if kayit.is_symlink() or not kayit.is_file():
        return None
    try:
        veri = json.loads(kayit.read_text(encoding="utf-8"))
        return str(veri["ad"]), datetime.datetime.fromisoformat(veri["silinme"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _bilgi(yol: pathlib.Path) -> dict:
    try:
        veri = json.loads((yol / COP_BILGISI).read_text(encoding="utf-8"))
        silinme = datetime.datetime.fromisoformat(veri["silinme"])
        ad = str(veri["ad"])
    except (OSError, ValueError, KeyError, TypeError):
        ad = yol.name.rsplit("__", 1)[0]
        silinme = datetime.datetime.fromtimestamp(yol.stat().st_mtime)
    kalan = COP_GUN - (datetime.datetime.now() - silinme).days
    return {"cop_ad": yol.name, "ad": ad, "silinme": silinme.isoformat(timespec="seconds"), "kalan_gun": max(0, kalan)}


def cop_listesi() -> list[dict]:
    temizle()
    cop = cop_klasoru()
    if not cop.is_dir():
        return []
    liste = [_bilgi(d) for d in cop.iterdir() if _COP_AD.fullmatch(d.name) and d.is_dir() and not d.is_symlink()]
    return sorted(liste, key=lambda x: x["silinme"], reverse=True)


def geri_al(cop_ad: str) -> str:
    """Çöp kutusundaki çalışmayı eski adıyla geri koyar; aynı adda çalışma varsa hata."""
    yol = _cop_ogesi(cop_ad)
    ad = _bilgi(yol)["ad"]
    hedef = _kok() / ad
    if hedef.exists() or hedef.is_symlink():
        raise ArsivHatasi(_(f"'{ad}' adında bir çalışma zaten var", f"a work named '{ad}' already exists"))
    (yol / COP_BILGISI).unlink(missing_ok=True)
    yol.rename(hedef)
    return ad


def kalici_sil(cop_ad: str) -> None:
    shutil.rmtree(_cop_ogesi(cop_ad))


def temizle(gun: int = COP_GUN, atlanan: list | None = None) -> list[str]:
    """Süresi dolan çöp kutusu öğelerini kalıcı siler; silinenlerin adlarını döndürür. Kendiliğinden kalıcı silme
    yalnızca panelin taşıdığı öğelere yapılır: geçerli bir silinme kaydı (.silinme.json) olmalı ve klasör panelin
    çalışması olmalı (sahiplik kuralı). Emin olunamayan öğe yerinde kalır; adı `atlanan` listesine eklenir (kullanıcı
    çöp kutusundan kendisi silebilir)."""
    from .sahiplik import neden_degil
    cop = cop_klasoru()
    if not cop.is_dir():
        return []
    silinen = []
    for d in cop.iterdir():
        if not _COP_AD.fullmatch(d.name) or d.is_symlink() or not d.is_dir():
            continue
        kayit = _silinme_kaydi(d)
        if kayit is None or neden_degil(d):
            if atlanan is not None:
                atlanan.append(d.name)
            continue
        silinme = kayit[1]
        if (datetime.datetime.now() - silinme).days >= gun:
            shutil.rmtree(d, ignore_errors=True)
            silinen.append(d.name)
    return silinen
