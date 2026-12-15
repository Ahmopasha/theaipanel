"""Dosyaya güvenli yazma: bütün atomik yazmalar buradan geçer.

Geçici dosya hedefle aynı klasörde `tempfile.mkstemp` ile açılır (aynı süreçteki iş parçacıkları ve başka
süreçler çakışmaz), içerik yazılıp diske aktarılır, sonra `os.replace` ile yerine konur. Okuyucu hiçbir zaman yarım
dosya görmez; hata olursa geçici dosya silinir ve eski dosya olduğu gibi kalır.
"""
from __future__ import annotations

import json
import os
import pathlib
import tempfile


def atomik_yaz(yol: pathlib.Path, icerik: bytes, *, izin: int | None = None, uzerine: bool = True) -> None:
    """izin: yeni dosyanın izinleri (ör. 0o600; verilmezse mkstemp'in 0o600'ü umask'e göre genişletilmez, var olan
    dosyanın izni korunur). uzerine=False: hedef varsa FileExistsError (yazılmaz)."""
    yol = pathlib.Path(yol)
    fd, gecici = tempfile.mkstemp(prefix=f".{yol.name}.", suffix=".tmp", dir=yol.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(icerik)
            f.flush()
            os.fsync(f.fileno())
        if izin is not None:
            os.chmod(gecici, izin)
        else:
            try:
                os.chmod(gecici, os.stat(yol).st_mode & 0o777)
            except OSError:
                os.chmod(gecici, 0o666 & ~_UMASK)
        if not uzerine and yol.exists():
            raise FileExistsError(str(yol))
        os.replace(gecici, yol)
    except BaseException:
        pathlib.Path(gecici).unlink(missing_ok=True)
        raise


def _umask() -> int:
    eski = os.umask(0)
    os.umask(eski)
    return eski


_UMASK = _umask()          # bir kez, içe aktarırken: os.umask iş parçacıkları arasında güvenli değil


def atomik_yaz_metin(yol: pathlib.Path, metin: str, **kw) -> None:
    """Satır sonları çevrilmez (Windows'ta da \\n kalır): özet ve karşılaştırmalar diskle aynı olur."""
    atomik_yaz(yol, metin.encode("utf-8"), **kw)


def atomik_yaz_json(yol: pathlib.Path, veri, **kw) -> None:
    atomik_yaz_metin(yol, json.dumps(veri, ensure_ascii=False, indent=2) + "\n", **kw)
