"""`theaipanel integrate`: paneli ajan araçlarına (Claude Code, Codex, Antigravity, Kimi Code) bağlar.

Her araç için iki parça: beceri dosyası (SKILL.md, aracın beceri klasörüne) ve MCP sunucusu kaydı (`theaipanel mcp`).
MCP kaydı mümkünse aracın kendi komutuyla yapılır (`claude mcp add`, `codex mcp add`, `agy mcp add`); komutu
olmayan Kimi Code'da `~/.kimi-code/mcp.json` dosyasına eklenir. Değişen her yapılandırma dosyasının önce zaman
damgalı bir yedeği alınır; `--force` ile silinip yeniden eklenen kayıt başarısız olursa yedek geri yüklenir. Sembolik
bağlantı olan yapılandırma dosyalarına dokunulmaz. Hiçbir anahtar ya da kimlik bilgisi yazılmaz.

KURAL: her araç kendi beceri klasörünü kullanır; iki araç aynı klasörü paylaşmaz (paylaşan klasöre yazılmaz, testler
de denetler). Ortak `~/.agents/skills` klasörüne yazılmaz: Codex ve Kimi onu kendi klasörlerinin yanında okur,
oradaki bir kopya iki araçta birden (Codex'te kendi kopyasıyla iki kez) görünürdü. Eski sürümlerin oraya yazdığı
kopya bulunursa Codex'in ve Kimi'nin kendi klasörlerine taşınır.
Konumlar (2026-12): Claude Code ~/.claude/skills ($CLAUDE_CONFIG_DIR değil, ev); Codex $CODEX_HOME/skills
(~/.codex/skills; Codex 0.177 ikili dosyasında "codex-home-skills" kökü); Antigravity ~/.gemini/config/skills;
Kimi $KIMI_CODE_HOME/skills (~/.kimi-code/skills; Kimi belgesi). Kimi MCP ~/.kimi-code/mcp.json.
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
import time

from . import config
from .dil import _

ARAC_SIRASI = ("claude", "codex", "agy", "kimi")          # beceri + MCP kaydı alan araçlar
VSCODE = "vscode"                                           # yalnız MCP kaydı (beceri pazar yeri eklentisiyle gelir)
TUM_ARACLAR = ARAC_SIRASI + (VSCODE,)
MARKA = {"claude": "Claude Code", "codex": "Codex", "agy": "Antigravity", "kimi": "Kimi Code", VSCODE: "VS Code"}
SUNUCU_ADI = "theaipanel"


@dataclasses.dataclass(frozen=True)
class Urun:
    """integrate/uninstall/doctor'ın kurduğu ürün. Panel ve kardeş ürün (theaiworkers) aynı kodu bu kayıtla kullanır:
    ad hem komutun, hem MCP sunucu kaydının, hem de beceri klasörünün adıdır."""
    ad: str
    beceri_dosyasi: object          # () -> pathlib.Path: paketteki SKILL.md
    pazar_eklentisi: str = ""       # pazar yerindeki eklenti adı (kaldırma ipucu için)
    eski_ortak: bool = False        # 0.10.0 öncesi ortak ~/.agents/skills kopyası (yalnız panel)

    @property
    def yedek_oneki(self) -> str:
        return self.ad


PANEL = Urun("theaipanel", lambda: config.DATA_DIR / "beceri" / "SKILL.md", "theaipanel", eski_ortak=True)
CODEX_SURESI = 900          # sn: kullanıcının kapı sorusunu yanıtlaması zaman alır
KIMI_SURESI_MS = 900_000


def ev() -> pathlib.Path:
    return pathlib.Path(os.path.expanduser("~"))


def kimi_kok() -> pathlib.Path:
    kok = os.environ.get("KIMI_CODE_HOME")
    return pathlib.Path(kok).expanduser() if kok else ev() / ".kimi-code"


def codex_kok() -> pathlib.Path:
    kok = os.environ.get("CODEX_HOME")
    return pathlib.Path(kok).expanduser() if kok else ev() / ".codex"


def beceri_klasoru(arac: str) -> pathlib.Path:
    """Aracın kendine ait beceri klasörü (KURAL: araçlar arasında ortak değil)."""
    return {"claude": ev() / ".claude" / "skills", "codex": codex_kok() / "skills",
            "agy": ev() / ".gemini" / "config" / "skills", "kimi": kimi_kok() / "skills"}[arac]


def eski_ortak_klasor() -> pathlib.Path:
    """0.10.0'dan önce Codex ve Kimi için yazılan ortak klasör (artık yazılmaz; bulunursa taşınır)."""
    return ev() / ".agents" / "skills"


