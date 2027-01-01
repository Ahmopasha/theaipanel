"""Doctor komutunun çevrimdışı CLI ve gizlilik denetimleri."""
import contextlib
import dataclasses
import io
import json
import os
import pathlib
import shlex
import tempfile
import unittest
from unittest import mock

from theaipanel import cli, conditions, config, doctor
from theaipanel.adapters import ADAPTERS


class TestDoctor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-doctor-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.config_path = self.tmp / "config.yaml"
        self.verified_path = self.tmp / "dogrulanmis-surumler.json"
        patches = [
            mock.patch.dict("os.environ", {"PATH": str(self.tmp)}),
            mock.patch.dict(conditions._cache, clear=True),
            mock.patch.object(config, "DEFAULT_CONFIG", self.config_path),
            mock.patch.object(conditions, "VERIFIED_FILE", self.verified_path),
            mock.patch.object(conditions, "SHIPPED_VERIFIED_FILE", self.tmp / "paket-matrisi.json"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def write_config(self, **cfg):
        self.config_path.write_text(json.dumps(cfg), encoding="utf-8")

    def write_cli(self, name, *, version="echo 1.2.3", status=None):
        path = self.tmp / name
        status_case = f"  '{status[0]}') {status[1]} ;;\n" if status else ""
        path.write_text("#!/bin/sh\n"
                        "printf '%s\\n' \"$*\" >> \"$0.calls\"\n"
                        "case \"$*\" in\n"
                        f"  --version) {version} ;;\n"
                        f"{status_case}"
                        "  *) exit 99 ;;\n"
                        "esac\n", encoding="utf-8")
        path.chmod(0o755)
        return path

    def run_command(self, *args, config_path=None):
        argv = ["doctor", *args]
        if config_path is not None:
            argv = ["--config", str(config_path), *argv]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        self.assertEqual(err.getvalue(), "")
        return code, out.getvalue()

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_json_report_paths_versions_and_config(self):
        self.write_cli("claude", version="echo 9.9.9")
        claude = self.write_cli("claude-config", status=("auth status", """echo '{"loggedIn":true}'"""))
        codex = self.write_cli("codex", status=("login status", "echo 'Logged in using ChatGPT' >&2"))
        self.write_cli("agy")
        self.write_cli("kimi")
        works_dir = self.tmp / "calismalar"
        self.write_config(
            bins={"claude": str(claude)}, works_dir=str(works_dir), min_reviewers=2,
            reviewers=[{"id": "hakem-codex", "adapter": "codex", "enabled": True},
                       {"id": "kapali", "adapter": "kimi", "enabled": False}],
            editor={"adapter": "claude"}, reviser={"adapter": "agy"},
        )
        self.verified_path.write_text(json.dumps({"claude": {"version": "1.2.3"}, "codex": {"version": "1.2.2"}}),
                                      encoding="utf-8")

        code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        report = json.loads(output)
        rows = report["clis"]
        self.assertEqual(set(rows), {"claude", "codex", "agy", "kimi", "ollama"})
        self.assertTrue(all(row["installed"] for ad, row in rows.items() if ad != "ollama"))
        self.assertEqual(rows["ollama"]["installed"], ADAPTERS["ollama"].kurulu_mu(),
                         "Ollama yalnızca bu bilgisayarda kuruluysa kurulu sayılır")
        self.assertEqual(rows["claude"]["path"], str(claude))
        self.assertEqual(rows["claude"]["version"], "1.2.3")
        self.assertEqual(rows["claude"]["version_status"], "aynı")
        self.assertEqual(rows["claude"]["roles"], ["editor"])
        self.assertIs(rows["claude"]["logged_in"], True)
        self.assertEqual(rows["codex"]["path"], str(codex))
        self.assertEqual(rows["codex"]["verified_version"], "1.2.2")
        self.assertEqual(rows["codex"]["version_status"], "farklı")
        self.assertEqual(rows["codex"]["roles"], ["hakem-codex"])
        self.assertIs(rows["codex"]["logged_in"], True)
        self.assertEqual(rows["agy"]["version_status"], "hiç doğrulanmadı")
        self.assertEqual(rows["agy"]["roles"], ["reviser"])
        self.assertEqual(rows["kimi"]["roles"], [])
        for name in ("agy", "kimi"):
            self.assertIsNone(rows[name]["logged_in"])
            self.assertIn("theaipanel preflight ile denetleyin", rows[name]["login_status"])
            self.assertEqual((self.tmp / f"{name}.calls").read_text(encoding="utf-8"), "--version\n")
        self.assertFalse((self.tmp / "claude.calls").exists())
        self.assertEqual(report["config"], {
            "path": str(self.config_path), "init_hint": None, "enabled_reviewers": 1, "editor_defined": True,
            "reviser_defined": True, "min_reviewers": 2, "works_dir": str(works_dir),
        })
        self.assertIn("min_reviewers (2) etkin hakem sayısından (1) büyük.", report["warnings"])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_missing_used_cli_shows_install_link(self):
        self.write_cli("kimi")
        configured = self.tmp / "calistirilamayan-kimi"
        configured.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        configured.chmod(0o644)
        self.write_config(bins={"kimi": str(configured)}, holdout={"adapter": "kimi", "enabled": False})

        code, output = self.run_command("--json")
        self.assertEqual(code, 1)
        rows = json.loads(output)["clis"]
        self.assertFalse(rows["kimi"]["installed"])
        self.assertEqual(rows["kimi"]["path"], str(configured))
        self.assertEqual(rows["kimi"]["roles"], ["holdout"])
        self.assertEqual(rows["kimi"]["install_url"], "https://moonshotai.github.io/kimi-code/")
        self.assertFalse(rows["claude"]["installed"])
        self.assertIsNone(rows["claude"]["install_url"])
        self.assertFalse((self.tmp / "kimi.calls").exists())
        code, output = self.run_command()
        self.assertEqual(code, 1)
        self.assertIn("kimi | kurulu değil", output)
        self.assertIn("https://moonshotai.github.io/kimi-code/", output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_doctor_uses_current_catalog_metadata(self):
        class DenemeAdapter(ADAPTERS["claude"]):
            info = dataclasses.replace(ADAPTERS["claude"].info, name="deneme", bin_name="deneme-cli",
                                       install_url="https://example.invalid", auth_args=("giris", "durumu"))

        self.write_config(editor={"adapter": "deneme"})
        with mock.patch.dict(ADAPTERS, {"deneme": DenemeAdapter}):
            code, output = self.run_command("--json")
            self.assertEqual(code, 1)
            missing = json.loads(output)["clis"]["deneme"]
            self.assertEqual(missing["install_url"], "https://example.invalid")
            self.assertEqual(missing["login_status"], "bilinmiyor")

            path = self.write_cli("deneme-cli", status=("giris durumu", """echo '{"loggedIn":true}'"""))
            code, output = self.run_command("--json")
            self.assertEqual(code, 0)
            installed = json.loads(output)["clis"]["deneme"]
            self.assertEqual(installed["path"], str(path))
            self.assertIs(installed["logged_in"], True)

    def test_missing_used_cli_does_not_show_default_command_as_path(self):
        for overrides in ({}, {"bins": {"claude": "claude"}}):
            with self.subTest(overrides=overrides):
                self.write_config(editor={"adapter": "claude"}, **overrides)

                code, output = self.run_command("--json")
                self.assertEqual(code, 1)
                row = json.loads(output)["clis"]["claude"]
                self.assertFalse(row["installed"])
                self.assertIsNone(row["path"])
                self.assertEqual(row["roles"], ["editor"])
                self.assertEqual(row["install_url"], "https://docs.anthropic.com/en/docs/claude-code")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_warns_when_codex_global_agents_md_exists(self):
        from unittest import mock
        self.write_cli("codex")
        self.write_config(reviewers=[{"id": "hakem-codex", "adapter": "codex", "enabled": True}])
        ev = self.tmp / "codex-ev"
        ev.mkdir()
        with mock.patch.dict(os.environ, {"CODEX_HOME": str(ev)}):
            _, cikti = self.run_command("--json")
            self.assertFalse(any("AGENTS.md" in u for u in json.loads(cikti)["warnings"]))
            (ev / "AGENTS.md").write_text("kisisel talimat\n", encoding="utf-8")
            _, cikti = self.run_command("--json")
            self.assertTrue(any("AGENTS.md" in u and "her hakem" in u for u in json.loads(cikti)["warnings"]))
            # Giriş bir dosyadaysa çağrılar boş bir Codex klasörüyle yapılır: dosya gitmez, uyarı da yoktur.
            (ev / "auth.json").write_text("{}", encoding="utf-8")
            _, cikti = self.run_command("--json")
            self.assertFalse(any("AGENTS.md" in u for u in json.loads(cikti)["warnings"]))
        with mock.patch.dict(os.environ, {"OPENAI_BASE_URL": "https://gecit.example/v1"}):
            _, cikti = self.run_command("--json")
        self.assertTrue(any("OPENAI_BASE_URL" in u and "OpenAI'a gider" in u for u in json.loads(cikti)["warnings"]))

    def test_unknown_adapter_warns_and_returns_one(self):
        self.write_cli("claude", status=("auth status", """echo '{"loggedIn":true}'"""))
        self.write_config(
            editor={"adapter": "claude"},
            reviewers=[{"id": "hakem-ozel", "adapter": "bilinmeyen-cli", "enabled": True}],
        )
        warning = "bilinmeyen araç bilinmeyen-cli | roller hakem-ozel"

        code, output = self.run_command("--json")
        self.assertEqual(code, 1)
        self.assertIn(warning, json.loads(output)["warnings"])

        code, output = self.run_command()
        self.assertEqual(code, 1)
        self.assertIn(f"  - {warning}", output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_reviewer_without_id_uses_adapter_name(self):
        self.write_cli("agy")
        self.write_config(min_reviewers=1, reviewers=[{"adapter": "agy", "enabled": True}])

        code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["clis"]["agy"]["roles"], ["hakem-agy"])

    def test_holdout_without_adapter_is_not_a_role(self):
        self.write_config(min_reviewers=0, holdout={"enabled": False})

        code, output = self.run_command("--json")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output)["warnings"], [])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_claude_status_does_not_leak_identity(self):
        identity = {"email": "ornek@example.invalid", "orgName": "Ornek Organizasyon",
                    "orgId": "ornek-organizasyon-kimligi"}
        status = shlex.quote(json.dumps({"loggedIn": True, **identity}))
        self.write_cli("claude", status=("auth status", f"echo {status}; echo 'gizli-stderr' >&2"))
        self.write_config(editor={"adapter": "claude"}, isolation_root=str(self.tmp / "calls"))

        for args in ((), ("--json",)):
            with self.subTest(args=args):
                code, output = self.run_command(*args)
                self.assertEqual(code, 0)
                self.assertIn("giriş yapılmış", output)
                for secret in (*identity.values(), "gizli-stderr"):
                    self.assertNotIn(secret, output)
        self.assertFalse((self.tmp / "calls").exists())
        self.assertEqual((self.tmp / "claude.calls").read_text(encoding="utf-8"), "--version\nauth status\nauth status\n")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_claude_error_or_invalid_json_never_leaks_identity(self):
        identity = {"email": "gizli@example.invalid", "orgName": "GizliKurum", "orgId": "org-999-gizli"}
        logged_out = json.dumps({"loggedIn": False, **identity})
        logged_in = json.dumps({"loggedIn": True, **identity})
        cases = [
            ("logged-out", f"echo {shlex.quote(logged_out)}; exit 1", False),
            ("error-logged-out", f"echo {shlex.quote(logged_out)}; exit 2", None),
            ("error-logged-in", f"echo {shlex.quote(logged_in)}; exit 2", None),
            ("invalid-json", "echo 'bozuk-json gizli@example.invalid'; exit 1", None),
            ("array", f"echo {shlex.quote(f'[{logged_in}]')}", None),
            ("number", "echo 987654321", None),
            ("invalid-utf8", f"printf '%s\\377\\n' {shlex.quote(logged_in)}", None),
        ]
        self.write_config(editor={"adapter": "claude"})

        for case, command, expected in cases:
            with self.subTest(case=case):
                self.write_cli("claude", status=("auth status", f"echo 'stderr-sirri' >&2; {command}"))
                expected_status = "giriş yapılmamış" if expected is False else "bilinmiyor"
                for args in ((), ("--json",)):
                    with self.subTest(args=args):
                        code, output = self.run_command(*args)
                        self.assertEqual(code, 1 if expected is False else 0)
                        if args:
                            row = json.loads(output)["clis"]["claude"]
                            self.assertIs(row["logged_in"], expected)
                            self.assertEqual(row["login_status"], expected_status)
                        else:
                            self.assertIn(f"| {expected_status} | roller editor", output)
                        for secret in (*identity.values(), "987654321", "stderr-sirri"):
                            self.assertNotIn(secret, output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_logged_out_clis_fail_for_configured_roles(self):
        self.write_cli("claude", status=("auth status", """echo '{"loggedIn":false}'; exit 1"""))
        self.write_cli("codex", status=("login status", "echo 'Not logged in' >&2; exit 1"))
        for name in ("claude", "codex"):
            with self.subTest(cli=name):
                self.write_config(editor={"adapter": name})
                code, output = self.run_command("--json")
                self.assertEqual(code, 1)
                row = json.loads(output)["clis"][name]
                self.assertIs(row["logged_in"], False)
                self.assertEqual(row["login_status"], "giriş yapılmamış")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_codex_login_status_matches_case_insensitively(self):
        cases = [
            ("echo 'Not logged in'", False, "giriş yapılmamış", 1),
            ("echo 'LOGGED OUT' >&2; exit 1", False, "giriş yapılmamış", 1),
            ("echo 'Logged out'; echo 'Logged in' >&2", False, "giriş yapılmamış", 1),
            ("echo 'LOGGED IN'", True, "giriş yapılmış", 0),
            ("echo 'Unexpected status'", None, "bilinmiyor", 0),
            ("echo 'Logged in'; exit 1", None, "bilinmiyor", 0),
            ("echo 'Not logged in'; exit 2", None, "bilinmiyor", 0),
        ]
        self.write_config(editor={"adapter": "codex"})

        for cmd, logged_in, status, exit_code in cases:
            with self.subTest(cmd=cmd):
                self.write_cli("codex", status=("login status", cmd))
                code, output = self.run_command("--json")
                self.assertEqual(code, exit_code)
                row = json.loads(output)["clis"]["codex"]
                self.assertIs(row["logged_in"], logged_in)
                self.assertEqual(row["login_status"], status)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_auth_timeout_is_unknown(self):
        self.write_cli("claude", status=("auth status", "echo 'gizli-zaman-asimi'; exec /bin/sleep 5"))
        self.write_config(editor={"adapter": "claude"})
        with mock.patch.object(doctor, "AUTH_TIMEOUT", 0.2):
            code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        self.assertNotIn("gizli-zaman-asimi", output)
        row = json.loads(output)["clis"]["claude"]
        self.assertIsNone(row["logged_in"])
        self.assertEqual(row["login_status"], "bilinmiyor")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_cli_errors_are_unknown(self):
        self.write_cli("claude", version="echo 1.2.3; exit 3",
                       status=("auth status", """echo '{"loggedIn":"true"}'"""))
        self.write_cli("codex", status=("login status", "echo 'Logged in' >&2; exit 3"))
        self.write_config(editor={"adapter": "claude"}, reviser={"adapter": "codex"})
        self.verified_path.write_text('{"claude": {"version": "1.2.3"}}', encoding="utf-8")

        code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        rows = json.loads(output)["clis"]
        self.assertIsNone(rows["claude"]["version"])
        self.assertEqual(rows["claude"]["version_status"], "bilinmiyor")
        self.assertIsNone(rows["claude"]["logged_in"])
        self.assertIsNone(rows["codex"]["logged_in"])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_version_timeout_is_reported_as_unknown(self):
        self.write_cli("agy")
        self.verified_path.write_text('{"agy": {"version": "1.2.3"}}', encoding="utf-8")
        self.write_config(editor={"adapter": "agy"})

        with mock.patch.object(conditions.subprocess, "run",
                               side_effect=conditions.subprocess.TimeoutExpired(cmd="agy", timeout=30)):
            code, output = self.run_command("--json")

        self.assertEqual(code, 0)
        row = json.loads(output)["clis"]["agy"]
        self.assertIsNone(row["version"])
        self.assertEqual(row["version_status"], "bilinmiyor")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_text_output_formats_multiple_roles_version_diff_and_warnings(self):
        self.write_cli("codex", version="echo 2.0.0", status=("login status", "echo 'Logged in'"))
        self.verified_path.write_text('{"codex": {"version": "1.0.0"}}', encoding="utf-8")
        self.write_config(
            min_reviewers=3,
            reviewers=[{"id": "hakem-codex", "adapter": "codex", "enabled": True}],
            editor={"adapter": "codex"},
        )

        code, output = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn(
            "sürüm 2.0.0 (farklı, doğrulanmış 1.0.0) | giriş yapılmış | roller hakem-codex, editor",
            output,
        )
        self.assertIn("Etkin hakem 1 | editör tanımlı | düzeltici tanımlı değil | min_reviewers 3", output)
        self.assertIn("  - min_reviewers (3) etkin hakem sayısından (1) büyük.", output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_zero_min_reviewers_does_not_trigger_warning(self):
        self.write_cli("claude", status=("auth status", """echo '{"loggedIn":true}'"""))
        self.write_config(min_reviewers=0, editor={"adapter": "claude"})

        code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        report = json.loads(output)
        self.assertEqual(report["config"]["min_reviewers"], 0)
        self.assertEqual(report["warnings"], [])

    def test_null_min_reviewers_defaults_to_one(self):
        self.write_config(min_reviewers=None, editor={"adapter": "sahte"})

        code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["config"]["min_reviewers"], 1)

    def test_invalid_min_reviewers_warns_and_keeps_json_parseable(self):
        self.write_config(min_reviewers="abc", editor={"adapter": "sahte"})

        code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        report = json.loads(output)
        self.assertEqual(report["config"]["min_reviewers"], 1)
        self.assertIn("min_reviewers sayi değil: abc", report["warnings"])

        code, output = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn("  - min_reviewers sayi değil: abc", output)
        self.assertNotIn("Traceback", output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_missing_config_still_checks_clis_and_returns_two(self):
        self.write_cli("agy")
        code, output = self.run_command("--json")
        self.assertEqual(code, 2)
        report = json.loads(output)
        self.assertTrue(report["clis"]["agy"]["installed"])
        self.assertIsNone(report["config"]["path"])
        self.assertEqual(report["config"]["init_hint"], "theaipanel init")
        self.assertFalse(report["config"]["editor_defined"])
        self.assertFalse(report["config"]["reviser_defined"])

        code, output = self.run_command(config_path=self.tmp / "yok.yaml")
        self.assertEqual(code, 2)
        self.assertIn("Yapılandırma yok, theaipanel init", output)

    def test_invalid_yaml_reports_only_one_safe_error_line(self):
        self.config_path.write_text("editor: [gizli-yaml-degeri\n", encoding="utf-8")
        code, output = self.run_command()
        self.assertEqual(code, 2)
        self.assertEqual(output, f"Yapılandırma okunamadı: {self.config_path}: while parsing a flow sequence\n")

        explicit_path = self.tmp / "bozuk.yaml"
        explicit_path.write_text("editor: *gizli-yaml-degeri\n", encoding="utf-8")
        code, output = self.run_command("--json", config_path=explicit_path)
        self.assertEqual(code, 2)
        self.assertEqual(output, f"Yapılandırma okunamadı: {explicit_path}: found undefined alias\n")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_demo_roles_require_no_installation(self):
        demo = self.write_cli("sahte")
        self.write_config(bins={"sahte": str(demo)}, editor={"adapter": "sahte"},
                          reviewers=[{"id": "hakem-demo", "adapter": "sahte", "enabled": True}])
        code, output = self.run_command("--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["sahte"], {
            "roles": ["hakem-demo", "editor"], "status": "sahte (demo), kurulum gerekmez",
        })
        code, output = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn("sahte (demo), kurulum gerekmez", output)
        self.assertFalse((self.tmp / "sahte.calls").exists())
