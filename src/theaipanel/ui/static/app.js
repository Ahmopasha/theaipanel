// Tarayıcının kendi ES modülleri; derleme adımı yok. Test için birleştirme: tests/test_ui_istemci.py.
import { T } from "./metinler.js";
import { baglanti, bildirim, dil, dugme, dugmeBekliyor, oge, yazi } from "./dom.js";
import { BASLIK, farkGorunumu, kodluMetin, markdown } from "./markdown.js";


const kok = document.getElementById("uygulama");
const anaBaglanti = document.getElementById("calismalar-baglanti");
const yeniBaglanti = document.getElementById("yeni-baglanti");
const yerelBaglanti = document.getElementById("yerel-baglanti");
const performansBaglanti = document.getElementById("performans-baglanti");
const durumlar = [
  "hazirlik", "kapida", "hakem_eksik", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor",
  "kisaltma", "son_denetim", "son_kabul", "bitti", "calisiyor", "hata", "bilinmiyor",
];
const onemler = ["kritik", "major", "minor"];
const uzantilar = ["md", "txt", "tex"];
let belirtec;
let etkinSayfa;


// Kaydedilmemiş taslaklar tarayıcıda (localStorage) tutulur: sayfadan ayrılınca ya da sekme kapanınca kaybolmaz.
const TASLAK_ONEKI = "theaipanel-taslak:";
const kirliTaslaklar = new Set();

function taslakOku(anahtar) {
  try {
    const ham = localStorage.getItem(TASLAK_ONEKI + anahtar);
    return ham ? JSON.parse(ham) : null;
  } catch {
    return null;
  }
}

function taslakYaz(anahtar, veri) {
  kirliTaslaklar.add(anahtar);
  try {
    localStorage.setItem(TASLAK_ONEKI + anahtar, JSON.stringify(veri));
  } catch {
    // Depolama kapalı ya da dolu: taslak yalnızca sayfada kalır; sekme kapanırken tarayıcı uyarır.
  }
}

function taslakSil(anahtar) {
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

async function istek(url, {method = "GET", body, signal} = {}) {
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
    });
  }
  return veri;
}

function calismaYolu(ad) {
  return "#/calisma/" + encodeURIComponent(ad);
}

function durumAnahtari(durum) {
  return durumlar.includes(durum) ? durum : "bilinmiyor";
}

function durumRozeti(durum) {
  const anahtar = durumAnahtari(durum);
  return oge("span", yazi(anahtar), "rozet durum-" + anahtar);
}

function turBilgisi({tur, max_tur}) {
  return yazi("tur") + " " + (tur ?? "—") + " / " + (max_tur ?? "—");
}

function tarih(iso) {
  const tarih = new Date(iso);
  if (!iso || Number.isNaN(tarih.getTime())) return oge("span", "—");
  const bicim = new Intl.DateTimeFormat(dil, {dateStyle: "medium", timeStyle: "short"});
  const sonuc = oge("time", bicim.format(tarih));
  sonuc.dateTime = iso;
  return sonuc;
}

function nasilSayfasi() {
  const sayfa = oge("div");
  const giris = oge("p", yazi("rehber_giris"), "rehber-giris");
  const icerik = oge("div", null, "rehber-icerigi");
  const roller = oge("dl");
  for (const [rol, aciklama] of [
    ["reviewer", "rehber_hakem"], ["editor", "rehber_editor"],
    ["reviser", "rehber_revizor"], ["holdout", "rehber_son_sinav"],
  ]) {
    roller.append(oge("dt", yazi(rol)), oge("dd", yazi(aciklama)));
  }

  const tur = oge("ol");
  for (const adim of [
    "rehber_tur_hakem", "rehber_tur_editor", "rehber_tur_kapi",
    "rehber_tur_revizor", "rehber_tur_durma", "rehber_tur_son",
  ]) {
    tur.append(oge("li", yazi(adim)));
  }

  const ilkAdimlar = oge("ol");
  const calisma = oge("li");
  calisma.append(baglanti(yazi("yeni_calisma"), "#/yeni"), " — ", yazi("rehber_ilk_calisma"));
  const ayarlar = oge("li", yazi("ayarlar") + " — " + yazi("rehber_ilk_ayarlar"));
  ilkAdimlar.append(calisma, ayarlar,
    oge("li", yazi("rehber_ilk_tur")), oge("li", yazi("rehber_ilk_kapi")));
  const baslangic = oge("div");
  baslangic.append(ilkAdimlar, baglanti(yazi("yeni_calisma"), "#/yeni", "birincil"));

  for (const [baslik, govde] of [
    ["rehber_roller", roller], ["rehber_tur", tur], ["rehber_ilk_adimlar", baslangic],
    ["rehber_veri", oge("p", yazi("rehber_veri_notu"))],
  ]) {
    const bolum = oge("section", null, "panel");
    bolum.append(oge("h2", yazi(baslik)), govde);
    icerik.append(bolum);
  }
  icerik.append(oge("p", yazi("rehber_kota"), "uyari"));
  sayfa.append(oge("h1", yazi("nasil")), giris, icerik);
  return sayfa;
}

async function listeSayfasi(signal, rolTanimli) {
  const {calismalar} = await istek("/api/calismalar", {signal});
  const ust = oge("div", null, "sayfa-ustu");
  const yeni = baglanti(yazi("yeni_calisma"), "#/yeni", "birincil");
  ust.append(oge("h1", yazi("calismalar")));
  if (calismalar.length) ust.append(yeni);
  const sayfa = document.createDocumentFragment();
  sayfa.append(ust);
  const altBaglantilar = oge("p", null, "ikincil-metin alt-baglantilar");
  altBaglantilar.append(baglanti(yazi("arsiv"), "#/arsiv"), " · ", baglanti(yazi("cop_kutusu"), "#/cop"), " · ",
    baglanti(yazi("nasil"), "#/nasil"));
  if (!calismalar.length) {
    sayfa.append(oge("p", yazi("calisma_yok"), "bos"), yeni, altBaglantilar);
    return sayfa;
  }
  const hataKutusu = bildirim();
  const liste = oge("ul", null, "calisma-listesi");
  for (const calisma of calismalar) {
    const satir = oge("li", null, "calisma-satiri");
    const ad = baglanti(calisma.ad, calismaYolu(calisma.ad));
    const guncelleme = oge("span", yazi("guncelleme") + " ", "ikincil-metin");
    guncelleme.append(tarih(calisma.guncelleme));
    satir.append(ad, durumRozeti(calisma.durum), oge("span", turBilgisi(calisma)), guncelleme);
    satir.append(calismaEylemleri(calisma, hataKutusu));
    liste.append(satir);
  }
  sayfa.append(hataKutusu, liste, altBaglantilar);
  return sayfa;
}

// Arşivle ve sil: çalışan iş için düğmeler kapalıdır (sunucu da reddeder). Silme önce onay penceresi açar.
function calismaEylemleri(calisma, hataKutusu) {
  const kutu = oge("span", null, "satir-eylemleri");
  const calisiyor = calisma.durum === "calisiyor";
  const api = "/api/calisma/" + encodeURIComponent(calisma.ad);
  const arsivTus = dugme("arsivle", () => islemYap(arsivTus, () => istek(api + "/arsivle", {method: "POST"})));
  const silTus = dugme("sil", async () => {
    const tamam = await onayPenceresi(yazi("sil_soru").replace("{ad}", calisma.ad).replace("{gun}", "30"),
      [["evet_sil", "tehlike"], ["vazgec"]]);
    if (tamam === "evet_sil") {
      await islemYap(silTus, () => istek(api + "/sil", {method: "POST", body: {onay: true}}));
    }
  }, "tehlike-ikincil");
  for (const tus of [arsivTus, silTus]) {
    tus.disabled = calisiyor;
    if (calisiyor) tus.title = yazi("calisiyor_islem_yok");
  }
  async function islemYap(tus, eylem) {
    tus.disabled = true;
    hataKutusu.textContent = "";
    try {
      await eylem();
      sayfayiAc();
    } catch (hata) {
      hataKutusu.textContent = hata.message;
      tus.disabled = false;
    }
  }
  kutu.append(arsivTus, silTus);
  return kutu;
}

// Arşiv ve çöp kutusunun altındaki "Çalışmalar" bağlantısı: listeden ayrı bir satırda, boşlukla.
function geriBaglantisi() {
  const satir = oge("p", null, "alt-baglantilar");
  satir.append(baglanti(yazi("calismalar"), "#/"));
  return satir;
}

async function arsivSayfasi(signal) {
  const {calismalar} = await istek("/api/arsiv", {signal});
  const sayfa = oge("div");
  const hataKutusu = bildirim();
  sayfa.append(oge("h1", yazi("arsiv")), hataKutusu);
  if (!calismalar.length) sayfa.append(oge("p", yazi("arsiv_bos"), "bos"));
  const liste = oge("ul", null, "calisma-listesi");
  for (const calisma of calismalar) {
    const satir = oge("li", null, "calisma-satiri arsiv-satiri");
    const tus = dugme("arsivden_cikar", async () => {
      tus.disabled = true;
      try {
        await istek("/api/calisma/" + encodeURIComponent(calisma.ad) + "/arsivden-cikar", {method: "POST"});
        sayfayiAc();
      } catch (hata) {
        hataKutusu.textContent = hata.message;
        tus.disabled = false;
      }
    });
    satir.append(baglanti(calisma.ad, calismaYolu(calisma.ad)), durumRozeti(calisma.durum), tus);
    liste.append(satir);
  }
  if (calismalar.length) sayfa.append(liste);
  sayfa.append(geriBaglantisi());
  return sayfa;
}

async function copSayfasi(signal) {
  const {cop, gun} = await istek("/api/cop", {signal});
  const sayfa = oge("div");
  const hataKutusu = bildirim();
  sayfa.append(oge("h1", yazi("cop_kutusu")), hataKutusu);
  if (!cop.length) sayfa.append(oge("p", yazi("cop_bos"), "bos"));
  const liste = oge("ul", null, "calisma-listesi");
  for (const oge_ of cop) {
    const satir = oge("li", null, "calisma-satiri cop-satiri");
    const api = "/api/cop/" + encodeURIComponent(oge_.cop_ad);
    async function yap(tus, eylem) {
      tus.disabled = true;
      try {
        await eylem();
        sayfayiAc();
      } catch (hata) {
        hataKutusu.textContent = hata.message;
        tus.disabled = false;
      }
    }
    const geriTus = dugme("geri_al", () => yap(geriTus, () => istek(api + "/geri-al", {method: "POST"})), "birincil");
    const silTus = dugme("kalici_sil", async () => {
      const secim = await onayPenceresi(yazi("kalici_sil_soru").replace("{ad}", oge_.ad),
        [["evet_kalici_sil", "tehlike"], ["vazgec"]]);
      if (secim === "evet_kalici_sil") {
        await yap(silTus, () => istek(api + "/kalici-sil", {method: "POST", body: {onay: true}}));
      }
    }, "tehlike-ikincil");
    satir.append(oge("strong", oge_.ad), oge("span", yazi("kalan_gun").replace("{gun}", oge_.kalan_gun ?? gun),
      "ikincil-metin"), geriTus, silTus);
    liste.append(satir);
  }
  if (cop.length) sayfa.append(liste);
  sayfa.append(geriBaglantisi());
  return sayfa;
}

