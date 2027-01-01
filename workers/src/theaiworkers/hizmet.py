"""Görev işlemleri: komut satırı, MCP sunucusu ve onay sayfası bunları çağırır; kurallar burada kalır.

Onay deseni: kullanıcıya bir şey gönderten ya da depoya yazdıran her işlem, gösterilecek ekranı ve o ekranın
özetini (iz) hesaplar. Çağıran izi vermediyse ya da iz değiştiyse işlem yapılmaz; `onay_gerekli` hatası ekranı ve
yeni izi taşır. Çağıran ekranı kullanıcıya gösterir (terminal, panelin penceresi ya da onay sayfası), kullanıcı
onaylarsa aynı izle yeniden çağırır. İz görev kilidi altında yeniden hesaplanır: arada bir şey değiştiyse durur.

Uzun işlemler (bölümleme, plan incelemesi, çalıştırma) iki adımdır: `*_hazirla` denetler ve kilit altında
çalışacak işlevi döndürür; komut satırı onu kendisi kilitleyip çalıştırır, MCP sunucusu arka plan işi olarak başlatır.
"""
from __future__ import annotations

import hashlib
import json
import pathlib

from . import ayarlar, depo, gorev, istemler, plan as planlar, yama
from .gorev import H, hata, simdi
from .taban import _, c

ONAY_KODU = "onay_gerekli"
MAX_NOT = 4000


class ModelHatasi(RuntimeError):
    """Model çağrısı sonuç vermedi (yeniden denemelerden sonra)."""


# --- yardımcılar ---------------------------------------------------------------------------------------------------

def _iz(*parcalar) -> str:
    return hashlib.sha256(json.dumps(parcalar, ensure_ascii=False, sort_keys=True, default=str)
                          .encode("utf-8")).hexdigest()


def _onay_iste(tur: str, ekran: str, iz: str):
    raise hata(H.ISLENEMEZ, _("Bu adım için kullanıcının onayı gerekli.", "This step needs the user's approval."),
               kod=ONAY_KODU, onay=tur, ekran=ekran, iz=iz)


def _degisti(ne: str):
    raise hata(H.CAKISMA, _(f"Onaydan sonra {ne} değişti; işlem yapılmadı. Yeniden onay isteyin.",
                            f"{ne} changed after the approval; nothing was done. Ask for approval again."),
               kod="degisti")


def _asama(v: dict, *izinli: str) -> None:
    if v["asama"] not in izinli:
        raise hata(H.CAKISMA, _(f"görev bu adım için uygun aşamada değil (aşama: {v['asama']})",
                                f"the task is not at a stage for this step (stage: {v['asama']})"),
                   kod="asama", asama=v["asama"])


def _kok(v: dict) -> pathlib.Path:
    return depo.kok_bul(v["depo"])


def _kisiye(islev):
    with c.kisi_icin():
        return islev()


def adaptor_kur(rol: dict, cfg: dict):
    """Rolün adaptörü (panelin adaptörleri; testler bunu değiştirir)."""
    c.arac_yollarini_hazirla(cfg, {rol["arac"]})
    return c.make_adapter(planlar.adaptor_girdisi(rol), cfg)


def _cagir(cfg: dict, d: pathlib.Path, rol: dict, etiket: str, metin: str, sema: dict, dogrula, sure_rolu: str, out):
    out(_(f"  {etiket}: {rol['arac']}{' / ' + rol['model'] if rol.get('model') else ''} çalışıyor…",
          f"  {etiket}: {rol['arac']}{' / ' + rol['model'] if rol.get('model') else ''} working…"))
    adaptor = adaptor_kur(rol, cfg)
    with c.kullanim.calisma(d, cfg):
        sonuc = c.call_with_retry(adaptor, metin, ayarlar.sure(cfg, sure_rolu), schema=sema, validate=dogrula,
                                  retries=1, raw_dir=d / "ham" / etiket, label=etiket)
    c.gunluk.ekle(d, "model_cagrisi", etiket=etiket, arac=rol["arac"], model=sonuc.model, ok=sonuc.ok,
                  sure_s=sonuc.duration_s, deneme=sonuc.attempts)
    if not sonuc.ok:
        raise ModelHatasi(f"{etiket}: {sonuc.error}")
    out(_(f"  {etiket}: bitti ({sonuc.duration_s:.0f} sn)", f"  {etiket}: done ({sonuc.duration_s:.0f} s)"))
    return sonuc.data


def _icerikler(kok: pathlib.Path, yollar) -> dict[str, str | None]:
    try:
        return {y: depo.oku(kok, y) for y in yollar}
    except depo.DepoHatasi as e:
        raise hata(H.ISLENEMEZ, str(e)) from e


def _yaz_kopya(d: pathlib.Path, alt: str, yol: str, metin: str) -> None:
    hedef = d / alt / depo.yol_dogrula(yol)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    c.atomik_yaz_metin(hedef, metin)


def _oku_kopya(d: pathlib.Path, alt: str, yol: str) -> str | None:
    """Görev klasöründeki kopya; bayt olarak okunur (satır sonları çevrilmez: CRLF dosya CRLF kalır)."""
    hedef = d / alt / depo.yol_dogrula(yol)
    try:
        return hedef.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as e:
        raise hata(H.ISLENEMEZ, _(f"görev klasöründeki {alt}/{yol} okunamadı: {e}",
                                  f"could not read {alt}/{yol} in the task folder: {e}")) from e


def _kopya_bozuk(alt: str, yollar: list[str]):
    raise hata(H.CAKISMA, _(f"Görev klasöründeki {alt}/ kopyası kayıtlı özetiyle eşleşmiyor ya da eksik: "
                            f"{', '.join(yollar)}. Hiçbir model çağrılmadı, çalışma ağacına hiçbir dosya yazılmadı.",
                            f"The {alt}/ copy in the task folder is missing or does not match its recorded digest: "
                            f"{', '.join(yollar)}. No model was called and no file was written to the working tree."),
               kod="kopya_degisti", dosyalar=yollar)


def _taban(d: pathlib.Path, v: dict) -> dict[str, str | None]:
    """Plan onayındaki içerikler. Her kopya onayda kaydedilen özetle doğrulanır: görev klasöründe sonradan
    değiştirilmiş bir kopya ne bir modele gider ne de farkın başlangıcı olur."""
    taban, bozuk = {}, []
    for y, sha in v["onay"]["dosyalar"].items():
        if sha is None:                                   # onay anında yoktu: yeni dosya
            taban[y] = None
            continue
        metin = _oku_kopya(d, "taban", y)
        if depo.ozet(metin) != sha:
            bozuk.append(y)
        taban[y] = metin
    if bozuk:
        _kopya_bozuk("taban", sorted(bozuk))
    return taban


def _aday(d: pathlib.Path, v: dict) -> dict[str, str]:
    """İşçilerin önerdiği içerikler. Her kopya, işçi yanıtı kaydedilirken yazılan özetle doğrulanır: eksik ya da
    sonradan değişmiş bir kopya varsa hiçbiri kullanılmaz."""
    aday, bozuk = {}, []
    for b in v["bolum_durumu"].values():
        for y, sha in (b.get("dosyalar") or {}).items():
            metin = _oku_kopya(d, "aday", y)
            if metin is None or depo.ozet(metin) != sha:
                bozuk.append(y)
            else:
                aday[y] = metin
    if bozuk:
        _kopya_bozuk("aday", sorted(bozuk))
    return aday


