"""veri/istemler/ altındaki kullanıcı istemlerindeki {{...}} yer tutucularını doldurma."""
from __future__ import annotations

import re

from .config import PROMPTS_DIR

_PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
LANGUAGES = {"tr": "Turkce"}
# Raporlar ve model istemleri her zaman Türkçedir (eski `report_language` ayarı yok sayılır).


_NAME = re.compile(r"[a-z_]+")


def _gecerli_dil() -> str:
    return "tr"


def template_path(name: str):
    if not _NAME.fullmatch(name):
        raise ValueError(f"geçersiz istem adı: {name!r}")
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
        raise KeyError(f"istemler/{name}.md için doldurulmamış yer tutucular: {missing}")
    # Tek geçişte doldur: değerlerin içindeki {{...}} yeniden işlenmez.
    return _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), template)


def language(cfg: dict | None = None) -> str:
    return LANGUAGES["tr"]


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
