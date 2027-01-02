"""Gerçek uygulamayı bozma denemelerinin ("verify" becerisi, 2 Ocak 2027) bulduğu hatalar için regresyon testleri.

1. Yarıda kesilen tur: durum "yarim"; nerede kaldığı yazar ve web'den sürdürülür (önceden "Durum belirlenemedi").
2. Komut satırı ve web, boş metinle çağrı başlatmaz.
3. Ctrl+C ve kapalı girdi hata dökümü basmaz; Ctrl+C süren paralel çağrıları da durdurur, yeniden denetmez.
4. Çok büyük istek reddedilirken sınır ve çıkış yolu söylenir.
5. Doldurulmamış görev tanımı gönderilmeden önce uyarılır (engellenmez).
"""
import io
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from unittest import mock

from tests import TEST_CONFIG
from tests.test_ui_sunucu import SunucuTabani
from theaipanel import cli, uygulama
from theaipanel.config import TEMPLATES_DIR
from theaipanel.guard import check_inputs
from theaipanel.hizmet import calismalar as hz
from theaipanel.hizmet import durum as drm
from theaipanel.kilit import calisma_kilidi
from theaipanel.summary import kisa_ozet

KOK = pathlib.Path(__file__).resolve().parents[1]
METIN = "Yedekleme her gece çalışır, dosyalar başka bir diske kopyalanır. Geri yükleme elle yapılır.\n"


