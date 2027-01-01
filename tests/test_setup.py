"""Kurulum sihirbazının sahte CLI'larla çevrimdışı sınanması."""
import contextlib
import io
import os
import pathlib
import tempfile
import unittest
from importlib.resources import files
from unittest import mock

import yaml

from theaipanel import cli, config, setup
from theaipanel.adapters import ADAPTERS, base, catalog, make_adapter


CLAUDE_MODEL = "claude-opus-5-6"
CODEX_MODEL = "gpt-6.2-sol"
AGY_MODEL = "gemini-4-neon-high"
KIMI_MODEL = "kimi-code/k3.1-pro"


class TestSetup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="panel-setup-")
        self.addCleanup(temp.cleanup)
        self.tmp = pathlib.Path(temp.name).resolve()
        self.bin_dir = self.tmp / "bin"
        self.bin_dir.mkdir()
        self.target = self.tmp / "ayarlar" / "config.yaml"
        self.backup = self.target.with_suffix(".yaml.bak")
        path = mock.patch.dict(os.environ, {"PATH": str(self.bin_dir)})
        path.start()
        self.addCleanup(path.stop)
        # Bu bilgisayarda Ollama kurulu olsa da testler onu görmez (yerel model testi kendisi açar).
        ollama = mock.patch.object(ADAPTERS["ollama"], "kurulu_mu", return_value=False)
        ollama.start()
        self.addCleanup(ollama.stop)

    def test_ollama_only_user_can_set_up_without_subscription(self):
        # README abonelik gerektirmeyen yol olarak Ollama'yı anlatır: yalnızca Ollama'sı olan kişi kurulum yapabilmeli.
        with mock.patch.object(ADAPTERS["ollama"], "kurulu_mu", return_value=True), \
                mock.patch.object(ADAPTERS["ollama"], "list_models_cfg",
                                  return_value=[("qwen3:14b", "qwen3:14b"), ("gemma3:12b", "gemma3:12b")]):
            output, _p = self.run_setup(yes=True)
        cfg = yaml.safe_load(self.target.read_text(encoding="utf-8"))
        self.assertEqual([(r["adapter"], r["model"]) for r in cfg["reviewers"]], [("ollama", "qwen3:14b")])
        self.assertEqual((cfg["editor"]["adapter"], cfg["editor"]["model"]), ("ollama", "qwen3:14b"))
        self.assertEqual(cfg["reviser"]["adapter"], "ollama")
        self.assertNotIn("bins", cfg)
        self.assertIn("çıkmaz", output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_local_model_is_not_a_default_reviewer_next_to_subscriptions(self):
        """Ölçümde yerel model sorunların çok azını buldu: abonelikli araç varken yalnızca kullanıcı seçerse girer."""
        self.write_claude()
        self.write_cli("codex")
        with mock.patch.object(ADAPTERS["ollama"], "kurulu_mu", return_value=True), \
                mock.patch.object(ADAPTERS["ollama"], "list_models_cfg", return_value=[("qwen3:14b", "qwen3:14b")]):
            for preset in ("dengeli", "titiz"):
                with self.subTest(preset=preset):
                    output, _p = self.run_setup(yes=True, preset=preset)
                    self.assertEqual([r["adapter"] for r in self.read_config()["reviewers"]], ["claude", "codex"])
                    self.assertIn("Yerel model varsayılan hakemler arasında değil", output)
                    self.target.unlink()

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_single_preset_uses_one_strong_reviewer(self):
        self.write_all_clis()
        output, _p = self.run_setup(yes=True, preset="tek")
        cfg = self.read_config()
        self.assertEqual((len(cfg["reviewers"]), cfg["min_reviewers"], cfg["max_rounds"]), (1, 1, 2))
        self.assertEqual(cfg["reviewers"][0]["effort"], "high")
        self.assertNotIn("UYARI: Tek hakem", output)     # kullanıcı bunu bilerek seçti

    def test_no_cli_and_no_local_model_points_to_ollama(self):
        output, _p = self.run_setup(yes=True, code=2)
        self.assertIn("theaipanel ollama install", output)

    def write_cli(self, name, command="exit 99", *, bin_dir=None):
        path = (bin_dir or self.bin_dir) / name
        path.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "$0.calls"\n{command}\n', encoding="utf-8")
        path.chmod(0o755)
        return path

    def write_claude(self, **kwargs):
        return self.write_cli("claude", '[ "$*" = "auth status" ] || exit 9\n'
                              "printf '%s\\n' '{\"loggedIn\":true,\"email\":\"gizli@example.invalid\","
                              "\"name\":\"Gizli Kullanici\"}'\n"
                              "printf 'gizli-stderr\\n' >&2", **kwargs)

    def write_all_clis(self):
        self.write_claude()
        self.write_cli("codex", '[ "$*" = "login status" ] || exit 9\n'
                       "printf 'Not logged in\\n' >&2\nexit 1")
        self.write_cli("agy", '[ "$*" = "models" ] || exit 9\n'
                       "printf 'neon-high\tNeon (High)\nargon\tArgon\n'")
        self.write_cli("kimi")

    def run_setup(self, answers=(), *, code=0, **kwargs):
        ask, out = mock.Mock(side_effect=answers), mock.Mock()
        self.assertEqual(setup.run_setup(self.target, ask=ask, out=out, is_tty=True, **kwargs), code)
        if kwargs.get("yes"):
            ask.assert_not_called()
        else:
            self.assertEqual(ask.call_count, len(answers))
        output = "\n".join(call.args[0] for call in out.call_args_list)
        prompts = "\n".join(call.args[0] for call in ask.call_args_list)
        return output, prompts

    def run_cli(self, *args, code=0):
        out = io.StringIO()
        stdin = mock.Mock()
        stdin.isatty.return_value = False
        stdin.readline.side_effect = AssertionError("etkilesimsiz testte girdi okunmamali")
        with mock.patch.object(config, "DEFAULT_CONFIG", self.target), mock.patch("sys.stdin", stdin), \
                contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(list(args)), code)
        stdin.readline.assert_not_called()
        return out.getvalue()

    def read_config(self):
        return yaml.safe_load(self.target.read_text(encoding="utf-8"))

    def assert_roles_work(self, expected_roles):
        cfg = config.load_config(self.target)
        self.assertTrue(config.has_roles(cfg))
        entries = cfg["reviewers"] + [cfg["editor"], cfg["reviser"]]
        if cfg["holdout"]:
            entries.append(cfg["holdout"])
        self.assertEqual([(adapter.name, adapter.model, adapter.effort)
                          for adapter in (make_adapter(entry, cfg) for entry in entries)], expected_roles)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_three_presets_without_questions(self):
        self.write_all_clis()
        agy = ("agy", AGY_MODEL, "high")
        cases = (("ekonomik", 3, "medium", [("codex", CODEX_MODEL, None)]),
                 ("dengeli", 5, "high", [("codex", CODEX_MODEL, "high"), agy]),
                 ("titiz", 6, "max", [("codex", CODEX_MODEL, "high"), agy, ("kimi", KIMI_MODEL, "max")]))
        for preset, rounds, effort, other_reviewers in cases:
            with self.subTest(preset=preset):
                output, _ = self.run_setup(yes=True, preset=preset)
                raw = self.target.read_text(encoding="utf-8")
                self.assertTrue(raw.startswith("# The AI Panel kurulum sihirbazı"))
                cfg = self.read_config()
                self.assertEqual(list(cfg), ["works_dir", "max_rounds", "min_reviewers", "reviewers",
                                             "editor", "reviser"])
                self.assertEqual(cfg["works_dir"], config.DEFAULT_WORKS_DIR)
                self.assertEqual(cfg["min_reviewers"], 2)
                self.assertEqual(cfg["max_rounds"], rounds)
                claude = ("claude", CLAUDE_MODEL, effort)
                reviewers = [claude, *other_reviewers]
                self.assert_roles_work(reviewers + [claude] * 2)
                names = [name for name, _, _ in reviewers]
                self.assertEqual([r["id"] for r in cfg["reviewers"]], [f"hakem-{name}" for name in names])
                self.assertTrue(cfg["reviser"]["edit"])
                en_cok = rounds * (len(names) + 2)
                self.assertIn(f"tur başına {len(names) + 2}; {rounds} turun hepsi kullanılırsa {en_cok}.", output)
                self.assertIn(f"en kötü durumda {en_cok * 2} deneme", output, "yeniden denemeler de sayılır")
                for secret in ("gizli@example.invalid", "Gizli Kullanici", "gizli-stderr", "Not logged in"):
                    self.assertNotIn(secret, raw + output)
                self.target.unlink()
        self.assertFalse((self.bin_dir / "agy.calls").exists())
        self.assertFalse((self.bin_dir / "kimi.calls").exists())

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_economic_uses_low_when_medium_is_unavailable(self):
        self.write_claude()
        self.write_cli("kimi")
        self.run_setup(yes=True, preset="ekonomik")
        claude = ("claude", CLAUDE_MODEL, "medium")
        self.assert_roles_work([claude, ("kimi", KIMI_MODEL, "low"), claude, claude])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_yes_writes_recommendations_for_all_four_clis(self):
        self.write_all_clis()
        self.run_cli("setup", "--yes", "--preset", "titiz")
        cfg = self.read_config()
        self.assertEqual(cfg["reviewers"], [
            {"id": "hakem-claude", "adapter": "claude", "model": CLAUDE_MODEL, "effort": "max", "enabled": True},
            {"id": "hakem-codex", "adapter": "codex", "model": CODEX_MODEL, "reasoning_effort": "high",
             "enabled": True},
            {"id": "hakem-agy", "adapter": "agy", "model": AGY_MODEL, "enabled": True},
            {"id": "hakem-kimi", "adapter": "kimi", "model": KIMI_MODEL, "effort": "max", "enabled": True},
        ])

    def test_packaged_recommended_models_include_all_four_brands(self):
        self.assertTrue((files("theaipanel") / "veri" / "onerilen-modeller.yaml").is_file())
        self.assertEqual(set(config.recommended_models()), {"claude", "codex", "agy", "kimi"})

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_empty_model_answer_selects_recommendation_and_dash_uses_cli_default(self):
        self.write_claude()
        self.write_cli("agy", f"printf 'argon\\tArgon\\n{AGY_MODEL}\\tNeon (High)\\n'")
        output, prompts = self.run_setup([
            "2", "",            # Hakem: önerilen agy modeli ve adındaki efor
            "", "-", "",        # Editör: agy model varsayılanı ve dengeli efor
            "", "", "",         # Revizör: önerilen Claude modeli ve eforu
            "e", "2", "", "",   # Son sınav hakemi ve yazma onayı
        ], preset="dengeli")
        self.assertIn(f"2) {AGY_MODEL} (önerilen) | Neon (High)", output)
        self.assertIn(f"Model numarası veya adı [önerilen: {AGY_MODEL}]", prompts)
        self.assertIn("- ile CLI varsayılanı", prompts)
        self.assertNotIn("model listesinde yok", output)
        self.assertNotIn("model", self.read_config()["editor"])
        self.assert_roles_work([("agy", AGY_MODEL, "high"), ("agy", None, "high"),
                                ("claude", CLAUDE_MODEL, "high"), ("agy", AGY_MODEL, "high")])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_recommendation_remains_default_when_absent_from_cli_results(self):
        self.write_claude()
        for command, warn in (("printf 'argon\\tArgon\\n'", True), ("exit 0", False)):
            with self.subTest(warn=warn):
                self.write_cli("agy", command)
                output, prompts = self.run_setup([
                    "2", "",              # Hakem: öneriyi kabul et
                    "1", "", "",          # Editör: Claude
                    "", "", "",           # Revizör: Claude
                    "", "",               # Son sınavı atla ve yaz
                ], preset="dengeli")
                self.assertEqual(f"UYARI: Önerilen {AGY_MODEL} model listesinde yok." in output, warn)
                self.assertEqual("Model numarası veya adı" in prompts, warn)
                self.assertIn(f"[önerilen: {AGY_MODEL}]", prompts)
                self.assert_roles_work([("agy", AGY_MODEL, "high"), ("claude", CLAUDE_MODEL, "high"),
                                        ("claude", CLAUDE_MODEL, "high")])
                self.target.unlink()

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_dash_clears_recommended_model_on_free_text_clis_and_missing_list_allows_override(self):
        self.write_claude()
        self.write_cli("codex")
        self.write_cli("agy", "printf 'argon\\tArgon\\n'")
        output, prompts = self.run_setup([
            "2,3",              # Hakemler: Codex ve agy
            "-", "",            # Codex: CLI model varsayılanı, önerilen efor
            "1", "",            # agy: listeden Argon, dengeli efor
            "1", "-", "",       # Editör (Claude): CLI model varsayılanı, dengeli efor
            "1", "", "",        # Revizör (Claude): önerilen model ve efor
            "", "",             # Son sınavı atla ve yaz
        ], preset="dengeli")
        self.assertIn(f"UYARI: Önerilen {AGY_MODEL} model listesinde yok.", output)
        self.assertEqual(output.count("model listesinde yok"), 1)
        self.assertIn(f"Model adı [önerilen: {CODEX_MODEL}] (- ile CLI varsayılanı) ", prompts)
        self.assertIn(f"Model adı [önerilen: {CLAUDE_MODEL}] (- ile CLI varsayılanı) ", prompts)
        cfg = self.read_config()
        self.assertNotIn("model", cfg["reviewers"][0])
        self.assertNotIn("model", cfg["editor"])
        self.assert_roles_work([("codex", None, "high"), ("agy", "argon", "high"),
                                ("claude", None, "high"), ("claude", CLAUDE_MODEL, "high")])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_missing_or_broken_recommendations_keep_previous_defaults(self):
        self.write_claude()
        self.write_cli("codex")
        recommendations = self.tmp / "onerilen-modeller.yaml"
        cases = (None, b"", b"claude: [\n", b"\xff", b"- sadece-liste\n", b"claude: opus\n",
                 b"claude: {model: 123}\n", b"claude: {model: opus, effort: []}\n")
        with mock.patch.object(config, "RECOMMENDED_MODELS_FILE", recommendations):
            for content in cases:
                with self.subTest(content=content):
                    if content is not None:
                        recommendations.write_bytes(content)
                    with self.assertLogs(config.__name__, level="DEBUG"):
                        self.assertEqual(config.recommended_models(), {})
                    self.run_setup(yes=True)
                    claude = ("claude", None, "high")
                    self.assert_roles_work([claude, ("codex", None, None), claude, claude])
                    _, prompts = self.run_setup([""] * 13, preset="dengeli", force=True)
                    self.assertIn("Model adı (boş: CLI varsayılanı)", prompts)
                    self.assert_roles_work([claude, ("codex", None, None), claude, claude])
                    self.target.unlink()

    def test_recommended_models_drops_invalid_records_and_keeps_valid_ones(self):
        recommendations = self.tmp / "onerilen-modeller.yaml"
        valid = f"kimi: {{model: {KIMI_MODEL}, effort: high}}\n".encode("utf-8")
        expected = {"kimi": {"model": KIMI_MODEL, "effort": "high"}}
        invalid_cases = (
            b"claude: {}\n",
            b"claude: {effort: high}\n",
            b"claude: {model: '-'}\n",
            b"claude: {model: ''}\n",
            b"claude: {model: opus, effort: '-'}\n",
            b"claude: {model: opus, effort: ''}\n",
            b"claude: {model: opus, effort: null}\n",
            b"claude: {model: 'opus 5', effort: high}\n",
            b"claude: {model: opus, effort: 'high max'}\n",
            b'claude: {model: "opus\\x1b", effort: high}\n',
            b'claude: {model: opus, effort: "high\\x07"}\n',
            b'claude: {model: "opus\\n", effort: high}\n',
            b'claude: {model: "op\\u00fcs", effort: high}\n',
            b"claude: {model: opus, effort: 'high+'}\n",
        )
        with mock.patch.object(config, "RECOMMENDED_MODELS_FILE", recommendations):
            for content in invalid_cases:
                with self.subTest(content=content):
                    recommendations.write_bytes(content + valid)
                    with self.assertLogs(config.__name__, level="DEBUG") as logs:
                        self.assertEqual(config.recommended_models(), expected)
                    self.assertIn("claude", logs.output[0])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_recommended_effort_respects_preset_and_adapter_constraints(self):
        self.write_claude()
        self.write_cli("codex")
        self.write_cli("kimi")
        recommendations = self.tmp / "onerilen-modeller.yaml"
        cases = (("dengeli", "xhigh", "xhigh", None), ("dengeli", "low", "high", None),
                 ("dengeli", "ultra", "high", None), ("ekonomik", "max", "medium", None),
                 ("titiz", "high", "max", "max"))
        with mock.patch.object(config, "RECOMMENDED_MODELS_FILE", recommendations):
            for preset, effort, claude_effort, kimi_effort in cases:
                with self.subTest(preset=preset, effort=effort):
                    recommendations.write_text(yaml.safe_dump({
                        "claude": {"model": "opus", "effort": effort},
                        "codex": {"model": "sol", "effort": "ultra"},
                        "kimi": {"model": "k3", "effort": "medium"},
                    }), encoding="utf-8")
                    self.run_setup(yes=True, preset=preset)
                    claude = ("claude", "opus", claude_effort)
                    reviewers = [claude, ("codex", "sol", None)]
                    if preset != "ekonomik":
                        reviewers.append(("kimi", "k3", kimi_effort or "high"))
                    self.assert_roles_work(reviewers + [claude] * 2)
                    self.target.unlink()

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_interactive_roles_and_optional_holdout(self):
        self.write_all_clis()
        output, prompts = self.run_setup([
            "baska", "",                       # Dengeli ön ayar
            "1,9", "3,3,2",                    # İki agy ve bir Codex hakemi
            "9", "1",                          # agy modelindeki efor eki kullanılır
            "yeni-model", "8", "2",             # Listede olmayan model ve medium eforu
            "codex-hakem", "ultra", "xhigh",    # Serbest model ve yasak efor
            "0", "4", "", "",                  # Kimi editör, varsayılan model ve high eforu
            "9", "", "claude-revizor", "1",     # Claude revizör (varsayilan), low eforu
            "e", "2", "codex-son", "high", "",  # Yapılandırılmış fakat kapalı son sınav
        ])
        cfg = self.read_config()
        self.assertEqual(cfg["reviewers"], [
            {"id": "hakem-agy", "adapter": "agy", "model": "neon-high", "enabled": True},
            {"id": "hakem-agy-2", "adapter": "agy", "model": "yeni-model", "effort": "medium", "enabled": True},
            {"id": "hakem-codex", "adapter": "codex", "model": "codex-hakem", "reasoning_effort": "xhigh",
             "enabled": True},
        ])
        self.assertEqual(cfg["holdout"], {"adapter": "codex", "model": "codex-son", "reasoning_effort": "high",
                                          "enabled": False})
        self.assertTrue(cfg["reviser"]["edit"])
        self.assert_roles_work([("agy", "neon-high", "high"), ("agy", "yeni-model", "medium"),
                                ("codex", "codex-hakem", "xhigh"), ("kimi", KIMI_MODEL, "high"),
                                ("claude", "claude-revizor", "low"), ("codex", "codex-son", "high")])
        for line in ("Geçersiz hazır ayar", "Geçersiz hakem numarası", "Geçersiz model numarası",
                     "yeni-model model listesinde yok", "Geçersiz çaba düzeyi", "Bu çaba düzeyi kullanılamaz (ultra)",
                     "Geçersiz CLI numarası", "1) neon-high | Neon (High)", "3) high (varsayılan)",
                     "Claude Code | giriş yapıldı | Metin Anthropic'e gönderilir.",
                     "Codex | giriş yapılmamış | Metin OpenAI'a gönderilir.",
                     "Antigravity (Gemini) | giriş durumu bilinmiyor | Metin Google'a gönderilir.",
                     "hakem-agy | Antigravity (Gemini) | neon-high | high",
                     "tur başına 5; 5 turun hepsi kullanılırsa 26 (bağımsız hakem dahil)", "en kötü durumda 52 deneme", "theaipanel preflight (kullanım hakkı harcar)"):
            self.assertIn(line, output)
        self.assertIn("Yazılsın mı? [E/h]", prompts)
        self.assertNotIn("gizli@example.invalid", output + prompts + self.target.read_text(encoding="utf-8"))
        for name, command in (("agy", "models"), ("claude", "auth status"), ("codex", "login status")):
            self.assertEqual((self.bin_dir / f"{name}.calls").read_text(encoding="utf-8").splitlines(), [command])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_failed_model_list_falls_back_to_free_text(self):
        self.write_claude()
        self.write_cli("agy", "printf 'yanlis-model\tBasarisiz liste\n'\nexit 1")
        output, prompts = self.run_setup(["2", "ozel-model", "", "", "-", "", "", "", "", "", ""],
                                         preset="ekonomik")
        self.assert_roles_work([("agy", "ozel-model", "medium"), ("agy", None, "medium"),
                                ("claude", CLAUDE_MODEL, "medium")])
        self.assertNotIn("yanlis-model", output)
        self.assertNotIn("model listesinde yok", output)
        self.assertNotIn("Model numarası", prompts)
        self.assertIn("Editör numarası [2]", prompts)
        self.assertIn("Tek hakem seçildi", output)
        self.assertEqual((self.bin_dir / "agy.calls").read_text(encoding="utf-8"), "models\n")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_adapter_probe_exceptions_fall_back(self):
        self.write_claude()
        self.write_cli("agy")
        error = RuntimeError("gizli-adaptor-hatasi")
        with mock.patch.object(ADAPTERS["claude"], "login_status", side_effect=error) as login, \
                mock.patch.object(ADAPTERS["agy"], "list_models", side_effect=error) as models:
            output, prompts = self.run_setup(["2", "ozel-model", "", "", "-", "", "", "", "", "", ""],
                                             preset="dengeli")
        login.assert_called_once_with(str(self.bin_dir / "claude"))
        models.assert_called_once_with(str(self.bin_dir / "agy"))
        self.assertIn("Claude Code | giriş durumu bilinmiyor", output)
        self.assertNotIn("Model numarası", prompts)
        self.assertNotIn(str(error), output)
        self.assertEqual(self.read_config()["reviewers"][0]["model"], "ozel-model")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_hanging_cli_probes_time_out(self):
        self.write_cli("claude", "printf '%s\\n' '{\"loggedIn\":true}'\nexec /bin/sleep 5")
        self.write_cli("agy", "printf 'zaman-asimi-modeli\\tModel\\n'\nexec /bin/sleep 5")
        with mock.patch.multiple(base, AUTH_TIMEOUT=1.0, MODELS_TIMEOUT=1.0):   # yuk altinda kabuk acilisi icin pay
            output, prompts = self.run_setup(["2", "ozel-model", "", "", "-", "", "", "", "", "", ""],
                                             preset="dengeli")
        self.assertIn("Claude Code | giriş durumu bilinmiyor", output)
        self.assertNotIn("zaman-asimi-modeli", output)
        self.assertNotIn("Model numarası", prompts)
        self.assertEqual(self.read_config()["reviewers"][0]["model"], "ozel-model")
        for name, command in (("claude", "auth status"), ("agy", "models")):
            self.assertEqual((self.bin_dir / f"{name}.calls").read_text(encoding="utf-8"), f"{command}\n")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_probe_stderr_is_not_written_to_fd_two(self):
        self.write_all_clis()
        self.write_cli("agy", "printf 'gizli-model-stderr\\n' >&2\nprintf 'argon\\tArgon\\n'")
        with (self.tmp / "stderr.log").open("w+", encoding="utf-8") as captured:
            saved_stderr = os.dup(2)
            try:
                os.dup2(captured.fileno(), 2)
                with contextlib.redirect_stderr(captured):
                    output, _ = self.run_setup(["3", "1", "", "", "-", "", "", "", "", "", ""],
                                               preset="dengeli")
            finally:
                os.dup2(saved_stderr, 2)
                os.close(saved_stderr)
            captured.seek(0)
            self.assertEqual(captured.read(), "")
        self.assertIn("Codex | giriş yapılmamış", output)
        self.assertIn("1) argon | Argon", output)
        for name, command in (("claude", "auth status"), ("codex", "login status"), ("agy", "models")):
            self.assertEqual((self.bin_dir / f"{name}.calls").read_text(encoding="utf-8"), f"{command}\n")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_model_names_and_descriptions_are_stripped_of_controls(self):
        self.write_claude()
        self.write_cli("agy", "printf '\\033 \\033\\tBos model\\nne\\033on\\177\\tNe\\007on \\342\\200\\256Model\\n'")
        output, _ = self.run_setup(["2", "1", "", "", "-", "", "", "", "", "", ""], preset="dengeli")
        self.assertNotIn("Boş model", output)
        self.assertIn("1) neon | Neon Model", output)
        self.assertIn("hakem-agy | Antigravity (Gemini) | neon | high", output)
        for control in ("\x1b", "\x7f", "\x07", "\u202e"):
            self.assertNotIn(control, output)
        self.assertEqual(self.read_config()["reviewers"][0]["model"], "neon")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_numeric_choices_require_ascii_digits_and_effort_is_lowercased(self):
        self.write_all_clis()
        output, _ = self.run_setup([
            "+1", "١", "1, 3", "3",     # Hakem: agy
            "+1", "١", "²", "2",       # Model: argon
            "+1", "١", "HiGh",         # Efor: high
            "+1", "١", "2", "", "ULTRA", "XHiGH",  # Editör: Codex, serbest efor
            "", "", "MeDiUm",          # Revizör: Claude
            "", "",
        ], preset="dengeli")
        self.assertEqual(output.count("Geçersiz hakem numarası"), 3)
        self.assertEqual(output.count("Geçersiz model numarası"), 3)
        self.assertEqual(output.count("Geçersiz çaba düzeyi"), 2)
        self.assertEqual(output.count("Geçersiz CLI numarası"), 2)
        self.assertIn("Bu çaba düzeyi kullanılamaz (ultra)", output)
        self.assert_roles_work([("agy", "argon", "high"), ("codex", CODEX_MODEL, "xhigh"),
                                ("claude", CLAUDE_MODEL, "medium")])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_free_text_model_and_effort_reject_spaces_and_controls(self):
        self.write_claude()
        self.write_cli("codex")
        output, _ = self.run_setup([
            "2", " model", "model name", "model\x00", "Model-1",
            "high\t", "hi gh", "high\x1b", "\u00a0", "HiGh",
            "", "", "",  # Editör
            "", "", "",  # Revizör
            "", "",
        ], preset="dengeli")
        self.assertEqual(output.count("Model adı boşluk veya kontrol karakteri içeremez."), 3)
        self.assertEqual(output.count("Çaba düzeyi boşluk veya kontrol karakteri içeremez."), 4)
        self.assertNotIn("\x00", output)
        self.assertNotIn("\x1b", output)
        self.assert_roles_work([("codex", "Model-1", "high"), ("codex", CODEX_MODEL, "high"),
                                ("claude", CLAUDE_MODEL, "high")])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_no_installed_clis_lists_install_links(self):
        self.write_cli("sahte")
        output, _ = self.run_setup(yes=True, code=2)
        self.assertIn("Kurulu CLI ya da indirilmiş yerel model bulunamadı", output)
        self.assertIn("theaipanel init --fake", output)
        for info in catalog():
            if info.install_url and info.bin_name:          # CLI olmayan adaptor sihirbazda listelenmez
                self.assertIn(info.install_url, output)
        self.assertNotIn("Sahte (demo)", output)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.bin_dir / "sahte.calls").exists())

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_text_reviser_is_chosen_when_no_file_editing_cli(self):
        self.write_cli("agy")
        self.write_cli("kimi")
        self.run_setup(yes=True)
        cfg = self.read_config()
        self.assertIn(cfg["reviser"]["adapter"], ("agy", "kimi"))
        self.assertTrue(cfg["reviser"]["edit"])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_existing_config_requires_force_then_is_backed_up(self):
        self.write_claude()
        self.target.parent.mkdir()
        previous = ("# kullanici ayarlari\nworks_dir: ~/özel-kök\n"
                    "data_guard: {enabled: false, patterns: ['müşteri-[0-9]+'], extra: {flag: true}}\n"
                    f"bins: {{claude: {self.tmp / 'eski-claude'}}}\nreviewers: []\n").encode()
        self.target.write_bytes(previous)
        output = self.run_cli("--config", str(self.target), "setup", "--yes", code=2)
        self.assertIn("--force", output)
        self.assertEqual(self.target.read_bytes(), previous)
        self.assertFalse(self.backup.exists())
        self.assertFalse((self.bin_dir / "claude.calls").exists())

        output = self.run_cli("--config", str(self.target), "setup", "--yes", "--force")
        self.assertEqual(self.backup.read_bytes(), previous)
        cfg = self.read_config()
        self.assertEqual(cfg["works_dir"], "~/özel-kök")
        self.assertEqual(cfg["data_guard"], {"enabled": False, "patterns": ["müşteri-[0-9]+"], "extra": {"flag": True}})
        self.assertIn("müşteri-", self.target.read_text(encoding="utf-8"))
        self.assertNotIn("bins", cfg)
        self.assertEqual(cfg["min_reviewers"], 1)
        self.assertEqual(cfg["max_rounds"], 5)
        self.assert_roles_work([("claude", CLAUDE_MODEL, "high")] * 3)
        self.assertIn("kullanılırsa 15.", output)
        self.assertIn("bins.claude yolu kullanılamıyor. PATH'teki Claude Code kullanılacak.", output)
        self.assertEqual((self.bin_dir / "claude.calls").read_text(encoding="utf-8"), "auth status\n")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_bin_off_path_is_used_and_carried(self):
        claude = self.write_claude(bin_dir=self.tmp)
        self.target.parent.mkdir()
        previous = f"bins: {{claude: {claude}}}\n"
        self.target.write_text(previous, encoding="utf-8")
        self.run_setup(yes=True, force=True)
        self.assertEqual(self.read_config()["bins"], {"claude": str(claude)})
        self.assert_roles_work([("claude", CLAUDE_MODEL, "high")] * 3)
        self.assertEqual((self.tmp / "claude.calls").read_text(encoding="utf-8"), "auth status\n")
        self.assertEqual(self.backup.read_text(encoding="utf-8"), previous)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_selected_bins_take_precedence_over_path_and_include_holdout(self):
        self.write_claude()
        wrapper = self.write_cli("claude-wrapper", "printf '%s\\n' '{\"loggedIn\":false}'\nexit 1", bin_dir=self.tmp)
        agy = self.write_cli("agy", "printf 'argon\\tArgon\\n'", bin_dir=self.tmp)
        kimi = self.write_cli("kimi", bin_dir=self.tmp)
        self.target.parent.mkdir()
        self.target.write_text(yaml.safe_dump({"bins": {"claude": str(wrapper), "agy": str(agy), "kimi": str(kimi)}}),
                               encoding="utf-8")
        output, _ = self.run_setup([
            "1", "", "", "", "", "", "", "", "",  # Hakem, editör, revizör
            "e", "2", "1", "", "",               # Son sınav hakemi ve yazma onayı
        ], preset="dengeli", force=True)
        self.assertIn("Claude Code | giriş yapılmamış", output)
        self.assertEqual(self.read_config()["bins"], {"claude": str(wrapper), "agy": str(agy)})
        self.assert_roles_work([("claude", CLAUDE_MODEL, "high")] * 3 + [("agy", "argon", "high")])
        self.assertFalse((self.bin_dir / "claude.calls").exists())
        self.assertEqual((self.tmp / "claude-wrapper.calls").read_text(encoding="utf-8"), "auth status\n")
        self.assertEqual((self.tmp / "agy.calls").read_text(encoding="utf-8"), "models\n")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_stale_bin_not_on_path_does_not_block_other_installed_clis(self):
        self.write_claude()
        self.write_cli("codex", '[ "$*" = "login status" ] || exit 9\nexit 0')
        self.target.parent.mkdir()
        stale_agy = self.write_cli("agy", bin_dir=self.tmp)
        stale_agy.unlink()
        self.target.write_text(f"bins: {{agy: {stale_agy}}}\n", encoding="utf-8")
        output, _ = self.run_setup(["", "", "", "", "", "", "", "", "", "", "", "", ""],
                                   preset="dengeli", force=True)
        self.assertNotIn("Antigravity", output)
        self.assertNotIn("bins", self.read_config())
        claude = ("claude", CLAUDE_MODEL, "high")
        self.assert_roles_work([claude, ("codex", CODEX_MODEL, "high"), claude, claude])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_corrupt_existing_yaml_with_force_returns_2_without_overwriting(self):
        self.write_claude()
        self.target.parent.mkdir()
        for content in (b"reviewers: [\n", b"- sadece-liste\n"):
            with self.subTest(content=content):
                self.target.write_bytes(content)
                output, _ = self.run_setup(yes=True, force=True, code=2)
                self.assertIn("Yapılandırma okunamadı", output)
                self.assertEqual(self.target.read_bytes(), content)
                self.assertFalse(self.backup.exists())

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_null_works_dir_and_non_list_patterns_fall_back_safely(self):
        self.write_claude()
        self.target.parent.mkdir()
        cases = ((None, {}), ("", {"enabled": False}), (" \t", {}), (42, {"extra": "koru"}), ([], {}))
        for works_dir, guard in cases:
            with self.subTest(works_dir=works_dir, guard=guard):
                previous = {"works_dir": works_dir, "data_guard": {**guard, "patterns": None}}
                self.target.write_text(yaml.safe_dump(previous), encoding="utf-8")
                output, _ = self.run_setup(yes=True, force=True)
                cfg = self.read_config()
                self.assertEqual(cfg["works_dir"], config.DEFAULT_WORKS_DIR)
                if guard:
                    self.assertEqual(cfg["data_guard"], guard)
                else:
                    self.assertNotIn("data_guard", cfg)
                self.assertIn("data_guard.patterns liste değil, aktarılmadı.", output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_parent_directory_creation_failure_is_reported(self):
        self.write_claude()
        self.target.parent.write_text("engel", encoding="utf-8")
        for force in (False, True):
            with self.subTest(force=force):
                output, _ = self.run_setup(yes=True, force=force, code=2)
                self.assertIn(f"Klasör oluşturulamadı: {self.target.parent}", output)
                self.assertEqual(self.target.parent.read_text(encoding="utf-8"), "engel")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_non_tty_requires_yes_and_default_target_is_used(self):
        self.write_claude()
        output = self.run_cli("setup", code=2)
        self.assertIn("theaipanel setup --yes", output)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.bin_dir / "claude.calls").exists())

        self.run_cli("setup", "--yes", "--preset", "ekonomik")
        self.assert_roles_work([("claude", CLAUDE_MODEL, "medium")] * 3)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_cancelling_confirmation_keeps_existing_config(self):
        self.write_claude()
        self.target.parent.mkdir()
        previous = "works_dir: ~/eski\n"
        self.target.write_text(previous, encoding="utf-8")
        output, _ = self.run_setup(["", "", "", "", "", "", "", "", "", "", "h"],
                                   preset="dengeli", force=True)
        self.assertIn("Kurulum iptal edildi", output)
        self.assertEqual(self.target.read_text(encoding="utf-8"), previous)
        self.assertFalse(self.backup.exists())

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_eof_and_keyboard_interrupt_abort_cleanly(self):
        self.write_claude()
        for exc in (EOFError, KeyboardInterrupt):
            with self.subTest(exc=exc.__name__):
                out = mock.Mock()
                self.assertEqual(setup.run_setup(self.target, ask=mock.Mock(side_effect=exc), out=out, is_tty=True), 2)
                out.assert_any_call("Kurulum iptal edildi.")
                self.assertFalse(self.target.exists())

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_confirm_reasks_on_invalid_input(self):
        self.write_claude()
        output, _ = self.run_setup([
            "", "", "", "", "", "", "", "", "", "",  # Ön ayar ve roller
            "belki", "h",                              # Son sınav hakemi
            "yanlis", "evet",                          # Yazma onayı
        ])
        self.assertEqual(output.count("Evet için e, hayır için h girin."), 2)
        self.assertTrue(self.target.exists())

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_config_created_during_questions_is_not_overwritten(self):
        self.write_claude()
        previous = "works_dir: ~/baska-kurulum\n"

        def ask(prompt):
            if prompt.startswith("Yazılsın mı?"):
                self.target.parent.mkdir()
                self.target.write_text(previous, encoding="utf-8")
            return ""

        self.assertEqual(setup.run_setup(self.target, ask=ask, out=mock.Mock(), is_tty=True), 2)
        self.assertEqual(self.target.read_text(encoding="utf-8"), previous)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
