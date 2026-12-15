"""25 Ekim 2026 doğrulamasının bulguları için regresyon testleri (sahte adaptörlerle).

1. İncelenmemiş brief sürümüyle bitiş: panel eski değerlendirmeyle bitmez; yeni sürümle tur açar
   ya da (tur sınırında) açık karar ister. Bitiş sınırı bitirilen turun brief'inden okunur.
2. Brief güncellemesi yarıda kalırsa etkin bağlam değişmez; kopyalar sonradan onarılır.
3. Yarım hakem turu: etiket ataması korunur, tamamlanmış çağrılar yeniden kullanılır, eşlemeyle
   bağlanamayan eski rapor editöre gitmez.
4. Yazar bilgisiyle yapılan ek revizyonun cümlesi korunan listeye girer.
5. Adaptör: beklenmeyen JSON zarfı yeniden denenir; zaman aşımında süreç grubu tümüyle ölür.

27 Ekim 2026 doğrulamasının bulguları:
6. Son kabul beklenirken brief güncellemesi son kabulü geçersiz kılar.
7. Atama yazılmış ama eşleme yazılmamış tur başlamış sayılır; brief'i değişmez.
8. Taslağı yazılmamış tur klasörü etkin tur sayılmaz; önceki turdan devam edilir.
9. Manuel kapıda sorulan kayıt decisions.yaml'dan silinemez; çözülmemiş salınım da ilerleyememe engelidir.
10. Aynı bulgu bir kayıtta reddedilip başka kayıtta kabul edilemez.

28 Ekim 2026 (Gemini kesintileri, ChatGPT ve Gemini incelemeleri):
11. Hakeme özgü yedek model ve zaman aşımı; yedek yalnızca gerekince kurulur.
12. Kota hatasında yeniden denenmez; doğrulama hatası sonraki denemenin istemine eklenir; süre toplanır.
13. agy hata ayrıntısı ve codex'in eski çıktı dosyası.
14. Blok alıntıdaki (> ) cümleler alıntı doğrulamasında ve korunan cümlelerde bulunur.
15. Asgari hakem sayısı (min_reviewers) ve son turdaki doğrulama turu.
"""
import json
import os
import pathlib
import signal
import sys
import time
import unittest
from unittest import mock

from theaipanel import brief as brf
from theaipanel import loop
from theaipanel import round as rnd
from theaipanel.adapters import FakeAdapter, call_with_retry
from theaipanel.adapters.base import _spawn
from theaipanel.shorten import load_protected

from .test_loop import DOC, LoopBase, editor, item, review

CLEAN = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})


class BriefBase(LoopBase):
    def setUp(self):
        super().setUp()
        self.patches.append(mock.patch.object(brf, "commit_path", lambda *a, **k: None))
        self.patches[-1].start()

    def update(self, run_dir, text):
        path = self.tmp / "yeni-brief.md"
        path.write_text(text, encoding="utf-8")
        return brf.update_brief(run_dir, path, "Guncel bilgi", lambda _: True, out=self.out.append)

    def clean_round1(self, max_rounds=5):
        (self.tmp / "brief.md").write_text("# Brief\nESKI_BAGLAM\n", encoding="utf-8")
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        return self.start(max_rounds=max_rounds)

    def meta(self, run_dir):
        return json.loads((run_dir / "run.json").read_text(encoding="utf-8"))


# --- 1. incelenmemiş brief ile bitiş ---------------------------------------------------
class TestPendingBriefAtFinish(BriefBase):
    def test_stop_rule_does_not_finish_with_unreviewed_brief(self):
        run_dir = self.clean_round1()
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_SART\n"), 0)
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        self.assertEqual(self.cont(run_dir), 0)
        meta = self.meta(run_dir)
        self.assertNotIn("awaiting_final_acceptance", meta, "tur 1'in degerlendirmesiyle bitmemeli")
        self.assertTrue((run_dir / "tur-02" / "mapping.json").exists(), "tur 2 yeni brief'le calisir")
        self.assertIn("YENI_SART", (run_dir / "tur-02" / "prompts" / "A.md").read_text(encoding="utf-8"))
        self.assertIn("henüz hiçbir turda incelenmedi", "\n".join(self.out))
        # Tur 2 yeni brief'le temiz: artık bitebilir.
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn("awaiting_final_acceptance", self.meta(run_dir))

    def test_future_limit_not_applied_to_old_round(self):
        run_dir = self.clean_round1()
        self.assertEqual(self.update(run_dir, "# Brief\nYENI\n\n## Uzunluk sınırı (kelime)\n5\n"), 0)
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertFalse((run_dir / "tur-01" / "prompts" / "reviser-bitis1.md").exists(),
                         "tur 1'in sinirsiz brief'iyle bitis kisaltmasi yapilmamali")
        r2 = json.loads((run_dir / "tur-02" / "round.json").read_text(encoding="utf-8"))
        self.assertEqual(r2["length"]["limit"], 5, "yeni sinir yeni brief'i goren turda uygulanir")

    def test_max_rounds_asks_then_finish_is_explicit(self):
        run_dir = self.clean_round1(max_rounds=1)
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_SART\n"), 0)
        self.assertEqual(self.cont(run_dir), 8)
        meta = self.meta(run_dir)
        self.assertNotIn("finished", meta)
        self.assertNotIn("awaiting_final_acceptance", meta)
        self.assertEqual(meta["awaiting_brief_review"]["version"], 2)
        self.assertIn("--brief-round", (run_dir / "summary.md").read_text(encoding="utf-8"))
        self.assertEqual(self.cont(run_dir), 8, "karar verilmeden tekrar continue aynı yerde kalir")
        self.assertEqual(loop.finish_run(run_dir, self.cfg, out=self.out.append), 0)
        meta = self.meta(run_dir)
        self.assertTrue(meta.get("finished"))
        self.assertIn("görev tanımı v2 incelenmeden", meta["finish_reason"])

    def test_max_rounds_extra_round_reviews_new_brief(self):
        run_dir = self.clean_round1(max_rounds=1)
        self.update(run_dir, "# Brief\nYENI_SART\n")
        self.assertEqual(self.cont(run_dir), 8)
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        self.assertEqual(loop.continue_run(run_dir, self.cfg, out=self.out.append, brief_round=True, accept_all=True), 0)
        meta = self.meta(run_dir)
        self.assertEqual(meta["max_rounds"], 2)
        self.assertNotIn("awaiting_brief_review", meta)
        self.assertIn("YENI_SART", (run_dir / "tur-02" / "prompts" / "B.md").read_text(encoding="utf-8"))


