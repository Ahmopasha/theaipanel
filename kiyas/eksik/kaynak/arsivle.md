# arsivle

`arsivle`, bir sunucudaki klasörleri her gece şifreleyip sıkıştırarak başka bir sunucuya kopyalayan küçük bir komut satırı
aracıdır. Eski arşivleri siler, arşivlerin bütünlüğünü denetler. Sürüm 2.4.0, MIT lisansı.

## Ne yapar, ne yapmaz

- Seçtiğiniz klasörleri tek bir arşiv dosyasında toplar, şifreler ve SSH ile hedef sunucuya gönderir.
- Her arşivin sağlama toplamını (SHA-256) hedefte yeniden hesaplayıp karşılaştırır.
- Çalışan bir veritabanının dosyalarını tutarlı biçimde kopyalamaz; veritabanının kendi döküm aracını kullanıp dökümü
  arşivleyin.

## Kurulum
⟦S1|
Python 3.11 ya da üzeri gerekir (`python3 --version` ile bakın).
⟧
```bash
python3 -m venv ~/arsivle-ortam
~/arsivle-ortam/bin/pip install arsivle
sudo ln -s ~/arsivle-ortam/bin/arsivle /usr/local/bin/arsivle
```

Hedef sunucuya parola sormadan bağlanabilmelisiniz. SSH anahtarınız yoksa `ssh-keygen` ile oluşturun ve
`ssh-copy-id yedek@hedef.example` ile hedefe ekleyin.

## Ayar

Ayar dosyası `~/.config/arsivle/ayar.toml` konumundadır:

```toml
kaynaklar = ["/srv/site", "/etc"]
⟦D8|hedef|hedef_klasor⟧ = "yedek@hedef.example:/yedek/web1"
saklama = 30
sikistirma = 6
```

| Anahtar | Zorunlu | Anlamı |
|---|---|---|
| `kaynaklar` | evet | Arşivlenecek klasörler |
| `hedef` | evet | Kullanıcı, sunucu ve klasör |
| `saklama` | hayır (30) | Bir arşivin silinmeden önce ⟦S3|kaç gün |ne kadar ⟧tutulacağı |
| `sikistirma` | hayır (6) | 1 (hızlı) ile 9 (küçük) arası |

Bu dosyada parola yazmaz, ama hedef sunucunun adı vardır; `chmod 600 ~/.config/arsivle/ayar.toml` ile yalnızca kendinize
açın.
⟦S2|
Şifreleme parolasını `ARSIVLE_PAROLA` ortam değişkenine yazın. Zamanlanmış çalışmada bu değişkeni crontab dosyasının ilk
satırında tanımlayın.
⟧⟦S5|
**Parolayı bu sunucunun dışında da saklayın.** Parola kaybolursa arşivler hiçbir yolla açılamaz.
⟧
## Kullanım

| Komut | Ne yapar |
|---|---|
| `arsivle hazirla` | Hedefte klasörü ve kayıt dosyasını oluşturur |
| `arsivle al` | Yeni arşiv oluşturur, gönderir, denetler; süresi dolan arşivleri siler |
| `arsivle listele` | Hedefteki arşivleri tarih ve boyutla gösterir |
| `arsivle geri-yukle <tarih> <klasör>` | O günün arşivini verilen klasöre açar |
⟦S4|
İlk arşivden önce bir kez `arsivle hazirla` çalıştırın; yapılmazsa `arsivle al` durur.
⟧
İlk arşivi elle alıp sonucu görün:

```bash
arsivle al
arsivle listele
```

Çıkış kodları: `0` başarılı, `1` uyarı (arşiv alındı ama bir dosya okunamadı), `2` hata (arşiv alınmadı ya da
doğrulanamadı).

## Zamanlama

Her gece 02.30'da çalıştırmak için `crontab -e` ile şu satırı ekleyin:

```
⟦D7|30 2 * * *|2 30 * * *⟧ /usr/local/bin/arsivle al >> ~/arsivle.log 2>&1
```

Arşiv alınamadığında e-posta almak için komutu doğrudan değil, şu betikle çalıştırın:

```bash
#!/bin/bash
/usr/local/bin/arsivle al >> ~/arsivle.log 2>&1
if [ $? -eq ⟦D10|2|1⟧ ]; then
  tail -n 20 ~/arsivle.log | mail -s "arsivle: arşiv alınamadı" sistem@ornek.example
fi
```

## Hedefte ne kadar yer gerekir?

Her arşiv tam kopyadır. Gereken yer, bir arşivin boyutu ile saklama süresinin çarpımıdır. Sıkıştırılmış hâli 2 GB olan bir
site için 30 arşiv ⟦D9|60 GB|6 GB⟧ tutar; yeni arşiv eskisi silinmeden önce yazıldığı için buna bir arşivlik yer daha ekleyin.

## Geri yükleme

```bash
arsivle listele
arsivle geri-yukle 2027-03-01 /srv/geri
```

Arşiv, dosyaların tam yoluyla açılır: `/srv/site/index.html` dosyası `/srv/geri/srv/site/index.html` olur.⟦S6| Verilen
klasörde aynı adlı dosyalar varsa sorulmadan üzerine yazılır; bu yüzden önce boş bir klasöre açın, denetleyin, sonra
yerine taşıyın.⟧ Yılda en az bir kez bir arşivi geri yükleyip dosyaları açarak deneyin.

## Sorun giderme

| İleti | Nedeni ve çözümü |
|---|---|
| `E3: şifreleme parolası bulunamadı` | Parola tanımlı değil. Ayar bölümüne bakın. |
| `E5: hedefe bağlanılamıyor` | `ssh yedek@hedef.example` komutunu deneyin; parola soruyorsa anahtar eklenmemiştir. |
| `E7: sağlama toplamı uyuşmuyor` | Aktarım bozulmuş. Komutu yeniden çalıştırın; yinelenirse hedefin diskini denetleyin. |
| `W1: dosya okunamadı` | Komutu çalıştıran kullanıcının dosyayı okuma izni yok. |
