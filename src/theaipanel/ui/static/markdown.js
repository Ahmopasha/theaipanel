import { oge, yazi } from "./dom.js";

// Markdown ve model çıktıları yalnızca metin düğümlerine yazılır.
export const SATIR_ICI = /\\([\\`*_\[\]|])|!?\[[^\]\n]*\]\([^\n]*?\)|(`+)([^\n]*?)\2|\*\*(.+?)\*\*|__(.+?)__|\*([^*]+)\*|(?:^|(?<=\W))_([^_]+)_(?!\w)/g;
export const BASLIK = /^ {0,3}(#{1,6})\s+(.*)$/;
export const CIT = /^ {0,3}(`{3,}|~{3,}).*$/;
export const LISTE = /^(\s*)([-+*]|\d+\.)\s+(.*)$/;
export const ALINTI = /^ {0,3}>[ \t]?(.*)$/;
export const AYRAC = /^ {0,3}(?:-{3,}|\*{3,}|_{3,})\s*$/;

export function satirIci(hedef, metin) {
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

// Karar kartı gibi düz metin alanlarında yalnızca satır içi kod (`...`) biçimlenir: yıldız, alt çizgi ve köşeli
// parantez olduğu gibi kalır (model çıktısındaki `rm -rf /mnt/yedek/*` gibi ifadeler vurgu sanılmasın). Kod,
// metin olarak (textContent) yeni bir <code> öğesine yazılır; HTML olarak yorumlanmaz.
const SATIR_ICI_KOD = /(`+)([^\n]*?[^`\n])\1(?!`)/g;

export function kodluMetin(hedef, metin) {
  metin = String(metin ?? "");
  let son = 0;
  for (const eslesme of metin.matchAll(SATIR_ICI_KOD)) {
    if (eslesme.index > son) hedef.append(metin.slice(son, eslesme.index));
    hedef.append(oge("code", eslesme[2].trim() || eslesme[2]));
    son = eslesme.index + eslesme[0].length;
  }
  if (son < metin.length) hedef.append(metin.slice(son));
  return hedef;
}

export function hucreler(satir) {
  return satir.trim().replace(/^\||(?<!\\)\|$/g, "").split(/(?<!\\)\|/).map((hucre) => hucre.trim());
}

export function tabloBaslangici(satir, ayrac) {
  if (!satir.includes("|") || !ayrac) return false;
  const sutunlar = hucreler(ayrac);
  return hucreler(satir).length === sutunlar.length && sutunlar.every((hucre) => /^:?-{3,}:?$/.test(hucre));
}

export function tablo(satirlar, i, hedef) {
  const kutu = oge("div", null, "tablo-kutusu");
  kutu.tabIndex = 0;                        // yana kayan tablo klavyeyle de kaydırılabilsin
  kutu.setAttribute("role", "region");
  kutu.setAttribute("aria-label", yazi("tablo"));
  const tablo = oge("table");
  const bas = oge("thead");
  const govde = oge("tbody");
  const basliklar = hucreler(satirlar[i]);
  function satir(hucreDizisi, baslik) {
    const tr = oge("tr");
    for (const metin of hucreDizisi) {
      const hucre = satirIci(oge(baslik ? "th" : "td"), metin);
      if (baslik) hucre.scope = "col";
      // Boşluksuz hücre (hakem-1, sahte-editor): tireden de bölünmez, tablo yana kayar.
      else if (!/\s/.test(metin)) hucre.className = "tek-parca";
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

export function listeOku(satirlar, i, hedef) {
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

export function kodBlogu(satirlar) {
  const pre = oge("pre");
  pre.append(oge("code", satirlar.join("\n")));
  return pre;
}

// Fark (```diff): eklenen ve silinen satırlar renkli zeminde, başında + / - işaretiyle (renk tek başına anlam
// taşımaz). Dosya ve konum satırları soluk. Uzun satırlar kaydırma yerine alt satıra kayar.
export function farkSinifi(satir) {
  if (satir.startsWith("+++") || satir.startsWith("---")) return "fark-dosya";
  if (satir.startsWith("@@")) return "fark-konum";
  if (satir.startsWith("\\")) return "fark-konum";      // "\ Dosyanın sonunda satır sonu yok" notu
  if (satir.startsWith("+")) return "fark-ekle";
  if (satir.startsWith("-")) return "fark-sil";
  return "fark-ayni";
}

export function farkGorunumu(satirlar) {
  const pre = oge("pre", null, "fark");
  const kod = oge("code");
  for (const satir of satirlar) kod.append(oge("span", satir || " ", farkSinifi(satir)));
  pre.append(kod);
  return pre;
}

export function markdown(metin) {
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
      const dil = satir.trim().slice(cit[1].length).trim().split(/\s+/)[0].toLowerCase();
      govde.append(dil === "diff" ? farkGorunumu(kod) : kodBlogu(kod));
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
