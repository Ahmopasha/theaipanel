"""The AI Panel 0.10.0 için bağımsız regresyon testleri, 15 Aralık 2026.

Kaynak deponun kökünden çalıştırın (dosya depo dışında kalabilir).
    PYTHONPATH=src:. .venv/bin/python -B /dosya/yolu/test_theaipanel_inceleme.py -v

Yalnızca geçici çalışma klasörleri, test verileri ve sahte modeller kullanılır.
Testler istenen davranışı tarif eder. 48682a710cc5 üzerinde hataları gösteren
FAIL sonuçları beklenir. Düzeltmelerden sonra ilgili testler geçmelidir.
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import yaml

from tests import test_mcp
from tests.test_holdout import CLEAN, editor_empty
from tests.test_loop import LoopBase, editor, item, review
from theaipanel import cli, holdout, loop, performans, uygulama
from theaipanel import round as rnd
from theaipanel.config import EXAMPLES_DIR, calisma_ayarlari, calisma_ayarlarini_yaz
from theaipanel.ui import api, durum


class TestDosyaVeAyarlar(unittest.TestCase):
    def setUp(self):
        dizin = tempfile.TemporaryDirectory(prefix="theaipanel-inceleme-")
        self.addCleanup(dizin.cleanup)
        self.ev = Path(dizin.name).resolve()
        self.kok = self.ev / "theaipanel-calismalar"
        self.ayar = self.ev / "ayarlar" / "config.yaml"
        self.ortam = dict(os.environ, HOME=str(self.ev), USERPROFILE=str(self.ev),
                          THEAIPANEL_HOME=str(self.ayar.parent), PANEL_REAL="0",
                          XDG_CACHE_HOME=str(self.ev / ".cache"), THEAIPANEL_UYANIK="0",
                          CODEX_HOME=str(self.ev / ".codex"), KIMI_CODE_HOME=str(self.ev / ".kimi-code"),
                          PYTHONDONTWRITEBYTECODE="1")
        self.ortam["PYTHONPATH"] = os.pathsep.join((str(EXAMPLES_DIR.parents[2]), str(Path.cwd())))

    def komut(self, *args):
        p = subprocess.run([sys.executable, "-B", "-m", "theaipanel", *args], cwd=self.ev,
                           env=self.ortam, text=True, capture_output=True, timeout=30,
                           stdin=subprocess.DEVNULL)
        self.assertNotIn("Traceback", p.stderr, p.stderr)
        return p.returncode, p.stdout

    def test_yabanci_klasorler_kaldirma_listesine_girmez(self):
        self.assertEqual(self.komut("init", "--fake")[0], 0)
        for ad, dosya in [("Kitap", "metin.docx"), ("Oyun", "run.json"), ("Kisisel", "not.txt")]:
            klasor = self.kok / ad
            klasor.mkdir(parents=True)
            (klasor / dosya).write_text("Örnek", encoding="utf-8")
        # Başarısız bir inceleme denemesi .kilit bırakabilse bile bu bir panel çalışması olamaz.
        self.assertEqual(self.komut("review", "Kisisel", "--rubric", "genel")[0], 2)
        kod, sonuc = self.komut("uninstall", "--data", "--dry-run")
        self.assertEqual(kod, 0)
        hatali = [ad for ad in ("Kitap", "Oyun", "Kisisel") if f"Çalışma: {ad}" in sonuc]
        self.assertEqual(hatali, [], sonuc)

    def test_dosyayla_baslayan_calisma_rollerini_korur(self):
        self.assertEqual(self.komut("init", "--fake")[0], 0)
        (self.ev / "not.md").write_text("Bu yeni bir deneme metnidir.\n", encoding="utf-8")
        (self.ev / "gorev.md").write_text("Anlaşılırlığı incele.\n", encoding="utf-8")
        self.assertEqual(self.komut("review", "not.md", "--brief", "gorev.md", "--rubric", "genel")[0], 0)
        d = next(self.kok.glob("*_not"))
        cfg = yaml.safe_load(self.ayar.read_text(encoding="utf-8"))
        cfg["reviewers"][0]["model"] = "sahte-4"
        self.ayar.write_text(yaml.safe_dump(cfg), encoding="utf-8")
        self.assertEqual(self.komut("continue", d.name, "--accept-all")[0], 0)

        def modeller(tur):
            esleme = rnd.load_json(d / f"tur-{tur:02d}" / "mapping.json")
            return {m["reviewer"]: m["model"] for m in esleme.values()}

        self.assertEqual(modeller(1), modeller(2), "Genel ayar ilk turdaki hakemi değiştirdi.")

    def test_kurulum_oncesi_basarisiz_baslangic_bos_rolleri_sabitlemez(self):
        self.assertEqual(self.komut("new", "ilk", "--showcase")[0], 0)
        self.assertEqual(self.komut("review", "ilk", "--rubric", "genel")[0], 2)
        self.assertEqual(self.komut("init", "--fake")[0], 0)
        kod, sonuc = self.komut("review", "ilk", "--rubric", "genel")
        self.assertEqual(kod, 0, sonuc)

    def test_yedek_model_ilk_denemenin_suresini_ustlenmez(self):
        rd = self.ev / "tur-01"
        (rd / "reviews").mkdir(parents=True)
        rnd.write_json(rd / "mapping.json", {"A": {"reviewer": "hakem-1", "adapter": "sahte",
                       "model": "yedek", "ok": True, "attempts": 2, "fallback_used": True, "duration_s": 12}})
        rnd.write_json(rd / "reviews" / "A.json", {"verdict": "kabul", "findings": []})
        denemeler = [
            dict(tur=1, etiket="A.try1", adaptor="sahte", model="ilk", ok=False, sure_s=10),
            dict(tur=1, etiket="A.try2", adaptor="sahte", model="yedek", ok=True, sure_s=2),
        ]
        (self.ev / "kullanim.jsonl").write_text("".join(json.dumps(k) + "\n" for k in denemeler),
                                                encoding="utf-8")
        satirlar = performans.hesapla(self.ev)["satirlar"]
        self.assertEqual({s["model"]: (s["sure_s"], s["cagri"], s["basarisiz"]) for s in satirlar},
                         {"ilk": (10, 1, 1), "yedek": (2, 1, 0)})


class TestKararVeKesinti(LoopBase):
    def _tek_oneri(self):
        self.reviewers(review("Hat 3000 metre."), CLEAN, CLEAN)
        self.queues["editor"] = [editor([item("I-001", "major", "kabul", ["A-1"])])]
        self.queues["reviser"] = ['<replace>{"file":"not.md","old":"3000","new":"1200"}']
        return self.start(max_rounds=1)

    def _gecersiz_karar_uygulanmamali(self, run_dir, doc, *, accept_all):
        self.save_decisions(run_dir, 1, doc)
        karar = run_dir / "tur-01" / "decisions.yaml"
        onceki = karar.read_bytes()
        with mock.patch.object(loop, "revise", wraps=loop.revise) as duzelt:
            kod = self.cont(run_dir, accept_all=accept_all)
        self.assertEqual(kod, 4, "Geçersiz karar düzeltme başlamadan bildirilmeliydi.")
        duzelt.assert_not_called()
        self.assertEqual(karar.read_bytes(), onceki, "Hatalı dosya kullanıcıya olduğu gibi bırakılmalı.")
        self.assertFalse((run_dir / "tur-02" / "draft.md").exists())

    def test_toplu_kabul_gecersiz_karari_bos_saymaz(self):
        run_dir = self._tek_oneri()
        doc = self.decisions(run_dir, 1)
        doc["plan"][0]["decision"] = "RET"
        self._gecersiz_karar_uygulanmamali(run_dir, doc, accept_all=True)

    def test_ayni_maddede_celiskili_kararlar_uygulanmaz(self):
        run_dir = self._tek_oneri()
        doc = self.decisions(run_dir, 1)
        doc["plan"][0]["decision"] = "kabul"
        doc["plan"].append(dict(doc["plan"][0], decision="ret"))
        self._gecersiz_karar_uygulanmamali(run_dir, doc, accept_all=False)

    def test_son_sinav_kesilince_ek_hakem_turu_acilmaz(self):
        self.cfg["max_rounds"] = 1
        self.cfg["holdout"] = {"adapter": "kimi", "model": "fake-kimi", "enabled": True}
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        run_dir = self.start(max_rounds=1)
        with mock.patch.object(holdout, "run_holdout", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.cont(run_dir, accept_all=False)
        self.assertTrue((run_dir / "tur-02" / "draft.md").is_file())

        # Hatalı sürüm ikinci turu açarsa da tüm çağrılar sahte kalsın.
        self.reviewers(CLEAN, CLEAN, CLEAN)
        self.queues["editor"] = [editor_empty()]
        self.queues["kimi"] = [CLEAN]
        with mock.patch.object(holdout, "make_adapter", self.make), \
             mock.patch.object(holdout, "commit_path"), \
             mock.patch.object(loop, "run_reviews", wraps=loop.run_reviews) as hakemler:
            self.assertEqual(self.cont(run_dir, accept_all=False), 0)
        self.assertEqual(hakemler.call_count, 0, "Son sınav kesilince yeni bir hakem turu başladı.")
        self.assertFalse((run_dir / "tur-02" / "mapping.json").exists())
        meta = rnd.load_run(run_dir)
        self.assertEqual(meta["max_rounds"], 1)
        self.assertIn("awaiting_final_acceptance", meta)

    def test_komut_satirinda_ilk_tur_tek_raporla_ilerlemez(self):
        self.cfg["retries"] = 0
        self.cfg["min_reviewers"] = 2
        self.reviewers(CLEAN, "bozuk", "bozuk")
        self.queues["editor"] = [editor_empty()]
        self.cfg["works_dir"] = str(self.tmp / "runs")
        d = self.tmp / "runs" / "ilk"
        d.mkdir(parents=True)
        (d / "metin.md").write_bytes((self.tmp / "not.md").read_bytes())
        (d / "brief.md").write_bytes((self.tmp / "brief.md").read_bytes())
        with mock.patch.object(cli, "load_config", return_value=self.cfg), \
             uygulama.gecici(git_commit=False), redirect_stdout(io.StringIO()):
            kod = cli.main(["review", str(d), "--rubric", "genel"])
        self.assertEqual(len(rnd.load_reviews(d / "tur-01")), 1)
        self.assertFalse((d / "tur-01" / "editor_call.json").exists(), "Editör asgari sayıdan önce çalıştı.")
        self.assertEqual(kod, 9)

    def test_tur_siniri_kalite_kosulu_gibi_sunulmaz(self):
        d = self._tek_oneri()
        self.assertEqual(self.cont(d), 0)
        self.assertFalse(rnd.load_json(d / "tur-01" / "round.json")["stop_after_user"]["stop"])
        self.assertTrue(rnd.load_run(d)["awaiting_final_acceptance"]["unverified"])
        bilgi = durum.ayrinti(d)
        self.assertEqual(bilgi["durum"], "son_kabul")
        self.assertNotIn("Durma kuralı sağlandı", bilgi["mesaj"])

    def test_onaylanan_eylem_kayitta_gorunur(self):
        d = self._tek_oneri()
        doc = self.decisions(d, 1)
        eylem = "Hat uzunluğunu 1200 metre olarak yaz."
        doc["plan"][0].update(action=eylem, decision="kabul")
        self.save_decisions(d, 1, doc)
        self.assertEqual(self.cont(d, accept_all=False), 0)
        self.assertIn(eylem, rnd.read(d / "tur-01" / "prompts" / "reviser.md"))
        kayit = rnd.load_json(d / "ledger.json")[0]["history"][0]
        self.assertIn(eylem, json.dumps(kayit, ensure_ascii=False),
                      "Sonraki turda editöre iletilen defterde onaylanan eylem bulunamadı.")


class TestOnayVeTur(unittest.TestCase):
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

    def karar_formu(self, kararlar, secim):
        # Web sayfası ilk okuduğu sürümü kullanmalı. 0.10.0 bu bilgiyi döndürmüyor.
        body = {"round": kararlar["round"], "user_items": [],
                "plan": [{"id": m["id"], "decision": secim} for m in kararlar["plan"]]}
        if kararlar.get("sha256"):
            body["beklenen_sha256"] = kararlar["sha256"]
        return body

    def test_ayni_turun_eski_formu_guncel_kararlari_ezemez(self):
        ad, _ = self.t.baslamis(self.i)
        ilk = api.calisma(ad, self.isler)["kararlar"]
        a = self.karar_formu(ilk, "ret")
        b = self.karar_formu(ilk, "kabul")
        a["user_items"] = [{"action": "Başlığı düzenle."}]
        api.kararlari_kaydet(ad, a, self.cfg, self.isler)
        with self.assertRaises(api.ApiHatasi, msg="Eski sekme aynı turdaki retleri ve kullanıcı maddesini sildi.") as hata:
            api.kararlari_kaydet(ad, b, self.cfg, self.isler)
        self.assertEqual(hata.exception.kod, 409)
        son = api.calisma(ad, self.isler)["kararlar"]
        self.assertEqual(son["user_items"], a["user_items"])
        self.assertTrue(all(m["decision"] == "ret" for m in son["plan"]))

    def test_duzenlenen_taslak_dogrulamadan_once_yeniden_taranir(self):
        ad, _ = self.t.baslamis(self.i)
        for _ in range(4):
            durum = api.calisma(ad, self.isler)
            if durum["durum"] == "son_kabul":
                break
            body = self.karar_formu(durum["kararlar"], "kabul")
            api.kararlari_kaydet(ad, body, self.cfg, self.isler)
            api.devam(ad, {}, self.cfg, self.isler)
            self.t.bekle(self.i, ad)
        self.assertEqual(durum["durum"], "son_kabul")
        st = durum["son_taslak"]
        api.son_taslak_kaydet(ad, {"metin": st["metin"] + "\nDENEME-KODU\n",
                                   "beklenen_sha256": st["sha256"]}, self.isler)
        try:
            api.devam(ad, {"verify_round": True}, self.cfg, self.isler)
        except api.ApiHatasi as hata:
            self.assertEqual((hata.kod, hata.ek.get("kod")), (422, "veri_koruma_onay"))
        else:
            self.t.bekle(self.i, ad)
        giden = [p.name for p in (self.t.works / ad).glob("tur-*/prompts/*.md")
                 if "DENEME-KODU" in p.read_text(encoding="utf-8")]
        self.assertEqual(giden, [], "Korunan desen onay alınmadan model istemlerine girdi.")
        self.assertEqual(api.calisma(ad, self.isler)["durum"], "son_kabul")

    def test_ilk_turda_asgari_hakem_sayisi_aranir(self):
        ad = self.t.yeni(self.i)
        self.assertEqual(self.cfg["min_reviewers"], 2)
        self.i.politika = lambda soru: {"action": "accept", "content": {"onay": True}}
        cagir = rnd.call_with_retry

        def iki_hakem_eksik(*args, **kwargs):
            sonuc = cagir(*args, **kwargs)
            if kwargs.get("label") in ("B", "C"):
                sonuc.ok, sonuc.error = False, "timeout"
            return sonuc

        with mock.patch.object(rnd, "call_with_retry", iki_hakem_eksik):
            self.i.arac("panel_start_review", work=ad, rubric="general")
            self.t.bekle(self.i, ad)
        rd = self.t.works / ad / "tur-01"
        self.assertEqual(len(rnd.load_reviews(rd)), 1)
        self.assertFalse((rd / "editor_call.json").exists(), "Tek raporla editör çalıştı.")

    def test_mcp_soru_acikken_eklenen_hakeme_onaysiz_gonderilmez(self):
        ad = self.t.yeni(self.i)
        run = self.t.works / ad

        def ilk_soruda_degistir(soru):
            if len(self.i.sorular) > 1:
                return {"action": "decline"}
            ayar = calisma_ayarlari(run)
            ayar["reviewers"].append({"id": "yeni-hakem", "adapter": "sahte", "model": "sahte-2", "enabled": True})
            calisma_ayarlarini_yaz(run, ayar)
            return {"action": "accept", "content": {"onay": True}}

        self.i.politika = ilk_soruda_degistir
        self.i.arac("panel_start_review", work=ad, rubric="general")
        self.t.bekle(self.i, ad)
        self.assertIn("yeni-hakem", [r["id"] for r in calisma_ayarlari(run)["reviewers"]])
        self.assertNotIn("yeni-hakem", self.i.sorular[0]["params"]["message"])
        mapping = rnd.load_json(run / "tur-01" / "mapping.json", {})
        self.assertNotIn("yeni-hakem", [m["reviewer"] for m in mapping.values()])


if __name__ == "__main__":
    unittest.main()
