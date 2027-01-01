# VS Code ile kullanım

The AI Panel ve TheAIWorkers VS Code'da iki yoldan kullanılabilir. İkisi birbirini dışlamaz:

1. **VS Code eklentileri (sohbetsiz):** yan çubuk, sağ tık komutları, panelin arayüzü ve TheAIWorkers onayları VS Code
   sekmesinde, yama VS Code'un fark görünümünde. Copilot ya da başka bir sohbet aracı gerekmez.
2. **VS Code sohbeti (MCP):** Copilot sohbetinde "bu taslağı panele incelet" dersiniz; onaylar sohbetteki soru
   kartıyla gelir. Kurulumu: [kullanım kılavuzunun VS Code bölümü](kilavuz.md#vs-code).

Her iki yolda da tarayıcı açılmaz.

## Eklentiler

İki ayrı eklenti vardır; hangisini isterseniz onu kurarsınız:

| Eklenti | Ne yapar | Gereken komut |
|---|---|---|
| **The AI Panel** | Taslakları hakem paneline inceletir | `theaipanel` 0.12.1+ |
| **TheAIWorkers** | Kod görevini işçi modellere yaptırır, yamayı gösterir | `theaiworkers` 0.1.3+ |

Eklentiler kendiliğinden bir şey kurmaz. Komut yoksa ya da eskiyse bunu Türkçe söyler ve kurma adımını gösterir:

```bash
pipx install theaipanel
```

```bash
pipx install theaiworkers
```

Eklentiler VS Code Marketplace'te ve Open VSX'te (VSCodium, Cursor gibi düzenleyiciler için) yayımlanır.
VS Code'da Uzantılar görünümünde (Cmd+Shift+X / Ctrl+Shift+X) **The AI Panel** ya da **TheAIWorkers** diye arayıp
yayıncısı `ahmopasha` olanı kurun; ya da komutla:

```bash
code --install-extension ahmopasha.theaipanel
```

```bash
code --install-extension ahmopasha.theaiworkers
```

`.vsix` dosyasından da kurulabilir: Uzantılar görünümünün `…` menüsü > **Install from VSIX…** ve dosyayı seçin.

### The AI Panel eklentisi

- **Yan çubuk:** soldaki panel simgesi. Çalışmalar durumlarıyla listelenir (Çalışıyor, Karar bekliyor, Bitti …);
  birine tıklayınca sayfası açılır. Üstteki düğmeler: Yeni çalışma, Paneli aç, Yenile.
- **Panele incelet:** bir `.md`, `.txt` ya da `.tex` dosyasına (gezginde ya da düzenleyicide) sağ tıklayın. Dosyanın
  metni Yeni çalışma formuna konur; kaydedilmemiş değişiklikler de alınır. Görev tanımını yazıp devam edersiniz.
  Siz onaylamadan hiçbir şey gönderilmez.
- **Arayüz VS Code sekmesinde:** panelin web arayüzünün kendisi. Kararlar, son kabul, Kim ne yaptı, Yerel modeller
  hepsi burada. "Kim ne yaptı" görselini indirince VS Code'un kaydetme penceresi açılır.
- **Durum çubuğu:** süren bir çalışma ya da sizi bekleyen bir karar varsa altta görünür; tıklayınca arayüz açılır.

### TheAIWorkers eklentisi

1. **Ekibe görev olarak ver:** gezginde değişecek dosyaları seçip sağ tıklayın. Başlık ve açıklama sorulur.
2. **Yöneticiye böldür** (görevin üzerinde sağ tık): komut VS Code terminaline yazılır ama çalıştırılmaz. Enter'a
   bastığınızda gönderilecekleri gösterir ve onayınızı sorar.
3. **Ekip planı ver:** bir plan dosyası (YAML ya da JSON) seçersiniz; plan denetlenip kaydedilir.
4. **Onaylar** (yan çubuğun üstündeki düğme): onay sayfası VS Code sekmesinde açılır. Kapı 1 (ekip planı) ve Kapı 2
   (yamayı çalışma ağacına yazma) burada, sizin tıklamanızla verilir.
5. **Çalıştır:** onaylı planın işçileri ve danışmanı çalışır. İlerleme bildirimde, ayrıntı Çıktı panelinde
   (TheAIWorkers). İptal ederseniz aynı komut kaldığı yerden sürdürür.
6. **Yamayı fark görünümünde göster:** her dosya VS Code'un yan yana fark görünümünde. Sol taraf plan onayındaki hâl,
   sağ taraf işçilerin önerisi; ikisi de salt okunurdur (görev klasöründeki kopyalar düzenlenip onay bozulmasın).
   "Danışmanın notları" düğmesi risk notlarını, yedi risk türünün hesabını ve bölüm ölçütlerini açar (danışmanın
   kendi beyanıdır, kanıt değildir).

Panel kod ya da test çalıştırmaz, commit ve push yapmaz. Testleri ve commit'i siz yaparsınız.

### MCP sunucusunu tanıtma

İki eklenti de kendi MCP sunucusunu VS Code sohbetine tanıtır; `mcp.json` ile uğraşmanız gerekmez. Sunucu VS
Code'a başka bir yoldan zaten kayıtlıysa (`theaipanel integrate --tools vscode`, Copilot eklentisi ya da elle
`mcp.json`) eklenti ikinci kez tanıtmaz, çünkü araçlar sohbette iki kez görünürdü. Kapatmak için ayar:
`theaipanel.mcpSunucusunuTanit` ya da `theaiworkers.mcpSunucusunuTanit`.

### Ayarlar

| Ayar | Ne işe yarar |
|---|---|
| `theaipanel.komutYolu`, `theaiworkers.komutYolu` | Komutun tam yolu. Boşsa PATH'te ve olağan klasörlerde (`~/.local/bin`, `/opt/homebrew/bin`, `/usr/local/bin`) aranır. Verilen yol geçersizse başka bir program seçilmez. |
| `theaipanel.mcpSunucusunuTanit`, `theaiworkers.mcpSunucusunuTanit` | MCP sunucusunu sohbete tanıtır (varsayılan: açık). |

## Güvenlik

- Eklentiler hiçbir modeli kendileri çalıştırmaz ve hiçbir onayı kendileri vermez. Her şeyi `theaipanel` ve
  `theaiworkers` komutlarına yaptırırlar; yalıtım kuralları ([yalitim.md](yalitim.md)) aynen geçerlidir.
- Kısıtlı Mod'da (güvenilmeyen klasör) eklentiler çalışmaz.
- Arayüz sunucusu yalnız bu bilgisayarda (127.0.0.1) çalışır ve eklenti tarafından
  `ui --json-ready --parent-stdin` ile başlatılır. VS Code kapanınca sunucu süren işi bitirip kendisi kapanır.
- **Oturum anahtarı sekmeye girmez.** VS Code sekmesi (webview) ağa doğrudan istek atamaz (sıkı CSP); arayüzün
  `/api` istekleri sekmeden eklentiye ileti olarak gelir. Eklenti yalnız `/api/` altındaki adreslere ve bilinen
  yöntemlere izin verir, isteği 127.0.0.1'e oturum anahtarıyla ve sunucunun beklediği aynı kaynak başlığıyla
  gönderir. Sunucunun Host, Origin ve anahtar denetimleri değiştirilmedi: başka bir kaynaktan gelen istek yine
  reddedilir.

## Geliştirme

Eklentilerin kaynağı depodaki `vscode/` klasöründe; derleme ve sınama adımları:
[vscode/README.md](../vscode/README.md).
