"""Yerel web arayüzünün statik dosyaları ve içerik güvenliği sözleşmesi."""
import pathlib
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser


STATIK = pathlib.Path(__file__).resolve().parents[1] / "src" / "theaipanel" / "ui" / "static"
# Arayüz betiği tarayıcının kendi ES modülleri (derleme adımı yok); bağımlılık sırasıyla.
MODULLER = ("metinler.js", "dom.js", "markdown.js", "temel.js", "ortak.js", "secim.js", "karar.js", "son-taslak.js", "performans.js",
            "ayar.js", "yerel.js", "app.js")
DOSYALAR = ("index.html", "style.css") + MODULLER
NODE = shutil.which("node")

# İstemci davranışlarını gerçek CLI veya sunucu açmadan çalıştıran küçük DOM taklidi.
SAHTE_TARAYICI = """
const assert = require("node:assert/strict");
class Dugum {
  constructor(tur) {
    this.tur = tur;
    this.children = [];
    this.dataset = {};
    this.nitelikler = new Map();
    this.olaylar = new Map();
    this.disabled = false;
    this.textContent = "";
    this.deger = "";
    this.className = "";
    this.classList = {
      add: (sinif) => { this.className += " " + sinif; },
      replace: (onceki, yeni) => {
        this.className = this.className.split(" ").map((sinif) => sinif === onceki ? yeni : sinif).join(" ");
      },
    };
  }
  get options() { return this.tur === "select" ? this.children : undefined; }
  get firstElementChild() { return this.children.find((cocuk) => typeof cocuk !== "string"); }
  get nextSibling() {
    const kardesler = this.ebeveyn?.children ?? [];
    const sonraki = kardesler[kardesler.indexOf(this) + 1];
    return sonraki && typeof sonraki === "object" ? sonraki : {textContent: ""};
  }
  get value() {
    return this.options && !this.options.some((secenek) => secenek.value === this.deger) ? "" : this.deger;
  }
  set value(deger) { this.deger = deger; }
  append(...dugumler) {
    for (const dugum of dugumler) if (typeof dugum !== "string") dugum.ebeveyn = this;
    this.children.push(...dugumler);
  }
  prepend(dugum) {
    dugum.remove();
    dugum.ebeveyn = this;
    this.children.unshift(dugum);
  }
  replaceChildren(...dugumler) { this.children = []; this.append(...dugumler); }
  remove() {
    if (this.ebeveyn) this.ebeveyn.children = this.ebeveyn.children.filter((dugum) => dugum !== this);
  }
  setAttribute(ad, deger) { this.nitelikler.set(ad, deger); }
  removeAttribute(ad) { this.nitelikler.delete(ad); }
  querySelector(secici) {
    if (/^[a-z0-9]+$/.test(secici)) return dugumBul(this, (dugum) => dugum.tur === secici);
    if (secici.startsWith("[name=")) return dugumBul(this, (dugum) => dugum.name === secici.slice(6, -1));
    assert.equal(secici, "button[type=submit]");
    return dugumBul(this, (dugum) => dugum.tur === "button" && dugum.type === "submit");
  }
  reportValidity() { return true; }
  closest(secici) {
    if (secici !== "button" && secici !== ".madde button") return null;
    let tus = null;
    for (let dugum = this; dugum && !tus; dugum = dugum.ebeveyn) if (dugum.tur === "button") tus = dugum;
    if (!tus || secici === "button") return tus;
    for (let dugum = tus.ebeveyn; dugum; dugum = dugum.ebeveyn) if (dugum.className.split(" ").includes("madde")) return tus;
    return null;
  }
  contains(hedef) {
    for (let dugum = hedef; dugum; dugum = dugum.ebeveyn) if (dugum === this) return true;
    return false;
  }
  get form() {
    for (let dugum = this.ebeveyn; dugum; dugum = dugum.ebeveyn) if (dugum.tur === "form") return dugum;
    return null;
  }
  requestSubmit(tus) { return this.tetikle("submit", {submitter: tus}); }
  addEventListener(ad, isleyici) {
    if (!this.olaylar.has(ad)) this.olaylar.set(ad, []);
    this.olaylar.get(ad).push(isleyici);
  }
  async tetikle(ad, ek = {}) {
    const olay = {preventDefault() {}, target: this, ...ek};
    for (const isleyici of this.olaylar.get(ad) ?? []) await isleyici(olay);
    await this.ebeveyn?.tetikle(ad, {...ek, target: olay.target});
  }
  focus() {}
}
function dugumBul(dugum, kosul) {
  if (typeof dugum === "string") return;
  if (kosul(dugum)) return dugum;
  for (const cocuk of dugum.children) {
    const bulunan = dugumBul(cocuk, kosul);
    if (bulunan) return bulunan;
  }
}
const alaniBul = (dugum, ad) => dugumBul(dugum, (cocuk) => cocuk.name === ad);
const idler = new Map();
const document = {
  createElement: (tur) => new Dugum(tur),
  createDocumentFragment: () => new Dugum(),
  getElementById(id) {
    if (!idler.has(id)) idler.set(id, new Dugum());
    return idler.get(id);
  },
  documentElement: {},
  body: new Dugum("body"),
  querySelector() { return null; },
  addEventListener() {},
  removeEventListener() {},
};
const window = {addEventListener() {}};
const location = {hash: ""};
const sessionStorage = {getItem() { return null; }};
"""


class HtmlDenetimi(HTMLParser):
    def __init__(self):
        super().__init__()
        self.yasaklar = []
        self.betik_icinde = False
        self.nav_icinde = False
        self.menu = []

    def handle_starttag(self, tag, attrs):
        alanlar = dict(attrs)
        if tag == "script":
            self.betik_icinde = True
            if not alanlar.get("src"):
                self.yasaklar.append("satir ici script")
        if tag == "style":
            self.yasaklar.append("satir ici style")
        if tag == "nav":
            self.nav_icinde = True
        if self.nav_icinde and tag == "a":
            self.menu.append((alanlar.get("id"), alanlar.get("href")))
        self.yasaklar.extend(ad for ad in alanlar if ad == "style" or ad.startswith("on"))

    def handle_endtag(self, tag):
        if tag == "script":
            self.betik_icinde = False
        if tag == "nav":
            self.nav_icinde = False

    def handle_data(self, data):
        if self.betik_icinde and data.strip():
            self.yasaklar.append("script icerigi")


def birlesik_betik() -> str:
    """Modülleri Node'da tek betik olarak çalıştırmak için birleştirir: yerel import satırları düşer, export
    sözcükleri kalkar (tarayıcı aynı kodu modül olarak yükler)."""
    parcalar = []
    for ad in MODULLER:
        metin = (STATIK / ad).read_text(encoding="utf-8")
        metin = re.sub(r'(?m)^import \{[^}]*\} from "\./[\w-]+\.js";\n', "", metin)
        parcalar.append(re.sub(r"(?m)^export (?=const |let |function |async function )", "", metin))
    return "\n".join(parcalar)


