"""İyileştirmelerin testleri (sahte adaptörlerle; gerçek model çağrısı yok).

1. Hakemler kullanıcının önceki kararlarını görür ("çalışma kuralları"); diğer raporları görmez.
2. Sürümlü brief güncellemesi (theaipanel brief).
3. Bitişte son kabul adımı (son-kabul.md, awaiting_final_acceptance).
4. decisions.yaml → note revizöre iletilir.
"""
import io
import json
import pathlib
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import brief as brf
from theaipanel import cli, loop, prompts
from theaipanel import round as rnd
from theaipanel.length import check_length
from theaipanel.ledger import reviewer_rules_text

from .test_loop import DOC, LoopBase, editor, item, review

CLEAN = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": ["Net."], "findings": []})
RULES_HEAD = "## Çalışma kuralları"


def entry(lid, title, status, history):
    return {"id": lid, "first_round": 1, "title": title, "severity": "minor", "category": "c",
            "status": status, "history": history}


# --- 1. hakemler kullanıcının kararlarını görür -----------------------------------
class TestReviewerRulesText(unittest.TestCase):
    def test_empty_without_user_decisions(self):
        ledger = [entry("I-001", "Baslik", "acik", [{"round": 1, "editor_decision": "kabul", "rationale": "x"}])]
        self.assertEqual(reviewer_rules_text(ledger, 2), "")
        self.assertEqual(reviewer_rules_text([], 1), "")

    def test_only_rounds_before_n(self):
        ledger = [entry("I-001", "Baslik", "reddedildi",
                        [{"round": 2, "editor_decision": "ret", "rationale": "x", "user_decision": "ret"}])]
        self.assertEqual(reviewer_rules_text(ledger, 2), "", "tur 2'nin kendi karari tur 2 hakemine gitmez")
        self.assertIn("Baslik", reviewer_rules_text(ledger, 3))

    def test_rejection_reason_and_sanitizing(self):
        ledger = [
            entry("I-001", "Notu olan", "reddedildi",
                  [{"round": 1, "editor_decision": "kullaniciya_sor", "rationale": "Editor notu.",
                    "user_decision": "ret", "user_note": "Okurlar bu terimi biliyor."}]),
            entry("I-002", "Editor sordu", "reddedildi",
                  [{"round": 1, "editor_decision": "kullaniciya_sor", "user_decision": "ret",
                    "rationale": "C-7 ve A-4 ayni seyi soyluyor; I-001 ile iliskili. " + "uzun " * 200}]),
            entry("I-003", "Editor kabul etti", "reddedildi",
                  [{"round": 1, "editor_decision": "kabul", "rationale": "Degisiklik gerekli.",
                    "user_decision": "ret"}]),
            {**entry("I-004", "Uzunluk", "acik", [{"round": 1, "user_decision": "ret"}]), "source": "orkestrator"},
        ]
        text = reviewer_rules_text(ledger, 2)
        self.assertIn("- Notu olan (tur 1). Gerekçe: Okurlar bu terimi biliyor.", text)
        self.assertNotIn("Editor notu.", text, "kullanicinin notu varsa o gerekcedir")
        self.assertNotIn("C-7", text)
        self.assertNotIn("A-4", text)
        self.assertIn("I-001 ile iliskili", text, "defter kimlikleri kalir")
        self.assertIn(" ...", text, "uzun gerekce kisaltilir")
        self.assertIn("- Editor kabul etti (tur 1). Gerekçe: yazar belirtmedi", text)
        self.assertNotIn("Degisiklik gerekli.", text, "editorun kabul gerekcesi ret gerekcesi degildir")
        self.assertNotIn("Uzunluk", text, "orkestrator kaydi girmez")
        self.assertIn("Bunları yeniden önerme", text)
        self.assertIn("Yeni kanıt:", text)

    def test_accepted_and_author_input(self):
        ledger = [
            entry("I-001", "Uygulandi", "cozuldu",
                  [{"round": 1, "user_decision": "kabul", "applied": True, "author_input": "Hat 950 metre."}]),
            entry("I-002", "Yazar bekliyor", "acik",
                  [{"round": 1, "user_decision": "kabul", "applied": False, "awaiting_author": True}]),
        ]
        text = reviewer_rules_text(ledger, 2)
        self.assertIn("- Uygulandi (tur 1)", text)
        self.assertNotIn("Yazar bekliyor", text, "uygulanmamis kabul metne islenmis sayilmaz")
        self.assertIn("### Yazarın verdiği bilgiler", text)
        self.assertIn("- Uygulandi: Hat 950 metre.", text)


