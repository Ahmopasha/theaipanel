# Eksik bilgiyi kim fark ediyor? Altı metin, 60 sorun

1 Ocak 2027 · The AI Panel 0.14.0 · altı metin, üçer okuma, beş model, gerçek çağrılar

Bir metinde yazan yanlışı bulmak kolaydır; yazmayan şeyi fark etmek zordur. [Önceki ölçümümüz](tek-model-ve-panel.md)
yalnızca yazılı hataları sayıyordu ve güçlü modeller neredeyse hepsini buluyordu. Bu ölçümde metinlerden bilgi **sildik**
ve dört soruya baktık: modeller eksik bilgiyi fark ediyor mu, ne kadar yanlış alarm veriyorlar, aynı modele üç kez
sormak mı yoksa üç farklı modele birer kez sormak mı daha iyi, editör kendi şirketinin modelini kayırıyor mu?

## Kısa sonuç

- **Güçlü bir model tek başına sorunların %92–97'sini buldu** (Codex, Gemini, Claude). Kimi %82'de, bu bilgisayarda
  çalışan qwen3:14b %13'te kaldı.
- **Silinen bilgi daha zor fark ediliyor, ama yine büyük ölçüde fark ediliyor.** Üç güçlü model yanlış bilginin
  %96–100'ünü, eksik bilginin %89–96'sını buldu. Kimi'de fark büyük: %96'ya karşı %72.
- **Üç farklı model, aynı modele üç kez sormaktan ortalama 4 puan iyi.** Ama en iyi model (Gemini) üç kez okuyunca 60
  sorunun 60'ını buldu. Hangi modelin metninizde en iyi olacağını önceden bilmiyorsanız farklı modeller daha güvenli.
- **En büyük kazanç ikinci modelde:** 1 modelden 2'ye +5 puan, 2'den 3'e +2, 3'ten 4'e +1.
- **Güçlü modeller az yanlış alarm veriyor** (dört beş raporda en çok bir), ama hatasız metinde de susmuyorlar: rapor
  başına dokuz on bir bulgu yazıyorlar.
- **Editör kimsenin bulgusunu dışarıda bırakmadı.** İki ayrı editör de üç hakemin bütün bulgularını plana aldı.

## Ne yapıldı

- **Altı metin:** nöbet talimatı, araştırma raporu, satın alma notu, README, burs kılavuzu, kesinti raporu (378–532
  kelime). Her birinden altı bilgi silindi, dört bilgi yanlışıyla değiştirildi: 36 eksik, 24 yanlış, toplam 60 sorun.
  Silinen yerin izi (boş satır, yarım cümle) bırakılmadı. Örnek: talimat "4 numaralı kabini kapatmayın" cümlesini
  yitirdi; o kabinde telefon ve yangın alarm hattı var.
- **İki hatasız metin:** aynı metinlerden ikisinin bozulmamış hâli, yanlış alarmı ölçmek için. Hangileri olacağı
  kurayla seçildi.
- **Hakemler:** Codex, Gemini, Claude, Kimi ve bu bilgisayarda çalışan qwen3:14b. Her biri her metni üç kez, birbirinden
  habersiz okudu. Panelin kendi istemi ve yalıtımı kullanıldı.
- **Kurallar koşulardan önce yazıldı** ([puanlama-kurallari.md](../kiyas/eksik/puanlama-kurallari.md)); sonradan
  yapılan değişiklikler aynı dosyanın sonunda gerekçesiyle durur.
- **Puanlama kör yapıldı:** raporlar model adları silinip karıştırıldı; Claude ve Gemini birbirinden habersiz
  puanladı. 1187 bulgunun 1114'ünde (%94) aynı sınıfı verdiler; ayrıldıkları bulgulara deneyi yürüten
  yapay zekâ yardımcısı (Claude), yine model adlarını görmeden, karar verdi.

## Hakemler tek başına

