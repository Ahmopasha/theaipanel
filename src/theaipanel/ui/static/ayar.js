// Ayarlar: roller, modeller ve genel alanlar (genel ayarlar ile çalışmaya özel ayarlar aynı formu kullanır).
import { baglanti, bildirim, dugme, dugmeBekliyor, oge, yazi } from "./dom.js";
import { istek } from "./temel.js";
import { alan, calismaYolu, metinDoldur, secici } from "./ortak.js";

export function ayarAlani(anahtar, kontrol, etiket = anahtar) {
  const kutu = oge("div", null, "ayar-alani");
  kutu.dataset.ayarAlani = anahtar;
  kutu.append(alan(etiket, kontrol, kontrol.type === "checkbox" ? "onay-kutusu" : null));
  return kutu;
}

export function ayarSecici(degerler, deger, etiketle, kullanilamiyor) {
  const giris = secici(degerler, deger, etiketle);
  // Eski yapılandırmadaki bir değer artık seçilemiyorsa düzeltmek için görünür bırak.
  if (deger && !degerler.includes(deger)) {
    const secenek = oge("option", kullanilamiyor + " (" + yazi("kullanilamiyor") + ")");
    secenek.value = deger;
    secenek.disabled = true;
    giris.append(secenek);
    giris.value = deger;
  }
  return giris;
}

export function ayarModeli(adaptor, deger) {
  const metin = oge("input");
  const modeller = new Map((adaptor?.modeller ?? []).map(([ad, aciklama, efor]) => [ad, {aciklama, efor}]));
  const ozel = "*"; // Geçerli model adlarında yıldız bulunmaz.
  const secim = deger && !modeller.has(deger) ? ozel : deger ?? "";
  const giris = secici(["", ...modeller.keys(), ozel], secim, (v) => {
    if (!v) return yazi("cli_varsayilani");
    return v === ozel ? yazi("ozel_model") : modeller.get(v)?.aciklama || v;
  });
  const kutu = ayarAlani("model", giris);
  const ozelAlan = alan("ozel_model_adi", metin);
  metin.value = secim === ozel ? deger : "";
  ozelAlan.hidden = secim !== ozel;
  giris.addEventListener("change", () => {
    ozelAlan.hidden = giris.value !== ozel;
    if (!ozelAlan.hidden) metin.focus();
  });
  kutu.append(ozelAlan);
  const oku = () => (giris.value === ozel ? metin.value : giris.value) || null;
  return {kutu, oku, gomuluEfor: () => modeller.get(oku())?.efor || null};
}

export const BOS_AYAR_ROLU = {adapter: "", model: null, effort: null};

// Hazır ayarlar: kurulum sihirbazındaki (theaipanel setup --preset) ile aynı kural. hakem: etkin hakem sayısı
// (null: hepsi), tur: tur sınırı.
export const HAZIR_AYARLAR = {tek: {hakem: 1, tur: 2}, hizli: {hakem: 2, tur: 3}, dengeli: {hakem: 3, tur: 5}, titiz: {hakem: null, tur: 6}};

// Bir aracın seçilebilir eforlarından (düşükten yükseğe sıralı) hazır ayara uyanı; uyan yoksa "" (CLI varsayılanı).
export function hazirEfor(eforlar, hazir, onerilen) {
  if (hazir === "hizli") return ["medium", "low"].find((v) => eforlar.includes(v)) ?? "";
  if (hazir === "titiz") return eforlar[eforlar.length - 1] ?? "";
  const adaylar = ["high", onerilen].filter((v) => eforlar.includes(v));
  return adaylar.sort((a, b) => eforlar.indexOf(b) - eforlar.indexOf(a))[0] ?? "";
}