// Doğrulama turu düzenlenen son taslağı modellere gönderir: sunucu yeniden tarar; korunan desen bulursa satırları
// gösterip kullanıcıya sorulur, onaylanırsa aynı istek onayla yeniden gönderilir.
async function veriKorumaliBasla(iseBasla, eylem, body) {
  try {
    return await iseBasla(eylem, body);
  } catch (hata) {
    if (hata.durum !== 422 || hata.kod !== "veri_koruma_onay" || body.onay) throw hata;
    const satirlar = Object.entries(hata.satirlar ?? {})
      .filter(([, numaralar]) => Array.isArray(numaralar) && numaralar.length)
      .map(([ad, numaralar]) => ad + " — " + numaralar.join(", "));
    const secim = await onayPenceresi([hata.message, ...satirlar, "", yazi("veri_onay_soru")].join("\n"),
      [["veri_onay", "birincil"], ["vazgec"]]);
    if (secim !== "veri_onay") return;
    return await iseBasla(eylem, {...body, onay: true});
  }
}

// Kullanıcıdan karar isteyen açılır pencere (modal). Seçilen düğmenin anahtarını döndürür; Esc: null.
function onayPenceresi(mesaj, secenekler, baslik) {
  return new Promise((coz) => {
    const onceki = document.activeElement;
    const arka = oge("div", null, "pencere-arkasi");
    const pencere = oge("div", null, "pencere");
    pencere.setAttribute("role", "dialog");
    pencere.setAttribute("aria-modal", "true");
    const metin = oge("p", mesaj, "pencere-metni");
    metin.id = "pencere-metni";
    pencere.setAttribute("aria-describedby", metin.id);
    if (baslik) {
      const h = oge("h2", baslik);
      h.id = "pencere-basligi";
      pencere.setAttribute("aria-labelledby", h.id);
      pencere.append(h);
    }
    const tuslar = oge("div", null, "eylemler");
    const dugmeler = secenekler.map(([anahtar, sinif], sira) => dugme(anahtar, () => bitir(anahtar),
      sinif ?? (sira === 0 ? "birincil" : null)));
    tuslar.append(...dugmeler);
    pencere.append(metin, tuslar);
    arka.append(pencere);
    function bitir(sonuc) {
      document.removeEventListener("keydown", tus, true);
      arka.remove();
      onceki?.focus?.();
      coz(sonuc);
    }
    function tus(olay) {
      if (olay.key === "Escape") {
        olay.preventDefault();
        bitir(null);
      } else if (olay.key === "Tab") {         // odak pencerede kalır
        const i = dugmeler.indexOf(document.activeElement);
        const sonraki = olay.shiftKey ? (i <= 0 ? dugmeler.length - 1 : i - 1) : (i + 1) % dugmeler.length;
        olay.preventDefault();
        dugmeler[sonraki].focus();
      }
    }
    document.addEventListener("keydown", tus, true);
    document.body.append(arka);
    dugmeler[0].focus();
  });
}

function sekmeler(veri, secili, degisti) {
  const bolum = oge("section", null, "panel belgeler");
  const cubuk = oge("div", null, "sekmeler");
  cubuk.setAttribute("role", "tablist");
  cubuk.setAttribute("aria-label", yazi("belgeler"));
  // Seçili sekmenin ham Markdown metnini panoya kopyalar.
  const kopyaDurumu = oge("span", null, "ikincil-metin");
  kopyaDurumu.setAttribute("role", "status");
  const kopyaTus = dugme("kopyala", async () => {
    const tamam = await panoyaKopyala(veri[secili] ?? "");
    kopyaDurumu.textContent = yazi(tamam ? "kopyalandi" : "kopyalanamadi");
    setTimeout(() => { kopyaDurumu.textContent = ""; }, 2500);
  }, "kopyala-dugmesi");
  const arac = oge("div", null, "belge-araclari");
  arac.append(kopyaTus, kopyaDurumu);
  const icerik = oge("div", null, "sekme-icerigi");
  icerik.id = "belge-icerigi";
  icerik.tabIndex = 0;
  icerik.setAttribute("role", "tabpanel");
  const anahtarlar = ["editor_md", "ozet_md", "metin", "son_kabul_md", "gunluk_md"];
  if (veri.son_metin) anahtarlar.unshift("son_metin");
  if (!anahtarlar.includes(secili)) secili = anahtarlar[0];
  const tuslar = anahtarlar.map((anahtar) => {
    const tus = dugme(anahtar, () => sec(anahtar));
    tus.id = "belge-" + anahtar;
    tus.setAttribute("role", "tab");
    tus.setAttribute("aria-controls", icerik.id);
    tus.dataset.belge = anahtar;
    return tus;
  });

  function sec(anahtar) {
    secili = anahtar;
    kopyaTus.disabled = !veri[anahtar];
    kopyaDurumu.textContent = "";
    for (const tus of tuslar) {
      const etkin = tus.dataset.belge === anahtar;
      tus.setAttribute("aria-selected", String(etkin));
      tus.tabIndex = etkin ? 0 : -1;
    }
    icerik.setAttribute("aria-labelledby", "belge-" + anahtar);
    if (anahtar === "son_metin") {
      // Bitmiş çalışmanın son metni: Markdown ise biçimli, değilse (ör. .tex) olduğu gibi gösterilir.
      const md = !veri.son_metin_yol || /\.md$/i.test(veri.son_metin_yol);
      icerik.replaceChildren(md ? markdown(veri.son_metin) : oge("pre", veri.son_metin, "duz-metin"));
      if (veri.son_metin_tam_yol) {
        icerik.prepend(oge("p", yazi("son_metin_dosyasi").replace("{yol}", veri.son_metin_tam_yol), "ikincil-metin"));
      }
    } else {
      icerik.replaceChildren(markdown(veri[anahtar]));
    }
    degisti(anahtar);
  }

  cubuk.addEventListener("keydown", (olay) => {
    const i = tuslar.indexOf(olay.target);
    if (i < 0) return;
    const son = tuslar.length - 1;
    const hedef = {ArrowLeft: (i + son) % tuslar.length, ArrowRight: (i + 1) % tuslar.length, Home: 0, End: son};
    if (!Object.hasOwn(hedef, olay.key)) return;
    olay.preventDefault();
    const tus = tuslar[hedef[olay.key]];
    sec(tus.dataset.belge);
    tus.focus();
  });
  cubuk.append(...tuslar);
  bolum.append(cubuk, arac, icerik);
  sec(secili);
  return bolum;
}

async function panoyaKopyala(metin) {
  try {
    await navigator.clipboard.writeText(metin);
    return true;
  } catch {
    const alan = oge("textarea");
    alan.value = metin;
    alan.setAttribute("readonly", "");
    alan.style.position = "fixed";
    alan.style.opacity = "0";
    document.body.append(alan);
    alan.select();
    let tamam = false;
    try {
      tamam = document.execCommand("copy");
    } catch {
      tamam = false;
    }
    alan.remove();
    return tamam;
  }
}

function alan(anahtar, kontrol, sinif) {
  const etiket = oge("label", null, sinif);
  etiket.append(oge("span", yazi(anahtar)), kontrol);
  kontrol.name = anahtar;
  return etiket;
}

function secici(degerler, deger, etiketle = (v) => v) {
  const giris = oge("select");
  for (const v of degerler) {
    const secenek = oge("option", etiketle(v));
    secenek.value = v;
    giris.append(secenek);
  }
  if (deger != null) giris.value = deger;
  return giris;
}

function olcutSecici(olcutler) {
  const varsayilan = "genel";
  const olcut = secici(olcutler, olcutler.includes(varsayilan) ? varsayilan : olcutler[0]);
  olcut.required = true;
  return olcut;
}

const PLAN_ALANLARI = ["decision", "action", "location", "severity", "note", "author_input", "duplicate_of"];
const KULLANICI_ALANLARI = ["action", "location", "title", "severity", "note"];

// Madde kimliği: bütün ajan araçlarında ve bu sayfada aynı biçim. Plan maddesi "P-01 · I-003" (bu turun plan
// numarası ve kalıcı kayıt numarası), soru maddesi "I-081". Aratınca bulunsun diye kartın üstünde düz metin.
function maddeKimligi(madde) {
  return [madde.id, madde.ledger_id].filter(Boolean).join(" · ");
}

// Çok satırlı alan için satır sayısı: kabaca 80 karakterlik satırlar, en az 2, en çok 30.
function metinSatiri(metin) {
  const satirlar = String(metin ?? "").split("\n").reduce((top, s) => top + Math.max(1, Math.ceil(s.length / 80)), 0);
  return Math.min(30, Math.max(2, satirlar));
}

