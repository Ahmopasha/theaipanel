// Metinden seçme: kullanıcı, kendi maddesinin yerini metinde seçerek gösterir. Yer alanına giden parça metnin
// kaynağından alınır (ekrandaki biçimli hâlinden değil): alıntı, sunucunun alıntı denetiminde (quotes.py) metinde
// birebir bulunur. Yeri elle yazmak her zaman mümkündür.
import { bildirim, dugme, oge, yazi } from "./dom.js";
import { CIT, LISTE } from "./markdown.js";
import { alan, metinDoldur } from "./ortak.js";

const UZUN = 240;                 // bundan uzun seçimin yalnızca başı ve sonu yazılır
const UC = 100;
const HARF = /[\p{L}\p{N}]/u;

// Alıntı denetiminin (quotes.py) kuralları: metinden hangi işaretler atılır, hangi parçalar bölünmez. Kod çitinin
// içine dokunulmaz (çitin içinde vurguya benzeyen kod, ör. **x**, alıntı denetiminde yine de vurgu sayılır); kod
// parçası ve [YAZAR] notu yarım seçilirse alıntı tamamına genişler.
const PARAGRAF = "(?:(?!\\n\\s*\\n)[\\s\\S])+?";
const CIT_BLOGU = /^[ \t]*(```|~~~)[\s\S]*?(?:^[ \t]*\1[^\n]*$|$(?![\s\S]))/gm;
const BOLUNMEZ = [/\[YAZAR(?::[^\]]*)?\]/g, new RegExp("(`+)" + PARAGRAF + "\\1", "g")];
const ALINTI_BASI = /^[ \t]*>[ \t]?/gm;
const VURGU = [
  [2, new RegExp("(?<![\\p{L}\\p{N}_\\\\*])\\*\\*(?=\\S)" + PARAGRAF + "(?<=\\S)\\*\\*(?!\\*)", "gu")],
  [1, new RegExp("(?<![\\p{L}\\p{N}_\\\\*])\\*(?=[^\\s*])" + PARAGRAF + "(?<=[^\\s*])\\*(?![\\p{L}\\p{N}_*])", "gu")],
];

let sonIsaretler = {};
function isaretler(kaynak) {
  if (sonIsaretler.kaynak === kaynak) return sonIsaretler;
  const atilan = new Set();
  const bolunmez = [];
  const ort = (parca_) => "\ue000".repeat(parca_.length);            // yerler kaymasın diye aynı uzunlukta
  let metin = kaynak.replace(CIT_BLOGU, ort);
  for (const desen of BOLUNMEZ) {
    metin = metin.replace(desen, (parca_, ...ek) => {
      const yer = ek.find((deger) => typeof deger === "number");
      bolunmez.push([yer, yer + parca_.length]);
      return ort(parca_);
    });
  }
  for (const {0: isaret, index} of metin.matchAll(ALINTI_BASI)) {
    for (let i = 0; i < isaret.length; i++) atilan.add(index + i);
  }
  for (const [boy, desen] of VURGU) {
    metin = metin.replace(desen, (parca_, yer) => {
      for (let i = 0; i < boy; i++) atilan.add(yer + i).add(yer + parca_.length - 1 - i);
      return ort("*".repeat(boy)) + parca_.slice(boy, -boy) + ort("*".repeat(boy));
    });
  }
  sonIsaretler = {kaynak, atilan, bolunmez: bolunmez.sort((a, b) => a[0] - b[0])};
  return sonIsaretler;
}

// Metnin ekranda görünen harf ve rakamları, kaynaktaki yerleriyle. Ekranda ayrı çizilen liste numarası ve kod
// çitinin satırı atlanır (markdown.js ile aynı kurallar).
function harfler(kaynak) {
  let dizi = "";
  const yerler = [];
  const ekle = (metin, bas) => {
    for (let i = 0; i < metin.length;) {
      const harf = String.fromCodePoint(metin.codePointAt(i));
      if (HARF.test(harf)) {
        for (let j = 0; j < harf.length; j++) yerler.push(bas + i + j);
        dizi += harf;
      }
      i += harf.length;
    }
  };
  let bas = 0;
  let kapanis = null;
  for (const satir of kaynak.split("\n")) {
    const cit = satir.match(CIT);
    if (kapanis) {
      if (kapanis.test(satir)) kapanis = null;
      else ekle(satir, bas);
    } else if (cit) {
      kapanis = new RegExp("^ {0,3}" + cit[1][0] + "{" + cit[1].length + ",}\\s*$");
    } else {
      const liste = satir.match(LISTE);
      const atla = liste ? satir.length - liste[3].length : 0;
      ekle(satir.slice(atla), bas + atla);
    }
    bas += satir.length + 1;
  }
  return {dizi, yerler};
}

