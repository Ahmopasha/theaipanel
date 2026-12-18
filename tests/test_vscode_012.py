"""0.12.0 (VS Code Aşama 1): düzenleyici kipinde tarayıcı yok, tek tıklık onayın güvenli biçimi, sohbetler arası kapı
kilidi, VS Code MCP kaydı (integrate/uninstall), çift kayıt uyarısı, theaiworkers kurulum komutları ve
`ui --json-ready --parent-stdin`."""
from __future__ import annotations

import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from tests import test_mcp, test_workers
from theaipanel import entegre, kaldir, mcp_sunucu, vscode
from theaipanel.ui import sunucu as ui_sunucu

KOK = pathlib.Path(__file__).resolve().parents[1]


class _EvTaban(unittest.TestCase):
    """Geçici ev klasörü: VS Code profili ve COPILOT_HOME burada; kullanıcının gerçek dosyalarına dokunulmaz."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="vscode-012-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ev = self.tmp / "ev"
        self.ev.mkdir()
        self.copilot = self.ev / ".copilot"
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for ad in ("theaipanel", "theaiworkers"):
            (self.bin / ad).write_text("#!/bin/sh\n")
            (self.bin / ad).chmod(0o755)
        ortam = {"HOME": str(self.ev), "COPILOT_HOME": str(self.copilot), "PATH": str(self.bin),
                 "CODEX_HOME": str(self.ev / ".codex"), "KIMI_CODE_HOME": str(self.ev / ".kimi-code"),
                 "XDG_CONFIG_HOME": str(self.ev / ".config")}
        yama = mock.patch.dict(os.environ, ortam)
        yama.start()
        self.addCleanup(yama.stop)
        self.proje = self.tmp / "proje"
        self.proje.mkdir()
        eski = os.getcwd()
        os.chdir(self.proje)
        self.addCleanup(os.chdir, eski)

    def mcp_dosyasi(self) -> pathlib.Path:
        return self.copilot / "mcp-config.json"

    def eklenti_kur(self, ad: str, pazar: str = "ahmopasha"):
        (self.copilot / "installed-plugins" / pazar / ad).mkdir(parents=True)
        (self.copilot / "config.json").write_text(
            "// User settings belong in settings.json.\n// This file is managed automatically.\n"
            + json.dumps({"installedPlugins": [{"name": ad, "marketplace": pazar, "enabled": True,
                                                 "version": "0.12.0"}]}), encoding="utf-8")

    def profil_mcp(self, icerik: dict | str):
        if sys.platform == "darwin":
            kullanici = self.ev / "Library" / "Application Support" / "Code" / "User"
        else:
            kullanici = self.ev / ".config" / "Code" / "User"
        kullanici.mkdir(parents=True)
        (kullanici / "mcp.json").write_text(icerik if isinstance(icerik, str) else json.dumps(icerik), encoding="utf-8")


# --- düzenleyici kipi: tarayıcı yedeği kapalı --------------------------------------------------------------------

class _McpTaban(unittest.TestCase):
    """test_mcp.TestMcp'nin kurulumu ve yardımcıları (testleri miras alınmaz, iki kez koşmasın)."""
    setUp = test_mcp.TestMcp.setUp
    tearDown = test_mcp.TestMcp.tearDown
    _tarayici = test_mcp.TestMcp._tarayici
    istemci = test_mcp.TestMcp.istemci
    yeni = test_mcp.TestMcp.yeni


