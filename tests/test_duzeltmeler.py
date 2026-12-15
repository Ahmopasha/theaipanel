"""Doğrulanmış hataların regresyon testleri (sahte adaptörlerle; gerçek model çağrısı yok).

1. Editör kapsaması: her hakem bulgusu bir karara bağlanmalı; items ∩ resolved olmamalı.
2. Açık kritik/major varken metin değişmediyse run bitmemeli (awaiting_decision).
3. continue sağlamlığı: başarısız hakemleri yeniden çağırma, kapı dosyalarını yeniden üretme, atomik JSON.
4. Alıntı normalizasyonu koddaki `*` karakterini silmemeli.
"""
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from theaipanel import round as rnd
from theaipanel.quotes import quote_verified

from .test_loop import DOC, LoopBase, editor, item, review

CLEAN = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": ["Net."], "findings": []})


def reviews_of(**findings):
    """{'A': [('kritik', 'Hat 3000 metre.')]} → load_reviews biçimi."""
    out = {}
    for label, fs in findings.items():
        rv = json.loads(review("x"))
        rv["findings"] = [dict(rv["findings"][0], severity=s, quote=q) for s, q in fs]
        out[label] = rnd.annotate_review(label, rv, DOC)
    return out


# --- 1. editör kapsaması ---------------------------------------------------------
class TestEditorCoverage(unittest.TestCase):
    def test_uncovered_finding_is_rejected(self):
        validate = rnd.editor_validator(reviews_of(A=[("kritik", "Hat 3000 metre.")]), [])
        err = validate(json.loads(editor([])))
        self.assertIsNotNone(err, "kritik bulgu items: [] ile sessizce dusmemeli")
        self.assertIn("A-1", err)

    def test_partly_covered_names_missing_ids(self):
        validate = rnd.editor_validator(reviews_of(A=[("major", "Hat 3000 metre."), ("minor", "Toplam 21 cihaz.")],
                                                   B=[("major", "Hat 3000 metre.")]), [])
        err = validate(json.loads(editor([item("I-001", "major", "kabul", ["A-1", "B-1"])])))
        self.assertIn("A-2", err)
        self.assertNotIn("B-1", err)

    def test_item_and_resolved_overlap_is_rejected(self):
        ledger = [{"id": "I-001", "first_round": 1, "title": "x", "severity": "major", "category": "d",
                   "status": "acik", "history": []}]
        validate = rnd.editor_validator(reviews_of(A=[("major", "Hat 3000 metre.")]), ledger)
        err = validate(json.loads(editor([item("I-001", "major", "kabul", ["A-1"], is_new=False)],
                                         resolved=["I-001"])))
        self.assertIsNotNone(err)
        self.assertIn("I-001", err)

    def test_rejected_refinding_of_resolved_record_is_legit(self):
        # Çözülen bir kaydı yeniden getiren bulgu reddedilip kayıt "çözüldü" sayılabilir.
        ledger = [{"id": "I-001", "first_round": 1, "title": "x", "severity": "major", "category": "d",
                   "status": "acik", "history": []}]
        validate = rnd.editor_validator(reviews_of(A=[("major", "Hat 3000 metre.")]), ledger)
        ok = json.loads(editor([item("I-001", "major", "ret", ["A-1"], is_new=False, plan=False)],
                               resolved=["I-001"]))
        self.assertIsNone(validate(ok))

    def test_finding_bound_to_orchestrator_record_is_legit(self):
        ledger = [{"id": "I-002", "first_round": 1, "title": "Uzunluk", "severity": "major", "category": "uzunluk",
                   "status": "acik", "source": "orkestrator", "history": []}]
        validate = rnd.editor_validator(reviews_of(A=[("major", "Hat 3000 metre.")]), ledger)
        ok = json.loads(editor([item("I-002", "major", "ret", ["A-1"], is_new=False, plan=False)],
                               resolved=["I-002"]))
        self.assertIsNone(validate(ok))

    def test_all_covered_passes(self):
        validate = rnd.editor_validator(reviews_of(A=[("major", "Hat 3000 metre.")],
                                                   B=[("minor", "Toplam 21 cihaz.")]), [])
        ed = editor([item("I-001", "major", "kabul", ["A-1"]), item("I-002", "minor", "ret", ["B-1"])])
        self.assertIsNone(validate(json.loads(ed)))


