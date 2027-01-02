# Sürüm notları

Biçim: [Keep a Changelog](https://keepachangelog.com/). Sürüm numaraları [SemVer](https://semver.org/) izler.
0.12.3.x sürümleri dört sayılıdır: iki dış incelemenin ardından adım adım çıkan bir dizi (PyPI için geçerli sürüm
numaraları). 0.12.4 ile üç sayılı düzene dönüldü.

## [Yayımlanmadı]

Yayından önce gerçek uygulamayı bozmaya çalışan denemelerin bulduğu hatalar düzeltildi. Ürünün neye hayır dediği
([PRODUCT.md](PRODUCT.md)) ve neyi kimden koruduğu ([SECURITY.md](SECURITY.md)) yazıldı.

### Düzeltildi
- **Yarıda kesilen inceleme web arayüzünden sürdürülür.** Hakemler ya da editör çalışırken program ya da bilgisayar
  kapanırsa sayfa "Durum belirlenemedi" diyordu ve düğme yoktu. Artık "Yarıda kaldı" yazar, nerede kaldığını söyler ve
  "Devam et" düğmesi çıkar; yanıtı gelmiş hakemler yeniden çağrılmaz. `theaipanel status` da aynı bilgiyi verir.
- **Ctrl+C süren model çağrılarını da durdurur.** Önceden paralel çalışan hakemler bitene kadar sürüyor, bir kez daha
  deneniyordu (boşa kullanım hakkı) ve ekrana Python hata dökümü basılıyordu. Artık hemen durur ve nasıl
  sürdüreceğinizi yazar.
- **Boş metin** terminalde de reddedilir (`new`, `review`); önceden model çağrıları başlıyordu.
- Girdisi kapalı bir ortamda sorulan onay sorusu "hayır" sayılır; önceden hata dökümüyle bitiyordu.
- Web arayüzünün sınırını (2 MB) aşan metinde ileti sınırı ve uzun metnin nasıl açılacağını söyler.

### Eklendi
- **Yeni ölçüt `robot-izi`:** gönderi, blog yazısı ve duyuru gibi metinlerde "robot yazmış gibi mi duruyor?" sorusuna
  bakar: süslü kuruluşlar, şişirme, çeviri kokusu, tekdüze ritim, sohbet kalıntısı. Metni kimin yazdığını söylemez;
  yazarın sesini ve metindeki bilgileri korur. Varsayılan yine `genel`. Ne kadar işe yaradığı henüz ölçülmedi. Fikir
  [blader/humanizer](https://github.com/blader/humanizer) deposundan; metin ondan alınmadı, Türkçe için yazıldı.
- **Ölçümün kayıtları panelde açılır:** `python scripts/kiyas_ac.py klima`, eksik bilgi ölçümündeki gerçek raporları ve
  editör planını karar adımında gösterir. Model çağırmaz, ayarlarınıza ve çalışmalarınıza dokunmaz.
- **Doldurulmamış görev tanımı uyarısı:** görev tanımı şablonun aynısıysa gönderimden önce söylenir (web, terminal, ajan
  araçları). Göndermeyi engellemez.

## [0.15.0] - 2027-01-01

Metniniz gönderilmeden önce görünmez karakterler için uyarı, iki yeni ölçüt ve kendi maddenizin yerini metinde seçerek
gösterme. TheAIWorkers 0.1.6 ile danışman her risk türü için hesap verir, her bölümün bir bitiş ölçütü olur;
theaipanel 0.15.0 ister.

### Eklendi
- **Görünmez karakter uyarısı** (panel ve TheAIWorkers): metinde ekranda görünmeyen ama modellerin okuduğu karakterler
  varsa (sıfır genişlikli boşluk, yön karakteri, gizli etiket) gönderimden önce kaç tane olduğu, adları ve satırları
  gösterilip sorulur. Metniniz kendiliğinden değiştirilmez; onay yalnızca gösterilen metin içindir. Emoji, dosya
  başındaki BOM, Arapça ve Hint dillerindeki birleştirme karakterleri ve bölünmez boşluk uyarı vermez. Ayrıntı:
  [docs/veri-uyarisi.md](docs/veri-uyarisi.md#görünmez-karakterler).
- **İki yeni ölçüt:** `akademik` (makale, bildiri, tez bölümü) ve `teknik-rehber` (rehber, README, adım adım anlatım).
  Web arayüzünde, komut satırında (`--rubric`) ve ajan araçlarında seçilir. Siz seçmedikçe `genel` kullanılır. Aynı adda
  kendi ölçütünüz varsa sizinki geçerlidir.
- **Kendi maddenizin yerini metinden seçme:** karar adımında Metin sekmesinde bir parça seçip "Bu parçayla madde ekle"
  deyin ya da maddede "Yeri metinden seç" düğmesini kullanın (fare, dokunma, klavye). Parça, metinde birebir bulunan bir
  alıntı olarak yazılır. Yeri elle yazmak eskisi gibi mümkündür; kendi maddenizde Yer alanı artık Gelişmiş bölümünde değil,
  doğrudan görünür.
- **İlk izlenim formu:** çalışma bitince (TheAIWorkers'ta yama uygulanınca) GitHub'daki tek soruluk formun adresi bir
  satırda yazar. Hiçbir veri gönderilmez, tarayıcı açılmaz; başka adımda görünmez.
- **TheAIWorkers 0.1.6: danışman hesap verir.** Danışman yedi risk türünün her biri için "bulundu", "baktı, bulmadı" ya da
  "bakamadı" der ve kısa bir not yazar. Bir türü atlarsa ya da risk yazdığı türe "bulmadı" derse yanıtı geçersiz sayılır,
  yeniden istenir. Yama onayında her yerde görünür (pencere, onay sayfası, `theaiworkers show`, VS Code eklentisi 0.1.2);
  danışmanın kendi beyanıdır, kanıt değildir.
- **TheAIWorkers 0.1.6: her bölüme "bu olunca bitti" ölçütü** (`olcut`). Yönetici model önerir, plan onayında görür ve
  planı düzelterek değiştirirsiniz; işçi ölçütü alır, danışman karşılanıp karşılanmadığını yazar. Ölçütsüz eski planlar
  çalışmaya devam eder.

### Değişti
- **Claude yanıtı biçimiyle birlikte istenir:** Claude Code'a yanıtın JSON şeması da verilir (`--json-schema`); biçimi
  bozuk yanıtlar azalsın diye. Panelin kendi denetimi ve yeniden denemesi sürer. Bu seçeneği bilmeyen eski Claude Code
  sürümleri eskisi gibi çalışır.
- Komut satırında `--yes`, görünmez karakter uyarısını da onaylanmış sayar (uyarı yine yazdırılır).
- VS Code eklentilerinin yayın ve test iş akışları npm paketlerini kurulum betikleri olmadan kurar
  (`npm ci --ignore-scripts`).

### Düzeltildi
- **Web arayüzü seyrek olarak yarım açılıyordu** (sayfayı yenileyince düzeliyordu): yerel sunucu, tarayıcının aynı anda
  açtığı bağlantıların hepsini sıraya alamıyordu. TheAIWorkers'ın onay sayfasında da düzeltildi.
- Telefon genişliğinde "Kopyala" düğmesinin yazısı ikiye bölünüyordu.

## [0.14.1] - 2027-01-01

Kurulum sihirbazının önerdiği model ve Ayarlar'daki model listeleri güncellendi. TheAIWorkers değişmedi (0.1.5).

### Değişti
- **Kurulum sihirbazı Claude için artık Claude Opus 5.6 öneriyor** (önce Opus 5.5). Claude Code 2.1.354 ya da daha yenisi
  gerekir; eskiyse Claude isteği reddeder, `claude update` ile güncelleyin. Var olan ayarlarınız değişmez; yeni öneri
  yalnızca `theaipanel setup` çalıştırıldığında kullanılır.
- Ayarlar'daki Claude listesine Opus 5.6 ile Sonnet 5.6, Codex listesine GPT-6.3 Astra ile GPT-6.1 Terra eklendi. Codex
  önerisi GPT-6.2 Sol olarak kaldı: GPT-6.3 Astra her hesapta açık değil. Hesabınızda varsa listeden seçebilirsiniz.

### Testler
- Yayın betiğinin testleri, betiğin gerektirdiği `tarfile` süzgeci olmayan Python'larda (GitHub'ın macOS'taki 3.10.11'i)
  atlanır; önceden hata veriyordu.

## [0.14.0] - 2027-01-01

Yalıtım: Codex çağrılarına kişisel bağlam girmiyor, her araç yalnızca kendi ortam değişkenlerini görüyor ve API anahtarı
siz istemeden kullanılmıyor. Yeni ve daha zor bir ölçümün sonucuna göre varsayılan panel de değişti. TheAIWorkers 0.1.5 aynı düzeltmeleri kullanır ve theaipanel 0.14.0 ister.

### Düzeltildi
- **Codex'e giden istekte kişisel bağlam vardı.** Genel talimat dosyanız (`~/.codex/AGENTS.md`), kurulu becerilerinizin
  adları, çağrı klasörünün yolu, izin açıklaması ve hedef araçları her hakem ve düzeltici çağrısına ekleniyordu. Artık
  hiçbiri gitmez: her çağrı, içinde yalnızca giriş dosyanıza bir bağlantı olan geçici bir Codex klasörüyle yapılır.
  Giriş bir dosyada durmuyorsa ya da bağlantı kurulamıyorsa (ör. Windows'ta izin yoksa) `AGENTS.md` ayrılamaz; dosya
  doluysa `doctor` uyarır.
- **Ortamdaki API anahtarı, abonelik yerine sessizce kullanılabiliyordu.** Kabuğunuzda `ANTHROPIC_API_KEY` ya da
  `CODEX_API_KEY` tanımlıysa çağrılar o anahtardan ücretlendiriliyordu ve panel bunu söylemiyordu. Artık anahtarlar
  verilmez, abonelik kullanılır.
- **Her araç bütün ortamı görüyordu** (öteki sağlayıcıların anahtarları, `GITHUB_TOKEN`, `AWS_*` …). Artık yalnızca ortak
  değişkenleri ve kendi ayar değişkenlerini görür.
- **Codex için yanlış adres yazılıyordu.** `OPENAI_BASE_URL` tanımlıysa panel "metin o adrese gider" diyordu; Codex bu
  değişkeni kullanmaz ve metin OpenAI'a gider. Panel artık bunu söyler; `docs/veri-uyarisi.md` düzeltildi.
- `theaipanel verify`, düzelticinin kısaltma denemesinde testin kendi hatası yüzünden (0.13.0'dan beri) düşüyordu.

### Eklendi
- **`pass_env` ayarı:** bir araca ek ortam değişkeni ya da API anahtarı vermek için, ör.
  `pass_env: {claude: [ANTHROPIC_API_KEY]}`. Anahtar kullanılacaksa bu, metin gönderilmeden önceki onayda, her turun
  başında, Ayarlar'da ve `doctor` çıktısında yazar; yalnızca değişkenin adı gösterilir. Kurulum sihirbazı bu ayarı korur.
- `doctor`: tanımlı ama kullanılmayan anahtarları bildirir; `--json` çıktısında araç başına `api_keys` alanı.
- **Tek hakem hazır ayarı** (kısa ve basit metinler, en çok 2 tur): Ayarlar'daki düğme ya da
  `theaipanel setup --preset single`. Tur başına 5 yerine 3 çağrı yapar.
- **Karar kartında, editör raporunda ve ajanın sorduğu listede maddeyi kaç hakemin bulduğu yazar** (ör. "2/3 hakem
  buldu"). Tek hakemin bulduğu madde de elenmez.
- Karar sayfasında küçük maddeler başlamadan önce bir ayraç: önemlilere karar verdikten sonra kalanları toplu düğmeyle
  geçebilirsiniz.
- **Yeni ölçüm: [Eksik bilgiyi kim fark ediyor?](docs/eksik-bilgi-olcumu.md)** Altı metin, 36'sı silinmiş bilgi olan 60
  sorun, iki hatasız metin, beş model, üçer okuma. Güçlü tek model sorunların %92–97'sini, iki farklı model %96'sını, üç
  farklı model %98'ini, aynı model üç okumada %94'ünü buldu (ortalamalar). Ham kayıtlar ve betikler `kiyas/eksik/`.
- README'de agentic-awesome-skills rozeti.

### Değişti
- **Yerel model varsayılan panele ve hazır ayarlara girmez** (abonelikli bir hakem varsa): yeni ölçümde 60 sorunun
  %13'ünü buldu ve en çok yanlış alarmı o verdi. Siz seçerseniz çalışır; kayıtlı
  ayarlarınız değişmez.
- **Anahtarla çalışıyorsanız** (abonelik yerine) `pass_env` yazmanız gerekir; yazmazsanız çağrılar CLI girişinizle
  yapılır, giriş yoksa başarısız olur. Claude Code'u kendi ağ geçidinize yönlendirdiyseniz (`ANTHROPIC_BASE_URL`) bir şey
  yapmanız gerekmez.
- Doğrulanmış sürümler: Claude Code 2.1.357, Codex 0.180.0, Antigravity 1.6.7, Kimi Code 2.11.0.

### Denendi
- Gerçek Codex 0.180.0, bu bilgisayardaki sahte bir sunucuya bağlanıp giden istek okundu (`tests/test_codex_sizinti.py`):
  kişisel bağlam yok, araç tanımı yok; süresi dolan giriş çağrı sırasında yenilenince kendi dosyanıza yazılıyor.
- Claude Code 2.1.357'nin anahtarı aboneliğin önüne koyduğu aynı yolla görüldü.
- Dört CLI ve Ollama ile gerçek yalıtım testleri geçti. **Denenmedi:** Windows ve Linux'ta gerçek CLI'lar.

## [0.13.6] - 2026-12-24

Tasarım denetimi: web arayüzü, bağımsız bir modelle `DESIGN.md` kurallarına göre ölçüldü ve uyumsuzluklar düzeltildi.
TheAIWorkers programı (0.1.4) ve VS Code eklentileri (0.1.1) değişmedi.

### Düzeltildi
- **"Sıra sizde" penceresi odaksız açılıyordu**; artık ilk düğme odaklıdır. Kısa ekranda (yan çevrilmiş telefon) sığmayan
  pencere kendi içinde kayar.
- **Yeni çalışma:** yanlış türde dosya seçilince hata dosya alanının altında yazar ve odak alana gider. İkinci adımda
  ayar bölümleri artık bir panelin içinde değil, kendi panellerindedir. Dosya etiketi .docx'i de söyler.
- **Listeler:** Yerel modeller, Arşiv ve Çöp kutusu satırlarında sütunlar satırdan satıra kaymaz. Çalışmalar listesinde
  tarih tek satırdadır.
- **Seçim kutuları** öteki alanlarla aynı boyda ve köşededir (Safari'de 25 piksel, telefonda 44 yerine 22–25 pikseldi).
- **Okuma genişliği:** raporlar ve açıklamalar 65–75 karakterlik satırlarla okunur (90–139 karaktere çıkıyordu).
- **Düğmeler:** her sayfada tek birincil düğme; "Kalan önerileri kabul et / reddet" ve "Taslağı at" artık devre dışı
  gibi soluk ya da bağlantı gibi vurgulu görünmez; tehlike düğmesinin kenarı üzerine gelince yeşile dönmez.
- **Boşluk ve yapı:** birbirine yapışık açıklama, düğme ve hatalar ayrıldı; paneller arası boşluk her yerde aynı; başlıksız
  panellere başlık eklendi; son kabul düğmeleri kendi panelindedir.
- **Telefon:** karar kartındaki metin kesilmez, bütün düğmeler en az 44 pikseldir, tabloda `hakem-1` gibi adlar bölünmez.
- Toplamı bilinmeyen indirmede ilerleme çubuğu boş görünmez; dosya yolları ve model adı alanı eş aralıklı yazılır; sayfa
  başlığındaki nötr rozet görünür; listelerdeki hata bildirimi kaydırınca da ekranda kalır; geniş tablolar klavyeyle
  kaydırılır.

### Değişti
- `DESIGN.md` arayüzle eşitlendi: koyu tema renkleri, küçük düğme, belge sekmeleri, kart ve panel ayrımı, dokunma boyu.
- `docs/ajanlar.md`: Kimi 3.2.35'te güncellemenin sonuna kadar çalıştığı görüldü (0.13.5 notunda "Denenmedi" yazan adım):
  `theaipanel update` sonrasında Update düğmesi çıktı ve kurulu kopya yenilendi.

### Denendi
- Ekranlar Safari'nin motoruyla (WebKit) masaüstü ve telefon boyunda, açık ve koyu temada, örnek veriyle ölçüldü.
  **Denenmedi:** Chrome ve Firefox.

## [0.13.5] - 2026-12-24

Tek düzeltme: `update` ve `uninstall`, Kimi (Work ve Chat sekmeli) uygulamasının bugünkü kurulum düzenini tanır.
TheAIWorkers programı (0.1.4) ve VS Code eklentileri (0.1.1) değişmedi.

### Düzeltildi
- **Kimi uygulamasına bugün kurulan eklenti bulunamıyor, eski bir klasör kurulu sanılıyordu.** Kimi 3.2.35 eklentiyi
  `plugins/managed/<ad>` klasörüne kurar ve kaynağını kurulum kaydına (`originalSource`) yazar; önceki sürümler
  `<ad>@<pazar>` klasörünü kullanıyordu. 0.13.4 yalnızca eski adı arıyordu ve kayıtta aynı kimlikle bir girdi
  görünce eski düzenden kalmış, kaldırılmış klasörü kurulu sayıyordu: `update` "Kimi masaüstü (theaipanel, şu an
  0.6.4): kaynak klasör bulunamadı" yazıyordu. Artık iki klasör adı da aranır, bir klasör yalnızca kayıttaki bir girdi
  onu gösteriyorsa kurulu sayılır, kaynak klasör de kayıttan (yoksa kişisel pazarın kaydından) bulunur. Böylece
  `update` Kimi'nin kaynak klasöründeki beceri dosyasını ve sürüm numarasını yeniler; Kimi'de **Plugins → Personal**
  sekmesinde Update'e basmak yine size kalır.

### Denendi
- Bu Mac'te gerçek kurulumla, yalnızca okuyarak (Kimi 3.2.35; iki eklenti aynı gün sohbetten kurdurulmuştu):
  `theaipanel update --check` kurulu sürümü 0.13.3 olarak buldu, kaynak klasörü gösterdi ve yenilemeyi önerdi; 0.6.4
  satırı kalktı. **Denenmedi:** kaynak klasör yenilendikten sonra Kimi 3.2.35'te Update düğmesinin görünmesi ve
  eklentiyi oradan yeniden kopyalaması; bu davranış önceki Kimi sürümlerinde görülmüştü.
- Testler: `tests/test_guncelle.py` (1 yeni).

## [0.13.4] - 2026-12-24

Paneli kullandığınız uygulamaya nasıl ekleyeceğiniz artık tek sayfada, uygulama başına adım adım yazıyor. Claude
uygulamasının Plugins sayfasından hesabınıza eklediğiniz eklentiyi `integrate`, `update` ve `uninstall` tanır.
Antigravity (Gemini masaüstü) eklentisi GitHub adresinden tek komutla kurulur. TheAIWorkers programı (0.1.4) ve VS Code
eklentileri (0.1.1) değişmedi; `theaiworkers integrate` aynı çekirdeği kullandığından aynı düzeltmeleri alır.

### Eklendi
- **Uygulama başına kurulum sayfası:** [docs/uygulamalar.md](docs/uygulamalar.md). Claude, ChatGPT (Codex), Gemini
  (Antigravity), Kimi Code, Kimi ve VS Code için ayrı, kısa bölümler: her biri `pipx install theaipanel` adımıyla
  başlar, TheAIWorkers'ın adımını ayrıca verir, kurulumun nerede görüneceğini ve hangi adımı gerçek uygulamada
  gördüğümüzü söyler. README'deki tablodan her uygulamanın bölümüne doğrudan gidilir; README.en.md'ye uygulama başına
  kısa bir tablo eklendi. Ayrıntılar `docs/ajanlar.md` sayfasında kaldı.
- **Claude masaüstünden terminalsiz eklenti kurulumu** (`integrate`'in yazdığı adımda da): Plugins sayfası → Add →
  Add marketplace → `Ahmopasha/theaipanel` → eklentinin yanındaki +.
- **Claude eklenti tanımında `icon` alanı** (`plugin/` ve `plugin-workers/`; simge dosyası zaten pakette). Claude
  Code'un belgesine göre bu alan yalnızca Anthropic'in eklenti dizinindeki liste içindir ve Claude Code onu yüklerken
  yok sayar. Claude uygulaması, kendi pazarından eklenen eklentiyi genel bir fiş simgesiyle gösteriyor; bunu
  değiştirmenin belgelenmiş bir yolu yok, bu alanın uygulamadaki görünümü değiştirip değiştirmeyeceğini bilmiyoruz.

### Değişti
- **Antigravity eklentisi GitHub adresinden kurulur:**
  `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` (TheAIWorkers için adresin sonu
  `plugin-workers`). Belgelerdeki ve komut çıktılarındaki "önce Claude Code eklentisi, sonra `agy plugin import
  claude`" ve "depoyu indirin" adımlarının yerini aldı. Belgeler Antigravity'ye Gemini masaüstü uygulamasından
  nasıl ulaşıldığını ve Antigravity'de kendi pazarını ekleme yolu olmadığını da söyler.

### Düzeltildi
- **`integrate`, Claude hesabınıza eklediğiniz eklentiyi görmüyordu.** Bu eklentinin `installed_plugins.json` içinde
  kaydı olmaz; `integrate` Claude Code'a bir de beceri ve MCP kaydı kurar, panel iki kez görünürdü. Artık Claude
  Code'un indirdiği kopyaya (`~/.claude/plugins/synced/`) ve o yoksa Claude masaüstünün kendi kopyasına bakılır;
  eklenti bulunursa araç atlanır ve nedeni yazılır (`theaipanel@synced`). Eklenti o bilgisayarda
  `claude plugin disable theaipanel@synced` ile kapatılmışsa kurulu sayılmaz. Yalnızca okunur.
- **`update` bu eklenti için bir şey söylemiyordu.** Bilgisayardaki kopya PyPI'daki sürümden eskiyse artık yazar:
  Claude bu eklentiyi kaynağından kendisi günceller, `update` yenileyemez; beklemeden almak için Plugins sayfasında
  pazarın Check for updates seçeneği.
- **`uninstall` bu eklentinin nereden kaldırılacağını yazmıyordu.** Artık yazar: Claude uygulamasında Plugins
  sayfasında eklentinin menüsünden Remove.
- **Kimi (Work ve Chat sekmeli) uygulamasında kaldırılmış eklenti kurulu sanılıyordu.** Kimi eklentiyi kaldırınca
  klasörünü diskte bırakabiliyor; `update` bu klasöre bakıp "Kimi masaüstü (theaipanel, şu an 0.6.4)" diye eski sürüm
  uyarısı veriyor, `uninstall` de kaldırma ipucu yazıyordu. Artık klasör yalnızca Kimi'nin kayıt dosyasında
  (`plugins/installed.json`) geçiyorsa kurulu sayılır. Kayıt dosyası yoksa ya da okunamıyorsa eskisi gibi klasöre
  güvenilir.

### Denendi
- Bu Mac'te gerçek kurulumla, yalnızca okuyarak (24 Aralık 2026; Claude masaüstü 19.56994.1, Claude Code 2.1.357):
  iki eklenti Claude uygulamasından hesaba eklendikten ve terminalde `claude` bir kez açıldıktan sonra
  `theaipanel integrate --dry-run --tools claude` Claude Code'u `theaipanel@synced` diye atladı; düzeltmeden önce
  aynı komut kurulum yapacağını söylüyordu. `theaipanel update --check` Kimi için yanlış uyarıyı artık vermiyor;
  `theaipanel uninstall --dry-run` Claude hesabındaki eklentinin ipucunu yazıyor, Kimi ipucunu yazmıyor.
- Claude hesabından gelen eklentinin diskteki düzeni belgelenmiş değil; bu Mac'te gördüğümüz düzene göre yazıldı.
  Claude düzeni değiştirirse `integrate` eklentiyi göremeyebilir (o durumda eski davranışa döner). Windows ve Linux'ta
  Claude masaüstünün veri klasörü alışılmış yerinde aranır; oralarda denenmedi.
- Antigravity kurulumu yalıtılmış bir ev klasöründe denendi: `agy` 1.6.3 ve Gemini uygulamasının içindeki `agy`
  1.5.31, iki eklentiyi de GitHub adresinden kurdu (birer beceri, birer MCP sunucusu). Gerçek uygulamada iki eklenti
  Plugins → Installed altında görüldü; o kurulum indirilmiş klasörden yapılmıştı.
- Gerçek uygulamalarda görülenler (kullanıcının ekranlarından): iki eklenti Claude uygulamasının Claude ve Code
  sekmelerinde, ChatGPT uygulamasının Codex bölümünde, Kimi Code masaüstünde (1.8.0; Install custom plugin ile
  GitHub adresinden) ve Kimi uygulamasının Work sekmesinde (3.2.35; sohbetten kurdurularak) kurulu göründü. Kimi'nin
  Chat sekmesindeki Plugins sayfasında görünmediler. ChatGPT uygulamasında pazarı terminalsiz ekleme penceresi (Plugins → Add → Add a
  marketplace) görüldü ve belgeye yazıldı, ama gönderilip denenmedi. **Görülmeyenler:** Claude'daki Remove ve Check
  for updates adımları, Codex'te eklentiyi uygulamadan + ile kurmak, Antigravity'deki ⋮ menüsü; bunlar araçların belgelerinden yazıldı. Kimi Code
  masaüstünde eklentinin becerisinin `/` listesindeki görünümü ve panelin MCP sunucusunun bir oturumda bağlanması da
  henüz görülmedi.
- Testler: `tests/test_entegre.py` (3 yeni), `tests/test_guncelle.py` (2 yeni), `tests/test_kaldir.py` (1 yeni).

## [0.13.3] - 2026-12-23

`integrate` ile eklenti arasındaki ayrım artık komutun kendisinde ve belgelerde açık: `integrate` aracı terminalden
kullananlar içindir ve eklenti kurmaz; eklenti, aracın masaüstü uygulamasını kullananlar içindir. `integrate` aynı
araca iki kez kurulumu önler. Eklenti paketlerine Kimi Code tanımı eklendi. `uninstall` için `--all` eklendi.
TheAIWorkers programı (0.1.4) ve VS Code eklentileri (0.1.1) değişmedi; `theaiworkers integrate` aynı çekirdeği
kullandığından theaipanel 0.13.3 ile aynı davranır. TheAIWorkers'ın eklenti klasörüne (`plugin-workers/`) yalnızca
Kimi Code tanımı eklendi; sürümü 0.1.4 kaldı.

### Eklendi
- **`integrate` ne kurduğunu söyler.** Soru listesinden önce ve kurulumdan sonra: bu komut eklenti (plugin) kurmaz,
  her araca bir beceri dosyası (Skill) ve MCP sunucusu kaydı ekler; panel bu yüzden aracın Plugins sayfasında değil,
  Skills ve MCP sunucuları listelerinde görünür. Masaüstü uygulamasında eklenti olarak kullanmak isteyenler için
  bulunan her aracın eklenti kurma adımı da yazılır.
- **`integrate` çift kurulumu önler.** Seçilen araçta ürün zaten eklenti olarak kuruluysa o araç atlanır ve nedeni
  yazılır; soru listesinde aracın yanında `[eklenti olarak zaten kurulu]` görünür. Yine de kurmak için
  `theaipanel integrate --tools <araç> --force`; o zaman çift kurulum uyarısı ve geri alma komutu yazılır. Kurulu
  eklenti yalnızca okunarak bulunur: Claude Code `~/.claude/plugins/installed_plugins.json` (pazarın eski adıyla
  kurulmuş `theaipanel@theaipanel` de), Codex `config.toml` içindeki `[plugins."..."]`, Antigravity
  `~/.gemini/config/plugins/<ad>`, Kimi Code `~/.kimi-code/plugins/installed.json`. VS Code'da bu denetim zaten vardı.
  `theaipanel update` beceri kopyalarını `--force` ile tazelediği için bundan etkilenmez.
- **Kimi Code eklentisi.** `plugin/` ve `plugin-workers/` klasörlerine Kimi Code'un aradığı tanım dosyası
  (`kimi.plugin.json`) eklendi: beceri klasörü ve MCP sunucusu (öteki araçlardaki başlatıcının aynısı; Kimi Code yol
  içeren komutu yok saydığı için komut `/bin/sh` yerine `sh`). Kimi Code'da (terminaldeki `kimi` ve `kimi app`
  masaüstü; ikisi aynı kurulumu paylaşır) bir oturumda
  `/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` ile kurulur; masaüstünde aynı adres
  Settings → Plugins → Install custom plugin alanına yapıştırılır. `uninstall` kurulu Kimi Code eklentisinin kaldırma
  komutunu (`/plugins remove`) yazar. `update` Kimi Code eklentisini yenileyemez (Kimi Code'da bunu yapan komut yok);
  eklenti eskiyse yeniden kurma komutunu "güncelleyemedikleri" listesinde yazar.
- **`theaipanel uninstall --all`.** `--models`, `--data` ve `--self` birlikte yazılmış gibi çalışır (bu sırayla). Her
  bölüm yine kendi onayını sorar; `--yes` bu soruları geçmez.

### Değişti
- **`uninstall` metni seçeneklerin birlikte yazılabildiğini söyler.** `--data`, `--models` ve `--self` zaten aynı
  komutta kullanılabiliyordu; onay öncesindeki "Geride kalanlar" satırı, kapanıştaki "Diğer seçenekler" satırı ve
  `theaipanel help` artık bunu ve `--all`'u yazar.
- **Belgeler terminal ile masaüstü uygulamasını ayırır.** `docs/ajanlar.md` iki yolu karşılaştıran bir tabloyla
  açılır (kimin için, ne kurar, araçta nerede görünür), panelin bir araçta iki kez göründüğü durumu nasıl
  tanıyacağınızı ve her masaüstü uygulamasında eklentinin nerede göründüğünü anlatır. `docs/kilavuz.md`,
  `docs/hizli-baslangic.md`, `README.en.md` ve `workers/README.md` aynı ayrımı kısaca söyler. Eklenti bölümünün başlığı
  "Eklenti olarak kurmak (masaüstü uygulamaları için)" oldu; eski bağlantılar sayfanın başına düşer.
- **Kimi'nin iki masaüstü uygulaması ayrı anlatılır.** Work ve Chat sekmeli Kimi uygulaması kendi klasörünü kullanır;
  `integrate` ona ulaşmaz, panel ona eklenti olarak kurulur. `kimi app` ile açılan Kimi Code masaüstü ise Kimi'nin
  belgesine göre terminaldeki `kimi` ile aynı beceri klasörünü ve `mcp.json` dosyasını okur; `integrate --tools kimi`
  ona da yeter.

### Denendi
- Bu Mac'te gerçek kurulumla (23 Aralık 2026, Claude Code 2.1.357, Codex 0.177.4, Antigravity 1.6.3, Kimi Code 2.9.0):
  `theaipanel integrate --dry-run` Claude Code'daki (`theaipanel@theaipanel`) ve Codex'teki (`theaipanel@ahmopasha`)
  eklentiyi buldu ve iki aracı atladı. Çift kurulumun Claude Code ve Codex'te nasıl göründüğü kullanıcının
  ekranlarından alındı.
- Masaüstü uygulamalarındaki arayüz adımları (Claude masaüstünde + menüsü, Codex ve Antigravity'de Plugins sayfası)
  araçların kendi belgelerinden yazıldı, uygulamalarda tek tek denenmedi; hangisinin denendiği `docs/ajanlar.md`
  tablosunda yazar.
- Kimi Code eklentisi terminaldeki Kimi Code 2.9.0 ile, yalıtılmış bir ayar klasöründe (`KIMI_CODE_HOME`) ve yerel
  klasörden denendi: `/plugins install <depo>/plugin` ve `<depo>/plugin-workers` tanımı kabul etti (durum "ok",
  birer beceri), iki MCP sunucusu da bağlandı (9 ve 12 araç) ve `integrate` kurulu eklentiyi Kimi'nin yazdığı kayıttan
  buldu. Tanımın kuralları Kimi Code'un kurulu kodundan okundu. **Denenmeyenler:** GitHub adresinden kurulum (adres
  biçimi Kimi belgesinden; bu sürüm yayımlanmadan denenemez) ve Kimi Code masaüstünün arayüzü (uygulama bu Mac'te
  kurulu değildi). Gerçek bir Kimi oturumunda eklentinin becerisinin çağrılması da denenmedi (yalıtılmış klasörde
  hesap yoktu).
- Testler: `tests/test_entegre.py` (10 yeni), `tests/test_kaldir.py` (2 yeni), `tests/test_eklenti.py` (2 yeni),
  `tests/test_guncelle.py` (1 yeni); `tests/test_workers.py` Kimi tanımını da denetler.

## [0.13.2] - 2026-12-22

`theaipanel update` Antigravity eklentisini de yeniler ve Kimi masaüstünün kaynak klasörünü güncel tutar. Başka kod
değişmedi. TheAIWorkers (0.1.4) ve VS Code eklentileri (0.1.1) değişmedi; `theaiworkers update` aynı çekirdeği
kullandığından theaipanel 0.13.2 ile aynı işi yapar.

### Eklendi
- **`update` Antigravity eklentisini kendisi yeniler.** Eklenti, Claude Code'un ya da Codex'in aynı çalıştırmada
  yenilenen kopyasından yeniden kurulur (`agy plugin install <klasör>`; var olan kurulumun yerine geçer). Komut önceki
  adımlar bittikten sonra kurulur, çünkü Claude Code yeni sürümü yeni bir klasöre koyar. Kopya Antigravity'dekinden
  yeni değilse adım atlanır ve nedeni yazılır. `agy plugin import claude` kullanılmaz: o komut Claude Code'daki bütün
  eklentileri Antigravity'ye aktarır, `update` yalnızca bizim eklentimize dokunur. Bu yolla kurulunca Antigravity'de
  eklentinin kaynağı "claude-code" yerine "antigravity" görünür; içerik aynıdır. Claude Code'da da Codex'te de eklenti
  yoksa ya da `agy` komutu bulunamazsa komut bunu ve ne yapılacağını not olarak yazar.
- **`update` Kimi masaüstünün kaynak klasörünü yeniler.** Kimi masaüstünde eklentiyi güncelleyen bir komut yoktur:
  Update düğmesi eklentiyi, Kimi'ye kaydedildiği kaynak klasörden yeniden kopyalar ve o klasördeki sürüm kurulu
  olandan farklıysa görünür. `update` o klasörde yalnızca iki dosyayı yeniler (`skills/<ad>/SKILL.md` ve
  `kimi.plugin.json` içindeki sürüm); Kimi'nin kurulu kopyasına dokunmaz. Kullanıcıya Kimi'de **Plugins → Personal**
  sekmesinde Update'e basmak kalır; komut bunu sonunda söyler. Kimi'ye "depoyu eklentiye çevir" cümlesi yalnızca ilk
  kurulumda gerekir. Klasörde bizim becerimiz yoksa ya da pazar kaydı bulunamazsa komut hiçbir şeye dokunmaz ve
  bunu not olarak yazar.

### Değişti
- **"Bu komutun güncelleyemedikleri" listesi yalnızca gerçekten elle yapılacakları gösterir.** Antigravity ve Kimi
  masaüstü eklentileri güncelse satır yazılmaz; Kimi satırı kurulu sürümü de söyler.
- **Codex adımının açıklaması.** `codex plugin marketplace upgrade` kurulu eklentinin önbelleğini de yeniler; açıklama
  artık bunu söyler. Ayrı bir eklenti komutu gerekmez ve çalıştırılmaz.

### Denendi
- Araçların gerçek komutlarıyla, yalıtılmış ayar klasörlerinde 0.13.0'dan 0.13.1'e geçiş (22 Aralık 2026): Claude Code
  2.1.355 (pazar yerini yenile, eklentiyi güncelle), Codex 0.177.4 (pazar yerini yenilemek önbelleği de yeniler),
  Antigravity 1.6.2 (`agy plugin install` var olanın yerine geçer; `import claude` başka eklentileri de aktarır).
  Kimi adımı bir Kimi kurulumunun kopyasında denendi; Kimi'nin Update düğmesini o klasördeki sürüme göre gösterdiği
  uygulamanın kodundan okundu, düğmenin belirdiği gerçek uygulamada ayrıca görülmedi. Testler `tests/test_guncelle.py`
  (9 yeni test).

## [0.13.1] - 2026-12-22

0.13.0'daki büyüme payı gerçek modelle ölçüldü; ölçümün gösterdiği bir yan etki için düzeltme istemine bir kural
eklendi. Başka kod değişmedi. TheAIWorkers (0.1.4) ve VS Code eklentileri (0.1.1) değişmedi.

### Değişti
- **Düzeltici, yazar bilgisi beklese de kesin yanlışı metinde bırakmaz.** Düzeltme istemine bir kural eklendi: yazar
  bilgisi beklenen maddede de bilgi gerektirmeyen kısım uygulanır; maddenin yanlış olduğunu gösterdiği ifade metinde
  olduğu gibi bırakılıp yanına yalnızca `[YAZAR: ...]` notu konmaz. Doğrusu taslaktan ya da maddeden çıkıyorsa yazılır,
  çıkmıyorsa ifadenin neden geçerli olmadığı tek cümleyle yazılır. Aşağıdaki ölçümde 0.13.0'ın düzelticisi uzun örnekte
  üç yanlış ifadeyi yerinde bırakmıştı; kuralla yinelenen koşuda yazar beklemeden düzelen sorun 3'ten 8'e çıktı, metin
  paydan kısa kaldı (1281 kelime, pay 1661). Kural tek koşuda ölçüldü.

### Ölçüldü
- **Düzeltmedeki büyüme payı gerçek modelle ölçüldü (22 Aralık 2026).** 0.13.0 ile gelen önlem, önceki ölçümün dört
  koşusunda aynı plan ve aynı kararlarla yeniden denendi; yalnızca düzeltici çağrıldı. 93 kelimelik not önce 920 ile
  1378 kelimeye çıkmıştı, şimdi 434 ile 588 kelimeye çıktı; 821 kelimelik plan 2448 yerine 1403 kelime oldu
  (`[YAZAR: ...]` notları dahil). Pay dört koşunun üçünde ilk çağrıda tutuldu, birinde sıkılaştırma çağrısı metni payın
  altına indirdi. Kısa örnekte düzelen sorun sayısı değişmedi (7'de 6). Uzun örnekte düzeltici daha çekingen kaldı:
  yazar beklemeden düzelen sorun 6'dan 3'e indi, üç yerde yanlış ifade metinde kaldı ve yanına yalnızca soru kondu.
  Yukarıdaki kural bunun üzerine eklendi; kuralla aynı koşu 1707 kelime oldu (notlar dahil). Ölçüm küçüktür (beş koşu,
  tek model). Ayrıntı: `docs/tek-model-ve-panel.md`, "Ek ölçüm" bölümü; ham kayıtlar `kiyas/buyume/`.

## [0.13.0] - 2026-12-21

Önceki incelemelerden ertelenen işler tek sürümde: düzelticinin metni şişirmesine karşı önlem, karar adımında
kartlar arası bağlantı ve klavye kısayolları, inceleme başlamadan çağrı ve süre tahmini, hazır ayarlar, kısa özet,
düzelticinin beyanlarının denetimi, Word (.docx) desteği, gömülü yazı tipi ve tek komutluk örnek çalışma.
TheAIWorkers (0.1.4) ve VS Code eklentileri (0.1.1) değişmedi.

### Eklendi
- **`theaipanel demo` ve "Örnek çalışmayı dene" düğmesi.** Kurulumdan hemen sonra, ayar ve hesap olmadan akışı
  gösterir: pakette gelen kısa metinle bir çalışma açar, ilk turu çalıştırır ve karar adımını tarayıcıda açar
  (`--no-ui` açmaz). Örnek, genel ayarlarınız ne olursa olsun kendi ayarlarında deneme aracını kullanır: gerçek model
  çağrılmaz, hiçbir yere veri gönderilmez, genel ayarlar değişmez. Çalışmanın ayar dosyası elle değiştirilip başka bir
  araç seçilirse örnek başlatılmaz.
- **Word (.docx) belgesi okuma ve yazma; ek paket gerekmez.** `theaipanel new <ad> --text rapor.docx`, web
  arayüzünün dosya yükleme alanı ve ajan araçları (`panel_new_work`) Word belgesini Markdown'a çevirir: başlıklar
  (Türkçe Word'ün stil adları dahil), paragraflar, kalın ve eğik yazı, madde imli ve numaralı listeler, tablolar.
  Resimler, dipnotlar, yorumlar, üstbilgi ve silinmiş (izlenen) metin alınmaz; atlanan resim sayısı bildirilir.
  `theaipanel export <çalışma>` ve Son metin sekmesindeki "Word olarak indir (.docx)" düğmesi son metni (bitmediyse
  güncel taslağı) Word belgesi olarak verir. Makro içeren, DTD taşıyan ya da çok büyük belge reddedilir; yüklenen
  belge diske yazılmaz.
- **İnceleme başlamadan önce çağrı ve süre tahmini.** Gönderim onayında (web, ajan araçları) ve `theaipanel review`
  çıktısında ilk turda ve en çok tur sayısında kaç model çağrısı yapılacağı ve yaklaşık ne kadar süreceği yazar.
  Süre bu bilgisayardaki önceki çalışmaların çağrı sürelerinden hesaplanır; kayıt yoksa yalnızca çağrı sayısı yazılır.
- **Hazır ayarlar (web).** Çalışmanın Ayarlar sayfasında ve yeni çalışmanın ikinci adımında Hızlı (2 hakem, en çok
  3 tur), Dengeli (3 hakem, 5 tur) ve Titiz (bütün hakemler, 6 tur) düğmeleri formu doldurur; kaydetmez.
- **Kısa özet.** `summary.md` ve Özet sekmesi birkaç satırlık "Kısaca" bölümüyle başlar (durum, tur ve madde
  sayıları, metnin uzunluğundaki değişim, uyarılar); tabloların tamamı "Ayrıntılı rapor" altındadır.
  `theaipanel status` kısa özeti, `theaipanel status --full` hepsini basar.
- **Düzelticinin beyanları denetlenir.** Her turdan sonra panel düzelticinin raporunu metindeki değişiklikle
  karşılaştırır: bilinmeyen madde numarası, aynı madde için çelişen beyan, "yazara bırakıldı" denip `[YAZAR: ...]`
  notu konmamış yer, silinmiş yazar notu, "uygulandı" denip metni değişmemiş madde, rapora yazılmamış ekleme.
  Bulgular tur raporuna, `round.json`'a ve son kabul raporuna uyarı olarak yazılır; hiçbir şey kendiliğinden geri
  alınmaz, model çağrılmaz.
- **Karar adımında kartlar arası bağlantı.** Bir madde başka bir maddeye bağlıysa (tekrar bağı ya da metninde geçen
  numara) kartta "İlgili maddeler" satırı çıkar; düğme öteki kartın o anki kararını gösterir ve o karta götürür.
- **Klavye kısayolları (karar adımı).** `j` ve `k` ile maddeler arasında gezilir, `a` kabul, `r` ret, `?` kısayol
  listesi. Yazı alanına yazarken ve bir pencere açıkken devreye girmez.
- **Tanıtım sayfası.** `docs/index.html`: GitHub Pages için tek dosyalık, dış kaynak yüklemeyen sayfa.

### Değişti
- **Düzeltici metni gereğinden çok uzatırsa panel bunu görür ve sıkılaştırır.** Gerçek modellerle yapılan ölçümde
  düzeltici metni 3 ile 15 katına çıkarmıştı. Artık her tura bir kelime payı verilir (kabul edilen madde başına 40
  kelime, en az metnin %10'u; `growth:` ayarı, `null` kapatır) ve pay isteme yazılır. İstem ayrıca en küçük yeterli
  değişikliği, istenmedikçe yeni başlık, tablo, liste ve örnek eklememeyi ister. Pay aşılırsa panel uyarır,
  düzelticiden bir kez sıkılaştırma ister (korunan cümleler ve kabul edilen değişiklikler korunur) ve sonucu tur
  raporuna yazar. Bu önlemin gerçek modellerdeki etkisi henüz ölçülmedi; testler deneme aracıyladır.
- **Web arayüzünün yazı tipi paketle gelir.** Inter (SIL Open Font License 1.1, lisans metni
  `ui/static/yazi/OFL.txt`); arayüz her işletim sisteminde aynı görünür. Dışarıdan hiçbir şey yüklenmez; içerik
  güvenlik politikasına yalnızca `font-src 'self'` eklendi. Paket yaklaşık 135 KB büyüdü.
- **Web arayüzünün kodu parçalara ayrıldı.** `app.js` yedi modüle bölündü (karar adımı, son taslak, ayarlar, yerel
  modeller, kim ne yaptı, ortak parçalar). Davranış değişmedi; derleme adımı yine yok.
- **README'nin ilk denemesi iki komut:** `pipx install theaipanel` ve `theaipanel demo`.
- **Kıyas kayıtları taşındı.** `docs/kiyas/` klasörü depo kökünde `kiyas/` oldu (ham kayıtlar belge değildir;
  `docs/` artık GitHub Pages'e de hizmet ediyor). `scripts/kiyas.py` ve ölçüm sayfasındaki bağlantılar güncellendi.
- **Sorular için Tartışmalar.** Sorun bildirme sayfası ve README, soru ve fikirler için GitHub Tartışmalar bölümüne
  yönlendirir.
- **VS Code eklentilerinin Open VSX yayını anahtarsız.** `yayin-vscode.yml` Open VSX'e artık yalnızca Trusted
  Publishing (GitHub OIDC) ile yükler; depo gizli anahtarı `OVSX_PAT` okunmaz ve depoda Open VSX anahtarı tutulmaz.
  PyPI ve VS Code Marketplace yayınları zaten böyleydi. Kullananlar için değişen bir şey yoktur.

## [0.12.4] - 2026-12-19

Düzeltme sürümü: 0.12.3.3'ün dış incelemesinde, çalıştırılabilir sekiz testle gösterilen yedi hata ve aynı kökten
çıkan kardeş durumlar. Hepsi «yazarın kararı ile panelin gösterdiği aynı mı?» sorusuyla ilgili. TheAIWorkers (0.1.4)
ve VS Code eklentileri (0.1.1) değişmedi.

### Düzeltildi
- **Değiştirerek onayladığınız düzeltme sonraki aşamalara sizin yazdığınız hâliyle gider.** Editörün önerdiği eylemi
  karar adımında değiştirip (ör. «Saati 11 yap» yerine «Saati 12 yap») kabul ettiğinizde, sonraki turun hakemleri ve
  bağımsız hakem yalnızca maddenin başlığını (editörün ilk önerisini) görüyordu; düzeltmenin doğru uygulanıp
  uygulanmadığını eski hedefe göre denetleyebiliyorlardı. Artık hakemlere ve bağımsız hakeme onayladığınız eylem ve
  yer yazılır, eylemi değiştirdiyseniz geçerli olanın sizinki olduğu ayrıca belirtilir. Editör sonraki turda geçerli
  eylemi görür; düzelticiye de başlığın değil «Yapılacak» satırının geçerli olduğu söylenir.
- **Metne işlendiği doğrulanamayan düzeltme «uygulandı» diye gösterilmez.** Düzeltici bir maddeyi uyguladığını
  bildirip metni değiştirmediğinde, son kabulde bu madde uygulanan kritik/önemli maddelerle aynı listede ve aynı
  sayıda çıkıyordu. Artık üç durum ayrıdır ve her yerde ayrı yazılır (komut satırı, `son-kabul.md`, web iletisi,
  `run.json`): metne işlendiği doğrulanamayanlar, uygulanamayanlar ve metne işlenip hiçbir hakemin görmediği
  değişiklikler. Bitiş özeti (`summary.md`) de bu maddeleri artık «Yazar bilgisi olmadan açık bırakıldı» başlığı
  altında değil, kendi başlıklarında gösterir.
- **Son taslak başka yerde değiştiyse kaydetmediğiniz metin silinmez.** Son kabuldeki düzenleyicide yazarken taslak
  başka bir sekmede ya da bir ajan aracında değişirse kayıt reddediliyor, sayfayı yenilediğinizde ise tarayıcıda
  duran metniniz sessizce siliniyordu. Artık yenilemede iki sürüm birlikte gösterilir: güncel taslak sayfada,
  kaydetmediğiniz metin salt okunur bir kutuda. Metninizi kopyalayabilir, düzenleyicide açabilir ya da silebilirsiniz;
  siz seçene kadar hiçbir şey kaydedilmez ve son kabul verilemez. Kaydet'e bastığınız andaki metin de, kayıt
  reddedilse bile tarayıcıda kalır.
- **Açıklamasız `[YAZAR]` alanları da sayılır.** Panel yalnızca `[YAZAR: soru]` biçimindeki notları sayıyordu;
  düzelticinin tablolara bıraktığı yalın `[YAZAR]` alanları son kabul uyarısına, `son-kabul.md` listesine, tarayıcıdaki
  sayaca ve «sonraki nota git» düğmesine girmiyordu (ölçümdeki bir son metinde 72 not sayılırken 44 boş alan
  sayılmamıştı). Artık ikisi de sayılır; yalın alanlar listede satır numarası ve çevresindeki sözlerle gösterilir.
  Yalın alanlar kelime sayısına ve alıntı eşleşmesine de girmez.
- **Bağımsız hakemi değiştirip geri aldığınızda sonuç etkin modele aittir.** Bağımsız hakem A ile çalıştıktan sonra
  B'ye çevrilip yine çalıştırıldığında ve ayar A'ya geri alındığında, son kabul raporu ve bitiş özeti B'nin sonucunu
  A'nınmış gibi gösteriyordu. Artık her yüzey o taslağın etkin rol ayarıyla alınmış sonucunu seçer; A'nın eski sonucu
  yeniden kullanılıyorsa `holdout/holdout.md` ve `report.json` da A'nın raporuna çevrilir (B'nin raporu
  `report-<zaman>.json` olarak geçmişte kalır).
- **Yalnızca önemi değişen kendi maddeniz iki kez gönderilmez.** Karar adımında kendi eklediğiniz bir maddenin önemi
  (ya da yeri, notu) başka yerde değiştiyse çakışma kutusu farkı göstermiyordu («Adresi ekle» iki tarafta da aynı
  görünüyordu) ve «Kaydetmediğim seçimleri uygula» maddeyi iki kopya olarak gönderiyordu. Artık fark eden alan
  yazılır ve aynı eylemi taşıyan madde tek madde olarak, tarayıcıdaki hâliyle gider; yalnızca güncel kayıtta olan
  maddeleriniz korunur.
- **Satır sonu olmayan metinde fark satırları birleşmez.** Metnin son satırında satır sonu yoksa farkta silinen ve
  eklenen satır tek satırda (`-Saat 10.+Saat 11.`) çıkıyordu. Tur farkı, baştan sona fark (web ve `son-kabul.md`) ve
  görev tanımı farkı artık satırları ayrı yazar ve `diff` araçlarındaki gibi «satır sonu yok» notunu düşer.

### Değişti
- **Karar kartında satır içi kod.** Başlık, gerekçe ve soru metinlerindeki `` `...` `` ifadeleri kartta kod olarak
  gösterilir (ters tırnaklar düz metin olarak görünüyordu). Metin HTML olarak yorumlanmaz; yıldız ve alt çizgi vurgu
  sayılmaz.
- **README'deki güvence cümlesi gerçeği söylüyor.** «Yalnızca kabul ettiğiniz düzeltmeler uygulanır» cümlesi, ölçümde
  düzelticinin kabul edilen maddelerin ötesinde değişiklik yapabildiği görüldüğü için değişti: hangi önerilerin
  düzelticiye gideceğini siz belirlersiniz; düzeltici ek değişiklikler yapabilir; son kabulden önce ilk metinle son
  taslağı karşılaştırabilir ve metni düzenleyebilirsiniz. İngilizce sayfada da aynı.
- **Ölçüm sayfasında yazarın yükü düzeltildi** ([docs/tek-model-ve-panel.md](docs/tek-model-ve-panel.md)): zor
  örneğin son metinlerinde yazarı bekleyen yer 27, 72 ve 16 değil, boş alanlarla birlikte 66, 116 ve 16'dır.
- **Aynı güvence cümlesi öteki tanıtım metinlerinde de düzeltildi:** Agensi sayfası için hazırlanan metinler
  (`agensi/LISTING.md`, `agensi/FORM.md`) ve Agensi paketinin README'si artık «applies only what you accepted» demez.
  Deneme aracını anlatan cümleler (README, hızlı başlangıç) sözün yalnızca deneme aracı için geçerli olduğunu yazar.
  Web arayüzündeki «Nasıl çalışır?» ve kılavuz, düzelticinin plan dışında değişiklik yapabileceğini ve boş `[YAZAR]`
  alanlarını da anar.
- İngilizce sayfaya ([README.en.md](README.en.md)) kardeş araç TheAIWorkers eklendi.

## [0.12.3.3] - 2026-12-19

Tanıtım sürümü: iki dış incelemenin «ilk ekran» önerileri. Panelin davranışı değişmedi; değişen README, belgelerin
yerleşimi ve geri bildirim yoludur. TheAIWorkers (0.1.4) ve VS Code eklentileri (0.1.1) değişmedi.

### Değişti
- **README kısaldı** (413 satırdan 123 satıra): ilk ekranda panelin hangi sorunu çözdüğü, gerçek modelli bir
  incelemeden bir karar kartı, abonelik gerektirmeyen iki dakikalık deneme (çay örneği), ölçümün özeti ve ilk izlenim
  daveti var. Hiçbir içerik silinmedi: web arayüzü, ajan araçları, VS Code, yerel modeller, komutlar, yapılandırma, dil
  ve platformlar, kapladığı yer bölümleri olduğu gibi **[docs/kilavuz.md](docs/kilavuz.md)** sayfasına taşındı.
  «Bir bakışta» tabloları ve «metin nereye gider» tablosu README'de kaldı.
- **Ölçümün özeti README'de, panelin aleyhine olanlarla birlikte:** güçlü tek model sorunların neredeyse hepsini tek
  başına buldu ve panel bu sayıyı belirgin biçimde artırmadı; editör hatalı düzeltme önerilerini çoğu kez ayıkladı,
  bir koşuda plana aldı ve son metne yeni bir hata girdi; bedeli 5 kat çağrı ve 1,5 ile 3 kat süre. Ayrıntı:
  [docs/tek-model-ve-panel.md](docs/tek-model-ve-panel.md).
- **İlk deneme çay örneğiyle:** README'deki ilk komutlar artık `new cay --example` kullanır (deneme aracıyla iki
  karar kartı çıkar). Yedi sorunlu yedekleme örneği (`--showcase`) gerçek modeller içindir ve kılavuzda anlatılır.

### Eklendi
- **Gerçek modelli karar kartı görüntüsü** (`docs/img/karar-karti-gercek.png`): ölçümün ilk koşusundaki karar
  adımından bir kart. Önceki ekran görüntüleri deneme aracıyla alınmıştı; onlar kılavuzda duruyor.
- **«İlk izlenim» formu** (`.github/ISSUE_TEMPLATE/ilk-izlenim.yml`): tek soru, kurulum gerektirmez, Türkçe ya da
  İngilizce yanıtlanır. Hata formu teknik bildirimler için olduğu gibi kaldı.
- **İngilizce sayfa** ([README.en.md](README.en.md)): README'nin ilk ekranının İngilizcesi. Arayüzün, iletilerin ve
  raporların şimdilik yalnızca Türkçe olduğunu açıkça yazar.

## [0.12.3.2] - 2026-12-18

Kanıt sürümü: panelin tek bir modele göre ne kazandırdığının gerçek modellerle ilk ölçümü. Panelin davranışı
değişmedi; yeni olan belge, ham kayıtlar ve tabloları yeniden hesaplayan betiktir. TheAIWorkers (0.1.4) ve VS Code
eklentileri (0.1.1) değişmedi.

### Eklendi
- **[Tek model mi, panel mi?](docs/tek-model-ve-panel.md)** İki metin, aynı görev tanımı ve ölçütle üçer kez
  incelendi; tek hakemin, bütün hakemlerin ve editörün planının sonuçları karşılaştırıldı. Birinci metin yedi sorunlu
  yedekleme örneğidir (`new --showcase`); ikincisi bu ölçüm için yazılmış, 13 sorunu bölümler arasına saklanmış 821
  kelimelik bir düzenleme planıdır. Özet: güçlü modeller iki örnekte de sorunların neredeyse hepsini tek başına buldu
  (kolay örnekte üçü de 7/7; zor örnekte Gemini 13/13, Codex ve Claude 12/13), yani panel bilinen sorun sayısını
  belirgin biçimde artırmadı. Fark yerel küçük modelde (2–3/7 ve 0–1/13, kritik sorun yok), anahtarda olmayan ek
  bulguların genişliğinde ve düzeltme önerilerinde görüldü. Editör gerçek hiçbir sorunu elemedi; hatalı düzeltme
  önerilerini altı koşunun beşinde ayıkladı, birinde plana aldı ve son metne yeni bir hata girdi. Bedeli beş kat çağrı
  ve yaklaşık 1,5 ile 3 kat süre. Sınırlar sayfanın sonunda: iki metin, üçer koşu, tek değerlendirici, tavan etkisi.
- **Ham kayıtlar ve puanlama** (`docs/kiyas/` ve `docs/kiyas/zor/`): her koşunun istemleri, hakem raporları, editör
  kaydı, karar dosyası, düzeltme raporu, son metni ve çağrı kayıtları; koşulardan önce yazılmış puanlama kuralları ve
  her bulgunun sınıflandırması. Zor örneğin metni, görev tanımı ve cevap anahtarı `docs/kiyas/zor/ornek/` altındadır.
- **`scripts/kiyas.py`** (kaynak depoda): sayfadaki tabloları ham kayıtlardan ve puanlama dosyasından yeniden
  hesaplar; model çağırmaz (`--veri docs/kiyas/zor` ikinci örnek içindir). `tests/test_kiyas.py` sayfadaki tabloların bu
  hesapla aynı olduğunu ve cevap anahtarlarının hiçbir isteme girmediğini denetler.

### Değişti
- **Vitrin örneğinin cevap anahtarı** (`new --showcase` ile gelen `cevap-anahtari.md`): bilerek konan yedi sorun aynı
  kaldı. Ölçümde hakemlerin bulduğu ve elle denetlenince gerçek çıkan altı sorun ayrı bir bölüm olarak eklendi; böylece
  bunları bulan bir hakem yanlış alarm sayılmaz. Güvenli olmayan `find -mtime` temizlik önerisi için de bir not var.

## [0.12.3.1] - 2026-12-18

Düzeltme sürümü: 0.12.2'yi inceleyen iki dış incelemenin bulduğu hatalar. Üçü yazarın kararını ve panelin verdiği sözü
doğrudan ilgilendiriyordu; incelemeyi yapanın yazdığı üç test 0.12.2'de başarısız oluyordu, şimdi geçiyor ve test
takımına girdi (`tests/test_panel_kararlari.py`). Yeni özellik yok; çalışma klasörlerinin biçimi değişmedi.
TheAIWorkers değişmedi (0.1.4). VS Code eklentileri 0.1.1.

### Düzeltildi
- **Tarayıcıdaki eski karar taslağı, daha yeni kararların üzerine yazılabiliyordu.** Karar sayfası kaydedilmemiş
  seçimleri tarayıcıda saklar. Kararlar o arada başka bir yerde (başka sekme, ajan aracı, komut satırı) kaydedildiyse
  sayfa eski taslağı güncel kaydın üzerine uygulayıp güncel sürüm kimliğiyle gönderiyordu; sunucu bu isteği eskimiş
  diye tanıyamıyor, yeni kararlar ve kendi maddeleriniz kaybolabiliyordu. Artık taslağın dayandığı sürüm güncel
  kayıtla karşılaştırılır. Uyuşmuyorsa güncel kayıt gösterilir, iki sürümün farkları madde madde listelenir ve siz
  «Güncel kayıtla devam et» ya da «Kaydetmediğim seçimleri uygula» demeden hiçbir şey kaydedilmez. Uygularsanız
  güncel kayıttaki kendi maddeleriniz silinmez. Aynı sürümden gelen taslak eskisi gibi geri yüklenir.
- **Düzelticinin «uyguladım» dediği ama metinde bulunmayan değişiklik uygulanmış sayılıyordu.** Düzeltici iki
  değişiklikten yalnızca birini yapıp ikisini de yaptığını bildirdiğinde panel ikisini de «uygulandı» diye kaydediyor
  ve sonraki turun hakemlerine yapılmayan değişikliği «metne işlendi» diye bildiriyordu. Artık düzelticinin bildirdiği
  cümle düzeltilmiş metinde yoksa yalnızca o madde «doğrulanamadı» olur ve açık kalır; öteki maddeler etkilenmez.
  Sonraki hakemlere bu madde «işlendi» diye değil, ayrı bir başlıkta «metinde yapılıp yapılmadığını denetle» diye
  verilir. Cümle bildirilmeyen işlerde (ör. silme) bu denetim yapılamaz, beyan olduğu gibi alınır.
- **Görev tanımı değişse de bağımsız hakemin eski raporu son kabule taşınıyordu.** Rapor yalnızca taslağın özetine
  bağlıydı; okur ya da ölçüt değişip metin aynı kaldığında eski görev için yazılmış bulgular yeni son kabul raporunda
  görünüyor, hakem yeniden çalışmıyordu. Artık rapor, hakeme giden istemin tamamına (görev tanımı, ölçüt, önceki
  kararlarınız) ve rol ayarına (araç, model, çaba) da bağlıdır; biri değiştiyse eski rapor geçmişte kalır ve bağımsız
  hakem açıksa güncel görevle yeniden çalışır. Eski sürümün kayıtları saklanan istem dosyasıyla karşılaştırılır.
- **Bütün kararlar verildikten sonra «Kalan 0 öneriyi kabul et / reddet» düğmeleri ekranda kalıyordu.** Düğmelerin
  kabı `display: flex` aldığı için gizleme özelliği etkisizdi. Artık `hidden` özelliği bütün arayüzde geçerli.
- **`theaipanel update` pipx kurulumunu bulamayabiliyordu.** pipx hata akışına bir uyarı yazdığında geçerli JSON
  okunamıyor ve araç «pipx ile kurulmamış» sayılıyordu. JSON artık yalnızca standart çıktıdan okunur. pipx var ama
  listesi okunamıyorsa bu «kurulu değil» diye gösterilmez: kurulu sürümlerin bilinmediği söylenir, hiçbir paket
  güncellenmez ve komut 1 ile çıkar.
- **VS Code eklentileri (0.1.1): sekmenin CSP anahtarı kriptografik kaynaktan.** `vscode/ortak/kopru.ts` nonce'u
  `Math.random()` ile üretiyordu; artık `crypto.randomBytes` kullanılıyor.

### Değişti
- **Son kabulde önce bütünün farkı.** Son kabul ekranı ve `son-kabul.md` artık ilk metniniz ile son taslak arasındaki
  farkla başlar; kabul düğmeleri onun altındadır ve «Sıra sizde» penceresi kapanınca odak bu farka gider. Eskiden
  yalnızca son turun farkı gösteriliyordu; önceki turlarda yapılan değişiklik son kabulde görünmüyordu.
- **`theaipanel verify` kaynak kurulum ister ve bunu söyler.** Gerçek yalıtım testleri pakete girmez; sürüm uyarısı,
  komutun yardım metni, hata iletisi ve README'deki komut tablosu artık bunu ve nasıl çalıştırılacağını yazar.
- **Bağımsız hakem raporundaki ifade netleşti.** «Yalnızca son taslağı gördü» yerine: diğer modellerin raporlarını
  görmedi; son taslağı görev tanımınız, ölçütünüz ve önceki kararlarınızla birlikte değerlendirdi.
- `son-kabul.md` içindeki fark blokları, metnin kendi kod çitleri (```) yüzünden erken kapanmaz.

## [0.12.2] - 2026-12-18

Tek komutla güncelleme (`theaipanel update`) ve VS Code eklentilerinin yayın iş akışı; TheAIWorkers 0.1.4 ile birlikte
(`theaiworkers update`, theaipanel>=0.12.2). Çalışma ve görev klasörlerinin biçimi değişmedi.

### Eklendi
- **`theaipanel update`: tek komutla güncelleme** (0.12.2, TheAIWorkers 0.1.4 ile). Pazar yerimizdeki araçları
  birlikte günceller: pipx'teki `theaipanel` ve `theaiworkers` (yalnızca bunlar; `pipx upgrade-all` kullanılmaz),
  theaiworkers'ın kendi ortamındaki theaipanel (theaiworkers'ın istediği aralıkta), sürümü eski Claude Code
  eklentileri (kurulu anahtarla, eski `theaipanel@theaipanel` dahil), Codex pazar yeri ve içeriği eskimiş `integrate`
  kopyaları. Önce kurulu ve en yeni sürümleri, yapılacakları gösterir, tek onay ister; `--check` yalnızca gösterir,
  `--yes` sormaz. En yeni sürümü PyPI'ın herkese açık JSON'undan okur (yalnızca paket adı gider); okuyamazsa pipx'e
  bırakır. Antigravity, Kimi masaüstü ve VS Code için yapılacakları ve ajan oturumlarını yeniden açmayı sonunda
  söyler. `theaiworkers update` aynı işi yapar. Beceri dosyası: ajan `update`'i kendisi çalıştırmaz, kullanıcıya
  söyler. Testler `tests/test_guncelle.py`.
- **Agensi'de iki beceri.** The AI Panel ([listeleme](https://www.agensi.io/skills/the-ai-panel-multi-model-text-review)) ve TheAIWorkers ([listeleme](https://www.agensi.io/skills/theaiworkers-multi-model-code-team))
  becerileri Agensi'de ücretsiz yayında. Paketlerin kaynağı `agensi/`: SKILL.md'ye gereksinim bölümü, kurulum, MCP
  bağlama ve veri gizliliği belgeleri, MCP ayar şablonları.
- **VS Code eklentileri Marketplace'te ve Open VSX'te.** Yeni iş akışı `.github/workflows/yayin-vscode.yml`:
  `eklenti-theaipanel-v*` ya da `eklenti-theaiworkers-v*` etiketiyle eklentiyi derler, sınar, `.vsix` paketler ve iki
  pazara yükler (gizli anahtar varsa onunla, yoksa Trusted Publishing). Etiket önekleri Python paketlerinin `v*` ve
  `theaiworkers-v*` etiketleriyle çakışmaz. Kurulum: [docs/vscode.md](docs/vscode.md).

## [0.12.1] - 2026-12-18

VS Code Aşama 2: iki gerçek VS Code eklentisi (The AI Panel 0.1.0, TheAIWorkers 0.1.0) ve onların gerektirdiği
küçük Python değişiklikleri; TheAIWorkers 0.1.3 ile birlikte. Çalışma ve görev klasörlerinin biçimi değişmedi.
Gerileme testleri `tests/test_vscode_eklenti.py`, eklentilerin kendi sınamaları `vscode/test/` içinde.

### Eklendi
- **VS Code eklentileri** (`vscode/`): iki ayrı eklenti, arayüzleri Türkçe. Yan çubukta çalışmalar ve görevler,
  sağ tıkla «Panele incelet» ve «Ekibe görev olarak ver», panelin web arayüzü ve TheAIWorkers onay sayfası VS Code
  sekmesinde (tarayıcı açılmaz), TheAIWorkers yaması VS Code'un fark görünümünde (salt okunur kopyalardan), süren iş
  ve bekleyen onay durum çubuğunda, MCP sunucusu VS Code sohbetine kendiliğinden tanıtılır (başka yoldan kayıtlıysa
  tanıtılmaz). Komut yoksa ya da eskiyse kurma adımı gösterilir; hiçbir şey kendiliğinden kurulmaz. Kısıtlı Mod'da
  çalışmaz. Belge: [docs/vscode.md](docs/vscode.md). Marketplace yayını sonraki aşamada; şimdilik `.vsix`.
- **Hazır satırında statik klasör.** `theaipanel ui --json-ready` satırına `static` alanı eklendi (arayüzün paket
  içindeki klasörü). Eklenti sekmeyi oradan yükler. Biçim sürümü 1 kalır.

### Güvenlik
- Web arayüzünün Host, Origin ve anahtar denetimleri **gevşetilmedi**. VS Code sekmesi ağa doğrudan istek atamaz
  (CSP `connect-src blob:`); `/api` istekleri sekmeden eklentiye ileti olarak gelir, eklenti yalnız `/api/`
  altındaki adreslere ve bilinen yöntemlere izin verip isteği 127.0.0.1'e oturum anahtarıyla ve aynı kaynak
  başlığıyla gönderir. Oturum anahtarı sekmeye hiç girmez.

### TheAIWorkers 0.1.3
- `theaiworkers ui --json-ready --parent-stdin`: panelin biçiminde hazır satırı (kendi başlık adıyla); başlatan
  program kapanınca süren iş bitip kapanır. VS Code eklentisi onay sayfasını bununla açar.
- Onay sayfasında «Görevi kapat» artık tarayıcı onay penceresi yerine iki adımlı düğme (VS Code sekmesi o pencereyi
  göstermez).
- `theaipanel` bağımlılığı `>=0.12.1,<1` (`cekirdek.hazir_satiri`'nın `baslik` parametresi).

## [0.12.0] - 2026-12-17

VS Code desteğinin Python tarafı (Aşama 1); TheAIWorkers 0.1.2 ile birlikte. Çalışma ve görev klasörlerinin biçimi
değişmedi. Gerileme testleri `tests/test_vscode_012.py` içinde.

### Eklendi
- **VS Code hedefi.** `theaipanel integrate|uninstall --tools vscode` panelin MCP kaydını
  `$COPILOT_HOME/mcp-config.json` dosyasına yazar ya da siler. Yalnız kendi anahtarına dokunur, önce yedek alır;
  bozuk, yorum satırlı ya da bağlantı olan dosyaya yazmaz; ikinci çalıştırma bir şey değiştirmez. Eklenti
  kuruluysa kayıt atlanır (`--force`). VS Code'a beceri dosyası yazılmaz (beceri eklentiyle gelir).
- **Çift kayıt uyarısı.** `doctor`, aynı sunucunun hem eklentiyle hem elle (ya da birden çok adla) kayıtlı olduğunu
  VS Code'un bütün MCP kaynaklarında (Copilot `mcp-config.json`, profil ve çalışma alanı `mcp.json`) arar ve uyarır.
- **`theaipanel ui --json-ready --parent-stdin`** (düzenleyici eklentileri için): tarayıcı açılmaz; hazır olunca
  stdout'a tek satır JSON yazılır (ready, format, product, version, host, port, url, token, token_header, pid);
  insan için iletiler stderr'e gider. Ebeveynin stdin'i kapanınca sunucu süren işleri bekleyip kapanır.
- `cekirdek`, ürün tanımı (`Urun`) ile ortak `entegre_et`, `entegrasyonu_kaldir`, `entegrasyon_durumu`,
  `hazir_satiri` ve `ebeveyni_izle`'yi dışa aktarır; TheAIWorkers kendi kurulum komutlarını bunlarla yapar.

### Değişti
- **Onay kartı açık seçimli.** MCP onayları evet/hayır kutusu yerine «Vazgeç» ve eylemin adını («Gönder ve başlat»,
  «Kaydet», «Devam et», «Bitir» …) içeren, varsayılansız tek seçimli bir listedir; yalnız eylemin adı birebir
  seçilirse onay sayılır. VS Code tek sorulu kartı tıklandığı anda gönderdiği için bir «Yes» tıklaması işi
  başlatıyordu; artık onay için eylemin adını seçmek gerekir, `true` gibi yanıtlar reddedilir.
- **VS Code'da tarayıcı yedeği yok.** Düzenleyici istemcilerde (VS Code ve türevleri) ya da
  `THEAIPANEL_TARAYICI_YOK` ortam değişkeniyle kart gösterilemez, reddedilir ya da kapatılırsa adım durur; web
  sayfası açılmaz. `panel_status` bunu `tarayici_yedegi` alanıyla bildirir.
- **VS Code'da soru metni kod bloğunda.** VS Code soruyu Markdown olarak işlediği için Kapı 2'deki yamanın `-`/`+`
  satırları madde imine dönüşüp işaretini yitiriyordu. Düzenleyici istemcilerde soru artık kod bloğu olarak gider;
  dosya ya da model metnindeki Markdown (bağlantı, başlık) işlenmez.
- **TheAIWorkers Kapı 1 kartı kullanıcının dilinde.** Plan ajanın dilinde kaydedildiğinde denetim uyarıları kartta
  İngilizce görünüyordu; ekran artık kişi diliyle yeniden üretilir.
- **Proje klasörü istemciden.** Sunucu, istemcinin bildirdiği proje klasörlerinden (MCP roots) birinin dışında
  başlatıldıysa (VS Code'un Local kipi sunucuyu ev klasöründe başlatır) ilk araç çağrısında klasörü istemciden sorar
  ve onu kullanır. Yalnız yerel, var olan klasörler kabul edilir; istemci yanıt vermezse başlatıldığı klasörde kalır.
- **Sohbetler arası kilit.** Bir çalışma için açık soru artık bir dosya kilidiyle (`.kapi`) tutulur: VS Code'un her
  sohbet için açtığı ayrı sunucu süreçleri aynı adımı iki kez soramaz ve yapamaz.

### TheAIWorkers 0.1.2
- `theaiworkers integrate|uninstall|doctor` (panelin ortak yardımcılarıyla; Claude Code, Codex, Antigravity, Kimi
  Code ve VS Code). Beceri dosyası pakete eklendi.
- VS Code'da Kapı 1 ve Kapı 2 soru kartıyla gelir («Ekip planını onayla», «Dosyaları çalışma ağacına yaz»); kart
  yoksa onay sayfası kuyruğa alınmaz, adım durur. Kapı kilidi sohbetler arasında paylaşılır.
- `theaipanel` bağımlılığı `>=0.12.0,<1`. Sürüm 0.2.0 değil 0.1.2: yeni komutlar kurulum ve tanı araçlarıdır;
  0.2.0 bağlam dosyaları ve bölüm sırası için ayrıldı.

## [0.11.2] - 2026-12-17

0.11.1 ve TheAIWorkers 0.1.0'ın iki dış incelemesinin bulguları; TheAIWorkers 0.1.1 ile birlikte. İncelemenin
14 senaryosu `tests/test_inceleme_0112.py` içinde gerileme testi olarak var. Çalışma ve görev klasörlerinin
biçimi değişmedi.

### Düzeltildi (TheAIWorkers 0.1.1)
- **Uygulamadan önce doğrulama.** Taban kopyaları, adaylar ve `sonuc.patch` kayıtlı özetlerine karşı denetlenir;
  biri değiştiyse ya da eksikse depoya hiçbir şey yazılmaz. Planın kapsamındaki her dosya (yalnız değişenler
  değil) onaydaki hâliyle karşılaştırılır.
- **Yarım uygulama dürüstçe bildirilir.** İlk yazmadan önce bir kurtarma kaydı tutulur ve her yazmadan sonra
  güncellenir. Uygulama yarıda kalırsa hangi dosyaların yazıldığı ve hangilerinin kaldığı söylenir; yeniden
  denemek kalanları yazar. Yeni `workers_rollback` aracı ve `theaiworkers rollback` komutu yazılanları geri alır,
  elle değiştirilmiş dosyalara dokunmaz. Yarım uygulama varken ret ve düzeltme turu reddedilir.
- **Kapı 1 modellere giden bütün metinleri gösterir.** Görev tanımı, bölüm açıklamaları, riskler ve rol metinleri
  alıcılarıyla birlikte listelenir ve veri korumasından geçer. Plan onay izi başlık ve açıklamayı da kapsar.
- **Yamanın tamamı ve kesilme bilgisi.** Sonuç, yamanın özetini ve boyunu verir; ekranda ya da MCP'de yama
  kesildiyse bu ve kesilen dosyalar söylenir.
- **Satır sonları korunur.** Kopyalar çeviri yapılmadan okunur; tabanı CRLF olan dosyaya LF dönen aday CRLF'ye
  çevrilir.
- Onay sayfası bekleyen onayları kilitle tutar ve adres çubuğundaki anahtarı (`#t=`) siler. MCP şemasında araç
  adları (`agy` dâhil) listelenir. Komut satırı bozuk YAML'ı açıkça söyler ve Türkçe yardım metni kullanır.
- `theaipanel` bağımlılığı `>=0.11.2,<1`; uyum `CEKIRDEK_SURUMU` ile denetlenir. `mcp` ve `ui` kabuk ortamını
  (PATH) yükler.

### Düzeltildi (Panel)
- **Karar onayı gösterilen sürüme bağlı.** MCP'de karar kaydı, formun okuduğu sürüm özetiyle denetlenir.
- **Gönderim onayı karar modu ve tur sınırını da kapsar.** Onaydan sonra biri değişirse inceleme başlamaz; onay
  ekranı bu koşulları söyler. Web'de ilk gönderim tek bir imzayla denetlenir; imzasız onay sayılmaz.
- **Ayar kaydı yarışı.** Çalışma ayarları tutarlı bir okumayla gösterilir; kayıt sürüm bilgisi olmadan yapılmaz.
- **Boş bitirme isteği reddedilir.** Bitirme niyet ister; son kabul, kabul edilen taslağın sürümünü ister.
- `cekirdek`, `install_argparse` ve `kabuk_ortamini_ekle`'yi dışa aktarır. MCP'nin devam aracı aşamayı ortak
  okuyucudan alır. CI, `workers/src` üzerinde ruff çalıştırır ve `./workers` paketini kurup dener.

### Eklendi
- **TheAIWorkers eklentisi pazar yerinde.** `theaiworkers` 0.1.0 PyPI'da; eklentisi (`plugin-workers/`) aynı
  `ahmopasha` pazarından theaipanel'den ayrı kurulur: Claude Code'da `/plugin install theaiworkers@ahmopasha`,
  Codex'te `codex plugin add theaiworkers@ahmopasha`. Önce `pipx install theaiworkers`.
- **TheAIWorkers'ın kendi yayın iş akışı** (`.github/workflows/yayin-workers.yml`). `theaiworkers` paketi
  `theaiworkers-v<sürüm>` etiketiyle (ör. `theaiworkers-v0.1.0`) PyPI'ya ayrı yayımlanır; `v<sürüm>` etiketleri
  yalnızca `theaipanel`'i yayımlar. İki iş akışı birbirinin etiketiyle tetiklenmez.

## [0.11.1] - 2026-12-15

0.11.0'ın iki dış incelemesinin bulguları. Her bulgu için `tests/test_inceleme_011.py` içinde bir gerileme testi
var. Çalışma klasörlerinin biçimi değişmedi; eski çalışmalar olduğu gibi açılır.

### Düzeltildi
- **Onaylanan işlem, çalıştırılan işlemle aynı.** Web ve MCP'de devam ve bitirme isteği, onaya sunulan işlem izini
  taşır: aşama, tur, kararların ve son taslağın özeti, metnin gideceği roller, karar modu ve tur sınırı. Bunlardan
  biri onaydan sonra değiştiyse (ör. soru açıkken hakem eklendi ya da karar modu değişti) işlem yapılmaz ve neyin
  değiştiği söylenir. Denetim iş kilidi alındıktan sonra yeniden yapılır.
- **"Açık maddelerle bitir" ile "Son taslağı kabul et" ayrı niyetler.** Karar ekranında kalmış bir sekmenin bitirme
  isteği, çalışma son kabule ulaştıysa son taslağı kabul etmez.
- **İlk gönderim onayı ölçüte de bağlı.** Onay imzası metin, görev tanımı ve ölçütten birlikte üretilir; onaydan
  sonra biri değişirse inceleme başlamaz. Web'deki alıcı onayı da bu imzaya bağlıdır.
- **Karar içeriği ve özeti aynı okumadan.** Web sayfasına giden kararlar ile sürüm özeti tek okumadan üretilir.
- **Veri koruma her yolda aynı.** Komut satırında görev tanımı ile taslak aynı adı taşısa da ikisi ayrı taranır.
  `continue` ve web'den devam, karar dosyasındaki serbest metni (eylem, not, yazar bilgisi, kendi maddeleriniz)
  gönderilmeden önce tarar; aynı içerik web'de onaylandıysa yeniden sorulmaz. `holdout --now` son taslağı tarar
  (`--yes` ile sormaz). Web'de veri koruma ve alıcı onayı birlikte gerekince iki onay da istekte kalır; formda bir
  şey değişirse ikisi de yeniden sorulur.
- **Çalışmanın ayarları korunur.** Başlangıçtaki karar modu ve tur sınırı çalışmanın ayar dosyasına da yazılır.
  Ayarlar sayfası çalışma kaydındaki geçerli değerleri gösterir, iki kayıt çelişirse bunu söyler; yalnız uyku ayarını
  değiştirmek karar modunu değiştirmez. Sayfa açıkken ayarlar başka yerde değiştiyse kayıt reddedilir. Eski
  kayıtlarda çelişki varsa otomatik karar adımı geçilmez.
- **Kabul, uygulama ve doğrulama ayrı kayıtlar.** Düzeltici bir maddeyi "uygulanamadı" diye bildirirse ya da taslak
  hiç değişmezse madde uygulanmış sayılmaz; sonucu bildirilmeyen madde "doğrulanamadı" olarak gösterilir.
- **Kesintiden dönüş.** Turun sonraki aşaması, yeni taslak yazılmadan önce tur kaydına yazılır; kesintiden sonra
  aynı geçiş sürdürülür, hakem turu yeniden açılmaz. Tamamlanmış hakem raporları yalnızca aynı istem ve aynı rol
  ayarıyla yeniden kullanılır.
- **Yinelenen kararlar ve kimlikler reddedilir.** Karar dosyasında bir maddeye iki `decision` yazılmışsa ya da web
  isteğinde aynı madde iki kez geldiyse kayıt yapılmaz. Elle yazılmış ayarda aynı kimlikli iki hakem varsa hiçbir
  girişte tur başlamaz.
- Tekrar bağı ve yazar sorusu aynı turdaysa yazar bilgisi doldurulup devam edilebilir; yazar beklenirken değiştirilen
  eylem deftere de yazılır.
- Kim ne yaptı raporunda "H" kimlikli bir hakem artık bağımsız hakem sayılmaz (kullanım kaydında rol ayrıca tutulur).
- Kurulumdan önce boş rollerle kalmış, henüz başlamamış bir çalışma genel ayarlardaki rollerle başlatılabilir.
- **Kalıcı silme ve taşıma.** Çöp kutusunun süre dolunca temizlenmesi yalnızca silinme kaydı ve panel kaydı olan
  öğeleri siler. `uninstall --data` her çalışmayı taşımadan önce kilidini alır ve aynı klasör olduğunu yeniden
  denetler. `uninstall --self`, çalışmalar önbellek klasörünün içindeyse ya da yapılandırma okunamadıysa üst
  klasörleri toplu taşımaz. Çöp kutusuna, sonra listelenemeyecek adlı bir klasör taşınmaz; silme olayı ancak taşıma
  başarılıysa yazılır.
- Web arayüzünden kaydedilen ayarlar, çalışan sunucunun uygulama bağlamına da yansır.
- Düzeltici yeniden denendiğinde eklenen not, istemin diliyle yazılır.
- `uninstall`, ajan araçlarının ayar yedeklerini tek tek değil, dosya başına sayıyla özetler. Eklenti pazarın eski
  adıyla kurulmuşsa kaldırma ipucu bunu ve yeni adı (`theaipanel@ahmopasha`) belirtir.
- `uninstall`, onay sorusundan önce neyin geride kalacağını söyler: ajan araçlarının ayar dosyaları ve
  yedekleri silinmez; panelin kendi ayarları, çalışmalar ve modeller için hangi seçeneğin gerektiği yazılır.
- `uninstall`, okuma izni olmayan bir araç klasörüne rastlayınca hata vererek durmaz; o klasörü panelin saymaz.

### Değişti
- Paket, web arayüzünün bütün dosyalarını (alt klasörler dahil) içerir; yayın denetimi bunu sınar. Testler
  arayüzün JavaScript dosyalarını `node --check` ile de denetler.
- `docs/komutlar.md` yenilendi (`continue --yes`); web arayüzü belgesinde son taslağın ne zaman gönderildiği
  netleştirildi.

### Eklendi
- **Ortak çekirdek (`theaipanel.cekirdek`).** Kardeş ürünlerin kullandığı tek giriş noktası: adaptörler ve
  yalıtılmış çağrı, veri koruma taraması, atomik yazma, kilit, hash zincirli günlük, kullanım kaydı, iş yöneticisi
  ve MCP sunucu tabanı. Çekirdek sürümü (`CEKIRDEK_SURUMU`) uyumsuz kurulumu baştan durdurur. MCP sunucusu alt
  sınıfla genişletilebilir (araç öneki, ad, yönergeler); panelin davranışı değişmedi.
- **TheAIWorkers 0.1.0 (`workers/`, eklentisi `plugin-workers/`).** Kod görevini bölümlere ayırıp her bölümü
  yalıtılmış bir işçi modele yaptırır; isteğe bağlı danışman model yamayı risk açısından okur. Bölümleri kullanıcı
  verir ya da yönetici model böler; ekip üç yoldan kurulur (hazır verilen, birlikte konuşulan, masaüstü programının
  tasarladığı) ve hepsi aynı ekip planı ekranında kural tabanlı denetimden geçer (hatalar, riskli/gereksiz/pahalı
  noktalar, tahmini çağrı sayısı). İki onay kapısı: ekip planı ve yama. Onaylar gösterilen ekranın izine bağlıdır;
  onaydan sonra plan, dosyalar ya da yama değiştiyse işlem yapılmaz. Kod ve test çalıştırılmaz, commit ve push
  yapılmaz; depoya yalnız uygulamada ve yalnız dosyalar onaydaki hâlindeyse yazılır. Komut satırı
  (`theaiworkers`), `workers_*` MCP araçları ve pencere gösteremeyen istemciler için onay sayfası. Ayrı paket
  olarak yayımlanır (`pipx install theaiworkers`); pazar yerine paket PyPI'da olduktan sonra eklenecek.

## [0.11.0] - 2026-12-15

İki dış kod incelemesinin bulguları: güvenlik ve doğruluk düzeltmeleri, sonra komut satırı, web ve MCP'nin ortak
bir hizmet katmanını kullanacağı biçimde iç düzenleme. Çalışma klasörlerinin biçimi değişmedi; eski çalışmalar
olduğu gibi açılır ve sürdürülür.

### Düzeltildi
- **Eskimiş kararlar kaydedilmez.** Web sayfası kararları kaydederken ve "devam" derken, sayfayı açtığı andaki
  `decisions.yaml` sürümünü de gönderir. Dosya o arada değiştiyse (başka bir sekme, komut satırı ya da ajan) kayıt
  reddedilir, seçimleriniz tarayıcıda kalır ve sayfayı yenileyip yeniden bakmanız istenir.
- **Son kabul, doğrulama turu ve bitirme de sürüm denetimli.** Doğrulama turu, düzenlenen son taslağı modellere
  göndermeden önce veri koruma desenleriyle yeniden tarar (web'de onay sorulur; komut satırında `continue
  --verify-round` sorar, `--yes` ile sormaz).
- **MCP başlatma onayı gerçekten gönderilecek listeye bağlı.** Onay sorulduktan sonra hakem listesi değiştiyse
  inceleme başlamaz; yeni liste yeniden sorulur.
- Çalışmanın ayarları, iş kilidi alındıktan sonra okunur ve sabitlenir (web, MCP ve komut satırında aynı yol).
  Bozuk bir çalışma ayar dosyası artık sessizce yok sayılmaz; açık bir hata verilir.
- `theaipanel verify` yalnızca gerçekten denediği araçları "doğrulandı" diye kaydeder ve değiştirdiği ortam
  değişkenlerini geri koyar.
- Veri koruma uyarısında eşleşen değerler ve uzun sayılar ekrana açık yazılmaz (`•••`).
- `theaipanel init`, boşluk içeren çalışma klasörü yolunu doğru yazar.
- git komutları en çok 60 saniye bekler ve hiçbir zaman girdi beklemez.
- Kullanım sınırı bir çağrıyı durdurduğunda komut satırı ne yapılacağını söyler.
- Kim ne yaptı raporunda yeniden denemeler, her denemeyi yapan modele yazılır.
- Yerel model işlemleri kapanırken açık süreç bırakmaz.

### Değişti
- **Ortak hizmet katmanı (`theaipanel.hizmet`).** Web arayüzünün kullandığı çalışma işlemleri (oluşturma, ilk tur,
  devam, bitirme, karar kaydı, durum, iş yöneticisi, ayarlar) arayüzden ayrıldı. MCP sunucusu artık web'in hata
  sınıfını kullanmıyor; komut satırı da aynı başlatma ve kilit yolunu kullanıyor.
- **Yalnız komut satırına ait yönergeler yapılandırılmış ileti.** Web ve MCP'de gösterilmeyecek satırlar artık metin
  desenine göre değil, türüne göre ayıklanır. Örneğin `decisions.yaml` adı geçen bir hata iletisi artık web'de de
  görünür.
- **Çalışmanın aşaması `run.json`'da tek alan (`asama`).** Bekleme kayıtları artık yalnızca tek bir geçiş işleviyle
  yazılır, bu yüzden aynı anda iki bekleme kaydı kalamaz. Eski `run.json` dosyaları okunmaya devam eder.
- **Uygulama bağlamı.** Çalışmalar klasörü ve git ayarı tek bir nesnede tutulur; modül değişkeni kopyaları kalktı.
- Model çağrısı hataları türlerine ayrılır (biçim, kesinti, kota, kimlik, diğer); yeniden deneme notu arayüz
  diline uyar. Bir modelin çıktısı 32 MiB'ı aşarsa çağrı durdurulur.
- `theaipanel doctor` çıktısı gruplara ayrıldı: engeller (bunlar giderilmeden inceleme başlamaz), uyarılar ve
  sonraki adım. Engel varsa çıkış kodu 1'dir.
- Dosyalar tek bir yardımcıyla atomik yazılır (geçici dosya, diske yazma, sonra yer değiştirme).
- Karar doğrulaması ayrı ve yan etkisiz bir modülde (`kararlar.py`).
- Web arayüzünün betiği tarayıcının kendi ES modüllerine bölündü (`metinler.js`, `dom.js`, `markdown.js`,
  `app.js`); derleme adımı yok.
- Komut satırının ana işlevi bölündü.
- Geliştirme: ruff denetimi (CI'da ayrı iş) ve dış incelemenin gerileme testleri (`tests/test_inceleme.py`).
- README'de Glama rozetinin yanında "Listed on mcpservers.org" rozeti (panel mcpservers.org listesinde).

## [0.10.0] - 2026-12-14

Tasarım düzeltmeleri (web arayüzü): 0.2.1 tasarım turundan sonra eklenen sayfalar `DESIGN.md` kurallarına çekildi.
Kaldırma güvenli hâle getirildi: panel artık yalnızca kendi kurduğunu ya da oluşturduğunu kaldırıyor.

### Değişti
- **`theaipanel uninstall` bölümlere ayrıldı.** Seçeneksiz hâli yalnızca `integrate` kurulumunu kaldırır ve araç
  seçtirir: kurulu olanlar araç araç numaralı listelenir, hangilerinden kaldırılacağı sorulur (`1,3` ya da `hepsi`;
  vazgeçmek için Enter; sormadan seçmek için `--tools claude,codex`). Eski sürümlerden kalan Codex ile Kimi Code'un
  ortak beceri klasörü ikisi de seçilince kaldırılır; biri seçilmezse yerinde bırakılır ve bu söylenir.
  - `--data` artık **yalnızca çalışmalar klasöründeki panel çalışmalarını** (ve panelin çöp kutusundakileri) Çöp
    Sepeti'ne taşır. Önceden bütün klasörü ve ayarları taşıyordu; `works_dir` ortak bir klasörse (ör. Belgeler)
    panelle ilgisi olmayan dosyalar da gidiyordu. Klasördeki başka dosyalar artık yerinde kalır ve sayısı söylenir.
  - Yeni `--models`: yalnızca panelin indirdiği yerel modelleri siler.
  - Yeni `--self`: panelin kendisi; `integrate` kurulumu, ayarlar, önbellek ve en sonda, pipx ile kurulduysa
    program (`pipx uninstall theaipanel`). Her adım ayrıca sorar; çalışmalar kalır. Ayarlar klasörü panelin değilse
    (`THEAIPANEL_HOME` ortak bir klasörü gösteriyorsa) yalnızca panelin dosyaları taşınır.
  - Ajan araçlarının ayar dosyalarının yanındaki `.bak` yedekleri güvenlik için bırakılır, yerleri yazılır.
- **Panel yalnızca kendi kurduğu Ollama'yı ve indirdiği modelleri kaldırır.** Kurduğu Ollama'yı ve indirdiği
  modelleri ayarlar klasöründeki `kurduklarim.json` dosyasına kaydeder. `theaipanel ollama uninstall` Ollama'yı
  panel kurmadıysa çalışmaz; `--models` önceden bütün `~/.ollama/models` klasörünü taşıyordu, artık yalnızca
  panelin indirdiği modelleri siler. `theaipanel ollama rm` ve web'deki **Sil** düğmesi de yalnızca panelin
  indirdiği modellerde çalışır; öteki modellerin yanında "Panel indirmedi; panel silmez" yazar. Bu sürümden önce
  kurulan Ollama ve indirilen modeller kayıtta olmadığı için panel onları kaldırmaz.
- **Her ajan aracının kendi beceri klasörü var (kural).** Codex'in becerisi artık `~/.codex/skills`
  (`$CODEX_HOME/skills`), Kimi Code'unki `~/.kimi-code/skills` (`$KIMI_CODE_HOME/skills`) altına yazılır. Önceden
  ikisi `~/.agents/skills` klasöründeki tek kopyayı paylaşıyordu; birçok aracın birlikte okuduğu bu klasöre panel
  artık yazmaz. İki araç aynı klasörü gösterirse `integrate` onlara beceri yazmaz ve nedenini söyler; kural testle de
  denetlenir. `integrate` eski ortak kopyayı bulursa onu kullanan araçların kendi klasörlerine taşır, eskisini Çöp
  Sepeti'ne atar.
- **`theaipanel integrate` sorusu netleşti:** artık "Numaraları virgülle yazın (ör. 1,3) ya da hepsi için "hepsi"
  yazın. Vazgeçmek için yalnızca Enter'a basın:" diye bitiyor.
- `docs/ajanlar.md` beceri dosyasının ne işe yaradığını, neden kopyalandığını ve klasör kuralını anlatıyor.

- **Kim ne yaptı görseli** artık arayüzün renklerini kullanıyor (deniz yeşili, koyu kırmızı, amber, gri) ve sağ üstte
  marka simgesini taşıyor. Görselin açık ve koyu hâli var: web'de "Görselin rengi: Açık · Koyu" ile seçilir, indirilen
  PNG/SVG seçilenle aynıdır. Koyu temada görselin etrafındaki beyaz kutu kalktı. Sayı etiketleri artık üst üste binmiyor.
- **Yerel modeller sayfası** bölümlere ayrıldı (Ollama, İndirilmiş modeller, Model indir, Ollama'yı kaldır); indirme
  çubuğu renklendi, model adı kutusu ile İndir düğmesi aynı satırda.
- **Arşiv ve Çöp kutusu** satırları kendi sütunlarını kullanıyor; boş listede boş çerçeve çizilmiyor.
- **Açılır pencere:** açık temada gölgeli, koyu temada kenarlı; metin ile düğmeler arasında boşluk var; arka perde koyu
  temada da koyu.
- **Marka simgesi** üst menüde ve tarayıcı sekmesinde. Üst menü sekmeleri alt çizgili bağlantı yerine hap biçiminde;
  açık olan sekme belirgin.
- **Karar adımında sayaç:** "Editörün planı: 3 / 7 maddeye karar verildi · 4 madde bekliyor", yanında ilerleme çubuğu.
  Sayfayı kaydırınca da görünür.
- **Renkli fark:** son kabuldeki değişiklikler eklenen satır yeşil, silinen satır kırmızı zeminde gösterilir; uzun
  satırlar sağa taşmaz, alt satıra kayar.
- **Telefonda tablolar** (ör. editör raporundaki hakem tablosu) artık harf harf ezilmiyor: kelimeler bölünmez, tablo
  sığmazsa kendi kutusunda yana kaydırılır.
- Geliştiriciler için `scripts/ekran_goruntusu.py`: deneme çalışmalarıyla arayüzün ekran görüntülerini (masaüstü ve
  telefon, açık ve koyu tema) alır; gerçek çalışmalara dokunmaz.
- `DESIGN.md` sürüm 2: dört sekmeli menü, açılır pencere, tehlike düğmeleri, Yerel modeller, son taslak düzenleyici,
  Gelişmiş bölümü ve Kim ne yaptı kartının kuralları.

### Düzeltildi
- `XDG_CACHE_HOME` tanımlıysa `uninstall --self` panelin Ollama süreç kaydını da bulur.

## [0.9.1] - 2026-12-14

Dış kullanıcı incelemesindeki düzeltmeler: gönderim onayı, karar dosyası, toplu kabul ve "Kim ne yaptı" raporu.

### Düzeltildi
- **Web'de gönderim onayı, onaydan sonra eklenen ya da silinen hakemi kaçırıyordu.** Onay kutusu görünürken hakem
  eklemek ya da silmek onayı artık kapatır. Kutu işaretlenince eski istek gönderilmez: form güncel hâliyle yeniden
  gönderilir. Sunucu, onaya sunulan alıcı listesini doğrular; liste değiştiyse güncel listeyi yeniden gösterir.
  Böylece istekte yalnızca güncel alıcılar bulunur.
- **`decisions.yaml`'a yalnızca yorum eklemek bütün önerileri onaylı sayabiliyordu.** Kararlar artık dosyanın
  içeriğinden okunur; yorum, boşluk ve satır sonu değişikliği karar sayılmaz. Yeni karar dosyalarında her plan
  maddesinin `decision` alanı boş başlar: editörün önerisi ile sizin kararınız ayrıdır. 0.8.0–0.9.0 ile açılmış
  çalışmalarda yalnızca öneriden farklılaştırdığınız maddeler karar sayılır.
- **`continue --accept-all` ve web'deki toplu düğme önceki retleri değiştirebiliyordu.** İkisi de artık yalnızca
  kararı boş kalan maddelere uygulanır; düğme "Kalan N öneriyi kabul et" der.
- **Uzun öneriler iki satırlık kutuda açılıyordu.** Kutu metnin uzunluğuna göre büyür; öneri bütünüyle okunur.
- **Karar günlüğü** (`gunluk.jsonl`) yalnızca not kaydedildiğinde editörün önerisini kararınız gibi yazıyordu. Artık
  açık seçimleriniz ve karar bekleyen maddeler ayrı alanlarda.
- **Kim ne yaptı:** aynı hakem kimliği turlar arasında başka bir modelle çalıştıysa her model kendi satırında ve
  kendi süresiyle görünür (önceden hepsi ilk modele yazılıyordu). "Yalnız o buldu" ile bunlardan kabul ettikleriniz
  ayrı gösterilir. Kararların hepsi açıkken kabul oranı yerine "Karar bekleniyor" yazar; oran, karar verilen maddeler
  üzerindendir. Madde yoksa nedeni yazılır: "rapor alınamadı", "inceleme tamamlandı, bulgu yok" ya da "bulgular bir
  maddeye bağlanmadı". Editör satırı, editör raporuyla aynı özeti verir: "N öneri kararınızı bekliyor. M öneri için
  ek bilgi gerekiyor."
- **MCP onay penceresi** metnin nereye gittiğini rol bazında söyler (ör. "codex-1 hakemi, editör ve düzeltici: Metin
  OpenAI'a gönderilir. ollama-1 hakemi: Metin bu bilgisayardan çıkmaz.").

### Değişti
- **Eklenti pazarının adı `ahmopasha`.** Depo, ileride eklenecek başka araçları da taşıyacak genel bir eklenti pazarı
  oldu: Claude Code'da `/plugin marketplace add Ahmopasha/theaipanel`, sonra `/plugin install theaipanel@ahmopasha`;
  Codex'te `codex plugin add theaipanel@ahmopasha`. Eski adla (`theaipanel@theaipanel`) kurulmuş eklenti Claude
  Code'da çalışmaya devam eder; Codex'te yeniden kurulmalıdır. Eklenti yine `pipx install theaipanel` ister.
- `theaipanel uninstall` eklentiyi kaldırma komutunu kurulu eklentinin adıyla yazar (eski ya da yeni pazar adı) ve
  pazarı kaldırmayı önermez (pazar başka eklentilerle paylaşılabilir).
- README'deki durum satırında sabit sürüm numarası yok (her sürümde eskiyordu); Glama rozeti ve `glama.json` eklendi.

## [0.9.0] - 2026-12-13

Kim ne yaptı: her modelin ne bulduğunu, kaç önerisinin kabul edildiğini ve ne kadar sürdüğünü gösteren rapor.

### Eklendi
- **Kim ne yaptı raporu.** Her hakem için: bildirdiği bulgular (kritik/önemli/küçük), bulgularının bağlandığı maddeler
  ve bu maddelerin sonucu (kabul ettiniz, reddettiniz, editör eledi, açık), yalnız o hakemin bulup kabul ettiğiniz
  maddeler, alıntılarının metinde bulunma oranı, modelin çağrılarda geçirdiği süre, çağrı ve yeniden deneme sayısı.
  Editör için kaç düzeltme önerdiği ve kaçını kabul ettiğiniz, kaç maddeyi size sorduğu ve kaç bulguyu elediği;
  düzeltici ve bağımsız hakem için süre ve çağrılar. Sayılar yalnızca çalışma kayıtlarından hesaplanır; model çağrılmaz.
- **Web arayüzü:** çalışma sayfasında "Kim ne yaptı" bölümü; üst menüde bütün çalışmaların toplamı (aynı araç ve model
  tek satırda). Paylaşılabilir görsel "Görseli indir (PNG)" ile (2400 piksel genişlik), ayrıca SVG ve Markdown tablo.
- **Komut satırı:** `theaipanel report <çalışma>`, `--all` (arşivde olmayan bütün çalışmalar), `--svg dosya`, `--json`.
- **Ajan araçları:** `panel_report` MCP aracı; beceri metni bu aracı ve `report` komutunu anlatır.

### Değişti
- `summary.md` (ve `theaipanel status`) "Hakem katkısı" tablosu yerine "Kim ne yaptı" tablosunu gösterir: editörün
  değil sizin kararlarınızı sayar ve süre ile çağrıları da içerir.
- Web arayüzünün güvenlik politikası görseli tarayıcıda PNG'ye çevirmek için yalnızca `blob:` görsellerine izin verir.

## [0.8.0] - 2026-12-13

Karar adımı daha sade ve daha açık: editörün önerisi artık kendiliğinden uygulanmaz.

### Değişti
- **Editörün planı kendiliğinden uygulanmaz.** `decisions.yaml`'a hiç dokunmadan `theaipanel continue` derseniz panel
  hiçbir şey uygulamaz, karar verilmemiş plan maddelerini sayar ve iki yol söyler: istemediğinizi `decision: ret`
  yapmak ya da editörün önerdiklerinin hepsi için `theaipanel continue <çalışma> --accept-all`. Dosyayı elle
  düzenlemek karar vermek sayılır. 0.8.0'dan önce açılmış çalışmalarda eski davranış sürer. `gate: auto` değişmedi.
- **Web arayüzünde sade karar kartı:** kartta başlık, gerekçe, yapılacak iş ve Kabul/Ret durur; yer, önem, not ve tekrar
  bağı "Gelişmiş" bölümünde. Editörün planındaki maddeler seçili gelmez ("Editörün önerisi: kabul" yazar); her birini
  seçin ya da "Editörün önerdiklerinin hepsini kabul et" düğmesine basın. Seçilmemiş madde varken "Kaydet ve devam et"
  çalışmaz ve eksik maddeleri numaralarıyla söyler.
- **Tek madde numarası biçimi:** her kartın üstünde maddenin numarası yazar (plan maddesi `P-01 · I-003`, kararı size
  bırakılan madde `I-081`) ve tarayıcıda aratınca bulunur. Ajan araçlarına (beceri metni ve MCP yönergesi) maddeleri
  aynı biçimde anmaları söylenir; ajan aracındaki karar penceresi de aynı biçimi kullanır.
- **Daha öğretici demo (`init --fake`):** üç sahte hakem farklı bakar: ikisi açılış cümlesinde aynı sorunu bulur ama
  önemde ayrışır, biri taslakta olmayan bir cümleyi alıntılar (rapor "ALINTI TASLAKTA YOK" der, editör reddeder), ikisi
  aynı uzun cümleyi bulur. Sahte düzeltici yalnızca kabul ettiğiniz maddeleri uygular; uzun cümleyi gerçekten ikiye
  böler, böylece `changes.diff`'te farkı görürsünüz.

### Düzeltildi
- **Web arayüzünde "Açık maddelerle bitir" olağan karar adımında yoktu:** düğme yalnızca "durma kuralı sağlanamadı" ve
  "yazar bilgisi bekleniyor" durumlarında görünüyordu; ajan aracı ise kullanıcıya her karar adımında bu düğmeyi
  gösterebiliyordu. Artık her karar adımında var; olağan karar adımında bu turun planının uygulanmayacağını söyleyip
  önce sorar.

## [0.7.3] - 2026-12-12

Yayın öncesi dış incelemelerde bulunan hatalar ve ilk kullanım düzeltmeleri.

### Düzeltildi
- **Web arayüzünde eski gönderim onayı:** yeni çalışmada gönderim onayı istendikten sonra geri dönüp metni ya da
  ayarları değiştirince eski onay kutusu eski metni ve eski seçimi gönderebiliyordu. Artık her değişiklik bekleyen
  onayı düşürür; onay yeniden sorulur.
- **Ajan aracındaki onay penceresi yanlış sağlayıcıyı gösteriyordu:** başlatma ve devam pencereleri metnin gideceği
  yerleri genel ayardan okuyordu. Artık çalışmanın kendi ayarlarından (`ayarlar.yaml`) okur.
- `theaipanel new --text` yalnızca düz metin (.md, .txt, .tex, UTF-8) kabul eder; `.docx` gibi bir dosya önceden
  kabul edilip `review` adımında çöküyordu.
- Bozuk `decisions.yaml` artık Türkçe, dosyanın yerini ve satırını söyleyen bir iletiyle durur.
- Okunamayan bir klasör (izin) `ollama status` ve `uninstall --dry-run` komutlarını Python 3.10–3.12'de
  çökertmiyor. macOS'ta bellek, `sysctl` PATH'te olmasa da okunur.
- `theaipanel adapters`: Ollama'nın kurulu olup olmadığı doğru gösterilir; Codex'in çaba düzeyleri listelenir.
- Ollama rolleri için gönderim onayında ve `panel_status`'ta "metin 127.0.0.1:11434 adresine gönderilir" yerine
  "metin bu bilgisayardan çıkmaz" yazar.
- Yazım hakemi (`gorev: imla`) biçime uymazsa yeniden deneme notu artık JSON değil `yanlış -> doğru` satırları ister.
  İstemdeki TDK'ya aykırı virgül örneği değiştirildi.
- Komut satırı iletilerinde yollar `~/` ile yazılır (karar adımı iletisi `theaipanel-calismalar/...` diyordu; ev
  klasöründen `--help` `.config/...` gösteriyordu). "run bulunamadı" Türkçeleşti.
- Editör raporunda "alıntı dogrulandi" yerine "alıntı taslakta var" (panel yalnızca alıntının taslakta geçtiğini
  denetler, iddianın doğruluğunu değil); kayıt sayacı yazardan bilgi isteyen maddeleri de sayar.
- Yazım düzeltmeleri: "ön seçili", "taşınsın mı", "Hazır ayar"; eski `entegre`/`adaptorler` adları belgelerden çıktı.

### Değişti
- **Veri koruma:** kimlik tablosuna benzeyen satırlar (5 ya da daha çok satırda uzun sayılar) artık kesin engel
  değil; satırlar gösterilir ve açık onayla (`--yes` dahil) gönderilir. Bütün roller yerel modeldeyse (Ollama) metin
  bilgisayardan çıkmadığı için denetim yapılmaz.
- **Kurulum sihirbazı Ollama'yı tanır:** yalnızca Ollama'sı ve indirilmiş bir modeli olan kişi de abonelik olmadan
  `theaipanel setup` yapabilir. Hiçbir araç yoksa sihirbaz Ollama kurulumunu da önerir.
- Sihirbazın çağrı tahmini yeniden denemeleri de sayar (en kötü durumdaki deneme sayısı) ve `limits.calls_per_work`
  ile üst sınır koymayı önerir; sonda gizli veri göndermeme uyarısı verir.
- Çalışma adı kısa yazılabilir: `theaipanel review yedek` (tam ad `2026-12-12_yedek`); birden çok çalışma uyarsa
  panel tam adı ister.
- `--config` komuttan sonra da yazılabilir (`theaipanel doctor --config dosya`). Yalnızca `theaipanel` yazınca kısa
  bir yol gösterme çıkar; `--help` ayrıntı için proje adresini verir.

### Belgeler
- README'deki bağlantılar tam adres oldu (PyPI sayfasında da çalışır); başa kısa bir İngilizce özet eklendi;
  Antigravity'nin bilinen sınırı (#2191) eklenti tablosunda görünür.
- Web arayüzü belgesi artık olmayan genel Ayarlar sayfasını anlatmıyor; hızlı başlangıç Mac'te `brew install pipx`
  önerir ve "2 dakika" yalnızca CLI'lar kurulu ve giriş yapılmışsa geçerlidir.

### Testler
- 552 + yeni çevrimdışı test macOS'ta geçti. Gerçek CLI'larla yalıtım testleri (`PANEL_REAL=1`, `theaipanel verify`)
  bu koşuya dahil değildir; son doğrulanan sürümler `theaipanel doctor` çıktısında görünür.

## [0.7.2] - 2026-12-12

Eklentilerdeki ve `integrate` ile kurulan beceri metni (`SKILL.md`) güncellendi. Panelin davranışı değişmedi.

### Değişti
- Beceri 0.7.x'i anlatır: yerel modeldeki (Ollama) rollere giden metin bilgisayardan çıkmaz, ajan kullanıcıya hangi
  rollerin yerel kaldığını söyler; `imla` görevli hakemin yazım düzeltmeleri karar adımında ayrı gruplanır;
  `theaipanel ui` bütün sekmeleri kapanınca kendiliğinden kapanır, sayfa yanıt vermezse kullanıcı komutu yeniden
  çalıştırır.
- Ajan `theaipanel ollama` komutlarından yalnızca okuyanları (`status`, `models`) çalıştırabilir; kurma, başlatma,
  durdurma, indirme ve silme kullanıcıya bırakılır (kendi terminali ya da arayüzdeki **Yerel modeller** sayfası).
- Beceri Kimi masaüstü uygulamasını da anar ve komutların İngilizce adlarını kullanır (`adapters`, `verify`).
- Eklenti README'si Kimi masaüstü kurulumunu anar.

## [0.7.1] - 2026-12-12

### Eklendi
- Hakem görevi: bir hakem genel inceleme yerine yalnızca Türkçe yazım ve noktalama kurallarını (TDK Yazım Kılavuzu)
  denetleyebilir (`gorev: imla`; Ayarlar'da hakem başına **Görevi** seçimi). Bu hakem kısa bir istem alır ve her
  hatayı `metindeki biçim -> doğru biçim` satırı olarak yazar; panel satırları rapora çevirir, metinde birebir
  geçmeyen ya da değişiklik önermeyen satırları atar. Böylece uzun JSON biçimini izleyemeyen yerel modeller de bu
  görevi yapabilir. Öteki hakemlerin istemi değişmez; editör hakemleri yine yalnızca A/B/C etiketleriyle görür.

### Değişti
- `theaipanel ui`: tarayıcıda panelin bütün sekmeleri kapanınca arayüz birkaç dakika içinde kendiliğinden kapanır
  (sayfa açıkken sunucuya düzenli haber verir). Arka planda süren bir iş (inceleme turu, model indirme ya da kurma)
  varsa o bitene kadar bekler. Sayfa hiç açılmadıysa beklemeye devam eder; Ctrl+C eskisi gibi çalışır.

## [0.7.0] - 2026-12-12

### Eklendi
- Yerel modeller (Ollama): bilgisayarınızda çalışan Ollama'daki modeller hakem, editör, düzeltici ya da bağımsız hakem
  olabilir; abonelik ya da anahtar gerekmez. Panel Ollama'ya doğrudan istek atar (arada CLI yok); adres yalnızca bu
  bilgisayar olabilir, metin makineden çıkmaz. İstekte araç tanımı yoktur, model dosyalara erişemez; düzelticide
  dosyayı panel yazar. Bağlam boyu her çağrıda metne göre ayarlanır; sığmayan metin gönderilmez, kesilmiş yanıt hata
  sayılır. Ayarlar ekranında model listesi Ollama'dan gelir; `doctor` Ollama'nın çalışıp çalışmadığını ve modelin
  kurulu olup olmadığını söyler. Yeni ayar bölümü: `ollama` (`base_url`, `max_ctx`).
- Yerel modelleri panelden yönetmek: kullanıcı Ollama ile ayrıca uğraşmaz. Web arayüzünde **Yerel modeller**
  sayfası ve `theaipanel ollama` komutu (`status`, `install`, `start`, `stop`, `models`, `pull`, `rm`,
  `uninstall`): Ollama'yı kurar (macOS'ta Homebrew ya da imzası denetlenen resmi uygulama, Windows'ta winget,
  Linux'ta terminalden resmi betik), modelleri indirir, listeler ve siler. İndirmeden önce boyut, boş disk ve bellek
  söylenir ve sorulur; disk ya da bellek yetmezse uyarılır. Ollama çalışmıyorsa panel inceleme başlarken onu yalnızca
  bu bilgisayara bağlı olarak arka planda kendisi başlatır; yalnızca kendi başlattığını durdurur.
- Hugging Face'teki GGUF modelleri (`hf.co/<kurum>/<depo>:<nicemleme>`) de indirilebilir; boyutları indirmeden önce
  söylenir. Sohbet şablonu olmayan ham (base) bir model indirilince panel, talimat isteyen işlerde yanıtını
  bitirmeyebileceği konusunda uyarır.
- `theaipanel verify --tools ollama`: gerçek yalıtım testleri Ollama rolleriyle de çalışır.

### Değişti
- README yeniden düzenlendi (içerik silinmedi): başta içindekiler ve "Bir bakışta" tabloları; adımlar tablolarda,
  uzun bölümler tıklayınca açılır.
- Ollama kurulu değilse Ayarlar ve `doctor` bunu "kurulu değil" diye gösterir; Ayarlar'da Yerel modeller sayfasına
  bağlantı verilir. Turun başındaki not, yerel model için metnin bilgisayardan çıkmadığını söyler.

### Düzeltildi
- Metin kipindeki düzeltici (Codex, Antigravity, Kimi, Ollama): işaret satırlarının sonundaki boşluklar yanıtı
  geçersiz kılmaz; taslakta olmayan satır sonu boşlukları atılır. Model listede olmayan bir dosya için blok verirse o
  blok yazılmaz ve rapora not düşülür; yanıtın tamamı reddedilmez.
- Ollama: yanıtını bitirmeyen model çağrıyı kilitlemez (yanıt sınırı); zaman aşımı "bağlantı hatası" değil
  "zaman aşımı" olarak bildirilir.

## [0.6.6] - 2026-12-11

Yayın düzeltmeleri. Panelin davranışı değişmedi.

### Değişti
- Claude Code eklentisi MCP sunucusunu artık satır içi kabuk komutuyla değil, eklentinin içindeki
  `scripts/theaipanel-mcp.sh` betiğiyle başlatır. Betik aynı yerlere bakar (`~/.local/bin`, `/opt/homebrew/bin`,
  `/usr/local/bin`, sonra PATH) ve komut yoksa aynı iletiyi yazar. Codex ve Antigravity kayıtları değişmedi.

### Eklendi
- Eklenti klasörüne İngilizce `README.md` (ne yaptığı, ayrıca kurulan `theaipanel` komutunu gerektirdiği, neyi
  çalıştırdığı, verinin nereye gittiği) ve `LICENSE` eklendi.
- Paket bilgisine proje bağlantıları eklendi (ana sayfa, depo, sorun bildirimi, sürüm notları); PyPI sayfasında görünür.
- README'nin "Web arayüzü" bölümüne ekran görüntüleri eklendi.

### Düzeltildi
- Beceri (`SKILL.md`) panelin iletilerinin sistem dilini izlediğini söylüyordu; panel her zaman Türkçe konuşur.
- `SECURITY.md`: eski `theaipanel dogrula` komut adı `theaipanel verify` olarak düzeltildi.

## [0.6.5] - 2026-12-09

### Değişti
- Panel tarayıcıyı yalnızca pencere desteği hiç olmayan araçta (Kimi) kendiliğinden açar. Claude Code, Codex ve
  Antigravity'de eklenti kullanılırken tarayıcı açılmaz, akış programın içinde kalır. Antigravity masaüstü pencereyi
  göstermeden geri çevirdiğinde ajan bunu söyler ve durur. Beceri: ajan `theaipanel ui`'yi kendisi başlatmaz; web
  arayüzü yalnızca kullanıcı terminalde çalıştırınca açılır.

### Belgeler
- README ve `theaipanel help`: her çalışmanın kendi ayarları (`<çalışma>/ayarlar.yaml`), genel ayarın yalnızca
  başlangıç değeri olduğu ve web arayüzünde nasıl değiştirileceği anlatıldı.

## [0.6.4] - 2026-12-09

### Kaldırıldı
- Doğrudan API ile çalışan hakem aracı, `theaipanel key` komutu, belgesi ve testleri kaldırıldı. Panel artık yalnızca
  ajan araçlarının CLI'larıyla (Claude Code, Codex, Antigravity, Kimi Code) çalışır. Ayar dosyanızda bu araçla bir rol
  kaldıysa panel "bilinmeyen araç" der; o rolü Ayarlar'dan ya da ayar dosyasından çıkarın.
- `theaipanel mcp` giriş kabuğundan artık yalnızca PATH'i alır.

## [0.6.3] - 2026-12-09

### Eklendi
- `theaipanel uninstall`: `integrate` ile kurulan beceri klasörlerini ve MCP kayıtlarını bulur, listeler ve onayınızı
  sorar; klasörleri Çöp Sepeti'ne taşır, kayıtları aracın kendi komutuyla siler, değişen ayar dosyalarının yedeğini
  alır. `--data` ile ayarlar ve bütün çalışmalar da taşınır (ayrı bir soruyla; süren çalışma varsa taşınmaz).
  `--dry-run` yalnızca gösterir. Eklentileri ve panelin kendisini kaldırmaz; bunların komutlarını sonda yazar.
- README'de "Bilgisayarınızda kapladığı yer" bölümü ve `theaipanel help` girişinde aynı özet: panelin yazdığı
  bütün klasörler (çalışmalar, çöp kutusu, ayarlar, önbellek, `integrate` yedekleri) ve yaklaşık boyutları.
  `theaipanel uninstall --data` önbelleği (`~/.cache/theaipanel`) de kaldırır.
- Ajan aracı karar penceresini gösteremediğinde (Kimi masaüstü ve Kimi Code hiç göstermez; Antigravity masaüstü
  göstermeden geri çevirir) panel web arayüzünü kendisi başlatır ve o çalışmanın sayfasını tarayıcınızda açar;
  başlatma, karar adımı ve son kabul orada düğmelerle yapılır. Oturum anahtarı ajana verilmez. Anında gelen
  "iptal" yanıtı da artık "pencere gösterilmedi" sayılır.

### Düzeltildi
- `theaipanel verify --tools <araç>` hiçbir zaman kaydetmiyordu: seçilmeyen rollerin testleri atlanınca gerekçe metni
  komutun beklediğiyle eşleşmiyordu (0.6.0'daki dil düzenlemesinden kalma). Metin artık tek yerden gelir.
- Eklentinin MCP sunucusu Antigravity masaüstünde açılmıyordu: masaüstü uygulamaları kabuğun PATH'ini almadığı için
  `theaipanel` komutu bulunamıyordu. Eklenti artık komutu kendisi arar (`~/.local/bin`, `/opt/homebrew/bin`,
  `/usr/local/bin`, sonra PATH); bulamazsa "pipx install theaipanel" der.
- Kimi Code hakemi: panelin ayarında model yazılı değilse kayıtlara model adı düşmüyordu; artık Kimi Code'un kendi
  ayarındaki varsayılan model (`default_model`) kaydedilir.

### Değişti
- Doğrulanmış sürümler (2026-12-09): Claude Code 2.1.339, Codex 0.174.0, Antigravity 1.5.26, Kimi Code 2.9.0.

## [0.6.2] - 2026-12-09

### Eklendi
- Eklenti paketi Codex ve Antigravity için de: `plugin/.codex-plugin/`, `plugin/.antigravity-plugin/`, Codex pazar
  yeri kaydı `.agents/plugins/marketplace.json`. Codex'te `codex plugin marketplace add Ahmopasha/theaipanel` ve
  `codex plugin add theaipanel@theaipanel`; Antigravity'de `agy plugin import claude` ya da `agy plugin install`.
  Kurulum ve `integrate` kopyasını kaldırma tablosu: `docs/ajanlar.md`.

### Değişti
- Eklenti simgesi `plugin/assets/icon.png`'ye taşındı (üç araç da aynı dosyayı kullanır).

## [0.6.1] - 2026-12-08

### Değişti
- `theaipanel integrate` onayınız olmadan hiçbir araca kurulum yapmaz: `--tools` verilmezse bulunan araçları numaralı
  listeler, hangilerine kurulacağını ve ardından bir kez daha onayınızı sorar. Soru sorulamayan ortamda (betik, boru)
  `--tools` zorunludur; `--dry-run` eskisi gibi yalnızca gösterir.

### Eklendi
- `theaipanel help [komut]`: bütün komutlar ve seçenekleri tek metinde. Uzun yardım metinleri (`help` ve her
  komutun `--help`'i) terminalde sayfa sayfa gösterilir (less gibi: ok ve boşluk tuşları, `q` ile çıkış);
  dosyaya ya da boruya giden çıktı düz basılır. Kapatmak için `THEAIPANEL_SAYFALAMA=0`.
- `docs/komutlar.md`: aynı yardım metni belge olarak. README'de web arayüzünün adım adım kullanımı, beceri (Skill)
  ve MCP ile ajan araçlarından kullanım ve bütün komutların tablosu (arşiv, çöp kutusu, `key`, `help` dahil).
- Claude Code eklentisi: `plugin/` (beceri, MCP sunucusu, simge) ve `.claude-plugin/marketplace.json`.
  `/plugin install theaipanel --marketplace Ahmopasha/theaipanel` ile kurulur ve masaüstü uygulamasının Plugins
  sayfasında görünür. Kimi masaüstü uygulaması aynı depoyu kendi eklenti biçimine çevirebilir. Ayrıntı:
  `docs/ajanlar.md`.

## [0.6.0] - 2026-12-08

### Değişti
- Panel artık yalnızca Türkçe konuşur: terminal iletileri, uyarılar, hatalar, ilerleme satırları, `--help`, raporlar,
  istemler, web arayüzü ve ajan araçlarında açılan soru pencereleri doğru Türkçe harflerle yazılır. Yalnızca komut ve
  seçenek adları İngilizcedir (`review`, `continue`, `--rubric`, `--fake` …); eski Türkçe adlar gizli takma ad olarak
  çalışmaya devam eder. Ajan araçlarına (MCP) dönen yanıtlar İngilizcedir.
- `ui_language`, `report_language` ayarları ve `THEAIPANEL_LANG` değişkeni yok sayılır. İngilizce belgeler, istemler,
  ölçüt ve örnekler kaldırıldı; `--rubric general` `genel` ölçütüne gider.
- Terimler sadeleşti: görev tanımı (brief), değerlendirme ölçütü, karar adımı (kapı), madde listesi (defter),
  düzeltici (revizör), bağımsız hakem (son sınav hakemi), yapay zekâ aracı (adaptör), çaba düzeyi (efor), hazır ayar,
  kullanım hakkı (kota). Ekranda değerler Türkçedir: önemli/küçük, küçük/büyük düzeltme, açık/çözüldü; elle karar
  modu "Siz karar verirsiniz" diye görünür. Dosyalardaki değerler (`major`, `minor`, `manual` …) değişmedi; eski
  çalışmalar olduğu gibi açılır.
- `theaipanel doctor --json` Türkçe harfleri kaçış dizisine çevirmeden yazar.

### Düzeltildi
- Uzun süre açık kalan web arayüzü ya da MCP sunucusu, bir CLI güncellendikten sonra eski sürümü bildirmiyor (ör.
  "codex: 0.174.0 → 0.170.0" yanlış uyarısı). Sürüm, ikilinin gerçek dosyası değişince yeniden okunur.
- Onaylı bir madde korunan bir cümleyi bilerek kısalttığında (gerekçesi başka yere taşındığında) "korunan cümle
  düzeltmeden sonra metinde yok" yanlış uyarısı çıkmıyor; değişim bilgi olarak, eski ve yeni cümleyle bildirilir.
- Biten bir çalışma listede hiç çalışmamış bir turu göstermiyor; kullanım özetinde satırlar birbirine yapışmıyor.

### Eklendi
- Hiç rapor vermeyen hakem için çalışma sonunda ayrı geri bildirim: bir hakem çalışmanın bütün turlarında rapor
  veremediyse panel bunu çalışma bitince bir kez söyler (terminalde "Hakem geri bildirimi", `summary.md`'de "Hiç rapor
  vermeyen hakemler"), son hatayı gösterir ve o hakemi sonraki çalışmaların ayarlarından çıkarmayı önerir. Ayarlara
  dokunmaz; karar sizindir. Bilgi `run.json`'da `silent_reviewers` alanına da yazılır.
- Son kabulde son taslağı tarayıcıda düzenleme: web arayüzünün son kabul ekranında "Son taslağı düzenle" ile taslak
  açılır; `[YAZAR: ...]` notları sayılır ve "Sonraki [YAZAR] notuna git" ile sırayla seçilir. Kaydedince son kabul
  raporu yenilenir, panelin ilk hâli `draft.panel.md` olarak saklanır ve karar günlüğüne "son taslak elle düzenlendi"
  yazılır. Sayfa açıkken taslak başka yerde değişmişse kayıt reddedilir. Düzenleme hiçbir modele gönderilmez.
- Biten çalışmanın sayfası "Son metin" sekmesiyle açılır: son metin okunur biçimde, dosyanın yeriyle gösterilir.

## [0.5.0] - 2026-12-07

### Eklendi / Added
- Panel çalışırken bilgisayar uyku moduna geçmez (varsayılan açık; ekran kapanabilir). macOS'ta `caffeinate`,
  Windows'ta `SetThreadExecutionState`, Linux'ta `systemd-inhibit`. Dizüstü pille çalışırken pil %5'e inerse engel
  kalkar, şarj aleti takılınca geri gelir. Web arayüzü iş sürerken durumu gösterir; Ayarlar'dan ya da
  `keep_awake: false` / `--allow-sleep` ile kapatılır. / The computer stays awake while the panel works (default on);
  released at 5% battery; `--allow-sleep` or `keep_awake: false` turns it off.
- Ayarlar her çalışmaya özeldir. Yeni çalışma iki adımdır: önce metin, brief ve ölçüt, sonra o çalışmanın ayarları
  (başlangıç değerleri son çalışmadan, yoksa `config.yaml`'dan gelir). Ayarlar çalışma klasöründe `ayarlar.yaml`
  dosyasına yazılır; çalışma sayfasındaki "Ayarlar" bağlantısıyla değiştirilir, iş sürerken kilitlidir. Ana menüde
  yalnızca Çalışmalar ve Yeni çalışma vardır. CLI ve MCP de çalışmanın ayarlarını kullanır. / Settings belong to
  each work: the new-work form has a settings step, each work has its own `ayarlar.yaml`, locked while a job runs.
- Arşivle ve sil: silinen çalışma çöp kutusuna gider, 30 gün içinde geri alınabilir, sonra kalıcı silinir. Çalışan
  bir iş arşivlenemez ve silinemez; silmeden önce onay penceresi çıkar. CLI: `archive`, `unarchive`, `delete`,
  `restore`, `trash`. / Archive and delete (30-day trash); a running work is protected.
- Karar beklenen her durumda açılır pencere çıkar ("Sıra sizde").
- Karar kapısında ve yeni çalışma formunda yazılanlar tarayıcıda taslak olarak saklanır: sayfadan ayrılıp dönünce ya
  da sekme kapanıp açılınca geri gelir. Kaydedilmemiş taslak varken sekme kapatılırsa tarayıcı uyarır. / Unsaved
  gate decisions and new-work drafts are kept in the browser and restored.
- Editör raporu, Özet, Metin, Son kabul ve Karar günlüğü sekmelerinde "Kopyala" düğmesi. / Copy buttons.

### Düzeltildi / Fixed
- Web arayüzü metni ilk kez hakemlere göndermeden önce açıkça onay ister: metnin gideceği roller, modeller ve
  sağlayıcılar gösterilir; kutu işaretlenmeden hiçbir şey gönderilmez ve çalışma klasörü
  oluşturulmaz. Sunucu da onaysız başlatma isteğini reddeder. / The web interface asks for explicit confirmation,
  listing the roles and providers, before the text is first sent; the server refuses an unconfirmed start.
- Web arayüzündeki ölçüt listesi aynı ölçütü iki kez göstermiyor ("Genel" ve "General"): yalnızca arayüz dilindeki
  kopya listelenir; öteki ad (`--rubric general`) yine çalışır. / The rubric list no longer shows the same bundled
  rubric twice; only the interface language's copy is listed.

## [0.4.3] - 2026-12-06

### Eklendi / Added
- `theaipanel dogrula --araclar agy`: yalnızca seçilen CLI'ların gerçek yalıtım testleri ve kaydı. Antigravity 1.5.25
  doğrulandı. / `theaipanel verify --tools agy`: test and record only the chosen CLIs.

### Düzeltildi / Fixed
- `theaipanel mcp` masaüstünden açılan ajan uygulamalarında (Kimi, Codex, Antigravity) PATH'i
  giriş kabuğundan tamamlar; Kimi'den başlatılan incelemede Claude hakeminin "kurulu değil" sayılması düzeldi. /
  `theaipanel mcp` takes PATH from the login shell when started by a desktop app.
- İstemci soruyu göstermeden anında reddederse panel bunu "pencere gösterilmedi" diye bildirir; sunucu tanı günlüğü
  `works_dir/.mcp-gunluk.log`. / An instant decline is reported as "dialog not shown"; diagnostic log added.
- Beceri: MCP araçları varken ajan `review`, `continue`, `finish` komutlarını kendisi çalıştırmaz; yalnızca kurulu
  `theaipanel` komutunu kullanır. / Skill: with MCP tools the agent never runs gate commands itself; installed command only.

## [0.4.2] - 2026-12-06

### Eklendi / Added
- Panel dört ajan aracından kullanılabilir: Claude Code, Codex, Antigravity, Kimi Code. `theaipanel entegre`
  (`integrate`) kurulu araçlara beceri dosyası (SKILL.md) ve MCP sunucusu kaydı ekler; `--goster` yalnızca gösterir.
  Değiştirdiği yapılandırma dosyalarını önce yedekler; başarısız `--force` yenilemesi geri alınır. Bkz.
  `docs/ajanlar.md`. / The panel works from four agent tools; `theaipanel integrate` adds a skill and an MCP server.
- `theaipanel mcp`: bağımlılıksız MCP sunucusu. Metni gönderen, kota harcayan ya da karar kaydeden araçlar önce
  kullanıcıya aracın penceresinde sorar (MCP elicitation); ajan bu soruyu yanıtlayamaz, kapıda kaydedilen kullanıcının
  seçimidir. Soru soramayan istemcide bu araçlar çalışmaz. Taslak yalnızca proje klasörünün içinden okunur; MCP'den
  başlayan çalışmada kapı hep elle. Pencere kaydedilecek her alanı kesmeden gösterir; onay gösterilen içeriğe
  bağlıdır (sonradan değişirse işlem yapılmaz); kapıdaki devam yalnızca kullanıcının pencerede verdiği kararlarla
  yapılır; çalışma başına tek açık soru. Oturum kapanırsa süren iş yarıda kesilmez. / `theaipanel mcp`: the panel asks
  the user directly before sending, at the gate and at final acceptance; consent is bound to the content shown.
- `theaipanel skill [--yaz klasör]`: beceri dosyasını basar ya da yazar. Ajan kapı kararını, son kabulü ve verinin
  sağlayıcılara gitmesi onayını vermez; panelin ayarlarına dokunmaz. / `theaipanel skill`: prints or writes the skill.

## [0.4.1] - 2026-12-03

0.4.0 etiketlendi ama PyPI'ye çıkmadı (Linux ve Windows testleri düştü); 0.4.0'ın bütün değişiklikleri bu sürümdedir.
/ 0.4.0 was tagged but never reached PyPI; this release carries all of its changes.

### Düzeltildi / Fixed
- Argüman sınırı testi platformu açıkça seçer (Linux'ta 120 000 bayt beklenir). / The argument-limit test pins the
  platform.
- Windows: istem dosyaları (stdin, `prompt.md`) satır sonu çevrilmeden yazılır; CRLF taslak metin revizörüne bozulmadan
  gider. / Windows: prompt files are written without newline translation.

## [0.4.0] - 2026-12-03

### Eklendi / Added
- Codex revizör olabilir (Y12). Codex'e dosya aracı verilmez: panel taslağı isteme koyar, Codex düzeltilmiş tam metni
  yanıtında işaret satırları arasında verir, dosyayı panel yazar. Codex hakemle aynı yalıtımda kalır; çalışma
  klasörünün dışına (okumak için bile) çıkamaz. Ayarlar'da revizörde Codex ve efor menüsü. / Codex can be the
  reviser: no file tool; it returns the revised text and the panel writes the file.
- Antigravity ve Kimi de aynı metin kipiyle revizör olabilir; yalıtımları hakemdekiyle aynı kalır. Kurulum
  sihirbazı varsayılan olarak yine Claude Code'u önerir. / Antigravity and Kimi can be the reviser in the same
  text mode.

### Düzeltildi / Fixed
- Linux'ta tek argüman sınırı (128 KiB) hesaba katılır: Antigravity uzun istemi dosyadan okutur, Kimi anlaşılır hata
  verir. Kurulamayan bir çağrı artık iz dökümü değil, başarısız çağrı olarak kaydedilir. / The Linux single-argument
  limit is respected; a call that cannot be built is recorded as a failed call.
- `doctor`, Codex'in genel `AGENTS.md` / `AGENTS.override.md` dosyası doluysa uyarır (içerik hakem ve revizör
  çağrılarına girebilir). / `doctor` warns about a non-empty global Codex AGENTS file.

## [0.3.0] - 2026-12-03

### Düzeltildi / Fixed
- Ayarlar: Safari'de Kaydet "istek bu sayfadan gelmiyor" diye reddediliyordu (Safari, `Referrer-Policy: no-referrer`
  altında Origin'i `null` gönderiyor). Politika `same-origin` yapıldı; `null` Origin yalnızca tarayıcının
  `Sec-Fetch-Site: same-origin` başlığıyla ve oturum belirteciyle kabul edilir. / Settings: Save was refused in Safari.
- Ayarlar: Codex efor alanı serbest metin yerine açılır menü (low, medium, high, xhigh, max). / Codex effort is a dropdown.
- Ayarlar: yeni seçilen ve kurulu olan bir CLI (ör. editör olarak Kimi) "bulunamadı" diye kaydedilemiyordu; kaydetme
  hatası artık nedeni söyler. / Settings: a newly chosen installed CLI could not be saved; the error now says why.
- Testler kullanıcının gerçek yapılandırmasından (ör. `ui_language: en`) etkilenmiyor. / Tests ignore the user's config.

### Eklendi / Added
- Bir çağrı Ctrl+C ile kesildiğinde alt süreç ağacı da kapatılır. / Ctrl+C also stops the child process tree.
- Kabukta `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` tanımlıysa artık Claude Code çağrılarına aktarılır. / The
  traffic opt-out is now passed through to Claude Code calls.

### Değişti / Changed
- Brief şablonuna "Kalite çıtası" ve "Teslim" başlıkları; hakem, editör ve revizör istemleri bunları kullanır
  (hakem çıtadan uzak tutan sorunları önce bulur, çözümleri teslim biçiminde önerir; editör uymayan çözümü uyarlar).
  `new` yönergesi ve hızlı başlangıçta "brief'i iyi yazmak", "her bilgi tek yerde" notu. / Brief gains "Quality bar"
  and "Delivery"; prompts use them.
- Veri koruması kullanıcının kendi ölçütünü de tarar (ölçüt de sağlayıcıya gider). / The data guard also scans your
  own rubric.
- Veri uyarısında "metin nereye gider" tablosu: sağlayıcı, şirketin merkezi ve kurum ağ geçidi; metin yurt
  dışına çıkmamalıysa ne yapılır. / "Where does the text go" table in the data warning.

## [0.2.2] - 2026-12-03

### Eklendi / Added
- Metnin gittiği adres: `ANTHROPIC_BASE_URL` / `OPENAI_BASE_URL` tanımlıysa `doctor`, `adaptorler`, kurulum, web
  arayüzü ve tur kaydı metnin o adrese gittiğini söyler (yalnızca ana makine; anahtar asla). / Endpoint visibility
  when the provider address is overridden.
- Karar günlüğü: her çalışmada yalnızca ekleme yapılan `gunluk.jsonl` (kaynak: komut satırı / arayüz, sha256 zinciri);
  `status` ve arayüzde "Karar günlüğü" sekmesi. / Append-only decision log with a hash chain.
- Kullanım özeti (`kullanim.jsonl`, `summary.md`) ve isteğe bağlı `limits` (çalışma başına çağrı/token; %80 uyarı,
  aşımda durur; `continue --sinir-asimi`). / Usage summary and optional per-work limits.

## [0.2.1] - 2026-12-02

### Değişti / Changed
- Ayarlar: her rolde ve her CLI'da model açılır listesi; modelin adındaki efor (Gemini) efor seçicisini kilitler;
  hakem kimliği silik örnek; kaydetme sonucu sayfanın üstünde ve terminalde. / Settings: model lists for every role,
  model-embedded effort locks the selector, placeholder reviewer id, visible save result.
- "Nasıl çalışır?" rehberi. / "How it works" guide.
- Tasarım turu: `DESIGN.md` (tasarım kuralları) ve arayüzün buna göre cilalanması — okunaklılık, boşluk ritmi, odak ve
  seçim renkleri, durum rozetleri, telefon genişliği. / Design pass: `DESIGN.md` and a polished interface.
- Erişim reddinde gerçek neden (oturum anahtarı / Origin) gösterilir ve terminale yazılır; iş günlüğünde komut satırı
  yönergeleri gösterilmez. / Clear 403 reasons; CLI instructions hidden from the job log.

## [0.2.0] - 2026-12-02

### Eklendi / Added
- `theaipanel ui`: yerel web arayüzü — çalışmalar, düğmeli karar kapısı, canlı iş günlüğü, yeni çalışma, ayarlar.
  / Local web interface: works, decision gate with buttons, live job log, new work, settings.
- Çalışma kilidi: komut satırı ve arayüz aynı çalışmada aynı anda iş yapmaz. / Per-work lock shared by CLI and UI.

### Değişti / Changed
- CI: macOS testleri haftalık ve elle; push'ta Linux ve deneysel Windows. / macOS CI weekly and on demand.

## [0.1.0] - 2026-12-01

İlk yayın. / First release.

### Eklendi / Added
- Yalıtılmış hakemler, A/B/C anonimliği, bulgu defteri, karar kapısı, durma kuralı ve son kabulle çok modelli
  inceleme döngüsü (Claude Code, Codex, Antigravity, Kimi Code adaptörleri). / Multi-model review loop with isolated
  reviewers, anonymity, a finding ledger, a decision gate, a stopping rule and final acceptance.
- `theaipanel setup` kurulum sihirbazı (ön ayarlar, önerilen güçlü modeller, çağrı tahmini), `doctor`, `adaptorler`,
  `preflight`, `dogrula`. / Setup wizard, doctor, adapters catalog, preflight and real isolation tests.
- Sahte (demo) adaptör ve hataları bilerek yerleştirilmiş vitrin örneği. / Fake adapter and a showcase sample.
- Türkçe ve İngilizce arayüz, raporlar ve istem şablonları. / Turkish and English interface, reports and prompts.
- macOS ve Linux; deneysel Windows desteği. / macOS and Linux; experimental Windows.
- Doğrulanmış CLI sürümleri: claude 2.1.328, codex 0.170.0, agy 1.5.20, kimi 2.7.2.
