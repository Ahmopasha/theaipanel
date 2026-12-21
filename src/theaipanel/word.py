"""Word (.docx) belgesini Markdown'a, Markdown'ı Word belgesine çevirir. Ek paket gerektirmez (zipfile + xml).

Panel düz metinle çalışır; bu modül yalnızca giriş ve çıkışta köprüdür:
- Okuma (`docx_metni`): başlıklar, paragraflar, kalın ve italik, madde imli ve numaralı listeler, tablolar ve
  dipnotsuz düz metin Markdown'a çevrilir. Resimler, dipnotlar, yorumlar, izlenen değişiklikler, üstbilgi ve
  altbilgi alınmaz; kaç resmin atlandığı `DocxSonucu.atlanan_resim` ile bildirilir.
- Yazma (`docx_yaz`): Markdown'daki başlıklar, paragraflar, kalın, italik, satır içi kod, listeler, kod blokları,
  alıntılar ve tablolar sade bir Word belgesine yazılır. Belge Word, Pages, LibreOffice ve Google Docs'ta açılır.

Güvenlik: .docx bir zip arşividir. Yalnızca `word/document.xml` ve `word/numbering.xml` okunur; açılmış boyut
sınırlıdır (zip bombası), DTD ya da varlık tanımı içeren XML reddedilir, makrolu belge (.docm) kabul edilmez.
"""
from __future__ import annotations

import dataclasses
import io
import pathlib
import re
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from .dil import _

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
EN_COK_BAYT = 30 * 1024 * 1024          # açılmış document.xml için üst sınır
_Q = "{%s}" % W


class DocxHatasi(ValueError):
    """Belge okunamadı; ileti kullanıcıya gösterilir."""


@dataclasses.dataclass
class DocxSonucu:
    metin: str
    atlanan_resim: int = 0


def _xml(arsiv: zipfile.ZipFile, ad: str):
    try:
        bilgi = arsiv.getinfo(ad)
    except KeyError:
        return None
    if bilgi.file_size > EN_COK_BAYT:
        raise DocxHatasi(_("Word belgesi çok büyük; metni düz metin olarak kaydedip öyle verin.",
                           "The Word document is too large; save the text as plain text instead."))
    veri = arsiv.read(ad)
    if b"<!DOCTYPE" in veri or b"<!ENTITY" in veri:
        raise DocxHatasi(_("Word belgesi beklenmeyen bir yapı içeriyor (DTD); okunmadı.",
                           "The Word document has an unexpected structure (DTD); it was not read."))
    try:
        return ET.fromstring(veri)
    except ET.ParseError as e:
        raise DocxHatasi(_("Word belgesinin içeriği okunamadı (bozuk XML).",
                           "The content of the Word document could not be read (broken XML).")) from e


def _liste_turleri(arsiv: zipfile.ZipFile) -> dict[tuple[str, str], str]:
    """(numId, düzey) → "madde" | "numara" (numbering.xml)."""
    kok = _xml(arsiv, "word/numbering.xml")
    if kok is None:
        return {}
    soyut: dict[str, dict[str, str]] = {}
    for a in kok.iter(_Q + "abstractNum"):
        duzeyler = {}
        for lvl in a.iter(_Q + "lvl"):
            fmt = lvl.find(_Q + "numFmt")
            duzeyler[lvl.get(_Q + "ilvl", "0")] = "madde" if fmt is not None and fmt.get(_Q + "val") == "bullet" else "numara"
        soyut[a.get(_Q + "abstractNumId", "")] = duzeyler
    turler = {}
    for n in kok.iter(_Q + "num"):
        ref = n.find(_Q + "abstractNumId")
        for duzey, tur in soyut.get(ref.get(_Q + "val", "") if ref is not None else "", {}).items():
            turler[(n.get(_Q + "numId", ""), duzey)] = tur
    return turler


_ELLE_LISTE = re.compile(r"^(?:([•·▪◦‣])\s+|(\d{1,3})[.)]\t)")
_BASLIK = re.compile(r"^(?:heading|balk|başlık|baslik|überschrift|titre|ttulo|título)\s*([1-6])$", re.I)


