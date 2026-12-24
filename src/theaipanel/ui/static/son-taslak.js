// Son kabul: baştan sona fark ve son taslağı tarayıcıda düzenleme.
import { bildirim, dugme, oge, yazi } from "./dom.js";
import { farkGorunumu, kodluMetin } from "./markdown.js";
import { kirliTaslaklar, taslakOku, taslakSil, taslakYaz } from "./temel.js";
import { eylemCalistir, metinSatiri, panoyaKopyala } from "./ortak.js";

// Yazarın dolduracağı alan: açıklamalı [YAZAR: soru] ya da yalın [YAZAR]. Sunucudaki kuralla aynı (quotes.py).
export const YAZAR_NOTU = /\[YAZAR(?::[^\]]*)?\]/g;

export function yazarNotuSayisi(metin) {
  return (metin.match(YAZAR_NOTU) ?? []).length;
}

// Son kabul ekranının ilk bölümü: ilk metin ile son taslak arasındaki fark (bütün turların toplamı). Belgelerdeki
// "Son kabul" sekmesi yalnızca son turun farkını ayrıntılı verir; önceki turlarda değişen burada görünür.
export function bastanSonaPaneli(fark) {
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
export function sonTaslakDuzenleyici(sonTaslak, kaydet, eylemAlanlari, kaydedilince, taslakAdi) {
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
  const konum = kodluMetin(oge("p", null, "ikincil-metin"), yazi("son_metin_konumu").replace("{yol}", sonTaslak.yol));
  bolum.append(oge("h2", yazi("son_taslak")), oge("p", yazi("son_taslak_aciklama")), konum, sayac, bildirimler);
  if (sonTaslak.panel_hali_var) {
    const yol = sonTaslak.yol.replace(/(\.[^./]+)$/, ".panel$1");
    bolum.append(kodluMetin(oge("p", null, "ikincil-metin"), yazi("panel_hali_saklandi").replace("{yol}", yol)));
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
