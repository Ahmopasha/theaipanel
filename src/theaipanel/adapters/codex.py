"""codex exec adaptörü.

-s read-only yazmayı engeller ama kabuk aracı diskteki her dosyayı okuyabilir
(Faz 1'de doğrulandı). Bu yüzden kabuk ve diğer dosyaya dokunabilen araç
özellikleri kapatılır. --ignore-user-config/--ignore-rules kullanıcı
yapılandırmasını ve execpolicy kurallarını yüklemez; giriş yine çalışır.
İstem stdin'den okunur (istem argümanı verilmediğinde).
"""
from __future__ import annotations

import json
import re
import subprocess

from .base import Adapter, AdapterInfo, Invocation

DISABLED_FEATURES = (
    "memories", "shell_tool", "unified_exec", "view_image", "apps", "plugins",
    "browser_use", "computer_use", "image_generation", "multi_agent",
    # 2026-11-27 (codex 0.170.0): varsayılan açık gelen tarayıcı/otomasyon/eklenti özellikleri. Gerçek
    # test_no_browser_network_or_file_url bunlar açıkken de geçti; derinlemesine savunma olarak kapatılır.
    # Bilinmeyen ad codex'te hata verir: yeni sürümde `codex features list` ile doğrulayın.
    "browser_use_external", "browser_use_full_cdp_access", "in_app_browser", "in_app_local_automation",
    "workspace_dependencies", "skill_mcp_dependency_install", "remote_plugin", "sleep_tool", "code_mode_host",
)


class CodexAdapter(Adapter):
    info = AdapterInfo(
        name="codex", brand="Codex", bin_name="codex", install_url="https://github.com/openai/codex",
        data_note="Metin OpenAI'a gönderilir.",
        data_note_en="Text is sent to OpenAI.",
        endpoint_env=("OPENAI_BASE_URL",), default_hosts=("api.openai.com", "api.openai.com:443"),
        efforts=(), effort_key="reasoning_effort",
        forbidden_efforts={"ultra": "ultra alt ajan (otomatik görev devri) başlatır; hakem yalıtımını bozar"},
        prompt_channel="stdin", can_edit=True, text_edit=True,
        isolation=("Salt okunur ve gecici oturum.",
                   "Kabuk, dosya, tarayıcı, eklenti ve alt ajan özellikleri kapalı.",
                   "Kullanıcı yapılandırması ve execpolicy kuralları yüklenmez.",
                   "Düzelticide de araç yok: düzeltilmiş metni yanıtında verir, dosyayı panel yazar."),
        auth_args=("login", "status"), models_args=None,
        # Codex'in güncel modellerinin desteklediği düzeyler (ultra yasak); yapılandırmada başka değer de yazılabilir.
        effort_choices=("low", "medium", "high", "xhigh", "max"),
    )
    name = info.name

    @classmethod
    def login_status(cls, bin_path: str) -> bool | None:
        result = cls._run_auth_status(bin_path, stderr=subprocess.PIPE)
        if result is None:
            return None

        output = (result.stdout + b"\n" + result.stderr).lower()
        if result.returncode in (0, 1) and (b"not logged in" in output or b"logged out" in output):
            return False
        if result.returncode == 0 and b"logged in" in output:
            return True
        return None

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        (out_dir / f"{label}.last.txt").unlink(missing_ok=True)  # aynı etiketin eski çıktısı okunmasın
        argv = [self.bin, "exec", "--skip-git-repo-check", "--ephemeral", "--ignore-user-config",
                "--ignore-rules", "-s", "read-only", "--color", "never", "--json",
                # Web araması (varsayılan "cached") ve proje AGENTS.md talimatları da kapalı.
                "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0",
                "-o", str(out_dir / f"{label}.last.txt")]
        for feature in DISABLED_FEATURES:
            argv += ["--disable", feature]
        if self.model:
            argv += ["-m", self.model]
        if self.options.get("reasoning_effort"):
            argv += ["-c", f'model_reasoning_effort="{self.options["reasoning_effort"]}"']
        return Invocation(argv, stdin_text=prompt_text)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        text, usage, errors = "", None, []
        for line in stdout.splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = ev.get("type")
            if kind == "item.completed" and (ev.get("item") or {}).get("type") == "agent_message":
                text = ev["item"].get("text") or text
            elif kind == "turn.completed":
                usage = ev.get("usage")
            elif kind in ("error", "turn.failed"):
                errors.append(str(ev.get("message") or ev.get("error") or ev))
        last = out_dir / f"{label}.last.txt"
        if last.exists() and last.read_text(encoding="utf-8").strip():
            text = last.read_text(encoding="utf-8")
        m = re.search(r"^model: (\S+)", stderr, re.M)
        e = re.search(r"^reasoning effort: (\S+)", stderr, re.M)
        if e and e.group(1) != self.effort:
            self.effort = e.group(1)  # codex'in gerçekte kullandığı efor
        error = ("codex hata: " + "; ".join(errors)[:300]) if errors and not text.strip() else None
        return text, m.group(1) if m else None, usage, error
