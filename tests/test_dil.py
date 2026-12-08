"""Panel dili (her zaman Türkçe; ajana dönen MCP yanıtları İngilizce) ve İngilizce komut/seçenek adları."""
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


class TestDil(unittest.TestCase):
    """Panel her zaman Türkçedir; yalnızca MCP'de ajana dönen yanıtlar İngilizcedir."""

    def test_always_turkish_even_with_old_settings(self):
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en", "LANG": "en_US.UTF-8"}):
            self.assertEqual(dil.set_language("en"), "tr")
            self.assertEqual(dil.resolve("en"), "tr")
            self.assertEqual(dil.current(), "tr")
            self.assertEqual(dil._("evet", "yes"), "evet")

    def test_agent_context_is_english_but_dialogs_stay_turkish(self):
        with dil.ajan_icin():
            self.assertEqual(dil._("evet", "yes"), "yes")
            self.assertEqual(dil.kisi("evet", "yes"), "evet")
            with dil.kisi_icin():
                self.assertEqual(dil._("evet", "yes"), "evet")
            self.assertEqual(dil._("evet", "yes"), "yes")
        self.assertEqual(dil._("evet", "yes"), "evet")

    def test_agent_context_does_not_leak_into_other_threads(self):
        import threading
        goren = []
        with dil.ajan_icin():
            t = threading.Thread(target=lambda: goren.append(dil.current()))
            t.start()
            t.join()
        self.assertEqual(goren, ["tr"])

    def test_every_value_has_both_languages(self):
        for key, pair in dil._VALUES.items():
            with self.subTest(key=key):
                self.assertEqual(len(pair), 2)
                self.assertTrue(all(pair))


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
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": lang}), redirect_stdout(buf):   # eski ayar: yok sayılır
            code = cli.main(["--config", str(self.cfg_path), *argv])
        return code, buf.getvalue()

    def test_same_command_in_turkish(self):
        code, out = self.run_cli("new", "rehber", "--ornek")
        self.assertEqual(code, 0)
        self.assertIn("Yeni çalışma:", out)

    def test_english_text_flag(self):
        draft = self.tmp / "taslak.md"
        draft.write_text("# Not\n\nBir cumle burada.\n", encoding="utf-8")
        code, _ = self.run_cli("new", "metinli", "--text", str(draft), lang="en")
        self.assertEqual(code, 0)
        work = next(self.works.iterdir())
        self.assertEqual((work / "metin.md").read_text(encoding="utf-8"), draft.read_text(encoding="utf-8"))

    def test_command_aliases_and_turkish_output(self):
        for alias in ("adapters", "adaptorler"):
            with self.subTest(alias=alias):
                code, out = self.run_cli(alias, lang="en")
                self.assertEqual(code, 0)
                self.assertIn("Ad | Marka | Kurulu", out)

    def help_text(self, *argv):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}), redirect_stdout(out):
            with self.assertRaises(SystemExit) as exit_info:
                cli.main([*argv, "--help"])
        self.assertEqual(exit_info.exception.code, 0)
        return " ".join(out.getvalue().split())

    def test_help_and_argparse_texts_are_turkish(self):
        self.cfg_path.write_text(self.cfg_path.read_text(encoding="utf-8") + "ui_language: en\n", encoding="utf-8")
        text = self.help_text("--config", str(self.cfg_path))
        self.assertIn("hakem paneli", text)
        self.assertNotIn("show this help message", text)
        err = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}), redirect_stderr(err):
            with self.assertRaises(SystemExit) as exit_info:
                cli.main(["review"])
        self.assertEqual(exit_info.exception.code, 2)
        self.assertIn("eksik", err.getvalue().lower())

    def test_help_command_shows_every_command_and_option(self):
        code, out = self.run_cli("help")
        self.assertEqual(code, 0)
        self.assertIn("KOMUTLAR VE SEÇENEKLER", out)
        for komut in ("init", "setup", "new", "review", "continue", "brief", "finish", "status", "holdout", "verify",
                      "doctor", "adapters", "ui", "skill", "integrate", "key", "mcp", "preflight", "archive",
                      "unarchive", "delete", "restore", "trash"):
            self.assertIn(f"kullanım: theaipanel {komut} ", out, komut)
        for secenek in ("--rubric", "--over-limit", "--no-browser", "--dry-run", "--allow-sleep"):
            self.assertIn(secenek, out)
        self.assertNotIn("theaipanel dogrula", out, "gizli eski adlar tam yardımda da görünmez")
        code, out = self.run_cli("help", "review")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("kullanım: theaipanel review"), out[:80])
        self.assertEqual(self.run_cli("help", "dogrula")[1].split()[:3], ["kullanım:", "theaipanel", "verify"])
        self.assertEqual(self.run_cli("help", "yok")[0], 2)

    def test_commands_document_is_up_to_date(self):
        """docs/komutlar.md her komutu ve seçeneği içerir (değişince: scripts/komutlar_belgesi.py)."""
        import argparse
        belge = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "komutlar.md").read_text(encoding="utf-8")
        parser = {}

        def yakala(self_, *a, **k):
            parser["p"] = self_
            raise SystemExit(0)
        with mock.patch.object(argparse.ArgumentParser, "parse_args", yakala), self.assertRaises(SystemExit):
            cli.main(["help"])
        sub = next(a for a in parser["p"]._actions if isinstance(a, argparse._SubParsersAction))
        for eylem in sub._choices_actions:
            self.assertIn(f"theaipanel {eylem.dest} — {eylem.help}", belge, "belgeyi yeniden üretin")
            for secenek in sub.choices[eylem.dest]._option_string_actions:
                self.assertIn(secenek, belge, f"{eylem.dest} {secenek}: belgeyi yeniden üretin")

    def test_long_help_is_paged_only_on_a_terminal(self):
        from theaipanel import sayfa
        uzun = "satır\n" * 500

        class Terminal(io.StringIO):
            def isatty(self):
                return True
        with mock.patch.object(sys.stdin, "isatty", return_value=True), \
                mock.patch.dict(os.environ, {"THEAIPANEL_SAYFALAMA": ""}):
            self.assertTrue(sayfa.sayfalanmali(uzun, Terminal()))
            self.assertFalse(sayfa.sayfalanmali("kısa\n", Terminal()))
            self.assertFalse(sayfa.sayfalanmali(uzun, io.StringIO()), "dosyaya ya da boruya giden çıktı sayfalanmaz")
            with mock.patch.dict(os.environ, {"THEAIPANEL_SAYFALAMA": "0"}):
                self.assertFalse(sayfa.sayfalanmali(uzun, Terminal()))
        with mock.patch.object(sayfa, "sayfalanmali", return_value=True), mock.patch("pydoc.pager") as pager:
            sayfa.sayfala(uzun)
        pager.assert_called_once_with(uzun)

    def test_old_turkish_names_are_hidden_aliases(self):
        cevir = cli._eski_adlari_cevir
        self.assertEqual(cevir(["dogrula", "--araclar", "agy"]), ["verify", "--tools", "agy"])
        self.assertEqual(cevir(["--config", "dogrula", "adaptorler"]), ["--config", "dogrula", "adapters"])
        self.assertEqual(cevir(["setup", "--on-ayar", "titiz"]), ["setup", "--preset", "thorough"])
        self.assertEqual(cevir(["setup", "--on-ayar=ekonomik"]), ["setup", "--preset=economy"])
        self.assertEqual(cevir(["new", "--", "--ornek"]), ["new", "--", "--ornek"])     # çalışma adı değişmez
        self.assertEqual(cevir(["new", "x", "--text", "--ornek"]), ["new", "x", "--text", "--example"])
        yardim = io.StringIO()
        with redirect_stdout(yardim), self.assertRaises(SystemExit):
            cli.main(["--help"])
        for eski in ("dogrula", "adaptorler", "entegre", "anahtar", "beceri"):
            self.assertNotRegex(yardim.getvalue(), rf"(?m)^\s+{eski}\b")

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
