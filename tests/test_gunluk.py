"""Y2: yalnızca ekleme yapılan karar günlüğü (gunluk.jsonl) ve zincir denetimi."""
import io
import json
import os
import pathlib
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import cli, dil, gitops, gunluk, holdout, loop
from theaipanel import round as rnd


class TestGunlukDosyasi(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="panel-gunluk-"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def test_append_chain_and_source(self):
        gunluk.ekle(self.dir, "calisma_basladi", olcut="genel")
        with gunluk.kaynak("arayuz"):
            gunluk.ekle(self.dir, "kararlar_kaydedildi", tur=1, plan={"P-01": "kabul"}, bos=None)
        kayitlar = gunluk.oku(self.dir)
        self.assertEqual([k["olay"] for k in kayitlar], ["calisma_basladi", "kararlar_kaydedildi"])
        self.assertEqual([k["kaynak"] for k in kayitlar], ["cli", "arayuz"])
        self.assertIsNone(kayitlar[0]["onceki"])
        self.assertNotIn("bos", kayitlar[1])
        self.assertEqual(gunluk.dogrula(self.dir), {"kayit": 2, "saglam": True, "kirik": None})
        if os.name != "nt":
            self.assertEqual((self.dir / gunluk.DOSYA).stat().st_mode & 0o777, 0o600)

    def test_removed_or_edited_record_breaks_chain(self):
        for i in range(4):
            gunluk.ekle(self.dir, "tur_basladi", tur=i + 1)
        yol = self.dir / gunluk.DOSYA
        satirlar = yol.read_text(encoding="utf-8").splitlines(keepends=True)
        yol.write_text("".join(satirlar[:1] + satirlar[2:]), encoding="utf-8")       # 2. kayıt silindi
        self.assertEqual(gunluk.dogrula(self.dir), {"kayit": 3, "saglam": False, "kirik": 2})
        yol.write_text("".join(satirlar).replace('"tur": 3', '"tur": 9'), encoding="utf-8")  # 3. kayıt değişti
        self.assertEqual(gunluk.dogrula(self.dir)["kirik"], 4)

    def test_partial_last_line_does_not_swallow_next_record(self):
        gunluk.ekle(self.dir, "tur_basladi", tur=1)
        with open(self.dir / gunluk.DOSYA, "ab") as f:
            f.write(b'{"yarim": ')
        gunluk.ekle(self.dir, "tur_basladi", tur=2)
        self.assertEqual([k.get("tur") for k in gunluk.oku(self.dir)], [1, 2])

    @unittest.skipIf(os.name == "nt", "sembolik bag")
    def test_symlink_is_not_followed(self):
        hedef = self.dir / "baska.txt"
        hedef.write_text("", encoding="utf-8")
        (self.dir / gunluk.DOSYA).symlink_to(hedef)
        with mock.patch("sys.stderr", io.StringIO()) as err:
            self.assertIsNone(gunluk.ekle(self.dir, "tur_basladi", tur=1))
        self.assertIn("yazılamadı", err.getvalue())
        self.assertEqual(hedef.read_text(encoding="utf-8"), "")

    def test_concurrent_writes_keep_chain_intact(self):
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda i: gunluk.ekle(self.dir, "tur_basladi", tur=i), range(40)))
        self.assertEqual(gunluk.dogrula(self.dir), {"kayit": 40, "saglam": True, "kirik": None})

    def test_fully_corrupted_log_still_warns(self):
        (self.dir / gunluk.DOSYA).write_text("{bozuk\n", encoding="utf-8")
        self.assertEqual(gunluk.oku(self.dir), [])
        z = gunluk.dogrula(self.dir)
        self.assertEqual(z, {"kayit": 1, "saglam": False, "kirik": 1})
        self.assertIn("UYARI", gunluk.markdown([], z))

    def test_control_characters_are_stripped_for_display(self):
        k = gunluk.ekle(self.dir, "bitti", neden="kotu\x1b[31m kirmizi\nyeni satir")
        satir = gunluk.satir(k)
        self.assertNotIn("\x1b", satir)
        self.assertNotIn("\n", satir)

    @unittest.skipIf(os.name == "nt", "izinler")
    def test_existing_loose_permissions_are_tightened(self):
        yol = self.dir / gunluk.DOSYA
        yol.write_text("", encoding="utf-8")
        yol.chmod(0o644)
        gunluk.ekle(self.dir, "tur_basladi", tur=1)
        self.assertEqual(yol.stat().st_mode & 0o777, 0o600)

    def test_summary_line_and_markdown(self):
        k = gunluk.ekle(self.dir, "kararlar_uygulandi", tur=2, kabul=["I-001"], ret=["I-002", "I-003"])
        self.assertIn("kararlar uygulandı | tur 2 | kabul 1, ret 2 | (komut satırı)", gunluk.satir(k))
        md = gunluk.markdown(gunluk.oku(self.dir), gunluk.dogrula(self.dir))
        self.assertIn("# Karar günlüğü", md)
        self.assertNotIn("UYARI", md)


class TestGunlukUctanUca(unittest.TestCase):
    def setUp(self):
        self.saved = dil.current()
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-gunluk-e2e-"))
        self.works = self.tmp / "works"
        self.cfg = self.tmp / "config.yaml"
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.works), mock.patch.object(loop, "RUNS_DIR", self.works),
                        mock.patch.object(gitops, "ENABLED", False)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
        dil.set_language(self.saved)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "tr"}), redirect_stdout(buf):
            code = cli.main(["--config", str(self.cfg), *argv])
        return code, buf.getvalue()

    def test_full_fake_run_is_logged(self):
        self.assertEqual(self.run_cli("init", "--sahte")[0], 0)
        self.cfg.write_text(self.cfg.read_text(encoding="utf-8") + f"\nworks_dir: {self.works}\n"
                            f"isolation_root: {self.tmp / 'calls'}\n", encoding="utf-8")
        self.assertEqual(self.run_cli("new", "yedek", "--vitrin")[0], 0)
        work = next(self.works.iterdir())
        self.assertEqual(self.run_cli("review", work.name, "--rubric", "genel")[0], 0)
        holdout.set_enabled(work, False)
        for _ in range(4):
            if json.loads((work / "run.json").read_text(encoding="utf-8")).get("awaiting_final_acceptance"):
                break
            self.run_cli("continue", work.name, "--accept-all")
        self.assertEqual(self.run_cli("finish", work.name)[0], 0)

        olaylar = [k["olay"] for k in gunluk.oku(work)]
        self.assertEqual(olaylar[:2], ["calisma_basladi", "tur_basladi"])
        for beklenen in ("son_sinav", "kararlar_uygulandi", "son_kabul_istendi", "son_kabul_verildi"):
            self.assertIn(beklenen, olaylar)
        self.assertEqual(olaylar[-1], "bitti")
        self.assertGreaterEqual(olaylar.count("tur_basladi"), 2)
        uygulanan = next(k for k in gunluk.oku(work) if k["olay"] == "kararlar_uygulandi")
        self.assertEqual(uygulanan["tur"], 1)
        self.assertTrue(uygulanan["kabul"])
        self.assertEqual(len(uygulanan["decisions_sha256"]), 64)
        self.assertTrue(gunluk.dogrula(work)["saglam"])

        code, out = self.run_cli("status", work.name)
        self.assertEqual(code, 0)
        self.assertIn("Karar günlüğü", out)
        self.assertIn("çalışma bitti", out)
        self.assertNotIn("zinciri", out)


if __name__ == "__main__":
    unittest.main()
