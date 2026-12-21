# Haftalık yedekleme yordamı

Bu not, `<ana makine adı>` dosya sunucusunda haftalık yedeğin nasıl alınacağını ve yedekten bir dosyanın nasıl
geri yükleneceğini anlatır. [YAZAR: Dosya sunucusunun ana makine adı nedir?] Son N haftalık yedek tutulur;
geri yüklenebilecek en eski sürüm yaklaşık N hafta öncesidir. [YAZAR: Gerçekte kaç haftalık yedek saklanıyor:
14 gün mü (2 kopya), 30 gün mü (4 kopya), yoksa başka bir değer mi?]

## Kapasite

Her yedek, `/srv/dosyalar` dizininin tam kopyasıdır. Yeni yedek, eski yedekler silinmeden önce yazıldığı için
diskte bir an N + 1 kopya birlikte bulunur. Bu yüzden gereken alan şöyle hesaplanır:

> gereken alan = `/srv/dosyalar` toplam boyutu × (N + 1) + güvenlik payı

Güvenlik payı, bir sonraki yedeğe kadar beklenen büyümedir: 7 gün × günlük artış (günde yaklaşık 40 GB ise 280 GB).

Bu sunucu için gereken toplam alan: `<kaynak boyutu>` × (N + 1) + 280 GB = `<toplam>` GB.
[YAZAR: `/srv/dosyalar` dizininin şu anki toplam boyutu ve `/mnt/yedek` diskinin toplam kapasitesi nedir?
Günde 40 GB artış rakamı doğru mu?]

Her yedekten önce kaynağın boyutunu ve hedefteki boş alanı ölçün:

```sh
sudo du -sh /srv/dosyalar
df -h /mnt/yedek
```

**Durma kuralı:** `df` çıktısındaki boş alan (`Avail`), `du` ile ölçülen kaynak boyutu + güvenlik payından azsa
yedeğe başlamayın ve mevcut yedeklere dokunmayın; durumu sorumluya bildirin.

## Ön koşullar

- Komutlar root yetkisi ister; aşağıdaki komutlarda `sudo` yazılıdır. Bütün adımları aynı terminal oturumunda
  çalıştırın, yoksa 1. adımda tanımlanan `TARIH` değişkeni kaybolur.
- Yedek haftada bir, `<gün>` günü alınır.
- `/mnt/yedek` altında `<aygıt ya da dosya sistemi>` bağlı olmalıdır. Bağlı değilse `<bağlama komutu>` ile bağlayın.
  [YAZAR: `/mnt/yedek` altında hangi aygıt ya da dosya sistemi bağlı olmalı ve bağlı değilse hangi komutla bağlanır?
  Yedek haftanın hangi günü alınıyor?]
- Bağlamayı denetleyin:

  ```sh
  findmnt --target /mnt/yedek
  ```

  `SOURCE` sütunu yukarıdaki beklenen birimle aynı olmalı ve `TARGET` sütunu `/mnt/yedek` olmalıdır. Eşleşmiyorsa
  (ör. `TARGET` olarak `/` görünüyorsa, yani yedek diski bağlı değilse) durun; yedeğe başlamayın.
- Kapasite bölümündeki boş alan denetimini yapın ve durma kuralına uyun.

## Adımlar

1. Yedeğin tarihini sabitleyin ve `/srv/dosyalar` üzerine yazan hizmeti durdurun:

   ```sh
   TARIH=$(date +%F)
   sudo systemctl stop <hizmet>
   ```

   [YAZAR: `/srv/dosyalar` üzerine yazan hizmet ya da hizmetler hangileri (ör. smbd, nfs-server)? Yedek sırasında
   durduruluyor mu, yoksa yedek hizmet çalışırken mi alınıyor?]

   Sonraki bütün komutlar bu `TARIH` değerini kullanır; böylece yedek gece yarısını geçse de klasör adı değişmez.

2. Yeni yedeği geçici bir ada alın ve rsync çıkış kodunu denetleyin:

   ```sh
   sudo rsync -a /srv/dosyalar/ /mnt/yedek/$TARIH.eksik/
   echo $?
   ```

   Her yedek `/mnt/yedek/YYYY-AA-GG/` adlı ayrı bir klasöre tam kopya olarak alınır ve klasör adı yedeğin alındığı
   gündür. Kopya, doğrulama geçene kadar `.eksik` uzantılı adda kalır; böylece yarım kalan kopya geçerli yedek gibi
   görünmez.

   `echo $?` çıktısı `0` olmalıdır. Değilse doğrulamaya ve temizliğe geçmeyin; 5. adıma giderek hizmeti yeniden
   başlatın.

3. Yedeği doğrulayın. Önce kaynakta sağlama toplamı listesini üretin, sonra bu listeyi yedek klasöründe denetleyin:

   ```sh
   sudo sh -c "cd /srv/dosyalar && find . -type f -exec sha256sum {} + > /mnt/yedek/$TARIH.sha256"
   sudo sh -c "cd /mnt/yedek/$TARIH.eksik && sha256sum -c --quiet /mnt/yedek/$TARIH.sha256"
   echo $?
   ```

   Başarı ölçütü: ikinci komut hiç hata satırı yazmaz ve `echo $?` çıktısı `0` olur. Denetim başarısızsa kopya geçerli
   sayılmaz ve hiçbir eski yedek silinmez; 5. adıma giderek hizmeti yeniden başlatın. Liste dosyası
   (`/mnt/yedek/$TARIH.sha256`) yedekle birlikte saklanır; geri yüklemede de kullanılır.