def _baslik_duzeyi(stil: str) -> int:
    if stil.lower() in ("title", "konubal", "konubaşlığı"):
        return 1
    m = _BASLIK.match(stil.replace("-", "").replace("_", ""))
    return int(m.group(1)) if m else 0


def _acik(ozellik) -> bool:
    return ozellik is not None and ozellik.get(_Q + "val", "true") not in ("0", "false", "off")


def _calisma_metni(r) -> str:
    parcalar = []
    for c in r:
        if c.tag == _Q + "t":
            parcalar.append(c.text or "")
        elif c.tag == _Q + "tab":
            parcalar.append("\t")
        elif c.tag in (_Q + "br", _Q + "cr"):
            parcalar.append("\n")
        elif c.tag == _Q + "noBreakHyphen":
            parcalar.append("-")
    return "".join(parcalar)


_ES_ARALIKLI = ("courier", "consolas", "menlo", "monaco", "mono")


def _vurgula(metin: str, kalin: bool, italik: bool, kod: bool = False) -> str:
    if kod and metin.strip() and "`" not in metin and "\n" not in metin:
        on = metin[:len(metin) - len(metin.lstrip())]
        return f"{on}`{metin.strip()}`{metin[len(metin.rstrip()):]}"
    if not metin.strip() or not (kalin or italik):
        return metin
    on = metin[:len(metin) - len(metin.lstrip())]
    arka = metin[len(metin.rstrip()):]
    im = "***" if kalin and italik else "**" if kalin else "*"
    return f"{on}{im}{metin.strip()}{im}{arka}"


def _paragraf_metni(p, sayac: list[int], *, vurgu: bool = True) -> str:
    # Silinen metin (izlenen değişiklik) alınmaz; eklenen metin alınır.
    parcalar: list[tuple[str, bool, bool, bool]] = []

    def gez(dugum):
        for c in dugum:
            if c.tag == _Q + "r":
                if c.find(_Q + "drawing") is not None or c.find(_Q + "pict") is not None:
                    sayac[0] += 1
                rpr = c.find(_Q + "rPr")
                kalin = vurgu and rpr is not None and _acik(rpr.find(_Q + "b"))
                italik = vurgu and rpr is not None and _acik(rpr.find(_Q + "i"))
                yazi = rpr.find(_Q + "rFonts") if rpr is not None else None
                kod = vurgu and yazi is not None and any(a in (yazi.get(_Q + "ascii") or "").lower() for a in _ES_ARALIKLI)
                metin = _calisma_metni(c)
                if metin:
                    if parcalar and parcalar[-1][1:] == (kalin, italik, kod):
                        parcalar[-1] = (parcalar[-1][0] + metin, kalin, italik, kod)
                    else:
                        parcalar.append((metin, kalin, italik, kod))
            elif c.tag in (_Q + "hyperlink", _Q + "ins", _Q + "smartTag", _Q + "sdt", _Q + "sdtContent", _Q + "fldSimple"):
                gez(c)
    gez(p)
    return "".join(_vurgula(m, k, i, kod) for m, k, i, kod in parcalar).replace("\n", "  \n").strip()


def _tablo(tbl, sayac: list[int]) -> list[str]:
    satirlar = []
    for tr in tbl.findall(_Q + "tr"):
        hucreler = []
        for tc in tr.findall(_Q + "tc"):
            # Başlık satırı Markdown tablosunda zaten kalındır: vurgu işareti eklenmez.
            metin = " ".join(filter(None, (_paragraf_metni(p, sayac, vurgu=bool(satirlar)) for p in tc.iter(_Q + "p"))))
            hucreler.append(metin.replace("|", "\\|").replace("\n", " "))
        if hucreler:
            satirlar.append(hucreler)
    if not satirlar:
        return []
    genislik = max(len(s) for s in satirlar)
    satirlar = [s + [""] * (genislik - len(s)) for s in satirlar]
    out = ["| " + " | ".join(satirlar[0]) + " |", "|" + "---|" * genislik]
    out += ["| " + " | ".join(s) + " |" for s in satirlar[1:]]
    return out


