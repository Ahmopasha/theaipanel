"""Yerel modelleri (Ollama) panelden yönetmek: Ollama'yı kurmak, başlatmak, model indirmek, listelemek ve silmek.

Kullanıcı yalnızca panelle uğraşır; panel bu işleri arka planda Ollama'nın kendi yerel servisi (HTTP API) üzerinden
yapar. Ollama'nın komutunu yalnızca iki iş için çalıştırır: servisi başlatmak (`ollama serve`) ve kurulum/kaldırma
(Homebrew ya da winget). Hiçbir şey kullanıcının onayı olmadan kurulmaz, indirilmez ya da silinmez: komut satırı
sorar, web arayüzü onay penceresi gösterir. İndirmeden önce modelin boyutu, boş disk ve bellek söylenir.

Panel yalnızca kendi kurduğunu kaldırır: kurduğu Ollama'yı ve indirdiği modelleri `kurulum_kaydi` ile kaydeder;
kullanıcının kendi kurduğu Ollama'yı ve başka yollarla indirdiği modelleri kaldırmaz.

Servis yalnızca bu bilgisayara bağlanır (OLLAMA_HOST=127.0.0.1:<port>). Panelin başlattığı servisin süreç numarası
önbellek klasöründe tutulur; panel yalnızca kendi başlattığını durdurur.
"""
from __future__ import annotations

import http.client
import json
import os
import pathlib
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from . import kurulum_kaydi as kayit
from .adapters.ollama import VARSAYILAN_ADRES, _ayarlar
from .adapters.ollama_istek import MODEL_ADI, adres_gecerli
from .dil import _

KAYIT = "https://registry.ollama.ai"
HF_KAYIT = "https://huggingface.co"          # hf.co/... adları (Hugging Face'in Ollama uyumlu kaydı)
MAC_ZIP = "https://ollama.com/download/Ollama-darwin.zip"
ONERILEN = ("qwen3:8b", "qwen3:14b", "gemma3:12b")
_ARAMA_YOLLARI = ("/opt/homebrew/bin/ollama", "/usr/local/bin/ollama",
                  "/Applications/Ollama.app/Contents/Resources/ollama",
                  "~/Applications/Ollama.app/Contents/Resources/ollama")


class YerelHata(Exception):
    """Kullanıcıya gösterilecek, Türkçe bir neden."""


# --- yerler ----------------------------------------------------------------
def onbellek() -> pathlib.Path:
    kok = os.environ.get("XDG_CACHE_HOME")
    return (pathlib.Path(kok) if kok else pathlib.Path.home() / ".cache") / "theaipanel"


def _pid_dosyasi() -> pathlib.Path:
    return onbellek() / "ollama-serve.pid"


def modeller_klasoru() -> pathlib.Path:
    kok = os.environ.get("OLLAMA_MODELS")
    return pathlib.Path(kok).expanduser() if kok else pathlib.Path.home() / ".ollama" / "models"


def ollama_yolu() -> str | None:
    bulunan = shutil.which("ollama")
    if bulunan:
        return bulunan
    for aday in _ARAMA_YOLLARI:
        yol = pathlib.Path(aday).expanduser()
        if yol.is_file() and os.access(yol, os.X_OK):
            return str(yol)
    return None


def adres(cfg: dict) -> str:
    a = _ayarlar(cfg)[0]
    if not adres_gecerli(a):
        raise YerelHata(_("ollama.base_url bu bilgisayarda bir adres olmalı (ör. http://127.0.0.1:11434)",
                          "ollama.base_url must be an address on this computer (e.g. http://127.0.0.1:11434)"))
    return a.rstrip("/")


# --- HTTP ------------------------------------------------------------------
class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _istek(url: str, *, yontem="GET", govde=None, sure=5.0, basliklar=None, yerel=True):
    veri = json.dumps(govde).encode("utf-8") if govde is not None else None
    h = {"Accept": "application/json", "User-Agent": "theaipanel", **(basliklar or {})}
    if veri is not None:
        h["Content-Type"] = "application/json"
    istek = urllib.request.Request(url, data=veri, method=yontem, headers=h)
    isleyiciler = [_YonlendirmeYok]
    if yerel:
        isleyiciler.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*isleyiciler).open(istek, timeout=sure)


