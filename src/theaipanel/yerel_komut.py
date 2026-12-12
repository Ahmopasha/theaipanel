"""`theaipanel ollama ...`: yerel modelleri komut satırından yönetmek (Ollama'yı kurmak, model indirmek, silmek).

Kurulum, indirme, silme ve kaldırma önce ne yapılacağını (boyutlarıyla) yazar ve sorar; `--yes` sormaz.
"""
from __future__ import annotations

import sys

from . import yerel_model as ym
from .dil import _
from .kaldir import _onay


def _durum_yaz(cfg: dict, out) -> int:
    d = ym.durum(cfg)
    if not d["kurulu"]:
        out(_("Ollama kurulu değil.", "Ollama is not installed."))
        out(_("Kurmak için: theaipanel ollama install. ", "To install it: theaipanel ollama install. ")
            + ym.kurulum_plani()["aciklama"])
        return 1
    if not d["calisiyor"]:
        out(_("Ollama kurulu, ama çalışmıyor. Panel bir yerel model kullanacağı zaman onu kendisi başlatır; "
              "hemen başlatmak için: theaipanel ollama start",
              "Ollama is installed but not running. The panel starts it itself when it needs a local model; to "
              "start it now: theaipanel ollama start"))
        return 0
    out(_(f"Ollama çalışıyor (sürüm {d['surum']}, {d['adres']}"
          f"{', panel başlattı' if d.get('panel_baslatti') else ''}).",
          f"Ollama is running (version {d['surum']}, {d['adres']}"
          f"{', started by the panel' if d.get('panel_baslatti') else ''})."))
    _modelleri_yaz(d["modeller"], out)
    out(_(f"Modellerin klasörü: {d['klasor']} | boş disk: {ym.gb(d['bos_disk'])} | bellek: {ym.gb(d['bellek'])}",
          f"Models folder: {d['klasor']} | free disk: {ym.gb(d['bos_disk'])} | memory: {ym.gb(d['bellek'])}"))
    return 0


def _modelleri_yaz(modeller: list[dict], out) -> None:
    if not modeller:
        out(_("Kurulu model yok. İndirmek için: theaipanel ollama pull <model> (ör. qwen3:14b)",
              "No model is installed. To download one: theaipanel ollama pull <model> (e.g. qwen3:14b)"))
        return
    out(_("Kurulu modeller:", "Installed models:"))
    for m in modeller:
        out(f"  {m['ad']}  ({ym.gb(m['boyut'])})")


