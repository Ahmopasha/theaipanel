"""Görünmez karakter denetimi: ekranda görünmeyen ama modelin okuduğu karakterler.

Sıfır genişlikli karakterler, yazı yönünü çeviren denetim karakterleri ve Unicode etiket karakterleri bir metne
başka bir yerden kopyalanırken istemeden girebilir; biri onlarla metnin içine görünmeyen bir yönerge de saklayabilir.
Denetim metni değiştirmez ve saklı olanı çözüp göstermez: yalnızca kaç tane, hangi satırda ve hangi karakter olduğunu
söyler. Karar kullanıcınındır; onayı, uyarıyı gösteren metnin özetine (`iz`) bağlıdır.

Yanlış alarm verilmeyen durumlar: dosya başındaki BOM, emojiyi birleştiren ZWJ, bu karakterleri yazımı gereği kullanan
diller (Arapça, Farsça, Hint ve Güneydoğu Asya yazıları, Moğolca), sağdan sola satırlardaki yön işaretleri, bölge
bayrakları, iki harf arasındaki isteğe bağlı tire ve bölünmez boşluk.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata

from .dil import _

MAX_SATIR = 10                      # bir karakter için gösterilen en çok satır numarası

_ETIKET = (0xE0000, 0xE007F)
_VS_EK = (0xE0100, 0xE01EF)
# Denetlenen karakterler. Burada olmayan karakter hiç incelenmez (ör. U+00A0 bölünmez boşluk, sekme, satır sonu).
_ADAY = re.compile(
    "[\x00-\x08\x0e-\x1f\x7f-\x84\x86-\x9f\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f"
    "\u202a-\u202e\u2060-\u206f\u2800\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffb"
    "\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e007f\U000e0100-\U000e01ef]")
_SATIR_SONU = re.compile(r"\r\n|\r|\n")
_YON_ISARETI = "\u200e\u200f\u061c"

# Birleştirici ve ayırıcıları (ZWJ, ZWNJ, sıfır genişlikli boşluk) yazımı gereği kullanan yazılar.
_BIRLESTIREN_YAZILAR = (
    (0x0600, 0x08FF), (0x0900, 0x0DFF), (0x0E00, 0x0FFF), (0x1000, 0x109F), (0x1780, 0x18AF), (0x1900, 0x1CFF),
    (0xA840, 0xA87F), (0xA880, 0xA8FF), (0xA900, 0xAADF), (0xABC0, 0xABFF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFE),
    (0x10A00, 0x10FFF), (0x11000, 0x11FFF), (0x1E900, 0x1E95F))
_MOGOLCA = ((0x1800, 0x180A), (0x1810, 0x18AF))
_EMOJI = ((0x2190, 0x21FF), (0x2300, 0x23FF), (0x2460, 0x27BF), (0x2900, 0x297F), (0x2B00, 0x2BFF),
          (0x1F000, 0x1FAFF))
_CJK = ((0x2E80, 0x2FDF), (0x3000, 0x303F), (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF), (0x20000, 0x3FFFF))
# Bölge bayrakları (İngiltere, İskoçya, Galler): siyah bayrak + etiket harfleri + bitiş etiketi.
_BOLGE_BAYRAGI = re.compile("\U0001f3f4(?:" + "|".join(
    "".join(chr(0xE0000 + ord(h)) for h in kod) for kod in ("gbeng", "gbsct", "gbwls")) + ")\U000e007f")


def _icinde(ch: str, araliklar) -> bool:
    return bool(ch) and any(a <= ord(ch) <= b for a, b in araliklar)


def _emoji(ch: str) -> bool:
    return _icinde(ch, _EMOJI) or ch in ("\ufe0f", "\u20e3", "\U000e007f")


def _sagdan_sola(satir: str) -> bool:
    """Satırda sağdan sola yazılan harf var mı (Arapça, İbranice…)?"""
    return any(unicodedata.bidirectional(ch) in ("R", "AL") for ch in satir if ch not in "\u200f\u061c")


def _olagan(metin: str, i: int) -> bool:
    """Bu karakter bulunduğu yerde yazımın olağan parçası mı (uyarı gerekmez)? Yön işaretlerine `bul` bakar."""
    ch, once, sonra = metin[i], metin[i - 1:i], metin[i + 1:i + 2]
    kod = ord(ch)
    if ch == "\ufeff":
        return i == 0
    if ch == "\u00ad":
        return once.isalpha() and sonra.isalpha()
    if ch == "\u200d" and _emoji(once) and _icinde(sonra, _EMOJI):
        return True
    if ch in "\u200b\u200c\u200d":
        return _icinde(once, _BIRLESTIREN_YAZILAR) or _icinde(sonra, _BIRLESTIREN_YAZILAR)
    if 0x180B <= kod <= 0x180F:
        return _icinde(once, _MOGOLCA) or _icinde(sonra, _MOGOLCA)
    if kod in (0x17B4, 0x17B5):
        return _icinde(once, ((0x1780, 0x17FF),))
    if kod in (0x115F, 0x1160):
        return _icinde(once, ((0x1100, 0x11FF), (0xA960, 0xA97F))) or _icinde(sonra, ((0x1100, 0x11FF),))
    if ch == "\u2800":
        return _icinde(once, ((0x2801, 0x28FF),)) or _icinde(sonra, ((0x2801, 0x28FF),))
    if 0xFE00 <= kod <= 0xFE0F:                # görünüş seçici: görünen bir karaktere bağlı tek bir tane olağandır
        return bool(once) and not once.isspace() and not _ADAY.match(once)
    if _VS_EK[0] <= kod <= _VS_EK[1]:
        return _icinde(once, _CJK)
    return False


def _adi(kod: int) -> tuple[str, str]:
    """(gösterilecek kod, ad)."""
    if _ETIKET[0] <= kod <= _ETIKET[1]:
        return "U+E0000–U+E007F", _("gizli etiket karakteri", "hidden tag character")
    if _VS_EK[0] <= kod <= _VS_EK[1]:
        return "U+E0100–U+E01EF", _("ek görünüş seçici", "supplementary variation selector")
    if 0xFE00 <= kod <= 0xFE0F:
        return "U+FE00–U+FE0F", _("görünüş seçici", "variation selector")
    adlar = {
        0x00AD: _("isteğe bağlı tire", "soft hyphen"),
        0x034F: _("birleştirici (CGJ)", "combining grapheme joiner"),
        0x061C: _("Arapça yön işareti", "Arabic letter mark"),
        0x200B: _("sıfır genişlikli boşluk", "zero width space"),
        0x200C: _("sıfır genişlikli ayırıcı (ZWNJ)", "zero width non-joiner"),
        0x200D: _("sıfır genişlikli birleştirici (ZWJ)", "zero width joiner"),
        0x200E: _("soldan sağa işareti", "left-to-right mark"),
        0x200F: _("sağdan sola işareti", "right-to-left mark"),
        0x202A: _("soldan sağa gömme", "left-to-right embedding"),
        0x202B: _("sağdan sola gömme", "right-to-left embedding"),
        0x202C: _("yön değişikliğinin sonu", "pop directional formatting"),
        0x202D: _("zorla soldan sağa yazma", "left-to-right override"),
        0x202E: _("zorla sağdan sola yazma", "right-to-left override"),
        0x2060: _("sözcük birleştirici", "word joiner"),
        0x2066: _("soldan sağa yalıtım", "left-to-right isolate"),
        0x2067: _("sağdan sola yalıtım", "right-to-left isolate"),
        0x2068: _("ilk harfe göre yön yalıtımı", "first strong isolate"),
        0x2069: _("yön yalıtımının sonu", "pop directional isolate"),
        0x2800: _("boş Braille karakteri", "blank Braille pattern"),
        0xFEFF: _("metnin ortasında BOM", "byte order mark inside the text"),
    }
    if kod in adlar:
        ad = adlar[kod]
    elif kod in (0x115F, 0x1160, 0x3164, 0xFFA0):
        ad = _("boş Hangul karakteri", "Hangul filler")
    elif kod < 0xA0:
        ad = _("denetim karakteri", "control character")
    else:
        ad = _("görünmez biçim karakteri", "invisible format character")
    return f"U+{kod:04X}", ad


def _grup(kod: int) -> int:
    """Aynı adla gösterilen aralıklar tek satırda toplanır."""
    for a, b in (_ETIKET, _VS_EK, (0xFE00, 0xFE0F)):
        if a <= kod <= b:
            return a
    return kod


def bul(metin: str) -> list[tuple[int, int]]:
    """(satır numarası, karakter kodu) listesi; metindeki sırayla."""
    bulunan: list[tuple[int, int]] = []
    bayrak = {i for m in _BOLGE_BAYRAGI.finditer(metin) for i in range(*m.span())}
    satir, bas = 1, 0                    # bulunan karakterin satır numarası ve o satırın başladığı yer
    yon: dict[int, bool] = {}            # satır başı → satırda sağdan sola yazı var mı
    sonlar = _SATIR_SONU.finditer(metin)
    sonraki = next(sonlar, None)
    for m in _ADAY.finditer(metin):
        i = m.start()
        while sonraki is not None and sonraki.end() <= i:
            satir, bas = satir + 1, sonraki.end()
            sonraki = next(sonlar, None)
        if metin[i] in _YON_ISARETI:     # sağdan sola yazılan satırda olağandır
            if bas not in yon:
                yon[bas] = _sagdan_sola(metin[bas:sonraki.start() if sonraki else len(metin)])
            if yon[bas]:
                continue
        elif i in bayrak or _olagan(metin, i):
            continue
        bulunan.append((satir, ord(metin[i])))
    return bulunan


def tara(metinler: dict[str, str | None]) -> list[dict]:
    """Görünmez karakter bulunan her metin için {"ad", "sayi", "karakterler": [{"kod", "sayi", "satirlar"}]}."""
    sonuc = []
    for ad, metin in metinler.items():
        bulunan = bul(metin or "")
        if not bulunan:
            continue
        gruplar: dict[int, list[int]] = {}
        for satir, kod in bulunan:
            gruplar.setdefault(_grup(kod), []).append(satir)
        sonuc.append({"ad": ad, "sayi": len(bulunan), "karakterler": [
            {"kod": kod, "sayi": len(s), "satirlar": sorted(set(s))} for kod, s in gruplar.items()]})
    return sonuc


def iz(metinler: dict[str, str | None], bulgular: list[dict]) -> str:
    """Uyarının gösterildiği metinlerin özeti: onay tam olarak bu içeriğe bağlıdır."""
    ozetler = {b["ad"]: hashlib.sha256((metinler[b["ad"]] or "").encode("utf-8", "surrogatepass")).hexdigest()
               for b in bulgular}
    return hashlib.sha256(json.dumps(ozetler, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def baslik() -> str:
    return _("GÖRÜNMEZ KARAKTER: metinde ekranda görünmeyen ama modellerin okuduğu karakterler var.",
             "INVISIBLE CHARACTERS: the text contains characters you cannot see but the models read.")


def aciklama() -> str:
    return _("Çoğu zaman kopyalarken istemeden gelir; içine gizli bir yönerge de saklanmış olabilir. Panel metninizi "
             "değiştirmez: temizlemek için durun, satırları düzeltip yeniden deneyin.",
             "They usually come along by accident when copying, but they can also hide an instruction. The panel does "
             "not change your text: to clean it, stop, fix the lines and try again.")


def satirlar(bulgular: list[dict], adlar: dict[str, str] | None = None) -> list[str]:
    """Bulguların düz metin satırları. Karakterin kendisi yazılmaz, saklı metin çözülmez."""
    s = []
    for b in bulgular:
        s.append(f"{(adlar or {}).get(b['ad'], b['ad'])}: " + _(f"{b['sayi']} görünmez karakter",
                                                              f"{b['sayi']} invisible characters"))
        for k in b["karakterler"]:
            kod, ad = _adi(k["kod"])
            nolar = k["satirlar"]
            liste = ", ".join(str(n) for n in nolar[:MAX_SATIR])
            if len(nolar) > MAX_SATIR:
                liste += _(f" ve {len(nolar) - MAX_SATIR} satır daha", f" and {len(nolar) - MAX_SATIR} more lines")
            s.append(f"  {k['sayi']} × {ad} ({kod}) · " + _(f"satır {liste}", f"line {liste}"))
    return s
