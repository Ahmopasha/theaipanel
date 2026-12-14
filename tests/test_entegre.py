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


if __name__ == "__main__":
    unittest.main()
