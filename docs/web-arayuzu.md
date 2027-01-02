# Web arayüzü (`theaipanel ui`)

## Ne yapar

- **Çalışmalar:** bütün çalışmalar, durumları ve tur sayıları. "Örnek çalışmayı dene" düğmesi pakette gelen kısa
  metinle bir örnek açar ve ilk turunu çalıştırır. Örnek kendi ayarlarında deneme aracını kullanır: gerçek model
  çağrılmaz, hiçbir yere veri gönderilmez, genel ayarlarınız değişmez (komut satırında `theaipanel demo`).
- **Karar adımı:** editörün her maddesi bir kart. Kartta bulgunun başlığı, gerekçesi, yapılacak iş ve Kabul/Ret
  düğmeleri durur; yer, önem, not ve tekrar bağı "Gelişmiş" bölümündedir (dolu bir alan varsa bölüm açık gelir).
  Editörün planındaki maddeler seçili gelmez: her birini kabul ya da ret yapın ya da "Kalan N öneriyi kabul et"
  düğmesine basın (yalnızca seçmediğiniz maddelere uygulanır, verdiğiniz retler korunur); seçmediğiniz madde varken
  "Kaydet ve devam et" çalışmaz. Uzun öneriler kutuda bütünüyle görünür. "Kendi maddeni ekle" ile kendi
  maddenizi yazarsınız; yerini elle yazabilir ya da metinde seçerek gösterebilirsiniz (aşağıda). Arka planda `decisions.yaml` yazılır ve `theaipanel continue` ile aynı işlem çalışır.
  "Açık maddelerle bitir" çalışmayı bu turun planını uygulamadan, son taslakla bitirir (`theaipanel finish` ile aynı);
  olağan karar adımında önce sorar.
- **Maddenin yerini metinden seçme:** "Çalışma belgeleri" bölümünün Metin sekmesinde ilgili parçayı fareyle ya da
  parmağınızla seçin; altta çıkan "Bu parçayla madde ekle" düğmesi yeni bir madde açar ve parçayı «alıntı» olarak yerine
  yazar. Açık bir maddede "Yeri metinden seç" düğmesi aynı işi yapar ve klavyeyle de çalışır (ok tuşları ve Shift;
  Safari'de düğmelere Option+Tab ile geçilir). Uzun bir seçimin yalnızca başı ve sonu yazılır. Editörün maddelerinde yer
  eskisi gibi "Gelişmiş" bölümündedir.
- **Kartlar arası bağlantı:** bir madde başka bir maddeye bağlıysa (tekrar bağı ya da metninde geçen `I-003` gibi
  bir numara) kartın altında "İlgili maddeler" satırı çıkar. Satırdaki düğme öteki kartın o anki kararını gösterir
  (kabul, ret, karar yok) ve basınca o karta götürür.
- **Klavye kısayolları (karar adımı):** `j` sonraki madde, `k` önceki madde, `a` seçili maddeyi kabul, `r` ret,
  `?` kısayol listesi, `Esc` açık pencereyi kapatır. Bir yazı alanına yazarken kısayollar devreye girmez.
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
  dosyanın bilgisayarınızdaki yeri yazılır ve "Kopyala" ile tamamı panoya alınır. "Word olarak indir (.docx)" son
  metni (Metin sekmesinde güncel taslağı) Word belgesi olarak indirir: başlıklar, listeler, kalın ve eğik yazı, kod
  ve tablolar korunur. LaTeX (.tex) metninde bu düğme yoktur.
- **Özet:** sekme önce kısa özeti gösterir (durum, tur ve madde sayıları, metnin uzunluğundaki değişim, uyarılar);
  tabloların tamamı "Ayrıntılı rapor" bölümünde açılır.
- **Yeni çalışma:** metni yapıştırın ya da dosyadan yükleyin (.md, .txt, .tex ya da Word .docx), görev tanımını
  doldurun, ölçütü seçin. Word belgesi bu bilgisayardaki panelde Markdown'a çevrilip metin kutusuna yazılır; resimler,
  dipnotlar, yorumlar ve üstbilgi alınmaz, bu yüzden devam etmeden önce metne göz atın. En büyük belge 8 MB'tır
  (VS Code sekmesinde yaklaşık 3 MB).
  Ölçüt listesinde `genel` seçili gelir; makale ve tez bölümü için `akademik`, rehber ve README için `teknik-rehber`,
  gönderi ve blog yazısının robot yazmış gibi durup durmadığına bakmak için `robot-izi` vardır. İkinci adımda yalnızca bu çalışmanın ayarlarını seçersiniz. Metin ilk kez gönderilmeden önce hangi sağlayıcılara
  gideceği gösterilir; onaydan sonra metni ya da ayarları değiştirirseniz onay yeniden sorulur.
  Metinde ekranda görünmeyen karakterler varsa bu da sorulur: kaç tane, hangileri, hangi satırlarda
  ([ayrıntı](veri-uyarisi.md#görünmez-karakterler)).
- **Ayarlar (çalışmanın):** bir çalışmanın sayfasındaki Ayarlar bağlantısı yalnızca o çalışmanın hakemlerini, editörünü,
  düzelticisini, bağımsız hakemini, modellerini, çaba düzeylerini, tur sayısını ve karar modunu açar. Sayfanın
  başındaki **hazır ayarlar** formu tek tıkla doldurur: Tek hakem (kısa ve basit metinler, en çok 2 tur), Hızlı
  (2 hakem, en çok 3 tur), Dengeli (3 hakem, 5 tur), Titiz (yerel model dışında bütün hakemler, 6 tur). Düğme
  kaydetmez; önce değiştirebilir, sonra kaydedersiniz. Genel ayarlar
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
- Sayfa dışarıdan hiçbir şey yüklemez. Yazı tipi (Inter, SIL Open Font License 1.1) paketle gelir.
- Yüklenen Word belgesi diske yazılmaz ve hiçbir yere gönderilmez; yalnızca metni okunur. Makro içeren ya da
  beklenmeyen yapıda bir belge reddedilir.
- Veri koruma desenleri arayüzde de uygulanır: korunan bir desen geçen metin onayınız olmadan gönderilmez.
- Aynı çalışmada komut satırı ve arayüz aynı anda iş yapamaz (çalışma kilidi).

