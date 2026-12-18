// VS Code sekmesi (webview) ile eklenti arasındaki köprünün denetimleri ve sekmenin HTML'i. VS Code'a bağlı değildir.
//
// Sekme yalnız /api/ altındaki adreslere, yalnız bilinen yöntemlerle ve sınırlı boyutta istek gönderebilir. Başlık,
// anahtar ya da adres sekmeden alınmaz: eklenti bunları kendisi koyar (bkz. sunucu.ts).

import {randomBytes} from "node:crypto";

export const YONTEMLER = ["GET", "POST", "PUT", "DELETE"] as const;
export type Yontem = (typeof YONTEMLER)[number];
export const EN_BUYUK_GOVDE = 4 * 1024 * 1024;

export interface DogrulanmisIstek {
  no: number;
  yontem: Yontem;
  yol: string;
  govde?: string;
}

const YOL = /^\/api(?:\/[A-Za-z0-9%._~-]*)*(?:\?[A-Za-z0-9%._~=&-]*)?$/;

/** Sekmeden gelen istek iletisini denetler; geçersizse hata metni döner. */
export function istegiDogrula(m: unknown): DogrulanmisIstek | string {
  if (!m || typeof m !== "object") return "ileti nesne değil";
  const v = m as Record<string, unknown>;
  if (typeof v.no !== "number" || !Number.isSafeInteger(v.no)) return "ileti numarası yok";
  if (typeof v.yontem !== "string" || !(YONTEMLER as readonly string[]).includes(v.yontem)) return "izin verilmeyen yöntem";
  if (typeof v.yol !== "string" || v.yol.length > 2048 || !YOL.test(v.yol)) return "izin verilmeyen adres";
  const parcalar = v.yol.split("?")[0].split("/");
  for (const p of parcalar) {
    let acik: string;
    try {
      acik = decodeURIComponent(p);
    } catch {
      return "izin verilmeyen adres";
    }
    if (acik === ".." || acik === "." || acik.includes("/") || acik.includes("\\")) return "izin verilmeyen adres";
  }
  if (v.govde !== undefined && v.govde !== null) {
    if (typeof v.govde !== "string") return "gövde metin değil";
    if (v.govde.length > EN_BUYUK_GOVDE) return "istek çok büyük";
    if (v.yontem === "GET" || v.yontem === "DELETE") return "bu yöntemde gövde olmaz";
  }
  return {no: v.no, yontem: v.yontem as Yontem, yol: v.yol, govde: typeof v.govde === "string" ? v.govde : undefined};
}

/** Sekmenin açılacağı sayfa: yalnız /calisma/<ad> gibi güvenli bir yol (uygulamanın kendi `git=` kuralıyla aynı). */
export function gidilecekYol(yol: string | undefined): string {
  return yol && /^\/[A-Za-z0-9%._~/-]*$/.test(yol) ? yol : "/";
}

/** Sekmenin CSP nonce'u: işletim sisteminin kriptografik rastgele kaynağından 144 bit. Nonce tahmin edilemez
 *  olmalıdır; sözde rastgele sayı üreteci bu iş için uygun değildir. base64url: yalnız harf, rakam, "-" ve "_". */
export function nonceUret(): string {
  return randomBytes(18).toString("base64url");
}

function htmlKacis(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

export interface SayfaSecenekleri {
  /** Göreli dosya adı (ör. app.js) → sekmenin yükleyebileceği adres (webview URI). */
  kaynak: (ad: string) => string;
  /** webview.cspSource */
  cspKaynak: string;
  /** Köprü betiğinin adresi (sekmeden önce yüklenir). */
  kopruAdresi: string;
  nonce: string;
  /** Köprünün sayfaya ilettiği ayarlar (ör. açılacak yol). */
  ayarlar: Record<string, string>;
}

/**
 * Arayüzün index.html'ini sekme için yeniden yazar: göreli kaynaklar sekme adresine çevrilir, sıkı CSP eklenir,
 * köprü betiği öbür betiklerden önce yüklenir. Sekme ağa doğrudan istek atamaz (connect-src yalnız blob:).
 */
export function sekmeHtml(indexHtml: string, s: SayfaSecenekleri): string {
  const csp = [
    "default-src 'none'",
    `script-src ${s.cspKaynak} 'nonce-${s.nonce}'`,
    `style-src ${s.cspKaynak}`,
    `img-src ${s.cspKaynak} blob: data:`,
    `font-src ${s.cspKaynak}`,
    "connect-src blob:",
    "base-uri 'none'",
    "form-action 'none'",
  ].join("; ");
  let html = indexHtml.replace(/<meta[^>]+http-equiv=["']?Content-Security-Policy["']?[^>]*>/gi, "");
  html = html.replace(/\b(src|href)=("|')([^"']+)\2/g, (tum, nitelik: string, tirnak: string, deger: string) => {
    if (/^[a-z][a-z0-9+.-]*:/i.test(deger) || deger.startsWith("#") || deger.startsWith("//")) return tum;
    const ad = deger.replace(/^\.?\//, "");
    if (!/^[A-Za-z0-9._/-]+$/.test(ad) || ad.split("/").includes("..")) return tum;
    return `${nitelik}=${tirnak}${htmlKacis(s.kaynak(ad))}${tirnak}`;
  });
  const ayar = htmlKacis(JSON.stringify(s.ayarlar));
  const bas =
    `<meta http-equiv="Content-Security-Policy" content="${csp}">\n` +
    `<script nonce="${s.nonce}" src="${htmlKacis(s.kopruAdresi)}" data-ayarlar="${ayar}"></script>\n`;
  if (/<head[^>]*>/i.test(html)) return html.replace(/<head[^>]*>/i, (h) => h + "\n" + bas);
  return bas + html;
}

/** Türkçe başlıktan görev adı: küçük harf, rakam ve tire (en çok 40 karakter). Boş kalırsa "gorev". */
export function gorevAdi(baslik: string): string {
  const tr: Record<string, string> = {ç: "c", ğ: "g", ı: "i", İ: "i", ö: "o", ş: "s", ü: "u", Ç: "c", Ğ: "g", Ö: "o", Ş: "s", Ü: "u"};
  const ad = baslik
    .replace(/[çğıİöşüÇĞÖŞÜ]/g, (h) => tr[h] || h)
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40)
    .replace(/-+$/g, "");
  return ad || "gorev";
}
