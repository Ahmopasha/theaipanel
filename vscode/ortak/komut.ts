// Komutu (theaipanel / theaiworkers) bulma ve sürümünü denetleme. VS Code'a bağlı değildir: birim testleri doğrudan çalıştırır.
//
// Eklenti hiçbir şeyi kendiliğinden kurmaz. Komut yoksa ya da eskiyse kullanıcıya Türkçe söyler ve kurma adımını gösterir.

import * as cp from "node:child_process";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";

export interface KomutBilgisi {
  yol: string;
  surum: string;
}

/** Windows'ta pipx'in koyduğu uzantılar; ötekilerde ad olduğu gibi. */
function adaylar(ad: string, platform: NodeJS.Platform): string[] {
  return platform === "win32" ? [ad + ".exe", ad + ".cmd", ad + ".bat", ad] : [ad];
}

function calistirilabilir(dosya: string, platform: NodeJS.Platform): boolean {
  try {
    const st = fs.statSync(dosya);
    if (!st.isFile()) return false;
    if (platform === "win32") return true;
    fs.accessSync(dosya, fs.constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

/** PATH'te olmasa da pipx ve Homebrew'un olağan klasörleri (VS Code Dock'tan açılınca PATH eksik olabilir). */
export function yedekKlasorler(platform: NodeJS.Platform = process.platform, ev: string = os.homedir()): string[] {
  if (platform === "win32") {
    return [path.join(ev, ".local", "bin"), path.join(ev, "pipx", "bin")];
  }
  return [path.join(ev, ".local", "bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"];
}

/**
 * Komutun tam yolu. Sıra: ayarda verilen yol (varsa ve çalıştırılabilirse yalnız o), PATH, olağan klasörler.
 * Ayardaki yol geçersizse undefined döner: kullanıcının açıkça verdiği yol yerine sessizce başka bir program seçilmez.
 */
export function komutuBul(
  ad: string,
  ayardakiYol?: string,
  ortam: NodeJS.ProcessEnv = process.env,
  platform: NodeJS.Platform = process.platform,
  ev: string = os.homedir(),
): string | undefined {
  const ayar = (ayardakiYol || "").trim();
  if (ayar) {
    const acik = ayar.startsWith("~") ? path.join(ev, ayar.slice(1)) : ayar;
    return path.isAbsolute(acik) && calistirilabilir(acik, platform) ? acik : undefined;
  }
  const klasorler = (ortam.PATH || ortam.Path || "").split(path.delimiter).filter((k) => k && path.isAbsolute(k));
  for (const klasor of [...klasorler, ...yedekKlasorler(platform, ev)]) {
    for (const aday of adaylar(ad, platform)) {
      const dosya = path.join(klasor, aday);
      if (calistirilabilir(dosya, platform)) return dosya;
    }
  }
  return undefined;
}

/** "theaipanel 0.12.1" → "0.12.1". Tanınmazsa undefined. */
export function surumuAyikla(cikti: string, ad: string): string | undefined {
  const m = new RegExp("^" + ad + "\\s+(\\d+)\\.(\\d+)\\.(\\d+)", "m").exec(cikti.trim());
  return m ? `${m[1]}.${m[2]}.${m[3]}` : undefined;
}

/** a < b ise eksi, eşitse 0, büyükse artı. Yalnız üç sayılı sürümler. */
export function surumKarsilastir(a: string, b: string): number {
  const pa = a.split(".").map((x) => parseInt(x, 10) || 0);
  const pb = b.split(".").map((x) => parseInt(x, 10) || 0);
  for (let i = 0; i < 3; i++) {
    if ((pa[i] || 0) !== (pb[i] || 0)) return (pa[i] || 0) - (pb[i] || 0);
  }
  return 0;
}

/** Komutu argüman listesiyle (kabuk yok) çalıştırır; çıktıyı metin olarak döndürür. */
export function calistir(
  yol: string,
  argumanlar: string[],
  secenek: {cwd?: string; zamanAsimiMs?: number; girdi?: string; env?: NodeJS.ProcessEnv} = {},
): Promise<{kod: number | null; cikti: string; hata: string}> {
  return new Promise((coz) => {
    const surec = cp.spawn(yol, argumanlar, {
      cwd: secenek.cwd,
      env: secenek.env ?? process.env,
      shell: false,
      windowsHide: true,
      stdio: ["pipe", "pipe", "pipe"],
    });
    let cikti = "";
    let hata = "";
    let bitti = false;
    const zaman = setTimeout(() => {
      if (!bitti) surec.kill();
    }, secenek.zamanAsimiMs ?? 60000);
    surec.stdout.setEncoding("utf8").on("data", (p: string) => (cikti += p));
    surec.stderr.setEncoding("utf8").on("data", (p: string) => (hata += p));
    surec.on("error", (e) => {
      bitti = true;
      clearTimeout(zaman);
      coz({kod: null, cikti, hata: hata + String(e.message || e)});
    });
    surec.on("close", (kod) => {
      bitti = true;
      clearTimeout(zaman);
      coz({kod, cikti, hata});
    });
    surec.stdin.end(secenek.girdi ?? "");
  });
}

/** Komutu bulur ve sürümünü okur. Bulunamazsa ya da sürüm okunamazsa nedeniyle döner. */
export async function komutBilgisi(
  ad: string,
  ayardakiYol?: string,
): Promise<{bilgi?: KomutBilgisi; neden?: "yok" | "ayar_gecersiz" | "surum_okunamadi"}> {
  const yol = komutuBul(ad, ayardakiYol);
  if (!yol) return {neden: (ayardakiYol || "").trim() ? "ayar_gecersiz" : "yok"};
  const s = await calistir(yol, ["--version"], {zamanAsimiMs: 30000});
  const surum = surumuAyikla(s.cikti + "\n" + s.hata, ad);
  if (!surum) return {neden: "surum_okunamadi"};
  return {bilgi: {yol, surum}};
}
