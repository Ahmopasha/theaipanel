"""Ollama adaptörü: bu bilgisayarda çalışan Ollama'daki yerel modellere doğrudan istek.

Arada CLI yoktur. Ollama'nın `/api/chat` uç noktasına yalnızca istem gönderilir; model dosya, araç ya da komut
erişimi görmez (istekte araç tanımı yoktur), oturum tutulmaz. İstek, panelin kendi Python'uyla ayrı bir süreçte
(`ollama_istek.py`, `python -I`) ve panelin boş çağrı klasöründe atılır: zaman aşımı, ham çıktı dosyaları ve kullanım
kaydı öteki adaptörlerle aynı yoldan yürür.

Adres yalnızca bu bilgisayar olabilir (localhost): metin makineden çıkmaz. Anahtar yoktur.

Ollama, bağlam penceresine sığmayan istemi sessizce keser. Bu yüzden bağlam boyu (`num_ctx`) her çağrıda istemin
uzunluğuna göre hesaplanır; `ollama.max_ctx` sınırını aşacaksa çağrı yapılmaz, yanıtta istem kesilmiş görünüyorsa
sonuç hata sayılır. Yarım metinle inceleme yapılmaz.

Bütün rolleri alabilir. Düzelticide metin kipindedir (text_edit): taslak istemde gider, düzeltilmiş metin yanıtta
gelir, dosyayı panel yazar.
"""
from __future__ import annotations

import http.client
import json
import math
import pathlib
import sys
import urllib.error
import urllib.request

from .base import Adapter, AdapterInfo, Invocation, endpoint_host
from .ollama_istek import MODEL_ADI, adres_gecerli

VARSAYILAN_ADRES = "http://127.0.0.1:11434"
VARSAYILAN_AZAMI_BAGLAM = 32768
EN_AZ_BAGLAM = 8192
YANIT_PAYI = 6144            # hakemin yanıtı (bulgular, JSON) için bağlamda ayrılan yer
_BETIK = pathlib.Path(__file__).with_name("ollama_istek.py")
SORGU_SURESI = 3


def _ayarlar(cfg: dict) -> tuple[str | None, int]:
    """(base_url, max_ctx): yapılandırmanın ollama bölümünden. Bağlam sınırı makinenin belleğine bağlıdır; bu
    yüzden çalışmaya değil bilgisayara özgü genel bir ayardır."""
    bolum = cfg.get("ollama") if isinstance(cfg.get("ollama"), dict) else {}
    adres = bolum.get("base_url", VARSAYILAN_ADRES)
    azami = bolum.get("max_ctx")
    if isinstance(azami, bool) or not isinstance(azami, int) or not EN_AZ_BAGLAM <= azami <= 1048576:
        azami = VARSAYILAN_AZAMI_BAGLAM
    return (adres.strip() if isinstance(adres, str) and adres.strip() else None), azami


def baglam_boyu(istem: str, azami: int, *, duzeltici: bool = False) -> tuple[int, int, int]:
    """(num_ctx, tahmini istem token'ı, yanıta en az kalması gereken yer). Tahmin bilerek cömerttir (Türkçe metinde
    token başına ~3 bayt). Düzeltici metnin tamamını yanıtında yeniden yazar: yanıt payına istem kadar yer eklenir."""
    tahmin = math.ceil(len(istem.encode("utf-8")) / 3)
    en_az = 2048 + (tahmin if duzeltici else 0)
    gereken = tahmin + YANIT_PAYI + (tahmin if duzeltici else 0)
    boy = max(EN_AZ_BAGLAM, math.ceil(gereken / 2048) * 2048)
    return min(boy, azami), tahmin, en_az


def _ac(adres: str, yol: str, sure: float):
    istek = urllib.request.Request(adres.rstrip("/") + yol, headers={"Accept": "application/json",
                                                                     "User-Agent": "theaipanel"})
    acici = urllib.request.build_opener(_YonlendirmeYok, urllib.request.ProxyHandler({}))
    with acici.open(istek, timeout=sure) as yanit:
        return json.loads(yanit.read(1024 * 1024).decode("utf-8"))


def kurulu_modeller(adres: str | None) -> list[str] | None:
    """Ollama'daki modellerin adları (`/api/tags`); sunucuya ulaşılamazsa None."""
    if not adres_gecerli(adres):
        return None
    try:
        veri = _ac(adres, "/api/tags", SORGU_SURESI)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, UnicodeDecodeError):
        return None
    ogeler = veri.get("models") if isinstance(veri, dict) else None
    if not isinstance(ogeler, list):
        return None
    return sorted({o["name"] for o in ogeler if isinstance(o, dict) and isinstance(o.get("name"), str)
                   and MODEL_ADI.fullmatch(o["name"])})


