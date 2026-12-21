"""Uzunluk sınırı: brief'ten okunur, her turda orkestratör denetler.

Sınır aşılırsa defterde kaynağı "orkestrator" olan major bir kayıt açılır (ya da
güncellenir) ve kapıya bir kısaltma plan maddesi eklenir. Taslak sınıra inince
kayıt çözülür. Editör bu kaydı değiştiremez (ledger.apply_editor atlar).
"""
from __future__ import annotations

import math
import re

from .dil import istem
from .quotes import AUTHOR_MARKER

# Türkçe ("Uzunluk sınırı: 450 kelime") ve İngilizce ("Length limit: 450 words") biçimler.
_INLINE = re.compile(r"(?:[Uu]zunluk\s+s[ıi]n[ıi]r[ıi](?:\s*\(kelime\))?|[Ll]ength\s+limit(?:\s*\(words\))?)"
                     r"\s*:\s*(\d+)")
_HEADING = re.compile(r"^#+\s*(?:[Uu]zunluk\s+s[ıi]n[ıi]r[ıi]|[Ll]ength\s+limit(?:\s*\(words\))?\s*$)")
_NUMBER_LINE = re.compile(r"^\s*(\d+)\s*(?:kelime|words?)?\s*\.?\s*$")

SHORTEN_ACTION = ("Taslağı en fazla {target} kelimeye kısalt (şu an {words}; brief'teki sınır {limit}, hedef %5 pay "
                  "bırakır). Anlamı ve onaylı plan maddeleriyle eklenen bilgileri koru; tekrarları ve amaca hizmet "
                  "etmeyen ayrıntıyı çıkar.")
_SHORTEN_ACTION_EN = ("Shorten the draft to at most {target} words (currently {words}, with a brief limit of {limit} "
                      "and a 5% margin in the target). Preserve the meaning and information added by approved plan "
                      "items. Remove repetition and details that do not serve the purpose.")


def parse_word_limit(brief: str) -> int | None:
    """'Uzunluk sınırı: 450 kelime' satırı ya da '## Uzunluk sınırı (kelime)' başlığının altındaki sayı."""
    m = _INLINE.search(brief)
    if m:
        return int(m.group(1))
    lines = brief.splitlines()
    for i, line in enumerate(lines):
        if _HEADING.match(line):
            for nxt in lines[i + 1:]:
                if nxt.startswith("#"):
                    return None
                m = _NUMBER_LINE.match(nxt)
                if m:
                    return int(m.group(1))
    return None


def count_words(text: str) -> int:
    """[YAZAR: ...] işaretleri hariç kelime sayısı."""
    return len(AUTHOR_MARKER.sub(" ", text).split())


def length_note(limit: int | None, words: int, ledger_id: str | None = None, *, editor: bool = False) -> str:
    if not limit:
        return istem("Görev tanımında uzunluk sınırı yok.", "The brief sets no word limit.")
    note = istem(f"Görev tanımındaki uzunluk sınırı en fazla {limit} kelime; bu taslak {words} kelime "
                 f"([YAZAR] işaretleri hariç).",
                 f"The brief sets a limit of {limit} words. This draft is {words} words long "
                 f"(excluding [YAZAR] markers).")
    if editor:
        rec = f" ({ledger_id})" if ledger_id else ""
        note += istem(f" Uzunluğu orkestratör madde listesinde ayrı bir kayıtla{rec} izliyor ve gerekirse kısaltma maddesini "
                      f"kendisi ekliyor. Yalnızca uzunlukla ilgili bulguları 'orkestratör kaydında izleniyor' "
                      f"gerekçesiyle reddet. Her bulgu bir kayda bağlanmak zorunda olduğu için: ",
                      f" The orchestrator tracks length in a separate ledger record{rec} and adds a shortening item "
                      f"if needed. Reject findings only about length with the rationale 'tracked in the orchestrator "
                      f"record'. Every finding must be linked to a record: ")
        if ledger_id:
            note += istem(f"bu bulguları items'ta {ledger_id} kaydına decision: ret ile bağla (merged_from); "
                          f"{ledger_id}'yi resolved'a yazma.",
                          f"link these findings to {ledger_id} in items with decision: ret (merged_from). "
                          f"Do not list {ledger_id} in resolved.")
        else:
            note += istem("bu bulgular için yeni bir kayıt aç (is_new: true), decision: ret ver ve bulguları "
                          "merged_from'una yaz; bu kaydı resolved'a yazma.",
                          "create a new record for these findings (is_new: true), set decision: ret, and list the "
                          "findings in merged_from. Do not list the record in resolved.")
    return note


