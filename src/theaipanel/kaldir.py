"""`theaipanel uninstall`: panelin bu bilgisayarda kurduklarını ve oluşturduklarını kaldırır. Panel yalnızca kendi
kurduğunu ya da oluşturduğunu kaldırır; başka programların ve kullanıcının dosyalarına dokunmaz.

- Seçeneksiz: `integrate` ile kurulanlar (beceri klasörü, MCP kaydı); araç araç numaralı listelenir ve hangilerinden
  kaldırılacağı sorulur (`--tools` ile sormadan seçilir).
- `--data`: yalnızca çalışmalar klasöründeki panel çalışmaları (ve panelin çöp kutusu `.cop`). Klasörün dışına
  çıkılmaz; klasördeki başka dosyalar yerinde kalır. Süren bir çalışma varsa hiçbiri kaldırılmaz.
- `--models`: yalnızca panelin indirdiği yerel modeller (`kurulum_kaydi`).
- `--self`: panelin kendisi: `integrate` kurulumu, ayarlar, önbellek ve en sonda (pipx ile kurulduysa) program.
  Çalışmalar kalır (onlar için `--data`).

Hiçbir şey kalıcı olarak silinmez: klasörler Çöp Sepeti'ne taşınır (macOS ~/.Trash, Linux freedesktop çöp kutusu),
değişen her yapılandırma dosyasının önce zaman damgalı bir yedeği alınır; yedekler bırakılır ve yerleri yazılır.
Modeller Ollama'nın kendi silme ucuyla silinir. Önce bulunanlar listelenir; her bölüm ayrı onay ister.
"""
from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
import shutil
import sys
import time
import urllib.parse
from typing import Callable

from . import config
from .dil import _
from .entegre import (ARAC_SIRASI, ESKI_ORTAK_ARACLAR, MARKA, PANEL, SUNUCU_ADI, TUM_ARACLAR, VSCODE, Urun,
                      eski_ortak_klasor, _baglanti_mi, _calistir, _toml_oku, _yaz_atomik, agy_ayar_dosyasi,
                      beceri_klasoru, bin_bul, claude_ayar_dosyasi, numarayla_sec, codex_ayar_dosyasi, ev, kimi_mcp_dosyasi, yedekle)


@dataclasses.dataclass
class Oge:
    aciklama: str                          # kullanıcıya gösterilen satır
    kaldir: Callable[[], str]              # yapar, sonucu anlatan satırı döndürür (hata: OSError/RuntimeError)
    araclar: tuple[str, ...] = ()          # öğenin ait olduğu araçlar (ortak beceri klasöründe birden çok)


# --- Çöp Sepeti ---------------------------------------------------------------------------------------------------

def _cop_klasoru() -> tuple[pathlib.Path, pathlib.Path | None]:
    """(dosyalar klasörü, bilgi klasörü). macOS'ta bilgi klasörü yoktur."""
    if sys.platform == "darwin":
        return ev() / ".Trash", None
    veri = pathlib.Path(os.environ.get("XDG_DATA_HOME") or ev() / ".local" / "share")
    return veri / "Trash" / "files", veri / "Trash" / "info"