4. Doğrulama geçtiyse kopyayı tarihli adına taşıyın:

   ```sh
   sudo mv /mnt/yedek/$TARIH.eksik /mnt/yedek/$TARIH
   ```

5. Hizmeti yeniden başlatın ve çalıştığını denetleyin:

   ```sh
   sudo systemctl start <hizmet>
   systemctl is-active <hizmet>
   ```

   Çıktı `active` olmalıdır. Yedek ya da doğrulama hata verse bile bu adımı mutlaka uygulayın; hizmet durdurulmuş
   hâlde bırakılmamalıdır.

6. Eski yedekleri temizleyin. Bu adımı yalnızca 3. adımdaki doğrulama geçtiyse ve 4. adımdaki taşıma yapıldıysa
   uygulayın; doğrulama başarısızsa hiçbir eski yedek silinmez.

   ```sh
   ls -1d /mnt/yedek/20??-??-??
   ```

   Klasörler tarih sırasıyla listelenir. En yeni N klasör (bunların en yenisi bugünkü `$TARIH`) korunur. Silinecekleri,
   yani en yeni N klasörün dışında kalanları ekranda görün:

   ```sh
   ls -1d /mnt/yedek/20??-??-?? | head -n -N
   ```

   Bu listede bugünkü `$TARIH` klasörü görünüyorsa durun. Görünmüyorsa listedeki her klasörü ve ona ait liste
   dosyasını adıyla silin:

   ```sh
   sudo rm -rf -- /mnt/yedek/<ESKİ_TARIH> /mnt/yedek/<ESKİ_TARIH>.sha256
   ```

## Geri yükleme

Geri yüklenebilecek yedekler, girişte belirtilen son N haftalık yedektir. Aşağıda `<TARIH>` geri yüklenecek
yedeğin tarihi, `<göreli yol>` dosyanın `/srv/dosyalar/` altındaki yoludur (ör. `muhasebe/rapor.xlsx`).

### Tek dosyayı geri yükleme

1. Mevcut yedekleri listeleyin ve istediğiniz tarihin var olduğunu görün:

   ```sh
   ls -1 /mnt/yedek/
   ```

   Yalnızca `YYYY-AA-GG` biçimindeki klasörler geçerli yedektir; `.eksik` uzantılı klasörler doğrulanmamış
   kopyadır, geri yüklemede kullanmayın.

2. Dosyayı yedekte bulun:

   ```sh
   sudo find /mnt/yedek/<TARIH> -name '<ad>'
   ```

   Çıktıdaki yolun `/mnt/yedek/<TARIH>/` sonrasındaki kısmı `<göreli yol>` değeridir.

3. Dosyayı önce geçici bir dizine çıkarın ve içeriğin beklediğiniz sürüm olduğunu kontrol edin:

   ```sh
   sudo mkdir -p /tmp/geri-yukleme
   sudo rsync -a /mnt/yedek/<TARIH>/<göreli yol> /tmp/geri-yukleme/
   ls -l /tmp/geri-yukleme/
   ```

4. Canlıdaki mevcut sürümü yeniden adlandırarak koruyun ve dosyayı özgün göreli yoluna koyun (dosya canlıda artık
   yoksa ilk komutu atlayın):

   ```sh
   sudo mv /srv/dosyalar/<göreli yol> /srv/dosyalar/<göreli yol>.geri-yukleme-oncesi
   sudo rsync -a /mnt/yedek/<TARIH>/<göreli yol> /srv/dosyalar/<göreli yol>
   ```

5. Geri yüklenen dosyayı doğrulayın:

   ```sh
   sudo sha256sum /mnt/yedek/<TARIH>/<göreli yol> /srv/dosyalar/<göreli yol>
   grep -F '  ./<göreli yol>' /mnt/yedek/<TARIH>.sha256
   ```

   İlk komutun yazdığı iki değer birbirinin aynı olmalı ve ikinci komutun yazdığı, yedek alınırken saklanan değerle
   de eşleşmelidir. Eşleşmiyorsa geri yükleme geçerli değildir; `.geri-yukleme-oncesi` uzantılı dosyayı eski adına
   döndürün.

### Tüm dizini geri yükleme

```sh
sudo mv /srv/dosyalar/<dizin> /srv/dosyalar/<dizin>.geri-yukleme-oncesi
sudo rsync -a /mnt/yedek/<TARIH>/<dizin>/ /srv/dosyalar/<dizin>/
sudo sh -c "cd /srv/dosyalar && grep -F '  ./<dizin>/' /mnt/yedek/<TARIH>.sha256 | sha256sum -c --quiet"
```

> **Uyarı — sondaki `/`:** Kaynak yolun sonundaki `/` (`<dizin>/`) dizinin *içeriğini* kopyalar. `/` konmazsa rsync
> hedefin içine ikinci bir `<dizin>` klasörü açar (`/srv/dosyalar/<dizin>/<dizin>/`).

> **Uyarı — ezilme riski:** Dizini mevcut dizinin üzerine geri yüklerseniz, yedekten sonra değişen dosyalar yedekteki
> eski sürümleriyle ezilir; yedekten sonra oluşturulan dosyalar ise geri yüklenen dosyalarla karışır. Bu yüzden
> mevcut dizini önce yukarıdaki gibi yeniden adlandırın; yedekten sonra oluşan dosyalara gerekirse
> `<dizin>.geri-yukleme-oncesi` içinden ulaşın.
