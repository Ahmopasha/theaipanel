"""claude -p adaptörü.

--safe-mode: CLAUDE.md (üst klasörler dahil), skill, plugin, hook, MCP ve
otomatik belleği kapatır; OAuth girişi çalışmaya devam eder (--bare
yalnızca API anahtarıyla çalıştığı için kullanılmıyor).
--tools "": hakemde hiç araç yok → dosya okuyamaz/yazamaz, komut çalıştıramaz.
edit=True (revizör): yalnızca Read/Edit, --restricted (dosya araçları çalışma
klasörüyle sınırlı), dontAsk + çağrı klasöründeki dosyalara özel izin kuralları
→ yalnızca o dosyalar okunup düzenlenebilir; yeni dosya oluşturulamaz
(Faz 3'te doğrulandı).
"""
from __future__ import annotations

import json
import subprocess

from .base import Adapter, AdapterInfo, Invocation


class ClaudeAdapter(Adapter):
    info = AdapterInfo(
        name="claude", brand="Claude Code", bin_name="claude",
        install_url="https://docs.anthropic.com/en/docs/claude-code",
        data_note="Metin Anthropic'e gönderilir.",
        data_note_en="Text is sent to Anthropic.",
        endpoint_env=("ANTHROPIC_BASE_URL",), default_hosts=("api.anthropic.com", "api.anthropic.com:443"),
        efforts=("low", "medium", "high", "xhigh", "max"), effort_key="effort", forbidden_efforts={},
        prompt_channel="stdin", can_edit=True,
        env_izin=("CLAUDE_CONFIG_DIR", "ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_DEFAULT_*",
                  "API_TIMEOUT_MS", "DISABLE_TELEMETRY", "DISABLE_ERROR_REPORTING", "DISABLE_AUTOUPDATER",
                  "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"),
        # `claude -p` bunlardan biri tanımlıysa aboneliği kullanmaz (code.claude.com/docs → authentication precedence;
        # 2026-12-31'de 2.1.357 ile sahte sunucuda doğrulandı).
        anahtar_env=("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
        isolation=("--safe-mode ile CLAUDE.md, skill, plugin, hook, MCP ve otomatik bellek kapalı.",
                   "Hakemde araçlar kapalı, düzelticide Read/Edit yalnızca verilen dosyalara izinli.",
                   "Oturum kaydedilmez."),
        auth_args=("auth", "status"), models_args=None,
    )
    name = info.name

    @classmethod
    def login_status(cls, bin_path: str) -> bool | None:
        result = cls._run_auth_status(bin_path, stderr=subprocess.DEVNULL)
        if result is None:
            return None

        # Durum çıktısı kimlik bilgileri içerir. Rapora yalnızca loggedIn aktarılır.
        try:
            status = json.loads(result.stdout)
        except (ValueError, RecursionError):
            return None
        logged_in = status.get("loggedIn") if isinstance(status, dict) else None
        if not isinstance(logged_in, bool):
            return None
        if result.returncode == 0 or (result.returncode == 1 and not logged_in):
            return logged_in
        return None

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        argv = [self.bin, "-p", "--safe-mode", "--no-session-persistence", "--strict-mcp-config",
                "--disable-slash-commands", "--output-format", "json"]
        if self.model:
            argv += ["--model", self.model]
        if self.options.get("effort"):
            argv += ["--effort", self.options["effort"]]
        if self.options.get("edit"):
            names = sorted(p.name for p in call_dir.iterdir() if p.is_file())
            rules = [f"{tool}(./{name})" for name in names for tool in ("Read", "Edit")]
            # --allowedTools değişken sayıda değer alır; en sonda kalmalı.
            argv += ["--restricted", "--tools", "Read,Edit", "--permission-mode", "dontAsk"]
            if rules:
                argv += ["--allowedTools", *rules]
        else:
            argv += ["--tools", ""]
        return Invocation(argv, stdin_text=prompt_text)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            return stdout, None, None, f"claude JSON çıktısı okunamadı (çıkış {exit_code})"
        text = data.get("result") or ""
        error = None
        if data.get("is_error") or data.get("subtype") != "success":
            error = f"claude hata: {data.get('subtype')} {data.get('api_error_status') or ''} {text[:200]}".strip()
        # modelUsage, CLI'ın kendi yan çağrılarını da içerir (ör. kısa bir Haiku çağrısı) ve
        # sırası garanti değildir. Config'teki model listedeyse o, değilse en çok çıktı üreten.
        # Başarısız çağrıda listede yalnızca yan çağrı kalabilir; o zaman config'teki model.
        usage_by_model = data.get("modelUsage") or {}
        if self.model in usage_by_model or (error and self.model):
            model = self.model
        elif usage_by_model:
            model = max(usage_by_model, key=lambda m: usage_by_model[m].get("outputTokens") or 0)
        else:
            model = None
        usage = data.get("usage")
        if isinstance(usage, dict) and isinstance(data.get("total_cost_usd"), (int, float)):
            usage = {**usage, "total_cost_usd": data["total_cost_usd"]}   # CLI'ın tahmini; abonelikte fatura değil
        return text, model, usage, error