def _yama_oku(d: pathlib.Path) -> str | None:
    try:
        return (d / "sonuc.patch").read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _ozet_metin(metin: str) -> str:
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def _dogrulanmis_yama(d: pathlib.Path, v: dict) -> tuple[dict, dict, str, list[dict]]:
    """(taban, aday, yama, dosya özeti). Kopyalar kayıtlı özetlerle doğrulanır; yama aynı içeriklerden yeniden
    üretilir ve onaya sunulan yamayla (ve diskteki sonuc.patch ile) karşılaştırılır. Biri tutmazsa durur."""
    taban, aday = _taban(d, v), _aday(d, v)
    metin, ozet = yama.birlesik(taban, aday)
    if _ozet_metin(metin) != v["sonuc"]["yama_ozeti"]:
        _degisti(_("aday dosyaları", "the candidate files"))
    disk = _yama_oku(d)
    if disk is None or _ozet_metin(disk) != v["sonuc"]["yama_ozeti"]:
        _degisti(_("yama dosyası", "the patch file"))
    return taban, aday, metin, ozet


def _satir_sonu_koru(once: str | None, yeni: str) -> str:
    """Dosya baştan sona CRLF ise ve model yalnız LF döndürdüyse yeni içerik de CRLF olur: gereksiz fark çıkmasın."""
    if once and "\r\n" in once and once.count("\n") == once.count("\r\n") and "\r" not in yeni:
        return yeni.replace("\n", "\r\n")
    return yeni


def _yarim(v: dict) -> dict | None:
    u = v.get("uygulama") or {}
    return u if u.get("yarim") else None


def _yarim_degil(v: dict) -> None:
    if _yarim(v):
        raise hata(H.CAKISMA, _("Uygulama yarıda kaldı: önce kalan dosyaları yazın (uygulamayı yeniden onaylayın) "
                                "ya da yazılanları geri alın (rollback).",
                                "Applying stopped half way: first write the remaining files (approve the apply "
                                "again) or roll back the written ones (rollback)."), kod="yarim")


# --- okuma --------------------------------------------------------------------------------------------------------

def gorevler(cfg: dict) -> dict:
    return {"gorevler": gorev.listele(cfg), "klasor": str(gorev.kok(cfg))}


def _siradaki(v: dict) -> str:
    a = v["asama"]
    if a == "taslak":
        return _("Ekip planını verin (bölümler ve ekip); isterseniz önce yöneticiye böldürün.",
                 "Give the team plan (sections and team); optionally let the manager split the job first.")
    if a == "plan_bekliyor" and not v.get("onay"):
        if (v.get("denetim") or {}).get("hatalar"):
            return _("Plandaki hataları düzeltip planı yeniden verin.", "Fix the plan's errors and submit it again.")
        return _("Kapı 1: kullanıcı ekip planını onaylamalı.", "Gate 1: the user has to approve the team plan.")
    if a == "plan_bekliyor":
        return _("Plan onaylı; çalıştırın.", "The plan is approved; run it.")
    if a == "calisiyor":
        return _("Çalışıyor ya da yarıda kaldı; çalıştır komutu kaldığı yerden sürdürür.",
                 "Running, or stopped half way; run continues where it stopped.")
    if a == "sonuc_hazir" and _yarim(v):
        u = _yarim(v)
        yazilan = sorted(y for y, k in u["dosyalar"].items() if k.get("yazildi"))
        kalan = sorted(y for y, k in u["dosyalar"].items() if not k.get("yazildi"))
        return _(f"Uygulama yarıda kaldı. Çalışma ağacında değişen dosyalar: {', '.join(yazilan) or '-'}; yazılmayan: "
                 f"{', '.join(kalan) or '-'}. Kalanları yazmak için uygulamayı yeniden onaylayın ya da yazılanları geri "
                 "alın (rollback).",
                 f"Applying stopped half way. Changed in the working tree: {', '.join(yazilan) or '-'}; not written: "
                 f"{', '.join(kalan) or '-'}. Approve the apply again to write the rest, or roll back the written "
                 "files (rollback).")
    if a == "sonuc_hazir":
        return _("Kapı 2: yamayı ve risk notlarını okuyun; uygulayın, düzeltme isteyin ya da reddedin. Testler "
                 "çalıştırılmadı.",
                 "Gate 2: read the patch and the risk notes; apply, ask for a revision or reject. No tests were run.")
    if a == "uygulandi":
        return _("Yama çalışma ağacına yazıldı; testleri siz çalıştırın, commit'i siz yapın.",
                 "The patch is in the working tree; run the tests and commit yourself.")
    birakilan = (v.get("uygulama") or {}).get("birakilan")
    if birakilan:
        return _(f"Görev reddedildi. Yarım uygulama geri alındı; şu dosyalar sonradan elle değiştiği için olduğu gibi "
                 f"bırakıldı: {', '.join(birakilan)}.",
                 f"The task was rejected. The half-finished apply was rolled back; these files were changed by hand "
                 f"afterwards and were left as they are: {', '.join(birakilan)}.")
    if (v.get("uygulama") or {}).get("geri_alindi"):
        return _("Görev reddedildi; yarım uygulama geri alındı, depo plan onayındaki hâline döndü.",
                 "The task was rejected; the half-finished apply was rolled back to the state at plan approval.")
    return _("Görev reddedildi; depoya dokunulmadı.", "The task was rejected; the repository was not touched.")


def kim_ne_yapti(d: pathlib.Path) -> list[dict]:
    """Rol başına çağrı sayısı, başarı, süre ve kullanım (kullanım kayıtlarından)."""
    gruplar: dict[str, dict] = {}
    for k in c.kullanim.oku(d):
        etiket = str(k.get("etiket") or "").split(".try")[0]
        g = gruplar.setdefault(etiket, {"rol": etiket, "adaptor": k.get("adaptor"), "model": k.get("model"),
                                        "cagri": 0, "basarili": 0, "sure_s": 0.0, "girdi": 0, "cikti": 0})
        g["cagri"] += 1
        g["basarili"] += 1 if k.get("ok") else 0
        g["sure_s"] = round(g["sure_s"] + float(k.get("sure_s") or 0), 1)
        g["girdi"] += int(k.get("girdi") or 0)
        g["cikti"] += int(k.get("cikti") or 0)
        g["model"] = k.get("model") or g["model"]
    return list(gruplar.values())


def durum(cfg: dict, ad: str) -> dict:
    d = gorev.klasor(cfg, ad)
    v = gorev.oku(d)
    sonuc = v.get("sonuc") or {}
    return {"ad": v["ad"], "baslik": v.get("baslik"), "aciklama": v.get("aciklama"), "depo": v.get("depo"),
            "head": v.get("head"), "asama": v["asama"], "siradaki": _siradaki(v), "dosyalar": v.get("dosyalar"),
            "bolum_onerisi": v.get("bolum_onerisi"), "plan": v.get("plan"), "denetim": v.get("denetim"),
            "plan_incelemesi": v.get("plan_incelemesi"), "plan_onayli": bool(v.get("onay")),
            "bolum_durumu": v.get("bolum_durumu"), "sonuc": sonuc or None,
            "yama_dosyasi": str(d / "sonuc.patch") if sonuc.get("yama_ozeti") else None,
            "uygulama": v.get("uygulama"), "kim_ne_yapti": kim_ne_yapti(d),
            "testler": _("Panel testleri çalıştırmaz; siz ya da masaüstü programınız kendi kum havuzunda çalıştırır.",
                         "The panel runs no tests; you or your desktop app run them in its own sandbox.")}


