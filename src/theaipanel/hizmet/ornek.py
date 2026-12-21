"""Örnek çalışma: kurulumdan hemen sonra, hesap ve ayar gerektirmeden panelin akışını gösterir.

`theaipanel demo` ve web arayüzündeki "Örnek çalışmayı dene" düğmesi aynı işlevi kullanır. Çalışma, pakette gelen
kısa örnek metinle açılır ve genel ayarlarınız ne olursa olsun **deneme aracıyla** çalışır: bu ayar çalışmanın
kendi ayar dosyasına yazılır, gerçek model çağrılmaz, hiçbir yere veri gönderilmez, kotanızdan harcanmaz. Metin ve
görev tanımı pakettendir; bu yüzden veri koruma ve gönderim onayı sorulmaz."""
from __future__ import annotations

import pathlib

import yaml

from .. import round as rnd
from ..config import EXAMPLES_DIR, calisma_ayarlarini_yaz
from ..dil import _
from .hatalar import HataTuru, HizmetHatasi

AD = "ornek"
OLCUT = "genel"


def ayarlar(cfg: dict) -> dict:
    """Örnek çalışmanın kendi ayarları: bütün roller deneme aracında, bağımsız hakem kapalı, karar adımı elle."""
    sahte = yaml.safe_load((EXAMPLES_DIR / "config-sahte.yaml").read_text(encoding="utf-8"))
    return {"reviewers": sahte["reviewers"], "editor": sahte["editor"], "reviser": sahte["reviser"], "holdout": {},
            "max_rounds": int(cfg.get("max_rounds") or 5), "min_reviewers": sahte.get("min_reviewers", 2),
            "gate": "manual", "keep_awake": False}


def yalniz_deneme_araci(cfg: dict) -> bool:
    """Etkin ayarlarda deneme aracından başka bir araç var mı? (Örnek, gerçek model çağırmadan çalışmalıdır.)"""
    roller = [r for r in cfg.get("reviewers") or [] if r.get("enabled", True)]
    roller += [cfg.get(k) or {} for k in ("editor", "reviser")]
    if (cfg.get("holdout") or {}).get("adapter"):
        roller.append(cfg["holdout"])
    return all(r.get("adapter") == "sahte" for r in roller)


def olustur(cfg: dict) -> pathlib.Path:
    """Örnek çalışmanın klasörünü açar (metin, görev tanımı, kendi ayarları). İnceleme başlatmaz."""
    from ..sahiplik import isaretle
    pathlib.Path(rnd.runs_dir()).mkdir(parents=True, exist_ok=True)
    for _deneme in range(5):
        work = rnd.new_work_dir(AD)
        try:
            work.mkdir()
            break
        except FileExistsError:
            continue
    else:
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma klasörü oluşturulamadı; tekrar deneyin",
                                               "could not create the work folder; retry"))
    isaretle(work)
    (work / "metin.md").write_text((EXAMPLES_DIR / "ornek-metin.md").read_text(encoding="utf-8"), encoding="utf-8")
    (work / "brief.md").write_text((EXAMPLES_DIR / "ornek-brief.md").read_text(encoding="utf-8"), encoding="utf-8")
    calisma_ayarlarini_yaz(work, ayarlar(cfg))
    return work


def ilk_tur(work: pathlib.Path, cfg: dict, out) -> int:
    """Örneğin ilk turu. cfg: çalışmanın etkin ayarları (calisma_baglami); çağıran çalışma kilidini tutar."""
    from .calismalar import ilk_turu_baslat
    if not yalniz_deneme_araci(cfg):          # ayar dosyası arada değiştirilmişse gerçek model çağrılmaz
        out(_("Örnek çalışmanın ayarları değişmiş: deneme aracından başka bir araç seçili. Başlatılmadı.",
              "The example work's settings were changed: a tool other than the trial tool is selected. Not started."))
        return 3
    return ilk_turu_baslat(work, work / "metin.md", work / "brief.md", OLCUT, cfg, out)


def web_baslat(cfg: dict, isler) -> dict:
    """Web arayüzü ve ajan araçları: örneği açar, ilk turu arka planda başlatır."""
    from .calismalar import _is_baslat
    work = olustur(cfg)
    sonuc = _is_baslat(work, "review", lambda out, etkin: ilk_tur(work, etkin, out), isler, cfg)
    return {"ad": work.name, "is": sonuc["is"]}
