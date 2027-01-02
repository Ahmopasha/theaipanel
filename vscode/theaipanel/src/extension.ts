// The AI Panel için VS Code eklentisi: yan çubukta çalışmalar, sağ tıkla "Panele incelet", panelin web arayüzü VS Code
// sekmesinde (tarayıcı açılmaz), süren iş durum çubuğunda, MCP sunucusu VS Code'a tanıtılır.
//
// Eklenti hiçbir modeli kendisi çalıştırmaz: her şey `theaipanel` komutunun yerel arayüz sunucusuna yaptırılır.

import * as path from "node:path";
import * as vscode from "vscode";
import {ArayuzSunucusu} from "../../ortak/sunucu";
import {
  altSurecOrtami, ArayuzSekmesi, bilgiBelgeleriniKaydet, calismaKlasoru, durumCubugu, KomutDenetimi, kurulumAdimlariniGoster,
  mcpSunucusunuTanit, paketKlasorundenKaynak, Urun,
} from "../../ortak/vsortak";

export const URUN: Urun = {
  ad: "theaipanel",
  baslik: "The AI Panel",
  enAzSurum: "0.12.1",
  kurulum: "pipx install theaipanel",
  guncelleme: "pipx upgrade theaipanel",
};

/** Web arayüzündeki adlarla aynı (ui/static/metinler.js). */
export const DURUMLAR: Record<string, string> = {
  hazirlik: "Hazırlık",
  kapida: "Karar adımında",
  hakem_eksik: "Hakem raporu eksik",
  karar_bekliyor: "Karar bekliyor",
  yazar_bilgisi: "Yazar bilgisi bekleniyor",
  brief_bekliyor: "Görev tanımı bekleniyor",
  kisaltma: "Kısaltma bekleniyor",
  son_denetim: "Son denetim yarıda kaldı",
  son_kabul: "Son kabul",
  bitti: "Bitti",
  calisiyor: "Çalışıyor",
  hata: "Hata",
  yarim: "Yarıda kaldı",
  bilinmiyor: "Bilinmiyor",
};
const SIZI_BEKLIYOR = new Set(["kapida", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor", "kisaltma", "son_kabul",
  "hakem_eksik", "yarim"]);

/** Web arayüzünün "Yeni çalışma" taslağını sakladığı anahtar (ui/static/app.js: TASLAK_ONEKI + "yeni"). */
export const YENI_TASLAK_ANAHTARI = "theaipanel-taslak:yeni";
const UZANTILAR = ["md", "txt", "tex"];
const EN_BUYUK_METIN = 2 * 1024 * 1024;
const KOMUT_YOK = "theaipanel komutu yok";

interface Calisma {
  ad: string;
  durum: string;
  tur?: number | null;
  max_tur?: number | null;
  guncelleme?: string;
}

class CalismaAgaci implements vscode.TreeDataProvider<Calisma> {
  private degisti = new vscode.EventEmitter<void>();
  readonly onDidChangeTreeData = this.degisti.event;
  private sonListe: Calisma[] = [];
  private sonImza = "";

  constructor(private readonly komut: KomutDenetimi, private readonly sunucu: ArayuzSunucusu,
              private readonly gunluk: vscode.OutputChannel) {}

  get liste(): Calisma[] {
    return this.sonListe;
  }

  yenile(): void {
    this.sonImza = "";
    this.degisti.fire();
  }

  /** Arka planda okur; liste değiştiyse ağacı yeniler. Sunucu açık değilse açmaz. */
  async yokla(): Promise<void> {
    if (!this.sunucu.calisiyor()) return;
    try {
      const yeni = await this.oku();
      const imza = JSON.stringify(yeni);
      if (imza !== this.sonImza) {
        this.sonImza = imza;
        this.degisti.fire();
      }
    } catch {
      /* sunucu kapandıysa sonraki açılışta yeniden okunur */
    }
  }

  private async oku(): Promise<Calisma[]> {
    const y = await this.sunucu.istek("GET", "/api/calismalar");
    if (y.durum !== 200) throw new Error(`liste okunamadı (${y.durum})`);
    const v = JSON.parse(y.govde) as {calismalar?: Calisma[]};
    this.sonListe = Array.isArray(v.calismalar) ? v.calismalar.filter((c) => typeof c.ad === "string") : [];
    return this.sonListe;
  }

