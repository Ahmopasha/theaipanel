# The AI Panel (VS Code eklentisi)

Bir taslağı (rapor, README, kılavuz, makale, tez bölümü) birbirinden yalıtılmış yapay zekâ hakemlerine inceletir.
Kararlar sizindir: panel önerir, siz kabul edersiniz. Bu eklenti panelin web arayüzünü **VS Code'un içinde** açar;
tarayıcı açılmaz, sohbet aracı (Copilot) gerekmez.

## Gerekenler

- `theaipanel` komutu, 0.12.1 ya da daha yenisi. Eklenti kendiliğinden bir şey kurmaz. Kurmak için kendi
  terminalinizde: `pipx install theaipanel`; güncellemek için: `pipx upgrade theaipanel`. Sonra rolleri ayarlayın:
  `theaipanel setup`.
- VS Code 1.101 ya da daha yenisi. Klasöre güvenmeniz gerekir: Kısıtlı Mod'da eklenti çalışmaz.

## Ne yapar

- **Yan çubuk:** soldaki panel simgesinde çalışmalarınız ve durumları (Çalışıyor, Karar bekliyor, Bitti …).
  Birine tıklayınca çalışmanın sayfası açılır.
- **Sağ tık:** bir `.md`, `.txt` ya da `.tex` dosyasına sağ tıklayıp **Panele incelet**. Dosyanın metni "Yeni çalışma"
  formuna konur; görev tanımını yazıp devam edersiniz. Siz onaylamadan hiçbir şey gönderilmez.
- **Karar ekranı VS Code sekmesinde:** panelin web arayüzü olduğu gibi bir VS Code sekmesinde açılır.
- **Durum çubuğu:** süren bir çalışma ya da sizi bekleyen bir karar varsa altta görünür.
- **MCP sunucusu:** panelin araçları VS Code sohbetine kendiliğinden tanıtılır. Sunucu başka bir yoldan
  (`theaipanel integrate`, Copilot eklentisi, `mcp.json`) zaten kayıtlıysa ikinci kez tanıtılmaz. Ayar:
  `theaipanel.mcpSunucusunuTanit`.

## Güvenlik

- Eklenti hiçbir modeli kendisi çalıştırmaz; her şeyi `theaipanel` komutuna yaptırır. Yalıtım kuralları aynen
  geçerlidir: her model yalnız kendi çalışma klasörüne erişir.
- Web arayüzü yalnız bu bilgisayarda (127.0.0.1) çalışır. Oturum anahtarı eklentinin kendi sürecinde kalır; VS Code
  sekmesi anahtarı hiç görmez, ağa doğrudan istek atamaz. İstekler eklentinin üzerinden gider; sunucunun güvenlik
  denetimleri (adres, kaynak, anahtar) gevşetilmedi.

## Ayarlar

| Ayar | Ne işe yarar |
|---|---|
| `theaipanel.komutYolu` | `theaipanel` komutunun tam yolu. Boşsa PATH'te ve olağan klasörlerde aranır. |
| `theaipanel.mcpSunucusunuTanit` | MCP sunucusunu VS Code sohbetine tanıtır (varsayılan: açık). |

Ayrıntı: [VS Code ile kullanım](https://github.com/Ahmopasha/theaipanel/blob/main/docs/vscode.md). Lisans: MIT.
