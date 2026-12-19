# Katkı / Contributing

Türkçe ve İngilizce katkılar memnuniyetle karşılanır. / Contributions in Turkish or English are welcome.

## Geliştirme ortamı / Development setup

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m unittest discover -s tests -t .
```

Çevrimdışı testler gerçek CLI çağırmaz ve abonelik gerektirmez. / Offline tests call no real CLI and need no subscription.

## Kurallar / Rules

- Kullanıcıya görünen metinler doğru Türkçe harflerle ve [kullanım kılavuzundaki](docs/kilavuz.md#dil-ve-platformlar) terim sözlüğüyle yazılır: `dil._("Türkçe", "English")`.
  İngilizce yarı yalnızca ajan araçlarına (MCP) dönen yanıtlarda kullanılır. Modele giden metinler `dil.istem(...)` ile yazılır.
- Yalıtımı zayıflatan bir değişiklik (araç açmak, çağrı klasörüne dosya eklemek, ortam değişkeni aktarmak) gerçek
  yalıtım testleri (`theaipanel verify`) olmadan kabul edilmez. / Changes that weaken isolation need the real
  isolation tests.
- Yeni bir CLI: [docs/yeni-cli.md](docs/yeni-cli.md).
- Hata bildirirken ham çıktı paylaşmayın (metninizi içerir). / Do not share raw outputs in issues (they contain your text).
- Yalnızca bir izlenim ya da öneri mi? Tek soruluk «İlk izlenim» formunu kullanın; kurulum gerekmez. / Just an impression or a
  suggestion? Use the one-question "First impression" form; no installation needed.
