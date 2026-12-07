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
from .setup import PRESETS, run_setup

# İngilizce eşanlamlılar: alt komutlar ve ön ayar adları.
COMMAND_ALIASES = {"verify": "dogrula", "adapters": "adaptorler", "beceri": "skill", "integrate": "entegre",
                   "key": "anahtar"}
PRESET_ALIASES = {"economy": "ekonomik", "balanced": "dengeli", "thorough": "titiz"}


def _rel(p: pathlib.Path) -> str:
    """Kullanıcının bulunduğu klasöre göreli yol (dışındaysa ~ ile kısaltılmış tam yol)."""
    try:
        return str(p.resolve().relative_to(pathlib.Path.cwd().resolve()))
    except ValueError:
        home = str(pathlib.Path.home())
        s = str(p)
        return "~" + s[len(home):] if s.startswith(home + "/") else s


def _choose_language(argv: list[str] | None) -> None:
    """Yardım metinleri yapılandırma okunmadan kurulduğu için dil önce seçilir: --config (ya da varsayılan
    dosya) içinden yalnızca ui_language okunur."""
    from . import dil
    # Asıl ayrıştırıcıyla aynı kurallar: kısaltma (--conf=...) kabul edilir; alt komuttan sonraki ya da
    # "--"dan sonraki argümanlar (ör. bir çalışma adı) yapılandırma yolu sayılmaz.
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config")
    args = list(sys.argv[1:] if argv is None else argv)
    head = []
    for a in args:
        takes_value = bool(head) and "=" not in head[-1] and len(head[-1]) > 2 and "--config".startswith(head[-1])
        if a == "--" or (not a.startswith("-") and not takes_value):
            break   # alt komut (ya da "--") başladı
        head.append(a)
    try:
        ns, _rest = pre.parse_known_args(head)
    except SystemExit:
        ns = argparse.Namespace(config=None)
    dil.set_language(dil.resolve(dil.peek_config_language(ns.config or DEFAULT_CONFIG)))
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
        print(_(f"Beceri zaten guncel: {_rel(hedef)}", f"The skill is already up to date: {_rel(hedef)}"))
        return 0
    print(_(f"Beceri yazildi: {_rel(hedef)}\nYeni bir ajan oturumunda \"bu metni panele inceletelim\" gibi bir "
            f"istekle calisir. Kapi kararlari yine sizdedir. Butun araclar icin: theaipanel entegre",
            f"Skill written: {_rel(hedef)}\nIn a new agent session it runs on a request like \"have the panel review this "
            f"text\". Gate decisions stay with you. For every tool: theaipanel integrate"))
    return 0


