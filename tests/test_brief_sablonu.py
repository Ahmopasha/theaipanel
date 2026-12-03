"""Y7: brief şablonunda "Kalite çıtası" ve "Teslim" başlıkları; istemler bunları kullanır."""
import unittest

from theaipanel.config import PROMPTS_DIR, TEMPLATES_DIR
from theaipanel.length import parse_word_limit


class TestBriefSablonu(unittest.TestCase):
    def test_templates_have_quality_bar_and_delivery(self):
        tr = (TEMPLATES_DIR / "brief.md").read_text(encoding="utf-8")
        en = (TEMPLATES_DIR / "en" / "brief.md").read_text(encoding="utf-8")
        for baslik in ("## Amaç", "## Okur", "## Kalite çıtası", "## Başarısızlık ölçütleri", "## Teslim"):
            self.assertIn(baslik, tr)
        for baslik in ("## Purpose", "## Reader", "## Quality bar", "## Failure criteria", "## Delivery"):
            self.assertIn(baslik, en)
        self.assertLess(tr.index("## Kalite çıtası"), tr.index("## Başarısızlık ölçütleri"))

    def test_length_limit_still_parsed_after_new_headings(self):
        for yol, alt in ((TEMPLATES_DIR / "brief.md", "## Uzunluk sınırı (kelime)"),
                         (TEMPLATES_DIR / "en" / "brief.md", "## Length limit (words)")):
            metin = yol.read_text(encoding="utf-8")
            self.assertIsNone(parse_word_limit(metin), "bos sablon sinir koymaz")
            dolu = metin.split(alt)[0] + alt + "\n\n450\n"
            self.assertEqual(parse_word_limit(dolu), 450)

    def test_prompts_use_the_new_headings(self):
        for yol, beklenen in ((PROMPTS_DIR / "reviewer.md", ("kalite çıtası", "teslim")),
                              (PROMPTS_DIR / "en" / "reviewer.md", ("quality bar", "delivery")),
                              (PROMPTS_DIR / "editor.md", ("teslim",)), (PROMPTS_DIR / "en" / "editor.md", ("delivery",)),
                              (PROMPTS_DIR / "reviser.md", ("teslim",)), (PROMPTS_DIR / "en" / "reviser.md", ("delivery",))):
            metin = yol.read_text(encoding="utf-8").lower()
            for kelime in beklenen:
                self.assertIn(kelime, metin, yol)


if __name__ == "__main__":
    unittest.main()


class TestKullaniciOlcutuTaranir(unittest.TestCase):
    def test_user_rubric_is_returned_for_data_guard_packaged_is_not(self):
        import pathlib, tempfile
        from unittest import mock
        from theaipanel import config, guard
        with tempfile.TemporaryDirectory() as d:
            kendi = pathlib.Path(d)
            (kendi / "kurum.md").write_text("Proje kod adi: GIZLIPROJE\n", encoding="utf-8")
            with mock.patch.object(config, "USER_RUBRICS_DIR", kendi):
                metinler = config.user_rubric_text("kurum")
                self.assertEqual(list(metinler), ["olcut kurum.md"])
                self.assertEqual(config.user_rubric_text("genel"), {})
                self.assertEqual(config.user_rubric_text("../x"), {})
                cikti = []
                ok = guard.check_inputs(metinler, {"data_guard": {"patterns": ["GIZLIPROJE"]}},
                                        ask=lambda *_a: "h", out=cikti.append)
                self.assertFalse(ok)


class TestWebOlcutTaramasi(unittest.TestCase):
    def test_create_and_start_asks_before_sending_protected_rubric(self):
        import pathlib, tempfile
        from unittest import mock
        from theaipanel import config
        from theaipanel import round as rnd
        from theaipanel.ui import api
        with tempfile.TemporaryDirectory() as d:
            kok = pathlib.Path(d)
            (kok / "olcutler").mkdir()
            (kok / "olcutler" / "kurum.md").write_text("Kod adi GIZLIPROJE\n", encoding="utf-8")
            cfg = {"data_guard": {"patterns": ["GIZLIPROJE"]}}
            with mock.patch.object(config, "USER_RUBRICS_DIR", kok / "olcutler"), \
                    mock.patch.object(rnd, "RUNS_DIR", kok / "works"), \
                    mock.patch.object(api, "has_roles", lambda _c: True):
                with self.assertRaises(api.ApiHatasi) as hata:
                    api.yeni_calisma({"ad": "x", "metin": "metin", "brief": "b", "baslat": True, "olcut": "kurum"},
                                     cfg, None)
                self.assertIn("veri koruma", hata.exception.mesaj.lower().replace("data guard", "veri koruma"))
            self.assertFalse((kok / "works").exists() and any((kok / "works").iterdir()),
                             "onay yokken calisma klasoru olusturulmaz")
