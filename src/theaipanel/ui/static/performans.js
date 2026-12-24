// Kim ne yaptı: rol ve model başına rapor, paylaşılabilir görsel (PNG/SVG) ve Markdown tablo.
import { bildirim, dugme, dugmeBekliyor, oge, yazi } from "./dom.js";
import { markdown } from "./markdown.js";
import { istek } from "./temel.js";
import { panoyaKopyala } from "./ortak.js";

export function dosyaIndir(blob, dosyaAdi) {
  const url = URL.createObjectURL(blob);
  const a = oge("a");
  a.href = url;
  a.download = dosyaAdi;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

export function svgdenPng(svgMetni, olcek = 2) {
  return new Promise((coz, reddet) => {
    const url = URL.createObjectURL(new Blob([svgMetni], {type: "image/svg+xml"}));
    const resim = new Image();
    resim.onload = () => {
      try {
        const tuval = document.createElement("canvas");
        tuval.width = resim.naturalWidth * olcek;
        tuval.height = resim.naturalHeight * olcek;
        const cizim = tuval.getContext("2d");
        cizim.scale(olcek, olcek);
        cizim.drawImage(resim, 0, 0);
        tuval.toBlob((blob) => (blob ? coz(blob) : reddet(new Error("png"))), "image/png");
      } catch (hata) {
        reddet(hata);
      } finally {
        URL.revokeObjectURL(url);
      }
    };
    resim.onerror = () => { URL.revokeObjectURL(url); reddet(new Error("svg")); };
    resim.src = url;
  });
}

// birincil: indirme düğmesi yalnızca kendi sayfasında birincildir; çalışma sayfasında birincil eylem karardır.
export function performansIcerigi(veri, dosyaAdi, birincil = false) {
  const kutu = oge("div", null, "performans-icerigi");
  if (!veri.rapor) {
    kutu.append(oge("p", yazi("kim_ne_yapti_bos"), "bos"));
    return kutu;
  }
  const hakemVar = veri.rapor.satirlar.some((s) => s.rol === "hakem" || s.rol === "imla");
  if (!hakemVar) {
    kutu.append(oge("p", yazi("kim_ne_yapti_bos"), "bos"));
    return kutu;
  }
  // Görselin rengi: açık ya da koyu kart. Önizleme ve indirilen dosya seçilen kartla aynıdır; ilk seçim sayfanın temasıdır.
  const koyuVar = Boolean(veri.svg_koyu);
  let tema = koyuVar && globalThis.matchMedia?.("(prefers-color-scheme: dark)")?.matches ? "koyu" : "acik";
  const svgMetni = () => (tema === "koyu" ? veri.svg_koyu : veri.svg);
  const svgBlob = () => new Blob([svgMetni()], {type: "image/svg+xml"});
  const dosya = (uzanti) => dosyaAdi + (tema === "koyu" ? "-koyu" : "") + uzanti;
  const gorsel = oge("img", null, "performans-gorseli");
  gorsel.alt = yazi("kim_ne_yapti_gorsel");
  gorsel.addEventListener("load", () => URL.revokeObjectURL(gorsel.src));
  const temaSecimi = oge("div", null, "gorsel-temasi");
  temaSecimi.setAttribute("role", "group");
  const temaEtiketi = oge("span", yazi("gorsel_rengi"), "ikincil-metin");
  temaEtiketi.id = "gorsel-rengi-" + dosyaAdi;
  temaSecimi.setAttribute("aria-labelledby", temaEtiketi.id);
  const temaTuslari = {acik: dugme("gorsel_acik", () => temaSec("acik")), koyu: dugme("gorsel_koyu", () => temaSec("koyu"))};
  temaSecimi.append(temaEtiketi, temaTuslari.acik, temaTuslari.koyu);
  temaSecimi.hidden = !koyuVar;
  function temaSec(yeni) {
    tema = yeni;
    gorsel.src = URL.createObjectURL(svgBlob());
    for (const [ad, tus] of Object.entries(temaTuslari)) tus.setAttribute("aria-pressed", String(ad === tema));
  }
  temaSec(tema);
  const durum = oge("span", null, "ikincil-metin");
  durum.setAttribute("role", "status");
  const eylemler = oge("div", null, "performans-eylemleri");
  const pngTus = dugme("png_indir", async () => {
    const birak = dugmeBekliyor(pngTus, "hazirlaniyor");
    pngTus.disabled = true;
    try {
      dosyaIndir(await svgdenPng(svgMetni()), dosya(".png"));
      durum.textContent = "";
    } catch {
      durum.textContent = yazi("png_hatasi");
    } finally {
      birak();
      pngTus.disabled = false;
    }
  }, birincil ? "birincil" : null);
  const svgTus = dugme("svg_indir", () => dosyaIndir(svgBlob(), dosya(".svg")));
  const kopyaTus = dugme("tabloyu_kopyala", async () => {
    const tamam = await panoyaKopyala(veri.markdown);
    durum.textContent = yazi(tamam ? "kopyalandi" : "kopyalanamadi");
    setTimeout(() => { durum.textContent = ""; }, 2500);
  });
  eylemler.append(pngTus, svgTus, kopyaTus, durum);
  const tablo = oge("details", null, "performans-tablosu");
  tablo.append(oge("summary", yazi("tablo")), markdown(veri.markdown));
  kutu.append(temaSecimi, gorsel, eylemler, tablo);
  return kutu;
}

export function performansKutusu(url, dosyaAdi, acik, degisti, signal) {
  const bolum = oge("details", null, "panel performans");
  bolum.append(oge("summary", yazi("kim_ne_yapti")));
  const govde = oge("div");
  govde.append(oge("p", yazi("kim_ne_yapti_aciklama"), "ikincil-metin"));
  const hata = bildirim();
  const yer = oge("div");
  govde.append(hata, yer);
  bolum.append(govde);
  let yuklendi = false;
  async function yukle() {
    if (yuklendi) return;
    yuklendi = true;
    yer.replaceChildren(oge("p", yazi("yukleniyor"), "bos"));
    try {
      const veri = await istek(url, {signal});
      if (signal.aborted) return;
      yer.replaceChildren(performansIcerigi(veri, dosyaAdi));
    } catch (h) {
      if (signal.aborted) return;
      yuklendi = false;
      yer.replaceChildren();
      hata.textContent = h.message;
    }
  }
  bolum.addEventListener("toggle", () => {
    degisti(bolum.open);
    if (bolum.open) yukle();
  });
  if (acik) {
    bolum.open = true;
    yukle();
  }
  return bolum;
}

export async function performansSayfasi(signal) {
  const veri = await istek("/api/performans", {signal});
  const sayfa = oge("div");
  const bolum = oge("section", null, "panel performans");
  bolum.append(oge("h2", yazi("butun_calismalar")), oge("p", yazi("kim_ne_yapti_aciklama"), "ikincil-metin"),
    oge("p", yazi("kim_ne_yapti_hepsi"), "ikincil-metin"),
    performansIcerigi(veri, "kim-ne-yapti-tum-calismalar", true));
  sayfa.append(oge("h1", yazi("kim_ne_yapti")), bolum);
  return sayfa;
}
