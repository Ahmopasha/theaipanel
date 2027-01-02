"""HTTP katmanı: güvenlik denetimleri, yönlendirme, statik dosyalar. Yalnızca 127.0.0.1.

Güvenlik (ekip/gorevler/012-013-web-arayuzu.md, "Ek" bölümü dahil):
- çerez yok: belirteç adresin # parçasıyla verilir, istemci her /api isteğinde `X-Theaipanel-Belirtec` başlığıyla
  gönderir (sabit zamanlı karşılaştırma); başlıksız /api isteği 403,
- Host yalnızca 127.0.0.1:<port> / localhost:<port> (DNS rebinding),
- POST/PUT/DELETE: Origin == http://<Host> (CSRF), CORS başlığı yok,
- sıkı CSP, nosniff, no-referrer, no-store; statik dosyalar yalnızca paketteki ui/static/ altından.
"""
from __future__ import annotations

import contextlib
import hmac
import http.server
import json
import mimetypes
import pathlib
import re
import secrets
import socket
import sys
import threading
import time
import urllib.parse

from ..config import CalismaAyariBozuk
from ..dil import _
from ..hizmet.isler import IsYoneticisi
from . import api

STATIK = pathlib.Path(__file__).resolve().parent / "static"
BELIRTEC_BASLIGI = "X-Theaipanel-Belirtec"
ATILACAK_GOVDE = 64 * 1024 * 1024      # sınırı aşan istekte en çok bu kadarı okunup atılır
GUVENLIK_BASLIKLARI = {
    "Content-Security-Policy": ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
                                "font-src 'self'; "
                                "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff",
    # same-origin: dışarıya yönlendiren adres gitmez. no-referrer, Safari'nin aynı sayfadan gelen PUT/POST
    # isteklerinde Origin'i "null" göndermesine yol açıyordu (kaydetme reddediliyordu).
    "Referrer-Policy": "same-origin",
    "Cache-Control": "no-store",
    "X-Frame-Options": "DENY",
}
_STATIK_TURLER = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                  ".css": "text/css; charset=utf-8", ".png": "image/png", ".ico": "image/x-icon",
                  ".svg": "image/svg+xml", ".woff2": "font/woff2"}


class Uygulama:
    """Sunucunun paylaşılan durumu: yapılandırma, belirteç, iş yöneticisi."""

    def __init__(self, cfg: dict, belirtec: str | None = None, config_yolu=None):
        self.cfg = cfg
        self.config_yolu = config_yolu
        self.belirtec = belirtec or secrets.token_urlsafe(32)
        self.isler = IsYoneticisi()
        from .yerel import YerelIsler
        self.yerel = YerelIsler()
        self.port = 0
        self.son_nabiz: float | None = None     # açık bir panel sayfasının son isteği (time.monotonic)

    def nabiz(self) -> None:
        self.son_nabiz = time.monotonic()

    def mesgul(self) -> bool:
        """Arka planda süren bir iş (inceleme turu ya da yerel model indirme/kurma) var mı?"""
        yerel = self.yerel.durum()
        return bool(self.isler.suren()) or bool(yerel and yerel.get("durum") == "suruyor")

    def yapilandirmayi_yenile(self, yol) -> None:
        """Ayarlar kaydedilince yeni yapılandırma yüklenir; çalışan işler eski yapılandırmayla biter."""
        from ..config import load_config
        uyku_izni = self.cfg.get("_uyku_izni")
        self.cfg = load_config(yol)
        if uyku_izni:                                       # komut satırındaki --allow-sleep sürer
            self.cfg["keep_awake"], self.cfg["_uyku_izni"] = False, True
        self.config_yolu = yol
        from .. import uygulama                             # works_dir ve git_commit değişmiş olabilir
        uygulama.kur(self.cfg)

    def izinli_hostlar(self) -> set[str]:
        return {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}

    def belirtec_gecerli(self, aday: str | None) -> bool:
        if not aday:
            return False
        try:
            return hmac.compare_digest(aday.encode("utf-8"), self.belirtec.encode("utf-8"))
        except (UnicodeEncodeError, TypeError):
            return False


