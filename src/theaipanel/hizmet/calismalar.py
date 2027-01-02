"""Çalışmaların kullanım durumları: komut satırı, web arayüzü ve MCP aynı işlevleri kullanır.

HTTP'den bağımsızdır; hata durumunda HizmetHatasi yükseltir (arayüz kendi biçimine çevirir)."""
from __future__ import annotations

import contextlib
import hashlib
import pathlib
import re
import shutil

import yaml

from .. import __version__, dil, fs, gunluk, kararlar
from .. import round as rnd
from ..config import TEMPLATES_DIR, ek_env, has_roles, rubric_names, shown_rubric_names, user_rubric_text
from ..dil import _
from ..kilit import Kilitli, calisma_kilidi, kilitli_mi
from . import durum as drm
from .hatalar import HataTuru, HizmetHatasi

AD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
DUZENLENEBILIR = ("decision", "action", "location", "severity", "note", "author_input", "duplicate_of")
KULLANICI_ALANLARI = ("action", "location", "title", "severity", "note")
UZANTILAR = {"md": ".md", "txt": ".txt", "tex": ".tex"}
MAX_GOVDE = 2 * 1024 * 1024
MAX_WORD = 12 * 1024 * 1024        # Word belgesi yüklerken istek gövdesi (base64) için üst sınır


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
    yol = _gecerli_calisma(pathlib.Path(rnd.runs_dir()), ad)
    if yol is None:
        raise HizmetHatasi(HataTuru.BULUNAMADI, _("çalışma bulunamadı", "work not found"))
    return yol


def _rol(e: dict | None) -> dict | None:
    if not e or not e.get("adapter"):
        return None
    return {"id": e.get("id"), "adapter": e.get("adapter"), "model": e.get("model"),
            "effort": e.get("effort") or e.get("reasoning_effort"), "enabled": e.get("enabled", True)}


def durum_bilgisi(cfg: dict) -> dict:
    return {"surum": __version__, "dil": dil.current(), "works_dir": str(rnd.runs_dir()), "rol_tanimli": has_roles(cfg),
            "roller": {"hakemler": [x for x in (_rol(r) for r in cfg.get("reviewers") or []) if x],
                       "editor": _rol(cfg.get("editor")), "revizor": _rol(cfg.get("reviser")),
                       "son_sinav": _rol(cfg.get("holdout"))}}


def calismalar(isler, arsiv: bool = False) -> dict:
    """Çalışma listesi; arsiv=True ise yalnızca arşivlenenler."""
    from ..arsiv import arsivde_mi
    from ..sahiplik import calisma_mi
    kok = pathlib.Path(rnd.runs_dir())
    liste = []
    if kok.is_dir():
        for d in kok.iterdir():
            yol = _gecerli_calisma(kok, d.name)
            if yol and arsivde_mi(yol) == arsiv and calisma_mi(yol):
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
        raise HizmetHatasi(HataTuru.CAKISMA, str(e), kod="arsiv") from None
    except OSError as e:
        raise HizmetHatasi(HataTuru.CAKISMA, _(f"işlem yapılamadı: {e.strerror or e}", f"could not do this: {e.strerror or e}"),
                        kod="arsiv") from None


def _bos_olmali(ad: str, isler) -> pathlib.Path:
    run_dir = calisma_yolu(ad)
    if isler.calisiyor_mu(ad):
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor; bitince yeniden deneyin",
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
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("silmek için onay gerekli", "deleting needs confirmation"), kod="onay")
    run_dir = _bos_olmali(ad, isler)
    cop_ad = _arsiv_islemi(arsiv.sil, run_dir)
    # Olay ancak taşıma başarılıysa yazılır (günlük çalışmayla birlikte çöp kutusundadır).
    with contextlib.suppress(OSError):
        gunluk.ekle(arsiv.cop_klasoru() / cop_ad, "cop_kutusuna_tasindi")
    return {"cop_ad": cop_ad, "gun": arsiv.COP_GUN}


def cop() -> dict:
    from .. import arsiv
    return {"cop": _arsiv_islemi(arsiv.cop_listesi), "gun": arsiv.COP_GUN}


def cop_geri_al(cop_ad: str) -> dict:
    from .. import arsiv
    return {"ad": _arsiv_islemi(arsiv.geri_al, cop_ad)}


def cop_kalici_sil(cop_ad: str, govde: dict) -> dict:
    from .. import arsiv
    if (govde or {}).get("onay") is not True:
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("kalıcı silmek için onay gerekli", "permanent delete needs confirmation"), kod="onay")
    _arsiv_islemi(arsiv.kalici_sil, cop_ad)
    return {"silindi": cop_ad}


def calisma(ad: str, isler, cfg: dict | None = None) -> dict:
    """Çalışmanın ayrıntısı. cfg verilirse sayfanın gördüğü işlem izi de eklenir (islem_izi): sayfadaki düğmeler
    onu geri gönderir, işlem o andaki durumla karşılaştırılarak yapılır."""
    run_dir = calisma_yolu(ad)
    i = isler.calisma_isi(ad)
    bilgi = drm.ayrinti(run_dir, i.sozluk() if i else None)
    if cfg is not None and (run_dir / "run.json").is_file() and bilgi["durum"] != "calisiyor":
        try:
            bilgi["islem_izi"] = islem_izi(run_dir, cfg)
        except (OSError, ValueError):
            bilgi["islem_izi"] = None
    kayitlar = gunluk.oku(run_dir, 50)
    bilgi["gunluk"] = {"kayitlar": [{"at": k.get("at"), "olay": k.get("olay"), "kaynak": k.get("kaynak"),
                                     "tur": k.get("tur"), "ozet": gunluk.satir(k)} for k in reversed(kayitlar)],
                       "zincir": gunluk.dogrula(run_dir)}
    zincir = bilgi["gunluk"]["zincir"]
    bilgi["gunluk_md"] = gunluk.markdown(kayitlar, zincir) if kayitlar or not zincir["saglam"] else None
    if bilgi["durum"] != "calisiyor" and kilitli_mi(run_dir):
        bilgi["durum"] = "calisiyor"
        bilgi["kararlar"] = None
        bilgi["mesaj"] = _("Bu çalışma şu an başka bir yerde (or. komut satırında) çalışıyor.",
                           "This work is running elsewhere right now (e.g. in the command line).")
    if bilgi["durum"] == "bitti":
        from ..ilk_izlenim import ADRES
        bilgi["ilk_izlenim"] = ADRES          # web'in bitiş ekranındaki bağlantı
    return bilgi


def _performans_yaniti(r: dict) -> dict:
    from .. import performans
    return {"rapor": r, "markdown": "\n".join(performans.markdown(r)), "svg": performans.svg(r),
            "svg_koyu": performans.svg(r, tema="koyu")}


def performans(ad: str) -> dict:
    """Kim ne yaptı: bir çalışmanın rol ve model başına raporu, Markdown tablosu ve paylaşılabilir görseli."""
    from .. import performans as prf
    return _performans_yaniti(prf.hesapla(calisma_yolu(ad)))


def performans_hepsi() -> dict:
    """Arşivde olmayan, en az bir turu çalışmış bütün çalışmaların birleşik raporu."""
    from .. import performans as prf
    raporlar = [prf.hesapla(d) for d in prf.tum_calismalar(pathlib.Path(rnd.runs_dir()))]
    if not raporlar:
        return {"rapor": None, "markdown": "", "svg": "", "svg_koyu": ""}
    return _performans_yaniti(prf.birlestir(raporlar))


# --- veri koruma ----------------------------------------------------------------------------
def belge_adlari() -> dict[str, str]:
    """Denetlenen belgelerin kullanıcıya gösterilen adları (bilinmeyen ad olduğu gibi gösterilir)."""
    return {"metin": _("metin", "text"), "brief": _("görev tanımı", "brief"), "kararlar": _("kararlar", "decisions")}


