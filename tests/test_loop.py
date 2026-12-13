"""Faz 3: defter, durma kuralı, kararlar, revizyon ve çok turlu döngü (sahte adaptörlerle)."""
import json
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

import yaml

from tests import TEST_CONFIG
from theaipanel import loop
from theaipanel import round as rnd
from theaipanel.adapters import FakeAdapter
from theaipanel.config import TEMPLATES_DIR, load_config
from theaipanel.ledger import apply_editor, apply_user, stop_state

DOC = "# Not\n\nHat 3000 metre.\nToplam 21 cihaz.\n"


def review(quote, severity="major"):
    return json.dumps({"verdict": "buyuk_revizyon", "summary": "Ozet.", "strengths": [],
                       "findings": [{"severity": severity, "category": "dogruluk", "location": "x",
                                     "quote": quote, "problem": "Sorun.", "suggestion": "Duzelt.",
                                     "confidence": "yuksek"}]})


def item(lid, severity, decision, merged, *, is_new=True, plan=True, question=None, osc=False):
    return {"ledger_id": lid, "is_new": is_new, "title": f"Kayit {lid}", "severity": severity,
            "category": "dogruluk", "merged_from": merged, "decision": decision, "rationale": "Gerekce.",
            "oscillation": osc,
            "plan": {"action": f"{lid} duzelt", "location": "Tespit", "author_input_needed": question}
            if plan else None}


def editor(items, resolved=()):
    return json.dumps({"round_verdict": "buyuk_revizyon", "items": items, "resolved": list(resolved),
                       "notes_for_user": "Not."})


class TestLedger(unittest.TestCase):
    def test_editor_and_user_decisions(self):
        ed = json.loads(editor([item("I-001", "major", "kabul", ["A-1"]),
                                item("I-002", "minor", "kullaniciya_sor", ["B-1"], plan=False),
                                item("I-003", "minor", "ret", ["C-1"])]))
        ledger = apply_editor([], 1, ed, {"I-001": "P-01"})
        self.assertEqual([e["status"] for e in ledger], ["acik", "beklemede", "reddedildi"])
        self.assertEqual(ledger[0]["history"][0]["raised_by"], ["A-1"])
        self.assertNotIn("gemini", json.dumps(ledger))
        state = stop_state(ledger, 1, ed)
        self.assertFalse(state["stop"])
        self.assertEqual(state["new_blocking"], ["I-001"])
        apply_user(ledger, 1, [{"ledger_id": "I-002", "decision": "ret", "note": "gerek yok"},
                               {"ledger_id": "I-001", "decision": "ret", "plan_id": "P-01"}])
        self.assertEqual(ledger[1]["status"], "reddedildi")
        self.assertEqual(ledger[1]["history"][0]["user_note"], "gerek yok")
        self.assertTrue(stop_state(ledger, 1, ed)["stop"], "kullanici tek major'u reddetti → durmali")

    def test_resolved_and_oscillation(self):
        ed1 = json.loads(editor([item("I-001", "kritik", "kabul", ["A-1"])]))
        ledger = apply_editor([], 1, ed1, {"I-001": "P-01"})
        ed2 = json.loads(editor([item("I-002", "minor", "kullaniciya_sor", ["A-1"], osc=True)],
                                resolved=["I-001"]))
        apply_editor(ledger, 2, ed2, {})
        self.assertEqual(ledger[0]["status"], "cozuldu")
        state = stop_state(ledger, 2, ed2)
        self.assertEqual(state["oscillating"], ["I-002"])
        self.assertFalse(state["stop"])


class LoopBase(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-loop-"))
        self.cfg = load_config(TEST_CONFIG)
        self.cfg["isolation_root"] = str(self.tmp / "calls")
        self.cfg["editor"] = dict(self.cfg["editor"], id="editor")
        self.cfg["reviser"] = dict(self.cfg["reviser"], id="reviser")
        # Hakeme özgü yedek model ve zaman aşımı kendi testlerinde sınanır (test_kesinti.py).
        self.cfg["reviewers"] = [{k: v for k, v in r.items() if k not in ("fallback_model", "timeout")}
                                 for r in self.cfg["reviewers"]]
        (self.tmp / "not.md").write_text(DOC, encoding="utf-8")
        (self.tmp / "brief.md").write_text("# Brief\n", encoding="utf-8")
        self.queues = {}
        fixed = mock.MagicMock()
        fixed.return_value.shuffle = lambda x: None  # etiketler sabit: A=gemini, B=openai, C=claude
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.tmp / "runs"),
                        mock.patch.object(loop, "RUNS_DIR", self.tmp / "runs"),
                        mock.patch.object(rnd, "commit_path", lambda *a, **k: None),
                        mock.patch.object(loop, "commit_path", lambda *a, **k: None),
                        mock.patch.object(rnd.random, "SystemRandom", fixed),
                        mock.patch.object(rnd, "make_adapter", self.make),
                        mock.patch.object(loop, "make_adapter", self.make)]
        for p in self.patches:
            p.start()
        self.out = []

    def tearDown(self):
        # Ters sırayla: aynı nesneyi iki kez yamalayan alt sınıflarda (ör. TestReviewerFallback) özgün değer geri gelsin.
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make(self, entry, cfg):
        key = entry.get("id", entry["adapter"])
        return FakeAdapter(responses=[self.queues[key].pop(0)], isolation_root=cfg["isolation_root"],
                           model=f"fake-{key}")

    def reviewers(self, a, b, c):
        for key, resp in (("gemini", a), ("openai", b), ("claude", c)):
            self.queues.setdefault(key, []).append(resp)

    def start(self, max_rounds=5, gate="manual"):
        run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, max_rounds, gate)
        rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        rnd.run_editor(run_dir, 1, self.cfg, out=self.out.append)
        return run_dir

    def decisions(self, run_dir, n):
        return yaml.safe_load((run_dir / f"tur-{n:02d}" / "decisions.yaml").read_text(encoding="utf-8"))

    def save_decisions(self, run_dir, n, doc):
        (run_dir / f"tur-{n:02d}" / "decisions.yaml").write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")

    def cont(self, run_dir, accept_all=True):
        """Testlerde kullanıcı editörün planını olduğu gibi kabul eder (--accept-all)."""
        return loop.continue_run(run_dir, self.cfg, out=self.out.append, accept_all=accept_all)

    def accept(self, run_dir):
        """gate: manual → panel bitişte son kabulü bekler; kullanıcı theaipanel finish ile kabul eder."""
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("awaiting_final_acceptance", meta)
        self.assertNotIn("finished", meta, "son kabulden once run bitmemeli")
        self.assertTrue((run_dir / "son-kabul.md").exists())
        return loop.finish_run(run_dir, self.cfg, out=self.out.append)


