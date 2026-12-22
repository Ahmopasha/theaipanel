# Haftalık yedekleme yordamı

Bu not, dosya sunucusunun yedeklerinin nasıl alınacağını anlatır. Yedek haftada bir [YAZAR: Yedek hangi gün ve saatte alınıyor; elle mi, zamanlanmış görevle mi?] alınır ve 14 gün [YAZAR: Gerçek saklama süresi 14 gün mü, 30 gün mü?] saklanır; `/mnt/yedek/` altında 3 tarihli klasör bulunur.

## Kapasite

Sunucu günde yaklaşık 40 GB yeni veri üretir. Gerekli alan ≈ (saklanan yedek sayısı + 1) × `/srv/dosyalar` boyutu + büyüme payı, yani 4 tam kopya. Son ölçüm: [YAZAR: `/srv/dosyalar`'ın güncel boyutu ve `/mnt/yedek`'in toplam kapasitesi nedir?]. Alan yetmiyorsa rsync'in `--link-dest` seçeneği değişmeyen dosyaları sabit bağlantıyla paylaşır.

## Ön koşullar

- Komutları root olarak çalıştırın: `sudo -i`.
- `/mnt/yedek` yedeklerin yazıldığı bağlama noktasıdır [YAZAR: `/mnt/yedek` hangi aygıttır ve hangi komutla bağlanır?]. `findmnt /mnt/yedek` bu aygıtı göstermiyorsa durun ve bağlayın.
- `df -h /mnt/yedek` boş alanını `du -sh /srv/dosyalar` boyutuyla karşılaştırın; bir tam kopyaya yetmiyorsa durun.

## Adımlar

Hizmet, tutarlı kopya ve doğrulanabilir sağlama toplamı için kopyalama ve doğrulama boyunca durur.

1. Ön koşulları kontrol edin ve hedefi atayın: `HEDEF=/mnt/yedek/$(date +%F)`.
2. Hizmeti durdurun: `sudo systemctl stop <hizmet>` [YAZAR: Yedek sırasında durdurulacak hizmetin systemd adı nedir?].
3. Kopyalayın: `rsync -a /srv/dosyalar/ "$HEDEF.kismi/"`, sonra `echo $?` 0 yazmalı; değilse durun.
4. Doğrulayın; çıktı yalnızca `DOGRULANDI` olmalı:
   ```
   cd /srv/dosyalar && find . -type f -exec sha256sum {} + > "$HEDEF.sha256"
   cd "$HEDEF.kismi" && sha256sum -c --quiet "$HEDEF.sha256" && echo DOGRULANDI && mv "$HEDEF.kismi" "$HEDEF"
   ```
   `FAILED` satırı varsa yedek tamamlanmamıştır: klasör `.kismi` kalır, eski yedekler silinmez.
5. Hizmeti başlatıp doğrulayın: `sudo systemctl start <hizmet>`, `systemctl status <hizmet>`. Bir adım hata verirse de hizmeti başlatın.
6. Eski yedekleri temizleyin; doğrulama başarısızsa ya da rsync hata verdiyse hiçbir şeyi silmeyin. Önce listeleyin:
   ```
   esik=$(date -d '14 days ago' +%F)
   for d in /mnt/yedek/????-??-??; do [[ $(basename "$d") < $esik ]] && echo "$d"; done
   ```
   Liste doğruysa aynı döngüyü `echo "$d"` yerine `rm -rf -- "$d" "$d.sha256"` ile çalıştırın.

## Geri yükleme

Yalnızca yedek alınan tarihlerin klasörleri vardır (3 adet). İlk yedekten hemen sonra bir dosyayla deneme yapın.

1. `ls /mnt/yedek/` ile tarihleri listeleyip birini seçin.
2. Dosyayı bulun: `ls -l /mnt/yedek/YYYY-AA-GG/yol/dosya`. Yol, `/srv/dosyalar/` altındakiyle aynıdır.
3. Asıl konumda dosya varsa koruyun: `cp -a /srv/dosyalar/yol/dosya /srv/dosyalar/yol/dosya.eski`.
4. Geri yükleyin: `rsync -a /mnt/yedek/YYYY-AA-GG/yol/dosya /srv/dosyalar/yol/dosya`.
5. Doğrulayın: `sha256sum /mnt/yedek/YYYY-AA-GG/yol/dosya /srv/dosyalar/yol/dosya` iki aynı özet vermeli, özet `grep ./yol/dosya /mnt/yedek/YYYY-AA-GG.sha256` satırıyla eşleşmeli; sahip ve izinler için `ls -l /srv/dosyalar/yol/dosya`.

### Tüm dizini geri yükleme

Hizmeti durdurun. Yedeği önce geçici bir dizine açın: `rsync -a /mnt/yedek/YYYY-AA-GG/ /srv/geri/`. `cd /srv/geri && sha256sum -c --quiet /mnt/yedek/YYYY-AA-GG.sha256` ile karşılaştırın, sonra `rsync -a /srv/geri/ /srv/dosyalar/` ile aktarıp hizmeti başlatın. Kaynak yolun sonundaki `/`, klasörü değil içeriğini kopyalar.
