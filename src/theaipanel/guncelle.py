"""`theaipanel update` (ve `theaiworkers update`): pazar yerimizdeki (`ahmopasha`) araçları tek komutla günceller.

Sıra: önce bulur ve gösterir, tek onay ister, sonra yalnızca bizim araçlarımızı günceller:

1. Python paketleri (pipx): `pipx upgrade theaipanel`, `pipx upgrade theaiworkers`. `pipx upgrade-all` kullanılmaz;
   başka programlara dokunulmaz. theaiworkers kendi ortamındaki theaipanel'i de getirir (`--upgrade-strategy eager`),
   theaiworkers'ın istediği sürüm aralığı içinde kalarak.
2. Claude Code eklentileri: kurulu anahtar neyse (`theaipanel@ahmopasha`, eski kurulumlarda `theaipanel@theaipanel`)
   o pazar yeri yenilenir ve eklenti güncellenir. Codex'te pazar yeri yenilenir.
3. `integrate` ile kopyalanmış beceri dosyaları yeni sürümün komutuyla tazelenir (`integrate --skill-only --force`).

Yapamadıklarını (Antigravity, Kimi masaüstü, VS Code) ve sonrasında kullanıcıya kalanları (ajan oturumlarını yeniden
başlatmak) sonunda söyler. Yeni sürümü PyPI'ın herkese açık sürüm bilgisinden okur (yalnızca paket adı gider);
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


def elle_kalanlar() -> list[str]:
    """Bu komutun güncelleyemediği kurulumlar ve ne yapılacağı."""
    from . import vscode
    satirlar = []

    def var_mi(kosul) -> bool:
        try:
            return bool(kosul())
        except OSError:
            return False
    for ad in AILE:
        if var_mi(lambda a=ad: (ev() / ".gemini" / "config" / "plugins" / a).is_dir()):
            satirlar.append(_(f"Antigravity ({ad}): eklentiyi Claude Code'dan aldıysanız `agy plugin import claude` "
                              f"ile yeniden alın",
                              f"Antigravity ({ad}): if you imported the plugin from Claude Code, run "
                              f"`agy plugin import claude` again"))
        kimi = ev().joinpath("Library", "Application Support", "kimi-desktop", "daimon-share", "daimon", "runtime",
                             "kimi-code", "home", "plugins", "managed")
        if var_mi(lambda a=ad: any(kimi.glob(f"{a}@*"))):
            satirlar.append(_(f"Kimi masaüstü ({ad}): Plugins sayfasından güncelleyin",
                              f"Kimi desktop ({ad}): update it on the Plugins page"))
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
                adimlar.append(Adim(_(f"Codex: pazar yerini yenile ({pazar}; şu an {surumler}); eklenti yeni oturumda "
                                      f"yeni sürümle açılır",
                                      f"Codex: refresh the marketplace ({pazar}; now {surumler}); the plugin opens "
                                      f"with the new version in a new session"),
                                    [codex, "plugin", "marketplace", "upgrade", pazar]))
        else:
            uyarilar.append(_("Codex eklentisi eski ama codex komutu bulunamadı; codex plugin marketplace upgrade "
                              "ile güncelleyin.",
                              "A Codex plugin is out of date but the codex command was not found; update it with "
                              "codex plugin marketplace upgrade."))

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

    if adimlar:
        out("\n" + _("Yapılacaklar:", "Steps:"))
        for a in adimlar:
            out(f"  - {a.aciklama}")
    for u in uyarilar:
        out("\n" + _("Uyarı: ", "Warning: ") + u)
    elle = elle_kalanlar()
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
    for a in adimlar:
        out(_(f"• {a.aciklama} ...", f"• {a.aciklama} ..."))
        kod, cikti, hata_ciktisi = calistir_komut(a.argv, a.sure)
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
    for marka, eklentiler in (("Claude Code", claude_eklentileri()), ("Codex", codex_eklentileri())):
        for anahtar, surum in eklentiler.items():
            out(_(f"  {marka} eklentisi {anahtar}: {surum or '?'}", f"  {marka} plugin {anahtar}: {surum or '?'}"))
    out("\n" + _("Sizde kalan: açık ajan oturumlarını (Claude Code, Codex, Antigravity, Kimi, VS Code sohbeti) ve "
                 "açıksa `theaipanel ui`'ı kapatıp yeniden açın; çalışan MCP sunucuları eski sürümle çalışmaya "
                 "devam eder.",
                 "Left to you: close and reopen open agent sessions (Claude Code, Codex, Antigravity, Kimi, VS Code "
                 "chat) and `theaipanel ui` if it is running; running MCP servers keep the old version."))
    if sys.platform == "win32" and any("pipx upgrade" in a.aciklama for a in adimlar):
        out(_("Windows: çalışan bir theaipanel süreci varsa pipx dosyaları değiştiremeyebilir; önce kapatın.",
              "Windows: pipx may fail to replace files while a theaipanel process runs; close it first."))
    return 1 if hata else 0
