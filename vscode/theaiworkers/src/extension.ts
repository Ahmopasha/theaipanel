// TheAIWorkers için VS Code eklentisi: yan çubukta görevler, sağ tıkla "Ekibe görev olarak ver", onaylar (Kapı 1 ve
// Kapı 2) VS Code sekmesinde, önerilen yama VS Code'un kendi fark görünümünde, MCP sunucusu VS Code'a tanıtılır.
//
// Eklenti hiçbir modeli kendisi çalıştırmaz ve hiçbir onayı kendisi vermez: işler `theaiworkers` komutuna yaptırılır,
// onaylar komutun onay sayfasında (VS Code sekmesinde) ya da terminalde kullanıcının kendisi tarafından verilir.
// Panel kod ya da test çalıştırmaz, commit ve push yapmaz.

import * as cp from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import {calistir} from "../../ortak/komut";
import {gorevAdi} from "../../ortak/kopru";
import {ArayuzSunucusu, yerelStatik} from "../../ortak/sunucu";
import {
  altSurecOrtami, ArayuzSekmesi, bilgiBelgeleriniKaydet, bilgiGoster, calismaKlasoru, durumCubugu, KomutDenetimi, kurulumAdimlariniGoster,
  mcpSunucusunuTanit, SekmeKaynagi, Urun,
} from "../../ortak/vsortak";

export const URUN: Urun = {
  ad: "theaiworkers",
  baslik: "TheAIWorkers",
  enAzSurum: "0.1.3",
  kurulum: "pipx install theaiworkers",
  guncelleme: "pipx upgrade theaiworkers",
};
const KOMUT_YOK = "theaiworkers komutu yok";
export const KOPYA_SEMASI = "theaiworkers-kopya";

export const ASAMALAR: Record<string, string> = {
  taslak: "Ekip planı bekleniyor",
  plan_bekliyor: "Kapı 1: plan onayınızı bekliyor",
  plan_onayli: "Plan onaylı: çalıştırılabilir",
  calisiyor: "Çalışıyor",
  sonuc_hazir: "Kapı 2: yama onayınızı bekliyor",
  uygulandi: "Uygulandı",
  reddedildi: "Kapatıldı",
};

interface Gorev {
  ad: string;
  baslik?: string | null;
  asama: string;
  plan_onayli?: boolean;
  guncelleme?: string;
}

function asamaAnahtari(g: Gorev): string {
  return g.asama === "plan_bekliyor" && g.plan_onayli ? "plan_onayli" : g.asama;
}

function bizimBekleyen(g: Gorev): boolean {
  return (g.asama === "plan_bekliyor" && !g.plan_onayli) || g.asama === "sonuc_hazir";
}

