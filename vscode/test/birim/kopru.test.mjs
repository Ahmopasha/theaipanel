// Köprü denetimleri ve sekme HTML'i (VS Code gerekmez): node --test test/birim/
import {test} from "node:test";
import assert from "node:assert/strict";
import {createRequire} from "node:module";

const require = createRequire(import.meta.url);
const {istegiDogrula, sekmeHtml, gidilecekYol, gorevAdi, nonceUret, EN_BUYUK_GOVDE} = require("../../build/test/kopru.cjs");

test("CSP nonce'u kriptografik kaynaktan gelir: yeterince uzun, CSP'ye uygun ve her seferinde farklı", () => {
  const uretilen = new Set();
  for (let i = 0; i < 200; i++) {
    const nonce = nonceUret();
    assert.match(nonce, /^[A-Za-z0-9_-]{24}$/);      // 18 bayt = 144 bit, base64url
    uretilen.add(nonce);
  }
  assert.equal(uretilen.size, 200);
});

test("yalnız /api altındaki adreslere izin verilir", () => {
  for (const yol of ["/api/durum", "/api/calisma/2026-12-18_deneme", "/api/calisma/a%20b/kararlar", "/api/is/123?x=1"]) {
    assert.equal(typeof istegiDogrula({no: 1, yontem: "GET", yol}), "object", yol);
  }
  for (const yol of ["/", "/index.html", "http://127.0.0.1:1/api/durum", "//evil/api", "/api/../x", "/api/%2e%2e/x",
    "/api/a%2Fb", "/api/a\\b", "/apix", "api/durum", "/api/durum#x", "/api/ durum"]) {
    assert.equal(typeof istegiDogrula({no: 1, yontem: "GET", yol}), "string", yol);
  }
});

test("yöntem, numara ve gövde denetlenir", () => {
  assert.equal(typeof istegiDogrula({no: 1, yontem: "PATCH", yol: "/api/durum"}), "string");
  assert.equal(typeof istegiDogrula({no: "1", yontem: "GET", yol: "/api/durum"}), "string");
  assert.equal(typeof istegiDogrula({no: 1, yontem: "GET", yol: "/api/durum", govde: "{}"}), "string");
  assert.equal(typeof istegiDogrula({no: 1, yontem: "POST", yol: "/api/calismalar", govde: {a: 1}}), "string");
  assert.equal(typeof istegiDogrula({no: 1, yontem: "POST", yol: "/api/calismalar", govde: "x".repeat(EN_BUYUK_GOVDE + 1)}),
    "string");
  const d = istegiDogrula({no: 7, yontem: "PUT", yol: "/api/calisma/x/kararlar", govde: "{\"a\":1}", baslik: "sızma"});
  assert.deepEqual(d, {no: 7, yontem: "PUT", yol: "/api/calisma/x/kararlar", govde: "{\"a\":1}"});
  assert.equal(typeof istegiDogrula(null), "string");
});

test("sekme HTML'i: CSP eklenir, göreli kaynaklar çevrilir, köprü önce yüklenir", () => {
  const index = `<!doctype html><html><head><link rel="stylesheet" href="style.css"><link rel="icon" href="simge.svg">
<script type="module" src="app.js"></script></head><body><a href="#/yeni">x</a><a href="https://example.com/">y</a>
<script src="/app2.js"></script><img src="../gizli.png"></body></html>`;
  const html = sekmeHtml(index, {
    kaynak: (ad) => `https://kaynak.invalid/${ad}`,
    cspKaynak: "https://kaynak.invalid",
    kopruAdresi: "https://kaynak.invalid/media/kopru-istemci.js",
    nonce: "abc123",
    ayarlar: {yol: "/calisma/\"x\"", urun: "theaipanel"},
  });
  assert.match(html, /<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src https:\/\/kaynak.invalid 'nonce-abc123'/);
  assert.match(html, /connect-src blob:/);
  assert.doesNotMatch(html, /connect-src[^;]*(http:|127\.0\.0\.1)/);
  assert.match(html, /href="https:\/\/kaynak.invalid\/style.css"/);
  assert.match(html, /src="https:\/\/kaynak.invalid\/app.js"/);
  assert.match(html, /src="https:\/\/kaynak.invalid\/app2.js"/);
  assert.match(html, /href="#\/yeni"/);
  assert.match(html, /href="https:\/\/example.com\/"/);
  assert.match(html, /src="\.\.\/gizli.png"/);           // üst klasöre çıkan yol çevrilmez
  assert.ok(html.indexOf("kopru-istemci.js") < html.indexOf("app.js"), "köprü önce yüklenmeli");
  assert.match(html, /data-ayarlar="\{&quot;yol&quot;:&quot;\/calisma\/\\&quot;x\\&quot;&quot;/);
});

test("açılacak yol yalnız güvenli karakterler", () => {
  assert.equal(gidilecekYol("/calisma/2026-12-18_a"), "/calisma/2026-12-18_a");
  assert.equal(gidilecekYol("javascript:alert(1)"), "/");
  assert.equal(gidilecekYol("/x\"><script>"), "/");
  assert.equal(gidilecekYol(undefined), "/");
});

test("görev adı Türkçe başlıktan", () => {
  assert.equal(gorevAdi("Giriş formuna doğrulama ekle"), "giris-formuna-dogrulama-ekle");
  assert.equal(gorevAdi("İŞÇİ ÖĞÜT!"), "isci-ogut");
  assert.equal(gorevAdi("!!!"), "gorev");
  assert.ok(gorevAdi("a".repeat(100)).length <= 40);
  assert.match(gorevAdi("x ".repeat(60)), /^[a-z0-9][a-z0-9-]*[a-z0-9]$/);
});
