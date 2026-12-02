# Karar günlüğü ve kullanım özeti

(English: [en/records.md](en/records.md))

## Karar günlüğü (`gunluk.jsonl`)

Her çalışma klasöründe, yalnızca sona ekleme yapılan bir günlük tutulur. Şunlar kaydedilir: çalışmanın başlaması, her
turun başlaması, kapıdaki kararların kaydedilmesi (web arayüzü) ve uygulanması (kabul/ret edilen kayıtlar,
`decisions.yaml`'ın sha256'sı), brief güncellemeleri, son sınav hakeminin açılıp kapanması, son kabulün istenmesi ve
verilmesi, bitiş ve kullanım sınırının aşılması. Her kayıt zamanı, turu ve **kaynağı** (komut satırı ya da web
arayüzü) taşır.

- `theaipanel status <çalışma>` son 10 kaydı gösterir; web arayüzünde çalışmanın **Karar günlüğü** sekmesi vardır.
- Her kayıt bir öncekinin sha256 özetini taşır. Aradan bir kayıt silinir ya da değiştirilirse `status` ve arayüz
  zincirin hangi kayıtta kırıldığını söyler. Bu kurcalamayı engellemez (dosya sizindir), görünür kılar.
- Web arayüzünden kaydedilen ayarlar yapılandırma klasöründeki `ayar-gunlugu.jsonl` dosyasına (değişen alan adlarıyla)
  eklenir.
- Günlük hiçbir model çağrısına gönderilmez.

## Kullanım özeti (`kullanim.jsonl`)

Her model çağrısı denemesi çalışma klasöründeki `kullanim.jsonl` dosyasına eklenir: rol, tur, CLI, model, süre ve
CLI'ın bildirdiği token sayıları. `summary.md` (web arayüzünde **Özet** sekmesi) toplamı ve tur başına dökümü gösterir.

- Token = girdi + çıktı, CLI nasıl bildiriyorsa. Önbellekten okunan girdi ayrı gösterilir. Token bildirmeyen CLI'ların
  çağrıları sayılır ama toplama girmez (özet bunu ayrıca yazar).
- Abonelikle çalışan CLI'lar gerçek maliyeti bildirmez. Claude Code'un bildirdiği tutar yalnızca "CLI'ın tahmini"
  olarak gösterilir; aboneliğinizde faturanız değildir.

## Kullanım sınırları (`limits`)

Yapılandırmada çalışma başına sınır tanımlayabilirsiniz (varsayılan kapalı):

```yaml
limits:
  calls_per_work: 60          # model çağrısı (yeniden denemeler dahil)
  tokens_per_work: 2000000    # girdi + çıktı token'ı
```

- Sınırın %80'i dolunca her turun başında uyarı basılır.
- Sınır dolunca panel **sonraki çağrıyı yapmaz**: o adım başarısız sayılır, iş durur ve günlüğe `kota_asildi` yazılır.
  Sürdürmek için sınırı yükseltin ya da bu seferlik `theaipanel continue <çalışma> --sinir-asimi` kullanın.
- Paralel çalışan hakemler aynı anda denetlendiği için bir tur sınırı birkaç çağrı aşabilir.

## Paylaşırken

`gunluk.jsonl`, `kullanim.jsonl` ve `round.json`, sağlayıcı adresi değiştirilmişse o adresin ana makine adını
(ör. kurum içi ağ geçidi) içerir. Çalışma klasörünü paylaşmadan önce bunu göz önünde bulundurun.
