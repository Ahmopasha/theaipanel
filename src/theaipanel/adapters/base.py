"""Adaptör tabanı: yalıtılmış klasör, alt süreç, zaman aşımı, yeniden deneme.

Her çağrı proje klasörünün dışında, yalnızca o çağrının dosyalarını içeren
taze bir klasörde çalışır ve çağrı bitince klasör silinir. İstem stdin'e
bir dosyadan verilir (EOF'ta kapanır); stdin kullanılmıyorsa /dev/null.
"""
from __future__ import annotations

import contextlib
import dataclasses
import enum
import os
import pathlib
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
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

# Her aracın alt sürecine verilen ortak değişkenler (`*` önek demektir). Bunların dışında bir araç yalnızca kendi
# değişkenlerini (AdapterInfo.env_izin) ve kullanıcının `pass_env` ile adını yazdıklarını görür: bir şirketin aracı
# başka şirketlerin anahtarlarını ortamında bulmaz.
ORTAK_ENV = (
    "PATH", "HOME", "USER", "LOGNAME", "SHELL", "TMPDIR", "TMP", "TEMP", "TERM", "TZ", "LANG", "LANGUAGE", "LC_*",
    "XDG_*", "DBUS_SESSION_BUS_ADDRESS", "__CF_USER_TEXT_ENCODING", "NO_COLOR", "DO_NOT_TRACK",
    # ağ: vekil sunucu ve kurum sertifikaları
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "all_proxy", "no_proxy",
    "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS", "NODE_USE_SYSTEM_CA", "REQUESTS_CA_BUNDLE",
    "CURL_CA_BUNDLE",
    # Windows'ta süreç başlatmak için gerekenler
    "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "USERNAME",
    "USERDOMAIN", "HOMEDRIVE", "HOMEPATH", "PROGRAMDATA", "PROGRAMFILES*", "COMMONPROGRAMFILES*", "PROCESSOR_*",
    "NUMBER_OF_PROCESSORS", "OS",
)
# Doctor gibi yapılandırmayı bilen çağıranlar giriş sorgusuna pass_env'i buradan taşır: {araç: (ad, ...)}.
_ek_env_baglami: ContextVar[dict] = ContextVar("ek_env_baglami", default={})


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
    # CLI'ın varsayılan sağlayıcı adresini değiştiren ortam değişkenleri (ör. ANTHROPIC_BASE_URL). Alt süreç
    # kullanıcının ortamını devraldığı için bunlar tanımlıysa metin veri notundaki sağlayıcıya değil o adrese gider.
    endpoint_env: tuple[str, ...] = ()
    default_hosts: tuple[str, ...] = ()   # bu adreslerden biri yazılıysa sağlayıcı değişmemiştir
    # CLI gerektirmeyen, panelin kendi Python'uyla çalışan adaptör (sağlayıcının API'sine doğrudan istek).
    yerlesik: bool = False
    # efforts boşken (CLI eforu kendisi doğrular) Ayarlar ekranında açılır menüde önerilecek eforlar; zorunlu değil.
    effort_choices: tuple[str, ...] = ()
    # Revizörde dosya aracı yok: panel dosyayı isteme koyar, model düzeltilmiş tam metni yanıtında verir, dosyayı
    # panel yazar. Model çalışma klasörüne bile dokunmaz (hakemle aynı yalıtım). can_edit=True ile birlikte kullanılır.
    text_edit: bool = False
    # Ortak listeye ek olarak bu aracın gördüğü ortam değişkenleri (`*` önek demektir).
    env_izin: tuple[str, ...] = ()
    # CLI girişinin (aboneliğin) önüne geçen anahtar değişkenleri. Araca ancak kullanıcı `pass_env`'e yazarsa ya da
    # sağlayıcı adresini kendi ağ geçidine çevirmişse verilir; yoksa kullanıcı bilmeden ayrıca ücret ödeyebilir.
    anahtar_env: tuple[str, ...] = ()

    def anahtarlar(self, ek: tuple[str, ...] = (), env=None) -> tuple[list[str], list[str]]:
        """Ortamda tanımlı anahtar değişkenlerinin ADLARI: (kullanılan, kullanılmayan). Adres değiştirilmişse ikisi de
        boştur: anahtar o adresindir ve metnin nereye gittiğini `note` zaten söyler."""
        env = os.environ if env is None else env
        if self.endpoint(env):
            return [], []
        tanimli = [ad for ad in self.anahtar_env if (env.get(ad) or "").strip()]
        return [ad for ad in tanimli if _eslesir(ad, ek)], [ad for ad in tanimli if not _eslesir(ad, ek)]

    def anahtar_notu(self, ek: tuple[str, ...] = (), env=None) -> str | None:
        """Çağrılar abonelik yerine bir anahtarla yapılacaksa onay öncesinde gösterilen cümle; yoksa None."""
        from ..dil import _
        kullanilan = self.anahtarlar(ek, env)[0]
        if not kullanilan:
            return None
        adlar = ", ".join(kullanilan)
        return _(f"{self.brand} çağrıları aboneliğinizle değil {adlar} anahtarıyla yapılır ve o anahtardan "
                 f"ücretlendirilir.",
                 f"{self.brand} calls use the {adlar} key, not your subscription, and are billed to that key.")

    def endpoint(self, env=None) -> dict | None:
        """Ortamdan gelen sağlayıcı adresi: {"env": değişken adı, "host": ana makine[:port]} ya da None.
        Yalnızca ana makine döner; adresteki kullanıcı bilgisi, yol ve sorgu (anahtar içerebilir) asla."""
        env = os.environ if env is None else env
        for key in self.endpoint_env:
            host = endpoint_host(env.get(key))
            if host and host not in self.default_hosts:
                return {"env": key, "host": host}
        return None

    def note(self, env=None, ek: tuple[str, ...] = ()) -> str:
        """Arayüz dilinde veri notu; ortamda sağlayıcı adresi değiştirilmişse o adresi, çağrılar bir anahtardan
        ücretlendirilecekse onu da söyler (`ek`: pass_env'deki adlar)."""
        from ..dil import _
        anahtar = self.anahtar_notu(ek, env)
        if anahtar:
            return _(self.data_note, self.data_note_en or self.data_note) + " " + anahtar
        ep = self.endpoint(env)
        if ep:
            return _(f"Metin {ep['host']} adresine gönderilir ({ep['env']} tanımlı; varsayılan sağlayıcı değil).",
                     f"Text is sent to {ep['host']} ({ep['env']} is set; not the default provider).")
        return _(self.data_note, self.data_note_en or self.data_note)