class TestYarimTur(SunucuTabani):
    def bekle(self, ad):
        for _i in range(200):
            b = self.istek("GET", f"/api/calisma/{ad}")[1]
            if b["durum"] != "calisiyor":
                return b
            time.sleep(0.05)
        self.fail("iş bitmedi")

    def kapida(self):
        kod, y, _b = self.istek("POST", "/api/calismalar", {"ad": "yarim", "metin": METIN, "brief": "# Amaç\nDenemek\n"})
        self.assertEqual(kod, 201, y)
        ad = y["ad"]
        kod, y, _b = self.istek("POST", f"/api/calisma/{ad}/baslat", {"olcut": "genel", "gonderim_onayi": True})
        self.assertIn(kod, (200, 202), y)
        self.assertEqual(self.bekle(ad)["durum"], "kapida")
        return ad, self.works / ad

    @staticmethod
    def kes(run_dir, *dosyalar):
        for d in dosyalar:
            (run_dir / "tur-01" / d).unlink(missing_ok=True)

    def test_hakemler_calisirken_kesilen_tur_webden_surer(self):
        ad, run_dir = self.kapida()
        self.kes(run_dir, "mapping.json", "editor.json", "editor_raw.json", "editor.md", "decisions.yaml", "calls/B.json",
                 "reviews/B.json")
        b = self.bekle(ad)
        self.assertEqual(b["durum"], "yarim")
        self.assertIn("Tur 1 yarıda kaldı: hakemlerin incelemesi bitmedi", b["mesaj"])
        self.assertIsNone(b["kararlar"])
        self.assertEqual(self.istek("GET", "/api/calismalar")[1]["calismalar"][0]["durum"], "yarim")
        kod, y, _b = self.istek("POST", f"/api/calisma/{ad}/devam", {"beklenen_iz": b["islem_izi"]})
        self.assertIn(kod, (200, 202), y)
        b = self.bekle(ad)
        self.assertEqual(b["durum"], "kapida", b["mesaj"])
        ham = run_dir / "tur-01" / "raw"
        self.assertEqual(len(list(ham.glob("A.*.stdin"))), 1, "yanıtı gelmiş hakem yeniden çağrılmaz")

    def test_editor_calisirken_ve_karar_adimi_hazirlanirken_kesilen_tur(self):
        ad, run_dir = self.kapida()
        self.kes(run_dir, "decisions.yaml")
        self.assertIn("karar adımı hazırlanamadı", self.bekle(ad)["mesaj"])
        self.kes(run_dir, "editor.json", "editor_raw.json", "editor.md")
        b = self.bekle(ad)
        self.assertEqual(b["durum"], "yarim")
        self.assertIn("editör raporunu tamamlamadı", b["mesaj"])
        self.istek("POST", f"/api/calisma/{ad}/devam", {"beklenen_iz": b["islem_izi"]})
        self.assertEqual(self.bekle(ad)["durum"], "kapida")

    def test_kararlar_uygulanirken_kesilen_turun_karar_dosyasi_yeniden_taranir(self):
        ad, run_dir = self.kapida()
        (run_dir / "tur-01" / "revision.md").write_text("yarım", encoding="utf-8")
        self.assertIn("kararlarınız metne uygulanırken durdu", self.bekle(ad)["mesaj"])
        self.assertEqual(hz.karar_dosyasi(run_dir), run_dir / "tur-01" / "decisions.yaml")

    def test_baska_yerde_suren_is_yarim_gosterilmez(self):
        ad, run_dir = self.kapida()
        self.kes(run_dir, "editor.json", "editor_raw.json")
        with calisma_kilidi(run_dir):
            self.assertEqual(self.istek("GET", f"/api/calisma/{ad}")[1]["durum"], "calisiyor")
            self.assertNotIn("yarıda", kisa_ozet(run_dir)[0])
        self.assertIn("yarıda kaldı", kisa_ozet(run_dir)[0])

    def test_tur_klasoru_yoksa_surdurulebilir_denmez(self):
        ad, run_dir = self.kapida()
        shutil.rmtree(run_dir / "tur-01")
        self.assertEqual(drm.durum(run_dir), "bilinmiyor")
        self.assertIn("yeni bir çalışma açın", drm.mesaj("bilinmiyor", run_dir))

    def test_bos_metin_ve_cok_buyuk_istek(self):
        kod, y, _b = self.istek("POST", "/api/calismalar", {"ad": "bos", "metin": METIN, "brief": "b"})
        (self.works / y["ad"] / "metin.md").write_text(" \n", encoding="utf-8")
        kod, hata, _b = self.istek("POST", f"/api/calisma/{y['ad']}/baslat", {"olcut": "genel"})
        self.assertEqual(kod, 422)
        self.assertIn("metin boş", hata["hata"])
        self.assertFalse((self.works / y["ad"] / "run.json").exists())
        kod, hata, _b = self.istek("POST", "/api/calismalar", {"ad": "x", "metin": "a" * (20 * 1024 * 1024), "brief": ""})
        self.assertEqual(kod, 413)
        self.assertIn("en çok 2 MB", hata["hata"])
        self.assertIn("theaipanel new <ad> --text <dosya>", hata["hata"])

    def test_doldurulmamis_gorev_tanimi_onay_sorusunda_soylenir(self):
        sablon = self.istek("GET", "/api/sablon/brief")[1]["brief"]
        govde = {"ad": "s", "metin": METIN, "brief": sablon, "baslat": True, "olcut": "genel"}
        kod, hata, _b = self.istek("POST", "/api/calismalar", govde)
        self.assertEqual((kod, hata["kod"]), (422, "gonderim_onayi"))
        self.assertTrue(hata["hata"].startswith("UYARI: görev tanımı doldurulmamış"), hata["hata"])
        kod, hata, _b = self.istek("POST", "/api/calismalar", {**govde, "brief": sablon + "\nOkur: yeni başlayan\n"})
        self.assertEqual(hata["kod"], "gonderim_onayi")
        self.assertNotIn("UYARI", hata["hata"])


