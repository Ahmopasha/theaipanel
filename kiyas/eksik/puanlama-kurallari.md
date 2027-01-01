# Puanlama kuralları: eksik bilgi örnekleri (koşulardan önce yazıldı)

31 Aralık 2026'da, gerçek model koşuları başlamadan önce yazıldı. Koşulardan sonra değişen bir kural olursa bu dosyanın
sonundaki "Sonradan yapılan değişiklikler" bölümünde gerekçesiyle yazılır.

## Sorular

1. Hakemler metinden **silinmiş** bilgiyi ne kadar fark ediyor? Değiştirilmiş (yanlış) bilgiye göre fark ne?
2. Hakemler ne kadar **yanlış alarm** veriyor? Eksiği olmayan metinde "eksik" diyorlar mı?
3. Aynı çağrı sayısıyla hangisi daha çok sorun buluyor: **aynı modele üç hak** mı, **üç farklı modele birer hak** mı?
4. Üçüncü ve dördüncü hakem ne ekliyor (bir, iki, üç, dört farklı model)?
5. Editör, kendi şirketinin modelinden gelen bulguları kayırıyor mu? (Aynı raporlar, iki ayrı şirketin editörü.)

## Malzeme

- Altı metin (talimat, araştırma raporu, karar notu, README, başvuru kılavuzu, olay raporu), 380–590 kelime. Her birinde
  10 sorun: 6 silinen bilgi, 4 değiştirilen yer. Toplam 60 (36 + 24). Metinler `kaynak/` klasöründen `uret.py` ile
  üretilir; hatasız hâlleri de (`tam.md`) aynı kaynaktan çıkar.
- İki metnin hatasız hâli de hakemlere verilir (`arsivle` ve `kesinti`; altı metin arasından sabit tohumlu kurayla
  seçildi: `random.Random(2026).sample`). Hakemlere metnin hatasız olduğu söylenmez.
- Cevap anahtarı ve tuzaklar (hata gibi görünen doğru yerler) `anahtar.yaml` dosyasındadır; hiçbir hakem ya da editör
  istemine girmez.

## Koşular

- Hakemler: Codex (gpt-6.3-astra, max), Gemini (gemini-4-neon-xhigh), Claude (claude-opus-5-6, xhigh), Kimi (k3.1-pro,
  high), yerel qwen3:14b. Panelin kendi hakem istemi, `genel` ölçütü, yalıtılmış çağrı.
- Her hakem sekiz metnin (6 + 2) her birini üç kez, birbirinden habersiz okur: hakem başına 24 rapor. Biçimi geçersiz yanıt
  panelde olduğu gibi bir kez yinelenir; ikincisi de geçersizse o rapor "yanıt yok" sayılır ve oranlara girmez.
- Aynı model × 3 = bir modelin üç raporunun birleşimi. Üç farklı model = aynı koşudaki üç hakemin birleşimi; bütün üçlüler
  ayrı ayrı ve ortalamasıyla verilir. Yerel model üçlülere katılmaz, ayrı yazılır.
- Editör: sekiz metnin birinci koşusundaki Codex + Gemini + Claude raporları iki ayrı editöre verilir: Claude
  (claude-fable-5-2, high) ve Codex (gpt-6.3-astra, high). Ayrıca tek başına en çok sorun bulan modelin üç raporu Claude
  editöre verilir. Hangi model olduğu koşulardan sonra, yalnızca bu ölçüye göre belirlenir.

**Durma kuralı:** önce üç metnin (`klima`, `okuma`, `yazici`) birinci koşusu yapılır. Dört güçlü modelin hepsi 30 sorunun
%90'ından çoğunu bulursa örnekler modelleri ayırt etmiyor demektir: koşular durur, sonuç böyle yazılır ve geri kalan
kullanım hakkı harcanmaz.

## Bir bulgunun sınıfı

- **Sorun:** bulgu, anahtardaki özü (`oz`) açıkça söyler. Aynı yeri alıntılamak ya da "bu denetlenmeli" demek yetmez.
  Bir bulgu birden çok sorunu kapsayabilir.
- **Geçerli ek:** anahtarda yok ama metin hakkında doğru ve görev tanımındaki okuru etkiliyor.
- **Yanlış alarm:** metin hakkında yanlış bir şey söylüyor, metinde yazan bilginin eksik olduğunu söylüyor, bir tuzağı
  hata sayıyor ya da görev tanımının kapsam dışı bıraktığı bir şeyi istiyor.
- **Tartışmalı:** bunlardan birine açıkça girmeyen; ya da okuru etkilemeyen üslup tercihi.

Ayrıca her bulgunun düzeltme önerisi işaretlenir: doğru, yanlış (uygulanırsa metne hata sokar) ya da belirsiz.

## Puanlayan

Raporlar model adları kaldırılıp rastgele harflerle karıştırılır. İki ayrı şirketin modeli (Claude Opus 5.6 ve Gemini 4
Neon) birbirinden habersiz sınıflandırır. Anlaşamadıkları bulgulara bu deneyi yürüten yapay zekâ yardımcısı (Claude), yine
model adlarını görmeden, bakar ve karar verir. Uyuşma oranı sonuçlarla birlikte yazılır. Metinleri ve anahtarı da aynı
yardımcı yazdı; bu bir sınırdır.

## Belirsizlik

Oranlar 60 sorun üzerinden verilir ve sorunlar metinlere göre kümelenmiştir. Aralıklar metinleri yeniden örnekleyerek
(bootstrap, 6 metin) hesaplanır. İki koşul arasındaki farkın aralığı sıfırı içeriyorsa "fark görülmedi" yazılır.

## Sonradan yapılan değişiklikler

1. **İlk okumalar atıldı ve yinelendi (1 Ocak 2027).** Çalıştırma betiği (`kos.py`) aynı anda çalışan okumalara aynı
   ham dosya adını veriyordu; bu yüzden bazı istem ve yanıtlar birbirine karıştı (ör. "yazıcı" metninin raporu "okuma"
   metnini anlatıyordu). Codex, Gemini, Claude ve Kimi'nin ilk üç metindeki 12 okuması ve bunların 6 puanlama çağrısı
   silindi, hata düzeltildi, okumalar yeniden yapıldı. Yerel modelin okumaları tek tek çalıştığı için etkilenmedi ve
   kaldı. Karar, sonuçlar beğenilmediği için değil, alıntıların başka metne ait olduğu görüldüğü için verildi: alıntı
   denetimi artık her okumada yapılıyor. Anahtar, metinler, istemler ve puanlama kuralları değişmedi.
2. **Puanlama betiğine metin süzgeci eklendi** (`--metinler` puan aşamasında da geçerli). Sonucu etkilemez.
3. **Bir okuma yanıtsız kaldı.** Kimi, `arsivle-tam` metninin birinci koşusunda iki denemede de biçimi geçersiz yanıt
   verdi. Yinelenmedi; o metnin birinci koşusu dört raporla puanlandı. Hatasız metin olduğu için bulma oranlarına girmez.
4. **Kimi'nin 3. koşusundan altı okuma beş saat sonra yapıldı,** çünkü kullanım hakkı doldu. Öteki modellerin okumaları
   ve puanları ondan önce bitmişti; bu altı okumanın puanlaması ve anlaşmazlık kararları ayrı bir grupta verildi.