<!-- tablo:model -->
| Hakem | Bulduğu sorun | Silinen bilgi | Değiştirilen bilgi | Kritik | Geçerli ek / rapor | Yanlış alarm / rapor | Yanlış düzeltme önerisi | Süre (ortanca) |
|---|---|---|---|---|---|---|---|---|
| Codex (gpt-6.3-astra, max) | **%92** | %89 | %96 | %100 | 4,11 | 0 | 0/162 | 115 sn |
| Gemini (gemini-4-neon-xhigh) | **%97** | %96 | %99 | %100 | 3,44 | 0,22 | 1/161 | 227 sn |
| Claude (claude-opus-5-6, xhigh) | **%96** | %93 | %100 | %99 | 4,5 | 0,11 | 0/169 | 65 sn |
| Kimi (k3.1-pro, high) | **%82** | %72 | %96 | %86 | 0,72 | 0,06 | 0/134 | 141 sn |
| Yerel qwen3:14b | **%13** | %11 | %17 | %18 | 0,44 | 0,67 | 4/25 | 80 sn |
<!-- /tablo -->

"Geçerli ek", anahtarda olmayan ama metinde gerçekten bulunan eksik ya da hatadır. "Yanlış düzeltme önerisi",
uygulanırsa metne yeni hata sokacak öneridir. Dört abonelikli modelin 626 önerisinden biri böyleydi: bekleme süresinin
yazmadığını doğru saptadı, ama yerine dayanaksız bir süre ("1 dakika") önerdi; doğrusu en az 5 dakikaydı.

Silinen bilginin izi üç türlüydü: metnin başka bir yeri onu ele veriyor (ör. toplam tutmuyor), görev tanımı onu istiyor
ya da yalnızca alan bilgisi gerekiyor. Codex, Gemini ve Claude görev tanımının istediği bilgilerin hepsini, metnin ele
verdiklerinin %91–97'sini buldu. Alan bilgisi isteyenlerde Codex ile Claude %72'de, Gemini %89'da kaldı.

### Hatasız metinde ne oldu?

<!-- tablo:temiz -->
| Hakem | Rapor | Bulgu / rapor | Yanlış alarm / rapor |
|---|---|---|---|
| Codex (gpt-6.3-astra, max) | 6 | 9 | 0 |
| Gemini (gemini-4-neon-xhigh) | 6 | 11,2 | 0,17 |
| Claude (claude-opus-5-6, xhigh) | 6 | 10,7 | 0 |
| Kimi (k3.1-pro, high) | 5 | 4 | 0 |
| Yerel qwen3:14b | 6 | 3,2 | 1,5 |
<!-- /tablo -->

Codex, Gemini ve Claude hatasız metinde de susmuyor. Abonelikli dört modelin bu iki metindeki 205 bulgusunun 170'i
"geçerli ek", 34'ü tartışmalı, yalnızca 1'i yanlış alarmdı. Yani söyledikleri çoğunlukla doğru; ama 205 bulgunun 37'sini
"kritik" diye işaretlediler. **Bulgu sayısı da önem derecesi de metnin ne kadar kötü olduğunu göstermez.** Panelden "artık
söyleyecek bir şey yok" demesini beklemeyin; ne zaman duracağınıza siz karar verin.

## Aynı modele üç kez mi, üç farklı modele birer kez mi?

<!-- tablo:duzen -->
| Düzen | Bulunan sorun | %95 aralık | Silinen bilgi | Kritik | Yanlış alarm (toplam) |
|---|---|---|---|---|---|
| Bir model, bir okuma (ortalama) | **%92** | %87–%96 | %88 | %96 | 0,1 |
| 2 farklı model, birer okuma (ortalama) | **%96** | %93–%99 | %95 | %100 | 0,19 |
| 3 farklı model, birer okuma (ortalama) | **%98** | %95–%100 | %97 | %100 | 0,29 |
| 4 farklı model, birer okuma (ortalama) | **%99** | %97–%100 | %98 | %100 | 0,39 |
| Aynı model, üç okuma (ortalama) | **%94** | %91–%97 | %91 | %97 | 0,29 |
| Codex × 3 | **%93** | %90–%97 | %92 | %100 | 0 |
| Gemini × 3 | **%100** | %100–%100 | %100 | %100 | 0,67 |
| Claude × 3 | **%97** | %93–%100 | %94 | %100 | 0,33 |
| Kimi × 3 | **%85** | %78–%93 | %78 | %88 | 0,17 |
| Codex + Gemini + Claude | **%99** | %97–%100 | %98 | %100 | 0,33 |
| Codex + Gemini + Kimi | **%98** | %94–%100 | %97 | %100 | 0,28 |
| Codex + Claude + Kimi | **%97** | %93–%100 | %94 | %100 | 0,17 |
| Gemini + Claude + Kimi | **%98** | %95–%100 | %97 | %100 | 0,39 |
| Codex + Gemini | **%98** | %94–%100 | %97 | %100 | 0,22 |
| Codex + Claude | **%97** | %93–%100 | %94 | %100 | 0,11 |
| Codex + Kimi | **%92** | %88–%97 | %90 | %100 | 0,06 |
| Gemini + Claude | **%98** | %95–%100 | %97 | %100 | 0,33 |
| Gemini + Kimi | **%97** | %93–%100 | %96 | %100 | 0,28 |
| Claude + Kimi | **%96** | %91–%99 | %93 | %99 | 0,17 |
<!-- /tablo -->

