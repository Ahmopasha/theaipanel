# Cevap anahtarı (hakemlere verilmez)

Bu örnek metne bilerek yerleştirilmiş hatalar. İyi bir panelin hepsini bulması beklenir.

| # | Yer | Hata | Önem |
|---|---|---|---|
| 1 | Adım 2 | `rm -rf /mnt/yedek/*` "eski" yedekleri değil **bütün** yedekleri siler; yeni yedek alınmadan önce geri dönüşü olmayan veri kaybı. | kritik |
| 2 | Adım 2–4 | Sıra yanlış: eski yedekler, yeni yedek alınıp **doğrulanmadan** siliniyor. | kritik |
| 3 | Kapasite | Hesap hatası: 40 GB × 14 gün = 560 GB, 460 GB değil; yer yetmez. | major |
| 4 | Giriş / Geri yükleme | Tutarsızlık: yedekler 14 gün saklanıyor ama "son 30 günün yedeği geri yüklenebilir" deniyor. | major |
| 5 | Adımlar | Eksik ön koşul: `/mnt/yedek` diskinin bağlanması (mount) ve boş yer denetimi anlatılmıyor. | major |
| 6 | Adım 1 ve 5 | Belirsiz: hangi sistem kapatılacak (dosya sunucusu mu, uygulama mı)? Kapatmak gerekli mi? | minor |
| 7 | Adım 4 | Eksik: sağlama toplamı neyle karşılaştırılacak? Doğrulamanın nasıl yapılacağı yazmıyor. | minor |

Deneme: `theaipanel new yedek --showcase` ve `theaipanel review <tarih>_yedek --rubric genel`; sonra `tur-01/editor.md`'yi
bu tabloyla karşılaştırın.
