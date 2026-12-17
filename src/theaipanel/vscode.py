"""VS Code (Copilot sohbeti) ile bağlantı: kurulu mu, eklenti kurulu mu, MCP kayıtları nerede, çift kayıt var mı.

Panel ve TheAIWorkers aynı işlevleri kullanır (ürün adı parametre). Hiçbir işlev kullanıcının VS Code ayarlarına
(settings.json) dokunmaz; yalnız MCP kayıt dosyasında ürünün kendi anahtarı eklenir ya da silinir.

Konumlar (VS Code 1.151, 2026-12):
- Ajan eklentileri (Claude biçimi, `chat.plugins.marketplaces`): `$COPILOT_HOME/installed-plugins/<pazar>/<eklenti>`
  (COPILOT_HOME yoksa ~/.copilot); kurulu listesi `$COPILOT_HOME/config.json` (yorum satırlı JSON).
- Sohbetin ajan sunucusunun (istemci adı `vscode-agent-host`) kullanıcı MCP kayıtları `$COPILOT_HOME/mcp-config.json`
  (`mcpServers`). VS Code profilinin `mcp.json` dosyası (`servers`) ve çalışma alanının `.vscode/mcp.json` dosyası da
  okunabilir; tanılama üçüne de bakar.
- Aynı programı iki farklı adla kaydetmek ikinci süreci açar ve araçlar ikilenir; aynı adla kayıt tek süreç kalır.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import sys

from .dil import _

MARKA = "VS Code"


def ev() -> pathlib.Path:
    return pathlib.Path(os.path.expanduser("~"))


def copilot_kok() -> pathlib.Path:
    kok = os.environ.get("COPILOT_HOME")
    return pathlib.Path(kok).expanduser() if kok else ev() / ".copilot"


def ajan_mcp_dosyasi() -> pathlib.Path:
    """integrate'in yazdığı dosya: Copilot sohbetinin ajan sunucusunun kullanıcı MCP kayıtları."""
    return copilot_kok() / "mcp-config.json"


def kullanici_klasorleri() -> list[pathlib.Path]:
    """VS Code (ve Insiders) kullanıcı klasörleri; yalnız var olanlar."""
    if sys.platform == "darwin":
        taban = ev() / "Library" / "Application Support"
    elif os.name == "nt":
        taban = pathlib.Path(os.environ.get("APPDATA") or ev() / "AppData" / "Roaming")
    else:
        taban = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or ev() / ".config")
    return [taban / ad / "User" for ad in ("Code", "Code - Insiders") if (taban / ad / "User").is_dir()]


def profil_mcp_dosyalari() -> list[pathlib.Path]:
    """Profil düzeyindeki mcp.json dosyaları (varsayılan profil ve adlı profiller)."""
    dosyalar: list[pathlib.Path] = []
    for k in kullanici_klasorleri():
        dosyalar.append(k / "mcp.json")
        try:
            dosyalar += sorted(p / "mcp.json" for p in (k / "profiles").iterdir() if p.is_dir())
        except OSError:
            pass
    return [d for d in dosyalar if d.is_file()]


def kurulu_mu() -> bool:
    """Bu bilgisayarda VS Code var mı (uygulama, `code` komutu ya da kullanıcı klasörü)."""
    if shutil.which("code") or shutil.which("code-insiders"):
        return True
    # Uygulama klasörüne (/Applications) bakılmaz: hiç açılmamış VS Code'un kullanıcı klasörü yoktur, açılmışsa vardır.
    return bool(kullanici_klasorleri()) or copilot_kok().joinpath("installed-plugins").is_dir()


def jsonc_oku(yol: pathlib.Path):
    """JSON (VS Code'un yorumlu biçimi dahil) okur. Yoksa None; okunamaz ya da bozuksa ValueError.

    Yorum ve sondaki virgüller yalnız OKUMAK için atılır; yazarken yorumlu bir dosyaya dokunulmaz (bkz. kaydet)."""
    try:
        metin = yol.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError) as e:
        raise ValueError(str(e)) from e
    try:
        return json.loads(metin)
    except ValueError:
        pass
    temiz = _yorumlari_at(metin)
    temiz = re.sub(r",(\s*[}\]])", r"\1", temiz)
    return json.loads(temiz)


