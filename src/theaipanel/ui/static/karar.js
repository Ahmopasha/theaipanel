// Karar adımı: karar kartları ve karar formu.
import { T } from "./metinler.js";
import { bildirim, dil, dugme, oge, yazi } from "./dom.js";
import { BASLIK, kodluMetin } from "./markdown.js";
import { metinSecici } from "./secim.js";
import { kirliTaslaklar, taslakOku, taslakSil, taslakYaz } from "./temel.js";
import { alan, eylemCalistir, metinDoldur, metinSatiri, onayPenceresi, onayliGonderim, onemler, secici } from "./ortak.js";

export const PLAN_ALANLARI = ["decision", "action", "location", "severity", "note", "author_input", "duplicate_of"];
export const KULLANICI_ALANLARI = ["action", "location", "title", "severity", "note"];

// Madde kimliği: bütün ajan araçlarında ve bu sayfada aynı biçim. Plan maddesi "P-01 · I-003" (bu turun plan
// numarası ve kalıcı kayıt numarası), soru maddesi "I-081". Aratınca bulunsun diye kartın üstünde düz metin.
export function maddeKimligi(madde) {
  return [madde.id, madde.ledger_id].filter(Boolean).join(" · ");
}

// Bir maddenin metninde adı geçen başka maddeler ("I-004" ya da bu turun "P-02" numarası).
const KIMLIK_DESENI = /\b(?:I-\d{3,}|P-\d{2,})\b/g;

export function ilgiliKimlikler(madde) {
  const kendi = new Set([madde.id, madde.ledger_id].filter(Boolean));
  const bulunan = new Set();
  for (const alan of ["title", "action", "rationale", "author_question", "note"]) {
    for (const kimlik of String(madde[alan] ?? "").match(KIMLIK_DESENI) ?? []) {
      if (!kendi.has(kimlik)) bulunan.add(kimlik);
    }
  }
  return [...bulunan];
}

// Başka bir kartın şu anki durumu (sözlük anahtarı): bağlantı satırında gösterilir.
export function maddeDurumu(madde) {
  if (String(madde.duplicate_of ?? "").trim()) return "ilgili_tekrar";
  if (madde.decision === "ret") return "ilgili_ret";
  if (madde.author_question && !String(madde.author_input ?? "").trim()) return "ilgili_yanit_bekliyor";
  if (madde.decision === "kabul") return "ilgili_kabul";
  return "ilgili_karar_yok";
}

export function maddeyeGit(kart) {
  if (!kart) return;
  kart.scrollIntoView?.({block: "center"});
  kart.focus({preventScroll: true});
}

// digerleri: bu karar adımındaki bütün maddeler (kimlik → {madde, kart}); kartlar arası bağlantılar için.
// metin: turun metni; kullanıcının kendi maddesinde yer bu metinden seçilebilir.
export function kararKarti(madde, kaldir, digerleri, metin) {
  const kart = oge("article", null, "madde");
  kart.tabIndex = -1;                       // kısayollar ve kartlar arası bağlantılar karta odaklanır
  const kimlik = maddeKimligi(madde);
  if (kimlik) kart.id = "madde-" + (madde.ledger_id || madde.id);
  const bas = oge("header", null, "madde-ustu");
  // Başlık, gerekçe ve soru model çıktısıdır: düz metin olarak yazılır, yalnızca `...` satır içi kod olur.
  const baslik = kodluMetin(oge("h4"), madde.title || kimlik || yazi("madde"));
  const rozet = oge("span", null, "rozet");
  if (kimlik) bas.append(oge("span", kimlik, "madde-kimligi"));
  bas.append(baslik, rozet);
  // Kaç hakemin bulduğu bir güven ipucudur, eleme ölçütü değil: tek hakemin bulduğu madde de aynı kartta gösterilir.
  if (madde.bulan) bas.append(oge("span", metinDoldur("bulan_hakem", madde.bulan), "bulan-hakem"));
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

  // Sade görünüm: yapılacak iş ve kabul/ret. Yer, önem, not ve tekrar bağı "Gelişmiş" bölümünde. Kullanıcının
  // kendi maddesinde yer de sade görünümdedir: düzeltici nereye bakacağını yalnızca oradan öğrenir.
  const alanlar = oge("div", null, "madde-alanlari");
  const gelismis = oge("details", null, "gelismis");
  gelismis.append(oge("summary", yazi(kaldir ? "gelismis_kendi" : "gelismis")));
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
  if (kaldir) {
    const yer = metinGirisi("location", false, "tam-genislik");
    if (metin) alanlar.append(metinSecici(metin, (secilen) => {
      madde.location = yer.value = secilen;
      yer.focus();
    }));
  } else metinGirisi("location", false, null, undefined, gelismisAlanlar);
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

  // Bu maddenin metni başka bir maddeden söz ediyorsa: o kartın numarası, başlığı ve şu anki durumu.
  // Satıra tıklayınca ilgili karta gidilir (bir kararın yanıtı başka bir kartta bekliyor olabilir).
  const ilgili = oge("p", null, "ilgili-maddeler");
  ilgili.hidden = true;
  kart.append(ilgili);
  kart.ilgiliGuncelle = () => {
    const satirlar = [];
    const gorulen = new Set();
    for (const kimlikAdi of ilgiliKimlikler(madde)) {
      const diger = digerleri?.get(kimlikAdi);
      if (!diger || diger.madde === madde || gorulen.has(diger.madde)) continue;
      gorulen.add(diger.madde);
      const tus = oge("button", [maddeKimligi(diger.madde), diger.madde.title, yazi(maddeDurumu(diger.madde))]
        .filter(Boolean).join(" · "), "baglanti-dugme ilgili-madde");
      tus.type = "button";
      tus.addEventListener("click", () => maddeyeGit(diger.kart));
      satirlar.push(tus);
    }
    ilgili.hidden = !satirlar.length;
    ilgili.replaceChildren(...(satirlar.length ? [oge("span", yazi("ilgili_maddeler"), "ilgili-baslik"), ...satirlar] : []));
  };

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
  kart.madde = madde;
  return kart;
}