def growth_budget(words: int, items: int, growth: dict | None) -> int | None:
    """Bir düzeltmeden sonra metnin en fazla kaç kelime olabileceği (büyüme payı). None: denetim kapalı.

    Pay, onaylı madde başına `words_per_item` kelimedir; uzun metinlerde metnin `min_ratio` oranı daha
    büyükse o geçerlidir. Görev tanımındaki uzunluk sınırı bundan ayrıdır: onu kısaltma maddesi ve bitiş
    denetimi izler; bu pay yalnızca tek bir düzeltmenin metni ne kadar büyütebileceğini sınırlar."""
    if not growth or items <= 0:
        return None
    per_item = int(growth.get("words_per_item") or 0)
    ratio = float(growth.get("min_ratio") or 0)
    if per_item <= 0 and ratio <= 0:
        return None
    return words + max(items * per_item, math.ceil(words * ratio))


def budget_note(words: int, budget: int | None, limit: int | None) -> str:
    """Düzeltici istemine giren uzunluk bölümü (pay yoksa boş)."""
    if budget is None:
        return ""
    sinir = (istem(f" Görev tanımındaki uzunluk sınırı {limit} kelimedir.", f" The brief sets a limit of {limit} words.")
             if limit else "")
    return istem(
        f"## Uzunluk payı\n\nTaslak şu an {words} kelime ([YAZAR] işaretleri hariç).{sinir} Bu düzeltmeden sonra "
        f"metin en fazla {budget} kelime olmalı. Panel kelimeleri kendisi sayar; pay aşılırsa eklediklerini "
        f"sıkılaştırman istenir. Bu yüzden her maddeyi en az kelimeyle uygula.",
        f"## Length budget\n\nThe draft is {words} words long (excluding [YAZAR] markers).{sinir} After this revision "
        f"the text must be at most {budget} words. The panel counts the words itself; if the budget is exceeded you "
        f"will be asked to tighten what you added. Apply every item with as few words as possible.")


def length_record(ledger: list[dict]) -> dict | None:
    return next((e for e in ledger if e.get("source") == "orkestrator" and e["category"] == "uzunluk"), None)


def check_length(ledger: list[dict], n: int, words: int, limit: int | None, new_id: str,
                 blocking_severity: str = "major") -> dict | None:
    """Defteri günceller. Sınır aşıldıysa (ve kullanıcı daha önce reddetmediyse) kısaltma plan maddesini
    döndürür: {ledger_id, title, severity, action, location}."""
    rec = length_record(ledger)
    if not limit:
        if rec and rec["status"] in ("acik", "beklemede"):  # brief'in yeni sürümünde sınır kaldırıldı
            rec["status"] = "cozuldu"
            _hist(rec, n).update(raised_by=["orkestrator"], editor_decision="cozuldu",
                                 rationale=istem("Görev tanımında artık uzunluk sınırı yok.",
                                                 "The brief no longer sets a word limit."))
        return None
    title = istem(f"Uzunluk sınırı aşıldı: {words}/{limit}", f"Word limit exceeded: {words}/{limit}")  # deftere ve istemlere girer
    if words <= limit:
        if rec and rec["status"] in ("acik", "beklemede"):
            rec["status"] = "cozuldu"
            _hist(rec, n).update(raised_by=["orkestrator"], editor_decision="cozuldu",
                                 rationale=istem(f"Taslak {words} kelime; sınır {limit}.",
                                                 f"The draft is {words} words long. The limit is {limit}."))
        return None
    user_rejected = rec is not None and any(h.get("user_decision") == "ret" for h in rec["history"])
    if rec is None:
        rec = {"id": new_id, "first_round": n, "title": title, "severity": blocking_severity,
               "category": "uzunluk", "status": "acik", "source": "orkestrator", "history": []}
        ledger.append(rec)
        ledger.sort(key=lambda e: e["id"])
    values = {"limit": limit, "words": words, "target": math.floor(limit * 0.95)}
    # Defter editör istemine, döndürülen madde ise kapı dosyalarına girer.
    plan = {"action": istem(SHORTEN_ACTION, _SHORTEN_ACTION_EN).format(**values),
            "location": istem("Tüm metin", "Entire draft"), "author_input_needed": None}
    rec["title"] = title
    h = _hist(rec, n)
    h.update(raised_by=["orkestrator"], editor_decision=None,
             rationale=istem(f"Taslak {words} kelime; görev tanımındaki sınır {limit}.",
                             f"The draft is {words} words long. The brief sets a limit of {limit}."),
             oscillation=False, plan=plan)
    if user_rejected:
        h["rationale"] += istem(" Kullanıcı kısaltmayı daha önce reddetti; kayıt yeniden açılmadı.",
                                " The author already rejected shortening. The record was kept closed.")
        return None
    rec["status"] = "acik"
    return {"ledger_id": rec["id"], "title": title, "severity": rec["severity"],
            "action": istem(SHORTEN_ACTION, _SHORTEN_ACTION_EN).format(**values),
            "location": istem("Tüm metin", "Entire draft")}


def _hist(e: dict, n: int) -> dict:
    for h in e["history"]:
        if h["round"] == n:
            return h
    h = {"round": n}
    e["history"].append(h)
    return h
