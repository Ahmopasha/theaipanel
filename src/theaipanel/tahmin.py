"""İnceleme başlamadan önce çağrı ve süre tahmini.

Çağrı sayısı ayarlardan hesaplanır (kesindir): bir turda her etkin hakem bir kez, editör bir kez çağrılır; onaylanan
madde varsa düzeltici de bir kez çalışır. Süre ise bu bilgisayardaki önceki çalışmaların kullanım kayıtlarından
(`kullanim.jsonl`) tahmin edilir: aynı rol, araç ve modelin başarılı çağrılarının ortancası. Geçmiş yoksa süre
söylenmez; yalnızca zaman aşımı üst sınırı verilir. Hiçbir model çağrılmaz.
"""
from __future__ import annotations

import pathlib
import re
import statistics

from .dil import _

EN_COK_CALISMA = 30          # süre için bakılan en yeni çalışma sayısı
_DENEME = re.compile(r"\.try\d+$")


def _rol(kayit: dict) -> str | None:
    if kayit.get("rol") == "bagimsiz":
        return None
    etiket = _DENEME.sub("", str(kayit.get("etiket") or ""))
    if etiket == "editor":
        return "editor"
    if etiket == "reviser":            # yalnızca olağan düzeltme (kısaltma ve ek çağrılar süreyi çarpıtır)
        return "reviser"
    if re.fullmatch(r"[A-Z]{1,2}", etiket):
        return "reviewer"
    return None


def gecmis(kok: pathlib.Path | None) -> dict[tuple, list[float]]:
    """(rol, araç, model) ve (rol, araç, None) → başarılı çağrı süreleri (saniye)."""
    from . import kullanim
    from .performans import tum_calismalar
    sureler: dict[tuple, list[float]] = {}
    if kok is None:
        return sureler
    for run_dir in tum_calismalar(pathlib.Path(kok))[-EN_COK_CALISMA:]:
        try:
            kayitlar = list(kullanim.oku(run_dir))
        except (OSError, ValueError):
            continue
        for k in kayitlar:
            rol = _rol(k) if isinstance(k, dict) else None
            sure = k.get("sure_s") if rol else None
            if not k.get("ok") or not isinstance(sure, (int, float)) or sure <= 0:
                continue
            for anahtar in ((rol, k.get("adaptor"), k.get("model")), (rol, k.get("adaptor"), None)):
                sureler.setdefault(anahtar, []).append(float(sure))
    return sureler


def _ortanca(sureler: dict, rol: str, giris: dict | None) -> float | None:
    if not isinstance(giris, dict):
        return None
    for anahtar in ((rol, giris.get("adapter"), giris.get("model")), (rol, giris.get("adapter"), None)):
        if sureler.get(anahtar):
            return float(statistics.median(sureler[anahtar]))
    return None


def hesapla(cfg: dict, kok: pathlib.Path | None = None, *, max_rounds: int | None = None,
            bagimsiz: bool | None = None) -> dict:
    """{"hakem", "ilk_tur_cagri", "tur_cagri", "en_cok_tur", "en_cok_cagri", "ilk_tur_s", "duzeltme_s",
    "bilinmeyen", "ust_sinir_s"}. Süreler geçmiş yoksa None; "bilinmeyen" geçmişi olmayan rollerdir."""
    hakemler = [r for r in cfg.get("reviewers") or [] if isinstance(r, dict) and r.get("enabled", True)]
    tur = int(max_rounds or cfg.get("max_rounds") or 1)
    h = cfg.get("holdout") if isinstance(cfg.get("holdout"), dict) else {}
    son_sinav = bool(h.get("enabled")) if bagimsiz is None else bool(bagimsiz)
    n = len(hakemler)
    sureler = gecmis(kok)
    hakem_s = [_ortanca(sureler, "reviewer", r) for r in hakemler]
    editor_s = _ortanca(sureler, "editor", cfg.get("editor"))
    reviser_s = _ortanca(sureler, "reviser", cfg.get("reviser"))
    bilinmeyen = [str(r.get("id") or r.get("adapter")) for r, s in zip(hakemler, hakem_s) if s is None]
    if editor_s is None:
        bilinmeyen.append(_("editör", "editor"))
    # Hakemler paralel çalışır: turun süresini en yavaş hakem belirler; editör onlardan sonra çalışır.
    ilk_tur = (max(hakem_s) + editor_s) if hakem_s and None not in hakem_s and editor_s is not None else None
    zaman = cfg.get("timeouts") or {}
    return {"hakem": n, "ilk_tur_cagri": n + 1, "tur_cagri": n + 2, "en_cok_tur": tur,
            "en_cok_cagri": tur * (n + 2) + (1 if son_sinav else 0), "son_sinav": son_sinav,
            "ilk_tur_s": ilk_tur, "duzeltme_s": reviser_s, "bilinmeyen": bilinmeyen,
            "ust_sinir_s": (zaman.get("reviewer") or 0) + (zaman.get("editor") or 0) or None}