class TestLoop(LoopBase):
    def test_untouched_plan_is_not_applied_without_explicit_choice(self):
        self.reviewers(review("Hat 3000 metre."), review("Hat 3000 metre."), review("Hat 3000 metre."))
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1", "B-1", "C-1"])])]
        run_dir = self.start()
        self.assertEqual(self.cont(run_dir, accept_all=False), 4)
        self.assertIn("P-01", "\n".join(self.out[-2:]))
        self.assertIn("--accept-all", self.out[-1])
        self.assertFalse((run_dir / "tur-02").exists(), "editörün önerisi kendiliğinden uygulanmaz")
        # 0.8.0'dan önce açılmış çalışma (kayıtlı özet yok): eski davranış sürer.
        rj = run_dir / "tur-01" / "round.json"
        meta = json.loads(rj.read_text(encoding="utf-8"))
        meta.pop("kararlar_sha256")
        meta.pop("kararlar_bicimi")
        rj.write_text(json.dumps(meta), encoding="utf-8")
        karar = run_dir / "tur-01" / "decisions.yaml"           # eski biçim: öneri `decision: kabul` yazılırdı
        karar.write_text(karar.read_text(encoding="utf-8").replace("decision: null", "decision: kabul"),
                         encoding="utf-8")
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}']
        class Tur2(Exception):
            pass
        with mock.patch.object(loop, "run_reviews", side_effect=Tur2), self.assertRaises(Tur2):
            self.cont(run_dir, accept_all=False)      # kararlar uygulandı, revize edildi, 2. tura geçiliyor
        self.assertTrue((run_dir / "tur-02").exists())

    def test_two_rounds_until_stop_rule(self):
        # Tur 1: A ve C aynı major'u, B bir minor'u buluyor. Editör: major kabul (yazar bilgisi
        # gerekiyor), minor kullaniciya_sor (plansız).
        self.reviewers(review("Hat 3000 metre."), review("Toplam 21 cihaz.", "minor"), review("Hat 3000 metre."))
        self.queues["editor"] = [editor([
            item("I-001", "major", "kabul", ["A-1", "C-1"], question="Gercek hat uzunlugu kac metre?"),
            item("I-002", "minor", "kullaniciya_sor", ["B-1"], plan=False)])]
        run_dir = self.start()
        d = self.decisions(run_dir, 1)
        self.assertEqual(d["plan"][0]["author_question"], "Gercek hat uzunlugu kac metre?")
        self.assertEqual(d["plan"][0]["author_input"], "")
        self.assertEqual(d["ask"][0]["action"], "")
        self.assertIn("sağlanmadı", (run_dir / "tur-01" / "editor.md").read_text(encoding="utf-8"))

        # Yanıtsız soru → dur.
        self.assertEqual(self.cont(run_dir), 4)
        self.assertIn("decision 'kabul' ya da 'ret'", self.out[-2])
        # Boş action ile kabul → açık mesajla dur.
        d["ask"][0]["decision"] = "kabul"
        self.save_decisions(run_dir, 1, d)
        self.assertEqual(self.cont(run_dir), 4)
        self.assertIn("action boş", self.out[-2])
        self.assertFalse((run_dir / "tur-02").exists(), "hata varken hicbir sey uygulanmamali")

        # Düzelt: action yaz, yazar bilgisini ver.
        d["ask"][0]["action"] = "Toplami 26 yap."
        d["plan"][0]["author_input"] = "Hat 950 metre."
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200", '
                                  '"report": "P-01: uygulandi\\nP-02: uygulandi"}']
        # Tur 2: hakemler temiz; editör iki kaydı da çözülmüş buluyor → durma kuralı sağlanır.
        clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": ["Net."], "findings": []})
        self.reviewers(clean, clean, clean)
        self.queues["editor"] = [editor([], resolved=["I-001", "I-002"])]
        self.assertEqual(self.cont(run_dir), 0)

        plan_prompt = (run_dir / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8")
        self.assertIn("Yazarın verdiği bilgi (bunu kullan): Hat 950 metre.", plan_prompt)
        self.assertIn("P-02 [minor] (I-002)", plan_prompt)
        self.assertIn("Hat 1200 metre.", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertIn("-Hat 3000 metre.", (run_dir / "tur-01" / "changes.diff").read_text(encoding="utf-8"))
        ledger = json.loads((run_dir / "ledger.json").read_text(encoding="utf-8"))
        self.assertEqual([e["status"] for e in ledger], ["cozuldu", "cozuldu"])
        self.assertEqual(ledger[0]["history"][0]["author_input"], "Hat 950 metre.")
        self.assertIn("SAĞLANDI", (run_dir / "tur-02" / "editor.md").read_text(encoding="utf-8"))

        # Tur 2 kapısı: plan boş → continue son kabulü ister, finish run'ı bitirir.
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual(self.accept(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("durma kuralı tur 2", meta["finish_reason"])
        summary = (run_dir / "summary.md").read_text(encoding="utf-8")
        self.assertIn("| 1 | gemini: büyük düzeltme", summary)
        # Kim ne yaptı: gemini ve claude aynı kayda bağlandı (ortak), openai'nin kaydı soruldu ve kabul edildi.
        self.assertIn("| Gemini · fake-gemini | 1 (0/1/0) | 1 | 1 (%100) | 0 | 0 | 0 | 0 · 0 |", summary)
        self.assertIn("| Codex · fake-openai | 1 (0/0/1) | 1 | 1 (%100) | 0 | 0 | 0 | 1 · 1 |", summary)
        self.assertEqual(self.cont(run_dir), 0, "bitmis run'da continue yalnizca ozeti basar")

    def test_max_rounds_finishes_after_revision(self):
        self.reviewers(review("Hat 3000 metre.", "kritik"), review("Hat 3000 metre."), review("Hat 3000 metre."))
        self.queues["editor"] = [editor([item("I-001", "kritik", "kabul", ["A-1", "B-1", "C-1"])])]
        run_dir = self.start(max_rounds=1)
        self.assertIn("max_rounds (1) sınırında", (run_dir / "tur-01" / "editor.md").read_text(encoding="utf-8"))
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}']
        self.assertEqual(self.cont(run_dir), 0)
        self.assertFalse((run_dir / "son-metin.md").exists(), "kabulden once son metin yok")
        self.assertEqual(self.accept(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("max_rounds (1) doldu", meta["finish_reason"])
        self.assertEqual(meta["final_draft"], "tur-02/draft.md")
        self.assertEqual(meta["final_text"], "son-metin.md")
        self.assertEqual((run_dir / "son-metin.md").read_text(encoding="utf-8"),
                         (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertFalse((run_dir / "tur-02" / "mapping.json").exists())

    def test_user_rejects_whole_plan_finishes_without_new_round(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), review("Hat 3000 metre.", "minor"),
                       review("Hat 3000 metre.", "minor"))
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1", "B-1", "C-1"])])]
        run_dir = self.start()
        self.assertIn("SAĞLANDI", (run_dir / "tur-01" / "editor.md").read_text(encoding="utf-8"))
        d = self.decisions(run_dir, 1)
        d["plan"][0]["decision"] = "ret"
        self.save_decisions(run_dir, 1, d)
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual((run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"), DOC)
        self.assertEqual(json.loads((run_dir / "ledger.json").read_text(encoding="utf-8"))[0]["status"], "reddedildi")


class TestSeverityRules(LoopBase):
    def test_downgraded_blocking_finding_is_asked_and_user_severity_counts(self):
        # A kritik diyor; editör minor yapıp kabul ediyor → kural gereği kullaniciya_sor.
        self.reviewers(review("Hat 3000 metre.", "kritik"), review("Toplam 21 cihaz.", "minor"),
                       review("Toplam 21 cihaz.", "minor"))
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"], question="Saat kacta?"),
                                         item("I-002", "minor", "kabul", ["B-1", "C-1"])])]
        run_dir = self.start()
        rd = run_dir / "tur-01"
        self.assertEqual(json.loads((rd / "editor_raw.json").read_text(encoding="utf-8"))["items"][0]["decision"], "kabul")
        it = json.loads((rd / "editor.json").read_text(encoding="utf-8"))["items"][0]
        self.assertEqual((it["decision"], it["editor_decision"], it["reviewer_severity"]),
                         ("kullaniciya_sor", "kabul", "kritik"))
        d = self.decisions(run_dir, 1)
        ask = d["ask"][0]
        self.assertEqual((ask["ledger_id"], ask["reviewer_severity"], ask["action"]), ("I-001", "kritik", "I-001 duzelt"))
        self.assertEqual([p["ledger_id"] for p in d["plan"]], ["I-002"])
        self.assertIn("Derece düşürüldü", (rd / "editor.md").read_text(encoding="utf-8"))
        self.assertIn("SAĞLANDI", (rd / "editor.md").read_text(encoding="utf-8"), "editor zamaninda yalniz minor var")

        # Geçersiz derece → hata; hiçbir şey uygulanmaz.
        ask.update(decision="kabul", severity="orta", author_input="07:40")
        self.save_decisions(run_dir, 1, d)
        self.assertEqual(self.cont(run_dir), 4)
        self.assertIn("severity", self.out[-2])

        # Kullanıcı major seçiyor → defter major, durma kuralı sağlanmıyor, 2. tur çalışıyor.
        ask["severity"] = "major"
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "21", "new": "26"}']
        clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
        self.reviewers(clean, clean, clean)
        self.queues["editor"] = [editor([], resolved=["I-001", "I-002"])]
        self.assertEqual(self.cont(run_dir), 0)
        ledger = json.loads((run_dir / "ledger.json").read_text(encoding="utf-8"))
        self.assertEqual(ledger[0]["severity"], "major")
        self.assertEqual(ledger[0]["history"][0]["user_severity"], "major")
        state = json.loads((rd / "round.json").read_text(encoding="utf-8"))["stop_after_user"]
        self.assertEqual((state["stop"], state["open_blocking"]), (False, ["I-001"]))
        self.assertTrue((run_dir / "tur-02" / "mapping.json").exists())
        self.assertIn("P-02 [major] (I-001)", (rd / "prompts" / "reviser.md").read_text(encoding="utf-8"))

    def test_user_can_raise_plan_item_severity(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), review("Hat 3000 metre.", "minor"),
                       review("Hat 3000 metre.", "minor"))
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1", "B-1", "C-1"])])]
        run_dir = self.start()
        d = self.decisions(run_dir, 1)
        d["plan"][0]["severity"] = "kritik"
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}']
        clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
        self.reviewers(clean, clean, clean)
        self.queues["editor"] = [editor([], resolved=["I-001"])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertTrue((run_dir / "tur-02" / "mapping.json").exists(), "kritik → durma kurali saglanmaz")


class TestGateRefinements(LoopBase):
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})

    def test_user_decided_item_exempt_and_shown_as_preserved(self):
        # Tur 1: minor kayıt soruluyor, kullanıcı reddediyor.
        self.reviewers(review("Hat 3000 metre.", "minor"), review("Toplam 21 cihaz."), review("Toplam 21 cihaz."))
        self.queues["editor"] = [editor([item("I-001", "minor", "kullaniciya_sor", ["A-1"], plan=False),
                                         item("I-002", "major", "kabul", ["B-1", "C-1"])])]
        run_dir = self.start()
        d = self.decisions(run_dir, 1)
        d["ask"][0]["decision"] = "ret"
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "21", "new": "26"}']
        # Tur 2: bir hakem I-001'i MAJOR diye yeniden getiriyor; editör kullanıcının kararını koruyup reddediyor.
        self.reviewers(review("Hat 3000 metre.", "major"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "ret", ["A-1"], is_new=False, plan=False)],
                                        resolved=["I-002"])]
        self.assertEqual(self.cont(run_dir), 0)
        it = json.loads((run_dir / "tur-02" / "editor.json").read_text(encoding="utf-8"))["items"][0]
        self.assertEqual((it["decision"], it["prior_user_decision"]), ("ret", "ret"))
        self.assertNotIn("reviewer_severity", it, "kullanici karari olan kayit kuraldan muaf")
        md = (run_dir / "tur-02" / "editor.md").read_text(encoding="utf-8")
        self.assertIn("## Bilgi: yeniden gelen kayıtlar — kararınız korundu", md)
        self.assertIn("I-001", md.split("## Bilgi")[1].split("##")[0])
        self.assertIn("## 3. Retler\n\nYok.", md)
        self.assertEqual(self.decisions(run_dir, 2)["ask"], [])

    def test_editor_reasks_with_note(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kullaniciya_sor", ["A-1"], plan=False),
                                         item("I-002", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        d = self.decisions(run_dir, 1)
        d["ask"][0]["decision"] = "ret"
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "21", "new": "26"}']
        self.reviewers(review("Hat 3000 metre.", "major"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kullaniciya_sor", ["A-1"], is_new=False)],
                                        resolved=["I-002"])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn("Daha önce karar verdiniz** (ret)", (run_dir / "tur-02" / "editor.md").read_text(encoding="utf-8"))

    def test_oscillation_decided_at_gate_finishes_run(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kullaniciya_sor", ["A-1"], osc=True),
                                         item("I-002", "minor", "kabul", ["A-1"])])]
        run_dir = self.start()
        md = (run_dir / "tur-01" / "editor.md").read_text(encoding="utf-8")
        self.assertIn("çözülmemiş salınım: I-001", md)
        self.assertIn("Salınıma karar adımında karar verirseniz", md)
        d = self.decisions(run_dir, 1)
        d["ask"][0]["decision"] = "kabul"  # blok degismesin, gerekce eklensin
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "21", "new": "26"}']
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual(self.accept(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("durma kuralı tur 1", meta["finish_reason"])
        self.assertFalse((run_dir / "tur-02" / "mapping.json").exists(), "yeni tur acilmamali")

    def test_user_items_applied_and_in_ledger(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        run_dir = self.start()
        d = self.decisions(run_dir, 1)
        self.assertEqual(d["user_items"], [])
        d["user_items"] = [{"location": "Ozet"}]
        self.save_decisions(run_dir, 1, d)
        self.assertEqual(self.cont(run_dir), 4)
        self.assertIn("user_items #1: action boş", self.out[-2])
        d["user_items"] = [{"action": "Basligi netlestir.", "location": "Baslik"}]
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "# Not", "new": "# Ariza notu"}']
        self.assertEqual(self.cont(run_dir), 0)
        prompt = (run_dir / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8")
        self.assertIn("P-02 [minor] (I-002) Basligi netlestir. (kullanıcı)", prompt)
        entry = json.loads((run_dir / "ledger.json").read_text(encoding="utf-8"))[1]
        self.assertEqual((entry["id"], entry["source"], entry["history"][0]["raised_by"], entry["status"]),
                         ("I-002", "kullanici", ["kullanici"], "acik"))
        self.assertIn("# Ariza notu", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))

    def test_summary_word_count(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        run_dir = self.start()
        words = len(DOC.split())
        row = next(ln for ln in (run_dir / "summary.md").read_text(encoding="utf-8").splitlines() if ln.startswith("| 1 |"))
        self.assertTrue(row.endswith(f" sn | {words} |"), row)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 26 cihaz var."}']
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn(f"({words + 1} kelime)", (run_dir / "summary.md").read_text(encoding="utf-8"))


class TestLengthLimit(LoopBase):
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})

    def start_limited(self, limit_line):
        (self.tmp / "brief.md").write_text(f"# Brief\n\n{limit_line}\n", encoding="utf-8")
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        return self.start()

    def test_parse_word_limit(self):
        from theaipanel.length import count_words, parse_word_limit
        self.assertEqual(parse_word_limit("Uzunluk sınırı: 450 kelime"), 450)
        self.assertEqual(parse_word_limit("## Uzunluk sınırı (kelime)\n(aciklama)\n450\n\n## Ek"), 450)
        self.assertIsNone(parse_word_limit((TEMPLATES_DIR / "brief.md").read_text(encoding="utf-8")),
                          "bos sablon sinir sayilmamali")
        self.assertEqual(count_words("bir iki [YAZAR: uc dort bes] alti"), 3)

    def test_over_limit_opens_blocking_record_until_shortened(self):
        run_dir = self.start_limited("Uzunluk sınırı: 5 kelime")  # DOC 8 kelime
        rd = run_dir / "tur-01"
        self.assertEqual(json.loads((run_dir / "run.json").read_text(encoding="utf-8"))["word_limit"], 5)
        self.assertIn("Uzunluk: Görev tanımındaki uzunluk sınırı en fazla 5 kelime; bu taslak 8 kelime",
                      (rd / "prompts" / "A.md").read_text(encoding="utf-8"))
        self.assertIn("orkestratör madde listesinde ayrı bir kayıtla", (rd / "prompts" / "editor.md").read_text(encoding="utf-8"))
        ledger = json.loads((run_dir / "ledger.json").read_text(encoding="utf-8"))
        rec = next(e for e in ledger if e.get("source") == "orkestrator")
        self.assertEqual((rec["id"], rec["title"], rec["severity"], rec["status"]),
                         ("I-002", "Uzunluk sınırı aşıldı: 8/5", "major", "acik"))
        d = self.decisions(run_dir, 1)
        orch = next(p for p in d["plan"] if p.get("source") == "orkestrator")
        self.assertEqual((orch["id"], orch["ledger_id"]), ("P-02", "I-002"))
        md = (rd / "editor.md").read_text(encoding="utf-8")
        self.assertIn("sınır aşıldı", md)
        self.assertIn("P-02 · I-002 — Uzunluk sınırı aşıldı: 8/5", md)
        self.assertIn("sağlanmadı", md)

        # Önce normal madde (P-01), sonra ayrı bir kısaltma çağrısı; tur 2'de yalnızca sayım karar verir.
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}',
                                  '<replace>{"file": "not.md", "old": "Hat 1200 metre.\\nToplam 21 cihaz.\\n", "new": "Hat 1200 m.\\n"}']
        self.reviewers(self.clean, self.clean, self.clean)
        self.queues["editor"] = [editor([], resolved=["I-001"])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("(I-002)", (rd / "prompts" / "reviser.md").read_text(encoding="utf-8"), "kisaltma ayri cagri")
        short_prompt = (rd / "prompts" / "reviser-kisaltma1.md").read_text(encoding="utf-8")
        self.assertIn("P-02 [major] (I-002) Uzunluk sınırı aşıldı: 8/5", short_prompt)
        self.assertIn("Taslağı en fazla 4 kelimeye kısalt (şu an 8; görev tanımındaki sınır 5", short_prompt)
        rec = next(e for e in json.loads((run_dir / "ledger.json").read_text(encoding="utf-8")) if e.get("source") == "orkestrator")
        self.assertEqual(rec["status"], "cozuldu")
        self.assertIn("SAĞLANDI", (run_dir / "tur-02" / "editor.md").read_text(encoding="utf-8"))

    def test_editor_cannot_touch_orchestrator_record(self):
        from theaipanel.ledger import apply_editor
        ledger = [{"id": "I-002", "first_round": 1, "title": "Uzunluk sınırı aşıldı: 8/5", "severity": "major",
                   "category": "uzunluk", "status": "acik", "source": "orkestrator", "history": []}]
        ed = json.loads(editor([item("I-002", "minor", "ret", [], is_new=False, plan=False)], resolved=["I-002"]))
        apply_editor(ledger, 2, ed, {})
        self.assertEqual((ledger[0]["severity"], ledger[0]["status"]), ("major", "acik"))

    def test_user_rejects_shortening(self):
        run_dir = self.start_limited("Uzunluk sınırı: 5 kelime")
        d = self.decisions(run_dir, 1)
        next(p for p in d["plan"] if p.get("source") == "orkestrator")["decision"] = "ret"
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}']
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual(self.accept(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("durma kuralı tur 1", meta["finish_reason"], "reddedilen kisaltma durmayi tutmaz")

    def test_summary_shows_limit(self):
        run_dir = self.start_limited("Uzunluk sınırı: 5 kelime")
        self.assertIn("**uzunluk sınırı:** 5 kelime", (run_dir / "summary.md").read_text(encoding="utf-8"))


class TestProtectedShortening(LoopBase):
    """Kısaltma: korunan cümleler, geri alma, kullanıcıya sorma, ek denemeler."""
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
    NORMAL = ('<replace>{"file": "not.md", "old": "3000", "new": "1200", '
              '"report": "P-01: uygulandi\\nP-01 cümle: «Hat 1200 metre.»"}')
    DELETE_PROTECTED = '<replace>{"file": "not.md", "old": "Hat 1200 metre.\\n", "new": ""}'

    def start_limited(self, limit):
        (self.tmp / "brief.md").write_text(f"# Brief\n\nUzunluk sınırı: {limit} kelime\n", encoding="utf-8")
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        return self.start()

    def next_round_clean(self):
        self.reviewers(self.clean, self.clean, self.clean)
        self.queues["editor"] = [editor([], resolved=["I-001"])]

    def test_protected_deleted_once_then_retry_succeeds(self):
        run_dir = self.start_limited(7)  # DOC 8 kelime, hedef 6
        self.queues["reviser"] = [self.NORMAL, self.DELETE_PROTECTED,
                                  '<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 21."}']
        self.next_round_clean()
        self.assertEqual(self.cont(run_dir), 0)
        rd = run_dir / "tur-01"
        prot = json.loads((run_dir / "protected.json").read_text(encoding="utf-8"))
        self.assertEqual([(p["sentence"], p["plan_id"], p["ledger_id"]) for p in prot], [("Hat 1200 metre.", "P-01", "I-001")])
        second = (rd / "prompts" / "reviser-kisaltma2.md").read_text(encoding="utf-8")
        self.assertIn("Korunacak cümleler", second)
        self.assertIn("«Hat 1200 metre.»", second)
        draft2 = (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8")
        self.assertIn("Hat 1200 metre.", draft2)
        self.assertIn("Toplam 21.", draft2)
        short = json.loads((rd / "round.json").read_text(encoding="utf-8"))["shortening"]
        self.assertEqual((short["status"], short["calls"], short["words"]), ("ok", 2, 7))
        self.assertIn("1 korunan cümle silindi; deneme geri alındı", "\n".join(self.out))
        self.assertTrue((run_dir / "tur-02" / "editor.json").exists())

    def test_protected_deleted_twice_asks_user(self):
        run_dir = self.start_limited(7)
        self.queues["reviser"] = [self.NORMAL, self.DELETE_PROTECTED, self.DELETE_PROTECTED]
        self.assertEqual(self.cont(run_dir), 5)
        text = "\n".join(self.out)
        self.assertIn("Kısaltma uygulanmadı", text)
        self.assertIn("«Hat 1200 metre.»", text)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["awaiting_shortening"]["missing"], ["Hat 1200 metre."])
        draft2 = (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8")
        self.assertIn("Hat 1200 metre.", draft2, "normal revizyon uygulandi, kisaltma uygulanmadi")
        self.assertIn("Toplam 21 cihaz.", draft2)
        self.assertFalse((run_dir / "tur-02" / "mapping.json").exists(), "yeni tur acilmamali")
        orch = next(e for e in json.loads((run_dir / "ledger.json").read_text(encoding="utf-8")) if e.get("source") == "orkestrator")
        self.assertEqual(orch["status"], "beklemede")

        # Kullanıcı kısaltmayı reddediyor → döngü devam ediyor (tur 2).
        d = self.decisions(run_dir, 1)
        next(p for p in d["plan"] if p.get("source") == "orkestrator")["decision"] = "ret"
        self.save_decisions(run_dir, 1, d)
        self.next_round_clean()
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("awaiting_shortening", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))
        orch = next(e for e in json.loads((run_dir / "ledger.json").read_text(encoding="utf-8")) if e.get("source") == "orkestrator")
        self.assertEqual(orch["status"], "reddedildi")
        self.assertTrue((run_dir / "tur-02" / "editor.json").exists())

    def test_still_over_limit_gets_extra_attempt_without_new_round(self):
        run_dir = self.start_limited(6)  # hedef 5
        self.queues["reviser"] = [self.NORMAL,
                                  '<replace>{"file": "not.md", "old": " cihaz.", "new": ""}',      # 7 kelime
                                  '<replace>{"file": "not.md", "old": "Toplam 21", "new": ""}']   # 5 kelime
        self.next_round_clean()
        self.assertEqual(self.cont(run_dir), 0)
        short = json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))["shortening"]
        self.assertEqual((short["status"], short["calls"], short["words"]), ("ok", 2, 5))
        self.assertIn("Taslağı en fazla 5 kelimeye kısalt (şu an 7", (run_dir / "tur-01" / "prompts" /
                                                                      "reviser-kisaltma2.md").read_text(encoding="utf-8"))

    def test_legit_change_in_same_round_drops_from_list_and_is_reported(self):
        from theaipanel.shorten import load_protected, save_protected
        (self.tmp / "brief.md").write_text("# Brief\n\nUzunluk sınırı: 7 kelime\n", encoding="utf-8")
        self.reviewers(review("Hat 3000 metre.", "minor"), review("Toplam 21 cihaz.", "minor"), self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"]),
                                         item("I-002", "minor", "kabul", ["B-1"])])]
        run_dir = self.start()
        # Önceki bir turdan korunan cümle (başka bir kayda ait).
        save_protected(run_dir, [{"sentence": "Toplam 21 cihaz.", "ledger_id": "I-009", "plan_id": "P-04", "round": 0}])
        self.queues["reviser"] = [
            '<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 26 cihaz.", '
            '"report": "P-01: uygulandi\\nP-02: uygulandi\\nP-02 cümle: «Toplam 26 cihaz.»"}',
            '<replace>{"file": "not.md", "old": "Hat 3000 metre.\\n", "new": ""}']
        self.next_round_clean()
        self.assertEqual(self.cont(run_dir), 0)
        rd = run_dir / "tur-01"
        rev = (rd / "revision.md").read_text(encoding="utf-8")
        self.assertIn("BİLGİ: korunan cümle bu turda onaylı P-02 ile değiştirildi", rev)
        self.assertIn("«Toplam 21 cihaz.» → «Toplam 26 cihaz.»", rev)
        self.assertNotIn("UYARI", rev)
        self.assertEqual([p["sentence"] for p in load_protected(run_dir)], ["Toplam 26 cihaz."])
        short = json.loads((rd / "round.json").read_text(encoding="utf-8"))["shortening"]
        self.assertEqual(short["status"], "ok")
        self.assertIn("«Toplam 26 cihaz.»", (rd / "prompts" / "reviser-kisaltma1.md").read_text(encoding="utf-8"))
        self.assertNotIn("«Toplam 21 cihaz.»", (rd / "prompts" / "reviser-kisaltma1.md").read_text(encoding="utf-8"))

    def test_unexplained_loss_in_normal_revision_warns(self):
        from theaipanel.shorten import save_protected, update_protected
        save_protected(self.tmp, [{"sentence": "Hat 1200 metre.", "ledger_id": "I-009", "plan_id": "P-04", "round": 1}])
        notes = update_protected(self.tmp, 2, [{"id": "P-01", "ledger_id": "I-001"}],
                                 "P-01: uygulandi\nP-01 cümle: «Toplam 26 cihaz.»", "Toplam 26 cihaz.")
        self.assertEqual([k for k, _ in notes], ["uyari"])

    def test_other_item_shortening_protected_sentence_is_not_a_false_alarm(self):
        """Onaylı başka bir madde (I-013) korunan cümleyi bilerek kısalttı; gerekçe başka bir bölüme taşındı.
        Karakter benzerliği düşük kalsa da ortak kelime dizisi değişimi gösterir: uyarı değil bilgi."""
        from theaipanel.shorten import load_protected, save_protected, update_protected
        eski = ("Uzun bir yürüyüş rotası için ise ikinci harita daha kullanışlı; çünkü eğim çizgileri, su kaynakları, "
                "konaklama noktaları ve acil çıkış yolları gibi ayrıntıları tek sayfada açıkça gösteriyor.")
        yeni = ("Uzun bir yürüyüş rotası için ise, yukarıda okunabilirlik başlığında sayılan nedenlerle ikinci harita "
                "daha kullanışlı.")
        save_protected(self.tmp, [{"sentence": eski, "ledger_id": "I-003", "plan_id": "P-03", "round": 2}])
        notes = update_protected(self.tmp, 4, [{"id": "P-02", "ledger_id": "I-013"}],
                                 f"P-02: uygulandi\nP-02 cümle: «{yeni}»", f"Giriş. {yeni} Son.")
        self.assertEqual([k for k, _ in notes], ["bilgi"])
        self.assertIn("onaylı P-02 ile değiştirildi", notes[0][1])
        self.assertEqual([e["sentence"] for e in load_protected(self.tmp)], [yeni])

    def test_unrelated_reported_sentence_still_warns(self):
        from theaipanel.shorten import save_protected, update_protected
        save_protected(self.tmp, [{"sentence": "Kamp alanında iki kişi nöbet tutar ve kayıt yazılır.",
                                   "ledger_id": "I-009", "plan_id": "P-04", "round": 1}])
        notes = update_protected(self.tmp, 2, [{"id": "P-01", "ledger_id": "I-001"}],
                                 "P-01: uygulandi\nP-01 cümle: «Kamp alanında yeni bir form kullanılır.»",
                                 "Kamp alanında yeni bir form kullanılır.")
        self.assertEqual([k for k, _ in notes], ["uyari"])

    def test_refresh_before_shortening_when_only_shortening_approved(self):
        from theaipanel.shorten import load_protected, save_protected
        run_dir = self.start_limited(7)
        save_protected(run_dir, [{"sentence": "Artik metinde olmayan cumle.", "ledger_id": "I-009",
                                  "plan_id": "P-03", "round": 0}])
        d = self.decisions(run_dir, 1)
        next(p for p in d["plan"] if p["ledger_id"] == "I-001")["decision"] = "ret"  # yalnızca kısaltma kalıyor
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 21."}']
        self.reviewers(self.clean, self.clean, self.clean)
        self.queues["editor"] = [editor([])]
        self.assertEqual(self.cont(run_dir), 0)
        short = json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))["shortening"]
        self.assertEqual((short["status"], short["dropped_before"]), ("ok", ["Artik metinde olmayan cumle."]))
        self.assertEqual(load_protected(run_dir), [])
        self.assertIn("kısaltma öncesi: korunan cümle metinde yok, listeden düştü", "\n".join(self.out))

    def test_user_text_on_shortening_item_reaches_reviser(self):
        run_dir = self.start_limited(7)
        d = self.decisions(run_dir, 1)
        orch = next(p for p in d["plan"] if p.get("source") == "orkestrator")
        orch["action"] = "Önce Bölüm 2'deki tekrarı tek listeye indir. " + orch["action"]
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = [self.NORMAL,
                                  '<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 21."}']
        self.next_round_clean()
        self.assertEqual(self.cont(run_dir), 0)
        prompt = (run_dir / "tur-01" / "prompts" / "reviser-kisaltma1.md").read_text(encoding="utf-8")
        self.assertIn("Önce Bölüm 2'deki tekrarı tek listeye indir. Taslağı en fazla 6 kelimeye kısalt (şu an 8;", prompt)
        self.assertEqual(prompt.count("Taslağı en fazla"), 1, "orkestrator metni iki kez girmemeli")

    def test_touched_item_keeps_unchanged_sentences(self):
        from theaipanel.shorten import load_protected, save_protected, update_protected
        save_protected(self.tmp, [
            {"sentence": "Liste giris notu.", "ledger_id": "I-003", "plan_id": "P-03", "round": 1},
            {"sentence": "Eski madde.", "ledger_id": "I-003", "plan_id": "P-03", "round": 1},
            {"sentence": "Bolum 7 cumlesi.", "ledger_id": "I-003", "plan_id": "P-03", "round": 1}])
        notes = update_protected(self.tmp, 2, [{"id": "P-01", "ledger_id": "I-003"}],
                                 "P-01: uygulandi\nP-01 cümle: «Yeni madde.»",
                                 "Liste giris notu. Yeni madde. Bolum 7 cumlesi.")
        self.assertEqual(sorted(p["sentence"] for p in load_protected(self.tmp)),
                         ["Bolum 7 cumlesi.", "Liste giris notu.", "Yeni madde."])
        self.assertEqual(notes, [], "ayni kaydin degisen cumlesi sessizce duser")

    def test_update_protected_supersedes_and_warns(self):
        from theaipanel.shorten import load_protected, update_protected
        run_dir = self.tmp
        update_protected(run_dir, 1, [{"id": "P-01", "ledger_id": "I-001"}],
                         "P-01: uygulandi\nP-01 cümle: «Bir iki.»\nP-01 cümle: «Uydurma.»", "Bir iki. Uc.")
        self.assertEqual([p["sentence"] for p in load_protected(run_dir)], ["Bir iki."])
        warns = update_protected(run_dir, 2, [{"id": "P-01", "ledger_id": "I-001"}],
                                 "P-01: uygulandi\nP-01 cümle: «Bir uc.»", "Bir uc.")
        self.assertEqual([p["sentence"] for p in load_protected(run_dir)], ["Bir uc."], "ayni kayit: eski cumle yerini yeniye birakir")
        self.assertEqual(warns, [])