def cope_tasi(yol: pathlib.Path) -> pathlib.Path:
    """yol'u Çöp Sepeti'ne taşır (adı çakışırsa zaman damgası ve sayı eklenir); yeni yeri döndürür."""
    dosyalar, bilgi = _cop_klasoru()
    dosyalar.mkdir(parents=True, exist_ok=True)
    damga = time.strftime("%Y%m%d-%H%M%S")
    for n in range(100):
        ad = f"{yol.name}-{damga}" + ("" if n == 0 else f"-{n}")
        hedef = dosyalar / ad
        if hedef.exists() or hedef.is_symlink():
            continue
        if bilgi is not None:
            bilgi.mkdir(parents=True, exist_ok=True)
            try:
                fd = os.open(bilgi / f"{ad}.trashinfo", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write("[Trash Info]\nPath=" + urllib.parse.quote(str(yol.resolve())) + "\nDeletionDate="
                        + time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
        shutil.move(str(yol), str(hedef))
        return hedef
    raise OSError(_(f"Çöp Sepeti'nde yer açılamadı: {yol}", f"could not find a free name in the Trash for {yol}"))


# --- integrate'in kurdukları ----------------------------------------------------------------------------------------

def _bizim_beceri_mi(klasor: pathlib.Path, ad: str = SUNUCU_ADI) -> bool:
    beceri = klasor / "SKILL.md"
    # Okunamayan klasör (izin) "bizim değil" sayılır: başka bir aracın klasörü yüzünden kaldırma çökmemeli.
    try:
        if klasor.is_symlink() or not beceri.is_file():
            return False
        bas = beceri.read_text(encoding="utf-8")[:400]
    except (OSError, UnicodeError):
        return False
    return re.search(rf"^name:\s*['\"]?{re.escape(ad)}['\"]?\s*$", bas, re.M) is not None


def _json_oku(yol: pathlib.Path) -> dict | None:
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return veri if isinstance(veri, dict) else None


def _json_kaydi_var(yol: pathlib.Path, ad: str = SUNUCU_ADI) -> bool:
    veri = _json_oku(yol)
    sunucular = (veri or {}).get("mcpServers")
    return isinstance(sunucular, dict) and ad in sunucular


def _codex_kaydi_var(yol: pathlib.Path, ad: str = SUNUCU_ADI) -> bool:
    try:
        metin = yol.read_text(encoding="utf-8")
    except OSError:
        return False
    try:
        ayr = _toml_oku(metin)
    except ValueError:
        ayr = None
    if ayr is not None:
        return ad in (ayr.get("mcp_servers") or {})
    return re.search(rf"^\s*\[mcp_servers\.{re.escape(ad)}\]", metin, re.M) is not None


def mcp_kaydi_var(arac: str, urun: Urun = PANEL) -> bool:
    """`integrate`'in yazdığı kullanıcı düzeyindeki MCP kaydı (eklentinin getirdiği sunucu sayılmaz)."""
    ad = urun.ad
    if arac == "claude":
        return _json_kaydi_var(claude_ayar_dosyasi(), ad)
    if arac == "codex":
        return _codex_kaydi_var(codex_ayar_dosyasi(), ad)
    if arac == "agy":
        return _json_kaydi_var(agy_ayar_dosyasi(), ad)
    if arac == VSCODE:
        from . import vscode
        return vscode.kayit_var(ad)
    return _json_kaydi_var(kimi_mcp_dosyasi(), ad)


def _mcp_kaldir(arac: str, bin_yolu: str | None, urun: Urun = PANEL) -> str:
    ad = urun.ad
    if arac == VSCODE:
        from . import vscode
        return vscode.mcp_kaldir(ad, yedekle=lambda y: yedekle(y, urun.yedek_oneki), yaz=_yaz_atomik)
    ayar = {"claude": claude_ayar_dosyasi, "codex": codex_ayar_dosyasi, "agy": agy_ayar_dosyasi,
            "kimi": kimi_mcp_dosyasi}[arac]()
    bag = _baglanti_mi(ayar)
    if bag:
        raise RuntimeError(bag)
    yedek = yedekle(ayar, urun.yedek_oneki)
    ek = _(f" (yedek: {yedek.name})", f" (backup: {yedek.name})") if yedek else ""
    if arac == "kimi":
        veri = _json_oku(ayar) or {}
        (veri.get("mcpServers") or {}).pop(ad, None)
        _yaz_atomik(ayar, json.dumps(veri, ensure_ascii=False, indent=2) + "\n")
        return _(f"MCP kaydı silindi: {ayar}", f"MCP registration removed: {ayar}") + ek
    if not bin_yolu:
        raise RuntimeError(_(f"{MARKA[arac]} komutu bulunamadı; kaydı elle silin: {ayar}",
                             f"the {MARKA[arac]} command was not found; remove the entry by hand: {ayar}"))
    sil = {"claude": [bin_yolu, "mcp", "remove", "--scope", "user", ad],
           "codex": [bin_yolu, "mcp", "remove", ad],
           "agy": [bin_yolu, "mcp", "remove", ad]}[arac]
    kod, cikti = _calistir(sil)
    if kod != 0 or mcp_kaydi_var(arac, urun):
        raise RuntimeError(_(f"MCP kaydı silinemedi: {cikti[-300:]}", f"could not remove the MCP registration: {cikti[-300:]}"))
    return _("MCP kaydı silindi: ", "MCP registration removed: ") + " ".join(sil[1:]) + ek


def entegre_ogeleri(cfg: dict, urun: Urun = PANEL) -> list[Oge]:
    ogeler: list[Oge] = []
    gorulen: set[pathlib.Path] = set()
    ad = urun.ad
    tasi = lambda k: _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(k))  # noqa: E731
    for arac in TUM_ARACLAR:
        if arac == VSCODE:
            if mcp_kaydi_var(arac, urun):
                ogeler.append(Oge(_(f"VS Code: MCP kaydı ({ad})", f"VS Code: MCP registration ({ad})"),
                                  lambda: _mcp_kaldir(VSCODE, None, urun), (VSCODE,)))
            continue
        klasor = beceri_klasoru(arac) / ad
        # Kural gereği her aracın klasörü ayrıdır; yine de iki araç aynı yeri gösterirse (ör. CODEX_HOME ile
        # KIMI_CODE_HOME aynı) öğe bir kez listelenir ve ikisine birden ait sayılır.
        if klasor not in gorulen and _bizim_beceri_mi(klasor, ad):
            gorulen.add(klasor)
            sahipler = tuple(a for a in ARAC_SIRASI if beceri_klasoru(a) / ad == klasor)
            kullanan = " + ".join(MARKA[a] for a in sahipler)
            ogeler.append(Oge(_(f"{kullanan}: beceri klasörü {klasor}", f"{kullanan}: skill folder {klasor}"),
                              lambda k=klasor: tasi(k), sahipler))
        if mcp_kaydi_var(arac, urun):
            ogeler.append(Oge(_(f"{MARKA[arac]}: MCP kaydı ({ad})", f"{MARKA[arac]}: MCP registration ({ad})"),
                              lambda a=arac: _mcp_kaldir(a, bin_bul(a, cfg), urun), (arac,)))
    # 0.10.0'dan önceki sürümlerin Codex ve Kimi için ortak yazdığı kopya (ikisi de okur).
    eski = eski_ortak_klasor() / ad
    if urun.eski_ortak and eski not in gorulen and _bizim_beceri_mi(eski, ad):
        kullanan = " + ".join(MARKA[a] for a in ESKI_ORTAK_ARACLAR)
        ogeler.append(Oge(_(f"{kullanan}: eski ortak beceri klasörü {eski}", f"{kullanan}: old shared skill folder {eski}"),
                          lambda k=eski: tasi(k), ESKI_ORTAK_ARACLAR))
    return ogeler


def entegrasyon_durumu(cfg: dict, urun: Urun = PANEL) -> dict:
    """doctor için: araç araç kurulu mu, ürünün becerisi ve MCP kaydı var mı; VS Code'da eklenti ve çift kayıt."""
    from . import vscode
    araclar = {}
    for arac in TUM_ARACLAR:
        araclar[arac] = {
            "ad": MARKA[arac],
            "kurulu": bool(bin_bul(arac, cfg)),
            "beceri": None if arac == VSCODE else _bizim_beceri_mi(beceri_klasoru(arac) / urun.ad, urun.ad),
            "mcp": mcp_kaydi_var(arac, urun),
        }
    vs = vscode.durum(urun.ad)
    return {"araclar": araclar, "vscode": vs, "uyarilar": list(vs["uyarilar"])}


# --- çalışmalar (--data) --------------------------------------------------------------------------------------------

def calisma_ogeleri(cfg: dict) -> tuple[list[Oge], list[str], list[str]]:
    """(öğeler, engeller, bırakılanlar). Yalnızca works_dir'in doğrudan altındaki panel çalışmaları ve panelin çöp
    kutusundaki çalışmalar; works_dir'in dışına çıkılmaz. Engel varsa (süren çalışma) hiçbiri kaldırılmaz."""
    from .arsiv import _COP_AD, COP_ADI
    from .kilit import kilitli_mi
    from .sahiplik import neden_degil
    ogeler: list[Oge] = []
    engeller: list[str] = []
    birakilan: list[str] = []
    kok = pathlib.Path(cfg.get("works_dir") or config.expand(config.DEFAULT_WORKS_DIR))
    if not kok.is_dir() or kok.is_symlink():
        return ogeler, engeller, birakilan
    tasi = lambda y: _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(y))  # noqa: E731
    suren: list[str] = []
    for d in sorted(kok.iterdir()):
        if d.name == COP_ADI and d.is_dir() and not d.is_symlink():
            for c in sorted(d.iterdir()):
                if _COP_AD.fullmatch(c.name) and c.is_dir() and not c.is_symlink():
                    ogeler.append(Oge(_(f"Çöp kutusundaki çalışma: {c.name}", f"Work in the bin: {c.name}"),
                                      lambda y=c: tasi(y)))
                else:
                    birakilan.append(str(c))
        elif d.name.startswith(".mcp-gunluk.log") and d.is_file() and not d.is_symlink():
            ogeler.append(Oge(_(f"Ajan araçlarıyla bağlantı kaydı: {d.name}", f"Agent tools connection log: {d.name}"),
                              lambda y=d: tasi(y)))
        elif (neden := neden_degil(d)) is None:
            if kilitli_mi(d):
                suren.append(d.name)
            ogeler.append(Oge(_(f"Çalışma: {d.name}", f"Work: {d.name}"), lambda y=d, k=_kimlik(d): _calisma_tasi(y, k)))
        else:
            birakilan.append(f"{d.name} ({neden})")
    if suren:
        engeller.append(_(f"Süren çalışma var: {', '.join(suren)}. Bitmesini bekleyin.",
                          f"A work is running: {', '.join(suren)}. Wait for it to finish."))
    return ogeler, engeller, birakilan


