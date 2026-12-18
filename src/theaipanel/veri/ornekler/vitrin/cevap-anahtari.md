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

## Bilerek konmamış ama metinde bulunan sorunlar

Aşağıdakiler örneğe bilerek yerleştirilmedi; gerçek modellerle yapılan ölçümde (0.12.3.2) hakemler buldu ve elle
denetlenince gerçek oldukları görüldü. Yukarıdaki yedi sorunun yerine geçmezler; bir hakem bunlardan birini bulduysa
yanlış alarm saymayın.

| # | Yer | Sorun | Önem |
|---|---|---|---|
| E1 | Geri yükleme | Tarif komutsuz ve yanıltıcı: tarih klasörünü `/srv/dosyalar/` altına kopyalamak iç içe bir klasör oluşturur ya da güncel dosyaları ezer; tek dosyanın nasıl geri yükleneceği anlatılmıyor. | kritik |
| E2 | Geri yükleme | Görev tanımındaki kalite çıtası geri yüklenen dosyanın doğrulanmasını istiyor; metinde böyle bir adım yok. | major |
| E3 | Kapasite / Adım 3 | `rsync -a` her seferinde tam kopya alır; gereken alan günlük yeni veriyle değil, kaynağın toplam boyutu ve saklanan kopya sayısıyla hesaplanır. | major |
| E4 | Başlık / bütün metin | Başlık haftalık yedek diyor, metin günlük birimlerle konuşuyor ("günde 40 GB", "14 gün", "ilgili günün klasörü"); kaç yedek bulunacağı anlaşılmıyor. | major |
| E5 | Giriş | Sunucuyu tanımayan okur için sunucunun adı ve yedeğin hangi gün alınacağı yazılmamış. | minor |
| E6 | Adım 3 | `rsync` doğrudan tarihli klasöre yazıyor; yarım kalan kopya tamamlanmış yedek sanılabilir. | minor |

Bir düzeltme önerisine de dikkat edin: eski yedekleri `find /mnt/yedek -mtime +14` ile silmek güvenli değildir.
`rsync -a` hedef klasörün değişiklik zamanını kaynaktan kopyalar; yeni alınan yedek "eski" görünüp silinebilir.
Silinecek yedekler klasör adındaki tarihe göre seçilmelidir. Ölçümün tamamı:
https://github.com/Ahmopasha/theaipanel/blob/main/docs/tek-model-ve-panel.md

Deneme: `theaipanel new yedek --showcase` ve `theaipanel review <tarih>_yedek --rubric genel`; sonra `tur-01/editor.md`'yi
bu tabloyla karşılaştırın.
