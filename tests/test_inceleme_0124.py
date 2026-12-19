"""0.12.4: 0.12.3.3 incelemesinde bulunan yedi hatanın ve kardeş durumlarının regresyon testleri.

Her hata için hem bildirilen durum hem de aynı kökten çıkan öteki yüzeyler (hakem, editör, düzeltici, bağımsız hakem,
komut satırı, son-kabul.md, web iletisi, özet, tarayıcı) sınanır. Gerçek model ya da ağ gerekmez."""
from __future__ import annotations

import datetime
import difflib
import json
import unittest
from types import SimpleNamespace
from unittest import mock

from tests import test_loop as dongu
from tests import test_ui_istemci as arayuz
from tests.test_holdout import CLEAN, HOLDOUT_REVIEW, editor_empty
from theaipanel import conditions, config, holdout, ledger
from theaipanel.adapters import FakeAdapter
from theaipanel.brief import brief_diff
from theaipanel.fark import birlesik_fark, fark_metni
from theaipanel.hizmet import ayarlar, durum
from theaipanel.length import count_words
from theaipanel.quotes import author_marker_lines, author_markers, normalize


class IkiDuzeltme(dongu.LoopBase):
    """İki önemli madde: hat (düzeltici gerçekten uygular) ve saat (yazar eylemi değiştirerek onaylar; düzeltici
    uyguladığını bildirir ama metne işlemez ya da uygulayamadığını bildirir)."""

    def setUp(self):
        super().setUp()
        surum = mock.patch.object(conditions, "cli_version", return_value=None)   # harici komut çalışmasın
        surum.start()
        self.addCleanup(surum.stop)

    def kur(self, *, tur_siniri, hedef_saat=12, saat_raporu="uygulandi", saat_degisir=False):
        (self.tmp / "not.md").write_text("Hat 950 metre.\nSaat 10.\n", encoding="utf-8")
        self.reviewers(dongu.review("Hat 950 metre."), dongu.review("Saat 10."), CLEAN)
        hat = dongu.item("I-001", "major", "kabul", ["A-1"])
        saat = dongu.item("I-002", "major", "kabul", ["B-1"])
        hat["title"] = hat["plan"]["action"] = "Hattı 900 metre yap"
        saat["title"] = saat["plan"]["action"] = "Saati 11 yap"
        self.queues["editor"] = [dongu.editor([hat, saat]), editor_empty()]
        calisma = self.start(max_rounds=tur_siniri)
        kararlar = self.decisions(calisma, 1)
        for madde in kararlar["plan"]:
            madde["decision"] = "kabul"
            if madde["ledger_id"] == "I-002" and hedef_saat != 11:
                madde["action"] = f"Saati {hedef_saat} yap"
        self.save_decisions(calisma, 1, kararlar)
        rapor = "P-01: uygulandi\nP-01 cümle: «Hat 900 metre.»\n"
        rapor += (f"P-02: uygulandi\nP-02 cümle: «Saat {hedef_saat}.»" if saat_raporu == "uygulandi"
                  else "P-02: uygulanamadi")
        degisiklikler = [{"file": "not.md", "old": "950", "new": "900", "report": rapor}]
        if saat_degisir:
            degisiklikler = [{"file": "not.md", "old": "Hat 950 metre.\nSaat 10.",
                              "new": f"Hat 900 metre.\nSaat {hedef_saat}.", "report": rapor}]
        self.queues["reviser"] = ["<replace>" + json.dumps(d) for d in degisiklikler]
        if tur_siniri > 1:
            self.reviewers(CLEAN, CLEAN, CLEAN)
        self.assertEqual(self.cont(calisma, accept_all=False), 0)
        return calisma

    def gecmis(self, calisma, kimlik="I-002"):
        defter = json.loads((calisma / "ledger.json").read_text(encoding="utf-8"))
        return next(k for k in defter if k["id"] == kimlik)["history"][0]


