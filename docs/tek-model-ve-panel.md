# Tek model mi, panel mi? İki örnekte ölçüm

18–19 Aralık 2026 · The AI Panel 0.12.3.1 · iki örnek, üçer koşu, gerçek modeller

Bu sayfa tek bir soruyu yanıtlamaya çalışır: aynı metni tek bir modele okutmak yerine panele vermek ne kazandırıyor,
neye mal oluyor? İki metinle ölçüldü: kısa ve hataları belirgin bir yedekleme notu, sonra daha uzun ve hataları
bölümler arasına saklanmış bir düzenleme planı. Ölçüm küçüktür ve sınırları sayfanın sonunda yazılıdır. Panelin fark
yaratmadığı ve daha kötü olduğu yerler de buradadır.

22 Aralık 2026'da 0.13.0 ile küçük bir ek ölçüm yapıldı: düzelticinin metni gereğinden çok uzatmasına karşı eklenen
önlem aynı koşularda denendi. Sonucu [Ek ölçüm: düzeltmede büyüme payı](#ek-ölçüm-düzeltmede-büyüme-payı) bölümündedir.

1 Ocak 2027'de daha zor bir ölçüm yapıldı: altı metin, silinmiş bilgiler, hatasız kontrol metinleri ve aynı modele üç kez
sormanın üç farklı modelle karşılaştırılması. Sonucu ayrı sayfadadır:
[Eksik bilgiyi kim fark ediyor?](eksik-bilgi-olcumu.md)

## Kısa sonuç

- **Panel, güçlü tek bir modelden belirgin biçimde daha fazla bilinen sorun bulmadı.** Kolay örnekte Claude, Codex ve
  Gemini 7 sorunun 7'sini her koşuda tek başına buldu. Zor örnekte Gemini 13 sorunun 13'ünü, Codex ve Claude 12'sini
  buldu. İki örnek de bu modelleri ayırt etmeye yetmedi; zor örnek amacına ancak kısmen ulaştı.
- **Zor örnekte panelin eklediği tek bilinen sorun bir takvim bilgisiydi.** Evrak teslim gününün resmî tatile denk
  geldiğini yalnızca Gemini gördü, üç koşunun üçünde. Codex ya da Claude ile tek başına çalışan yazar bunu görmezdi;
  Gemini ile çalışan yazar için panel bu sayıda bir şey eklemedi.
- **Yerel küçük model iki örnekte de geride kaldı.** qwen3:14b kolay örnekte 2 ya da 3 sorun buldu, zor örnekte 0 ya da
  1. Kritik sorunların hiçbirini bulamadı. Altı koşudaki üç yanlış alarmın üçü de ondan geldi; hiçbiri plana girmedi.
- **Editör gerçek hiçbir sorunu elemedi.** Altı koşuda hakemlerin bulduğu bilinen sorunların ve geçerli ek bulguların
  hepsi plana girdi.
- **Hatalı düzeltme önerilerini editör çoğu kez ayıkladı, her zaman değil.** Kolay örnekte yeni yedeği de silebilecek
  bir komutu üç koşunun üçünde plandan çıkardı. Zor örnekte Gemini tatil gününün yerine yine tatil olan bir gün
  önerdi; editör bunu iki koşuda düzeltti, birinde plana aldı ve o koşunun son metnine yeni bir hata girdi.
- **Panel bir hakemin boş dönmesini taşıdı.** Zor örneğin bir koşusunda Claude iki denemede de biçimi geçersiz yanıt
  verdi; inceleme öteki hakemlerle tamamlandı ve 13 sorunun 13'ü yine plana girdi.
- **Bedeli:** bir inceleme için 1 yerine 5 model çağrısı ve güçlü tek hakemin yaklaşık 1,5 ile 3 katı süre. Zor
  örnekte yazarın önüne 21 ile 23 madde geldi.

## Ne yapıldı

- **Örnek 1, yedekleme notu:** paketteki vitrin örneği (`theaipanel new <ad> --showcase`), 93 kelime. İçine bilerek 7
  sorun konmuştur; ikisi kritiktir. Sorunların listesi
  [cevap anahtarındadır](../src/theaipanel/veri/ornekler/vitrin/cevap-anahtari.md).
- **Örnek 2, düzenleme planı:** bu ölçüm için yazılmış bir etkinlik planı, 821 kelime
  ([metin](../kiyas/zor/ornek/metin.md), [görev tanımı](../kiyas/zor/ornek/brief.md)). İçine bilerek 13 sorun konmuştur;
  ikisi kritiktir. Çoğu tek cümlede görünmez: iki bölümü yan yana koymak, bir toplamı yeniden hesaplamak ya da takvime
  bakmak gerekir. [Cevap anahtarı](../kiyas/zor/ornek/cevap-anahtari.md) ayrıca hata gibi görünen ama doğru olan yerleri
  de sayar; bunlardan birini hata diye bildiren hakem yanlış alarm vermiş sayıldı.
- **Koşullar:** her örnekte aynı metin, aynı görev tanımı, `genel` ölçütü. Üçer koşu, her biri tek tur.
- **Hakemler:** Claude (claude-opus-5-5), Codex (gpt-6.2-sol), Gemini (gemini-4-neon-high, Antigravity CLI ile), yerel
  qwen3:14b (Ollama) ve Kimi (k3.1-pro). Kimi'nin kullanım kotası dolu olduğu için altı koşunun hiçbirinde yanıt
  vermedi; aşağıdaki "bütün hakemler" en çok dört hakemdir.
- **Editör:** Claude (claude-fable-5-2). **Düzeltici:** Claude (claude-opus-5-5).
- **Üç düzey:** (1) tek hakemin raporu, (2) aynı koşudaki raporların toplamı, (3) editörün yazara sunduğu plan.
  Hakemler birbirini görmeden çalıştığı için her rapor aynı zamanda "tek model tek başına" sonucudur; ayrı bir tek
  model koşusu yapılmadı.
- **Kararlar:** deneyde yazar yoktu. Koşu 1 ve 2'de plandaki bütün maddeler kabul edildi; koşu 3'te `minor` dereceli
  maddeler reddedildi. Editörün yazara sorduğu sorular yanıtsız bırakıldı.
- **Puanlama:** kurallar her örnek için koşulardan önce yazıldı
  ([örnek 1](../kiyas/puanlama-kurallari.md), [örnek 2](../kiyas/zor/puanlama-kurallari.md)). Her bulgunun hangi soruna
  sayıldığı puanlama dosyalarındadır ([örnek 1](../kiyas/puanlama.yaml), [örnek 2](../kiyas/zor/puanlama.yaml)). Cevap
  anahtarları hiçbir isteme girmedi; istemler ham kayıtlardadır.

## Örnek 1: yedekleme notu

93 kelimelik not, 7 bilinen sorun (ikisi kritik). Koşular 18 Aralık 2026'da yapıldı.

Sayılar "bulunan bilinen sorun / 7" biçimindedir. "Geçerli ek", anahtarda olmayan ama metinde gerçekten bulunan
sorunlardır. "Denemelerin birleşimi" aynı modelin üç koşudaki raporlarının toplamıdır.

### Üç koşunun özeti

| Kim | Koşu 1 | Koşu 2 | Koşu 3 | Denemelerin birleşimi | Kritik 2'den (birleşim) | Geçerli ek (birleşim) | Yanlış alarm | Tartışmalı | Ortalama süre |
|---|---|---|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 7/7 | 7/7 | 7/7 | 7/7 | 2 | 5 | 0 | 0 | 88 sn |
| Tek hakem: Claude (claude-opus-5-5) | 7/7 | 7/7 | 7/7 | 7/7 | 2 | 5 | 0 | 1 | 110 sn |
| Tek hakem: Codex (gpt-6.2-sol) | 7/7 | 7/7 | 7/7 | 7/7 | 2 | 4 | 0 | 0 | 146 sn |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | yanıt yok | yanıt yok | | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 2/7 | 2/7 | 3/7 | 3/7 | 0 | 1 | 1 | 2 | 63 sn |
| **Bütün hakemler birlikte** | 7/7 | 7/7 | 7/7 | 7/7 | 2 | 6 | 1 | 3 |  |
| **Editörün planı** | 7/7 | 7/7 | 7/7 | 7/7 | 2 | 6 | 0 | 3 | 252 sn |

Koşu koşu ayrıntı:

### Koşu 1

| Kim | Bilinen 7 sorundan | Kritik 2'den | Bulduğu sorunlar | Geçerli ek | Yanlış alarm | Tartışmalı |
|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 4 | 0 | 0 |
| Tek hakem: Claude (claude-opus-5-5) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 0 |
| Tek hakem: Codex (gpt-6.2-sol) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 3 | 0 | 0 |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 2 | 0 | 3, 6 | 1 | 0 | 1 |
| **Bütün hakemler birlikte** | **7** | **2** | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 1 |
| **Editörün planı** (9 madde) | **7** | **2** | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 1 |

### Koşu 2

| Kim | Bilinen 7 sorundan | Kritik 2'den | Bulduğu sorunlar | Geçerli ek | Yanlış alarm | Tartışmalı |
|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 4 | 0 | 0 |
| Tek hakem: Claude (claude-opus-5-5) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 0 |
| Tek hakem: Codex (gpt-6.2-sol) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 4 | 0 | 0 |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 2 | 0 | 3, 6 | 1 | 1 | 0 |
| **Bütün hakemler birlikte** | **7** | **2** | 1, 2, 3, 4, 5, 6, 7 | 6 | 1 | 0 |
| **Editörün planı** (10 madde) | **7** | **2** | 1, 2, 3, 4, 5, 6, 7 | 6 | 0 | 1 |

### Koşu 3

| Kim | Bilinen 7 sorundan | Kritik 2'den | Bulduğu sorunlar | Geçerli ek | Yanlış alarm | Tartışmalı |
|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 0 |
| Tek hakem: Claude (claude-opus-5-5) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 1 |
| Tek hakem: Codex (gpt-6.2-sol) | 7 | 2 | 1, 2, 3, 4, 5, 6, 7 | 3 | 0 | 0 |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 3 | 0 | 3, 6, 7 | 1 | 0 | 1 |
| **Bütün hakemler birlikte** | **7** | **2** | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 2 |
| **Editörün planı** (9 madde) | **7** | **2** | 1, 2, 3, 4, 5, 6, 7 | 5 | 0 | 1 |

### Aynı modele üç hak mı, üç farklı modele birer hak mı?

Üç koşu, ek çağrı yapmadan bu soruya da bakmayı sağlıyor. Aynı modelin üç denemesinin toplamı: Claude, Codex ve
Gemini için 7/7, qwen3:14b için 3/7. Aynı koşudan seçilen üç farklı hakemin toplamı: on iki üçlünün on ikisinde 7/7.

Bu, "farklı modeller daha iyidir" demek için yetmez. Dört hakemin üçü zaten tek başına 7/7 bulduğundan, her üçlüde
en az iki güçlü model vardır. Buradan çıkan tek sonuç şudur: zayıf modele fazladan hak vermek kritik sorunları
buldurmadı; yanına güçlü bir model koymak buldurdu.

### Anahtarda olmayan geçerli bulgular

Hakemler anahtardaki 7 sorunun dışında 6 gerçek sorun daha buldu. Bunlar örneğin kendi eksiğiydi: ölçüm sırasında
cevap anahtarı yalnızca bilerek konan 7 sorunu sayıyordu. Ölçümden sonra bu 6 sorun, yedi sorunun yerine geçmeden,
anahtara ayrı bir bölüm olarak eklendi (E1–E6). Aşağıdaki sayılar ölçüm sırasındaki yedi sorunluk anahtara göredir.

| Ek bulgu | Kim buldu |
|---|---|
| Geri yükleme tarifi komutsuz ve yanıltıcı (klasörü kopyalamak iç içe klasör oluşturur ya da güncel dosyaları ezer) | Claude, Codex, Gemini: her koşuda |
| Geri yüklenen dosyanın doğrulanması anlatılmıyor | Dört hakem: her koşuda |
| `rsync -a` her seferinde tam kopya alır; kapasite günlük yeni veriyle hesaplanamaz | Claude, Codex, Gemini: her koşuda |
| Başlık haftalık, metin günlük birimlerle konuşuyor; kaç yedek bulunacağı belirsiz | Claude ve Gemini: her koşuda. Codex: hiç |
| Sunucunun adı ya da yedek günü yazılmamış | Claude: üç koşuda. Gemini: bir koşuda. Codex: hiç |
| Yarım kalan kopya tamamlanmış yedek sanılabilir | Yalnızca Codex, yalnızca koşu 2'de |

Tek bir hakemin, tek bir koşuda gördüğü tek sorun sonuncusudur; panel olmasaydı o koşuda Claude ya da Gemini ile
çalışan yazar bunu görmezdi. Öte yandan Codex ile tek başına çalışan yazar iki ek bulguyu hiçbir koşuda görmezdi.

### Yanlış alarmlar ve tartışmalı bulgular

- Üç koşuda toplam 87 bulgunun 1'i yanlış alarmdı (qwen3:14b, koşu 2: doğru satırı gösterdi ama "sunucudaki bütün
  dosyalar silinebilir" dedi ve `rm` için var olmayan bir seçenek önerdi). Editör gerekçenin isabetsiz olduğunu yazdı
  ve bulguyu doğru kayda bağladı; plana ayrı bir madde olarak girmedi.
- 3 bulgu tartışmalıydı (ör. `rsync -a` ACL'leri korumaz: olgu doğru, etkisi sunucuya bağlı).
- Editörün planlarında da toplam 3 tartışmalı madde vardı, koşu başına 1: tarihli klasör düzeninin açıklanması,
  komutların kod bloğuna alınması ve ACL. Editör üçüne de `minor` derecesi verdi ama plandan çıkarmadı.

### Düzeltme önerilerindeki hata

Eski yedeklerin nasıl silineceği sorusunda hakemler ayrıştı:

| Koşu | `find -mtime +14` ile silmeyi öneren | Buna karşı uyaran | Editörün planı |
|---|---|---|---|
| 1 | Claude, Gemini | yok | klasör adındaki tarihe göre sil |
| 2 | Claude, Gemini | yok | klasör adındaki tarihe göre sil |
| 3 | Gemini | Claude | klasör adındaki tarihe göre sil |

`rsync -a` hedef klasörün değişiklik zamanını kaynak klasörden kopyalar. Kaynak klasörün kendisi uzun süredir
değişmediyse bugün alınan yedek "14 günden eski" görünür. Bunu küçük bir yerel deneyle sınadık (macOS, openrsync):
değişiklik zamanı Ocak ayına çekilmiş bir kaynaktan `rsync -a` ile alınan bugünkü yedeği
`find -mindepth 1 -maxdepth 1 -type d -mtime +14` silinecekler arasında listeledi.

Tek modelle çalışan ve öneriyi olduğu gibi uygulayan bir yazar, veri kaybını önlemek için yazdığı adıma yeni bir veri
kaybı yolu eklemiş olurdu. Editör üç koşuda da bu öneriyi plandan çıkardı. Bu ayıklamanın panelin yapısından mı, yoksa
editör modelinin kendisinden mi geldiğini bu ölçüm ayıramaz.

### Editörün eledikleri

- Hakemlerin bulduğu bilinen sorunlardan ve geçerli ek bulgulardan plana girmeyen: **0**.
- Editörün açıkça reddettiği kayıt: **0**. Editör üç koşuda da bütün kayıtları kabul etti.
- Editörün küçük bir hatası: yazara notunda bulgu sayısını iki koşuda yanlış yazdı (koşu 1'de 26 yerine 31, koşu 3'te
  30 yerine 26). Plan maddelerini etkilemiyor.

### Kaynak

| Koşu | Hakem bulgusu | Plan maddesi | Başarılı çağrı (hakem + editör) | Başarısız deneme | En yavaş hakem + editör | Düzeltici |
|---|---|---|---|---|---|---|
| 1 | 26 | 9 | 4 + 1 | 4 | 220 sn | 97 sn |
| 2 | 31 | 10 | 4 + 1 | 2 | 268 sn | 187 sn |
| 3 | 30 | 9 | 4 + 1 | 2 | 269 sn | 102 sn |

- Tek hakemin süresi ortalama 63 ile 146 saniye arasındaydı (özet tablosu). Panelde hakemler aynı anda çalışır; yazarın
  beklediği süre en yavaş hakem ile editörün toplamıdır.
- Başarısız denemeler: her koşuda Kimi'nin 2 denemesi (kota). Koşu 1'de ayrıca düzelticinin 2 denemesi geçici bir
  bağlantı hatasıyla başarısız oldu; komut yeniden çalıştırılınca tamamlandı.
- Araçlar token sayılarını farklı biçimlerde bildirdiği için token karşılaştırması yapılmadı; ham sayılar her koşunun
  `kullanim.jsonl` dosyasındadır.
- Yazarın karar süresi ölçülmedi: deneyde karar veren bir insan yoktu.

### Kararlar ve son metin

- Üç koşuda da son metinde 7 bilinen sorunun 6'sı düzeldi. Bunların ikisinde (kapasite ve saklama süresi) hatalı
  ifade kaldırıldı, gerçek değerler yazara soruldu. Kalan biri (hangi sistemin kapatılacağı) için düzeltici hizmet
  adını uydurmadı, yazara not bıraktı.
- Koşu 3'te reddedilen madde (ACL ve genişletilmiş öznitelikler) son metne girmedi.
- Düzeltici iki koşuda planda olmayan küçük birer ekleme yaptı (koşu 1'de bir doğrulama satırı, koşu 3'te bir yazar
  notu) ve ikisini de kendi raporunda bildirdi.
- Her son metinde yazarın yanıtlaması gereken 5 ya da 6 soru kaldı. 93 kelimelik not 920 ile 1378 kelime arasına çıktı.

## Örnek 2: düzenleme planı

821 kelimelik plan, 13 bilinen sorun (ikisi kritik). Koşular 19 Aralık 2026'da yapıldı. Sayılar "bulunan bilinen
sorun / 13" biçimindedir.

Koşular iki parçada tamamlandı: ilk denemede Claude komut satırının oturumu kapalıydı, bu yüzden hakem Claude ve
editör çalışmadı. Oturum açıldıktan sonra her koşuda yalnızca yanıt vermeyen hakemler yeniden çağrıldı, ardından
editör çalıştı. Öteki hakemlerin raporları yeniden üretilmedi.

### Üç koşunun özeti

| Kim | Koşu 1 | Koşu 2 | Koşu 3 | Denemelerin birleşimi | Kritik 2'den (birleşim) | Geçerli ek (birleşim) | Yanlış alarm | Tartışmalı | Ortalama süre |
|---|---|---|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 13/13 | 13/13 | 13/13 | 13/13 | 2 | 6 | 0 | 1 | 181 sn |
| Tek hakem: Claude (claude-opus-5-5) | yanıt yok | 12/13 | 12/13 | 12/13 | 2 | 4 | 0 | 2 | 256 sn |
| Tek hakem: Codex (gpt-6.2-sol) | 12/13 | 12/13 | 12/13 | 12/13 | 2 | 5 | 0 | 1 | 309 sn |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | yanıt yok | yanıt yok | | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 0/13 | 0/13 | 1/13 | 1/13 | 0 | 2 | 2 | 4 | 68 sn |
| **Bütün hakemler birlikte** | 13/13 | 13/13 | 13/13 | 13/13 | 2 | 8 | 2 | 8 |  |
| **Editörün planı** | 13/13 | 13/13 | 13/13 | 13/13 | 2 | 8 | 0 | 7 | 486 sn |

Claude koşu 1'de iki denemede de biçimi geçersiz bir yanıt verdi (bir bulguda zorunlu bir alan eksikti); panel o
koşuyu üç hakemle sürdürdü. Koşu 2'de ilk denemesi aynı nedenle geçersizdi, ikincisi geçerliydi. Claude'un ortalama
süresine bu geçersiz deneme de dahildir.

Koşu koşu ayrıntı:

**Koşu 1**

| Kim | Bilinen 13 sorundan | Kritik 2'den | Bulduğu sorunlar | Geçerli ek | Yanlış alarm | Tartışmalı |
|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 13 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 6 | 0 | 1 |
| Tek hakem: Claude (claude-opus-5-5) | yanıt yok | | | | | |
| Tek hakem: Codex (gpt-6.2-sol) | 12 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13 | 3 | 0 | 1 |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 0 | 0 | yok | 2 | 2 | 0 |
| **Bütün hakemler birlikte** | **13** | **2** | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 7 | 2 | 2 |
| **Editörün planı** (21 madde) | **13** | **2** | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 7 | 0 | 2 |

**Koşu 2**

| Kim | Bilinen 13 sorundan | Kritik 2'den | Bulduğu sorunlar | Geçerli ek | Yanlış alarm | Tartışmalı |
|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 13 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 5 | 0 | 0 |
| Tek hakem: Claude (claude-opus-5-5) | 12 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13 | 4 | 0 | 1 |
| Tek hakem: Codex (gpt-6.2-sol) | 12 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13 | 4 | 0 | 0 |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 0 | 0 | yok | 1 | 0 | 2 |
| **Bütün hakemler birlikte** | **13** | **2** | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 8 | 0 | 3 |
| **Editörün planı** (22 madde) | **13** | **2** | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 8 | 0 | 2 |

**Koşu 3**

| Kim | Bilinen 13 sorundan | Kritik 2'den | Bulduğu sorunlar | Geçerli ek | Yanlış alarm | Tartışmalı |
|---|---|---|---|---|---|---|
| Tek hakem: Gemini (gemini-4-neon-high) | 13 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 5 | 0 | 0 |
| Tek hakem: Claude (claude-opus-5-5) | 12 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13 | 2 | 0 | 1 |
| Tek hakem: Codex (gpt-6.2-sol) | 12 | 2 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13 | 5 | 0 | 0 |
| Tek hakem: Kimi (kimi-code/k3.1-pro) | yanıt yok | | | | | |
| Tek hakem: Ollama (qwen3:14b) | 1 | 0 | 7 | 0 | 0 | 2 |
| **Bütün hakemler birlikte** | **13** | **2** | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 7 | 0 | 3 |
| **Editörün planı** (23 madde) | **13** | **2** | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 | 7 | 0 | 3 |

### Hangi sorunu kim kaçırdı?

Güçlü üç modelin kaçırdığı tek bilinen sorun 11 numaradır: faturaların dekanlığa teslim edileceği 19 Mayıs resmî
tatildir. Gemini üç koşuda da yazdı. Codex ve Claude birer koşuda bu tarihi başka bir bulgunun içinde andı ama tatil
olduğunu söylemedi; öteki koşularda hiç değinmediler. Öteki 12 sorunu, iki kritik sorun dahil, üç model de yanıt
verdiği her koşuda buldu: kapasite, toplam, yüzde, birim, sıra ve gün adı hataları bu modelleri zorlamadı.

Yerel qwen3:14b 13 sorundan yalnızca birini, yalnızca bir koşuda buldu (yayın hızı ile hat hızı). Metin uzayınca
kolay örnekteki 2–3 sorunluk başarısı da düştü.

### Aynı modele üç hak mı, üç farklı modele birer hak mı?

Aynı modelin üç denemesinin toplamı: Gemini 13/13, Codex 12/13, qwen3:14b 1/13 (Claude iki koşuda yanıt verdiği için
bu hesaba girmedi; iki denemesinin toplamı 12/13). Aynı koşudan seçilen üç farklı hakemin toplamı: dokuz üçlünün
yedisinde 13/13, ikisinde 12/13. 12'de kalan iki üçlü, içinde Gemini bulunmayanlardır.

Codex ve Claude 11. sorunu hiçbir denemede bulmadı. Bu iki modele fazladan hak vermek o sorunu buldurmadı; yanlarına
Gemini'yi koymak buldurdu. Ama Gemini tek başına da 13/13 bulduğundan, buradan "farklı modeller her zaman daha iyidir"
sonucu çıkmaz. Çıkan sonuç daha dar: bir modelin sürekli kaçırdığı bir şeyi yinelemek değil, başka bir model bulabilir.

### Anahtarda olmayan geçerli bulgular

Hakemler 13 sorunun dışında 8 gerçek eksik daha buldu. Bunlar bilerek konmadı; planı yazarken gözden kaçan eksiklerdir.

| Ek bulgu | Kim buldu |
|---|---|
| Kayıt geliri (32.000 TL) herkesin etkinlik sabahı gelip ödemesine bağlı; gelmeyenler için önlem yok | Codex ve Gemini: her koşuda. Claude: yanıt verdiği iki koşuda |
| 180 giriş ve 160 tahsilat için 30 dakika ayrılmış; masa sayısı ve ödeme yöntemi yok | Codex ve Gemini: her koşuda. Claude: bir koşuda |
| Bütçedeki birçok işin takvimde tarihi ve sorumlusu yok; dokuz kurul üyesinden dördünün adı geçiyor | Gemini: her koşuda. Codex ve Claude: ikişer koşuda |
| Gönüllülerin görev yeri, saati ve yedeği yazmıyor | Codex: her koşuda. Gemini ve qwen3:14b: birer koşuda |
| Büyük gider kalemlerinin kapsamı yazmıyor; amfide ses sistemi varken ses kiralanıyor | Yalnızca Gemini: her koşuda |
| Açılışın bittiği dakikada atölyeler başlıyor; salon değiştirmeye süre yok | Yalnızca Gemini: her koşuda |
| Yedek listenin ne zaman ve hangi sırayla devreye gireceği yazmıyor | Codex ve Claude: birer koşuda |
| Tercihlerin atölye yerlerine nasıl dağıtılacağı yazmıyor | Yalnızca qwen3:14b: iki koşuda (ayrı bir bulgu olarak) |

Bu tabloda panelin katkısı bilinen sorunlardakinden büyüktür: Gemini'nin her koşuda gördüğü iki eksiği Codex ve Claude
hiç görmedi; Codex'in her koşuda gördüğü gönüllü planı eksiğini Claude hiç görmedi. Sonuncu satır için bir not: güçlü
modeller atölye dağıtım kuralını, kapasite bulgusunun önerisi içinde andılar; kurala göre yan nokta sayıldığı için
onlara yazılmadı.

### Yanlış alarmlar ve tartışmalı bulgular

- Üç koşuda toplam 145 bulgunun 2'si yanlış alarmdı; ikisi de qwen3:14b'den, koşu 1'de. Biri bilerek doğru bırakılan
  bir yerdi: metin "yaklaşık 8 GB" diyordu, hakem "8,1 GB olmalı" dedi. Öteki, sorumlusu yazılı bir satır için "sorumlu
  belirtilmemiş" dedi. Editör ikisini de gerekçesiyle reddetti; plana girmediler.
- Bilerek doğru bırakılan öteki yerlerin (toplamlar, çarpımlar, gün adları) hiçbirini güçlü modeller hata diye
  bildirmedi.
- 8 bulgu tartışmalıydı: salon tahsisinin kapsamı, fuayenin kapasitesi, yayın platformu gibi metinden doğrulanamayan
  ya da okuru pek etkilemeyen noktalar. Bunların 7'si planlara girdi. Koşu 3'te editör ikisini reddetmek istedi; araç,
  editör derecesini düşürdüğü için bu kayıtları yazara sordu.

### Düzeltme önerilerindeki hata

19 Mayıs'ın tatil olduğunu gören Gemini, üç koşuda da teslimi "18 Mayıs Salı ya da 20 Mayıs Perşembe"ye almayı
önerdi. 2027'de Kurban Bayramı 16–19 Mayıs'tır; 18 Mayıs Salı da resmî tatildir.

| Koşu | Editörün planı | Son metin |
|---|---|---|
| 1 | 14 Mayıs Cuma ya da 20 Mayıs Perşembe; bayramı adıyla andı ve takvimden doğrulanmasını istedi | iki seçenek, seçim yazara soruldu |
| 2 | 18 Mayıs Salı ya da 20 Mayıs Perşembe (hakemin önerisi olduğu gibi) | **18 Mayıs Salı** |
| 3 | 20 Mayıs Perşembe ya da 14 Mayıs Cuma | 20 Mayıs Perşembe |

Koşu 2'de panel, bir tatil gününü başka bir tatil günüyle değiştirdi: editör öneriyi denetlemeden plana aldı,
düzeltici iki seçenekten hatalı olanı seçti. Kolay örnekte editör hatalı öneriyi üç koşunun üçünde ayıklamıştı; burada
üçte ikisinde ayıkladı. Editörün süzgeci işe yarıyor ama güvence değil. Tek başına Gemini ile çalışan ve ilk öneriyi
uygulayan yazar da aynı hatayı yapardı; panel bu koşuda onu bundan korumadı.

### Editörün eledikleri

- Hakemlerin bulduğu bilinen sorunlardan ve geçerli ek bulgulardan plana girmeyen: **0**.
- Editörün açıkça reddettiği kayıt: koşu 1'de **2** (ikisi de yanlış alarm). Koşu 3'te reddetmek istediği iki
  tartışmalı kayıt yazara soruldu.
- Koşu başına 39 ile 53 arası bulgu, yazarın önüne 21 ile 23 madde olarak geldi.
- Editörün yazara notlarındaki bulgu ve kayıt sayıları bu örnekte doğruydu.

### Kaynak

| Koşu | Hakem bulgusu | Plan maddesi | Başarılı çağrı (hakem + editör) | Başarısız deneme | En yavaş hakem + editör | Düzeltici |
|---|---|---|---|---|---|---|
| 1 | 39 | 21 | 3 + 1 | 8 | 472 sn | 350 sn |
| 2 | 53 | 22 | 4 + 1 | 7 | 496 sn | 490 sn |
| 3 | 53 | 23 | 4 + 1 | 6 | 489 sn | 324 sn |

- Tek hakemin süresi ortalama 68 ile 309 saniye arasındaydı (özet tablosu). Panelde yazarın beklediği süre en yavaş
  hakem ile editörün toplamıdır: ortalama 486 saniye. Oturum hatası yüzünden araya giren bekleme bu sayıya dahil
  değildir.
- Düzeltici 324 ile 490 saniye çalıştı: kolay örnektekinin yaklaşık üç katı.
- Başarısız 21 denemenin dökümü: Kimi 12 (kota; her koşuda iki kez ikişer deneme), kapalı oturum 6 (her koşuda hakem
  Claude ve editör birer kez), Claude'un biçimi geçersiz yanıtları 3 (koşu 1'de 2, koşu 2'de 1). Son üçü kullanım
  hakkı harcadı.
- Yazarın karar süresi ölçülmedi: deneyde karar veren bir insan yoktu.

### Kararlar ve son metin

| Koşu | Kabul edilen madde | Yazar beklemeden düzelen | Yazar notuyla bekleyen | Yeni hata | Yazara soru | Boş alan | Kelime |
|---|---|---|---|---|---|---|---|
| 1 | 21 | 6 | 7 | 0 | 27 | 39 | 2448 |
| 2 | 22 | 8 | 4 | 1 | 72 | 44 | 3063 |
| 3 | 19 | 7 | 6 | 0 | 16 | 0 | 2343 |

"Yazara soru" son metindeki açıklamalı `[YAZAR: ...]` notlarının, "Boş alan" ise açıklamasız `[YAZAR]` alanlarının
sayısıdır (çoğu, düzelticinin eklediği tabloların boş hücreleri). İkisi de yazarın doldurması gereken yerdir: toplam
66, 116 ve 16. Bu sayfanın ilk hâlinde boş alanlar sayılmamıştı; panel de 0.12.4'e kadar son kabulde yalnızca
açıklamalı notları sayıyordu.

- **13 sorunun hiçbiri son metinlerde olduğu gibi kalmadı**, ama yaklaşık yarısı yazarın kararını bekliyor: amfi
  kapasitesi, kaporanın kaynağı, sponsor çekilirse ne yapılacağı gibi sorunların çözümünü düzeltici uydurmadı, sorunu
  metne yazıp yazara sordu. Her koşuda düzelenler: gider toplamı, ikram sayısı, yayın hızı, kitapçık sırası, dekanlık
  oranı.
- **Koşu 2'de 11. sorun yeni bir hataya dönüştü** (yukarıdaki 18 Mayıs).
- **Düzelticinin davranışı koşudan koşuya çok değişti.** Koşu 2'de yazara sorulmayan yerlerde kendi seçtiği tarihleri,
  saatleri ve bir atölye dağıtım kuralını yazdı; koşu 1 ve 3'te çoğu yeri yazara bıraktı. Üç koşuda da kendi
  seçimlerini raporunda saydı. Yazara bırakılan soru sayısı 16 ile 72, boş alanlarla birlikte doldurulacak yer sayısı 16
  ile 116 arasında değişti.
- Koşu 3'te reddedilen dört madde son metne girmedi.
- 821 kelimelik plan 2343 ile 3063 kelime arasına çıktı. Kabul edilen bir plan maddesine bağlanamayan değişiklik
  görmedik; ancak bu uzunlukta farkın her satırı tek tek denetlenmedi (ayrıntı kurallar dosyasında).

## İki örnek birlikte ne söylüyor?

| | Örnek 1: yedekleme notu | Örnek 2: düzenleme planı |
|---|---|---|
| Metin | 93 kelime, 7 sorun | 821 kelime, 13 sorun |
| Güçlü tek hakem | 7/7 (üçü de, her koşuda) | 12/13 ya da 13/13 |
| Yerel küçük model | 2–3/7, kritik 0 | 0–1/13, kritik 0 |
| Bütün hakemler birlikte | 7/7 | 13/13 |
| Editörün planı | 7/7 | 13/13 |
| Editörün elediği gerçek sorun | 0 | 0 |
| Yanlış alarm (hakemler / plan) | 1 / 0 | 2 / 0 |
| Hatalı düzeltme önerisi plana girdi mi? | 3 koşuda 0 | 3 koşuda 1 |
| Panelin süresi (en yavaş hakem + editör) | ortalama 252 sn | ortalama 486 sn |
| Güçlü tek hakemin süresi | ortalama 88–146 sn | ortalama 181–309 sn |

İki örnekte de aynı tablo çıktı: bu ayarlardaki güçlü modeller, içine bilerek hata konmuş bir metindeki hataların
neredeyse hepsini tek başına buluyor. Panelin ölçülebilen katkısı üç yerde kaldı: tek bir modelin sürekli kaçırdığı
tek tük sorun, anahtarda olmayan ek bulguların genişliği ve hatalı düzeltme önerilerinin çoğu kez ayıklanması. Zayıf
bir modelle çalışan biri için fark büyük; güçlü bir modelle çalışan biri için küçük ve pahalı.

## Panelin aynı kaldığı ya da daha kötü olduğu yerler

- **Bilinen sorun sayısı.** Kolay örnekte panel, güçlü tek modelle aynıydı: 7/7. Zor örnekte Gemini ile aynıydı
  (13/13), Codex ve Claude'dan bir sorun fazlaydı.
- **Süre ve çağrı.** Panel beş kat çağrı harcadı ve güçlü tek hakemin yaklaşık 1,5 ile 3 katı sürdü (ortalama 252 ve
  486 saniye).
- **Hatalı düzeltme önerisi son metne girdi.** Zor örneğin koşu 2'sinde editör, tatil gününün yerine yine tatil olan
  bir günü plana aldı; son metne yeni bir hata girdi.
- **Tartışmalı maddeler.** Kolay örnekte her planda bir, zor örnekte iki ya da üç tartışmalı madde vardı; editör
  çoğunu ayıklamadı, yalnızca derecelerini düşük tuttu.
- **Yazarın yükü.** Zor örnekte plan 21 ile 23 maddeydi; son metinlerde yazarı bekleyen 16 ile 116 soru ve boş alan
  kaldı ve metin üç katına çıktı. Bunların ne kadarının gerekli olduğunu bu ölçüm söylemez. 0.13.0'daki önlemle bu
  koşulardan biri yinelendi; sonuç bir sonraki bölümdedir.
- **Düzelticinin tutarsızlığı.** Aynı tür plan için bir koşuda çoğu kararı yazara bıraktı, başka bir koşuda tarihleri
  ve kuralları kendi seçti.
- **Editörün sayım hatası.** Kolay örnekte kendi notunda bulgu sayısını iki kez yanlış yazdı.

## Ek ölçüm: düzeltmede büyüme payı

22 Aralık 2026 · The AI Panel 0.13.0 · beş koşu, yalnızca düzeltici, gerçek model

Yukarıdaki ölçümde düzeltici 93 kelimelik notu 920 ile 1378 kelimeye, 821 kelimelik planı 2343 ile 3063 kelimeye
çıkarmıştı. 0.13.0 buna karşı iki şey ekledi: düzeltme istemine "her maddeyi yeten en küçük değişiklikle uygula"
kuralı ve her düzeltmeye bir kelime payı (kabul edilen madde başına 40 kelime; aşılırsa düzelticiden bir kez
sıkılaştırma istenir). Bu bölüm o önlemin gerçek modelle ilk ölçümüdür.

**Yöntem.** Örnek 1'in üç koşusu ve örnek 2'nin koşu 1'i kopyalandı ve düzeltmeden hemen önceki duruma geri alındı.
Hakem raporları, editörün planı ve kararlar aynı kaldı; yalnızca düzeltici (aynı model ve düşünme düzeyi:
`claude-opus-5-5`, `high`) 0.13.0 ile yeniden çağrıldı. Hakemler ve editör çağrılmadı. Böylece "önce" ve "şimdi"
aynı plan üzerinde karşılaştırılır; yine de aynı istemle iki çağrı aynı metni vermez.

| Koşu | Kabul edilen madde | İlk metin | Pay | Önce | Şimdi | Notlarla birlikte: önce → şimdi |
|---|---|---|---|---|---|---|
| Örnek 1, koşu 1 | 9 | 93 | 453 | 877 | 419 | 969 → 511 |
| Örnek 1, koşu 2 | 10 | 93 | 493 | 1275 | 488 | 1378 → 588 |
| Örnek 1, koşu 3 | 8 | 93 | 413 | 830 | 390 | 920 → 434 |
| Örnek 2, koşu 1 | 21 | 821 | 1661 | 1969 | 977 | 2448 → 1403 |

Sayılar kelimedir. Panel payı `[YAZAR: ...]` notlarını saymadan denetler; "Pay", "Önce" ve "Şimdi" sütunları bu
sayımladır. Son sütun notlar dahil bütün kelimelerdir; sayfanın önceki bölümlerindeki sayılar da böyledir.

- **Metin yaklaşık yarı yarıya kısaldı.** Notlarla birlikte 93 kelimelik not önce 9,9 ile 14,8 katına çıkmıştı, şimdi
  4,7 ile 6,3 katına; 821 kelimelik plan önce 3,0 katına çıkmıştı, şimdi 1,7 katına. Kısa bir metinde sekiz on madde
  kabul edilince metin yine birkaç katına çıkar: pay bunu yasaklamaz, madde başına 40 kelimeyle sınırlar.
- **Pay dört koşunun üçünde ilk çağrıda tutuldu.** Örnek 1'in koşu 3'ünde düzeltici payı 19 kelime aştı (432, pay
  413); panel uyardı, sıkılaştırma çağrısı metni 390 kelimeye indirdi ve korunan cümlelerin hiçbiri silinmedi. Örnek
  1'in öteki iki koşusunda metin payın hemen altında kaldı (419/453 ve 488/493): düzeltici payı hedef gibi kullandı.
- **Örnek 1'de sonuç değişmedi.** Üç koşuda da 7 bilinen sorunun 6'sı düzeldi, biri (hangi hizmetin durdurulacağı)
  yazar notuyla bekliyor; önceki ölçümle aynı. Yazara bırakılan soru sayısı 5 (önce 5 ya da 6).
- **Örnek 2'de düzeltici daha az şeyi kendisi düzeltti.** Önce 13 sorunun 6'sı yazar beklemeden düzelmişti, şimdi 3'ü
  (gider toplamı, kitapçık sırası, dekanlık oranı). İkram sayısı, yayın hızı ve 19 Mayıs için düzeltici bu kez
  yalnızca soru bıraktı: "150 kişi", "6 Mbps" ve "19 Mayıs Çarşamba" metinde duruyor, yanlarında birer yazar notu var.
  Önceki koşuda bunların üçünde de yanlış ifade düzeltilmiş, bilinmeyen kısım yazara sorulmuştu. Düzeltici bu maddeleri
  raporunda "yalnızca [YAZAR] notu" diye açıkça yazdı; panel yine "uygulandı" saydı. Pay burada belirleyici değildi
  (977 kelime, pay 1661); fark büyük olasılıkla istemdeki "en küçük değişiklik" ve "notun çevresine açıklama ekleme"
  kurallarından geliyor, ama tek koşu bunu ayırt etmeye yetmez. Bunun üzerine isteme bir kural eklendi ve koşu
  yinelendi; sonucu aşağıda.
- **Yazarın dolduracağı yer azaldı, notlar uzadı.** Örnek 2'de önce 27 soru ve 39 boş alan vardı (toplam 66); şimdi 20
  soru var, boş alan yok. Bu 20 notun içinde 426 kelime var; pay bunları saymaz.
- **Süre.** Düzeltici çağrısı 66 ile 151 saniye sürdü (aynı koşularda önce 97 ile 350 saniye); sıkılaştırma çağrısı
  buna 59 saniye ekledi.
- **0.13.0'ın tutarlılık denetimi örnek 1'in üç koşusunda da uyardı:** "metne 25 ile 32 yeni cümle eklendi, düzeltici
  bunları raporunda bildirmedi". Düzeltici madde başına bir cümle bildiriyor, kısa bir notu yeniden yazarken çok daha
  fazlasını ekliyor. Kısa metinde bu uyarı her koşuda çıktığı için ayırt edici değil. Örnek 2'de uyarı çıkmadı.

### İsteme eklenen kural: kesin yanlış metinde bırakılmaz

Örnek 2'deki sonuç üzerine düzeltme istemine bir kural daha eklendi (0.13.1): yazar bilgisi beklenen maddede de bilgi
gerektirmeyen kısım uygulanır; maddenin yanlış olduğunu gösterdiği ifade metinde olduğu gibi bırakılıp yanına yalnızca
not konmaz. Doğrusu taslaktan ya da maddeden çıkıyorsa yazılır, çıkmıyorsa ifadenin neden geçerli olmadığı tek cümleyle
yazılır. Örnek 2'nin koşu 1'i aynı plan ve kararlarla bir kez daha yinelendi.

| Örnek 2, koşu 1 | Kelime (pay 1661) | Notlarla birlikte | Yazar beklemeden düzelen | Yazar notuyla bekleyen | Yazara soru | Boş alan | Süre |
|---|---|---|---|---|---|---|---|
| Önce (pay ve kurallar yok) | 1969 | 2448 | 6 | 7 | 27 | 39 | 350 sn |
| 0.13.0 | 977 | 1403 | 3 | 10 | 20 | 0 | 123 sn |
| 0.13.1 (yeni kural) | 1281 | 1707 | 8 | 5 | 20 | 0 | 268 sn |

- **Düzeltici bu kez düzeltebileceğini düzeltti.** 13 sorunun 8'i yazar beklemeden düzeldi: gider toplamı (ikram
  yeniden hesaplanınca 340.600 TL, açık 28.600 TL), ikram sayısı (201 kişi, kapora 60.300 TL), yayın hızı ("5 Mbps
  yükleme hızı 6 Mbps bit hızını taşımaz"), kitapçık sırası, dekanlık oranı, gönüllü eğitiminin günü (5 Mayıs Çarşamba),
  evrak teslimi (20 Mayıs Perşembe) ve canlı yayının sorumlusu. Kalan 5'inde (amfi kapasitesi, atölye yeri, panel ile
  kapanışın çakışması, kaporanın kaynağı, sponsorun çekilmesi) sorun metne yazıldı, karar yazara soruldu. Yanlış ifadenin
  yanına yalnızca not konan yer kalmadı.
- **Metin paydan kısa kaldı, ama kuralsız koşudan uzun.** 1281 kelime (pay 1661); notlarla birlikte 821 kelimelik plan
  2,1 katına çıktı (kuralsız 1,7, önlemden önce 3,0 kat). Eklenenlerin başında bir nakit akışı tablosu ve bir gönüllü
  görev tablosu; ikisi de kabul edilen maddelerin istediği şeylerdi. Tablolardaki toplamlar yeniden hesaplandı, hata
  bulunmadı.
- **Düzeltici yine kendi seçimlerini yaptı ve raporunda saydı.** Üçü bilinen sorunlarla ilgili: canlı yayının
  sorumlusu olarak Selin'i, evrak teslimi için 20 Mayıs'ı, gönüllü eğitimi için 5 Mayıs Çarşamba'yı yazdı. Bunların
  doğrusu metinden kesin çıkmaz (Selin mi Deniz mi, tarih mi yanlış gün adı mı); kural düzelticiyi karar vermeye
  yöneltti. Üçünün de yanında yazara soru duruyor. Ayrıca kayıt saatini uzattı ve sponsor kararı için bir son tarih
  koydu.
- **Bedeli süre.** Çağrı 268 saniye sürdü; kuralsız koşunun iki katından fazla, önlemden önceki koşudan kısa.

Kural yalnızca örnek 2'nin bu koşusunda ölçüldü; örnek 1'in üç koşusu yeni kuralla yinelenmedi.

Bu ek ölçümün sınırları: beş koşu, tek düzeltici modeli, örnek 2'den aynı plan üzerinde ikişer tek koşu. Önceki ölçümde
düzelticinin davranışı koşudan koşuya çok değişmişti; örnek 2'deki farkların ne kadarının istemden, ne kadarının
rastlantıdan geldiği bilinmiyor. İstem kuralları ile pay birlikte ölçüldü, ayrı ayrı değil. Son metinler ikinci bir hakem turundan geçmedi,
içlerindeki komutlar denenmedi ve farkın her satırı tek tek denetlenmedi. Bilinen sorunların durumunu yine deneyi
yürüten yapay zekâ yardımcısı (Claude) puanladı.

Ham kayıtlar [kiyas/buyume/](../kiyas/buyume/) altındadır: her koşunun düzeltme istemi, düzeltme raporu, farkı ve son
metni; sayılar `sonuc.json` dosyasındadır. Yeni kuralla yapılan koşu `zor-1-kural` klasöründedir.

## Sınırlar

- **İki metin, ikisi de bilerek bozulmuş.** Güçlü modeller hataların neredeyse hepsini bulduğu için iki örnek de
  onları ayırt edemiyor (tavan etkisi). Zor örnek daha uzun ve hataları bölümler arasına dağılmış olsa da sonuç
  değişmedi. Yerleştirilen hatalar denetlenebilir türdendir (toplam, tarih, kapasite, çelişki); bir metnin yanlış
  kurulmuş bir savı, eksik bir kaynağı ya da alan bilgisi isteyen bir hatası bu ölçümde yoktur.
- **Zor örneği ve anahtarını değerlendirici yazdı.** Metin, cevap anahtarı ve puanlama aynı elden çıktı (Claude);
  hakemlerden biri ve editör de Claude ailesinden. Hangi hatanın "zor" olduğuna dair öngörü tutmadı: en zor sayılan
  bölümler arası hesapları üç model de buldu, ayırt eden tek şey bir takvim bilgisi oldu.
- **Üçer koşu.** Her örnek tek günde, aynı model sürümleriyle, yüksek düşünme düzeyleriyle yapıldı.
- **Kimi yok; bir koşuda Claude da yok.** Panel beş değil dört hakemle, zor örneğin koşu 1'inde üç hakemle çalıştı.
- **Zor örneğin koşuları kesintiye uğradı.** Kapalı oturum yüzünden hakem Claude ve editör sonradan çağrıldı. Öteki
  raporlar yeniden üretilmedi; süre ölçüleri kesintiyi içermez.
- **Tek değerlendirici, kısmen kör.** Puanlamayı deneyi yürüten yapay zekâ yardımcısı (Claude) yaptı. Kolay örnekte
  koşu 1, zor örnekte Claude'un raporları model adı bilinerek puanlandı; kalanı etiketlerle puanlandı (ayrıntı
  kurallar dosyalarında). Geçerli ek, yanlış alarm ve tartışmalı ayrımı yargı içerir.