def _kimlik(d: pathlib.Path) -> tuple[int, int] | None:
    try:
        st = d.stat()
    except OSError:
        return None
    return st.st_dev, st.st_ino


def _calisma_tasi(d: pathlib.Path, kimlik: tuple[int, int] | None) -> str:
    """Listeden sonra onay sorulurken çalışma başlamış, değişmiş ya da yerine başka bir klasör konmuş olabilir:
    çalışma kilidi alınır, klasör yeniden denetlenir (aynı klasör mü, hâlâ panelin çalışması mı) ve ancak öyleyse
    taşınır. Kilitliyse (süren iş) dokunulmaz."""
    from .kilit import Kilitli, calisma_kilidi
    from .sahiplik import neden_degil
    if d.is_symlink() or not d.is_dir() or _kimlik(d) != kimlik:
        raise RuntimeError(_("onaydan sonra değişti; dokunulmadı", "changed after confirmation; left alone"))
    try:
        with calisma_kilidi(d):
            neden = neden_degil(d)
            if neden or _kimlik(d) != kimlik:
                raise RuntimeError(_(f"onaydan sonra değişti ({neden or 'başka klasör'}); dokunulmadı",
                                     f"changed after confirmation ({neden or 'another folder'}); left alone"))
            if os.name != "nt":           # Windows'ta açık kilit dosyasıyla klasör taşınamaz: kilit bırakılınca
                return _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(d))
    except Kilitli:
        raise RuntimeError(_("çalışma şu an çalışıyor; dokunulmadı", "the work is running; left alone")) from None
    return _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(d))


