"""API işlevleri: HTTP'den bağımsız (test edilebilir). Her işlev (durum_kodu, sözlük) döndürür."""
from __future__ import annotations

import hashlib
import os
import pathlib
import re
import shutil
import tempfile

import yaml

from .. import __version__, dil, gunluk
from .. import round as rnd
from ..config import TEMPLATES_DIR, has_roles, rubric_names, shown_rubric_names, user_rubric_text
from ..dil import _
from ..kilit import Kilitli, calisma_kilidi, kilitli_mi
from . import durum as drm

AD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
DUZENLENEBILIR = ("decision", "action", "location", "severity", "note", "author_input", "duplicate_of")
KULLANICI_ALANLARI = ("action", "location", "title", "severity", "note")
UZANTILAR = {"md": ".md", "txt": ".txt", "tex": ".tex"}
MAX_GOVDE = 2 * 1024 * 1024


class ApiHatasi(Exception):
    def __init__(self, http_kodu: int, mesaj: str, **ek):
        super().__init__(mesaj)
        self.kod, self.mesaj, self.ek = http_kodu, mesaj, ek

    def sozluk(self) -> dict:
        return {"hata": self.mesaj, **self.ek}


def _gecerli_calisma(kok: pathlib.Path, ad: str) -> pathlib.Path | None:
    """works_dir altındaki doğrudan, sembolik bağ olmayan bir klasör; değilse None."""
    if not isinstance(ad, str) or not AD.fullmatch(ad) or ".." in ad:
        return None
    aday = kok / ad
    if aday.is_symlink():
        return None
    yol = aday.resolve()
    if yol.parent != kok.resolve() or not yol.is_dir():
        return None
    return yol


def calisma_yolu(ad: str) -> pathlib.Path:
    """Yalnızca works_dir altındaki doğrudan bir klasör; yol kaçışı yok."""
    yol = _gecerli_calisma(pathlib.Path(rnd.RUNS_DIR), ad)
    if yol is None:
        raise ApiHatasi(404, _("calisma bulunamadi", "work not found"))
    return yol


def _rol(e: dict | None) -> dict | None:
    if not e or not e.get("adapter"):
        return None
    return {"id": e.get("id"), "adapter": e.get("adapter"), "model": e.get("model"),
            "effort": e.get("effort") or e.get("reasoning_effort"), "enabled": e.get("enabled", True)}


def durum_bilgisi(cfg: dict) -> dict:
    return {"surum": __version__, "dil": dil.current(), "works_dir": str(rnd.RUNS_DIR), "rol_tanimli": has_roles(cfg),
            "roller": {"hakemler": [x for x in (_rol(r) for r in cfg.get("reviewers") or []) if x],
                       "editor": _rol(cfg.get("editor")), "revizor": _rol(cfg.get("reviser")),
                       "son_sinav": _rol(cfg.get("holdout"))}}


def calismalar(isler, arsiv: bool = False) -> dict:
    """Çalışma listesi; arsiv=True ise yalnızca arşivlenenler."""
    from ..arsiv import arsivde_mi
    kok = pathlib.Path(rnd.RUNS_DIR)
    liste = []
    if kok.is_dir():
        for d in kok.iterdir():
            yol = _gecerli_calisma(kok, d.name)
            if yol and arsivde_mi(yol) == arsiv and (any(yol.glob("metin.*")) or (yol / "run.json").exists()):
                i = isler.calisma_isi(yol.name)
                bilgi = drm.ozet(yol, i.sozluk() if i else None)
                if bilgi["durum"] != "calisiyor" and kilitli_mi(yol):
                    bilgi["durum"] = "calisiyor"
                liste.append(bilgi)
    liste.sort(key=lambda x: x["guncelleme"], reverse=True)
    return {"calismalar": liste}


def _arsiv_islemi(islem, *arg):
    from ..arsiv import ArsivHatasi
    try:
        return islem(*arg)
    except ArsivHatasi as e:
        raise ApiHatasi(409, str(e), kod="arsiv") from None
    except OSError as e:
        raise ApiHatasi(409, _(f"islem yapilamadi: {e.strerror or e}", f"could not do this: {e.strerror or e}"),
                        kod="arsiv") from None


