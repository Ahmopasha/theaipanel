"""İlk kullanım: yeni bir kullanıcının demo akışında göreceği iletiler (sahte araçla, ağ ve kota kullanmaz).

Komutlar ayrı süreçte, geçici bir ev klasörüyle çalışır: kullanıcının gerçek ayarlarına ve çalışmalarına dokunulmaz.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import theaipanel

PAKET_KOKU = str(pathlib.Path(theaipanel.__file__).resolve().parents[1])


@unittest.skipIf(os.name == "nt", "ev klasörü HOME ile değiştirilir (POSIX)")
class TestIlkKullanim(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-ilk-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ev = self.tmp / "ev"
        self.is_ = self.tmp / "is"
        self.is_.mkdir(parents=True)
        self.ev.mkdir()

    def calistir(self, *arg, cwd=None):
        env = {"HOME": str(self.ev), "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "PYTHONPATH": PAKET_KOKU, "LANG": "C.UTF-8"}
        r = subprocess.run([sys.executable, "-m", "theaipanel", *arg, "--allow-sleep"]
                           if arg and arg[0] in ("review", "continue") else [sys.executable, "-m", "theaipanel", *arg],
                           cwd=cwd or self.is_, env=env, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def test_demo_akisi_kisa_ad_ve_yollar(self):
        self.assertEqual(self.calistir("init", "--fake")[0], 0)
        kod, cikti = self.calistir("new", "yedek", "--showcase")
        self.assertEqual(kod, 0, cikti)
        kod, cikti = self.calistir("review", "yedek", "--rubric", "genel", "--yes")
        self.assertEqual(kod, 0, cikti)
        self.assertIn("~/theaipanel-calismalar/", cikti, "yollar ~/ ile yazılır")
        self.assertNotIn(" theaipanel-calismalar/", cikti)
        kod, cikti = self.calistir("status", "yedek")
        self.assertEqual(kod, 0, cikti)
        self.assertIn("karar adımında", cikti)

        # Bozuk decisions.yaml: Türkçe, yerini söyleyen ileti; Python hatası yok.
        karar = next((self.ev / "theaipanel-calismalar").glob("*_yedek")) / "tur-01" / "decisions.yaml"
        karar.write_text(karar.read_text(encoding="utf-8") + "a: [b\n", encoding="utf-8")
        kod, cikti = self.calistir("continue", "yedek")
        self.assertNotEqual(kod, 0)
        self.assertIn("YAML biçimi bozuk", cikti)
        self.assertIn("~/theaipanel-calismalar/", cikti)
        self.assertNotIn("Traceback", cikti)

        # Aynı kısa ada iki çalışma uyarsa tam ad istenir.
        self.calistir("new", "yedek", "--showcase")
        kod, cikti = self.calistir("status", "yedek")
        self.assertEqual(kod, 2, cikti)
        self.assertIn("birden çok çalışma", cikti)
        kod, cikti = self.calistir("status", "olmayan")
        self.assertIn("çalışma bulunamadı", cikti)
        self.assertNotIn("run bulunamadı", cikti)

    def test_metin_olmayan_dosya_bastan_reddedilir(self):
        self.calistir("init", "--fake")
        (self.is_ / "x.docx").write_bytes(b"PK\x03\x04\xff\xfe\x00ikili")
        kod, cikti = self.calistir("new", "belge", "--text", "x.docx")
        self.assertEqual(kod, 2)
        self.assertIn("desteklenmeyen dosya türü", cikti)
        (self.is_ / "bozuk.md").write_bytes(b"\xff\xfe ikili")
        kod, cikti = self.calistir("new", "belge", "--text", "bozuk.md")
        self.assertEqual(kod, 2)
        self.assertIn("UTF-8", cikti)
        self.assertFalse((self.ev / "theaipanel-calismalar").exists()
                         and any((self.ev / "theaipanel-calismalar").glob("*_belge")), "çalışma açılmamalı")

    def test_yalnizca_komut_adi_yol_gosterir_ve_config_sonra_yazilabilir(self):
        kod, cikti = self.calistir()
        self.assertEqual(kod, 2)
        self.assertIn("theaipanel init --fake", cikti)
        self.assertNotIn("şunlar eksik", cikti)
        ayar = self.tmp / "baska.yaml"
        ayar.write_text("reviewers: []\n", encoding="utf-8")
        kod, cikti = self.calistir("doctor", "--config", str(ayar))
        self.assertNotIn("tanınmayan", cikti)
        self.assertIn(str(ayar.name), cikti)
        # Ev klasöründe çalışırken de ayar yolu ~/ ile yazılır.
        kod, cikti = self.calistir("--help", cwd=self.ev)
        self.assertIn("~/.config/theaipanel/config.yaml", cikti)


if __name__ == "__main__":
    unittest.main()