class TestFinalLengthGate(LoopBase):
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
    GROW = ('<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 21 cihaz var ve hepsi calisiyor.", '
            '"report": "P-01: uygulandi\\nP-01 cümle: «Toplam 21 cihaz var ve hepsi calisiyor.»"}')

    def start_final(self, limit):
        (self.tmp / "brief.md").write_text(f"# Brief\n\nUzunluk sınırı: {limit} kelime\n", encoding="utf-8")
        self.reviewers(review("Toplam 21 cihaz.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        run_dir = self.start()
        self.assertIn("SAĞLANDI", (run_dir / "tur-01" / "editor.md").read_text(encoding="utf-8"))
        return run_dir

    def test_final_shortening_success_shows_diff_and_finishes(self):
        run_dir = self.start_final(10)  # DOC 8 → revizyon 12 kelime
        self.queues["reviser"] = [self.GROW,
                                  '<replace>{"file": "not.md", "old": "Hat 3000 metre.\\n", "new": ""}']  # 9 kelime
        self.assertEqual(self.cont(run_dir), 0)
        text = "\n".join(self.out)
        self.assertIn("Bitiş denetimi: son taslak 12 kelime, sınır 10", text)
        self.assertIn("Bitiş kısaltmasının diff'i: tur-01/changes-bitis.diff (12 → 9 kelime)", text)
        self.assertIn("-Hat 3000 metre.", text)
        prompt = (run_dir / "tur-01" / "prompts" / "reviser-bitis1.md").read_text(encoding="utf-8")
        self.assertIn("Taslağı en fazla 10 kelimeye kısalt (şu an 12; görev tanımındaki sınır 10, hedef sınırın kendisi)", prompt)
        self.assertIn("«Toplam 21 cihaz var ve hepsi calisiyor.»", prompt, "korunan cumle verilir")
        self.assertEqual(self.accept(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("finished", meta)
        self.assertEqual((run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8").count("Hat 3000"), 0)
        rec = next(e for e in json.loads((run_dir / "ledger.json").read_text(encoding="utf-8")) if e.get("source") == "orkestrator")
        self.assertEqual(rec["status"], "cozuldu")

    def test_final_shortening_failure_does_not_finish(self):
        run_dir = self.start_final(10)
        delete = '<replace>{"file": "not.md", "old": "Toplam 21 cihaz var ve hepsi calisiyor.", "new": ""}'
        self.queues["reviser"] = [self.GROW, delete, delete]
        self.assertEqual(self.cont(run_dir), 6)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertNotIn("finished", meta)
        self.assertEqual(meta["awaiting_final_length"]["status"], "protected_failed")
        self.assertIn("Çalışma bitmedi: korunan cümleler silinmeden sınıra inilemedi", "\n".join(self.out))
        # continue yeniden dener (bu kez başarılı).
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "Hat 3000 metre.\\n", "new": ""}']
        self.assertEqual(self.cont(run_dir), 0)
        self.assertEqual(self.accept(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("finished", meta)
        self.assertNotIn("awaiting_final_length", meta)

    def test_user_finish_overrides_final_length(self):
        run_dir = self.start_final(10)
        stay = '<replace>{"file": "not.md", "old": "x-yok", "new": ""}'
        self.queues["reviser"] = [self.GROW, stay, stay, stay]
        self.assertEqual(self.cont(run_dir), 6)
        self.assertEqual(json.loads((run_dir / "run.json").read_text(encoding="utf-8"))["awaiting_final_length"]["status"], "over_limit")
        self.assertEqual(loop.finish_run(run_dir, self.cfg, out=self.out.append), 0)
        self.assertIn("UYARI: son taslak uzunluk sınırını aşıyor", "\n".join(self.out))
        self.assertIn("finished", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))


class TestDuplicatesAndReopen(LoopBase):
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})

    def test_duplicate_of_applies_previous_decision_and_editor_sees_list(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), review("Toplam 21 cihaz."), self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kullaniciya_sor", ["A-1"], plan=False),
                                         item("I-002", "major", "kabul", ["B-1"])])]
        run_dir = self.start()
        d = self.decisions(run_dir, 1)
        self.assertIn("duplicate_of", d["plan"][0])
        d["ask"][0]["decision"] = "ret"
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "21", "new": "26"}']
        # Tur 2: editör aynı konuyu yeni kimlikle (I-003) soruyor.
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-003", "minor", "kullaniciya_sor", ["A-1"], plan=False)],
                                        resolved=["I-002"])]
        self.assertEqual(self.cont(run_dir), 0)
        prompt = (run_dir / "tur-02" / "prompts" / "editor.md").read_text(encoding="utf-8")
        top = prompt.split("## Elindekiler")[0]
        self.assertIn("I-001 — Kayit I-001 — karar: ret (tur 1)", top, "karar listesi en ustte")
        d = self.decisions(run_dir, 2)
        d["ask"][0]["duplicate_of"] = "I-001"
        self.save_decisions(run_dir, 2, d)
        self.assertEqual(self.cont(run_dir), 0)
        entry = next(e for e in json.loads((run_dir / "ledger.json").read_text(encoding="utf-8")) if e["id"] == "I-003")
        h = entry["history"][-1]
        self.assertEqual((entry["status"], h["user_decision"], h["duplicate_of"]), ("reddedildi", "ret", "I-001"))

    def test_duplicate_of_without_prior_decision_is_error(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kullaniciya_sor", ["A-1"], plan=False),
                                         item("I-002", "minor", "kabul", ["A-1"])])]
        run_dir = self.start()
        d = self.decisions(run_dir, 1)
        d["ask"][0]["duplicate_of"] = "I-002"
        self.save_decisions(run_dir, 1, d)
        self.assertEqual(self.cont(run_dir), 4)
        self.assertIn("duplicate_of I-002 için daha önce verilmis bir kullanıcı kararı yok", self.out[-2])

    def test_reopened_resolved_record(self):
        from theaipanel.ledger import apply_editor
        ledger = [{"id": "I-001", "first_round": 1, "title": "x", "severity": "kritik", "category": "c",
                   "status": "cozuldu", "history": [{"round": 1}]}]
        ed = json.loads(editor([item("I-001", "kritik", "kabul", ["A-1"], is_new=False)]))
        apply_editor(ledger, 3, ed, {"I-001": "P-01"})
        self.assertEqual(ledger[0]["status"], "acik")
        self.assertTrue(ledger[0]["history"][-1]["reopened"])