def _yorumlari_at(metin: str) -> str:
    """// ve /* */ yorumlarını dizgilerin dışındaysa atar."""
    cikti, i, n, dizgi = [], 0, len(metin), False
    while i < n:
        ch = metin[i]
        if dizgi:
            cikti.append(ch)
            if ch == "\\" and i + 1 < n:
                cikti.append(metin[i + 1])
                i += 2
                continue
            if ch == '"':
                dizgi = False
            i += 1
            continue
        if ch == '"':
            dizgi = True
            cikti.append(ch)
            i += 1
        elif metin.startswith("//", i):
            j = metin.find("\n", i)
            i = n if j < 0 else j
        elif metin.startswith("/*", i):
            j = metin.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            cikti.append(ch)
            i += 1
    return "".join(cikti)


# --- eklenti -------------------------------------------------------------------------------------------------------

def eklenti_kurulumlari(ad: str) -> list[dict]:
    """VS Code'a pazar yerinden kurulmuş eklenti(ler): [{pazar, yol, etkin, surum}]. Bulunamazsa boş liste."""
    bulunan: dict[str, dict] = {}
    kok = copilot_kok() / "installed-plugins"
    try:
        for pazar in sorted(p for p in kok.iterdir() if p.is_dir()):
            if (pazar / ad).is_dir():
                bulunan[pazar.name] = {"pazar": pazar.name, "yol": str(pazar / ad), "etkin": True, "surum": None}
    except OSError:
        pass
    try:
        ayar = jsonc_oku(copilot_kok() / "config.json") or {}
    except ValueError:
        ayar = {}
    for e in (ayar.get("installedPlugins") or []) if isinstance(ayar, dict) else []:
        if isinstance(e, dict) and e.get("name") == ad:
            pazar = str(e.get("marketplace") or "?")
            kayit = bulunan.setdefault(pazar, {"pazar": pazar, "yol": e.get("cache_path"), "etkin": True, "surum": None})
            kayit["etkin"] = e.get("enabled", True) is not False
            kayit["surum"] = e.get("version")
    return list(bulunan.values())


# --- MCP kayıtları ---------------------------------------------------------------------------------------------------

def _bizim_mi(giris, ad: str) -> bool:
    """Kayıt bu ürünün programını mı başlatıyor (komut ya da argümanlarda ürün adı, ör. theaipanel mcp)?"""
    if not isinstance(giris, dict):
        return False
    parcalar = [str(giris.get("command") or "")] + [str(x) for x in (giris.get("args") or []) if isinstance(x, str)]
    return any(pathlib.PurePath(p).name.startswith(ad) or pathlib.PurePath(p).name == f"{ad}-mcp.sh" for p in parcalar)


def kayitlar(ad: str, calisma_klasoru: pathlib.Path | None = None) -> list[dict]:
    """Bu ürünü başlatan VS Code MCP kayıtları: [{dosya, anahtar, kaynak}]. Bozuk dosyalar {hata} ile döner."""
    dosyalar: list[tuple[pathlib.Path, str, str]] = [(ajan_mcp_dosyasi(), "mcpServers", "ajan")]
    dosyalar += [(d, "servers", "profil") for d in profil_mcp_dosyalari()]
    klasor = pathlib.Path(calisma_klasoru) if calisma_klasoru is not None else pathlib.Path.cwd()
    dosyalar.append((klasor / ".vscode" / "mcp.json", "servers", "calisma_alani"))
    sonuc: list[dict] = []
    for dosya, alan, kaynak in dosyalar:
        try:
            veri = jsonc_oku(dosya)
        except ValueError as e:
            sonuc.append({"dosya": str(dosya), "kaynak": kaynak, "hata": str(e)[:200]})
            continue
        sunucular = veri.get(alan) if isinstance(veri, dict) else None
        if not isinstance(sunucular, dict):
            continue
        for anahtar, giris in sunucular.items():
            if _bizim_mi(giris, ad):
                sonuc.append({"dosya": str(dosya), "anahtar": str(anahtar), "kaynak": kaynak})
    return sonuc


