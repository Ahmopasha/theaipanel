"""`theaipanel update` (ve `theaiworkers update`): pazar yerimizdeki (`ahmopasha`) araçları tek komutla günceller.

Sıra: önce bulur ve gösterir, tek onay ister, sonra yalnızca bizim araçlarımızı günceller:

1. Python paketleri (pipx): `pipx upgrade theaipanel`, `pipx upgrade theaiworkers`. `pipx upgrade-all` kullanılmaz;
   başka programlara dokunulmaz. theaiworkers kendi ortamındaki theaipanel'i de getirir (`--upgrade-strategy eager`),
   theaiworkers'ın istediği sürüm aralığı içinde kalarak.
2. Eklentiler, her araçta aracın kendi komutuyla:
   - Claude Code: kurulu anahtar neyse (`theaipanel@ahmopasha`, eski kurulumlarda `theaipanel@theaipanel`) o pazar
     yeri yenilenir ve eklenti güncellenir (`claude plugin marketplace update` + `claude plugin update`).
   - Codex: pazar yeri yenilenir (`codex plugin marketplace upgrade`); Codex kurulu eklentinin önbelleğini de bu
     komutla yeniler (0.177.4 ile denendi), ayrı bir eklenti komutu gerekmez.
   - Antigravity: eklenti, Claude Code'un ya da Codex'in az önce yenilenen kopyasından yeniden kurulur
     (`agy plugin install <klasör>`; var olan kurulumun yerine geçer). `agy plugin import claude` kullanılmaz: o komut
     Claude Code'daki BÜTÜN eklentileri Antigravity'ye aktarır, biz yalnızca kendi eklentimize dokunuruz.
   - Kimi masaüstü: Kimi'de eklentiyi güncelleyen bir komut yoktur; Update düğmesi eklentiyi, kaydedildiği kaynak
     klasörden yeniden kopyalar ve düğmeyi o klasördeki sürüm kurulu olandan farklıysa gösterir. Bu komut o kaynak
     klasördeki beceri dosyasını ve sürümü yeniler (Kimi'nin kendi geliştirme yolu: yalnızca kaynak klasör değişir,
     kurulu kopyaya dokunulmaz); kullanıcıya Kimi'de Update'e basmak kalır.
3. `integrate` ile kopyalanmış beceri dosyaları yeni sürümün komutuyla tazelenir (`integrate --skill-only --force`).

Yapamadıklarını (VS Code; kaynağı bulunamayan Antigravity ve Kimi kurulumları) ve sonrasında kullanıcıya kalanları
(ajan oturumlarını yeniden başlatmak, Kimi'de Update'e basmak) sonunda söyler. Yeni sürümü PyPI'ın herkese açık sürüm bilgisinden okur (yalnızca paket adı gider);
okuyamazsa yine de güncelleyebilir, pipx kendisi bakar.
"""
from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.request
from typing import Callable

from . import __version__
from .dil import _
from .entegre import ARAC_SIRASI, MARKA, beceri_klasoru, bin_bul, codex_ayar_dosyasi, ev

# Pazar yerimizdeki Python paketleri, güncelleme sırasıyla (theaiworkers theaipanel'e bağlıdır).
AILE = ("theaipanel", "theaiworkers")
PYPI = "https://pypi.org/pypi/{ad}/json"
PIPX_SURESI = 900          # sn: yavaş bağlantıda paket indirme
KOMUT_SURESI = 300


@dataclasses.dataclass
class Adim:
    aciklama: str
    argv: list[str]
    sure: int = KOMUT_SURESI
    # Komutu önceki adımların sonucuna göre çalışma anında kuran işlev: (argv, neden). argv None ise adım atlanır
    # ve neden yazılır (hata sayılmaz). Antigravity adımı böyledir: kaynak klasör Claude Code güncellenince değişir.
    hazirla: Callable[[], tuple[list[str] | None, str]] | None = None
    # Komut yerine bu süreçte çalışan iş: (sonuç, ileti). Sonuç True tamam, None atlandı, False yapılamadı.
    yap: Callable[[], tuple[bool | None, str]] | None = None


# --- sürümler ---------------------------------------------------------------------------------------------------------

def surum_demeti(s: str | None) -> tuple[int, ...]:
    """'0.12.1' → (0, 12, 1). Sonekler (ör. .dev1, rc1) atılır; okunamayan parça 0 sayılır."""
    parcalar = []
    for p in str(s or "").split("."):
        m = re.match(r"\d+", p)
        parcalar.append(int(m.group()) if m else 0)
        if not m or m.group() != p:
            break
    return tuple(parcalar) or (0,)


def _kiyas(a: str, b: str) -> int:
    x, y = surum_demeti(a), surum_demeti(b)
    n = max(len(x), len(y))
    x, y = x + (0,) * (n - len(x)), y + (0,) * (n - len(y))
    return (x > y) - (x < y)


def aralikta_mi(surum: str, aralik: str) -> bool:
    """'>=0.12.1,<1' gibi bir aralık (PEP 440'ın sık kullanılan biçimleri) sürümü kapsıyor mu."""
    for kosul in filter(None, (k.strip() for k in aralik.split(","))):
        m = re.match(r"(==|!=|>=|<=|>|<|~=)\s*(\S+)", kosul)
        if not m:
            continue
        op, hedef = m.groups()
        k = _kiyas(surum, hedef)
        if op == "~=":
            ust = list(surum_demeti(hedef)[:-1]) or [0]
            ust[-1] += 1
            tamam = k >= 0 and _kiyas(surum, ".".join(map(str, ust))) < 0
        else:
            tamam = {"==": k == 0, "!=": k != 0, ">=": k >= 0, "<=": k <= 0, ">": k > 0, "<": k < 0}[op]
        if not tamam:
            return False
    return True


def bagimlilik_araligi(requires_dist: list | None, paket: str) -> str | None:
    """requires_dist içinde paket için istenen aralık (ör. 'theaipanel<1,>=0.12.2' → '<1,>=0.12.2'). Yoksa None."""
    norm = lambda s: re.sub(r"[-_.]+", "-", s).lower()  # noqa: E731
    for satir in requires_dist or []:
        if not isinstance(satir, str):
            continue
        govde, _ayrac, isaret = satir.partition(";")
        if "extra" in isaret:
            continue
        m = re.match(r"\s*([A-Za-z0-9._-]+)\s*(\[[^\]]*\])?\s*(.*)$", govde)
        if m and norm(m.group(1)) == norm(paket):
            return m.group(3).strip().strip("()").replace(" ", "")
    return None


