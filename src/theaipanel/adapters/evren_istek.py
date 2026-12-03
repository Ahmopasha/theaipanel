"""EVREN API'sine tek bir sohbet isteği atan küçük betik (panelin kendi Python'uyla, `python -I` ile çalışır).

Panel modüllerini içe aktarmaz: adaptör bunu ayrı bir süreç olarak başlatır; böylece zaman aşımı, ham çıktı
dosyaları ve süreç öldürme öteki CLI adaptörleriyle aynı yoldan yürür.

Girdi: istem stdin'den (UTF-8); ayarlar ortamdan (EVREN_ISTEK_ADRES, EVREN_ISTEK_MODEL, EVREN_ISTEK_ANAHTAR,
EVREN_ISTEK_SURE). Çıktı: stdout'a tek satır UTF-8 JSON; yalnızca panelin ihtiyaç duyduğu, doğrulanmış alanlar:
`{"metin", "model", "girdi", "cikti", "bitis"}` ya da `{"hata", "ayrinti"}`. Sunucunun ham yanıtı ve başlıkları
yazılmaz; anahtar her durumda maskelenir. Yönlendirme izlenmez (anahtar başka bir adrese taşınmasın); yerel
(localhost) adreslerde vekil sunucu kullanılmaz.
"""
import http.client
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

AZAMI_YANIT = 8 * 1024 * 1024
YEREL = ("localhost", "127.0.0.1", "::1")
MODEL_ADI = re.compile(r"[A-Za-z0-9._][A-Za-z0-9._/-]{0,199}")
ANAHTAR = ""


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _maskele(metin):
    metin = str(metin)
    return metin.replace(ANAHTAR, "***") if ANAHTAR else metin


def _maskeli(nesne):
    if isinstance(nesne, str):
        return _maskele(nesne)
    if isinstance(nesne, dict):
        return {k: _maskeli(v) for k, v in nesne.items()}
    return nesne


def _yaz(nesne, kod):
    # Önce alanlar maskelenir (JSON kaçışı anahtarın biçimini değiştirmeden), sonra satır bir kez daha.
    satir = _maskele(json.dumps(_maskeli(nesne), ensure_ascii=False)) + "\n"
    sys.stdout.buffer.write(satir.encode("utf-8"))
    sys.stdout.buffer.flush()
    sys.exit(kod)


def adres_gecerli(adres):
    """https:// ya da localhost için http://; kullanıcı bilgisi, sorgu, parça ve denetim karakteri yok."""
    if not isinstance(adres, str) or not adres or any(ord(c) < 33 or ord(c) == 127 for c in adres):
        return False
    try:
        p = urllib.parse.urlsplit(adres)
        p.port                                   # geçersiz port ValueError verir
    except ValueError:
        return False
    if not p.hostname or "@" in p.netloc or "?" in adres or "#" in adres:
        return False
    sema = p.scheme.lower()
    return sema == "https" or (sema == "http" and p.hostname in YEREL)


def _sayi(deger):
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return None
    if isinstance(deger, float) and not math.isfinite(deger):
        return None
    return int(deger) if deger >= 0 else None


def _metin(icerik):
    if isinstance(icerik, str):
        return icerik
    if isinstance(icerik, list):
        return "".join(p["text"] for p in icerik if isinstance(p, dict) and isinstance(p.get("text"), str))
    return None


def main():
    global ANAHTAR
    ANAHTAR = os.environ.get("EVREN_ISTEK_ANAHTAR", "")
    adres = os.environ.get("EVREN_ISTEK_ADRES", "")
    model = os.environ.get("EVREN_ISTEK_MODEL", "")
    try:
        sure = max(1.0, float(os.environ.get("EVREN_ISTEK_SURE") or 600))
    except ValueError:
        sure = 600.0
    if not adres_gecerli(adres) or not ANAHTAR or not MODEL_ADI.fullmatch(model or ""):
        _yaz({"hata": "eksik ya da gecersiz ayar (adres, anahtar, model)"}, 2)
    istem = sys.stdin.buffer.read().decode("utf-8", "replace")
    govde = json.dumps({"model": model, "messages": [{"role": "user", "content": istem}], "stream": False}).encode()
    istek = urllib.request.Request(adres.rstrip("/") + "/chat/completions", data=govde, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json",
        "Authorization": "Bearer " + ANAHTAR, "User-Agent": "theaipanel"})
    isleyiciler = [_YonlendirmeYok]
    if urllib.parse.urlsplit(adres).hostname in YEREL:
        isleyiciler.append(urllib.request.ProxyHandler({}))
    try:
        with urllib.request.build_opener(*isleyiciler).open(istek, timeout=sure) as yanit:
            ham = yanit.read(AZAMI_YANIT + 1)
    except urllib.error.HTTPError as e:
        try:
            veri = json.loads(e.read(4000).decode("utf-8"))
            hata = veri.get("error") if isinstance(veri, dict) else None
            ileti = hata.get("message") if isinstance(hata, dict) else hata
        except Exception:
            ileti = None
        _yaz({"hata": f"HTTP {e.code}", "ayrinti": ileti[:200] if isinstance(ileti, str) else ""}, 3)
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as e:
        _yaz({"hata": "baglanti hatasi", "ayrinti": str(getattr(e, "reason", e))[:200]}, 4)
    if len(ham) > AZAMI_YANIT:
        _yaz({"hata": "yanit cok buyuk"}, 5)
    try:
        veri = json.loads(ham.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        _yaz({"hata": "yanit JSON degil"}, 5)
    secenek = veri.get("choices") if isinstance(veri, dict) else None
    secenek = secenek[0] if isinstance(secenek, list) and secenek and isinstance(secenek[0], dict) else None
    mesaj = secenek.get("message") if secenek else None
    metin = _metin(mesaj.get("content")) if isinstance(mesaj, dict) else None
    if metin is None:
        _yaz({"hata": "beklenmeyen yanit bicimi"}, 5)
    kullanim = veri.get("usage") if isinstance(veri.get("usage"), dict) else {}
    yanit_modeli = veri.get("model")
    bitis = secenek.get("finish_reason")
    _yaz({"metin": metin,
          "model": yanit_modeli if isinstance(yanit_modeli, str) and MODEL_ADI.fullmatch(yanit_modeli) else None,
          "girdi": _sayi(kullanim.get("prompt_tokens")), "cikti": _sayi(kullanim.get("completion_tokens")),
          "bitis": bitis if isinstance(bitis, str) else None}, 0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:                     # beklenmeyen her hata yine maskeli bir zarf olsun
        _yaz({"hata": "istek betigi hatasi", "ayrinti": type(e).__name__}, 6)