export function ayarRolu(rol, katalog, secenekler) {
  const adlar = ["", ...secenekler.map((adaptor) => adaptor.ad)];
  const secili = rol?.adapter ?? "";
  const adaptorAdi = (ad) => katalog.get(ad)?.marka ?? ad;
  const adaptor = ayarSecici(adlar, secili, (v) => v ? adaptorAdi(v) : yazi("adaptor_sec"), adaptorAdi(secili));
  const kutu = oge("div", null, "ayar-rolu");
  const ayrinti = oge("div", null, "ayar-alanlari");
  kutu.append(ayarAlani("adapter", adaptor), ayrinti);
  let model;
  let efor;

  function goster(onceki) {
    ayrinti.replaceChildren();
    if (!adaptor.value) return;
    const bilgi = katalog.get(adaptor.value);
    model = ayarModeli(bilgi, onceki?.model);
    const eforlar = bilgi?.eforlar ?? [];
    const yasaklar = bilgi?.yasak_eforlar ?? [];
    const izinli = eforlar.filter((v) => !yasaklar.includes(v));
    const eforDegeri = onceki?.effort ?? "";
    if (eforlar.length) {
      efor = ayarSecici(["", ...izinli], eforDegeri, (v) => v || yazi("cli_varsayilani"), eforDegeri);
    } else {
      efor = oge("input");
      efor.value = eforDegeri;
      efor.placeholder = yazi("cli_varsayilani");
    }
    const eforAlani = ayarAlani("effort", efor);
    const eforNotu = oge("small", null, "ikincil-metin");
    eforNotu.hidden = true;
    eforAlani.append(eforNotu);
    let serbestEfor = efor.value;
    let gomuluSecenek;

    function eforuGuncelle() {
      const gomulu = model.gomuluEfor();
      if (gomulu === (efor.disabled ? efor.value : null)) return;
      if (!efor.disabled) serbestEfor = efor.value;
      // Modeldeki efor, ayrı olarak seçilebilen eforlar arasında olmayabilir.
      gomuluSecenek?.remove();
      gomuluSecenek = null;
      if (gomulu && efor.options && !Array.from(efor.options).some((secenek) => secenek.value === gomulu)) {
        gomuluSecenek = oge("option", gomulu);
        gomuluSecenek.value = gomulu;
        efor.append(gomuluSecenek);
      }
      efor.value = gomulu || serbestEfor;
      efor.disabled = Boolean(gomulu);
      eforNotu.hidden = !gomulu;
      eforNotu.textContent = gomulu ? yazi("modeldeki_efor") + ": " + gomulu : "";
    }

    model.kutu.addEventListener("input", eforuGuncelle);
    model.kutu.addEventListener("change", eforuGuncelle);
    eforuGuncelle();
    ayrinti.append(model.kutu);
    if (bilgi?.efor_var !== false) {
      ayrinti.append(eforAlani);
    } else {
      efor.value = "";                               // eforu olmayan adaptör: alan gösterilmez
      efor.disabled = true;
    }
    if (bilgi?.model_listesi_notu) {
      // Model listesi sağlayıcıdan alınamadı: neden yazılır (ör. anahtar değişkeni bu terminalde tanımlı değil).
      ayrinti.append(oge("p", bilgi.model_listesi_notu, "uyari tam-genislik"));
    }
    if (bilgi?.veri_notu) {
      // Sağlayıcı adresi değiştirilmişse (ör. ANTHROPIC_BASE_URL) ya da çağrılar bir API anahtarından
      // ücretlendirilecekse not uyarı olarak gösterilir.
      const dikkat = Boolean(bilgi.uc_nokta || bilgi.anahtar?.length);
      ayrinti.append(oge(dikkat ? "p" : "small", bilgi.veri_notu,
        dikkat ? "uyari tam-genislik" : "ikincil-metin tam-genislik"));
    }
  }

  adaptor.addEventListener("change", () => goster(null));
  goster(rol);
  // Hazır ayar: yalnızca listeden seçilen efor değişir (modele gömülü ya da elle yazılan efora dokunulmaz).
  function eforSec(hazir) {
    if (!adaptor.value || !efor?.options || efor.disabled) return;
    const secenekler = Array.from(efor.options).filter((s) => s.value && !s.disabled).map((s) => s.value);
    if (secenekler.length) efor.value = hazirEfor(secenekler, hazir, katalog.get(adaptor.value)?.onerilen?.effort);
  }
  return {kutu, eforSec, oku: () => adaptor.value ? {
    adapter: adaptor.value, model: model.oku(), effort: efor.disabled ? null : efor.value || null,
  } : null};
}

