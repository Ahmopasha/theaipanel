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

- Her sağlayıcının veri saklama, eğitimde kullanma ve otomatik (başsız) kullanım koşulları farklıdır ve aboneliğinize
  göre değişir. Bunları kendiniz okuyun. Panel bu koşullar hakkında bir güvence vermez.
- **Gönderilmemesi gereken veriler** (hasta verisi, müşteri bilgisi, gizli proje adları) için yapılandırmada
  `data_guard.patterns` tanımlayın. Bu desenlerden biri geçen metin onayınız olmadan gönderilmez; kimlik tablosuna
  benzeyen (çok sayıda uzun sayısal alan içeren) satırlar bulunan metin gönderilmez. Bu tarama bir yardımcıdır, tam bir veri
  sızıntısı önleme sistemi değildir.
- Hata bildirirken ham çıktıları (raporlar, istemler, `raw/` klasörü) paylaşmayın: metninizin parçalarını içerirler.
  `theaipanel doctor --json` çıktısını paylaşmadan önce içindeki yolları gözden geçirin.
