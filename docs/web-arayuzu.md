# Web arayüzü (`theaipanel ui`)

## Ne yapar

- **Çalışmalar:** bütün çalışmalar, durumları ve tur sayıları.
- **Karar adımı:** editörün her maddesi bir kart; kabul/ret, yapılacak işi ve yeri düzenleme, not, yazar bilgisi,
  önem derecesi, "kendi maddeni ekle"; "Kaydet ve devam et". Arka planda `decisions.yaml` yazılır ve
  `theaipanel continue` ile aynı işlem çalışır.
- **İş günlüğü:** hakem, editör ve düzeltici çağrılarının ilerlemesi canlı.
- **Son kabul:** kabul etmeden önce son taslağı tarayıcıda düzenleyebilirsiniz ("Son taslağı düzenle"); örneğin
  `[YAZAR: ...]` notlarını doldurur ya da silersiniz. "Sonraki [YAZAR] notuna git" düğmesi notları sırayla seçer.
  Kaydedince son kabul raporu yeni metne göre yenilenir. Panelin ürettiği ilk hâl yanında `draft.panel.md` olarak
  saklanır. Düzenlenen metin hiçbir modele gönderilmez; düzenleme sürerken son kabul düğmeleri kapalıdır.
- **Son metin:** biten bir çalışmanın sayfası "Son metin" sekmesiyle açılır. Metin okunur biçimde gösterilir,
  dosyanın bilgisayarınızdaki yeri yazılır ve "Kopyala" ile tamamı panoya alınır.
- **Yeni çalışma:** metni yapıştırın ya da dosyadan yükleyin, görev tanımını doldurun, ölçütü seçin.
- **Ayarlar:** hakemler, editör, düzeltici, bağımsız hakem; model ve çaba düzeyi; tur sayısı, karar modu. Kaydetmeden
  önce yapılandırma `config.yaml.bak` olarak yedeklenir; diğer ayarlarınız (veri koruma desenleri, çalışma klasörü …)
  korunur.

## Kapanma

Arayüz, siz terminalde Ctrl+C'ye basana kadar çalışır. Ayrıca panelin sayfası açıkken tarayıcı sunucuya her
20 saniyede bir haber verir; bütün panel sekmeleri kapanıp yaklaşık iki buçuk dakika haber gelmezse arayüz
kendiliğinden kapanır ve terminale bunu yazar. Süre, tarayıcıların arka plandaki sekmeleri yavaşlatmasına karşı bilerek
uzun tutuldu: sayfayı yenilemek ya da kısa bir bağlantı kesintisi arayüzü kapatmaz. Arka planda süren bir iş
(inceleme turu, yerel model indirme ya da kurma) varsa arayüz o iş bitene kadar açık kalır. Sayfa hiç açılmadıysa
(ör. `--no-browser` ile başlatıp adresi henüz yapıştırmadıysanız) arayüz beklemeye devam eder.

## Güvenlik

- Sunucu yalnızca `127.0.0.1`'e bağlanır; başka bir bilgisayardan erişilemez.
- Her açılışta tek kullanımlık bir anahtar üretilir. Terminalde yazan adres anahtarı `#` işaretinden sonra taşır; bu
  kısım sunucuya ve tarayıcı geçmişine gitmez, sayfa açılınca adresten silinir ve yalnızca o sekmede tutulur. Adresi
  paylaşmayın.
- Başka sitelerden gelen istekler (CSRF) ve alan adı hileleri (DNS rebinding) reddedilir; sıkı bir içerik güvenlik
  politikası (CSP) uygulanır.
- Model çıktıları güvenilmez veri sayılır: sayfada kod olarak çalışamaz, bağlantıları tıklanamaz.
- Veri koruma desenleri arayüzde de uygulanır: korunan bir desen geçen metin onayınız olmadan gönderilmez.
- Aynı çalışmada komut satırı ve arayüz aynı anda iş yapamaz (çalışma kilidi).