def gorunmez_korumasi(belgeler: dict[str, str], onay, **ek) -> bool:
    """Görünmez karakter uyarısı (gorunmez.py). onay: uyarıyla birlikte verilen iz; başka bir metin için verilmiş
    onay ya da düz `true` sayılmaz. Uyarı gerektiyse (ve bu içerik için onaylandıysa) True."""
    from .. import gorunmez
    bulgular = gorunmez.tara(belgeler)
    if not bulgular:
        return False
    izi = gorunmez.iz(belgeler, bulgular)
    if onay != izi:
        raise HizmetHatasi(HataTuru.ISLENEMEZ, gorunmez.baslik(), kod="gorunmez_karakter_onay", gorunmez=bulgular,
                           gorunmez_satirlar=[*gorunmez.satirlar(bulgular, belge_adlari()), gorunmez.aciklama()],
                           gorunmez_izi=izi, **ek)
    return True


def veri_korumasi(cfg: dict, belgeler: dict[str, str], govde: dict, *, gonderiliyor: bool = True, **ek) -> bool:
    """Gönderimden önceki içerik denetimi; komut satırındaki onay sorularının karşılığı. govde.gorunmez_onay:
    görünmez karakter uyarısının onayı; govde.onay: veri korumanın onayı. Veri korumada önce bütün belgelerde
    engelleyici tablo satırları; sonra korunan desenler bütün belgeler için birlikte raporlanır (onay hepsini kapsar).
    Eşleşen metin yanıtta tekrarlanmaz. gonderiliyor=False (yalnızca çalışma klasörü açılıyor): görünmez karakter
    uyarısı incelemeyi başlatırken, gönderim onayıyla birlikte sorulur. ek: hata yanıtına eklenecek alanlar (ör.
    onayın bağlı olduğu içerik özeti). Onay gerektiyse (ve verildiyse) True."""
    from ..guard import scan, yalniz_yerel
    onay = govde.get("onay")
    gorunmez_onaylandi = gonderiliyor and gorunmez_korumasi(belgeler, govde.get("gorunmez_onay"), **ek)
    koruma = cfg.get("data_guard") or {}
    if not koruma.get("enabled", True) or yalniz_yerel(cfg):     # bütün roller yerel: metin bilgisayardan çıkmaz
        return gorunmez_onaylandi
    raporlar = {ad: scan(icerik or "", koruma.get("patterns") or []) for ad, icerik in belgeler.items()}
    # Korunan desenler ve kimlik tablosuna benzeyen satırlar (ör. müşteri numaraları) birlikte gösterilir; ikisi de
    # açık onayla gönderilebilir (sıradan bir sayı tablosu da bu kurala uyabilir).
    isaret = {ad: sorted({no for no, _x in r.pattern_hits} | ({no for no, _x in r.table_rows} if r.tablo_suphesi
                                                                 else set()))
              for ad, r in raporlar.items() if r.needs_confirmation}
    if isaret and onay is not True:
        tablo = any(r.tablo_suphesi for r in raporlar.values())
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("veri koruma: korunan desenler ya da kimlik tablosuna benzeyen satırlar var; "
                               "göndermek için onaylayın" if tablo else
                               "veri koruma: korunan desenler var; göndermek için onaylayın",
                               "data guard: protected patterns or identifier-table-like lines found; confirm to send"
                               if tablo else "data guard: protected patterns found; confirm to send"),
                        kod="veri_koruma_onay", satirlar=isaret, **ek)
    return bool(isaret) or gorunmez_onaylandi          # True: onay gerekti ve verildi


def _liste(deger, ad: str) -> list:
    if deger is None:
        return []
    if not isinstance(deger, list):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _(f"'{ad}' liste olmalı", f"'{ad}' must be a list"))
    return deger


# --- kararlar -------------------------------------------------------------------------------
def _birlestir(mevcut: list[dict], gelen: list, anahtar: str) -> list[dict]:
    gelen_idx = {}
    for g in _liste(gelen, anahtar):
        if not isinstance(g, dict) or g.get(anahtar) is None:
            raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _(f"her öğede '{anahtar}' olmalı", f"each item needs '{anahtar}'"))
        if str(g[anahtar]) in gelen_idx:     # aynı madde için iki karar (ör. ret ve kabul): sonuncusu kazanmaz
            raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _(f"'{g[anahtar]}' istekte birden çok kez var; her maddeye tek "
                                                          f"karar gönderin", f"'{g[anahtar]}' appears more than once "
                                                          f"in the request; send one decision per item"))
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
                        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _(f"'{alan}' metin olmalı", f"'{alan}' must be text"))
                    yeni[alan] = deger.strip() if isinstance(deger, str) else deger
        sonuc.append(yeni)
    if gelen_idx:
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _(f"bilinmeyen maddeler: {sorted(gelen_idx)}", f"unknown items: {sorted(gelen_idx)}"))
    return sonuc


