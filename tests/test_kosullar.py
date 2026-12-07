"""Çalışma koşulu kaydı ve CLI sürüm bekçisi — çevrimdışı (2026-11-27)."""
import json
import os
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from tests import TEST_CONFIG
from theaipanel import conditions as cond
from theaipanel.config import load_config

from tests.test_loop import LoopBase

CLEAN = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})


class TestVersionGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-kosul-"))
        self.cfg = load_config(TEST_CONFIG)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_drift_lines(self):
        verified = {"codex": {"version": "0.170.0"}, "agy": {"version": "1.5.12"}}
        lines = cond.drift(self.cfg, {"codex": "0.170.0", "agy": "1.5.18", "kimi": "2.7.2", "claude": None},
                           verified)
        self.assertEqual(lines, ["agy: 1.5.12 → 1.5.18 (doğrulanmış sürümden farklı)",
                                 "kimi 2.7.2: gerçek testlerle hiç doğrulanmadı",
                                 "claude: sürüm okunamadı"])
        self.assertEqual(cond.drift(self.cfg, {"codex": "0.170.0"}, verified), [])
        self.assertIn("theaipanel verify", "\n".join(cond.drift_warning(lines)))
        self.assertEqual(cond.drift_warning([]), [])

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_version_parsing_and_record(self):
        script = self.tmp / "fakecli"
        script.write_text("#!/bin/sh\necho 'codex-cli 0.171.0-alpha.2'\n", encoding="utf-8")
        script.chmod(0o755)
        cond._cache.pop(str(script), None)
        self.assertEqual(cond.cli_version(str(script)), "0.171.0-alpha.2")
        self.assertIsNone(cond.cli_version(str(self.tmp / "yok")))
        cfg = {"bins": {"codex": str(script)}, "reviewers": [{"id": "openai", "adapter": "codex", "enabled": True}]}
        path = self.tmp / "v.json"
        data = cond.record_verified(cfg, path)
        self.assertEqual(data["codex"]["version"], "0.171.0-alpha.2")
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["codex"]["version"], "0.171.0-alpha.2")

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi ve sembolik bag gerekir")
    def test_version_is_reread_after_cli_update(self):
        """Uzun süre açık kalan arayüz/MCP süreci, Homebrew bağlantıyı yeni sürüme çevirince eski sürümü bildirmez."""
        eski, yeni, bag = self.tmp / "eski", self.tmp / "yeni", self.tmp / "codex"
        for yol, surum in ((eski, "0.170.0"), (yeni, "0.174.0")):
            yol.write_text(f"#!/bin/sh\necho 'codex-cli {surum}'\n", encoding="utf-8")
            yol.chmod(0o755)
        bag.symlink_to(eski)
        cond._cache.pop(str(bag), None)
        self.assertEqual(cond.cli_version(str(bag)), "0.170.0")
        self.assertEqual(cond.cli_version(str(bag)), "0.170.0")
        bag.unlink()
        bag.symlink_to(yeni)
        self.assertEqual(cond.cli_version(str(bag)), "0.174.0")

    def test_roles_include_installed_holdout_even_when_off(self):
        cfg = dict(self.cfg, holdout={"adapter": "kimi", "enabled": False})
        self.assertIn("holdout", cond.roles(cfg))
        cfg["bins"] = dict(cfg["bins"], kimi=None)
        self.assertNotIn("holdout", cond.roles(cfg))


class TestConditionsRecorded(LoopBase):
    def test_round_json_has_conditions_and_drift_warning(self):
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [json.dumps({"round_verdict": "kabul", "items": [], "resolved": [],
                                             "notes_for_user": "."})]
        with mock.patch.object(cond, "installed_versions", lambda cfg: {"agy": "9.9.9", "codex": "0.170.0"}), \
                mock.patch.object(cond, "load_verified", lambda: {"agy": {"version": "1.5.12"},
                                                                  "codex": {"version": "0.170.0"}}):
            run_dir = self.start()
        c = json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))["conditions"]
        for key in ("panel_commit", "config_sha256", "schemas_sha256", "prompts_sha256", "roles", "cli_versions"):
            self.assertIn(key, c)
        self.assertIn("review.json", c["schemas_sha256"])
        self.assertIn("reviewer.md", c["prompts_sha256"])
        self.assertEqual(c["roles"]["openai"]["model"], self.cfg["reviewers"][1]["model"])
        self.assertEqual(c["version_drift"], ["agy: 1.5.12 → 9.9.9 (doğrulanmış sürümden farklı)"])
        self.assertTrue(any("UYARI: CLI sürümü" in line for line in self.out))


if __name__ == "__main__":
    unittest.main()