def main(argv: list[str] | None = None) -> int:
    _choose_language(argv)
    parser = argparse.ArgumentParser(prog="theaipanel", description=_(
        "The AI Panel: cok modelli hakem paneli (ayrinti: README.md)",
        "The AI Panel: multi-model reviewer panel (details: README.md)"))
    parser.add_argument("--version", action="version", version=f"theaipanel {__version__}")
    parser.add_argument("--config", help=_(f"config.yaml yolu (varsayilan: {_rel(DEFAULT_CONFIG)})",
                                           f"path to config.yaml (default: {_rel(DEFAULT_CONFIG)})"))
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help=_("ornek bir config.yaml yazar (kullanici yapilandirmasi)", "writes an example config.yaml (user configuration)"))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--sahte", "--fake", dest="sahte", action="store_true",
                   help=_("butun rolleri sahte (demo) adaptore verir: abonelik gerekmez",
                          "assigns every role to the fake (demo) adapter: no subscription needed"))
    p.add_argument("--works-dir", "--calismalar", dest="works_dir",
                   help=_("calismalarin duracagi klasor (varsayilan: ~/theaipanel-calismalar)", "folder for your works (default: ~/theaipanel-calismalar)"))
    p.add_argument("--force", action="store_true", help=_("var olan config.yaml'in uzerine yaz", "overwrite an existing config.yaml"))

    p = sub.add_parser("setup", help=_("kurulu CLI'lardan panel rollerini secip config.yaml yazar", "picks panel roles from installed CLIs and writes config.yaml"))
    p.add_argument("--on-ayar", "--preset", dest="on_ayar", choices=[*PRESETS, *PRESET_ALIASES],
                   help=_("sihirbaz varsayilanlari (varsayilan: dengeli)",
                          "wizard defaults: economy, balanced, thorough (default: balanced)"))
    p.add_argument("--yes", action="store_true", help=_("soru sormadan varsayilan secimleri kullan", "use the default choices without asking"))
    p.add_argument("--force", action="store_true", help=_("var olan config.yaml'i yedekleyip uzerine yaz", "back up and overwrite an existing config.yaml"))

    for ad, yardim in (("archive", ("calismayi listeden gizler (dosyalar yerinde kalir)", "hide a work from the list (files stay)")),
                       ("unarchive", ("arsivdeki calismayi listeye geri getirir", "bring an archived work back to the list")),
                       ("delete", ("calismayi cop kutusuna tasir (30 gun icinde geri alinabilir)",
                                   "move a work to the trash (you can restore it for 30 days)"))):
        p = sub.add_parser(ad, help=_(*yardim))
        p.add_argument("ad", help=_("calismanin adi", "name of the work"))
        if ad == "delete":
            p.add_argument("--yes", action="store_true", help=_("onay sorma", "do not ask"))
    p = sub.add_parser("restore", help=_("cop kutusundaki calismayi geri getirir", "bring a work back from the trash"))
    p.add_argument("ad", help=_("cop kutusundaki adi (theaipanel trash ile gorun)", "its name in the trash (see: theaipanel trash)"))
    sub.add_parser("trash", help=_("cop kutusundaki calismalari listeler", "list the works in the trash"))

    p = sub.add_parser("new", help=_("calismalar klasorunde (config: works_dir) yeni bir calisma klasoru acar", "creates a new work folder in works_dir"))
    p.add_argument("ad", help=_("calismanin kisa adi (or. kurulum-rehberi)", "short name of the work (e.g. setup-guide)"))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--metin", "--text", dest="metin", help=_(
        "taslak dosyasi; verilirse klasore metin.<uzanti> olarak kopyalanir",
        "draft file; copied into the folder as metin.<ext>"))
    g.add_argument("--ornek", "--example", dest="ornek", action="store_true", help=_(
        "paketle gelen ornek metni kullanir (deneme icin)", "uses the bundled example text (for a trial)"))
    g.add_argument("--vitrin", "--showcase", dest="vitrin", action="store_true", help=_(
        "hatalari bilerek yerlestirilmis vitrin ornegi (metin, brief ve cevap anahtari)",
        "showcase sample with planted errors (text, brief and answer key)"))

    p = sub.add_parser("review", help=_("calismayi baslatir, 1. turu calistirir, kapida durur", "starts the work, runs round 1, stops at the gate"))
    p.add_argument("hedef", help=_("calisma klasoru (icinde metin.* ve brief.md) ya da taslak dosyasi", "work folder (with metin.* and brief.md) or a draft file"))
    p.add_argument("--brief", help=_("yalnizca hedef bir dosyaysa: brief.md yolu", "only if the target is a file: path to brief.md"))
    p.add_argument("--rubric", "--olcut", dest="rubric", required=True,
                   help=_("olcut adi (paketle gelenler ya da ~/.config/theaipanel/olcutler/ altindakiler)", "rubric name (bundled ones or those in ~/.config/theaipanel/olcutler/)"))
    p.add_argument("--max-rounds", type=int, help=_("varsayilan: config max_rounds", "default: config max_rounds"))
    p.add_argument("--gate", choices=["manual", "auto"], help=_("varsayilan: config gate", "default: config gate"))
    p.add_argument("--yes", action="store_true", help=_("veri koruma uyarisini onaylanmis say",
                                                       "treat the data protection warning as confirmed"))

    p = sub.add_parser("continue", help=_("kapidaki kararlarinizi uygular, sonraki turu calistirir", "applies your gate decisions and runs the next round"))
    p.add_argument("run", help=_("calisma klasoru ya da adi", "work folder or name"))
    p.add_argument("--retry-reviewers", action="store_true",
                   help=_("editor calismadan once eksik (basarisiz) hakemleri yeniden cagirir "
                          "(hicbir hakem rapor vermediyse bu kendiliginden yapilir)",
                          "re-calls missing (failed) reviewers before the editor runs "
                          "(done automatically if no reviewer submitted a report)"))
    p.add_argument("--dogrulama-turu", "--verify-round", dest="dogrulama_turu", action="store_true",
                   help=_("son kabul beklenirken son taslak icin bir dogrulama turu acar (max_rounds bir artar)",
                          "while awaiting final acceptance, opens a verification round for the final draft "
                          "(max_rounds grows by one)"))
    p.add_argument("--sinir-asimi", "--over-limit", dest="sinir_asimi", action="store_true",
                   help=_("yapilandirmadaki kullanim sinirlarini (limits) bu calistirma icin yok sayar",
                          "ignores the configured usage limits (limits) for this run"))
    p.add_argument("--eksik-hakemle", "--partial-reviewers", dest="eksik_hakemle", action="store_true",
                   help=_("gelen hakem raporu min_reviewers'in altindayken turu gelen raporlarla surdurur",
                          "continues the round with the reports received when below min_reviewers"))
    p.add_argument("--brief-turu", "--brief-round", dest="brief_turu", action="store_true",
                   help=_("hicbir turda incelenmemis brief surumu yuzunden bekleyen calismada max_rounds'u "
                          "bir artirip o surumle yeni tur acar",
                          "opens a new round for an unreviewed brief version (max_rounds grows by one)"))

    p = sub.add_parser("brief", help=_("calismanin brief'ini yeni bir surumle gunceller (eski surum korunur)", "updates the brief with a new version (the old one is kept)"))
    p.add_argument("run", help=_("calisma klasoru ya da adi", "work folder or name"))
    p.add_argument("yeni", help=_("yeni brief dosyasi (or. calismanin brief.md'si, duzenledikten sonra)", "new brief file (e.g. the work's brief.md after editing)"))
    p.add_argument("--gerekce", "--reason", dest="gerekce", required=True, help=_(
        "bu surumun neden yazildigi (run.json'a islenir)", "why this version was written (recorded in run.json)"))
    p.add_argument("--onayla", "--confirm", dest="onayla", action="store_true", help=_(
        "farki gosterip sormadan kaydet", "save after showing the diff, without asking"))
    p.add_argument("--yes", action="store_true", help=_("veri koruma uyarisini onaylanmis say",
                                                       "treat the data protection warning as confirmed"))

    p = sub.add_parser("finish", help=_("son kabulu verir ya da calismayi acik kayitlarla bitirir", "gives final acceptance or finishes with open records"))
    p.add_argument("run", help=_("calisma klasoru ya da adi", "work folder or name"))

    p = sub.add_parser("status", help=_("calismanin summary.md'sini basar", "prints the work's summary.md"))
    p.add_argument("run", help=_("calisma klasoru ya da adi", "work folder or name"))

    p = sub.add_parser("holdout", help=_("son sinav hakemini bu calisma icin acar/kapatir ya da hemen calistirir", "turns the holdout reviewer on/off for this work or runs it now"))
    p.add_argument("run", help=_("calisma klasoru ya da adi", "work folder or name"))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ac", "--on", dest="ac", action="store_true", help=_(
        "bu calismada acar: panelin bitisinde, son kabulden once calisir",
        "turns it on for this work: runs once at the end, before final acceptance"))
    g.add_argument("--kapat", "--off", dest="kapat", action="store_true", help=_("bu calismada kapatir", "turns it off for this work"))
    g.add_argument("--simdi", "--now", dest="simdi", action="store_true", help=_(
        "son (ya da guncel) taslak uzerinde hemen bir kez calistirir", "runs it once now on the final (or current) draft"))

    p = sub.add_parser("dogrula", aliases=["verify"], help=_(
        "gercek CLI testlerini calistirir; gecerse kurulu surumleri dogrulanmis yazar",
        "runs the real CLI tests; if they pass, records the installed versions as verified"))
    p.add_argument("--araclar", "--tools", dest="araclar", default=None, help=_(
        "yalnizca bu CLI'lari dene ve kaydet (virgulle, or. agy); yalnizca gercek CLI testleri calisir",
        "test and record only these CLIs (comma-separated, e.g. agy); only the real CLI tests run"))

    p = sub.add_parser("doctor", help=_("model cagirmadan CLI kurulumunu ve rollerin hazirligini denetler", "checks CLI installs and role readiness without calling a model"))
    p.add_argument("--json", action="store_true", help=_("sonucu tek bir JSON nesnesi olarak basar", "prints the result as a single JSON object"))

    p = sub.add_parser("adaptorler", aliases=["adapters"], help=_(
        "adaptor katalogunu ve kurulum durumunu listeler", "lists the adapter catalog and install status"))
    p.add_argument("--json", action="store_true", help=_("katalogu JSON listesi olarak basar", "prints the catalog as a JSON list"))

    p = sub.add_parser("ui", help=_("yerel web arayuzunu acar (yalnizca bu bilgisayardan erisilebilir)",
                                    "opens the local web interface (reachable from this computer only)"))
    p.add_argument("--port", type=int, default=0, help=_("port (varsayilan: bos bir port)", "port (default: a free port)"))
    p.add_argument("--tarayici-yok", "--no-browser", dest="tarayici_yok", action="store_true",
                   help=_("tarayiciyi acma, yalnizca adresi yaz", "do not open the browser, only print the address"))

    p = sub.add_parser("skill", aliases=["beceri"], help=_(
        "Claude Code icin beceri dosyasini (SKILL.md) basar ya da bir beceri klasorune yazar",
        "prints the Claude Code skill file (SKILL.md) or writes it into a skills folder"))
    p.add_argument("--yaz", "--write", dest="yaz", metavar="KLASOR", help=_(
        "beceri klasoru (or. ~/.claude/skills ya da <proje>/.claude/skills); icine theaipanel/SKILL.md yazilir",
        "skills folder (e.g. ~/.claude/skills or <project>/.claude/skills); theaipanel/SKILL.md is written inside"))
    p.add_argument("--force", action="store_true", help=_("farkli bir SKILL.md varsa uzerine yaz",
                                                          "overwrite a different existing SKILL.md"))

    p = sub.add_parser("entegre", aliases=["integrate"], help=_(
        "paneli ajan araclarina baglar: beceri dosyasi ve MCP sunucusu (Claude Code, Codex, Antigravity, Kimi Code)",
        "connects the panel to agent tools: skill file and MCP server (Claude Code, Codex, Antigravity, Kimi Code)"))
    p.add_argument("--araclar", "--tools", dest="araclar", help=_(
        "virgulle: claude,codex,agy,kimi (varsayilan: kurulu olanlar)",
        "comma-separated: claude,codex,agy,kimi (default: the installed ones)"))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--yalniz-beceri", "--skill-only", dest="yalniz_beceri", action="store_true",
                   help=_("yalnizca beceri dosyasi", "only the skill file"))
    g.add_argument("--yalniz-mcp", "--mcp-only", dest="yalniz_mcp", action="store_true",
                   help=_("yalnizca MCP kaydi", "only the MCP registration"))
    p.add_argument("--goster", "--dry-run", dest="goster", action="store_true",
                   help=_("yapilacaklari yaz, hicbir seyi degistirme", "print what would be done, change nothing"))
    p.add_argument("--force", action="store_true", help=_("var olan kaydi ve beceri dosyasini yenile",
                                                          "renew an existing registration and skill file"))

    p = sub.add_parser("anahtar", aliases=["key"], help=_(
        "EVREN API anahtarini kaydeder (macOS: Anahtar Zinciri; oteki sistemler: yalnizca sizin okuyabildiginiz dosya)",
        "saves the EVREN API key (macOS: Keychain; other systems: a file only you can read)"))
    p.add_argument("saglayici", choices=["evren"], help=_("anahtarin saglayicisi", "the key's provider"))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--durum", "--status", dest="durum", action="store_true",
                   help=_("anahtarin nereden okunacagini yaz (degeri gostermez)",
                          "print where the key is read from (never shows it)"))
    g.add_argument("--sil", "--delete", dest="sil", action="store_true",
                   help=_("kayitli anahtari sil", "delete the saved key"))
    p.add_argument("--dosya", "--file", dest="dosya", action="store_true",
                   help=_("macOS'ta da Anahtar Zinciri yerine dosyaya kaydet", "save to a file on macOS too"))

    sub.add_parser("mcp", help=_(
        "paneli MCP sunucusu olarak stdio uzerinden acar (Claude Code, Codex, Antigravity, Kimi Code icin)",
        "serves the panel as an MCP server over stdio (for Claude Code, Codex, Antigravity, Kimi Code)"))

    p = sub.add_parser("preflight", help=_("her CLI kurulu, giris yapmis ve calisiyor mu", "is each CLI installed, logged in and working (uses quota)"))
    p.add_argument("--timeout", type=float, default=600)

    # Panel çalışırken bilgisayar uyumaz (varsayılan); bu seçenek o çalıştırma için engeli kapatır.
    for ad in ("review", "continue", "finish", "holdout", "dogrula", "preflight", "ui", "mcp"):
        sub.choices[ad].add_argument("--allow-sleep", dest="allow_sleep", action="store_true", help=_(
            "panel calisirken bilgisayarin uyumasina izin ver (varsayilan: uyumaz)",
            "let the computer sleep while the panel works (default: it stays awake)"))

    args = parser.parse_args(argv)
    args.command = COMMAND_ALIASES.get(args.command, args.command)
    if getattr(args, "on_ayar", None):
        args.on_ayar = PRESET_ALIASES.get(args.on_ayar, args.on_ayar)
    if args.command == "init":
        return cmd_init(args)
    if args.command == "skill":
        return cmd_skill(args)
    if args.command == "anahtar":
        return cmd_anahtar(args)
    if args.command == "setup":
        return run_setup(args.config, preset=args.on_ayar, yes=args.yes, force=args.force)
    if args.command == "entegre":
        from .entegre import ARAC_SIRASI, calistir as entegre_calistir
        araclar = [a.strip() for a in (args.araclar or "").split(",") if a.strip()] or None
        if araclar and any(a not in ARAC_SIRASI for a in araclar):
            print(_(f"Gecersiz arac; secenekler: {', '.join(ARAC_SIRASI)}",
                    f"Invalid tool; choices: {', '.join(ARAC_SIRASI)}"))
            return 2
        try:
            cfg = load_config(args.config, allow_missing=True)
        except (OSError, UnicodeError, yaml.YAMLError):
            cfg = {}
        return entegre_calistir(cfg, araclar, beceri=not args.yalniz_mcp, mcp=not args.yalniz_beceri,
                                force=args.force, goster=args.goster)
    if args.command in ("doctor", "adaptorler"):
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
            print(_(f"Yapilandirma okunamadi: {path}: {detail}", f"Could not read configuration: {path}: {detail}"))
            return 2
        if args.command == "adaptorler":
            return cmd_adaptorler(cfg, as_json=args.json)
        from .doctor import run_doctor
        return run_doctor(cfg, as_json=args.json)
    if args.command == "mcp":                          # masaüstü uygulamasından açıldıysa PATH/EVREN eksik olabilir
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
    if args.command == "mcp":
        from .mcp_sunucu import calistir as mcp_calistir
        return mcp_calistir(cfg)
    if args.command == "new":
        return cmd_new(args)
    if args.command in ("archive", "unarchive", "delete", "restore", "trash"):
        return cmd_arsiv(args)
    if args.command == "ui":
        from .ui.sunucu import calistir
        return calistir(cfg, port=args.port, tarayici=not args.tarayici_yok,
                        config_yolu=pathlib.Path(args.config).expanduser() if args.config else None)
    if args.command in ("review", "continue", "finish", "brief", "holdout"):
        return _kilitle(args, cfg)
    return _komut(args, cfg)