def _kullanici_maddeleri(gelen: list) -> list[dict]:
    sonuc = []
    for g in _liste(gelen, "user_items"):
        if not isinstance(g, dict):
            raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("kendi maddeleriniz nesne olmalı", "your items must be objects"))
        m = {}
        for alan in KULLANICI_ALANLARI:
            if g.get(alan) is not None:
                if not isinstance(g[alan], str):
                    raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _(f"'{alan}' metin olmalı", f"'{alan}' must be text"))
                if g[alan].strip():
                    m[alan] = g[alan].strip()
        if not m.get("action"):
            raise HizmetHatasi(HataTuru.ISLENEMEZ, _("kendi maddenizde 'action' boş olamaz", "your item needs an 'action'"))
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
    run_dir = calisma_yolu(ad)
    cfg = calisma_cfg(cfg, run_dir)
    if not isinstance(govde, dict):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("geçersiz gövde", "invalid body"))
    if isler.calisiyor_mu(ad):
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor", "the work is running"))
    try:
        with calisma_kilidi(run_dir):
            d = drm.durum(run_dir)
            n = drm.karar_turu(run_dir, d) if d in drm.KARAR_DURUMLARI else None
            if not n:
                raise HizmetHatasi(HataTuru.CAKISMA, _("bu çalışmada karar bekleyen bir karar adımı yok", "this work has no open decision gate"))
            if govde.get("round") != n:
                raise HizmetHatasi(HataTuru.CAKISMA, _(f"sayfa eski: çalışma şu an tur {n}'de; sayfayı yenileyin",
                                       f"the page is stale: the work is now at round {n}; reload the page"),
                                kod="eski_tur", round=n)
            rd = run_dir / f"tur-{n:02d}"
            yol = rd / "decisions.yaml"
            if yol.is_symlink():
                raise HizmetHatasi(HataTuru.CAKISMA, _("karar dosyası geçersiz", "the decisions file is invalid"))
            ham = yol.read_bytes()
            # Sayfanın (ya da MCP formunun) gördüğü sürüm zorunlu: aynı turun iki sekmesinden eski olan, yenisinin
            # kaydını ezemez. Kilit iki yazmanın aynı anda olmasını engeller; formun eskidiğini bu özet söyler.
            beklenen = govde.get("beklenen_sha256")
            if not isinstance(beklenen, str):
                raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("sayfanın gördüğü sürüm eksik; sayfayı yenileyin",
                                       "the page's version is missing; reload the page"), kod="surum_eksik")
            if hashlib.sha256(ham).hexdigest() != beklenen:
                raise HizmetHatasi(HataTuru.CAKISMA, _("Kararlar siz bu sayfadayken başka bir yerde (ör. başka bir sekmede) değişti; "
                                       "kaydedilmedi. Seçimleriniz bu tarayıcıda saklı. Sayfayı yenileyip güncel "
                                       "kararları görün.",
                                       "The decisions changed elsewhere (e.g. in another tab) while you were on this "
                                       "page; not saved. Your choices are kept in this browser. Reload the page to "
                                       "see the current decisions."), kod="degisti")
            metin = ham.decode("utf-8")
            baslik = kararlar.baslik(metin)
            try:
                doc = kararlar.metinden(metin, yol)
            except kararlar.GateError:
                raise HizmetHatasi(HataTuru.CAKISMA, _("karar dosyası bozuk; komut satırından düzeltin",
                                       "the decisions file is broken; fix it from the command line")) from None
            doc["plan"] = _birlestir(doc.get("plan") or [], govde.get("plan"), "id")
            doc["ask"] = _birlestir(doc.get("ask") or [], govde.get("ask"), "ledger_id")
            if "user_items" in govde:
                doc["user_items"] = _kullanici_maddeleri(govde.get("user_items"))
            # Sağlayıcılara gidecek serbest metinler (notlar, yazar bilgisi, kendi maddeleri) de taranır.
            onay_gerekti = veri_korumasi(cfg, {"kararlar": kararlar.serbest_metin(doc)}, govde)
            yeni = kararlar.yaz_metni(baslik, doc)

            # Yazmadan önce belgenin tamamı doğrulanır (saf işlev; dosya yazılmaz).
            meta = rnd.load_run(run_dir)
            try:
                kararlar.dogrula(doc, rnd.load_json(rd / "editor.json"), tur=n,
                                 orch_items=rnd.load_json(rd / "round.json", {}).get("orchestrator_items") or [],
                                 ledger=rnd.load_json(run_dir / "ledger.json", []), auto=meta.get("gate") == "auto",
                                 bekleyen_olabilir=True)
            except kararlar.GateError as e:
                raise HizmetHatasi(HataTuru.ISLENEMEZ, str(e)) from e
            kararlar.atomik_yaz(rd, yeni)                    # atomik: okuyucu yarım dosya görmez
            if onay_gerekti:     # kullanıcı bu içeriğin gönderilmesini onayladı: devamda yeniden sorulmaz
                rnd.update_round_meta(rd, veri_onayi={"decisions_sha256": hashlib.sha256(yeni.encode("utf-8")).hexdigest()})
            # Kullanıcının bu kayıtta açıkça seçtiği plan maddeleri (kabul/ret ya da tekrar bağı) onaylı sayılır.
            secilen = [str(m.get("id")) for m in govde.get("plan") or []
                       if isinstance(m, dict) and (m.get("decision") in ("kabul", "ret") or m.get("duplicate_of"))]
            rnd.kararlar_yazildi(rd, secilen)
            # Günlük: kullanıcının açık seçimi ile karar bekleyen maddeler ayrı alanlarda. Editörün önerisi
            # (dosyada öylece duran plan) kullanıcı kararı gibi yazılmaz.
            bekleyen = rnd.onay_bekleyen_planlar(rd)
            secimler = {str(m.get("id")): (m.get("decision") or ("tekrar:" + str(m.get("duplicate_of"))
                                                                 if m.get("duplicate_of") else None))
                        for m in doc["plan"] if str(m.get("id")) not in bekleyen}
            with gunluk.kaynak("arayuz"):
                gunluk.ekle(run_dir, "kararlar_kaydedildi", tur=n,
                            plan=secimler or None,
                            karar_bekleyen=bekleyen or None,
                            sorular={str(m.get("ledger_id")): m.get("decision") for m in doc["ask"]} or None,
                            kendi_maddeler=len(doc.get("user_items") or []) or None,
                            decisions_sha256=hashlib.sha256(yeni.encode("utf-8")).hexdigest())
    except Kilitli:
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor", "the work is running")) from None
    sonuc = yaml.safe_load(yeni)
    ozet = hashlib.sha256(yeni.encode("utf-8")).hexdigest()
    sonuc.update(round=n, onay_bekleyen=rnd.onay_bekleyen_planlar(rd), sha256=ozet)
    return {"kararlar": sonuc, "sha256": ozet}


def _son_taslak_yolu(run_dir: pathlib.Path, meta: dict) -> pathlib.Path:
    """Son kabul bekleyen taslak; çalışma klasörünün içinde, sembolik bağ olmayan düz bir dosya olmalı."""
    rel = (meta.get("awaiting_final_acceptance") or {}).get("final_draft")
    if not isinstance(rel, str) or not rel:
        raise HizmetHatasi(HataTuru.CAKISMA, _("bu çalışma son kabul beklemiyor", "this work is not awaiting final acceptance"))
    yol = run_dir / rel
    try:
        icinde = yol.resolve().is_relative_to(run_dir.resolve())
    except OSError:
        icinde = False
    if not icinde or yol.is_symlink() or not yol.is_file():
        raise HizmetHatasi(HataTuru.CAKISMA, _("son taslak dosyası geçersiz", "the final draft file is invalid"))
    return yol


def son_taslak_kaydet(ad: str, govde: dict, isler) -> dict:
    """Son kabul ekranında düzenlenen taslağı yazar. Yalnızca son kabul beklenirken, çalışma kilidi altında ve
    sayfanın gördüğü sürüm diskteki sürümle aynıysa (beklenen_sha256). İlk düzenlemede panelin taslağı yanına
    `<ad>.panel<sonek>` olarak saklanır. Metin hiçbir sağlayıcıya gönderilmez."""
    from ..quotes import author_markers
    run_dir = calisma_yolu(ad)
    if not isinstance(govde, dict) or not isinstance(govde.get("metin"), str):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("metin bekleniyor", "text expected"))
    if not isinstance(govde.get("beklenen_sha256"), str):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("sayfanın gördüğü sürüm eksik; sayfayı yenileyin",
                               "the page's version is missing; reload the page"))
    metin = govde["metin"].replace("\r\n", "\n")
    if not metin.strip():
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("son taslak boş olamaz", "the final draft cannot be empty"))
    if isler.calisiyor_mu(ad):
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor", "the work is running"))
    try:
        with calisma_kilidi(run_dir):
            if drm.durum(run_dir) != "son_kabul":
                raise HizmetHatasi(HataTuru.CAKISMA, _("bu çalışma son kabul beklemiyor; sayfayı yenileyin",
                                       "this work is not awaiting final acceptance; reload the page"))
            meta = rnd.load_run(run_dir)
            yol = _son_taslak_yolu(run_dir, meta)
            ham = yol.read_bytes()
            onceki = hashlib.sha256(ham).hexdigest()
            if onceki != govde["beklenen_sha256"]:
                raise HizmetHatasi(HataTuru.CAKISMA, _("son taslak siz düzenlerken başka bir yerde değişti; kaydedilmedi. "
                                       "Yazdığınız metin bu tarayıcıda duruyor: sayfayı yenileyince güncel taslakla "
                                       "birlikte gösterilir, hangisiyle süreceğinizi siz seçersiniz.",
                                       "the final draft changed elsewhere while you were editing; not saved. "
                                       "Your text is kept in this browser: reload the page to see it next to the "
                                       "current draft and choose which one to continue with."), kod="degisti")
            yeni = metin.encode("utf-8")
            yeni_sha = hashlib.sha256(yeni).hexdigest()
            if yeni_sha != onceki:
                yedek = yol.with_name(f"{yol.stem}.panel{yol.suffix}")
                if not yedek.exists():
                    shutil.copyfile(yol, yedek)            # panelin ürettiği hâl bir kez saklanır
                fs.atomik_yaz(yol, yeni)                    # atomik: okuyucu yarım dosya görmez
                from ..jsonx import write_json
                from ..loop import write_final_review
                # Son kabul raporu yeni metne göre yeniden yazılır; kabulde "rapordan sonra değişti" denmesin.
                meta["awaiting_final_acceptance"]["sha256"] = yeni_sha
                write_json(run_dir / "run.json", meta)
                write_final_review(run_dir, yol, meta["awaiting_final_acceptance"].get("reason") or "")
                with gunluk.kaynak("arayuz"):
                    gunluk.ekle(run_dir, "son_taslak_duzenlendi", taslak=yol.relative_to(run_dir).as_posix(),
                                onceki_sha256=onceki, sha256=yeni_sha)
    except Kilitli:
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor", "the work is running")) from None
    return {"sha256": yeni_sha, "degisti": yeni_sha != onceki, "yazar_isaretleri": len(author_markers(metin))}