<!-- tablo:fark -->
| Karşılaştırma | Fark (puan) | %95 aralık |
|---|---|---|
| 3 farklı model eksi aynı model × 3 | 4,2 | 2,5 ile 5,6 |
| 2 farklı model eksi 1 farklı model | 4,8 | 2,7 ile 6,5 |
| 3 farklı model eksi 2 farklı model | 1,6 | 0,7 ile 2,5 |
| 4 farklı model eksi 3 farklı model | 1 | 0,1 ile 1,8 |
<!-- /tablo -->

Aralıklar altı metin yeniden örneklenerek hesaplandı. Yerel model bu tabloda yok.

- **Farklı modeller ortalamada kazandı**, çünkü aynı model ikinci ve üçüncü okumada çoğunlukla aynı şeyi gözden
  kaçırıyor. Codex üç okumada %92'den %93'e, Kimi %82'den %85'e çıktı.
- **En iyi model bu kuralın dışında kaldı.** Gemini üç okumada 60 sorunun hepsini buldu; en iyi üçlü (Codex, Gemini,
  Claude) ortalama %99'da kaldı. Aradaki fark bir sorundan az, yani bu ölçümde ayırt edilemez.
- **Kritik sorunlarda iki model yetti:** iki farklı güçlü modelin birlikte kaçırdığı kritik sorun neredeyse yok.

## Editör ne yaptı?

Her metnin ilk okumasındaki Codex, Gemini ve Claude raporları iki ayrı editöre verildi: biri Claude (claude-fable-5-2),
biri Codex (gpt-6.3-astra). Claude editör ayrıca en iyi tek modelin (Gemini) üç raporunu birleştirdi.

- **Hiçbir şey kaybolmadı.** Hakemlerin bulduğu 59 sorunun 59'u iki editörün planına da girdi; Gemini'nin üç raporundaki
  60 sorunun 60'ı da.
- **Plana girende kayırma görülmedi.** İki editör de Claude'un 115, Gemini'nin 102, Codex'in 97 bulgusunun hepsini aldı.
- **Önem derecesinde küçük bir soru işareti var.** İki editör de en çok Claude'un bulgularını yükseltti (Claude editör 36,
  Codex editör 46 kez); demek ki bu, editörün şirketinden değil bulgulardan geliyor. Ama Claude editör başka hakemlerin
  önemini 18 kez, Claude'unkini 1 kez düşürdü; Codex editör neredeyse hiç düşürmedi. Maddeler yine plandaydı, yalnızca
  sıraları etkilenmiş olabilir.
- **Editör eleme de yapmadı.** Raporlarda az sayıda olan yanlış alarm çoğunlukla doğru bir bulguyla aynı maddede
  birleşti. Bu yüzden bu ölçüm editörün süzgecini sınamıyor; süzgecin işe yaradığı ve yaramadığı örnekler
  [önceki sayfada](tek-model-ve-panel.md).
- **Farklı modeller daha çok ek bulgu getirdi.** Üç farklı modelin planında 56, aynı modelin üç raporundan çıkan planda
  44 geçerli ek madde vardı (sekiz metinde toplam).

İki editörün planlarındaki maddeler, kaç hakemin bulduğuna göre:

<!-- tablo:hakem-sayisi -->
| Maddeyi bulan | Madde | Bilinen sorun | Geçerli ek | Tartışmalı | Yanlış alarm | İşe yarayan |
|---|---|---|---|---|---|---|
| 1 hakem | 57 | 8 | 26 | 22 | 1 | %60 |
| 2 hakem | 61 | 16 | 39 | 6 | 0 | %90 |
| 3 hakem | 145 | 95 | 48 | 2 | 0 | %99 |
<!-- /tablo -->

