# Veri uyarısı

The AI Panel bir model sağlamaz ve verinizi kendi sunucusuna göndermez; **sunucusu yoktur**. Ama incelediğiniz metin,
görev tanımı ve ölçüt, yapılandırmada seçtiğiniz her CLI aracılığıyla o CLI'ın sağlayıcısına gider.

## Metin nereye gider?

| Seçenek | Metnin gittiği yer | Hizmeti sunan kuruluşun ülkesi | Not |
|---|---|---|---|
| Claude Code | Anthropic | ABD | |
| Codex | OpenAI | ABD | |
| Antigravity | Google | ABD | |
| Kimi Code | Moonshot AI ya da uluslararası hizmeti işleten kuruluş | Çin (Moonshot AI) | Hangi kuruluşun hizmet verdiğini Kimi'nin gizlilik koşullarında görün. |
| Claude Code, adresi kurum ağ geçidine yönlendirilmiş | Kurumunuzun belirlediği yer | | Ağ geçidinin metni hangi sağlayıcıya ilettiğini kurumunuzun BT birimine sorun. |
| Ollama (yerel model) | Makinenizden çıkmaz | | Panel yalnızca bu bilgisayardaki Ollama adresine izin verir. Modeli Ollama'ya kendiniz indirirsiniz; modelin lisansını indirdiğiniz yerden okuyun. |
| sahte | Hiçbir yere | | Yalnızca deneme ve demo için. |

Verinin hangi ülkede işlendiği ve saklandığı, şirketin merkezinden farklı olabilir ve aboneliğinize göre değişir;
tablodaki ülke sütunu yalnızca hizmeti sunan kuruluşu gösterir, verinin konumunu değil. Panel, sağlayıcıların açıklamalarını doğrulamaz: arka uçta
hangi modelin çalıştığını ve metnin başka bir sağlayıcıya iletilip iletilmediğini onların koşullarından kendiniz okuyun.

**Metin yurt dışına çıkmamalıysa:** Paneldeki dört CLI'ın varsayılan sağlayıcılarının hepsi yurt dışındadır (Türkiye'den
bakıldığında). İki yol vardır: bütün rolleri yerel modele (Ollama) vermek ya da Claude Code'u kurumunuzun yurt içindeki
bir ağ geçidine yönlendirmek. Panel ikinci yolun bir güvence olduğunu söyleyemez:

- `theaipanel doctor` yalnızca ortam değişkeninde yazan adresi gösterir; bağlantıyı gözlemlemez. Ağ geçidinin metni
  nereye ilettiğini, nerede işlediğini ve sakladığını göremez.
- Adres yönlendirmesi model isteklerini taşır. CLI'ın kendi yan trafiği (güncelleme denetimi, hata raporu, kullanım
  istatistiği) varsayılan sağlayıcıya gitmeye devam edebilir; bunu CLI'ın kendi belgelerine göre kapatın.
- **Bütün roller** (hakemler, editör, düzeltici, bağımsız hakem) o yola bağlı olmalıdır: tek bir rol başka bir CLI
  kullanıyorsa metin oraya da gider.

Bu bölüm hukuki görüş değildir; kurumunuzun veri politikası ve sağlayıcının yazılı koşulları esastır.

## Sağlayıcı adresi değiştirildiğinde

Kabuğunuzda `ANTHROPIC_BASE_URL` tanımlıysa Claude Code'a verilen metin o adrese gider (ör. bir kurum ağ geçidi).
Panel bu durumda `doctor`, `adapters`, kurulum sihirbazı ve web arayüzünde
"Metin `<adres>` adresine gönderilir" yazar ve her turun başında bir not basar; turun `round.json` dosyasındaki
`conditions.endpoints` alanına da kaydeder. Yalnızca adresin ana makinesi gösterilir; adresteki kullanıcı bilgisi, yol
ve anahtar okunmaz ve yazılmaz. Antigravity ve Kimi Code için adres değişikliği algılanmaz.