# --- işler -----------------------------------------------------------------------------------


@contextlib.contextmanager
def calisma_baglami(run_dir: pathlib.Path, cfg: dict, *, sabitle: bool = True, asim_onayli: bool = False):
    """Bir işin ortamı; çağıran çalışma kilidini tutar. Komut satırı ve arka plan işleri (web, MCP) aynı yolu
    kullanır: başlamış çalışmanın ayarları sabitlenir (sonraki genel değişiklikler onu etkilemez), etkin ayarlar
    kilit altında okunur, model çağrıları kullanım kaydına yazılır. (etkin_cfg, kullanim_baglami) verir;
    ayar dosyası bozuksa config.CalismaAyariBozuk."""
    from .. import kullanim
    from ..config import calisma_ayarlarini_sabitle, work_config
    if sabitle and (run_dir / "run.json").is_file():
        calisma_ayarlarini_sabitle(cfg, run_dir)
    etkin = work_config(cfg, run_dir)
    with kullanim.calisma(run_dir, etkin, asim_onayli=asim_onayli) as baglam:
        yield etkin, baglam


def ilk_turu_baslat(run_dir: pathlib.Path, taslak: pathlib.Path, brief: pathlib.Path, olcut: str, cfg: dict, out, *,
                    max_rounds: int | None = None, gate: str | None = None) -> int:
    """Çalışmayı başlatır (girdiler kopyalanır, ayarlar sabitlenir) ve ilk turu çalıştırır. Komut satırı, web ve
    MCP aynı işlevi kullanır; ilk turda da asgari hakem sayısı aranır (loop.ilk_tur). Çağıran kilidi tutar."""
    from ..loop import ilk_tur
    run = rnd.create_run(taslak, brief, olcut, cfg, max_rounds=max_rounds or cfg["max_rounds"],
                         gate=gate or cfg["gate"], run_dir=run_dir)
    return ilk_tur(run, cfg, out=out)


def _arayuz_cikisi(run_dir: pathlib.Path, fonksiyon, cfg: dict):
    """Arka plan işinin sarmalayıcısı. fonksiyon(out, etkin_cfg): etkin ayarlar iş kilidi altında okunur
    (calisma_baglami). Çıktıdan komut satırı yönergeleri (cikti.Yonerge) ayıklanır; arayüzde karşılıkları
    düğmelerdir. İş bitince durumun arayüzdeki karşılığı eklenir."""
    from ..cikti import yonerge_mi

    def calistir(out):
        def suz(*parcalar):
            if any(yonerge_mi(p) for p in parcalar):
                return
            out(" ".join(str(p) for p in parcalar))
        with gunluk.kaynak("arayuz"), calisma_baglami(run_dir, cfg) as (etkin, _baglam):
            kod = fonksiyon(suz, etkin)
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

    def f(out, cfg):
        engel = on_kosul()
        if engel:
            out(engel)
            return 3
        return fonksiyon(out, cfg)
    return f


def _is_baslat(run_dir, tur, fonksiyon, isler, cfg: dict) -> dict:
    """fonksiyon(out, etkin_cfg) arka planda, iş kilidi altında çalışır. cfg: genel yapılandırma (çalışmanın kendi
    ayarları işin içinde, kilit altında birleştirilir)."""
    try:
        return {"is": isler.baslat(run_dir, tur, _arayuz_cikisi(run_dir, fonksiyon, cfg)).sozluk()}
    except Kilitli:
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an başka bir iste", "the work is busy with another job")) from None


def _karar_dosyasi_ozeti(run_dir: pathlib.Path) -> str | None:
    yol = karar_dosyasi(run_dir)
    return hashlib.sha256(yol.read_bytes()).hexdigest() if yol is not None else None


def _kararlar_ozeti(run_dir: pathlib.Path) -> str | None:
    """Açık karar adımının decisions.yaml özeti (karar adımı yoksa None)."""
    d = drm.durum(run_dir)
    n = drm.karar_turu(run_dir, d) if d in drm.KARAR_DURUMLARI else None
    yol = run_dir / f"tur-{n:02d}" / "decisions.yaml" if n else None
    if yol is None or yol.is_symlink() or not yol.is_file():
        return None
    return hashlib.sha256(yol.read_bytes()).hexdigest()


def _son_taslak_ozeti(run_dir: pathlib.Path) -> str | None:
    try:
        return hashlib.sha256(_son_taslak_yolu(run_dir, rnd.load_run(run_dir)).read_bytes()).hexdigest()
    except (HizmetHatasi, OSError, ValueError):
        return None


_DEGISTI = ("Sayfadaki bilgi eski: çalışma siz bu sayfadayken başka bir yerde değişti; işlem yapılmadı. Sayfayı "
            "yenileyin.", "The page is out of date: the work changed elsewhere while you were on this page; nothing "
            "was done. Reload the page.")


def _kosullari_birlestir(*kosullar):
    kosullar = [k for k in kosullar if k is not None]
    if not kosullar:
        return None

    def birlesik():
        for k in kosullar:
            engel = k()
            if engel:
                return engel
        return None
    return birlesik


# --- işlem izi -------------------------------------------------------------------------------
# Kullanıcıya gösterilen işlem ile çalıştırılan işlem aynı kalsın: onaya sunulan değerler birlikte tutulur ve onay
# geldikten sonra (iş kilidi altında) güncel değerlerle karşılaştırılır. Biri farklıysa işlem yapılmaz.
IZ_ALANLARI = {
    "durum": ("aşama", "stage"),
    "tur": ("tur", "round"),
    "kararlar_sha256": ("kararlar", "decisions"),
    "son_taslak_sha256": ("son taslak", "final draft"),
    "alicilar": ("metnin gideceği roller", "recipients"),
    "gate": ("karar adımı modu", "gate mode"),
    "max_rounds": ("tur sınırı", "round limit"),
}


def islem_izi(run_dir: pathlib.Path, genel_cfg: dict) -> dict:
    """Bir işlemin anlamını belirleyen değerler: aşama, tur, ilgili içeriklerin özetleri, alıcılar ve karar modu."""
    meta = rnd.load_run(run_dir) if (run_dir / "run.json").is_file() else {}
    cfg = calisma_cfg(genel_cfg, run_dir)
    return {"durum": drm.durum(run_dir), "tur": drm.son_tur(run_dir), "kararlar_sha256": _kararlar_ozeti(run_dir),
            "son_taslak_sha256": _son_taslak_ozeti(run_dir), "alicilar": alici_izi(saglayicilar(cfg, meta)),
            "gate": meta.get("gate"), "max_rounds": meta.get("max_rounds")}


def iz_farki(beklenen: dict, simdiki: dict) -> list[str]:
    """Beklenen izde bulunup şimdi farklı olan alanlar (beklenende olmayan alan karşılaştırılmaz)."""
    return [k for k in IZ_ALANLARI if k in beklenen and beklenen[k] != simdiki.get(k)]


def iz_mesaji(fark: list[str]) -> str:
    adlar = ", ".join(_(*IZ_ALANLARI[k]) for k in fark)
    return _(f"Onaydan sonra değişti: {adlar}. İşlem yapılmadı; güncel durumu görüp yeniden onaylayın.",
             f"Changed after confirmation: {adlar}. Nothing was done; review the current state and confirm again.")