def sonuc(cfg: dict, ad: str) -> dict:
    d = gorev.klasor(cfg, ad)
    v = gorev.oku(d)
    if not v.get("sonuc"):
        raise hata(H.CAKISMA, _("henüz sonuç yok", "no result yet"), kod="asama", asama=v["asama"])
    metin = _yama_oku(d) or ""
    return {"ad": v["ad"], "asama": v["asama"], "yama": metin, "yama_dosyasi": str(d / "sonuc.patch"),
            "yama_ozeti": v["sonuc"].get("yama_ozeti"), "yama_boyu": len(metin),
            "dosyalar": v["sonuc"].get("dosyalar"), "danisman": v["sonuc"].get("danisman"),
            "danisman_metni": "\n".join(danisman_metni(v["sonuc"].get("danisman"), v.get("plan"))),
            "raporlar": {b: s.get("rapor") for b, s in v["bolum_durumu"].items()},
            "test_onerisi": (v.get("plan") or {}).get("test_onerisi"),
            "testler": _("Testler çalıştırılmadı.", "No tests were run.")}


# --- görev açma ---------------------------------------------------------------------------------------------------

def yeni(cfg: dict, ad: str, baslik: str, aciklama: str, depo_yolu: str, dosyalar: list[str] | None = None) -> dict:
    if not isinstance(baslik, str) or not baslik.strip() or len(baslik) > 200:
        raise hata(H.GECERSIZ_ISTEK, _("başlık gerekli (en çok 200 karakter)", "a title is required (max 200)"))
    if aciklama is not None and (not isinstance(aciklama, str) or len(aciklama) > 20_000):
        raise hata(H.GECERSIZ_ISTEK, _("açıklama en çok 20000 karakter", "the description is at most 20000 characters"))
    try:
        kok = depo.kok_bul(depo_yolu)
        temiz = sorted({depo.yol_dogrula(y) for y in dosyalar or []})
    except depo.DepoHatasi as e:
        raise hata(H.GECERSIZ_ISTEK, str(e)) from e
    d = gorev.olustur(cfg, ad, {"baslik": baslik.strip(), "aciklama": (aciklama or "").strip(), "depo": str(kok),
                                "head": depo.head(kok), "dosyalar": temiz})
    return durum(cfg, d.name)


# --- Adım I: bölümleme (isteğe bağlı) -------------------------------------------------------------------------------

def _rol_duzenle(ham, alan: str) -> dict:
    hatalar: list[str] = []
    rol = planlar._rol(ham, alan, hatalar, gorev_zorunlu=False)
    if hatalar or rol is None:
        raise hata(H.GECERSIZ_ISTEK, "; ".join(hatalar) or _(f"{alan} gerekli", f"{alan} is required"))
    return rol


def bol_hazirla(cfg: dict, ad: str, yonetici, iz: str | None = None):
    """Yönetici işi bölümlere ayırır ve riskleri yazar. Görev tanımı ve görevin dosyaları yöneticiye gider."""
    d = gorev.klasor(cfg, ad)
    v = gorev.oku(d)
    _asama(v, "taslak", "plan_bekliyor")
    if v.get("onay"):
        raise hata(H.CAKISMA, _("plan onaylandıktan sonra bölümleme yapılmaz", "no splitting after the plan is approved"))
    if not v.get("dosyalar"):
        raise hata(H.GECERSIZ_ISTEK, _("bölümleme için görevin dosyaları gerekli (new --file)",
                                       "splitting needs the task's files (new --file)"))
    rol = _rol_duzenle(yonetici, _("yönetici", "manager"))
    kok = _kok(v)

    def hesap():
        icerik = _icerikler(kok, v["dosyalar"])
        metinler = {**{y: m for y, m in icerik.items() if m}, "gorev": _gorev_metni(v)}
        veri = c.veri_taramasi(metinler, cfg)
        izi = _iz("bol", rol, {y: depo.ozet(m) for y, m in icerik.items()}, v.get("baslik"), v.get("aciklama"), veri)
        return icerik, metinler, veri, izi

    _icerik, metinler, veri, izi = hesap()
    if iz != izi:
        _onay_iste("bol", _kisiye(lambda: _gonderim_ekrani(cfg,
            _("Yönetici işi bölümlere ayıracak.", "The manager will split the job."), [(_("yönetici", "manager"), rol)],
            _(f"Görev tanımı ve şu dosyalar: {', '.join(v['dosyalar'])}", f"The task text and these files: {', '.join(v['dosyalar'])}"),
            veri, metinler)), izi)

    def is_(out) -> int:
        v2 = gorev.oku(d)
        _asama(v2, "taslak", "plan_bekliyor")
        icerik2, _metinler, _veri, izi2 = hesap()
        if izi2 != iz:
            _degisti(_("görev ya da dosyalar", "the task or the files"))

        def dogrula(veri_):
            gorulen = set()
            for b in veri_["bolumler"]:
                for y in b["dosyalar"]:
                    try:
                        y = depo.yol_dogrula(y)
                    except depo.DepoHatasi as e:
                        return str(e)
                    if y in gorulen:
                        return f"{y}: iki bölümde / in two sections"
                    gorulen.add(y)
            return None
        oneri = _cagir(cfg, d, rol, "yonetici-bolum", istemler.bolumleme(v2, rol, icerik2), istemler.BOLUM_SEMASI,
                       dogrula, "yonetici", out)
        with_lock_write(d, lambda x: x.update(bolum_onerisi={**oneri, "rol": rol, "at": simdi()}))
        c.gunluk.ekle(d, "bolum_onerisi", bolum=len(oneri["bolumler"]))
        return 0
    return d, is_


def with_lock_write(d: pathlib.Path, degistir) -> dict:
    """Kilit çağıranda (iş ya da komut); kaydı okuyup değiştirip yazar."""
    v = gorev.oku(d)
    degistir(v)
    gorev.yaz(d, v)
    return v


def _gorev_metni(v: dict) -> str:
    return f"{v.get('baslik') or ''}\n{v.get('aciklama') or ''}"


def _gonderim_ekrani(cfg: dict, baslik: str, roller: list[tuple[str, dict]], ne: str, veri: list[dict],
                     metinler: dict[str, str]) -> str:
    """metinler: gönderilecek metinler (ad → içerik). Görünmez karakter uyarısı bunlardan üretilir; çağıranın izi de
    aynı içeriklere bağlıdır, yani onay tam olarak uyarılan metni kapsar."""
    s = [baslik, "", _("Kim ne alır:", "Who receives what:")]
    for etiket, r in roller:
        model = f" / {r['model']}" if r.get("model") else ""
        s.append(f"  {etiket}: {r['arac']}{model}. {planlar.veri_notu(r['arac'], cfg)}")
    s.append(f"  {ne}")
    s += planlar.gorunmez_ekrani(c.gorunmez.tara({_("görev tanımı", "task text") if ad == "gorev" else ad: m
                                                  for ad, m in metinler.items()}))
    if veri:
        s += ["", _("VERİ KORUMA: aşağıdaki satırlar korunan veri olabilir; onaylarsanız gönderilir:",
                    "DATA GUARD: these lines may be protected data; if you approve they are sent:")]
        for b in veri:
            for no, satir in (b["desen"] + b["tablo"])[:5]:
                s.append(f"  {b['ad']}:{no}: {satir}")
    s += ["", _("Panel kod ya da test çalıştırmaz.", "The panel runs no code or tests.")]
    return "\n".join(s)


