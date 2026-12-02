"use strict";

const T = {
  tr: {
    calismalar: "Calismalar",
    yeni_calisma: "Yeni calisma",
    kurulum: "Calismaya baslamak icin rolleri tanimlayin.",
    ayarlar: "Ayarlar",
    reviewers: "Hakemler",
    reviewer: "Hakem",
    hakem_ekle: "Hakem ekle",
    hakem_sil: "Hakemi sil",
    id: "Hakem kimligi",
    enabled: "Etkin",
    editor: "Editor",
    reviser: "Revizor",
    holdout: "Son sinav hakemi",
    genel: "Genel",
    adapter: "Adaptor",
    adaptor_sec: "Adaptor secin",
    kurulu_degil: "Kurulu olmayan adaptorler",
    kullanilamiyor: "Kullanilamiyor",
    model: "Model",
    ozel_model: "Ozel model",
    cli_varsayilani: "CLI varsayilani",
    onerilen: "Onerilen",
    effort: "Efor",
    kapali: "Kapali",
    max_rounds: "Azami tur sayisi",
    min_reviewers: "Asgari hakem sayisi",
    gate: "Kapi modu",
    manual: "Elle onay",
    auto: "Otomatik",
    report_language: "Rapor dili",
    ui_language: "Arayuz dili",
    tr: "Turkce",
    en: "Ingilizce",
    ayarlar_kaydedildi: "Ayarlar kaydedildi.",
    yukleniyor: "Yukleniyor...",
    calisma_yok: "Henuz calisma yok.",
    bulunamadi: "Sayfa bulunamadi.",
    baglanti_hatasi: "Sunucudan yanit alinamadi.",
    belirtec_yok: "Terminaldeki adresi acin.",
    tekrar_dene: "Tekrar dene",
    durum: "Durum",
    tur: "Tur",
    guncelleme: "Guncelleme",
    hazirlik: "Hazirlik",
    kapida: "Karar kapisinda",
    karar_bekliyor: "Karar bekliyor",
    yazar_bilgisi: "Yazar bilgisi bekleniyor",
    brief_bekliyor: "Brief bekleniyor",
    kisaltma: "Kisaltma bekleniyor",
    son_kabul: "Son kabul",
    bitti: "Bitti",
    calisiyor: "Calisiyor",
    bilinmiyor: "Bilinmiyor",
    karar_kapisi: "Karar kapisi",
    plan: "Editorun plani",
    ask: "Kararinizi bekleyen maddeler",
    user_items: "Kendi maddeleriniz",
    madde: "Yeni madde",
    madde_yok: "Bu turda editor maddesi yok.",
    madde_ekle: "Kendi maddeni ekle",
    kaldir: "Maddeyi kaldir",
    action: "Yapilacak is",
    location: "Yer",
    title: "Baslik",
    severity: "Onem",
    kritik: "Kritik",
    major: "Onemli",
    minor: "Dusuk",
    note: "Not",
    author_input: "Yazar bilgisi",
    duplicate_of: "Tekrari olan kaydin kimligi",
    gerekce: "Gerekce",
    soru: "Yazara soru",
    kabul: "Kabul",
    ret: "Ret",
    kaydet: "Kaydet",
    kaydet_ve_devam: "Kaydet ve devam et",
    kaydedildi: "Kararlar kaydedildi.",
    eski_sekme: "Bu sekmedeki tur bilgisi eski olabilir. Kararlari kaydetmeden once sayfayi yenileyin.",
    belgeler: "Calisma belgeleri",
    editor_md: "Editor raporu",
    ozet_md: "Ozet",
    metin: "Metin",
    son_kabul_md: "Son kabul",
    son_metin: "Son metin",
    belge_yok: "Bu belge henuz yok.",
    son_kabul_ver: "Son kabulu ver",
    dogrulama: "Dogrulama turu ac",
    brief_turu_ac: "Yeni brief ile tur ac",
    devam_et: "Devam et",
    bitir: "Bitir",
    aciklarla_bitir: "Acik kayitlarla bitir",
    is_gunlugu: "Is gunlugu",
    is_calisiyor: "Arka planda calisiyor...",
    is_hata: "Is hatayla bitti",
    cikis_kodu: "Cikis kodu",
    ad: "Calisma adi",
    dosya: "Dosyadan yukle (.md, .txt, .tex)",
    uzanti: "Dosya bicimi",
    brief: "Brief",
    olcut: "Olcut",
    baslat: "Olusturunca ilk turu baslat",
    ilk_turu_baslat: "1. turu baslat",
    olustur: "Calisma olustur",
    dosya_hatasi: "Dosya okunamadi.",
    uzanti_hatasi: "Bir .md, .txt ya da .tex dosyasi secin.",
    veri_onay_soru: "Bu satirlar korunan veri icermiyor ve secili saglayicilara gonderilebilir mi?",
    veri_onay: "Onayla ve yeniden gonder",
  },
  en: {
    calismalar: "Works",
    yeni_calisma: "New work",
    kurulum: "Configure roles to start a work.",
    ayarlar: "Settings",
    reviewers: "Reviewers",
    reviewer: "Reviewer",
    hakem_ekle: "Add reviewer",
    hakem_sil: "Remove reviewer",
    id: "Reviewer ID",
    enabled: "Enabled",
    editor: "Editor",
    reviser: "Reviser",
    holdout: "Holdout reviewer",
    genel: "General",
    adapter: "Adapter",
    adaptor_sec: "Select an adapter",
    kurulu_degil: "Adapters that are not installed",
    kullanilamiyor: "Unavailable",
    model: "Model",
    ozel_model: "Custom model",
    cli_varsayilani: "CLI default",
    onerilen: "Recommended",
    effort: "Effort",
    kapali: "Off",
    max_rounds: "Maximum rounds",
    min_reviewers: "Minimum reviewers",
    gate: "Gate mode",
    manual: "Manual approval",
    auto: "Automatic",
    report_language: "Report language",
    ui_language: "Interface language",
    tr: "Turkish",
    en: "English",
    ayarlar_kaydedildi: "Settings saved.",
    yukleniyor: "Loading...",
    calisma_yok: "No works yet.",
    bulunamadi: "Page not found.",
    baglanti_hatasi: "No response from the server.",
    belirtec_yok: "Open the address shown in the terminal to start your session.",
    tekrar_dene: "Try again",
    durum: "Status",
    tur: "Round",
    guncelleme: "Updated",
    hazirlik: "Preparing",
    kapida: "At the decision gate",
    karar_bekliyor: "Awaiting a decision",
    yazar_bilgisi: "Awaiting author input",
    brief_bekliyor: "Awaiting brief review",
    kisaltma: "Awaiting shortening",
    son_kabul: "Final acceptance",
    bitti: "Finished",
    calisiyor: "Running",
    bilinmiyor: "Unknown",
    karar_kapisi: "Decision gate",
    plan: "Editor's plan",
    ask: "Items awaiting your decision",
    user_items: "Your own items",
    madde: "New item",
    madde_yok: "No editor items this round.",
    madde_ekle: "Add your own item",
    kaldir: "Remove item",
    action: "Action",
    location: "Location",
    title: "Title",
    severity: "Severity",
    kritik: "Critical",
    major: "Major",
    minor: "Minor",
    note: "Note",
    author_input: "Author input",
    duplicate_of: "ID of duplicated item",
    gerekce: "Rationale",
    soru: "Question for the author",
    kabul: "Accept",
    ret: "Reject",
    kaydet: "Save",
    kaydet_ve_devam: "Save and continue",
    kaydedildi: "Decisions saved.",
    eski_sekme: "This tab may show an older round. Reload the page before saving decisions.",
    belgeler: "Work documents",
    editor_md: "Editor's report",
    ozet_md: "Summary",
    metin: "Draft",
    son_kabul_md: "Final acceptance",
    son_metin: "Final text",
    belge_yok: "This document is not available yet.",
    son_kabul_ver: "Give final acceptance",
    dogrulama: "Start a verification round",
    brief_turu_ac: "Start a round with the new brief",
    devam_et: "Continue",
    bitir: "Finish",
    aciklarla_bitir: "Finish with open items",
    is_gunlugu: "Job log",
    is_calisiyor: "Running in the background...",
    is_hata: "Job failed",
    cikis_kodu: "Exit code",
    ad: "Work name",
    dosya: "Load from a file (.md, .txt, .tex)",
    uzanti: "File format",
    brief: "Brief",
    olcut: "Rubric",
    baslat: "Start the first round on creation",
    ilk_turu_baslat: "Start round 1",
    olustur: "Create work",
    dosya_hatasi: "The file could not be read.",
    uzanti_hatasi: "Choose a .md, .txt or .tex file.",
    veri_onay_soru: "Are these lines free of protected data and safe to send to the selected providers?",
    veri_onay: "Confirm and resend",
  },
};

