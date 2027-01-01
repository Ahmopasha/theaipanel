// Oturum anahtarı, sunucu istekleri ve tarayıcıda saklanan kaydedilmemiş taslaklar.
import { yazi } from "./dom.js";

let belirtec;

export function belirtecVar() {
  return Boolean(belirtec);
}

// Sayfayı yeniden çizen işlev app.js'tedir; alt sayfalar ona bu kancayla ulaşır (modüller birbirini döngüyle
// içe aktarmasın diye).
let sayfaYenileyici = () => {};

export function sayfaYenileyiciyiAyarla(islev) {
  sayfaYenileyici = islev;
}

export function sayfayiYenile() {
  return sayfaYenileyici();
}

// Kaydedilmemiş taslaklar tarayıcıda (localStorage) tutulur: sayfadan ayrılınca ya da sekme kapanınca kaybolmaz.
export const TASLAK_ONEKI = "theaipanel-taslak:";
export const kirliTaslaklar = new Set();

export function taslakOku(anahtar) {
  try {
    const ham = localStorage.getItem(TASLAK_ONEKI + anahtar);
    return ham ? JSON.parse(ham) : null;
  } catch {
    return null;
  }
}

export function taslakYaz(anahtar, veri) {
  kirliTaslaklar.add(anahtar);
  try {
    localStorage.setItem(TASLAK_ONEKI + anahtar, JSON.stringify(veri));
  } catch {
    // Depolama kapalı ya da dolu: taslak yalnızca sayfada kalır; sekme kapanırken tarayıcı uyarır.
  }
}

export function taslakSil(anahtar) {
  kirliTaslaklar.delete(anahtar);
  try {
    localStorage.removeItem(TASLAK_ONEKI + anahtar);
  } catch {
    // yok sayılır
  }
}

// Sekme kapatılırken kaydedilmemiş bir şey varsa tarayıcının kendi uyarısı çıkar (tarayıcılar özel metne izin vermez).
window.addEventListener("beforeunload", (olay) => {
  if (!kirliTaslaklar.size) return;
  olay.preventDefault();
  olay.returnValue = "";
});

export async function istek(url, {method = "GET", body, signal} = {}) {
  const headers = {"X-Theaipanel-Belirtec": belirtec};
  const secenekler = {method, headers, credentials: "omit", mode: "same-origin", signal};
  if (method === "POST" || method === "PUT") {
    headers["Content-Type"] = "application/json";
    secenekler.body = JSON.stringify(body ?? {});
  }
  const yanit = await fetch(url, secenekler).catch((hata) => {
    if (hata.name === "AbortError") throw hata;
    throw new Error(yazi("baglanti_hatasi"));
  });
  const veri = await yanit.json().catch(() => null);
  if (!yanit.ok || !veri) {
    const kod = veri?.kod;
    const oturumHatasi = yanit.status === 403 && (kod === "oturum_yok" || kod === "origin");
    const mesaj = oturumHatasi ? yazi(kod) : veri?.hata || yazi("baglanti_hatasi");
    throw Object.assign(new Error(mesaj), {
      durum: yanit.status, kod, satirlar: veri?.satirlar, alan: veri?.alan, alicilar: veri?.alicilar,
      alicilarIzi: veri?.alicilar_izi, imza: veri?.imza, degisen: veri?.degisen,
      gorunmezSatirlar: veri?.gorunmez_satirlar, gorunmezIzi: veri?.gorunmez_izi,
    });
  }
  return veri;
}

export function belirteciAl() {
  const parca = location.hash;
  const belirtecParcasi = parca.startsWith("#t=");
  const parametreler = belirtecParcasi ? new URLSearchParams(parca.slice(1)) : null;
  const yeni = parametreler?.get("t");
  // Panel (pencere açılamadığında) doğrudan bir çalışmanın sayfasını açabilir: #t=...&git=/calisma/<ad>
  const git = parametreler?.get("git");
  const hedef = git && /^\/[A-Za-z0-9%._~\/-]*$/.test(git) ? "#" + git : "";
  try {
    if (yeni) {
      belirtec = yeni;
      sessionStorage.setItem("theaipanel-belirtec", belirtec);
    } else if (!belirtec) {
      belirtec = sessionStorage.getItem("theaipanel-belirtec");
    }
  } catch {
    // Depolama erişimi kapalıysa URL'den alınan belirteç sayfanın belleğinde kalır.
  } finally {
    if (belirtecParcasi) history.replaceState(null, "", location.pathname + location.search + hedef);
  }
}