def _iz_kosulu(run_dir: pathlib.Path, genel_cfg: dict, beklenen):
    """Sayfanın (ya da onay penceresinin) gördüğü iz: hemen ve iş kilidi altında yeniden karşılaştırılır."""
    if beklenen is None:
        return None
    if not isinstance(beklenen, dict):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("geçersiz işlem izi", "invalid operation fingerprint"))
    fark = iz_farki(beklenen, islem_izi(run_dir, genel_cfg))
    if fark:
        raise HizmetHatasi(HataTuru.CAKISMA, iz_mesaji(fark), kod="degisti", degisen=fark)

    def kosul():
        fark = iz_farki(beklenen, islem_izi(run_dir, genel_cfg))
        return iz_mesaji(fark) if fark else None
    return kosul


def karar_dosyasi(run_dir: pathlib.Path) -> pathlib.Path | None:
    """Devam edince uygulanacak karar dosyası (karar adımı, karar bekleme, yazar bilgisi, kısaltma kararı,
    yarıda kalan uygulama)."""
    d = drm.durum(run_dir)
    n = drm.karar_turu(run_dir, d) if d in drm.KARAR_DURUMLARI else None
    if d == "kisaltma":
        from ..asama import Asama, oku
        a, bilgi = oku(rnd.load_run(run_dir))
        n = (bilgi or {}).get("round") if a == Asama.KISALTMA else None
    if d == "yarim":                      # kararlar uygulanırken kesildiyse devam edince aynı dosya yeniden okunur
        n = drm.etkin_tur(run_dir)
    yol = run_dir / f"tur-{n:02d}" / "decisions.yaml" if n else None
    return yol if yol is not None and yol.is_file() and not yol.is_symlink() else None


def karar_veri_korumasi(run_dir: pathlib.Path, cfg: dict, govde: dict) -> str | None:
    """Devam etmeden önce karar dosyasındaki serbest metinler (eylem, not, yazar bilgisi, kendi maddeleri) taranır:
    dosya terminalde ya da başka bir yerde düzenlenmiş olabilir. Bu içerik daha önce onaylandıysa (aynı özet)
    yeniden sorulmaz. Taranan içeriğin özetini döndürür (iş kilidi altında yeniden karşılaştırılır)."""
    yol = karar_dosyasi(run_dir)
    if yol is None:
        return None
    ham = yol.read_bytes()
    ozet = hashlib.sha256(ham).hexdigest()
    onayli = (rnd.load_json(yol.parent / "round.json", {}) or {}).get("veri_onayi") or {}
    if onayli.get("decisions_sha256") == ozet:
        return ozet
    try:
        doc = kararlar.metinden(ham.decode("utf-8"), yol)
    except (kararlar.GateError, UnicodeDecodeError):
        return ozet                       # bozuk dosya: continue kendi iletisiyle durur, hiçbir şey gönderilmez
    if veri_korumasi(cfg, {"kararlar": kararlar.serbest_metin(doc)}, govde, kararlar_sha256=ozet):
        rnd.update_round_meta(yol.parent, veri_onayi={"decisions_sha256": ozet})
    return ozet


def devam(ad: str, govde: dict, cfg: dict, isler, on_kosul=None) -> dict:
    """govde: retry_reviewers, verify_round, brief_round, partial_reviewers (True/False); sayfanın gördüğü sürümler
    (beklenen_kararlar_sha256: karar adımındaki kararlar, beklenen_sha256: son taslak) ve onay (veri koruma).
    Sürümler iş kilidi alındıktan sonra yeniden karşılaştırılır. Doğrulama turu son taslağı hakemlere ve editöre
    gönderir: taslak son kabul ekranında düzenlenmiş olabileceği için gönderilmeden önce yeniden taranır."""
    from ..loop import continue_run
    govde = govde if isinstance(govde, dict) else {}
    run_dir = calisma_yolu(ad)
    if not (run_dir / "run.json").exists():
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma henüz başlatılmadı", "the work has not started"))
    genel, cfg = cfg, calisma_cfg(cfg, run_dir)       # ön denetimler için; iş kendi kopyasını kilit altında okur
    secenek = {k: govde.get(k) is True for k in ("retry_reviewers", "verify_round", "brief_round",
                                                 "partial_reviewers")}
    from ..config import rol_hatalari
    if rol_hatalari(cfg):
        raise HizmetHatasi(HataTuru.ISLENEMEZ, "; ".join(rol_hatalari(cfg)), kod="ayar_hatasi")
    kosullar = [on_kosul, _iz_kosulu(run_dir, genel, govde.get("beklenen_iz"))]
    # Karar dosyasındaki serbest metin de gönderilmeden önce taranır (dosya terminalde düzenlenmiş olabilir);
    # iş kilidi altında taranan içerikle aynı olmalı.
    taranan_k = karar_veri_korumasi(run_dir, cfg, govde)
    if taranan_k is not None:
        kosullar.append(lambda: None if _karar_dosyasi_ozeti(run_dir) == taranan_k else _(
            "Kararlar tarandıktan sonra değişti; devam edilmedi. Tekrar deneyin.",
            "The decisions changed after they were scanned; not continued. Try again."))
    beklenen_k = govde.get("beklenen_kararlar_sha256")
    if isinstance(beklenen_k, str):
        if _kararlar_ozeti(run_dir) != beklenen_k:
            raise HizmetHatasi(HataTuru.CAKISMA, _(*_DEGISTI), kod="degisti")
        kosullar.append(lambda: None if _kararlar_ozeti(run_dir) == beklenen_k else _(*_DEGISTI))
    if secenek["verify_round"]:
        if drm.durum(run_dir) != "son_kabul":
            raise HizmetHatasi(HataTuru.CAKISMA, _("bu çalışma son kabul beklemiyor; sayfayı yenileyin",
                                   "this work is not awaiting final acceptance; reload the page"))
        yol = _son_taslak_yolu(run_dir, rnd.load_run(run_dir))
        ham = yol.read_bytes()
        taranan = hashlib.sha256(ham).hexdigest()
        beklenen_t = govde.get("beklenen_sha256")
        if isinstance(beklenen_t, str) and beklenen_t != taranan:
            raise HizmetHatasi(HataTuru.CAKISMA, _(*_DEGISTI), kod="degisti")
        veri_korumasi(cfg, {_("son taslak", "final draft"): ham.decode("utf-8")}, govde)
        kosullar.append(lambda: None if _son_taslak_ozeti(run_dir) == taranan else
                        _("Son taslak tarandıktan sonra değişti; doğrulama turu açılmadı. Tekrar deneyin.",
                          "The final draft changed after it was scanned; the verification round did not start. "
                          "Try again."))
    return _is_baslat(run_dir, "devam",
                      _on_kosullu(lambda out, c: continue_run(run_dir, c, out=out, **secenek),
                                  _kosullari_birlestir(*kosullar)), isler, genel)


NIYETLER = ("son_kabul", "acik_maddelerle")


def _niyet_kosulu(run_dir: pathlib.Path, niyet):
    """"Son taslağı kabul et" ile "açık maddelerle bitir" ayrı niyetlerdir: biri ötekinin aşamasında uygulanmaz
    (ör. karar ekranında kalmış bir sekmenin bitirme isteği, çalışma son kabule ulaştıysa son taslağı kabul etmez)."""
    if niyet is None:
        return None
    if niyet not in NIYETLER:
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("geçersiz bitirme isteği", "invalid finish request"))

    def kosul():
        son_kabul = drm.durum(run_dir) == "son_kabul"
        if (niyet == "son_kabul") != son_kabul:
            return _("Çalışmanın aşaması siz bu sayfadayken değişti; bitirilmedi. Sayfayı yenileyip güncel durumu görün.",
                     "The work's stage changed while you were on this page; it was not finished. Reload the page to "
                     "see the current state.")
        return None
    engel = kosul()
    if engel:
        raise HizmetHatasi(HataTuru.CAKISMA, engel, kod="degisti", degisen=["durum"])
    return kosul


