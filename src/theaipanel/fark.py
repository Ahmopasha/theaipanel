"""Metin farkı (unified diff): her fark satırı kendi satırında.

`difflib.unified_diff` satır sonlarını metinden alır. Metnin son satırında satır sonu yoksa silinen ve eklenen
satırlar birbirine yapışır (`-Saat 10.+Saat 11.`). Burada her fark satırı satır sonuyla biter; satır sonu olmayan
son satırın altına, `diff` ve `git`'in yaptığı gibi, bunu söyleyen bir not satırı konur.
"""
from __future__ import annotations

import difflib

from .dil import _


def birlesik_fark(once: str, sonra: str, *, fromfile: str = "", tofile: str = "") -> list[str]:
    """`once` → `sonra` farkının satırları; her biri "\\n" ile biter. Fark yoksa []."""
    satirlar: list[str] = []
    for satir in difflib.unified_diff(once.splitlines(keepends=True), sonra.splitlines(keepends=True),
                                      fromfile=fromfile, tofile=tofile):
        if satir.endswith("\n"):
            satirlar.append(satir)
        elif satir.splitlines() == [satir]:
            # Satır sonu olmayan satır (dosyanın son satırı).
            satirlar += [satir + "\n",
                         "\\ " + _("Dosyanın sonunda satır sonu yok", "No newline at end of file") + "\n"]
        else:
            satirlar.append(satir + "\n")       # "\r" gibi başka bir satır ayırıcıyla biten satır
    return satirlar


def fark_metni(once: str, sonra: str, *, fromfile: str = "", tofile: str = "") -> str:
    return "".join(birlesik_fark(once, sonra, fromfile=fromfile, tofile=tofile))
