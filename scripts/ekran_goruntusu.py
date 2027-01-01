#!/usr/bin/env python3
"""Web arayüzünün ekran görüntülerini alır: masaüstü ve telefon, açık ve koyu tema.

Gerçek çalışmalarınıza dokunmaz: geçici bir klasörde deneme araçlarıyla (sahte, model çağırmaz) örnek çalışmalar
açar, arayüzü o klasörle başlatır ve her ekranı PNG olarak kaydeder. README, duyuru ve tasarım incelemesi için.

Gerekenler: Playwright ve Chromium (paketin bağımlılığı değildir, yalnızca bu betik için):
    python3 -m venv /tmp/pw && /tmp/pw/bin/pip install playwright && /tmp/pw/bin/playwright install chromium

Kullanım (theaipanel'in kurulu olduğu Python ile, ör. depodaki .venv):
    /tmp/pw/bin/python scripts/ekran_goruntusu.py --python .venv/bin/python [--cikti .demo/ekran]
        [--cihaz masaustu telefon] [--tema acik koyu] [--olcek 2]
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request

KOK = pathlib.Path(__file__).resolve().parent.parent

CIHAZLAR = {"masaustu": {"width": 1280, "height": 860}, "telefon": {"width": 390, "height": 844}}
TEMALAR = {"acik": "light", "koyu": "dark"}

# Yerel modeller sayfası bilgisayardaki Ollama'ya bakar; görüntü her makinede aynı olsun diye yanıt sabitlenir.
YEREL = {"kurulu": True, "calisiyor": True, "surum": "0.13.1", "klasor": "~/.ollama/models", "bos_disk": 182e9,
         "bellek": 24e9, "kaldirilabilir": True, "onerilen": ["qwen3:8b", "gemma3:12b"],
         "modeller": [{"ad": "qwen3:8b", "boyut": 5.2e9, "kullanan": ["hakem B"], "panelin": True},
                      {"ad": "gemma3:12b-it-qat", "boyut": 8.9e9, "kullanan": [], "panelin": False}], "is": None}

SUNUCU = """
import os, sys
from theaipanel.config import load_config
from theaipanel.cli import apply_config
from theaipanel.ui.sunucu import kur
cfg = load_config(None); apply_config(cfg)
sunucu, uyg = kur(cfg, 0, belirtec=os.environ["EKRAN_BELIRTEC"])
print(uyg.port, flush=True)
sunucu.serve_forever()
"""


def komut(python: str, ortam: dict, *argumanlar: str) -> None:
    sonuc = subprocess.run([python, "-m", "theaipanel", *argumanlar], env=ortam, capture_output=True, text=True)
    if sonuc.returncode:
        sys.exit(f"theaipanel {' '.join(argumanlar)} başarısız:\n{sonuc.stdout}{sonuc.stderr}")


def calismalari_hazirla(python: str, ortam: dict, kok: pathlib.Path) -> dict:
    """Her ekran için bir çalışma: karar adımında, son kabulde, arşivde ve çöp kutusunda."""
    komut(python, ortam, "init", "--fake", "--works-dir", str(kok / "calismalar"))
    komut(python, ortam, "new", "--showcase", "karar-adimi")
    komut(python, ortam, "new", "--showcase", "son-kabul")
    komut(python, ortam, "new", "--example", "hazirlik")
    komut(python, ortam, "new", "--example", "arsivdeki")
    komut(python, ortam, "new", "--example", "silinen")
    adlar = {p.name.split("_", 1)[1]: p.name for p in (kok / "calismalar").iterdir()}
    komut(python, ortam, "review", adlar["karar-adimi"], "--rubric", "genel", "--yes")
    komut(python, ortam, "review", adlar["son-kabul"], "--rubric", "genel", "--yes")
    komut(python, ortam, "continue", adlar["son-kabul"], "--accept-all")
    # 2. turda kendi maddemizi ekleriz: son kabul sayfasında gösterilecek bir fark (changes.diff) oluşsun.
    kararlar = kok / "calismalar" / adlar["son-kabul"] / "tur-02" / "decisions.yaml"
    kararlar.write_text(kararlar.read_text(encoding="utf-8").replace("user_items: []", (
        'user_items:\n  - action: "«Sunucu günde yaklaşık 40 GB yeni veri üretir.» cümlesine verinin nereden '
        'geldiğini ekle."\n    location: "Kapasite"')), encoding="utf-8")
    komut(python, ortam, "continue", adlar["son-kabul"])
    # Başlatılınca görünmez karakter uyarısı açılan metin: sıfır genişlikli boşluk, yön karakteri ve gizli etiketler.
    metin = kok / "calismalar" / adlar["hazirlik"] / "metin.md"
    satirlar = metin.read_text(encoding="utf-8").splitlines()
    dolu = [i for i, satir in enumerate(satirlar) if satir.strip()]
    satirlar[dolu[1]] += "\u200b"
    satirlar[dolu[2]] += "\u202e\u202c" + "".join(chr(0xE0000 + ord(h)) for h in "gizli")
    metin.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    komut(python, ortam, "archive", adlar["arsivdeki"])
    komut(python, ortam, "delete", adlar["silinen"], "--yes")
    return adlar


def sunucuyu_baslat(python: str, ortam: dict) -> tuple[subprocess.Popen, str]:
    belirtec = secrets.token_urlsafe(16)
    surec = subprocess.Popen([python, "-c", SUNUCU], env={**ortam, "EKRAN_BELIRTEC": belirtec},
                             stdout=subprocess.PIPE, text=True)
    port = surec.stdout.readline().strip()
    if not port.isdigit():
        surec.kill()
        sys.exit("Arayüz başlatılamadı.")
    adres = f"http://127.0.0.1:{port}/"
    for _ in range(50):
        try:
            urllib.request.urlopen(adres, timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    return surec, adres + "#t=" + belirtec


def ekranlar(adlar: dict) -> list[tuple[str, str, str | None]]:
    """(dosya adı, sayfa adresi, sayfada yapılacak iş)."""
    return [
        ("01-calismalar", "#/", None),
        ("02-yeni-calisma", "#/yeni", None),
        ("03-karar-adimi", "#/calisma/" + adlar["karar-adimi"], None),
        ("04-son-kabul-fark", "#/calisma/" + adlar["son-kabul"], None),
        ("05-yerel-modeller", "#/yerel-modeller", "yerel"),
        ("06-kim-ne-yapti", "#/kim-ne-yapti", None),
        ("07-arsiv", "#/arsiv", None),
        ("08-cop-kutusu", "#/cop", None),
        ("09-acilir-pencere", "#/cop", "pencere"),
        ("10-gorunmez-karakter", "#/calisma/" + adlar["hazirlik"], "gorunmez"),
        ("11-metinden-secme", "#/calisma/" + adlar["karar-adimi"], "secim"),
        ("12-kendi-maddesi", "#/calisma/" + adlar["karar-adimi"], "secici"),
    ]


def metinde_sec(sayfa) -> None:
    """Metin sekmesindeki ilk uzun paragrafın bir parçasını seçer (fareyle sürüklemenin yaptığı seçim)."""
    sayfa.locator("[data-belge=metin]").click()
    sayfa.evaluate("""() => {
      const p = [...document.querySelectorAll(".metinden-secme .markdown > p")].find((x) => x.textContent.length > 80);
      const dugum = document.createTreeWalker(p, NodeFilter.SHOW_TEXT).nextNode();
      const metin = dugum.textContent;
      const son = metin.indexOf(" ", 50);
      document.getSelection().setBaseAndExtent(dugum, 0, dugum, son < 0 ? metin.length : son);
      p.scrollIntoView({block: "center"});
    }""")
    sayfa.wait_for_selector(".secim-cubugu:not([hidden])")


def cek(adres: str, adlar: dict, cikti: pathlib.Path, cihazlar: list[str], temalar: list[str], olcek: float) -> list:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright bulunamadı; kurulum için dosyanın başındaki açıklamaya bakın.")
    yazilan = []
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        for cihaz in cihazlar:
            for tema in temalar:
                ctx = tarayici.new_context(viewport=CIHAZLAR[cihaz], device_scale_factor=olcek,
                                           color_scheme=TEMALAR[tema], is_mobile=cihaz == "telefon",
                                           has_touch=cihaz == "telefon")
                sayfa = ctx.new_page()
                sayfa.route("**/api/yerel", lambda r: r.fulfill(json=YEREL))
                sayfa.goto(adres)
                sayfa.wait_for_selector("#uygulama[aria-busy=false]")
                for ad, yol, is_ in ekranlar(adlar):
                    sayfa.evaluate(f"location.hash = {json.dumps(yol)}")
                    sayfa.wait_for_timeout(150)
                    sayfa.wait_for_selector("#uygulama[aria-busy=false]")
                    sayfa.wait_for_timeout(250)
                    # Karar adımına girince açılan "karar zamanı" penceresi kapatılır: sayfanın kendisi görünsün.
                    if is_ != "pencere" and sayfa.locator(".pencere").count():
                        sayfa.keyboard.press("Escape")
                        sayfa.wait_for_timeout(150)
                    tam = True
                    if is_ == "pencere":
                        sayfa.locator(".cop-satiri button.tehlike-ikincil, .calisma-satiri button.tehlike-ikincil")\
                            .first.click()
                        sayfa.wait_for_selector(".pencere")
                        tam = False
                    elif is_ == "gorunmez":
                        sayfa.locator("form button[type=submit]").first.click()
                        sayfa.wait_for_selector(".veri-onayi:not([hidden])")
                        tam = False
                    elif is_ == "secim":
                        metinde_sec(sayfa)
                        tam = False
                    elif is_ == "secici":
                        metinde_sec(sayfa)
                        sayfa.locator(".secim-cubugu button").first.click()
                        kart = sayfa.locator(".kullanici-kartlari .madde").last
                        kart.get_by_text("Yeri metinden seç").click()
                        kart.scroll_into_view_if_needed()
                        kart.evaluate("(k) => k.scrollIntoView({block: 'end'})")
                        tam = False
                    hedef = cikti / f"{cihaz}-{tema}" / f"{ad}.png"
                    hedef.parent.mkdir(parents=True, exist_ok=True)
                    sayfa.screenshot(path=str(hedef), full_page=tam)
                    if is_ == "pencere":
                        sayfa.keyboard.press("Escape")
                    yazilan.append(hedef)
                ctx.close()
        tarayici.close()
    return yazilan


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--python", default=sys.executable, help="theaipanel'in kurulu olduğu Python")
    ap.add_argument("--cikti", default=str(KOK / ".demo" / "ekran"), help="görüntülerin yazılacağı klasör")
    ap.add_argument("--cihaz", nargs="+", choices=list(CIHAZLAR), default=list(CIHAZLAR))
    ap.add_argument("--tema", nargs="+", choices=list(TEMALAR), default=list(TEMALAR))
    ap.add_argument("--olcek", type=float, default=2, help="piksel yoğunluğu (2: keskin, README için)")
    args = ap.parse_args()
    cikti = pathlib.Path(args.cikti).expanduser().resolve()
    with tempfile.TemporaryDirectory(prefix="theaipanel-ekran-") as gecici:
        kok = pathlib.Path(gecici)
        # Ayarlar ve çalışmalar geçici klasörde: gerçek ~/.config/theaipanel ve çalışmalarınız okunmaz.
        ortam = {**os.environ, "HOME": str(kok), "XDG_CONFIG_HOME": str(kok / ".config"),
                 "THEAIPANEL_HOME": str(kok / ".config" / "theaipanel")}
        adlar = calismalari_hazirla(args.python, ortam, kok)
        surec, adres = sunucuyu_baslat(args.python, ortam)
        try:
            yazilan = cek(adres, adlar, cikti, args.cihaz, args.tema, args.olcek)
        finally:
            surec.terminate()
            surec.wait(timeout=10)
    print(f"{len(yazilan)} görüntü yazıldı: {cikti}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
