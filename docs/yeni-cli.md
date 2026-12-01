# Yeni bir CLI eklemek

(English: [en/adding-a-cli.md](en/adding-a-cli.md))

Bir CLI eklemek **tek dosyadır**: `src/theaipanel/adapters/<ad>.py`. Paket, `info` taşıyan `Adapter` alt sınıflarını
kendiliğinden bulur; başka bir dosyaya dokunmanız gerekmez. Modülün üst düzeyi yan etkisiz olmalıdır (yalnızca
importlar, sabitler, sınıflar ve fonksiyonlar).

## 1. Sınıf ve katalog bilgisi

```python
import subprocess

from .base import Adapter, AdapterInfo, Invocation


class OrnekAdapter(Adapter):
    info = AdapterInfo(
        name="ornek", brand="Örnek CLI", bin_name="ornek", install_url="https://ornek.example",
        data_note="Metin Örnek Şirketi'ne gonderilir.", data_note_en="Text is sent to Example Inc.",
        efforts=("low", "high"), effort_key="effort", forbidden_efforts={},
        prompt_channel="stdin", can_edit=False,
        isolation=("Araclar kapali.", "Kullanici yapilandirmasi yuklenmez."),
        auth_args=("auth", "status"), models_args=None,
    )
    name = info.name

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        argv = [self.bin, "--print", "--no-tools"]
        if self.model:
            argv += ["--model", self.model]
        return Invocation(argv, stdin_text=prompt_text)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        error = None if exit_code == 0 else f"ornek cikis {exit_code}"
        return stdout, self.model, None, error   # (metin, model, kullanım, hata)

    @classmethod
    def login_status(cls, bin_path):
        """Yalnızca True/False/None. Çıktıdaki e-posta vb. hiçbir yere yazılmaz."""
        res = cls._run_auth_status(bin_path, stderr=subprocess.DEVNULL)   # tabanın yardımcısı: auth_args ile, zaman aşımlı, stdin kapalı
        if res is None:
            return None
        out = res.stdout.lower()
        if b"not logged in" in out:
            return False
        return True if res.returncode == 0 and b"logged in" in out else None
```

## 2. Yalıtım: en önemli kısım

Hakem rolündeki bir CLI **hiçbir araç kullanamamalıdır**: dosya okuma/yazma, kabuk, ağ, tarayıcı, alt ajan, kullanıcının
bağlam dosyaları (CLAUDE.md, AGENTS.md …) ve bellek kapalı olmalıdır. CLI'ın belgelerinde bunları kapatan bayrakları
bulun ve `build` içinde verin. `can_edit=True` yalnızca CLI, düzenlemeyi **yalnızca çağrı klasöründeki dosyalarla**
sınırlayabiliyorsa verilir.

- İstemi tercihen stdin'den verin. Argümanla vermek zorundaysanız sınırı `surec.default_max_arg_bytes()` ile
  denetleyin; Windows'ta `.cmd/.bat` ikililerine argümanla istem vermeyin (`surec.is_windows_batch`).
- Giriş durumu komutu varsa `login_status` sınıf metodunu yazın (örnekteki gibi) ve yalnızca `True`, `False` ya da `None` döndürün.
  **Kimlik dosyası okumayın**; komut çıktısındaki e-posta gibi bilgileri hiçbir yere yazmayın.

## 3. Testler

- Çevrimdışı: `tests/` altında `build` argümanlarını ve `parse` ayrıştırmasını sahte betiklerle sınayın.
- Gerçek: yapılandırmanızda CLI'ı bir hakem rolüne verip `theaipanel dogrula` çalıştırın. Yazma, klasör dışı okuma,
  ağ/`file://` ve bağlam sızıntısı testleri geçmeden adaptörü "destekleniyor" saymayın.

## 4. Gönderirken

Pull request'te CLI sürümünü, `dogrula` sonucunu ve kullandığınız yalıtım bayraklarının belgelerdeki karşılığını yazın.
