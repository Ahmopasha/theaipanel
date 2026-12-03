"""Yerel web sunucusu: güvenlik denetimleri ve sahte adaptörle HTTP üzerinden uçtan uca çalışma."""
import http.client
import json
import os
import pathlib
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

from theaipanel import dil, gitops, loop
from theaipanel import round as rnd
from theaipanel.config import EXAMPLES_DIR, load_config
from theaipanel.kilit import calisma_kilidi
from theaipanel.ui import sunucu


class SunucuTabani(unittest.TestCase):
    def setUp(self):
        self.saved_lang = dil.current()
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-ui-"))
        self.works = self.tmp / "works"
        self.works.mkdir()
        cfg_path = self.tmp / "config.yaml"
        cfg_path.write_text((EXAMPLES_DIR / "config-sahte.yaml").read_text(encoding="utf-8")
                            + f"\nworks_dir: {self.works}\nisolation_root: {self.tmp / 'calls'}\n", encoding="utf-8")
        self.cfg = load_config(cfg_path)
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.works), mock.patch.object(loop, "RUNS_DIR", self.works),
                        mock.patch.object(gitops, "ENABLED", False)]
        for p in self.patches:
            p.start()
        self.srv, self.uyg = sunucu.kur(self.cfg, 0, belirtec="test-belirteci-123")
        self.t = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.t.start()
        self.port = self.uyg.port
        self.belirtec = "test-belirteci-123"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
        dil.set_language(self.saved_lang)

    def istek(self, yontem, yol, govde=None, *, host=None, cerez=True, origin=True, ham_govde=None, belirtec=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        if cerez:                      # (ad eski: artık çerez değil, belirteç başlığı)
            h[sunucu.BELIRTEC_BASLIGI] = belirtec or self.belirtec
        if yontem in ("POST", "PUT"):
            h["Content-Type"] = "application/json"
            if origin:
                h["Origin"] = f"http://{h['Host']}"
        veri = ham_govde if ham_govde is not None else (json.dumps(govde).encode() if govde is not None else None)
        c.request(yontem, yol, body=veri, headers=h)
        r = c.getresponse()
        icerik = r.read()
        basliklar = dict(r.getheaders())
        c.close()
        try:
            return r.status, json.loads(icerik.decode("utf-8")), basliklar
        except ValueError:
            return r.status, icerik, basliklar


class TestGuvenlik(SunucuTabani):
    def test_bound_to_loopback_only(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_no_cookies_token_header_required_for_api(self):
        kod, _, b = self.istek("GET", "/", cerez=False)
        self.assertEqual(kod, 200, "statik dosyalar belirteçsiz sunulur")
        self.assertNotIn("Set-Cookie", b)
        for yol in ("/api/durum", "/api/calismalar", "/api"):
            with self.subTest(yol=yol):
                self.assertEqual(self.istek("GET", yol, cerez=False)[0], 403)
        self.assertEqual(self.istek("GET", "/api/durum", belirtec="yanlis")[0], 403)
        self.assertEqual(self.istek("GET", "/api/durum", belirtec="hé")[0], 403, "ASCII disi belirtec cokertmez")
        self.assertEqual(self.istek("GET", "/api/durum")[0], 200)
        self.assertEqual(self.istek("GET", "/api/durum", belirtec="yanlis")[1].get("kod"), "oturum_yok")
        self.assertEqual(self.istek("POST", "/api/calismalar", {}, origin=False)[1].get("kod"), "origin")

    def test_dns_rebinding_host_rejected(self):
        for host in ("evil.example:80", f"evil.example:{self.port}", "127.0.0.1:1", "0.0.0.0"):
            with self.subTest(host=host):
                self.assertEqual(self.istek("GET", "/api/durum", host=host)[0], 403)
                self.assertEqual(self.istek("GET", "/", host=host)[0], 403)
        self.assertEqual(self.istek("GET", "/api/durum", host=f"localhost:{self.port}")[0], 200)

    def test_state_changes_need_matching_origin(self):
        govde = {"ad": "x", "metin": "a", "brief": "b"}
        self.assertEqual(self.istek("POST", "/api/calismalar", govde, origin=False)[0], 403)
        self.assertEqual(self.istek("POST", "/api/calismalar", govde, cerez=False)[0], 403)
        for origin in ("http://evil.example", f"http://localhost:{self.port}"):   # Host 127.0.0.1 iken çapraz eşleşme yok
            with self.subTest(origin=origin):
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
                c.request("POST", "/api/calismalar", body=json.dumps(govde),
                          headers={"Host": f"127.0.0.1:{self.port}", sunucu.BELIRTEC_BASLIGI: self.belirtec,
                                   "Origin": origin, "Content-Type": "application/json"})
                self.assertEqual(c.getresponse().status, 403)
                c.close()
        self.assertEqual(self.istek("PUT", "/api/calisma/x/kararlar", {}, origin=False)[0], 403)
        self.assertEqual(list(self.works.iterdir()), [])

    def test_safari_null_origin_accepted_only_with_same_origin_fetch_site(self):
        """Safari aynı sayfadan gelen istekte Origin: null gönderebilir; Sec-Fetch-Site: same-origin ile kabul edilir."""
        durumlar = ((None, 403), ("cross-site", 403), ("same-site", 403), ("same-origin", 200))
        for site, beklenen in durumlar:
            with self.subTest(site=site):
                basliklar = {"Host": f"127.0.0.1:{self.port}", sunucu.BELIRTEC_BASLIGI: self.belirtec,
                             "Origin": "null", "Content-Type": "application/json"}
                if site:
                    basliklar["Sec-Fetch-Site"] = site
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
                c.request("PUT", "/api/calisma/yok/kararlar", body="{}", headers=basliklar)
                durum = c.getresponse().status
                c.close()
                self.assertEqual(durum == 403, beklenen == 403, (site, durum))
        # belirteç olmadan null + same-origin yine reddedilir
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("PUT", "/api/calisma/yok/kararlar", body="{}", headers={
            "Host": f"127.0.0.1:{self.port}", "Origin": "null", "Sec-Fetch-Site": "same-origin",
            "Content-Type": "application/json"})
        self.assertEqual(c.getresponse().status, 403)
        c.close()

    def test_unsupported_method_returns_json_with_headers(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("PATCH", "/api/durum", headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        self.assertIn(r.status, (405, 501))
        self.assertIn("default-src 'none'", r.getheader("Content-Security-Policy") or "")
        self.assertIn("hata", json.loads(r.read().decode()))
        c.close()

    def test_negative_content_length_rejected(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest("POST", "/api/calismalar", skip_host=True)
        for k, v in (("Host", f"127.0.0.1:{self.port}"), (sunucu.BELIRTEC_BASLIGI, self.belirtec),
                     ("Origin", f"http://127.0.0.1:{self.port}"), ("Content-Type", "application/json"),
                     ("Content-Length", "-1")):
            c.putheader(k, v)
        c.endheaders()
        self.assertEqual(c.getresponse().status, 400)
        c.close()

    def test_symlinked_work_and_final_text_escape_refused(self):
        disari = self.tmp / "disari"
        disari.mkdir()
        (disari / "metin.md").write_text("gizli", encoding="utf-8")
        (self.works / "bag").symlink_to(disari, target_is_directory=True)
        self.assertEqual(self.istek("GET", "/api/calisma/bag")[0], 404)
        self.assertNotIn("bag", [x["ad"] for x in self.istek("GET", "/api/calismalar")[1]["calismalar"]])
        w = self.works / "2026-01-01_x"
        w.mkdir()
        (w / "metin.md").write_text("metin", encoding="utf-8")
        (w / "run.json").write_text(json.dumps({"finished": True, "final_text": "../../disari/metin.md"}), encoding="utf-8")
        (w / "son-metin.md").symlink_to(disari / "metin.md")
        c = self.istek("GET", f"/api/calisma/{w.name}")[1]
        self.assertIsNone(c["son_metin"])

    def test_security_headers_and_no_cors(self):
        for yol in ("/", "/api/durum", "/yok.html", "/api/yok"):
            _, _, b = self.istek("GET", yol)
            self.assertIn("default-src 'none'", b.get("Content-Security-Policy", ""))
            self.assertEqual(b.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(b.get("Cache-Control"), "no-store")
            self.assertEqual(b.get("Referrer-Policy"), "same-origin")
            self.assertNotIn("Access-Control-Allow-Origin", b)

    def test_path_traversal_rejected(self):
        (self.works / "gizli").mkdir()
        for yol in ("/../../etc/passwd", "/%2e%2e/%2e%2e/etc/passwd", "/api/calisma/..", "/api/calisma/%2e%2e%2fx",
                    "/static/../sunucu.py", "/api.py"):
            with self.subTest(yol=yol):
                self.assertIn(self.istek("GET", yol)[0], (403, 404))

    def test_non_json_and_oversized_bodies(self):
        self.assertEqual(self.istek("POST", "/api/calismalar", ham_govde=b"{bozuk")[0], 400)
        self.assertEqual(self.istek("POST", "/api/calismalar", ham_govde=b"[1]")[0], 400)
        self.assertEqual(self.istek("POST", "/api/calismalar", {"ad": "x", "metin": "a", "brief": "b",
                                                                "uzanti": ["md"]})[0], 422)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest("POST", "/api/calismalar", skip_host=True)
        for k, v in (("Host", f"127.0.0.1:{self.port}"), (sunucu.BELIRTEC_BASLIGI, self.belirtec),
                     ("Origin", f"http://127.0.0.1:{self.port}"),
                     ("Content-Type", "application/json"), ("Content-Length", str(3 * 1024 * 1024))):
            c.putheader(k, v)
        c.endheaders()
        self.assertEqual(c.getresponse().status, 413)
        c.close()

    def test_static_index_served(self):
        kod, icerik, b = self.istek("GET", "/")
        self.assertEqual(kod, 200)
        self.assertIn("text/html", b.get("Content-Type", ""))
        self.assertIn(b"app.js", icerik)


class TestUctanUca(SunucuTabani):
    def bekle(self, is_bilgisi, sure=60):
        bitis = time.monotonic() + sure
        while time.monotonic() < bitis:
            kod, i, _ = self.istek("GET", f"/api/is/{is_bilgisi['id']}")
            self.assertEqual(kod, 200)
            if i["durum"] != "calisiyor":
                return i
            time.sleep(0.1)
        self.fail("is zamaninda bitmedi")

    def test_full_run_over_http(self):
        metin = (EXAMPLES_DIR / "ornek-metin.md").read_text(encoding="utf-8")
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "çay notu", "metin": metin, "brief": "# Brief\n",
                                                          "olcut": "genel", "baslat": True})
        self.assertEqual(kod, 201, r)
        ad = r["ad"]
        i = self.bekle(r["is"])
        self.assertEqual(i["cikis_kodu"], 0, i["satirlar"])
        gunluk = "\n".join(i["satirlar"])
        for yonerge in ("theaipanel continue", "decisions.yaml"):
            self.assertNotIn(yonerge, gunluk, "komut satiri yonergeleri arayuz gunlugune girmez")
        self.assertIn("→ ", gunluk)
        kod, c, _ = self.istek("GET", f"/api/calisma/{ad}")
        self.assertEqual(c["durum"], "kapida")
        self.assertTrue(c["editor_md"])
        plan = c["kararlar"]["plan"]
        self.assertEqual(len(plan), 1)
        # Geçersiz karar 422 ve dosya değişmez.
        tur = c["kararlar"]["round"]
        self.assertEqual(tur, 1)
        kod, r, _ = self.istek("PUT", f"/api/calisma/{ad}/kararlar", {"round": 2, "plan": []})
        self.assertEqual((kod, r.get("kod")), (409, "eski_tur"))
        kod, r, _ = self.istek("PUT", f"/api/calisma/{ad}/kararlar",
                               {"round": tur, "plan": [{"id": plan[0]["id"], "severity": "felaket"}]})
        self.assertEqual(kod, 422, r)
        kod, r, _ = self.istek("PUT", f"/api/calisma/{ad}/kararlar", {"round": tur, "plan": [{"id": "P-99", "decision": "ret"}]})
        self.assertEqual(kod, 400, r)
        self.assertEqual(self.istek("PUT", f"/api/calisma/{ad}/kararlar", {"round": tur, "plan": 123})[0], 400)
        # Kendi maddesini ekle, kaydet.
        kod, r, _ = self.istek("PUT", f"/api/calisma/{ad}/kararlar",
                               {"round": tur, "plan": [{"id": plan[0]["id"], "note": "web notu"}],
                                "user_items": [{"action": "Basliga 'kisa' kelimesini ekle.", "location": "Baslik"}]})
        self.assertEqual(kod, 200, r)
        self.assertEqual(r["kararlar"]["plan"][0]["note"], "web notu")
        self.assertEqual(len(r["kararlar"]["user_items"]), 1)
        # Devam: kilitliyken 409.
        with calisma_kilidi(self.works / ad):
            self.assertEqual(self.istek("POST", f"/api/calisma/{ad}/devam", {})[0], 409)
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/devam", {})
        self.assertEqual(kod, 202, r)
        self.bekle(r["is"])
        kod, c, _ = self.istek("GET", f"/api/calisma/{ad}")
        if c["durum"] == "kapida":     # sahte editör kendi maddesini yeni tura taşıyabilir
            kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/devam", {})
            self.bekle(r["is"])
            c = self.istek("GET", f"/api/calisma/{ad}")[1]
        self.assertEqual(c["durum"], "son_kabul", c["mesaj"])
        self.assertTrue(c["editor_md"], "son kabulde de son editor raporu gelir")
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/bitir", ham_govde=b"")
        self.assertEqual(self.bekle(r["is"])["cikis_kodu"], 0)
        c = self.istek("GET", f"/api/calisma/{ad}")[1]
        self.assertEqual(c["durum"], "bitti")
        self.assertTrue(c["son_metin"])
        # Karar günlüğü: arayüzden yapılan her adım "arayuz" kaynağıyla, zincir sağlam (Y2).
        kayitlar = list(reversed(c["gunluk"]["kayitlar"]))
        olaylar = [k["olay"] for k in kayitlar]
        self.assertEqual(olaylar[0], "calisma_basladi")
        self.assertEqual(olaylar[-1], "bitti")
        self.assertIn("kararlar_kaydedildi", olaylar)
        self.assertIn("kararlar_uygulandi", olaylar)
        self.assertEqual({k["kaynak"] for k in kayitlar}, {"arayuz"})
        self.assertTrue(c["gunluk"]["zincir"]["saglam"])
        self.assertIn("Karar gunlugu", c["gunluk_md"])
        liste = self.istek("GET", "/api/calismalar")[1]["calismalar"]
        self.assertEqual([x["ad"] for x in liste], [ad])

    def test_data_guard_needs_confirmation(self):
        self.uyg.cfg["data_guard"] = {"enabled": True, "patterns": ["GIZLI-PROJE"]}
        govde = {"ad": "koruma", "metin": "Bu GIZLI-PROJE hakkinda.\n", "brief": "# B\nGIZLI-PROJE\n"}
        kod, r, _ = self.istek("POST", "/api/calismalar", govde)
        self.assertEqual((kod, r.get("kod")), (422, "veri_koruma_onay"))
        self.assertEqual(r["satirlar"], {"metin": [1], "brief": [2]}, "iki belge birlikte raporlanir")
        self.assertNotIn("GIZLI-PROJE", json.dumps(r), "eslesen metin yanitta tekrarlanmaz")
        self.assertEqual(list(self.works.iterdir()), [])
        self.assertEqual(self.istek("POST", "/api/calismalar", dict(govde, onay="true"))[0], 422, "yalnizca JSON true")
        kod, r, _ = self.istek("POST", "/api/calismalar", dict(govde, onay=True))
        self.assertEqual(kod, 201)
        # Sonradan başlatma da diskteki içeriği tarar.
        kod, r2, _ = self.istek("POST", f"/api/calisma/{r['ad']}/baslat", {"olcut": "genel"})
        self.assertEqual((kod, r2.get("kod")), (422, "veri_koruma_onay"))
        tablo = "\n".join(f"{10000000 + i},{20000000 + i},x" for i in range(6))
        kod, r3, _ = self.istek("POST", "/api/calismalar", {"ad": "t", "metin": tablo, "brief": "b", "onay": True})
        self.assertEqual((kod, r3.get("kod")), (422, "veri_koruma_engel"))

    def test_start_prepared_work_and_no_orphan_on_missing_roles(self):
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "hazir", "metin": "Bir metin burada.\n", "brief": "# B\n"})
        self.assertEqual(kod, 201)
        ad = r["ad"]
        self.assertEqual(self.istek("GET", f"/api/calisma/{ad}")[1]["durum"], "hazirlik")
        self.assertEqual(self.istek("POST", f"/api/calisma/{ad}/baslat", {"olcut": "yok"})[0], 422)
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/baslat", {"olcut": "genel"})
        self.assertEqual(kod, 202, r)
        self.assertEqual(self.bekle(r["is"])["cikis_kodu"], 0)
        self.assertEqual(self.istek("GET", f"/api/calisma/{ad}")[1]["durum"], "kapida")
        once = sorted(x.name for x in self.works.iterdir())
        self.uyg.cfg["reviewers"] = []
        kod, _, _ = self.istek("POST", "/api/calismalar", {"ad": "rolsuz", "metin": "m", "brief": "b", "olcut": "genel",
                                                           "baslat": True})
        self.assertEqual(kod, 409)
        self.assertEqual(sorted(x.name for x in self.works.iterdir()), once, "sahipsiz klasor kalmaz")

    def test_cli_respects_ui_lock(self):
        from theaipanel import cli
        work = self.works / "2026-01-01_kilit"
        work.mkdir()
        (work / "run.json").write_text("{}", encoding="utf-8")
        with calisma_kilidi(work), mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "tr"}):
            import io
            from contextlib import redirect_stdout
            buf = io.StringIO()
            with redirect_stdout(buf):
                kod = cli.main(["--config", str(self.tmp / "config.yaml"), "finish", work.name])
        self.assertEqual(kod, 2)
        self.assertIn("baska bir yerde", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
