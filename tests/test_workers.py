"""TheAIWorkers: yol güvenliği, plan denetimi, iki onay kapısı, sahte işçilerle çalıştırma, uygulama ve ret."""
from __future__ import annotations

import io
import json
import os
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from theaipanel.adapters import FakeAdapter
from theaiworkers import depo, gorev, hizmet, istemler, plan as planlar, yama
from theaiworkers.taban import c


def _depo(kok: pathlib.Path) -> pathlib.Path:
    (kok / ".git").mkdir(parents=True)
    (kok / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (kok / ".git" / "refs" / "heads").mkdir(parents=True)
    (kok / ".git" / "refs" / "heads" / "main").write_text("a" * 40 + "\n")
    (kok / "src").mkdir()
    (kok / "src" / "a.py").write_text("def topla(x, y):\n    return x - y\n", encoding="utf-8")
    (kok / "src" / "b.py").write_text("ISIM = 'b'\n", encoding="utf-8")
    return kok


def _plan(danisman: bool = True) -> dict:
    p = {"yol": "a",
         "bolumler": [{"id": "B1", "baslik": "toplama", "aciklama": "topla() toplasın", "dosyalar": ["src/a.py"]},
                      {"id": "B2", "baslik": "isim", "aciklama": "ISIM 'bb' olsun", "dosyalar": ["src/b.py"]}],
         "ekip": {"isciler": [{"arac": "sahte", "model": "isci", "gorev": "Python yazar", "bolumler": ["B1", "B2"]}]},
         "test_onerisi": "python -m unittest"}
    if danisman:
        p["ekip"]["danisman"] = {"arac": "sahte", "model": "danisman"}
    return p


ISCI_A = json.dumps({"dosyalar": [{"yol": "src/a.py", "icerik": "def topla(x, y):\n    return x + y\n"}],
                     "rapor": "işaret düzeltildi"})
ISCI_B = json.dumps({"dosyalar": [{"yol": "src/b.py", "icerik": "ISIM = 'bb'\n"}], "rapor": "ad değişti"})


def _danisman(riskler=None, hesap=None, olcutler=()) -> str:
    """Danışman yanıtı: yedi risk türünün hepsi için hesap (riski yazılan tür "bulundu"), istenirse değişiklikle."""
    riskler = [{"dosya": "src/a.py", "tur": "hata", "ciddiyet": "dusuk", "aciklama": "test yok"}] \
        if riskler is None else riskler
    sonuc = {t: "bulundu" if any(r["tur"] == t for r in riskler) else "bulunmadi" for t in istemler.HESAP_TURLERI}
    sonuc.update(hesap or {})
    return json.dumps({"riskler": riskler, "ozet": "küçük değişiklik",
                       "tur_hesabi": [{"tur": t, "sonuc": s, "not": f"{t} için bakıldı"} for t, s in sonuc.items() if s],
                       "olcutler": [{"bolum": b, "durum": d, "not": "yamadan okundu"} for b, d in olcutler]})


DANISMAN = _danisman()


class _Taban(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="workers-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.kok = _depo(self.tmp / "depo")
        self.cfg = {"workers": {"dir": str(self.tmp / "gorevler")}, "bins": {},
                    "isolation_root": str(self.tmp / "yalitim")}
        os.environ.pop("THEAIWORKERS_DIR", None)
        self.yanitlar: dict[str, list[str]] = {"isci": [ISCI_A, ISCI_B], "danisman": [DANISMAN]}
        self.cagrilar: list[str] = []

        def kur(rol, cfg):
            model = rol.get("model")
            self.cagrilar.append(model)
            yanit = self.yanitlar[model].pop(0) if len(self.yanitlar[model]) > 1 else self.yanitlar[model][0]
            return FakeAdapter(responses=[yanit], model=model, isolation_root=str(self.tmp / "yalitim"))
        yama_ = mock.patch.object(hizmet, "adaptor_kur", kur)
        yama_.start()
        self.addCleanup(yama_.stop)

    def onayli(self, islem):
        try:
            return islem(None)
        except c.HizmetHatasi as e:
            self.assertEqual(e.ek.get("kod"), hizmet.ONAY_KODU, e.mesaj)
            return islem(e.ek["iz"])

    def gorev_ac(self, plan=None) -> str:
        v = hizmet.yeni(self.cfg, "deneme", "Toplama hatası", "topla çıkarıyor", str(self.kok), ["src/a.py"])
        ad = v["ad"]
        hizmet.plan_kaydet(self.cfg, ad, plan or _plan())
        return ad

    def calistir(self, ad) -> int:
        d, is_ = hizmet.calistir_hazirla(self.cfg, ad)
        return hizmet.kilitle_calistir(d, is_, out=lambda *a: None)

    def dosyalar(self) -> dict:
        return {p.relative_to(self.kok).as_posix(): p.read_bytes() for p in sorted(self.kok.rglob("*")) if p.is_file()}


class TestDepo(_Taban):
    def test_paths_outside_or_into_git_are_refused(self):
        for kotu in ("../x", "/etc/passwd", "~/x", "a/../../b", ".git/config", "src\\a.py", "", "a\x00b",
                     ".env", "conf/secrets.yaml", "keys/server.pem"):
            with self.subTest(kotu=kotu), self.assertRaises(depo.DepoHatasi):
                depo.yol_dogrula(kotu)
        self.assertEqual(depo.yol_dogrula("./src/a.py"), "src/a.py")

    def test_symlink_in_path_is_refused(self):
        dis = self.tmp / "dis"
        dis.mkdir()
        (dis / "gizli.txt").write_text("gizli")
        (self.kok / "bag").symlink_to(dis)
        with self.assertRaises(depo.DepoHatasi):
            depo.oku(self.kok, "bag/gizli.txt")

    def test_binary_and_missing_files(self):
        (self.kok / "ikili.bin").write_bytes(b"\x00\x01")
        with self.assertRaises(depo.DepoHatasi):
            depo.oku(self.kok, "ikili.bin")
        self.assertIsNone(depo.oku(self.kok, "yeni.py"))

    def test_head_is_read_without_git(self):
        self.assertEqual(depo.head(self.kok), "a" * 40)


class TestPlan(_Taban):
    def test_valid_plan_has_no_errors_and_counts_calls(self):
        p = planlar.duzenle(_plan())
        d = planlar.denetle(p, self.kok, self.cfg)
        self.assertEqual(d["hatalar"], [])
        self.assertEqual(d["tahmini_cagri"], {"en_az": 3, "en_cok": 6})
        self.assertTrue(any("aynı sağlayıcı" in u for u in d["uyarilar"]))

    def test_structural_errors_are_all_reported(self):
        p = _plan()
        p["bolumler"][1]["dosyalar"] = ["src/a.py"]                  # iki bölüm aynı dosyada
        p["bolumler"].append({"id": "B3", "baslik": "x", "aciklama": "y", "dosyalar": ["../dis.py"]})
        p["ekip"]["isciler"].append({"arac": "yok-boyle", "gorev": "x", "bolumler": ["B1"]})
        with self.assertRaises(planlar.PlanHatasi) as e:
            planlar.duzenle(p)
        metin = "\n".join(e.exception.hatalar)
        self.assertIn("iki bölümde", metin)
        self.assertIn("B3 bölümüne işçi atanmadı", metin)
        self.assertIn("birden çok işçi", metin)
        self.assertIn("bilinmeyen araç", metin)
        self.assertIn("..", metin)

    def test_no_advisor_and_no_test_are_warnings(self):
        p = _plan(danisman=False)
        del p["test_onerisi"]
        d = planlar.denetle(planlar.duzenle(p), self.kok, self.cfg)
        self.assertTrue(any("Danışman yok" in u for u in d["uyarilar"]))
        self.assertTrue(any("Panel testleri çalıştırmaz" in u for u in d["uyarilar"]))

    def test_missing_cli_is_an_error(self):
        p = _plan()
        p["ekip"]["isciler"][0]["arac"] = "codex"
        with mock.patch("shutil.which", return_value=None):
            d = planlar.denetle(planlar.duzenle(p), self.kok, self.cfg)
        self.assertTrue(any("bulunamadı" in h for h in d["hatalar"]))

    def test_data_guard_hits_are_shown_on_the_screen(self):
        (self.kok / "src" / "a.py").write_text("ANAHTAR = 'sk-ant-api03-" + "x" * 40 + "'\n", encoding="utf-8")
        self.cfg["data_guard"] = {"enabled": True, "patterns": ["sk-ant-"]}          # desenler düz metindir
        p = planlar.duzenle(_plan())
        d = planlar.denetle(p, self.kok, self.cfg)
        self.assertEqual([b["ad"] for b in d["veri"]], ["src/a.py"], "korunan desen gerçekten bulunur")
        ekran = planlar.ekran({"baslik": "x", "depo": str(self.kok)}, p, d)
        self.assertIn("Kim ne alır", ekran)
        self.assertIn("VERİ KORUMA", ekran)
        self.assertIn("src/a.py:1", ekran)
        self.assertIn("Panel kod ya da test çalıştırmaz", ekran)


class TestAkis(_Taban):
    def test_nothing_runs_before_gate_one(self):
        ad = self.gorev_ac()
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.calistir_hazirla(self.cfg, ad)
        self.assertEqual(e.exception.ek.get("kod"), "onaysiz")
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.plan_onayla(self.cfg, ad, None)
        self.assertEqual(e.exception.ek.get("kod"), hizmet.ONAY_KODU)
        self.assertIn("Ekip", e.exception.ek["ekran"] + "Ekip")
        self.assertEqual(self.cagrilar, [])

    def test_approval_is_bound_to_the_file_contents(self):
        ad = self.gorev_ac()
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.plan_onayla(self.cfg, ad, None)
        iz = e.exception.ek["iz"]
        (self.kok / "src" / "a.py").write_text("# başka biri değiştirdi\n", encoding="utf-8")
        with self.assertRaises(c.HizmetHatasi) as e2:
            hizmet.plan_onayla(self.cfg, ad, iz)
        self.assertEqual(e2.exception.ek.get("kod"), hizmet.ONAY_KODU)     # yeni ekran, eski onay geçmez
        self.assertFalse(hizmet.durum(self.cfg, ad)["plan_onayli"])

    def test_approval_is_bound_to_the_plan(self):
        ad = self.gorev_ac()
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.plan_onayla(self.cfg, ad, None)
        iz = e.exception.ek["iz"]
        p = _plan()
        p["ekip"]["isciler"][0]["model"] = "baska"
        hizmet.plan_kaydet(self.cfg, ad, p)
        with self.assertRaises(c.HizmetHatasi):
            hizmet.plan_onayla(self.cfg, ad, iz)

    def test_full_flow_writes_only_after_gate_two(self):
        ad = self.gorev_ac()
        once = self.dosyalar()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertEqual(self.calistir(ad), 0)
        self.assertEqual(self.cagrilar, ["isci", "isci", "danisman"])
        self.assertEqual(self.dosyalar(), once)                              # sonuç hazır, depo aynı
        s = hizmet.sonuc(self.cfg, ad)
        self.assertIn("+    return x + y", s["yama"])
        self.assertIn("Testler çalıştırılmadı", s["testler"])
        self.assertEqual(s["danisman"]["riskler"][0]["tur"], "hata")
        v = self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertEqual(v["asama"], "uygulandi")
        self.assertIn("x + y", (self.kok / "src" / "a.py").read_text())
        self.assertEqual((self.kok / "src" / "b.py").read_text(), "ISIM = 'bb'\n")
        self.assertTrue(c.gunluk.dogrula(gorev.klasor(self.cfg, ad))["saglam"])

    def test_reject_leaves_the_repository_byte_identical(self):
        ad = self.gorev_ac()
        once = self.dosyalar()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.calistir(ad)
        hizmet.reddet(self.cfg, ad)
        self.assertEqual(self.dosyalar(), once)
        with self.assertRaises(c.HizmetHatasi):
            hizmet.uygula(self.cfg, ad, None)

    def test_apply_stops_when_the_working_tree_changed(self):
        ad = self.gorev_ac()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.calistir(ad)
        (self.kok / "src" / "b.py").write_text("ISIM = 'elle'\n", encoding="utf-8")
        with self.assertRaises(c.HizmetHatasi) as e:
            self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertEqual(e.exception.ek.get("kod"), "degisti")
        self.assertIn("x - y", (self.kok / "src" / "a.py").read_text())       # hiçbiri yazılmadı
        self.assertEqual((self.kok / "src" / "b.py").read_text(), "ISIM = 'elle'\n")

    def test_worker_writing_outside_its_section_is_refused(self):
        kotu = json.dumps({"dosyalar": [{"yol": "src/b.py", "icerik": "x"}], "rapor": "r"})
        self.yanitlar["isci"] = [kotu, kotu, kotu]
        ad = self.gorev_ac()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertEqual(self.calistir(ad), 1)
        v = hizmet.durum(self.cfg, ad)
        self.assertEqual(v["bolum_durumu"]["B1"]["durum"], "hata")
        self.assertFalse((gorev.klasor(self.cfg, ad) / "aday" / "src" / "b.py").exists())

    def test_interrupted_run_resumes_without_redoing_finished_sections(self):
        self.yanitlar["isci"] = [ISCI_A, "bozuk", "bozuk", "bozuk"]
        ad = self.gorev_ac()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertEqual(self.calistir(ad), 1)
        self.assertEqual(self.cagrilar, ["isci", "isci"])
        self.yanitlar["isci"] = [ISCI_B]
        self.assertEqual(self.calistir(ad), 0)
        self.assertEqual(self.cagrilar, ["isci", "isci", "isci", "danisman"])   # B1 yeniden çağrılmadı
        self.assertEqual(hizmet.durum(self.cfg, ad)["asama"], "sonuc_hazir")

    def test_revise_redoes_one_section_on_top_of_its_proposal(self):
        ad = self.gorev_ac()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.calistir(ad)
        self.yanitlar["isci"] = [json.dumps({"dosyalar": [{"yol": "src/b.py", "icerik": "ISIM = 'ccc'\n"}],
                                             "rapor": "düzeltildi"})]
        d, is_ = self.onayli(lambda iz: hizmet.duzelt_hazirla(self.cfg, ad, "B2", "ccc olsun", iz))
        self.assertEqual(hizmet.kilitle_calistir(d, is_, out=lambda *a: None), 0)
        s = hizmet.sonuc(self.cfg, ad)
        self.assertIn("+ISIM = 'ccc'", s["yama"])
        self.assertIn("x + y", s["yama"])                                     # B1 korunur
        self.assertEqual(hizmet.durum(self.cfg, ad)["bolum_durumu"]["B2"]["duzeltme_sayisi"], 1)

    def test_split_proposal_needs_approval_and_is_recorded(self):
        v = hizmet.yeni(self.cfg, "bol", "İş", "açıklama", str(self.kok), ["src/a.py", "src/b.py"])
        self.yanitlar["yonetici"] = [json.dumps({"bolumler": [
            {"id": "B1", "baslik": "a", "aciklama": "a", "olcut": "topla(1, 2) 3 döndürür", "dosyalar": ["src/a.py"],
             "riskler": ["işaret"]}], "riskler": []})]
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.bol_hazirla(self.cfg, v["ad"], {"arac": "sahte", "model": "yonetici"}, None)
        self.assertIn("Görev tanımı ve şu dosyalar", e.exception.ek["ekran"])
        d, is_ = hizmet.bol_hazirla(self.cfg, v["ad"], {"arac": "sahte", "model": "yonetici"}, e.exception.ek["iz"])
        self.assertEqual(hizmet.kilitle_calistir(d, is_, out=lambda *a: None), 0)
        oneri = hizmet.durum(self.cfg, v["ad"])["bolum_onerisi"]["bolumler"][0]
        self.assertEqual((oneri["riskler"], oneri["olcut"]), (["işaret"], "topla(1, 2) 3 döndürür"))

    def test_new_file_in_a_section(self):
        p = _plan()
        p["bolumler"][1]["dosyalar"] = ["src/yeni.py"]
        self.yanitlar["isci"] = [ISCI_A, json.dumps({"dosyalar": [{"yol": "src/yeni.py", "icerik": "Y = 1"}],
                                                     "rapor": "r"})]
        ad = self.gorev_ac(p)
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.calistir(ad)
        self.assertIn("new file mode", hizmet.sonuc(self.cfg, ad)["yama"])
        self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertEqual((self.kok / "src" / "yeni.py").read_text(), "Y = 1")


def _olcutlu_plan() -> dict:
    p = _plan()
    p["bolumler"][0]["olcut"] = "topla(1, 2) 3 döndürür"
    p["bolumler"][1]["olcut"] = "ISIM değeri 'bb'"
    return p


class TestDanismanHesabi(_Taban):
    """Danışman her risk türü için hesap verir, her bölümün bitiş ölçütü için görüş bildirir (kanıt değil, beyan)."""

    def _sonuc(self, *yanitlar, plan=None) -> tuple[dict, str]:
        self.yanitlar["danisman"] = list(yanitlar)
        ad = self.gorev_ac(plan)
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertEqual(self.calistir(ad), 0)
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.uygula(self.cfg, ad, None)
        return hizmet.sonuc(self.cfg, ad), e.exception.ek["ekran"]

    def test_every_type_is_shown_at_gate_two_as_a_statement(self):
        s, ekran = self._sonuc(_danisman(hesap={"ag": "bakilamadi"}))
        self.assertEqual(len(s["danisman"]["tur_hesabi"]), 7)
        self.assertIn("olası hata: buldu", ekran)
        self.assertIn("dosya silme ya da üzerine yazma: baktı, bulmadı · dosya_silme için bakıldı", ekran)
        self.assertIn("ağa veri gönderme: BAKAMADI", ekran)
        self.assertIn("kanıt değildir", ekran)
        self.assertIn(s["danisman_metni"], ekran)            # komut satırı ve MCP aynı metni gösterir

    def test_invalid_accounts_are_rejected(self):
        dogrula = hizmet._danisman_dogrulayici(planlar.duzenle(_olcutlu_plan()))
        olcut = [("B1", "karsilaniyor"), ("B2", "anlasilamadi")]
        iyi = json.loads(_danisman(olcutler=olcut))
        self.assertIsNone(dogrula(iyi))
        kotuler = {
            "eksik tür": json.loads(_danisman(hesap={"ag": None}, olcutler=olcut)),
            "çelişki": json.loads(_danisman(hesap={"hata": "bulunmadi"}, olcutler=olcut)),
            "yinelenen tür": {**iyi, "tur_hesabi": iyi["tur_hesabi"] + iyi["tur_hesabi"][:1]},
            "boş not": {**iyi, "tur_hesabi": [{**k, "not": " "} for k in iyi["tur_hesabi"]]},
            "eksik ölçüt": json.loads(_danisman(olcutler=olcut[:1])),
            "bilinmeyen bölüm": json.loads(_danisman(olcutler=olcut + [("B9", "karsilaniyor")])),
        }
        for ad, veri in kotuler.items():
            with self.subTest(ad=ad):
                self.assertTrue(dogrula(veri))

    def test_invalid_account_goes_through_the_usual_retry_then_is_reported(self):
        eksik = _danisman(hesap={"ag": None})
        s, ekran = self._sonuc(eksik)                         # iki deneme de eksik
        self.assertIn("tur_hesabi", s["danisman"]["hata"])
        self.assertIn("Danışman notu alınamadı", ekran)

    def test_prompt_names_the_criteria_and_old_plans_have_none(self):
        v = {"baslik": "T", "aciklama": ""}
        yeni = istemler.danisman(v, planlar.duzenle(_olcutlu_plan()), {}, "yama")
        self.assertIn("topla(1, 2) 3 döndürür", yeni)
        self.assertIn("B1, B2", yeni)
        eski_plan = planlar.duzenle(_plan())
        for b in eski_plan["bolumler"]:
            del b["olcut"]                                    # 0.1.5 ile kaydedilmiş plan
        self.assertIn("olcutler boş liste", istemler.danisman(v, eski_plan, {}, "yama"))

    def test_result_saved_by_an_older_version_still_shows(self):
        s, _ekran = self._sonuc(DANISMAN)
        ad = s["ad"]
        d = gorev.klasor(self.cfg, ad)
        v = gorev.oku(d)
        v["sonuc"]["danisman"] = {"riskler": [], "ozet": "eski"}
        gorev.yaz(d, v)
        metin = hizmet.sonuc(self.cfg, ad)["danisman_metni"]
        self.assertIn("eski", metin)
        self.assertNotIn("neye baktı", metin)


class TestBitisOlcutu(_Taban):
    def test_criterion_reaches_the_approval_screen_the_worker_and_the_advisor(self):
        self.yanitlar["danisman"] = [_danisman(olcutler=[("B1", "karsilaniyor"), ("B2", "karsilanmiyor")])]
        istemler_, asil = [], c.call_with_retry
        ad = self.gorev_ac(_olcutlu_plan())
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.plan_onayla(self.cfg, ad, None)
        self.assertIn("bu olunca bitti: topla(1, 2) 3 döndürür", e.exception.ek["ekran"])
        self.assertIn("planı düzeltip yeniden verin", e.exception.ek["ekran"])
        hizmet.plan_onayla(self.cfg, ad, e.exception.ek["iz"])
        with mock.patch.object(c, "call_with_retry", side_effect=lambda a, m, *x, **k: (istemler_.append(m),
                                                                                        asil(a, m, *x, **k))[1]):
            self.assertEqual(self.calistir(ad), 0)
        self.assertIn("bitti sayılır: topla(1, 2) 3 döndürür", istemler_[0])
        self.assertNotIn("ISIM değeri", istemler_[0])         # işçi yalnız kendi bölümünün ölçütünü alır
        self.assertIn("Bu olunca bitti: ISIM değeri 'bb'", istemler_[2])
        metin = hizmet.sonuc(self.cfg, ad)["danisman_metni"]
        self.assertIn("B1 · topla(1, 2) 3 döndürür: karşılanmış görünüyor", metin)
        self.assertIn("B2 · ISIM değeri 'bb': KARŞILANMAMIŞ görünüyor", metin)

    def test_changing_the_criterion_voids_the_approval_screen(self):
        ad = self.gorev_ac(_olcutlu_plan())
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.plan_onayla(self.cfg, ad, None)
        p = _olcutlu_plan()
        p["bolumler"][0]["olcut"] = "topla(2, 2) 4 döndürür"
        hizmet.plan_kaydet(self.cfg, ad, p)
        with self.assertRaises(c.HizmetHatasi) as e2:
            hizmet.plan_onayla(self.cfg, ad, e.exception.ek["iz"])
        self.assertIn("topla(2, 2) 4 döndürür", e2.exception.ek["ekran"])

    def test_plan_without_criterion_loads_with_a_warning_and_old_saved_plan_runs(self):
        p = planlar.duzenle(_plan())
        d = planlar.denetle(p, self.kok, self.cfg)
        self.assertEqual(d["hatalar"], [])
        self.assertTrue(any("Bitiş ölçütü yok (B1, B2)" in u for u in d["uyarilar"]))
        ad = self.gorev_ac()
        klasor = gorev.klasor(self.cfg, ad)
        v = gorev.oku(klasor)
        for b in v["plan"]["bolumler"]:
            del b["olcut"]                                    # 0.1.5'in kaydettiği plan: alan hiç yok
        v["plan_ozeti"] = planlar.ozet(v["plan"])
        for k in ("gorunmez",):
            v["denetim"].pop(k)
        gorev.yaz(klasor, v)
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertEqual(self.calistir(ad), 0)
        self.assertEqual(hizmet.durum(self.cfg, ad)["asama"], "sonuc_hazir")

    def test_too_long_criterion_is_an_error(self):
        p = _olcutlu_plan()
        p["bolumler"][0]["olcut"] = "x" * 501
        with self.assertRaises(planlar.PlanHatasi):
            planlar.duzenle(p)


class TestGorunmezKarakter(_Taban):
    """Modele giden görev metni, dosyalar, plan ve not: görünmez karakter varsa onay ekranında söylenir."""

    def _ekran(self, islem) -> str:
        with self.assertRaises(c.HizmetHatasi) as e:
            islem(None)
        return e.exception.ek["ekran"]

    def test_files_and_task_text_are_reported_before_approval(self):
        (self.kok / "src" / "a.py").write_text("def topla(x, y):\n    return x - y  # \u202egizli\u202c\n", encoding="utf-8")
        v = hizmet.yeni(self.cfg, "g", "Baş\u200blık", "açıklama", str(self.kok), ["src/a.py"])
        ekran = self._ekran(lambda iz: hizmet.bol_hazirla(self.cfg, v["ad"], {"arac": "sahte"}, iz))
        self.assertIn("GÖRÜNMEZ KARAKTER", ekran)
        self.assertIn("src/a.py: 2 görünmez karakter", ekran)
        self.assertIn("(U+202E) · satır 2", ekran)
        self.assertIn("görev tanımı: 1 görünmez karakter", ekran)
        hizmet.plan_kaydet(self.cfg, v["ad"], _plan())
        ekran = self._ekran(lambda iz: hizmet.plan_onayla(self.cfg, v["ad"], iz))
        self.assertIn("src/a.py: 2 görünmez karakter", ekran)
        self.assertIn("olduğu gibi gönderilir", ekran)

    def test_consent_covers_only_the_warned_content(self):
        ad = self.gorev_ac()
        with self.assertRaises(c.HizmetHatasi) as e:
            hizmet.plan_onayla(self.cfg, ad, None)
        self.assertNotIn("GÖRÜNMEZ", e.exception.ek["ekran"])
        (self.kok / "src" / "a.py").write_text("x = 1\u200b\n", encoding="utf-8")
        with self.assertRaises(c.HizmetHatasi) as e2:
            hizmet.plan_onayla(self.cfg, ad, e.exception.ek["iz"])
        self.assertIn("GÖRÜNMEZ", e2.exception.ek["ekran"])

    def test_revision_note_is_checked_even_with_the_data_guard_off(self):
        self.cfg["data_guard"] = {"enabled": False}
        ad = self.gorev_ac()
        self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.calistir(ad)
        ekran = self._ekran(lambda iz: hizmet.duzelt_hazirla(self.cfg, ad, "B1", "böyle\U000e0041 yap", iz))
        self.assertIn("gizli etiket karakteri", ekran)


class TestIlkIzlenim(_Taban):
    def test_line_appears_only_after_the_patch_is_applied(self):
        ad = self.gorev_ac()
        v = self.onayli(lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))
        self.assertNotIn("ilk_izlenim", v)
        self.calistir(ad)
        v = self.onayli(lambda iz: hizmet.uygula(self.cfg, ad, iz))
        self.assertIn("template=ilk-izlenim.yml", v["ilk_izlenim"])
        self.assertIn("GitHub hesabı gerekir", v["ilk_izlenim"])
        self.assertNotIn("ilk_izlenim", hizmet.durum(self.cfg, ad))


class TestYama(unittest.TestCase):
    def test_patch_marks_missing_final_newline(self):
        metin, ozet = yama.birlesik({"a.txt": "x\n"}, {"a.txt": "y"})
        self.assertIn("\\ No newline at end of file", metin)
        self.assertEqual(ozet[0]["eklenen"], 1)


class TestCli(_Taban):
    def test_cli_flow_asks_and_refuses_on_no(self):
        from theaiworkers import cli
        with mock.patch.dict(os.environ, {"THEAIWORKERS_DIR": str(self.tmp / "gorevler")}), \
                mock.patch.object(cli.ayarlar, "yukle", return_value=self.cfg), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as cikti, \
                mock.patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(cli.main(["new", "cli", "--repo", str(self.kok), "--title", "T"]), 0)
            ad = gorev.listele(self.cfg)[0]["ad"]
            plan_dosyasi = self.tmp / "plan.json"
            plan_dosyasi.write_text(json.dumps(_plan()))
            self.assertEqual(cli.main(["plan", ad, str(plan_dosyasi)]), 0)
            self.assertEqual(cli.main(["approve", ad], girdi=lambda s: "h"), cli.CIKIS_RET)
            self.assertFalse(hizmet.durum(self.cfg, ad)["plan_onayli"])
            self.assertEqual(cli.main(["approve", ad], girdi=lambda s: "e"), 0)
            self.assertEqual(cli.main(["run", ad]), 0)
            self.assertEqual(cli.main(["apply", ad], girdi=lambda s: "e"), 0)
        self.assertIn("Testleri şimdi siz çalıştırın", cikti.getvalue())


class TestMcp(_Taban):
    def _sunucu(self, elicitation=True):
        from theaiworkers import mcp
        s = mcp.Sunucu(self.cfg, iter(()), io.BytesIO(), self.kok)
        s.elicitation = elicitation
        return s

    def test_only_workers_tools_are_served(self):
        s = self._sunucu()
        self.assertTrue(all(t["name"].startswith("workers_") for t in s.araclar()))
        r = s.arac("panel_status", {})
        self.assertTrue(r["isError"])

    def test_gate_one_uses_the_servers_own_dialog(self):
        s = self._sunucu()
        ad = self.gorev_ac()
        sorulan = []
        with mock.patch.object(s, "onayla", side_effect=lambda m, e: sorulan.append(m)):
            r = s.arac("workers_approve", {"task": ad})
        self.assertFalse(r.get("isError"), r)
        self.assertIn("Kim ne alır", sorulan[0])
        self.assertTrue(hizmet.durum(self.cfg, ad)["plan_onayli"])

    def test_declined_dialog_changes_nothing(self):
        s = self._sunucu()
        ad = self.gorev_ac()
        with mock.patch.object(s, "onayla", side_effect=c.Onaysiz("kullanıcı onaylamadı")):
            r = s.arac("workers_approve", {"task": ad})
        self.assertTrue(r["isError"])
        self.assertFalse(hizmet.durum(self.cfg, ad)["plan_onayli"])

    def test_without_elicitation_the_approval_waits_on_the_page(self):
        from theaiworkers import onay_sayfasi
        s = self._sunucu(elicitation=False)
        ad = self.gorev_ac()
        with mock.patch.object(onay_sayfasi, "tarayici_ac", return_value=True):
            r = s.arac("workers_approve", {"task": ad})
        self.assertTrue(r["isError"])
        self.assertIn("approval page", r["content"][0]["text"])
        sayfa = s._sayfa
        onaylar = sayfa.onaylar()
        self.assertEqual([o["tur"] for o in onaylar], ["plan"])
        with self.assertRaises(c.HizmetHatasi):
            sayfa.onayla(ad, "plan", "yanlis-iz")
        self.assertEqual(sayfa.onayla(ad, "plan", onaylar[0]["iz"]), "Ekip planı onaylandı.")
        self.assertTrue(hizmet.durum(self.cfg, ad)["plan_onayli"])

    def test_repo_outside_the_project_is_refused(self):
        s = self._sunucu()
        r = s.arac("workers_new", {"name": "x", "title": "x", "repo": "../.."})
        self.assertTrue(r["isError"])


class TestOnaySayfasiHttp(_Taban):
    def test_host_token_and_origin_are_checked(self):
        import http.client
        import threading
        from theaiworkers import onay_sayfasi
        sunucu, uyg = onay_sayfasi.kur(self.cfg)
        threading.Thread(target=sunucu.serve_forever, daemon=True).start()
        self.addCleanup(sunucu.server_close)
        self.addCleanup(sunucu.shutdown)

        def istek(yontem, yol, basliklar, govde=None):
            b = http.client.HTTPConnection("127.0.0.1", uyg.port, timeout=5)
            b.request(yontem, yol, body=govde, headers=basliklar)
            r = b.getresponse()
            return r.status, r.getheader("Content-Security-Policy"), r.read()
        host = f"127.0.0.1:{uyg.port}"
        self.assertEqual(istek("GET", "/", {"Host": "evil.example"})[0], 403)
        kod, csp, _g = istek("GET", "/", {"Host": host})
        self.assertEqual(kod, 200)
        self.assertIn("default-src 'none'", csp)
        self.assertEqual(istek("GET", "/api/onaylar", {"Host": host})[0], 403)
        self.assertEqual(istek("GET", "/api/onaylar", {"Host": host, onay_sayfasi.BASLIK: uyg.belirtec})[0], 200)
        govde = json.dumps({"gorev": "x", "tur": "plan", "iz": "y"})
        self.assertEqual(istek("POST", "/api/onayla", {"Host": host, onay_sayfasi.BASLIK: uyg.belirtec,
                                                       "Origin": "http://evil.example",
                                                       "Content-Type": "application/json"}, govde)[0], 403)


class TestWorkersEklentisi(unittest.TestCase):
    KOK = pathlib.Path(__file__).resolve().parent.parent

    def test_manifests_match_the_package_version(self):
        from theaiworkers import __version__
        e = self.KOK / "plugin-workers"
        for klasor in (".claude-plugin", ".codex-plugin", ".antigravity-plugin"):
            m = json.loads((e / klasor / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual((m["name"], m["version"]), ("theaiworkers", __version__), klasor)
        self.assertTrue(os.access(e / "scripts" / "theaiworkers-mcp.sh", os.X_OK))
        self.assertTrue((e / "skills" / "theaiworkers" / "SKILL.md").is_file())
        for dosya in (".mcp.json", ".codex-mcp.json", "mcp_config.json"):
            self.assertIn("theaiworkers", json.loads((e / dosya).read_text(encoding="utf-8"))["mcpServers"])
        # Kimi Code tanımı: ad kimliktir; MCP komutu yol içermez (Kimi Code yol içeren komutu yok sayar).
        kimi = json.loads((e / "kimi.plugin.json").read_text(encoding="utf-8"))
        self.assertEqual((kimi["name"], kimi["version"], kimi["skills"]), ("theaiworkers", __version__, "./skills/"))
        agy = json.loads((e / "mcp_config.json").read_text(encoding="utf-8"))["mcpServers"]["theaiworkers"]
        self.assertEqual(kimi["mcpServers"], {"theaiworkers": {"command": "sh", "args": agy["args"],
                                                               "toolTimeoutMs": 900_000}})

    def test_marketplaces_list_the_workers_plugin(self):
        # theaiworkers aynı "ahmopasha" pazarında, theaipanel'den ayrı bir eklenti olarak kurulur.
        from theaiworkers import __version__
        e = (self.KOK / "plugin-workers").resolve()
        manifest = json.loads((e / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        claude = json.loads((self.KOK / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        [kayit] = [k for k in claude["plugins"] if k["name"] == "theaiworkers"]
        self.assertEqual(kayit["version"], __version__)
        self.assertEqual(kayit["description"], manifest["description"])
        self.assertEqual((self.KOK / kayit["source"]).resolve(), e)
        codex = json.loads((self.KOK / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        [kayit] = [k for k in codex["plugins"] if k["name"] == "theaiworkers"]
        self.assertEqual((self.KOK / kayit["source"]["path"]).resolve(), e)

    def test_release_workflows_use_separate_tags(self):
        # İki paket aynı depodan yayımlanır: theaipanel "v*", theaiworkers "theaiworkers-v*" etiketiyle.
        # Bir etiket iki iş akışını birden tetiklememeli; her iş akışı kendi paketinin sürümünü denetlemeli.
        import fnmatch
        import re
        akis = self.KOK / ".github" / "workflows"
        panel = (akis / "yayin.yml").read_text(encoding="utf-8")
        isci = (akis / "yayin-workers.yml").read_text(encoding="utf-8")
        self.assertIn('tags: ["v*"]', panel)
        self.assertIn('tags: ["theaiworkers-v*"]', isci)
        self.assertFalse(fnmatch.fnmatchcase("theaiworkers-v0.1.0", "v*"))
        self.assertFalse(fnmatch.fnmatchcase("v0.11.1", "theaiworkers-v*"))
        self.assertIn("src/theaipanel/__init__.py", panel)
        self.assertIn("workers/src/theaiworkers/__init__.py", isci)
        self.assertIn('"theaiworkers-v$surum"', isci)
        self.assertEqual(re.findall(r"environment: (\S+)", panel), ["pypi"])
        self.assertEqual(re.findall(r"environment: (\S+)", isci), ["pypi-theaiworkers"])

    def test_package_requires_the_core_it_was_built_for(self):
        import re
        from theaipanel import cekirdek
        from theaiworkers import taban
        self.assertEqual(taban.GEREKEN_CEKIRDEK, cekirdek.CEKIRDEK_SURUMU)
        metin = (self.KOK / "workers" / "pyproject.toml").read_text(encoding="utf-8")
        alt = re.search(r'"theaipanel>=([\d.]+),<([\d.]+)"', metin)
        from theaipanel import __version__ as panel
        self.assertTrue(alt)
        surum = tuple(int(x) for x in panel.split("."))
        self.assertTrue(tuple(int(x) for x in alt.group(1).split(".")) <= surum < tuple(int(x) for x in alt.group(2).split(".")))


if __name__ == "__main__":
    unittest.main()
