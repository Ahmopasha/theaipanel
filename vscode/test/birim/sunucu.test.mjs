// Komut bulma, hazır satırı ve yerel istek (VS Code gerekmez). Python sunucusu yerine küçük bir sahte sunucu kullanılır.
import {test} from "node:test";
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import * as fs from "node:fs";
import * as http from "node:http";
import * as os from "node:os";
import * as path from "node:path";

const require = createRequire(import.meta.url);
const {komutuBul, surumuAyikla, surumKarsilastir} = require("../../build/test/komut.cjs");
const {hazirSatiriniCoz, yerelIstek, ArayuzSunucusu} = require("../../build/test/sunucu.cjs");

const GECERLI = {ready: true, format: 1, product: "theaipanel", version: "0.12.1", host: "127.0.0.1", port: 5000,
  url: "http://127.0.0.1:5000/", token: "x".repeat(43), token_header: "X-Theaipanel-Belirtec", pid: 1, static: "/tmp/s"};

test("hazır satırı doğrulanır", () => {
  assert.equal(typeof hazirSatiriniCoz(JSON.stringify(GECERLI), "theaipanel"), "object");
  for (const [alan, deger] of [["product", "theaiworkers"], ["host", "0.0.0.0"], ["port", 0], ["port", "5000"],
    ["token", "kisa"], ["token_header", "Cookie"], ["format", 2], ["ready", false], ["static", 5]]) {
    assert.equal(typeof hazirSatiriniCoz(JSON.stringify({...GECERLI, [alan]: deger}), "theaipanel"), "string", alan);
  }
  assert.equal(typeof hazirSatiriniCoz("değil", "theaipanel"), "string");
});

test("sürüm okuma ve karşılaştırma", () => {
  assert.equal(surumuAyikla("theaipanel 0.12.1\n", "theaipanel"), "0.12.1");
  assert.equal(surumuAyikla("başka 1.0.0", "theaipanel"), undefined);
  assert.ok(surumKarsilastir("0.12.0", "0.12.1") < 0);
  assert.ok(surumKarsilastir("0.13.0", "0.12.9") > 0);
  assert.equal(surumKarsilastir("0.1.3", "0.1.3"), 0);
});

test("komut ayardaki yoldan, PATH'ten ya da olağan klasörlerden bulunur", {skip: process.platform === "win32"}, () => {
  const ev = fs.mkdtempSync(path.join(os.tmpdir(), "eklenti-ev-"));
  const bin = path.join(ev, ".local", "bin");
  fs.mkdirSync(bin, {recursive: true});
  const dosya = path.join(bin, "theaipanel");
  fs.writeFileSync(dosya, "#!/bin/sh\necho theaipanel 0.12.1\n", {mode: 0o755});
  assert.equal(komutuBul("theaipanel", "", {PATH: "/yok"}, "darwin", ev), dosya);              // olağan klasör
  assert.equal(komutuBul("theaipanel", "~/.local/bin/theaipanel", {PATH: ""}, "darwin", ev), dosya);
  assert.equal(komutuBul("theaipanel", "/yok/theaipanel", {PATH: bin}, "darwin", ev), undefined);  // ayar geçersizse başkası seçilmez
  fs.chmodSync(dosya, 0o644);
  assert.equal(komutuBul("theaipanel", "", {PATH: bin}, "darwin", ev), undefined);           // çalıştırılamaz
});

test("yerel istek anahtarı ve aynı kaynak Origin'i ekler, sekmenin başlığını taşımaz", async () => {
  const gelen = [];
  const sunucu = http.createServer((istek, yanit) => {
    let govde = "";
    istek.on("data", (p) => (govde += p));
    istek.on("end", () => {
      gelen.push({yontem: istek.method, yol: istek.url, basliklar: istek.headers, govde});
      yanit.writeHead(200, {"Content-Type": "application/json"});
      yanit.end(JSON.stringify({tamam: true}));
    });
  });
  await new Promise((coz) => sunucu.listen(0, "127.0.0.1", coz));
  const port = sunucu.address().port;
  try {
    const y = await yerelIstek({port, token: "gizli-anahtar-0123456789", token_header: "X-Theaipanel-Belirtec"}, "PUT",
      "/api/calisma/x/kararlar", JSON.stringify({a: "ş"}));
    assert.equal(y.durum, 200);
    const g = gelen[0];
    assert.equal(g.yontem, "PUT");
    assert.equal(g.basliklar["x-theaipanel-belirtec"], "gizli-anahtar-0123456789");
    assert.equal(g.basliklar.origin, `http://127.0.0.1:${port}`);
    assert.equal(g.basliklar.host, `127.0.0.1:${port}`);
    assert.equal(g.basliklar["content-type"], "application/json");
    assert.equal(g.basliklar.cookie, undefined);
    assert.deepEqual(JSON.parse(g.govde), {a: "ş"});
  } finally {
    sunucu.close();
  }
});

test("sunucu süreci: hazır satırı okunur, standart girdi kapanınca kapanır", {skip: process.platform === "win32"}, async () => {
  const klasor = fs.mkdtempSync(path.join(os.tmpdir(), "eklenti-sahte-"));
  const betik = path.join(klasor, "theaipanel");
  // Sahte komut: önce insan metni (stderr), sonra hazır satırı; stdin kapanınca çıkar.
  fs.writeFileSync(betik, `#!/usr/bin/env node
process.stderr.write("arayüz çalışıyor\\n");
process.stdout.write("gürültü\\n" + JSON.stringify(${JSON.stringify(GECERLI)}) + "\\n");
process.stdin.on("end", () => process.exit(0)); process.stdin.resume();
`, {mode: 0o755});
  const gunluk = [];
  const s = new ArayuzSunucusu({urun: "theaipanel", komut: async () => betik, gunluk: (x) => gunluk.push(x)});
  const kapandi = new Promise((coz) => s.kapaninca(coz));
  const h = await s.baslat();
  assert.equal(h.port, 5000);
  assert.equal(await s.baslat(), h);                       // ikinci çağrı aynı süreci kullanır
  assert.ok(s.calisiyor());
  assert.deepEqual(gunluk, ["arayüz çalışıyor"]);
  s.durdur();
  await kapandi;
  assert.equal(s.calisiyor(), false);
});

test("sunucu yanlış ürünü bildirirse açılmaz", {skip: process.platform === "win32"}, async () => {
  const klasor = fs.mkdtempSync(path.join(os.tmpdir(), "eklenti-sahte-"));
  const betik = path.join(klasor, "theaipanel");
  fs.writeFileSync(betik, `#!/usr/bin/env node
process.stdout.write(JSON.stringify(${JSON.stringify({...GECERLI, product: "baska"})}) + "\\n");
process.stdin.resume();
`, {mode: 0o755});
  const s = new ArayuzSunucusu({urun: "theaipanel", komut: betik});
  await assert.rejects(s.baslat(), /beklenmeyen ürün/);
  assert.equal(s.calisiyor(), false);
});
