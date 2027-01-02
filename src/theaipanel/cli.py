"""theaipanel komut satırı."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shutil
import sys

import yaml

from . import __version__, config
from .config import DEFAULT_CONFIG, EXAMPLES_DIR, TEMPLATES_DIR, has_roles, load_config, shown_rubric_names, user_rubric_text
from .dil import _
from .setup import run_setup

# İngilizce eşanlamlılar: alt komutlar ve ön ayar adları.
# Komut ve seçenek adları İngilizcedir. Eski Türkçe adlar gizli takma ad olarak çalışmaya devam eder (yardımda görünmez).
KESILDI = 130            # Ctrl+C ile durdurulan komutun çıkış kodu (kabukların kullandığı değer)
COMMAND_ALIASES = {"verify": "dogrula", "adapters": "adaptorler", "beceri": "skill", "integrate": "entegre"}
# İngilizce ad → koddaki iç ad
ESKI_KOMUTLAR = {"dogrula": "verify", "adaptorler": "adapters", "beceri": "skill", "entegre": "integrate"}
ESKI_SECENEKLER = {
    "--sahte": "--fake", "--calismalar": "--works-dir", "--on-ayar": "--preset", "--metin": "--text",
    "--ornek": "--example", "--vitrin": "--showcase", "--olcut": "--rubric", "--dogrulama-turu": "--verify-round",
    "--sinir-asimi": "--over-limit", "--eksik-hakemle": "--partial-reviewers", "--brief-turu": "--brief-round",
    "--gerekce": "--reason", "--onayla": "--confirm", "--ac": "--on", "--kapat": "--off", "--simdi": "--now",
    "--araclar": "--tools", "--tarayici-yok": "--no-browser", "--yaz": "--write", "--yalniz-beceri": "--skill-only",
    "--yalniz-mcp": "--mcp-only", "--goster": "--dry-run",
}
PRESET_ALIASES = {"single": "tek", "economy": "ekonomik", "balanced": "dengeli", "thorough": "titiz"}   # İngilizce → iç ad
ESKI_ON_AYARLAR = {v: k for k, v in PRESET_ALIASES.items()}


def _eski_adlari_cevir(argv: list[str]) -> list[str]:
    """Eski Türkçe komut, seçenek ve hazır ayar adlarını İngilizce karşılıklarına çevirir. "--"dan sonrası
    (ör. bir çalışma adı) ve seçenek değerleri değiştirilmez; yalnızca ilk komut adı çevrilir."""
    sonuc, komut_bulundu, onceki = [], False, None
    for i, a in enumerate(argv):
        if a == "--":
            return sonuc + argv[i:]
        if a.startswith("--"):
            ad, esit, deger = a.partition("=")
            ad = ESKI_SECENEKLER.get(ad, ad)
            if ad == "--preset" and esit:
                deger = ESKI_ON_AYARLAR.get(deger, deger)
            a = ad + esit + deger
        elif onceki == "--preset":
            a = ESKI_ON_AYARLAR.get(a, a)
        elif not komut_bulundu and not a.startswith("-") and onceki != "--config":
            komut_bulundu = True
            a = ESKI_KOMUTLAR.get(a, a)
        sonuc.append(a)
        onceki = a.partition("=")[0] if a.startswith("--") else a
    return sonuc


def _config_one_al(argv: list[str]) -> list[str]:
    """`--config dosya` komuttan sonra da yazılabilsin (theaipanel doctor --config x): öne alınır."""
    once, sonra, i = [], [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--":
            sonra.extend(argv[i:])
            break
        if a == "--config" and i + 1 < len(argv):
            once += argv[i:i + 2]
            i += 2
            continue
        if a.startswith("--config="):
            once.append(a)
        else:
            sonra.append(a)
        i += 1
    return once + sonra


def _rel(p: pathlib.Path) -> str:
    """Kullanıcıya yazılan yol (config.gosterim_yolu)."""
    from .config import gosterim_yolu
    return gosterim_yolu(p)


def _choose_language(argv: list[str] | None = None) -> None:
    """Panel Türkçedir; yalnızca argparse'ın kendi metinleri (kullanım, hata) Türkçeye bağlanır."""
    from . import dil
    dil.install_argparse()


def cmd_skill(args) -> int:
    """Beceri dosyası: ajan paneli çalıştırır, kapı kararı kullanıcıda kalır (ajan yalnızca özetler ve sorar)."""
    kaynak = config.DATA_DIR / "beceri" / "SKILL.md"
    icerik = kaynak.read_text(encoding="utf-8")
    if not args.yaz:
        print(icerik, end="")
        return 0
    from .entegre import beceri_yaz
    hedef = pathlib.Path(args.yaz).expanduser() / "theaipanel" / "SKILL.md"
    durum, mesaj = beceri_yaz(pathlib.Path(args.yaz).expanduser(), args.force)
    if durum == "hata":
        print(_(f"Beceri: {mesaj}", f"Skill: {mesaj}"))
        return 2
    if durum == "guncel":
        print(_(f"Beceri zaten güncel: {_rel(hedef)}", f"The skill is already up to date: {_rel(hedef)}"))
        return 0
    print(_(f"Beceri yazıldı: {_rel(hedef)}\nYeni bir ajan oturumunda \"bu metni panele inceletelim\" gibi bir "
            f"istekle çalışır. Kararlar yine sizdedir. Bütün araçlar için: theaipanel integrate",
            f"Skill written: {_rel(hedef)}\nIn a new agent session it runs on a request like \"have the panel review this "
            f"text\". Gate decisions stay with you. For every tool: theaipanel integrate"))
    return 0


class _Ayristirici(argparse.ArgumentParser):
    """--help metni terminale sığmıyorsa sayfa sayfa gösterilir (man ve less gibi)."""

    def print_help(self, file=None):
        if file is None:
            from .sayfa import sayfala
            sayfala(self.format_help())
        else:
            super().print_help(file)


_YARDIM_GIRISI = """THE AI PANEL — KOMUTLAR VE SEÇENEKLER

Bu metin bütün komutları ve seçeneklerini sırayla anlatır. Ok tuşlarıyla, boşluk tuşuyla (sonraki sayfa) ve
b tuşuyla (önceki sayfa) gezinin; / ile arayın; q ile çıkın. Tek bir komutun yardımı için:
theaipanel <komut> --help (ör. theaipanel review --help).

İlk deneme (ayar ve abonelik gerekmez): theaipanel demo

Sık kullanılan sıra:
  theaipanel setup                       rolleri seçip ayar dosyasını yazar
  theaipanel new <ad> --text taslak.md   çalışma açar; sonra brief.md'yi (görev tanımı) doldurun
  theaipanel review <çalışma> --rubric genel
  theaipanel continue <çalışma>          karar adımındaki kararlarınızı uygular, sonraki turu çalıştırır
  theaipanel finish <çalışma>            son kabulü verir
  theaipanel ui                          aynı işleri tarayıcıdan yapmak için web arayüzü
  theaipanel ollama status               yerel modeller (Ollama): kurmak, model indirmek, silmek için
                                         install, pull <model>, rm <model>; önce boyutu söyler ve sorar

Her çalışmanın kendi ayarları vardır (<çalışma>/ayarlar.yaml: roller, modeller, düşünme düzeyleri, tur sayısı).
Genel ayar dosyası yalnızca yeni çalışmanın başlangıç değeridir; değiştirmek için web arayüzünde çalışmanın Ayarlar
sayfasını kullanın.

Bilgisayarınızda kapladığı yer:
  ~/theaipanel-calismalar/      çalışmalar (works_dir). Her çalışma, her turdaki model yanıtlarını denetim için saklar:
                                çalışma başına genellikle 1-10 MB. Silinen çalışma .cop/ altında 30 gün bekler.
  ~/.config/theaipanel/         ayarlar, kendi ölçütleriniz, doğrulama kayıtları (birkaç KB)
  ~/.cache/theaipanel/          ön denetim sonuçları; model çağrılarının geçici klasörleri çağrı bitince silinir
  integrate ile                 ajan araçlarının klasörlerine beceri dosyası ve ayar yedekleri (*.theaipanel-*.bak)
  Ollama ve modeller            yalnızca siz kurup indirirseniz; modeller ~/.ollama/models altında, model başına
                                birkaç GB'tan onlarca GB'a. Panel yalnızca kendi kurduğu Ollama'yı ve indirdiği
                                modelleri kaldırır: theaipanel ollama uninstall --models
Güncellemek için (önce gösterir ve sorar; yalnızca görmek için --check):
  theaipanel update              theaipanel, theaiworkers, eklentileri ve integrate kopyaları
Kaldırmak için (her biri önce gösterir ve sorar; önce görmek için --dry-run):
  theaipanel uninstall           integrate kurulumu (araç araç seçilir)
  theaipanel uninstall --data    yalnızca panel çalışmaları (Çöp Sepeti'ne)
  theaipanel uninstall --models  yalnızca panelin indirdiği modeller
  theaipanel uninstall --self    panelin kendisi: integrate kurulumu, ayarlar, önbellek, program
  theaipanel uninstall --all     hepsi: --models, --data ve --self birlikte (seçenekler birlikte de yazılabilir;
                                 her bölüm ayrıca sorulur)

Belgeler: README.md ve docs/ klasörü (https://github.com/Ahmopasha/theaipanel).
"""


def tam_yardim(parser: argparse.ArgumentParser) -> str:
    """Ana yardım ve her komutun ayrıntılı yardımı tek metinde (theaipanel help)."""
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    parcalar = [_YARDIM_GIRISI, parser.format_help()]
    for eylem in sub._choices_actions:                     # yalnızca görünen komutlar (gizli eski adlar yok)
        komut = eylem.dest
        cizgi = "=" * 100
        parcalar.append(f"\n{cizgi}\ntheaipanel {komut} — {eylem.help}\n{cizgi}\n\n" + sub.choices[komut].format_help())
    return "\n".join(parcalar)


def main(argv: list[str] | None = None) -> int:
    """Giriş noktası: Ctrl+C ve yanıtlanamayan soru hata dökümü değil, kısa bir iletiyle biter."""
    try:
        return _calistir(argv)
    except KeyboardInterrupt:
        print("\n" + _("Durduruldu.", "Stopped."))
        return KESILDI
    except EOFError:
        print("\n" + _("Soru yanıtlanamadı (girdi kapalı); komut durdu. Komutu bir terminalde çalıştırın.",
                       "The question could not be answered (input is closed), so the command stopped. Run it in a "
                       "terminal."))
        return 3


