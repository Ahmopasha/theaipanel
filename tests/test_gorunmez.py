"""Görünmez karakter uyarısı: neyin uyarıldığı, neyin uyarılmadığı ve onayın tam olarak uyarılan metne bağlı olması."""
import contextlib
import io
import json
import time
import unittest

from theaipanel import gorunmez
from theaipanel.guard import check_inputs
from tests.test_ui_sunucu import SunucuTabani

GIZLI = "Çay demlenir.\u200b\nSuyu\u202e ısıtın.\u202c\nBitti\U000e0041\U000e0042.\n"


class Algilama(unittest.TestCase):
    def test_hidden_characters_are_found_with_line_numbers(self):
        for ad, metin, satir, kod in [
            ("sıfır genişlikli boşluk", "a\nb\u200bc", 2, 0x200B), ("yön çevirme", "a\u202eb", 1, 0x202E),
            ("yön yalıtımı", "x\r\ny\rz\u2066", 3, 0x2066), ("etiket", "a\U000e0068", 1, 0xE0068),
            ("ortada BOM", "a\ufeffb", 1, 0xFEFF), ("Latin harfleri arasında ZWJ", "a\u200db", 1, 0x200D),
            ("Latin harfleri arasında ZWNJ", "a\u200cb", 1, 0x200C), ("sözcük birleştirici", "a\u2060b", 1, 0x2060),
            ("sağdan sola yazı yokken yön işareti", "a\u200eb", 1, 0x200E), ("denetim karakteri", "a\x08b", 1, 8),
            ("boş Hangul", "a\u3164b", 1, 0x3164), ("art arda görünüş seçici", "🙂\ufe01\ufe02", 1, 0xFE02),
            ("emojiye eklenmiş görünüş seçici", "🙂\U000e0110", 1, 0xE0110),
            ("bilinmeyen bölge bayrağı", "🏴\U000e0041\U000e007f", 1, 0xE0041),
        ]:
            with self.subTest(ad=ad):
                self.assertIn((satir, kod), gorunmez.bul(metin))

    def test_ordinary_text_is_not_reported(self):
        for ad, metin in {
            "dosya başında BOM": "\ufeffMerhaba", "aile emojisi": "👨\u200d👩\u200d👧 ve 👩🏽\u200d🚀",
            "oklu emoji": "🙂\u200d↔\ufe0f", "gökkuşağı bayrağı": "🏳\ufe0f\u200d🌈", "tuş emojisi": "1\ufe0f\u20e3",
            "Farsça ZWNJ": "می\u200cخواهم", "Hintçe ZWJ": "क्\u200dष", "Tayca ZWSP": "ไทย\u200bไทย",
            "İbranice satırda yön işareti": "שלום \u200e(a)", "Galler bayrağı":
                "🏴\U000e0067\U000e0062\U000e0077\U000e006c\U000e0073\U000e007f",
            "bölünmez boşluk": "10\u00a0km, 5\u202fm", "isteğe bağlı tire": "değer\u00adlendirme",
            "sekme ve satır sonları": "a\tb\r\nc\rd\x0b\x0c", "Kanji türevi": "葛\U000e0100", "Braille": "⠓⠀⠓",
            "Türkçe": "İyi günler, ağaç “şöyle” — dedi… naïve e\u0301",
        }.items():
            with self.subTest(ad=ad):
                self.assertEqual(gorunmez.bul(metin), [])

    def test_report_names_characters_but_never_prints_or_decodes_them(self):
        bulgular = gorunmez.tara({"metin": GIZLI, "brief": "temiz"})
        self.assertEqual([b["ad"] for b in bulgular], ["metin"])
        satirlar = "\n".join(gorunmez.satirlar(bulgular, {"metin": "Metin"}))
        self.assertIn("Metin: 5 görünmez karakter", satirlar)
        self.assertIn("1 × sıfır genişlikli boşluk (U+200B) · satır 1", satirlar)
        self.assertIn("2 × gizli etiket karakteri (U+E0000–U+E007F) · satır 3", satirlar)
        self.assertEqual(gorunmez.bul(satirlar), [], "uyarı karakterin kendisini taşımaz")
        self.assertNotIn("AB", satirlar, "saklı metin çözülmez")

    def test_long_line_lists_are_shortened(self):
        satirlar = gorunmez.satirlar(gorunmez.tara({"m": "a\u200b\n" * 25}))
        self.assertIn("25 × ", satirlar[1])
        self.assertTrue(satirlar[1].endswith("9, 10 ve 15 satır daha"), satirlar[1])

    def test_consent_trace_changes_with_the_text(self):
        def iz(m):
            return gorunmez.iz(m, gorunmez.tara(m))
        a = iz({"metin": GIZLI, "brief": "x"})
        self.assertEqual(a, iz({"metin": GIZLI, "brief": "başka ama temiz"}))
        self.assertNotEqual(a, iz({"metin": GIZLI + "ek", "brief": "x"}))

    def test_large_text_is_scanned_quickly(self):
        metin = ("\u200eşu bir satır 👨\u200d👩 " * 50_000) + "\n\u200b"
        t = time.perf_counter()
        self.assertEqual(gorunmez.bul(metin)[-1], (2, 0x200B))
        self.assertLess(time.perf_counter() - t, 5)


