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
satırlarında, model adı ve token kullanımı çıktıda yok (model config'ten kaydedilir).
Doğrulama: 2026-11-23, kimi-code 2.7.2 (tests/test_real.py, TestRealHoldout).
"""
from __future__ import annotations

import json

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
        return text, self.model, None, error
