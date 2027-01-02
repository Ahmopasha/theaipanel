// Tarayıcının kendi ES modülleri; derleme adımı yok. Test için birleştirme: tests/test_ui_istemci.py.
// Bu dosya sayfa yönlendirmesini ve çalışma sayfalarını taşır; öteki parçalar: temel.js (istek, taslak),
// ortak.js (ortak arayüz parçaları), karar.js, son-taslak.js, performans.js, ayar.js, yerel.js.
import { baglanti, bildirim, dugme, dugmeBekliyor, oge, yazi } from "./dom.js";
import { kodluMetin, markdown } from "./markdown.js";
import { belirtecVar, belirteciAl, istek, kirliTaslaklar, sayfaYenileyiciyiAyarla, taslakOku, taslakSil, taslakYaz } from "./temel.js";
import { alan, calismaYolu, durumAnahtari, durumRozeti, eylemCalistir, olcutSecici, onayPenceresi, onayliGonderim, panoyaKopyala, secici, tarih, turBilgisi, veriKorumaliBasla } from "./ortak.js";
import { kararFormu } from "./karar.js";
import { secimCubugu } from "./secim.js";
import { bastanSonaPaneli, sonTaslakDuzenleyici } from "./son-taslak.js";
import { dosyaIndir, performansKutusu, performansSayfasi } from "./performans.js";
import { ayarAlani, ayarFormu, calismaAyarSayfasi } from "./ayar.js";
import { yerelSayfasi } from "./yerel.js";


const kok = document.getElementById("uygulama");
const anaBaglanti = document.getElementById("calismalar-baglanti");
const yeniBaglanti = document.getElementById("yeni-baglanti");
const yerelBaglanti = document.getElementById("yerel-baglanti");
const performansBaglanti = document.getElementById("performans-baglanti");
const uzantilar = ["md", "txt", "tex"];
const WORD_SINIRI = 8 * 1024 * 1024;        // yüklenebilecek en büyük Word belgesi (bayt)
const WORD_TURU = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
let etkinSayfa;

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
  // Örnek çalışma: pakette gelen kısa metin, deneme aracıyla. Hesap ve ayar gerekmez, gerçek model çağrılmaz.
  const ornekHata = bildirim();
  const ornekTus = dugme("ornek_dene", async () => {
    const geriAl = dugmeBekliyor(ornekTus, "ornek_hazirlaniyor");
    ornekTus.disabled = true;
    ornekHata.textContent = "";
    try {
      const yanit = await istek("/api/ornek", {method: "POST", body: {}, signal});
      if (!signal.aborted) location.hash = calismaYolu(yanit.ad);
    } catch (hata) {
      if (signal.aborted) return;
      ornekHata.textContent = hata.message;
      ornekTus.disabled = false;
      geriAl();
    }
  });
  const ornekBolumu = oge("div", null, "ornek-calisma");
  const ornekNotu = oge("p", yazi("ornek_notu"), "ikincil-metin");
  if (!calismalar.length) {
    const ilk = oge("div", null, "eylemler");
    ilk.append(yeni, ornekTus);
    ornekBolumu.append(ilk, ornekNotu, ornekHata);
    sayfa.append(oge("p", yazi("calisma_yok"), "bos"), ornekBolumu, altBaglantilar);
    return sayfa;
  }
  ornekBolumu.append(ornekTus, ornekNotu, ornekHata);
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
  sayfa.append(ustBildirimler(hataKutusu), liste, ornekBolumu, altBaglantilar);
  return sayfa;
}

