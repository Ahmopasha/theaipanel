# Hızlı başlangıç

## 1. Kurulum (1 dakika)

```bash
pipx install theaipanel
```

Python 3.10 ya da üstü gerekir. `pipx` yoksa macOS'ta `brew install pipx`, Linux'ta dağıtımınızın paket yöneticisiyle
(ör. `sudo apt install pipx`) kurun; sonra `pipx ensurepath`.

## 2. Abonelik olmadan deneyin (2 dakika)

En kısa yol tek komuttur; ayar gerekmez, genel ayarlarınıza dokunmaz:

```bash
theaipanel demo
```

Komut kısa bir örnek metni deneme aracıyla inceletir ve karar adımını tarayıcınızda açar. Deneme aracı gerçek bir
model çağırmaz, hiçbir yere veri göndermez. Bir maddeyi kabul, birini ret edip "Kaydet ve devam et" düğmesine basın.

Aynı akışı komut satırında adım adım görmek isterseniz:

```bash
theaipanel init --fake
theaipanel new cay --example
theaipanel review cay --rubric genel      # kısa ad yeter (klasörün tam adı <tarih>_cay)
```

Panel ilk turu çalıştırıp **karar adımında** durur. `~/theaipanel-calismalar/<tarih>_cay/tur-01/editor.md` dosyasını açın:
hakemlerin bulguları ve editörün planı oradadır. Demoda görecekleriniz:

- İki hakem açılış cümlesinde aynı sorunu bulur ama biri "önemli", öteki "küçük" der; editör ikisini tek maddede
  birleştirip yüksek olanı seçer.
- İki hakem aynı uzun cümleyi bulur; editör "virgülden ikiye böl" maddesini önerir.
- Bir hakem taslakta geçmeyen bir cümleyi alıntılar. Rapor bunu **ALINTI TASLAKTA YOK** diye işaretler, editör de
  bulguyu reddeder.

Kararlarınızı aynı klasördeki `decisions.yaml`'a yazarsınız. Her maddenin `decision` alanı boş gelir; kararı boş
madde varken `continue` hiçbir şey uygulamaz ve karar vermenizi ister: editörün önerisi kendiliğinden uygulanmaz.
Dosyaya yorum ya da boş satır eklemek karar sayılmaz. Örneğin açılış maddesine `decision: kabul`, uzun cümle
maddesine `decision: ret` yazın:

```bash
theaipanel continue cay     # deneme aracı yalnızca kabul ettiğiniz maddeyi uygular (tur-01/changes.diff), 2. tur çalışır
theaipanel continue cay     # 2. turda madde yok; son kabul bekleniyor
theaipanel finish cay       # son-metin.md yazılır
```

Kararı boş kalan maddelerin hepsini kabul etmek isterseniz: `theaipanel continue cay --accept-all` (verdiğiniz retler
korunur). Aynı adımı tarayıcıda
düğmelerle yapmak için `theaipanel ui`.

## 3. Gerçek CLI'larla

CLI'lar kuruluysa ve giriş yaptıysanız birkaç dakika sürer; kurulum ve giriş için her aracın kendi süresini ekleyin.

Kullanmak istediğiniz CLI'ları kendi sitelerinden kurun ve giriş yapın (Claude Code, Codex, Antigravity, Kimi Code).
Panel kimlik bilgilerinize dokunmaz; yalnızca kurduğunuz komutu çağırır.

```bash
theaipanel doctor      # hangi CLI kurulu, giriş yapılmış mı (kullanım hakkı harcamaz)
theaipanel setup --force   # rolleri seçin (2. adımdaki demo yapılandırmasının üzerine yazar): hakemler, editör, düzeltici (marka → model → çaba düzeyi)
theaipanel preflight   # her rol için kısa bir deneme çağrısı (az miktarda kullanım hakkı harcar)
```

Sonra kendi metninizle:

