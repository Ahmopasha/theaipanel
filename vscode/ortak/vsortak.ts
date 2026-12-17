// İki eklentinin VS Code'a bağlı ortak parçaları: komut denetimi, arayüz sekmesi (webview), MCP sunucusunu tanıtma.
//
// Kurallar: tarayıcı hiçbir zaman açılmaz (dış bağlantı açan VS Code işlevi kullanılmaz); hiçbir şey kendiliğinden kurulmaz;
// eklenti hiçbir modeli kendisi çalıştırmaz, her şeyi theaipanel / theaiworkers komutlarına yaptırır.

import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import {calistir, komutBilgisi, KomutBilgisi, surumKarsilastir} from "./komut";
import {gidilecekYol, istegiDogrula, nonceUret, sekmeHtml} from "./kopru";
import {ArayuzSunucusu} from "./sunucu";

export interface Urun {
  /** Komut ve ayar bölümü adı: theaipanel ya da theaiworkers. */
  ad: string;
  /** Kullanıcının gördüğü ad. */
  baslik: string;
  /** Eklentinin çalıştığı en eski komut sürümü. */
  enAzSurum: string;
  /** Kurulum ve güncelleme komutları (kullanıcı kendisi çalıştırır). */
  kurulum: string;
  guncelleme: string;
}

/** Eklentinin alt süreçlerine verilen ortam: tarayıcı yedeği kapalı. */
export function altSurecOrtami(): NodeJS.ProcessEnv {
  return {...process.env, THEAIPANEL_TARAYICI_YOK: "1"};
}

export function calismaKlasoru(): string | undefined {
  return vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
}

/** Komutu bulur ve sürümünü denetler. Sorun varsa (sessiz değilse) Türkçe iletiyle kurulum yolunu gösterir. */
export class KomutDenetimi {
  private onbellek?: Promise<KomutBilgisi | undefined>;

  constructor(private readonly ctx: vscode.ExtensionContext, private readonly urun: Urun,
              private readonly gunluk: vscode.OutputChannel) {
    ctx.subscriptions.push(vscode.workspace.onDidChangeConfiguration((o) => {
      if (o.affectsConfiguration(`${urun.ad}.komutYolu`)) this.onbellek = undefined;
    }));
  }

  sifirla(): void {
    this.onbellek = undefined;
  }

  async al(sessiz = false): Promise<KomutBilgisi | undefined> {
    if (!this.onbellek) this.onbellek = this.bul();
    const k = await this.onbellek;
    if (!k) {
      this.onbellek = undefined;               // kullanıcı kurunca yeniden denensin
      if (!sessiz) await this.sorunuGoster();
    }
    return k;
  }

  private sonSorun = "";

  private async bul(): Promise<KomutBilgisi | undefined> {
    const ayar = vscode.workspace.getConfiguration(this.urun.ad).get<string>("komutYolu") || "";
    const s = await komutBilgisi(this.urun.ad, ayar);
    const u = this.urun;
    if (!s.bilgi) {
      this.sonSorun = {
        yok: `${u.ad} komutu bulunamadı. ${u.baslik} eklentisi bu komutla çalışır; kendiliğinden bir şey kurmaz.`,
        ayar_gecersiz: `Ayarlarda verilen ${u.ad} yolu çalıştırılabilir bir dosya değil: ${ayar}`,
        surum_okunamadi: `${u.ad} komutu bulundu ama sürümü okunamadı.`,
      }[s.neden || "yok"];
      this.gunluk.appendLine(this.sonSorun);
      return undefined;
    }
    if (surumKarsilastir(s.bilgi.surum, u.enAzSurum) < 0) {
      this.sonSorun = `${u.ad} ${s.bilgi.surum} kurulu; bu eklenti ${u.enAzSurum} ya da daha yenisini ister.`;
      this.gunluk.appendLine(this.sonSorun);
      return undefined;
    }
    this.gunluk.appendLine(`${u.ad} ${s.bilgi.surum}: ${s.bilgi.yol}`);
    return s.bilgi;
  }

  private async sorunuGoster(): Promise<void> {
    const kurulum = "Kurulum adımlarını göster";
    const yol = "Komutun yolunu ayarla";
    const secim = await vscode.window.showWarningMessage(this.sonSorun, kurulum, yol);
    if (secim === kurulum) await kurulumAdimlariniGoster(this.urun);
    else if (secim === yol) await vscode.commands.executeCommand("workbench.action.openSettings", `${this.urun.ad}.komutYolu`);
  }
}

