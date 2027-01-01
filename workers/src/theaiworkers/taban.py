"""Panelin ortak çekirdeğine tek bağlantı noktası: sürüm denetimi burada yapılır."""
from __future__ import annotations

GEREKEN_CEKIRDEK = 1

try:
    from theaipanel import cekirdek as c
except ImportError as e:          # panel yok ya da 0.11.1'den eski (çekirdek yok)
    raise SystemExit("theaiworkers, theaipanel 0.15.0 ya da daha yenisini gerektirir: pipx install theaipanel "
                     f"(ayrıntı: {e})") from e

if getattr(c, "CEKIRDEK_SURUMU", None) != GEREKEN_CEKIRDEK:
    raise SystemExit(f"theaiworkers, panelin çekirdek sürümü {GEREKEN_CEKIRDEK} ile çalışır; kurulu panel "
                     f"{getattr(c, 'PANEL_SURUMU', '?')} çekirdek {getattr(c, 'CEKIRDEK_SURUMU', '?')} veriyor. "
                     "İkisini birlikte güncelleyin.")

def _yeni_panel() -> bool:
    kod = getattr(getattr(c, "hazir_satiri", None), "__code__", None)
    return hasattr(c, "Urun") and hasattr(c, "guncelle") and hasattr(c, "gorunmez") and hasattr(c, "ilk_izlenim") and kod is not None and "baslik" in kod.co_varnames


if not _yeni_panel():
    # çekirdek 1 ama 0.15.0'dan eski panel: görünmez karakter denetimi, ilk izlenim satırı, güncelleme ya da VS Code
    # onay sekmesinin hazır satırı yok
    raise SystemExit(f"theaiworkers, theaipanel 0.15.0 ya da daha yenisini gerektirir; kurulu panel "
                     f"{getattr(c, 'PANEL_SURUMU', '?')}. Güncelleyin: pipx upgrade theaipanel")

_ = c._
istem = c.istem
kisi = c.kisi

__all__ = ["c", "_", "istem", "kisi"]
