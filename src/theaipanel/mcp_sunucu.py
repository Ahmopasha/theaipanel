"""`theaipanel mcp`: paneli MCP istemcilerine (Claude Code, Codex, Antigravity, Kimi Code) stdio üzerinden açar.

Bağımlılık yok: JSON-RPC 2.0, satır başına bir ileti. Araçlar web arayüzünün API işlevlerini kullanır (aynı
doğrulama, aynı çalışma kilidi, aynı karar günlüğü).

Kapı kullanıcıdadır. Metni sağlayıcılara gönderen, kota harcayan ya da kapı kararı veren her araç kullanıcıya
istemci üzerinden doğrudan sorar (MCP elicitation). Soru aracın kendi ekranında kullanıcıya gösterilir, ajana araç
olarak sunulmaz; ajan yalnızca öneri getirir. İstemci elicitation hiç desteklemiyorsa (Kimi) bu araçlar çalışmaz:
sunucu web arayüzünü kendi sürecinde başlatır ve çalışmanın sayfasını kullanıcının tarayıcısında açar; karar orada,
kullanıcının düğmeleriyle verilir. Oturum anahtarı ajana verilmez (yalnızca tarayıcıya gider). Pencere desteğini
bildirip pencereyi göstermeden geri çeviren istemcide (Antigravity masaüstü) tarayıcı açılmaz: eklenti olarak
kullanılan programın dışına çıkılmaz; ajan kullanıcıya pencerenin gösterilmediğini söyler. Düzenleyici istemcilerde
(VS Code ve türevleri; ya da THEAIPANEL_TARAYICI_YOK ortam değişkeniyle) tarayıcı yedeği hiç yoktur: kart
gösterilemez, reddedilir ya da kapatılırsa adım durur. Onay kartı tek seçimli bir listedir ("Vazgeç" ve eylemin
adı, varsayılansız); yalnızca eylemin adı birebir seçilirse onay sayılır. Okuma araçları (durum,
çalışma ayrıntısı) her istemcide çalışır.

Onay, gösterilen içeriğe bağlıdır: başlatmada metin ve brief'in özeti, devamda kaydedilen kararlar, son kabulde son
taslak soru sorulmadan önce okunur; yanıt geldiğinde değişmişse işlem yapılmaz. Bir çalışma için aynı anda tek soru
açık olur; aynı iş için başka bir sohbetin (başka bir sunucu sürecinin) sorusu da dosya kilidiyle (`.kapi`) beklemez,
reddedilir. Kapıdaki devam yalnızca bu oturumda kullanıcının formda verdiği kararlarla yapılır.

Sınır: elicitation yanıtını istemci (ajan aracı) iletir; sunucu yanıtın kullanıcıdan geldiğini ayrıca doğrulayamaz.
Kabuk erişimi olan bir ajan paneli komut satırından da çalıştırabilir. Bu katman, dürüst ajanın kullanıcıyı atlamasını
önler; kötü niyetli bir ajana karşı yalıtım değildir.

Çalışma dizini kuralı: taslak yalnızca sunucunun başlatıldığı klasörün (ajanın projesi) içinden okunur. Sunucu
istemcinin bildirdiği proje klasörlerinin (MCP roots) dışında başlatıldıysa (VS Code'un Local kipi ev klasörünü
verir) ilk araç çağrısında klasörü istemciden sorar ve ilkini kullanır;
çalışmalar panelin kendi works_dir klasöründedir. Sunucu başka dosyaya dokunmaz.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import pathlib
import re
import stat
import sys
import threading
import time
import traceback
import urllib.parse

from . import __version__
from .asama import Asama, oku as oku_asama
from . import dil, ilk_izlenim
from .config import rubric_names
from .dil import _, kisi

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


KOK_SURESI = 10             # istemciden proje klasörünü (roots/list) beklerken en uzun süre (sn)
ANINDA = 1.5                # bu süreden kısa ret: istemci büyük olasılıkla pencereyi hiç göstermedi
TARAYICI_YOK_ORTAMI = "THEAIPANEL_TARAYICI_YOK"     # "1": pencere gösterilemeyince tarayıcı hiç açılmaz
# İstemci adında bunlardan biri geçiyorsa düzenleyici kipi: pencere gösterilemeyen adım durur, tarayıcı açılmaz.
# VS Code 1.151 ajan sunucusu "vscode-agent-host", klasik sohbet "Visual Studio Code" bildiriyor.
DUZENLEYICI_ISTEMCILERI = ("vscode", "visual studio code", "code - oss", "code - insiders", "vscodium")
KAPI_DOSYASI = ".kapi"      # sohbetler (süreçler) arası kapı kilidi: bir çalışma için aynı anda tek açık soru


def duzenleyici_istemcisi_mi(ad) -> bool:
    """İstemci adı (clientInfo.name) bir kod düzenleyicisine (VS Code ailesi) mi ait?"""
    ad = str(ad or "").strip().lower()
    return any(x in ad for x in DUZENLEYICI_ISTEMCILERI)


def duz_metin(mesaj: str) -> str:
    """Soruyu Markdown işleyen istemciler (VS Code) için kod bloğuna alır: yamanın +/- satırları madde imine,
    girinti boşluğa dönüşmez; dosya ya da model metnindeki Markdown (bağlantı, başlık) işlenmez."""
    en_uzun = max((len(m) for m in re.findall(r"`+", mesaj)), default=0)
    cit = "`" * max(3, en_uzun + 1)
    return f"{cit}text\n{mesaj}\n{cit}"


def kok_secimi(kok: pathlib.Path, kokler) -> pathlib.Path | None:
    """İstemcinin bildirdiği proje klasörleri (roots/list yanıtındaki file:// URI'ler) arasından sunucunun çalışacağı
    klasör. Başlatıldığı klasör bunlardan birinin içindeyse değişmez (None). Değilse (ör. VS Code'un Local kipi
    sunucuyu ev klasöründe başlatır) var olan ilk kök seçilir. Yalnız yerel, mutlak, var olan klasörler sayılır."""
    adaylar = []
    for k in kokler if isinstance(kokler, list) else []:
        uri = k.get("uri") if isinstance(k, dict) else None
        if not isinstance(uri, str):
            continue
        u = urllib.parse.urlparse(uri)
        if u.scheme != "file" or u.netloc not in ("", "localhost"):
            continue
        yol = pathlib.Path(urllib.parse.unquote(u.path))
        if yol.is_absolute() and yol.is_dir():
            adaylar.append(yol.resolve())
    if not adaylar or any(kok == a or a in kok.parents for a in adaylar):
        return None
    return adaylar[0]


def tarayici_yasak_mi() -> bool:
    return os.environ.get(TARAYICI_YOK_ORTAMI, "").strip().lower() in ("1", "true", "yes", "evet", "e")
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


def _tarayici_ac(adres: str) -> bool:
    import webbrowser
    try:
        return bool(webbrowser.open(adres))
    except Exception:                                       # tarayıcı yok / açılamadı
        return False


def _kisalt(s: str | None, n: int = MAX_METIN) -> str | None:
    if s is None or len(s) <= n:
        return s
    return s[:n] + _(f"\n… ({len(s) - n} karakter kesildi; dosyanın tamamı çalışma klasöründe)",
                     f"\n… ({len(s) - n} characters cut; the full file is in the work folder)")


def madde_kimligi(m: dict) -> str:
    """Karar maddesinin her yerde aynı görünen kimliği: plan maddesi "P-01 · I-003", soru maddesi "I-081"."""
    return " · ".join(str(m[k]) for k in ("id", "ledger_id") if m.get(k)) or "?"


class Sunucu:
    """Panelin MCP sunucusu. Kardeş ürünler (TheAIWorkers) aynı iletimi, soru penceresini ve pencere gösterilemeyince
    izlenen yolu bu sınıftan türeterek kullanır: ONEK, AD, araclar(), yonergeler(), komut_adi(), iz_yolu() ve
    _karar_sayfasi() alt sınıfta değiştirilir. Yalnız ONEK ile başlayan araçlar çağrılabilir."""
    ONEK = "panel_"
    AD = "theaipanel"

    def __init__(self, cfg: dict, giris, cikis, kok: pathlib.Path):
        from .hizmet.isler import IsYoneticisi
        self.cfg = cfg
        self.giris, self.cikis = giris, cikis
        self.kok = kok.resolve()
        self.isler = IsYoneticisi()
        self.elicitation = False
        self.istemci_adi = ""                               # initialize'daki clientInfo.name
        self.kok_destegi = False                            # istemci roots/list'i yanıtlar mı?
        self._kok_bakildi = False
        self._kok_kilidi = threading.Lock()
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
        self._izlenim_bekleyen: set[str] = set()      # bu oturumda bitirilen, ilk izlenim satırı gösterilmemiş çalışmalar
        self._kararlar: dict[str, tuple[int, str]] = {}     # çalışma → (tur, kullanıcının kaydettiği decisions.yaml özeti)
        self._kapandi = False
        self._ui = None                                     # pencere açılamayınca başlatılan web arayüzü
        self._ui_kilidi = threading.Lock()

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
                raise Onaysiz(_("kullanıcı yanıt vermedi (süre doldu)", "the user did not answer (timed out)"))
        finally:
            self._bekleyen.pop(kimlik, None)
            if cagri is not None:
                self._cagri_sorulari.get(cagri, set()).discard(kimlik)
        yanit = kutu[0]
        if "error" in yanit:
            raise Onaysiz(_(f"istemci soruyu gösteremedi: {yanit['error'].get('message')}",
                            f"the client could not show the question: {yanit['error'].get('message')}"))
        return yanit.get("result") or {}

    def tarayici_yedegi(self) -> bool:
        """Pencere gösterilemeyince tarayıcıda sayfa açılabilir mi? Kod düzenleyicisinde (VS Code) ve
        THEAIPANEL_TARAYICI_YOK=1 ile hayır: adım durur, kullanıcı isterse kendi terminalinden yapar."""
        return not (tarayici_yasak_mi() or duzenleyici_istemcisi_mi(self.istemci_adi))

    def _yedeksiz_mesaj(self) -> str:
        return _(
            f"Bu adım durdu; hiçbir şey gönderilmedi ya da değiştirilmedi. İstemci bu adım için soru penceresi "
            f"göstermedi ve düzenleyici kipinde tarayıcı açılmaz. Kullanıcıya bunu söyleyin; kendiniz yeniden "
            f"denemeyin, web arayüzünü ya da tarayıcıyı açmayın, komutu kendiniz çalıştırmayın. Kullanıcı isterse bu "
            f"adımı kendi terminalinde `{self.komut_adi()} ui` ya da ilgili `{self.AD}` komutuyla yapabilir.",
            f"This step stopped; nothing was sent or changed. The client did not show a question dialog for this "
            f"step, and in editor mode no browser is opened. Tell the user so; do not retry on your own, do not "
            f"start the web interface or open a browser, and do not run the command yourself. If the user wants, "
            f"they can take this step in their own terminal with `{self.komut_adi()} ui` or the matching "
            f"`{self.AD}` command.")

    def sor(self, mesaj: str, alanlar: dict, zorunlu: list[str] | None = None) -> dict:
        """Kullanıcıya istemci üzerinden sorar; kabul edilen form içeriğini döndürür, aksi hâlde Onaysiz."""
        if not self.elicitation:
            if not self.tarayici_yedegi():
                self.iz("pencere_yok", tarayici=False)
                raise Onaysiz(self._yedeksiz_mesaj())
            raise Onaysiz(_(
                "Bu istemci kullanıcıya doğrudan soru soramıyor (MCP elicitation yok). Bu adımı kullanıcı kendisi "
                "yapmalı. ",
                "This client cannot ask the user directly (no MCP elicitation). The user has to do this step. ")
                + self._karar_sayfasi())
        if duzenleyici_istemcisi_mi(self.istemci_adi):
            mesaj = duz_metin(mesaj)
        if len(mesaj) > MAX_SORU:
            raise ValueError(_("soru çok uzun; kullanıcıya kesilmiş metin gösterilmez. Maddeleri kısaltın ya da "
                               "kullanıcı `theaipanel ui` üzerinden karar versin.",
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
            # Antigravity masaüstü pencereyi göstermeden "cancel" döndürür; anında gelen ret ya da iptal aynı durumdur.
            if sonuc.get("action") in ("decline", "cancel") and gecen_ham < ANINDA:
                raise Onaysiz(_(
                    f"istemci soruyu {gecen} sn içinde geri çevirdi; pencere büyük olasılıkla hiç gösterilmedi (bu araç "
                    f"ya da kipi kullanıcıya soru gösteremiyor olabilir). Kullanıcıya bunu söyleyin; kendiniz yeniden "
                    f"denemeyin, web arayüzünü ya da tarayıcıyı açmayın. Kullanıcı isterse bu adımı kendi terminalinde "
                    f"`{self.komut_adi()} ui` ya da ilgili `{self.AD}` komutuyla yapabilir.",
                    f"the client turned the question down within {gecen} s; the dialog was most likely never shown "
                    f"(this tool or mode may be unable to show questions). Tell the user so; do not retry on your own and "
                    f"do not start the web interface or open a browser. If the user wants, they can take this step in "
                    f"their own terminal with `{self.komut_adi()} ui` or the matching `{self.AD}` command."))
            raise Onaysiz(_("kullanıcı onaylamadı", "the user did not confirm"))
        return sonuc.get("content") or {}

    def _karar_sayfasi(self) -> str:
        """Pencere gösterilemedi: web arayüzünü bu süreçte başlatır, çalışmanın sayfasını kullanıcının tarayıcısında açar.

        Arayüz, sunucunun iş yöneticisini paylaşır: oradan başlatılan iş, istemci kapansa da bitip sonucunu yazar.
        Oturum anahtarı yalnızca tarayıcıya gider; ajana anahtarsız adres verilir."""
        ad = getattr(self._yerel, "is_adi", None)
        try:
            with self._ui_kilidi:
                if self._ui is None:
                    from .ui.sunucu import kur
                    sunucu, uyg = kur(self.cfg)
                    uyg.isler = self.isler
                    threading.Thread(target=sunucu.serve_forever, name="theaipanel-ui", daemon=True).start()
                    self._ui = uyg
                uyg = self._ui
            hedef = f"/calisma/{urllib.parse.quote(ad, safe='')}" if ad else "/"
            acildi = _tarayici_ac(f"http://127.0.0.1:{uyg.port}/#t={uyg.belirtec}&git={urllib.parse.quote(hedef, safe='')}")
        except OSError:
            acildi, uyg = False, None
        self.iz("karar_sayfasi", acildi=acildi)
        if not acildi:
            return _(f"Kullanıcı `{_komut()} ui` komutunu kendi terminalinde çalıştırıp kararı tarayıcıda versin "
                     f"(ya da komut satırında ilgili `theaipanel` komutunu kullansın). Komutu kendiniz çalıştırmayın.",
                     f"Ask the user to run `{_komut()} ui` in their own terminal and decide in the browser (or use the "
                     f"matching `theaipanel` command). Do not run the command yourself.")
        sayfa = _(f"'{ad}' çalışmasının sayfası", f"the page of work '{ad}'") if ad else _("çalışmalar sayfası", "the works page")
        return _(f"Panel, {sayfa} kullanıcının tarayıcısında açtı (http://127.0.0.1:{uyg.port}/, yalnızca bu "
                 f"bilgisayardan). Kullanıcıya bunu söyleyin: bu adımı orada düğmelerle kendisi yapacak. Sayfa bu "
                 f"oturum açık kaldıkça çalışır; kapattıysa adımı yeniden isteyebilir ya da `{_komut()} ui` çalıştırabilir. "
                 f"Sonra durumu panel_work ile okuyabilirsiniz.",
                 f"The panel opened {sayfa} in the user's browser (http://127.0.0.1:{uyg.port}/, this computer "
                 f"only). Tell the user: they take this step there with the buttons. The page works while this session "
                 f"is open; if they closed it, they can ask for the step again or run `{_komut()} ui`. Afterwards you "
                 f"can read the state with panel_work.")

    def _iptal_et(self, kimlik: str) -> None:
        bekleyen = self._bekleyen.get(kimlik)
        if bekleyen and not bekleyen[0].is_set():
            bekleyen[1].append({"jsonrpc": "2.0", "id": kimlik, "result": {"action": "cancel"}})
            bekleyen[0].set()

    @contextlib.contextmanager
    def kapi(self, ad: str):
        """Bir çalışma için aynı anda tek kapı işlemi (iki form birbirinin kararını ezmez). VS Code her sohbet için
        ayrı süreç açar: süreç içi kilide ek olarak çalışma klasöründeki `.kapi` dosyası işletim sistemi kilidiyle
        tutulur, böylece iki sohbet aynı çalışma için aynı anda soru açamaz (süreç ölünce kilit kendiliğinden düşer)."""
        from .kilit import Kilitli, calisma_kilidi
        with self._kapi_genel:
            kilit = self._kapi_kilitleri.setdefault(str(ad), threading.Lock())
        acik = Onaysiz(_("bu çalışma için kullanıcıya zaten bir soru açık (bu ya da başka bir sohbette); önce onu "
                         "yanıtlayın",
                         "a question for this work is already open for the user (in this or another chat); answer "
                         "it first"))
        if not kilit.acquire(blocking=False):
            raise acik
        try:
            klasor = self.kapi_klasoru(ad)
            if klasor is None:
                yield
                return
            try:
                dosya_kilidi = calisma_kilidi(klasor, KAPI_DOSYASI, olustur=False)
                dosya_kilidi.__enter__()
            except Kilitli:
                raise acik from None
            try:
                yield
            finally:
                dosya_kilidi.__exit__(None, None, None)
        finally:
            kilit.release()

    def kapi_klasoru(self, ad) -> pathlib.Path | None:
        """Kapı dosyasının durduğu çalışma klasörü; yoksa ya da ad geçersizse None (yalnız süreç içi kilit)."""
        from .hizmet import calismalar as hz
        try:
            d = hz.calisma_yolu(ad)
        except (ValueError, TypeError, hz.HizmetHatasi):
            return None
        return d if d.is_dir() and not d.is_symlink() else None

    def iz(self, olay: str, **alan) -> None:
        """Tanı günlüğü: works_dir/.mcp-gunluk.log (istemci, yetenekler, soruların sonucu). Metin ve anahtar yazılmaz."""
        try:
            yol = self.iz_yolu()
            if yol is None or yol.is_symlink() or not yol.parent.is_dir():
                return
            if yol.exists() and yol.stat().st_size > MAX_GUNLUK:
                os.replace(yol, yol.with_name(GUNLUK_ADI + ".1"))
            kayit = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": os.getpid(), "olay": olay, **alan}
            fd = os.open(yol, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        except OSError:
            pass

    # --- alt sınıfın değiştirdikleri ----------------------------------------------------------
    def komut_adi(self) -> str:
        return _komut()

    def iz_yolu(self) -> pathlib.Path | None:
        from . import round as rnd
        return pathlib.Path(rnd.runs_dir()) / GUNLUK_ADI

    def araclar(self) -> list[dict]:
        return ARACLAR

    def sunucu_bilgisi(self) -> dict:
        return {"name": "theaipanel", "version": __version__}

    def yonergeler(self) -> str:
        return _(
            "The AI Panel: metni yalıtılmış hakem modellerine inceletir. Kararlar kullanıcınındır: "
            "kullanıcının yerine karar verme; araçlar kullanıcıya kendileri sorar. Kullanıcıya bir karar maddesinden "
            "söz ederken onu web sayfasındaki gibi yazın: plan maddesi 'P-01 · I-003' (plan no · kayıt no), "
            "kararı kullanıcıya bırakılan madde 'I-081'; ardından maddenin başlığı.",
            "The AI Panel reviews a text with isolated reviewer models. Gate decisions belong to the "
            "user: never decide for them; the tools ask the user themselves. When you mention a gate "
            "item to the user, cite it exactly as the web page shows it: plan items as 'P-01 · I-003' "
            "(plan id · record id), items awaiting the user's decision as 'I-081', followed by the "
            "item's title.")

    def onayla(self, mesaj: str, etiket: str) -> None:
        """Tek seçimlik onay: "Vazgeç" ya da eylemin adı (ör. "Gönder ve başlat"). Evet/Hayır kutusu kullanılmaz:
        VS Code tek soruluk formu seçime tıklanır tıklanmaz gönderir; düğmede ne yapılacağı yazmalı. Yalnızca
        gösterilen eylem adının aynısı onay sayılır (boş, eksik ya da başka bir yanıt onay değildir)."""
        vazgec = kisi("Vazgeç", "Cancel")
        alan = {"type": "string", "title": kisi("Seçiminiz", "Your choice"), "enum": [vazgec, etiket],
                "description": kisi(f"Onaylamak için \"{etiket}\" seçin; tıklayınca hemen uygulanır.",
                                    f"Choose \"{etiket}\" to confirm; it takes effect as soon as you click.")}
        icerik = self.sor(mesaj, {"onay": alan}, ["onay"])
        if icerik.get("onay") != etiket:
            raise Onaysiz(_("kullanıcı onaylamadı", "the user did not confirm"))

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
                if ileti.get("method") == "notifications/roots/list_changed":
                    self._kok_bakildi = False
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
                print(_(f"{self.AD} mcp: süren işler bitince kapanacak: {', '.join(self.isler.suren())}",
                        f"{self.AD} mcp: exits after the running jobs finish: {', '.join(self.isler.suren())}"),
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
                bilgi = p.get("clientInfo")
                self.istemci_adi = str(bilgi.get("name") or "")[:80] if isinstance(bilgi, dict) else ""
                self.kok_destegi = isinstance((p.get("capabilities") or {}).get("roots"), dict)
                from .ortam import SON_EKLENEN
                self.iz("baglanti", istemci=_istemci_ozeti(p.get("clientInfo")),
                        yetenekler=sorted(str(k)[:40] for k in (p.get("capabilities") or {}))[:20]
                        if isinstance(p.get("capabilities"), dict) else [],
                        elicitation=sorted(str(k)[:20] for k in el)[:10] if isinstance(el, dict) else bool(el),
                        protokol=str(istenen)[:20], kabuktan=list(SON_EKLENEN),
                        tarayici_yedegi=self.tarayici_yedegi())
                if os.environ.get("THEAIPANEL_MCP_IZ"):
                    print(f"theaipanel mcp: istemci {p.get('clientInfo')} yetenekler {p.get('capabilities')}",
                          file=sys.stderr, flush=True)
                sonuc = {"protocolVersion": istenen if istenen in PROTOKOLLER else PROTOKOLLER[0],
                         "capabilities": {"tools": {}},
                         "serverInfo": self.sunucu_bilgisi(),
                         "instructions": self.yonergeler()}
            elif yontem == "ping":
                sonuc = {}
            elif yontem == "tools/list":
                sonuc = {"tools": self.araclar()}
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
        islev = getattr(self, f"_a_{ad}", None) if isinstance(ad, str) and ad.startswith(self.ONEK) else None
        if islev is None:
            return {"content": [{"type": "text", "text": f"unknown tool: {ad}"}], "isError": True}
        self.koku_esitle()
        with dil.ajan_icin():                   # ajana dönen yanıtlar İngilizce; pencereler kisi() ile Türkçe
            return self._arac_calistir(islev, a)

    def koku_esitle(self) -> None:
        """Sunucu proje klasörünün dışında başlatıldıysa (VS Code'un Local kipi ev klasörünü verir) klasörü
        istemciden sorar (MCP roots). Yanıt gelmezse ya da kök yoksa başlatıldığı klasörde kalır."""
        if not self.kok_destegi or self._kok_bakildi:
            return
        with self._kok_kilidi:
            if self._kok_bakildi:
                return
            self._kok_bakildi = True                    # yanıtsız istemci her çağrıda bekletmesin
            try:
                kokler = self.istek("roots/list", {}, sure=KOK_SURESI).get("roots")
            except Onaysiz as e:
                self.iz("kok_yok", neden=str(e)[:120])
                return
            yeni = kok_secimi(self.kok, kokler)
            if yeni is not None:
                self.iz("kok", eski=str(self.kok), yeni=str(yeni))
                self.kok = yeni

    def _arac_calistir(self, islev, a: dict) -> dict:
        from .hizmet.hatalar import HizmetHatasi
        is_adi = a.get("work") if isinstance(a, dict) else None
        self._yerel.is_adi = is_adi if isinstance(is_adi, str) and 0 < len(is_adi) <= 200 else None
        try:
            return {"content": [{"type": "text", "text": _metin(islev(a))}]}
        except Onaysiz as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}
        except HizmetHatasi as e:
            return {"content": [{"type": "text", "text": _metin(e.sozluk())}], "isError": True}
        except (ValueError, OSError) as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}

    def _saglayicilar(self, meta: dict | None = None, run_dir=None) -> list[dict]:
        """Metnin gideceği yerler. Çalışma verilirse o çalışmanın kendi ayarlarından (ayarlar.yaml) okunur:
        onay penceresi genel ayarı değil, metni gerçekten alacak rolleri göstermeli."""
        from .hizmet import calismalar as hz
        cfg = hz.calisma_cfg(self.cfg, run_dir) if run_dir is not None else self.cfg
        return hz.saglayicilar(cfg, meta)

    def _kisi_mesaji(self, ad: str) -> str:
        """Çalışmanın durum iletisi, kullanıcıya gösterilecek pencere için (Türkçe)."""
        from .hizmet import calismalar as hz
        with dil.kisi_icin():
            return hz.calisma(ad, self.isler).get("mesaj") or ""

    def _veri_metni(self, meta: dict | None = None, kisiye: bool = False, run_dir=None) -> str:
        if kisiye:
            with dil.kisi_icin():
                return self._veri_metni(meta, run_dir=run_dir)
        # Rol bazında: "codex-1 hakemi, editör ve düzeltici: Metin OpenAI'a gönderilir. ollama-1 hakemi: …"
        gruplar: dict[str, list[str]] = {}
        for s in self._saglayicilar(meta, run_dir):
            gruplar.setdefault(s["veri"], []).append(s["rol"])
        satirlar = []
        for veri, roller in gruplar.items():
            ve = _(" ve ", " and ")
            adlar = roller[0] if len(roller) == 1 else ", ".join(roller[:-1]) + ve + roller[-1]
            satirlar.append(f"{adlar}: {veri}")
        return " ".join(satirlar) or _("Rol tanımlı değil.", "No roles defined.")

    def _a_panel_status(self, a: dict) -> dict:
        from .hizmet import calismalar as hz
        return {**hz.durum_bilgisi(self.cfg), "saglayicilar": self._saglayicilar(),
                "kullaniciya_sorabilir": self.elicitation,
                "tarayici_yedegi": self.tarayici_yedegi(),
                "komut": _komut(),
                "calismalar": hz.calismalar(self.isler)["calismalar"][:30],
                "olcutler": hz.olcutler()["olcutler"]}

    def _a_panel_brief_template(self, a: dict) -> dict:
        from .hizmet import calismalar as hz
        return hz.brief_sablonu()

    def _taslak(self, yol: str) -> tuple[str, str]:
        if not isinstance(yol, str) or not yol.strip():
            raise ValueError(_("draft_path gerekli", "draft_path is required"))
        p = (self.kok / yol).resolve()
        if p != self.kok and self.kok not in p.parents:
            raise ValueError(_(f"taslak çalışma klasörünün ({self.kok}) dışında; okunmaz",
                               f"the draft is outside the working folder ({self.kok}); it is not read"))
        uzanti = p.suffix.lstrip(".").lower()
        if uzanti not in ("md", "txt", "tex", "docx"):
            raise ValueError(_("taslak .md, .txt, .tex ya da .docx olmalı", "the draft must be .md, .txt, .tex or .docx"))
        eksik = ValueError(_("taslak dosyası yok ya da çok büyük", "the draft file is missing or too large"))
        try:
            veri = self._icerden_oku(p.relative_to(self.kok).parts)
        except OSError:
            raise eksik from None
        if uzanti == "docx":           # Word belgesi Markdown'a çevrilir; çalışma metin.md ile açılır
            from . import word
            if len(veri) > 12 * 1024 * 1024:
                raise eksik
            metin = word.docx_metni(veri).metin        # DocxHatasi bir ValueError'dır: iletisi kullanıcıya gider
            if not metin.strip() or len(metin.encode("utf-8")) > MAX_TASLAK:
                raise eksik
            return metin, "md"
        if len(veri) > MAX_TASLAK:
            raise eksik
        return veri.decode("utf-8"), uzanti

    def _icerden_oku(self, parcalar: tuple[str, ...]) -> bytes:
        """Kökten başlayıp her klasörü sembolik bağlantı izlemeden açarak okur: yol çözümlendikten sonra bir klasör
        bağlantıyla değiştirilse de proje dışı okunmaz. dir_fd olmayan sistemde (Windows) çözümlenmiş yol ile açılan
        dosyanın aynı olduğu denetlenir."""
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        if not parcalar:
            raise OSError("boş yol")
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
                raise OSError("düzenli dosya değil")
            return f.read(MAX_TASLAK + 1)

    def _icerik_onayli(self, govde: dict, ne: str, islem):
        """islem(govde). Sunucu içerik için onay isterse (görünmez karakterler, veri koruma) kullanıcıya sorulur ve
        işlem onayla yeniden yapılır. Her soru en çok bir kez sorulur; görünmez karakter onayı uyarılan içeriğin
        izidir: içerik bu arada değişirse işlem durur."""
        from .hizmet.hatalar import HizmetHatasi
        while True:
            try:
                return islem(govde)
            except HizmetHatasi as e:
                hata = e
            ek = self._icerik_onayi(hata, govde, ne)
            if ek is None:
                raise hata
            govde = {**govde, **ek}

    def _icerik_onayi(self, e, govde: dict, ne: str) -> dict | None:
        """İçerik sorusuysa kullanıcıya sorar ve isteğe eklenecek onayı döndürür; başka bir hataysa None."""
        kod = e.ek.get("kod")
        if kod == "gorunmez_karakter_onay" and not govde.get("gorunmez_onay"):
            from . import gorunmez
            from .hizmet.calismalar import belge_adlari
            with dil.kisi_icin():
                metin = "\n".join([gorunmez.baslik(), *gorunmez.satirlar(e.ek["gorunmez"], belge_adlari()),
                                   gorunmez.aciklama()])
            self.onayla(f"{metin}\n" + kisi("Metin bu karakterlerle birlikte, olduğu gibi gönderilsin mi?",
                                            "Send the text as it is, with these characters?"), kisi("Gönder", "Send"))
            return {"gorunmez_onay": e.ek["gorunmez_izi"]}
        if kod == "veri_koruma_onay" and not govde.get("onay"):
            self._koruma_onayi(e, ne)
            return {"onay": True}
        return None

    def _koruma_onayi(self, e, ne: str) -> None:
        satirlar = "; ".join(f"{k}: {', '.join(str(n) for n in v[:20])}" for k, v in (e.ek.get("satirlar") or {}).items())
        self.onayla(kisi(f"Veri koruma: {ne} içinde korunan desenler var (satırlar: {satirlar}). Yine de gönderilsin mi?",
                      f"Data guard: protected patterns found in {ne} (lines: {satirlar}). Send anyway?"),
                    kisi("Gönder", "Send"))

    def _a_panel_new_work(self, a: dict) -> dict:
        from .hizmet import calismalar as hz
        metin, uzanti = self._taslak(a.get("draft_path"))
        govde = {"ad": a.get("name"), "metin": metin, "brief": a.get("brief") or "", "uzanti": uzanti}
        _k, sonuc = self._icerik_onayli(govde, kisi("taslak ya da görev tanımı", "the draft or brief"),
                                        lambda g: hz.yeni_calisma(g, self.cfg, self.isler))
        sonuc["klasor"] = str(hz.calisma_yolu(sonuc["ad"]))
        return sonuc

    def _a_panel_report(self, a: dict) -> dict:
        from .hizmet import calismalar as hz
        if a.get("all"):
            b = hz.performans_hepsi()
        elif a.get("work"):
            b = hz.performans(a.get("work"))
        else:
            raise ValueError(_("work ya da all gerekli", "give work, or all=true"))
        return {"rapor": b["rapor"], "markdown": b["markdown"],
                "not": _("Görseli (PNG) kullanıcı web arayüzündeki Kim ne yaptı bölümünden indirir.",
                         "The user can download the image (PNG) from the Who did what section of the web interface "
                         "(theaipanel ui), or write an SVG with: theaipanel report <work> --svg file.svg")}

    def _a_panel_work(self, a: dict) -> dict:
        from .hizmet import calismalar as hz
        b = hz.calisma(a.get("work"), self.isler)
        i = b.get("is")
        # Bitirme arka planda yapılır: ilk izlenim satırı, bu oturumda bitirilen çalışmanın bittiği ilk yanıtta bir kez.
        izlenim = {}
        if b["durum"] == "bitti" and b["ad"] in self._izlenim_bekleyen:
            self._izlenim_bekleyen.discard(b["ad"])
            izlenim = {"ilk_izlenim": ilk_izlenim.satir()}
        return {**izlenim, "ad": b["ad"], "durum": b["durum"], "tur": b["tur"], "max_tur": b.get("max_tur"),
                "mesaj": b.get("mesaj"), "klasor": str(hz.calisma_yolu(b["ad"])),
                "is": ({"tur": i["tur"], "durum": i["durum"], "son_satirlar": i["satirlar"][-MAX_SATIR:]} if i else None),
                "kararlar": b.get("kararlar"), "editor_md": _kisalt(b.get("editor_md")),
                "son_kabul_md": _kisalt(b.get("son_kabul_md")),
                "son_metin_var": b.get("son_metin") is not None}

    def _a_panel_start_review(self, a: dict) -> dict:
        from .hizmet import calismalar as hz
        ad, olcut = a.get("work"), a.get("rubric")
        run_dir = hz.calisma_yolu(ad)
        if olcut not in rubric_names():
            raise ValueError(_("geçersiz ölçüt", "invalid rubric"))
        cfg = {**self.cfg, "gate": "manual", "_kapi_elle": True}   # MCP'den başlayan çalışmada kapı hep elle
        with self.kapi(ad):
            taslak, metin, brief, imza = hz._ozet(run_dir, olcut)  # onay bu içeriğe bağlı (ölçüt dahil)
            calisma_cfg = hz.calisma_cfg(cfg, run_dir)
            iz = hz.gonderim_izi(calisma_cfg)    # ve bu alıcılara, karar moduna ve tur sınırına
            with dil.kisi_icin():
                kosul = hz.gonderim_kosullari(calisma_cfg)
                if uyari := hz.doldurulmamis_brief_notu(brief):
                    kosul = f"{uyari}\n{kosul}"
            self.onayla(kisi(f"'{ad}' çalışması '{olcut}' ölçütüyle incelemeye gönderilecek.\n"
                          f"Metin: {taslak.name}, {len(metin.split())} sözcük; görev tanımı {len(brief.split())} sözcük "
                          f"(özet {imza[:12]}).\n{kosul}\n{self._veri_metni(kisiye=True, run_dir=run_dir)}\nMetin, görev tanımı ve ölçüt bu sağlayıcılara gider; "
                          f"bir tur kullanım hakkı harcar. Başlatılsın mı?",
                          f"The work '{ad}' will be reviewed with the rubric '{olcut}'.\n"
                          f"Text: {taslak.name}, {len(metin.split())} words; brief {len(brief.split())} words "
                          f"(digest {imza[:12]}).\n{kosul}\n{self._veri_metni(run_dir=run_dir)}\nThe text, brief and rubric go to these "
                          f"providers; a round uses quota. Start?"),
                        kisi("Gönder ve başlat", "Send and start"))
            # Onay, pencerede gösterilen alıcı listesine bağlıdır: soru açıkken hakem eklenir ya da çıkarılırsa
            # güncel listeyle yeniden sorulur; liste iş kilidi altında bir kez daha karşılaştırılır.
            govde = {"olcut": olcut, "imza": imza, "gonderim_onayi": iz}
            for _deneme in range(5):
                try:
                    return hz.baslat(ad, govde, cfg, self.isler)
                except hz.HizmetHatasi as e:
                    kod = e.ek.get("kod")
                    ek = self._icerik_onayi(e, govde, kisi("metin, görev tanımı ya da ölçüt", "the text, brief or rubric"))
                    if ek is not None:
                        govde = {**govde, **ek}
                    elif kod == "gonderim_onayi":
                        with dil.kisi_icin():
                            kosul = hz.gonderim_kosullari(hz.calisma_cfg(cfg, run_dir))
                        self.onayla(kisi(f"Onayladığınız gönderimden sonra roller, karar modu ya da tur sınırı değişti."
                                         f"\n{kosul}\nMetin, görev tanımı ve ölçüt artık şu rollere gönderilecek:\n"
                                         f"{self._veri_metni(kisiye=True, run_dir=run_dir)}\nBaşlatılsın mı?",
                                         f"The roles, the gate mode or the round limit changed after you confirmed."
                                         f"\n{kosul}\nThe text, brief and rubric will now be sent to:\n"
                                         f"{self._veri_metni(run_dir=run_dir)}\nStart?"),
                                    kisi("Gönder ve başlat", "Send and start"))
                        govde = {**govde, "gonderim_onayi": e.ek.get("alicilar_izi")}
                    else:
                        raise
            raise ValueError(_("roller sürekli değişiyor; başlatılmadı", "the roles keep changing; not started"))

    @staticmethod
    def _madde_metni(ek: dict) -> str:
        """Kaydedilecek alanların tamamı (kesilmeden): kullanıcı neyi onayladığını görür."""
        adlar = {"action": kisi("eylem"), "severity": kisi("önem"), "note": kisi("not"),
                 "author_input": kisi("yazar bilgisi"), "location": kisi("yer"),
                 "title": kisi("başlık"), "duplicate_of": kisi("kopyası olduğu kayıt")}
        return "".join(f"\n    {adlar[k]}: {v}" for k, v in ek.items() if k in adlar and v not in (None, ""))

    def _a_panel_decide(self, a: dict) -> dict:
        """Ajanın önerisi kullanıcıya form olarak gösterilir; kaydedilen, kullanıcının formda seçtiğidir. Kaydedilecek
        her alan (eylem, önem, not, yazar bilgisi, yer, kendi maddeleri) soruda kesilmeden görünür."""
        from .hizmet import calismalar as hz
        ad = a.get("work")
        with self.kapi(ad):
            b = hz.calisma(ad, self.isler)
            kararlar = b.get("kararlar")
            if not isinstance(kararlar, dict):
                raise ValueError(_("bu çalışmada karar bekleyen bir karar adımı yok", "this work has no open decision gate"))
            # Form bu içerikten kurulur; özet de aynı okumadan (kararlar["sha256"]). Dosyayı ikinci kez okuyup özet
            # almak, arada web'den yapılan bir kaydı eski formla ezdirebilirdi.
            gosterilen = kararlar.get("sha256") or ""
            if not gosterilen:
                raise ValueError(_("karar dosyası okunamadı", "the decisions file could not be read"))
            oneri_plan = {str(m.get("id")): m for m in a.get("plan") or [] if isinstance(m, dict)}
            oneri_ask = {str(m.get("ledger_id")): m for m in a.get("ask") or [] if isinstance(m, dict)}
            kendi = [m for m in a.get("user_items") or [] if isinstance(m, dict) and str(m.get("action") or "").strip()]
            alanlar, harita, satirlar = {}, {}, []
            bulan = kararlar.get("bulan_hakemler") or {}
            for tur, liste, anahtar, oneri in (("plan", kararlar.get("plan") or [], "id", oneri_plan),
                                               ("ask", kararlar.get("ask") or [], "ledger_id", oneri_ask)):
                for m in liste:
                    kim = str(m.get(anahtar))
                    etiket = madde_kimligi(m)              # web sayfasındaki kartla aynı: "P-01 · I-003" ya da "I-081"
                    o = oneri.get(kim, {})
                    varsayilan = o.get("decision") if o.get("decision") in ("kabul", "ret") else m.get("decision")
                    ek = {x: str(o[x]) for x in ("action", "severity", "note", "author_input", "location")
                          if o.get(x) not in (None, "")}
                    # Dosyada zaten duran alanlar da gösterilir (kaydedilen = gösterilen).
                    gorunen = {x: m.get(x) for x in ("action", "severity", "note", "author_input", "location",
                                                     "duplicate_of")}
                    gorunen.update(ek)
                    k = f"k{len(alanlar)}"
                    secenek, adlar = ["kabul", "ret"], [kisi("kabul"), kisi("ret")]
                    if m.get("duplicate_of"):                # kopya: karar hedef kaydın kararını izler
                        secenek.append("kopya")
                        adlar.append(kisi(f"{m['duplicate_of']} kararını izle", f"follow the decision on {m['duplicate_of']}"))
                        varsayilan = "kopya" if o.get("decision") not in ("kabul", "ret") else varsayilan
                    alan = {"type": "string", "enum": secenek, "enumNames": adlar,
                            "title": f"{etiket} [{gorunen.get('severity')}] {m.get('title') or ''}"[:120]}
                    if varsayilan in secenek:
                        alan["default"] = varsayilan
                    alanlar[k] = alan
                    harita[k] = (tur, anahtar, kim, ek)
                    degisen = [x for x in ek if str(m.get(x) or "") != ek[x]]
                    n_bulan = (bulan.get("maddeler") or {}).get(m.get("ledger_id"))
                    toplam = bulan.get("toplam") or 0
                    satirlar.append(f"- {etiket} {m.get('title') or ''}"
                                    + (kisi(f" ({n_bulan}/{toplam} hakem buldu)", f" (found by {n_bulan} of {toplam} reviewers)")
                                       if n_bulan and toplam > 1 else "")
                                    + self._madde_metni(gorunen)
                                    + (kisi(f"\n    (ajanın değiştirdiği alanlar: {', '.join(degisen)})",
                                         f"\n    (fields changed by the agent: {', '.join(degisen)})") if degisen else ""))
            for j, m in enumerate(kendi):
                k = f"u{j}"
                ek = {x: str(m[x]) for x in ("action", "location", "title", "severity", "note") if m.get(x)}
                alanlar[k] = {"type": "boolean", "default": False,
                              "title": (kisi("Kendi maddem olarak ekle: ") + str(m.get("action")))[:120]}
                satirlar.append(f"- {kisi('kendi madde önerisi')} u{j}" + self._madde_metni(ek))
            onceki = [x for x in kararlar.get("user_items") or [] if isinstance(x, dict)]
            for m in onceki:                                 # daha önce kaydedilmiş kendi maddeleri: korunur, gösterilir
                satirlar.append(f"- {kisi('kayıtlı kendi maddeniz (korunur)')}"
                                + self._madde_metni({x: m.get(x) for x in ("action", "location", "title", "severity",
                                                                            "note")}))
            if not alanlar:                                  # karar verilecek madde yok: kullanıcı yine onaylar
                self.onayla(kisi(f"'{ad}' tur {kararlar['round']}: karar adımında karar verilecek madde yok."
                              + ("\n" + "\n".join(satirlar) if satirlar else "") + "\nBöyle kaydedilsin mi?",
                              f"'{ad}' round {kararlar['round']}: there is nothing to decide at this gate."
                              + ("\n" + "\n".join(satirlar) if satirlar else "") + "\nSave it as it is?"),
                            kisi("Kaydet", "Save"))
                if self._karar_ozeti(ad, kararlar["round"]) != gosterilen:
                    raise Onaysiz(_("kararlar soru açıkken değişti; kaydedilmedi",
                                    "the decisions changed while the question was open; not saved"))
                self._kararlar[ad] = (kararlar["round"], gosterilen)
                return {"kararlar": kararlar}
            icerik = self.sor(
                kisi(f"'{ad}' tur {kararlar['round']} karar adımı kararları. Her madde için kabul ya da ret seçin; ajanın önerisi "
                  f"ön seçili. Aşağıdaki alanlar olduğu gibi kaydedilir. Kendi madde önerileri yalnızca işaretlerseniz "
                  f"eklenir.\n" + "\n".join(satirlar),
                  f"Gate decisions for '{ad}', round {kararlar['round']}. Choose accept or reject for each item; the "
                  f"agent's proposal is preselected. The fields below are saved as shown. Proposed own items are added "
                  f"only if you tick them.\n" + "\n".join(satirlar)),
                alanlar, [k for k in alanlar if k.startswith("k")])
            govde = {"round": kararlar["round"], "plan": [], "ask": [], "beklenen_sha256": gosterilen}
            for k, (tur, anahtar, kim, ek) in harita.items():
                secim = icerik.get(k)
                if secim not in alanlar[k]["enum"]:
                    raise Onaysiz(_(f"{kim} için karar seçilmedi", f"no decision chosen for {kim}"))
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
                sonuc = self._icerik_onayli(govde, kisi("kararlar", "the decisions"),
                                            lambda g: hz.kararlari_kaydet(ad, g, self.cfg, self.isler))
            except hz.HizmetHatasi as e:
                if e.ek.get("kod") == "degisti":
                    raise ValueError(_("kararlar soru açıkken değişti; kaydedilmedi",
                                       "the decisions changed while the question was open; not saved")) from None
                raise
            # Özet, kayıt kilidi altında yazılan içerikten: sonradan araya giren değişiklik onaylanmış sayılmaz.
            self._kararlar[ad] = (kararlar["round"], sonuc.get("sha256") or "")
            return sonuc

    @staticmethod
    def _karar_ozeti(ad: str, tur: int) -> str:
        from .hizmet import calismalar as hz
        yol = hz.calisma_yolu(ad) / f"tur-{tur:02d}" / "decisions.yaml"
        return _ozet(yol.read_bytes()) if yol.is_file() and not yol.is_symlink() else ""

    def _kapi_durumu(self, ad: str) -> tuple[str, int | None, str]:
        from .hizmet import calismalar as hz
        from .hizmet import durum as drm
        run_dir = hz.calisma_yolu(ad)
        d = drm.durum(run_dir)
        n = drm.karar_turu(run_dir, d) if d in drm.KARAR_DURUMLARI else None
        return d, n, (self._karar_ozeti(ad, n) if n else "")

    def _uygulanmamis_karar(self, ad: str) -> bool:
        """Son turda karar dosyası var ve bu oturumda kullanıcının onayladığı dosya değil mi?"""
        from .loop import latest_round
        from .hizmet import calismalar as hz
        try:
            n = latest_round(hz.calisma_yolu(ad))
        except Exception:
            return False
        ozet = self._karar_ozeti(ad, n) if n else ""
        return bool(ozet) and self._kararlar.get(ad) != (n, ozet)

    def _a_panel_continue(self, a: dict) -> dict:
        from .round import load_run
        from .hizmet import calismalar as hz
        from .hizmet import durum as drm
        ad = a.get("work")
        run_dir = hz.calisma_yolu(ad)
        tekrar = a.get("retry_reviewers") is True
        with self.kapi(ad):
            b = hz.calisma(ad, self.isler)
            meta = load_run(run_dir) if (run_dir / "run.json").exists() else {}
            if meta.get("gate") == "auto":
                raise Onaysiz(_("bu çalışma otomatik karar adımıyla başlatılmış; buradan devam edilmez. Kullanıcı "
                                "`theaipanel ui` ya da komut satırından devam etsin.",
                                "this work was started with an automatic gate; it is not continued from here. The "
                                "user continues it in `theaipanel ui` or the terminal."))
            once = self._kapi_durumu(ad)
            iz = hz.islem_izi(run_dir, self.cfg)     # onay bu aşamaya, kararlara, alıcılara ve karar moduna bağlı
            d, n, ozet = once
            if oku_asama(meta)[0] in (Asama.KISALTMA, Asama.BITIS_KISALTMASI):
                d = "kisaltma"
            if d not in drm.KARAR_DURUMLARI and self._uygulanmamis_karar(ad):
                raise Onaysiz(_("son turun karar dosyası bu oturumda kullanıcıya sorulmadan kaydedilmiş (or. yarım kalan "
                                "tur). Kullanıcı `theaipanel ui` ya da komut satırından devam etsin.",
                                "the last round's decisions file was not confirmed by the user in this session (e.g. "
                                "a half-finished round). The user continues in `theaipanel ui` or the terminal."))
            if d == "kisaltma":
                raise Onaysiz(_("kısaltma kararları buradan verilmez; kullanıcı `theaipanel ui` ya da komut satırından "
                                "devam etsin.", "shortening decisions are not made from here; the user continues in "
                                "`theaipanel ui` or the terminal."))
            karar_metni = ""
            if d in drm.KARAR_DURUMLARI:                    # kapıda: yalnızca kullanıcının formda verdiği kararlar
                if not n or not ozet or self._kararlar.get(ad) != (n, ozet):
                    raise Onaysiz(_("bu karar adımında kullanıcı henüz karar vermedi (ya da kararlar sonradan değişti). Önce "
                                    "panel_decide ile kullanıcıya sorun ya da kullanıcı `theaipanel ui` üzerinden "
                                    "karar verip devam etsin.",
                                    "the user has not decided at this gate yet (or the decisions changed since). Ask "
                                    "the user with panel_decide first, or let the user decide and continue in "
                                    "`theaipanel ui`."))
                k = b.get("kararlar") or {}
                karar_metni = "\n" + "\n".join(
                    f"- {m.get('id') or m.get('ledger_id')}: {m.get('decision')}"
                    + (f" ({kisi('kopya')}: {m['duplicate_of']})" if m.get("duplicate_of") else "")
                    for m in [*(k.get("plan") or []), *(k.get("ask") or [])]) + (
                    kisi(f"\n- kendi maddeleriniz: {len(k.get('user_items') or [])}",
                      f"\n- your own items: {len(k.get('user_items') or [])}") if k.get("user_items") else "")
            self.onayla(kisi(f"'{ad}': {self._kisi_mesaji(ad)}{karar_metni}\nBu kararlar uygulanıp sonraki adım "
                          f"çalıştırılsın mı? {self._veri_metni(meta, kisiye=True, run_dir=run_dir)} Kullanım hakkı harcar."
                          + (" Başarısız hakemler yeniden çağrılır." if tekrar else ""),
                          f"'{ad}': {b.get('mesaj') or ''}{karar_metni}\nApply these decisions and run the next "
                          f"step? {self._veri_metni(meta, run_dir=run_dir)} Uses quota."
                          + (" Failed reviewers are called again." if tekrar else "")),
                        kisi("Devam et", "Continue"))
            degisti = _("çalışma ya da kararlar onaydan sonra değişti; devam edilmedi",
                        "the work or its decisions changed after confirmation; not continued")
            if self._kapi_durumu(ad) != once or hz.iz_farki(iz, hz.islem_izi(run_dir, self.cfg)):
                raise Onaysiz(degisti)
            # İş kilidi alındıktan sonra bir kez daha: araya giren arayüz ya da komut satırı değişikliği uygulanmaz.
            govde = {"retry_reviewers": tekrar, "beklenen_iz": iz}
            return self._icerik_onayli(govde, kisi("kararlar", "the decisions"),
                                       lambda g: hz.devam(ad, g, self.cfg, self.isler,
                                                          on_kosul=lambda: None if self._kapi_durumu(ad) == once
                                                          else degisti))

    def _a_panel_finish(self, a: dict) -> dict:
        from .holdout import current_final_draft
        from .round import sha256
        from .hizmet import calismalar as hz
        ad = a.get("work")
        run_dir = hz.calisma_yolu(ad)
        if not (run_dir / "run.json").exists():
            raise ValueError(_("çalışma henüz başlatılmadı", "the work has not started"))
        with self.kapi(ad):
            b = hz.calisma(ad, self.isler)
            taslak = current_final_draft(run_dir)
            ozet = sha256(taslak)
            iz = hz.islem_izi(run_dir, self.cfg)
            niyet = "son_kabul" if iz["durum"] == "son_kabul" else "acik_maddelerle"
            self.onayla(kisi(f"'{ad}': {self._kisi_mesaji(ad)}\nSon metin olarak kabul edilecek taslak: "
                          f"{taslak.relative_to(run_dir)} (özet {ozet[:12]}). Son kabul verilsin mi? (Açık madde varsa "
                          f"çalışma onlarla birlikte biter.)",
                          f"'{ad}': {b.get('mesaj') or ''}\nDraft to accept as the final text: "
                          f"{taslak.relative_to(run_dir)} (digest {ozet[:12]}). Give final acceptance? (If records "
                          f"are open, the work finishes with them.)"), kisi("Bitir", "Finish"))
            degisti = _("taslak onaydan sonra değişti; bitirilmedi", "the draft changed after confirmation; not finished")

            def ayni() -> bool:
                return current_final_draft(run_dir) == taslak and sha256(taslak) == ozet
            if not ayni() or hz.iz_farki(iz, hz.islem_izi(run_dir, self.cfg)):
                raise Onaysiz(degisti)
            sonuc = hz.bitir(ad, self.cfg, self.isler, on_kosul=lambda: None if ayni() else degisti,
                             govde={"niyet": niyet, "beklenen_iz": iz})
            self._izlenim_bekleyen.add(ad)
            return sonuc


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
    _arac("panel_report", "Who did what: for each role and model, findings raised, the items they fed and how the "
          "user decided them (accepted, rejected, dropped by the editor, open), findings only that reviewer raised, "
          "model time, calls and retries. One work, or every non-archived work with all=true. Uses no quota.",
          {**_IS, "all": {"type": "boolean", "description": "total of every non-archived work"}}, salt_okunur=True),
    _arac("panel_brief_template", "The brief template (purpose, reader, quality bar, failure criteria, delivery, "
          "length). Fill it only with what the user said.", salt_okunur=True),
    _arac("panel_new_work", "Create a work from a draft file inside the current project folder and a brief written "
          "from the user's answers. Does not start a review.",
          {"name": {"type": "string", "description": "short name, e.g. setup-guide"},
           "draft_path": {"type": "string", "description": "draft file (.md/.txt/.tex, or a Word .docx that is converted to Markdown), relative to the project"},
           "brief": {"type": "string", "description": "the filled brief (markdown)"}},
          ["name", "draft_path", "brief"]),
    _arac("panel_work", "State of a work: status, message, current job and its last log lines, the open gate items "
          "(kararlar) and the editor report. Poll this while a job runs. Once, after panel_finish has completed, it "
          "also returns ilk_izlenim: show that line to the user as plain text; never open the link yourself.",
          _IS, ["work"], salt_okunur=True),
    _arac("panel_start_review", "Start round 1 in the background (gate is always manual). The panel itself asks the "
          "user to confirm sending the text to the providers.",
          {**_IS, "rubric": {"type": "string", "description":
                                                   "rubric name from panel_status: general (default, any text), akademik (article, thesis "
                                                   "chapter), teknik-rehber (guide, README, how-to), robot-izi (post, blog, announcement: "
                                                   "does it read as if a robot wrote it?) or the user's own. Use another rubric than "
                                                   "general only if the user chose it"}}, ["work", "rubric"]),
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
    _arac("panel_finish", "Final acceptance. The panel asks the user to confirm. Finishing runs in the background: "
          "read the result with panel_work.", _IS, ["work"]),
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
