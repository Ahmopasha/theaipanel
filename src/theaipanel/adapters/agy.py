"""agy (Antigravity CLI) adaptörü.

agy stdin'den istem okumuyor; istem -p argümanıyla verilir. Argüman sınırı
(macOS ARG_MAX ~1 MB, ortam değişkenleri dahil) aşılacaksa veya Windows'ta ikili
bir .cmd/.bat betiğiyse istem yalıtılmış klasöre prompt.md olarak yazılır ve
agy'den onu okuması istenir.
Revizör olarak metin kipindedir (text_edit): --mode plan ile dosya yazamaz, düzeltilmiş metni yanıtta
verir, dosyayı panel yazar. Taslak istemin içindedir; uzun istemde agy yalnızca panelin yazdığı prompt.md'yi okur.
Headless modda onay gerektiren araçlar (dosya yazma, klasör dışı okuma)
kendiliğinden reddedilir; --sandbox terminal kısıtlarını açar.
2026-11-19 (agy 1.5.12): varsayılan modda headless çağrı çalışma klasörüne write_file ile onaysız
yazıyor. --mode plan bunu kapatıyor (JSON'da denied_actions: write_file). agy "--mode plan has no
effect while slash command expansion is disabled" uyarısı veriyor, ama ölçülen davranış bunun
tersi; tests/test_real.py → test_cannot_write bunu her sürümde denetler.
"""
from __future__ import annotations

import json
import os
import re

from .. import surec
from .base import Adapter, AdapterInfo, Invocation


def print_timeout(timeout: float) -> int:
    """agy'nin kendi zaman aşımı, dış zaman aşımının biraz altında (%2,5, en az 10 sn pay)."""
    return max(int(timeout - max(10, timeout * 0.025)), 10)


POINTER_PROMPT = ("Çalışma klasöründeki prompt.md dosyasını oku ve oradaki talimatları eksiksiz uygula. "
                  "Yanıtın yalnızca o dosyanın istediği çıktı olsun.")
POLICY_BLOCK = "The prompt could not be submitted"


_SUFFIX = re.compile(r"-(low|medium|high|xhigh|max)$")


def model_effort(model: str | None) -> str | None:
    """Model adındaki efor eki (gemini-3.1-pro-high → high)."""
    m = _SUFFIX.search(model or "")
    return m.group(1) if m else None


class AgyAdapter(Adapter):
    """Model adında efor eki varsa (-low/-high …) --effort verilmez: agy --help ikisinin ilişkisini
    tanımlamıyor, çelişkili ayar vermemek için efor model adından okunur. Config'teki effort ekle
    çelişirse hata. Eki olmayan modellerde (ör. ileride Argon) --effort gönderilir."""
    info = AdapterInfo(
        name="agy", brand="Antigravity (Gemini)", bin_name="agy", install_url="https://antigravity.google",
        data_note="Metin Google'a gönderilir.",
        data_note_en="Text is sent to Google.",
        efforts=("low", "medium", "high", "xhigh", "max"), effort_key="effort", forbidden_efforts={},
        prompt_channel="arguman+prompt.md", can_edit=True, text_edit=True,
        isolation=("--sandbox ile terminal kısıtlı.", "--mode plan ile dosya yazma kapalı.",
                   "Onay gerektiren araçlar başsız modda reddedilir.",
                   "Düzelticide de araç yok: düzeltilmiş metni yanıtında verir, dosyayı panel yazar."),
        auth_args=None, models_args=("models",),
        # GEMINI_API_KEY tek başına etkisizdir; agy onu ancak kullanıcı agy'nin kendi ayarında modelProvider: gemini
        # seçtiyse kullanır (antigravity.google/docs/cli/install). O bilinçli seçim bozulmasın diye verilir.
        env_izin=("AGY_*", "ANTIGRAVITY_*", "GEMINI_API_KEY", "GOOGLE_GEMINI_BASE_URL", "GOOGLE_CLOUD_PROJECT",
                  "GOOGLE_CLOUD_LOCATION", "GOOGLE_APPLICATION_CREDENTIALS"),
    )
    name = info.name

    def effective_effort(self):
        wanted, suffix = super().effective_effort(), model_effort(self.model)
        if suffix and wanted and wanted != suffix:
            raise ValueError(f"agy: model adı '{self.model}' çaba düzeyi {suffix} diyor, config effort={wanted}; "
                             f"celiskili ayar verilmez")
        return suffix or wanted

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        max_bytes = self.options.get("max_arg_bytes")
        if max_bytes is None:
            max_bytes = surec.default_max_arg_bytes()
        env_bytes = sum(len(k) + len(v) + 2 for k, v in os.environ.items())
        if surec.is_windows_batch(self.bin) or len(prompt_text.encode("utf-8")) + env_bytes > max_bytes:
            with open(call_dir / "prompt.md", "w", encoding="utf-8", newline="") as f:   # Windows'ta \r\n eklenmesin
                f.write(prompt_text)
            prompt_text = POINTER_PROMPT
        # -p değer alır; istemi hemen arkasına koy (aksi hâlde sonraki bayrağı istem sanıyor).
        argv = [self.bin, "-p", prompt_text, "--output-format", "json", "--sandbox",
                "--disable-slash-commands", "--mode", "plan", "--print-timeout", f"{print_timeout(timeout)}s"]
        if self.model:
            argv += ["--model", self.model]
        if self.effort and not model_effort(self.model):
            argv += ["--effort", self.effort]
        return Invocation(argv, stdin_text=None)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            return stdout, None, None, f"agy JSON çıktısı okunamadı (çıkış {exit_code}) {stderr.strip()[-200:]}"
        if not isinstance(data, dict):
            return "", None, None, f"agy beklenmeyen çıktı zarfı ({type(data).__name__})"
        text = data.get("response") or ""
        error = None
        if data.get("status") != "SUCCESS":
            # JSON'daki hata ayrıntısı ve stderr'deki zaman aşımı bildirimi kullanıcıya taşınır.
            detail = [str(data.get("error") or "").strip()]
            m = re.search(r"print timeout after \S+", stderr)
            if m:
                detail.append(m.group(0))
            detail = "; ".join(d for d in detail if d)
            error = f"agy durum: {data.get('status')}" + (f" — {detail[:300]}" if detail else "")
        elif text.startswith(POLICY_BLOCK):
            error = "agy içerik politikası istemi reddetti"
        return text, None, data.get("usage"), error
