"""Son sınav (holdout) hakemi ve kimi adaptörü — çevrimdışı (2026-11-23)."""
import json
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from theaipanel import holdout as ho
from theaipanel import loop
from theaipanel.adapters.kimi import KimiAdapter
from theaipanel.config import load_config

from tests.test_loop import LoopBase

CLEAN = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": ["Net."], "findings": []})
HOLDOUT_REVIEW = json.dumps({"verdict": "buyuk_revizyon", "summary": "Bir sorun var.", "strengths": [],
                             "findings": [{"severity": "major", "category": "dogruluk", "location": "Tespit",
                                           "quote": "Hat 3000 metre.", "problem": "Sinir 1200 m.",
                                           "suggestion": "Duzelt.", "confidence": "yuksek"}]})


def editor_empty():
    return json.dumps({"round_verdict": "kabul", "items": [], "resolved": [], "notes_for_user": "Not."})


class TestKimiAdapter(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-kimi-"))
        (self.tmp / "call").mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_disables_tools_and_context(self):
        a = KimiAdapter("panel-test-ikili-yok", model="kimi-code/k3.1-pro", effort="high", isolation_root=str(self.tmp))
        inv = a.build("istem", 60, self.tmp / "call", self.tmp, "H-1")
        argv = inv.argv
        agent = pathlib.Path(argv[argv.index("--agent-file") + 1])
        self.assertEqual(agent.parent, self.tmp, "ajan dosyasi cagri klasorune yazilmamali")
        text = agent.read_text(encoding="utf-8")
        self.assertIn("tools: []", text)
        self.assertIn("subagents: []", text)
        self.assertNotIn("${agents_md}", text, "AGENTS.md isteme girmemeli")
        self.assertNotIn("${base_prompt}", text)
        self.assertEqual(argv[argv.index("-m") + 1], "kimi-code/k3.1-pro")
        self.assertEqual(argv[-2:], ["-p", "istem"])
        self.assertEqual(argv[argv.index("--output-format") + 1], "stream-json")
        self.assertIsNone(inv.stdin_text)
        self.assertEqual(inv.env, {"KIMI_MODEL_THINKING_EFFORT": "high"})
        for bad in ("--yolo", "--auto", "-y"):
            self.assertNotIn(bad, argv)

    def test_effort_and_size_checks(self):
        with self.assertRaises(ValueError):
            KimiAdapter("panel-test-ikili-yok", effort="xhigh", isolation_root=str(self.tmp))
        a = KimiAdapter("panel-test-ikili-yok", isolation_root=str(self.tmp), max_arg_bytes=10)
        with self.assertRaises(ValueError):
            a.build("x" * 11, 60, self.tmp / "call", self.tmp, "H")

    def test_parse_stream_json(self):
        a = KimiAdapter("panel-test-ikili-yok", model="kimi-code/k3.1-pro", isolation_root=str(self.tmp))
        out = "\n".join([
            '{"role":"meta","type":"system.version","version":"2.7.2"}',
            '{"role":"assistant","content":"ara","tool_calls":[{"name":"Read"}]}',
            '{"role":"assistant","content":"{\\"verdict\\": \\"kabul\\"}"}',
            'bozuk satir',
            '{"role":"meta","type":"session.resume_hint","session_id":"s"}'])
        text, model, usage, err = a.parse(out, "", 0, self.tmp, "H")
        self.assertEqual(text, '{"verdict": "kabul"}')
        self.assertEqual(model, "kimi-code/k3.1-pro")
        self.assertIsNone(err)
        _, _, _, err = a.parse("", "auth not ready", 1, self.tmp, "H")
        self.assertIn("auth not ready", err)

    def test_model_falls_back_to_kimi_default_model(self):
        ev = self.tmp / "kimi-ev"
        ev.mkdir()
        (ev / "config.toml").write_text('default_model = "kimi-code/varsayilan"\napi_key = "gizli"\n\n'
                                        '[models.x]\ndefault_model = "baska"\n', encoding="utf-8")
        a = KimiAdapter("panel-test-ikili-yok", isolation_root=str(self.tmp))
        out = '{"role":"assistant","content":"TAMAM"}'
        with mock.patch.dict("os.environ", {"KIMI_CODE_HOME": str(ev)}):
            self.assertEqual(a.parse(out, "", 0, self.tmp, "H")[1], "kimi-code/varsayilan")
            (ev / "config.toml").write_text("[models.x]\n", encoding="utf-8")
            self.assertIsNone(a.parse(out, "", 0, self.tmp, "H")[1])


class TestHoldoutFlow(LoopBase):
    def setUp(self):
        super().setUp()
        self.cfg["holdout"] = {"adapter": "kimi", "enabled": False, "model": "kimi-code/k3.1-pro",
                               "effort": "high", "timeout": 60}
        self.cfg["bins"]["kimi"] = "panel-test-ikili-yok"
        for p in (mock.patch.object(ho, "make_adapter", self.make),
                  mock.patch.object(ho, "commit_path", lambda *a, **k: None)):
            p.start()
            self.patches.append(p)

    def clean_run(self):
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        return self.start()

    def test_passive_by_default(self):
        run_dir = self.clean_run()
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("kimi", self.queues, "kapaliyken cagrilmamali")
        self.assertNotIn("Bağımsız hakem", (run_dir / "son-kabul.md").read_text(encoding="utf-8"))
        self.accept(run_dir)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["holdout_note"], "kapalı")
        self.assertNotIn("holdout_runs", meta)

    def test_enabled_for_one_run_runs_once_before_acceptance(self):
        run_dir = self.clean_run()
        ho.set_enabled(run_dir, True)
        ledger_before = (run_dir / "ledger.json").read_text(encoding="utf-8")
        self.queues["kimi"] = [HOLDOUT_REVIEW]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual(self.queues["kimi"], [], "bir kez cagrilmali")
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        rec = meta["holdout_runs"][-1]
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["counts"]["major"], 1)
        self.assertIn("awaiting_final_acceptance", meta, "son kabul yine beklenmeli")
        son = (run_dir / "son-kabul.md").read_text(encoding="utf-8")
        self.assertIn("## 6. Bağımsız hakem", son)
        self.assertIn("H-1 [önemli]", son)
        md = (run_dir / "holdout" / "holdout.md").read_text(encoding="utf-8")
        self.assertIn("alıntı metinde", md)
        self.assertEqual((run_dir / "ledger.json").read_text(encoding="utf-8"), ledger_before, "defter degismemeli")
        prompt = next((run_dir / "holdout").glob("prompt-*.md")).read_text(encoding="utf-8")
        self.assertIn("Hat 3000 metre.", prompt)
        self.assertNotIn("merged_from", prompt, "editor ciktisi isteme girmemeli")
        self.assertNotIn("Not.", prompt, "editorun kullaniciya notu isteme girmemeli")
        self.cont(run_dir)                       # son kabul mesajı; yeniden çağrı yok
        self.accept(run_dir)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("büyük düzeltme", meta["holdout_note"])
        self.assertEqual(len(meta["holdout_runs"]), 1)

    def test_run_setting_overrides_config(self):
        self.cfg["holdout"]["enabled"] = True
        run_dir = self.clean_run()
        ho.set_enabled(run_dir, False)
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("kimi", self.queues)

    def test_failure_does_not_block_conclusion(self):
        run_dir = self.clean_run()
        ho.set_enabled(run_dir, True)
        self.queues["kimi"] = ["gecersiz", "yine gecersiz", "ucuncu"]
        self.assertEqual(self.cont(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertFalse(meta["holdout_runs"][-1]["ok"])
        self.assertIn("awaiting_final_acceptance", meta)
        self.assertIn("BAŞARISIZ", (run_dir / "son-kabul.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