class TestRenderWithSection(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-prompts-"))
        self.patch = mock.patch.object(prompts, "PROMPTS_DIR", self.tmp)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_inserted_before_severity_heading_without_touching_template(self):
        (self.tmp / "r.md").write_text("Giris {{x}}\n\n## Önem dereceleri\nk\n", encoding="utf-8")
        out = prompts.render_with_section("r", {"x": "1"}, "working_rules", "## Kurallar\n- a\n")
        self.assertEqual(out, "Giris 1\n\n## Kurallar\n- a\n\n## Önem dereceleri\nk\n")
        self.assertEqual(prompts.render_with_section("r", {"x": "1"}, "working_rules", ""),
                         "Giris 1\n\n## Önem dereceleri\nk\n")

    def test_placeholder_used_if_user_adds_it(self):
        (self.tmp / "r.md").write_text("A\n{{working_rules}}\nB\n## Önem dereceleri\n", encoding="utf-8")
        out = prompts.render_with_section("r", {}, "working_rules", "KURAL")
        self.assertEqual(out, "A\nKURAL\nB\n## Önem dereceleri\n")


class TestReviewerSeesUserDecisions(LoopBase):
    def test_round2_prompt_has_rules_but_no_other_reports(self):
        self.reviewers(review("Hat 3000 metre."), review("Toplam 21 cihaz.", "minor"), CLEAN)
        self.queues["editor"] = [editor([
            item("I-001", "major", "kabul", ["A-1"], question="Gercek hat uzunlugu kac metre?"),
            item("I-002", "minor", "kullaniciya_sor", ["B-1"], plan=False)])]
        run_dir = self.start()
        r1 = (run_dir / "tur-01" / "prompts" / "A.md").read_text(encoding="utf-8")
        self.assertNotIn(RULES_HEAD, r1, "tur 1'de karar yok")
        d = self.decisions(run_dir, 1)
        d["plan"][0]["author_input"] = "Hat 950 metre."
        d["ask"][0].update(decision="ret", note="Okur bunu zaten biliyor.")
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "950"}']
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([], resolved=["I-001"])]
        self.assertEqual(self.cont(run_dir), 0)
        for label in "ABC":
            p = (run_dir / "tur-02" / "prompts" / f"{label}.md").read_text(encoding="utf-8")
            self.assertIn(RULES_HEAD, p)
            self.assertIn("- Kayit I-002 (tur 1). Gerekçe: Okur bunu zaten biliyor.", p)
            self.assertIn("- Kayit I-001 (tur 1)", p)
            self.assertIn("- Kayit I-001: Hat 950 metre.", p)
            # Bağımsızlık: diğer hakemlerin bulguları, bulgu kimlikleri ve editör raporu yok.
            for leaked in ("A-1", "B-1", "Sorun.", "Duzelt.", "Gerekce.", "Not.", "kullaniciya_sor"):
                self.assertNotIn(leaked, p)
            self.assertLess(p.index(RULES_HEAD), p.index("## Önem dereceleri"))
            self.assertIn("## Kurallar", p, "istem sablonu oldugu gibi")