ESKI_ORTAK_ARACLAR = ("codex", "kimi")


def ortak_klasorler(araclar=ARAC_SIRASI) -> dict[pathlib.Path, list[str]]:
    """Aynı beceri klasörünü gösteren araçlar (ör. CODEX_HOME ile KIMI_CODE_HOME aynıysa). Boşsa kural tutuyor."""
    gruplar: dict[pathlib.Path, list[str]] = {}
    for a in araclar:
        y = beceri_klasoru(a)
        gruplar.setdefault(pathlib.Path(os.path.realpath(y)), []).append(a)
    ortak = {y: g for y, g in gruplar.items() if len(g) > 1}
    if any(beceri_klasoru(a).resolve() == eski_ortak_klasor().resolve() for a in araclar):
        ortak[eski_ortak_klasor()] = [a for a in araclar if beceri_klasoru(a).resolve() == eski_ortak_klasor().resolve()]
    return ortak


def kimi_mcp_dosyasi() -> pathlib.Path:
    return kimi_kok() / "mcp.json"


def claude_ayar_dosyasi() -> pathlib.Path:
    kok = os.environ.get("CLAUDE_CONFIG_DIR")
    return (pathlib.Path(kok).expanduser() if kok else ev()) / ".claude.json"


def agy_ayar_dosyasi() -> pathlib.Path:
    return ev() / ".gemini" / "config" / "mcp_config.json"


def codex_ayar_dosyasi() -> pathlib.Path:
    return codex_kok() / "config.toml"


def beceri_metni(urun: Urun = PANEL) -> str:
    return pathlib.Path(urun.beceri_dosyasi()).read_text(encoding="utf-8")


def beceri_yaz(klasor: pathlib.Path, force: bool, urun: Urun = PANEL) -> tuple[str, str]:
    """klasor/<ürün>/SKILL.md → ("yazildi" | "guncel" | "hata", mesaj). Sembolik bağlantı izlenmez; farklı
    dosyanın üzerine yalnızca force ile yazılır."""
    icerik = beceri_metni(urun)
    hedef = klasor / urun.ad / "SKILL.md"
    if hedef.parent.is_symlink() or hedef.is_symlink():
        return "hata", _(f"yazılmadı: {hedef} ya da klasörü sembolik bağlantı", f"not written: {hedef} or its folder is a symbolic link")
    if hedef.exists() and not force:
        try:
            if hedef.read_text(encoding="utf-8") == icerik:
                return "guncel", _(f"zaten güncel: {hedef}", f"already up to date: {hedef}")
        except (OSError, UnicodeError):
            pass
        return "hata", _(f"farklı bir dosya var: {hedef} (--force ile üzerine yazılır)",
                        f"a different file exists: {hedef} (--force overwrites it)")
    try:
        hedef.parent.mkdir(parents=True, exist_ok=True)
        if force:
            if hedef.exists():
                yedekle(hedef, urun.yedek_oneki)
            from .fs import atomik_yaz_metin
            atomik_yaz_metin(hedef, icerik)
        else:
            with open(hedef, "x", encoding="utf-8") as f:
                f.write(icerik)
    except FileExistsError:
        return "hata", _(f"yazılmadı: {hedef} bu arada oluştu", f"not written: {hedef} appeared meanwhile")
    except OSError as e:
        return "hata", _(f"yazılamadı: {e}", f"could not write: {e}")
    return "yazildi", _(f"yazıldı: {hedef}", f"written: {hedef}")


def panel_komutu(urun: Urun = PANEL) -> str:
    """MCP kaydında kullanılacak mutlak komut yolu (şu an çalışan kurulum; ör. theaipanel ya da theaiworkers)."""
    calisan = pathlib.Path(sys.argv[0])
    if calisan.name.startswith(urun.ad) and calisan.is_file():
        return str(calisan.resolve())
    bulunan = shutil.which(urun.ad)
    if bulunan:
        return str(pathlib.Path(bulunan).resolve())
    raise FileNotFoundError(_(f"{urun.ad} komutu bulunamadı (PATH)", f"the {urun.ad} command was not found (PATH)"))


