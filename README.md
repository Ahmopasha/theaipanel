# The AI Panel

Kendi CLI aboneliklerinizle çalışan, **çok modelli bir hakem paneli**. Bir metni (not, rehber, rapor, belge)
birden çok yapay zekâ modeline birbirinden habersiz inceletir, bulguları bir editör modeline birleştirtir,
onayladığınız düzeltmeleri bir revizör modeline uygulatır ve metin kabul edilene kadar turları sürdürür.

*A multi-model reviewer panel that runs on your own CLI subscriptions. [English below.](#english)*

> Durum: erken sürüm (0.1). macOS ve Linux; Windows deneysel.

## Ne yapar, ne yapmaz

- **Model sağlamaz.** Bilgisayarınızda kurulu ve giriş yapılmış CLI'ları (Claude Code, Codex, Antigravity,
  Kimi Code …) çağırır. Hesabınıza giriş yapmaz, kimlik dosyalarınızı okumaz, CLI'ları paketlemez, sunucusu yoktur.
- **Hakemler yalıtılmıştır.** Her çağrı yalnızca kendi dosyalarının bulunduğu taze bir klasörde, araçları kapalı
  olarak çalışır. Hakemler birbirinin istemini ve raporunu görmez; editör onları yalnızca A/B/C etiketleriyle görür.
  Ayrıntı: [docs/yalitim.md](docs/yalitim.md).
- **Karar sizindir.** Her turun sonunda bir kapı vardır: editörün planını okur, kabul/ret verirsiniz. Durma kuralı
  sağlanınca son kabulü de siz verirsiniz.

Marka adları yalnızca hangi CLI'ın desteklendiğini belirtmek için geçer; bu proje o şirketlerle ilişkili değildir.

## Kurulum ve ilk deneme

```bash
pipx install theaipanel
theaipanel init --sahte              # abonelik gerektirmeyen demo yapılandırması
theaipanel new yedek --vitrin        # hataları bilerek yerleştirilmiş örnek metin + cevap anahtarı
theaipanel review <tarih>_yedek --rubric genel
```

Sahte adaptör yalnızca akışı gösterir (tek bir yapay bulgu üretir). Vitrindeki 7 hatanın kaçının bulunduğunu görmek
için aynı örneği gerçek CLI'larla çalıştırıp `tur-01/editor.md`'yi `cevap-anahtari.md` ile karşılaştırın.

Gerçek CLI'larla: `theaipanel doctor` → `theaipanel setup --force` → `theaipanel preflight`.
Adım adım: [docs/hizli-baslangic.md](docs/hizli-baslangic.md).

## Web arayüzü

```bash
theaipanel ui
```

Tarayıcınızda yerel bir arayüz açar: çalışmaları listeler, karar kapısında her maddeye düğmeyle kabul/ret verirsiniz
(YAML düzenlemeden), işleri canlı izlersiniz, yeni çalışma açarsınız ve rolleri **Ayarlar** ekranından seçersiniz.
İnternette bir site değildir: sunucu yalnızca bu bilgisayardan (`127.0.0.1`) erişilebilir, her açılışta tek kullanımlık
bir anahtar üretir ve terminalde yazan adresi açmanızı ister. Komut satırı aynen çalışır; ikisi aynı dosyaları kullanır
ve aynı çalışmada aynı anda iş yapmaz (çalışma kilidi). Ayrıntı: [docs/web-arayuzu.md](docs/web-arayuzu.md).

## Ajan araçlarından kullanmak (Claude Code, Codex, Antigravity, Kimi Code)

```bash
theaipanel entegre          # kurulu araçlara beceri dosyası ve MCP sunucusu ekler (--goster: yalnızca göster)
```

Sonra aracınıza "bu metni panele inceletelim" diyebilirsiniz. Ajan çalışmayı açar, brief'i sizin söylediklerinizle
doldurur ve kapıda bulguları özetler. Metni sağlayıcılara göndermeden önce, her kapı kararında ve son kabulde panel
size **kendisi** sorar: soru aracın ekranında açılan bir pencerede gelir ve onu ajan değil siz yanıtlarsınız (MCP
elicitation). Ajanın önerisi ön seçili gelir; kaydedilen sizin seçtiğinizdir. Kimi Code bu pencereyi henüz
gösteremediği için orada inceleme başlatma, kapı kararları ve son kabul `theaipanel ui`'den verilir. Ayrıntı ve
araç başına durum: [docs/ajanlar.md](docs/ajanlar.md).

## Komutlar

