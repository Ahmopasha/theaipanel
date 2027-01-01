"""kimi (Kimi Code CLI, Moonshot) adaptörü.

Revizör olarak metin kipindedir (text_edit): araçsız kalır, düzeltilmiş metni yanıtta verir, dosyayı panel yazar.

`kimi -p` başsız modda varsayılan olarak "auto" izinle çalışır: dosya yazma ve kabuk komutları
onaysız yapılır (belge: kimi-command). Bu yüzden her çağrıya özel bir --agent-file verilir:
- `tools: []` bütün araçları kapatır (belgeye göre yürütmeden önce yeniden denetlenir),
- `subagents: []` alt ajanları kapatır,
- gövde varsayılan sistem istemini tamamen değiştirir; `${agents_md}` olmadığı için AGENTS.md
  (kullanıcı düzeyi ve proje düzeyi) isteme girmez.
Kullanıcının ~/.kimi-code/config.toml dosyasına dokunulmaz. Araç olmadığı için istem argümanla
verilir; platformun argüman sınırına göre çok büyük istem reddedilir (prompt.md yönlendirmesi yok).
Efor KIMI_MODEL_THINKING_EFFORT ortam değişkeniyle verilir (CLI'da efor bayrağı yok).
Çıktı --output-format stream-json: satır başına bir JSON nesnesi; yanıt `role: assistant`
satırlarında, model adı ve token kullanımı çıktıda yok (model panelin ayarından; ayarda yoksa Kimi Code'un
kendi ayar dosyasındaki `default_model` satırından kaydedilir, dosyanın başka satırı okunmaz).
Doğrulama: 2026-11-23, kimi-code 2.7.2; 2026-12-09, kimi-code 2.9.0 (tests/test_real.py).
"""
from __future__ import annotations

import json
import os
import pathlib
import re

from .. import surec
from .base import Adapter, AdapterInfo, Invocation

AGENT_FILE = """---
name: panel-hakem
description: Yalitilmis panel hakemi; araci yok.
tools: []
subagents: []
---
Sen bagimsiz bir hakemsin. Kullanicinin mesajindaki talimatlari eksiksiz uygula.
Hicbir arac kullanma; dosya okuma, yazma ya da komut calistirma. Yanitin yalnizca
istenen cikti olsun.
"""


def varsayilan_model() -> str | None:
    """Kimi Code'un kendi ayarındaki varsayılan model (`default_model = "..."`); yoksa None."""
    kok = os.environ.get("KIMI_CODE_HOME")
    yol = (pathlib.Path(kok).expanduser() if kok else pathlib.Path.home() / ".kimi-code") / "config.toml"
    try:
        metin = yol.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    for satir in metin.splitlines():
        if satir.lstrip().startswith("["):              # ilk tablodan sonrası üst düzey değil
            break
        m = re.match(r'\s*default_model\s*=\s*"([^"\n]{1,200})"\s*(#.*)?$', satir)
        if m:
            return m.group(1)
    return None


class KimiAdapter(Adapter):
    info = AdapterInfo(
        name="kimi", brand="Kimi Code", bin_name="kimi", install_url="https://moonshotai.github.io/kimi-code/",
        data_note="Metin Moonshot AI'a gönderilir.",
        data_note_en="Text is sent to Moonshot AI.",
        efforts=("low", "high", "max"), effort_key="effort", forbidden_efforts={},
        prompt_channel="arguman", can_edit=True, text_edit=True,
        isolation=("Çağrıya özel ajan dosyası araçları ve alt ajanları kapatır.",
                   "Sistem istemine AGENTS.md eklenmez.",
                   "Düzelticide de araç yok: düzeltilmiş metni yanıtında verir, dosyayı panel yazar."),
        auth_args=None, models_args=None,
        env_izin=("KIMI_CODE_*", "KIMI_OAUTH_HOST", "KIMI_DISABLE_TELEMETRY"),
        # KIMI_MODEL_NAME ile birlikte geçici bir sağlayıcı tanımlar. Bilerek kullanan pass_env'e KIMI_MODEL_* yazar.
        anahtar_env=("KIMI_MODEL_API_KEY",),
    )
    name = info.name

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        if surec.is_windows_batch(self.bin):
            raise ValueError("Windows'ta .cmd/.bat ikilisine istem argümanla verilemez "
                             "(cmd.exe enjeksiyonu); .exe kullanın")
        limit = int(self.options.get("max_arg_bytes") or surec.default_max_arg_bytes())
        if len(prompt_text.encode("utf-8")) > limit:
            raise ValueError(f"kimi istemi {limit} baytı aşıyor; aracı olmadığı için dosyadan okutulamaz")
        agent = out_dir / f"{label}.agent.md"
        agent.write_text(AGENT_FILE, encoding="utf-8")
        argv = [self.bin, "--agent-file", str(agent), "--output-format", "stream-json"]
        if self.model:
            argv += ["-m", self.model]
        argv += ["-p", prompt_text]
        env = {"KIMI_MODEL_THINKING_EFFORT": self.effort} if self.effort else {}
        return Invocation(argv, stdin_text=None, env=env)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        replies, error = [], None
        for line in stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if obj.get("role") == "assistant" and isinstance(obj.get("content"), str) \
                    and not obj.get("tool_calls"):
                replies.append(obj["content"])
            elif obj.get("type") in ("error", "system.error") or obj.get("role") == "error":
                error = f"kimi hata: {str(obj.get('content') or obj.get('message') or obj)[:300]}"
        text = replies[-1] if replies else ""
        if exit_code != 0 and not error:
            error = f"kimi çıkış {exit_code}: {stderr.strip()[-300:]}"
        return text, self.model or varsayilan_model(), None, error
