# Web arayüzü (`theaipanel ui`)

(English summary at the end.)

## Ne yapar

- **Çalışmalar:** bütün çalışmalar, durumları ve tur sayıları.
- **Karar kapısı:** editörün her maddesi bir kart; kabul/ret, yapılacak işi ve yeri düzenleme, not, yazar bilgisi,
  önem derecesi, "kendi maddeni ekle"; "Kaydet ve devam et". Arka planda `decisions.yaml` yazılır ve
  `theaipanel continue` ile aynı işlem çalışır.
- **İş günlüğü:** hakem, editör ve revizör çağrılarının ilerlemesi canlı.
- **Yeni çalışma:** metni yapıştırın ya da dosyadan yükleyin, brief'i doldurun, ölçütü seçin.
- **Ayarlar:** hakemler, editör, revizör, son sınav hakemi; model ve efor; tur sayısı, kapı modu, diller. Kaydetmeden
  önce yapılandırma `config.yaml.bak` olarak yedeklenir; diğer ayarlarınız (veri koruma desenleri, çalışma klasörü …)
  korunur.

## Güvenlik

- Sunucu yalnızca `127.0.0.1`'e bağlanır; başka bir bilgisayardan erişilemez.
- Her açılışta tek kullanımlık bir anahtar üretilir. Terminalde yazan adres anahtarı `#` işaretinden sonra taşır; bu
  kısım sunucuya ve tarayıcı geçmişine gitmez, sayfa açılınca adresten silinir ve yalnızca o sekmede tutulur. Adresi
  paylaşmayın.
- Başka sitelerden gelen istekler (CSRF) ve alan adı hileleri (DNS rebinding) reddedilir; sıkı bir içerik güvenlik
  politikası (CSP) uygulanır.
- Model çıktıları güvenilmez veri sayılır: sayfada kod olarak çalışamaz, bağlantıları tıklanamaz.
- Veri koruma desenleri arayüzde de uygulanır: korunan bir desen geçen metin onayınız olmadan gönderilmez.
- Aynı çalışmada komut satırı ve arayüz aynı anda iş yapamaz (çalışma kilidi).

## English

`theaipanel ui` opens a local web interface: works list, the decision gate with accept/reject buttons (no YAML
editing), live job progress, new work and a Settings screen for roles, models and languages. It is not a website: the
server listens on `127.0.0.1` only, uses a one-time key carried in the URL fragment (never sent to the server or
history), rejects cross-site requests and DNS rebinding, applies a strict CSP, treats model output as untrusted data,
applies your data-guard patterns and shares a per-work lock with the command line.
