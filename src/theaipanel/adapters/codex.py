"""codex exec adaptörü.

-s read-only yazmayı engeller ama kabuk aracı diskteki her dosyayı okuyabilir
(Faz 1'de doğrulandı). Bu yüzden kabuk ve diğer dosyaya dokunabilen araç
özellikleri kapatılır. --ignore-user-config/--ignore-rules kullanıcı
yapılandırmasını ve execpolicy kurallarını yüklemez; giriş yine çalışır.
İstem stdin'den okunur (istem argümanı verilmediğinde).

Bunlar kullanıcının kişisel bağlamını durdurmaz: Codex kurulu becerilerin listesini, çağrı klasörünün yolunu, izin
açıklamalarını ve CODEX_HOME'daki genel AGENTS.md'yi modele gönderir (`project_doc_max_bytes=0` yalnızca proje
dosyalarını kapatır). Bu yüzden her çağrıya yalnızca giriş dosyasına bağlantı içeren boş bir CODEX_HOME verilir ve
kalanlar -c ayarlarıyla kapatılır. Kanıt modelin sözü değil, giden isteğin kendisidir: tests/test_codex_sizinti.py
gerçek Codex'i sahte bir yerel sunucuya bağlar (0.180.0, macOS, 2026-12-31).
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile

from .base import Adapter, AdapterInfo, Invocation, check_isolation_root

DISABLED_FEATURES = (
    "memories", "shell_tool", "unified_exec", "view_image", "apps", "plugins",
    "browser_use", "computer_use", "image_generation", "multi_agent",
    # 2026-11-27 (codex 0.170.0): varsayılan açık gelen tarayıcı/otomasyon/eklenti özellikleri. Gerçek
    # test_no_browser_network_or_file_url bunlar açıkken de geçti; derinlemesine savunma olarak kapatılır.
    # Bilinmeyen ad codex'te hata verir: yeni sürümde `codex features list` ile doğrulayın.
    "browser_use_external", "browser_use_full_cdp_access", "in_app_browser", "in_app_local_automation",
    "workspace_dependencies", "skill_mcp_dependency_install", "remote_plugin", "sleep_tool", "code_mode_host",
    "goals",
)
# Kullanıcının bilgisayarını anlatan ek bölümler: beceri listesi, klasör yolu, izin açıklaması, alt ajan rolü.
KAPALI_BOLUMLER = ("skills.include_instructions=false", "include_environment_context=false",
                   "include_permissions_instructions=false", "agents.enabled=false")


def codex_evi() -> pathlib.Path:
    return pathlib.Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser()


def giris_dosyasi() -> pathlib.Path | None:
    """Codex girişinin durduğu dosya; giriş anahtarlıktaysa (cli_auth_credentials_store) ya da dosya yoksa None."""
    ev = codex_evi()
    try:
        ayar = (ev / "config.toml").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        ayar = ""
    m = re.search(r"""^\s*cli_auth_credentials_store\s*=\s*["'](\w+)["']""", ayar, re.M)
    if m and m.group(1) != "file":
        return None
    dosya = ev / "auth.json"
    return dosya.resolve() if dosya.is_file() else None


def genel_talimat() -> pathlib.Path | None:
    """Codex'in her çağrıya eklediği genel talimat dosyası (dolu olan ilki); yoksa None."""
    for ad in ("AGENTS.override.md", "AGENTS.md"):
        yol = codex_evi() / ad
        try:
            if yol.is_file() and yol.read_bytes().strip():
                return yol
        except OSError:
            continue
    return None


def bos_ev_kur(kok: pathlib.Path) -> pathlib.Path | None:
    """Yalnızca giriş dosyasına bağlantı içeren geçici CODEX_HOME; kurulamıyorsa None (gerçek ev kullanılır).

    Bağlantı, kopya değil: Codex belirteci yenilerse gerçek dosyaya yazar ve kilidi onun yanında tutar
    (codex-rs/login/src/auth/storage_file.rs). Kopya, kullanıcının oturumunu düşürürdü: yenileme belirteci tek
    kullanımlıktır. Windows'ta bağlantı kurma izni olmayabilir."""
    giris = giris_dosyasi()
    if giris is None:
        return None
    ev = None
    try:
        kok.mkdir(parents=True, exist_ok=True)
        ev = pathlib.Path(tempfile.mkdtemp(prefix="codex-ev-", dir=kok))
        os.symlink(giris, ev / "auth.json")
        kimlik = codex_evi() / "installation_id"        # her çağrı yeni bir kurulum gibi görünmesin
        if kimlik.is_file():
            shutil.copyfile(kimlik, ev / "installation_id")
        return ev
    except (OSError, NotImplementedError):
        if ev is not None:
            shutil.rmtree(ev, ignore_errors=True)
        return None


def ev_ayrilabilir() -> bool:
    """Çağrılar boş bir CODEX_HOME ile yapılabiliyor mu (doctor için; deneme klasörü hemen silinir)."""
    with tempfile.TemporaryDirectory(prefix="codex-ev-deneme-") as kok:
        return bos_ev_kur(pathlib.Path(kok)) is not None


class CodexAdapter(Adapter):
    info = AdapterInfo(
        name="codex", brand="Codex", bin_name="codex", install_url="https://github.com/openai/codex",
        data_note="Metin OpenAI'a gönderilir.",
        data_note_en="Text is sent to OpenAI.",
        efforts=(), effort_key="reasoning_effort",
        forbidden_efforts={"ultra": "ultra alt ajan (otomatik görev devri) başlatır; hakem yalıtımını bozar"},
        prompt_channel="stdin", can_edit=True, text_edit=True,
        isolation=("Salt okunur ve gecici oturum.",
                   "Kabuk, dosya, tarayıcı, eklenti ve alt ajan özellikleri kapalı.",
                   "Kullanıcı yapılandırması, execpolicy kuralları, kurulu beceriler ve genel AGENTS.md yüklenmez.",
                   "Düzelticide de araç yok: düzeltilmiş metni yanıtında verir, dosyayı panel yazar."),
        auth_args=("login", "status"), models_args=None,
        # Codex'in güncel modellerinin desteklediği düzeyler (ultra yasak); yapılandırmada başka değer de yazılabilir.
        effort_choices=("low", "medium", "high", "xhigh", "max"),
        env_izin=("CODEX_HOME", "CODEX_CA_CERTIFICATE"),
        # `codex exec` bunlardan biri tanımlıysa kayıtlı girişi kullanmaz (codex-rs/login/src/auth/manager.rs,
        # load_auth). OPENAI_API_KEY'i ve OPENAI_BASE_URL'yi okumaz (0.170, 0.174 ve 0.180'de denendi/okundu).
        anahtar_env=("CODEX_API_KEY", "CODEX_ACCESS_TOKEN"),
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

    def hazirla(self):
        check_isolation_root(self.isolation_root)
        ev = bos_ev_kur(self.isolation_root)
        return ({"CODEX_HOME": str(ev)}, [ev]) if ev is not None else ({}, [])

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        (out_dir / f"{label}.last.txt").unlink(missing_ok=True)  # aynı etiketin eski çıktısı okunmasın
        argv = [self.bin, "exec", "--skip-git-repo-check", "--ephemeral", "--ignore-user-config",
                "--ignore-rules", "-s", "read-only", "--color", "never", "--json",
                # Web araması (varsayılan "cached") ve proje AGENTS.md talimatları da kapalı.
                "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0",
                "-o", str(out_dir / f"{label}.last.txt")]
        for ayar in KAPALI_BOLUMLER:
            argv += ["-c", ayar]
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
