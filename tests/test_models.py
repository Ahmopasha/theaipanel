"""Model ve efor ayarları: argv, kurallar, kayıt (ağ ve kota kullanmaz)."""
import json
import pathlib
import shutil
import tempfile
import unittest

from tests import TEST_CONFIG
from theaipanel import uygulama
from theaipanel.adapters import FakeAdapter, make_adapter
from theaipanel.adapters.agy import model_effort, print_timeout
from theaipanel.config import load_config
from theaipanel.preflight import targets, watch_agy_models

AGY_LIST = ("gemini-3.8-flash-high\tGemini 3.8 Flash (High)\n"
            "gemini-3.1-pro-high\tGemini 3.1 Pro (High)\n")


class TestModelArgs(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-models-"))
        self.cfg = load_config(TEST_CONFIG)
        self.cfg["isolation_root"] = str(self.tmp / "calls")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def argv(self, entry, files=("taslak.md",)):
        a = make_adapter(entry, self.cfg)
        call = self.tmp / "call"
        call.mkdir(exist_ok=True)
        for f in files:
            (call / f).write_text("x", encoding="utf-8")
        return a, a.build("istem", 1200, call, self.tmp, "t").argv

    def test_config_loads_for_all_roles(self):
        for name, entry in targets(self.cfg):
            with self.subTest(role=name):
                make_adapter(entry, self.cfg)

    def test_codex_sol_max(self):
        entry = next(r for r in self.cfg["reviewers"] if r["id"] == "openai")
        a, argv = self.argv(entry)
        self.assertEqual(argv[argv.index("-m") + 1], "gpt-6.2-sol")
        self.assertIn('model_reasoning_effort="max"', argv)
        self.assertEqual(a.effort, "max")
        # Hakemde araç özellikleri kapalı (2026-11-27: 0.170'te varsayılan açık gelen tarayıcı/otomasyon dahil).
        disabled = {argv[i + 1] for i, x in enumerate(argv) if x == "--disable"}
        for feature in ("shell_tool", "unified_exec", "browser_use", "browser_use_external",
                        "browser_use_full_cdp_access", "in_app_browser", "in_app_local_automation", "code_mode_host"):
            self.assertIn(feature, disabled)

    def test_codex_ultra_forbidden(self):
        entry = dict(next(r for r in self.cfg["reviewers"] if r["id"] == "openai"), reasoning_effort="ultra")
        with self.assertRaisesRegex(ValueError, "ultra"):
            make_adapter(entry, self.cfg)

    def test_codex_effort_from_stderr(self):
        entry = next(r for r in self.cfg["reviewers"] if r["id"] == "openai")
        a = make_adapter(entry, self.cfg)
        _, model, _, _ = a.parse("", "model: gpt-6.1-sol\nreasoning effort: max\n", 0, self.tmp, "t")
        self.assertEqual((model, a.effort), ("gpt-6.1-sol", "max"))

    def test_claude_model_and_effort_all_roles(self):
        # 2026-10-14: editör ve revizör high (max'ta editör 128k çıktı sınırını aştı); hakem xhigh (2026-11-19).
        efforts = {"reviewer": "xhigh", "editor": "high", "reviser": "high"}
        for role in ("reviewer", "editor", "reviser"):
            entry = (next(r for r in self.cfg["reviewers"] if r["id"] == "claude") if role == "reviewer"
                     else self.cfg[role])
            with self.subTest(role=role):
                a, argv = self.argv(entry)
                self.assertIn("--safe-mode", argv)
                self.assertEqual(argv[argv.index("--model") + 1], "claude-opus-5-5")
                self.assertEqual(argv[argv.index("--effort") + 1], efforts[role])
                self.assertEqual(a.effort, efforts[role])
        _, argv = self.argv(self.cfg["reviser"])
        self.assertLess(argv.index("--effort"), argv.index("--allowedTools"), "--allowedTools en sonda kalmali")

    def test_claude_model_ignores_cli_side_call(self):
        # modelUsage'da önce CLI'ın yan çağrısı (Haiku) geliyor; kayda config'teki model girmeli.
        a = make_adapter(self.cfg["editor"], self.cfg)
        out = json.dumps({"result": "TAMAM", "subtype": "success", "modelUsage": {
            "claude-haiku-4-5-20251001": {"outputTokens": 21},
            "claude-opus-5-5": {"outputTokens": 102041}}})
        _, model, _, error = a.parse(out, "", 0, self.tmp, "t")
        self.assertEqual((model, error), ("claude-opus-5-5", None))
        a.model = "listede-olmayan-model"
        _, model, _, _ = a.parse(out, "", 0, self.tmp, "t")
        self.assertEqual(model, "claude-opus-5-5")      # en çok çıktı üreten
        hata = json.dumps({"result": "model yok", "subtype": "success", "is_error": True,
                           "modelUsage": {"claude-haiku-4-5-20251001": {"outputTokens": 10}}})
        _, model, _, error = a.parse(hata, "", 0, self.tmp, "t")
        self.assertEqual(model, "listede-olmayan-model")  # başarısız çağrıda config'teki model
        self.assertTrue(error)

    def test_agy_suffix_effort_not_duplicated(self):
        entry = next(r for r in self.cfg["reviewers"] if r["id"] == "gemini")
        a, argv = self.argv(entry)
        self.assertEqual(argv[argv.index("--model") + 1], "gemini-4-neon-high")
        self.assertNotIn("--effort", argv, "model adinda efor eki varken --effort verilmez")
        self.assertEqual(a.effort, "high")
        self.assertEqual(argv[argv.index("--print-timeout") + 1], "1170s")
        # 2026-11-19 (agy 1.5.12): --mode plan olmadan headless çağrı çalışma klasörüne yazıyor.
        self.assertEqual(argv[argv.index("--mode") + 1], "plan")
        self.assertIn("--sandbox", argv)

    def test_agy_conflicting_effort_rejected(self):
        entry = dict(next(r for r in self.cfg["reviewers"] if r["id"] == "gemini"), effort="max")
        with self.assertRaisesRegex(ValueError, "celiskili"):
            make_adapter(entry, self.cfg)

    def test_agy_model_without_suffix_gets_effort_flag(self):
        entry = {"id": "gemini", "adapter": "agy", "model": "gemini-4-argon", "effort": "high"}
        a, argv = self.argv(entry)
        self.assertEqual(argv[argv.index("--effort") + 1], "high")
        self.assertIsNone(model_effort("gemini-4-argon"))

    def test_print_timeout_below_outer(self):
        self.assertEqual(print_timeout(1200), 1170)
        self.assertEqual(print_timeout(180), 170)
        self.assertLess(print_timeout(1800), 1800)

    def test_effort_recorded_in_call_result(self):
        r = FakeAdapter(isolation_root=str(self.tmp / "calls"), effort="max").run("x", 10, raw_dir=self.tmp / "raw")
        self.assertEqual(r.effort, "max")

    def test_watch_agy_models(self):
        cfg = dict(self.cfg, preflight={"watch_agy_models": ["argon"]})      # config'te izleme kapalı olabilir
        self.assertEqual(watch_agy_models(cfg, AGY_LIST), ["argon: listede yok"])
        self.assertEqual(watch_agy_models(dict(self.cfg, preflight={}), AGY_LIST), [])
        found = watch_agy_models(cfg, AGY_LIST + "gemini-4-argon\tGemini 4 Argon\n")
        self.assertEqual(found, ["argon: LISTEDE → gemini-4-argon"])


class TestEffortInRunFiles(unittest.TestCase):
    def test_mapping_editor_and_summary_record_effort(self):
        from unittest import mock
        from theaipanel import round as rnd
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-effort-"))
        try:
            cfg = load_config(TEST_CONFIG)
            cfg["isolation_root"] = str(tmp / "calls")
            (tmp / "t.md").write_text("# Not\n\nHat 3000 metre.\n", encoding="utf-8")
            (tmp / "b.md").write_text("# Brief\n", encoding="utf-8")
            review = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
            ed = json.dumps({"round_verdict": "kabul", "items": [], "resolved": [], "notes_for_user": "."})

            def make(entry, cfg):
                resp = ed if entry["adapter"] == "claude" and "id" not in entry else review
                return FakeAdapter(responses=[resp], isolation_root=cfg["isolation_root"],
                                   model=entry.get("model"), effort=entry.get("effort") or entry.get("reasoning_effort"))
            with mock.patch.object(uygulama, "_aktif", uygulama.AppContext(tmp / "runs")), \
                    mock.patch.object(rnd, "commit_path", lambda *a, **k: None), \
                    mock.patch.object(rnd, "make_adapter", make):
                run_dir = rnd.create_run(tmp / "t.md", tmp / "b.md", "genel", cfg, 5, "manual")
                rnd.run_reviews(run_dir, 1, cfg, out=lambda *_: None)
                rnd.run_editor(run_dir, 1, cfg, out=lambda *_: None)
            rd = run_dir / "tur-01"
            mapping = json.loads((rd / "mapping.json").read_text(encoding="utf-8"))
            efforts = {m["reviewer"]: (m["model"], m["effort"]) for m in mapping.values()}
            self.assertEqual(efforts["openai"], ("gpt-6.2-sol", "max"))
            self.assertEqual(efforts["claude"], ("claude-opus-5-5", "xhigh"))
            self.assertEqual(efforts["gemini"], ("gemini-4-neon-high", "high"))
            self.assertEqual(json.loads((rd / "editor_call.json").read_text(encoding="utf-8"))["effort"], "high")
            summary = (run_dir / "summary.md").read_text(encoding="utf-8")
            self.assertIn("## Modeller ve çaba düzeyleri", summary)
            self.assertIn("openai: gpt-6.2-sol / max", summary)
            self.assertIn("| claude-opus-5-5 / high |", summary)
            self.assertIn("| Çaba düzeyi |", (rd / "editor.md").read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