# --- 2. brief güncellemesinde kesinti ------------------------------------------------
class TestBriefUpdateInterruption(BriefBase):
    def test_interruption_before_metadata_keeps_active_context(self):
        run_dir = self.clean_round1()
        with mock.patch.object(brf, "write_json", side_effect=OSError("kesinti")):
            with self.assertRaises(OSError):
                self.update(run_dir, "# Brief\nYENI_BAGLAM\n")
        self.assertFalse(self.meta(run_dir).get("brief_versions"))
        self.assertIn("ESKI_BAGLAM", (run_dir / "input" / "brief.md").read_text(encoding="utf-8"))
        self.assertIn("ESKI_BAGLAM", rnd.run_inputs(run_dir, 1)["brief"])
        self.assertIn("ESKI_BAGLAM", brf.brief_path(run_dir, 2).read_text(encoding="utf-8"))
        # Yeniden denemek temiz çalışır.
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_BAGLAM\n"), 0)
        self.assertIn("ESKI_BAGLAM", rnd.run_inputs(run_dir, 1)["brief"])
        self.assertIn("YENI_BAGLAM", brf.brief_path(run_dir, 2).read_text(encoding="utf-8"))

    def test_interruption_after_metadata_is_repaired(self):
        run_dir = self.clean_round1()
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_BAGLAM\n"), 0)
        (run_dir / "input" / "brief.md").write_text("# Brief\nESKI_BAGLAM\n", encoding="utf-8")  # kopya yazılamadan kesildi
        self.assertIn("YENI_BAGLAM", brf.brief_path(run_dir, 2).read_text(encoding="utf-8"), "turlar surum dosyasini okur")
        self.assertTrue(brf.sync_brief_copies(run_dir))
        self.assertIn("YENI_BAGLAM", (run_dir / "input" / "brief.md").read_text(encoding="utf-8"))
        self.assertFalse(brf.sync_brief_copies(run_dir))
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_BAGLAM\n"), 2, "etkin surumle ayni: kayit yok")


