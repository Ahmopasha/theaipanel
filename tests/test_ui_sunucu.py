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

from theaipanel import uygulama
from theaipanel import dil, loop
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
        self.patches = [mock.patch.object(uygulama, "_aktif", uygulama.AppContext(self.works))]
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

    def kararlari_kaydet(self, ad, govde):
        """Sayfanın yaptığı gibi: gördüğü kararların sürümüyle kaydeder."""
        k = self.istek("GET", f"/api/calisma/{ad}")[1].get("kararlar") or {}
        if isinstance(govde, dict):
            govde = {"beklenen_sha256": k.get("sha256"), **govde}
        return self.istek("PUT", f"/api/calisma/{ad}/kararlar", govde)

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
            self.assertIn(i["uyanik"]["durum"], ("kapali", "tutuluyor", "pil_dusuk", "desteklenmiyor"))
            if i["durum"] != "calisiyor":
                return i
            time.sleep(0.1)
        self.fail("is zamaninda bitmedi")

    def test_full_run_over_http(self):
        metin = (EXAMPLES_DIR / "ornek-metin.md").read_text(encoding="utf-8")
        govde = {"ad": "çay notu", "metin": metin, "brief": "# Brief\n", "olcut": "genel", "baslat": True}
        once = sorted(x.name for x in self.works.iterdir())
        kod, r, _ = self.istek("POST", "/api/calismalar", govde)        # açık gönderim onayı olmadan gitmez
        self.assertEqual((kod, r.get("kod")), (422, "gonderim_onayi"), r)
        self.assertTrue(r["alicilar"] and all("adapter" in a and "veri" in a for a in r["alicilar"]))
        self.assertEqual(sorted(x.name for x in self.works.iterdir()), once, "onaysiz istek klasor olusturmaz")
        iz, imza = r["alicilar_izi"], r["imza"]
        self.assertIn("Tur sınırı", r["hata"], "karar modu ve tur sınırı onayda görünür")
        kod, r, _ = self.istek("POST", "/api/calismalar", {**govde, "gonderim_onayi": "eski-liste", "imza": imza})
        self.assertEqual((kod, r.get("kod"), r.get("alicilar_izi")), (422, "gonderim_onayi", iz), r)
        self.assertIn("değişti", r["hata"])                        # gösterilen liste güncel değilse yeniden sorulur
        kod, r, _ = self.istek("POST", "/api/calismalar", {**govde, "gonderim_onayi": iz})
        self.assertEqual((kod, r.get("kod")), (422, "gonderim_onayi"), "içerik imzasız onay sayılmaz")
        kod, r, _ = self.istek("POST", "/api/calismalar", {**govde, "gonderim_onayi": iz, "imza": imza})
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
        self.assertEqual(len(plan), 2, "demo: editor iki maddeyi birlestirip kabul eder")
        self.assertEqual(c["kararlar"]["onay_bekleyen"], [m["id"] for m in plan], "kullanici henuz secmedi")
        # Geçersiz karar 422 ve dosya değişmez.
        tur = c["kararlar"]["round"]
        self.assertEqual(tur, 1)
        kod, r, _ = self.kararlari_kaydet(ad, {"round": 2, "plan": []})
        self.assertEqual((kod, r.get("kod")), (409, "eski_tur"))
        # Sürümsüz istek 400; eski sürümle (başka sekmede değişmiş) 409 ve dosya değişmez.
        once = (self.works / ad / "tur-01" / "decisions.yaml").read_bytes()
        kod, r, _ = self.istek("PUT", f"/api/calisma/{ad}/kararlar", {"round": tur, "plan": []})
        self.assertEqual((kod, r.get("kod")), (400, "surum_eksik"))
        kod, r, _ = self.istek("PUT", f"/api/calisma/{ad}/kararlar",
                               {"round": tur, "plan": [], "beklenen_sha256": "0" * 64})
        self.assertEqual((kod, r.get("kod")), (409, "degisti"))
        self.assertEqual((self.works / ad / "tur-01" / "decisions.yaml").read_bytes(), once)
        kod, r, _ = self.kararlari_kaydet(ad,
                               {"round": tur, "plan": [{"id": plan[0]["id"], "severity": "felaket"}]})
        self.assertEqual(kod, 422, r)
        kod, r, _ = self.kararlari_kaydet(ad, {"round": tur, "plan": [{"id": "P-99", "decision": "ret"}]})
        self.assertEqual(kod, 400, r)
        self.assertEqual(self.kararlari_kaydet(ad, {"round": tur, "plan": 123})[0], 400)
        # Kendi maddesini ekle, kaydet.
        kod, r, _ = self.kararlari_kaydet(ad,
                               {"round": tur, "plan": [{"id": plan[0]["id"], "note": "web notu"}],
                                "user_items": [{"action": "Basliga 'kisa' kelimesini ekle.", "location": "Baslik"}]})
        self.assertEqual(kod, 200, r)
        self.assertEqual(r["kararlar"]["plan"][0]["note"], "web notu")
        self.assertEqual(len(r["kararlar"]["user_items"]), 1)
        self.assertEqual(r["kararlar"]["onay_bekleyen"], [m["id"] for m in plan], "yalniz not: karar verilmedi")
        kayit = [json.loads(x) for x in (self.works / ad / "gunluk.jsonl").read_text(encoding="utf-8").splitlines()
                 if '"kararlar_kaydedildi"' in x][-1]
        self.assertIsNone(kayit.get("plan"), "editorun onerisi kullanici karari gibi yazilmaz")
        self.assertEqual(kayit["karar_bekleyen"], [m["id"] for m in plan])
        # Karar verilmeden devam: editorun onerisi kendiliginden uygulanmaz.
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/devam", {})
        self.assertEqual(kod, 202, r)
        i = self.bekle(r["is"])
        self.assertEqual(i["cikis_kodu"], 4, i["satirlar"])
        self.assertEqual(self.istek("GET", f"/api/calisma/{ad}")[1]["durum"], "kapida")
        self.assertFalse((self.works / ad / "tur-02").exists(), "hicbir sey uygulanmadi")
        kod, r, _ = self.kararlari_kaydet(ad,
                               {"round": tur, "plan": [{"id": m["id"], "decision": "kabul"} for m in plan]})
        self.assertEqual((kod, r["kararlar"]["onay_bekleyen"]), (200, []), r)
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
        # Son taslağı tarayıcıda düzenleme: eski sürüm, boş metin, kilit reddedilir; kaydedilen metin kabul edilir.
        st = c["son_taslak"]
        self.assertTrue(st["yol"].endswith("draft.md") and st["metin"] and not st["panel_hali_var"], st)
        uc = f"/api/calisma/{ad}/son-taslak"
        yeni = st["metin"].rstrip("\n") + "\n\nYazarın elle eklediği son cümle.\n"
        self.assertEqual(self.istek("PUT", uc, {"metin": yeni, "beklenen_sha256": "0" * 64})[1].get("kod"), "degisti")
        self.assertEqual(self.istek("PUT", uc, {"metin": yeni})[0], 400)
        self.assertEqual(self.istek("PUT", uc, {"metin": "  \n", "beklenen_sha256": st["sha256"]})[0], 422)
        with calisma_kilidi(self.works / ad):
            self.assertEqual(self.istek("PUT", uc, {"metin": yeni, "beklenen_sha256": st["sha256"]})[0], 409)
        kod, r, _ = self.istek("PUT", uc, {"metin": st["metin"], "beklenen_sha256": st["sha256"]})
        self.assertEqual((kod, r["degisti"]), (200, False))
        kod, r, _ = self.istek("PUT", uc, {"metin": yeni, "beklenen_sha256": st["sha256"]})
        self.assertEqual((kod, r["degisti"]), (200, True), r)
        taslak = self.works / ad / st["yol"]
        self.assertEqual(taslak.read_text(encoding="utf-8"), yeni)
        self.assertEqual(taslak.with_name("draft.panel.md").read_text(encoding="utf-8"), st["metin"],
                         "panelin ürettiği hâl bir kez saklanır")
        c = self.istek("GET", f"/api/calisma/{ad}")[1]
        self.assertEqual((c["son_taslak"]["metin"], c["son_taslak"]["sha256"]), (yeni, r["sha256"]))
        self.assertTrue(c["son_taslak"]["panel_hali_var"])
        kod, r2, _ = self.istek("PUT", uc, {"metin": yeni + "Bir satır daha.\n", "beklenen_sha256": r["sha256"]})
        self.assertEqual(kod, 200, r2)
        self.assertEqual(taslak.with_name("draft.panel.md").read_text(encoding="utf-8"), st["metin"],
                         "ikinci düzenleme panel hâlinin üzerine yazmaz")
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/bitir", ham_govde=b"")
        self.assertEqual((kod, r.get("kod")), (400, "niyet_eksik"), "boş gövdeli bitirme kabul edilmez")
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/bitir", {"niyet": "son_kabul"})
        self.assertEqual((kod, r.get("kod")), (400, "surum_eksik"), "son kabulde görülen taslak sürümü zorunlu")
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/bitir", {"niyet": "son_kabul",
                                                                   "beklenen_sha256": r2["sha256"]})
        is_sonucu = self.bekle(r["is"])
        self.assertEqual(is_sonucu["cikis_kodu"], 0)
        is_metni = "\n".join(is_sonucu.get("satirlar") or [])
        c = self.istek("GET", f"/api/calisma/{ad}")[1]
        self.assertEqual(c["durum"], "bitti")
        self.assertTrue(c["son_metin"])
        self.assertIn("Yazarın elle eklediği son cümle.\nBir satır daha.", c["son_metin"], "düzenlenen taslak kabul edilir")
        self.assertTrue(c["son_metin_yol"].startswith("son-metin"))
        self.assertEqual(pathlib.Path(c["son_metin_tam_yol"]).resolve(), (self.works / ad / c["son_metin_yol"]).resolve())
        self.assertIn("Son kabul verildi.", is_metni)
        self.assertNotIn("yazıldıktan sonra değişmiş", is_metni, "arayüzden düzenleme son kabul raporuna işlendi")
        self.assertIsNone(c["son_taslak"])
        self.assertEqual(self.istek("PUT", uc, {"metin": yeni, "beklenen_sha256": r2["sha256"]})[0], 409,
                         "bitmiş çalışmada düzenleme yok")
        # Karar günlüğü: arayüzden yapılan her adım "arayuz" kaynağıyla, zincir sağlam (Y2).
        kayitlar = list(reversed(c["gunluk"]["kayitlar"]))
        olaylar = [k["olay"] for k in kayitlar]
        self.assertEqual(olaylar[0], "calisma_basladi")
        self.assertEqual(olaylar[-1], "bitti")
        self.assertIn("kararlar_kaydedildi", olaylar)
        self.assertEqual(olaylar.count("son_taslak_duzenlendi"), 2, "değişmeyen kayıt günlüğe girmez")
        self.assertIn("kararlar_uygulandi", olaylar)
        self.assertEqual({k["kaynak"] for k in kayitlar}, {"arayuz"})
        self.assertTrue(c["gunluk"]["zincir"]["saglam"])
        self.assertIn("Karar günlüğü", c["gunluk_md"])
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
        kod, r3, _ = self.istek("POST", "/api/calismalar", {"ad": "t", "metin": tablo, "brief": "b"})
        self.assertEqual((kod, r3.get("kod")), (422, "veri_koruma_onay"), "kimlik tablosu onayla geçer")
        self.assertEqual(r3["satirlar"], {"metin": [1, 2, 3, 4, 5, 6]})
        self.assertEqual(self.istek("POST", "/api/calismalar",
                                    {"ad": "t", "metin": tablo, "brief": "b", "onay": True})[0], 201)

    def test_start_prepared_work_and_no_orphan_on_missing_roles(self):
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "hazir", "metin": "Bir metin burada.\n", "brief": "# B\n"})
        self.assertEqual(kod, 201)
        ad = r["ad"]
        self.assertEqual(self.istek("GET", f"/api/calisma/{ad}")[1]["durum"], "hazirlik")
        self.assertEqual(self.istek("POST", f"/api/calisma/{ad}/baslat", {"olcut": "yok"})[0], 422)
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/baslat", {"olcut": "genel"})
        self.assertEqual((kod, r.get("kod")), (422, "gonderim_onayi"), r)
        self.assertFalse((self.works / ad / "run.json").exists())
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/baslat", {"olcut": "genel", "gonderim_onayi": True})
        self.assertEqual(kod, 202, r)
        self.assertEqual(self.bekle(r["is"])["cikis_kodu"], 0)
        self.assertEqual(self.istek("GET", f"/api/calisma/{ad}")[1]["durum"], "kapida")
        once = sorted(x.name for x in self.works.iterdir())
        self.uyg.cfg["reviewers"] = []
        kod, _, _ = self.istek("POST", "/api/calismalar", {"ad": "rolsuz", "metin": "m", "brief": "b", "olcut": "genel",
                                                           "baslat": True})
        self.assertEqual(kod, 409)
        self.assertEqual(sorted(x.name for x in self.works.iterdir()), once, "sahipsiz klasor kalmaz")

    def test_archive_delete_restore_and_running_work_is_protected(self):
        from theaipanel import arsiv
        from theaipanel.kilit import calisma_kilidi
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "eski", "metin": "Bir metin.\n", "brief": "# B\n"})
        ad = r["ad"]
        self.assertEqual(self.istek("POST", f"/api/calisma/{ad}/arsivle", {})[0], 200)
        self.assertEqual(self.istek("GET", "/api/calismalar")[1]["calismalar"], [])
        self.assertEqual([c["ad"] for c in self.istek("GET", "/api/arsiv")[1]["calismalar"]], [ad])
        self.assertEqual(self.istek("POST", f"/api/calisma/{ad}/arsivden-cikar", {})[0], 200)
        self.assertEqual(self.istek("POST", f"/api/calisma/{ad}/sil", {})[0], 422, "onaysiz silinmez")
        with calisma_kilidi(self.works / ad):        # başka bir yerde (ör. terminalde) çalışıyor
            for eylem, govde in (("arsivle", {}), ("sil", {"onay": True})):
                kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/{eylem}", govde)
                self.assertEqual((kod, r.get("kod")), (409, "arsiv"), r)
        self.assertTrue((self.works / ad).is_dir())
        kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/sil", {"onay": True})
        self.assertEqual(kod, 200, r)
        self.assertFalse((self.works / ad).exists())
        cop = self.istek("GET", "/api/cop")[1]["cop"]
        self.assertEqual([(c["ad"], c["kalan_gun"]) for c in cop], [(ad, arsiv.COP_GUN)])
        self.assertEqual(self.istek("POST", f"/api/cop/{cop[0]['cop_ad']}/geri-al", {})[1], {"ad": ad})
        self.assertTrue((self.works / ad / "brief.md").is_file())
        self.assertIn(self.istek("POST", "/api/cop/..%2F..%2Fx/geri-al", {})[0], (404, 409))
        self.assertEqual(self.istek("POST", "/api/cop/yok__20260101-000000/geri-al", {})[0], 409)
        cop_ad = self.istek("POST", f"/api/calisma/{ad}/sil", {"onay": True})[1]["cop_ad"]
        self.assertEqual(self.istek("POST", f"/api/cop/{cop_ad}/kalici-sil", {})[0], 422)
        self.assertEqual(self.istek("POST", f"/api/cop/{cop_ad}/kalici-sil", {"onay": True})[0], 200)
        self.assertEqual(self.istek("GET", "/api/cop")[1]["cop"], [])

    def test_gate_outputs_and_decisions_are_on_disk_before_the_next_step(self):
        """Kapıda turun bütün çıktıları diskte; kullanıcının kararları revizöre ve sonraki tura gitmeden yazılmış."""
        import json as js
        import yaml as yml
        kod, r, _ = self.istek("POST", "/api/calismalar", {
            "ad": "kayit", "metin": (EXAMPLES_DIR / "ornek-metin.md").read_text(encoding="utf-8"), "brief": "# B\n",
            "olcut": "genel", "baslat": True, "gonderim_onayi": True})
        ad = r["ad"]
        self.bekle(r["is"])
        rd = self.works / ad / "tur-01"
        for dosya in ("editor.md", "editor.json", "mapping.json", "decisions.yaml", "assignment.json", "round.json"):
            self.assertTrue((rd / dosya).is_file(), dosya)
        self.assertTrue(list(rd.glob("draft.*")))
        self.assertEqual(len(list((rd / "reviews").glob("*.json"))), 3)
        for hakem in js.loads((rd / "mapping.json").read_text()).values():
            self.assertTrue(hakem["ok"])
        self.assertTrue((self.works / ad / "summary.md").is_file())
        plan = self.istek("GET", f"/api/calisma/{ad}")[1]["kararlar"]["plan"]
        kod, r, _ = self.kararlari_kaydet(ad,
                               {"round": 1, "plan": [{"id": plan[0]["id"], "decision": "ret", "note": "gerek yok"},
                                                     {"id": plan[1]["id"], "decision": "kabul"}]})
        self.assertEqual(kod, 200, r)
        kayitli = yml.safe_load((rd / "decisions.yaml").read_text(encoding="utf-8"))
        self.assertEqual(kayitli["plan"][0]["decision"], "ret", "kaydet: karar hemen diskte")
        goruldu = []
        asil_revise, asil_tur = loop.revise, loop.run_reviews

        def denetle(adim):
            karar = yml.safe_load((rd / "decisions.yaml").read_text(encoding="utf-8"))
            defter = js.loads((self.works / ad / "ledger.json").read_text(encoding="utf-8"))
            olaylar = [js.loads(x)["olay"] for x in (self.works / ad / "gunluk.jsonl").read_text().splitlines()]
            goruldu.append((adim, karar["plan"][0]["decision"],
                            [h["user_decision"] for e in defter for h in e["history"]
                             if h["round"] == 1 and h.get("plan_id") == plan[0]["id"] and h.get("user_decision")],
                            "kararlar_uygulandi" in olaylar))

        def revise(*a, **k):
            denetle("revizor")
            return asil_revise(*a, **k)

        def run_reviews(*a, **k):
            denetle("tur")
            return asil_tur(*a, **k)
        with mock.patch.object(loop, "revise", revise), mock.patch.object(loop, "run_reviews", run_reviews):
            kod, r, _ = self.istek("POST", f"/api/calisma/{ad}/devam", {})
            self.assertEqual(kod, 202, r)
            self.bekle(r["is"])
        self.assertTrue(goruldu, "revizor ya da sonraki tur calismadi")
        for adim, karar, defter, gunlukte in goruldu:
            self.assertEqual((karar, defter, gunlukte), ("ret", ["ret"], True), adim)

    def test_settings_belong_to_each_work_and_are_locked_while_running(self):
        from theaipanel.kilit import calisma_kilidi
        varsayilan = self.istek("GET", "/api/ayarlar/yeni")[1]
        self.assertEqual(varsayilan["kaynak"], "genel")
        ayarlar = dict(varsayilan["ayarlar"], max_rounds=2)
        self.assertNotIn("ui_language", ayarlar)   # dil ayarı yok: panel her zaman Türkçe
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "bir", "metin": "Metin.\n", "brief": "# B\n",
                                                          "ayarlar": ayarlar})
        self.assertEqual(kod, 201, r)
        bir = r["ad"]
        self.assertTrue((self.works / bir / "ayarlar.yaml").is_file())
        yeni = self.istek("GET", "/api/ayarlar/yeni")[1]
        self.assertEqual((yeni["kaynak"], yeni["calisma"], yeni["ayarlar"]["max_rounds"]), ("son_calisma", bir, 2))
        kod, r, _ = self.istek("POST", "/api/calismalar", {"ad": "iki", "metin": "Metin.\n", "brief": "# B\n",
                                                          "ayarlar": dict(ayarlar, max_rounds=7)})
        iki = r["ad"]
        b = self.istek("GET", f"/api/calisma/{bir}/ayarlar")[1]
        self.assertEqual((b["ayarlar"]["max_rounds"], b["kilitli"]), (2, False))
        kod, r, _ = self.istek("PUT", f"/api/calisma/{bir}/ayarlar", {"ayarlar": dict(b["ayarlar"], max_rounds=4)})
        self.assertEqual((kod, r.get("kod")), (400, "surum_eksik"), "sayfanın gördüğü sürüm zorunlu")
        kod, r, _ = self.istek("PUT", f"/api/calisma/{bir}/ayarlar", {"ayarlar": dict(b["ayarlar"], max_rounds=4),
                                                                      "surum": b["surum"]})
        self.assertEqual(kod, 200, r)
        b = self.istek("GET", f"/api/calisma/{bir}/ayarlar")[1]
        self.assertEqual(self.istek("GET", f"/api/calisma/{bir}/ayarlar")[1]["ayarlar"]["max_rounds"], 4)
        self.assertEqual(self.istek("GET", f"/api/calisma/{iki}/ayarlar")[1]["ayarlar"]["max_rounds"], 7,
                         "bir calismanin ayari digerini etkilemez")
        with calisma_kilidi(self.works / bir):
            self.assertTrue(self.istek("GET", f"/api/calisma/{bir}/ayarlar")[1]["kilitli"])
            kod, r, _ = self.istek("PUT", f"/api/calisma/{bir}/ayarlar", {"ayarlar": dict(b["ayarlar"], max_rounds=9),
                                                                          "surum": b["surum"]})
            self.assertEqual((kod, r.get("kod")), (409, "calisiyor"))
        kod, r, _ = self.istek("PUT", f"/api/calisma/{bir}/ayarlar", {"ayarlar": dict(b["ayarlar"], max_rounds=0),
                                                                      "surum": b["surum"]})
        self.assertEqual(kod, 422)
        self.assertEqual(self.istek("GET", f"/api/calisma/{bir}/ayarlar")[1]["ayarlar"]["max_rounds"], 4)
        # Başlatılan çalışma kendi ayarlarıyla koşar (tur sınırı çalışma kaydına geçer).
        kod, r, _ = self.istek("POST", f"/api/calisma/{bir}/baslat", {"olcut": "genel", "gonderim_onayi": True})
        self.assertEqual(kod, 202, r)
        self.bekle(r["is"])
        import json as js
        self.assertEqual(js.loads((self.works / bir / "run.json").read_text())["max_rounds"], 4)

    def test_trash_expires_after_30_days(self):
        import datetime
        import json as js
        from theaipanel import arsiv
        d = self.works / ".cop" / "eski__20260101-000000"
        d.mkdir(parents=True)
        eski = (datetime.datetime.now() - datetime.timedelta(days=31)).isoformat(timespec="seconds")
        (d / arsiv.COP_BILGISI).write_text(js.dumps({"ad": "eski", "silinme": eski}))
        from theaipanel import sahiplik
        sahiplik.isaretle(d)                     # panelin taşıdığı öğe: kalıcı silinir
        self.assertEqual(arsiv.temizle(), ["eski__20260101-000000"])
        self.assertFalse(d.exists())

    def test_trash_cleanup_skips_items_it_cannot_prove_are_panel_works(self):
        # Kendiliğinden kalıcı silme yalnızca panelin taşıdığı (silinme kaydı ve panel kaydı olan) öğelere yapılır.
        import datetime
        import json as js
        from theaipanel import arsiv
        eski = (datetime.datetime.now() - datetime.timedelta(days=31)).isoformat(timespec="seconds")
        kayitsiz = self.works / ".cop" / "kayitsiz__20260101-000000"     # silinme kaydı yok
        kayitsiz.mkdir(parents=True)
        (kayitsiz / "notlar.txt").write_text("kullanıcı dosyası", encoding="utf-8")
        yabanci = self.works / ".cop" / "yabanci__20260101-000000"       # kayıt var, panel kaydı yok
        yabanci.mkdir()
        (yabanci / arsiv.COP_BILGISI).write_text(js.dumps({"ad": "yabanci", "silinme": eski}))
        (yabanci / "veri.csv").write_text("1,2\n", encoding="utf-8")
        atlanan = []
        self.assertEqual(arsiv.temizle(atlanan=atlanan), [])
        self.assertTrue(kayitsiz.is_dir() and yabanci.is_dir())
        self.assertEqual(sorted(atlanan), ["kayitsiz__20260101-000000", "yabanci__20260101-000000"])

    def test_trash_rejects_names_it_could_not_list_again(self):
        from theaipanel import arsiv
        tuhaf = self.works / "boşluklu ad"
        tuhaf.mkdir()
        (tuhaf / "brief.md").write_text("b", encoding="utf-8")
        (tuhaf / "metin.md").write_text("m", encoding="utf-8")
        with self.assertRaises(arsiv.ArsivHatasi):
            arsiv.sil(tuhaf)
        self.assertTrue(tuhaf.is_dir())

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
        self.assertIn("başka bir yerde", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