class Isleyici(http.server.BaseHTTPRequestHandler):
    server_version = "theaipanel"
    sys_version = ""
    uyg: Uygulama   # sunucu kurulurken atanır

    # --- yanıt yardımcıları ----------------------------------------------------------------
    def _basliklar(self):
        for k, v in GUVENLIK_BASLIKLARI.items():
            self.send_header(k, v)

    def _json(self, kod: int, veri: dict, ek: dict | None = None):
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        for k, v in (ek or {}).items():
            self.send_header(k, v)
        self._basliklar()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(govde)

    def _hata(self, kod: int, mesaj: str):
        self._json(kod, {"hata": mesaj})

    def log_message(self, fmt, *args):   # istek günlüğü yok (yollar çalışma adları içerir; terminal sade kalsın)
        pass

    # --- güvenlik ----------------------------------------------------------------------------
    def _host_gecerli(self) -> bool:
        return (self.headers.get("Host") or "") in self.uyg.izinli_hostlar()

    def _belirtec_gecerli(self) -> bool:
        return self.uyg.belirtec_gecerli(self.headers.get(BELIRTEC_BASLIGI))

    def _degistiren_istek_gecerli(self) -> bool:
        origin = self.headers.get("Origin") or ""
        if origin == f"http://{self.headers.get('Host') or ''}":
            return True
        # Bazı tarayıcılar (Safari) aynı kaynaklı istekte Origin'i "null" yazar. Tarayıcının kendisinin koyduğu
        # Sec-Fetch-Site başlığı aynı kaynağı söylüyorsa kabul edilir (belirteç denetimi ayrıca yapılır).
        return origin == "null" and self.headers.get("Sec-Fetch-Site") == "same-origin"

    def _govde(self, sinir: int | None = None) -> dict:
        try:
            uzunluk = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise api.ApiHatasi(400, _("geçersiz uzunluk", "invalid length")) from None
        if uzunluk < 0:
            raise api.ApiHatasi(400, _("geçersiz uzunluk", "invalid length"))
        if uzunluk > (sinir or api.MAX_GOVDE):
            # Gövde okunup atılır: okunmadan yanıt verilirse bağlantı kopar ve tarayıcı bu iletiyi göremez.
            # Gövdeyi göndermeyen istemci beklenmez.
            kalan = min(uzunluk, ATILACAK_GOVDE)
            self.close_connection = True
            self.connection.settimeout(2)
            with contextlib.suppress(OSError):
                while kalan > 0 and (parca := self.rfile.read(min(kalan, 1024 * 1024))):
                    kalan -= len(parca)
            mb = (sinir or api.MAX_GOVDE) // (1024 * 1024)
            raise api.ApiHatasi(413, _(
                f"Gönderilen içerik çok büyük: web arayüzü en çok {mb} MB kabul eder. Daha uzun bir metni terminalde "
                f"açabilirsiniz: theaipanel new <ad> --text <dosya>",
                f"The content is too large: the web interface accepts at most {mb} MB. You can open a longer text in "
                f"the terminal: theaipanel new <name> --text <file>"))
        if uzunluk == 0:
            return {}
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            raise api.ApiHatasi(415, _("JSON bekleniyor", "JSON expected"))
        ham = self.rfile.read(uzunluk)
        try:
            veri = json.loads(ham.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise api.ApiHatasi(400, _("geçersiz JSON", "invalid JSON")) from None
        if not isinstance(veri, dict):
            raise api.ApiHatasi(400, _("JSON nesnesi bekleniyor", "a JSON object is expected"))
        return veri

    # --- yönlendirme -------------------------------------------------------------------------
    def do_GET(self):
        self._isle("GET")

    def do_HEAD(self):
        self._isle("GET")

    def do_POST(self):
        self._isle("POST")

    def do_PUT(self):
        self._isle("PUT")

    def do_DELETE(self):
        self._isle("DELETE")

    def send_error(self, code, message=None, explain=None):   # desteklenmeyen yöntem vb.: JSON + güvenlik başlıkları
        try:
            self._hata(code, message or _("istek işlenemedi", "request could not be handled"))
        except OSError:
            pass

    def _isle(self, yontem: str):
        if not self._host_gecerli():
            return self._hata(403, _("geçersiz Host", "invalid Host"))
        url = urllib.parse.urlsplit(self.path)
        yol = urllib.parse.unquote(url.path)
        try:
            if yol.startswith("/api/") or yol == "/api":
                if not self._belirtec_gecerli():
                    neden = _("oturum anahtarı yok" if not self.headers.get(BELIRTEC_BASLIGI) else "oturum anahtarı eşleşmiyor",
                              "no session key" if not self.headers.get(BELIRTEC_BASLIGI) else "session key does not match")
                    print(_(f"theaipanel ui: istek reddedildi ({yontem} {yol}): {neden}. Sayfayı terminalde yazan "
                            f"adresle yeniden açın.",
                            f"theaipanel ui: request refused ({yontem} {yol}): {neden}. Reopen the page with "
                            f"the address printed in the terminal."))
                    return self._json(403, {"hata": _("oturum anahtarı yok ya da geçersiz", "session key missing or invalid"),
                                            "kod": "oturum_yok"})
                if yontem in ("POST", "PUT", "DELETE") and not self._degistiren_istek_gecerli():
                    print(_(f"theaipanel ui: istek reddedildi ({yontem} {yol}): Origin uyuşmuyor "
                            f"(Origin={self.headers.get('Origin')!r}, Host={self.headers.get('Host')!r}).",
                            f"theaipanel ui: request refused ({yontem} {yol}): Origin mismatch "
                            f"(Origin={self.headers.get('Origin')!r}, Host={self.headers.get('Host')!r})."))
                    return self._json(403, {"hata": _("istek reddedildi (Origin)", "request refused (Origin)"),
                                            "kod": "origin"})
                self.uyg.nabiz()                  # açık bir sayfa var: arayüz kendiliğinden kapanmaz
                if yol.rstrip("/") == "/api/nabiz":
                    return self._json(200, {"tamam": True})
                kod, veri = self._api(yontem, yol[len("/api/"):].strip("/").split("/"))
                return self._json(kod, veri)
            if yontem != "GET":
                return self._hata(405, _("izin verilmeyen yöntem", "method not allowed"))
            return self._statik(yol)
        except api.ApiHatasi as e:
            return self._json(e.kod, e.sozluk())
        except CalismaAyariBozuk as e:   # çalışmanın ayar dosyası okunamıyor: sessizce genel ayarlarla sürülmez
            return self._json(409, {"hata": str(e), "kod": "ayar_bozuk"})
        except Exception as e:   # sunucu çökmez; ayrıntı yalnızca terminale
            print(f"theaipanel ui: beklenmeyen hata: {type(e).__name__}: {e}")
            return self._hata(500, _("beklenmeyen hata", "unexpected error"))

    def _api(self, yontem: str, p: list[str]) -> tuple[int, dict]:
        cfg, isler = self.uyg.cfg, self.uyg.isler
        from . import ayarlar
        if p and p[0] == "yerel":
            from . import yerel
            return yerel.api(yontem, p, self._govde() if yontem == "POST" else None, cfg, self.uyg.yerel)
        if p == ["ayarlar"]:
            if yontem == "GET":
                return 200, ayarlar.ayarlar_bilgisi(cfg, self.uyg)
            if yontem == "PUT":
                return 200, ayarlar.ayarlari_kaydet(self._govde(), self.uyg)
        if len(p) == 3 and p[0] == "calisma" and p[2] == "ayarlar":
            if yontem == "GET":
                return 200, ayarlar.calisma_ayarlari_bilgisi(p[1], cfg, isler)
            if yontem == "PUT":
                return 200, ayarlar.calisma_ayarlarini_kaydet(p[1], self._govde(), cfg, isler)
        if yontem == "GET" and p == ["ayarlar", "yeni"]:
            return 200, ayarlar.yeni_calisma_ayarlari(cfg)
        if yontem == "GET":
            if p == ["durum"]:
                return 200, api.durum_bilgisi(cfg)
            if p == ["olcutler"]:
                return 200, api.olcutler()
            if p == ["sablon", "brief"]:
                return 200, api.brief_sablonu()
            if p == ["calismalar"]:
                return 200, api.calismalar(isler)
            if p == ["arsiv"]:
                return 200, api.calismalar(isler, arsiv=True)
            if p == ["cop"]:
                return 200, api.cop()
            if p == ["performans"]:
                return 200, api.performans_hepsi()
            if len(p) == 3 and p[0] == "calisma" and p[2] == "performans":
                return 200, api.performans(p[1])
            if len(p) == 3 and p[0] == "calisma" and p[2] == "word":
                return 200, api.word_belgesi(p[1])
            if len(p) == 2 and p[0] == "calisma":
                return 200, api.calisma(p[1], isler, cfg)
            if len(p) == 2 and p[0] == "is":
                i = isler.al(p[1])
                if i is None:
                    raise api.ApiHatasi(404, _("iş bulunamadı", "job not found"))
                from .. import uyanik
                return 200, {**i.sozluk(), "uyanik": uyanik.durum()}
        if yontem == "PUT" and len(p) == 3 and p[0] == "calisma" and p[2] == "kararlar":
            return 200, api.kararlari_kaydet(p[1], self._govde(), cfg, isler)
        if yontem == "PUT" and len(p) == 3 and p[0] == "calisma" and p[2] == "son-taslak":
            return 200, api.son_taslak_kaydet(p[1], self._govde(), isler)
        if yontem == "POST":
            if p == ["calismalar"]:
                return api.yeni_calisma(self._govde(), cfg, isler)
            if p == ["word", "metin"]:
                return 200, api.word_metni(self._govde(api.MAX_WORD))
            if p == ["ornek"]:
                self._govde()
                from ..hizmet import ornek
                return 201, ornek.web_baslat(cfg, isler)
            if len(p) == 3 and p[0] == "calisma":
                govde = self._govde()
                if p[2] == "devam":
                    return 202, api.devam(p[1], govde, cfg, isler)
                if p[2] == "bitir":
                    return 202, api.bitir(p[1], cfg, isler, govde=govde)
                if p[2] == "baslat":
                    return 202, api.baslat(p[1], govde, cfg, isler)
                if p[2] == "arsivle":
                    return 200, api.arsivle(p[1], isler)
                if p[2] == "arsivden-cikar":
                    return 200, api.arsivden_cikar(p[1])
                if p[2] == "sil":
                    return 200, api.sil(p[1], govde, isler)
            if len(p) == 3 and p[0] == "cop":
                govde = self._govde()
                if p[2] == "geri-al":
                    return 200, api.cop_geri_al(p[1])
                if p[2] == "kalici-sil":
                    return 200, api.cop_kalici_sil(p[1], govde)
        raise api.ApiHatasi(404, _("bilinmeyen adres", "unknown address"))

    def _statik(self, yol: str):
        ad = "index.html" if yol in ("/", "") else yol.lstrip("/")
        hedef = (STATIK / ad).resolve()
        if STATIK.resolve() not in hedef.parents or not hedef.is_file() or hedef.suffix not in _STATIK_TURLER:
            return self._hata(404, _("bulunamadı", "not found"))
        veri = hedef.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", _STATIK_TURLER.get(hedef.suffix) or mimetypes.guess_type(ad)[0]
                         or "application/octet-stream")
        self.send_header("Content-Length", str(len(veri)))
        self._basliklar()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(veri)


