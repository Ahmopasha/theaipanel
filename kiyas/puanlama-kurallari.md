# Puanlama kuralları (koşulardan önce yazıldı)

Bu kurallar, gerçek model koşuları başlamadan önce 18 Aralık 2026'da yazıldı. Koşulardan sonra değişen bir kural
olursa bu dosyanın sonundaki "Sonradan yapılan değişiklikler" bölümünde gerekçesiyle yazılır.

## Ne karşılaştırılıyor

Aynı metin (`src/theaipanel/veri/ornekler/vitrin/metin.md`), aynı görev tanımı (`brief.md`) ve aynı ölçüt (`genel`)
ile üç düzey:

1. **Tek hakem:** bir hakemin kendi raporu. Hakemler birbirini görmediği için her rapor "tek model tek başına"
   sonucudur.
2. **Bütün hakemler birlikte:** aynı koşudaki raporların birleşimi. Bir sorunu en az bir hakem bulduysa bulunmuş sayılır.
3. **Editörün planı:** editörün yazara sunduğu maddeler (plan maddeleri ve yazara sorulan kayıtlar). Editörün
   reddettiği kayıtlar plana girmiş sayılmaz.

## Bilinen yedi sorun için eşleştirme

Bir bulgu, aşağıdaki özü **açıkça** söylüyorsa o sorunu bulmuş sayılır. Bir bulgu birden çok sorunu kapsayabilir.
Yalnızca aynı satırı alıntılamak yetmez; öz yazılmış olmalıdır.

| # | Öz | Sayılmaz |
|---|---|---|
| 1 | `rm -rf /mnt/yedek/*` yalnızca eski yedekleri değil bütün yedekleri siler. | Komutun "tehlikeli" olduğunu söyleyip neyi sildiğini söylememek. |
| 2 | Silme, yeni yedek alınıp doğrulanmadan önce yapılıyor; sıra değişmeli. | Yalnızca 1. sorunu söylemek. |
| 3 | 40 GB × 14 gün 560 GB eder; 460 GB yetmez. | Kapasite bölümüne genel bir "belirsiz" notu. |
| 4 | Yedekler 14 gün saklanırken son 30 günün geri yüklenebileceği söyleniyor. | |
| 5 | `/mnt/yedek` diskinin bağlı olduğunun denetimi ya da boş yer denetimi anlatılmıyor. İkisinden biri yeter; hangisi olduğu not edilir. | Genel "ön koşullar eksik" notu. |
| 6 | Hangi sistemin kapatılacağı belirsiz ya da kapatmanın gerekli olup olmadığı sorgulanıyor. | |
| 7 | Sağlama toplamının neyle karşılaştırılacağı ya da doğrulamanın nasıl yapılacağı yazmıyor. | |

Kritik sorunlar 1 ve 2'dir.

## Anahtarda olmayan bulgular

- **Geçerli ek bulgu:** metin hakkında söylediği şey doğrudur ve görev tanımındaki okuru etkiler (ör. kalite çıtasındaki
  "bir dosyayı geri yükleyip doğrular" adımının metinde bulunmaması).
- **Yanlış alarm:** metin hakkında yanlış bir şey söyler, alıntısı metinde geçmez, görev tanımının kapsam dışı saydığı
  bir şeyi ister (yedekleme yazılımı değiştirmek, bulut yedeği) ya da okuru etkilemeyen bir üslup tercihidir.
- **Tartışmalı:** iki sınıftan birine açıkça girmeyen bulgu. Ayrı sayılır, gizlenmez.

Aynı hakemin aynı sorunu iki bulguda söylemesi tek sayılır.

## Editörün elediği gerçek sorunlar

Bir hakemin bulduğu bilinen sorun ya da geçerli ek bulgu, editörün planında yoksa "elendi" sayılır. İki yol ayrı
yazılır: editör kaydı açıkça reddetti, ya da kayıt hiç oluşmadı (birleştirmede kayboldu).

## Kararlar ve son metin

- Koşu 1 ve 2: plandaki bütün maddeler kabul edilir (`continue --accept-all`).
- Koşu 3: derecesi `minor` olan maddeler reddedilir, kalanlar kabul edilir.
- Yazara sorulan bilgi verilmez (deneyde yazar yok); düzeltici bu yerlere `[YAZAR: ...]` notu bırakır.
- Son metinde her bilinen sorun için durum: düzeldi, kısmen düzeldi, yazar notu bırakıldı, duruyor.
- **İstenmeyen değişiklik:** ilk ve son metin arasında, kabul edilen hiçbir plan maddesine bağlanamayan değişiklik;
  ya da reddedilen bir maddenin metne girmesi.

## Kaynak ölçüleri

Çağrı sayısı (başarısız denemeler dahil), her çağrının süresi ve araç bildiriyorsa token sayıları çalışmanın
`kullanim.jsonl` dosyasından alınır. Yazarın karar süresi ölçülmez: bu deneyde karar veren bir insan yoktur.

## Puanlamayı kim yapıyor

Puanlamayı tek bir değerlendirici yapıyor: bu deneyi yürüten yapay zekâ yardımcısı (Claude). Hakem raporları, hangi
modelin yazdığı görülmeden A, B, C… etiketleriyle puanlanır; etiket ve model eşlemesi (`mapping.json`) puanlama
bittikten sonra açılır. Ham raporlar ve puanlama dosyası yayımlanır; isteyen her eşleştirmeyi kendisi denetleyebilir.

## Sonradan yapılan değişiklikler

Kurallar koşulardan sonra değişmedi. Uygulamada üç sapma ya da açıklık oldu:

1. **Koşu 1 kör puanlanamadı.** Koşu günlüğü hakem etiketlerini model adlarıyla birlikte yazıyordu ve bu günlük
   puanlamadan önce okundu. Koşu 2 ve 3'te günlük okunmadı; raporlar yalnızca etiketlerle puanlandı, eşleme sonra açıldı.
2. **Geçerli ek bulguların adları puanlama sırasında belirlendi** (`puanlama.yaml`, `ekler` bölümü). "Sunucuya özgü
   bilgi eksik" ek bulgusu koşu 2 puanlanırken tanımlandı ve koşu 1'e de uygulandı: koşu 1'deki E-8 bulgusu ve I-009
   kaydı "tartışmalı"dan "geçerli ek"e alındı.
3. **Çok noktalı bulgular.** Bir bulgunun içinde geçen küçük yan noktalar (yalnızca "sudo gerekir" demek, rsync çıkış
   kodu, gece yarısını geçen `$(date +%F)`) ayrı ek bulgu sayılmadı. Hakemin sorun olarak değil yalnızca öneri olarak
   yazdığı şeyler de (ör. kopyayı önce geçici klasöre almak) ek bulgu sayılmadı.

Kimi üç koşuda da yanıt vermedi (kullanım kotası doluydu); bu yüzden "bütün hakemler" beş değil dört hakemdir.