const kok = document.getElementById("uygulama");
const anaBaglanti = document.getElementById("calismalar-baglanti");
const ayarlarBaglantisi = document.getElementById("ayarlar-baglanti");
const durumlar = [
  "hazirlik", "kapida", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor",
  "kisaltma", "son_kabul", "bitti", "calisiyor", "bilinmiyor",
];
const onemler = ["kritik", "major", "minor"];
const uzantilar = ["md", "txt", "tex"];
let dil = "tr";
let belirtec;
let etkinSayfa;

function yazi(anahtar) {
  return T[dil][anahtar];
}

function oge(tur, metin, sinif) {
  const dugum = document.createElement(tur);
  if (metin != null) dugum.textContent = metin;
  if (sinif) dugum.className = sinif;
  return dugum;
}

function dugme(anahtar, eylem, sinif) {
  const sonuc = oge("button", yazi(anahtar), sinif);
  sonuc.type = "button";
  if (eylem) sonuc.addEventListener("click", eylem);
  return sonuc;
}

function baglanti(metin, hedef, sinif) {
  const sonuc = oge("a", metin, sinif);
  sonuc.href = hedef;
  return sonuc;
}

function bildirim(rol = "alert") {
  const sonuc = oge("p", null, rol === "alert" ? "hata" : "bildirim");
  sonuc.setAttribute("role", rol);
  return sonuc;
}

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
    const mesaj = yanit.status === 403 ? yazi("belirtec_yok") : veri?.hata || yazi("baglanti_hatasi");
    throw Object.assign(new Error(mesaj), {
      durum: yanit.status, kod: veri?.kod, satirlar: veri?.satirlar, alan: veri?.alan,
    });
  }
  return veri;
}

function calismaYolu(ad) {
  return "#/calisma/" + encodeURIComponent(ad);
}

