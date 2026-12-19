"""0.12.3.1: 0.12.2 incelemesinin bulduğu hatalar (gerileme testleri).

Her test beklenen doğru davranışı tarif eder; sınıfların ilk testi incelemeyi yapanın yazdığı testtir ve 0.12.2'de
başarısız oluyordu. Örnekler depo içindeki sahte modelleri ve tarayıcı taklidini (Node.js) kullanır.

- KararTaslagi: tarayıcıdaki eski karar taslağı, o arada başka yerde kaydedilen kararların üzerine yazılmaz.
- DuzeltmeKaniti: düzelticinin "uyguladım" dediği ama metinde bulunmayan değişiklik uygulanmış sayılmaz.
- BagimsizHakem: görev değişince bağımsız hakemin eski raporu son kabule taşınmaz.
- SonKabulFarki, KucukDuzeltmeler: aynı incelemenin küçük bulguları.
"""

import json
import pathlib
import re
import unittest
from unittest import mock

from tests import test_holdout as ho_test
from tests import test_loop as dongu
from tests import test_ui_istemci as arayuz
from theaipanel import brief, holdout, ledger, loop

KOK = pathlib.Path(__file__).resolve().parents[1]

# Tarayıcıda saklı eski taslak (ret, kendi maddesi yok) ve sunucudaki daha yeni kayıt (kabul + "Adresi ekle").
CAKISMA = """
  const depo = new Map();
  globalThis.localStorage = {
    getItem: k => depo.get(k) ?? null,
    setItem: (k, v) => depo.set(k, v),
    removeItem: k => depo.delete(k),
  };
  const ANAHTAR = "theaipanel-taslak:karar:deneme";
  const eski = {
    round: 1, beklenen_sha256: "a".repeat(64),
    plan: [{id: "P-01", decision: "ret", note: "gerek yok"}], ask: [],
    user_items: [{action: "Telefonu ekle", severity: "minor"}],
  };
  depo.set(ANAHTAR, JSON.stringify(eski));
  const guncel = {
    round: 1, sha256: "b".repeat(64),
    plan: [{id:"P-01", ledger_id:"I-001", title:"Saat", action:"Saati düzelt",
            severity:"major", decision:"kabul"}],
    ask: [], user_items: [{action:"Adresi ekle", severity:"minor"}],
  };
  let giden;
  const form = kararFormu(guncel, "", async body => {
    giden = body;
    return {kararlar: {...guncel, sha256: "c".repeat(64)}};
  }, async () => {}, false, "karar:deneme");
  const kaydet = dugumBul(form, d => d.tur === "button" && d.textContent === yazi("kaydet"));
  const kutu = dugumBul(form, d => d.className === "uyari taslak-cakismasi");
  const alanlar = dugumBul(form, d => d.tur === "fieldset");
  const tus = ad => dugumBul(form, d => d.tur === "button" && d.textContent === yazi(ad));
  const metin = d => typeof d === "string" ? d : d.textContent + d.children.map(metin).join(" ");
"""