const belgeler = new Map<string, string>();
const belgeDegisti = new vscode.EventEmitter<vscode.Uri>();
let belgeSemasi = "";

/**
 * Eklentinin gösterdiği bilgi sayfaları (kurulum, ayrıntı, plan) için salt okunur belge kaynağı.
 * Adsız bir belge açılsaydı VS Code kapatırken "kaydedilsin mi?" diye sorardı.
 */
export function bilgiBelgeleriniKaydet(ctx: vscode.ExtensionContext, sema: string): void {
  belgeSemasi = sema;
  ctx.subscriptions.push(belgeDegisti, vscode.workspace.registerTextDocumentContentProvider(sema, {
    onDidChange: belgeDegisti.event,
    provideTextDocumentContent: (uri) => belgeler.get(uri.path) ?? "",
  }));
}

/** Markdown metnini salt okunur bir önizlemede gösterir; aynı adla yeniden çağrılırsa içerik yenilenir. */
export async function bilgiGoster(ad: string, metin: string): Promise<void> {
  if (!belgeSemasi) {
    const belge = await vscode.workspace.openTextDocument({language: "markdown", content: metin});
    await vscode.commands.executeCommand("markdown.showPreview", belge.uri);
    return;
  }
  const uri = vscode.Uri.from({scheme: belgeSemasi, path: "/" + ad.replace(/[^\p{L}\p{N}._-]+/gu, "-") + ".md"});
  belgeler.set(uri.path, metin);
  belgeDegisti.fire(uri);
  await vscode.commands.executeCommand("markdown.showPreview", uri);
}

/** Kurulum adımları VS Code içinde, salt okunur bir Markdown önizlemesinde (tarayıcı açılmaz). */
export async function kurulumAdimlariniGoster(urun: Urun): Promise<void> {
  const metin = [
    `# ${urun.baslik}: kurulum`,
    "",
    `Bu eklenti \`${urun.ad}\` komutuyla çalışır. Eklenti kendiliğinden bir şey kurmaz; aşağıdaki komutu kendi`,
    "terminalinizde çalıştırın (VS Code'da: Terminal > New Terminal).",
    "",
    "1. pipx yoksa önce onu kurun. Mac'te: `brew install pipx` ve `pipx ensurepath`. Windows ve Linux için:",
    "   pipx belgesindeki adımlar.",
    `2. Kurmak için: \`${urun.kurulum}\``,
    `3. Kuruluysa ve eskiyse güncellemek için: \`${urun.guncelleme}\``,
    `4. Gerekli en eski sürüm: ${urun.enAzSurum}. Denetlemek için: \`${urun.ad} --version\``,
    "5. VS Code'u yeniden başlatın ya da yan çubuktaki Yenile düğmesine basın.",
    "",
    `Komut bilinmeyen bir klasördeyse yolunu ayarlardan verin: \`${urun.ad}.komutYolu\`.`,
    "",
  ].join("\n");
  await bilgiGoster("kurulum", metin);
}

export interface SekmeKaynagi {
  /** Sekmenin yükleyeceği index.html metni ve göreli kaynakların bulunduğu klasör. */
  hazirla(sunucu: ArayuzSunucusu): Promise<{html: string; klasor: string}>;
}

/** Arayüzün VS Code sekmesi (webview). Tek sekme; yeniden açılınca öne gelir ve istenen sayfaya gider. */
export class ArayuzSekmesi {
  private panel?: vscode.WebviewPanel;
  private hazir = false;
  private kuyruk: unknown[] = [];
  /** Sekmeden geçen istek sayısı (sınamalar için: arayüzün betikleri yüklendi ve köprü çalışıyor mu). */
  istekSayisi = 0;

  constructor(private readonly ctx: vscode.ExtensionContext, private readonly urun: Urun,
              private readonly sunucu: ArayuzSunucusu, private readonly kaynak: SekmeKaynagi,
              private readonly gunluk: vscode.OutputChannel) {}

  acik(): boolean {
    return !!this.panel;
  }

  /** Sekmedeki köprü betiği yüklendi mi (CSP sekmenin betiklerine izin veriyor mu)? */
  hazirMi(): boolean {
    return !!this.panel && this.hazir;
  }

