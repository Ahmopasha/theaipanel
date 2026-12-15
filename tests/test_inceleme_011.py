"""The AI Panel 0.11.0 dış incelemesindeki bulgular için gerileme testleri (0.11.1).

Her test bir bulgunun başarısız senaryosunu tarif eder; numaralar inceleme belgesindeki maddelerdir. Yalnızca geçici
klasörler, sentetik veri ("DENEME-KODU") ve sahte modeller kullanılır.
"""
import hashlib
import io
import json
import pathlib
from contextlib import redirect_stdout
from unittest import mock

import yaml

from tests import test_mcp
from tests.test_holdout import CLEAN, editor_empty
from tests.test_loop import LoopBase, editor, item, review
from theaipanel import arsiv, cli, config, kaldir, kararlar, loop, performans, uygulama
from theaipanel import round as rnd
from theaipanel.config import calisma_ayarlari, calisma_ayarlarini_yaz, rol_hatalari
from theaipanel.hizmet import ayarlar as hz_ayarlar
from theaipanel.hizmet import durum as drm
from theaipanel.kilit import calisma_kilidi
from theaipanel.ui import api

import unittest


class HizmetTabani(unittest.TestCase):
    """MCP testlerinin sahte kurulumu; işlemler hizmet katmanından (web ile aynı yol) yapılır."""

    def setUp(self):
        self.t = test_mcp.TestMcp()
        self.t.setUp()
        self.addCleanup(self.t.tearDown)
        self.addCleanup(self.t.doCleanups)
        self.cfg = self.t.cfg
        self.cfg["gate"] = "manual"
        self.cfg["data_guard"] = {"enabled": True, "patterns": ["DENEME-KODU"]}
        self.i = self.t.istemci()
        self.isler = self.i.sunucu.isler

    def kapida(self):
        ad, _b = self.t.baslamis(self.i)
        return ad, self.t.works / ad

    def hepsini_kabul_et(self, ad, kararlar_):
        body = {"round": kararlar_["round"], "user_items": [], "beklenen_sha256": kararlar_["sha256"],
                "plan": [{"id": m["id"], "decision": "kabul"} for m in kararlar_["plan"]]}
        return api.kararlari_kaydet(ad, body, self.cfg, self.isler)

    def son_kabule(self, ad):
        for _x in range(5):
            b = api.calisma(ad, self.isler, self.cfg)
            if b["durum"] == "son_kabul":
                return b
            self.hepsini_kabul_et(ad, b["kararlar"])
            api.devam(ad, {}, self.cfg, self.isler)
            self.t.bekle(self.i, ad)
        self.fail("son kabule ulaşılamadı")


