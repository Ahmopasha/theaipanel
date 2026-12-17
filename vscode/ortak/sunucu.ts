// Yerel arayüz sunucusu (`theaipanel ui` ya da `theaiworkers ui`) ile bağlantı. VS Code'a bağlı değildir.
//
// Sunucu `--json-ready --parent-stdin` ile başlatılır: hazır olunca standart çıktıya tek satır JSON yazar (port, oturum
// anahtarı, başlık adı), standart girdisi kapanınca (eklenti kapandı ya da çöktü) süren iş bitince kendisi kapanır.
//
// Güvenlik: oturum anahtarı yalnız bu süreçte (eklentinin ana sürecinde) kalır. VS Code sekmesi (webview) anahtarı
// hiç görmez; istekleri bu sınıfa iletir, istek buradan 127.0.0.1'e anahtarla ve sunucunun beklediği aynı kaynak
// (Origin) başlığıyla gider. Sunucunun Host, Origin ve anahtar denetimleri değişmez.

import * as cp from "node:child_process";
import * as http from "node:http";

export interface HazirSatiri {
  ready: true;
  format: number;
  product: string;
  version: string;
  host: string;
  port: number;
  token: string;
  token_header: string;
  pid?: number;
  static?: string;
}

export interface IstekYaniti {
  durum: number;
  govde: string;
}

const EN_UZUN_SATIR = 64 * 1024;
const EN_BUYUK_YANIT = 64 * 1024 * 1024;

/** Hazır satırını doğrular. Beklenen ürün değilse, adres yerel değilse ya da alanlar eksikse hata iletisi döner. */
export function hazirSatiriniCoz(satir: string, urun: string): HazirSatiri | string {
  let v: unknown;
  try {
    v = JSON.parse(satir);
  } catch {
    return "hazır satırı JSON değil";
  }
  if (!v || typeof v !== "object") return "hazır satırı nesne değil";
  const h = v as Record<string, unknown>;
  if (h.ready !== true) return "hazır değil";
  if (h.format !== 1) return `bilinmeyen biçim: ${String(h.format)}`;
  if (h.product !== urun) return `beklenmeyen ürün: ${String(h.product)}`;
  if (h.host !== "127.0.0.1") return "sunucu yerel adreste değil";
  if (typeof h.port !== "number" || !Number.isInteger(h.port) || h.port < 1 || h.port > 65535) return "geçersiz port";
  if (typeof h.token !== "string" || h.token.length < 16) return "oturum anahtarı yok";
  if (typeof h.token_header !== "string" || !/^X-[A-Za-z-]{1,60}$/.test(h.token_header)) return "geçersiz başlık adı";
  if (typeof h.version !== "string") return "sürüm yok";
  if (h.static !== undefined && typeof h.static !== "string") return "geçersiz statik klasör";
  return h as unknown as HazirSatiri;
}

/** 127.0.0.1'deki sunucuya istek: anahtar başlığı ve aynı kaynak Origin'i eklenir; başka başlık geçmez. */
export function yerelIstek(
  h: Pick<HazirSatiri, "port" | "token" | "token_header">,
  yontem: string,
  yol: string,
  govde?: string,
  zamanAsimiMs = 120000,
): Promise<IstekYaniti> {
  return new Promise((coz, reddet) => {
    const basliklar: Record<string, string> = {
      [h.token_header]: h.token,
      Origin: `http://127.0.0.1:${h.port}`,
      Accept: "application/json",
    };
    const veri = govde !== undefined ? Buffer.from(govde, "utf8") : undefined;
    if (veri) {
      basliklar["Content-Type"] = "application/json";
      basliklar["Content-Length"] = String(veri.length);
    }
    const istek = http.request(
      {host: "127.0.0.1", port: h.port, method: yontem, path: yol, headers: basliklar, timeout: zamanAsimiMs},
      (yanit) => {
        const parcalar: Buffer[] = [];
        let boy = 0;
        yanit.on("data", (p: Buffer) => {
          boy += p.length;
          if (boy > EN_BUYUK_YANIT) {
            istek.destroy(new Error("yanıt çok büyük"));
            return;
          }
          parcalar.push(p);
        });
        yanit.on("end", () => coz({durum: yanit.statusCode || 0, govde: Buffer.concat(parcalar).toString("utf8")}));
        yanit.on("error", reddet);
      },
    );
    istek.on("timeout", () => istek.destroy(new Error("zaman aşımı")));
    istek.on("error", reddet);
    if (veri) istek.write(veri);
    istek.end();
  });
}

/** Statik bir dosyayı (anahtarsız) okur: TheAIWorkers onay sayfasının HTML/JS/CSS'i Python içinde tutulur. */
export function yerelStatik(port: number, yol: string): Promise<IstekYaniti> {
  return new Promise((coz, reddet) => {
    const istek = http.get({host: "127.0.0.1", port, path: yol, timeout: 30000}, (yanit) => {
      const parcalar: Buffer[] = [];
      yanit.on("data", (p: Buffer) => parcalar.push(p));
      yanit.on("end", () => coz({durum: yanit.statusCode || 0, govde: Buffer.concat(parcalar).toString("utf8")}));
      yanit.on("error", reddet);
    });
    istek.on("timeout", () => istek.destroy(new Error("zaman aşımı")));
    istek.on("error", reddet);
  });
}