def calistir(args, cfg: dict, *, girdi=input, out=print) -> int:
    eylem = args.eylem
    evet = bool(getattr(args, "yes", False))

    def sor(soru_tr: str, soru_en: str) -> bool:
        if evet:
            return True
        if girdi is input and not sys.stdin.isatty():
            out(_("Soru sorulamıyor; onaylıyorsanız --yes ekleyin.", "Cannot ask; add --yes if you agree."))
            return False
        return _onay(_(soru_tr + " [e/H]: ", soru_en + " [y/N]: "), girdi)

    try:
        if eylem == "status":
            return _durum_yaz(cfg, out)
        if eylem == "install":
            plan = ym.kurulum_plani()
            out(plan["aciklama"])
            if plan["yontem"] == "kurulu":
                return 0
            if plan["yontem"] == "yok":
                return 2
            if not sor("Ollama kurulsun mu?", "Install Ollama?"):
                return 1
            ym.kur(out)
            out(_("Ollama kuruldu. Sıradaki adım bir model indirmek: theaipanel ollama pull <model>",
                  "Ollama is installed. Next, download a model: theaipanel ollama pull <model>"))
            return 0
        if eylem == "start":
            s = ym.baslat(cfg)
            out(_(f"Ollama {'başlatıldı' if s['baslatildi'] else 'zaten çalışıyor'} (sürüm {s['surum']}).",
                  f"Ollama {'started' if s['baslatildi'] else 'is already running'} (version {s['surum']})."))
            return 0
        if eylem == "stop":
            if ym.durdur():
                out(_("Ollama durduruldu.", "Ollama was stopped."))
            else:
                out(_("Panelin başlattığı bir Ollama yok (başka bir yoldan açılanı panel durdurmaz).",
                      "There is no Ollama started by the panel (the panel does not stop one opened another way)."))
            return 0
        if eylem in ("models", "list"):
            ym.baslat(cfg)
            _modelleri_yaz(ym.modeller(ym.adres(cfg)), out)
            return 0
        if eylem == "pull":
            ozet = ym.indirme_ozeti(args.model)
            out(_(f"{ozet['model']}: indirilecek boyut {ym.gb(ozet['boyut'])}, boş disk {ym.gb(ozet['bos_disk'])}, "
                  f"bellek {ym.gb(ozet['bellek'])}. Model {ozet['klasor']} klasörüne iner.",
                  f"{ozet['model']}: download size {ym.gb(ozet['boyut'])}, free disk {ym.gb(ozet['bos_disk'])}, "
                  f"memory {ym.gb(ozet['bellek'])}. The model goes to {ozet['klasor']}."))
            for u in ozet["uyarilar"]:
                out(_("Uyarı: ", "Warning: ") + u)
            if not sor(f"{ozet['model']} indirilsin mi?", f"Download {ozet['model']}?"):
                return 1
            son = [-1]

            def ilerleme(durum, tamam, toplam):
                if toplam and out is print:
                    yuzde = int(tamam * 100 / toplam)
                    if yuzde > son[0]:          # birden çok katmanda yüzde geri gitmesin
                        son[0] = yuzde
                        sys.stdout.write(f"\r  %{yuzde}  {ym.gb(tamam)} / {ym.gb(toplam)}   ")
                        sys.stdout.flush()
            ym.indir(cfg, ozet["model"], ilerleme)
            if out is print:
                print()
            out(_(f"{ozet['model']} indirildi. Ayarlar ekranında bir role Ollama'yı ve bu modeli seçebilirsiniz.",
                  f"{ozet['model']} is downloaded. In Settings you can pick Ollama and this model for a role."))
            uyari = ym.sablon_uyarisi(cfg, ozet["model"])
            if uyari:
                out(uyari)
            return 0
        if eylem == "rm":
            ad = ym.model_adi_dogrula(args.model)
            ym.baslat(cfg)
            boyut = next((m["boyut"] for m in ym.modeller(ym.adres(cfg)) if m["ad"] in (ad, ad + ":latest")), None)
            kullanan = ym.rollerde_kullanilan(cfg, ad)
            if kullanan:
                out(_(f"Uyarı: genel ayarlarda bu modeli kullanan roller var: {', '.join(kullanan)}",
                      f"Warning: roles in the global settings use this model: {', '.join(kullanan)}"))
            if not sor(f"{ad} silinsin mi? ({ym.gb(boyut)} yer açılır; geri almak için yeniden indirmeniz gerekir)",
                       f"Remove {ad}? ({ym.gb(boyut)} is freed; to undo you must download it again)"):
                return 1
            ym.sil(cfg, ad)
            out(_(f"{ad} silindi.", f"{ad} was removed."))
            return 0
        if eylem == "uninstall":
            plan = ym.kaldirma_plani()
            klasor = ym.modeller_klasoru()
            boyut = ym.klasor_boyutu(klasor) if klasor.exists() else 0
            if plan["yontem"] == "yok":
                out(_("Ollama kurulu değil.", "Ollama is not installed."))
                if getattr(args, "models", False) and klasor.exists() and sor(
                        f"İndirilen modeller ({klasor}, {ym.gb(boyut)}) Çöp Sepeti'ne taşınsın mı?",
                        f"Move the downloaded models ({klasor}, {ym.gb(boyut)}) to the Trash?"):
                    from .kaldir import cope_tasi
                    out(_("Modeller Çöp Sepeti'ne taşındı: ", "Models were moved to the Trash: ")
                        + str(cope_tasi(klasor)))
                return 0
            if not sor("Ollama kaldırılsın mı?", "Uninstall Ollama?"):
                return 1
            modelleri_de = bool(getattr(args, "models", False)) and klasor.exists() and sor(
                f"İndirilen modeller de ({klasor}, {ym.gb(boyut)}) Çöp Sepeti'ne taşınsın mı?",
                f"Also move the downloaded models ({klasor}, {ym.gb(boyut)}) to the Trash?")
            for satir in ym.kaldir(out, modelleri_de=modelleri_de):
                out(satir)
            if klasor.exists() and not modelleri_de:
                out(_(f"Modeller yerinde kaldı: {klasor} ({ym.gb(boyut)}). Onları da kaldırmak için: "
                      f"theaipanel ollama uninstall --models",
                      f"The models stay in {klasor} ({ym.gb(boyut)}). To remove them too: "
                      f"theaipanel ollama uninstall --models"))
            return 0
    except ym.YerelHata as e:
        out(str(e))
        return 2
    out(_("Bilinmeyen eylem", "Unknown action"))
    return 2
