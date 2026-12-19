# Web arayüzü (`theaipanel ui`)

## Ne yapar

- **Çalışmalar:** bütün çalışmalar, durumları ve tur sayıları.
- **Karar adımı:** editörün her maddesi bir kart. Kartta bulgunun başlığı, gerekçesi, yapılacak iş ve Kabul/Ret
  düğmeleri durur; yer, önem, not ve tekrar bağı "Gelişmiş" bölümündedir (dolu bir alan varsa bölüm açık gelir).
  Editörün planındaki maddeler seçili gelmez: her birini kabul ya da ret yapın ya da "Kalan N öneriyi kabul et"
  düğmesine basın (yalnızca seçmediğiniz maddelere uygulanır, verdiğiniz retler korunur); seçmediğiniz madde varken
  "Kaydet ve devam et" çalışmaz. Uzun öneriler kutuda bütünüyle görünür. "Kendi maddeni ekle" ile kendi
  maddenizi yazarsınız. Arka planda `decisions.yaml` yazılır ve `theaipanel continue` ile aynı işlem çalışır.
  "Açık maddelerle bitir" çalışmayı bu turun planını uygulamadan, son taslakla bitirir (`theaipanel finish` ile aynı);
  olağan karar adımında önce sorar.
- **Madde numaraları:** her kartın üstünde maddenin numarası yazar: editörün planında `P-01 · I-003` (bu turun plan
  numarası · kalıcı kayıt numarası), kararı size bırakılan maddelerde `I-081`. Ajan araçları (Claude Code, Codex,
  Antigravity, Kimi) maddeleri aynı biçimde anar; tarayıcıda aratarak (Ctrl+F / Cmd+F) kartı bulabilirsiniz.
- **İş günlüğü:** hakem, editör ve düzeltici çağrılarının ilerlemesi canlı.
- **Son kabul:** kabul etmeden önce son taslağı tarayıcıda düzenleyebilirsiniz ("Son taslağı düzenle"); örneğin
  `[YAZAR: ...]` notlarını ve boş `[YAZAR]` alanlarını doldurur ya da silersiniz. "Sonraki [YAZAR] notuna git"
  düğmesi ikisini de sırayla seçer. Siz yazarken taslak başka bir yerde değişirse kaydetmediğiniz metin silinmez:
  sayfa yenilenince ayrı bir kutuda gösterilir; kopyalar, düzenleyicide açar ya da silersiniz.
  Kaydedince son kabul raporu yeni metne göre yenilenir. Panelin ürettiği ilk hâl yanında `draft.panel.md` olarak
  saklanır. Kaydetmek metni yalnız bu bilgisayarda günceller. Doğrulama turu açarsanız güncel metin seçilen
  modellere gönderilir. Düzenleme sürerken son kabul düğmeleri kapalıdır.
- **Son metin:** biten bir çalışmanın sayfası "Son metin" sekmesiyle açılır. Metin okunur biçimde gösterilir,
  dosyanın bilgisayarınızdaki yeri yazılır ve "Kopyala" ile tamamı panoya alınır.
- **Yeni çalışma:** metni yapıştırın ya da dosyadan yükleyin (.md, .txt, .tex), görev tanımını doldurun, ölçütü seçin.
  İkinci adımda yalnızca bu çalışmanın ayarlarını seçersiniz. Metin ilk kez gönderilmeden önce hangi sağlayıcılara
  gideceği gösterilir; onaydan sonra metni ya da ayarları değiştirirseniz onay yeniden sorulur.
- **Ayarlar (çalışmanın):** bir çalışmanın sayfasındaki Ayarlar bağlantısı yalnızca o çalışmanın hakemlerini, editörünü,
  düzelticisini, bağımsız hakemini, modellerini, çaba düzeylerini, tur sayısını ve karar modunu açar. Genel ayarlar
  (veri koruma desenleri, `ollama.max_ctx`, zaman aşımları, kullanım sınırları, çalışmalar klasörü) web arayüzünde
  değil, ayar dosyasında (`~/.config/theaipanel/config.yaml`) durur; yeni çalışmanın başlangıç değerleri de oradan gelir.
- **Yerel modeller:** Ollama'yı kurma, model indirme ve silme.
- **Kim ne yaptı:** bir çalışmanın sayfasındaki "Kim ne yaptı" bölümü her hakemin kaç bulgu bildirdiğini, bulgularının
  bağlandığı maddelerden kaçını kabul ya da ret ettiğinizi, editörün elediğini, açık kalanı, yalnız o hakemin bulup
  kabul ettiğiniz maddeleri, modelin çağrılarda geçirdiği süreyi ve yeniden denemeleri gösterir; editörün kaç öneri
  getirdiği ve kaçını kabul ettiğiniz de yazar. Üst menüdeki "Kim ne yaptı" sayfası arşivde olmayan bütün
  çalışmalarınızın toplamıdır. "Görseli indir (PNG)" paylaşılabilir bir görsel indirir; "SVG olarak indir" ve
  "Tabloyu kopyala (Markdown)" da vardır. Sayılar bu bilgisayardaki çalışma kayıtlarından hesaplanır; hiçbir model
  çağrılmaz. Aynısı komut satırında: `theaipanel report <çalışma>` (`--all`, `--svg dosya`, `--json`).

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

