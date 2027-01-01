"""Onay sayfası: pencere gösteremeyen istemciler (Kimi) ya da `theaiworkers ui` için. Yalnızca 127.0.0.1.

Yalnız onay verir: ekip planı (Kapı 1), uygulama (Kapı 2), görevi kapatma ve MCP sunucusunun bıraktığı gönderim
onayları (bölümleme, plan incelemesi, düzeltme). Onay, sayfada gösterilen ekranın izine bağlıdır: arada bir şey
değiştiyse işlem yapılmaz, sayfa yeni ekranı gösterir.

Güvenlik panelin arayüzüyle aynı: belirteç adresin # parçasında, her /api isteğinde başlıkla; Host yalnız
127.0.0.1:<port> ya da localhost:<port>; POST'ta Origin aynı kaynak; sıkı CSP; çerez yok.
"""
from __future__ import annotations

import hmac
import http.server
import json
import secrets
import socket
import threading

from . import gorev, hizmet
from .taban import _, c

BASLIK = "X-Theaiworkers-Belirtec"
MAX_GOVDE = 16 * 1024
GUVENLIK = {
    "Content-Security-Policy": ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                                "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin", "Cache-Control": "no-store",
    "X-Frame-Options": "DENY",
}

HTML = """<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>TheAIWorkers · onaylar</title><link rel="stylesheet" href="/stil.css"></head>
<body><main><h1>TheAIWorkers · onaylar</h1>
<p class="not">Panel kod ya da test çalıştırmaz, commit ve push yapmaz. Onay verdiğiniz ekran değişirse işlem yapılmaz.</p>
<p id="son" class="not" role="status"></p>
<div id="liste">Yükleniyor…</div></main><script src="/app.js"></script></body></html>
"""

CSS = """body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f7f7f5;color:#1d1d1b}
main{max-width:860px;margin:0 auto;padding:24px}h1{font-size:20px}#son{white-space:pre-wrap;overflow-wrap:anywhere}#son:empty{display:none}.not{color:#555}
.kart{background:#fff;border:1px solid #ddd;border-radius:10px;padding:16px;margin:16px 0}
pre{white-space:pre-wrap;word-break:break-word;background:#f2f2ef;padding:12px;border-radius:6px;font-size:13px}
button{font:inherit;padding:8px 14px;border-radius:8px;border:1px solid #888;background:#fff;margin-right:8px;cursor:pointer}
button.ana{background:#1d1d1b;color:#fff;border-color:#1d1d1b}.durum{color:#555}
@media (prefers-color-scheme:dark){body{background:#161615;color:#eee}.kart{background:#222;border-color:#333}
pre{background:#2a2a28}button{background:#222;color:#eee}button.ana{background:#eee;color:#111}.not,.durum{color:#aaa}}
"""

JS = r"""
// Belirteç adresin # parçasından bir kez alınır, sekmenin oturum belleğine konur ve adres çubuğundan (ve tarayıcı
// geçmişinden) silinir; sayfa yenilenince oturum belleğinden okunur.
const t = (() => {
  const adresten = new URLSearchParams(location.hash.slice(1)).get("t");
  if (adresten) {
    try { sessionStorage.setItem("theaiworkers-belirtec", adresten); } catch (e) {}
    history.replaceState(null, "", location.pathname + location.search);
    return adresten;
  }
  try { return sessionStorage.getItem("theaiworkers-belirtec") || ""; } catch (e) { return ""; }
})();
const liste = document.getElementById("liste");
const son = document.getElementById("son");      // biten uygulamanın iletisi: liste yenilenince de kalır
async function api(yol, govde) {
  const r = await fetch(yol, {method: govde ? "POST" : "GET", headers: Object.assign({"X-Theaiworkers-Belirtec": t},
    govde ? {"Content-Type": "application/json"} : {}), body: govde ? JSON.stringify(govde) : undefined});
  const v = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(v.hata || r.status);
  return v;
}
function kart(o) {
  const k = document.createElement("div"); k.className = "kart";
  const h = document.createElement("h2"); h.textContent = o.baslik; k.appendChild(h);
  const p = document.createElement("pre"); p.textContent = o.ekran; k.appendChild(p);
  const d = document.createElement("div"); d.className = "durum";
  const evet = document.createElement("button"); evet.className = "ana"; evet.textContent = o.dugme;
  evet.onclick = async () => { evet.disabled = true; d.textContent = "İşleniyor…";
    try { const v = await api("/api/onayla", {gorev: o.gorev, tur: o.tur, iz: o.iz}); d.textContent = v.mesaj;
      if (o.tur === "uygula") son.textContent = o.gorev + ": " + v.mesaj; }
    catch (e) { d.textContent = "Yapılmadı: " + e.message; }
    setTimeout(yukle, 1500); };
  k.appendChild(evet);
  if (o.reddedilebilir) {
    // Tarayıcının onay penceresi yerine iki adımlı düğme: VS Code sekmesi (webview) o pencereyi göstermez.
    const hayir = document.createElement("button"); hayir.textContent = "Görevi kapat (depoya dokunulmaz)";
    let soruldu = false;
    hayir.onclick = async () => {
      if (!soruldu) { soruldu = true; hayir.textContent = "Emin misiniz? Kapatmak için yeniden tıklayın";
        d.textContent = "Kapatılan görevde başka işlem yapılamaz. Depoya dokunulmaz."; return; }
      hayir.disabled = true;
      try { await api("/api/reddet", {gorev: o.gorev}); } catch (e) { d.textContent = e.message; } yukle(); };
    k.appendChild(hayir);
  }
  k.appendChild(d); return k;
}
async function yukle() {
  try {
    const v = await api("/api/onaylar");
    liste.replaceChildren(...(v.onaylar.length ? v.onaylar.map(kart) : [Object.assign(document.createElement("p"),
      {textContent: "Bekleyen onay yok."})]));
  } catch (e) { liste.textContent = "Okunamadı: " + e.message; }
}
yukle(); setInterval(yukle, 15000);
"""


