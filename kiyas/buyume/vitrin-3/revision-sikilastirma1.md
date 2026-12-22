# Tur 1 — ek düzeltme raporu (sikilastirma1, sıkılaştırma)

S-01: uygulandi
S-01 cümle: «Son ölçüm: [YAZAR: `/srv/dosyalar`'ın güncel boyutu ve `/mnt/yedek`'in toplam kapasitesi nedir?].»

Kelime sayısını araçla ölçemedim, elle saydım. Yaklaşık 75 kelime çıkardım. Senin ölçümünle metin 432 kelimeydi; buna göre şimdi yaklaşık 360 kelime olmalı, yani 413 sınırının altında. Yaptığım kısaltmalar:

- **Kapasite:** `du`/`df` ile ölçüp boş alan yetmezse yedeğe başlamama cümlesini sildim. Aynı bilgi Ön koşullar'daki korunan cümlede zaten var. Kısalttığım `[YAZAR: ...]` notunda artık tek soru var.
- **Silinen sorular:** Bu kısaltmada iki soruyu çıkardım: "Günde 40 GB net büyüme mi, değişen veri mi?" ve "Her yedek tam kopya mı olmalı?". Bu bilgiler yazar için önemliyse yeniden eklenebilir.
- **Ön koşullar:** "Bir adım hata verirse hiçbir şeyi silmeyin, hizmeti yeniden başlatın." maddesini sildim. Aynı bilgi 5. ve 6. adımlarda zaten var. `/mnt/yedek` hakkındaki `[YAZAR: ...]` notunu da kısalttım.
- **2. adım:** `[YAZAR: ...]` notunu tek soruya indirdim: «Yedek sırasında durdurulacak hizmetin systemd adı nedir?»
- **4. adım:** "Liste hizmet durmuşken üretilir ve yedeğin yanında saklanır." açıklamasını sildim. Gerekçe korunan cümlede zaten veriliyor.

Korunacak cümlelerin hepsi aynen duruyor. Düzeltmeden önce metinde olan yerlere dokunmadım.
