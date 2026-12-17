// VS Code'un eklenti sürecinde çalışan sınamalar (calistir.mjs başlatır). Mocha gerekmez: run() hata fırlatırsa sınama düşer.
const assert = require("node:assert/strict");
const cp = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const vscode = require("vscode");

const gecici = process.env.SINAMA_GECICI;
const bin = process.env.SINAMA_BIN;

function bekle(ms) {
  return new Promise((coz) => setTimeout(coz, ms));
}

async function olana(kosul, ne, sure = 30000) {
  const son = Date.now() + sure;
  while (Date.now() < son) {
    if (await kosul()) return;
    await bekle(200);
  }
  throw new Error(`zaman aşımı: ${ne}`);
}

async function adim(ad, f) {
  const bas = Date.now();
  try {
    await f();
    console.log(`  ✔ ${ad} (${Date.now() - bas} ms)`);
  } catch (e) {
    console.log(`  ✖ ${ad}`);
    throw e;
  }
}

async function panel() {
  const ek = vscode.extensions.getExtension("ahmopasha.theaipanel");
  assert.ok(ek, "panel eklentisi yüklenmedi");
  const api = await ek.activate();

  await adim("panel: sunucu --json-ready ile açılır, statik klasörü bildirir", async () => {
    const h = await api.sunucu.baslat();
    assert.equal(h.product, "theaipanel");
    assert.ok(h.static && fs.existsSync(path.join(h.static, "index.html")));
  });

  await adim("panel: köprü anahtarı ve Origin'i ekler; sunucunun denetimleri aynen geçerli", async () => {
    const y = await api.sunucu.istek("GET", "/api/durum");
    assert.equal(y.durum, 200);
    // Anahtarsız ve yabancı Origin'li istekler sunucuda reddedilir (sunucu gevşetilmedi).
    const h = api.sunucu.bilgi;
    const http = require("node:http");
    const istek = (basliklar, yontem = "GET") => new Promise((coz, reddet) => {
      const r = http.request({host: "127.0.0.1", port: h.port, path: "/api/calismalar", method: yontem, headers: basliklar},
        (yanit) => { yanit.resume(); yanit.on("end", () => coz(yanit.statusCode)); });
      r.on("error", reddet);
      r.end(yontem === "POST" ? "{}" : undefined);
    });
    assert.equal(await istek({}), 403);
    assert.equal(await istek({[h.token_header]: h.token, Origin: "vscode-webview://x", "Content-Type": "application/json",
      "Content-Length": "2"}, "POST"), 403);
  });

  await adim("panel: çalışma oluşturulur ve yan çubukta listelenir", async () => {
    const y = await api.sunucu.istek("POST", "/api/calismalar", JSON.stringify({ad: "eklenti-deneme",
      metin: "# Deneme\n\nMetin.\n", brief: "Kısa görev tanımı.", uzanti: "md"}));
    assert.equal(y.durum, 201, y.govde);
    await api.agac.yokla();
    await olana(() => api.agac.liste.some((c) => c.ad.endsWith("eklenti-deneme")), "çalışma listede");
  });

  await adim("panel: web arayüzü VS Code sekmesinde açılır; betikler CSP altında yüklenir, istekler köprüden geçer", async () => {
    await vscode.commands.executeCommand("theaipanel.ac");
    assert.ok(api.sekme.acik());
    await olana(() => api.sekme.hazirMi(), "köprü betiği yüklendi");
    await olana(() => api.sekme.istekSayisi >= 2, "arayüz isteği (app.js yüklendi)");
  });

  await adim("panel: çalışmayı açma ve sağ tıkla incelet komutları", async () => {
    const once = api.sekme.istekSayisi;
    const c = api.agac.liste.find((x) => x.ad.endsWith("eklenti-deneme"));
    await vscode.commands.executeCommand("theaipanel.calismayiAc", c);
    await olana(() => api.sekme.istekSayisi > once, "çalışma sayfası istekleri");
    const taslak = vscode.Uri.file(path.join(vscode.workspace.workspaceFolders[0].uri.fsPath, "taslak.md"));
    const once2 = api.sekme.istekSayisi;
    void vscode.commands.executeCommand("theaipanel.incelet", taslak);
    await olana(() => api.sekme.istekSayisi > once2, "yeni çalışma formu istekleri");
  });
}