def _bos_olmali(ad: str, isler) -> pathlib.Path:
    run_dir = calisma_yolu(ad)
    if isler.calisiyor_mu(ad):
        raise ApiHatasi(409, _("calisma su an calisiyor; bitince yeniden deneyin",
                               "the work is running; try again when it stops"), kod="calisiyor")
    return run_dir


def arsivle(ad: str, isler) -> dict:
    from .. import arsiv
    _arsiv_islemi(arsiv.arsivle, _bos_olmali(ad, isler))
    gunluk.ekle(calisma_yolu(ad), "arsivlendi")
    return {"ad": ad, "arsivde": True}


def arsivden_cikar(ad: str) -> dict:
    from .. import arsiv
    _arsiv_islemi(arsiv.arsivden_cikar, calisma_yolu(ad))
    gunluk.ekle(calisma_yolu(ad), "arsivden_cikarildi")
    return {"ad": ad, "arsivde": False}


def sil(ad: str, govde: dict, isler) -> dict:
    from .. import arsiv
    if (govde or {}).get("onay") is not True:
        raise ApiHatasi(422, _("silmek icin onay gerekli", "deleting needs confirmation"), kod="onay")
    run_dir = _bos_olmali(ad, isler)
    gunluk.ekle(run_dir, "cop_kutusuna_tasindi")
    return {"cop_ad": _arsiv_islemi(arsiv.sil, run_dir), "gun": arsiv.COP_GUN}


def cop() -> dict:
    from .. import arsiv
    return {"cop": _arsiv_islemi(arsiv.cop_listesi), "gun": arsiv.COP_GUN}


def cop_geri_al(cop_ad: str) -> dict:
    from .. import arsiv
    return {"ad": _arsiv_islemi(arsiv.geri_al, cop_ad)}


def cop_kalici_sil(cop_ad: str, govde: dict) -> dict:
    from .. import arsiv
    if (govde or {}).get("onay") is not True:
        raise ApiHatasi(422, _("kalici silmek icin onay gerekli", "permanent delete needs confirmation"), kod="onay")
    _arsiv_islemi(arsiv.kalici_sil, cop_ad)
    return {"silindi": cop_ad}


def calisma(ad: str, isler) -> dict:
    run_dir = calisma_yolu(ad)
    i = isler.calisma_isi(ad)
    bilgi = drm.ayrinti(run_dir, i.sozluk() if i else None)
    kayitlar = gunluk.oku(run_dir, 50)
    bilgi["gunluk"] = {"kayitlar": [{"at": k.get("at"), "olay": k.get("olay"), "kaynak": k.get("kaynak"),
                                     "tur": k.get("tur"), "ozet": gunluk.satir(k)} for k in reversed(kayitlar)],
                       "zincir": gunluk.dogrula(run_dir)}
    zincir = bilgi["gunluk"]["zincir"]
    bilgi["gunluk_md"] = gunluk.markdown(kayitlar, zincir) if kayitlar or not zincir["saglam"] else None
    if bilgi["durum"] != "calisiyor" and kilitli_mi(run_dir):
        bilgi["durum"] = "calisiyor"
        bilgi["kararlar"] = None
        bilgi["mesaj"] = _("Bu calisma su an baska bir yerde (or. komut satirinda) calisiyor.",
                           "This work is running elsewhere right now (e.g. in the command line).")
    return bilgi


# --- veri koruma ----------------------------------------------------------------------------
def veri_korumasi(cfg: dict, belgeler: dict[str, str], onay) -> None:
    """Komut satırındaki onay sorusunun karşılığı. Önce bütün belgelerde engelleyici tablo satırları; sonra korunan
    desenler bütün belgeler için birlikte raporlanır (onay hepsini kapsar). Eşleşen metin yanıtta tekrarlanmaz."""
    from ..guard import scan
    koruma = cfg.get("data_guard") or {}
    if not koruma.get("enabled", True):
        return
    raporlar = {ad: scan(icerik or "", koruma.get("patterns") or []) for ad, icerik in belgeler.items()}
    engel = {ad: [no for no, _x in r.table_rows] for ad, r in raporlar.items() if r.blocked}
    if engel:
        raise ApiHatasi(422, _("veri koruma: kimlik tablosuna benzeyen satirlar var; gonderilmez",
                               "data guard: identifier-table-like lines found; this will not be sent"),
                        kod="veri_koruma_engel", satirlar=engel)
    isaret = {ad: [no for no, _x in r.pattern_hits] for ad, r in raporlar.items() if r.needs_confirmation}
    if isaret and onay is not True:
        raise ApiHatasi(422, _("veri koruma: korunan desenler var; gondermek icin onaylayin",
                               "data guard: protected patterns found; confirm to send"),
                        kod="veri_koruma_onay", satirlar=isaret)