def _calistir(argv: list[str]) -> tuple[int, str]:
    try:
        from .adapters.base import sirsiz_env
        p = subprocess.run(argv, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, env=sirsiz_env())
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return p.returncode, (p.stdout + p.stderr).strip()


def yedekle(yol: pathlib.Path, onek: str = SUNUCU_ADI) -> pathlib.Path | None:
    """yol → yol.<onek>-YYYYmmdd-HHMMSS[-n].bak (onek: ürün adı); yeni dosya olarak açılır (var olanın ya da
    bağlantının üzerine yazılmaz). Dosya yoksa None."""
    if not yol.is_file():
        return None
    damga = time.strftime("%Y%m%d-%H%M%S")
    for n in range(100):
        hedef = yol.with_name(f"{yol.name}.{onek}-{damga}{'' if n == 0 else f'-{n}'}.bak")
        try:
            _yeni_dosya(hedef, yol.read_bytes(), _izin(yol))
        except FileExistsError:
            continue
        return hedef
    raise OSError(_(f"yedek dosyası oluşturulamadı: {yol}", f"could not create a backup of {yol}"))


def _geri_yukle(yedek: pathlib.Path | None, yol: pathlib.Path) -> None:
    if yedek is not None:
        _yaz_atomik(yol, yedek.read_bytes())


def _izin(yol: pathlib.Path) -> int:
    try:
        return os.stat(yol).st_mode & 0o777
    except OSError:
        return 0o600


def _yeni_dosya(yol: pathlib.Path, veri: bytes, izin: int) -> None:
    """Yeni dosya (var olanın ya da bağlantının üzerine yazmaz); izinler içerik yazılmadan önce verilir."""
    fd = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), izin & 0o600)
    if hasattr(os, "fchmod"):
        os.fchmod(fd, izin)                               # umask'tan bağımsız, içerik yazılmadan önce
    with os.fdopen(fd, "wb") as f:
        f.write(veri)


def _yaz_atomik(yol: pathlib.Path, veri: str | bytes) -> None:
    """Geçici dosyaya yazar ve yerine koyar; eski dosyanın izinleri korunur (yeni dosya 0600)."""
    from .fs import atomik_yaz
    yol.parent.mkdir(parents=True, exist_ok=True)
    atomik_yaz(yol, veri.encode("utf-8") if isinstance(veri, str) else veri, izin=_izin(yol))


def _baglanti_mi(yol: pathlib.Path) -> str | None:
    if yol.is_symlink():
        return _(f"{yol} sembolik bağlantı; dokunulmadı, elle ekleyin", f"{yol} is a symbolic link; left alone, add it by hand")
    return None


def _toml_oku(metin: str):
    """TOML'u ayrıştırır (Python 3.11+). Ayrıştırıcı yoksa None; bozuksa ValueError."""
    try:
        import tomllib
    except ImportError:                                   # Python 3.10
        return None
    return tomllib.loads(metin)


def codex_suresini_ayarla(yol: pathlib.Path, urun: Urun = PANEL) -> str:
    """[mcp_servers.<ürün>] tablosuna tool_timeout_sec ekler (yoksa). Öteki satırlara dokunulmaz."""
    ad = urun.ad
    if _baglanti_mi(yol):
        return "codex: " + _baglanti_mi(yol)
    metin = yol.read_text(encoding="utf-8")
    try:
        ayr = _toml_oku(metin)
    except ValueError as e:
        return _(f"codex: {yol} ayrıştırılamadı ({e}); tool_timeout_sec elle eklenmeli",
                 f"codex: could not parse {yol} ({e}); add tool_timeout_sec by hand")
    if ayr is not None:
        tablo = (ayr.get("mcp_servers") or {}).get(ad)
        if isinstance(tablo, dict) and "tool_timeout_sec" in tablo:
            return _("codex: tool_timeout_sec zaten var", "codex: tool_timeout_sec already set")
    satirlar = metin.splitlines(keepends=True)
    basliklar = [i for i, s in enumerate(satirlar) if re.match(r"\s*\[", s)]
    try:
        bas = next(i for i in basliklar if re.match(rf"\s*\[mcp_servers\.{ad}\]\s*(#.*)?$", satirlar[i]))
    except StopIteration:
        return _("codex: tablo bulunamadı; tool_timeout_sec elle eklenmeli",
                 "codex: table not found; add tool_timeout_sec by hand")
    son = next((i for i in basliklar if i > bas), len(satirlar))
    if any(re.match(r"""\s*["']?tool_timeout_sec["']?\s*=""", s) for s in satirlar[bas + 1:son]):
        return _("codex: tool_timeout_sec zaten var", "codex: tool_timeout_sec already set")
    satirlar.insert(bas + 1, f"tool_timeout_sec = {CODEX_SURESI}\n")
    yeni = "".join(satirlar)
    try:
        _toml_oku(yeni)
    except ValueError:
        return _("codex: ekleme geçerli TOML vermedi; tool_timeout_sec elle eklenmeli",
                 "codex: the edit would not be valid TOML; add tool_timeout_sec by hand")
    if yol.read_text(encoding="utf-8") != metin:          # bu arada Codex ya da kullanıcı yazdı
        return _("codex: ayar dosyası bu arada değişti; tool_timeout_sec eklenmedi, tekrar deneyin",
                 "codex: the config file changed meanwhile; tool_timeout_sec not added, try again")
    yedekle(yol, urun.yedek_oneki)
    _yaz_atomik(yol, yeni)
    return _(f"codex: tool_timeout_sec = {CODEX_SURESI} (karar adımı sorusunu yanıtlamanız için)",
             f"codex: tool_timeout_sec = {CODEX_SURESI} (time to answer the gate question)")