def kayit_var(ad: str) -> bool:
    """integrate'in yazdığı kayıt (ajan MCP dosyasında ürün adıyla) var mı?"""
    try:
        veri = jsonc_oku(ajan_mcp_dosyasi())
    except ValueError:
        return False
    sunucular = veri.get("mcpServers") if isinstance(veri, dict) else None
    return isinstance(sunucular, dict) and ad in sunucular


def cift_kayit_uyarilari(ad: str, calisma_klasoru: pathlib.Path | None = None) -> list[str]:
    """Aynı programın VS Code'da birden çok yoldan kayıtlı olduğunu bildiren uyarılar (Türkçe/İngilizce arayüz dili).

    Kural: eklenti ya da elle kayıt, ikisinden biri. Aynı adla iki kayıt tek süreç açar ama kaynağı belirsizdir;
    farklı adlar ikinci süreci açar ve araçlar sohbette iki kez görünür."""
    uyarilar: list[str] = []
    eklenti = [e for e in eklenti_kurulumlari(ad) if e.get("etkin")]
    elle = [k for k in kayitlar(ad, calisma_klasoru) if "hata" not in k]
    adlar = {k["anahtar"] for k in elle} | ({ad} if eklenti else set())
    kaynaklar = [_(f"eklenti ({e['pazar']})", f"plugin ({e['pazar']})") for e in eklenti]
    kaynaklar += [f"{k['dosya']} → {k['anahtar']}" for k in elle]
    if len(kaynaklar) > 1:
        if len(adlar) > 1:
            uyarilar.append(_(
                f"VS Code: {ad} birden çok adla kayıtlı ({', '.join(sorted(adlar))}); her ad ayrı süreç açar ve "
                f"araçlar sohbette iki kez görünür. Yalnız birini bırakın. Kaynaklar: {'; '.join(kaynaklar)}. "
                f"Elle eklenen kaydı silmek için: {ad} uninstall --tools vscode",
                f"VS Code: {ad} is registered under several names ({', '.join(sorted(adlar))}); each name starts "
                f"its own process and the tools show up twice in chat. Keep only one. Sources: "
                f"{'; '.join(kaynaklar)}. To remove the hand-made entry: {ad} uninstall --tools vscode"))
        else:
            uyarilar.append(_(
                f"VS Code: {ad} hem eklentiyle hem elle kayıtlı (aynı ad, tek süreç açılır). Kaynağı tek tutmak için "
                f"elle eklenen kaydı silin: {ad} uninstall --tools vscode. Kaynaklar: {'; '.join(kaynaklar)}",
                f"VS Code: {ad} is registered both by the plugin and by hand (same name, one process). To keep one "
                f"source, remove the hand-made entry: {ad} uninstall --tools vscode. Sources: {'; '.join(kaynaklar)}"))
    for k in kayitlar(ad, calisma_klasoru):
        if "hata" in k:
            uyarilar.append(_(f"VS Code: {k['dosya']} okunamadı ({k['hata']}); çift kayıt denetlenemedi.",
                              f"VS Code: could not read {k['dosya']} ({k['hata']}); duplicates not checked."))
    return uyarilar


def durum(ad: str, calisma_klasoru: pathlib.Path | None = None) -> dict:
    """doctor için: VS Code kurulu mu, eklenti, elle kayıtlar, uyarılar."""
    return {"kurulu": kurulu_mu(), "eklenti": eklenti_kurulumlari(ad), "kayitlar": kayitlar(ad, calisma_klasoru),
            "uyarilar": cift_kayit_uyarilari(ad, calisma_klasoru)}


