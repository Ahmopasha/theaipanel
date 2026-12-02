"""veri/istemler/ altındaki kullanıcı istemlerindeki {{...}} yer tutucularını doldurma."""
from __future__ import annotations

import re
import threading

from .config import PROMPTS_DIR

_PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
LANGUAGES = {"tr": "Turkce", "en": "English"}
_template_language = "tr"   # istem şablonlarının dili; komut satırı config → report_language'dan ayarlar


def set_template_language(code: str | None) -> str:
    """'en' → veri/istemler/en/ altındaki şablonlar (varsa); başka her şey → Türkçe şablonlar."""
    global _template_language
    _template_language = code if code in LANGUAGES else "tr"
    return _template_language


_NAME = re.compile(r"[a-z_]+")


_is_dili = threading.local()   # web arayüzündeki arka plan işi kendi istem dilini tutar (ayar değişse de)


def is_dili_ayarla(code: str | None) -> None:
    _is_dili.code = code if code in LANGUAGES else None


def _gecerli_dil() -> str:
    return getattr(_is_dili, "code", None) or _template_language


def template_path(name: str):
    if not _NAME.fullmatch(name):
        raise ValueError(f"gecersiz istem adi: {name!r}")
    dil = _gecerli_dil()
    if dil != "tr":
        localized = PROMPTS_DIR / dil / f"{name}.md"
        if localized.is_file():
            return localized
    return PROMPTS_DIR / f"{name}.md"


def render(name: str, values: dict[str, object]) -> str:
    return _fill(name, template_path(name).read_text(encoding="utf-8"), values)


def _fill(name: str, template: str, values: dict[str, object]) -> str:
    missing = sorted({m for m in _PLACEHOLDER.findall(template) if m not in values})
    if missing:
        raise KeyError(f"istemler/{name}.md icin doldurulmamis yer tutucular: {missing}")
    # Tek geçişte doldur: değerlerin içindeki {{...}} yeniden işlenmez.
    return _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), template)


def language(cfg: dict) -> str:
    code = cfg.get("report_language", "tr")
    return LANGUAGES.get(code, code)


def has_placeholder(name: str, key: str) -> bool:
    template = template_path(name).read_text(encoding="utf-8")
    return key in _PLACEHOLDER.findall(template)


def render_with_section(name: str, values: dict[str, object], key: str, section: str,
                        before: tuple[str, ...] = ("\n## Önem dereceleri", "\n## Severity levels", "\n## Çıktı", "\n## Output",
                                                   "\n<sema>")) -> str:
    """İstemi doldurur ve kod tarafında üretilen bir bölümü ekler. Şablonda {{key}} varsa bölüm oraya
    girer; yoksa (istem dosyasına dokunmadan) `before` başlıklarından ilk bulunanın önüne, o da yoksa
    sona eklenir. Bölüm boşsa istem değişmez."""
    if has_placeholder(name, key):
        return render(name, {**values, key: section})
    if not section:
        return render(name, values)
    # Konum ham şablonda bulunur (doldurulmuş metinde değil): brief ya da metin bir başlığı taklit etse de bölüm
    # veri etiketlerinin içine kaymaz. Bölüm yer tutucu olarak eklenir; tek geçişli doldurma içindeki {{...}}'yi işlemez.
    template = template_path(name).read_text(encoding="utf-8")
    slot = "{{" + key + "}}"
    for marker in before:
        i = template.find(marker)
        if i >= 0:
            template = template[:i] + "\n" + slot + "\n" + template[i:]
            break
    else:
        template = template.rstrip() + "\n\n" + slot + "\n"
    return _fill(name, template, {**values, key: section.rstrip()})