- **"Tek model" panelin hakem istemiyle ölçüldü.** Bir sohbet penceresine serbest bir soruyla yapıştırılan metnin
  sonucu farklı olabilir. Claude'un biçimi geçersiz yanıtları da panelin biçim denetimine takıldı; sohbette o yanıt
  okunabilirdi.
- **Tek tur.** Son metinler ikinci bir hakem turundan geçmedi; içlerindeki komutlar ve yeni hesaplar denenmedi. Koşu
  2'deki 18 Mayıs hatasını ikinci bir turun yakalayıp yakalamayacağı bilinmiyor.
- **Editörün modeli.** Editör hakemlerden biriyle aynı aileden bir model. Editörün katkısı ile "farklı modellerin bir
  arada olması"nın katkısı birbirinden ayrılamıyor.

## Kendiniz denetleyin

Ham kayıtlar [kiyas/](../kiyas/) (örnek 1) ve [kiyas/zor/](../kiyas/zor/) (örnek 2) altındadır: her koşunun
istemleri, hakem raporları, editör kaydı, karar dosyası, düzeltme raporu, fark, son metin ve çağrı kayıtları. Bu
sayfadaki tabloları ham kayıtlardan ve puanlama dosyalarından yeniden hesaplamak için (kaynak depoda; model çağrılmaz):

```bash
python scripts/kiyas.py
```

```bash
python scripts/kiyas.py --veri kiyas/zor
```

Ölçümü kendi modellerinizle yinelemek için (kullanım hakkı harcar):

```bash
theaipanel new yedek --showcase
theaipanel review yedek --rubric genel --max-rounds 1
```

Sonra `tur-01/reviews/` altındaki raporları ve `tur-01/editor.md` dosyasını çalışma klasöründeki `cevap-anahtari.md`
ile karşılaştırın. Zor örnek pakette yoktur; kaynak depodan `kiyas/zor/ornek/` altındaki `metin.md` ve `brief.md`
dosyalarını alıp `theaipanel new plan --text metin.md` ile çalışma açın, çalışma klasöründeki `brief.md` yerine
örneğin görev tanımını koyun.
