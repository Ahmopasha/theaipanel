"""theaipanel uninstall: integrate'in kurduklarını Çöp Sepeti'ne taşır, kayıtları siler; veriler ayrı onayla."""
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import config, entegre, kaldir
from theaipanel.kilit import calisma_kilidi

# Sahte araç: "mcp remove" kendi ayar dosyasındaki kaydı siler.
ARAC = """#!/bin/sh
echo "$0 $*" >> "{gunluk}"
case "$*" in
  mcp\\ remove*) {sil} ; exit 0 ;;
esac
exit 0
"""
BECERI = "---\nname: theaipanel\ndescription: x\n---\n"


@unittest.skipIf(os.name == "nt", "POSIX kabuk betigi gerekir")
class TestUninstall(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-kaldir-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ev = self.tmp / "ev"
        self.ev.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.gunluk = self.tmp / "cagrilar.log"
        sil = {"claude": f'echo "{{}}" > "{self.ev}/.claude.json"',
               "codex": f'echo "[baska]" > "{self.ev}/.codex/config.toml"',
               "agy": f'echo "{{}}" > "{self.ev}/.gemini/config/mcp_config.json"'}
        for ad, komut in sil.items():
            yol = self.bin / ad
            yol.write_text(ARAC.format(gunluk=self.gunluk, sil=komut))
            yol.chmod(0o755)
        ortam = {"HOME": str(self.ev), "PATH": str(self.bin) + ":/usr/bin:/bin", "CODEX_HOME": str(self.ev / ".codex"),
                 "KIMI_CODE_HOME": str(self.ev / ".kimi-code"), "XDG_DATA_HOME": str(self.ev / ".local" / "share")}
        for y in (mock.patch.dict(os.environ, ortam), mock.patch.object(config, "USER_CONFIG_DIR", self.ev / ".config" / "theaipanel")):
            y.start()
            self.addCleanup(y.stop)
        self.cop = self.ev / ".Trash" if sys.platform == "darwin" else self.ev / ".local" / "share" / "Trash" / "files"
        self.calismalar = self.ev / "calismalar"
        self.cfg = {"works_dir": str(self.calismalar)}

    def test_plugin_hints_name_the_installed_marketplace(self):
        # Eski kurulumlar "theaipanel", yenileri "ahmopasha" pazar yerinden: kurulu anahtar neyse o yazılır.
        (self.ev / ".claude" / "plugins").mkdir(parents=True)
        (self.ev / ".claude" / "plugins" / "installed_plugins.json").write_text(json.dumps(
            {"plugins": {"theaipanel@ahmopasha": [], "baska@ahmopasha": []}}))
        (self.ev / ".codex").mkdir()
        (self.ev / ".codex" / "config.toml").write_text('[plugins."theaipanel@theaipanel"]\nenabled = true\n'
                                                     '[plugins."baska@x"]\nenabled = true\n')
        satirlar = kaldir.eklenti_komutlari()
        self.assertIn("/plugin uninstall theaipanel@ahmopasha", "\n".join(satirlar))
        self.assertIn("Codex: codex plugin remove theaipanel@theaipanel", satirlar)
        self.assertNotIn("baska", "\n".join(satirlar))
        self.assertNotIn("marketplace remove", "\n".join(satirlar))

    def kur(self):
        """integrate'in bıraktığı hâl: üç beceri klasörü ve dört MCP kaydı."""
        for k in (".claude/skills", ".agents/skills", ".gemini/config/skills"):
            (self.ev / k / "theaipanel").mkdir(parents=True)
            (self.ev / k / "theaipanel" / "SKILL.md").write_text(BECERI)
        sunucu = {"mcpServers": {"theaipanel": {"command": "theaipanel", "args": ["mcp"]}, "baska": {"command": "y"}}}
        (self.ev / ".claude.json").write_text(json.dumps(sunucu))
        (self.ev / ".gemini" / "config" / "mcp_config.json").write_text(json.dumps(sunucu))
        (self.ev / ".kimi-code").mkdir()
        (self.ev / ".kimi-code" / "mcp.json").write_text(json.dumps(sunucu))
        (self.ev / ".codex").mkdir()
        (self.ev / ".codex" / "config.toml").write_text('[mcp_servers.theaipanel]\ncommand = "theaipanel"\n\n[baska]\n')

    def calistir(self, *yanitlar, **kw):
        girdiler, satirlar = iter(yanitlar), []
        kod = kaldir.calistir(self.cfg, girdi=lambda istem: next(girdiler), out=satirlar.append, **kw)
        return kod, "\n".join(satirlar)

    def test_dry_run_lists_everything_and_changes_nothing(self):
        self.kur()
        kod, cikti = self.calistir(goster=True)
        self.assertEqual(kod, 0)
        for parca in ("Claude Code: beceri klasörü", "Codex + Kimi Code: beceri klasörü", "Antigravity: beceri klasörü",
                      "Claude Code: MCP kaydı", "Codex: MCP kaydı", "Antigravity: MCP kaydı", "Kimi Code: MCP kaydı",
                      "pipx uninstall theaipanel"):
            self.assertIn(parca, cikti)
        self.assertTrue((self.ev / ".claude/skills/theaipanel").is_dir())
        self.assertFalse(self.gunluk.exists())

    def test_removes_integrate_install_after_confirmation(self):
        self.kur()
        kod, cikti = self.calistir("e")
        self.assertEqual(kod, 0, cikti)
        for k in (".claude/skills", ".agents/skills", ".gemini/config/skills"):
            self.assertFalse((self.ev / k / "theaipanel").exists())
        self.assertEqual(len([p for p in self.cop.iterdir() if p.name.startswith("theaipanel-")]), 3)
        for arac in entegre.ARAC_SIRASI:
            self.assertFalse(kaldir.mcp_kaydi_var(arac), arac)
        kimi = json.loads((self.ev / ".kimi-code" / "mcp.json").read_text())
        self.assertEqual(kimi["mcpServers"], {"baska": {"command": "y"}})           # öteki kayıt yerinde
        self.assertTrue(list((self.ev / ".kimi-code").glob("mcp.json.theaipanel-*.bak")))
        self.assertTrue(list(self.ev.glob(".claude.json.theaipanel-*.bak")))

    def test_nothing_changes_without_confirmation(self):
        self.kur()
        kod, cikti = self.calistir("")
        self.assertIn("Vazgeçildi", cikti)
        self.assertTrue((self.ev / ".agents/skills/theaipanel").is_dir())
        self.assertTrue(kaldir.mcp_kaydi_var("kimi"))
        self.assertFalse(self.gunluk.exists())

    def test_foreign_skill_folder_is_not_touched(self):
        (self.ev / ".claude/skills/theaipanel").mkdir(parents=True)
        (self.ev / ".claude/skills/theaipanel/SKILL.md").write_text("---\nname: baska-bir-sey\n---\n")
        kod, cikti = self.calistir(goster=True)
        self.assertNotIn("beceri klasörü", cikti)

    def test_data_needs_its_own_confirmation_even_with_yes(self):
        self.kur()
        (self.calismalar / "2026-01-01_deneme").mkdir(parents=True)
        config.USER_CONFIG_DIR.mkdir(parents=True)
        onbellek = self.ev / ".cache" / "theaipanel"
        (onbellek / "preflight").mkdir(parents=True)
        kod, cikti = self.calistir("", veri=True, evet=True)       # integrate --yes ile, veri sorusuna Enter
        self.assertFalse((self.ev / ".claude/skills/theaipanel").exists())
        self.assertTrue(self.calismalar.is_dir())
        self.assertTrue(config.USER_CONFIG_DIR.is_dir())
        kod, cikti = self.calistir("evet", veri=True, evet=True)
        self.assertEqual(kod, 0, cikti)
        self.assertFalse(self.calismalar.exists())
        self.assertFalse(config.USER_CONFIG_DIR.exists())
        self.assertFalse(onbellek.exists())
        self.assertTrue(any(p.name.startswith("calismalar-") for p in self.cop.iterdir()))

    def test_running_work_blocks_data_removal(self):
        is_klasoru = self.calismalar / "2026-01-01_suren"
        with calisma_kilidi(is_klasoru):
            kod, cikti = self.calistir("e", veri=True)
        self.assertEqual(kod, 1)
        self.assertIn("Süren çalışma var", cikti)
        self.assertTrue(is_klasoru.is_dir())

    def test_cli_refuses_when_it_cannot_ask(self):
        from theaipanel import cli
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(sys.stdin, "isatty", return_value=False):
            kod = cli.main(["uninstall"])
        self.assertEqual(kod, 2)
        self.assertIn("--dry-run", out.getvalue())


if __name__ == "__main__":
    unittest.main()