export function hakemKimlikleriniTamamla(hakemler) {
  const kimlikler = new Set(hakemler.map((hakem) => hakem.id));
  for (const hakem of hakemler) {
    if (hakem.id.trim() || !hakem.adapter) continue;
    const taban = "hakem-" + hakem.adapter;
    let id = taban;
    for (let sira = 2; kimlikler.has(id); sira++) id = taban + "-" + sira;
    hakem.id = id;
    kimlikler.add(id);
  }
  return hakemler;
}

export function ayarBolumu(anahtar) {
  const bolum = oge("section", null, "panel");
  bolum.dataset.ayarAlani = anahtar;
  bolum.append(oge("h2", yazi(anahtar)));
  return bolum;
}

// secenekler.tus: gönder düğmesinin yazısı; secenekler.calismaya: true ise arayüz dili gibi genel alanlar gösterilmez.
export function ayarFormu({ayarlar, adaptorler, hakem_gorevleri: hakemGorevleri = []}, signal, kaydet, bildir, basariMesaji, secenekler = {}) {
  const formSecenekleri = secenekler;
  const form = oge("form");
  form.noValidate = true; // Doğrulama mesajları API'den ilgili alanla birlikte gelir.
  const denetimler = oge("fieldset");
  const duzen = oge("div", null, "ayar-duzeni");
  const dugmeBildirimi = oge("p", basariMesaji, "bildirim ayar-dugme-bildirimi");
  const alanHatasi = oge("p", null, "ayar-alan-hatasi");
  alanHatasi.id = "ayar-alan-hatasi";
  alanHatasi.tabIndex = -1;
  alanHatasi.setAttribute("role", "alert");
  const katalog = new Map(adaptorler.map((bilgi) => [bilgi.ad, bilgi]));
  const kurulu = adaptorler.filter((bilgi) => bilgi.kurulu);
  const hakemBolumu = ayarBolumu("reviewers");
  const hakemListesi = oge("div", null, "ayar-hakemleri");
  const hakemler = [];
  let hataliKontrol;

  function hatayiTemizle() {
    alanHatasi.remove();
    hataliKontrol?.removeAttribute("aria-invalid");
    hataliKontrol?.removeAttribute("aria-describedby");
    hataliKontrol = null;
  }

  function degisti() {
    hatayiTemizle();
    dugmeBildirimi.textContent = "";
    bildir("");
  }

  const ekle = dugme("hakem_ekle", () => {
    const adapter = kurulu[0]?.ad ?? "";
    hakemEkle({adapter, enabled: true}).focus();
    degisti();
  }, "hakem-ekle");

  function hakemEkle(hakem) {
    const kart = oge("fieldset", null, "ayar-hakemi");
    kart.setAttribute("aria-label", yazi("reviewer"));
    const ust = oge("div", null, "ayar-alanlari");
    const kimlik = oge("input");
    kimlik.value = hakem.id ?? "";
    kimlik.placeholder = yazi("hakem_kimlik_ornegi");
    const etkin = oge("input");
    etkin.type = "checkbox";
    etkin.checked = hakem.enabled;
    const rol = ayarRolu(hakem, katalog, kurulu);
    const gorevler = hakemGorevleri.length ? hakemGorevleri : [{ad: "", etiket: yazi("genel_inceleme")}];
    const gorev = secici(gorevler.map((g) => g.ad), hakem.gorev ?? "",
      (ad) => gorevler.find((g) => g.ad === ad)?.etiket ?? ad);
    gorev.addEventListener("change", degisti);
    const kayit = {etkin, rol, oku: () => ({
      id: kimlik.value, enabled: etkin.checked,
      ...(rol.oku() ?? BOS_AYAR_ROLU),
      ...(gorev.value ? {gorev: gorev.value} : {}),
    })};
    const sil = dugme("hakem_sil", () => {
      hakemler.splice(hakemler.indexOf(kayit), 1);
      kart.remove();
      degisti();
      ekle.focus();
    });
    const eylemler = oge("div", null, "eylemler");
    eylemler.append(ayarAlani("enabled", etkin), sil);
    ust.append(ayarAlani("id", kimlik), ayarAlani("gorev", gorev, "hakem_gorevi"), eylemler);
    kart.append(ust, rol.kutu);
    hakemListesi.append(kart);
    hakemler.push(kayit);
    return kimlik;
  }

  ayarlar.reviewers.forEach(hakemEkle);
  hakemBolumu.append(hakemListesi, oge("p", yazi("hakem_yok"), "bos"), ekle);

  // Hazır ayarlar: tek tıkla hakem sayısı, tur sınırı ve efor. Formu doldurur; kaydetmek yine kullanıcıdadır.
  const hazirBolum = ayarBolumu("hazir_ayarlar");
  const hazirTuslar = oge("div", null, "eylemler");
  const hazirBildirim = bildirim("status");
  function hazirUygula(ad) {
    const {hakem, tur} = HAZIR_AYARLAR[ad];
    let acik = 0;
    // Yerel küçük model, abonelikli bir hakem varken hazır ayara girmez (kurulum sihirbazıyla aynı kural).
    const yerel = (kayit) => Boolean(katalog.get(kayit.rol.oku()?.adapter)?.yerel);
    const yalnizYerel = hakemler.every((kayit) => !kayit.rol.oku() || yerel(kayit));
    for (const kayit of hakemler) {
      const secili = Boolean(kayit.rol.oku()) && (yalnizYerel || !yerel(kayit)) && (hakem == null || acik < hakem);
      kayit.etkin.checked = secili;
      if (!secili) continue;
      acik += 1;
      kayit.rol.eforSec(ad);
    }
    for (const anahtar of ["editor", "reviser", "holdout"]) roller[anahtar].eforSec(ad);
    genelDegerler.max_rounds.value = String(tur);
    const enAz = Number(genelDegerler.min_reviewers.value);
    if (enAz > acik && acik > 0) genelDegerler.min_reviewers.value = String(acik);
    else if (enAz === 1 && acik > 1) genelDegerler.min_reviewers.value = "2";   // tek hakemli ayardan dönüş
    if (ad === "tek" || ad === "hizli") sonSinavDurumu.value = "off";
    else if (ad === "titiz" && roller.holdout.oku()) sonSinavDurumu.value = "on";
    degisti();
    hazirBildirim.textContent = metinDoldur("hazir_uygulandi", {ad: yazi("hazir_" + ad), hakem: acik, tur});
  }
  for (const ad of Object.keys(HAZIR_AYARLAR)) hazirTuslar.append(dugme("hazir_" + ad, () => hazirUygula(ad)));
  hazirBolum.append(oge("p", yazi("hazir_ayarlar_notu"), "ikincil-metin"), hazirTuslar, hazirBildirim);
  duzen.append(hazirBolum, hakemBolumu);

  // Kapalı bir son sınav rolü, çalışma bazında açılabilmesi için yapılandırılmış kalabilir.
  const sonSinavDurumu = secici(["off", "on"], ayarlar.holdout?.enabled ? "on" : "off",
    (v) => yazi(v === "on" ? "enabled" : "kapali"));
  const roller = {};
  for (const anahtar of ["editor", "reviser", "holdout"]) {
    const secenekler = anahtar === "reviser" ? kurulu.filter((bilgi) => bilgi.revizor_olabilir) : kurulu;
    const rol = ayarRolu(ayarlar[anahtar], katalog, secenekler);
    const bolum = ayarBolumu(anahtar);
    if (anahtar === "holdout") {
      const durumAlani = ayarAlani("enabled", sonSinavDurumu, "durum");
      durumAlani.classList.add("son-sinav-durumu");
      bolum.append(durumAlani);
    }
    bolum.append(rol.kutu);
    roller[anahtar] = rol;
    duzen.append(bolum);
  }

  const genel = ayarBolumu("genel");
  const genelAlanlar = oge("div", null, "ayar-alanlari");
  const genelDegerler = {};
  for (const [anahtar, secenekler] of [
    ["max_rounds"], ["min_reviewers"], ["gate", ["manual", "auto"]], ["keep_awake", ["acik", "kapali"]],
  ]) {
    const deger = anahtar === "keep_awake" ? (ayarlar.keep_awake === false ? "kapali" : "acik") : ayarlar[anahtar];
    const giris = secenekler ? secici(secenekler, deger, yazi) : oge("input");
    if (!secenekler) {
      giris.type = "number";
      giris.value = ayarlar[anahtar] ?? "";
      giris.min = 1;
      if (anahtar === "max_rounds") giris.max = 20;
    }
    genelAlanlar.append(ayarAlani(anahtar, giris));
    genelDegerler[anahtar] = giris;
  }
  genel.append(genelAlanlar);
  duzen.append(genel);

  const eksikler = adaptorler.filter((bilgi) => !bilgi.kurulu);
  if (eksikler.length) {
    const bolum = ayarBolumu("kurulu_degil");
    const liste = oge("ul", null, "ayar-kurulumlari");
    for (const bilgi of eksikler) {
      const satir = oge("li");
      satir.append(oge("strong", bilgi.marka));
      if (bilgi.ad === "ollama") {
        const p = oge("p");
        p.append(baglanti(yazi("yerel_kur_baglanti"), "#/yerel-modeller"));
        satir.append(p);
      } else if (bilgi.kurulum) satir.append(oge("p", bilgi.kurulum));
      if (bilgi.veri_notu) satir.append(oge("small", bilgi.veri_notu, "ikincil-metin"));
      liste.append(satir);
    }
    bolum.append(liste);
    duzen.append(bolum);
  }

  function hatayiGoster(hata) {
    dugmeBildirimi.classList.replace("bildirim", "hata");
    dugmeBildirimi.textContent = hata.message;
    bildir(hata.message, true);
    if (hata.durum !== 422 || typeof hata.alan !== "string") return;
    const yol = hata.alan.replace(/\[(\d+)\]/g, ".$1").replace(/^ayarlar\./, "").split(".");
    let hedef = form;
    for (const parca of yol) {
      const sonraki = hedef === hakemBolumu && /^\d+$/.test(parca)
        ? hakemListesi.children[Number(parca)]
        : Array.from(hedef.querySelectorAll("[data-ayar-alani]"))
          .find((kutu) => kutu.dataset.ayarAlani === parca);
      if (!sonraki) break;
      hedef = sonraki;
    }
    if (hedef === form) return;
    if (hedef.classList.contains("ayar-alani")) {
      hataliKontrol = hedef.querySelector("label:not([hidden]) input") ?? hedef.querySelector("select");
      hataliKontrol.setAttribute("aria-invalid", "true");
      hataliKontrol.setAttribute("aria-describedby", alanHatasi.id);
    }
    alanHatasi.textContent = hata.message;
    hedef.append(alanHatasi);
    (hataliKontrol ?? alanHatasi).focus();
  }

  const tus = dugme(formSecenekleri.tus ?? "kaydet", null, "birincil");
  tus.type = "submit";
  const eylemler = oge("div", null, "eylemler ayar-kayit-eylemleri");
  if (formSecenekleri.geri) eylemler.append(formSecenekleri.geri);
  eylemler.append(tus, dugmeBildirimi);
  duzen.append(eylemler);
  denetimler.append(duzen);
  form.append(denetimler);
  form.addEventListener("input", degisti);
  form.addEventListener("change", degisti);
  form.addEventListener("submit", async (olay) => {
    olay.preventDefault();
    if (denetimler.disabled || signal.aborted) return;
    degisti();
    const holdout = roller.holdout.oku();
    const sonSinavAcik = sonSinavDurumu.value === "on";
    const body = {
      reviewers: hakemKimlikleriniTamamla(hakemler.map((hakem) => hakem.oku())),
      editor: roller.editor.oku(), reviser: roller.reviser.oku(),
      holdout: holdout || sonSinavAcik ? {...(holdout ?? BOS_AYAR_ROLU), enabled: sonSinavAcik} : null,
    };
    for (const [anahtar, giris] of Object.entries(genelDegerler)) {
      body[anahtar] = giris.type === "number" ? giris.valueAsNumber
        : anahtar === "keep_awake" ? giris.value === "acik" : giris.value;
    }
    denetimler.disabled = true;
    const dugmeyiGeriAl = dugmeBekliyor(tus, "kaydediliyor");
    let hata;
    try {
      await kaydet(body);
    } catch (sorun) {
      hata = sorun;
    } finally {
      dugmeyiGeriAl();
      denetimler.disabled = false;
    }
    if (hata && !signal.aborted) hatayiGoster(hata);
  });
  return form;
}

