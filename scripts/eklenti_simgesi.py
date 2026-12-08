#!/usr/bin/env python3
"""Claude Code eklentisinin simgesini (plugin/.claude-plugin/icon.png, 512x512) üretir. Yalnızca standart kütüphane.

Üç hakem (üstte üç daire) ve bir editör (altta geniş çubuk): panelin kendisi.
    python scripts/eklenti_simgesi.py
"""
from __future__ import annotations

import pathlib
import struct
import zlib

BOYUT = 512
ZEMIN = (22, 78, 99)
ON = (244, 247, 246)
VURGU = (246, 189, 96)


def piksel(x: int, y: int) -> tuple[int, int, int]:
    for cx in (136, 256, 376):                        # üç hakem
        if (x - cx) ** 2 + (y - 190) ** 2 <= 46 ** 2:
            return ON
    if 96 <= x <= 416 and 300 <= y <= 372:            # editör: köşeleri yuvarlak çubuk
        r = 36
        kx = min(max(x, 96 + r), 416 - r)
        ky = min(max(y, 300 + r), 372 - r)
        if (x - kx) ** 2 + (y - ky) ** 2 <= r * r:
            return VURGU
    return ZEMIN


def png(genislik: int, yukseklik: int) -> bytes:
    satirlar = b"".join(b"\x00" + bytes(c for x in range(genislik) for c in piksel(x, y)) for y in range(yukseklik))

    def parca(tur: bytes, veri: bytes) -> bytes:
        return struct.pack(">I", len(veri)) + tur + veri + struct.pack(">I", zlib.crc32(tur + veri) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + parca(b"IHDR", struct.pack(">IIBBBBB", genislik, yukseklik, 8, 2, 0, 0, 0))
            + parca(b"IDAT", zlib.compress(satirlar, 9)) + parca(b"IEND", b""))


if __name__ == "__main__":
    hedef = pathlib.Path(__file__).resolve().parent.parent / "plugin" / ".claude-plugin" / "icon.png"
    hedef.write_bytes(png(BOYUT, BOYUT))
    print(hedef)
