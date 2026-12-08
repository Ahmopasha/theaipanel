"""docs/komutlar.md'yi `theaipanel help` metninden üretir (komut veya seçenek değişince yeniden çalıştırın).

    .venv/bin/python scripts/komutlar_belgesi.py
"""
from __future__ import annotations

import contextlib
import io
import os
import pathlib
import sys

KOK = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))
os.environ["COLUMNS"] = "110"
os.environ.pop("THEAIPANEL_HOME", None)
os.environ["THEAIPANEL_SAYFALAMA"] = "0"

from theaipanel import cli  # noqa: E402

out = io.StringIO()
with contextlib.redirect_stdout(out):
    cli.main(["help"])
metin = out.getvalue().replace(str(pathlib.Path.home()), "~")
belge = ("# Komutlar ve seçenekler\n\n"
         "Bu sayfa `theaipanel help` çıktısının aynısıdır. Terminalde aynı metni sayfa sayfa görmek için "
         "`theaipanel help`, tek bir komut için `theaipanel <komut> --help` yazın.\n\n"
         "```text\n" + metin.rstrip() + "\n```\n")
(KOK / "docs" / "komutlar.md").write_text(belge, encoding="utf-8")
print("docs/komutlar.md yazıldı.")