def _sorunlar(adres: str | None, cfg: dict) -> list[tuple[str, str]]:
    if not adres_gecerli(adres):
        return [("ollama.base_url bu bilgisayarda bir adres olmalı (ör. http://127.0.0.1:11434; uzak sunucuya "
                 "izin verilmez, metin makineden çıkmaz)",
                 "ollama.base_url must be an address on this computer (e.g. http://127.0.0.1:11434; remote servers "
                 "are not allowed, the text never leaves the machine)")]
    modeller = kurulu_modeller(adres)
    if modeller is None:
        if not _ollama_kurulu():
            return [("Ollama kurulu değil (kurmak için: theaipanel ollama install ya da web arayüzünde Yerel "
                     "modeller sayfası)",
                     "Ollama is not installed (to install it: theaipanel ollama install or the Local models page "
                     "in the web interface)")]
        return [(f"Ollama {endpoint_host(adres)} adresinde çalışmıyor; panel inceleme başlarken onu kendisi "
                 f"başlatır (hemen başlatmak için: theaipanel ollama start)",
                 f"Ollama is not running at {endpoint_host(adres)}; the panel starts it itself when a review "
                 f"begins (to start it now: theaipanel ollama start)")]
    sorunlar = []
    for e in _roller(cfg):
        if e.get("adapter") != "ollama":
            continue
        m = e.get("model")
        if not m:
            s = ("Ollama rolü için model yazılmalı (Ayarlar'daki listeden seçin)",
                 "an Ollama role needs a model (pick one from the list in Settings)")
        elif m not in modeller and f"{m}:latest" not in modeller:
            s = (f"{m} modeli indirilmemiş (indirmek için: theaipanel ollama pull {m})",
                 f"model {m} is not downloaded (to download it: theaipanel ollama pull {m})")
        else:
            continue
        if s not in sorunlar:
            sorunlar.append(s)
    return sorunlar


