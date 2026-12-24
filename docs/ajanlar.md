# Paneli ajan araçlarından kullanmak

Panel dört ajan aracından kullanılabilir: Claude Code, Codex, Antigravity ve Kimi Code. Hiçbirine bağlı değildir;
komut satırı ve `theaipanel ui` her zaman aynen çalışır.

Yalnızca kendi uygulamanız için kısa, adım adım kurulum arıyorsanız: [uygulamalar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md) (Claude, ChatGPT, Gemini,
Kimi, VS Code). Bu sayfa ayrıntıları, kaldırma ve güncelleme adımlarını ve neyin denendiğini anlatır.

## Terminalden mi, masaüstü uygulamasından mı?

Paneli bir ajan aracına bağlamanın iki yolu vardır. Bir araçta **yalnızca birini** kurun; ikisi birden kuruluysa panel
o araçta iki kez görünür.

| | `theaipanel integrate` | Eklenti (plugin) |
|---|---|---|
| Kimin için | aracı terminalden kullananlar | aracın masaüstü uygulamasını kullananlar |
| Ne kurar | iki ayrı parça: bir beceri dosyası (Skill) ve MCP sunucusu kaydı | aynı iki parçayı tek pakette |
| Araçta nerede görünür | Skills (beceriler) ve MCP sunucuları listelerinde; **Plugins sayfasında görünmez** | Plugins (eklentiler) sayfasında |
| Nasıl kurulur | `theaipanel integrate` | aracın kendi eklenti komutuyla ya da Plugins sayfasından ([aşağıda](#eklenti-olarak-kurmak-masaüstü-uygulamaları-için)) |
| Nasıl güncellenir | `theaipanel update` | `theaipanel update` |
| Nasıl kaldırılır | `theaipanel uninstall` | aracın kendi komutuyla ya da Plugins sayfasından |

- **`integrate` eklenti kurmaz.** Kurduğu beceri ve MCP sunucusu bu yüzden aracın Plugins sayfasında çıkmaz; bu bir
  hata değildir. Komut bunu kurulumdan önce ve sonra kendisi de söyler.
- **İki yol da `theaipanel` programını ister.** Eklenti paneli kurmaz; önce `pipx install theaipanel`.
- **Ayrım kesin bir duvar değildir.** Masaüstü uygulamalarının çoğu terminaldeki araçla aynı ayar klasörünü okur.
  `integrate` ile kurduğunuz beceri ve MCP sunucusu o uygulamalarda da çalışır, yalnızca eklenti olarak listelenmez
  (ör. Antigravity masaüstünde beceri **Skills & Rules**, sunucu **MCP Servers** altında görünür; **Plugins** boş kalır).
  Tersine, eklenti terminalde de çalışır.
- **`integrate` çift kurulumu önler** (0.13.3'ten beri). Seçtiğiniz araçta panel zaten eklenti olarak kuruluysa o aracı
  atlar ve nedenini yazar; soru listesinde o aracın yanında `[eklenti olarak zaten kurulu]` yazar. Yine de kurmak
  isterseniz: `theaipanel integrate --tools <araç> --force`.

**Panel bir araçta iki kez görünüyorsa** iki yol birden kurulmuştur. Böyle görünür (Claude Code 2.1.357 ve
Codex 0.177.4'te görüldü):

| Araç | `integrate` kopyası | Eklenti kopyası |
|---|---|---|
| Claude Code | `/theaipanel`; `/plugin` → Installed listesinde tek başına `theaipanel` MCP satırı ve Skills altında `theaipanel` | `/theaipanel:theaipanel`; Installed listesinde `theaipanel` Plugin satırı ve altında MCP'si |
| Codex | `/mcp` listesinde `theaipanel`; masaüstünde Skills → Personal altında | `/plugins` listesinde ve masaüstünde Plugins → Ahmopasha altında The AI Panel |

Codex'te ikisi birden kuruluyken Skills listesinde iki satır çıkar: `theaipanel` ve `theaipanel (theaipanel)`.
Kimi Code'da `integrate` kopyası `/skill:theaipanel`, eklentinin becerisi `/skill:theaipanel:theaipanel` adını alır
(ikincisi Kimi'nin belgesindeki adlandırma kuralından; birlikte görmedik).

Birini kaldırın: `integrate` kopyası için `theaipanel uninstall --tools claude,codex`; eklenti için aşağıdaki tablodaki
kaldırma komutu. Claude Code'da üçüncü bir kopya da olabilir: Claude masaüstünden hesabınıza eklediğiniz eklenti
([aşağıda](#eklenti-olarak-kurmak-masaüstü-uygulamaları-için)).

## `integrate` ile kurmak (terminalden kullananlar için)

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
| Codex | `~/.codex/skills/theaipanel/SKILL.md` (`$CODEX_HOME/skills`) | `codex mcp add` + `tool_timeout_sec = 900` | var |
| Antigravity | `~/.gemini/config/skills/theaipanel/SKILL.md` | `agy mcp add` | komut satırı bildiriyor; masaüstü uygulaması pencereyi göstermeden geri çeviriyor (Antigravity hatası #2191); tarayıcı açılmaz |
| Kimi Code | `~/.kimi-code/skills/theaipanel/SKILL.md` (`$KIMI_CODE_HOME/skills`) | `~/.kimi-code/mcp.json` | yok (Kimi masaüstü de): karar sayfası tarayıcıda açılır |
| VS Code (1.151+) | yazılmaz (beceri eklentiyle gelir) | `$COPILOT_HOME/mcp-config.json` (`mcpServers`) | var: tek seçimli kart («Vazgeç» / eylemin adı); gösterilemezse adım durur, tarayıcı açılmaz |

Beceri dosyası, ajan aracına paneli nasıl çalıştıracağını anlatan bir kullanım kılavuzudur; paneldeki hakem modeller
onu okumaz (onlar talimatlarını panelden, model ve düşünme düzeylerini ayarlardan alır). Dört araçta içerik aynıdır ve
tek kaynaktan gelir (paketteki `veri/beceri/SKILL.md`); `integrate` onu değiştirmeden her aracın okuduğu klasöre
kopyalar, araçlar yalnızca okur. Kopyalamanın nedeni araçların becerileri yalnızca kendi klasörlerinde aramasıdır;
bir oturum açılırken dosyanın adını ve açıklamasını, panel gerektiğinde de tamamını okurlar.

**Kural: her araç kendi klasörünü kullanır, hiçbir klasör iki araç arasında ortak değildir.** Birçok aracın birlikte
okuduğu `~/.agents/skills` klasörüne panel yazmaz; oradaki bir kopya o klasörü okuyan her araçta (kendi kopyası da
varsa iki kez) görünürdü. İki araç aynı klasörü gösterirse (ör. `CODEX_HOME` ile `KIMI_CODE_HOME` aynıysa) `integrate`
onlara beceri yazmaz ve nedenini söyler. 0.10.0'dan önceki sürümler Codex ve Kimi Code için `~/.agents/skills`
klasörüne ortak bir kopya yazıyordu; `integrate` bu kopyayı bulursa onu kullanan araçların kendi klasörlerine taşır ve
eskisini Çöp Sepeti'ne atar, `uninstall` de onu tanır.

Denenen sürümler (2026-12-09, `theaipanel verify`): Claude Code 2.1.339, Codex 0.174.0, Antigravity 1.5.26, Kimi Code 2.9.0. Konumlar araçların kendi
belgelerinden alındı; bir araç konumunu değiştirirse `--dry-run` çıktısıyla karşılaştırın.

## Eklenti olarak kurmak (masaüstü uygulamaları için)

Panel her araca bir **eklenti** (plugin) olarak da kurulabilir. Aracın masaüstü uygulamasını kullanıyor ve paneli
Plugins sayfasında görmek istiyorsanız yol budur. Eklenti, `integrate`'in yazdığı iki parçayı (beceri
dosyası ve MCP sunucusu) tek pakette getirir; aracın Plugins sayfasında görünür ve aracın kendi komutuyla güncellenir
ya da kaldırılır. Eklentiyi kurduğunuz araçta `theaipanel integrate` çalıştırmayın. Paket depodaki `plugin/` klasörüdür: beceri, MCP sunucusu (`theaipanel mcp`), simge ve her araç için
bir tanım dosyası (`.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`, Kimi Code için `kimi.plugin.json`). Eklenti paneli kurmaz;
`theaipanel` komutunun kurulu ve PATH'te olmasını bekler (`pipx install theaipanel`).

Plugins sayfaları yalnızca eklentileri gösterir; `integrate` ile kurulan beceri ve MCP sunucusu orada çıkmaz.

**Kimi'nin iki ayrı masaüstü uygulaması var.** Bu belgede "Kimi masaüstü" dediğimiz, **Work ve Chat sekmeli Kimi
uygulamasıdır**: Kimi Code komut satırı aracından ayrı bir programdır, kendi klasörünü kullanır
(`~/Library/Application Support/kimi-desktop`) ve `~/.kimi-code/skills` ile `~/.kimi-code/mcp.json` dosyalarını
okumaz; `integrate` ona ulaşmaz, panel ona yalnızca eklenti olarak kurulur. Öteki uygulama **Kimi Code masaüstüdür**
(`kimi install-desktop` ile kurulur, `kimi app` ile açılır): Kimi'nin
[belgesine](https://www.kimi.com/code/docs/en/kimi-code-desktop/settings-and-extensions.html) göre becerileri ve MCP
sunucularını terminaldeki `kimi` ile aynı yerden (`~/.kimi-code`) okur; eklentileri de ortaktır. Ona
`theaipanel integrate --tools kimi` de yeter, eklenti de kurulabilir (aşağıdaki tablo); ikisinden birini seçin.

Kimi Code masaüstünde `integrate` kurulumu şöyle görünür (1.8.0 sürümünde, 2026-12-23): mesaj kutusuna `/` yazınca
`theaipanel` **Skills** başlığı altında çıkar. **Settings → Plugins** sayfasında çıkmaz; `integrate` eklenti kurmadığı
için bu beklenen durumdur. Panelin MCP sunucusu da arayüzde bir listede görünmez, çünkü bu uygulamada `mcp.json`
dosyasındaki sunucuları gösteren bir sayfa yoktur: ayar sekmeleri arasında MCP yoktur, `/` menüsünde de yalnızca
Commands ve Skills başlıkları vardır. Sunucu kayıtlıdır ve bir oturumda araçları çağrılınca kullanılır; terminalde
`kimi` içinde `/mcp` yazarak aynı kaydı görebilirsiniz. Sunucunun masaüstündeki bir oturumda bağlandığını ayrıca
görmedik; aynı kayıt terminaldeki Kimi Code 2.11.0'da bağlandı.

Hangisinin sizde kurulu olduğunu şöyle anlarsınız: Uygulamalar klasöründe adı **Kimi Code** olan uygulama Kimi Code
masaüstüdür ve terminalde `kimi app` yazınca açılır (kurulu değilse komut `Could not open Kimi Code desktop` yazar).
Adı yalnızca **Kimi** olan uygulama Work ve Chat sekmeli olandır (3.2.35 sürümünde baktık); `kimi app` onu açmaz. Bu
uygulama da içinde Kimi Code'un motorunu çalıştırır, ama kendi ayar klasörüyle; terminaldeki `kimi` ile hiçbir şeyi
paylaşmaz.

| Araç | Kurulum | Kaldırma |
|---|---|---|
| Claude Code | terminalde `claude plugin marketplace add Ahmopasha/theaipanel`, sonra `claude plugin install theaipanel@ahmopasha` (bir oturumun içinde aynı komutlar `/plugin ...` diye yazılır) | `claude plugin uninstall theaipanel@ahmopasha` (oturumda `/plugin uninstall ...`) |
| Claude masaüstü (terminalsiz; eklentiyi Claude hesabınıza ekler) | Uygulamada **Plugins** sayfası (kenar çubuğunda **Customize** görünüyorsa onun altında) → **Add** → **Add marketplace** → `Ahmopasha/theaipanel` yazın. The AI Panel "From your marketplaces" başlığı altında çıkar; yanındaki **+** işaretine basın. | Plugins sayfasında eklentiyi açın → menüsü → **Remove**. Pazarı da kaldırmak için **Add** → **Manage marketplaces** → **Remove** |
| Codex | `codex plugin marketplace add Ahmopasha/theaipanel`, sonra `codex plugin add theaipanel@ahmopasha` | `codex plugin remove theaipanel@ahmopasha` |
| Antigravity (Gemini masaüstü uygulamasının Antigravity bölümü) | terminalde `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` (git kurulu olmalı; TheAIWorkers için adresin sonu `plugin-workers`). `agy` PATH'te değilse macOS'ta Gemini uygulamasının içindeki `/Applications/Gemini.app/Contents/Helpers/agy` aynı işi görür. `agy plugin import claude` da çalışır, ama Claude Code'daki bütün eklentileri aktarır. | `agy plugin uninstall theaipanel` |
| Kimi masaüstü (Work ve Chat sekmeli) | Kimi'ye "github.com/Ahmopasha/theaipanel deposunu eklentiye çevirip kişisel pazarıma kaydet" deyin, sonra **Plugins → Personal** sekmesinde ＋ | Plugins sayfasından |
| Kimi Code (terminaldeki `kimi` ve `kimi app` masaüstü; ortak kurulum) | bir oturumda `/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin`, sonra `/reload` ya da yeni oturum. Masaüstünde aynı adres **Settings → Plugins → Install custom plugin** alanına da yapıştırılır. Kimi "üçüncü taraf eklenti" uyarısı gösterir; **Trust and install** seçilir. | `/plugins remove theaipanel` |
| VS Code | ayarlara `"chat.plugins.marketplaces": ["Ahmopasha/theaipanel"]`, sonra sohbetin eklenti listesinden `theaipanel` | sohbetin eklenti listesinden |

**Masaüstü uygulamasında nerede görünür, arayüzden ne yapılabilir?** Claude masaüstü dışında kurulum komutları
terminalde bir kez çalıştırılır; sonrası uygulamanın arayüzündedir. "Denendi" sütunu neyi kendi gözümüzle gördüğümüzü söyler.

| Uygulama | Eklenti kurulduktan sonra | Denendi mi |
|---|---|---|
| Claude masaüstü, eklenti uygulamadan eklendiyse (hesaba kurulur) | **Plugins** sayfasında hem Claude hem Code sekmesinde kurulu görünür. `/` yazınca beceri Code sekmesinde `theaipanel:theaipanel`, Claude (sohbet) sekmesinde `/theaipanel` adıyla çıkar. | Bir kullanıcı pazarı uygulamadan ekleyip eklentiyi **+** ile kurdu ve bunları gördü (2026-12-24, yukarıdaki tablodaki adımlar). Adımlar [Claude'un eklenti belgesinde](https://claude.com/docs/plugins/overview) de var. Sohbet sekmesinde panelin çalışıp çalışmadığını denemedik (aşağıdaki nota bakın). |
| Claude masaüstü (Code sekmesi), eklenti terminalden kurulduysa | Terminalde kullanıcı düzeyinde kurulan eklenti uygulamanın Code sekmesinde de yüklenir (aynı ayar dosyaları). Eklenti listesi: mesaj kutusunun yanındaki **+** düğmesi → **Add plugins** ya da **Plugins → Manage plugins**. | Uygulamanın başlattığı bir oturumda eklentinin de `integrate` kopyasının da yüklendiği görüldü (2026-12-23). + menüsündeki adımlar [Claude Code belgesinden](https://code.claude.com/docs/en/discover-plugins). |
| Codex masaüstü (ChatGPT uygulamasının Codex bölümü) | **Plugins** sayfasında **Ahmopasha** başlığı altında The AI Panel ve TheAIWorkers çıkar; eklentiyi açıp **+** ile kurarsınız. | Terminalde eklenen pazarın uygulamada göründüğü görüldü (Codex 0.177.4, 2026-12-23); iki eklenti de kurulu olarak, kendi simgemizle göründü (2026-12-24). + ile kurmak [OpenAI belgesinden](https://developers.openai.com/codex/plugins). Pazarı terminalsiz eklemek için uygulamada **Plugins → Add → Add a marketplace** vardır (ChatGPT ve Codex görünümlerinde görüldü, 2026-12-24): açılan pencerede **Source** alanına `Ahmopasha/theaipanel` yazılır; **Git ref** ve **Sparse paths** boş bırakılır (`codex plugin marketplace add` komutundaki `--ref` ve `--sparse` gibi isteğe bağlıdır). Pencereyi gönderip denemedik, çünkü pazar bu bilgisayarda zaten ekliydi. |
| Antigravity masaüstü (Gemini uygulamasında sağ üstteki **Antigravity**) | **Plugins → Installed** altında görünür. Eklenti kuruluyken beceri ve MCP sunucusu eklentinin içinde sayılır; **Skills & Rules** ve **MCP Servers** başlıklarında ayrıca listelenmez. Kaldırmak için eklentinin ⋮ menüsünden **Uninstall**. Marketplace sekmesi yalnızca Google'ın ve iş ortaklarının pazarını gösterir; kendi pazarınızı ekleme yolu yoktur, depomuzdaki eklenti arayüzden kurulamaz. | Bir kullanıcı iki eklentiyi indirilmiş klasörden `agy plugin install` ile kurdu; ikisi de Installed sekmesinde kendi simgemizle göründü, MCP Servers sayacı 0 kaldı (2026-12-24). GitHub adresinden kurulum yalıtılmış bir ev klasöründe denendi: `agy` 1.6.3 ve Gemini uygulamasının içindeki `agy` 1.5.31 ikisini de kurdu (2026-12-24). ⋮ menüsü ve Marketplace bilgisi [Antigravity belgesinden](https://antigravity.google/docs/plugins); menüyü açıp bakmadık. |
| Kimi masaüstü (Work ve Chat sekmeli) | **Work** sekmesinde **Plugins → Personal**; güncelleme için aynı yerdeki Update düğmesi. Mesaj kutusunda `/the` yazınca eklentiler **Plugins**, becerileri (`theaipanel:theaipanel`, `theaiworkers:theaiworkers`) **Added skills** başlığı altında çıkar. **Chat** sekmesinin Plugins sayfasında görünmezler. | Bir kullanıcı iki eklentiyi sohbetten kurdurdu ("plugin ve plugin-workers klasörlerini iki ayrı eklentiye çevirip kişisel pazarıma kaydet") ve bunları gördü (Kimi 3.2.35, 2026-12-24). Chat tarafının yalnızca MCP ve becerileri desteklediği [Kimi belgesinden](https://www.kimi.com/en/help/plugins-and-skills/overview); yerel MCP sunucusunun sohbette çalışıp çalışmadığını belge söylemiyor. Güncelleme de görüldü (Kimi 3.2.35, theaipanel 0.13.5, 2026-12-24): `theaipanel update` kaynak klasörü yeniledikten sonra **Plugins → Personal** sekmesinde Update düğmesi çıktı ve basınca kurulu kopya 0.13.3'ten 0.13.5'e geçti. |
| Kimi Code masaüstü (`kimi app`) | **Settings → Plugins** altında. Eklentinin becerisi `/skill:theaipanel:theaipanel` adıyla çağrılır (`integrate` kopyası `/skill:theaipanel`). | Eklenti tanımı (`plugin/kimi.plugin.json`) terminaldeki Kimi Code ile, yalıtılmış bir ayar klasöründe denendi (2026-12-23): 2.9.0 ile yerel klasörden, 2.11.0 ile yukarıdaki GitHub adresinden kuruldu; ikisinde de tanım kabul edildi, beceri bulundu, MCP sunucusu bağlandı. Masaüstü uygulamasında (1.8.0) bir kullanıcı iki eklentiyi **Install custom plugin** ile GitHub adreslerinden kurdu; ikisi de **My plugins → Custom** altında, açık durumda ve genel bir fiş simgesiyle göründü (2026-12-24). Uygulama simgeyi yalnızca kendi pazarındaki kayıttan alır (uygulamanın kodundan okundu); adresle kurulan eklentiye simge verilemez. Eklentinin becerisinin `/` listesindeki görünümü henüz görülmedi. Kurulumdan önce açılmış oturum eski beceri listesini gösterir; yeni oturum ya da `/reload` gerekir. |

**Claude'da iki ayrı eklenti kaydı vardır: hesabınızdaki ve bu bilgisayardaki.** Aşağıdakiler
[Claude'un](https://claude.com/docs/plugins/overview) ve
[Claude Code'un](https://code.claude.com/docs/en/plugins/loading#synced-plugins) belgelerinden; kendi
gördüklerimizi ayrıca belirttik.

- Claude masaüstünün (ya da claude.ai'nin) Plugins sayfasından eklediğiniz eklenti **hesabınıza** kaydedilir. Sohbette,
  Cowork'te ve Claude Code'da yeniden kurmadan kullanılır. Terminaldeki Claude Code onu, aynı hesapla giriş yaptığınız
  bir sonraki oturumda kendisi indirir ve `theaipanel@synced` adıyla yükler (Claude Code 2.1.273 ve sonrası).
- Terminalde `claude plugin install` ile kurduğunuz eklenti **yalnızca o bilgisayarda** kalır; hesabınıza eklenmez.
- İkisini birden yaparsanız panel Claude Code'da iki eklenti olarak görünür. Birini seçin: hesabınızdakini Plugins
  sayfasından, bilgisayardakini `claude plugin uninstall theaipanel@ahmopasha` ile kaldırırsınız.
- **`integrate`, `update` ve `uninstall` hesabınızdaki eklentiyi tanır** (0.13.4 ve sonrası). `integrate` Claude
  Code'u atlar ve nedenini yazar (`theaipanel@synced`); `update` bu kopya eskiyse ne yapacağınızı söyler; `uninstall`
  nereden kaldıracağınızı yazar. Üçü de yalnızca okur: Claude Code'un indirdiği kopyaya
  (`~/.claude/plugins/synced/`) ve o yoksa Claude masaüstünün kendi kopyasına bakar. Eklentiyi bu bilgisayarda
  `claude plugin disable theaipanel@synced` ile kapattıysanız kurulu sayılmaz. Bu klasör düzeni belgelenmiş değildir;
  Claude Code 2.1.357 ve Claude masaüstü 19.56994.1 ile gördüğümüz düzendir, Claude değiştirirse `integrate` eklentiyi
  göremeyebilir. 0.13.3 ve öncesi bu eklentiyi tanımaz: o sürümlerde Claude Code için `integrate` çalıştırırsanız panel
  iki kez görünür ve `theaipanel uninstall --tools claude` ile geri alınır.
- **Simge.** Claude uygulaması eklentilerimizi bugün genel bir fiş simgesiyle gösterir; Codex ve Antigravity kendi
  simgemizi gösterir. Claude Code'un belgesindeki `icon` alanı yalnızca Anthropic'in eklenti dizinindeki liste içindir
  ve Claude Code onu yüklerken yok sayar; kendi pazarından eklenen bir eklentiye uygulamada simge vermenin belgelenmiş
  bir yolu yoktur. Alanı yine de eklenti tanımına koyduk (0.13.4).
- Hesabınızdaki eklenti kaynağından kendiliğinden güncellenir; beklemeden almak için Plugins sayfasında
  pazarın **Check for updates** seçeneği. `theaipanel update` bu kopyayı yenileyemez.
- Panelin MCP sunucusu bilgisayarınızda çalışan bir programdır. Claude'un belgesine göre böyle bir bağlayıcı Claude
  Code'da ve masaüstü uygulamasında bilgisayarınızda çalışan Cowork oturumlarında çalışır, **olağan sohbette çalışmaz**.
  Paneli Code sekmesinden ya da Cowork'ten kullanın.
- Bu yol eklentiyi terminalsiz kurar, ama `theaipanel` programının kendisi yine kurulu olmalıdır
  (`pipx install theaipanel`).

**Güncelleme:** `theaipanel update` Claude Code, Codex ve Antigravity eklentilerini kendisi yeniler (önce gösterir, bir kez sorar). Claude Code'da pazar yerini yenileyip eklentiyi günceller; Codex'te `codex plugin marketplace upgrade` kurulu eklentiyi de yeniler; Antigravity'de eklentiyi Claude Code'un ya da Codex'in yenilenen kopyasından `agy plugin install <klasör>` ile yeniden kurar (var olanın yerine geçer). `agy plugin import claude` kullanmaz, çünkü o komut Claude Code'daki bütün eklentileri Antigravity'ye aktarır. Antigravity eklentisini kurduysanız ve Claude Code'da da Codex'te de eklenti yoksa, komut bunu söyler; `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` ile yeniden kurun (var olanın yerine geçer). Kimi masaüstünde eklentiyi güncelleyen bir komut yoktur: Plugins sayfasındaki Update düğmesi eklentiyi, Kimi'ye kaydedildiği kaynak klasörden yeniden kopyalar ve o klasördeki sürüm kurulu olandan farklıysa görünür. `theaipanel update` bu kaynak klasördeki beceri dosyasını ve sürüm numarasını yeniler (yalnızca bu iki dosya; Kimi'nin kurulu kopyasına dokunmaz), size **Plugins → Personal** sekmesinde Update'e basmak kalır. Yukarıdaki cümleyi Kimi'ye yalnızca ilk kurulumda söylersiniz; kaynak klasörü silerseniz ya da eklentiyi pazardan kaldırırsanız bir kez daha. Kimi'de eskiyen yalnızca beceri metnidir; eklenti kurulu `theaipanel` komutunu çağırdığından program günceldir. Kimi Code eklentisini (terminaldeki `kimi` ve `kimi app`) `update` yenileyemez, çünkü Kimi Code'da bunu yapan bir komut yoktur; eklenti eskiyse `update` yeniden kurma komutunu yazar (`/plugins install <aynı adres>`). Denenen sürümler (2026-12-22): Claude Code 2.1.355, Codex 0.177.4, Antigravity 1.6.2.

Depo bir eklenti pazarıdır; pazarın adı `ahmopasha` (ileride başka araçlar da aynı pazara eklenecek). Pazarı eski adıyla eklediyseniz Claude Code'da `theaipanel@theaipanel` çalışmaya devam eder ve kaldırma komutunda bu adı kullanırsınız. Codex'te eski kayıt "kurulu değil" görünür: `codex plugin remove theaipanel@theaipanel`, `codex plugin marketplace upgrade`, sonra `codex plugin add theaipanel@ahmopasha`. `theaipanel uninstall` kurulu eklentinin adını kendisi bulur.

Masaüstü uygulamaları kabuğun PATH'ini almadığından eklenti `theaipanel` komutunu önce `~/.local/bin` (pipx), `/opt/homebrew/bin` ve `/usr/local/bin` klasörlerinde, sonra PATH'te arar. Codex'te zaman aşımı eklentiyle de 900 saniyedir. Kimi masaüstü panelin soru penceresini (elicitation) göstermez;
karar sayfası tarayıcıda açılır (aşağıya bakın).

**Eklenti ile `integrate`'i birlikte kullanmayın:** aynı araçta ikisi birden kuruluysa beceri ve MCP sunucusu iki kez
görünür. `integrate` eklentisi kurulu aracı kendiliğinden atlar; ama eklentiyi sonradan kurarsanız eski `integrate`
kopyası yerinde kalır. Eklentiye geçerken `integrate` kopyasını kaldırın:

| Araç | `integrate` kopyası |
|---|---|
| Claude Code | `claude mcp remove --scope user theaipanel` ve `~/.claude/skills/theaipanel` klasörü |
| Codex | `codex mcp remove theaipanel` ve `~/.codex/skills/theaipanel` klasörü (eski sürümlerden kalan `~/.agents/skills/theaipanel` de) |
| Antigravity | `agy mcp remove theaipanel` ve `~/.gemini/config/skills/theaipanel` klasörü |
| VS Code | `theaipanel uninstall --tools vscode` (`mcp-config.json` içindeki `theaipanel` girdisi). VS Code'daki çift kaydı `theaipanel doctor` gösterir. |

Bunu tek komutla `theaipanel uninstall` yapar: `integrate`'in kurduğu beceri klasörlerini ve MCP kayıtlarını bulur,
araç araç listeler, hangilerinden kaldırılacağını ve onayınızı sorar (eski sürümlerden kalan Codex ile Kimi Code'un
ortak klasörü ikisi de seçilince kaldırılır); klasörleri Çöp Sepeti'ne taşır, kayıtları aracın kendi komutuyla siler (Kimi Code'da
`mcp.json` girdisini), değiştirdiği ayar dosyalarının önce yedeğini alır. Eklentilere dokunmaz.

```bash
theaipanel uninstall --dry-run      # neyin kaldırılacağını gösterir, hiçbir şeyi değiştirmez
theaipanel uninstall                # integrate kurulumu: araç araç listeler, hangilerinden kaldırılacağını sorar
theaipanel uninstall --tools codex  # yalnızca Codex'ten (sormadan seçer; onay yine sorulur, --yes ile sorulmaz)
theaipanel uninstall --data         # yalnızca çalışmalar klasöründeki panel çalışmaları (ayrıca sorar)
theaipanel uninstall --models       # yalnızca panelin indirdiği yerel modeller (ayrıca sorar)
theaipanel uninstall --self         # panelin kendisi: integrate kurulumu, ayarlar, önbellek, program (adım adım sorar)
theaipanel uninstall --all          # hepsi: --models, --data ve --self birlikte (her bölüm ayrıca sorar)
```

`--data`, `--models` ve `--self` aynı komutta birlikte yazılabilir (ör. `theaipanel uninstall --data --models`); `--all`
üçünün kısa yoludur. Bölümler modeller, çalışmalar, panelin kendisi sırasıyla işlenir. `--data`, `--models`, `--self`
ve `--all` her zaman ayrıca sorar; `--yes` bu soruları atlatmaz. Süren bir çalışma varsa
hiçbir çalışma taşınmaz. Panel yalnızca kendi kurduğunu ya da oluşturduğunu kaldırır: çalışmalar klasöründeki başka
dosyalara, kendiniz kurduğunuz Ollama'ya ve başka yoldan indirdiğiniz modellere dokunmaz. `--self` programı yalnızca
pipx ile kurulduysa ve en son adımda kaldırır; eklentileri kaldırmaz, onların komutlarını sonda yazar.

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

Araç pencere desteği bildirmiyorsa (Kimi Code ve Kimi masaüstü) bu dört araç ajandan çalışmaz. Panel bunun yerine web arayüzünü kendisi başlatır ve o çalışmanın sayfasını
tarayıcınızda açar; ajan size bunu söyler. Başlatma, karar adımı ve son kabul orada sizin düğmelerinizle yapılır.
Sayfanın oturum anahtarı yalnızca tarayıcıya gider, ajana verilmez. Sayfa, ajan aracındaki oturum açık kaldıkça
çalışır; oradan başlattığınız tur, oturum kapansa da bitip sonucunu yazar. Tarayıcı açılamazsa ajan sizden
`theaipanel ui` çalıştırmanızı ister. Çalışma açmak, durumu okumak ve özetlemek yine ajandan yapılabilir.

Pencere desteği bildiren araçlarda (Claude Code, Codex, Antigravity) panel hiçbir zaman tarayıcı açmaz: eklenti
olarak kullandığınız programın dışına çıkılmaz. Ajan da web arayüzünü kendisi başlatmaz; web arayüzü yalnızca siz
terminalde `theaipanel ui` çalıştırdığınızda açılır.

MCP üzerinden başlayan çalışmada karar modu yapılandırmada `auto` olsa bile "Siz karar verirsiniz" olur.

## Çalışma klasörü kuralı

- Taslak yalnızca ajanın çalıştığı proje klasörünün içinden okunur; dışındaki bir yol reddedilir.
- Çalışmalar panelin kendi `works_dir` klasöründe durur; MCP sunucusu başka dosyaya dokunmaz.
- Hakem, editör ve düzeltici çağrıları her zamanki yalıtımla çalışır ([yalitim.md](yalitim.md)).

## Notlar

- **Masaüstü uygulamaları:** Dock'tan açılan uygulamalar kabuk başlangıç dosyalarını okumaz; bu yüzden `claude` gibi
  CLI'lar bulunamayabilir. `theaipanel mcp` açılışta giriş kabuğunuzu bir kez çalıştırıp
  yalnızca PATH'i alır (kapatmak için `THEAIPANEL_KABUK_ORTAMI=0`).
- **Pencere açılmazsa:** Antigravity masaüstü uygulaması (2026-12-06 ve 2026-12-09) soruyu göstermeden anında geri
  çevirdi. Panel 1,5 saniyeden kısa süren bir reddi ya da iptali "pencere gösterilmedi" sayar; ajan size
  bunu söyler ve durur. Bu Antigravity'nin bilinen bir hatasıdır
  ([#2191](https://github.com/google-antigravity/antigravity-cli/issues/2191)).
  Sunucu her bağlantıda istemcinin adını, bildirdiği yetenekleri ve soruların sonucunu (metin olmadan)
  `works_dir/.mcp-gunluk.log` dosyasına yazar; sorun bildirirken bu dosya yardımcı olur.
- **Çalışma klasörü:** Ajanı panelin kendi kaynak kodunun bulunduğu klasörde değil, metninizin durduğu ayrı bir
  klasörde açın. Ajan proje klasöründeki dosyaları görür ve oradaki bir `theaipanel` kopyasını kullanmaya kalkabilir.

- İşler (inceleme, devam) arka planda yürür; ajan `panel_work` ile ilerlemeyi okur. Ajan oturumu kapanırsa açık pencereler
  reddedilmiş sayılır; süren iş yarıda kesilmez, bitip sonucunu yazar ve sunucu ondan sonra kapanır.
- Beceri dosyası MCP olmadan da çalışır: ajan aynı adımları `theaipanel` komutlarıyla yürütür ve kurallar aynıdır.
- `integrate` yalnızca beceri dosyası ve MCP kaydı yazar; anahtar ya da kimlik bilgisi yazmaz. Var olan kayıt `--force`
  olmadan değiştirilmez. Değiştirdiği her yapılandırma dosyasının (ve `--force` ile üzerine yazılan beceri dosyasının)
  önce `*.theaipanel-<tarih>.bak` adlı bir yedeğini alır; `--force` ile yenilenen kayıt eklenemezse eski yapılandırma
  yedekten geri yüklenir. Sembolik bağlantı olan yapılandırma dosyalarına dokunmaz.
