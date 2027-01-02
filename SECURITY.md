# Güvenlik / Security

Yalıtımı aşan bir durum (bir hakemin dosya yazabilmesi, çağrı klasörü dışını okuyabilmesi, ağa çıkabilmesi, istemlerin
başka bir modele sızması) ya da kimlik bilgisi/kişisel veri sızıntısı bulduysanız lütfen **herkese açık issue açmayın**.
GitHub'daki "Security → Report a vulnerability" (özel güvenlik bildirimi) yolunu kullanın.

If you find an isolation bypass (a reviewer writing files, reading outside its call folder, reaching the network, prompts
leaking to another model) or a credential/personal-data leak, please **do not open a public issue**. Use GitHub's
"Security → Report a vulnerability" (private advisory).

Bildirimde şunları yazın / Please include: CLI adı ve sürümü, `theaipanel doctor --json` (yollar gözden geçirilmiş),
yeniden üretme adımları, mümkünse `theaipanel verify` çıktısı. Metninizi paylaşmayın; bunun yerine yapay bir örnek kullanın.
CLI name and version, `theaipanel doctor --json` (with the paths reviewed), steps to reproduce, and the `theaipanel verify`
output if possible. Do not share your text; use a made-up sample instead.

## Tehdit modeli: neyi, kimden koruyoruz

The AI Panel ve TheAIWorkers tek kullanıcının kendi bilgisayarında çalışır; sunucuları yoktur. Bilgisayarın sahibine ve
onun hesabıyla çalışan programlara güvenilir. Metne, modellerin yanıtına, ajana ve başka web sitelerine
güvenilmez.

### Neyi koruyoruz

1. **Metniniz:** yalnızca onay verdiğiniz sağlayıcılara gider. Bütün roller yerel modeldeyse bilgisayardan çıkmaz.
2. **Öteki dosyalarınız:** modeller kendi çağrı klasörünün dışını okuyamaz, komut çalıştıramaz. Dosya
   yazabilen tek rol Claude Code düzelticisidir; o da yalnızca çağrı klasöründeki taslağı düzenler.
3. **Girişleriniz ve anahtarlarınız:** panel bunları kopyalamaz, kaydetmez, başka bir şirketin aracına vermez.
4. **Kararınız:** kabul, ret, son kabul ve yama onayı sizden gelir; onayladığınızdan farklı bir içerik gönderilmez,
   yazılmaz.
5. **Hakemlerin bağımsızlığı:** hiçbir hakem ötekinin istemini ya da raporunu görmez.
6. **Kotanız ve paranız:** siz istemeden çağrı yapılmaz, API anahtarınız kendiliğinden kullanılmaz.
7. **Yayımlanan paketler:** yayın yetkisi yalnızca yayın işindedir.

### Kimden, nasıl

