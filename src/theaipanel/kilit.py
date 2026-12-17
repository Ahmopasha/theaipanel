"""Çalışma kilidi: bir çalışmada aynı anda tek iş (komut satırı ya da web arayüzü).

Kilit `run_dir/.kilit` dosyası üzerinde işletim sistemi kilididir (POSIX: fcntl.flock, Windows: msvcrt.locking);
süreç ölürse kilit kendiliğinden bırakılır. Kilit dosyası hakemlere ya da yayına gitmez.
"""
from __future__ import annotations

import contextlib
import os
import pathlib

KILIT_ADI = ".kilit"


class Kilitli(RuntimeError):
    """Çalışma başka bir işte."""


@contextlib.contextmanager
def calisma_kilidi(run_dir: pathlib.Path, ad: str = KILIT_ADI, olustur: bool = True):
    """ad: kilit dosyasının adı (iş kilidi `.kilit`; MCP kapı kilidi `.kapi`). olustur=False: klasör yoksa açılmaz."""
    run_dir = pathlib.Path(run_dir)
    if olustur:
        run_dir.mkdir(parents=True, exist_ok=True)
    f = open(run_dir / ad, "a+b")
    try:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise Kilitli(str(run_dir.name)) from e
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                with contextlib.suppress(OSError):
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    finally:
        f.close()


def kilitli_mi(run_dir: pathlib.Path) -> bool:
    """Yoklama kilit dosyası yoksa onu oluşturmaz (okuma isteğinin yan etkisi olmasın)."""
    if not (pathlib.Path(run_dir) / KILIT_ADI).exists():
        return False
    try:
        with calisma_kilidi(run_dir):
            return False
    except Kilitli:
        return True
