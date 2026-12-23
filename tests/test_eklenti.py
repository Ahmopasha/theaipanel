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
        # Pazar yerinin adı genel: aynı depoya ileride başka eklentiler de girecek.
        self.assertEqual(pazar["name"], "ahmopasha")
        # Pazarda kardeş araç theaiworkers da var (tests/test_workers.py denetler); burada panelin kaydı.
        self.assertEqual([k["name"] for k in pazar["plugins"]], ["theaipanel", "theaiworkers"])
        [kayit] = [k for k in pazar["plugins"] if k["name"] == "theaipanel"]
        self.assertEqual(kayit["name"], manifest["name"])
        self.assertEqual(kayit["version"], __version__)
        self.assertEqual((KOK / kayit["source"]).resolve(), EKLENTI.resolve())
        self.assertEqual(kayit["description"], manifest["description"])

    def test_mcp_server_runs_the_panel(self):
        manifest = _json(EKLENTI / ".claude-plugin" / "plugin.json")
        sunucular = _json(EKLENTI / manifest["mcpServers"])["mcpServers"]
        self.assertEqual(list(sunucular), ["theaipanel"])
        # Claude Code: satır içi kabuk komutu yerine eklentinin içindeki betik (eklenti dizini bunu ister).
        self.assertEqual(sunucular["theaipanel"]["command"], "${CLAUDE_PLUGIN_ROOT}/scripts/theaipanel-mcp.sh")
        betik = EKLENTI / "scripts" / "theaipanel-mcp.sh"
        self.assertTrue(betik.is_file())
        if os.name != "nt":
            self.assertTrue(os.access(betik, os.X_OK), "scripts/theaipanel-mcp.sh çalıştırılabilir olmalı")

    def test_plugin_has_its_own_readme_and_license(self):
        self.assertEqual((EKLENTI / "LICENSE").read_text(encoding="utf-8"), (KOK / "LICENSE").read_text(encoding="utf-8"))
        beni_oku = (EKLENTI / "README.md").read_text(encoding="utf-8")
        self.assertIn("pipx install theaipanel", beni_oku)
        self.assertFalse(list(EKLENTI.rglob(".DS_Store")))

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
        self.assertEqual(pazar["name"], "ahmopasha")
        self.assertEqual([k["name"] for k in pazar["plugins"]], ["theaipanel", "theaiworkers"])
        kayit = pazar["plugins"][0]
        self.assertEqual(kayit["name"], "theaipanel")
        self.assertEqual((KOK / kayit["source"]["path"]).resolve(), EKLENTI.resolve())

    def test_kimi_manifest_matches_the_others_and_kimi_codes_rules(self):
        # Kimi Code (2.9.0) tanımı eklenti kökünde kimi.plugin.json olarak arar. Kuralları: ad kimliktir; MCP komutu
        # PATH'teki bir ad ya da "./" ile başlayan bir yol olmalıdır ("/bin/sh" gibi mutlak yol reddedilir).
        import re
        kimi = _json(EKLENTI / "kimi.plugin.json")
        claude = _json(EKLENTI / ".claude-plugin" / "plugin.json")
        codex = _json(EKLENTI / ".codex-plugin" / "plugin.json")
        self.assertEqual((kimi["name"], kimi["version"]), ("theaipanel", __version__))
        self.assertRegex(kimi["name"], r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*(@[A-Za-z0-9_-]+)?$")
        self.assertEqual(kimi["description"], claude["description"])
        self.assertEqual(kimi["skills"], "./skills/")
        self.assertTrue((EKLENTI / kimi["skills"] / "theaipanel" / "SKILL.md").is_file())
        for alan in ("displayName", "shortDescription", "longDescription", "developerName", "websiteURL"):
            self.assertEqual(kimi["interface"][alan], codex["interface"][alan], alan)
        self.assertEqual(list(kimi["mcpServers"]), ["theaipanel"])
        sunucu = kimi["mcpServers"]["theaipanel"]
        self.assertEqual(sunucu["command"], "sh")
        self.assertIsNone(re.search(r"[/\\]", sunucu["command"]), "Kimi Code yol içeren komutu yok sayar")
        agy = _json(EKLENTI / "mcp_config.json")["mcpServers"]["theaipanel"]
        self.assertEqual(sunucu["args"], agy["args"], "öteki araçlarla aynı başlatıcı")
        self.assertEqual(sunucu["toolTimeoutMs"], 900_000)
        for desteklenmeyen in ("tools", "apps", "inject", "configFile", "config_file", "bootstrap"):
            self.assertNotIn(desteklenmeyen, kimi)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk gerekir")
    def test_kimi_launcher_finds_the_panel_without_the_shell_path(self):
        sunucu = _json(EKLENTI / "kimi.plugin.json")["mcpServers"]["theaipanel"]
        self._baslaticiyi_dene(["/bin/sh" if sunucu["command"] == "sh" else sunucu["command"], *sunucu["args"]])

    def test_every_tool_gets_the_same_mcp_server(self):
        # Codex ve Antigravity satır içi başlatıcıyı kullanır; Claude Code aynı adımları betikten çalıştırır.
        agy = _json(EKLENTI / "mcp_config.json")["mcpServers"]   # Antigravity bu adı okur
        codex = _json(EKLENTI / _json(EKLENTI / ".codex-plugin" / "plugin.json")["mcpServers"])["mcpServers"]
        self.assertEqual(codex, {"theaipanel": dict(agy["theaipanel"], tool_timeout_sec=900)})
        self.assertEqual(agy["theaipanel"]["command"], "/bin/sh")
        satir_ici = agy["theaipanel"]["args"][1]
        betik = (EKLENTI / "scripts" / "theaipanel-mcp.sh").read_text(encoding="utf-8")
        govde = " ".join(s.strip() for s in betik.splitlines() if s.strip() and not s.startswith("#"))
        for parca in ('"$HOME/.local/bin" /opt/homebrew/bin /usr/local/bin', 'exec "$d/theaipanel" mcp',
                      "exec theaipanel mcp", 'echo "theaipanel bulunamadi: pipx install theaipanel" >&2', "exit 127"):
            with self.subTest(parca=parca):
                self.assertIn(parca, satir_ici)
                self.assertIn(parca, govde)

    @unittest.skipIf(os.name == "nt", "POSIX kabuk gerekir")
    def test_launcher_finds_the_panel_without_the_shell_path(self):
        # Masaüstü uygulamaları kabuğun PATH'ini almaz: başlatıcı ~/.local/bin'deki (pipx) komutu kendisi bulur.
        satir_ici = _json(EKLENTI / "mcp_config.json")["mcpServers"]["theaipanel"]
        for komut in ([satir_ici["command"], *satir_ici["args"]], [str(EKLENTI / "scripts" / "theaipanel-mcp.sh")]):
            with self.subTest(komut=komut[0]):
                self._baslaticiyi_dene(komut)

    def _baslaticiyi_dene(self, komut):
        with tempfile.TemporaryDirectory() as ev:
            bin_ = pathlib.Path(ev) / ".local" / "bin"
            bin_.mkdir(parents=True)
            sahte = bin_ / "theaipanel"
            sahte.write_text('#!/bin/sh\necho "calisti: $*"\n')
            sahte.chmod(0o755)
            ortam = {"HOME": ev, "PATH": "/usr/bin:/bin"}
            p = subprocess.run(komut, env=ortam, capture_output=True, text=True, timeout=10)
            self.assertEqual(p.stdout.strip(), "calisti: mcp")
            sahte.unlink()
            p = subprocess.run(komut, env=ortam, capture_output=True, text=True, timeout=10)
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


class TestDepoKokuDosyalari(unittest.TestCase):
    def test_readme_durum_satirinda_sabit_surum_numarasi_yok(self):
        # Sabit numara (ör. "erken sürüm (0.7)") her sürümde eskiyordu; numara PyPI ve GitHub sürümlerinde.
        import re
        durum = next(s for s in (KOK / "README.md").read_text(encoding="utf-8").splitlines()
                     if s.startswith("> Durum:"))
        self.assertIsNone(re.search(r"\b0\.\d+", durum), durum)

    def test_glama_sahiplik_dosyasi(self):
        veri = _json(KOK / "glama.json")
        self.assertEqual(veri["$schema"], "https://glama.ai/mcp/schemas/server.json")
        self.assertEqual(veri["maintainers"], ["Ahmopasha"])