// Klavye kısayolları (karar adımı): j/k kartlar arasında gezer, a kabul eder, r reddeder.
// Dönüş: yapılan iş ({kart, eylem: "git" | "karar"}) ya da null.
export function kisayolUygula(tus, kartlar, etkin) {
  if (!kartlar.length) return null;
  const sira = kartlar.indexOf(etkin);
  if (tus === "j" || tus === "k") {
    const hedef = sira < 0 ? 0 : Math.min(Math.max(sira + (tus === "j" ? 1 : -1), 0), kartlar.length - 1);
    return {kart: kartlar[hedef], eylem: "git"};
  }
  if ((tus === "a" || tus === "r") && etkin?.kararVer) {
    etkin.kararVer(tus === "a" ? "kabul" : "ret");
    return {kart: etkin, eylem: "karar"};
  }
  return null;
}

let kisayolFormu = null;       // sayfadaki karar formu (en son çizilen)
let kisayolKarti = null;       // kısayolla en son gidilen kart

export function kisayolYardimi() {
  return onayPenceresi(yazi("kisayol_listesi"), [["tamam", "birincil"]], yazi("kisayollar"));
}

// Yazı alanında yazarken ya da bir pencere açıkken kısayollar çalışmaz; Ctrl/Cmd/Alt ile basılanlar tarayıcınındır.
function kisayolDinle(olay) {
  if (olay.defaultPrevented || olay.ctrlKey || olay.metaKey || olay.altKey) return;
  const hedef = olay.target;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(hedef?.tagName) || hedef?.isContentEditable) return;
  if (document.querySelector(".pencere-arkasi")) return;
  const form = kisayolFormu;
  if (!form?.isConnected) return;
  if (olay.key === "?") {
    olay.preventDefault();
    kisayolYardimi();
    return;
  }
  if (form.kartlarKapali()) return;
  const kartlar = form.kartDizisi().filter((kart) => kart.isConnected);
  const odakta = document.activeElement?.closest?.(".madde");
  const etkin = kartlar.includes(odakta) ? odakta : (kartlar.includes(kisayolKarti) ? kisayolKarti : null);
  const sonuc = kisayolUygula(olay.key, kartlar, etkin);
  if (!sonuc) return;
  olay.preventDefault();
  kisayolKarti = sonuc.kart;
  if (sonuc.eylem === "git") maddeyeGit(sonuc.kart);
  else form.kararDegisti();
}
document.addEventListener("keydown", kisayolDinle);