def _liste(deger, ad: str) -> list:
    if deger is None:
        return []
    if not isinstance(deger, list):
        raise ApiHatasi(400, _(f"'{ad}' liste olmali", f"'{ad}' must be a list"))
    return deger


# --- kararlar -------------------------------------------------------------------------------
def _birlestir(mevcut: list[dict], gelen: list, anahtar: str) -> list[dict]:
    gelen_idx = {}
    for g in _liste(gelen, anahtar):
        if not isinstance(g, dict) or g.get(anahtar) is None:
            raise ApiHatasi(400, _(f"her ogede '{anahtar}' olmali", f"each item needs '{anahtar}'"))
        gelen_idx[str(g[anahtar])] = g
    sonuc = []
    for m in mevcut or []:
        yeni = dict(m)
        g = gelen_idx.pop(str(m.get(anahtar)), None)
        if g:
            for alan in DUZENLENEBILIR:
                if alan in g:
                    deger = g[alan]
                    if deger is not None and not isinstance(deger, str):
                        raise ApiHatasi(400, _(f"'{alan}' metin olmali", f"'{alan}' must be text"))
                    yeni[alan] = deger.strip() if isinstance(deger, str) else deger
        sonuc.append(yeni)
    if gelen_idx:
        raise ApiHatasi(400, _(f"bilinmeyen maddeler: {sorted(gelen_idx)}", f"unknown items: {sorted(gelen_idx)}"))
    return sonuc


def _kullanici_maddeleri(gelen: list) -> list[dict]:
    sonuc = []
    for g in _liste(gelen, "user_items"):
        if not isinstance(g, dict):
            raise ApiHatasi(400, _("kendi maddeleriniz nesne olmali", "your items must be objects"))
        m = {}
        for alan in KULLANICI_ALANLARI:
            if g.get(alan) is not None:
                if not isinstance(g[alan], str):
                    raise ApiHatasi(400, _(f"'{alan}' metin olmali", f"'{alan}' must be text"))
                if g[alan].strip():
                    m[alan] = g[alan].strip()
        if not m.get("action"):
            raise ApiHatasi(422, _("kendi maddenizde 'action' bos olamaz", "your item needs an 'action'"))
        sonuc.append(m)
    return sonuc


def calisma_cfg(cfg: dict, run_dir: pathlib.Path, *, sabitle: bool = False) -> dict:
    """Çalışmanın kendi ayarlarıyla birleşik yapılandırma. sabitle: ayar dosyası yoksa genel ayarlardan oluşturulur
    (işten önce; sonraki genel değişiklikler bu çalışmayı etkilemez)."""
    from ..config import calisma_ayarlarini_sabitle, work_config
    if sabitle:
        calisma_ayarlarini_sabitle(cfg, run_dir)
    return work_config(cfg, run_dir)


