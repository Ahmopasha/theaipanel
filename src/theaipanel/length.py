"""Uzunluk sınırı: brief'ten okunur, her turda orkestratör denetler.

Sınır aşılırsa defterde kaynağı "orkestrator" olan major bir kayıt açılır (ya da
güncellenir) ve kapıya bir kısaltma plan maddesi eklenir. Taslak sınıra inince
kayıt çözülür. Editör bu kaydı değiştiremez (ledger.apply_editor atlar).
"""
from __future__ import annotations

import math
import re

from .dil import _, istem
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