def satirlar(t: dict) -> list[str]:
    """Kullanıcıya gösterilen tahmin (komut satırı, web onayı, ajan araçları aynı metni kullanır)."""
    from .performans import sure_yaz
    out = [_(f"Tahmin: ilk tur {t['ilk_tur_cagri']} model çağrısı ({t['hakem']} hakem ve editör). Kabul ettiğiniz "
             f"madde olursa düzeltici bir kez daha çağrılır.",
             f"Estimate: the first round makes {t['ilk_tur_cagri']} model calls ({t['hakem']} reviewer(s) and the "
             f"editor). If you accept any item, the reviser is called once more.")]
    son = _(" ve bağımsız hakem için 1", " plus 1 for the holdout reviewer") if t.get("son_sinav") else ""
    out.append(_(f"Bütün çalışma en çok {t['en_cok_tur']} tur sürer: yeniden denemeler dışında en çok "
                 f"{t['en_cok_cagri']} çağrı (tur başına {t['tur_cagri']}{son}). Çoğu çalışma daha erken biter.",
                 f"The whole work takes at most {t['en_cok_tur']} round(s): at most {t['en_cok_cagri']} calls "
                 f"excluding retries ({t['tur_cagri']} per round{son}). Most works finish earlier."))
    if t["ilk_tur_s"] is not None:
        duzeltme = (_(f"; düzeltme yaklaşık {sure_yaz(t['duzeltme_s'])}", f"; the revision takes about {sure_yaz(t['duzeltme_s'])}")
                    if t["duzeltme_s"] is not None else "")
        out.append(_(f"Süre: ilk turun karar adımına gelmesi yaklaşık {sure_yaz(t['ilk_tur_s'])} sürer{duzeltme} "
                     f"(bu bilgisayardaki önceki çalışmalarınızın ortancası; metin uzadıkça süre artar).",
                     f"Time: the first round reaches the decision step in about {sure_yaz(t['ilk_tur_s'])}{duzeltme} "
                     f"(median of your earlier works on this computer; longer texts take longer)."))
    else:
        ust = (_(f" En kötü durumda zaman aşımı sınırı {sure_yaz(t['ust_sinir_s'])}.",
                 f" In the worst case the timeout limit is {sure_yaz(t['ust_sinir_s'])}.") if t.get("ust_sinir_s") else "")
        out.append(_(f"Süre: bu modellerle daha önce tamamlanmış bir çağrı kaydı olmadığı için tahmin verilemiyor; "
                     f"bir tur genellikle birkaç dakika sürer.{ust}",
                     f"Time: there is no record of an earlier completed call with these models, so no estimate "
                     f"can be given; a round usually takes a few minutes.{ust}"))
    return out


def metin(cfg: dict, kok: pathlib.Path | None = None, **kw) -> str:
    return "\n".join(satirlar(hesapla(cfg, kok, **kw)))