function durumRozeti(durum) {
  const anahtar = durumlar.includes(durum) ? durum : "bilinmiyor";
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

async function listeSayfasi(signal, rolTanimli) {
  const {calismalar} = await istek("/api/calismalar", {signal});
  const ust = oge("div", null, "sayfa-ustu");
  ust.append(oge("h1", yazi("calismalar")), dugme("yeni_calisma", () => {
    location.hash = "#/yeni";
  }, "birincil"));
  const sayfa = document.createDocumentFragment();
  sayfa.append(ust);
  if (!rolTanimli) {
    const uyari = oge("p", yazi("kurulum") + " ", "uyari");
    uyari.append(baglanti(yazi("ayarlar"), "#/ayarlar"));
    sayfa.append(uyari);
  }
  if (!calismalar.length) {
    sayfa.append(oge("p", yazi("calisma_yok"), "bos"));
    return sayfa;
  }
  const liste = oge("ul", null, "calisma-listesi");
  for (const calisma of calismalar) {
    const satir = oge("li", null, "calisma-satiri");
    const ad = baglanti(calisma.ad, calismaYolu(calisma.ad));
    const guncelleme = oge("span", yazi("guncelleme") + " ", "ikincil-metin");
    guncelleme.append(tarih(calisma.guncelleme));
    satir.append(ad, durumRozeti(calisma.durum), oge("span", turBilgisi(calisma)), guncelleme);
    liste.append(satir);
  }
  sayfa.append(liste);
  return sayfa;
}

// Markdown ve model çıktıları yalnızca metin düğümlerine yazılır.
const SATIR_ICI = /\\([\\`*_\[\]|])|!?\[[^\]\n]*\]\([^\n]*?\)|(`+)([^\n]*?)\2|\*\*(.+?)\*\*|__(.+?)__|\*([^*]+)\*|(?:^|(?<=\W))_([^_]+)_(?!\w)/g;
const BASLIK = /^ {0,3}(#{1,6})\s+(.*)$/;
const CIT = /^ {0,3}(`{3,}|~{3,}).*$/;
const LISTE = /^(\s*)([-+*]|\d+\.)\s+(.*)$/;
const ALINTI = /^ {0,3}>[ \t]?(.*)$/;
const AYRAC = /^ {0,3}(?:-{3,}|\*{3,}|_{3,})\s*$/;

function satirIci(hedef, metin) {
  let son = 0;
  for (const eslesme of metin.matchAll(SATIR_ICI)) {
    const [parca, kacis, kodSiniri, kod, kalinYildiz, kalinAlt, italikYildiz, italikAlt] = eslesme;
    hedef.append(metin.slice(son, eslesme.index));
    if (kacis) hedef.append(kacis);
    else if (kodSiniri) hedef.append(oge("code", kod));
    else if (kalinYildiz || kalinAlt) hedef.append(oge("strong", kalinYildiz ?? kalinAlt));
    else if (italikYildiz || italikAlt) hedef.append(oge("em", italikYildiz ?? italikAlt));
    else hedef.append(parca);
    son = eslesme.index + parca.length;
  }
  hedef.append(metin.slice(son));
  return hedef;
}

function hucreler(satir) {
  return satir.trim().replace(/^\||(?<!\\)\|$/g, "").split(/(?<!\\)\|/).map((hucre) => hucre.trim());
}

function tabloBaslangici(satir, ayrac) {
  if (!satir.includes("|") || !ayrac) return false;
  const sutunlar = hucreler(ayrac);
  return hucreler(satir).length === sutunlar.length && sutunlar.every((hucre) => /^:?-{3,}:?$/.test(hucre));
}

function tablo(satirlar, i, hedef) {
  const kutu = oge("div", null, "tablo-kutusu");
  const tablo = oge("table");
  const bas = oge("thead");
  const govde = oge("tbody");
  const basliklar = hucreler(satirlar[i]);
  function satir(hucreDizisi, baslik) {
    const tr = oge("tr");
    for (const metin of hucreDizisi) {
      const hucre = satirIci(oge(baslik ? "th" : "td"), metin);
      if (baslik) hucre.scope = "col";
      tr.append(hucre);
    }
    return tr;
  }
  bas.append(satir(basliklar, true));
  i += 2;
  while (satirlar[i]?.includes("|")) {
    const degerler = hucreler(satirlar[i]);
    govde.append(satir(basliklar.map((_, sutun) => degerler[sutun] ?? ""), false));
    i++;
  }
  tablo.append(bas, govde);
  kutu.append(tablo);
  hedef.append(kutu);
  return i;
}

function listeOku(satirlar, i, hedef) {
  const yigin = [];
  while (i < satirlar.length) {
    const eslesme = satirlar[i].match(LISTE);
    if (!eslesme) break;
    const [, bosluk, isaret, metin] = eslesme;
    const girinti = bosluk.replace(/\t/g, "    ").length;
    const sirali = isaret.endsWith(".");
    while (yigin.length && yigin.at(-1).girinti > girinti) yigin.pop();
    const onceki = yigin.at(-1);
    if (!onceki || onceki.girinti < girinti || onceki.sirali !== sirali) {
      const liste = oge(sirali ? "ol" : "ul");
      if (sirali) liste.start = Number.parseInt(isaret, 10);
      if (onceki?.girinti === girinti) yigin.pop();
      (yigin.at(-1)?.madde ?? hedef).append(liste);
      yigin.push({girinti, sirali, liste});
    }
    const duzey = yigin.at(-1);
    duzey.madde = satirIci(oge("li"), metin);
    duzey.liste.append(duzey.madde);
    i++;
  }
  return i;
}

function markdown(metin) {
  if (!metin) return oge("p", yazi("belge_yok"), "bos");
  const govde = oge("div", null, "markdown");
  const satirlar = metin.split(/\r\n?|\n/);
  let i = 0;
  while (i < satirlar.length) {
    const satir = satirlar[i];
    const baslik = satir.match(BASLIK);
    const cit = satir.match(CIT);
    if (!satir.trim()) {
      i++;
    } else if (cit) {
      const kod = [];
      const kapanis = new RegExp("^ {0,3}" + cit[1][0] + "{" + cit[1].length + ",}\\s*$");
      while (++i < satirlar.length && !kapanis.test(satirlar[i])) kod.push(satirlar[i]);
      const pre = oge("pre");
      pre.append(oge("code", kod.join("\n")));
      govde.append(pre);
      i++;
    } else if (baslik) {
      const seviye = Math.min(baslik[1].length + 1, 6);
      govde.append(satirIci(oge("h" + seviye), baslik[2].replace(/\s+#+\s*$/, "")));
      i++;
    } else if (tabloBaslangici(satir, satirlar[i + 1])) {
      i = tablo(satirlar, i, govde);
    } else if (LISTE.test(satir)) {
      i = listeOku(satirlar, i, govde);
    } else if (ALINTI.test(satir)) {
      const alinti = oge("blockquote");
      while (i < satirlar.length) {
        const eslesme = satirlar[i].match(ALINTI);
        if (!eslesme) break;
        if (eslesme[1]) alinti.append(satirIci(oge("p"), eslesme[1]));
        i++;
      }
      govde.append(alinti);
    } else if (AYRAC.test(satir)) {
      govde.append(oge("hr"));
      i++;
    } else {
      const paragraf = [satir];
      while (++i < satirlar.length) {
        const siradaki = satirlar[i];
        if (!siradaki.trim() || CIT.test(siradaki) || BASLIK.test(siradaki) || LISTE.test(siradaki) ||
            ALINTI.test(siradaki) || AYRAC.test(siradaki) || tabloBaslangici(siradaki, satirlar[i + 1])) break;
        paragraf.push(siradaki);
      }
      govde.append(satirIci(oge("p"), paragraf.join(" ")));
    }
  }
  return govde;
}

function sekmeler(veri, secili, degisti) {
  const bolum = oge("section", null, "panel belgeler");
  const cubuk = oge("div", null, "sekmeler");
  cubuk.setAttribute("role", "tablist");
  cubuk.setAttribute("aria-label", yazi("belgeler"));
  const icerik = oge("div", null, "sekme-icerigi");
  icerik.id = "belge-icerigi";
  icerik.tabIndex = 0;
  icerik.setAttribute("role", "tabpanel");
  const tuslar = ["editor_md", "ozet_md", "metin", "son_kabul_md"].map((anahtar) => {
    const tus = dugme(anahtar, () => sec(anahtar));
    tus.id = "belge-" + anahtar;
    tus.setAttribute("role", "tab");
    tus.setAttribute("aria-controls", icerik.id);
    tus.dataset.belge = anahtar;
    return tus;
  });

  function sec(anahtar) {
    for (const tus of tuslar) {
      const etkin = tus.dataset.belge === anahtar;
      tus.setAttribute("aria-selected", String(etkin));
      tus.tabIndex = etkin ? 0 : -1;
    }
    icerik.setAttribute("aria-labelledby", "belge-" + anahtar);
    icerik.replaceChildren(markdown(veri[anahtar]));
    if (anahtar === "metin" && veri.son_metin && veri.son_metin !== veri.metin) {
      const son = oge("details", null, "son-metin");
      son.append(oge("summary", yazi("son_metin")), oge("pre", veri.son_metin));
      icerik.append(son);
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
  bolum.append(cubuk, icerik);
  sec(secili);
  return bolum;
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
  const varsayilan = dil === "en" ? "general" : "genel";
  const olcut = secici(olcutler, olcutler.includes(varsayilan) ? varsayilan : olcutler[0]);
  olcut.required = true;
  return olcut;
}

const PLAN_ALANLARI = ["decision", "action", "location", "severity", "note", "author_input", "duplicate_of"];
const KULLANICI_ALANLARI = ["action", "location", "title", "severity", "note"];

function kararKarti(madde, kaldir) {
  const kart = oge("article", null, "madde");
  const bas = oge("header", null, "madde-ustu");
  const baslik = oge("h4", madde.title || madde.id || madde.ledger_id || yazi("madde"));
  const rozet = oge("span", null, "rozet");
  bas.append(baslik, rozet);
  kart.append(bas);
  for (const [anahtar, metin] of [["gerekce", madde.rationale], ["soru", madde.author_question]]) {
    if (metin) {
      const aciklama = oge("p", null, "madde-aciklamasi");
      aciklama.append(oge("strong", yazi(anahtar) + " "), metin);
      kart.append(aciklama);
    }
  }

  const alanlar = oge("div", null, "madde-alanlari");
  function bagla(anahtar, giris, sinif, degisti = () => {}) {
    giris.addEventListener("input", () => {
      madde[anahtar] = giris.value;
      degisti();
    });
    alanlar.append(alan(anahtar, giris, sinif));
    return giris;
  }
  function metinGirisi(anahtar, cokSatirli, sinif, degisti) {
    const giris = oge(cokSatirli ? "textarea" : "input");
    if (cokSatirli) giris.rows = 2;
    giris.value = madde[anahtar] ?? "";
    return bagla(anahtar, giris, sinif, degisti);
  }
  if (kaldir) metinGirisi("title", false, "tam-genislik", () => {
    baslik.textContent = madde.title || yazi("madde");
  });
  const action = metinGirisi("action", true, "tam-genislik");
  action.required = Boolean(kaldir);
  metinGirisi("location", false);
  const secenekler = onemler.includes(madde.severity) ? onemler : ["", ...onemler];
  const onem = secici(secenekler, madde.severity ?? "", (v) => v ? yazi(v) : "—");
  function onemGoster() {
    rozet.textContent = onem.value ? yazi(onem.value) : "—";
    rozet.className = "rozet onem-" + onem.value;
  }
  bagla("severity", onem, null, onemGoster);
  onemGoster();
  metinGirisi("note", true, "tam-genislik");
  kart.append(alanlar);

  const eylemler = oge("div", null, "eylemler");
  if (kaldir) {
    eylemler.append(dugme("kaldir", kaldir));
  } else {
    metinGirisi("author_input", true, "tam-genislik");
    const tekrar = metinGirisi("duplicate_of", false, "tam-genislik", secimiGoster);
    const kabul = dugme("kabul", () => kararVer("kabul"));
    const ret = dugme("ret", () => kararVer("ret"));
    function secimiGoster() {
      if (tekrar.value.trim()) madde.decision = null;
      kabul.setAttribute("aria-pressed", String(madde.decision === "kabul"));
      ret.setAttribute("aria-pressed", String(madde.decision === "ret"));
    }
    function kararVer(karar) {
      madde.decision = karar;
      if (tekrar.value) madde.duplicate_of = tekrar.value = "";
      secimiGoster();
    }
    secimiGoster();
    eylemler.append(kabul, ret);
  }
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

function kararFormu(kararlar, rapor, kaydet, iseBasla, aciklarlaBitir) {
  let belge;
  const gerekceler = raporGerekceleri(rapor);
  const form = oge("form", null, "panel kararlar");
  const alanlar = oge("fieldset");
  const kartlar = oge("div", null, "kartlar");
  const hataKutusu = bildirim();
  const durumKutusu = bildirim("status");
  const kaydetTus = dugme("kaydet");
  const devamTus = dugme("kaydet_ve_devam", null, "birincil");
  kaydetTus.type = devamTus.type = "submit";
  const bitirTus = aciklarlaBitir && dugme("aciklarla_bitir", () => {
    eylemCalistir(alanlar, hataKutusu, () => iseBasla("bitir"));
  });

  function kartlariGoster(veri) {
    belge = {
      round: veri.round,
      plan: (veri.plan ?? []).map((madde) => ({...madde, rationale: madde.rationale ?? gerekceler.get(madde.id)})),
      ask: (veri.ask ?? []).map((madde) => ({...madde})),
      user_items: (veri.user_items ?? []).map((madde) => ({...madde})),
    };
    kartlar.replaceChildren();
    if (!belge.plan.length && !belge.ask.length) kartlar.append(oge("p", yazi("madde_yok"), "bos"));
    for (const grup of ["plan", "ask"]) {
      if (!belge[grup].length) continue;
      const bolum = oge("section");
      bolum.append(oge("h3", yazi(grup)));
      for (const madde of belge[grup]) bolum.append(kararKarti(madde));
      kartlar.append(bolum);
    }
    for (const madde of belge.user_items) kartEkle(madde);
  }

  const kullaniciKartlari = oge("div");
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
    return {
      round: belge.round,
      plan: belge.plan.map((madde) => ({id: madde.id, ...sec(madde, PLAN_ALANLARI)})),
      ask: belge.ask.map((madde) => ({ledger_id: madde.ledger_id, ...sec(madde, PLAN_ALANLARI)})),
      user_items: belge.user_items.map((madde) => sec(madde, KULLANICI_ALANLARI)),
    };
  }

  const eylemler = oge("div", null, "eylemler karar-eylemleri");
  eylemler.append(kaydetTus, devamTus);
  if (bitirTus) eylemler.append(bitirTus);
  kartlariGoster(kararlar);
  alanlar.append(kartlar, kullaniciBaslik, kullaniciKartlari, ekleTus, eylemler);
  form.append(oge("h2", yazi("karar_kapisi")), alanlar, hataKutusu, durumKutusu);
  const gonder = onayliGonderim(form, alanlar, hataKutusu);
  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    const devam = olay.submitter === devamTus;
    durumKutusu.textContent = "";
    gonder(gidenBelge(), async (body) => {
      const yanit = await kaydet(body);
      kullaniciKartlari.replaceChildren();
      kartlariGoster(yanit.kararlar);
      durumKutusu.textContent = yazi("kaydedildi");
      if (devam) await iseBasla("devam");
    });
  });
  return form;
}

async function eylemCalistir(alanlar, hataKutusu, eylem) {
  if (alanlar.disabled) return;
  alanlar.disabled = true;
  hataKutusu.textContent = "";
  try {
    await eylem();
  } catch (hata) {
    hataKutusu.textContent = hata.message;
  } finally {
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
  panel.append(mesaj, oge("p", yazi("veri_onay_soru")), etiket);
  form.append(panel);
  let bekleyenOnay;

  function onayiKaldir() {
    panel.hidden = true;
    onay.checked = false;
    bekleyenOnay = null;
  }

  async function gonder(body, eylem) {
    if (alanlar.disabled) return;
    onayiKaldir();
    await eylemCalistir(alanlar, hataKutusu, async () => {
      try {
        await eylem(body);
      } catch (hata) {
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
        bekleyenOnay = () => gonder({...body, onay: true}, eylem);
        mesaj.textContent = aciklama;
        panel.hidden = false;
      }
    });
    if (!panel.hidden) onay.focus();
  }

  onayiKaldir();
  alanlar.addEventListener("input", onayiKaldir);
  alanlar.addEventListener("click", (olay) => {
    if (olay.target.closest("button")) onayiKaldir();
  });
  onay.addEventListener("change", () => {
    if (onay.checked) bekleyenOnay?.();
  });
  return gonder;
}

function isiIzle(kutu, ilkIs, signal, bitince) {
  const durum = bildirim("status");
  const hataKutusu = bildirim();
  const gunluk = oge("pre", null, "gunluk");
  gunluk.tabIndex = 0;
  gunluk.setAttribute("aria-label", yazi("is_gunlugu"));
  kutu.replaceChildren(oge("h2", yazi("is_gunlugu")), durum, gunluk, hataKutusu);
  kutu.hidden = false;
  let zamanlayici;
  signal.addEventListener("abort", () => clearTimeout(zamanlayici), {once: true});

  function goster(is) {
    const etiket = yazi(is.durum === "hata" ? "is_hata" : is.durum);
    const kod = is.cikis_kodu == null ? "" : " · " + yazi("cikis_kodu") + " " + is.cikis_kodu;
    if (durum.textContent !== etiket + kod) durum.textContent = etiket + kod;
    const satirlar = (is.satirlar ?? []).join("\n");
    if (gunluk.textContent !== satirlar) {
      const sonda = gunluk.scrollHeight - gunluk.scrollTop - gunluk.clientHeight < 24;
      gunluk.textContent = satirlar;
      if (sonda) gunluk.scrollTop = gunluk.scrollHeight;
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
  alanlar.append(alan("olcut", olcut), baslat);
  form.append(alanlar, hataKutusu);
  const gonder = onayliGonderim(form, alanlar, hataKutusu);
  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    gonder({olcut: olcut.value, onay: false}, (body) => iseBasla("baslat", body));
  });
  return form;
}

const DURUM_EYLEMLERI = {
  karar_bekliyor: [["aciklarla_bitir", "bitir"]],
  yazar_bilgisi: [["aciklarla_bitir", "bitir"]],
  brief_bekliyor: [["brief_turu_ac", "devam", {brief_round: true}], ["bitir", "bitir"]],
  kisaltma: [["devam_et", "devam"], ["bitir", "bitir"]],
  son_kabul: [["son_kabul_ver", "bitir"], ["dogrulama", "devam", {verify_round: true}]],
};

async function calismaSayfasi(ad, signal) {
  const api = "/api/calisma/" + encodeURIComponent(ad);
  const bolum = oge("div");
  const bas = oge("header", null, "calisma-basligi");
  const isKutusu = oge("section", null, "panel is-kutusu");
  isKutusu.hidden = true;
  const icerik = oge("div", null, "calisma-icerigi");
  const hataKutusu = bildirim();
  const yenileTus = dugme("tekrar_dene", () => yenile());
  yenileTus.hidden = true;
  bolum.append(bas, isKutusu, hataKutusu, yenileTus, icerik);

  let seciliSekme = "editor_md";
  let sonDurum;
  let izlenenIs;
  let yenileZamani;
  signal.addEventListener("abort", () => clearTimeout(yenileZamani), {once: true});
  function goster(veri, olcutler) {
    const meta = oge("div", null, "calisma-meta");
    meta.append(durumRozeti(veri.durum), oge("span", turBilgisi(veri)));
    bas.replaceChildren(oge("h1", veri.ad), meta, oge("p", veri.mesaj));

    async function iseBasla(eylem, body) {
      const yanit = await istek(api + "/" + eylem, {method: "POST", body});
      if (signal.aborted) return;
      goster({...veri, durum: "calisiyor", kararlar: null, mesaj: yazi("is_calisiyor")});
      izlenenIs = yanit.is.id;
      isiIzle(isKutusu, yanit.is, signal, yenile);
      isKutusu.querySelector(".gunluk").focus();
    }

    const govde = document.createDocumentFragment();
    if (veri.durum === "hazirlik") {
      govde.append(baslatmaFormu(olcutler, iseBasla));
    } else if (["kapida", "karar_bekliyor", "yazar_bilgisi"].includes(veri.durum) && veri.kararlar) {
      async function kaydet(body) {
        try {
          return await istek(api + "/kararlar", {method: "PUT", body});
        } catch (hata) {
          if (hata.durum === 409) throw new Error(yazi("eski_sekme") + "\n" + hata.message);
          throw hata;
        }
      }
      govde.append(kararFormu(veri.kararlar, veri.editor_md, kaydet, iseBasla, veri.durum !== "kapida"));
    } else if (Object.hasOwn(DURUM_EYLEMLERI, veri.durum)) {
      const alanlar = oge("fieldset", null, "eylemler");
      const hata = bildirim();
      const eylemler = DURUM_EYLEMLERI[veri.durum].map(([etiket, eylem, body], sira) =>
        dugme(etiket, () => eylemCalistir(alanlar, hata, () => iseBasla(eylem, body)), sira === 0 ? "birincil" : null));
      alanlar.append(...eylemler);
      govde.append(alanlar, hata);
    }
    if (veri.durum === "son_kabul" && sonDurum !== "son_kabul") seciliSekme = "son_kabul_md";
    sonDurum = veri.durum;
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
  const [{brief: sablon}, {olcutler}] = await Promise.all([
    istek("/api/sablon/brief", {signal}),
    istek("/api/olcutler", {signal}),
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
  const olustur = dugme("olustur", null, "birincil");
  olustur.type = "submit";
  const hataKutusu = bildirim();
  let okuyucu;

  dosya.addEventListener("change", () => {
    okuyucu?.abort();
    okuyucu = null;
    olustur.disabled = false;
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
    okuma.addEventListener("load", () => {
      if (okuyucu !== okuma || signal.aborted) return;
      metin.value = okuma.result;
      uzanti.value = secilenUzanti;
    });
    okuma.addEventListener("error", () => {
      if (okuyucu === okuma) hataKutusu.textContent = yazi("dosya_hatasi");
    });
    okuma.addEventListener("loadend", () => {
      if (okuyucu !== okuma) return;
      okuyucu = null;
      olustur.disabled = false;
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
  form.append(alanlar, hataKutusu);
  const gonder = onayliGonderim(form, alanlar, hataKutusu);
  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    if (okuyucu) return;
    const veri = {
      ad: ad.value, metin: metin.value, uzanti: uzanti.value,
      brief: brief.value, olcut: olcut.value, baslat: baslat.checked,
    };
    gonder(veri, async (body) => {
      const yanit = await istek("/api/calismalar", {method: "POST", body});
      if (!signal.aborted) location.hash = calismaYolu(yanit.ad);
    });
  });
  sayfa.append(oge("h1", yazi("yeni_calisma")), form);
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
  const modeller = new Map(adaptor?.modeller ?? []);
  if (!modeller.size) {
    metin.value = deger ?? "";
    metin.placeholder = yazi("cli_varsayilani");
    const kutu = ayarAlani("model", metin);
    if (adaptor?.onerilen?.model) {
      kutu.append(oge("small", yazi("onerilen") + ": " + adaptor.onerilen.model, "ikincil-metin"));
    }
    return {kutu, oku: () => metin.value || null};
  }

  const ozel = "*"; // Geçerli model adlarında yıldız bulunmaz.
  const secim = deger && !modeller.has(deger) ? ozel : deger ?? "";
  const giris = secici(["", ...modeller.keys(), ozel], secim, (v) => {
    if (!v) return yazi("cli_varsayilani");
    return v === ozel ? yazi("ozel_model") : modeller.get(v) || v;
  });
  const kutu = ayarAlani("model", giris);
  const ozelAlan = alan("ozel_model", metin);
  metin.value = secim === ozel ? deger : "";
  ozelAlan.hidden = secim !== ozel;
  giris.addEventListener("change", () => {
    ozelAlan.hidden = giris.value !== ozel;
    if (!ozelAlan.hidden) metin.focus();
  });
  kutu.append(ozelAlan);
  return {kutu, oku: () => (giris.value === ozel ? metin.value : giris.value) || null};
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
    ayrinti.append(model.kutu, ayarAlani("effort", efor));
    if (bilgi?.veri_notu) ayrinti.append(oge("small", bilgi.veri_notu, "ikincil-metin tam-genislik"));
  }

  adaptor.addEventListener("change", () => goster(null));
  goster(rol);
  return {kutu, oku: () => adaptor.value ? {
    adapter: adaptor.value, model: model.oku(), effort: efor.value || null,
  } : null};
}

function ayarBolumu(anahtar) {
  const bolum = oge("section", null, "panel");
  bolum.dataset.ayarAlani = anahtar;
  bolum.append(oge("h2", yazi(anahtar)));
  return bolum;
}

function ayarFormu({ayarlar, adaptorler}, signal, kaydet, bildirimiTemizle) {
  const form = oge("form");
  form.noValidate = true; // Doğrulama mesajları API'den ilgili alanla birlikte gelir.
  const denetimler = oge("fieldset");
  const duzen = oge("div", null, "ayar-duzeni");
  const hataKutusu = bildirim();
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
    hataKutusu.textContent = "";
    alanHatasi.remove();
    hataliKontrol?.removeAttribute("aria-invalid");
    hataliKontrol?.removeAttribute("aria-describedby");
    hataliKontrol = null;
  }

  function degisti() {
    hatayiTemizle();
    bildirimiTemizle();
  }

  const ekle = dugme("hakem_ekle", () => {
    const adapter = kurulu[0]?.ad ?? "";
    const taban = adapter ? "hakem-" + adapter : "hakem";
    const kimlikler = new Set(hakemler.map((hakem) => hakem.oku().id));
    let id = taban;
    for (let sira = 2; kimlikler.has(id); sira++) id = taban + "-" + sira;
    hakemEkle({id, adapter, enabled: true}).focus();
    degisti();
  });

  function hakemEkle(hakem) {
    const kart = oge("fieldset", null, "ayar-hakemi");
    kart.setAttribute("aria-label", yazi("reviewer"));
    const ust = oge("div", null, "ayar-alanlari");
    const kimlik = oge("input");
    kimlik.value = hakem.id ?? "";
    const etkin = oge("input");
    etkin.type = "checkbox";
    etkin.checked = hakem.enabled;
    const rol = ayarRolu(hakem, katalog, kurulu);
    const kayit = {oku: () => ({
      id: kimlik.value, enabled: etkin.checked,
      ...(rol.oku() ?? BOS_AYAR_ROLU),
    })};
    const sil = dugme("hakem_sil", () => {
      hakemler.splice(hakemler.indexOf(kayit), 1);
      kart.remove();
      degisti();
      ekle.focus();
    });
    const eylemler = oge("div", null, "eylemler");
    eylemler.append(ayarAlani("enabled", etkin), sil);
    ust.append(ayarAlani("id", kimlik), eylemler);
    kart.append(ust, rol.kutu);
    hakemListesi.append(kart);
    hakemler.push(kayit);
    return kimlik;
  }

  ayarlar.reviewers.forEach(hakemEkle);
  hakemBolumu.append(hakemListesi, ekle);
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
    ["max_rounds"], ["min_reviewers"], ["gate", ["manual", "auto"]],
    ["report_language", ["tr", "en"]], ["ui_language", ["tr", "en", "auto"]],
  ]) {
    const giris = secenekler ? secici(secenekler, ayarlar[anahtar], yazi) : oge("input");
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
      if (bilgi.kurulum) satir.append(oge("p", bilgi.kurulum));
      if (bilgi.veri_notu) satir.append(oge("small", bilgi.veri_notu, "ikincil-metin"));
      liste.append(satir);
    }
    bolum.append(liste);
    duzen.append(bolum);
  }

  function hatayiGoster(hata) {
    if (hata.durum !== 422 || typeof hata.alan !== "string") {
      hataKutusu.textContent = hata.message;
      return;
    }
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
    if (hedef === form) {
      hataKutusu.textContent = hata.message;
      return;
    }
    if (hedef.classList.contains("ayar-alani")) {
      hataliKontrol = hedef.querySelector("label:not([hidden]) input") ?? hedef.querySelector("select");
      hataliKontrol.setAttribute("aria-invalid", "true");
      hataliKontrol.setAttribute("aria-describedby", alanHatasi.id);
    }
    alanHatasi.textContent = hata.message;
    hedef.append(alanHatasi);
    (hataliKontrol ?? alanHatasi).focus();
  }

  const tus = dugme("kaydet", null, "birincil");
  tus.type = "submit";
  const eylemler = oge("div", null, "eylemler");
  eylemler.append(tus);
  duzen.append(eylemler);
  denetimler.append(duzen);
  form.append(denetimler, hataKutusu);
  form.addEventListener("input", degisti);
  form.addEventListener("submit", async (olay) => {
    olay.preventDefault();
    if (denetimler.disabled || signal.aborted) return;
    degisti();
    const holdout = roller.holdout.oku();
    const sonSinavAcik = sonSinavDurumu.value === "on";
    const body = {
      reviewers: hakemler.map((hakem) => hakem.oku()),
      editor: roller.editor.oku(), reviser: roller.reviser.oku(),
      holdout: holdout || sonSinavAcik ? {...(holdout ?? BOS_AYAR_ROLU), enabled: sonSinavAcik} : null,
    };
    for (const [anahtar, giris] of Object.entries(genelDegerler)) {
      body[anahtar] = giris.type === "number" ? giris.valueAsNumber : giris.value;
    }
    denetimler.disabled = true;
    let hata;
    try {
      await kaydet(body);
    } catch (sorun) {
      hata = sorun;
    } finally {
      denetimler.disabled = false;
    }
    if (hata && !signal.aborted) hatayiGoster(hata);
  });
  return form;
}

async function ayarlarSayfasi(signal) {
  const veri = await istek("/api/ayarlar", {signal});
  const sayfa = oge("div");
  const icerik = oge("div");
  const durumKutusu = bildirim("status");
  sayfa.append(icerik, durumKutusu);

  function goster(guncel) {
    const baslik = oge("h1", yazi("ayarlar"));
    const form = ayarFormu(guncel, signal, async (ayarlar) => {
      const yanit = await istek("/api/ayarlar", {method: "PUT", body: {ayarlar}});
      if (signal.aborted) return;
      if (yanit.ayarlar.ui_language !== guncel.ayarlar.ui_language) {
        // Etkin dili, otomatik seçim ve ortam değişkeni de hesaba katılarak sunucu belirler.
        const durum = await istek("/api/durum", {signal}).catch(() => null);
        if (signal.aborted) return;
        if (durum) arayuzDiliniGoster(durum.dil, "#/ayarlar");
      }
      const yeniForm = goster(yanit);
      durumKutusu.textContent = yazi("ayarlar_kaydedildi");
      yeniForm.querySelector("button[type=submit]").focus();
    }, () => { durumKutusu.textContent = ""; });
    icerik.replaceChildren(baslik);
    if (guncel.yol) icerik.append(oge("p", guncel.yol, "ikincil-metin ayar-yolu"));
    icerik.append(form);
    return form;
  }

  goster(veri);
  return sayfa;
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
  const yeni = belirtecParcasi && new URLSearchParams(parca.slice(1)).get("t");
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
    if (belirtecParcasi) history.replaceState(null, "", location.pathname + location.search);
  }
}

function arayuzDiliniGoster(etkinDil, yol) {
  dil = etkinDil === "en" ? "en" : "tr";
  document.documentElement.lang = dil;
  for (const [dugum, anahtar, hedef] of [
    [anaBaglanti, "calismalar", "#/"], [ayarlarBaglantisi, "ayarlar", "#/ayarlar"],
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
  kok.replaceChildren(oge("p", yazi("yukleniyor"), "bos"));
  try {
    belirteciAl();
    if (!belirtec) {
      kok.replaceChildren(oge("p", yazi("belirtec_yok"), "uyari"));
      return;
    }
    const yol = location.hash || "#/";
    const durum = await istek("/api/durum", {signal});
    if (signal.aborted) return;
    arayuzDiliniGoster(durum.dil, yol);
    const ad = calismaAdi(yol);
    let sayfa;
    if (yol === "#/") sayfa = await listeSayfasi(signal, durum.rol_tanimli);
    else if (yol === "#/ayarlar") sayfa = await ayarlarSayfasi(signal);
    else if (yol === "#/yeni") sayfa = await yeniSayfasi(signal);
    else if (ad) sayfa = await calismaSayfasi(ad, signal);
    else sayfa = oge("h1", yazi("bulunamadi"));
    if (!signal.aborted) kok.replaceChildren(sayfa);
  } catch (hata) {
    if (signal.aborted) return;
    const sorun = bildirim();
    sorun.textContent = hata.message;
    kok.replaceChildren(sorun, dugme("tekrar_dene", sayfayiAc));
  } finally {
    if (!signal.aborted) {
      kok.setAttribute("aria-busy", "false");
      kok.focus();
    }
  }
}

window.addEventListener("hashchange", sayfayiAc);
sayfayiAc();
