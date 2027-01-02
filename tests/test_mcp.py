"""theaipanel mcp: JSON-RPC araçları, kullanıcıya soru (elicitation) ve kapının kullanıcıda kalması."""
import json
import re
import pathlib
import queue
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

import yaml

from theaipanel import uygulama
from theaipanel import dil, mcp_sunucu
from theaipanel.config import EXAMPLES_DIR, TEMPLATES_DIR, load_config
from theaipanel.mcp_sunucu import ARACLAR, Sunucu


def evet(soru) -> dict:
    """Onay sorusunda eylem düğmesini seçer (onay alanı: ["Vazgeç", "<eylem>"]); başka formda alanı yoksa boş içerik."""
    ozellik = soru["params"]["requestedSchema"]["properties"].get("onay") or {}
    secenek = ozellik.get("enum") or []
    return {"action": "accept", "content": {"onay": secenek[-1]} if secenek else {}}


def hayir(soru) -> dict:
    """Onay sorusunda "Vazgeç" seçilip gönderilir (accept ama onay değil)."""
    return {"action": "accept", "content": {"onay": soru["params"]["requestedSchema"]["properties"]["onay"]["enum"][0]}}


class _Cikis:
    def __init__(self, istemci):
        self.istemci = istemci
        self._tampon = b""

    def write(self, veri: bytes):
        self._tampon += veri
        while b"\n" in self._tampon:
            satir, self._tampon = self._tampon.split(b"\n", 1)
            self.istemci.al(json.loads(satir))

    def flush(self):
        pass


class Istemci:
    """Sahte MCP istemcisi: sunucunun sorularını `politika` ile yanıtlar (kullanıcının yerine)."""

    def __init__(self, cfg, kok, elicitation=True, yetenek=None):
        self.girdi: queue.Queue = queue.Queue()
        self.yanitlar: dict = {}
        self.sorular: list = []
        self.olay = threading.Condition()
        self.politika = lambda soru: {"action": "decline"}
        self.sunucu = Sunucu(cfg, iter(self.girdi.get, None), _Cikis(self), kok)
        self.t = threading.Thread(target=self.sunucu.calistir, daemon=True)
        self.t.start()
        self.sayac = 0
        yet = yetenek if yetenek is not None else ({"elicitation": {"form": {}}} if elicitation else {})
        self.cagir_ham("initialize", {"protocolVersion": "2025-06-18", "capabilities": yet,
                                      "clientInfo": {"name": "test", "version": "1"}})

    def al(self, ileti):
        if "method" in ileti:                      # sunucudan istek: kullanıcıya soru
            self.sorular.append(ileti)
            yanit = self.politika(ileti)
            if yanit is not None:                   # None: soru açık kalır (test sonra yanıtlar)
                self.girdi.put(json.dumps({"jsonrpc": "2.0", "id": ileti["id"], "result": yanit}))
            with self.olay:
                self.olay.notify_all()
            return
        with self.olay:
            self.yanitlar[ileti.get("id")] = ileti
            self.olay.notify_all()

    def cagir_ham(self, yontem, params):
        self.sayac += 1
        kimlik = self.sayac
        self.girdi.put(json.dumps({"jsonrpc": "2.0", "id": kimlik, "method": yontem, "params": params}))
        with self.olay:
            self.olay.wait_for(lambda: kimlik in self.yanitlar, timeout=30)
        return self.yanitlar[kimlik]

    def gonder_ham(self, yontem, params):
        """Yanıtı beklemeden istek gönderir; kimliği döndürür."""
        self.sayac += 1
        self.girdi.put(json.dumps({"jsonrpc": "2.0", "id": self.sayac, "method": yontem, "params": params}))
        return self.sayac

    def bekle_soru(self, n):
        with self.olay:
            if not self.olay.wait_for(lambda: len(self.sorular) >= n, timeout=30):
                raise AssertionError("soru gelmedi")

    def yanit(self, kimlik, timeout=30):
        with self.olay:
            self.olay.wait_for(lambda: kimlik in self.yanitlar, timeout=timeout)
        return self.yanitlar.get(kimlik)

    def arac(self, ad, **arg):
        r = self.cagir_ham("tools/call", {"name": ad, "arguments": arg})["result"]
        metin = r["content"][0]["text"]
        try:
            veri = json.loads(metin)
        except json.JSONDecodeError:
            veri = metin
        return r.get("isError", False), veri

    def kapat(self):
        if self.t.is_alive():
            self.girdi.put(None)
            self.t.join(10)