# --- 3. yarım hakem turu ----------------------------------------------------------------
class TestInterruptedReviews(LoopBase):
    def setUp(self):
        super().setUp()
        self.run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")
        self.rd = self.run_dir / "tur-01"

    def reverse_labels(self):
        rnd.random.SystemRandom.return_value.shuffle = lambda labels: labels.reverse()

    def test_completed_calls_reused_with_same_labels(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        (self.rd / "mapping.json").unlink()          # eşleme yazılmadan hemen önce kesinti
        self.reverse_labels()                        # yeniden karılsaydı A başka hakeme giderdi
        mapping = rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual(mapping["A"]["reviewer"], "gemini")
        self.assertEqual(rnd.load_reviews(self.rd)["A"]["findings"][0]["quote"], "Hat 3000 metre.")

    def test_only_missing_call_repeated(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        for p in (self.rd / "mapping.json", self.rd / "calls" / "B.json", self.rd / "reviews" / "B.json"):
            p.unlink()                               # B çağrısı tamamlanmadan kesinti
        self.queues["openai"] = [review("Toplam 21 cihaz.")]   # yalnızca B çağrılabilir
        mapping = rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual(self.queues["openai"], [])
        self.assertTrue(all(m["ok"] for m in mapping.values()))
        self.assertEqual(rnd.load_reviews(self.rd)["B"]["findings"][0]["quote"], "Toplam 21 cihaz.")

    def test_unbound_old_report_never_reaches_editor(self):
        # Eski sürümle yarıda kalmış tur: rapor var, ne atama ne eşleme var.
        (self.rd / "reviews").mkdir(parents=True)
        old = rnd.annotate_review("A", json.loads(review("Hat 3000 metre.")), DOC)
        rnd.write_json(self.rd / "reviews" / "A.json", old)
        self.reverse_labels()                        # A=claude
        self.reviewers(CLEAN, CLEAN, "bozuk")
        self.queues["claude"] = ["bozuk", "bozuk"]
        mapping = rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual(mapping["A"]["reviewer"], "claude")
        self.assertFalse(mapping["A"]["ok"])
        self.assertNotIn("A", rnd.load_reviews(self.rd), "baska hakemin eski raporu A diye yuklenmemeli")
        self.assertTrue((self.rd / "raw" / "eski-raporlar" / "A.json").exists(), "eski rapor silinmez, ayrilir")

    def test_load_reviews_ignores_failed_label_file(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        mapping = json.loads((self.rd / "mapping.json").read_text(encoding="utf-8"))
        mapping["A"]["ok"] = False
        rnd.write_json(self.rd / "mapping.json", mapping)
        self.assertNotIn("A", rnd.load_reviews(self.rd))


# --- 4. yazar bilgisi revizyonunda koruma ------------------------------------------------
class TestAuthorInputProtection(LoopBase):
    def test_sentence_from_author_input_is_protected(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"], question="Uzunluk?")])]
        run_dir = self.start()
        self.assertEqual(self.cont(run_dir), 0)
        self.assertTrue(json.loads((run_dir / "run.json").read_text(encoding="utf-8")).get("awaiting_author"))
        doc = self.decisions(run_dir, 1)
        doc["plan"][0]["author_input"] = "Hat 950 metre."
        self.save_decisions(run_dir, 1, doc)
        self.queues["reviser"] = ["<replace>" + json.dumps({
            "file": "not.md", "old": "3000", "new": "950",
            "report": "P-01: uygulandi\nP-01 cümle: «Hat 950 metre.»"})]
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([], resolved=["I-001"])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn("Hat 950 metre.", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertEqual([e["sentence"] for e in load_protected(run_dir)], ["Hat 950 metre."])


# --- 5. adaptör sağlamlığı -----------------------------------------------------------------
class EnvelopeAdapter(FakeAdapter):
    """Gerçek adaptörler gibi zarfın nesne olduğunu varsayar."""

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        data = json.loads(stdout)
        return data.get("result") or "", None, None, None


class TestAdapterRobustness(unittest.TestCase):
    def test_unexpected_envelope_is_retried(self):
        import tempfile
        root = tempfile.mkdtemp(prefix="panel-zarf-")
        ad = EnvelopeAdapter(responses=["[]", '{"result": "TAMAM"}'], isolation_root=root + "/calls")
        res = call_with_retry(ad, "istem", 30, retries=1, raw_dir=root + "/raw")
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.attempts, 2)
        self.assertEqual(res.text, "TAMAM")
        first = EnvelopeAdapter(responses=["[]"], isolation_root=root + "/calls").run("istem", 30, raw_dir=root + "/raw")
        self.assertFalse(first.ok)
        self.assertIn("beklenmeyen çıktı zarfı", first.error)

    @unittest.skipIf(os.name == "nt", "POSIX surec sinyalleri gerekir")
    def test_timeout_kills_child_ignoring_sigterm(self):
        import tempfile
        tmp = tempfile.mkdtemp(prefix="panel-kill-")
        pidfile = os.path.join(tmp, "child.pid")
        child = "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"
        leader = (f"import subprocess,sys,time; p=subprocess.Popen([sys.executable,'-c',{child!r}]); "
                  f"open({pidfile!r},'w',encoding='utf-8').write(str(p.pid)); time.sleep(60)")
        _, timed_out, _, err = _spawn([sys.executable, "-c", leader], tmp, None,
                                      os.path.join(tmp, "o"), os.path.join(tmp, "e"), 1.5)
        self.assertTrue(timed_out)
        self.assertIsNone(err)
        with open(pidfile, encoding="utf-8") as f:
            pid = int(f.read())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            os.kill(pid, signal.SIGKILL)
            self.fail("SIGTERM'i yok sayan alt surec zaman asimindan sonra yasiyor")



# --- 6. son kabul beklenirken brief güncellemesi -----------------------------------------
class TestBriefDuringFinalAcceptance(BriefBase):
    def accepted_round1(self, max_rounds=5):
        run_dir = self.clean_round1(max_rounds=max_rounds)
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn("awaiting_final_acceptance", self.meta(run_dir))
        return run_dir

    def test_update_revokes_acceptance_and_next_round_reviews(self):
        run_dir = self.accepted_round1()
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_SART\n"), 0)
        self.assertIn("son kabul geçersiz olur", "\n".join(self.out))
        meta = self.meta(run_dir)
        self.assertNotIn("awaiting_final_acceptance", meta)
        self.assertEqual(meta["brief_versions"][-1]["from_round"], 2)
        self.assertEqual(meta["revoked_final_acceptance"][0]["revoked_by_brief"], 2)
        self.assertFalse((run_dir / "son-kabul.md").exists())
        self.assertTrue((run_dir / "son-kabul.iptal-v2.md").exists(), "eski rapor silinmez, ayrilir")
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn("YENI_SART", (run_dir / "tur-02" / "prompts" / "C.md").read_text(encoding="utf-8"))

    def test_at_max_rounds_asks_for_explicit_choice(self):
        run_dir = self.accepted_round1(max_rounds=1)
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_SART\n"), 0)
        self.assertEqual(self.meta(run_dir)["awaiting_brief_review"]["version"], 2)
        self.assertEqual(self.cont(run_dir), 8)
        self.assertEqual(loop.finish_run(run_dir, self.cfg, out=self.out.append), 0)
        meta = self.meta(run_dir)
        self.assertIn("görev tanımı v2 incelenmeden", meta["finish_reason"])
        self.assertNotIn("final_accepted", meta, "iptal edilen son kabul kabul verilmis sayilmaz")


# --- 7. atama var, eşleme yok ---------------------------------------------------------------
class TestBriefAfterAssignment(BriefBase):
    def test_assigned_round_keeps_its_brief(self):
        (self.tmp / "brief.md").write_text("# Brief\nESKI_BAGLAM\n", encoding="utf-8")
        run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")
        self.reviewers(CLEAN, CLEAN, CLEAN)
        rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        rd = run_dir / "tur-01"
        (rd / "mapping.json").unlink()                 # eşleme yazılmadan kesinti
        self.assertEqual(self.update(run_dir, "# Brief\nYENI_SART\n"), 0)
        self.assertEqual(self.meta(run_dir)["brief_versions"][-1]["from_round"], 2,
                         "cagrilari baslamis tur yeni brief'i almaz")
        self.queues["editor"] = [editor([])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("YENI_SART", (rd / "prompts" / "editor.md").read_text(encoding="utf-8"),
                         "ayni turun editoru hakemlerle ayni brief'i gorur")

    def test_reuse_requires_same_brief(self):
        run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")
        self.reviewers(CLEAN, CLEAN, CLEAN)
        rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        rd = run_dir / "tur-01"
        (rd / "mapping.json").unlink()
        doc = json.loads((rd / "assignment.json").read_text(encoding="utf-8"))
        doc["brief_sha256"] = "baska"                   # raporlar başka bir brief'le üretilmiş
        rnd.write_json(rd / "assignment.json", doc)
        self.reviewers(CLEAN, CLEAN, CLEAN)
        rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual([self.queues[k] for k in ("gemini", "openai", "claude")], [[], [], []],
                         "brief farkliysa butun hakemler yeniden cagrilir")


# --- 8. yarım hazırlanmış sonraki tur ---------------------------------------------------------
class TestIncompleteNextRound(LoopBase):
    def test_interrupted_draft_write_resumes_from_previous_round(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}']
        real = os.replace

        def fail(src, dst):
            if pathlib.Path(dst).parent.name == "tur-02":
                raise OSError("kesinti")
            return real(src, dst)
        from theaipanel import fs
        with mock.patch.object(fs.os, "replace", fail):
            with self.assertRaises(OSError):
                self.cont(run_dir)
        self.assertTrue((run_dir / "tur-02").exists())
        self.assertFalse((run_dir / "tur-02" / "draft.md").exists())
        self.assertEqual(loop.latest_round(run_dir), 1, "taslagi olmayan tur etkin degil")
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "1200"}']
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([], resolved=["I-001"])]
        self.assertEqual(self.cont(run_dir), 0)
        self.assertIn("Hat 1200 metre.", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertTrue((run_dir / "tur-02" / "mapping.json").exists())


# --- 9. eksik soru ve salınım ------------------------------------------------------------------
class TestMissingAskAndOscillation(LoopBase):
    def osc_round(self, gate="manual"):
        self.reviewers(review("Hat 3000 metre.", "minor"), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "minor", "kullaniciya_sor", ["A-1"], plan=False, osc=True)])]
        return self.start(gate=gate)

    def test_removed_ask_is_rejected(self):
        run_dir = self.osc_round()
        doc = self.decisions(run_dir, 1)
        doc["ask"] = []
        self.save_decisions(run_dir, 1, doc)
        self.assertEqual(self.cont(run_dir), 4)
        self.assertIn("ask listesinde yok", "\n".join(self.out))
        self.assertNotIn("awaiting_final_acceptance", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))

    def test_unresolved_oscillation_stalls_instead_of_finishing(self):
        run_dir = self.osc_round(gate="auto")
        self.assertEqual(self.cont(run_dir), 7)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertNotIn("finished", meta)
        self.assertEqual(meta["awaiting_decision"]["open_blocking"], ["I-001"])
        self.assertIn("salınım", meta["awaiting_decision"]["reason"])


