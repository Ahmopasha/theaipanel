"""Bir çalışmanın durumu: diskteki dosyalardan türetilir (tek doğruluk kaynağı disktir)."""
from __future__ import annotations

import datetime
import json
import pathlib

import yaml

from ..dil import _

DURUMLAR = ("hazirlik", "kapida", "hakem_eksik", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor", "kisaltma",
            "son_denetim", "son_kabul", "bitti", "calisiyor", "yarim", "bilinmiyor")
# Çalışmanın aşaması (asama.Asama) → arayüzdeki durum adı. Bitiş kısaltması arayüzde kısaltmayla aynı adımdır.
_ARAYUZ_ADI = {"bitis_kisaltmasi": "kisaltma"}


def _json(p: pathlib.Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _oku(p: pathlib.Path, kok: pathlib.Path | None = None) -> str | None:
    """Dosyayı okur; `kok` verilirse çözümlenmiş yol kökün içinde olmalı (sembolik bağla dışarı kaçış yok)."""
    try:
        if kok is not None:
            gercek = p.resolve()
            if kok.resolve() not in gercek.parents:
                return None
        return p.read_text(encoding="utf-8")
    except (OSError, RuntimeError):
        return None


def _oku_bayt(p: pathlib.Path, kok: pathlib.Path) -> bytes | None:
    """_oku gibi, ama baytları döndürür (içerik ve özeti aynı okumadan)."""
    try:
        if kok.resolve() not in p.resolve().parents:
            return None
        return p.read_bytes()
    except (OSError, RuntimeError):
        return None


def son_tur(run_dir: pathlib.Path) -> int:
    turlar = []
    for d in run_dir.glob("tur-*"):
        try:
            turlar.append(int(d.name.split("-")[1]))
        except (IndexError, ValueError):
            continue
    return max(turlar, default=0)


KARAR_DURUMLARI = ("kapida", "karar_bekliyor", "yazar_bilgisi")


def karar_turu(run_dir: pathlib.Path, d: str) -> int | None:
    """Kararların düzenlenebildiği turun numarası (kapı, karar bekleme ya da yazar bilgisi)."""
    meta = _json(run_dir / "run.json", {}) or {}
    if d == "karar_bekliyor":
        return (meta.get("awaiting_decision") or {}).get("round")
    if d == "yazar_bilgisi":
        return (meta.get("awaiting_author") or {}).get("round")
    if d == "kapida":
        return son_tur(run_dir)
    return None


def son_rapor_turu(run_dir: pathlib.Path) -> int:
    """editor.md'si olan en son tur (son kabulde son taslak bir sonraki tur klasöründedir)."""
    n = son_tur(run_dir)
    while n > 0 and not (run_dir / f"tur-{n:02d}" / "editor.md").is_file():
        n -= 1
    return n


def durum(run_dir: pathlib.Path, is_calisiyor: bool = False) -> str:
    if is_calisiyor:
        return "calisiyor"
    meta = _json(run_dir / "run.json")
    if meta is None:
        return "hazirlik"
    from ..asama import Asama, oku
    asama, _bilgi = oku(meta)
    if asama is not Asama.TUR:
        return _ARAYUZ_ADI.get(asama.value, asama.value)
    n = son_tur(run_dir)
    rd = run_dir / f"tur-{n:02d}"
    if n and (rd / "editor.json").is_file() and (rd / "decisions.yaml").is_file() and not (rd / "revision.md").exists():
        return "kapida"
    return "yarim" if etkin_tur(run_dir) else "bilinmiyor"


def etkin_tur(run_dir: pathlib.Path) -> int:
    """Taslağı yazılmış en son tur (loop.latest_round ile aynı kural); yoksa 0. Devam edince iş bu turdan sürer."""
    n = son_tur(run_dir)
    while n > 0 and not any((run_dir / f"tur-{n:02d}").glob("draft.*")):
        n -= 1
    return n


def _yarim_mesaji(run_dir: pathlib.Path) -> str:
    """Tur bitmeden durmuş (program ya da bilgisayar kapandı, Ctrl+C, editör yanıt vermedi): nerede kaldığı."""
    n = etkin_tur(run_dir)
    rd = run_dir / f"tur-{n:02d}"
    if not (rd / "mapping.json").exists():
        nerede = _("hakemlerin incelemesi bitmedi", "the reviewers did not finish")
    elif not (rd / "editor.json").exists():
        nerede = _("editör raporunu tamamlamadı", "the editor did not finish its report")
    elif not (rd / "decisions.yaml").exists():
        nerede = _("karar adımı hazırlanamadı", "the decision step was not prepared")
    else:
        nerede = _("kararlarınız metne uygulanırken durdu", "it stopped while applying your decisions")
    return _(f"Tur {n} yarıda kaldı: {nerede}. Devam ederseniz kaldığı yerden sürer; yanıtı gelmiş hakemler yeniden "
             f"çağrılmaz.",
             f"Round {n} was interrupted: {nerede}. If you continue, it resumes where it stopped; reviewers that "
             f"already answered are not called again.")


_BITIS_NEDENI = {
    "durma_kurali": ("Durma kuralı sağlandı.", "The stopping rule was met."),
    "tur_siniri": ("Tur sınırına ulaşıldı.", "The round limit was reached."),
    "degisiklik_yok": ("Uygulanacak onaylı değişiklik kalmadı.", "No approved changes remain to apply."),
    "kisaltma_sonrasi": ("Kısaltma kararından sonra son tur tamamlandı.",
                         "The last round finished after the shortening decision."),
}


def _bitis_nedeni(bilgi: dict) -> str:
    """Panelin bitiş nedeni, run.json'daki kayıttan (eski çalışmalarda kaydedilen nedenin metninden)."""
    kod = bilgi.get("neden")
    if kod not in _BITIS_NEDENI:
        metin = str(bilgi.get("reason") or "")
        kod = ("tur_siniri" if "max_rounds" in metin else
               "durma_kurali" if ("durma kuralı" in metin or "stopping rule" in metin) else
               "degisiklik_yok" if ("onaylı değişiklik yok" in metin or "no approved changes" in metin) else None)
    if kod in _BITIS_NEDENI:
        return _(*_BITIS_NEDENI[kod])
    return _(f"Panel bitirdi: {bilgi.get('reason') or 'neden kaydedilmedi'}.",
             f"The panel stopped: {bilgi.get('reason') or 'no reason recorded'}.")


def _son_kabul_mesaji(meta: dict) -> str:
    bilgi = meta.get("awaiting_final_acceptance") or {}
    parcalar = [_bitis_nedeni(bilgi)]
    # Üç ayrı durum ayrı cümlelerle: işlendiği doğrulanamayan ve uygulanamayan maddeler "uygulandı" sayılmaz.
    dogrulanamayan = len(bilgi.get("dogrulanamayan") or [])
    if dogrulanamayan:
        parcalar.append(_(f"Kabul ettiğiniz {dogrulanamayan} maddenin metne işlendiği doğrulanamadı; son taslakta "
                          f"kendiniz denetleyin (ayrıntı \"Son kabul\" sekmesinde).",
                          f"{dogrulanamayan} item(s) you accepted could not be verified in the text; check the final "
                          f"draft yourself (details in the \"Final acceptance\" tab)."))
    uygulanamayan = len(bilgi.get("uygulanamayan") or [])
    if uygulanamayan:
        parcalar.append(_(f"Kabul ettiğiniz {uygulanamayan} madde uygulanamadı; metinde yok.",
                          f"{uygulanamayan} item(s) you accepted were not applied; they are missing from the text."))
    sinanmayan = len(bilgi.get("unverified") or [])
    if sinanmayan:
        parcalar.append(_(f"Son değişikliklerden {sinanmayan} tanesi henüz hakemlerce incelenmedi.",
                          f"{sinanmayan} of the latest changes have not been reviewed yet."))
    parcalar.append(_("Son metni okuyup son kabulü verin.", "Read the final text and give final acceptance."))
    return " ".join(parcalar)


def _hakem_eksik_mesaji(meta: dict) -> str:
    b = meta.get("awaiting_reviewers") or {}
    gelen, gereken = b.get("got", 0), b.get("need", 1)
    if not gelen:
        return _("Hiçbir hakem rapor vermedi; editör çalışmadı. Hakemleri yeniden çağırabilirsiniz.",
                 "No reviewer sent a report, so the editor did not run. You can call the reviewers again.")
    return _(f"Yalnızca {gelen} hakem rapor verdi (en az {gereken} gerekiyor); editör çalışmadı. Eksik hakemleri "
             f"yeniden çağırabilir ya da gelen raporlarla sürdürebilirsiniz.",
             f"Only {gelen} reviewer(s) sent a report ({gereken} needed), so the editor did not run. Call the "
             f"missing reviewers again or continue with the reports you have.")


def mesaj(d: str, run_dir: pathlib.Path) -> str:
    n = son_tur(run_dir)
    if d == "yarim":
        return _yarim_mesaji(run_dir)
    if d in ("son_kabul", "hakem_eksik"):
        meta = _json(run_dir / "run.json", {}) or {}
        return _son_kabul_mesaji(meta) if d == "son_kabul" else _hakem_eksik_mesaji(meta)
    metinler = {
        "hazirlik": _("Çalışma henüz başlatılmadı. Ölçütü seçip 1. turu başlatın.",
                      "The work has not started yet. Pick a rubric and start round 1."),
        "kapida": _(f"Tur {n} bitti. Editörün raporunu okuyun, maddelere karar verin ve devam edin.",
                    f"Round {n} is done. Read the editor's report, decide on the items and continue."),
        "karar_bekliyor": _("Durma kuralı sağlanamadı. Bir tur daha çalıştırabilir ya da açık maddelerle bitirebilirsiniz.",
                            "The stopping rule was not met. Run another round or finish with open items."),
        "yazar_bilgisi": _("Açık maddeler yalnızca sizin bilebileceğiniz bilgiyi bekliyor. Karar dosyasına yazıp devam edin.",
                           "Open items wait for information only you know. Add it to the decisions and continue."),
        "brief_bekliyor": _("Görev tanımının yeni sürümü henüz incelenmedi. Yeni bir tur açabilir ya da bitirebilirsiniz.",
                            "The new brief version has not been reviewed. Open a new round or finish."),
        "kisaltma": _("Metin uzunluk sınırını aşıyor; kısaltma bekleniyor.", "The text exceeds the word limit; shortening is pending."),
        "son_denetim": _("Bitiş aşaması (bağımsız hakem ve son denetim) yarıda kaldı. Devam ederek tamamlayın; yeni "
                         "hakem turu açılmaz.",
                         "The finishing step (holdout review and final check) was interrupted. Continue to complete "
                         "it; no new review round starts."),
        "bitti": _("Çalışma bitti. Son metin hazır.", "The work is finished. The final text is ready."),
        "calisiyor": _("Arka planda çalışıyor...", "Running in the background..."),
        "bilinmiyor": _("Çalışmanın tur dosyaları bulunamadı; panel bu çalışmayı sürdüremez. Metninizle yeni bir "
                        "çalışma açın.",
                        "The work's round files are missing, so the panel cannot continue it. Start a new work with "
                        "your text."),
    }
    return metinler[d]


def ozet(run_dir: pathlib.Path, is_bilgisi: dict | None = None) -> dict:
    meta = _json(run_dir / "run.json", {}) or {}
    d = durum(run_dir, bool(is_bilgisi and is_bilgisi.get("durum") == "calisiyor"))
    try:
        degisim = max((p.stat().st_mtime for p in [run_dir, *run_dir.glob("tur-*"), *run_dir.glob("*.json")]),
                      default=run_dir.stat().st_mtime)
    except OSError:
        degisim = 0
    # Gösterilen tur: çalışan iş dışında raporu çıkmış son tur. Düzeltilmiş taslak bir sonraki tur klasörüne yazılır;
    # o klasör tek başına "Tur 3 / 5" gibi hiç çalışmamış bir turu gösterirdi.
    tur = son_tur(run_dir) if d == "calisiyor" else (son_rapor_turu(run_dir) or son_tur(run_dir))
    return {"ad": run_dir.name, "durum": d, "tur": tur, "max_tur": meta.get("max_rounds"),
            "guncelleme": datetime.datetime.fromtimestamp(degisim).isoformat(timespec="seconds"),
            "is": is_bilgisi}


def ayrinti(run_dir: pathlib.Path, is_bilgisi: dict | None = None) -> dict:
    bilgi = ozet(run_dir, is_bilgisi)
    d = bilgi["durum"]
    n = son_tur(run_dir)                              # güncel taslak en son tur klasöründedir
    rd = run_dir / f"tur-{n:02d}"
    meta = _json(run_dir / "run.json", {}) or {}
    sonek = str(meta.get("draft_suffix", ".md"))
    metin_uzanti = sonek
    if (rd / f"draft{sonek}").is_file():
        metin = _oku(rd / f"draft{sonek}", run_dir)
    else:
        taslaklar = sorted(run_dir.glob("metin.*"))
        metin = _oku(taslaklar[0], run_dir) if taslaklar else None
        metin_uzanti = taslaklar[0].suffix.lower() if taslaklar else sonek
    kararlar = None
    kt = karar_turu(run_dir, d) if d in KARAR_DURUMLARI else None
    if kt:
        # İçerik ve sürüm özeti aynı baytlardan (tek okuma): iki okuma arasına giren bir kayıt, eski içeriği yeni
        # özetle gösterip sonraki kaydın onu ezmesine yol açmasın.
        bayt = _oku_bayt(run_dir / f"tur-{kt:02d}" / "decisions.yaml", run_dir)
        try:
            kararlar = (yaml.safe_load(bayt.decode("utf-8")) or None) if bayt is not None else None
        except (yaml.YAMLError, UnicodeDecodeError):
            kararlar = None
        if isinstance(kararlar, dict):
            import hashlib
            from ..round import onay_bekleyen_planlar
            kararlar["round"] = kt
            # Sayfanın gördüğü sürüm: kaydederken karşılaştırılır (eski sekme yenisinin kaydını ezemez).
            kararlar["sha256"] = hashlib.sha256(bayt).hexdigest()
            # Editörün önerisi dosyada öylece duran (kullanıcının henüz seçmediği) plan maddeleri.
            kararlar["onay_bekleyen"] = onay_bekleyen_planlar(run_dir / f"tur-{kt:02d}")
            kararlar["bulan_hakemler"] = _bulan_hakemler(run_dir / f"tur-{kt:02d}")
        else:
            kararlar = None
    son_ad = meta.get("final_text")
    son_metin = _oku(run_dir / son_ad, run_dir) if isinstance(son_ad, str) and "/" not in son_ad else None
    rn = son_rapor_turu(run_dir)
    # Kısa özet her açılışta güncel durumdan hesaplanır; ayrıntılı rapor summary.md'nin kalanıdır.
    ozet_md = _oku(run_dir / "summary.md", run_dir)
    kisa_md = ayrinti_md = None
    if ozet_md is not None and (run_dir / "run.json").is_file():
        from .. import summary
        try:
            kisa_md = "\n".join(summary.kisa_ozet(run_dir))
            ayrinti_md = summary.kisa_ve_ayrinti(ozet_md)[1]
        except Exception:
            kisa_md = ayrinti_md = None
    bilgi.update({
        "ozet_kisa_md": kisa_md,
        "ozet_ayrinti_md": ayrinti_md,
        "mesaj": mesaj(d, run_dir),
        "editor_md": _oku(run_dir / f"tur-{rn:02d}" / "editor.md", run_dir) if rn else None,
        "ozet_md": _oku(run_dir / "summary.md", run_dir),
        "son_kabul_md": _oku(run_dir / "son-kabul.md", run_dir),
        "son_metin": son_metin,
        "son_metin_yol": son_ad if son_metin is not None else None,
        "son_metin_tam_yol": str(run_dir / son_ad) if son_metin is not None else None,
        "metin": metin,
        "metin_uzanti": metin_uzanti,
        "brief": _oku(run_dir / "brief.md", run_dir),
        "kararlar": kararlar,
        "son_taslak": _son_taslak(run_dir, meta) if d == "son_kabul" else None,
        # Son kabulde önce bütünün farkı gösterilir (ilk metin → son taslak; son-kabul.md'deki bölümle aynı fark).
        "bastan_sona_fark": _bastan_sona_fark(run_dir, meta) if d == "son_kabul" else None,
        "hakem_raporu": ({"gelen": (meta.get("awaiting_reviewers") or {}).get("got", 0),
                          "gereken": (meta.get("awaiting_reviewers") or {}).get("need", 1)}
                         if d == "hakem_eksik" else None),
    })
    return bilgi


def _bulan_hakemler(rd: pathlib.Path) -> dict:
    """Her maddeyi kaç hakemin bildirdiği: {"toplam": gelen rapor, "maddeler": {kayıt no: sayı}}. Okunamazsa boş döner."""
    from ..report import bulan_hakem_sayisi
    eslesme, editor = _json(rd / "mapping.json", {}), _json(rd / "editor.json", {})
    try:
        toplam = sum(1 for m in eslesme.values() if m.get("ok"))
        maddeler = {it["ledger_id"]: n for it in editor["items"] if (n := bulan_hakem_sayisi(it))}
    except (AttributeError, KeyError, TypeError):
        return {"toplam": 0, "maddeler": {}}
    return {"toplam": toplam, "maddeler": maddeler}


def _bastan_sona_fark(run_dir: pathlib.Path, meta: dict) -> str | None:
    """İlk metin ile son taslak arasındaki fark (unified diff); değişiklik yoksa '', gösterilemiyorsa None."""
    from ..loop import bastan_sona_fark
    rel = (meta.get("awaiting_final_acceptance") or {}).get("final_draft")
    yol = run_dir / rel if isinstance(rel, str) and rel else None
    try:
        if yol is None or yol.is_symlink() or not yol.is_file() or run_dir.resolve() not in yol.resolve().parents:
            return None
        ilk = run_dir / "tur-01" / f"draft{meta.get('draft_suffix') or ''}"
        if ilk.is_symlink() or not ilk.is_file():
            return None
        return bastan_sona_fark(run_dir, yol)
    except (OSError, RuntimeError, KeyError, ValueError):
        return None


def _son_taslak(run_dir: pathlib.Path, meta: dict) -> dict | None:
    """Son kabul ekranındaki düzenleyici için: taslağın yolu, metni ve özeti (kaydederken karşılaştırılır)."""
    import hashlib
    rel = (meta.get("awaiting_final_acceptance") or {}).get("final_draft")
    yol = run_dir / rel if isinstance(rel, str) and rel else None
    try:
        if yol is None or yol.is_symlink() or not yol.is_file() or run_dir.resolve() not in yol.resolve().parents:
            return None
        ham = yol.read_bytes()
        metin = ham.decode("utf-8")
    except (OSError, RuntimeError, UnicodeDecodeError):
        return None
    return {"yol": rel, "metin": metin, "sha256": hashlib.sha256(ham).hexdigest(),
            "panel_hali_var": yol.with_name(f"{yol.stem}.panel{yol.suffix}").exists()}