class TestDuzenleyiciKipi(_McpTaban):
    """Pencere gösterilemeyince VS Code'da (ve THEAIPANEL_TARAYICI_YOK=1 ile) tarayıcı açılmaz, adım durur."""

    def istemci_adli(self, ad: str, **k):
        i = test_mcp.Istemci.__new__(test_mcp.Istemci)
        # Istemci initialize'ı kendisi gönderir; adı değiştirmek için initialize'ı burada yeniden kurarız.
        import queue
        i.girdi, i.yanitlar, i.sorular = queue.Queue(), {}, []
        i.olay = threading.Condition()
        i.politika = lambda soru: {"action": "decline"}
        i.sunucu = mcp_sunucu.Sunucu(self.cfg, iter(i.girdi.get, None), test_mcp._Cikis(i), self.proje)
        i.t = threading.Thread(target=i.sunucu.calistir, daemon=True)
        i.t.start()
        i.sayac = 0
        i.cagir_ham("initialize", {"protocolVersion": "2025-11-25", "capabilities": k.get("yetenek", {}),
                                   "clientInfo": {"name": ad, "version": "1.151.0"}})
        self.addCleanup(i.kapat)
        return i

    def test_editor_names_are_recognised(self):
        for ad in ("vscode-agent-host", "Visual Studio Code", "Visual Studio Code - Insiders", "Code - OSS"):
            self.assertTrue(mcp_sunucu.duzenleyici_istemcisi_mi(ad), ad)
        for ad in ("claude-code", "codex-mcp-client", "antigravity", "kimi", "", None):
            self.assertFalse(mcp_sunucu.duzenleyici_istemcisi_mi(ad), ad)

    def test_vscode_without_dialog_stops_and_opens_no_browser(self):
        i = self.istemci_adli("vscode-agent-host")
        ad = self.yeni(i)
        hata, metin = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("no browser is opened", metin)
        self.assertEqual(self.acilan, [])
        self.assertIsNone(i.sunucu._ui)                     # web arayüzü de başlatılmadı
        self.assertFalse((self.works / ad / "run.json").exists())
        self.assertFalse(i.arac("panel_status")[1]["tarayici_yedegi"])

    def test_env_switch_disables_browser_for_any_client(self):
        with mock.patch.dict(os.environ, {mcp_sunucu.TARAYICI_YOK_ORTAMI: "1"}):
            i = self.istemci_adli("kimi")
            ad = self.yeni(i)
            hata, metin = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertEqual(self.acilan, [])

    def test_other_clients_keep_the_browser_page(self):
        i = self.istemci_adli("kimi")
        ad = self.yeni(i)
        hata, _metin = i.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertEqual(len(self.acilan), 1)

    def test_vscode_decline_cancel_and_error_stop_without_browser(self):
        yanitlar = [{"action": "decline"}, {"action": "cancel"}, None]
        for yanit in yanitlar:
            i = self.istemci_adli("vscode-agent-host", yetenek={"elicitation": {"form": {}}})
            ad = self.yeni(i)
            if yanit is None:                                  # istemci formu gösteremedi: hata yanıtı
                i.politika = lambda soru: None
                kimlik = i.gonder_ham("tools/call", {"name": "panel_start_review",
                                                     "arguments": {"work": ad, "rubric": "general"}})
                i.bekle_soru(1)
                i.girdi.put(json.dumps({"jsonrpc": "2.0", "id": i.sorular[0]["id"],
                                        "error": {"code": -32603, "message": "form gösterilemedi"}}))
                self.assertTrue(i.yanit(kimlik)["result"]["isError"])
            else:
                i.politika = lambda soru, y=yanit: y
                self.assertTrue(i.arac("panel_start_review", work=ad, rubric="general")[0])
            self.assertFalse((self.works / ad / "run.json").exists())
        self.assertEqual(self.acilan, [])

    # --- tek tıklık onay --------------------------------------------------------------------------------------------

    def test_confirmation_is_a_named_choice_not_yes_no(self):
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = lambda soru: {"action": "decline"}
        i.arac("panel_start_review", work=ad, rubric="general")
        sema = i.sorular[-1]["params"]["requestedSchema"]
        alan = sema["properties"]["onay"]
        self.assertEqual(alan["type"], "string")
        self.assertEqual(alan["enum"][0], "Vazgeç")
        self.assertEqual(alan["enum"][1], "Gönder ve başlat")
        self.assertNotIn("default", alan)                      # ön seçim yok
        self.assertEqual(sema["required"], ["onay"])

    def test_only_the_exact_action_label_confirms(self):
        for icerik in ({"onay": True}, {"onay": "true"}, {"onay": "Vazgeç"}, {}, {"onay": "Gönder"},
                       {"onay": "The user is not available to answer your question."}):
            i = self.istemci()
            ad = self.yeni(i)
            i.politika = lambda soru, c=icerik: {"action": "accept", "content": c}
            hata, _m = i.arac("panel_start_review", work=ad, rubric="general")
            self.assertTrue(hata, icerik)
            self.assertFalse((self.works / ad / "run.json").exists(), icerik)
        i = self.istemci()
        ad = self.yeni(i)
        i.politika = test_mcp.evet
        self.assertFalse(i.arac("panel_start_review", work=ad, rubric="general")[0])

    # --- sohbetler arası kapı kilidi ---------------------------------------------------------------------------------

    def test_two_chats_cannot_open_a_question_for_the_same_work(self):
        birinci = self.istemci()
        ad = self.yeni(birinci)
        ikinci = self.istemci()                                # ayrı sunucu = ayrı VS Code sohbeti
        birinci.politika = lambda soru: None                   # soru açık kalır
        kimlik = birinci.gonder_ham("tools/call", {"name": "panel_start_review",
                                                   "arguments": {"work": ad, "rubric": "general"}})
        birinci.bekle_soru(1)
        self.assertTrue((self.works / ad / mcp_sunucu.KAPI_DOSYASI).exists())
        hata, metin = ikinci.arac("panel_start_review", work=ad, rubric="general")
        self.assertTrue(hata)
        self.assertIn("another chat", metin)
        self.assertEqual(len(ikinci.sorular), 0)
        birinci.girdi.put(json.dumps({"jsonrpc": "2.0", "id": birinci.sorular[0]["id"],
                                      "result": {"action": "decline"}}))
        self.assertTrue(birinci.yanit(kimlik)["result"]["isError"])
        ikinci.politika = lambda soru: {"action": "decline"}
        ikinci.arac("panel_start_review", work=ad, rubric="general")
        self.assertEqual(len(ikinci.sorular), 1)               # kilit bırakıldı: soru gösterildi


