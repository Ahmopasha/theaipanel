"""Alıntı doğrulama: hakemin alıntısı taslakta birebir geçiyor mu.

Eşleştirmeden önce hem taslaktan hem alıntıdan [YAZAR: ...] işaretleri, satır başındaki blok
alıntı işaretleri (> ), Markdown kod (`) ve vurgu (*...* / **...**) işaretleri çıkarılır (hakemler bunları atlayarak alıntılayabilir)
ve boşluklar normalize edilir. Yalnızca çift hâlindeki vurgu işaretleri atılır; koddaki `*`
(işaretçi, çarpma) korunur: satır içi kod ve çitli kod bloklarının içine dokunulmaz.
"""
from __future__ import annotations

import re

_WS = re.compile(r"\s+")
AUTHOR_MARKER = re.compile(r"\[YAZAR:[^\]]*\]")
_PARA = r"(?:(?!\n\s*\n).)+?"   # boş satır geçmeyen en kısa içerik
_FENCE = re.compile(r"^[ \t]*(```|~~~).*?(?:^[ \t]*\1[^\n]*$|\Z)", re.S | re.M)
_CODE_SPAN = re.compile(rf"(`+)({_PARA})\1", re.S)
_STRONG = re.compile(rf"(?<![\w\\*])\*\*(?=\S)({_PARA})(?<=\S)\*\*(?!\*)", re.S)
_EM = re.compile(rf"(?<![\w\\*])\*(?=[^\s*])({_PARA})(?<=[^\s*])\*(?![\w*])", re.S)
_SLOT = re.compile("\ue000(\\d+)\ue001")
_QUOTE = re.compile(r"^[ \t]*>[ \t]?", re.M)   # blok alıntı (not ve uyarı kutuları)


def strip_markdown(s: str) -> str:
    """Kod bloklarını ve satır içi kodu ayırır (yalnızca ters tırnakları atılır), kalan metinden
    **...** ve *...* vurgu çiftlerini çıkarır."""
    code: list[str] = []

    def keep(text: str) -> str:
        code.append(text)
        return f"\ue000{len(code) - 1}\ue001"
    s = _FENCE.sub(lambda m: keep(m.group(0)), s)
    s = _QUOTE.sub("", s)          # sarılmış alıntı satırları cümlenin ortasında '>' bırakmasın
    s = _CODE_SPAN.sub(lambda m: keep(m.group(2)), s)
    s = _EM.sub(r"\1", _STRONG.sub(r"\1", s))
    return _SLOT.sub(lambda m: code[int(m.group(1))], s).replace("`", "")


def normalize(s: str) -> str:
    return _WS.sub(" ", strip_markdown(AUTHOR_MARKER.sub(" ", s))).strip()


def quote_verified(quote: str | None, document: str) -> bool | None:
    q = normalize(quote or "")
    if not q:
        return None
    return q in normalize(document)


def author_markers(text: str) -> list[str]:
    """Metinde kalan [YAZAR: ...] işaretleri."""
    return AUTHOR_MARKER.findall(text)