def _ag_hatalari():
    return (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, UnicodeDecodeError)


def surum(a: str) -> str | None:
    """Servis çalışıyorsa Ollama sürümü, yoksa None."""
    try:
        with _istek(a + "/api/version", sure=2) as y:
            v = json.loads(y.read(65536).decode("utf-8")).get("version")
        return v if isinstance(v, str) and len(v) < 40 else "?"
    except _ag_hatalari():
        return None


def sablon_uyarisi(cfg: dict, ad: str) -> str | None:
    """Modelin sohbet şablonu yoksa (ham/base model: istem olduğu gibi verilir) kullanıcıya bir uyarı."""
    try:
        with _istek(adres(cfg) + "/api/show", yontem="POST", govde={"model": ad}, sure=10) as y:
            sablon = json.loads(y.read(4 * 1024 * 1024).decode("utf-8")).get("template")
    except (_ag_hatalari(), ValueError, YerelHata):
        return None
    if isinstance(sablon, str) and sablon.strip() in ("", "{{ .Prompt }}"):
        return _("Uyarı: bu modelin sohbet şablonu yok; büyük olasılıkla sohbet ya da talimat eğitimi almamış ham "
                 "(base) bir model. Hakemlik gibi talimat isteyen işlerde yanıtını bitirmeyebilir ya da kendini "
                 "tekrarlayabilir. Önce kısa bir inceleme ile deneyin.",
                 "Warning: this model has no chat template; it is most likely a raw (base) model without chat or "
                 "instruction training. On instruction tasks such as reviewing it may not finish its answer or may "
                 "repeat itself. Try it on a short review first.")
    return None


def modeller(a: str) -> list[dict]:
    """[{"ad", "boyut"}]: Ollama'da kurulu modeller."""
    try:
        with _istek(a + "/api/tags", sure=5) as y:
            veri = json.loads(y.read(4 * 1024 * 1024).decode("utf-8"))
    except _ag_hatalari() as e:
        raise YerelHata(_(f"Ollama'ya ulaşılamadı: {e}", f"could not reach Ollama: {e}")) from None
    sonuc = []
    for o in veri.get("models") or [] if isinstance(veri, dict) else []:
        if isinstance(o, dict) and isinstance(o.get("name"), str) and MODEL_ADI.fullmatch(o["name"]):
            boyut = o.get("size") if isinstance(o.get("size"), int) and o["size"] >= 0 else None
            sonuc.append({"ad": o["name"], "boyut": boyut})
    return sorted(sonuc, key=lambda m: m["ad"])


# --- model adı ve boyutu ---------------------------------------------------
def model_adi_dogrula(ad) -> str:
    if not isinstance(ad, str) or not MODEL_ADI.fullmatch(ad.strip()) or ".." in ad:
        raise YerelHata(_("geçersiz model adı (ör. qwen3:14b)", "invalid model name (e.g. qwen3:14b)"))
    return ad.strip()


def _kayit_yolu(ad: str) -> tuple[str, str, str] | None:
    """Modelin kaydı, deposu ve etiketi: Ollama kitaplığı (registry.ollama.ai) ya da Hugging Face (hf.co/...).
    Bilinmeyen kayıt için None."""
    govde, _, etiket = ad.partition(":")
    parcalar = govde.split("/")
    if len(parcalar) == 3 and parcalar[0].lower() in ("hf.co", "huggingface.co"):
        depo = "/".join(parcalar[1:])
        if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", depo):
            return None
        return HF_KAYIT, depo, (etiket or "latest")
    if len(parcalar) == 1:
        depo = "library/" + parcalar[0]
    elif len(parcalar) == 2 and "." not in parcalar[0]:
        depo = govde
    else:
        return None
    if not re.fullmatch(r"[a-z0-9._-]+/[a-z0-9._-]+", depo.lower()):
        return None
    return KAYIT, depo.lower(), (etiket or "latest")


