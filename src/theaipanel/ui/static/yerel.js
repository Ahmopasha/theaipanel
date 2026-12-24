// Yerel modeller sayfası (Ollama): kurulum, indirme, silme.
import { bildirim, dugme, oge, yazi } from "./dom.js";
import { kodluMetin } from "./markdown.js";
import { istek, sayfayiYenile } from "./temel.js";
import { gbYaz, metinDoldur, onayPenceresi } from "./ortak.js";

export async function yerelSayfasi(signal) {
  const veri = await istek("/api/yerel", {signal});
  const sayfa = oge("div");
  const hataKutusu = bildirim();
  const durumKutusu = bildirim("status");
  const ustBildirimler = oge("div", null, "ust-bildirimler");
  ustBildirimler.append(durumKutusu, hataKutusu);
  const duzen = oge("div", null, "yerel-duzeni");
  const giris = oge("header", null, "calisma-basligi");
  giris.append(oge("h1", yazi("yerel_modeller")), oge("p", yazi("yerel_giris"), "ikincil-metin"));
  sayfa.append(giris, ustBildirimler, duzen);

  // Her bölüm kendi paneli; başlık panelin ilk öğesidir.
  function bolum(baslikAnahtari, ...icerik) {
    const kutu = oge("section", null, "panel");
    if (baslikAnahtari) kutu.append(oge("h2", yazi(baslikAnahtari).replace("…", "")));
    kutu.append(...icerik);
    duzen.append(kutu);
    return kutu;
  }

  async function yap(tus, eylem) {
    hataKutusu.textContent = "";
    if (tus) tus.disabled = true;
    try {
      await eylem();
      if (!signal.aborted) sayfayiYenile();
    } catch (hata) {
      if (signal.aborted) return;
      hataKutusu.textContent = hata.message;
      if (tus) tus.disabled = false;
    }
  }

  // Süren iş (kurulum, indirme, kaldırma): ilerleme gösterilir, bitince sayfa yenilenir.
  const is_ = veri.is;
  if (is_ && is_.durum === "suruyor") {
    const ad = {kur: "yerel_is_kur", indir: "yerel_is_indir", kaldir: "yerel_is_kaldir"}[is_.eylem];
    const cubuk = oge("progress", null, "ilerleme");
    cubuk.id = "yerel-ilerleme";
    cubuk.max = is_.toplam || 1;
    cubuk.value = is_.toplam ? is_.tamam : 0;
    if (!is_.toplam) cubuk.removeAttribute("value");
    const etiket = oge("label", metinDoldur(ad, {model: is_.model}), "ilerleme-etiketi");
    etiket.htmlFor = cubuk.id;
    const ayrinti = oge("p", is_.toplam ? `${gbYaz(is_.tamam)} / ${gbYaz(is_.toplam)}` : is_.ileti, "ikincil-metin");
    bolum("yerel_suren_is", etiket, cubuk, ayrinti).classList.add("is-kutusu");
    setTimeout(() => { if (!signal.aborted) sayfayiYenile(); }, 1500);
    return sayfa;
  }
  if (is_ && is_.durum === "hata") hataKutusu.textContent = is_.ileti;
  if (is_ && is_.durum === "bitti" && is_.ileti) durumKutusu.textContent = is_.ileti;

  if (!veri.kurulu) {
    const kurTus = dugme("yerel_kur", async () => {
      const secim = await onayPenceresi(metinDoldur("yerel_kur_soru", {aciklama: veri.kurulum}),
        [["evet_kur", "birincil"], ["vazgec"]]);
      if (secim === "evet_kur") await yap(kurTus, () => istek("/api/yerel/kur", {method: "POST", body: {onay: true}}));
    }, "birincil");
    const eylem = oge("div", null, "eylemler bolum-eylemi");
    eylem.append(kurTus);
    bolum("yerel_durum", oge("p", yazi("yerel_kurulu_degil"), "uyari"), oge("p", veri.kurulum ?? "", "ikincil-metin"),
      eylem);
    return sayfa;
  }
  const durumBolumu = bolum("yerel_durum");
  if (!veri.calisiyor) {
    const baslatTus = dugme("yerel_baslat", () => yap(baslatTus, () => istek("/api/yerel/baslat", {method: "POST"})));
    const eylem = oge("div", null, "eylemler bolum-eylemi");
    eylem.append(baslatTus);
    durumBolumu.append(oge("p", yazi("yerel_calismiyor")), eylem);
  } else {
    durumBolumu.append(oge("p", metinDoldur("yerel_calisiyor", {surum: veri.surum})));
  }
  durumBolumu.append(kodluMetin(oge("p", null, "ikincil-metin"), metinDoldur("yerel_bilgiler", {klasor: veri.klasor,
    disk: gbYaz(veri.bos_disk), bellek: gbYaz(veri.bellek)})));

  if (veri.calisiyor) {
    const modeller = bolum("yerel_kurulu_modeller");
    if (!veri.modeller.length) modeller.append(oge("p", yazi("yerel_model_yok"), "bos"));
    const liste = oge("ul", null, "panel-listesi model-listesi");
    for (const m of veri.modeller) {
      const satir = oge("li", null, "model-satiri");
      const silTus = dugme("yerel_sil", async () => {
        let soru = metinDoldur("yerel_sil_soru", {ad: m.ad, boyut: gbYaz(m.boyut)});
        if (m.kullanan?.length) soru += metinDoldur("yerel_sil_kullaniliyor", {roller: m.kullanan.join(", ")});
        const secim = await onayPenceresi(soru, [["evet_model_sil", "tehlike"], ["vazgec"]]);
        if (secim === "evet_model_sil") {
          await yap(silTus, () => istek("/api/yerel/sil", {method: "POST", body: {model: m.ad, onay: true}}));
        }
      }, "tehlike-ikincil");
      // Kullanan roller yoksa da hücre durur: sütunlar her satırda aynı yerde kalır.
      const kullanan = oge("span", m.kullanan?.length ? metinDoldur("yerel_kullanan", {roller: m.kullanan.join(", ")})
        : "", "ikincil-metin");
      // Panel yalnızca kendi indirdiği modeli siler; başkasının yerine aynı sütunda bir not durur.
      const silHucresi = m.panelin ? silTus : oge("span", yazi("yerel_panelin_degil"), "ikincil-metin");
      satir.append(oge("strong", m.ad, "model-adi"), oge("span", gbYaz(m.boyut), "ikincil-metin model-boyutu"),
        kullanan, silHucresi);
      liste.append(satir);
    }
    if (veri.modeller.length) modeller.append(liste, oge("p", yazi("yerel_rol_notu"), "ikincil-metin bolum-notu"));
  }

  // İndirme: önce boyut sorulur, sonra onay penceresi.
  const girdi = oge("input");
  girdi.type = "text";
  girdi.id = "yerel-model-adi";
  girdi.autocomplete = "off";
  girdi.setAttribute("list", "yerel-onerilen");
  girdi.placeholder = veri.onerilen?.[0] ?? "";
  const oneriler = oge("datalist");
  oneriler.id = "yerel-onerilen";
  for (const ad of veri.onerilen ?? []) {
    const secenek = oge("option");
    secenek.value = ad;
    oneriler.append(secenek);
  }
  const etiket = oge("label", yazi("yerel_model_adi"), "alan-etiketi");
  etiket.htmlFor = girdi.id;
  const indirTus = dugme("yerel_indir", async () => {
    const model = girdi.value.trim() || girdi.placeholder;
    hataKutusu.textContent = "";
    indirTus.disabled = true;
    let ozet;
    try {
      ozet = await istek("/api/yerel/ozet", {method: "POST", body: {model}, signal});
    } catch (hata) {
      hataKutusu.textContent = hata.message;
      indirTus.disabled = false;
      return;
    }
    let soru = metinDoldur("yerel_indir_soru", {model: ozet.model, boyut: gbYaz(ozet.boyut),
      disk: gbYaz(ozet.bos_disk), bellek: gbYaz(ozet.bellek), klasor: ozet.klasor});
    if (ozet.uyarilar?.length) soru += " " + ozet.uyarilar.join(" ");
    const secim = await onayPenceresi(soru, [["evet_indir", "birincil"], ["vazgec"]]);
    if (secim !== "evet_indir") {
      indirTus.disabled = false;
      return;
    }
    await yap(indirTus, () => istek("/api/yerel/indir", {method: "POST", body: {model: ozet.model, onay: true}}));
  }, "birincil");
  const satir = oge("div", null, "indirme-satiri");
  satir.append(girdi, oneriler, indirTus);
  bolum("yerel_indir_baslik", oge("p", yazi("yerel_indir_aciklama"), "ikincil-metin"), etiket, satir);

  if (veri.kaldirilabilir) {
    const kaldirTus = dugme("yerel_kaldir", async () => {
      const secim = await onayPenceresi(yazi("yerel_kaldir_soru"),
        [["kaldir_modelsiz", "tehlike"], ["kaldir_modelli", "tehlike"], ["vazgec"]]);
      if (secim === "kaldir_modelsiz" || secim === "kaldir_modelli") {
        await yap(kaldirTus, () => istek("/api/yerel/kaldir", {method: "POST",
          body: {onay: true, modeller: secim === "kaldir_modelli"}}));
      }
    }, "tehlike-ikincil");
    const eylem = oge("div", null, "eylemler bolum-eylemi");
    eylem.append(kaldirTus);
    bolum("yerel_kaldir", oge("p", yazi("yerel_kaldir_aciklama"), "ikincil-metin"), eylem);
  } else if (veri.kurulu && veri.panelin_degil) {
    bolum("yerel_kaldir", oge("p", yazi("yerel_kaldirilamaz"), "ikincil-metin"));
  }
  return sayfa;
}
