"""0.13.0: büyüme payı, çağrı ve süre tahmini, hazır ayarlar, kısa özet, tutarlılık denetimi, Word, demo."""
import base64
import http.client
import io
import json
import os
import pathlib
import re
import shutil
import tempfile
import time
import unittest
import zipfile
from contextlib import redirect_stdout
from unittest import mock

import yaml

from tests.test_loop import LoopBase, editor, item, review
from tests import test_mcp
from tests.test_ui_sunucu import SunucuTabani
from theaipanel import cli, tahmin, tutarlilik, uygulama, word
from theaipanel.config import load_config
from theaipanel.ui import sunucu
from theaipanel.length import budget_note, growth_budget

AYAR = {"words_per_item": 40, "min_ratio": 0.10, "tighten_calls": 1}


class TestBuyumePayi(LoopBase):
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})
    UZUN = " ".join(f"ek{i}" for i in range(60))

    def test_pay_madde_basina_ve_orana_gore_hesaplanir(self):
        self.assertEqual(growth_budget(100, 2, AYAR), 180, "iki madde: 2 × 40")
        self.assertEqual(growth_budget(1000, 1, AYAR), 1100, "uzun metin: %10 daha büyük")
        self.assertIsNone(growth_budget(100, 0, AYAR), "madde yoksa pay yok")
        self.assertIsNone(growth_budget(100, 3, None), "ayar kapalı")
        self.assertEqual(budget_note(100, None, None), "")
        not_ = budget_note(100, 180, 450)
        self.assertIn("en fazla 180 kelime", not_)
        self.assertIn("uzunluk sınırı 450 kelimedir", not_)

    def basla(self):
        self.reviewers(review("Toplam 21 cihaz.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"])])]
        return self.start()

    def sisir(self):
        yeni = f"Toplam 21 cihaz var. {self.UZUN}"
        return ('<replace>' + json.dumps({"file": "not.md", "old": "Toplam 21 cihaz.", "new": yeni,
                                          "report": "P-01: uygulandi\nP-01 cümle: «Toplam 21 cihaz var.»"},
                                         ensure_ascii=False))

    def test_istem_payi_soyler(self):
        run_dir = self.basla()
        self.queues["reviser"] = ['<replace>{"file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 21 cihaz var."}']
        self.cont(run_dir)
        istem = (run_dir / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8")
        self.assertIn("## Uzunluk payı", istem)
        self.assertIn("Taslak şu an 8 kelime", istem)
        self.assertIn("en fazla 48 kelime", istem)
        self.assertIn("yeten en küçük değişiklikle", istem)
        # Yazar bilgisi beklense de kesin yanlış ifade metinde bırakılmaz (22 Aralık 2026 ölçümünden sonra eklendi).
        self.assertIn("Yazar bilgisi beklenen maddede de bilgi gerektirmeyen kısmı uygula", istem)
        self.assertIn("yanına yalnızca not koyma", istem)
        tur = json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))
        self.assertEqual(tur["growth"], {"before": 8, "after": 9, "budget": 48, "items": 1})
        self.assertNotIn("UYARI: düzeltme metni", "\n".join(self.out))

    def test_pay_asilinca_eklenenler_sikilastirilir(self):
        run_dir = self.basla()
        kisalt = '<replace>' + json.dumps({"file": "not.md", "old": f" {self.UZUN}", "new": ""})
        self.queues["reviser"] = [self.sisir(), kisalt]
        self.cont(run_dir)
        cikti = "\n".join(self.out)
        self.assertIn("UYARI: düzeltme metni 8 kelimeden 69 kelimeye çıkardı; 1 madde için pay en fazla 48 kelime.", cikti)
        self.assertIn("eklenenler sıkılaştırıldı, metin şimdi 9 kelime", cikti)
        istem = (run_dir / "tur-01" / "prompts" / "reviser-sikilastirma1.md").read_text(encoding="utf-8")
        self.assertIn("Son düzeltme metni 8 kelimeden 69 kelimeye çıkardı", istem)
        self.assertIn("«Toplam 21 cihaz var.»", istem, "maddeyle eklenen cümle korunur")
        self.assertNotIn("## Uzunluk payı", istem, "sıkılaştırma çağrısında pay bölümü yok")
        tur = json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))
        self.assertEqual(tur["growth"]["tighten"], {"status": "ok", "calls": 1, "words": 9})
        self.assertEqual(tur["growth"]["final"], 9)
        self.assertNotIn("ek59", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        self.assertIn("eklenenler sıkılaştırıldı", (run_dir / "tur-01" / "revision.md").read_text(encoding="utf-8"))

    def test_korunan_cumle_silinirse_sikilastirma_uygulanmaz(self):
        run_dir = self.basla()
        sil = '<replace>' + json.dumps({"file": "not.md", "old": f"Toplam 21 cihaz var. {self.UZUN}", "new": ""})
        self.queues["reviser"] = [self.sisir(), sil]
        self.cont(run_dir)
        cikti = "\n".join(self.out)
        self.assertIn("UYARI: metin düzeltmeden sonra 69 kelime; pay 48 kelimeydi", cikti)
        self.assertIn("Toplam 21 cihaz var.", (run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8"))
        tur = json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))
        self.assertEqual(tur["growth"]["tighten"]["status"], "over_limit", "deneme geri alındı; metin aynı kaldı")
        self.assertEqual(tur["growth"]["final"], 69)

    def test_ayar_sifirsa_yalnizca_uyarir_ve_kapaliysa_hic_bakmaz(self):
        self.cfg["growth"] = dict(AYAR, tighten_calls=0)
        run_dir = self.basla()
        self.queues["reviser"] = [self.sisir()]
        self.cont(run_dir)
        self.assertIn("UYARI: metin düzeltmeden sonra 69 kelime", "\n".join(self.out))
        self.assertEqual(self.queues["reviser"], [], "ek çağrı yapılmadı")

    def test_kapali_ayar(self):
        self.cfg["growth"] = None
        run_dir = self.basla()
        self.queues["reviser"] = [self.sisir()]
        self.cont(run_dir)
        self.assertNotIn("pay", "\n".join(self.out))
        self.assertNotIn("## Uzunluk payı", (run_dir / "tur-01" / "prompts" / "reviser.md").read_text(encoding="utf-8"))
        self.assertNotIn("growth", json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8")))


class TestTahmin(unittest.TestCase):
    CFG = {"reviewers": [{"id": "a", "adapter": "claude", "model": "m1"}, {"id": "b", "adapter": "codex", "model": "m2"},
                         {"id": "c", "adapter": "kimi", "enabled": False}],
           "editor": {"adapter": "claude", "model": "m1"}, "reviser": {"adapter": "codex", "model": "m2"},
           "max_rounds": 3, "timeouts": {"reviewer": 600, "editor": 300, "reviser": 300}}

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-tahmin-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def calisma(self, ad, kayitlar):
        d = self.tmp / ad
        (d / "tur-01").mkdir(parents=True)
        (d / "run.json").write_text("{}", encoding="utf-8")
        (d / "tur-01" / "mapping.json").write_text("{}", encoding="utf-8")
        (d / "kullanim.jsonl").write_text("".join(json.dumps(k) + "\n" for k in kayitlar), encoding="utf-8")

    def test_cagri_sayisi_ayarlardan_gelir_gecmis_yoksa_sure_soylenmez(self):
        t = tahmin.hesapla(self.CFG, self.tmp)
        self.assertEqual((t["hakem"], t["ilk_tur_cagri"], t["tur_cagri"], t["en_cok_cagri"]), (2, 3, 4, 12))
        self.assertIsNone(t["ilk_tur_s"])
        metin = "\n".join(tahmin.satirlar(t))
        self.assertIn("ilk tur 3 model çağrısı (2 hakem ve editör)", metin)
        self.assertIn("en çok 12 çağrı", metin)
        self.assertIn("tahmin verilemiyor", metin)
        self.assertIn("15 dk", metin, "zaman aşımı üst sınırı")
        self.assertEqual(tahmin.hesapla(self.CFG, self.tmp, bagimsiz=True)["en_cok_cagri"], 13)

    def test_sure_onceki_basarili_cagrilarin_ortancasidir(self):
        def k(etiket, adaptor, model, sure, ok=True, **ek):
            return {"etiket": etiket, "adaptor": adaptor, "model": model, "sure_s": sure, "ok": ok, "tur": 1, **ek}
        self.calisma("2026-01-01_a", [k("A.try1", "claude", "m1", 100), k("B.try1", "codex", "m2", 300),
                                      k("B.try2", "codex", "m2", 9999, ok=False), k("editor", "claude", "m1", 60),
                                      k("reviser", "codex", "m2", 40), k("reviser-kisaltma1", "codex", "m2", 5000),
                                      k("A", "codex", "m2", 7000, rol="bagimsiz")])
        self.calisma("2026-01-02_b", [k("A", "claude", "m1", 200), k("B", "codex", "m2", 500),
                                      k("editor", "claude", "m1", 80), k("reviser", "codex", "m2", 60)])
        t = tahmin.hesapla(self.CFG, self.tmp)
        # Hakemler paralel: en yavaş hakemin ortancası (codex 400) + editör (70).
        self.assertEqual(t["ilk_tur_s"], 470)
        self.assertEqual(t["duzeltme_s"], 50)
        self.assertEqual(t["bilinmeyen"], [])
        metin = "\n".join(tahmin.satirlar(t))
        self.assertIn("yaklaşık 7 dk 50 sn", metin)
        self.assertIn("düzeltme yaklaşık 50 sn", metin)
        # Model değiştiyse aynı aracın geçmişi kullanılır; hiç geçmişi olmayan araç tahmini kapatır.
        cfg = dict(self.CFG, editor={"adapter": "claude", "model": "yeni"})
        self.assertEqual(tahmin.hesapla(cfg, self.tmp)["ilk_tur_s"], 470)
        cfg = dict(self.CFG, editor={"adapter": "agy", "model": "x"})
        self.assertIsNone(tahmin.hesapla(cfg, self.tmp)["ilk_tur_s"])
        self.assertEqual(tahmin.hesapla(cfg, self.tmp)["bilinmeyen"], ["editör"])

    def test_gonderim_onayi_ve_komut_satiri_tahmini_gosterir(self):
        from theaipanel.hizmet import calismalar as hz
        with mock.patch.object(uygulama, "_aktif", uygulama.AppContext(self.tmp)):
            kosul = hz.gonderim_kosullari(dict(self.CFG, gate="manual"))
        self.assertIn("Tur sınırı: en çok 3 tur.", kosul)
        self.assertIn("Tahmin: ilk tur 3 model çağrısı", kosul)


def plan_maddesi(pid, lid, soru=None, yanit=None):
    return {"id": pid, "ledger_id": lid, "author_question": soru, "author_input": yanit}


class TestTutarlilik(unittest.TestCase):
    ONCE = "# Yedek\n\nYedekler her gece alınır.\nKopyalar bir süre saklanır.\n"

    def kodlar(self, rapor, maddeler, sonra, once=None):
        return [b["kod"] for b in tutarlilik.denetle(rapor, maddeler, once or self.ONCE, sonra)]

    def test_uyumlu_duzeltme_uyari_vermez(self):
        sonra = self.ONCE.replace("bir süre", "30 gün")
        rapor = "P-01: uygulandi\nP-01 cümle: «Kopyalar 30 gün saklanır.»"
        self.assertEqual(self.kodlar(rapor, [plan_maddesi("P-01", "I-001", "Kaç gün?", "30 gün")], sonra), [])
        # Yanıt yoksa ve not bırakıldıysa da tutarlı.
        notlu = self.ONCE.replace("bir süre", "[YAZAR: Kaç gün?]")
        self.assertEqual(self.kodlar("P-01: uygulandi", [plan_maddesi("P-01", "I-001", "Kaç gün?")], notlu), [])

    def test_yanit_beklenen_maddede_not_birakilmadan_kesin_yazilmasi(self):
        sonra = self.ONCE.replace("bir süre", "90 gün")
        bulgular = tutarlilik.denetle("P-01: uygulandi\nP-01 cümle: «Kopyalar 90 gün saklanır.»",
                                      [plan_maddesi("P-01", "I-004", "Kaç gün saklanacak?")], self.ONCE, sonra)
        self.assertEqual([b["kod"] for b in bulgular], ["yazar_notu_yok"])
        self.assertIn("P-01 (I-004)", bulgular[0]["mesaj"])
        self.assertIn("kesinmiş gibi", bulgular[0]["mesaj"])
        # Düzeltici "uygulanamadı" dediyse beyan ile metin çelişmiyor.
        self.assertEqual(self.kodlar("P-01: uygulanamadi — bilgi yok",
                                     [plan_maddesi("P-01", "I-004", "Kaç gün saklanacak?")], self.ONCE), [])

    def test_onceki_turun_notu_yanitsiz_silinirse(self):
        once = self.ONCE.replace("bir süre", "[YAZAR: Kaç gün?]")
        sonra = once.replace("[YAZAR: Kaç gün?]", "90 gün").replace("her gece", "her gece saat ikide")
        rapor = "P-01: uygulandi\nP-01 cümle: «Yedekler her gece saat ikide alınır.»"
        self.assertEqual(self.kodlar(rapor, [plan_maddesi("P-01", "I-002")], sonra, once), ["yazar_notu_silindi"])
        # Bu turda yanıt verilen bir madde varsa notun silinmesi beklenir.
        self.assertEqual(self.kodlar(rapor, [plan_maddesi("P-01", "I-002", "Kaç gün?", "90")], sonra, once), [])

    def test_celiskili_bilinmeyen_ve_beyansiz(self):
        sonra = self.ONCE.replace("bir süre", "30 gün")
        m = [plan_maddesi("P-01", "I-001")]
        self.assertEqual(self.kodlar("P-01: uygulandi\nP-01: uygulanamadi", m, sonra), ["celiskili_beyan"])
        self.assertEqual(self.kodlar("P-01: uygulandi\nP-07: uygulandi", m, sonra), ["bilinmeyen_madde"])
        self.assertEqual(self.kodlar("P-01: uygulanamadi", m, sonra), ["beyansiz_degisiklik"])
        self.assertEqual(self.kodlar("P-01: uygulanamadi", m, self.ONCE), [], "metin değişmediyse çelişki yok")

    def test_raporlanmayan_eklemeler(self):
        ek = " ".join(f"Bu da plan dışı eklenen {i}. yeni cümledir." for i in range(1, 5))
        sonra = self.ONCE.replace("bir süre", "30 gün") + "\n" + ek + "\n"
        rapor = "P-01: uygulandi\nP-01 cümle: «Kopyalar 30 gün saklanır.»"
        bulgular = tutarlilik.denetle(rapor, [plan_maddesi("P-01", "I-001")], self.ONCE, sonra)
        self.assertEqual([b["kod"] for b in bulgular], ["raporlanmayan_ekleme"])
        self.assertIn("4 yeni cümle", bulgular[0]["mesaj"])
        self.assertIn("«Bu da plan dışı eklenen 1. yeni cümledir.»", bulgular[0]["mesaj"])
        self.assertIn("## Tutarlılık denetimi", "\n".join(tutarlilik.satirlar(bulgular)))
        self.assertEqual(tutarlilik.satirlar([]), [])


class TestTutarlilikDongude(LoopBase):
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})

    def test_uyari_rapora_kayda_ve_son_kabule_yazilir(self):
        self.reviewers(review("Toplam 21 cihaz.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"], question="Kaç cihaz?")])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>' + json.dumps({
            "file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 24 cihaz var.",
            "report": "P-01: uygulandi\nP-01 cümle: «Toplam 24 cihaz var.»"}, ensure_ascii=False)]
        self.cont(run_dir)
        cikti = "\n".join(self.out)
        self.assertIn("Tutarlılık denetimi: 1 uyarı (ayrıntı tur-01/revision.md)", cikti)
        tur = json.loads((run_dir / "tur-01" / "round.json").read_text(encoding="utf-8"))
        self.assertEqual([(b["kod"], b["madde"], b["rapor"]) for b in tur["tutarlilik"]],
                         [("yazar_notu_yok", "P-01", "revision.md")])
        self.assertIn("## Tutarlılık denetimi", (run_dir / "tur-01" / "revision.md").read_text(encoding="utf-8"))
        self.assertIn("**Tutarlılık denetimi**", (run_dir / "son-kabul.md").read_text(encoding="utf-8"))
        self.assertEqual((run_dir / "tur-02" / "draft.md").read_text(encoding="utf-8").count("24 cihaz"), 1,
                         "denetim metni değiştirmez")


