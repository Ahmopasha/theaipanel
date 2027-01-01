---
name: The AI Panel
description: Yerel web arayüzü — çok modelli hakem panelinin karar masası / local UI of a multi-model reviewer panel
colors:
  zemin: "#f4f6f7"
  yuzey: "#ffffff"
  metin: "#182c34"
  soluk: "#4c626b"
  kenar: "#d1dade"
  vurgu: "#106662"
  vurgu-zemin: "#e0f2ef"
  dugme-metin: "#ffffff"
  uyari: "#624516"
  uyari-zemin: "#fff3da"
  hata: "#8e3036"
  hata-zemin: "#fbe8e9"
  koyu-zemin: "#131e23"
  koyu-yuzey: "#1b292f"
  koyu-metin: "#e4eef0"
  koyu-soluk: "#afc1c8"
  koyu-kenar: "#42565f"
  koyu-vurgu: "#8de0d5"
  koyu-vurgu-zemin: "#263f3e"
  koyu-dugme-metin: "#132828"
  koyu-uyari: "#ffdc98"
  koyu-uyari-zemin: "#3a3020"
  koyu-hata: "#ffb6bb"
  koyu-hata-zemin: "#442a2e"
  simge-zemin: "#164e63"
  simge-on: "#f4f7f6"
  simge-vurgu: "#f6bd60"
  kart-kabul: "#106662"
  kart-ret: "#8e3036"
  kart-elendi: "#93a5ad"
  kart-acik: "#d6962a"
  koyu-kart-zemin: "#1b292f"
  koyu-kart-kabul: "#4fb3a7"
  koyu-kart-ret: "#d9616c"
  koyu-kart-elendi: "#8a9ea6"
  koyu-kart-acik: "#e3a540"
typography:
  body:
    fontFamily: "'Inter Variable', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  page-title:
    fontFamily: "'Inter Variable', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "clamp(1.8rem, 4vw, 2.4rem)"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  section-title:
    fontFamily: "'Inter Variable', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1.35rem"
    fontWeight: 650
    lineHeight: 1.25
  sub-title:
    fontFamily: "'Inter Variable', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1.1rem"
    fontWeight: 650
    lineHeight: 1.25
  label:
    fontFamily: "'Inter Variable', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "0.875rem"
    fontWeight: 650
    lineHeight: 1.3
  mono:
    fontFamily: "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"
    fontSize: "0.875rem"
    lineHeight: 1.45
rounded:
  sm: "6px"
  md: "8px"
  lg: "12px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "40px"
components:
  button-primary:
    backgroundColor: "{colors.vurgu}"
    textColor: "{colors.dugme-metin}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  button-secondary:
    backgroundColor: "{colors.yuzey}"
    textColor: "{colors.metin}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  button-small:
    rounded: "{rounded.sm}"
    padding: "4px 12px"
  panel:
    backgroundColor: "{colors.yuzey}"
    rounded: "{rounded.lg}"
    padding: "24px"
  button-danger:
    backgroundColor: "{colors.hata}"
    textColor: "{colors.yuzey}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  button-danger-secondary:
    backgroundColor: "{colors.yuzey}"
    textColor: "{colors.hata}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  modal:
    backgroundColor: "{colors.yuzey}"
    rounded: "{rounded.lg}"
    padding: "24px"
    width: "min(32rem, 100%)"
  progress:
    backgroundColor: "{colors.kenar}"
    fillColor: "{colors.vurgu}"
    rounded: "{rounded.pill}"
    height: "10px"
  badge:
    rounded: "{rounded.pill}"
    padding: "2px 10px"
    typography: "{typography.label}"
---

# DESIGN.md — The AI Panel yerel arayüzü (sürüm 2)

Bu dosya arayüzün tasarım kurallarını tek yerde toplar; arayüzde çalışan her geliştirici (insan ya da yapay zekâ ajanı)
önce bunu okur. Sürüm 2 (0.9.x): dört sekmeli üst menü, açılır pencere, tehlike düğmeleri, Yerel modeller, son taslak
düzenleyici, Gelişmiş bölümü ve Kim ne yaptı kartı eklendi. Ardından: marka simgesi ve sekme simgesi, hap biçimli üst
menü, karar sayacı ve renkli fark görünümü. Ekran görüntüleri: `scripts/ekran_goruntusu.py`. Biçim: [DESIGN.md](https://github.com/google-labs-code/design.md) (üstteki belirteçler bağlayıcıdır,
metin nasıl uygulanacağını anlatır). Kod tarafındaki kaynak: `src/theaipanel/ui/static/style.css` (`:root` değişkenleri).