  /** Sekmeye ileti: sekme hazır değilse sıraya konur. */
  gonder(ileti: unknown): void {
    if (this.panel && this.hazir) void this.panel.webview.postMessage(ileti);
    else this.kuyruk.push(ileti);
  }

  async ac(yol?: string): Promise<void> {
    if (this.panel) {
      this.panel.reveal(vscode.ViewColumn.Active);
      if (yol) this.gonder({tur: "git", yol: gidilecekYol(yol)});
      return;
    }
    const {html, klasor} = await this.kaynak.hazirla(this.sunucu);
    const medya = vscode.Uri.joinPath(this.ctx.extensionUri, "media");
    const panel = vscode.window.createWebviewPanel(`${this.urun.ad}.arayuz`, this.urun.baslik, vscode.ViewColumn.Active, {
      enableScripts: true,
      retainContextWhenHidden: true,
      localResourceRoots: [vscode.Uri.file(klasor), medya],
      enableForms: true,
      enableCommandUris: false,
    });
    this.panel = panel;
    this.hazir = false;
    panel.iconPath = vscode.Uri.joinPath(medya, "simge.svg");
    const kok = vscode.Uri.file(klasor);
    panel.webview.html = sekmeHtml(html, {
      kaynak: (ad) => panel.webview.asWebviewUri(vscode.Uri.joinPath(kok, ...ad.split("/"))).toString(),
      cspKaynak: panel.webview.cspSource,
      kopruAdresi: panel.webview.asWebviewUri(vscode.Uri.joinPath(medya, "kopru-istemci.js")).toString(),
      nonce: nonceUret(),
      ayarlar: {yol: gidilecekYol(yol), urun: this.urun.ad},
    });
    panel.onDidDispose(() => {
      this.panel = undefined;
      this.hazir = false;
      this.kuyruk = [];
    }, null, this.ctx.subscriptions);
    panel.webview.onDidReceiveMessage((m) => this.ileti(m), null, this.ctx.subscriptions);
  }

  private async ileti(m: unknown): Promise<void> {
    const panel = this.panel;
    if (!panel || !m || typeof m !== "object") return;
    const tur = (m as {tur?: unknown}).tur;
    if (tur === "hazir") {
      this.hazir = true;
      const k = this.kuyruk;
      this.kuyruk = [];
      for (const i of k) void panel.webview.postMessage(i);
      return;
    }
    if (tur === "istek") {
      const d = istegiDogrula(m);
      if (typeof d === "string") {
        this.gunluk.appendLine(`Sekmeden gelen istek reddedildi: ${d}`);
        const no = (m as {no?: unknown}).no;
        if (typeof no === "number") void panel.webview.postMessage({tur: "hata", no, mesaj: d});
        return;
      }
      this.istekSayisi++;
      try {
        const y = await this.sunucu.istek(d.yontem, d.yol, d.govde);
        if (y.durum < 200 || y.durum > 599) throw new Error(`beklenmeyen yanıt ${y.durum}`);
        void panel.webview.postMessage({tur: "yanit", no: d.no, durum: y.durum, govde: y.govde});
      } catch (e) {
        this.gunluk.appendLine(`İstek yapılamadı (${d.yontem} ${d.yol}): ${String((e as Error).message || e)}`);
        void panel.webview.postMessage({tur: "hata", no: d.no, mesaj: "bağlantı hatası"});
      }
      return;
    }
    if (tur === "pano") {
      const metin = (m as {metin?: unknown}).metin;
      if (typeof metin === "string" && metin.length <= 4 * 1024 * 1024) await vscode.env.clipboard.writeText(metin);
      return;
    }
    if (tur === "indir") {
      const {ad, veri} = m as {ad?: unknown; veri?: unknown};
      if (typeof ad !== "string" || typeof veri !== "string" || veri.length > 64 * 1024 * 1024) return;
      const temizAd = path.basename(ad).replace(/[^\p{L}\p{N}._ -]/gu, "_") || "dosya";
      const klasor = calismaKlasoru();
      const hedef = await vscode.window.showSaveDialog({
        defaultUri: klasor ? vscode.Uri.file(path.join(klasor, temizAd)) : undefined,
        saveLabel: "Kaydet",
        title: `${this.urun.baslik}: dosyayı kaydet`,
      });
      if (!hedef) return;
      await vscode.workspace.fs.writeFile(hedef, Buffer.from(veri, "base64"));
      void vscode.window.showInformationMessage(`Kaydedildi: ${hedef.fsPath}`);
    }
  }

