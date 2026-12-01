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
# brief.md'yi doldurun: amaç, okur, başarısızlık ölçütleri, isteğe bağlı uzunluk sınırı
theaipanel review <tarih>_rapor --rubric genel
```

## Bilmeniz gerekenler

- **Kota:** bir tur = hakem sayısı + editör + revizör kadar çağrı. `setup` tahmini çağrı sayısını gösterir;
  "ekonomik" ön ayar en az çağrıyı yapar.
- **Veri:** metniniz seçtiğiniz sağlayıcılara gider. Bkz. [veri-uyarisi.md](veri-uyarisi.md).
- **Yalıtım:** hakemler neden birbirini görmez, neden dosya yazamaz: [yalitim.md](yalitim.md).
