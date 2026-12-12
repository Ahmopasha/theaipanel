"""`theaipanel ui`: bütün panel sekmeleri kapanınca (nabız kesilince) arayüz kendiliğinden kapanır."""
import http.client
import re
import threading
import time
import unittest
from unittest import mock

from tests.test_ui_sunucu import SunucuTabani
from theaipanel.ui import sunucu


class TestNabiz(SunucuTabani):
    def test_heartbeat_endpoint_records_an_open_page(self):
        self.assertIsNone(self.uyg.son_nabiz)
        self.assertFalse(sunucu.kendiliginden_kapanmali(self.uyg), "sayfa hiç açılmadıysa kapanmaz")
        kod, veri, _ = self.istek("GET", "/api/nabiz")
        self.assertEqual((kod, veri), (200, {"tamam": True}))
        self.assertIsNotNone(self.uyg.son_nabiz)
        kod, _, _ = self.istek("GET", "/api/nabiz", cerez=False)
        self.assertEqual(kod, 403, "anahtarsız istek nabız sayılmaz")

    def test_stops_only_after_silence_and_never_during_a_job(self):
        self.istek("GET", "/api/calismalar")             # her API isteği de nabızdır
        son = self.uyg.son_nabiz
        self.assertFalse(sunucu.kendiliginden_kapanmali(self.uyg, simdi=son + 60))
        self.assertTrue(sunucu.kendiliginden_kapanmali(self.uyg, simdi=son + sunucu.KAPANMA_SURESI + 1))
        with mock.patch.object(self.uyg.isler, "suren", return_value=["calisma"]):
            self.assertFalse(sunucu.kendiliginden_kapanmali(self.uyg, simdi=son + 9999), "süren iş varken kapanmaz")
        with mock.patch.object(self.uyg.yerel, "durum", return_value={"durum": "suruyor"}):
            self.assertFalse(sunucu.kendiliginden_kapanmali(self.uyg, simdi=son + 9999), "model inerken kapanmaz")

    def test_ui_command_stops_by_itself_when_pages_are_gone(self):
        satirlar, bitti = [], threading.Event()
        sonuc = {}

        def kos():
            sonuc["kod"] = sunucu.calistir(self.cfg, tarayici=False, out=satirlar.append, kapanma_suresi=1.0)
            bitti.set()
        threading.Thread(target=kos, daemon=True).start()
        for _ in range(100):
            adres = next((s for s in satirlar if "http://127.0.0.1:" in s), None)
            if adres:
                break
            time.sleep(0.05)
        port, belirtec = re.search(r"127\.0\.0\.1:(\d+)/#t=(\S+)", adres).groups()
        time.sleep(1.5)
        self.assertFalse(bitti.is_set(), "hiç sayfa açılmadıysa beklemeye devam eder")
        c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=10)
        c.request("GET", "/api/nabiz", headers={"Host": f"127.0.0.1:{port}", sunucu.BELIRTEC_BASLIGI: belirtec})
        self.assertEqual(c.getresponse().status, 200)
        c.close()
        self.assertTrue(bitti.wait(10), "sayfa kapandıktan sonra kendiliğinden kapanmalı")
        self.assertEqual(sonuc["kod"], 0)
        self.assertTrue(any("açık panel sayfası kalmadı" in s for s in satirlar), satirlar)


if __name__ == "__main__":
    unittest.main()
