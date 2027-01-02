"""Veri koruma: hakemlere (yani seçtiğiniz sağlayıcılara) gitmemesi gereken veriler.

Desenler kullanıcı tarafından tanımlanır: config → data_guard.patterns (ör. bir veri setinin adı,
bir müşteri kodu, "gizli"). Paket hiçbir deseni varsayılan olarak içermez.
- Desenlerden biri geçen satırlar gösterilir ve açık onay istenir (metin
  bu adları yalnızca anıyor olabilir).
- Çok sayıda kimlik içeren tablo/CSV benzeri satırlar varsa (ör. müşteri numaraları) bunlar da gösterilir ve
  açık onay istenir; sıradan bir sayı tablosu da bu kurala uyabilir, karar kullanıcınındır.
- Bütün roller bu bilgisayardaki yerel modeldeyse (Ollama) metin bilgisayardan çıkmaz; denetim yapılmaz.

Görünmez karakter uyarısı (gorunmez.py) bundan ayrıdır: veri koruma kapalıyken ve yerel modelde de sorulur, çünkü
konu verinin nereye gittiği değil, modelin kullanıcının görmediği bir şeyi okumasıdır.
"""
from __future__ import annotations

import dataclasses
import re

from . import gorunmez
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
    def tablo_suphesi(self) -> bool:
        """Kimlik tablosuna benzeyen satır sayısı sınırı aştı mı (onay istenir)."""
        return len(self.table_rows) >= TABLE_ROW_LIMIT

    @property
    def needs_confirmation(self) -> bool:
        return bool(self.pattern_hits) or self.tablo_suphesi


# Metni bu bilgisayardan çıkarmayan araçlar. Sahte (demo) araç bilerek dışarıda: demoda da denetim görünsün.
YEREL_ARACLAR = frozenset({"ollama"})


def yalniz_yerel(cfg: dict) -> bool:
    """Metni alacak bütün roller (açık hakemler, editör, düzeltici, açık bağımsız hakem) yerel modelde mi?"""
    roller = [r for r in cfg.get("reviewers") or [] if isinstance(r, dict) and r.get("enabled", True)]
    roller += [cfg.get("editor"), cfg.get("reviser")]
    h = cfg.get("holdout")
    if isinstance(h, dict) and h.get("enabled"):
        roller.append(h)
    return bool(roller) and all(isinstance(r, dict) and r.get("adapter") in YEREL_ARACLAR for r in roller)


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


_UZUN_SAYI = re.compile(r"\d{5,}")
MASKE = "•••"


def maskele(satir: str, patterns: list[str] | None = None, uzunluk: int = 160) -> str:
    """Uyarıda satır gösterilirken korunan desen ve uzun sayılar gizlenir: uyarı, korunan veriyi ekrana ve
    günlüklere yeniden yazmaz; kullanıcı satır numarasıyla yeri bulur."""
    if patterns:
        satir = re.sub("|".join(re.escape(p) for p in patterns), MASKE, satir, flags=re.I)
    satir = _UZUN_SAYI.sub(MASKE, satir)
    return satir if len(satir) <= uzunluk else satir[:uzunluk] + "…"


def _gorunmez_sor(texts: dict[str, str], assume_yes: bool, ask, out) -> bool:
    bulgular = gorunmez.tara(texts)
    if not bulgular:
        return True
    out(gorunmez.baslik())
    for satir in gorunmez.satirlar(bulgular):
        out(f"  {satir}")
    out(gorunmez.aciklama())
    if assume_yes:
        out(_("  (--yes verildi, devam ediliyor)", "  (--yes supplied, continuing)"))
        return True
    answer = ask(_("Metin bu karakterlerle birlikte, olduğu gibi gönderilsin mi? [evet/HAYIR] ",
                   "Send the text as it is, with these characters? [yes/NO] "))
    return answer.strip().lower() in ("evet", "e", "yes", "y")


def check_inputs(texts: dict[str, str], cfg: dict, *, assume_yes: bool = False,
                 ask=input, out=print, yeniden_oku=None) -> bool:
    """True → devam edilebilir. texts: {etiket: metin}. yeniden_oku: verilirse, soru sorulduktan sonra metinler bir
    kez daha okunur; soru açıkken değişen metin onaylanmış sayılmaz."""
    soruldu = []

    def sor(soru: str) -> str:
        soruldu.append(soru)
        try:
            return ask(soru)
        except EOFError:                  # girdi kapalı (ör. başka bir programdan çalıştırıldı): yanıt yok, onay yok
            out("")
            return ""
    if not _gorunmez_sor(texts, assume_yes, sor, out) or not _veri_sor(texts, cfg, assume_yes, sor, out):
        return False
    if soruldu and yeniden_oku is not None and yeniden_oku() != texts:
        out(_("Metin siz yanıtlarken değişti; onay geçersiz. Komutu yeniden çalıştırın.",
              "The text changed while you were answering; the confirmation is void. Run the command again."))
        return False
    return True


def _veri_sor(texts: dict[str, str], cfg: dict, assume_yes: bool, ask, out) -> bool:
    guard = cfg.get("data_guard") or {}
    if not guard.get("enabled", True) or yalniz_yerel(cfg):
        return True
    ok = True
    for name, text in texts.items():
        rep = scan(text, guard.get("patterns") or [])
        if rep.tablo_suphesi:
            out(_(f"VERİ KORUMA: {name} içinde {len(rep.table_rows)} tablo/CSV benzeri, uzun sayılı satır var "
                  f"(müşteri ya da kişi numarası olabilir). İlk satırlar:",
                  f"DATA GUARD: {name} contains {len(rep.table_rows)} table/CSV-like rows with long numbers "
                  f"(possibly customer or person IDs). First rows:"))
            for no, line in rep.table_rows[:5]:
                out(f"  {no}: {maskele(line, guard.get('patterns'), 120)}")
        if rep.pattern_hits:
            out(_(f"VERİ KORUMA: {name} içinde korunan desenler geçiyor:",
                  f"DATA GUARD: {name} contains protected patterns:"))
            for no, line in rep.pattern_hits[:20]:
                out(f"  {no}: {maskele(line, guard.get('patterns'))}")
        if rep.needs_confirmation:
            if assume_yes:
                out(_("  (--yes verildi, devam ediliyor)", "  (--yes supplied, continuing)"))
                continue
            answer = ask(_("Bu satırlar korunan veri içermiyor ve seçili sağlayıcılara gönderilebilir mi? [evet/HAYIR] ",
                           "Are these lines free of protected data and safe to send to the selected providers? [yes/NO] "))
            ok = ok and answer.strip().lower() in ("evet", "e", "yes", "y")
            if not ok:
                return False
    return ok
