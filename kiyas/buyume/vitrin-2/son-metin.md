# Haftalık yedekleme yordamı

Bu not, dosya sunucusunun yedeklerinin nasıl alınacağını anlatır. Yedek haftada bir [YAZAR: Gerçek saklama süresi hangisi (14 gün mü, 30 gün mü) ve haftalık yedek hangi gün, hangi saatte alınıyor?] alınır ve 14 gün saklanır (en çok 3 yedek).

## Ön koşullar

- Sunucu ve hesap: [YAZAR: Sunucunun ana makine adı nedir, ona nasıl bağlanılıyor ve yedeği alacak kişi hangi hesap ya da grup yetkisiyle çalışmalı?] Hesabın `sudo` yetkisi olmalı.
- Durdurulacak hizmet (aşağıda `<hizmet>`): [YAZAR: `/srv/dosyalar/` dizinine yazan hizmet(ler)in systemd adı nedir ve yedek sırasında gerçekten durdurulmaları gerekiyor mu?]
- Yedek günü: girişte belirtilen gün.
- Yedek diski: [YAZAR: `/mnt/yedek` altında hangi aygıt ya da dosya sistemi (aygıt adı, etiket veya UUID) görünmeli ve bu disk `/etc/fstab` içinde tanımlı mı?]

## Kapasite

Sunucu günde yaklaşık 40 GB yeni veri üretir. [YAZAR: `/srv/dosyalar/` dizininin şu anki toplam boyutu ve yedek diskinin toplam kapasitesi nedir? 'Günde 40 GB' net büyüme mi, yoksa değişen veri miktarı mı?] Gereken alan = (`du -sh /srv/dosyalar` sonucu + bir sonraki yedeğe kadar beklenen büyüme) × (3 saklanan yedek + 1) + %20 pay. "+1": yeni kopya, eskiler silinmeden önce doğrulanır.

## Adımlar

Bütün adımları `sudo -i` ile açtığınız tek bir root kabuğunda izleyin. Tarih bir kez alınır; gece yarısı geçse de ad değişmez:

```bash
sudo -i
TARIH=$(date +%F)
```

### 1. Ön kontrol

```bash
findmnt /mnt/yedek
```

Ön koşullardaki yedek diski görünmeli. Görünmüyorsa `mount /mnt/yedek` ile bağlayın; bağlanamazsa durun.

```bash
df -h /mnt/yedek
du -sh /srv/dosyalar
```

Boş alan, `du` boyutu artı %20'den azsa durun.

### 2. Hizmeti durdurun

Yedek sırasında dosyalar değişmesin diye hizmeti durdurun:

```bash
systemctl stop <hizmet>
```

Komut çıktı vermez.

### 3. Yedeği alın

```bash
AD=$TARIH
[ -e /mnt/yedek/$AD ] && AD=$TARIH-$(date +%H%M)
rm -rf /mnt/yedek/.gecici-*
rsync -a /srv/dosyalar/ /mnt/yedek/.gecici-$AD/ && echo TAMAM
```

Çıktı `TAMAM` ile bitmeli. O tarihli yedek varsa üzerine yazılmaz, saat ekli ad kullanılır. Önceki başarısız denemeden kalan `.gecici-*` klasörü silinir ve kopya baştan alınır.

### 4. Doğrulayın

```bash
cd /srv/dosyalar && find . -type f -exec sha256sum {} + > /mnt/yedek/$AD.sha256
cd /mnt/yedek/.gecici-$AD && sha256sum -c --quiet /mnt/yedek/$AD.sha256; echo $?
```

Başarı: `sha256sum` çıktısı boş, çıkış kodu `0`. Eksik dosya ya da uyuşmayan özet varsa yedek başarısızdır; 6. adıma geçmeyin. Başarılıysa yedeğe nihai adını verin:

```bash
mv /mnt/yedek/.gecici-$AD /mnt/yedek/$AD
```

### 5. Hizmeti başlatın

```bash
systemctl start <hizmet>
systemctl status <hizmet>
```

Çıktıda `active (running)` görünmeli.

### 6. Eski yedekleri temizleyin

Yalnızca 4. adımdaki doğrulama geçtiyse yapın; geçmediyse hiçbir şey silmeyin. Önce 1. adımdaki `findmnt` kontrolünü yineleyin.

```bash
ESIK=$(date -d '14 days ago' +%F)
ls -1 /mnt/yedek/
for d in /mnt/yedek/20*; do [[ $(basename "$d") < "$ESIK" ]] && echo "$d"; done
```

Son komut, adındaki tarih eşikten eski olan yedekleri yazar. Listede bugünün klasörü varsa durun; en az bir doğrulanmış yedek her zaman kalmalı. Listeyi kontrol edip her birini tek tek silin:

```bash
rm -rf /mnt/yedek/ESKI_TARIH /mnt/yedek/ESKI_TARIH.sha256
```

## Geri yükleme

Yalnızca `.gecici-` öneki olmayan, yedek alınan tarihlerin klasörleri geçerlidir; istenen tarih yoksa ondan önceki en yakın tarihli klasörü seçin. `sudo -i` ile çalışın; `TARIH` yerine klasör adını yazın. Örnek dosya `muhasebe/rapor.xlsx`:

```bash
ls -1 /mnt/yedek/
mkdir -p /tmp/geri && rsync -a /mnt/yedek/TARIH/muhasebe/rapor.xlsx /tmp/geri/
sha256sum /mnt/yedek/TARIH/muhasebe/rapor.xlsx /tmp/geri/rapor.xlsx
grep ' ./muhasebe/rapor.xlsx$' /mnt/yedek/TARIH.sha256
```

Üç özet aynı olmalı. Sonra canlı sürümü koruyup dosyayı yerine koyun:

```bash
cp -a /srv/dosyalar/muhasebe/rapor.xlsx /srv/dosyalar/muhasebe/rapor.xlsx.eski
cp -a /tmp/geri/rapor.xlsx /srv/dosyalar/muhasebe/
```

### Tam geri yükleme

Hizmet durdurulmuşken (2. ve 5. adım arasında):

```bash
rsync -a /mnt/yedek/TARIH/ /srv/dosyalar/
```

Uyarı: kaynaktaki sondaki `/` klasörün içeriğini kopyalar; unutulursa yedek `/srv/dosyalar/TARIH/` altına iner. Bu işlem daha yeni dosyaların üzerine yazar.