def kararlari_kaydet(ad: str, govde: dict, cfg: dict, isler) -> dict:
    """Okuma, birleştirme, doğrulama ve atomik yazma çalışma kilidi altında; eski sekmeden gelen istek (farklı tur) 409."""
    from ..loop import GateError, parse_decisions
    run_dir = calisma_yolu(ad)
    cfg = calisma_cfg(cfg, run_dir)
    if not isinstance(govde, dict):
        raise ApiHatasi(400, _("gecersiz govde", "invalid body"))
    if isler.calisiyor_mu(ad):
        raise ApiHatasi(409, _("calisma su an calisiyor", "the work is running"))
    try:
        with calisma_kilidi(run_dir):
            d = drm.durum(run_dir)
            n = drm.karar_turu(run_dir, d) if d in drm.KARAR_DURUMLARI else None
            if not n:
                raise ApiHatasi(409, _("bu calismada karar bekleyen bir kapi yok", "this work has no open decision gate"))
            if govde.get("round") != n:
                raise ApiHatasi(409, _(f"sayfa eski: calisma su an tur {n}'de; sayfayi yenileyin",
                                       f"the page is stale: the work is now at round {n}; reload the page"),
                                kod="eski_tur", round=n)
            rd = run_dir / f"tur-{n:02d}"
            yol = rd / "decisions.yaml"
            if yol.is_symlink():
                raise ApiHatasi(409, _("karar dosyasi gecersiz", "the decisions file is invalid"))
            ham = yol.read_bytes()
            beklenen = govde.get("beklenen_sha256")
            if beklenen is not None and hashlib.sha256(ham).hexdigest() != beklenen:   # MCP: form açıkken değişti
                raise ApiHatasi(409, _("kararlar soru acikken degisti; kaydedilmedi",
                                       "the decisions changed while the question was open; not saved"), kod="degisti")
            metin = ham.decode("utf-8")
            baslik = "".join(x for x in metin.splitlines(keepends=True) if x.startswith("#"))
            try:
                doc = yaml.safe_load(metin) or {}
            except yaml.YAMLError:
                raise ApiHatasi(409, _("karar dosyasi bozuk; komut satirindan duzeltin",
                                       "the decisions file is broken; fix it from the command line")) from None
            doc["plan"] = _birlestir(doc.get("plan") or [], govde.get("plan"), "id")
            doc["ask"] = _birlestir(doc.get("ask") or [], govde.get("ask"), "ledger_id")
            if "user_items" in govde:
                doc["user_items"] = _kullanici_maddeleri(govde.get("user_items"))
            # Sağlayıcılara gidecek serbest metinler (notlar, yazar bilgisi, kendi maddeleri) de taranır.
            serbest = []
            for m in [*doc["plan"], *doc["ask"], *(doc.get("user_items") or [])]:
                serbest += [str(m.get(k) or "") for k in ("action", "note", "author_input", "title", "location")]
            veri_korumasi(cfg, {"kararlar": "\n".join(serbest)}, govde.get("onay"))
            yeni = baslik + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=100)

            meta = rnd.load_run(run_dir)
            editor = rnd.load_json(rd / "editor.json")
            ledger = rnd.load_json(run_dir / "ledger.json", [])
            with tempfile.TemporaryDirectory(prefix="theaipanel-karar-") as tmp:
                t = pathlib.Path(tmp) / rd.name          # tur numarası klasör adından okunur (round_no)
                t.mkdir()
                (t / "decisions.yaml").write_text(yeni, encoding="utf-8")
                if (rd / "round.json").exists():
                    shutil.copyfile(rd / "round.json", t / "round.json")
                try:
                    parse_decisions(t, editor, auto=meta.get("gate") == "auto", ledger=ledger)
                except GateError as e:
                    raise ApiHatasi(422, str(e)) from e
            gecici = yol.with_name(f".decisions.{os.getpid()}.yaml")
            gecici.write_text(yeni, encoding="utf-8", newline="")   # satır sonu çevrilmez: özet diskle aynı
            os.replace(gecici, yol)                          # atomik: okuyucu yarım dosya görmez
            with gunluk.kaynak("arayuz"):
                gunluk.ekle(run_dir, "kararlar_kaydedildi", tur=n,
                            plan={str(m.get("id")): m.get("decision") for m in doc["plan"]} or None,
                            sorular={str(m.get("ledger_id")): m.get("decision") for m in doc["ask"]} or None,
                            kendi_maddeler=len(doc.get("user_items") or []) or None,
                            decisions_sha256=hashlib.sha256(yeni.encode("utf-8")).hexdigest())
    except Kilitli:
        raise ApiHatasi(409, _("calisma su an calisiyor", "the work is running")) from None
    kararlar = yaml.safe_load(yeni)
    kararlar["round"] = n
    return {"kararlar": kararlar, "sha256": hashlib.sha256(yeni.encode("utf-8")).hexdigest()}