class TestFinishReport(LoopBase):
    def test_finish_shows_last_diff_and_remaining_markers(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), review("Hat 3000 metre.", "minor"),
                       review("Hat 3000 metre.", "minor"))
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1", "B-1", "C-1"])])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000 metre", '
                                  '"new": "[YAZAR: gercek uzunluk] metre"}']
        self.assertEqual(self.cont(run_dir), 0)
        text = "\n".join(self.out)
        self.assertIn("Son düzeltmenin diff'i: tur-01/changes.diff", text)
        self.assertIn("+Hat [YAZAR: gercek uzunluk] metre.", text)
        self.assertIn("UYARI: son taslakta 1 [YAZAR] işareti kaldı", text)
        self.assertEqual(self.accept(run_dir), 0)
        summary = (run_dir / "summary.md").read_text(encoding="utf-8")
        self.assertTrue(summary.split("\n")[2].startswith("> **UYARI:**"), "uyari en ustte olmali")
        self.assertIn("> - [YAZAR: gercek uzunluk]", summary)
        # Uygulanmış ama hakemce doğrulanmamış kayıt, "yazar bilgisi eksik" listesine düşmez.
        self.assertIn("## Son düzeltmede uygulandı, hakemlerce doğrulanmadı", summary)
        self.assertNotIn("## Yazar bilgisi olmadan açık bırakıldı", summary)


