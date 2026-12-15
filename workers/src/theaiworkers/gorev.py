"""Görev kaydı: `<görev klasörü>/<tarih>_<ad>/gorev.json` ve yanındaki dosyalar.

    gorev.json      durum kaydı (tek yazıcı: bu modül, görev kilidi altında)
    taban/          plan onaylandığı anda izinli dosyaların içerikleri (farkın başlangıcı)
    aday/           işçilerin önerdiği içerikler
    sonuc.patch     birleşik yama
    gunluk.jsonl    karma zincirli olay günlüğü
    kullanim.jsonl  model çağrılarının kullanımı
    ham/            model çağrılarının ham çıktıları

Aşamalar: taslak → plan_bekliyor → calisiyor → sonuc_hazir → uygulandi | reddedildi. Plan onayı ayrı bir kayıttır
(`onay`), aşama değil: onaylı plan `plan_bekliyor` aşamasında `onay` alanıyla durur, çalıştırma `calisiyor`a geçirir.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re

from . import ayarlar
from .taban import _, c

DOSYA = "gorev.json"
SURUM = 1
ASAMALAR = ("taslak", "plan_bekliyor", "calisiyor", "sonuc_hazir", "uygulandi", "reddedildi")
BITMIS = ("uygulandi", "reddedildi")
_AD = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")
_KLASOR = re.compile(r"^\d{4}-\d{2}-\d{2}_[a-z0-9][a-z0-9-]{0,59}$")

H = c.HataTuru


def hata(tur, mesaj: str, **ek) -> c.HizmetHatasi:
    return c.HizmetHatasi(tur, mesaj, **ek)


def simdi() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def kok(cfg: dict) -> pathlib.Path:
    return ayarlar.gorev_klasoru(cfg)


def klasor(cfg: dict, ad: str) -> pathlib.Path:
    """Görevin klasörü; ad tam klasör adıdır (ör. 2026-12-15_h-hakem). Yoksa ya da ad geçersizse hata."""
    if not isinstance(ad, str) or not _KLASOR.match(ad):
        raise hata(H.GECERSIZ_ISTEK, _(f"geçersiz görev adı: {ad!r}", f"invalid task name: {ad!r}"))
    d = kok(cfg) / ad
    if d.is_symlink() or not (d / DOSYA).is_file():
        raise hata(H.BULUNAMADI, _(f"görev yok: {ad}", f"no such task: {ad}"))
    return d


def olustur(cfg: dict, ad: str, kayit: dict) -> pathlib.Path:
    if not isinstance(ad, str) or not _AD.match(ad):
        raise hata(H.GECERSIZ_ISTEK, _("görev adı küçük harf, rakam ve tire olmalı (en çok 60 karakter)",
                                       "a task name uses lowercase letters, digits and hyphens (at most 60)"))
    k = kok(cfg)
    k.mkdir(parents=True, exist_ok=True)
    d = k / f"{datetime.date.today().isoformat()}_{ad}"
    try:
        d.mkdir()
    except FileExistsError as e:
        raise hata(H.CAKISMA, _(f"bu adla bugün açılmış bir görev var: {d.name}",
                                f"a task with this name was already opened today: {d.name}")) from e
    veri = {"surum": SURUM, "ad": d.name, "asama": "taslak", "olusturma": simdi(), "plan": None, "denetim": None,
            "onay": None, "bolum_durumu": {}, "sonuc": None, "kabul": None, "uygulama": None, "duzeltmeler": [],
            **kayit}
    c.atomik_yaz_json(d / DOSYA, veri, izin=0o600, uzerine=False)
    c.gunluk.ekle(d, "gorev_acildi", depo=veri.get("depo"))
    return d


def oku(d: pathlib.Path) -> dict:
    try:
        veri = json.loads((d / DOSYA).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise hata(H.ISLENEMEZ, _(f"görev kaydı okunamadı: {e}", f"could not read the task record: {e}")) from e
    if not isinstance(veri, dict) or veri.get("asama") not in ASAMALAR:
        raise hata(H.ISLENEMEZ, _("görev kaydı bozuk", "the task record is damaged"))
    return veri


def yaz(d: pathlib.Path, veri: dict) -> None:
    """Yalnız görev kilidi altında çağrılır."""
    veri["guncelleme"] = simdi()
    c.atomik_yaz_json(d / DOSYA, veri)


def asama_gec(d: pathlib.Path, veri: dict, yeni: str, **alan) -> None:
    if yeni not in ASAMALAR:
        raise ValueError(yeni)
    onceki = veri["asama"]
    veri["asama"] = yeni
    yaz(d, veri)
    c.gunluk.ekle(d, "asama", onceki=onceki, yeni=yeni, **alan)


def listele(cfg: dict) -> list[dict]:
    k = kok(cfg)
    if not k.is_dir():
        return []
    sonuc = []
    for d in sorted(k.iterdir(), reverse=True):
        if not _KLASOR.match(d.name) or d.is_symlink() or not (d / DOSYA).is_file():
            continue
        try:
            v = oku(d)
        except c.HizmetHatasi:
            continue
        sonuc.append({"ad": d.name, "baslik": v.get("baslik"), "asama": v["asama"],
                      "plan_onayli": bool(v.get("onay")), "guncelleme": v.get("guncelleme") or v.get("olusturma")})
    return sonuc


def kilit(d: pathlib.Path):
    return c.calisma_kilidi(d)
