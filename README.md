# The AI Panel

Kendi CLI aboneliklerinizle çalışan, **çok modelli bir hakem paneli**. Bir metni (not, rehber, rapor, belge)
birden çok yapay zekâ modeline birbirinden habersiz inceletir, bulguları bir editör modeline birleştirtir,
onayladığınız düzeltmeleri bir düzeltici modele uygulatır ve metin kabul edilene kadar turları sürdürür.

> Durum: erken sürüm (0.6). Panelin bütün iletileri, raporları ve web arayüzü Türkçedir; yalnızca komut ve seçenek adları İngilizcedir. macOS ve Linux; Windows deneysel.

## Ne yapar, ne yapmaz

- **Model sağlamaz.** Bilgisayarınızda kurulu ve giriş yapılmış CLI'ları (Claude Code, Codex, Antigravity,
  Kimi Code …) çağırır. Hesabınıza giriş yapmaz, kimlik dosyalarınızı okumaz, CLI'ları paketlemez, sunucusu yoktur.
- **Hakemler yalıtılmıştır.** Her çağrı yalnızca kendi dosyalarının bulunduğu taze bir klasörde, araçları kapalı
  olarak çalışır. Hakemler birbirinin istemini ve raporunu görmez; editör onları yalnızca A/B/C etiketleriyle görür.
  Ayrıntı: [docs/yalitim.md](docs/yalitim.md).
- **Karar sizindir.** Her turun sonunda bir karar adımı vardır: editörün planını okur, kabul/ret verirsiniz. Durma kuralı
  sağlanınca son kabulü de siz verirsiniz.

Marka adları yalnızca hangi CLI'ın desteklendiğini belirtmek için geçer; bu proje o şirketlerle ilişkili değildir.

## Kurulum ve ilk deneme

```bash
pipx install theaipanel
theaipanel init --fake              # abonelik gerektirmeyen demo yapılandırması
theaipanel new yedek --showcase        # hataları bilerek yerleştirilmiş örnek metin + cevap anahtarı
theaipanel review <tarih>_yedek --rubric genel
```

Sahte yapay zekâ aracı (`--fake`) yalnızca akışı gösterir (tek bir yapay bulgu üretir). Vitrindeki 7 hatanın kaçının bulunduğunu görmek
için aynı örneği gerçek CLI'larla çalıştırıp `tur-01/editor.md`'yi `cevap-anahtari.md` ile karşılaştırın.

Gerçek CLI'larla: `theaipanel doctor` → `theaipanel setup --force` → `theaipanel preflight`.
Adım adım: [docs/hizli-baslangic.md](docs/hizli-baslangic.md).

## Web arayüzü

```bash
theaipanel ui
```

Tarayıcınızda yerel bir arayüz açar: çalışmaları listeler, karar adımında her maddeye düğmeyle kabul/ret verirsiniz
(YAML düzenlemeden), işleri canlı izlersiniz, yeni çalışma açarsınız ve rolleri **Ayarlar** ekranından seçersiniz.
İnternette bir site değildir: sunucu yalnızca bu bilgisayardan (`127.0.0.1`) erişilebilir, her açılışta tek kullanımlık
bir anahtar üretir ve terminalde yazan adresi açmanızı ister. Komut satırı aynen çalışır; ikisi aynı dosyaları kullanır
ve aynı çalışmada aynı anda iş yapmaz (çalışma kilidi). Ayrıntı: [docs/web-arayuzu.md](docs/web-arayuzu.md).

## Ajan araçlarından kullanmak (Claude Code, Codex, Antigravity, Kimi Code)

```bash
theaipanel integrate          # kurulu araçlara beceri dosyası ve MCP sunucusu ekler (--dry-run: yalnızca göster)
```

Sonra aracınıza "bu metni panele inceletelim" diyebilirsiniz. Ajan çalışmayı açar, görev tanımını sizin söylediklerinizle
doldurur ve karar adımında bulguları özetler. Metni sağlayıcılara göndermeden önce, her karar adımında ve son kabulde panel
size **kendisi** sorar: soru aracın ekranında açılan bir pencerede gelir ve onu ajan değil siz yanıtlarsınız (MCP
elicitation). Ajanın önerisi ön seçili gelir; kaydedilen sizin seçtiğinizdir. Kimi Code bu pencereyi henüz
gösteremediği için orada inceleme başlatma, karar adımı ve son kabul `theaipanel ui`'den verilir. Ayrıntı ve
araç başına durum: [docs/ajanlar.md](docs/ajanlar.md).

## Komutlar

