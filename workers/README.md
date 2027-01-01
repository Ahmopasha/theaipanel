# TheAIWorkers

Bir kod görevini bölümlere ayırıp her bölümü yalıtılmış bir işçi modele yaptırır; isteğe bağlı bir danışman model
birleşik yamayı risk açısından okur. The AI Panel'in kardeş ürünüdür ve panelin çekirdeğini (adaptörler, yalıtım,
veri koruma, kullanım kaydı, MCP sunucusu) kullanır.

- **Kod çalıştırmaz.** İşçiler araç kullanamaz; dosyaların içeriği istemde gider, yanıt olarak dosyaların tam yeni
  hâli gelir. Panel test çalıştırmaz, commit ve push yapmaz. Testleri siz ya da masaüstü programınız kendi kum
  havuzunda çalıştırır.
- **İki onay kapısı.** Kapı 1: ekip planı (bölümler, her bölümün "bu olunca bitti" ölçütü, roller, modeller, görev
  tanımları, riskler, tahmini çağrı sayısı). Kapı 2: yama ve danışmanın notları; uygulayın, bir bölümü notla düzelttirin
  ya da reddedin.
- **Danışman hesap verir.** Danışman yedi risk türünün her biri için (dosya silme, ağ, gizli bilgi, kod çalıştırma,
  kapsam dışı değişiklik, gereksiz değişiklik, hata) "bulundu", "baktı, bulmadı" ya da "bakamadı" der ve her bölümün ölçütünün
  karşılanıp karşılanmadığını yazar. Eksik bıraktığı tür varsa yanıtı geçersiz sayılır ve yeniden istenir. Bu,
  danışmanın kendi beyanıdır, kanıt değildir: yamayı yine siz okuyun ve testleri çalıştırın.
- **Görünmez karakter uyarısı.** Görev metninde, planda ya da modellere gidecek dosyalarda ekranda görünmeyen ama modellerin
  okuduğu karakterler varsa onay ekranı adlarını, sayısını ve satırlarını yazar.
- **Onay gösterilene bağlıdır.** Onaydan sonra plan, dosyalar ya da yama değiştiyse işlem yapılmaz.
- **Depoya yalnız uygulamada yazılır.** Plandaki dosyalardan biri (yamada değişmeyen ama işçiye gösterilen dosyalar
  dahil) plan onaylandıktan sonra çalışma ağacında değiştiyse hiçbir dosya yazılmaz. Yazılan içerik, onay
  ekranında gösterilen yamanın kendisidir: görev klasöründeki kopyalar kayıtlı özetleriyle doğrulanır, yama aynı
  içeriklerden yeniden üretilip onaylananla karşılaştırılır.
- **Yarım kalan uygulama gizlenmez.** İlk yazmadan önce kurtarma kaydı tutulur. Yazma yarıda kalırsa görev hangi
  dosyaların değiştiğini gösterir; uygulamayı yeniden onaylayıp kalanları yazabilir ya da `theaiworkers rollback`
  ile yazılanları geri alabilirsiniz (sonradan elle değiştirdiğiniz dosyaya dokunulmaz). Bu durumda görev
  reddedilemez.
- **Satır sonları korunur.** CRLF bir dosya CRLF kalır.

## Kurulum

```bash
pipx install theaiworkers
```

theaipanel 0.15.0 ya da daha yenisi gerekir; birlikte kurulur. Güncellemek için `theaiworkers update` (ya da
`theaipanel update`; ikisi aynı işi yapar): iki paketi, eklentileri ve `integrate` kopyalarını birlikte günceller. İki paketin uyumunu panelin çekirdek sürümü (`CEKIRDEK_SURUMU`) belirler: uyumsuz bir panelle `theaiworkers` açılışta durur ve ikisini birlikte güncellemenizi söyler.

Beceri Agensi'de de ücretsiz listeleniyor: [TheAIWorkers: Multi-Model Code Team](https://www.agensi.io/skills/theaiworkers-multi-model-code-team) (program ayrıca kurulur).

Eklenti olarak (theaipanel eklentisinden ayrı kurulur; her uygulama için adım adım:
[uygulamalar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md)):