# --- 10. aynı bulgu için karşıt kararlar --------------------------------------------------------
class TestContradictoryFindingFate(unittest.TestCase):
    def setUp(self):
        self.reviews = {"A": rnd.annotate_review("A", json.loads(review("Hat 3000 metre.")), DOC)}

    def test_accept_and_reject_same_finding_is_rejected(self):
        data = json.loads(editor([item("I-001", "major", "kabul", ["A-1"]),
                                  item("I-002", "major", "ret", ["A-1"], plan=False)]))
        err = rnd.editor_validator(self.reviews, [])(data)
        self.assertIsNotNone(err)
        self.assertIn("A-1", err)

    def test_split_into_two_accepted_records_is_allowed(self):
        data = json.loads(editor([item("I-001", "major", "kabul", ["A-1"]),
                                  item("I-002", "minor", "kabul", ["A-1"])]))
        self.assertIsNone(rnd.editor_validator(self.reviews, [])(data))



# --- 11. yedek model ---------------------------------------------------------------------------
class TestReviewerFallback(LoopBase):
    def setUp(self):
        super().setUp()
        self.built = []
        real = self.make

        def make(entry, cfg):
            self.built.append((entry.get("id"), entry.get("model")))
            if self.primary_error and entry.get("id") == "gemini" and entry.get("model") != "gemini-4-argon-medium":
                return ErrorAdapter(self.primary_error, isolation_root=cfg["isolation_root"], model="fake-high")
            return real(entry, cfg)
        self.primary_error = None
        self.patches.append(mock.patch.object(rnd, "make_adapter", make))
        self.patches[-1].start()
        for r in self.cfg["reviewers"]:
            if r["id"] == "gemini":
                r.update(fallback_model="gemini-4-argon-medium", timeout=900)
        self.run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")

    def test_second_attempt_uses_fallback_model(self):
        self.primary_error = "agy durum: ERROR — The stream was interrupted.; print timeout after 14m37s"
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        mapping = rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        a = mapping["A"]
        self.assertEqual([x["outcome"] for x in a["attempt_log"]], ["kesinti", "tamam"])
        self.assertEqual(a["attempt_log"][0]["model"], "fake-high")
        self.assertTrue(a["ok"])
        self.assertTrue(a["fallback_used"])
        self.assertEqual(a["attempts"], 2)
        self.assertEqual(len(a["attempt_durations"]), 2)
        self.assertIn(("gemini", "gemini-4-argon-medium"), self.built)
        self.assertIn("yedek model", "\n".join(self.out))

    def test_format_error_does_not_use_fallback(self):
        self.reviewers("bozuk", CLEAN, CLEAN)
        self.queues["gemini"].append(CLEAN)
        mapping = rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual(mapping["A"]["attempts"], 3)     # aynı model iki kez bozuk → son çare yedek
        self.assertEqual([x["outcome"] for x in mapping["A"]["attempt_log"]], ["bicim", "bicim", "tamam"])
        self.assertTrue(mapping["A"]["fallback_used"])

    def test_fallback_report_flagged_in_reports(self):
        self.primary_error = "agy durum: ERROR — The stream was interrupted."
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        rnd.run_editor(self.run_dir, 1, self.cfg, out=self.out.append)
        md = (self.run_dir / "tur-01" / "editor.md").read_text(encoding="utf-8")
        self.assertIn("olağan dışı çağrılar: A: yedek model, kısa yanıt", md)
        self.assertIn("kabul (yedek model, kısa yanıt)", md)
        self.assertIn("olağan dışı denemeler", md)
        self.assertIn("1) fake-high", md)
        self.assertIn("kesinti", md)
        from theaipanel.summary import write_summary
        summary = write_summary(self.run_dir)
        self.assertIn("gemini: kabul (yedek model, kısa yanıt)", summary)
        self.assertIn("Hakem çağrılarının niteliği", summary)

    def test_failed_fallback_never_reads_as_verdict(self):
        self.primary_error = "agy durum: ERROR — The stream was interrupted."
        self.reviewers("bozuk", CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        mapping = rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        self.assertFalse(mapping["A"]["ok"])
        self.assertEqual(mapping["A"]["attempts"], 3)
        rnd.run_editor(self.run_dir, 1, self.cfg, out=self.out.append)
        md = (self.run_dir / "tur-01" / "editor.md").read_text(encoding="utf-8")
        self.assertIn("2/3 geldi (eksik: A)", md)
        self.assertIn("EKSİK:", md)
        self.assertIn("RAPOR YOK, hakem eksik sayıldı", md)
        from theaipanel.summary import write_summary
        self.assertIn("gemini: EKSİK", write_summary(self.run_dir))

    def test_fallback_not_built_when_first_attempt_succeeds(self):
        self.reviewers(CLEAN, CLEAN, CLEAN)
        mapping = rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        self.assertNotIn("fallback_used", mapping["A"])
        self.assertNotIn(("gemini", "gemini-4-argon-medium"), self.built)

    def test_reviewer_specific_timeout(self):
        seen = {}
        real = rnd.call_with_retry

        def spy(adapter, prompt, timeout, **kw):
            seen[adapter.model] = timeout
            return real(adapter, prompt, timeout, **kw)
        self.reviewers(CLEAN, CLEAN, CLEAN)
        with mock.patch.object(rnd, "call_with_retry", spy):
            rnd.run_reviews(self.run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual(seen["fake-gemini"], 900)
        self.assertEqual(seen["fake-openai"], self.cfg["timeouts"]["reviewer"])


# --- 12. yeniden deneme davranışı -------------------------------------------------------------------
class ErrorAdapter(FakeAdapter):
    def __init__(self, error, **kw):
        super().__init__(**kw)
        self.error = error

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        return "", None, None, self.error


class TestRetryBehaviour(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="panel-retry-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def test_rate_limit_is_not_retried(self):
        ad = ErrorAdapter("claude hata: 429 You've hit your session limit", isolation_root=str(self.root / "c"))
        res = call_with_retry(ad, "istem", 30, retries=2, raw_dir=self.root / "raw")
        self.assertFalse(res.ok)
        self.assertEqual(res.attempts, 1)
        self.assertEqual(ad.calls, 1)

    def test_other_errors_still_retried_and_durations_summed(self):
        ad = ErrorAdapter("cikis kodu 1", isolation_root=str(self.root / "c"))
        res = call_with_retry(ad, "istem", 30, retries=1, raw_dir=self.root / "raw")
        self.assertEqual(res.attempts, 2)
        self.assertEqual(len(res.attempt_durations), 2)
        self.assertAlmostEqual(res.duration_s, sum(res.attempt_durations), places=1)

    def test_validation_error_is_fed_back(self):
        schema = {"type": "object", "required": ["x"], "properties": {"x": {"type": "integer"}}}
        ad = FakeAdapter(responses=['{"y": 1}', '{"x": 1}'], isolation_root=str(self.root / "c"))
        res = call_with_retry(ad, "istem", 30, schema=schema, retries=1, raw_dir=self.root / "raw")
        self.assertTrue(res.ok, res.error)
        second = (self.root / "raw" / "call.try2.stdin").read_text(encoding="utf-8")
        self.assertIn("ÖNCEKİ DENEME GEÇERSİZDİ", second)
        self.assertIn("'x' is a required property", second)
        self.assertNotIn("ÖNCEKİ DENEME", (self.root / "raw" / "call.try1.stdin").read_text(encoding="utf-8"))


class ScriptedAdapter(FakeAdapter):
    """errors[i] doluysa i. çağrı o hatayla biter; değilse responses'taki yanıtı verir."""

    def __init__(self, errors, **kw):
        super().__init__(**kw)
        self.errors = errors
        self.seen = 0

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        err = self.errors[min(self.seen, len(self.errors) - 1)]
        self.seen += 1
        return ("", None, None, err) if err else (stdout, None, None, None)


class TestRetryPolicy(unittest.TestCase):
    STREAM = "agy durum: ERROR — The stream was interrupted.; print timeout after 14m37s"
    schema = {"type": "object", "required": ["x"], "properties": {"x": {"type": "integer"}}}

    def setUp(self):
        import tempfile
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="panel-politika-"))
        self.raw = self.root / "raw"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def ad(self, *responses, model="yedek"):
        return FakeAdapter(responses=list(responses), model=model, isolation_root=str(self.root / "c"))

    def stream(self, *errors, model="birincil", responses=('{"x": 1}',)):
        return ScriptedAdapter(list(errors) or [self.STREAM], responses=list(responses), model=model,
                               isolation_root=str(self.root / "c"))

    def call(self, adapter, fallback=None, retries=1):
        return call_with_retry(adapter, "istem", 30, schema=self.schema, retries=retries, raw_dir=self.raw,
                               fallback=fallback)

    def stdin(self, n):
        return (self.raw / f"call.try{n}.stdin").read_text(encoding="utf-8")

    def outcomes(self, res):
        return [a["outcome"] for a in res.attempt_log]

    def test_interruption_goes_to_fallback_without_note(self):
        res = self.call(self.stream(), fallback=self.ad('{"x": 1}'))
        self.assertTrue(res.ok, res.error)
        self.assertTrue(res.fallback_used)
        self.assertEqual(self.outcomes(res), ["kesinti", "tamam"])
        self.assertEqual([a["model"] for a in res.attempt_log], ["birincil", "yedek"])
        self.assertNotIn("ÖNCEKİ DENEME", self.stdin(2))

    def test_fallback_format_error_gets_one_repair_with_note(self):
        fb = self.ad('{"y": 1}', '{"x": 1}')
        res = self.call(self.stream(), fallback=fb)
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.attempts, 3)
        self.assertEqual(fb.calls, 2)
        self.assertEqual(self.outcomes(res), ["kesinti", "bicim", "tamam"])
        self.assertNotIn("ÖNCEKİ DENEME", self.stdin(2))
        self.assertIn("'x' is a required property", self.stdin(3))

    def test_total_attempts_are_capped(self):
        fb = self.ad('{"y": 1}')
        res = self.call(self.stream(), fallback=fb)
        self.assertFalse(res.ok)
        self.assertEqual(res.attempts, 3)
        self.assertEqual(fb.calls, 2)
        self.assertEqual(len(res.attempt_durations), 3)
        self.assertIn("şema hatası", res.error)

    def test_format_error_retries_same_model_with_note(self):
        primary, fb = self.ad('{"y": 1}', '{"x": 1}', model="birincil"), self.ad('{"x": 1}')
        res = self.call(primary, fallback=fb)
        self.assertTrue(res.ok, res.error)
        self.assertFalse(res.fallback_used)
        self.assertEqual(fb.calls, 0)
        self.assertIn("ÖNCEKİ DENEME", self.stdin(2))

    def test_format_twice_falls_back_as_last_resort(self):
        primary, fb = self.ad('{"y": 1}', model="birincil"), self.ad('{"x": 1}')
        res = self.call(primary, fallback=fb)
        self.assertTrue(res.ok, res.error)
        self.assertTrue(res.fallback_used)
        self.assertEqual(res.attempts, 3)

    def test_format_then_interruption_still_reaches_fallback(self):
        primary = self.stream(None, self.STREAM, responses=('{"y": 1}',))
        res = self.call(primary, fallback=self.ad('{"x": 1}'))
        self.assertTrue(res.ok, res.error)
        self.assertEqual(self.outcomes(res), ["bicim", "kesinti", "tamam"])

    def test_without_fallback_format_after_interruption_gets_repair(self):
        ad = self.stream(self.STREAM, None, None, responses=('{"y": 1}', '{"y": 1}', '{"x": 1}'))
        res = self.call(ad)
        self.assertTrue(res.ok, res.error)
        self.assertEqual(self.outcomes(res), ["kesinti", "bicim", "tamam"])

    def test_format_twice_without_fallback_stops_at_two(self):
        res = self.call(self.ad('{"y": 1}', model="birincil"))
        self.assertFalse(res.ok)
        self.assertEqual(res.attempts, 2)

    def test_interruption_twice_without_fallback_stops_at_two(self):
        res = self.call(self.stream())
        self.assertFalse(res.ok)
        self.assertEqual(res.attempts, 2)
        self.assertEqual(self.outcomes(res), ["kesinti", "kesinti"])

    def test_auth_error_not_retried(self):
        for error in ("claude hata: OAuth token has expired", "Failed to authenticate", "Not logged in"):
            with self.subTest(error=error):
                res = self.call(self.stream(error), fallback=self.ad('{"x": 1}'))
                self.assertFalse(res.ok)
                self.assertEqual(res.attempts, 1)
                self.assertEqual(self.outcomes(res), ["kimlik"])

    def test_quota_not_retried_even_with_fallback(self):
        fb = self.ad('{"x": 1}')
        res = self.call(self.stream("429 session limit"), fallback=fb)
        self.assertEqual(res.attempts, 1)
        self.assertEqual(fb.calls, 0)
        self.assertEqual(self.outcomes(res), ["kota"])

    def test_retries_zero_means_single_attempt(self):
        res = self.call(self.ad('{"y": 1}', model="birincil"), fallback=self.ad('{"x": 1}'), retries=0)
        self.assertFalse(res.ok)
        self.assertEqual(res.attempts, 1)

    def test_schema_error_text_is_not_classified_as_quota(self):
        schema = {"type": "object", "required": ["quota"], "properties": {"quota": {"type": "integer"}}}
        res = call_with_retry(self.ad('{"y": 1}', '{"quota": 1}', model="birincil"), "istem", 30, schema=schema,
                              retries=1, raw_dir=self.raw)
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.attempts, 2)

    def test_attempt_log_records_thinking_tokens(self):
        class Thinking(FakeAdapter):
            def parse(self, stdout, stderr, exit_code, out_dir, label):
                return stdout, None, {"thinking_tokens": 905}, None
        res = self.call(Thinking(responses=['{"x": 1}'], isolation_root=str(self.root / "c")))
        self.assertEqual(res.attempt_log[0]["thinking_tokens"], 905)
        self.assertNotIn("error", res.attempt_log[0])