# --- Adım II: ekip planı ------------------------------------------------------------------------------------------

def plan_kaydet(cfg: dict, ad: str, ham) -> dict:
    d = gorev.klasor(cfg, ad)
    with gorev.kilit(d):
        v = gorev.oku(d)
        _asama(v, "taslak", "plan_bekliyor")
        try:
            p = planlar.duzenle(ham)
        except planlar.PlanHatasi as e:
            raise hata(H.ISLENEMEZ, _("Plan biçimi hatalı.", "The plan is malformed."), kod="plan_hatali",
                       hatalar=e.hatalar) from e
        denetim = planlar.denetle(p, _kok(v), cfg, v)
        v.update(plan=p, plan_ozeti=planlar.ozet(p), denetim=denetim, onay=None, plan_incelemesi=None)
        gorev.asama_gec(d, v, "plan_bekliyor", olay_yol=p["yol"], plan_ozeti=v["plan_ozeti"][:16])
        c.gunluk.ekle(d, "plan_kaydedildi", yol=p["yol"], hata=len(denetim["hatalar"]), uyari=len(denetim["uyarilar"]))
    # Ekran kullanıcının dilinde: denetimin uyarı ve veri notları kişi diliyle yeniden üretilir (kayıt ajan dilinde).
    return {"denetim": denetim, "ekran": _kisiye(lambda: planlar.ekran(v, p, planlar.denetle(p, _kok(v), cfg, v))),
            "durum": durum(cfg, ad)}


def plan_incele_hazirla(cfg: dict, ad: str, iz: str | None = None):
    """a yolu: kullanıcının verdiği plan yöneticiye inceletilir (dosya içerikleri gönderilmez)."""
    d = gorev.klasor(cfg, ad)
    v = gorev.oku(d)
    _asama(v, "plan_bekliyor")
    if v.get("onay"):
        raise hata(H.CAKISMA, _("plan zaten onaylandı", "the plan is already approved"))
    rol = (v.get("plan") or {}).get("ekip", {}).get("yonetici")
    if not rol:
        raise hata(H.GECERSIZ_ISTEK, _("planda yönetici yok", "the plan has no manager"))
    metin = json.dumps(v["plan"], ensure_ascii=False, indent=1)
    metinler = {"plan": metin, "gorev": _gorev_metni(v)}
    veri = c.veri_taramasi(metinler, cfg)
    izi = _iz("incele", v["plan_ozeti"], v.get("baslik"), v.get("aciklama"), veri)
    if iz != izi:
        _onay_iste("incele", _kisiye(lambda: _gonderim_ekrani(cfg,
            _("Yönetici planı inceleyip riskleri yazacak.", "The manager will review the plan and list risks."),
            [(_("yönetici", "manager"), rol)],
            _("Görev tanımı ve plan (bölümler, roller, görev tanımları). Dosya içerikleri gönderilmez.",
              "The task text and the plan (sections, roles, role texts). No file contents are sent."), veri,
            metinler)), izi)

    def is_(out) -> int:
        v2 = gorev.oku(d)
        if v2.get("plan_ozeti") != v["plan_ozeti"] or v2.get("onay"):
            _degisti(_("plan", "the plan"))
        inceleme = _cagir(cfg, d, rol, "yonetici-inceleme", istemler.inceleme(v2, metin, rol), istemler.INCELEME_SEMASI,
                          None, "yonetici", out)
        with_lock_write(d, lambda x: x.update(plan_incelemesi={**inceleme, "plan_ozeti": v["plan_ozeti"], "at": simdi()}))
        c.gunluk.ekle(d, "plan_incelendi", risk=len(inceleme["riskler"]))
        return 0
    return d, is_


def plan_onayla(cfg: dict, ad: str, iz: str | None = None) -> dict:
    """Kapı 1. Onay, gösterilen plana, dosyaların o anki içeriklerine ve alıcılara bağlanır."""
    d = gorev.klasor(cfg, ad)
    with gorev.kilit(d):
        v = gorev.oku(d)
        _asama(v, "plan_bekliyor")
        if v.get("onay"):
            raise hata(H.CAKISMA, _("plan zaten onaylı", "the plan is already approved"), kod="asama", asama=v["asama"])
        p = v["plan"]
        kok = _kok(v)
        denetim = planlar.denetle(p, kok, cfg, v)
        if denetim["hatalar"]:
            raise hata(H.ISLENEMEZ, _("Planda hata var; onaylanamaz.", "The plan has errors; it cannot be approved."),
                       kod="plan_hatali", hatalar=denetim["hatalar"])
        inceleme = v.get("plan_incelemesi") if (v.get("plan_incelemesi") or {}).get("plan_ozeti") == v["plan_ozeti"] else None
        izi = _iz("plan", v["plan_ozeti"], denetim["dosyalar"], v.get("head"), denetim["alicilar"], denetim["veri"],
                  inceleme, v.get("baslik"), v.get("aciklama"))

        def ekran():
            # Kişi dilinde yeniden üretilir (uyarı ve veri notları); onay izi yukarıdaki denetime bağlıdır.
            metin = planlar.ekran(v, p, planlar.denetle(p, kok, cfg, v))
            if inceleme and inceleme.get("riskler"):
                metin += "\n\n" + _("Yöneticinin plan incelemesi:", "The manager's review of the plan:") + "\n" + "\n".join(
                    f"  - [{r['tur']}] {r['aciklama']}" + (f" → {r['oneri']}" if r.get("oneri") else "")
                    for r in inceleme["riskler"])
            return metin
        if iz != izi:
            _onay_iste("plan", _kisiye(ekran), izi)
        icerik = _icerikler(kok, denetim["dosyalar"])
        if {y: depo.ozet(m) for y, m in icerik.items()} != denetim["dosyalar"]:
            _degisti(_("dosyalar", "the files"))
        for y, m in icerik.items():
            if m is not None:
                _yaz_kopya(d, "taban", y, m)
        v["denetim"] = denetim
        v["onay"] = {"iz": izi, "plan_ozeti": v["plan_ozeti"], "dosyalar": denetim["dosyalar"], "at": simdi()}
        gorev.yaz(d, v)
        c.gunluk.ekle(d, "plan_onaylandi", plan_ozeti=v["plan_ozeti"][:16], dosya_sayisi=len(icerik))
    return durum(cfg, ad)


# --- çalıştırma ---------------------------------------------------------------------------------------------------

def calistir_hazirla(cfg: dict, ad: str):
    d = gorev.klasor(cfg, ad)
    v = gorev.oku(d)
    _asama(v, "plan_bekliyor", "calisiyor")
    if not v.get("onay") or v["onay"].get("plan_ozeti") != v.get("plan_ozeti"):
        raise hata(H.CAKISMA, _("ekip planı onaylı değil (Kapı 1)", "the team plan is not approved (gate 1)"),
                   kod="onaysiz")
    return d, lambda out: _calistir(cfg, d, out)