# --- panelin kendisi (--self) ----------------------------------------------------------------------------------------

# Ayarlar klasörü panelin değilse (THEAIPANEL_HOME başka bir klasörü gösteriyorsa) yalnızca bunlar taşınır.
_AYAR_OGELERI = ("config.yaml", "config.yaml.bak", "olcutler", "dogrulanmis-surumler.json", "kurduklarim.json",
                 "ayar-gunlugu.jsonl")


def _icinde(alt: pathlib.Path, ust: pathlib.Path) -> bool:
    try:
        alt, ust = alt.resolve(), ust.resolve()
    except OSError:
        return True                       # emin olunamıyorsa içinde say: bütün klasör taşınmaz
    return alt == ust or ust in alt.parents


def kendisi_ogeleri(cfg: dict | None = None) -> list[Oge]:
    """Ayarlar ve önbellek (integrate kurulumu ayrıca eklenir). Çalışmalar klasörü ayarlar klasörünün içindeyse
    ayarlar klasörü bütün olarak taşınmaz, yalnızca panelin ayar dosyaları taşınır: çalışmalar yerinde kalır."""
    ogeler: list[Oge] = []
    tasi = lambda y: _("Çöp Sepeti'ne taşındı: ", "moved to the Trash: ") + str(cope_tasi(y))  # noqa: E731
    ayar = pathlib.Path(config.USER_CONFIG_DIR)
    calismalar = pathlib.Path((cfg or {}).get("works_dir") or config.expand(config.DEFAULT_WORKS_DIR))
    # Yapılandırma okunamadıysa çalışmaların nerede olduğu bilinmez: hiçbir klasör bütün olarak taşınmaz, ayarlar
    # klasöründen yalnız panelin dosyaları taşınır ve önbellek klasörü atlanır (çalışmalar orada olabilir).
    belirsiz = bool((cfg or {}).get("_calisma_yeri_belirsiz"))
    if ayar.is_dir() and not ayar.is_symlink():
        if ayar.name == "theaipanel" and not belirsiz and not _icinde(calismalar, ayar):
            ogeler.append(Oge(_(f"Ayarlar: {ayar} (ayar dosyası, kendi ölçütleriniz, doğrulama kayıtları)",
                                f"Settings: {ayar} (config file, your rubrics, verification records)"),
                              lambda: tasi(ayar)))
        else:                               # başka bir klasör: yalnızca panelin dosyaları
            for ad in _AYAR_OGELERI:
                y = ayar / ad
                if (y.exists() or y.is_symlink()) and not y.is_symlink():
                    ogeler.append(Oge(_(f"Ayar: {y}", f"Setting: {y}"), lambda y=y: tasi(y)))
    # Geçici çağrı klasörleri her zaman ~/.cache altında; Ollama'nın süreç kaydı XDG_CACHE_HOME'a uyar. İkisi de.
    from .yerel_model import onbellek as ollama_onbellegi
    yerler = [pathlib.Path(config.expand(config.default_isolation_root())).parent, ollama_onbellegi()]
    for onbellek in dict.fromkeys(y.resolve() if y.exists() else y for y in yerler):
        if belirsiz or _icinde(calismalar, onbellek):
            continue                        # çalışmalar bu klasörün içinde (ya da bilinmiyor): taşınmaz
        if onbellek.is_dir() and not onbellek.is_symlink() and onbellek.name == "theaipanel":
            ogeler.append(Oge(_(f"Önbellek: {onbellek} (ön denetim sonuçları, geçici çağrı klasörleri)",
                                f"Cache: {onbellek} (preflight results, temporary call folders)"),
                              lambda y=onbellek: tasi(y)))
    return ogeler


def pipx_ile_kurulu() -> str | None:
    """Panel pipx ile kurulduysa pipx'in yolu; değilse None."""
    parcalar = pathlib.Path(sys.prefix).parts
    if "pipx" in parcalar and "venvs" in parcalar and "theaipanel" in parcalar:
        return shutil.which("pipx")
    return None


def yedekler(urun: Urun = PANEL) -> list[pathlib.Path]:
    """integrate'in ortak ayar dosyalarının yanına bıraktığı yedekler (silinmez, yalnızca yazılır)."""
    from . import vscode
    yerler = {claude_ayar_dosyasi(), codex_ayar_dosyasi(), agy_ayar_dosyasi(), kimi_mcp_dosyasi(),
              vscode.ajan_mcp_dosyasi()}
    bulunan: list[pathlib.Path] = []
    for y in sorted(yerler):
        try:
            bulunan += sorted(y.parent.glob(f"{y.name}.{urun.yedek_oneki}-*.bak"))
        except OSError:
            pass
    return bulunan


