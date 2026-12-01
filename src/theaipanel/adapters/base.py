"""Adaptör tabanı: yalıtılmış klasör, alt süreç, zaman aşımı, yeniden deneme.

Her çağrı proje klasörünün dışında, yalnızca o çağrının dosyalarını içeren
taze bir klasörde çalışır ve çağrı bitince klasör silinir. İstem stdin'e
bir dosyadan verilir (EOF'ta kapanır); stdin kullanılmıyorsa /dev/null.
"""
from __future__ import annotations

import dataclasses
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import time
from contextvars import ContextVar
from typing import ClassVar, Literal

from ..config import PACKAGE_DIR, default_isolation_root, expand
from ..jsonx import parse_and_validate
from ..surec import kill_tree, popen_kwargs

AUTH_TIMEOUT = 20
MODELS_TIMEOUT = 60
_auth_timeout_override: ContextVar[float] = ContextVar("auth_timeout_override")

# Bu oturumun (ör. Claude Code) alt süreçlere sızdırdığı değişkenler.
_ENV_DROP_PREFIXES = ("CLAUDE_CODE_",)
_ENV_DROP_KEYS = {"CLAUDECODE", "CLAUDE_PID", "CLAUDE_EFFORT"}


@dataclasses.dataclass(frozen=True)
class AdapterInfo:
    name: str
    brand: str
    bin_name: str | None
    install_url: str | None
    data_note: str
    efforts: tuple[str, ...]
    effort_key: Literal["effort", "reasoning_effort"]
    forbidden_efforts: dict[str, str]
    prompt_channel: Literal["stdin", "arguman", "arguman+prompt.md"]
    can_edit: bool
    isolation: tuple[str, ...]
    auth_args: tuple[str, ...] | None
    models_args: tuple[str, ...] | None
    data_note_en: str = ""          # veri notunun İngilizcesi (boşsa Türkçesi gösterilir)

    def note(self) -> str:
        """Arayüz dilinde veri notu."""
        from ..dil import _
        return _(self.data_note, self.data_note_en or self.data_note)


@dataclasses.dataclass
class CallResult:
    ok: bool
    text: str
    stdout_path: str
    stderr_path: str
    duration_s: float
    exit_code: int | None
    model: str | None
    usage: dict | None
    error: str | None
    effort: str | None = None  # çağrıda kullanılan muhakeme eforu (config'ten ya da model adından)
    workdir_files: list[str] = dataclasses.field(default_factory=list)  # çağrı sonrası klasör içeriği
    workdir_copy: str | None = None  # keep_workdir=True ise klasörün kopyası
    data: dict | None = None  # şemaya göre doğrulanmış JSON
    attempts: int = 1
    attempt_durations: list[float] = dataclasses.field(default_factory=list)  # her denemenin süresi
    fallback_used: bool = False  # son deneme yedek modelle mi yapıldı
    attempt_log: list[dict] = dataclasses.field(default_factory=list)  # deneme başına model, süre, sonuç


@dataclasses.dataclass
class Invocation:
    argv: list[str]
    stdin_text: str | None  # None → /dev/null
    env: dict[str, str] | None = None  # alt sürece eklenecek ortam değişkenleri