def _kilitle(args, cfg) -> int:
    """Aynı çalışmada web arayüzüyle ya da başka bir komutla çakışmamak için çalışma kilidi."""
    from .kilit import Kilitli, calisma_kilidi
    from .loop import resolve_run
    from . import round as rnd
    hedef = getattr(args, "run", None) or getattr(args, "hedef", None)
    if not hedef:
        return _komut(args, cfg)
    try:
        run_dir = resolve_run(hedef)
    except FileNotFoundError:
        p = pathlib.Path(hedef).expanduser()
        cand = p if p.is_dir() else rnd.RUNS_DIR / hedef
        run_dir = cand if cand.is_dir() else None
    if run_dir is None:
        return _komut(args, cfg)
    from . import kullanim
    from .config import calisma_ayarlarini_sabitle, work_config
    try:
        with calisma_kilidi(run_dir):
            # Çalışmanın kendi ayarları (yoksa genel ayarlardan kopyalanır; sonraki genel değişiklikler etkilemez).
            if args.command != "brief" and (run_dir / "brief.md").is_file():
                calisma_ayarlarini_sabitle(cfg, run_dir)
            cfg = work_config(cfg, run_dir)
    except Kilitli:
        pass
    try:
        with calisma_kilidi(run_dir), kullanim.calisma(run_dir, cfg, asim_onayli=getattr(args, "sinir_asimi", False)):
            return _komut(args, cfg)
    except Kilitli:
        print(_(f"Bu calisma su an baska bir yerde (or. web arayuzunde) calisiyor: {run_dir.name}",
                f"This work is running elsewhere right now (e.g. in the web interface): {run_dir.name}"))
        return 2


