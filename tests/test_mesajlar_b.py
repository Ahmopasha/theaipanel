"""Parça B'nin İngilizce arayüzü ve editör istemleri, çevrimdışı."""
import io
import json
import os
import pathlib
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from unittest import mock

import yaml

from theaipanel import cli, conditions, dil, doctor, gitops, loop, preflight, prompts, setup
from theaipanel import round as rnd
from theaipanel.adapters import FakeAdapter


class TestMesajlarB(unittest.TestCase):
    def setUp(self):
        self.addCleanup(dil.set_language, dil.current())
        self.addCleanup(prompts.set_template_language, prompts._template_language)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}))
        dil.set_language("en")
        temp = self.stack.enter_context(tempfile.TemporaryDirectory(prefix="panel-mesajlar-b-"))
        self.tmp = pathlib.Path(temp).resolve()

    def assert_no_turkish(self, output):
        self.assertNotRegex(output, r"[çğıöşüÇĞİÖŞÜ]")
        self.assertNotRegex(
            output,
            r"(?i)\b(editor raporu|hakem raporlari|hakem katkisi|hakem ozetleri|tur karari|durma kurali|"
            r"kisa yanit|yedek model|alinti dogrulandi|kaynak bulgular|uzunluk siniri|guven yuksek|"
            r"yapilandirma|tahmini cagri sayisi|ham ciktilar|tur \d+ kararlari|yapilacak|buyuk_revizyon|"
            r"kucuk_revizyon|cozuldu|reddedildi|beklemede|acik)\b",
        )

    def test_fake_work_keeps_reports_english_and_schema_values_intact(self):
        self.stack.enter_context(mock.patch.object(rnd, "RUNS_DIR", self.tmp))
        self.stack.enter_context(mock.patch.object(loop, "RUNS_DIR", self.tmp))
        self.stack.enter_context(mock.patch.object(gitops, "ENABLED", False))
        cfg_path = self.tmp / "config.yaml"
        works, calls = self.tmp / "works", self.tmp / "calls"

        def run(*argv):
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = cli.main(["--config", str(cfg_path), *argv])
            self.assertEqual(code, 0, stdout.getvalue())
            return stdout.getvalue()

        sentence = "The study tests three bridges."
        finding = {"severity": "kritik", "category": "evidence", "location": "Introduction",
                   "quote": sentence, "problem": "The sample is unclear.",
                   "suggestion": "Specify which bridges were tested.", "confidence": "yuksek"}
        initial_review = {"verdict": "kucuk_revizyon", "summary": "The introduction needs detail.",
                          "strengths": [], "findings": [finding]}
        clean_review = {"verdict": "kabul", "summary": "The sample is clear.", "strengths": [], "findings": []}
        plan = {"action": "Name the bridges in the first sentence.", "location": "Introduction",
                "author_input_needed": None}
        item = {"ledger_id": "I-001", "is_new": True, "title": "Name the bridges", "severity": "kritik",
                "category": "evidence", "merged_from": ["A-1", "B-1", "C-1"], "decision": "kabul",
                "rationale": "All reviewers flagged the sample.", "oscillation": False, "plan": plan}
        first_edit = {"round_verdict": "buyuk_revizyon", "items": [item],
                      "resolved": [], "notes_for_user": "Please specify the sample."}
        last_edit = {"round_verdict": "kabul", "items": [], "resolved": ["I-001"], "notes_for_user": "Ready."}
        revision = "<replace>" + json.dumps({"file": "metin.md", "old": sentence,
                                              "new": "The study tests three named bridges.",
                                              "report": "P-01: uygulandi"})
        responses = {"fake-editor": [json.dumps(first_edit), json.dumps(last_edit)], "fake-reviser": [revision]}
        for n in range(1, 4):
            responses[f"fake-{n}"] = [json.dumps(initial_review), json.dumps(clean_review)]
        adapters = {name: FakeAdapter(responses=messages, isolation_root=str(calls), model=name)
                    for name, messages in responses.items()}

        def make_adapter(entry, cfg):
            self.assertEqual(entry["adapter"], "sahte")
            return adapters[entry["model"]]

        run("init", "--fake", "--works-dir", str(works))
        with cfg_path.open("a", encoding="utf-8") as cfg_file:
            cfg_file.write(f"\nisolation_root: {calls}\nreport_language: en\n")
        draft = self.tmp / "draft.md"
        draft.write_text(f"# Bridges\n\n{sentence}\n", encoding="utf-8")
        run("new", "bridges", "--text", str(draft))
        work = next(works.iterdir())
        self.stack.enter_context(mock.patch.object(rnd, "make_adapter", make_adapter))
        self.stack.enter_context(mock.patch.object(loop, "make_adapter", make_adapter))
        review_out = run("review", work.name, "--rubric", "general")
        next_out = run("continue", work.name)
        run("continue", work.name)
        final_review = (work / "son-kabul.md").read_text(encoding="utf-8")
        self.assertIn(f"theaipanel finish {work.name}", final_review)
        run("finish", work.name)
        self.assertIn("three named bridges", (work / "son-metin.md").read_text(encoding="utf-8"))

        # Döngü kendi ekran metinlerini de basar. Burada Parça B'nin tur ve çağrı satırları sınanır.
        for n, output in enumerate((review_out, next_out), 1):
            self.assertIn(f"Round {n}: 3 reviewers running in parallel...", output)
            self.assertIn("Editor running...", output)
            self.assertEqual(output.count("short response ·"), 3)
            self.assertNotRegex(output, r"(?m)^Tur \d+: .* hakem paralel calisiyor|^Editor calisiyor|kisa yanit")

        first_round = work / "tur-01"
        editor_text = (first_round / "editor.md").read_text(encoding="utf-8")
        self.assertIn("**Round verdict:** major revision", editor_text)
        self.assertIn("[critical, confidence high, quote verified]", editor_text)
        self.assertIn("**Stopping rule: unmet**", editor_text)
        self.assertIn("**Stopping rule: MET.**", (work / "tur-02" / "editor.md").read_text(encoding="utf-8"))
        self.assert_no_turkish(editor_text)

        decision_text = (first_round / "decisions.yaml").read_text(encoding="utf-8")
        comments = "\n".join(line for line in decision_text.splitlines() if line.startswith("#"))
        self.assertTrue(comments.startswith("# Round 1 decisions."))
        self.assertIn("`decision: kabul` or `decision: ret`", comments)
        self.assertIn("[YAZAR: ...]", comments)
        self.assert_no_turkish(comments)
        decision = yaml.safe_load(decision_text)["plan"][0]
        self.assertEqual((decision["decision"], decision["severity"]), ("kabul", "kritik"))
        editor = json.loads((first_round / "editor.json").read_text(encoding="utf-8"))
        self.assertEqual(editor["round_verdict"], "buyuk_revizyon")
        ledger = json.loads((work / "ledger.json").read_text(encoding="utf-8"))
        self.assertEqual(ledger[0]["status"], "cozuldu")

        summary = (work / "summary.md").read_text(encoding="utf-8")
        self.assertIn("**Status:** finished", summary)
        self.assertIn("reviewer-1: minor revision (short response)", summary)
        self.assertIn("## Ledger", summary)
        self.assertIn("open: 0 · pending: 0 · resolved: 1 · rejected: 0", summary)
        # Eski döngünün ürettiği neden ve son sınav notu bu rapora veri olarak girer.
        meta = json.loads((work / "run.json").read_text(encoding="utf-8"))
        for field in ("finish_reason", "holdout_note"):
            summary = summary.replace(meta[field], "")
        self.assert_no_turkish(summary)

        editor_prompt = (first_round / "prompts" / "editor.md").read_text(encoding="utf-8")
        self.assertIn("All 3 reviewer reports were received this round.", editor_prompt)
        self.assertIn("[] (empty: first round)", editor_prompt)

    def test_editor_retry_feedback_follows_template_language(self):
        validate = rnd.editor_validator({"A": {"findings": [{"id": "A-1"}]}}, [])
        response = {"items": [], "resolved": []}
        for ui, template, expected in (("en", "tr", "hicbir kayda baglanmayan bulgular"),
                                       ("tr", "en", "unlinked findings")):
            with self.subTest(ui=ui, template=template):
                dil.set_language(ui)
                prompts.set_template_language(template)
                self.assertIn(expected, validate(response))

    @unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
    def test_setup_doctor_and_preflight_in_english(self):
        fake_bin = self.tmp / "claude"
        fake_bin.write_text(
            "#!/bin/sh\n"
            "case \"$*\" in\n"
            "  --version) echo 1.2.3 ;;\n"
            "  'auth status') echo '{\"loggedIn\":true}' ;;\n"
            "  -p*) IFS= read -r prompt; [ \"$prompt\" = 'Write only TAMAM.' ] || exit 1;\n"
            "       echo '{\"result\":\"TAMAM\",\"subtype\":\"success\"}' ;;\n"
            "  *) exit 99 ;;\n"
            "esac\n",
            encoding="utf-8",
        )
        fake_bin.chmod(0o755)
        self.stack.enter_context(mock.patch.dict(os.environ, {"PATH": str(self.tmp)}))
        self.stack.enter_context(mock.patch.dict(conditions._cache, clear=True))
        verified = {"claude": {"version": "1.2.2"}}
        self.stack.enter_context(mock.patch.object(conditions, "load_verified", return_value=verified))
        cfg_path = self.tmp / "config.yaml"
        output, questions = [], []

        def ask(question):
            questions.append(question)
            return ""

        self.assertEqual(setup.run_setup(cfg_path, is_tty=True, ask=ask, out=output.append), 0)
        setup_text = "\n".join(output + questions)
        self.assertIn("Preset (", setup_text)
        self.assertIn("Choose a holdout reviewer?", setup_text)
        self.assertIn("Text is sent to Anthropic.", setup_text)
        self.assertIn("Estimated calls:", setup_text)
        self.assert_no_turkish(setup_text)
        self.assertTrue(cfg_path.read_text(encoding="utf-8").startswith("# Configuration generated"))

        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        cfg.update(bins={"claude": str(fake_bin)}, isolation_root=str(self.tmp / "calls"),
                   _config_path=str(cfg_path))
        report = io.StringIO()
        with redirect_stdout(report):
            self.assertEqual(doctor.run_doctor(cfg), 0)
        self.assertIn("claude | installed", report.getvalue())
        self.assertIn("(differs, verified 1.2.2) | signed in", report.getvalue())
        self.assert_no_turkish(report.getvalue())
        machine = io.StringIO()
        with redirect_stdout(machine):
            self.assertEqual(doctor.run_doctor(cfg, as_json=True), 0)
        self.assertEqual(json.loads(machine.getvalue())["clis"]["claude"]["version_status"], "farkli")

        prompts.set_template_language("en")
        results = io.StringIO()
        with redirect_stdout(results):
            self.assertTrue(preflight.run_preflight(cfg))
        self.assertIn("effort status", " ".join(results.getvalue().split()))
        self.assertIn("UNVERIFIED", results.getvalue())
        self.assertIn("Version drift:", results.getvalue())
        self.assertIn("Raw outputs:", results.getvalue())
        self.assert_no_turkish(results.getvalue())
        lines = conditions.drift_warning(conditions.drift(cfg))
        self.assertIn("differs from the verified version", "\n".join(lines))
        self.assert_no_turkish("\n".join(lines))
