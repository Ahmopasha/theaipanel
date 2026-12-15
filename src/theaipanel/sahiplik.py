"""Bir klasörün panelin çalışması olduğunu kanıtlamak.

Listeleme, arşivleme, silme ve `uninstall --data` yalnızca panelin oluşturduğu çalışmalara dokunur. Kural tek
yerdedir (burası):

- Yeni çalışmalar oluşturulurken klasöre `.theaipanel.json` yazılır: ürün adı, biçim sürümü ve çalışma kimliği.
- Bu kayıttan önceki çalışmalar dosya yapısından tanınır: geçerli bir `run.json` (panelin alanlarıyla) ile `input/` ve
  `ledger.json`; ya da henüz başlatılmamış bir çalışmanın klasörü (`brief.md` ve tek bir `metin.md|txt|tex`).
- Kilit dosyası (`.kilit`) kanıt sayılmaz: panel başka bir klasörde yanlışlıkla bir komut denenince de oluşabilir.
- Emin olunamayan klasör atlanır; `neden` kullanıcıya gösterilir.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import uuid

from .dil import _

ISARET = ".theaipanel.json"
URUN = "theaipanel"
BICIM = 1
_RUN_ALANLARI = ("created", "draft_name", "draft_suffix", "rubric", "max_rounds", "gate", "inputs")
METIN_UZANTILARI = (".md", ".txt", ".tex")


def isaretle(run_dir: pathlib.Path) -> None:
    """Çalışma klasörüne panel kaydını yazar (varsa dokunmaz)."""
    from . import __version__
    from .fs import atomik_yaz_json
    yol = pathlib.Path(run_dir) / ISARET
    if yol.exists() or yol.is_symlink():
        return
    atomik_yaz_json(yol, {"urun": URUN, "bicim": BICIM, "kimlik": uuid.uuid4().hex, "surum": __version__,
                          "olusturuldu": datetime.datetime.now().isoformat(timespec="seconds")})


def _json(yol: pathlib.Path):
    if yol.is_symlink() or not yol.is_file():
        return None
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def _isaret_gecerli(d: pathlib.Path) -> bool:
    veri = _json(d / ISARET)
    return isinstance(veri, dict) and veri.get("urun") == URUN and isinstance(veri.get("kimlik"), str) \
        and isinstance(veri.get("bicim"), int)


def _eski_baslamis(d: pathlib.Path) -> bool:
    meta = _json(d / "run.json")
    if not isinstance(meta, dict) or not all(k in meta for k in _RUN_ALANLARI):
        return False
    return (d / "input").is_dir() and not (d / "input").is_symlink() and (d / "ledger.json").is_file()


def _eski_baslamamis(d: pathlib.Path) -> bool:
    metinler = [p for p in d.glob("metin.*") if p.is_file() and not p.is_symlink()]
    return (d / "brief.md").is_file() and not (d / "brief.md").is_symlink() and len(metinler) == 1 \
        and metinler[0].suffix in METIN_UZANTILARI and not (d / "run.json").exists()


def neden_degil(d: pathlib.Path) -> str | None:
    """Klasör panelin çalışmasıysa None; değilse kısa, sade bir neden."""
    d = pathlib.Path(d)
    try:
        if d.is_symlink():
            return _("sembolik bağlantı", "symbolic link")
        if not d.is_dir():
            return _("klasör değil", "not a folder")
        if d.name.startswith("."):
            return _("gizli klasör", "hidden folder")
        if _isaret_gecerli(d) or _eski_baslamis(d) or _eski_baslamamis(d):
            return None
        if (d / "run.json").exists():
            return _("run.json panelin çalışma kaydına benzemiyor", "run.json does not look like a panel work record")
    except OSError as e:
        return _(f"okunamadı ({e.strerror or e})", f"could not be read ({e.strerror or e})")
    return _("panel kaydı yok", "no panel record")


def calisma_mi(d: pathlib.Path) -> bool:
    return neden_degil(d) is None