def _isci_dogrulayici(bolum: dict):
    izinli = set(bolum["dosyalar"])

    def dogrula(veri) -> str | None:
        gorulen = set()
        for f in veri["dosyalar"]:
            try:
                y = depo.yol_dogrula(f["yol"])
            except depo.DepoHatasi as e:
                return str(e)
            if y not in izinli:
                return _(f"{y} bu bölümün dosyalarından değil; yalnız şunlar: {', '.join(sorted(izinli))}",
                         f"{y} is not one of this section's files; only: {', '.join(sorted(izinli))}")
            if y in gorulen:
                return _(f"{y} iki kez yazıldı", f"{y} is listed twice")
            gorulen.add(y)
            if "\x00" in f["icerik"] or len(f["icerik"].encode("utf-8")) > depo.MAX_DOSYA:
                return _(f"{y}: içerik ikili ya da çok büyük", f"{y}: content is binary or too large")
        return None
    return dogrula


def _danisman_dogrulayici(plan: dict):
    """Danışman her risk türü için tam bir kez hesap vermeli ve kendi risk listesiyle çelişmemeli; bitiş ölçütü olan
    her bölüm için de bir kez görüş bildirmeli. Eksik ya da çelişkili yanıt geçersizdir (olağan yeniden deneme)."""
    olcutlu = [b["id"] for b in plan["bolumler"] if b.get("olcut")]

    def say(kayitlar, alan: str, beklenen: list[str], ad: str) -> str | None:
        gelen = [k[alan] for k in kayitlar]
        sorunlu = [x for x in beklenen if gelen.count(x) != 1] + sorted(set(gelen) - set(beklenen))
        if sorunlu:
            return _(f"{ad}: her biri tam bir kez olmalı; eksik, yinelenen ya da bilinmeyen: {', '.join(sorunlu)}",
                     f"{ad}: each must appear exactly once; missing, repeated or unknown: {', '.join(sorunlu)}")
        notsuz = [k[alan] for k in kayitlar if not k["not"].strip()]
        if notsuz:
            return _(f"{ad}: not boş: {', '.join(notsuz)}", f"{ad}: empty note: {', '.join(notsuz)}")
        return None

    def dogrula(veri) -> str | None:
        engel = say(veri["tur_hesabi"], "tur", istemler.HESAP_TURLERI, "tur_hesabi") \
            or say(veri["olcutler"], "bolum", olcutlu, "olcutler")
        if engel:
            return engel
        listede = {r["tur"] for r in veri["riskler"]}
        celiski = [k["tur"] for k in veri["tur_hesabi"] if k["sonuc"] == "bulunmadi" and k["tur"] in listede]
        if celiski:
            return _(f"tur_hesabi bulunmadi diyor ama riskler listesinde kayıt var: {', '.join(celiski)}",
                     f"tur_hesabi says bulunmadi but riskler lists an entry: {', '.join(celiski)}")
        return None
    return dogrula


def _calistir(cfg: dict, d: pathlib.Path, out) -> int:
    """Kilit çağıranda. Biten bölümler yeniden çağrılmaz; yarıda kalırsa aynı komut kaldığı yerden sürer."""
    v = gorev.oku(d)
    _asama(v, "plan_bekliyor", "calisiyor")
    if not v.get("onay") or v["onay"].get("plan_ozeti") != v.get("plan_ozeti"):
        _degisti(_("plan", "the plan"))
    if v["asama"] != "calisiyor":
        gorev.asama_gec(d, v, "calisiyor")
    p = v["plan"]
    taban = _taban(d, v)              # onaydaki içerikle aynı mı? Değilse hiçbir model çağrılmaz.
    for bolum in p["bolumler"]:
        durum_ = v["bolum_durumu"].get(bolum["id"]) or {}
        if durum_.get("durum") == "tamam":
            continue
        rol = planlar.isci(p, bolum["id"])
        duzeltme = durum_.get("duzeltme")
        icerik = {y: taban.get(y) for y in bolum["dosyalar"]}
        if duzeltme:   # önceki öneri (varsa) üzerinden: işçi kendi yamasını düzeltir (kopyası kayıtlı özetle doğrulanır)
            onceki_oneri = durum_.get("dosyalar") or {}
            bozuk = []
            for y in bolum["dosyalar"]:
                if y in onceki_oneri:
                    metin = _oku_kopya(d, "aday", y)
                    if metin is None or depo.ozet(metin) != onceki_oneri[y]:
                        bozuk.append(y)
                    icerik[y] = metin
            if bozuk:
                _kopya_bozuk("aday", bozuk)
        etiket = f"isci-{bolum['id']}"
        try:
            veri = _cagir(cfg, d, rol, etiket, istemler.isci(v, bolum, rol, icerik, duzeltme), istemler.ISCI_SEMASI,
                          _isci_dogrulayici(bolum), "isci", out)
        except ModelHatasi as e:
            v["bolum_durumu"][bolum["id"]] = {**durum_, "durum": "hata", "hata": str(e)[:500], "at": simdi()}
            gorev.yaz(d, v)
            out(_(f"HATA: {e}. Aynı komut kaldığı yerden sürdürür.", f"ERROR: {e}. The same command resumes here."))
            return 1
        yazilan = {}
        for f in veri["dosyalar"]:
            y = depo.yol_dogrula(f["yol"])
            metin = _satir_sonu_koru(icerik.get(y), f["icerik"])
            _yaz_kopya(d, "aday", y, metin)
            yazilan[y] = depo.ozet(metin)
        # Düzeltmede bu kez yazılmayan ama önceki öneride olan dosyalar adayda kalır.
        onceki = (durum_.get("dosyalar") or {}) if duzeltme else {}
        v["bolum_durumu"][bolum["id"]] = {"durum": "tamam", "rapor": veri["rapor"][:4000],
                                          "dosyalar": {**onceki, **yazilan},
                                          "rol": {"arac": rol["arac"], "model": rol.get("model")}, "at": simdi(),
                                          "duzeltme_sayisi": int(durum_.get("duzeltme_sayisi") or 0) + (1 if duzeltme else 0)}
        gorev.yaz(d, v)
        c.gunluk.ekle(d, "bolum_bitti", bolum=bolum["id"], dosya_sayisi=len(yazilan))
    aday = _aday(d, v)
    metin, ozet = yama.birlesik(taban, aday)
    c.atomik_yaz_metin(d / "sonuc.patch", metin)
    danisman = None
    rol = p["ekip"].get("danisman")
    if rol and metin:
        try:
            danisman = _cagir(cfg, d, rol, "danisman", istemler.danisman(v, p, rol, metin), istemler.DANISMAN_SEMASI,
                              _danisman_dogrulayici(p), "danisman", out)
        except ModelHatasi as e:
            danisman = {"hata": str(e)[:500]}
            out(_(f"UYARI: danışman notu alınamadı: {e}", f"WARNING: no advisor notes: {e}"))
    v["sonuc"] = {"yama_ozeti": hashlib.sha256(metin.encode("utf-8")).hexdigest(), "dosyalar": ozet,
                  "danisman": danisman, "at": simdi()}
    gorev.asama_gec(d, v, "sonuc_hazir", dosya_sayisi=len(ozet))
    out(_(f"Sonuç hazır: {len(ozet)} dosya değişti. Testler çalıştırılmadı. Yama: {d / 'sonuc.patch'}",
          f"Result ready: {len(ozet)} files changed. No tests were run. Patch: {d / 'sonuc.patch'}"))
    return 0


# --- Kapı 2: düzeltme, uygulama, ret -------------------------------------------------------------------------------

