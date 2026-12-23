# Paneli kullandığınız uygulamaya eklemek

Bu sayfa "The AI Panel'i Claude'da, ChatGPT'de, Gemini'de ya da Kimi'de nasıl kullanırım?" sorusunun kısa yanıtıdır.
Kendi uygulamanızın başlığına gidin; her başlık baştan sona tek başına okunur.

| Kullandığınız uygulama | Bölüm |
|---|---|
| Claude masaüstü uygulaması, Claude Code | [Claude](#claude) |
| ChatGPT masaüstü uygulaması (ChatGPT ve Codex görünümleri), Codex | [ChatGPT (Codex)](#chatgpt-codex) |
| Gemini masaüstü uygulaması (Antigravity bölümü), Antigravity | [Gemini (Antigravity)](#gemini-antigravity) |
| Kimi Code masaüstü uygulaması, terminaldeki `kimi` | [Kimi Code](#kimi-code) |
| Kimi uygulaması (Work ve Chat sekmeli) | [Kimi](#kimi) |
| VS Code | [VS Code](#vs-code) |

Ayrıntılar, kaldırma ve güncelleme adımları ile hangi adımın gerçek uygulamada denendiği:
[ajanlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md).

## Önce: paneli bilgisayarınıza kurun

Bu adım her uygulama için ortaktır ve bir kez yapılır. Uygulamaya eklediğiniz şey panelin kendisi değildir; uygulamanın
paneli nasıl çağıracağını anlatan küçük bir pakettir. Panel bilgisayarınızda kurulu değilse eklenti çalışmaz.

1. Terminal uygulamasını açın (macOS'ta Spotlight'a "Terminal" yazın).
2. Şunu yazıp Enter'a basın:

   ```bash
   pipx install theaipanel
   ```

   `pipx` yoksa macOS'ta önce `brew install pipx`, sonra `pipx ensurepath` çalıştırın ve Terminal'i yeniden açın.
3. Panelin hangi modelleri kullanacağını bir kez seçin:

   ```bash
   theaipanel setup
   ```

Kardeş araç **TheAIWorkers**'ı da kullanacaksanız aynı yerde `pipx install theaiworkers` çalıştırın. Aşağıdaki her
bölümde TheAIWorkers'ın adımı ayrıca yazılıdır; iki araç birbirinden bağımsız eklenir.

## İki yol var, bir araçta yalnızca birini kullanın

| Aracı nereden kullanıyorsunuz? | Yol | Araçta nerede görünür |
|---|---|---|
| Masaüstü uygulamasından | **Eklenti (plugin)** | Uygulamanın Plugins sayfasında |
| Terminalden | **`theaipanel integrate`** | Skills ve MCP sunucuları listelerinde; Plugins sayfasında görünmez |

İkisini aynı araca birden kurarsanız panel orada iki kez görünür. `integrate` bunu kendisi önler: araçta panel zaten
eklenti olarak kuruluysa o aracı atlar ve nedenini yazar.

## Claude

**Claude masaüstü uygulamasından (terminal gerekmez).** Eklenti Claude hesabınıza kaydedilir.

1. Uygulamada **Plugins** sayfasını açın. Kenar çubuğunda **Customize** görünüyorsa Plugins onun altındadır.
2. **Add** düğmesine, sonra **Add marketplace**'e basın.
3. Açılan kutuya `Ahmopasha/theaipanel` yazın ve onaylayın.
4. "From your marketplaces" başlığı altında **The AI Panel** çıkar. Yanındaki **+** işaretine basın.
5. TheAIWorkers'ı da istiyorsanız aynı başlık altındaki **TheAIWorkers**'ın **+** işaretine basın.

Kurulduğunu şöyle anlarsınız: **Your plugins** listesinde "Theaipanel, Connector & skill" satırı görünür. Code
sekmesinde mesaj kutusuna `/` yazınca `theaipanel:theaipanel` çıkar.

- Paneli **Code** sekmesinden ya da **Cowork**'ten kullanın. Claude'un belgesine göre bilgisayarınızda çalışan bir
  bağlayıcı (panelin MCP sunucusu böyledir) olağan sohbette çalışmaz.
- Terminaldeki Claude Code bu eklentiyi, aynı hesapla giriş yaptığınız bir sonraki açılışında kendisi indirir. Ayrıca
  bir şey kurmanız gerekmez.
- Kaldırmak için Plugins sayfasında eklentiyi açın, menüsünden **Remove**'u seçin.

**Yalnızca terminalde Claude Code kullanıyorsanız.** Eklenti yerine şunu çalıştırın:

```bash
theaipanel integrate --tools claude
```

Claude Code'da `/theaipanel` yazarak çağırırsınız. TheAIWorkers için: `theaiworkers integrate --tools claude`.

Görülen (2026-12-24): yukarıdaki adımlarla iki eklenti de Claude ve Code sekmelerinin Plugins sayfasında kurulu
göründü; terminaldeki Claude Code ikisini de kendisi indirdi (Claude masaüstü 19.56994.1, Claude Code 2.1.357).
Remove adımı Claude'un belgesindendir.

## ChatGPT (Codex)

Panel, ChatGPT masaüstü uygulamasının **Codex** bölümünde çalışır.

1. Terminalde şu iki satırı çalıştırın:

   ```bash
   codex plugin marketplace add Ahmopasha/theaipanel
   codex plugin add theaipanel@ahmopasha
   ```

2. TheAIWorkers'ı da istiyorsanız: `codex plugin add theaiworkers@ahmopasha`
3. Uygulamada Codex bölümünün **Plugins** sayfasını açın. **Ahmopasha** başlığı altında **The AI Panel** ve
   **TheAIWorkers** görünür.

**Terminal açmadan (uygulamanın menüsünde gördük, formu gönderip denemedik).** Plugins sayfasında **Add** →
**Add a marketplace**'e basın. Açılan "Add plugin marketplace" penceresinde **Source** alanına `Ahmopasha/theaipanel`
yazın; **Git ref** ve **Sparse paths** alanlarını boş bırakın (aynı işi yapan terminal komutunda bu ikisi isteğe
bağlıdır) ve **Add marketplace**'e basın. Sonra **Ahmopasha** başlığı altındaki eklentinin **+** işaretine basın.
Bu yol çalışmazsa yukarıdaki iki terminal satırı denenmiş yoldur.

**Yalnızca terminalde Codex kullanıyorsanız:** `theaipanel integrate --tools codex` (TheAIWorkers için
`theaiworkers integrate --tools codex`).

Kaldırmak için: `codex plugin remove theaipanel@ahmopasha`.

Görülen (2026-12-24): terminal satırlarıyla kurulan iki eklenti uygulamanın Plugins sayfasında Ahmopasha başlığı
altında kurulu göründü (Codex 0.180.0). Add menüsü ve pazar ekleme penceresi de görüldü; pencere gönderilmedi.

## Gemini (Antigravity)

Panel, Gemini masaüstü uygulamasının **Antigravity** bölümünde çalışır. O bölüme, Gemini uygulamasının sağ üst
köşesindeki **Antigravity** yazısına basarak geçersiniz.

1. Terminalde şunu çalıştırın (bilgisayarınızda `git` kurulu olmalıdır):

   ```bash
   agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin
   ```

2. TheAIWorkers'ı da istiyorsanız:

   ```bash
   agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin-workers
   ```

3. Gemini uygulamasında **Antigravity** → **Plugins** → **Installed** sekmesini açın. `theaipanel` (ve kurduysanız
   `theaiworkers`) orada görünür.

- Terminal `agy` komutunu bulamazsa aynı komut Gemini uygulamasının içinde de vardır. macOS'ta `agy` yerine
  `/Applications/Gemini.app/Contents/Helpers/agy` yazın.
- Antigravity'de kendi pazarınızı eklemenin bir yolu yoktur: Marketplace sekmesi yalnızca Google'ın ve iş
  ortaklarının eklentilerini gösterir. Bu yüzden her eklenti yukarıdaki gibi tek tek kurulur.
- Eklenti kurulunca beceri ve MCP sunucusu eklentinin içinde sayılır; **Skills & Rules** ve **MCP Servers**
  başlıklarında ayrıca listelenmez.
- **Bilinen sınır:** Antigravity masaüstü bugün panelin karar pencerelerini göstermiyor
  ([#2191](https://github.com/google-antigravity/antigravity-cli/issues/2191)). İncelemeyi başlatmak ve kararları
  vermek için terminalde `theaipanel ui` yazın; açılan sayfadan devam edersiniz.
- Kaldırmak için terminalde `agy plugin uninstall theaipanel`. Antigravity'nin belgesine göre aynı işlem uygulamada
  eklentinin **⋮** menüsündeki **Uninstall** ile de yapılır; menüyü kendimiz açıp bakmadık.

**Yalnızca terminalde `agy` kullanıyorsanız:** `theaipanel integrate --tools agy` (TheAIWorkers için
`theaiworkers integrate --tools agy`).

Görülen (2026-12-24): kurulum komutu `agy` 1.6.3 ve Gemini uygulamasının içindeki `agy` 1.5.31 ile ayrı bir deneme
klasöründe çalıştı. Gerçek uygulamada iki eklenti Installed sekmesinde göründü; o kurulum indirilen bir klasörden
yapılmıştı.

## Kimi Code

Kimi Code masaüstü uygulaması ile terminaldeki `kimi` aynı ayarları paylaşır. En kısa yol:

```bash
theaipanel integrate --tools kimi
```

Sonra Kimi Code'da mesaj kutusuna `/` yazın; `theaipanel` **Skills** başlığı altında çıkar. TheAIWorkers için:
`theaiworkers integrate --tools kimi`.

- Bu yolla kurulan panel **Settings → Plugins** sayfasında görünmez; `integrate` eklenti kurmaz, bu beklenen durumdur.
- Uygulamada MCP sunucularını listeleyen bir sayfa yoktur. Sunucu kayıtlıdır ve bir sohbette kullanılır; görmek
  isterseniz terminalde `kimi` açıp `/mcp` yazın.
- Kimi Code panelin karar pencerelerini göstermez. Karar adımında panel o çalışmanın sayfasını tarayıcınızda açar;
  kararları orada verirsiniz.

**Plugins sayfasında bir eklenti olarak görmek isterseniz** `integrate` yerine şunu yapın: **Settings → Plugins**
sayfasında **Install custom plugin** düğmesine basın, aşağıdaki adresi yapıştırın, Kimi "üçüncü taraf eklenti"
uyarısı gösterirse **Trust and install**'ı seçin. Eklenti **My plugins** sekmesinde **Custom** başlığı altında görünür.

```text
https://github.com/Ahmopasha/theaipanel/tree/main/plugin
```

TheAIWorkers'ın adresi aynıdır, sonu `plugin-workers` ile biter. Aynı kurulum terminaldeki `kimi` içinde
`/plugins install <adres>` yazılarak da yapılır. İki yoldan yalnızca birini kullanın: önce `integrate` ile
kurduysanız `theaipanel uninstall --tools kimi` ile kaldırın. Kurulumdan sonra yeni bir oturum açın ya da açık
oturumda `/reload` yazın; açık oturum eski listeyi göstermeyi sürdürür.

Görülen (Kimi Code masaüstü 1.8.0): `integrate` kurulumunun görünümü (2026-12-23); iki eklentinin **Install custom
plugin** ile bu adreslerden kurulup My plugins → Custom altında görünmesi (2026-12-24). Eklentinin becerisinin `/`
listesinde nasıl göründüğünü henüz görmedik; uygulamanın kodundaki etiket "Plugin"dir.

## Kimi

Bu bölüm, **Work** ve **Chat** sekmeli Kimi uygulaması içindir. Kimi Code'dan ayrı bir programdır ve onunla hiçbir
ayarı paylaşmaz; `integrate` ona ulaşmaz, panel buraya yalnızca eklenti olarak kurulur.

1. Kimi'de **Work** sekmesinde yeni bir sohbet açıp şunu yazın: "github.com/Ahmopasha/theaipanel deposundaki plugin
   klasörünü eklentiye çevirip kişisel pazarıma kaydet". TheAIWorkers'ı da istiyorsanız cümleyi "plugin ve
   plugin-workers klasörlerini iki ayrı eklentiye çevirip" diye yazın.
2. İşlem bitince **Plugins → Personal** sekmesini açın ve eklentinin yanındaki **+** işaretine basın.
3. Yeni bir sohbette mesaj kutusuna `/the` yazın. **Plugins** başlığı altında The AI Panel (ve TheAIWorkers),
   **Added skills** başlığı altında `theaipanel:theaipanel` (ve `theaiworkers:theaiworkers`) çıkar.

- Paneli **Work** sekmesinden kullanın. **Chat** sekmesinin Plugins sayfasında bu eklentiler görünmez. Kimi'nin
  [belgesine](https://www.kimi.com/en/help/plugins-and-skills/overview) göre eklenti tanımının tamamını Kimi Work ve
  Kimi Code uygular; sohbet tarafı eklentilerin yalnızca MCP ve beceri parçalarını destekler. Bilgisayarınızda
  çalışan bir MCP sunucusunun (panelinki böyledir) sohbette çalışıp çalışmadığını belge söylemiyor; bilmiyoruz.
- Kimi karar pencerelerini göstermez; karar adımında panel sayfayı tarayıcınızda açar.
- Kaldırmak için Plugins sayfasını kullanın.

Görülen (2026-12-24, Kimi 3.2.35): yukarıdaki cümleyle iki eklenti Work sekmesinde kuruldu ve `/the` listesinde
anlatıldığı gibi göründü; Chat sekmesinin Plugins sayfasında görünmediler.

Bilgisayarınızda hangisinin kurulu olduğundan emin değilseniz: Uygulamalar klasöründe adı **Kimi Code** olan uygulama
Kimi Code'dur, adı yalnızca **Kimi** olan bu bölümdeki uygulamadır.

## VS Code

VS Code'da iki ayrı yol vardır:

- **Sohbetsiz, yan panelden:** The AI Panel'in VS Code eklentisini Marketplace'ten ya da Open VSX'ten kurun.
- **Copilot sohbetinden (VS Code 1.151 ve sonrası):** kullanıcı ayarlarına
  `"chat.plugins.marketplaces": ["Ahmopasha/theaipanel"]` ekleyin, sonra sohbetin eklenti listesinden `theaipanel`
  (isterseniz `theaiworkers`) kurun.

Adım adım anlatım: [kılavuzun VS Code bölümü](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#vs-code).

## Çalıştığını nasıl anlarım?

Uygulamada yeni bir sohbet açın ve örneğin şunu yazın: "theaipanel ile şu metni incelet", ardından metni ya da
dosyanın yolunu verin. Uygulama panelin araçlarını çağırır; karar adımında durur ve kararı size bırakır.

Panel bir araçta iki kez görünüyorsa iki yol birden kurulmuştur. Ne yapılacağı:
[ajanlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md#terminalden-mi-masaüstü-uygulamasından-mı).

## Güncelleme

```bash
theaipanel update
```

Bu komut paneli, `integrate` kopyalarını ve Claude Code, Codex, Antigravity eklentilerini günceller; önce ne
yapacağını gösterir ve bir kez sorar. Yenileyemediği kurulumlar için ne yapmanız gerektiğini yazar: Claude hesabınıza
eklediğiniz eklentiyi Claude kendisi günceller, Kimi'de ise güncelleme uygulamanın içinden yapılır.