def bitir(ad: str, cfg: dict, isler, on_kosul=None, govde: dict | None = None) -> dict:
    """Son kabul ya da açık maddelerle bitirme. govde.niyet: "son_kabul" | "acik_maddelerle" (iki ayrı niyet);
    govde.beklenen_iz: sayfanın gördüğü işlem izi; govde.beklenen_sha256: sayfanın gördüğü son taslak. Hepsi iş
    kilidi alındıktan sonra yeniden karşılaştırılır (başka bir sekmede değişen durum görülmeden işlem yapılmaz)."""
    from ..loop import finish_run
    run_dir = calisma_yolu(ad)
    if not (run_dir / "run.json").exists():
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma henüz başlatılmadı", "the work has not started"))
    govde = govde if isinstance(govde, dict) else {}
    # Niyet ve (son kabulde) sayfanın gördüğü son taslak zorunlu: boş gövdeli eski bir istek, kullanıcının görmediği
    # bir taslağı son metin olarak kabul edemez.
    niyet = govde.get("niyet")
    if niyet is None:
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("bitirme isteğinde niyet eksik (son_kabul ya da acik_maddelerle); "
                                                      "sayfayı yenileyin",
                                                      "the finish request has no intent (son_kabul or "
                                                      "acik_maddelerle); reload the page"), kod="niyet_eksik")
    iz_ = govde.get("beklenen_iz")
    if niyet == "son_kabul" and not isinstance(govde.get("beklenen_sha256"), str) \
            and not (isinstance(iz_, dict) and isinstance(iz_.get("son_taslak_sha256"), str)):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("son kabulde sayfanın gördüğü son taslak sürümü eksik; sayfayı "
                                                      "yenileyin", "final acceptance needs the version of the final "
                                                      "draft the page showed; reload the page"), kod="surum_eksik")
    kosullar = [on_kosul, _niyet_kosulu(run_dir, niyet), _iz_kosulu(run_dir, cfg, iz_)]
    beklenen = govde.get("beklenen_sha256")
    if isinstance(beklenen, str):
        if _son_taslak_ozeti(run_dir) != beklenen:
            raise HizmetHatasi(HataTuru.CAKISMA, _(*_DEGISTI), kod="degisti")
        kosullar.append(lambda: None if _son_taslak_ozeti(run_dir) == beklenen else _(*_DEGISTI))
    return _is_baslat(run_dir, "bitir", _on_kosullu(lambda out, c: finish_run(run_dir, c, out=out),
                                                     _kosullari_birlestir(*kosullar)), isler, cfg)


def _olcut_metni(olcut: str | None) -> str:
    from ..config import find_rubric
    yol = find_rubric(olcut) if olcut else None
    try:
        return yol.read_text(encoding="utf-8") if yol is not None else ""
    except (OSError, UnicodeDecodeError):
        return ""


def _ozet(run_dir: pathlib.Path, olcut: str | None = None) -> tuple[pathlib.Path, str, str, str]:
    """(taslak, metin, görev tanımı, imza). İmza gönderilecek bütün içeriğe bağlıdır: metin, görev tanımı ve (verilirse)
    ölçüt. Onay bu imzaya bağlanır; onaydan sonra biri değişirse gönderilmez."""
    taslaklar = sorted(p for p in run_dir.glob("metin.*") if p.is_file() and not p.is_symlink())
    brief = run_dir / "brief.md"
    if len(taslaklar) != 1 or not brief.is_file() or brief.is_symlink():
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma klasöründe tek bir metin.* ve brief.md olmalı",
                               "the work folder needs exactly one metin.* and a brief.md"))
    metin, b = taslaklar[0].read_text(encoding="utf-8"), brief.read_text(encoding="utf-8")
    imza = hashlib.sha256((metin + "\0" + b + "\0" + _olcut_metni(olcut)).encode("utf-8")).hexdigest()
    return taslaklar[0], metin, b, imza


def _ilk_tur(run_dir: pathlib.Path, olcut: str, imza: str, cfg: dict, out) -> int:
    taslak, _m, _b, simdiki = _ozet(run_dir, olcut)  # kilit altında: taranan ve onaylanan içerik değişmiş olmamalı
    if simdiki != imza:
        out(_("Metin, görev tanımı ya da ölçüt onaydan sonra değişti; başlatılmadı. Tekrar deneyin.",
              "The text, brief or rubric changed after confirmation; not started. Try again."))
        return 3
    return ilk_turu_baslat(run_dir, taslak, run_dir / "brief.md", olcut, cfg, out)


def _yerel_adres(host: str) -> bool:
    """Ana makine bu bilgisayar mı (127.0.0.0/8, ::1, localhost)? host "ad:port" ya da "[::1]:port" olabilir."""
    import ipaddress
    ad = host.strip()
    if ad.startswith("["):
        ad = ad[1:].split("]", 1)[0]
    elif ad.count(":") == 1:
        ad = ad.split(":", 1)[0]
    if ad.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(ad).is_loopback
    except ValueError:
        return False


def saglayicilar(cfg: dict, meta: dict | None = None) -> list[dict]:
    """Metni alacak roller ve verinin gideceği yer. Son sınav hakemi çalışmada açılmışsa (config kapalı olsa da)
    listededir."""
    from ..adapters import ADAPTERS
    from ..holdout import is_enabled
    roller = [(r, _(f"{r.get('id') or r.get('adapter')} hakemi", f"reviewer {r.get('id') or r.get('adapter')}"),
               f"reviewer:{r.get('id') or r.get('adapter')}")
              for r in cfg.get("reviewers") or [] if isinstance(r, dict) and r.get("enabled", True)]
    roller += [(cfg.get("editor"), _("editör", "editor"), "editor"),
               (cfg.get("reviser"), _("düzeltici", "reviser"), "reviser")]
    h = cfg.get("holdout")
    if isinstance(h, dict) and is_enabled(meta or {}, cfg):
        roller.append((h, _("bağımsız hakem", "holdout reviewer"), "holdout"))
    satirlar = []
    for r, rol, kod in roller:
        if not isinstance(r, dict) or r.get("adapter") not in ADAPTERS:
            continue
        sinif = ADAPTERS[r["adapter"]]
        uc = sinif.configured_endpoint(cfg)
        not_ = _(sinif.info.data_note, sinif.info.data_note_en or sinif.info.data_note)
        if uc and uc.get("host") and not _yerel_adres(uc["host"]):     # yerel Ollama: metin bilgisayardan çıkmaz
            not_ = _(f"Metin {uc['host']} adresine gönderilir.", f"Text is sent to {uc['host']}.")
        ek = ek_env(cfg, r["adapter"])
        anahtar = sinif.info.anahtarlar(ek)[0]                         # abonelik yerine anahtarla ücretlendirme
        satirlar.append({"rol": rol or r.get("id") or "", "adapter": r["adapter"], "model": r.get("model"),
                         "veri": f"{not_} {sinif.info.anahtar_notu(ek)}" if anahtar else not_, "kod": kod,
                         **({"anahtar": anahtar} if anahtar else {})})
    return satirlar


