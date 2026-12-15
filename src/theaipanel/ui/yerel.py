"""Web arayüzünün Yerel modeller sayfası: Ollama'yı kurmak, başlatmak, model indirmek, silmek ve kaldırmak.

Uzun işler (kurulum, indirme, kaldırma) arka planda bir iş parçacığında yürür; sayfa durumu yoklar. Aynı anda tek iş
çalışır. Değiştiren her istek `onay: true` ister: arayüz önce boyutu söyleyen bir onay penceresi gösterir.
"""
from __future__ import annotations

import threading
import time

from .. import yerel_model as ym
from ..dil import _
from ..hizmet.hatalar import HizmetHatasi as ApiHatasi


class YerelIsler:
    def __init__(self):
        self._kilit = threading.Lock()
        self.is_: dict | None = None

    def durum(self) -> dict | None:
        with self._kilit:
            return dict(self.is_) if self.is_ else None

    def _guncelle(self, **alanlar):
        with self._kilit:
            if self.is_ is not None:
                self.is_.update(alanlar)

    def baslat(self, eylem: str, model: str | None, gorev) -> dict:
        with self._kilit:
            if self.is_ and self.is_["durum"] == "suruyor":
                raise ApiHatasi(409, _("Başka bir yerel model işi sürüyor; bitmesini bekleyin.",
                                       "Another local model job is running; wait for it to finish."))
            self.is_ = {"eylem": eylem, "model": model, "durum": "suruyor", "ileti": "", "tamam": 0, "toplam": 0,
                        "basladi": time.time()}
            kopya = dict(self.is_)

        def calistir():
            try:
                sonuc = gorev()
                self._guncelle(durum="bitti", ileti=sonuc or "")
            except ym.YerelHata as e:
                self._guncelle(durum="hata", ileti=str(e))
            except Exception as e:                       # beklenmeyen hata: sayfa askıda kalmasın
                self._guncelle(durum="hata", ileti=f"{type(e).__name__}: {e}")

        threading.Thread(target=calistir, name=f"theaipanel-yerel-{eylem}", daemon=True).start()
        return kopya

    def ilerleme(self, durum_metni: str, tamam: int, toplam: int):
        self._guncelle(ileti=durum_metni, tamam=tamam, toplam=toplam)


def _model(govde: dict) -> str:
    try:
        return ym.model_adi_dogrula((govde or {}).get("model"))
    except ym.YerelHata as e:
        raise ApiHatasi(422, str(e), alan="model") from None


def _onayli(govde: dict) -> None:
    if (govde or {}).get("onay") is not True:
        raise ApiHatasi(400, _("onay gerekli", "confirmation required"))


def bilgi(cfg: dict, isler: YerelIsler) -> dict:
    d = ym.durum(cfg)
    for m in d.get("modeller") or []:
        m["kullanan"] = ym.rollerde_kullanilan(cfg, m["ad"])
    d["is"] = isler.durum()
    d["onerilen"] = list(ym.ONERILEN)
    plan = ym.kaldirma_plani()
    d["kaldirilabilir"] = plan["yontem"] in ("brew", "winget", "app") and plan["panelin"]
    d["panelin_degil"] = plan["yontem"] != "yok" and not plan["panelin"]
    return d


def api(yontem: str, p: list[str], govde, cfg: dict, isler: YerelIsler) -> tuple[int, dict]:
    if yontem == "GET" and p == ["yerel"]:
        return 200, bilgi(cfg, isler)
    if yontem != "POST" or len(p) != 2:
        raise ApiHatasi(404, _("bilinmeyen adres", "unknown address"))
    eylem = p[1]
    try:
        if eylem == "ozet":                     # indirmeden önce: boyut, boş disk, bellek, uyarılar
            return 200, ym.indirme_ozeti(_model(govde))
        if eylem == "baslat":
            return 200, ym.baslat(cfg)
        if eylem == "kur":
            _onayli(govde)
            if ym.kurulum_plani()["yontem"] in ("kurulu",):
                return 200, {"durum": "kurulu"}

            def kur():
                ym.kur(lambda *_a, **_k: None, etkilesimli=False)
                ym.baslat(cfg)
                return _("Ollama kuruldu ve çalışıyor.", "Ollama is installed and running.")
            return 202, isler.baslat("kur", None, kur)
        if eylem == "indir":
            _onayli(govde)
            ad = _model(govde)

            def indir():
                ym.indir(cfg, ad, isler.ilerleme)
                uyari = ym.sablon_uyarisi(cfg, ad)
                return _(f"{ad} indirildi.", f"{ad} is downloaded.") + (f" {uyari}" if uyari else "")
            return 202, isler.baslat("indir", ad, indir)
        if eylem == "sil":
            _onayli(govde)
            ad = _model(govde)
            ym.sil(cfg, ad)
            return 200, {"silindi": ad}
        if eylem == "kaldir":
            _onayli(govde)
            modelleri_de = (govde or {}).get("modeller") is True

            def kaldir():
                return " ".join(ym.kaldir(lambda *_a, **_k: None, modelleri_de=modelleri_de, cfg=cfg)) or \
                    _("Ollama kaldırıldı.", "Ollama was uninstalled.")
            return 202, isler.baslat("kaldir", None, kaldir)
    except ym.YerelHata as e:
        raise ApiHatasi(422, str(e)) from None
    raise ApiHatasi(404, _("bilinmeyen adres", "unknown address"))