# --- 2. sürümlü brief -----------------------------------------------------------------
class TestBriefVersions(LoopBase):
    def setUp(self):
        super().setUp()
        self.patches.append(mock.patch.object(brf, "commit_path", lambda *a, **k: None))
        self.patches[-1].start()

    def write_brief(self, text):
        path = self.tmp / "yeni-brief.md"
        path.write_text(text, encoding="utf-8")
        return path

    def update(self, run_dir, text, reason="Okur tanimi netlesti.", answer=True):
        self.asked = []
        return brf.update_brief(run_dir, self.write_brief(text), reason,
                                lambda q: self.asked.append(q) or answer, out=self.out.append)

    def test_new_version_from_next_round_used_by_all_roles(self):
        (self.tmp / "brief.md").write_text("# Brief\n\nEski amac.\n", encoding="utf-8")
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        self.assertEqual(self.update(run_dir, "# Brief\n\nYeni amac.\n"), 0)
        text = "\n".join(self.out)
        self.assertIn("-Eski amac.", text, "fark gosterilir")
        self.assertIn("+Yeni amac.", text)
        self.assertEqual(self.asked, ["Görev tanımı v2 olarak kaydedilsin mi?"])
        self.assertIn("Geçerli olacağı ilk tur: 2", text)
        inp = run_dir / "input"
        self.assertEqual((inp / "brief.v1.md").read_text(encoding="utf-8"), "# Brief\n\nEski amac.\n", "eski surum korunur")
        self.assertEqual((inp / "brief.v2.md").read_text(encoding="utf-8"), "# Brief\n\nYeni amac.\n")
        self.assertEqual((inp / "brief.md").read_text(encoding="utf-8"), "# Brief\n\nYeni amac.\n")
        self.assertEqual((run_dir / "brief.md").read_text(encoding="utf-8"), "# Brief\n\nYeni amac.\n", "ust kopya da guncel")
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual([(v["version"], v["from_round"]) for v in meta["brief_versions"]], [(1, 1), (2, 2)])
        self.assertEqual(meta["brief_versions"][1]["reason"], "Okur tanimi netlesti.")
        self.assertIn("**görev tanımı:** v2 (tur 2'den itibaren)", (run_dir / "summary.md").read_text(encoding="utf-8"))

        # Tur 1'in kalan adımı (revizör) v1'i, tur 2'nin hakemleri ve editörü v2'yi görür.
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "950"}']
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([], resolved=["I-001"])]
        self.assertEqual(self.cont(run_dir), 0)
        r1 = run_dir / "tur-01" / "prompts"
        r2 = run_dir / "tur-02" / "prompts"
        self.assertIn("Eski amac.", (r1 / "reviser.md").read_text(encoding="utf-8"))
        self.assertNotIn("Yeni amac.", (r1 / "reviser.md").read_text(encoding="utf-8"))
        for f in ("A.md", "B.md", "C.md", "editor.md"):
            self.assertIn("Yeni amac.", (r2 / f).read_text(encoding="utf-8"))
            self.assertNotIn("Eski amac.", (r2 / f).read_text(encoding="utf-8"))

    def test_before_first_reviews_applies_to_round1(self):
        run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, 5, "manual")
        self.assertEqual(self.update(run_dir, "# Brief\n\nBastan duzeltildi.\n"), 0)
        self.assertEqual(brf.brief_path(run_dir, 1), run_dir / "input" / "brief.v2.md")
        self.assertIn("Bastan duzeltildi.", rnd.run_inputs(run_dir, 1)["brief"])

    def test_not_confirmed_or_unchanged_saves_nothing(self):
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        run_dir = self.start()
        before = (run_dir / "run.json").read_text(encoding="utf-8")
        self.assertEqual(self.update(run_dir, "# Brief\n\nBaska.\n", answer=False), 3)
        self.assertEqual(self.update(run_dir, "# Brief\n"), 2)
        self.assertIn("aynı; bir şey kaydedilmedi", self.out[-1])
        self.assertEqual(self.update(run_dir, "# Brief\n\nBaska.\n", reason="  "), 2)
        self.assertEqual((run_dir / "run.json").read_text(encoding="utf-8"), before)
        self.assertFalse((run_dir / "input" / "brief.v1.md").exists())
        self.assertEqual((run_dir / "input" / "brief.md").read_text(encoding="utf-8"), "# Brief\n")

    def test_word_limit_change_updates_limit_per_round(self):
        (self.tmp / "brief.md").write_text("# Brief\n\nUzunluk sınırı: 5 kelime\n", encoding="utf-8")
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        run_dir = self.start()
        self.assertEqual(self.update(run_dir, "# Brief\n\nUzunluk sınırı: 100 kelime\n"), 0)
        self.assertIn("Uzunluk sınırı değişiyor: 5 → 100 kelime", "\n".join(self.out))
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["word_limit"], 100)
        self.assertEqual(brf.word_limit_for_round(meta, 1), 5, "tur 1 eski sinirla tamamlanir")
        self.assertEqual(brf.word_limit_for_round(meta, 2), 100)
        self.assertEqual(brf.word_limit_for_round({"word_limit": 7}, 3), 7, "eski calismalar")

    def test_removed_limit_resolves_length_record(self):
        ledger = []
        check_length(ledger, 1, 20, 10, "I-001")
        self.assertEqual(ledger[0]["status"], "acik")
        self.assertIsNone(check_length(ledger, 2, 20, None, "I-002"))
        self.assertEqual(ledger[0]["status"], "cozuldu", "sinir kalkinca kayit durma kuralini tutmamali")

    def test_cli_requires_confirmation_when_not_interactive(self):
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor([])]
        run_dir = self.start()
        new = self.write_brief("# Brief\n\nCLI.\n")
        buf = io.StringIO()
        with mock.patch("sys.stdin.isatty", return_value=False), redirect_stdout(buf):
            self.assertEqual(cli.main(["brief", str(run_dir), str(new), "--gerekce", "x"]), 3)
            self.assertIn("--confirm", buf.getvalue())
            self.assertEqual(cli.main(["brief", str(run_dir), str(new), "--gerekce", "x", "--onayla"]), 0)
        self.assertEqual((run_dir / "input" / "brief.v2.md").read_text(encoding="utf-8"), "# Brief\n\nCLI.\n")


