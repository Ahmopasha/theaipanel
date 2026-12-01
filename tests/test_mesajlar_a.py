"""Parça A: arayüz ve istem dilinin İngilizce dalları (çevrimdışı)."""
import contextlib
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from theaipanel import brief, dil, gitops, guard, holdout, ledger, length, loop, prompts, shorten
from theaipanel.adapters import FakeAdapter
from theaipanel.round import create_run, load_run, write_json


class TestMesajlarA(unittest.TestCase):
    def setUp(self):
        self.addCleanup(dil.set_language, dil.current())
        self.addCleanup(prompts.set_template_language, prompts._template_language)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}))
        stack.enter_context(mock.patch.object(gitops, "ENABLED", False))
        dil.set_language("en")
        prompts.set_template_language("en")
        self.tmp = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.out = []

    def calisma(self, text="The first result is ready.\n"):
        draft = self.tmp / "text.md"
        draft.write_text(text, encoding="utf-8")
        original = self.tmp / "brief.md"
        original.write_text("# Brief\n", encoding="utf-8")
        return create_run(draft, original, "general", {}, 2, "manual", run_dir=self.tmp / "works" / "example")

    def test_istem_dili_arayuzden_bagimsiz(self):
        prompts.set_template_language("tr")
        self.assertEqual(length.length_note(None, 0), "Brief'te uzunluk sınırı yok.")
        dil.set_language("tr")
        prompts.set_template_language("en")
        self.assertEqual(length.length_note(None, 0), "The brief sets no word limit.")
        note = length.length_note(100, 117, "I-001", editor=True)
        for part in ("limit of 100 words", "117 words", "[YAZAR]", "decision: ret", "Do not list I-001 in resolved"):
            self.assertIn(part, note)
        self.assertIn("is_new: true", length.length_note(100, 117, editor=True))
        entries = []
        item = length.check_length(entries, 1, 117, 100, "I-001", "kritik")
        # Başlık, eylem ve yer deftere ve revizör istemine girdiği için istem dilindedir (arayüz Türkçe olsa da).
        self.assertEqual(item["title"], "Word limit exceeded: 117/100")
        self.assertTrue(item["action"].startswith("Shorten the draft to at most 95 words"))
        self.assertEqual(item["location"], "Entire draft")
        self.assertTrue(entries[0]["history"][0]["plan"]["action"].startswith("Shorten the draft to at most 95 words"))
        self.assertEqual((entries[0]["status"], entries[0]["severity"]), ("acik", "kritik"))

    def test_defter_istemlerinde_sema_ve_serbest_metin_korunur(self):
        entries = [
            {"id": "I-001", "title": "ret", "status": "reddedildi", "history": [
                {"round": 1, "user_decision": "ret", "duplicate_of": "I-003", "user_note": "See A-1 and P-01"}]},
            {"id": "I-002", "title": "Keep the name", "status": "cozuldu", "history": [
                {"round": 1, "user_decision": "kabul", "applied": True, "author_input": "Acme  Corp."}]},
        ]
        self.assertEqual(ledger.user_decided_text([]), "None yet.")
        self.assertIn("— ret — decision: ret (round 1, duplicate of I-003), status: reddedildi",
                      ledger.user_decided_text(entries))
        self.assertEqual(ledger.reviewer_rules_text(entries, 1), "")
        rules = ledger.reviewer_rules_text(entries, 2)
        self.assertIn("## Working rules", rules)
        self.assertIn("New evidence:", rules)
        self.assertIn("ret (round 1). Reason: See a finding and P-01", rules)
        self.assertIn("Corrections approved by the author", rules)
        self.assertIn("Keep the name: Acme Corp.", rules)
        self.assertNotIn("A-1", rules)

    def test_kisaltma_istemi_ve_korunan_cumle_uyarisi(self):
        run_dir = self.calisma()
        sentence = "Keep this sentence."
        item = {"id": "P-01", "ledger_id": "I-002", "severity": "major", "title": "Shorten", "location": "",
                "author_question": "Which date?", "author_input": "", "note": "Keep the result."}
        shorten.save_protected(run_dir, [{"sentence": sentence, "plan_id": "P-02", "ledger_id": "I-001", "round": 1}])
        revise = mock.Mock(side_effect=["Lost it.", sentence])
        result = shorten.shorten(run_dir, 2, sentence + " Remove this.", item, 4, revise, self.out.append,
                                 target=4, user_extra="Preserve the title.")
        self.assertEqual((result["status"], result["calls"], result["text"]), ("ok", 2, sentence))
        plan = loop.plan_text(revise.call_args.args[0])
        for part in ("Location: unspecified", "Action: Preserve the title. Shorten the draft to at most 4 words",
                     "the target equals the limit", "[YAZAR: Which date?]", "Author's note", "Protected sentences",
                     f"«{sentence}»"):
            self.assertIn(part, plan)
        self.assertIn("1 protected sentence(s) removed, attempt discarded", "\n".join(self.out))
        self.assertEqual(shorten.reported_sentences(f"P-01: uygulandi\nP-01 cümle: «{sentence}»"), [("P-01", sentence)])

    def test_kapi_hatalari_ve_eski_bekleme_kaydi(self):
        run_dir = self.calisma()
        rd = run_dir / "tur-01"
        (rd / "decisions.yaml").write_text("plan: [{id: P-01, ledger_id: I-001, decision: accept}]\n", encoding="utf-8")
        editor = {"items": [{"ledger_id": "I-001", "decision": "kabul", "severity": "kritik",
                             "plan": {"action": "Fix it."}}]}
        with self.assertRaisesRegex(loop.GateError, "decision must be 'kabul' or 'ret'"):
            loop.parse_decisions(rd, editor)
        write_json(run_dir / "ledger.json", [{"id": "I-001", "title": "ret", "severity": "kritik", "status": "acik"}])
        info = {"round": 1, "open_blocking": ["I-001"], "reason": "metin degismedi ama acik kritik/major kayitlar var"}
        self.assertEqual(loop.decision_message(run_dir, info, self.out.append), 7)
        output = "\n".join(self.out)
        self.assertIn("critical or major records remain open", output)
        self.assertIn("I-001 [critical] ret (status: open)", output)

    def test_brief_guncellemesi(self):
        run_dir = self.calisma()
        new = self.tmp / "new-brief.md"
        new.write_text("# Brief\n\nLength limit: 25 words\n", encoding="utf-8")
        confirm = mock.Mock(return_value=True)
        self.assertEqual(brief.update_brief(run_dir, new, "New scope", confirm, self.out.append), 0)
        confirm.assert_called_once_with("Save as brief v2?")
        self.assertIn("Word limit changes: none → 25 words", self.out)
        self.assertIn("Reason: New scope", self.out)
        self.assertEqual(brief.brief_path(run_dir, 1).read_text(encoding="utf-8"), new.read_text(encoding="utf-8"))

    def test_veri_koruma_istemi_ve_engelleme(self):
        cfg = {"data_guard": {"patterns": ["secret"]}}
        ask = mock.Mock(return_value="yes")
        self.assertTrue(guard.check_inputs({"brief": "Secret here."}, cfg, ask=ask, out=self.out.append))
        self.assertIn("[yes/NO]", ask.call_args.args[0])
        self.assertIn("DATA GUARD: brief contains protected patterns:", self.out)
        ask.reset_mock()
        rows = "\n".join(f"person,{i},name" for i in range(10000, 10005))
        self.assertFalse(guard.check_inputs({"draft": rows}, cfg, assume_yes=True, ask=ask, out=self.out.append))
        ask.assert_not_called()
        self.assertIn("Run blocked. First rows:", "\n".join(self.out))

    def test_revizyon_raporu_ve_son_kabul(self):
        before = "The first result is ready.\n"
        sentence = "The first result is 21 units."
        after = sentence + "\n"
        run_dir = self.calisma(before)
        rd = run_dir / "tur-01"
        item = {"id": "P-01", "ledger_id": "I-001", "severity": "kritik", "title": "Clarify the result",
                "action": "Add the measurement.", "location": "First line", "author_question": None, "author_input": ""}
        report = f"P-01: uygulandi\nP-01 cümle: «{sentence}»"
        adapter = FakeAdapter(responses=["<replace>" + json.dumps(
            {"file": "text.md", "old": before, "new": after, "report": report})], isolation_root=str(self.tmp / "calls"))
        cfg = {"reviser": {"adapter": "fake"}, "timeouts": {"reviser": 10}, "retries": 0}
        with mock.patch.object(loop, "make_adapter", return_value=adapter):
            self.assertEqual(loop.revise(run_dir, 1, [item], cfg, out=self.out.append), after)
        rev = rd / "revision.md"
        self.assertEqual(rev.read_text(encoding="utf-8"), f"# Round 1 — revision report\n\n{report}\n")
        self.assertIn("Action: Add the measurement.", (rd / "prompts" / "reviser.md").read_text(encoding="utf-8"))
        loop.report_protection(run_dir, 1, [item], rev, after, self.out.append)
        final = run_dir / "tur-02" / "draft.md"
        loop.write_draft(final, after)
        loop.write_diff(rd, before, after, "text.md")
        write_json(run_dir / "ledger.json", [{"id": "I-001", "title": "Clarify the result", "status": "acik",
                                               "severity": "kritik", "history": [
                                                   {"round": 1, "plan_id": "P-01", "user_decision": "kabul",
                                                    "applied": True}]}])
        self.assertEqual(loop.request_final_acceptance(run_dir, final, "round limit reached", self.out.append), 0)
        acceptance = (run_dir / "son-kabul.md").read_text(encoding="utf-8")
        for part in ("# Final acceptance", "## 3. Protected sentences", f"| present | P-01 | 1 | «{sentence}» |",
                     "[critical, open] Clarify the result", "--verify-round"):
            self.assertIn(part, acceptance)
        self.assertEqual(loop.finish_run(run_dir, {}, self.out.append), 0)
        self.assertIn("Final draft accepted.", self.out)
        self.assertEqual((run_dir / "son-metin.md").read_text(encoding="utf-8"), after)

    def test_demo_revizoru_ingilizce_istemde_de_duzenler(self):
        sentence = "The first result is ready."
        run_dir = self.calisma(sentence + "\n")
        item = {"id": "P-01", "ledger_id": "I-001", "severity": "major", "title": "Add context",
                "action": f"Add context to «{sentence}».", "location": "First line",
                "author_question": None, "author_input": ""}
        cfg = {"reviser": {"adapter": "sahte"}, "bins": {}, "isolation_root": str(self.tmp / "calls"),
               "timeouts": {"reviser": 10}, "retries": 0}
        revised = loop.revise(run_dir, 1, [item], cfg, out=self.out.append)
        self.assertNotEqual(revised, sentence + "\n")
        self.assertTrue(revised.startswith(sentence))
        prompt = (run_dir / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8")
        self.assertIn("# Task: apply the approved plan", prompt)

    def test_holdout_raporunda_yalnizca_sema_degerleri_cevrilir(self):
        run_dir = self.calisma()
        final = run_dir / "tur-01" / "draft.md"
        finding = {"severity": "kritik", "category": "accuracy", "location": "First line", "quote": "The first result is ready.",
                   "problem": "ret", "suggestion": "Give the result.", "confidence": "yuksek"}
        review = {"verdict": "buyuk_revizyon", "summary": "More detail needed.", "strengths": [], "findings": [finding]}
        adapter = FakeAdapter(responses=[json.dumps(review)], isolation_root=str(self.tmp / "calls"))
        cfg = {"holdout": {"adapter": "fake"}, "timeouts": {"reviewer": 10}, "report_language": "en", "retries": 0}
        with mock.patch.object(holdout, "make_adapter", return_value=adapter):
            record = holdout.run_holdout(run_dir, final, cfg, out=self.out.append)
        self.assertTrue(record["ok"], record.get("error"))
        self.assertEqual(load_run(run_dir)["holdout_runs"][0]["verdict"], "buyuk_revizyon")
        md = (run_dir / record["md"]).read_text(encoding="utf-8")
        for part in ("# Holdout reviewer", "**Verdict:** major revision", "critical · accuracy · confidence high",
                     "**Quote** (quote verified)", "**Problem:** ret"):
            self.assertIn(part, md)
        self.assertIn("H-1 [critical] First line: ret", "\n".join(holdout.final_review_lines(run_dir, final)))