def mcp_kaydet(arac: str, bin_yolu: str | None, komut: str, force: bool, goster: bool,
               urun: Urun = PANEL) -> tuple[bool, list[str]]:
    notlar: list[str] = []
    ad = urun.ad
    if arac == VSCODE:
        from . import vscode
        return vscode.mcp_kaydet(ad, komut, force=force, goster=goster,
                                 yedekle=lambda y: yedekle(y, urun.yedek_oneki), yaz=_yaz_atomik)
    if arac == "kimi":
        yol = kimi_mcp_dosyasi()
        giris = {"command": komut, "args": ["mcp"], "toolTimeoutMs": KIMI_SURESI_MS}
        if goster:
            return True, [_(f"{yol} → mcpServers.{ad} = {json.dumps(giris)}",
                            f"{yol} → mcpServers.{ad} = {json.dumps(giris)}")]
        if _baglanti_mi(yol):
            return False, [_baglanti_mi(yol)]
        try:
            ham = yol.read_bytes() if yol.exists() else None
            veri = json.loads(ham.decode("utf-8")) if ham is not None else {}
        except (OSError, ValueError) as e:
            return False, [_(f"{yol} okunamadı: {e}", f"could not read {yol}: {e}")]
        if not isinstance(veri, dict) or not isinstance(veri.setdefault("mcpServers", {}), dict):
            return False, [_(f"{yol} beklenen biçimde değil", f"{yol} is not in the expected format")]
        if ad in veri["mcpServers"] and not force:
            return True, [_(f"zaten kayıtlı: {yol}", f"already registered: {yol}")]
        veri["mcpServers"][ad] = giris
        if (yol.read_bytes() if yol.exists() else None) != ham:      # bu arada başka biri yazdı
            return False, [_(f"{yol} bu arada değişti; tekrar deneyin", f"{yol} changed meanwhile; try again")]
        yedek = yedekle(yol, urun.yedek_oneki)
        _yaz_atomik(yol, json.dumps(veri, ensure_ascii=False, indent=2) + "\n")
        return True, [_(f"kaydedildi: {yol}", f"registered: {yol}")
                      + (_(f" (yedek: {yedek.name})", f" (backup: {yedek.name})") if yedek else "")]

    if not bin_yolu:
        return False, [_(f"{MARKA[arac]} kurulu değil", f"{MARKA[arac]} is not installed")]
    ekle = {"claude": [bin_yolu, "mcp", "add", "--scope", "user", ad, "--", komut, "mcp"],
            "codex": [bin_yolu, "mcp", "add", ad, "--", komut, "mcp"],
            "agy": [bin_yolu, "mcp", "add", ad, komut, "mcp"]}[arac]
    sil = {"claude": [bin_yolu, "mcp", "remove", "--scope", "user", ad],
           "codex": [bin_yolu, "mcp", "remove", ad], "agy": [bin_yolu, "mcp", "remove", ad]}[arac]
    if goster:
        return True, [" ".join(ekle)]
    if arac == "agy":
        _k, cikti = _calistir([bin_yolu, "mcp", "list"])
        var = re.search(rf"(^|\W){ad}(\W|$)", cikti) is not None
    else:
        var = _calistir([bin_yolu, "mcp", "get", ad])[0] == 0
    yeni_kayit = not var or force
    if not yeni_kayit:
        notlar.append(_("zaten kayıtlı (yenilemek için --force)", "already registered (--force to renew)"))
    else:
        ayar = {"claude": claude_ayar_dosyasi, "codex": codex_ayar_dosyasi, "agy": agy_ayar_dosyasi}[arac]()
        if _baglanti_mi(ayar):
            return False, [_baglanti_mi(ayar)]
        try:
            yedek = yedekle(ayar, urun.yedek_oneki)
        except OSError as e:
            return False, [str(e)]
        if yedek:
            notlar.append(_(f"yedek: {yedek}", f"backup: {yedek}"))
        if var:
            _calistir(sil)
        kod, cikti = _calistir(ekle)
        if kod != 0:
            geri = ""
            if var and yedek:                              # eski kayıt silindi, yenisi eklenemedi: geri al
                try:
                    _geri_yukle(yedek, ayar)
                    geri = _(" Eski yapılandırma yedekten geri yüklendi.", " The old configuration was restored from the backup.")
                except OSError as e:
                    geri = _(f" Geri yükleme başarısız ({e}); yedek: {yedek}", f" Restore failed ({e}); backup: {yedek}")
            return False, [_(f"kayıt başarısız: {cikti[-300:]}", f"registration failed: {cikti[-300:]}") + geri]
        notlar.append(_("kaydedildi: ", "registered: ") + " ".join(ekle[1:]))
    if arac == "codex" and yeni_kayit:
        try:
            notlar.append(codex_suresini_ayarla(codex_ayar_dosyasi(), urun))
        except OSError as e:
            notlar.append(_(f"codex: ayar dosyası okunamadı: {e}", f"codex: could not read the config file: {e}"))
    return True, notlar