# --- 1 · Gösterilen işlem ile çalıştırılan işlem aynı kalsın --------------------------------------------------
class TestIslemIzi(HizmetTabani):
    def test_onaydan_sonra_eklenen_hakemle_devam_edilmez(self):
        ad, run = self.kapida()
        b = api.calisma(ad, self.isler, self.cfg)
        self.hepsini_kabul_et(ad, b["kararlar"])
        iz = api.calisma(ad, self.isler, self.cfg)["islem_izi"]
        ayar = calisma_ayarlari(run)
        ayar["reviewers"].append({"id": "yeni-hakem", "adapter": "sahte", "model": "sahte-2", "enabled": True})
        calisma_ayarlarini_yaz(run, ayar)
        with self.assertRaises(api.ApiHatasi) as h:
            api.devam(ad, {"beklenen_iz": iz}, self.cfg, self.isler)
        self.assertEqual((h.exception.kod, h.exception.ek.get("kod")), (409, "degisti"))
        self.assertIn("alicilar", h.exception.ek["degisen"])
        self.assertFalse((run / "tur-02").exists())

    def test_onaydan_sonra_karar_modu_degisirse_devam_edilmez(self):
        ad, run = self.kapida()
        b = api.calisma(ad, self.isler, self.cfg)
        self.hepsini_kabul_et(ad, b["kararlar"])
        iz = api.calisma(ad, self.isler, self.cfg)["islem_izi"]
        meta = rnd.load_run(run)
        meta["gate"] = "auto"
        (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
        with self.assertRaises(api.ApiHatasi) as h:
            api.devam(ad, {"beklenen_iz": iz}, self.cfg, self.isler)
        self.assertIn("gate", h.exception.ek["degisen"])
        self.assertFalse((run / "tur-02").exists())

    def test_karar_ekraninda_kalan_sekme_son_kabulu_vermez(self):
        ad, run = self.kapida()
        self.son_kabule(ad)
        with self.assertRaises(api.ApiHatasi) as h:
            api.bitir(ad, self.cfg, self.isler, govde={"niyet": "acik_maddelerle"})
        self.assertEqual(h.exception.kod, 409)
        self.assertNotIn("finished", rnd.load_run(run))
        self.assertEqual(drm.durum(run), "son_kabul")

    def test_baslatma_onayi_olcut_dahil_icerige_baglidir(self):
        ad = self.t.yeni(self.i)
        run = self.t.works / ad
        imza = api._ozet(run, "general")[3]
        self.assertNotEqual(imza, api._ozet(run)[3], "Ölçüt imzaya girmeli.")
        (run / "brief.md").write_text("# Brief\n\nYeni amaç.\n", encoding="utf-8")
        with self.assertRaises(api.ApiHatasi) as h:
            api.baslat(ad, {"olcut": "general", "imza": imza, "onay": True, "gonderim_onayi": True},
                       self.cfg, self.isler)
        self.assertEqual(h.exception.ek.get("kod"), "degisti")
        self.assertFalse((run / "run.json").exists())

    def test_imzasiz_alici_onayi_icerige_bagli_sayilmaz(self):
        ad = self.t.yeni(self.i)
        run = self.t.works / ad
        iz = api.alici_izi(api.saglayicilar(api.calisma_cfg(self.cfg, run)))
        with self.assertRaises(api.ApiHatasi) as h:
            api.baslat(ad, {"olcut": "general", "gonderim_onayi": iz}, self.cfg, self.isler)
        self.assertEqual(h.exception.ek.get("kod"), "gonderim_onayi")
        self.assertTrue(h.exception.ek.get("imza"), "Onay sorusu bağlı olduğu imzayı taşımalı.")

    def test_karar_icerigi_ve_ozeti_ayni_okumadan(self):
        ad, run = self.kapida()
        yol = run / "tur-01" / "decisions.yaml"
        gercek = pathlib.Path.read_bytes
        okunan = []

        def say(p):
            if p.name == "decisions.yaml":
                okunan.append(p)
            return gercek(p)
        with mock.patch.object(pathlib.Path, "read_bytes", say):
            bilgi = drm.ayrinti(run)
        self.assertTrue(bilgi["kararlar"])
        self.assertEqual(len([p for p in okunan if p == yol]), 1, "decisions.yaml bir kez okunmalı")
        self.assertEqual(bilgi["kararlar"]["sha256"], hashlib.sha256(yol.read_bytes()).hexdigest())


# --- 2 · Gönderilecek içerik her yolda denetlenir --------------------------------------------------------------
class TestVeriKorumaYollari(HizmetTabani):
    def test_web_devaminda_karar_metni_taranir(self):
        ad, run = self.kapida()
        yol = run / "tur-01" / "decisions.yaml"
        doc = yaml.safe_load(yol.read_text(encoding="utf-8"))
        for m in doc["plan"]:
            m["decision"] = "kabul"
        doc["plan"][0]["action"] = "DENEME-KODU ekle."        # dosya terminalde düzenlenmiş
        yol.write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
        with self.assertRaises(api.ApiHatasi) as h:
            api.devam(ad, {}, self.cfg, self.isler)
        self.assertEqual(h.exception.ek.get("kod"), "veri_koruma_onay")
        self.assertFalse((run / "tur-02").exists())

    def test_webde_onaylanan_karar_metni_yeniden_sorulmaz(self):
        ad, run = self.kapida()
        b = api.calisma(ad, self.isler, self.cfg)["kararlar"]
        body = {"round": b["round"], "user_items": [{"action": "DENEME-KODU satırını düzelt."}],
                "beklenen_sha256": b["sha256"], "plan": [{"id": m["id"], "decision": "kabul"} for m in b["plan"]]}
        with self.assertRaises(api.ApiHatasi):
            api.kararlari_kaydet(ad, body, self.cfg, self.isler)
        api.kararlari_kaydet(ad, {**body, "onay": True}, self.cfg, self.isler)
        api.devam(ad, {}, self.cfg, self.isler)          # aynı içerik onaylandı: yeniden sorulmaz
        self.t.bekle(self.i, ad)
        self.assertTrue((run / "tur-02").exists())


class TestKomutSatiriVeriKoruma(LoopBase):
    def setUp(self):
        super().setUp()
        self.cfg["data_guard"] = {"enabled": True, "patterns": ["DENEME-KODU"]}

    def _tek_oneri(self, max_rounds=2):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        return self.start(max_rounds=max_rounds)

    def test_ayni_adli_taslak_ve_gorev_birbirini_ezmez(self):
        self.cfg["works_dir"] = str(self.tmp / "runs")
        (self.tmp / "taslak").mkdir()
        (self.tmp / "gorev").mkdir()
        (self.tmp / "taslak" / "not.md").write_text("# Not\n\nDENEME-KODU burada.\n", encoding="utf-8")
        (self.tmp / "gorev" / "not.md").write_text("# Görev\n\nAmaç.\n", encoding="utf-8")
        with mock.patch.object(cli, "load_config", return_value=self.cfg), uygulama.gecici(git_commit=False), \
                mock.patch("sys.stdin", io.StringIO("\n")), redirect_stdout(io.StringIO()):
            kod = cli.main(["review", str(self.tmp / "taslak" / "not.md"), "--brief",
                            str(self.tmp / "gorev" / "not.md"), "--rubric", "genel"])
        self.assertEqual(kod, 3)
        self.assertFalse(list((self.tmp / "runs").glob("*/tur-01/prompts/*.md")))

    def test_continue_karar_dosyasindaki_metni_tarar(self):
        run_dir = self._tek_oneri()
        doc = self.decisions(run_dir, 1)
        doc["plan"][0].update(decision="kabul", action="DENEME-KODU yaz.")
        self.save_decisions(run_dir, 1, doc)
        with mock.patch("builtins.input", return_value=""):
            self.assertFalse(cli._kararlar_gonderilebilir(run_dir, self.cfg, False))
        self.assertTrue(cli._kararlar_gonderilebilir(run_dir, self.cfg, True))

    def test_holdout_now_duzenlenen_taslagi_tarar(self):
        self.cfg["holdout"] = {"adapter": "kimi", "model": "fake-kimi", "enabled": False}
        self.cfg["bins"]["kimi"] = "kimi"
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        run_dir = self.start(max_rounds=1)
        self.assertEqual(self.cont(run_dir), 0)
        from theaipanel import holdout
        taslak = holdout.current_final_draft(run_dir)
        taslak.write_text(taslak.read_text(encoding="utf-8") + "\nDENEME-KODU\n", encoding="utf-8")
        with mock.patch.object(holdout, "run_holdout") as calistir, mock.patch("builtins.input", return_value=""), \
                redirect_stdout(io.StringIO()):
            kod = cli.cmd_holdout(mock.Mock(run=str(run_dir), ac=False, kapat=False, simdi=True, yes=False), self.cfg)
        self.assertEqual(kod, 3)
        calistir.assert_not_called()


# --- 3 · Çalışmanın ayarları -------------------------------------------------------------------------------
class TestCalismaAyarlari(HizmetTabani):
    def test_sayfa_calisma_kaydini_gosterir_ve_uyku_ayari_karar_modunu_degistirmez(self):
        ad, run = self.kapida()
        meta = rnd.load_run(run)
        self.assertEqual(meta["gate"], "manual")
        ayar = calisma_ayarlari(run)
        calisma_ayarlarini_yaz(run, {**ayar, "gate": "auto", "max_rounds": 5})     # eski kayıttaki çelişki
        bilgi = hz_ayarlar.calisma_ayarlari_bilgisi(ad, self.cfg, self.isler)
        self.assertEqual(bilgi["ayarlar"]["gate"], "manual")
        self.assertEqual(bilgi["ayarlar"]["max_rounds"], meta["max_rounds"])
        self.assertEqual({c["alan"] for c in bilgi["celiski"]}, {"gate", "max_rounds"} - (
            set() if meta["max_rounds"] != 5 else {"max_rounds"}))
        yeni = dict(bilgi["ayarlar"], keep_awake=not bilgi["ayarlar"]["keep_awake"])
        hz_ayarlar.calisma_ayarlarini_kaydet(ad, {"ayarlar": yeni, "surum": bilgi["surum"]}, self.cfg, self.isler)
        sonra = rnd.load_run(run)
        self.assertEqual((sonra["gate"], sonra["max_rounds"]), (meta["gate"], meta["max_rounds"]))

    def test_eski_ayar_sayfasi_kaydedemez(self):
        ad, run = self.kapida()
        bilgi = hz_ayarlar.calisma_ayarlari_bilgisi(ad, self.cfg, self.isler)
        meta = rnd.load_run(run)
        meta["max_rounds"] = 2
        (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
        with self.assertRaises(api.ApiHatasi) as h:
            hz_ayarlar.calisma_ayarlarini_kaydet(ad, {"ayarlar": bilgi["ayarlar"], "surum": bilgi["surum"]},
                                                 self.cfg, self.isler)
        self.assertEqual(h.exception.kod, 409)
        self.assertEqual(rnd.load_run(run)["max_rounds"], 2)


class TestKapiCeliskisi(LoopBase):
    def test_eski_kayittaki_celiski_otomatik_ilerlemeyi_durdurur(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start(max_rounds=3, gate="auto")
        calisma_ayarlarini_yaz(run_dir, {**(calisma_ayarlari(run_dir) or {}), "gate": "manual"})
        self.assertEqual(loop.kapi_celiskisi(run_dir, rnd.load_run(run_dir)), ["gate"])
        self.cont(run_dir, accept_all=False)            # otomatik karar adımı geçilmez: kullanıcıya gösterilir
        self.assertFalse((run_dir / "tur-02" / "draft.md").exists())


# --- 4 · Kabul, uygulama ve doğrulama ayrı kayıtlar -----------------------------------------------------------
class TestUygulamaKaydi(LoopBase):
    def _iki_madde(self):
        self.reviewers(review("Hat 3000 metre."), review("Toplam 21 cihaz."), CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"]),
                                         item("I-002", "major", "kabul", ["B-1"])])]
        return self.start(max_rounds=2)

    def _kayit(self, run_dir, lid):
        return next(e for e in rnd.load_json(run_dir / "ledger.json") if e["id"] == lid)["history"][0]

    def test_uygulanamadi_denen_madde_uygulanmis_sayilmaz(self):
        run_dir = self._iki_madde()
        self.queues["reviser"] = ['<replace>{"file":"not.md","old":"3000","new":"1200",'
                                  '"report":"P-01: uygulandi\\nP-02: uygulanamadi"}']
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        self.cont(run_dir)
        self.assertTrue(self._kayit(run_dir, "I-001")["applied"])
        ikinci = self._kayit(run_dir, "I-002")
        self.assertFalse(ikinci["applied"])
        self.assertEqual(ikinci["uygulama"], "uygulanamadi")

    def test_taslak_degismezse_hicbir_madde_uygulanmis_sayilmaz(self):
        run_dir = self._iki_madde()
        self.queues["reviser"] = ['<replace>{"file":"not.md","old":"YOK","new":"YOK",'
                                  '"report":"P-01: uygulandi\\nP-02: uygulandi"}']
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        self.cont(run_dir)
        for lid in ("I-001", "I-002"):
            self.assertFalse(self._kayit(run_dir, lid)["applied"], lid)

    def test_sonucu_bildirilmeyen_madde_dogrulanamadi(self):
        durumlar = loop.madde_durumlari("P-01: uygulandi", [{"id": "P-01", "ledger_id": "I-001"},
                                                            {"id": "P-02", "ledger_id": "I-002"}], "a", "b")
        self.assertEqual(durumlar, {"I-001": "uygulandi", "I-002": "dogrulanamadi"})


# --- 5 · Kesintiden dönüş ----------------------------------------------------------------------------------
class TestKesintiSiniri(LoopBase):
    def test_taslak_yazildiktan_sonraki_kesinti_hakem_turunu_tekrarlamaz(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        run_dir = self.start(max_rounds=1)
        self.queues["reviser"] = ['<replace>{"file":"not.md","old":"3000","new":"1200"}']
        with mock.patch.object(loop, "_gecisi_uygula", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.cont(run_dir)
        self.assertTrue((run_dir / "tur-02" / "draft.md").is_file())
        with mock.patch.object(loop, "run_reviews", wraps=loop.run_reviews) as hakemler:
            self.cont(run_dir)
        self.assertEqual(hakemler.call_count, 0, "Kesintiden sonra hakem turu yeniden açıldı.")
        self.assertIn("awaiting_final_acceptance", rnd.load_run(run_dir))

    def test_degisen_taslakla_eski_rapor_yeniden_kullanilmaz(self):
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        run_dir = self.start(max_rounds=2)
        rd = run_dir / "tur-01"
        (rd / "mapping.json").unlink()                       # hakemler bitti, eşleme yazılmadan kesinti
        self.reviewers(CLEAN, CLEAN, CLEAN)
        rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual(len(self.queues["gemini"]), 1, "Aynı girdiyle raporlar yeniden kullanılmalı.")
        (rd / "mapping.json").unlink()
        taslak = next(rd.glob("draft.*"))
        taslak.write_text(taslak.read_text(encoding="utf-8") + "\nYeni cümle.\n", encoding="utf-8")
        rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        self.assertEqual([len(self.queues[k]) for k in ("gemini", "openai", "claude")], [0, 0, 0],
                         "Taslak değişince hakemler yeniden çağrılmalı.")


# --- 7 · Yinelenen karar ----------------------------------------------------------------------------------
class TestYinelenenKarar(HizmetTabani):
    def test_ayni_maddede_iki_decision_anahtari_reddedilir(self):
        metin = "plan:\n  - id: P-01\n    decision: ret\n    decision: kabul\n"
        with self.assertRaises(kararlar.GateError):
            kararlar.metinden(metin, pathlib.Path("decisions.yaml"))

    def test_istekte_ayni_madde_iki_kez_gelirse_reddedilir(self):
        ad, run = self.kapida()
        b = api.calisma(ad, self.isler, self.cfg)["kararlar"]
        ilk = b["plan"][0]["id"]
        body = {"round": b["round"], "user_items": [], "beklenen_sha256": b["sha256"],
                "plan": [{"id": ilk, "decision": "ret"}, {"id": ilk, "decision": "kabul"}]}
        onceki = (run / "tur-01" / "decisions.yaml").read_bytes()
        with self.assertRaises(api.ApiHatasi) as h:
            api.kararlari_kaydet(ad, body, self.cfg, self.isler)
        self.assertEqual(h.exception.kod, 400)
        self.assertEqual((run / "tur-01" / "decisions.yaml").read_bytes(), onceki)


# --- 9 · Yinelenen hakem kimliği ------------------------------------------------------------------------------
class TestYinelenenHakem(LoopBase):
    def test_elle_yazilan_ayarda_ayni_kimlik_reddedilir(self):
        self.cfg["reviewers"][1] = dict(self.cfg["reviewers"][1], id=self.cfg["reviewers"][0]["id"])
        self.assertTrue(rol_hatalari(self.cfg))
        run_dir = rnd.create_run(self.tmp / "not.md", self.tmp / "brief.md", "genel", self.cfg, 2, "manual")
        with self.assertRaises(ValueError):
            rnd.run_reviews(run_dir, 1, self.cfg, out=self.out.append)
        self.assertFalse((run_dir / "tur-01" / "calls").exists() and any((run_dir / "tur-01" / "calls").iterdir()))


# --- 10 · Kullanım kaydında rol -----------------------------------------------------------------------------
class TestBagimsizHakemSayimi(unittest.TestCase):
    def test_h_kimlikli_hakem_bagimsiz_hakem_sayilmaz(self):
        from theaipanel import kullanim
        with mock.patch.object(kullanim, "_baglam") as b:
            b.get.return_value = mock.Mock(kilit=mock.MagicMock(), run_dir=pathlib.Path("/yok"), ucusta=1)
            kayitlar = []
            with mock.patch("theaipanel.gunluk.guvenli_ekle", lambda yol, f: kayitlar.append(f(None)) or True):
                sonuc = mock.Mock(ok=True, model="m", duration_s=1.0, usage=None)
                kullanim.kaydet("sahte", "H", pathlib.Path("/x/tur-01/raw"), sonuc)
                kullanim.kaydet("sahte", "H-20261215", pathlib.Path("/x/holdout/raw"), sonuc)
        self.assertNotIn("rol", kayitlar[0])
        self.assertEqual(kayitlar[1]["rol"], "bagimsiz")
        self.assertTrue(hasattr(performans, "hesapla"))


# --- 11 · Eski boş roller ------------------------------------------------------------------------------------
class TestEskiBosRoller(LoopBase):
    def test_baslamamis_calismanin_bos_rolleri_genel_ayari_gizlemez(self):
        d = self.tmp / "runs" / "eski"
        d.mkdir(parents=True)
        calisma_ayarlarini_yaz(d, {"reviewers": [], "editor": None, "reviser": None, "max_rounds": 3})
        self.assertTrue(config.bos_rol_ayari(d))
        birlesik = config.work_config(self.cfg, d)
        self.assertTrue(config.has_roles(birlesik))
        self.assertEqual(birlesik["max_rounds"], 3)


# --- 6, 12 · Silme ve taşıma --------------------------------------------------------------------------------
class TestTasima(LoopBase):
    def _calisma(self, ad):
        d = self.tmp / "runs" / ad
        d.mkdir(parents=True)
        (d / "brief.md").write_text("b", encoding="utf-8")
        (d / "metin.md").write_text("m", encoding="utf-8")
        return d

    def test_onaydan_sonra_kilitlenen_calisma_tasinmaz(self):
        d = self._calisma("suren")
        kimlik = kaldir._kimlik(d)
        with calisma_kilidi(d), mock.patch.object(kaldir, "cope_tasi") as tasi:
            with self.assertRaises(RuntimeError):
                kaldir._calisma_tasi(d, kimlik)
        tasi.assert_not_called()
        self.assertTrue(d.is_dir())

    def test_yerine_baska_klasor_konursa_tasinmaz(self):
        d = self._calisma("degisen")
        kimlik = kaldir._kimlik(d)
        d.rename(self.tmp / "runs" / "kenara")
        self._calisma("degisen")
        with mock.patch.object(kaldir, "cope_tasi") as tasi, self.assertRaises(RuntimeError):
            kaldir._calisma_tasi(d, kimlik)
        tasi.assert_not_called()

    def test_calisma_yeri_belirsizse_ust_klasorler_toplu_tasinmaz(self):
        ayar = self.tmp / "theaipanel"
        ayar.mkdir()
        (ayar / "config.yaml").write_text("bozuk: [", encoding="utf-8")
        with mock.patch.object(config, "USER_CONFIG_DIR", ayar):
            ogeler = kaldir.kendisi_ogeleri({"works_dir": str(self.tmp / "runs"), "_calisma_yeri_belirsiz": True})
        aciklamalar = [o.aciklama for o in ogeler]
        self.assertFalse(any(a.startswith(("Ayarlar:", "Settings:")) for a in aciklamalar), aciklamalar)
        self.assertFalse(any(a.startswith(("Önbellek:", "Cache:")) for a in aciklamalar), aciklamalar)

    def test_calismalar_onbellegin_icindeyse_onbellek_tasinmaz(self):
        onbellek = self.tmp / ".cache" / "theaipanel"
        (onbellek / "calismalar").mkdir(parents=True)
        with mock.patch.object(config, "default_isolation_root", return_value=str(onbellek / "calls")), \
                mock.patch("theaipanel.yerel_model.onbellek", return_value=onbellek):
            ogeler = kaldir.kendisi_ogeleri({"works_dir": str(onbellek / "calismalar")})
        self.assertFalse(any(str(onbellek) in o.aciklama for o in ogeler))

    def test_basarisiz_silmede_basari_olayi_yazilmaz(self):
        d = self._calisma("kilitli")
        with calisma_kilidi(d), self.assertRaises(api.ApiHatasi):
            api.sil("kilitli", {"onay": True}, mock.Mock(calisiyor_mu=lambda ad: False))
        olaylar = (d / "gunluk.jsonl").read_text(encoding="utf-8") if (d / "gunluk.jsonl").exists() else ""
        self.assertNotIn("cop_kutusuna_tasindi", olaylar)
        self.assertTrue(arsiv.cop_klasoru().is_dir() is False or not any(arsiv.cop_klasoru().iterdir()))


if __name__ == "__main__":
    unittest.main()
