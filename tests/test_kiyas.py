"""Tek model ve panel kıyası: scripts/kiyas.py hesabı ve yayımlanan veriyle sayfanın tutarlılığı."""
import importlib.util
import json
import pathlib
import shutil
import tempfile
import unittest

import yaml

KOK = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("kiyas", KOK / "scripts" / "kiyas.py")
kiyas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kiyas)


def _kosu(kok: pathlib.Path, ad: str, hakemler: dict, editor: list[dict], kullanim: list[dict]) -> None:
    """hakemler: etiket → (araç, model, bulgu kimlikleri ya da None = yanıt yok)."""
    d = kok / ad
    (d / "reviews").mkdir(parents=True)
    mapping = {}
    for etiket, (arac, model, bulgular) in hakemler.items():
        mapping[etiket] = {"adapter": arac, "model": model, "ok": bulgular is not None}
        if bulgular is not None:
            (d / "reviews" / f"{etiket}.json").write_text(
                json.dumps({"findings": [{"id": b} for b in bulgular]}), encoding="utf-8")
    (d / "mapping.json").write_text(json.dumps(mapping), encoding="utf-8")
    (d / "editor.json").write_text(json.dumps({"items": editor}), encoding="utf-8")
    (d / "kullanim.jsonl").write_text("\n".join(json.dumps(k) for k in kullanim) + "\n", encoding="utf-8")


