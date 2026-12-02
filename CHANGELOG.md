# Sürüm notları / Changelog

Biçim: [Keep a Changelog](https://keepachangelog.com/). Sürüm numaraları [SemVer](https://semver.org/) izler.

## [0.2.2] - 2026-12-03

### Eklendi / Added
- Metnin gittiği adres: `ANTHROPIC_BASE_URL` / `OPENAI_BASE_URL` tanımlıysa `doctor`, `adaptorler`, kurulum, web
  arayüzü ve tur kaydı metnin o adrese gittiğini söyler (yalnızca ana makine; anahtar asla). / Endpoint visibility
  when the provider address is overridden.
- Karar günlüğü: her çalışmada yalnızca ekleme yapılan `gunluk.jsonl` (kaynak: komut satırı / arayüz, sha256 zinciri);
  `status` ve arayüzde "Karar günlüğü" sekmesi. / Append-only decision log with a hash chain.
- Kullanım özeti (`kullanim.jsonl`, `summary.md`) ve isteğe bağlı `limits` (çalışma başına çağrı/token; %80 uyarı,
  aşımda durur; `continue --sinir-asimi`). / Usage summary and optional per-work limits.

## [0.2.1] - 2026-12-02

### Değişti / Changed
- Ayarlar: her rolde ve her CLI'da model açılır listesi; modelin adındaki efor (Gemini) efor seçicisini kilitler;
  hakem kimliği silik örnek; kaydetme sonucu sayfanın üstünde ve terminalde. / Settings: model lists for every role,
  model-embedded effort locks the selector, placeholder reviewer id, visible save result.
- "Nasıl çalışır?" rehberi. / "How it works" guide.
- Tasarım turu: `DESIGN.md` (tasarım kuralları) ve arayüzün buna göre cilalanması — okunaklılık, boşluk ritmi, odak ve
  seçim renkleri, durum rozetleri, telefon genişliği. / Design pass: `DESIGN.md` and a polished interface.
- Erişim reddinde gerçek neden (oturum anahtarı / Origin) gösterilir ve terminale yazılır; iş günlüğünde komut satırı
  yönergeleri gösterilmez. / Clear 403 reasons; CLI instructions hidden from the job log.

## [0.2.0] - 2026-12-02

### Eklendi / Added
- `theaipanel ui`: yerel web arayüzü — çalışmalar, düğmeli karar kapısı, canlı iş günlüğü, yeni çalışma, ayarlar.
  / Local web interface: works, decision gate with buttons, live job log, new work, settings.
- Çalışma kilidi: komut satırı ve arayüz aynı çalışmada aynı anda iş yapmaz. / Per-work lock shared by CLI and UI.

### Değişti / Changed
- CI: macOS testleri haftalık ve elle; push'ta Linux ve deneysel Windows. / macOS CI weekly and on demand.

## [0.1.0] - 2026-12-01

İlk yayın. / First release.

### Eklendi / Added
- Yalıtılmış hakemler, A/B/C anonimliği, bulgu defteri, karar kapısı, durma kuralı ve son kabulle çok modelli
  inceleme döngüsü (Claude Code, Codex, Antigravity, Kimi Code adaptörleri). / Multi-model review loop with isolated
  reviewers, anonymity, a finding ledger, a decision gate, a stopping rule and final acceptance.
- `theaipanel setup` kurulum sihirbazı (ön ayarlar, önerilen güçlü modeller, çağrı tahmini), `doctor`, `adaptorler`,
  `preflight`, `dogrula`. / Setup wizard, doctor, adapters catalog, preflight and real isolation tests.
- Sahte (demo) adaptör ve hataları bilerek yerleştirilmiş vitrin örneği. / Fake adapter and a showcase sample.
- Türkçe ve İngilizce arayüz, raporlar ve istem şablonları. / Turkish and English interface, reports and prompts.
- macOS ve Linux; deneysel Windows desteği. / macOS and Linux; experimental Windows.
- Doğrulanmış CLI sürümleri: claude 2.1.328, codex 0.170.0, agy 1.5.20, kimi 2.7.2.
