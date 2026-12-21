# Haftalık yedekleme yordamı

Bu not, dosya sunucusunun yedeklerinin nasıl alınacağını anlatır. Yedek haftada bir, [YAZAR: Yedek hangi gün ve saatte alınıyor; elle mi, zamanlanmış görevle mi?] alınır ve 14 gün saklanır [YAZAR: Gerçek saklama süresi 14 gün mü, 30 gün mü?]; bu yüzden temizlikten sonra `/mnt/yedek/` altında 3 tarihli yedek klasörü (bu haftanın, 7 gün öncesinin ve 14 gün öncesinin yedeği) bulunur.

## Kapasite

Eski yedekler ancak yeni yedek doğrulandıktan sonra silindiği için yedek diskinde bir süre saklanan yedeklerin hepsi ve yeni yedek birlikte bulunur. Gereken alanı şöyle hesaplayın:

gerekli alan ≈ (saklanan yedek sayısı + 1) × `/srv/dosyalar` boyutu + büyüme payı

14 günlük saklamada bu, 4 tam kopya ile büyüme payı demektir. Büyüme payını hesaplarken sunucunun günde yaklaşık 40 GB veri ürettiğini göz önünde bulundurun.

Son ölçüm tarihi, `/srv/dosyalar`'ın ölçülen boyutu ve `/mnt/yedek`'in toplam kapasitesi: [YAZAR: `/srv/dosyalar`'ın güncel boyutu ve `/mnt/yedek`'in toplam kapasitesi nedir? 'Günde 40 GB' net büyüme mi, yoksa değişen veri mi? Her yedeğin tam kopya olması mı isteniyor?]

Güncel değerleri kendiniz şu komutlarla ölçün:

```
du -sh /srv/dosyalar
df -h /mnt/yedek
```

Boş alan kaynak boyutundan küçükse yedeğe başlamayın. Bu kontrol her yedekten önce "Ön koşullar" bölümünde yapılır.

Alan yetmiyorsa rsync'in `--link-dest` seçeneği kullanılabilir: bu seçenekle yeni yedekte değişmemiş dosyalar bir önceki yedeğe sabit bağlantı (hard link) olarak yazılır ve yalnızca değişen dosyalar yer kaplar.

## Ön koşullar

- Bütün komutları root yetkisiyle çalıştırın: önce `sudo -i` ile root kabuğu açın ve tüm adımları aynı kabukta sürdürün.
- `/mnt/yedek`, yedeklerin yazıldığı [YAZAR: `/mnt/yedek` nedir (hangi aygıt ya da ağ paylaşımı) ve bağlı değilse hangi komutla bağlanır?] bağlama noktasıdır. Bağlı olduğunu `findmnt /mnt/yedek` ile kontrol edin; çıktının `SOURCE` sütununda bu aygıt ya da paylaşım görünmelidir. Çıktı boşsa `/mnt/yedek` bağlı değildir: durun, yukarıdaki komutla bağlayın ve `findmnt /mnt/yedek` kontrolünü tekrarlayın.
- Boş alanı kontrol edin: `df -h /mnt/yedek` çıktısındaki `Avail` değerini `du -sh /srv/dosyalar` çıktısıyla karşılaştırın. Boş alan bir tam kopyaya yetmiyorsa durun ve yedeğe başlamayın.
- Herhangi bir adım hata verirse hiçbir şeyi silmeyin ve hizmeti yeniden başlatın (Adımlar, 5. adım).

## Adımlar

1. "Ön koşullar" bölümündeki kontrolleri yapın. Ardından hedef klasörü bir kez değişkene atayın; sonraki bütün komutlar bu değişkeni kullanır:

   ```
   HEDEF=/mnt/yedek/$(date +%F)
   ```

2. Hizmeti durdurun:

   ```
   sudo systemctl stop <hizmet>
   ```

   [YAZAR: Yedek sırasında durdurulması gereken hizmet ya da hizmetlerin systemd adı nedir? Yoksa sunucunun gerçekten kapatılıp başka bir ortamdan yedek alınması mı kastediliyor?]

   Kesinti, kopyanın ve sağlama toplamı listesinin değişmeyen aynı veriden üretilmesi, böylece yedeğin tutarlı ve doğrulanabilir olması için gerekir; hizmet 2. adımdan 5. adıma kadar, yani kopyalama ve doğrulama süresince kapalı kalır [YAZAR: Kesinti genellikle ne kadar sürüyor?].

3. Yedeği geçici `.kismi` adıyla alın ve rsync'in çıkış kodunu hemen kontrol edin:

   ```
   rsync -a /srv/dosyalar/ "$HEDEF.kismi/"
   echo $?
   ```

   Çıktı `0` olmalıdır. Başka bir sayı görürseniz durun, hiçbir şeyi silmeyin ve 5. adıma geçip hizmeti yeniden başlatın.