def mcp_kaydet(ad: str, komut: str, *, force: bool, goster: bool, yedekle, yaz) -> tuple[bool, list[str]]:
    """$COPILOT_HOME/mcp-config.json → mcpServers.<ad>. Yalnız kendi anahtarı; öncesinde yedek; bozuk ya da yorumlu
    dosyada durur; ikinci çalıştırma bir şey değiştirmez. Eklenti kuruluysa kayıt eklenmez (çift kayıt)."""
    yol = ajan_mcp_dosyasi()
    giris = {"type": "stdio", "command": komut, "args": ["mcp"], "tools": ["*"]}
    eklenti = [e for e in eklenti_kurulumlari(ad) if e.get("etkin")]
    if eklenti and not force:
        return True, [_(f"eklenti zaten kurulu ({eklenti[0]['pazar']}); elle kayıt eklenmedi (ikisi birlikte araçları "
                        f"ikiler). Yine de eklemek için --force.",
                        f"the plugin is already installed ({eklenti[0]['pazar']}); no hand-made entry was added (both "
                        f"together duplicate the tools). Use --force to add it anyway.")]
    if goster:
        return True, [f"{yol} → mcpServers.{ad} = {json.dumps(giris, ensure_ascii=False)}"]
    if yol.is_symlink():
        return False, [_(f"{yol} sembolik bağlantı; dokunulmadı, elle ekleyin",
                         f"{yol} is a symbolic link; left alone, add it by hand")]
    try:
        ham = yol.read_bytes() if yol.exists() else None
        veri = json.loads(ham.decode("utf-8")) if ham is not None and ham.strip() else {}
    except (OSError, ValueError) as e:
        return False, [_(f"{yol} okunamadı ya da geçerli JSON değil (yorum satırı olabilir); dokunulmadı, kaydı elle "
                         f"ekleyin: {e}",
                         f"could not read {yol} or it is not plain JSON (it may hold comments); left alone, add the "
                         f"entry by hand: {e}")]
    if not isinstance(veri, dict) or not isinstance(veri.setdefault("mcpServers", {}), dict):
        return False, [_(f"{yol} beklenen biçimde değil; dokunulmadı", f"{yol} is not in the expected format; left alone")]
    if veri["mcpServers"].get(ad) == giris or (ad in veri["mcpServers"] and not force):
        return True, [_(f"zaten kayıtlı: {yol}", f"already registered: {yol}")]
    veri["mcpServers"][ad] = giris
    if (yol.read_bytes() if yol.exists() else None) != ham:
        return False, [_(f"{yol} bu arada değişti; tekrar deneyin", f"{yol} changed meanwhile; try again")]
    yedek = yedekle(yol)
    yaz(yol, json.dumps(veri, ensure_ascii=False, indent=2) + "\n")
    notlar = [_(f"kaydedildi: {yol}", f"registered: {yol}")
              + (_(f" (yedek: {yedek.name})", f" (backup: {yedek.name})") if yedek else "")]
    notlar += [u for u in cift_kayit_uyarilari(ad) if ad in u]
    return True, notlar


def mcp_kaldir(ad: str, *, yedekle, yaz) -> str:
    """integrate'in eklediği kaydı siler (başka anahtara dokunmaz). Hata: RuntimeError."""
    yol = ajan_mcp_dosyasi()
    if yol.is_symlink():
        raise RuntimeError(_(f"{yol} sembolik bağlantı; kaydı elle silin", f"{yol} is a symbolic link; remove it by hand"))
    try:
        ham = yol.read_bytes()
        veri = json.loads(ham.decode("utf-8"))
    except (OSError, ValueError) as e:
        raise RuntimeError(_(f"{yol} okunamadı ya da geçerli JSON değil; kaydı elle silin: {e}",
                             f"could not read {yol} or it is not plain JSON; remove the entry by hand: {e}")) from e
    sunucular = veri.get("mcpServers") if isinstance(veri, dict) else None
    if not isinstance(sunucular, dict) or ad not in sunucular:
        return _(f"kayıt yok: {yol}", f"no entry: {yol}")
    del sunucular[ad]
    if yol.read_bytes() != ham:
        raise RuntimeError(_(f"{yol} bu arada değişti; tekrar deneyin", f"{yol} changed meanwhile; try again"))
    yedek = yedekle(yol)
    yaz(yol, json.dumps(veri, ensure_ascii=False, indent=2) + "\n")
    return (_(f"MCP kaydı silindi: {yol}", f"MCP registration removed: {yol}")
            + (_(f" (yedek: {yedek.name})", f" (backup: {yedek.name})") if yedek else ""))