## Overview

Bir **karar masası**: kullanıcı uzun metin raporlarını okur, maddelere karar verir, işin ilerleyişini izler. Kişilik:
sakin, güvenilir, ağırbaşlı; bir laboratuvar defteri ya da iyi bir editör masası gibi. Gösteriş değil okunaklılık ve
güven. Yoğun bilgi rahat okunmalı; asıl renk **kararlara** (kabul/ret, durum rozetleri) ayrılır.

Sabit kısıtlar (tasarım bunların içinde yapılır): derleme adımı yok, dış CDN ve dış font yok (her dosya paketle gelir),
sıkı CSP (satır içi stil/betik yok), `innerHTML` yok. Arayüz yalnızca Türkçedir ve sade kelimelerle yazılır
(Türkçe metinler uzundur; düzen buna göre esner). Komut satırı ve ajan araçları iki dilli olabilir; web arayüzü değil.
Açık ve koyu tema sistem tercihini izler.

## Colors

- **zemin / yuzey:** sayfa arka planı ve paneller; paneller zeminden yalnızca hafif ayrılır.
- **metin / soluk:** gövde metni ve ikincil metin. Soluk metin de 4.5:1 kontrastı korur; renkli yüzeylerde griye değil
  o yüzeyin tonuna kayar.
- **vurgu (deniz yeşili):** birincil eylem, etkin sekme, bağlantı, odak halkası, metin seçimi; olumlu ya da biten
  durum (bitti rozeti, başarı bildirimi, kabul edilen kart), seçili seçenek, ilerlemenin dolu kısmı ve üzerine gelinen
  düğme ya da alanın kenarı. Bunların dışında hiçbir şey vurgu renginde olmaz; tehlike düğmesinin kenarı üzerine gelince
  `hata` olur.
- **uyari / hata:** yalnızca anlamı olan yerde (karar bekleyen durum, hata mesajı); dolgu olarak değil, rozet ve
  bildirim zemini olarak.
- Koyu tema ayrı bir palet değil aynı rollerin karşılığıdır (`koyu-*`).
- **simge-*:** marka simgesinin (üç hakem noktası ve amber editör çubuğu, `plugin/assets/icon.png`) renkleri. Yalnızca
  simgede kullanılır; arayüz rengi değildir.
- **kart-* / koyu-kart-*:** yalnızca Kim ne yaptı paylaşım kartının (SVG/PNG) çubukları. Kart arayüzün dışında
  (LinkedIn, sunum) görüneceği için CSS değişkeni okuyamaz; değerler `performans.py` içindeki `TEMALAR`'dadır ve bu
  tabloyla aynı tutulur. Açık ve koyu kart ayrı seçilmiştir (koyu kart zemini `koyu-yuzey`); renk körlüğü ayrımı ve
  zemine karşı kontrast denetlenmiştir. Renk tek başına anlam taşımaz: lejant, çubuk üstündeki sayı ve tablo vardır.

## Typography