4. Sağlama toplamı listesini üretin ve kopyayı bu listeyle doğrulayın:

   ```
   cd /srv/dosyalar && find . -type f -exec sha256sum {} + > "$HEDEF.sha256"
   cd "$HEDEF.kismi" && sha256sum -c --quiet "$HEDEF.sha256" && echo DOGRULANDI
   ```

   Beklenen çıktı yalnızca `DOGRULANDI` satırıdır. `FAILED` içeren bir satır görürseniz yedek tamamlanmış sayılmaz: klasör `.kismi` adıyla kalır, eski yedekler silinmez; 5. adıma geçip hizmeti yeniden başlatın.

   Liste hizmet durdurulmuşken üretilmelidir ve yedeğin yanında `/mnt/yedek/YYYY-AA-GG.sha256` dosyası olarak saklanır; geri yükleme doğrulaması bu listeyi kullanır.

   Yalnızca `DOGRULANDI` gördüyseniz yedeği tarihli adına çevirin:

   ```
   mv "$HEDEF.kismi" "$HEDEF"
   ```

5. Hizmeti başlatın ve çalıştığını doğrulayın:

   ```
   sudo systemctl start <hizmet>
   systemctl status <hizmet>
   ```

   `status` çıktısında `active (running)` görmelisiniz. Bir adım hata verirse de hizmeti yeniden başlatın.

6. Eski yedekleri en son temizleyin.

   **Doğrulama başarısızsa ya da rsync hata verdiyse hiçbir şeyi silmeyin.** Bu adımı yalnızca 3. adımda `0`, 4. adımda `DOGRULANDI` gördüyseniz ve `mv` başarılı olduysa uygulayın.

   Önce saklama süresini aşan klasörleri listeleyin:

   ```
   esik=$(date -d '14 days ago' +%F)
   for d in /mnt/yedek/????-??-??; do [[ $(basename "$d") < $esik ]] && echo "$d"; done
   ```

   Listede yalnızca 14 günden eski tarihler varsa ve bugünün klasörü yoksa aynı döngüyü silme komutuyla çalıştırın:

   ```
   for d in /mnt/yedek/????-??-??; do [[ $(basename "$d") < $esik ]] && rm -rf -- "$d" "$d.sha256"; done
   ```

## Geri yükleme

`/mnt/yedek/` altında yalnızca yedek alınan tarihlere ait klasörler vardır; mevcut yedekleri `ls /mnt/yedek/` ile listeleyin. Normalde 3 tarihli klasör (bu haftanın, 7 gün öncesinin ve 14 gün öncesinin yedeği) ve her birinin yanında aynı adlı bir `.sha256` dosyası görürsünüz.

İlk kez yedek alıyorsanız yedekten hemen sonra bir dosya ile aşağıdaki adımları izleyerek deneme geri yüklemesi yapın.

### Tek dosyayı geri yükleme

1. Mevcut tarihleri listeleyip birini seçin:

   ```
   ls /mnt/yedek/
   ```

2. Dosyayı yedekte bulun. Yedekteki yol, `/srv/dosyalar/` altındaki yolla aynıdır; örneğin `/srv/dosyalar/yol/dosya` yedekte `/mnt/yedek/YYYY-AA-GG/yol/dosya` olarak durur:

   ```
   ls -l /mnt/yedek/YYYY-AA-GG/yol/dosya
   ```

3. Asıl konumda dosya varsa önce koruyun:

   ```
   cp -a /srv/dosyalar/yol/dosya /srv/dosyalar/yol/dosya.eski
   ```

4. Geri yükleyin:

   ```
   rsync -a /mnt/yedek/YYYY-AA-GG/yol/dosya /srv/dosyalar/yol/dosya
   ```

5. Doğrulayın:

   ```
   sha256sum /mnt/yedek/YYYY-AA-GG/yol/dosya /srv/dosyalar/yol/dosya
   grep ' ./yol/dosya$' /mnt/yedek/YYYY-AA-GG.sha256
   ls -l /mnt/yedek/YYYY-AA-GG/yol/dosya /srv/dosyalar/yol/dosya
   ```

   İlk komuttaki iki özet ve `grep` çıktısındaki özet aynı olmalıdır. `ls -l` çıktısında geri yüklenen dosyanın sahibi ve izinleri yedektekiyle aynı olmalıdır.

### Tüm dizini geri yükleme

1. Hizmeti durdurun: `sudo systemctl stop <hizmet>`.
2. Yedeği önce geçici bir dizine açın ve sağlama toplamı listesiyle karşılaştırın:

   ```
   rsync -a /mnt/yedek/YYYY-AA-GG/ /srv/geri-yukleme/
   cd /srv/geri-yukleme && sha256sum -c --quiet /mnt/yedek/YYYY-AA-GG.sha256 && echo DOGRULANDI
   ```

   Kaynak yolun sonundaki `/` işareti klasörün kendisini değil içeriğini kopyalar; işaret olmadan hedefin içinde ayrıca bir `YYYY-AA-GG` klasörü oluşur.

3. Yalnızca `DOGRULANDI` gördüyseniz içeriği asıl yerine kopyalayın:

   ```
   rsync -a /srv/geri-yukleme/ /srv/dosyalar/
   ```

4. Hizmeti başlatın ve `systemctl status <hizmet>` ile çalıştığını doğrulayın.
