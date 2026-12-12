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
typography:
  body:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  page-title:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "clamp(1.8rem, 4vw, 2.4rem)"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  section-title:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1.35rem"
    fontWeight: 650
    lineHeight: 1.25
  label:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif"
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
  panel:
    backgroundColor: "{colors.yuzey}"
    rounded: "{rounded.lg}"
    padding: "24px"
  badge:
    rounded: "{rounded.pill}"
    padding: "2px 10px"
    typography: "{typography.label}"
---

# DESIGN.md — The AI Panel yerel arayüzü

Bu dosya arayüzün tasarım kurallarını tek yerde toplar; arayüzde çalışan her geliştirici (insan ya da yapay zekâ ajanı)
önce bunu okur. Biçim: [DESIGN.md](https://github.com/google-labs-code/design.md) (üstteki belirteçler bağlayıcıdır,
metin nasıl uygulanacağını anlatır). Kod tarafındaki kaynak: `src/theaipanel/ui/static/style.css` (`:root` değişkenleri).

## Overview

Bir **karar masası**: kullanıcı uzun metin raporlarını okur, maddelere karar verir, işin ilerleyişini izler. Kişilik:
sakin, güvenilir, ağırbaşlı; bir laboratuvar defteri ya da iyi bir editör masası gibi. Gösteriş değil okunaklılık ve
güven. Yoğun bilgi rahat okunmalı; asıl renk **kararlara** (kabul/ret, durum rozetleri) ayrılır.

Sabit kısıtlar (tasarım bunların içinde yapılır): derleme adımı yok, dış CDN ve dış font yok (her dosya paketle gelir),
sıkı CSP (satır içi stil/betik yok), `innerHTML` yok. Arayüz yalnızca Türkçedir (Türkçe metinler
uzundur; düzen buna göre esner). Açık ve koyu tema sistem tercihini izler.

## Colors

- **zemin / yuzey:** sayfa arka planı ve paneller; paneller zeminden yalnızca hafif ayrılır.
- **metin / soluk:** gövde metni ve ikincil metin. Soluk metin de 4.5:1 kontrastı korur; renkli yüzeylerde griye değil
  o yüzeyin tonuna kayar.
- **vurgu (deniz yeşili):** birincil eylem, etkin sekme, bağlantı, odak halkası, metin seçimi. Başka hiçbir şey
  vurgu renginde olmaz.
- **uyari / hata:** yalnızca anlamı olan yerde (karar bekleyen durum, hata mesajı); dolgu olarak değil, rozet ve
  bildirim zemini olarak.
- Koyu tema ayrı bir palet değil aynı rollerin karşılığıdır (`koyu-*`).

## Typography

Sistem yazı tipi: bu bir araç arayüzü; kullanıcının işletim sisteminin yazısı en okunaklı ve en hızlıdır. Kişilik
yazıdan değil ölçek, ağırlık ve boşluktan gelir. Başlık basamakları belirgin (sayfa başlığı > bölüm > etiket). Uzun
metin (raporlar, taslak) 65–75 karakter satır genişliğinde okunur. Kod, model adları, dosya yolları ve iş günlüğü
`mono`; sayısal sütunlar `font-variant-numeric: tabular-nums`.

## Layout

En fazla 70rem genişlik, iki yanda en az 1.5rem boşluk. Bölümler arası boşluk (`xl`), bölüm içi gruplar arası (`lg`),
alan ile etiketi arası (`xs`–`sm`). Başlığın üstündeki boşluk altındakinden büyüktür. Dar ekranda (telefon) her şey tek
sütun; formlar iki sütundan teke iner. Üst menü: marka solda, sekmeler (Çalışmalar · Yeni çalışma · Yerel modeller) yanında; ayarlar her çalışmanın kendi sayfasındadır.

## Elevation & Depth

Derinlik tek yoldan: paneller ince bir kenar çizgisiyle ayrılır; gölge yalnızca açık temada ve çok hafif
(`0 1px 2px`). Kenar + geniş yumuşak gölge birlikte kullanılmaz. İç içe panel yok.

## Shapes

Köşeler: düğme ve alan `sm`, kart/madde `md`, panel `lg`; rozetler `pill`. Bunların dışında yuvarlaklık yok.

## Components

- **Düğmeler:** birincil (vurgu dolgu) ekranda bir tane; ikincil kenarlı. Her düğme eylemini söyler ("Kaydet ve devam
  et", "Son kabulü ver"). Durumlar: hover, odak halkası (vurgu, 2px, kaydırmalı), devre dışı (soluk, imleç değişir),
  çalışırken metin değişir ("Kaydediliyor…").
- **Durum rozetleri:** her çalışma durumunun sabit rengi: karar adımında/karar bekliyor = uyarı; bitti = vurgu-zemin;
  hata = hata-zemin; diğerleri nötr.
- **Karar kartı:** başlık + önem rozeti üstte; yapılacak iş ve yer; kabul/ret iki durumlu düğme çifti (seçili olan
  dolgu). Reddedilen kart soluklaşır, kabul edilen kartın kenarı vurgu tonuna döner (tek taraflı şerit yok).
- **Bildirim:** sayfanın üstünde, rolü `status`/`alert`; başarı vurgu-zemin, hata hata-zemin; kalıcı değil ama
  kendiliğinden kaybolmaz (kullanıcı okur).
- **İş günlüğü:** mono, koyu-yumuşak zemin, en yeni satır görünür kalacak şekilde kaydırılır.
- **Form alanları:** etiket üstte, yardım metni altta soluk; hata alanın altında hata renginde ve alana odaklanılır.
- **Tarayıcı yüzeyleri:** metin seçimi, imleç (`caret-color`), kaydırma çubuğu, odak halkası paletten gelir.

## Do's and Don'ts

- **Yap:** her ekranda tek birincil eylem; boş durum için anlamlı bir cümle ve yol ("Henüz çalışma yok — Yeni
  çalışma"); yükleniyor ve hata durumları; klavye ile her şeye erişim; iki dilde aynı düzen.
- **Yapma:** degrade metin, cam/bulanıklık süsü, tek taraflı renkli şerit, emoji ya da Unicode simgeyi ikon yerine
  kullanmak, aynı boyutta ikon+başlık+metin kart ızgarası, başlık üstünde küçük "etiket" (eyebrow), dekoratif animasyon.
  Hareket yalnızca durum değişimini anlatır (ör. bildirim girişi), kısa ve yavaşlayarak.
- **Yapma:** dış kaynaktan font, betik ya da görsel yüklemek (CSP ve gizlilik).
