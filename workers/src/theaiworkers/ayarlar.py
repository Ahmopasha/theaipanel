"""Yapılandırma: panelin yapılandırması (CLI yolları, veri koruma desenleri, kullanım sınırları, yalıtım kökü) ile
TheAIWorkers'ın kendi görev klasörü.

Görevler panelin çalışmalarından ayrı bir klasörde tutulur: birini kaldırmak ötekinin kayıtlarına dokunmaz."""
from __future__ import annotations

import os
import pathlib

from .taban import c

VARSAYILAN_GOREV_KLASORU = "~/theaiworkers-gorevler"
ISCI_SURESI = 1500           # saniye; panelin düzeltici süresiyle aynı
DANISMAN_SURESI = 1500
YONETICI_SURESI = 1500


def yukle(yol: str | None = None) -> dict:
    cfg = c.load_config(yol, allow_missing=True)
    w = cfg.get("workers") if isinstance(cfg.get("workers"), dict) else {}
    cfg["workers"] = w
    return cfg


def gorev_klasoru(cfg: dict) -> pathlib.Path:
    ham = os.environ.get("THEAIWORKERS_DIR") or (cfg.get("workers") or {}).get("dir") or VARSAYILAN_GOREV_KLASORU
    return pathlib.Path(c.expand(str(ham))).resolve()


def sure(cfg: dict, rol: str) -> float:
    sureler = (cfg.get("workers") or {}).get("timeouts") or {}
    varsayilan = {"isci": ISCI_SURESI, "danisman": DANISMAN_SURESI, "yonetici": YONETICI_SURESI}[rol]
    try:
        return float(sureler.get(rol) or varsayilan)
    except (TypeError, ValueError):
        return float(varsayilan)