# --- VS Code MCP kaydı -------------------------------------------------------------------------------------------

class TestVsCodeKaydi(_EvTaban):
    def kaydet(self, ad="theaipanel", force=False, goster=False):
        return vscode.mcp_kaydet(ad, str(self.bin / ad), force=force, goster=goster,
                                 yedekle=entegre.yedekle, yaz=entegre._yaz_atomik)

    def test_register_keeps_other_servers_backs_up_and_is_idempotent(self):
        self.copilot.mkdir()
        self.mcp_dosyasi().write_text(json.dumps({"mcpServers": {"baska": {"command": "x"}}, "ek": 1}))
        ok, notlar = self.kaydet()
        self.assertTrue(ok, notlar)
        veri = json.loads(self.mcp_dosyasi().read_text())
        self.assertEqual(veri["mcpServers"]["baska"], {"command": "x"})
        self.assertEqual(veri["ek"], 1)
        self.assertEqual(veri["mcpServers"]["theaipanel"],
                         {"type": "stdio", "command": str(self.bin / "theaipanel"), "args": ["mcp"], "tools": ["*"]})
        yedekler = list(self.copilot.glob("mcp-config.json.theaipanel-*.bak"))
        self.assertEqual(len(yedekler), 1)
        once = self.mcp_dosyasi().read_bytes()
        ok, notlar = self.kaydet()
        self.assertTrue(ok)
        self.assertIn("zaten kayıtlı", notlar[0])
        self.assertEqual(self.mcp_dosyasi().read_bytes(), once)
        self.assertEqual(len(list(self.copilot.glob("*.bak"))), 1)

    def test_new_file_is_created_without_backup(self):
        ok, _n = self.kaydet("theaiworkers")
        self.assertTrue(ok)
        self.assertIn("theaiworkers", json.loads(self.mcp_dosyasi().read_text())["mcpServers"])
        self.assertEqual(list(self.copilot.glob("*.bak")), [])

    def test_broken_or_commented_json_is_left_alone(self):
        self.copilot.mkdir()
        for metin in ('{"mcpServers": {', '// yorum\n{"mcpServers": {}}\n', "[1, 2]"):
            self.mcp_dosyasi().write_text(metin)
            ok, notlar = self.kaydet()
            self.assertFalse(ok, metin)
            self.assertEqual(self.mcp_dosyasi().read_text(), metin)
        self.assertEqual(list(self.copilot.glob("*.bak")), [])

    def test_symlink_is_left_alone(self):
        self.copilot.mkdir()
        hedef = self.tmp / "baska.json"
        hedef.write_text("{}")
        self.mcp_dosyasi().symlink_to(hedef)
        ok, _n = self.kaydet()
        self.assertFalse(ok)
        self.assertEqual(hedef.read_text(), "{}")

    def test_installed_plugin_prevents_a_second_registration(self):
        self.eklenti_kur("theaipanel")
        ok, notlar = self.kaydet()
        self.assertTrue(ok)
        self.assertIn("eklenti zaten kurulu", notlar[0])
        self.assertFalse(self.mcp_dosyasi().exists())
        ok, _n = self.kaydet(force=True)
        self.assertTrue(self.mcp_dosyasi().exists())

    def test_remove_drops_only_its_own_key(self):
        self.copilot.mkdir()
        self.mcp_dosyasi().write_text(json.dumps({"mcpServers": {"baska": {"command": "x"},
                                                                  "theaipanel": {"command": "y"},
                                                                  "theaiworkers": {"command": "z"}}}))
        vscode.mcp_kaldir("theaiworkers", yedekle=entegre.yedekle, yaz=entegre._yaz_atomik)
        self.assertEqual(sorted(json.loads(self.mcp_dosyasi().read_text())["mcpServers"]), ["baska", "theaipanel"])
        self.assertIn("kayıt yok", vscode.mcp_kaldir("theaiworkers", yedekle=entegre.yedekle, yaz=entegre._yaz_atomik))

    def test_dry_run_writes_nothing(self):
        ok, notlar = self.kaydet(goster=True)
        self.assertTrue(ok)
        self.assertIn("mcpServers.theaipanel", notlar[0])
        self.assertFalse(self.copilot.exists())


