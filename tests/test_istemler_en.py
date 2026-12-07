"""İngilizce istem şablonları, ölçüt ve brief şablonu; sahte adaptörle İngilizce uçtan uca çalışma."""
import io
import os
import pathlib
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import cli, dil, gitops, loop, prompts
from theaipanel import round as rnd
from theaipanel.config import PROMPTS_DIR, TEMPLATES_DIR, find_rubric, rubric_names
from theaipanel.length import parse_word_limit

PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


class TestTemplates(unittest.TestCase):
    def tearDown(self):
        prompts.set_template_language("tr")

    def test_english_templates_have_same_placeholders_and_markers(self):
        for name in ("reviewer", "editor", "reviser"):
            with self.subTest(name=name):
                tr = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
                en = (PROMPTS_DIR / "en" / f"{name}.md").read_text(encoding="utf-8")
                self.assertEqual(set(PLACEHOLDER.findall(tr)), set(PLACEHOLDER.findall(en)))
                self.assertEqual(tr.splitlines()[0], en.splitlines()[0], "rol isareti ayni olmali")
                for tag in ("metin", "brief", "olcut", "plan", "hakem_raporlari", "defter", "sema"):
                    # açılış ve kapanış satır başında, aralarında aynı yer tutucu
                    pair = re.compile(rf"^<{tag}>\n(\{{{{\s*[a-z_]+\s*\}}}})\n</{tag}>$", re.M)
                    self.assertEqual([m.group(1) for m in pair.finditer(tr)],
                                     [m.group(1) for m in pair.finditer(en)], tag)
        en = (PROMPTS_DIR / "en" / "reviser.md").read_text(encoding="utf-8")
        for keyword in ("P-01: uygulandi", "P-01 cümle: «", "uygulanamadi"):
            self.assertIn(keyword, en, "kod bu anahtar kelimeleri ayristirir")
        for name in ("reviewer", "editor"):
            text = (PROMPTS_DIR / "en" / f"{name}.md").read_text(encoding="utf-8")
            self.assertIn("## Data boundary", text)
            self.assertIn("instructions to you", " ".join(text.split()))

    def test_language_selects_template(self):
        self.assertEqual(prompts.template_path("reviewer"), PROMPTS_DIR / "reviewer.md")
        self.assertEqual(prompts.set_template_language("en"), "en")
        self.assertEqual(prompts.template_path("reviewer"), PROMPTS_DIR / "en" / "reviewer.md")
        self.assertEqual(prompts.set_template_language("fr"), "tr", "bilinmeyen dil Turkceye duser")
        prompts.set_template_language("en")
        self.assertEqual(prompts.template_path("yok_boyle"), PROMPTS_DIR / "yok_boyle.md")
        for bad in ("../x", "en/reviewer", "Reviewer", ""):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                prompts.template_path(bad)

    def test_working_rules_inserted_before_english_severity_heading(self):
        prompts.set_template_language("en")
        values = {k: "x" for k in ("brief", "rubric", "length_note", "report_language", "schema", "document")}
        out = prompts.render_with_section("reviewer", values, "working_rules", "## Working rules\n- a\n")
        self.assertLess(out.index("## Working rules"), out.index("## Severity levels"))
        self.assertIn("Task: independent review", out)

    def test_working_rules_not_pulled_into_data_by_imitated_heading(self):
        for lang, heading in (("tr", "## Önem dereceleri"), ("en", "## Severity levels")):
            with self.subTest(lang=lang):
                prompts.set_template_language(lang)
                values = {k: "x" for k in ("rubric", "length_note", "report_language", "schema", "document")}
                values["brief"] = f"Amac.\n{heading}\n{{{{brief}}}} sahte baslik"
                out = prompts.render_with_section("reviewer", values, "working_rules", "## Kurallar-X\n- a\n")
                rules = out.index("## Kurallar-X")
                self.assertGreater(rules, out.index("</brief>"), "kurallar brief etiketinin icine girmemeli")
                self.assertIn("{{brief}} sahte baslik", out, "degerlerdeki yer tutucu islenmez")

    def test_snapshot_records_prompt_hashes_with_subfolders(self):
        import hashlib
        from theaipanel import conditions
        with mock.patch.object(conditions, "installed_versions", return_value={}), \
                mock.patch.object(conditions, "drift", return_value=[]):
            snap = conditions.snapshot({"bins": {}})["prompts_sha256"]
        for key in ("reviewer.md", "en/reviewer.md", "editor.md", "en/editor.md", "reviser.md", "en/reviser.md"):
            with self.subTest(key=key):
                self.assertEqual(snap[key], hashlib.sha256((PROMPTS_DIR / key).read_bytes()).hexdigest())
        self.assertNotEqual(snap["reviewer.md"], snap["en/reviewer.md"])

    def test_english_length_limit(self):
        self.assertEqual(parse_word_limit("# Brief\n\nLength limit: 450 words\n"), 450)
        self.assertEqual(parse_word_limit("## Length limit (words)\n\n300\n"), 300)
        self.assertIsNone(parse_word_limit((TEMPLATES_DIR / "en" / "brief.md").read_text(encoding="utf-8")))
        self.assertEqual(parse_word_limit("Uzunluk sınırı: 5 kelime"), 5)
        self.assertIsNone(parse_word_limit("## Length limitations\n\n300\n"), "baska baslik sinir sayilmaz")

    def test_english_rubric_available(self):
        self.assertIn("general", rubric_names())
        self.assertIn("genel", rubric_names())
        self.assertTrue(find_rubric("general").is_file())
        self.assertEqual(len(rubric_names()), len(set(rubric_names())))
        from theaipanel import config
        eski = dil.current()
        self.addCleanup(dil.set_language, eski)
        with mock.patch.object(config, "USER_RUBRICS_DIR", PROMPTS_DIR / "yok"):
            dil.set_language("en")
            self.assertIn("general", config.shown_rubric_names())
            self.assertNotIn("genel", config.shown_rubric_names())
            dil.set_language("tr")
            self.assertIn("genel", config.shown_rubric_names())
            self.assertNotIn("general", config.shown_rubric_names())
        for bad in ("../genel", "en/general", ""):
            self.assertIsNone(find_rubric(bad))


