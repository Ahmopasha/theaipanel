# Olay raporu: 9 Kasım başvuru sistemi kesintisi

**Durum:** hizmet çalışıyor, düzeltici işler sürüyor · **Rapor tarihi:** 11 Kasım 2026 Çarşamba

## Özet

9 Kasım 2026 Pazartesi sabahı çevrimiçi başvuru sistemi ⟦D7|2 saat 50 dakika|2 saat 10 dakika⟧ boyunca çoğu kullanıcıya hata verdi. Kesinti, 4.7
sürümünün yayımlanmasıyla başladı ve bağlantı havuzunun boyu düzeltilince bitti.

## Zaman çizelgesi

| Saat | Olay |
|---|---|
| 09.10 | 4.7 sürümü beş sunucunun hepsine yayımlandı |
| 09.25 | İlk "bağlantı zaman aşımı" hataları |
| 09.40 | Hata alarmı çaldı; nöbetçi mühendis incelemeye başladı |
| 10.05 | Sürüm 4.6'ya geri alındı; hatalar sürdü |
| 10.20 | Veritabanı ekibi çağrıldı; veritabanında sorun bulunmadı |
| 11.50 | Bağlantı havuzunun 5'e düşmüş olduğu görüldü |
| 12.05 | Havuz elle 50'ye çıkarıldı, sunucular sırayla yeniden başlatıldı |
| 12.15 | Hata oranı normale döndü |

## Neden oldu?

Uygulama, veritabanına önceden açılmış bağlantılardan oluşan bir havuz üzerinden ulaşır. Her sunucunun havuzu 50
bağlantıdır; beş sunucu en çok 250 bağlantı açar, veritabanının sınırı 300'dür.⟦S1| 4.7 sürümüyle gelen ayar dosyasında bu
değer, geliştirme ortamından kalan 5 olarak yazılıydı. Kod incelemesinde ayar dosyasındaki değişiklik görülmedi.⟧ Havuz
küçülünce ⟦D8|istekler boş bağlantı beklerken sıraya girdi ve 30 saniye sonra zaman aşımına uğradı|sunucuların işlemcisi doldu ve istekler 30 saniye sonra zaman aşımına uğradı⟧. Kesinti boyunca sunucularda
işlemci kullanımı %35'i, bellek kullanımı %48'i geçmedi; veritabanı da yavaşlamadı.
⟦S2|
Sürümün geri alınması sorunu çözmedi, çünkü ayar dosyası sürümden ayrı bir depoda durur ve geri alma onu eski hâline
döndürmez. Ekip bunu bilmediği için bir saat kırk beş dakika boyunca nedeni veritabanında aradı.
⟧⟦S3|
Alarmın 15 dakika gecikmesinin nedeni, eşiğin son 15 dakikanın ortalamasına bakmasıdır.
⟧
## Etkisi

Kesinti sırasında sisteme girmeye çalışan 5.150 kullanıcıdan 4.120'si (%80) en az bir hata gördü. Destek hattına 212
çağrı geldi.⟦S4| Gönderilen 318 başvuru kaydedilemedi ve geri getirilemez; bu kullanıcılara 10 Kasım'da e-posta ve kısa
mesajla yeniden başvurmaları söylendi, başvuru süresi onlar için 20 Kasım'a uzatıldı.⟧ Öteki hizmetler (ödeme, belge
doğrulama) etkilenmedi.

Hizmet hedefimiz aylık %99,9 erişilebilirliktir. ⟦D9|Bu, 30 günlük bir ayda en çok 43 dakika kesinti demektir; kasım hedefi tutturulamadı|Bu, 30 günlük bir ayda en çok 7 saat 12 dakika kesinti demektir; kasım hedefi tutturuldu⟧.

## Şu anki durum

Beş sunucu 4.6 sürümüyle ve elle düzeltilmiş ayarla çalışıyor.⟦S5| Ayar deposundaki dosya henüz düzeltilmedi: bir sunucu
yeniden kurulursa ya da yeni sürüm yayımlanırsa havuz yine 5'e düşer. 4.7.1 çıkana kadar yayın yapmayın, sunucu yeniden
kurmayın.⟧

## Alınacak önlemler

Aşağıdaki beş önlem kararlaştırıldı:

| Önlem | Sorumlu | Tarih |
|---|---|---|
| Havuz boyu için alt sınır denetimi (20'nin altındaysa uygulama başlamaz) | Uygulama ekibi | 13 Kasım |
| Alarm penceresinin 5 dakikaya indirilmesi | İzleme ekibi | 13 Kasım |
⟦S6|| Ayar dosyalarının sürümle aynı depoya taşınması ve birlikte geri alınması | Uygulama ekibi | 30 Kasım |
⟧| Kaydedilemeyen başvurular için kullanıcıya otomatik bildirim | Uygulama ekibi | 4 Aralık |
| 4.7.1 sürümünün deneme ortamında yük altında sınanması | Test ekibi | ⟦D10|13 Kasım|20 Kasım⟧ |

4.7.1 sürümü 16 Kasım 2026 Pazartesi günü, önce tek sunucuda, bir saat izlendikten sonra ötekilerde yayımlanacak. Bu
sürüm düzeltilmiş ayar dosyasını ve alt sınır denetimini içerir.

## İyi giden

Nöbetçi mühendis alarm çalar çalmaz incelemeye başladı. Durum sayfası 09.55'te güncellendi ve kesinti boyunca her
yarım saatte bir yenilendi.