def yedek_ozeti(bak: list[pathlib.Path], urun: Urun = PANEL) -> str:
    """Yedekler tek tek değil, ayar dosyası başına sayı ve desenle özetlenir (yirmiyi aşan satır okunmuyordu)."""
    gruplar: dict[str, int] = {}
    onek = urun.yedek_oneki
    for y in bak:
        taban = y.name.split(f".{onek}-", 1)[0]
        desen = str(y.parent / f"{taban}.{onek}-*.bak")
        ev_yolu = str(ev())
        if desen.startswith(ev_yolu + os.sep):
            desen = "~" + desen[len(ev_yolu):]
        gruplar[desen] = gruplar.get(desen, 0) + 1
    satirlar = [_(f"{len(bak)} yedek dosya yerinde bırakıldı (güvenlik için; isterseniz kendiniz silin):",
                  f"{len(bak)} backup files were left in place (for safety; delete them yourself if you like):")]
    satirlar += [f"  {desen}  ({n})" for desen, n in gruplar.items()]
    return "\n".join(satirlar)


# --- eklentiler (yalnızca bildirilir) -------------------------------------------------------------------------------

def eklenti_komutlari(urun: Urun = PANEL) -> list[str]:
    from . import vscode
    ad = urun.ad
    satirlar: list[str] = []
    # Pazar yerinin adı kurulduğu zamana göre değişir (eski kurulumlar "theaipanel", yenileri "ahmopasha"):
    # kurulu anahtar neyse onu yazarız. Pazar yeri aynı yerdeki başka eklentilerle paylaşılabileceği için kaldırılmaz.
    kurulu = _json_oku(ev() / ".claude" / "plugins" / "installed_plugins.json") or {}
    for anahtar in sorted(k for k in (kurulu.get("plugins") or {}) if k.startswith(f"{ad}@")):
        # Kurulu anahtar neyse o yazılır: eski pazar adıyla kurulmuş eklenti yalnız o adla kaldırılır.
        eski = "" if anahtar.endswith("@ahmopasha") else _(
            f" (pazarın eski adıyla kurulmuş; yeni kurulumlarda {ad}@ahmopasha)",
            f" (installed under the marketplace's old name; new installs use {ad}@ahmopasha)")
        satirlar.append(_(f"Claude Code: oturumda /plugin uninstall {anahtar}{eski}",
                          f"Claude Code: in a session /plugin uninstall {anahtar}{eski}"))
    from .entegre import claude_hesap_eklentisi
    if claude_hesap_eklentisi(ad):
        satirlar.append(_(f"Claude (hesabınızdaki eklenti): Claude uygulamasında Plugins sayfasında {ad} eklentisini "
                          f"açın, menüsünden Remove'u seçin",
                          f"Claude (the plugin on your account): on the Plugins page of the Claude app open the {ad} "
                          f"plugin and choose Remove from its menu"))
    try:
        codex = codex_ayar_dosyasi().read_text(encoding="utf-8")
    except OSError:
        codex = ""
    for anahtar in sorted(set(re.findall(rf'^\[plugins\."({ad}@[^"]+)"\]', codex, re.MULTILINE))):
        satirlar.append(f"Codex: codex plugin remove {anahtar}")
    def var_mi(kosul) -> bool:          # okunamayan klasör (izin) kaldırma listesini bozmasın
        try:
            return bool(kosul())
        except OSError:
            return False
    if var_mi(lambda: (ev() / ".gemini" / "config" / "plugins" / ad).is_dir()):
        satirlar.append(f"Antigravity: agy plugin uninstall {ad}")
    from .entegre import kurulu_eklentiler
    for kimlik in kurulu_eklentiler("kimi", urun):
        satirlar.append(_(f"Kimi Code: oturumda /plugins remove {kimlik}",
                          f"Kimi Code: in a session /plugins remove {kimlik}"))
    from .guncelle import kimi_masaustu_klasorleri
    if var_mi(lambda: kimi_masaustu_klasorleri(ad)):
        satirlar.append(_("Kimi masaüstü: Plugins sayfasından kaldırın",
                          "Kimi desktop: remove it on the Plugins page"))
    if var_mi(lambda: vscode.eklenti_kurulumlari(ad)):
        satirlar.append(_(f"VS Code: Uzantılar görünümünde Agent Plugins altında {ad} eklentisini kaldırın",
                          f"VS Code: remove the {ad} plugin under Agent Plugins in the Extensions view"))
    return satirlar


# --- akış -----------------------------------------------------------------------------------------------------------

def _onay(soru: str, girdi) -> bool:
    try:
        return girdi(soru).strip().lower() in ("e", "evet", "y", "yes")
    except EOFError:
        return False


def _uygula(ogeler: list[Oge], out) -> bool:
    hata = False
    for oge in ogeler:
        try:
            out("  " + oge.kaldir())
        except (OSError, RuntimeError) as e:
            hata = True
            out("  " + _(f"YAPILAMADI: {oge.aciklama}: {e}", f"FAILED: {oge.aciklama}: {e}"))
    return hata


