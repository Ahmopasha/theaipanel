"""README'nin ilk ekranı, kullanım kılavuzu, İngilizce sayfa ve ilk izlenim formu (0.12.3.3).

README kısa kalmalı; ayrıntılar docs/kilavuz.md'de durur. Bu testler taşınan içeriğin kaybolmadığını, bağlantıların
var olan dosyalara gittiğini ve ilk izlenim formunun tek soruluk kaldığını denetler.
"""
from __future__ import annotations

import pathlib
import re
import unittest

import yaml

KOK = pathlib.Path(__file__).resolve().parent.parent
DEPO = "https://github.com/Ahmopasha/theaipanel"


def oku(*parcalar: str) -> str:
    return KOK.joinpath(*parcalar).read_text(encoding="utf-8")


def depo_baglantilari(metin: str) -> list[str]:
    """Metindeki, bu deponun main dalındaki dosyalara giden bağlantıların depo içi yolları."""
    yollar = re.findall(re.escape(DEPO) + r"/blob/main/([^)#\s]+)", metin)
    yollar += re.findall(r"raw\.githubusercontent\.com/Ahmopasha/theaipanel/main/([^)#\s]+)", metin)
    return yollar


class TestBeniOku(unittest.TestCase):
    def test_readme_kisa_kalir(self):
        # 0.12.3.2'de 413 satırdı; iki dış inceleme ilk ekranın el kitabına dönüştüğünü yazdı.
        self.assertLessEqual(len(oku("README.md").splitlines()), 160)

    def test_ilk_ekranda_gorsel_deneme_ve_olcum_var(self):
        bas = "\n".join(oku("README.md").splitlines()[:60])
        self.assertIn("docs/img/karar-karti-gercek.png", bas)
        self.assertIn("pipx install theaipanel", bas)
        self.assertIn("theaipanel demo", bas)          # 0.13.0: ilk deneme tek komut
        self.assertIn("docs/tek-model-ve-panel.md", bas)
        self.assertIn("README.en.md", bas)

    def test_olcum_ozeti_panelin_kotu_oldugu_yeri_de_soyler(self):
        for dosya, ifadeler in (("README.md", ("belirgin biçimde artırmadı", "yeni bir hata girdi", "5 model çağrısı")),
                                ("README.en.md", ("did not raise that number", "a new error entered", "5 model calls"))):
            metin = oku(dosya)
            for ifade in ifadeler:
                self.assertIn(ifade, metin, dosya)

    def test_baglantilar_var_olan_dosyalara_gider(self):
        for dosya in ("README.md", "README.en.md", "docs/kilavuz.md"):
            yollar = depo_baglantilari(oku(dosya))
            self.assertTrue(yollar, dosya)
            for yol in yollar:
                self.assertTrue((KOK / yol).exists(), f"{dosya}: {yol}")

    def test_kilavuz_basliklari_readme_baglantilariyla_eslesir(self):
        kilavuz = oku("docs", "kilavuz.md")
        basliklar = set()
        for satir in kilavuz.splitlines():
            if satir.startswith("#"):
                ad = satir.lstrip("#").strip().lower()
                basliklar.add(re.sub(r"[^\w\- ]", "", ad).replace(" ", "-"))
        istenen = re.findall(r"docs/kilavuz\.md#([^)\s]+)", oku("README.md"))
        istenen += re.findall(r"\]\(#([^)\s]+)\)", kilavuz)
        self.assertGreaterEqual(len(istenen), 9)
        for capa in istenen:
            self.assertIn(capa, basliklar)

    def test_readmeden_tasinan_bolumler_kilavuzda(self):
        kilavuz = oku("docs", "kilavuz.md")
        for baslik in ("## Kurulum ve ilk deneme", "## Web arayüzü", "## Ajan araçlarından kullanmak: beceri (Skill) ve MCP",
                       "### VS Code", "## Yerel modeller (Ollama)", "## Komutlar", "## Yapılandırma",
                       "## Dil ve platformlar", "## Bilgisayarınızda kapladığı yer"):
            self.assertIn("\n" + baslik + "\n", kilavuz)
        for ifade in ("theaipanel new yedek --showcase", "**Güncellemek:** `theaipanel update`", "**Kim ne yaptı:**",
                      "/plugin install theaipanel@ahmopasha", "theaipanel ollama pull qwen3:14b",
                      "| `theaipanel uninstall [--tools ...]", "gorev: imla", "**görev tanımı** (brief)",
                      "`~/theaipanel-calismalar/.cop/`"):
            self.assertIn(ifade, kilavuz)

    def test_gorsel_dosyasi_png(self):
        veri = (KOK / "docs" / "img" / "karar-karti-gercek.png").read_bytes()
        self.assertEqual(veri[:8], b"\x89PNG\r\n\x1a\n")
        self.assertLess(len(veri), 600_000)


class TestIlkIzlenimFormu(unittest.TestCase):
    def setUp(self):
        self.klasor = KOK / ".github" / "ISSUE_TEMPLATE"
        self.form = yaml.safe_load((self.klasor / "ilk-izlenim.yml").read_text(encoding="utf-8"))

    def test_tek_soru(self):
        sorular = [b for b in self.form["body"] if b["type"] != "markdown"]
        self.assertEqual(len(sorular), 1)
        self.assertEqual(sorular[0]["type"], "textarea")
        self.assertTrue(sorular[0]["validations"]["required"])

    def test_iki_dilli_ve_metin_paylasmama_uyarisi(self):
        self.assertIn(" / ", self.form["name"])
        aciklama = next(b for b in self.form["body"] if b["type"] == "markdown")["attributes"]["value"]
        self.assertIn("paylaşmayın", aciklama)
        self.assertIn("do not paste", aciklama)

    def test_hata_formu_yerinde_ve_bos_bildirim_kapali(self):
        self.assertTrue((self.klasor / "hata.yml").is_file())
        ayar = yaml.safe_load((self.klasor / "config.yml").read_text(encoding="utf-8"))
        self.assertIs(ayar["blank_issues_enabled"], False)

    def test_readmeler_forma_baglanir(self):
        for dosya in ("README.md", "README.en.md"):
            self.assertIn(DEPO + "/issues/new?template=ilk-izlenim.yml", oku(dosya), dosya)


if __name__ == "__main__":
    unittest.main()
