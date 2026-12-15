"""Uygulama bağlamı (AppContext): bu süreçteki panelin çalışmalar klasörü ve git ayarı tek yerde.

Eskiden modül değişkenleriydi (round.RUNS_DIR, loop.RUNS_DIR kopyası, gitops.ENABLED); biri güncellenip öteki
unutulabiliyordu. Komut satırı, web arayüzü ve MCP sunucusu yapılandırmayı okuyunca `kur(cfg)` çağırır;
okuyanlar `aktif()` ya da `calismalar_klasoru()` kullanır. Testler `gecici(...)` ile geçici bir bağlam kurar.
"""
from __future__ import annotations

import contextlib
import dataclasses
import pathlib

from .config import DEFAULT_WORKS_DIR, expand


@dataclasses.dataclass(frozen=True)
class AppContext:
    works_dir: pathlib.Path
    git_commit: bool = False      # çalışma klasörü bir git deposundaysa her adımı commit'le (config → git_commit)


_aktif = AppContext(works_dir=pathlib.Path(expand(DEFAULT_WORKS_DIR)))


def aktif() -> AppContext:
    return _aktif


def calismalar_klasoru() -> pathlib.Path:
    return _aktif.works_dir


def kur(cfg: dict) -> AppContext:
    """Yapılandırmadan bağlamı kurar (süreç başına bir kez; ayarlar yeniden yüklenince yeniden)."""
    global _aktif
    _aktif = AppContext(works_dir=pathlib.Path(expand(str(cfg.get("works_dir") or DEFAULT_WORKS_DIR))).resolve(),
                        git_commit=bool(cfg.get("git_commit")))
    return _aktif


@contextlib.contextmanager
def gecici(**degisen):
    """Geçici bağlam (testler ve tek seferlik işler): çıkışta önceki bağlam geri gelir. Bütün iş parçacıkları
    aynı bağlamı görür (web sunucusunun ve hakem çağrılarının iş parçacıkları da)."""
    global _aktif
    onceki = _aktif
    if "works_dir" in degisen:
        degisen["works_dir"] = pathlib.Path(degisen["works_dir"])
    _aktif = dataclasses.replace(onceki, **degisen)
    try:
        yield _aktif
    finally:
        _aktif = onceki