Üç hakemin de bulduğu madde neredeyse her zaman işe yarıyor. Ama tek hakemin bulduğu maddelerin de %60'ı işe yarıyordu;
bilinen sorunlardan bazıları yalnızca orada. Bu yüzden kartta sayı yazıyor, ama hiçbir madde bu sayıya göre elenmiyor.

Editörün bulguların önem derecesini nasıl değiştirdiği:

<!-- tablo:kayma -->
| Editör | Bulgunun sahibi | Önemi yükseltilen | Değişmeyen | Düşürülen |
|---|---|---|---|---|
| Claude | Claude | 36 | 78 | 1 |
| Claude | Codex | 12 | 73 | 12 |
| Claude | Gemini | 6 | 90 | 6 |
| Codex | Claude | 46 | 69 | 0 |
| Codex | Codex | 19 | 78 | 0 |
| Codex | Gemini | 14 | 87 | 1 |
<!-- /tablo -->

## Bunun üzerine panelde ne değişti? (0.14.0)

- **Tek hakem hazır ayarı** eklendi: kısa ve basit metinde güçlü tek model çoğu sorunu buluyor.
- **Yerel model varsayılan panelden çıktı.** Metnin bilgisayardan çıkmaması gerektiğinde bilerek seçilecek bir
  seçenek.
- **Kartta maddeyi kaç hakemin bulduğu yazıyor**, ama tek hakemin bulduğu madde elenmiyor.
- **Küçük maddelerden önce ayraç var.** Bir plan ortalama 16 madde tutuyor; bilinen sorunların %80'i ilk 8, %95'i ilk
  12 maddede. Önemlilere karar verdikten sonra kalanları toplu düğmeyle geçebilirsiniz.

Düşünülüp eklenmeyenler:

- Düzeltme önerilerini ikinci bir modele doğrulatmak: 626 öneriden yalnızca biri metne hata sokacaktı.
- Editörü başka şirketten seçmeye zorlamak: plana giren maddelerde kayırma görülmedi.
- Yazara sorulan soruları sınırlamak: maddelerin dörtte üçü yazardan bilgi istiyor, metinde gerçekten eksik olan da
  çoğunlukla bu bilgi.

## Sınırlar

- **Tavan etkisi yine var.** Güçlü modeller sorunların çoğunu bulduğu için aralarındaki farklar birkaç soruna dayanır.
- **Metinleri, anahtarı ve son kararları aynı yapay zekâ yardımcısı (Claude) yazdı.** Hakemlerden, editörlerden ve
  puanlayanlardan biri de Claude. Puanlayanların ayrıldığı bulgulardaki kararlar
  [hakemlik.yaml](../kiyas/eksik/hakemlik.yaml) dosyasındadır.
- **Altı metin, hepsi Türkçe ve kısa.** Uzun bir tezde ya da İngilizce metinde sonuç farklı olabilir.
- **Düşünme düzeyleri eşit değil:** her model kendi en yüksek ya da ona yakın düzeyiyle çalıştı; ucuz ayarlar ölçülmedi.
- **Görev tanımları ayrıntılıydı.** Okuru ve başarısızlık ölçütünü yazmayan bir görev tanımıyla eksikler daha zor görünür.
- **Düzeltme yapılmadı.** Ölçüm hakemlerin ve editörün raporunda bitiyor.
- **Editörün üç rapordan okuduğu yalnızca birinci koşudur.** İkinci ve üçüncü koşular editöre verilmedi.
- **Bir okuma yanıtsız kaldı** (Kimi, hatasız metinlerden biri); yinelenmedi.

## Kendiniz denetleyin

Metinler, anahtar, bütün raporlar ve puanlar [kiyas/eksik/](../kiyas/eksik/) altındadır. Tabloları yeniden hesaplamak
için (model çağrılmaz):

```bash
python kiyas/eksik/sonuc.py
```

Raporların ve editör planının panelin karar adımında nasıl göründüğüne bakmak için (model çağrılmaz; `klima` yerine
öteki metinlerin adı da yazılabilir):

```bash
python scripts/kiyas_ac.py klima
```

Ölçümü kendi aboneliklerinizle yinelemek kullanım hakkı harcar; önce kaç çağrı yapılacağını gösterir, `--evet` demeden
başlamaz:

```bash
python kiyas/eksik/kos.py hakem
```