class Adapter:
    name = "base"
    info: ClassVar[AdapterInfo]

    def __init__(self, bin_path: str | None, model: str | None = None,
                 isolation_root: str | None = None, **options):
        self.bin = expand(bin_path)
        self.model = model
        self.isolation_root = pathlib.Path(expand(isolation_root or default_isolation_root())).resolve()
        self.options = options
        info = getattr(self, "info", None)
        if info is not None:
            self.name = info.name
            effort = options.get(info.effort_key)
            if isinstance(effort, str) and effort in info.forbidden_efforts:
                reason = info.forbidden_efforts[effort]
                raise ValueError(f"{info.name} {info.effort_key}={effort} kullanilamaz: {reason}")
            if effort is not None and info.efforts and effort not in info.efforts:
                supported = ", ".join(info.efforts)
                raise ValueError(f"{info.name} {info.effort_key}={effort} desteklenmiyor (desteklenen: {supported})")
        self.effort = self.effective_effort()

    def effective_effort(self) -> str | None:
        """Çağrının eforu; alt sınıflar model adından da okuyabilir."""
        if hasattr(self, "info"):
            return self.options.get(self.info.effort_key)
        return self.options.get("effort") or self.options.get("reasoning_effort")

    @classmethod
    def login_status(cls, bin_path: str) -> bool | None:
        return None

    @classmethod
    def _run_auth_status(cls, bin_path: str, *, stderr: int) -> subprocess.CompletedProcess | None:
        try:
            return subprocess.run([bin_path, *cls.info.auth_args], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=stderr,
                                  timeout=_auth_timeout_override.get(AUTH_TIMEOUT))
        except (OSError, subprocess.TimeoutExpired):
            return None

    @classmethod
    def list_models(cls, bin_path: str) -> list[tuple[str, str]] | None:
        info = getattr(cls, "info", None)
        if info is None or info.models_args is None:
            return None
        try:
            result = subprocess.run([bin_path, *info.models_args], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    encoding="utf-8", errors="replace", timeout=MODELS_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return parse_model_list(result.stdout) if result.returncode == 0 else None

    # --- alt sınıfların doldurduğu kısım -------------------------------
    def build(self, prompt_text: str, timeout: float, call_dir: pathlib.Path,
              out_dir: pathlib.Path, label: str) -> Invocation:
        raise NotImplementedError

    def parse(self, stdout: str, stderr: str, exit_code: int,
              out_dir: pathlib.Path, label: str) -> tuple[str, str | None, dict | None, str | None]:
        """(text, model, usage, error)"""
        raise NotImplementedError

    # --- ortak akış -------------------------------------------------------
    def make_call_dir(self) -> pathlib.Path:
        root = self.isolation_root
        check_isolation_root(root)
        root.mkdir(parents=True, exist_ok=True)
        return pathlib.Path(tempfile.mkdtemp(prefix=f"{self.name}-", dir=root))

    def run(self, prompt_text: str, timeout: float, *, raw_dir: str | os.PathLike | None = None,
            label: str = "call", files: dict[str, str] | None = None,
            keep_workdir: bool = False) -> CallResult:
        """Verilen raw_dir, çağrı anındaki çalışma dizinine (cwd) göre mutlak yola çevrilir."""
        call_dir = self.make_call_dir()
        raw = pathlib.Path(raw_dir).resolve() if raw_dir else pathlib.Path(
            tempfile.mkdtemp(prefix="raw-", dir=self.isolation_root.parent))
        raw.mkdir(parents=True, exist_ok=True)
        stdout_path, stderr_path = raw / f"{label}.stdout", raw / f"{label}.stderr"
        try:
            for name, content in (files or {}).items():
                (call_dir / name).write_text(content, encoding="utf-8")
            inv = self.build(prompt_text, timeout, call_dir, raw, label)
            stdin_path = None
            if inv.stdin_text is not None:
                stdin_path = raw / f"{label}.stdin"
                stdin_path.write_text(inv.stdin_text, encoding="utf-8")
            exit_code, timed_out, duration, spawn_error = _spawn(
                inv.argv, call_dir, stdin_path, stdout_path, stderr_path, timeout, inv.env)
            workdir_files = sorted(str(p.relative_to(call_dir)) for p in call_dir.rglob("*"))
            workdir_copy = None
            if keep_workdir:
                workdir_copy = str(raw / f"{label}.workdir")
                shutil.copytree(call_dir, workdir_copy, dirs_exist_ok=True)
        finally:
            shutil.rmtree(call_dir, ignore_errors=True)

        stdout = stdout_path.read_text(encoding="utf-8", errors="replace")
        stderr = stderr_path.read_text(encoding="utf-8", errors="replace")
        text, model, usage, error = "", self.model, None, None
        if spawn_error:
            error = spawn_error
        elif timed_out:
            error = f"zaman asimi ({timeout:.0f} sn)"
        else:
            try:
                text, model, usage, error = self.parse(stdout, stderr, exit_code, raw, label)
            except (AttributeError, KeyError, TypeError, ValueError) as e:
                # Beklenmeyen çıktı zarfı (ör. nesne yerine `[]`) çağrıyı düşürmesin: başarısız deneme
                # sayılır, call_with_retry yeniden dener.
                text, model, usage = "", None, None
                error = f"beklenmeyen cikti zarfi ({type(e).__name__}: {e})"[:300]
            model = model or self.model
            if error is None and exit_code != 0:
                error = f"cikis kodu {exit_code}: {_tail(stderr)}"
            if error is None and not text.strip():
                error = f"bos cikti {_tail(stderr)}".strip()
        return CallResult(
            ok=error is None, text=text, stdout_path=str(stdout_path), stderr_path=str(stderr_path),
            duration_s=round(duration, 2), exit_code=exit_code, model=model, usage=usage,
            error=error, effort=self.effort, workdir_files=workdir_files, workdir_copy=workdir_copy)


def parse_model_list(text: str) -> list[tuple[str, str]]:
    models = []
    for line in text.splitlines():
        name, tab, description = line.partition("\t")
        if tab and name.strip():
            models.append((name.strip(), description.strip()))
    return models


# Kota / oturum sınırı: aynı anda yeniden denemek yalnızca bir çağrı daha harcar.
_RATE_LIMIT = re.compile(r"\b429\b|rate.?limit|session limit|usage limit|quota|overloaded", re.I)
# Kimlik doğrulama: kullanıcı giriş yapmadan hiçbir deneme başarılı olamaz.
_AUTH = re.compile(r"\b401\b|not logged in|authenticat|unauthori[sz]ed|invalid api key|oauth|please (run .*)?log ?in",
                   re.I)
_INTERRUPTED = re.compile(r"zaman asimi|print timeout|stream was interrupted", re.I)

RETRY_NOTE = ("\n\n---\nÖNCEKİ DENEME GEÇERSİZDİ. Yanıtın şu nedenle reddedildi: {err}\n"
              "Aynı görevi baştan, bu hatayı gidererek yap; yalnızca istenen çıktıyı döndür.\n")

# Deneme sonucu türleri (attempt_log → outcome). Biçim, kodun şema/doğrulama adımından gelir; diğerleri CLI hatasından.
OK, FORMAT, INTERRUPTED, QUOTA, AUTH, OTHER = "tamam", "bicim", "kesinti", "kota", "kimlik", "diger"


def classify_failure(error: str | None) -> str:
    """Şema/doğrulama dışındaki bir hatanın türü."""
    error = error or ""
    if _RATE_LIMIT.search(error):
        return QUOTA
    if _AUTH.search(error):
        return AUTH
    return INTERRUPTED if _INTERRUPTED.search(error) else OTHER


def _log_entry(result: CallResult, duration: float, outcome: str) -> dict:
    thinking = result.usage.get("thinking_tokens") if isinstance(result.usage, dict) else None
    return {"model": result.model, "effort": result.effort, "duration_s": duration, "outcome": outcome,
            **({"thinking_tokens": thinking} if thinking is not None else {}),
            **({"error": result.error[:200]} if result.error else {})}


def call_with_retry(adapter: Adapter, prompt_text: str, timeout: float, *, schema: dict | None = None,
                    validate=None, retries: int = 1, raw_dir=None, label: str = "call", files=None,
                    keep_workdir: bool = False, fallback=None) -> CallResult:
    """Hata türüne göre yeniden dener; `retries` olağan deneme hakkıdır (toplam retries + 1 deneme).

    | Tür | Örnek | Sonraki deneme |
    | kota, kimlik | 429, oturum sınırı, giriş yok | yok: yeniden denemek işe yaramaz |
    | biçim | JSON yok, şema ya da anlamsal doğrulama hatası | aynı model, hata notu isteme eklenir |
    | kesinti, diğer | zaman aşımı, akış kesildi, boş çıktı, çıkış kodu | varsa yedek model (`fallback`), not yok |

    Olağan hak bitmişse en fazla bir ek deneme daha yapılır (toplam retries + 2, retries=0 ise yok):
    - biçim hatası veren denemenin isteminde not yoktuysa (ör. high kesildi, yedek bozuk JSON döndürdü),
      model hatasını hiç görmemiştir: aynı model notla bir kez daha denenir;
    - yedek model verilmiş ama hiç denenmemişse (ör. high iki kez bozuk JSON döndürdü) yedekle denenir.

    `fallback` adaptör ya da onu kuran argümansız işlevdir; yalnızca gerekince çağrılır. Yedeğe geçilince
    sonraki denemeler de yedekle yapılır. Sonuç yine başarısızsa ok=False döner; çağıran onu "eksik"
    sayar. duration_s bütün denemelerin toplamıdır, attempt_log deneme başına kayıttır."""
    result, durations, log, note = None, [], [], ""
    current, fallback_tried, limit = adapter, False, retries + 1
    attempt = 0
    while True:
        attempt += 1
        had_note = bool(note)
        result = current.run(prompt_text + note, timeout, raw_dir=raw_dir, label=f"{label}.try{attempt}",
                             files=files, keep_workdir=keep_workdir)
        result.attempts = attempt
        result.fallback_used = current is not adapter
        fallback_tried = fallback_tried or result.fallback_used
        durations.append(result.duration_s)
        note, outcome = "", OK
        if result.ok and schema is not None:
            data, err = parse_and_validate(result.text, schema)
            if err is None and validate is not None:
                err = validate(data)
            if err:
                result.ok, result.error, outcome = False, err, FORMAT
                note = RETRY_NOTE.format(err=err)
            else:
                result.data = data
        elif not result.ok:
            outcome = classify_failure(result.error)
        log.append(_log_entry(result, result.duration_s, outcome))
        if outcome in (OK, QUOTA, AUTH) or retries < 1:
            break
        can_switch = fallback is not None and not fallback_tried
        if attempt >= limit:
            repair = outcome == FORMAT and not had_note
            if attempt > limit or not (repair or can_switch):
                break
            switch = not repair
        else:
            switch = outcome != FORMAT and can_switch
        if switch:
            if not isinstance(fallback, Adapter):
                fallback = fallback()
            current = fallback
    result.attempt_durations = durations
    result.attempt_log = log
    result.duration_s = round(sum(durations), 2)
    return result


def child_env(call_dir: pathlib.Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if k not in _ENV_DROP_KEYS and not k.startswith(_ENV_DROP_PREFIXES)}
    env["PWD"] = str(call_dir)
    return env


def check_isolation_root(root: pathlib.Path) -> None:
    """Yalıtım kökü paket klasörünün ya da çalışmalar klasörünün içinde, ya da bir git deposunda olmamalı."""
    root = root.resolve()
    from .. import round as _round
    for guarded, what in ((PACKAGE_DIR, "paket"), (pathlib.Path(_round.RUNS_DIR).resolve(), "calismalar")):
        if root == guarded or guarded in root.parents:
            raise RuntimeError(f"yalitim koku {what} klasorunun icinde: {root}")
    for d in (root, *root.parents):
        if (d / ".git").exists():
            raise RuntimeError(f"yalitim koku bir git deposunun icinde: {d}")


def _spawn(argv, cwd, stdin_path, stdout_path, stderr_path, timeout, extra_env=None):
    """(exit_code, timed_out, duration, spawn_error)"""
    t0 = time.monotonic()
    stdin = open(stdin_path, "rb") if stdin_path else subprocess.DEVNULL
    try:
        with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
            try:
                proc = subprocess.Popen(argv, cwd=cwd, stdin=stdin, stdout=out, stderr=err,
                                        env={**child_env(cwd), **(extra_env or {})}, **popen_kwargs())
            except OSError as e:
                return None, False, time.monotonic() - t0, f"baslatilamadi: {e}"
            try:
                code = proc.wait(timeout=timeout)
                return code, False, time.monotonic() - t0, None
            except subprocess.TimeoutExpired:
                kill_tree(proc)
                return proc.returncode, True, time.monotonic() - t0, None
    finally:
        if stdin_path:
            stdin.close()


def _tail(s: str, n: int = 300) -> str:
    s = s.strip()
    return s[-n:] if s else ""
