"""Eksik bilgi kıyası (kiyas/eksik): örnekler kaynağıyla aynı, anahtar eksiksiz, tablolar doğru hesaplanıyor. Model çağrılmaz."""
import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest import mock

import yaml

KOK = pathlib.Path(__file__).resolve().parent.parent / "kiyas" / "eksik"


def modul(ad):
    spec = importlib.util.spec_from_file_location(f"kiyas_eksik_{ad}", KOK / f"{ad}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@unittest.skipUnless(KOK.is_dir(), "kıyas klasörü yok (paket kurulumu)")
class TestKiyasEksik(unittest.TestCase):
    def test_samples_match_their_source_and_key_covers_every_problem(self):
        uret, anahtar = modul("uret"), yaml.safe_load((KOK / "anahtar.yaml").read_text(encoding="utf-8"))
        adlar = {p.stem for p in (KOK / "kaynak").glob("*.md") if not p.name.endswith(".brief.md")}
        self.assertEqual(set(anahtar), adlar)
        for ad in adlar:
            tam, bozuk = uret.uret((KOK / "kaynak" / f"{ad}.md").read_text(encoding="utf-8"))
            self.assertEqual((KOK / "ornek" / ad / "tam.md").read_text(encoding="utf-8"), tam)
            self.assertEqual((KOK / "ornek" / ad / "metin.md").read_text(encoding="utf-8"), bozuk)
            self.assertLess(len(bozuk), len(tam))
            sorunlar = anahtar[ad]["sorunlar"]
            self.assertEqual(sorted(sorunlar), list(range(1, 11)))
            self.assertTrue(all(s["oz"] and ("iz" in s) == (n <= 6) for n, s in sorunlar.items()))

    def test_every_call_writes_to_its_own_raw_files(self):
        """1 Ocak 2027: aynı anda çalışan okumalar aynı ham dosya adını kullandığı için birbirine karışmıştı."""
        import types
        kos = modul("kos")
        a = types.SimpleNamespace(metinler=None, kosular=[1, 2, 3], araclar=list(kos.HAKEMLER), uc_hak=None)
        adlar = [kos.etiket(is_[3]) for is_ in kos.hakem_isleri({}, a)]
        self.assertEqual(len(adlar), 8 * 3 * 5)
        self.assertEqual(len(set(adlar)), len(adlar))

    def test_tables_are_computed_from_the_scores(self):
        sonuc = modul("sonuc")
        bulur = {"codex": [1, 2, 3], "gemini": [3, 4, 5], "claude": [5, 6, 7], "kimi": [7, 8]}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.multiple(
                sonuc, HAM=pathlib.Path(tmp), HAKEMLIK=pathlib.Path(tmp) / "yok.yaml"):
            for ad in sonuc.METINLER:
                for kosu in sonuc.KOSULAR:
                    esleme = dict(zip("ABCD", bulur))
                    bulgular = [{"id": f"{h}-{i}", "sinif": "sorun", "sorunlar": [n], "oneri": "dogru", "neden": ""}
                                for h, m in esleme.items() for i, n in enumerate(bulur[m], 1)]
                    for p in ("claude", "gemini"):
                        yol = pathlib.Path(tmp) / "puan" / ad / f"{kosu}.{p}.json"
                        yol.parent.mkdir(parents=True, exist_ok=True)
                        yol.write_text(json.dumps({"esleme": esleme, "bulgular": bulgular}), encoding="utf-8")
            c, acik = sonuc.hesapla()
        self.assertEqual(acik, [])
        self.assertEqual(c["model"]["codex"]["silinen"], 0.5)
        self.assertEqual(c["duzen"]["codex + gemini + claude"]["hepsi"], 0.7)
        self.assertEqual(c["duzen"]["4 farklı model"]["hepsi"], 0.8)
        self.assertEqual(c["fark"]["3 farklı model - aynı model × 3"]["fark"], 0.4)

    def test_page_shows_the_numbers_of_the_raw_records(self):
        sonuc, sayfa = modul("sonuc"), KOK.parent.parent / "docs" / "eksik-bilgi-olcumu.md"
        c, acik = sonuc.hesapla()
        self.assertEqual(acik, [])
        metin = sayfa.read_text(encoding="utf-8")
        self.assertEqual(metin.count("<!-- tablo:"), len(sonuc.tablolar(c)))
        self.assertEqual(sonuc.belgeye_yaz(sayfa, c), metin)


if __name__ == "__main__":
    unittest.main()