class TestKiyasHesabi(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-kiyas-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        _kosu(self.tmp, "kosu-1",
              {"A": ("claude", "m-a", ["A-1", "A-2", "A-3"]), "B": ("codex", "m-b", ["B-1", "B-2"]),
               "C": ("kimi", "m-c", None)},
              [{"ledger_id": "I-001", "decision": "kabul"}, {"ledger_id": "I-002", "decision": "ret"},
               {"ledger_id": "I-003", "decision": "kabul"}],
              [{"etiket": "A.try1", "ok": True, "sure_s": 10}, {"etiket": "B.try1", "ok": True, "sure_s": 30},
               {"etiket": "C.try1", "ok": False, "sure_s": 2}, {"etiket": "C.try2", "ok": False, "sure_s": 2},
               {"etiket": "editor.try1", "ok": True, "sure_s": 20}, {"etiket": "reviser.try1", "ok": True, "sure_s": 5}])
        self.puan = {"kosular": {"kosu-1": {
            "hakemler": {"A": {"A-1": {"anahtar": [1, 2]}, "A-2": {"ek": "geri-yukleme"}, "A-3": {"yanlis": "üslup"}},
                         "B": {"B-1": {"anahtar": [3]}, "B-2": {"tartismali": "sınırda"}}},
            "editor": {"I-001": {"anahtar": [1, 2]}, "I-002": {"anahtar": [3]}, "I-003": {"yanlis": "üslup"}}}}}
        self._yaz()

    def _yaz(self):
        (self.tmp / "puanlama.yaml").write_text(yaml.safe_dump(self.puan, allow_unicode=True), encoding="utf-8")

    def test_duzeyler(self):
        k = kiyas.hesapla(self.tmp)["kosular"][0]
        self.assertEqual(k["hakemler"]["A"]["anahtar"], {1, 2})
        self.assertEqual(k["hakemler"]["A"]["ek"], {"geri-yukleme"})
        self.assertEqual(k["hakemler"]["A"]["yanlis"], 1)
        self.assertFalse(k["hakemler"]["C"]["yanit"])
        self.assertEqual(k["birlesim"]["anahtar"], {1, 2, 3})
        self.assertEqual(k["plan"]["anahtar"], {1, 2}, "editörün reddettiği kayıt plana girmez")
        self.assertEqual(k["plan"]["madde"], 2)
        self.assertEqual(k["plan"]["yanlis"], 1)

    def test_elenen_gercek_sorunlar(self):
        k = kiyas.hesapla(self.tmp)["kosular"][0]
        self.assertEqual(k["elenen"]["anahtar"], {3})
        self.assertEqual(k["elenen"]["acik_ret"]["anahtar"], {3}, "editör açıkça reddetti")
        self.assertEqual(k["elenen"]["ek"], {"geri-yukleme"})
        self.assertEqual(k["elenen"]["acik_ret"]["ek"], set(), "kayıt hiç oluşmadı")

    def test_kaynak(self):
        k = kiyas.kaynak(kiyas.hesapla(self.tmp)["kosular"][0])
        self.assertEqual((k["deneme"], k["basarisiz"]), (6, 2))
        self.assertEqual(k["panel_duvar_s"], 50, "en yavaş hakem + editör")
        self.assertEqual(k["duzeltici_s"], 5)

    def test_eksik_puanlama_hata_verir(self):
        del self.puan["kosular"]["kosu-1"]["hakemler"]["B"]["B-2"]
        self._yaz()
        with self.assertRaises(kiyas.PuanlamaHatasi):
            kiyas.hesapla(self.tmp)

    def test_celisen_sinif_hata_verir(self):
        self.puan["kosular"]["kosu-1"]["hakemler"]["A"]["A-3"] = {"yanlis": "x", "anahtar": [4]}
        self._yaz()
        with self.assertRaises(kiyas.PuanlamaHatasi):
            kiyas.hesapla(self.tmp)

    def test_ornege_gore_sorun_sayisi_ve_kritikler(self):
        """İkinci örnek: bilinen sorun sayısı ve kritik sorunlar puanlama dosyasından gelir."""
        self.puan.update({"anahtar_sayisi": 13, "kritik": [1, 9]})
        self.puan["kosular"]["kosu-1"]["hakemler"]["B"]["B-1"] = {"anahtar": [9, 13]}
        self.puan["kosular"]["kosu-1"]["editor"]["I-002"] = {"anahtar": [9, 13]}
        self._yaz()
        s = kiyas.hesapla(self.tmp)
        self.assertEqual((len(s["anahtar"]), s["kritik"]), (13, (1, 9)))
        tablo = kiyas.tablo(s)
        self.assertIn("| Kim | Bilinen 13 sorundan | Kritik 2'den |", tablo)
        self.assertIn("| Tek hakem: Codex (m-b) | 2 | 1 | 9, 13 |", tablo, "kritik sayısı 1 ve 9'a göre")
        self.assertIn("| 4/13 |", kiyas.ozet_tablo(s))
        self.puan["kosular"]["kosu-1"]["hakemler"]["B"]["B-1"] = {"anahtar": [14]}
        self._yaz()
        with self.assertRaises(kiyas.PuanlamaHatasi):
            kiyas.hesapla(self.tmp)

    def test_uclu_kiyas(self):
        for n, a in ((2, [4]), (3, [1])):
            _kosu(self.tmp, f"kosu-{n}",
                  {"A": ("claude", "m-a", ["A-1"]), "B": ("codex", "m-b", ["B-1"]), "C": ("kimi", "m-c", ["C-1"])},
                  [], [])
            self.puan["kosular"][f"kosu-{n}"] = {
                "hakemler": {"A": {"A-1": {"anahtar": a}}, "B": {"B-1": {"anahtar": [3]}},
                             "C": {"C-1": {"anahtar": [5]}}}, "editor": {}}
        self._yaz()
        s = kiyas.hesapla(self.tmp)
        self.assertEqual(s["modeller"][("claude", "m-a")]["birlesim"], {1, 2, 4})
        self.assertEqual(s["modeller"][("kimi", "m-c")]["kosular"], [None, [5], [5]])
        # Aynı model: yalnız üç koşuda da yanıt verenler (claude 3 sorun, codex 1 sorun); kimi sayılmaz.
        self.assertEqual(s["uclu"]["ayni_model"], {"n": 2, "ortalama": 2.0, "en_az": 1, "en_cok": 3})
        # Farklı modeller: koşu 1'de üç yanıt yok; koşu 2 → {4,3,5}, koşu 3 → {1,3,5}.
        self.assertEqual(s["uclu"]["farkli_modeller"], {"n": 2, "ortalama": 3.0, "en_az": 3, "en_cok": 3})


class TestYayimlananKiyas(unittest.TestCase):
    """Depodaki ham kayıtlar, puanlama ve yayımlanan sayfa birbirini tutmalı."""
    VERI = KOK / "docs" / "kiyas"

    ORNEKLER = (VERI, VERI / "zor")     # ilk örnek (yedekleme notu) ve zor örnek (düzenleme planı)

    def test_puanlama_ham_kayitlarla_tutarli(self):
        for veri in self.ORNEKLER:
            sonuc = kiyas.hesapla(veri)
            self.assertEqual(len(sonuc["kosular"]), 3, veri)
        self.assertEqual(len(kiyas.hesapla(self.VERI / "zor")["anahtar"]), 13)

    def test_sayfadaki_tablolar_hesapla_ayni(self):
        sayfa = (KOK / "docs" / "tek-model-ve-panel.md").read_text(encoding="utf-8")
        for veri in self.ORNEKLER:
            sonuc = kiyas.hesapla(veri)
            for metin in (kiyas.ozet_tablo(sonuc), kiyas.tablo(sonuc), kiyas.kaynak_tablo(sonuc)):
                for satir in metin.splitlines():
                    if satir.startswith("|"):
                        self.assertIn(satir, sayfa)

    def test_cevap_anahtari_istemlere_girmedi(self):
        istemler = [p for veri in self.ORNEKLER for p in veri.glob("kosu-*/prompts/*.md")]
        self.assertTrue(any("zor" in p.parts for p in istemler))
        for istem in istemler:
            metin = istem.read_text(encoding="utf-8")
            self.assertNotIn("Cevap anahtarı", metin, istem)
            self.assertNotIn("hakemlere verilmez", metin, istem)
            self.assertNotIn("Bilerek doğru bırakılan", metin, istem)

    def test_zor_ornegin_anahtarindaki_hesaplar(self):
        """Anahtarın dayandığı sayılar metinden yeniden hesaplanır: yanlış bir anahtarla ölçüm yayımlanmasın."""
        import datetime
        import re
        metin = (self.VERI / "zor" / "ornek" / "metin.md").read_text(encoding="utf-8")
        gider = metin.split("**Gider**")[1].split("**Toplam gider**")[0]
        kalemler = [int(x.replace(".", "")) for x in re.findall(r"\| ([\d.]+) TL \|", gider)]
        self.assertEqual(sum(kalemler), 310_000)
        self.assertIn("| **Toplam gider** | **312.000 TL** |", metin)
        self.assertEqual(datetime.date(2027, 5, 5).weekday(), 2, "5 Mayıs 2027 Çarşamba")
        self.assertIn("5 Mayıs Perşembe", metin)
        self.assertEqual(datetime.date(2027, 5, 8).weekday(), 5, "8 Mayıs 2027 Cumartesi")
        self.assertEqual(datetime.date(2027, 5, 19).weekday(), 2, "19 Mayıs 2027 Çarşamba")


if __name__ == "__main__":
    unittest.main()