def _araclara_gore(ogeler: list[Oge], secilen: list[str], out) -> list[Oge]:
    """Seçilen araçların öğeleri. Ortak beceri klasörü yalnızca onu kullanan bütün araçlar seçildiyse kaldırılır."""
    sonuc: list[Oge] = []
    for o in ogeler:
        if not set(o.araclar) & set(secilen):
            continue
        if not set(o.araclar) <= set(secilen):
            kalan = ", ".join(MARKA[a] for a in o.araclar if a not in secilen)
            out(_(f"  Bırakıldı (ortak klasör; onu kullanan {kalan} seçilmedi): {o.aciklama}",
                  f"  Kept (shared folder; {kalan}, which also uses it, was not chosen): {o.aciklama}"))
            continue
        sonuc.append(o)
    return sonuc


def _liste(baslik: str, ogeler: list[Oge], out) -> None:
    out(baslik)
    for o in ogeler:
        out(f"  - {o.aciklama}")
    if not ogeler:
        out("  " + _("yok", "none"))


def _kalanlar_urun(urun: Urun) -> str:
    return _(f"Geride kalanlar: ajan araçlarının ayar dosyaları yerinde kalır (yalnız {urun.ad} kaydı çıkarılır) ve "
             f"değiştirilmeden önceki yedekleri silinmez. Görevler ve program yerinde kalır.",
             f"What stays: the agent tools' config files stay in place (only the {urun.ad} entry is removed) and their "
             f"backups are not deleted. Tasks and the program stay.")


def entegrasyonu_kaldir(cfg: dict, urun: Urun, *, goster: bool = False, evet: bool = False,
                        araclar: list[str] | None = None, girdi=input, out=print) -> int:
    """Kardeş ürünün `uninstall` komutu: yalnız integrate kurulumu (beceri ve MCP kaydı), panelinkiyle aynı akış."""
    hata = _entegre_bolumu(cfg, goster=goster, evet=evet, araclar=araclar, hepsi=False, girdi=girdi, out=out, urun=urun)
    if goster:
        out(_("(--dry-run: hiçbir şey değiştirilmedi)", "(--dry-run: nothing was changed)"))
    bak = yedekler(urun)
    if bak:
        out("\n" + yedek_ozeti(bak, urun))
    eklentiler = eklenti_komutlari(urun)
    if eklentiler:
        out("\n" + _("Eklentileri kaldırmak için (bu komut bunları yapmaz):",
                     "To remove the plugins (this command does not do that):"))
        for satir in eklentiler:
            out(f"  {satir}")
    return 1 if hata else 0


# Onaydan ÖNCE söylenir: bu adımın neye dokunmadığı (yalnız iş bittikten sonra söylemek geç kalır).
def _kalanlar(self_ile: bool) -> str:
    if self_ile:
        return _("Geride kalanlar: ajan araçlarının ayar dosyaları yerinde kalır (yalnız panelin kaydı çıkarılır) ve "
                 "değiştirilmeden önceki yedekleri silinmez. Çalışmalarınız için --data, indirdiği modeller için "
                 "--models; bu seçenekler aynı komutta birlikte yazılabilir.",
                 "What stays: the agent tools' config files stay in place (only the panel's entry is removed) and "
                 "their backups are not deleted. For your works use --data, for downloaded models --models; these "
                 "options can be given together in one command.")
    return _("Geride kalanlar: ajan araçlarının ayar dosyaları yerinde kalır (yalnız panelin kaydı çıkarılır) ve "
              "değiştirilmeden önceki yedekleri silinmez. Panelin kendi ayarları ve önbelleği için --self, "
              "çalışmalarınız için --data, indirdiği modeller için --models. Bu seçenekler aynı komutta birlikte "
              "yazılabilir; üçü birden: --all (her bölüm için ayrıca sorulur).",
              "What stays: the agent tools' config files stay in place (only the panel's entry is removed) and "
              "their backups are not deleted. For the panel's own settings and cache use --self, for your works "
              "--data, for downloaded models --models. These options can be given together in one command; all "
              "three at once: --all (each part asks separately).")

def _entegre_bolumu(cfg: dict, *, goster: bool, evet: bool, araclar: list[str] | None, hepsi: bool,
                    girdi, out, urun: Urun = PANEL) -> bool:
    """integrate kurulumu. hepsi: araç sorulmaz, hepsi listelenir (--self). Dönüş: hata oldu mu."""
    entegre = entegre_ogeleri(cfg, urun)
    if araclar:
        entegre = _araclara_gore(entegre, araclar, out)
    # Araç seçimi yalnızca soru sorulabiliyorsa ve araçlar --tools ile verilmediyse sorulur.
    sor = bool(entegre) and not goster and not evet and not araclar and not hepsi
    listede = [a for a in TUM_ARACLAR if any(a in o.araclar for o in entegre)]
    if sor:
        out(_("integrate ile kurulanlar, araç araç:", "Installed by integrate, tool by tool:"))
        for i, a in enumerate(listede, 1):
            out(f"  {i}. {MARKA[a]}")
            for o in entegre:
                if a in o.araclar:
                    # Araç adı başlıkta yazılı; satırda yalnızca öğe ve (varsa) ortak kullanan araçlar kalır.
                    satir = o.aciklama.split(": ", 1)[-1]
                    ortak = [MARKA[b] for b in o.araclar if b != a]
                    if ortak:
                        satir += _(f" ({', '.join(ortak)} ile ortak)", f" (shared with {', '.join(ortak)})")
                    out(f"       - {satir}")
    else:
        _liste(_("integrate ile kurulanlar:", "Installed by integrate:"), entegre, out)
    if entegre:
        out(_kalanlar(hepsi) if urun is PANEL else _kalanlar_urun(urun))
    if goster or not entegre:
        return False
    if sor:
        secilen = numarayla_sec(listede, _("Hangilerinden kaldırılsın?", "Remove from which?"), girdi, out)
        entegre = _araclara_gore(entegre, secilen, out) if secilen else []
        if not entegre:
            return False
        _liste(_("Kaldırılacaklar:", "To be removed:"), entegre, out)
    if evet or _onay(_("Bunlar kaldırılsın mı? Klasörler Çöp Sepeti'ne taşınır, ayar dosyalarının yedeği alınır. "
                       "[e/H]: ",
                       "Remove these? Folders go to the Trash; config files are backed up first. [y/N]: "), girdi):
        return _uygula(entegre, out)
    out(_("Vazgeçildi; integrate kurulumuna dokunulmadı.", "Cancelled; the integrate install was left alone."))
    return False


