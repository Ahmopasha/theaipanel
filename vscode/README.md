# VS Code eklentileri (geliştirme)

İki ayrı eklenti: `theaipanel/` (The AI Panel) ve `theaiworkers/` (TheAIWorkers). Ortak kod `ortak/` içinde; derleme
her eklentiye kendi kopyasını koyar. Kullanıcı belgesi: [docs/vscode.md](../docs/vscode.md).

```bash
cd vscode
npm ci --ignore-scripts   # geliştirme araçları (esbuild, TypeScript, VS Code türleri, sınama ve paketleme araçları)
npm run denetle        # TypeScript tür denetimi
npm test               # birim sınamaları (VS Code gerekmez)
npm run test:vscode    # gerçek VS Code içinde sınama (kurulu VS Code; yoksa indirir). Python: ../.venv
npm run paketle        # dist/theaipanel-0.1.0.vsix ve dist/theaiworkers-0.1.0.vsix
```

## Yayın

Her eklenti kendi etiketiyle yayımlanır: `eklenti-theaipanel-v<sürüm>` ya da `eklenti-theaiworkers-v<sürüm>`
(sürüm, eklentinin `package.json` dosyasındakiyle aynı olmalı). Etiket push edilince
`.github/workflows/yayin-vscode.yml` eklentiyi derler, sınar, paketler; VS Code Marketplace'e ve Open VSX'e yükler.
Gerçek VS Code içindeki sınama (`npm run test:vscode`) ekran istediği için etiketten önce Mac'te koşulur.
İş akışları paketleri `--ignore-scripts` ile kurar: bir bağımlılığın kurulum betiği, yayın yetkisi olan işte çalışmaz.
`esbuild`, `vsce` ve `ovsx` bu betikler olmadan çalışır; yalnızca `vsce`'nin imza araçları (kullanılmıyor) çalışmaz.

Kimlik doğrulama anahtarsızdır (Trusted Publishing, GitHub OIDC): depoda mağaza anahtarı tutulmaz. Marketplace'te
publisher'ın **Trusted Publishing** sekmesine ve open-vsx.org'da **Settings > Trusted Publishers** sayfasına bu depo,
`yayin-vscode.yml` ve ortam adı (`vscode-marketplace`, `open-vsx`) yazılır. Open VSX'te kayıt eklenti başınadır ve
ancak eklentinin yayında bir sürümü varken açılabilir; yeni bir eklentinin ilk sürümü bu yüzden elle, erişim
belirteciyle yüklenir. Marketplace işi, depo gizli anahtarı `VSCE_PAT` tanımlanırsa onu kullanır (yedek yol).

Kurallar: arayüz metinleri Türkçe ve sade; eklenti tarayıcı açmaz, hiçbir şeyi kendiliğinden kurmaz, hiçbir modeli
kendisi çalıştırmaz. Web arayüzü sekmede açılır; `/api` istekleri sekmeden eklentiye, eklentiden 127.0.0.1'e oturum
anahtarıyla gider. Sunucunun Host/Origin/anahtar denetimleri değiştirilmez.