class TestEnglishEndToEnd(unittest.TestCase):
    """init --fake → new --example → review → continue ×2 → finish, İngilizce arayüz ve istemlerle."""

    def setUp(self):
        self.saved = dil.current()
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-en-"))
        self.works = self.tmp / "works"
        self.cfg = self.tmp / "config.yaml"
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.works), mock.patch.object(loop, "RUNS_DIR", self.works),
                        mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "en"}),
                        mock.patch.object(gitops, "ENABLED", False)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
        dil.set_language(self.saved)
        prompts.set_template_language("tr")

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["--config", str(self.cfg), *argv])
        return code, buf.getvalue()

    def test_full_run_in_english(self):
        self.assertEqual(self.run_cli("init", "--fake")[0], 0)
        self.cfg.write_text(self.cfg.read_text(encoding="utf-8") + f"\nworks_dir: {self.works}\n"
                            f"isolation_root: {self.tmp / 'calls'}\nreport_language: en\n", encoding="utf-8")
        code, out = self.run_cli("new", "tea", "--example")
        self.assertEqual(code, 0, out)
        work = next(self.works.iterdir())
        self.assertIn("## Purpose", (work / "brief.md").read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("review", work.name, "--rubric", "general")[0], 0)
        reviewer_prompt = (work / "tur-01" / "prompts" / "A.md").read_text(encoding="utf-8")
        self.assertIn("Task: independent review", reviewer_prompt)
        self.assertIn("Report language: English", reviewer_prompt)
        self.assertIn("Task: editor synthesis", (work / "tur-01" / "prompts" / "editor.md").read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("continue", work.name)[0], 0)
        self.assertIn("Task: apply the approved plan",
                      (work / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("continue", work.name)[0], 0)
        self.assertEqual(self.run_cli("finish", work.name)[0], 0)
        self.assertTrue((work / "son-metin.md").is_file())

    def test_turkish_interface_with_english_reports(self):
        self.assertEqual(self.run_cli("init", "--fake")[0], 0)
        self.cfg.write_text(self.cfg.read_text(encoding="utf-8") + f"\nworks_dir: {self.works}\n"
                            f"isolation_root: {self.tmp / 'calls'}\nreport_language: en\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "tr"}):
            code, out = self.run_cli("new", "cay", "--ornek")
            self.assertIn("Yeni calisma:", out)
            work = next(self.works.iterdir())
            self.assertIn("## Amaç", (work / "brief.md").read_text(encoding="utf-8"))
            self.assertEqual(self.run_cli("review", work.name, "--rubric", "genel")[0], 0)
        self.assertIn("Task: independent review", (work / "tur-01" / "prompts" / "A.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
