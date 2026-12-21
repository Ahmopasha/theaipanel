"""0.12.1 / theaiworkers 0.1.3 (VS Code Aşama 2): VS Code eklentilerinin Python tarafı ve eklenti kaynaklarının kuralları.

- Panelin hazır satırı arayüzün statik klasörünü bildirir (eklenti sekmeyi oradan yükler; anahtar sekmeye girmez).
- TheAIWorkers onay sayfası `ui --json-ready --parent-stdin` ile başlatılabilir; tarayıcı penceresi (confirm) kullanmaz.
- Sunucunun güvenlik denetimleri gevşetilmedi: yabancı Origin, eksik anahtar ve yanlış Host yine reddedilir.
- Eklentiler: iki ayrı paket, Türkçe arayüz, Kısıtlı Mod'da çalışmaz, tarayıcı açmaz, kendiliğinden kurmaz.

Eklentilerin kendi sınamaları: vscode/ içinde `npm test` (birim) ve `npm run test:vscode` (gerçek VS Code).
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import re
import threading
import time
import unittest
import urllib.error
import urllib.request

from theaipanel.ui import sunucu as ui_sunucu

KOK = pathlib.Path(__file__).resolve().parents[1]
VSCODE = KOK / "vscode"
EKLENTILER = ("theaipanel", "theaiworkers")


def _bekle(akis: io.StringIO) -> dict:
    for _x in range(200):
        if akis.getvalue().strip():
            return json.loads(akis.getvalue().strip().splitlines()[0])
        time.sleep(0.05)
    raise AssertionError("hazır satırı gelmedi")


class _MakineKipi:
    """Sunucuyu iş parçacığında makine kipinde başlatır; boru kapanınca kapandığını denetler."""

    def baslat(self, hedef, **ek):
        okuma, yazma = os.pipe()
        self.ebeveyn = os.fdopen(okuma, "rb")
        self.boru = os.fdopen(yazma, "wb")
        self.hazir = io.StringIO()
        self.insan: list[str] = []
        self.sonuc: list[int] = []
        self.t = threading.Thread(target=lambda: self.sonuc.append(hedef(
            json_hazir=True, ebeveyn_stdin=True, out=self.insan.append, hazir_cikis=self.hazir,
            ebeveyn_girdisi=self.ebeveyn, **ek)), daemon=True)
        self.t.start()
        return _bekle(self.hazir)

    def kapat(self):
        self.boru.close()
        self.t.join(10)
        self.ebeveyn.close()
        return not self.t.is_alive() and self.sonuc == [0]


def _istek(url, yontem="GET", basliklar=None, govde=None):
    r = urllib.request.Request(url, method=yontem, headers=basliklar or {}, data=govde)
    try:
        with urllib.request.urlopen(r, timeout=5) as y:
            return y.status, y.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class TestPanelHazirSatiri(unittest.TestCase, _MakineKipi):
    def test_ready_line_names_the_static_folder_and_security_is_unchanged(self):
        satir = self.baslat(lambda **k: ui_sunucu.calistir({}, **k))
        try:
            self.assertEqual(pathlib.Path(satir["static"]), ui_sunucu.STATIK)
            self.assertTrue((pathlib.Path(satir["static"]) / "index.html").is_file())
            self.assertEqual(satir["format"], 1)
            url, baslik, anahtar = satir["url"], satir["token_header"], satir["token"]
            # Eklentinin gönderdiği biçim: anahtar + aynı kaynak Origin'i → kabul.
            ayni = {baslik: anahtar, "Origin": f"http://127.0.0.1:{satir['port']}", "Content-Type": "application/json"}
            self.assertEqual(_istek(url + "api/durum", basliklar={baslik: anahtar})[0], 200)
            # Sekmenin kendi kaynağı (vscode-webview://) ya da anahtarsız istek: reddedilir (gevşetilmedi).
            yabanci = {**ayni, "Origin": "vscode-webview://abc"}
            self.assertEqual(_istek(url + "api/calisma/yok/arsivle", "POST", yabanci, b"{}")[0], 403)
            self.assertEqual(_istek(url + "api/durum")[0], 403)
            r = urllib.request.Request(url + "api/durum", headers={baslik: anahtar, "Host": "evil.example:1"})
            try:
                urllib.request.urlopen(r, timeout=5)
                self.fail("yabancı Host kabul edildi")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 403)
            # Sekme sayfayı (frame) olarak yükleyemez: X-Frame-Options ve frame-ancestors aynen.
            with urllib.request.urlopen(url, timeout=5) as y:
                self.assertEqual(y.headers["X-Frame-Options"], "DENY")
                self.assertIn("frame-ancestors 'none'", y.headers["Content-Security-Policy"])
            self.assertFalse(any(anahtar in s for s in self.insan))
        finally:
            self.assertTrue(self.kapat())

    def test_ready_line_header_parameter(self):
        satir = json.loads(ui_sunucu.hazir_satiri("theaiworkers", "0.1.3", 5, "x" * 20, baslik="X-Theaiworkers-Belirtec"))
        self.assertEqual(satir["token_header"], "X-Theaiworkers-Belirtec")
        self.assertNotIn("static", satir)                  # verilmezse alan yok


class TestWorkersOnaySayfasi(unittest.TestCase, _MakineKipi):
    def setUp(self):
        import tempfile
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="workers-ui-"))
        self.cfg = {"workers": {"dir": str(self.tmp / "gorevler")}, "bins": {}}

    def test_json_ready_and_parent_stdin(self):
        from theaiworkers import onay_sayfasi
        satir = self.baslat(lambda **k: onay_sayfasi.calistir(self.cfg, **k))
        try:
            self.assertEqual(satir["product"], "theaiworkers")
            self.assertEqual(satir["token_header"], onay_sayfasi.BASLIK)
            url = satir["url"]
            self.assertEqual(_istek(url + "api/onaylar", basliklar={satir["token_header"]: satir["token"]})[0], 200)
            self.assertEqual(_istek(url + "api/onaylar")[0], 403)
            yabanci = {satir["token_header"]: satir["token"], "Origin": "vscode-webview://abc",
                       "Content-Type": "application/json"}
            self.assertEqual(_istek(url + "api/reddet", "POST", yabanci, b'{"gorev": "x"}')[0], 403)
            for yol in ("", "app.js", "stil.css"):           # eklenti bu üç dosyayı anahtarsız okur
                self.assertEqual(_istek(url + yol)[0], 200)
            self.assertFalse(any(satir["token"] in s for s in self.insan))
        finally:
            self.assertTrue(self.kapat())

    def test_page_uses_no_browser_dialogs(self):
        from theaiworkers import onay_sayfasi
        self.assertNotRegex(onay_sayfasi.JS, r"\b(confirm|alert|prompt)\(")
        self.assertIn("yeniden tıklayın", onay_sayfasi.JS)

    def test_cli_options(self):
        from theaiworkers import cli
        import contextlib
        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti), self.assertRaises(SystemExit):
            cli.main(["ui", "--help"])
        self.assertIn("--json-ready", cikti.getvalue())
        self.assertIn("--parent-stdin", cikti.getvalue())


class TestEklentiKaynaklari(unittest.TestCase):
    def _paket(self, ad):
        return json.loads((VSCODE / ad / "package.json").read_text(encoding="utf-8"))

    def _kaynaklar(self):
        for d in (VSCODE / "ortak", VSCODE / "theaipanel" / "src", VSCODE / "theaiworkers" / "src"):
            for f in sorted(d.glob("*")):
                if f.suffix in (".ts", ".js"):
                    yield f, f.read_text(encoding="utf-8")

    def test_two_separate_extensions(self):
        a, b = self._paket("theaipanel"), self._paket("theaiworkers")
        self.assertEqual((a["publisher"], a["name"]), ("ahmopasha", "theaipanel"))
        self.assertEqual((b["publisher"], b["name"]), ("ahmopasha", "theaiworkers"))
        self.assertNotIn("extensionDependencies", a)
        self.assertNotIn("extensionDependencies", b)
        for p in (a, b):
            self.assertFalse(p["capabilities"]["untrustedWorkspaces"]["supported"])   # Kısıtlı Mod'da çalışmaz
            self.assertEqual(p["license"], "MIT")
            self.assertTrue((VSCODE / p["name"] / "LICENSE").is_file())
            self.assertTrue((VSCODE / p["name"] / p["icon"]).is_file())
            self.assertTrue((VSCODE / p["name"] / "README.md").is_file())

    def test_user_facing_text_is_turkish(self):
        for ad in EKLENTILER:
            p = self._paket(ad)
            katki = p["contributes"]
            basliklar = [k["title"] for k in katki["commands"]] + [v["name"] for g in katki["views"].values() for v in g]
            ingilizce = re.compile(r"\b(Open|Show|Refresh|Run|Apply|Settings|Review|Install|Tasks|Works)\b")
            for b in basliklar:
                self.assertNotRegex(b, ingilizce, f"{ad}: {b}")
            for k in katki["commands"]:
                self.assertTrue(k["command"].startswith(ad + "."))

    def test_never_opens_a_browser_or_installs(self):
        for f, metin in self._kaynaklar():
            self.assertFalse("openExternal" in metin, f.name)
            self.assertFalse(re.search(r"spawn\([^)]*\bpipx?\b", metin), f.name)          # kurulum komutu yalnız gösterilir
            self.assertFalse(re.search(r"calistir\([^)]*\[\s*\"install", metin), f.name)
            self.assertFalse("webbrowser" in metin, f.name)
            self.assertFalse("http://localhost" in metin, f.name)

    def test_token_never_goes_to_the_webview(self):
        """Sekmeye giden iletiler: yanit (durum + gövde), hata, git, taslak. Anahtar hiçbirinde yok."""
        vsortak = (VSCODE / "ortak" / "vsortak.ts").read_text(encoding="utf-8")
        for satir in vsortak.splitlines():
            if "postMessage(" in satir:
                self.assertNotRegex(satir, r"token|belirtec|bilgi", satir)
        kopru = (VSCODE / "ortak" / "kopru-istemci.js").read_text(encoding="utf-8")
        self.assertIn('"#t=vscode"', kopru)                 # yer tutucu; gerçek anahtar sekmede yok
        self.assertIn("connect-src blob:", (VSCODE / "ortak" / "kopru.ts").read_text(encoding="utf-8"))

    def test_draft_key_matches_the_web_ui(self):
        statik = KOK / "src" / "theaipanel" / "ui" / "static"
        app = "".join((statik / ad).read_text(encoding="utf-8") for ad in ("temel.js", "app.js"))
        onek = re.search(r'const TASLAK_ONEKI = "([^"]+)"', app).group(1)
        self.assertIn('const TASLAK = "yeni";', app)
        ek = (VSCODE / "theaipanel" / "src" / "extension.ts").read_text(encoding="utf-8")
        self.assertIn(f'YENI_TASLAK_ANAHTARI = "{onek}yeni"', ek)
        self.assertIn(f'"{onek}"', (VSCODE / "ortak" / "kopru-istemci.js").read_text(encoding="utf-8"))

    def test_status_labels_match_the_web_ui(self):
        metinler = (KOK / "src" / "theaipanel" / "ui" / "static" / "metinler.js").read_text(encoding="utf-8")
        ek = (VSCODE / "theaipanel" / "src" / "extension.ts").read_text(encoding="utf-8")
        blok = ek[ek.index("export const DURUMLAR"):ek.index("};", ek.index("export const DURUMLAR"))]
        for anahtar, etiket in re.findall(r'(\w+): "([^"]+)"', blok):
            self.assertIn(f'{anahtar}: "{etiket}"', metinler, anahtar)

    def test_minimum_versions_match_the_python_packages(self):
        # Eklentinin istediği en düşük sürüm paketin sürümünü geçemez. Eşit olması gerekmez: 0.12.2 (update komutu)
        # eklentinin kullandığı bir şeyi değiştirmedi, eklenti 0.12.1 istemeye devam eder.
        from theaipanel import __version__ as panel
        from theaipanel.guncelle import surum_demeti
        from theaiworkers import __version__ as workers
        for ad, surum in (("theaipanel", panel), ("theaiworkers", workers)):
            m = re.search(r'enAzSurum: "([^"]+)"', (VSCODE / ad / "src" / "extension.ts").read_text(encoding="utf-8"))
            self.assertIsNotNone(m, ad)
            self.assertLessEqual(surum_demeti(m.group(1)), surum_demeti(surum), ad)
            self.assertGreaterEqual(surum_demeti(m.group(1)), surum_demeti("0.12.1" if ad == "theaipanel" else "0.1.3"), ad)

    def test_mcp_provider_declared_and_avoids_duplicates(self):
        for ad in EKLENTILER:
            ids = [x["id"] for x in self._paket(ad)["contributes"]["mcpServerDefinitionProviders"]]
            self.assertEqual(ids, [f"{ad}.mcp"])
        vsortak = (VSCODE / "ortak" / "vsortak.ts").read_text(encoding="utf-8")
        self.assertIn('["doctor", "--json"]', vsortak)
        self.assertIn("THEAIPANEL_TARAYICI_YOK", vsortak)


class TestEklentiYayinAkisi(unittest.TestCase):
    """VS Code Aşama 3: eklentiler kendi etiketleriyle Marketplace'e ve Open VSX'e yayımlanır."""

    AKIS = KOK / ".github" / "workflows"

    def test_tags_do_not_collide_with_python_releases(self):
        import fnmatch
        metin = (self.AKIS / "yayin-vscode.yml").read_text(encoding="utf-8")
        self.assertIn('tags: ["eklenti-theaipanel-v*", "eklenti-theaiworkers-v*"]', metin)
        desenler = ("eklenti-theaipanel-v*", "eklenti-theaiworkers-v*")
        # GitHub'da "v*" deseni "vscode-..." etiketini de yakalar; bu yüzden önek "v" ile başlamaz.
        for etiket in ("v0.12.1", "theaiworkers-v0.1.3"):
            self.assertFalse(any(fnmatch.fnmatchcase(etiket, d) for d in desenler), etiket)
        for etiket in ("eklenti-theaipanel-v0.1.0", "eklenti-theaiworkers-v0.1.0"):
            self.assertFalse(fnmatch.fnmatchcase(etiket, "v*"), etiket)
            self.assertFalse(fnmatch.fnmatchcase(etiket, "theaiworkers-v*"), etiket)

    def test_version_check_and_publish_steps(self):
        metin = (self.AKIS / "yayin-vscode.yml").read_text(encoding="utf-8")
        self.assertIn('"eklenti-$eklenti-v$surum"', metin)          # etiket = package.json sürümü
        self.assertEqual(re.findall(r"environment: (\S+)", metin), ["vscode-marketplace", "open-vsx"])
        self.assertEqual(metin.count("id-token: write"), 2)          # yalnız yükleme işlerinde
        self.assertIn("vsce publish --oidc", metin)
        self.assertIn("ovsx publish \"$DOSYA\" --trusted-publishing", metin)
        yukleme = [s for s in metin.splitlines() if "npx " in s and " publish" in s]
        self.assertEqual(len(yukleme), 3)
        self.assertTrue(all("--skip-duplicate" in s for s in yukleme))
        # Gizli anahtarlar yalnız ortam değişkeni olarak verilir, komut satırına yazılmaz.
        self.assertNotIn("-p $", metin)
        self.assertNotIn("--pat", metin)

    def test_open_vsx_is_published_without_a_stored_key(self):
        """Open VSX yalnızca anahtarsız (Trusted Publishing) yolla yayımlanır; iş akışı gizli anahtar okumaz."""
        metin = (self.AKIS / "yayin-vscode.yml").read_text(encoding="utf-8")
        is_metni = metin.split("\n  openvsx:\n", 1)[1]
        self.assertNotIn("OVSX_PAT", metin)
        self.assertNotIn("secrets.", is_metni)
        self.assertNotIn("create-namespace", metin)
        self.assertIn("environment: open-vsx", is_metni)
        self.assertIn("id-token: write", is_metni)
        komutlar = [s.strip() for s in is_metni.splitlines() if "ovsx publish" in s and not s.lstrip().startswith("#")]
        self.assertEqual(komutlar, ['run: npx ovsx publish "$DOSYA" --trusted-publishing --skip-duplicate'])

    def test_publish_tools_are_pinned_in_the_lockfile(self):
        paket = json.loads((VSCODE / "package.json").read_text(encoding="utf-8"))
        self.assertIn("@vscode/vsce", paket["devDependencies"])
        self.assertIn("ovsx", paket["devDependencies"])
        kilit = json.loads((VSCODE / "package-lock.json").read_text(encoding="utf-8"))
        self.assertIn("node_modules/ovsx", kilit["packages"])
        surum = kilit["packages"]["node_modules/@vscode/vsce"]["version"]
        self.assertGreaterEqual(int(surum.split(".")[0]), 4)        # --oidc vsce 4.0.0 ile geldi

    def test_marketplace_metadata(self):
        for ad in EKLENTILER:
            p = json.loads((VSCODE / ad / "package.json").read_text(encoding="utf-8"))
            self.assertTrue(p["repository"]["url"].startswith("https://github.com/"))
            self.assertTrue(p["icon"].endswith(".png"))              # Marketplace SVG simge kabul etmez
            self.assertNotIn("-", p["version"])
            readme = (VSCODE / ad / "README.md").read_text(encoding="utf-8")
            for hedef in re.findall(r"\]\(([^)]+)\)", readme):     # klasör içi göreli bağlantı Marketplace'te kırılır
                self.assertTrue(hedef.startswith(("https://", "#")), hedef)


if __name__ == "__main__":
    unittest.main()