def alici_izi(alicilar: list[dict]) -> str:
    """Onaya sunulan alıcı listesinin kısa izi: onay bu listeye bağlıdır."""
    import hashlib
    import json
    # Yalnız dilden bağımsız alanlar: aynı liste Türkçe ya da İngilizce gösterilse de iz aynı kalır.
    sade = [{**{k: a.get(k) for k in ("kod", "adapter", "model")},
             **({"anahtar": a["anahtar"]} if a.get("anahtar") else {})} for a in alicilar]
    return hashlib.sha256(json.dumps(sade, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def gonderim_izi(cfg: dict) -> str:
    """İlk gönderim onayının izi: alıcılar, karar modu ve tur sınırı. Onay sorusu açıkken biri değişirse (ör. başka
    bir sekmede karar modu elleden otomatiğe çevrildi) eski onay geçmez, güncel değerlerle yeniden sorulur."""
    import json
    veri = {"alicilar": alici_izi(saglayicilar(cfg)), "gate": cfg.get("gate"), "max_rounds": cfg.get("max_rounds")}
    return hashlib.sha256(json.dumps(veri, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def gonderim_kosullari(cfg: dict) -> str:
    """Onay sorusunda alıcıların altında gösterilen karar modu ve tur sınırı."""
    gate, tur = cfg.get("gate"), cfg.get("max_rounds")
    mod = _("otomatik (panel kendisi karar verip turlara devam eder)", "automatic (the panel decides and keeps going)") \
        if gate == "auto" else _("elle (her turdan sonra siz karar verirsiniz)", "manual (you decide after each round)")
    kosul = _(f"Karar adımı: {mod}. Tur sınırı: en çok {tur} tur.", f"Decision gate: {mod}. Round limit: at most {tur}.")
    return kosul + "\n" + cagri_tahmini(cfg)


def cagri_tahmini(cfg: dict) -> str:
    """Başlamadan önce gösterilen çağrı ve süre tahmini (tahmin.py); model çağırmaz."""
    from .. import tahmin, uygulama
    try:
        return tahmin.metin(cfg, uygulama.calismalar_klasoru())
    except Exception:          # tahmin yalnızca bilgidir: okunamayan bir eski kayıt başlatmayı engellemez
        return tahmin.metin(cfg, None)


def doldurulmamis_brief_notu(brief: str) -> str | None:
    """Görev tanımı paketteki şablonun aynısıysa (boşluk farkı sayılmaz) kullanıcıya gösterilecek uyarı; engellemez."""
    if brief.split() != brief_sablonu()["brief"].split():
        return None
    return _("UYARI: görev tanımı doldurulmamış; şablondaki açıklamalar olduğu gibi gönderilecek. Hakemler metnin "
             "amacını ve okurunu bilmeden değerlendirir.",
             "WARNING: the brief is not filled in; the template's instructions will be sent as they are. The reviewers "
             "will not know the purpose or the reader of the text.")


def gonderim_onayi(cfg: dict, govde: dict, brief: str = "") -> None:
    """İlk gönderimden önce açık onay: metin, brief ve ölçüt hangi sağlayıcılara gidecek, kullanıcı görüp onaylar.
    Onay isteğin kendisinde taşınır: web arayüzü onaya sunulan listenin izini (`alici_izi`) gönderir; liste o
    arada değiştiyse (hakem eklendi, silindi, rol değişti) güncel listeyle yeniden sorulur. İç çağrılar ve MCP
    (kendi imza denetimiyle) `true` gönderir. Onay yoksa alıcı listesiyle 422 döner."""
    verilen = (govde or {}).get("gonderim_onayi")
    if verilen is True:
        return
    alicilar = saglayicilar(cfg)
    iz = gonderim_izi(cfg)
    if isinstance(verilen, str) and verilen == iz:
        return
    kosul = gonderim_kosullari(cfg)
    mesaj = _(f"{kosul}\nMetin, görev tanımı ve ölçüt şu rollere gönderilecek:",
              f"{kosul}\nThe text, brief and rubric will be sent to these roles:")
    if isinstance(verilen, str):
        mesaj = _(f"Onayladığınız gönderimden sonra roller, karar modu ya da tur sınırı değişti.\n{kosul}\nMetin, "
                  "görev tanımı ve ölçüt artık şu rollere gönderilecek:",
                  f"The roles, the gate mode or the round limit changed after you confirmed.\n{kosul}\nThe text, "
                  "brief and rubric will now be sent to these roles:")
    if not_ := doldurulmamis_brief_notu(brief):
        mesaj = f"{not_}\n{mesaj}"
    raise HizmetHatasi(HataTuru.ISLENEMEZ, mesaj, kod="gonderim_onayi", alicilar=alicilar, alicilar_izi=iz,
                       gate=cfg.get("gate"), max_rounds=cfg.get("max_rounds"))


def baslat(ad: str, govde: dict, cfg: dict, isler) -> dict:
    run_dir = calisma_yolu(ad)
    if (run_dir / "run.json").exists():
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma zaten başlatılmış", "the work has already started"))
    if isler.calisiyor_mu(ad):
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma şu an çalışıyor", "the work is running"), kod="calisiyor")
    genel, cfg = cfg, calisma_cfg(cfg, run_dir)       # ayarlar ilk çağrıdan önce, kilit altında sabitlenir (create_run)
    olcut = (govde or {}).get("olcut")
    if olcut not in rubric_names():
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("geçersiz ölçüt", "invalid rubric"))
    if not has_roles(cfg):
        raise HizmetHatasi(HataTuru.CAKISMA, _("roller tanımlı değil: önce theaipanel setup", "no roles defined: run theaipanel setup"))
    from ..config import rol_hatalari
    if rol_hatalari(cfg):
        raise HizmetHatasi(HataTuru.ISLENEMEZ, "; ".join(rol_hatalari(cfg)), kod="ayar_hatasi")
    govde = govde if isinstance(govde, dict) else {}
    _t, metin, brief, imza = _ozet(run_dir, olcut)
    if not metin.strip():
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _(f"metin boş: {_t.name}. Metninizi çalışma klasöründeki bu dosyaya yazıp "
                                                 f"yeniden deneyin; hiçbir şey gönderilmedi.",
                                                 f"the text is empty: {_t.name}. Write your text in this file in the work "
                                                 f"folder and try again; nothing was sent."))
    beklenen = govde.get("imza")
    if beklenen is not None and beklenen != imza:     # onay, gösterilen içeriğe bağlı (web ve MCP)
        raise HizmetHatasi(HataTuru.CAKISMA, _("metin, görev tanımı ya da ölçüt onaydan sonra değişti; başlatılmadı. "
                                               "Onaylar geçersiz; yeniden başlatın.",
                                               "the text, brief or rubric changed after it was confirmed; not started. "
                                               "The confirmations are void; start again."), kod="degisti")
    # Web'de onaylar (veri koruma, alıcılar) bir imzaya bağlı gelmeli: imzasız onay bu içerik için verilmiş sayılmaz.
    if beklenen is None and isinstance(govde.get("gonderim_onayi"), str):
        govde = {k: v for k, v in govde.items() if k not in ("onay", "gonderim_onayi")}
    veri_korumasi(cfg, {"metin": metin, "brief": brief, **user_rubric_text(olcut)}, govde, imza=imza)
    try:
        gonderim_onayi(cfg, govde, brief)
    except HizmetHatasi as e:
        e.ek["imza"] = imza
        raise
    on_kosul = None
    iz = govde.get("gonderim_onayi")
    if isinstance(iz, str):
        def on_kosul():   # iş kilidi altında: onaydan sonra roller, karar modu ya da tur sınırı değiştiyse gönderilmez
            try:
                guncel = gonderim_izi(calisma_cfg(genel, run_dir))
            except ValueError as e:
                return str(e)
            if guncel != iz:
                return _("Onayladığınız gönderimden sonra roller, karar modu ya da tur sınırı değişti; metin "
                         "gönderilmedi. Yeniden başlatın.",
                         "The roles, the gate mode or the round limit changed after you confirmed; the text was "
                         "not sent. Start again.")
            return None
    return _is_baslat(run_dir, "review",
                      _on_kosullu(lambda out, c: _ilk_tur(run_dir, olcut, imza, c, out), on_kosul), isler, genel)


def word_metni(govde: dict) -> dict:
    """Yüklenen Word belgesini (.docx, base64) Markdown'a çevirir. Dosya diske yazılmaz, hiçbir yere gönderilmez;
    çevrilen metin forma konur ve öteki metinler gibi veri korumasından geçer."""
    import base64
    import binascii
    from .. import word
    veri = (govde or {}).get("veri") if isinstance(govde, dict) else None
    if not isinstance(veri, str) or not veri:
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("Word belgesi gönderilmedi", "no Word document was sent"))
    try:
        sonuc = word.docx_metni(base64.b64decode(veri, validate=True))
    except (binascii.Error, ValueError) as e:
        mesaj = str(e) if isinstance(e, word.DocxHatasi) else _("Word belgesi okunamadı.", "The Word document could not be read.")
        raise HizmetHatasi(HataTuru.ISLENEMEZ, mesaj, kod="word") from None
    if not sonuc.metin.strip():
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("Word belgesinde okunabilir metin bulunamadı.",
                                               "No readable text was found in the Word document."), kod="word")
    return {"metin": sonuc.metin, "atlanan_resim": sonuc.atlanan_resim}


