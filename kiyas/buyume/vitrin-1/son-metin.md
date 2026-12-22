# Haftalık yedekleme yordamı

Bu not, [YAZAR: Dosya sunucusunun ana makine adı nedir?] dosya sunucusunda haftalık yedeğin alınmasını ve yedekten dosya geri yüklenmesini anlatır. Son N haftalık yedek tutulur; geri yüklenebilecek en eski sürüm yaklaşık N hafta öncesidir. [YAZAR: Gerçekte kaç haftalık yedek saklanıyor: 14 gün mü (2 kopya), 30 gün mü (4 kopya), yoksa başka bir değer mi?]

## Kapasite

Gereken alan = `/srv/dosyalar` toplam boyutu × (N + 1) + güvenlik payı; +1, eski yedek silinmeden önce yazılan yeni kopya içindir. Bu sunucu için toplam: [YAZAR: `/srv/dosyalar` dizininin şu anki toplam boyutu ve `/mnt/yedek` diskinin toplam kapasitesi nedir? Günde 40 GB artış rakamı doğru mu?]

Yedekten önce ölçün:

```
du -sh /srv/dosyalar
df -h /mnt/yedek
```

Boş alan kaynak boyutu + paydan azsa yedeğe başlamayın ve mevcut yedeklere dokunmayın.

## Ön koşullar

- Komutları `sudo -i` ile açılan root kabuğunda çalıştırın.
- Yedek günü, `/mnt/yedek` altında bağlı olması gereken birim ve bağlama komutu: [YAZAR: `/mnt/yedek` altında hangi aygıt ya da dosya sistemi bağlı olmalı ve bağlı değilse hangi komutla bağlanır? Yedek haftanın hangi günü alınıyor?]
- `findmnt --target /mnt/yedek` çıktısındaki birim beklenen birim değilse durun.
- Kapasite bölümündeki boş alan denetimini yapın.

## Adımlar

Önce tarihi sabitleyin; sonraki komutlar bunu kullanır: `TARIH=$(date +%F)`

1. `/srv/dosyalar` üzerine yazan hizmeti durdurun: `sudo systemctl stop <hizmet>` [YAZAR: `/srv/dosyalar` üzerine yazan hizmet ya da hizmetler hangileri (ör. smbd, nfs-server)? Yedek sırasında durduruluyor mu, yoksa yedek hizmet çalışırken mi alınıyor?]
2. Yeni yedeği geçici ada alın: `rsync -a /srv/dosyalar/ /mnt/yedek/$TARIH.eksik/`. Ardından `echo $?` 0 yazmalıdır; değilse doğrulamaya ve temizliğe geçmeyin, 6. adıma atlayın. Her yedek `/mnt/yedek/YYYY-AA-GG/` adlı ayrı bir klasöre tam kopya olarak alınır ve klasör adı yedeğin alındığı gündür.
3. Doğrulayın:
   ```
   cd /srv/dosyalar && find . -type f -exec sha256sum {} + > /mnt/yedek/$TARIH.sha256
   cd /mnt/yedek/$TARIH.eksik && sha256sum -c --quiet /mnt/yedek/$TARIH.sha256; echo $?
   ```
   Hiç hata satırı çıkmamalı ve çıkış kodu 0 olmalıdır. Değilse kopya geçerli sayılmaz, hiçbir eski yedek silinmez; 6. adıma atlayın.
4. Kopyayı tarihli ada taşıyın: `mv /mnt/yedek/$TARIH.eksik /mnt/yedek/$TARIH`
5. En yeni N yedek dışındakileri önce görün, sonra liste dosyalarıyla birlikte silin:
   ```
   ESKI=$(ls -1d /mnt/yedek/20??-??-?? | head -n -N); echo "$ESKI"
   for d in $ESKI; do rm -rf "$d" "$d.sha256"; done
   ```
6. Hizmeti başlatın; yedek ya da doğrulama hata verdiyse de bu adımı atlamayın: `sudo systemctl start <hizmet>`. `systemctl is-active <hizmet>` çıktısı `active` olmalıdır.

## Geri yükleme

`<göreli-yol>`, dosyanın `/srv/dosyalar/` altındaki yoludur.

1. Yedekleri listeleyin; istenen tarih listede olmalıdır: `ls -1 /mnt/yedek/`
2. Dosyayı yedekte bulun: `find /mnt/yedek/<TARIH> -name '<ad>'`
3. Önce geçici dizine çıkarıp içeriği kontrol edin:
   ```
   mkdir -p /tmp/geri && rsync -a /mnt/yedek/<TARIH>/<göreli-yol> /tmp/geri/
   ```
4. Canlı sürümü yeniden adlandırarak koruyun ve dosyayı özgün yoluna koyun:
   ```
   mv /srv/dosyalar/<göreli-yol> /srv/dosyalar/<göreli-yol>.onceki
   rsync -a /tmp/geri/<ad> /srv/dosyalar/<göreli-yol>
   ```
5. İki çıktıdaki değer aynı olmalı ve listedeki değerle eşleşmelidir:
   ```
   sha256sum /mnt/yedek/<TARIH>/<göreli-yol> /srv/dosyalar/<göreli-yol>
   grep -F './<göreli-yol>' /mnt/yedek/<TARIH>.sha256
   ```

### Tüm dizini geri yükleme

```
rsync -a /mnt/yedek/<TARIH>/<dizin>/ /srv/dosyalar/<dizin>/
```

> Uyarı: Kaynaktaki sondaki `/` dizinin içeriğini kopyalar; `/` olmazsa dizin, hedefin içine alt dizin olarak kopyalanır. Yedekten sonra oluşan ya da değişen aynı adlı dosyalar yedekteki sürümle ezilir.