**Codex `OPENAI_BASE_URL` değişkenini kullanmaz:** tanımlı olsa da metin o adrese değil OpenAI'a gider (Codex 0.180.0 ile
denendi). Panelin 0.13.6 ve önceki sürümleri bu durumda yanlış adresi gösteriyordu; `doctor` artık uyarır.

## Abonelik mi, API anahtarı mı?

Panel CLI'ları giriş yaptığınız hesapla (aboneliğinizle) çalıştırır. Kabuğunuzda bir API anahtarı (ör.
`ANTHROPIC_API_KEY`, `CODEX_API_KEY`) tanımlı olsa da araca verilmez; `doctor` anahtarın kullanılmadığını yazar.
Anahtarla çalışmak isterseniz yapılandırmaya [`pass_env`](kilavuz.md#yapılandırma) yazarsınız. O zaman çağrıların o
anahtardan ücretlendirileceği, metin gönderilmeden önceki onay ekranında, her turun başında, Ayarlar'da ve `doctor`
çıktısında yazar. Yalnızca değişkenin adı gösterilir, değeri hiçbir yerde yazılmaz.

## Görünmez karakterler

Bir metinde ekranda görünmeyen ama modellerin okuduğu karakterler bulunabilir: sıfır genişlikli boşluklar, yazının
yönünü değiştiren karakterler, gizli etiket karakterleri. Çoğu zaman kopyalarken istemeden gelirler; içlerine gizli bir
yönerge de saklanmış olabilir. Panel metni göndermeden önce bunları arar ve bulursa kaç tane olduğunu, adlarını ve satır
numaralarını gösterip sorar. Devam edebilir ya da durup metni temizleyebilirsiniz; panel metninizi kendiliğinden
değiştirmez. Onay yalnızca gösterilen metin içindir: metin değişirse yeniden sorulur.

- Metin, görev tanımı, kendi ölçütünüz ve kararlarınıza yazdıklarınız denetlenir. TheAIWorkers'ta görev metni, plan ve
  modellere giden dosyalar denetlenir; uyarı plan onayında ve her gönderim onayında görünür.
- Olağan kullanımlar uyarı vermez: dosya başındaki BOM, birleşik emojiler, Arapça, Farsça ve Hint dillerindeki
  birleştirme karakterleri, bölünmez boşluk.
- Komut satırında `--yes` bu uyarıyı da onaylanmış sayar; uyarı yine yazdırılır.
- Uyarı çıkmaması metnin güvenli olduğunu göstermez: görünür yazıyla verilmiş bir yönergeyi panel aramaz.

## Dikkat edilecekler

- Her sağlayıcının veri saklama, eğitimde kullanma ve otomatik (başsız) kullanım koşulları farklıdır ve aboneliğinize
  göre değişir. Bunları kendiniz okuyun. Panel bu koşullar hakkında bir güvence vermez.
- **Gönderilmemesi gereken veriler** (hasta verisi, müşteri bilgisi, gizli proje adları) için yapılandırmada
  `data_guard.patterns` tanımlayın (varsayılan liste boştur). Bu desenlerden biri geçen metin onayınız olmadan
  gönderilmez. Kimlik tablosuna benzeyen (çok sayıda uzun sayısal alan içeren, ör. müşteri numaraları) satırlar
  bulunan metin de onayınız olmadan gönderilmez; sıradan bir sayı tablosu da bu kurala uyabilir, onaylarsanız gider.
  Bütün roller bu bilgisayardaki yerel modeldeyse (Ollama) metin bilgisayardan çıkmadığı için bu denetim yapılmaz.
  Bu tarama bir yardımcıdır; kişisel veri ya da parola algılama sistemi değildir.
- Hata bildirirken ham çıktıları (raporlar, istemler, `raw/` klasörü) paylaşmayın: metninizin parçalarını içerirler.
  `theaipanel doctor --json` çıktısını paylaşmadan önce içindeki yolları gözden geçirin.
