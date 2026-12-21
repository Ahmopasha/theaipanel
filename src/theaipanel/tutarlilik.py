"""Düzelticinin beyanlarını metinle karşılaştıran tutarlılık denetimi (model çağırmaz).

Düzeltici her düzeltmeden sonra kısa bir rapor yazar ("P-01: uygulandi", "P-01 cümle: «...»"). Bu denetim raporu,
onaylı planı ve metnin önceki ile sonraki hâlini karşılaştırır; uyuşmayan yerleri yazara gösterir. Hiçbir şeyi
kendiliğinden geri almaz ya da düzeltmez: yalnızca "burada beyan ile metin uyuşmuyor, bakın" der.

Baktıkları:
- yazar_notu_yok: madde yazarın yanıtını bekliyordu (yanıt verilmedi) ama metne `[YAZAR: ...]` notu bırakılmadı;
  düzeltici bilgiyi kendisi yazmış, metin yanıt beklenen bir konuda kesin konuşuyor olabilir.
- yazar_notu_silindi: önceki turdan kalan bir `[YAZAR: ...]` notu, bu turda yanıt verilmediği hâlde silindi.
- celiskili_beyan: aynı madde için hem "uygulandı" hem "uygulanamadı" yazıldı.
- bilinmeyen_madde: raporda planda olmayan bir madde numarası var.
- beyansiz_degisiklik: düzeltici hiçbir maddeyi uyguladığını bildirmedi ama metin değişti.
- raporlanmayan_ekleme: metne, raporlanan cümlelerle açıklanamayan çok sayıda yeni cümle eklendi.

"Uygulandı deyip bildirdiği cümle metinde yok" durumu ayrıca izlenir (loop.madde_durumlari → doğrulanamadı).
"""
from __future__ import annotations

import re

from .dil import _
from .quotes import AUTHOR_MARKER, normalize
from .shorten import benzer, present, reported_sentences

_DURUM = re.compile(r"^\s*[-*]?\s*(P-[A-Za-z0-9-]+)\s*:\s*(uygulanamad[ıi]|uygulanmad[ıi]|not applied|failed|"
                    r"uygulad[ıi]m|uyguland[ıi]|applied)\b", re.I | re.M)
_CUMLE = re.compile(r"(?<=[.!?…])(?<!\d\.)\s+|\n+")     # "1. madde" gibi sıra sayılarında bölünmez
_OLUMSUZ = ("uygulanamad", "uygulanmad", "not applied", "failed")
EN_AZ_KELIME = 4               # bundan kısa parçalar (başlık, liste imi) cümle sayılmaz
EKLEME_ESIGI = 2               # madde başına bu kadardan fazla raporlanmayan yeni cümle uyarı verir
EN_COK_ORNEK = 3


def _cumleler(metin: str) -> list[str]:
    out = []
    for parca in _CUMLE.split(metin):
        duz = normalize(parca).lstrip("#-*>| ").strip()
        if len(duz.split()) >= EN_AZ_KELIME:
            out.append(duz)
    return out


def _beyanlar(rapor: str) -> dict[str, set[str]]:
    beyan: dict[str, set[str]] = {}
    for pid, sonuc in _DURUM.findall(rapor or ""):
        beyan.setdefault(pid, set()).add("uygulanamadi" if sonuc.lower().startswith(_OLUMSUZ) else "uygulandi")
    return beyan