class TestUiIstemci(unittest.TestCase):
    def oku(self, dosya):
        if dosya == "app.js":                     # bütün arayüz betiği (bütün modüller)
            return birlesik_betik()
        return (STATIK / dosya).read_text(encoding="utf-8")

    def test_moduller_yalniz_birbirini_ice_aktarir_ve_html_modul_yukler(self):
        for ad in MODULLER:
            with self.subTest(modul=ad):
                metin = (STATIK / ad).read_text(encoding="utf-8")
                for kaynak in re.findall(r'(?m)^import .* from "([^"]+)";', metin):
                    self.assertRegex(kaynak, r"^\./[\w-]+\.js$")
                    self.assertIn(kaynak[2:], MODULLER)
                self.assertNotRegex(metin, r"(?m)^export default|\bimport\s*\(")
        self.assertIn('<script type="module" src="app.js"></script>', (STATIK / "index.html").read_text(encoding="utf-8"))
        if NODE:
            for ad in MODULLER:
                with self.subTest(denetim=ad):
                    sonuc = subprocess.run([NODE, "--check", str(STATIK / ad)], capture_output=True, text=True)
                    self.assertEqual(sonuc.returncode, 0, sonuc.stderr)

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

    def css_kaynagi(self):
        return re.sub(r"/\*.*?\*/", "", self.oku("style.css"), flags=re.S)

    def test_css_tarayici_yuzeyleri_ve_tasarim_yasaklari(self):
        kaynak = self.css_kaynagi()
        for kalip in (
            r"::selection\s*\{",
            r"\bcaret-color\s*:\s*var\(",
            r":focus-visible\s*\{",
            r"\bscrollbar-color\s*:\s*var\(",
            r"\(prefers-reduced-motion\s*:\s*no-preference\)",
            r"\bfont-variant-numeric\s*:\s*tabular-nums\b",
        ):
            with self.subTest(kalip=kalip):
                self.assertRegex(kaynak, kalip)
        self.assertNotRegex(
            kaynak,
            r"(?i)(?<![\w-])(?:-webkit-)?(?:background-clip\s*:\s*text\b|backdrop-filter\s*:)"
            r"|\bborder-(?:left|right|(?:inline|block)-(?:start|end)|image)(?:-[a-z]+)?\s*:",
        )

    def test_css_belirtecler_rozetler_ve_karar_kartlari(self):
        kaynak = self.css_kaynagi()
        kok = re.search(r"^\s*:root\s*\{([^}]*)\}", kaynak)
        self.assertIsNotNone(kok)
        for ad, deger in {
            "kose-sm": "6px", "kose-md": "8px", "kose-lg": "12px", "kose-hap": "999px",
            "bosluk-xs": "4px", "bosluk-sm": "8px", "bosluk-md": "16px",
            "bosluk-lg": "24px", "bosluk-xl": "40px",
        }.items():
            with self.subTest(ad=ad):
                self.assertRegex(kok[1], rf"--{ad}\s*:\s*{deger}\b")
        self.assertRegex(kok[1], r"--okuma-genisligi\s*:\s*36rem\b")

        for secici, zemin in {
            ".rozet": "zemin", ".durum-bitti": "vurgu-zemin", ".durum-hata": "hata-zemin",
            ".durum-kapida": "uyari-zemin", ".durum-karar_bekliyor": "uyari-zemin",
            ".durum-son_kabul": "uyari-zemin",
        }.items():
            with self.subTest(secici=secici):
                self.assertRegex(kaynak, rf"{re.escape(secici)}\b[^{{]*\{{[^}}]*background:\s*var\(--{zemin}\)")
        self.assertNotRegex(kaynak, r"\.durum-calisiyor\b[^{]*\{[^}]*--(?:vurgu|uyari|hata)\b")
        self.assertRegex(kaynak, r'\.madde\[data-karar="kabul"\]\s*\{[^}]*border-color:\s*var\(--vurgu\)')
        self.assertRegex(kaynak, r'\.madde\[data-karar="ret"\]\s*\{[^}]*color:\s*var\(--soluk\)')

    def test_css_pencere_derinligi_ve_kim_ne_yapti_gorseli(self):
        # DESIGN.md: kenar ve geniş gölge birlikte kullanılmaz. Açık temada gölge, koyu temada yalnızca kenar.
        kaynak = self.css_kaynagi()
        pencere = re.search(r"\.pencere\s*\{([^}]*)\}", kaynak)[1]
        self.assertRegex(pencere, r"border:\s*1px solid var\(--pencere-kenari\)")
        self.assertRegex(pencere, r"box-shadow:\s*var\(--pencere-golgesi\)")
        kok = re.search(r"^\s*:root\s*\{([^}]*)\}", kaynak)[1]
        self.assertRegex(kok, r"--pencere-kenari:\s*transparent")
        koyu = re.search(r"prefers-color-scheme:\s*dark\)\s*\{\s*:root\s*\{([^}]*)\}", kaynak)[1]
        self.assertRegex(koyu, r"--pencere-golgesi:\s*none")
        self.assertRegex(koyu, r"--pencere-kenari:\s*var\(--kenar\)")
        gorsel = re.search(r"\.performans-gorseli\s*\{([^}]*)\}", kaynak)[1]
        self.assertNotIn("background", gorsel)                  # koyu temada beyaz kutu kalmasın

    def test_arsiv_cop_ve_yerel_sayfalari_kendi_satirlarini_kullanir(self):
        kaynak = self.oku("app.js")
        css = self.css_kaynagi()
        # Sütunları liste tanımlar, satırlar subgrid ile alır: içerik uzunluğu sütunları satırdan satıra kaydırmaz.
        for sinif, sutun in ((".arsiv-listesi", "minmax(0, 1fr) auto auto"),
                             (".cop-listesi", "minmax(0, 1fr) auto auto auto"),
                             (".model-listesi", "minmax(0, 1.2fr) 6rem minmax(0, 1.6fr) auto")):
            with self.subTest(sinif=sinif):
                self.assertRegex(css, rf"{re.escape(sinif)}\s*\{{\s*grid-template-columns:\s*{re.escape(sutun)};")
        self.assertRegex(css, r"\.arsiv-satiri, \.cop-satiri, \.model-satiri\s*\{[^}]*grid-template-columns:\s*subgrid")
        self.assertIn('if (calismalar.length) sayfa.append(liste);', kaynak)
        self.assertIn('if (cop.length) sayfa.append(liste);', kaynak)
        yerel = (STATIK / "yerel.js").read_text(encoding="utf-8")
        self.assertIn("async function yerelSayfasi", yerel)
        self.assertNotIn("calisma-satiri", yerel)
        self.assertIn('"ust-bildirimler"', yerel)
        self.assertIn('oge("section", null, "panel")', yerel)
        self.assertIn('"indirme-satiri"', yerel)
        self.assertRegex(css, r"\.ilerleme::-webkit-progress-value\s*\{[^}]*background:\s*var\(--vurgu\)")
        self.assertRegex(css, r"\.indirme-satiri\s*\{[^}]*grid-template-columns:\s*minmax\(0, 1fr\) auto")

    def test_css_etkin_birincil_hover_ve_dar_ekran_hedefleri(self):
        kaynak = self.css_kaynagi()
        seciciler = [
            secici.strip()
            for secici_listesi in re.findall(r"([^{}]+)\{", kaynak)
            for secici in secici_listesi.split(",")
        ]
        self.assertEqual(
            {secici for secici in seciciler if ".birincil" in secici and ":hover" in secici},
            {"a.birincil:hover", "button.birincil:enabled:hover"},
        )
        self.assertRegex(kaynak, r"main:focus\s*\{[^}]*outline:\s*none\b")

        dar = re.search(r"@media\s*\(\s*max-width\s*:\s*40rem\s*\)\s*\{(.*?)^\}", kaynak, flags=re.S | re.M)
        self.assertIsNotNone(dar)
        kurallar = re.findall(r"([^{}]+)\{([^{}]*)\}", dar[1])

        def bildirimler(secici):
            return "\n".join(govde for liste, govde in kurallar if secici in (s.strip() for s in liste.split(",")))

        self.assertNotRegex(bildirimler("a"), r"display\s*:\s*inline-flex\b|min-height\s*:\s*44px\b")
        baglantilar = ("header a", "nav a", "a.birincil", ".calisma-satiri a")
        for secici in baglantilar:
            with self.subTest(secici=secici):
                self.assertRegex(bildirimler(secici), r"display\s*:\s*inline-flex\b")
        for secici in ("button", *baglantilar):
            with self.subTest(secici=secici):
                self.assertRegex(bildirimler(secici), r"min-height\s*:\s*44px\b")
                self.assertRegex(bildirimler(secici), r"min-width\s*:\s*44px\b")

    def sozluk_anahtarlari(self, kaynak):
        sozluk = re.search(r"(?ms)^const T = \{\n(.*?)^\};", kaynak)
        self.assertIsNotNone(sozluk)
        anahtarlar = {}
        for dil in ("tr",):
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

    def test_yalniz_turkce_sozluk_var(self):
        kaynak = self.oku("app.js")
        self.assertEqual(set(self.sozluk_anahtarlari(kaynak)), {"tr"})
        self.assertNotRegex(kaynak, r"(?m)^  en: \{")

    def test_yazi_anahtarlari_iki_sozlukte_de_var(self):
        kaynak = self.oku("app.js")
        anahtarlar = self.sozluk_anahtarlari(kaynak)
        kullanilan = {anahtar for _, anahtar in re.findall(r"""\byazi\s*\(\s*(['"])(.*?)\1\s*\)""", kaynak)}
        self.assertTrue(kullanilan)
        for dil, sozluk in anahtarlar.items():
            with self.subTest(dil=dil):
                self.assertEqual(kullanilan - sozluk, set())

    def test_rehber_ve_ayar_bildirimleri_iki_dilde(self):
        beklenen = {
            "nasil", "rehber_giris", "rehber_roller", "rehber_hakem", "rehber_editor",
            "rehber_revizor", "rehber_son_sinav", "rehber_tur", "rehber_tur_hakem",
            "rehber_tur_editor", "rehber_tur_kapi", "rehber_tur_revizor", "rehber_tur_durma",
            "rehber_tur_son", "rehber_ilk_adimlar", "rehber_ilk_ayarlar", "rehber_ilk_calisma",
            "rehber_ilk_tur", "rehber_ilk_kapi", "rehber_veri", "rehber_veri_notu",
            "rehber_kota", "hakem_kimlik_ornegi", "ozel_model_adi", "modeldeki_efor",
            "oturum_yok", "origin", "ayarlar_kaydedildi",
        }
        for dil, sozluk in self.sozluk_anahtarlari(self.oku("app.js")).items():
            with self.subTest(dil=dil):
                self.assertEqual(beklenen - sozluk, set())

    def test_ana_menude_calismalar_yeni_calisma_ve_yerel_modeller_var(self):
        # Genel Ayarlar menüde yok: ayarlar her çalışmaya özeldir (yeni çalışmanın 2. adımı ve çalışma sayfası).
        # Yerel modeller bilgisayara özgüdür (indirilen modeller bütün çalışmalarda seçilebilir).
        denetim = HtmlDenetimi()
        denetim.feed(self.oku("index.html"))
        denetim.close()
        self.assertEqual(denetim.menu, [("calismalar-baglanti", "#/"), ("yeni-baglanti", "#/yeni"),
                                        ("yerel-baglanti", "#/yerel-modeller"),
                                        ("performans-baglanti", "#/kim-ne-yapti")])
        kaynak = self.oku("app.js")
        self.assertRegex(kaynak, r'\byol === "#/nasil"\) sayfa = nasilSayfasi\(\)')
        self.assertRegex(kaynak, r'baglanti\(yazi\("nasil"\), "#/nasil"\)')

    def test_marka_simgesi_ve_sekme_simgesi(self):
        html = self.oku("index.html")
        self.assertIn('<link rel="icon" href="simge.svg" type="image/svg+xml">', html)
        self.assertRegex(html, r'<a class="marka" href="#/"><img src="simge.svg" alt=""')
        simge = self.oku("simge.svg")
        # Yalnızca şekil: betik, bağlantı ya da dış kaynak yok (tek URL, SVG'nin ad alanı).
        self.assertNotRegex(simge, r"(?i)<script|href|foreignObject|\bon\w+=")
        self.assertEqual(re.findall(r"https?://[^\s\"']+", simge), ["http://www.w3.org/2000/svg"])
        from theaipanel.ui import sunucu
        self.assertEqual(sunucu._STATIK_TURLER[".svg"], "image/svg+xml")
        css = self.css_kaynagi()
        self.assertRegex(css, r"nav a\[aria-current\]\s*\{[^}]*background:\s*var\(--vurgu-zemin\)")
        self.assertRegex(css, r"nav a\s*\{[^}]*text-decoration:\s*none")

    def test_fark_gorunumu_satirlari_isaretler(self):
        self.javascript_calistir("""
          const govde = markdown("Önce\\n\\n```diff\\n--- a/m.md\\n+++ b/m.md\\n@@ -1 +1 @@\\n aynı\\n-eski <b>\\n+yeni\\n```\\n\\n```\\n+düz\\n```");
          const fark = dugumBul(govde, (d) => d.tur === "pre" && d.className === "fark");
          assert.ok(fark, "diff bloğu fark görünümüyle");
          const satirlar = fark.children[0].children.map((d) => [d.className, d.textContent]);
          assert.deepEqual(satirlar, [["fark-dosya", "--- a/m.md"], ["fark-dosya", "+++ b/m.md"],
            ["fark-konum", "@@ -1 +1 @@"], ["fark-ayni", " aynı"], ["fark-sil", "-eski <b>"], ["fark-ekle", "+yeni"]]);
          // Dili yazılmayan kod bloğu düz kalır.
          const duz = dugumBul(govde, (d) => d.tur === "pre" && d.className !== "fark");
          assert.equal(duz.children[0].textContent, "+düz");
        """)
        css = self.css_kaynagi()
        self.assertRegex(css, r"\.fark-ekle\s*\{[^}]*background:\s*var\(--vurgu-zemin\)")
        self.assertRegex(css, r"\.fark-sil\s*\{[^}]*background:\s*var\(--hata-zemin\)")
        self.assertRegex(css, r"\.markdown pre\.fark\s*\{[^}]*white-space:\s*pre-wrap")

    def test_dar_ekranda_tablo_kelimeleri_bolmez_yana_kayar(self):
        css = self.css_kaynagi()
        self.assertRegex(css, r"\.tablo-kutusu\s*\{[^}]*overflow-x:\s*auto")
        self.assertRegex(css, r"\.tablo-kutusu :is\(th, td\)\s*\{[^}]*overflow-wrap:\s*normal")
        self.assertRegex(css, r"\.tablo-kutusu :is\(th, \.tek-parca\)\s*\{[^}]*white-space:\s*nowrap")

    def test_karar_sayaci_verilen_ve_bekleyen_kararlari_sayar(self):
        self.javascript_calistir("""
          const kararlar = {round: 1, onay_bekleyen: ["P-01", "P-02", "P-03"], user_items: [], ask: [],
            plan: ["P-01", "P-02", "P-03"].map((id, i) => ({id, ledger_id: "I-00" + i, title: id, decision: "kabul",
              severity: "minor", action: "a"}))};
          const form = kararFormu(kararlar, "", async (body) => ({kararlar: body}), async () => {}, false, null);
          const metin = () => dugumBul(form, (d) => d.className === "karar-sayaci-metni").textContent;
          assert.equal(metin(), "Editörün planı: 0 / 3 maddeye karar verildi · 3 madde bekliyor");
          const ilkKabul = dugumBul(form, (d) => d.tur === "button" && d.textContent === yazi("kabul"));
          await ilkKabul.tetikle("click");
          assert.equal(metin(), "Editörün planı: 1 / 3 maddeye karar verildi · 2 madde bekliyor");
          const kalan = dugumBul(form, (d) => d.tur === "button" && /öneriyi reddet$/.test(d.textContent));
          await kalan.tetikle("click");
          assert.equal(metin(), "Editörün planı: 3 maddenin hepsine karar verildi");
          const sayac = dugumBul(form, (d) => d.className === "karar-sayaci");
          assert.equal(sayac.hidden, false);
          const bos = kararFormu({round: 1, plan: [], ask: [], user_items: []}, "", async () => ({}), async () => {}, false, null);
          assert.equal(dugumBul(bos, (d) => d.className === "karar-sayaci").hidden, true);
        """)

    def test_olcut_secici_genel_secili_gelir_ve_paket_olcutlerini_aciklar(self):
        self.javascript_calistir("""
          const olcut = olcutSecici(["akademik", "genel", "kurum", "robot-izi", "teknik-rehber"]);
          assert.equal(olcut.value, "genel");
          assert.deepEqual(olcut.children.map((s) => s.value), ["akademik", "genel", "kurum", "robot-izi", "teknik-rehber"]);
          assert.deepEqual(olcut.children.map((s) => s.textContent), [yazi("olcut_akademik"), yazi("olcut_genel"),
            "kurum", yazi("olcut_robot_izi"), yazi("olcut_teknik_rehber")]);
        """)

    def test_kendi_maddesinin_yeri_metinden_secilir_ve_taslaga_yazilir(self):
        self.javascript_calistir("""
          globalThis.setTimeout = (is_) => { is_(); return 0; };
          const depo = new Map();
          sessionStorage.setItem = (ad, deger) => depo.set(ad, deger);
          sessionStorage.getItem = (ad) => depo.get(ad) ?? null;
          sessionStorage.removeItem = (ad) => depo.delete(ad);
          globalThis.localStorage = sessionStorage;
          const metin = "Çay **iyi** demlenir.\\nSu kaynar.";
          const kararlar = {round: 1, sha256: "x", plan: [], ask: [], user_items: []};
          const form = kararFormu(kararlar, "", async (body) => ({kararlar: body}), async () => {}, false, "karar:a", metin);
          const tusBul = (kok, ad) => dugumBul(kok, (d) => d.tur === "button" && d.textContent === yazi(ad));
          await tusBul(form, "madde_ekle").tetikle("click");
          const kart = form.kartDizisi()[0];
          const yer = alaniBul(kart, "location");
          assert.equal(dugumBul(kart, (d) => d.className === "gelismis").children.some((c) => dugumBul(c, (d) => d === yer)), false,
            "kendi maddesinde yer, kapalı bölümde değil");
          yer.value = "elle yazılan yer";                       // elle yazmak her zaman mümkün
          await yer.tetikle("input");
          assert.equal(kart.madde.location, "elle yazılan yer");
          await tusBul(kart, "metinden_sec").tetikle("click");
          const alan_ = alaniBul(kart, "secilecek_metin");
          assert.equal(alan_.value, metin);
          const govde = dugumBul(kart, (d) => d.className === "metin-secici-govdesi");
          assert.equal(govde.hidden, false);
          alan_.selectionStart = alan_.selectionEnd = 3;        // seçim yok: yer değişmez
          await tusBul(kart, "secileni_yaz").tetikle("click");
          assert.equal(yer.value, "elle yazılan yer");
          assert.equal(dugumBul(govde, (d) => d.className === "hata").textContent, yazi("secim_bos"));
          [alan_.selectionStart, alan_.selectionEnd] = [6, 20];
          await tusBul(kart, "secileni_yaz").tetikle("click");
          assert.equal(yer.value, "«iyi demlenir»");
          assert.equal(kart.madde.location, "«iyi demlenir»");
          assert.equal(govde.hidden, true);
          const taslak = () => taslakOku("karar:a").user_items;
          assert.deepEqual(taslak(), [{action: "", location: "«iyi demlenir»", severity: "minor"}]);
          // Metin sekmesinden: yeni madde yeriyle birlikte eklenir, taslağa yazılır; form kapalıyken eklenmez.
          assert.equal(form.secimleEkle("«Su kaynar.»"), true);
          assert.deepEqual(taslak().map((m) => m.location), ["«iyi demlenir»", "«Su kaynar.»"]);
          dugumBul(form, (d) => d.tur === "fieldset").disabled = true;
          assert.equal(form.secimleEkle("«x»"), false);
          assert.equal(taslak().length, 2);
          // Editörün maddesinde seçici yok; yer eskisi gibi Gelişmiş bölümünde.
          const plan = kararKarti({id: "P-01", title: "t", action: "a", location: "y"}, undefined, undefined, metin);
          assert.equal(tusBul(plan, "metinden_sec"), undefined);
          assert.ok(alaniBul(dugumBul(plan, (d) => d.className === "gelismis"), "location"));
        """)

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

    def javascript_calistir(self, senaryo):
        if not NODE:
            self.skipTest("JavaScript davranis denetimi icin Node.js gerekli")
        kaynak = '"use strict";\n' + SAHTE_TARAYICI + self.oku("app.js")
        kaynak += "\n(async () => {\n" + senaryo + "\n})().catch((hata) => { console.error(hata); process.exitCode = 1; });"
        # Her senaryo ayrı bir Node.js sürecinde çalışır, sahte globaller paylaşılmaz.
        sonuc = subprocess.run([NODE, "-"], input=kaynak, text=True, capture_output=True, timeout=10)
        self.assertEqual(sonuc.returncode, 0, sonuc.stderr)

    def test_bos_hakem_kimlikleri_secilen_adaptorden_benzersiz_uretilir(self):
        self.javascript_calistir("""
          const hakemler = [
            {id: "", adapter: "claude"},
            {id: "hakem-claude", adapter: "claude"},
            {id: "", adapter: "kimi"},
            {id: " ", adapter: "claude"},
            {id: "hakem-claude-3", adapter: "claude", enabled: false},
            {id: "", adapter: ""},
          ];
          const sonuc = hakemKimlikleriniTamamla(hakemler);
          assert.deepEqual(sonuc.map(({id}) => id), [
            "hakem-claude-2", "hakem-claude", "hakem-kimi", "hakem-claude-4", "hakem-claude-3", "",
          ]);
        """)

    def test_model_secicisi_ve_gomulu_efor(self):
        self.javascript_calistir("""
          const bos = ayarModeli({modeller: []}, "eski-model");
          const bosSecici = alaniBul(bos.kutu, "model");
          const [varsayilan, diger] = bosSecici.options;
          assert.equal(bosSecici.options.length, 2);
          assert.equal(varsayilan.textContent, "CLI varsayılanı");
          assert.equal(diger.textContent, "Diğer (elle yaz)");
          assert.equal(bos.oku(), "eski-model");

          const bilgi = {ad: "agy", eforlar: ["low"], modeller: [
            ["gemini-high", "Gemini (High)", "high"], ["gemini", "Gemini", null],
          ]};
          const rol = ayarRolu({adapter: "agy", model: "gemini-high", effort: "low"},
            new Map([["agy", bilgi]]), [bilgi]);
          const model = alaniBul(rol.kutu, "model");
          const efor = alaniBul(rol.kutu, "effort");
          const eforNotu = dugumBul(rol.kutu, (dugum) => dugum.tur === "small");
          assert.equal(model.options[1].textContent, "Gemini (High)");
          assert.equal(efor.disabled, true);
          assert.equal(efor.value, "high");
          assert.equal(eforNotu.textContent, "Modelin içinde: high");
          assert.deepEqual(rol.oku(), {adapter: "agy", model: "gemini-high", effort: null});

          model.value = "gemini";
          await model.tetikle("change");
          assert.equal(efor.disabled, false);
          assert.equal(efor.value, "low");
          assert.equal(eforNotu.hidden, true);
          assert.equal(rol.oku().effort, "low");

          model.value = diger.value;
          await model.tetikle("change");
          const ad = alaniBul(rol.kutu, "ozel_model_adi");
          assert.equal(ad.ebeveyn.hidden, false);
          ad.value = "gemini-high";
          await ad.tetikle("input");
          assert.equal(efor.disabled, true);
          assert.equal(rol.oku().effort, null);
        """)

    def test_karar_karti_secimi_kabul_ret_ve_tekrarla_esler(self):
        self.javascript_calistir("""
          const madde = {id: "P-1", decision: "kabul", severity: "major"};
          const kart = kararKarti(madde);
          const tus = (anahtar) => dugumBul(kart, (dugum) =>
            dugum.tur === "button" && dugum.textContent === yazi(anahtar));
          const kabul = tus("kabul");
          const ret = tus("ret");
          const tekrar = alaniBul(kart, "duplicate_of");
          const secim = () => [kart.dataset.karar, kabul.nitelikler.get("aria-pressed"),
            ret.nitelikler.get("aria-pressed")];
          assert.deepEqual(secim(), ["kabul", "true", "false"]);

          await ret.tetikle("click");
          assert.deepEqual(secim(), ["ret", "false", "true"]);
          assert.equal(madde.decision, "ret");

          tekrar.value = "P-2";
          await tekrar.tetikle("input");
          assert.deepEqual(secim(), ["", "false", "false"]);
          assert.equal(madde.decision, null);

          await kabul.tetikle("click");
          assert.deepEqual(secim(), ["kabul", "true", "false"]);
          assert.equal(madde.duplicate_of, "");
          assert.equal(tekrar.value, "");
        """)

    def test_eylem_calistir_yukleniyor_ve_hata_sonrasi_dugmeyi_geri_alir(self):
        self.javascript_calistir("""
          const alanlar = oge("fieldset");
          const hataKutusu = bildirim();
          const tus = dugme("kaydet");
          let reddet;
          const islem = eylemCalistir(alanlar, hataKutusu, tus, "kaydediliyor",
            () => new Promise((_, hata) => { reddet = hata; }));

          assert.equal(alanlar.disabled, true);
          assert.equal(tus.textContent, yazi("kaydediliyor"));
          assert.equal(tus.nitelikler.get("aria-busy"), "true");

          let ikinciCalisti = false;
          await eylemCalistir(alanlar, hataKutusu, tus, "bitiriliyor", () => { ikinciCalisti = true; });
          assert.equal(ikinciCalisti, false);
          assert.equal(tus.textContent, yazi("kaydediliyor"));

          reddet(new Error("Sunucu hatasi"));
          await islem;
          assert.equal(alanlar.disabled, false);
          assert.equal(tus.textContent, yazi("kaydet"));
          assert.equal(tus.nitelikler.has("aria-busy"), false);
          assert.equal(hataKutusu.textContent, "Sunucu hatasi");
        """)

    def test_calisma_sayfasi_yenileme_ve_eylem_hatalarini_ustte_gosterir(self):
        self.javascript_calistir("""
          const sorgular = [];
          globalThis.setTimeout = (islev) => sorgular.push(islev);
          globalThis.requestAnimationFrame = () => {};
          const basarili = (veri) => ({ok: true, json: async () => veri});
          const basarisiz = (hata) => ({ok: false, status: 500, json: async () => ({hata})});
          let calisma = {ad: "ornek", durum: "calisiyor", is: {id: "ornek", durum: "calisiyor"}};
          let yenilemeHatasi = false;
          let eylemYolu;
          globalThis.fetch = async (url, {method}) => {
            if (url === "/api/is/ornek") return basarili({durum: "bitti"});
            if (method === "POST") {
              eylemYolu = url;
              return basarisiz("Eylem basarisiz");
            }
            assert.equal(url, "/api/calisma/ornek");
            return yenilemeHatasi ? basarisiz("Yenileme basarisiz") : basarili(calisma);
          };

          const sayfa = await calismaSayfasi("ornek", new AbortController().signal);
          const bildirimler = dugumBul(sayfa, (dugum) => dugum.className === "ust-bildirimler");
          const [yenilemeBildirimi, eylemBildirimi, tekrarDene] = bildirimler.children;
          assert.equal(yenilemeBildirimi.nitelikler.get("role"), "alert");
          assert.equal(eylemBildirimi.nitelikler.get("role"), "alert");
          yenilemeHatasi = true;
          await sorgular.shift()();
          assert.equal(yenilemeBildirimi.textContent, "Yenileme basarisiz");
          assert.equal(tekrarDene.hidden, false);

          yenilemeHatasi = false;
          calisma = {ad: "ornek", durum: "brief_bekliyor"};
          await tekrarDene.tetikle("click");
          assert.equal(yenilemeBildirimi.textContent, "");
          assert.equal(tekrarDene.hidden, true);

          for (const [etiket, bekleme, eylem] of [
            ["brief_turu_ac", "baslatiliyor", "devam"], ["bitir", "bitiriliyor", "bitir"],
          ]) {
            const tus = dugumBul(sayfa, (dugum) => dugum.tur === "button" && dugum.textContent === yazi(etiket));
            const islem = tus.tetikle("click");
            assert.equal(tus.textContent, yazi(bekleme));
            assert.equal(eylemYolu, `/api/calisma/ornek/${eylem}`);
            await islem;
            assert.equal(tus.textContent, yazi(etiket));
            assert.equal(eylemBildirimi.textContent, "Eylem basarisiz");
          }
        """)

    def test_yarida_kalan_turda_devam_dugmesi_var(self):
        self.javascript_calistir("""
          globalThis.requestAnimationFrame = () => {};
          let gonderilen;
          const calisma = {ad: "ornek", durum: "yarim", mesaj: "Tur 1 yarıda kaldı", islem_izi: {durum: "yarim"}};
          globalThis.fetch = async (url, {method, body}) => {
            if (method === "POST") {
              gonderilen = [url, JSON.parse(body)];
              return {ok: false, status: 500, json: async () => ({hata: "x"})};
            }
            return {ok: true, json: async () => calisma};
          };
          const sayfa = await calismaSayfasi("ornek", new AbortController().signal);
          assert.equal(dugumBul(sayfa, (d) => d.className === "rozet durum-yarim").textContent, "Yarıda kaldı");
          const tus = dugumBul(sayfa, (d) => d.tur === "button" && d.textContent === yazi("devam_et"));
          await tus.tetikle("click");
          assert.deepEqual(gonderilen, ["/api/calisma/ornek/devam", {beklenen_iz: {durum: "yarim"}}]);
        """)

    def test_nasil_sayfasi_paralel_adimlar_ve_tek_birincil_eylem_gosterir(self):
        self.javascript_calistir("""
          for (const etkinDil of ["tr"]) {
            const sayfa = nasilSayfasi();
            const birinciller = [];
            dugumBul(sayfa, (dugum) => {
              if (dugum.className.split(" ").includes("birincil")) birinciller.push(dugum);
              return false;
            });
            assert.deepEqual(birinciller.map((dugum) => dugum.href), ["#/yeni"]);
            const ilkAdimlar = birinciller[0].ebeveyn.children[0];
            const [calisma, ayarlar] = ilkAdimlar.children;
            assert.equal(ayarlar.textContent, yazi("ayarlar") + " — " + yazi("rehber_ilk_ayarlar"));
            assert.equal(calisma.children[0].textContent, yazi("yeni_calisma"));
            assert.equal(calisma.children[0].href, "#/yeni");
            assert.deepEqual(calisma.children.slice(1), [" — ", yazi("rehber_ilk_calisma")]);
          }
        """)

    def test_yeni_calisma_dosya_okunurken_ve_gonderilirken_yeniden_gonderilmez(self):
        # İki adım: 1) ad, metin, brief, ölçüt; 2) bu çalışmanın ayarları. Gönderim yalnızca 2. adımın sonunda olur.
        self.javascript_calistir("""
          let okuma;
          globalThis.FileReader = class extends EventTarget {
            readAsText() { okuma = this; }
          };
          const gonderimler = [];
          let yanitla;
          globalThis.fetch = async (url, {method, body}) => {
            if (url === "/api/sablon/brief") return {ok: true, json: async () => ({brief: "Brief"})};
            if (url === "/api/olcutler") return {ok: true, json: async () => ({olcutler: ["genel"]})};
            if (url === "/api/ayarlar/yeni") return {ok: true, json: async () => ({
              kaynak: "son_calisma", calisma: "onceki",
              adaptorler: [{ad: "claude", kurulu: true, modeller: []}],
              ayarlar: {reviewers: [], max_rounds: 4, min_reviewers: 1, gate: "manual",
                keep_awake: true},
            })};
            assert.equal(url, "/api/calismalar");
            assert.equal(method, "POST");
            gonderimler.push(JSON.parse(body));
            return new Promise((coz) => { yanitla = coz; });
          };
          const sayfa = await yeniSayfasi(new AbortController().signal);
          const [form, ikinci] = sayfa.children.slice(1);
          assert.equal(ikinci.hidden, true);
          const alanlar = dugumBul(form, (dugum) => dugum.tur === "fieldset");
          const ileri = form.querySelector("button[type=submit]");
          assert.equal(ileri.textContent, yazi("ileri_ayarlar"));
          const dosya = alaniBul(form, "dosya");
          alaniBul(form, "ad").value = "ornek";
          alaniBul(form, "metin").value = "Eski metin";
          dosya.files = [{name: "ornek.TXT"}];
          await dosya.tetikle("change");
          assert.equal(ileri.disabled, true);
          assert.equal(ileri.textContent, yazi("dosya_okunuyor"));
          assert.equal(ileri.nitelikler.get("aria-busy"), "true");
          assert.equal(alanlar.disabled, false);

          await form.tetikle("submit");          // dosya okunurken ilerlemez
          assert.equal(ikinci.hidden, true);

          okuma.result = "Dosyadan gelen metin";
          okuma.dispatchEvent(new Event("load"));
          okuma.dispatchEvent(new Event("loadend"));
          assert.equal(ileri.disabled, false);
          assert.equal(ileri.textContent, yazi("ileri_ayarlar"));
          assert.equal(ileri.nitelikler.has("aria-busy"), false);

          await form.tetikle("submit");
          assert.equal(form.hidden, true);
          assert.equal(ikinci.hidden, false);
          assert.deepEqual(gonderimler, []);
          assert.ok(dugumBul(ikinci, (d) => d.textContent === yazi("ayar_kaynagi_son").replace("{ad}", "onceki")));
          assert.equal(alaniBul(ikinci, "ui_language"), undefined);   // genel ayar, çalışmaya ait değil

          const ayarFormuDugumu = dugumBul(ikinci, (dugum) => dugum.tur === "form");
          const olustur = ayarFormuDugumu.querySelector("button[type=submit]");
          assert.equal(olustur.textContent, yazi("olustur_ve_baslat"));
          const gonderim = ayarFormuDugumu.tetikle("submit");
          assert.equal(olustur.textContent, yazi("olusturuluyor"));
          await ayarFormuDugumu.tetikle("submit");           // ikinci basış yeniden göndermez
          assert.equal(gonderimler.length, 1);
          const [giden] = gonderimler;
          assert.deepEqual({...giden, ayarlar: undefined}, {ad: "ornek", metin: "Dosyadan gelen metin",
            uzanti: "txt", brief: "Brief", olcut: "genel", baslat: true, ayarlar: undefined});
          assert.equal(giden.ayarlar.gate, "manual");
          assert.equal(giden.ayarlar.keep_awake, true);
          assert.equal(Object.hasOwn(giden.ayarlar, "ui_language"), false);
          yanitla({ok: true, json: async () => ({ad: "ornek"})});
          await gonderim;
          assert.equal(olustur.textContent, yazi("olustur_ve_baslat"));
          assert.equal(olustur.nitelikler.has("aria-busy"), false);
          assert.equal(location.hash, "#/calisma/ornek");
        """)

    def test_word_belgesi_yuklenince_metin_kutusuna_yazilir(self):
        self.javascript_calistir("""
          const gidenler = [];
          globalThis.fetch = async (url, {method, body} = {}) => {
            if (url === "/api/sablon/brief") return {ok: true, json: async () => ({brief: "Brief"})};
            if (url === "/api/olcutler") return {ok: true, json: async () => ({olcutler: ["genel"]})};
            if (url === "/api/ayarlar/yeni") return {ok: true, json: async () => ({
              kaynak: "genel", adaptorler: [{ad: "claude", kurulu: true, modeller: []}],
              ayarlar: {reviewers: [], max_rounds: 4, min_reviewers: 1, gate: "manual", keep_awake: true},
            })};
            if (url === "/api/word/metin") {
              gidenler.push(JSON.parse(body));
              assert.equal(method, "POST");
              return {ok: true, json: async () => ({metin: "# Word'den gelen\\n", atlanan_resim: 2})};
            }
            throw new Error("beklenmeyen istek: " + url);
          };
          const sayfa = await yeniSayfasi(new AbortController().signal);
          const form = sayfa.children[1];
          const dosya = alaniBul(form, "dosya");
          assert.ok(dosya.accept.includes(".docx"));
          alaniBul(form, "uzanti").value = "txt";
          dosya.files = [{name: "Rapor.DOCX", size: 3, arrayBuffer: async () => new Uint8Array([80, 75, 3]).buffer}];
          await dosya.tetikle("change");
          await new Promise((coz) => setTimeout(coz, 0));
          assert.deepEqual(gidenler, [{veri: btoa("PK\\u0003")}]);
          assert.equal(alaniBul(form, "metin").value, "# Word'den gelen\\n");
          assert.equal(alaniBul(form, "uzanti").value, "md");
          assert.ok(dugumBul(form, (d) => d.textContent === yazi("word_cevrildi") + " "
            + yazi("word_resim").replace("{n}", 2)));
          const ileri = form.querySelector("button[type=submit]");
          assert.equal(ileri.disabled, false);

          dosya.files = [{name: "dev.docx", size: 9 * 1024 * 1024, arrayBuffer: async () => { throw new Error("okunmamalı"); }}];
          await dosya.tetikle("change");
          assert.ok(dugumBul(form, (d) => d.textContent === yazi("word_buyuk")));
          assert.equal(gidenler.length, 1);

          // Yanlış tür: hata dosya alanının altında yazar, alan işaretlenir ve odak ona gider; geçerli dosyada silinir.
          const dosyaHatasi = dugumBul(form, (d) => d.id === "dosya-hatasi");
          let odak = 0;
          dosya.focus = () => { odak += 1; };
          dosya.files = [{name: "sunum.pdf"}];
          await dosya.tetikle("change");
          assert.equal(dosyaHatasi.textContent, yazi("uzanti_hatasi"));
          assert.equal(dosyaHatasi.ebeveyn, dosya.ebeveyn.ebeveyn);
          assert.equal(dosya.nitelikler.get("aria-invalid"), "true");
          assert.equal(odak, 1);
          dosya.files = [];
          await dosya.tetikle("change");
          assert.equal(dosyaHatasi.textContent, "");
          assert.equal(dosya.nitelikler.has("aria-invalid"), false);
        """)

    def test_tasarim_denetimi_kurallari(self):
        # 2026-12-24 tasarım denetiminde bulunan uyumsuzluklar geri gelmesin.
        css, js = self.css_kaynagi(), self.oku("app.js")
        self.assertNotIn('"panel yeni-ayarlar"', js)                       # iç içe panel yok
        self.assertRegex(js, r'if \(!document\.querySelector\("\.pencere-arkasi"\)\) kok\.focus\(\)')
        self.assertRegex(css, r"(?m)^select\s*\{[^}]*appearance:\s*none")
        self.assertRegex(css, r"(?m)^button\s*\{\s*color:\s*var\(--metin\)")
        self.assertRegex(css, r"\.calisma-icerigi > \.performans\s*\{\s*margin-top:\s*0")
        self.assertRegex(css, r"\.ilerleme:indeterminate\s*\{")
        self.assertRegex(css, r"\.pencere\s*\{[^}]*max-height:[^}]*overflow-y:\s*auto")
        self.assertNotRegex(js, r'(?m)^    \w+: ".*\.\.\.",$')              # üç nokta tek karakter: "…"

    def test_indirme_dugmesi_calisma_sayfasinda_birincil_degil(self):
        self.javascript_calistir("""
          URL.createObjectURL = () => "blob:x";
          const veri = {svg: "<svg/>", svg_koyu: "<svg/>", markdown: "| A |\\n|---|\\n| hakem-1 |\\n| iki söz |",
            rapor: {satirlar: [{rol: "hakem"}]}};
          const indir = (kutu) => dugumBul(kutu, (d) => d.tur === "button" && d.textContent === yazi("png_indir"));
          assert.equal(indir(performansIcerigi(veri, "x")).className, "");
          assert.equal(indir(performansIcerigi(veri, "x", true)).className, "birincil");
          const hucre = (metin) => dugumBul(markdown(veri.markdown), (d) => d.tur === "td"
            && d.children.join("") === metin);
          assert.equal(hucre("hakem-1").className, "tek-parca");
          assert.equal(hucre("iki söz").className, "");
        """)

    def test_yeni_calisma_onaydan_sonra_metin_degisirse_eski_onay_gecmez(self):
        # Gönderim onayı istendikten sonra kullanıcı geri dönüp metni değiştirirse eski kutu eski metni göndermemeli.
        self.javascript_calistir("""
          const gonderimler = [];
          const bekle = () => new Promise((coz) => setTimeout(coz, 5));
          globalThis.fetch = async (url, {method, body} = {}) => {
            if (url === "/api/sablon/brief") return {ok: true, json: async () => ({brief: "Brief"})};
            if (url === "/api/olcutler") return {ok: true, json: async () => ({olcutler: ["genel"]})};
            if (url === "/api/ayarlar/yeni") return {ok: true, json: async () => ({
              kaynak: "genel", adaptorler: [{ad: "claude", kurulu: true, modeller: []}],
              ayarlar: {reviewers: [], max_rounds: 4, min_reviewers: 1, gate: "manual", keep_awake: true},
            })};
            assert.equal(url, "/api/calismalar");
            const veri = JSON.parse(body);
            gonderimler.push(veri);
            if (!veri.gonderim_onayi) return {ok: false, status: 422, json: async () => ({
              kod: "gonderim_onayi", hata: "Metin şu sağlayıcılara gider:", alicilar: [{rol: "hakem", adapter: "codex"}]})};
            return {ok: true, json: async () => ({ad: "ornek"})};
          };
          const sayfa = await yeniSayfasi(new AbortController().signal);
          const [form, ikinci] = sayfa.children.slice(1);
          alaniBul(form, "ad").value = "ornek";
          alaniBul(form, "metin").value = "Eski metin";
          await form.tetikle("submit");
          const ayarFormuDugumu = dugumBul(ikinci, (dugum) => dugum.tur === "form");
          await ayarFormuDugumu.tetikle("submit");
          await bekle();
          assert.equal(gonderimler.length, 1);
          const panel = dugumBul(ikinci, (d) => /veri-onayi/.test(d.className));
          assert.equal(panel.hidden, false);
          const kutu = dugumBul(panel, (d) => d.tur === "input" && d.type === "checkbox");

          // Geri dön, metni değiştir, ileri git; eski kutuyu işaretle: hiçbir şey gönderilmemeli.
          const geri = dugumBul(ikinci, (d) => d.tur === "button" && d.textContent === yazi("geri"));
          await geri.tetikle("click");
          assert.equal(panel.hidden, true);
          alaniBul(form, "metin").value = "Yeni metin";
          await form.tetikle("submit");
          kutu.checked = true;
          await kutu.tetikle("change");
          await bekle();
          assert.equal(gonderimler.length, 1);

          // Ayar formunda bir değişiklik de bekleyen onayı düşürür.
          await ayarFormuDugumu.tetikle("submit");
          await bekle();
          assert.equal(gonderimler.length, 2);
          assert.equal(panel.hidden, false);
          await ayarFormuDugumu.tetikle("change");
          assert.equal(panel.hidden, true);
          kutu.checked = true;
          await kutu.tetikle("change");
          await bekle();
          assert.equal(gonderimler.length, 2);

          // Yeniden gönderilip onaylanınca yeni metin gider.
          await ayarFormuDugumu.tetikle("submit");
          await bekle();
          kutu.checked = true;
          await kutu.tetikle("change");
          await bekle();
          const son = gonderimler.at(-1);
          assert.equal(son.gonderim_onayi, true);           // sunucu iz göndermediyse eski biçim
          assert.equal(son.metin, "Yeni metin");
        """)

    def test_yeni_calisma_hakem_silinince_ve_eklenince_bekleyen_onay_kapanir(self):
        # Dış inceleme 0.9.0: onay kutusu görünürken hakem silinirse eski liste (silinen hakem dahil) gitmemeli.
        self.javascript_calistir("""
          const gonderimler = [];
          const bekle = () => new Promise((coz) => setTimeout(coz, 5));
          const iz = (veri) => veri.ayarlar.reviewers.filter((h) => h.enabled).map((h) => h.adapter).join("+");
          globalThis.fetch = async (url, {method, body} = {}) => {
            if (url === "/api/sablon/brief") return {ok: true, json: async () => ({brief: "Brief"})};
            if (url === "/api/olcutler") return {ok: true, json: async () => ({olcutler: ["genel"]})};
            if (url === "/api/ayarlar/yeni") return {ok: true, json: async () => ({
              kaynak: "genel", adaptorler: [{ad: "codex", kurulu: true, modeller: []},
                {ad: "ollama", kurulu: true, modeller: []}],
              ayarlar: {reviewers: [{id: "codex-1", adapter: "codex", enabled: true},
                {id: "ollama-1", adapter: "ollama", enabled: true}],
                max_rounds: 4, min_reviewers: 1, gate: "manual", keep_awake: true},
            })};
            assert.equal(url, "/api/calismalar");
            const veri = JSON.parse(body);
            gonderimler.push(veri);
            if (veri.gonderim_onayi !== iz(veri)) return {ok: false, status: 422, json: async () => ({
              kod: "gonderim_onayi", hata: "Metin şu rollere gider:", alicilar_izi: iz(veri),
              alicilar: veri.ayarlar.reviewers.map((h) => ({rol: h.id, adapter: h.adapter}))})};
            return {ok: true, json: async () => ({ad: "ornek"})};
          };
          const sayfa = await yeniSayfasi(new AbortController().signal);
          const [form, ikinci] = sayfa.children.slice(1);
          alaniBul(form, "ad").value = "ornek";
          alaniBul(form, "metin").value = "Metin";
          await form.tetikle("submit");
          const ayarFormuDugumu = dugumBul(ikinci, (dugum) => dugum.tur === "form");
          await ayarFormuDugumu.tetikle("submit");
          await bekle();
          assert.equal(gonderimler.length, 1);
          const panel = dugumBul(ikinci, (d) => /veri-onayi/.test(d.className));
          assert.equal(panel.hidden, false);
          assert.match(dugumBul(panel, (d) => d.tur === "p").textContent, /codex/);
          const kutu = dugumBul(panel, (d) => d.tur === "input" && d.type === "checkbox");

          // Codex hakemini sil: onay kapanır, eski kutu işaretlense bile hiçbir şey gitmez.
          const sil = dugumBul(ikinci, (d) => d.tur === "button" && d.textContent === yazi("hakem_sil"));
          await sil.tetikle("click");
          assert.equal(panel.hidden, true);
          kutu.checked = true;
          await kutu.tetikle("change");
          await bekle();
          assert.equal(gonderimler.length, 1);

          // "Hakem ekle" de bekleyen onayı kapatır.
          await ayarFormuDugumu.tetikle("submit");
          await bekle();
          assert.equal(panel.hidden, false);
          assert.doesNotMatch(dugumBul(panel, (d) => d.tur === "p").textContent, /codex/);
          const ekle = dugumBul(ikinci, (d) => d.tur === "button" && d.textContent === yazi("hakem_ekle"));
          await ekle.tetikle("click");
          assert.equal(panel.hidden, true);

          // Güncel listeyle onay: istek yalnızca güncel hakemleri ve gösterilen listenin izini taşır.
          await ayarFormuDugumu.tetikle("submit");
          await bekle();
          const sayi = gonderimler.length;
          assert.equal(panel.hidden, false);
          kutu.checked = true;
          await kutu.tetikle("change");
          await bekle();
          assert.equal(gonderimler.length, sayi + 1);
          const son = gonderimler.at(-1);
          assert.equal(son.gonderim_onayi, iz(son));
          assert.ok(son.ayarlar.reviewers.every((h) => h.adapter !== "codex" || h.id !== "codex-1"));
          assert.equal(location.hash, "#/calisma/ornek");
        """)

    def test_onay_verilince_eski_govde_degil_guncel_form_gonderilir(self):
        # Değişiklik olayı kaçsa bile onay, formu güncel hâliyle yeniden gönderir.
        self.javascript_calistir("""
          const gonderimler = [];
          const bekle = () => new Promise((coz) => setTimeout(coz, 5));
          globalThis.fetch = async (url, {method, body} = {}) => {
            if (url === "/api/sablon/brief") return {ok: true, json: async () => ({brief: "Brief"})};
            if (url === "/api/olcutler") return {ok: true, json: async () => ({olcutler: ["genel"]})};
            if (url === "/api/ayarlar/yeni") return {ok: true, json: async () => ({
              kaynak: "genel", adaptorler: [{ad: "claude", kurulu: true, modeller: []}],
              ayarlar: {reviewers: [], max_rounds: 4, min_reviewers: 1, gate: "manual", keep_awake: true},
            })};
            const veri = JSON.parse(body);
            gonderimler.push(veri);
            if (!veri.gonderim_onayi) return {ok: false, status: 422, json: async () => ({
              kod: "gonderim_onayi", hata: "Liste", alicilar_izi: "iz-1", alicilar: []})};
            return {ok: true, json: async () => ({ad: "ornek"})};
          };
          const sayfa = await yeniSayfasi(new AbortController().signal);
          const [form, ikinci] = sayfa.children.slice(1);
          alaniBul(form, "ad").value = "ornek";
          alaniBul(form, "metin").value = "Eski";
          await form.tetikle("submit");
          const ayarFormuDugumu = dugumBul(ikinci, (dugum) => dugum.tur === "form");
          await ayarFormuDugumu.tetikle("submit");
          await bekle();
          alaniBul(form, "metin").value = "Yeni";            // olay tetiklenmeden değişti
          const panel = dugumBul(ikinci, (d) => /veri-onayi/.test(d.className));
          const kutu = dugumBul(panel, (d) => d.tur === "input" && d.type === "checkbox");
          kutu.checked = true;
          await kutu.tetikle("change");
          await bekle();
          const son = gonderimler.at(-1);
          assert.equal(son.gonderim_onayi, "iz-1");
          assert.equal(son.metin, "Yeni");
        """)

    def test_is_gunlugu_yeni_satiri_izler_ve_hata_rozetini_gosterir(self):
        self.javascript_calistir("""
          const kutu = oge("section");
          const denetim = new AbortController();
          const sorgular = [];
          const kareler = [];
          globalThis.setTimeout = (islev) => sorgular.push(islev);
          globalThis.clearTimeout = () => {};
          globalThis.requestAnimationFrame = (islev) => kareler.push(islev);
          const ilkSatirlar = Array.from({length: 30}, (_, sira) => `Satir ${sira + 1}`);
          let is;
          globalThis.fetch = async (url) => {
            assert.equal(url, "/api/is/ornek");
            return {ok: true, json: async () => is};
          };
          isiIzle(kutu, {id: "ornek", durum: "calisiyor", satirlar: ilkSatirlar}, denetim.signal);
          const [, durum, gunluk] = kutu.children;
          const [rozet] = durum.children;
          assert.equal(rozet.className, "rozet durum-calisiyor");
          assert.equal(gunluk.textContent, ilkSatirlar.join("\\n"));

          // Kutu belgeye eklendikten sonra kaydırma yüksekliği ölçülebilir.
          Object.assign(gunluk, {scrollHeight: 480, scrollTop: 0, clientHeight: 80});
          kareler.shift()();
          assert.equal(gunluk.scrollTop, 480);

          gunluk.scrollTop = 30;
          gunluk.scrollHeight = 540;
          is = {durum: "calisiyor", satirlar: [...ilkSatirlar, "→ Son satir"]};
          await sorgular.shift()();
          assert.ok(gunluk.textContent.endsWith("\\n→ Son satir"));
          kareler.shift()();
          assert.equal(gunluk.scrollTop, 540);

          gunluk.scrollTop = 30;
          is = {...is, durum: "hata", cikis_kodu: 1};
          await sorgular.shift()();
          assert.equal(gunluk.scrollTop, 30);
          assert.equal(rozet.className, "rozet durum-hata");
          assert.match(rozet.textContent, /1$/);
          assert.equal(sorgular.length, 0);
          assert.equal(kareler.length, 0);
        """)

    def test_is_gunlugu_ve_calisma_listesi_bilinmeyen_durumda_guvenli_rozet_gosterir(self):
        self.javascript_calistir("""
          const denetim = new AbortController();
          const sorgular = [];
          const durumlar = ["beklenmeyen durum-bitti", undefined];
          globalThis.setTimeout = (islev) => sorgular.push(islev);
          globalThis.requestAnimationFrame = () => {};
          const bilinmeyenRozetiDogrula = (rozet) => {
            assert.equal(rozet.className, "rozet durum-bilinmiyor");
            assert.equal(rozet.textContent, yazi("bilinmiyor"));
          };

          for (const durum of durumlar) {
            globalThis.fetch = async () => ({ok: true, json: async () => ({durum, satirlar: []})});
            const kutu = oge("section");
            isiIzle(kutu, {id: "ornek", durum: "calisiyor"}, denetim.signal);
            const [, durumKutusu, gunluk] = kutu.children;
            assert.equal(gunluk.textContent, yazi("gunluk_bos"));
            await sorgular.shift()();
            bilinmeyenRozetiDogrula(durumKutusu.children[0]);
            assert.equal(sorgular.length, 0);
          }

          const calismalar = durumlar.map((durum, sira) => ({ad: `calisma-${sira}`, durum}));
          globalThis.fetch = async () => ({ok: true, json: async () => ({calismalar})});
          const sayfa = await listeSayfasi(denetim.signal, true);
          const liste = dugumBul(sayfa, (dugum) => dugum.tur === "ul");
          assert.equal(liste.children.length, durumlar.length);
          for (const satir of liste.children) bilinmeyenRozetiDogrula(satir.children[1]);
        """)

    def test_ornek_calismayi_dene_dugmesi_ornegi_baslatir_ve_sayfasini_acar(self):
        self.javascript_calistir("""
          const istekler = [];
          let calismalar = [];
          let yanit = {ok: true, json: async () => ({ad: "2026-01-01_ornek", is: {id: "i1"}})};
          globalThis.fetch = async (url, {method, body} = {}) => {
            if (url === "/api/calismalar") return {ok: true, json: async () => ({calismalar})};
            istekler.push([url, method, body && JSON.parse(body)]);
            return yanit;
          };
          // Boş listede "Yeni çalışma"nın yanında; dolu listede listenin altında. Her ikisinde de açıklaması var.
          for (const liste of [[], [{ad: "eski", durum: "kapida"}]]) {
            calismalar = liste;
            const sayfa = await listeSayfasi(new AbortController().signal, true);
            const tuslar = [];
            (function gez(d) { if (d.tur === "button" && d.textContent === yazi("ornek_dene")) tuslar.push(d);
              for (const c of d.children ?? []) gez(c); })(sayfa);
            assert.equal(tuslar.length, 1);
            assert.ok(dugumBul(sayfa, (d) => d.textContent === yazi("ornek_notu")));
          }
          const sayfa = await listeSayfasi(new AbortController().signal, true);
          const tus = dugumBul(sayfa, (d) => d.tur === "button" && d.textContent === yazi("ornek_dene"));
          yanit = {ok: false, status: 409, json: async () => ({hata: "klasör açılamadı"})};
          await tus.tetikle("click");
          assert.ok(dugumBul(sayfa, (d) => d.textContent === "klasör açılamadı"));
          assert.equal(tus.disabled, false);
          assert.equal(tus.textContent, yazi("ornek_dene"));
          yanit = {ok: true, json: async () => ({ad: "2026-01-01_ornek", is: {id: "i1"}})};
          await tus.tetikle("click");
          assert.deepEqual(istekler.at(-1), ["/api/ornek", "POST", {}]);
          assert.equal(location.hash, "#/calisma/2026-01-01_ornek");
          assert.equal(tus.disabled, true);                      // sayfa değişirken ikinci kez basılamaz
        """)

    def test_calisan_is_silinemez_silme_once_onay_penceresi_acar(self):
        self.javascript_calistir("""
          const istekler = [];
          globalThis.fetch = async (url, {method, body}) => {
            if (url === "/api/calismalar") return {ok: true, json: async () => ({calismalar: [
              {ad: "biten", durum: "kapida"}, {ad: "kosan", durum: "calisiyor"}]})};
            istekler.push([url, method, body && JSON.parse(body)]);
            return {ok: true, json: async () => ({})};
          };
          const sayfa = await listeSayfasi(new AbortController().signal, true);
          const [biten, kosan] = dugumBul(sayfa, (d) => d.tur === "ul").children;
          const tuslar = (satir) => dugumBul(satir, (d) => d.className === "satir-eylemleri").children;
          for (const tus of tuslar(kosan)) assert.equal(tus.disabled, true);
          const [arsivTus, silTus] = tuslar(biten);
          assert.equal(silTus.disabled, false);
          silTus.tetikle("click");
          assert.deepEqual(istekler, []);                       // onaysız silinmez
          const pencere = document.body.children.at(-1);
          assert.equal(pencere.className, "pencere-arkasi");
          const evet = dugumBul(pencere, (d) => d.tur === "button" && d.textContent === yazi("evet_sil"));
          await evet.tetikle("click");
          await new Promise((coz) => setImmediate(coz));
          assert.deepEqual(istekler[0], ["/api/calisma/biten/sil", "POST", {onay: true}]);
          await arsivTus.tetikle("click");
          assert.deepEqual(istekler.at(-1).slice(0, 2), ["/api/calisma/biten/arsivle", "POST"]);
        """)

    def test_kartta_bulan_hakem_sayisi_ve_kucuk_maddelerden_once_ayrac(self):
        self.javascript_calistir("""
          const madde = (no, severity) => ({id: "P-0" + no, ledger_id: "I-00" + no, title: "M" + no, decision: "kabul",
            severity, action: "a", location: "", note: ""});
          const kararlar = {round: 1, onay_bekleyen: [], user_items: [], ask: [],
            plan: [madde(1, "kritik"), madde(2, "major"), madde(3, "minor"), madde(4, "minor")],
            bulan_hakemler: {toplam: 3, maddeler: {"I-001": 3, "I-002": 1, "I-003": 2}}};
          let giden;
          const sirala = (form) => {
            const sira = [];
            (function topla(d) {
              if (typeof d === "string") return;
              if (d.className === "bulan-hakem") sira.push(d.textContent);
              if (d.className === "kucuk-maddeler") sira.push("ayraç " + d.textContent.match(/\\d+/)[0]);
              if (d.className === "madde-kimligi") sira.push(d.textContent.slice(0, 4));
              d.children.forEach(topla);
            })(form);
            return sira;
          };
          const form = kararFormu(kararlar, "", async (body) => { giden = body; return {kararlar: body}; }, async () => {}, false, null);
          assert.deepEqual(sirala(form), ["P-01", "3/3 hakem buldu", "P-02", "1/3 hakem buldu", "ayraç 2",
            "P-03", "2/3 hakem buldu", "P-04"]);      // sayısı bilinmeyen maddede bir şey yazmaz
          const tus = dugumBul(form, (d) => d.tur === "button" && d.textContent === yazi("kaydet"));
          await form.tetikle("submit", {submitter: tus});
          assert.equal(giden.plan.length, 4);
          assert.equal(giden.plan.some((m) => Object.hasOwn(m, "bulan")), false, "sayı karar dosyasına gönderilmez");
          // Tek hakemli turda sayı yazmaz; maddelerin hepsi küçükse ayraç yoktur.
          const tekli = kararFormu({...kararlar, plan: [madde(3, "minor")], bulan_hakemler: {toplam: 1, maddeler: {"I-003": 1}}},
            "", async () => ({}), async () => {}, false, null);
          assert.deepEqual(sirala(tekli), ["P-03"]);
        """)

    def test_karar_ekrani_kimlikleri_gosterir_ve_editor_onerisini_kendiliginden_uygulamaz(self):
        self.javascript_calistir("""
          const kararlar = {round: 1, onay_bekleyen: ["P-01", "P-02"], user_items: [],
            plan: [{id: "P-01", ledger_id: "I-003", title: "Bir", decision: "kabul", severity: "major", action: "a",
                    location: "ilk paragraf", note: ""},
                   {id: "P-02", ledger_id: "I-004", title: "Iki", decision: "kabul", severity: "minor", action: "b",
                    location: "", note: ""}],
            ask: [{ledger_id: "I-081", title: "Soru", decision: null, severity: "minor", action: ""}]};
          let giden, basladi = 0;
          const form = kararFormu(kararlar, "", async (body) => { giden = body; return {kararlar: {...body, onay_bekleyen: []}}; },
            async () => { basladi += 1; }, false, null);
          const kimlikler = [];
          (function topla(d) {
            if (typeof d === "string") return;
            if (d.className === "madde-kimligi") kimlikler.push(d.textContent);
            d.children.forEach(topla);
          })(form);
          // Ajan araçlarıyla aynı biçim: plan maddesi "P-01 · I-003", soru maddesi "I-081".
          assert.deepEqual(kimlikler, ["P-01 · I-003", "P-02 · I-004", "I-081"]);
          // Sade görünüm: yer, önem ve not "Gelişmiş" bölümünde; bölüm kapalı gelir.
          const gelismis = dugumBul(form, (d) => d.tur === "details");
          assert.ok(alaniBul(gelismis, "location") && alaniBul(gelismis, "note") && alaniBul(gelismis, "severity"));
          assert.equal(Boolean(gelismis.open), false);
          // Editörün önerisi seçili gelmez.
          const basili = [];
          (function topla(d) {
            if (typeof d === "string") return;
            if (d.tur === "button" && d.nitelikler.get("aria-pressed") === "true") basili.push(d);
            d.children.forEach(topla);
          })(form);
          assert.equal(basili.length, 0);
          const tus = (anahtar) => dugumBul(form, (d) => d.tur === "button" && d.textContent === yazi(anahtar));
          // Karar verilmeden "Kaydet ve devam" gönderilmez, eksik maddeler adıyla söylenir.
          await form.tetikle("submit", {submitter: tus("kaydet_ve_devam")});
          assert.equal(giden, undefined);
          assert.equal(basladi, 0);
          const hata = dugumBul(form, (d) => typeof d.textContent === "string" && d.textContent.includes("P-02 · I-004"));
          assert.ok(hata, "eksik maddeler hata kutusunda");
          // Yalnızca kaydet: seçilmemiş plan maddesi için karar gönderilmez (dosyadaki öneri olduğu gibi kalır).
          await form.tetikle("submit", {submitter: tus("kaydet")});
          assert.equal(Object.hasOwn(giden.plan[0], "decision"), false);
          assert.equal(basladi, 0);
          // Toplu düğme yalnızca seçilmemiş maddelere uygulanır: önce verilen ret korunur.
          const kalanTus = () => dugumBul(form, (d) => d.tur === "button" && /öneriyi kabul et$/.test(d.textContent));
          assert.equal(kalanTus().textContent, yazi("kalanlari_kabul").replace("{n}", 2));
          const ilkRet = dugumBul(form, (d) => d.tur === "button" && d.textContent === yazi("ret"));
          await ilkRet.tetikle("click");
          assert.equal(kalanTus().textContent, yazi("kalanlari_kabul").replace("{n}", 1));
          await kalanTus().tetikle("click");
          assert.equal(kalanTus().ebeveyn.hidden, true);           // seçilmemiş madde kalmadı
          await form.tetikle("submit", {submitter: tus("kaydet_ve_devam")});
          assert.deepEqual(giden.plan.map((m) => m.decision), ["ret", "kabul"]);
          assert.equal(basladi, 1);
        """)

    def test_kartlar_arasi_baglanti_ilgili_kartin_durumunu_gosterir(self):
        self.javascript_calistir("""
          const kararlar = {round: 1, onay_bekleyen: ["P-01", "P-02"], user_items: [],
            plan: [{id: "P-01", ledger_id: "I-003", title: "Yedek sayısını yaz", decision: "kabul", severity: "major",
                    action: "Sayıyı I-004 yanıtına göre yaz; I-999 ve P-01 bağ değildir.", location: "", note: ""},
                   {id: "P-02", ledger_id: "I-004", title: "Saklanacak kopya sayısı", decision: "kabul",
                    severity: "minor", action: "b", author_question: "Kaç kopya?", location: "", note: ""}],
            ask: []};
          const form = kararFormu(kararlar, "", async (body) => ({kararlar: body}), async () => {}, false, null);
          const baglantilar = () => {
            const bulunan = [];
            (function topla(d) {
              if (typeof d === "string") return;
              if (d.tur === "button" && d.className.includes("ilgili-madde")) bulunan.push(d);
              d.children.forEach(topla);
            })(form);
            return bulunan;
          };
          // Yalnızca bu adımda kartı olan başka maddeler bağlanır (kendisi ve bilinmeyen numara bağlanmaz).
          assert.deepEqual(baglantilar().map((d) => d.textContent),
            ["P-02 · I-004 · Saklanacak kopya sayısı · Yanıtınız bekleniyor"]);
          assert.deepEqual(ilgiliKimlikler(kararlar.plan[0]), ["I-004", "I-999"]);
          // Öbür kartta karar ve yanıt değişince satır da değişir.
          const kartlar = form.kartDizisi();
          const yanit = alaniBul(kartlar[1], "author_input");
          yanit.value = "Üç kopya";
          await yanit.tetikle("input");
          assert.equal(baglantilar()[0].textContent, "P-02 · I-004 · Saklanacak kopya sayısı · Karar verilmedi");
          kartlar[1].kararVer("ret");
          form.kararDegisti();
          assert.equal(baglantilar()[0].textContent, "P-02 · I-004 · Saklanacak kopya sayısı · Reddedildi");
          // Bağlantıya tıklamak ilgili karta gider; karar değiştirmez.
          let odak = 0;
          kartlar[1].focus = () => { odak += 1; };
          await baglantilar()[0].tetikle("click");
          assert.equal(odak, 1);
          assert.equal(kartlar[0].madde.decision, null);
        """)

    def test_klavye_kisayollari_kartlar_arasinda_gezer_ve_karar_verir(self):
        self.javascript_calistir("""
          const maddeler = [{id: "P-01", severity: "major"}, {id: "P-02", severity: "minor"}];
          const kartlar = maddeler.map((madde) => kararKarti(madde));
          assert.equal(kisayolUygula("j", kartlar, null).kart, kartlar[0]);
          assert.equal(kisayolUygula("j", kartlar, kartlar[0]).kart, kartlar[1]);
          assert.equal(kisayolUygula("j", kartlar, kartlar[1]).kart, kartlar[1]);      // sonda kalır
          assert.equal(kisayolUygula("k", kartlar, kartlar[1]).kart, kartlar[0]);
          assert.equal(kisayolUygula("a", kartlar, null), null);                       // seçili kart yokken karar yok
          assert.deepEqual(kisayolUygula("a", kartlar, kartlar[0]), {kart: kartlar[0], eylem: "karar"});
          assert.equal(maddeler[0].decision, "kabul");
          kisayolUygula("r", kartlar, kartlar[0]);
          assert.equal(maddeler[0].decision, "ret");
          assert.equal(kisayolUygula("x", kartlar, kartlar[0]), null);
          assert.equal(kisayolUygula("j", [], null), null);
          assert.match(yazi("kisayol_listesi"), /Sonraki madde/);
        """)
        kaynak = self.oku("karar.js")
        # Yazı alanında ve değiştirici tuşlarla kısayol çalışmaz.
        self.assertIn('["INPUT", "TEXTAREA", "SELECT"].includes(hedef?.tagName)', kaynak)
        self.assertIn("olay.ctrlKey || olay.metaKey || olay.altKey", kaynak)

    def test_uzun_oneri_kutusu_metnin_tamamini_gosterir(self):
        self.javascript_calistir("""
          assert.equal(metinSatiri("kısa"), 2);
          assert.equal(metinSatiri("a".repeat(974)), 13);
          assert.equal(metinSatiri("a".repeat(10000)), 30);
          const kart = kararKarti({id: "P-01", ledger_id: "I-001", title: "Uzun", action: "a".repeat(974),
            severity: "minor", decision: null});
          const action = alaniBul(kart, "action") ?? dugumBul(kart, (d) => d.tur === "textarea");
          assert.equal(action.rows, 13);
        """)

    def test_olagan_karar_adiminda_acik_maddelerle_bitir_once_sorar(self):
        self.javascript_calistir("""
          const kararlar = {round: 2, onay_bekleyen: [], user_items: [], ask: [],
            plan: [{id: "P-01", ledger_id: "I-003", title: "Bir", decision: "kabul", severity: "major", action: "a"}]};
          const baslatilan = [];
          let cevap = "vazgec";
          const sorulan = [];
          onayPenceresi = async (mesaj) => { sorulan.push(mesaj); return cevap; };
          const form = kararFormu(kararlar, "", async (body) => ({kararlar: body}),
            async (eylem) => { baslatilan.push(eylem); }, false, null);
          const bitir = dugumBul(form, (d) => d.tur === "button" && d.textContent === yazi("aciklarla_bitir"));
          assert.ok(bitir, "olağan karar adımında da açık maddelerle bitirilebilir");
          await bitir.tetikle("click");
          assert.deepEqual([sorulan.length, baslatilan], [1, []]);
          cevap = "aciklarla_bitir";
          await bitir.tetikle("click");
          assert.deepEqual(baslatilan, ["bitir"]);
        """)

    def test_karar_taslagi_saklanir_geri_yuklenir_ve_kayitta_silinir(self):
        self.javascript_calistir("""
          const depo = new Map();
          globalThis.localStorage = {
            getItem: (k) => depo.get(k) ?? null, setItem: (k, v) => depo.set(k, v), removeItem: (k) => depo.delete(k),
          };
          const kararlar = {round: 2, plan: [{id: "P-1", title: "Bir", decision: null}], ask: [], user_items: []};
          depo.set("theaipanel-taslak:karar:ornek", JSON.stringify(
            {round: 2, plan: [{id: "P-1", decision: "ret", note: "taslak notu"}], ask: [], user_items: []}));
          let giden;
          const form = kararFormu(kararlar, "", async (body) => { giden = body; return {kararlar: body}; },
            async () => {}, false, "karar:ornek");
          assert.equal(alaniBul(form, "note").value, "taslak notu");
          assert.equal(kirliTaslaklar.has("karar:ornek"), true);    // sekme kapanırken uyarı verilir
          const durum = dugumBul(form, (d) => d.nitelikler?.get("role") === "status");
          assert.equal(durum.children[0], yazi("taslak_geri_yuklendi") + " ");
          await form.tetikle("submit");
          assert.equal(giden.plan[0].decision, "ret");
          assert.equal(depo.has("theaipanel-taslak:karar:ornek"), false);
          assert.equal(kirliTaslaklar.size, 0);
        """)

    def test_calisan_isin_ayarlari_kilitli_gosterilir(self):
        self.javascript_calistir("""
          globalThis.fetch = async (url) => {
            assert.equal(url, "/api/calisma/ornek/ayarlar");
            return {ok: true, json: async () => ({kilitli: true, yol: "/w/ornek/ayarlar.yaml",
              adaptorler: [{ad: "claude", kurulu: true, modeller: []}],
              ayarlar: {reviewers: [], max_rounds: 4, min_reviewers: 1, gate: "manual", report_language: "tr"}})};
          };
          assert.equal(ayarlariAcilan("#/calisma/ornek/ayarlar"), "ornek");
          assert.equal(ayarlariAcilan("#/calisma/../ayarlar"), null);
          const sayfa = await calismaAyarSayfasi("ornek", new AbortController().signal);
          const form = dugumBul(sayfa, (d) => d.tur === "form");
          assert.equal(dugumBul(form, (d) => d.tur === "fieldset").disabled, true);
          assert.ok(dugumBul(sayfa, (d) => d.textContent === yazi("ayarlar_kilitli")));
          assert.equal(alaniBul(sayfa, "ui_language"), undefined);
        """)

    def test_ayar_formu_kayit_sonucunu_ustte_ve_dugmenin_yaninda_gosterir(self):
        self.javascript_calistir("""
          const yol = "/ayar/config.yaml";
          const veri = {
            yol, adaptorler: [{ad: "claude", kurulu: true, modeller: []}],
            ayarlar: {reviewers: [], max_rounds: 4, min_reviewers: 1, gate: "manual",
              ui_language: "tr", report_language: "tr"},
          };
          let basarili = false;
          globalThis.fetch = async (url, secenekler) => {
            assert.equal(url, "/api/ayarlar");
            if (secenekler.method === "GET") return {ok: true, json: async () => veri};
            const {ayarlar} = JSON.parse(secenekler.body);
            assert.deepEqual(ayarlar.reviewers, [
              {id: "hakem-claude", adapter: "claude", enabled: true, model: null, effort: null},
            ]);
            if (basarili) return {ok: true, json: async () => ({...veri, ayarlar})};
            return {ok: false, status: 403, json: async () => ({kod: "origin"})};
          };

          const sayfa = await ayarlarSayfasi(new AbortController().signal);
          const ekle = dugumBul(sayfa, (dugum) => dugum.tur === "button" && dugum.textContent === yazi("hakem_ekle"));
          await ekle.tetikle("click");
          const kimlik = alaniBul(sayfa, "id");
          assert.equal(kimlik.value, "");
          assert.equal(kimlik.placeholder, "ör. hakem-claude");
          const form = dugumBul(sayfa, (dugum) => dugum.tur === "form");
          const ust = sayfa.children[2];
          const [basari, hata] = ust.children;
          const dugmeBildirimi = (form) => form.querySelector("button[type=submit]").ebeveyn.children[1];
          const kaydet = form.querySelector("button[type=submit]");
          const kayit = form.tetikle("submit");
          assert.equal(kaydet.textContent, yazi("kaydediliyor"));
          assert.equal(form.children[0].disabled, true);
          await kayit;
          assert.equal(kaydet.textContent, yazi("kaydet"));
          assert.equal(form.children[0].disabled, false);
          assert.equal(hata.textContent, yazi("origin"));
          assert.equal(dugmeBildirimi(form).textContent, hata.textContent);
          assert.equal(kimlik.value, "");

          basarili = true;
          await form.tetikle("submit");
          const yeniForm = dugumBul(sayfa, (dugum) => dugum.tur === "form");
          assert.equal(hata.textContent, "");
          assert.equal(basari.textContent, "Ayarlar kaydedildi — " + yol);
          assert.equal(dugmeBildirimi(yeniForm).textContent, basari.textContent);
          assert.equal(alaniBul(yeniForm, "id").value, "hakem-claude");
        """)

    def test_hazir_ayarlar_formu_doldurur_kaydetmez(self):
        self.javascript_calistir("""
          assert.equal(hazirEfor(["low", "medium", "high", "xhigh", "max"], "hizli"), "medium");
          assert.equal(hazirEfor(["low", "high", "max"], "hizli"), "low");
          assert.equal(hazirEfor(["low", "medium", "high", "xhigh", "max"], "dengeli", "xhigh"), "xhigh");
          assert.equal(hazirEfor(["low", "high", "max"], "dengeli", "xhigh"), "high");
          assert.equal(hazirEfor(["low", "high", "max"], "titiz"), "max");
          assert.equal(hazirEfor([], "titiz"), "");
          const claude = {ad: "claude", marka: "Claude", kurulu: true, modeller: [], revizor_olabilir: true,
            eforlar: ["low", "medium", "high", "xhigh", "max"], onerilen: {effort: "xhigh"}};
          const kimi = {ad: "kimi", marka: "Kimi", kurulu: true, modeller: [], revizor_olabilir: true,
            eforlar: ["low", "high", "max"]};
          const hakem = (id, adapter) => ({id, adapter, enabled: true, model: null, effort: null});
          const veri = {adaptorler: [claude, kimi], ayarlar: {
            reviewers: [hakem("a", "claude"), hakem("b", "kimi"), hakem("c", "claude"), hakem("d", "kimi")],
            editor: {adapter: "claude", model: null, effort: "max"}, reviser: {adapter: "kimi", model: null, effort: null},
            holdout: null, max_rounds: 5, min_reviewers: 3, gate: "manual"}};
          let giden = null;
          const form = ayarFormu(veri, new AbortController().signal, async (body) => { giden = body; }, () => {}, "");
          const tus = (anahtar) => dugumBul(form, (d) => d.tur === "button" && d.textContent === yazi(anahtar));
          await tus("hazir_hizli").tetikle("click");
          assert.equal(giden, null, "hazır ayar kaydetmez; yalnızca formu doldurur");
          assert.equal(alaniBul(form, "max_rounds").value, "3");
          assert.equal(alaniBul(form, "min_reviewers").value, "2");
          await form.tetikle("submit");
          assert.deepEqual(giden.reviewers.map((h) => [h.id, h.enabled, h.effort]),
            [["a", true, "medium"], ["b", true, "low"], ["c", false, null], ["d", false, null]]);
          assert.deepEqual([giden.editor.effort, giden.reviser.effort], ["medium", "low"]);
          await tus("hazir_titiz").tetikle("click");
          assert.equal(alaniBul(form, "max_rounds").value, "6");
          await form.tetikle("submit");
          assert.deepEqual(giden.reviewers.map((h) => [h.enabled, h.effort]),
            [[true, "max"], [true, "max"], [true, "max"], [true, "max"]]);
          assert.equal(giden.holdout, null, "bağımsız hakem seçilmemişse titiz ayar onu açmaz");
          await tus("hazir_dengeli").tetikle("click");
          await form.tetikle("submit");
          assert.deepEqual(giden.reviewers.map((h) => [h.enabled, h.effort]),
            [[true, "xhigh"], [true, "high"], [true, "xhigh"], [false, "max"]]);
          const durum = dugumBul(form, (d) => typeof d.textContent === "string" && d.textContent.includes("forma yazıldı"));
          assert.match(durum.textContent, /3 hakem açık, tur sınırı 5/);
          await tus("hazir_tek").tetikle("click");
          assert.equal(alaniBul(form, "min_reviewers").value, "1");
          await form.tetikle("submit");
          assert.deepEqual(giden.reviewers.map((h) => h.enabled), [true, false, false, false]);
          await tus("hazir_dengeli").tetikle("click");
          assert.equal(alaniBul(form, "min_reviewers").value, "2", "tek hakemli ayardan dönüşte en az iki hakem");
          // Yerel model, abonelikli hakem varken hazır ayara girmez; yalnızca o varsa girer.
          const ollama = {ad: "ollama", marka: "Ollama", kurulu: true, modeller: [], revizor_olabilir: true, eforlar: [], yerel: true};
          const yerelli = (reviewers) => ayarFormu({adaptorler: [claude, kimi, ollama], ayarlar: {...veri.ayarlar, reviewers,
            min_reviewers: 1}}, new AbortController().signal, async (body) => { giden = body; }, () => {}, "");
          for (const [reviewers, beklenen] of [
            [[hakem("y", "ollama"), hakem("a", "claude"), hakem("b", "kimi")], [false, true, true]], [[hakem("y", "ollama")], [true]]]) {
            const f = yerelli(reviewers);
            await dugumBul(f, (d) => d.tur === "button" && d.textContent === yazi("hazir_titiz")).tetikle("click");
            await f.tetikle("submit");
            assert.deepEqual(giden.reviewers.map((h) => h.enabled), beklenen);
          }
        """)

    def test_403_kodlari_ayristirilir_ve_belirtec_basliktadir(self):
        self.javascript_calistir("""
          belirtec = "sahte-belirtec";
          for (const etkinDil of ["tr"]) {
            for (const kod of ["oturum_yok", "origin"]) {
              globalThis.fetch = async (url, secenekler) => {
                assert.equal(url, "/api/ayarlar");
                assert.equal(secenekler.headers["X-Theaipanel-Belirtec"], "sahte-belirtec");
                assert.equal(secenekler.credentials, "omit");
                return {ok: false, status: 403, json: async () => ({kod, hata: "sunucu mesaji"})};
              };
              await assert.rejects(istek("/api/ayarlar", {method: "PUT"}), {
                durum: 403, kod, message: T[etkinDil][kod],
              });
              assert.notEqual(T[etkinDil].oturum_yok, T[etkinDil].origin);
            }
          }
        """)