class DegistirilerekOnaylananEylem(IkiDuzeltme):
    """Hata (a): yazarın değiştirerek onayladığı eylem sonraki bütün aşamalara yazarın yazdığı hâliyle gider."""

    def test_sonraki_tur_hakemi_yazarin_onayladigi_eylemi_gorur(self):
        calisma = self.kur(tur_siniri=2)
        self.assertEqual(self.gecmis(calisma)["user_plan"]["action"], "Saati 12 yap")
        for etiket in "ABC":
            istem = (calisma / f"tur-02/prompts/{etiket}.md").read_text(encoding="utf-8")
            satir = next(s for s in istem.splitlines() if s.startswith("- Saati 11 yap"))
            self.assertIn("Saati 12 yap", satir, f"hakem {etiket}")
            self.assertIn("değiştirerek onayladı", satir)

    def test_editor_sonraki_turda_gecerli_eylemi_gorur(self):
        calisma = self.kur(tur_siniri=2)
        istem = (calisma / "tur-02/prompts/editor.md").read_text(encoding="utf-8")
        satir = next(s for s in istem.splitlines() if s.startswith("- I-002"))
        self.assertIn("geçerli eylem: «Saati 12 yap»", satir)

    def test_duzeltici_basligin_degil_yapilacak_satirinin_gecerli_oldugunu_gorur(self):
        calisma = self.kur(tur_siniri=2)
        istem = (calisma / "tur-01/prompts/reviser.md").read_text(encoding="utf-8")
        self.assertIn("Saati 12 yap", istem)
        self.assertEqual(istem.count("yazar bu maddenin eylemini değiştirerek onayladı"), 1,
                         "uyarı yalnızca eylemi değişen maddede çıkar")
        self.assertLess(istem.index("Saati 12 yap"), istem.index("yazar bu maddenin eylemini değiştirerek onayladı"))

    def test_bagimsiz_hakem_de_gecerli_eylemi_gorur(self):
        calisma = self.kur(tur_siniri=2)
        istem = holdout.build_prompt(calisma, holdout.current_final_draft(calisma))
        self.assertIn("Saati 12 yap", "\n".join(s for s in istem.splitlines() if s.startswith("- Saati 11 yap")))

    def test_eylem_degismediyse_ek_aciklama_yazilmaz(self):
        calisma = self.kur(tur_siniri=2, hedef_saat=11)
        self.assertFalse(ledger.eylem_degisti(self.gecmis(calisma)))
        for dosya in ("tur-02/prompts/A.md", "tur-02/prompts/editor.md", "tur-01/prompts/reviser.md"):
            self.assertNotIn("değiştirerek onayladı", (calisma / dosya).read_text(encoding="utf-8"), dosya)

    def test_yalnizca_yer_degistiyse_de_degisiklik_sayilir(self):
        h = {"plan": {"action": "Tarihi ekle", "location": "Giriş"},
             "user_plan": {"action": "Tarihi  ekle", "location": "Sonuç"}}
        self.assertTrue(ledger.eylem_degisti(h))
        self.assertEqual(ledger.onaylanan_eylem(h), {"action": "Tarihi ekle", "location": "Sonuç"})
        metin = ledger.onayli_madde_metni({"title": "Tarih eksik"}, h)
        self.assertIn("Tarihi ekle", metin)
        self.assertIn("Sonuç", metin)
        # Boşluk farkı değişiklik değildir; eski kayıtlarda (user_plan yok) editörün planı geçerlidir.
        self.assertFalse(ledger.eylem_degisti({"plan": {"action": "Tarihi ekle", "location": "Giriş"},
                                               "user_plan": {"action": " Tarihi  ekle ", "location": "Giriş"}}))
        self.assertFalse(ledger.eylem_degisti({"plan": {"action": "Tarihi ekle", "location": "Giriş"}}))
        self.assertEqual(ledger.onaylanan_eylem({"plan": {"action": "Tarihi ekle", "location": "Giriş"}})["action"],
                         "Tarihi ekle")