function kararKarti(madde, kaldir) {
  const kart = oge("article", null, "madde");
  const kimlik = maddeKimligi(madde);
  if (kimlik) kart.id = "madde-" + (madde.ledger_id || madde.id);
  const bas = oge("header", null, "madde-ustu");
  // Başlık, gerekçe ve soru model çıktısıdır: düz metin olarak yazılır, yalnızca `...` satır içi kod olur.
  const baslik = kodluMetin(oge("h4"), madde.title || kimlik || yazi("madde"));
  const rozet = oge("span", null, "rozet");
  if (kimlik) bas.append(oge("span", kimlik, "madde-kimligi"));
  bas.append(baslik, rozet);
  kart.append(bas);
  for (const [anahtar, metin] of [["gerekce", madde.rationale], ["soru", madde.author_question]]) {
    if (metin) {
      const aciklama = oge("p", null, "madde-aciklamasi");
      aciklama.append(oge("strong", yazi(anahtar) + " "));
      kodluMetin(aciklama, metin);
      kart.append(aciklama);
    }
  }
  const oneriSatiri = madde.oneri ? oge("p", yazi(madde.oneri === "ret" ? "editor_onerisi_ret" : "editor_onerisi_kabul"), "madde-aciklamasi oneri") : null;
  if (oneriSatiri) kart.append(oneriSatiri);

  // Sade görünüm: yapılacak iş ve kabul/ret. Yer, önem, not ve tekrar bağı "Gelişmiş" bölümünde.
  const alanlar = oge("div", null, "madde-alanlari");
  const gelismis = oge("details", null, "gelismis");
  gelismis.append(oge("summary", yazi("gelismis")));
  const gelismisAlanlar = oge("div", null, "madde-alanlari");
  gelismis.append(gelismisAlanlar);
  function bagla(anahtar, giris, sinif, degisti = () => {}, yer = alanlar) {
    giris.addEventListener("input", () => {
      madde[anahtar] = giris.value;
      degisti();
    });
    yer.append(alan(anahtar, giris, sinif));
    return giris;
  }
  function metinGirisi(anahtar, cokSatirli, sinif, degisti, yer) {
    const giris = oge(cokSatirli ? "textarea" : "input");
    giris.value = madde[anahtar] ?? "";
    if (cokSatirli) {
      // Uzun öneri okunurken bütünüyle görünsün: kutu metnin uzunluğuna göre büyür.
      const boyutla = () => { giris.rows = metinSatiri(giris.value); };
      boyutla();
      giris.addEventListener("focus", boyutla);
      bagla(anahtar, giris, sinif, () => { boyutla(); degisti?.(); }, yer);
      return giris;
    }
    return bagla(anahtar, giris, sinif, degisti, yer);
  }
  if (kaldir) metinGirisi("title", false, "tam-genislik", () => {
    baslik.replaceChildren();
    kodluMetin(baslik, madde.title || yazi("madde"));
  });
  const action = metinGirisi("action", true, "tam-genislik");
  action.required = Boolean(kaldir);
  if (!kaldir && madde.author_question) metinGirisi("author_input", true, "tam-genislik");
  metinGirisi("location", false, null, undefined, gelismisAlanlar);
  const secenekler = onemler.includes(madde.severity) ? onemler : ["", ...onemler];
  const onem = secici(secenekler, madde.severity ?? "", (v) => v ? yazi(v) : "—");
  function onemGoster() {
    rozet.textContent = onem.value ? yazi(onem.value) : "—";
    rozet.className = "rozet onem-" + onem.value;
  }
  // Editör bir hakemin önemli bulgusunu küçüğe indirdiyse son önemi kullanıcı seçer: alan sade görünümde kalır.
  bagla("severity", onem, null, onemGoster, madde.reviewer_severity ? alanlar : gelismisAlanlar);
  onemGoster();
  metinGirisi("note", true, "tam-genislik", undefined, gelismisAlanlar);
  kart.append(alanlar);

  const eylemler = oge("div", null, "eylemler");
  if (kaldir) {
    kart.append(gelismis);
    eylemler.append(dugme("kaldir", kaldir));
  } else {
    eylemler.classList.add("karar-secimi");
    if (!madde.author_question) metinGirisi("author_input", true, "tam-genislik", undefined, gelismisAlanlar);
    const tekrar = metinGirisi("duplicate_of", false, "tam-genislik", secimiGoster, gelismisAlanlar);
    kart.append(gelismis);
    const kabul = dugme("kabul", () => kararVer("kabul"));
    const ret = dugme("ret", () => kararVer("ret"));
    function secimiGoster() {
      if (tekrar.value.trim()) madde.decision = null;
      kart.dataset.karar = madde.decision ?? "";
      if (oneriSatiri) oneriSatiri.hidden = Boolean(madde.decision || tekrar.value.trim());
      kabul.setAttribute("aria-pressed", String(madde.decision === "kabul"));
      ret.setAttribute("aria-pressed", String(madde.decision === "ret"));
    }
    function kararVer(karar) {
      madde.decision = karar;
      if (tekrar.value) madde.duplicate_of = tekrar.value = "";
      secimiGoster();
    }
    kart.kararVer = kararVer;
    kart.madde = madde;
    secimiGoster();
    eylemler.append(kabul, ret);
  }
  // Gelişmiş alanlardan biri doluysa bölüm açık gelir: girilmiş bir değer gözden kaçmasın.
  gelismis.open = ["note", "duplicate_of"].some((k) => String(madde[k] ?? "").trim())
    || (!madde.author_question && String(madde.author_input ?? "").trim() !== "");
  kart.append(eylemler);
  return kart;
}

