"""`theaiworkers` komutu. Kullanıcıya görünen metin Türkçe; komut ve seçenek adları İngilizce.

Onay isteyen adımlarda ekran terminalde gösterilir ve kullanıcıya sorulur; onay gösterilen ekranın özetine bağlıdır.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from . import __version__, ayarlar, hizmet
from .taban import _, c

CIKIS_HATA, CIKIS_KULLANIM, CIKIS_RET = 1, 2, 3


def _sor(soru: str, girdi=input) -> bool:
    try:
        return girdi(soru).strip().lower() in ("e", "evet", "y", "yes")
    except EOFError:
        return False


def _hata_yaz(e: c.HizmetHatasi) -> int:
    print(_("HATA: ", "ERROR: ") + e.mesaj, file=sys.stderr)
    for h in e.ek.get("hatalar") or []:
        print(f"  - {h}", file=sys.stderr)
    return CIKIS_HATA


def _onayli(islem, girdi=input):
    """islem(iz) → sonuç. Onay gerekiyorsa ekranı gösterir, sorar, aynı izle yeniden çağırır."""
    try:
        return islem(None)
    except c.HizmetHatasi as e:
        if e.ek.get("kod") != hizmet.ONAY_KODU:
            raise
        print(e.ek["ekran"])
        print()
        if not _sor(_("Onaylıyor musunuz? [e/H]: ", "Do you approve? [y/N]: "), girdi):
            raise c.HizmetHatasi(c.HataTuru.ISLENEMEZ, _("Onaylanmadı; hiçbir şey yapılmadı.",
                                                         "Not approved; nothing was done."), kod="ret") from None
        return islem(e.ek["iz"])


def _yukle_plan(yol: str):
    """Plan dosyası (JSON ya da YAML). Okunamayan ya da bozuk dosyada ValueError (iletisiyle)."""
    import yaml
    try:
        metin = pathlib.Path(yol).expanduser().read_text(encoding="utf-8")
        return json.loads(metin) if yol.endswith(".json") else yaml.safe_load(metin)
    except yaml.YAMLError as e:
        raise ValueError(_(f"YAML biçimi bozuk: {e}", f"invalid YAML: {e}")) from None
    except UnicodeDecodeError as e:
        raise ValueError(_("dosya UTF-8 değil", "the file is not UTF-8")) from e


def _yaz(veri) -> None:
    print(json.dumps(veri, ensure_ascii=False, indent=2))


def _durum_yaz(v: dict) -> None:
    print(f"{v['ad']}  ·  {v.get('baslik')}")
    print(_(f"Aşama: {v['asama']}", f"Stage: {v['asama']}"))
    print(v["siradaki"])
    for b, s in (v.get("bolum_durumu") or {}).items():
        print(f"  {b}: {s.get('durum')}" + (f" · {s.get('hata')}" if s.get("hata") else ""))
    if v.get("yama_dosyasi"):
        print(_(f"Yama: {v['yama_dosyasi']}", f"Patch: {v['yama_dosyasi']}"))
    for k in v.get("kim_ne_yapti") or []:
        print(f"  {k['rol']}: {k['adaptor']} {k.get('model') or ''} · {k['cagri']} " + _("çağrı", "calls")
              + f" · {k['sure_s']} s")


def main(argv=None, girdi=input) -> int:
    import yaml
    c.set_language()
    if hasattr(c, "install_argparse"):
        c.install_argparse()                       # argparse'ın kendi iletileri de Türkçe
    ap = argparse.ArgumentParser(prog="theaiworkers", description=_(
        "Kod görevini bölümlere ayırıp yalıtılmış işçi modellere yaptırır; yamayı ve risk notlarını sunar. Kod ya da "
        "test çalıştırmaz, commit ve push yapmaz.",
        "Splits a code task into sections for isolated worker models; shows the patch and risk notes. Runs no code "
        "or tests, makes no commit or push."))
    ap.add_argument("--version", action="version", version=f"theaiworkers {__version__}")
    ap.add_argument("--config", help=_("panelin yapılandırma dosyası", "the panel's config file"))
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("new", help=_("görev aç", "open a task"))
    p.add_argument("name")
    p.add_argument("--repo", default=".", help=_("git deposu (varsayılan: bu klasör)", "git repository (default: here)"))
    p.add_argument("--title", required=True)
    p.add_argument("--description", default="")
    p.add_argument("--description-file")
    p.add_argument("--file", action="append", default=[], help=_("bölümlemede kullanılacak dosya (tekrarlanabilir)",
                                                                  "a file for splitting (repeatable)"))
    p = alt.add_parser("split", help=_("yöneticiye işi böldür (Adım I)", "let the manager split the job (step I)"))
    p.add_argument("task")
    p.add_argument("--tool", required=True)
    p.add_argument("--model")
    p = alt.add_parser("plan", help=_("ekip planını kaydet ve denetle (Adım II)", "save and check the team plan (step II)"))
    p.add_argument("task")
    p.add_argument("plan_file")
    p = alt.add_parser("review", help=_("planı yöneticiye inceletir (a yolu)", "let the manager review the plan (path a)"))
    p.add_argument("task")
    p = alt.add_parser("approve", help=_("Kapı 1: ekip planını onayla", "gate 1: approve the team plan"))
    p.add_argument("task")
    p = alt.add_parser("run", help=_("işçileri ve danışmanı çalıştır", "run the workers and the advisor"))
    p.add_argument("task")
    p = alt.add_parser("show", help=_("yamayı ve risk notlarını göster", "show the patch and risk notes"))
    p.add_argument("task")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("revise", help=_("Kapı 2: bir bölümü notla yeniden yaptır", "gate 2: redo a section with a note"))
    p.add_argument("task")
    p.add_argument("section")
    p.add_argument("--note", required=True)
    p = alt.add_parser("apply", help=_("Kapı 2: yamayı çalışma ağacına yaz", "gate 2: write the patch to the working tree"))
    p.add_argument("task")
    p = alt.add_parser("rollback", help=_("yarım kalan uygulamanın yazdığı dosyaları geri al",
                                         "roll back the files a half-finished apply wrote"))
    p.add_argument("task")
    p = alt.add_parser("reject", help=_("görevi kapat (depoya dokunmaz)", "close the task (repository untouched)"))
    p.add_argument("task")
    p = alt.add_parser("status", help=_("görevler ya da bir görevin durumu", "tasks, or one task's state"))
    p.add_argument("task", nargs="?")
    p.add_argument("--json", action="store_true")
    alt.add_parser("mcp", help=_("MCP sunucusu (stdio)", "MCP server (stdio)"))
    p = alt.add_parser("ui", help=_("onay sayfası (Kimi, Antigravity)", "approval page (Kimi, Antigravity)"))
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--json-ready", dest="json_hazir", action="store_true", help=_(
        "başka bir program için: hazır olunca standart çıktıya tek satır JSON yazar; tarayıcıyı açmaz",
        "for another program: prints one JSON line when ready; does not open a browser"))
    p.add_argument("--parent-stdin", dest="ebeveyn_stdin", action="store_true", help=_(
        "başka bir program için: standart girdi kapanınca kapanır",
        "for another program: stops when standard input closes"))
    araclar = ",".join(c.TUM_ARACLAR)
    p = alt.add_parser("integrate", help=_(
        "ajan araçlarına bağlar: beceri dosyası ve MCP sunucusu (Claude Code, Codex, Antigravity, Kimi Code; VS "
        "Code'a yalnız MCP kaydı)",
        "connect to agent tools: skill file and MCP server (VS Code gets the MCP registration only)"))
    p.add_argument("--tools", dest="araclar", metavar=_("araçlar", "tools"), help=_(
        f"virgülle: {araclar}. Verilmezse: bulunan araçlar listelenir ve hangilerine kurulacağı sorulur",
        f"comma-separated: {araclar}. Without it, the tools found are listed and you are asked"))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--skill-only", dest="yalniz_beceri", action="store_true",
                   help=_("yalnızca beceri dosyası", "skill file only"))
    g.add_argument("--mcp-only", dest="yalniz_mcp", action="store_true", help=_("yalnızca MCP kaydı", "MCP only"))
    p.add_argument("--dry-run", dest="goster", action="store_true",
                   help=_("yapılacakları yazar, hiçbir şeyi değiştirmez", "shows the plan, changes nothing"))
    p.add_argument("--force", action="store_true",
                   help=_("var olan kaydı ve beceri dosyasını yeniler", "renews the existing entry and skill file"))
    p = alt.add_parser("uninstall", help=_(
        "integrate ile kurulanları kaldırır (beceri klasörü Çöp Sepeti'ne, MCP kaydı silinir; önce sorar). Görevler "
        "ve program kalır",
        "removes what integrate installed (asks first). Tasks and the program stay"))
    p.add_argument("--tools", dest="araclar", metavar=_("araçlar", "tools"),
                   help=_(f"virgülle: {araclar}", f"comma-separated: {araclar}"))
    p.add_argument("--dry-run", dest="goster", action="store_true",
                   help=_("bulunanları yazar, hiçbir şeyi değiştirmez", "lists what was found, changes nothing"))
    p.add_argument("--yes", action="store_true", help=_("sormaz", "does not ask"))
    p = alt.add_parser("update", help=_(
        "pazar yerimizdeki araçları (theaiworkers, theaipanel, eklentileri) tek komutla günceller; önce gösterir ve "
        "sorar", "updates our marketplace's tools (theaiworkers, theaipanel, plugins) in one go; shows and asks first"))
    p.add_argument("--check", dest="sadece_bak", action="store_true",
                   help=_("yalnızca gösterir, hiçbir şeyi değiştirmez", "only shows, changes nothing"))
    p.add_argument("--yes", action="store_true", help=_("sormaz", "does not ask"))
    p = alt.add_parser("doctor", help=_(
        "model çağırmadan kurulumu denetler: sürümler, panel çekirdeği, ajan araçları, entegrasyonlar ve VS Code'da "
        "çift kayıt",
        "checks the setup without calling a model: versions, panel core, agent tools, integrations, VS Code duplicates"))
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.komut in ("integrate", "uninstall", "doctor", "update"):
        return _kurulum(a, girdi)
    if a.komut in ("mcp", "ui"):                   # masaüstü uygulamasından açıldıysa PATH eksik olabilir
        from .mcp import kabuk_ortamini_ekle
        kabuk_ortamini_ekle()
    try:
        cfg = ayarlar.yukle(a.config)
    except (OSError, UnicodeError, yaml.YAMLError) as e:
        print(_(f"HATA: panelin yapılandırma dosyası okunamadı: {e}",
                f"ERROR: could not read the panel's config file: {e}"), file=sys.stderr)
        return CIKIS_HATA
    try:
        return _komut(a, cfg, girdi)
    except c.HizmetHatasi as e:
        if e.ek.get("kod") == "ret":
            print(e.mesaj, file=sys.stderr)
            return CIKIS_RET
        return _hata_yaz(e)
    except KeyboardInterrupt:
        print(_("Durduruldu; aynı komut kaldığı yerden sürdürür.", "Stopped; the same command resumes."), file=sys.stderr)
        return 130


URUN = c.Urun("theaiworkers", lambda: pathlib.Path(__file__).with_name("veri") / "SKILL.md", "theaiworkers")


def _araclari_ayikla(metin: str | None) -> list[str] | None:
    araclar = [x.strip() for x in (metin or "").split(",") if x.strip()] or None
    if araclar and any(x not in c.TUM_ARACLAR for x in araclar):
        raise ValueError(_(f"Geçersiz araç; seçenekler: {', '.join(c.TUM_ARACLAR)}",
                           f"Invalid tool; choices: {', '.join(c.TUM_ARACLAR)}"))
    return araclar


def _kurulum(a, girdi) -> int:
    """integrate / uninstall / doctor: panelin ortak kodu (theaipanel.cekirdek) ürün adıyla çağrılır."""
    import yaml
    try:
        cfg = ayarlar.yukle(a.config)
    except (OSError, UnicodeError, yaml.YAMLError):
        cfg = {}                                    # kurulum adımları rolleri kullanmaz; doctor ayrıca söyler
        bozuk = True
    else:
        bozuk = False
    try:
        araclar = _araclari_ayikla(getattr(a, "araclar", None))
    except ValueError as e:
        print(e, file=sys.stderr)
        return CIKIS_KULLANIM
    if a.komut == "integrate":
        if not araclar and not a.goster:
            if not sys.stdin.isatty() and girdi is input:
                print(_("Hangi araçlara kurulacağını --tools ile seçin (ör. --tools claude,vscode). Önce görmek "
                        "için: theaiworkers integrate --dry-run",
                        "Choose the tools with --tools (e.g. --tools claude,vscode). To see them first: "
                        "theaiworkers integrate --dry-run"))
                return CIKIS_KULLANIM
            araclar = c.entegre_secimi_sor(cfg, girdi=girdi, urun=URUN)
            if not araclar:
                return 0
        return c.entegre_et(cfg, araclar, beceri=not a.yalniz_mcp, mcp=not a.yalniz_beceri, force=a.force,
                            goster=a.goster, urun=URUN)
    if a.komut == "update":
        if not a.sadece_bak and not a.yes and not sys.stdin.isatty() and girdi is input:
            print(_("Soru sorulamıyor. Önce görmek için: theaiworkers update --check; onaylıyorsanız --yes ekleyin.",
                    "Cannot ask. To see first: theaiworkers update --check; add --yes if you agree."))
            return CIKIS_KULLANIM
        return c.guncelle(cfg, sadece_bak=a.sadece_bak, evet=a.yes, girdi=girdi)
    if a.komut == "uninstall":
        if not a.goster and not a.yes and not sys.stdin.isatty() and girdi is input:
            print(_("Soru sorulamıyor. Önce görmek için: theaiworkers uninstall --dry-run; onaylıyorsanız --yes "
                    "ekleyin.", "Cannot ask. To see first: theaiworkers uninstall --dry-run; add --yes if you agree."))
            return CIKIS_KULLANIM
        return c.entegrasyonu_kaldir(cfg, URUN, goster=a.goster, evet=a.yes, araclar=araclar, girdi=girdi)
    return _doctor(cfg, bozuk, a.json)


def _doctor(cfg: dict, bozuk: bool, as_json: bool) -> int:
    import shutil
    ent = c.entegrasyon_durumu(cfg, URUN)
    engeller, uyarilar = [], list(ent["uyarilar"])
    if bozuk:
        engeller.append(_("panelin yapılandırma dosyası okunamadı (theaipanel doctor ayrıntıyı söyler)",
                          "the panel's config file could not be read (theaipanel doctor tells more)"))
    araclar = {}
    for info in c.catalog():
        if info.name in ("sahte", "fake"):
            continue
        if info.yerlesik:                           # ör. ollama: komut değil, yerel servis
            yol = "yerlesik" if c.ADAPTERS[info.name].kurulu_mu() else None
        else:
            yol = shutil.which(info.bin_name) if info.bin_name else None
        araclar[info.name] = {"kurulu": bool(yol), "yol": yol}
    if not any(v["kurulu"] for v in araclar.values()):
        engeller.append(_("işçi olarak kullanılabilecek bir yapay zekâ aracı bulunamadı (claude, codex, agy, kimi "
                          "ya da ollama)", "no AI tool usable as a worker was found (claude, codex, agy, kimi or ollama)"))
    rapor = {"surum": __version__, "panel_surumu": c.PANEL_SURUMU, "cekirdek": c.CEKIRDEK_SURUMU,
             "gorev_klasoru": str(ayarlar.gorev_klasoru(cfg)), "isci_araclari": araclar,
             "entegrasyon": ent["araclar"], "vscode": ent["vscode"], "engeller": engeller, "uyarilar": uyarilar}
    if as_json:
        _yaz(rapor)
    else:
        print(f"theaiworkers {__version__} · theaipanel {c.PANEL_SURUMU} · " + _("çekirdek", "core")
              + f" {c.CEKIRDEK_SURUMU}")
        print(_(f"Görev klasörü: {rapor['gorev_klasoru']}", f"Task folder: {rapor['gorev_klasoru']}"))
        print(_("İşçi olabilecek araçlar: ", "Tools usable as workers: ")
              + (", ".join(k for k, v in araclar.items() if v["kurulu"]) or _("yok", "none")))
        print(_("Entegrasyon (beceri · MCP kaydı):", "Integration (skill · MCP entry):"))
        for arac, d in ent["araclar"].items():
            if not d["kurulu"] and not d["beceri"] and not d["mcp"]:
                continue
            beceri = "-" if d["beceri"] is None else (_("var", "yes") if d["beceri"] else _("yok", "no"))
            print(f"  {d['ad']}: " + _("beceri", "skill") + f" {beceri} · MCP "
                  + (_("var", "yes") if d["mcp"] else _("yok", "no")))
        eklenti = ent["vscode"].get("eklenti") or []
        if eklenti:
            print("  VS Code: " + _("eklenti", "plugin") + " " + ", ".join(
                f"{e['pazar']}{' ' + str(e['surum']) if e.get('surum') else ''}" for e in eklenti))
        for baslik, liste in ((_("Engeller:", "Blockers:"), engeller), (_("Uyarılar:", "Warnings:"), uyarilar)):
            if liste:
                print("\n" + baslik)
                for satir in liste:
                    print(f"  - {satir}")
        if not engeller and not uyarilar:
            print("\n" + _("Engel ya da uyarı yok.", "No blockers or warnings."))
    return 1 if engeller else 0


def _komut(a, cfg: dict, girdi) -> int:
    k = a.komut
    if k == "new":
        aciklama = a.description
        if a.description_file:
            aciklama = pathlib.Path(a.description_file).expanduser().read_text(encoding="utf-8")
        v = hizmet.yeni(cfg, a.name, a.title, aciklama, a.repo, a.file)
        print(_(f"Görev açıldı: {v['ad']}", f"Task opened: {v['ad']}"))
        print(v["siradaki"])
        return 0
    if k == "split":
        d, is_ = _onayli(lambda iz: hizmet.bol_hazirla(cfg, a.task, {"arac": a.tool, "model": a.model}, iz), girdi)
        kod = hizmet.kilitle_calistir(d, is_)
        if kod == 0:
            oneri = hizmet.durum(cfg, a.task)["bolum_onerisi"]
            for b in oneri["bolumler"]:
                print(f"{b['id']} · {b['baslik']}: {', '.join(b['dosyalar'])}")
                print(f"   {b['aciklama']}")
                for r in b.get("riskler") or []:
                    print(_(f"   risk: {r}", f"   risk: {r}"))
            for r in oneri.get("riskler") or []:
                print(_(f"Genel risk: {r}", f"Overall risk: {r}"))
            print(_("Bölümleri onaylıyorsanız ekip planına koyun: theaiworkers plan <görev> <ekip.yaml>",
                    "If you agree with the sections, put them in the team plan: theaiworkers plan <task> <team.yaml>"))
        return kod
    if k == "plan":
        try:
            ham = _yukle_plan(a.plan_file)
        except (OSError, ValueError) as e:
            print(_(f"HATA: plan dosyası okunamadı: {e}", f"ERROR: could not read the plan file: {e}"), file=sys.stderr)
            return CIKIS_HATA
        sonuc = hizmet.plan_kaydet(cfg, a.task, ham)
        print(sonuc["ekran"])
        if sonuc["denetim"]["hatalar"]:
            print()
            print(_("Planda hata var; onaylanamaz:", "The plan has errors; it cannot be approved:"))
            for h in sonuc["denetim"]["hatalar"]:
                print(f"  - {h}")
            return CIKIS_HATA
        print()
        print(_("Onaylamak için: theaiworkers approve " + a.task, "To approve: theaiworkers approve " + a.task))
        return 0
    if k == "review":
        d, is_ = _onayli(lambda iz: hizmet.plan_incele_hazirla(cfg, a.task, iz), girdi)
        kod = hizmet.kilitle_calistir(d, is_)
        if kod == 0:
            for r in (hizmet.durum(cfg, a.task)["plan_incelemesi"] or {}).get("riskler") or []:
                print(f"- [{r['tur']}] {r['aciklama']}" + (f" → {r['oneri']}" if r.get("oneri") else ""))
        return kod
    if k == "approve":
        _onayli(lambda iz: hizmet.plan_onayla(cfg, a.task, iz), girdi)
        print(_("Plan onaylandı. Çalıştırmak için: theaiworkers run " + a.task,
                "Plan approved. To run: theaiworkers run " + a.task))
        return 0
    if k == "run":
        d, is_ = hizmet.calistir_hazirla(cfg, a.task)
        return hizmet.kilitle_calistir(d, is_)
    if k == "show":
        s = hizmet.sonuc(cfg, a.task)
        if a.json:
            _yaz(s)
            return 0
        print(s["yama"] or _("(yama boş)", "(empty patch)"))
        dn = s.get("danisman")
        if dn and not dn.get("hata"):
            print(_("Danışmanın risk notları:", "Advisor's risk notes:"))
            for r in dn["riskler"]:
                print(f"  [{r['ciddiyet']}] {r.get('dosya') or '-'} · {r['tur']}: {r['aciklama']}")
        for b, r in (s.get("raporlar") or {}).items():
            print(f"{b}: {r}")
        print(s["testler"])
        return 0
    if k == "revise":
        d, is_ = _onayli(lambda iz: hizmet.duzelt_hazirla(cfg, a.task, a.section, a.note, iz), girdi)
        return hizmet.kilitle_calistir(d, is_)
    if k == "apply":
        v = _onayli(lambda iz: hizmet.uygula(cfg, a.task, iz), girdi)
        print(v["mesaj"])
        return 0
    if k == "rollback":
        v = _onayli(lambda iz: hizmet.geri_al(cfg, a.task, iz), girdi)
        print(v["mesaj"])
        print(v["siradaki"])
        return 0
    if k == "reject":
        hizmet.ret_denetle(cfg, a.task)
        if not _sor(_("Görev kapatılsın mı? Depoya dokunulmaz. [e/H]: ", "Close the task? The repository is untouched. [y/N]: "), girdi):
            return CIKIS_RET
        hizmet.reddet(cfg, a.task)
        print(_("Görev reddedildi.", "Task rejected."))
        return 0
    if k == "status":
        if a.task:
            v = hizmet.durum(cfg, a.task)
            _yaz(v) if a.json else _durum_yaz(v)
        else:
            g = hizmet.gorevler(cfg)
            if a.json:
                _yaz(g)
            else:
                for x in g["gorevler"]:
                    print(f"{x['ad']}  {x['asama']}  {x.get('baslik') or ''}")
                if not g["gorevler"]:
                    print(_(f"Görev yok ({g['klasor']}).", f"No tasks ({g['klasor']})."))
        return 0
    if k == "mcp":
        from . import mcp
        return mcp.calistir(cfg)
    if k == "ui":
        from . import onay_sayfasi
        return onay_sayfasi.calistir(cfg, port=a.port, tarayici=not (a.no_browser or a.json_hazir),
                                     json_hazir=a.json_hazir, ebeveyn_stdin=a.ebeveyn_stdin)
    return CIKIS_KULLANIM