export interface SunucuSecenekleri {
  urun: string;
  /** Komutun yolu ya da onu bulan işlev (ilk başlatmada çağrılır; hata fırlatırsa sunucu açılmaz). */
  komut: string | (() => Promise<string>);
  cwd?: string;
  env?: NodeJS.ProcessEnv;
  gunluk?: (satir: string) => void;
  zamanAsimiMs?: number;
}

/** Tek bir arayüz sunucusu süreci. baslat() yeniden çağrılırsa çalışan süreç kullanılır. */
export class ArayuzSunucusu {
  private surec?: cp.ChildProcess;
  private hazir?: HazirSatiri;
  private bekleyen?: Promise<HazirSatiri>;
  private kapanisDinleyicileri: Array<() => void> = [];

  constructor(private readonly s: SunucuSecenekleri) {}

  get bilgi(): HazirSatiri | undefined {
    return this.hazir;
  }

  calisiyor(): boolean {
    return !!this.hazir && !!this.surec && this.surec.exitCode === null;
  }

  kapaninca(f: () => void): void {
    this.kapanisDinleyicileri.push(f);
  }

  baslat(): Promise<HazirSatiri> {
    if (this.calisiyor()) return Promise.resolve(this.hazir as HazirSatiri);
    if (this.bekleyen) return this.bekleyen;
    const komutAl = typeof this.s.komut === "string" ? Promise.resolve(this.s.komut) : this.s.komut();
    this.bekleyen = komutAl.then((komut) => this.surecBaslat(komut), (e) => {
      this.bekleyen = undefined;
      throw e;
    });
    return this.bekleyen;
  }

  private surecBaslat(komut: string): Promise<HazirSatiri> {
    return new Promise<HazirSatiri>((coz, reddet) => {
      const surec = cp.spawn(komut, ["ui", "--json-ready", "--parent-stdin"], {
        cwd: this.s.cwd,
        env: this.s.env ?? process.env,
        shell: false,
        windowsHide: true,
        stdio: ["pipe", "pipe", "pipe"],
      });
      this.surec = surec;
      let tampon = "";
      let sonuclandi = false;
      const bitir = (hata?: Error, h?: HazirSatiri) => {
        if (sonuclandi) return;
        sonuclandi = true;
        clearTimeout(zaman);
        this.bekleyen = undefined;
        if (hata) {
          try {
            surec.stdin?.end();
            surec.kill();
          } catch {
            /* süreç zaten kapanmış */
          }
          reddet(hata);
        } else if (h) {
          this.hazir = h;
          coz(h);
        }
      };
      const zaman = setTimeout(
        () => bitir(new Error(`${this.s.urun} arayüzü ${Math.round((this.s.zamanAsimiMs ?? 30000) / 1000)} sn içinde hazır olmadı`)),
        this.s.zamanAsimiMs ?? 30000,
      );
      surec.stdout?.setEncoding("utf8").on("data", (p: string) => {
        if (sonuclandi) return;
        tampon += p;
        if (tampon.length > EN_UZUN_SATIR) return bitir(new Error("hazır satırı çok uzun"));
        let i: number;
        while ((i = tampon.indexOf("\n")) >= 0) {
          const satir = tampon.slice(0, i).trim();
          tampon = tampon.slice(i + 1);
          if (!satir.startsWith("{")) continue;
          const sonuc = hazirSatiriniCoz(satir, this.s.urun);
          if (typeof sonuc === "string") return bitir(new Error(sonuc));
          return bitir(undefined, sonuc);
        }
      });
      surec.stderr?.setEncoding("utf8").on("data", (p: string) => {
        for (const satir of p.split(/\r?\n/)) if (satir.trim()) this.s.gunluk?.(satir);
      });
      surec.on("error", (e) => bitir(e));
      surec.on("close", (kod) => {
        bitir(new Error(`${this.s.urun} arayüzü kapandı (çıkış kodu ${kod})`));
        if (this.surec === surec) {
          this.surec = undefined;
          this.hazir = undefined;
          for (const f of this.kapanisDinleyicileri) f();
        }
      });
    });
  }

  /** Standart girdiyi kapatır: sunucu süren iş bitince kendisi kapanır. */
  durdur(): void {
    const s = this.surec;
    if (!s) return;
    try {
      s.stdin?.end();
    } catch {
      /* yok sayılır */
    }
  }

  async istek(yontem: string, yol: string, govde?: string): Promise<IstekYaniti> {
    const h = await this.baslat();
    return yerelIstek(h, yontem, yol, govde);
  }
}