class TestSilentReviewerFeedback(LoopBase):
    """Bir hakem çalışmanın hiçbir turunda rapor veremezse çalışma bitince ayrıca söylenir (öneri; karar kullanıcıda)."""

    def test_reviewer_without_any_report_is_reported_once_at_finish(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), "json degil", review("Hat 3000 metre.", "minor"))
        self.queues["openai"].append("hala json degil")          # yeniden deneme de bozuk
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1", "C-1"])])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000 metre", "new": "950 metre"}']
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("Hakem geri bildirimi", "\n".join(self.out), "tur sürerken söylenmez")
        self.assertEqual(self.accept(run_dir), 0)
        text = "\n".join(self.out)
        self.assertIn("Hakem geri bildirimi:", text)
        self.assertIn("- openai (", text)
        self.assertIn("bu çalışmanın 1 turunun hiçbirinde rapor veremedi", text)
        self.assertIn("karar sizin", text)
        self.assertNotIn("- gemini (", text)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual([e["id"] for e in meta["silent_reviewers"]], ["openai"])
        summary = (run_dir / "summary.md").read_text(encoding="utf-8")
        self.assertIn("## Hiç rapor vermeyen hakemler", summary)
        from theaipanel.ui import durum
        son = max(int(d.name[4:]) for d in run_dir.glob("tur-*"))
        bilgi = durum.ayrinti(run_dir)
        self.assertEqual(bilgi["tur"], durum.son_rapor_turu(run_dir), "çalışmamış tur gösterilmez")
        self.assertLess(bilgi["tur"], son, "son taslak bir sonraki tur klasöründe")
        self.assertIsNotNone(bilgi["metin"])

    def test_reviewer_that_reported_once_is_not_listed(self):
        from theaipanel.summary import silent_reviewers
        run_dir = self.tmp / "w"
        for n, ok in ((1, False), (2, True), (3, False)):
            d = run_dir / f"tur-{n:02d}"
            d.mkdir(parents=True)
            (d / "mapping.json").write_text(json.dumps({
                "A": {"reviewer": "agy", "adapter": "agy", "ok": ok, "error": None if ok else "HTTP 503"},
                "B": {"reviewer": "kimi", "adapter": "kimi", "ok": False, "error": f"zaman aşımı (tur {n})"}}),
                encoding="utf-8")
        self.assertEqual(silent_reviewers(run_dir), [{"id": "kimi", "adapter": "kimi", "model": None, "rounds": 3,
                                                      "last_error": "zaman aşımı (tur 3)"}])
        self.assertEqual(silent_reviewers(self.tmp / "yok"), [])