def _komut(args, cfg) -> int:
    if args.command in ("review", "continue", "preflight", "dogrula", "holdout") and not has_roles(cfg):
        where = cfg.get("_config_path") or _rel(DEFAULT_CONFIG)
        print(_(f"Roller tanimli degil ({where}): en az bir etkin hakem, editor ve revizor gerekli.\n"
                f"Ornek yapilandirma icin: theaipanel init   (abonelik olmadan denemek icin: theaipanel init --sahte)",
                f"No roles defined ({where}): at least one enabled reviewer, an editor and a reviser are needed.\n"
                f"Guided setup: theaipanel setup   (to try without a subscription: theaipanel init --fake)"))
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
            # --sinir-asimi: sınır yüzünden çağrılmamış hakemler de yeniden çağrılır.
            return continue_run(run_dir, cfg, retry_reviewers=args.retry_reviewers or args.sinir_asimi,
                                brief_round=args.brief_turu, verify_round=args.dogrulama_turu,
                                partial_reviewers=args.eksik_hakemle)
        if args.command == "finish":
            return finish_run(run_dir, cfg)
        from .summary import write_summary
        print(write_summary(run_dir))
        _gunluk_ozeti(run_dir)
        from . import kullanim
        for d in kullanim.durum(run_dir, kullanim.limitler(cfg)):
            ad = kullanim.sinir_adi(d["ad"])
            print(_(f"Kullanim siniri: {ad} {d['kullanilan']}/{d['sinir']} (%{int(d['oran'] * 100)})",
                    f"Usage limit: {ad} {d['kullanilan']}/{d['sinir']} ({int(d['oran'] * 100)}%)"))
        return 0
    return 2


