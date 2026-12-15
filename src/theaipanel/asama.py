"""Çalışmanın aşaması: run.json'da tek alan ("asama") ve o aşamanın bilgisi.

Eskiden aşama, run.json'daki bekleme kayıtlarından hangisinin bulunduğundan çıkarılırdı (awaiting_* ve
bitis_asamasi); aynı anda birden fazlası kalabiliyordu. Artık geçişler yalnız `ayarla` ile yapılır: önceki
aşamanın kaydı silinir, yenisinin kaydı ve adı yazılır. Bilgi kayıtları aynı anahtarlarda tutulur; böylece eski
sürümlerin yazdığı run.json da okunur (`oku`, "asama" alanı yoksa kayıtlardan çıkarır).
"""
from __future__ import annotations

import enum


class Asama(str, enum.Enum):
    TUR = "tur"                              # sıradaki adım panelin: hakem turu ya da karar adımı
    HAKEM_EKSIK = "hakem_eksik"              # asgari hakem raporu gelmedi
    KARAR_BEKLIYOR = "karar_bekliyor"        # metin değişmedi, açık kritik/önemli madde var
    YAZAR_BILGISI = "yazar_bilgisi"          # maddeler yalnızca yazarın bilgisini bekliyor
    KISALTMA = "kisaltma"                    # kısaltma korunan cümleleri sildi; karar bekleniyor
    BRIEF_BEKLIYOR = "brief_bekliyor"        # görev tanımının yeni sürümü incelenmedi
    BITIS_KISALTMASI = "bitis_kisaltmasi"    # son taslak sınırı aşıyor; kısaltma yapılamadı
    SON_DENETIM = "son_denetim"              # bitiş aşaması (bağımsız hakem, son kabul) sürüyor ya da yarıda kaldı
    SON_KABUL = "son_kabul"                  # kullanıcının son kabulü bekleniyor
    BITTI = "bitti"


# Aşamanın bilgisini taşıyan run.json anahtarı (eski sürümlerle aynı adlar).
ANAHTAR = {
    Asama.SON_KABUL: "awaiting_final_acceptance",
    Asama.KARAR_BEKLIYOR: "awaiting_decision",
    Asama.YAZAR_BILGISI: "awaiting_author",
    Asama.BRIEF_BEKLIYOR: "awaiting_brief_review",
    Asama.KISALTMA: "awaiting_shortening",
    Asama.BITIS_KISALTMASI: "awaiting_final_length",
    Asama.HAKEM_EKSIK: "awaiting_reviewers",
    Asama.SON_DENETIM: "bitis_asamasi",
}
BEKLEME_ANAHTARLARI = tuple(ANAHTAR.values())     # sıra: eski run.json'da birden fazlası varsa öncelik


def oku(meta: dict) -> tuple[Asama, dict | None]:
    """(aşama, bilgi). "asama" alanı yoksa (eski run.json) bekleme kayıtlarından çıkarılır."""
    if meta.get("finished"):
        return Asama.BITTI, None
    try:
        asama = Asama(meta.get("asama"))
    except ValueError:
        asama = None
    if asama is not None and asama not in (Asama.TUR, Asama.BITTI) and meta.get(ANAHTAR[asama]):
        return asama, meta[ANAHTAR[asama]]
    for a, anahtar in ANAHTAR.items():
        if meta.get(anahtar):
            return a, meta[anahtar]
    return Asama.TUR, None


def ayarla(meta: dict, asama: Asama, bilgi: dict | None = None) -> dict:
    """Aşama geçişi (meta yerinde değişir; yazmak çağıranındır). Önceki aşamanın kaydı kalmaz."""
    for anahtar in BEKLEME_ANAHTARLARI:
        meta.pop(anahtar, None)
    if asama in ANAHTAR:
        if not isinstance(bilgi, dict):
            raise ValueError(f"{asama.value} aşamasının bilgisi gerekli")
        meta[ANAHTAR[asama]] = bilgi
    meta["asama"] = asama.value
    return meta