class SonKabuldeUygulamaDurumu(IkiDuzeltme):
    """Hata (b): metne işlendiği doğrulanamayan ya da uygulanamayan madde hiçbir yüzeyde "uygulandı" sayılmaz."""

    def yuzeyler(self, calisma):
        bilgi = json.loads((calisma / "run.json").read_text(encoding="utf-8"))["awaiting_final_acceptance"]
        return {"bilgi": bilgi,
                "konsol": "\n".join(self.out).split("Son kabul bekleniyor")[-1],
                "rapor": (calisma / "son-kabul.md").read_text(encoding="utf-8"),
                "web": durum.ayrinti(calisma)["mesaj"]}

    def test_dogrulanamayan_madde_ayri_listelenir(self):
        calisma = self.kur(tur_siniri=1)
        self.assertEqual(self.gecmis(calisma)["uygulama"], "dogrulanamadi")
        y = self.yuzeyler(calisma)
        self.assertEqual([len(y["bilgi"][k]) for k in ("unverified", "dogrulanamayan", "uygulanamayan")], [1, 1, 0])
        self.assertIn("I-001", y["bilgi"]["unverified"][0])
        self.assertIn("I-002", y["bilgi"]["dogrulanamayan"][0])
        self.assertIn("onayladığınız eylem: Saati 12 yap", y["bilgi"]["dogrulanamayan"][0])
        # Komut satırı: iki ayrı blok, sayılar doğru.
        self.assertIn("1 maddenin metne işlendiği doğrulanamadı", y["konsol"])
        self.assertIn("1 kritik/önemli madde hiçbir hakem turunda sınanmadı", y["konsol"])
        self.assertNotIn("2 kritik/önemli madde", y["konsol"])
        # son-kabul.md: her madde kendi başlığının altında.
        dogrulanamayan = y["rapor"].split("**Metne işlendiği doğrulanamayan maddeler**", 1)[1]
        dogrulanamayan, _, sinanmayan = dogrulanamayan.partition("**Hakemlerce sınanmayan kritik/önemli değişiklikler**")
        self.assertIn("I-002", dogrulanamayan)
        self.assertNotIn("I-001", dogrulanamayan)
        self.assertIn("I-001", sinanmayan.split("\n\n")[1])
        self.assertNotIn("I-002", sinanmayan.split("\n\n")[1])
        # Web iletisi iki durumu da söyler.
        self.assertIn("1 maddenin metne işlendiği doğrulanamadı", y["web"])

    def test_uygulanamayan_madde_ayri_listelenir(self):
        calisma = self.kur(tur_siniri=1, saat_raporu="uygulanamadi")
        self.assertEqual(self.gecmis(calisma)["uygulama"], "uygulanamadi")
        y = self.yuzeyler(calisma)
        self.assertEqual([len(y["bilgi"][k]) for k in ("unverified", "dogrulanamayan", "uygulanamayan")], [1, 0, 1])
        self.assertIn("1 madde uygulanamadı", y["konsol"])
        self.assertIn("I-002", y["rapor"].split("**Uygulanamayan maddeler**", 1)[1].split("**", 1)[0])
        self.assertIn("1 madde uygulanamadı", y["web"])

    def test_gercekten_uygulanan_iki_madde_sinanmayan_olarak_kalir(self):
        calisma = self.kur(tur_siniri=1, saat_degisir=True)
        self.assertEqual(self.gecmis(calisma)["uygulama"], "uygulandi")
        y = self.yuzeyler(calisma)
        self.assertEqual([len(y["bilgi"][k]) for k in ("unverified", "dogrulanamayan", "uygulanamayan")], [2, 0, 0])
        self.assertNotIn("doğrulanamayan maddeler", y["rapor"])

    def test_bitis_ozeti_dogrulanamayan_maddeyi_yazar_bilgisi_eksigi_diye_gostermez(self):
        calisma = self.kur(tur_siniri=1)
        self.assertEqual(self.accept(calisma), 0)
        ozet = (calisma / "summary.md").read_text(encoding="utf-8")
        bolum = ozet.split("## Kabul edildi, metne işlendiği doğrulanamadı", 1)[1].split("\n## ", 1)[0]
        self.assertIn("I-002", bolum)
        self.assertIn("onayladığınız eylem: Saati 12 yap", bolum)
        self.assertNotIn("I-001", bolum)
        self.assertNotIn("## Yazar bilgisi olmadan açık bırakıldı", ozet)
        sinanmayan = ozet.split("## Son düzeltmede uygulandı, hakemlerce doğrulanmadı", 1)[1].split("\n## ", 1)[0]
        self.assertIn("I-001", sinanmayan)
        self.assertNotIn("I-002", sinanmayan)

    def test_bitis_ozeti_uygulanamayan_maddeyi_ayri_gosterir(self):
        calisma = self.kur(tur_siniri=1, saat_raporu="uygulanamadi")
        self.assertEqual(self.accept(calisma), 0)
        ozet = (calisma / "summary.md").read_text(encoding="utf-8")
        self.assertIn("I-002", ozet.split("## Kabul edildi, uygulanamadı", 1)[1].split("\n## ", 1)[0])
        self.assertNotIn("## Yazar bilgisi olmadan açık bırakıldı", ozet)