def docx_metni(kaynak) -> DocxSonucu:
    """kaynak: dosya yolu ya da baytlar. Markdown metnini ve atlanan resim sayısını döndürür."""
    veri = kaynak if isinstance(kaynak, (bytes, bytearray)) else pathlib.Path(kaynak).read_bytes()
    try:
        arsiv = zipfile.ZipFile(io.BytesIO(veri))
    except zipfile.BadZipFile as e:
        raise DocxHatasi(_("Bu dosya bir Word belgesi (.docx) değil ya da bozuk. Eski .doc biçimi okunmaz; "
                           "Word'de \"Farklı Kaydet\" ile .docx olarak kaydedin.",
                           "This file is not a Word document (.docx) or it is damaged. The old .doc format is not "
                           "read; use \"Save As\" in Word to save it as .docx.")) from e
    with arsiv:
        if any(ad.lower().endswith("vbaproject.bin") for ad in arsiv.namelist()):
            raise DocxHatasi(_("Makro içeren Word belgesi kabul edilmez; makrosuz .docx olarak kaydedin.",
                               "Word documents with macros are not accepted; save as a macro-free .docx."))
        kok = _xml(arsiv, "word/document.xml")
        if kok is None:
            raise DocxHatasi(_("Bu dosyada Word belgesi içeriği yok (word/document.xml bulunamadı).",
                               "This file has no Word document content (word/document.xml is missing)."))
        listeler = _liste_turleri(arsiv)
    govde = kok.find(_Q + "body")
    sayac = [0]
    bloklar: list[str] = []
    liste: list[str] = []
    numara: dict[tuple[str, str], int] = {}

    ust_tur = [""]

    def listeyi_kapat():
        if liste:
            bloklar.append("\n".join(liste))
            liste.clear()
        ust_tur[0] = ""

    def listeye_ekle(tur: str, girinti: str, satir: str):
        # Madde imli liste ile numaralı liste art arda gelirse ayrı listelerdir (aralarına boş satır girer).
        if not girinti:
            if ust_tur[0] and ust_tur[0] != tur:
                listeyi_kapat()
            ust_tur[0] = tur
        liste.append(girinti + satir)

    for c in (govde if govde is not None else []):
        if c.tag == _Q + "tbl":
            listeyi_kapat()
            tablo = _tablo(c, sayac)
            if tablo:
                bloklar.append("\n".join(tablo))
            continue
        if c.tag != _Q + "p":
            continue
        ppr = c.find(_Q + "pPr")
        stil = ppr.find(_Q + "pStyle") if ppr is not None else None
        duzey = _baslik_duzeyi(stil.get(_Q + "val", "")) if stil is not None else 0
        metin = _paragraf_metni(c, sayac, vurgu=not duzey)
        numpr = ppr.find(_Q + "numPr") if ppr is not None else None
        if not metin:
            listeyi_kapat()
            numara.clear()
            continue
        if duzey:
            listeyi_kapat()
            bloklar.append("#" * duzey + " " + metin.replace("  \n", " "))
        elif numpr is not None:
            ilvl = numpr.find(_Q + "ilvl")
            nid = numpr.find(_Q + "numId")
            d = ilvl.get(_Q + "val", "0") if ilvl is not None else "0"
            anahtar = (nid.get(_Q + "val", "") if nid is not None else "", d)
            girinti = "  " * min(int(d) if d.isdigit() else 0, 6)
            if listeler.get(anahtar, "madde") == "numara":
                numara[anahtar] = numara.get(anahtar, 0) + 1
                listeye_ekle("numara", girinti, f"{numara[anahtar]}. {metin}")
            else:
                listeye_ekle("madde", girinti, f"- {metin}")
        elif m := _ELLE_LISTE.match(metin):
            # Liste biçimi yerine elle yazılmış madde imi ya da numara (bu modülün yazdığı belgeler de böyledir).
            sol = ppr.find(_Q + "ind") if ppr is not None else None
            sol_deger = sol.get(_Q + "left", "0") if sol is not None else "0"
            girinti = "  " * min(max(int(sol_deger) // 360 - 1, 0) if sol_deger.isdigit() else 0, 6)
            listeye_ekle("madde" if m.group(1) else "numara", girinti,
                         f"{'- ' if m.group(1) else m.group(2) + '. '}{metin[m.end():]}")
        else:
            listeyi_kapat()
            numara.clear()
            bloklar.append(metin)
    listeyi_kapat()
    return DocxSonucu("\n\n".join(bloklar).strip() + "\n" if bloklar else "", sayac[0])


# ------------------------------------------------------------------ yazma
_SATIR_ICI = re.compile(r"(\*\*\*.+?\*\*\*|\*\*.+?\*\*|(?<![\w*])\*[^*\s](?:.*?[^*\s])?\*(?![\w*])|`[^`]+`)")


def _calisma(metin: str, *, kalin=False, italik=False, kod=False) -> str:
    if not metin:
        return ""
    ozellik = ("<w:b/>" if kalin else "") + ("<w:i/>" if italik else "") + \
        ('<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/>' if kod else "")
    rpr = f"<w:rPr>{ozellik}</w:rPr>" if ozellik else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(metin)}</w:t></w:r>'


def _satir_ici(metin: str, *, kalin=False, italik=False) -> str:
    out = []
    for parca in _SATIR_ICI.split(metin):
        if not parca:
            continue
        if parca.startswith("***") and parca.endswith("***") and len(parca) > 6:
            out.append(_calisma(parca[3:-3], kalin=True, italik=True))
        elif parca.startswith("**") and parca.endswith("**") and len(parca) > 4:
            out.append(_calisma(parca[2:-2], kalin=True, italik=italik))
        elif parca.startswith("`") and parca.endswith("`") and len(parca) > 2:
            out.append(_calisma(parca[1:-1], kalin=kalin, italik=italik, kod=True))
        elif parca.startswith("*") and parca.endswith("*") and len(parca) > 2:
            out.append(_calisma(parca[1:-1], kalin=kalin, italik=True))
        else:
            out.append(_calisma(parca, kalin=kalin, italik=italik))
    return "".join(out)


def _p(icerik: str, *, stil: str | None = None, girinti: int = 0) -> str:
    ozellik = (f'<w:pStyle w:val="{stil}"/>' if stil else "") + (f'<w:ind w:left="{girinti}"/>' if girinti else "")
    return f"<w:p>{'<w:pPr>' + ozellik + '</w:pPr>' if ozellik else ''}{icerik}</w:p>"


_TABLO_AYRACI = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def _hucreler(satir: str) -> list[str]:
    return [h.strip().replace("\\|", "|") for h in re.split(r"(?<!\\)\|", satir.strip().strip("|"))]


def _tablo_xml(satirlar: list[list[str]]) -> str:
    kenar = "".join(f'<w:{k} w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
                    for k in ("top", "left", "bottom", "right", "insideH", "insideV"))
    out = [f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblBorders>{kenar}</w:tblBorders></w:tblPr>']
    for i, satir in enumerate(satirlar):
        out.append("<w:tr>" + "".join(f"<w:tc><w:tcPr><w:tcW w:w=\"0\" w:type=\"auto\"/></w:tcPr>"
                                      f"{_p(_satir_ici(h, kalin=i == 0))}</w:tc>" for h in satir) + "</w:tr>")
    return "".join(out) + "</w:tbl>" + _p("")


def _govde(markdown: str) -> str:
    out: list[str] = []
    satirlar = markdown.replace("\r\n", "\n").split("\n")
    paragraf: list[str] = []

    def kapat():
        if paragraf:
            out.append(_p(_satir_ici(" ".join(s.strip() for s in paragraf))))
            paragraf.clear()

    i = 0
    while i < len(satirlar):
        satir = satirlar[i]
        s = satir.strip()
        cit = re.match(r"^(```|~~~)", s)
        if cit:
            kapat()
            i += 1
            while i < len(satirlar) and not satirlar[i].strip().startswith(cit.group(1)):
                out.append(_p(_calisma(satirlar[i], kod=True), girinti=360))
                i += 1
            i += 1
            continue
        if not s:
            kapat()
        elif m := re.match(r"^(#{1,6})\s+(.*?)\s*#*$", s):
            kapat()
            out.append(_p(_satir_ici(m.group(2)), stil=f"Heading{len(m.group(1))}"))
        elif "|" in s and i + 1 < len(satirlar) and _TABLO_AYRACI.match(satirlar[i + 1]) and "-" in satirlar[i + 1]:
            kapat()
            tablo = [_hucreler(s)]
            i += 2
            while i < len(satirlar) and "|" in satirlar[i] and satirlar[i].strip():
                tablo.append(_hucreler(satirlar[i]))
                i += 1
            genislik = max(len(t) for t in tablo)
            out.append(_tablo_xml([t + [""] * (genislik - len(t)) for t in tablo]))
            continue
        elif m := re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", satir):
            kapat()
            duzey = min(len(m.group(1).replace("\t", "  ")) // 2, 6)
            im = "•" if m.group(2) in "-*+" else m.group(2)
            out.append(_p(_calisma(im + "\t") + _satir_ici(m.group(3)), girinti=360 * (duzey + 1)))
        elif s.startswith(">"):
            kapat()
            out.append(_p(_satir_ici(s.lstrip("> ").strip(), italik=True), girinti=540))
        elif re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s):
            kapat()
            out.append(_p(""))
        else:
            paragraf.append(satir)
        i += 1
    kapat()
    return "".join(out)


_TURLER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
           '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
           '<Default Extension="xml" ContentType="application/xml"/>'
           '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
           'wordprocessingml.document.main+xml"/>'
           '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
           'wordprocessingml.styles+xml"/></Types>')
_ILISKILER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
              'officeDocument" Target="word/document.xml"/></Relationships>')
