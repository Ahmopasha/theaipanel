"""Masaüstünden açılan uygulamada eksik PATH ve EVREN değişkenlerinin giriş kabuğundan tamamlanması."""
import os
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from theaipanel import ortam

KABUK = """#!/bin/sh
# Sahte giriş kabuğu: -l -i -c <komut>
PATH="{bin}:/usr/bin:/bin"
EVREN_API_KEY="kabuktaki-anahtar"
OPENAI_API_KEY="alinmamali"
echo "karsilama metni"
export PATH EVREN_API_KEY OPENAI_API_KEY
eval "$4"
"""


@unittest.skipIf(os.name == "nt", "POSIX kabuk")
class TestOrtam(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-ortam-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = self.tmp / "yerel-bin"
        self.bin.mkdir()
        kabuk = self.tmp / "kabuk"
        kabuk.write_text(KABUK.format(bin=self.bin))
        kabuk.chmod(0o755)
        temiz = {k: v for k, v in os.environ.items() if not k.startswith("EVREN") and k != "OPENAI_API_KEY"}
        temiz.update({"SHELL": str(kabuk), "PATH": "/usr/bin:/bin"})
        y = mock.patch.dict(os.environ, temiz, clear=True)
        y.start()
        self.addCleanup(y.stop)

    def test_adds_path_and_evren_only(self):
        eklenen = ortam.kabuk_ortamini_ekle()
        self.assertEqual(sorted(eklenen), ["EVREN_API_KEY", "PATH"])
        self.assertEqual(os.environ["PATH"].split(os.pathsep)[0], str(self.bin))
        self.assertEqual(os.environ["EVREN_API_KEY"], "kabuktaki-anahtar")
        self.assertNotIn("OPENAI_API_KEY", os.environ)

    def test_existing_values_win_and_can_be_disabled(self):
        os.environ["EVREN_API_KEY"] = "surecteki"
        ortam.kabuk_ortamini_ekle()
        self.assertEqual(os.environ["EVREN_API_KEY"], "surecteki")
        os.environ["THEAIPANEL_KABUK_ORTAMI"] = "0"
        self.assertIsNone(ortam.kabuk_ortamini_oku())

    def test_broken_shell_changes_nothing(self):
        os.environ["SHELL"] = str(self.tmp / "yok")
        self.assertEqual(ortam.kabuk_ortamini_ekle(), [])
        self.assertEqual(os.environ["PATH"], "/usr/bin:/bin")


if __name__ == "__main__":
    unittest.main()
