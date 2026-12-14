"""Panelin bu bilgisayara kendisinin kurduğu ve indirdiği şeylerin kaydı (`kurduklarim.json`, ayarlar klasöründe).

Panel yalnızca kendi kurduğunu kaldırır: Ollama'yı panel kurduysa `theaipanel ollama uninstall` onu kaldırabilir,
bir modeli panel indirdiyse `theaipanel ollama rm`, web'deki Sil düğmesi ve `--models` onu silebilir. Kullanıcının
kendi kurduğu Ollama'ya ve başka yollarla indirdiği modellere dokunulmaz. Bu kayıttan önceki sürümlerle kurulan ya da
indirilenler kayıtta yoktur; panel onları da kaldırmaz.

Biçim: {"ollama": {"yontem": "brew"|"winget"|"app"|"linux", "yol": "...", "tarih": "..."},
        "modeller": {"qwen3:8b": "2026-12-14T05:40:00"}}
"""
from __future__ import annotations

import json
import os
import pathlib
import tempfile
import time

from . import config

DOSYA_ADI = "kurduklarim.json"


def yol() -> pathlib.Path:
    return pathlib.Path(config.USER_CONFIG_DIR) / DOSYA_ADI


def oku() -> dict:
    try:
        veri = json.loads(yol().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return veri if isinstance(veri, dict) else {}


def _yaz(veri: dict) -> None:
    hedef = yol()
    hedef.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(prefix=".kurduklarim-", dir=hedef.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(gecici, hedef)
    except BaseException:
        pathlib.Path(gecici).unlink(missing_ok=True)
        raise


def _simdi() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def tam_ad(ad: str) -> str:
    """Ollama'nın listede gösterdiği ad: etiket yoksa ':latest' eklenir (hf.co/kisi/model da)."""
    return ad if ":" in ad.rsplit("/", 1)[-1] else ad + ":latest"


# --- Ollama ----------------------------------------------------------------------------------------------------------

def ollama_kaydet(yontem: str, kurulan_yol: str | None) -> None:
    veri = oku()
    veri["ollama"] = {"yontem": yontem, "yol": kurulan_yol or "", "tarih": _simdi()}
    _yaz(veri)


def ollama_kaydi() -> dict | None:
    k = oku().get("ollama")
    return k if isinstance(k, dict) and isinstance(k.get("yontem"), str) else None


def ollama_kaydini_sil() -> None:
    veri = oku()
    if veri.pop("ollama", None) is not None:
        _yaz(veri)


# --- modeller --------------------------------------------------------------------------------------------------------

def modeller() -> list[str]:
    m = oku().get("modeller")
    return sorted(k for k in m if isinstance(k, str)) if isinstance(m, dict) else []


def panelin_modeli_mi(ad: str) -> bool:
    return tam_ad(ad) in modeller()


def model_ekle(ad: str) -> None:
    veri = oku()
    m = veri.get("modeller") if isinstance(veri.get("modeller"), dict) else {}
    m[tam_ad(ad)] = _simdi()
    veri["modeller"] = m
    _yaz(veri)


def model_cikar(ad: str) -> None:
    veri = oku()
    m = veri.get("modeller")
    if isinstance(m, dict) and m.pop(tam_ad(ad), None) is not None:
        _yaz(veri)
