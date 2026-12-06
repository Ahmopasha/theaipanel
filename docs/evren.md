# EVREN'i hakem olarak kullanmak

(English: [en/evren.md](en/evren.md))

[EVREN](https://evren.ssyz.org.tr), Savunma Sanayii Başkanlığı'nın yapay zekâ platformudur. Giriş e-Devlet ile yapılır;
platform kişisel bir API anahtarıyla, OpenAI biçimiyle uyumlu bir LLM API'si sunar. Panelde EVREN, `evren` adlı ayrı
bir adaptör olarak görünür ve hakem, editör, revizör ya da son sınav hakemi olarak atanabilir.

## Nasıl çalışır?

Arada bir CLI yoktur. Panel, EVREN API'sinin `/chat/completions` uç noktasına yalnızca istemi gönderir ve yanıtı
alır. Model dosyalarınızı göremez, araç kullanamaz, komut çalıştıramaz; her çağrı bağımsızdır, oturum tutulmaz. Bu,
paneldeki en sıkı hakem yalıtımıdır (bkz. [yalitim.md](yalitim.md)).

- **Anahtar:** sırasıyla ortam değişkeninden (varsayılan `EVREN_API_KEY`), macOS Anahtar Zinciri'nden ya da yalnızca
  sizin okuyabildiğiniz bir anahtar dosyasından okunur; yapılandırma dosyasına hiçbir zaman yazılmaz. Yapılandırmada yalnızca
  değişkenin **adı** durur; ad `EVREN` ile başlamalıdır (ör. `EVREN_API_KEY`,
  `EVREN_KURUM`), böylece başka bir sır EVREN adresine gönderilemez. Panel anahtarı istek dışında hiçbir yere yazmaz; yanıtta ya da hata metninde geri
  gelirse maskeler. Anahtar değişkeni öteki CLI'ların (Claude Code, Codex, Antigravity, Kimi) süreçlerine aktarılmaz.
- **Adres:** varsayılan `https://evren-llmapi.ssyz.org.tr/v1`. Yalnızca `https://` kabul edilir (bu makinedeki bir ağ
  geçidi için `http://localhost` hariç); adreste kullanıcı bilgisi, sorgu ya da `#` olamaz. Yönlendirmeler izlenmez:
  anahtar başka bir adrese taşınmaz.
- **Revizör olabilir (metin kipi):** EVREN dosyaya erişmez; panel taslağı isteme koyar, EVREN düzeltilmiş tam metni
  yanıtında verir, dosyayı panel yazar. Uzun taslakta yanıt uzun sürer; EVREN modelinin yanıt uzunluğu sınırı taslağın
  tamamını yazmaya yetmezse panel "yanıt kesildi" hatası verir ve dosyaya dokunmaz; o durumda revizörü değiştirin.
- **Modeller Claude değildir.** EVREN açık modeller sunar (ör. GLM, DeepSeek). Bu, Claude ve Codex hakemlerinin
  yanına farklı bir model ailesi ekler; görüşün gerçekten farklı olup olmadığını turların sonuçlarından izleyin.

## Kurulum

1. EVREN'e e-Devlet ile girin ve API anahtarınızı oluşturun.
2. Anahtarı kaydedin (yapılandırma dosyasına **yazmayın**):

   ```bash
   theaipanel anahtar evren
   ```

   macOS'ta anahtar Anahtar Zinciri'ne şifreli kaydedilir; öteki sistemlerde yapılandırma klasöründeki
   `anahtarlar/EVREN_API_KEY` dosyasına yalnızca sizin okuyabileceğiniz izinle (0600) yazılır. Anahtarı terminale siz
   girersiniz, ekranda görünmez. Böylece masaüstünden açılan ajan uygulamaları da (Kimi, Codex, Antigravity) anahtarı
   görür ve bilgisayar yeniden başlayınca kaybolmaz. `theaipanel anahtar evren --durum` anahtarın nereden okunacağını
   söyler (değeri göstermez); `--sil` siler. Ortam değişkeni (`export EVREN_API_KEY='...'`) hâlâ çalışır ve tanımlıysa
   önce o kullanılır; anahtarınız değiştiyse eski `export` satırını kaldırın. Panel, başka kullanıcıların okuyabildiği
   ya da sembolik bağlantı olan anahtar dosyasını kullanmaz.
3. Hakemi açın. `theaipanel init` ile oluşturulan örnek yapılandırmada `hakem-evren` kapalı olarak hazır durur:

   ```yaml
   reviewers:
     - id: hakem-evren
       adapter: evren
       model: glm-5.3          # örnek; geçerli adlar için aşağıya bakın
       enabled: true

   evren:
     base_url: https://evren-llmapi.ssyz.org.tr/v1
     api_key_env: EVREN_API_KEY   # anahtarı tutan değişkenin ADI
   ```

   Web arayüzünde **Ayarlar** ekranında bir hakeme `EVREN` adaptörünü seçin. Anahtar tanımlıysa model listesi
   doğrudan EVREN'den gelir. Adres ve değişken adı **Ayarlar → EVREN** bölümündedir.
4. EVREN, API'yi kullanmadan önce kullanım şartlarının güncel sürümünü onaylamanızı ister. Onaylanmamışsa istekler
   `HTTP 403 ... terms/accept` hatası verir. Şartları okuyup kabul etmek sizin kararınızdır; panel bunu sizin yerinize
   yapmaz. Şartları okumak için (anahtar tanımlı kabukta):

   ```bash
   curl -s -H "Authorization: Bearer $EVREN_API_KEY" https://evren-llmapi.ssyz.org.tr/v1/terms/text
   ```

   Kabul ediyorsanız, hatada yazan sürüm numarasıyla (ör. 1):

   ```bash
   curl -s -X POST -H "Authorization: Bearer $EVREN_API_KEY" -H "Content-Type: application/json" \
     -d '{"version": 1}' https://evren-llmapi.ssyz.org.tr/v1/terms/accept
   ```

5. Denetleyin:

   ```bash
   theaipanel doctor      # evren satırı "hazir" mı (istek atmaz)
   theaipanel preflight   # her rol için kısa bir deneme isteği
   ```

Adres, anahtar ya da model eksikse panel o rol için EVREN'e sohbet isteği atmaz; `doctor` ve turun çıktısı eksik
olanı söyler. (Ayarlar ekranı, adres ve anahtar tanımlıysa model listesini almak için `/models` ister.)

## Bilmeniz gerekenler

- **Veri:** metniniz EVREN'e gider. Verinin nerede işlendiğini EVREN'in yazılı koşullarından doğrulayın; panel bunu
  doğrulamaz. Bkz. [veri-uyarisi.md](veri-uyarisi.md).
- **Kaynaklar:** adres ve model adları EVREN'in herkese açık olmayan rehberinden değil, topluluk rehberlerinden
  derlendi. EVREN adresi ya da model adlarını değiştirirse `evren.base_url` ve rolün `model` alanını güncelleyin;
  Ayarlar ekranındaki liste EVREN'in `/models` yanıtından gelir (10 dakika önbellekte tutulur).
- **Kota:** EVREN'in günlük token sınırı ve ücretsiz kullanım süresi değişebilir; güncel bilgiyi platformdan alın.
  Panelin kendi çalışma başına sınırları (`limits`) EVREN çağrılarını da sayar.
