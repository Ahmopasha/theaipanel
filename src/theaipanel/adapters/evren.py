"""EVREN adaptörü: EVREN platformunun (Savunma Sanayii Başkanlığı) LLM API'sine doğrudan istek.

Arada CLI yoktur. EVREN'in OpenAI biçimiyle uyumlu `/chat/completions` uç noktasına yalnızca istem gönderilir;
model dosya, araç ya da komut erişimi görmez, oturum tutulmaz. İstek, panelin kendi Python'uyla ayrı bir süreçte
(`evren_istek.py`) atılır: zaman aşımı, ham çıktı dosyaları ve kullanım kaydı öteki adaptörlerle aynı yoldan yürür.

Anahtar yapılandırmaya yazılmaz: panel yalnızca anahtarı tutan ortam değişkeninin ADINI bilir (`evren.api_key_env`,
varsayılan EVREN_API_KEY) ve değeri yalnızca istek sürecine aktarır. Hata metinlerinde maskelenir.

Dosya düzenleyemediği için revizör olamaz (can_edit=False); hakem, editör ve son sınav hakemi olabilir.
"""
from __future__ import annotations

import http.client
import json
import math
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from .base import Adapter, AdapterInfo, Invocation, endpoint_host, maskele
from .evren_istek import MODEL_ADI as _MODEL_ADI, YEREL as YEREL_ADLAR, adres_gecerli

VARSAYILAN_ADRES = "https://evren-llmapi.ssyz.org.tr/v1"
VARSAYILAN_ANAHTAR_DEGISKENI = "EVREN_API_KEY"
# Yalnızca EVREN ile başlayan adlar: Ayarlar ekranından başka bir sırrın (ör. OPENAI_API_KEY) seçilen adrese
# gönderilmesi mümkün olmasın.
_DEGISKEN_ADI = re.compile(r"EVREN[A-Z0-9_]{0,59}")
_BETIK = pathlib.Path(__file__).with_name("evren_istek.py")
MODELLER_SURESI = 5


def _ayarlar(cfg: dict) -> tuple[str | None, str]:
    """(base_url, api_key_env): yapılandırmanın evren bölümünden (bütün EVREN rolleri için tek yer)."""
    bolum = cfg.get("evren") if isinstance(cfg.get("evren"), dict) else {}
    adres = bolum.get("base_url", VARSAYILAN_ADRES)
    degisken = bolum.get("api_key_env")
    degisken = degisken if isinstance(degisken, str) and degisken else VARSAYILAN_ANAHTAR_DEGISKENI
    return (adres.strip() if isinstance(adres, str) and adres.strip() else None), degisken


def _guvenli_adres(adres) -> bool:
    """https:// ya da yalnızca bu makinedeki (localhost) bir ağ geçidi için http://; kullanıcı bilgisi, sorgu,
    parça, boşluk ve denetim karakteri yok (istek betiğiyle aynı doğrulayıcı)."""
    return adres_gecerli(adres)


def degisken_adi_gecerli(ad) -> bool:
    return isinstance(ad, str) and bool(_DEGISKEN_ADI.fullmatch(ad))


def _sorunlar(adres: str | None, degisken: str, env, model: str | None = None, *, model_gerekli=False) -> list:
    sorunlar = []
    if not adres:
        sorunlar.append(("evren.base_url tanimli degil", "evren.base_url is not set"))
    elif not _guvenli_adres(adres):
        sorunlar.append(("evren.base_url https:// ile baslayan gecerli bir adres olmali (http yalnizca localhost "
                         "icin; kullanici bilgisi, sorgu ya da # olmadan)",
                         "evren.base_url must be a valid https:// address (http only for localhost; no user info, "
                         "query or #)"))
    if not degisken_adi_gecerli(degisken):
        # Değer tekrarlanmaz: alana yanlışlıkla anahtarın kendisi yapıştırılmış olabilir.
        sorunlar.append(("evren.api_key_env EVREN ile baslayan bir ortam degiskeni adi olmali (BUYUK_HARF, rakam, _)",
                         "evren.api_key_env must be an environment variable name starting with EVREN (UPPER_CASE, "
                         "digits, _)"))
    elif not env.get(degisken):
        sorunlar.append((f"{degisken} ortam degiskeni tanimli degil (EVREN API anahtariniz; yapilandirmaya yazmayin)",
                         f"environment variable {degisken} is not set (your EVREN API key; do not put it in the config)"))
    if model_gerekli and not model:
        sorunlar.append(("EVREN rolu icin model yazilmali (Ayarlar'daki listeden secin)",
                         "an EVREN role needs a model (pick one from the list in Settings)"))
    elif model and not (isinstance(model, str) and _MODEL_ADI.fullmatch(model)):
        sorunlar.append(("gecersiz EVREN model adi", "invalid EVREN model name"))
    return sorunlar