# --- 3. bitişte son kabul -------------------------------------------------------------
class TestFinalAcceptance(LoopBase):
    PROTECT = ('<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 21 cihaz var ve hepsi calisiyor.", '
               '"report": "P-01: uygulandi\\nP-01 cümle: «Toplam 21 cihaz var ve hepsi calisiyor.»"}')

    def stop_after_round1(self, gate="manual", brief="# Brief\n"):
        (self.tmp / "brief.md").write_text(brief, encoding="utf-8")
        self.reviewers(review("Toplam 21 cihaz.", "minor"), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        run_dir = self.start(gate=gate)
        self.queues["reviser"] = [self.PROTECT]
        return run_dir

    def test_manual_gate_waits_for_acceptance(self):
        run_dir = self.stop_after_round1()
        self.assertEqual(self.cont(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertNotIn("finished", meta)
        self.assertEqual(meta["awaiting_final_acceptance"]["final_draft"], "tur-02/draft.md")
        self.assertIn("durma kuralı tur 1", meta["awaiting_final_acceptance"]["reason"])
        self.assertFalse((run_dir / "son-metin.md").exists())
        text = "\n".join(self.out)
        self.assertIn("Son kabul bekleniyor", text)
        self.assertIn("theaipanel finish", text)
        review_md = (run_dir / "son-kabul.md").read_text(encoding="utf-8")
        self.assertIn("## 1. Son düzeltme (onaylı maddeler)", review_md)
        self.assertIn("+Toplam 21 cihaz var ve hepsi calisiyor.", review_md)
        self.assertIn("-Toplam 21 cihaz.", review_md)
        self.assertIn("Kısaltma yapılmadı.", review_md)
        self.assertIn("| metinde | P-01 | 1 | «Toplam 21 cihaz var ve hepsi calisiyor.» |", review_md)
        self.assertIn("son kabul bekleniyor", (run_dir / "summary.md").read_text(encoding="utf-8"))

        # continue yalnızca mesajı yeniden basar; run bitmez.
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("finished", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))

        self.assertEqual(loop.finish_run(run_dir, self.cfg, out=self.out.append), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("durma kuralı tur 1", meta["finish_reason"], "panelin bitis nedeni korunur")
        self.assertIn("final_accepted", meta)
        self.assertNotIn("awaiting_final_acceptance", meta)
        self.assertEqual((run_dir / "son-metin.md").read_text(encoding="utf-8"),
                         (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertIn("**Durum:** bitti", (run_dir / "summary.md").read_text(encoding="utf-8"))

    def test_shortening_diff_and_protected_status_in_review(self):
        run_dir = self.stop_after_round1(brief="# Brief\n\nUzunluk sınırı: 10 kelime\n")  # 8 → 12 kelime
        self.queues["reviser"] = [self.PROTECT,
                                  '<replace>{"file": "not.md", "old": "Hat 3000 metre.\\n", "new": ""}']
        self.assertEqual(self.cont(run_dir), 0)
        self.assertNotIn("finished", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))
        review_md = (run_dir / "son-kabul.md").read_text(encoding="utf-8")
        self.assertIn("tur-01/changes-bitis.diff` — bitiş kısaltması (otomatik) — 12 → 9 kelime", review_md)
        self.assertIn("-Hat 3000 metre.", review_md.split("## 2. Kısaltma")[1])
        self.assertIn("| metinde | P-01 |", review_md)
        self.assertIn("(9 kelime, sınır 10)", review_md)

    def test_lost_protected_sentence_is_flagged(self):
        run_dir = self.stop_after_round1()
        self.assertEqual(self.cont(run_dir), 0)
        draft = run_dir / "tur-02" / "draft.md"
        draft.write_text(DOC, encoding="utf-8")       # korunan cümle sonradan kayboldu
        path = loop.write_final_review(run_dir, draft, "deneme")
        self.assertIn("| **EKSİK** | P-01 |", path.read_text(encoding="utf-8"))

    def test_auto_gate_finishes_directly(self):
        self.reviewers(review("Toplam 21 cihaz.", "minor"), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        self.queues["reviser"] = [self.PROTECT]
        run_dir = self.start(gate="auto")
        self.assertEqual(self.cont(run_dir), 0)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        self.assertIn("finished", meta)
        self.assertNotIn("awaiting_final_acceptance", meta)
        self.assertFalse((run_dir / "son-kabul.md").exists())

    def test_explicit_finish_with_open_items_needs_no_second_step(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        self.assertEqual(loop.finish_run(run_dir, self.cfg, out=self.out.append), 0)
        self.assertIn("finished", json.loads((run_dir / "run.json").read_text(encoding="utf-8")))


# --- 4. note revizöre gider ------------------------------------------------------------
class TestNoteReachesReviser(LoopBase):
    def test_note_in_reviser_prompt_and_header_explains(self):
        self.reviewers(review("Hat 3000 metre.", "minor"), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"]),
                                         item("I-002", "minor", "kullaniciya_sor", ["A-1"])])]
        run_dir = self.start()
        header = (run_dir / "tur-01" / "decisions.yaml").read_text(encoding="utf-8")
        self.assertIn("düzelticiye de 'Yazarın notu' olarak iletilir", header)
        d = self.decisions(run_dir, 1)
        d["plan"][0]["note"] = "Terimi kalin yaz."
        d["ask"][0].update(decision="kabul", note="Kisa tut.")
        d["user_items"] = [{"action": "Basligi degistir.", "note": "Kitabin baslik bicimi."}]
        self.save_decisions(run_dir, 1, d)
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "3000", "new": "950"}']
        self.cont(run_dir)
        prompt = (run_dir / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8")
        for note in ("Terimi kalin yaz.", "Kisa tut.", "Kitabin baslik bicimi."):
            self.assertIn(f"Yazarın notu (uygularken dikkate al): {note}", prompt)


if __name__ == "__main__":
    unittest.main()