def model_boyutu(ad: str) -> int | None:
    """İndirilecek toplam bayt (kaydın manifest'inden); bilinmiyorsa None. Model yoksa YerelHata."""
    yol = _kayit_yolu(ad)
    if yol is None:
        return None
    kayit, depo, etiket = yol
    url = f"{kayit}/v2/{urllib.parse.quote(depo)}/manifests/{urllib.parse.quote(etiket)}"
    try:
        with _istek(url, sure=10, yerel=False, basliklar={
                "Accept": "application/vnd.docker.distribution.manifest.v2+json"}) as y:
            veri = json.loads(y.read(1024 * 1024).decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):            # Hugging Face olmayan etikete 400 döner
            raise YerelHata(_(f"{ad} adında bir model bulunamadı", f"no model named {ad} was found")) from None
        return None
    except _ag_hatalari():
        return None
    katmanlar = (veri.get("layers") or []) + [veri.get("config") or {}] if isinstance(veri, dict) else []
    toplam = sum(k["size"] for k in katmanlar if isinstance(k, dict) and isinstance(k.get("size"), int)
                 and k["size"] >= 0)
    return toplam or None


def bellek() -> int | None:
    """Fiziksel bellek (bayt)."""
    try:
        if sys.platform == "darwin":
            return int(subprocess.run([shutil.which("sysctl") or "/usr/sbin/sysctl", "-n", "hw.memsize"], capture_output=True, text=True,
                                      timeout=5).stdout.strip())
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        return None


def bos_disk() -> int | None:
    yol = modeller_klasoru()
    try:                                    # Python 3.12 ve öncesinde exists() izin hatasını yükseltir
        while not yol.exists() and yol != yol.parent:
            yol = yol.parent
        return shutil.disk_usage(yol).free
    except OSError:
        return None


def gb(bayt: int | None) -> str:
    if bayt is None:
        return _("bilinmiyor", "unknown")
    return f"{bayt / 1e9:.1f} GB".replace(".", ",")


def indirme_ozeti(ad: str) -> dict:
    """İndirmeden önce kullanıcıya söylenecekler: boyut, boş disk, bellek ve uyarılar."""
    ad = model_adi_dogrula(ad)
    boyut, disk, ram = model_boyutu(ad), bos_disk(), bellek()
    uyarilar = []
    if boyut and disk is not None and boyut + 2e9 > disk:
        uyarilar.append(_(f"Diskte yer yetmiyor: model {gb(boyut)}, boş yer {gb(disk)}.",
                          f"Not enough disk space: the model is {gb(boyut)}, free space is {gb(disk)}."))
    if boyut and ram and boyut > ram * 0.6:
        uyarilar.append(_(f"Bu model belleğiniz ({gb(ram)}) için büyük; çok yavaş çalışabilir ya da hiç "
                          f"çalışmayabilir.",
                          f"This model is large for your memory ({gb(ram)}); it may run very slowly or not at all."))
    return {"model": ad, "boyut": boyut, "bos_disk": disk, "bellek": ram, "uyarilar": uyarilar,
            "klasor": str(modeller_klasoru())}


# --- servis ----------------------------------------------------------------
def _port(a: str) -> int:
    return urllib.parse.urlsplit(a).port or 11434