def duzelt_hazirla(cfg: dict, ad: str, bolum_id: str, not_: str, iz: str | None = None):
    d = gorev.klasor(cfg, ad)
    v = gorev.oku(d)
    _asama(v, "sonuc_hazir")
    _yarim_degil(v)
    p = v["plan"]
    bolum = next((b for b in p["bolumler"] if b["id"] == bolum_id), None)
    if bolum is None:
        raise hata(H.GECERSIZ_ISTEK, _(f"bölüm yok: {bolum_id}", f"no such section: {bolum_id}"))
    if not isinstance(not_, str) or not not_.strip() or len(not_) > MAX_NOT:
        raise hata(H.GECERSIZ_ISTEK, _(f"düzeltme notu gerekli (en çok {MAX_NOT} karakter)",
                                       f"a revision note is required (max {MAX_NOT} characters)"))
    not_ = not_.strip()
    rol = planlar.isci(p, bolum_id)
    veri = c.veri_taramasi({"not": not_}, cfg)
    izi = _iz("duzelt", v["sonuc"]["yama_ozeti"], bolum_id, not_, veri)
    if iz != izi:
        roller = [(_(f"işçi ({bolum_id})", f"worker ({bolum_id})"), rol)]
        if p["ekip"].get("danisman"):
            roller.append((_("danışman", "advisor"), p["ekip"]["danisman"]))
        _onay_iste("duzelt", _kisiye(lambda: _gonderim_ekrani(cfg,
            _(f"{bolum_id} bölümü notunuzla yeniden yapılacak; ardından danışman yeni yamayı okuyacak.",
              f"Section {bolum_id} will be redone with your note; then the advisor reads the new patch."), roller,
            _(f"İşçiye: bölümün önceki önerisi ve notunuz: {not_[:300]}", f"To the worker: the previous proposal and your note: {not_[:300]}"),
            veri, {_("notunuz", "your note"): not_})), izi)

    def is_(out) -> int:
        v2 = gorev.oku(d)
        _asama(v2, "sonuc_hazir")
        _yarim_degil(v2)
        if (v2.get("sonuc") or {}).get("yama_ozeti") != v["sonuc"]["yama_ozeti"]:
            _degisti(_("yama", "the patch"))
        eski = v2["bolum_durumu"].get(bolum_id) or {}
        v2["bolum_durumu"][bolum_id] = {**eski, "durum": "bekliyor", "duzeltme": {"not": not_, "at": simdi()}}
        v2["duzeltmeler"].append({"bolum": bolum_id, "not": not_, "at": simdi()})
        v2["sonuc"] = None
        gorev.asama_gec(d, v2, "calisiyor", duzeltme=bolum_id)
        return _calistir(cfg, d, out)
    return d, is_


EKRAN_YAMA = 20_000     # onay ekranında gösterilen yamanın en çok uzunluğu (karakter); tamamı diskte


def _yama_onizleme(d: pathlib.Path, s: dict) -> list[str]:
    """Onay ekranındaki yama: özet ve boy her zaman, metin (uzunsa başı) ve kesildiyse bunun açık notu.
    İki farklı öneri aynı ekranı vermez: özet ve içerik farklıdır."""
    metin = _yama_oku(d)
    if metin is None:
        return [_("Yama dosyası okunamadı.", "The patch file could not be read.")]
    satirlar = [_(f"Yama: {len(metin)} karakter, özet {s['yama_ozeti'][:16]}  ({d / 'sonuc.patch'})",
                  f"Patch: {len(metin)} characters, digest {s['yama_ozeti'][:16]}  ({d / 'sonuc.patch'})"), ""]
    if len(metin) <= EKRAN_YAMA:
        return satirlar + [metin.rstrip("\n")]
    gosterilen = metin[:EKRAN_YAMA].rsplit("\n", 1)[0]
    eksik = yama_kesik_dosyalar(metin, len(gosterilen))
    return satirlar + [gosterilen, "", _(
        f"YAMA KESİLDİ: ilk {len(gosterilen)} / {len(metin)} karakter gösterildi. Eksik ya da yarım kalan dosyalar: "
        f"{', '.join(eksik)}. Onaylamadan önce tam yamayı yukarıdaki dosyadan okuyun.",
        f"PATCH TRUNCATED: showing the first {len(gosterilen)} of {len(metin)} characters. Files missing or cut: "
        f"{', '.join(eksik)}. Read the full patch in the file above before you approve.")]


def _diff_yolu(satir: str) -> str:
    return satir[len("diff --git a/"):].split(" b/", 1)[0]


def yama_kesik_dosyalar(metin: str, uzunluk: int) -> list[str]:
    """Yama `uzunluk` karakterde kesilince farkı eksik ya da yarım kalan dosyalar."""
    if uzunluk >= len(metin):
        return []
    gorunen = [_diff_yolu(x) for x in metin[:uzunluk].splitlines() if x.startswith("diff --git a/")]
    kalan = [_diff_yolu(x) for x in metin[uzunluk:].splitlines() if x.startswith("diff --git a/")]
    yarim = [gorunen[-1]] if gorunen and not metin[uzunluk:].lstrip("\n").startswith("diff --git a/") else []
    return sorted(set(yarim + kalan))


def _tur_adi(tur: str) -> str:
    return {"dosya_silme": _("dosya silme ya da üzerine yazma", "deleting or overwriting files"),
            "ag": _("ağa veri gönderme", "sending data over the network"),
            "gizli_bilgi": _("gizli bilgi ya da anahtar okuma", "reading secrets or keys"),
            "kod_calistirma": _("kod ya da komut çalıştırma", "running code or commands"),
            "kapsam_disi": _("görevle ilgisiz değişiklik", "changes unrelated to the task"),
            "gereksiz": _("gereksiz ya da pahalı iş", "unnecessary or costly work"),
            "hata": _("olası hata", "likely bugs")}.get(tur, tur)


def _kisa(metin: str, n: int = 200) -> str:
    tek = " ".join(str(metin).split())
    return tek if len(tek) <= n else tek[:n].rsplit(" ", 1)[0] + "…"


def danisman_metni(dn: dict | None, plan: dict | None) -> list[str]:
    """Danışmanın söyledikleri, düz satırlar olarak: risk notları, risk türlerinin tek tek hesabı ve bölümlerin bitiş
    ölçütleri. Pencere, onay sayfası ve komut satırı aynı metni gösterir. Eski sonuçlarda olmayan alanlar atlanır."""
    if dn is None:
        return [_("Danışman yok: risk notu yok.", "No advisor: no risk notes.")]
    if dn.get("hata"):
        return [_(f"Danışman notu alınamadı: {dn['hata']}", f"No advisor notes: {dn['hata']}")]
    satirlar = [_("Danışmanın risk notları:", "The advisor's risk notes:")]
    sira = {"yuksek": 0, "orta": 1, "dusuk": 2}
    for r in sorted(dn["riskler"], key=lambda r: sira.get(r["ciddiyet"], 3)):
        satirlar.append(f"  [{r['ciddiyet']}] {r.get('dosya') or '-'} · {r['tur']}: {r['aciklama']}")
    if not dn["riskler"]:
        satirlar.append(_("  (danışman risk yazmadı)", "  (the advisor listed no risk)"))
    if dn.get("ozet"):
        satirlar.append(f"  {dn['ozet']}")
    if dn.get("tur_hesabi"):
        sonuclar = {"bulundu": _("buldu", "found"), "bulunmadi": _("baktı, bulmadı", "looked, not found"),
                    "bakilamadi": _("BAKAMADI", "COULD NOT CHECK")}
        satirlar += ["", _("Danışman neye baktı:", "What the advisor checked:")]
        sirali = sorted(dn["tur_hesabi"], key=lambda k: istemler.HESAP_TURLERI.index(k["tur"]))
        satirlar += [f"  {_tur_adi(k['tur'])}: {sonuclar.get(k['sonuc'], k['sonuc'])} · {_kisa(k['not'])}" for k in sirali]
    if dn.get("olcutler"):
        durumlar = {"karsilaniyor": _("karşılanmış görünüyor", "appears met"),
                    "karsilanmiyor": _("KARŞILANMAMIŞ görünüyor", "appears NOT met"),
                    "anlasilamadi": _("anlaşılamadı", "cannot tell")}
        olcut = {b["id"]: b.get("olcut") for b in (plan or {}).get("bolumler") or []}
        satirlar += ["", _("Bölümler bitmiş mi (bitiş ölçütüne göre):", "Are the sections done (by their criterion):")]
        for k in dn["olcutler"]:
            satirlar.append(f"  {k['bolum']} · {_kisa(olcut.get(k['bolum']) or '-')}: "
                            f"{durumlar.get(k['durum'], k['durum'])} · {_kisa(k['not'])}")
    if dn.get("tur_hesabi") or dn.get("olcutler"):
        satirlar.append(_("  Bunlar danışman modelin kendi beyanıdır, kanıt değildir: yamayı yalnızca okudu, hiçbir şey "
                          "çalıştırmadı.",
                          "  This is the advisor model's own statement, not proof: it only read the patch and ran "
                          "nothing."))
    return satirlar


