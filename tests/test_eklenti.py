"""Eklenti paketi (plugin/: Claude Code, Codex, Antigravity) ve pazar yeri kayıtları paketle uyumlu mu."""
import json
import os
import pathlib
import struct
import subprocess
import tempfile
import unittest

from theaipanel import __version__, config

KOK = pathlib.Path(__file__).resolve().parent.parent
EKLENTI = KOK / "plugin"


def _json(yol: pathlib.Path):
    return json.loads(yol.read_text(encoding="utf-8"))


class TestClaudePlugin(unittest.TestCase):
    def test_skill_in_plugin_is_the_packaged_skill(self):
        self.assertEqual((EKLENTI / "skills" / "theaipanel" / "SKILL.md").read_text(encoding="utf-8"),
                         (config.DATA_DIR / "beceri" / "SKILL.md").read_text(encoding="utf-8"),
                         "plugin/skills/theaipanel/SKILL.md, src/theaipanel/veri/beceri/SKILL.md ile aynı olmalı")

    def test_manifest_and_marketplace_carry_the_package_version(self):
        manifest = _json(EKLENTI / ".claude-plugin" / "plugin.json")
        pazar = _json(KOK / ".claude-plugin" / "marketplace.json")
        self.assertEqual(manifest["name"], "theaipanel")
        self.assertEqual(manifest["version"], __version__)
        [kayit] = pazar["plugins"]
        self.assertEqual(kayit["name"], manifest["name"])
        self.assertEqual(kayit["version"], __version__)
        self.assertEqual((KOK / kayit["source"]).resolve(), EKLENTI.resolve())
        self.assertEqual(kayit["description"], manifest["description"])

    def test_mcp_server_runs_the_panel(self):
        manifest = _json(EKLENTI / ".claude-plugin" / "plugin.json")
        sunucular = _json(EKLENTI / manifest["mcpServers"])["mcpServers"]
        self.assertEqual(list(sunucular), ["theaipanel"])
        self.assertEqual(sunucular["theaipanel"]["command"], "/bin/sh")

    def test_codex_and_antigravity_manifests_match_claude(self):
        claude = _json(EKLENTI / ".claude-plugin" / "plugin.json")
        for klasor in (".codex-plugin", ".antigravity-plugin"):
            m = _json(EKLENTI / klasor / "plugin.json")
            with self.subTest(klasor=klasor):
                self.assertEqual(m["name"], "theaipanel")
                self.assertEqual(m["version"], __version__)
                self.assertEqual(m["description"], claude["description"])
                self.assertEqual(m["skills"], "./skills/")
        codex = _json(EKLENTI / ".codex-plugin" / "plugin.json")
        self.assertTrue((EKLENTI / codex["interface"]["logo"]).is_file())
        self.assertTrue((EKLENTI / _json(EKLENTI / ".antigravity-plugin" / "plugin.json")["logo"]).is_file())
        pazar = _json(KOK / ".agents" / "plugins" / "marketplace.json")
        [kayit] = pazar["plugins"]
        self.assertEqual(kayit["name"], "theaipanel")
        self.assertEqual((KOK / kayit["source"]["path"]).resolve(), EKLENTI.resolve())

    def test_every_tool_gets_the_same_mcp_server(self):
        claude = _json(EKLENTI / ".mcp.json")["mcpServers"]["theaipanel"]
        codex = _json(EKLENTI / _json(EKLENTI / ".codex-plugin" / "plugin.json")["mcpServers"])["mcpServers"]
        self.assertEqual(codex, {"theaipanel": dict(claude, tool_timeout_sec=900)})
        agy = _json(EKLENTI / "mcp_config.json")["mcpServers"]   # Antigravity bu adı okur
        self.assertEqual(agy, {"theaipanel": claude})

    @unittest.skipIf(os.name == "nt", "POSIX kabuk gerekir")
    def test_launcher_finds_the_panel_without_the_shell_path(self):
        # Masaüstü uygulamaları kabuğun PATH'ini almaz: başlatıcı ~/.local/bin'deki (pipx) komutu kendisi bulur.
        sunucu = _json(EKLENTI / "mcp_config.json")["mcpServers"]["theaipanel"]
        with tempfile.TemporaryDirectory() as ev:
            bin_ = pathlib.Path(ev) / ".local" / "bin"
            bin_.mkdir(parents=True)
            sahte = bin_ / "theaipanel"
            sahte.write_text('#!/bin/sh\necho "calisti: $*"\n')
            sahte.chmod(0o755)
            ortam = {"HOME": ev, "PATH": "/usr/bin:/bin"}
            p = subprocess.run([sunucu["command"], *sunucu["args"]], env=ortam, capture_output=True, text=True, timeout=10)
            self.assertEqual(p.stdout.strip(), "calisti: mcp")
            sahte.unlink()
            p = subprocess.run([sunucu["command"], *sunucu["args"]], env=ortam, capture_output=True, text=True, timeout=10)
            self.assertEqual(p.returncode, 127)
            self.assertIn("pipx install theaipanel", p.stderr)

    def test_icon_is_a_square_png_of_accepted_size(self):
        veri = (EKLENTI / "assets" / "icon.png").read_bytes()
        self.assertEqual(veri[:8], b"\x89PNG\r\n\x1a\n")
        en, boy = struct.unpack(">II", veri[16:24])
        self.assertEqual(en, boy)
        self.assertTrue(512 <= en <= 2048)


if __name__ == "__main__":
    unittest.main()
