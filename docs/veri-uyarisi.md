# Veri uyarısı

(English: [en/data-warning.md](en/data-warning.md))

The AI Panel bir model sağlamaz ve verinizi kendi sunucusuna göndermez; **sunucusu yoktur**. Ama incelediğiniz metin,
brief ve ölçüt, yapılandırmada seçtiğiniz her CLI aracılığıyla o CLI'ın sağlayıcısına gider:

| CLI | Metnin gittiği sağlayıcı |
|---|---|
| Claude Code | Anthropic |
| Codex | OpenAI |
| Antigravity | Google |
| Kimi Code | Moonshot AI |
| sahte | hiçbir yere (makineden çıkmaz) |

**Sağlayıcı adresi değiştirilmişse tablo geçerli değildir.** CLI'lar kabuğunuzdaki ortam değişkenlerini görür:
`ANTHROPIC_BASE_URL` (Claude Code) ya da `OPENAI_BASE_URL` (Codex) tanımlıysa metin o adrese gider (ör. bir kurum ağ
geçidi ya da EVREN gibi bir platform). Panel bu durumda `doctor`, `adaptorler`, kurulum sihirbazı ve web arayüzünde
"Metin `<adres>` adresine gönderilir" yazar ve her turun başında bir not basar; turun `round.json` dosyasındaki
`conditions.endpoints` alanına da kaydeder. Yalnızca adresin ana makinesi gösterilir; adresteki kullanıcı bilgisi, yol
ve anahtar okunmaz ve yazılmaz. Antigravity ve Kimi Code için adres değişikliği algılanmaz.

- Her sağlayıcının veri saklama, eğitimde kullanma ve otomatik (başsız) kullanım koşulları farklıdır ve aboneliğinize
  göre değişir. Bunları kendiniz okuyun. Panel bu koşullar hakkında bir güvence vermez.
- **Gönderilmemesi gereken veriler** (hasta verisi, müşteri bilgisi, gizli proje adları) için yapılandırmada
  `data_guard.patterns` tanımlayın. Bu desenlerden biri geçen metin onayınız olmadan gönderilmez; kimlik tablosuna
  benzeyen (çok sayıda uzun sayısal alan içeren) satırlar bulunan metin gönderilmez. Bu tarama bir yardımcıdır, tam bir veri
  sızıntısı önleme sistemi değildir.
- Hata bildirirken ham çıktıları (raporlar, istemler, `raw/` klasörü) paylaşmayın: metninizin parçalarını içerirler.
  `theaipanel doctor --json` çıktısını paylaşmadan önce içindeki yolları gözden geçirin.