class OllamaAdapter(Adapter):
    info = AdapterInfo(
        name="ollama", brand="Ollama", bin_name=None, install_url="https://ollama.com",
        data_note="Metin bu bilgisayardan çıkmaz (Ollama'daki yerel model).",
        data_note_en="The text never leaves this computer (local model in Ollama).",
        efforts=(), effort_key="effort", forbidden_efforts={},
        prompt_channel="stdin", can_edit=True, text_edit=True,
        isolation=("Arada CLI yok: panel bu bilgisayardaki Ollama'ya yalnızca istemi gönderir; istekte araç tanımı "
                   "yoktur.",
                   "Model dosya, araç ya da komut erişimi görmez; oturum tutulmaz. Uzak adrese izin verilmez.",
                   "Düzelticide de dosya erişimi yok: düzeltilmiş metni yanıtında verir, dosyayı panel yazar."),
        auth_args=None, models_args=None, yerlesik=True,
    )
    name = info.name

    @classmethod
    def yerlesik_surum(cls, cfg: dict) -> str | None:
        from .. import yerel_model
        try:
            yerel_model.baslat(cfg)          # sınamadan önce servis kapalıysa açılır
            return yerel_model.surum(yerel_model.adres(cfg)) or "?"
        except yerel_model.YerelHata:
            return None

    @classmethod
    def kurulu_mu(cls) -> bool:
        return _ollama_kurulu()

    @classmethod
    def config_options(cls, entry: dict, cfg: dict) -> dict:
        adres, azami = _ayarlar(cfg)
        return {"base_url": adres, "max_ctx": azami}

    @classmethod
    def configured_endpoint(cls, cfg: dict, env=None) -> dict | None:
        host = endpoint_host(_ayarlar(cfg)[0])
        return {"env": "ollama.base_url", "host": host} if host else None

    @classmethod
    def config_status(cls, cfg: dict, env=None) -> dict:
        from ..dil import _
        sorunlar = _sorunlar(_ayarlar(cfg)[0], cfg)
        return {"ready": not sorunlar, "api_key_env": None, "problems": [_(*s) for s in sorunlar]}

    @classmethod
    def model_list_note(cls, cfg: dict) -> str | None:
        from ..dil import _
        sorunlar = _sorunlar(_ayarlar(cfg)[0], {})
        if sorunlar:
            return _(f"Model listesi Ollama'dan alınamadı: {_(*sorunlar[0])}.",
                     f"Could not get the model list from Ollama: {_(*sorunlar[0])}.")
        return _("Ollama'da kurulu model yok. Yerel modeller sayfasından ya da `theaipanel ollama pull <model>` ile bir model "
                 "indirin.",
                 "No model is installed in Ollama. Download one on the Local models page or with "
                 "`theaipanel ollama pull <model>`.")

    @classmethod
    def list_models_cfg(cls, cfg: dict) -> list[tuple[str, str]] | None:
        adlar = kurulu_modeller(_ayarlar(cfg)[0])
        if not adlar:
            return None
        return [(ad, ad) for ad in adlar]

    def precheck(self) -> str | None:
        from ..dil import _
        if not adres_gecerli(self.options.get("base_url")):
            return "ollama: " + _(*_sorunlar(self.options.get("base_url"), {})[0])
        if not self.model:
            return "ollama: " + _("model yazılmalı", "a model is required")
        if not MODEL_ADI.fullmatch(self.model):
            return "ollama: " + _("geçersiz model adı", "invalid model name")
        if self.options.get("otomatik_baslat", True):
            from .. import yerel_model
            try:                        # servis kapalıysa panel kendisi başlatır (kullanıcı Ollama ile uğraşmaz)
                yerel_model.baslat({"ollama": {"base_url": self.options["base_url"]}})
            except yerel_model.YerelHata as e:
                return f"ollama: {e}"
        return None

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        azami = int(self.options.get("max_ctx") or VARSAYILAN_AZAMI_BAGLAM)
        boy, tahmin, en_az = baglam_boyu(prompt_text, azami, duzeltici=bool(self.options.get("edit")))
        if tahmin + en_az > azami:
            raise ValueError(f"istem yaklaşık {tahmin} token; ollama.max_ctx ({azami}) içine sığmaz. Metni bölün ya "
                             f"da belleğiniz yetiyorsa ayar dosyasında ollama.max_ctx değerini artırın")
        # yanıt sınırı: hakemin yanıt payı (düzelticide metin kadar fazlası); bağlamda kalan yeri aşmaz
        yanit_siniri = max(512, min(boy - tahmin, YANIT_PAYI + (tahmin if self.options.get("edit") else 0)))
        env = {"OLLAMA_ISTEK_ADRES": self.options["base_url"], "OLLAMA_ISTEK_MODEL": self.model,
               "OLLAMA_ISTEK_SURE": str(max(1, int(timeout) - 5)), "OLLAMA_ISTEK_BAGLAM": str(boy),
               "OLLAMA_ISTEK_YANIT": str(yanit_siniri)}
        return Invocation([sys.executable, "-I", str(_BETIK)], stdin_text=prompt_text, env=env)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        try:
            zarf = json.loads(stdout) if stdout.strip() else None      # betik tek bir JSON nesnesi yazar
        except ValueError:
            zarf = None
        if not isinstance(zarf, dict):
            kuyruk = stderr.strip()[-200:]
            return "", None, None, f"ollama isteği çıktı vermedi (çıkış {exit_code}) {kuyruk}".strip()
        if "hata" in zarf:
            ayrinti = zarf.get("ayrinti") if isinstance(zarf.get("ayrinti"), str) else ""
            hata = f"ollama: {str(zarf['hata'])[:100]} {ayrinti[:200]}".strip()
            if zarf["hata"] == "HTTP 404" and "not found" in ayrinti:
                hata += f" (indirmek için: theaipanel ollama pull {self.model})"
            if zarf["hata"] == "zaman aşımı":           # istek betiği kendi süresini aştı: kesinti
                from .base import FailureKind, TurluHata
                hata = TurluHata(hata, FailureKind.INTERRUPTED)
            return "", None, None, hata
        metin = zarf.get("metin")
        if not isinstance(metin, str):
            return "", None, None, "ollama: beklenmeyen yanıt biçimi"
        model = zarf.get("model") if isinstance(zarf.get("model"), str) and MODEL_ADI.fullmatch(zarf["model"]) \
            else None
        girdi, cikti, baglam = _sayac(zarf.get("girdi")), _sayac(zarf.get("cikti")), _sayac(zarf.get("baglam"))
        usage = {k: v for k, v in (("prompt_tokens", girdi), ("completion_tokens", cikti)) if v is not None} or None
        hata = None
        if baglam and girdi is not None and girdi >= baglam - 16:
            # Ollama sığmayan istemi baştan keser; model metnin yalnızca bir kısmını görmüştür.
            hata = (f"ollama: istem bağlam penceresine ({baglam} token) sığmadı ve kesildi; inceleme geçersiz. "
                    f"ollama.max_ctx değerini artırın ya da metni bölün")
        elif zarf.get("bitis") == "length":
            hata = ("ollama: model yanıtını bitirmedi, yanıt sınırında kesildi. Model talimatlara uymuyor olabilir "
                    "(ör. sohbet eğitimi almamış ham/base model)")
        return metin, model or self.model, usage, hata


def _sayac(deger) -> int | None:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return None
    if isinstance(deger, float) and not math.isfinite(deger):
        return None
    return int(deger) if deger >= 0 else None


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _ollama_kurulu() -> bool:
    from ..yerel_model import ollama_yolu
    return ollama_yolu() is not None


def _roller(cfg: dict) -> list[dict]:
    roller = [r for r in cfg.get("reviewers") or [] if isinstance(r, dict) and r.get("enabled", True)]
    roller += [cfg[k] for k in ("editor", "reviser") if isinstance(cfg.get(k), dict)]
    h = cfg.get("holdout")
    if isinstance(h, dict) and h.get("adapter"):
        roller.append(h)
    return roller
