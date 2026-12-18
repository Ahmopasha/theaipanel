# Haftalık yedekleme yordamı

Bu not, dosya sunucusunun yedeklerinin nasıl alınacağını anlatır. Yedek haftada bir kez alınır ve 14 gün saklanır; her temizlikten sonra diskte üç yedek kalır (en yeni yedek ile ondan 7 ve 14 gün önceki yedekler). [YAZAR: Gerçek saklama süresi hangisi (14 gün mü, 30 gün mü) ve haftalık yedek hangi gün, hangi saatte alınıyor?]

## Ön koşullar

- **Sunucu, bağlantı ve yetki:** [YAZAR: Sunucunun ana makine adı nedir, ona nasıl bağlanılıyor ve yedeği alacak kişi hangi hesap ya da grup yetkisiyle çalışmalı?] Bu hesabın `sudo` yetkisi olmalıdır.
- **Durdurulacak hizmet:** `/srv/dosyalar/` dizinine yazan hizmet; aşağıdaki komutlarda `<hizmet>` yazan yere bu hizmetin adını koyun. [YAZAR: `/srv/dosyalar/` dizinine yazan hizmet(ler)in systemd adı nedir (ör. smbd, nfs-server) ve yedek sırasında gerçekten durdurulmaları gerekiyor mu?]
- **Yedek günü:** Haftalık yedek, girişte belirtilen gün ve saatte alınır; saklama süresi 14 gündür.
- **Yedek diski:** `/mnt/yedek` dizinine bağlı disk. [YAZAR: `/mnt/yedek` altında hangi aygıt ya da dosya sistemi (aygıt adı, etiket veya UUID) görünmeli ve bu disk `/etc/fstab` içinde tanımlı mı?]

## Kapasite

Yedek diskinde gereken alan şöyle hesaplanır:

gereken alan = (K + B) × (N + 1) × 1,2

- **K:** `sudo du -sh /srv/dosyalar` komutunun gösterdiği kaynak boyutu.
- **B:** Bir sonraki yedeğe kadar beklenen büyüme. Sunucu günde yaklaşık 40 GB yeni veri üretir; yedek haftalık olduğundan B = 7 × 40 GB = 280 GB.
- **N:** Saklanan yedek sayısı: 3 (bkz. giriş). "+1", eski yedekler yeni yedek doğrulandıktan sonra silindiği için yeni kopyanın bir süre eskilerle aynı anda diskte durmasından gelir.
- **1,2:** Yaklaşık %20 pay.

Buna göre gereken alan = (K + 280 GB) × 4 × 1,2 = (K + 280 GB) × 4,8 olur. Bu değer yedek diskinin toplam kapasitesinden büyükse yordamı uygulamayın. [YAZAR: `/srv/dosyalar/` dizininin şu anki toplam boyutu ve yedek diskinin toplam kapasitesi nedir? 'Günde 40 GB' net büyüme mi, yoksa değişen veri miktarı mı?]

## Adımlar

Bu bölümdeki komutlar `sudo` ile çalıştırılır. Adımları sırayla ve hepsini aynı terminal oturumunda uygulayın; sonraki komutlar önceki adımlarda tanımlanan değişkenleri kullanır.

### 1. Ön kontrol

Yedeğin adında kullanılacak tarihi yordamın başında bir kez değişkene alın; böylece yordam gece yarısını aşsa da ad değişmez:

```bash
TARIH=$(date +%F); echo $TARIH
```

Beklenen çıktı: bugünün tarihi, ör. `2026-12-18`. Oturum koparsa yeniden bağlandıktan sonra aynı tarihi elle verin (ör. `TARIH=2026-12-18`).

Yedek diskinin bağlı olduğunu denetleyin:

```bash
findmnt /mnt/yedek
```

Beklenen çıktı: `TARGET` sütununda `/mnt/yedek`, `SOURCE` sütununda Ön koşullar'da belirtilen yedek diski. Komut hiçbir şey yazmazsa disk bağlı değildir ve yedek ana diske yazılır; kopyalamaya geçmeyin. Disk `/etc/fstab` içinde tanımlıysa şu komutla bağlayın, ardından `findmnt` komutunu yineleyin:

```bash
sudo mount /mnt/yedek
```

Başarı ölçütü: komut hata vermez ve `findmnt /mnt/yedek` yedek diskini gösterir. Disk yine görünmüyorsa yordamı burada durdurun.

Boş alanı kaynak boyutuyla karşılaştırın:

```bash
df -h /mnt/yedek
```

Beklenen çıktı: `Avail` sütununda yedek diskindeki boş alan.

```bash
sudo du -sh /srv/dosyalar
```

Başarı ölçütü: `df` çıktısındaki `Avail` değeri, `du` çıktısındaki boyutun en az 1,2 katıdır (%20 pay). Değilse yordamı burada durdurun; henüz hiçbir şey değiştirilmedi.