class KararTaslagi(unittest.TestCase):
    def test_eski_taslak_guncel_kaydin_uzerine_yazilmaz(self):
        arayuz.TestUiIstemci().javascript_calistir("""
          const depo = new Map();
          globalThis.localStorage = {
            getItem: k => depo.get(k) ?? null,
            setItem: (k, v) => depo.set(k, v),
            removeItem: k => depo.delete(k),
          };
          const eski = {
            round: 1, beklenen_sha256: "a".repeat(64),
            plan: [{id: "P-01", decision: "ret"}], ask: [], user_items: [],
          };
          depo.set("theaipanel-taslak:karar:deneme", JSON.stringify(eski));
          const guncel = {
            round: 1, sha256: "b".repeat(64),
            plan: [{id:"P-01", ledger_id:"I-001", title:"Saat", action:"Saati düzelt",
                    severity:"major", decision:"kabul"}],
            ask: [], user_items: [{action:"Adresi ekle", severity:"minor"}],
          };
          let giden;
          const form = kararFormu(guncel, "", async body => {
            giden = body;
            return {kararlar: guncel};
          }, async () => {}, false, "karar:deneme");
          // Çakışmayı ayrıca onaylamadan yalnızca Kaydet'e basılıyor.
          const kaydet = dugumBul(form, d => d.tur === "button" && d.textContent === yazi("kaydet"));
          await form.tetikle("submit", {submitter: kaydet});
          if (giden?.beklenen_sha256 === guncel.sha256) {
            assert.deepEqual(
              [giden.plan[0]?.decision, giden.user_items?.map(m => m.action)],
              ["kabul", ["Adresi ekle"]],
              "Eski seçim veya madde listesi güncel sürüm kimliğiyle gönderildi."
            );
          }
        """)


    def test_cakismada_guncel_kayit_gosterilir_ve_iki_surum_karsilastirilir(self):
        arayuz.TestUiIstemci().javascript_calistir(CAKISMA + """
          assert.ok(kutu, "çakışma kullanıcıya gösterilmeli");
          assert.equal(kutu.nitelikler.get("role"), "alert");
          // Kartlar güncel kaydı gösterir; eski seçim forma kendiliğinden girmez.
          assert.equal(alaniBul(form, "note").value, "");
          assert.equal(dugumBul(form, d => d.className.split(" ").includes("madde")).dataset.karar, "kabul");
          const farklar = metin(kutu);
          assert.ok(farklar.includes("P-01 · I-001 Saat · Karar: güncel kayıtta Kabul, bu tarayıcıda Ret"), farklar);
          assert.ok(farklar.includes("P-01 · I-001 Saat · Not: güncel kayıtta boş, bu tarayıcıda «gerek yok»"), farklar);
          assert.ok(farklar.includes(
            "Kendi maddeleriniz: güncel kayıtta «Adresi ekle»; bu tarayıcıda «Telefonu ekle»"), farklar);
          // Seçim yapılana kadar hiçbir şey kaydedilmez, eski seçimler tarayıcıda durur.
          assert.equal(alanlar.disabled, true);
          await form.tetikle("submit", {submitter: kaydet});
          assert.equal(giden, undefined);
          assert.deepEqual(JSON.parse(depo.get(ANAHTAR)), eski);
          assert.equal(kirliTaslaklar.has("karar:deneme"), true);    // sekme kapanırken uyarı verilir
        """)

    def test_guncel_kayitla_devam_eski_secimleri_siler(self):
        arayuz.TestUiIstemci().javascript_calistir(CAKISMA + """
          await tus("guncel_kayitla_devam").tetikle("click");
          assert.equal(depo.has(ANAHTAR), false);
          assert.equal(alanlar.disabled, false);
          assert.equal(dugumBul(form, d => d.className === "uyari taslak-cakismasi"), undefined);
          await form.tetikle("submit", {submitter: kaydet});
          assert.deepEqual([giden.beklenen_sha256, giden.plan[0].decision, giden.user_items.map(m => m.action)],
            [guncel.sha256, "kabul", ["Adresi ekle"]]);
        """)

    def test_secimlerimi_uygula_guncel_kayittaki_kendi_maddelerini_korur(self):
        arayuz.TestUiIstemci().javascript_calistir(CAKISMA + """
          await tus("secimlerimi_uygula").tetikle("click");
          assert.equal(alanlar.disabled, false);
          assert.equal(alaniBul(form, "note").value, "gerek yok");
          // Taslak artık güncel sürüme dayanır: sayfa yenilense çakışma yeniden sorulmaz.
          assert.equal(JSON.parse(depo.get(ANAHTAR)).beklenen_sha256, guncel.sha256);
          await form.tetikle("submit", {submitter: kaydet});
          assert.deepEqual([giden.beklenen_sha256, giden.plan[0].decision, giden.plan[0].note],
            [guncel.sha256, "ret", "gerek yok"]);
          // Kullanıcı açıkça uyguladı: kendi seçimleri gider, güncel kayıttaki "Adresi ekle" de silinmez.
          assert.deepEqual(giden.user_items.map(m => m.action), ["Adresi ekle", "Telefonu ekle"]);
          assert.equal(depo.has(ANAHTAR), false);
        """)

    def test_ayni_surumden_gelen_taslak_eskisi_gibi_geri_yuklenir(self):
        arayuz.TestUiIstemci().javascript_calistir(CAKISMA.replace('"a".repeat(64)', '"b".repeat(64)') + """
          assert.equal(kutu, undefined);
          assert.equal(alanlar.disabled, false);
          assert.equal(alaniBul(form, "note").value, "gerek yok");
          const durum = dugumBul(form, d => d.nitelikler?.get("role") === "status");
          assert.equal(durum.children[0], yazi("taslak_geri_yuklendi") + " ");
          await form.tetikle("submit", {submitter: kaydet});
          assert.deepEqual([giden.plan[0].decision, giden.user_items.map(m => m.action)], ["ret", ["Telefonu ekle"]]);
        """)

    def test_guncel_kayitla_ayni_secimleri_tasiyan_eski_taslak_soru_sormadan_silinir(self):
        senaryo = CAKISMA.replace('plan: [{id: "P-01", decision: "ret", note: "gerek yok"}], ask: [],',
                                  'plan: [{id: "P-01", decision: "kabul"}], ask: [],')
        senaryo = senaryo.replace('user_items: [{action: "Telefonu ekle", severity: "minor"}],',
                                  'user_items: [{action: "Adresi ekle", severity: "minor"}],')
        self.assertNotEqual(senaryo, CAKISMA)
        arayuz.TestUiIstemci().javascript_calistir(senaryo + """
          assert.equal(kutu, undefined);
          assert.equal(alanlar.disabled, false);
          assert.equal(depo.has(ANAHTAR), false);
        """)


