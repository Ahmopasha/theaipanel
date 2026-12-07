"""Sahte adaptörle testler (ağ ve kota kullanmaz). Çalıştır: .venv/bin/python -m unittest -v"""
import json
import os
import pathlib
import shutil
import tempfile
import time
import unittest

from theaipanel.adapters import FakeAdapter, call_with_retry
from theaipanel.config import PACKAGE_DIR as PROJECT_ROOT  # paket klasörü: yalıtım kökü içinde olamaz
from theaipanel.jsonx import extract_first_json_object, load_schema

VALID_REVIEW = {
    "verdict": "kucuk_revizyon", "summary": "Kisa ozet.", "strengths": ["Net giris."],
    "findings": [{"severity": "minor", "category": "dil", "location": "1. paragraf",
                  "quote": "ornek", "problem": "Belirsiz.", "suggestion": "Netlestir.",
                  "confidence": "orta"}],
}


class FakeTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-test-"))
        self.iso = self.tmp / "calls"
        self.raw = self.tmp / "raw"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake(self, *responses, **kw):
        return FakeAdapter(responses=responses or ("TAMAM",), isolation_root=str(self.iso), **kw)


class TestAdapterBasics(FakeTestBase):
    def test_simple_prompt(self):
        r = self.fake("<echo>").run("Sadece TAMAM yaz.", 10, raw_dir=self.raw, label="basit")
        self.assertTrue(r.ok, r.error)
        self.assertEqual(r.text, "Sadece TAMAM yaz.")
        self.assertEqual(r.exit_code, 0)
        self.assertEqual(r.model, "fake-model")
        self.assertTrue(pathlib.Path(r.stdout_path).exists())
        self.assertTrue(pathlib.Path(r.stderr_path).exists())

    def test_timeout(self):
        t0 = time.monotonic()
        r = self.fake(delay_s=30).run("x", 1, raw_dir=self.raw)
        self.assertFalse(r.ok)
        self.assertIn("zaman aşımı", r.error)
        self.assertLess(time.monotonic() - t0, 10)

    def test_nonzero_exit(self):
        r = self.fake("bir sey", exit_code=3).run("x", 10, raw_dir=self.raw)
        self.assertFalse(r.ok)
        self.assertEqual(r.exit_code, 3)
        self.assertIn("çıkış kodu 3", r.error)

    def test_empty_output(self):
        r = self.fake("   ").run("x", 10, raw_dir=self.raw)
        self.assertFalse(r.ok)
        self.assertIn("boş çıktı", r.error)

    def test_missing_binary(self):
        a = self.fake()
        a.bin = "/yok/boyle/bir/ikili"
        r = a.run("x", 10, raw_dir=self.raw)
        self.assertFalse(r.ok)
        self.assertIn("baslatilamadi", r.error)


class TestRetryAndSchema(FakeTestBase):
    schema = load_schema("review")

    def test_invalid_json_retried_then_missing(self):
        a = self.fake("bu JSON degil", "{bozuk json")
        r = call_with_retry(a, "x", 10, schema=self.schema, retries=1, raw_dir=self.raw, label="A")
        self.assertFalse(r.ok)
        self.assertEqual(r.attempts, 2)
        self.assertEqual(a.calls, 2)
        self.assertIn("JSON", r.error)
        self.assertTrue((self.raw / "A.try1.stdout").exists())
        self.assertTrue((self.raw / "A.try2.stdout").exists())

    def test_schema_violation_is_failure(self):
        bad = dict(VALID_REVIEW, verdict="belki")
        r = call_with_retry(self.fake(json.dumps(bad)), "x", 10, schema=self.schema,
                            retries=0, raw_dir=self.raw)
        self.assertFalse(r.ok)
        self.assertIn("şema hatası (verdict)", r.error)

    def test_retry_recovers_with_fenced_json(self):
        fenced = "Iste rapor:\n```json\n" + json.dumps(VALID_REVIEW, ensure_ascii=False) + "\n```\n"
        a = self.fake("", fenced)
        r = call_with_retry(a, "x", 10, schema=self.schema, retries=1, raw_dir=self.raw)
        self.assertTrue(r.ok, r.error)
        self.assertEqual(r.attempts, 2)
        self.assertEqual(r.data["verdict"], "kucuk_revizyon")

    def test_timeout_is_retried(self):
        a = self.fake(delay_s=30)
        r = call_with_retry(a, "x", 1, retries=1, raw_dir=self.raw)
        self.assertFalse(r.ok)
        self.assertEqual(a.calls, 2)


class TestIsolation(FakeTestBase):
    def test_call_dir_has_only_allowed_files(self):
        r = self.fake("<introspect>").run("x", 10, raw_dir=self.raw,
                                          files={"taslak.md": "metin"})
        info = json.loads(r.text)
        self.assertEqual(info["files"], ["taslak.md"])
        self.assertEqual(r.workdir_files, ["taslak.md"])
        cwd = pathlib.Path(info["cwd"]).resolve()
        self.assertNotIn(PROJECT_ROOT, cwd.parents)
        self.assertIn(self.iso.resolve(), cwd.parents)
        self.assertFalse(cwd.exists(), "cagri klasoru cagridan sonra silinmeli")

    def test_prompt_not_in_call_dir(self):
        r = self.fake("<introspect>").run("gizli istem", 10, raw_dir=self.raw)
        self.assertEqual(json.loads(r.text)["files"], [])

    def test_session_env_not_leaked(self):
        os.environ["CLAUDECODE"] = "1"
        os.environ["CLAUDE_CODE_MESSAGING_SOCKET"] = "/tmp/x.sock"
        try:
            r = self.fake("<introspect>").run("x", 10, raw_dir=self.raw)
        finally:
            os.environ.pop("CLAUDECODE", None)
            os.environ.pop("CLAUDE_CODE_MESSAGING_SOCKET", None)
        env = json.loads(r.text)["claude_env"]
        self.assertNotIn("CLAUDECODE", env)
        self.assertNotIn("CLAUDE_CODE_MESSAGING_SOCKET", env)

    def test_isolation_root_inside_project_rejected(self):
        a = FakeAdapter(isolation_root=str(PROJECT_ROOT / "tmp_calls"))
        with self.assertRaises(RuntimeError):
            a.run("x", 10, raw_dir=self.raw)
        self.assertFalse((PROJECT_ROOT / "tmp_calls").exists())

    def test_keep_workdir_copies_edited_file(self):
        r = self.fake("tamam").run("x", 10, raw_dir=self.raw, files={"taslak.md": "v1"},
                                   keep_workdir=True)
        self.assertEqual((pathlib.Path(r.workdir_copy) / "taslak.md").read_text(encoding="utf-8"), "v1")


class TestJsonExtraction(unittest.TestCase):
    def test_fenced(self):
        self.assertEqual(extract_first_json_object('```json\n{"a": 1}\n```'), {"a": 1})

    def test_leading_text_and_brace_in_string(self):
        self.assertEqual(extract_first_json_object('Not {degil}. {"a": "}{"} son'), {"a": "}{"})

    def test_none(self):
        self.assertIsNone(extract_first_json_object("json yok"))


if __name__ == "__main__":
    unittest.main()
