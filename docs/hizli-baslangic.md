# Hızlı başlangıç

(English: [en/quickstart.md](en/quickstart.md))

## 1. Kurulum (1 dakika)

```bash
pipx install theaipanel
```

Python 3.10 ya da üstü gerekir. `pipx` yoksa: `python3 -m pip install --user pipx`.

## 2. Abonelik olmadan deneyin (2 dakika)

Sahte adaptör gerçek bir model çağırmaz; paneli uçtan uca görmenizi sağlar.

```bash
theaipanel init --sahte
theaipanel new cay --ornek
theaipanel review <tarih>_cay --rubric genel
```

Panel ilk turu çalıştırıp **kapıda** durur. `~/theaipanel-calismalar/<tarih>_cay/tur-01/editor.md` dosyasını açın:
hakemlerin bulguları ve editörün planı oradadır. Kararlarınızı aynı klasördeki `decisions.yaml`'a yazarsınız
(değiştirmezseniz editörün kabul ettikleri uygulanır). Sonra:

```bash
theaipanel continue <tarih>_cay     # plan uygulanır, 2. tur çalışır
theaipanel continue <tarih>_cay     # durma kuralı sağlandı: son kabul bekleniyor
theaipanel finish <tarih>_cay       # son-metin.md yazılır
```

## 3. Gerçek CLI'larla (2 dakika)

Kullanmak istediğiniz CLI'ları kendi sitelerinden kurun ve giriş yapın (Claude Code, Codex, Antigravity, Kimi Code).
Panel kimlik bilgilerinize dokunmaz; yalnızca kurduğunuz komutu çağırır.

```bash
theaipanel doctor      # hangi CLI kurulu, giriş yapılmış mı (kota harcamaz)
theaipanel setup --force   # rolleri seçin (2. adımdaki demo yapılandırmasının üzerine yazar): hakemler, editör, revizör (marka → model → efor)
theaipanel preflight   # her rol için kısa bir deneme çağrısı (az miktarda kota harcar)
```

Sonra kendi metninizle:

```bash
theaipanel new rapor --metin taslak.md
# brief.md'yi doldurun: amaç, okur, kalite çıtası, başarısızlık ölçütleri, teslim, isteğe bağlı uzunluk sınırı
theaipanel review <tarih>_rapor --rubric genel
```

### Brief'i iyi yazmak

- **Kalite çıtası** en çok işe yarayan başlıktır: "iyi olsun" yerine mükemmel sonucun gözlenebilir hâlini yazın
  ("okur soru sormadan kurulumu bitirir"). Hakemler önce metni bu çıtadan uzak tutan sorunları arar.
- **Teslim** başlığı metnin nereye ve hangi biçimde gideceğini söyler (README, LaTeX dergi şablonu, e-posta). Hakemler
  çözüm önerilerini bu biçimde yapar; editör uymayan bir çözümü bu biçime uyarlar.
- **Her bilgi tek yerde:** brief yalnızca bu metne özgü olanı anlatır. Her metinde geçerli kurallar (üslup kılavuzu,
  kurum yazım kuralları) ölçüte aittir: bunları brief'e kopyalamak yerine `~/.config/theaipanel/olcutler/<ad>.md`
  olarak kendi ölçütünüzü yazın ve `--rubric <ad>` ile seçin. Aynı kural iki yerde yazılırsa zamanla ikisi ayrışır ve
  hakemler çelişen iki talimat görür. Hakemler dosya okuyamaz; brief'te "bkz. DESIGN.md" yazmak işe yaramaz, gereken
  kural ölçütte olmalıdır. Kendi ölçütünüz de metinle birlikte sağlayıcıya gider ve veri korumasıyla taranır.

## 4. Ajan araçlarından kullanmak (isteğe bağlı)

```bash
theaipanel entegre --goster   # neyin nereye yazılacağını gösterir
theaipanel entegre            # Claude Code, Codex, Antigravity, Kimi Code: kurulu olanlara ekler
```

Yeni bir oturumda "taslak.md'yi panele inceletelim" deyin ve amacı, okuru, kalite çıtasını, teslimi söyleyin. Ajan
çalışmayı açar ve brief'i sizin söylediklerinizle doldurur. Metni göndermeden önce, kapıda ve son kabulde panel size
kendisi sorar; o pencereyi siz yanıtlarsınız. Ayrıntı: [ajanlar.md](ajanlar.md).

## Bilmeniz gerekenler

- **Kota:** bir tur = hakem sayısı + editör + revizör kadar çağrı. `setup` tahmini çağrı sayısını gösterir;
  "ekonomik" ön ayar en az çağrıyı yapar.
- **Veri:** metniniz seçtiğiniz sağlayıcılara gider. Bkz. [veri-uyarisi.md](veri-uyarisi.md).
- **Yalıtım:** hakemler neden birbirini görmez, neden dosya yazamaz: [yalitim.md](yalitim.md).
- **Uyku:** panel çalışırken bilgisayar uyku moduna geçmez (ekran kapanabilir). Dizüstü pille çalışırken pil %5'e
  inerse bilgisayarın uyumasına izin verilir. Kapatmak için Ayarlar'da "Panel çalışırken bilgisayar uyumasın"ı
  kapatın ya da komuta `--allow-sleep` ekleyin. Dizüstünün kapağını kapatmak yine de uyutabilir.