def _modeller_bolumu(cfg: dict, *, goster: bool, girdi, out) -> bool:
    from . import kurulum_kaydi
    from . import yerel_model as ym
    from .yerel_komut import model_listesi
    out(_("Panelin indirdiği modeller:", "Models the panel downloaded:"))
    adlar = kurulum_kaydi.modeller()
    if not adlar:
        out("  " + _("yok", "none"))
        return False
    try:
        # Önizleme hiçbir şeyi başlatmaz: Ollama kapalıysa kayıttaki adlar "kurulu mu bilinmiyor" diye gösterilir.
        liste = ym.panelin_modelleri(cfg, baslatabilir=not goster)
    except ym.YerelHata as e:
        out("  " + _(f"Okunamadı: {e}", f"Could not read them: {e}"))
        return True
    if not liste:
        out("  " + _("yok (kayıttakiler artık kurulu değil)", "none (the recorded ones are no longer installed)"))
        return False
    if any(m.get("belirsiz") for m in liste):
        out("  " + ", ".join(m["ad"] for m in liste))
        out("  " + _("(Ollama kapalı olduğu için hâlâ kurulu olup olmadıkları ve boyutları bilinmiyor; önizleme "
                     "Ollama'yı başlatmaz.)",
                     "(Ollama is not running, so whether they are still installed and their sizes are unknown; the "
                     "preview does not start Ollama.)"))
    else:
        out("  " + model_listesi(liste))
    if goster:
        return False
    if not _onay(_("Bu modeller silinsin mi? Geri almak için yeniden indirmeniz gerekir. [e/H]: ",
                   "Remove these models? To undo you must download them again. [y/N]: "), girdi):
        out(_("Vazgeçildi; modellere dokunulmadı.", "Cancelled; the models were left alone."))
        return False
    try:
        yapilan, hatalar = ym.panelin_modellerini_sil(cfg)
    except ym.YerelHata as e:
        yapilan, hatalar = [], [str(e)]
    for satir in yapilan:
        out("  " + satir)
    for satir in hatalar:
        out("  " + _(f"YAPILAMADI: {satir}", f"FAILED: {satir}"))
    return bool(hatalar)


def _calismalar_bolumu(cfg: dict, *, goster: bool, girdi, out) -> bool:
    ogeler, engeller, birakilan = calisma_ogeleri(cfg)
    kok = cfg.get("works_dir") or config.expand(config.DEFAULT_WORKS_DIR)
    _liste(_(f"Panel çalışmaları ({kok}):", f"Panel works ({kok}):"), ogeler, out)
    if birakilan:
        out("  " + _(f"Panelin çalışması olduğu kanıtlanamayan {len(birakilan)} öğe yerinde kalır:",
                     f"{len(birakilan)} items that cannot be shown to be panel works stay in place:"))
        for oge in birakilan[:20]:
            out("    - " + oge)
        if len(birakilan) > 20:
            out("    " + _(f"... ve {len(birakilan) - 20} öğe daha", f"... and {len(birakilan) - 20} more"))
    for e in engeller:
        out("  " + e)
    if goster or not ogeler:
        return False
    if engeller:
        out(_("Çalışmalar kaldırılmadı.", "The works were not removed."))
        return True
    # Ayrı onay: --yes bunu geçmez, çalışmalarınız yalnızca açıkça "evet" derseniz taşınır.
    if _onay(_(f"Bu {len(ogeler)} çalışma Çöp Sepeti'ne taşınsın mı? [e/H]: ",
               f"Move these {len(ogeler)} works to the Trash? [y/N]: "), girdi):
        return _uygula(ogeler, out)
    out(_("Vazgeçildi; çalışmalara dokunulmadı.", "Cancelled; the works were left alone."))
    return False