class EvrenAdapter(Adapter):
    info = AdapterInfo(
        name="evren", brand="EVREN", bin_name=None, install_url="https://evren.ssyz.org.tr",
        data_note="Metin EVREN platformuna (Savunma Sanayii Baskanligi) gonderilir.",
        data_note_en="Text is sent to the EVREN platform (Secretariat of Defence Industries, Türkiye).",
        efforts=(), effort_key="effort", forbidden_efforts={},
        prompt_channel="stdin", can_edit=False,
        isolation=("Arada CLI yok: panel EVREN API'sine yalnizca istemi gonderir.",
                   "Model dosya, arac ya da komut erisimi gormez; oturum tutulmaz.",
                   "Revizor olamaz (dosya duzenleyemez)."),
        auth_args=None, models_args=None, yerlesik=True,
    )
    name = info.name

    @classmethod
    def config_options(cls, entry: dict, cfg: dict) -> dict:
        adres, degisken = _ayarlar(cfg)
        return {"base_url": adres, "api_key_env": degisken}

    @classmethod
    def configured_endpoint(cls, cfg: dict, env=None) -> dict | None:
        host = endpoint_host(_ayarlar(cfg)[0])
        return {"env": "evren.base_url", "host": host} if host else None

    @classmethod
    def config_status(cls, cfg: dict, env=None) -> dict:
        from ..dil import _
        env = os.environ if env is None else env
        adres, degisken = _ayarlar(cfg)
        sorunlar = _sorunlar(adres, degisken, env)
        rollerde = [e for e in _roller(cfg) if e.get("adapter") == "evren"]
        for e in rollerde:
            sorunlar += [s for s in _sorunlar(adres, degisken, {degisken: "x"}, e.get("model"), model_gerekli=True)
                         if s not in sorunlar]
        if isinstance(cfg.get("reviser"), dict) and cfg["reviser"].get("adapter") == "evren":
            sorunlar.append(("EVREN revizor olamaz (dosya duzenleyemez); reviser icin baska bir adaptor secin",
                             "EVREN cannot be the reviser (it cannot edit files); pick another adapter for reviser"))
        return {"ready": not sorunlar, "api_key_env": degisken if degisken_adi_gecerli(degisken) else None, "problems": [_(*s) for s in sorunlar]}

    @classmethod
    def model_list_note(cls, cfg: dict) -> str | None:
        from ..dil import _
        adres, degisken = _ayarlar(cfg)
        sorunlar = _sorunlar(adres, degisken, os.environ)
        if sorunlar:
            neden = "; ".join(_(*s) for s in sorunlar)
            return _(f"Model listesi EVREN'den alinamadi: {neden}. Asagidaki liste ornektir. Anahtari tanimladiktan "
                     f"sonra theaipanel ui'yi ayni terminalden yeniden baslatin.",
                     f"Could not get the model list from EVREN: {neden}. The list below is an example. After setting "
                     f"the key, restart theaipanel ui from the same terminal.")
        return _("Model listesi EVREN'den alinamadi (baglanti kurulamadi ya da anahtar reddedildi). Asagidaki liste "
                 "ornektir; theaipanel preflight ayrintiyi gosterir.",
                 "Could not get the model list from EVREN (no connection or the key was refused). The list below is "
                 "an example; theaipanel preflight shows the details.")

    @classmethod
    def list_models_cfg(cls, cfg: dict) -> list[tuple[str, str]] | None:
        """EVREN'in /models uç noktasındaki modeller; adres ya da anahtar yoksa ya da istek başarısızsa None."""
        adres, degisken = _ayarlar(cfg)
        if _sorunlar(adres, degisken, os.environ):
            return None
        anahtar = os.environ[degisken]
        istek = urllib.request.Request(adres.rstrip("/") + "/models", headers={
            "Authorization": "Bearer " + anahtar, "Accept": "application/json", "User-Agent": "theaipanel"})
        isleyiciler = [_YonlendirmeYok]
        if urllib.parse.urlsplit(adres).hostname in YEREL_ADLAR:
            isleyiciler.append(urllib.request.ProxyHandler({}))
        try:
            with urllib.request.build_opener(*isleyiciler).open(istek, timeout=MODELLER_SURESI) as yanit:
                veri = json.loads(yanit.read(1024 * 1024).decode("utf-8"))
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, UnicodeDecodeError):
            return None
        ogeler = veri.get("data") if isinstance(veri, dict) else None
        if not isinstance(ogeler, list):
            return None
        adlar = sorted({o["id"] for o in ogeler if isinstance(o, dict) and isinstance(o.get("id"), str)
                        and _MODEL_ADI.fullmatch(o["id"]) and anahtar not in o["id"]})
        return [(ad, ad) for ad in adlar] or None

    def precheck(self) -> str | None:
        from ..dil import _
        if self.options.get("edit"):
            return _("evren: revizor olamaz (dosya duzenleyemez)", "evren: cannot be the reviser (cannot edit files)")
        sorunlar = _sorunlar(self.options.get("base_url"),
                             self.options.get("api_key_env") or VARSAYILAN_ANAHTAR_DEGISKENI, os.environ,
                             self.model, model_gerekli=True)
        return "evren: " + "; ".join(_(*s) for s in sorunlar) if sorunlar else None

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        env = {"EVREN_ISTEK_ADRES": self.options["base_url"], "EVREN_ISTEK_MODEL": self.model,
               "EVREN_ISTEK_ANAHTAR": os.environ[self.options.get("api_key_env") or VARSAYILAN_ANAHTAR_DEGISKENI],
               "EVREN_ISTEK_SURE": str(max(1, int(timeout) - 5))}
        return Invocation([sys.executable, "-I", str(_BETIK)], stdin_text=prompt_text, env=env)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        try:
            zarf = json.loads(stdout) if stdout.strip() else None      # betik tek bir JSON nesnesi yazar
        except ValueError:
            zarf = None
        if not isinstance(zarf, dict):
            kuyruk = maskele(stderr.strip()[-200:], os.environ) if stderr.strip() else ""
            return "", None, None, f"evren istegi cikti vermedi (cikis {exit_code}) {kuyruk}".strip()
        if "hata" in zarf:
            ayrinti = zarf.get("ayrinti") if isinstance(zarf.get("ayrinti"), str) else ""
            hata = f"evren: {str(zarf['hata'])[:100]} {ayrinti[:200]}".strip()
            if zarf["hata"] == "HTTP 403" and "terms" in ayrinti:
                # Şartları panel kabul etmez: bu kullanıcının kendi kararıdır (bkz. docs/evren.md).
                from ..dil import _
                hata += _(" [EVREN kullanim sartlarini kendiniz okuyup onaylamalisiniz; panel bunu sizin yerinize "
                          "yapmaz. Bkz. docs/evren.md]",
                          " [You must read and accept EVREN's terms yourself; the panel does not do it for you. "
                          "See docs/en/evren.md]")
            return "", None, None, hata
        metin = zarf.get("metin")
        if not isinstance(metin, str):
            return "", None, None, "evren: beklenmeyen yanit bicimi"
        model = zarf.get("model") if isinstance(zarf.get("model"), str) and _MODEL_ADI.fullmatch(zarf["model"]) \
            else None
        usage = {k: v for k, v in (("prompt_tokens", _sayac(zarf.get("girdi"))),
                                   ("completion_tokens", _sayac(zarf.get("cikti")))) if v is not None} or None
        hata = "evren: yanit uzunluk sinirinda kesildi" if zarf.get("bitis") == "length" else None
        return metin, model, usage, hata


def _sayac(deger) -> int | None:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return None
    if isinstance(deger, float) and not math.isfinite(deger):
        return None
    return int(deger) if deger >= 0 else None


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    """Anahtar taşıyan istek başka bir adrese yönlendirilmesin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _roller(cfg: dict) -> list[dict]:
    roller = [r for r in cfg.get("reviewers") or [] if isinstance(r, dict) and r.get("enabled", True)]
    roller += [cfg[k] for k in ("editor", "reviser") if isinstance(cfg.get(k), dict)]
    h = cfg.get("holdout")
    if isinstance(h, dict) and h.get("adapter"):        # kapalıyken de: çalışma başına açılabilir
        roller.append(h)
    return roller
