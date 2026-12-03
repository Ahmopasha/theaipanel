# Veri uyarısı

(English: [en/data-warning.md](en/data-warning.md))

The AI Panel bir model sağlamaz ve verinizi kendi sunucusuna göndermez; **sunucusu yoktur**. Ama incelediğiniz metin,
brief ve ölçüt, yapılandırmada seçtiğiniz her CLI aracılığıyla o CLI'ın sağlayıcısına gider.

## Metin nereye gider?

| Seçenek | Metnin gittiği yer | Hizmeti sunan kuruluşun ülkesi | Not |
|---|---|---|---|
| Claude Code | Anthropic | ABD | |
| Codex | OpenAI | ABD | |
| Antigravity | Google | ABD | |
| Kimi Code | Moonshot AI ya da uluslararası hizmeti işleten kuruluş | Çin (Moonshot AI) | Hangi kuruluşun hizmet verdiğini Kimi'nin gizlilik koşullarında görün. |
| `evren` adaptörü (doğrudan API, arada CLI yok; bkz. [evren.md](evren.md)) | EVREN (Savunma Sanayii Başkanlığı) | Türkiye | Kamu platformu; giriş e-Devlet ile. Verinin nerede işlendiğini EVREN'in yazılı koşullarından doğrulayın. |
| Claude Code ya da Codex, adresi kurum ağ geçidine yönlendirilmiş | Kurumunuzun belirlediği yer | | Ağ geçidinin metni hangi sağlayıcıya ilettiğini kurumunuzun BT birimine sorun. |
| Yerel model | Makinenizden çıkmaz | | Henüz desteklenmiyor, planlanıyor. |
| sahte | Hiçbir yere | | Yalnızca deneme ve demo için. |

Verinin hangi ülkede işlendiği ve saklandığı, şirketin merkezinden farklı olabilir ve aboneliğinize göre değişir;
tablodaki ülke sütunu yalnızca hizmeti sunan kuruluşu gösterir, verinin konumunu değil. Panel, sağlayıcıların ya da EVREN'in açıklamalarını doğrulamaz: arka uçta
hangi modelin çalıştığını ve metnin başka bir sağlayıcıya iletilip iletilmediğini onların koşullarından kendiniz okuyun.

**Metin yurt dışına çıkmamalıysa:** Paneldeki dört CLI'ın varsayılan sağlayıcılarının hepsi yurt dışındadır (Türkiye'den
bakıldığında). Aday yollar, `evren` adaptörü (bütün roller için revizör hariç; revizör dosya düzenleyen bir CLI gerektirir) ya da Claude Code'u kurumunuzun yurt içindeki bir ağ geçidine yönlendirmektir; ama
panel bunun bir güvence olduğunu söyleyemez:

- `theaipanel doctor` yalnızca ortam değişkeninde ya da yapılandırmada (`evren.base_url`) yazan adresi gösterir; bağlantıyı gözlemlemez. Ağ geçidinin metni
  nereye ilettiğini, nerede işlediğini ve sakladığını göremez.
- Adres yönlendirmesi model isteklerini taşır. CLI'ın kendi yan trafiği (güncelleme denetimi, hata raporu, kullanım
  istatistiği) varsayılan sağlayıcıya gitmeye devam edebilir; bunu CLI'ın kendi belgelerine göre kapatın.
- **Bütün roller** (hakemler, editör, revizör, son sınav hakemi) o yola bağlı olmalıdır: tek bir rol başka bir CLI
  kullanıyorsa metin oraya da gider.

Bu bölüm hukuki görüş değildir; kurumunuzun veri politikası ve sağlayıcının yazılı koşulları esastır.

## Sağlayıcı adresi değiştirildiğinde

CLI'lar kabuğunuzdaki ortam değişkenlerini görür:
`ANTHROPIC_BASE_URL` (Claude Code) ya da `OPENAI_BASE_URL` (Codex) tanımlıysa metin o adrese gider (ör. bir kurum ağ
geçidi ya da EVREN gibi bir platform). Panel bu durumda `doctor`, `adaptorler`, kurulum sihirbazı ve web arayüzünde
"Metin `<adres>` adresine gönderilir" yazar ve her turun başında bir not basar; turun `round.json` dosyasındaki
`conditions.endpoints` alanına da kaydeder. Yalnızca adresin ana makinesi gösterilir; adresteki kullanıcı bilgisi, yol
ve anahtar okunmaz ve yazılmaz. Antigravity ve Kimi Code için adres değişikliği algılanmaz.

## Dikkat edilecekler

- Her sağlayıcının veri saklama, eğitimde kullanma ve otomatik (başsız) kullanım koşulları farklıdır ve aboneliğinize
  göre değişir. Bunları kendiniz okuyun. Panel bu koşullar hakkında bir güvence vermez.
- **Gönderilmemesi gereken veriler** (hasta verisi, müşteri bilgisi, gizli proje adları) için yapılandırmada
  `data_guard.patterns` tanımlayın. Bu desenlerden biri geçen metin onayınız olmadan gönderilmez; kimlik tablosuna
  benzeyen (çok sayıda uzun sayısal alan içeren) satırlar bulunan metin gönderilmez. Bu tarama bir yardımcıdır, tam bir veri
  sızıntısı önleme sistemi değildir.
- Hata bildirirken ham çıktıları (raporlar, istemler, `raw/` klasörü) paylaşmayın: metninizin parçalarını içerirler.
  `theaipanel doctor --json` çıktısını paylaşmadan önce içindeki yolları gözden geçirin.
