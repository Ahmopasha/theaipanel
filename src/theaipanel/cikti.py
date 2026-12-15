"""İş çıktısının yapısı: kullanıcıya gösterilen satırlar ile yalnız komut satırına yönelik yönergeler ayrıdır.

Çekirdek (loop, round, holdout ...) ilerlemeyi `out(...)` ile bildirir. "theaipanel continue <çalışma>",
"decisions.yaml'ı düzenleyin" gibi satırlar yalnız komut satırı kullanıcısı içindir; web arayüzünde ve MCP'de
bunların karşılığı düğmeler ve araçlardır. Bu satırlar `Yonerge` olarak işaretlenir; arayüzler metne bakmadan,
türüne bakarak ayıklar.
"""
from __future__ import annotations

from .dil import _


class Yonerge(str):
    """Yalnız komut satırına yönelik yönerge satırı."""


def yonerge(tr: str, en: str | None = None) -> Yonerge:
    return Yonerge(_(tr, en if en is not None else tr))


def yonerge_mi(parca) -> bool:
    return isinstance(parca, Yonerge)