class TestReviewJsonTolerance(unittest.TestCase):
    def test_echoed_schema_header_is_ignored(self):
        from theaipanel.jsonx import load_schema, parse_and_validate
        report = {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "review",
                  "verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []}
        data, err = parse_and_validate(json.dumps(report), load_schema("review"))
        self.assertIsNone(err)
        self.assertNotIn("$schema", data)

    def test_real_extra_property_still_rejected(self):
        from theaipanel.jsonx import load_schema, parse_and_validate
        report = {"baska": 1, "verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []}
        _, err = parse_and_validate(json.dumps(report), load_schema("review"))
        self.assertIn("baska", err)

    def test_broken_outer_json_is_reported_as_such(self):
        """Kaçırılmamış tırnak: dış nesne bozuk, iç nesne ayıklanır; hata 'verdict yok' dememeli."""
        from theaipanel.jsonx import load_schema, parse_and_validate
        text = '{"verdict": "kabul", "summary": "bu "ve" yerine", "strengths": [], "findings": [{"severity": "minor"}]}'
        _, err = parse_and_validate(text, load_schema("review"))
        self.assertIn("JSON bozuk", err)
        self.assertIn("satır 1", err)
        self.assertNotIn("required", err)

    def test_prose_before_json_with_braces_still_works(self):
        from theaipanel.jsonx import parse_and_validate
        schema = {"type": "object", "required": ["x"], "properties": {"x": {"type": "integer"}}}
        data, err = parse_and_validate('Not: {bozuk} sonra {"x": 1}', schema)
        self.assertIsNone(err)
        self.assertEqual(data["x"], 1)


class TestReportHelpers(unittest.TestCase):
    def test_flags_and_durations(self):
        from theaipanel.report import attempt_lines, call_flags, durations_text, quick_reply
        full = {"reviewer": "gemini", "ok": True, "attempts": 1, "attempt_durations": [573.0]}
        self.assertEqual(call_flags(full), [])
        self.assertEqual(durations_text(full), "573 sn")
        self.assertEqual(attempt_lines({"A": full}), [])
        fb = {"reviewer": "gemini", "ok": True, "attempts": 2, "fallback_used": True,
              "attempt_durations": [881.7, 22.1],
              "attempt_log": [{"model": "h", "duration_s": 881.7, "outcome": "kesinti"},
                              {"model": "m", "duration_s": 22.1, "outcome": "tamam", "thinking_tokens": 0}]}
        self.assertTrue(quick_reply(fb))
        self.assertEqual(durations_text(fb), "882+22 sn")
        line = attempt_lines({"B": fb})[0]
        self.assertIn("1) h · 882 sn · kesinti", line)
        self.assertIn("2) m · 22 sn · düşünme 0 jeton · tamam", line)
        self.assertIn("(yedek model, kısa yanıt)", line)
        slow = dict(full, attempt_durations=[300.0], fallback_used=True)
        self.assertEqual(call_flags(slow), ["yedek model"])
        self.assertFalse(quick_reply({"ok": False, "attempt_durations": [5.0]}))

    def test_old_mapping_without_log(self):
        from theaipanel.report import attempt_lines, durations_text
        old = {"reviewer": "gemini", "ok": False, "attempts": 2, "duration_s": 910.0}
        self.assertEqual(durations_text(old), "910 sn")
        self.assertIn("RAPOR YOK", attempt_lines({"A": old})[0])


# --- 13. agy hata ayrıntısı, codex eski çıktı ---------------------------------------------------------
class TestAdapterDetails(unittest.TestCase):
    def test_agy_error_detail_and_print_timeout(self):
        from theaipanel.adapters.agy import AgyAdapter
        ad = AgyAdapter("panel-test-ikili-yok", model="gemini-4-argon-high")
        stdout = json.dumps({"status": "ERROR", "response": "",
                             "error": "The stream was interrupted. Please continue the task."})
        _, _, _, err = ad.parse(stdout, "[agy] print timeout after 43m52s with turn in progress", 1,
                                pathlib.Path.cwd(), "A")
        self.assertIn("ERROR", err)
        self.assertIn("stream was interrupted", err)
        self.assertIn("print timeout after 43m52s", err)
        _, _, _, err = ad.parse("[]", "", 0, pathlib.Path.cwd(), "A")
        self.assertIn("beklenmeyen", err)

    def test_codex_stale_last_message_removed(self):
        import tempfile
        from theaipanel.adapters.codex import CodexAdapter
        out = pathlib.Path(tempfile.mkdtemp(prefix="codex-out-"))
        (out / "B.try1.last.txt").write_text("ESKI RAPOR", encoding="utf-8")
        CodexAdapter("panel-test-ikili-yok", model="gpt-6-astra").build("istem", 30, out, out, "B.try1")
        self.assertFalse((out / "B.try1.last.txt").exists())


# --- 14. blok alıntı ----------------------------------------------------------------------------------------
class TestBlockquoteSentences(unittest.TestCase):
    DOC = ("> **Sürüm Notu — 2.0**\n> **2.0 öncesi:** Varsayılan kodlama ASCII'dir; otomatik dönüştürme kuralı\n"
           "> uygulanır (bkz. Kısım 3.4).\n")

    def test_wrapped_quote_lines_match(self):
        from theaipanel.quotes import quote_verified
        from theaipanel.shorten import present
        s = "**2.0 öncesi:** Varsayılan kodlama ASCII'dir; otomatik dönüştürme kuralı uygulanır (bkz. Kısım 3.4)."
        self.assertTrue(quote_verified(s, self.DOC))
        self.assertTrue(present(s, self.DOC))

    def test_code_inside_fence_untouched(self):
        from theaipanel.quotes import quote_verified
        doc = "```c\nint x = a > b;\n> sonraki\n```\n"
        self.assertTrue(quote_verified("> sonraki", doc))


# --- 15. asgari hakem ve doğrulama turu ------------------------------------------------------------------------
class TestQuorumAndVerification(LoopBase):
    def test_below_min_reviewers_stops_before_editor(self):
        self.cfg["min_reviewers"] = 2
        run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")
        self.reviewers(review("Hat 3000 metre."), "bozuk", "bozuk")
        self.queues["openai"].append("bozuk")
        self.queues["claude"].append("bozuk")
        rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual(self.cont(run_dir), 9)
        self.assertFalse((run_dir / "tur-01" / "editor.json").exists())
        self.assertIn("--partial-reviewers", "\n".join(self.out))
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        self.assertEqual(loop.continue_run(run_dir, self.cfg, out=self.out.append, partial_reviewers=True, accept_all=True), 0)
        self.assertTrue((run_dir / "tur-01" / "editor.json").exists())

    def test_verification_round_after_max_rounds(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start(max_rounds=1)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "950"}']
        self.assertEqual(self.cont(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(meta["awaiting_final_acceptance"]["unverified"]), 1)
        self.assertIn("--verify-round", (run_dir / "son-kabul.md").read_text(encoding="utf-8"))
        self.assertIn("hiçbir hakem turunda sınanmadı", "\n".join(self.out))
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([], resolved=["I-001"])]
        self.assertEqual(loop.continue_run(run_dir, self.cfg, out=self.out.append, verify_round=True, accept_all=True), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["max_rounds"], 2)
        self.assertTrue((run_dir / "tur-02" / "mapping.json").exists())
        self.assertTrue((run_dir / "son-kabul.iptal-dogrulama-tur02.md").exists())


if __name__ == "__main__":
    unittest.main()
