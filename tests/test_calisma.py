"""Çalışma klasörü akışı: new, klasör modunda review, bitişte son-metin."""
import io
import pathlib
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from tests import TEST_CONFIG
from theaipanel import cli, loop
from theaipanel import round as rnd
from theaipanel.config import TEMPLATES_DIR, load_config

DOC = "# Not\n\nHat 3000 metre.\n"


class TestCalismaKlasoru(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-calisma-"))
        self.works = self.tmp / "calismalar"
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.works),
                        mock.patch.object(loop, "RUNS_DIR", self.works)]
        for p in self.patches:
            p.start()
        self.cfg = load_config(TEST_CONFIG)
        # Komut satırı çalışmalar klasörünü config → works_dir'den alır.
        self.cfg_path = self.tmp / "config.yaml"
        self.cfg_path.write_text(TEST_CONFIG.read_text(encoding="utf-8")
                                 + f"\nworks_dir: {self.works}\n", encoding="utf-8")

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["--config", str(self.cfg_path), *argv])
        return code, buf.getvalue()

    def test_new_creates_folder_with_brief_template(self):
        code, out = self.run_cli("new", "Ders Notu Örneği")
        self.assertEqual(code, 0)
        works = list(self.works.iterdir())
        self.assertEqual(len(works), 1)
        work = works[0]
        self.assertRegex(work.name, r"^\d{4}-\d{2}-\d{2}_ders-notu-ornegi$")
        self.assertEqual((work / "brief.md").read_text(encoding="utf-8"),
                         (TEMPLATES_DIR / "brief.md").read_text(encoding="utf-8"))
        self.assertFalse(list(work.glob("metin.*")), "metin verilmediyse olusturulmamali")
        self.assertIn("metin.md", out)

    def test_new_with_metin_copies_text_and_avoids_name_clash(self):
        src = self.tmp / "taslak.tex"
        src.write_text("\\section{A}\n", encoding="utf-8")
        self.assertEqual(self.run_cli("new", "x", "--metin", str(src))[0], 0)
        self.assertEqual(self.run_cli("new", "x")[0], 0)
        names = sorted(p.name for p in self.works.iterdir())
        self.assertEqual(len(names), 2)
        self.assertTrue(names[1].endswith("_x-2"))
        self.assertEqual((self.works / names[0] / "metin.tex").read_text(encoding="utf-8"), "\\section{A}\n")
        code, out = self.run_cli("new", "y", "--metin", str(self.tmp / "yok.md"))
        self.assertEqual(code, 2)
        self.assertEqual(len(list(self.works.iterdir())), 2, "hatali metinde klasor acilmamali")

    def test_create_run_in_work_folder(self):
        work = self.works / "2026-10-01_deneme"
        work.mkdir(parents=True)
        (work / "metin.md").write_text(DOC, encoding="utf-8")
        (work / "brief.md").write_text("# Brief\n", encoding="utf-8")
        run_dir = rnd.create_run(work / "metin.md", work / "brief.md", "genel", self.cfg, 5, "manual",
                                 run_dir=work)
        self.assertEqual(run_dir, work)
        self.assertEqual((work / "tur-01" / "draft.md").read_text(encoding="utf-8"), DOC)
        self.assertEqual(sorted(p.name for p in (work / "input").iterdir()),
                         ["brief.md", "metin.md", "rubric-genel.md"])
        with self.assertRaises(FileExistsError):
            rnd.create_run(work / "metin.md", work / "brief.md", "genel", self.cfg, 5, "manual", run_dir=work)

    def test_create_run_without_folder_opens_work_folder(self):
        src, brief = self.tmp / "taslak.md", self.tmp / "b.md"
        src.write_text(DOC, encoding="utf-8")
        brief.write_text("# Brief\n", encoding="utf-8")
        run_dir = rnd.create_run(src, brief, "genel", self.cfg, 5, "manual")
        self.assertEqual(run_dir.parent, self.works)
        self.assertEqual((run_dir / "metin.md").read_text(encoding="utf-8"), DOC)
        self.assertEqual((run_dir / "brief.md").read_text(encoding="utf-8"), "# Brief\n")

    def test_review_folder_errors(self):
        work = self.works / "2026-10-01_bos"
        work.mkdir(parents=True)
        (work / "brief.md").write_text("# Brief\n", encoding="utf-8")
        code, out = self.run_cli("review", str(work), "--rubric", "genel")
        self.assertEqual(code, 2)
        self.assertIn("tek bir metin dosyası", out)
        (work / "metin.md").write_text(DOC, encoding="utf-8")
        (work / "metin.txt").write_text(DOC, encoding="utf-8")
        code, out = self.run_cli("review", str(work), "--olcut", "genel")
        self.assertEqual(code, 2)
        self.assertIn("metin.md, metin.txt", out)
        (work / "metin.txt").unlink()
        (work / "run.json").write_text("{}", encoding="utf-8")
        code, out = self.run_cli("review", work.name, "--rubric", "genel")   # adla da bulunur
        self.assertEqual(code, 2)
        self.assertIn("zaten başlatılmış", out)


if __name__ == "__main__":
    unittest.main()