| Kimden | Ne yapabilir | Önlem | Kodda yeri |
|---|---|---|---|
| Metne talimat gömen kişi | Modeli yönlendirmeye, bozuk Word dosyasıyla paneli zorlamaya çalışır | Modelin araçları kapalı ya da kısıtlıdır (araca göre: [yalıtım modeli](docs/yalitim.md)); metin "veri" diye işaretlenir; görünmez karakterler sorulur; Word'de boyut sınırı, makro ve DTD reddi | `adapters/*.py` `build`, `guard.py`, `gorunmez.py`, `word.py` |
| Yoldan çıkan model ya da sağlayıcısı | Dosya okumak, yazmak, ağa çıkmak, panele zararlı yanıt vermek ister | Boş ve geçici klasör; ortam değişkenleri izin listesiyle; yanıt şemayla denetlenir; listede olmayan dosya yazılmaz; süre ve çıktı sınırı | `adapters/base.py` `make_call_dir`, `arac_env`, `_metin_revizyonunu_uygula`, `_spawn` |
| Paneli kullanan ajan (MCP) | Sizin yerinize göndermek ya da karar vermek ister | Soru size gösterilir, yanıtı siz verirsiniz; onay gösterilen içeriğe bağlıdır; oturum anahtarı ajana verilmez; taslak yalnızca proje klasöründen okunur | `mcp_sunucu.py` `sor`, `onayla`, `_icerden_oku` |
| Tarayıcınızda açık başka site | Yerel arayüze istek atar | Yalnızca 127.0.0.1; oturum anahtarı; `Host` ve `Origin` denetimi; sıkı CSP; model yanıtı HTML olarak işlenmez | `ui/sunucu.py`, `workers/…/onay_sayfasi.py` |
| TheAIWorkers'ta işçi model | Depo dışına ya da gizli dosyaya yazdırmak ister | `.git`, gizli dosya, sembolik bağ ve depo dışı yol reddedilir; yazılan, onaylanan yamadır; kod ve test çalıştırılmaz | `workers/…/depo.py`, `hizmet.py` `uygula` |
| İndirilen yazılım | Değiştirilmiş bir dosya kurdurur | Onaysız kurulum yok; macOS'ta Ollama'nın imzası denetlenir | `yerel_model.py` |
| Depoya değişiklik öneren kişi | Yayın yetkisine ulaşmak ister | İş akışları salt okunur; eylemler sabit sürüme bağlı; yayın kimliği yalnızca yayın işinde | `.github/workflows/` |

### Açık sayılmayanlar

- Modelin metindeki bir talimata uyup **yanlış hüküm vermesi** (dosya, ağ ya da karar sınırı aşılmadıysa). Bu kesin
  önlenemez; kararı siz verirsiniz ([yalıtım modeli](docs/yalitim.md)).
- **Kabuk erişimi olan kötü niyetli bir ajanın** paneli komut satırından çalıştırması ya da soru penceresini sizin
  yerinize yanıtlayan bir ajan aracı. Panel dürüst bir ajanın sizi atlamasını önler.
- **Sağlayıcının** aldığı metinle ne yaptığı ([veri uyarısı](docs/veri-uyarisi.md)).
- `--yes`, `pass_env` ya da `ANTHROPIC_BASE_URL` gibi bir ayarla **sizin açtığınız** yol.

Bir CLI güncellemesi yalıtımı sessizce bozabilir; bu **açık sayılır**, lütfen bildirin. `theaipanel doctor`, kurulu
sürüm denenmemişse uyarır.

### Bir bildirim nasıl doğrulanır

Yalıtım için gerçek CLI ile `theaipanel verify`; arayüz ve MCP için çalışan programa atılan gerçek istek. Yalnızca kod
okuyarak yazılmış bir bulgu, çalıştırılıp görülene kadar doğrulanmış sayılmaz.

## Threat model (summary)

The AI Panel and TheAIWorkers run on one user's own computer and have no server. We trust the owner of the computer and
programs running under their account. We do not trust the text, model output, the driving agent or other web sites.

- **We protect:** the text (sent only to providers the user confirmed), the user's other files, CLI logins and API keys,
  the user's decisions, the reviewers' independence, quota and money, and the published packages.
- **From:** instructions embedded in the text, a misbehaving model or provider, an agent acting without the user, another
  web site reaching the local interface, a worker model writing outside the repository, tampered downloads, and pull
  requests reaching the release identity. The table above lists each control and where it lives in the code.
- **Not a vulnerability:** a model following an embedded instruction and giving a wrong verdict without crossing a file,
  network or decision boundary; a malicious agent that already has shell access, or an agent tool that answers the dialog
  for the user; what a provider does with the text; a path the user opened with `--yes`, `pass_env` or `ANTHROPIC_BASE_URL`.
- **Still a vulnerability:** a CLI update that silently breaks the isolation.
- **Validation:** run `theaipanel verify` with the real CLI for isolation, and send a real request to the running program
  for the interface and MCP. A finding from reading code alone is not confirmed until it has been run.
