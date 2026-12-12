"""Ayarlar API'si: rolleri tarayıcıdan düzenleme; doğrulama, yedek, diğer anahtarların korunması."""
import copy
import json
import pathlib
import sys

import yaml

from tests.test_ui_sunucu import SunucuTabani
from theaipanel.ui import ayarlar


class TestAyarlar(SunucuTabani):
    def setUp(self):
        super().setUp()
        ayarlar._api_onbellek.clear()
        cfg_path = self.tmp / "config.yaml"
        metin = cfg_path.read_text(encoding="utf-8") + (
            f"bins: {{claude: {sys.executable}, codex: {sys.executable}, agy: null}}\n"
            "data_guard: {enabled: true, patterns: [OZEL-DESEN]}\n"
            "timeouts: {reviewer: 1234, editor: 1500, reviser: 1500}\n")
        cfg_path.write_text(metin, encoding="utf-8")
        self.uyg.yapilandirmayi_yenile(cfg_path)
        self.cfg_path = cfg_path

    def gecerli(self):
        kod, veri, _ = self.istek("GET", "/api/ayarlar")
        self.assertEqual(kod, 200)
        return veri

    def test_get_lists_adapters_and_current_roles(self):
        v = self.gecerli()
        adlar = {a["ad"]: a for a in v["adaptorler"]}
        self.assertTrue(adlar["sahte"]["kurulu"])
        self.assertTrue(adlar["claude"]["kurulu"])
        self.assertTrue(adlar["claude"]["revizor_olabilir"])
        self.assertTrue(adlar["codex"]["revizor_olabilir"])      # metin çıktılı revizör (Y12)
        self.assertEqual(adlar["codex"]["efor_anahtari"], "reasoning_effort")
        self.assertIn("ultra", adlar["codex"]["yasak_eforlar"])
        self.assertEqual(len(v["ayarlar"]["reviewers"]), 3)
        self.assertEqual(v["ayarlar"]["reviser"]["adapter"], "sahte")
        self.assertEqual(v["yol"], str(self.cfg_path))

    def test_put_writes_roles_keeps_other_keys_and_backs_up(self):
        v = self.gecerli()["ayarlar"]
        v["reviewers"] = [{"id": "hakem-claude", "adapter": "claude", "model": "claude-opus-5-5", "effort": "high",
                           "enabled": True},
                          {"id": "hakem-codex", "adapter": "codex", "model": None, "effort": "high", "enabled": True}]
        v["editor"] = {"adapter": "claude", "model": None, "effort": "medium"}
        v["reviser"] = {"adapter": "claude", "model": None, "effort": None}
        v["holdout"] = {"adapter": "sahte", "model": None, "effort": None, "enabled": False}
        v.update(max_rounds=4, min_reviewers=2, gate="manual")
        eski = self.cfg_path.read_text(encoding="utf-8")
        kod, r, _ = self.istek("PUT", "/api/ayarlar", {"ayarlar": v})
        self.assertEqual(kod, 200, r)
        yazilan = yaml.safe_load(self.cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(yazilan["reviewers"][1], {"id": "hakem-codex", "adapter": "codex", "reasoning_effort": "high",
                                                   "enabled": True})
        self.assertEqual(yazilan["reviser"], {"adapter": "claude", "edit": True})
        self.assertEqual(yazilan["holdout"], {"adapter": "sahte", "enabled": False})
        self.assertEqual(yazilan["data_guard"]["patterns"], ["OZEL-DESEN"])
        self.assertEqual(yazilan["timeouts"]["reviewer"], 1234)
        self.assertEqual(yazilan["works_dir"], str(self.works))
        self.assertEqual((self.tmp / "config.yaml.bak").read_text(encoding="utf-8"), eski)
        self.assertEqual(self.uyg.cfg["max_rounds"], 4, "sunucu yapilandirmayi yeniden yukler")
        self.assertNotIn("report_language", r["ayarlar"])
        self.assertEqual(oct(self.cfg_path.stat().st_mode & 0o777), "0o600")
        kayit = json.loads((self.tmp / "ayar-gunlugu.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((kayit["olay"], kayit["kaynak"]), ("ayarlar_kaydedildi", "arayuz"))
        self.assertIn("max_rounds", kayit["degisen"])
        self.assertNotIn("works_dir", kayit["degisen"])

    def test_reviewer_task_is_saved_and_offered(self):
        v = self.gecerli()
        self.assertEqual([g["ad"] for g in v["hakem_gorevleri"]], ["", "imla"])
        self.assertIn("Türkçe yazım", v["hakem_gorevleri"][1]["etiket"])
        a = v["ayarlar"]
        a["reviewers"][0]["gorev"] = "imla"
        kod, r, _ = self.istek("PUT", "/api/ayarlar", {"ayarlar": a})
        self.assertEqual(kod, 200, r)
        yazilan = yaml.safe_load(self.cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(yazilan["reviewers"][0]["gorev"], "imla")
        self.assertNotIn("gorev", yazilan["reviewers"][1], "görevsiz hakeme anahtar yazılmaz")
        self.assertEqual(r["ayarlar"]["reviewers"][0]["gorev"], "imla")
        a["reviewers"][0]["gorev"] = "baska"
        kod, r, _ = self.istek("PUT", "/api/ayarlar", {"ayarlar": a})
        self.assertEqual(kod, 422)
        self.assertEqual(r.get("alan"), "reviewers.0.gorev")

    def test_cli_adapters_have_no_model_list_note(self):
        kod, veri, _ = self.istek("GET", "/api/ayarlar")
        codex = {a["ad"]: a for a in veri["adaptorler"]}["codex"]
        self.assertIsNone(codex["model_listesi_notu"])

    def test_newly_chosen_installed_cli_is_found_on_save(self):
        """Editör olarak yeni seçilen, PATH'te kurulu ama bins'te olmayan CLI (ör. kimi) kaydedilebilmeli."""
        import shutil
        from unittest import mock
        gercek = shutil.which
        v = self.gecerli()["ayarlar"]
        v["editor"] = {"adapter": "kimi", "model": None, "effort": "high"}
        with mock.patch("shutil.which", lambda ad, *a, **k: sys.executable if ad == "kimi" else gercek(ad, *a, **k)):
            kod, r, _ = self.istek("PUT", "/api/ayarlar", {"ayarlar": v})
        self.assertEqual(kod, 200, r)
        self.assertEqual(yaml.safe_load(self.cfg_path.read_text(encoding="utf-8"))["editor"]["adapter"], "kimi")

    def test_codex_reviser_with_effort_is_saved(self):
        v = self.gecerli()["ayarlar"]
        v["reviser"] = {"adapter": "codex", "model": None, "effort": "high"}
        kod, r, _ = self.istek("PUT", "/api/ayarlar", {"ayarlar": v})
        self.assertEqual(kod, 200, r)
        yazilan = yaml.safe_load(self.cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(yazilan["reviser"], {"adapter": "codex", "reasoning_effort": "high", "edit": True})

    def test_codex_effort_offered_as_dropdown_choices(self):
        kod, veri, _ = self.istek("GET", "/api/ayarlar")
        codex = {a["ad"]: a for a in veri["adaptorler"]}["codex"]
        self.assertEqual(codex["eforlar"], ["low", "medium", "high", "xhigh", "max"])
        self.assertIn("ultra", codex["yasak_eforlar"])

    def test_invalid_settings_are_rejected_with_field(self):
        temel = self.gecerli()["ayarlar"]
        durumlar = [
            ("reviewers", lambda v: v.update(reviewers=[])),
            ("reviewers.0.adapter", lambda v: v["reviewers"][0].update(adapter="xyz")),
            ("reviewers.0.adapter", lambda v: v["reviewers"][0].update(adapter="agy")),          # kurulu degil
            ("reviser.adapter", lambda v: v.update(reviser={"adapter": "agy"})),                     # kurulu degil
            ("reviewers.1.id", lambda v: v["reviewers"][1].update(id=v["reviewers"][0]["id"])),
            ("reviewers.0.id", lambda v: v["reviewers"][0].update(id="../x")),
            ("reviewers.0.model", lambda v: v["reviewers"][0].update(model="kotu model; rm")),
            ("reviewers.0.effort", lambda v: v["reviewers"][0].update(adapter="claude", effort="ultra-max")),
            ("reviewers.0.effort", lambda v: v["reviewers"][0].update(adapter="codex", effort="ultra")),
            ("max_rounds", lambda v: v.update(max_rounds=True)),
            ("max_rounds", lambda v: v.update(max_rounds=99)),
            ("min_reviewers", lambda v: v.update(min_reviewers=9)),
            ("gate", lambda v: v.update(gate="bazen")),
            ("reviewers.0.model", lambda v: v["reviewers"][0].update(model="--dangerously-skip-permissions")),
            ("reviewers.0.id", lambda v: v["reviewers"][0].update(id="..")),
            ("reviewers.0.enabled", lambda v: v["reviewers"][0].update(enabled="false")),
            ("editor.adapter", lambda v: v.update(editor={"adapter": ""})),
            ("holdout.adapter", lambda v: v.update(holdout={"adapter": "agy", "enabled": True})),
        ]
        once = self.cfg_path.read_text(encoding="utf-8")
        for alan, degistir in durumlar:
            with self.subTest(alan=alan):
                v = copy.deepcopy(temel)
                degistir(v)
                kod, r, _ = self.istek("PUT", "/api/ayarlar", {"ayarlar": v})
                self.assertEqual(kod, 422, r)
                self.assertEqual(r.get("alan"), alan, r)
        self.assertEqual(self.cfg_path.read_text(encoding="utf-8"), once, "gecersiz istek dosyaya dokunmaz")
        self.assertFalse(pathlib.Path(str(self.cfg_path) + ".bak").exists())

    def test_put_requires_origin_and_token(self):
        v = self.gecerli()["ayarlar"]
        self.assertEqual(self.istek("PUT", "/api/ayarlar", {"ayarlar": v}, origin=False)[0], 403)
        self.assertEqual(self.istek("PUT", "/api/ayarlar", {"ayarlar": v}, cerez=False)[0], 403)

    def test_partial_setup_and_disabled_uninstalled_holdout_can_be_saved(self):
        v = self.gecerli()["ayarlar"]
        v["editor"] = None
        v["reviser"] = None
        v["holdout"] = {"adapter": "agy", "model": None, "effort": None, "enabled": False}   # agy kurulu degil
        kod, r, _ = self.istek("PUT", "/api/ayarlar", {"ayarlar": v})
        self.assertEqual(kod, 200, r)
        yazilan = yaml.safe_load(self.cfg_path.read_text(encoding="utf-8"))
        self.assertNotIn("editor", yazilan)
        self.assertEqual(yazilan["holdout"], {"adapter": "agy", "enabled": False})
        self.assertFalse(self.istek("GET", "/api/durum")[1]["rol_tanimli"])
        bak = pathlib.Path(str(self.cfg_path) + ".bak")
        self.assertEqual(oct(bak.stat().st_mode & 0o777), "0o600", "yedek de yalnizca kullaniciya acik")

    def test_get_path_matches_put_target(self):
        self.assertEqual(self.gecerli()["yol"], str(self.cfg_path))


class TestModelListeleri(SunucuTabani):
    def test_every_adapter_has_model_list_and_embedded_effort(self):
        from unittest import mock
        from theaipanel.adapters.agy import AgyAdapter
        from theaipanel.ui import ayarlar
        ayarlar._model_onbellek.clear()
        self.uyg.cfg["bins"] = dict(self.uyg.cfg.get("bins") or {}, agy=sys.executable)
        with mock.patch.object(AgyAdapter, "list_models", return_value=[("gemini-4-neon-high", "Gemini 4 Neon (High)"),
                                                                        ("gemini-4-x", "Gemini 4 X")]):
            v = self.istek("GET", "/api/ayarlar")[1]
        adlar = {a["ad"]: a for a in v["adaptorler"]}
        for ad in ("claude", "codex", "kimi", "agy"):
            with self.subTest(ad=ad):
                self.assertIsInstance(adlar[ad]["modeller"], list)
                self.assertTrue(adlar[ad]["modeller"], "her adaptorde en az bir model")
        self.assertEqual(adlar["agy"]["model_listesi_kaynagi"], "cli")
        self.assertEqual(adlar["codex"]["model_listesi_kaynagi"], "paket")
        agy = {m[0]: m[2] for m in adlar["agy"]["modeller"]}
        self.assertEqual(agy["gemini-4-neon-high"], "high")
        self.assertIsNone(agy["gemini-4-x"])
        self.assertIn("gpt-6.2-sol", [m[0] for m in adlar["codex"]["modeller"]])
        self.assertTrue(all(m[2] is None for m in adlar["claude"]["modeller"]))
        ayarlar._model_onbellek.clear()

