"""Hakem görevleri: yalnızca Türkçe yazım ve noktalama denetleyen hakem (ör. yerel BİLGE modeli)."""
import json
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from tests import TEST_CONFIG
from tests.test_round import DOC, review
from theaipanel import uygulama
from theaipanel import round as rnd
from theaipanel.adapters import FakeAdapter
from theaipanel.config import load_config
from theaipanel.gorevler import GOREVLER, gecerli, hakem_istemi, imla_raporu
from theaipanel.prompts import render


class TestHakemGorevi(unittest.TestCase):
    def istem(self):
        vals = {k: f"<{k}>" for k in ("schema", "brief", "rubric", "document", "report_language", "length_note")}
        return render("reviewer", vals)

    def test_task_reviewer_gets_its_own_short_prompt(self):
        istem = self.istem()
        gorevli = hakem_istemi(istem, {"gorev": "imla"}, "Herkez geldi.")
        self.assertIn("Yazım Kılavuzu", gorevli)
        self.assertIn("metindeki biçim -> doğru biçim", gorevli)
        self.assertNotIn("<sema>", gorevli, "uzun JSON şeması yok: yerel modeller de yapabilsin")
        self.assertTrue(gorevli.rstrip().endswith("Herkez geldi.\n</metin>"))
        self.assertEqual(hakem_istemi(istem, {}, "x"), istem, "görevsiz hakemin istemi değişmez")

    def test_lines_become_a_review_with_verified_quotes(self):
        belge = "Herkez geldi. Bende geldim. Ankarada'ki ofis."
        yanit = ("Herkez -> Herkes\n- `Ankarada'ki` -> `Ankara'daki`\nBende -> Bende\nyok -> var\n"
                 "Herkez -> Herkes\nAçıklama satırı")
        rapor = json.loads(imla_raporu(yanit, belge))
        self.assertEqual([(f["quote"], f["suggestion"]) for f in rapor["findings"]],
                         [("Herkez", "«Herkes» olarak düzeltin."), ("Ankarada'ki", "«Ankara'daki» olarak düzeltin.")],
                         "değişmeyen, metinde geçmeyen ve tekrarlanan satırlar atılır")
        self.assertEqual(rapor["verdict"], "kucuk_revizyon")
        self.assertEqual(json.loads(imla_raporu("HATA YOK", belge))["findings"], [])
        self.assertEqual(imla_raporu("Metin güzel olmuş.", belge), "Metin güzel olmuş.",
                         "biçime uymayan yanıt hatasız rapora çevrilmez (biçim hatası, yeniden denenir)")

    def test_retry_note_asks_for_lines_not_json(self):
        # Biçime uymayan ilk yanıttan sonra yeniden deneme notu JSON değil satır istemeli (genel not "JSON" der).
        from theaipanel.adapters import call_with_retry
        from theaipanel.adapters.base import CallResult
        from theaipanel.gorevler import GorevliAdaptor
        from theaipanel.jsonx import load_schema
        istemler = []

        class Model:
            name, model, effort = "sahte", "m", None

            def run(self, prompt_text, timeout, **k):
                istemler.append(prompt_text)
                metin = "Metin güzel olmuş." if len(istemler) == 1 else "Herkez -> Herkes"
                return CallResult(ok=True, text=metin, stdout_path="", stderr_path="", duration_s=0.0,
                                  exit_code=0, model="m", usage=None, error=None)

        sonuc = call_with_retry(GorevliAdaptor(Model(), "Herkez geldi."), "istem", 10,
                                schema=load_schema("review"), retries=1, raw_dir=None, label="A")
        self.assertTrue(sonuc.ok, sonuc.error)
        self.assertEqual(len(istemler), 2)
        self.assertIn("metindeki biçim -> doğru biçim", istemler[1])
        self.assertNotIn("JSON nesnesi", istemler[1])

    def test_unknown_task_is_refused(self):
        self.assertFalse(gecerli("baska"))
        self.assertTrue(gecerli(None) and gecerli("imla"))
        with self.assertRaises(ValueError):
            hakem_istemi(self.istem(), {"gorev": "baska"}, "x")
        self.assertIn("imla", GOREVLER)


class TestGorevliHakemTuru(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-gorev-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.cfg = load_config(TEST_CONFIG)
        self.cfg["isolation_root"] = str(self.tmp / "calls")
        self.cfg["reviewers"][0]["gorev"] = "imla"
        (self.tmp / "taslak.md").write_text(DOC, encoding="utf-8")
        (self.tmp / "brief.md").write_text("# Brief\nAmac: test.\n", encoding="utf-8")
        for p in (mock.patch.object(uygulama, "_aktif", uygulama.AppContext(self.tmp / "runs")),
                  mock.patch.object(rnd, "commit_path", lambda *a, **k: None)):
            p.start()
            self.addCleanup(p.stop)

    def test_only_the_task_reviewer_gets_the_task_prompt(self):
        gorevli = self.cfg["reviewers"][0]["id"]
        istemler = {}

        def make(entry, cfg):
            yanit = ("Toplam 21 cihaz -> Toplam 21 cihaz.\nhizinda   calisiyor -> hızında çalışıyor"
                     if entry.get("gorev") else json.dumps(review("Toplam 21 cihaz olacak.")))
            a = FakeAdapter(responses=[yanit],
                            isolation_root=cfg["isolation_root"], model="fake")
            gercek = a.run

            def run(prompt, *x, **k):
                istemler[entry["id"]] = prompt
                return gercek(prompt, *x, **k)
            a.run = run
            return a
        run_dir = rnd.create_run(self.tmp / "taslak.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")
        with mock.patch.object(rnd, "make_adapter", make):
            mapping = rnd.run_reviews(run_dir, 1, self.cfg, out=lambda *_: None)
        self.assertTrue(all(m["ok"] for m in mapping.values()))
        self.assertIn("Yazım Kılavuzu", istemler[gorevli])
        for rid, istem in istemler.items():
            if rid != gorevli:
                self.assertNotIn("Yazım Kılavuzu", istem)
        etiket = next(lb for lb, m in mapping.items() if m["reviewer"] == gorevli)
        self.assertIn("Yazım Kılavuzu", (run_dir / "tur-01" / "prompts" / f"{etiket}.md").read_text(encoding="utf-8"))
        rapor = json.loads((run_dir / "tur-01" / "reviews" / f"{etiket}.json").read_text(encoding="utf-8"))
        self.assertEqual([f["quote"] for f in rapor["findings"]], ["Toplam 21 cihaz", "hizinda   calisiyor"])
        self.assertTrue(all(f["quote_verified"] for f in rapor["findings"]))


if __name__ == "__main__":
    unittest.main()