class TestEditorCoverageInRound(LoopBase):
    def test_editor_dropping_critical_finding_fails_and_retries(self):
        self.reviewers(review("Hat 3000 metre.", "kritik"), CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        run_dir = self.start()
        rd = run_dir / "tur-01"
        self.assertFalse((rd / "editor.json").exists())
        call = json.loads((rd / "editor_call.json").read_text(encoding="utf-8"))
        self.assertFalse(call["ok"])
        self.assertEqual(call["attempts"], 2, "mevcut yeniden deneme mekanizmasi kullanilmali")
        self.assertIn("A-1", call["error"])


# --- 2. açık major varken değişiklik yok ------------------------------------------
class TestNoChangeWithOpenBlocking(LoopBase):
    def test_unchanged_text_with_open_major_waits_for_user(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        # Revizör metni değiştirmiyor (eşleşmeyen replace).
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "YOK", "new": "x"}']
        code = self.cont(run_dir)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertNotIn("finished", meta, "acik major varken run bitmemeli")
        self.assertEqual(code, 7)
        self.assertEqual(meta["awaiting_decision"]["round"], 1)
        self.assertEqual(meta["awaiting_decision"]["open_blocking"], ["I-001"])
        self.assertIn("değişmedi", "\n".join(self.out))
        self.assertIn("karar bekleniyor", (run_dir / "summary.md").read_text(encoding="utf-8"))
        self.assertFalse((run_dir / "tur-02" / "mapping.json").exists(), "yeni hakem turu baslamamali")

        # Kararlar değişmeden continue: revizör yeniden çağrılmaz (kuyruk boş), yine bekler.
        self.assertEqual(self.cont(run_dir), 7)

        # Kullanıcı major'u reddeder → durma kuralı sağlanır, run biter.
        d = self.decisions(run_dir, 1)
        d["plan"][0]["decision"] = "ret"
        self.save_decisions(run_dir, 1, d)
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual(self.accept(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("durma kuralı tur 1", meta["finish_reason"])
        self.assertNotIn("awaiting_decision", meta)

    def test_finish_clears_waiting_state(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "YOK", "new": "x"}']
        self.assertEqual(self.cont(run_dir), 7)
        from theaipanel import loop
        self.assertEqual(loop.finish_run(run_dir, self.cfg, out=self.out.append), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("finished", meta)
        self.assertNotIn("awaiting_decision", meta)


# --- 3. continue sağlamlığı ----------------------------------------------------------
class TestContinueRobustness(LoopBase):
    def test_all_reviewers_failed_are_called_again(self):
        self.reviewers("bozuk", "bozuk", "bozuk")
        run_dir = self.start()
        rd = run_dir / "tur-01"
        self.assertFalse((rd / "editor.json").exists())
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        self.assertEqual(self.cont(run_dir), 0)
        mapping = json.loads((rd / "mapping.json").read_text(encoding="utf-8"))
        self.assertTrue(all(m["ok"] for m in mapping.values()), mapping)
        self.assertTrue((rd / "decisions.yaml").exists())
        self.assertEqual(mapping["A"]["reviewer"], "gemini", "etiketler korunmali")

    def test_partial_failure_retried_only_on_request(self):
        self.reviewers(review("Hat 3000 metre."), "bozuk", CLEAN)
        self.queues["editor"] = ["bozuk"]
        run_dir = self.start()
        rd = run_dir / "tur-01"
        self.assertFalse((rd / "editor.json").exists())
        # Yalnızca B (openai) yeniden çağrılır; A ve C'nin kuyruğu boş (çağrılırsa IndexError).
        self.queues["openai"] = [review("Toplam 21 cihaz.", "minor")]
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"]),
                                         item("I-002", "minor", "ret", ["B-1"])])]
        from theaipanel import loop
        self.assertEqual(loop.continue_run(run_dir, self.cfg, out=self.out.append, retry_reviewers=True,
                                            accept_all=True), 0)
        mapping = json.loads((rd / "mapping.json").read_text(encoding="utf-8"))
        self.assertTrue(mapping["B"]["ok"])
        self.assertEqual(mapping["B"]["reruns"], 1)
        self.assertTrue((rd / "reviews" / "B.json").exists())
        self.assertTrue((rd / "decisions.yaml").exists())

    def test_gate_files_regenerated_after_interruption(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        rd = run_dir / "tur-01"
        original = (rd / "decisions.yaml").read_text(encoding="utf-8")
        # editor.json yazıldı, kapı dosyaları üretilmeden kesinti.
        (rd / "decisions.yaml").unlink()
        (rd / "editor.md").unlink()
        self.assertEqual(self.cont(run_dir), 0)  # editör yeniden çağrılmaz (kuyruk boş)
        self.assertEqual((rd / "decisions.yaml").read_text(encoding="utf-8"), original)
        self.assertTrue((rd / "editor.md").exists())
        self.assertFalse((run_dir / "tur-02").exists(), "kapida durmali")
        self.assertIn("Karar adımı (tur 1)", "\n".join(self.out))

    def test_regeneration_keeps_user_decisions(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        rd = run_dir / "tur-01"
        d = self.decisions(run_dir, 1)
        d["plan"][0]["note"] = "kullanici notu"
        self.save_decisions(run_dir, 1, d)
        (rd / "editor.md").unlink()
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual(self.decisions(run_dir, 1)["plan"][0]["note"], "kullanici notu")
        self.assertTrue((rd / "editor.md").exists())

    def test_write_json_is_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "ledger.json"
            rnd.write_json(p, [{"id": "I-001"}])
            from theaipanel import fs
            real = fs.os.fsync

            def crash(fd):                       # içerik yarısında disk doldu
                real(fd)
                raise OSError("disk dolu")
            with mock.patch.object(fs.os, "fsync", crash):
                with self.assertRaises(OSError):
                    rnd.write_json(p, [{"id": "I-002"}])
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), [{"id": "I-001"}])
            self.assertEqual([x.name for x in pathlib.Path(tmp).iterdir()], ["ledger.json"])


# --- 4. alıntı normalizasyonu ---------------------------------------------------------
class TestQuoteCodeStars(unittest.TestCase):
    def test_pointer_star_is_kept(self):
        self.assertFalse(quote_verified("void f(int p);", "void f(int *p);"))
        self.assertFalse(quote_verified("void f(int p);", "Bildirim: `void f(int *p);`"))
        self.assertTrue(quote_verified("void f(int *p);", "Bildirim: `void f(int *p);`"))

    def test_code_block_and_multiplication_kept(self):
        doc = "Ornek:\n\n```cpp\nint **pp = &p;\nint x = a * b * c;\n```\n"
        self.assertFalse(quote_verified("int pp = &p;", doc))
        self.assertFalse(quote_verified("int x = a b c;", doc))
        self.assertTrue(quote_verified("int x = a * b * c;", doc))
        self.assertFalse(quote_verified("char argv", "int main(int argc, char **argv, char **envp)"))

    def test_emphasis_pairs_still_ignored(self):
        doc = "Bu **cok onemli** bir *ayrinti*, ***iki kat*** vurgu.\nBir *uzun\nvurgu* burada."
        self.assertTrue(quote_verified("Bu cok onemli bir ayrinti, iki kat vurgu.", doc))
        self.assertTrue(quote_verified("Bir uzun vurgu burada.", doc))
        self.assertTrue(quote_verified("**Tamponsuz (`_IONBF`):** Veri",
                                       "**Tamponsuz (`_IONBF`):** Veri *hemen* aktarilir."))


if __name__ == "__main__":
    unittest.main()


class TestLengthNoteCoverage(unittest.TestCase):
    def test_editor_length_note_tells_to_bind_findings(self):
        from theaipanel.length import length_note
        yok = length_note(1500, 1523, None, editor=True)
        self.assertIn("yeni bir kayıt aç", yok)
        self.assertIn("decision: ret", yok)
        var = length_note(1500, 1523, "I-009", editor=True)
        self.assertIn("I-009 kaydına decision: ret ile bağla", var)
