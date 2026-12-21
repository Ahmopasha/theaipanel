# Tur 1 — düzeltme raporu

Sekiz maddenin hepsini `metin.md` dosyasına uyguladım. Komut çalıştırmadım, yani komutların hiçbiri sunucuda denenmedi.

```
P-01: uygulandi
P-01 cümle: «**Doğrulama başarısızsa ya da rsync hata verdiyse hiçbir şeyi silmeyin.**»
P-02: uygulandi
P-02 cümle: «Boş alan kaynak boyutundan küçükse yedeğe başlamayın.»
P-03: uygulandi
P-03 cümle: «`/mnt/yedek/` altında yalnızca yedek alınan tarihlere ait klasörler vardır; mevcut yedekleri `ls /mnt/yedek/` ile listeleyin.»
P-04: uygulandi
P-04 cümle: «İlk komuttaki iki özet ve `grep` çıktısındaki özet aynı olmalıdır.»
P-05: uygulandi
P-05 cümle: «Bir adım hata verirse de hizmeti yeniden başlatın.»
P-06: uygulandi
P-06 cümle: «Beklenen çıktı yalnızca `DOGRULANDI` satırıdır.»
P-07: uygulandi
P-07 cümle: «Boş alan bir tam kopyaya yetmiyorsa durun ve yedeğe başlamayın.»
P-08: uygulandi
P-08 cümle: «Yedek haftada bir, [YAZAR: Yedek hangi gün ve saatte alınıyor; elle mi, zamanlanmış görevle mi?] alınır ve 14 gün saklanır [YAZAR: Gerçek saklama süresi 14 gün mü, 30 gün mü?]; bu yüzden temizlikten sonra `/mnt/yedek/` altında 3 tarihli yedek klasörü (bu haftanın, 7 gün öncesinin ve 14 gün öncesinin yedeği) bulunur.»
```

Yazarın bilmesi gerekenler:
- **Saklama süresi (P-03):** Her yerde 14 günü kullandım. Bu değer girişte, kapasitede (4 tam kopya), temizlik komutunda (`'14 days ago'`) ve geri yüklemede (3 klasör) geçiyor. Bu, girişteki ve plan örneğindeki değer. Yazar 30 gün derse dört yer birlikte değişmeli: komutta `'30 days ago'` olmalı, klasör sayısı 5, kopya sayısı da 6 olmalı.
- **Kesinti süresi (P-05):** Plan, kesintinin yaklaşık süresinin yazılmasını istiyor ama bu bilgi verilmemiş. Süre uydurmak yerine kesintinin hangi adımlar arasında sürdüğünü yazdım ve planda olmayan bir not ekledim: `[YAZAR: Kesinti genellikle ne kadar sürüyor?]`.
- **Geçici dizin (P-04):** Tüm dizini geri yükleme bölümünde geçici dizin olarak `/srv/geri-yukleme/` yolunu kullandım. Bu yol planda yok, örnek olarak seçtim. O diskte bir tam kopyaya yetecek boş yer olup olmadığını yazar onaylamalı.
