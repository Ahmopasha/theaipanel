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
        self.assertNotIn("Kimi Code", "\n".join(satirlar))
        (self.ev / ".kimi-code" / "plugins").mkdir(parents=True)
        (self.ev / ".kimi-code" / "plugins" / "installed.json").write_text(json.dumps(
            {"version": 1, "plugins": [{"id": "theaipanel", "enabled": True}, {"id": "kimi-pdf", "enabled": True}]}))
        self.assertIn("Kimi Code: oturumda /plugins remove theaipanel", kaldir.eklenti_komutlari())

    def test_claude_account_plugin_and_removed_kimi_plugin_hints(self):
        self.assertEqual(kaldir.eklenti_komutlari(), [])
        kok = self.ev / ".claude" / "plugins" / "synced" / "kurulus_hesap"
        (kok / "theaipanel" / ".claude-plugin").mkdir(parents=True)
        (kok / "manifest.json").write_text(json.dumps({"plugins": [{"name": "theaipanel"}]}))
        satir = next(s for s in kaldir.eklenti_komutlari() if s.startswith("Claude (hesabınızdaki eklenti)"))
        self.assertIn("Plugins sayfasında theaipanel", satir)
        self.assertIn("Remove", satir)
        self.assertNotIn("plugin uninstall", "\n".join(kaldir.eklenti_komutlari()), "kurulum kaydı yok")
        # Kimi (Work ve Chat sekmeli) uygulamasında kaldırılmış eklentinin klasörü kalmışsa ipucu yazılmaz.
        eklentiler = self.ev.joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon",
                                      "runtime", "kimi-code", "home", "plugins")
        (eklentiler / "managed" / "theaipanel@theaipanel").mkdir(parents=True)
        (eklentiler / "installed.json").write_text(json.dumps({"version": 1, "plugins": [{"id": "kimi-pdf"}]}))
        self.assertNotIn("Kimi masaüstü", "\n".join(kaldir.eklenti_komutlari()))
        (eklentiler / "installed.json").write_text(json.dumps(
            {"version": 1, "plugins": [{"id": "theaipanel@theaipanel"}]}))
        self.assertIn("Kimi masaüstü: Plugins sayfasından kaldırın", kaldir.eklenti_komutlari())

    def test_old_marketplace_install_is_named_as_such(self):
        # Eski pazar adıyla kurulmuş eklenti yalnızca o adla kaldırılır; satır bunu ve yeni adı söyler.
        (self.ev / ".claude" / "plugins").mkdir(parents=True)
        (self.ev / ".claude" / "plugins" / "installed_plugins.json").write_text(json.dumps(
            {"plugins": {"theaipanel@theaipanel": []}}))
        satir = next(s for s in kaldir.eklenti_komutlari() if s.startswith("Claude Code"))
        self.assertIn("/plugin uninstall theaipanel@theaipanel", satir)
        self.assertIn("theaipanel@ahmopasha", satir)

    def test_backups_are_summarised_not_listed_one_by_one(self):
        ayar = self.ev / ".codex" / "config.toml"
        ayar.parent.mkdir(parents=True)
        for i in range(12):
            (ayar.parent / f"config.toml.theaipanel-2026120{i % 9}-12000{i}.bak").write_text("x")
        ozet = kaldir.yedek_ozeti(kaldir.yedekler())
        self.assertEqual(len(ozet.splitlines()), 2, ozet)
        self.assertIn("12 yedek dosya", ozet)
        self.assertIn("config.toml.theaipanel-*.bak  (12)", ozet)

    def kur(self, eski=False):
        """integrate'in bıraktığı hâl: her araçta kendi beceri klasörü ve dört MCP kaydı. eski=True: 0.10.0
        öncesi düzen (Codex ile Kimi'nin ortak ~/.agents/skills kopyası)."""
        klasorler = (".claude/skills", ".agents/skills", ".gemini/config/skills") if eski else (".claude/skills", ".codex/skills", ".gemini/config/skills", ".kimi-code/skills")
        for k in klasorler:
            (self.ev / k / "theaipanel").mkdir(parents=True)
            (self.ev / k / "theaipanel" / "SKILL.md").write_text(BECERI)
        sunucu = {"mcpServers": {"theaipanel": {"command": "theaipanel", "args": ["mcp"]}, "baska": {"command": "y"}}}
        (self.ev / ".claude.json").write_text(json.dumps(sunucu))
        (self.ev / ".gemini" / "config" / "mcp_config.json").write_text(json.dumps(sunucu))
        (self.ev / ".kimi-code").mkdir(exist_ok=True)
        (self.ev / ".kimi-code" / "mcp.json").write_text(json.dumps(sunucu))
        (self.ev / ".codex").mkdir(exist_ok=True)
        (self.ev / ".codex" / "config.toml").write_text('[mcp_servers.theaipanel]\ncommand = "theaipanel"\n\n[baska]\n')

    def calistir(self, *yanitlar, **kw):
        girdiler, satirlar = iter(yanitlar), []
        kod = kaldir.calistir(self.cfg, girdi=lambda istem: next(girdiler), out=satirlar.append, **kw)
        return kod, "\n".join(satirlar)

    def test_dry_run_lists_everything_and_changes_nothing(self):
        self.kur()
        kod, cikti = self.calistir(goster=True)
        self.assertEqual(kod, 0)
        for parca in ("Claude Code: beceri klasörü", "Codex: beceri klasörü", "Antigravity: beceri klasörü",
                      "Kimi Code: beceri klasörü",
                      "Claude Code: MCP kaydı", "Codex: MCP kaydı", "Antigravity: MCP kaydı", "Kimi Code: MCP kaydı",
                      "--self (panelin kendisi"):
            self.assertIn(parca, cikti)
        self.assertTrue((self.ev / ".claude/skills/theaipanel").is_dir())
        self.assertFalse(self.gunluk.exists())

    def test_removes_integrate_install_after_confirmation(self):
        self.kur()
        kod, cikti = self.calistir("hepsi", "e")
        self.assertEqual(kod, 0, cikti)
        self.assertIn("1. Claude Code", cikti)
        for k in (".claude/skills", ".codex/skills", ".gemini/config/skills", ".kimi-code/skills"):
            self.assertFalse((self.ev / k / "theaipanel").exists())
        self.assertEqual(len([p for p in self.cop.iterdir() if p.name.startswith("theaipanel-")]), 4)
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
        self.assertTrue((self.ev / ".kimi-code/skills/theaipanel").is_dir())
        self.assertTrue(kaldir.mcp_kaydi_var("kimi"))
        self.assertFalse(self.gunluk.exists())

    def test_unreadable_tool_folder_does_not_crash(self):
        # Seçilmeyen bir aracın klasörü okunamıyorsa (izin) --dry-run --tools agy çökmeden çalışır.
        self.kur()
        gercek = pathlib.Path.is_file
        def is_file(yol):
            if ".claude" in yol.parts:
                raise PermissionError(13, "izin yok", str(yol))
            return gercek(yol)
        with mock.patch.object(pathlib.Path, "is_file", is_file):
            kod, cikti = self.calistir(goster=True, araclar=["agy"])
        self.assertEqual(kod, 0, cikti)
        self.assertIn("Antigravity: beceri klasörü", cikti)

    def test_what_stays_is_said_before_the_question(self):
        # Ayar dosyaları ve yedekleri silinmez: bu, onay sorulmadan önce söylenir (iş bittikten sonra değil).
        self.kur()
        olaylar = []
        kaldir.calistir(self.cfg, girdi=lambda istem: olaylar.append(("soru", istem)) or "", out=lambda m: olaylar.append(("satir", m)))
        kalan = next(i for i, (tur, m) in enumerate(olaylar) if tur == "satir" and m.startswith("Geride kalanlar"))
        soru = next(i for i, (tur, _m) in enumerate(olaylar) if tur == "soru")
        self.assertLess(kalan, soru)
        self.assertIn("--self", olaylar[kalan][1])
        _kod, kuru = self.calistir(goster=True)
        self.assertIn("Geride kalanlar", kuru)

    def test_removes_only_from_the_chosen_tools(self):
        self.kur()
        istemler = []
        girdiler = iter(("1,3", "e"))
        satirlar = []
        kod = kaldir.calistir(self.cfg, girdi=lambda istem: istemler.append(istem) or next(girdiler),
                              out=satirlar.append)
        cikti = "\n".join(satirlar)
        self.assertEqual(kod, 0, cikti)
        self.assertTrue(istemler[0].startswith("Hangilerinden kaldırılsın?"))
        self.assertTrue(istemler[0].endswith("Vazgeçmek için yalnızca Enter'a basın: "))
        for parca in ("1. Claude Code", "2. Codex", "3. Antigravity", "4. Kimi Code"):
            self.assertIn(parca, cikti)
        self.assertFalse((self.ev / ".claude/skills/theaipanel").exists())
        self.assertFalse((self.ev / ".gemini/config/skills/theaipanel").exists())
        self.assertTrue((self.ev / ".codex/skills/theaipanel").is_dir())
        self.assertTrue((self.ev / ".kimi-code/skills/theaipanel").is_dir())
        self.assertFalse(kaldir.mcp_kaydi_var("claude"))
        self.assertFalse(kaldir.mcp_kaydi_var("agy"))
        self.assertTrue(kaldir.mcp_kaydi_var("codex"))
        self.assertTrue(kaldir.mcp_kaydi_var("kimi"))

    def test_each_tool_has_its_own_skill_folder(self):
        klasorler = [entegre.beceri_klasoru(a) for a in entegre.ARAC_SIRASI]
        self.assertEqual(len(set(klasorler)), len(klasorler), "KURAL: araçlar beceri klasörünü paylaşmaz")
        self.assertNotIn(entegre.eski_ortak_klasor(), klasorler, "ortak ~/.agents/skills klasörüne yazılmaz")
        self.assertEqual(entegre.ortak_klasorler(), {})

    def test_old_shared_skill_folder_stays_until_every_user_is_chosen(self):
        self.kur(eski=True)
        kod, cikti = self.calistir("2", "e")                               # yalnızca Codex
        self.assertEqual(kod, 0, cikti)
        self.assertIn("onu kullanan Kimi Code seçilmedi", cikti)
        self.assertIn("(Kimi Code ile ortak)", cikti)
        self.assertTrue((self.ev / ".agents/skills/theaipanel").is_dir())
        self.assertFalse(kaldir.mcp_kaydi_var("codex"))
        kod, cikti = self.calistir(araclar=["codex", "kimi"], evet=True)   # --tools codex,kimi --yes
        self.assertEqual(kod, 0, cikti)
        self.assertFalse((self.ev / ".agents/skills/theaipanel").exists())
        self.assertFalse(kaldir.mcp_kaydi_var("kimi"))
        self.assertTrue((self.ev / ".claude/skills/theaipanel").is_dir())

    def test_invalid_choice_changes_nothing(self):
        self.kur()
        for yanit in ("9", "bir"):
            kod, cikti = self.calistir(yanit)
            self.assertIn("Geçersiz seçim", cikti)
        self.assertTrue((self.ev / ".claude/skills/theaipanel").is_dir())
        self.assertFalse(self.gunluk.exists())

    def test_foreign_skill_folder_is_not_touched(self):
        (self.ev / ".claude/skills/theaipanel").mkdir(parents=True)
        (self.ev / ".claude/skills/theaipanel/SKILL.md").write_text("---\nname: baska-bir-sey\n---\n")
        kod, cikti = self.calistir(goster=True)
        self.assertNotIn("beceri klasörü", cikti)

    def calisma(self, ad, dosya="run.json"):
        """Panelin çalışması: panel kaydı (.theaipanel.json) ve bir dosya."""
        from theaipanel.sahiplik import isaretle
        d = self.calismalar / ad
        d.mkdir(parents=True)
        isaretle(d)
        (d / dosya).write_text("{}")
        return d

    def test_old_works_are_recognised_by_their_structure_and_others_are_left(self):
        """Panel kaydından önceki çalışmalar dosya yapısından tanınır; benzeyen ama kanıtlanamayan klasör kalır."""
        eski = self.calismalar / "2025-01-01_eski"
        (eski / "input").mkdir(parents=True)
        (eski / "run.json").write_text(json.dumps({"created": "x", "draft_name": "metin.md", "draft_suffix": ".md",
                                                   "rubric": "genel", "max_rounds": 3, "gate": "manual",
                                                   "inputs": {}}))
        (eski / "ledger.json").write_text("[]")
        baslamamis = self.calismalar / "2025-01-02_baslamamis"
        baslamamis.mkdir()
        (baslamamis / "metin.md").write_text("metin")
        (baslamamis / "brief.md").write_text("gorev")
        for ad, dosya in [("Kitap", "metin.docx"), ("Oyun", "run.json"), ("Kisisel", "not.txt")]:
            (self.calismalar / ad).mkdir()
            (self.calismalar / ad / dosya).write_text("Örnek")
        (self.calismalar / "Kisisel" / ".kilit").write_text("")          # kilit dosyası kanıt değil
        ogeler, _engeller, birakilan = kaldir.calisma_ogeleri(self.cfg)
        self.assertEqual(sorted(o.aciklama for o in ogeler),
                         ["Çalışma: 2025-01-01_eski", "Çalışma: 2025-01-02_baslamamis"])
        self.assertEqual(sorted(b.split(" ")[0] for b in birakilan), ["Kisisel", "Kitap", "Oyun"])

    def test_data_moves_only_panel_works_and_nothing_else(self):
        self.kur()
        self.calisma("2026-01-01_deneme")
        self.calisma("2026-01-02_metin", "metin.md")
        (self.calismalar / ".cop" / "eski__20260101-101010").mkdir(parents=True)
        (self.calismalar / ".mcp-gunluk.log").write_text("baglanti")             # panelin dosyası
        (self.calismalar / "notlarim.txt").write_text("benim")                  # kullanıcının dosyası
        (self.calismalar / "fotograflar").mkdir()                               # kullanıcının klasörü
        config.USER_CONFIG_DIR.mkdir(parents=True)
        kod, cikti = self.calistir("", veri=True, evet=True)       # --yes çalışmalar sorusunu geçmez
        self.assertIn("Vazgeçildi; çalışmalara dokunulmadı", cikti)
        self.assertTrue((self.calismalar / "2026-01-01_deneme").is_dir())
        kod, cikti = self.calistir("evet", veri=True)
        self.assertEqual(kod, 0, cikti)
        self.assertIn("kanıtlanamayan 2 öğe yerinde kalır", cikti)
        self.assertFalse((self.calismalar / "2026-01-01_deneme").exists())
        self.assertFalse((self.calismalar / "2026-01-02_metin").exists())
        self.assertFalse((self.calismalar / ".cop" / "eski__20260101-101010").exists())
        self.assertFalse((self.calismalar / ".mcp-gunluk.log").exists())
        self.assertEqual((self.calismalar / "notlarim.txt").read_text(), "benim")
        self.assertTrue((self.calismalar / "fotograflar").is_dir())
        # --data yalnızca çalışmalar: integrate kurulumu ve ayarlar yerinde
        self.assertTrue((self.ev / ".claude/skills/theaipanel").is_dir())
        self.assertTrue(kaldir.mcp_kaydi_var("claude"))
        self.assertTrue(config.USER_CONFIG_DIR.is_dir())
        self.assertNotIn("integrate ile kurulanlar", cikti)

    def test_self_removes_integrate_settings_cache_and_last_the_program(self):
        self.kur()
        self.calisma("2026-01-01_deneme")
        config.USER_CONFIG_DIR.mkdir(parents=True)
        (config.USER_CONFIG_DIR / "config.yaml").write_text("x: 1\n")
        onbellek = self.ev / ".cache" / "theaipanel"
        (onbellek / "preflight").mkdir(parents=True)
        komutlar = []
        with mock.patch.object(kaldir, "pipx_ile_kurulu", return_value="/opt/pipx"):
            kod, cikti = self.calistir("e", "e", "e", kendisi=True,
                                       calistir_komut=lambda argv: komutlar.append(argv) or (0, ""))
        self.assertEqual(kod, 0, cikti)
        self.assertNotIn("Hangilerinden", cikti, "--self araç sormaz, hepsini kaldırır")
        for k in (".claude/skills", ".codex/skills", ".gemini/config/skills", ".kimi-code/skills"):
            self.assertFalse((self.ev / k / "theaipanel").exists())
        self.assertFalse(config.USER_CONFIG_DIR.exists())
        self.assertFalse(onbellek.exists())
        self.assertTrue((self.calismalar / "2026-01-01_deneme").is_dir(), "çalışmalar --self ile kalır")
        self.assertEqual(komutlar, [["/opt/pipx", "uninstall", "theaipanel"]])
        self.assertIn("yedek dosya yerinde bırakıldı", cikti)

    def test_self_does_not_uninstall_the_program_without_its_own_yes(self):
        config.USER_CONFIG_DIR.mkdir(parents=True)
        komutlar = []
        with mock.patch.object(kaldir, "pipx_ile_kurulu", return_value="/opt/pipx"):
            kod, cikti = self.calistir("e", "", kendisi=True,
                                       calistir_komut=lambda argv: komutlar.append(argv) or (0, ""))
        self.assertEqual(komutlar, [])
        self.assertIn("panelin kendisi yerinde", cikti)

    def test_self_with_a_shared_settings_folder_moves_only_panel_files(self):
        ortak = self.ev / "ortak"
        ortak.mkdir()
        (ortak / "config.yaml").write_text("x: 1\n")
        (ortak / "baska-programin-dosyasi.txt").write_text("dokunma")
        with mock.patch.object(config, "USER_CONFIG_DIR", ortak), \
                mock.patch.object(kaldir, "pipx_ile_kurulu", return_value=None):
            kod, cikti = self.calistir("e", kendisi=True)
        self.assertEqual(kod, 0, cikti)
        self.assertFalse((ortak / "config.yaml").exists())
        self.assertEqual((ortak / "baska-programin-dosyasi.txt").read_text(), "dokunma")
        self.assertIn("pip uninstall theaipanel", cikti)

    def test_models_option_lists_only_panel_models(self):
        kod, cikti = self.calistir(modeller=True, goster=True)
        self.assertIn("Panelin indirdiği modeller:\n  yok", cikti)
        self.assertNotIn("integrate ile kurulanlar", cikti)

    def test_running_work_blocks_data_removal(self):
        is_klasoru = self.calisma("2026-01-01_suren")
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
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(sys.stdin, "isatty", return_value=False):
            kod = cli.main(["uninstall", "--data", "--yes"])
        self.assertEqual(kod, 2, "--data her zaman sorar; --yes onu geçmez")
        self.assertIn("terminalde", out.getvalue())

    def test_all_stands_for_models_data_and_self_and_each_part_still_asks(self):
        from theaipanel import cli
        self.kur()
        self.calisma("2026-01-01_deneme")
        config.USER_CONFIG_DIR.mkdir(parents=True)
        (config.USER_CONFIG_DIR / "config.yaml").write_text("x: 1\n")
        cagrilar = []
        with mock.patch.object(kaldir, "calistir", side_effect=lambda cfg, **k: cagrilar.append(k) or 0), \
                mock.patch.object(sys.stdin, "isatty", return_value=True), redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["uninstall", "--all"]), 0)
            self.assertEqual(cli.main(["uninstall", "--data", "--models"]), 0)
        self.assertEqual([(k["modeller"], k["veri"], k["kendisi"]) for k in cagrilar],
                         [(True, True, True), (True, True, False)])
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(sys.stdin, "isatty", return_value=False):
            kod = cli.main(["uninstall", "--all", "--yes"])
        self.assertEqual(kod, 2, "--all her zaman sorar; --yes onu geçmez")
        # Üç bölüm birlikte: her biri kendi onayını ister; hepsine "hayır" denirse hiçbir şey kaldırılmaz.
        with mock.patch.object(kaldir, "pipx_ile_kurulu", return_value="/opt/pipx"):
            sorular, satirlar = [], []
            kod = kaldir.calistir(self.cfg, veri=True, modeller=True, kendisi=True, out=satirlar.append,
                                  girdi=lambda istem: sorular.append(istem) or "",
                                  calistir_komut=lambda argv: self.fail("program kaldırılmamalı"))
        self.assertEqual(kod, 0, satirlar)
        self.assertGreaterEqual(len(sorular), 3, "çalışmalar, integrate kurulumu ve ayarlar ayrı ayrı sorulur")
        self.assertTrue((self.calismalar / "2026-01-01_deneme").is_dir())
        self.assertTrue((self.ev / ".claude/skills/theaipanel").is_dir())
        self.assertTrue((config.USER_CONFIG_DIR / "config.yaml").is_file())

    def test_uninstall_text_says_the_options_combine(self):
        self.kur()
        kod, cikti = self.calistir(goster=True)
        self.assertIn("aynı komutta birlikte yazılabilir; üçü birden: --all", cikti)
        self.assertIn("Birlikte yazılabilirler; üçü birden: --all", cikti)


if __name__ == "__main__":
    unittest.main()
