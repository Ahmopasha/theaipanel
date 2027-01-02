#!/usr/bin/env python3
"""Eksik bilgi kıyasının gerçek kayıtlarını panelin karar adımında açar. Model çağırmaz, kullanım hakkı harcamaz.

    python scripts/kiyas_ac.py klima [--editor claude|codex] [--klasor <boş klasör>] [--port 8765]

kiyas/eksik/ham altındaki üç hakem raporu (Gemini, Claude, Codex; birinci okuma) ve editörün planı olduğu gibi
panelin kendi koduyla bir çalışmaya çevrilir, sonra web arayüzü o çalışmayla başlatılır. Ekran görüntüsü almak ya da
ölçümün çıktısını panelde okumak için. Ayarlarınıza ve çalışmalarınıza dokunmaz: her şey verilen klasörde
(verilmezse geçici bir klasörde) durur. Durdurmak için Ctrl+C.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import tempfile

KOK = pathlib.Path(__file__).resolve().parent.parent
EKSIK = KOK / "kiyas" / "eksik"
METINLER = ("arsivle", "burs", "kesinti", "klima", "okuma", "yazici")
ARACLAR = {"codex": "codex", "gemini": "agy", "claude": "claude"}


def kayitlar() -> dict[str, dict]:
    """Ölçümün çağrı kaydı: hedef dosya → model, düzey, süre."""
    satirlar = (EKSIK / "ham" / "kullanim.jsonl").read_text(encoding="utf-8").splitlines()
    return {k["hedef"]: k for k in map(json.loads, satirlar) if k["ok"]}


def rol(kayit: dict, arac: str) -> dict:
    duzey = "reasoning_effort" if arac == "codex" else "effort"
    return {"adapter": arac, "model": kayit["model"], duzey: kayit["duzey"]}


def calismayi_kur(metin: str, editor: str, klasor: pathlib.Path) -> tuple[pathlib.Path, dict]:
    """Kayıtlı yanıtları panelin kendi tur koduna verir; (çalışma klasörü, ayarlar) döndürür."""
    from theaipanel import round as tur
    from theaipanel.adapters.base import CallResult
    from theaipanel.cli import apply_config
    from theaipanel.config import load_config
    from theaipanel.jsonx import write_json

    oku = lambda p: json.loads((EKSIK / "ham" / p).read_text(encoding="utf-8"))    # noqa: E731
    cagri = kayitlar()
    plan_yolu = f"editor/{metin}/uc-farkli.{editor}.json"
    plan = oku(plan_yolu)
    raporlar = {harf: f"hakem/{metin}/{model}-1.json" for harf, model in plan["esleme"].items()}
    cfg = load_config(None)
    cfg.update(works_dir=str(klasor / "calismalar"), git_commit=False,
               reviewers=[{"id": model, "enabled": True, **rol(cagri[raporlar[harf]], ARACLAR[model])}
                          for harf, model in plan["esleme"].items()],
               editor=rol(cagri[plan_yolu], editor),
               reviser={"adapter": "sahte", "model": "sahte"})
    (klasor / "calismalar").mkdir(parents=True, exist_ok=True)
    apply_config(cfg)

    def kayittan(adaptor, istem, sure, *, label, **_):
        yol = plan_yolu if label == "editor" else raporlar[label]
        k, veri = cagri[yol], plan["editor"] if label == "editor" else oku(yol)
        return CallResult(ok=True, text="", stdout_path="", stderr_path="", duration_s=k["sure_s"], exit_code=0,
                          model=k["model"], usage=k["kullanim"], error=None, effort=k["duzey"], data=veri,
                          attempts=k["deneme"])

    ornek = EKSIK / "ornek" / metin
    calisma = tur.create_run(ornek / "metin.md", ornek / "brief.md", "genel", cfg, 3, "manual",
                             run_dir=tur.new_work_dir(metin))
    gorev = tur.run_inputs(calisma, 1)["brief"]
    # Editörün planı bulguları harfle anar (A-3, B-6 ...): hakemlere ölçümdeki harfler verilir.
    write_json(tur.round_dir(calisma, 1) / "assignment.json",
               {"labels": plan["esleme"], "brief_sha256": tur.hashlib.sha256(gorev.encode("utf-8")).hexdigest()})
    asil = tur.call_with_retry, tur.make_adapter
    tur.call_with_retry, tur.make_adapter = kayittan, lambda rol, cfg: None     # araçlar kurulu olmasa da çalışsın
    try:
        tur.run_reviews(calisma, 1, cfg)
        tur.run_editor(calisma, 1, cfg)
    finally:
        tur.call_with_retry, tur.make_adapter = asil
    return calisma, cfg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("metin", choices=METINLER)
    ap.add_argument("--editor", choices=("claude", "codex"), default="claude", help="planı hangi editörün yazdığı")
    ap.add_argument("--klasor", help="çalışmanın yazılacağı boş klasör (verilmezse geçici klasör)")
    ap.add_argument("--port", type=int, default=0, help="arayüzün bağlantı noktası (verilmezse boş olan biri)")
    a = ap.parse_args(argv)
    klasor = pathlib.Path(a.klasor or tempfile.mkdtemp(prefix="theaipanel-kiyas-")).expanduser().resolve()
    klasor.mkdir(parents=True, exist_ok=True)
    if any(klasor.iterdir()):
        sys.exit(f"Klasör boş değil: {klasor}")
    # Panel içe aktarılmadan önce: kişisel ayar klasörü yerine bu klasör kullanılsın.
    os.environ["THEAIPANEL_HOME"] = str(klasor / "ayarlar")
    sys.path.insert(0, str(KOK / "src"))
    calisma, cfg = calismayi_kur(a.metin, a.editor, klasor)
    from theaipanel.ui.sunucu import acilis_adresi, kur
    sunucu, uyg = kur(cfg, a.port)
    print(f"Çalışma: {calisma}\nAdres: {acilis_adresi(uyg.port, uyg.belirtec)}\nDurdurmak için Ctrl+C.", flush=True)
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nDurduruldu.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