def bin_bul(arac: str, cfg: dict) -> str | None:
    if arac == VSCODE:                     # VS Code bir komutla değil, kayıt dosyasıyla bağlanır
        from . import vscode
        return vscode.MARKA if vscode.kurulu_mu() else None
    yapilandirilan = (cfg.get("bins") or {}).get(arac)
    if isinstance(yapilandirilan, str) and yapilandirilan:
        bulunan = shutil.which(os.path.expanduser(yapilandirilan))
        if bulunan:
            return bulunan
    return shutil.which(arac)


def numarayla_sec(liste: list[str], soru: str, girdi=input, out=print) -> list[str] | None:
    """Numaralı listeden seçim ister ("1,3" ya da "hepsi"). Dönüş: seçilenler (liste sırasıyla) ya da None
    (Enter ile vazgeçildi ya da geçersiz yanıt; ikisinde de nedeni yazılır)."""
    try:
        yanit = girdi(soru + _(' Numaraları virgülle yazın (ör. 1,3) ya da hepsi için "hepsi" yazın. '
                               "Vazgeçmek için yalnızca Enter'a basın: ",
                               ' Type the numbers separated by commas (e.g. 1,3), or "all" for all of them. '
                               "To cancel, just press Enter: ")).strip().lower()
    except EOFError:
        yanit = ""
    if not yanit:
        out(_("Vazgeçildi; hiçbir şey değiştirilmedi.", "Cancelled; nothing was changed."))
        return None
    if yanit in ("hepsi", "all"):
        return list(liste)
    numaralar: set[int] = set()
    for parca in yanit.replace(" ", ",").split(","):
        if not parca:
            continue
        if not parca.isdigit() or not 1 <= int(parca) <= len(liste):
            out(_(f"Geçersiz seçim: {parca}. Hiçbir şey değiştirilmedi.", f"Invalid choice: {parca}. Nothing was changed."))
            return None
        numaralar.add(int(parca))
    return [a for i, a in enumerate(liste, 1) if i in numaralar] or None