class Bekleyenler:
    """MCP sunucusunun onay sayfasına bıraktığı onaylar (görev → istek). MCP ve HTTP iş parçacıkları aynı anda
    kullanır: her erişim kilit altında."""

    def __init__(self):
        self._kilit = threading.Lock()
        self._v: dict[str, dict] = {}

    def koy(self, ad: str, istek: dict) -> None:
        with self._kilit:
            self._v[ad] = istek

    def al(self, ad: str) -> dict | None:
        with self._kilit:
            return self._v.get(ad)

    def sil(self, ad: str, tur: str | None = None) -> None:
        """tur verilirse yalnız o türdeki istek silinir (arada yenisi konduysa ona dokunulmaz)."""
        with self._kilit:
            if tur is None or (self._v.get(ad) or {}).get("tur") == tur:
                self._v.pop(ad, None)

    def __contains__(self, ad) -> bool:
        with self._kilit:
            return ad in self._v


class Uygulama:
    def __init__(self, cfg: dict, isler, bekleyen: Bekleyenler | None = None):
        self.cfg, self.isler = cfg, isler
        self.bekleyen = bekleyen if bekleyen is not None else Bekleyenler()
        self.belirtec = secrets.token_urlsafe(32)
        self.port = 0

    def adres(self) -> str:
        return f"http://127.0.0.1:{self.port}/#t={self.belirtec}"

    def belirtec_gecerli(self, aday) -> bool:
        return isinstance(aday, str) and hmac.compare_digest(aday.encode("utf-8"), self.belirtec.encode("utf-8"))

    # --- onaylar ------------------------------------------------------------------------------
    def _ekran(self, islem):
        try:
            islem(None)
        except c.HizmetHatasi as e:
            if e.ek.get("kod") == hizmet.ONAY_KODU:
                return e.ek["ekran"], e.ek["iz"]
        return None

    def islemler(self, ad: str) -> dict:
        """Görev için şu anda onay bekleyen işlemler: tür → işlem(iz)."""
        sonuc = {}
        try:
            v = gorev.oku(gorev.klasor(self.cfg, ad))
        except c.HizmetHatasi:
            return sonuc
        if v["asama"] == "plan_bekliyor" and v.get("plan") and not v.get("onay") \
                and not (v.get("denetim") or {}).get("hatalar"):
            sonuc["plan"] = lambda iz: hizmet.plan_onayla(self.cfg, ad, iz)
        if v["asama"] == "sonuc_hazir" and (v.get("sonuc") or {}).get("dosyalar"):
            sonuc["uygula"] = lambda iz: hizmet.uygula(self.cfg, ad, iz)
        if v["asama"] == "sonuc_hazir" and (v.get("uygulama") or {}).get("yarim"):
            sonuc["geri_al"] = lambda iz: hizmet.geri_al(self.cfg, ad, iz)
        b = self.bekleyen.al(ad)
        if b:
            sonuc[b["tur"]] = b["islem"]
        return sonuc

    def onaylar(self) -> list[dict]:
        dugmeler = {"plan": "Ekip planını onayla", "uygula": "Dosyaları çalışma ağacına yaz",
                    "geri_al": "Yazılanları geri al",
                    "bol": "Gönderimi onayla", "incele": "Gönderimi onayla", "duzelt": "Gönderimi onayla"}
        basliklar = {"plan": "Kapı 1 · ekip planı", "uygula": "Kapı 2 · uygulama", "geri_al": "Yarım uygulamayı geri al",
                     "bol": "Bölümleme", "incele": "Plan incelemesi", "duzelt": "Düzeltme"}
        sonuc = []
        with c.kisi_icin():
            for g in gorev.listele(self.cfg):
                if g["asama"] in gorev.BITMIS or self.isler.calisiyor_mu(g["ad"]):
                    continue
                islemler = self.islemler(g["ad"])
                for tur, islem in islemler.items():
                    e = self._ekran(islem)
                    if e is None:
                        continue
                    sonuc.append({"gorev": g["ad"], "tur": tur, "ekran": e[0], "iz": e[1],
                                  "baslik": f"{basliklar.get(tur, tur)} · {g['ad']}", "dugme": dugmeler.get(tur, "Onayla"),
                                  "reddedilebilir": tur in ("plan", "uygula") and "geri_al" not in islemler})
        return sonuc

    def onayla(self, ad: str, tur: str, iz: str) -> str:
        islem = self.islemler(ad).get(tur)
        if islem is None:
            raise c.HizmetHatasi(c.HataTuru.BULUNAMADI, "Bu onay artık beklemiyor.")
        if self.isler.calisiyor_mu(ad):
            raise c.HizmetHatasi(c.HataTuru.CAKISMA, "Görev başka bir işte.")
        with c.kisi_icin():
            sonuc = islem(iz)
        self.bekleyen.sil(ad, tur)
        if isinstance(sonuc, tuple):                    # arka plan işi: (görev klasörü, iş)
            d, is_ = sonuc
            try:
                self.isler.baslat(d, tur, is_)
            except c.Kilitli as e:
                raise c.HizmetHatasi(c.HataTuru.CAKISMA, "Görev başka bir işte.") from e
            return "Onaylandı; arka planda başladı."
        return {"plan": "Ekip planı onaylandı.",
                "uygula": "Dosyalar yazıldı. Testleri şimdi siz çalıştırın.\n" + c.ilk_izlenim.satir(),
                "geri_al": sonuc.get("mesaj", "Geri alındı.") if isinstance(sonuc, dict) else "Geri alındı."}.get(
            tur, "Onaylandı.")