_URL_KIMLIK = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://)[^/\s@]+@")
_URL_SORGU = re.compile(r"([?&](?:key|api[_-]?key|apikey|token|access[_-]?token|auth|secret|password)=)[^&\s\"']+",
                        re.I)
_SIR_DEGISKEN = re.compile(r"(?:API_KEY|AUTH_TOKEN|ACCESS_TOKEN|_TOKEN|_SECRET|_KEY)$")


def maskele(metin: str, env=None) -> str:
    """Hata metninde sağlayıcı adresinin kullanıcı bilgisi/anahtarı ve ortamdaki sır değerleri görünmesin.
    CLI'lar hata çıktısında tam adresi basabilir; bu metin kayıtlara ve ekrana gider."""
    env = os.environ if env is None else env
    for ad, deger in env.items():
        if deger and len(deger) >= 8 and deger in metin and (_SIR_DEGISKEN.search(ad) or ad.endswith("_BASE_URL")):
            yerine = endpoint_host(deger) if ad.endswith("_BASE_URL") else "***"
            metin = metin.replace(deger, yerine or "***")
    metin = _URL_KIMLIK.sub(r"\1***@", metin)
    return _URL_SORGU.sub(r"\1***", metin)


def endpoint_host(value: str | None) -> str | None:
    """Bir adresin yalnızca ana makinesi (ve varsa portu); boşsa None, çözülemezse "?"."""
    from urllib.parse import urlsplit
    value = (value or "").strip()
    if not value:
        return None
    try:
        semali = re.match(r"[A-Za-z][A-Za-z0-9+.-]*://", value) or value.startswith("//")
        parts = urlsplit(value if semali else "//" + value)
        host = (parts.hostname or "").lower()
    except ValueError:
        return "?"
    if not host or not re.fullmatch(r"[a-z0-9.\-:\[\]]+", host):
        return "?"
    try:
        port = parts.port
    except ValueError:
        port = None
    if ":" in host:
        host = f"[{host}]"
    return f"{host}:{port}" if port else host


class FailureKind(str, enum.Enum):
    """Deneme sonucunun türü (attempt_log → outcome; değerler kayıtlarda aynen saklanır)."""
    OK = "tamam"
    FORMAT = "bicim"            # yanıt geldi ama biçim/şema/doğrulama hatalı: aynı model notla yeniden dener
    INTERRUPTED = "kesinti"     # zaman aşımı, akış kesildi: varsa yedek model
    QUOTA = "kota"              # kota/oturum sınırı: yeniden denemek yalnızca bir çağrı daha harcar
    AUTH = "kimlik"             # giriş yok: hiçbir deneme başarılı olamaz
    OTHER = "diger"


