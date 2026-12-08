"""Claude Code eklentisi (plugin/) ve pazar yeri kaydı (.claude-plugin/marketplace.json) paketle uyumlu mu."""
import json
import pathlib
import struct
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
        self.assertEqual(sunucular, {"theaipanel": {"command": "theaipanel", "args": ["mcp"]}})

    def test_icon_is_a_square_png_of_accepted_size(self):
        veri = (EKLENTI / ".claude-plugin" / "icon.png").read_bytes()
        self.assertEqual(veri[:8], b"\x89PNG\r\n\x1a\n")
        en, boy = struct.unpack(">II", veri[16:24])
        self.assertEqual(en, boy)
        self.assertTrue(512 <= en <= 2048)


if __name__ == "__main__":
    unittest.main()