def pypi_bilgisi(ad: str, getir: Callable[[str], bytes] | None = None) -> dict | None:
    """PyPI'daki en yeni sürüm ve bağımlılıkları: {surum, gerekenler}. Okunamazsa None (ağ yok, PyPI kapalı)."""
    def _getir(url: str) -> bytes:
        istek = urllib.request.Request(url, headers={"User-Agent": f"theaipanel-update/{__version__}",
                                                     "Accept": "application/json"})
        with urllib.request.urlopen(istek, timeout=15) as yanit:     # noqa: S310 (sabit https adresi)
            return yanit.read(2_000_000)
    try:
        veri = json.loads((getir or _getir)(PYPI.format(ad=ad)))
        bilgi = veri["info"]
        return {"surum": str(bilgi["version"]), "gerekenler": list(bilgi.get("requires_dist") or [])}
    except Exception:                                   # ağ, JSON, beklenmeyen biçim: hepsi "bilinmiyor"
        return None


# --- pipx -------------------------------------------------------------------------------------------------------------

def pipx_bul() -> str | None:
    """pipx komutu. Masaüstü uygulamaları kabuğun PATH'ini almadığından bilinen klasörlere de bakılır."""
    bulunan = shutil.which("pipx")
    if bulunan:
        return bulunan
    for d in (ev() / ".local" / "bin", pathlib.Path("/opt/homebrew/bin"), pathlib.Path("/usr/local/bin")):
        if (d / "pipx").is_file() and os.access(d / "pipx", os.X_OK):
            return str(d / "pipx")
    return None


def _calistir(argv: list[str], sure: int = KOMUT_SURESI) -> tuple[int, str, str]:
    """(çıkış kodu, standart çıktı, hata çıktısı). İkisi ayrı tutulur: JSON yalnızca standart çıktıdan okunur
    (pipx hata akışına uyarı yazabilir)."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=sure, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


class PipxOkunamadi(Exception):
    """pipx var ama kurulum listesi okunamadı. "Kurulu değil" ile aynı şey değildir: sürümler bilinmiyor."""


def _ic_surum(venv: pathlib.Path, paket: str) -> str | None:
    """Bir pipx ortamına kurulu paketin sürümü (dist-info klasör adından; alt süreç açılmaz)."""
    try:
        for d in venv.glob(f"lib/python*/site-packages/{paket}-*.dist-info"):
            return d.name[len(paket) + 1:-len(".dist-info")]
        for d in venv.glob(f"Lib/site-packages/{paket}-*.dist-info"):          # Windows
            return d.name[len(paket) + 1:-len(".dist-info")]
    except OSError:
        pass
    return None


def pipx_kurulumlari(pipx: str | None, calistir_komut=_calistir) -> dict[str, dict]:
    """AILE'den pipx ile kurulanlar: {ad: {surum, komut, panel_surumu}}. panel_surumu: ortamdaki theaipanel.
    pipx yoksa {} (pipx ile kurulu bir şey olamaz). pipx var ama listesi okunamıyorsa PipxOkunamadi: çağıran bunu
    "kurulu değil" diye göstermez."""
    if not pipx:
        return {}
    kod, cikti, hata = calistir_komut([pipx, "list", "--json"], 60)
    if kod != 0:
        raise PipxOkunamadi(_(f"pipx list çıkış kodu {kod}: {(hata or cikti)[-300:]}",
                              f"pipx list exited with {kod}: {(hata or cikti)[-300:]}"))
    try:
        # Yalnızca standart çıktı; JSON'dan önce ya da sonra başka satır varsa (uyarı) atlanır.
        veri, _son = json.JSONDecoder().raw_decode(cikti[cikti.index("{"):])
        venvs = veri["venvs"]
        if not isinstance(venvs, dict):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        raise PipxOkunamadi(_("pipx list --json çıktısı okunamadı (beklenen JSON değil)",
                              "could not read the output of pipx list --json (not the expected JSON)")) from None
    sonuc = {}
    for ad in AILE:
        try:
            ana = venvs[ad]["metadata"]["main_package"]
            yollar = [y.get("__Path__") if isinstance(y, dict) else y for y in ana.get("app_paths") or []]
            komut = next((y for y in yollar if y and pathlib.Path(y).name in (ad, f"{ad}.exe")), None)
            kayit = {"surum": str(ana["package_version"]), "komut": komut, "panel_surumu": None}
            if komut and ad != "theaipanel":
                kayit["panel_surumu"] = _ic_surum(pathlib.Path(komut).parent.parent, "theaipanel")
            sonuc[ad] = kayit
        except (KeyError, TypeError, AttributeError):
            continue
    return sonuc


def _pipx_disi(ad: str) -> str | None:
    """pipx'te yok ama başka yolla kurulmuş komut (ör. pip ile, geliştirme ortamı)."""
    return shutil.which(ad)


# --- eklentiler ve integrate kopyaları ---------------------------------------------------------------------------------

