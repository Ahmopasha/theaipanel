# Paneli ajan araçlarından kullanmak

Panel dört ajan aracından kullanılabilir: Claude Code, Codex, Antigravity ve Kimi Code. Hiçbirine bağlı değildir;
komut satırı ve `theaipanel ui` her zaman aynen çalışır.

```bash
theaipanel integrate --dry-run             # bulunan araçları ve yapılacakları gösterir, hiçbir şeyi değiştirmez
theaipanel integrate                       # bulunan araçları listeler, hangilerine kurulacağını sorar
theaipanel integrate --tools codex,kimi    # yalnızca bunlara kurar (sormaz)
```

Panel onayınız olmadan hiçbir araca kurulum yapmaz. `--tools` vermezseniz bulduğu araçları numaralı listeler ("1,3"
ya da "hepsi" yazarsınız) ve seçiminizi bir kez daha sorar; Enter ya da "h" ile vazgeçerseniz hiçbir şey yazılmaz.
Soru sorulamayan bir ortamda (betik, boru) `--tools` zorunludur. Kurulu olmayan araçlar listede çıkmaz. Paneli yeni
bir sürüme yükselttikten sonra beceri dosyalarını tazelemek için `theaipanel integrate --force` çalıştırın.

Her araç için iki parça kurulur:

| Araç | Beceri dosyası | MCP kaydı | Kullanıcıya soru (elicitation) |
|---|---|---|---|
| Claude Code | `~/.claude/skills/theaipanel/SKILL.md` | `claude mcp add --scope user` | var |
| Codex | `~/.agents/skills/theaipanel/SKILL.md` | `codex mcp add` + `tool_timeout_sec = 900` | var |
| Antigravity | `~/.gemini/config/skills/theaipanel/SKILL.md` | `agy mcp add` | komut satırı bildiriyor; masaüstü uygulamasında pencere açılmadı (aşağıya bakın) |
| Kimi Code | `~/.agents/skills/theaipanel/SKILL.md` | `~/.kimi-code/mcp.json` | yok |

Denenen sürümler: Claude Code 2.1.328, Codex 0.170.0, Antigravity 1.5.25, Kimi Code 2.7.2. Konumlar araçların kendi
belgelerinden alındı; bir araç konumunu değiştirirse `--dry-run` çıktısıyla karşılaştırın.

## Eklenti olarak kurmak (önerilen)

Panel her araca bir **eklenti** (plugin) olarak da kurulabilir. Eklenti, `integrate`'in yazdığı iki parçayı (beceri
dosyası ve MCP sunucusu) tek pakette getirir; aracın Plugins sayfasında görünür ve aracın kendi komutuyla güncellenir
ya da kaldırılır. Paket depodaki `plugin/` klasörüdür: beceri, MCP sunucusu (`theaipanel mcp`), simge ve her araç için
bir tanım dosyası (`.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`). Eklenti paneli kurmaz;
`theaipanel` komutunun kurulu ve PATH'te olmasını bekler (`pipx install theaipanel`).

Bazı uygulamalar elle kurulmuş becerileri hiç listelemez: Claude Code ve Kimi masaüstü uygulamalarının Plugins
sayfaları yalnızca eklentileri gösterir. Kimi masaüstü uygulaması Kimi Code komut satırı aracından ayrı bir programdır;
`~/.agents/skills` ve `~/.kimi-code/mcp.json` dosyalarını okumaz.

| Araç | Kurulum | Kaldırma |
|---|---|---|
| Claude Code | oturumda `/plugin install theaipanel --marketplace Ahmopasha/theaipanel` (eski sürümlerde önce `/plugin marketplace add Ahmopasha/theaipanel`, sonra `/plugin install theaipanel@theaipanel`) | `/plugin uninstall theaipanel@theaipanel` |
| Codex | `codex plugin marketplace add Ahmopasha/theaipanel`, sonra `codex plugin add theaipanel@theaipanel` | `codex plugin remove theaipanel@theaipanel` |
| Antigravity | Claude Code eklentisi kuruluysa `agy plugin import claude`; değilse depoyu indirip `agy plugin install <depo>/plugin` | `agy plugin uninstall theaipanel` |
| Kimi masaüstü | Kimi'ye "github.com/Ahmopasha/theaipanel deposunu eklentiye çevirip kişisel pazarıma kaydet" deyin, sonra **Plugins → Personal** sekmesinde ＋ | Plugins sayfasından |
| Kimi Code (komut satırı) | eklenti sistemi yok: `theaipanel integrate --tools kimi` | elle (`~/.kimi-code/mcp.json` girdisi) |

Codex'te zaman aşımı eklentiyle de 900 saniyedir. Kimi masaüstünde panelin soru penceresi (elicitation) denenmedi;
karar adımlarını gerekirse `theaipanel ui`'den verin.

**Eklenti ile `integrate`'i birlikte kullanmayın:** aynı araçta ikisi birden kuruluysa beceri ve MCP sunucusu iki kez
görünür. Eklentiye geçerken `integrate` kopyasını kaldırın:

| Araç | `integrate` kopyası |
|---|---|
| Claude Code | `claude mcp remove --scope user theaipanel` ve `~/.claude/skills/theaipanel` klasörü |
| Codex | `codex mcp remove theaipanel` ve `~/.agents/skills/theaipanel` klasörü (Kimi Code da bu klasörü okur) |
| Antigravity | `agy mcp remove theaipanel` ve `~/.gemini/config/skills/theaipanel` klasörü |