def secimi_sor(cfg: dict, girdi=input, out=print, urun: Urun = PANEL) -> list[str] | None:
    """Bulunan ajan araçlarını listeler ve hangilerine kurulacağını sorar; onay olmadan hiçbir şey seçilmez.
    Dönüş: seçilen araçlar ya da None (vazgeçildi, geçersiz yanıt ya da araç yok)."""
    binler = {a: bin_bul(a, cfg) for a in TUM_ARACLAR}
    bulunan = [a for a in TUM_ARACLAR if binler[a]]
    if not bulunan:
        out(_("Bu bilgisayarda desteklenen bir ajan aracı bulunamadı (Claude Code, Codex, Antigravity, Kimi Code).",
              "No supported agent tool was found on this computer (Claude Code, Codex, Antigravity, Kimi Code)."))
        return None
    out(_("Bu bilgisayarda bulunan ajan araçları:", "Agent tools found on this computer:"))
    for i, a in enumerate(bulunan, 1):
        out(f"  {i}. {MARKA[a]}  ({binler[a]})")
    eksik = [MARKA[a] for a in TUM_ARACLAR if not binler[a]]
    if eksik:
        out(_(f"Kurulu değil, listede yok: {', '.join(eksik)}", f"Not installed, not listed: {', '.join(eksik)}"))
    out(_(f"Seçtiğiniz her araca bir beceri dosyası (SKILL.md) ve {urun.ad} MCP kaydı eklenir (VS Code'a yalnız MCP "
          f"kaydı; VS Code'da önerilen yol pazar yeri eklentisidir).",
          f"Each tool you choose gets a skill file (SKILL.md) and the {urun.ad} MCP registration (VS Code gets the MCP "
          f"registration only; the marketplace plugin is the recommended way there)."))
    secilen = numarayla_sec(bulunan, _("Hangilerine kurulsun?", "Install to which?"), girdi, out)
    if not secilen:
        return None
    try:
        onay = girdi(_(f"{', '.join(MARKA[a] for a in secilen)} için kurulsun mu? [e/H]: ",
                       f"Install for {', '.join(MARKA[a] for a in secilen)}? [y/N]: ")).strip().lower()
    except EOFError:
        onay = ""
    if onay not in ("e", "evet", "y", "yes"):
        out(_("Vazgeçildi; hiçbir şey yazılmadı.", "Cancelled; nothing was written."))
        return None
    return secilen


def eski_ortak_kopyayi_tasi(cfg: dict, secilen: list[str], binler: dict, *, force: bool, goster: bool,
                            out=print) -> bool:
    """Eski sürümlerin ~/.agents/skills/theaipanel kopyasını Codex'in ve Kimi'nin kendi klasörlerine taşır: bu kopyayı
    kullanan (seçilen, kurulu ya da MCP kaydı olan) araçlara kendi kopyası yazılır, eskisi Çöp Sepeti'ne gider.
    Dönüş: hata oldu mu."""
    from .kaldir import _bizim_beceri_mi, cope_tasi, mcp_kaydi_var
    eski = eski_ortak_klasor() / SUNUCU_ADI
    if not _bizim_beceri_mi(eski):
        return False
    kullanan = [a for a in ESKI_ORTAK_ARACLAR if a in secilen or binler.get(a) or mcp_kaydi_var(a)]
    out(_(f"Eski ortak beceri kopyası bulundu: {eski}. Kural gereği her araç kendi klasörünü kullanır. Kopya şu "
          f"araçların kendi klasörlerine taşınır: {', '.join(MARKA[a] for a in kullanan) or 'yok'}. Eskisi Çöp "
          "Sepeti'ne gider.",
          f"An old shared skill copy was found: {eski}. By rule each tool uses its own folder; the copy moves to "
          f"the own folder of {', '.join(MARKA[a] for a in kullanan) or 'no tool'} and the old one goes to the Trash."))
    if goster:
        return False
    hata = False
    for a in kullanan:                  # seçilenlere yukarıda yazıldı: "zaten güncel" döner
        durum, mesaj = beceri_yaz(beceri_klasoru(a), force)
        hata |= durum == "hata"
        out(f"  {MARKA[a]} {_('beceri', 'skill')}: {mesaj}")
    if hata:
        out("  " + _("Eski kopya yerinde bırakıldı.", "The old copy was left in place."))
        return True
    try:
        out("  " + _("Eski kopya Çöp Sepeti'ne taşındı: ", "The old copy was moved to the Trash: ") + str(cope_tasi(eski)))
    except OSError as e:
        out("  " + _(f"Eski kopya taşınamadı: {e}", f"Could not move the old copy: {e}"))
        return True
    return False