// Sayfa üstündeki yapışkan bildirim alanı: sayfa kaydırılınca da görünür.
function ustBildirimler(...kutular) {
  const alan_ = oge("div", null, "ust-bildirimler");
  alan_.append(...kutular);
  return alan_;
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
  sayfa.append(oge("h1", yazi("arsiv")), ustBildirimler(hataKutusu));
  if (!calismalar.length) sayfa.append(oge("p", yazi("arsiv_bos"), "bos"));
  const liste = oge("ul", null, "calisma-listesi arsiv-listesi");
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
  sayfa.append(oge("h1", yazi("cop_kutusu")), ustBildirimler(hataKutusu));
  if (!cop.length) sayfa.append(oge("p", yazi("cop_bos"), "bos"));
  const liste = oge("ul", null, "calisma-listesi cop-listesi");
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
    const geriTus = dugme("geri_al", () => yap(geriTus, () => istek(api + "/geri-al", {method: "POST"})));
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

// secimleEkle: karar adımında Metin sekmesinde seçilen parçayla kullanıcının kendi maddesini ekler.
function sekmeler(veri, secili, degisti, secimleEkle) {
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
  // Son metni ya da güncel taslağı Word belgesi olarak indirir (LaTeX metninde düğme yok).
  const wordTus = dugme("word_indir", async () => {
    const geriAl = dugmeBekliyor(wordTus, "hazirlaniyor");
    wordTus.disabled = true;
    try {
      const yanit = await istek("/api/calisma/" + encodeURIComponent(veri.ad) + "/word");
      const baytlar = Uint8Array.from(atob(yanit.veri), (c) => c.charCodeAt(0));
      dosyaIndir(new Blob([baytlar], {type: WORD_TURU}), yanit.ad);
      kopyaDurumu.textContent = yazi("word_indirildi");
    } catch (hata) {
      kopyaDurumu.textContent = hata.message;
    } finally {
      wordTus.disabled = false;
      geriAl();
    }
  }, "kopyala-dugmesi");
  wordTus.hidden = true;
  const arac = oge("div", null, "belge-araclari");
  arac.append(kopyaTus, wordTus, kopyaDurumu);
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
    wordTus.hidden = !(["son_metin", "metin"].includes(anahtar) && veri[anahtar] && veri.ad
      && !/\.tex$/i.test(anahtar === "son_metin" ? veri.son_metin_yol ?? "" : veri.metin_uzanti ?? ""));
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
        icerik.prepend(kodluMetin(oge("p", null, "ikincil-metin metin-yolu"),
          yazi("son_metin_dosyasi").replace("{yol}", veri.son_metin_tam_yol)));
      }
    } else if (anahtar === "ozet_md" && veri.ozet_kisa_md) {
      // Önce birkaç satırlık özet; tur tablosu, kim ne yaptı ve kullanım isteyen için açılır bölümde.
      const ayrinti = oge("details", null, "ayrintili-rapor");
      ayrinti.append(oge("summary", yazi("ayrintili_rapor")), markdown(veri.ozet_ayrinti_md ?? veri.ozet_md));
      icerik.replaceChildren(markdown(veri.ozet_kisa_md), ayrinti);
    } else if (anahtar === "metin" && veri.metin && secimleEkle) {
      const {kutu, metin} = secimCubugu(veri.metin, secimleEkle);
      metin.append(markdown(veri.metin));
      icerik.replaceChildren(kutu);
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
  bolum.append(oge("h2", yazi("belgeler")), cubuk, arac, icerik);
  sec(secili);
  return bolum;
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
  form.append(oge("h2", yazi("ilk_tur")), bildirimler, alanlar);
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
  yarim: [["devam_et", "devam"]],
  son_kabul: [["son_kabul_ver", "bitir"], ["dogrulama", "devam", {verify_round: true}]],
};

// Kullanıcıdan karar bekleyen durumlar: bu durumlardan birine girilince açılır pencere çıkar.
const KARAR_DURUMLARI = ["kapida", "hakem_eksik", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor", "kisaltma",
  "son_kabul", "yarim"];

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

const EYLEM_BEKLEME_ETIKETLERI = {
  devam: "baslatiliyor",
  bitir: "bitiriliyor",
};

