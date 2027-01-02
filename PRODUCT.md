# The AI Panel ürün kuralları

Bu dosya ürünün **ne olduğunu, neye hayır dediğini ve nedenini** yazar. Görünüşün kuralları [DESIGN.md](DESIGN.md),
yalıtımın ayrıntısı [docs/yalitim.md](docs/yalitim.md), güvenlik sınırları [SECURITY.md](SECURITY.md) içindedir.

Bir değişiklik buradaki bir kurala ya da "hayır"a ters düşüyorsa önce bu dosya, ürün sahibinin onayıyla değişir; kod
sonra yazılır.

## Ürün ne yapar, kimin için

Yazdığı metni birden çok yapay zekâ modeline inceletmek isteyen, yazılımcı olması gerekmeyen biri için. Modeller bulur
ve önerir; **kararı yazar verir**. Kendi bilgisayarında, kendi abonelikleriyle çalışır; panelin sunucusu yoktur.

## Kurallar

1. **Karar kullanıcınındır.** Hiçbir model, eklenti ya da ajan kullanıcının yerine kabul, ret ya da son kabul veremez.
   Otomatik karar kipi vardır, ama onu yalnızca kullanıcı seçer.
2. **Ekranda sade Türkçe.** Web arayüzü, terminal iletileri, sorular ve raporlar, işi bilmeyen birinin anlayacağı
   Türkçeyle ve doğru harflerle yazılır. Yalnızca terminal komutlarının ve seçeneklerinin adları İngilizcedir.
3. **Model kendi klasöründen çıkmaz.** Yalnızca kendisine verilen işi, o çağrı için açılan klasörde yapar; bir üst
   klasöre geçmez.
4. **Hakemler birbirinden habersizdir.** Her hakem metni ayrı okur; kimin ne yazdığını editör de model adı olarak görmez.
5. **Kullanıcı hakemlerini kendi seçer.** Hiçbir şirketin modeli zorunlu değildir; ürün tek bir araca bağlanmaz.
6. **Her çalışma kendi başınadır.** Hakemler, tur sınırı ve öteki ayarlar çalışmanın içinde durur; birini değiştirmek
   ötekini etkilemez.
7. **Kaldığı yerden sürer.** Sekme kapansa, bilgisayar yeniden açılsa da iş kaybolmaz; süren bir çalışma silinemez ve
   arşivlenemez.
8. **Her maddenin tek numarası vardır.** `P-01 · I-003` her yerde aynı yazılır ve sayfada aratılarak bulunur.
9. **Terminal kullanan `integrate`, masaüstü uygulaması kullanan eklenti kurar.** Belgeler bu ayrımı açık söyler.
10. **Bilgisayara ne yaptığını söyler.** Diskte ne kadar yer tutacağı indirmeden önce, geride ne kaldığı kaldırdıktan
    sonra yazılır.
11. **Ölç, işe yaramayanı sil, kötü sonucu da yayımla.** Ayrıntısı aşağıda.

## Ölç, işe yaramayanı sil, kötü sonucu da yayımla

Fikir [garrytan/gstack](https://github.com/garrytan/gstack) deposundan; metin ondan alınmadı.

- **Ölç.** "Daha iyi" diyen bir özellik, gerçek çağrılarla ölçülmeden öyle anlatılmaz. Puanlama kuralları koşudan önce
  yazılır.
- **Sil.** Ölçümde işe yaramayan şey varsayılan olmaktan çıkar ya da kaldırılır. Örnek: yerel qwen3:14b sorunların
  %13'ünü bulunca 0.14.0'da varsayılan panelden çıktı.
- **Yayımla.** Sonuç ürünün aleyhine de olsa ham kayıtlarıyla yayımlanır. Örnekler: güçlü bir modelin tek başına
  sorunların %92–97'sini bulduğu [eksik bilgi ölçümü](docs/eksik-bilgi-olcumu.md) ve panelin kötü olduğu yeri de yazan
  [tek model mi, panel mi?](docs/tek-model-ve-panel.md).
- Ölçülmeyen şey için "ölçülmedi" yazılır.

## Hayır dediklerimiz

Aynı öneri yeniden gelirse önce buraya bakılır. Bir "hayır" kalıcı değildir; nedeni ortadan kalkarsa yeniden konuşulur.

### 1. Masaüstü uygulamasındaki eklenti tarayıcı açmaz
**Neden:** eklentiyi kuran kişi işini o uygulamanın içinde yapmak ister; akış başka bir pencereye kaçmamalı. Tarayıcı
yalnızca kullanıcı terminalde `theaipanel ui` yazınca açılır. Ayrık durum: soru penceresi gösteremeyen uygulamalar (Kimi).
*(9 Aralık 2026)*

### 2. Ana menüde genel Ayarlar sayfası yok
**Neden:** her çalışma kendine özeldir. Ayarlar yeni çalışma açılırken sorulur, sonra o çalışmanın içinden değiştirilir
ve yalnızca onu etkiler. *(7 ve 9 Aralık 2026)*

### 3. Onay almadan hiçbir şey kurulmaz, güncellenmez
**Neden:** kullanıcı neyin kurulacağını ve neyin güncelleneceğini açıkça bilmeli; izni ya da haberi olmadan
bilgisayarında bir şey değişmez. *(8 Aralık 2026)*

### 4. Araçlar arasında ortak beceri klasörü yok
Her aracın (Claude Code, Codex, Antigravity, Kimi) kendi kopyası vardır.
**Neden:** birini değiştirmek ya da kaldırmak ötekini bozmasın. *(14 Aralık 2026)*

### 5. Kaldırma, panelin kurmadığına dokunmaz
`--data` yalnızca panelin çalışmalarını siler, o klasörün dışına çıkmaz. Ollama ve modeller, ancak panel kurduysa kaldırılır.
**Neden:** kullanıcının başka yolla kurduğu şey onundur; panel onu silme hakkını kendinde görmez.
*(14 Aralık 2026)*

### 6. Silme penceresinde "Vazgeç" seçili gelmez
**Neden:** silmek isteyen kişi okuyup da bassın; pencere onun yerine seçim yapmaz. *(24 Aralık 2026)*

### 7. Yerel model önerilen hakem değil, yalnızca seçenek
**Neden:** farklı bir bakış katması beklenmişti; ölçümde harcadığı disk ve süreye değmedi. İsteyen kendi bilgisayarına
kurabilir, yönergesi durur. *(1 Ocak 2027)*

### 8. Yalnızca karşılaştırmak için büyük model indirilmez
**Neden:** dosyalar büyüktür, indirip silmek boşa iştir. Önce yayımlanmış ölçümlere bakılır. *(30 Aralık 2026)*

### 9. The AI Panel ile TheAIWorkers tek kurulumda birleşmez
İki araç ayrı kurulur, ayrı sürüm alır.
**Neden:** birbirinden ayrı iki çalışmadır. Kullanan için tek ortak yanları, aynı eklenti mağazasından (marketplace)
kurulabilmeleridir. (TheAIWorkers, model çağrıları için panelin paketini arka planda kullanır.) *(14 Aralık 2026)*
