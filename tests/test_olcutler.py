"""Paketle gelen ölçütler: yapıları, seçim listeleri ve siz seçmedikçe `genel` kalması."""
import contextlib
import io
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from theaipanel import cli, config
from tests.test_ui_sunucu import SunucuTabani

KOK = pathlib.Path(__file__).resolve().parents[1]
PAKET = ("akademik", "genel", "robot-izi", "teknik-rehber")


class Olcutler(unittest.TestCase):
    def test_packaged_rubrics_share_the_same_structure(self):
        self.assertEqual(tuple(sorted(p.stem for p in config.RUBRICS_DIR.glob("*.md"))), PAKET)
        for ad in PAKET:
            with self.subTest(olcut=ad):
                metin = (config.RUBRICS_DIR / f"{ad}.md").read_text(encoding="utf-8")
                self.assertTrue(metin.startswith(f"# Ölçüt: {ad}\n\n"))
                basliklar = re.findall(r"(?m)^## (.+)$", metin)
                self.assertEqual(basliklar[-1], "Notlar")
                self.assertEqual([b.split(".")[0] for b in basliklar[:-1]],
                                 [str(i + 1) for i in range(len(basliklar) - 1)])
                self.assertIn("Görev tanımındaki başarısızlık ölçütlerinden biri gerçekleşiyor mu?", metin)
                self.assertIn("kapsam dışı saydığı şeyleri eksik sayma", metin)

    def test_english_names_lead_to_the_same_files(self):
        for ad, hedef in (("general", "genel"), ("academic", "akademik"), ("technical-guide", "teknik-rehber"),
                          ("natural-voice", "robot-izi")):
            self.assertEqual(config.find_rubric(ad), config.find_rubric(hedef))
            self.assertNotIn(ad, config.shown_rubric_names())

    def test_robot_izi_judges_the_wording_and_never_who_wrote_it(self):
        metin = " ".join((config.RUBRICS_DIR / "robot-izi.md").read_text(encoding="utf-8").split())
        for kural in ("Metni kimin ya da neyin yazdığına karar verme",         # yapay zekâ dedektörü değildir
                      "Somut ayrıntı eksikse uydurma",
                      "Anlamı, sayıları, adları, kesinlik derecesini",
                      "Yazarın kendi sesini koru",
                      "tek bir iz tek başına bulgu değildir"):
            self.assertIn(kural, metin)
        kilavuz = (KOK / "docs" / "kilavuz.md").read_text(encoding="utf-8")
        self.assertIn("yapay zekâ dedektörü değildir", kilavuz)

    def test_users_own_rubric_with_the_same_name_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            kendi = pathlib.Path(tmp) / "akademik.md"
            kendi.write_text("# Benim\n", encoding="utf-8")
            with mock.patch.object(config, "USER_RUBRICS_DIR", pathlib.Path(tmp)):
                self.assertEqual(config.find_rubric("akademik"), kendi)
                self.assertEqual(config.shown_rubric_names().count("akademik"), 1)

    def test_skills_tell_the_agent_never_to_switch_on_its_own(self):
        for yol in ("src/theaipanel/veri/beceri/SKILL.md", "plugin/skills/theaipanel/SKILL.md", "agensi/theaipanel/SKILL.md"):
            metin = " ".join((KOK / yol).read_text(encoding="utf-8").split())
            self.assertIn("`akademik`", metin)
            self.assertIn("`teknik-rehber`", metin)
            self.assertIn("`robot-izi`", metin)
            self.assertIn("never switch the rubric on your own", metin)


class Secim(SunucuTabani):
    def test_every_surface_offers_them_and_the_chosen_one_is_recorded(self):
        self.assertEqual(self.istek("GET", "/api/olcutler")[1]["olcutler"][:len(PAKET)], list(PAKET))
        ad = self.istek("POST", "/api/calismalar", {"ad": "tez", "metin": "Çay.\n", "brief": "# B\n"})[1]["ad"]
        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti):
            kod = cli.main(["--config", str(self.tmp / "config.yaml"), "review", ad, "--rubric", "akademik", "--yes"])
        self.assertEqual(kod, 0, cikti.getvalue())
        girdiler = self.works / ad / "tur-01"
        self.assertTrue(list((self.works / ad).rglob("rubric-akademik.md")) or "akademik" in
                        (self.works / ad / "run.json").read_text(encoding="utf-8"), list(girdiler.iterdir()))


class YayinAkislari(unittest.TestCase):
    def test_npm_packages_are_installed_without_their_scripts(self):
        # Yayın yetkisi (id-token) olan işte bir bağımlılığın kurulum betiği çalışmasın.
        for yol in sorted((KOK / ".github" / "workflows").glob("*.yml")):
            for satir in re.findall(r"npm (?:ci|install|i)\b.*", yol.read_text(encoding="utf-8")):
                with self.subTest(dosya=yol.name):
                    self.assertIn("--ignore-scripts", satir)
        self.assertEqual((KOK / ".github/workflows/yayin-vscode.yml").read_text(encoding="utf-8").count("npm ci --ignore-scripts"), 3)


if __name__ == "__main__":
    unittest.main()
