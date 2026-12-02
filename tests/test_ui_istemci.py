"""Yerel web arayüzünün statik dosyaları ve içerik güvenliği sözleşmesi."""
import pathlib
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser


STATIK = pathlib.Path(__file__).resolve().parents[1] / "src" / "theaipanel" / "ui" / "static"
DOSYALAR = ("index.html", "app.js", "style.css")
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
  get value() {
    return this.options && !this.options.some((secenek) => secenek.value === this.deger) ? "" : this.deger;
  }
  set value(deger) { this.deger = deger; }
  append(...dugumler) {
    for (const dugum of dugumler) if (typeof dugum !== "string") dugum.ebeveyn = this;
    this.children.push(...dugumler);
  }
  replaceChildren(...dugumler) { this.children = []; this.append(...dugumler); }
  remove() {
    if (this.ebeveyn) this.ebeveyn.children = this.ebeveyn.children.filter((dugum) => dugum !== this);
  }
  setAttribute(ad, deger) { this.nitelikler.set(ad, deger); }
  removeAttribute(ad) { this.nitelikler.delete(ad); }
  querySelector(secici) {
    assert.equal(secici, "button[type=submit]");
    return dugumBul(this, (dugum) => dugum.tur === "button" && dugum.type === "submit");
  }
  addEventListener(ad, isleyici) { this.olaylar.set(ad, isleyici); }
  async tetikle(ad) {
    await this.olaylar.get(ad)?.({preventDefault() {}});
    await this.ebeveyn?.tetikle(ad);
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
  getElementById(id) {
    if (!idler.has(id)) idler.set(id, new Dugum());
    return idler.get(id);
  },
  documentElement: {},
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

    def test_rehber_yolu_menude_calismalardan_once(self):
        denetim = HtmlDenetimi()
        denetim.feed(self.oku("index.html"))
        denetim.close()
        self.assertLess(
            denetim.menu.index(("nasil-baglanti", "#/nasil")),
            denetim.menu.index(("calismalar-baglanti", "#/")),
        )
        self.assertRegex(self.oku("app.js"), r'\byol === "#/nasil"\) sayfa = nasilSayfasi\(\)')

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
          assert.equal(varsayilan.textContent, "CLI varsayilani");
          assert.equal(diger.textContent, "Diger (elle yaz)");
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
          assert.equal(eforNotu.textContent, "Modelin icinde: high");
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
          assert.equal(kimlik.placeholder, "or. hakem-claude");
          const form = dugumBul(sayfa, (dugum) => dugum.tur === "form");
          const ust = sayfa.children[2];
          const [basari, hata] = ust.children;
          const dugmeBildirimi = (form) => form.querySelector("button[type=submit]").ebeveyn.children[1];
          await form.tetikle("submit");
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

    def test_403_kodlari_ayristirilir_ve_belirtec_basliktadir(self):
        self.javascript_calistir("""
          belirtec = "sahte-belirtec";
          for (const etkinDil of ["tr", "en"]) {
            dil = etkinDil;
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
