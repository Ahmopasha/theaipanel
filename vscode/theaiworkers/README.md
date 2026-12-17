# TheAIWorkers (VS Code eklentisi)

Bir kod görevini bölümlere ayırıp yalıtılmış yapay zekâ işçilerine yaptırır; önerilen yamayı ve risk notlarını
sunar. Bu eklenti görevleri VS Code'un yan çubuğunda gösterir, onayları VS Code sekmesinde alır ve yamayı **VS Code'un
kendi fark görünümünde** gösterir. Tarayıcı açılmaz, sohbet aracı (Copilot) gerekmez.

Panel kod ya da test çalıştırmaz, commit ve push yapmaz. İki onay kapısı vardır: ekip planı (Kapı 1) ve yamanın
çalışma ağacına yazılması (Kapı 2). Onayları yalnız siz verirsiniz.

## Gerekenler

- `theaiworkers` komutu, 0.1.3 ya da daha yenisi (`theaipanel` ile birlikte gelir). Eklenti kendiliğinden bir şey
  kurmaz. Kurmak için kendi terminalinizde: `pipx install theaiworkers`; güncellemek için:
  `pipx upgrade theaiworkers`.
- VS Code 1.101 ya da daha yenisi. Klasöre güvenmeniz gerekir: Kısıtlı Mod'da eklenti çalışmaz.

## Akış

1. **Ekibe görev olarak ver:** gezginde değişecek dosyaları seçip sağ tıklayın. Başlık ve açıklama sorulur.
2. **Bölme ve plan:** görevin üzerinde sağ tık. **Yöneticiye böldür** komutu terminale yazar; Enter'a basınca
   gönderilecekleri gösterir ve onayınızı sorar. **Ekip planı ver** bir plan dosyasını (YAML ya da JSON) kaydeder.
   İsterseniz bu adımları VS Code sohbetinde de yapabilirsiniz.
3. **Kapı 1:** yan çubuktaki **Onaylar** düğmesi onay sayfasını VS Code sekmesinde açar. Planı orada onaylarsınız.
4. **Çalıştır:** onaylı planın işçileri ve danışmanı çalışır; ilerleme bildirimde, ayrıntı Çıktı panelinde.
5. **Yamayı göster:** önerilen değişiklik VS Code'un fark görünümünde açılır. Sol taraf plan onayındaki hâl, sağ
   taraf işçilerin önerisi; ikisi de salt okunurdur. Danışmanın risk notları ayrıca gösterilir.
6. **Kapı 2:** Onaylar sekmesinde "Dosyaları çalışma ağacına yaz". Testleri ve commit'i siz yaparsınız.

## Güvenlik

- Eklenti hiçbir modeli kendisi çalıştırmaz ve hiçbir onayı kendisi vermez; her şeyi `theaiworkers` komutuna
  yaptırır. Yalıtım kuralları aynen geçerlidir.
- Onay sayfası yalnız bu bilgisayarda (127.0.0.1) çalışır. Oturum anahtarı eklentinin kendi sürecinde kalır; VS Code
  sekmesi anahtarı hiç görmez, ağa doğrudan istek atamaz. Sunucunun güvenlik denetimleri gevşetilmedi.

## Ayarlar

| Ayar | Ne işe yarar |
|---|---|
| `theaiworkers.komutYolu` | `theaiworkers` komutunun tam yolu. Boşsa PATH'te ve olağan klasörlerde aranır. |
| `theaiworkers.mcpSunucusunuTanit` | MCP sunucusunu VS Code sohbetine tanıtır (varsayılan: açık). |

Ayrıntı: [VS Code ile kullanım](https://github.com/Ahmopasha/theaipanel/blob/main/docs/vscode.md). Lisans: MIT.