class KomutSatiri(unittest.TestCase):
    KAPALI = {"data_guard": {"enabled": False}}

    def sor(self, yanit, metinler=None, **k):
        cikti, sorular = [], []
        sonuc = check_inputs(metinler or {"taslak.md": GIZLI}, self.KAPALI, out=cikti.append,
                             ask=lambda s: (sorular.append(s), yanit)[1], **k)
        return sonuc, "\n".join(cikti), sorular

    def test_asks_even_when_the_data_guard_is_off(self):
        sonuc, cikti, sorular = self.sor("")
        self.assertFalse(sonuc, "boş yanıt hayırdır")
        self.assertIn("taslak.md: 5 görünmez karakter", cikti)
        self.assertEqual(len(sorular), 1)
        self.assertTrue(self.sor("evet")[0])
        self.assertEqual(self.sor("", {"t": "temiz"}), (True, "", []))

    def test_yes_option_prints_the_warning_and_continues(self):
        sonuc, cikti, sorular = self.sor("", assume_yes=True)
        self.assertTrue(sonuc)
        self.assertEqual(sorular, [])
        self.assertIn("GÖRÜNMEZ KARAKTER", cikti)

    def test_text_changed_while_answering_is_not_confirmed(self):
        sonuc, cikti, _s = self.sor("evet", yeniden_oku=lambda: {"taslak.md": GIZLI + "ek"})
        self.assertFalse(sonuc)
        self.assertIn("onay geçersiz", cikti)
        self.assertTrue(self.sor("evet", yeniden_oku=lambda: {"taslak.md": GIZLI})[0])


