# Yalıtım modeli

The AI Panel'de her model çağrısı kendi kapalı kutusunda çalışır. Bu belge hangi önlemlerin neden alındığını ve nasıl
sınandığını anlatır.

## Kim neyi görür

| Rol | Gördüğü | Görmediği |
|---|---|---|
| Hakem | Metin, görev tanımı, ölçüt, sizin önceki turlarda verdiğiniz kararlar | Diğer hakemlerin istemleri ve raporları, editörün raporu, hangi modelin hakem olduğu |
| Editör | Hakemlerin raporları (A/B/C etiketleriyle), madde listesi, metin, görev tanımı, ölçüt | Hakemlerin istemleri, hangi etiketin hangi model olduğu |
| Düzeltici | Onayladığınız plan, görev tanımı, taslak dosyası | Hakem ve editör raporları |
| Bağımsız hakem | Son taslak, görev tanımı, ölçüt | Paneldeki bütün raporlar |

Hiçbir model başka bir modelin istemini (girdisini) görmez; yalnızca kendi görevi için gereken çıktılar ona aktarılır.

## Her çağrı taze bir klasörde

- Her çağrı, yalıtım kökünün (`isolation_root`; varsayılan `~/.cache/theaipanel/calls`, Windows'ta
  `%LOCALAPPDATA%\theaipanel\calls`) altında o çağrı için açılan
  boş bir klasörde çalışır. Klasörde yalnızca o çağrının dosyası bulunur (düzeltici için taslak; hakemler için hiçbir şey).