```bash
theaipanel new rapor --text taslak.md      # Word belgesi de olur: --text taslak.docx (Markdown'a çevrilir)
# brief.md'yi doldurun: amaç, okur, kalite çıtası, başarısızlık ölçütleri, teslim, isteğe bağlı uzunluk sınırı
theaipanel review rapor --rubric genel     # makale: akademik · rehber, README: teknik-rehber · gönderi, blog: robot-izi
```

### Görev tanımını iyi yazmak

- **Kalite çıtası** en çok işe yarayan başlıktır: "iyi olsun" yerine mükemmel sonucun gözlenebilir hâlini yazın
  ("okur soru sormadan kurulumu bitirir"). Hakemler önce metni bu çıtadan uzak tutan sorunları arar.
- **Teslim** başlığı metnin nereye ve hangi biçimde gideceğini söyler (README, LaTeX dergi şablonu, e-posta). Hakemler
  çözüm önerilerini bu biçimde yapar; editör uymayan bir çözümü bu biçime uyarlar.
- **Her bilgi tek yerde:** görev tanımı yalnızca bu metne özgü olanı anlatır. Her metinde geçerli kurallar (üslup kılavuzu,
  kurum yazım kuralları) ölçüte aittir: bunları görev tanımına kopyalamak yerine `~/.config/theaipanel/olcutler/<ad>.md`
  olarak kendi ölçütünüzü yazın ve `--rubric <ad>` ile seçin. Aynı kural iki yerde yazılırsa zamanla ikisi ayrışır ve
  hakemler çelişen iki talimat görür. Hakemler dosya okuyamaz; görev tanımında "bkz. DESIGN.md" yazmak işe yaramaz, gereken
  kural ölçütte olmalıdır. Kendi ölçütünüz de metinle birlikte sağlayıcıya gider ve veri korumasıyla taranır.

## 4. Ajan araçlarından kullanmak (isteğe bağlı)

```bash
theaipanel integrate --dry-run   # neyin nereye yazılacağını gösterir
theaipanel integrate            # Claude Code, Codex, Antigravity, Kimi Code: kurulu olanlara ekler
```

`integrate` aracı terminalden kullananlar içindir: bir beceri dosyası (Skill) ve MCP sunucusu kaydı ekler, eklenti
(plugin) kurmaz; bu yüzden panel aracın Plugins sayfasında görünmez. Aracın masaüstü uygulamasını kullanıyorsanız
paneli eklenti olarak kurun: [ajanlar.md](ajanlar.md#eklenti-olarak-kurmak-masaüstü-uygulamaları-için). Bir araçta
ikisinden yalnızca birini kurun.

Yeni bir oturumda "taslak.md'yi panele inceletelim" deyin ve amacı, okuru, kalite çıtasını, teslimi söyleyin. Ajan
çalışmayı açar ve görev tanımını sizin söylediklerinizle doldurur. Metni göndermeden önce, karar adımında ve son kabulde panel size
kendisi sorar; o pencereyi siz yanıtlarsınız. Ayrıntı: [ajanlar.md](ajanlar.md).

## Bilmeniz gerekenler

- **Kullanım hakkı:** bir tur = hakem sayısı + editör + düzeltici kadar çağrı. `setup` tahmini çağrı sayısını gösterir;
  "ekonomik" ön ayar en az çağrıyı yapar.
- **Veri:** metniniz seçtiğiniz sağlayıcılara gider. Bkz. [veri-uyarisi.md](veri-uyarisi.md).
- **Yalıtım:** hakemler neden birbirini görmez, neden dosya yazamaz: [yalitim.md](yalitim.md).
- **Uyku:** panel çalışırken bilgisayar uyku moduna geçmez (ekran kapanabilir). Dizüstü pille çalışırken pil %5'e
  inerse bilgisayarın uyumasına izin verilir. Kapatmak için Ayarlar'da "Panel çalışırken bilgisayar uyumasın"ı
  kapatın ya da komuta `--allow-sleep` ekleyin. Dizüstünün kapağını kapatmak yine de uyutabilir.