# --- işler -----------------------------------------------------------------------------------
# Komut satırı için yazılmış yönerge satırları (arayüzde karşılığı düğmeler); iş günlüğüne alınmaz.
_CLI_YONERGE = re.compile(r"theaipanel (continue|finish|holdout|brief)\b|decisions\.yaml|editor\.md'yi okuyun|"
                          r"son-kabul\.md'yi okuyun|then edit .*decisions|read .*editor\.md|read .*son-kabul\.md",
                          re.IGNORECASE)


def _arayuz_cikisi(run_dir: pathlib.Path, fonksiyon, cfg: dict):
    """İşin çıktısından komut satırı yönergelerini ayıklar; iş bitince durumun arayüzdeki karşılığını ekler."""
    def calistir(out):
        def suz(*parcalar):
            metin = " ".join(str(p) for p in parcalar)
            kalan = [x for x in metin.splitlines() if not _CLI_YONERGE.search(x)]
            if kalan or not metin.strip():
                out("\n".join(kalan))
        from .. import kullanim
        with gunluk.kaynak("arayuz"), kullanim.calisma(run_dir, cfg):
            kod = fonksiyon(suz)
        try:
            out("")
            out("→ " + drm.mesaj(drm.durum(run_dir), run_dir))
        except Exception:
            pass
        return kod
    return calistir


def _on_kosullu(fonksiyon, on_kosul):
    """on_kosul() iş kilidi alındıktan sonra çalışır; metin döndürürse iş yapılmadan biter (MCP onayı içeriğe bağlı)."""
    if on_kosul is None:
        return fonksiyon

    def f(out):
        engel = on_kosul()
        if engel:
            out(engel)
            return 3
        return fonksiyon(out)
    return f


def _is_baslat(run_dir, tur, fonksiyon, isler, cfg: dict) -> dict:
    try:
        return {"is": isler.baslat(run_dir, tur, _arayuz_cikisi(run_dir, fonksiyon, cfg),
                                   istem_dili=cfg.get("report_language")).sozluk()}
    except Kilitli:
        raise ApiHatasi(409, _("calisma su an baska bir iste", "the work is busy with another job")) from None


def devam(ad: str, govde: dict, cfg: dict, isler, on_kosul=None) -> dict:
    from ..loop import continue_run
    run_dir = calisma_yolu(ad)
    if not (run_dir / "run.json").exists():
        raise ApiHatasi(409, _("calisma henuz baslatilmadi", "the work has not started"))
    cfg = calisma_cfg(cfg, run_dir, sabitle=True)
    secenek = {k: (govde or {}).get(k) is True for k in ("retry_reviewers", "verify_round", "brief_round",
                                                          "partial_reviewers")}
    return _is_baslat(run_dir, "devam", _on_kosullu(lambda out: continue_run(run_dir, cfg, out=out, **secenek), on_kosul),
                      isler, cfg)


def bitir(ad: str, cfg: dict, isler, on_kosul=None) -> dict:
    from ..loop import finish_run
    run_dir = calisma_yolu(ad)
    if not (run_dir / "run.json").exists():
        raise ApiHatasi(409, _("calisma henuz baslatilmadi", "the work has not started"))
    cfg = calisma_cfg(cfg, run_dir, sabitle=True)
    return _is_baslat(run_dir, "bitir", _on_kosullu(lambda out: finish_run(run_dir, cfg, out=out), on_kosul),
                      isler, cfg)


def _ozet(run_dir: pathlib.Path) -> tuple[pathlib.Path, str, str, str]:
    taslaklar = sorted(p for p in run_dir.glob("metin.*") if p.is_file() and not p.is_symlink())
    brief = run_dir / "brief.md"
    if len(taslaklar) != 1 or not brief.is_file() or brief.is_symlink():
        raise ApiHatasi(409, _("calisma klasorunde tek bir metin.* ve brief.md olmali",
                               "the work folder needs exactly one metin.* and a brief.md"))
    metin, b = taslaklar[0].read_text(encoding="utf-8"), brief.read_text(encoding="utf-8")
    imza = hashlib.sha256((metin + "\0" + b).encode("utf-8")).hexdigest()
    return taslaklar[0], metin, b, imza