const yalnizHarfler = (metin) => [...metin].filter((harf) => HARF.test(harf)).join("");

// Ekrandaki seçimin kaynaktaki aralığı: [baş, son] ya da null. onceki: seçimden önce görünen metin; aynı parça
// metinde birden çok kez geçiyorsa hangisinin seçildiğini söyler.
export function secimAraligi(kaynak, secilen, onceki = "") {
  const aranan = yalnizHarfler(secilen);
  if (!aranan) return null;
  const {dizi, yerler} = harfler(kaynak);
  const beklenen = yalnizHarfler(onceki).length;
  let bulunan = -1;
  for (let i = dizi.indexOf(aranan); i >= 0; i = dizi.indexOf(aranan, i + 1)) {
    if (bulunan >= 0 && Math.abs(i - beklenen) >= Math.abs(bulunan - beklenen)) break;
    bulunan = i;
  }
  if (bulunan < 0) return null;
  let bas = yerler[bulunan];
  let son = yerler[bulunan + aranan.length - 1] + 1;
  // Seçimin iki ucundaki noktalama (tırnak, ayraç, nokta) kaynakta da hemen yanındaysa parçaya katılır.
  for (const isaret of [...secilen.match(/^[^\p{L}\p{N}]*/u)[0].trimStart()].reverse()) {
    if (!kaynak.slice(0, bas).endsWith(isaret)) break;
    bas -= isaret.length;
  }
  if (kaynak[bas - 1] === "\\" && !HARF.test(kaynak[bas])) bas--;    // kaçışlı işaret (\*) kaçışıyla birlikte
  for (const isaret of secilen.match(/[^\p{L}\p{N}]*$/u)[0].trimEnd()) {
    if (!kaynak.startsWith(isaret, son)) break;
    son += isaret.length;
  }
  return [bas, son];
}

// Kaynağın [bas, son) parçası, tek satırda ve alıntı denetiminden geçecek biçimde.
function parca(kaynak, bas, son) {
  const {atilan, bolunmez} = isaretler(kaynak);
  for (const [i, j] of bolunmez) {
    if (j <= bas || i >= son) continue;
    bas = Math.min(bas, i);
    son = Math.max(son, j);
  }
  let metin = "";
  for (let i = bas; i < son; i++) if (!atilan.has(i)) metin += kaynak[i];
  return metin.replace(/\s+/g, " ").trim();
}

// Yer alanına yazılacak metin: «alıntı». Uzun seçimde «başı» … «sonu». Boş seçimde "".
export function yerMetni(kaynak, bas, son) {
  const tam = parca(kaynak, bas, son);
  if (!HARF.test(tam)) return "";
  if (tam.length <= UZUN) return "«" + tam + "»";
  let basSonu = bas + UC;
  while (basSonu < son && !/\s/.test(kaynak[basSonu])) basSonu++;
  let sonBasi = son - UC;
  while (sonBasi > basSonu && !/\s/.test(kaynak[sonBasi - 1])) sonBasi--;
  return "«" + parca(kaynak, bas, basSonu) + "» … «" + parca(kaynak, sonBasi, son) + "»";
}