def _calistir(argv: list[str] | None) -> int:
    _choose_language(argv)
    parser = _ayristirici()
    argv = _config_one_al(_eski_adlari_cevir(list(sys.argv[1:] if argv is None else argv)))
    args = parser.parse_args(argv)
    if not args.command:                     # yalnızca `theaipanel`: kısa yol gösterme
        print(_KISA_YOL)
        return 2
    args.command = COMMAND_ALIASES.get(args.command, args.command)
    if getattr(args, "on_ayar", None):
        args.on_ayar = PRESET_ALIASES.get(args.on_ayar, args.on_ayar)
    if args.command in _YAPILANDIRMASIZ:      # yapılandırma dosyası gerekmeyen (ya da kendisi okuyan) komutlar
        return _YAPILANDIRMASIZ[args.command](args, parser)
    if args.command == "mcp":                          # masaüstü uygulamasından açıldıysa PATH eksik olabilir
        from .ortam import kabuk_ortamini_ekle
        kabuk_ortamini_ekle()
    try:
        cfg = load_config(args.config)
    except FileNotFoundError as e:
        print(e)
        return 2
    apply_config(cfg)
    if getattr(args, "allow_sleep", False):
        cfg["keep_awake"], cfg["_uyku_izni"] = False, True     # _uyku_izni: arayüz ayarları yenilense de geçerli
    return _yapilandirmali(args, cfg)


