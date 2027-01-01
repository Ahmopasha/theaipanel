# The AI Panel

> *In English:* [README.en.md](https://github.com/Ahmopasha/theaipanel/blob/main/README.en.md)

Bir metni birkaç yapay zekâ modeline okuttunuz. İkisi aynı sorunu farklı sözlerle anlattı, biri metninizde geçmeyen
bir cümleyi eleştirdi; hangisinin haklı olduğunu ayıklamak size kaldı. **The AI Panel bu işi düzene sokar:** metni
modellere birbirinden habersiz inceletir, benzer bulguları tek maddede toplar, alıntıları metninizle karşılaştırır ve
her değişikliğin kararını size bırakır. Hangi önerilerin düzelticiye gideceğini siz belirlersiniz. Düzeltici ek
değişiklikler yapabilir; son kabulden önce ilk metinle son taslağı karşılaştırabilir ve metni düzenleyebilirsiniz.

![Karar adımından bir kart: P-03 · I-003, kritik. Editör, iki hakemin önerdiği find -mtime komutunu neden plana almadığını gerekçesinde yazıyor; altında düzenlenebilir «Yapılacak iş» alanı ile Kabul ve Ret düğmeleri](https://raw.githubusercontent.com/Ahmopasha/theaipanel/main/docs/img/karar-karti-gercek.png)

*Karar adımından bir kart. Görüntü gerçek modellerle yapılmış bir incelemedendir ([ölçümün](https://github.com/Ahmopasha/theaipanel/blob/main/docs/tek-model-ve-panel.md)
ilk koşusu, pakette gelen yedekleme örneği): beş hakemden dördü yanıt verdi, editör dokuz madde önerdi. Bu maddede
editör, iki hakemin önerdiği bir komutu neden plana almadığını yazıyor. Siz seçmeden hiçbir madde uygulanmaz.*

[![Ahmopasha/theaipanel MCP server](https://glama.ai/mcp/servers/Ahmopasha/theaipanel/badges/score.svg)](https://glama.ai/mcp/servers/Ahmopasha/theaipanel)
[![Listed on mcpservers.org](https://mcpservers.org/badge.svg)](https://mcpservers.org/servers/ahmopasha/theaipanel)
[![Listed in agentic-awesome-skills](https://img.shields.io/badge/Listed%20in-agentic--awesome--skills-blue)](https://github.com/sickn33/agentic-awesome-skills/tree/main/skills/the-ai-panel)

> Durum: erken sürüm. Panelin bütün iletileri, raporları ve web arayüzü Türkçedir; yalnızca komut ve seçenek adları İngilizcedir. macOS ve Linux; Windows deneysel.

## İki dakikada deneyin (abonelik gerekmez)

```bash
pipx install theaipanel
theaipanel demo        # örnek bir metni deneme aracıyla inceletir, karar adımını tarayıcınızda açar
```

Ayar ve hesap gerekmez; örnek çalışma gerçek model çağırmaz, hiçbir yere veri göndermez ve genel ayarlarınıza
dokunmaz. Arayüz yalnızca bu bilgisayardan açılır. Deneme aracı akışı gösterir, önceden yazılmış bulgular üretir: iki hakem aynı sorunda önemde ayrışır, biri metinde
olmayan bir cümleyi alıntılar ve panel bunu işaretler, editör bulguları birleştirir. Bir maddeyi kabul, birini ret
edin: deneme aracında son metinde yalnızca kabul ettiğiniz değişir. Gerçek modellerin ne bulduğu bir sonraki
başlıktadır.
`pipx` yoksa ve adım adım anlatım için: [hızlı başlangıç](https://github.com/Ahmopasha/theaipanel/blob/main/docs/hizli-baslangic.md).

## Gerçek modellerle ölçtük: panel ne katıyor, ne katmıyor?

İçine bilerek hata konmuş iki metni (7 ve 13 sorun) gerçek modellerle üçer kez incelettik. Sonuç bir reklam değil:

- **Güçlü tek model zaten çoğunu buluyor.** Claude, Codex ve Gemini kısa örnekte 7 sorunun 7'sini, zor örnekte 13
  sorunun 12'sini ya da 13'ünü tek başına buldu. Panel bu sayıyı belirgin biçimde artırmadı.
- **Panelin kattığı.** Zor örnekte bir sorunu yalnızca bir model gördü; öteki ikisinden biriyle tek başına çalışan
  yazar onu kaçırırdı. Anahtarda olmayan ek bulgular hakemden hakeme değişti. Editör, hakemlerin bulduğu gerçek
  sorunların hiçbirini elemedi. Kısa örnekte hakemlerin önerdiği, yeni alınmış yedeği de silebilecek bir temizlik
  komutunu üç koşunun üçünde plandan çıkardı (yukarıdaki kart o koşulardan biridir).
- **Panelin kötü olduğu yer.** Zor örneğin bir koşusunda editör hatalı bir öneriyi denetlemeden plana aldı ve son
  metne yeni bir hata girdi. Editörün süzgeci işe yarıyor ama güvence değil.
- **Bedeli.** Bir inceleme için 1 yerine 5 model çağrısı ve güçlü tek hakemin yaklaşık 1,5 ile 3 katı süre.
- **Küçük yerel model tek başına yetmedi.** qwen3:14b 7 sorunun 2 ya da 3'ünü, 13 sorunun en çok 1'ini buldu; kritik
  sorunların hiçbirini bulamadı.

Kısacası güçlü bir modelle çalışan biri için fark küçük ve pahalı, zayıf bir modelle çalışan biri için büyük.
Bulguları tek planda toplamanın ve kararı yazara bırakmanın yazara ne kazandırdığı ölçülmedi: deneyde karar veren
bir insan yoktu. Ölçüm küçüktür (iki metin, üçer koşu, tek değerlendirici). Tablolar, sınırlar ve ham kayıtlar:
[Tek model mi, panel mi?](https://github.com/Ahmopasha/theaipanel/blob/main/docs/tek-model-ve-panel.md)

**Daha zor bir ölçüm (1 Ocak 2027):** altı metinden bilgi sildik; modeller yalnızca yazılı hatayı değil, eksik bilgiyi
de bulmalıydı. Güçlü tek model 60 sorunun %92 ile %97'sini buldu; iki farklı model birlikte ortalama %96, üç farklı
model %98. Aynı modele üç kez sormak ortalama %94'te kaldı, ama en iyi model üç okumada hepsini buldu. Kısa ve basit bir
metinde tek hakem yetebilir; bunun için bir hazır ayar var. Sayılar ve sınırlar:
[Eksik bilgiyi kim fark ediyor?](https://github.com/Ahmopasha/theaipanel/blob/main/docs/eksik-bilgi-olcumu.md)

## İlk izleniminizi merak ediyoruz

Kurmadan da yanıtlayabilirsiniz: **ilk nerede duraksadınız, orada ne görmeyi bekliyordunuz?** Tek cümle yeter.
[İlk izleniminizi yazın](https://github.com/Ahmopasha/theaipanel/issues/new?template=ilk-izlenim.yml) (tek soruluk
form; GitHub hesabı ister). Kendi metninizi, raporları ya da komut çıktılarını paylaşmayın. Hata bildirmek için ayrı
bir [hata formu](https://github.com/Ahmopasha/theaipanel/issues/new?template=hata.yml) var. Soru sormak ya da bir fikri
konuşmak için [Tartışmalar](https://github.com/Ahmopasha/theaipanel/discussions) bölümü açık.

## Bir bakışta

| | |
|---|---|
| **Model sağlamaz.** | Bilgisayarınızda kurulu ve giriş yapılmış CLI'ları (Claude Code, Codex, Antigravity, Kimi Code …) ya da bilgisayarınızda çalışan Ollama'daki yerel modelleri çağırır. Hesabınıza giriş yapmaz, kimlik dosyalarınızı okumaz, CLI'ları ve modelleri paketlemez, sunucusu yoktur. |
| **Hakemler yalıtılmıştır.** | Her çağrı yalnızca kendi dosyalarının bulunduğu taze bir klasörde, araçları kapalı olarak çalışır. Hakemler birbirinin istemini ve raporunu görmez; editör onları yalnızca A/B/C etiketleriyle görür. Ayrıntı: [docs/yalitim.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/yalitim.md). |
| **Karar sizindir.** | Her turun sonunda bir karar adımı vardır: editörün planını okur, kabul/ret verirsiniz. Durma kuralı sağlanınca son kabulü de siz verirsiniz. |

Hangi yapay zekâ araçlarıyla çalışır ve metin nereye gider:

| Araç | Panel nasıl çağırır | Metnin gittiği yer |
|---|---|---|
| Claude Code | kurulu CLI, aboneliğinizle | Anthropic |
| Codex | kurulu CLI, aboneliğinizle | OpenAI |
| Antigravity | kurulu CLI, aboneliğinizle | Google |
| Kimi Code | kurulu CLI, aboneliğinizle | Moonshot AI |
| Ollama (yerel model) | bu bilgisayardaki Ollama, abonelik gerekmez | Bilgisayarınızdan çıkmaz |

Ayrıntı ve kurum ağ geçitleri: [docs/veri-uyarisi.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/veri-uyarisi.md).

Marka adları yalnızca hangi CLI'ın desteklendiğini belirtmek için geçer; bu proje o şirketlerle ilişkili değildir.

## Nasıl çalışır?

Kendi CLI aboneliklerinizle çalışan, **çok modelli bir hakem paneli**. Bir metni (not, rehber, rapor, belge)
birden çok yapay zekâ modeline birbirinden habersiz inceletir, bulguları bir editör modeline birleştirtir,
onayladığınız düzeltmeleri bir düzeltici modele uygulatır ve metin kabul edilene kadar turları sürdürür.

Gerçek CLI'larla: `theaipanel doctor` → `theaipanel setup --force` → `theaipanel preflight`.
Adım adım: [docs/hizli-baslangic.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/hizli-baslangic.md).

## Devamı: kullanım kılavuzu

Bu sayfa ilk bakış içindir. Ayrıntılar [kullanım kılavuzundadır](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md):

| Konu | Kılavuzdaki bölüm |
|---|---|
| Vitrin örneği, gerçek CLI'larla ilk deneme, güncelleme (`theaipanel update`) | [Kurulum ve ilk deneme](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#kurulum-ve-ilk-deneme) |
| Tarayıcıdaki arayüz adım adım, ekran görüntüleri, «Kim ne yaptı» raporu | [Web arayüzü](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#web-arayüzü) |
| Paneli kullandığınız uygulamaya eklemek, adım adım | [Claude](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md#claude) · [ChatGPT (Codex)](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md#chatgpt-codex) · [Gemini (Antigravity)](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md#gemini-antigravity) · [Kimi Code](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md#kimi-code) · [Kimi](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md#kimi) · [VS Code](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md#vs-code) |
| Claude Code, Codex, Antigravity, Kimi içinden kullanmak: terminalden `integrate` ile, masaüstü uygulamasından eklenti olarak | [Ajan araçlarından kullanmak](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#ajan-araçlarından-kullanmak-beceri-skill-ve-mcp) |
| VS Code eklentileri ve Copilot sohbeti | [VS Code](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#vs-code) |
| Aboneliksiz, bilgisayarınızda çalışan modeller | [Yerel modeller (Ollama)](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#yerel-modeller-ollama) |
| Bütün komutlar ve seçenekleri | [Komutlar](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#komutlar) |
| Ayar dosyası, kendi ölçütleriniz, çalışma başına ayarlar | [Yapılandırma](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#yapılandırma) |
| Dil, terimler, Windows | [Dil ve platformlar](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#dil-ve-platformlar) |
| Panelin yazdığı yerler ve kaldırma | [Bilgisayarınızda kapladığı yer](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md#bilgisayarınızda-kapladığı-yer) |

Kardeş araç TheAIWorkers (kod görevini yalıtılmış işçi modellere bölümler hâlinde yaptırır) ayrı kurulur:
[workers/README.md](https://github.com/Ahmopasha/theaipanel/blob/main/workers/README.md).

## Belgeler

- [Hızlı başlangıç](https://github.com/Ahmopasha/theaipanel/blob/main/docs/hizli-baslangic.md) · [Kullanım kılavuzu](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md) · [Tek model mi, panel mi? (ölçüm)](https://github.com/Ahmopasha/theaipanel/blob/main/docs/tek-model-ve-panel.md) · [Yalıtım modeli](https://github.com/Ahmopasha/theaipanel/blob/main/docs/yalitim.md) · [Veri uyarısı](https://github.com/Ahmopasha/theaipanel/blob/main/docs/veri-uyarisi.md) ·
  [Karar günlüğü ve kullanım](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kayitlar.md) · [Ajan araçlarından kullanmak](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md) ·
  [Web arayüzü](https://github.com/Ahmopasha/theaipanel/blob/main/docs/web-arayuzu.md) · [VS Code](https://github.com/Ahmopasha/theaipanel/blob/main/docs/vscode.md) · [Bütün komutlar](https://github.com/Ahmopasha/theaipanel/blob/main/docs/komutlar.md) · [Yeni bir CLI eklemek](https://github.com/Ahmopasha/theaipanel/blob/main/docs/yeni-cli.md)
- [Katkı](https://github.com/Ahmopasha/theaipanel/blob/main/CONTRIBUTING.md) · [Güvenlik](https://github.com/Ahmopasha/theaipanel/blob/main/SECURITY.md) · [Sürüm notları](https://github.com/Ahmopasha/theaipanel/blob/main/CHANGELOG.md) · [English](https://github.com/Ahmopasha/theaipanel/blob/main/README.en.md)

## Lisans

MIT. Ayrıntı: [LICENSE](https://github.com/Ahmopasha/theaipanel/blob/main/LICENSE). Web arayüzündeki Inter yazı tipi
SIL Open Font License 1.1 ile dağıtılır; lisans metni paketin içindedir
([OFL.txt](https://github.com/Ahmopasha/theaipanel/blob/main/src/theaipanel/ui/static/yazi/OFL.txt)).