class FarkSatirSonu(IkiDuzeltme):
    """Hata (g): sonunda satır sonu olmayan metinde silinen ve eklenen satır tek satırda birleşmez."""

    def test_satir_sonu_olmayan_son_satirlar_ayri_kalir(self):
        satirlar = birlesik_fark("Saat 10.", "Saat 11.", fromfile="a", tofile="b")
        self.assertTrue(all(s.endswith("\n") for s in satirlar))
        govde = [s.rstrip("\n") for s in satirlar]
        self.assertEqual(govde[3:], ["-Saat 10.", "\\ Dosyanın sonunda satır sonu yok",
                                     "+Saat 11.", "\\ Dosyanın sonunda satır sonu yok"])

    def test_yalnizca_bir_tarafta_satir_sonu_yoksa_not_o_satira_dusulur(self):
        govde = fark_metni("ilk\nSaat 10.", "ilk\nSaat 10.\n").splitlines()
        self.assertEqual(govde[-4:], [" ilk", "-Saat 10.", "\\ Dosyanın sonunda satır sonu yok", "+Saat 10."])

    def test_satir_sonu_olan_metinde_cikti_difflib_ile_aynidir(self):
        once, sonra = "bir\niki\nüç\n", "bir\nİKİ\nüç\ndört\n"
        beklenen = "".join(difflib.unified_diff(once.splitlines(keepends=True), sonra.splitlines(keepends=True),
                                                fromfile="a", tofile="b"))
        self.assertEqual(fark_metni(once, sonra, fromfile="a", tofile="b"), beklenen)
        self.assertEqual(fark_metni(once, once), "")

    def test_gorev_tanimi_farki_da_satirlari_ayirir(self):
        govde = brief_diff("Hedef: 500 kelime", "Hedef: 600 kelime", "eski", "yeni").splitlines()
        self.assertIn("-Hedef: 500 kelime", govde)
        self.assertIn("+Hedef: 600 kelime", govde)

    def test_tur_farki_son_kabul_raporu_ve_web_ayni_satirlari_gosterir(self):
        (self.tmp / "not.md").write_text("Saat 10.", encoding="utf-8")
        self.reviewers(dongu.review("Saat 10."), CLEAN, CLEAN)
        saat = dongu.item("I-001", "major", "kabul", ["A-1"])
        saat["title"] = saat["plan"]["action"] = "Saati 11 yap"
        self.queues["editor"] = [dongu.editor([saat])]
        calisma = self.start(max_rounds=1)
        self.queues["reviser"] = ["<replace>" + json.dumps({
            "file": "not.md", "old": "10", "new": "11", "report": "P-01: uygulandi\nP-01 cümle: «Saat 11.»"})]
        self.assertEqual(self.cont(calisma), 0)
        yuzeyler = {"tur farkı": (calisma / "tur-01/changes.diff").read_text(encoding="utf-8"),
                    "son-kabul.md": (calisma / "son-kabul.md").read_text(encoding="utf-8").partition("## 1.")[0],
                    "web": durum.ayrinti(calisma)["bastan_sona_fark"]}
        for ad, metin in yuzeyler.items():
            with self.subTest(yuzey=ad):
                satirlar = metin.splitlines()
                self.assertIn("-Saat 10.", satirlar)
                self.assertIn("+Saat 11.", satirlar)


class BagimsizHakemRolDegisimi(dongu.LoopBase):
    """Hata (e): bağımsız hakem A → B → A diye değiştirilince gösterilen sonuç etkin role (A) aittir."""

    def setUp(self):
        super().setUp()
        surum = mock.patch.object(conditions, "cli_version", return_value=None)
        surum.start()
        self.addCleanup(surum.stop)
        self.cfg["holdout"] = {"enabled": True, "adapter": "kimi", "model": "model-a"}
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        self.calisma = self.start()
        self.cagrilar = []

    def model_sec(self, model):
        isler = SimpleNamespace(calisiyor_mu=lambda ad: False)
        with mock.patch.object(ayarlar, "catalog", return_value=[]), \
                mock.patch.object(ayarlar, "_kurulu", return_value="panel-test-ikili-yok"):
            sayfa = ayarlar.calisma_ayarlari_bilgisi(self.calisma.name, self.cfg, isler)
            sayfa["ayarlar"]["holdout"]["model"] = model
            ayarlar.calisma_ayarlarini_kaydet(self.calisma.name, sayfa, self.cfg, isler)
        self.cfg = config.work_config(self.cfg, self.calisma)

    def sahte_hakem(self, rol, cfg):
        self.cagrilar.append(rol["model"])
        yanit = HOLDOUT_REVIEW if rol["model"] == "model-a" else CLEAN        # A bir önemli sorun bulur, B kabul eder
        return FakeAdapter(responses=[yanit], model=rol["model"], isolation_root=cfg["isolation_root"])

    def a_b_calistir(self):
        with mock.patch.object(holdout, "datetime") as saat:
            saat.datetime.now.side_effect = [datetime.datetime(2026, 12, 19, 10, d) for d in (0, 1)]
            for model in ("model-a", "model-b"):
                self.model_sec(model)
                taslak = holdout.current_final_draft(self.calisma)
                self.assertTrue(holdout.run_holdout(self.calisma, taslak, self.cfg, self.out.append)["ok"])

    def test_a_ya_donunce_a_nin_sonucu_gosterilir_ve_dosyalar_onunla_aynidir(self):
        with mock.patch.object(holdout, "make_adapter", self.sahte_hakem):
            self.a_b_calistir()
            # B çalıştıktan sonra holdout.md B'nin raporunu taşır.
            self.assertIn("model-b", (self.calisma / "holdout/holdout.md").read_text(encoding="utf-8"))
            self.model_sec("model-a")
            self.assertEqual(self.cont(self.calisma), 0)
            rapor = (self.calisma / "son-kabul.md").read_text(encoding="utf-8")
            bolum = rapor.partition("## 6. Bağımsız hakem")[2]
            self.assertIn("model-a", bolum)
            self.assertIn("1 önemli", bolum)
            self.assertNotIn("model-b", bolum)
            self.assertEqual(self.cagrilar, ["model-a", "model-b"], "A'nın aynı taslaktaki sonucu yeniden kullanılır")
            # Rapor dosyaları da gösterilen sonuca aittir; B'nin raporu geçmişte durur.
            self.assertIn("model-a", (self.calisma / "holdout/holdout.md").read_text(encoding="utf-8"))
            guncel = json.loads((self.calisma / "holdout/report.json").read_text(encoding="utf-8"))
            self.assertEqual(len(guncel["findings"]), 1)
            kayitlar = json.loads((self.calisma / "run.json").read_text(encoding="utf-8"))["holdout_runs"]
            self.assertEqual([k["model"] for k in kayitlar], ["model-a", "model-b"])
            self.assertEqual(json.loads((self.calisma / kayitlar[1]["report"]).read_text(encoding="utf-8"))["findings"], [])
            self.assertEqual(self.accept(self.calisma), 0)
        not_ = json.loads((self.calisma / "run.json").read_text(encoding="utf-8"))["holdout_note"]
        self.assertIn("model-a", not_)
        self.assertIn("1 önemli", not_)

    def test_ayarsiz_yeniden_yazilan_son_kabul_raporu_ayni_rolu_secer(self):
        """Son taslak web'de düzenlenince rapor ayarlar elde olmadan yeniden yazılır: kayıttaki rol izi kullanılır."""
        with mock.patch.object(holdout, "make_adapter", self.sahte_hakem):
            self.a_b_calistir()
            self.model_sec("model-a")
            self.assertEqual(self.cont(self.calisma), 0)
        bilgi = json.loads((self.calisma / "run.json").read_text(encoding="utf-8"))["awaiting_final_acceptance"]
        self.assertEqual(bilgi["holdout_rol_izi"], holdout.rol_izi(holdout.holdout_cfg(self.cfg)))
        taslak = holdout.current_final_draft(self.calisma)
        satirlar = "\n".join(holdout.final_review_lines(self.calisma, taslak))        # cfg yok
        self.assertIn("model-a", satirlar)
        self.assertNotIn("model-b", satirlar)

    def test_b_etkinken_b_nin_sonucu_gosterilir(self):
        with mock.patch.object(holdout, "make_adapter", self.sahte_hakem):
            self.a_b_calistir()
            self.assertEqual(self.cont(self.calisma), 0)
        bolum = (self.calisma / "son-kabul.md").read_text(encoding="utf-8").partition("## 6. Bağımsız hakem")[2]
        self.assertIn("model-b", bolum)
        self.assertNotIn("model-a", bolum)
        self.assertEqual(self.cagrilar, ["model-a", "model-b"])