function raporGerekceleri(metin) {
  // Plan maddelerinin gerekçesi karar dosyasında değil, editör raporunda bulunur.
  const gerekceler = new Map();
  let kimlik;
  for (const satir of (metin ?? "").split(/\r?\n/)) {
    if (BASLIK.test(satir)) kimlik = satir.match(/^### (P-\d+) · I-\d+\b/)?.[1];
    const eslesme = satir.match(/^- \*\*(?:Gerek[cç]e|Rationale):\*\*\s+(.+)$/);
    if (kimlik && eslesme && eslesme[1] !== "—") gerekceler.set(kimlik, eslesme[1]);
  }
  return gerekceler;
}

function kullaniciMaddesiIzi(madde) {
  return JSON.stringify(KULLANICI_ALANLARI.map((alan) => String(madde?.[alan] ?? "").trim()));
}

// Güncel kayıt (belge) ile tarayıcıdaki kaydedilmemiş taslak arasındaki farklar, okunur satırlar olarak.
// Yalnızca taslağın gerçekten taşıdığı alanlar karşılaştırılır; taslakta seçilmemiş karar fark sayılmaz.
function taslakFarklari(belge, taslak) {
  const duz = (deger) => String(deger ?? "").trim();
  const goster = (alan, deger) => {
    if (!duz(deger)) return yazi(alan === "decision" ? "secilmedi" : "bos_deger");
    return ["decision", "severity"].includes(alan) && Object.hasOwn(T[dil], deger) ? yazi(deger) : "«" + duz(deger) + "»";
  };
  const satirlar = [];
  for (const [grup, kimlik] of [["plan", "id"], ["ask", "ledger_id"]]) {
    const taslakta = new Map((Array.isArray(taslak[grup]) ? taslak[grup] : []).map((madde) => [madde?.[kimlik], madde]));
    for (const madde of belge[grup]) {
      const eski = taslakta.get(madde[kimlik]);
      if (!eski) continue;
      for (const alan of PLAN_ALANLARI) {
        if (!Object.hasOwn(eski, alan) || duz(eski[alan]) === duz(madde[alan])) continue;
        satirlar.push(metinDoldur("fark_satiri", {
          madde: [maddeKimligi(madde), madde.title].filter(Boolean).join(" "),
          alan: yazi(alan === "decision" ? "karar" : alan),
          guncel: goster(alan, madde[alan]), taslak: goster(alan, eski[alan]),
        }));
      }
    }
  }
  if (Array.isArray(taslak.user_items)) {
    if (JSON.stringify(belge.user_items.map(kullaniciMaddesiIzi)) !== JSON.stringify(taslak.user_items.map(kullaniciMaddesiIzi))) {
      // Aynı eylemin iki sürümü yalnızca önemde, yerde, başlıkta ya da notta ayrışabilir: o maddede fark eden alan
      // da yazılır (yalnızca eylem adı yazılsaydı iki taraf aynı görünürdü).
      const adlar = (maddeler, karsi) => maddeler.map((madde) => kullaniciMaddesiEtiketi(madde, karsi)).join(", ") || yazi("yok");
      satirlar.push(metinDoldur("fark_kendi_maddeleri",
        {guncel: adlar(belge.user_items, taslak.user_items), taslak: adlar(taslak.user_items, belge.user_items)}));
    }
  }
  return satirlar;
}

// Kullanıcının kendi maddesi, fark listesinde: eylem; karşı tarafta aynı eylemin farklı bir sürümü varsa fark eden
// alanlar da (önem, yer, başlık, not).
function kullaniciMaddesiEtiketi(madde, karsi) {
  const duz = (deger) => String(deger ?? "").trim();
  const goster = (alan, deger) => {
    if (!duz(deger)) return yazi("bos_deger");
    return alan === "severity" && Object.hasOwn(T[dil], duz(deger)) ? yazi(duz(deger)) : "«" + duz(deger) + "»";
  };
  const ad = "«" + duz(madde?.action) + "»";
  const esler = karsi.filter((oteki) => duz(oteki?.action) === duz(madde?.action));
  if (!esler.length || esler.some((oteki) => kullaniciMaddesiIzi(oteki) === kullaniciMaddesiIzi(madde))) return ad;
  const farkli = ["severity", "location", "title", "note"]
    .filter((alan) => esler.some((oteki) => duz(oteki?.[alan]) !== duz(madde?.[alan])));
  return ad + " (" + farkli.map((alan) => yazi(alan) + ": " + goster(alan, madde?.[alan])).join("; ") + ")";
}

// "Kaydetmediğim seçimleri uygula": tarayıcıdaki kendi maddeleri güncel kayıttakilerin üzerine gelir. Aynı eylemi
// taşıyan madde aynı maddedir (sunucu da kendi maddelerini eylem metniyle tanır): tarayıcıdaki sürümü güncel
// kayıttakinin yerini alır, ikinci bir kopya eklenmez. Güncel kayıtta olup tarayıcıda olmayan maddeler korunur.
function kullaniciMaddeleriniBirlestir(guncel, taslaktaki) {
  const duz = (deger) => String(deger ?? "").trim();
  const sonuc = guncel.map((madde) => ({...madde}));
  const kullanilan = new Set();
  for (const madde of taslaktaki) {
    const sira = sonuc.findIndex((eski, i) => !kullanilan.has(i) && duz(eski.action) === duz(madde.action));
    if (sira >= 0) {
      sonuc[sira] = {...madde};
      kullanilan.add(sira);
    } else {
      kullanilan.add(sonuc.push({...madde}) - 1);
    }
  }
  return sonuc;
}

function kararFormu(kararlar, rapor, kaydet, iseBasla, aciklarlaBitir, taslakAdi) {
  let belge;
  const gerekceler = raporGerekceleri(rapor);
  const form = oge("form", null, "panel kararlar");
  const alanlar = oge("fieldset");
  const kartlar = oge("div", null, "kartlar");
  const hataKutusu = bildirim();
  const durumKutusu = bildirim("status");
  const bildirimler = oge("div", null, "ust-bildirimler");
  // Sayaç: editörün planındaki maddelerden kaçına karar verildi (Kaydet ve devam et için hepsi gerekir).
  const sayac = oge("div", null, "karar-sayaci");
  const sayacMetni = oge("p", null, "karar-sayaci-metni");
  const sayacCubugu = oge("progress", null, "ilerleme");
  sayacCubugu.setAttribute("aria-hidden", "true");
  sayac.append(sayacMetni, sayacCubugu);
  bildirimler.append(sayac, hataKutusu, durumKutusu);
  function sayaciGuncelle() {
    const plan = belge?.plan ?? [];
    const verilen = plan.filter((madde) => madde.decision || String(madde.duplicate_of ?? "").trim()).length;
    const kalan = plan.length - verilen;
    sayac.hidden = !plan.length;
    sayacMetni.textContent = metinDoldur(kalan ? "karar_sayaci" : "karar_sayaci_tamam",
      {verilen, toplam: plan.length, kalan});
    sayacCubugu.max = plan.length || 1;
    sayacCubugu.value = verilen;
  }
  const kaydetTus = dugme("kaydet");
  const devamTus = dugme("kaydet_ve_devam", null, "birincil");
  kaydetTus.type = devamTus.type = "submit";
  // Açık maddelerle bitirme her karar adımında var. Olağan karar adımında (kapida) bu turun planı uygulanmadan
  // bitirileceği için önce sorulur. aciklarlaBitir: durma kuralı sağlanamadı / yazar bilgisi bekleniyor (soru yok).
  const bitirTus = dugme("aciklarla_bitir", async () => {
    durumKutusu.textContent = "";
    if (!aciklarlaBitir && await onayPenceresi(yazi("aciklarla_bitir_soru"),
      [["aciklarla_bitir", "birincil"], ["vazgec"]]) !== "aciklarla_bitir") return;
    return eylemCalistir(alanlar, hataKutusu, bitirTus, "bitiriliyor", () => iseBasla("bitir"));
  });

  let topluGuncelle = () => {};
  // taslak: tarayıcıda saklanan kaydedilmemiş seçimler. ustune: taslak eski bir kayıttan türediyse (çakışma) ve
  // kullanıcı "seçimlerimi uygula" dediyse true; o zaman güncel kayıttaki kendi maddeleri silinmez, taslaktakiler eklenir.
  function kartlariGoster(veri, taslak, ustune = false) {
    topluGuncelle = () => {};
    // Editörün önerisi kendiliğinden uygulanmaz: kullanıcının henüz seçmediği plan maddeleri seçimsiz gelir.
    const bekleyen = new Set(veri.onay_bekleyen ?? []);
    belge = {
      round: veri.round,
      sha256: veri.sha256,          // sayfanın gördüğü sürüm: eski sekme yenisinin kaydını ezemez
      plan: (veri.plan ?? []).map((madde) => {
        const yeni = {...madde, rationale: madde.rationale ?? gerekceler.get(madde.id)};
        if (bekleyen.has(String(madde.id)) && !madde.duplicate_of) {
          yeni.oneri = madde.decision === "ret" ? "ret" : "kabul";
          yeni.decision = null;
        }
        return yeni;
      }),
      ask: (veri.ask ?? []).map((madde) => ({...madde})),
      user_items: (veri.user_items ?? []).map((madde) => ({...madde})),
    };
    if (taslak && taslak.round === belge.round) {
      // Kaydedilmemiş taslak aynı tura aitse: maddeler kimlikleriyle eşlenir, kullanıcı maddeleri taslaktan gelir.
      for (const [grup, kimlik] of [["plan", "id"], ["ask", "ledger_id"]]) {
        const taslakta = new Map((taslak[grup] ?? []).map((madde) => [madde[kimlik], madde]));
        for (const madde of belge[grup]) {
          const eski = taslakta.get(madde[kimlik]);
          if (eski) for (const alan of PLAN_ALANLARI) if (Object.hasOwn(eski, alan)) madde[alan] = eski[alan];
        }
      }
      if (Array.isArray(taslak.user_items)) {
        const taslaktaki = taslak.user_items.map((madde) => ({...madde}));
        belge.user_items = ustune ? kullaniciMaddeleriniBirlestir(belge.user_items, taslaktaki) : taslaktaki;
      }
    }
    kartlar.replaceChildren();
    if (!belge.plan.length && !belge.ask.length) kartlar.append(oge("p", yazi("madde_yok"), "bos"));
    else kartlar.append(oge("p", yazi("kimlik_aciklamasi"), "bolum-aciklamasi"));
    for (const grup of ["plan", "ask"]) {
      if (!belge[grup].length) continue;
      const bolum = oge("section");
      bolum.append(oge("h3", yazi(grup)), oge("p", yazi(grup === "plan" ? "plan_aciklamasi" : "ask_aciklamasi"), "bolum-aciklamasi"));
      const kartListesi = belge[grup].map((madde) => kararKarti(madde));
      if (grup === "plan") {
        // Toplu karar yalnızca seçilmemiş maddelere: daha önce verilen kabul ve retler değişmez.
        const toplu = oge("div", null, "toplu-karar");
        const secilmemis = () => kartListesi.filter((kart) => !kart.madde.decision
          && !String(kart.madde.duplicate_of ?? "").trim());
        const kalanlar = (karar) => () => {
          for (const kart of secilmemis()) kart.kararVer(karar);
          topluGuncelle();
          sayaciGuncelle();
          taslakKaydet();
        };
        const kabulTus = dugme("kalanlari_kabul", kalanlar("kabul"));
        const retTus = dugme("kalanlari_ret", kalanlar("ret"));
        topluGuncelle = () => {
          const n = secilmemis().length;
          kabulTus.textContent = yazi("kalanlari_kabul").replace("{n}", n);
          retTus.textContent = yazi("kalanlari_ret").replace("{n}", n);
          toplu.hidden = n === 0;
        };
        toplu.append(kabulTus, retTus, oge("p", yazi("toplu_aciklama"), "ikincil-metin"));
        topluGuncelle();
        bolum.append(toplu);
      }
      bolum.append(...kartListesi);
      kartlar.append(bolum);
    }
    for (const madde of belge.user_items) kartEkle(madde);
    sayaciGuncelle();
  }

  const kullaniciKartlari = oge("div", null, "kullanici-kartlari");
  const kullaniciBaslik = oge("h3", yazi("user_items"));
  const ekleTus = dugme("madde_ekle", () => {
    const madde = {action: "", severity: "minor"};
    belge.user_items.push(madde);
    kartEkle(madde).querySelector("[name=action]").focus();
  });
  function kartEkle(madde) {
    const kart = kararKarti(madde, () => {
      belge.user_items.splice(belge.user_items.indexOf(madde), 1);
      kart.remove();
      ekleTus.focus();
    });
    kullaniciKartlari.append(kart);
    return kart;
  }

  function gidenBelge() {
    function sec(madde, alanlar) {
      return Object.fromEntries(alanlar.filter((alan) => Object.hasOwn(madde, alan))
        .map((alan) => [alan, madde[alan]]));
    }
    function planMaddesi(madde) {
      const giden = {id: madde.id, ...sec(madde, PLAN_ALANLARI)};
      if (giden.decision == null) delete giden.decision;    // seçilmemiş: dosyadaki öneri olduğu gibi kalır
      return giden;
    }
    return {
      round: belge.round,
      beklenen_sha256: belge.sha256,
      plan: belge.plan.map(planMaddesi),
      ask: belge.ask.map((madde) => ({ledger_id: madde.ledger_id, ...sec(madde, PLAN_ALANLARI)})),
      user_items: belge.user_items.map((madde) => sec(madde, KULLANICI_ALANLARI)),
    };
  }

  const eylemler = oge("div", null, "eylemler karar-eylemleri");
  eylemler.append(kaydetTus, devamTus);
  eylemler.append(bitirTus);
  const taslak = taslakAdi ? taslakOku(taslakAdi) : null;
  const ayniTur = Boolean(taslak) && taslak.round === kararlar.round;
  // Taslak, sayfanın şimdi gördüğü kayıttan mı türedi? Kararlar o arada başka bir yerde (başka sekme, ajan aracı,
  // komut satırı) değiştiyse taslağın dayandığı sürüm güncel kayıttan farklıdır: eski seçimler güncel kaydın üzerine
  // kendiliğinden uygulanmaz ve güncel sürüm kimliğiyle gönderilmez (sunucu o isteği eskimiş diye tanıyamazdı).
  const eskiSurum = ayniTur && (taslak.beklenen_sha256 ?? null) !== (kararlar.sha256 ?? null);
  kartlariGoster(kararlar, eskiSurum ? null : taslak);
  const farklar = eskiSurum ? taslakFarklari(belge, taslak) : [];
  let cakismaKutusu = null;
  if (eskiSurum && farklar.length) {
    // Çakışma: güncel kayıt önde gösterilir, kaydedilmemiş seçimler tarayıcıda durur. Kullanıcı iki sürümü
    // karşılaştırıp seçene kadar form kapalıdır: ne eski seçimler ne de güncel kayıt kendiliğinden kaydedilir.
    kirliTaslaklar.add(taslakAdi);
    alanlar.disabled = true;
    cakismaKutusu = oge("div", null, "uyari taslak-cakismasi");
    cakismaKutusu.setAttribute("role", "alert");
    const liste = oge("ul");
    for (const satir of farklar) liste.append(oge("li", satir));
    const coz = (uygula) => {
      kullaniciKartlari.replaceChildren();
      if (uygula) {
        kartlariGoster(kararlar, taslak, true);
        taslakYaz(taslakAdi, gidenBelge());         // artık güncel sürüme dayanan bir taslak
      } else {
        taslakSil(taslakAdi);
        kartlariGoster(kararlar);
      }
      cakismaKutusu.remove();
      alanlar.disabled = false;
      durumKutusu.textContent = yazi(uygula ? "taslak_uygulandi" : "taslak_atildi");
    };
    const secenekler = oge("div", null, "eylemler");
    secenekler.append(dugme("guncel_kayitla_devam", () => coz(false), "birincil"),
      dugme("secimlerimi_uygula", () => coz(true)));
    cakismaKutusu.append(oge("p", yazi("taslak_cakismasi")), oge("p", yazi("taslak_farklari")), liste, secenekler);
  } else if (ayniTur && !eskiSurum) {
    kirliTaslaklar.add(taslakAdi);
    const atTus = dugme("taslagi_at", () => {
      taslakSil(taslakAdi);
      kullaniciKartlari.replaceChildren();
      kartlariGoster(kararlar);
      durumKutusu.replaceChildren();
    });
    durumKutusu.replaceChildren(yazi("taslak_geri_yuklendi") + " ", atTus);
  } else if (taslakAdi) {
    taslakSil(taslakAdi);        // başka turun taslağı ya da güncel kayıtla aynı seçimler
  }
  let taslakZamani;
  function taslakKaydet() {
    if (!taslakAdi) return;
    clearTimeout(taslakZamani);
    taslakZamani = setTimeout(() => taslakYaz(taslakAdi, gidenBelge()), 300);
  }
  alanlar.addEventListener("input", () => {
    topluGuncelle();
    sayaciGuncelle();
    taslakKaydet();
  });
  alanlar.addEventListener("click", (olay) => {
    if (olay.target.closest(".madde button")) {
      topluGuncelle();
      sayaciGuncelle();
      taslakKaydet();
    }
  });
  alanlar.append(kartlar, kullaniciBaslik, kullaniciKartlari, ekleTus, eylemler);
  form.append(oge("h2", yazi("karar_kapisi")), bildirimler, ...(cakismaKutusu ? [cakismaKutusu] : []), alanlar);
  const gonder = onayliGonderim(form, alanlar, hataKutusu);
  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    if (alanlar.disabled) return;
    const devam = olay.submitter === devamTus;
    durumKutusu.textContent = "";
    const secilmemis = belge.plan.filter((madde) => !madde.decision && !String(madde.duplicate_of ?? "").trim());
    if (devam && secilmemis.length) {
      hataKutusu.textContent = yazi("secilmemis_maddeler").replace("{n}", secilmemis.length)
        .replace("{liste}", secilmemis.map(maddeKimligi).join(", "));
      return;
    }
    return gonder(gidenBelge(), devam ? devamTus : kaydetTus, "kaydediliyor", async (body) => {
      const yanit = await kaydet(body);
      clearTimeout(taslakZamani);
      if (taslakAdi) taslakSil(taslakAdi);
      kullaniciKartlari.replaceChildren();
      kartlariGoster(yanit.kararlar);
      durumKutusu.textContent = yazi("kaydedildi");
      if (devam) await iseBasla("devam", {beklenen_kararlar_sha256: yanit.kararlar.sha256});
    });
  });
  return form;
}

async function eylemCalistir(alanlar, hataKutusu, tus, bekleme, eylem) {
  if (alanlar.disabled) return;
  alanlar.disabled = true;
  const dugmeyiGeriAl = dugmeBekliyor(tus, bekleme);
  hataKutusu.textContent = "";
  try {
    await eylem();
  } catch (hata) {
    hataKutusu.textContent = hata.message;
  } finally {
    dugmeyiGeriAl();
    alanlar.disabled = false;
  }
}