def _gunluk_ozeti(run_dir: pathlib.Path, son: int = 10) -> None:
    from . import gunluk
    kayitlar = gunluk.oku(run_dir, son)
    z = gunluk.dogrula(run_dir)
    if not kayitlar and z["saglam"]:
        return
    print(_(f"\nKarar gunlugu (son {len(kayitlar)} / {z['kayit']} kayit, {gunluk.DOSYA}):",
            f"\nDecision log (last {len(kayitlar)} of {z['kayit']} records, {gunluk.DOSYA}):"))
    for k in kayitlar:
        print("  " + gunluk.satir(k))
    if not z["saglam"]:
        print(_(f"UYARI: karar gunlugunun zinciri {z['kirik']}. kayitta kirik (kayit silinmis ya da degistirilmis).",
                f"WARNING: the decision log chain breaks at record {z['kirik']} (a record was removed or changed)."))


def cmd_adaptorler(cfg: dict, *, as_json: bool = False) -> int:
    from .adapters import ADAPTERS, catalog

    bins = cfg.get("bins") or {}
    rows = []
    for info in catalog():
        command = bins.get(info.name, info.bin_name)
        rows.append({
            "name": info.name,
            "brand": info.brand,
            "installed": bool(shutil.which(command)) if command else info.bin_name is None,
            "efforts": info.efforts,
            "can_edit": info.can_edit,
            "prompt_channel": info.prompt_channel,
            "data_note": info.data_note if as_json else info.note(),
            "endpoint": ADAPTERS[info.name].configured_endpoint(cfg),
        })

    if as_json:
        print(json.dumps(rows, indent=2))
    else:
        print(_("Ad | Marka | Kurulu | Eforlar | Revizor | Istem kanali | Veri notu",
                "Name | Brand | Installed | Efforts | Reviser | Prompt channel | Data note"))
        yes, no = _("evet", "yes"), _("hayir", "no")
        for row in rows:
            installed = yes if row["installed"] else no
            can_edit = yes if row["can_edit"] else no
            efforts = ", ".join(row["efforts"]) or "-"
            print(f"{row['name']} | {row['brand']} | {installed} | {efforts} | {can_edit} | "
                  f"{row['prompt_channel']} | {row['data_note']}")
    return 0


def _example(name: str) -> pathlib.Path:
    """Paketle gelen örnek dosya; arayüz İngilizceyse ve varsa İngilizce sürümü."""
    from . import dil
    localized = EXAMPLES_DIR / "en" / name
    return localized if dil.current() == "en" and localized.is_file() else EXAMPLES_DIR / name


def apply_config(cfg: dict) -> None:
    """Çalışmalar klasörü ve isteğe bağlı git sürümlemesi."""
    from . import gitops
    from . import round as rnd
    from .prompts import set_template_language
    rnd.set_runs_dir(cfg["works_dir"])
    set_template_language(cfg.get("report_language"))
    gitops.ENABLED = bool(cfg.get("git_commit"))


def cmd_init(args) -> int:
    target = DEFAULT_CONFIG
    if args.config:
        target = pathlib.Path(args.config).expanduser()
    if target.exists() and not args.force:
        print(_(f"Zaten var: {_rel(target)} (uzerine yazmak icin --force)", f"Already exists: {_rel(target)} (use --force to overwrite)"))
        return 2
    src = _example("config-sahte.yaml" if args.sahte else "config-ornek.yaml")
    text = src.read_text(encoding="utf-8")
    if args.works_dir:
        text = re.sub(r"^works_dir:.*$", lambda _m: f"works_dir: {args.works_dir}", text, count=1, flags=re.M)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(_(f"Yazildi: {_rel(target)}", f"Written: {_rel(target)}"))
    if args.sahte:
        print(_("Butun roller sahte (demo) adaptorde: gercek model cagrilmaz, abonelik gerekmez.", "Every role uses the fake (demo) adapter: no real model is called, no subscription needed."))
    else:
        print(_("Dosyayi acip kurulu CLI'lariniza gore rolleri (hakemler, editor, revizor) duzenleyin; "
                "sonra: theaipanel preflight",
                "Open the file and edit the roles (reviewers, editor, reviser) for your installed CLIs; "
                "then: theaipanel preflight"))
    print(_("Ilk calisma icin: theaipanel new <ad> --metin <taslak.md>   (denemek icin: --ornek)", "First work: theaipanel new <name> --text <draft.md>   (to try: --example)"))
    return 0


