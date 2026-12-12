"""theaipanel skill: Claude Code beceri dosyası (Y8)."""
import argparse
import contextlib
import io
import pathlib
import re
import tempfile
import unittest

import yaml

from theaipanel import cli, config

BECERI = (config.DATA_DIR / "beceri" / "SKILL.md").read_text(encoding="utf-8")


def calistir(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            kod = cli.main(list(argv))
        except SystemExit as e:
            kod = e.code
    return kod, out.getvalue()


class _Ayristi(Exception):
    pass


class TestBeceri(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-beceri-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)

    def test_frontmatter(self):
        bas = yaml.safe_load(BECERI.split("---")[1])
        self.assertEqual(bas["name"], "theaipanel")
        self.assertIn("gate", bas["description"])
        self.assertLess(len(bas["description"]), 1024)

    def test_prints_without_target(self):
        kod, cikti = calistir("skill")
        self.assertEqual(kod, 0)
        self.assertEqual(cikti, BECERI)

    def test_writes_then_refuses_different_file_without_force(self):
        hedef = self.tmp / "skills" / "theaipanel" / "SKILL.md"
        self.assertEqual(calistir("skill", "--yaz", str(self.tmp / "skills"))[0], 0)
        self.assertEqual(hedef.read_text(encoding="utf-8"), BECERI)
        self.assertEqual(calistir("beceri", "--write", str(self.tmp / "skills"))[0], 0, "ayni icerik: tamam")
        hedef.write_text("kendi notum\n", encoding="utf-8")
        kod, cikti = calistir("skill", "--yaz", str(self.tmp / "skills"))
        self.assertEqual(kod, 2)
        self.assertIn("--force", cikti)
        self.assertEqual(hedef.read_text(encoding="utf-8"), "kendi notum\n")
        self.assertEqual(calistir("skill", "--yaz", str(self.tmp / "skills"), "--force")[0], 0)
        self.assertEqual(hedef.read_text(encoding="utf-8"), BECERI)

    def test_command_lines_in_skill_parse(self):
        """Becerideki her `theaipanel <komut> ...` örneği gerçek CLI'da ayrıştırılır (alt komut bazında)."""
        from unittest import mock
        ornekler = re.findall(r"`theaipanel ([a-z]+(?: [^`]*)?)`", BECERI)
        self.assertTrue(any(o.startswith("review ") and "--gate manual" in o for o in ornekler))
        for ornek in ornekler:
            argv = [p for p in ornek.replace("<work>", "w").replace("<rubric>", "general")
                    .replace("<short-name>", "ad").replace("<draft-file>", "t.md").split()]
            ozgun = argparse.ArgumentParser.parse_args

            def yalniz_ayristir(parser, args=None, namespace=None):
                ozgun(parser, args, namespace)        # hatalı seçenekte SystemExit(2)
                raise _Ayristi
            with self.subTest(ornek=ornek), mock.patch.object(argparse.ArgumentParser, "parse_args",
                                                              yalniz_ayristir):
                with self.assertRaises(_Ayristi, msg=ornek), contextlib.redirect_stderr(io.StringIO()):
                    cli.main(argv)

    def test_options_named_in_rules_exist_on_their_commands(self):
        yardim = {k: calistir(k, "--help")[1] for k in ("review", "continue", "holdout")}
        self.assertIn("--gate", yardim["review"])
        for secenek in ("--over-limit", "--partial-reviewers", "--brief-round", "--verify-round", "--retry-reviewers"):
            with self.subTest(secenek=secenek):
                self.assertIn(secenek, BECERI)
                self.assertIn(secenek, yardim["continue"])
        self.assertIn("--now", yardim["holdout"])
        for eski in ("--sinir-asimi", "--eksik-hakemle", "--brief-turu", "--dogrulama-turu", "--simdi"):
            with self.subTest(eski=eski):                 # eski Türkçe adlar çalışır ama yardımda görünmez
                self.assertNotIn(eski, yardim["continue"] + yardim["holdout"])

    def test_skill_uses_the_english_command_names(self):
        for eski in cli.ESKI_KOMUTLAR:
            with self.subTest(eski=eski):
                self.assertNotIn(f"`{eski}`", BECERI)

    def test_skill_keeps_local_model_installs_with_the_user(self):
        # Ajan yalnızca okuyan ollama komutlarını çalıştırabilir; kurma, indirme, silme kullanıcıdadır.
        self.assertIn("`theaipanel ollama status`", BECERI)
        for eylem in ("install", "start", "stop", "pull", "rm", "uninstall"):
            with self.subTest(eylem=eylem):
                self.assertIn(f"`{eylem}`", BECERI)
                self.assertNotIn(f"`theaipanel ollama {eylem}", BECERI)

    def test_symlinked_target_is_refused(self):
        dis = self.tmp / "dis"
        dis.mkdir()
        (self.tmp / "skills").mkdir()
        (self.tmp / "skills" / "theaipanel").symlink_to(dis, target_is_directory=True)
        kod, _ = calistir("skill", "--yaz", str(self.tmp / "skills"), "--force")
        self.assertEqual(kod, 2)
        self.assertEqual(list(dis.iterdir()), [])
        (self.tmp / "skills" / "theaipanel").unlink()
        (self.tmp / "skills" / "theaipanel").mkdir()
        (self.tmp / "skills" / "theaipanel" / "SKILL.md").symlink_to(dis / "x.md")
        self.assertEqual(calistir("skill", "--yaz", str(self.tmp / "skills"))[0], 2)
        self.assertFalse((dis / "x.md").exists(), "sarkan baglanti izlenmez")

    def test_gate_stays_with_user(self):
        self.assertIn("Always run `review` with `--gate manual`", BECERI)
        self.assertIn("Silence is not a decision", BECERI)
        self.assertNotIn("--gate auto", BECERI)
        self.assertIn("decisions.yaml", BECERI)


if __name__ == "__main__":
    unittest.main()