  async getChildren(oge?: Calisma): Promise<Calisma[]> {
    if (oge) return [];
    const k = await this.komut.al(true);
    await vscode.commands.executeCommand("setContext", "theaipanel.komutYok", !k);
    if (!k) return [];
    try {
      const liste = await this.oku();
      this.sonImza = JSON.stringify(liste);
      return liste;
    } catch (e) {
      this.gunluk.appendLine(`Çalışmalar okunamadı: ${String((e as Error).message || e)}`);
      void vscode.window.showWarningMessage("The AI Panel: çalışmalar okunamadı. Ayrıntı: Çıktı > The AI Panel.");
      return [];
    }
  }

  getTreeItem(c: Calisma): vscode.TreeItem {
    const o = new vscode.TreeItem(c.ad, vscode.TreeItemCollapsibleState.None);
    const durum = DURUMLAR[c.durum] || DURUMLAR.bilinmiyor;
    const tur = c.tur ? ` · tur ${c.tur}${c.max_tur ? "/" + c.max_tur : ""}` : "";
    o.description = durum + tur;
    o.tooltip = new vscode.MarkdownString(`**${c.ad}**\n\n${durum}${tur}` +
      (c.guncelleme ? `\n\nGüncelleme: ${c.guncelleme.replace("T", " ")}` : ""));
    o.iconPath = new vscode.ThemeIcon(
      c.durum === "calisiyor" ? "sync~spin" : c.durum === "bitti" ? "pass" : c.durum === "hata" ? "error"
        : SIZI_BEKLIYOR.has(c.durum) ? "bell-dot" : "circle-outline");
    o.contextValue = "calisma";
    o.command = {command: "theaipanel.calismayiAc", title: "Aç", arguments: [c]};
    return o;
  }
}

export interface PanelApi {
  sunucu: ArayuzSunucusu;
  sekme: ArayuzSekmesi;
  agac: {liste: Calisma[]; yokla(): Promise<void>};
}