| Komut | Ne yapar |
|---|---|
| `theaipanel setup [--preset economy\|balanced\|thorough] [--yes] [--force]` | kurulu yapay zekâ araçlarından rolleri seçip ayar dosyasını yazar (hazır ayar: az kullanım, dengeli, titiz) |
| `theaipanel init [--fake] [--force]` | örnek yapılandırma yazar |
| `theaipanel new <ad> [--text dosya \| --example \| --showcase]` | yeni çalışma klasörü açar (görev tanımı şablonuyla) |
| `theaipanel review <çalışma> --rubric <ölçüt>` | 1. turu çalıştırır, karar adımında durur |
| `theaipanel continue <çalışma>` | kararlarınızı uygular, sonraki turu çalıştırır |
| `theaipanel brief <çalışma> <yeni-dosya> --reason "..."` | görev tanımını yeni sürümle günceller |
| `theaipanel finish <çalışma>` | son kabulü verir ya da açık maddelerle bitirir |
| `theaipanel status <çalışma>` | özeti basar |
| `theaipanel holdout <çalışma> --on/--off/--now` | bağımsız hakemi açar, kapatır ya da hemen çalıştırır |
| `theaipanel doctor [--json]` | model çağırmadan CLI kurulumunu, sürümleri, giriş durumunu ve rollerin hazırlığını denetler |
| `theaipanel adapters [--json]` | desteklenen yapay zekâ araçlarını, çaba düzeylerini ve veri notlarını listeler |
| `theaipanel ui [--port N] [--no-browser]` | yerel web arayüzünü açar |
| `theaipanel integrate [--tools claude,codex,agy,kimi] [--dry-run] [--force]` | ajan araçlarına beceri dosyası ve MCP sunucusu ekler |
| `theaipanel skill [--write klasör] [--force]` | beceri dosyasını (SKILL.md) basar ya da bir klasöre yazar |
| `theaipanel mcp` | paneli MCP sunucusu olarak çalıştırır (araçlar kendisi başlatır) |
| `theaipanel preflight` | her rol için kısa bir deneme çağrısı yapar (kullanım hakkı harcar) |
| `theaipanel verify` | gerçek yalıtım testlerini çalıştırır (kullanım hakkı harcar) |

## Yapılandırma

- **Paket varsayılanları** kodla gelir (`src/theaipanel/veri/varsayilanlar.yaml`).
- **Sizin yapılandırmanız** `~/.config/theaipanel/config.yaml` (Windows'ta `%APPDATA%\theaipanel\config.yaml`;
  `THEAIPANEL_HOME` ile değiştirilebilir). Yazdığınız değerler varsayılanların üzerine geçer.
- CLI yolları yazılmazsa PATH'te aranır. Çalışmalar `works_dir` klasöründe durur (varsayılan `~/theaipanel-calismalar`).
- Kendi ölçütlerinizi `~/.config/theaipanel/olcutler/<ad>.md` olarak ekleyebilirsiniz.

## Dil

Panel her zaman Türkçe konuşur: terminal iletileri, `--help`, raporlar, istemler ve web arayüzü Türkçedir. Komut ve
seçenek adları (`review`, `continue`, `--rubric` …) İngilizcedir. Eski Türkçe komut adları (`dogrula`, `adaptorler` …)
gizli takma ad olarak çalışmaya devam eder. Eski `ui_language`, `report_language` ayarları ve `THEAIPANEL_LANG`
değişkeni yok sayılır. Ajan araçlarına (MCP) dönen yanıtlar İngilizcedir; size açılan soru pencereleri Türkçedir.

Belgelerde kullanılan terimler: **görev tanımı** (brief), **değerlendirme ölçütü** (rubric), **karar adımı** (gate),
**madde listesi** (ledger), **düzeltici** (reviser), **bağımsız hakem** (holdout), **yapay zekâ aracı** (adapter),
**çaba düzeyi** (effort), **hazır ayar** (preset), **kullanım hakkı** (quota).

## Platformlar

macOS ve Linux desteklenir. Windows deneysel: süreç yönetimi ve yollar Windows'a uyarlandı ama gerçek CLI yalıtım
testleri Windows'ta henüz çalıştırılmadı. Windows'ta `agy` ve `kimi` istemi argümanla alır (sınır 30.000 bayt);
`.cmd/.bat` ikililerine argümanla istem verilmez (`cmd.exe` istemdeki karakterleri komut sayabilir): `agy` istemi
`prompt.md` üzerinden verir, `kimi` `.exe` ister.

## Belgeler

- [Hızlı başlangıç](docs/hizli-baslangic.md) · [Yalıtım modeli](docs/yalitim.md) · [Veri uyarısı](docs/veri-uyarisi.md) ·
  [Karar günlüğü ve kullanım](docs/kayitlar.md) · [EVREN'i hakem olarak kullanmak](docs/evren.md) · [Ajan araçlarından kullanmak](docs/ajanlar.md) ·
  [Yeni bir CLI eklemek](docs/yeni-cli.md)
- [Katkı](CONTRIBUTING.md) · [Güvenlik](SECURITY.md) · [Sürüm notları](CHANGELOG.md)

## Lisans

MIT. Ayrıntı: [LICENSE](LICENSE).