Klasörleri silmek yerine Çöp Sepeti'ne taşıyın.

## Karar neden sizde kalır?

MCP sunucusu (`theaipanel mcp`) ajana sekiz araç verir: durum, görev tanımı şablonu, yeni çalışma, çalışma ayrıntısı,
incelemeyi başlatma, karar adımı, devam ve bitirme. Metni sağlayıcılara gönderen, kullanım hakkı harcayan ya da karar kaydeden
araçlar (başlatma, karar, devam, bitirme) çalışmadan önce panel size aracın ekranında bir pencereyle sorar. Pencere
ajana araç olarak sunulmaz; aracın kendi ekranında size gösterilir. Karar adımında ajanın önerisi ön seçili gelir; kaydedilen, pencerede sizin seçtiğinizdir.
Reddederseniz hiçbir şey gönderilmez.

- Pencere, kaydedilecek her alanı (eylem, önem, not, yazar bilgisi, yer) kesmeden gösterir. Ajanın önerdiği kendi
  maddeleri yalnızca siz işaretlerseniz eklenir. Soru pencereye sığmayacak kadar uzunsa kesilmez, reddedilir.
- Onay gösterilen içeriğe bağlıdır: başlatmada metin ve görev tanımı, devamda kaydedilen kararlar, bitirmede son taslak
  pencere açılmadan okunur; siz yanıtlayana kadar değişmişse işlem yapılmaz.
- Karar adımındaki devam yalnızca o oturumda pencerede verdiğiniz kararlarla yapılır. Bir çalışma için aynı anda tek pencere
  açılır. Otomatik karar moduyla başlatılmış bir çalışmaya ajandan devam edilmez.

Sınır: pencere yanıtını ajan aracı iletir; panel yanıtın gerçekten sizden geldiğini ayrıca doğrulayamaz. Kabuk
erişimi olan bir ajan `theaipanel` komutlarını da çalıştırabilir; beceri dosyası bunu yasaklar, ama bu bir yalıtım
değildir. Aynı nedenle, panelin kendi `works_dir` klasörüne kabukla bağlantı (symlink) koyan bir ajana karşı da koruma
yoktur. En sıkı denetim için karar adımlarını kendiniz `theaipanel ui` üzerinden yapın.

Araç kullanıcıya soru soramıyorsa (bugün Kimi Code) bu dört araç çalışmaz ve ajan sizi `theaipanel ui`'ye ya da komut
satırına yönlendirir. Çalışma açmak, durumu okumak ve özetlemek yine ajandan yapılabilir.

MCP üzerinden başlayan çalışmada karar modu yapılandırmada `auto` olsa bile "Siz karar verirsiniz" olur.

## Çalışma klasörü kuralı

- Taslak yalnızca ajanın çalıştığı proje klasörünün içinden okunur; dışındaki bir yol reddedilir.
- Çalışmalar panelin kendi `works_dir` klasöründe durur; MCP sunucusu başka dosyaya dokunmaz.
- Hakem, editör ve düzeltici çağrıları her zamanki yalıtımla çalışır ([yalitim.md](yalitim.md)).

## Notlar

- **Masaüstü uygulamaları:** Dock'tan açılan uygulamalar kabuk başlangıç dosyalarını okumaz; bu yüzden `claude` gibi
  CLI'lar bulunamayabilir, EVREN anahtarı görünmeyebilir. `theaipanel mcp` açılışta giriş kabuğunuzu bir kez çalıştırıp
  yalnızca PATH'i ve adı EVREN ile başlayan değişkenleri alır (kapatmak için `THEAIPANEL_KABUK_ORTAMI=0`).
- **Pencere açılmazsa:** Antigravity masaüstü uygulaması (2026-12-06) soruyu göstermeden anında reddetti. Panel böyle
  anında bir reddi "pencere gösterilmedi" diye bildirir; bu durumda karar adımlarını `theaipanel ui` üzerinden yapın.
  Sunucu her bağlantıda istemcinin adını, bildirdiği yetenekleri ve soruların sonucunu (metin olmadan)
  `works_dir/.mcp-gunluk.log` dosyasına yazar; sorun bildirirken bu dosya yardımcı olur.
- **Çalışma klasörü:** Ajanı panelin kendi kaynak kodunun bulunduğu klasörde değil, metninizin durduğu ayrı bir
  klasörde açın. Ajan proje klasöründeki dosyaları görür ve oradaki bir `theaipanel` kopyasını kullanmaya kalkabilir.

- İşler (inceleme, devam) arka planda yürür; ajan `panel_work` ile ilerlemeyi okur. Ajan oturumu kapanırsa açık pencereler
  reddedilmiş sayılır; süren iş yarıda kesilmez, bitip sonucunu yazar ve sunucu ondan sonra kapanır.
- Beceri dosyası MCP olmadan da çalışır: ajan aynı adımları `theaipanel` komutlarıyla yürütür ve kurallar aynıdır.
- `entegre` yalnızca beceri dosyası ve MCP kaydı yazar; anahtar ya da kimlik bilgisi yazmaz. Var olan kayıt `--force`
  olmadan değiştirilmez. Değiştirdiği her yapılandırma dosyasının (ve `--force` ile üzerine yazılan beceri dosyasının)
  önce `*.theaipanel-<tarih>.bak` adlı bir yedeğini alır; `--force` ile yenilenen kayıt eklenemezse eski yapılandırma
  yedekten geri yüklenir. Sembolik bağlantı olan yapılandırma dosyalarına dokunmaz.
