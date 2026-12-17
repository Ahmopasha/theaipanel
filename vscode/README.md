# VS Code eklentileri (geliştirme)

İki ayrı eklenti: `theaipanel/` (The AI Panel) ve `theaiworkers/` (TheAIWorkers). Ortak kod `ortak/` içinde; derleme
her eklentiye kendi kopyasını koyar. Kullanıcı belgesi: [docs/vscode.md](../docs/vscode.md).

```bash
cd vscode
npm ci                 # geliştirme araçları (esbuild, TypeScript, VS Code türleri, sınama ve paketleme araçları)
npm run denetle        # TypeScript tür denetimi
npm test               # birim sınamaları (VS Code gerekmez)
npm run test:vscode    # gerçek VS Code içinde sınama (kurulu VS Code; yoksa indirir). Python: ../.venv
npm run paketle        # dist/theaipanel-0.1.0.vsix ve dist/theaiworkers-0.1.0.vsix
```

Kurallar: arayüz metinleri Türkçe ve sade; eklenti tarayıcı açmaz, hiçbir şeyi kendiliğinden kurmaz, hiçbir modeli
kendisi çalıştırmaz. Web arayüzü sekmede açılır; `/api` istekleri sekmeden eklentiye, eklentiden 127.0.0.1'e oturum
anahtarıyla gider. Sunucunun Host/Origin/anahtar denetimleri değiştirilmez.
