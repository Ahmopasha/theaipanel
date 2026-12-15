"""0.11.0 sağlamlık düzeltmeleri: küçük ama kullanıcıyı yanıltabilecek kenar durumları."""
import contextlib
import io
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

import yaml

from theaipanel import cli, conditions, gitops, uygulama


class TestSaglamlik(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-saglam-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)

    def test_init_quotes_an_unusual_works_dir(self):
        hedef = self.tmp / "config.yaml"
        tuhaf = str(self.tmp / "iş: klasör #1")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["init", "--config", str(hedef), "--fake", "--works-dir", tuhaf]), 0)
        self.assertEqual(yaml.safe_load(hedef.read_text(encoding="utf-8"))["works_dir"], tuhaf)

    def test_git_that_hangs_does_not_block_forever(self):
        with uygulama.gecici(git_commit=True), \
                mock.patch.object(gitops.subprocess, "run",
                                  side_effect=subprocess.TimeoutExpired(["git"], gitops.GIT_SURESI)):
            with self.assertRaises(RuntimeError) as h:
                gitops.commit_path(self.tmp, "deneme")
        self.assertIn(str(gitops.GIT_SURESI), str(h.exception))

    def test_verify_records_only_tools_its_tests_exercise(self):
        cfg = {"bins": {"claude": "claude"},
               "reviewers": [{"id": "h1", "adapter": "codex", "enabled": True},
                             {"id": "h2", "adapter": "gemini", "enabled": False}],
               "editor": {"adapter": "claude"}, "reviser": {"adapter": "codex"}}
        self.assertEqual(conditions.sinanan_araclar(cfg), {"codex"}, "yalnız editör olan araç sınanmış sayılmaz")
        cfg["holdout"] = {"adapter": "claude"}
        self.assertEqual(conditions.sinanan_araclar(cfg), {"codex", "claude"})

    def test_runaway_output_is_stopped(self):
        import sys
        from theaipanel.adapters import base
        out, err = self.tmp / "o", self.tmp / "e"
        betik = "import sys\nwhile True: sys.stdout.write('x' * 65536); sys.stdout.flush()"
        with mock.patch.object(base, "CIKTI_SINIRI", 1024 * 1024), mock.patch.object(base, "CIKTI_DENETIM_ARALIGI", 0.05):
            kod, zaman_asimi, _sure, hata = base._spawn([sys.executable, "-c", betik], self.tmp, None, out, err, 30)
        self.assertFalse(zaman_asimi)
        self.assertIn("çıktı sınırı", hata, "sonsuz yazan süreç durduruldu")

    def test_failure_kind_comes_from_the_panel_not_from_message_text(self):
        from theaipanel.adapters import base
        self.assertIs(base.classify_failure("zaman aşımı geçen bir cümle"), base.FailureKind.OTHER)
        self.assertIs(base.classify_failure(base.TurluHata("x", base.FailureKind.FORMAT)), base.FailureKind.FORMAT)
        self.assertIs(base.classify_failure("HTTP 429 rate limit"), base.FailureKind.QUOTA)
        self.assertIs(base.classify_failure("y", base.FailureKind.INTERRUPTED), base.FailureKind.INTERRUPTED)

    def test_work_phase_is_one_field_and_old_run_json_is_read(self):
        from theaipanel import asama
        eski = {"awaiting_reviewers": {"round": 1}, "bitis_asamasi": {"round": 2}}
        self.assertEqual(asama.oku(eski)[0], asama.Asama.HAKEM_EKSIK, "eski kayıt öncelik sırasıyla okunur")
        meta = dict(eski)
        asama.ayarla(meta, asama.Asama.SON_KABUL, {"final_draft": "tur-02/draft.md"})
        self.assertEqual(meta["asama"], "son_kabul")
        self.assertEqual([k for k in asama.BEKLEME_ANAHTARLARI if k in meta], ["awaiting_final_acceptance"])
        asama.ayarla(meta, asama.Asama.TUR)
        self.assertEqual(asama.oku(meta), (asama.Asama.TUR, None))
        with self.assertRaises(ValueError):
            asama.ayarla(meta, asama.Asama.KISALTMA)          # bilgisiz bekleme aşaması olmaz
        self.assertEqual(asama.oku({"finished": "x", "awaiting_decision": {}})[0], asama.Asama.BITTI)

    def test_cli_only_hints_are_dropped_by_type_not_by_text(self):
        from theaipanel.cikti import yonerge
        from theaipanel.hizmet import calismalar
        gorunen = []

        def is_(out, _cfg):
            out("decisions.yaml geçersiz: P-02 kararı 'RET'")      # hata iletisi: dosya adı geçse de gösterilir
            out(yonerge("Düzeltip yeniden çalıştırın: theaipanel continue x"))
            return 4
        (self.tmp / "run.json").write_text("{}", encoding="utf-8")
        calismalar._arayuz_cikisi(self.tmp, is_, {})(gorunen.append)
        self.assertIn("decisions.yaml geçersiz: P-02 kararı 'RET'", gorunen)
        self.assertFalse(any("theaipanel continue" in x for x in gorunen))

    def test_doctor_groups_output_and_names_the_next_step(self):
        from theaipanel import doctor
        sahte = {"adapter": "sahte"}
        cfg = {"_config_path": str(self.tmp / "c.yaml"), "reviewers": [dict(sahte, id="h1", enabled=True)],
               "editor": sahte, "reviser": sahte, "min_reviewers": 1}
        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti):
            doctor.run_doctor(cfg)
        metin = cikti.getvalue()
        self.assertIn("Engel ya da uyarı yok.", metin)
        self.assertIn("Sonraki adım: theaipanel preflight", metin)


if __name__ == "__main__":
    unittest.main()
