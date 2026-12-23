"""0.12.2 / theaiworkers 0.1.4: `theaipanel update` (ve `theaiworkers update`): pazar yerimizdeki araçları tek komutla
günceller. Ağ ve alt süreçler sahtedir: PyPI yanıtı `getir`, pipx/claude/codex `calistir_komut` ile verilir."""
from __future__ import annotations

import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import cli, guncelle


def _pypi(surumler: dict[str, str], gerekenler: dict[str, list] | None = None):
    def getir(url: str) -> bytes:
        ad = url.rstrip("/").split("/")[-2]
        if ad not in surumler:
            raise OSError("yok")
        return json.dumps({"info": {"version": surumler[ad],
                                    "requires_dist": (gerekenler or {}).get(ad, [])}}).encode()
    return getir


class TestSurum(unittest.TestCase):
    def test_compare_and_ranges(self):
        self.assertEqual(guncelle.surum_demeti("0.12.1"), (0, 12, 1))
        self.assertEqual(guncelle.surum_demeti("0.13.0rc1"), (0, 13, 0))
        self.assertTrue(guncelle.aralikta_mi("0.12.2", ">=0.12.2,<1"))
        self.assertFalse(guncelle.aralikta_mi("0.12.1", ">=0.12.2,<1"))
        self.assertFalse(guncelle.aralikta_mi("1.0.0", ">=0.12.2,<1"))
        self.assertTrue(guncelle.aralikta_mi("0.12.9", "~=0.12.2"))
        self.assertFalse(guncelle.aralikta_mi("0.13.0", "~=0.12.2"))

    def test_dependency_range_from_requires_dist(self):
        gerek = ["PyYAML>=6", "theaipanel<1,>=0.12.2", "pytest; extra == 'test'"]
        self.assertEqual(guncelle.bagimlilik_araligi(gerek, "theaipanel"), "<1,>=0.12.2")
        self.assertEqual(guncelle.bagimlilik_araligi(["theaipanel (>=0.12.2,<1)"], "theaipanel"), ">=0.12.2,<1")
        self.assertIsNone(guncelle.bagimlilik_araligi(gerek, "theaipanelx"))
        self.assertIsNone(guncelle.bagimlilik_araligi(["theaipanel>=1; extra == 'x'"], "theaipanel"))

    def test_pypi_unreadable_is_none(self):
        def bozuk(_url):
            raise OSError("ağ yok")
        self.assertIsNone(guncelle.pypi_bilgisi("theaipanel", bozuk))
        self.assertIsNone(guncelle.pypi_bilgisi("theaipanel", lambda _u: b"{bozuk"))
        self.assertEqual(guncelle.pypi_bilgisi("theaipanel", _pypi({"theaipanel": "0.12.2"}))["surum"], "0.12.2")