def _ilk_tur(run_dir: pathlib.Path, olcut: str, imza: str, cfg: dict, out) -> int:
    from ..loop import continue_run, gate_message
    taslak, _m, _b, simdiki = _ozet(run_dir)        # kilit altında: taranan içerik değişmiş olmamalı
    if simdiki != imza:
        out(_("Metin ya da brief veri koruma taramasindan sonra degisti; baslatilmadi. Tekrar deneyin.",
              "The text or brief changed after the data guard scan; not started. Try again."))
        return 3
    run = rnd.create_run(taslak, run_dir / "brief.md", olcut, cfg, max_rounds=cfg["max_rounds"], gate=cfg["gate"],
                         run_dir=run_dir)
    rnd.run_reviews(run, 1, cfg, out=out)
    if rnd.run_editor(run, 1, cfg, out=out) is None:
        out(_("Tur tamamlanamadi.", "The round could not be completed."))
        return 1
    if rnd.load_run(run)["gate"] == "auto":
        return continue_run(run, cfg, out=out)
    return gate_message(run, 1, out)


def saglayicilar(cfg: dict, meta: dict | None = None) -> list[dict]:
    """Metni alacak roller ve verinin gideceği yer. Son sınav hakemi çalışmada açılmışsa (config kapalı olsa da)
    listededir."""
    from ..adapters import ADAPTERS
    from ..holdout import is_enabled
    roller = [(r, r.get("id")) for r in cfg.get("reviewers") or [] if isinstance(r, dict) and r.get("enabled", True)]
    roller += [(cfg.get("editor"), _("editor", "editor")), (cfg.get("reviser"), _("revizor", "reviser"))]
    h = cfg.get("holdout")
    if isinstance(h, dict) and is_enabled(meta or {}, cfg):
        roller.append((h, _("son sinav hakemi", "holdout reviewer")))
    satirlar = []
    for r, rol in roller:
        if not isinstance(r, dict) or r.get("adapter") not in ADAPTERS:
            continue
        sinif = ADAPTERS[r["adapter"]]
        uc = sinif.configured_endpoint(cfg)
        not_ = _(sinif.info.data_note, sinif.info.data_note_en or sinif.info.data_note)
        if uc and uc.get("host"):
            not_ = _(f"Metin {uc['host']} adresine gonderilir.", f"Text is sent to {uc['host']}.")
        satirlar.append({"rol": rol or r.get("id") or "", "adapter": r["adapter"], "model": r.get("model"),
                         "veri": not_})
    return satirlar


def gonderim_onayi(cfg: dict, govde: dict) -> None:
    """İlk gönderimden önce açık onay: metin, brief ve ölçüt hangi sağlayıcılara gidecek, kullanıcı görüp onaylar.
    Onay isteğin kendisinde taşınır (`gonderim_onayi: true`); yoksa alıcı listesiyle 422 döner."""
    if (govde or {}).get("gonderim_onayi") is True:
        return
    raise ApiHatasi(422, _("Metin, brief ve olcut su rollere gonderilecek:",
                           "The text, brief and rubric will be sent to these roles:"),
                    kod="gonderim_onayi", alicilar=saglayicilar(cfg))


def baslat(ad: str, govde: dict, cfg: dict, isler) -> dict:
    run_dir = calisma_yolu(ad)
    if (run_dir / "run.json").exists():
        raise ApiHatasi(409, _("calisma zaten baslatilmis", "the work has already started"))
    if isler.calisiyor_mu(ad):
        raise ApiHatasi(409, _("calisma su an calisiyor", "the work is running"), kod="calisiyor")
    cfg = calisma_cfg(cfg, run_dir, sabitle=True)
    olcut = (govde or {}).get("olcut")
    if olcut not in rubric_names():
        raise ApiHatasi(422, _("gecersiz olcut", "invalid rubric"))
    if not has_roles(cfg):
        raise ApiHatasi(409, _("roller tanimli degil: once theaipanel setup", "no roles defined: run theaipanel setup"))
    _t, metin, brief, imza = _ozet(run_dir)
    beklenen = (govde or {}).get("imza")
    if beklenen is not None and beklenen != imza:     # onay, gösterilen içeriğe bağlı (MCP)
        raise ApiHatasi(409, _("metin ya da brief onaydan sonra degisti; baslatilmadi",
                               "the text or brief changed after it was confirmed; not started"), kod="degisti")
    veri_korumasi(cfg, {"metin": metin, "brief": brief, **user_rubric_text(olcut)}, (govde or {}).get("onay"))
    gonderim_onayi(cfg, govde)
    return _is_baslat(run_dir, "review", lambda out: _ilk_tur(run_dir, olcut, imza, cfg, out), isler, cfg)