def word_kaynagi(run_dir: pathlib.Path) -> tuple[str, str]:
    """Word'e yazılacak metin ve dosya adı: bitmiş çalışmada son metin, değilse en güncel taslak."""
    meta = rnd.load_json(run_dir / "run.json", {}) or {}
    adaylar = []
    son = meta.get("final_text")
    if isinstance(son, str) and "/" not in son:
        adaylar.append((run_dir / son, "son-metin"))
    sonek = str(meta.get("draft_suffix", ".md"))
    turlar = sorted(run_dir.glob("tur-*/draft" + sonek))
    if turlar:
        adaylar.append((turlar[-1], "taslak"))
    adaylar += [(p, "metin") for p in sorted(run_dir.glob("metin.*")) if p.suffix.lower() in UZANTILAR.values()]
    for yol, ad in adaylar:
        if yol.is_file() and not yol.is_symlink():
            if yol.suffix.lower() == ".tex":
                raise HizmetHatasi(HataTuru.ISLENEMEZ, _("LaTeX metni Word belgesine çevrilmez; .tex dosyasını kendi "
                                                       "araçlarınızla derleyin.",
                                                       "LaTeX text is not converted to Word; compile the .tex file "
                                                       "with your own tools."), kod="word")
            return yol.read_text(encoding="utf-8"), f"{run_dir.name}-{ad}.docx"
    raise HizmetHatasi(HataTuru.BULUNAMADI, _("bu çalışmada Word'e çevrilecek metin yok", "this work has no text to convert"))


def word_belgesi(ad: str) -> dict:
    """Çalışmanın son metni (ya da güncel taslağı) Word belgesi olarak; tarayıcı indirir."""
    import base64
    from .. import word
    metin, dosya = word_kaynagi(calisma_yolu(ad))
    return {"ad": dosya, "veri": base64.b64encode(word.docx_baytlari(metin)).decode("ascii")}


def yeni_calisma(govde: dict, cfg: dict, isler) -> tuple[int, dict]:
    if not isinstance(govde, dict):
        raise HizmetHatasi(HataTuru.GECERSIZ_ISTEK, _("geçersiz gövde", "invalid body"))
    ad, metin, brief = govde.get("ad"), govde.get("metin"), govde.get("brief")
    if not isinstance(ad, str) or not ad.strip() or not isinstance(metin, str) or not metin.strip() \
            or not isinstance(brief, str):
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("ad, metin ve görev tanımı gerekli", "name, text and brief are required"))
    uzanti_adi = govde.get("uzanti") or "md"
    uzanti = UZANTILAR.get(uzanti_adi) if isinstance(uzanti_adi, str) else None
    if uzanti is None:
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("uzantı md, txt ya da tex olmalı", "extension must be md, txt or tex"))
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
            raise HizmetHatasi(HataTuru.ISLENEMEZ, _("geçersiz ölçüt", "invalid rubric"))
        if not has_roles(cfg):
            raise HizmetHatasi(HataTuru.CAKISMA, _("roller tanımlı değil: önce theaipanel setup",
                                   "no roles defined: run theaipanel setup"))
    # Onaylar (veri koruma, gönderim) bu içeriğin imzasına bağlıdır: metin, görev tanımı ve ölçüt bir kez okunur.
    # Soru açıkken ölçüt dosyası değişirse eski onay geçmez (409), yeni içerik yeniden taranıp sorulur.
    olcut_metni = _olcut_metni(olcut) if baslat_mi else ""
    imza = hashlib.sha256((metin + "\0" + brief + "\0" + olcut_metni).encode("utf-8")).hexdigest()
    beklenen = govde.get("imza")
    if beklenen is not None and beklenen != imza:
        raise HizmetHatasi(HataTuru.CAKISMA, _("metin, görev tanımı ya da ölçüt onaydan sonra değişti; oluşturulmadı. "
                                               "Onaylar geçersiz; yeniden deneyin.",
                                               "the text, brief or rubric changed after it was confirmed; not created. "
                                               "The confirmations are void; try again."), kod="degisti")
    if beklenen is None and isinstance(govde.get("gonderim_onayi"), str):     # web'in imzasız onayı sayılmaz
        govde = {k: v for k, v in govde.items() if k not in ("onay", "gonderim_onayi")}
    olcut_belgesi = {}
    if baslat_mi and user_rubric_text(olcut):
        olcut_belgesi = {next(iter(user_rubric_text(olcut))): olcut_metni}
    veri_korumasi(cfg, {"metin": metin, "brief": brief, **olcut_belgesi}, govde, gonderiliyor=baslat_mi, imza=imza)
    if baslat_mi:
        try:
            gonderim_onayi(cfg, govde, brief)
        except HizmetHatasi as e:
            e.ek["imza"] = imza
            raise
    for _deneme in range(5):                    # aynı ada eşzamanlı iki istek: mkdir atomiktir, çakışan yeniden dener
        work = rnd.new_work_dir(ad.strip())
        try:
            work.mkdir(parents=True)
            break
        except FileExistsError:
            continue
    else:
        raise HizmetHatasi(HataTuru.CAKISMA, _("çalışma klasörü oluşturulamadı; tekrar deneyin", "could not create the work folder; retry"))
    if not AD.fullmatch(work.name) or work.resolve().parent != pathlib.Path(rnd.runs_dir()).resolve():
        shutil.rmtree(work, ignore_errors=True)
        raise HizmetHatasi(HataTuru.ISLENEMEZ, _("geçersiz çalışma adı", "invalid work name"))
    from ..sahiplik import isaretle
    isaretle(work)
    (work / f"metin{uzanti}").write_text(metin, encoding="utf-8")
    (work / "brief.md").write_text(brief, encoding="utf-8")
    from ..config import calisma_ayarlarini_sabitle, calisma_ayarlarini_yaz
    if calisma_ayari is not None:
        calisma_ayarlarini_yaz(work, calisma_ayari)
    else:
        calisma_ayarlarini_sabitle(cfg, work)
    sonuc = {"ad": work.name, "is": None}
    if baslat_mi:
        # Onay bu istekte taranan içeriğe bağlı: klasöre yazılan metin, görev tanımı ve ölçüt aynı kalmalı.
        if _ozet(work, olcut)[3] != imza:            # taranan ve onaylanan içerikle aynı mı?
            raise HizmetHatasi(HataTuru.CAKISMA, _("ölçüt onaydan sonra değişti; başlatılmadı",
                                                   "the rubric changed after confirmation; not started"), kod="degisti")
        sonuc["is"] = baslat(work.name, {"olcut": olcut, "onay": True, "gonderim_onayi": True, "imza": imza},
                             cfg, isler)["is"]
    return 201, sonuc


def brief_sablonu() -> dict:
    return {"brief": (TEMPLATES_DIR / "brief.md").read_text(encoding="utf-8")}


def olcutler() -> dict:
    return {"olcutler": shown_rubric_names()}