  kapat(): void {
    this.panel?.dispose();
  }
}

/** Panelin arayüzü: dosyalar sunucunun bildirdiği paket klasöründen (hazır satırındaki "static") yüklenir. */
export const paketKlasorundenKaynak: SekmeKaynagi = {
  async hazirla(sunucu) {
    const h = await sunucu.baslat();
    if (!h.static) throw new Error("Bu sürüm VS Code sekmesini desteklemiyor; komutu güncelleyin.");
    const index = path.join(h.static, "index.html");
    return {html: await fs.promises.readFile(index, "utf8"), klasor: h.static};
  },
};

/**
 * MCP sunucusunu VS Code'a tanıtır (kullanıcı ayar dosyasıyla uğraşmaz). Aynı program VS Code'a başka bir yoldan
 * (integrate ile mcp-config.json, Copilot eklentisi, mcp.json) zaten kayıtlıysa ikinci kez tanıtmaz: araçlar sohbette
 * iki kez görünmesin. Ayarla kapatılabilir.
 */
export function mcpSunucusunuTanit(ctx: vscode.ExtensionContext, urun: Urun, komut: KomutDenetimi,
                                   gunluk: vscode.OutputChannel): void {
  const lm = (vscode as unknown as {lm?: {registerMcpServerDefinitionProvider?: unknown}}).lm;
  if (!lm || typeof lm.registerMcpServerDefinitionProvider !== "function") {
    gunluk.appendLine("Bu VS Code sürümü eklentilerin MCP sunucusu tanıtmasını desteklemiyor; integrate kullanılabilir.");
    return;
  }
  const degisti = new vscode.EventEmitter<void>();
  ctx.subscriptions.push(degisti);
  ctx.subscriptions.push(vscode.workspace.onDidChangeConfiguration((o) => {
    if (o.affectsConfiguration(`${urun.ad}.mcpSunucusunuTanit`) || o.affectsConfiguration(`${urun.ad}.komutYolu`)) {
      degisti.fire();
    }
  }));
  ctx.subscriptions.push(vscode.lm.registerMcpServerDefinitionProvider(`${urun.ad}.mcp`, {
    onDidChangeMcpServerDefinitions: degisti.event,
    provideMcpServerDefinitions: async () => {
      if (!vscode.workspace.getConfiguration(urun.ad).get<boolean>("mcpSunucusunuTanit", true)) return [];
      const k = await komut.al(true);
      if (!k) return [];
      const klasor = calismaKlasoru();
      const d = await calistir(k.yol, ["doctor", "--json"], {cwd: klasor, zamanAsimiMs: 60000, env: altSurecOrtami()});
      try {
        const v = (JSON.parse(d.cikti) as {vscode?: {eklenti?: Array<{etkin?: boolean}>; kayitlar?: Array<{hata?: string}>}})
          .vscode || {};
        const baskaYol = (v.eklenti || []).some((e) => e.etkin) || (v.kayitlar || []).some((x) => !x.hata);
        if (baskaYol) {
          gunluk.appendLine(`${urun.ad} MCP sunucusu VS Code'a başka bir yoldan zaten kayıtlı; eklenti ikinci kez ` +
            `tanıtmıyor (araçlar sohbette iki kez görünmesin). Ayrıntı: ${urun.ad} doctor`);
          return [];
        }
      } catch {
        gunluk.appendLine(`${urun.ad} doctor --json okunamadı; MCP sunucusu yine de tanıtılıyor.`);
      }
      const tanim = new vscode.McpStdioServerDefinition(urun.baslik, k.yol, ["mcp"], {THEAIPANEL_TARAYICI_YOK: "1"},
        k.surum);
      if (klasor) tanim.cwd = vscode.Uri.file(klasor);
      return [tanim];
    },
  }));
}

/** Durum çubuğu öğesi: yalnız süren iş varken görünür. */
export function durumCubugu(ctx: vscode.ExtensionContext, komut: string, ipucu: string): vscode.StatusBarItem {
  const o = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 50);
  o.command = komut;
  o.tooltip = ipucu;
  ctx.subscriptions.push(o);
  return o;
}
