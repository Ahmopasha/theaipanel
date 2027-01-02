# Kullanım kılavuzu

[README](https://github.com/Ahmopasha/theaipanel#readme) ilk bakış için kısa tutulur; ayrıntılar bu sayfadadır. İlk
kez deniyorsanız önce [hızlı başlangıca](hizli-baslangic.md) bakın.

**İçindekiler:** [Kurulum ve ilk deneme](#kurulum-ve-ilk-deneme) · [Web arayüzü](#web-arayüzü) ·
[Ajan araçlarından kullanmak](#ajan-araçlarından-kullanmak-beceri-skill-ve-mcp) · [VS Code](#vs-code) ·
[Yerel modeller (Ollama)](#yerel-modeller-ollama) · [Komutlar](#komutlar) · [Yapılandırma](#yapılandırma) ·
[Dil ve platformlar](#dil-ve-platformlar) · [Bilgisayarınızda kapladığı yer](#bilgisayarınızda-kapladığı-yer)

## Kurulum ve ilk deneme

En kısa yol (ayar, hesap ve abonelik gerekmez):

```bash
pipx install theaipanel
theaipanel demo                     # kısa bir örnek metni deneme aracıyla inceletir, karar adımını tarayıcıda açar
```

`theaipanel demo` genel ayarlarınıza dokunmaz: örnek çalışma kendi ayarlarında deneme aracını kullanır, gerçek model
çağrılmaz ve hiçbir yere veri gönderilmez. Tarayıcıyı açmasın isterseniz `--no-ui` ekleyin. Aynı örnek web
arayüzünde Çalışmalar sayfasındaki "Örnek çalışmayı dene" düğmesiyle de açılır.

Adımları tek tek görmek ya da cevap anahtarlı vitrin örneğini denemek için:

```bash
theaipanel init --fake              # abonelik gerektirmeyen demo yapılandırması
theaipanel new yedek --showcase        # hataları bilerek yerleştirilmiş örnek metin + cevap anahtarı
theaipanel review yedek --rubric genel      # kısa ad yeter; tam adı 2026-12-12_yedek gibidir
```

Sahte yapay zekâ aracı (`--fake`) yalnızca akışı gösterir: önceden yazılmış birkaç yapay bulgu üretir (iki hakem aynı
sorunda önemde ayrışır, biri taslakta olmayan bir cümleyi alıntılar ve panel bunu işaretler, editör bulguları
birleştirir). Karar adımında editörün önerisi kendiliğinden uygulanmaz: her maddeye kabul ya da ret dersiniz
(`decisions.yaml`'da, `theaipanel ui`'da ya da hepsi için `theaipanel continue yedek --accept-all`). Vitrindeki 7 hatanın kaçının bulunduğunu görmek
için aynı örneği gerçek CLI'larla çalıştırıp `tur-01/editor.md`'yi `cevap-anahtari.md` ile karşılaştırın.
Bu örnekte ve daha zor bir ikinci örnekte tek modelin ve panelin gerçek modellerle ne bulduğunu, panelin fark
yaratmadığı ve daha kötü olduğu yerlerle birlikte ölçtük:
[docs/tek-model-ve-panel.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/tek-model-ve-panel.md).

Gerçek CLI'larla: `theaipanel doctor` → `theaipanel setup --force` → `theaipanel preflight`.
Adım adım: [docs/hizli-baslangic.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/hizli-baslangic.md).

**Güncellemek:** `theaipanel update`. Pazar yerimizdeki her şeyi tek komutla günceller: pipx'teki `theaipanel` ve
`theaiworkers` (başka programlara dokunmaz; `pipx upgrade-all` kullanmaz), Claude Code, Codex ve Antigravity
eklentileri, `integrate` ile kopyalanmış beceri dosyaları. Eklentileri her aracın kendi komutuyla yeniler; Antigravity
eklentisini Claude Code'un ya da Codex'in yenilenen kopyasından yeniden kurar (`agy plugin install`; yalnızca bizim
eklentimize dokunur). Önce kurulu ve en yeni sürümleri, yapılacakları gösterir ve bir kez sorar; yalnızca görmek için
`--check`. Yeni sürümü PyPI'ın herkese açık sürüm bilgisinden okur (giden tek şey paket adıdır). Bitince açık ajan
oturumlarını yeniden açın. Kimi masaüstünde eklentiyi güncelleyen bir komut yoktur: `update`, Kimi'nin eklentiyi
kaydettiği kaynak klasörü yeniler, size Kimi'de **Plugins → Personal** sekmesinde Update'e basmak kalır. VS Code için
ne yapacağınızı sonunda yazar.

## Web arayüzü

```bash
theaipanel ui
```

Komut, tarayıcınızda yerel bir arayüz açar (açılmazsa terminalde yazan adresi tarayıcınıza yapıştırın). İnternette
bir site değildir: sunucu yalnızca bu bilgisayardan (`127.0.0.1`) erişilebilir ve her açılışta tek kullanımlık bir
anahtar üretir. Terminal penceresi açık kaldığı sürece çalışır; işiniz bitince terminalde Ctrl+C ile kapatın.
Tarayıcıda panelin bütün sekmelerini kapatırsanız arayüz birkaç dakika içinde kendiliğinden de kapanır; arka planda
süren bir iş (inceleme turu, model indirme) varsa o bitene kadar bekler.

![Web arayüzünde Çalışmalar sayfası: bir çalışma, durumu ve tur sayısı](https://raw.githubusercontent.com/Ahmopasha/theaipanel/v0.6.6/docs/img/web-calismalar.png)

Arayüzde bir çalışma baştan sona şöyle yürür:

| Adım | Ne olur |
|---|---|
| 1. **Yeni çalışma** | Metni yapıştırın ya da dosyadan yükleyin (.md, .txt, .tex ya da Word .docx), görev tanımını (amaç, okur, kalite çıtası) doldurun, ölçütü seçin. İkinci adımda yalnızca bu çalışmaya ait ayarları (hakemler, editör, düzeltici, tur sayısı) seçersiniz. Metin ilk kez gönderilmeden önce hangi sağlayıcılara gideceği gösterilir ve onayınız istenir. |
| 2. **Turlar** | İş arka planda yürür, ilerlemesi canlı görünür. Sayfadan ayrılabilirsiniz; iş sürer. |
| 3. **Karar adımı** | Editörün her maddesi bir karttır. Kabul ya da ret verir, isterseniz yapılacak işi düzenler, not ya da kendi maddenizi eklersiniz (yerini metinde seçerek gösterebilirsiniz). Klavyeyle de yapılır: `j` ve `k` ile gezinir, `a` ile kabul, `r` ile ret verirsiniz (`?` bütün kısayolları gösterir). "Kaydet ve devam et" sonraki turu başlatır. |
| 4. **Son kabul** | Durma kuralı sağlanınca son taslağı okursunuz. İsterseniz "Son taslağı düzenle" ile tarayıcıda düzeltirsiniz (ör. `[YAZAR: ...]` notlarını ve boş `[YAZAR]` alanlarını doldurursunuz), sonra "Son kabulü ver" dersiniz. |
| 5. **Son metin** | Biten çalışmanın sayfası "Son metin" sekmesiyle açılır; dosyanın yeri yazar, "Kopyala" ile alınır ya da "Word olarak indir (.docx)" ile Word belgesi olarak indirilir. |

<details>
<summary>Karar adımı ve son metin ekranları</summary>

![Karar adımı: editörün her maddesi numarasıyla (P-01 · I-001) bir kart olarak görünür; kabul edilen kart işaretli, seçilmemiş kartta editörün önerisi yazar; yer, önem ve not Gelişmiş bölümünde](https://raw.githubusercontent.com/Ahmopasha/theaipanel/v0.8.0/docs/img/web-karar-adimi.png)

![Biten çalışmanın sayfası: Son metin sekmesi, dosyanın yeri ve Kopyala düğmesi](https://raw.githubusercontent.com/Ahmopasha/theaipanel/v0.6.6/docs/img/web-son-metin.png)

Ekran görüntüleri deneme aracıyla (`theaipanel init --fake`) açılmış örnek bir çalışmadandır; gerçek model çağrılmamıştır.

</details>

**Hazır ayarlar:** çalışmanın Ayarlar sayfasında (ve yeni çalışmanın ikinci adımında) dört düğme formu tek tıkla
doldurur: **Tek hakem** (kısa ve basit metinler, en çok 2 tur), **Hızlı** (2 hakem, en çok 3 tur), **Dengeli** (3 hakem,
5 tur), **Titiz** (bütün hakemler, 6 tur, seçiliyse bağımsız hakem açık). Düğme yalnızca formu doldurur; kaydetmeden
önce değiştirebilirsiniz. Abonelikli bir hakem varken yerel model hazır ayarlara girmez, çünkü ölçümümüzde sorunların
çok daha azını buldu. Metin bilgisayarınızdan çıkmasın istiyorsanız bütün rollere yerel modeli kendiniz seçin.

**Karar kartında** başlığın yanında maddeyi kaç hakemin bulduğu yazar (ör. "2/3 hakem buldu"). Bu bir güven ipucudur,
eleme ölçütü değildir: ölçümümüzde tek hakemin bulduğu maddelerin yarısından çoğu da işe yarıyordu. Maddeler önem
sırasındadır; küçük maddeler başlamadan önce araya bir satır girer ve kalanları toplu düğmeyle geçebilirsiniz.

**İnceleme başlamadan önce** onay penceresinde kaç model çağrısı yapılacağı ve yaklaşık ne kadar süreceği yazar
(ilk tur ve en çok tur sayısına göre üst sınır). Süre, bu bilgisayardaki önceki çalışmalarınızın çağrı sürelerinden
hesaplanır; henüz kayıt yoksa yalnızca çağrı sayısı yazılır. Aynı bilgi `theaipanel review` çıktısında da vardır.

**Özet** sekmesi önce birkaç satırlık kısa özeti gösterir (durum, tur ve madde sayıları, metnin uzunluğundaki
değişim, varsa uyarılar); bütün tablolar altındaki "Ayrıntılı rapor" bölümündedir. Komut satırında
`theaipanel status <çalışma>` kısa özeti, `--full` hepsini basar.

**Kim ne yaptı:** her çalışmanın sayfasında, hangi modelin kaç bulgu bildirdiğini, bulgularından kaçını kabul ya da
ret ettiğinizi, kaçını editörün elediğini, yalnız onun bulduğu kabul edilmiş maddeleri ve ne kadar sürdüğünü gösteren
bir rapor vardır. Üst menüdeki "Kim ne yaptı" sayfası bütün çalışmalarınızı toplar. Rapor paylaşılabilir bir görsel
(PNG ya da SVG) ve Markdown tablo olarak indirilir; komut satırında `theaipanel report <çalışma>` ya da
`theaipanel report --all`. Sayılar çalışma kayıtlarından hesaplanır, model çağrılmaz.

Çalışmaları arşivleyebilir ya da silebilirsiniz (silinen çalışma 30 gün çöp kutusunda kalır). Komut satırı aynen
çalışır; ikisi aynı dosyaları kullanır ve aynı çalışmada aynı anda iş yapmaz (çalışma kilidi). Ayrıntı:
[docs/web-arayuzu.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/web-arayuzu.md).

## Ajan araçlarından kullanmak: beceri (Skill) ve MCP

Panel; Claude Code, Codex, Antigravity ve Kimi Code içinden kullanılabilir. Her araca iki parça
eklenir: aracın ne zaman ve nasıl paneli çağıracağını anlatan bir **beceri dosyası** (SKILL.md) ve panelin araçlarını
sunan **MCP sunucusu**. Kurulum projeye değil kullanıcıya yapılır: bir kez kurarsınız, o araçta açtığınız her projede
çalışır.

**Kendi uygulamanız için adım adım kurulum** (Claude, ChatGPT, Gemini, Kimi, VS Code):
[docs/uygulamalar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md). Aşağıdaki tablolar aynı bilginin özetidir.

Bu iki parçayı kurmanın iki yolu vardır. Bir araçta **yalnızca birini** kullanın; ikisi birden kuruluysa panel o
araçta iki kez görünür.

| Aracı nereden kullanıyorsunuz? | Yol | Araçta nerede görünür |
|---|---|---|
| Terminalden | `theaipanel integrate` | Skills (beceriler) ve MCP sunucuları listelerinde. Plugins sayfasında görünmez: `integrate` eklenti kurmaz. |
| Masaüstü uygulamasından | Eklenti (plugin) | Plugins (eklentiler) sayfasında |

`integrate`, seçtiğiniz araçta panel zaten eklenti olarak kuruluysa o aracı atlar ve nedenini yazar. İki yol da
`theaipanel` programının kurulu olmasını ister. Hangi uygulamada neyin nerede göründüğü ve hangi adımların gerçek
uygulamada denendiği: [docs/ajanlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md#terminalden-mi-masaüstü-uygulamasından-mı).

**Agensi'de:** Beceri, SKILL.md standardını kullanan ajanlar için [Agensi](https://www.agensi.io/skills/the-ai-panel-multi-model-text-review)'de de ücretsiz listeleniyor
(kurulum ve MCP ayar şablonlarıyla; kaynağı `agensi/` klasöründe). TheAIWorkers'ın becerisi:
[Agensi](https://www.agensi.io/skills/theaiworkers-multi-model-code-team). İki durumda da `theaipanel` ya da `theaiworkers` programının kurulu olması gerekir.

**Masaüstü uygulamasından kullananlar için: eklenti olarak.** Claude, ChatGPT (Codex bölümü), Gemini (Antigravity
bölümü) ve Kimi masaüstü uygulamaları için panel bir eklenti olarak kurulur; aracın Plugins sayfasında görünür ve aracın kendi komutuyla kaldırılır
(`theaipanel` komutu yine kurulu olmalı). Claude masaüstünde eklenti uygulamanın içinden, terminal açmadan eklenir;
öteki araçlarda kurulum komutu terminalde bir kez çalıştırılır, sonrası uygulamanın arayüzündedir.

| Araç | Eklentiyi kurmak |
|---|---|
| Claude masaüstü (terminalsiz) | **Plugins** sayfası → **Add** → **Add marketplace** → `Ahmopasha/theaipanel` yazın → "From your marketplaces" altında The AI Panel'in yanındaki **+**. Eklenti Claude hesabınıza kaydedilir; Code sekmesinde ve Cowork'te kullanılır, terminaldeki Claude Code'a da kendiliğinden gelir. Bu yolu seçtiyseniz Claude Code için `integrate` çalıştırmayın ve eklentiyi terminalden ayrıca kurmayın. |
| Claude Code (terminalden) | `claude plugin marketplace add Ahmopasha/theaipanel`, sonra `claude plugin install theaipanel@ahmopasha` (bir oturumun içinde aynı komutlar `/plugin ...` diye yazılır). Bu kurulum yalnızca o bilgisayarda kalır. |
| Codex (ChatGPT masaüstü uygulamasının Codex bölümü) | `codex plugin marketplace add Ahmopasha/theaipanel` ve `codex plugin add theaipanel@ahmopasha`. Uygulamada: **Plugins** sayfasında **Ahmopasha** başlığı. Uygulamada pazarı terminalsiz eklemek için **Plugins → Add → Add a marketplace** de vardır (Source: `Ahmopasha/theaipanel`); menüde gördük, denemedik. |
| Antigravity (Gemini masaüstü uygulamasının Antigravity bölümü) | `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` (git kurulu olmalı). Uygulamada **Antigravity → Plugins → Installed** altında görünür. Antigravity'de kendi pazarınızı ekleme yolu yoktur; her eklenti böyle tek tek kurulur. **Bilinen sınır:** Antigravity masaüstü bugün karar pencerelerini göstermiyor ([#2191](https://github.com/google-antigravity/antigravity-cli/issues/2191)); başlatma ve kararları `theaipanel ui` üzerinden verin. |
| VS Code (1.151+, Copilot sohbeti) | Ayarlara `"chat.plugins.marketplaces": ["Ahmopasha/theaipanel"]` ekleyin, sonra sohbetteki eklenti listesinden `theaipanel` kurun. Ayrıntı: aşağıdaki «VS Code» bölümü. |
| Kimi Code (terminaldeki `kimi` ve `kimi app` masaüstü) | bir oturumda `/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` |
| Kimi masaüstü (Work ve Chat sekmeli uygulama) | [docs/ajanlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md#eklenti-olarak-kurmak-masaüstü-uygulamaları-için) |

Depo bir eklenti pazarıdır (pazar adı `ahmopasha`). Aynı pazarda kardeş araç TheAIWorkers da var (kod görevini
yalıtılmış işçi modellere bölümler hâlinde yaptırır); ayrı kurulur: `pipx install theaiworkers`, sonra
`/plugin install theaiworkers@ahmopasha`. Ayrıntı: [workers/README.md](https://github.com/Ahmopasha/theaipanel/blob/main/workers/README.md).
Eklenti panelin kendisini içermez: önce `pipx install theaipanel` ile `theaipanel` komutunu kurun.
Eklentiyi pazarın eski adıyla (`theaipanel@theaipanel`) kurduysanız Claude Code'da çalışmaya devam eder; Codex'te
yeniden kurun: `codex plugin remove theaipanel@theaipanel`, `codex plugin marketplace upgrade`,
`codex plugin add theaipanel@ahmopasha`. PyPI'daki 0.9.0'ın `theaipanel uninstall` yardımı pazarın eski adını yazar;
`theaipanel update` ile güncelleyin (eski sürümlerde: `pipx upgrade theaipanel`).

> *In English:* This repository is a plugin marketplace named `ahmopasha`. First install the panel itself with
> `pipx install theaipanel`, then in Claude Code run `/plugin marketplace add Ahmopasha/theaipanel` and
> `/plugin install theaipanel@ahmopasha` (Codex: `codex plugin marketplace add Ahmopasha/theaipanel`,
> `codex plugin add theaipanel@ahmopasha`).

Aynı araçta eklentiyle `integrate`'i birlikte kullanmayın. Kimi masaüstü ve kaldırma adımları:
[docs/ajanlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md#eklenti-olarak-kurmak-masaüstü-uygulamaları-için).

**Terminalden kullananlar için: `integrate` ile.** Bu komut eklenti kurmaz; beceri dosyasını ve MCP kaydını aracın
kendi klasörlerine yazar.

```bash
theaipanel integrate --dry-run      # hangi araçların bulunduğunu ve nereye ne yazılacağını gösterir
theaipanel integrate                # bulunan araçları listeler, hangilerine kurulacağını sorar
theaipanel integrate --tools claude,codex   # yalnızca bu araçlara kurar (sormaz)
```

Panel onayınız olmadan hiçbir araca kurulum yapmaz: `--tools` vermezseniz bulduğu araçları numaralı listeler,
seçtiklerinizi bir kez daha sorar. Paneli yeni bir sürüme yükselttikten sonra beceri dosyalarını tazelemek için
`theaipanel integrate --force` çalıştırın; araçta yeni bir oturum açın. Panel bir araçta zaten eklenti olarak
kuruluysa `integrate` o aracı atlar (yine de kurmak için `--tools <araç> --force`).
Geri almak için `theaipanel uninstall`: kurulu olanları araç araç listeler ve hangilerinden kaldırılacağını sorar (önce
`--dry-run` ile neyin kaldırılacağını görün).

Sonra aracınıza "bu metni panele inceletelim" diyebilirsiniz. Ajan çalışmayı açar, görev tanımını sizin söylediklerinizle
doldurur ve karar adımında bulguları özetler.

<details>
<summary>Kararları kim verir, soru pencereleri nerede açılır?</summary>

Metni sağlayıcılara göndermeden önce, her karar adımında ve son kabulde panel
size **kendisi** sorar: soru aracın ekranında açılan bir pencerede gelir ve onu ajan değil siz yanıtlarsınız (MCP
elicitation). Ajanın önerisi ön seçili gelir; kaydedilen sizin seçtiğinizdir. Pencere desteği hiç olmayan
Kimi'de (Kimi Code, Kimi masaüstü) panel o çalışmanın sayfasını tarayıcınızda kendisi açar; inceleme başlatma, karar
adımı ve son kabul orada düğmelerle verilir. Öteki araçlarda panel tarayıcı açmaz, akış aracın kendi ekranında kalır;
web arayüzü yalnızca siz terminalde `theaipanel ui` çalıştırdığınızda açılır. Antigravity masaüstü bugün pencereyi
göstermeden geri çeviriyor (Antigravity'nin bilinen bir hatası); ajan size bunu söyler. Ayrıntı ve
araç başına durum: [docs/ajanlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md).

</details>

### VS Code

**Sohbetsiz kullanım: VS Code eklentileri.** The AI Panel ve TheAIWorkers'ın iki ayrı VS Code eklentisi var: yan
çubukta çalışmalar ve görevler, dosyaya sağ tıkla "Panele incelet" ya da "Ekibe görev olarak ver", panelin arayüzü
ve onaylar VS Code sekmesinde, TheAIWorkers yaması VS Code'un fark görünümünde. Copilot gerekmez, tarayıcı açılmaz.
Ayrıntı: [docs/vscode.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/vscode.md).

**Sohbetten kullanım.** VS Code 1.151 ve sonrası, Copilot sohbetinde aynı eklenti biçimini okur. İki yol var;
**yalnız birini** kullanın:

- **Eklenti (önerilen):** kullanıcı ayarlarına `"chat.plugins.marketplaces": ["Ahmopasha/theaipanel"]` ekleyin ve
  sohbetin eklenti listesinden `theaipanel` (isterseniz `theaiworkers`) kurun.
- **Yalnız MCP kaydı:** `theaipanel integrate --tools vscode` (TheAIWorkers için `theaiworkers integrate --tools vscode`).
  Kayıt `$COPILOT_HOME/mcp-config.json` dosyasına (varsayılan `~/.copilot/mcp-config.json`) yazılır; dosyadaki
  başka kayıtlara dokunulmaz, önce yedek alınır, bozuk ya da yorum satırlı JSON'a yazılmaz. Eklenti kuruluysa kayıt
  atlanır (`--force` ile zorlanır). Geri almak: `theaipanel uninstall --tools vscode`.

Aynı araçlar hem eklentiyle hem elle (başka bir adla) kayıtlıysa VS Code her birini ayrı sunucu olarak açar ve
araçlar ikilenir; `theaipanel doctor` ve `theaiworkers doctor` bunu uyarı olarak gösterir.

VS Code'da onaylar sohbetteki **soru kartıyla** gelir. Kartta iki seçenek vardır: «Vazgeç» ve eylemin adı (ör.
«Gönder ve başlat», «Ekip planını onayla», «Dosyaları çalışma ağacına yaz»). VS Code tek sorulu kartı seçtiğiniz
anda gönderir; bu yüzden onay yalnızca eylemin adı seçilirse sayılır. Kart kapatılır, reddedilir ya da
gösterilemezse adım durur; VS Code'da panel **tarayıcı açmaz**. Autopilot (otomatik onay) kipi kartları kendiliğinden
iptal eder: onay gereken adımlar bu kipte çalışmaz. Kısıtlı Mod'da (güvenilmeyen klasör) MCP sunucuları başlamaz;
klasöre güvenin. Her sohbet kendi sunucu sürecini açar; aynı çalışma için iki sohbetten aynı anda soru sorulamaz
(ikincisi reddedilir) ve iş iki kez yapılmaz.

VS Code'un **Local** sohbet kipi sunucuları ev klasörünüzde başlatır; panel bu durumda proje klasörünü VS Code'dan
(MCP roots) kendisi sorar. Birden çok klasörlü çalışma alanında ilk klasör kullanılır.

Bir düzenleyici eklentisi web arayüzünü kendisi başlatmak isterse `theaipanel ui --json-ready --parent-stdin`
kullanır: tarayıcı açılmaz, hazır olunca stdout'a tek satır JSON (adres, port, anahtar) yazılır ve eklentinin
kapattığı stdin ile sunucu (süren işleri bitirip) kapanır.

## Yerel modeller (Ollama)

Abonelik gerektirmeyen, kendi bilgisayarınızda çalışan modeller de panelde rol alabilir: hakem, editör, düzeltici ya
da bağımsız hakem. Panel bilgisayarınızdaki [Ollama](https://ollama.com)'ya doğrudan istek atar; metin
bilgisayarınızdan çıkmaz.

Ollama ile ayrıca uğraşmanız gerekmez; kurulum, model indirme ve silme paneldendir. Web arayüzünde **Yerel
modeller** sayfası ya da komut satırında `theaipanel ollama`:

| Adım | Web arayüzünde (Yerel modeller) | Komut satırında | Ayrıntı |
|---|---|---|---|
| 1. **Ollama'yı kurun** | **Ollama'yı kur** düğmesi | `theaipanel ollama install` | macOS'ta Homebrew varsa onunla, yoksa Ollama'nın resmi uygulaması indirilip imzası denetlenerek kurulur. Windows'ta winget kullanılır. Linux'ta resmi kurulum betiği çalışır ve yönetici parolası sorabilir; bu yüzden orada kurulum yalnızca terminalden yapılır. Panel önce ne yapacağını söyler ve sorar. |
| 2. **Bir model indirin** | **İndir** düğmesi | `theaipanel ollama pull qwen3:14b` | Panel indirmeden önce modelin boyutunu, boş diskinizi ve belleğinizi söyler. Model belleğiniz için büyükse ya da diske sığmıyorsa uyarır, sonra sorar. |
| 3. **Kullanın** | çalışmanın **Ayarlar** sayfası | | Bir role araç olarak **Ollama**'yı, model olarak da indirdiğiniz modeli seçin. Ollama çalışmıyorsa panel inceleme başlarken onu arka planda kendisi başlatır. |
| 4. **Silin ya da kaldırın** | **Sil** · **Ollama'yı kaldır…** | `theaipanel ollama rm <model>` · `theaipanel ollama uninstall [--models]` | Panel yalnızca kendi indirdiği modelleri siler ve yalnızca kendi kurduğu Ollama'yı kaldırır. Ollama'yı kendiniz kurduysanız ya da bir modeli başka yoldan indirdiyseniz panel onlara dokunmaz. |

`theaipanel ollama status` durumu, kurulu modelleri, boş diski ve belleği gösterir; `theaipanel doctor` rollerde
seçilen modelin indirilip indirilmediğini söyler. Panelin başlattığı Ollama servisi yalnızca bu bilgisayardan
erişilebilir; `theaipanel ollama stop` onu durdurur (panel başka bir yoldan açılmış bir Ollama'yı durdurmaz).

<details>
<summary>Bilmeniz gerekenler: yalıtım, uzun metinler, süre, disk, Hugging Face modelleri</summary>

- **Yalnızca bu bilgisayar:** `ollama.base_url` yalnızca bu bilgisayardaki bir adres olabilir (varsayılan
  `http://127.0.0.1:11434`). Uzak bir adres yazılırsa panel istek atmaz.
- **Yalıtım:** Modele yalnızca istem gider; istekte araç tanımı yoktur, model dosyalara ve komutlara erişemez.
  Düzelticide de dosyayı model değil panel yazar.
- **Uzun metinler:** Ollama, bağlam penceresine sığmayan metni sessizce keser. Panel her çağrıda bağlam boyunu
  metnin uzunluğuna göre kendisi ayarlar. Metin yine de `ollama.max_ctx` sınırına (varsayılan 32 768 token)
  sığmazsa çağrı yapılmaz; yanıtta metnin kesildiği görülürse sonuç hata sayılır. Yarım metinle inceleme yapılmaz.
  Belleğiniz yetiyorsa ayar dosyasında `ollama.max_ctx` değerini artırabilirsiniz. Bu sınır bilgisayarınızın
  belleğine bağlı olduğu için çalışmaya değil bilgisayara özgü genel bir ayardır.
- **Süre:** Yerel modeller bulut modellerinden yavaştır ve aynı anda birden çok rol Ollama'yı kullanırsa istekler
  sıraya girer. Uzun metinde zaman aşımları (`timeouts`) yetmezse artırın.
- **Disk:** İndirdiğiniz modeller Ollama'nın klasöründe (`~/.ollama/models`) durur ve birkaç GB'tan onlarca GB'a
  kadar yer kaplar. Panel yalnızca siz onayladığınızda indirir ve siler; yalnızca kendi indirdiklerini siler
  (kaydı `~/.config/theaipanel/kurduklarim.json`). 0.10.0'dan önce indirilen modeller kayıtta olmadığı için panel
  onları silmez. Panelin indirdiği modeller için `theaipanel uninstall --models`.
- **Hugging Face modelleri:** Ollama, Hugging Face'teki GGUF biçimli modelleri de çalıştırabilir:
  `theaipanel ollama pull hf.co/<kurum>/<depo>:<nicemleme>`. Panel bu modellerin de boyutunu indirmeden önce söyler. Bu modeller resmî Ollama kitaplığından değil, Hugging Face'te onları yükleyen kişiden gelir; kaynağına siz karar verirsiniz.

</details>

## Komutlar

Her komutun kendi yardımı vardır: `theaipanel <komut> --help`. Bütün komutlar ve seçenekleri tek metinde, sayfa
sayfa: `theaipanel help` (ok ve boşluk tuşlarıyla gezinilir, `q` ile çıkılır). Aynı metin:
[docs/komutlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/komutlar.md).

| Ne için | Komutlar |
|---|---|
| Kurulum ve ayarlar | `setup` · `init` · `doctor` · `adapters` · `preflight` · `verify` · `update` |
| Bir metni inceletmek | `demo` · `new` · `review` · `continue` · `brief` · `finish` · `status` · `export` · `report` · `holdout` |
| Çalışmaları düzenlemek | `archive` · `unarchive` · `delete` · `restore` · `trash` |
| Web arayüzü ve ajan araçları | `ui` · `integrate` · `uninstall` · `skill` · `mcp` |
| Yerel modeller | `ollama` |
| Yardım | `help` |

<details>
<summary>Bütün komutlar ve seçenekleri</summary>

| Komut | Ne yapar |
|---|---|
| `theaipanel help [komut]` | bütün komutları ve seçeneklerini (ya da yalnızca birini) sayfa sayfa gösterir |
| `theaipanel setup [--preset single\|economy\|balanced\|thorough] [--yes] [--force]` | kurulu yapay zekâ araçlarından rolleri seçip ayar dosyasını yazar (hazır ayar: tek hakem, az kullanım, dengeli, titiz) |
| `theaipanel init [--fake] [--works-dir klasör] [--force]` | örnek yapılandırma yazar |
| `theaipanel demo [--no-ui]` | örnek bir çalışmayı deneme aracıyla çalıştırır ve karar adımını tarayıcıda açar; ayar, hesap ve abonelik gerekmez, gerçek model çağrılmaz |
| `theaipanel new <ad> [--text dosya \| --example \| --showcase]` | yeni çalışma klasörü açar (görev tanımı şablonuyla); `--text` Word belgesi (.docx) de alır, Markdown'a çevirir |
| `theaipanel review <çalışma> --rubric <ölçüt> [--max-rounds N] [--gate manual\|auto] [--yes]` | 1. turu çalıştırır, karar adımında durur |
| `theaipanel continue <çalışma> [--accept-all] [--retry-reviewers] [--verify-round] [--brief-round] [--partial-reviewers] [--over-limit]` | kararlarınızı uygular, sonraki turu çalıştırır (kararı boş madde varken hiçbir şey uygulanmaz; kalan maddelerin hepsini kabul etmek için `--accept-all`) |
| `theaipanel brief <çalışma> <yeni-dosya> --reason "..." [--confirm] [--yes]` | görev tanımını yeni sürümle günceller |
| `theaipanel finish <çalışma>` | son kabulü verir ya da açık maddelerle bitirir |
| `theaipanel status <çalışma> [--full]` | kısa özeti basar; `--full` ayrıntılı raporun tamamını |
| `theaipanel export <çalışma> [--out dosya.docx]` | son metni (bitmediyse güncel taslağı) Word belgesi olarak yazar |
| `theaipanel report <çalışma> \| --all [--svg dosya] [--json]` | kim ne yaptı: rol ve model başına bulgu, kabul, ret, açık, süre ve çağrı sayısı; `--svg` paylaşılabilir görseli yazar |
| `theaipanel holdout <çalışma> --on\|--off\|--now` | bağımsız hakemi açar, kapatır ya da hemen çalıştırır |
| `theaipanel archive <çalışma>` · `unarchive <çalışma>` | çalışmayı listeden gizler / geri getirir (dosyalar yerinde kalır) |
| `theaipanel delete <çalışma> [--yes]` · `restore <ad>` · `trash` | çöp kutusuna taşır (30 gün) / geri getirir / çöp kutusunu listeler |
| `theaipanel doctor [--json]` | model çağırmadan CLI kurulumunu, sürümleri, giriş durumunu ve rollerin hazırlığını denetler |
| `theaipanel adapters [--json]` | desteklenen yapay zekâ araçlarını, çaba düzeylerini ve veri notlarını listeler |
| `theaipanel ui [--port N] [--no-browser]` | yerel web arayüzünü açar |
| `theaipanel integrate [--tools claude,codex,agy,kimi] [--skill-only\|--mcp-only] [--dry-run] [--force]` | ajan araçlarına beceri dosyası ve MCP sunucusu ekler (seçimi size sorar) |
| `theaipanel uninstall [--tools ...] [--data] [--models] [--self] [--all] [--dry-run] [--yes]` | seçeneksiz: `integrate` ile kurulanları araç araç numaralı listeler, hangilerinden kaldırılacağını sorar (`1,3` ya da `hepsi`; `--tools claude,codex` ile sormadan seçilir; ortak beceri klasörü onu kullanan bütün araçlar seçilince kaldırılır). `--data`: yalnızca çalışmalar klasöründeki panel çalışmaları. `--models`: yalnızca panelin indirdiği modeller. `--self`: panelin kendisi (integrate kurulumu, ayarlar, önbellek, pipx ile kurulduysa program; çalışmalar kalır). Her bölüm ayrıca sorar; klasörler Çöp Sepeti'ne |
| `theaipanel update [--check] [--yes]` | pazar yerimizdeki araçları tek komutla günceller: pipx'teki theaipanel ve theaiworkers, Claude Code, Codex ve Antigravity eklentileri, `integrate` kopyaları (önce gösterir ve sorar; `--check` yalnızca gösterir) |
| `theaipanel skill [--write klasör] [--force]` | beceri dosyasını (SKILL.md) basar ya da bir klasöre yazar |
| `theaipanel mcp` | paneli MCP sunucusu olarak çalıştırır (araçlar kendisi başlatır) |
| `theaipanel ollama status\|install\|start\|stop\|models\|pull <model>\|rm <model>\|uninstall [--models] [--yes]` | yerel modeller: Ollama'yı kurar, başlatır; model indirir, listeler; yalnızca kendi indirdiğini siler, yalnızca kendi kurduğu Ollama'yı kaldırır (önce sorar) |
| `theaipanel preflight [--timeout saniye]` | her rol için kısa bir deneme çağrısı yapar (kullanım hakkı harcar) |
| `theaipanel verify [--tools araçlar]` | gerçek yalıtım testlerini çalıştırır (kullanım hakkı harcar). Yalnızca kaynak depodan kurulumda çalışır: pipx ya da pip ile kurulan pakette bu testler yoktur (bkz. [CONTRIBUTING.md](../CONTRIBUTING.md)) |

</details>

Uzun süren komutlarda (`review`, `continue`, `finish`, `holdout`, `verify`, `preflight`, `ui`, `mcp`) panel
çalışırken bilgisayar uyumaz; `--allow-sleep` bu engeli o çalıştırma için kapatır. Bütün komutlar `--config dosya`
ile başka bir ayar dosyası kullanabilir.

## Yapılandırma

- **Paket varsayılanları** kodla gelir (`src/theaipanel/veri/varsayilanlar.yaml`).
- **Sizin yapılandırmanız** `~/.config/theaipanel/config.yaml` (Windows'ta `%APPDATA%\theaipanel\config.yaml`;
  `THEAIPANEL_HOME` ile değiştirilebilir). Yazdığınız değerler varsayılanların üzerine geçer.
- CLI yolları yazılmazsa PATH'te aranır. Çalışmalar `works_dir` klasöründe durur (varsayılan `~/theaipanel-calismalar`).
- **Ölçüt**, hakemlerin metne hangi sorularla bakacağını söyler. Siz başkasını seçmedikçe `genel` kullanılır:

  | Ölçüt | Hangi metin için |
  |---|---|
  | `genel` | her tür açıklayıcı metin |
  | `akademik` | makale, bildiri, tez bölümü: sav ve kanıt, yöntem, kaynaklar, sınırlılıklar |
  | `teknik-rehber` | kurulum ve kullanım rehberi, README, adım adım anlatım: adımlar, ön koşullar, beklenen sonuç, geri dönüş |
  | `robot-izi` | gönderi, blog yazısı, duyuru, önsöz: metin robot yazmış gibi mi duruyor? |

  `robot-izi` anlatıma bakar, doğruluk denetimi yapmaz; bilgisi önemli bir metni önce `genel` ile inceletin. Metni
  kimin yazdığını söylemez, yapay zekâ dedektörü değildir. Görev tanımına kendi yazdığınız bir iki paragrafı örnek diye
  koyarsanız hakemler sesinizi ona göre tanır. Bu ölçütün ne kadar işe yaradığı henüz ölçülmedi.

  Kendi ölçütlerinizi `~/.config/theaipanel/olcutler/<ad>.md` olarak ekleyebilirsiniz; aynı adı taşıyan dosyanız
  paketteki ölçütün yerine geçer.
- **Hakem görevi:** Bir hakem genel inceleme yerine yalnızca **Türkçe yazım ve noktalama** kurallarını (TDK Yazım
  Kılavuzu) denetleyebilir. Ayarlar'da hakemin **Görevi** alanından seçilir ya da ayar dosyasında hakeme
  `gorev: imla` yazılır. Bu hakemin bulguları da öteki hakemlerinkiyle birlikte editöre gider.
- **Düzeltmede uzunluk payı:** düzeltici metni gereğinden çok uzatmasın diye her tura bir kelime payı verilir
  (kabul edilen madde başına 40 kelime, en az metnin %10'u). Pay aşılırsa panel uyarır, düzelticiden bir kez
  sıkılaştırma ister ve sonucu tur raporuna yazar. Ayar dosyasında `growth:` altındadır (`words_per_item`,
  `min_ratio`, `tighten_calls`); `growth: null` denetimi kapatır. Görev tanımındaki kelime sınırından bağımsızdır.
- **Düzelticinin beyanları denetlenir:** her turdan sonra panel, düzelticinin raporunu metindeki değişiklikle
  karşılaştırır (ör. "uygulandı" dediği maddede metin değişmiş mi, yazara bıraktım dediği yerde `[YAZAR: ...]` notu
  var mı, rapora yazmadığı bir ekleme yapmış mı). Bulduklarını tur raporuna ve son kabul raporuna uyarı olarak yazar;
  hiçbir şeyi kendiliğinden geri almaz. Model çağırmaz.
- **Ortam değişkenleri ve API anahtarı (`pass_env`):** panel her araca yalnızca gereken ortam değişkenlerini verir;
  API anahtarları bunların arasında değildir, çağrılar aboneliğinizle yapılır. Bir araca başka bir değişken gerekiyorsa
  ya da anahtarla çalışmak istiyorsanız adını yazın (değerini değil; `*` "bununla başlayanlar" demektir):

  ```yaml
  pass_env:
    claude: [ANTHROPIC_API_KEY]
    kimi: ["KIMI_MODEL_*"]
  ```

  Anahtarla yapılan çağrılar o anahtardan ücretlendirilir; panel bunu metni göndermeden önce yazar.
- **Her çalışmanın kendi ayarları vardır** (aşağıya bakın): genel yapılandırma yalnızca yeni çalışmanın başlangıç
  değeridir.

<details>
<summary>Her çalışmanın kendi ayarları</summary>

Her çalışma kendi ayarlarını kendi klasöründeki `ayarlar.yaml` dosyasında tutar: hangi hakemlerin çalışacağı, editör,
düzeltici ve bağımsız hakem; her birinin aracı, modeli ve düşünme düzeyi; en çok tur sayısı, en az hakem sayısı, karar
adımı modu ve uyku ayarı. Bir çalışmanın ayarı başka hiçbir çalışmayı etkilemez.

- Genel yapılandırma (`config.yaml`) yalnızca yeni çalışmanın **başlangıç değeridir**. Çalışma açılırken ya da ilk
  kez başlatılırken çalışmanın klasörüne kopyalanır; genel ayarı sonradan değiştirmek o çalışmayı değiştirmez.
- **Web arayüzünde:** "Yeni çalışma" sayfasında o çalışmanın rollerini ve modellerini baştan seçebilirsiniz. Var olan
  bir çalışmanın sayfasındaki **Ayarlar** bağlantısı yalnızca o çalışmanın ayarlarını açar. Çalışma sürerken ayarlar
  değiştirilemez; tur bitince değiştirebilirsiniz.
- **Elle:** `~/theaipanel-calismalar/<çalışma>/ayarlar.yaml` dosyasını düzenleyebilirsiniz. Dosyada anahtar ya da
  gizli değer tutulmaz.
- Ajan araçlarından (MCP) açılan çalışmalar da aynı şekilde kendi ayarlarını alır; değiştirmek için çalışmanın
  Ayarlar sayfasını kullanın.

</details>

## Dil ve platformlar

| | |
|---|---|
| **Dil** | Panel her zaman Türkçe konuşur: terminal iletileri, `--help`, raporlar, istemler ve web arayüzü Türkçedir. Komut ve seçenek adları (`review`, `continue`, `--rubric` …) İngilizcedir. Ajan araçlarına (MCP) dönen yanıtlar İngilizcedir; size açılan soru pencereleri Türkçedir. |
| **Platformlar** | macOS ve Linux desteklenir. Windows deneysel: süreç yönetimi ve yollar Windows'a uyarlandı ama gerçek CLI yalıtım testleri Windows'ta henüz çalıştırılmadı. |

<details>
<summary>Eski adlar, terimler ve Windows ayrıntıları</summary>

Eski Türkçe komut adları (`dogrula`, `adaptorler` …)
gizli takma ad olarak çalışmaya devam eder. Eski `ui_language`, `report_language` ayarları ve `THEAIPANEL_LANG`
değişkeni yok sayılır.

Belgelerde kullanılan terimler: **görev tanımı** (brief), **değerlendirme ölçütü** (rubric), **karar adımı** (gate),
**madde listesi** (ledger), **düzeltici** (reviser), **bağımsız hakem** (holdout), **yapay zekâ aracı** (adapter),
**çaba düzeyi** (effort), **hazır ayar** (preset), **kullanım hakkı** (quota).

Windows'ta `agy` ve `kimi` istemi argümanla alır (sınır 30.000 bayt);
`.cmd/.bat` ikililerine argümanla istem verilmez (`cmd.exe` istemdeki karakterleri komut sayabilir): `agy` istemi
`prompt.md` üzerinden verir, `kimi` `.exe` ister.

</details>

## Bilgisayarınızda kapladığı yer

Panel yalnızca aşağıdaki yerlere yazar ve yalnızca kendi kurduğunu ya da oluşturduğunu kaldırır. Önce görmek için
`--dry-run` ekleyin; her komut sorar ve Çöp Sepeti'ne taşır:

- `theaipanel uninstall --data`: çalışmalar klasöründeki panel çalışmaları (klasördeki başka dosyalara dokunmaz)
- `theaipanel uninstall --models`: panelin indirdiği yerel modeller
- `theaipanel uninstall --self`: panelin kendisi: `integrate` kurulumu, ayarlar, önbellek ve en sonda program
- `theaipanel uninstall --all`: üçü birden (`--models`, `--data`, `--self`). Seçenekler aynı komutta birlikte de
  yazılabilir; her bölüm için ayrıca sorulur

Ajan araçlarının ayar dosyalarının yanındaki `*.theaipanel-<tarih>.bak` yedeklerini panel güvenlik için bırakır ve
yerlerini yazar.

<details>
<summary>Yerler ve boyutları</summary>

| Yer | Ne var | Ne kadar |
|---|---|---|
| `~/theaipanel-calismalar/` (`works_dir`) | Çalışmalar: taslağın her turdaki hâli, hakem ve editör raporları, modellerin ham yanıtları (denetim için saklanır), karar günlüğü | Çalışma başına genellikle 1–10 MB; tur sayısı ve metin uzunluğuyla artar |
| `~/theaipanel-calismalar/.cop/` | Sildiğiniz çalışmalar | 30 gün sonra kendiliğinden silinir; web arayüzünden hemen de boşaltılabilir |
| `~/theaipanel-calismalar/.mcp-gunluk.log` | Ajan araçlarıyla bağlantı kaydı (metin içermez) | En çok 512 KB |
| `~/.config/theaipanel/` | Ayar dosyası, kendi ölçütleriniz, doğrulanmış sürümler, panelin kurduğu Ollama'nın ve indirdiği modellerin kaydı (`kurduklarim.json`) | Birkaç KB |
| `~/.cache/theaipanel/` | Ön denetim sonuçları; model çağrılarının geçici klasörleri çağrı bitince silinir; panelin başlattığı Ollama servisinin kaydı | Birkaç yüz KB |
| Panelin kendisi (pipx) | Program | Yaklaşık 6 MB |
| `integrate` ile | Ajan araçlarının klasörlerinde beceri dosyası; değiştirilen ayar dosyalarının yanında `*.theaipanel-<tarih>.bak` yedekleri (her `--force` yeni yedek ekler) | Birkaç KB |
| Ollama ve modeller (yalnızca siz kurup indirirseniz) | Ollama programı; indirdiğiniz modeller `~/.ollama/models` altında | Model başına birkaç GB'tan onlarca GB'a; panel yalnızca kendi kurduğu Ollama'yı (`theaipanel ollama uninstall`) ve kendi indirdiği modelleri (`--models`) kaldırır |

Windows'ta ayarlar `%APPDATA%\theaipanel`, önbellek `%LOCALAPPDATA%\theaipanel` altındadır. Çalışmalar
klasörünü `theaipanel init --works-dir <klasör>` ya da ayar dosyasındaki `works_dir` ile değiştirebilirsiniz.

</details>
