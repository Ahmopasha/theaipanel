"""Y1: ortamda sağlayıcı adresi değiştirilmişse (ANTHROPIC_BASE_URL, OPENAI_BASE_URL) metnin gittiği yer görünür."""
import contextlib
import io
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from theaipanel import cli, conditions, config
from theaipanel.adapters import ADAPTERS
from theaipanel.adapters.base import endpoint_host
from theaipanel.ui import ayarlar

GIZLI = "sk-gizli-anahtar-123"


class TestEndpointHost(unittest.TestCase):
    def test_only_host_and_port_are_kept(self):
        self.assertEqual(endpoint_host("https://saglayici.example.org.tr/v1/claude?key=x"), "saglayici.example.org.tr")
        self.assertEqual(endpoint_host("https://kullanici:" + GIZLI + "@ag.example:8443/yol"), "ag.example:8443")
        self.assertEqual(endpoint_host("  HTTP://Ornek.Example  "), "ornek.example")
        self.assertEqual(endpoint_host("ag.example:9000/x"), "ag.example:9000")
        self.assertEqual(endpoint_host("http://[::1]:8080"), "[::1]:8080")

    def test_empty_and_unparseable(self):
        self.assertIsNone(endpoint_host(None))
        self.assertIsNone(endpoint_host("   "))
        self.assertEqual(endpoint_host("http://"), "?")
        self.assertEqual(endpoint_host("http://a b.example"), "?")
        self.assertEqual(endpoint_host("http://ag.example:99999"), "ag.example")

    def test_schemeless_with_double_slash_in_path(self):
        self.assertEqual(endpoint_host("gw.example:8443/v1//chat?key=x"), "gw.example:8443")

    def test_error_text_is_masked(self):
        from theaipanel.adapters.base import maskele
        env = {"ANTHROPIC_BASE_URL": f"https://u:{GIZLI}@gw.example/v1?key={GIZLI}", "ANTHROPIC_AUTH_TOKEN": "tok-" + GIZLI}
        metin = (f"connect failed: https://u:{GIZLI}@gw.example/v1?key={GIZLI} token tok-{GIZLI} "
                 f"https://other.example/x?api_key=abc123456&y=1")
        sonuc = maskele(metin, env)
        self.assertNotIn(GIZLI, sonuc)
        self.assertNotIn("abc123456", sonuc)
        self.assertIn("gw.example", sonuc)

    def test_conditions_ignore_role_without_adapter(self):
        cfg = {"reviewers": [{"id": "a", "adapter": "claude", "enabled": True}, {"id": "b", "enabled": True}],
               "editor": {"adapter": None}, "reviser": {"adapter": "codex"}}
        with mock.patch.dict(os.environ, {"ANTHROPIC_BASE_URL": "https://gw.example/v1"}):
            self.assertEqual(conditions.endpoints(cfg), {"claude": {"env": "ANTHROPIC_BASE_URL", "host": "gw.example"}})

    def test_secret_never_appears_in_note(self):
        info = ADAPTERS["claude"].info
        env = {"ANTHROPIC_BASE_URL": f"https://u:{GIZLI}@saglayici.example/api?token={GIZLI}"}
        self.assertEqual(info.endpoint(env), {"env": "ANTHROPIC_BASE_URL", "host": "saglayici.example"})
        self.assertNotIn(GIZLI, info.note(env))
        self.assertIn("saglayici.example", info.note(env))

    def test_default_note_without_override(self):
        info = ADAPTERS["claude"].info
        self.assertIsNone(info.endpoint({}))
        self.assertIsNone(info.endpoint({"ANTHROPIC_BASE_URL": "https://api.anthropic.com"}))
        self.assertIsNone(ADAPTERS["codex"].info.endpoint({"OPENAI_BASE_URL": "https://api.openai.com/v1"}))
        self.assertEqual(info.note({}), info.data_note)
        self.assertIsNone(ADAPTERS["agy"].info.endpoint({"ANTHROPIC_BASE_URL": "https://x.example"}))
        self.assertEqual(ADAPTERS["codex"].info.endpoint({"OPENAI_BASE_URL": "https://gw.example/v1"}),
                         {"env": "OPENAI_BASE_URL", "host": "gw.example"})


class TestEndpointSurfaces(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-uc-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.config_path = self.tmp / "config.yaml"
        for name in ("claude", "codex", "agy", "kimi"):
            p = self.tmp / name
            p.write_text("#!/bin/sh\ncase \"$*\" in --version) echo 1.0.0 ;; *) exit 99 ;; esac\n", encoding="utf-8")
            p.chmod(0o755)
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL")}
        env.update(PATH=str(self.tmp), ANTHROPIC_BASE_URL=f"https://k:{GIZLI}@saglayici.example/v1")
        for patch in (mock.patch.dict("os.environ", env, clear=True),
                      mock.patch.dict(conditions._cache, clear=True),
                      mock.patch.object(config, "DEFAULT_CONFIG", self.config_path),
                      mock.patch.object(conditions, "VERIFIED_FILE", self.tmp / "v.json"),
                      mock.patch.object(conditions, "SHIPPED_VERIFIED_FILE", self.tmp / "p.json")):
            patch.start()
            self.addCleanup(patch.stop)
        self.config_path.write_text(json.dumps({
            "bins": {"claude": str(self.tmp / "claude")},
            "reviewers": [{"id": "hakem-a", "adapter": "claude", "enabled": True}],
            "editor": {"adapter": "claude"}, "reviser": {"adapter": "agy"}}), encoding="utf-8")

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            cli.main(list(argv))
        return out.getvalue()

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_doctor_json_and_text_show_host_not_secret(self):
        report = json.loads(self.run_cli("doctor", "--json"))
        self.assertEqual(report["clis"]["claude"]["endpoint"], {"env": "ANTHROPIC_BASE_URL", "host": "saglayici.example"})
        self.assertIsNone(report["clis"]["agy"]["endpoint"])
        self.assertTrue(any("saglayici.example" in w and "ANTHROPIC_BASE_URL" in w for w in report["warnings"]))
        text = self.run_cli("doctor")
        self.assertIn("saglayici.example (ANTHROPIC_BASE_URL)", text)
        for output in (json.dumps(report), text):
            self.assertNotIn(GIZLI, output)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_adapters_listing(self):
        rows = {r["name"]: r for r in json.loads(self.run_cli("adaptorler", "--json"))}
        self.assertEqual(rows["claude"]["endpoint"]["host"], "saglayici.example")
        self.assertIn("saglayici.example", self.run_cli("adaptorler"))

    def test_round_conditions_and_notice(self):
        cfg = config.load_config(self.config_path)
        eps = conditions.endpoints(cfg)
        self.assertEqual(eps, {"claude": {"env": "ANTHROPIC_BASE_URL", "host": "saglayici.example"}})
        self.assertEqual(conditions.snapshot(cfg)["endpoints"], eps)
        notice = conditions.endpoint_notice(eps)
        self.assertEqual(len(notice), 1)
        self.assertIn("saglayici.example", notice[0])

    def test_settings_api_marks_endpoint(self):
        cfg = config.load_config(self.config_path)
        rows = {a["ad"]: a for a in ayarlar.ayarlar_bilgisi(cfg)["adaptorler"]}
        self.assertEqual(rows["claude"]["uc_nokta"]["host"], "saglayici.example")
        self.assertIn("saglayici.example", rows["claude"]["veri_notu"])
        self.assertIsNone(rows["kimi"]["uc_nokta"])
        self.assertNotIn(GIZLI, json.dumps(rows))


if __name__ == "__main__":
    unittest.main()