async function workers() {
  const ek = vscode.extensions.getExtension("ahmopasha.theaiworkers");
  assert.ok(ek, "workers eklentisi yüklenmedi");
  const api = await ek.activate();
  const depo = vscode.workspace.workspaceFolders[0].uri.fsPath;
  let gorevAdi;

  await adim("workers: görev komutla açılır ve yan çubukta listelenir", async () => {
    const cikti = cp.execFileSync(path.join(bin, "theaiworkers"), ["new", "eklenti-deneme", "--repo", depo, "--title",
      "Toplamaya açıklama ekle", "--file", "kod.py"], {encoding: "utf8"});
    assert.match(cikti, /Görev açıldı/);
    await api.agac.yokla();
    await olana(() => api.agac.liste.length === 1, "görev listede");
    gorevAdi = api.agac.liste[0].ad;
    assert.equal(api.agac.liste[0].asama, "taslak");
  });

  await adim("workers: onay sayfası VS Code sekmesinde açılır, istekler köprüden geçer", async () => {
    await vscode.commands.executeCommand("theaiworkers.onaylar");
    await olana(() => api.sekme.hazirMi(), "köprü betiği yüklendi");
    await olana(() => api.sekme.istekSayisi >= 1, "onaylar isteği");
  });

  await adim("workers: yama VS Code'un fark görünümünde, salt okunur kopyalardan gösterilir", async () => {
    // Sonucu hazır bir görev: işçi çağırmadan görev kaydına aday ve taban kopyaları yazılır.
    const d = path.join(process.env.SINAMA_GECICI, "gorevler", gorevAdi);
    const kayit = JSON.parse(fs.readFileSync(path.join(d, "gorev.json"), "utf8"));
    fs.mkdirSync(path.join(d, "taban"), {recursive: true});
    fs.mkdirSync(path.join(d, "aday"), {recursive: true});
    fs.writeFileSync(path.join(d, "taban", "kod.py"), "def topla(a, b):\n    return a + b\n");
    fs.writeFileSync(path.join(d, "aday", "kod.py"), "def topla(a, b):\n    \"\"\"İki sayıyı toplar.\"\"\"\n    return a + b\n");
    fs.writeFileSync(path.join(d, "sonuc.patch"), "diff --git a/kod.py b/kod.py\n");
    Object.assign(kayit, {asama: "sonuc_hazir", sonuc: {yama_ozeti: "x", dosyalar: [{yol: "kod.py", eklenen: 1, silinen: 0,
      yeni: false}], danisman: null}, bolum_durumu: {}});
    fs.writeFileSync(path.join(d, "gorev.json"), JSON.stringify(kayit));
    await api.agac.yokla();
    void vscode.commands.executeCommand("theaiworkers.yamayiGoster", {ad: gorevAdi, asama: "sonuc_hazir"});
    await olana(() => vscode.workspace.textDocuments.some((b) => b.uri.scheme === "theaiworkers-kopya" &&
      b.getText().includes("İki sayıyı toplar")), "aday kopyası açıldı");
    const taban = vscode.workspace.textDocuments.find((b) => b.uri.scheme === "theaiworkers-kopya" &&
      JSON.parse(b.uri.query).alt === "taban");
    assert.ok(taban, "taban kopyası açılmadı");
    assert.equal(taban.getText(), "def topla(a, b):\n    return a + b\n");
    // Görev klasörünün dışına çıkan istek boş döner.
    const kacak = vscode.Uri.from({scheme: "theaiworkers-kopya", path: "/../gorev.json", query: JSON.stringify({d, alt: "aday"})});
    assert.equal((await vscode.workspace.openTextDocument(kacak)).getText(), "");
    const yabanci = vscode.Uri.from({scheme: "theaiworkers-kopya", path: "/kod.py",
      query: JSON.stringify({d: depo, alt: "aday"})});
    assert.equal((await vscode.workspace.openTextDocument(yabanci)).getText(), "");
  });

  await adim("workers: onay sayfası Kapı 2 onayını listeler (onay yine kullanıcının tıklamasıyla)", async () => {
    const y = await api.sunucu.istek("GET", "/api/onaylar");
    assert.equal(y.durum, 200);
  });
}

exports.run = async function run() {
  console.log("VS Code eklenti sınamaları");
  await panel();
  await workers();
  void gecici;
};
