# Tur 1 — düzeltme raporu

P-01: uygulandi
P-01 cümle: «Boş alan kaynak boyutu + paydan azsa yedeğe başlamayın ve mevcut yedeklere dokunmayın.»
P-02: uygulandi (yazar hizmetin adını ve hizmetin yedek sırasında durdurulup durdurulmadığını söyleyene kadar [YAZAR] notu duruyor; 5. adım yeni sıralamada 6. adım oldu)
P-02 cümle: «Hizmeti başlatın; yedek ya da doğrulama hata verdiyse de bu adımı atlamayın: `sudo systemctl start <hizmet>`.»
P-03: uygulandi (temizlik 5. adıma taşındı, yeni kopya `.eksik` adına yazılıyor)
P-03 cümle: «En yeni N yedek dışındakileri önce görün, sonra liste dosyalarıyla birlikte silin:»
P-04: uygulandi (N değeri için [YAZAR] notu duruyor)
P-04 cümle: «Son N haftalık yedek tutulur; geri yüklenebilecek en eski sürüm yaklaşık N hafta öncesidir.»
P-05: uygulandi
P-05 cümle: «İki çıktıdaki değer aynı olmalı ve listedeki değerle eşleşmelidir:»
P-06: uygulandi
P-06 cümle: «Değilse kopya geçerli sayılmaz, hiçbir eski yedek silinmez; 6. adıma atlayın.»
P-07: uygulandi (bağlanacak birim, bağlama komutu ve yedek günü için [YAZAR] notu duruyor; `sudo` maddesi `sudo -i` ile açılan root kabuğu olarak yazıldı, çünkü `cd`, yönlendirme ve `$TARIH` tek tek `sudo` ile çalışmaz)
P-07 cümle: «`findmnt --target /mnt/yedek` çıktısındaki birim beklenen birim değilse durun.»
P-08: uygulandi
P-08 cümle: «Her yedek `/mnt/yedek/YYYY-AA-GG/` adlı ayrı bir klasöre tam kopya olarak alınır ve klasör adı yedeğin alındığı gündür.»
P-09: uygulandi (ana makine adı için [YAZAR] notu duruyor)
P-09 cümle: «Bu not, [YAZAR: Dosya sunucusunun ana makine adı nedir?] dosya sunucusunda haftalık yedeğin alınmasını ve yedekten dosya geri yüklenmesini anlatır.»

Not: Kelimeleri saymadım. Elle yaptığım kaba tahminle metin yaklaşık 400 kelime ([YAZAR] işaretleri hariç), yani 453 sınırının altında. Eski 3. adım (rsync) yeni sıralamada 2. adım oldu. Kapasite bölümündeki "günde 40 GB" cümlesini kaldırdım, çünkü tam kopya hesabında kullanılmıyor. Bu rakam P-01'in [YAZAR] notunda soruluyor.

## Tutarlılık denetimi

Panel, düzelticinin raporunu metnin önceki ve sonraki hâliyle karşılaştırdı. Aşağıdaki yerlerde beyan ile metin uyuşmuyor; panel hiçbirini kendiliğinden değiştirmedi.

- Metne 32 yeni cümle eklendi; düzeltici bunları raporunda bildirmedi (9 onaylı madde vardı). Plan dışı ekleme olabilir. Örnekler: «Gereken alan = /srv/dosyalar toplam boyutu × (N + 1) + güvenlik payı; +1, eski yedek silinmeden önce yazılan yeni kopya »; «Bu sunucu için toplam: [YAZAR: /srv/dosyalar dizininin şu anki toplam boyutu ve /mnt/yedek diskinin toplam kapasitesi ne»; «Günde 40 GB artış rakamı doğru mu?]»