// Yalnızca biten çalışmada: ilk izlenim formunun bağlantısı. Kullanıcı tıklamadıkça hiçbir şey açılmaz ya da gitmez.
function ilkIzlenimSatiri(adres) {
  const satir = oge("p", yazi("ilk_izlenim") + " ", "ikincil-metin ilk-izlenim");
  const bag = baglanti(yazi("ilk_izlenim_baglanti"), adres);
  bag.target = "_blank";
  bag.rel = "noopener noreferrer";
  satir.append(bag, " " + yazi("ilk_izlenim_notu"));
  return satir;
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
    let secimleEkle = null;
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
      const form = kararFormu(veri.kararlar, veri.editor_md, kaydet, iseBasla, veri.durum !== "kapida",
        "karar:" + ad, veri.metin);
      secimleEkle = form.secimleEkle;
      govde.append(form);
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
      const kararPaneli = oge("section", null, "panel");
      kararPaneli.append(oge("h2", yazi("karariniz")), alanlar);
      govde.append(kararPaneli);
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
    govde.append(sekmeler(veri, seciliSekme, (sekme) => { seciliSekme = sekme; }, secimleEkle));
    if (veri.durum === "bitti" && veri.ilk_izlenim) govde.append(ilkIzlenimSatiri(veri.ilk_izlenim));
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
  dosya.accept = ".md,.txt,.tex,.docx";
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
  const dosyaBilgisi = bildirim("status");
  // Dosya hatası alanın hemen altında yazar ve odak alana gider.
  const dosyaAlani = ayarAlani("dosya", dosya);
  const dosyaHatasi = oge("p", null, "ayar-alan-hatasi");
  dosyaHatasi.id = "dosya-hatasi";
  dosyaHatasi.setAttribute("role", "alert");
  dosyaAlani.append(dosyaHatasi);
  function dosyaHatasiGoster(mesaj) {
    dosyaHatasi.textContent = mesaj;
    if (!mesaj) {
      dosya.removeAttribute("aria-invalid");
      dosya.removeAttribute("aria-describedby");
      return;
    }
    dosya.setAttribute("aria-invalid", "true");
    dosya.setAttribute("aria-describedby", dosyaHatasi.id);
    dosya.focus();
  }
  const bildirimler = oge("div", null, "ust-bildirimler");
  bildirimler.append(hataKutusu, dosyaBilgisi);
  let okuyucu;
  let wordSirasi = 0;

  // Word belgesi: baytlar bu bilgisayardaki panele gönderilir, orada Markdown'a çevrilip forma konur.
  async function wordOku(dosyaVerisi) {
    const sira = ++wordSirasi;
    if (dosyaVerisi.size > WORD_SINIRI) {
      dosyaHatasiGoster(yazi("word_buyuk"));
      dosya.value = "";
      return;
    }
    olustur.disabled = true;
    const dugmeyiGeriAl = dugmeBekliyor(olustur, "dosya_okunuyor");
    try {
      const baytlar = new Uint8Array(await dosyaVerisi.arrayBuffer());
      let ikili = "";
      for (let i = 0; i < baytlar.length; i += 0x8000) ikili += String.fromCharCode(...baytlar.subarray(i, i + 0x8000));
      const yanit = await istek("/api/word/metin", {method: "POST", body: {veri: btoa(ikili)}, signal});
      if (sira !== wordSirasi || signal.aborted) return;
      metin.value = yanit.metin;
      uzanti.value = "md";
      dosyaBilgisi.textContent = yazi("word_cevrildi")
        + (yanit.atlanan_resim ? " " + yazi("word_resim").replace("{n}", yanit.atlanan_resim) : "");
      taslagiKaydet();
    } catch (hata) {
      if (sira === wordSirasi && !signal.aborted) dosyaHatasiGoster(hata.message || yazi("dosya_hatasi"));
    } finally {
      if (sira === wordSirasi) {
        olustur.disabled = false;
        dugmeyiGeriAl();
      }
    }
  }

  dosya.addEventListener("change", () => {
    okuyucu?.abort();
    okuyucu = null;
    wordSirasi += 1;
    dosyaBilgisi.textContent = "";
    olustur.disabled = false;
    olustur.textContent = yazi("ileri_ayarlar");
    olustur.removeAttribute("aria-busy");
    hataKutusu.textContent = "";
    dosyaHatasiGoster("");
    const dosyaVerisi = dosya.files[0];
    if (!dosyaVerisi) return;
    const secilenUzanti = dosyaVerisi.name.match(/\.([^.]+)$/)?.[1].toLowerCase();
    if (secilenUzanti === "docx") return wordOku(dosyaVerisi);
    if (!uzantilar.includes(secilenUzanti)) {
      dosyaHatasiGoster(yazi("uzanti_hatasi"));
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
      if (okuyucu === okuma) dosyaHatasiGoster(yazi("dosya_hatasi"));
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
    alan("ad", ad, "tam-genislik"), dosyaAlani, alan("uzanti", uzanti),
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
  // Ayar formunun bölümleri kendi panelleridir; bu adım ikinci bir panelle sarılmaz (DESIGN.md: iç içe panel yok).
  const ikinci = oge("section", null, "yeni-ayarlar");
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
  const ikinciBaslik = oge("header", null, "calisma-basligi");
  ikinciBaslik.append(oge("h2", yazi("adim_ayarlar")), oge("p", kaynak, "ikincil-metin"));
  ikinci.append(ikinciBaslik, ikinciBildirimler, ayarFormuDugumu);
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
    if (!belirtecVar()) {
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
      // Sayfa açılırken karar penceresi çıktıysa odak pencerededir; sayfa odağı geri almaz.
      if (!document.querySelector(".pencere-arkasi")) kok.focus();
    }
  }
}

// Nabız: sayfa açık olduğu sürece sunucuya haber verir. Bütün panel sekmeleri kapanınca nabız kesilir ve terminaldeki
// arayüz birkaç dakika sonra kendiliğinden kapanır (arka planda iş varsa o bitince).
const NABIZ_ARALIGI = 20000;
function nabiz() {
  if (belirtecVar()) istek("/api/nabiz").catch(() => {});
}
const nabizZamanlayici = setInterval(nabiz, NABIZ_ARALIGI);
nabizZamanlayici?.unref?.(); // yalnızca Node (testler): zamanlayıcı süreci açık tutmasın
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") nabiz();
});

sayfaYenileyiciyiAyarla(sayfayiAc);
window.addEventListener("hashchange", sayfayiAc);
sayfayiAc();