export async function ayarlarSayfasi(signal) {
  const veri = await istek("/api/ayarlar", {signal});
  const sayfa = oge("div");
  const baslik = oge("h1");
  const ayarYolu = oge("p", null, "ikincil-metin ayar-yolu");
  const ustBildirimler = oge("div", null, "ust-bildirimler");
  const basariKutusu = bildirim("status");
  const hataKutusu = bildirim();
  ustBildirimler.append(basariKutusu, hataKutusu);
  const icerik = oge("div");
  sayfa.append(baslik, ayarYolu, ustBildirimler, icerik);

  function bildir(mesaj, hata = false) {
    basariKutusu.textContent = hata ? "" : mesaj;
    hataKutusu.textContent = hata ? mesaj : "";
  }

  function goster(guncel, basariMesaji) {
    baslik.textContent = yazi("ayarlar");
    ayarYolu.textContent = guncel.yol ?? "";
    ayarYolu.hidden = !guncel.yol;
    const form = ayarFormu(guncel, signal, async (ayarlar) => {
      const yanit = await istek("/api/ayarlar", {method: "PUT", body: {ayarlar}, signal});
      if (signal.aborted) return;
      const yol = yanit.yol || guncel.yol;
      const mesaj = yazi("ayarlar_kaydedildi") + (yol ? " — " + yol : ".");
      const yeniForm = goster(yanit, mesaj);
      bildir(mesaj);
      yeniForm.querySelector("button[type=submit]").focus();
    }, bildir, basariMesaji);
    icerik.replaceChildren(form);
    return form;
  }

  goster(veri);
  return sayfa;
}