class YazarAlanlari(unittest.TestCase):
    """Hata (d): açıklamasız [YAZAR] alanı da doldurulacak alandır."""

    METIN = ("Açık [YAZAR] kaleminden kısılarak ya da [YAZAR: hangi kaynak?] kaynağından karşılanır.\n"
             "Toplantı [YAZAR: tarih\nve saat] günü yapılır.\n")

    def test_yalin_ve_aciklamali_alanlar_birlikte_sayilir(self):
        self.assertEqual(author_markers(self.METIN), ["[YAZAR]", "[YAZAR: hangi kaynak?]", "[YAZAR: tarih\nve saat]"])
        self.assertEqual(author_markers("[YAZARLAR] ve [YAZAR ] sayılmaz"), [])

    def test_alanlar_kelime_sayisina_ve_alinti_eslesmesine_girmez(self):
        self.assertEqual(count_words("Açık [YAZAR] kaleminden karşılanır."), 3)
        self.assertEqual(count_words("Açık [YAZAR: hangi kalem?] kaleminden karşılanır."), 3)
        self.assertEqual(normalize("Açık [YAZAR] kaleminden"), normalize("Açık kaleminden"))

    def test_son_kabul_satirlari_yalin_alanin_yerini_ve_baglamini_gosterir(self):
        satirlar = author_marker_lines(self.METIN)
        self.assertEqual(len(satirlar), 3)
        self.assertTrue(satirlar[0].startswith("satır 1: "))
        self.assertIn("Açık [YAZAR] kaleminden", satirlar[0])            # yalın alan bağlamıyla
        self.assertIn("[YAZAR: hangi kaynak?]", satirlar[1])
        self.assertTrue(satirlar[2].startswith("satır 2: "))             # çok satırlı alan başladığı satırda
        self.assertNotIn("\n", satirlar[2])

    def test_olcum_orneginde_iki_tur_de_bulunur(self):
        kaynak = arayuz.STATIK.parents[3] / "docs/kiyas/zor/kosu-2/son-metin.md"
        metin = kaynak.read_text(encoding="utf-8")
        self.assertGreater(metin.count("[YAZAR]"), 0)
        self.assertEqual(len(author_markers(metin)), metin.count("[YAZAR]") + metin.count("[YAZAR:"))

    def test_tarayici_sunucuyla_ayni_alanlari_sayar(self):
        arayuz.TestUiIstemci().javascript_calistir(f"""
          const metin = {json.dumps(self.METIN)};
          assert.equal(yazarNotuSayisi(metin), {len(author_markers(self.METIN))});
          assert.equal(yazarNotuSayisi("[YAZARLAR] ve [YAZAR ] sayılmaz"), 0);
          assert.equal(yazarNotuSayisi("Tamamlanmış cümle."), 0);
        """)


