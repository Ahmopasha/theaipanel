# Paneli ajan araçlarından kullanmak

(English: [en/agents.md](en/agents.md))

Panel dört ajan aracından kullanılabilir: Claude Code, Codex, Antigravity ve Kimi Code. Hiçbirine bağlı değildir;
komut satırı ve `theaipanel ui` her zaman aynen çalışır.

```bash
theaipanel entegre --goster                # yapılacakları gösterir, hiçbir şeyi değiştirmez
theaipanel entegre                         # kurulu araçların hepsine
theaipanel entegre --araclar codex,kimi    # yalnızca seçtikleriniz
```

Her araç için iki parça kurulur:

| Araç | Beceri dosyası | MCP kaydı | Kullanıcıya soru (elicitation) |
|---|---|---|---|
| Claude Code | `~/.claude/skills/theaipanel/SKILL.md` | `claude mcp add --scope user` | var |
| Codex | `~/.agents/skills/theaipanel/SKILL.md` | `codex mcp add` + `tool_timeout_sec = 900` | var |
| Antigravity | `~/.gemini/config/skills/theaipanel/SKILL.md` | `agy mcp add` | var |
| Kimi Code | `~/.agents/skills/theaipanel/SKILL.md` | `~/.kimi-code/mcp.json` | yok |

Denenen sürümler: Claude Code 2.1.328, Codex 0.170.0, Antigravity 1.5.24, Kimi Code 2.7.2. Konumlar araçların kendi
belgelerinden alındı; bir araç konumunu değiştirirse `--goster` çıktısıyla karşılaştırın.

## Kapı neden sizde kalır?

MCP sunucusu (`theaipanel mcp`) ajana sekiz araç verir: durum, brief şablonu, yeni çalışma, çalışma ayrıntısı,
incelemeyi başlatma, kapı kararı, devam ve bitirme. Metni sağlayıcılara gönderen, kota harcayan ya da karar kaydeden
araçlar (başlatma, karar, devam, bitirme) çalışmadan önce panel size aracın ekranında bir pencereyle sorar. Pencere
ajana araç olarak sunulmaz; aracın kendi ekranında size gösterilir. Kapı kararında ajanın önerisi ön seçili gelir; kaydedilen, pencerede sizin seçtiğinizdir.
Reddederseniz hiçbir şey gönderilmez.

- Pencere, kaydedilecek her alanı (eylem, önem, not, yazar bilgisi, yer) kesmeden gösterir. Ajanın önerdiği kendi
  maddeleri yalnızca siz işaretlerseniz eklenir. Soru pencereye sığmayacak kadar uzunsa kesilmez, reddedilir.
- Onay gösterilen içeriğe bağlıdır: başlatmada metin ve brief, devamda kaydedilen kararlar, bitirmede son taslak
  pencere açılmadan okunur; siz yanıtlayana kadar değişmişse işlem yapılmaz.
- Kapıdaki devam yalnızca o oturumda pencerede verdiğiniz kararlarla yapılır. Bir çalışma için aynı anda tek pencere
  açılır. Otomatik kapıyla başlatılmış bir çalışmaya ajandan devam edilmez.

Sınır: pencere yanıtını ajan aracı iletir; panel yanıtın gerçekten sizden geldiğini ayrıca doğrulayamaz. Kabuk
erişimi olan bir ajan `theaipanel` komutlarını da çalıştırabilir; beceri dosyası bunu yasaklar, ama bu bir yalıtım
değildir. Aynı nedenle, panelin kendi `works_dir` klasörüne kabukla bağlantı (symlink) koyan bir ajana karşı da koruma
yoktur. En sıkı denetim için kapı adımlarını kendiniz `theaipanel ui` üzerinden yapın.

Araç kullanıcıya soru soramıyorsa (bugün Kimi Code) bu dört araç çalışmaz ve ajan sizi `theaipanel ui`'ye ya da komut
satırına yönlendirir. Çalışma açmak, durumu okumak ve özetlemek yine ajandan yapılabilir.

MCP üzerinden başlayan çalışmada kapı yapılandırmada `auto` olsa bile elle kapılıdır.

## Çalışma klasörü kuralı

- Taslak yalnızca ajanın çalıştığı proje klasörünün içinden okunur; dışındaki bir yol reddedilir.
- Çalışmalar panelin kendi `works_dir` klasöründe durur; MCP sunucusu başka dosyaya dokunmaz.
- Hakem, editör ve revizör çağrıları her zamanki yalıtımla çalışır ([yalitim.md](yalitim.md)).

## Notlar

- İşler (inceleme, devam) arka planda yürür; ajan `panel_work` ile ilerlemeyi okur. Ajan oturumu kapanırsa açık pencereler
  reddedilmiş sayılır; süren iş yarıda kesilmez, bitip sonucunu yazar ve sunucu ondan sonra kapanır.
- Beceri dosyası MCP olmadan da çalışır: ajan aynı adımları `theaipanel` komutlarıyla yürütür ve kurallar aynıdır.
- `entegre` yalnızca beceri dosyası ve MCP kaydı yazar; anahtar ya da kimlik bilgisi yazmaz. Var olan kayıt `--force`
  olmadan değiştirilmez. Değiştirdiği her yapılandırma dosyasının (ve `--force` ile üzerine yazılan beceri dosyasının)
  önce `*.theaipanel-<tarih>.bak` adlı bir yedeğini alır; `--force` ile yenilenen kayıt eklenemezse eski yapılandırma
  yedekten geri yüklenir. Sembolik bağlantı olan yapılandırma dosyalarına dokunmaz.