| Komut | Ne yapar |
|---|---|
| `theaipanel setup [--on-ayar ekonomik\|dengeli\|titiz] [--yes] [--force]` | kurulu CLI'lardan rolleri seçip yapılandırmayı yazar |
| `theaipanel init [--sahte] [--force]` | örnek yapılandırma yazar |
| `theaipanel new <ad> [--metin dosya \| --ornek \| --vitrin]` | yeni çalışma klasörü açar (brief şablonuyla) |
| `theaipanel review <çalışma> --rubric <ölçüt>` | 1. turu çalıştırır, kapıda durur |
| `theaipanel continue <çalışma>` | kararlarınızı uygular, sonraki turu çalıştırır |
| `theaipanel brief <çalışma> <yeni-brief> --gerekce "..."` | brief'i yeni sürümle günceller |
| `theaipanel finish <çalışma>` | son kabulü verir ya da açık kayıtlarla bitirir |
| `theaipanel status <çalışma>` | özeti basar |
| `theaipanel holdout <çalışma> --ac/--kapat/--simdi` | son sınav hakemini yönetir |
| `theaipanel doctor [--json]` | model çağırmadan CLI kurulumunu, sürümleri, giriş durumunu ve rollerin hazırlığını denetler |
| `theaipanel adaptorler [--json]` | desteklenen CLI'ları, eforları ve veri notlarını listeler |
| `theaipanel ui [--port N] [--tarayici-yok]` | yerel web arayüzünü açar |
| `theaipanel entegre [--araclar claude,codex,agy,kimi] [--goster] [--force]` | ajan araçlarına beceri dosyası ve MCP sunucusu ekler |
| `theaipanel skill [--yaz klasör] [--force]` | beceri dosyasını (SKILL.md) basar ya da bir klasöre yazar |
| `theaipanel mcp` | paneli MCP sunucusu olarak çalıştırır (araçlar kendisi başlatır) |
| `theaipanel preflight` | her rol için kısa bir deneme çağrısı yapar (kota harcar) |
| `theaipanel dogrula` | gerçek yalıtım testlerini çalıştırır (kaynak deposundan; kota harcar) |

## Yapılandırma

- **Paket varsayılanları** kodla gelir (`src/theaipanel/veri/varsayilanlar.yaml`).
- **Sizin yapılandırmanız** `~/.config/theaipanel/config.yaml` (Windows'ta `%APPDATA%\theaipanel\config.yaml`;
  `THEAIPANEL_HOME` ile değiştirilebilir). Yazdığınız değerler varsayılanların üzerine geçer.
- CLI yolları yazılmazsa PATH'te aranır. Çalışmalar `works_dir` klasöründe durur (varsayılan `~/theaipanel-calismalar`).
- Kendi ölçütlerinizi `~/.config/theaipanel/olcutler/<ad>.md` olarak ekleyebilirsiniz.

## Dil / Language

Arayüz Türkçe ve İngilizce çalışır: `THEAIPANEL_LANG` (`tr` | `en`), yapılandırmada `ui_language` (`tr` | `en` |
`auto`), sonra sistem dili. Hakem ve editör raporlarının dili `report_language` ile seçilir; `en` seçilirse İngilizce
istem şablonları kullanılır (İngilizce ölçüt: `general`).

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

---

## English

**The AI Panel** has several AI models review a text independently, merges their findings through an editor model,
applies the fixes you approve through a reviser model, and repeats until the text is accepted. It uses the CLIs you
already have installed and logged in to (Claude Code, Codex, Antigravity, Kimi Code …): it provides no model, never
touches your credentials, and has no server.

```bash
pipx install theaipanel
theaipanel init --fake                # demo configuration, no subscription needed
theaipanel new backup --showcase      # a sample text with planted errors + answer key
theaipanel review <date>_backup --rubric general
```

The fake adapter only shows the flow (it produces one made-up finding); run the same sample with real CLIs and compare
`tur-01/editor.md` with `cevap-anahtari.md` to see how many of the 7 planted errors the panel finds.

Working in an agent tool? `theaipanel integrate` adds a skill and an MCP server to Claude Code, Codex, Antigravity and
Kimi Code. Ask the agent to have the panel review a text: before the text is sent, at every gate and at final acceptance
the panel asks you itself in a dialog the agent cannot answer (MCP elicitation). See
[docs/en/agents.md](docs/en/agents.md).

Prefer a browser? `theaipanel ui` opens a local web interface (reachable from this computer only) for the decision gate, live progress and settings. With real CLIs: `theaipanel doctor` → `theaipanel setup --force` → `theaipanel preflight`. Set `THEAIPANEL_LANG=en` (or
`ui_language: en`) for an English interface and `report_language: en` for English prompts and reports.
English aliases: `verify` (`dogrula`), `adapters` (`adaptorler`), `integrate` (`entegre`), `--tools`, `--dry-run`, `--write` (`--yaz`), `--text`, `--example`, `--showcase`, `--fake`,
`--preset economy|balanced|thorough`, `--reason`, `--confirm`, `--on/--off/--now`, `--verify-round`,
`--partial-reviewers`, `--brief-round`.

Docs: [Quickstart](docs/en/quickstart.md) · [Isolation model](docs/en/isolation.md) ·
[Data warning](docs/en/data-warning.md) · [Decision log and usage](docs/en/records.md) · [Using EVREN](docs/en/evren.md) · [Agent tools](docs/en/agents.md) · [Adding a CLI](docs/en/adding-a-cli.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

Brand names are used only to say which CLIs are supported; this project is not affiliated with those companies.
License: MIT.
