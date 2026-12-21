# Tur 1 — düzeltme raporu

Plandaki dokuz maddenin hepsini `metin.md` dosyasına uyguladım. Yazardan gelmesi gereken bilgiler için uydurma değer yazmadım: metinde `N`, `<hizmet>`, `<ana makine adı>`, `<gün>`, `<aygıt ya da dosya sistemi>`, `<bağlama komutu>`, `<kaynak boyutu>` ve `<toplam>` yer tutucuları duruyor. Her birinin yanında planın istediği `[YAZAR: ...]` notu var. Hiçbir komutu çalıştırmadım; metindeki komutlar sınanmadı.

Plana göre kendim karar verdiğim beş nokta var, yazarın onayı gerekebilir:
1. **Güvenlik payı:** Planda bu payın ne kadar olacağı yazmıyordu. "Bir haftalık büyüme" olarak tanımladım: 7 gün × günlük artış, yani 280 GB. Günde 40 GB rakamı yazar notunda sorulduğu için bu pay da o cevaba bağlı.
2. **Adım numaraları değişti:** Silme işlemi sona taşındı ve yeni adımlar eklendi. Hizmeti yeniden başlatma adımı yine 5. adım ama artık 6 adım var: temizlik 6. adımda, rsync 2. adımda, doğrulama 3. adımda.
3. **`sudo sh -c "..."`:** `>` yönlendirmesi olan ve `cd` gerektiren komutları böyle sardım. Düz `sudo` ile yönlendirme root yetkisiyle çalışmaz ve dosyaya yazamaz.
4. **Tüm dizini geri yükleme:** Bu alt başlığa bir `sha256sum -c` doğrulama satırı ekledim. Planın açıkça istediği bir şey değildi; görev tanımındaki "geri yükleyip doğrular" ölçütü yüzünden koydum.
5. **Bağlama denetimi:** `findmnt` maddesine bir örnek ekledim: `TARGET` sütununda `/` görünüyorsa yedek diski bağlı değildir.

Aşağıdaki cümlelerden birden çok satıra yayılanlar dosyada satır sonlarıyla bölünüyor. Burada tek satıra birleştirdim, sözcükleri aynı.

```
P-01: uygulandi
P-01 cümle: «> gereken alan = `/srv/dosyalar` toplam boyutu × (N + 1) + güvenlik payı»
P-02: uygulandi (yazar notu bırakıldı)
P-02 cümle: «Çıktı `active` olmalıdır. Yedek ya da doğrulama hata verse bile bu adımı mutlaka uygulayın; hizmet durdurulmuş hâlde bırakılmamalıdır.»
P-03: uygulandi
P-03 cümle: «Kopya, doğrulama geçene kadar `.eksik` uzantılı adda kalır; böylece yarım kalan kopya geçerli yedek gibi görünmez.»
P-04: uygulandi (yazar notu bırakıldı)
P-04 cümle: «Son N haftalık yedek tutulur; geri yüklenebilecek en eski sürüm yaklaşık N hafta öncesidir.»
P-05: uygulandi
P-05 cümle: «İlk komutun yazdığı iki değer birbirinin aynı olmalı ve ikinci komutun yazdığı, yedek alınırken saklanan değerle de eşleşmelidir.»
P-06: uygulandi
P-06 cümle: «Başarı ölçütü: ikinci komut hiç hata satırı yazmaz ve `echo $?` çıktısı `0` olur.»
P-07: uygulandi (yazar notu bırakıldı)
P-07 cümle: «`echo $?` çıktısı `0` olmalıdır. Değilse doğrulamaya ve temizliğe geçmeyin; 5. adıma giderek hizmeti yeniden başlatın.»
P-08: uygulandi
P-08 cümle: «Her yedek `/mnt/yedek/YYYY-AA-GG/` adlı ayrı bir klasöre tam kopya olarak alınır ve klasör adı yedeğin alındığı gündür.»
P-09: uygulandi (yazar notu bırakıldı)
P-09 cümle: «Bu not, `<ana makine adı>` dosya sunucusunda haftalık yedeğin nasıl alınacağını ve yedekten bir dosyanın nasıl geri yükleneceğini anlatır.»
```
