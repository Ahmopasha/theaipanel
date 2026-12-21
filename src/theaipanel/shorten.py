"""Korunan cümleler ve kısaltma döngüsü.

Revizör her plan maddesi için eklediği ya da değiştirdiği cümleyi raporunda
`P-01 cümle: «...»` biçiminde verir. Orkestratör metinde gerçekten geçenleri
run_dir/protected.json'a kaydeder. Kısaltma normal revizyondan sonra ayrı bir
revizör çağrısıdır: hedef sınırın %5 altıdır, korunan cümleler revizöre verilir
ve her denemeden sonra orkestratör hem korunan cümleleri hem kelime sayısını
kendisi kontrol eder.
"""
from __future__ import annotations

import difflib
import json
import math
import pathlib
import re

from .dil import _, istem
from .jsonx import write_json
from .length import count_words
from .quotes import normalize

REPORTED = re.compile(r"(P-\d+)\s+c[üu]mle\s*:\s*«(.+?)»", re.S)
TARGET_RATIO = 0.95
MAX_SHORTEN_CALLS = 3          # 1 kısaltma + sınır aşılıyorsa en fazla 2 deneme daha
MAX_PROTECTED_FAILURES = 2     # korunan cümle iki kez silinirse kısaltma uygulanmaz, kullanıcıya sorulur
SIMILAR = 0.6                  # eski korunan cümle ile yeni raporlanan cümle bu orandan benzerse "değiştirildi" sayılır
ORTAK_KELIME = 5               # ya da en az bu kadar ardışık kelimeyi paylaşıyorsa (onaylı madde cümleyi kısalttı)


def target_words(limit: int) -> int:
    return math.floor(limit * TARGET_RATIO)


def present(sentence: str, text: str) -> bool:
    return normalize(sentence) in normalize(text)


def _ortak_dizi(a: str, b: str) -> int:
    """İki cümlenin paylaştığı en uzun ardışık kelime dizisinin uzunluğu."""
    x, y = normalize(a).lower().split(), normalize(b).lower().split()
    m = difflib.SequenceMatcher(None, x, y, autojunk=False).find_longest_match(0, len(x), 0, len(y))
    return m.size


def benzer(eski: str, yeni: str) -> bool:
    """Onaylı bir maddenin raporladığı yeni cümle, eski korunan cümlenin yerine mi geçti?
    Karakter benzerliği kısaltmada düşük kalır (ör. gerekçesi başka yere taşınan cümle); bu yüzden ortak bir
    kelime dizisi de yeterli sayılır."""
    oran = difflib.SequenceMatcher(None, normalize(eski), normalize(yeni)).ratio()
    return oran >= SIMILAR or _ortak_dizi(eski, yeni) >= ORTAK_KELIME


def _skor(eski: str, yeni: str) -> tuple:
    return (_ortak_dizi(eski, yeni), difflib.SequenceMatcher(None, normalize(eski), normalize(yeni)).ratio())


def reported_sentences(report: str) -> list[tuple[str, str]]:
    return [(pid, " ".join(s.split())) for pid, s in REPORTED.findall(report)]


def _path(run_dir: pathlib.Path) -> pathlib.Path:
    return run_dir / "protected.json"


def load_protected(run_dir: pathlib.Path) -> list[dict]:
    p = _path(run_dir)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def save_protected(run_dir: pathlib.Path, entries: list[dict]) -> None:
    write_json(_path(run_dir), entries)


def update_protected(run_dir: pathlib.Path, n: int, approved: list[dict], report: str,
                     text: str) -> list[tuple[str, str]]:
    """Normal revizyondan sonra korunan cümle listesini günceller; [(bilgi|uyari, mesaj)] döndürür.
    Bu turda yeniden ele alınan kayıtların eski cümlelerinin yerine yenileri geçer. Başka bir kaydın
    korunan cümlesi metinde yoksa: bu turun raporlanan cümlelerinden birine benziyorsa onaylı bir maddeyle
    meşru biçimde değiştirilmiş sayılır (bilgi), değilse uyarı verilir. İkisinde de listeden düşer."""
    by_pid = {a["id"]: a for a in approved}
    touched = {a["ledger_id"] for a in approved}
    reported = reported_sentences(report)
    notes, keep = [], []
    for e in load_protected(run_dir):
        if e["ledger_id"] in touched:
            # Aynı kayıt bu turda yeniden ele alındı: yalnızca metinden gerçekten kalkan cümleler düşer.
            if present(e["sentence"], text):
                keep.append(e)
            continue
        if present(e["sentence"], text):
            keep.append(e)
            continue
        match = max(reported, default=None, key=lambda r: _skor(e["sentence"], r[1]))
        if match and benzer(e["sentence"], match[1]):
            notes.append(("bilgi", _(f"korunan cümle bu turda onaylı {match[0]} ile değiştirildi, listeden düştü "
                                     f"({e['plan_id']}, tur {e['round']}): «{e['sentence']}» → «{match[1]}»",
                                     f"protected sentence replaced by approved item {match[0]} and removed from the "
                                     f"list ({e['plan_id']}, round {e['round']}): «{e['sentence']}» → «{match[1]}»")))
        else:
            notes.append(("uyari", _(f"korunan cümle düzeltmeden sonra metinde yok ({e['plan_id']}, tur {e['round']}): "
                                     f"«{e['sentence']}»",
                                     f"protected sentence missing after revision ({e['plan_id']}, round {e['round']}): "
                                     f"«{e['sentence']}»")))
    warnings = []
    for pid, sentence in reported:
        a = by_pid.get(pid)
        if a is None:
            warnings.append(_(f"düzeltici bilinmeyen bir madde için cümle raporladı ({pid})",
                              f"reviser reported a sentence for an unknown item ({pid})"))
        elif not present(sentence, text):
            warnings.append(_(f"raporlanan cümle metinde birebir bulunamadı ({pid}): «{sentence}»",
                              f"reported sentence was not found verbatim in the draft ({pid}): «{sentence}»"))
        elif not any(k["sentence"] == sentence for k in keep):
            keep.append({"sentence": sentence, "ledger_id": a["ledger_id"], "plan_id": pid, "round": n})
    save_protected(run_dir, keep)
    return notes + [("uyari", w) for w in warnings]


