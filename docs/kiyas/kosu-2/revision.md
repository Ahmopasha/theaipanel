# Tur 1 — düzeltme raporu

Plandaki on maddenin hepsini `metin.md` dosyasına uyguladım. Yalnızca bu dosyayı düzenledim, komut çalıştırmadım. Yazarın vermediği bilgiler için planın istediği `[YAZAR: ...]` notlarını bıraktım. Taslaktaki 14 günlük saklama süresini korudum; yazar onaylayana kadar kapasite, temizlik ve geri yükleme bölümleri bu değere göre yazıldı.

```
P-01: uygulandi
P-01 cümle: «Bu adıma yalnızca 4. adımdaki doğrulama başarılıysa ve yeni yedek nihai adını aldıysa geçin; doğrulama başarısızsa hiçbir şey silmeyin.»
P-02: uygulandi — hizmet adı bilinmediği için `<hizmet>` yer tutucusu ve YAZAR notu bırakıldı; "durdurmak gerekmiyorsa 1. ve 5. adımı kaldır" seçeneği yazarın yanıtını bekliyor
P-02 cümle: «Yedek sırasında dosyalar değişmesin diye `/srv/dosyalar/` dizinine yazan hizmeti (bkz. Ön koşullar) durdurun:»
P-03: uygulandi — disk kapasitesi bilinmediği için `rsync --link-dest` seçeneği kullanılmadı; YAZAR notu bırakıldı
P-03 cümle: «Buna göre gereken alan = (K + 280 GB) × 4 × 1,2 = (K + 280 GB) × 4,8 olur.»
P-04: uygulandi — gün, saat ve gerçek saklama süresi için YAZAR notu bırakıldı
P-04 cümle: «Yedek diskinde yalnızca yedek alınan tarihlerin klasörleri bulunur; istenen tarihte bir klasör yoksa ondan önceki en yakın tarihli klasörü seçin.»
P-05: uygulandi
P-05 cümle: «Aşağıdaki komutlar örnek olarak `2026-12-11` tarihli yedekteki `/srv/dosyalar/projeler/rapor.odt` dosyasını geri yükler; tarihi ve yolu kendi durumunuza göre değiştirin.»
P-06: uygulandi
P-06 cümle: «Başarı ölçütü: `sha256sum` hiçbir şey yazmaz ve tek çıktı `0` satırıdır (çıkış kodu 0).»
P-07: uygulandi — beklenen aygıt ve fstab tanımı için YAZAR notu Ön koşullar'a bırakıldı
P-07 cümle: «Başarı ölçütü: `df` çıktısındaki `Avail` değeri, `du` çıktısındaki boyutun en az 1,2 katıdır (%20 pay).»
P-08: uygulandi — ana makine adı, bağlantı ve hesap için YAZAR notu bırakıldı
P-08 cümle: «- **Sunucu, bağlantı ve yetki:** [YAZAR: Sunucunun ana makine adı nedir, ona nasıl bağlanılıyor ve yedeği alacak kişi hangi hesap ya da grup yetkisiyle çalışmalı?] Bu hesabın `sudo` yetkisi olmalıdır.»
P-09: uygulandi
P-09 cümle: «Doğrulama geçtiyse yedeğe nihai adını verin. O tarihli klasör zaten varsa (ör. aynı gün ikinci çalıştırma) üzerine yazılmaz; yeni kopya saat ekli ayrı bir ad alır:»
P-10: uygulandi
P-10 cümle: «Bu bölümdeki komutlar `sudo` ile çalıştırılır.»
```

Ek notlar:
- **Kapasite (P-03, P-04):** Kapasite hesabında saklanan yedek sayısını 3 aldım. Bu sayı haftalık yedek, 14 gün saklama ve "eşikten eski olan silinir" kuralından çıkıyor: en yeni yedek ile 7 ve 14 gün öncekiler kalır. Saklama süresi değişirse giriş, Ön koşullar, Kapasite (N=3, ×4) ve temizlik adımındaki `14 days ago` birlikte güncellenmeli.
- **Komut bloklarında birleştirme (P-06, P-09, P-10):** Başarı ölçütü doğrudan okunabilsin diye bazı bloklarda bir komutla onu tamamlayan küçük bir komutu aynı satıra koydum. Bunlar:
  - `; echo $?` ekleri
  - `TARIH=...; echo` satırı
  - `AD=...` satırı
  - iki `mv` komutu

  Kalan her komut kendi ```bash bloğunda duruyor.
- **`sudo` ile dosyaya yazma (P-06):** Özet listesi yedek diskine `sudo tee` ile yazılıyor. Normal `>` yönlendirmesi `sudo` yetkisini taşımadığı için yazma başarısız olabilirdi.
