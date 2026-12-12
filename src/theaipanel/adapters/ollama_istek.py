"""Bu bilgisayardaki Ollama'ya tek bir sohbet isteği atan küçük betik (panelin kendi Python'uyla, `python -I` ile).

Panel modüllerini içe aktarmaz: adaptör bunu ayrı bir süreç olarak başlatır; böylece zaman aşımı, ham çıktı
dosyaları ve süreç öldürme öteki adaptörlerle aynı yoldan yürür.

Girdi: istem stdin'den (UTF-8); ayarlar ortamdan (OLLAMA_ISTEK_ADRES, OLLAMA_ISTEK_MODEL, OLLAMA_ISTEK_SURE,
OLLAMA_ISTEK_BAGLAM). Çıktı: stdout'a tek satır UTF-8 JSON; yalnızca panelin ihtiyaç duyduğu, doğrulanmış alanlar:
`{"metin", "model", "girdi", "cikti", "bitis", "baglam"}` ya da `{"hata", "ayrinti"}`.

İstek gövdesinde yalnızca model, tek kullanıcı iletisi, `stream: false` ve bağlam boyu (`num_ctx`) vardır: araç
(`tools`) tanımı gönderilmez, yanıttaki araç çağrıları yok sayılır. Adres yalnızca bu bilgisayardır (localhost);
yönlendirme izlenmez ve vekil sunucu kullanılmaz: metin makineden çıkmaz.
"""
import http.client
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

AZAMI_YANIT = 8 * 1024 * 1024
YEREL = ("localhost", "127.0.0.1", "::1")
# Ollama model adları: ad[:etiket], isteğe bağlı ad alanı (kullanici/model) ya da kayıt adresi (host/ad/model).
MODEL_ADI = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._/-]{0,199}(:[A-Za-z0-9._-]{1,128})?")
# Sunucu geçici olarak dolu (Ollama kuyruğu doluyken 503 döner): istek artan aralıklarla yeniden gönderilir.
GECICI_KODLAR = (502, 503, 504)
BEKLEMELER = (5, 15, 30, 60)


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _yaz(nesne, kod):
    sys.stdout.buffer.write((json.dumps(nesne, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()
    sys.exit(kod)


def adres_gecerli(adres):
    """Yalnızca bu bilgisayar: http(s)://localhost|127.0.0.1|[::1][:port]; kullanıcı bilgisi, yol, sorgu, parça ve
    denetim karakteri yok."""
    if not isinstance(adres, str) or not adres or any(ord(c) < 33 or ord(c) == 127 for c in adres):
        return False
    try:
        p = urllib.parse.urlsplit(adres)
        p.port                                   # geçersiz port ValueError verir
    except ValueError:
        return False
    if p.scheme.lower() not in ("http", "https") or "@" in p.netloc or p.query or p.fragment \
            or "?" in adres or "#" in adres or p.path not in ("", "/"):
        return False
    return p.hostname in YEREL


def _sayi(deger):
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return None
    if isinstance(deger, float) and not math.isfinite(deger):
        return None
    return int(deger) if deger >= 0 else None


def _ileti(e):
    try:
        veri = json.loads(e.read(4000).decode("utf-8"))
        ileti = veri.get("error") if isinstance(veri, dict) else None
    except Exception:
        ileti = None
    return ileti[:200] if isinstance(ileti, str) else ""


def main():
    adres = os.environ.get("OLLAMA_ISTEK_ADRES", "")
    model = os.environ.get("OLLAMA_ISTEK_MODEL", "")
    try:
        sure = max(1.0, float(os.environ.get("OLLAMA_ISTEK_SURE") or 600))
    except ValueError:
        sure = 600.0
    try:
        baglam = int(os.environ.get("OLLAMA_ISTEK_BAGLAM") or 0)
    except ValueError:
        baglam = 0
    try:
        yanit_siniri = int(os.environ.get("OLLAMA_ISTEK_YANIT") or 0)
    except ValueError:
        yanit_siniri = 0
    if not adres_gecerli(adres) or not MODEL_ADI.fullmatch(model or "") or not 512 <= baglam <= 1048576:
        _yaz({"hata": "eksik ya da geçersiz ayar (adres, model, bağlam)"}, 2)
    istem = sys.stdin.buffer.read().decode("utf-8", "replace")
    secenekler = {"num_ctx": baglam}
    if 0 < yanit_siniri < baglam:        # yanıtını bitirmeyen model (ör. ham/base model) sonsuza dek yazmasın
        secenekler["num_predict"] = yanit_siniri
    govde = json.dumps({"model": model, "messages": [{"role": "user", "content": istem}], "stream": False,
                        "options": secenekler}).encode("utf-8")
    istek = urllib.request.Request(adres.rstrip("/") + "/api/chat", data=govde, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "theaipanel"})
    acici = urllib.request.build_opener(_YonlendirmeYok, urllib.request.ProxyHandler({}))
    bitis = time.monotonic() + sure
    beklemeler = list(BEKLEMELER)
    while True:
        kalan = bitis - time.monotonic()
        try:
            with acici.open(istek, timeout=max(1.0, kalan)) as yanit:
                ham = yanit.read(AZAMI_YANIT + 1)
            break
        except urllib.error.HTTPError as e:
            ileti = _ileti(e)
            bekle = beklemeler.pop(0) if e.code in GECICI_KODLAR and beklemeler else None
            if bekle is None or time.monotonic() + bekle + min(30.0, sure / 3) > bitis:
                _yaz({"hata": f"HTTP {e.code}", "ayrinti": ileti}, 3)
            sys.stderr.write(f"ollama: HTTP {e.code}; {bekle} sn sonra yeniden deneniyor\n")
            sys.stderr.flush()
            time.sleep(bekle)
        except TimeoutError:
            _yaz({"hata": "zaman aşımı", "ayrinti": f"model {sure:.0f} saniyede yanıtını bitirmedi"}, 4)
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            if isinstance(getattr(e, "reason", None), TimeoutError):
                _yaz({"hata": "zaman aşımı", "ayrinti": f"model {sure:.0f} saniyede yanıtını bitirmedi"}, 4)
            _yaz({"hata": "bağlantı hatası", "ayrinti": str(getattr(e, "reason", e))[:200]}, 4)
    if len(ham) > AZAMI_YANIT:
        _yaz({"hata": "yanıt çok büyük"}, 5)
    try:
        veri = json.loads(ham.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        _yaz({"hata": "yanıt JSON değil"}, 5)
    mesaj = veri.get("message") if isinstance(veri, dict) else None
    metin = mesaj.get("content") if isinstance(mesaj, dict) else None
    if not isinstance(metin, str):
        _yaz({"hata": "beklenmeyen yanıt biçimi"}, 5)
    yanit_modeli = veri.get("model")
    bitis_nedeni = veri.get("done_reason")
    _yaz({"metin": metin,
          "model": yanit_modeli if isinstance(yanit_modeli, str) and MODEL_ADI.fullmatch(yanit_modeli) else None,
          "girdi": _sayi(veri.get("prompt_eval_count")), "cikti": _sayi(veri.get("eval_count")),
          "bitis": bitis_nedeni if isinstance(bitis_nedeni, str) else None, "baglam": baglam}, 0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:                     # beklenmeyen her hata yine bir zarf olsun
        _yaz({"hata": "istek betiği hatası", "ayrinti": type(e).__name__}, 6)