function onayliGonderim(form, alanlar, hataKutusu) {
  const panel = oge("div", null, "uyari veri-onayi");
  const mesaj = oge("p");
  mesaj.setAttribute("role", "alert");
  const onay = oge("input");
  onay.type = "checkbox";
  const etiket = alan("veri_onay", onay, "onay-kutusu");
  etiket.prepend(onay);
  const soru = oge("p");
  panel.append(mesaj, soru, etiket);
  form.append(panel);
  // Bekleyen onay: hangi düğmeyle gönderildi, onay verilince isteğe eklenecek alan ve (yedek olarak) eski gövde.
  // Onay verilince eski gövde gönderilmez; form güncel hâliyle yeniden gönderilir. Böylece onaydan sonra eklenen
  // ya da silinen hakem, değişen metin, görev tanımı, ölçüt ya da rol isteğe girer; sunucu alıcı listesi onaya
  // sunulandan farklıysa güncel listeyi yeniden gösterir.
  let bekleyenOnay;
  let verilenOnay = null;
  // Aynı işlem için verilen onaylar birikir (ör. önce alıcılar, sonra veri koruma): ikinci soru onaylanınca
  // birincisi de istekte kalır. Kullanıcı formda bir şey değiştirirse ya da sunucu durumun değiştiğini söylerse
  // (409) birikenler silinir ve hepsi yeniden sorulur. Onaylar sunucunun verdiği içerik imzasına bağlıdır.
  let biriken = {};

  function onayiKaldir() {
    panel.hidden = true;
    onay.checked = false;
    bekleyenOnay = null;
  }

  function onaylariSil() {
    onayiKaldir();
    biriken = {};
  }

  function onayla() {
    const bekleyen = bekleyenOnay;
    onayiKaldir();
    if (!bekleyen) return;
    biriken = {...biriken, ...bekleyen.ek};
    const hedef = bekleyen.tus?.form;
    if (typeof hedef?.requestSubmit === "function") {
      verilenOnay = biriken;
      try {
        hedef.requestSubmit(bekleyen.tus);
      } finally {
        verilenOnay = null;                 // gönderim olmadıysa (ör. form geçersiz) onay sonraki basışa taşınmaz
      }
      return;
    }
    gonder({...bekleyen.govde, ...biriken}, bekleyen.tus, bekleyen.bekleme, bekleyen.eylem);
  }

  function imzali(hata, ek) {
    return hata.imza ? {...ek, imza: hata.imza} : ek;
  }

  async function gonder(govde, tus, bekleme, eylem) {
    if (alanlar.disabled) return;
    const body = verilenOnay ? {...govde, ...verilenOnay} : govde;
    verilenOnay = null;
    onayiKaldir();
    await eylemCalistir(alanlar, hataKutusu, tus, bekleme, async () => {
      try {
        await eylem(body);
        biriken = {};
      } catch (hata) {
        if (hata.durum === 409) biriken = {};
        if (hata.durum === 422 && hata.kod === "gonderim_onayi") {
          // İlk gönderimden önce: metnin gideceği sağlayıcılar gösterilir, kullanıcı kutuyu işaretleyince gider.
          // Onay gösterilen listeye bağlıdır: sunucu liste değiştiyse yine sorar.
          const alicilar = (Array.isArray(hata.alicilar) ? hata.alicilar : []).map((a) =>
            "• " + [a.rol, a.adapter, a.model].filter(Boolean).join(" / ") + (a.veri ? " — " + a.veri : ""));
          bekleyenOnay = {tus, bekleme, eylem, govde: body,
            ek: imzali(hata, {gonderim_onayi: hata.alicilarIzi ?? true})};
          mesaj.textContent = [hata.message, ...alicilar].join("\n");
          soru.textContent = yazi("gonderim_soru");
          etiket.firstElementChild.nextSibling.textContent = yazi("gonderim_onay");
          panel.hidden = false;
          return;
        }
        const onaylanabilir = hata.kod === "veri_koruma_onay";
        if (hata.durum !== 422 || (!onaylanabilir && hata.kod !== "veri_koruma_engel")) throw hata;
        const satirlar = [];
        for (const [ad, numaralar] of Object.entries(hata.satirlar ?? {})) {
          if (!Array.isArray(numaralar) || !numaralar.length) continue;
          const baslik = Object.hasOwn(T[dil], ad) ? yazi(ad) : ad;
          satirlar.push(baslik + " — " + numaralar.join(", "));
        }
        const aciklama = [hata.message, ...satirlar].join("\n");
        if (!onaylanabilir || body.onay) throw new Error(aciklama);
        bekleyenOnay = {tus, bekleme, eylem, govde: body, ek: imzali(hata, {onay: true})};
        mesaj.textContent = aciklama;
        soru.textContent = yazi("veri_onay_soru");
        etiket.firstElementChild.nextSibling.textContent = yazi("veri_onay");
        panel.hidden = false;
      }
    });
    if (!panel.hidden) onay.focus();
  }

  onayiKaldir();
  // Onaydan sonra metin, görev tanımı ya da ayarlar değişirse eski onay (ve eski gövde) geçersizdir: yeniden sorulur.
  // Hakem ekleme ve silme düğme tıklamasıdır (input olayı yoktur): formdaki her düğme de bekleyen onayı kapatır.
  const degisince = (olay) => { if (olay?.target !== onay) onaylariSil(); };
  form.addEventListener("input", degisince);
  form.addEventListener("change", degisince);
  form.addEventListener("click", (olay) => {
    if (olay?.target?.closest?.("button") && !panel.contains?.(olay.target)) onaylariSil();
  });
  alanlar.addEventListener("input", onaylariSil);
  alanlar.addEventListener("click", (olay) => {
    if (olay.target.closest("button")) onaylariSil();
  });
  onay.addEventListener("change", () => {
    if (onay.checked) onayla();
  });
  gonder.iptal = onaylariSil;
  return gonder;
}

function isiIzle(kutu, ilkIs, signal, bitince) {
  const durum = oge("p", null, "is-durumu");
  durum.setAttribute("role", "status");
  const rozet = oge("span");
  durum.append(rozet);
  const hataKutusu = bildirim();
  const uyanik = oge("p", null, "ikincil-metin");
  uyanik.hidden = true;
  const gunluk = oge("pre", null, "gunluk");
  gunluk.tabIndex = 0;
  gunluk.setAttribute("aria-label", yazi("is_gunlugu"));
  kutu.replaceChildren(oge("h2", yazi("is_gunlugu")), durum, gunluk, uyanik, hataKutusu);
  kutu.hidden = false;
  let zamanlayici;
  signal.addEventListener("abort", () => clearTimeout(zamanlayici), {once: true});

  function goster(is) {
    const anahtar = durumAnahtari(is.durum);
    const etiket = yazi(anahtar === "hata" ? "is_hata" : anahtar);
    const kod = is.cikis_kodu == null ? "" : " · " + yazi("cikis_kodu") + " " + is.cikis_kodu;
    rozet.className = "rozet durum-" + anahtar;
    if (rozet.textContent !== etiket + kod) rozet.textContent = etiket + kod;
    // Uyku engeli: yalnızca iş sürerken ve engel konulmuş/konamamışsa gösterilir.
    const u = is.uyanik;
    const uAnahtari = {tutuluyor: "uyanik_tutuluyor", pil_dusuk: "uyanik_pil_dusuk",
      desteklenmiyor: "uyanik_desteklenmiyor"}[u?.durum];
    const uMetni = is.durum === "calisiyor" && uAnahtari
      ? yazi(uAnahtari).replace("{pil}", u.pil ?? "?").replace("{neden}", u.neden ?? "") : "";
    uyanik.hidden = !uMetni;
    if (uyanik.textContent !== uMetni) uyanik.textContent = uMetni;
    const satirlar = (is.satirlar ?? []).join("\n");
    const metin = satirlar || yazi("gunluk_bos");
    gunluk.dataset.bos = String(!satirlar);
    if (gunluk.textContent !== metin) {
      gunluk.textContent = metin;
      // İlk açılışta kutu henüz belgeye eklenmemiş olabilir.
      requestAnimationFrame(() => {
        if (!signal.aborted) gunluk.scrollTop = gunluk.scrollHeight;
      });
    }
  }

  function planla() {
    zamanlayici = setTimeout(sorgula, 1500);
  }
  async function sorgula() {
    if (signal.aborted) return;
    try {
      const is = await istek("/api/is/" + encodeURIComponent(ilkIs.id), {signal});
      if (signal.aborted) return;
      hataKutusu.textContent = "";
      goster(is);
      if (is.durum === "calisiyor") planla();
      else if (bitince) await bitince(is);
    } catch (hata) {
      if (signal.aborted) return;
      hataKutusu.textContent = hata.message;
      if (hata.durum !== 403 && hata.durum !== 404) planla();
    }
  }

  goster(ilkIs);
  if (ilkIs.durum === "calisiyor") planla();
  else sorgula();
}

function baslatmaFormu(olcutler, iseBasla) {
  const form = oge("form", null, "panel");
  const alanlar = oge("fieldset", null, "eylemler");
  const olcut = olcutSecici(olcutler);
  const baslat = dugme("ilk_turu_baslat", null, "birincil");
  baslat.type = "submit";
  const hataKutusu = bildirim();
  const bildirimler = oge("div", null, "ust-bildirimler");
  bildirimler.append(hataKutusu);
  alanlar.append(alan("olcut", olcut), baslat);
  form.append(bildirimler, alanlar);
  const gonder = onayliGonderim(form, alanlar, hataKutusu);
  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    return gonder({olcut: olcut.value, onay: false}, baslat, "baslatiliyor", (body) => iseBasla("baslat", body));
  });
  return form;
}

const DURUM_EYLEMLERI = {
  karar_bekliyor: [["aciklarla_bitir", "bitir"]],
  yazar_bilgisi: [["aciklarla_bitir", "bitir"]],
  brief_bekliyor: [["brief_turu_ac", "devam", {brief_round: true}], ["bitir", "bitir"]],
  kisaltma: [["devam_et", "devam"], ["bitir", "bitir"]],
  hakem_eksik: [["eksik_hakemler", "devam", {retry_reviewers: true}],
                ["gelenlerle_surdur", "devam", {partial_reviewers: true}]],
  son_denetim: [["devam_et", "devam"]],
  son_kabul: [["son_kabul_ver", "bitir"], ["dogrulama", "devam", {verify_round: true}]],
};

// Kullanıcıdan karar bekleyen durumlar: bu durumlardan birine girilince açılır pencere çıkar.
const KARAR_DURUMLARI = ["kapida", "hakem_eksik", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor", "kisaltma",
  "son_kabul"];

async function kararPenceresi(veri) {
  if (document.querySelector(".pencere-arkasi")) return;
  await onayPenceresi(veri.mesaj || yazi(durumAnahtari(veri.durum)), [["tamam"]], yazi("sira_sizde"));
  // Son kabulde odak önce bütünün farkına gider (kabul düğmeleri hemen altında); öteki adımlarda ilk eyleme.
  const hedef = document.querySelector(
    ".kararlar h2, .bastan-sona h2, .calisma-icerigi .eylemler button, .calisma-icerigi button");
  if (hedef) {
    if (hedef.tagName === "H2") hedef.tabIndex = -1;
    hedef.focus();
    hedef.scrollIntoView({block: "start"});
  }
}