def cmd_arsiv(args) -> int:
    from . import arsiv
    from . import round as rnd
    try:
        if args.command == "trash":
            liste = arsiv.cop_listesi()
            if not liste:
                print(_("Cop kutusu bos.", "The trash is empty."))
            for o in liste:
                print(_(f"{o['cop_ad']}  ({o['ad']}; {o['kalan_gun']} gun sonra kalici silinir)",
                        f"{o['cop_ad']}  ({o['ad']}; deleted for good in {o['kalan_gun']} days)"))
            return 0
        if args.command == "restore":
            ad = arsiv.geri_al(args.ad)
            print(_(f"Geri getirildi: {ad}", f"Restored: {ad}"))
            return 0
        run_dir = pathlib.Path(rnd.RUNS_DIR) / args.ad
        if not args.ad or "/" in args.ad or "\\" in args.ad or args.ad.startswith(".") or not run_dir.is_dir() \
                or run_dir.is_symlink():
            print(_(f"Calisma bulunamadi: {args.ad}", f"Work not found: {args.ad}"))
            return 2
        if args.command == "archive":
            arsiv.arsivle(run_dir)
            print(_(f"Arsivlendi: {args.ad} (geri almak icin: theaipanel unarchive {args.ad})",
                    f"Archived: {args.ad} (to undo: theaipanel unarchive {args.ad})"))
        elif args.command == "unarchive":
            arsiv.arsivden_cikar(run_dir)
            print(_(f"Listeye geri geldi: {args.ad}", f"Back in the list: {args.ad}"))
        else:
            if not args.yes:
                if not sys.stdin.isatty():
                    print(_("Onay icin --yes ekleyin.", "Add --yes to confirm."))
                    return 2
                cevap = input(_(f"'{args.ad}' cop kutusuna tasinsin mi? [e/H] ", f"Move '{args.ad}' to the trash? [y/N] "))
                if cevap.strip().lower() not in ("e", "evet", "y", "yes"):
                    print(_("Vazgecildi.", "Cancelled."))
                    return 1
            cop_ad = arsiv.sil(run_dir)
            print(_(f"Cop kutusuna tasindi: {cop_ad}. {arsiv.COP_GUN} gun icinde geri alabilirsiniz: "
                    f"theaipanel restore {cop_ad}",
                    f"Moved to the trash: {cop_ad}. You can restore it for {arsiv.COP_GUN} days: "
                    f"theaipanel restore {cop_ad}"))
    except arsiv.ArsivHatasi as e:
        print(e)
        return 2
    return 0


def cmd_anahtar(args) -> int:
    from . import anahtar
    from .adapters.evren import VARSAYILAN_ANAHTAR_DEGISKENI
    eski = os.environ.get("THEAIPANEL_ANAHTAR_DEPOSU")
    os.environ["THEAIPANEL_ANAHTAR_DEPOSU"] = "0"            # yalnızca değişkenin adı okunur
    try:
        cfg = load_config(args.config, allow_missing=True)
    except (OSError, UnicodeError, yaml.YAMLError):
        cfg = {}
    finally:
        if eski is None:
            os.environ.pop("THEAIPANEL_ANAHTAR_DEPOSU")
        else:
            os.environ["THEAIPANEL_ANAHTAR_DEPOSU"] = eski
    bolum = cfg.get("evren") if isinstance(cfg.get("evren"), dict) else {}
    ad = bolum.get("api_key_env") or VARSAYILAN_ANAHTAR_DEGISKENI
    if not isinstance(ad, str):
        ad = ""                  # anahtar modülü geçersiz adı reddeder ve tekrarlamaz
    if args.durum:
        return anahtar.durum(ad)
    if args.sil:
        return anahtar.sil(ad)
    kod = anahtar.kaydet(ad, dosyaya=args.dosya)
    if kod == 0:
        print(_("Masaustu uygulamalari ve terminal artik anahtari gorur. Terminaldeki eski bir "
                f"`export {ad}=...` satiri varsa once o kullanilir; anahtar degistiyse onu silin.",
                "Desktop apps and the terminal now see the key. If an old "
                f"`export {ad}=...` line exists in your shell profile, it is used first; remove it if the key changed."))
    return kod