def _uygulama_ekrani(d: pathlib.Path, v: dict) -> str:
    s = v["sonuc"]
    satirlar = [_(f"Görev: {v.get('baslik')}", f"Task: {v.get('baslik')}"),
                _(f"Depo: {v.get('depo')}", f"Repository: {v.get('depo')}"), ""]
    u = _yarim(v)
    if u:
        yazilan = sorted(y for y, k in u["dosyalar"].items() if k.get("yazildi"))
        kalan = sorted(y for y, k in u["dosyalar"].items() if not k.get("yazildi"))
        satirlar += [_("Önceki uygulama yarıda kaldı.", "The previous apply stopped half way."),
                     _(f"  Yazılmış: {', '.join(yazilan) or '-'}", f"  Written: {', '.join(yazilan) or '-'}"),
                     _(f"  Onaylarsanız yazılacak: {', '.join(kalan) or '-'}",
                       f"  Written if you approve: {', '.join(kalan) or '-'}"), ""]
    satirlar.append(_("Değişecek dosyalar:", "Files to change:"))
    for f in s["dosyalar"]:
        satirlar.append(f"  {f['yol']}  +{f['eklenen']} -{f['silinen']}" + (_("  (yeni)", "  (new)") if f["yeni"] else ""))
    satirlar += [""] + danisman_metni(s.get("danisman"), v.get("plan"))
    oneri = (v.get("plan") or {}).get("test_onerisi")
    satirlar += ["", _("Testler çalıştırılmadı. Uygulamadan önce yamayı ayrı bir kopyada deneyebilirsiniz:",
                       "No tests were run. Before applying you can try the patch in a separate copy:"),
                 f"  git apply --check {d / 'sonuc.patch'}"]
    if oneri:
        satirlar.append(_(f"Önerilen test: {oneri}", f"Suggested test: {oneri}"))
    satirlar += [""] + _yama_onizleme(d, s)
    satirlar += ["", _("Onaylarsanız yalnız bu yama, doğrulanmış kopyalardan çalışma ağacına yazılır; commit yapılmaz. "
                       "Plandaki dosyalardan biri plan onayından sonra değiştiyse hiçbir dosya yazılmaz.",
                       "If you approve, exactly this patch is written to the working tree from the verified copies; "
                       "no commit is made. If any file of the plan changed after the plan was approved, nothing is "
                       "written.")]
    return "\n".join(satirlar)


def _depo_ozetleri(kok: pathlib.Path, yollar) -> dict[str, str | None]:
    try:
        return {y: depo.ozet(depo.oku(kok, y)) for y in yollar}
    except depo.DepoHatasi as e:
        raise hata(H.ISLENEMEZ, str(e)) from e


def uygula(cfg: dict, ad: str, iz: str | None = None) -> dict:
    """Kapı 2. Yazmadan önce her şey denetlenir: aday ve taban kopyaları kayıtlı özetleriyle, yeniden üretilen yama
    onaylanan yamayla, plandaki bütün dosyalar plan onayındaki içerikleriyle. Biri tutmazsa hiçbir dosya yazılmaz.
    İlk yazmadan önce kurtarma kaydı tutulur; her yazılan dosya işaretlenir. Yarıda kalırsa görev bunu gösterir:
    aynı onayla kalanlar yazılır ya da `geri_al` yazılanları geri alır."""
    d = gorev.klasor(cfg, ad)
    with gorev.kilit(d):
        v = gorev.oku(d)
        _asama(v, "sonuc_hazir")
        s = v["sonuc"]
        if not s.get("dosyalar"):
            raise hata(H.CAKISMA, _("yamada değişiklik yok; uygulanacak bir şey yok", "the patch is empty; nothing to apply"),
                       kod="bos")
        u = _yarim(v)
        izi = _iz("uygula", s["yama_ozeti"], s.get("danisman"),
                  sorted(y for y, k in u["dosyalar"].items() if k.get("yazildi")) if u else None)
        if iz != izi:
            _onay_iste("uygula", _kisiye(lambda: _uygulama_ekrani(d, v)), izi)
        _taban_, aday, _metin, ozet = _dogrulanmis_yama(d, v)
        hedefler = [f["yol"] for f in ozet]
        sonra = {y: depo.ozet(aday[y]) for y in hedefler}
        onayli = v["onay"]["dosyalar"]
        kok = _kok(v)
        kapsam = sorted(set(onayli) | set(hedefler))      # yamanın hedefleri ve planın okuduğu bütün dosyalar
        simdiki = _depo_ozetleri(kok, kapsam)
        degisen = [y for y in kapsam
                   if simdiki[y] != onayli.get(y) and not (u and y in sonra and simdiki[y] == sonra[y])]
        if degisen:
            raise hata(H.CAKISMA, _(f"Plan onaylandıktan sonra çalışma ağacında değişen dosyalar var: {', '.join(degisen)}. "
                                    "Hiçbir dosya yazılmadı.",
                                    f"Files changed in the working tree after the plan was approved: {', '.join(degisen)}. "
                                    "No file was written."), kod="degisti", dosyalar=degisen)
        # Kurtarma kaydı: ilk yazmadan önce. Süreç yarıda ölse de görev hangi dosyaların yazılabileceğini bilir.
        kayit = {y: {"once": onayli.get(y), "sonra": sonra[y], "yazildi": simdiki[y] == sonra[y]} for y in hedefler}
        v["uygulama"] = {"yarim": True, "dosyalar": kayit, "at": simdi()}
        gorev.yaz(d, v)
        try:
            for y in hedefler:
                if kayit[y]["yazildi"]:
                    continue
                depo.yaz(kok, y, aday[y])
                if depo.ozet(depo.oku(kok, y)) != sonra[y]:
                    raise OSError(_(f"{y} yazıldıktan sonra içeriği farklı", f"{y} differs after writing"))
                kayit[y]["yazildi"] = True
                gorev.yaz(d, v)
        except (OSError, depo.DepoHatasi) as e:
            v["uygulama"]["hata"] = str(e)[:300]
            gorev.yaz(d, v)
            yazilan = sorted(y for y, k in kayit.items() if k["yazildi"])
            kalan = sorted(y for y, k in kayit.items() if not k["yazildi"])
            c.gunluk.ekle(d, "uygulama_yarim", yazilan=yazilan, kalan=kalan)
            raise hata(H.ISLENEMEZ, _(
                f"Uygulama yarıda kaldı: {e}. Çalışma ağacında değişen dosyalar: {', '.join(yazilan) or '-'}; "
                f"yazılmayan: {', '.join(kalan)}. Kalanları yazmak için uygulamayı yeniden onaylayın ya da "
                "yazılanları geri alın (rollback).",
                f"Applying stopped half way: {e}. Changed in the working tree: {', '.join(yazilan) or '-'}; not "
                f"written: {', '.join(kalan)}. Approve the apply again to write the rest, or roll back the written "
                "files (rollback)."), kod="yarim", yazilan=yazilan, kalan=kalan) from e
        v["kabul"] = {"iz": izi, "at": simdi()}
        v["uygulama"] = {"dosyalar": kayit, "at": simdi()}
        gorev.asama_gec(d, v, "uygulandi", dosya_sayisi=len(kayit))
    sonuc_ = durum(cfg, ad)
    sonuc_["mesaj"] = _("Yama çalışma ağacına yazıldı. Testleri şimdi siz çalıştırın; commit'i siz yapın.",
                        "The patch is in the working tree. Run the tests now; commit yourself.")
    sonuc_["ilk_izlenim"] = c.ilk_izlenim.satir()
    return sonuc_


