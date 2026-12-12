"""Faz 2: tek tur akışı (sahte adaptörlerle; ağ ve kota kullanmaz)."""
import json
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

import yaml

from tests import TEST_CONFIG
from theaipanel import round as rnd
from theaipanel.adapters import FakeAdapter
from theaipanel.config import load_config
from theaipanel.guard import check_inputs, scan
from theaipanel.prompts import render
from theaipanel.quotes import quote_verified

DOC = "# Not\n\nHat 76.800 bps hizinda   calisiyor.\nToplam 21 cihaz olacak.\n"


def review(quote, severity="major"):
    return {"verdict": "kucuk_revizyon", "summary": "Ozet.", "strengths": ["Net."],
            "findings": [{"severity": severity, "category": "dogruluk", "location": "2. satir",
                          "quote": quote, "problem": "Sayi tutarsiz.", "suggestion": "Duzelt.",
                          "confidence": "yuksek"}]}


def editor_json(merged, decision="kabul", ledger_id="I-001"):
    return {"round_verdict": "kucuk_revizyon", "resolved": [], "notes_for_user": "Kisa not.",
            "items": [{"ledger_id": ledger_id, "is_new": True, "title": "Cihaz sayisi", "severity": "major",
                       "category": "dogruluk", "merged_from": merged, "decision": decision,
                       "rationale": "Taslakta dogrulandi.", "oscillation": False,
                       "plan": {"action": "Sayiyi duzelt.", "location": "Adresleme plani",
                                "author_input_needed": None}}]}


class TestHelpers(unittest.TestCase):
    def test_quote_verified(self):
        self.assertTrue(quote_verified("76.800 bps hizinda calisiyor", DOC))
        self.assertFalse(quote_verified("9600 bps", DOC))
        self.assertIsNone(quote_verified("", DOC))
        self.assertIsNone(quote_verified(None, DOC))

    def test_render_fills_all_placeholders(self):
        vals = {k: f"<{k}>" for k in ("schema", "brief", "rubric", "document", "report_language", "length_note")}
        out = render("reviewer", vals)
        self.assertNotIn("{{", out)
        with self.assertRaises(KeyError):
            render("reviewer", {"schema": "x"})

    def test_render_does_not_expand_placeholders_inside_values(self):
        vals = {k: "x" for k in ("schema", "brief", "rubric", "report_language", "length_note")}
        vals["document"] = "metinde {{brief}} geciyor"
        self.assertIn("metinde {{brief}} geciyor", render("reviewer", vals))

    def test_guard_pattern_needs_confirmation(self):
        rep = scan("Tablolar musteri_no ile birlestirildi.\nBaska satir.", ["musteri_no", "siparis_no"])
        self.assertTrue(rep.needs_confirmation)
        self.assertFalse(rep.tablo_suphesi)
        cfg = {"data_guard": {"enabled": True, "patterns": ["musteri_no"]}}
        self.assertFalse(check_inputs({"t": "musteri_no var"}, cfg, ask=lambda _: "", out=lambda *_: None))
        self.assertTrue(check_inputs({"t": "musteri_no var"}, cfg, ask=lambda _: "evet", out=lambda *_: None))

    def test_guard_id_tables_need_confirmation(self):
        # Kimlik tablosuna benzeyen satırlar kesin engel değil: gösterilir, açık onayla gönderilir.
        rows = "kod,siparis,value\n" + "\n".join(f"{10000000 + i},{20000000 + i},5.1" for i in range(6))
        cfg = {"data_guard": {"enabled": True, "patterns": []}}
        self.assertTrue(scan(rows, []).tablo_suphesi)
        cikti = []
        self.assertFalse(check_inputs({"t": rows}, cfg, ask=lambda _: "", out=cikti.append))
        self.assertTrue(any("tablo" in c for c in cikti))
        self.assertTrue(check_inputs({"t": rows}, cfg, ask=lambda _: "evet", out=lambda *_: None))
        self.assertTrue(check_inputs({"t": rows}, cfg, assume_yes=True, out=lambda *_: None))

    def test_guard_skipped_when_every_role_is_local(self):
        from theaipanel.guard import yalniz_yerel
        rows = "\n".join(f"{10000000 + i},{20000000 + i},x" for i in range(6))
        yerel = {"adapter": "ollama", "model": "qwen3:14b"}
        cfg = {"data_guard": {"enabled": True, "patterns": ["gizli"]},
               "reviewers": [dict(yerel, id="h1")], "editor": yerel, "reviser": yerel}
        self.assertTrue(yalniz_yerel(cfg))
        self.assertTrue(check_inputs({"t": rows + "\ngizli"}, cfg, ask=lambda _: "", out=lambda *_: None))
        cfg["reviewers"].append({"id": "h2", "adapter": "codex"})
        self.assertFalse(yalniz_yerel(cfg))
        cfg["reviewers"][-1]["enabled"] = False
        self.assertTrue(yalniz_yerel(cfg), "kapalı hakem metni almaz")
        cfg["holdout"] = {"adapter": "claude", "enabled": True}
        self.assertFalse(yalniz_yerel(cfg))


class TestRoundPipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-round-"))
        self.cfg = load_config(TEST_CONFIG)
        self.cfg["isolation_root"] = str(self.tmp / "calls")
        (self.tmp / "taslak.md").write_text(DOC, encoding="utf-8")
        (self.tmp / "brief.md").write_text("# Brief\nAmac: test.\n", encoding="utf-8")
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.tmp / "runs"),
                        mock.patch.object(rnd, "commit_path", lambda *a, **k: None)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake_factory(self, by_adapter):
        def make(entry, cfg):
            return FakeAdapter(responses=by_adapter[entry.get("id", entry["adapter"])],
                               isolation_root=cfg["isolation_root"], model=f"fake-{entry['adapter']}")
        return make

    def test_full_round_with_one_missing_reviewer(self):
        good = json.dumps(review("Toplam 21 cihaz olacak."))
        fabricated = json.dumps(review("Toplam 99 cihaz olacak."))
        responses = {"gemini": [good], "openai": ["json degil", "hala degil"], "claude": [fabricated]}
        # Etiketler rastgele; editör yanıtı reviews/ yazıldıktan sonra gerçek kimliklerle kurulur.
        run_dir = rnd.create_run(self.tmp / "taslak.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")
        with mock.patch.object(rnd, "make_adapter", self.fake_factory(responses)):
            mapping = rnd.run_reviews(run_dir, 1, self.cfg, out=lambda *_: None)
        rd = run_dir / "tur-01"
        ok_labels = [lb for lb, m in mapping.items() if m["ok"]]
        self.assertEqual(len(ok_labels), 2)
        missing = [lb for lb, m in mapping.items() if not m["ok"]]
        self.assertEqual([mapping[lb]["reviewer"] for lb in missing], ["openai"])
        self.assertEqual(mapping[missing[0]]["attempts"], 2)

        reviews = rnd.load_reviews(rd)
        verified = {r["findings"][0]["quote_verified"] for r in reviews.values()}
        self.assertEqual(verified, {True, False})
        self.assertTrue(all(r["findings"][0]["id"] == f"{lb}-1" for lb, r in reviews.items()))

        merged = [f"{lb}-1" for lb in ok_labels]
        responses["editor"] = [json.dumps(editor_json(merged + ["Z-9"])), json.dumps(editor_json(merged))]
        self.cfg["editor"] = dict(self.cfg["editor"], id="editor")
        with mock.patch.object(rnd, "make_adapter", self.fake_factory(responses)):
            editor = rnd.run_editor(run_dir, 1, self.cfg, out=lambda *_: None)
        self.assertIsNotNone(editor)
        call = json.loads((rd / "editor_call.json").read_text(encoding="utf-8"))
        self.assertEqual(call["attempts"], 2, "bilinmeyen bulgu kimligi yeniden denemeye yol acmali")

        prompt = (rd / "prompts" / "editor.md").read_text(encoding="utf-8")
        for word in ("gemini", "openai", "fake-agy", "fake-codex"):
            self.assertNotIn(word, prompt, "editor hakem kimligini gormemeli")
        self.assertIn("1 tanesinin raporu eksik", prompt)
        self.assertNotIn("{{", prompt)

        decisions = yaml.safe_load((rd / "decisions.yaml").read_text(encoding="utf-8"))
        self.assertEqual(decisions["plan"][0]["id"], "P-01")
        self.assertEqual(decisions["plan"][0]["decision"], "kabul")
        md = (rd / "editor.md").read_text(encoding="utf-8")
        order = [md.index(h) for h in ("## 1. Size sorulanlar", "## 2. Kabuller", "## 3. Retler",
                                        "## 4. Hakem kararları")]
        self.assertEqual(order, sorted(order))
        self.assertIn("ALINTI TASLAKTA YOK", md)
        self.assertIn("EKSİK", md)

        inputs = sorted(p.name for p in (run_dir / "input").iterdir())
        self.assertEqual(inputs, ["brief.md", "rubric-genel.md", "taslak.md"])


if __name__ == "__main__":
    unittest.main()