| Araç | Eklentiyi kurmak |
|---|---|
| Claude Code | `/plugin marketplace add Ahmopasha/theaipanel`, sonra `/plugin install theaiworkers@ahmopasha` |
| Claude masaüstü (terminalsiz) | **Plugins** sayfası → **Add** → **Add marketplace** → `Ahmopasha/theaipanel` → TheAIWorkers'ın yanındaki **+** |
| Codex (ChatGPT masaüstü uygulamasının Codex bölümü) | `codex plugin marketplace add Ahmopasha/theaipanel` ve `codex plugin add theaiworkers@ahmopasha` |
| Antigravity (Gemini masaüstü uygulamasının Antigravity bölümü) | `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin-workers` (git kurulu olmalı) |
| VS Code | `"chat.plugins.marketplaces": ["Ahmopasha/theaipanel"]` ayarı, sonra sohbetin eklenti listesinden `theaiworkers` |
| Kimi Code | bir oturumda `/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin-workers` |

Eklenti yerine yalnız MCP kaydı ve beceri dosyası için: `theaiworkers integrate` (araçları sorar; `--tools
claude,codex,vscode`, `--dry-run`). Geri almak `theaiworkers uninstall`, durum ve çift kayıt uyarıları
`theaiworkers doctor`. Aynı araçta eklentiyle `integrate`'i birlikte kullanmayın: `integrate` eklenti kurmaz (beceri ve MCP kaydı aracın Plugins sayfasında görünmez) ve theaiworkers o araçta zaten eklenti olarak kuruluysa aracı atlar (theaipanel 0.13.3 ve sonrası kuruluyken).

VS Code'da onaylar (Kapı 1 ve Kapı 2) sohbetteki soru kartıyla gelir: «Vazgeç» ya da eylemin adı («Ekip planını
onayla», «Dosyaları çalışma ağacına yaz»). Yalnız eylemin adı onay sayılır; kart kapanır ya da gösterilemezse adım
durur, tarayıcıda onay sayfası açılmaz.

## Kullanım

```bash
theaiworkers new giris-duzelt --repo . --title "Giriş hatası" --file src/giris.py --file tests/test_giris.py
theaiworkers split 2026-12-15_giris-duzelt --tool claude      # isteğe bağlı: yönetici bölümlere ayırır
theaiworkers plan 2026-12-15_giris-duzelt ekip.yaml          # planı denetler, uyarıları gösterir
theaiworkers approve 2026-12-15_giris-duzelt                 # Kapı 1
theaiworkers run 2026-12-15_giris-duzelt
theaiworkers show 2026-12-15_giris-duzelt                    # yama ve risk notları
theaiworkers apply 2026-12-15_giris-duzelt                   # Kapı 2 (ya da revise / reject)
theaiworkers rollback 2026-12-15_giris-duzelt                # yalnız uygulama yarıda kaldıysa
```

Şimdilik her işçi yalnız kendi bölümünün dosyalarını görür ve bölümler sırayla çalışır; bir bölümün başka bir
bölümün dosyasını salt okunur görmesi (bağlam dosyaları) ve bölümler arası sıra 0.2.0'da gelecek.

Ekip planı örneği (`ekip.yaml`):

```yaml
yol: a                      # a: ekibi siz verdiniz · b: birlikte kurduk · c: masaüstü programı tasarladı
bolumler:
  - id: B1
    baslik: Giriş denetimi
    aciklama: Boş parolada açık bir hata ver.
    dosyalar: [src/giris.py]
    olcut: Boş parola girilince açık bir hata iletisi çıkar.      # bu olunca bitti (isteğe bağlı, önerilir)
    riskler: [Eski istemciler boş parolayı "misafir" sayıyor olabilir]
  - id: B2
    baslik: Test
    aciklama: Boş parola için test yaz.
    dosyalar: [tests/test_giris.py]
    olcut: Boş parolanın reddedildiğini denetleyen bir test var.
ekip:
  isciler:
    - {arac: codex, gorev: Python geliştiricisi, bolumler: [B1, B2]}
  danisman: {arac: claude, gorev: Güvenlik açısından oku}
test_onerisi: python -m unittest tests.test_giris
```

Masaüstü programlarında (Claude Code, Codex, Antigravity, Kimi) eklenti klasörü `plugin-workers/` MCP araçlarını
(`workers_*`) ve beceriyi verir. Onaylar sunucunun kendi penceresinden gelir; pencere gösteremeyen Kimi'de onay
sayfası açılır, Antigravity pencereyi göstermezse `theaiworkers ui` komutunu kendi terminalinizde çalıştırın.

Görevler `~/theaiworkers-gorevler` klasöründe tutulur (`THEAIWORKERS_DIR` ya da
panelin yapılandırmasında `workers.dir` ile değiştirilebilir). Her görev klasöründe plan, onaylar, taban ve aday
dosyalar, `sonuc.patch`, karma zincirli günlük ve kullanım kaydı bulunur.