def calistir(cfg: dict, araclar: list[str] | None, *, beceri: bool = True, mcp: bool = True, force: bool = False,
             goster: bool = False, out=print, urun: Urun = PANEL) -> int:
    binler = {a: bin_bul(a, cfg) for a in TUM_ARACLAR}
    secilen = araclar or [a for a in TUM_ARACLAR if binler[a]]
    if not secilen:
        out(_("Kurulu ajan aracı bulunamadı (claude, codex, agy, kimi). --tools ile seçin.",
              "No agent tool found (claude, codex, agy, kimi). Choose with --tools."))
        return 2
    try:
        komut = panel_komutu(urun)
    except FileNotFoundError as e:
        out(str(e))
        return 2
    if goster:
        out(_("Yapılacaklar (hiçbir şey yazılmadı):", "Planned (nothing was written):"))
    hata = False
    ortak = {a for g in ortak_klasorler().values() for a in g} if beceri else set()
    if ortak:
        out(_("Kural: her ajan aracının beceri klasörü ayrı olmalı. Şu araçlar aynı klasörü gösteriyor, onlara beceri "
              f"yazılmayacak: {', '.join(MARKA[a] for a in ARAC_SIRASI if a in ortak)} (CODEX_HOME ve KIMI_CODE_HOME "
              "ayarlarına bakın).",
              "Rule: each agent tool needs its own skill folder. These tools point to the same folder, so no skill is "
              f"written for them: {', '.join(MARKA[a] for a in ARAC_SIRASI if a in ortak)} (check CODEX_HOME and "
              "KIMI_CODE_HOME)."))
    for arac in secilen:
        out(f"\n{MARKA[arac]}" + ("" if binler[arac] else _(" (kurulu değil)", " (not installed)")))
        if beceri and arac == VSCODE:
            out(f"  {_('beceri', 'skill')}: " + _("VS Code'a yazılmaz; beceri pazar yeri eklentisiyle gelir "
                                                  "(chat.plugins.marketplaces). Araçlar MCP kaydıyla da çalışır.",
                                                  "not written for VS Code; the skill comes with the marketplace "
                                                  "plugin (chat.plugins.marketplaces). The tools also work with the "
                                                  "MCP registration alone."))
        elif beceri:
            klasor = beceri_klasoru(arac)
            if arac in ortak:
                hata = True
                out(f"  {_('beceri', 'skill')}: " + _("yazılmadı (klasör başka bir araçla ortak)",
                                                      "not written (the folder is shared with another tool)"))
            elif goster:
                out(f"  {_('beceri', 'skill')}: {klasor / urun.ad / 'SKILL.md'}")
            else:
                durum, mesaj = beceri_yaz(klasor, force, urun)
                hata |= durum == "hata"
                out(f"  {_('beceri', 'skill')}: {mesaj}")
        if mcp:
            ok, notlar = mcp_kaydet(arac, binler[arac], komut, force, goster, urun)
            hata |= not ok
            for n in notlar:
                out(f"  MCP: {n}")
            if arac == "kimi":
                out("  " + _(f"Not: Kimi Code kullanıcıya MCP üzerinden soru soramıyor (elicitation yok). Onay "
                             f"isteyen adımlar için `{urun.ad} ui` ya da komut satırını kullanın.",
                             f"Note: Kimi Code cannot ask you questions over MCP (no elicitation). Use `{urun.ad} ui` "
                             f"or the command line for the steps that need your approval."))
            if arac == VSCODE and not goster:
                out("  " + _("Not: VS Code'da onaylar sohbetteki soru kartıyla gelir; kart gösterilemezse adım durur, "
                             "tarayıcı açılmaz. Kısıtlı Mod'da (güvenilmeyen klasör) MCP sunucuları çalışmaz.",
                             "Note: in VS Code approvals come as a question card in chat; if the card cannot be shown "
                             "the step stops and no browser opens. MCP servers do not run in Restricted Mode."))
    if beceri and urun.eski_ortak and not set(secilen) & ortak:
        out("")
        hata |= eski_ortak_kopyayi_tasi(cfg, secilen, binler, force=False, goster=goster, out=out)
    if not goster:
        out("\n" + _("Yeni bir oturum açın; araçlar becerileri ve MCP sunucularını oturum başında yükler.",
                     "Open a new session; the tools load skills and MCP servers when a session starts."))
    return 1 if hata else 0