class TurluHata(str):
    """Türü bilinen hata metni: türü metinden tahmin edilmez (adaptör ya da panel kendisi söyler)."""
    tur: FailureKind

    def __new__(cls, metin: str, tur: FailureKind):
        h = super().__new__(cls, metin)
        h.tur = tur
        return h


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
    failure: FailureKind | None = None  # başarısızsa türü, biliniyorsa (bilinmiyorsa sağlayıcı iletisinden)


@dataclasses.dataclass
class Invocation:
    argv: list[str]
    stdin_text: str | None  # None → /dev/null
    env: dict[str, str] | None = None  # alt sürece eklenecek ortam değişkenleri


class Adapter:
    name = "base"
    info: ClassVar[AdapterInfo]
    # Bu çağrıdan beklenen JSON'un şeması (call_with_retry yazar; yoksa None). CLI'ın kendi biçim seçeneği olan
    # adaptör bunu kullanabilir; yanıtı panel her durumda kendisi de denetler.
    yanit_semasi: dict | None = None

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
                raise ValueError(f"{info.name} {info.effort_key}={effort} kullanılamaz: {reason}")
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
    def config_options(cls, entry: dict, cfg: dict) -> dict:
        """Yapılandırmanın adaptöre özgü bölümünden gelen seçenekler (ör. base_url, api_key_env)."""
        return {}

    @classmethod
    def configured_endpoint(cls, cfg: dict, env=None) -> dict | None:
        """Metnin gittiği adres (yalnızca ana makine); varsayılan: ortamdaki *_BASE_URL."""
        return cls.info.endpoint(env)

    @classmethod
    def yerlesik_surum(cls, cfg: dict) -> str | None:
        """Yerleşik adaptörün arkasındaki programın sürümü (gösterim için; ör. Ollama servisi)."""
        return None

    @classmethod
    def kurulu_mu(cls) -> bool:
        """Yerleşik (CLI'sız) adaptörde programın bu bilgisayarda bulunup bulunmadığı (ör. Ollama)."""
        return True

    @classmethod
    def config_status(cls, cfg: dict, env=None) -> dict | None:
        """CLI girişi yerine yapılandırmayla hazırlanan adaptörler için {"ready": bool, "problems": [...]}."""
        return None

    @classmethod
    def model_list_note(cls, cfg: dict) -> str | None:
        """Model listesi sağlayıcıdan alınamadığında Ayarlar'da gösterilecek neden (yerleşik adaptörler)."""
        return None

    def precheck(self) -> str | None:
        """Çağrıdan önce yapılandırma denetimi; sorun varsa hata metni (çağrı yapılmaz)."""
        return None

    @classmethod
    def _sorgu_ortami(cls) -> dict[str, str]:
        """Giriş ve model listesi sorgularının ortamı: gerçek çağrılarla aynı kural, yoksa durum yanlış görünür."""
        return arac_env(cls.info, _ek_env_baglami.get().get(cls.info.name, ()))

    @classmethod
    def _run_auth_status(cls, bin_path: str, *, stderr: int) -> subprocess.CompletedProcess | None:
        try:
            return subprocess.run([bin_path, *cls.info.auth_args], stdin=subprocess.DEVNULL, env=cls._sorgu_ortami(),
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
            result = subprocess.run([bin_path, *info.models_args], stdin=subprocess.DEVNULL, env=cls._sorgu_ortami(),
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

    def hazirla(self) -> tuple[dict[str, str], list[pathlib.Path]]:
        """Alt süreç başlamadan hemen önce: (eklenecek ortam değişkenleri, çağrı bitince silinecek klasörler)."""
        return {}, []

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
        sorun = self.precheck()
        if sorun:
            return CallResult(False, "", "", "", 0.0, None, self.model, None, sorun, effort=self.effort)
        call_dir = self.make_call_dir()
        inv = None
        metin_kipi, isaret, silinecek = False, "", []
        raw = pathlib.Path(raw_dir).resolve() if raw_dir else pathlib.Path(
            tempfile.mkdtemp(prefix="raw-", dir=self.isolation_root.parent))
        raw.mkdir(parents=True, exist_ok=True)
        stdout_path, stderr_path = raw / f"{label}.stdout", raw / f"{label}.stderr"
        try:
            for name in files or {}:
                if not isinstance(name, str) or name in ("", ".", "..") or pathlib.PurePath(name).name != name \
                        or "/" in name or "\\" in name:
                    raise ValueError(f"geçersiz çalışma dosyası adı: {name!r}")
            metin_kipi = (bool(self.options.get("edit")) and getattr(getattr(self, "info", None), "text_edit", False)
                          and bool(files))
            # Metin çıktılı revizörde çalışma klasörü boş kalır: dosyalar yalnızca istemde gider.
            for name, content in ({} if metin_kipi else files or {}).items():
                (call_dir / name).write_text(content, encoding="utf-8")
            if metin_kipi:
                isaret = secrets.token_hex(8)
                prompt_text = prompt_text + metin_revizyon_eki(files, isaret)
            try:
                inv = self.build(prompt_text, timeout, call_dir, raw, label)
            except ValueError as e:
                # Kurulamayan çağrı (ör. argüman sınırını aşan istem) başarısız sonuç olur, iz sürümü değil.
                inv = None
                stdout_path.write_text("", encoding="utf-8")
                stderr_path.write_text("", encoding="utf-8")
                exit_code, timed_out, duration, spawn_error = None, False, 0.0, f"çağrı kurulamadı: {e}"
            if inv is not None:
                stdin_path = None
                if inv.stdin_text is not None:
                    stdin_path = raw / f"{label}.stdin"
                    # newline="": Windows'ta \n → \r\n çevrilmesin (CRLF taslak \r\r\n olurdu).
                    with open(stdin_path, "w", encoding="utf-8", newline="") as f:
                        f.write(inv.stdin_text)
                hazir_env, silinecek = self.hazirla()
                exit_code, timed_out, duration, spawn_error = _spawn(
                    inv.argv, call_dir, stdin_path, stdout_path, stderr_path, timeout,
                    {**hazir_env, **(inv.env or {})},
                    arac_env(getattr(self, "info", None), self.options.get("pass_env") or ()))
            workdir_files = sorted(str(p.relative_to(call_dir)) for p in call_dir.rglob("*"))
            workdir_copy = None
            if keep_workdir:
                workdir_copy = str(raw / f"{label}.workdir")
                shutil.copytree(call_dir, workdir_copy, dirs_exist_ok=True)
        finally:
            for klasor in (call_dir, *silinecek):         # içindeki sembolik bağlantıların hedefi silinmez
                shutil.rmtree(klasor, ignore_errors=True)

        stdout = _okunan(stdout_path)
        stderr = _okunan(stderr_path)
        text, model, usage, error = "", self.model, None, None
        failure = None
        sirlar = {**os.environ, **((inv.env if inv else None) or {})}   # adaptörün eklediği anahtar da maskelensin
        if spawn_error:
            error, failure = spawn_error, FailureKind.OTHER
        elif timed_out:
            error, failure = f"zaman aşımı ({timeout:.0f} sn)", FailureKind.INTERRUPTED
        else:
            try:
                text, model, usage, error = self.parse(stdout, stderr, exit_code, raw, label)
            except (AttributeError, KeyError, TypeError, ValueError) as e:
                # Beklenmeyen çıktı zarfı (ör. nesne yerine `[]`) çağrıyı düşürmesin: başarısız deneme
                # sayılır, call_with_retry yeniden dener.
                text, model, usage = "", None, None
                error = f"beklenmeyen çıktı zarfı ({type(e).__name__}: {e})"[:300]
                failure = FailureKind.OTHER
            failure = failure or getattr(error, "tur", None)
            model = model or self.model
            if error is None and exit_code != 0:
                error = f"çıkış kodu {exit_code}: {_tail(maskele(stderr, sirlar))}"
            if error is None and not text.strip():
                error = f"boş çıktı {_tail(maskele(stderr, sirlar))}".strip()
        if error is None and inv is not None and metin_kipi:
            text, error = _metin_revizyonunu_uygula(text, files, isaret, workdir_copy)
            failure = getattr(error, "tur", None) or (FailureKind.OTHER if error else None)
            if error is None:
                # Çağrı klasöründe gerçekten oluşan dosyalar (fazlası loop'ta uyarılır) + panelin yazdıkları;
                # agy'nin uzun istem için panelin kendi yazdığı prompt.md dosyası sayılmaz.
                panelin = {"prompt.md"} if self.info.prompt_channel == "arguman+prompt.md" else set()
                workdir_files = sorted((set(workdir_files) - panelin) | set(files))
        if error:
            error = maskele(error, sirlar)
        return CallResult(
            ok=error is None, text=text, stdout_path=str(stdout_path), stderr_path=str(stderr_path),
            duration_s=round(duration, 2), exit_code=exit_code, model=model, usage=usage,
            error=error, effort=self.effort, workdir_files=workdir_files, workdir_copy=workdir_copy,
            failure=failure if error else None)


def _isaretler(ad: str, isaret: str) -> tuple[str, str]:
    return f"=====THEAIPANEL-DOSYA-BASI {isaret} {ad}=====", f"=====THEAIPANEL-DOSYA-SONU {isaret} {ad}====="


METIN_ISARET_HATASI = "düzeltici düzeltilmiş metni işaretler arasında vermedi"


def _isaret_hatasi(ayrinti: str) -> TurluHata:
    return TurluHata(METIN_ISARET_HATASI + ayrinti, FailureKind.FORMAT)


def metin_revizyon_eki(files: dict[str, str], isaret: str) -> str:
    """Metin çıktılı revizör (text_edit) için istemin sonuna eklenen bölüm: dosyalar ve yanıt biçimi."""
    from ..dil import istem
    parcalar = [istem(
        "\n\n## Bu çağrıda dosya aracın yok\n\nYukarıda sözü edilen dosyaları okuyamaz ve düzenleyemezsin; araç, kabuk "
        "ya da komut kullanma. Dosyaların içeriği aşağıdadır. Düzenlemeyi zihninde yap; yanıtında önce raporu yaz, "
        "sonra her dosyanın düzeltilmiş TAM metnini aşağıdaki işaret satırları arasında, her dosya için yalnızca bir "
        "kez ver. İşaret satırlarını aynen, kendi satırlarında kopyala; aralarına yalnızca dosyanın yeni içeriğini koy "
        "(kod çiti, açıklama ekleme). Değişmeyen kısımları da eksiksiz yaz. Raporda işaret satırlarını başka yerde "
        "tekrarlama.\n",
        "\n\n## You have no file tools in this call\n\nYou cannot read or edit the files mentioned above; do not use "
        "tools, a shell or commands. The files' content is below. Make the edits in your head; in your answer write "
        "the report first, then give each file's full revised text between the marker lines below, once per file. "
        "Copy the marker lines exactly, each on its own line; put only the new file content between them (no code "
        "fences, no commentary). Write the unchanged parts in full too. Do not repeat the marker lines anywhere "
        "else.\n")]
    for ad, icerik in files.items():
        bas, son = _isaretler(ad, isaret)
        parcalar.append(istem(f"\n### Şu anki `{ad}`\n\n", f"\n### Current `{ad}`\n\n")
                        + f"{bas}\n{icerik.rstrip(chr(13) + chr(10))}\n{son}\n")
    return "".join(parcalar)


def _metin_revizyonunu_uygula(text: str, files: dict[str, str], isaret: str,
                              workdir_copy: str | None) -> tuple[str, str | None]:
    """Yanıttan düzeltilmiş dosyaları çıkarır; (rapor, hata). Bütün bloklar doğrulanmadan hiçbir dosya yazılmaz.

    Kurallar: bu çağrının işaretleri tam satır olmalı; her dosya için tam bir BASI ve bir SONU; içerik boş olamaz
    ve bu çağrının işaretini içeremez; blokların dışında bir rapor bulunmalı. Taslağın sonundaki satır sonları ve
    CRLF biçimi korunur (model metni gövde olarak verir; dosya biçimini panel belirler)."""
    satirlar = text.replace("\r\n", "\n").split("\n")
    # İşaret satırlarının sonundaki boşluklar yok sayılır (yerel modeller satır sonuna boşluk ekleyebiliyor).
    satirlar = [satir.rstrip(" \t") if "THEAIPANEL-DOSYA-" in satir else satir for satir in satirlar]
    bu_cagri = f"THEAIPANEL-DOSYA-BASI {isaret}", f"THEAIPANEL-DOSYA-SONU {isaret}"
    yeni, silinecek = {}, set()
    for ad, eski in files.items():
        bas, son = _isaretler(ad, isaret)
        b = [i for i, satir in enumerate(satirlar) if satir == bas]
        e = [i for i, satir in enumerate(satirlar) if satir == son]
        if len(b) != 1 or len(e) != 1 or e[0] <= b[0]:
            return text, _isaret_hatasi(f" ({ad})")
        govde_satirlari = satirlar[b[0] + 1:e[0]]
        if not re.search(r"[ \t]$", eski.replace("\r\n", "\n"), re.M):
            # taslakta satır sonu boşluğu yoksa modelin eklediği boşluklar (ör. Markdown satır kırma) atılır
            govde_satirlari = [satir.rstrip(" \t") for satir in govde_satirlari]
        govde = "\n".join(govde_satirlari).rstrip("\n")
        if not govde.strip() or any(k in govde for k in bu_cagri):
            return text, _isaret_hatasi(f" ({ad}: boş ya da geçersiz blok)")
        govde_eski = eski.rstrip("\r\n")
        son_ek = eski[len(govde_eski):]
        if "\r\n" in eski:
            govde = govde.replace("\n", "\r\n")
        yeni[ad] = govde + son_ek
        silinecek.update(range(b[0], e[0] + 1))
    # Listede olmayan bir dosya için verilmiş tam blok (ör. istem modeli başka bir dosyayı "yazmaya" kışkırttıysa)
    # yazılmaz, yalnızca rapordan çıkarılır ve not edilir. Panel yalnızca kendisinin verdiği dosyaları yazar.
    yok_sayilan = []
    i = 0
    while i < len(satirlar):
        m = re.fullmatch(rf"=====THEAIPANEL-DOSYA-BASI {re.escape(isaret)} (.+?)=====", satirlar[i])
        if i not in silinecek and m and m.group(1) not in files:
            son = f"=====THEAIPANEL-DOSYA-SONU {isaret} {m.group(1)}====="
            j = next((k for k in range(i + 1, len(satirlar)) if satirlar[k] == son), None)
            ara = satirlar[i + 1:j] if j is not None else []
            if j is not None and not any(k in satir for satir in ara for k in bu_cagri):
                silinecek.update(range(i, j + 1))
                yok_sayilan.append(m.group(1))
                i = j + 1
                continue
        i += 1
    kalan = [satir for i, satir in enumerate(satirlar) if i not in silinecek]
    if yok_sayilan:
        kalan.append("\n[panel: listede olmayan dosya blokları yazılmadı: " + ", ".join(yok_sayilan)[:300] + "]")
    if any(k in satir for satir in kalan for k in bu_cagri):
        return text, _isaret_hatasi(" (fazladan işaret satırı)")
    rapor = "\n".join(kalan).strip()
    if not rapor:
        return text, _isaret_hatasi(": rapor yok (önce rapor, sonra dosya blokları)")
    if not workdir_copy:
        return text, "metin düzelticisi için çalışma kopyası yok (keep_workdir gerekli)"
    kok = pathlib.Path(workdir_copy).resolve()
    for ad in yeni:
        if (kok / ad).resolve().parent != kok:
            return text, f"geçersiz dosya adı: {ad}"
    for ad, icerik in yeni.items():
        with open(kok / ad, "w", encoding="utf-8", newline="") as f:   # satır sonları olduğu gibi
            f.write(icerik)
    return rapor, None


def parse_model_list(text: str) -> list[tuple[str, str]]:
    models = []
    for line in text.splitlines():
        name, tab, description = line.partition("\t")
        if tab and name.strip():
            models.append((name.strip(), description.strip()))
    return models


# Türü bilinmeyen hatalarda sağlayıcının (CLI'ın) kendi iletisinden sınıflandırma. Panelin kendi hataları
# (zaman aşımı, biçim) TurluHata ile türünü taşır; burada metinleri aranmaz.
# Kota / oturum sınırı: aynı anda yeniden denemek yalnızca bir çağrı daha harcar.
_RATE_LIMIT = re.compile(r"\b429\b|rate.?limit|session limit|usage limit|quota|overloaded", re.I)
# Kimlik doğrulama: kullanıcı giriş yapmadan hiçbir deneme başarılı olamaz.
_AUTH = re.compile(r"\b401\b|not logged in|authenticat|unauthori[sz]ed|invalid api key|oauth|please (run .*)?log ?in",
                   re.I)
_INTERRUPTED = re.compile(r"print timeout|stream was interrupted", re.I)


def retry_note(err: str) -> str:
    """Biçim hatasından sonra isteme eklenen not (modelin dilinde)."""
    from ..dil import istem
    return istem(f"\n\n---\nÖNCEKİ DENEME GEÇERSİZDİ. Yanıtın şu nedenle reddedildi: {err}\n"
                 "Aynı görevi baştan, bu hatayı gidererek yap; yalnızca istenen çıktıyı döndür.\n",
                 f"\n\n---\nTHE PREVIOUS ATTEMPT WAS INVALID. Your answer was rejected because: {err}\n"
                 "Do the same task again from the start, fixing this error; return only the requested output.\n")


# Deneme sonucu türleri (attempt_log → outcome).
OK, FORMAT, INTERRUPTED, QUOTA, AUTH, OTHER = (FailureKind.OK, FailureKind.FORMAT, FailureKind.INTERRUPTED,
                                               FailureKind.QUOTA, FailureKind.AUTH, FailureKind.OTHER)


def classify_failure(error: str | None, failure: FailureKind | None = None) -> FailureKind:
    """Şema/doğrulama dışındaki bir hatanın türü: biliniyorsa o; değilse sağlayıcının iletisinden."""
    if failure is not None and failure is not OTHER:
        return failure
    kind = getattr(error, "tur", None)
    if kind is not None and kind is not OTHER:
        return kind
    error = error or ""
    if _RATE_LIMIT.search(error):
        return QUOTA
    if _AUTH.search(error):
        return AUTH
    if _INTERRUPTED.search(error):
        return INTERRUPTED
    return failure or kind or OTHER


def _log_entry(result: CallResult, duration: float, outcome: str) -> dict:
    thinking = result.usage.get("thinking_tokens") if isinstance(result.usage, dict) else None
    return {"model": result.model, "effort": result.effort, "duration_s": duration, "outcome": FailureKind(outcome).value,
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
    from .. import kullanim
    result, durations, log, note = None, [], [], ""
    current, fallback_tried, limit = adapter, False, retries + 1
    attempt = 0
    while True:
        # Kullanım sınırı (Y3) her denemeden önce: aşıldıysa çağrı yapılmaz, çağıran başarısız sayar.
        engel = kullanim.ayir()
        if engel:
            if result is None:
                return CallResult(ok=False, text="", stdout_path="", stderr_path="", duration_s=0.0, exit_code=None,
                                  model=adapter.model, usage=None, error=engel, effort=adapter.effort, attempts=0)
            result.ok, result.data, result.error = False, None, engel
            break
        attempt += 1
        had_note = bool(note)
        current.yanit_semasi = schema
        try:
            result = current.run(prompt_text + note, timeout, raw_dir=raw_dir, label=f"{label}.try{attempt}",
                                 files=files, keep_workdir=keep_workdir)
        except BaseException:
            kullanim.kaydet(current.name, f"{label}.try{attempt}", raw_dir, None)
            raise
        result.attempts = attempt
        result.fallback_used = current is not adapter
        fallback_tried = fallback_tried or result.fallback_used
        durations.append(result.duration_s)
        note, outcome = "", OK
        if result.ok and schema is not None:
            try:
                data, err = parse_and_validate(result.text, schema)
                if err is None and validate is not None:
                    err = validate(data)
            except BaseException:
                kullanim.kaydet(current.name, f"{label}.try{attempt}", raw_dir, result, ok=False)
                raise
            if err:
                result.ok, result.error, outcome = False, err, FORMAT
                ozel_not = getattr(type(current), "bicim_notu", None)      # görevli hakem (imla) kendi notunu verir
                note = ozel_not(err) if callable(ozel_not) else retry_note(err)
            else:
                result.data = data
        elif not result.ok:
            outcome = classify_failure(result.error, result.failure)
            if outcome == FORMAT and schema is not None:       # CLI kendi biçim denetiminde şemaya uyduramadı
                note = retry_note(result.error)
            elif outcome == FORMAT:          # metin revizörü: yeni denemede yeni işaretler gelir, not onları söyler
                from ..dil import istem
                note = retry_note(result.error + istem(" (bu denemedeki yeni işaret satırlarını kullan)",
                                                       " (use the new marker lines from this attempt)"))
        log.append(_log_entry(result, result.duration_s, outcome))
        kullanim.kaydet(current.name, f"{label}.try{attempt}", raw_dir, result, ok=outcome == OK)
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


def sirsiz_env() -> dict[str, str]:
    """Kullanıcının ortamı (git ve sürüm sorguları için)."""
    return dict(os.environ)


def _eslesir(ad: str, desenler) -> bool:
    return any(ad == d or (d.endswith("*") and ad.startswith(d[:-1])) for d in desenler)


def arac_env(info: AdapterInfo | None, ek=(), env=None) -> dict[str, str]:
    """Bir aracın alt sürecine verilecek ortam: ortak liste + aracın kendi değişkenleri + kullanıcının `pass_env`'i.

    Anahtarlar yalnızca `pass_env`'de adıyla (ya da desenle) yazılıysa ya da sağlayıcı adresi değiştirilmişse geçer.
    İkincisi zorunlu: anahtar düşürülseydi CLI, kullanıcının abonelik belirtecini o yabancı adrese gönderirdi.
    Bu oturumun değişkenleri (CLAUDE_CODE_*) desenle değil, ancak tam adıyla yazılırsa geçer."""
    env = os.environ if env is None else env
    izin, anahtarlar = ORTAK_ENV, ()
    if info is not None:
        izin += info.env_izin
        if info.endpoint(env):
            izin += info.anahtar_env
        else:
            anahtarlar = info.anahtar_env
    sonuc = {}
    for ad, deger in env.items():
        if ad in ek:
            sonuc[ad] = deger
        elif ad in izin:
            sonuc[ad] = deger
        elif ad in _ENV_DROP_KEYS or ad.startswith(_ENV_DROP_PREFIXES):
            continue
        elif _eslesir(ad, ek) or (ad not in anahtarlar and _eslesir(ad, izin)):
            sonuc[ad] = deger
    return sonuc


def child_env(call_dir: pathlib.Path, ortam: dict[str, str] | None = None) -> dict[str, str]:
    return {**(arac_env(None) if ortam is None else ortam), "PWD": str(call_dir)}


def check_isolation_root(root: pathlib.Path) -> None:
    """Yalıtım kökü paket klasörünün ya da çalışmalar klasörünün içinde, ya da bir git deposunda olmamalı."""
    root = root.resolve()
    from .. import round as _round
    for guarded, what in ((PACKAGE_DIR, "paket"), (pathlib.Path(_round.runs_dir()).resolve(), "calismalar")):
        if root == guarded or guarded in root.parents:
            raise RuntimeError(f"yalıtım kökü {what} klasörünün içinde: {root}")
    for d in (root, *root.parents):
        if (d / ".git").exists():
            raise RuntimeError(f"yalıtım kökü bir git deposunun içinde: {d}")


class CagriKesildi(BaseException):
    """Kullanıcı Ctrl+C ile durdurdu: çağrı yeniden denenmez (bu yüzden Exception değil)."""


_DURDUR = threading.Event()


@contextlib.contextmanager
def kesilince_durdur():
    """Paralel çağrılar için. Ctrl+C yalnızca ana iş parçacığına gelir; havuzdaki çağrılar ondan habersiz bitene
    kadar sürer ve yeniden denenirdi (boşa kullanım). Kesilince süren süreçler `_spawn` içinde sonlandırılır."""
    _DURDUR.clear()
    try:
        yield
    except KeyboardInterrupt:
        _DURDUR.set()
        raise


CIKTI_SINIRI = 32 * 1024 * 1024      # bir çağrının stdout + stderr toplamı (bayt)
CIKTI_DENETIM_ARALIGI = 0.25         # saniye


def _okunan(yol: pathlib.Path) -> str:
    """Çıktı dosyası en çok CIKTI_SINIRI bayt okunur (sınır çağrı sırasında da denetlenir)."""
    with open(yol, "rb") as f:
        return f.read(CIKTI_SINIRI).decode("utf-8", errors="replace")


def _spawn(argv, cwd, stdin_path, stdout_path, stderr_path, timeout, extra_env=None, ortam=None):
    """(exit_code, timed_out, duration, spawn_error). ortam: arac_env çıktısı (yoksa yalnızca ortak değişkenler)."""
    if _DURDUR.is_set():
        raise CagriKesildi
    t0 = time.monotonic()
    stdin = open(stdin_path, "rb") if stdin_path else subprocess.DEVNULL
    try:
        with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
            try:
                proc = subprocess.Popen(argv, cwd=cwd, stdin=stdin, stdout=out, stderr=err,
                                        env={**child_env(cwd, ortam), **(extra_env or {})}, **popen_kwargs())
            except OSError as e:
                return None, False, time.monotonic() - t0, f"baslatilamadi: {e}"
            try:
                son = t0 + timeout
                while True:
                    try:
                        code = proc.wait(timeout=max(0.0, min(CIKTI_DENETIM_ARALIGI, son - time.monotonic())))
                        return code, False, time.monotonic() - t0, None
                    except subprocess.TimeoutExpired:
                        if time.monotonic() >= son:
                            raise
                    if _DURDUR.is_set():
                        raise CagriKesildi
                    # Kontrolden çıkan bir CLI diski doldurmasın: çıktı sınırı aşılınca süreç durdurulur.
                    if os.fstat(out.fileno()).st_size + os.fstat(err.fileno()).st_size > CIKTI_SINIRI:
                        kill_tree(proc)
                        return proc.returncode, False, time.monotonic() - t0, (
                            f"çıktı sınırı aşıldı ({CIKTI_SINIRI // (1024 * 1024)} MB); çağrı durduruldu")
            except subprocess.TimeoutExpired:
                kill_tree(proc)
                return proc.returncode, True, time.monotonic() - t0, None
            except BaseException:                 # Ctrl+C vb.: alt süreç ağacı geride kalmasın
                kill_tree(proc)
                raise
    finally:
        if stdin_path:
            stdin.close()


def _tail(s: str, n: int = 300) -> str:
    s = s.strip()
    return s[-n:] if s else ""
