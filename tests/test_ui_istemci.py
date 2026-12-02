"""Yerel web arayüzünün statik dosyaları ve içerik güvenliği sözleşmesi."""
import pathlib
import re
import unittest
from html.parser import HTMLParser


STATIK = pathlib.Path(__file__).resolve().parents[1] / "src" / "theaipanel" / "ui" / "static"
DOSYALAR = ("index.html", "app.js", "style.css")


class HtmlDenetimi(HTMLParser):
    def __init__(self):
        super().__init__()
        self.yasaklar = []
        self.betik_icinde = False

    def handle_starttag(self, tag, attrs):
        alanlar = dict(attrs)
        if tag == "script":
            self.betik_icinde = True
            if not alanlar.get("src"):
                self.yasaklar.append("satir ici script")
        if tag == "style":
            self.yasaklar.append("satir ici style")
        self.yasaklar.extend(ad for ad in alanlar if ad == "style" or ad.startswith("on"))

    def handle_endtag(self, tag):
        if tag == "script":
            self.betik_icinde = False

    def handle_data(self, data):
        if self.betik_icinde and data.strip():
            self.yasaklar.append("script icerigi")


class TestUiIstemci(unittest.TestCase):
    def oku(self, dosya):
        return (STATIK / dosya).read_text(encoding="utf-8")

    def test_statik_dosyalar_var(self):
        for dosya in DOSYALAR:
            with self.subTest(dosya=dosya):
                self.assertTrue(self.oku(dosya).strip())

    def test_javascript_yasak_dom_ve_kod_calistirma_apilerini_kullanmaz(self):
        yasak = (r"\b(?:innerHTML|outerHTML|insertAdjacentHTML)\b|"
                 r"\bdocument\s*\.\s*write(?:ln)?\b|\beval\s*\(|\bnew\s+Function\b")
        self.assertNotRegex(self.oku("app.js"), yasak)

    def test_html_csp_ile_uyumlu(self):
        denetim = HtmlDenetimi()
        denetim.feed(self.oku("index.html"))
        denetim.close()
        self.assertEqual(denetim.yasaklar, [])

    def test_statik_dosyalar_dis_url_kullanmaz(self):
        for dosya in DOSYALAR:
            with self.subTest(dosya=dosya):
                self.assertNotRegex(self.oku(dosya), r"(?i)https?://|(?:[=(:]\s*['\"]|url\(\s*)//")

    def sozluk_anahtarlari(self, kaynak):
        sozluk = re.search(r"(?ms)^const T = \{\n(.*?)^\};", kaynak)
        self.assertIsNotNone(sozluk)
        anahtarlar = {}
        for dil in ("tr", "en"):
            with self.subTest(dil=dil):
                bolum = re.search(rf"(?ms)^  {dil}: \{{\n(.*?)^  \}},", sozluk[1])
                self.assertIsNotNone(bolum)
                satirlar = bolum[1].splitlines()
                bulunan = re.findall(r"(?m)^    (\w+): .+,\s*$", bolum[1])
                self.assertTrue(bulunan)
                self.assertEqual(len(satirlar), len(bulunan))
                self.assertEqual(len(bulunan), len(set(bulunan)))
                anahtarlar[dil] = set(bulunan)
        return anahtarlar

    def test_iki_dilin_sozluk_anahtarlari_ayni(self):
        anahtarlar = self.sozluk_anahtarlari(self.oku("app.js"))
        self.assertEqual(anahtarlar["tr"], anahtarlar["en"])

    def test_yazi_anahtarlari_iki_sozlukte_de_var(self):
        kaynak = self.oku("app.js")
        anahtarlar = self.sozluk_anahtarlari(kaynak)
        kullanilan = {anahtar for _, anahtar in re.findall(r"""\byazi\s*\(\s*(['"])(.*?)\1\s*\)""", kaynak)}
        self.assertTrue(kullanilan)
        for dil, sozluk in anahtarlar.items():
            with self.subTest(dil=dil):
                self.assertEqual(kullanilan - sozluk, set())

    def test_belirtec_akisi_kaynakta_var(self):
        kaynak = self.oku("app.js")
        for kalip in (
            r"\blocation\.hash\b",
            r"""\.startsWith\(\s*['"]#t=['"]\s*\)""",
            r"\bsessionStorage\.setItem\s*\(",
            r"\bsessionStorage\.getItem\s*\(",
            r"\bhistory\.replaceState\s*\(",
            r"""['"]X-Theaipanel-Belirtec['"]\s*:""",
        ):
            with self.subTest(kalip=kalip):
                self.assertRegex(kaynak, kalip)
        self.assertNotRegex(kaynak, r"""(?i)['"]X-Theaipanel['"]""")