class DuzeltmeKaniti(dongu.LoopBase):
    def test_metinde_olmayan_cumle_hakeme_islenmis_diye_sunulmaz(self):
        (self.tmp / "not.md").write_text("Hat 950 metre.\nSaat 10.\n", encoding="utf-8")
        self.reviewers(dongu.review("Hat 950 metre."), dongu.review("Saat 10."), ho_test.CLEAN)
        mesafe = dongu.item("I-001", "major", "kabul", ["A-1"])
        saat = dongu.item("I-002", "major", "kabul", ["B-1"])
        mesafe["title"] = mesafe["plan"]["action"] = "Hattı 900 metre yap"
        saat["title"] = saat["plan"]["action"] = "Saati 11 yap"
        self.queues["editor"] = [dongu.editor([mesafe, saat]), ho_test.editor_empty()]
        calisma = self.start()
        # Düzeltici saati değiştirmediği hâlde raporunda iki işlemi de tamamladığını söylüyor.
        self.queues["reviser"] = ["<replace>" + json.dumps({
            "file": "not.md", "old": "950", "new": "900",
            "report": "P-01: uygulandi\nP-01 cümle: «Hat 900 metre.»\n"
                      "P-02: uygulandi\nP-02 cümle: «Saat 11.»",
        })]
        self.reviewers(ho_test.CLEAN, ho_test.CLEAN, ho_test.CLEAN)
        self.assertEqual(self.cont(calisma), 0)
        tur = calisma / "tur-02"
        self.assertEqual((tur / "draft.md").read_text(encoding="utf-8"), "Hat 900 metre.\nSaat 10.\n")
        istem = (tur / "prompts" / "A.md").read_text(encoding="utf-8")
        bolum = istem.partition("### Yazarın onayladığı ve metne işlenen düzeltmeler")[2].split("\n#")[0]
        kayitlar = json.loads((calisma / "ledger.json").read_text(encoding="utf-8"))
        durumlar = {k["id"]: k["history"][0].get("applied") for k in kayitlar}
        self.assertTrue(durumlar["I-001"], "Metinde doğrulanan düzeltme korunmalı.")
        self.assertEqual((durumlar["I-002"], "Saati 11 yap" in bolum), (False, False),
                         "Saat değişmediği hâlde kayıtta veya hakem isteminde uygulanmış görünüyor.")


    def test_sonraki_hakemden_dogrulanamayan_duzeltmeyi_denetlemesi_istenir(self):
        self.test_metinde_olmayan_cumle_hakeme_islenmis_diye_sunulmaz()
        calisma = next((self.tmp / "runs").iterdir())
        istem = (calisma / "tur-02" / "prompts" / "A.md").read_text(encoding="utf-8")
        bolum = istem.partition("### Yazarın onayladığı ama metne işlendiği doğrulanamayan düzeltmeler")[2].split("\n#")[0]
        self.assertIn("Saati 11 yap", bolum)
        self.assertNotIn("Hattı 900 metre yap", bolum)
        self.assertIn("denetle", bolum)
        kayitlar = {k["id"]: k for k in json.loads((calisma / "ledger.json").read_text(encoding="utf-8"))}
        self.assertEqual(kayitlar["I-002"]["history"][0]["uygulama"], "dogrulanamadi")
        cikti = "\n".join(self.out)
        self.assertIn("bildirdiği cümle metinde yok", cikti)
        self.assertRegex(cikti, r"bildirdiği cümle metinde yok[^\n]*: P-02 \(I-002\)")
        self.assertIn("raporlanan cümle metinde birebir bulunamadı (P-02)",
                      (calisma / "tur-01" / "revision.md").read_text(encoding="utf-8"))

    def test_yalnizca_cumlesi_bulunmayan_madde_dogrulanamadi_sayilir(self):
        maddeler = [{"id": "P-01", "ledger_id": "I-001"}, {"id": "P-02", "ledger_id": "I-002"},
                    {"id": "P-03", "ledger_id": "I-003"}, {"id": "P-04", "ledger_id": "I-004"}]
        rapor = ("P-01: uygulandi\nP-01 cümle: «Hat 900 metre.»\n"
                 "P-02: uygulandi\nP-02 cümle: «Saat 11.»\n"
                 "P-03: uygulandi\n"                                     # silme: bildirilecek yeni cümle yok
                 "P-04: uygulanamadi — bilgi yok\nP-04 cümle: «Uydurma.»")
        durumlar = loop.madde_durumlari(rapor, maddeler, "Hat 950 metre.\nSaat 10.\nFazla.\n",
                                        "Hat 900 metre.\nSaat 10.\n")
        self.assertEqual(durumlar, {"I-001": "uygulandi", "I-002": "dogrulanamadi", "I-003": "uygulandi",
                                    "I-004": "uygulanamadi"})
        # Tırnak ve boşluk farkı (tipografik tırnak, satır sonu) doğrulamayı düşürmez.
        self.assertEqual(loop.madde_durumlari("P-01: uygulandi\nP-01 cümle: «Hat  900\nmetre.»", maddeler[:1],
                                              "Hat 950 metre.\n", "Hat 900 metre.\n"), {"I-001": "uygulandi"})

    def test_dogrulanamayan_duzeltme_hakem_kurallarinda_ayri_baslikta(self):
        def kayit(kimlik, baslik, uygulama):
            return {"id": kimlik, "title": baslik, "severity": "major", "status": "acik", "first_round": 1,
                    "history": [{"round": 1, "user_decision": "kabul", "plan_id": "P-01",
                                 "uygulama": uygulama, "applied": uygulama == "uygulandi"}]}
        metin = ledger.reviewer_rules_text([kayit("I-001", "Mesafe", "uygulandi"),
                                            kayit("I-002", "Saat", "dogrulanamadi"),
                                            kayit("I-003", "Adres", "uygulanamadi")], 2)
        islenen, _, kalan = metin.partition("### Yazarın onayladığı ama metne işlendiği doğrulanamayan düzeltmeler")
        self.assertIn("- Mesafe (tur 1)", islenen)
        self.assertNotIn("Saat", islenen)
        self.assertIn("- Saat (tur 1)", kalan)
        self.assertNotIn("Adres", metin, "uygulanamayan madde açık kalır; hakeme işlenmiş ya da belirsiz diye sunulmaz")


