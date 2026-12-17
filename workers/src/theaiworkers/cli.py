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
    a = ap.parse_args(argv)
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
        return onay_sayfasi.calistir(cfg, port=a.port, tarayici=not a.no_browser)
    return CIKIS_KULLANIM
