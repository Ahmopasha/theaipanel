"""theaipanel entegre: beceri dosyaları ve MCP kayıtları (sahte araç ikilileri, geçici ev klasörü)."""
import io
import json
import os
import pathlib
import shutil
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import entegre

ARAC = """#!/bin/sh
echo "$0 $*" >> "{gunluk}"
case "$*" in
  "mcp get theaipanel") [ -f "{durum}" ] && exit 0 || exit 1 ;;
  "mcp list") [ -f "{durum}" ] && echo "theaipanel  stdio" ; exit 0 ;;
  mcp\\ add*) [ -f "{hata}" ] && exit 3 ; : > "{durum}" ; {codex_yaz} exit 0 ;;
  mcp\\ remove*) mv "{durum}" "{durum}.silindi" 2>/dev/null ; : > "$HOME/.claude.json" ; exit 0 ;;
esac
exit 0
"""


@unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
class TestEntegre(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-entegre-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ev = self.tmp / "ev"
        (self.ev / ".codex").mkdir(parents=True)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.gunluk = self.tmp / "cagrilar.log"
        for ad in ("claude", "codex", "agy"):
            codex_yaz = (f'printf "[mcp_servers.theaipanel]\\ncommand = \\"x\\"\\n\\n[baska]\\na = 1\\n" > '
                         f'"{self.ev}/.codex/config.toml" ;') if ad == "codex" else ""
            yol = self.bin / ad
            yol.write_text(ARAC.format(gunluk=self.gunluk, durum=self.tmp / f"{ad}.kayitli", codex_yaz=codex_yaz,
                                       hata=self.tmp / "hata"))
            yol.chmod(yol.stat().st_mode | stat.S_IEXEC)
        (self.bin / "kimi").write_text("#!/bin/sh\nexit 0\n")
        (self.bin / "kimi").chmod(0o755)
        panel = self.bin / "theaipanel"
        panel.write_text("#!/bin/sh\n")
        panel.chmod(0o755)
        ortam = {"HOME": str(self.ev), "PATH": str(self.bin), "CODEX_HOME": str(self.ev / ".codex"),
                 "KIMI_CODE_HOME": str(self.ev / ".kimi-code")}
        for y in (mock.patch.dict(os.environ, ortam), mock.patch.object(sys, "argv", [str(panel)])):
            y.start()
            self.addCleanup(y.stop)

    def sor(self, *yanitlar):
        girdiler, satirlar = iter(yanitlar), []
        secilen = entegre.secimi_sor({}, girdi=lambda istem: next(girdiler), out=satirlar.append)
        return secilen, "\n".join(satirlar)

    def test_integrate_lists_found_tools_and_installs_only_what_the_user_picks(self):
        (self.bin / "agy").unlink()                       # kurulu olmayan araç listede yok
        secilen, metin = self.sor("1,3", "e")
        self.assertEqual(secilen, ["claude", "kimi"])
        self.assertIn("1. Claude Code", metin)
        self.assertIn("3. Kimi Code", metin)
        self.assertIn("Kurulu değil, listede yok: Antigravity", metin)
        self.assertEqual(self.sor("hepsi", "evet")[0], ["claude", "codex", "kimi"])

    def test_integrate_writes_nothing_without_confirmation(self):
        for yanitlar in (("",), ("1", ""), ("1", "h"), ("9",), ("bir",)):
            secilen, metin = self.sor(*yanitlar)
            self.assertIsNone(secilen, yanitlar)
            self.assertRegex(metin, "yazılmadı|değiştirilmedi")
        self.assertFalse(self.gunluk.exists(), "hiçbir araç çağrılmadı")

    def test_integrate_question_says_how_to_cancel(self):
        istemler = []
        entegre.secimi_sor({}, girdi=lambda istem: istemler.append(istem) or "", out=lambda *_: None)
        self.assertTrue(istemler[0].startswith("Hangilerine kurulsun? Numaraları virgülle yazın (ör. 1,3)"), istemler)
        self.assertTrue(istemler[0].endswith("Vazgeçmek için yalnızca Enter'a basın: "), istemler)
        self.assertFalse((self.ev / ".claude" / "skills").exists())

    def test_cli_integrate_without_tools_refuses_when_it_cannot_ask(self):
        from theaipanel import cli
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(sys.stdin, "isatty", return_value=False):
            kod = cli.main(["integrate"])
        self.assertEqual(kod, 2)
        self.assertIn("--tools ile seçin", out.getvalue())
        self.assertFalse(self.gunluk.exists())

    def calistir(self, araclar=None, **k):
        out = io.StringIO()
        with redirect_stdout(out):
            kod = entegre.calistir({}, araclar, out=print, **k)
        return kod, out.getvalue()

    def test_dry_run_changes_nothing(self):
        kod, cikti = self.calistir(goster=True)
        self.assertEqual(kod, 0)
        self.assertIn("claude mcp add --scope user theaipanel --", cikti)
        self.assertFalse(self.gunluk.exists())
        self.assertFalse((self.ev / ".claude").exists())
        self.assertFalse((self.ev / ".kimi-code").exists())

    def test_installs_skills_and_mcp_for_all_four(self):
        kod, cikti = self.calistir()
        self.assertEqual(kod, 0, cikti)
        beceri = (entegre.config.DATA_DIR / "beceri" / "SKILL.md").read_text(encoding="utf-8")
        for yol in (".claude/skills", ".codex/skills", ".gemini/config/skills", ".kimi-code/skills"):
            self.assertEqual((self.ev / yol / "theaipanel" / "SKILL.md").read_text(encoding="utf-8"), beceri)
        cagrilar = self.gunluk.read_text()
        panel = str((self.bin / "theaipanel").resolve())
        self.assertIn(f"mcp add --scope user theaipanel -- {panel} mcp", cagrilar)
        self.assertIn(f"mcp add theaipanel -- {panel} mcp", cagrilar)
        self.assertIn(f"mcp add theaipanel {panel} mcp", cagrilar)
        kimi = json.loads((self.ev / ".kimi-code" / "mcp.json").read_text())
        self.assertEqual(kimi["mcpServers"]["theaipanel"]["args"], ["mcp"])
        codex = (self.ev / ".codex" / "config.toml").read_text()
        self.assertIn("[mcp_servers.theaipanel]\ntool_timeout_sec = 900\n", codex)
        self.assertIn("[baska]\na = 1", codex, "oteki tablolar korunur")
        self.assertIn("Kimi Code cannot ask", cikti.replace("Kimi Code kullanıcıya", "Kimi Code cannot ask"))

    def test_old_shared_copy_moves_to_each_tools_own_folder(self):
        beceri = (entegre.config.DATA_DIR / "beceri" / "SKILL.md").read_text(encoding="utf-8")
        eski = self.ev / ".agents" / "skills" / "theaipanel"
        eski.mkdir(parents=True)
        (eski / "SKILL.md").write_text(beceri)
        (self.ev / ".agents" / "skills" / "baska-beceri").mkdir()           # başkasınınkine dokunulmaz
        kod, cikti = self.calistir(["codex"])
        self.assertEqual(kod, 0, cikti)
        self.assertIn("Eski ortak beceri kopyası bulundu", cikti)
        self.assertFalse(eski.exists(), "eski ortak kopya Çöp Sepeti'ne taşındı")
        self.assertTrue((self.ev / ".agents" / "skills" / "baska-beceri").is_dir())
        self.assertEqual((self.ev / ".codex/skills/theaipanel/SKILL.md").read_text(encoding="utf-8"), beceri)
        # Kimi kurulu (kimi komutu var): beceriyi eski kopyadan görüyordu, kendi kopyası yazıldı.
        self.assertEqual((self.ev / ".kimi-code/skills/theaipanel/SKILL.md").read_text(encoding="utf-8"), beceri)

    def test_two_tools_pointing_to_one_folder_get_no_skill(self):
        with mock.patch.dict(os.environ, {"KIMI_CODE_HOME": str(self.ev / ".codex")}):
            kod, cikti = self.calistir(["codex", "kimi"], mcp=False)
        self.assertEqual(kod, 1)
        self.assertIn("Kural: her ajan aracının beceri klasörü ayrı olmalı", cikti)
        self.assertFalse((self.ev / ".codex/skills/theaipanel").exists())

    def test_second_run_keeps_existing_and_kimi_file_is_merged(self):
        (self.ev / ".kimi-code").mkdir()
        (self.ev / ".kimi-code" / "mcp.json").write_text('{"mcpServers": {"baska": {"command": "x"}}}')
        self.assertEqual(self.calistir()[0], 0)
        self.gunluk.unlink()
        kod, cikti = self.calistir()
        self.assertEqual(kod, 0)
        self.assertNotIn("mcp add", self.gunluk.read_text(), "kayitli olan yeniden eklenmez")
        kimi = json.loads((self.ev / ".kimi-code" / "mcp.json").read_text())
        self.assertEqual(set(kimi["mcpServers"]), {"baska", "theaipanel"})
        self.assertEqual(len(list((self.ev / ".kimi-code").glob("mcp.json.theaipanel-*.bak"))), 1)
        self.assertEqual((self.ev / ".codex" / "config.toml").read_text().count("tool_timeout_sec"), 1)

    def test_different_skill_needs_force(self):
        hedef = self.ev / ".claude" / "skills" / "theaipanel" / "SKILL.md"
        hedef.parent.mkdir(parents=True)
        hedef.write_text("kendi\n")
        kod, _c = self.calistir(["claude"], mcp=False)
        self.assertEqual(kod, 1)
        self.assertEqual(hedef.read_text(), "kendi\n")
        self.assertEqual(self.calistir(["claude"], mcp=False, force=True)[0], 0)
        self.assertNotEqual(hedef.read_text(), "kendi\n")

    def test_failed_force_renewal_restores_the_old_config(self):
        ayar = self.ev / ".claude.json"
        ayar.write_text('{"mcpServers": {"baska": {}}}')
        self.assertEqual(self.calistir(["claude"], beceri=False)[0], 0)
        self.assertEqual(len(list(self.ev.glob(".claude.json.theaipanel-*.bak"))), 1, "ilk yazimdan once yedek")
        (self.tmp / "hata").write_text("")
        kod, cikti = self.calistir(["claude"], beceri=False, force=True)
        self.assertEqual(kod, 1)
        self.assertEqual(ayar.read_text(), '{"mcpServers": {"baska": {}}}', cikti)

    def test_symlinked_config_is_left_alone(self):
        (self.ev / ".kimi-code").mkdir()
        gercek = self.tmp / "gercek.json"
        gercek.write_text("{}")
        (self.ev / ".kimi-code" / "mcp.json").symlink_to(gercek)
        kod, cikti = self.calistir(["kimi"], beceri=False)
        self.assertEqual(kod, 1)
        self.assertEqual(gercek.read_text(), "{}")
        self.assertIn("symbolic link", cikti.replace("sembolik bağlantı", "symbolic link"))

    def test_forced_skill_keeps_a_backup(self):
        hedef = self.ev / ".claude" / "skills" / "theaipanel" / "SKILL.md"
        hedef.parent.mkdir(parents=True)
        hedef.write_text("kendi\n")
        self.assertEqual(self.calistir(["claude"], mcp=False, force=True)[0], 0)
        yedek = list(hedef.parent.glob("SKILL.md.theaipanel-*.bak"))
        self.assertEqual([y.read_text() for y in yedek], ["kendi\n"])

    def test_selected_tools_only(self):
        self.calistir(["agy"], beceri=False)
        self.assertEqual(self.gunluk.read_text().count("mcp add"), 1)
        self.assertFalse((self.ev / ".claude").exists())

    # --- eklenti: integrate eklenti kurmaz, kurulu eklentiyi bulur ve çift kurulumu önler ---

    def eklenti_kur(self, arac, ad="theaipanel", pazar="ahmopasha"):
        if arac == "claude":
            yol = self.ev / ".claude" / "plugins" / "installed_plugins.json"
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_text(json.dumps({"version": 2, "plugins": {f"{ad}@{pazar}": [{"version": "0.13.2"}],
                                                                 "baska@pazar": [{"version": "1"}]}}))
        elif arac == "codex":
            (self.ev / ".codex" / "config.toml").write_text(f'[plugins."{ad}@{pazar}"]\nenabled = true\n')
        elif arac == "agy":
            (self.ev / ".gemini" / "config" / "plugins" / ad).mkdir(parents=True)
        elif arac == "kimi":
            yol = self.ev / ".kimi-code" / "plugins" / "installed.json"
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_text(json.dumps({"version": 1, "plugins": [{"id": ad, "enabled": True}, {"id": "kimi-pdf"}]}))

    def test_installed_plugins_are_found_per_tool_under_their_own_names(self):
        for arac in entegre.ARAC_SIRASI:
            self.assertEqual(entegre.kurulu_eklentiler(arac), [], arac)
        self.eklenti_kur("claude", pazar="theaipanel")            # pazarın eski adıyla kurulmuş eklenti de bulunur
        self.eklenti_kur("codex")
        self.eklenti_kur("agy")
        self.eklenti_kur("kimi")
        self.assertEqual(entegre.kurulu_eklentiler("claude"), ["theaipanel@theaipanel"])
        self.assertEqual(entegre.kurulu_eklentiler("codex"), ["theaipanel@ahmopasha"])
        self.assertEqual(entegre.kurulu_eklentiler("agy"), ["theaipanel"])
        self.assertEqual(entegre.kurulu_eklentiler("kimi"), ["theaipanel"])
        kardes = entegre.Urun("theaiworkers", lambda: None, "theaiworkers")
        for arac in entegre.ARAC_SIRASI:                          # panelin eklentisi kardeş ürünü engellemez
            self.assertEqual(entegre.kurulu_eklentiler(arac, kardes), [], arac)

    # --- Claude hesabına eklenen eklenti: kurulum kaydı olmaz, Claude Code onu <ad>@synced diye yükler ---

    def hesap_eklentisi(self, yer="synced", ad="theaipanel", surum="0.13.3", klasor=True):
        """Claude hesabından gelen eklentinin diskteki izi (2026-12-24'te görülen düzen)."""
        if yer == "synced":
            kok = self.ev / ".claude" / "plugins" / "synced" / "kurulus_hesap"
            eklenti, girdi = kok / ad, {"pluginId": "plugin_01", "name": ad, "version": "0001"}
        else:
            kok = self.ev.joinpath("Library", "Application Support", "Claude", "local-agent-mode-sessions", "hesap",
                                   "kurulus", "rpm")
            eklenti, girdi = kok / "plugin_01", {"id": "plugin_01", "name": ad}
        kok.mkdir(parents=True, exist_ok=True)
        (kok / "manifest.json").write_text(json.dumps({"plugins": [girdi, {"pluginId": "plugin_02", "id": "plugin_02",
                                                                           "name": "baska"}]}))
        if klasor:
            (eklenti / ".claude-plugin").mkdir(parents=True)
            (eklenti / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": ad, "version": surum}))
        return kok

    def test_plugin_added_to_the_claude_account_is_found_without_an_install_record(self):
        self.assertIsNone(entegre.claude_hesap_eklentisi("theaipanel"))
        self.hesap_eklentisi("masaustu", surum="0.13.2")
        self.assertEqual(entegre.claude_hesap_eklentisi("theaipanel"), ("masaustu", "0.13.2"))
        self.hesap_eklentisi("synced")                    # terminaldeki Claude Code'un indirdiği kopya önce gelir
        self.assertEqual(entegre.claude_hesap_eklentisi("theaipanel"), ("synced", "0.13.3"))
        self.assertEqual(entegre.kurulu_eklentiler("claude"), ["theaipanel@synced"])
        self.assertIsNone(entegre.claude_hesap_eklentisi("theaiworkers"))
        self.assertIsNone(entegre.claude_hesap_eklentisi("baska"), "bildirimde adı var ama klasörü yok")
        self.eklenti_kur("claude")                        # terminalden kurulan da varsa ikisi birlikte yazılır
        self.assertEqual(entegre.kurulu_eklentiler("claude"), ["theaipanel@ahmopasha", "theaipanel@synced"])

    def test_account_plugin_turned_off_or_unreadable_counts_as_none(self):
        kok = self.hesap_eklentisi("synced")
        (self.ev / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"theaipanel@synced": False}}))
        self.assertEqual(entegre.kurulu_eklentiler("claude"), [], "kullanıcı bu bilgisayarda kapatmış")
        (self.ev / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": ["liste"]}))
        self.assertEqual(entegre.kurulu_eklentiler("claude"), ["theaipanel@synced"])
        (kok / "manifest.json").write_text('{"plugins": "bozuk"}')
        self.assertEqual(entegre.kurulu_eklentiler("claude"), [])
        (kok / "manifest.json").write_text("{bozuk")
        self.assertEqual(entegre.kurulu_eklentiler("claude"), [])

    def test_claude_is_skipped_when_the_plugin_comes_from_the_account(self):
        self.hesap_eklentisi("synced")
        kod, cikti = self.calistir(["claude"])
        self.assertEqual(kod, 0)
        self.assertIn("theaipanel@synced", cikti)
        self.assertIn("hesabınıza eklediğiniz eklenti", cikti)
        self.assertIn("theaipanel integrate --tools claude --force", cikti)
        self.assertFalse((self.ev / ".claude" / "skills").exists())
        self.assertFalse(self.gunluk.exists() and "mcp add" in self.gunluk.read_text())

    def test_unreadable_plugin_records_count_as_no_plugin(self):
        (self.ev / ".claude" / "plugins").mkdir(parents=True)
        (self.ev / ".claude" / "plugins" / "installed_plugins.json").write_text("{bozuk")
        (self.ev / ".kimi-code" / "plugins").mkdir(parents=True)
        (self.ev / ".kimi-code" / "plugins" / "installed.json").write_text('["liste"]')
        self.assertEqual(entegre.kurulu_eklentiler("claude"), [])
        self.assertEqual(entegre.kurulu_eklentiler("kimi"), [])

    def test_tool_with_the_plugin_is_skipped_and_nothing_is_written(self):
        self.eklenti_kur("claude", pazar="theaipanel")
        self.eklenti_kur("codex")
        kod, cikti = self.calistir(["claude", "codex", "agy"])
        self.assertEqual(kod, 0, cikti)
        self.assertEqual(cikti.count("atlandı: theaipanel bu araçta zaten eklenti olarak kurulu"), 2, cikti)
        self.assertIn("(theaipanel@theaipanel)", cikti)
        self.assertIn("theaipanel integrate --tools claude --force", cikti)
        self.assertFalse((self.ev / ".claude" / "skills").exists())
        self.assertFalse((self.ev / ".codex" / "skills").exists())
        cagrilar = self.gunluk.read_text()
        self.assertNotIn("/claude mcp", cagrilar)
        self.assertNotIn("/codex mcp", cagrilar)
        self.assertIn("/agy mcp add theaipanel", cagrilar, "eklentisi olmayan araca kurulur")
        self.assertTrue((self.ev / ".gemini/config/skills/theaipanel/SKILL.md").is_file())

    def test_only_skipped_tools_means_no_new_session_line(self):
        self.eklenti_kur("claude")
        kod, cikti = self.calistir(["claude"])
        self.assertEqual(kod, 0, cikti)
        self.assertNotIn("Yeni bir oturum açın", cikti)
        self.assertNotIn("Not: bu kurulum bir eklenti", cikti)
        self.assertFalse(self.gunluk.exists())

    def test_dry_run_says_the_plugin_tool_will_be_skipped(self):
        self.eklenti_kur("agy")
        kod, cikti = self.calistir(["agy"], goster=True)
        self.assertEqual(kod, 0)
        self.assertIn("atlanacak: theaipanel bu araçta zaten eklenti olarak kurulu (theaipanel)", cikti)
        self.assertNotIn("mcp add", cikti)

    def test_force_installs_next_to_the_plugin_and_warns_about_the_duplicate(self):
        self.eklenti_kur("claude")
        kod, cikti = self.calistir(["claude"], force=True)
        self.assertEqual(kod, 0, cikti)
        self.assertIn("Uyarı: theaipanel bu araçta eklenti olarak da kurulu (theaipanel@ahmopasha)", cikti)
        self.assertIn("iki kez görünür", cikti)
        self.assertIn("theaipanel uninstall --tools claude", cikti)
        self.assertTrue((self.ev / ".claude/skills/theaipanel/SKILL.md").is_file())
        self.assertIn("mcp add --scope user theaipanel", self.gunluk.read_text())

    def test_install_says_it_is_not_a_plugin_and_where_it_shows_up(self):
        kod, cikti = self.calistir(["claude"])
        self.assertEqual(kod, 0, cikti)
        self.assertIn("Not: bu kurulum bir eklenti (plugin) değildir", cikti)
        self.assertIn("Skills (beceriler) ve MCP sunucuları listelerinde görünür", cikti)
        self.assertIn(entegre.EKLENTI_BELGESI, cikti)

    def test_question_explains_skill_and_mcp_versus_plugin_and_skips_plugin_tools(self):
        self.eklenti_kur("codex")
        secilen, metin = self.sor("hepsi", "e")
        self.assertEqual(secilen, ["claude", "agy", "kimi"], "eklentisi olan araç seçilse de kurulmaz")
        self.assertRegex(metin, r"2\. Codex .*\[eklenti olarak zaten kurulu\]")
        self.assertNotIn("1. Claude Code  (" + str(self.bin / "claude") + ")  [", metin)
        self.assertIn("Bu komut eklenti (plugin) kurmaz", metin)
        self.assertIn("bir beceri dosyası (Skill) ve theaipanel MCP sunucusu kaydı", metin)
        self.assertIn("Eklenti olarak kurmak için:", metin)
        self.assertIn("claude plugin install theaipanel@ahmopasha", metin)
        self.assertNotIn("codex plugin add", metin, "eklentisi zaten kurulu araç için adım yazılmaz")
        self.assertIn("Atlanacak", metin)
        self.assertIn("theaipanel integrate --tools codex --force", metin)

    def test_question_with_only_plugin_tools_chosen_installs_nothing(self):
        self.eklenti_kur("codex")
        istemler = []
        yanitlar = iter(["2"])
        satirlar = []
        secilen = entegre.secimi_sor({}, girdi=lambda i: istemler.append(i) or next(yanitlar), out=satirlar.append)
        self.assertIsNone(secilen)
        self.assertEqual(len(istemler), 1, "onay sorusu sorulmaz")
        self.assertIn("Kurulacak araç kalmadı", "\n".join(satirlar))

    def test_sibling_product_gets_its_own_plugin_steps(self):
        kardes = entegre.Urun("theaiworkers", lambda: None, "theaiworkers")
        self.assertIn("codex plugin add theaiworkers@ahmopasha", entegre.eklenti_adimi("codex", kardes))
        self.assertIn("plugin-workers", entegre.eklenti_adimi("agy", kardes))
        self.assertIn("agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin`",
                      entegre.eklenti_adimi("agy"))
        self.assertIn("agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin-workers`",
                      entegre.eklenti_adimi("agy", kardes))
        self.assertIn("Add marketplace", entegre.eklenti_adimi("claude"))       # terminalsiz yol önce yazılır
        self.assertIn("/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin`",
                      entegre.eklenti_adimi("kimi"))
        self.assertIn("/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin-workers`",
                      entegre.eklenti_adimi("kimi", kardes))
        for arac in entegre.TUM_ARACLAR:
            self.assertTrue(entegre.eklenti_adimi(arac))


if __name__ == "__main__":
    unittest.main()