def refresh_protected(run_dir: pathlib.Path, text: str) -> tuple[list[str], list[dict]]:
    """Kısaltmadan hemen önce: metinde bulunmayan korunan cümleleri listeden düşürür.
    (denetlenecek cümleler, düşenler)"""
    entries = load_protected(run_dir)
    keep = [e for e in entries if present(e["sentence"], text)]
    dropped = [e for e in entries if e not in keep]
    if dropped:
        save_protected(run_dir, keep)
    return [e["sentence"] for e in keep], dropped


def shorten(run_dir: pathlib.Path, n: int, text: str, item: dict, limit: int, revise, out=print,
            user_extra: str = "", target: int | None = None, tag: str = "-kisaltma",
            max_calls: int = MAX_SHORTEN_CALLS, action_fn=None) -> dict:
    """Kısaltma döngüsü. revise(items, draft, tag) -> yeni metin.
    action_fn(words, target, limit) -> eylem metni: görev tanımındaki sınır dışındaki bir neden için
    (düzeltmede büyüme payı aşıldığında sıkılaştırma) eylemin sözlerini değiştirir.
    Dönüş: {"status": ok | over_limit | protected_failed, "text", "missing", "calls", "words"}"""
    protected, dropped = refresh_protected(run_dir, text)
    for e in dropped:
        out(_(f"  kısaltma öncesi: korunan cümle metinde yok, listeden düştü ({e['plan_id']}, tur {e['round']}): "
              f"«{e['sentence']}»",
              f"  before shortening: protected sentence missing and removed from the list "
              f"({e['plan_id']}, round {e['round']}): «{e['sentence']}»"))
    target = target if target is not None else target_words(limit)
    current, failures, calls, missing = text, 0, 0, []
    while calls < max_calls:
        calls += 1
        words = count_words(current)
        pay = (istem("hedef %5 pay bırakır", "the target leaves a 5% margin") if target < limit
               else istem("hedef sınırın kendisi", "the target equals the limit"))
        action = istem(f"Taslağı en fazla {target} kelimeye kısalt (şu an {words}; görev tanımındaki sınır {limit}, {pay}). "
                       "Anlamı ve onaylı plan maddeleriyle eklenen bilgileri koru; tekrarları ve amaca hizmet etmeyen "
                       "ayrıntıyı çıkar.",
                       f"Shorten the draft to at most {target} words (currently {words}, with a brief limit of {limit}; "
                       f"{pay}). Preserve the meaning and information added by approved plan items. Remove repetition "
                       "and details that do not serve the purpose.")
        if action_fn is not None:
            action = action_fn(words, target, limit)
        if user_extra:
            action = f"{user_extra} {action}"
        attempt = dict(item, action=action, protected=protected)
        new = revise([attempt], current, f"{tag}{calls}")
        missing = [s for s in protected if not present(s, new)]
        if missing:
            failures += 1
            out(_(f"  kısaltma {calls}: {len(missing)} korunan cümle silindi; deneme geri alındı",
                  f"  shortening {calls}: {len(missing)} protected sentence(s) removed, attempt discarded"))
            if failures >= MAX_PROTECTED_FAILURES:
                return {"status": "protected_failed", "text": text, "missing": missing, "calls": calls,
                        "words": count_words(text), "dropped": dropped}
            continue
        current = new
        words = count_words(current)
        out(_(f"  kısaltma {calls}: {words} kelime (sınır {limit}, hedef {target})",
              f"  shortening {calls}: {words} words (limit {limit}, target {target})"))
        if words <= limit:
            return {"status": "ok", "text": current, "missing": [], "calls": calls, "words": words,
                    "dropped": dropped}
    return {"status": "over_limit", "text": current, "missing": missing, "calls": calls,
            "words": count_words(current), "dropped": dropped}