export function activate(ctx: vscode.ExtensionContext): PanelApi {
  const gunluk = vscode.window.createOutputChannel("The AI Panel");
  ctx.subscriptions.push(gunluk);
  const komut = new KomutDenetimi(ctx, URUN, gunluk);

  // Sunucu ilk gerektiğinde başlar; komut o an bulunur ve sürümü denetlenir.
  const sunucu = new ArayuzSunucusu({
    urun: "theaipanel",
    komut: async () => {
      const k = await komut.al();
      if (!k) throw new Error(KOMUT_YOK);
      return k.yol;
    },
    cwd: calismaKlasoru(),
    env: altSurecOrtami(),
    gunluk: (s) => gunluk.appendLine(s),
  });
  ctx.subscriptions.push({dispose: () => sunucu.durdur()});

  const sekme = new ArayuzSekmesi(ctx, URUN, sunucu, paketKlasorundenKaynak, gunluk);
  const agac = new CalismaAgaci(komut, sunucu, gunluk);
  const gorunum = vscode.window.createTreeView("theaipanel.calismalar", {treeDataProvider: agac, showCollapseAll: false});
  ctx.subscriptions.push(gorunum);
  bilgiBelgeleriniKaydet(ctx, "theaipanel-bilgi");
  // Yan çubuk yeniden açıldığında liste beklemeden tazelenir (kapalıyken yoklama seyrek).
  ctx.subscriptions.push(gorunum.onDidChangeVisibility((o) => {
    if (o.visible) void agac.yokla();
  }));

  const cubuk = durumCubugu(ctx, "theaipanel.ac", "The AI Panel: arayüzü aç");
  const cubuguGuncelle = () => {
    const suren = agac.liste.filter((c) => c.durum === "calisiyor");
    const bekleyen = agac.liste.filter((c) => SIZI_BEKLIYOR.has(c.durum));
    if (suren.length) {
      cubuk.text = `$(sync~spin) Panel: ${suren.length === 1 ? suren[0].ad : suren.length + " çalışma"} sürüyor`;
      cubuk.show();
    } else if (bekleyen.length) {
      cubuk.text = `$(bell-dot) Panel: ${bekleyen.length} çalışma sizi bekliyor`;
      cubuk.show();
    } else {
      cubuk.hide();
    }
  };
  ctx.subscriptions.push(agac.onDidChangeTreeData(() => setTimeout(cubuguGuncelle, 0)));

  // Yoklama: yalnız sunucu açıkken; görünüm açıksa ya da süren iş varsa sık.
  let sayac = 0;
  const zaman = setInterval(() => {
    sayac++;
    const sik = gorunum.visible || agac.liste.some((c) => c.durum === "calisiyor");
    if (sik || sayac % 6 === 0) void agac.yokla().then(cubuguGuncelle);
  }, 5000);
  ctx.subscriptions.push({dispose: () => clearInterval(zaman)});

  const sekmeyiAc = async (yol?: string) => {
    try {
      await sekme.ac(yol);
    } catch (e) {
      const mesaj = String((e as Error).message || e);
      gunluk.appendLine(`Arayüz açılamadı: ${mesaj}`);
      if (mesaj !== KOMUT_YOK) {
        const sec = await vscode.window.showErrorMessage(`The AI Panel arayüzü açılamadı: ${mesaj}`, "Çıktıyı göster");
        if (sec) gunluk.show();
      }
    }
  };

  ctx.subscriptions.push(
    vscode.commands.registerCommand("theaipanel.ac", () => sekmeyiAc("/")),
    vscode.commands.registerCommand("theaipanel.yeni", () => sekmeyiAc("/yeni")),
    vscode.commands.registerCommand("theaipanel.yenile", () => {
      komut.sifirla();
      agac.yenile();
    }),
    vscode.commands.registerCommand("theaipanel.kurulum", () => kurulumAdimlariniGoster(URUN)),
    vscode.commands.registerCommand("theaipanel.cikti", () => gunluk.show()),
    vscode.commands.registerCommand("theaipanel.calismayiAc", (c?: Calisma) => {
      if (c && typeof c.ad === "string") return sekmeyiAc("/calisma/" + encodeURIComponent(c.ad));
      return sekmeyiAc("/");
    }),
    vscode.commands.registerCommand("theaipanel.incelet", (uri?: vscode.Uri) => incelet(uri)),
  );

  async function incelet(uri?: vscode.Uri): Promise<void> {
    const hedef = uri instanceof vscode.Uri ? uri : vscode.window.activeTextEditor?.document.uri;
    if (!hedef) {
      void vscode.window.showWarningMessage("İncelenecek bir dosya seçin (.md, .txt ya da .tex).");
      return;
    }
    const uzanti = path.extname(hedef.path).slice(1).toLowerCase();
    if (!UZANTILAR.includes(uzanti)) {
      void vscode.window.showWarningMessage("Panel yalnız .md, .txt ve .tex dosyalarını inceler.");
      return;
    }
    // Açık ve kaydedilmemiş bir dosyada düzenleyicideki metin alınır.
    const belge = await vscode.workspace.openTextDocument(hedef);
    const metin = belge.getText();
    if (!metin.trim()) {
      void vscode.window.showWarningMessage("Dosya boş.");
      return;
    }
    if (Buffer.byteLength(metin, "utf8") > EN_BUYUK_METIN) {
      void vscode.window.showWarningMessage("Dosya panelin kabul ettiği boyuttan (2 MB) büyük.");
      return;
    }
    const ad = path.basename(hedef.path, path.extname(hedef.path));
    await sekmeyiAc();
    if (!sekme.acik()) return;
    sekme.gonder({tur: "taslak", anahtar: YENI_TASLAK_ANAHTARI, veri: {ad, metin, uzanti}});
    void vscode.window.showInformationMessage(
      `"${path.basename(hedef.path)}" Yeni çalışma formuna kondu. Görev tanımını yazıp sonraki adıma geçin; hiçbir şey ` +
      "siz onaylamadan gönderilmez.");
  }

  mcpSunucusunuTanit(ctx, URUN, komut, gunluk);

  return {sunucu: sunucu, sekme, agac};
}

export function deactivate(): void {
  // Sunucunun standart girdisi eklenti süreciyle birlikte kapanır; sunucu süren iş bitince kendisi kapanır.
}
