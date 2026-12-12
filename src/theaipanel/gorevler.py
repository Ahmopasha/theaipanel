"""Hakemlere verilebilen özel görevler (ör. yalnızca Türkçe yazım ve noktalama denetimi).

Görev yoksa hakem genel incelemeyi yapar. Yazım denetimi görevinde hakem genel hakem istemi yerine kısa bir istem
(istemler/gorev_imla.md) alır ve her hatayı `metindeki biçim -> doğru biçim` satırı olarak yazar. Panel bu satırları
hakem raporu şemasına çevirir: soldaki biçim metinde birebir geçmiyorsa ya da sağdakiyle aynıysa satır atılır.
Böylece uzun JSON şemasını izleyemeyen yerel modeller de bu görevi yapabilir. Editör bu hakemi de yalnızca A/B/C
etiketiyle görür.
"""
from __future__ import annotations

import json
import re

from .dil import _
from .prompts import render

GOREVLER = {"imla": ("Türkçe yazım ve noktalama denetimi", "Turkish spelling and punctuation check")}
_SATIR = re.compile(r"^\s*(?:[-*•]|\d+[.)])?\s*[`\"“]?(.+?)[`\"”]?\s*(?:->|→|=>)\s*[`\"“]?(.+?)[`\"”]?\s*$")
EN_COK_BULGU = 200


def gorev_adi(gorev: str | None) -> str:
    if not gorev:
        return _("Genel inceleme", "General review")
    tr, en = GOREVLER[gorev]
    return _(tr, en)


def gecerli(gorev) -> bool:
    return gorev is None or gorev in GOREVLER


def hakem_istemi(istem: str, entry: dict, belge: str) -> str:
    """Hakemin görevi varsa görevin istemi; yoksa genel hakem istemi olduğu gibi."""
    gorev = entry.get("gorev")
    if not gorev:
        return istem
    if gorev not in GOREVLER:
        raise ValueError(f"bilinmeyen hakem görevi: {gorev}")
    return render(f"gorev_{gorev}", {"document": belge})


def imla_raporu(metin: str, belge: str) -> str:
    """`yanlış -> doğru` satırlarını hakem raporu (review şeması) JSON'una çevirir."""
    bulgular, gorulen = [], set()
    for satir in (metin or "").splitlines():
        m = _SATIR.match(satir)
        if not m:
            continue
        yanlis, dogru = m.group(1).strip(), m.group(2).strip()
        if not yanlis or yanlis == dogru or yanlis not in belge or (yanlis, dogru) in gorulen:
            continue
        gorulen.add((yanlis, dogru))
        bulgular.append({"severity": "minor", "category": "yazım", "location": "metin", "quote": yanlis,
                         "problem": f"Yazım ya da noktalama hatası: «{yanlis}».",
                         "suggestion": f"«{dogru}» olarak düzeltin.", "confidence": "orta"})
        if len(bulgular) >= EN_COK_BULGU:
            break
    if not bulgular and "HATA YOK" not in (metin or "").upper() and (metin or "").strip():
        # Model biçime uymadıysa boş bir "hatasız" raporu üretme: biçim hatası olarak yeniden denensin.
        return metin
    ozet = (f"{len(bulgular)} yazım ya da noktalama hatası bildirildi." if bulgular
            else "Yazım ve noktalama hatası bildirilmedi.")
    return json.dumps({"verdict": "kucuk_revizyon" if bulgular else "kabul", "summary": ozet, "strengths": [],
                       "findings": bulgular}, ensure_ascii=False)


class GorevliAdaptor:
    """Adaptörü sarar: yazım görevindeki satır yanıtını panel rapor JSON'una çevirir (yeniden deneme mantığı aynı)."""

    def __init__(self, adaptor, belge: str):
        self._a, self._belge = adaptor, belge

    def __getattr__(self, ad):
        return getattr(self._a, ad)

    @staticmethod
    def bicim_notu(_hata: str) -> str:
        """Biçim hatasında yeniden deneme notu: bu görev JSON değil satır ister (genel not 'JSON' der, modeli
        şaşırtır)."""
        return ("\n\n---\nÖNCEKİ DENEME GEÇERSİZDİ: yanıtında `metindeki biçim -> doğru biçim` biçiminde, solu metinde "
                "harfi harfine geçen bir satır bulunamadı. Aynı görevi baştan yap. Yalnızca bu satırları yaz; hata "
                "yoksa yalnızca `HATA YOK` yaz. JSON, başlık ya da açıklama yazma.\n")

    def run(self, prompt_text, *a, **k):
        sonuc = self._a.run(prompt_text, *a, **k)
        if sonuc.ok:
            sonuc.text = imla_raporu(sonuc.text, self._belge)
        return sonuc
