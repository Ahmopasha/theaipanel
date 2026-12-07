"""Adaptör kataloğu ve CLI sorguları için çevrimdışı testler."""
import contextlib
import dataclasses
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from theaipanel import adapters, cli, config
from theaipanel.adapters import ADAPTERS, AdapterInfo, FakeAdapter, catalog, make_adapter
from theaipanel.adapters.agy import model_effort
from theaipanel.preflight import watch_agy_models


class TestKatalog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-katalog-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name).resolve()
        self.cfg = {"bins": {info.name: "panel-test-ikili-yok" for info in catalog() if info.bin_name},
                    "isolation_root": str(self.tmp / "calls")}

    def write_cli(self, name, command):
        path = self.tmp / name
        path.write_text(f"#!/bin/sh\n{command}\n", encoding="utf-8")
        path.chmod(0o755)
        return path

    def test_catalog_metadata(self):
        self.assertEqual(set(ADAPTERS), {info.name for info in catalog()})
        self.assertEqual(catalog()[-1].name, "sahte")
        self.assertNotIn(FakeAdapter, ADAPTERS.values())
        self.assertFalse(hasattr(FakeAdapter, "info"))
        for name, adapter in ADAPTERS.items():
            with self.subTest(name=name):
                info = adapter.info
                self.assertIsInstance(info, AdapterInfo)
                self.assertEqual(info.name, name)
                self.assertTrue(info.brand and info.data_note and all(info.isolation) and info.isolation)
                self.assertNotIn("\n", info.data_note)
                self.assertIsInstance(info.efforts, tuple)
                self.assertIsInstance(info.forbidden_efforts, dict)
                self.assertIn(info.effort_key, ("effort", "reasoning_effort"))
                self.assertIn(info.prompt_channel, ("stdin", "arguman", "arguman+prompt.md"))
                self.assertIsInstance(info.can_edit, bool)
                self.assertIsInstance(info.isolation, tuple)
                if info.bin_name:
                    self.assertTrue(info.install_url.startswith("https://"))
                for args in (info.auth_args, info.models_args):
                    if args is not None:
                        self.assertIsInstance(args, tuple)
                        self.assertTrue(args)
        demo = ADAPTERS["sahte"].info
        self.assertIsNone(demo.bin_name)
        self.assertIsNone(demo.install_url)
        self.assertIs(demo.can_edit, True)
        self.assertEqual(demo.data_note, "Metin makineden çıkmaz.")
        with self.assertRaises(dataclasses.FrozenInstanceError):
            demo.brand = "Degismez"

    def write_adapter_module(self, module_name, adapter_name):
        module = self.tmp / f"{module_name}.py"
        module.write_text(
            "from .base import Adapter, AdapterInfo\n"
            "class TestAdapter(Adapter):\n"
            "    info = AdapterInfo(\n"
            f"        name={adapter_name!r}, brand='Deneme', bin_name='deneme-cli',\n"
            "        install_url='https://example.invalid', data_note='Yerel.',\n"
            "        efforts=('medium',), effort_key='effort', forbidden_efforts={},\n"
            "        prompt_channel='stdin', can_edit=False, isolation=('Yalitim.',),\n"
            "        auth_args=None, models_args=None,\n"
            "    )\n", encoding="utf-8")
        self.addCleanup(sys.modules.pop, f"{adapters.__name__}.{module_name}", None)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_new_module_is_discovered_and_its_bin_used_from_path(self):
        module_name = "katalog_test_adaptoru"
        self.write_adapter_module(module_name, "deneme")
        with mock.patch.object(adapters, "__path__", [*adapters.__path__, str(self.tmp)]), \
                mock.patch.object(adapters, module_name, create=True):
            found = adapters._discover_adapters()

        executable = self.write_cli("deneme-cli", "exit 99")
        cfg_path = self.tmp / "config.yaml"
        entry = {"adapter": "deneme", "effort": "medium"}
        cfg_path.write_text(json.dumps({"editor": entry}), encoding="utf-8")
        with mock.patch.dict(ADAPTERS, found), mock.patch.dict(os.environ, {"PATH": str(self.tmp)}):
            cfg = config.load_config(cfg_path)
            self.assertEqual(config.BIN_NAMES["deneme"], "deneme-cli")
            self.assertEqual(cfg["bins"]["deneme"], str(executable))
            adapter = make_adapter(entry, cfg)
            self.assertIs(type(adapter), found["deneme"])
            self.assertEqual((adapter.name, adapter.effort), ("deneme", "medium"))
            self.assertEqual(catalog()[-1].name, "sahte")

    def test_discover_adapters_rejects_duplicate_adapter_name(self):
        module_name = "katalog_cakisma_adaptoru"
        self.write_adapter_module(module_name, "claude")
        with mock.patch.object(adapters, "__path__", [*adapters.__path__, str(self.tmp)]), \
                mock.patch.object(adapters, module_name, create=True):
            with self.assertRaises(ValueError) as cm:
                adapters._discover_adapters()
        self.assertEqual(str(cm.exception), "araç adı birden çok kez tanımlı: claude")

    def test_supported_and_unsupported_efforts(self):
        cases = [("claude", "xhigh", "ultra", "low, medium, high, xhigh, max"),
                 ("agy", "medium", "ultra", "low, medium, high, xhigh, max"),
                 ("kimi", "max", "medium", "low, high, max")]
        for cli_name, valid, invalid, supported in cases:
            with self.subTest(name=cli_name):
                self.assertEqual(make_adapter({"adapter": cli_name, "effort": valid}, self.cfg).effort, valid)
                with self.assertRaises(ValueError) as cm:
                    make_adapter({"adapter": cli_name, "effort": invalid}, self.cfg)
                self.assertEqual(str(cm.exception),
                                 f"{cli_name} effort={invalid} desteklenmiyor (desteklenen: {supported})")

    def test_empty_efforts_and_codex_forbidden_effort(self):
        for name, key in (("codex", "reasoning_effort"), ("sahte", "effort")):
            with self.subTest(name=name):
                self.assertEqual(ADAPTERS[name].info.efforts, ())
                self.assertEqual(make_adapter({"adapter": name, key: "baska"}, self.cfg).effort, "baska")
        with self.assertRaises(ValueError) as cm:
            make_adapter({"adapter": "codex", "reasoning_effort": "ultra"}, self.cfg)
        self.assertEqual(str(cm.exception), "codex reasoning_effort=ultra kullanılamaz: "
                         "ultra alt ajan (otomatik görev devri) başlatır; hakem yalıtımını bozar")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_list_models_parses_tab_separated_output(self):
        path = self.write_cli("agy", '[ "$*" = "models" ] || exit 9\n'
                              "printf 'Fetching models...\n neon \tNeon (High)\nargon\tArgon\tLight\n\n'\n"
                              "printf 'gizli hata\n' >&2")
        with mock.patch.object(subprocess, "run", wraps=subprocess.run) as run:
            self.assertEqual(ADAPTERS["agy"].list_models(str(path)),
                             [("neon", "Neon (High)"), ("argon", "Argon\tLight")])
            self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual(run.call_args.kwargs["timeout"], 60)
            self.assertIsNone(ADAPTERS["kimi"].list_models(str(path)))
            run.assert_called_once()

        cfg = {"bins": {"agy": str(path)}, "preflight": {"watch_agy_models": ["fetching", "high", "ARGON"]}}
        self.assertEqual(watch_agy_models(cfg), ["fetching: listede yok", "high: listede yok", "ARGON: LISTEDE → argon"])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_list_models_failed_command(self):
        path = self.write_cli("agy", "printf 'model\tAciklama\n'\nexit 1")
        self.assertIsNone(ADAPTERS["agy"].list_models(str(path)))
        self.assertIsNone(ADAPTERS["agy"].list_models(str(self.tmp / "eksik")))

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_list_models_timeout_and_empty_name_lines(self):
        path = self.write_cli("agy", "printf '   \tIsimsiz model\nvalid\tGecerli Model\n'")
        self.assertEqual(ADAPTERS["agy"].list_models(str(path)), [("valid", "Gecerli Model")])

        timeout = subprocess.TimeoutExpired(cmd=[str(path), "models"], timeout=60)
        with mock.patch.object(subprocess, "run", side_effect=timeout):
            self.assertIsNone(ADAPTERS["agy"].list_models(str(path)))

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_adapter_login_status_methods(self):
        for name in ("agy", "kimi", "sahte"):
            with self.subTest(name=name):
                self.assertIsNone(ADAPTERS[name].login_status("panel-test-ikili-yok"))

        claude_ok = self.write_cli("claude-ok", '[ "$*" = "auth status" ] || exit 9\n'
                                   'printf \'{"loggedIn": true, "email": "gizli@example.invalid"}\\n\'\n'
                                   'printf \'gizli stderr\\n\' >&2')
        claude_out = self.write_cli("claude-out", 'printf \'{"loggedIn": false}\\n\'\nexit 1')
        self.assertIs(ADAPTERS["claude"].login_status(str(claude_ok)), True)
        self.assertIs(ADAPTERS["claude"].login_status(str(claude_out)), False)

        codex_ok = self.write_cli("codex-ok", '[ "$*" = "login status" ] || exit 9\n'
                                  'printf \'Logged in using ChatGPT\\n\' >&2')
        codex_out = self.write_cli("codex-out", 'printf \'Not logged in\\n\' >&2\nexit 1')
        self.assertIs(ADAPTERS["codex"].login_status(str(codex_ok)), True)
        self.assertIs(ADAPTERS["codex"].login_status(str(codex_out)), False)

    def run_catalog_command(self, *args, config_path=None, expected_code=0):
        argv = ["adaptorler", *args]
        if config_path is not None:
            argv = ["--config", str(config_path), *argv]
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(config, "DEFAULT_CONFIG", self.tmp / "varsayilan.yaml"), \
                mock.patch.dict(os.environ, {"PATH": str(self.tmp)}), \
                mock.patch.object(subprocess, "Popen") as popen, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(argv), expected_code)
        popen.assert_not_called()
        self.assertEqual(err.getvalue(), "")
        return out.getvalue()

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_adaptorler_without_config(self):
        self.write_cli("agy", "exit 99")
        output = self.run_catalog_command()
        self.assertTrue(output.startswith("Ad | Marka | Kurulu | Çaba düzeyleri | Düzeltici | İstem kanalı | Veri notu\n"))
        self.assertIn("agy | Antigravity (Gemini) | evet | low, medium, high, xhigh, max | evet | "
                      "arguman+prompt.md | Metin Google'a gönderilir.", output)
        self.assertIn("claude | Claude Code | hayır | low, medium, high, xhigh, max | evet | stdin | "
                      "Metin Anthropic'e gönderilir.", output)
        self.assertTrue(output.rstrip().endswith("sahte | Sahte (demo) | evet | - | evet | stdin | "
                                                "Metin makineden çıkmaz."))

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_adaptorler_json_with_bins_and_without_roles(self):
        self.write_cli("claude", "exit 99")
        agy = self.write_cli("ozel-agy", "exit 99")
        kimi = self.write_cli("kimi", "exit 99")
        kimi.chmod(0o644)
        cfg_path = self.tmp / "config.yaml"
        cfg_path.write_text(json.dumps({"bins": {"claude": None, "agy": str(agy)}}), encoding="utf-8")
        rows = json.loads(self.run_catalog_command("--json", config_path=cfg_path))
        self.assertIsInstance(rows, list)
        self.assertEqual(rows[-1]["name"], "sahte")
        by_name = {row["name"]: row for row in rows}
        self.assertEqual(set(by_name), set(ADAPTERS))
        self.assertEqual(by_name["agy"], {"name": "agy", "brand": "Antigravity (Gemini)", "installed": True,
                                         "efforts": ["low", "medium", "high", "xhigh", "max"], "can_edit": True,
                                         "prompt_channel": "arguman+prompt.md", "data_note": "Metin Google'a gönderilir.",
                                         "endpoint": None})
        self.assertIs(by_name["claude"]["installed"], False)
        self.assertIs(by_name["claude"]["can_edit"], True)
        self.assertIs(by_name["kimi"]["installed"], False)
        self.assertIs(by_name["sahte"]["installed"], True)
        self.assertIs(by_name["sahte"]["can_edit"], True)

    def test_adaptorler_invalid_config_returns_error(self):
        cfg_path = self.tmp / "bozuk.yaml"
        cfg_path.write_text("bins: [kapali_degil\n", encoding="utf-8")
        output = self.run_catalog_command(config_path=cfg_path, expected_code=2)
        self.assertIn("Yapılandırma okunamadı:", output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_kimi_run_with_relative_paths(self):
        path = self.write_cli("kimi", 'test "$1" = "--agent-file" && test -r "$2" || exit 9\n'
                              'printf \'{"role":"assistant","content":"TAMAM"}\\n\'')
        run_dir = self.tmp / "run"
        run_dir.mkdir()
        cwd = pathlib.Path.cwd()
        try:
            os.chdir(self.tmp)
            adapter = ADAPTERS["kimi"](str(path), isolation_root="calls")
            os.chdir(run_dir)
            result = adapter.run("istem", 10, raw_dir="raw", label="kimi")
        finally:
            os.chdir(cwd)
        self.assertTrue(result.ok, result.error)
        self.assertEqual(result.text, "TAMAM")
        self.assertTrue((self.tmp / "calls").is_dir())
        self.assertEqual(pathlib.Path(result.stdout_path), run_dir / "raw" / "kimi.stdout")
        self.assertTrue((run_dir / "raw" / "kimi.agent.md").is_file())

    def test_agy_xhigh_suffix_inferred_and_conflict_rejected(self):
        model = "gemini-4-neon-xhigh"
        self.assertEqual(model_effort(model), "xhigh")
        entry = {"adapter": "agy", "model": model}
        for options in (entry, dict(entry, effort="xhigh")):
            with self.subTest(options=options):
                adapter = make_adapter(options, self.cfg)
                self.assertEqual(adapter.effort, "xhigh")
                self.assertNotIn("--effort", adapter.build("istem", 60, self.tmp, self.tmp, "agy").argv)

        with self.assertRaises(ValueError) as cm:
            make_adapter(dict(entry, effort="low"), self.cfg)
        self.assertIn("celiskili ayar verilmez", str(cm.exception))


class TestPaketBasi(unittest.TestCase):
    def test_package_init_has_no_side_effects(self):
        """pyproject sürümü theaipanel.__version__'dan okur; __init__ yalnızca sabit içermeli."""
        import ast
        import pathlib as _pl
        src = (_pl.Path(__file__).resolve().parent.parent / "src" / "theaipanel" / "__init__.py").read_text(encoding="utf-8")
        for node in ast.parse(src).body:
            self.assertIsInstance(node, (ast.Expr, ast.Assign), ast.dump(node)[:80])
            if isinstance(node, ast.Expr):
                self.assertIsInstance(node.value, ast.Constant)

