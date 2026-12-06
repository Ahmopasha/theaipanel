"""Masaüstünden açılan ajan uygulamalarında eksik kalan ortamı tamamlama (`theaipanel mcp`).

Dock'tan ya da Finder'dan açılan bir uygulama (Kimi, Codex, Antigravity masaüstü) kabuk başlangıç dosyalarını
(`~/.zprofile`, `~/.zshrc`) okumaz. O uygulamanın başlattığı MCP sunucusunda PATH kısa kalır (ör. `~/.local/bin`
yoktur, `claude` bulunamaz) ve terminalde tanımlı EVREN anahtarı görünmez. Terminalden çalışan panel ile aynı
koşulları sağlamak için sunucu açılışta kullanıcının giriş kabuğunu bir kez çalıştırıp yalnızca şunları alır:

- PATH: kabuğun PATH'i önce, mevcut PATH'te olup kabukta olmayanlar sonra;
- adı EVREN ile başlayan değişkenler (EVREN anahtarı ve adresi), yalnızca süreçte tanımlı değilse.

Başka hiçbir değişken alınmaz; hiçbir şey diske yazılmaz. Anahtar, her zamanki gibi yalnızca EVREN istek sürecine
aktarılır. Kapatmak için THEAIPANEL_KABUK_ORTAMI=0.
"""
from __future__ import annotations

import os
import re
import subprocess

ISARET = "__THEAIPANEL_ORTAM__"
_EVREN = re.compile(r"^EVREN[A-Z0-9_]*$")
SON_EKLENEN: list[str] = []          # tanı için: son çağrıda eklenen değişken adları


def kabuk_ortamini_oku(sure: float = 8.0) -> dict[str, str] | None:
    """Giriş kabuğunun ortamı; okunamazsa None. Windows'ta çalışmaz (gerekmez)."""
    if os.name == "nt" or os.environ.get("THEAIPANEL_KABUK_ORTAMI") == "0":
        return None
    kabuk = os.environ.get("SHELL") or "/bin/zsh"
    if not os.path.isabs(kabuk) or not os.access(kabuk, os.X_OK):
        return None
    env_yolu = "/usr/bin/env" if os.path.exists("/usr/bin/env") else "/bin/env"
    komut = f"printf '%s' {ISARET}; {env_yolu} -0; printf '%s' {ISARET}"
    try:
        # cwd ev klasörü: ajanın proje klasöründeki dosyalar (ör. direnv, yerel betikler) devreye girmesin.
        p = subprocess.run([kabuk, "-l", "-i", "-c", komut], stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=sure, cwd=os.path.expanduser("~"), env={**os.environ, "THEAIPANEL_KABUK_ORTAMI": "0"})
    except (OSError, subprocess.SubprocessError):
        return None
    parcalar = p.stdout.split(ISARET.encode())
    if len(parcalar) < 3:
        return None
    ortam = {}
    for satir in parcalar[1].split(b"\0"):
        ad, esit, deger = satir.partition(b"=")
        if esit:
            try:
                ortam[ad.decode()] = deger.decode()
            except UnicodeDecodeError:
                continue
    return ortam


def kabuk_ortamini_ekle(ortam: dict[str, str] | None = None) -> list[str]:
    """Eksikleri os.environ'a ekler; eklenenlerin ADLARINI döndürür (değerleri değil)."""
    kabuk = kabuk_ortamini_oku() if ortam is None else ortam
    if not kabuk:
        return []
    eklenen = []
    # Göreli girdiler (".", "bin") atılır: komutlar çalışma klasöründen çözülmesin.
    simdiki = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and os.path.isabs(p)]
    kabuk_yolu = [p for p in kabuk.get("PATH", "").split(os.pathsep) if p and os.path.isabs(p)]
    yeni = kabuk_yolu + [p for p in simdiki if p not in kabuk_yolu]
    if yeni != [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]:
        os.environ["PATH"] = os.pathsep.join(yeni)
        eklenen.append("PATH")
    for ad, deger in kabuk.items():
        if _EVREN.match(ad) and ad not in os.environ:
            os.environ[ad] = deger
            eklenen.append(ad)
    SON_EKLENEN[:] = eklenen
    return eklenen