DEPO = """
  const depo = new Map();
  globalThis.localStorage = {
    getItem: k => depo.get(k) ?? null,
    setItem: (k, v) => depo.set(k, v),
    removeItem: k => depo.delete(k),
  };
  const metin = d => typeof d === "string" ? d : [d.textContent, d.value, ...d.children.map(metin)].join(" ");
  const tusBul = (kok, k) => dugumBul(kok, d => d.tur === "button" && d.textContent === yazi(k));
"""

SON_TASLAK = DEPO + """
  const ad = "sontaslak:deneme";
  const ANAHTAR = TASLAK_ONEKI + ad;
  const yerel = "Bu cümle yalnızca kaydetmediğim taslakta var.";
  taslakYaz(ad, {sha256: "a".repeat(64), metin: yerel});
  kirliTaslaklar.clear();                                  // sayfa yenilendi
  const guncel = {sha256: "b".repeat(64), metin: "Yeni kayıt.", yol: "tur-02/draft.md"};
  const giden = [];
  const eylemler = oge("fieldset");
  const panel = sonTaslakDuzenleyici(guncel, async (body) => {
    giden.push(body);
    return {son_taslak: {...guncel, sha256: "c".repeat(64), metin: body.metin}, yazar_isaretleri: 0};
  }, eylemler, async () => {}, ad);
  const kutu = dugumBul(panel, d => d.className === "uyari taslak-cakismasi");
"""


class SonTaslakCakismasi(unittest.TestCase):
    """Hata (c): son taslak başka yerde değiştiyse sayfa yenilenince kaydedilmemiş metin silinmez."""

    def calistir(self, senaryo, hazirlik=SON_TASLAK):
        arayuz.TestUiIstemci().javascript_calistir(hazirlik + senaryo)

    def test_cakismada_iki_surum_gorunur_ve_hicbir_sey_kaydedilmez(self):
        self.calistir("""
          assert.ok(kutu, "çakışma kullanıcıya gösterilmeli");
          assert.equal(kutu.nitelikler.get("role"), "alert");
          assert.ok(metin(kutu).includes(yerel), "kaydedilmemiş metin görünmeli");
          assert.ok(metin(kutu).includes(yazi("son_taslak_cakismasi")));
          assert.deepEqual(JSON.parse(depo.get(ANAHTAR)), {sha256: "a".repeat(64), metin: yerel});
          assert.equal(kirliTaslaklar.has(ad), true);       // sekme kapanırken uyarı verilir
          assert.equal(eylemler.disabled, true);            // seçim yapılmadan son kabul verilemez
          assert.deepEqual(giden, []);
          // Kaydedilmemiş metin salt okunur kutudadır; düzenleyici kendiliğinden açılmaz.
          const yerelKutu = dugumBul(kutu, d => d.tur === "textarea");
          assert.deepEqual([yerelKutu.value, yerelKutu.readOnly], [yerel, true]);
          assert.equal(dugumBul(panel, d => d.tur === "form").hidden, true);
        """)

    def test_metnimi_ac_yerel_metni_guncel_surume_dayali_taslak_yapar(self):
        self.calistir("""
          await tusBul(kutu, "metnimi_ac").tetikle("click");
          assert.equal(dugumBul(panel, d => d.className === "uyari taslak-cakismasi"), undefined);
          assert.deepEqual(JSON.parse(depo.get(ANAHTAR)), {sha256: "b".repeat(64), metin: yerel});
          const alan = dugumBul(panel, d => d.tur === "textarea");
          assert.equal(alan.value, yerel);
          assert.deepEqual(giden, [], "açmak kaydetmek değildir");
          // Kaydedince güncel sürümün özetiyle gider (sunucu yeniden değişmişse yine reddeder).
          await dugumBul(panel, d => d.tur === "form").tetikle("submit");
          assert.deepEqual(giden, [{metin: yerel, beklenen_sha256: "b".repeat(64)}]);
        """)

    def test_metnimi_sil_guncel_taslakla_devam_eder(self):
        self.calistir("""
          await tusBul(kutu, "metnimi_sil").tetikle("click");
          assert.equal(depo.has(ANAHTAR), false);
          assert.equal(kirliTaslaklar.has(ad), false);
          assert.equal(eylemler.disabled, false);
          assert.equal(dugumBul(panel, d => d.className === "uyari taslak-cakismasi"), undefined);
          assert.deepEqual(giden, []);
        """)

    def test_metnimi_kopyala_metni_silmez(self):
        self.calistir("""
          let kopya;
          Object.defineProperty(globalThis, "navigator", {configurable: true,
            value: {clipboard: {writeText: async (m) => { kopya = m; }}}});
          await tusBul(kutu, "metnimi_kopyala").tetikle("click");
          assert.equal(kopya, yerel);
          assert.ok(depo.has(ANAHTAR));
          assert.ok(dugumBul(panel, d => d.className === "uyari taslak-cakismasi"));
        """)

    def test_ayni_surumden_gelen_taslak_eskisi_gibi_geri_yuklenir(self):
        self.calistir("""
          assert.equal(kutu, undefined);
          assert.equal(dugumBul(panel, d => d.tur === "textarea").value, yerel);
          assert.equal(eylemler.disabled, true);            // düzenleme sürüyor
          assert.ok(depo.has(ANAHTAR));
        """, SON_TASLAK.replace('taslakYaz(ad, {sha256: "a".repeat(64)', 'taslakYaz(ad, {sha256: "b".repeat(64)'))

    def test_guncel_taslakla_ayni_metni_tasiyan_eski_taslak_soru_sormadan_silinir(self):
        self.calistir("""
          assert.equal(kutu, undefined);
          assert.equal(depo.has(ANAHTAR), false);
          assert.notEqual(eylemler.disabled, true);
        """, SON_TASLAK.replace('metin: "Yeni kayıt.", yol', "metin: yerel, yol"))

    def test_kayit_reddedilirse_yazilan_metin_tarayicida_kalir(self):
        self.calistir("""
          const ad = "sontaslak:deneme";
          const guncel = {sha256: "b".repeat(64), metin: "Eski metin.", yol: "tur-02/draft.md"};
          const panel = sonTaslakDuzenleyici(guncel, async () => {
            throw Object.assign(new Error("değişti"), {durum: 409, kod: "degisti"});
          }, oge("fieldset"), async () => {}, ad);
          await tusBul(panel, "son_taslagi_duzenle").tetikle("click");
          const alan = dugumBul(panel, d => d.tur === "textarea");
          alan.value = "Son yazdığım cümle.";               // gecikmeli taslak kaydı henüz çalışmadı
          await dugumBul(panel, d => d.tur === "form").tetikle("submit");
          assert.deepEqual(JSON.parse(depo.get(TASLAK_ONEKI + ad)),
            {sha256: "b".repeat(64), metin: "Son yazdığım cümle."});
        """, DEPO)


