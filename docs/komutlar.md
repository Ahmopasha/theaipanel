# Komutlar ve seçenekler

Bu sayfa `theaipanel help` çıktısının aynısıdır. Terminalde aynı metni sayfa sayfa görmek için `theaipanel help`, tek bir komut için `theaipanel <komut> --help` yazın.

```text
THE AI PANEL — KOMUTLAR VE SEÇENEKLER

Bu metin bütün komutları ve seçeneklerini sırayla anlatır. Ok tuşlarıyla, boşluk tuşuyla (sonraki sayfa) ve
b tuşuyla (önceki sayfa) gezinin; / ile arayın; q ile çıkın. Tek bir komutun yardımı için:
theaipanel <komut> --help (ör. theaipanel review --help).

İlk deneme (ayar ve abonelik gerekmez): theaipanel demo

Sık kullanılan sıra:
  theaipanel setup                       rolleri seçip ayar dosyasını yazar
  theaipanel new <ad> --text taslak.md   çalışma açar; sonra brief.md'yi (görev tanımı) doldurun
  theaipanel review <çalışma> --rubric genel
  theaipanel continue <çalışma>          karar adımındaki kararlarınızı uygular, sonraki turu çalıştırır
  theaipanel finish <çalışma>            son kabulü verir
  theaipanel ui                          aynı işleri tarayıcıdan yapmak için web arayüzü
  theaipanel ollama status               yerel modeller (Ollama): kurmak, model indirmek, silmek için
                                         install, pull <model>, rm <model>; önce boyutu söyler ve sorar

Her çalışmanın kendi ayarları vardır (<çalışma>/ayarlar.yaml: roller, modeller, düşünme düzeyleri, tur sayısı).
Genel ayar dosyası yalnızca yeni çalışmanın başlangıç değeridir; değiştirmek için web arayüzünde çalışmanın Ayarlar
sayfasını kullanın.

Bilgisayarınızda kapladığı yer:
  ~/theaipanel-calismalar/      çalışmalar (works_dir). Her çalışma, her turdaki model yanıtlarını denetim için saklar:
                                çalışma başına genellikle 1-10 MB. Silinen çalışma .cop/ altında 30 gün bekler.
  ~/.config/theaipanel/         ayarlar, kendi ölçütleriniz, doğrulama kayıtları (birkaç KB)
  ~/.cache/theaipanel/          ön denetim sonuçları; model çağrılarının geçici klasörleri çağrı bitince silinir
  integrate ile                 ajan araçlarının klasörlerine beceri dosyası ve ayar yedekleri (*.theaipanel-*.bak)
  Ollama ve modeller            yalnızca siz kurup indirirseniz; modeller ~/.ollama/models altında, model başına
                                birkaç GB'tan onlarca GB'a. Panel yalnızca kendi kurduğu Ollama'yı ve indirdiği
                                modelleri kaldırır: theaipanel ollama uninstall --models
Güncellemek için (önce gösterir ve sorar; yalnızca görmek için --check):
  theaipanel update              theaipanel, theaiworkers, eklentileri ve integrate kopyaları
Kaldırmak için (her biri önce gösterir ve sorar; önce görmek için --dry-run):
  theaipanel uninstall           integrate kurulumu (araç araç seçilir)
  theaipanel uninstall --data    yalnızca panel çalışmaları (Çöp Sepeti'ne)
  theaipanel uninstall --models  yalnızca panelin indirdiği modeller
  theaipanel uninstall --self    panelin kendisi: integrate kurulumu, ayarlar, önbellek, program
  theaipanel uninstall --all     hepsi: --models, --data ve --self birlikte (seçenekler birlikte de yazılabilir;
                                 her bölüm ayrıca sorulur)

Belgeler: README.md ve docs/ klasörü (https://github.com/Ahmopasha/theaipanel).

kullanım: theaipanel [-h] [--version] [--config dosya] <komut> ...

The AI Panel: metninizi birden çok yapay zekâ modeline inceleten hakem paneli. Bütün komutlar ve
seçenekleri, sayfa sayfa: theaipanel help. Ayrıntı: https://github.com/Ahmopasha/theaipanel

seçenekler:
  -h, --help      bu yardımı gösterir
  --version       sürümü gösterir
  --config dosya  ayar dosyasının (config.yaml) yolu. Verilmezse: ~/.config/theaipanel/config.yaml

komutlar:
  <komut>
    init          örnek bir ayar dosyası (config.yaml) yazar
    setup         kurulu yapay zekâ araçlarına göre rolleri seçip ayar dosyasını yazar
    archive       çalışmayı listeden gizler; dosyalar yerinde kalır
    unarchive     arşivdeki çalışmayı listeye geri getirir
    delete        çalışmayı çöp kutusuna taşır; 30 gün içinde geri alabilirsiniz
    restore       çöp kutusundaki çalışmayı geri getirir
    trash         çöp kutusundaki çalışmaları listeler
    new           yeni bir çalışma klasörü açar
    demo          örnek bir çalışmayı deneme aracıyla çalıştırır: ayar, hesap ve abonelik gerekmez, gerçek
                  model çağrılmaz
    review        çalışmayı başlatır: 1. turu çalıştırır ve karar adımında durur
    continue      karar adımındaki kararlarınızı uygular ve sonraki turu çalıştırır
    brief         çalışmanın görev tanımını yeni bir sürümle günceller (eski sürüm saklanır)
    finish        son kabulü verir ya da çalışmayı açık maddelerle bitirir
    status        çalışmanın kısa özetini gösterir; --full ile ayrıntılı raporun tamamını
    export        çalışmanın son metnini (bitmediyse güncel taslağı) Word belgesi (.docx) olarak yazar
    report        kim ne yaptı: rol ve model başına bulgu, kabul, ret, açık, süre ve çağrı sayısı
    holdout       bağımsız hakemi bu çalışma için açar, kapatır ya da hemen çalıştırır
    verify        yapay zekâ araçlarının gerçek testlerini çalıştırır; geçerse kurulu sürümleri doğrulanmış
                  olarak kaydeder (kullanım hakkı harcar; yalnızca kaynak depodan kurulumda çalışır)
    doctor        model çağırmadan araçların kurulumunu ve rollerin hazır olup olmadığını denetler
    adapters      panelin desteklediği yapay zekâ araçlarını ve kurulu olup olmadıklarını listeler
    ui            web arayüzünü açar (yalnızca bu bilgisayardan erişilir)
    skill         ajan araçları için beceri dosyasını (SKILL.md) gösterir ya da bir klasöre yazar
    integrate     paneli ajan araçlarına bağlar: beceri dosyası ve MCP sunucusu (Claude Code, Codex,
                  Antigravity, Kimi Code; VS Code'a yalnız MCP kaydı). Eklenti (plugin) kurmaz; araçta panel
                  zaten eklenti olarak kuruluysa o aracı atlar
    uninstall     panelin kurduklarını kaldırır; seçeneksiz: integrate kurulumu, araç araç sorar (önce
                  listeler; klasörler Çöp Sepeti'ne taşınır)
    update        pazar yerimizdeki araçları (theaipanel, theaiworkers, eklentileri) tek komutla günceller;
                  önce gösterir ve sorar
    mcp           paneli ajan araçları için MCP sunucusu olarak çalıştırır (stdio)
    ollama        yerel modeller: Ollama'yı kurar, başlatır; model indirir, listeler, siler (önce boyutu
                  söyler ve sorar)
    help          bütün komutları ve seçeneklerini sayfa sayfa gösterir
    preflight     her aracın kurulu, oturum açılmış ve çalışır olduğunu dener (kullanım hakkı harcar)


====================================================================================================
theaipanel init — örnek bir ayar dosyası (config.yaml) yazar
====================================================================================================

kullanım: theaipanel init [-h] [--fake] [--works-dir WORKS_DIR] [--force]

seçenekler:
  -h, --help            bu yardımı gösterir
  --fake                bütün rolleri deneme aracına verir; abonelik gerekmez, gerçek model çağrılmaz
  --works-dir WORKS_DIR
                        çalışmaların duracağı klasör. Verilmezse: ~/theaipanel-calismalar
  --force               ayar dosyası varsa üzerine yazar


====================================================================================================
theaipanel setup — kurulu yapay zekâ araçlarına göre rolleri seçip ayar dosyasını yazar
====================================================================================================

kullanım: theaipanel setup [-h] [--preset {single,economy,balanced,thorough}] [--yes] [--force]

seçenekler:
  -h, --help            bu yardımı gösterir
  --preset {single,economy,balanced,thorough}
                        hazır ayar: single (tek hakem; kısa ve basit metinler), economy (az kullanım),
                        balanced (dengeli), thorough (titiz). Verilmezse: balanced
  --yes                 soru sormadan önerilen seçimleri kullanır
  --force               ayar dosyası varsa yedeğini alıp üzerine yazar


====================================================================================================
theaipanel archive — çalışmayı listeden gizler; dosyalar yerinde kalır
====================================================================================================

kullanım: theaipanel archive [-h] çalışma

değerler:
  çalışma     çalışmanın adı

seçenekler:
  -h, --help  bu yardımı gösterir


====================================================================================================
theaipanel unarchive — arşivdeki çalışmayı listeye geri getirir
====================================================================================================

kullanım: theaipanel unarchive [-h] çalışma

değerler:
  çalışma     çalışmanın adı

seçenekler:
  -h, --help  bu yardımı gösterir


====================================================================================================
theaipanel delete — çalışmayı çöp kutusuna taşır; 30 gün içinde geri alabilirsiniz
====================================================================================================

kullanım: theaipanel delete [-h] [--yes] çalışma

değerler:
  çalışma     çalışmanın adı

seçenekler:
  -h, --help  bu yardımı gösterir
  --yes       onay sormaz


====================================================================================================
theaipanel restore — çöp kutusundaki çalışmayı geri getirir
====================================================================================================

kullanım: theaipanel restore [-h] ad

değerler:
  ad          çalışmanın çöp kutusundaki adı (görmek için: theaipanel trash)

seçenekler:
  -h, --help  bu yardımı gösterir


====================================================================================================
theaipanel trash — çöp kutusundaki çalışmaları listeler
====================================================================================================

kullanım: theaipanel trash [-h]

seçenekler:
  -h, --help  bu yardımı gösterir


====================================================================================================
theaipanel new — yeni bir çalışma klasörü açar
====================================================================================================

kullanım: theaipanel new [-h] [--text dosya | --example | --showcase] ad

değerler:
  ad            çalışmanın kısa adı (ör. kurulum-rehberi)

seçenekler:
  -h, --help    bu yardımı gösterir
  --text dosya  incelenecek metnin dosyası (.md, .txt, .tex); çalışma klasörüne kopyalanır. Word belgesi
                (.docx) verirseniz Markdown'a çevrilip metin.md olarak yazılır
  --example     denemek için paketteki örnek metni kullanır
  --showcase    içine bilerek hata konmuş vitrin örneği (metin, görev tanımı ve cevap anahtarı)


====================================================================================================
theaipanel demo — örnek bir çalışmayı deneme aracıyla çalıştırır: ayar, hesap ve abonelik gerekmez, gerçek model çağrılmaz
====================================================================================================

kullanım: theaipanel demo [-h] [--no-ui]

seçenekler:
  -h, --help  bu yardımı gösterir
  --no-ui     ilk tur bitince web arayüzünü açmaz; yalnızca sıradaki komutu yazar


====================================================================================================
theaipanel review — çalışmayı başlatır: 1. turu çalıştırır ve karar adımında durur
====================================================================================================

kullanım: theaipanel review [-h] [--brief dosya] --rubric ölçüt [--max-rounds sayı] [--gate {manual,auto}]
                            [--yes] [--allow-sleep]
                            çalışma

değerler:
  çalışma               çalışmanın adı (kısa adı da olur: yedek) ya da klasörü (içinde metin ve brief.md
                        olur) ya da incelenecek metnin dosyası

seçenekler:
  -h, --help            bu yardımı gösterir
  --brief dosya         yalnızca bir metin dosyası verdiyseniz: görev tanımı dosyası
  --rubric ölçüt        değerlendirme ölçütünün adı: genel (her tür metin), akademik (makale, tez bölümü),
                        teknik-rehber (rehber, README), robot-izi (gönderi, blog yazısı: robot yazmış gibi
                        mi?) ya da kendi ölçütünüz (~/.config/theaipanel/olcutler/)
  --max-rounds sayı     en çok kaç tur yapılacağı. Verilmezse: ayar dosyası
  --gate {manual,auto}  karar adımı: manual (siz karar verirsiniz) ya da auto (otomatik). Verilmezse: ayar
                        dosyası
  --yes                 veri koruması ve görünmez karakter uyarılarını onaylanmış sayar
  --allow-sleep         panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)


====================================================================================================
theaipanel continue — karar adımındaki kararlarınızı uygular ve sonraki turu çalıştırır
====================================================================================================

kullanım: theaipanel continue [-h] [--retry-reviewers] [--verify-round] [--over-limit] [--partial-reviewers]
                              [--brief-round] [--accept-all] [--yes] [--allow-sleep]
                              çalışma

değerler:
  çalışma              çalışmanın adı (kısa adı da olur: yedek) ya da klasörü

seçenekler:
  -h, --help           bu yardımı gösterir
  --retry-reviewers    yanıt vermeyen hakemleri editörden önce yeniden çağırır (hiçbir hakem yanıt
                       vermediyse bu kendiliğinden yapılır)
  --verify-round       son kabul beklenirken son metin için bir doğrulama turu açar (tur sınırı bir artar)
  --over-limit         ayar dosyasındaki kullanım sınırlarını bu çalıştırmada yok sayar
  --partial-reviewers  yanıt veren hakem sayısı en az hakem sayısının altındaysa turu gelen yanıtlarla
                       sürdürür
  --brief-round        görev tanımının henüz incelenmemiş yeni sürümü için yeni bir tur açar (tur sınırı bir
                       artar)
  --accept-all         karar adımında editörün planındaki, kararı boş kalan bütün maddeleri kabul eder;
                       verdiğiniz retler korunur (bu olmadan kararı boş madde varken hiçbir şey uygulanmaz)
  --yes                doğrulama turunda son taslağın veri koruması ve görünmez karakter uyarılarını
                       onaylanmış sayar
  --allow-sleep        panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)


====================================================================================================
theaipanel brief — çalışmanın görev tanımını yeni bir sürümle günceller (eski sürüm saklanır)
====================================================================================================

kullanım: theaipanel brief [-h] --reason metin [--confirm] [--yes] çalışma dosya

değerler:
  çalışma         çalışmanın adı (kısa adı da olur: yedek) ya da klasörü
  dosya           yeni görev tanımı dosyası (ör. düzenlediğiniz brief.md)

seçenekler:
  -h, --help      bu yardımı gösterir
  --reason metin  bu sürümün neden yazıldığı (çalışma kaydına yazılır)
  --confirm       farkı gösterir ve sormadan kaydeder
  --yes           veri koruması ve görünmez karakter uyarılarını onaylanmış sayar


====================================================================================================
theaipanel finish — son kabulü verir ya da çalışmayı açık maddelerle bitirir
====================================================================================================

kullanım: theaipanel finish [-h] [--allow-sleep] çalışma

değerler:
  çalışma        çalışmanın adı (kısa adı da olur: yedek) ya da klasörü

seçenekler:
  -h, --help     bu yardımı gösterir
  --allow-sleep  panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)


====================================================================================================
theaipanel status — çalışmanın kısa özetini gösterir; --full ile ayrıntılı raporun tamamını
====================================================================================================

kullanım: theaipanel status [-h] [--full] çalışma

değerler:
  çalışma        çalışmanın adı (kısa adı da olur: yedek) ya da klasörü

seçenekler:
  -h, --help     bu yardımı gösterir
  --full, --tam  ayrıntılı raporun tamamı (summary.md): tur tablosu, kim ne yaptı, model ve efor, kullanım


====================================================================================================
theaipanel export — çalışmanın son metnini (bitmediyse güncel taslağı) Word belgesi (.docx) olarak yazar
====================================================================================================

kullanım: theaipanel export [-h] [--out dosya] çalışma

değerler:
  çalışma      çalışmanın adı (kısa adı da olur: yedek) ya da klasörü

seçenekler:
  -h, --help   bu yardımı gösterir
  --out dosya  yazılacak .docx dosyası. Verilmezse çalışma klasörüne yazılır


====================================================================================================
theaipanel report — kim ne yaptı: rol ve model başına bulgu, kabul, ret, açık, süre ve çağrı sayısı
====================================================================================================

kullanım: theaipanel report [-h] [--all] [--svg dosya] [--json] [çalışma]

değerler:
  çalışma      çalışmanın adı (kısa adı da olur: yedek) ya da klasörü

seçenekler:
  -h, --help   bu yardımı gösterir
  --all        arşivde olmayan bütün çalışmaların toplamı (aynı araç ve model tek satırda)
  --svg dosya  paylaşılabilir görseli bu SVG dosyasına yazar (PNG için web arayüzündeki Kim ne yaptı bölümü)
  --json       raporu JSON olarak yazar


====================================================================================================
theaipanel holdout — bağımsız hakemi bu çalışma için açar, kapatır ya da hemen çalıştırır
====================================================================================================

kullanım: theaipanel holdout [-h] [--on | --off | --now] [--yes] [--allow-sleep] çalışma

değerler:
  çalışma        çalışmanın adı (kısa adı da olur: yedek) ya da klasörü

seçenekler:
  -h, --help     bu yardımı gösterir
  --on           bu çalışmada açar: panelin sonunda, son kabulden önce bir kez çalışır
  --off          bu çalışmada kapatır
  --now          son (ya da güncel) metin üzerinde hemen bir kez çalışır
  --yes          veri koruması ve görünmez karakter uyarılarını onaylanmış sayar (--now ile)
  --allow-sleep  panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)


====================================================================================================
theaipanel verify — yapay zekâ araçlarının gerçek testlerini çalıştırır; geçerse kurulu sürümleri doğrulanmış olarak kaydeder (kullanım hakkı harcar; yalnızca kaynak depodan kurulumda çalışır)
====================================================================================================

kullanım: theaipanel verify [-h] [--tools araçlar] [--allow-sleep]

seçenekler:
  -h, --help       bu yardımı gösterir
  --tools araçlar  yalnızca bu araçları sınar ve kaydeder (virgülle, ör. codex,agy)
  --allow-sleep    panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)


====================================================================================================
theaipanel doctor — model çağırmadan araçların kurulumunu ve rollerin hazır olup olmadığını denetler
====================================================================================================

kullanım: theaipanel doctor [-h] [--json]

seçenekler:
  -h, --help  bu yardımı gösterir
  --json      sonucu JSON olarak yazar


====================================================================================================
theaipanel adapters — panelin desteklediği yapay zekâ araçlarını ve kurulu olup olmadıklarını listeler
====================================================================================================

kullanım: theaipanel adapters [-h] [--json]

seçenekler:
  -h, --help  bu yardımı gösterir
  --json      listeyi JSON olarak yazar


====================================================================================================
theaipanel ui — web arayüzünü açar (yalnızca bu bilgisayardan erişilir)
====================================================================================================

kullanım: theaipanel ui [-h] [--port sayı] [--no-browser] [--json-ready] [--parent-stdin] [--allow-sleep]

seçenekler:
  -h, --help      bu yardımı gösterir
  --port sayı     port numarası. Verilmezse: boş bir port
  --no-browser    tarayıcıyı açmaz, yalnızca adresi yazar
  --json-ready    başka bir program için: sunucu hazır olunca standart çıktıya tek satır JSON yazar (port,
                  adres, oturum anahtarı, sürüm); öteki iletiler standart hata akışına gider. Tarayıcıyı
                  açmaz
  --parent-stdin  başka bir program için: standart girdi kapanınca (başlatan program kapandı ya da çöktü)
                  süren iş bitince kapanır. Bu kipte sayfalar kapanınca kendiliğinden kapanmaz
  --allow-sleep   panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)


====================================================================================================
theaipanel skill — ajan araçları için beceri dosyasını (SKILL.md) gösterir ya da bir klasöre yazar
====================================================================================================

kullanım: theaipanel skill [-h] [--write klasör] [--force]

seçenekler:
  -h, --help      bu yardımı gösterir
  --write klasör  beceri klasörü (ör. ~/.claude/skills); içine theaipanel/SKILL.md yazılır
  --force         farklı bir SKILL.md varsa üzerine yazar


====================================================================================================
theaipanel integrate — paneli ajan araçlarına bağlar: beceri dosyası ve MCP sunucusu (Claude Code, Codex, Antigravity, Kimi Code; VS Code'a yalnız MCP kaydı). Eklenti (plugin) kurmaz; araçta panel zaten eklenti olarak kuruluysa o aracı atlar
====================================================================================================

kullanım: theaipanel integrate [-h] [--tools araçlar] [--skill-only | --mcp-only] [--dry-run] [--force]

seçenekler:
  -h, --help       bu yardımı gösterir
  --tools araçlar  virgülle: claude,codex,agy,kimi,vscode. Verilmezse: bulunan araçlar listelenir ve
                   hangilerine kurulacağı sorulur
  --skill-only     yalnızca beceri dosyası
  --mcp-only       yalnızca MCP kaydı
  --dry-run        yapılacakları yazar, hiçbir şeyi değiştirmez
  --force          var olan kaydı ve beceri dosyasını yeniler; panel eklenti olarak kurulu olan araca da
                   kurar


====================================================================================================
theaipanel uninstall — panelin kurduklarını kaldırır; seçeneksiz: integrate kurulumu, araç araç sorar (önce listeler; klasörler Çöp Sepeti'ne taşınır)
====================================================================================================

kullanım: theaipanel uninstall [-h] [--tools araçlar] [--data] [--models] [--self] [--all] [--dry-run]
                               [--yes]

seçenekler:
  -h, --help       bu yardımı gösterir
  --tools araçlar  virgülle: claude,codex,agy,kimi,vscode. Verilmezse: kurulu olanlar araç araç listelenir
                   ve hangilerinden kaldırılacağı sorulur
  --data           yalnızca çalışmalar klasöründeki panel çalışmalarını Çöp Sepeti'ne taşır (ayrıca sorulur;
                   klasördeki başka dosyalara dokunmaz)
  --models         yalnızca panelin indirdiği yerel modelleri siler (ayrıca sorulur)
  --self           panelin kendisini kaldırır: integrate kurulumu, ayarlar, önbellek ve pipx ile kurulduysa
                   program (her adım ayrıca sorulur; çalışmalar kalır)
  --all            üç bölümü birden kaldırır: --models, --data ve --self birlikte yazılmış gibi çalışır (bu
                   sırayla; her bölüm ayrıca sorulur, --yes bu soruları geçmez)
  --dry-run        bulunanları yazar, hiçbir şeyi değiştirmez
  --yes            integrate kurulumu için sormaz (çalışmalar, modeller, ayarlar ve program için yine sorar)


====================================================================================================
theaipanel update — pazar yerimizdeki araçları (theaipanel, theaiworkers, eklentileri) tek komutla günceller; önce gösterir ve sorar
====================================================================================================

kullanım: theaipanel update [-h] [--check] [--yes]

seçenekler:
  -h, --help  bu yardımı gösterir
  --check     yalnızca kurulu ve en yeni sürümleri, yapılacakları gösterir; hiçbir şeyi değiştirmez
  --yes       sormaz


====================================================================================================
theaipanel mcp — paneli ajan araçları için MCP sunucusu olarak çalıştırır (stdio)
====================================================================================================

kullanım: theaipanel mcp [-h] [--allow-sleep]

seçenekler:
  -h, --help     bu yardımı gösterir
  --allow-sleep  panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)


====================================================================================================
theaipanel ollama — yerel modeller: Ollama'yı kurar, başlatır; model indirir, listeler, siler (önce boyutu söyler ve sorar)
====================================================================================================

kullanım: theaipanel ollama [-h] eylem ...

değerler:
  eylem
    status     Ollama kurulu mu, çalışıyor mu; kurulu modeller, boş disk ve bellek
    install    Ollama'yı kurar (macOS: Homebrew ya da resmi uygulama; önce sorar)
    start      Ollama'yı arka planda başlatır (panel gerektiğinde kendisi de başlatır)
    stop       panelin başlattığı Ollama'yı durdurur
    models     kurulu modelleri ve boyutlarını listeler
    pull       bir modeli indirir (önce boyutunu, boş diski ve belleği söyler, sorar)
    rm         panelin indirdiği bir modeli siler (önce sorar; başka yolla indirilene dokunmaz)
    uninstall  Ollama'yı yalnızca panel kurduysa kaldırır (önce sorar); --models ile panelin indirdiği
               modelleri de siler

seçenekler:
  -h, --help   bu yardımı gösterir


====================================================================================================
theaipanel help — bütün komutları ve seçeneklerini sayfa sayfa gösterir
====================================================================================================

kullanım: theaipanel help [-h] [komut]

değerler:
  komut       yalnızca bu komutun yardımı (ör. review)

seçenekler:
  -h, --help  bu yardımı gösterir


====================================================================================================
theaipanel preflight — her aracın kurulu, oturum açılmış ve çalışır olduğunu dener (kullanım hakkı harcar)
====================================================================================================

kullanım: theaipanel preflight [-h] [--timeout saniye] [--allow-sleep]

seçenekler:
  -h, --help        bu yardımı gösterir
  --timeout saniye  her deneme için süre sınırı
  --allow-sleep     panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)
```