def cmd_dogrula(cfg, araclar: str | None = None) -> int:
    """PANEL_REAL=1 ile bütün testler; hepsi geçerse kurulu CLI sürümleri doğrulanmış olarak kaydedilir."""
    import os
    import unittest
    from .config import PACKAGE_DIR
    from .conditions import VERIFIED_FILE, installed_versions, record_verified
    tests = PACKAGE_DIR.parent.parent / "tests"
    if not (tests / "test_real.py").is_file():
        print(_("Gercek CLI testleri yalnizca kaynak deposundan calisir (tests/ klasoru bulunamadi).", "Real CLI tests only run from the source repository (tests/ folder not found)."))
        return 2
    secili = {x.strip() for x in (araclar or "").split(",") if x.strip()}
    surumler = installed_versions(cfg)
    if secili - set(surumler):
        print(_(f"Bilinmeyen ya da kurulu olmayan CLI: {', '.join(sorted(secili - set(surumler)))}",
                f"Unknown or not installed CLI: {', '.join(sorted(secili - set(surumler)))}"))
        return 2
    if secili:      # yalnızca bu yapılandırmada bir rolü olan araçlar sınanabilir (yoksa test koşmadan kaydedilirdi)
        rollu = {e.get("adapter") for e in cfg.get("reviewers") or [] if e.get("enabled", True)}
        rollu.add((cfg.get("reviser") or {}).get("adapter"))
        if secili - rollu:
            print(_(f"Bu yapilandirmada hakem ya da revizor olmayan arac: {', '.join(sorted(secili - rollu))}",
                    f"Not a reviewer or the reviser in this configuration: {', '.join(sorted(secili - rollu))}"))
            return 2
    print(_("Kurulu surumler: ", "Installed versions: ") + ", ".join(f"{k} {v}" for k, v in surumler.items()
                                                                  if not secili or k in secili))
    print(_("Gercek CLI testleri calisiyor (kota harcar, birkac dakika surer)...", "Running the real CLI tests (uses quota, takes a few minutes)..."))
    from . import dil
    saved_lang, saved_env = dil.current(), os.environ.get("THEAIPANEL_LANG")
    os.environ["PANEL_REAL"] = "1"
    saved_cfg = os.environ.get("PANEL_REAL_CONFIG")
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
    finally:   # testler dili Türkçeye sabitler; kullanıcının dilini geri koy
        os.environ.pop("PANEL_REAL_ARACLAR", None)
        if saved_cfg is None:
            os.environ.pop("PANEL_REAL_CONFIG", None)
        else:
            os.environ["PANEL_REAL_CONFIG"] = saved_cfg
        if saved_env is None:
            os.environ.pop("THEAIPANEL_LANG", None)
        else:
            os.environ["THEAIPANEL_LANG"] = saved_env
        dil.set_language(saved_lang)
    beklenen = {"secilen adaptor hakem degil", "revizor secilen araclar arasinda degil"} if secili else set()
    if not result.wasSuccessful() or any(neden not in beklenen for _t, neden in result.skipped) or result.testsRun - len(result.skipped) < 1:
        print(_("Testler gecmedi (ya da atlanan var); dogrulanmis surumler DEGISTIRILMEDI.", "Tests failed (or some were skipped); verified versions were NOT changed."))
        return 1
    record_verified(cfg, only=secili or None)
    print(_(f"Tamam: surumler {_rel(VERIFIED_FILE)} dosyasina yazildi.", f"Done: versions written to {_rel(VERIFIED_FILE)}."))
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
        print(_("Son sinav hakemi kurulu degil (config.yaml → holdout.adapter ve bins).", "No holdout reviewer configured (config.yaml → holdout.adapter and bins)."))
        return 2
    who = f"{entry['adapter']} · {entry.get('model') or _('varsayilan', 'default')} / {entry.get('effort') or '-'}"
    if args.ac or args.kapat:
        meta = ho.set_enabled(run_dir, bool(args.ac))
        state = _("ACIK", "ON") if args.ac else _("KAPALI", "OFF")
        print(_(f"Son sinav hakemi ({who}) bu calismada {state}: {run_dir.name}",
                f"Holdout reviewer ({who}) for this work is {state}: {run_dir.name}"))
        if args.ac and (meta.get("finished") or meta.get("awaiting_final_acceptance")):
            print(_(f"Calisma zaten bitis asamasinda; hemen calistirmak icin: theaipanel holdout {run_dir.name} --simdi", f"The work is already finishing; to run it now: theaipanel holdout {run_dir.name} --now"))
        elif args.ac:
            print(_("Panelin kendi bitisinde (son kabulden once) bir kez calisacak.", "It will run once when the panel finishes (before final acceptance)."))
        return 0
    if args.simdi:
        final_draft = ho.current_final_draft(run_dir)
        rec = ho.run_holdout(run_dir, final_draft, cfg)
        if rec is None:          # kullanım sınırı yüzünden çağrı yapılmadı
            return 1
        meta = load_run(run_dir)
        accept = meta.get("awaiting_final_acceptance")
        if accept and (run_dir / accept["final_draft"]) == final_draft:
            write_final_review(run_dir, final_draft, accept["reason"])   # son-kabul.md'ye eklensin
        if rec.get("ok"):
            print(_(f"Rapor: {run_dir / rec['md']}", f"Report: {run_dir / rec['md']}"))
        return 0 if rec.get("ok") else 1
    meta = load_run(run_dir)
    print(_(f"Son sinav hakemi: {who}", f"Holdout reviewer: {who}"))
    state = _("ACIK", "ON") if ho.is_enabled(meta, cfg) else _("kapali", "off")
    every = _(" (config: butun calismalarda acik)", " (config: on for every work)") if entry.get("enabled") else ""
    print(_(f"Bu calismada: {state}{every}", f"For this work: {state}{every}"))
    rec = ho.last_result(run_dir)
    print(_("Son sonuc: ", "Last result: ") + (ho.note(rec) if rec else _("yok", "none")))
    return 0


def cmd_new(args) -> int:
    from . import round as rnd

    src = None
    showcase = None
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
    work = rnd.new_work_dir(args.ad)
    work.mkdir(parents=True)
    from . import dil
    template = TEMPLATES_DIR / "en" / "brief.md" if dil.current() == "en" else TEMPLATES_DIR / "brief.md"
    if not showcase:
        shutil.copyfile(template if template.is_file() else TEMPLATES_DIR / "brief.md", work / "brief.md")
    if src:
        shutil.copyfile(src, work / f"metin{src.suffix or '.md'}")
    if showcase:
        # Hakemlere yalnızca metin.* ve brief.md gider; cevap anahtarı klasörde durur ama isteme girmez.
        shutil.copyfile(showcase / "brief.md", work / "brief.md")
        shutil.copyfile(showcase / "cevap-anahtari.md", work / "cevap-anahtari.md")
    rel = _rel(work)
    rubrics = ", ".join(shown_rubric_names())
    print(_(f"Yeni calisma: {rel}", f"New work: {rel}"))
    print(_("Siradaki adimlar:", "Next steps:"))
    step = 1
    if not src:
        print(_(f"  {step}. Metninizi {rel}/metin.md olarak kaydedin (.tex ya da .txt de olur).", f"  {step}. Save your text as {rel}/metin.md (.tex or .txt also work)."))
        step += 1
    if showcase:
        print(_(f"  {step}. theaipanel review {rel} --rubric genel; sonra {rel}/tur-01/editor.md'yi "
                f"{rel}/cevap-anahtari.md ile karsilastirin (sahte adaptor yalnizca akisi gosterir).",
                f"  {step}. theaipanel review {rel} --rubric general; then compare {rel}/tur-01/editor.md with "
                f"{rel}/cevap-anahtari.md (the fake adapter only shows the flow)."))
        return 0
    print(_(f"  {step}. {rel}/brief.md'yi doldurun (amac, okur, kalite citasi, basarisizlik olcutleri, teslim, uzunluk siniri).", f"  {step}. Fill in {rel}/brief.md (purpose, reader, quality bar, failure criteria, delivery, length limit)."))
    print(_(f"  {step + 1}. theaipanel review {rel} --rubric <olcut>   (olcutler: {rubrics})", f"  {step + 1}. theaipanel review {rel} --rubric <rubric>   (rubrics: {rubrics})"))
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
    if not check_inputs({new.name: new.read_text(encoding="utf-8")}, cfg, assume_yes=args.yes):
        print(_("Durduruldu (veri koruma).", "Stopped (data guard)."))
        return 3

    def confirm(question: str) -> bool:
        if args.onayla:
            return True
        if not sys.stdin.isatty():
            print(_("Etkilesimsiz kabuk: onay icin --onayla ekleyin.", "Non-interactive shell: add --confirm to approve."))
            return False
        return input(f"{question} {_('[e/H]', '[y/N]')} ").strip().lower() in ("e", "evet", "y", "yes")
    return update_brief(run_dir, new, args.gerekce, confirm)


