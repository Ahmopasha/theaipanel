"""`theaipanel mcp`: paneli MCP istemcilerine (Claude Code, Codex, Antigravity, Kimi Code) stdio üzerinden açar.

Bağımlılık yok: JSON-RPC 2.0, satır başına bir ileti. Araçlar web arayüzünün API işlevlerini kullanır (aynı
doğrulama, aynı çalışma kilidi, aynı karar günlüğü).

Kapı kullanıcıdadır. Metni sağlayıcılara gönderen, kota harcayan ya da kapı kararı veren her araç kullanıcıya
istemci üzerinden doğrudan sorar (MCP elicitation). Soru aracın kendi ekranında kullanıcıya gösterilir, ajana araç
olarak sunulmaz; ajan yalnızca öneri getirir. İstemci elicitation desteklemiyorsa bu araçlar çalışmaz ve kullanıcıyı web arayüzüne ya da komut satırına
yönlendirir. Okuma araçları (durum, çalışma ayrıntısı) her istemcide çalışır.

Onay, gösterilen içeriğe bağlıdır: başlatmada metin ve brief'in özeti, devamda kaydedilen kararlar, son kabulde son
taslak soru sorulmadan önce okunur; yanıt geldiğinde değişmişse işlem yapılmaz. Bir çalışma için aynı anda tek soru
açık olur. Kapıdaki devam yalnızca bu oturumda kullanıcının formda verdiği kararlarla yapılır.

Sınır: elicitation yanıtını istemci (ajan aracı) iletir; sunucu yanıtın kullanıcıdan geldiğini ayrıca doğrulayamaz.
Kabuk erişimi olan bir ajan paneli komut satırından da çalıştırabilir. Bu katman, dürüst ajanın kullanıcıyı atlamasını
önler; kötü niyetli bir ajana karşı yalıtım değildir.

Çalışma dizini kuralı: taslak yalnızca sunucunun başlatıldığı klasörün (ajanın projesi) içinden okunur;
çalışmalar panelin kendi works_dir klasöründedir. Sunucu başka dosyaya dokunmaz.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import pathlib
import stat
import sys
import threading
import time
import traceback

from . import __version__
from .dil import _

PROTOKOLLER = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_TASLAK = 2 * 1024 * 1024
MAX_SATIR = 60
MAX_METIN = 30_000
MAX_SORU = 16_000           # bir soru iletisinin en uzun hâli; daha uzunsa kesilmez, reddedilir
MAX_ESZAMANLI = 8           # aynı anda süren araç çağrısı
SORU_SURESI = 3600          # kullanıcının bir soruyu yanıtlaması için en uzun bekleme (sn)
def _istemci_ozeti(bilgi) -> dict:
    """Günlüğe yalnızca istemcinin adı ve sürümü (kısaltılmış) yazılır; başka alan yazılmaz."""
    if not isinstance(bilgi, dict):
        return {}
    return {k: str(bilgi.get(k))[:60] for k in ("name", "version") if bilgi.get(k) is not None}


ANINDA = 1.5                # bu süreden kısa ret: istemci büyük olasılıkla pencereyi hiç göstermedi
GUNLUK_ADI = ".mcp-gunluk.log"
MAX_GUNLUK = 256 * 1024


class Onaysiz(Exception):
    """Kullanıcıya sorulamadı ya da kullanıcı onaylamadı."""


def _metin(d) -> str:
    return json.dumps(d, ensure_ascii=False, indent=1)


def _ozet(veri: str | bytes) -> str:
    return hashlib.sha256(veri.encode("utf-8") if isinstance(veri, str) else veri).hexdigest()


def _komut() -> str:
    """Bu sunucuyu çalıştıran kurulu `theaipanel` komutu (ajan başka bir kopya önermesin)."""
    calisan = pathlib.Path(sys.argv[0])
    if calisan.name.startswith("theaipanel") and calisan.is_file():
        return str(calisan.resolve())
    return "theaipanel"


def _kisalt(s: str | None, n: int = MAX_METIN) -> str | None:
    if s is None or len(s) <= n:
        return s
    return s[:n] + _(f"\n… ({len(s) - n} karakter kesildi; dosyanin tamami calisma klasorunde)",
                     f"\n… ({len(s) - n} characters cut; the full file is in the work folder)")


class Sunucu:
    def __init__(self, cfg: dict, giris, cikis, kok: pathlib.Path):
        from .ui.isler import IsYoneticisi
        self.cfg = cfg
        self.giris, self.cikis = giris, cikis
        self.kok = kok.resolve()
        self.isler = IsYoneticisi()
        self.elicitation = False
        self._yaz_kilidi = threading.Lock()
        self._bekleyen: dict[str, tuple[threading.Event, list]] = {}
        self._sayac = 0
        self._sayac_kilidi = threading.Lock()
        self._akanlar: list[threading.Thread] = []
        self._yerel = threading.local()                     # süren araç çağrısının kimliği
        self._cagri_sorulari: dict[str, set[str]] = {}      # araç çağrısı → açık soru kimlikleri
        self._iptal: set[str] = set()
        self._kapi_kilitleri: dict[str, threading.Lock] = {}
        self._kapi_genel = threading.Lock()
        self._kararlar: dict[str, tuple[int, str]] = {}     # çalışma → (tur, kullanıcının kaydettiği decisions.yaml özeti)
        self._kapandi = False

    # --- iletim ------------------------------------------------------------------------------
    def gonder(self, ileti: dict) -> None:
        veri = (json.dumps(ileti, ensure_ascii=False) + "\n").encode("utf-8")
        with self._yaz_kilidi:
            self.cikis.write(veri)
            self.cikis.flush()

    def istek(self, yontem: str, parametreler: dict, sure: float = SORU_SURESI) -> dict:
        with self._sayac_kilidi:
            self._sayac += 1
            kimlik = f"panel-{self._sayac}"
        olay, kutu = threading.Event(), []
        cagri = getattr(self._yerel, "cagri", None)
        self._bekleyen[kimlik] = (olay, kutu)
        if cagri is not None:
            self._cagri_sorulari.setdefault(cagri, set()).add(kimlik)
        try:
            # Kayıttan sonra denetlenir: iptal ya da kapanış kayıttan önce geldiyse soru hiç gösterilmez.
            if self._kapandi or (cagri is not None and cagri in self._iptal):
                raise Onaysiz(_("istek iptal edildi", "the request was cancelled"))
            self.gonder({"jsonrpc": "2.0", "id": kimlik, "method": yontem, "params": parametreler})
            if not olay.wait(sure):
                raise Onaysiz(_("kullanici yanit vermedi (sure doldu)", "the user did not answer (timed out)"))
        finally:
            self._bekleyen.pop(kimlik, None)
            if cagri is not None:
                self._cagri_sorulari.get(cagri, set()).discard(kimlik)
        yanit = kutu[0]
        if "error" in yanit:
            raise Onaysiz(_(f"istemci soruyu gosteremedi: {yanit['error'].get('message')}",
                            f"the client could not show the question: {yanit['error'].get('message')}"))
        return yanit.get("result") or {}

    def sor(self, mesaj: str, alanlar: dict, zorunlu: list[str] | None = None) -> dict:
        """Kullanıcıya istemci üzerinden sorar; kabul edilen form içeriğini döndürür, aksi hâlde Onaysiz."""
        if not self.elicitation:
            raise Onaysiz(_(
                f"Bu istemci kullaniciya dogrudan soru soramiyor (MCP elicitation yok). Bu adimi kullanici kendisi "
                f"yapmali: `{_komut()} ui` (tarayicida dugmeler) ya da komut satirinda ilgili `theaipanel` komutu. "
                f"Komutu kendiniz calistirmayin.",
                f"This client cannot ask the user directly (no MCP elicitation). The user has to do this step: "
                f"`{_komut()} ui` (buttons in the browser) or the matching `theaipanel` command in a terminal. Do not "
                f"run the command yourself."))
        if len(mesaj) > MAX_SORU:
            raise ValueError(_("soru cok uzun; kullaniciya kesilmis metin gosterilmez. Maddeleri kisaltin ya da "
                               "kullanici `theaipanel ui` uzerinden karar versin.",
                               "the question is too long; the user is never shown a cut text. Shorten the items or "
                               "let the user decide in `theaipanel ui`."))
        sema = {"type": "object", "properties": alanlar}
        if zorunlu:
            sema["required"] = zorunlu
        bas = time.monotonic()
        sonuc = self.istek("elicitation/create", {"message": mesaj, "requestedSchema": sema})
        gecen_ham = time.monotonic() - bas
        gecen = round(gecen_ham, 2)
        self.iz("soru", eylem=str(sonuc.get("action"))[:20], sure_sn=gecen)
        if sonuc.get("action") != "accept":
            if sonuc.get("action") == "decline" and gecen_ham < ANINDA:
                raise Onaysiz(_(
                    f"istemci soruyu {gecen} sn icinde reddetti; pencere buyuk olasilikla hic gosterilmedi (bu arac "
                    f"ya da kipi kullaniciya soru gosteremiyor olabilir). Kullaniciya pencere gorup gormedigini sorun; "
                    f"gormediyse bu adimi kullanici `{_komut()} ui` uzerinden yapsin. Kendiniz yeniden denemeyin.",
                    f"the client declined the question within {gecen} s; the dialog was most likely never shown (this "
                    f"tool or mode may be unable to show questions). Ask the user whether they saw a dialog; if not, "
                    f"the user takes this step in `{_komut()} ui`. Do not retry on your own."))
            raise Onaysiz(_("kullanici onaylamadi", "the user did not confirm"))
        return sonuc.get("content") or {}

    def _iptal_et(self, kimlik: str) -> None:
        bekleyen = self._bekleyen.get(kimlik)
        if bekleyen and not bekleyen[0].is_set():
            bekleyen[1].append({"jsonrpc": "2.0", "id": kimlik, "result": {"action": "cancel"}})
            bekleyen[0].set()

    @contextlib.contextmanager
    def kapi(self, ad: str):
        """Bir çalışma için aynı anda tek kapı işlemi (iki form birbirinin kararını ezmez)."""
        with self._kapi_genel:
            kilit = self._kapi_kilitleri.setdefault(str(ad), threading.Lock())
        if not kilit.acquire(blocking=False):
            raise Onaysiz(_("bu calisma icin kullaniciya zaten bir soru acik; once onu yanitlayin",
                            "a question for this work is already open for the user; answer it first"))
        try:
            yield
        finally:
            kilit.release()

    def iz(self, olay: str, **alan) -> None:
        """Tanı günlüğü: works_dir/.mcp-gunluk.log (istemci, yetenekler, soruların sonucu). Metin ve anahtar yazılmaz."""
        try:
            from . import round as rnd
            yol = pathlib.Path(rnd.RUNS_DIR) / GUNLUK_ADI
            if yol.is_symlink() or not yol.parent.is_dir():
                return
            if yol.exists() and yol.stat().st_size > MAX_GUNLUK:
                os.replace(yol, yol.with_name(GUNLUK_ADI + ".1"))
            kayit = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": os.getpid(), "olay": olay, **alan}
            fd = os.open(yol, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def onayla(self, mesaj: str, etiket: str) -> None:
        icerik = self.sor(mesaj, {"onay": {"type": "boolean", "title": etiket, "default": False}}, ["onay"])
        if icerik.get("onay") is not True:
            raise Onaysiz(_("kullanici onaylamadi", "the user did not confirm"))

    # --- döngü -------------------------------------------------------------------------------
    def calistir(self) -> int:
        for satir in self.giris:
            satir = satir.strip()
            if not satir:
                continue
            try:
                ileti = json.loads(satir)
            except (json.JSONDecodeError, UnicodeDecodeError):
                self.gonder({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
                continue
            if not isinstance(ileti, dict):
                continue
            if "method" not in ileti:                      # bizim isteğimize yanıt
                kimlik = ileti.get("id")
                gecerli = (ileti.get("jsonrpc") == "2.0" and isinstance(kimlik, str)
                           and (("result" in ileti) != ("error" in ileti))
                           and isinstance(ileti.get("result", {}), dict) and isinstance(ileti.get("error", {}), dict))
                bekleyen = self._bekleyen.get(kimlik) if gecerli else None
                if bekleyen and not bekleyen[0].is_set():
                    bekleyen[1].append(ileti)
                    bekleyen[0].set()
                continue
            if "id" not in ileti:                          # bildirim
                if ileti.get("method") == "notifications/cancelled":
                    hedef = str((ileti.get("params") or {}).get("requestId"))
                    self._iptal.add(hedef)
                    for soru in list(self._cagri_sorulari.get(hedef, ())):
                        self._iptal_et(soru)
                continue
            if ileti["method"] == "tools/call":           # soru sorabilir: okuma döngüsünü bekletmez
                self._akanlar = [x for x in self._akanlar if x.is_alive()]
                if len(self._akanlar) >= MAX_ESZAMANLI:
                    self.gonder({"jsonrpc": "2.0", "id": ileti["id"],
                                 "error": {"code": -32000, "message": "too many concurrent tool calls"}})
                    continue
                t = threading.Thread(target=self._yanitla, args=(ileti,), daemon=True)
                self._akanlar.append(t)
                t.start()
            else:
                self._yanitla(ileti)
        self._kapandi = True
        for soru in list(self._bekleyen):                  # girdi kapandı: açık sorular yanıtlanamaz
            self._iptal_et(soru)
        for t in self._akanlar:                            # süren araç çağrıları yanıtını yazsın
            t.join(30)
        self._isleri_bekle()
        return 0

    def _isleri_bekle(self) -> None:
        """İstemci kapandı; arka plandaki model çağrıları yarıda kesilmez, bitip sonuçlarını yazar."""
        bildirildi = False
        while self.isler.suren():
            if not bildirildi:
                print(_(f"theaipanel mcp: suren isler bitince kapanacak: {', '.join(self.isler.suren())}",
                        f"theaipanel mcp: exits after the running jobs finish: {', '.join(self.isler.suren())}"),
                      file=sys.stderr, flush=True)
                bildirildi = True
            time.sleep(1)

    def _yanitla(self, ileti: dict) -> None:
        kimlik, yontem, p = ileti["id"], ileti["method"], ileti.get("params") or {}
        self._yerel.cagri = str(kimlik)
        try:
            if yontem == "initialize":
                istenen = p.get("protocolVersion")
                el = (p.get("capabilities") or {}).get("elicitation")
                # Boş nesne = form (geriye uyum); yalnızca "url" bildiren istemciye form gönderilmez.
                self.elicitation = isinstance(el, dict) and (not el or "form" in el)
                from .ortam import SON_EKLENEN
                self.iz("baglanti", istemci=_istemci_ozeti(p.get("clientInfo")),
                        yetenekler=sorted(str(k)[:40] for k in (p.get("capabilities") or {}))[:20]
                        if isinstance(p.get("capabilities"), dict) else [],
                        elicitation=sorted(str(k)[:20] for k in el)[:10] if isinstance(el, dict) else bool(el),
                        protokol=str(istenen)[:20], kabuktan=list(SON_EKLENEN))
                if os.environ.get("THEAIPANEL_MCP_IZ"):
                    print(f"theaipanel mcp: istemci {p.get('clientInfo')} yetenekler {p.get('capabilities')}",
                          file=sys.stderr, flush=True)
                sonuc = {"protocolVersion": istenen if istenen in PROTOKOLLER else PROTOKOLLER[0],
                         "capabilities": {"tools": {}},
                         "serverInfo": {"name": "theaipanel", "version": __version__},
                         "instructions": _(
                             "The AI Panel: metni yalitilmis hakem modellerine inceletir. Kapi kararlari kullanicinindir: "
                             "kullanicinin yerine karar verme; ara(c)lar kullaniciya kendisi sorar.",
                             "The AI Panel reviews a text with isolated reviewer models. Gate decisions belong to the "
                             "user: never decide for them; the tools ask the user themselves.")}
            elif yontem == "ping":
                sonuc = {}
            elif yontem == "tools/list":
                sonuc = {"tools": ARACLAR}
            elif yontem == "tools/call":
                sonuc = self.arac(p.get("name"), p.get("arguments") or {})
            else:
                self.gonder({"jsonrpc": "2.0", "id": kimlik,
                             "error": {"code": -32601, "message": f"method not found: {yontem}"}})
                return
            if str(kimlik) not in self._iptal:              # iptal edilen isteğe yanıt gönderilmez
                self.gonder({"jsonrpc": "2.0", "id": kimlik, "result": sonuc})
        except Exception as e:                              # sunucu çökmez
            traceback.print_exc(file=sys.stderr)
            self.gonder({"jsonrpc": "2.0", "id": kimlik, "error": {"code": -32603, "message": str(e)[:300]}})
        finally:
            self._iptal.discard(str(kimlik))
            self._cagri_sorulari.pop(str(kimlik), None)

    # --- araçlar -----------------------------------------------------------------------------
    def arac(self, ad: str, a: dict) -> dict:
        from .ui.api import ApiHatasi
        islev = getattr(self, f"_a_{ad}", None) if isinstance(ad, str) and ad.startswith("panel_") else None
        if islev is None:
            return {"content": [{"type": "text", "text": f"unknown tool: {ad}"}], "isError": True}
        try:
            return {"content": [{"type": "text", "text": _metin(islev(a))}]}
        except Onaysiz as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}
        except ApiHatasi as e:
            return {"content": [{"type": "text", "text": _metin(e.sozluk())}], "isError": True}
        except (ValueError, OSError) as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}

    def _saglayicilar(self, meta: dict | None = None) -> list[dict]:
        """Metni alacak roller. Son sınav hakemi çalışmada açılmışsa (config kapalı olsa da) listededir."""
        from .adapters import ADAPTERS
        from .holdout import is_enabled
        roller = [*(r for r in self.cfg.get("reviewers") or [] if r.get("enabled", True)),
                  self.cfg.get("editor"), self.cfg.get("reviser")]
        h = self.cfg.get("holdout")
        if isinstance(h, dict) and is_enabled(meta or {}, self.cfg):
            roller.append(h)
        satirlar = []
        for r in roller:
            if not isinstance(r, dict) or r.get("adapter") not in ADAPTERS:
                continue
            sinif = ADAPTERS[r["adapter"]]
            uc = sinif.configured_endpoint(self.cfg)
            not_ = _(sinif.info.data_note, sinif.info.data_note_en or sinif.info.data_note)
            if uc and uc.get("host"):
                not_ = _(f"Metin {uc['host']} adresine gonderilir.", f"Text is sent to {uc['host']}.")
            satirlar.append({"rol": r.get("id") or "", "adapter": r["adapter"], "model": r.get("model"),
                             "veri": not_})
        return satirlar

    def _veri_metni(self, meta: dict | None = None) -> str:
        notlar = sorted({s["veri"] for s in self._saglayicilar(meta)})
        return " ".join(notlar) or _("Rol tanimli degil.", "No roles defined.")

    def _a_panel_status(self, a: dict) -> dict:
        from .ui import api
        return {**api.durum_bilgisi(self.cfg), "saglayicilar": self._saglayicilar(),
                "kullaniciya_sorabilir": self.elicitation,
                "komut": _komut(),
                "calismalar": api.calismalar(self.isler)["calismalar"][:30],
                "olcutler": api.olcutler()["olcutler"]}

    def _a_panel_brief_template(self, a: dict) -> dict:
        from .ui import api
        return api.brief_sablonu()

    def _taslak(self, yol: str) -> tuple[str, str]:
        if not isinstance(yol, str) or not yol.strip():
            raise ValueError(_("draft_path gerekli", "draft_path is required"))
        p = (self.kok / yol).resolve()
        if p != self.kok and self.kok not in p.parents:
            raise ValueError(_(f"taslak calisma klasorunun ({self.kok}) disinda; okunmaz",
                               f"the draft is outside the working folder ({self.kok}); it is not read"))
        uzanti = p.suffix.lstrip(".").lower()
        if uzanti not in ("md", "txt", "tex"):
            raise ValueError(_("taslak .md, .txt ya da .tex olmali", "the draft must be .md, .txt or .tex"))
        eksik = ValueError(_("taslak dosyasi yok ya da cok buyuk", "the draft file is missing or too large"))
        try:
            veri = self._icerden_oku(p.relative_to(self.kok).parts)
        except OSError:
            raise eksik from None
        if len(veri) > MAX_TASLAK:
            raise eksik
        return veri.decode("utf-8"), uzanti

    def _icerden_oku(self, parcalar: tuple[str, ...]) -> bytes:
        """Kökten başlayıp her klasörü sembolik bağlantı izlemeden açarak okur: yol çözümlendikten sonra bir klasör
        bağlantıyla değiştirilse de proje dışı okunmaz. dir_fd olmayan sistemde (Windows) çözümlenmiş yol ile açılan
        dosyanın aynı olduğu denetlenir."""
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        if not parcalar:
            raise OSError("bos yol")
        if os.open in os.supports_dir_fd and hasattr(os, "O_DIRECTORY"):
            fd = os.open(self.kok, os.O_RDONLY | os.O_DIRECTORY | nofollow)
            try:
                for parca in parcalar[:-1]:
                    yeni = os.open(parca, os.O_RDONLY | os.O_DIRECTORY | nofollow, dir_fd=fd)
                    os.close(fd)
                    fd = yeni
                dosya = os.open(parcalar[-1], os.O_RDONLY | nofollow | getattr(os, "O_NONBLOCK", 0), dir_fd=fd)
            finally:
                os.close(fd)
        else:
            yol = self.kok.joinpath(*parcalar)
            once = os.stat(yol)
            dosya = os.open(yol, os.O_RDONLY | nofollow)
            st = os.fstat(dosya)
            if (st.st_dev, st.st_ino) != (once.st_dev, once.st_ino):
                os.close(dosya)
                raise OSError("degisti")
        with os.fdopen(dosya, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise OSError("duzenli dosya degil")
            return f.read(MAX_TASLAK + 1)

    def _koruma_onayi(self, e, ne: str) -> None:
        satirlar = "; ".join(f"{k}: {', '.join(str(n) for n in v[:20])}" for k, v in (e.ek.get("satirlar") or {}).items())
        self.onayla(_(f"Veri koruma: {ne} icinde korunan desenler var (satirlar: {satirlar}). Yine de gonderilsin mi?",
                      f"Data guard: protected patterns found in {ne} (lines: {satirlar}). Send anyway?"),
                    _("Evet, gonder", "Yes, send"))

    def _a_panel_new_work(self, a: dict) -> dict:
        from .ui import api
        metin, uzanti = self._taslak(a.get("draft_path"))
        govde = {"ad": a.get("name"), "metin": metin, "brief": a.get("brief") or "", "uzanti": uzanti}
        try:
            _k, sonuc = api.yeni_calisma(govde, self.cfg, self.isler)
        except api.ApiHatasi as e:
            if e.ek.get("kod") != "veri_koruma_onay":
                raise
            self._koruma_onayi(e, _("taslak ya da brief", "the draft or brief"))
            _k, sonuc = api.yeni_calisma({**govde, "onay": True}, self.cfg, self.isler)
        sonuc["klasor"] = str(api.calisma_yolu(sonuc["ad"]))
        return sonuc

    def _a_panel_work(self, a: dict) -> dict:
        from .ui import api
        b = api.calisma(a.get("work"), self.isler)
        i = b.get("is")
        return {"ad": b["ad"], "durum": b["durum"], "tur": b["tur"], "max_tur": b.get("max_tur"),
                "mesaj": b.get("mesaj"), "klasor": str(api.calisma_yolu(b["ad"])),
                "is": ({"tur": i["tur"], "durum": i["durum"], "son_satirlar": i["satirlar"][-MAX_SATIR:]} if i else None),
                "kararlar": b.get("kararlar"), "editor_md": _kisalt(b.get("editor_md")),
                "son_kabul_md": _kisalt(b.get("son_kabul_md")),
                "son_metin_var": b.get("son_metin") is not None}

    def _a_panel_start_review(self, a: dict) -> dict:
        from .ui import api
        ad, olcut = a.get("work"), a.get("rubric")
        run_dir = api.calisma_yolu(ad)
        if olcut not in api.olcutler()["olcutler"]:
            raise ValueError(_("gecersiz olcut", "invalid rubric"))
        cfg = {**self.cfg, "gate": "manual"}                # MCP'den başlayan çalışmada kapı hep elle
        with self.kapi(ad):
            taslak, metin, brief, imza = api._ozet(run_dir)  # onay bu içeriğe bağlı
            self.onayla(_(f"'{ad}' calismasi '{olcut}' olcutuyle incelemeye gonderilecek.\n"
                          f"Metin: {taslak.name}, {len(metin.split())} sozcuk; brief {len(brief.split())} sozcuk "
                          f"(ozet {imza[:12]}).\n{self._veri_metni()}\nMetin, brief ve olcut bu saglayicilara gider; "
                          f"bir tur kota harcar. Baslatilsin mi?",
                          f"The work '{ad}' will be reviewed with the rubric '{olcut}'.\n"
                          f"Text: {taslak.name}, {len(metin.split())} words; brief {len(brief.split())} words "
                          f"(digest {imza[:12]}).\n{self._veri_metni()}\nThe text, brief and rubric go to these "
                          f"providers; a round uses quota. Start?"),
                        _("Evet, gonder ve baslat", "Yes, send and start"))
            govde = {"olcut": olcut, "imza": imza}
            try:
                return api.baslat(ad, govde, cfg, self.isler)
            except api.ApiHatasi as e:
                if e.ek.get("kod") != "veri_koruma_onay":
                    raise
                self._koruma_onayi(e, _("metin, brief ya da olcut", "the text, brief or rubric"))
                return api.baslat(ad, {**govde, "onay": True}, cfg, self.isler)

    @staticmethod
    def _madde_metni(ek: dict) -> str:
        """Kaydedilecek alanların tamamı (kesilmeden): kullanıcı neyi onayladığını görür."""
        adlar = {"action": _("eylem", "action"), "severity": _("onem", "severity"), "note": _("not", "note"),
                 "author_input": _("yazar bilgisi", "author input"), "location": _("yer", "location"),
                 "title": _("baslik", "title"), "duplicate_of": _("kopyasi oldugu kayit", "duplicate of")}
        return "".join(f"\n    {adlar[k]}: {v}" for k, v in ek.items() if k in adlar and v not in (None, ""))

    def _a_panel_decide(self, a: dict) -> dict:
        """Ajanın önerisi kullanıcıya form olarak gösterilir; kaydedilen, kullanıcının formda seçtiğidir. Kaydedilecek
        her alan (eylem, önem, not, yazar bilgisi, yer, kendi maddeleri) soruda kesilmeden görünür."""
        from .ui import api
        ad = a.get("work")
        with self.kapi(ad):
            b = api.calisma(ad, self.isler)
            kararlar = b.get("kararlar")
            if not isinstance(kararlar, dict):
                raise ValueError(_("bu calismada karar bekleyen bir kapi yok", "this work has no open decision gate"))
            gosterilen = self._karar_ozeti(ad, kararlar["round"])   # form bu içerikten; kayıtta değişmemiş olmalı
            if not gosterilen:
                raise ValueError(_("karar dosyasi okunamadi", "the decisions file could not be read"))
            oneri_plan = {str(m.get("id")): m for m in a.get("plan") or [] if isinstance(m, dict)}
            oneri_ask = {str(m.get("ledger_id")): m for m in a.get("ask") or [] if isinstance(m, dict)}
            kendi = [m for m in a.get("user_items") or [] if isinstance(m, dict) and str(m.get("action") or "").strip()]
            alanlar, harita, satirlar = {}, {}, []
            for tur, liste, anahtar, oneri in (("plan", kararlar.get("plan") or [], "id", oneri_plan),
                                               ("ask", kararlar.get("ask") or [], "ledger_id", oneri_ask)):
                for m in liste:
                    kim = str(m.get(anahtar))
                    o = oneri.get(kim, {})
                    varsayilan = o.get("decision") if o.get("decision") in ("kabul", "ret") else m.get("decision")
                    ek = {x: str(o[x]) for x in ("action", "severity", "note", "author_input", "location")
                          if o.get(x) not in (None, "")}
                    # Dosyada zaten duran alanlar da gösterilir (kaydedilen = gösterilen).
                    gorunen = {x: m.get(x) for x in ("action", "severity", "note", "author_input", "location",
                                                     "duplicate_of")}
                    gorunen.update(ek)
                    k = f"k{len(alanlar)}"
                    secenek, adlar = ["kabul", "ret"], [_("kabul", "accept"), _("ret", "reject")]
                    if m.get("duplicate_of"):                # kopya: karar hedef kaydın kararını izler
                        secenek.append("kopya")
                        adlar.append(_(f"{m['duplicate_of']} kararini izle", f"follow the decision on {m['duplicate_of']}"))
                        varsayilan = "kopya" if o.get("decision") not in ("kabul", "ret") else varsayilan
                    alan = {"type": "string", "enum": secenek, "enumNames": adlar,
                            "title": f"{kim} [{gorunen.get('severity')}] {m.get('title') or ''}"[:120]}
                    if varsayilan in secenek:
                        alan["default"] = varsayilan
                    alanlar[k] = alan
                    harita[k] = (tur, anahtar, kim, ek)
                    degisen = [x for x in ek if str(m.get(x) or "") != ek[x]]
                    satirlar.append(f"- {kim} {m.get('title') or ''}" + self._madde_metni(gorunen)
                                    + (_(f"\n    (ajanin degistirdigi alanlar: {', '.join(degisen)})",
                                         f"\n    (fields changed by the agent: {', '.join(degisen)})") if degisen else ""))
            for j, m in enumerate(kendi):
                k = f"u{j}"
                ek = {x: str(m[x]) for x in ("action", "location", "title", "severity", "note") if m.get(x)}
                alanlar[k] = {"type": "boolean", "default": False,
                              "title": (_("Kendi maddem olarak ekle: ", "Add as my own item: ") + str(m.get("action")))[:120]}
                satirlar.append(f"- {_('kendi madde onerisi', 'proposed own item')} u{j}" + self._madde_metni(ek))
            onceki = [x for x in kararlar.get("user_items") or [] if isinstance(x, dict)]
            for m in onceki:                                 # daha önce kaydedilmiş kendi maddeleri: korunur, gösterilir
                satirlar.append(f"- {_('kayitli kendi maddeniz (korunur)', 'your saved own item (kept)')}"
                                + self._madde_metni({x: m.get(x) for x in ("action", "location", "title", "severity",
                                                                            "note")}))
            if not alanlar:                                  # karar verilecek madde yok: kullanıcı yine onaylar
                self.onayla(_(f"'{ad}' tur {kararlar['round']}: kapida karar verilecek madde yok."
                              + ("\n" + "\n".join(satirlar) if satirlar else "") + "\nBoyle kaydedilsin mi?",
                              f"'{ad}' round {kararlar['round']}: there is nothing to decide at this gate."
                              + ("\n" + "\n".join(satirlar) if satirlar else "") + "\nSave it as it is?"),
                            _("Evet, kaydet", "Yes, save"))
                if self._karar_ozeti(ad, kararlar["round"]) != gosterilen:
                    raise Onaysiz(_("kararlar soru acikken degisti; kaydedilmedi",
                                    "the decisions changed while the question was open; not saved"))
                self._kararlar[ad] = (kararlar["round"], gosterilen)
                return {"kararlar": kararlar}
            icerik = self.sor(
                _(f"'{ad}' tur {kararlar['round']} kapi kararlari. Her madde icin kabul ya da ret secin; ajanin onerisi "
                  f"on secili. Asagidaki alanlar oldugu gibi kaydedilir. Kendi madde onerileri yalnizca isaretlerseniz "
                  f"eklenir.\n" + "\n".join(satirlar),
                  f"Gate decisions for '{ad}', round {kararlar['round']}. Choose accept or reject for each item; the "
                  f"agent's proposal is preselected. The fields below are saved as shown. Proposed own items are added "
                  f"only if you tick them.\n" + "\n".join(satirlar)),
                alanlar, [k for k in alanlar if k.startswith("k")])
            govde = {"round": kararlar["round"], "plan": [], "ask": [], "beklenen_sha256": gosterilen}
            for k, (tur, anahtar, kim, ek) in harita.items():
                secim = icerik.get(k)
                if secim not in alanlar[k]["enum"]:
                    raise Onaysiz(_(f"{kim} icin karar secilmedi", f"no decision chosen for {kim}"))
                if secim == "kopya":
                    govde[tur].append({anahtar: kim, **ek})
                elif "kopya" in alanlar[k]["enum"]:          # kullanıcı kopya bağını bırakıp kendisi karar verdi
                    govde[tur].append({anahtar: kim, **ek, "decision": secim, "duplicate_of": None})
                else:
                    govde[tur].append({anahtar: kim, **ek, "decision": secim})
            secilen = [m for j, m in enumerate(kendi) if icerik.get(f"u{j}") is True]
            if secilen:
                govde["user_items"] = onceki + [{x: m[x] for x in ("action", "location", "title", "severity", "note")
                                                 if m.get(x)} for m in secilen]
            try:
                sonuc = api.kararlari_kaydet(ad, govde, self.cfg, self.isler)
            except api.ApiHatasi as e:
                if e.ek.get("kod") != "veri_koruma_onay":
                    raise
                self._koruma_onayi(e, _("kararlar", "the decisions"))
                sonuc = api.kararlari_kaydet(ad, {**govde, "onay": True}, self.cfg, self.isler)
            # Özet, kayıt kilidi altında yazılan içerikten: sonradan araya giren değişiklik onaylanmış sayılmaz.
            self._kararlar[ad] = (kararlar["round"], sonuc.get("sha256") or "")
            return sonuc

    @staticmethod
    def _karar_ozeti(ad: str, tur: int) -> str:
        from .ui import api
        yol = api.calisma_yolu(ad) / f"tur-{tur:02d}" / "decisions.yaml"
        return _ozet(yol.read_bytes()) if yol.is_file() and not yol.is_symlink() else ""

    def _kapi_durumu(self, ad: str) -> tuple[str, int | None, str]:
        from .ui import api
        from .ui import durum as drm
        run_dir = api.calisma_yolu(ad)
        d = drm.durum(run_dir)
        n = drm.karar_turu(run_dir, d) if d in drm.KARAR_DURUMLARI else None
        return d, n, (self._karar_ozeti(ad, n) if n else "")

    def _uygulanmamis_karar(self, ad: str) -> bool:
        """Son turda karar dosyası var ve bu oturumda kullanıcının onayladığı dosya değil mi?"""
        from .loop import latest_round
        from .ui import api
        try:
            n = latest_round(api.calisma_yolu(ad))
        except Exception:
            return False
        ozet = self._karar_ozeti(ad, n) if n else ""
        return bool(ozet) and self._kararlar.get(ad) != (n, ozet)

    def _a_panel_continue(self, a: dict) -> dict:
        from .round import load_run
        from .ui import api
        from .ui import durum as drm
        ad = a.get("work")
        run_dir = api.calisma_yolu(ad)
        tekrar = a.get("retry_reviewers") is True
        with self.kapi(ad):
            b = api.calisma(ad, self.isler)
            meta = load_run(run_dir) if (run_dir / "run.json").exists() else {}
            if meta.get("gate") == "auto":
                raise Onaysiz(_("bu calisma otomatik kapiyla baslatilmis; buradan devam edilmez. Kullanici "
                                "`theaipanel ui` ya da komut satirindan devam etsin.",
                                "this work was started with an automatic gate; it is not continued from here. The "
                                "user continues it in `theaipanel ui` or the terminal."))
            once = self._kapi_durumu(ad)
            d, n, ozet = once
            if meta.get("awaiting_shortening") or meta.get("awaiting_final_length"):
                d = "kisaltma"
            if d not in drm.KARAR_DURUMLARI and self._uygulanmamis_karar(ad):
                raise Onaysiz(_("son turun karar dosyasi bu oturumda kullaniciya sorulmadan kaydedilmis (or. yarim kalan "
                                "tur). Kullanici `theaipanel ui` ya da komut satirindan devam etsin.",
                                "the last round's decisions file was not confirmed by the user in this session (e.g. "
                                "a half-finished round). The user continues in `theaipanel ui` or the terminal."))
            if d == "kisaltma":
                raise Onaysiz(_("kisaltma kararlari buradan verilmez; kullanici `theaipanel ui` ya da komut satirindan "
                                "devam etsin.", "shortening decisions are not made from here; the user continues in "
                                "`theaipanel ui` or the terminal."))
            karar_metni = ""
            if d in drm.KARAR_DURUMLARI:                    # kapıda: yalnızca kullanıcının formda verdiği kararlar
                if not n or not ozet or self._kararlar.get(ad) != (n, ozet):
                    raise Onaysiz(_("bu kapida kullanici henuz karar vermedi (ya da kararlar sonradan degisti). Once "
                                    "panel_decide ile kullaniciya sorun ya da kullanici `theaipanel ui` uzerinden "
                                    "karar verip devam etsin.",
                                    "the user has not decided at this gate yet (or the decisions changed since). Ask "
                                    "the user with panel_decide first, or let the user decide and continue in "
                                    "`theaipanel ui`."))
                k = b.get("kararlar") or {}
                karar_metni = "\n" + "\n".join(
                    f"- {m.get('id') or m.get('ledger_id')}: {m.get('decision')}"
                    + (f" ({_('kopya', 'duplicate')}: {m['duplicate_of']})" if m.get("duplicate_of") else "")
                    for m in [*(k.get("plan") or []), *(k.get("ask") or [])]) + (
                    _(f"\n- kendi maddeleriniz: {len(k.get('user_items') or [])}",
                      f"\n- your own items: {len(k.get('user_items') or [])}") if k.get("user_items") else "")
            self.onayla(_(f"'{ad}': {b.get('mesaj') or ''}{karar_metni}\nBu kararlar uygulanip sonraki adim "
                          f"calistirilsin mi? {self._veri_metni(meta)} Kota harcar."
                          + (" Basarisiz hakemler yeniden cagrilir." if tekrar else ""),
                          f"'{ad}': {b.get('mesaj') or ''}{karar_metni}\nApply these decisions and run the next "
                          f"step? {self._veri_metni(meta)} Uses quota."
                          + (" Failed reviewers are called again." if tekrar else "")),
                        _("Evet, devam", "Yes, continue"))
            degisti = _("calisma ya da kararlar onaydan sonra degisti; devam edilmedi",
                        "the work or its decisions changed after confirmation; not continued")
            if self._kapi_durumu(ad) != once:
                raise Onaysiz(degisti)
            # İş kilidi alındıktan sonra bir kez daha: araya giren arayüz ya da komut satırı değişikliği uygulanmaz.
            return api.devam(ad, {"retry_reviewers": tekrar}, self.cfg, self.isler,
                             on_kosul=lambda: None if self._kapi_durumu(ad) == once else degisti)

    def _a_panel_finish(self, a: dict) -> dict:
        from .holdout import current_final_draft
        from .round import sha256
        from .ui import api
        ad = a.get("work")
        run_dir = api.calisma_yolu(ad)
        if not (run_dir / "run.json").exists():
            raise ValueError(_("calisma henuz baslatilmadi", "the work has not started"))
        with self.kapi(ad):
            b = api.calisma(ad, self.isler)
            taslak = current_final_draft(run_dir)
            ozet = sha256(taslak)
            self.onayla(_(f"'{ad}': {b.get('mesaj') or ''}\nSon metin olarak kabul edilecek taslak: "
                          f"{taslak.relative_to(run_dir)} (ozet {ozet[:12]}). Son kabul verilsin mi? (Acik kayit varsa "
                          f"calisma onlarla birlikte biter.)",
                          f"'{ad}': {b.get('mesaj') or ''}\nDraft to accept as the final text: "
                          f"{taslak.relative_to(run_dir)} (digest {ozet[:12]}). Give final acceptance? (If records "
                          f"are open, the work finishes with them.)"), _("Evet, bitir", "Yes, finish"))
            degisti = _("taslak onaydan sonra degisti; bitirilmedi", "the draft changed after confirmation; not finished")

            def ayni() -> bool:
                return current_final_draft(run_dir) == taslak and sha256(taslak) == ozet
            if not ayni():
                raise Onaysiz(degisti)
            return api.bitir(ad, self.cfg, self.isler, on_kosul=lambda: None if ayni() else degisti)


def _arac(ad: str, aciklama: str, ozellikler: dict | None = None, zorunlu: list[str] | None = None,
          salt_okunur: bool = False) -> dict:
    sema = {"type": "object", "properties": ozellikler or {}}
    if zorunlu:
        sema["required"] = zorunlu
    return {"name": ad, "description": aciklama, "inputSchema": sema,
            "annotations": {"readOnlyHint": salt_okunur, "openWorldHint": not salt_okunur}}


_IS = {"work": {"type": "string", "description": "Work name (the folder name in works_dir), e.g. 2026-12-04_report"}}
_MADDE = {"type": "object", "properties": {
    "decision": {"type": "string", "enum": ["kabul", "ret"], "description": "kabul = accept, ret = reject"},
    "action": {"type": "string"}, "severity": {"type": "string", "enum": ["kritik", "major", "minor"]},
    "note": {"type": "string"}, "author_input": {"type": "string"}, "location": {"type": "string"}}}

ARACLAR = [
    _arac("panel_status", "Panel version, configured roles, which providers receive the text, whether the user can be "
          "asked through this client, recent works and rubrics. Uses no quota.", salt_okunur=True),
    _arac("panel_brief_template", "The brief template (purpose, reader, quality bar, failure criteria, delivery, "
          "length). Fill it only with what the user said.", salt_okunur=True),
    _arac("panel_new_work", "Create a work from a draft file inside the current project folder and a brief written "
          "from the user's answers. Does not start a review.",
          {"name": {"type": "string", "description": "short name, e.g. setup-guide"},
           "draft_path": {"type": "string", "description": "draft file (.md/.txt/.tex), relative to the project"},
           "brief": {"type": "string", "description": "the filled brief (markdown)"}},
          ["name", "draft_path", "brief"]),
    _arac("panel_work", "State of a work: status, message, current job and its last log lines, the open gate items "
          "(kararlar) and the editor report. Poll this while a job runs.", _IS, ["work"], salt_okunur=True),
    _arac("panel_start_review", "Start round 1 in the background (gate is always manual). The panel itself asks the "
          "user to confirm sending the text to the providers.",
          {**_IS, "rubric": {"type": "string", "description": "rubric name, e.g. general"}}, ["work", "rubric"]),
    _arac("panel_decide", "Propose gate decisions from what the user told you. The panel shows them to the user as a "
          "form; what the user picks there is saved, not your proposal. Do not call it before asking the user.",
          {**_IS, "plan": {"type": "array", "items": {**_MADDE, "properties": {
              **_MADDE["properties"], "id": {"type": "string", "description": "plan item id, e.g. P-01"}}}},
           "ask": {"type": "array", "items": {**_MADDE, "properties": {
               **_MADDE["properties"], "ledger_id": {"type": "string", "description": "e.g. I-004"}}}},
           "user_items": {"type": "array", "items": {"type": "object", "properties": {
               "action": {"type": "string"}, "title": {"type": "string"}, "location": {"type": "string"},
               "severity": {"type": "string", "enum": ["kritik", "major", "minor"]}, "note": {"type": "string"}},
               "required": ["action"]}}}, ["work"]),
    _arac("panel_continue", "Run the next step in the background. At a gate it only applies decisions the user made "
          "in the panel_decide dialog of this session. The panel asks the user to confirm.", {**_IS, "retry_reviewers": {"type": "boolean"}}, ["work"]),
    _arac("panel_finish", "Final acceptance. The panel asks the user to confirm.", _IS, ["work"]),
]


def calistir(cfg: dict) -> int:
    """stdout yalnızca protokole ayrılır; panelin öteki çıktıları stderr'e gider."""
    cikis = sys.stdout.buffer
    sys.stdout = sys.stderr
    giris = (satir.decode("utf-8", errors="replace") for satir in sys.stdin.buffer)
    try:
        return Sunucu(cfg, giris, cikis, pathlib.Path(os.getcwd())).calistir()
    except (KeyboardInterrupt, BrokenPipeError):           # istemci kapanırken
        return 0