class TestCiftKayit(_EvTaban):
    def test_plugin_alone_is_fine(self):
        self.eklenti_kur("theaipanel")
        self.assertEqual(vscode.cift_kayit_uyarilari("theaipanel"), [])
        self.assertEqual(vscode.eklenti_kurulumlari("theaipanel")[0]["surum"], "0.12.0")

    def test_plugin_and_manual_entry_with_another_name_warns(self):
        self.eklenti_kur("theaipanel")
        self.copilot.joinpath("mcp-config.json").write_text(json.dumps({"mcpServers": {
            "theaipanel-dogrudan": {"type": "stdio", "command": "/x/.local/bin/theaipanel", "args": ["mcp"]}}}))
        uyarilar = vscode.cift_kayit_uyarilari("theaipanel")
        self.assertEqual(len(uyarilar), 1)
        self.assertIn("birden çok adla", uyarilar[0])
        self.assertIn("theaipanel-dogrudan", uyarilar[0])
        self.assertEqual(vscode.cift_kayit_uyarilari("theaiworkers"), [])       # öteki ürün etkilenmez

    def test_plugin_and_same_name_entry_is_a_softer_warning(self):
        self.eklenti_kur("theaiworkers")
        self.copilot.joinpath("mcp-config.json").write_text(json.dumps({"mcpServers": {
            "theaiworkers": {"command": "theaiworkers", "args": ["mcp"]}}}))
        uyarilar = vscode.cift_kayit_uyarilari("theaiworkers")
        self.assertIn("hem eklentiyle hem elle", uyarilar[0])

    def test_profile_and_workspace_files_are_read_with_comments(self):
        self.profil_mcp('{\n  // elle eklendi\n  "servers": {"panel": {"command": "theaipanel", "args": ["mcp"]},},\n}')
        (self.proje / ".vscode").mkdir()
        (self.proje / ".vscode" / "mcp.json").write_text(json.dumps({"servers": {
            "panel2": {"command": "/opt/theaipanel-mcp.sh"}}}))
        kayitlar = vscode.kayitlar("theaipanel")
        self.assertEqual(sorted((k["kaynak"], k["anahtar"]) for k in kayitlar),
                         [("calisma_alani", "panel2"), ("profil", "panel")])
        self.assertIn("birden çok adla", vscode.cift_kayit_uyarilari("theaipanel")[0])

    def test_unreadable_file_is_reported_not_fatal(self):
        self.profil_mcp('{"servers": ')
        uyarilar = vscode.cift_kayit_uyarilari("theaipanel")
        self.assertTrue(any("okunamadı" in u for u in uyarilar))

    def test_doctor_json_has_the_vscode_section(self):
        from theaipanel.doctor import run_doctor
        self.eklenti_kur("theaipanel")
        self.copilot.joinpath("mcp-config.json").write_text(json.dumps({"mcpServers": {
            "baska-ad": {"command": "theaipanel", "args": ["mcp"]}}}))
        cikti = io.StringIO()
        with redirect_stdout(cikti):
            run_doctor({}, as_json=True)
        rapor = json.loads(cikti.getvalue())
        self.assertEqual(rapor["vscode"]["eklenti"][0]["pazar"], "ahmopasha")
        self.assertTrue(any("birden çok adla" in u for u in rapor["uyarilar"]))