_BELGE_ILISKILERI = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                     '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                     'relationships/styles" Target="styles.xml"/></Relationships>')


def _stiller() -> str:
    boyutlar = {1: 36, 2: 30, 3: 26, 4: 24, 5: 22, 6: 22}
    basliklar = "".join(
        f'<w:style w:type="paragraph" w:styleId="Heading{n}"><w:name w:val="heading {n}"/><w:basedOn w:val="Normal"/>'
        f'<w:next w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="{280 if n < 3 else 200}" w:after="100"/>'
        f'<w:outlineLvl w:val="{n - 1}"/></w:pPr><w:rPr><w:b/><w:sz w:val="{b}"/><w:szCs w:val="{b}"/></w:rPr></w:style>'
        for n, b in boyutlar.items())
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="22"/><w:szCs w:val="22"/>'
            '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="288" w:lineRule="auto"/>'
            '</w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
            f'{basliklar}</w:styles>')


def docx_baytlari(markdown: str) -> bytes:
    """Markdown metninden sade bir Word belgesi (baytlar). Aynı metin her zaman aynı baytları verir."""
    belge = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             f'<w:document xmlns:w="{W}"><w:body>{_govde(markdown)}'
             '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1417" w:right="1417" w:bottom="1417" '
             'w:left="1417" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as arsiv:
        for ad, icerik in (("[Content_Types].xml", _TURLER), ("_rels/.rels", _ILISKILER),
                           ("word/document.xml", belge), ("word/styles.xml", _stiller()),
                           ("word/_rels/document.xml.rels", _BELGE_ILISKILERI)):
            bilgi = zipfile.ZipInfo(ad, date_time=(2026, 1, 1, 0, 0, 0))      # sabit tarih: çıktı yinelenebilir
            bilgi.compress_type = zipfile.ZIP_DEFLATED
            arsiv.writestr(bilgi, icerik)
    return tampon.getvalue()


def docx_yaz(markdown: str, hedef) -> pathlib.Path:
    hedef = pathlib.Path(hedef)
    hedef.write_bytes(docx_baytlari(markdown))
    return hedef