def denetle(rapor: str, maddeler: list[dict], once: str, sonra: str) -> list[dict]:
    """[{"kod", "madde" (plan no ya da None), "mesaj"}]: beyan ile metnin uyuşmadığı yerler."""
    bulgular: list[dict] = []

    def ekle(kod: str, madde: str | None, tr: str, en: str) -> None:
        bulgular.append({"kod": kod, "madde": madde, "mesaj": _(tr, en)})

    plan = {m["id"]: m for m in maddeler}
    beyan = _beyanlar(rapor)
    onceki_notlar, sonraki_notlar = AUTHOR_MARKER.findall(once), AUTHOR_MARKER.findall(sonra)

    for pid, sonuclar in sorted(beyan.items()):
        if pid not in plan:
            ekle("bilinmeyen_madde", pid,
                 f"{pid}: düzeltici onayladığınız planda olmayan bir madde için sonuç bildirdi.",
                 f"{pid}: the reviser reported a result for an item that is not in the approved plan.")
        elif len(sonuclar) > 1:
            ekle("celiskili_beyan", pid,
                 f"{pid} ({plan[pid]['ledger_id']}): düzeltici aynı madde için hem \"uygulandı\" hem \"uygulanamadı\" "
                 f"yazdı. Panel maddeyi uygulanmamış sayıyor; değişiklik dökümünde kendiniz bakın.",
                 f"{pid} ({plan[pid]['ledger_id']}): the reviser reported the same item as both applied and not "
                 f"applied. The panel treats it as not applied; check the diff yourself.")

    # Yanıtı beklenen maddeler: plan "bilgi yoksa [YAZAR: soru] notu bırak" der.
    yanitsiz = [m for m in maddeler if m.get("author_question") and not str(m.get("author_input") or "").strip()]
    yeni_notlar = [n for n in sonraki_notlar if n not in onceki_notlar]
    beyanli = [m for m in yanitsiz if "uygulandi" in beyan.get(m["id"], set())]
    eksik, eslesen = [], 0
    for m in beyanli:
        soru = normalize(str(m["author_question"]))[:40].lower()
        if soru and any(soru in n.lower() for n in yeni_notlar):
            eslesen += 1
        else:
            eksik.append(m)
    # Sorusu birebir bulunmayan maddeler: yeni notların sözleri değişmiş olabilir; artan not sayısı kadarı sayılmaz.
    for m in eksik[max(len(yeni_notlar) - eslesen, 0):]:
        ekle("yazar_notu_yok", m["id"],
             f"{m['id']} ({m['ledger_id']}): bu madde sizin yanıtınızı bekliyordu (\"{m['author_question']}\") ve yanıt "
             f"verilmedi; düzeltici uyguladığını bildirdi ama metne [YAZAR: ...] notu bırakmadı. Metin, sizin "
             f"vermediğiniz bir bilgiyi kesinmiş gibi yazıyor olabilir.",
             f"{m['id']} ({m['ledger_id']}): this item was waiting for your answer (\"{m['author_question']}\") and "
             f"none was given; the reviser reported it as applied but left no [YAZAR: ...] note. The text may state "
             f"as fact something you did not provide.")

    yanitli = sum(1 for m in maddeler if str(m.get("author_input") or "").strip())
    silinen = [n for n in onceki_notlar if n not in sonraki_notlar]
    for n in silinen[yanitli:]:
        ekle("yazar_notu_silindi", None,
             f"Önceki turdan kalan {n} notu silindi ama bu turda o konuda yanıt verilmedi. Metin, yanıtınız olmadan "
             f"kesinleştirilmiş olabilir.",
             f"The note {n} left from an earlier round was removed although no answer was given this round. The "
             f"text may have been finalised without your answer.")

    if once != sonra and maddeler and not any("uygulandi" in s for s in beyan.values()):
        ekle("beyansiz_degisiklik", None,
             "Düzeltici hiçbir maddeyi uyguladığını bildirmedi ama metin değişti. Değişiklik plan dışı olabilir; "
             "değişiklik dökümünü okuyun.",
             "The reviser did not report any item as applied, yet the text changed. The change may be outside the "
             "plan; read the diff.")

    raporlanan = [c for _pid, c in reported_sentences(rapor or "")]
    eski = set(_cumleler(once))
    aciklanamayan = [c for c in _cumleler(sonra)
                     if c not in eski and not any(present(c, r) or present(r, c) or benzer(r, c) for r in raporlanan)]
    if maddeler and len(aciklanamayan) > EKLEME_ESIGI * len(maddeler):
        ornek = "; ".join(f"«{c[:120]}»" for c in aciklanamayan[:EN_COK_ORNEK])
        ekle("raporlanmayan_ekleme", None,
             f"Metne {len(aciklanamayan)} yeni cümle eklendi; düzeltici bunları raporunda bildirmedi "
             f"({len(maddeler)} onaylı madde vardı). Plan dışı ekleme olabilir. Örnekler: {ornek}",
             f"{len(aciklanamayan)} new sentences were added that the reviser did not report "
             f"({len(maddeler)} approved item(s)). They may be outside the plan. Examples: {ornek}")
    return bulgular


def satirlar(bulgular: list[dict]) -> list[str]:
    """Düzeltme raporuna eklenen bölüm (bulgu yoksa boş)."""
    if not bulgular:
        return []
    return ["", _("## Tutarlılık denetimi", "## Consistency check"), "",
            _("Panel, düzelticinin raporunu metnin önceki ve sonraki hâliyle karşılaştırdı. Aşağıdaki yerlerde beyan "
              "ile metin uyuşmuyor; panel hiçbirini kendiliğinden değiştirmedi.",
              "The panel compared the reviser's report with the text before and after. Report and text disagree "
              "in the places below; the panel changed none of them on its own."), "",
            *[f"- {b['mesaj']}" for b in bulgular], ""]