// Yazarın dolduracağı alan: açıklamalı [YAZAR: soru] ya da yalın [YAZAR]. Sunucudaki kuralla aynı (quotes.py).
const YAZAR_NOTU = /\[YAZAR(?::[^\]]*)?\]/g;

function yazarNotuSayisi(metin) {
  return (metin.match(YAZAR_NOTU) ?? []).length;
}

// Son kabul ekranının ilk bölümü: ilk metin ile son taslak arasındaki fark (bütün turların toplamı). Belgelerdeki
// "Son kabul" sekmesi yalnızca son turun farkını ayrıntılı verir; önceki turlarda değişen burada görünür.
function bastanSonaPaneli(fark) {
  const bolum = oge("section", null, "panel bastan-sona");
  bolum.append(oge("h2", yazi("bastan_sona")), oge("p", yazi("bastan_sona_aciklama"), "bolum-aciklamasi"));
  if (fark) {
    const govde = oge("div", null, "markdown");
    const gorunum = farkGorunumu(fark.replace(/\n$/, "").split("\n"));
    gorunum.tabIndex = 0;           // uzun fark kendi içinde kayar: klavyeyle de kaydırılabilsin
    gorunum.setAttribute("aria-label", yazi("bastan_sona"));
    govde.append(gorunum);
    bolum.append(govde);
  } else {
    bolum.append(oge("p", yazi("bastan_sona_ayni"), "bos"));
  }
  return bolum;
}

// Son kabul ekranında son taslağı tarayıcıda düzenleme. Kaydedilmemiş metin tarayıcıda taslak olarak saklanır;
// düzenleme sürerken son kabul düğmeleri kapalıdır (eski taslak kabul edilmesin).
function sonTaslakDuzenleyici(sonTaslak, kaydet, eylemAlanlari, kaydedilince, taslakAdi) {
  const bolum = oge("section", null, "panel son-taslak");
  const bildirimler = oge("div", null, "ust-bildirimler");
  const hataKutusu = bildirim();
  const durumKutusu = bildirim("status");
  bildirimler.append(hataKutusu, durumKutusu);
  const sayac = oge("p", null, "ikincil-metin");
  sayac.setAttribute("aria-live", "polite");
  function sayaciGoster(metin) {
    const n = yazarNotuSayisi(metin);
    sayac.textContent = n ? yazi("yazar_notu_var").replace("{n}", n) : yazi("yazar_notu_yok");
  }
  sayaciGoster(sonTaslak.metin);
  const konum = oge("p", yazi("son_metin_konumu").replace("{yol}", sonTaslak.yol), "ikincil-metin");
  bolum.append(oge("h2", yazi("son_taslak")), oge("p", yazi("son_taslak_aciklama")), konum, sayac, bildirimler);
  if (sonTaslak.panel_hali_var) {
    const yol = sonTaslak.yol.replace(/(\.[^./]+)$/, ".panel$1");
    bolum.append(oge("p", yazi("panel_hali_saklandi").replace("{yol}", yol), "ikincil-metin"));
  }

  const alanlar = oge("fieldset", null, "son-taslak-alanlari");
  const metinAlani = oge("textarea");
  metinAlani.rows = 24;
  metinAlani.setAttribute("aria-label", yazi("son_taslak"));
  metinAlani.lang = "tr";
  const kaydetTus = dugme("kaydet", null, "birincil");
  kaydetTus.type = "submit";
  const vazgecTus = dugme("vazgec", () => kapat());
  const sonrakiTus = dugme("sonraki_yazar_notu", () => {
    const metin = metinAlani.value;
    YAZAR_NOTU.lastIndex = metinAlani.selectionEnd;
    let bulunan = YAZAR_NOTU.exec(metin);
    if (!bulunan) {
      YAZAR_NOTU.lastIndex = 0;
      bulunan = YAZAR_NOTU.exec(metin);
    }
    YAZAR_NOTU.lastIndex = 0;
    if (!bulunan) return;
    metinAlani.focus();
    metinAlani.setSelectionRange(bulunan.index, bulunan.index + bulunan[0].length);
  });
  const eylemler = oge("div", null, "eylemler");
  eylemler.append(kaydetTus, sonrakiTus, vazgecTus);
  alanlar.append(metinAlani, eylemler);
  const form = oge("form", null, "son-taslak-formu");
  form.append(alanlar);
  form.hidden = true;
  const acTus = dugme("son_taslagi_duzenle", () => ac());
  const duzenlemeNotu = oge("p", yazi("duzenleme_suruyor"), "ikincil-metin");
  duzenlemeNotu.hidden = true;
  bolum.append(acTus, form, duzenlemeNotu);

  function ac(metin = sonTaslak.metin) {
    metinAlani.value = metin;
    form.hidden = false;
    acTus.hidden = true;
    duzenlemeNotu.hidden = false;
    if (eylemAlanlari) eylemAlanlari.disabled = true;
    sayaciGoster(metin);
    metinAlani.focus();
  }
  function kapat() {
    taslakSil(taslakAdi);
    form.hidden = true;
    acTus.hidden = false;
    duzenlemeNotu.hidden = true;
    if (eylemAlanlari) eylemAlanlari.disabled = false;
    sayaciGoster(sonTaslak.metin);
    acTus.focus();
  }

  let taslakZamani;
  metinAlani.addEventListener("input", () => {
    sayaciGoster(metinAlani.value);
    clearTimeout(taslakZamani);
    taslakZamani = setTimeout(() => taslakYaz(taslakAdi, {sha256: sonTaslak.sha256, metin: metinAlani.value}), 300);
  });

  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    durumKutusu.textContent = "";
    clearTimeout(taslakZamani);
    // Kayıt başarısız olursa (ör. taslak başka yerde değişti) son yazılanlar da tarayıcıda dursun.
    taslakYaz(taslakAdi, {sha256: sonTaslak.sha256, metin: metinAlani.value});
    return eylemCalistir(alanlar, hataKutusu, kaydetTus, "kaydediliyor", async () => {
      const yanit = await kaydet({metin: metinAlani.value, beklenen_sha256: sonTaslak.sha256});
      taslakSil(taslakAdi);
      if (!yanit.degisti) {
        durumKutusu.textContent = yazi("son_taslak_degismedi");
        kapat();
        return;
      }
      await kaydedilince(yazi("son_taslak_kaydedildi"));
    });
  });

  const taslak = taslakOku(taslakAdi);
  const yerelMetin = taslak && typeof taslak.metin === "string" && taslak.metin !== sonTaslak.metin
    ? taslak.metin : null;
  if (yerelMetin !== null && taslak.sha256 === sonTaslak.sha256) {
    kirliTaslaklar.add(taslakAdi);
    ac(yerelMetin);
    const atTus = dugme("taslagi_at", () => {
      durumKutusu.replaceChildren();
      kapat();
    });
    durumKutusu.replaceChildren(yazi("taslak_geri_yuklendi") + " ", atTus);
  } else if (yerelMetin !== null) {
    // Çakışma: kaydedilmemiş metin eski bir sürümden türedi; son taslak o arada başka bir yerde (başka sekme, ajan
    // aracı, dosyanın kendisi) değişti. Yerel metin SİLİNMEZ: yazar seçene kadar tarayıcıda durur, iki sürüm de
    // görünür (güncel taslak sayfada, yerel metin bu kutuda) ve son kabul düğmeleri kapalıdır.
    kirliTaslaklar.add(taslakAdi);
    acTus.hidden = true;
    if (eylemAlanlari) eylemAlanlari.disabled = true;
    const kutu = oge("div", null, "uyari taslak-cakismasi");
    kutu.setAttribute("role", "alert");
    const yerel = oge("textarea");
    yerel.value = yerelMetin;
    yerel.readOnly = true;
    yerel.rows = Math.min(16, metinSatiri(yerelMetin));
    yerel.setAttribute("aria-label", yazi("kaydedilmemis_metnim"));
    const kopyaDurumu = bildirim("status");
    const coz = (metnimiAc) => {
      kutu.remove();
      acTus.hidden = false;
      if (metnimiAc) {
        // Metin artık güncel sürüme dayanan bir taslaktır: kaydedilirse güncel taslağın yerini alır.
        taslakYaz(taslakAdi, {sha256: sonTaslak.sha256, metin: yerelMetin});
        ac(yerelMetin);
        durumKutusu.textContent = yazi("metnim_acildi");
      } else {
        taslakSil(taslakAdi);
        if (eylemAlanlari) eylemAlanlari.disabled = false;
        durumKutusu.textContent = yazi("metnim_silindi");
      }
    };
    const secenekler = oge("div", null, "eylemler");
    secenekler.append(
      dugme("metnimi_kopyala", async () => {
        kopyaDurumu.textContent = yazi(await panoyaKopyala(yerelMetin) ? "kopyalandi" : "kopyalanamadi");
      }),
      dugme("metnimi_ac", () => coz(true), "birincil"),
      dugme("metnimi_sil", () => coz(false)));
    kutu.append(oge("p", yazi("son_taslak_cakismasi")), oge("p", yazi("kaydedilmemis_metnim") + ":"), yerel,
      secenekler, kopyaDurumu);
    bolum.append(kutu);
  } else if (taslak) {
    taslakSil(taslakAdi);
  }
  return bolum;
}

const EYLEM_BEKLEME_ETIKETLERI = {
  devam: "baslatiliyor",
  bitir: "bitiriliyor",
};

