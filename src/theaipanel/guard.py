"""Veri koruma: hakemlere (yani seçtiğiniz sağlayıcılara) gitmemesi gereken veriler.

Desenler kullanıcı tarafından tanımlanır: config → data_guard.patterns (ör. bir veri setinin adı,
bir müşteri kodu, "gizli"). Paket hiçbir deseni varsayılan olarak içermez.
- Desenlerden biri geçen satırlar gösterilir ve açık onay istenir (metin
  bu adları yalnızca anıyor olabilir).
- Çok sayıda kimlik içeren tablo/CSV benzeri satırlar varsa hiç çalıştırılmaz.
"""
from __future__ import annotations

import dataclasses
import re

from .dil import _

# Tablo/CSV benzeri bir satır: ayraçla bölünmüş ve en az bir uzun sayısal alan.
_SPLIT = re.compile(r"[,;\t|]")
_ID_FIELD = re.compile(r"^\s*\d{5,}\s*$")
TABLE_ROW_LIMIT = 5


@dataclasses.dataclass
class GuardReport:
    pattern_hits: list[tuple[int, str]]  # (satır no, satır)
    table_rows: list[tuple[int, str]]

    @property
    def blocked(self) -> bool:
        return len(self.table_rows) >= TABLE_ROW_LIMIT

    @property
    def needs_confirmation(self) -> bool:
        return bool(self.pattern_hits)


def scan(text: str, patterns: list[str]) -> GuardReport:
    rx = re.compile("|".join(re.escape(p) for p in patterns), re.I) if patterns else None
    hits, rows = [], []
    for no, line in enumerate(text.splitlines(), 1):
        if rx and rx.search(line):
            hits.append((no, line.strip()))
        fields = _SPLIT.split(line)
        if len(fields) >= 3 and sum(bool(_ID_FIELD.match(f)) for f in fields) >= 1:
            rows.append((no, line.strip()))
    return GuardReport(hits, rows)


def check_inputs(texts: dict[str, str], cfg: dict, *, assume_yes: bool = False,
                 ask=input, out=print) -> bool:
    """True → devam edilebilir. texts: {etiket: metin}."""
    guard = cfg.get("data_guard") or {}
    if not guard.get("enabled", True):
        return True
    ok = True
    for name, text in texts.items():
        rep = scan(text, guard.get("patterns") or [])
        if rep.blocked:
            out(_(f"VERI KORUMA: {name} icinde {len(rep.table_rows)} tablo/CSV benzeri kimlik satiri var; "
                  f"calistirilmiyor. Ilk satirlar:",
                  f"DATA GUARD: {name} contains {len(rep.table_rows)} table/CSV-like rows with identifiers. "
                  f"Run blocked. First rows:"))
            for no, line in rep.table_rows[:5]:
                out(f"  {no}: {line[:120]}")
            return False
        if rep.needs_confirmation:
            out(_(f"VERI KORUMA: {name} icinde korunan desenler geciyor:",
                  f"DATA GUARD: {name} contains protected patterns:"))
            for no, line in rep.pattern_hits[:20]:
                out(f"  {no}: {line[:160]}")
            if assume_yes:
                out(_("  (--yes verildi, devam ediliyor)", "  (--yes supplied, continuing)"))
                continue
            answer = ask(_("Bu satirlar korunan veri icermiyor ve secili saglayicilara gonderilebilir mi? [evet/HAYIR] ",
                           "Are these lines free of protected data and safe to send to the selected providers? [yes/NO] "))
            ok = ok and answer.strip().lower() in ("evet", "e", "yes", "y")
            if not ok:
                return False
    return ok