class TestKisaOzet(LoopBase):
    clean = json.dumps({"verdict": "kabul", "summary": "Iyi.", "strengths": [], "findings": []})

    def test_ozet_dosyasi_kisa_ozetle_baslar_ve_ikiye_ayrilir(self):
        from theaipanel import summary
        from theaipanel.hizmet import durum as drm
        self.reviewers(review("Toplam 21 cihaz.", "major"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start()
        metin = summary.write_summary(run_dir)
        self.assertLess(metin.index("## Kısaca"), metin.index("## Ayrıntılı rapor"))
        kisa, ayrinti = summary.kisa_ve_ayrinti(metin)
        self.assertIn("**Durum:** Tur 1 bitti.", kisa)
        self.assertIn("**İnceleme:** 1 tur tamamlandı. Madde listesinde 1 kayıt var: 0 çözüldü, 0 reddedildi, 1 açık", kisa)
        self.assertIn("**Metin:** 8 kelime; uzunluğu değişmedi.", kisa)
        self.assertNotIn("| Tur |", kisa, "tablo ayrıntılı raporda")
        self.assertIn("| Tur |", ayrinti)
        self.assertTrue(ayrinti.startswith("**Durum:**"))
        self.assertEqual(summary.kisa_ve_ayrinti("# Özet\n\n**Durum:** eski biçim\n"), (None, "# Özet\n\n**Durum:** eski biçim\n"))
        veri = drm.ayrinti(run_dir)
        self.assertEqual(veri["ozet_kisa_md"], kisa)
        self.assertEqual(veri["ozet_ayrinti_md"], ayrinti)

    def test_kisa_ozet_uzamayi_ve_tutarsizligi_soyler(self):
        from theaipanel import summary
        self.cfg["growth"] = {"words_per_item": 2, "min_ratio": 0, "tighten_calls": 0}
        self.reviewers(review("Toplam 21 cihaz.", "minor"), self.clean, self.clean)
        self.queues["editor"] = [editor([item("I-001", "minor", "kabul", ["A-1"], question="Kaç cihaz?")])]
        run_dir = self.start()
        self.queues["reviser"] = ['<replace>' + json.dumps({
            "file": "not.md", "old": "Toplam 21 cihaz.", "new": "Toplam 24 cihaz var ve hepsi her gün çalışıyor.",
            "report": "P-01: uygulandi"}, ensure_ascii=False)]
        self.cont(run_dir)
        kisa = "\n".join(summary.kisa_ozet(run_dir))
        self.assertIn("**Metin:** ilk hâli 8 kelime, güncel taslak 14 kelime (%75 daha uzun).", kisa)
        self.assertIn("tur 1 düzeltmesi metni 8 kelimeden 14 kelimeye çıkardı (pay 10)", kisa)
        self.assertIn("düzelticinin raporu ile metin 1 yerde uyuşmuyor (`tur-01/revision.md`)", kisa)
        self.assertIn("**Uzunluk:** son düzeltme metni 8 kelimeden 14 kelimeye çıkardı", (run_dir / "son-kabul.md").read_text(encoding="utf-8"))


class TestWord(unittest.TestCase):
    MD = ("# Yedekleme planı\n\nBu **önemli** bir *deneme*; `kod` var.\n\n- Bir\n- İki\n  - Alt\n\n1. Bir\n2. İki\n\n"
          "| Ad | Değer |\n|---|---|\n| Kopya | 3 |\n")

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-word-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_gidis_donus_ve_yinelenebilir_cikti(self):
        veri = word.docx_baytlari(self.MD)
        self.assertEqual(veri, word.docx_baytlari(self.MD), "aynı metin aynı baytları verir")
        sonuc = word.docx_metni(veri)
        self.assertEqual(sonuc.metin, self.MD)
        self.assertEqual(sonuc.atlanan_resim, 0)
        with zipfile.ZipFile(io.BytesIO(veri)) as arsiv:
            self.assertEqual(sorted(arsiv.namelist()), ["[Content_Types].xml", "_rels/.rels", "word/_rels/document.xml.rels",
                                                        "word/document.xml", "word/styles.xml"])
            belge = arsiv.read("word/document.xml").decode("utf-8")
        self.assertIn('<w:pStyle w:val="Heading1"/>', belge)
        self.assertNotIn("**", belge, "vurgu işaretleri biçime çevrilir")

    def docx(self, govde, ek=None):
        yol = self.tmp / "b.docx"
        with zipfile.ZipFile(yol, "w") as arsiv:
            arsiv.writestr("word/document.xml", f'<w:document xmlns:w="{word.W}"><w:body>{govde}</w:body></w:document>')
            for ad, icerik in (ek or {}).items():
                arsiv.writestr(ad, icerik)
        return yol

    def test_word_un_kendi_bicimleri_okunur(self):
        w = lambda metin, ozellik="": f"<w:r>{ozellik}<w:t>{metin}</w:t></w:r>"
        numaralar = (f'<w:numbering xmlns:w="{word.W}"><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0">'
                     '<w:numFmt w:val="decimal"/></w:lvl></w:abstractNum><w:abstractNum w:abstractNumId="1">'
                     '<w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/></w:lvl></w:abstractNum>'
                     '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
                     '<w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num></w:numbering>')
        liste = lambda nid, metin: (f'<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="{nid}"/></w:numPr></w:pPr>'
                                    f"{w(metin)}</w:p>")
        govde = ('<w:p><w:pPr><w:pStyle w:val="Balk1"/></w:pPr>' + w("Türkçe Word başlığı") + "</w:p>"
                 "<w:p>" + w("Kalın", "<w:rPr><w:b/></w:rPr>") + w(" ve ") + w("eğik", "<w:rPr><w:i/></w:rPr>")
                 + w(" silinen", "") .replace("<w:r>", "<w:del><w:r>").replace("</w:r>", "</w:r></w:del>")
                 + '<w:r><w:drawing/></w:r></w:p>'
                 + liste(1, "ilk adım") + liste(1, "ikinci adım") + liste(2, "madde"))
        sonuc = word.docx_metni(self.docx(govde, {"word/numbering.xml": numaralar}))
        self.assertEqual(sonuc.metin, "# Türkçe Word başlığı\n\n**Kalın** ve *eğik*\n\n1. ilk adım\n2. ikinci adım\n\n- madde\n")
        self.assertEqual(sonuc.atlanan_resim, 1)

    def test_bozuk_makrolu_ve_dtd_li_belge_reddedilir(self):
        (self.tmp / "duz.docx").write_text("bu bir zip değil", encoding="utf-8")
        with self.assertRaisesRegex(word.DocxHatasi, "Word belgesi .* değil"):
            word.docx_metni(self.tmp / "duz.docx")
        with self.assertRaisesRegex(word.DocxHatasi, "Makro"):
            word.docx_metni(self.docx("<w:p/>", {"word/vbaProject.bin": "x"}))
        yol = self.tmp / "dtd.docx"
        with zipfile.ZipFile(yol, "w") as arsiv:
            arsiv.writestr("word/document.xml", '<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>')
        with self.assertRaisesRegex(word.DocxHatasi, "DTD"):
            word.docx_metni(yol)
        with zipfile.ZipFile(yol, "w") as arsiv:
            arsiv.writestr("baska.xml", "<a/>")
        with self.assertRaisesRegex(word.DocxHatasi, "document.xml"):
            word.docx_metni(yol)

    def cli(self, *args):
        cikti = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_HOME": str(self.tmp / "ev")}), redirect_stdout(cikti):
            kod = cli.main(["--config", str(self.tmp / "config.yaml"), *args])
        return kod, cikti.getvalue()

    def test_komut_satiri_word_okur_ve_yazar(self):
        (self.tmp / "config.yaml").write_text(f"works_dir: {self.tmp / 'isler'}\n", encoding="utf-8")
        word.docx_yaz(self.MD, self.tmp / "rapor.docx")
        kod, cikti = self.cli("new", "rapor", "--text", str(self.tmp / "rapor.docx"))
        self.assertEqual(kod, 0, cikti)
        self.assertIn("Word belgesi Markdown'a çevrildi", cikti)
        calisma = next((self.tmp / "isler").glob("*_rapor"))
        self.assertEqual((calisma / "metin.md").read_text(encoding="utf-8"), self.MD)
        self.assertFalse(list(calisma.glob("*.docx")), "özgün belge çalışma klasörüne kopyalanmaz")
        kod, cikti = self.cli("export", calisma.name)
        self.assertEqual(kod, 0, cikti)
        self.assertEqual(word.docx_metni(calisma / "metin.docx").metin, self.MD)
        kod, cikti = self.cli("export", calisma.name, "--out", str(self.tmp / "cikti.txt"))
        self.assertEqual(kod, 2)
        self.assertIn(".docx olmalı", cikti)
        (self.tmp / "eski.doc").write_text("x", encoding="utf-8")
        kod, cikti = self.cli("new", "eski", "--text", str(self.tmp / "eski.doc"))
        self.assertEqual(kod, 2)
        self.assertIn("Word belgesi (.docx) okur", cikti)

    def test_hizmet_word_metni_ve_belgesi(self):
        from theaipanel.hizmet import calismalar as hz
        veri = base64.b64encode(word.docx_baytlari(self.MD)).decode("ascii")
        self.assertEqual(hz.word_metni({"veri": veri}), {"metin": self.MD, "atlanan_resim": 0})
        for bozuk in ({}, {"veri": "!!!"}, {"veri": base64.b64encode(b"zip degil").decode("ascii")}):
            with self.assertRaises(hz.HizmetHatasi):
                hz.word_metni(bozuk)
        calisma = self.tmp / "isler" / "2026-01-01_x"
        (calisma / "tur-02").mkdir(parents=True)
        (calisma / "metin.md").write_text("ilk", encoding="utf-8")
        (calisma / "tur-02" / "draft.md").write_text("# Taslak\n", encoding="utf-8")
        (calisma / "run.json").write_text(json.dumps({"draft_suffix": ".md"}), encoding="utf-8")
        with mock.patch.object(uygulama, "_aktif", uygulama.AppContext(self.tmp / "isler")):
            belge = hz.word_belgesi("2026-01-01_x")
            self.assertEqual(belge["ad"], "2026-01-01_x-taslak.docx")
            self.assertEqual(word.docx_metni(base64.b64decode(belge["veri"])).metin, "# Taslak\n")
            (calisma / "son-metin.md").write_text("# Son\n", encoding="utf-8")
            (calisma / "run.json").write_text(json.dumps({"draft_suffix": ".md", "final_text": "son-metin.md"}), encoding="utf-8")
            self.assertEqual(hz.word_belgesi("2026-01-01_x")["ad"], "2026-01-01_x-son-metin.docx")
            (calisma / "son-metin.tex").write_text("\\section{x}", encoding="utf-8")
            (calisma / "run.json").write_text(json.dumps({"draft_suffix": ".tex", "final_text": "son-metin.tex"}), encoding="utf-8")
            with self.assertRaisesRegex(hz.HizmetHatasi, "LaTeX"):
                hz.word_belgesi("2026-01-01_x")


class TestWordSunucuda(SunucuTabani):
    def test_word_yukleme_ve_indirme_adresleri(self):
        md = "# Başlık\n\nBir **paragraf**.\n"
        veri = base64.b64encode(word.docx_baytlari(md)).decode("ascii")
        kod, r, _ = self.istek("POST", "/api/word/metin", {"veri": veri})
        self.assertEqual((kod, r), (200, {"metin": md, "atlanan_resim": 0}))
        kod, r, _ = self.istek("POST", "/api/word/metin", {"veri": base64.b64encode(b"zip degil").decode("ascii")})
        self.assertEqual((kod, r.get("kod")), (422, "word"), r)
        self.assertIn(".docx", r["hata"])
        # Word yüklemesi öteki isteklerden büyük olabilir: bu adresin gövde sınırı ayrıdır.
        buyuk = "A" * (3 * 1024 * 1024)
        self.assertGreater(len(buyuk), sunucu.api.MAX_GOVDE)
        self.assertEqual(self.istek("POST", "/api/word/metin", {"veri": buyuk})[0], 422)
        self.assertEqual(self.istek("POST", "/api/word/metin", {"veri": veri}, cerez=False)[0], 403)

        calisma = self.works / "2026-01-01_not"
        calisma.mkdir()
        (calisma / "metin.md").write_text(md, encoding="utf-8")
        (calisma / "brief.md").write_text("# Brief\n", encoding="utf-8")
        kod, r, _ = self.istek("GET", "/api/calisma/2026-01-01_not/word")
        self.assertEqual(kod, 200, r)
        self.assertEqual(r["ad"], "2026-01-01_not-metin.docx")
        self.assertEqual(word.docx_metni(base64.b64decode(r["veri"])).metin, md)
        self.assertEqual(self.istek("GET", "/api/calisma/yok/word")[0], 404)


class TestGomuluYaziTipi(SunucuTabani):
    def test_yazi_tipi_paketle_gelir_ve_yalniz_kendi_adresinden_yuklenir(self):
        statik = pathlib.Path(sunucu.STATIK)
        css = (statik / "style.css").read_text(encoding="utf-8")
        adresler = re.findall(r"url\(([^)]*)\)", css)
        self.assertEqual(sorted(adresler), ['"yazi/inter-latin-ext.woff2"', '"yazi/inter-latin.woff2"'])
        self.assertIn('--yazi-ailesi: "Inter Variable", system-ui', css)
        self.assertIn("SIL OPEN FONT LICENSE", (statik / "yazi" / "OFL.txt").read_text(encoding="utf-8"))
        for ad in ("inter-latin.woff2", "inter-latin-ext.woff2"):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
            c.request("GET", f"/yazi/{ad}", headers={"Host": f"127.0.0.1:{self.port}"})
            r = c.getresponse()
            veri = r.read()
            c.close()
            self.assertEqual((r.status, r.getheader("Content-Type")), (200, "font/woff2"))
            self.assertEqual(veri[:4], b"wOF2")
            self.assertIn("font-src 'self'", r.getheader("Content-Security-Policy"))
        kod, _govde, _b = self.istek("GET", "/yazi/OFL.txt")
        self.assertEqual(kod, 404, "yalnız bilinen dosya türleri sunulur")


class TestOrnekCalisma(SunucuTabani):
    """`theaipanel demo` ve "Örnek çalışmayı dene": genel ayarlar ne olursa olsun deneme aracıyla çalışır."""

    def gercek_ayar(self):
        yol = self.tmp / "gercek.yaml"
        yol.write_text(f"works_dir: {self.works}\nisolation_root: {self.tmp / 'calls'}\nmin_reviewers: 1\n"
                       "reviewers:\n  - {id: h1, adapter: claude, model: opus, enabled: true}\n"
                       "editor: {adapter: claude, model: opus}\nreviser: {adapter: claude, model: opus, edit: true}\n"
                       "holdout: {adapter: codex, model: gpt, enabled: true}\n", encoding="utf-8")
        return yol

    def test_demo_komutu_genel_ayarlar_gercek_modeldeyken_de_deneme_araciyla_calisir(self):
        cikti = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_HOME": str(self.tmp / "ev")}), redirect_stdout(cikti), \
                mock.patch("theaipanel.ui.sunucu.calistir") as arayuz:
            kod = cli.main(["--config", str(self.gercek_ayar()), "demo"])
        metin = cikti.getvalue()
        self.assertEqual(kod, 0, metin)
        arayuz.assert_not_called()                      # uçbirim değil: tarayıcı açılmaz, komut yazılır
        self.assertIn("gerçek model çağrılmaz", metin)
        self.assertIn("theaipanel ui", metin)
        calisma = next(self.works.glob("*_ornek"))
        ayar = yaml.safe_load((calisma / "ayarlar.yaml").read_text(encoding="utf-8"))
        self.assertEqual({r["adapter"] for r in ayar["reviewers"]} | {ayar["editor"]["adapter"], ayar["reviser"]["adapter"]},
                         {"sahte"})
        self.assertFalse(ayar["holdout"])
        self.assertTrue((calisma / "tur-01" / "editor.json").is_file())
        kayitlar = [json.loads(s) for s in (calisma / "kullanim.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(kayitlar)
        self.assertEqual({k["adaptor"] for k in kayitlar}, {"sahte"})
        self.assertIn("demlik", (calisma / "brief.md").read_text(encoding="utf-8"))

    def test_demo_ucbirimde_karar_sayfasini_acar_no_ui_acmaz(self):
        for ek, beklenen in (([], True), (["--no-ui"], False)):
            with self.subTest(ek=ek):
                with mock.patch.dict(os.environ, {"THEAIPANEL_HOME": str(self.tmp / "ev")}), \
                        redirect_stdout(io.StringIO()), mock.patch("sys.stdin.isatty", return_value=True), \
                        mock.patch("theaipanel.cli.sys.stdout.isatty", return_value=True, create=True), \
                        mock.patch("theaipanel.ui.sunucu.calistir", return_value=0) as arayuz:
                    kod = cli.main(["--config", str(self.gercek_ayar()), "demo", *ek])
                self.assertEqual(kod, 0)
                self.assertEqual(arayuz.called, beklenen)
                if beklenen:
                    self.assertRegex(arayuz.call_args.kwargs["acilis"], r"^/calisma/\d{4}-\d\d-\d\d_ornek")

    def test_web_dugmesi_ornegi_acar_ve_ilk_turu_calistirir(self):
        self.uyg.cfg = load_config(self.gercek_ayar())
        self.assertEqual(self.istek("POST", "/api/ornek", {}, origin=False)[0], 403)
        kod, r, _ = self.istek("POST", "/api/ornek", {})
        self.assertEqual(kod, 201, r)
        self.assertRegex(r["ad"], r"_ornek$")
        bitis = time.monotonic() + 60
        while time.monotonic() < bitis:
            i = self.istek("GET", f"/api/is/{r['is']['id']}")[1]
            if i["durum"] != "calisiyor":
                break
            time.sleep(0.1)
        self.assertEqual(i["cikis_kodu"], 0, i["satirlar"])
        kod, c, _ = self.istek("GET", f"/api/calisma/{r['ad']}")
        self.assertEqual((kod, c["durum"]), (200, "kapida"))
        kayitlar = [json.loads(s) for s in (self.works / r["ad"] / "kullanim.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual({k["adaptor"] for k in kayitlar}, {"sahte"})

    def test_ayar_dosyasi_degistirilirse_ornek_gercek_modeli_cagirmaz(self):
        from theaipanel.hizmet import ornek
        cfg = load_config(self.gercek_ayar())
        calisma = ornek.olustur(cfg)
        self.assertTrue(ornek.yalniz_deneme_araci({**cfg, **ornek.ayarlar(cfg)}))
        self.assertFalse(ornek.yalniz_deneme_araci(cfg))
        satirlar = []
        self.assertEqual(ornek.ilk_tur(calisma, cfg, satirlar.append), 3)
        self.assertIn("Başlatılmadı", satirlar[0])
        self.assertFalse((calisma / "run.json").exists())

    def test_acilis_adresi_yalniz_guvenli_yol_alir(self):
        adresler = [sunucu.acilis_adresi(4321, "anahtar", a)
                    for a in ("/calisma/2026-01-01_ornek", "/x#y", "javascript:alert(1)", "/a&t=baska", None)]
        self.assertEqual(adresler[0], "http://127.0.0.1:4321/#t=anahtar&git=/calisma/2026-01-01_ornek")
        self.assertEqual(set(adresler[1:]), {"http://127.0.0.1:4321/#t=anahtar"})


class TestWordAjanAraclarinda(unittest.TestCase):
    # MCP testlerinin kurulumu ödünç alınır (sınıftan türetilirse onun bütün testleri burada yeniden koşardı).
    setUp, tearDown = test_mcp.TestMcp.setUp, test_mcp.TestMcp.tearDown
    istemci, _tarayici = test_mcp.TestMcp.istemci, test_mcp.TestMcp._tarayici

    def test_ajan_word_belgesiyle_calisma_acar(self):
        md = "# Rapor\n\nBir **paragraf**.\n"
        word.docx_yaz(md, self.proje / "rapor.docx")
        (self.proje / "bozuk.docx").write_text("zip değil", encoding="utf-8")
        i = self.istemci()
        hata, s = i.arac("panel_new_work", name="rapor", draft_path="rapor.docx", brief="# Brief\n")
        self.assertFalse(hata, s)
        calisma = self.works / s["ad"]
        self.assertEqual((calisma / "metin.md").read_text(encoding="utf-8"), md)
        self.assertFalse(list(calisma.glob("*.docx")))
        hata, s = i.arac("panel_new_work", name="bozuk", draft_path="bozuk.docx", brief="# Brief\n")
        self.assertTrue(hata)
        self.assertIn(".docx", s)