class TestQuoteMarkdown(unittest.TestCase):
    def test_backticks_and_emphasis_ignored_on_both_sides(self):
        from theaipanel.quotes import quote_verified
        doc = ("`config`'ten okunan `timeout` değeri `main` içindeki yerel sayaç da "
               "sıfırlanır. **Önbelleksiz (`NO_CACHE`):** Veri *hemen* yazılır. `int *p = ayir(n, \"w\");`")
        self.assertTrue(quote_verified("main içindeki yerel sayaç da sıfırlanır", doc))
        self.assertTrue(quote_verified("Önbelleksiz (NO_CACHE): Veri hemen yazılır.", doc))
        self.assertTrue(quote_verified("**Önbelleksiz** (`NO_CACHE`)", doc))
        self.assertTrue(quote_verified("int *p = ayir(n", doc))
        self.assertFalse(quote_verified("main içindeki genel sayaç", doc))

    def test_code_spans_in_list_quote(self):
        from theaipanel.quotes import quote_verified
        doc = "`open`, `read`, `write` gibi `<io.h>` işlevleri, birçok sistemde"
        self.assertTrue(quote_verified("open, read, write gibi <io.h> işlevleri", doc))


class TestOscillationRejected(unittest.TestCase):
    def test_rejecting_oscillation_keeps_fix_resolved(self):
        from theaipanel.ledger import apply_user
        ledger = [{"id": "I-001", "first_round": 1, "title": "x", "severity": "major", "category": "c",
                   "status": "beklemede", "history": [{"round": 1, "user_decision": "kabul"},
                                                      {"round": 2, "oscillation": True}]}]
        apply_user(ledger, 2, [{"ledger_id": "I-001", "decision": "ret", "note": "geri alma reddedildi"}])
        self.assertEqual(ledger[0]["status"], "cozuldu")
        self.assertTrue(ledger[0]["history"][-1]["oscillation_rejected"])

    def test_rejecting_normal_item_still_rejects(self):
        from theaipanel.ledger import apply_user
        ledger = [{"id": "I-002", "first_round": 1, "title": "x", "severity": "minor", "category": "c",
                   "status": "beklemede", "history": [{"round": 1}]}]
        apply_user(ledger, 1, [{"ledger_id": "I-002", "decision": "ret"}])
        self.assertEqual(ledger[0]["status"], "reddedildi")


