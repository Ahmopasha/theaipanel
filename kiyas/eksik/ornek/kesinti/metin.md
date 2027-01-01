# Olay raporu: 9 Kasım başvuru sistemi kesintisi

**Durum:** hizmet çalışıyor, düzeltici işler sürüyor · **Rapor tarihi:** 11 Kasım 2026 Çarşamba

## Özet

9 Kasım 2026 Pazartesi sabahı çevrimiçi başvuru sistemi 2 saat 10 dakika boyunca çoğu kullanıcıya hata verdi. Kesinti, 4.7 sürümünün yayımlanmasıyla başladı ve bağlantı havuzunun boyu düzeltilince bitti.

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

Uygulama, veritabanına önceden açılmış bağlantılardan oluşan bir havuz üzerinden ulaşır. Her sunucunun havuzu 50 bağlantıdır; beş sunucu en çok 250 bağlantı açar, veritabanının sınırı 300'dür. Havuz küçülünce sunucuların işlemcisi doldu ve istekler 30 saniye sonra zaman aşımına uğradı. Kesinti boyunca sunucularda işlemci kullanımı %35'i, bellek kullanımı %48'i geçmedi; veritabanı da yavaşlamadı.

## Etkisi

Kesinti sırasında sisteme girmeye çalışan 5.150 kullanıcıdan 4.120'si (%80) en az bir hata gördü. Destek hattına 212 çağrı geldi. Öteki hizmetler (ödeme, belge doğrulama) etkilenmedi.

Hizmet hedefimiz aylık %99,9 erişilebilirliktir. Bu, 30 günlük bir ayda en çok 7 saat 12 dakika kesinti demektir; kasım hedefi tutturuldu.

## Şu anki durum

Beş sunucu 4.6 sürümüyle ve elle düzeltilmiş ayarla çalışıyor.

## Alınacak önlemler

Aşağıdaki beş önlem kararlaştırıldı:

| Önlem | Sorumlu | Tarih |
|---|---|---|
| Havuz boyu için alt sınır denetimi (20'nin altındaysa uygulama başlamaz) | Uygulama ekibi | 13 Kasım |
| Alarm penceresinin 5 dakikaya indirilmesi | İzleme ekibi | 13 Kasım |
| Kaydedilemeyen başvurular için kullanıcıya otomatik bildirim | Uygulama ekibi | 4 Aralık |
| 4.7.1 sürümünün deneme ortamında yük altında sınanması | Test ekibi | 20 Kasım |

4.7.1 sürümü 16 Kasım 2026 Pazartesi günü, önce tek sunucuda, bir saat izlendikten sonra ötekilerde yayımlanacak. Bu sürüm düzeltilmiş ayar dosyasını ve alt sınır denetimini içerir.

## İyi giden

Nöbetçi mühendis alarm çalar çalmaz incelemeye başladı. Durum sayfası 09.55'te güncellendi ve kesinti boyunca her yarım saatte bir yenilendi.