def _geri_alma_plani(kok: pathlib.Path, u: dict) -> tuple[list[str], list[str], list[str]]:
    """(geri alınacak, zaten eski hâlinde, elle değişmiş) dosyalar. Yalnız yamanın yazdığı içerikte duran dosya
    geri alınır; kullanıcının sonradan değiştirdiği dosyaya dokunulmaz."""
    simdiki = _depo_ozetleri(kok, sorted(u["dosyalar"]))
    geri, eski, elle = [], [], []
    for y, k in sorted(u["dosyalar"].items()):
        if simdiki[y] == k["once"]:
            eski.append(y)
        elif simdiki[y] == k["sonra"]:
            geri.append(y)
        else:
            elle.append(y)
    return geri, eski, elle


def geri_al(cfg: dict, ad: str, iz: str | None = None) -> dict:
    """Yarım kalan uygulamanın yazdığı dosyaları plan onayındaki içeriklerine döndürür (yeni açılan dosyayı siler).
    Kullanıcının sonradan değiştirdiği dosyalar ezilmez, bırakılır ve listelenir. Sonra görev Kapı 2'ye döner."""
    d = gorev.klasor(cfg, ad)
    with gorev.kilit(d):
        v = gorev.oku(d)
        _asama(v, "sonuc_hazir")
        u = _yarim(v)
        if not u:
            raise hata(H.CAKISMA, _("geri alınacak yarım bir uygulama yok", "there is no half-finished apply to roll back"),
                       kod="yarim_yok")
        kok = _kok(v)
        geri, eski, elle = _geri_alma_plani(kok, u)
        izi = _iz("geri_al", v["sonuc"]["yama_ozeti"], geri, eski, elle)
        if iz != izi:
            ekran = [_(f"Görev: {v.get('baslik')}", f"Task: {v.get('baslik')}"),
                     _(f"Depo: {v.get('depo')}", f"Repository: {v.get('depo')}"), "",
                     _("Yarım kalan uygulama geri alınacak.", "The half-finished apply will be rolled back."),
                     _(f"  Plan onayındaki hâline dönecek: {', '.join(geri) or '-'}",
                       f"  Restored to the state at plan approval: {', '.join(geri) or '-'}"),
                     _(f"  Zaten eski hâlinde: {', '.join(eski) or '-'}", f"  Already unchanged: {', '.join(eski) or '-'}")]
            if elle:
                ekran.append(_(f"  Sonradan elle değiştiği için DOKUNULMAYACAK: {', '.join(elle)}",
                               f"  Changed by hand afterwards, so LEFT AS IT IS: {', '.join(elle)}"))
            ekran += ["", _("Commit yapılmaz; hiçbir model çağrılmaz.", "No commit is made; no model is called.")]
            _onay_iste("geri_al", "\n".join(ekran), izi)
        taban = _taban(d, v)
        try:
            for y in geri:
                if taban.get(y) is None:
                    depo.sil(kok, y)
                    if depo.oku(kok, y) is not None:
                        raise OSError(_(f"{y} silinemedi", f"{y} could not be removed"))
                else:
                    depo.yaz(kok, y, taban[y])
                    if depo.ozet(depo.oku(kok, y)) != u["dosyalar"][y]["once"]:
                        raise OSError(_(f"{y} geri yazıldıktan sonra içeriği farklı", f"{y} differs after restoring"))
        except (OSError, depo.DepoHatasi) as e:
            c.gunluk.ekle(d, "geri_alma_yarim", hata=str(e)[:300])
            raise hata(H.ISLENEMEZ, _(f"Geri alma yarıda kaldı: {e}. Aynı komutla yeniden deneyin.",
                                      f"Rolling back stopped half way: {e}. Run the same command again."),
                       kod="yarim") from e
        v["uygulama"] = {"geri_alindi": True, "geri_alinan": geri, "birakilan": elle, "at": simdi()}
        gorev.yaz(d, v)
        c.gunluk.ekle(d, "uygulama_geri_alindi", geri_alinan=geri, birakilan=elle)
    sonuc_ = durum(cfg, ad)
    sonuc_["mesaj"] = (_(f"Geri alındı: {', '.join(geri) or '-'}.", f"Rolled back: {', '.join(geri) or '-'}.")
                       + (_(f" Elle değiştiği için bırakıldı: {', '.join(elle)}.",
                            f" Left because changed by hand: {', '.join(elle)}.") if elle else ""))
    return sonuc_


def ret_denetle(cfg: dict, ad: str) -> None:
    """Ret sorulmadan önce: görev bitmişse ya da uygulama yarıda kaldıysa ("depoya dokunulmaz" doğru olmaz) durur."""
    v = gorev.oku(gorev.klasor(cfg, ad))
    if v["asama"] in gorev.BITMIS:
        raise hata(H.CAKISMA, _(f"görev zaten bitti ({v['asama']})", f"the task already ended ({v['asama']})"),
                   kod="asama", asama=v["asama"])
    _yarim_degil(v)


def reddet(cfg: dict, ad: str) -> dict:
    d = gorev.klasor(cfg, ad)
    with gorev.kilit(d):
        v = gorev.oku(d)
        if v["asama"] in gorev.BITMIS:
            raise hata(H.CAKISMA, _(f"görev zaten bitti ({v['asama']})", f"the task already ended ({v['asama']})"),
                       kod="asama", asama=v["asama"])
        _yarim_degil(v)
        gorev.asama_gec(d, v, "reddedildi")
    return durum(cfg, ad)


def kilitle_calistir(d: pathlib.Path, is_, out=print) -> int:
    """Komut satırı: işi görev kilidi altında bu süreçte çalıştırır."""
    try:
        with gorev.kilit(d):
            return int(is_(out) or 0)
    except c.Kilitli as e:
        raise hata(H.CAKISMA, _("görev başka bir işte (komut satırı ya da MCP)", "the task is busy (command line or MCP)"),
                   kod="mesgul") from e