// Kim ne yaptı: rol ve model başına rapor, paylaşılabilir görsel (PNG/SVG) ve Markdown tablo.
function dosyaIndir(blob, dosyaAdi) {
  const url = URL.createObjectURL(blob);
  const a = oge("a");
  a.href = url;
  a.download = dosyaAdi;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function svgdenPng(svgMetni, olcek = 2) {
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

function performansIcerigi(veri, dosyaAdi) {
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
  }, "birincil");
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

function performansKutusu(url, dosyaAdi, acik, degisti, signal) {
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

async function performansSayfasi(signal) {
  const veri = await istek("/api/performans", {signal});
  const sayfa = oge("div");
  const bolum = oge("section", null, "panel performans");
  bolum.append(oge("p", yazi("kim_ne_yapti_aciklama"), "ikincil-metin"),
    oge("p", yazi("kim_ne_yapti_hepsi"), "ikincil-metin"),
    performansIcerigi(veri, "kim-ne-yapti-tum-calismalar"));
  sayfa.append(oge("h1", yazi("kim_ne_yapti")), bolum);
  return sayfa;
}

async function calismaSayfasi(ad, signal) {
  const api = "/api/calisma/" + encodeURIComponent(ad);
  const bolum = oge("div");
  const bas = oge("header", null, "calisma-basligi");
  const isKutusu = oge("section", null, "panel is-kutusu");
  isKutusu.hidden = true;
  const icerik = oge("div", null, "calisma-icerigi");
  const bildirimler = oge("div", null, "ust-bildirimler");
  const hataKutusu = bildirim();
  const eylemHatasi = bildirim();
  const yenileTus = dugme("tekrar_dene", () => yenile());
  yenileTus.hidden = true;
  bildirimler.append(hataKutusu, eylemHatasi, yenileTus);
  bolum.append(bas, bildirimler, isKutusu, icerik);

  let seciliSekme = "editor_md";
  let performansAcik = false;
  let sonDurum;
  let izlenenIs;
  let yenileZamani;
  signal.addEventListener("abort", () => clearTimeout(yenileZamani), {once: true});
  function goster(veri, olcutler) {
    eylemHatasi.textContent = "";
    const meta = oge("div", null, "calisma-meta");
    meta.append(durumRozeti(veri.durum), oge("span", turBilgisi(veri)),
      baglanti(yazi("ayarlar"), calismaYolu(ad) + "/ayarlar", "ayar-baglantisi"));
    bas.replaceChildren(oge("h1", veri.ad), meta, oge("p", veri.mesaj));

    async function iseBasla(eylem, body) {
      // Sayfanın gördüğü işlem izi gönderilir: aşama, tur, kararlar, son taslak, alıcılar ya da karar modu bu
      // arada başka bir yerde değiştiyse sunucu işlemi yapmaz. Az önce kaydedilen kararların özeti sayfadakinden
      // yenidir (beklenen_kararlar_sha256), o alan izden çıkarılır. Bitirmede niyet ayrıca söylenir.
      const iz = veri.islem_izi ? {...veri.islem_izi} : null;
      if (iz && body && Object.hasOwn(body, "beklenen_kararlar_sha256")) delete iz.kararlar_sha256;
      body = {...(body ?? {}), ...(iz ? {beklenen_iz: iz} : {})};
      if (eylem === "bitir") body.niyet = veri.durum === "son_kabul" ? "son_kabul" : "acik_maddelerle";
      const yanit = await istek(api + "/" + eylem, {method: "POST", body});
      if (signal.aborted) return;
      goster({...veri, durum: "calisiyor", kararlar: null, mesaj: yazi("is_calisiyor")});
      izlenenIs = yanit.is.id;
      isiIzle(isKutusu, yanit.is, signal, yenile);
      isKutusu.querySelector(".gunluk").focus();
    }

    const govde = document.createDocumentFragment();
    let eylemAlanlari = null;
    // Son kabulde önce bütünün farkı: karar düğmeleri onun altında durur.
    if (veri.durum === "son_kabul" && typeof veri.bastan_sona_fark === "string") {
      govde.append(bastanSonaPaneli(veri.bastan_sona_fark));
    }
    if (veri.durum === "hazirlik") {
      govde.append(baslatmaFormu(olcutler, iseBasla));
    } else if (["kapida", "karar_bekliyor", "yazar_bilgisi"].includes(veri.durum) && veri.kararlar) {
      async function kaydet(body) {
        try {
          return await istek(api + "/kararlar", {method: "PUT", body});
        } catch (hata) {
          // Seçimler tarayıcıdaki taslakta kalır (kayıt başarısız olunca taslak silinmez).
          if (hata.durum === 409 && hata.kod === "degisti") throw new Error(hata.message);
          if (hata.durum === 409) throw new Error(yazi("eski_sekme") + "\n" + hata.message);
          throw hata;
        }
      }
      govde.append(kararFormu(veri.kararlar, veri.editor_md, kaydet, iseBasla, veri.durum !== "kapida",
        "karar:" + ad));
    } else if (Object.hasOwn(DURUM_EYLEMLERI, veri.durum)) {
      const alanlar = oge("fieldset", null, "eylemler");
      eylemAlanlari = alanlar;
      // Hiç rapor gelmediyse "gelen raporlarla sürdür" anlamsız.
      const uygun = DURUM_EYLEMLERI[veri.durum].filter(([etiket]) =>
        etiket !== "gelenlerle_surdur" || (veri.hakem_raporu?.gelen ?? 0) > 0);
      // Son kabulde sayfanın gördüğü son taslak sürümü gönderilir: başka bir sekmede değişmişse işlem yapılmaz.
      const surum = veri.durum === "son_kabul" && veri.son_taslak ? {beklenen_sha256: veri.son_taslak.sha256} : {};
      const eylemler = uygun.map(([etiket, eylem, body], sira) => {
        const bekleme = EYLEM_BEKLEME_ETIKETLERI[eylem];
        const tus = dugme(etiket, () => eylemCalistir(alanlar, eylemHatasi, tus, bekleme,
          () => veriKorumaliBasla(iseBasla, eylem, {...surum, ...(body ?? {})})), sira === 0 ? "birincil" : null);
        return tus;
      });
      alanlar.append(...eylemler);
      govde.append(alanlar);
    }
    if (veri.durum === "son_kabul" && veri.son_taslak) {
      const kaydet = (body) => istek(api + "/son-taslak", {method: "PUT", body});
      govde.append(sonTaslakDuzenleyici(veri.son_taslak, kaydet, eylemAlanlari, async (mesaj) => {
        await yenile();
        eylemHatasi.textContent = "";
        const kutu = document.querySelector(".son-taslak [role=status]");
        if (kutu) kutu.textContent = mesaj;
      }, "sontaslak:" + ad));
    }
    if (veri.durum === "son_kabul" && sonDurum !== "son_kabul") seciliSekme = "son_kabul_md";
    if (veri.durum === "bitti" && sonDurum !== "bitti" && veri.son_metin) seciliSekme = "son_metin";
    if (KARAR_DURUMLARI.includes(veri.durum) && sonDurum !== veri.durum) kararPenceresi(veri);
    sonDurum = veri.durum;
    if (veri.tur && veri.durum !== "hazirlik") {
      govde.append(performansKutusu(api + "/performans", "kim-ne-yapti-" + ad, performansAcik,
        (acik) => { performansAcik = acik; }, signal));
    }
    govde.append(sekmeler(veri, seciliSekme, (sekme) => { seciliSekme = sekme; }));
    icerik.replaceChildren(govde);
  }

  async function gosterVeIzle() {
    const veri = await istek(api, {signal});
    const olcutler = veri.durum === "hazirlik" ? (await istek("/api/olcutler", {signal})).olcutler : [];
    if (signal.aborted) return;
    goster(veri, olcutler);
    if (veri.is && veri.is.id !== izlenenIs) {
      izlenenIs = veri.is.id;
      isiIzle(isKutusu, veri.is, signal, veri.is.durum === "calisiyor" ? yenile : null);
    }
    // İş sonucu yazıldıktan hemen sonra çalışma kilidi hâlâ bırakılmamış olabilir.
    if (veri.durum === "calisiyor" && veri.is?.durum !== "calisiyor") {
      yenileZamani = setTimeout(yenile, 1500);
    }
  }

  async function yenile() {
    try {
      await gosterVeIzle();
      if (signal.aborted) return;
      hataKutusu.textContent = "";
      yenileTus.hidden = true;
    } catch (hata) {
      if (signal.aborted) return;
      hataKutusu.textContent = hata.message;
      yenileTus.hidden = false;
    }
  }

  await gosterVeIzle();
  return bolum;
}

async function yeniSayfasi(signal) {
  const [{brief: sablon}, {olcutler}, varsayilanAyarlar] = await Promise.all([
    istek("/api/sablon/brief", {signal}),
    istek("/api/olcutler", {signal}),
    istek("/api/ayarlar/yeni", {signal}),
  ]);
  const sayfa = oge("div");
  const form = oge("form", null, "panel yeni-form");
  const alanlar = oge("fieldset", null, "yeni-alanlar");
  const ad = oge("input");
  ad.required = true;
  const metin = oge("textarea");
  metin.required = true;
  metin.rows = 10;
  const dosya = oge("input");
  dosya.type = "file";
  dosya.accept = ".md,.txt,.tex";
  const uzanti = secici(uzantilar, "md", (v) => "." + v);
  const brief = oge("textarea");
  brief.rows = 9;
  brief.value = sablon;
  const olcut = olcutSecici(olcutler);
  const baslat = oge("input");
  baslat.type = "checkbox";
  baslat.checked = true;
  const baslatEtiket = alan("baslat", baslat, "onay-kutusu tam-genislik");
  baslatEtiket.prepend(baslat);
  const olustur = dugme("ileri_ayarlar", null, "birincil");
  olustur.type = "submit";
  const hataKutusu = bildirim();
  const bildirimler = oge("div", null, "ust-bildirimler");
  bildirimler.append(hataKutusu);
  let okuyucu;

  dosya.addEventListener("change", () => {
    okuyucu?.abort();
    okuyucu = null;
    olustur.disabled = false;
    olustur.textContent = yazi("ileri_ayarlar");
    olustur.removeAttribute("aria-busy");
    hataKutusu.textContent = "";
    const dosyaVerisi = dosya.files[0];
    if (!dosyaVerisi) return;
    const secilenUzanti = dosyaVerisi.name.match(/\.([^.]+)$/)?.[1].toLowerCase();
    if (!uzantilar.includes(secilenUzanti)) {
      hataKutusu.textContent = yazi("uzanti_hatasi");
      dosya.value = "";
      return;
    }
    const okuma = new FileReader();
    okuyucu = okuma;
    olustur.disabled = true;
    const dugmeyiGeriAl = dugmeBekliyor(olustur, "dosya_okunuyor");
    okuma.addEventListener("load", () => {
      if (okuyucu !== okuma || signal.aborted) return;
      metin.value = okuma.result;
      uzanti.value = secilenUzanti;
      taslagiKaydet();
    });
    okuma.addEventListener("error", () => {
      if (okuyucu === okuma) hataKutusu.textContent = yazi("dosya_hatasi");
    });
    okuma.addEventListener("loadend", () => {
      if (okuyucu !== okuma) return;
      okuyucu = null;
      olustur.disabled = false;
      dugmeyiGeriAl();
    });
    okuma.readAsText(dosyaVerisi);
  });
  signal.addEventListener("abort", () => okuyucu?.abort(), {once: true});

  const alt = oge("div", null, "eylemler tam-genislik");
  alt.append(olustur);
  alanlar.append(
    alan("ad", ad, "tam-genislik"), alan("dosya", dosya), alan("uzanti", uzanti),
    alan("metin", metin, "tam-genislik"), alan("brief", brief, "tam-genislik"),
    alan("olcut", olcut), baslatEtiket, alt,
  );
  form.append(oge("h2", yazi("adim_metin")), bildirimler, alanlar);

  // Taslak: yazılanlar tarayıcıda saklanır; sayfadan ayrılıp dönünce geri gelir.
  const TASLAK = "yeni";
  const girisler = {ad, metin, uzanti, brief, olcut};
  function taslakVerisi() {
    return Object.fromEntries(Object.entries(girisler).map(([anahtar, giris]) => [anahtar, giris.value]));
  }
  let taslakZamani;
  function taslagiKaydet() {
    clearTimeout(taslakZamani);
    taslakZamani = setTimeout(() => {
      const veri = taslakVerisi();
      if (veri.ad.trim() || veri.metin.trim() || veri.brief !== sablon) taslakYaz(TASLAK, veri);
      else taslakSil(TASLAK);
    }, 300);
  }
  const eskiTaslak = taslakOku(TASLAK);
  if (eskiTaslak) {
    for (const [anahtar, giris] of Object.entries(girisler)) {
      if (typeof eskiTaslak[anahtar] !== "string") continue;
      if (giris.tagName === "SELECT" && ![...giris.options].some((o) => o.value === eskiTaslak[anahtar])) continue;
      giris.value = eskiTaslak[anahtar];
    }
    kirliTaslaklar.add(TASLAK);
    const atTus = dugme("taslagi_at", () => {
      taslakSil(TASLAK);
      sayfayiAc();
    });
    const not = bildirim("status");
    not.append(yazi("taslak_geri_yuklendi") + " ", atTus);
    bildirimler.append(not);
  }
  alanlar.addEventListener("input", taslagiKaydet);
  alanlar.addEventListener("change", taslagiKaydet);

  // 2. adım: bu çalışmanın ayarları. Başlangıç değerleri son çalışmadan (yoksa genel ayarlardan) gelir.
  const ikinci = oge("section", null, "panel yeni-ayarlar");
  ikinci.hidden = true;
  const kaynak = varsayilanAyarlar.kaynak === "son_calisma"
    ? yazi("ayar_kaynagi_son").replace("{ad}", varsayilanAyarlar.calisma)
    : yazi("ayar_kaynagi_genel");
  const ikinciBildirimler = oge("div", null, "ust-bildirimler");
  const ikinciHata = bildirim();
  ikinciBildirimler.append(ikinciHata);
  const geriTus = dugme("geri", () => {
    gonder.iptal();                                 // geri dönüp metni ya da ayarları değiştirince eski onay geçmez
    ikinci.hidden = true;
    form.hidden = false;
    olustur.focus();
  });
  const gonderimKilidi = oge("fieldset");          // onay akışı için; ayar formu kendi alanlarını kilitler
  let ayarSonrasi;
  const ayarFormuDugumu = ayarFormu(varsayilanAyarlar, signal, (ayarlar) => new Promise((coz) => {
    const veri = {
      ...taslakVerisi(), baslat: baslat.checked, ayarlar,
    };
    ayarSonrasi = coz;
    gonder(veri, ayarFormuDugumu.querySelector("button[type=submit]"), "olusturuluyor", async (body) => {
      const yanit = await istek("/api/calismalar", {method: "POST", body});
      clearTimeout(taslakZamani);
      taslakSil(TASLAK);
      if (!signal.aborted) location.hash = calismaYolu(yanit.ad);
    }).finally(() => ayarSonrasi?.());
  }), (mesaj, hata) => { ikinciHata.textContent = hata ? mesaj : ""; }, null,
  {calismaya: true, tus: "olustur_ve_baslat", geri: geriTus});
  ikinci.append(oge("h2", yazi("adim_ayarlar")), oge("p", kaynak, "ikincil-metin"), ikinciBildirimler,
    ayarFormuDugumu);
  const gonder = onayliGonderim(ikinci, gonderimKilidi, ikinciHata);

  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    if (okuyucu || alanlar.disabled) return;
    if (!form.reportValidity()) return;
    form.hidden = true;
    ikinci.hidden = false;
    ikinci.querySelector("h2").tabIndex = -1;
    ikinci.querySelector("h2").focus();
  });
  sayfa.append(oge("h1", yazi("yeni_calisma")), form, ikinci);
  return sayfa;
}