export function raporGerekceleri(metin) {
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

export function kullaniciMaddesiIzi(madde) {
  return JSON.stringify(KULLANICI_ALANLARI.map((alan) => String(madde?.[alan] ?? "").trim()));
}

// Güncel kayıt (belge) ile tarayıcıdaki kaydedilmemiş taslak arasındaki farklar, okunur satırlar olarak.
// Yalnızca taslağın gerçekten taşıdığı alanlar karşılaştırılır; taslakta seçilmemiş karar fark sayılmaz.
export function taslakFarklari(belge, taslak) {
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
export function kullaniciMaddesiEtiketi(madde, karsi) {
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
export function kullaniciMaddeleriniBirlestir(guncel, taslaktaki) {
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

export function kararFormu(kararlar, rapor, kaydet, iseBasla, aciklarlaBitir, taslakAdi, metin) {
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
  let digerleri = new Map();      // kimlik (P-01 ya da I-003) → {madde, kart}
  let kartDizisi = [];            // sayfadaki sırayla bütün kartlar (plan, sorular, kendi maddeleri)
  const ilgilileriGuncelle = () => { for (const kart of kartDizisi) kart.ilgiliGuncelle(); };
  // taslak: tarayıcıda saklanan kaydedilmemiş seçimler. ustune: taslak eski bir kayıttan türediyse (çakışma) ve
  // kullanıcı "seçimlerimi uygula" dediyse true; o zaman güncel kayıttaki kendi maddeleri silinmez, taslaktakiler eklenir.
  function kartlariGoster(veri, taslak, ustune = false) {
    topluGuncelle = () => {};
    // Editörün önerisi kendiliğinden uygulanmaz: kullanıcının henüz seçmediği plan maddeleri seçimsiz gelir.
    const bekleyen = new Set(veri.onay_bekleyen ?? []);
    const {toplam = 0, maddeler: bulanlar = {}} = veri.bulan_hakemler ?? {};
    const bulan = (madde) => (toplam > 1 && bulanlar[madde.ledger_id] ? {bulan: {n: bulanlar[madde.ledger_id], toplam}} : {});
    belge = {
      round: veri.round,
      sha256: veri.sha256,          // sayfanın gördüğü sürüm: eski sekme yenisinin kaydını ezemez
      plan: (veri.plan ?? []).map((madde) => {
        const yeni = {...madde, ...bulan(madde), rationale: madde.rationale ?? gerekceler.get(madde.id)};
        if (bekleyen.has(String(madde.id)) && !madde.duplicate_of) {
          yeni.oneri = madde.decision === "ret" ? "ret" : "kabul";
          yeni.decision = null;
        }
        return yeni;
      }),
      ask: (veri.ask ?? []).map((madde) => ({...madde, ...bulan(madde)})),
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
    digerleri = new Map();
    kartDizisi = [];
    if (!belge.plan.length && !belge.ask.length) kartlar.append(oge("p", yazi("madde_yok"), "bos"));
    else kartlar.append(oge("p", yazi("kimlik_aciklamasi"), "bolum-aciklamasi"), oge("p", yazi("kisayol_ipucu"), "bolum-aciklamasi kisayol-ipucu"));
    for (const grup of ["plan", "ask"]) {
      if (!belge[grup].length) continue;
      const bolum = oge("section");
      bolum.append(oge("h3", yazi(grup)), oge("p", yazi(grup === "plan" ? "plan_aciklamasi" : "ask_aciklamasi"), "bolum-aciklamasi"));
      const kartListesi = belge[grup].map((madde) => {
        const kart = kararKarti(madde, undefined, digerleri);
        for (const kimlik of [madde.id, madde.ledger_id]) if (kimlik) digerleri.set(kimlik, {madde, kart});
        return kart;
      });
      kartDizisi.push(...kartListesi);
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
      // Maddeler önem sırasındadır. Küçükler sonda toplanıyorsa araya ayraç girer: önemliler bitince toplu karar yeter.
      const ilkKucuk = belge[grup].findIndex((madde) => madde.severity === "minor");
      if (grup === "plan" && ilkKucuk > 0 && belge[grup].slice(ilkKucuk).every((madde) => madde.severity === "minor")) {
        const ayrac = oge("p", metinDoldur("kucuk_maddeler", {n: belge[grup].length - ilkKucuk}), "kucuk-maddeler");
        bolum.append(...kartListesi.slice(0, ilkKucuk), ayrac, ...kartListesi.slice(ilkKucuk));
      } else bolum.append(...kartListesi);
      kartlar.append(bolum);
    }
    for (const madde of belge.user_items) kartEkle(madde);
    ilgilileriGuncelle();
    sayaciGuncelle();
  }

  const kullaniciKartlari = oge("div", null, "kullanici-kartlari");
  const kullaniciBaslik = oge("h3", yazi("user_items"));
  const ekleTus = dugme("madde_ekle", () => maddeEkle());
  function maddeEkle(yer) {
    const madde = {action: "", severity: "minor", ...(yer ? {location: yer} : {})};
    belge.user_items.push(madde);
    kartEkle(madde).querySelector("[name=action]").focus();
  }
  // Metin sekmesindeki seçimle eklenen madde. Form kapalıyken (taslak çakışması, kayıt sürerken) eklenmez.
  form.secimleEkle = (yer) => {
    if (alanlar.disabled) return false;
    maddeEkle(yer);
    kararDegisti();
    return true;
  };
  function kartEkle(madde) {
    const kart = kararKarti(madde, () => {
      belge.user_items.splice(belge.user_items.indexOf(madde), 1);
      kartDizisi.splice(kartDizisi.indexOf(kart), 1);
      kart.remove();
      ekleTus.focus();
    }, digerleri, metin);
    kartDizisi.push(kart);
    kart.ilgiliGuncelle();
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
  function kararDegisti() {
    topluGuncelle();
    sayaciGuncelle();
    ilgilileriGuncelle();
    taslakKaydet();
  }
  form.kararDegisti = kararDegisti;
  form.kartDizisi = () => kartDizisi;
  form.kartlarKapali = () => Boolean(alanlar.disabled);
  kisayolFormu = form;
  alanlar.addEventListener("input", kararDegisti);
  alanlar.addEventListener("click", (olay) => {
    if (olay.target.closest(".ilgili-madde")) return;       // bağlantı: karar değişmedi
    if (olay.target.closest(".madde button")) {
      kararDegisti();
    }
  });
  alanlar.append(kartlar, kullaniciBaslik, oge("p", yazi("user_items_aciklamasi"), "bolum-aciklamasi"), kullaniciKartlari,
    ekleTus, eylemler);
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