def _kendisi_bolumu(cfg: dict, *, goster: bool, evet: bool, girdi, out, calistir_komut) -> bool:
    from . import kurulum_kaydi
    hata = _entegre_bolumu(cfg, goster=goster, evet=evet, araclar=None, hepsi=True, girdi=girdi, out=out)
    ogeler = kendisi_ogeleri(cfg)
    _liste(_("Ayarlar ve önbellek:", "Settings and cache:"), ogeler, out)
    kayit = kurulum_kaydi.oku()
    if kayit.get("modeller") or kayit.get("ollama"):
        out("  " + _("Uyarı: panelin indirdiği modeller ve kurduğu Ollama bununla kaldırılmaz; kayıtları ayarlarla "
                     "gideceği için sonra panel onları tanımaz. Önce: theaipanel uninstall --models ve "
                     "theaipanel ollama uninstall",
                     "Warning: the models the panel downloaded and the Ollama it installed are not removed by this; "
                     "their record goes with the settings, so the panel will not know them afterwards. First: "
                     "theaipanel uninstall --models and theaipanel ollama uninstall"))
    pipx = pipx_ile_kurulu()
    out(_("Program:", "Program:"))
    out("  - " + (_("theaipanel (pipx ile kurulu; en sonda pipx uninstall theaipanel çalıştırılır)",
                    "theaipanel (installed with pipx; pipx uninstall theaipanel runs last)") if pipx else
                  _("theaipanel pipx ile kurulmamış; kendisini kaldırmak için kurduğunuz yöntemi kullanın "
                    "(ör. pip uninstall theaipanel)",
                    "theaipanel was not installed with pipx; uninstall it the way you installed it "
                    "(e.g. pip uninstall theaipanel)")))
    if goster:
        return hata
    if ogeler:
        if _onay(_("Ayarlar ve önbellek Çöp Sepeti'ne taşınsın mı? [e/H]: ",
                   "Move the settings and cache to the Trash? [y/N]: "), girdi):
            hata |= _uygula(ogeler, out)
        else:
            out(_("Vazgeçildi; ayarlara ve önbelleğe dokunulmadı.", "Cancelled; settings and cache were left alone."))
    if pipx and not hata:
        if _onay(_("Son olarak panelin kendisi kaldırılsın mı (pipx uninstall theaipanel)? [e/H]: ",
                   "Finally, uninstall the panel itself (pipx uninstall theaipanel)? [y/N]: "), girdi):
            kod, cikti = calistir_komut([pipx, "uninstall", "theaipanel"])
            if kod == 0:
                out("  " + _("Panel kaldırıldı.", "The panel was uninstalled."))
            else:
                hata = True
                out("  " + _(f"YAPILAMADI: pipx uninstall theaipanel: {cikti[-300:]}",
                             f"FAILED: pipx uninstall theaipanel: {cikti[-300:]}"))
        else:
            out(_("Vazgeçildi; panelin kendisi yerinde.", "Cancelled; the panel itself stays."))
    elif pipx and hata:
        out(_("Bir adım yapılamadığı için panelin kendisi kaldırılmadı.",
              "The panel itself was not uninstalled because a step failed."))
    return hata


def calistir(cfg: dict, *, veri: bool = False, modeller: bool = False, kendisi: bool = False, goster: bool = False,
             evet: bool = False, araclar: list[str] | None = None, girdi=input, out=print,
             calistir_komut=_calistir) -> int:
    """Seçeneksiz: integrate kurulumu (araç seçimiyle). --models, --data, --self: yalnızca seçilen bölümler, bu
    sırayla (modeller Ollama'yı ve kaydı gerektirdiği için önce, program en son). --all üçünü birden seçer (cli)."""
    hata = False
    yalniz_entegre = not (veri or modeller or kendisi)
    if yalniz_entegre:
        hata |= _entegre_bolumu(cfg, goster=goster, evet=evet, araclar=araclar, hepsi=False, girdi=girdi, out=out)
    if modeller:
        hata |= _modeller_bolumu(cfg, goster=goster, girdi=girdi, out=out)
    if veri:
        hata |= _calismalar_bolumu(cfg, goster=goster, girdi=girdi, out=out)
    if kendisi:
        hata |= _kendisi_bolumu(cfg, goster=goster, evet=evet, girdi=girdi, out=out, calistir_komut=calistir_komut)
    if goster:
        out(_("(--dry-run: hiçbir şey değiştirilmedi)", "(--dry-run: nothing was changed)"))

    if yalniz_entegre or kendisi:
        bak = yedekler()
        if bak:
            out("\n" + yedek_ozeti(bak))
    eklentiler = eklenti_komutlari()
    if eklentiler:
        out("\n" + _("Eklentileri kaldırmak için (bu komut bunları yapmaz):",
                     "To remove the plugins (this command does not do that):"))
        for satir in eklentiler:
            out(f"  {satir}")
    if yalniz_entegre:
        out("\n" + _("Diğer seçenekler: --data (panel çalışmaları), --models (panelin indirdiği modeller), "
                     "--self (panelin kendisi: ayarlar, önbellek, program). Birlikte yazılabilirler; üçü birden: "
                     "--all (her bölüm için ayrıca sorulur)",
                     "Other options: --data (panel works), --models (models the panel downloaded), "
                     "--self (the panel itself: settings, cache, program). They can be combined; all three at once: "
                     "--all (each part asks separately)"))
    return 1 if hata else 0
