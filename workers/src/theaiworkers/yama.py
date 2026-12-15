"""Taban ile aday arasındaki birleşik fark. Hiçbir program çalıştırılmaz (difflib)."""
from __future__ import annotations

import difflib


def dosya_farki(yol: str, eski: str | None, yeni: str) -> str:
    a = (eski or "").splitlines(keepends=True)
    b = yeni.splitlines(keepends=True)
    satirlar = list(difflib.unified_diff(a, b, fromfile="/dev/null" if eski is None else f"a/{yol}",
                                         tofile=f"b/{yol}", n=3))
    if not satirlar:
        return ""
    # Sonu satır sonuyla bitmeyen satır git'in biçimiyle işaretlenir; yoksa yama ile dosya ayrışır.
    cikti = []
    for s in satirlar:
        if s.endswith("\n"):
            cikti.append(s)
        else:
            cikti.append(s + "\n\\ No newline at end of file\n")
    bas = f"diff --git a/{yol} b/{yol}\n" + ("new file mode 100644\n" if eski is None else "")
    return bas + "".join(cikti)


def birlesik(taban: dict[str, str | None], aday: dict[str, str]) -> tuple[str, list[dict]]:
    """(yama metni, dosya başına özet: yol, eklenen, silinen, yeni)."""
    parcalar, ozet = [], []
    for yol in sorted(aday):
        fark = dosya_farki(yol, taban.get(yol), aday[yol])
        if not fark:
            continue
        parcalar.append(fark)
        eklenen = sum(1 for s in fark.splitlines() if s.startswith("+") and not s.startswith("+++"))
        silinen = sum(1 for s in fark.splitlines() if s.startswith("-") and not s.startswith("---"))
        ozet.append({"yol": yol, "eklenen": eklenen, "silinen": silinen, "yeni": taban.get(yol) is None})
    return "".join(parcalar), ozet