class BagimsizHakem(dongu.LoopBase):
    def test_okur_degistiginde_eski_rapor_yeni_gorev_icin_kullanilmaz(self):
        self.cfg["holdout"] = {"adapter": "kimi", "enabled": True, "model": "deneme"}
        eski_bulgu = "Çocuklar için metreyi somut bir örnekle açıkla."
        ilk_rapor = json.loads(ho_test.HOLDOUT_REVIEW)
        ilk_rapor["findings"][0]["problem"] = eski_bulgu
        self.queues["kimi"] = [json.dumps(ilk_rapor), ho_test.CLEAN]
        self.reviewers(ho_test.CLEAN, ho_test.CLEAN, ho_test.CLEAN)
        self.queues["editor"] = [ho_test.editor_empty(), ho_test.editor_empty()]
        (self.tmp / "brief.md").write_text("## Okur\nÇocuklar\n", encoding="utf-8")
        with mock.patch.object(holdout, "make_adapter", self.make):
            calisma = self.start()
            self.assertEqual(self.cont(calisma), 0)
            self.assertEqual(len(self.queues["kimi"]), 1)
            yeni = self.tmp / "uzmanlar.md"
            yeni.write_text("## Okur\nUzmanlar\n", encoding="utf-8")
            self.assertEqual(brief.update_brief(calisma, yeni, "Okur değişti", lambda _: True, self.out.append), 0)
            self.reviewers(ho_test.CLEAN, ho_test.CLEAN, ho_test.CLEAN)
            self.assertEqual(self.cont(calisma), 0)  # Yeni görevle hakem ve editör turu
            self.assertEqual(self.cont(calisma), 0)  # Son kabul
        ikinci = (calisma / "tur-02/prompts/A.md").read_text(encoding="utf-8")
        self.assertIn("Uzmanlar", ikinci)
        son = (calisma / "son-kabul.md").read_text(encoding="utf-8")
        self.assertEqual((eski_bulgu in son, len(self.queues["kimi"])), (False, 0),
                         "Eski rapor son kabulde göründü veya bağımsız hakem yeni görevi incelemedi.")


    def _son_kabule_gel(self):
        self.cfg["holdout"] = {"adapter": "kimi", "enabled": True, "model": "deneme"}
        self.queues["kimi"] = [ho_test.HOLDOUT_REVIEW]
        self.reviewers(ho_test.CLEAN, ho_test.CLEAN, ho_test.CLEAN)
        self.queues["editor"] = [ho_test.editor_empty()]
        with mock.patch.object(holdout, "make_adapter", self.make):
            calisma = self.start()
            self.assertEqual(self.cont(calisma), 0)
        return calisma, holdout.current_final_draft(calisma)

    def test_ayni_gorev_ve_ayni_rolde_rapor_yeniden_kullanilir(self):
        calisma, taslak = self._son_kabule_gel()
        kayit = holdout.last_result(calisma, taslak, entry=self.cfg["holdout"])
        self.assertTrue(kayit and kayit["ok"])
        self.assertEqual(len(kayit["istem_sha256"]), 64)
        with mock.patch.object(holdout, "make_adapter", self.make):
            holdout.maybe_run_at_conclusion(calisma, taslak, self.cfg, self.out.append)   # kuyruk boş: çağrı olsa patlar
        self.assertEqual(self.queues["kimi"], [])
        self.assertIn("## 6. Bağımsız hakem", (calisma / "son-kabul.md").read_text(encoding="utf-8"))

    def test_rol_ayari_degisince_bagimsiz_hakem_yeniden_calisir(self):
        calisma, taslak = self._son_kabule_gel()
        self.cfg["holdout"] = dict(self.cfg["holdout"], model="baska-model")
        self.assertIsNone(holdout.last_result(calisma, taslak, entry=self.cfg["holdout"]))
        self.queues["kimi"] = [ho_test.CLEAN]
        with mock.patch.object(holdout, "make_adapter", self.make):
            holdout.maybe_run_at_conclusion(calisma, taslak, self.cfg, self.out.append)
        self.assertEqual(self.queues["kimi"], [], "yeni rol ayarıyla yeniden çağrılmalı")
        meta = json.loads((calisma / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(meta["holdout_runs"]), 2, "eski rapor geçmişte kalır")

    def test_eski_surumun_kaydi_saklanan_istem_dosyasiyla_eslesir(self):
        calisma, taslak = self._son_kabule_gel()
        yol = calisma / "run.json"
        meta = json.loads(yol.read_text(encoding="utf-8"))
        for alan in ("istem_sha256", "rol_izi"):        # 0.12.2 ve öncesinin kaydında bu alanlar yok
            meta["holdout_runs"][-1].pop(alan)
        yol.write_text(json.dumps(meta), encoding="utf-8")
        self.assertTrue(holdout.last_result(calisma, taslak, entry=self.cfg["holdout"]))
        istem = next((calisma / "holdout").glob("prompt-*.md"))
        istem.write_text(istem.read_text(encoding="utf-8") + "\nbaşka görev\n", encoding="utf-8")
        self.assertIsNone(holdout.last_result(calisma, taslak))

    def test_rapor_hakemin_neyi_gordugunu_dogru_anlatir(self):
        calisma, _taslak = self._son_kabule_gel()
        md = (calisma / "holdout" / "holdout.md").read_text(encoding="utf-8")
        self.assertIn("diğer modellerin raporlarını görmedi", md)
        self.assertIn("görev tanımınız, ölçütünüz ve önceki kararlarınızla birlikte", md)
        self.assertNotIn("yalnızca son taslağı gördü", md)


class SonKabulFarki(dongu.LoopBase):
    """Son kabulde önce bütünün farkı: yalnızca son turun farkı, önceki turlarda değişeni göstermez."""

    def _iki_tur(self):
        (self.tmp / "not.md").write_text("Hat 950 metre.\nSaat 10.\n", encoding="utf-8")
        self.reviewers(dongu.review("Hat 950 metre."), ho_test.CLEAN, ho_test.CLEAN)
        self.queues["editor"] = [dongu.editor([dongu.item("I-001", "major", "kabul", ["A-1"])]),
                                 dongu.editor([], resolved=["I-001"])]
        calisma = self.start()
        self.queues["reviser"] = ["<replace>" + json.dumps({
            "file": "not.md", "old": "950", "new": "900",
            "report": "P-01: uygulandi\nP-01 cümle: «Hat 900 metre.»"})]
        self.reviewers(ho_test.CLEAN, ho_test.CLEAN, ho_test.CLEAN)
        self.assertEqual(self.cont(calisma), 0)          # tur 1 uygulanır, tur 2 temiz
        self.assertEqual(self.cont(calisma), 0)          # tur 2'de değişiklik yok → son kabul
        self.assertIn("awaiting_final_acceptance", json.loads((calisma / "run.json").read_text(encoding="utf-8")))
        return calisma

    def test_son_kabul_raporu_ilk_metinden_son_taslaga_farki_one_koyar(self):
        calisma = self._iki_tur()
        son = (calisma / "son-kabul.md").read_text(encoding="utf-8")
        butun, _, son_tur = son.partition("## 1. Son düzeltme (onaylı maddeler)")
        self.assertIn("## Baştan sona: ilk metin → son taslak", butun)
        self.assertIn("-Hat 950 metre.", butun)
        self.assertIn("+Hat 900 metre.", butun)
        self.assertNotIn("Hat 950 metre.", son_tur, "son turda metin değişmedi: ilk turun değişikliği yalnızca üstte")

    def test_arayuz_verisi_farki_tasir_ve_duzenlemeyi_izler(self):
        from theaipanel.hizmet import durum as drm
        calisma = self._iki_tur()
        veri = drm.ayrinti(calisma)
        self.assertEqual(veri["durum"], "son_kabul")
        self.assertIn("-Hat 950 metre.\n+Hat 900 metre.", veri["bastan_sona_fark"])
        taslak = holdout.current_final_draft(calisma)
        taslak.write_text("Hat 950 metre.\nSaat 10.\n", encoding="utf-8")     # yazar elle ilk hâline döndürdü
        self.assertEqual(drm.ayrinti(calisma)["bastan_sona_fark"], "")

    def test_metindeki_kod_citi_fark_blogunu_kapatmaz(self):
        satirlar = loop._fenced_text("--- a\n+++ b\n@@ -1 +1 @@\n ```python\n-x = 1\n+x = 2\n ```\n")
        self.assertEqual((satirlar[0], satirlar[2]), ("````diff", "````"))
        self.assertEqual(loop._fenced_text("-a\n+b\n")[0], "```diff")

    def test_son_kabul_ekrani_farki_dugmelerden_once_gosterir(self):
        arayuz.TestUiIstemci().javascript_calistir("""
          const panel = bastanSonaPaneli("--- ilk\\n+++ son\\n@@ -1 +1 @@\\n-Hat 950 metre.\\n+Hat 900 metre.\\n");
          assert.equal(panel.className, "panel bastan-sona");
          assert.equal(dugumBul(panel, d => d.tur === "h2").textContent, yazi("bastan_sona"));
          const satirlar = dugumBul(panel, d => d.tur === "code").children;
          assert.deepEqual(satirlar.map(s => [s.className, s.textContent]).slice(3),
            [["fark-sil", "-Hat 950 metre."], ["fark-ekle", "+Hat 900 metre."]]);
          const ayni = bastanSonaPaneli("");
          assert.equal(dugumBul(ayni, d => d.textContent === yazi("bastan_sona_ayni")).tur, "p");
        """)
        kaynak = (KOK / "src" / "theaipanel" / "ui" / "static" / "app.js").read_text(encoding="utf-8")
        goster = kaynak[kaynak.index("const govde = document.createDocumentFragment();"):]
        self.assertLess(goster.index("bastanSonaPaneli(veri.bastan_sona_fark)"), goster.index("DURUM_EYLEMLERI"),
                        "fark, son kabul düğmelerinden önce eklenmeli")
        self.assertIn(".bastan-sona h2", kaynak[kaynak.index("async function kararPenceresi"):][:700],
                      "'Sıra sizde' penceresi kapanınca odak farka gitmeli")


class KucukDuzeltmeler(unittest.TestCase):
    def test_hidden_ozelligi_display_veren_siniflarda_da_gizler(self):
        css = (KOK / "src" / "theaipanel" / "ui" / "static" / "style.css").read_text(encoding="utf-8")
        # "Kalan 0 öneriyi kabul et" düğmeleri: .toplu-karar display:flex verir, hidden özelliğini ezerdi.
        self.assertRegex(css, r"(?m)^\.toplu-karar \{[^}]*display:\s*flex")
        self.assertRegex(css, r"(?m)^\[hidden\] \{\s*display:\s*none !important;\s*\}")

    def test_verify_uyarisi_kaynak_kurulum_gerektigini_soyler(self):
        from theaipanel import conditions
        uyari = "\n".join(conditions.drift_warning(["agy: 1.0 → 1.1 (doğrulanmış sürümden farklı)"]))
        self.assertIn("theaipanel verify", uyari)
        self.assertIn("yalnızca kaynak depodan kurulumda çalışır", uyari)
        # Komut tablosu 0.12.3.3'te README'den kullanım kılavuzuna taşındı.
        kilavuz = (KOK / "docs" / "kilavuz.md").read_text(encoding="utf-8")
        satir = next(s for s in kilavuz.splitlines() if s.startswith("| `theaipanel verify"))
        self.assertIn("Yalnızca kaynak depodan kurulumda çalışır", satir)

    def test_vscode_nonce_kriptografik_kaynaktan_uretilir(self):
        ortak = KOK / "vscode" / "ortak"
        kopru = (ortak / "kopru.ts").read_text(encoding="utf-8")
        govde = re.search(r"export function nonceUret\(\): string \{(.*?)\n\}", kopru, re.S).group(1)
        self.assertIn("randomBytes(", govde)
        self.assertIn('import {randomBytes} from "node:crypto";', kopru)
        for dosya in sorted(ortak.glob("*.ts")):
            self.assertNotIn("Math.random", dosya.read_text(encoding="utf-8"), dosya.name)


if __name__ == "__main__":
    unittest.main()