def claude_eklentileri() -> dict[str, str | None]:
    """Claude Code'a kurulu eklentilerimiz: {anahtar: sürüm}. Anahtar ör. theaipanel@ahmopasha (eski kurulumlarda
    theaipanel@theaipanel); sürüm eklentinin kendi sürümüdür (paketinkiyle aynı tutulur)."""
    try:
        veri = json.loads((ev() / ".claude" / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
        eklentiler = dict(veri.get("plugins") or {})
    except (OSError, ValueError, AttributeError, TypeError):
        return {}
    sonuc: dict[str, str | None] = {}
    for k, kayitlar in sorted(eklentiler.items()):
        if "@" not in k or k.split("@", 1)[0] not in AILE:
            continue
        surumler = [str(x.get("version")) for x in kayitlar or [] if isinstance(x, dict) and x.get("version")]
        sonuc[k] = max(surumler, key=surum_demeti) if surumler else None
    return sonuc


def codex_eklentileri() -> dict[str, str | None]:
    """Codex'e kurulu eklentilerimiz: {anahtar: sürüm}. Sürüm Codex'in önbellek klasörünün adından (en yenisi)."""
    try:
        metin = codex_ayar_dosyasi().read_text(encoding="utf-8")
    except OSError:
        return {}
    sonuc: dict[str, str | None] = {}
    for k in sorted(set(re.findall(r'^\[plugins\."([^"@]+@[^"]+)"\]', metin, re.MULTILINE))):
        ad, pazar = k.split("@", 1)
        if ad not in AILE:
            continue
        try:
            surumler = [d.name for d in (codex_ayar_dosyasi().parent / "plugins" / "cache" / pazar / ad).iterdir()
                        if d.is_dir() and re.match(r"\d", d.name)]
        except OSError:
            surumler = []
        sonuc[k] = max(surumler, key=surum_demeti) if surumler else None
    return sonuc


def _paketteki_beceri(komut: str | None, ad: str) -> str | None:
    """Kurulu paketin içindeki SKILL.md metni (pipx ortamından). Bulunamazsa None."""
    if not komut:
        return None
    venv = pathlib.Path(komut).parent.parent
    alt = "theaipanel/veri/beceri/SKILL.md" if ad == "theaipanel" else f"{ad}/veri/SKILL.md"
    for desen in (f"lib/python*/site-packages/{alt}", f"Lib/site-packages/{alt}"):
        try:
            for y in venv.glob(desen):
                return y.read_text(encoding="utf-8")
        except OSError:
            return None
    return None


def beceri_kopyalari(kurulu: dict | None = None) -> dict[str, list[str]]:
    """integrate'in araçlara kopyaladığı beceri dosyaları: {ürün: [araç, ...]}. kurulu verilirse yalnızca kurulu
    paketteki becerden farklı olanlar (eski kopyalar) döner."""
    from .kaldir import _bizim_beceri_mi
    sonuc: dict[str, list[str]] = {}
    for ad in AILE:
        paketteki = _paketteki_beceri(((kurulu or {}).get(ad) or {}).get("komut"), ad) if kurulu is not None else None
        araclar = []
        for arac in ARAC_SIRASI:
            klasor = beceri_klasoru(arac) / ad
            try:
                if not _bizim_beceri_mi(klasor, ad):
                    continue
                if paketteki is not None and (klasor / "SKILL.md").read_text(encoding="utf-8") == paketteki:
                    continue
            except OSError:
                continue
            araclar.append(arac)
        if araclar:
            sonuc[ad] = araclar
    return sonuc


def _bildirim_surumu(klasor: pathlib.Path, adaylar: tuple[str, ...]) -> str | None:
    """Bir eklenti klasörünün tanım dosyalarından (sırayla) okunan sürüm. Okunamazsa None."""
    for goreli in adaylar:
        try:
            surum = json.loads((klasor / goreli).read_text(encoding="utf-8")).get("version")
        except (OSError, ValueError, AttributeError):
            continue
        if surum:
            return str(surum)
    return None


AGY_BILDIRIMLERI = ("plugin.json", ".antigravity-plugin/plugin.json", ".claude-plugin/plugin.json")


def antigravity_klasoru() -> pathlib.Path:
    return ev() / ".gemini" / "config" / "plugins"


def antigravity_eklentileri() -> dict[str, str | None]:
    """Antigravity'ye kurulu eklentilerimiz: {ad: sürüm}. Sürüm eklentinin tanım dosyasından; okunamazsa None."""
    sonuc: dict[str, str | None] = {}
    for ad in AILE:
        klasor = antigravity_klasoru() / ad
        try:
            if not klasor.is_dir():
                continue
        except OSError:
            continue
        sonuc[ad] = _bildirim_surumu(klasor, AGY_BILDIRIMLERI)
    return sonuc


def yerel_eklenti_kaynagi(ad: str) -> tuple[str, pathlib.Path, str] | None:
    """Antigravity'ye kurulabilecek en yeni eklenti kopyası: (sürüm, klasör, hangi araçtan). Claude Code'un ve
    Codex'in kurulu eklenti klasörlerine bakılır; ikisi de pazar yerimizdeki `plugin/` klasörünün tam kopyasıdır ve
    Antigravity tanımını (`.antigravity-plugin/plugin.json`) içerir. Yoksa None."""
    adaylar: list[tuple[str, pathlib.Path, str]] = []
    try:
        veri = json.loads((ev() / ".claude" / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
        for k, kayitlar in (veri.get("plugins") or {}).items():
            if k.split("@", 1)[0] != ad:
                continue
            for x in kayitlar or []:
                if isinstance(x, dict) and x.get("installPath"):
                    adaylar.append(("", pathlib.Path(str(x["installPath"])), "Claude Code"))
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    for k in codex_eklentileri():
        if k.split("@", 1)[0] != ad:
            continue
        try:
            adaylar += [("", d, "Codex") for d in
                        (codex_ayar_dosyasi().parent / "plugins" / "cache" / k.split("@", 1)[1] / ad).iterdir()]
        except OSError:
            continue
    bulunan = []
    for _s, klasor, arac in adaylar:
        surum = _bildirim_surumu(klasor, (".antigravity-plugin/plugin.json",))
        if surum:
            bulunan.append((surum, klasor, arac))
    return max(bulunan, key=lambda b: surum_demeti(b[0])) if bulunan else None


def _kimi_kok() -> pathlib.Path:
    return ev().joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon")


def kimi_code_eklentisi(ad: str) -> tuple[str, str | None] | None:
    """Kimi Code'a (terminaldeki kimi ve `kimi app` masaüstü; ortak $KIMI_CODE_HOME) eklenti olarak kurulu ürün:
    (kimlik, sürüm) ya da None. Kayıt plugins/installed.json içindedir; sürüm Kimi'nin kopyasındaki tanımdan."""
    from .entegre import PANEL, Urun, kimi_kok, kurulu_eklentiler
    kimlikler = kurulu_eklentiler("kimi", PANEL if ad == PANEL.ad else Urun(ad, lambda: None, ad))
    if not kimlikler:
        return None
    kimlik = kimlikler[0]
    return kimlik, _bildirim_surumu(kimi_kok() / "plugins" / "managed" / kimlik,
                                    ("kimi.plugin.json", ".kimi-plugin/plugin.json"))


def _kimi_kayitlari() -> list[dict] | None:
    """Kimi masaüstü uygulamasının eklenti kaydındaki (plugins/installed.json) girdiler; dosya yoksa ya da
    okunamıyorsa None."""
    yol = _kimi_kok().joinpath("runtime", "kimi-code", "home", "plugins", "installed.json")
    try:
        kayit = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    girdiler = kayit.get("plugins") if isinstance(kayit, dict) else None
    return [e for e in girdiler if isinstance(e, dict)] if isinstance(girdiler, list) else None


def _kimi_kaydi(girdiler: list[dict], klasor: pathlib.Path) -> dict | None:
    """Kurulu klasörü gösteren kayıt girdisi: kökü (root) o klasör olan, yoksa kimliği (id) klasörün adı olan."""
    for e in girdiler:
        if pathlib.PurePath(str(e.get("root") or "")).name == klasor.name:
            return e
    return next((e for e in girdiler if str(e.get("id") or "") == klasor.name), None)


def kimi_masaustu_klasorleri(ad: str) -> list[pathlib.Path]:
    """Kimi masaüstü uygulamasında (Work ve Chat sekmeli) KURULU eklentimizin klasörleri. Uygulama eklentiyi
    plugins/managed altında tutar: bugünkü sürümlerde <ad> (3.2.35'te görüldü, 2026-12-24), eskilerinde
    <ad>@<pazar>. Eklentiyi kaldırınca klasörü diskte bırakabiliyor (2026-12-23'te görüldü: kayıt silinmiş, 0.6.4
    klasörü duruyordu); bu yüzden klasör yalnızca uygulamanın kaydındaki (plugins/installed.json) bir girdi onu
    gösteriyorsa kurulu sayılır. Kayıt dosyası yoksa ya da okunamıyorsa yalnızca klasöre güvenilir."""
    yonetilen = _kimi_kok().joinpath("runtime", "kimi-code", "home", "plugins", "managed")
    try:
        klasorler = [k for k in (yonetilen / ad, *sorted(yonetilen.glob(f"{ad}@*"))) if k.is_dir()]
    except OSError:
        return []
    girdiler = _kimi_kayitlari()
    if girdiler is None:
        return klasorler
    return [k for k in klasorler if _kimi_kaydi(girdiler, k) is not None]


def claude_hesap_eklentileri() -> dict[str, tuple[str, str | None]]:
    """Claude hesabına eklenmiş eklentilerimiz: {ad: (nerede görüldü, sürüm)} (bkz. entegre.claude_hesap_eklentisi).
    Bu kopyayı Claude kaynağından kendisi günceller; bu komut yenileyemez."""
    from .entegre import claude_hesap_eklentisi
    return {ad: bulunan for ad in AILE if (bulunan := claude_hesap_eklentisi(ad))}


def kimi_masaustu_eklentileri() -> dict[str, str | None]:
    """Kimi masaüstü uygulamasına kurulu eklentilerimiz: {ad: sürüm} (uygulamanın yönettiği kopyadan)."""
    sonuc: dict[str, str | None] = {}
    for ad in AILE:
        klasorler = kimi_masaustu_klasorleri(ad)
        if klasorler:
            surumler = [s for s in (_bildirim_surumu(k, ("kimi.plugin.json",)) for k in klasorler) if s]
            sonuc[ad] = max(surumler, key=surum_demeti) if surumler else None
    return sonuc


def kimi_kaynaklari() -> dict[str, tuple[pathlib.Path, str | None]]:
    """Kimi masaüstüne kurulu eklentilerimizin kayıtlı kaynak klasörleri: {ad: (klasör, oradaki sürüm)}.
    Kimi eklentiyi bir kaynak klasörden kaydeder ve Update düğmesiyle oradan yeniden kopyalar. Kaynak iki yerde
    yazar: kurulum kaydındaki originalSource (bugünkü sürümler) ve `plugin-market/<pazar>/<ad>.json` içindeki
    sourcePath (pazar, eski düzende klasör adındaki <ad>@<pazar>; bugünkü düzende `personal`). Yalnızca bizim
    becerimizi içeren, okunabilen klasörler döner."""
    from .kaldir import _bizim_beceri_mi
    kok = _kimi_kok()
    girdiler = _kimi_kayitlari() or []
    sonuc: dict[str, tuple[pathlib.Path, str | None]] = {}
    for ad in AILE:
        for kurulu in kimi_masaustu_klasorleri(ad):
            adaylar = [str((_kimi_kaydi(girdiler, kurulu) or {}).get("originalSource") or "")]
            pazarlar = [kurulu.name.split("@", 1)[1]] if "@" in kurulu.name else ["personal"]
            for pazar in pazarlar:
                try:
                    kayit = json.loads((kok / "plugin-market" / pazar / f"{ad}.json").read_text(encoding="utf-8"))
                    adaylar.append(str(kayit["sourcePath"]))
                except (OSError, ValueError, KeyError, TypeError):
                    pass
            for aday in adaylar:
                klasor = pathlib.Path(aday)
                try:
                    if (not aday or not klasor.is_absolute() or klasor.is_symlink()
                            or not (klasor / "kimi.plugin.json").is_file()):
                        continue
                except OSError:
                    continue
                if _bizim_beceri_mi(klasor / "skills" / ad, ad):
                    sonuc[ad] = (klasor, _bildirim_surumu(klasor, ("kimi.plugin.json",)))
                    break
            if ad in sonuc:
                break
    return sonuc


def _guncel_beceri(ad: str, komut: str | None) -> tuple[str, str] | None:
    """Diskteki (güncellemeden sonraki) paketin beceri metni ve sürümü. pipx ortamından okunur; theaipanel pipx ile
    kurulmamışsa çalışan paketten. Bulunamazsa None."""
    if komut:
        metin = _paketteki_beceri(komut, ad)
        surum = _ic_surum(pathlib.Path(komut).parent.parent, ad)
        if metin and surum:
            return metin, surum
    if ad == "theaipanel":
        try:
            yol = pathlib.Path(__file__).parent / "veri" / "beceri" / "SKILL.md"
            return yol.read_text(encoding="utf-8"), __version__
        except OSError:
            return None
    return None


def kimi_kaynagini_yenile(ad: str, klasor: pathlib.Path, komut: str | None) -> tuple[bool | None, str]:
    """Kimi'nin kayıtlı kaynak klasöründe beceri dosyasını ve sürümü yeniler. Yalnızca iki dosya değişir:
    skills/<ad>/SKILL.md ve kimi.plugin.json içindeki version. Kimi'nin kurulu kopyasına dokunulmaz."""
    guncel = _guncel_beceri(ad, komut)
    if not guncel:
        return None, _(f"kurulu {ad} paketinin beceri dosyası bulunamadı",
                       f"the skill file of the installed {ad} package was not found")
    metin, surum = guncel
    bildirim = klasor / "kimi.plugin.json"
    try:
        veri = json.loads(bildirim.read_text(encoding="utf-8"))
        if not isinstance(veri, dict):
            raise ValueError
        simdi = str(veri.get("version") or "")
        if simdi and _kiyas(surum, simdi) <= 0:
            return None, _(f"kaynak klasör zaten {simdi}", f"the source folder is already at {simdi}")
        for yol, icerik in ((klasor / "skills" / ad / "SKILL.md", metin),
                            (bildirim, json.dumps({**veri, "version": surum}, ensure_ascii=False, indent=2) + "\n")):
            gecici = yol.with_name(yol.name + ".theaipanel-yeni")
            gecici.write_text(icerik, encoding="utf-8")
            os.replace(gecici, yol)
    except (OSError, ValueError) as e:
        return False, _(f"kaynak klasör yenilenemedi ({klasor}): {e}",
                        f"could not refresh the source folder ({klasor}): {e}")
    return True, _(f"kaynak klasör {surum} oldu ({klasor})", f"the source folder is now at {surum} ({klasor})")


def elle_kalanlar(yeni: dict | None = None, agy_elle: dict[str, str] | None = None,
                  kimi_adimli: set[str] | None = None) -> list[str]:
    """Bu komutun güncelleyemediği kurulumlar ve ne yapılacağı. yeni: PyPI'daki sürümler (güncel olan Kimi eklentisi
    için satır yazılmaz); agy_elle: bu komutun yenileyemediği Antigravity kurulumları ({ad: neden}); kimi_adimli:
    kaynak klasörü bu çalıştırmada yenilenecek Kimi eklentileri (onlar için satır yazılmaz, adım ve kapanış söyler)."""
    from . import vscode
    satirlar = []
    kimi = kimi_masaustu_eklentileri()
    kimi_kaynak = kimi_kaynaklari()
    claude_hesap = claude_hesap_eklentileri()

    def var_mi(kosul) -> bool:
        try:
            return bool(kosul())
        except OSError:
            return False
    for ad in AILE:
        if ad in (agy_elle or {}):
            adres = (f"https://github.com/Ahmopasha/theaipanel/tree/main/"
                     f"{'plugin' if ad == 'theaipanel' else 'plugin-workers'}")
            satirlar.append(_(f"Antigravity ({ad}): {agy_elle[ad]}; `agy plugin install {adres}` ile yeniden kurun",
                              f"Antigravity ({ad}): {agy_elle[ad]}; install it again with `agy plugin install "
                              f"{adres}`"))
        hesap = claude_hesap.get(ad)
        son = ((yeni or {}).get(ad) or {}).get("surum")
        if hesap is not None and not (hesap[1] and son and _kiyas(hesap[1], son) >= 0):
            satirlar.append(_(
                f"Claude hesabınızdaki eklenti ({ad}, bu bilgisayardaki kopya {hesap[1] or '?'}): Claude bunu "
                f"kaynağından kendisi günceller, bu komut yenileyemez. Beklemeden almak için Claude uygulamasında "
                f"Plugins sayfasında pazarın Check for updates seçeneğini kullanın; terminaldeki Claude Code yeni "
                f"sürümü bir sonraki açılışında indirir.",
                f"The plugin on your Claude account ({ad}, the copy on this computer is {hesap[1] or '?'}): Claude "
                f"updates it from its source itself; this command cannot refresh it. To get it without waiting, use "
                f"the marketplace's Check for updates on the Plugins page of the Claude app; Claude Code in the "
                f"terminal downloads the new version the next time it starts."))
        if ad in kimi and ad not in (kimi_adimli or set()):
            son = ((yeni or {}).get(ad) or {}).get("surum")
            kaynak_surumu = (kimi_kaynak.get(ad) or (None, None))[1]
            if kimi[ad] and son and _kiyas(kimi[ad], son) >= 0:
                pass                                    # Kimi'deki eklenti güncel
            elif kaynak_surumu and kimi[ad] and _kiyas(kimi[ad], kaynak_surumu) < 0:
                satirlar.append(_(
                    f"Kimi masaüstü ({ad}, şu an {kimi[ad]}): {kaynak_surumu} sürümü hazır; Kimi'de Plugins → "
                    f"Personal sekmesinde Update'e basın (Kimi'de bunu yapan bir komut yok)",
                    f"Kimi desktop ({ad}, now {kimi[ad]}): version {kaynak_surumu} is ready; press Update on "
                    f"Plugins → Personal in Kimi (Kimi has no command for this)"))
            elif ad not in kimi_kaynak:
                satirlar.append(_(
                    f"Kimi masaüstü ({ad}, şu an {kimi[ad] or '?'}): Kimi'nin eklentiyi kaydettiği kaynak klasör "
                    f"bulunamadı, bu komut yenileyemez. Kimi'ye bir kez \"github.com/Ahmopasha/theaipanel deposunu "
                    f"eklentiye çevirip kişisel pazarıma kaydet\" deyin, sonra Plugins → Personal sekmesinde "
                    f"Update'e basın; sonraki güncellemelerde kaynak klasörü bu komut yeniler. Eskiyen yalnızca "
                    f"beceri metnidir: eklenti kurulu {ad} komutunu çağırdığından programın kendisi günceldir.",
                    f"Kimi desktop ({ad}, now {kimi[ad] or '?'}): the source folder Kimi registered the plugin from "
                    f"was not found, so this command cannot refresh it. Tell Kimi once \"convert the "
                    f"github.com/Ahmopasha/theaipanel repository into a plugin and register it in my personal "
                    f"market\", then press Update on Plugins → Personal; on later updates this command refreshes "
                    f"the source folder. Only the skill text ages: the plugin calls the installed {ad} command, so "
                    f"the program itself is current."))
        kimi_code = kimi_code_eklentisi(ad)
        son = ((yeni or {}).get(ad) or {}).get("surum")
        if kimi_code is not None and not (kimi_code[1] and son and _kiyas(kimi_code[1], son) >= 0):
            klasor = "plugin" if ad == "theaipanel" else "plugin-workers"
            satirlar.append(_(
                f"Kimi Code eklentisi ({ad}, şu an {kimi_code[1] or '?'}): Kimi Code'da eklentiyi güncelleyen bir "
                f"komut yok; bir oturumda yeniden kurun: /plugins install https://github.com/Ahmopasha/theaipanel/"
                f"tree/main/{klasor}",
                f"Kimi Code plugin ({ad}, now {kimi_code[1] or '?'}): Kimi Code has no command that updates a "
                f"plugin; install it again in a session: /plugins install https://github.com/Ahmopasha/theaipanel/"
                f"tree/main/{klasor}"))
        if var_mi(lambda a=ad: vscode.eklenti_kurulumlari(a)):
            satirlar.append(_(f"VS Code sohbet eklentisi ({ad}): Uzantılar görünümünde Agent Plugins altından "
                              f"güncelleyin",
                              f"VS Code chat plugin ({ad}): update it under Agent Plugins in the Extensions view"))
        if var_mi(lambda a=ad: any((ev() / ".vscode" / "extensions").glob(f"ahmopasha.{a}-*"))):
            satirlar.append(_(f"VS Code uzantısı ({ad}): Marketplace'ten kendiliğinden güncellenir; hemen istemiyorsanız "
                              f"bir şey yapmanız gerekmez",
                              f"VS Code extension ({ad}): updates itself from the Marketplace; nothing to do"))
    return satirlar


# --- akış ---------------------------------------------------------------------------------------------------------------

def _daki(arac: str) -> str:
    """'Claude Code' → "Claude Code'daki", 'Codex' → "Codex'teki" (Türkçe ek ünsüze göre değişir)."""
    return f"{arac}'teki" if arac == "Codex" else f"{arac}'daki"


def _agy_komutu(agy: str, ad: str, simdi: str | None) -> tuple[list[str] | None, str]:
    """Antigravity adımının komutu, önceki adımlar bittikten sonra kurulur: kaynak klasör o anda en yeni olandır.
    Kaynak Antigravity'dekinden yeni değilse adım atlanır (pazar yerinde henüz yeni sürüm yoktur)."""
    kaynak = yerel_eklenti_kaynagi(ad)
    if not kaynak:
        return None, _("Claude Code'da ya da Codex'te eklentinin kopyası bulunamadı",
                       "no copy of the plugin was found in Claude Code or Codex")
    surum, klasor, arac = kaynak
    if simdi and _kiyas(surum, simdi) <= 0:
        return None, _(f"{_daki(arac)} kopya daha yeni değil ({surum}); pazar yerinde henüz yeni sürüm yok",
                       f"the copy in {arac} is not newer ({surum}); the marketplace has no newer version yet")
    return [agy, "plugin", "install", str(klasor)], ""


def _onay(soru: str, girdi) -> bool:
    try:
        return girdi(soru).strip().lower() in ("e", "evet", "y", "yes")
    except EOFError:
        return False


def calistir(cfg: dict, *, sadece_bak: bool = False, evet: bool = False, girdi=input, out=print,
             calistir_komut=_calistir, getir: Callable[[str], bytes] | None = None) -> int:
    pipx = pipx_bul()
    okunamadi = None        # pipx var ama listesi okunamadı: "kurulu değil" denmez, sürümler bilinmiyor denir
    try:
        kurulu = pipx_kurulumlari(pipx, calistir_komut)
    except PipxOkunamadi as e:
        kurulu, okunamadi = {}, str(e)
    yeni = {ad: pypi_bilgisi(ad, getir) for ad in AILE}

    out(_("Pazar yerimizdeki araçlar (kurulu → PyPI'daki en yeni):",
          "Tools from our marketplace (installed → newest on PyPI):"))
    adimlar: list[Adim] = []
    uyarilar: list[str] = []
    panel_son = (yeni.get("theaipanel") or {}).get("surum")
    for ad in AILE:
        son = (yeni.get(ad) or {}).get("surum")
        son_metin = son or _("bilinmiyor (PyPI okunamadı)", "unknown (could not read PyPI)")
        if ad in kurulu:
            simdi, ic = kurulu[ad]["surum"], kurulu[ad].get("panel_surumu")
            gerek = (not son or _kiyas(simdi, son) < 0
                     or bool(ic and panel_son and _kiyas(ic, panel_son) < 0))
            if not gerek:
                durum = _("güncel", "up to date")
            elif son:
                durum = _("güncellenecek", "will be updated")
            else:
                durum = _("pipx'e sorulacak", "pipx will check")
            ek = _(f" (içindeki theaipanel {ic})", f" (its theaipanel {ic})") if ic else ""
            out(f"  {ad:<13} {simdi} → {son_metin}  [{durum}]{ek}")
            if gerek:
                argv = [pipx, "upgrade", ad]
                if ad != "theaipanel":
                    # Kendi ortamındaki theaipanel de güncellensin; aralık theaiworkers'ın bağımlılığından gelir.
                    argv.append("--pip-args=--upgrade-strategy=eager")
                adimlar.append(Adim(f"pipx upgrade {ad}", argv, PIPX_SURESI))
        elif okunamadi:
            out(f"  {ad:<13} " + _(f"kurulu sürüm bilinmiyor → {son_metin}", f"installed version unknown → {son_metin}"))
        elif _pipx_disi(ad):
            out(f"  {ad:<13} " + _(f"pipx ile kurulmamış; kurduğunuz yolla güncelleyin (ör. pip install -U {ad})",
                                   f"not installed with pipx; update it the way you installed it "
                                   f"(e.g. pip install -U {ad})"))
        # Hiç kurulu değilse satır yazılmaz: kullanıcı onu kullanmıyor.

    if okunamadi:
        uyarilar.append(_(
            f"pipx kurulumları okunamadı ({okunamadi}). Bu, araçların kurulu olmadığı anlamına gelmez: kurulu "
            f"sürümler bilinmiyor ve pipx'teki paketler bu çalıştırmada güncellenmeyecek. `pipx list` komutunu "
            f"kendiniz çalıştırıp hatayı görün; düzelince yeniden deneyin.",
            f"Could not read the pipx installs ({okunamadi}). This does not mean the tools are missing: the "
            f"installed versions are unknown and the pipx packages will not be updated in this run. Run "
            f"`pipx list` yourself to see the error, then try again."))

    # Uyum: theaiworkers'ın en yeni sürümünün istediği theaipanel aralığı.
    isciler = yeni.get("theaiworkers")
    if "theaiworkers" in kurulu and isciler and panel_son:
        aralik = bagimlilik_araligi(isciler["gerekenler"], "theaipanel")
        if aralik and not aralikta_mi(panel_son, aralik):
            uyarilar.append(_(
                f"theaiworkers {isciler['surum']} theaipanel {aralik} istiyor; PyPI'daki theaipanel {panel_son}. "
                f"theaiworkers kendi ortamında uygun sürümü kullanır; ayrı kurulu theaipanel komutu farklı sürümde "
                f"kalabilir.",
                f"theaiworkers {isciler['surum']} wants theaipanel {aralik}; PyPI has theaipanel {panel_son}. "
                f"theaiworkers uses a matching version in its own environment; the separate theaipanel command may "
                f"stay at another version."))
    if not pipx and not any(_pipx_disi(ad) for ad in AILE):
        out("  " + _("pipx bulunamadı ve araçlarımızdan hiçbiri PATH'te değil.",
                     "pipx was not found and none of our tools is on PATH."))

    def eski_mi(surum: str | None, ad: str) -> bool:
        son = (yeni.get(ad) or {}).get("surum")
        return not surum or not son or _kiyas(surum, son) < 0

    claude = bin_bul("claude", cfg)
    claude_eski = {k: s for k, s in claude_eklentileri().items() if eski_mi(s, k.split("@", 1)[0])}
    if claude_eski:
        if claude:
            for pazar in sorted({k.split("@", 1)[1] for k in claude_eski}):
                adimlar.append(Adim(_(f"Claude Code: pazar yerini yenile ({pazar})",
                                      f"Claude Code: refresh the marketplace ({pazar})"),
                                    [claude, "plugin", "marketplace", "update", pazar]))
            for k, s in claude_eski.items():
                adimlar.append(Adim(_(f"Claude Code: eklentiyi güncelle ({k}, şu an {s or '?'})",
                                      f"Claude Code: update the plugin ({k}, now {s or '?'})"),
                                    [claude, "plugin", "update", k]))
        else:
            uyarilar.append(_("Claude Code eklentisi eski ama claude komutu bulunamadı; oturumda "
                              "/plugin marketplace update ile güncelleyin.",
                              "A Claude Code plugin is out of date but the claude command was not found; update it in "
                              "a session with /plugin marketplace update."))
    codex = bin_bul("codex", cfg)
    codex_eski = {k: s for k, s in codex_eklentileri().items() if eski_mi(s, k.split("@", 1)[0])}
    if codex_eski:
        if codex:
            for pazar in sorted({k.split("@", 1)[1] for k in codex_eski}):
                surumler = ", ".join(f"{k} {s or '?'}" for k, s in codex_eski.items() if k.endswith("@" + pazar))
                adimlar.append(Adim(_(f"Codex: pazar yerini ve kurulu eklentiyi yenile ({pazar}; şu an {surumler})",
                                      f"Codex: refresh the marketplace and the installed plugin ({pazar}; now "
                                      f"{surumler})"),
                                    [codex, "plugin", "marketplace", "upgrade", pazar]))
        else:
            uyarilar.append(_("Codex eklentisi eski ama codex komutu bulunamadı; codex plugin marketplace upgrade "
                              "ile güncelleyin.",
                              "A Codex plugin is out of date but the codex command was not found; update it with "
                              "codex plugin marketplace upgrade."))

    # Antigravity: eklenti, Claude Code'un ya da Codex'in (yukarıdaki adımlarla yenilenen) kopyasından yeniden kurulur.
    agy = bin_bul("agy", cfg)
    agy_elle: dict[str, str] = {}
    for ad, simdi in antigravity_eklentileri().items():
        kaynak = yerel_eklenti_kaynagi(ad)
        if not (eski_mi(simdi, ad) or (kaynak and _kiyas(simdi or "0", kaynak[0]) < 0)):
            continue
        if not agy:
            agy_elle[ad] = _("eklenti eski olabilir ama agy komutu bulunamadı",
                             "the plugin may be out of date but the agy command was not found")
        elif not kaynak:
            agy_elle[ad] = _("Claude Code'da ya da Codex'te eklentinin kopyası yok, bu komut yenileyemez",
                             "there is no copy of the plugin in Claude Code or Codex, so this command cannot "
                             "refresh it")
        else:
            adimlar.append(Adim(_(f"Antigravity: eklentiyi {_daki(kaynak[2])} güncel kopyadan yeniden kur ({ad}, şu an "
                                  f"{simdi or '?'}); başka eklentilere dokunulmaz",
                                  f"Antigravity: install the plugin again from the current copy in {kaynak[2]} ({ad}, "
                                  f"now {simdi or '?'}); other plugins are left alone"),
                                [agy, "plugin", "install"],
                                hazirla=lambda a=ad, s=simdi: _agy_komutu(agy, a, s)))

    paket_adimi = {a.argv[2] for a in adimlar if a.argv[1:2] == ["upgrade"]}
    tum_kopyalar = beceri_kopyalari()
    eski_kopyalar = beceri_kopyalari(kurulu)
    for ad, araclar in tum_kopyalar.items():
        if ad not in paket_adimi:
            araclar = eski_kopyalar.get(ad, [])     # paket güncellenmeyecekse yalnızca eski kopyalar tazelenir
        if not araclar:
            continue
        komut = (kurulu.get(ad) or {}).get("komut") or _pipx_disi(ad)
        if not komut:
            continue
        adlar = ", ".join(MARKA[a] for a in araclar)
        adimlar.append(Adim(_(f"{ad}: integrate ile kopyalanmış beceri dosyalarını tazele ({adlar})",
                              f"{ad}: refresh the skill files integrate copied ({adlar})"),
                            [komut, "integrate", "--skill-only", "--force", "--tools", ",".join(araclar)]))

    # Kimi masaüstü: kayıtlı kaynak klasör yenilenir (paketler güncellendikten sonra); Update düğmesi kullanıcıda.
    kimi_adimli: set[str] = set()
    kimi_kurulu = kimi_masaustu_eklentileri()
    for ad, (klasor, kaynak_surumu) in kimi_kaynaklari().items():
        komut = (kurulu.get(ad) or {}).get("komut")
        eldeki = (kurulu.get(ad) or {}).get("surum")
        if not (eski_mi(kaynak_surumu, ad) or (eldeki and _kiyas(kaynak_surumu or "0", eldeki) < 0)):
            continue
        if not komut and ad != "theaipanel":
            continue
        kimi_adimli.add(ad)
        adimlar.append(Adim(_(f"Kimi masaüstü: eklentinin kayıtlı kaynak klasörünü yenile ({ad}; kaynak şu an "
                              f"{kaynak_surumu or '?'}, Kimi'de kurulu {kimi_kurulu.get(ad) or '?'}); kurulu kopyaya "
                              f"dokunulmaz, sonra Kimi'de Update'e siz basarsınız",
                              f"Kimi desktop: refresh the plugin's registered source folder ({ad}; source now "
                              f"{kaynak_surumu or '?'}, installed in Kimi {kimi_kurulu.get(ad) or '?'}); the "
                              f"installed copy is left alone, then you press Update in Kimi"),
                            [], yap=lambda a=ad, k=klasor, c=komut: kimi_kaynagini_yenile(a, k, c)))

    if adimlar:
        out("\n" + _("Yapılacaklar:", "Steps:"))
        for a in adimlar:
            out(f"  - {a.aciklama}")
    for u in uyarilar:
        out("\n" + _("Uyarı: ", "Warning: ") + u)
    elle = elle_kalanlar(yeni, agy_elle, kimi_adimli)
    if elle:
        out("\n" + _("Bu komutun güncelleyemedikleri:", "What this command cannot update:"))
        for satir in elle:
            out(f"  - {satir}")

    if not adimlar:
        if okunamadi:
            out("\n" + _("pipx okunamadığı için paketler denetlenemedi; başka yapılacak bir şey yok.",
                          "The packages could not be checked because pipx could not be read; nothing else to do."))
            return 1
        out("\n" + _("Yapılacak bir şey yok.", "Nothing to do."))
        return 0
    if sadece_bak:
        out("\n" + _("(--check: hiçbir şey değiştirilmedi)", "(--check: nothing was changed)"))
        return 0
    if not evet and not _onay("\n" + _("Güncellensin mi? [e/H]: ", "Update now? [y/N]: "), girdi):
        out(_("Vazgeçildi; hiçbir şey değiştirilmedi.", "Cancelled; nothing was changed."))
        return 0

    hata = bool(okunamadi)
    kimi_bekleyen = False       # kaynak klasör yenilendi: kullanıcı Kimi'de Update'e basmalı
    for a in adimlar:
        out(_(f"• {a.aciklama} ...", f"• {a.aciklama} ..."))
        if a.yap:
            sonuc, ileti = a.yap()
            if sonuc is None:
                out("  " + _(f"atlandı: {ileti}", f"skipped: {ileti}"))
            elif sonuc:
                kimi_bekleyen = True
                out("  " + _(f"tamam: {ileti}", f"done: {ileti}"))
            else:
                hata = True
                out("  " + _(f"YAPILAMADI: {ileti}", f"FAILED: {ileti}"))
            continue
        argv = a.argv
        if a.hazirla:
            argv, neden = a.hazirla()
            if argv is None:
                out("  " + _(f"atlandı: {neden}", f"skipped: {neden}"))
                continue
        kod, cikti, hata_ciktisi = calistir_komut(argv, a.sure)
        if kod == 0:
            out("  " + _("tamam", "done"))
        else:
            hata = True
            ayrinti = "\n".join(x for x in (cikti, hata_ciktisi) if x)[-400:]
            out("  " + _(f"YAPILAMADI (çıkış {kod}): {ayrinti}", f"FAILED (exit {kod}): {ayrinti}"))

    out("\n" + _("Şimdi kurulu:", "Installed now:"))
    try:
        son = pipx_kurulumlari(pipx, calistir_komut)
    except PipxOkunamadi as e:
        son, hata = {}, True
        out("  " + _(f"pipx kurulumları okunamadı ({e}); kurulu sürümler bilinmiyor.",
                     f"could not read the pipx installs ({e}); installed versions are unknown."))
    if son:
        for ad, k in son.items():
            ek = _(f" (içindeki theaipanel {k['panel_surumu']})", f" (its theaipanel {k['panel_surumu']})") \
                if k.get("panel_surumu") else ""
            out(f"  {ad:<13} {k['surum']}{ek}")
    for marka, eklentiler in (("Claude Code", claude_eklentileri()), ("Codex", codex_eklentileri()),
                              ("Antigravity", antigravity_eklentileri())):
        for anahtar, surum in eklentiler.items():
            out(_(f"  {marka} eklentisi {anahtar}: {surum or '?'}", f"  {marka} plugin {anahtar}: {surum or '?'}"))
    for ad, (_yer, surum) in claude_hesap_eklentileri().items():
        out(_(f"  Claude hesabınızdaki eklenti {ad}: {surum or '?'} (Claude kendisi günceller)",
              f"  Plugin on your Claude account {ad}: {surum or '?'} (Claude updates it itself)"))
    out("\n" + _("Sizde kalan: açık ajan oturumlarını (Claude Code, Codex, Antigravity, Kimi, VS Code sohbeti) ve "
                 "açıksa `theaipanel ui`'ı kapatıp yeniden açın; çalışan MCP sunucuları eski sürümle çalışmaya "
                 "devam eder.",
                 "Left to you: close and reopen open agent sessions (Claude Code, Codex, Antigravity, Kimi, VS Code "
                 "chat) and `theaipanel ui` if it is running; running MCP servers keep the old version."))
    if kimi_bekleyen:
        out(_("Kimi masaüstü: Plugins → Personal sekmesinde eklentinin yanındaki Update'e basın; yeni sürüm o zaman "
              "kurulur (Kimi'de bunu yapan bir komut yok).",
              "Kimi desktop: press Update next to the plugin on Plugins → Personal; the new version is installed "
              "then (Kimi has no command for this)."))
    if sys.platform == "win32" and any("pipx upgrade" in a.aciklama for a in adimlar):
        out(_("Windows: çalışan bir theaipanel süreci varsa pipx dosyaları değiştiremeyebilir; önce kapatın.",
              "Windows: pipx may fail to replace files while a theaipanel process runs; close it first."))
    return 1 if hata else 0