class TestKomutSatiri(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-verify-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.works = self.tmp / "works"
        p = mock.patch.object(uygulama, "_aktif", uygulama.AppContext(self.works))
        p.start()
        self.addCleanup(p.stop)
        self.cfg = self.tmp / "config.yaml"
        self.cfg.write_text(TEST_CONFIG.read_text(encoding="utf-8") + f"\nworks_dir: {self.works}\n", encoding="utf-8")

    def calistir(self, *argv):
        tampon = io.StringIO()
        with redirect_stdout(tampon):
            kod = cli.main(["--config", str(self.cfg), *argv])
        return kod, tampon.getvalue()

    def calisma(self, metin):
        self.assertEqual(self.calistir("new", "x")[0], 0)
        work = next(self.works.iterdir())
        (work / "metin.md").write_text(metin, encoding="utf-8")
        return work

    def test_bos_metinle_calisma_acilmaz_ve_baslamaz(self):
        bos = self.tmp / "bos.md"
        for icerik in ("", " \n\t\n"):
            bos.write_text(icerik, encoding="utf-8")
            kod, cikti = self.calistir("new", "bos", "--text", str(bos))
            self.assertEqual(kod, 2)
            self.assertIn("dosya boş", cikti)
        self.assertFalse(self.works.exists() and list(self.works.iterdir()))
        work = self.calisma(" \n")
        with mock.patch.object(hz, "ilk_turu_baslat", side_effect=AssertionError("çağrı başlamamalı")):
            kod, cikti = self.calistir("review", work.name, "--rubric", "genel")
        self.assertEqual(kod, 2)
        self.assertIn("metin boş", cikti)

    def test_gorev_tanimi_uyarisi_engellemez(self):
        work = self.calisma(METIN)
        with mock.patch.object(hz, "ilk_turu_baslat", return_value=0) as baslat:
            self.assertIn("görev tanımı doldurulmamış", self.calistir("review", work.name, "--rubric", "genel")[1])
            (work / "brief.md").write_text("# Amaç\nDenemek\n", encoding="utf-8")
            self.assertNotIn("doldurulmamış", self.calistir("review", work.name, "--rubric", "genel")[1])
        self.assertEqual(baslat.call_count, 2)
        self.assertIsNotNone(hz.doldurulmamis_brief_notu((TEMPLATES_DIR / "brief.md").read_text(encoding="utf-8") + "\n\n"))

    def test_kapali_girdi_onay_sayilmaz(self):
        def kapali(_soru):
            raise EOFError
        self.assertFalse(check_inputs({"m": "gizli\u200bkarakter"}, {}, ask=kapali, out=lambda *_a: None))
        with mock.patch.object(cli, "_calistir", side_effect=EOFError):
            kod, cikti = self.calistir("status", "x")
        self.assertEqual(kod, 3)
        self.assertIn("Soru yanıtlanamadı", cikti)

    def test_ctrl_c_iletisi(self):
        work = self.calisma(METIN)
        with mock.patch.object(hz, "ilk_turu_baslat", side_effect=KeyboardInterrupt):
            kod, cikti = self.calistir("review", work.name, "--rubric", "genel")
            self.assertEqual(kod, cli.KESILDI)
            self.assertIn("hiçbir şey gönderilmedi", cikti)
        with mock.patch.object(cli, "_calistir", side_effect=KeyboardInterrupt):
            self.assertEqual(self.calistir("ui"), (cli.KESILDI, "\nDurduruldu.\n"))

    @unittest.skipIf(os.name == "nt", "SIGINT alt sürece POSIX'te gönderilir")
    def test_ctrl_c_suren_paralel_cagrilari_durdurur(self):
        """Gerçek süreç: 60 sn süren hakemler, tur başladıktan sonra SIGINT. Önceden çağrılar bitene kadar bekler,
        sonra bir kez daha denerdi."""
        work = self.calisma(METIN)
        # Testler bir betikten arka planda koşarsa SIGINT yok sayılır ve alt sürece de öyle geçer: olağan hâline alınır.
        betik = ("import signal, sys\nsignal.signal(signal.SIGINT, signal.default_int_handler)\n"
                 "from theaipanel import round as rnd\nfrom theaipanel.adapters import FakeAdapter\n"
                 "rnd.make_adapter = lambda e, c: FakeAdapter(responses=['{}'], delay_s=60)\n"
                 "from theaipanel.cli import main\nsys.exit(main(sys.argv[1:]))\n")
        p = subprocess.Popen([sys.executable, "-c", betik, "--config", str(self.cfg), "review", work.name, "--rubric",
                              "genel", "--allow-sleep"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", env={**os.environ, "PYTHONPATH": str(KOK / "src"), "PYTHONUTF8": "1",
                                                    "THEAIPANEL_HOME": str(self.tmp / "ev")})
        try:
            son = time.monotonic() + 30
            while len(list(work.glob("tur-01/raw/*.stdin"))) < 2 and time.monotonic() < son and p.poll() is None:
                time.sleep(0.05)
            time.sleep(0.3)
            p.send_signal(signal.SIGINT)
            cikti = p.communicate(timeout=25)[0]
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()
        self.assertEqual(p.returncode, cli.KESILDI, cikti)
        self.assertNotIn("Traceback", cikti)
        self.assertIn(f"theaipanel continue {work.name}", cikti)
        self.assertFalse(list(work.glob("tur-01/raw/*.try2.*")), "kesilen çağrı yeniden denenmez")
        self.assertEqual(drm.durum(work), "yarim")
        self.assertEqual(json.loads((work / "run.json").read_text(encoding="utf-8"))["rubric"], "genel")


if __name__ == "__main__":
    unittest.main()