def baslat(cfg: dict, bekle: float = 20.0) -> dict:
    """Servis çalışmıyorsa (ve Ollama kuruluysa) arka planda başlatır. {"surum", "baslatildi"}."""
    a = adres(cfg)
    v = surum(a)
    if v:
        return {"surum": v, "baslatildi": False}
    yol = ollama_yolu()
    if not yol:
        raise YerelHata(_("Ollama kurulu değil. Kurmak için: theaipanel ollama install (ya da web arayüzünde "
                          "Yerel modeller → Ollama'yı kur).",
                          "Ollama is not installed. To install it: theaipanel ollama install (or in the web "
                          "interface: Local models → Install Ollama)."))
    onbellek().mkdir(parents=True, exist_ok=True)
    gunluk = open(onbellek() / "ollama-serve.log", "ab")
    env = dict(os.environ)
    env["OLLAMA_HOST"] = f"127.0.0.1:{_port(a)}"      # yalnızca bu bilgisayar
    ek = {"start_new_session": True} if os.name != "nt" else {
        "creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)}
    try:
        p = subprocess.Popen([yol, "serve"], stdin=subprocess.DEVNULL, stdout=gunluk, stderr=gunluk, env=env,
                             cwd=str(onbellek()), **ek)
    finally:
        gunluk.close()
    _pid_dosyasi().write_text(str(p.pid), encoding="utf-8")
    _SURECLER[p.pid] = p          # süreç nesnesi tutulur: durdurulunca beklenip kaydı kapatılır (zombi kalmaz)
    son = time.monotonic() + bekle
    while time.monotonic() < son:
        v = surum(a)
        if v:
            return {"surum": v, "baslatildi": True}
        if p.poll() is not None:
            break
        time.sleep(0.3)
    raise YerelHata(_(f"Ollama başlatılamadı; ayrıntı: {onbellek() / 'ollama-serve.log'}",
                      f"Could not start Ollama; details: {onbellek() / 'ollama-serve.log'}"))


# Bu oturumda başlatılan servis süreçleri (pid → Popen).
_SURECLER: dict[int, subprocess.Popen] = {}


def _panelin_sureci() -> int | None:
    try:
        pid = int(_pid_dosyasi().read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    if os.name == "nt":
        return pid
    try:
        komut = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True,
                               timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return pid if "ollama" in komut and "serve" in komut else None


def durdur() -> bool:
    """Yalnızca panelin başlattığı servisi durdurur. Durdurduysa True."""
    pid = _panelin_sureci()
    _pid_dosyasi().unlink(missing_ok=True)
    if pid is None:
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    p = _SURECLER.pop(pid, None)
    if p is not None:
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    return True


# --- indirme ve silme ------------------------------------------------------
def indir(cfg: dict, ad: str, ilerleme=None) -> None:
    """Modeli Ollama'nın /api/pull ucuyla indirir. ilerleme(durum_metni, tamamlanan, toplam) çağrılır."""
    ad = model_adi_dogrula(ad)
    baslat(cfg)
    a = adres(cfg)
    try:
        onceden_var = kayit.tam_ad(ad) in {m["ad"] for m in modeller(a)}
    except YerelHata:
        onceden_var = True          # bilinmiyorsa panelin indirdiği sayılmaz
    katmanlar: dict[str, tuple[int, int]] = {}
    try:
        with _istek(a + "/api/pull", yontem="POST", govde={"model": ad, "stream": True}, sure=600) as y:
            for satir in y:
                try:
                    o = json.loads(satir.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    continue
                if not isinstance(o, dict):
                    continue
                if isinstance(o.get("error"), str):
                    raise YerelHata(_(f"İndirme başarısız: {o['error'][:200]}",
                                      f"Download failed: {o['error'][:200]}"))
                ozet = o.get("digest")
                if isinstance(ozet, str) and isinstance(o.get("total"), int):
                    katmanlar[ozet] = (o.get("completed") if isinstance(o.get("completed"), int) else 0, o["total"])
                if ilerleme:
                    tamam = sum(c for c, _t in katmanlar.values())
                    toplam = sum(t for _c, t in katmanlar.values())
                    ilerleme(str(o.get("status") or "")[:80], tamam, toplam)
                if o.get("status") == "success":
                    if not onceden_var:         # zaten olan model (başka yoldan indirilmiş) panelin sayılmaz
                        kayit.model_ekle(ad)
                    return
    except urllib.error.HTTPError as e:
        raise YerelHata(_(f"İndirme başarısız (HTTP {e.code})", f"Download failed (HTTP {e.code})")) from None
    except _ag_hatalari() as e:
        raise YerelHata(_(f"İndirme yarıda kaldı: {e}", f"Download was interrupted: {e}")) from None
    raise YerelHata(_("İndirme tamamlanmadı", "Download did not complete"))


def panelin_modeli_degil_hatasi(ad: str) -> YerelHata:
    return YerelHata(_(f"{ad} modelini panel indirmedi. Panel yalnızca kendi indirdiği modelleri siler; bu modeli "
                       f"indirdiğiniz yöntemle silin (ör. ollama rm {ad}).",
                       f"The panel did not download {ad}. The panel only removes models it downloaded; remove this "
                       f"one the way you got it (e.g. ollama rm {ad})."))


def sil(cfg: dict, ad: str) -> None:
    """Panelin indirdiği bir modeli siler (onay çağırandan önce alınmış olmalı)."""
    ad = model_adi_dogrula(ad)
    if not kayit.panelin_modeli_mi(ad):
        raise panelin_modeli_degil_hatasi(ad)
    baslat(cfg)
    try:
        with _istek(adres(cfg) + "/api/delete", yontem="DELETE", govde={"model": ad}, sure=60):
            pass
        kayit.model_cikar(ad)
        return
    except urllib.error.HTTPError as e:
        if e.code == 404:
            kayit.model_cikar(ad)
            raise YerelHata(_(f"{ad} kurulu değil", f"{ad} is not installed")) from None
        raise YerelHata(_(f"Silinemedi (HTTP {e.code})", f"Could not remove it (HTTP {e.code})")) from None
    except _ag_hatalari() as e:
        raise YerelHata(_(f"Silinemedi: {e}", f"Could not remove it: {e}")) from None


def rollerde_kullanilan(cfg: dict, ad: str) -> list[str]:
    """Genel ayarda bu modeli kullanan roller (silmeden önce uyarı için)."""
    from .conditions import roles
    try:
        return sorted(r for r, e in roles(cfg).items() if e.get("adapter") == "ollama" and e.get("model") in
                      (ad, ad.removesuffix(":latest")))
    except Exception:
        return []


# --- Ollama'nın kendisini kurmak ve kaldırmak ------------------------------
def kurulum_plani() -> dict:
    """{"yontem", "aciklama", "komut"|None, "boyut"}: bu bilgisayarda Ollama nasıl kurulur."""
    if ollama_yolu():
        return {"yontem": "kurulu", "aciklama": _("Ollama zaten kurulu.", "Ollama is already installed."),
                "komut": None}
    sistem = platform.system()
    if sistem == "Darwin" and shutil.which("brew"):
        return {"yontem": "brew", "komut": [shutil.which("brew"), "install", "ollama"],
                "aciklama": _("Homebrew ile kurulur (brew install ollama).",
                              "It is installed with Homebrew (brew install ollama).")}
    if sistem == "Darwin":
        return {"yontem": "mac-zip", "komut": None,
                "aciklama": _("Ollama'nın resmi macOS uygulaması ollama.com'dan indirilip ~/Applications klasörüne "
                              "konur; imzası denetlenir.",
                              "Ollama's official macOS app is downloaded from ollama.com into ~/Applications "
                              "; its signature is checked.")}
    if sistem == "Windows" and shutil.which("winget"):
        return {"yontem": "winget", "komut": [shutil.which("winget"), "install", "--id", "Ollama.Ollama", "-e",
                                              "--accept-package-agreements"],
                "aciklama": _("winget ile kurulur (Ollama.Ollama).", "It is installed with winget (Ollama.Ollama).")}
    if sistem == "Linux":
        return {"yontem": "linux", "komut": ["sh", "-c", "curl -fsSL https://ollama.com/install.sh | sh"],
                "aciklama": _("Ollama'nın resmi kurulum betiği çalıştırılır (yönetici parolası sorabilir).",
                              "Ollama's official install script runs (it may ask for an administrator password).")}
    return {"yontem": "yok", "komut": None,
            "aciklama": _("Bu sistemde Ollama'yı panel kuramıyor; https://ollama.com/download adresinden kurun.",
                          "The panel cannot install Ollama on this system; install it from "
                          "https://ollama.com/download.")}


def kur(out=print, *, etkilesimli: bool = True) -> None:
    """Planı uygular. Onay çağırandan önce alınmış olmalıdır."""
    plan = kurulum_plani()
    if plan["yontem"] == "kurulu":
        return
    if plan["yontem"] == "mac-zip":
        _mac_zip_kur(out)
        kayit.ollama_kaydet("app", str(pathlib.Path.home() / "Applications" / "Ollama.app"))
        return
    if plan["yontem"] == "linux" and not etkilesimli:
        raise YerelHata(_("Linux'ta kurulum yönetici parolası ister: terminalde theaipanel ollama install "
                          "çalıştırın.",
                          "On Linux the install needs an administrator password: run theaipanel ollama install "
                          "in a terminal."))
    if not plan["komut"]:
        raise YerelHata(plan["aciklama"])
    env = dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1", HOMEBREW_NO_ENV_HINTS="1")
    sys.stdout.flush()                  # panelin iletileri kurulum programının çıktısından önce görünsün
    p = subprocess.run(plan["komut"], env=env, stdin=None if etkilesimli else subprocess.DEVNULL,
                       capture_output=not etkilesimli, text=True)
    if p.returncode != 0 or not ollama_yolu():
        kuyruk = (p.stderr or "")[-300:] if not etkilesimli else ""
        raise YerelHata(_(f"Ollama kurulamadı (çıkış {p.returncode}). {kuyruk}",
                          f"Could not install Ollama (exit {p.returncode}). {kuyruk}").strip())
    kayit.ollama_kaydet(plan["yontem"], ollama_yolu())


def _mac_zip_kur(out) -> None:
    import tempfile
    hedef_kok = pathlib.Path.home() / "Applications"
    with tempfile.TemporaryDirectory(prefix="theaipanel-ollama-") as d:
        zip_yolu = pathlib.Path(d) / "Ollama-darwin.zip"
        out(_("Ollama indiriliyor...", "Downloading Ollama..."))
        try:
            with urllib.request.build_opener().open(urllib.request.Request(
                    MAC_ZIP, headers={"User-Agent": "theaipanel"}), timeout=600) as y, open(zip_yolu, "wb") as f:
                shutil.copyfileobj(y, f)
        except _ag_hatalari() as e:
            raise YerelHata(_(f"Ollama indirilemedi: {e}", f"Could not download Ollama: {e}")) from None
        # ditto, macOS uygulama paketlerindeki izinleri ve bağlantıları korur
        acik = pathlib.Path(d) / "acik"
        if subprocess.run(["ditto", "-x", "-k", str(zip_yolu), str(acik)], capture_output=True).returncode != 0:
            raise YerelHata(_("İndirilen dosya açılamadı", "Could not unpack the download"))
        uyg = acik / "Ollama.app"
        # İmza bütün mü, Apple onaylı bir geliştirici kimliği mi (Gatekeeper) ve imzalayan Ollama mı?
        imza = subprocess.run(["codesign", "-dv", "--verbose=2", str(uyg)], capture_output=True, text=True)
        dogru = subprocess.run(["codesign", "--verify", "--deep", "--strict", str(uyg)], capture_output=True)
        kapi = subprocess.run(["spctl", "--assess", "--type", "execute", str(uyg)], capture_output=True)
        imzalayan = re.search(r"^Authority=Developer ID Application: (.+)$", imza.stderr, re.M)
        if dogru.returncode != 0 or kapi.returncode != 0 or not imzalayan or "ollama" not in imzalayan.group(1).lower():
            raise YerelHata(_("İndirilen Ollama'nın imzası doğrulanamadı; kurulmadı.",
                              "The downloaded Ollama's signature could not be verified; nothing was installed."))
        hedef_kok.mkdir(exist_ok=True)
        hedef = hedef_kok / "Ollama.app"
        if hedef.exists():
            raise YerelHata(_(f"{hedef} zaten var", f"{hedef} already exists"))
        shutil.move(str(uyg), str(hedef))


def kaldirma_plani() -> dict:
    """{"yontem", "komut", "panelin", ...}. panelin: bu Ollama'yı panel mi kurdu (kayda göre)."""
    plan = _kaldirma_yolu()
    k = kayit.ollama_kaydi()
    if not k or plan["yontem"] == "yok":
        plan["panelin"] = False
    elif plan["yontem"] == "app":
        plan["panelin"] = k["yontem"] == "app" and os.path.realpath(k.get("yol") or "") == os.path.realpath(
            plan["uygulama"])
    elif plan["yontem"] == "elle":
        plan["panelin"] = k["yontem"] == "linux"
    else:
        plan["panelin"] = k["yontem"] == plan["yontem"]
    return plan


def panelin_ollamasi_degil_hatasi(yol: str | None) -> YerelHata:
    yer = f" ({yol})" if yol else ""
    return YerelHata(_(f"Bu Ollama'yı panel kurmadı{yer}. Panel yalnızca kendi kurduğu Ollama'yı kaldırır; onu "
                       "kurduğunuz yöntemle kaldırın.",
                       f"The panel did not install this Ollama{yer}. The panel only uninstalls an Ollama it installed; "
                       "uninstall it the way you installed it."))


def _kaldirma_yolu() -> dict:
    yol = ollama_yolu()
    if not yol:
        return {"yontem": "yok", "komut": None}
    if "/Cellar/" in os.path.realpath(yol) and shutil.which("brew"):
        return {"yontem": "brew", "komut": [shutil.which("brew"), "uninstall", "ollama"]}
    if sys.platform == "win32" and shutil.which("winget"):
        return {"yontem": "winget", "komut": [shutil.which("winget"), "uninstall", "--id", "Ollama.Ollama", "-e"]}
    uyg = next((p for p in pathlib.Path(os.path.realpath(yol)).parents if p.suffix == ".app"), None)
    if uyg is not None:
        return {"yontem": "app", "komut": None, "uygulama": str(uyg)}
    return {"yontem": "elle", "komut": None, "yol": yol}


def panelin_modellerini_sil(cfg: dict) -> tuple[list[str], list[str]]:
    """Panelin indirdiği (kayıttaki) modelleri siler. (yapılanlar, hatalar). Ollama kurulu olmalı."""
    yapilan, hatalar = [], []
    adlar = kayit.modeller()
    if not adlar:
        return yapilan, hatalar
    baslat(cfg)
    kurulu = {m["ad"] for m in modeller(adres(cfg))}
    for ad in adlar:
        if ad not in kurulu:
            kayit.model_cikar(ad)       # kullanıcı başka yoldan silmiş
            continue
        try:
            sil(cfg, ad)
            yapilan.append(_(f"Model silindi: {ad}", f"Model removed: {ad}"))
        except YerelHata as e:
            hatalar.append(str(e))
    return yapilan, hatalar


def panelin_modelleri(cfg: dict, *, baslatabilir: bool = True) -> list[dict]:
    """Kayıttaki ve hâlâ kurulu olan modeller: [{"ad", "boyut"}]. Ollama çalışmıyorsa başlatır.
    baslatabilir=False (önizleme): hiçbir şeyi başlatmaz, durumu değiştirmez; Ollama kapalıysa kayıttaki adlar
    "kurulu mu bilinmiyor" işaretiyle döner (boyut None, "belirsiz": True)."""
    adlar = kayit.modeller()
    if not adlar:
        return []
    if not baslatabilir:
        try:
            return [m for m in modeller(adres(cfg)) if m["ad"] in adlar]
        except YerelHata:
            return [{"ad": ad, "boyut": None, "belirsiz": True} for ad in sorted(adlar)]
    baslat(cfg)
    return [m for m in modeller(adres(cfg)) if m["ad"] in adlar]


def kaldir(out=print, *, modelleri_de: bool = False, cfg: dict | None = None) -> list[str]:
    """Panelin kurduğu Ollama'yı kaldırır (onay çağırandan önce alınmış olmalı). modelleri_de: önce panelin indirdiği
    modeller silinir; başka yollarla indirilen modellere dokunulmaz."""
    from .kaldir import cope_tasi
    yapilan = []
    plan = kaldirma_plani()
    if plan["yontem"] == "yok":
        kayit.ollama_kaydini_sil()
        raise YerelHata(_("Ollama kurulu değil.", "Ollama is not installed."))
    if not plan["panelin"]:
        raise panelin_ollamasi_degil_hatasi(ollama_yolu())
    if plan["yontem"] == "elle":
        raise YerelHata(_("Ollama'yı Linux'ta panel kaldıramıyor; Ollama'nın Linux belgesindeki kaldırma adımlarını "
                          "izleyin: https://github.com/ollama/ollama/blob/main/docs/linux.md",
                          "The panel cannot uninstall Ollama on Linux; follow the uninstall steps in Ollama's Linux "
                          "guide: https://github.com/ollama/ollama/blob/main/docs/linux.md"))
    if modelleri_de:
        silinen, hatalar = panelin_modellerini_sil(cfg or {})
        yapilan += silinen
        if hatalar:
            raise YerelHata(" ".join(hatalar) + _(" Ollama kaldırılmadı.", " Ollama was not uninstalled."))
    durdur()
    if plan["yontem"] in ("brew", "winget"):
        p = subprocess.run(plan["komut"], capture_output=True, text=True)
        if p.returncode != 0:
            raise YerelHata(_(f"Ollama kaldırılamadı: {(p.stderr or '')[-300:]}",
                              f"Could not uninstall Ollama: {(p.stderr or '')[-300:]}"))
        yapilan.append(_("Ollama kaldırıldı.", "Ollama was uninstalled."))
    elif plan["yontem"] == "app":
        yapilan.append(_("Ollama uygulaması Çöp Sepeti'ne taşındı: ", "The Ollama app was moved to the Trash: ")
                       + str(cope_tasi(pathlib.Path(plan["uygulama"]))))
    kayit.ollama_kaydini_sil()
    return yapilan


def klasor_boyutu(yol: pathlib.Path) -> int:
    toplam = 0
    for kok, _d, dosyalar in os.walk(yol):
        for ad in dosyalar:
            try:
                toplam += os.lstat(os.path.join(kok, ad)).st_size
            except OSError:
                pass
    return toplam


def durum(cfg: dict) -> dict:
    """Arayüz ve `theaipanel ollama status` için tek özet."""
    try:
        a = adres(cfg)
    except YerelHata as e:
        return {"kurulu": bool(ollama_yolu()), "calisiyor": False, "hata": str(e), "modeller": []}
    v = surum(a)
    sonuc = {"kurulu": bool(ollama_yolu()) or bool(v), "calisiyor": bool(v), "surum": v, "adres": a,
             "panel_baslatti": _panelin_sureci() is not None, "modeller": [], "bos_disk": bos_disk(),
             "bellek": bellek(), "klasor": str(modeller_klasoru()), "kurulum": kurulum_plani()["aciklama"]}
    if v:
        try:
            sonuc["modeller"] = modeller(a)
        except YerelHata as e:
            sonuc["hata"] = str(e)
        panelinkiler = kayit.modeller()
        for m in sonuc["modeller"]:
            m["panelin"] = m["ad"] in panelinkiler
    return sonuc


__all__ = ["YerelHata", "durum", "baslat", "durdur", "indir", "sil", "indirme_ozeti", "kurulum_plani", "kur",
           "kaldirma_plani", "kaldir", "panelin_modelleri", "panelin_modellerini_sil", "modeller", "model_boyutu", "ollama_yolu", "VARSAYILAN_ADRES", "ONERILEN",
           "gb"]