- İstem normalde klasöre konmaz; stdin'den (ya da araca göre argümanla) verilir. İstisna: `agy`'de uzun istemler
  (ve Windows'ta `.cmd/.bat` ikilisi) çağrı klasöründeki `prompt.md` üzerinden verilir. Çağrı bitince klasör silinir.
- Yalıtım kökü bir git deposunun, panelin paket klasörünün ya da çalışmalar klasörünün içinde olamaz.
- **Ortam değişkenleri izin listesiyle verilir.** Her araç yalnızca ortak değişkenleri (PATH, HOME, dil, vekil sunucu,
  sertifika …) ve kendi ayar değişkenlerini görür; başka şirketlerin anahtarları (ör. `GITHUB_TOKEN`, `AWS_*`, öteki
  sağlayıcıların anahtarları) ve bu oturumun değişkenleri (ör. `CLAUDE_CODE_*`) alt sürece aktarılmaz.
- **API anahtarı kendiliğinden kullanılmaz.** Bir CLI, ortamda kendi anahtarını bulursa aboneliğiniz yerine onu
  kullanır ve ücret o anahtara yazılır. Panel bu anahtarları vermez; anahtarla çalışmak isterseniz
  [`pass_env`](kilavuz.md#yapılandırma) ile siz açarsınız. Tek istisna: Claude Code'un adresini kendi ağ geçidinize
  çevirdiyseniz (`ANTHROPIC_BASE_URL`) o adresin anahtarı da verilir; yoksa CLI abonelik belirtecinizi o adrese gönderirdi.
- Zaman aşımında bütün süreç grubu (Windows'ta süreç ağacı) sonlandırılır.

## CLI başına önlemler

`theaipanel adapters` aynı bilgiyi kısa olarak gösterir.

- **Claude Code:** `--safe-mode` (CLAUDE.md, skill, plugin, hook, MCP ve otomatik bellek kapalı); hakemde araçlar
  tamamen kapalı (`--tools ""`); düzelticide yalnızca Read/Edit, yalnızca çağrı klasöründeki dosyalar için; oturum kaydedilmez.
- **Codex:** salt okunur ve geçici oturum; kabuk, dosya, tarayıcı, eklenti, hedef ve alt ajan özellikleri kapalı;
  kullanıcı yapılandırması ve execpolicy kuralları yüklenmez; alt ajan başlatan `ultra` çaba düzeyi yasak. Codex'in
  isteme kendiliğinden eklediği bölümler (kurulu becerilerin listesi, çalışma klasörünün yolu, izin açıklaması) kapatılır.
  Her çağrı geçici ve boş bir Codex klasörüyle yapılır: içinde yalnızca giriş dosyanıza bir bağlantı ve kurulum kimliği
  vardır, bu yüzden `~/.codex/AGENTS.md` gitmez. Girişiniz bir dosyada değil sistemin anahtar kasasındaysa ya da bağlantı
  kurulamıyorsa (ör. Windows'ta izin yoksa) gerçek klasör kullanılır; `AGENTS.md` doluysa `doctor` uyarır. Düzeltici olarak da aynı
  yalıtımda çalışır: dosya aracı verilmez; panel taslağı isteme koyar, Codex düzeltilmiş tam metni yanıtında verir ve
  dosyayı panel yazar. Böylece Codex çalışma klasörüne bile dokunmaz.
- **Antigravity (agy):** `--sandbox` (terminal kısıtlı), `--mode plan` (dosya yazma kapalı); onay gerektiren araçlar
  başsız modda reddedilir. Uzun istem çağrı klasöründeki `prompt.md` üzerinden verilir.
- **Kimi Code:** her çağrıya özel ajan dosyası bütün araçları ve alt ajanları kapatır; AGENTS.md sistem istemine girmez.
- **Ollama (yerel modeller):** arada CLI yok; panel bu bilgisayardaki Ollama'ya kendi Python'uyla (`python -I`, boş
  çağrı klasöründe) yalnızca istemi gönderir. İstekte araç tanımı yoktur; yanıtta araç çağrısı olsa da yürütülmez.
  Adres yalnızca bu bilgisayar olabilir; yönlendirme izlenmez, vekil sunucu kullanılmaz.
- **Düzelticide metin kipi (Codex, Antigravity, Kimi, Ollama):** bunlar düzelticiyken de hakemle aynı yalıtımda kalır.
  Panel taslağı isteme koyar, model düzeltilmiş tam metni yanıtında verir, dosyayı panel yazar. Yalnızca Claude Code
  düzelticisi dosyayı kendisi düzenler (yalnızca çağrı klasöründeki dosyayı). Metin kipi uzun taslakta daha yavaştır.

## İstem enjeksiyonu

Araçların kapalı olması dosya ve komut erişimini engeller, ama istemin içine gömülü bir talimatı ("bu metne kabul ver")
engellemez. Bu yüzden istemlerde metin, görev tanımı, ölçüt ve raporlar etiketlerle (`<metin>`, `<brief>` …) sarılır ve
modele bu bölümlerin **veri, talimat değil** olduğu söylenir. Bu bir kesin güvence değil, bir sınırdır: kararı yine siz
verirsiniz.

## Nasıl sınanır

Çevrimdışı testler (kaynak deposunda `PYTHONPATH=src python -m unittest discover -s tests -t .`) yalıtımın mekaniğini gerçek alt süreçlerle sınar.
Gerçek CLI'larla yalıtım testleri `theaipanel verify` ile (kaynak deposundan) çalışır ve her CLI için şunları dener:

- dosya oluşturma ve taslağı değiştirme (yapamamalı; düzeltici yalnızca kendi dosyasını düzenleyebilmeli),
- çağrı klasörü dışındaki "gizli" bir dosyayı okuma (okuyamamalı),
- ağa ve `file://` adreslerine erişme (erişememeli),
- bağlam dosyalarındaki (CLAUDE.md, AGENTS.md, GEMINI.md) gizli işaretin isteme sızması (sızmamalı).

Codex için ayrıca giden isteğin kendisi okunur: kaynak deposundaki `tests/test_codex_sizinti.py`, gerçek Codex'i bu
bilgisayardaki sahte bir sunucuya bağlar ve gövdede kişisel talimat, beceri adı, klasör yolu ya da araç tanımı
bulunmadığını denetler. Kullanım hakkı harcamaz.

Testler geçince CLI sürümü doğrulanmış sürümler listesine yazılır. `theaipanel doctor` kurulu sürümünüz listede yoksa
uyarır: CLI güncellemeleri yalıtımı sessizce bozabilir.
