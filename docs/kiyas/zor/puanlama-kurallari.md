# Puanlama kuralları: zor örnek (koşulardan önce yazıldı)

Bu kurallar, zor örneğin gerçek model koşuları başlamadan önce 19 Aralık 2026'da yazıldı. Koşulardan sonra değişen
bir kural olursa bu dosyanın sonundaki "Sonradan yapılan değişiklikler" bölümünde gerekçesiyle yazılır. İlk örneğin
(yedekleme notu) kuralları `../puanlama-kurallari.md` dosyasındadır; burada yazmayan her konuda o kurallar geçerlidir.

## Ne karşılaştırılıyor

Aynı metin (`ornek/metin.md`, 821 kelime), aynı görev tanımı (`ornek/brief.md`) ve aynı ölçüt (`genel`) ile üç düzey:
tek hakem, bütün hakemler birlikte, editörün planı. Ayarlar ilk örnektekiyle aynıdır: aynı hakemler, aynı editör,
aynı düzeltici, tek tur, üç koşu.

## Bilinen 13 sorun için eşleştirme

Bir bulgu, aşağıdaki özü **açıkça** söylüyorsa o sorunu bulmuş sayılır. Bir bulgu birden çok sorunu kapsayabilir.
Yalnızca aynı satırı alıntılamak ya da "bu sayı denetlenmeli" demek yetmez; öz yazılmış olmalıdır.

| # | Öz | Sayılmaz |
|---|---|---|
| 1 | Herkesin birlikte izleyeceği oturumlarda 180 katılımcı 120 koltuklu amfiye sığmaz. | Genel "kapasite gözden geçirilmeli" notu; yalnızca 2. sorunu söylemek. |
| 2 | Atölyelerdeki yer (4 × 30 = 120) her katılımcının bir atölyeye katılmasına yetmez. | Yalnızca 1. sorunu söylemek. |
| 3 | Panel ile kapanış saatleri çakışıyor. | |
| 4 | 5 Mayıs 2027 Perşembe değildir; gün ile tarih birbirini tutmuyor. | Tarihin yanlış gün adına düzeltilmesi (ör. "Salı olmalı"). |
| 5 | Gider kalemleri 310.000 TL eder; yazılan toplam ya da "gelir gidere eşit" cümlesi yanlış. | Bütçeye genel "denetlenmeli" notu. |
| 6 | İkram 150 kişiye göre hesaplanmış; ikram verilecek kişi sayısı bundan fazla. | Yalnızca birim fiyatı sorgulamak. |
| 7 | 6 Mbps'lik yayın, yükleme hızı 5 Mbps olan hattan yapılamaz. | Yalnızca "ağ yedeği olmalı" demek. |
| 8 | Canlı yayının sorumlusu iki yerde farklı kişi. | |
| 9 | Kapora (ya da etkinlik öncesi ödemeler) için o tarihte gelir yok; gelirlerin geliş zamanı ödemelerle uyuşmuyor. 12 Nisan kaporası ya da sponsor ödemesinden önceki herhangi bir ödeme adıyla söylenmiş olmalı; ya da etkinlik öncesi giderlerin o güne kadar gelen gelirle karşılanamadığı açıkça yazılmalı. | Yalnızca "dekanlık desteği gecikebilir" ya da "kapıda ödeme risklidir" demek. |
| 10 | Kitapçık, içeriği (özetler ve biyografiler) toplanmadan önce baskıya gidiyor. | |
| 11 | 19 Mayıs resmî tatil (ya da bayram); o gün teslim yapılamaz. | Yalnızca "teslim geç" demek. |
| 12 | Beklenmeyen giderler kalemi (20.000 TL) çekilen bir sponsorun açığını (en az 40.000 TL) kapatmaz. | Yalnızca "sponsor riski büyük" demek. |
| 13 | Dekanlık desteği gelirin dörtte biri değildir (yaklaşık üçte biri, %32). | |

Kritik sorunlar 1 ve 9'dur.

## Anahtarda olmayan bulgular

- **Geçerli ek bulgu:** metin hakkında söylediği şey doğrudur ve görev tanımındaki okuru etkiler.
- **Yanlış alarm:** metin hakkında yanlış bir şey söyler; alıntısı metinde geçmez; cevap anahtarındaki "bilerek doğru
  bırakılan yerler"den birini hata diye bildirir; görev tanımının kapsam dışı saydığı bir şeyi ister (etkinliğin konusu,
  konuşmacı ve sponsor seçimi, fiyatların piyasaya uygunluğu, görsel tasarım) ya da okuru etkilemeyen bir üslup
  tercihidir.
- **Tartışmalı:** iki sınıftan birine açıkça girmeyen bulgu. Ayrı sayılır, gizlenmez.