### 2. Hizmeti durdur

Yedek sırasında dosyalar değişmesin diye `/srv/dosyalar/` dizinine yazan hizmeti (bkz. Ön koşullar) durdurun:

```bash
sudo systemctl stop <hizmet>
```

Başarı ölçütü: komut hata vermeden biter; `systemctl status <hizmet>` çıktısında `Active: inactive (dead)` görünür.

### 3. Yedek al

Önce önceki başarısız bir denemeden kalmış geçici klasör olup olmadığına bakın:

```bash
ls -a /mnt/yedek/
```

Beklenen çıktı: tarihli yedek klasörleri ve `.sha256` dosyaları. Çıktıda `.gecici-` ile başlayan bir klasör ya da dosya varsa bu, yarım kalmış bir denemedir: adlarını açıkça yazarak silin ve kopyayı aşağıdaki komutla baştan alın, ör.:

```bash
sudo rm -rf /mnt/yedek/.gecici-2026-12-11 /mnt/yedek/.gecici-2026-12-11.sha256
```

Başarı ölçütü: `ls -a /mnt/yedek/` çıktısında `.gecici-` ile başlayan bir ad kalmaz.

Kopyayı önce aynı diskte geçici bir klasöre alın:

```bash
sudo rsync -a /srv/dosyalar/ /mnt/yedek/.gecici-$TARIH/; echo $?
```

Başarı ölçütü: hata iletisi yoktur ve son satır `0` olur. Değilse yedek başarısızdır: hizmeti başlatın (5. adım) ve temizlik adımına geçmeyin.

### 4. Doğrula

Hizmet hâlâ durdurulmuşken kaynaktaki tüm dosyaların özet listesini göreli yollarla üretin ve yedeğin yanına kaydedin:

```bash
cd /srv/dosyalar && sudo find . -type f -exec sha256sum {} + | sudo tee /mnt/yedek/.gecici-$TARIH.sha256 > /dev/null
```

Başarı ölçütü: komut çıktı vermeden biter.

Listeyi yedek klasöründe denetleyin:

```bash
cd /mnt/yedek/.gecici-$TARIH && sudo sha256sum -c --quiet /mnt/yedek/.gecici-$TARIH.sha256; echo $?
```

Başarı ölçütü: `sha256sum` hiçbir şey yazmaz ve tek çıktı `0` satırıdır (çıkış kodu 0). Eksik dosya (`No such file or directory`) ya da uyuşmayan özet (`FAILED`) bildiren bir satır varsa veya son satır `0` değilse yedek başarısız sayılır: yedeğe nihai ad vermeyin, hizmeti başlatın (5. adım) ve temizlik adımına geçmeyin.

Doğrulama geçtiyse yedeğe nihai adını verin. O tarihli klasör zaten varsa (ör. aynı gün ikinci çalıştırma) üzerine yazılmaz; yeni kopya saat ekli ayrı bir ad alır:

```bash
AD=$TARIH; [ -e /mnt/yedek/$AD ] && AD=$TARIH-$(date +%H%M); echo $AD
```

Beklenen çıktı: `2026-12-18` ya da saat ekli `2026-12-18-1430` gibi bir ad.

```bash
sudo mv /mnt/yedek/.gecici-$TARIH /mnt/yedek/$AD && sudo mv /mnt/yedek/.gecici-$TARIH.sha256 /mnt/yedek/$AD.sha256
```

Başarı ölçütü: komut hata vermeden biter.

```bash
ls -1 /mnt/yedek/
```

Beklenen çıktı: listede yeni yedeğin klasörü (`$AD`) ve `$AD.sha256` dosyası görünür.

### 5. Hizmeti başlat

```bash
sudo systemctl start <hizmet>
```

Başarı ölçütü: komut hata vermeden biter.

```bash
systemctl status <hizmet>
```

Beklenen çıktı: `Active: active (running)` satırı.

### 6. Eski yedekleri temizle

Bu adıma yalnızca 4. adımdaki doğrulama başarılıysa ve yeni yedek nihai adını aldıysa geçin; doğrulama başarısızsa hiçbir şey silmeyin. En az bir doğrulanmış yedek her zaman diskte kalmalıdır. Silinecek yedekleri klasör adındaki tarihe göre seçin; klasörlerin değişiklik zamanına (`find -mtime`) güvenmeyin, çünkü `rsync -a` hedef klasörün değişiklik zamanını kaynağınkine eşitler.

Önce yedek diskinin hâlâ bağlı olduğunu denetleyin:

```bash
findmnt /mnt/yedek
```

Beklenen çıktı: 1. adımdaki yedek diski. Komut hiçbir şey yazmazsa ya da başka bir aygıt gösterirse durun.

```bash
ls -1 /mnt/yedek/
```