class WebArayuzu(SunucuTabani):
    def setUp(self):
        super().setUp()
        self.uyg.cfg["data_guard"] = {"enabled": True, "patterns": ["GIZLI-PROJE"]}

    def test_consent_is_bound_to_the_warned_text(self):
        govde = {"ad": "gorunmez", "metin": GIZLI, "brief": "# B\n", "olcut": "genel", "baslat": True}
        kod, r, _ = self.istek("POST", "/api/calismalar", govde)
        self.assertEqual((kod, r.get("kod")), (422, "gorunmez_karakter_onay"), r)
        self.assertIn("metin: 5 görünmez karakter", r["gorunmez_satirlar"])
        self.assertEqual(list(self.works.iterdir()), [], "onaysız istek klasör açmaz")
        for onay in (True, "başka"):
            self.assertEqual(self.istek("POST", "/api/calismalar", {**govde, "gorunmez_onay": onay})[1]["kod"],
                             "gorunmez_karakter_onay")
        onayli = {**govde, "gorunmez_onay": r["gorunmez_izi"], "imza": r["imza"]}
        self.assertEqual(self.istek("POST", "/api/calismalar", onayli)[1]["kod"], "gonderim_onayi", "sıradaki soru")
        degisen = {**govde, "metin": GIZLI + "\u200b", "gorunmez_onay": r["gorunmez_izi"]}
        self.assertEqual(self.istek("POST", "/api/calismalar", degisen)[1]["kod"], "gorunmez_karakter_onay")

    def test_both_questions_are_asked_and_kept_separate(self):
        govde = {"ad": "iki", "metin": GIZLI + "GIZLI-PROJE", "brief": "# B\n", "olcut": "genel", "baslat": True}
        r = self.istek("POST", "/api/calismalar", {**govde, "onay": True})[1]
        self.assertEqual(r["kod"], "gorunmez_karakter_onay", "veri koruma onayı bunu kapsamaz")
        r = self.istek("POST", "/api/calismalar", {**govde, "gorunmez_onay": r["gorunmez_izi"]})[1]
        self.assertEqual(r["kod"], "veri_koruma_onay")

    def test_creating_without_starting_asks_when_the_review_starts(self):
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "sonra", "metin": GIZLI, "brief": "# B\n"})
        self.assertEqual(kod, 201, r)
        self.assertEqual((self.works / r["ad"] / "metin.md").read_text(encoding="utf-8"), GIZLI, "metin değiştirilmez")
        kod, r, _ = self.istek("POST", f"/api/calisma/{r['ad']}/baslat", {"olcut": "genel"})
        self.assertEqual((kod, r["kod"]), (422, "gorunmez_karakter_onay"))

    def test_decisions_are_checked_once_and_the_finish_screen_gets_the_form_link(self):
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "k", "metin": "Çay demlenir.\n", "brief": "# B\n"})
        ad = r["ad"]
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/baslat", {"olcut": "genel", "gonderim_onayi": True})
        self.assertEqual(kod, 202, r)
        self._bekle(r["is"])
        c = self.istek("GET", f"/api/calisma/{ad}")[1]
        self.assertNotIn("ilk_izlenim", c)
        govde = {"round": 1, "user_items": [{"action": "Şunu\u200b düzelt", "severity": "minor"}]}
        kod, r, _ = self.kararlari_kaydet(ad, govde)
        self.assertEqual((kod, r["kod"]), (422, "gorunmez_karakter_onay"), r)
        self.assertTrue(r["gorunmez_satirlar"][0].startswith("kararlar: 1 "))
        kod, r, _ = self.kararlari_kaydet(ad, {**govde, "gorunmez_onay": r["gorunmez_izi"]})
        self.assertEqual(kod, 200, r)
        # Aynı içerik kaydederken onaylandı: devam ederken yeniden sorulmaz.
        from theaipanel.hizmet.calismalar import karar_veri_korumasi
        self.assertTrue(karar_veri_korumasi(self.works / ad, self.uyg.cfg, {}))
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/bitir", {"niyet": "acik_maddelerle"})
        self.assertEqual(kod, 202, r)
        son = self._bekle(r["is"])
        self.assertNotIn("ilk-izlenim", json.dumps(son["satirlar"]), "satır iş günlüğünde değil, bitiş ekranında")
        c = self.istek("GET", f"/api/calisma/{ad}")[1]
        self.assertEqual(c["durum"], "bitti")
        self.assertTrue(c["ilk_izlenim"].endswith("template=ilk-izlenim.yml"))

    def _bekle(self, is_):
        for _x in range(600):
            i = self.istek("GET", f"/api/is/{is_['id']}")[1]
            if i["durum"] != "calisiyor":
                return i
            time.sleep(0.05)
        self.fail("iş bitmedi")


class IlkIzlenimKomutSatiri(SunucuTabani):
    def test_finish_prints_one_line_at_the_end(self):
        from theaipanel import cli
        ad = self.istek("POST", "/api/calismalar", {"ad": "son", "metin": "Çay.\n", "brief": "# B\n"})[1]["ad"]
        cfg = str(self.tmp / "config.yaml")
        ciktilar = {}
        for komut in (["review", ad, "--rubric", "genel", "--yes"], ["finish", ad]):
            cikti = io.StringIO()
            with contextlib.redirect_stdout(cikti):
                self.assertEqual(cli.main(["--config", cfg, *komut]), 0, cikti.getvalue())
            ciktilar[komut[0]] = cikti.getvalue()
        self.assertNotIn("ilk-izlenim", ciktilar["review"])
        self.assertEqual(ciktilar["finish"].count("template=ilk-izlenim.yml"), 1)
        self.assertIn("GitHub hesabı gerekir; kendi metninizi yapıştırmayın", ciktilar["finish"].splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
