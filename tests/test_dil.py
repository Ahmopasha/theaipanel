"""Arayüz dili (tr/en) ve İngilizce eşanlamlı komutlar."""
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from tests import TEST_CONFIG
from theaipanel import cli, conditions, dil, loop
from theaipanel import round as rnd


class TestResolve(unittest.TestCase):
    def setUp(self):
        self.saved = dil.current()

    def tearDown(self):
        dil.set_language(self.saved)

    def test_env_wins_over_config_and_locale(self):
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en", "LANG": "tr_TR.UTF-8"}):
            self.assertEqual(dil.resolve("tr"), "en")

    def test_config_then_locale(self):
        env = {k: v for k, v in os.environ.items() if k not in ("THEAIPANEL_LANG", "LC_ALL", "LC_MESSAGES", "LANG")}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(dil.resolve("en"), "en")
            self.assertEqual(dil.resolve("tr"), "tr")
            self.assertEqual(dil.resolve("auto"), "en", "yerel ayar yoksa ingilizce")
            with mock.patch.dict(os.environ, {"LANG": "tr_TR.UTF-8"}):
                self.assertEqual(dil.resolve("auto"), "tr")
                self.assertEqual(dil.resolve(None), "tr")
            with mock.patch.dict(os.environ, {"LC_ALL": "de_DE.UTF-8", "LANG": "tr_TR.UTF-8"}):
                self.assertEqual(dil.resolve(None), "en", "LC_ALL LANG'dan once gelir")

    def test_lc_messages_precedes_lang(self):
        with mock.patch.dict(os.environ, {"LC_MESSAGES": "tr_TR.UTF-8", "LANG": "en_US.UTF-8"}, clear=True):
            self.assertEqual(dil.resolve("auto"), "tr")
            self.assertEqual(dil.resolve("en"), "en")

    def test_invalid_env_language_does_not_override_config(self):
        for invalid, configured in (("translate", "en"), ("entries", "tr"), ("true", "en")):
            with self.subTest(value=invalid), mock.patch.dict(os.environ, {"THEAIPANEL_LANG": invalid}):
                self.assertEqual(dil.resolve(configured), configured)

    def test_peek_ignores_unresolvable_home_directory(self):
        with mock.patch.object(pathlib.Path, "expanduser", side_effect=RuntimeError):
            self.assertIsNone(dil.peek_config_language("~kimse/config.yaml"))

    def test_test_package_pins_turkish_even_from_english_environment(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "-c", "import os, tests; from theaipanel import dil; "
                                   "print(os.environ['THEAIPANEL_LANG'], dil.current())"],
            cwd=root, env={**os.environ, "THEAIPANEL_LANG": "en", "PYTHONPATH": str(root / "src")},
            capture_output=True, text=True, check=True, timeout=60)
        self.assertEqual(result.stdout.split(), ["tr", "tr"])

    def test_env_auto_skips_config_and_blank_locale_vars(self):
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "auto", "LANG": "tr_TR.UTF-8"}, clear=True):
            self.assertEqual(dil.resolve("en"), "tr")
        with mock.patch.dict(os.environ, {"LC_ALL": " ", "LANG": "tr_TR.UTF-8"}, clear=True):
            self.assertEqual(dil.resolve(None), "tr")

    def test_set_language_normalizes(self):
        self.assertEqual(dil.set_language("EN_us"), "en")
        self.assertEqual(dil.set_language("TR"), "tr")

    def test_every_value_has_both_languages(self):
        for key, pair in dil._VALUES.items():
            with self.subTest(key=key):
                self.assertEqual(len(pair), 2)
                self.assertTrue(all(pair))

    def test_normalize(self):
        for value, expected in (("tr", "tr"), ("TR_tr", "tr"), ("en_US", "en"), ("auto", None), ("", None),
                                (None, None), (3, None), ("fr", None), ("en-US", "en"), ("tr@euro", "tr"), ("true", None), ("entries", None)):
            with self.subTest(value=value):
                self.assertEqual(dil.normalize(value), expected)

    def test_text_and_values(self):
        dil.set_language("en")
        self.assertEqual(dil._("evet", "yes"), "yes")
        self.assertEqual(dil.deger("kucuk_revizyon"), "minor revision")
        self.assertEqual(dil.deger("bilinmeyen"), "bilinmeyen")
        dil.set_language("tr")
        self.assertEqual(dil._("evet", "yes"), "evet")
        self.assertEqual(dil.deger("kucuk_revizyon"), "kucuk_revizyon", "Turkcede ic anahtar")

    def test_peek_config_language(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-dil-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        good, bad = tmp / "a.yaml", tmp / "b.yaml"
        good.write_text("ui_language: en\n", encoding="utf-8")
        bad.write_text("ui_language: [\n", encoding="utf-8")
        self.assertEqual(dil.peek_config_language(good), "en")
        self.assertIsNone(dil.peek_config_language(bad))
        self.assertIsNone(dil.peek_config_language(tmp / "yok.yaml"))


class TestCliLanguage(unittest.TestCase):
    def setUp(self):
        self.saved = dil.current()
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-dil-cli-"))
        self.works = self.tmp / "calismalar"
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.works), mock.patch.object(loop, "RUNS_DIR", self.works)]
        for p in self.patches:
            p.start()
        self.cfg_path = self.tmp / "config.yaml"
        self.cfg_path.write_text(TEST_CONFIG.read_text(encoding="utf-8") + f"\nworks_dir: {self.works}\n",
                                 encoding="utf-8")

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
        dil.set_language(self.saved)

    def run_cli(self, *argv, lang="tr"):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": lang}), redirect_stdout(buf):
            code = cli.main(["--config", str(self.cfg_path), *argv])
        return code, buf.getvalue()

    def test_new_in_english_with_english_flags(self):
        code, out = self.run_cli("new", "guide", "--example", lang="en")
        self.assertEqual(code, 0)
        self.assertIn("New work:", out)
        self.assertIn("Next steps:", out)
        self.assertNotIn("Siradaki", out)
        work = next(self.works.iterdir())
        self.assertTrue((work / "metin.md").is_file())

    def test_same_command_in_turkish(self):
        code, out = self.run_cli("new", "rehber", "--ornek")
        self.assertEqual(code, 0)
        self.assertIn("Yeni calisma:", out)

    def test_english_text_flag(self):
        draft = self.tmp / "taslak.md"
        draft.write_text("# Not\n\nBir cumle burada.\n", encoding="utf-8")
        code, _ = self.run_cli("new", "metinli", "--text", str(draft), lang="en")
        self.assertEqual(code, 0)
        work = next(self.works.iterdir())
        self.assertEqual((work / "metin.md").read_text(encoding="utf-8"), draft.read_text(encoding="utf-8"))

    def test_command_aliases(self):
        for alias in ("adapters", "adaptorler"):
            with self.subTest(alias=alias):
                code, out = self.run_cli(alias, lang="en")
                self.assertEqual(code, 0)
                self.assertIn("Name | Brand | Installed", out)
        code, out = self.run_cli("adapters", lang="tr")
        self.assertIn("Ad | Marka | Kurulu", out)

    def test_config_ui_language_used_for_help(self):
        self.cfg_path.write_text(self.cfg_path.read_text(encoding="utf-8") + "ui_language: en\n", encoding="utf-8")
        buf = io.StringIO()
        env = {k: v for k, v in os.environ.items() if k != "THEAIPANEL_LANG"}
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(buf), self.assertRaises(SystemExit):
            cli.main(["--config", str(self.cfg_path), "--help"])
        self.assertIn("multi-model reviewer panel", buf.getvalue())

    def test_preset_alias_maps_to_turkish_name(self):
        with mock.patch.object(cli, "run_setup", return_value=0) as run:
            code, _ = self.run_cli("setup", "--preset", "balanced", "--yes", lang="en")
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.kwargs["preset"], "dengeli")

    def test_commands_named_in_english_messages_parse(self):
        """Ingilizce mesajlarda onerilen her komut ve bayrak gercekten ayristirilabilir."""
        calls = (["continue", "x", "--brief-round"], ["continue", "x", "--verify-round"],
                 ["continue", "x", "--partial-reviewers"], ["holdout", "x", "--on"], ["holdout", "x", "--now"],
                 ["verify"], ["adapters"], ["init", "--fake", "--works-dir", "w"], ["setup", "--preset", "thorough"])
        for argv in calls:
            with self.subTest(argv=argv), mock.patch.object(cli, "cmd_init", return_value=0), \
                    mock.patch.object(cli, "run_setup", return_value=0), \
                    mock.patch.object(cli, "cmd_dogrula", return_value=0), \
                    mock.patch.object(cli, "cmd_holdout", return_value=0), \
                    mock.patch.object(cli, "cmd_adaptorler", return_value=0), \
                    mock.patch.object(loop, "resolve_run", return_value=self.tmp), \
                    mock.patch.object(loop, "continue_run", return_value=0):
                code, _ = self.run_cli(*argv, lang="en")
                self.assertEqual(code, 0)

    def test_init_works_dir_with_english_example(self):
        target = self.tmp / "en.yaml"
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}), redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["--config", str(target), "init", "--fake", "--works-dir", "/tmp/w x"]), 0)
        self.assertIn("works_dir: /tmp/w x", target.read_text(encoding="utf-8"))
        self.assertIn("reviewer-1", target.read_text(encoding="utf-8"))

    def test_init_fake_alias(self):
        target = self.tmp / "yeni.yaml"
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}), redirect_stdout(buf):
            code = cli.main(["--config", str(target), "init", "--fake"])
        self.assertEqual(code, 0)
        self.assertIn("adapter: sahte", target.read_text(encoding="utf-8"))
        self.assertIn("Written:", buf.getvalue())


    def help_text(self, *argv, lang="en"):
        out = io.StringIO()
        env = {k: v for k, v in os.environ.items() if k != "THEAIPANEL_LANG"}
        if lang is not None:
            env["THEAIPANEL_LANG"] = lang
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(out):
            with self.assertRaises(SystemExit) as exit_info:
                cli.main([*argv, "--help"])
        self.assertEqual(exit_info.exception.code, 0)
        return " ".join(out.getvalue().split())

    def test_english_subcommand_help(self):
        for command in ("continue", "brief", "finish", "status", "holdout"):
            with self.subTest(command=command):
                self.assertIn("work folder or name", self.help_text(command))
        for command in ("review", "brief"):
            with self.subTest(command=command):
                self.assertIn("data protection warning", self.help_text(command))
        text = self.help_text("continue")
        self.assertIn("if no reviewer submitted a report", text)
        self.assertIn("while awaiting final acceptance", text)

    def test_argparse_uses_selected_language(self):
        self.assertIn("show this help message and exit", self.help_text(lang="en"))
        self.assertIn("bu yardimi gosterip cikar", self.help_text(lang="tr"))
        for lang, expected in (("tr", "zorunlu"), ("en", "the following arguments are required")):
            with self.subTest(lang=lang):
                err = io.StringIO()
                with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": lang}), redirect_stderr(err):
                    with self.assertRaises(SystemExit) as exit_info:
                        cli.main(["review"])
                self.assertEqual(exit_info.exception.code, 2)
                self.assertIn(expected, err.getvalue().lower())

    def test_help_honors_abbreviated_config_option(self):
        default = self.tmp / "default.yaml"
        default.write_text("ui_language: tr\n", encoding="utf-8")
        override = self.tmp / "override.yaml"
        override.write_text("ui_language: en\n", encoding="utf-8")
        with mock.patch.object(cli, "DEFAULT_CONFIG", default):
            self.assertIn("multi-model reviewer panel", self.help_text(f"--conf={override}", lang=None))
            self.assertIn("multi-model reviewer panel", self.help_text("--conf", str(override), lang=None))
            self.assertIn("cok modelli hakem paneli", self.help_text(lang=None))

    def test_config_like_work_name_does_not_choose_language(self):
        with self.cfg_path.open("a", encoding="utf-8") as f:
            f.write("\nui_language: tr\n")
        override = self.tmp / "override.yaml"
        override.write_text("ui_language: en\n", encoding="utf-8")
        name = f"--config={override}"
        env = {k: v for k, v in os.environ.items() if k != "THEAIPANEL_LANG"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(cli, "cmd_new", return_value=0) as new:
            code = cli.main(["--config", str(self.cfg_path), "new", "--", name])
        self.assertEqual(code, 0)
        self.assertEqual(new.call_args.args[0].ad, name)
        self.assertEqual(dil.current(), "tr")

    def test_verify_alias_runs_dogrula_and_keeps_english(self):
        result = mock.Mock(skipped=[], testsRun=5)
        result.wasSuccessful.return_value = True

        def run_suite(_suite):
            dil.set_language("tr")          # testler dili Turkceye sabitler
            os.environ["THEAIPANEL_LANG"] = "tr"
            return result
        with mock.patch.object(pathlib.Path, "is_file", return_value=True), \
                mock.patch.object(cli, "has_roles", return_value=True), \
                mock.patch.object(conditions, "installed_versions", return_value={}), \
                mock.patch.object(conditions, "record_verified") as record, \
                mock.patch.object(unittest.defaultTestLoader, "discover"), \
                mock.patch.object(unittest, "TextTestRunner") as runner:
            runner.return_value.run.side_effect = run_suite
            buf = io.StringIO()
            with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}), redirect_stdout(buf):
                code = cli.main(["--config", str(self.cfg_path), "verify"])
                env_after = os.environ.get("THEAIPANEL_LANG")
        self.assertEqual(code, 0)
        record.assert_called_once()
        self.assertIn("Done: versions written", buf.getvalue())
        self.assertEqual(env_after, "en")

    def test_all_preset_aliases(self):
        for alias, name in (("economy", "ekonomik"), ("balanced", "dengeli"), ("thorough", "titiz"),
                            ("titiz", "titiz")):
            with self.subTest(alias=alias), mock.patch.object(cli, "run_setup", return_value=0) as run:
                self.run_cli("setup", "--preset", alias, "--yes", lang="en")
                self.assertEqual(run.call_args.kwargs["preset"], name)

    def test_english_flags_parse_to_same_fields(self):
        with mock.patch.object(loop, "resolve_run", return_value=self.tmp), \
                mock.patch.object(loop, "continue_run", return_value=0) as cont:
            self.run_cli("continue", "x", "--verify-round", "--partial-reviewers", "--brief-round", lang="en")
        kw = cont.call_args.kwargs
        self.assertTrue(kw["verify_round"] and kw["partial_reviewers"] and kw["brief_round"])
        new = self.tmp / "yeni-brief.md"
        new.write_text("# Brief\n", encoding="utf-8")
        with mock.patch.object(loop, "resolve_run", return_value=self.tmp), \
                mock.patch("theaipanel.brief.update_brief", return_value=0) as upd:
            self.run_cli("brief", "x", str(new), "--reason", "neden", "--confirm", lang="en")
        self.assertEqual(upd.call_args.args[2], "neden")
        from theaipanel import holdout as ho
        cfg_text = self.cfg_path.read_text(encoding="utf-8") + "holdout: {adapter: kimi}\n"
        self.cfg_path.write_text(cfg_text, encoding="utf-8")
        for flag, on in (("--on", True), ("--off", False)):
            with self.subTest(flag=flag), mock.patch.object(loop, "resolve_run", return_value=self.tmp), \
                    mock.patch.object(ho, "set_enabled", return_value={}) as set_enabled:
                self.run_cli("holdout", "x", flag, lang="en")
                self.assertEqual(set_enabled.call_args.args[1], on)


if __name__ == "__main__":
    unittest.main()