class TestAkis(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.ev = pathlib.Path(self._td.name)
        self.bin = self.ev / "bin"
        self.bin.mkdir()
        for ad in ("pipx", "claude", "codex"):
            (self.bin / ad).write_text("#!/bin/sh\n")
            (self.bin / ad).chmod(0o755)
        ortam = {"HOME": str(self.ev), "PATH": str(self.bin) + ":/usr/bin:/bin", "CODEX_HOME": str(self.ev / ".codex"),
                 "KIMI_CODE_HOME": str(self.ev / ".kimi-code")}
        p = mock.patch.dict(os.environ, ortam)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self._td.cleanup)
        self.venvler = self.ev / "pipx" / "venvs"
        self.cagrilar: list[list[str]] = []
        self.pipx = {"theaipanel": "0.12.1", "theaiworkers": "0.1.3"}

    def _venv(self, ad: str, surum: str, panel: str | None = None, beceri: str | None = None) -> str:
        site = self.venvler / ad / "lib" / "python3.12" / "site-packages"
        (self.venvler / ad / "bin").mkdir(parents=True, exist_ok=True)
        site.mkdir(parents=True, exist_ok=True)
        (site / f"{ad}-{surum}.dist-info").mkdir(exist_ok=True)
        if panel:
            (site / f"theaipanel-{panel}.dist-info").mkdir(exist_ok=True)
        if beceri is not None:
            alt = site / ("theaipanel/veri/beceri" if ad == "theaipanel" else f"{ad}/veri")
            alt.mkdir(parents=True, exist_ok=True)
            (alt / "SKILL.md").write_text(beceri, encoding="utf-8")
        komut = self.venvler / ad / "bin" / ad
        komut.write_text("#!/bin/sh\n")
        komut.chmod(0o755)
        return str(komut)

    def _komut(self, argv, sure=0):
        self.cagrilar.append(list(argv))
        if argv[1:] == ["list", "--json"]:
            venvs = {}
            for ad, surum in self.pipx.items():
                komut = self.venvler / ad / "bin" / ad
                venvs[ad] = {"metadata": {"main_package": {
                    "package_version": surum, "app_paths": [{"__Path__": str(komut), "__type__": "Path"}]}}}
            return 0, json.dumps({"pipx_spec_version": "0.1", "venvs": venvs}), ""
        if argv[1:3] == ["upgrade", "theaipanel"]:
            self.pipx["theaipanel"] = "0.12.2"
        if argv[1:3] == ["upgrade", "theaiworkers"]:
            self.pipx["theaiworkers"] = "0.1.4"
        return 0, "", ""

    def _calistir(self, *, getir, girdi=lambda _s: "e", **kw):
        out = io.StringIO()
        with redirect_stdout(out):
            kod = guncelle.calistir({}, girdi=girdi, out=print, calistir_komut=self._komut, getir=getir, **kw)
        return kod, out.getvalue()

    def test_check_shows_versions_and_changes_nothing(self):
        self._venv("theaipanel", "0.12.1")
        self._venv("theaiworkers", "0.1.3", panel="0.12.1")
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2", "theaiworkers": "0.1.4"}), sadece_bak=True)
        self.assertEqual(kod, 0)
        self.assertIn("theaipanel    0.12.1 → 0.12.2  [güncellenecek]", metin)
        self.assertIn("(içindeki theaipanel 0.12.1)", metin)
        self.assertIn("--check: hiçbir şey değiştirilmedi", metin)
        self.assertFalse([c for c in self.cagrilar if "upgrade" in c])

    def test_upgrades_only_our_packages_after_one_confirmation(self):
        self._venv("theaipanel", "0.12.1")
        self._venv("theaiworkers", "0.1.3", panel="0.12.1")
        sorular = []
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2", "theaiworkers": "0.1.4"}),
                                    girdi=lambda s: sorular.append(s) or "e")
        self.assertEqual(kod, 0)
        self.assertEqual(len(sorular), 1)
        yukseltmeler = [c[1:] for c in self.cagrilar if c[1:2] == ["upgrade"]]
        self.assertEqual(yukseltmeler, [["upgrade", "theaipanel"],
                                        ["upgrade", "theaiworkers", "--pip-args=--upgrade-strategy=eager"]])
        self.assertFalse([c for c in self.cagrilar if "upgrade-all" in c])
        self.assertIn("theaiworkers  0.1.4", metin)
        self.assertIn("yeniden açın", metin)

    def test_no_means_nothing_changes(self):
        self._venv("theaipanel", "0.12.1")
        self.pipx = {"theaipanel": "0.12.1"}
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), girdi=lambda _s: "h")
        self.assertEqual(kod, 0)
        self.assertIn("Vazgeçildi", metin)
        self.assertFalse([c for c in self.cagrilar if "upgrade" in c])

    def test_workers_inner_panel_behind_triggers_eager_upgrade(self):
        self._venv("theaipanel", "0.12.2")
        self._venv("theaiworkers", "0.1.4", panel="0.12.1")
        self.pipx = {"theaipanel": "0.12.2", "theaiworkers": "0.1.4"}
        kod, _metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2", "theaiworkers": "0.1.4"}), evet=True)
        self.assertEqual(kod, 0)
        self.assertIn(["upgrade", "theaiworkers", "--pip-args=--upgrade-strategy=eager"],
                      [c[1:] for c in self.cagrilar])

    def test_up_to_date_has_nothing_to_do(self):
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertEqual(kod, 0)
        self.assertIn("Yapılacak bir şey yok", metin)

    def test_pypi_unreachable_still_lets_pipx_check(self):
        self._venv("theaipanel", "0.12.1")
        self.pipx = {"theaipanel": "0.12.1"}
        kod, metin = self._calistir(getir=_pypi({}), evet=True)
        self.assertEqual(kod, 0)
        self.assertIn("pipx'e sorulacak", metin)
        self.assertIn(["upgrade", "theaipanel"], [c[1:] for c in self.cagrilar])

    def test_pipx_json_is_read_from_stdout_only(self):
        """0.12.3.1: pipx hata akışına uyarı yazsa da (içinde { olsa da) kurulum bulunur; JSON yalnız stdout'tan."""
        self._venv("theaipanel", "0.12.1")
        self.pipx = {"theaipanel": "0.12.1"}
        asil = self._komut

        def komut(argv, sure=0):
            kod, cikti, _hata = asil(argv, sure)
            if argv[1:] == ["list", "--json"]:
                return kod, "bir uyarı satırı\n" + cikti + "\n", 'UYARI: {"eski": "ortam"} yeniden kurulmalı'
            return kod, cikti, _hata
        self._komut = komut
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), sadece_bak=True)
        self.assertEqual(kod, 0)
        self.assertIn("theaipanel    0.12.1 → 0.12.2  [güncellenecek]", metin)
        self.assertNotIn("okunamadı", metin)

    def test_unreadable_pipx_is_not_reported_as_not_installed(self):
        """pipx var ama listesi okunamıyor: "pipx ile kurulmamış" denmez, sürümlerin bilinmediği söylenir, çıkış 1."""
        self._venv("theaipanel", "0.12.1")
        for yanit in ((1, "", "pipx: bozuk ortam"), (0, "JSON değil", ""), (0, '{"venvs": []}', "")):
            with self.subTest(yanit=yanit):
                self.cagrilar.clear()
                self._komut = lambda argv, sure=0, yanit=yanit: (self.cagrilar.append(list(argv)) or yanit)
                kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
                self.assertEqual(kod, 1)
                self.assertIn("pipx kurulumları okunamadı", metin)
                self.assertIn("kurulu sürüm bilinmiyor", metin)
                self.assertNotIn("pipx ile kurulmamış", metin)
                self.assertNotIn("Yapılacak bir şey yok.", metin)
                self.assertFalse([c for c in self.cagrilar if c[1:2] == ["upgrade"]], "bilinmeyen kurulum güncellenmez")
        self.assertEqual(guncelle.pipx_kurulumlari(None), {}, "pipx yoksa kurulum da yoktur; bu bir okuma hatası değil")

    def test_failed_step_is_reported_and_exit_code_is_1(self):
        self._venv("theaipanel", "0.12.1")
        self.pipx = {"theaipanel": "0.12.1"}
        asil = self._komut

        def komut(argv, sure=0):
            if argv[1:2] == ["upgrade"]:
                self.cagrilar.append(list(argv))
                return 1, "", "ağ hatası"
            return asil(argv, sure)
        self._komut = komut
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 1)
        self.assertIn("YAPILAMADI", metin)

    def test_stale_plugins_are_updated_under_their_installed_key(self):
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        eklentiler = self.ev / ".claude" / "plugins"
        eklentiler.mkdir(parents=True)
        (eklentiler / "installed_plugins.json").write_text(json.dumps({"plugins": {
            "theaipanel@theaipanel": [{"version": "0.9.0", "scope": "user"}],
            "baska@baska": [{"version": "1.0.0"}]}}))
        codex = self.ev / ".codex"
        (codex / "plugins" / "cache" / "ahmopasha" / "theaipanel" / "0.12.1").mkdir(parents=True)
        (codex / "config.toml").write_text('[plugins."theaipanel@ahmopasha"]\nenabled = true\n'
                                           '[plugins."baska@x"]\nenabled = true\n')
        kod, _metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 0)
        argler = [c[1:] for c in self.cagrilar]
        self.assertIn(["plugin", "marketplace", "update", "theaipanel"], argler)
        self.assertIn(["plugin", "update", "theaipanel@theaipanel"], argler)
        self.assertIn(["plugin", "marketplace", "upgrade", "ahmopasha"], argler)
        self.assertFalse([a for a in argler if "baska" in " ".join(a)])

    def test_current_plugins_are_left_alone(self):
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        eklentiler = self.ev / ".claude" / "plugins"
        eklentiler.mkdir(parents=True)
        (eklentiler / "installed_plugins.json").write_text(json.dumps({"plugins": {
            "theaipanel@ahmopasha": [{"version": "0.12.2"}]}}))
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("Yapılacak bir şey yok", metin)
        self.assertFalse([c for c in self.cagrilar if "plugin" in c])

    def test_integrate_copies_refreshed_with_the_new_command(self):
        komut = self._venv("theaipanel", "0.12.2", beceri="---\nname: theaipanel\n---\nyeni\n")
        self.pipx = {"theaipanel": "0.12.2"}
        kopya = self.ev / ".claude" / "skills" / "theaipanel"
        kopya.mkdir(parents=True)
        (kopya / "SKILL.md").write_text("---\nname: theaipanel\n---\neski\n", encoding="utf-8")
        kod, _metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 0)
        self.assertIn([komut, "integrate", "--skill-only", "--force", "--tools", "claude"], self.cagrilar)

    def test_identical_integrate_copy_is_not_touched(self):
        metin_ = "---\nname: theaipanel\n---\naynı\n"
        self._venv("theaipanel", "0.12.2", beceri=metin_)
        self.pipx = {"theaipanel": "0.12.2"}
        kopya = self.ev / ".claude" / "skills" / "theaipanel"
        kopya.mkdir(parents=True)
        (kopya / "SKILL.md").write_text(metin_, encoding="utf-8")
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("Yapılacak bir şey yok", metin)

    # --- Antigravity ve Kimi masaüstü -----------------------------------------------------------------------------

    def _agy(self) -> str:
        (self.bin / "agy").write_text("#!/bin/sh\n")
        (self.bin / "agy").chmod(0o755)
        return str(self.bin / "agy")

    def _eklenti_kopyasi(self, klasor: pathlib.Path, surum: str) -> pathlib.Path:
        (klasor / ".antigravity-plugin").mkdir(parents=True, exist_ok=True)
        (klasor / ".antigravity-plugin" / "plugin.json").write_text(json.dumps({"name": "theaipanel",
                                                                              "version": surum}))
        return klasor

    def _claude_eklentisi(self, surum: str, anahtar: str = "theaipanel@ahmopasha") -> pathlib.Path:
        kok = self.ev / ".claude" / "plugins"
        klasor = self._eklenti_kopyasi(kok / "cache" / "ahmopasha" / "theaipanel" / surum, surum)
        (kok / "installed_plugins.json").write_text(json.dumps({"plugins": {
            anahtar: [{"version": surum, "installPath": str(klasor)}],
            "baska@baska": [{"version": "1.0.0", "installPath": str(kok / "cache" / "baska")}]}}))
        return klasor

    def test_antigravity_is_reinstalled_from_the_refreshed_claude_copy(self):
        agy = self._agy()
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        self._claude_eklentisi("0.12.1")
        self._eklenti_kopyasi(self.ev / ".gemini" / "config" / "plugins" / "theaipanel", "0.12.1")
        asil = self._komut

        def komut(argv, sure=0):
            if argv[1:3] == ["plugin", "update"]:          # Claude Code yeni sürümü yeni bir klasöre kurar
                self._claude_eklentisi("0.12.2")
            return asil(argv, sure)
        self._komut = komut
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 0)
        yeni_klasor = self.ev / ".claude" / "plugins" / "cache" / "ahmopasha" / "theaipanel" / "0.12.2"
        kurulum = [agy, "plugin", "install", str(yeni_klasor)]
        self.assertIn(kurulum, self.cagrilar)
        guncelleme = next(i for i, c in enumerate(self.cagrilar) if c[1:3] == ["plugin", "update"])
        self.assertLess(guncelleme, self.cagrilar.index(kurulum))               # önce Claude Code, sonra Antigravity
        # `agy plugin import claude` Claude Code'daki bütün eklentileri aktarır: kullanılmaz.
        self.assertFalse([c for c in self.cagrilar if "import" in c or "uninstall" in c])
        self.assertNotIn("güncelleyemedikleri", metin)

    def test_antigravity_behind_a_current_claude_copy_is_caught(self):
        agy = self._agy()
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        klasor = self._claude_eklentisi("0.12.2")
        self._eklenti_kopyasi(self.ev / ".gemini" / "config" / "plugins" / "theaipanel", "0.12.1")
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 0)
        self.assertIn("Claude Code'daki güncel kopyadan", metin)
        self.assertEqual([c for c in self.cagrilar if "plugin" in c], [[agy, "plugin", "install", str(klasor)]])

    def test_antigravity_uses_the_codex_copy_when_claude_has_none(self):
        agy = self._agy()
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        codex = self.ev / ".codex"
        klasor = self._eklenti_kopyasi(codex / "plugins" / "cache" / "ahmopasha" / "theaipanel" / "0.12.2", "0.12.2")
        (codex / "config.toml").write_text('[plugins."theaipanel@ahmopasha"]\nenabled = true\n')
        self._eklenti_kopyasi(self.ev / ".gemini" / "config" / "plugins" / "theaipanel", "0.12.1")
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 0)
        self.assertIn("Codex'teki güncel kopyadan", metin)
        self.assertIn([agy, "plugin", "install", str(klasor)], self.cagrilar)

    def test_antigravity_step_is_skipped_when_the_copy_is_not_newer(self):
        self._agy()
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        self._claude_eklentisi("0.12.1")            # pazar yerinde henüz 0.12.2 yok: güncelleme sonrası da 0.12.1
        self._eklenti_kopyasi(self.ev / ".gemini" / "config" / "plugins" / "theaipanel", "0.12.1")
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 0)
        self.assertIn("atlandı", metin)
        self.assertFalse([c for c in self.cagrilar if c[1:3] == ["plugin", "install"]])

    def test_antigravity_without_a_source_stays_a_clear_note(self):
        self._agy()
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        self._eklenti_kopyasi(self.ev / ".gemini" / "config" / "plugins" / "theaipanel", "0.12.1")
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("güncelleyemedikleri", metin)
        self.assertIn("agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin`", metin)
        self.assertFalse([c for c in self.cagrilar if "plugin" in c])

    def test_current_antigravity_and_kimi_get_no_line(self):
        self._agy()
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        self._eklenti_kopyasi(self.ev / ".gemini" / "config" / "plugins" / "theaipanel", "0.12.2")
        kimi = self.ev.joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon", "runtime",
                                "kimi-code", "home", "plugins", "managed", "theaipanel@theaipanel")
        kimi.mkdir(parents=True)
        (kimi / "kimi.plugin.json").write_text(json.dumps({"version": "0.12.2+local.1"}))
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("Yapılacak bir şey yok", metin)
        self.assertNotIn("Antigravity", metin)
        self.assertNotIn("Kimi", metin)

    def test_kimi_code_plugin_gets_a_reinstall_line_only_when_stale(self):
        # Kimi Code'da (terminal ve `kimi app`) eklentiyi güncelleyen komut yok: eskiyse yeniden kurma satırı yazılır.
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        ev = self.ev / ".kimi-code" / "plugins"
        (ev / "managed" / "theaipanel").mkdir(parents=True)
        (ev / "installed.json").write_text(json.dumps({"version": 1, "plugins": [{"id": "theaipanel", "enabled": True}]}))
        (ev / "managed" / "theaipanel" / "kimi.plugin.json").write_text(json.dumps({"name": "theaipanel", "version": "0.12.1"}))
        self.assertEqual(guncelle.kimi_code_eklentisi("theaipanel"), ("theaipanel", "0.12.1"))
        self.assertIsNone(guncelle.kimi_code_eklentisi("theaiworkers"))
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("Kimi Code eklentisi (theaipanel, şu an 0.12.1)", metin)
        self.assertIn("/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin", metin)
        (ev / "managed" / "theaipanel" / "kimi.plugin.json").write_text(json.dumps({"name": "theaipanel", "version": "0.12.2"}))
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertNotIn("Kimi Code eklentisi", metin)

    def test_stale_kimi_desktop_note_names_the_version_and_the_way(self):
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        kimi = self.ev.joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon", "runtime",
                                "kimi-code", "home", "plugins", "managed", "theaipanel@theaipanel")
        kimi.mkdir(parents=True)
        (kimi / "kimi.plugin.json").write_text(json.dumps({"version": "0.6.4"}))
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("Kimi masaüstü (theaipanel, şu an 0.6.4)", metin)
        self.assertIn("kaynak klasör bulunamadı", metin)
        self.assertIn("Update", metin)

    def test_kimi_desktop_folder_left_behind_after_removal_is_not_reported(self):
        # Kimi eklentiyi kaldırınca klasörü diskte bırakabiliyor; kayıtta yoksa kurulu sayılmaz (2026-12-23'te görüldü).
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        eklentiler = self.ev.joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon",
                                      "runtime", "kimi-code", "home", "plugins")
        kimi = eklentiler / "managed" / "theaipanel@theaipanel"
        kimi.mkdir(parents=True)
        (kimi / "kimi.plugin.json").write_text(json.dumps({"version": "0.6.4"}))
        (eklentiler / "installed.json").write_text(json.dumps({"version": 1, "plugins": [{"id": "kimi-pdf"}]}))
        self.assertEqual(guncelle.kimi_masaustu_eklentileri(), {})
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertNotIn("Kimi masaüstü", metin)
        (eklentiler / "installed.json").write_text(json.dumps(
            {"version": 1, "plugins": [{"id": "x", "root": str(kimi)}, {"id": "kimi-pdf"}]}))
        self.assertEqual(guncelle.kimi_masaustu_eklentileri(), {"theaipanel": "0.6.4"})
        (eklentiler / "installed.json").write_text("{bozuk")            # okunamayan kayıt: eskisi gibi klasöre güvenilir
        self.assertEqual(guncelle.kimi_masaustu_eklentileri(), {"theaipanel": "0.6.4"})

    def test_claude_account_plugin_gets_a_note_only_when_it_is_behind(self):
        self._venv("theaipanel", "0.12.2")
        self.pipx = {"theaipanel": "0.12.2"}
        kok = self.ev / ".claude" / "plugins" / "synced" / "kurulus_hesap"
        (kok / "theaipanel" / ".claude-plugin").mkdir(parents=True)
        (kok / "manifest.json").write_text(json.dumps({"plugins": [{"name": "theaipanel"}]}))
        bildirim = kok / "theaipanel" / ".claude-plugin" / "plugin.json"
        bildirim.write_text(json.dumps({"name": "theaipanel", "version": "0.12.1"}))
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("Claude hesabınızdaki eklenti (theaipanel, bu bilgisayardaki kopya 0.12.1)", metin)
        self.assertIn("Check for updates", metin)
        self.assertFalse([c for c in self.cagrilar if "plugin" in c], "bu kopya için komut çalıştırılmaz")
        bildirim.write_text(json.dumps({"name": "theaipanel", "version": "0.12.2"}))
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertNotIn("Claude hesabınızdaki eklenti", metin)

    def _kimi(self, kurulu: str, kaynak: str, beceri: str = "---\nname: theaipanel\n---\neski\n"):
        """Kimi masaüstü: kurulu kopya, pazar kaydı ve kaydın gösterdiği kaynak klasör."""
        kok = self.ev.joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon")
        yonetilen = kok.joinpath("runtime", "kimi-code", "home", "plugins", "managed", "theaipanel@theaipanel")
        (yonetilen / "skills" / "theaipanel").mkdir(parents=True)
        (yonetilen / "kimi.plugin.json").write_text(json.dumps({"name": "theaipanel@theaipanel", "version": kurulu}))
        (yonetilen / "skills" / "theaipanel" / "SKILL.md").write_text(beceri, encoding="utf-8")
        kaynak_klasor = self.ev / "Documents" / "kimi" / "tasks" / "x" / "theaipanel"
        (kaynak_klasor / "skills" / "theaipanel").mkdir(parents=True)
        (kaynak_klasor / "kimi.plugin.json").write_text(json.dumps(
            {"name": "theaipanel", "version": kaynak, "mcpServers": {"theaipanel": {"command": "sh"}}}, indent=2))
        (kaynak_klasor / "skills" / "theaipanel" / "SKILL.md").write_text(beceri, encoding="utf-8")
        (kok / "plugin-market" / "theaipanel").mkdir(parents=True)
        (kok / "plugin-market" / "theaipanel" / "theaipanel.json").write_text(json.dumps(
            {"id": "theaipanel", "market": "theaipanel", "sourcePath": str(kaynak_klasor), "pluginVersion": kaynak}))
        return yonetilen, kaynak_klasor

    def test_kimi_desktop_new_layout_is_found_and_the_stale_old_folder_is_not(self):
        # Kimi 3.2.35 (2026-12-24'te görüldü): kurulu kopya managed/<ad>, kaynak kayıttaki originalSource. Eski
        # düzenden kalan <ad>@<pazar> klasörü kayıtta yoksa sayılmaz (0.13.4 onu kurulu sanıp 0.6.4 yazıyordu).
        yeni_beceri = "---\nname: theaipanel\n---\nyeni\n"
        self._venv("theaipanel", "0.12.2", beceri=yeni_beceri)
        self.pipx = {"theaipanel": "0.12.2"}
        eski, _eski_kaynak = self._kimi("0.6.4", "0.6.4")
        kok = self.ev.joinpath("Library", "Application Support", "kimi-desktop", "daimon-share")
        eklentiler = kok.joinpath("daimon", "runtime", "kimi-code", "home", "plugins")
        kurulu = eklentiler / "managed" / "theaipanel"
        kaynak = kok / "plugin-sources" / "theaipanel-plugin" / "personal" / "theaipanel"
        for klasor in (kurulu, kaynak):
            (klasor / "skills" / "theaipanel").mkdir(parents=True)
            (klasor / "kimi.plugin.json").write_text(json.dumps({"name": "theaipanel", "version": "0.12.1"}))
            (klasor / "skills" / "theaipanel" / "SKILL.md").write_text("---\nname: theaipanel\n---\neski\n")
        girdi = {"id": "theaipanel", "root": str(kurulu), "source": "local-path", "originalSource": str(kaynak)}
        (eklentiler / "installed.json").write_text(json.dumps({"version": 1, "plugins": [girdi, {"id": "kimi-pdf"}]}))
        self.assertEqual(guncelle.kimi_masaustu_klasorleri("theaipanel"), [kurulu])
        self.assertEqual(guncelle.kimi_masaustu_eklentileri(), {"theaipanel": "0.12.1"})
        self.assertEqual(guncelle.kimi_kaynaklari(), {"theaipanel": (kaynak, "0.12.1")})
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertNotIn("0.6.4", metin)
        self.assertEqual(json.loads((kaynak / "kimi.plugin.json").read_text())["version"], "0.12.2")
        self.assertEqual((kaynak / "skills" / "theaipanel" / "SKILL.md").read_text(encoding="utf-8"), yeni_beceri)
        self.assertEqual(json.loads((kurulu / "kimi.plugin.json").read_text())["version"], "0.12.1")
        self.assertEqual(json.loads((eski / "kimi.plugin.json").read_text())["version"], "0.6.4")
        # Kayıtta kaynak yazmıyorsa kişisel pazarın kaydına (plugin-market/personal/<ad>.json) bakılır.
        (eklentiler / "installed.json").write_text(json.dumps({"plugins": [{"id": "theaipanel", "root": str(kurulu)}]}))
        self.assertEqual(guncelle.kimi_kaynaklari(), {})
        (kok / "daimon" / "plugin-market" / "personal").mkdir(parents=True)
        (kok / "daimon" / "plugin-market" / "personal" / "theaipanel.json").write_text(json.dumps(
            {"id": "theaipanel", "sourcePath": str(kaynak)}))
        self.assertEqual(guncelle.kimi_kaynaklari(), {"theaipanel": (kaynak, "0.12.2")})

    def test_kimi_source_folder_is_refreshed_and_the_button_is_left_to_the_user(self):
        yeni_beceri = "---\nname: theaipanel\n---\nyeni\n"
        self._venv("theaipanel", "0.12.2", beceri=yeni_beceri)
        self.pipx = {"theaipanel": "0.12.2"}
        yonetilen, kaynak = self._kimi("0.6.4", "0.6.4")
        kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual(kod, 0)
        self.assertEqual((kaynak / "skills" / "theaipanel" / "SKILL.md").read_text(encoding="utf-8"), yeni_beceri)
        bildirim = json.loads((kaynak / "kimi.plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(bildirim["version"], "0.12.2")
        self.assertEqual(bildirim["mcpServers"], {"theaipanel": {"command": "sh"}})     # başka alan değişmez
        # Kimi'nin kurulu kopyasına dokunulmaz: onu Kimi, Update düğmesiyle kaynak klasörden kendisi kopyalar.
        self.assertEqual(json.loads((yonetilen / "kimi.plugin.json").read_text())["version"], "0.6.4")
        self.assertIn("eski", (yonetilen / "skills" / "theaipanel" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("Update'e basın", metin)
        self.assertNotIn("güncelleyemedikleri", metin)
        self.assertFalse(list(kaynak.rglob("*.theaipanel-yeni")))
        # Düğmeye basılana dek ikinci çalıştırma yalnızca hatırlatır.
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}))
        self.assertIn("0.12.2 sürümü hazır", metin)
        self.assertIn("Yapılacak bir şey yok", metin)

    def test_kimi_source_folder_with_someone_elses_skill_is_not_touched(self):
        self._venv("theaipanel", "0.12.2", beceri="---\nname: theaipanel\n---\nyeni\n")
        self.pipx = {"theaipanel": "0.12.2"}
        baska = "---\nname: baska-beceri\n---\nbaşkasının\n"
        _yonetilen, kaynak = self._kimi("0.6.4", "0.6.4", beceri=baska)
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), evet=True)
        self.assertEqual((kaynak / "skills" / "theaipanel" / "SKILL.md").read_text(encoding="utf-8"), baska)
        self.assertIn("kaynak klasör bulunamadı", metin)

    def test_not_installed_with_pipx_gets_a_hint(self):
        self.pipx = {}
        (self.bin / "theaipanel").write_text("#!/bin/sh\n")
        (self.bin / "theaipanel").chmod(0o755)
        _kod, metin = self._calistir(getir=_pypi({"theaipanel": "0.12.2"}), sadece_bak=True)
        self.assertIn("pipx ile kurulmamış", metin)
        self.assertIn("pip install -U theaipanel", metin)


class TestKomutSatiri(unittest.TestCase):
    def test_cli_refuses_without_a_terminal_unless_yes_or_check(self):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(sys.stdin, "isatty", return_value=False), \
                mock.patch.object(guncelle, "calistir", return_value=0) as calistir:
            self.assertEqual(cli.main(["update"]), 2)
            calistir.assert_not_called()
            self.assertEqual(cli.main(["update", "--check"]), 0)
            self.assertEqual(cli.main(["update", "--yes"]), 0)
        self.assertIn("theaipanel update --check", out.getvalue())
        self.assertEqual(calistir.call_args.kwargs, {"sadece_bak": False, "evet": True})

    def test_workers_update_uses_the_shared_core(self):
        from theaipanel import cekirdek
        self.assertIs(cekirdek.guncelle, guncelle.calistir)
        from theaiworkers import cli as wcli
        with mock.patch.object(cekirdek, "guncelle", return_value=0) as g, \
                mock.patch.object(sys.stdin, "isatty", return_value=True):
            self.assertEqual(wcli.main(["update", "--check"], girdi=lambda _s: "h"), 0)
        self.assertTrue(g.call_args.kwargs["sadece_bak"])


if __name__ == "__main__":
    unittest.main()