export async function calismaAyarSayfasi(ad, signal) {
  const api = "/api/calisma/" + encodeURIComponent(ad) + "/ayarlar";
  const veri = await istek(api, {signal});
  const sayfa = oge("div");
  const ustBildirimler = oge("div", null, "ust-bildirimler");
  const basariKutusu = bildirim("status");
  const hataKutusu = bildirim();
  ustBildirimler.append(basariKutusu, hataKutusu);
  const icerik = oge("div");
  const geri = oge("p", null, "alt-baglantilar");
  geri.append(baglanti(yazi("calismaya_don"), calismaYolu(ad)));
  const baslik = oge("header", null, "calisma-basligi");
  baslik.append(oge("h1", yazi("calisma_ayarlari") + " — " + ad), oge("p", yazi("calisma_ayarlari_notu"), "ikincil-metin"));
  sayfa.append(baslik, ustBildirimler, icerik, geri);

  function bildir(mesaj, hata = false) {
    basariKutusu.textContent = hata ? "" : mesaj;
    hataKutusu.textContent = hata ? mesaj : "";
  }

  function goster(guncel, basariMesaji) {
    const form = ayarFormu(guncel, signal, async (ayarlar) => {
      // Sayfanın gördüğü ayar sürümü gönderilir: başka bir yerde değiştiyse sunucu kaydetmez.
      const yanit = await istek(api, {method: "PUT", body: {ayarlar, surum: guncel.surum}, signal});
      if (signal.aborted) return;
      const mesaj = yazi("ayarlar_kaydedildi") + (yanit.yol ? " — " + yanit.yol : ".");
      const yeniForm = goster(yanit, mesaj);
      bildir(mesaj);
      yeniForm.querySelector("button[type=submit]").focus();
    }, bildir, basariMesaji, {calismaya: true});
    const ustte = [];
    if (guncel.kilitli) {
      form.querySelector("fieldset").disabled = true;
      const uyari = oge("p", yazi("ayarlar_kilitli"), "uyari");
      uyari.setAttribute("role", "status");
      ustte.push(uyari);
    }
    // Başlamış çalışmada karar modu ve tur sınırının geçerli değeri çalışma kaydındadır; dosya farklıysa söylenir.
    if (Array.isArray(guncel.celiski) && guncel.celiski.length) {
      const satirlar = guncel.celiski.map((c) => metinDoldur("ayar_celiskisi_satiri",
        {alan: yazi(c.alan === "gate" ? "gate" : "max_rounds"), dosya: String(c.ayar_dosyasi),
         kayit: String(c.calisma_kaydi)}));
      ustte.push(oge("p", [yazi("ayar_celiskisi"), ...satirlar].join("\n"), "uyari"));
    }
    icerik.replaceChildren(...ustte, form);
    return form;
  }

  goster(veri);
  return sayfa;
}