def _ayristirici() -> argparse.ArgumentParser:
    """Bütün komutlar ve seçenekleri (yardım metinleri Türkçe; çevirisi _Ayristirici'da)."""
    parser = _Ayristirici(
        prog="theaipanel", description="The AI Panel: metninizi birden çok yapay zekâ modeline inceleten hakem paneli. "
        "Bütün komutlar ve seçenekleri, sayfa sayfa: theaipanel help. Ayrıntı: https://github.com/Ahmopasha/theaipanel")
    parser.add_argument("--version", action="version", version=f"theaipanel {__version__}")
    parser.add_argument("--config", metavar="dosya", help=f"ayar dosyasının (config.yaml) yolu. Verilmezse: {_rel(DEFAULT_CONFIG)}")
    sub = parser.add_subparsers(dest="command", required=False, metavar="<komut>", title="komutlar")

    p = sub.add_parser("init", help="örnek bir ayar dosyası (config.yaml) yazar")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--fake", dest="sahte", action="store_true",
                   help="bütün rolleri deneme aracına verir; abonelik gerekmez, gerçek model çağrılmaz")
    p.add_argument("--works-dir", dest="works_dir",
                   help="çalışmaların duracağı klasör. Verilmezse: ~/theaipanel-calismalar")
    p.add_argument("--force", action="store_true", help="ayar dosyası varsa üzerine yazar")

    p = sub.add_parser("setup", help="kurulu yapay zekâ araçlarına göre rolleri seçip ayar dosyasını yazar")
    p.add_argument("--preset", dest="on_ayar", choices=["single", "economy", "balanced", "thorough"],
                   help="hazır ayar: single (tek hakem; kısa ve basit metinler), economy (az kullanım), balanced "
                        "(dengeli), thorough (titiz). Verilmezse: balanced")
    p.add_argument("--yes", action="store_true", help="soru sormadan önerilen seçimleri kullanır")
    p.add_argument("--force", action="store_true", help="ayar dosyası varsa yedeğini alıp üzerine yazar")

    for ad, yardim in (("archive", "çalışmayı listeden gizler; dosyalar yerinde kalır"),
                       ("unarchive", "arşivdeki çalışmayı listeye geri getirir"),
                       ("delete", "çalışmayı çöp kutusuna taşır; 30 gün içinde geri alabilirsiniz")):
        p = sub.add_parser(ad, help=yardim)
        p.add_argument("ad", metavar="çalışma", help="çalışmanın adı")
        if ad == "delete":
            p.add_argument("--yes", action="store_true", help="onay sormaz")
    p = sub.add_parser("restore", help="çöp kutusundaki çalışmayı geri getirir")
    p.add_argument("ad", metavar="ad", help="çalışmanın çöp kutusundaki adı (görmek için: theaipanel trash)")
    sub.add_parser("trash", help="çöp kutusundaki çalışmaları listeler")

    p = sub.add_parser("new", help="yeni bir çalışma klasörü açar")
    p.add_argument("ad", metavar="ad", help="çalışmanın kısa adı (ör. kurulum-rehberi)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--text", dest="metin", metavar="dosya",
                   help="incelenecek metnin dosyası (.md, .txt, .tex); çalışma klasörüne kopyalanır. Word belgesi "
                        "(.docx) verirseniz Markdown'a çevrilip metin.md olarak yazılır")
    g.add_argument("--example", dest="ornek", action="store_true", help="denemek için paketteki örnek metni kullanır")
    g.add_argument("--showcase", dest="vitrin", action="store_true",
                   help="içine bilerek hata konmuş vitrin örneği (metin, görev tanımı ve cevap anahtarı)")

    p = sub.add_parser("demo", help="örnek bir çalışmayı deneme aracıyla çalıştırır: ayar, hesap ve abonelik gerekmez, "
                                    "gerçek model çağrılmaz")
    p.add_argument("--no-ui", dest="arayuz_yok", action="store_true",
                   help="ilk tur bitince web arayüzünü açmaz; yalnızca sıradaki komutu yazar")

    p = sub.add_parser("review", help="çalışmayı başlatır: 1. turu çalıştırır ve karar adımında durur")
    p.add_argument("hedef", metavar="çalışma",
                   help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü (içinde metin ve brief.md olur) ya da incelenecek metnin dosyası")
    p.add_argument("--brief", metavar="dosya", help="yalnızca bir metin dosyası verdiyseniz: görev tanımı dosyası")
    p.add_argument("--rubric", dest="rubric", required=True, metavar="ölçüt",
                   help="değerlendirme ölçütünün adı: genel (her tür metin), akademik (makale, tez bölümü), teknik-rehber "
                        "(rehber, README), robot-izi (gönderi, blog yazısı: robot yazmış gibi mi?) ya da kendi ölçütünüz "
                        "(~/.config/theaipanel/olcutler/)")
    p.add_argument("--max-rounds", type=int, metavar="sayı", help="en çok kaç tur yapılacağı. Verilmezse: ayar dosyası")
    p.add_argument("--gate", choices=["manual", "auto"],
                   help="karar adımı: manual (siz karar verirsiniz) ya da auto (otomatik). Verilmezse: ayar dosyası")
    p.add_argument("--yes", action="store_true", help="veri koruması ve görünmez karakter uyarılarını onaylanmış sayar")

    p = sub.add_parser("continue", help="karar adımındaki kararlarınızı uygular ve sonraki turu çalıştırır")
    p.add_argument("run", metavar="çalışma", help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü")
    p.add_argument("--retry-reviewers", action="store_true",
                   help="yanıt vermeyen hakemleri editörden önce yeniden çağırır "
                        "(hiçbir hakem yanıt vermediyse bu kendiliğinden yapılır)")
    p.add_argument("--verify-round", dest="dogrulama_turu", action="store_true",
                   help="son kabul beklenirken son metin için bir doğrulama turu açar (tur sınırı bir artar)")
    p.add_argument("--over-limit", dest="sinir_asimi", action="store_true",
                   help="ayar dosyasındaki kullanım sınırlarını bu çalıştırmada yok sayar")
    p.add_argument("--partial-reviewers", dest="eksik_hakemle", action="store_true",
                   help="yanıt veren hakem sayısı en az hakem sayısının altındaysa turu gelen yanıtlarla sürdürür")
    p.add_argument("--brief-round", dest="brief_turu", action="store_true",
                   help="görev tanımının henüz incelenmemiş yeni sürümü için yeni bir tur açar (tur sınırı bir artar)")
    p.add_argument("--accept-all", dest="hepsini_kabul", action="store_true",
                   help="karar adımında editörün planındaki, kararı boş kalan bütün maddeleri kabul eder; "
                        "verdiğiniz retler korunur (bu olmadan kararı boş madde varken hiçbir şey uygulanmaz)")
    p.add_argument("--yes", action="store_true",
                   help="doğrulama turunda son taslağın veri koruması ve görünmez karakter uyarılarını onaylanmış "
                        "sayar")

    p = sub.add_parser("brief", help="çalışmanın görev tanımını yeni bir sürümle günceller (eski sürüm saklanır)")
    p.add_argument("run", metavar="çalışma", help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü")
    p.add_argument("yeni", metavar="dosya", help="yeni görev tanımı dosyası (ör. düzenlediğiniz brief.md)")
    p.add_argument("--reason", dest="gerekce", required=True, metavar="metin",
                   help="bu sürümün neden yazıldığı (çalışma kaydına yazılır)")
    p.add_argument("--confirm", dest="onayla", action="store_true", help="farkı gösterir ve sormadan kaydeder")
    p.add_argument("--yes", action="store_true", help="veri koruması ve görünmez karakter uyarılarını onaylanmış sayar")

    p = sub.add_parser("finish", help="son kabulü verir ya da çalışmayı açık maddelerle bitirir")
    p.add_argument("run", metavar="çalışma", help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü")

    p = sub.add_parser("status", help="çalışmanın kısa özetini gösterir; --full ile ayrıntılı raporun tamamını")
    p.add_argument("run", metavar="çalışma", help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü")
    p.add_argument("--full", "--tam", dest="tam", action="store_true",
                   help="ayrıntılı raporun tamamı (summary.md): tur tablosu, kim ne yaptı, model ve efor, kullanım")

    p = sub.add_parser("export", help="çalışmanın son metnini (bitmediyse güncel taslağı) Word belgesi (.docx) olarak yazar")
    p.add_argument("run", metavar="çalışma", help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü")
    p.add_argument("--out", dest="cikti", metavar="dosya",
                   help="yazılacak .docx dosyası. Verilmezse çalışma klasörüne yazılır")

    p = sub.add_parser("report", help="kim ne yaptı: rol ve model başına bulgu, kabul, ret, açık, süre ve çağrı sayısı")
    p.add_argument("run", metavar="çalışma", nargs="?", help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü")
    p.add_argument("--all", dest="hepsi", action="store_true",
                   help="arşivde olmayan bütün çalışmaların toplamı (aynı araç ve model tek satırda)")
    p.add_argument("--svg", metavar="dosya", help="paylaşılabilir görseli bu SVG dosyasına yazar "
                                                  "(PNG için web arayüzündeki Kim ne yaptı bölümü)")
    p.add_argument("--json", action="store_true", help="raporu JSON olarak yazar")

    p = sub.add_parser("holdout", help="bağımsız hakemi bu çalışma için açar, kapatır ya da hemen çalıştırır")
    p.add_argument("run", metavar="çalışma", help="çalışmanın adı (kısa adı da olur: yedek) ya da klasörü")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--on", dest="ac", action="store_true",
                   help="bu çalışmada açar: panelin sonunda, son kabulden önce bir kez çalışır")
    g.add_argument("--off", dest="kapat", action="store_true", help="bu çalışmada kapatır")
    g.add_argument("--now", dest="simdi", action="store_true", help="son (ya da güncel) metin üzerinde hemen bir kez çalışır")
    p.add_argument("--yes", action="store_true", help="veri koruması ve görünmez karakter uyarılarını onaylanmış sayar (--now ile)")

    p = sub.add_parser("verify", help="yapay zekâ araçlarının gerçek testlerini çalıştırır; geçerse kurulu sürümleri "
                                      "doğrulanmış olarak kaydeder (kullanım hakkı harcar; yalnızca kaynak depodan "
                                      "kurulumda çalışır)")
    p.add_argument("--tools", dest="araclar", default=None, metavar="araçlar",
                   help="yalnızca bu araçları sınar ve kaydeder (virgülle, ör. codex,agy)")

    p = sub.add_parser("doctor", help="model çağırmadan araçların kurulumunu ve rollerin hazır olup olmadığını denetler")
    p.add_argument("--json", action="store_true", help="sonucu JSON olarak yazar")

    p = sub.add_parser("adapters", help="panelin desteklediği yapay zekâ araçlarını ve kurulu olup olmadıklarını listeler")
    p.add_argument("--json", action="store_true", help="listeyi JSON olarak yazar")

    p = sub.add_parser("ui", help="web arayüzünü açar (yalnızca bu bilgisayardan erişilir)")
    p.add_argument("--port", type=int, default=0, metavar="sayı", help="port numarası. Verilmezse: boş bir port")
    p.add_argument("--no-browser", dest="tarayici_yok", action="store_true",
                   help="tarayıcıyı açmaz, yalnızca adresi yazar")
    p.add_argument("--json-ready", dest="json_hazir", action="store_true",
                   help="başka bir program için: sunucu hazır olunca standart çıktıya tek satır JSON yazar "
                        "(port, adres, oturum anahtarı, sürüm); öteki iletiler standart hata akışına gider. "
                        "Tarayıcıyı açmaz")
    p.add_argument("--parent-stdin", dest="ebeveyn_stdin", action="store_true",
                   help="başka bir program için: standart girdi kapanınca (başlatan program kapandı ya da çöktü) "
                        "süren iş bitince kapanır. Bu kipte sayfalar kapanınca kendiliğinden kapanmaz")

    p = sub.add_parser("skill", help="ajan araçları için beceri dosyasını (SKILL.md) gösterir ya da bir klasöre yazar")
    p.add_argument("--write", dest="yaz", metavar="klasör",
                   help="beceri klasörü (ör. ~/.claude/skills); içine theaipanel/SKILL.md yazılır")
    p.add_argument("--force", action="store_true", help="farklı bir SKILL.md varsa üzerine yazar")

    p = sub.add_parser("integrate", help="paneli ajan araçlarına bağlar: beceri dosyası ve MCP sunucusu "
                                         "(Claude Code, Codex, Antigravity, Kimi Code; VS Code'a yalnız MCP kaydı). "
                                         "Eklenti (plugin) kurmaz; araçta panel zaten eklenti olarak kuruluysa o "
                                         "aracı atlar")
    p.add_argument("--tools", dest="araclar", metavar="araçlar",
                   help="virgülle: claude,codex,agy,kimi,vscode. Verilmezse: bulunan araçlar listelenir ve hangilerine "
                        "kurulacağı sorulur")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--skill-only", dest="yalniz_beceri", action="store_true", help="yalnızca beceri dosyası")
    g.add_argument("--mcp-only", dest="yalniz_mcp", action="store_true", help="yalnızca MCP kaydı")
    p.add_argument("--dry-run", dest="goster", action="store_true", help="yapılacakları yazar, hiçbir şeyi değiştirmez")
    p.add_argument("--force", action="store_true",
                   help="var olan kaydı ve beceri dosyasını yeniler; panel eklenti olarak kurulu olan araca da kurar")

    p = sub.add_parser("uninstall", help="panelin kurduklarını kaldırır; seçeneksiz: integrate kurulumu, araç araç "
                                         "sorar (önce listeler; klasörler Çöp Sepeti'ne taşınır)")
    p.add_argument("--tools", dest="araclar", metavar="araçlar",
                   help="virgülle: claude,codex,agy,kimi,vscode. Verilmezse: kurulu olanlar araç araç listelenir ve "
                        "hangilerinden kaldırılacağı sorulur")
    p.add_argument("--data", dest="veri", action="store_true",
                   help="yalnızca çalışmalar klasöründeki panel çalışmalarını Çöp Sepeti'ne taşır (ayrıca sorulur; "
                        "klasördeki başka dosyalara dokunmaz)")
    p.add_argument("--models", dest="modeller", action="store_true",
                   help="yalnızca panelin indirdiği yerel modelleri siler (ayrıca sorulur)")
    p.add_argument("--self", dest="kendisi", action="store_true",
                   help="panelin kendisini kaldırır: integrate kurulumu, ayarlar, önbellek ve pipx ile kurulduysa "
                        "program (her adım ayrıca sorulur; çalışmalar kalır)")
    p.add_argument("--all", dest="hepsi", action="store_true",
                   help="üç bölümü birden kaldırır: --models, --data ve --self birlikte yazılmış gibi çalışır (bu sırayla; her "
                        "bölüm ayrıca sorulur, --yes bu soruları geçmez)")
    p.add_argument("--dry-run", dest="goster", action="store_true", help="bulunanları yazar, hiçbir şeyi değiştirmez")
    p.add_argument("--yes", action="store_true",
                   help="integrate kurulumu için sormaz (çalışmalar, modeller, ayarlar ve program için yine sorar)")

    p = sub.add_parser("update", help="pazar yerimizdeki araçları (theaipanel, theaiworkers, eklentileri) tek komutla "
                                      "günceller; önce gösterir ve sorar")
    p.add_argument("--check", dest="sadece_bak", action="store_true",
                   help="yalnızca kurulu ve en yeni sürümleri, yapılacakları gösterir; hiçbir şeyi değiştirmez")
    p.add_argument("--yes", action="store_true", help="sormaz")

    sub.add_parser("mcp", help="paneli ajan araçları için MCP sunucusu olarak çalıştırır (stdio)")

    p = sub.add_parser("ollama", help="yerel modeller: Ollama'yı kurar, başlatır; model indirir, listeler, siler "
                                      "(önce boyutu söyler ve sorar)")
    osub = p.add_subparsers(dest="eylem", required=True, metavar="eylem")
    osub.add_parser("status", help="Ollama kurulu mu, çalışıyor mu; kurulu modeller, boş disk ve bellek")
    q = osub.add_parser("install", help="Ollama'yı kurar (macOS: Homebrew ya da resmi uygulama; önce sorar)")
    q.add_argument("--yes", action="store_true", help="sormaz")
    osub.add_parser("start", help="Ollama'yı arka planda başlatır (panel gerektiğinde kendisi de başlatır)")
    osub.add_parser("stop", help="panelin başlattığı Ollama'yı durdurur")
    osub.add_parser("models", help="kurulu modelleri ve boyutlarını listeler")
    q = osub.add_parser("pull", help="bir modeli indirir (önce boyutunu, boş diski ve belleği söyler, sorar)")
    q.add_argument("model", help="model adı, ör. qwen3:14b")
    q.add_argument("--yes", action="store_true", help="sormaz")
    q = osub.add_parser("rm", help="panelin indirdiği bir modeli siler (önce sorar; başka yolla indirilene dokunmaz)")
    q.add_argument("model", help="model adı")
    q.add_argument("--yes", action="store_true", help="sormaz")
    q = osub.add_parser("uninstall", help="Ollama'yı yalnızca panel kurduysa kaldırır (önce sorar); --models ile "
                                          "panelin indirdiği modelleri de siler")
    q.add_argument("--models", action="store_true",
                   help="panelin indirdiği modelleri de siler (ayrıca sorulur; başka yolla indirilenlere dokunmaz)")
    q.add_argument("--yes", action="store_true", help="sormaz")

    p = sub.add_parser("help", help="bütün komutları ve seçeneklerini sayfa sayfa gösterir")
    p.add_argument("konu", nargs="?", metavar="komut", help="yalnızca bu komutun yardımı (ör. review)")

    p = sub.add_parser("preflight", help="her aracın kurulu, oturum açılmış ve çalışır olduğunu dener "
                                         "(kullanım hakkı harcar)")
    p.add_argument("--timeout", type=float, default=600, metavar="saniye", help="her deneme için süre sınırı")

    # Panel çalışırken bilgisayar uyumaz (varsayılan); bu seçenek o çalıştırma için engeli kapatır.
    for ad in ("review", "continue", "finish", "holdout", "verify", "preflight", "ui", "mcp"):
        sub.choices[ad].add_argument("--allow-sleep", dest="allow_sleep", action="store_true",
                                     help="panel çalışırken bilgisayarın uyumasına izin verir (varsayılan: uyumaz)")

    return parser


class _KisaYol:
    """`theaipanel` tek başına: dile göre kısa yol metni (dil seçildikten sonra okunur)."""

    def __str__(self) -> str:
        return _("The AI Panel: metninizi birden çok yapay zekâ modeline inceleten hakem paneli.\n"
                "  İlk deneme (ayar ve abonelik gerekmez): theaipanel demo   (adım adım: theaipanel init --fake)\n"
                "  Kurulu yapay zekâ araçlarınızla: theaipanel doctor, sonra theaipanel setup\n"
                "  Web arayüzü: theaipanel ui\n"
                "  Bütün komutlar: theaipanel help",
                "The AI Panel: a multi-model reviewer panel for your text.\n"
                "  First try (no settings or subscription): theaipanel demo   (step by step: theaipanel init --fake)\n"
                "  With your installed AI tools: theaipanel doctor, then theaipanel setup\n"
                "  Web interface: theaipanel ui\n"
                "  All commands: theaipanel help")


_KISA_YOL = _KisaYol()


def _cmd_yardim(args, parser) -> int:
    from .sayfa import sayfala
    if args.konu:
        sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
        ad = COMMAND_ALIASES.get(args.konu, ESKI_KOMUTLAR.get(args.konu, args.konu))
        ad = next((k for k, v in COMMAND_ALIASES.items() if v == ad), ad)
        if ad not in sub.choices:
            print(_(f"Böyle bir komut yok: {args.konu}. Bütün komutlar: theaipanel help",
                    f"No such command: {args.konu}. All commands: theaipanel help"))
            return 2
        sayfala(sub.choices[ad].format_help())
        return 0
    sayfala(tam_yardim(parser))
    return 0


def _cmd_entegre(args, _parser) -> int:
    from .entegre import TUM_ARACLAR, calistir as entegre_calistir
    araclar = [a.strip() for a in (args.araclar or "").split(",") if a.strip()] or None
    if araclar and any(a not in TUM_ARACLAR for a in araclar):
        print(_(f"Geçersiz araç; seçenekler: {', '.join(TUM_ARACLAR)}",
                f"Invalid tool; choices: {', '.join(TUM_ARACLAR)}"))
        return 2
    try:
        cfg = load_config(args.config, allow_missing=True)
    except (OSError, UnicodeError, yaml.YAMLError):
        cfg = {}
    if not araclar and not args.goster:
        # Kullanıcının onayı olmadan hiçbir araca kurulmaz: --tools ile seçilir ya da sorulur.
        from .entegre import secimi_sor
        if not sys.stdin.isatty():
            print(_("Hangi araçlara kurulacağını --tools ile seçin (ör. --tools claude,codex). Önce görmek için: "
                    "theaipanel integrate --dry-run",
                    "Choose the tools with --tools (e.g. --tools claude,codex). To see them first: "
                    "theaipanel integrate --dry-run"))
            return 2
        araclar = secimi_sor(cfg)
        if not araclar:
            return 0
    return entegre_calistir(cfg, araclar, beceri=not args.yalniz_mcp, mcp=not args.yalniz_beceri,
                            force=args.force, goster=args.goster)


def _cmd_kaldir(args, _parser) -> int:
    from .entegre import TUM_ARACLAR
    from .kaldir import calistir as kaldir_calistir
    araclar = [a.strip() for a in (args.araclar or "").split(",") if a.strip()] or None
    if araclar and any(a not in TUM_ARACLAR for a in araclar):
        print(_(f"Geçersiz araç; seçenekler: {', '.join(TUM_ARACLAR)}",
                f"Invalid tool; choices: {', '.join(TUM_ARACLAR)}"))
        return 2
    try:
        cfg = load_config(args.config, allow_missing=True)
    except (OSError, UnicodeError, yaml.YAMLError):
        # Yapılandırma okunamadı: çalışmalar başka bir klasörde olabilir. Varsayılan klasör yalnızca çalışma
        # listesi için kullanılır; --self hiçbir klasörü bütün olarak taşımaz (kaldir.kendisi_ogeleri).
        print(_("Uyarı: yapılandırma okunamadı; çalışmaların yeri bilinmiyor. Ayarlar klasöründen yalnızca panelin "
                "dosyaları taşınır, önbellek klasörüne dokunulmaz.",
                "Warning: the configuration could not be read; the works' location is unknown. Only the panel's "
                "own files are moved from the settings folder; the cache folder is left alone."))
        cfg = {"works_dir": config.expand(config.DEFAULT_WORKS_DIR), "_calisma_yeri_belirsiz": True}
    if args.hepsi:                      # --all: üç bölüm birden; her biri yine kendi onayını sorar
        args.veri = args.modeller = args.kendisi = True
    if not args.goster and (args.veri or args.modeller or args.kendisi) and not sys.stdin.isatty():
        print(_("--data, --models, --self ve --all her zaman sorar; bir terminalde çalıştırın. Önce görmek için "
                "--dry-run ekleyin.",
                "--data, --models, --self and --all always ask; run them in a terminal. Add --dry-run to see first."))
        return 2
    if not args.goster and not args.yes and not sys.stdin.isatty():
        print(_("Soru sorulamıyor. Önce görmek için: theaipanel uninstall --dry-run; onaylıyorsanız --yes ekleyin "
                "(yalnızca bazı araçlardan kaldırmak için ör. --tools claude,codex --yes).",
                "Cannot ask. To see first: theaipanel uninstall --dry-run; add --yes if you agree "
                "(to remove from some tools only, e.g. --tools claude,codex --yes)."))
        return 2
    return kaldir_calistir(cfg, veri=args.veri, modeller=args.modeller, kendisi=args.kendisi, goster=args.goster,
                           evet=args.yes, araclar=araclar)


def _cmd_guncelle(args, _parser) -> int:
    from .guncelle import calistir as guncelle_calistir
    try:
        cfg = load_config(args.config, allow_missing=True)
    except (OSError, UnicodeError, yaml.YAMLError):
        cfg = {}                                     # yalnızca araç yolları (bins) için okunur
    if not args.sadece_bak and not args.yes and not sys.stdin.isatty():
        print(_("Soru sorulamıyor. Önce görmek için: theaipanel update --check; onaylıyorsanız --yes ekleyin.",
                "Cannot ask. To see first: theaipanel update --check; add --yes if you agree."))
        return 2
    return guncelle_calistir(cfg, sadece_bak=args.sadece_bak, evet=args.yes)


def _cmd_ollama(args, _parser) -> int:
    from .yerel_komut import calistir as yerel_calistir
    try:
        cfg = load_config(args.config, allow_missing=True)
    except (OSError, UnicodeError, yaml.YAMLError):
        cfg = {}
    return yerel_calistir(args, cfg)


def _cmd_doctor(args, _parser) -> int:
    try:
        cfg = load_config(args.config, allow_missing=True)
    except (OSError, UnicodeError, yaml.YAMLError) as e:
        path = pathlib.Path(args.config).expanduser() if args.config else config.DEFAULT_CONFIG
        detail = str(e).split("\n", 1)[0]
        if isinstance(e, yaml.MarkedYAMLError):
            mark = e.problem_mark or e.context_mark
            if mark is not None:
                path = mark.name
            # PyYAML bazı başlıklara dosyadaki etiket veya anchor adını ekler.
            if detail.startswith(("found undefined alias ", "found duplicate anchor ",
                                  "could not determine a constructor for the tag ", "duplicate tag handle ")):
                detail = detail.partition(" '")[0].partition(' "')[0]
        elif isinstance(e, OSError) and e.filename:
            path = e.filename
        print(_(f"Yapılandırma okunamadı: {path}: {detail}", f"Could not read configuration: {path}: {detail}"))
        return 2
    if args.command == "adaptorler":
        return cmd_adaptorler(cfg, as_json=args.json)
    from .doctor import run_doctor
    return run_doctor(cfg, as_json=args.json)


_YAPILANDIRMASIZ = {
    "help": _cmd_yardim,
    "init": lambda args, _p: cmd_init(args),
    "skill": lambda args, _p: cmd_skill(args),
    "setup": lambda args, _p: run_setup(args.config, preset=args.on_ayar, yes=args.yes, force=args.force),
    "entegre": _cmd_entegre,
    "uninstall": _cmd_kaldir,
    "update": _cmd_guncelle,
    "ollama": _cmd_ollama,
    "doctor": _cmd_doctor,
    "adaptorler": _cmd_doctor,
}


def _yapilandirmali(args, cfg) -> int:
    """Yapılandırma dosyası okunmuş (uygulama bağlamı kurulmuş) komutlar."""
    if args.command == "mcp":
        from .mcp_sunucu import calistir as mcp_calistir
        return mcp_calistir(cfg)
    if args.command == "new":
        return cmd_new(args)
    if args.command in ("archive", "unarchive", "delete", "restore", "trash"):
        return cmd_arsiv(args)
    if args.command == "report":
        return cmd_rapor(args)
    if args.command == "export":
        return cmd_export(args)
    if args.command == "demo":
        return cmd_demo(args, cfg)
    if args.command == "ui":
        from .ui.sunucu import calistir
        return calistir(cfg, port=args.port, tarayici=not (args.tarayici_yok or args.json_hazir),
                        config_yolu=pathlib.Path(args.config).expanduser() if args.config else None,
                        json_hazir=args.json_hazir, ebeveyn_stdin=args.ebeveyn_stdin)
    if args.command in ("review", "continue", "finish", "brief", "holdout"):
        return _kilitle(args, cfg)
    return _komut(args, cfg)


def _olcut_hatasi(ad) -> str | None:
    """Ölçüt yoksa kullanıcıya gösterilecek ileti. Klasör ya da kilit açılmadan önce denetlenir."""
    from .config import find_rubric, rubric_names
    if find_rubric(ad) is not None:
        return None
    available = ", ".join(rubric_names()) or _("yok", "none")
    return _(f"ölçüt yok: {ad} (mevcut: {available})", f"Rubric not found: {ad} (available: {available})")


def _kilitle(args, cfg) -> int:
    """Aynı çalışmada web arayüzüyle ya da başka bir komutla çakışmamak için çalışma kilidi."""
    from .kilit import Kilitli, calisma_kilidi
    from .loop import kisa_ad_coz, resolve_run
    from . import round as rnd
    if args.command == "review" and (hata := _olcut_hatasi(args.rubric)):
        print(hata)                       # kilit dosyası ya da yeni klasör bırakmadan
        return 2
    hedef = getattr(args, "run", None) or getattr(args, "hedef", None)
    if not hedef:
        return _komut(args, cfg)
    try:
        run_dir = resolve_run(hedef)
    except FileNotFoundError:
        try:
            hedef = kisa_ad_coz(hedef)
        except FileNotFoundError as e:
            print(e)
            return 2
        p = pathlib.Path(hedef).expanduser()
        cand = p if p.is_dir() else rnd.runs_dir() / hedef
        run_dir = cand if cand.is_dir() else None
    if run_dir is None:
        return _komut(args, cfg)
    if args.command == "review" and not (run_dir / "run.json").exists() \
            and len([p for p in run_dir.glob("metin.*") if p.is_file()]) != 1:
        # Çalışma klasörüne benzemiyor: kilit dosyası bırakmadan, kilitsiz denetimde hatayı bildir.
        return _komut(args, cfg)
    from . import kullanim
    from .config import CalismaAyariBozuk
    from .hizmet.calismalar import calisma_baglami
    try:
        # Tek kilit: ayarların okunması ve işin kendisi aynı kilit altında (arada başka biri ayarı değiştiremez).
        # Web ve MCP işleri aynı ortamı kurar (calisma_baglami). Yeni başlayan çalışmanın ayarları, girdiler
        # denetlendikten sonra ilk çağrıdan önce kaydedilir (create_run).
        with calisma_kilidi(run_dir):
            with calisma_baglami(run_dir, cfg, sabitle=args.command != "brief",
                                 asim_onayli=getattr(args, "sinir_asimi", False)) as (cfg, baglam):
                kod = _komut(args, cfg)
            if baglam.bildirildi:          # sınır bu komutta bir çağrıyı durdurdu
                print(kullanim.asim_yonergesi(run_dir))
            return kod
    except Kilitli:
        print(_(f"Bu çalışma şu an başka bir yerde (or. web arayüzünde) çalışıyor: {run_dir.name}",
                f"This work is running elsewhere right now (e.g. in the web interface): {run_dir.name}"))
        return 2
    except CalismaAyariBozuk as e:
        print(e)
        return 2
    except KeyboardInterrupt:
        return _kesildi(args, run_dir)


def _kesildi(args, run_dir: pathlib.Path) -> int:
    """Ctrl+C: ne olduğu ve nasıl sürdürüleceği. Yanıtı gelmiş hakemler ve kararlar diskte kayıtlıdır."""
    if args.command not in ("review", "continue", "finish"):
        raise KeyboardInterrupt
    if (run_dir / "run.json").exists():
        print("\n" + _(f"Durduruldu. Yanıtı gelmiş hakemler ve kararlarınız kayıtlı. Kaldığı yerden sürdürmek için: "
                       f"theaipanel continue {run_dir.name}",
                       f"Stopped. Reviewers that already answered and your decisions are saved. To resume: "
                       f"theaipanel continue {run_dir.name}"))
    else:
        print("\n" + _("Durduruldu; hiçbir şey gönderilmedi.", "Stopped; nothing was sent."))
    return KESILDI


def _komut(args, cfg) -> int:
    if args.command in ("review", "continue", "preflight", "dogrula", "holdout") and not has_roles(cfg):
        where = cfg.get("_config_path") or _rel(DEFAULT_CONFIG)
        print(_(f"Roller tanımlı değil ({where}): en az bir etkin hakem, editör ve düzeltici gerekli.\n"
                f"Örnek yapılandırma için: theaipanel init   (abonelik olmadan denemek için: theaipanel init --fake)",
                f"No roles defined ({where}): at least one enabled reviewer, an editor and a reviser are needed.\n"
                f"Guided setup: theaipanel setup   (to try without a subscription: theaipanel init --fake)"))
        return 2
    if args.command in ("review", "continue", "preflight", "dogrula", "holdout"):
        from .config import rol_hatalari
        hatalar = rol_hatalari(cfg)
        if hatalar:
            where = cfg.get("_calisma_ayari") or cfg.get("_config_path") or _rel(DEFAULT_CONFIG)
            print(_(f"Ayarlarda düzeltilmesi gerekenler ({where}):", f"Fix these in the settings ({where}):"))
            for h in hatalar:
                print(f"  - {h}")
            return 2

    if args.command == "preflight":
        from .preflight import run_preflight
        return 0 if run_preflight(cfg, timeout=args.timeout) else 1
    if args.command == "review":
        return cmd_review(args, cfg)
    if args.command == "brief":
        return cmd_brief(args, cfg)
    if args.command == "dogrula":
        return cmd_dogrula(cfg, args.araclar)
    if args.command == "holdout":
        return cmd_holdout(args, cfg)
    if args.command in ("continue", "finish", "status"):
        from .loop import continue_run, finish_run, resolve_run
        try:
            run_dir = resolve_run(args.run)
        except FileNotFoundError as e:
            print(e)
            return 2
        if args.command == "continue":
            if args.dogrulama_turu and not _son_taslak_gonderilebilir(run_dir, cfg, args.yes):
                print(_("Durduruldu; hiçbir şey gönderilmedi.", "Stopped; nothing was sent."))
                return 3                  # review, brief ve holdout ile aynı: veri koruma reddi kod 3
            if not _kararlar_gonderilebilir(run_dir, cfg, args.yes):
                print(_("Durduruldu; hiçbir şey gönderilmedi.", "Stopped; nothing was sent."))
                return 3
            # --sinir-asimi: sınır yüzünden çağrılmamış hakemler de yeniden çağrılır.
            return continue_run(run_dir, cfg, retry_reviewers=args.retry_reviewers or args.sinir_asimi,
                                brief_round=args.brief_turu, verify_round=args.dogrulama_turu,
                                partial_reviewers=args.eksik_hakemle, accept_all=args.hepsini_kabul)
        if args.command == "finish":
            return finish_run(run_dir, cfg)
        from .summary import kisa_ve_ayrinti, write_summary
        ozet = write_summary(run_dir)
        kisa, ayrinti = (None, ozet) if args.tam else kisa_ve_ayrinti(ozet)
        if kisa is None:
            print(ozet)
        else:
            print(_(f"Özet: {run_dir.name}\n", f"Summary: {run_dir.name}\n") + "\n" + kisa)
            # Komut satırında sıradaki komutu söyleyen durum satırı (ayrıntılı raporun ilk satırı) da gösterilir.
            durum = next((satir for satir in ayrinti.splitlines() if satir.startswith(("**Durum:**", "**Status:**"))), "")
            if durum:
                print("\n" + durum)
            print(_(f"\nAyrıntılı rapor: theaipanel status {run_dir.name} --full  (dosya: {_rel(run_dir / 'summary.md')})",
                    f"\nDetailed report: theaipanel status {run_dir.name} --full  (file: {_rel(run_dir / 'summary.md')})"))
        _gunluk_ozeti(run_dir)
        from . import kullanim
        for d in kullanim.durum(run_dir, kullanim.limitler(cfg)):
            ad = kullanim.sinir_adi(d["ad"])
            print(_(f"Kullanım sınırı: {ad} {d['kullanilan']}/{d['sinir']} (%{int(d['oran'] * 100)})",
                    f"Usage limit: {ad} {d['kullanilan']}/{d['sinir']} ({int(d['oran'] * 100)}%)"))
        return 0
    return 2


def _son_taslak_gonderilebilir(run_dir: pathlib.Path, cfg: dict, evet: bool) -> bool:
    """Doğrulama turu son taslağı hakemlere ve editöre gönderir; taslak son kabulde elle düzenlenmiş olabilir:
    gönderilmeden önce veri korumasından yeniden geçer."""
    from .config import work_config
    from .guard import check_inputs
    from .round import load_json
    bekleyen = (load_json(run_dir / "run.json", {}) or {}).get("awaiting_final_acceptance")
    if not isinstance(bekleyen, dict) or not bekleyen.get("final_draft"):
        return True                       # son kabul beklenmiyor: continue_run kendi iletisini verir
    yol = run_dir / bekleyen["final_draft"]
    if not yol.is_file():
        return True
    def oku() -> dict[str, str]:
        return {yol.name: yol.read_text(encoding="utf-8")}
    return check_inputs(oku(), work_config(cfg, run_dir), assume_yes=evet, ask=lambda soru: input(soru),
                        yeniden_oku=oku)


def _kararlar_gonderilebilir(run_dir: pathlib.Path, cfg: dict, evet: bool) -> bool:
    """Karar dosyasındaki serbest metin (eylem, not, yazar bilgisi, kendi maddeleri) devam edince modellere gider; dosya
    elle düzenlenmiş olabilir: gönderilmeden önce veri korumasından geçer. Aynı içerik web arayüzünde ya da MCP'de
    onaylandıysa (round.json → veri_onayi) yeniden sorulmaz."""
    import hashlib
    from . import kararlar
    from .config import work_config
    from .guard import check_inputs
    from .hizmet.calismalar import karar_dosyasi
    from .round import load_json
    yol = karar_dosyasi(run_dir)
    if yol is None:
        return True
    ham = yol.read_bytes()
    onayli = (load_json(yol.parent / "round.json", {}) or {}).get("veri_onayi") or {}
    if onayli.get("decisions_sha256") == hashlib.sha256(ham).hexdigest():
        return True
    try:
        doc = kararlar.metinden(ham.decode("utf-8"), yol)
    except (kararlar.GateError, UnicodeDecodeError):
        return True                       # bozuk dosya: continue kendi iletisiyle durur, hiçbir şey gönderilmez
    metin = kararlar.serbest_metin(doc)
    if not metin.strip():
        return True
    ad = f"{yol.parent.name}/{yol.name}"
    return check_inputs({ad: metin}, work_config(cfg, run_dir), assume_yes=evet, ask=lambda soru: input(soru),
                        yeniden_oku=lambda: {ad: metin} if yol.read_bytes() == ham else None)


def _gunluk_ozeti(run_dir: pathlib.Path, son: int = 10) -> None:
    from . import gunluk
    kayitlar = gunluk.oku(run_dir, son)
    z = gunluk.dogrula(run_dir)
    if not kayitlar and z["saglam"]:
        return
    print(_(f"\nKarar günlüğü (son {len(kayitlar)} / {z['kayit']} kayıt, {gunluk.DOSYA}):",
            f"\nDecision log (last {len(kayitlar)} of {z['kayit']} records, {gunluk.DOSYA}):"))
    for k in kayitlar:
        print("  " + gunluk.satir(k))
    if not z["saglam"]:
        print(_(f"UYARI: karar günlüğünün zinciri {z['kirik']}. kayıtta kırık (kayıt silinmiş ya da değiştirilmiş).",
                f"WARNING: the decision log chain breaks at record {z['kirik']} (a record was removed or changed)."))


def cmd_adaptorler(cfg: dict, *, as_json: bool = False) -> int:
    from .adapters import ADAPTERS, catalog
    from .config import ek_env

    bins = cfg.get("bins") or {}
    rows = []
    for info in catalog():
        command = bins.get(info.name, info.bin_name)
        rows.append({
            "name": info.name,
            "brand": info.brand,
            # CLI'sız (yerleşik) araçta, ör. Ollama, kurulu olup olmadığını aracın kendisi söyler.
            "installed": bool(shutil.which(command)) if command else (
                info.bin_name is None and ADAPTERS[info.name].kurulu_mu()),
            # Eforu CLI'ın kendisi doğruluyorsa (Codex) Ayarlar ekranının önerdiği düzeyler gösterilir.
            "efforts": info.efforts or info.effort_choices,
            "can_edit": info.can_edit,
            "prompt_channel": info.prompt_channel,
            "data_note": info.data_note if as_json else info.note(ek=ek_env(cfg, info.name)),
            "endpoint": ADAPTERS[info.name].configured_endpoint(cfg),
        })

    if as_json:
        print(json.dumps(rows, indent=2))
    else:
        print(_("Ad | Marka | Kurulu | Çaba düzeyleri | Düzeltici | İstem kanalı | Veri notu",
                "Name | Brand | Installed | Efforts | Reviser | Prompt channel | Data note"))
        yes, no = _("evet", "yes"), _("hayır", "no")
        for row in rows:
            installed = yes if row["installed"] else no
            can_edit = yes if row["can_edit"] else no
            efforts = ", ".join(row["efforts"]) or "-"
            kanal = row["prompt_channel"].replace("arguman", _("argüman", "argument"))
            print(f"{row['name']} | {row['brand']} | {installed} | {efforts} | {can_edit} | "
                  f"{kanal} | {row['data_note']}")
    return 0


def _example(name: str) -> pathlib.Path:
    """Paketle gelen örnek dosya."""
    return EXAMPLES_DIR / name


def apply_config(cfg: dict) -> None:
    """Çalışmalar klasörü ve isteğe bağlı git sürümlemesi."""
    from . import uygulama
    uygulama.kur(cfg)


def cmd_init(args) -> int:
    target = DEFAULT_CONFIG
    if args.config:
        target = pathlib.Path(args.config).expanduser()
    if target.exists() and not args.force:
        print(_(f"Zaten var: {_rel(target)} (üzerine yazmak için --force)", f"Already exists: {_rel(target)} (use --force to overwrite)"))
        return 2
    src = _example("config-sahte.yaml" if args.sahte else "config-ornek.yaml")
    text = src.read_text(encoding="utf-8")
    if args.works_dir:
        # JSON dizgesi geçerli bir YAML dizgesidir: ":" , "#" ya da boşluk içeren yol da olduğu gibi okunur.
        text = re.sub(r"^works_dir:.*$", lambda _m: "works_dir: " + json.dumps(args.works_dir, ensure_ascii=False),
                      text, count=1, flags=re.M)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(_(f"Yazıldı: {_rel(target)}", f"Written: {_rel(target)}"))
    if args.sahte:
        print(_("Bütün roller sahte (demo) araçta: gerçek model çağrılmaz, abonelik gerekmez.", "Every role uses the fake (demo) adapter: no real model is called, no subscription needed."))
    else:
        print(_("Dosyayı açıp kurulu CLI'larınıza göre rolleri (hakemler, editör, düzeltici) düzenleyin; "
                "sonra: theaipanel preflight",
                "Open the file and edit the roles (reviewers, editor, reviser) for your installed CLIs; "
                "then: theaipanel preflight"))
    print(_("İlk çalışma için: theaipanel new <ad> --text <taslak.md>   (denemek için: --example)", "First work: theaipanel new <name> --text <draft.md>   (to try: --example)"))
    return 0


def cmd_arsiv(args) -> int:
    from . import arsiv
    from . import round as rnd
    try:
        if args.command == "trash":
            liste = arsiv.cop_listesi()
            if not liste:
                print(_("Çöp kutusu boş.", "The trash is empty."))
            for o in liste:
                print(_(f"{o['cop_ad']}  ({o['ad']}; {o['kalan_gun']} gün sonra kalıcı silinir)",
                        f"{o['cop_ad']}  ({o['ad']}; deleted for good in {o['kalan_gun']} days)"))
            return 0
        if args.command == "restore":
            ad = arsiv.geri_al(args.ad)
            print(_(f"Geri getirildi: {ad}", f"Restored: {ad}"))
            return 0
        run_dir = pathlib.Path(rnd.runs_dir()) / args.ad
        if not args.ad or "/" in args.ad or "\\" in args.ad or args.ad.startswith(".") or not run_dir.is_dir() \
                or run_dir.is_symlink():
            print(_(f"Çalışma bulunamadı: {args.ad}", f"Work not found: {args.ad}"))
            return 2
        if args.command == "archive":
            arsiv.arsivle(run_dir)
            print(_(f"Arşivlendi: {args.ad} (geri almak için: theaipanel unarchive {args.ad})",
                    f"Archived: {args.ad} (to undo: theaipanel unarchive {args.ad})"))
        elif args.command == "unarchive":
            arsiv.arsivden_cikar(run_dir)
            print(_(f"Listeye geri geldi: {args.ad}", f"Back in the list: {args.ad}"))
        else:
            if not args.yes:
                if not sys.stdin.isatty():
                    print(_("Onay için --yes ekleyin.", "Add --yes to confirm."))
                    return 2
                cevap = input(_(f"'{args.ad}' çöp kutusuna taşınsın mı? [e/H] ", f"Move '{args.ad}' to the trash? [y/N] "))
                if cevap.strip().lower() not in ("e", "evet", "y", "yes"):
                    print(_("Vazgeçildi.", "Cancelled."))
                    return 1
            cop_ad = arsiv.sil(run_dir)
            print(_(f"Çöp kutusuna taşındı: {cop_ad}. {arsiv.COP_GUN} gün içinde geri alabilirsiniz: "
                    f"theaipanel restore {cop_ad}",
                    f"Moved to the trash: {cop_ad}. You can restore it for {arsiv.COP_GUN} days: "
                    f"theaipanel restore {cop_ad}"))
    except arsiv.ArsivHatasi as e:
        print(e)
        return 2
    return 0


def cmd_dogrula(cfg, araclar: str | None = None) -> int:
    """PANEL_REAL=1 ile bütün testler; hepsi geçerse kurulu CLI sürümleri doğrulanmış olarak kaydedilir."""
    import unittest
    from .config import PACKAGE_DIR
    from .conditions import (ATLAMA_DUZELTICI_DEGIL, ATLAMA_HAKEM_DEGIL, VERIFIED_FILE, installed_versions,
                             record_verified)
    tests = PACKAGE_DIR.parent.parent / "tests"
    if not (tests / "test_real.py").is_file():
        print(_("Gerçek CLI testleri yalnızca kaynak depodan kurulumda çalışır: pipx ya da pip ile kurulan pakette "
                "tests/ klasörü yoktur.",
                "Real CLI tests only run from a source checkout: the pipx or pip package has no tests/ folder."))
        print(_("Çalıştırmak için depoyu indirip içinden kurun:\n"
                "  git clone https://github.com/Ahmopasha/theaipanel && cd theaipanel\n"
                "  python3 -m venv .venv && .venv/bin/pip install -e .\n"
                "  .venv/bin/theaipanel verify",
                "To run them, clone the repository and install from it:\n"
                "  git clone https://github.com/Ahmopasha/theaipanel && cd theaipanel\n"
                "  python3 -m venv .venv && .venv/bin/pip install -e .\n"
                "  .venv/bin/theaipanel verify"))
        return 2
    secili = {x.strip() for x in (araclar or "").split(",") if x.strip()}
    surumler = installed_versions(cfg)
    # CLI'sız (yerleşik) araçlar da sınanır (ör. Ollama); sürümleri kaydedilmez, yalnızca gösterilir.
    from .adapters import ADAPTERS
    from .conditions import roles
    for e in roles(cfg).values():
        cls = ADAPTERS.get(e.get("adapter"))
        if cls is not None and cls.info.yerlesik and e["adapter"] not in surumler:
            surumler[e["adapter"]] = cls.yerlesik_surum(cfg)
    if secili - set(surumler):
        print(_(f"Bilinmeyen ya da kurulu olmayan CLI: {', '.join(sorted(secili - set(surumler)))}",
                f"Unknown or not installed CLI: {', '.join(sorted(secili - set(surumler)))}"))
        return 2
    from .conditions import sinanan_araclar
    rollu = sinanan_araclar(cfg)
    if secili:      # yalnızca bu yapılandırmada bir rolü olan araçlar sınanabilir (yoksa test koşmadan kaydedilirdi)
        if secili - rollu:
            print(_(f"Bu yapılandırmada hakem ya da düzeltici olmayan araç: {', '.join(sorted(secili - rollu))}",
                    f"Not a reviewer or the reviser in this configuration: {', '.join(sorted(secili - rollu))}"))
            return 2
    print(_("Kurulu sürümler: ", "Installed versions: ") + ", ".join(f"{k} {v}" for k, v in surumler.items()
                                                                  if not secili or k in secili))
    print(_("Gerçek CLI testleri çalışıyor (kullanım hakkı harcar, birkaç dakika sürer)...", "Running the real CLI tests (uses quota, takes a few minutes)..."))
    saved = {k: os.environ.get(k) for k in ("PANEL_REAL", "PANEL_REAL_CONFIG", "PANEL_REAL_ARACLAR")}
    os.environ["PANEL_REAL"] = "1"
    if cfg.get("_config_path"):       # testler kullanıcının seçtiği yapılandırmayla (--config) çalışır
        os.environ["PANEL_REAL_CONFIG"] = cfg["_config_path"]
    if secili:
        os.environ["PANEL_REAL_ARACLAR"] = ",".join(sorted(secili))
    try:
        if secili:                      # yalnızca gerçek CLI testleri; seçilmeyen rollerin testleri atlanır
            suite = unittest.defaultTestLoader.discover(str(tests), pattern="test_real.py", top_level_dir=str(tests.parent))
        else:
            suite = unittest.defaultTestLoader.discover(str(tests), top_level_dir=str(tests.parent))
        result = unittest.TextTestRunner(verbosity=1).run(suite)
    finally:                            # ortam eski hâline döner (ör. MCP sunucusu içinden çağrıldığında)
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    beklenen = {ATLAMA_HAKEM_DEGIL, ATLAMA_DUZELTICI_DEGIL} if secili else set()
    if not result.wasSuccessful() or any(neden not in beklenen for _t, neden in result.skipped) or result.testsRun - len(result.skipped) < 1:
        print(_("Testler geçmedi (ya da atlanan var); doğrulanmış sürümler DEĞİŞTİRİLMEDİ.", "Tests failed (or some were skipped); verified versions were NOT changed."))
        return 1
    record_verified(cfg, only=(secili or rollu) & rollu)    # yalnız gerçekten sınanan araçlar
    print(_(f"Tamam: sürümler {_rel(VERIFIED_FILE)} dosyasına yazıldı.", f"Done: versions written to {_rel(VERIFIED_FILE)}."))
    return 0


def cmd_rapor(args) -> int:
    """Kim ne yaptı raporu: tek çalışma ya da --all ile bütün çalışmalar."""
    from . import performans
    from . import round as rnd
    from .loop import resolve_run
    if bool(args.run) == bool(args.hepsi):
        print(_("Bir çalışma adı verin ya da bütün çalışmalar için --all kullanın (ör. theaipanel report yedek).",
                "Give a work name, or use --all for every work (e.g. theaipanel report yedek)."))
        return 2
    if args.hepsi:
        dizinler = performans.tum_calismalar(pathlib.Path(rnd.runs_dir()))
        if not dizinler:
            print(_("En az bir turu çalışmış bir çalışma yok.", "There is no work with at least one finished round."))
            return 1
        rapor = performans.birlestir([performans.hesapla(d) for d in dizinler])
    else:
        try:
            rapor = performans.hesapla(resolve_run(args.run))
        except FileNotFoundError as e:
            print(e)
            return 2
    if args.json:
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
    else:
        print("\n".join(performans.markdown(rapor)).rstrip())
    if args.svg:
        hedef = pathlib.Path(args.svg).expanduser()
        try:
            hedef.write_text(performans.svg(rapor), encoding="utf-8")
        except OSError as e:
            print(_(f"Görsel yazılamadı: {e}", f"Could not write the image: {e}"))
            return 1
        if not args.json:
            print(_(f"Görsel yazıldı: {config.gosterim_yolu(hedef)}", f"Image written: {config.gosterim_yolu(hedef)}"))
    return 0


def cmd_holdout(args, cfg) -> int:
    from . import holdout as ho
    from .loop import resolve_run, write_final_review
    from .round import load_run
    try:
        run_dir = resolve_run(args.run)
    except FileNotFoundError as e:
        print(e)
        return 2
    entry = ho.holdout_cfg(cfg)
    if not entry.get("adapter") or not cfg["bins"].get(entry["adapter"]):
        print(_("Bağımsız hakem kurulu değil (config.yaml → holdout.adapter ve bins).", "No holdout reviewer configured (config.yaml → holdout.adapter and bins)."))
        return 2
    who = f"{entry['adapter']} · {entry.get('model') or _('varsayılan', 'default')} / {entry.get('effort') or '-'}"
    if args.ac or args.kapat:
        meta = ho.set_enabled(run_dir, bool(args.ac))
        state = _("AÇIK", "ON") if args.ac else _("KAPALI", "OFF")
        print(_(f"Bağımsız hakem ({who}) bu çalışmada {state}: {run_dir.name}",
                f"Holdout reviewer ({who}) for this work is {state}: {run_dir.name}"))
        if args.ac and (meta.get("finished") or meta.get("awaiting_final_acceptance")):
            print(_(f"Çalışma zaten bitiş aşamasında; hemen çalıştırmak için: theaipanel holdout {run_dir.name} --now", f"The work is already finishing; to run it now: theaipanel holdout {run_dir.name} --now"))
        elif args.ac:
            print(_("Panelin kendi bitişinde (son kabulden önce) bir kez çalışacak.", "It will run once when the panel finishes (before final acceptance)."))
        return 0
    if args.simdi:
        from .config import work_config
        from .guard import check_inputs
        final_draft = ho.current_final_draft(run_dir)
        # Son taslak bağımsız hakeme gider; son kabulde elle düzenlenmiş olabilir: önce veri korumasından geçer.
        def oku() -> dict[str, str]:
            return {final_draft.name: final_draft.read_text(encoding="utf-8")}
        if not check_inputs(oku(), work_config(cfg, run_dir), assume_yes=getattr(args, "yes", False),
                            ask=lambda soru: input(soru), yeniden_oku=oku):
            print(_("Durduruldu; hiçbir şey gönderilmedi.", "Stopped; nothing was sent."))
            return 3
        rec = ho.run_holdout(run_dir, final_draft, cfg)
        if rec is None:          # kullanım sınırı yüzünden çağrı yapılmadı
            return 1
        meta = load_run(run_dir)
        accept = meta.get("awaiting_final_acceptance")
        if accept and (run_dir / accept["final_draft"]) == final_draft:
            # Etkin rolün izi kayda da yazılır: sonradan ayarsız yeniden yazılan rapor aynı sonucu seçer.
            accept["holdout_rol_izi"] = ho.etkin_rol_izi(run_dir, cfg)
            from .jsonx import write_json
            write_json(run_dir / "run.json", meta)
            write_final_review(run_dir, final_draft, accept["reason"], cfg)   # son-kabul.md'ye eklensin
        if rec.get("ok"):
            print(_(f"Rapor: {run_dir / rec['md']}", f"Report: {run_dir / rec['md']}"))
        return 0 if rec.get("ok") else 1
    meta = load_run(run_dir)
    print(_(f"Bağımsız hakem: {who}", f"Holdout reviewer: {who}"))
    state = _("AÇIK", "ON") if ho.is_enabled(meta, cfg) else _("kapalı", "off")
    every = _(" (config: bütün çalışmalarda açık)", " (config: on for every work)") if entry.get("enabled") else ""
    print(_(f"Bu çalışmada: {state}{every}", f"For this work: {state}{every}"))
    rec = ho.last_result(run_dir)
    print(_("Son sonuç: ", "Last result: ") + (ho.note(rec) if rec else _("yok", "none")))
    return 0


def cmd_new(args) -> int:
    from . import round as rnd

    src = None
    showcase = None
    word_sonucu = None
    if getattr(args, "vitrin", False):
        showcase = _example("vitrin/metin.md").parent
        src = showcase / "metin.md"
    elif args.ornek:
        src = _example("ornek-metin.md")
    elif args.metin:
        src = pathlib.Path(args.metin).expanduser().resolve()
        if not src.is_file():
            print(_(f"dosya yok: {src}", f"no such file: {src}"))
            return 2
        # Web arayüzü ve ajan araçlarıyla aynı kural: düz metin (.md, .txt, .tex; UTF-8) ya da Word belgesi (.docx).
        if src.suffix.lower() == ".docx":
            from . import word
            try:
                word_sonucu = word.docx_metni(src)
            except (OSError, word.DocxHatasi) as e:
                print(_(f"Word belgesi okunamadı: {src.name}: {e}", f"could not read the Word document: {src.name}: {e}"))
                return 2
            if not word_sonucu.metin.strip():
                print(_(f"Word belgesinde okunabilir metin bulunamadı: {src.name}",
                        f"no readable text was found in the Word document: {src.name}"))
                return 2
        elif src.suffix.lower() not in (".md", ".txt", ".tex"):
            print(_(f"desteklenmeyen dosya türü: {src.name}. Panel düz metin (.md, .txt, .tex) ve Word belgesi "
                    f"(.docx) okur; PDF ya da eski .doc belgesini önce bunlardan biri olarak kaydedin.",
                    f"unsupported file type: {src.name}. The panel reads plain text (.md, .txt, .tex) and Word "
                    f"documents (.docx); save a PDF or an old .doc file as one of these first."))
            return 2
        try:
            if word_sonucu is None and not src.read_text(encoding="utf-8").strip():
                print(_(f"dosya boş: {src.name}. İçinde incelenecek metin yok; çalışma açılmadı.",
                        f"the file is empty: {src.name}. There is no text to review; no work was created."))
                return 2
        except (OSError, UnicodeDecodeError):
            print(_(f"dosya UTF-8 düz metin olarak okunamadı: {src.name}",
                    f"the file could not be read as UTF-8 plain text: {src.name}"))
            return 2
    work = rnd.new_work_dir(args.ad)
    work.mkdir(parents=True)
    from .sahiplik import isaretle
    isaretle(work)
    template = TEMPLATES_DIR / "brief.md"
    if not showcase:
        shutil.copyfile(template if template.is_file() else TEMPLATES_DIR / "brief.md", work / "brief.md")
    if word_sonucu is not None:
        (work / "metin.md").write_text(word_sonucu.metin, encoding="utf-8")
    elif src:
        shutil.copyfile(src, work / f"metin{src.suffix.lower() or '.md'}")
    if showcase:
        # Hakemlere yalnızca metin.* ve brief.md gider; cevap anahtarı klasörde durur ama isteme girmez.
        shutil.copyfile(showcase / "brief.md", work / "brief.md")
        shutil.copyfile(showcase / "cevap-anahtari.md", work / "cevap-anahtari.md")
    rel = _rel(work)
    rubrics = ", ".join(shown_rubric_names())
    print(_(f"Yeni çalışma: {rel}", f"New work: {rel}"))
    if word_sonucu is not None:
        resim = (_(f" {word_sonucu.atlanan_resim} resim alınmadı.", f" {word_sonucu.atlanan_resim} image(s) were skipped.")
                 if word_sonucu.atlanan_resim else "")
        print(_(f"Word belgesi Markdown'a çevrildi: {rel}/metin.md.{resim} Dipnotlar, yorumlar ve üstbilgi de "
                f"alınmaz; incelemeyi başlatmadan önce metne bir göz atın.",
                f"The Word document was converted to Markdown: {rel}/metin.md.{resim} Footnotes, comments and "
                f"headers are not included either; look over the text before starting the review."))
    print(_("Sıradaki adımlar:", "Next steps:"))
    step = 1
    if not src:
        print(_(f"  {step}. Metninizi {rel}/metin.md olarak kaydedin (.tex ya da .txt de olur).", f"  {step}. Save your text as {rel}/metin.md (.tex or .txt also work)."))
        step += 1
    if showcase:
        print(_(f"  {step}. theaipanel review {rel} --rubric genel; sonra {rel}/tur-01/editor.md'yi "
                f"{rel}/cevap-anahtari.md ile karşılaştırın (sahte araç yalnızca akışı gösterir).",
                f"  {step}. theaipanel review {rel} --rubric general; then compare {rel}/tur-01/editor.md with "
                f"{rel}/cevap-anahtari.md (the fake adapter only shows the flow)."))
        return 0
    print(_(f"  {step}. {rel}/brief.md'yi doldurun (amaç, okur, kalite çıtası, başarısızlık ölçütleri, teslim, uzunluk sınırı).", f"  {step}. Fill in {rel}/brief.md (purpose, reader, quality bar, failure criteria, delivery, length limit)."))
    print(_(f"  {step + 1}. theaipanel review {rel} --rubric <ölçüt>   (ölçütler: {rubrics}; kararsızsanız genel)", f"  {step + 1}. theaipanel review {rel} --rubric <rubric>   (rubrics: {rubrics}; genel if unsure)"))
    return 0


def cmd_demo(args, cfg) -> int:
    """Örnek çalışma: pakette gelen kısa metin, deneme aracıyla. Genel ayarlara ve hesaplara dokunmaz."""
    from .hizmet import ornek
    from .hizmet.calismalar import calisma_baglami
    from .hizmet.hatalar import HizmetHatasi
    from .kilit import Kilitli, calisma_kilidi
    try:
        work = ornek.olustur(cfg)
    except (HizmetHatasi, OSError) as e:
        print(_(f"Örnek çalışma açılamadı: {e}", f"Could not create the example work: {e}"))
        return 2
    print(_(f"Örnek çalışma: {_rel(work)}", f"Example work: {_rel(work)}"))
    print(_("Bu çalışma deneme aracıyla çalışır: gerçek model çağrılmaz, hiçbir yere veri gönderilmez, kotanızdan "
            "harcanmaz. Bulgular önceden yazılmıştır; amaç akışı göstermektir.",
            "This work runs with the trial tool: no real model is called, nothing is sent anywhere and no quota is "
            "used. The findings are pre-written; the aim is to show the flow."))
    try:
        with calisma_kilidi(work), calisma_baglami(work, cfg) as (etkin, _baglam):
            kod = ornek.ilk_tur(work, etkin, print)
    except Kilitli:
        print(_(f"Bu çalışma şu an başka bir yerde çalışıyor: {work.name}", f"This work is running elsewhere: {work.name}"))
        return 2
    if kod != 0:
        return kod
    acilsin = not args.arayuz_yok and sys.stdout.isatty() and sys.stdin.isatty()
    if not acilsin:
        print(_(f"Karar adımını tarayıcıda görmek için: theaipanel ui   (komut satırından: theaipanel status {work.name})",
                f"To see the decision step in the browser: theaipanel ui   (from the terminal: theaipanel status {work.name})"))
        return 0
    print(_("Karar adımı tarayıcınızda açılıyor. Bir maddeyi kabul, birini ret edip \"Devam et\" düğmesine basın.",
            "The decision step is opening in your browser. Accept one item, reject one, then press \"Continue\"."))
    from .ui.sunucu import calistir
    return calistir(cfg, config_yolu=pathlib.Path(args.config).expanduser() if args.config else None,
                    acilis=f"/calisma/{work.name}")


def cmd_export(args) -> int:
    """Son metni (bitmediyse güncel taslağı) Word belgesi olarak yazar. Model çağırmaz."""
    from . import word
    from .hizmet.calismalar import word_kaynagi
    from .hizmet.hatalar import HizmetHatasi
    from .loop import kisa_ad_coz, resolve_run
    from . import round as rnd
    try:
        try:
            run_dir = resolve_run(args.run)
        except FileNotFoundError:            # henüz başlatılmamış çalışma: metni yine de Word'e yazılabilir
            aday = pathlib.Path(kisa_ad_coz(args.run)).expanduser()
            run_dir = aday if aday.is_dir() else rnd.runs_dir() / aday.name
            if not run_dir.is_dir():
                raise
        metin, ad = word_kaynagi(run_dir)
    except (FileNotFoundError, HizmetHatasi) as e:
        print(e)
        return 2
    hedef = pathlib.Path(args.cikti).expanduser() if args.cikti else run_dir / ad.removeprefix(run_dir.name + "-")
    if hedef.suffix.lower() != ".docx":
        print(_(f"çıktı dosyasının uzantısı .docx olmalı: {hedef.name}", f"the output file must end in .docx: {hedef.name}"))
        return 2
    try:
        word.docx_yaz(metin, hedef)
    except OSError as e:
        print(_(f"Word belgesi yazılamadı: {e}", f"could not write the Word document: {e}"))
        return 2
    print(_(f"Word belgesi yazıldı: {_rel(hedef)}", f"Word document written: {_rel(hedef)}"))
    return 0


def cmd_brief(args, cfg) -> int:
    from .brief import update_brief
    from .guard import check_inputs
    from .loop import resolve_run

    try:
        run_dir = resolve_run(args.run)
    except FileNotFoundError as e:
        print(e)
        return 2
    new = pathlib.Path(args.yeni).expanduser().resolve()
    if not new.is_file():
        print(_(f"dosya yok: {new}", f"no such file: {new}"))
        return 2

    def oku() -> dict[str, str]:
        return {new.name: new.read_text(encoding="utf-8")}
    if not check_inputs(oku(), cfg, assume_yes=args.yes, yeniden_oku=oku):
        print(_("Durduruldu; hiçbir şey gönderilmedi.", "Stopped; nothing was sent."))
        return 3

    def confirm(question: str) -> bool:
        if args.onayla:
            return True
        if not sys.stdin.isatty():
            print(_("Etkileşimsiz kabuk: onay için --confirm ekleyin.", "Non-interactive shell: add --confirm to approve."))
            return False
        return input(f"{question} {_('[e/H]', '[y/N]')} ").strip().lower() in ("e", "evet", "y", "yes")
    return update_brief(run_dir, new, args.gerekce, confirm)


def cmd_review(args, cfg) -> int:
    from . import round as rnd
    from .guard import check_inputs

    from .loop import kisa_ad_coz
    if hata := _olcut_hatasi(args.rubric):
        print(hata)
        return 2
    try:
        hedef = kisa_ad_coz(args.hedef)
    except FileNotFoundError as e:
        print(e)
        return 2
    target = pathlib.Path(hedef).expanduser()
    if not target.exists() and (rnd.runs_dir() / hedef).exists():
        target = rnd.runs_dir() / hedef
    target = target.resolve()

    if target.is_dir():                       # çalışma klasörü: metin.* + brief.md
        if args.brief:
            print(_("Çalışma klasörü verildiğinde görev tanımı, klasördeki brief.md'dir; --brief kullanmayın.", "With a work folder the brief is its brief.md; do not use --brief."))
            return 2
        if (target / "run.json").exists():
            print(_(f"Bu çalışma zaten başlatılmış. Devam için: theaipanel continue {target.name}", f"This work has already started. To continue: theaipanel continue {target.name}"))
            return 2
        drafts = sorted(p for p in target.glob("metin.*") if p.is_file())
        if len(drafts) != 1:
            found = ", ".join(p.name for p in drafts) or _("yok", "none")
            print(_(f"{_rel(target)} içinde tek bir metin dosyası olmalı "
                    f"(metin.md, metin.tex ya da metin.txt); bulunan: {found}",
                    f"{_rel(target)} must contain exactly one text file "
                    f"(metin.md, metin.tex or metin.txt); found: {found}"))
            return 2
        draft, brief, work = drafts[0], target / "brief.md", target
        if config.bos_rol_ayari(target):
            print(_("Not: bu çalışmanın ayar dosyasında roller boş (kurulumdan önce yazılmış); roller genel "
                    "yapılandırmadan alınıp çalışmaya yeniden yazılacak.",
                    "Note: this work's settings file has empty roles (written before setup); the roles are taken "
                    "from the general configuration and written to the work again."))
    elif target.is_file():                    # eski yol: dosya + --brief → yeni çalışma klasörü
        if not args.brief:
            print(_("Dosya verdiyseniz --brief gerekli. Daha kolayı: theaipanel new <ad> ile bir çalışma klasörü açın.", "With a file, --brief is required. Easier: create a work folder with theaipanel new <name>."))
            return 2
        draft, brief, work = target, pathlib.Path(args.brief).expanduser().resolve(), None
    else:
        print(_(f"bulunamadı: {args.hedef}", f"not found: {args.hedef}"))
        return 2
    if not brief.is_file():
        print(_(f"görev tanımı yok: {brief}", f"no brief: {brief}"))
        return 2

    # Girdiler dosya adına göre değil görevine göre ayrılır: taslak ile görev tanımı aynı adı taşısa da
    # (ör. taslak/not.md ve gorev/not.md) biri ötekini ezip taramadan kaçamaz.
    def oku() -> dict[str, str]:
        return {_(f"metin ({draft.name})", f"text ({draft.name})"): draft.read_text(encoding="utf-8"),
                _(f"görev tanımı ({brief.name})", f"brief ({brief.name})"): brief.read_text(encoding="utf-8"),
                **user_rubric_text(args.rubric)}
    if not draft.read_text(encoding="utf-8").strip():
        print(_(f"metin boş: {_rel(draft)}. Metninizi bu dosyaya yazıp yeniden çalıştırın; hiçbir şey gönderilmedi.",
                f"the text is empty: {_rel(draft)}. Write your text in this file and run again; nothing was sent."))
        return 2
    from .hizmet.calismalar import calisma_baglami, doldurulmamis_brief_notu, ilk_turu_baslat
    if not_ := doldurulmamis_brief_notu(brief.read_text(encoding="utf-8")):
        print(not_)
    if not check_inputs(oku(), cfg, assume_yes=args.yes, yeniden_oku=oku):
        print(_("Durduruldu; hiçbir şey gönderilmedi.", "Stopped; nothing was sent."))
        return 3

    def baslat(hedef_klasor, cfg) -> int:
        print(_(f"Çalışma: {_rel(hedef_klasor)}", f"Work: {_rel(hedef_klasor)}"))
        from .hizmet.calismalar import cagri_tahmini
        print(cagri_tahmini({**cfg, "max_rounds": args.max_rounds or cfg.get("max_rounds")}))
        try:            # web ve MCP ile aynı başlatma işlevi
            return ilk_turu_baslat(hedef_klasor, draft, brief, args.rubric, cfg, print,
                                   max_rounds=args.max_rounds, gate=args.gate)
        except (FileNotFoundError, FileExistsError) as e:
            print(e)
            return 2

    if work is not None:            # klasör hedefi: _kilitle bu çalışmayı ve kullanım kaydını zaten açtı
        return baslat(work, cfg)
    from .kilit import Kilitli, calisma_kilidi
    work = rnd.new_work_dir(draft.stem)       # dosya + --brief: yeni klasör; oluşturma ve ilk tur kilit altında
    try:
        with calisma_kilidi(work), calisma_baglami(work, cfg, sabitle=False) as (cfg, _baglam):
            return baslat(work, cfg)
    except Kilitli:
        print(_(f"Bu çalışma şu an başka bir yerde çalışıyor: {work.name}",
                f"This work is running elsewhere right now: {work.name}"))
        return 2
    except KeyboardInterrupt:
        return _kesildi(args, work)



if __name__ == "__main__":
    sys.exit(main())
