"""Arayüz dili (tr | en).

Metinler kodda iki dilde yan yana yazılır: `_("Turkce metin", "English text")`. Seçim sırası:
1. `THEAIPANEL_LANG` ortam değişkeni,
2. kullanıcı yapılandırmasındaki `ui_language` (tr | en | auto),
3. `auto`: sistem dili (`LC_ALL`, `LC_MESSAGES`, `LANG`) "tr" ile başlıyorsa Türkçe, değilse İngilizce.

Şema değerleri (`kabul`, `major` …) iç anahtar olarak kalır; ekranda `deger()` ile çevrilir.
"""
from __future__ import annotations

import os
import re

LANGUAGES = ("tr", "en")
_current: str | None = None

# Şema ve defter değerlerinin ekrandaki karşılıkları.
_VALUES = {
    "kabul": ("kabul", "accept"),
    "kucuk_revizyon": ("kucuk revizyon", "minor revision"),
    "buyuk_revizyon": ("buyuk revizyon", "major revision"),
    "ret": ("ret", "reject"),
    "kullaniciya_sor": ("size soruluyor", "ask the author"),
    "kritik": ("kritik", "critical"),
    "major": ("major", "major"),
    "minor": ("minor", "minor"),
    "acik": ("acik", "open"),
    "beklemede": ("beklemede", "pending"),
    "cozuldu": ("cozuldu", "resolved"),
    "reddedildi": ("reddedildi", "rejected"),
    "dusuk": ("dusuk", "low"),
    "orta": ("orta", "medium"),
    "yuksek": ("yuksek", "high"),
}


def _from_locale() -> str:
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = (os.environ.get(var) or "").strip()
        if value:
            return "tr" if value.lower().startswith("tr") else "en"
    return "en"


def normalize(value) -> str | None:
    """'tr', 'en', 'auto' (ya da tr_TR.UTF-8, en-US gibi yerel ayar adları) → 'tr' | 'en' | None (auto ya da
    tanınmayan). Dil kodundan sonra yalnızca '_', '-', '.', '@' ayraçları kabul edilir ('true', 'entries' geçersiz)."""
    if not isinstance(value, str):
        return None
    code = re.split(r"[_.@-]", value.strip().lower(), maxsplit=1)[0]
    return code if code in LANGUAGES else None


def resolve(config_value=None) -> str:
    """Ortam değişkeni > config ui_language > sistem dili."""
    env = (os.environ.get("THEAIPANEL_LANG") or "").strip().lower()
    if env == "auto":                     # açıkça "sistem dili" istendi: config atlanır
        return _from_locale()
    return normalize(env) or normalize(config_value) or _from_locale()


def set_language(lang: str | None) -> str:
    global _current
    _current = normalize(lang) or resolve()
    return _current


def current() -> str:
    return _current or set_language(resolve())


def _(tr: str, en: str) -> str:
    return tr if current() == "tr" else en


def istem(tr: str, en: str) -> str:
    """İstem metnini arayüz dilinden bağımsız olarak şablon dilinde seçer."""
    from .prompts import _template_language

    return tr if _template_language == "tr" else en


def deger(value) -> str:
    """Şema değerinin ekrandaki karşılığı; bilinmeyen değer olduğu gibi döner."""
    pair = _VALUES.get(value)
    if pair is None or current() == "tr":   # Türkçe arayüzde iç anahtar olduğu gibi gösterilir (eski yazım korunur)
        return str(value)
    return pair[1]


def peek_config_language(path) -> str | None:
    """Yardım metinleri yapılandırma tam okunmadan kurulur: config dosyasından yalnızca ui_language okunur.
    Dosya yoksa ya da okunamıyorsa None (hata vermez)."""
    import pathlib

    import yaml
    try:
        p = pathlib.Path(path).expanduser()
        if not p.is_file() or p.stat().st_size > _PEEK_LIMIT:
            return None
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except Exception:   # yardım metni hiçbir yapılandırma hatasında çökmemeli; asıl hata sonra raporlanır
        return None
    return data.get("ui_language") if isinstance(data, dict) else None


_PEEK_LIMIT = 1_000_000   # bayt; yapılandırma dosyası bundan büyük olamaz

# argparse'ın kendi metinleri (kullanım, hata) için Türkçe karşılıklar.
_ARGPARSE_TR = {
    "usage: ": "kullanim: ",
    "positional arguments": "konumsal argumanlar",
    "options": "secenekler",
    "subcommands": "alt komutlar",
    "show this help message and exit": "bu yardimi gosterip cikar",
    "show program's version number and exit": "surumu gosterip cikar",
    "%(prog)s: error: %(message)s\n": "%(prog)s: hata: %(message)s\n",
    "the following arguments are required: %s": "su argumanlar zorunlu: %s",
    "unrecognized arguments: %s": "taninmayan argumanlar: %s",
    "invalid choice: %(value)r (choose from %(choices)s)": "gecersiz secim: %(value)r (secenekler: %(choices)s)",
    "argument %(argument_name)s: %(message)s": "%(argument_name)s argumani: %(message)s",
    "expected one argument": "bir deger bekleniyor",
    "not allowed with argument %s": "%s argumaniyla birlikte kullanilamaz",
    "one of the arguments %s is required": "su argumanlardan biri zorunlu: %s",
    "ambiguous option: %(option)s could match %(matches)s": "belirsiz secenek: %(option)s su seceneklere uyabilir: %(matches)s",
    "invalid %(type)s value: %(value)r": "gecersiz %(type)s degeri: %(value)r",
    " (default: %(default)s)": " (varsayilan: %(default)s)",
}


def install_argparse() -> None:
    """argparse metinlerini seçili dile bağlar (argparse modül düzeyindeki gettext `_`'ını çağrı anında arar)."""
    import argparse
    argparse._ = lambda text: _ARGPARSE_TR.get(text, text) if current() == "tr" else text