def yeni_calisma(govde: dict, cfg: dict, isler) -> tuple[int, dict]:
    if not isinstance(govde, dict):
        raise ApiHatasi(400, _("gecersiz govde", "invalid body"))
    ad, metin, brief = govde.get("ad"), govde.get("metin"), govde.get("brief")
    if not isinstance(ad, str) or not ad.strip() or not isinstance(metin, str) or not metin.strip() \
            or not isinstance(brief, str):
        raise ApiHatasi(422, _("ad, metin ve brief gerekli", "name, text and brief are required"))
    uzanti_adi = govde.get("uzanti") or "md"
    uzanti = UZANTILAR.get(uzanti_adi) if isinstance(uzanti_adi, str) else None
    if uzanti is None:
        raise ApiHatasi(422, _("uzanti md, txt ya da tex olmali", "extension must be md, txt or tex"))
    baslat_mi = govde.get("baslat") is True
    olcut = govde.get("olcut")
    # Bu çalışmanın ayarları (yeni çalışma akışının Ayarlar adımı). Verilmezse genel ayarlar kopyalanır.
    calisma_ayari = None
    if govde.get("ayarlar") is not None:
        from ..config import _rolleri_hazirla
        from .ayarlar import calisma_ayarlarini_dogrula
        calisma_ayari = calisma_ayarlarini_dogrula(govde.get("ayarlar"), cfg)
        cfg = _rolleri_hazirla({**cfg, **calisma_ayari})
    # Bütün denetimler klasör oluşturulmadan önce: başarısız istek diskte sahipsiz klasör bırakmaz.
    if baslat_mi:
        if olcut not in rubric_names():
            raise ApiHatasi(422, _("gecersiz olcut", "invalid rubric"))
        if not has_roles(cfg):
            raise ApiHatasi(409, _("roller tanimli degil: once theaipanel setup",
                                   "no roles defined: run theaipanel setup"))
    veri_korumasi(cfg, {"metin": metin, "brief": brief, **(user_rubric_text(olcut) if baslat_mi else {})},
                  govde.get("onay"))
    if baslat_mi:
        gonderim_onayi(cfg, govde)
    for _deneme in range(5):                    # aynı ada eşzamanlı iki istek: mkdir atomiktir, çakışan yeniden dener
        work = rnd.new_work_dir(ad.strip())
        try:
            work.mkdir(parents=True)
            break
        except FileExistsError:
            continue
    else:
        raise ApiHatasi(409, _("calisma klasoru olusturulamadi; tekrar deneyin", "could not create the work folder; retry"))
    if not AD.fullmatch(work.name) or work.resolve().parent != pathlib.Path(rnd.RUNS_DIR).resolve():
        shutil.rmtree(work, ignore_errors=True)
        raise ApiHatasi(422, _("gecersiz calisma adi", "invalid work name"))
    (work / f"metin{uzanti}").write_text(metin, encoding="utf-8")
    (work / "brief.md").write_text(brief, encoding="utf-8")
    from ..config import calisma_ayarlarini_sabitle, calisma_ayarlarini_yaz
    if calisma_ayari is not None:
        calisma_ayarlarini_yaz(work, calisma_ayari)
    else:
        calisma_ayarlarini_sabitle(cfg, work)
    sonuc = {"ad": work.name, "is": None}
    if baslat_mi:
        sonuc["is"] = baslat(work.name, {"olcut": olcut, "onay": True, "gonderim_onayi": True}, cfg, isler)["is"]
    return 201, sonuc


def brief_sablonu() -> dict:
    yol = TEMPLATES_DIR / "en" / "brief.md" if dil.current() == "en" else TEMPLATES_DIR / "brief.md"
    if not yol.is_file():
        yol = TEMPLATES_DIR / "brief.md"
    return {"brief": yol.read_text(encoding="utf-8")}


def olcutler() -> dict:
    return {"olcutler": shown_rubric_names()}
