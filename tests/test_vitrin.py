"""Vitrin örneği: new --vitrin / --showcase; cevap anahtarı hakem istemine girmez."""
import io
import os
import pathlib
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import cli, dil, gitops, loop
from theaipanel import round as rnd
from theaipanel.config import EXAMPLES_DIR


class TestVitrin(unittest.TestCase):
    def setUp(self):
        self.saved = dil.current()
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-vitrin-"))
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

    def run_cli(self, *argv, lang="tr"):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": lang}), redirect_stdout(buf):
            code = cli.main(["--config", str(self.cfg), *argv])
        return code, buf.getvalue()

    def test_files_exist_in_both_languages(self):
        for base in (EXAMPLES_DIR / "vitrin", EXAMPLES_DIR / "en" / "vitrin"):
            for name in ("metin.md", "brief.md", "cevap-anahtari.md"):
                self.assertTrue((base / name).is_file(), base / name)

    def test_showcase_run_keeps_answer_key_out_of_prompts(self):
        code, out = self.run_cli("init", "--sahte")
        self.assertEqual(code, 0)
        self.cfg.write_text(self.cfg.read_text(encoding="utf-8") + f"\nworks_dir: {self.works}\n"
                            f"isolation_root: {self.tmp / 'calls'}\n", encoding="utf-8")
        code, out = self.run_cli("new", "yedek", "--vitrin")
        self.assertEqual(code, 0, out)
        self.assertIn("cevap-anahtari.md", out)
        work = next(self.works.iterdir())
        self.assertIn("Haftalık yedekleme", (work / "metin.md").read_text(encoding="utf-8"))
        self.assertIn("sistem yöneticisi", (work / "brief.md").read_text(encoding="utf-8"))
        self.assertTrue((work / "cevap-anahtari.md").is_file())
        self.assertEqual(self.run_cli("review", work.name, "--rubric", "genel")[0], 0)
        prompts = list((work / "tur-01" / "prompts").iterdir())
        self.assertGreaterEqual(len(prompts), 4, "3 hakem + editor istemi")
        for prompt in prompts:
            text = prompt.read_text(encoding="utf-8")
            self.assertNotIn("Cevap anahtarı", text, prompt.name)
            self.assertNotIn("hakemlere verilmez", text, prompt.name)

    def test_english_showcase(self):
        self.cfg.write_text(f"works_dir: {self.works}\n", encoding="utf-8")
        code, out = self.run_cli("new", "backup", "--showcase", lang="en")
        self.assertEqual(code, 0, out)
        work = next(self.works.iterdir())
        self.assertIn("Weekly backup", (work / "metin.md").read_text(encoding="utf-8"))
        self.assertIn("Answer key", (work / "cevap-anahtari.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
