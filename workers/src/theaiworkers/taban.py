"""Panelin ortak çekirdeğine tek bağlantı noktası: sürüm denetimi burada yapılır."""
from __future__ import annotations

GEREKEN_CEKIRDEK = 1

try:
    from theaipanel import cekirdek as c
except ImportError as e:          # panel yok ya da 0.11.1'den eski (çekirdek yok)
    raise SystemExit("theaiworkers, theaipanel 0.12.0 ya da daha yenisini gerektirir: pipx install theaipanel "
                     f"(ayrıntı: {e})") from e

if getattr(c, "CEKIRDEK_SURUMU", None) != GEREKEN_CEKIRDEK:
    raise SystemExit(f"theaiworkers, panelin çekirdek sürümü {GEREKEN_CEKIRDEK} ile çalışır; kurulu panel "
                     f"{getattr(c, 'PANEL_SURUMU', '?')} çekirdek {getattr(c, 'CEKIRDEK_SURUMU', '?')} veriyor. "
                     "İkisini birlikte güncelleyin.")

if not hasattr(c, "Urun"):         # çekirdek 1 ama 0.12.0'dan eski panel: kurulum ve tanılama adları yok
    raise SystemExit(f"theaiworkers, theaipanel 0.12.0 ya da daha yenisini gerektirir; kurulu panel "
                     f"{getattr(c, 'PANEL_SURUMU', '?')}. Güncelleyin: pipx upgrade theaipanel")

_ = c._
istem = c.istem
kisi = c.kisi

__all__ = ["c", "_", "istem", "kisi"]
