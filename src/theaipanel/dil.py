"""Panelin dili: Türkçe.

Kullanıcının kararı (2026-12-07): bütün sistemde yalnızca terminal komut adları ve seçenek adları İngilizcedir.
Terminal iletileri, uyarılar, hatalar, `--help`, ajan araçlarındaki soru pencereleri, raporlar ve web arayüzü
Türkçedir. Tek istisna: MCP'de ajana (Claude, Codex…) dönen araç yanıtları İngilizcedir; bunları kişi değil ajan okur
(`ajan_icin()`).

Metinler kodda iki dilde yan yana durur: `_("Türkçe metin", "English text")`. İngilizce karşılık yalnızca ajan
yanıtlarında kullanılır. Eski `ui_language` ve `THEAIPANEL_LANG` ayarları yok sayılır.

Şema değerleri (`kabul`, `major` …) dosyalarda iç anahtar olarak kalır; ekranda `deger()` ile yazılır.
"""
from __future__ import annotations

import contextlib
import contextvars

LANGUAGES = ("tr", "en")
_ajan = contextvars.ContextVar("theaipanel_ajan_dili", default=None)

# Şema ve defter değerlerinin ekrandaki karşılıkları (Türkçe, İngilizce).
_VALUES = {
    "kabul": ("kabul", "accept"),
    "kucuk_revizyon": ("küçük düzeltme", "minor revision"),
    "buyuk_revizyon": ("büyük düzeltme", "major revision"),
    "ret": ("ret", "reject"),
    "kullaniciya_sor": ("size soruluyor", "ask the author"),
    "kritik": ("kritik", "critical"),
    "major": ("önemli", "major"),
    "minor": ("küçük", "minor"),
    "acik": ("açık", "open"),
    "beklemede": ("beklemede", "pending"),
    "cozuldu": ("çözüldü", "resolved"),
    "reddedildi": ("reddedildi", "rejected"),
    "dusuk": ("düşük", "low"),
    "orta": ("orta", "medium"),
    "yuksek": ("yüksek", "high"),
}


def normalize(value) -> str | None:
    """Geriye uyum: eski çağrılar için. Dil seçilmez; her zaman 'tr'."""
    return "tr"


def resolve(config_value=None) -> str:
    """Geriye uyum: dil ayarı yok sayılır."""
    return "tr"


def set_language(lang: str | None = None) -> str:
    """Geriye uyum: dil artık değiştirilemez."""
    return "tr"


def current() -> str:
    return _ajan.get() or "tr"


@contextlib.contextmanager
def ajan_icin():
    """Bu blokta üretilen metinler ajana gider: İngilizce. Kullanıcıya gösterilecek metin için `kisi()` kullanın."""
    belirtec = _ajan.set("en")
    try:
        yield
    finally:
        _ajan.reset(belirtec)


@contextlib.contextmanager
def kisi_icin():
    """Ajan bağlamının içinde, kişiye gösterilecek metni Türkçe üretmek için."""
    belirtec = _ajan.set("tr")
    try:
        yield
    finally:
        _ajan.reset(belirtec)


def _(tr: str, en: str) -> str:
    return en if current() == "en" else tr


def kisi(tr: str, en: str | None = None) -> str:
    """Kişinin göreceği metin (ör. ajan aracındaki soru penceresi): ajan bağlamında da Türkçe."""
    return tr


def istem(tr: str, en: str) -> str:
    """İstem metnini arayüz dilinden bağımsız olarak şablon dilinde seçer."""
    from .prompts import _gecerli_dil

    return tr if _gecerli_dil() == "tr" else en


def deger(value) -> str:
    """Şema değerinin ekrandaki karşılığı; bilinmeyen değer olduğu gibi döner."""
    pair = _VALUES.get(value)
    if pair is None:
        return str(value)
    return pair[1] if current() == "en" else pair[0]


# argparse'ın kendi metinleri (kullanım, hata) için Türkçe karşılıklar.
_ARGPARSE_TR = {
    "usage: ": "kullanım: ",
    "positional arguments": "değerler",
    "options": "seçenekler",
    "subcommands": "komutlar",
    "show this help message and exit": "bu yardımı gösterir",
    "show program's version number and exit": "sürümü gösterir",
    "%(prog)s: error: %(message)s\n": "%(prog)s: hata: %(message)s\n",
    "the following arguments are required: %s": "şunlar eksik: %s",
    "unrecognized arguments: %s": "tanınmayan değerler: %s",
    "invalid choice: %(value)r (choose from %(choices)s)": "geçersiz seçim: %(value)r (seçenekler: %(choices)s)",
    "argument %(argument_name)s: %(message)s": "%(argument_name)s: %(message)s",
    "expected one argument": "bir değer bekleniyor",
    "not allowed with argument %s": "%s ile birlikte kullanılamaz",
    "one of the arguments %s is required": "şunlardan biri gerekli: %s",
    "ambiguous option: %(option)s could match %(matches)s": "belirsiz seçenek: %(option)s şunlardan biri olabilir: %(matches)s",
    "invalid %(type)s value: %(value)r": "geçersiz %(type)s değeri: %(value)r",
    " (default: %(default)s)": " (verilmezse: %(default)s)",
}


def install_argparse() -> None:
    """argparse metinlerini Türkçeye bağlar (argparse modül düzeyindeki gettext `_`'ını çağrı anında arar)."""
    import argparse
    argparse._ = lambda text: _ARGPARSE_TR.get(text, text)
