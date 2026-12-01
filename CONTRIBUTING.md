# Katkı / Contributing

Türkçe ve İngilizce katkılar memnuniyetle karşılanır. / Contributions in Turkish or English are welcome.

## Geliştirme ortamı / Development setup

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m unittest discover -s tests -t .
```

Çevrimdışı testler gerçek CLI çağırmaz ve abonelik gerektirmez. / Offline tests call no real CLI and need no subscription.

## Kurallar / Rules

- Kullanıcıya görünen her metin iki dillidir: `dil._("Türkçe", "English")`. Modele giden metinler `dil.istem(...)`
  ile yazılır. / Every user-facing string is bilingual via `dil._(...)`; text sent to models uses `dil.istem(...)`.
- Yalıtımı zayıflatan bir değişiklik (araç açmak, çağrı klasörüne dosya eklemek, ortam değişkeni aktarmak) gerçek
  yalıtım testleri (`theaipanel dogrula`) olmadan kabul edilmez. / Changes that weaken isolation need the real
  isolation tests.
- Yeni bir CLI: [docs/yeni-cli.md](docs/yeni-cli.md) / [docs/en/adding-a-cli.md](docs/en/adding-a-cli.md).
- Hata bildirirken ham çıktı paylaşmayın (metninizi içerir). / Do not share raw outputs in issues (they contain your text).