class TestQuoteMarkers(unittest.TestCase):
    def test_markers_ignored_on_both_sides(self):
        from theaipanel.quotes import author_markers, quote_verified
        doc = "Ust sinir 127'dir; bu deger, kayit 41 [YAZAR: kalici mi?] dahil en yuksek numarayi kapsar."
        self.assertTrue(quote_verified("kayit 41 dahil en yuksek numarayi", doc))
        self.assertTrue(quote_verified("kayit 41 [YAZAR: baska not] dahil en yuksek", doc))
        self.assertFalse(quote_verified("kayit 42 dahil", doc))
        self.assertEqual(author_markers(doc), ["[YAZAR: kalici mi?]"])


class TestAwaitingAuthor(LoopBase):
    def start_waiting(self):
        """Tur 1: tek major yazar bilgisi istiyor (boş bırakılıyor), bir minor normal."""
        self.reviewers(review("Hat 3000 metre."), review("Toplam 21 cihaz.", "minor"), review("Hat 3000 metre."))
        self.queues["editor"] = [editor([
            item("I-001", "major", "kabul", ["A-1", "C-1"], question="Genisleme sonrasi hat uzunlugu kac metre?"),
            item("I-002", "minor", "kabul", ["B-1"])])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "21", "new": "26"}']
        self.assertEqual(self.cont(run_dir), 0)
        return run_dir

    def test_waits_without_new_round_then_resumes(self):
        run_dir = self.start_waiting()
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual([w["ledger_id"] for w in meta["awaiting_author"]["items"]], ["I-001"])
        self.assertFalse((run_dir / "tur-02" / "mapping.json").exists(), "yeni hakem turu baslamamali")
        prompt = (run_dir / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8")
        self.assertIn("(I-002)", prompt)
        self.assertNotIn("(I-001)", prompt, "bekleyen madde uygulanmamali")
        self.assertIn("Toplam 26 cihaz.", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertIn("Genisleme sonrasi hat uzunlugu kac metre?", "\n".join(self.out))
        self.assertIn("yazar bilgisi bekleniyor", (run_dir / "summary.md").read_text(encoding="utf-8"))
        ledger = json.loads((run_dir / "ledger.json").read_text(encoding="utf-8"))
        self.assertEqual(ledger[0]["status"], "acik")
        self.assertTrue(ledger[0]["history"][0]["awaiting_author"])
        self.assertFalse(json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))["stop_after_user"]["stop"],
                         "bekleyen kayit durma kuralini saglanmis saymaz")

        # Bilgi girilmeden continue: hiçbir çağrı yapılmaz (kuyruklar boş), liste yeniden basılır.
        self.out.clear()
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn("Yazar bilgisi bekleniyor", "\n".join(self.out))

        # Bilgi girilince: yalnızca bekleyen madde revize edilir, sonra normal akış (tur 2).
        d = self.decisions(run_dir, 1)
        next(p for p in d["plan"] if p["ledger_id"] == "I-001")["author_input"] = "Yaklasik 1050 m."
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}']
        clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
        self.reviewers(clean, clean, clean)
        self.queues["editor"] = [editor([], resolved=["I-001", "I-002"])]
        self.assertEqual(self.cont(run_dir), 0)
        extra = (run_dir / "tur-01" / "prompts" / "reviser-yazar1.md").read_text(encoding="utf-8")
        self.assertIn("(I-001)", extra)
        self.assertIn("Yaklasik 1050 m.", extra)
        self.assertNotIn("(I-002)", extra, "onceden uygulanan madde tekrar uygulanmamali")
        self.assertIn("-Hat 3000 metre.", (run_dir / "tur-01" / "changes-yazar1.diff").read_text(encoding="utf-8"))
        self.assertIn("Hat 1200 metre.", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertNotIn("awaiting_author", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))
        self.assertTrue((run_dir / "tur-02" / "editor.json").exists(), "normal akisa donmeli")
        self.assertIn("SAĞLANDI", (run_dir / "tur-02" / "editor.md").read_text(encoding="utf-8"))

    def test_not_waiting_when_another_blocking_item_is_open(self):
        self.reviewers(review("Hat 3000 metre."), review("Toplam 21 cihaz."), review("Hat 3000 metre."))
        self.queues["editor"] = [editor([
            item("I-001", "major", "kabul", ["A-1", "C-1"], question="Uzunluk?"),
            item("I-002", "major", "kabul", ["B-1"])])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "21", "new": "26"}']
        clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
        self.reviewers(clean, clean, clean)
        self.queues["editor"] = [editor([], resolved=["I-002"])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("awaiting_author", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))
        self.assertTrue((run_dir / "tur-02" / "mapping.json").exists())

    def test_finish_with_open_items(self):
        run_dir = self.start_waiting()
        self.assertEqual(loop.finish_run(run_dir, self.cfg, out=self.out.append), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("panel finish", meta["finish_reason"])
        self.assertEqual(meta["final_draft"], "tur-02/draft.md")
        self.assertNotIn("awaiting_author", meta)
        summary = (run_dir / "summary.md").read_text(encoding="utf-8")
        self.assertIn("## Yazar bilgisi olmadan açık bırakıldı", summary)
        self.assertIn("I-001 [önemli, açık]", summary)
        self.assertIn("Genisleme sonrasi hat uzunlugu kac metre?", summary)
        self.assertEqual(self.cont(run_dir), 0, "bitmis run'da continue yalnizca ozeti basar")


if __name__ == "__main__":
    unittest.main()