KENDI_MADDEM = DEPO + """
  const ad = "karar:deneme";
  const madde = {action: "Adresi ekle", title: "Adres", location: "Son bölüm"};
  const kur = (taslaktaki, kayittaki) => {
    taslakYaz(ad, {round: 1, beklenen_sha256: "a".repeat(64), plan: [], ask: [], user_items: taslaktaki});
    const guncel = {round: 1, sha256: "b".repeat(64), plan: [], ask: [], user_items: kayittaki};
    const sonuc = {};
    sonuc.form = kararFormu(guncel, "", async (body) => {
      sonuc.giden = body;
      return {kararlar: {...guncel, sha256: "c".repeat(64)}};
    }, async () => {}, false, ad);
    sonuc.uyari = dugumBul(sonuc.form, d => d.className.split(" ").includes("taslak-cakismasi"));
    sonuc.uygula = async () => {
      await tusBul(sonuc.form, "secimlerimi_uygula").tetikle("click");
      await sonuc.form.tetikle("submit", {submitter: tusBul(sonuc.form, "kaydet")});
      return sonuc.giden.user_items.map(m => [m.action, m.severity, m.location ?? ""]);
    };
    return sonuc;
  };
"""


class KendiMaddemCakismasi(unittest.TestCase):
    """Hata (f): yalnızca önemi (ya da yeri, notu) değişen kullanıcı maddesi iki kez gönderilmez."""

    def calistir(self, senaryo):
        arayuz.TestUiIstemci().javascript_calistir(KENDI_MADDEM + senaryo)

    def test_onem_farki_gorunur_ve_tek_madde_gider(self):
        self.calistir("""
          const s = kur([{...madde, severity: "kritik"}], [{...madde, severity: "minor"}]);
          const yazilan = metin(s.uyari);
          assert.ok(yazilan.includes("güncel kayıtta «Adresi ekle» (Önem: " + yazi("minor") + ")"), yazilan);
          assert.ok(yazilan.includes("bu tarayıcıda «Adresi ekle» (Önem: " + yazi("kritik") + ")"), yazilan);
          assert.deepEqual(await s.uygula(), [["Adresi ekle", "kritik", "Son bölüm"]]);
        """)

    def test_yer_farki_da_gorunur_ve_tek_madde_gider(self):
        self.calistir("""
          const s = kur([{...madde, severity: "minor", location: "Giriş"}], [{...madde, severity: "minor"}]);
          const yazilan = metin(s.uyari);
          assert.ok(yazilan.includes("«Adresi ekle» (Yer: «Son bölüm»)"), yazilan);
          assert.ok(yazilan.includes("«Adresi ekle» (Yer: «Giriş»)"), yazilan);
          assert.deepEqual(await s.uygula(), [["Adresi ekle", "minor", "Giriş"]]);
        """)

    def test_baska_maddeler_korunur_degisen_madde_yerinde_guncellenir(self):
        self.calistir("""
          const telefon = {action: "Telefonu ekle", severity: "minor"};
          const tarih = {action: "Tarihi ekle", severity: "major"};
          const s = kur([{...madde, severity: "kritik"}, telefon], [tarih, {...madde, severity: "minor"}]);
          assert.deepEqual(await s.uygula(),
            [["Tarihi ekle", "major", ""], ["Adresi ekle", "kritik", "Son bölüm"], ["Telefonu ekle", "minor", ""]]);
        """)

    def test_ayni_eylemi_iki_kez_tasiyan_taslak_iki_madde_olarak_kalir(self):
        # Yazar aynı eylemi bilerek iki ayrı yer için eklediyse ikisi de gider; biri ötekini ezmez.
        self.calistir("""
          const s = kur([{...madde, severity: "kritik", location: "Giriş"}, {...madde, severity: "kritik", location: "Sonuç"}],
                        [{...madde, severity: "minor"}]);
          assert.deepEqual(await s.uygula(),
            [["Adresi ekle", "kritik", "Giriş"], ["Adresi ekle", "kritik", "Sonuç"]]);
        """)