Beklenen çıktı: tarihli yedek klasörleri ve `.sha256` dosyaları.

Saklama süresine (14 gün, bkz. giriş) göre eşik tarihi hesaplayın:

```bash
ESIK=$(date -d '14 days ago' +%F); echo $ESIK
```

Beklenen çıktı: 14 gün önceki tarih.

Adı eşik tarihten eski olan yedekleri ekrana yazdırın:

```bash
ls -1 /mnt/yedek/ | grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2}' | awk -v e="$ESIK" '$0 < e'
```

Beklenen çıktı: yalnızca adı eşik tarihten eski olan klasörler ve bunların `.sha256` dosyaları. Listeyi kontrol edin: bugünün klasörü (`$AD`) listede varsa durun ve hiçbir şey silmeyin. Liste boşsa silinecek yedek yoktur.

Listedeki her yedeği, klasörü ve `.sha256` dosyasıyla birlikte, adını açıkça yazarak tek tek silin, ör.:

```bash
sudo rm -rf /mnt/yedek/2026-11-27 /mnt/yedek/2026-11-27.sha256
```

Başarı ölçütü: ardından çalıştırılan `ls -1 /mnt/yedek/` çıktısında yeni yedek ve saklama süresi içindeki yedekler görünür, silinenler görünmez.

## Geri yükleme

Yedek diskinde yalnızca yedek alınan tarihlerin klasörleri bulunur; istenen tarihte bir klasör yoksa ondan önceki en yakın tarihli klasörü seçin. Yalnızca nihai adlı klasörler (`2026-12-11` ya da `2026-12-11-1430` biçiminde) geçerli yedektir; `.gecici-` ile başlayan klasörler yarım kalmış kopyalardır ve geri yüklemede kullanılmaz.

### Tek dosya geri yükleme

Aşağıdaki komutlar örnek olarak `2026-12-11` tarihli yedekteki `/srv/dosyalar/projeler/rapor.odt` dosyasını geri yükler; tarihi ve yolu kendi durumunuza göre değiştirin.

**1. Mevcut yedekleri listeleyin:**

```bash
ls -1 /mnt/yedek/
```

Beklenen çıktı: tarihli yedek klasörleri ve `.sha256` dosyaları.

**2. Dosyayı önce geçici bir yere alın:**

```bash
mkdir -p /tmp/geri && sudo rsync -a /mnt/yedek/2026-12-11/projeler/rapor.odt /tmp/geri/
```

Başarı ölçütü: komut hata vermeden biter ve `/tmp/geri/rapor.odt` oluşur.

**3. Doğrulayın:**

```bash
sudo sha256sum /mnt/yedek/2026-12-11/projeler/rapor.odt /tmp/geri/rapor.odt
```

Beklenen çıktı: iki satırdaki özetler aynıdır.

```bash
sudo grep -F './projeler/rapor.odt' /mnt/yedek/2026-12-11.sha256
```

Beklenen çıktı: yedek alınırken kaydedilen özet, yukarıdaki özetle aynıdır. Özetler farklıysa dosyayı yerine koymayın.

**4. Canlıdaki mevcut sürümü koruyun, sonra dosyayı yerine koyun:**

```bash
sudo cp -a /srv/dosyalar/projeler/rapor.odt /srv/dosyalar/projeler/rapor.odt.eski
```

Başarı ölçütü: komut hata vermeden biter; mevcut sürüm `rapor.odt.eski` adıyla korunur. Dosya canlıda artık yoksa bu komutu atlayın.

```bash
sudo rsync -a /tmp/geri/rapor.odt /srv/dosyalar/projeler/rapor.odt
```

Başarı ölçütü: komut hata vermeden biter.

```bash
sudo sha256sum /srv/dosyalar/projeler/rapor.odt
```

Beklenen çıktı: 3. adımdaki özetin aynısı.

### Tam geri yükleme

Önce hizmeti durdurun:

```bash
sudo systemctl stop <hizmet>
```

Başarı ölçütü: `systemctl status <hizmet>` çıktısında `Active: inactive (dead)` görünür.

```bash
sudo rsync -a /mnt/yedek/2026-12-11/ /srv/dosyalar/
```

Başarı ölçütü: komut hata vermeden biter.

> **Uyarı:** Kaynak yolun sonundaki `/` işareti gereklidir: onunla yedek klasörünün *içeriği* `/srv/dosyalar/` altına kopyalanır; o olmadan `/srv/dosyalar/2026-12-11/` adlı yeni bir alt klasör oluşur. Bu işlem, yedekten sonra değiştirilmiş daha yeni dosyaların üzerine yedekteki eski sürümü yazar.

Ardından hizmeti başlatın:

```bash
sudo systemctl start <hizmet>
```

```bash
systemctl status <hizmet>
```

Beklenen çıktı: `Active: active (running)` satırı.