class TestMcp(unittest.TestCase):
    def setUp(self):
        self.dil = dil.current()
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-mcp-"))
        self.works = self.tmp / "works"
        self.works.mkdir()
        self.proje = self.tmp / "proje"
        self.proje.mkdir()
        shutil.copyfile(EXAMPLES_DIR / "ornek-metin.md", self.proje / "taslak.md")
        (self.tmp / "gizli.md").write_text("GIZLI\n", encoding="utf-8")
        cfg_path = self.tmp / "config.yaml"
        cfg_path.write_text((EXAMPLES_DIR / "config-sahte.yaml").read_text(encoding="utf-8")
                            + f"\nworks_dir: {self.works}\nisolation_root: {self.tmp / 'calls'}\ngate: auto\n",
                            encoding="utf-8")
        self.cfg = load_config(cfg_path)
        self.yamalar = [mock.patch.object(uygulama, "_aktif", uygulama.AppContext(self.works)),
                        mock.patch.object(mcp_sunucu, "ANINDA", -1),   # sahte istemci anında yanıtlar
                        mock.patch.object(mcp_sunucu, "_tarayici_ac", self._tarayici)]
        self.acilan: list[str] = []
        for y in self.yamalar:
            y.start()
        dil.set_language("en")

    def _tarayici(self, adres: str) -> bool:
        self.acilan.append(adres)
        return True

    def tearDown(self):
        for y in reversed(self.yamalar):
            y.stop()
        dil.set_language(self.dil)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def istemci(self, **k):
        i = Istemci(self.cfg, self.proje, **k)
        self.addCleanup(i.kapat)
        return i

    def bekle(self, i, ad):
        for _x in range(300):
            hata, b = i.arac("panel_work", work=ad)
            self.assertFalse(hata, b)
            if not b["is"] or b["is"]["durum"] != "calisiyor":
                return b
            time.sleep(0.1)
        self.fail("is bitmedi")

    def yeni(self, i):
        hata, s = i.arac("panel_new_work", name="cay", draft_path="taslak.md", brief="# Brief\n\nAmac: cay.\n")
        self.assertFalse(hata, s)
        return s["ad"]

    def test_tools_list_and_status(self):
        i = self.istemci()
        araclar = i.cagir_ham("tools/list", {})["result"]["tools"]
        self.assertEqual({a["name"] for a in araclar}, {a["name"] for a in ARACLAR})
        hata, s = i.arac("panel_status")
        self.assertFalse(hata)
        self.assertTrue(s["kullaniciya_sorabilir"])
        self.assertTrue(s["saglayicilar"])

    def test_report_tool(self):
        from tests.test_performans import calisma_kur
        i = self.istemci()
        hata, s = i.arac("panel_report")
        self.assertTrue(hata)
        hata, s = i.arac("panel_report", all=True)
        self.assertFalse(hata)
        self.assertIsNone(s["rapor"])
        calisma_kur(self.works)
        hata, s = i.arac("panel_report", work="2026-12-13_deneme")
        self.assertFalse(hata)
        self.assertEqual(s["rapor"]["kayit"], 5)
        self.assertIn("Who did what", s["markdown"])
        hata, s = i.arac("panel_report", all=True)
        self.assertEqual(s["rapor"]["calisma_sayisi"], 1)

    def test_draft_outside_project_is_not_read(self):
        i = self.istemci()
        (self.proje / "bag.md").symlink_to(self.tmp / "gizli.md")
        for yol in ("../gizli.md", str(self.tmp / "gizli.md"), "bag.md"):
            with self.subTest(yol=yol):
                hata, s = i.arac("panel_new_work", name="x", draft_path=yol, brief="b")
                self.assertTrue(hata)
                self.assertIn("outside", s)
        self.assertEqual([x for x in self.works.iterdir() if not x.name.startswith(".")], [])

    def test_declined_start_sends_nothing(self):
        i = self.istemci()
        ad = self.yeni(i)
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("did not confirm", s)
        self.assertFalse((self.works / ad / "run.json").exists())
        self.assertIn("sağlayıcılara", i.sorular[-1]["params"]["message"])   # pencere kişiye: Türkçe

    def test_start_window_warns_about_an_unfilled_brief(self):
        i = self.istemci()
        ad = self.yeni(i)
        i.arac("panel_start_review", work=ad, rubric="general")
        self.assertNotIn("doldurulmamış", i.sorular[-1]["params"]["message"])
        (self.works / ad / "brief.md").write_text((TEMPLATES_DIR / "brief.md").read_text(encoding="utf-8"), encoding="utf-8")
        i.arac("panel_start_review", work=ad, rubric="general")
        self.assertIn("UYARI: görev tanımı doldurulmamış", i.sorular[-1]["params"]["message"])

    def test_start_window_lists_the_works_own_providers(self):
        # Genel ayar sahte (metin makineden çıkmaz); çalışmanın kendi ayarında bir Codex hakemi var. Onay penceresi
        # metni gerçekten alacak sağlayıcıyı (OpenAI) göstermeli.
        from theaipanel.config import calisma_ayarlarini_yaz
        i = self.istemci()
        ad = self.yeni(i)
        kendi = {k: self.cfg[k] for k in ("editor", "reviser", "max_rounds", "min_reviewers", "gate")}
        kendi["reviewers"] = [*self.cfg["reviewers"], {"id": "hakem-codex", "adapter": "codex", "enabled": True}]
        calisma_ayarlarini_yaz(self.works / ad, kendi)
        hata, _s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        mesaj = i.sorular[-1]["params"]["message"]
        self.assertIn("OpenAI", mesaj)
        self.assertIn("hakem-codex hakemi: ", mesaj)        # rol bazında: hangi rol nereye gönderir
        self.assertFalse((self.works / ad / "run.json").exists())

    def test_without_elicitation_gate_tools_refuse(self):
        i = self.istemci(elicitation=False)
        ad = self.yeni(i)
        for arac, arg in (("panel_start_review", {"rubric": "general"}), ("panel_continue", {}),
                          ("panel_finish", {})):
            with self.subTest(arac=arac):
                hata, s = i.arac(arac, work=ad, **arg)
                self.assertTrue(hata)
                self.assertTrue("theaipanel ui" in s or "not started" in s, s)
        self.assertFalse((self.works / ad / "run.json").exists())
        self.assertEqual(i.sorular, [])

    def test_full_flow_user_choice_wins_over_agent_proposal(self):
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = evet
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertFalse(hata, s)
        b = self.bekle(i, ad)
        self.assertEqual(json.loads((self.works / ad / "run.json").read_text())["gate"], "manual",
                         "config gate: auto olsa da MCP'den baslayan calisma elle kapili")
        plan = b["kararlar"]["plan"]
        self.assertTrue(plan, b)

        # Ajan ret öneriyor; kullanıcı formda kabul seçiyor: kaydedilen kullanıcınınki.
        def form(soru):
            alanlar = soru["params"]["requestedSchema"]["properties"]
            return {"action": "accept", "content": {k: ("kabul" if v["type"] == "string" else False)
                                                    for k, v in alanlar.items()}}
        i.politika = form
        hata, s = i.arac("panel_decide", work=ad, plan=[{"id": plan[0]["id"], "decision": "ret", "note": "ajan notu"}],
                         user_items=[{"action": "Su miktarini yazin."}])
        self.assertFalse(hata, s)
        kayit = yaml.safe_load((self.works / ad / "tur-01" / "decisions.yaml").read_text(encoding="utf-8"))
        self.assertEqual(kayit["plan"][0]["decision"], "kabul")
        self.assertEqual(kayit["plan"][0]["note"], "ajan notu")
        self.assertEqual(kayit.get("user_items") or [], [], "kullanici kendi maddeyi formda secmedi")
        alanlar = i.sorular[-1]["params"]["requestedSchema"]["properties"]
        self.assertEqual(alanlar["k0"]["default"], "ret", "ajanin onerisi on secili")

        i.politika = lambda soru: {"action": "decline"}
        hata, s = i.arac("panel_continue", work=ad)
        self.assertTrue(hata)
        self.assertFalse((self.works / ad / "tur-02").exists())
        i.politika = evet
        hata, s = i.arac("panel_continue", work=ad)
        self.assertFalse(hata, s)
        self.bekle(i, ad)
        self.assertTrue((self.works / ad / "tur-02").exists())

    def test_hidden_characters_are_asked_about_in_the_window_before_sending(self):
        (self.proje / "taslak.md").write_text("Çay\u200b demlenir.\nSu\U000e0041 ısınır.\n", encoding="utf-8")
        i = self.istemci()
        ad = self.yeni(i)
        self.assertEqual(i.sorular, [], "klasör açılırken bir şey gönderilmez, sorulmaz")

        def politika(soru):                                   # gönderimi onaylar, görünmez karakterlerde vazgeçer
            return hayir(soru) if "GÖRÜNMEZ" in soru["params"]["message"] else evet(soru)
        i.politika = politika
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("did not confirm", s)
        self.assertFalse((self.works / ad / "run.json").exists())
        mesaj = i.sorular[-1]["params"]["message"]
        self.assertIn("metin: 2 görünmez karakter", mesaj)    # pencere kişiye: Türkçe
        self.assertIn("(U+200B) · satır 1", mesaj)
        self.assertIn("gizli etiket karakteri", mesaj)
        i.politika = evet
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertFalse(hata, s)
        self.bekle(i, ad)

    def test_first_impression_line_comes_once_after_the_work_is_finished(self):
        i = self.istemci()
        ad, b = self.baslamis(i)
        self.assertNotIn("ilk_izlenim", b)
        hata, s = i.arac("panel_finish", work=ad)
        self.assertFalse(hata, s)
        b = self.bekle(i, ad)
        self.assertEqual(b["durum"], "bitti")
        self.assertIn("template=ilk-izlenim.yml", b["ilk_izlenim"])
        self.assertNotIn("ilk_izlenim", i.arac("panel_work", work=ad)[1], "bir kez söylenir")
        self.assertEqual(self.acilan, [], "tarayıcı açılmaz")

    def baslamis(self, i):
        """Tur 1 kapıda bekleyen çalışma."""
        ad = self.yeni(i)
        i.politika = evet
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertFalse(hata, s)
        b = self.bekle(i, ad)
        self.assertTrue(b["kararlar"]["plan"], b)
        return ad, b

    @staticmethod
    def hepsi_kabul(soru):
        alanlar = soru["params"]["requestedSchema"]["properties"]
        return {"action": "accept", "content": {k: ("kabul" if v["type"] == "string" else False)
                                                for k, v in alanlar.items()}}

    def test_continue_at_gate_needs_the_users_form(self):
        i = self.istemci()
        ad, b = self.baslamis(i)
        n = len(i.sorular)
        hata, s = i.arac("panel_continue", work=ad)
        self.assertTrue(hata)
        self.assertIn("panel_decide", s)
        self.assertEqual(len(i.sorular), n, "kullaniciya bos onay bile sorulmaz")
        self.assertFalse((self.works / ad / "tur-02").exists())
        # Kullanıcı formda karar verir, sonra karar dosyası değişir: eski onay geçmez.
        i.politika = self.hepsi_kabul
        self.assertFalse(i.arac("panel_decide", work=ad)[0])
        yol = self.works / ad / "tur-01" / "decisions.yaml"
        yol.write_text(yol.read_text(encoding="utf-8") + "\n# degisti\n", encoding="utf-8")
        i.politika = evet
        hata, s = i.arac("panel_continue", work=ad)
        self.assertTrue(hata)
        self.assertFalse((self.works / ad / "tur-02").exists())

    def test_decisions_changed_during_the_dialog_are_not_applied(self):
        i = self.istemci()
        ad, _b = self.baslamis(i)
        i.politika = self.hepsi_kabul
        self.assertFalse(i.arac("panel_decide", work=ad)[0])
        yol = self.works / ad / "tur-01" / "decisions.yaml"

        def araya_gir(soru):
            yol.write_text(yol.read_text(encoding="utf-8") + "\n# arayuzden\n", encoding="utf-8")
            return evet(soru)
        i.politika = araya_gir
        hata, s = i.arac("panel_continue", work=ad)
        self.assertTrue(hata)
        self.assertIn("changed after confirmation", s)
        self.assertFalse((self.works / ad / "tur-02").exists())

    def test_decisions_changed_while_the_form_is_open_are_not_saved(self):
        i = self.istemci()
        ad, _b = self.baslamis(i)
        yol = self.works / ad / "tur-01" / "decisions.yaml"

        def araya_gir(soru):
            yol.write_text(yol.read_text(encoding="utf-8") + "\n# arayuzden\n", encoding="utf-8")
            return self.hepsi_kabul(soru)
        i.politika = araya_gir
        hata, s = i.arac("panel_decide", work=ad)
        self.assertTrue(hata)
        self.assertIn("changed while the question was open", json.dumps(s))
        self.assertTrue(yol.read_text(encoding="utf-8").endswith("# arayuzden\n"))

    def test_unconfirmed_decisions_of_a_half_round_are_not_applied(self):
        i = self.istemci()
        ad, _b = self.baslamis(i)
        ikinci = self.istemci()                            # yeni oturum: kararlar bu oturumda sorulmadı
        meta = json.loads((self.works / ad / "run.json").read_text())
        with mock.patch("theaipanel.ui.durum.durum", return_value="bilinmiyor"):
            ikinci.politika = evet
            hata, s = ikinci.arac("panel_continue", work=ad)
        self.assertTrue(hata)
        self.assertIn("not confirmed by the user", s)
        self.assertEqual(json.loads((self.works / ad / "run.json").read_text()), meta)

    def test_precondition_is_checked_under_the_job_lock(self):
        from theaipanel.ui import api
        i = self.istemci()
        ad, _b = self.baslamis(i)
        api.devam(ad, {}, self.cfg, i.sunucu.isler, on_kosul=lambda: "ENGEL")
        b = self.bekle(i, ad)
        self.assertEqual(b["is"]["durum"], "hata")
        self.assertIn("ENGEL", "\n".join(b["is"]["son_satirlar"]))
        self.assertFalse((self.works / ad / "tur-02").exists())

    def test_saved_fields_and_duplicates_are_shown(self):
        i = self.istemci()
        ad, b = self.baslamis(i)
        yol = self.works / ad / "tur-01" / "decisions.yaml"
        metin = yol.read_text(encoding="utf-8")
        doc = yaml.safe_load(metin)
        doc["plan"][0]["note"] = "DOSYADAKI NOT"
        doc["plan"][0]["duplicate_of"] = "I-999"
        doc["user_items"] = [{"action": "ONCEKI MADDE", "severity": "minor"}]
        baslik = "".join(x for x in metin.splitlines(keepends=True) if x.startswith("#"))
        yol.write_text(baslik + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
        i.politika = self.hepsi_kabul
        hata, s = i.arac("panel_decide", work=ad, user_items=[{"action": "YENI"}])
        self.assertFalse(hata, s)
        mesaj = i.sorular[-1]["params"]["message"]
        # Maddeler web sayfasındaki kartla aynı numarayla anılır: "P-01 · I-001".
        self.assertRegex(mesaj, r"- P-\d+ · I-\d+ ")
        alanlar = i.sorular[-1]["params"]["requestedSchema"]["properties"].values()
        self.assertTrue(any(re.match(r"P-\d+ · I-\d+ \[", a.get("title", "")) for a in alanlar))
        self.assertIn("DOSYADAKI NOT", mesaj)
        self.assertIn("ONCEKI MADDE", mesaj)
        kayit = yaml.safe_load(yol.read_text(encoding="utf-8"))
        self.assertEqual([m["action"] for m in kayit["user_items"]], ["ONCEKI MADDE"], "onceki korunur, yeni secilmedi")
        alan = i.sorular[-1]["params"]["requestedSchema"]["properties"]["k0"]
        self.assertEqual((alan["enum"], alan["default"]), (["kabul", "ret", "kopya"], "kopya"))
        self.assertIsNone(kayit["plan"][0].get("duplicate_of"), "kullanici kendisi karar verdi: kopya bagi kalkar")
        self.assertEqual(kayit["plan"][0]["decision"], "kabul")

    def test_draft_folder_swapped_for_a_link_is_not_read(self):
        i = self.istemci()
        (self.proje / "d").mkdir()
        (self.proje / "d" / "x.md").write_text("ic\n", encoding="utf-8")
        self.assertEqual(i.sunucu._icerden_oku(("d", "x.md")), b"ic\n")
        disari = self.tmp / "disari"
        disari.mkdir()
        (disari / "x.md").write_text("GIZLI\n", encoding="utf-8")
        shutil.rmtree(self.proje / "d")
        (self.proje / "d").symlink_to(disari, target_is_directory=True)
        with self.assertRaises(OSError):
            i.sunucu._icerden_oku(("d", "x.md"))

    def test_auto_gate_work_is_not_continued(self):
        i = self.istemci()
        ad, _b = self.baslamis(i)
        meta = json.loads((self.works / ad / "run.json").read_text())
        meta["gate"] = "auto"
        (self.works / ad / "run.json").write_text(json.dumps(meta))
        hata, s = i.arac("panel_continue", work=ad)
        self.assertTrue(hata)
        self.assertIn("automatic gate", s)

    def test_every_saved_field_is_shown_and_own_items_are_opt_in(self):
        i = self.istemci()
        ad, b = self.baslamis(i)
        pid = b["kararlar"]["plan"][0]["id"]
        uzun = "N" * 900 + " SON"
        i.politika = self.hepsi_kabul
        hata, s = i.arac("panel_decide", work=ad,
                         plan=[{"id": pid, "decision": "kabul", "note": uzun, "location": "Bolum 2"}],
                         user_items=[{"action": "Ekle", "note": "gizli talimat"}])
        self.assertFalse(hata, s)
        soru = i.sorular[-1]["params"]
        self.assertIn(uzun, soru["message"], "not kesilmeden gosterilir")
        self.assertIn("Bolum 2", soru["message"])
        self.assertIn("gizli talimat", soru["message"])
        self.assertIs(soru["requestedSchema"]["properties"]["u0"]["default"], False)
        kayit = yaml.safe_load((self.works / ad / "tur-01" / "decisions.yaml").read_text(encoding="utf-8"))
        self.assertEqual(kayit["plan"][0]["note"], uzun)
        self.assertFalse(kayit.get("user_items"))

    def test_too_long_question_is_refused_not_cut(self):
        i = self.istemci()
        ad, b = self.baslamis(i)
        n = len(i.sorular)
        hata, s = i.arac("panel_decide", work=ad,
                         plan=[{"id": b["kararlar"]["plan"][0]["id"], "note": "x" * 20000}])
        self.assertTrue(hata)
        self.assertIn("too long", s)
        self.assertEqual(len(i.sorular), n)

    def test_start_is_bound_to_the_confirmed_text(self):
        i = self.istemci()
        ad = self.yeni(i)
        metin = next((self.works / ad).glob("metin.*"))

        def degistir(soru):
            metin.write_text(metin.read_text(encoding="utf-8") + "\nEK\n", encoding="utf-8")
            return evet(soru)
        i.politika = degistir
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("changed", json.dumps(s))
        self.assertFalse((self.works / ad / "run.json").exists())

    def test_one_open_question_per_work_and_cancel(self):
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = lambda soru: None                     # kullanıcı henüz yanıtlamadı
        ilk = i.gonder_ham("tools/call", {"name": "panel_start_review", "arguments": {"work": ad, "rubric": "general"}})
        i.bekle_soru(1)
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("already open", s)
        self.assertEqual(len(i.sorular), 1)
        # İstemci ilk çağrıyı iptal eder: soru kapanır, iş başlamaz, iptal edilen isteğe yanıt gelmez.
        i.girdi.put(json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": ilk}}))
        self.assertIsNone(i.yanit(ilk, timeout=1))
        for _x in range(50):
            if not i.sunucu._bekleyen:
                break
            time.sleep(0.05)
        self.assertEqual(i.sunucu._bekleyen, {})
        self.assertFalse((self.works / ad / "run.json").exists())

    def test_eof_closes_open_questions(self):
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = lambda soru: None
        kimlik = i.gonder_ham("tools/call", {"name": "panel_start_review", "arguments": {"work": ad, "rubric": "general"}})
        i.bekle_soru(1)
        i.girdi.put(None)
        i.t.join(10)
        self.assertFalse(i.t.is_alive())
        self.assertTrue(i.yanitlar[kimlik]["result"]["isError"])
        self.assertFalse((self.works / ad / "run.json").exists())

    def test_url_only_elicitation_is_not_a_form(self):
        i = self.istemci(yetenek={"elicitation": {"url": {}}})
        self.assertFalse(i.arac("panel_status")[1]["kullaniciya_sorabilir"])
        self.assertTrue(self.istemci(yetenek={"elicitation": {}}).arac("panel_status")[1]["kullaniciya_sorabilir"])

    def test_bad_response_envelope_is_ignored(self):
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = lambda soru: None
        kimlik = i.gonder_ham("tools/call", {"name": "panel_start_review", "arguments": {"work": ad, "rubric": "general"}})
        i.bekle_soru(1)
        sid = i.sorular[0]["id"]
        i.girdi.put(json.dumps({"id": sid, "result": {"action": "accept", "content": {"onay": True}}}))  # jsonrpc yok
        self.assertIsNone(i.yanit(kimlik, timeout=0.5))
        i.girdi.put(json.dumps({"jsonrpc": "2.0", "id": sid, "result": {"action": "decline"}}))
        self.assertTrue(i.yanit(kimlik)["result"]["isError"])
        self.assertFalse((self.works / ad / "run.json").exists())

    def test_instant_decline_is_reported_as_no_dialog(self):
        i = self.istemci()
        ad = self.yeni(i)
        with mock.patch.object(mcp_sunucu, "ANINDA", 5):
            hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("never shown", s)
        self.assertIn("do not retry", s)
        self.assertIn("do not start the web interface", s)
        self.assertEqual(self.acilan, [], "pencereyi bildiren istemcide tarayıcı açılmaz (program içinde kalınır)")
        kayitlar = [json.loads(x) for x in (self.works / ".mcp-gunluk.log").read_text().splitlines()]
        self.assertEqual([k["olay"] for k in kayitlar], ["baglanti", "soru"])
        self.assertEqual(kayitlar[0]["istemci"]["name"], "test")
        self.assertEqual(kayitlar[1]["eylem"], "decline")
        self.assertNotIn("Amac: cay", (self.works / ".mcp-gunluk.log").read_text(), "metin gunluge yazilmaz")

    def test_instant_cancel_does_not_open_the_browser(self):
        # Antigravity masaüstü pencereyi göstermeden "cancel" döndürür.
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = lambda soru: {"action": "cancel"}
        with mock.patch.object(mcp_sunucu, "ANINDA", 5):
            hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("never shown", s)
        self.assertEqual(self.acilan, [])
        self.assertFalse((self.works / ad / "run.json").exists(), "ajan karar veremez; hiçbir şey başlamaz")

    def test_without_elicitation_the_work_page_opens_in_the_browser(self):
        import urllib.request
        i = self.istemci(elicitation=False)
        ad = self.yeni(i)
        hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertFalse((self.works / ad / "run.json").exists())
        self.assertEqual(len(self.acilan), 1)
        adres = urllib.parse.urlsplit(self.acilan[0])
        parca = urllib.parse.parse_qs(adres.fragment)
        self.assertEqual(parca["git"], [f"/calisma/{urllib.parse.quote(ad, safe='')}"])
        belirtec = parca["t"][0]
        self.assertNotIn(belirtec, s, "oturum anahtarı ajana verilmez")
        self.assertIn(f"http://127.0.0.1:{adres.port}/", s)
        # Arayüz gerçekten çalışır ve aynı çalışmayı görür; anahtarsız istek reddedilir.
        istek = urllib.request.Request(f"http://127.0.0.1:{adres.port}/api/calisma/{ad}",
                                       headers={"X-Theaipanel-Belirtec": belirtec})
        with urllib.request.urlopen(istek, timeout=5) as y:
            self.assertEqual(y.status, 200)
        with self.assertRaises(urllib.error.HTTPError) as hata_:
            urllib.request.urlopen(f"http://127.0.0.1:{adres.port}/api/calisma/{ad}", timeout=5)
        self.assertEqual(hata_.exception.code, 403)
        # İkinci adımda aynı arayüz kullanılır (yeni sunucu açılmaz).
        i.arac("panel_start_review", work=ad, rubric="general")
        self.assertEqual(urllib.parse.urlsplit(self.acilan[1]).port, adres.port)

    def test_no_browser_tells_the_user_to_run_the_ui(self):
        i = self.istemci(elicitation=False)
        ad = self.yeni(i)
        with mock.patch.object(mcp_sunucu, "_tarayici_ac", lambda adres: False):
            hata, s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("ui` in their own terminal", s)
        self.assertIn("Do not run the command yourself", s)

    def test_unconfirmed_checkbox_is_not_consent(self):
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = hayir
        hata, _s = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertFalse((self.works / ad / "run.json").exists())

    def test_unknown_tool_and_method(self):
        i = self.istemci()
        hata, _s = i.arac("os_system", cmd="x")
        self.assertTrue(hata)
        self.assertEqual(i.cagir_ham("resources/list", {})["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