def cmd_review(args, cfg) -> int:
    from . import round as rnd
    from .guard import check_inputs

    target = pathlib.Path(args.hedef).expanduser()
    if not target.exists() and (rnd.RUNS_DIR / args.hedef).exists():
        target = rnd.RUNS_DIR / args.hedef
    target = target.resolve()

    if target.is_dir():                       # çalışma klasörü: metin.* + brief.md
        if args.brief:
            print(_("Calisma klasoru verildiginde brief, klasordeki brief.md'dir; --brief kullanmayin.", "With a work folder the brief is its brief.md; do not use --brief."))
            return 2
        if (target / "run.json").exists():
            print(_(f"Bu calisma zaten baslatilmis. Devam icin: theaipanel continue {target.name}", f"This work has already started. To continue: theaipanel continue {target.name}"))
            return 2
        drafts = sorted(p for p in target.glob("metin.*") if p.is_file())
        if len(drafts) != 1:
            found = ", ".join(p.name for p in drafts) or _("yok", "none")
            print(_(f"{_rel(target)} icinde tek bir metin dosyasi olmali "
                    f"(metin.md, metin.tex ya da metin.txt); bulunan: {found}",
                    f"{_rel(target)} must contain exactly one text file "
                    f"(metin.md, metin.tex or metin.txt); found: {found}"))
            return 2
        draft, brief, work = drafts[0], target / "brief.md", target
    elif target.is_file():                    # eski yol: dosya + --brief → yeni çalışma klasörü
        if not args.brief:
            print(_("Dosya verdiyseniz --brief gerekli. Daha kolayi: theaipanel new <ad> ile bir calisma klasoru acin.", "With a file, --brief is required. Easier: create a work folder with theaipanel new <name>."))
            return 2
        draft, brief, work = target, pathlib.Path(args.brief).expanduser().resolve(), None
    else:
        print(_(f"bulunamadi: {args.hedef}", f"not found: {args.hedef}"))
        return 2
    if not brief.is_file():
        print(_(f"brief yok: {brief}", f"no brief: {brief}"))
        return 2

    texts = {draft.name: draft.read_text(encoding="utf-8"), brief.name: brief.read_text(encoding="utf-8")}
    for etiket, icerik in user_rubric_text(args.rubric).items():
        while etiket in texts:                  # aynı adlı taslak ölçütü ezmesin, ölçüt taslağı ezmesin
            etiket += "'"
        texts[etiket] = icerik
    if not check_inputs(texts, cfg, assume_yes=args.yes):
        print(_("Durduruldu (veri koruma).", "Stopped (data guard)."))
        return 3
    try:
        run_dir = rnd.create_run(draft, brief, args.rubric, cfg, max_rounds=args.max_rounds or cfg["max_rounds"],
                                 gate=args.gate or cfg["gate"], run_dir=work)
    except (FileNotFoundError, FileExistsError) as e:
        print(e)
        return 2
    print(_(f"Calisma: {_rel(run_dir)}", f"Work: {_rel(run_dir)}"))
    from . import kullanim
    from .kilit import Kilitli, calisma_kilidi
    if work is not None:            # klasör hedefi: _kilitle bu çalışmayı zaten kilitledi
        with kullanim.calisma(run_dir, cfg):
            return _ilk_tur(run_dir, cfg)
    try:                            # dosya + --brief: yeni klasör burada açıldı; ilk tur da kilit altında
        with calisma_kilidi(run_dir), kullanim.calisma(run_dir, cfg):
            return _ilk_tur(run_dir, cfg)
    except Kilitli:
        print(_(f"Bu calisma su an baska bir yerde calisiyor: {run_dir.name}",
                f"This work is running elsewhere right now: {run_dir.name}"))
        return 2


def _ilk_tur(run_dir: pathlib.Path, cfg: dict) -> int:
    from . import round as rnd
    rnd.run_reviews(run_dir, 1, cfg)
    editor = rnd.run_editor(run_dir, 1, cfg)
    if editor is None:
        print(_(f"Tur tamamlanamadi. Ayrinti: {_rel(rnd.round_dir(run_dir, 1))}", f"Round could not be completed. Details: {_rel(rnd.round_dir(run_dir, 1))}"))
        return 1
    from .loop import continue_run, gate_message
    if rnd.load_run(run_dir)["gate"] == "auto":
        return continue_run(run_dir, cfg)
    return gate_message(run_dir, 1)


if __name__ == "__main__":
    sys.exit(main())