class Isleyici(http.server.BaseHTTPRequestHandler):
    server_version = "theaiworkers"
    sys_version = ""
    uyg: Uygulama

    def log_message(self, fmt, *args):
        pass

    def _gonder(self, kod: int, govde: bytes, tur: str):
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        for k, v in GUVENLIK.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(govde)

    def _json(self, kod: int, veri: dict):
        self._gonder(kod, json.dumps(veri, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def send_error(self, code, message=None, explain=None):
        try:
            self._json(code, {"hata": message or "istek işlenemedi"})
        except OSError:
            pass

    def _host_gecerli(self) -> bool:
        return (self.headers.get("Host") or "") in {f"127.0.0.1:{self.uyg.port}", f"localhost:{self.uyg.port}"}

    def do_GET(self):
        if not self._host_gecerli():
            return self._json(403, {"hata": "geçersiz Host"})
        yol = self.path.split("?", 1)[0]
        statik = {"/": (HTML, "text/html; charset=utf-8"), "/app.js": (JS, "text/javascript; charset=utf-8"),
                  "/stil.css": (CSS, "text/css; charset=utf-8")}
        if yol in statik:
            metin, tur = statik[yol]
            return self._gonder(200, metin.encode("utf-8"), tur)
        if yol == "/api/onaylar":
            if not self.uyg.belirtec_gecerli(self.headers.get(BASLIK)):
                return self._json(403, {"hata": "belirteç geçersiz"})
            return self._json(200, {"onaylar": self.uyg.onaylar()})
        return self._json(404, {"hata": "yok"})

    do_HEAD = do_GET

    def do_POST(self):
        if not self._host_gecerli():
            return self._json(403, {"hata": "geçersiz Host"})
        if not self.uyg.belirtec_gecerli(self.headers.get(BASLIK)):
            return self._json(403, {"hata": "belirteç geçersiz"})
        origin = self.headers.get("Origin") or ""
        if origin != f"http://{self.headers.get('Host')}" and not (
                origin == "null" and self.headers.get("Sec-Fetch-Site") == "same-origin"):
            return self._json(403, {"hata": "başka kaynaktan istek"})
        try:
            uzunluk = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            uzunluk = -1
        if not 0 < uzunluk <= MAX_GOVDE or not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._json(400, {"hata": "geçersiz istek"})
        try:
            veri = json.loads(self.rfile.read(uzunluk).decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return self._json(400, {"hata": "geçersiz JSON"})
        if not isinstance(veri, dict) or not isinstance(veri.get("gorev"), str):
            return self._json(400, {"hata": "geçersiz istek"})
        try:
            if self.path == "/api/onayla":
                if not isinstance(veri.get("tur"), str) or not isinstance(veri.get("iz"), str):
                    return self._json(400, {"hata": "geçersiz istek"})
                return self._json(200, {"mesaj": self.uyg.onayla(veri["gorev"], veri["tur"], veri["iz"])})
            if self.path == "/api/reddet":
                if self.uyg.isler.calisiyor_mu(veri["gorev"]):
                    return self._json(409, {"hata": "Görev başka bir işte."})
                with c.kisi_icin():
                    hizmet.reddet(self.uyg.cfg, veri["gorev"])
                self.uyg.bekleyen.sil(veri["gorev"])
                return self._json(200, {"mesaj": "Görev kapatıldı."})
        except c.HizmetHatasi as e:
            kod = e.ek.get("kod")
            mesaj = "Ekran değişti; yeni hâlini okuyun." if kod == hizmet.ONAY_KODU else e.mesaj
            return self._json(int(e.tur), {"hata": mesaj})
        return self._json(404, {"hata": "yok"})


class _Sunucu(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    address_family = socket.AF_INET
    # Tarayıcı dosyaları aynı anda 6 bağlantıyla ister; varsayılan 5'lik sıra dolunca macOS bağlantıyı sıfırlar ve sayfa
    # yarım açılır.
    request_queue_size = 128


def kur(cfg: dict, isler=None, bekleyen: Bekleyenler | None = None, port: int = 0):
    uyg = Uygulama(cfg, isler if isler is not None else c.IsYoneticisi(), bekleyen)
    sunucu = _Sunucu(("127.0.0.1", port), type("BagliIsleyici", (Isleyici,), {"uyg": uyg}))
    uyg.port = sunucu.server_address[1]
    return sunucu, uyg


def tarayici_ac(uyg: Uygulama) -> bool:
    import webbrowser
    try:
        return bool(webbrowser.open(uyg.adres()))
    except Exception:
        return False


def calistir(cfg: dict, port: int = 0, tarayici: bool = True, out=print, json_hazir: bool = False,
             ebeveyn_stdin: bool = False, hazir_cikis=None, ebeveyn_girdisi=None) -> int:
    """json_hazir: hazır olunca standart çıktıya tek satır JSON (panelin `ui --json-ready` biçimi); insan metni
    stderr'e gider, anahtarlı adres yazılmaz. ebeveyn_stdin: standart girdi kapanınca (başlatan program, ör. VS Code
    eklentisi, kapandı) süren iş bitince kapanır."""
    import sys
    if json_hazir:
        tarayici = False
        hazir_cikis = hazir_cikis or sys.stdout
        out = (lambda *a, **k: print(*a, file=sys.stderr, flush=True)) if out is print else out
    try:
        sunucu, uyg = kur(cfg, port=port)
    except OSError as e:
        out(_(f"Sunucu açılamadı (port {port}): {e}", f"Could not start the server (port {port}): {e}"))
        return 2
    out(_("TheAIWorkers onay sayfası çalışıyor (yalnız bu bilgisayardan).",
          "The TheAIWorkers approval page is running (this computer only)."))
    if not json_hazir:
        out(_(f"Adres: {uyg.adres()}", f"Address: {uyg.adres()}"))
        out(_("Bu adresi paylaşmayın: içindeki anahtar onay verir. Durdurmak için Ctrl+C.",
              "Do not share this address: its key gives approvals. Press Ctrl+C to stop."))
    if tarayici:
        tarayici_ac(uyg)
    t = threading.Thread(target=sunucu.serve_forever, name="theaiworkers-ui", daemon=True)
    t.start()
    if json_hazir:
        from . import __version__
        print(c.hazir_satiri("theaiworkers", __version__, uyg.port, uyg.belirtec, baslik=BASLIK),
              file=hazir_cikis, flush=True)
    ebeveyn = c.ebeveyni_izle(ebeveyn_girdisi) if ebeveyn_stdin else None
    try:
        while t.is_alive():
            t.join(0.5)
            if ebeveyn is not None and ebeveyn.is_set():
                while uyg.isler.suren():          # onayın başlattığı arka plan işi yarıda kalmasın
                    t.join(0.5)
                out(_("Başlatan program kapandı; onay sayfası kapatıldı.",
                      "The parent program closed; the approval page stopped."))
                break
    except KeyboardInterrupt:
        pass
    finally:
        sunucu.shutdown()
        sunucu.server_close()
    return 0
