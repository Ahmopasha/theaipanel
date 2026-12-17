"""The AI Panel 0.11.1 ve TheAIWorkers 0.1.0 incelemesindeki başarısız senaryolar için gerileme testleri
(Panel 0.11.2, TheAIWorkers 0.1.1).

İnceleme paketindeki 14 başarısız senaryo burada aynı adlarla yeniden kuruldu (W1–W5 TheAIWorkers, P1–P2 panel);
ardından 0.12'yi engelleyen iki bulgu ve küçük düzeltmeler gelir. Yalnızca geçici klasörler, sentetik veri
("DENEME-KODU", "GIZLIPROJE") ve sahte modeller kullanılır.
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import re
import tempfile
import threading
import unittest
from unittest import mock

from tests.test_inceleme_011 import HizmetTabani
from tests.test_workers import ISCI_A, ISCI_B, _plan, _Taban
from theaipanel import config, uygulama
from theaipanel import round as rnd
from theaipanel.config import calisma_ayarlari, calisma_ayarlarini_yaz
from theaipanel.hizmet import ayarlar as hz_ayarlar
from theaipanel.hizmet import calismalar as hz
from theaipanel.ui import api
from theaiworkers import depo, gorev, hizmet
from theaiworkers.taban import c

KOK = pathlib.Path(__file__).resolve().parent.parent


class _Isci(_Taban):
    def onay_izi(self, islem) -> tuple[str, str]:
        """(ekran, iz): onay sorusunun gösterdiği ekran ve izi."""
        with self.assertRaises(c.HizmetHatasi) as e:
            islem(None)
        self.assertEqual(e.exception.ek.get("kod"), hizmet.ONAY_KODU, e.exception.mesaj)
        return e.exception.ek["ekran"], e.exception.ek["iz"]

    def sonuca(self, plan=None) -> str:
        ad = self.gorev_ac(plan)
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertEqual(self.calistir(ad), 0)
        return ad

    def klasor(self, ad) -> pathlib.Path:
        return gorev.klasor(self.cfg, ad)


# --- W1 · Onaylanan yama ile yazılan içerik ayrılamaz ------------------------------------------------------------
class TestW1(_Isci):
    def test_aday_degisti(self):
        ad = self.sonuca()
        ekran, iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertIn("return x + y", ekran, "onay ekranı yamanın kendisini gösterir")
        aday = self.klasor(ad) / "aday" / "src" / "a.py"
        aday.write_text("def topla(x, y):\n    return x * y\n", encoding="utf-8")   # ikinci onay beklerken
        with self.assertRaises(c.HizmetHatasi):
            hizmet.uygula(self.cfg, ad, iz)
        self.assertIn("x - y", (self.kok / "src" / "a.py").read_text(), "gösterilmeyen içerik yazılmaz")
        self.assertEqual((self.kok / "src" / "b.py").read_text(), "ISIM = 'b'\n", "hiçbir dosya yazılmaz")
        self.assertEqual(hizmet.durum(self.cfg, ad)["asama"], "sonuc_hazir")

    def test_taban_degisti(self):
        ad = self.gorev_ac()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        taban = self.klasor(ad) / "taban" / "src" / "a.py"
        taban.write_text("GIZLI = 'onaylanmadı'\n", encoding="utf-8")
        with self.assertRaises(c.HizmetHatasi) as e:
            self.calistir(ad)
        self.assertEqual(e.exception.ek.get("kod"), "kopya_degisti")
        self.assertEqual(self.cagrilar, [], "onaylanmayan içerik hiçbir işçiye ya da danışmana gitmez")


# --- W2 · Yarım uygulama gizlenmez ---------------------------------------------------------------------------------
class TestW2(_Isci):
    def test_ikinci_aday_kopyasi_yoksa_ilk_dosyaya_yazilmaz(self):
        ad = self.sonuca()
        _e, iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        b = self.klasor(ad) / "aday" / "src" / "b.py"
        b.rename(b.with_name("b.py.yedek"))
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.uygula(self.cfg, ad, iz)
        self.assertNotIsInstance(e.exception, KeyError)
        self.assertIn("x - y", (self.kok / "src" / "a.py").read_text(), "ilk dosya da yazılmaz")
        self.assertIsNone(hizmet.durum(self.cfg, ad)["uygulama"])

    def _yarim(self) -> str:
        ad = self.sonuca()
        _e, iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        gercek = depo.yaz

        def bozuk(kok, yol, metin):
            if yol == "src/b.py":
                raise OSError("disk dolu (deneme)")
            return gercek(kok, yol, metin)
        with mock.patch.object(depo, "yaz", bozuk), self.assertRaises(c.HizmetHatasi) as e:
            hizmet.uygula(self.cfg, ad, iz)
        self.assertEqual(e.exception.ek.get("kod"), "yarim")
        self.assertEqual((e.exception.ek["yazilan"], e.exception.ek["kalan"]), (["src/a.py"], ["src/b.py"]))
        self.assertIn("x + y", (self.kok / "src" / "a.py").read_text())
        return ad

    def test_yarim_uygulama_ve_ret(self):
        ad = self._yarim()
        v = hizmet.durum(self.cfg, ad)
        self.assertTrue(v["uygulama"]["yarim"], "kurtarma kaydı kalır")
        self.assertIn("src/a.py", v["siradaki"])
        self.assertNotIn("dokunulmadı", v["siradaki"])
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.reddet(self.cfg, ad)
        self.assertEqual(e.exception.ek.get("kod"), "yarim", "değişmiş depo 'dokunulmadı' denerek kapatılmaz")
        with self.assertRaises(c.HizmetHatasi):
            hizmet.ret_denetle(self.cfg, ad)
        # Geri alma: yazılan dosya plan onayındaki hâline döner; sonra görev dürüstçe kapatılabilir.
        ekran, _iz = self.onay_izi(lambda iz: hizmet.geri_al(self.cfg, ad, iz))
        self.assertIn("src/a.py", ekran)
        self.onayli(lambda iz: hizmet.geri_al(self.cfg, ad, iz))
        self.assertEqual((self.kok / "src" / "a.py").read_text(), "def topla(x, y):\n    return x - y\n")
        v = hizmet.reddet(self.cfg, ad)
        self.assertIn("geri alındı", v["siradaki"])

    def test_yarim_uygulama_yeniden_onayla_tamamlanir(self):
        ad = self._yarim()
        ekran, _iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertIn("yarıda kaldı", ekran)
        v = self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertEqual(v["asama"], "uygulandi")
        self.assertEqual((self.kok / "src" / "b.py").read_text(), "ISIM = 'bb'\n")

    def test_geri_alma_elle_degisen_dosyayi_ezmez(self):
        ad = self._yarim()
        (self.kok / "src" / "a.py").write_text("# kullanıcı elle değiştirdi\n", encoding="utf-8")
        ekran, _iz = self.onay_izi(lambda iz: hizmet.geri_al(self.cfg, ad, iz))
        self.assertIn("DOKUNULMAYACAK", ekran)
        v = self.onayli(lambda iz: hizmet.geri_al(self.cfg, ad, iz))
        self.assertEqual((self.kok / "src" / "a.py").read_text(), "# kullanıcı elle değiştirdi\n")
        self.assertEqual(v["uygulama"]["birakilan"], ["src/a.py"])

    def test_yeni_dosya_geri_almada_silinir(self):
        p = _plan()
        p["bolumler"][1]["dosyalar"] = ["src/yeni.py"]
        self.yanitlar["isci"] = [ISCI_A, json.dumps({"dosyalar": [{"yol": "src/yeni.py", "icerik": "Y = 1\n"}],
                                                     "rapor": "r"})]
        ad = self.sonuca(p)
        _e, iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        gercek = depo.yaz

        def bozuk(kok, yol, metin):
            if yol == "src/yeni.py" and (kok / "src" / "a.py").read_text().endswith("x + y\n"):
                gercek(kok, yol, metin)
                raise OSError("yazıldıktan sonra kesildi (deneme)")
            return gercek(kok, yol, metin)
        with mock.patch.object(depo, "yaz", bozuk), self.assertRaises(c.HizmetHatasi):
            hizmet.uygula(self.cfg, ad, iz)
        self.assertTrue((self.kok / "src" / "yeni.py").exists())
        self.onayli(lambda iz: hizmet.geri_al(self.cfg, ad, iz))
        self.assertFalse((self.kok / "src" / "yeni.py").exists())
        self.assertIn("x - y", (self.kok / "src" / "a.py").read_text())


# --- W3 · Kapı 1 modele giden bütün metinleri gösterir ve tarar ---------------------------------------------------
class TestW3(_Isci):
    def setUp(self):
        super().setUp()
        self.cfg["data_guard"] = {"enabled": True, "patterns": ["DENEME-KODU"]}

    def test_aciklama_taranir(self):
        v = hizmet.yeni(self.cfg, "tarama", "Toplama", "Müşteri DENEME-KODU-123 için düzelt", str(self.kok),
                        ["src/a.py"])
        sonuc = hizmet.plan_kaydet(self.cfg, v["ad"], _plan())
        adlar = [b["ad"] for b in sonuc["denetim"]["veri"]]
        self.assertIn("görev tanımı", adlar, "görevin genel açıklaması da taranır")
        ekran, _iz = self.onay_izi(lambda iz: hizmet.plan_onayla(self.cfg, v["ad"], iz))
        self.assertIn("VERİ KORUMA", ekran)
        self.assertIn("görev tanımı:", ekran)

    def test_ekran_gorev_ve_rolu_aciklar(self):
        ad = self.gorev_ac()
        ekran, _iz = self.onay_izi(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        for metin in ("topla çıkarıyor", "topla() toplasın", "ISIM 'bb' olsun", "Python yazar"):
            self.assertIn(metin, ekran, f"modele giden metin ekranda yok: {metin}")
        self.assertIn("görev tanımı → işçi (B1, B2), danışman", ekran)

    def test_veri_uyarisi_gercekten_cikar(self):
        (self.kok / "src" / "a.py").write_text("ANAHTAR = 'DENEME-KODU-9'\n", encoding="utf-8")
        ad = self.gorev_ac()
        ekran, _iz = self.onay_izi(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertIn("VERİ KORUMA", ekran)
        self.assertIn("src/a.py:1", ekran)


# --- W4 · Tam yama, kesilme bilgisi ve ayırt edilebilen onaylar -------------------------------------------------
class TestW4(_Isci):
    def test_mcp_buyuk_yama_acikca_belirtilmeli(self):
        from theaiworkers import mcp
        buyuk_a = "".join(f"A_{i} = {i}\n" for i in range(4000))
        buyuk_b = "".join(f"B_{i} = {i}\n" for i in range(4000))
        self.yanitlar["isci"] = [json.dumps({"dosyalar": [{"yol": "src/a.py", "icerik": buyuk_a}], "rapor": "a"}),
                                 json.dumps({"dosyalar": [{"yol": "src/b.py", "icerik": buyuk_b}], "rapor": "b"})]
        ad = self.sonuca()
        tam = hizmet.sonuc(self.cfg, ad)["yama"]
        self.assertGreater(len(tam), mcp.MAX_YAMA)
        s = mcp.Sunucu(self.cfg, iter(()), io.BytesIO(), self.kok)
        r = s.arac("workers_result", {"task": ad})
        self.assertFalse(r.get("isError"), r)
        v = json.loads(r["content"][0]["text"])
        self.assertTrue(v["kesildi"])
        self.assertEqual(v["yama_boyu"], len(tam))
        self.assertIn("src/b.py", v["kesilen_dosyalar"])
        self.assertEqual({f["yol"] for f in v["dosyalar"]}, {"src/a.py", "src/b.py"}, "bütün dosyalar listelenir")
        self.assertIn(v["yama_dosyasi"], v["not"])
        self.assertTrue(v["yama_ozeti"])

    def test_farkli_yamalarda_onay_ekrani_ayirt_edilebilmeli(self):
        ad = self.sonuca(_plan(danisman=False))
        ilk, _iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.yanitlar["isci"] = [json.dumps({"dosyalar": [{"yol": "src/b.py", "icerik": "ISIM = 'cc'\n"}],
                                             "rapor": "düzeltildi"})]
        d, is_ = self.onayli(lambda iz: hizmet.duzelt_hazirla(self.cfg, ad, "B2", "cc olsun", iz))
        self.assertEqual(hizmet.kilitle_calistir(d, is_, out=lambda *a: None), 0)
        ikinci, _iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertNotEqual(ilk, ikinci)
        self.assertIn("+ISIM = 'bb'", ilk)
        self.assertIn("+ISIM = 'cc'", ikinci)

    def test_buyuk_yamada_onay_ekrani_kesildigini_soyler(self):
        buyuk = "".join(f"A_{i} = {i}\n" for i in range(4000))
        self.yanitlar["isci"] = [json.dumps({"dosyalar": [{"yol": "src/a.py", "icerik": buyuk}], "rapor": "a"}), ISCI_B]
        ad = self.sonuca()
        ekran, _iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertIn("YAMA KESİLDİ", ekran)
        self.assertIn("src/b.py", ekran.split("YAMA KESİLDİ", 1)[1])


# --- W5 · Satır sonları ve planın bütün dosyaları -----------------------------------------------------------------
class TestW5(_Isci):
    def test_crlf_duzeltmede_korunmali(self):
        (self.kok / "src" / "a.py").write_bytes(b"def topla(x, y):\r\n    return x - y\r\n")
        self.yanitlar["isci"] = [json.dumps({"dosyalar": [{"yol": "src/a.py",
                                                           "icerik": "def topla(x, y):\r\n    return x + y\r\n"}],
                                             "rapor": "r"}), ISCI_B]
        ad = self.sonuca()
        a = next(f for f in hizmet.sonuc(self.cfg, ad)["dosyalar"] if f["yol"] == "src/a.py")
        self.assertEqual((a["eklenen"], a["silinen"]), (1, 1), "yalnız istenen satır değişir")
        self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertEqual((self.kok / "src" / "a.py").read_bytes(), b"def topla(x, y):\r\n    return x + y\r\n")

    def test_crlf_dosyaya_lf_yanit_crlf_yazilir(self):
        (self.kok / "src" / "a.py").write_bytes(b"def topla(x, y):\r\n    return x - y\r\n")
        ad = self.sonuca()                                         # ISCI_A yalnız LF döndürür
        a = next(f for f in hizmet.sonuc(self.cfg, ad)["dosyalar"] if f["yol"] == "src/a.py")
        self.assertEqual((a["eklenen"], a["silinen"]), (1, 1))
        self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertEqual((self.kok / "src" / "a.py").read_bytes(), b"def topla(x, y):\r\n    return x + y\r\n")

    def test_plan_dosyasinin_degismesi(self):
        p = _plan()
        p["bolumler"] = [{"id": "B1", "baslik": "toplama", "aciklama": "topla() toplasın; b.py'ye bak",
                          "dosyalar": ["src/a.py", "src/b.py"]}]
        p["ekip"]["isciler"][0]["bolumler"] = ["B1"]
        self.yanitlar["isci"] = [ISCI_A]                           # işçi yalnız a.py'yi değiştirir
        ad = self.sonuca(p)
        self.assertEqual([f["yol"] for f in hizmet.sonuc(self.cfg, ad)["dosyalar"]], ["src/a.py"])
        (self.kok / "src" / "b.py").write_text("ISIM = 'kullanıcı değiştirdi'\n", encoding="utf-8")
        with self.assertRaises(c.HizmetHatasi) as e:
            self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertEqual(e.exception.ek.get("kod"), "degisti")
        self.assertEqual(e.exception.ek.get("dosyalar"), ["src/b.py"])
        self.assertIn("x - y", (self.kok / "src" / "a.py").read_text())


# --- P1 · İki arayüz aynı kaydı değiştirince eski form yeni kaydı ezmez ------------------------------------------
class TestP1(HizmetTabani):
    def test_mcp_formu_hazirlanirken_web_kaydi_korunmali(self):
        ad, run = self.kapida()
        gercek = hz.calisma
        araya = {"oldu": False}

        def okuyup_web_kaydi(ad_, isler, *a, **k):
            b = gercek(ad_, isler, *a, **k)
            if not araya["oldu"] and b.get("kararlar"):
                araya["oldu"] = True                  # form içeriği okundu; web'den yeni eylem ve ret kaydedilir
                taze = gercek(ad_, isler)["kararlar"]
                api.kararlari_kaydet(ad_, {"round": taze["round"], "user_items": [], "beklenen_sha256": taze["sha256"],
                                           "plan": [{"id": m["id"], "decision": "ret", "action": "WEB EYLEMİ"}
                                                    for m in taze["plan"]]}, self.cfg, self.isler)
            return b
        self.i.politika = self.t.hepsi_kabul
        with mock.patch.object(hz, "calisma", okuyup_web_kaydi):
            hata, s = self.i.arac("panel_decide", work=ad)
        self.assertTrue(araya["oldu"])
        self.assertTrue(hata, "eski form kaydetmemeli")
        kayit = (run / "tur-01" / "decisions.yaml").read_text(encoding="utf-8")
        self.assertIn("WEB EYLEMİ", kayit, "web'den kaydedilen eylem korunur")
        self.assertNotRegex(kayit, r"\n  decision: kabul", "eski formun kabulü yazılmaz")

    def test_ayar_sayfasi_okunurken_ikinci_sekme_kaydetti(self):
        ad, run = self.kapida()
        b = hz_ayarlar.calisma_ayarlari_bilgisi(ad, self.cfg, self.isler)
        hz_ayarlar.calisma_ayarlarini_kaydet(ad, {"ayarlar": dict(b["ayarlar"], gate="auto"), "surum": b["surum"]},
                                             self.cfg, self.isler)
        self.assertEqual(rnd.load_run(run)["gate"], "auto")
        once = hz_ayarlar.calisma_ayarlari_bilgisi(ad, self.cfg, self.isler)
        gercek = hz_ayarlar._calisma_kaydi
        araya = {"oldu": False}

        def iki_okuma_arasinda(run_dir):
            sonuc = gercek(run_dir)
            if not araya["oldu"]:
                araya["oldu"] = True                  # ikinci sekme elle onaya döndürür
                hz_ayarlar.calisma_ayarlarini_kaydet(ad, {"ayarlar": dict(once["ayarlar"], gate="manual"),
                                                          "surum": once["surum"]}, self.cfg, self.isler)
            return sonuc
        with mock.patch.object(hz_ayarlar, "_calisma_kaydi", iki_okuma_arasinda):
            sayfa = hz_ayarlar.calisma_ayarlari_bilgisi(ad, self.cfg, self.isler)
        self.assertTrue(araya["oldu"])
        self.assertEqual(sayfa["ayarlar"]["gate"], "manual", "sayfa ikinci sekmenin kaydını görür")
        yeni = dict(sayfa["ayarlar"], keep_awake=not sayfa["ayarlar"]["keep_awake"])     # yalnız uyku ayarı
        hz_ayarlar.calisma_ayarlarini_kaydet(ad, {"ayarlar": yeni, "surum": sayfa["surum"]}, self.cfg, self.isler)
        self.assertEqual(rnd.load_run(run)["gate"], "manual", "elle onay otomatiğe dönmez")

    def test_surumsuz_ayar_kaydi_reddedilir(self):
        ad, run = self.kapida()
        b = hz_ayarlar.calisma_ayarlari_bilgisi(ad, self.cfg, self.isler)
        with self.assertRaises(api.ApiHatasi) as h:
            hz_ayarlar.calisma_ayarlarini_kaydet(ad, {"ayarlar": b["ayarlar"]}, self.cfg, self.isler)
        self.assertEqual((h.exception.kod, h.exception.ek.get("kod")), (400, "surum_eksik"))


# --- P2 · İlk gönderim onayı bütün koşullara bağlı ----------------------------------------------------------------
class TestP2(HizmetTabani):
    def _gonderim_sorusu(self, ad) -> dict:
        govde = {"olcut": "general"}
        for _x in range(3):
            try:
                api.baslat(ad, govde, self.cfg, self.isler)
            except api.ApiHatasi as e:
                if e.ek.get("kod") == "veri_koruma_onay":
                    govde = {**govde, "onay": True, "imza": e.ek["imza"]}
                    continue
                self.assertEqual(e.ek.get("kod"), "gonderim_onayi", e.mesaj)
                return {**govde, "imza": e.ek["imza"], "gonderim_onayi": e.ek["alicilar_izi"], "_mesaj": e.mesaj}
        self.fail("gönderim sorusu gelmedi")

    def test_hazirlik_onayi_sirasinda_elle_karar_otomatige_dondu(self):
        ad = self.t.yeni(self.i)
        run = self.t.works / ad
        govde = self._gonderim_sorusu(ad)
        self.assertIn("elle", govde.pop("_mesaj"), "karar modu onayda görünür")
        ayar = calisma_ayarlari(run) or {}
        calisma_ayarlarini_yaz(run, {**ayar, "gate": "auto"})          # soru açıkken başka bir yerde
        with self.assertRaises(api.ApiHatasi) as h:
            api.baslat(ad, govde, self.cfg, self.isler)
        self.assertEqual(h.exception.ek.get("kod"), "gonderim_onayi")
        self.assertIn("otomatik", h.exception.mesaj)
        self.assertFalse((run / "run.json").exists())
        self.assertFalse(list(run.glob("tur-*")), "eski onayla hiçbir tur açılmaz")

    def test_tur_siniri_degisirse_onay_yenilenir(self):
        ad = self.t.yeni(self.i)
        run = self.t.works / ad
        govde = self._gonderim_sorusu(ad)
        govde.pop("_mesaj")
        ayar = calisma_ayarlari(run) or {}
        calisma_ayarlarini_yaz(run, {**ayar, "max_rounds": 9})
        with self.assertRaises(api.ApiHatasi) as h:
            api.baslat(ad, govde, self.cfg, self.isler)
        self.assertEqual(h.exception.ek.get("kod"), "gonderim_onayi")
        self.assertFalse((run / "run.json").exists())

    def test_yeni_calismada_onaydan_sonra_olcut_degisti(self):
        with tempfile.TemporaryDirectory() as t:
            kok = pathlib.Path(t)
            (kok / "olcutler").mkdir()
            olcut = kok / "olcutler" / "kurum.md"
            olcut.write_text("Açık ve doğru yaz.\n", encoding="utf-8")
            cfg = {"data_guard": {"patterns": ["GIZLIPROJE"]}}
            with mock.patch.object(config, "USER_RUBRICS_DIR", kok / "olcutler"), \
                    mock.patch.object(uygulama, "_aktif", uygulama.AppContext(kok / "works")), \
                    mock.patch.object(hz, "has_roles", lambda _c: True):
                govde = {"ad": "x", "metin": "GIZLIPROJE metni", "brief": "b", "baslat": True, "olcut": "kurum"}
                with self.assertRaises(api.ApiHatasi) as h:
                    hz.yeni_calisma(govde, cfg, self.isler)
                self.assertEqual(h.exception.ek.get("kod"), "veri_koruma_onay")
                govde = {**govde, "onay": True, "imza": h.exception.ek["imza"]}       # ilk veri uyarısı onaylandı
                with self.assertRaises(api.ApiHatasi) as h:
                    hz.yeni_calisma(govde, cfg, self.isler)
                self.assertEqual(h.exception.ek.get("kod"), "gonderim_onayi")
                govde = {**govde, "gonderim_onayi": h.exception.ek["alicilar_izi"]}
                olcut.write_text("Kod adı GIZLIPROJE-2 olan yeni örnek.\n", encoding="utf-8")   # soru açıkken
                with self.assertRaises(api.ApiHatasi) as h:
                    hz.yeni_calisma(govde, cfg, self.isler)
                self.assertEqual((h.exception.kod, h.exception.ek.get("kod")), (409, "degisti"))
            self.assertFalse((kok / "works").exists() and any((kok / "works").iterdir()),
                             "eski onayla çalışma oluşturulmaz, ölçüt gönderilmez")


# --- Eski boş bitirme isteği ---------------------------------------------------------------------------------------
class TestBosBitir(HizmetTabani):
    def test_eski_sekme_bos_govdeyle_son_kabulu_veremez(self):
        ad, run = self.kapida()
        self.son_kabule(ad)
        for govde in ({}, None, {"niyet": "son_kabul"}):
            with self.assertRaises(api.ApiHatasi) as h:
                api.bitir(ad, self.cfg, self.isler, govde=govde)
            self.assertEqual(h.exception.kod, 400, govde)
        self.assertNotIn("finished", rnd.load_run(run))


# --- 0.12 engelleri ----------------------------------------------------------------------------------------------
class TestSurumUyumu(unittest.TestCase):
    def test_workers_panel_012_ile_kurulabilir(self):
        metin = (KOK / "workers" / "pyproject.toml").read_text(encoding="utf-8")
        alt, ust = re.search(r'"theaipanel>=([\d.]+),<([\d.]+)"', metin).groups()
        self.assertGreaterEqual(tuple(int(x) for x in ust.split(".")), (1,),
                                "üst sınır 0.12'yi dışlamamalı; uyumu CEKIRDEK_SURUMU denetler")
        self.assertGreaterEqual(tuple(int(x) for x in alt.split(".")), (0, 11, 2),
                                "kabuk_ortamini_ekle'yi getiren panel")

    def test_cekirdek_kabuk_ortamini_disa_aktarir(self):
        from theaipanel import cekirdek, ortam
        self.assertIs(cekirdek.kabuk_ortamini_ekle, ortam.kabuk_ortamini_ekle)
        self.assertIn("kabuk_ortamini_ekle", cekirdek.__all__)

    def test_workers_mcp_ve_ui_kabuk_path_yukler(self):
        from theaiworkers import cli, mcp, onay_sayfasi
        for komut, hedef in (("mcp", (mcp, "calistir")), ("ui", (onay_sayfasi, "calistir"))):
            with self.subTest(komut=komut), mock.patch.object(c, "kabuk_ortamini_ekle") as ekle, \
                    mock.patch.object(*hedef, return_value=0), \
                    mock.patch.object(cli.ayarlar, "yukle", return_value={"workers": {}}):
                self.assertEqual(cli.main([komut]), 0)
                ekle.assert_called_once()

    def test_mcp_calistir_path_yukler(self):
        from theaiworkers import mcp
        with mock.patch.object(c, "kabuk_ortamini_ekle") as ekle, \
                mock.patch.object(mcp.Sunucu, "calistir", return_value=0), \
                mock.patch.object(mcp.ayarlar, "gorev_klasoru", return_value=pathlib.Path(tempfile.gettempdir())), \
                mock.patch("sys.stdin", io.TextIOWrapper(io.BytesIO(b""))), \
                mock.patch("sys.stdout", io.TextIOWrapper(io.BytesIO())):
            self.assertEqual(mcp.calistir({"workers": {}}), 0)
        ekle.assert_called_once()


# --- Küçük düzeltmeler -------------------------------------------------------------------------------------------
class TestKucukler(unittest.TestCase):
    def test_mcp_semasi_gercek_adaptor_adlarini_sayar(self):
        from theaiworkers import mcp
        arac = mcp._ROL["properties"]["arac"]
        self.assertIn("agy", arac["enum"])
        self.assertNotIn("gemini", arac["enum"])
        self.assertEqual(set(arac["enum"]), set(c.ADAPTERS))

    def test_onay_sayfasi_belirteci_adresten_siler(self):
        from theaiworkers import onay_sayfasi
        self.assertIn("history.replaceState", onay_sayfasi.JS)
        self.assertIn("sessionStorage", onay_sayfasi.JS)

    def test_bekleyen_onaylar_kilitli(self):
        from theaiworkers import onay_sayfasi
        b = onay_sayfasi.Bekleyenler()

        def yaz(n):
            for i in range(500):
                b.koy(f"g{n}", {"tur": "bol", "i": i})
                b.al(f"g{n}")
                b.sil(f"g{n}", "baska")
        isler = [threading.Thread(target=yaz, args=(n,)) for n in range(8)]
        for t in isler:
            t.start()
        for t in isler:
            t.join()
        self.assertEqual(b.al("g0")["tur"], "bol")
        b.koy("g0", {"tur": "duzelt"})
        b.sil("g0", "bol")
        self.assertEqual(b.al("g0")["tur"], "duzelt", "yeni istek eski türün silinmesiyle kaybolmaz")

    def test_ci_workers_paketini_kurar_ve_denetler(self):
        akis = (KOK / ".github" / "workflows" / "testler.yml").read_text(encoding="utf-8")
        self.assertIn("ruff check src tests scripts workers/src", akis)
        self.assertIn("pip install . ./workers", akis)
        self.assertIn("theaiworkers --version", akis)

    def test_head_gitdir_disari_cikamaz(self):
        with tempfile.TemporaryDirectory() as t:
            kok = pathlib.Path(t) / "depo"
            kok.mkdir()
            dis = pathlib.Path(t) / "dis"
            dis.mkdir()
            (dis / "HEAD").write_text("b" * 40 + "\n")
            (kok / ".git").write_text(f"gitdir: {dis}\n")
            self.assertIsNone(depo.head(kok))


class TestWorkersCli(_Isci):
    def _cli(self, *arg, girdi=lambda s: "h"):
        from theaiworkers import cli
        hata = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIWORKERS_DIR": str(self.tmp / "gorevler")}), \
                mock.patch.object(cli.ayarlar, "yukle", return_value=self.cfg), \
                mock.patch("sys.stdout", new_callable=io.StringIO), mock.patch("sys.stderr", hata):
            try:
                kod = cli.main(list(arg), girdi=girdi)
            except SystemExit as e:
                kod = e.code
        return kod, hata.getvalue()

    def test_bozuk_yaml_plan_dosyasi_anlasilir_hata(self):
        ad = self.gorev_ac()
        dosya = self.tmp / "plan.yaml"
        dosya.write_text("yol: a\nbolumler: [\n  - id: B1\n", encoding="utf-8")
        kod, hata = self._cli("plan", ad, str(dosya))
        self.assertEqual(kod, 1)
        self.assertIn("YAML", hata)

    def test_argparse_iletileri_turkce(self):
        kod, hata = self._cli("--bilinmeyen")
        self.assertEqual(kod, 2)
        self.assertNotIn("unrecognized arguments", hata)

    def test_cli_rollback_ve_ret(self):
        ad = self.sonuca()
        _e, iz = self.onay_izi(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        gercek = depo.yaz
        with mock.patch.object(depo, "yaz", lambda k, y, m: (_ for _ in ()).throw(OSError("x"))
                               if y == "src/b.py" else gercek(k, y, m)), self.assertRaises(c.HizmetHatasi):
            hizmet.uygula(self.cfg, ad, iz)
        kod, hata = self._cli("reject", ad, girdi=lambda s: "e")
        self.assertEqual(kod, 1)
        self.assertIn("rollback", hata)
        kod, _h = self._cli("rollback", ad, girdi=lambda s: "e")
        self.assertEqual(kod, 0)
        self.assertIn("x - y", (self.kok / "src" / "a.py").read_text())


if __name__ == "__main__":
    unittest.main()