// Belgeler bölümündeki Metin sekmesi: seçim yapılınca panelin altında parçayı ve düğmeyi gösteren çubuk belirir.
// Son seçim saklanır: dokunmatik ekranda düğmeye dokunmak metindeki seçimi kaldırır. ekle(yer) → eklendi mi.
export function secimCubugu(kaynak, ekle) {
  const kutu = oge("div", null, "metinden-secme");
  const metin = oge("div");
  const cubuk = oge("div", null, "secim-cubugu");
  cubuk.hidden = true;
  const onizleme = oge("p", null, "secim-onizleme");
  onizleme.setAttribute("role", "status");
  let yer = "";
  const ekleTus = dugme("secimle_ekle", () => {
    secimiKaldir();                // önce: odak yeni maddeye geçtikten sonra kaldırılsa Safari'de imleç de giderdi
    if (!ekle(yer)) { onizleme.textContent = yazi("secim_form_kapali"); return; }
    cubuk.hidden = true;
  });
  const vazgecTus = dugme("vazgec", () => {
    secimiKaldir();
    cubuk.hidden = true;
  });
  const eylemler = oge("div", null, "eylemler");
  eylemler.append(ekleTus, vazgecTus);
  cubuk.append(onizleme, eylemler);
  kutu.append(oge("p", yazi("secim_aciklamasi"), "ikincil-metin"), metin, cubuk);

  const secimiKaldir = () => document.getSelection()?.removeAllRanges();
  let zaman;
  function oku() {
    if (!kutu.isConnected) { document.removeEventListener("selectionchange", bekle); return; }
    const secim = document.getSelection();
    if (!secim?.rangeCount || secim.isCollapsed) return;             // düğmeye dokunuş: son seçim kalır
    const aralik = secim.getRangeAt(0);
    if (!metin.contains(aralik.commonAncestorContainer)) return;
    const once = document.createRange();
    once.selectNodeContents(metin);
    once.setEnd(aralik.startContainer, aralik.startOffset);
    const yeri = secimAraligi(kaynak, aralik.toString(), once.toString());
    yer = yeri ? yerMetni(kaynak, ...yeri) : "";
    onizleme.textContent = yer ? metinDoldur("secim_onizleme", {yer}) : yazi("secim_bulunamadi");
    ekleTus.disabled = !yer;
    cubuk.hidden = false;
  }
  function bekle() {
    clearTimeout(zaman);
    zaman = setTimeout(oku, 150);
  }
  document.addEventListener("selectionchange", bekle);
  return {kutu, metin};
}

// Kendi maddesinin kartındaki seçici: metnin kaynağı bir metin alanında açılır; fareyle, parmakla ya da klavyeyle
// (ok tuşları ve Shift) seçilir. Alan değiştirilemez ama imleç görünür: salt okunur alanda tarayıcı imleci gizler.
export function metinSecici(kaynak, yaz) {
  const kutu = oge("div", null, "metin-secici tam-genislik");
  const govde = oge("div", null, "metin-secici-govdesi");
  govde.hidden = true;
  const acTus = dugme("metinden_sec", () => goster(govde.hidden));
  acTus.setAttribute("aria-expanded", "false");
  const giris = oge("textarea");
  giris.value = kaynak;
  giris.rows = 12;
  giris.spellcheck = false;
  giris.setAttribute("inputmode", "none");                           // dokununca ekran klavyesi açılmasın
  giris.setAttribute("aria-readonly", "true");
  giris.addEventListener("beforeinput", (olay) => olay.preventDefault());
  giris.addEventListener("input", (olay) => { olay.stopPropagation?.(); giris.value = kaynak; });
  const hata = bildirim();
  const yazTus = dugme("secileni_yaz", () => {
    const yer = yerMetni(giris.value, giris.selectionStart, giris.selectionEnd);
    hata.textContent = yer ? "" : yazi("secim_bos");
    if (!yer) { giris.focus(); return; }
    goster(false);
    yaz(yer);
  });
  function goster(acik) {
    govde.hidden = !acik;
    acTus.setAttribute("aria-expanded", String(acik));
    hata.textContent = "";
    if (acik) {
      giris.focus();
      giris.setSelectionRange?.(0, 0);
      giris.scrollTop = 0;
    } else acTus.focus();
  }
  const eylemler = oge("div", null, "eylemler");
  eylemler.append(yazTus, dugme("vazgec", () => goster(false)));
  govde.append(alan("secilecek_metin", giris), oge("p", yazi("secici_yardim"), "ikincil-metin"), hata, eylemler);
  kutu.append(acTus, govde);
  return kutu;
}
