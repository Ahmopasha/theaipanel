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


class _GeciciEv:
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


@unittest.skipIf(os.name == "nt", "ev klasörü HOME ile değiştirilir (POSIX)")
class TestIlkKullanim(_GeciciEv, unittest.TestCase):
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
        (self.is_ / "x.pdf").write_bytes(b"%PDF-1.7\xff\xfe\x00ikili")
        kod, cikti = self.calistir("new", "belge", "--text", "x.pdf")
        self.assertEqual(kod, 2)
        self.assertIn("desteklenmeyen dosya türü", cikti)
        # 0.13.0: Word belgesi (.docx) okunur; bozuk olanı çalışma açılmadan reddedilir.
        (self.is_ / "x.docx").write_bytes(b"PK\x03\x04\xff\xfe\x00ikili")
        kod, cikti = self.calistir("new", "belge", "--text", "x.docx")
        self.assertEqual(kod, 2)
        self.assertIn("Word belgesi okunamadı", cikti)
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


@unittest.skipIf(os.name == "nt", "ev klasörü HOME ile değiştirilir (POSIX)")
class TestDemoSenaryosu(_GeciciEv, unittest.TestCase):
    """Zengin demo: hakemler aynı sorunda önemde ayrışır, biri taslakta olmayan bir alıntı uydurur, editör
    birleştirir ve uydurmayı reddeder; dokunulmamış karar dosyası uygulanmaz; düzeltici yalnızca kabul edileni uygular."""

    def test_demo_turu_ve_acik_karar(self):
        import json
        import yaml
        self.assertEqual(self.calistir("init", "--fake")[0], 0)
        self.assertEqual(self.calistir("new", "cay", "--example")[0], 0)
        kod, cikti = self.calistir("review", "cay", "--rubric", "genel", "--yes")
        self.assertEqual(kod, 0, cikti)
        self.assertIn("--accept-all", cikti, "karar adımı iletisi toplu kabul yolunu söyler")
        work = next((self.ev / "theaipanel-calismalar").glob("*_cay"))
        rd = work / "tur-01"
        editor = json.loads((rd / "editor.json").read_text(encoding="utf-8"))
        kararlar = {it["decision"] for it in editor["items"]}
        self.assertEqual(kararlar, {"kabul", "ret"})
        kabul = [it for it in editor["items"] if it["decision"] == "kabul"]
        self.assertEqual([len(it["merged_from"]) for it in kabul], [2, 2], "iki hakemin bulguları birleşir")
        acilis = next(it for it in kabul if "Açılış" in it["title"])
        self.assertIn("önemde ayrıştılar", acilis["rationale"])
        self.assertEqual(acilis["severity"], "major")
        rapor = (rd / "editor.md").read_text(encoding="utf-8")
        self.assertIn("ALINTI TASLAKTA YOK", rapor, "uydurma alıntı raporda işaretlenir")

        # Dokunulmamış decisions.yaml uygulanmaz: hiçbir şey değişmez, iki yol söylenir.
        kod, cikti = self.calistir("continue", "cay")
        self.assertEqual(kod, 4, cikti)
        self.assertIn("henüz karar vermediniz", cikti)
        self.assertIn("--accept-all", cikti)
        self.assertFalse((work / "tur-02").exists())

        # Dosyaya yalnızca yorum eklemek karar sayılmaz.
        yol = rd / "decisions.yaml"
        yol.write_text(yol.read_text(encoding="utf-8") + "# Daha sonra bakacağım\n", encoding="utf-8")
        kod, cikti = self.calistir("continue", "cay")
        self.assertEqual(kod, 4, cikti)
        self.assertFalse((work / "tur-02").exists())

        # Kullanıcı uzun cümle maddesini reddeder; tek madde seçmek yetmez, öteki hâlâ karar bekler.
        doc = yaml.safe_load(yol.read_text(encoding="utf-8"))
        uzun = next(m for m in doc["plan"] if "böl" in m["action"])
        uzun["decision"] = "ret"
        yol.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
        kod, cikti = self.calistir("continue", "cay")
        self.assertEqual(kod, 4, cikti)
        self.assertIn("1 maddeye", cikti)
        # Kalan maddeyi --accept-all kabul eder; ret korunur: düzeltici yalnızca açılış cümlesine ek yapar.
        kod, cikti = self.calistir("continue", "cay", "--accept-all")
        self.assertEqual(kod, 0, cikti)
        fark = (rd / "changes.diff").read_text(encoding="utf-8")
        self.assertIn("Sahte revizör ekledi", fark)
        self.assertNotIn("On beş dakika demlenmeye bırakın. Sonra", fark, "reddedilen madde uygulanmaz")
        self.assertIn("tur 2 karar adımında", self.calistir("status", "cay")[1])
        kod, cikti = self.calistir("continue", "cay")        # 2. turda madde yok: karar gerekmez
        self.assertEqual(kod, 0, cikti)
        self.assertIn("son kabul", self.calistir("status", "cay")[1].lower())

    def test_hepsini_kabul_uzun_cumleyi_boler(self):
        self.calistir("init", "--fake")
        self.calistir("new", "cay", "--example")
        self.assertEqual(self.calistir("review", "cay", "--rubric", "genel", "--yes")[0], 0)
        kod, cikti = self.calistir("continue", "cay", "--accept-all")
        self.assertEqual(kod, 0, cikti)
        work = next((self.ev / "theaipanel-calismalar").glob("*_cay"))
        fark = (work / "tur-01" / "changes.diff").read_text(encoding="utf-8")
        self.assertIn("On beş dakika demlenmeye bırakın. Sonra bardağa", fark)
        self.assertIn("hepsi_kabul", (work / "gunluk.jsonl").read_text(encoding="utf-8"))