function ayarAlani(anahtar, kontrol, etiket = anahtar) {
  const kutu = oge("div", null, "ayar-alani");
  kutu.dataset.ayarAlani = anahtar;
  kutu.append(alan(etiket, kontrol, kontrol.type === "checkbox" ? "onay-kutusu" : null));
  return kutu;
}

function ayarSecici(degerler, deger, etiketle, kullanilamiyor) {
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

function ayarModeli(adaptor, deger) {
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

const BOS_AYAR_ROLU = {adapter: "", model: null, effort: null};

function ayarRolu(rol, katalog, secenekler) {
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
      // Ortamda sağlayıcı adresi değiştirilmişse (ör. ANTHROPIC_BASE_URL) not uyarı olarak gösterilir.
      ayrinti.append(oge(bilgi.uc_nokta ? "p" : "small", bilgi.veri_notu,
        bilgi.uc_nokta ? "uyari tam-genislik" : "ikincil-metin tam-genislik"));
    }
  }

  adaptor.addEventListener("change", () => goster(null));
  goster(rol);
  return {kutu, oku: () => adaptor.value ? {
    adapter: adaptor.value, model: model.oku(), effort: efor.disabled ? null : efor.value || null,
  } : null};
}

function hakemKimlikleriniTamamla(hakemler) {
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

function ayarBolumu(anahtar) {
  const bolum = oge("section", null, "panel");
  bolum.dataset.ayarAlani = anahtar;
  bolum.append(oge("h2", yazi(anahtar)));
  return bolum;
}

// secenekler.tus: gönder düğmesinin yazısı; secenekler.calismaya: true ise arayüz dili gibi genel alanlar gösterilmez.
function ayarFormu({ayarlar, adaptorler, hakem_gorevleri: hakemGorevleri = []}, signal, kaydet, bildir, basariMesaji, secenekler = {}) {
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
    const kayit = {oku: () => ({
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
  duzen.append(hakemBolumu);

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

async function ayarlarSayfasi(signal) {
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

function gbYaz(bayt) {
  if (bayt == null) return yazi("bilinmiyor_boyut");
  return (bayt / 1e9).toFixed(1).replace(".", ",") + " GB";
}

function metinDoldur(anahtar, degerler) {
  return Object.entries(degerler).reduce((m, [k, v]) => m.replaceAll("{" + k + "}", v ?? ""), yazi(anahtar));
}

async function yerelSayfasi(signal) {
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
      if (!signal.aborted) sayfayiAc();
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
    bolum(null, etiket, cubuk, ayrinti).classList.add("is-kutusu");
    setTimeout(() => { if (!signal.aborted) sayfayiAc(); }, 1500);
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
  durumBolumu.append(oge("p", metinDoldur("yerel_bilgiler", {klasor: veri.klasor, disk: gbYaz(veri.bos_disk),
    bellek: gbYaz(veri.bellek)}), "ikincil-metin"));

  if (veri.calisiyor) {
    const modeller = bolum("yerel_kurulu_modeller");
    if (!veri.modeller.length) modeller.append(oge("p", yazi("yerel_model_yok"), "bos"));
    const liste = oge("ul", null, "panel-listesi");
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

async function calismaAyarSayfasi(ad, signal) {
  const api = "/api/calisma/" + encodeURIComponent(ad) + "/ayarlar";
  const veri = await istek(api, {signal});
  const sayfa = oge("div");
  const ustBildirimler = oge("div", null, "ust-bildirimler");
  const basariKutusu = bildirim("status");
  const hataKutusu = bildirim();
  ustBildirimler.append(basariKutusu, hataKutusu);
  const icerik = oge("div");
  const geri = baglanti(yazi("calismaya_don"), calismaYolu(ad));
  sayfa.append(oge("h1", yazi("calisma_ayarlari") + " — " + ad),
    oge("p", yazi("calisma_ayarlari_notu"), "ikincil-metin"), ustBildirimler, icerik, geri);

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

function ayarlariAcilan(yol) {
  const eslesme = yol.match(/^#\/calisma\/([^/]+)\/ayarlar$/);
  return eslesme ? calismaAdi("#/calisma/" + eslesme[1]) : null;
}

function calismaAdi(yol) {
  if (!yol.startsWith("#/calisma/")) return null;
  try {
    const ad = decodeURIComponent(yol.slice("#/calisma/".length));
    return /^[A-Za-z0-9._-]+$/.test(ad) && ad !== "." && !ad.includes("..") ? ad : null;
  } catch {
    return null;
  }
}

function belirteciAl() {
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

function arayuzDiliniGoster(etkinDil, yol) {
  document.documentElement.lang = "tr";
  for (const [dugum, anahtar, hedef] of [
    [anaBaglanti, "calismalar", "#/"], [yeniBaglanti, "yeni_calisma", "#/yeni"],
    [yerelBaglanti, "yerel_modeller", "#/yerel-modeller"], [performansBaglanti, "kim_ne_yapti", "#/kim-ne-yapti"],
  ]) {
    dugum.textContent = yazi(anahtar);
    if (yol === hedef) dugum.setAttribute("aria-current", "page");
    else dugum.removeAttribute("aria-current");
  }
}

async function sayfayiAc() {
  etkinSayfa?.abort();
  etkinSayfa = new AbortController();
  const {signal} = etkinSayfa;
  kok.setAttribute("aria-busy", "true");
  const yukleniyor = oge("p", yazi("yukleniyor"), "bos");
  yukleniyor.setAttribute("role", "status");
  kok.replaceChildren(yukleniyor);
  try {
    belirteciAl();
    if (!belirtec) {
      kok.replaceChildren(oge("p", yazi("oturum_yok"), "uyari"));
      return;
    }
    const yol = location.hash || "#/";
    const durum = await istek("/api/durum", {signal});
    if (signal.aborted) return;
    arayuzDiliniGoster(durum.dil, yol);
    const ad = calismaAdi(yol);
    let sayfa;
    if (yol === "#/") sayfa = await listeSayfasi(signal, durum.rol_tanimli);
    else if (yol === "#/nasil") sayfa = nasilSayfasi();
    else if (yol === "#/yeni") sayfa = await yeniSayfasi(signal);
    else if (yol === "#/arsiv") sayfa = await arsivSayfasi(signal);
    else if (yol === "#/cop") sayfa = await copSayfasi(signal);
    else if (yol === "#/yerel-modeller") sayfa = await yerelSayfasi(signal);
    else if (yol === "#/kim-ne-yapti") sayfa = await performansSayfasi(signal);
    else if (ayarlariAcilan(yol)) sayfa = await calismaAyarSayfasi(ayarlariAcilan(yol), signal);
    else if (ad) sayfa = await calismaSayfasi(ad, signal);
    else {
      sayfa = oge("div");
      sayfa.append(oge("h1", yazi("bulunamadi")), baglanti(yazi("calismalar"), "#/", "birincil"));
    }
    if (!signal.aborted) kok.replaceChildren(sayfa);
  } catch (hata) {
    if (signal.aborted) return;
    const sorun = bildirim();
    sorun.textContent = hata.message;
    kok.replaceChildren(sorun, dugme("tekrar_dene", sayfayiAc, "birincil"));
  } finally {
    if (!signal.aborted) {
      kok.setAttribute("aria-busy", "false");
      kok.focus();
    }
  }
}

// Nabız: sayfa açık olduğu sürece sunucuya haber verir. Bütün panel sekmeleri kapanınca nabız kesilir ve terminaldeki
// arayüz birkaç dakika sonra kendiliğinden kapanır (arka planda iş varsa o bitince).
const NABIZ_ARALIGI = 20000;
function nabiz() {
  if (belirtec) istek("/api/nabiz").catch(() => {});
}
const nabizZamanlayici = setInterval(nabiz, NABIZ_ARALIGI);
nabizZamanlayici?.unref?.(); // yalnızca Node (testler): zamanlayıcı süreci açık tutmasın
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") nabiz();
});

window.addEventListener("hashchange", sayfayiAc);
sayfayiAc();