class _Sunucu(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    address_family = socket.AF_INET
    # Tarayıcı dosyaları aynı anda 6 bağlantıyla ister; varsayılan 5'lik sıra dolunca macOS bağlantıyı sıfırlar ve sayfa
    # yarım açılır.
    request_queue_size = 128


def kur(cfg: dict, port: int = 0, belirtec: str | None = None, config_yolu=None) -> tuple[_Sunucu, Uygulama]:
    """Sunucuyu yalnızca 127.0.0.1'e bağlar (port 0 → işletim sistemi seçer)."""
    uyg = Uygulama(cfg, belirtec, config_yolu)
    isleyici = type("BagliIsleyici", (Isleyici,), {"uyg": uyg})
    sunucu = _Sunucu(("127.0.0.1", port), isleyici)
    uyg.port = sunucu.server_address[1]
    return sunucu, uyg


KAPANMA_SURESI = 150.0      # sn: sayfalar bu kadar sessiz kalırsa arayüz kapanır. Tarayıcılar arka plandaki sekmenin
                            # zamanlayıcılarını dakikada bire kadar yavaşlatabildiği için nabız aralığının çok üstünde.


def kendiliginden_kapanmali(uyg: "Uygulama", simdi: float | None = None, sure: float = KAPANMA_SURESI) -> bool:
    """Bir panel sayfası açılmış, sonra hepsi kapanmış ve arka planda iş yoksa True."""
    if uyg.son_nabiz is None or uyg.mesgul():
        return False
    return (time.monotonic() if simdi is None else simdi) - uyg.son_nabiz > sure


HAZIR_BICIMI = 1            # --json-ready satırının biçim sürümü (alan kalkar ya da anlamı değişirse artar)


def hazir_satiri(urun: str, surum: str, port: int, belirtec: str, baslik: str = BELIRTEC_BASLIGI,
                 statik: pathlib.Path | str | None = None) -> str:
    """--json-ready: başlatan programın okuyacağı tek satır. Türkçe insan metni ayrıştırılmasın diye makine biçimi;
    anahtar adları İngilizce ve kararlı. Oturum anahtarı yalnız bu satırda ve başlatan programın borusunda kalır.

    `static`: arayüzün statik dosyalarının klasörü (0.12.1). VS Code eklentisi sayfayı kendi sekmesinde (webview) bu
    klasörden yükler; /api istekleri eklentinin üzerinden gider, oturum anahtarı sekmeye hiç girmez. Alan eklemek
    biçim sürümünü artırmaz; eski okuyucular bilmediği alanı yok sayar."""
    import os
    veri = {"ready": True, "format": HAZIR_BICIMI, "product": urun, "version": surum,
            "host": "127.0.0.1", "port": port, "url": f"http://127.0.0.1:{port}/",
            "token": belirtec, "token_header": baslik, "pid": os.getpid()}
    if statik is not None:
        veri["static"] = str(statik)
    return json.dumps(veri, ensure_ascii=False)


def ebeveyni_izle(girdi=None) -> threading.Event:
    """--parent-stdin: standart girdi kapanınca (EOF) kurulan olayı döndürür. Başlatan program (ör. VS Code eklentisi)
    kapanır ya da çökerse borusu kapanır; arayüz süren iş bitince kendiliğinden kapanır, yetim süreç kalmaz."""
    olay = threading.Event()
    akis = girdi if girdi is not None else sys.stdin.buffer

    def oku():
        try:
            while akis.read(4096):
                pass
        except (OSError, ValueError):
            pass
        olay.set()

    threading.Thread(target=oku, name="ebeveyn-stdin", daemon=True).start()
    return olay


def acilis_adresi(port: int, belirtec: str, acilis: str | None = None) -> str:
    """Tarayıcıda açılacak adres. Oturum anahtarı # parçasındadır (sunucuya ve günlüklere gitmez). `acilis` doğrudan
    bir sayfayı açar (ör. /calisma/<ad>); yalnızca sayfanın kendi `git=` kuralına uyan güvenli bir yol eklenir."""
    adres = f"http://127.0.0.1:{port}/#t={belirtec}"
    if acilis and re.fullmatch(r"/[A-Za-z0-9%._~/-]*", acilis):
        adres += f"&git={acilis}"
    return adres


def calistir(cfg: dict, port: int = 0, tarayici: bool = True, out=print, config_yolu=None,
             kapanma_suresi: float | None = KAPANMA_SURESI, json_hazir: bool = False, ebeveyn_stdin: bool = False,
             hazir_cikis=None, ebeveyn_girdisi=None, acilis: str | None = None) -> int:
    import webbrowser
    if json_hazir:                       # standart çıktı yalnız hazır satırına ayrılır; insan metni stderr'e
        tarayici = False
        hazir_cikis = hazir_cikis or sys.stdout
        out = (lambda *a, **k: print(*a, file=sys.stderr, flush=True)) if out is print else out
    if ebeveyn_stdin:
        kapanma_suresi = None            # yaşam süresini başlatan program yönetir
    try:
        sunucu, uyg = kur(cfg, port, config_yolu=config_yolu)
    except OSError as e:
        out(_(f"Sunucu açılamadı (port {port}): {e}", f"Could not start the server (port {port}): {e}"))
        return 2
    adres = acilis_adresi(uyg.port, uyg.belirtec, acilis)
    out(_("The AI Panel arayüzü çalışıyor (yalnızca bu bilgisayardan erişilebilir).",
          "The AI Panel interface is running (reachable from this computer only)."))
    if not json_hazir:                   # anahtarlı adres günlüğe (stderr) düşmesin: başlatan program satırdan alır
        out(_(f"Adres: {adres}", f"Address: {adres}"))
        out(_("Bu adresi paylaşmayın: içindeki anahtar oturumunuzu açar. Durdurmak için Ctrl+C.",
              "Do not share this address: its key opens your session. Press Ctrl+C to stop."))
    if kapanma_suresi:
        out(_("Tarayıcıda panelin bütün sekmelerini kapattığınızda arayüz birkaç dakika içinde kendiliğinden kapanır "
              "(arka planda süren bir iş varsa o bitince).",
              "When you close every panel tab in the browser, the interface stops by itself within a few minutes "
              "(after any running background job finishes)."))
    if tarayici:
        webbrowser.open(adres)
    t = threading.Thread(target=sunucu.serve_forever, name="theaipanel-ui", daemon=True)
    t.start()
    if json_hazir:                       # soket dinliyor: bağlanılabilir
        from .. import __version__
        print(hazir_satiri("theaipanel", __version__, uyg.port, uyg.belirtec, statik=STATIK), file=hazir_cikis,
              flush=True)
    ebeveyn = ebeveyni_izle(ebeveyn_girdisi) if ebeveyn_stdin else None
    try:
        while True:
            try:
                t.join(0.5)
                if not t.is_alive():
                    break
                if ebeveyn is not None and ebeveyn.is_set():
                    suren = uyg.isler.suren()
                    if suren:
                        out(_(f"Başlatan program kapandı; süren iş bitince kapanacak: {', '.join(suren)}",
                              f"The parent program closed; stopping after the running job: {', '.join(suren)}"))
                        while uyg.isler.suren():
                            t.join(0.5)
                    out(_("Başlatan program kapandı; arayüz kapatıldı.", "The parent program closed; the interface stopped."))
                    break
                if kapanma_suresi and kendiliginden_kapanmali(uyg, sure=kapanma_suresi):
                    out(_("\nTarayıcıda açık panel sayfası kalmadı; arayüz kapatıldı. Yeniden açmak için: theaipanel ui",
                          "\nNo panel page is open in the browser any more; the interface has stopped. "
                          "To open it again: theaipanel ui"))
                    break
            except KeyboardInterrupt:
                suren = uyg.isler.suren()
                if suren:
                    out(_(f"\nArka planda {len(suren)} iş sürüyor ({', '.join(suren)}). Kapatırsanız hakem çağrıları "
                          f"yarıda kalabilir; daha sonra 'theaipanel continue <calisma>' ile sürdürebilirsiniz. "
                          f"Yine de kapatmak için Ctrl+C'ye tekrar basın.",
                          f"\n{len(suren)} job(s) still running ({', '.join(suren)}). Stopping now may interrupt reviewer "
                          f"calls; you can resume later with 'theaipanel continue <work>'. Press Ctrl+C again to stop anyway."))
                    try:
                        while uyg.isler.suren():
                            t.join(0.5)
                    except KeyboardInterrupt:
                        pass
                out(_("\nKapatılıyor...", "\nShutting down..."))
                break
    finally:
        sunucu.shutdown()
        sunucu.server_close()
    return 0