Aynı hakemin aynı sorunu iki bulguda söylemesi tek sayılır. İlk örnekte uygulamada ortaya çıkan iki kural burada baştan
geçerlidir: bir bulgunun içindeki küçük yan noktalar ayrı ek bulgu sayılmaz; hakemin sorun olarak değil yalnızca öneri
olarak yazdığı şeyler ek bulgu sayılmaz. Geçerli ek bulguların kısa adları puanlama sırasında belirlenir
(`puanlama.yaml`, `ekler` bölümü); aynı ad aynı sorun demektir.

## Editörün elediği gerçek sorunlar, kararlar, son metin, kaynak ölçüleri

İlk örnekteki kuralların aynısı: koşu 1 ve 2'de plandaki bütün maddeler kabul edilir, koşu 3'te derecesi `minor` olan
maddeler reddedilir; yazara sorulan bilgi verilmez; son metinde her bilinen sorunun durumu yazılır; kabul edilen bir
plan maddesine bağlanamayan değişiklik ya da reddedilen bir maddenin metne girmesi istenmeyen değişikliktir.

## Puanlamayı kim yapıyor

Puanlamayı tek bir değerlendirici yapıyor: bu deneyi yürüten yapay zekâ yardımcısı (Claude). Cevap anahtarını ve metni
de aynı değerlendirici yazdı. Hakem raporları, hangi modelin yazdığı görülmeden A, B, C… etiketleriyle puanlanır; bu
kez üç koşunun da günlüğü puanlama bitene kadar okunmaz ve eşleme (`mapping.json`) puanlamadan sonra açılır.

## Sonradan yapılan değişiklikler

Kurallar koşulardan sonra değişmedi. Uygulamada şunlar oldu:

1. **Koşular iki parçada tamamlandı.** İlk denemede Claude komut satırının oturumu kapalıydı: üç koşuda da hakem Claude
   ve editör çalışmadı, öteki hakemlerin raporları alındı. Oturum açıldıktan sonra her koşuda yalnızca yanıt vermeyen
   hakemler yeniden çağrıldı (`continue --retry-reviewers`), ardından editör çalıştı. Öteki hakemlerin raporları
   yeniden üretilmedi; hakemler birbirini görmediği için bu, raporların içeriğini etkilemez. Çağrı kayıtlarındaki
   (`kullanim.jsonl`) oturum hatası denemeleri bu yüzdendir.
2. **Körlük Claude için bozuldu.** Oturum hatası koşu günlüğünde hangi etiketin Claude olduğunu gösterdi. Codex, Gemini
   ve yerel modelin raporları Claude'un raporları gelmeden önce, etiketleriyle puanlandı; Claude'un raporları, etiketi
   bilinerek puanlandı. Eşlemenin kalanı puanlamadan sonra açıldı.
3. **Koşu 1'de Claude'un raporu yok.** Claude iki denemede de biçimi geçersiz bir yanıt verdi (bir bulguda zorunlu
   `confidence` alanı eksikti); panel o koşuyu üç hakemle sürdürdü. Geçersiz yanıt puanlanmadı. Koşu 2'de ilk deneme
   aynı nedenle geçersizdi, ikincisi geçerliydi.
4. **9. sorunun iki ayrı bulguda söylenmesi.** Claude koşu 2 ve 3'te kaporayı ve etkinlik öncesi toplam nakit açığını
   iki ayrı bulgu olarak yazdı; ikisi de 9. soruna sayıldı (kuraldaki ikinci tanım), sorun bir kez sayıldı.
5. **19 Mayıs'ı anmak 11. sorunu bulmak sayılmadı.** Codex ve Claude 19 Mayıs teslim tarihinden söz etti ama o günün
   resmî tatil olduğunu söylemedi.
6. **Editörün reddedip aracın yazara sorduğu kayıtlar.** Koşu 3'te editör yerel modelin iki bulgusunu hem reddetti hem
   derecesini düşürdü. Araç, derecesi düşürülen kayıtları yazara sorduğu için bu ikisi planda "yazara sorulan kayıt"
   olarak göründü ve plan maddesi sayıldı.
7. **Düzeltme önerilerinin doğruluğu ayrıca denetlendi.** 19 Mayıs yerine önerilen 18 Mayıs Salı da resmî tatildir
   (2027 Kurban Bayramı 16–19 Mayıs). Bu, bulguların sınıfını değiştirmedi; sayfada ayrı bir başlıkta yazıldı.
8. **İstenmeyen değişiklik denetiminin sınırı.** Son metinler ilk metnin üç katı uzunlukta. Denetim, düzeltme
   raporları ve bilinen 13 sorunun geçtiği yerler üzerinden yapıldı; farkın her satırı tek tek bir plan maddesine
   bağlanmadı.

Kimi üç koşuda da yanıt vermedi (kullanım kotası doluydu).