Gövde yazısı Inter'dir ve paketle gelir (`ui/static/yazi/`, SIL Open Font License 1.1; 0.13.0). Arayüz her işletim
sisteminde ve ekran görüntülerinde aynı görünür; dışarıdan hiçbir şey yüklenmez. Dosya yüklenemezse sistem yazı tipi
kullanılır. İki dosya vardır (temel Latin ve Türkçe harfleri taşıyan genişletilmiş Latin), toplamı 135 KB'tır; eğik
yazı için ayrı dosya yoktur, tarayıcı eğer. Kod yazısı sistemin eş aralıklı yazısıdır. Kişilik yazıdan değil ölçek,
ağırlık ve boşluktan gelir. Başlık basamakları belirgin (sayfa başlığı > bölüm > etiket). Uzun
metin (raporlar, taslak) ve açıklama paragrafları 65–75 karakter satır genişliğinde okunur (`--okuma-genisligi`, 36rem;
`ch` birimi kullanılmaz: "0" genişliğidir, Inter'de satırı 90 karaktere çıkarır). Kod, model adları, dosya yolları ve iş günlüğü
`mono`; sayısal sütunlar `font-variant-numeric: tabular-nums`.

## Layout

En fazla 70rem genişlik, iki yanda en az 1.5rem boşluk. Bölümler arası boşluk (`xl`), bölüm içi gruplar arası (`lg`),
alan ile etiketi arası (`xs`–`sm`). Başlığın üstündeki boşluk altındakinden büyüktür. Dar ekranda (telefon) her şey tek
sütun; formlar iki sütundan teke iner, panel iç boşluğu 16px'e (`md`) düşer ve dokunulan her düğme ve alan en az 44px
yüksekliktedir. Düğmenin 14px, rozetin 10px yan boşluğu boşluk basamaklarının bilinçli iki istisnasıdır. Üst menü: marka solda, dört sekme yanında (Çalışmalar · Yeni çalışma · Yerel
modeller · Kim ne yaptı). Sekmeler alt çizgisiz, hap biçimindedir (`pill`); üzerine gelince zemin rengi, etkin sekme
(`aria-current`) vurgu zemininde, vurgu renginde ve kalın yazılır. Markanın solunda 28px simge durur; aynı simge
tarayıcı sekmesinin simgesidir (`ui/static/simge.svg`, `plugin/assets/icon.png` ile aynı çizim). Arşiv, Çöp kutusu ve Nasıl çalışır? sekme
değildir: Çalışmalar listesinin altındaki bağlantılardır. Ayarlar her çalışmanın kendi sayfasındadır.

Sayfa düzeni: başlık (h1) ve kısa açıklama, ardından yapışkan bildirim alanı (`.ust-bildirimler`), ardından bölümler.
Her bölüm bir `.panel`dir ve başlığı (h2) panelin ilk öğesidir; paneller arası boşluk `xl`. Liste satırları ızgara
kullanır ve **her liste kendi sütunlarını tanımlar** (Çalışmalar beş, Arşiv üç, Çöp kutusu dört, model listesi dört
sütun); bir listenin sütun düzeni başka bir listeye ödünç verilmez. Hücre genişliği içeriğe bağlıysa sütunları liste
tanımlar, satırlar `subgrid` ile alır: sütunlar satırdan satıra kaymaz. İsteğe bağlı bir hücre (ör. modeli kullanan roller)
boş olsa da yerinde durur ki sütunlar kaymasın. Boş liste çizilmez: yerine boş durum cümlesi gelir.

## Elevation & Depth

Derinlik tek yoldan: paneller ince bir kenar çizgisiyle ayrılır; gölge yalnızca açık temada ve çok hafif
(`0 1px 2px`). Kenar + geniş yumuşak gölge birlikte kullanılmaz. İç içe panel yok: panelin içindeki liste kendi
çerçevesini çizmez, satırlar yalnızca ince çizgiyle ayrılır (`.panel-listesi`). Panelin içinde çerçeveli olabilen tek
şey `md` köşeli karttır (karar kartı, hakem kartı); kartın içinde ikinci bir çerçeve olmaz.

Açılır pencere tek istisnadır, o da kurala uyar: açık temada kenarsız ve geniş yumuşak gölgeli
(`--pencere-golgesi`); koyu temada gölge görünmediği için gölgesiz ve ince kenarlı (`--pencere-kenari`). Arkasındaki
perde her iki temada da koyudur (`--perde`), sayfanın metin rengiyle yapılmaz.

## Shapes

Köşeler: düğme ve alan `sm`, kart/madde `md`, panel `lg`; rozetler `pill`. Bunların dışında yuvarlaklık yok.

## Components

- **Düğmeler:** birincil (vurgu dolgu) ekranda bir tane; ikincil kenarlı. Her düğme eylemini söyler ("Kaydet ve devam
  et", "Son kabulü ver"). Durumlar: hover, odak halkası (vurgu, 2px, kaydırmalı), devre dışı (soluk, imleç değişir),
  çalışırken metin değişir ("Kaydediliyor…"). Yazı rengi hep `metin`dir; düğme içinde durduğu soluk ya da vurgulu
  metnin rengini almaz. Liste satırlarındaki ve küçük seçimlerdeki düğmeler `button-small` boşluğunu kullanır.
- **Durum rozetleri:** her çalışma durumunun sabit rengi: karar adımında/karar bekliyor = uyarı; bitti = vurgu-zemin;
  hata = hata-zemin; diğerleri nötr (zemin rengi; `zemin` üstünde dururken `yuzey`).
- **Karar kartı:** başlık + önem rozeti üstte; yapılacak iş ve yer; kabul/ret iki durumlu düğme çifti (seçili olan
  `vurgu-zemin` üzerinde vurgu renginde yazı ve kenar; rette `hata-zemin` ve hata). Reddedilen kart soluklaşır, kabul edilen kartın kenarı vurgu tonuna döner (tek taraflı şerit yok).
- **Bildirim:** sayfanın üstünde, rolü `status`/`alert`; başarı vurgu-zemin, hata hata-zemin; kalıcı değil ama
  kendiliğinden kaybolmaz (kullanıcı okur).
- **İş günlüğü:** mono, koyu-yumuşak zemin, en yeni satır görünür kalacak şekilde kaydırılır.
- **Form alanları:** etiket üstte, yardım metni altta soluk; hata alanın altında hata renginde ve alana odaklanılır.
  Seçim kutusu (`select`) öteki alanlarla aynı köşe ve boydadır; ok işareti paletten çizilir.
- **Belge sekmeleri (`.sekmeler`):** panelin içinde, altı ince çizgili; `sm` köşeli. Etkin sekme vurgu zemininde, vurgu
  renginde yazı ve kenarla. Üst menünün hap biçimi burada kullanılmaz.
- **Tarayıcı yüzeyleri:** metin seçimi, imleç (`caret-color`), kaydırma çubuğu, odak halkası paletten gelir.
- **Tehlike düğmeleri:** geri alınamayan ya da veri silen eylemler. Listede ve sayfada ikincil biçim (`tehlike-ikincil`:
  kenarlı, hata renginde yazı); dolgu biçim (`tehlike`) yalnızca açılır penceredeki onay düğmesindedir. Düğme ne olacağını
  söyler ("Evet, kalıcı olarak sil"). Çalışan bir işi etkileyecekse kapalıdır ve nedeni `title`'da yazar.
- **Açılır pencere (`.pencere`):** yalnızca kullanıcıdan karar istenince (silme onayı, gönderim onayı, karar zamanı);
  tek istisna `?` ile açılan kısayol listesidir.
  Rolü `dialog`, `aria-modal`; odak pencerede kalır, Esc vazgeçer, kapanınca odak açan düğmeye döner. Metin üstte,
  düğmeler altta `lg` boşlukla; ilk düğme odaklıdır. Ekrana sığmayan pencere kendi içinde kayar. Derinlik kuralı için yukarıdaki Elevation bölümüne bakın.
- **Gelişmiş bölümü (karar kartı):** sade kartta yalnızca yapılacak iş ve kabul/ret görünür; yer, önem, not ve tekrar
  bağı kapalı bir `<details>` içindedir ("Gelişmiş: …"). Gerekmedikçe açılmaz; açılınca alanlar kartın içinde, aynı
  ızgarada durur. Kullanıcının kendi maddesinde yer sade görünümdedir; Gelişmiş bölümünde yalnızca önem ve not kalır.
- **Metinden seçme (kendi maddesinin yeri):** iki yol, aynı sonuç. Metin sekmesinde parça seçilince panelin altına
  yapışan `.secim-cubugu` çıkar: üstte ince çizgi, yüzey zemini, seçilen parça (en çok üç satır, rolü `status`), altında
  ikincil iki düğme. Seçim ekrandan kalksa da (dokunmatikte düğmeye dokunmak kaldırır) son parça çubukta durur. Kartta
  "Yeri metinden seç" düğmesi (`aria-expanded`) metnin kaynağını mono bir alanda açar: imleç görünür, yazılamaz,
  dokununca ekran klavyesi çıkmaz. Yazılan yer `«alıntı»` biçimindedir ve metinde birebir bulunur.
- **Son taslak düzenleyici:** son kabulden önce taslağı düzenleme paneli. Önce açıklama, dosya yolu ve [YAZAR] notu
  sayacı; düzenleme düğmeyle açılır. Metin alanı mono, tam genişlik; altında Kaydet (birincil), Sonraki [YAZAR] notuna
  git, Vazgeç. Kaydedilmemiş metin tarayıcıda taslak olarak saklanır.
- **Yerel modeller sayfası:** bölümler ayrı panellerdedir: Ollama (durum, klasör, boş disk, bellek), İndirilmiş modeller
  (ad mono; boyut sağa hizalı; kullanan roller; Sil), Model indir (etiket üstte; girdi ve düğme aynı satırda, girdi en
  fazla 36rem), Ollama'yı kaldır. Süren iş (kurulum, indirme, kaldırma) varsa yalnızca ilerleme paneli görünür.
- **İlerleme çubuğu (`.ilerleme`):** etiketi üstte, ince (10px) hap biçimli; yol `kenar`, dolu kısım `vurgu`. Altında
  soluk renkle sayı (ör. "3,1 GB / 8,1 GB"). Toplam bilinmiyorsa belirsiz çubuk gösterilir: dolu
  kısım ortada durur, hareket etmez.
- **Karar sayacı:** karar adımında, yapışkan bildirim alanının başında: "Editörün planı: 3 / 7 maddeye karar verildi ·
  4 madde bekliyor" ve yanında ince ilerleme çubuğu (çubuk yalnızca süs; sayı metinde yazar). Hepsine karar
  verilince "hepsine karar verildi" der. Kaydırınca da görünür kalır; zemini panel yüzeyidir.
- **Tablolar (raporlarda):** hücrelerde kelime bölünmez, başlıklar tek satır; dar ekranda tablo sığmazsa sütunlar
  ezilmez, tablo kendi kutusunda yana kaydırılır; kutu klavyeyle odaklanır. Boşluksuz hücre (ör. `hakem-1`) tireden de
  bölünmez.
- **Fark görünümü (` ```diff `):** eklenen satır `vurgu-zemin`, silinen satır `hata-zemin` üzerinde; baştaki + / -
  işareti yerinde kalır (renk tek başına anlam taşımaz). Dosya ve konum satırları soluk. Uzun satırlar yatay kaydırma
  yerine alt satıra kayar. Metin yalnızca `textContent` ile yazılır.
- **Kim ne yaptı kartı:** 1200 piksel genişlikte paylaşılabilir SVG (PNG'ye arayüzde çevrilir). Üstte başlık, özet satırı,
  sağ üstte marka simgesi; lejant (kabul, ret, editör eledi, açık); her hakem için yığılmış çubuk (parçalar arasında 2px
  boşluk, 4px köşe) ve sağda sayılar (bulgu, kabul, yalnız o · kabul, model süresi; etiketler üst üste binmez);
  altta diğer roller ve kaynak satırı. Arayüzde "Görselin rengi: Açık · Koyu" seçimi vardır; ilk seçim sayfanın
  temasıdır ve önizleme ile indirilen dosya her zaman aynıdır. Önizleme çerçevesi kartın kendi zeminini kullanır;
  arayüz ona sabit beyaz zemin vermez.

## Do's and Don'ts

- **Yap:** her ekranda tek birincil eylem; boş durum için anlamlı bir cümle ve yol ("Henüz çalışma yok — Yeni
  çalışma"); yükleniyor ve hata durumları; klavye ile her şeye erişim; yeni bir bileşen eklerken bu dosyaya da
  yazmak.
- **Yapma:** degrade metin, cam/bulanıklık süsü, tek taraflı renkli şerit, emoji ya da Unicode simgeyi ikon yerine
  kullanmak, aynı boyutta ikon+başlık+metin kart ızgarası, başlık üstünde küçük "etiket" (eyebrow), dekoratif animasyon.
  Hareket yalnızca durum değişimini anlatır (ör. bildirim girişi), kısa ve yavaşlayarak.
- **Yapma:** dış kaynaktan font, betik ya da görsel yüklemek (CSP ve gizlilik).
- **Yapma:** bir listenin ızgara sütunlarını başka bir listeye ödünç vermek; boş bir listeyi çerçevesiyle çizmek;
  bir sayfanın öğelerini panelsiz, doğrudan sayfaya dizmek; arayüze sabit renk (`#fff` gibi) yazmak: renkler
  `:root` değişkenlerinden gelir (paylaşım kartı hariç, bkz. Colors).
