"""Uzun yardım metinlerini terminalde sayfa sayfa gösterir (man ve less gibi).

Çıktı bir terminale gitmiyorsa (dosyaya yönlendirme, boru, test) ya da metin ekrana sığıyorsa düz basılır.
Sayfalayıcı `PAGER` (ya da `MANPAGER`) ortam değişkeniyle seçilir; yoksa `less` kullanılır. Kapatmak için:
THEAIPANEL_SAYFALAMA=0.
"""
from __future__ import annotations

import os
import shutil
import sys


def sayfalanmali(metin: str, akis=None) -> bool:
    akis = akis or sys.stdout
    if os.environ.get("THEAIPANEL_SAYFALAMA") == "0":
        return False
    try:
        terminal = akis.isatty() and sys.stdin.isatty()
    except (AttributeError, ValueError):
        return False
    return terminal and metin.count("\n") >= shutil.get_terminal_size().lines - 1


def sayfala(metin: str) -> None:
    if not sayfalanmali(metin):
        sys.stdout.write(metin)
        sys.stdout.flush()
        return
    import pydoc
    eski = os.environ.get("LESS")
    if eski is None:
        # Sona gelince kendiliğinden çıkmaz; q ile çıkılır. -R: renk kodları, -X: ekran temizlenmez.
        os.environ["LESS"] = "-RX"
    try:
        pydoc.pager(metin)
    finally:
        if eski is None:
            os.environ.pop("LESS", None)