class KarttaSatirIciKod(unittest.TestCase):
    """Karar kartında `...` satır içi kod olarak, HTML yorumlanmadan gösterilir."""

    def test_baslik_gerekce_ve_soru_kodu_metin_olarak_gosterir(self):
        arayuz.TestUiIstemci().javascript_calistir("""
          const madde = {id: "P-01", ledger_id: "I-001", severity: "major", decision: null, note: "",
                         title: "Komutu düzelt: `rm -rf <b>x</b>` yerine `rm *_yedek_*`",
                         rationale: "Hakem `<img src=x onerror=alert(1)>` yazmış; *vurgu* değil.",
                         author_question: "Sürüm `2.1` mi?", author_input: "", action: "Düzelt", location: "Giriş"};
          const kart = kararKarti(madde, "plan", false);
          const kodlar = [];
          (function gez(d) { if (typeof d === "string") return; if (d.tur === "code") kodlar.push(d.textContent); d.children.forEach(gez); })(kart);
          assert.deepEqual(kodlar, ["rm -rf <b>x</b>", "rm *_yedek_*", "<img src=x onerror=alert(1)>", "2.1"]);
          const baslik = dugumBul(kart, d => d.tur === "h4");
          assert.deepEqual(baslik.children.map(c => typeof c === "string" ? c : "<" + c.tur + ">"),
            ["Komutu düzelt: ", "<code>", " yerine ", "<code>"]);
          // Yıldız ve alt çizgi vurgu sanılmaz: düz metin olarak kalır.
          const duz = [];
          (function gez(d) { if (typeof d === "string") { duz.push(d); return; } d.children.forEach(gez); })(kart);
          assert.ok(duz.some(p => p.includes("*vurgu* değil.")), duz.join("|"));
          assert.equal(dugumBul(kart, d => d.tur === "em" || d.tur === "b" || d.tur === "img"), undefined);
        """)

    def test_kodlu_metin_kenar_durumlari(self):
        arayuz.TestUiIstemci().javascript_calistir("""
          const parcala = (m) => kodluMetin(oge("p"), m).children.map(c => typeof c === "string" ? c : ["code", c.textContent]);
          assert.deepEqual(parcala("düz metin"), ["düz metin"]);
          assert.deepEqual(parcala("tek ` işareti"), ["tek ` işareti"]);
          assert.deepEqual(parcala("``a ` b`` son"), [["code", "a ` b"], " son"]);
          assert.deepEqual(parcala("`a` ve `b`"), [["code", "a"], " ve ", ["code", "b"]]);
          assert.deepEqual(parcala(null), []);
          assert.deepEqual(parcala("satır\\n`kod` satırı"), ["satır\\n", ["code", "kod"], " satırı"]);
        """)

    def test_arayuz_html_olarak_yazmaz(self):
        for ad in ("app.js", "markdown.js", "dom.js"):
            kaynak = (arayuz.STATIK / ad).read_text(encoding="utf-8")
            for yasak in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
                self.assertNotIn(yasak, kaynak, f"{ad}: {yasak}")

    def test_fark_gorunumu_satir_sonu_notunu_konum_satiri_gibi_gosterir(self):
        arayuz.TestUiIstemci().javascript_calistir("""
          assert.equal(farkSinifi("\\\\ Dosyanın sonunda satır sonu yok"), "fark-konum");
          assert.equal(farkSinifi("-Saat 10."), farkSinifi("-x"));
          assert.notEqual(farkSinifi("+Saat 11."), "fark-konum");
        """)


if __name__ == "__main__":
    unittest.main()
