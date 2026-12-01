# Haftalık yedekleme yordamı

Bu not, dosya sunucusunun yedeklerinin nasıl alınacağını anlatır. Yedekler 14 gün saklanır.

## Kapasite

Sunucu günde yaklaşık 40 GB yeni veri üretir. 14 günlük yedek için toplam 460 GB alan yeterlidir.

## Adımlar

1. Sistemi kapatın.
2. Eski yedekleri silmek için `rm -rf /mnt/yedek/*` komutunu çalıştırın.
3. Yeni yedeği `rsync -a /srv/dosyalar/ /mnt/yedek/$(date +%F)/` komutuyla alın.
4. Yedeğin sağlama toplamını `sha256sum` ile doğrulayın.
5. Sistemi yeniden başlatın.

## Geri yükleme

Gerektiğinde son 30 günün herhangi bir yedeği geri yüklenebilir. Geri yükleme için ilgili günün klasörünü
`/srv/dosyalar/` altına kopyalamanız yeterlidir.