# --- integrate / uninstall: VS Code hedefi ve kardeş ürün ------------------------------------------------------------

class TestEntegreVsCode(_EvTaban):
    def setUp(self):
        super().setUp()
        (self.ev / "Library" / "Application Support" / "Code" / "User").mkdir(parents=True)   # VS Code açılmış
        (self.ev / ".config" / "Code" / "User").mkdir(parents=True)

    def test_vscode_is_listed_and_gets_mcp_only(self):
        from theaiworkers import cli as wcli
        self.assertIn("vscode", entegre.TUM_ARACLAR)
        satirlar: list[str] = []
        with mock.patch.object(sys, "argv", [str(self.bin / "theaiworkers")]):
            kod = entegre.calistir({}, ["vscode"], out=satirlar.append, urun=wcli.URUN)
        self.assertEqual(kod, 0, satirlar)
        metin = "\n".join(satirlar)
        self.assertIn("VS Code'a yazılmaz", metin)
        self.assertEqual(list(json.loads(self.mcp_dosyasi().read_text())["mcpServers"]), ["theaiworkers"])
        self.assertFalse((self.ev / ".claude").exists())       # başka araca dokunulmadı

    def test_workers_and_panel_entries_live_side_by_side_and_uninstall_separately(self):
        from theaiworkers import cli as wcli
        with mock.patch.object(sys, "argv", [str(self.bin / "theaiworkers")]):
            entegre.calistir({}, ["vscode"], out=lambda *a: None, urun=wcli.URUN)
        with mock.patch.object(sys, "argv", [str(self.bin / "theaipanel")]):
            entegre.calistir({}, ["vscode"], out=lambda *a: None)
        self.assertEqual(sorted(json.loads(self.mcp_dosyasi().read_text())["mcpServers"]),
                         ["theaipanel", "theaiworkers"])
        satirlar: list[str] = []
        kod = kaldir.entegrasyonu_kaldir({}, wcli.URUN, evet=True, araclar=["vscode"], out=satirlar.append)
        self.assertEqual(kod, 0, satirlar)
        self.assertEqual(list(json.loads(self.mcp_dosyasi().read_text())["mcpServers"]), ["theaipanel"])
        self.assertIn("theaiworkers-", "\n".join(satirlar))     # yedek özeti ürünün kendi önekiyle

    def test_workers_skill_goes_to_its_own_folder(self):
        from theaiworkers import cli as wcli
        (self.ev / ".claude").mkdir()
        claude = self.bin / "claude"
        claude.write_text("#!/bin/sh\nexit 1\n")
        claude.chmod(0o755)
        with mock.patch.object(sys, "argv", [str(self.bin / "theaiworkers")]):
            entegre.calistir({}, ["claude"], mcp=False, out=lambda *a: None, urun=wcli.URUN)
        yazilan = self.ev / ".claude" / "skills" / "theaiworkers" / "SKILL.md"
        self.assertEqual(yazilan.read_text(encoding="utf-8"),
                         (KOK / "plugin-workers" / "skills" / "theaiworkers" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertFalse((self.ev / ".claude" / "skills" / "theaipanel").exists())
        self.assertTrue(kaldir.entegrasyon_durumu({}, wcli.URUN)["araclar"]["claude"]["beceri"])
        self.assertFalse(kaldir.entegrasyon_durumu({})["araclar"]["claude"]["beceri"])


class TestWorkersKomutlari(_EvTaban):
    def calistir(self, *argv, girdi=None):
        from theaiworkers import cli as wcli
        cikti, hata = io.StringIO(), io.StringIO()
        with redirect_stdout(cikti), redirect_stderr(hata), \
                mock.patch.object(sys, "argv", [str(self.bin / "theaiworkers")]):
            kod = wcli.main(list(argv), **({"girdi": girdi} if girdi else {}))
        return kod, cikti.getvalue(), hata.getvalue()

    def test_integrate_dry_run_and_bad_tool(self):
        kod, cikti, _h = self.calistir("integrate", "--tools", "vscode", "--dry-run")
        self.assertEqual(kod, 0)
        self.assertIn("mcpServers.theaiworkers", cikti)
        self.assertFalse(self.mcp_dosyasi().exists())
        kod, _c, hata = self.calistir("integrate", "--tools", "vscod")
        self.assertEqual(kod, 2)
        self.assertIn("Geçersiz araç", hata)

    def test_integrate_asks_and_cancel_changes_nothing(self):
        (self.ev / ".config" / "Code" / "User").mkdir(parents=True)
        (self.ev / "Library" / "Application Support" / "Code" / "User").mkdir(parents=True)
        yanitlar = iter([""])
        kod, cikti, _h = self.calistir("integrate", girdi=lambda istem: next(yanitlar))
        self.assertEqual(kod, 0)
        self.assertIn("VS Code", cikti)
        self.assertIn("Vazgeçildi", cikti)
        self.assertFalse(self.mcp_dosyasi().exists())

    def test_uninstall_needs_yes_without_a_terminal(self):
        with mock.patch.object(sys.stdin, "isatty", return_value=False):
            kod, cikti, _h = self.calistir("uninstall")
        self.assertEqual(kod, 2)
        self.assertIn("--yes", cikti)

    def test_doctor_json(self):
        kod, cikti, _h = self.calistir("doctor", "--json")
        rapor = json.loads(cikti)
        for alan in ("surum", "panel_surumu", "cekirdek", "isci_araclari", "entegrasyon", "vscode", "engeller"):
            self.assertIn(alan, rapor)
        self.assertEqual(kod, 1 if rapor["engeller"] else 0)
        self.assertFalse(any(v["kurulu"] for k, v in rapor["isci_araclari"].items() if k != "ollama"))  # PATH boş
        self.assertIn("vscode", rapor["entegrasyon"])


class TestPaketleme(unittest.TestCase):
    def test_workers_skill_in_package_matches_plugin(self):
        self.assertEqual((KOK / "workers" / "src" / "theaiworkers" / "veri" / "SKILL.md").read_text(encoding="utf-8"),
                         (KOK / "plugin-workers" / "skills" / "theaiworkers" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn('theaiworkers = ["veri/*"]', (KOK / "workers" / "pyproject.toml").read_text(encoding="utf-8"))

    def test_workers_requires_the_panel_that_has_the_setup_helpers(self):
        from theaipanel import __version__ as panel
        from theaiworkers import __version__ as workers
        self.assertIn('"theaipanel>=0.12.2,<1"', (KOK / "workers" / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(panel, "0.12.3.1")
        self.assertEqual(workers, "0.1.4")


# --- ui --json-ready / --parent-stdin -----------------------------------------------------------------------------

class TestUiMakineKipi(unittest.TestCase):
    def test_ready_line_and_parent_stdin_shutdown(self):
        okuma, yazma = os.pipe()
        ebeveyn = os.fdopen(okuma, "rb")
        boru = os.fdopen(yazma, "wb")
        hazir = io.StringIO()
        insan: list[str] = []
        sonuc: list[int] = []
        t = threading.Thread(target=lambda: sonuc.append(ui_sunucu.calistir(
            {}, json_hazir=True, ebeveyn_stdin=True, out=insan.append, hazir_cikis=hazir, ebeveyn_girdisi=ebeveyn)),
            daemon=True)
        t.start()
        for _x in range(100):
            if hazir.getvalue():
                break
            time.sleep(0.05)
        satir = json.loads(hazir.getvalue().strip())
        self.assertEqual(satir["ready"], True)
        self.assertEqual(satir["product"], "theaipanel")
        self.assertEqual(satir["token_header"], ui_sunucu.BELIRTEC_BASLIGI)
        istek = urllib.request.Request(f"{satir['url']}api/durum", headers={satir["token_header"]: satir["token"]})
        with urllib.request.urlopen(istek, timeout=5) as y:
            self.assertEqual(y.status, 200)
        self.assertFalse(any(satir["token"] in s for s in insan))   # anahtar insan metnine (stderr) düşmez
        boru.close()                                                 # başlatan program kapandı
        t.join(10)
        self.assertFalse(t.is_alive())
        self.assertEqual(sonuc, [0])
        ebeveyn.close()

    def test_cli_has_the_options(self):
        from theaipanel import cli
        yardim = next(a for a in cli._ayristirici()._actions if hasattr(a, "choices") and isinstance(a.choices, dict) and "ui" in a.choices).choices["ui"].format_help()
        self.assertIn("--json-ready", yardim)
        self.assertIn("--parent-stdin", yardim)




class TestWorkersDuzenleyici(test_workers._Taban):
    def _sunucu(self, istemci: str, elicitation: bool):
        from theaiworkers import mcp
        s = mcp.Sunucu(self.cfg, iter(()), io.BytesIO(), self.kok)
        s.elicitation, s.istemci_adi = elicitation, istemci
        return s

    def test_vscode_without_dialog_queues_nothing_and_opens_no_page(self):
        from theaiworkers import onay_sayfasi
        s = self._sunucu("vscode-agent-host", False)
        ad = self.gorev_ac()
        with mock.patch.object(onay_sayfasi, "tarayici_ac") as ac, mock.patch.object(onay_sayfasi, "kur") as kur:
            r = s.arac("workers_approve", {"task": ad})
        self.assertTrue(r["isError"])
        self.assertIn("no browser is opened", r["content"][0]["text"])
        ac.assert_not_called()
        kur.assert_not_called()
        self.assertIsNone(s.bekleyen.al(ad))
        from theaiworkers import hizmet
        self.assertFalse(hizmet.durum(self.cfg, ad)["plan_onayli"])

    def test_workers_confirmation_is_a_named_choice(self):
        s = self._sunucu("vscode-agent-host", True)
        ad = self.gorev_ac()
        sorulan = []

        def istek(yontem, p, sure=0):
            sorulan.append(p)
            return {"action": "accept", "content": {"onay": True}}      # eski biçimli "evet": onay sayılmaz
        with mock.patch.object(s, "istek", side_effect=istek):
            r = s.arac("workers_approve", {"task": ad})
        self.assertTrue(r["isError"])
        alan = sorulan[0]["requestedSchema"]["properties"]["onay"]
        self.assertEqual(alan["enum"], ["Vazgeç", "Ekip planını onayla"])
        with mock.patch.object(s, "istek", return_value={"action": "accept", "content": {"onay": "Ekip planını onayla"}}):
            self.assertFalse(s.arac("workers_approve", {"task": ad}).get("isError"))

    def test_question_is_a_code_block_for_editors_only(self):
        # VS Code soruyu Markdown olarak işler: yamanın "- eski" / "+ yeni" satırları madde imine dönüşüp işaretini
        # yitiriyordu. Düzenleyicide soru kod bloğuna alınır; öteki istemcilerde metin olduğu gibi kalır.
        ad = self.gorev_ac()
        for istemci, blok in (("vscode-agent-host", True), ("Visual Studio Code", True), ("claude-code", False)):
            s = self._sunucu(istemci, True)
            sorulan = []
            with mock.patch.object(s, "istek", side_effect=lambda y, p, sure=0: sorulan.append(p) or {"action": "decline"}):
                s.arac("workers_approve", {"task": ad})
            mesaj = sorulan[0]["message"]
            self.assertEqual(mesaj.startswith("```text\n") and mesaj.endswith("\n```"), blok, istemci)
        metin = "- return x - y\n+ return x + y\n```py\nx\n```\n[tıkla](http://x)"
        sarili = mcp_sunucu.duz_metin(metin)
        self.assertTrue(sarili.startswith("````text\n") and sarili.endswith("\n````"))
        self.assertIn(metin, sarili)

    def test_gate1_screen_is_in_the_users_language(self):
        # Plan ajan dilinde (İngilizce) kaydedilse de Kapı 1 kartındaki uyarılar kullanıcının dilinde gösterilir.
        from theaipanel import dil
        from theaiworkers import hizmet
        v = hizmet.yeni(self.cfg, "dil", "Toplama hatası", "topla çıkarıyor", str(self.kok), ["src/a.py"])
        with dil.ajan_icin():
            hizmet.plan_kaydet(self.cfg, v["ad"], test_workers._plan())
        s = self._sunucu("vscode-agent-host", True)
        sorulan = []
        with mock.patch.object(s, "istek", side_effect=lambda y, p, sure=0: sorulan.append(p) or {"action": "decline"}):
            s.arac("workers_approve", {"task": v["ad"]})
        mesaj = sorulan[0]["message"]
        self.assertIn("Danışman işçilerle aynı sağlayıcıdan", mesaj)
        self.assertNotIn("same provider", mesaj)

    def test_gate_lock_is_shared_between_two_chats(self):
        a, b = self._sunucu("vscode-agent-host", True), self._sunucu("vscode-agent-host", True)
        ad = self.gorev_ac()
        with a.kapi(ad):
            with self.assertRaises(mcp_sunucu.Onaysiz):
                with b.kapi(ad):
                    pass
        with b.kapi(ad):
            pass


class TestProjeKoku(_McpTaban):
    """VS Code'un Local kipi sunucuyu ev klasöründe başlatır; sunucu proje klasörünü istemciden sorar (MCP roots)."""

    def _istemci(self, kok, kokler, yetenek=True):
        yet = {"elicitation": {"form": {}}}
        if yetenek:
            yet["roots"] = {"listChanged": True}
        i = test_mcp.Istemci(self.cfg, kok, yetenek=yet)
        self.addCleanup(i.kapat)
        i.politika = lambda soru: {"roots": kokler} if soru["method"] == "roots/list" else {"action": "decline"}
        return i

    def _ev(self):
        ev = pathlib.Path(tempfile.mkdtemp(prefix="ev-"))
        self.addCleanup(shutil.rmtree, ev, True)
        return ev

    def test_server_started_outside_the_project_uses_the_clients_root(self):
        i = self._istemci(self._ev(), [{"uri": self.proje.as_uri(), "name": "proje"}])
        ad = self.yeni(i)                                   # taslak.md proje klasöründen okunur
        self.assertTrue(ad)
        self.assertEqual(i.sunucu.kok, self.proje.resolve())
        self.assertEqual(sum(1 for q in i.sorular if q["method"] == "roots/list"), 1)   # bir kez sorulur

    def test_server_inside_a_root_stays_where_it_is(self):
        alt = self.proje / "alt"
        alt.mkdir()
        i = self._istemci(alt, [{"uri": self.proje.as_uri()}])
        i.arac("panel_status")
        self.assertEqual(i.sunucu.kok, alt.resolve())

    def test_without_roots_support_nothing_is_asked(self):
        ev = self._ev()
        i = self._istemci(ev, [{"uri": self.proje.as_uri()}], yetenek=False)
        i.arac("panel_status")
        self.assertEqual(i.sunucu.kok, ev.resolve())
        self.assertFalse([q for q in i.sorular if q["method"] == "roots/list"])

    def test_root_selection_accepts_only_existing_local_folders(self):
        ev = self._ev()
        secim = mcp_sunucu.kok_secimi
        self.assertIsNone(secim(ev, [{"uri": "https://example.com/x"}, {"uri": "file://uzak/x"}, {"x": 1}, "y"]))
        self.assertIsNone(secim(ev, [{"uri": (ev / "yok").as_uri()}]))
        self.assertIsNone(secim(ev, None))
        bosluklu = ev / "a b"
        bosluklu.mkdir()
        self.assertEqual(secim(ev / "z", [{"uri": bosluklu.as_uri()}]), bosluklu.resolve())

    def test_workers_finds_the_repository_through_the_root(self):
        from theaiworkers import mcp
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="workers-kok-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        depo = test_workers._depo(tmp / "depo")
        cfg = {"workers": {"dir": str(tmp / "gorevler")}, "bins": {}, "isolation_root": str(tmp / "yalitim")}
        s = mcp.Sunucu(cfg, iter(()), io.BytesIO(), self._ev())
        s.kok_destegi = True
        with mock.patch.object(s, "istek", return_value={"roots": [{"uri": depo.as_uri()}]}):
            r = s.arac("workers_new", {"name": "kok", "title": "t", "files": ["src/a.py"]})
        self.assertFalse(r.get("isError"), r)
        self.assertEqual(s.kok, depo.resolve())


if __name__ == "__main__":
    unittest.main()