/** Bir terminale komut olarak yazılacak argüman (kabuk tırnaklaması). */
export function kabukArgumani(a: string, windows = process.platform === "win32"): string {
  if (/^[A-Za-z0-9_./:=@+-]+$/.test(a)) return a;
  if (windows) return `"${a.replace(/"/g, '""')}"`;
  return `'${a.replace(/'/g, `'\\''`)}'`;
}

class GorevAgaci implements vscode.TreeDataProvider<Gorev> {
  private degisti = new vscode.EventEmitter<void>();
  readonly onDidChangeTreeData = this.degisti.event;
  liste: Gorev[] = [];
  klasor = "";
  private sonImza = "";

  constructor(private readonly komut: KomutDenetimi, private readonly gunluk: vscode.OutputChannel) {}

  yenile(): void {
    this.sonImza = "";
    this.degisti.fire();
  }

  async oku(sessiz = true): Promise<Gorev[] | undefined> {
    const k = await this.komut.al(sessiz);
    await vscode.commands.executeCommand("setContext", "theaiworkers.komutYok", !k);
    if (!k) return undefined;
    const s = await calistir(k.yol, ["status", "--json"], {cwd: calismaKlasoru(), env: altSurecOrtami(), zamanAsimiMs: 60000});
    if (s.kod !== 0) {
      this.gunluk.appendLine(`Görevler okunamadı: ${s.hata.trim()}`);
      return this.liste;
    }
    try {
      const v = JSON.parse(s.cikti) as {gorevler?: Gorev[]; klasor?: string};
      this.liste = (v.gorevler || []).filter((g) => typeof g.ad === "string");
      this.klasor = typeof v.klasor === "string" ? v.klasor : "";
    } catch {
      this.gunluk.appendLine("Görev listesi okunamadı (JSON değil).");
    }
    return this.liste;
  }

  async yokla(): Promise<void> {
    const once = this.sonImza;
    await this.oku();
    const imza = JSON.stringify(this.liste);
    if (imza !== once) {
      this.sonImza = imza;
      this.degisti.fire();
    }
  }

  async getChildren(g?: Gorev): Promise<Gorev[]> {
    if (g) return [];
    const liste = await this.oku();
    this.sonImza = JSON.stringify(liste || []);
    return liste || [];
  }

  getTreeItem(g: Gorev): vscode.TreeItem {
    const o = new vscode.TreeItem(g.baslik || g.ad, vscode.TreeItemCollapsibleState.None);
    const anahtar = asamaAnahtari(g);
    o.description = ASAMALAR[anahtar] || g.asama;
    o.tooltip = new vscode.MarkdownString(`**${g.baslik || g.ad}**\n\n${g.ad}\n\n${o.description}`);
    o.iconPath = new vscode.ThemeIcon(
      g.asama === "calisiyor" ? "sync~spin" : g.asama === "uygulandi" ? "pass" : g.asama === "reddedildi" ? "circle-slash"
        : bizimBekleyen(g) ? "bell-dot" : "circle-outline");
    o.contextValue = "gorev." + anahtar;
    o.command = {command: "theaiworkers.ayrinti", title: "Ayrıntı", arguments: [g]};
    return o;
  }
}

/** Onay sayfasının HTML/JS/CSS'i Python içinde; sunucudan (anahtarsız) okunup eklentinin kendi klasörüne yazılır. */
function onaySayfasiKaynagi(ctx: vscode.ExtensionContext): SekmeKaynagi {
  return {
    async hazirla(sunucu) {
      const h = await sunucu.baslat();
      const klasor = path.join(ctx.globalStorageUri.fsPath, "onay-sayfasi");
      await fs.promises.mkdir(klasor, {recursive: true});
      const dosyalar: Array<[string, string]> = [["/", "index.html"], ["/app.js", "app.js"], ["/stil.css", "stil.css"]];
      let html = "";
      for (const [adres, ad] of dosyalar) {
        const y = await yerelStatik(h.port, adres);
        if (y.durum !== 200) throw new Error(`onay sayfası okunamadı (${adres}: ${y.durum})`);
        await fs.promises.writeFile(path.join(klasor, ad), y.govde, "utf8");
        if (ad === "index.html") html = y.govde;
      }
      return {html, klasor};
    },
  };
}

/** Görev klasöründeki taban/ ve aday/ kopyalarını salt okunur gösterir (fark görünümünde düzenlenip onayı bozmasın). */
class KopyaSaglayici implements vscode.TextDocumentContentProvider {
  constructor(private readonly agac: GorevAgaci) {}

  provideTextDocumentContent(uri: vscode.Uri): string {
    let q: {d?: unknown; alt?: unknown};
    try {
      q = JSON.parse(uri.query);
    } catch {
      return "";
    }
    if (typeof q.d !== "string" || (q.alt !== "taban" && q.alt !== "aday")) return "";
    const kok = path.resolve(this.agac.klasor || "");
    const gorevKlasoru = path.resolve(q.d);
    if (!this.agac.klasor || path.dirname(gorevKlasoru) !== kok) return "";
    const altKlasor = path.join(gorevKlasoru, q.alt);
    const dosya = path.resolve(altKlasor, ...uri.path.replace(/^\/+/, "").split("/"));
    if (!dosya.startsWith(altKlasor + path.sep)) return "";
    try {
      return fs.readFileSync(dosya, "utf8");
    } catch {
      return "";                              // yeni dosya: tabanı yok
    }
  }
}

export interface WorkersApi {
  sunucu: ArayuzSunucusu;
  sekme: ArayuzSekmesi;
  agac: {liste: Gorev[]; yokla(): Promise<void>};
}

export function activate(ctx: vscode.ExtensionContext): WorkersApi {
  const gunluk = vscode.window.createOutputChannel("TheAIWorkers");
  ctx.subscriptions.push(gunluk);
  const komut = new KomutDenetimi(ctx, URUN, gunluk);
  const komutYolu = async () => {
    const k = await komut.al();
    if (!k) throw new Error(KOMUT_YOK);
    return k.yol;
  };
  const sunucu = new ArayuzSunucusu({urun: "theaiworkers", komut: komutYolu, cwd: calismaKlasoru(), env: altSurecOrtami(),
    gunluk: (s) => gunluk.appendLine(s)});
  ctx.subscriptions.push({dispose: () => sunucu.durdur()});
  const sekme = new ArayuzSekmesi(ctx, URUN, sunucu, onaySayfasiKaynagi(ctx), gunluk);
  const agac = new GorevAgaci(komut, gunluk);
  const gorunum = vscode.window.createTreeView("theaiworkers.gorevler", {treeDataProvider: agac});
  ctx.subscriptions.push(gorunum);
  bilgiBelgeleriniKaydet(ctx, "theaiworkers-bilgi");
  // Yan çubuk yeniden açıldığında liste beklemeden tazelenir (kapalıyken yoklama seyrek).
  ctx.subscriptions.push(gorunum.onDidChangeVisibility((o) => {
    if (o.visible) void agac.yokla();
  }));
  ctx.subscriptions.push(vscode.workspace.registerTextDocumentContentProvider(KOPYA_SEMASI, new KopyaSaglayici(agac)));

  const cubuk = durumCubugu(ctx, "theaiworkers.onaylar", "TheAIWorkers: onaylar");
  const cubuguGuncelle = () => {
    const suren = agac.liste.filter((g) => g.asama === "calisiyor").length;
    const bekleyen = agac.liste.filter(bizimBekleyen).length;
    if (suren) {
      cubuk.text = `$(sync~spin) Ekip: ${suren} görev çalışıyor`;
      cubuk.show();
    } else if (bekleyen) {
      cubuk.text = `$(bell-dot) Ekip: ${bekleyen} onay bekliyor`;
      cubuk.show();
    } else {
      cubuk.hide();
    }
  };
  ctx.subscriptions.push(agac.onDidChangeTreeData(() => setTimeout(cubuguGuncelle, 0)));
  let sayac = 0;
  const zaman = setInterval(() => {
    sayac++;
    const sik = gorunum.visible || agac.liste.some((g) => g.asama === "calisiyor");
    if (sik ? sayac % 2 === 0 : sayac % 12 === 0) void agac.yokla().then(cubuguGuncelle);
  }, 5000);
  ctx.subscriptions.push({dispose: () => clearInterval(zaman)});

  const hataGoster = async (baslik: string, e: unknown) => {
    const mesaj = String((e as Error)?.message || e);
    gunluk.appendLine(`${baslik}: ${mesaj}`);
    if (mesaj === KOMUT_YOK) return;
    const sec = await vscode.window.showErrorMessage(`${baslik}: ${mesaj}`, "Çıktıyı göster");
    if (sec) gunluk.show();
  };

  const komutCalistir = async (args: string[], cwd?: string) => {
    const yol = await komutYolu();
    gunluk.appendLine(`> theaiworkers ${args.join(" ")}`);
    const s = await calistir(yol, args, {cwd: cwd ?? calismaKlasoru(), env: altSurecOrtami(), zamanAsimiMs: 120000});
    if (s.cikti.trim()) gunluk.appendLine(s.cikti.trimEnd());
    if (s.hata.trim()) gunluk.appendLine(s.hata.trimEnd());
    return s;
  };

  const gorevDurumu = async (ad: string) => {
    const s = await komutCalistir(["status", ad, "--json"]);
    if (s.kod !== 0) throw new Error(s.hata.trim() || "görev okunamadı");
    return JSON.parse(s.cikti) as {ad: string; baslik?: string; depo?: string; asama: string; siradaki: string;
      plan_onayli?: boolean; bolum_durumu?: Record<string, {durum?: string; hata?: string}>; yama_dosyasi?: string | null;
      dosyalar?: string[]; kim_ne_yapti?: Array<{rol: string; adaptor: string; model?: string; cagri: number; sure_s: number}>;
      testler?: string};
  };


  /** Terminale komut yazar ama çalıştırmaz: Enter'a kullanıcı basar, onay terminalde sorulur. */
  const terminaleYaz = async (args: string[], cwd?: string) => {
    const yol = await komutYolu();
    const ad = "TheAIWorkers";
    const t = vscode.window.terminals.find((x) => x.name === ad && x.exitStatus === undefined) ||
      vscode.window.createTerminal({name: ad, cwd, env: {THEAIPANEL_TARAYICI_YOK: "1"}});
    t.show();
    const onEk = process.platform === "win32" ? "& " : "";
    t.sendText(onEk + [yol, ...args].map((a) => kabukArgumani(a)).join(" "), false);
  };

  const gorevSec = async (g?: Gorev, suzgec?: (g: Gorev) => boolean): Promise<Gorev | undefined> => {
    if (g && typeof g.ad === "string") return g;
    await agac.oku(false);
    const uygun = agac.liste.filter(suzgec || (() => true));
    if (!uygun.length) {
      void vscode.window.showInformationMessage("Bu işlem için uygun görev yok.");
      return undefined;
    }
    const s = await vscode.window.showQuickPick(uygun.map((x) => ({label: x.baslik || x.ad, description: x.ad,
      detail: ASAMALAR[asamaAnahtari(x)], g: x})), {placeHolder: "Görev seçin"});
    return s?.g;
  };

  // --- komutlar ---------------------------------------------------------------------------------------------------

  async function gorevVer(uri?: vscode.Uri, secilenler?: vscode.Uri[]): Promise<void> {
    let dosyalar = (secilenler && secilenler.length ? secilenler : uri ? [uri] : []).filter((u) => u.scheme === "file");
    if (!dosyalar.length && vscode.window.activeTextEditor?.document.uri.scheme === "file") {
      dosyalar = [vscode.window.activeTextEditor.document.uri];
    }
    if (!dosyalar.length) {
      void vscode.window.showWarningMessage("Görevde kullanılacak dosyaları gezginde seçip sağ tıklayın.");
      return;
    }
    const klasor = vscode.workspace.getWorkspaceFolder(dosyalar[0]);
    if (!klasor || dosyalar.some((d) => vscode.workspace.getWorkspaceFolder(d)?.uri.toString() !== klasor.uri.toString())) {
      void vscode.window.showWarningMessage("Dosyalar aynı çalışma klasöründe olmalı.");
      return;
    }
    const goreli: string[] = [];
    for (const d of dosyalar) {
      const st = await vscode.workspace.fs.stat(d);
      if (st.type & vscode.FileType.Directory) {
        void vscode.window.showWarningMessage("Klasör değil, dosya seçin: ekip yalnız plandaki dosyalara dokunur.");
        return;
      }
      goreli.push(path.relative(klasor.uri.fsPath, d.fsPath).split(path.sep).join("/"));
    }
    const baslik = await vscode.window.showInputBox({
      title: "Ekibe görev olarak ver (1/2)",
      prompt: `Görevin kısa başlığı. Dosyalar: ${goreli.join(", ")}`,
      placeHolder: "ör. Giriş formuna doğrulama ekle",
      validateInput: (v) => (v.trim() && v.length <= 200 ? undefined : "Başlık gerekli (en çok 200 karakter)."),
    });
    if (!baslik) return;
    const aciklama = await vscode.window.showInputBox({
      title: "Ekibe görev olarak ver (2/2)",
      prompt: "Ne yapılmasını istediğinizi anlatın (isteğe bağlı; sonra plan aşamasında da yazılabilir).",
    });
    if (aciklama === undefined) return;
    const taban = gorevAdi(baslik);
    try {
      for (let i = 1; i <= 9; i++) {
        const ad = i === 1 ? taban : `${taban.slice(0, 37)}-${i}`;
        const args = ["new", ad, "--repo", klasor.uri.fsPath, "--title", baslik.trim(), "--description", aciklama.trim(),
          ...goreli.flatMap((g) => ["--file", g])];
        const s = await komutCalistir(args, klasor.uri.fsPath);
        if (s.kod === 0) {
          agac.yenile();
          const satirlar = s.cikti.trim().split(/\r?\n/);
          const bol = "Yöneticiye böldür";
          const plan = "Ekip planı ver";
          const sec = await vscode.window.showInformationMessage(`${satirlar[0]}. ${satirlar.slice(1).join(" ")}`, bol, plan);
          const gorevAdiSatiri = /:\s*(\S+)\s*$/.exec(satirlar[0]);
          const g = gorevAdiSatiri ? {ad: gorevAdiSatiri[1], asama: "taslak"} : undefined;
          if (sec === bol) await bolDur(g);
          else if (sec === plan) await planVer(g);
          return;
        }
        if (!/bugün açılmış bir görev var|already opened today/.test(s.hata)) throw new Error(s.hata.trim() || "görev açılamadı");
      }
      throw new Error("bu başlıkla bugün çok sayıda görev açılmış; başka bir başlık deneyin");
    } catch (e) {
      await hataGoster("Görev açılamadı", e);
    }
  }

  async function bolDur(g?: Gorev): Promise<void> {
    const gorev = await gorevSec(g, (x) => x.asama === "taslak" || (x.asama === "plan_bekliyor" && !x.plan_onayli));
    if (!gorev) return;
    try {
      const yol = await komutYolu();
      const d = await calistir(yol, ["doctor", "--json"], {env: altSurecOrtami(), zamanAsimiMs: 60000});
      const araclar = Object.entries((JSON.parse(d.cikti) as {isci_araclari?: Record<string, {kurulu?: boolean}>})
        .isci_araclari || {}).filter(([, v]) => v.kurulu).map(([k]) => k);
      if (!araclar.length) throw new Error("yönetici olabilecek kurulu bir yapay zekâ aracı yok (theaiworkers doctor)");
      const arac = await vscode.window.showQuickPick(araclar, {placeHolder: "Yönetici hangi araçla çalışsın?"});
      if (!arac) return;
      const durum = await gorevDurumu(gorev.ad);
      await terminaleYaz(["split", gorev.ad, "--tool", arac], durum.depo || calismaKlasoru());
      void vscode.window.showInformationMessage("Komut terminale yazıldı. Enter'a basınca gönderilecek dosyaları gösterir " +
        "ve onayınızı sorar; siz onaylamadan hiçbir şey gönderilmez.");
    } catch (e) {
      await hataGoster("Bölme başlatılamadı", e);
    }
  }

  async function planVer(g?: Gorev): Promise<void> {
    const gorev = await gorevSec(g, (x) => x.asama === "taslak" || (x.asama === "plan_bekliyor" && !x.plan_onayli));
    if (!gorev) return;
    const dosya = await vscode.window.showOpenDialog({
      title: "Ekip planı dosyası (YAML ya da JSON)", canSelectMany: false, openLabel: "Planı ver",
      filters: {"Ekip planı": ["yaml", "yml", "json"]},
    });
    if (!dosya?.length) return;
    try {
      const s = await komutCalistir(["plan", gorev.ad, dosya[0].fsPath]);
      agac.yenile();
      await bilgiGoster(`plan-${gorev.ad}`, `# Ekip planı · ${gorev.ad}\n\n\`\`\`text\n${(s.cikti + (s.hata ? "\n" + s.hata : "")).trim()}\n\`\`\`\n\n` +
        (s.kod === 0 ? "Onay için: yan çubukta görevin üzerinde **Onaylar** ya da durum çubuğundaki onay düğmesi." : ""));
    } catch (e) {
      await hataGoster("Plan verilemedi", e);
    }
  }

  async function calistirGorev(g?: Gorev): Promise<void> {
    const gorev = await gorevSec(g, (x) => (x.asama === "plan_bekliyor" && !!x.plan_onayli) || x.asama === "calisiyor");
    if (!gorev) return;
    const evet = "Çalıştır";
    const sec = await vscode.window.showWarningMessage(
      `"${gorev.baslik || gorev.ad}" görevinin işçileri ve danışmanı çalıştırılsın mı? Onayladığınız plandaki araçlar ` +
      "çağrılır. Kod ya da test çalıştırılmaz; depoya hiçbir şey yazılmaz.", {modal: true}, evet);
    if (sec !== evet) return;
    let yol: string;
    try {
      yol = await komutYolu();
    } catch (e) {
      return hataGoster("Çalıştırılamadı", e);
    }
    gunluk.appendLine(`> theaiworkers run ${gorev.ad}`);
    gunluk.show(true);
    const kod = await vscode.window.withProgress({
      location: vscode.ProgressLocation.Notification, title: `TheAIWorkers: ${gorev.baslik || gorev.ad}`, cancellable: true,
    }, (ilerleme, iptal) => new Promise<number | null>((coz) => {
      const surec = cp.spawn(yol, ["run", gorev.ad], {cwd: calismaKlasoru(), env: altSurecOrtami(), shell: false,
        windowsHide: true, stdio: ["ignore", "pipe", "pipe"]});
      const satir = (p: string) => {
        for (const s of p.split(/\r?\n/)) {
          if (!s.trim()) continue;
          gunluk.appendLine(s);
          ilerleme.report({message: s.slice(0, 120)});
        }
      };
      surec.stdout.setEncoding("utf8").on("data", satir);
      surec.stderr.setEncoding("utf8").on("data", satir);
      iptal.onCancellationRequested(() => {
        gunluk.appendLine("Durduruluyor; aynı komut kaldığı yerden sürdürür.");
        surec.kill("SIGINT");
      });
      surec.on("error", (e) => {
        gunluk.appendLine(String(e));
        coz(null);
      });
      surec.on("close", (k) => coz(k));
      void agac.yokla();
    }));
    agac.yenile();
    if (kod === 0) {
      const goster = "Yamayı göster";
      const onay = "Onaylar";
      const s = await vscode.window.showInformationMessage("Ekip bitirdi. Yamayı ve risk notlarını okuyun; testler " +
        "çalıştırılmadı.", goster, onay);
      if (s === goster) await yamayiGoster(gorev);
      else if (s === onay) await sekmeyiAc();
    } else {
      const s = await vscode.window.showWarningMessage("Görev bitmedi. Ayrıntı çıktıda; aynı komut kaldığı yerden sürdürür.",
        "Çıktıyı göster");
      if (s) gunluk.show();
    }
  }

  async function yamayiGoster(g?: Gorev): Promise<void> {
    const gorev = await gorevSec(g, (x) => x.asama === "sonuc_hazir" || x.asama === "uygulandi");
    if (!gorev) return;
    try {
      const s = await komutCalistir(["show", gorev.ad, "--json"]);
      if (s.kod !== 0) throw new Error(s.hata.trim() || "sonuç okunamadı");
      const v = JSON.parse(s.cikti) as {yama_dosyasi: string; dosyalar?: Array<{yol: string; eklenen: number; silinen: number;
        yeni?: boolean}>; danisman?: {hata?: string; riskler?: Array<{ciddiyet: string; dosya?: string; tur: string;
        aciklama: string}>}};
      const durum = await gorevDurumu(gorev.ad);
      if (!agac.klasor) await agac.oku();
      const gorevKlasoru = path.dirname(v.yama_dosyasi);
      const dosyalar = v.dosyalar || [];
      if (!dosyalar.length) {
        void vscode.window.showInformationMessage("Yamada değişiklik yok.");
        return;
      }
      const uri = (alt: string, yol: string) => vscode.Uri.from({scheme: KOPYA_SEMASI, path: "/" + yol,
        query: JSON.stringify({d: gorevKlasoru, alt})});
      const depo = durum.depo || calismaKlasoru() || gorevKlasoru;
      const ucluler = dosyalar.map((f) => [vscode.Uri.file(path.join(depo, ...f.yol.split("/"))), uri("taban", f.yol),
        uri("aday", f.yol)]);
      const baslik = `TheAIWorkers yaması · ${gorev.baslik || gorev.ad}`;
      try {
        await vscode.commands.executeCommand("vscode.changes", baslik, ucluler);
      } catch {
        const [, a, b] = ucluler[0];
        await vscode.commands.executeCommand("vscode.diff", a, b, `${baslik} · ${dosyalar[0].yol}`);
      }
      const riskler = v.danisman && !v.danisman.hata ? v.danisman.riskler || [] : [];
      const ozet = dosyalar.map((f) => `${f.yol} (+${f.eklenen} −${f.silinen}${f.yeni ? ", yeni" : ""})`).join(", ");
      const onay = "Onaylar";
      const notlar = "Risk notları";
      const secenekler = gorev.asama === "sonuc_hazir" ? (riskler.length ? [onay, notlar] : [onay]) : riskler.length ? [notlar] : [];
      const sec = await vscode.window.showInformationMessage(
        `Önerilen değişiklik: ${ozet}. Sol taraf plan onayındaki hâl, sağ taraf işçilerin önerisi. Testler çalıştırılmadı.` +
        (gorev.asama === "sonuc_hazir" ? " Uygulamak için Kapı 2 onayı gerekir." : ""), ...secenekler);
      if (sec === onay) await sekmeyiAc();
      else if (sec === notlar) {
        await bilgiGoster(`riskler-${gorev.ad}`, `# Danışmanın risk notları · ${gorev.ad}\n\n` + riskler.map((r) =>
          `- **${r.ciddiyet}** · ${r.dosya || "-"} · ${r.tur}: ${r.aciklama}`).join("\n") + "\n");
      }
    } catch (e) {
      await hataGoster("Yama gösterilemedi", e);
    }
  }

  async function ayrinti(g?: Gorev): Promise<void> {
    const gorev = await gorevSec(g);
    if (!gorev) return;
    try {
      const v = await gorevDurumu(gorev.ad);
      const satirlar = [`# ${v.baslik || v.ad}`, "", `- Görev: \`${v.ad}\``, `- Aşama: ${ASAMALAR[asamaAnahtari(v)] || v.asama}`,
        `- Depo: \`${v.depo || "-"}\``, `- Dosyalar: ${(v.dosyalar || []).map((d) => "`" + d + "`").join(", ") || "-"}`, "",
        "## Sıradaki adım", "", v.siradaki, ""];
      const bolumler = Object.entries(v.bolum_durumu || {});
      if (bolumler.length) {
        satirlar.push("## Bölümler", "");
        for (const [b, s] of bolumler) satirlar.push(`- ${b}: ${s.durum || "-"}${s.hata ? " · " + s.hata : ""}`);
        satirlar.push("");
      }
      if (v.kim_ne_yapti?.length) {
        satirlar.push("## Kim ne yaptı", "");
        for (const k of v.kim_ne_yapti) {
          satirlar.push(`- ${k.rol}: ${k.adaptor} ${k.model || ""} · ${k.cagri} çağrı · ${k.sure_s} sn`);
        }
        satirlar.push("");
      }
      if (v.testler) satirlar.push(`_${v.testler}_`, "");
      await bilgiGoster(`ayrinti-${gorev.ad}`, satirlar.join("\n"));
    } catch (e) {
      await hataGoster("Görev okunamadı", e);
    }
  }

  async function sekmeyiAc(): Promise<void> {
    try {
      await sekme.ac("/");
    } catch (e) {
      await hataGoster("Onaylar açılamadı", e);
    }
  }

  ctx.subscriptions.push(
    vscode.commands.registerCommand("theaiworkers.gorevVer", gorevVer),
    vscode.commands.registerCommand("theaiworkers.bol", bolDur),
    vscode.commands.registerCommand("theaiworkers.planVer", planVer),
    vscode.commands.registerCommand("theaiworkers.calistir", calistirGorev),
    vscode.commands.registerCommand("theaiworkers.yamayiGoster", yamayiGoster),
    vscode.commands.registerCommand("theaiworkers.onaylar", sekmeyiAc),
    vscode.commands.registerCommand("theaiworkers.ayrinti", ayrinti),
    vscode.commands.registerCommand("theaiworkers.yenile", () => {
      komut.sifirla();
      agac.yenile();
    }),
    vscode.commands.registerCommand("theaiworkers.kurulum", () => kurulumAdimlariniGoster(URUN)),
    vscode.commands.registerCommand("theaiworkers.cikti", () => gunluk.show()),
  );

  mcpSunucusunuTanit(ctx, URUN, komut, gunluk);
  return {sunucu, sekme, agac};
}

export function deactivate(): void {
  // Onay sayfasının standart girdisi eklenti süreciyle birlikte kapanır; sayfa süren iş bitince kendisi kapanır.
}
