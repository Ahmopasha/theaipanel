"""Sürümlü brief: `theaipanel brief <çalışma> <yeni-brief.md> --reason "..."`.

Her sürüm input/brief.vN.md olarak saklanır (eskiler silinmez); input/brief.md en son sürümün
kopyasıdır (yalnızca okuma kolaylığı; sürüm varken turlar sürüm dosyasını okur). run.json → brief_versions: [{version, file, from_round, sha256,
word_limit, reason, created}]. Bir tur, from_round'u o tura eşit ya da küçük olan en son
sürümü kullanır; o turun hakemleri, editörü ve revizörü aynı sürümü görür. brief_versions
yoksa (eski çalışmalar ya da hiç güncellenmemiş brief) input/brief.md kullanılır.

Güncelleme sırası kesintiye dayanıklıdır: önce yeni sürüm dosyaları yazılır, sonra run.json
(sürümü etkinleştiren tek kayıt) atomik olarak değişir, en son kopyalar güncellenir. run.json'dan
önce kesilirse etkin bağlam değişmez; sonra kesilirse kopyalar sync_brief_copies ile onarılır.
"""
from __future__ import annotations

import datetime
import difflib
import hashlib
import json
import pathlib

from .dil import _
from .gitops import commit_path
from .jsonx import write_json
from .length import parse_word_limit


def _meta(run_dir: pathlib.Path) -> dict:
    return json.loads((run_dir / "run.json").read_text(encoding="utf-8"))


def version_for_round(meta: dict, n: int) -> dict | None:
    """Tur n'de geçerli brief sürümü (brief_versions yoksa None)."""
    versions = [v for v in meta.get("brief_versions") or [] if v["from_round"] <= n]
    return max(versions, key=lambda v: v["version"]) if versions else None


def brief_path(run_dir: pathlib.Path, n: int) -> pathlib.Path:
    v = version_for_round(_meta(run_dir), n)
    return run_dir / v["file"] if v else run_dir / "input" / "brief.md"


def pending_version(meta: dict, n: int) -> dict | None:
    """Tur n'den sonra geçerli olacak, henüz hiçbir turda incelenmemiş en son brief sürümü."""
    versions = [v for v in meta.get("brief_versions") or [] if v["from_round"] > n]
    return max(versions, key=lambda v: v["version"]) if versions else None


def sync_brief_copies(run_dir: pathlib.Path) -> bool:
    """Brief güncellemesi run.json'dan sonra kesildiyse input/brief.md'yi en son sürümle eşitler.
    True → bir şey onarıldı."""
    versions = _meta(run_dir).get("brief_versions") or []
    if not versions:
        return False
    latest = (run_dir / versions[-1]["file"]).read_text(encoding="utf-8")
    current = run_dir / "input" / "brief.md"
    if current.exists() and current.read_text(encoding="utf-8") == latest:
        return False
    current.write_text(latest, encoding="utf-8")
    return True


def word_limit_for_round(meta: dict, n: int) -> int | None:
    v = version_for_round(meta, n)
    return v["word_limit"] if v else meta.get("word_limit")


def round_started(rd: pathlib.Path) -> bool:
    """Turun hakem çağrıları başladı mı: etiket ataması (assignment.json, çağrılardan önce yazılır)
    ya da eşleme (mapping.json) varsa o turun brief'i artık değişemez."""
    return (rd / "assignment.json").exists() or (rd / "mapping.json").exists()


def next_round_for_brief(run_dir: pathlib.Path) -> int:
    """Yeni sürümün geçerli olacağı ilk tur: son tur başladıysa bir sonraki tur, başlamadıysa
    (tur klasörü var, hakem çağrısı yok) son turun kendisi."""
    rounds = sorted(int(d.name.split("-")[1]) for d in run_dir.glob("tur-*") if d.is_dir())
    last = rounds[-1] if rounds else 1
    return last + 1 if round_started(run_dir / f"tur-{last:02d}") else last


def brief_diff(old: str, new: str, old_name: str, new_name: str) -> str:
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                        fromfile=old_name, tofile=new_name))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def update_brief(run_dir: pathlib.Path, new_file: pathlib.Path, reason: str, confirm, out=None) -> int:
    """Farkı gösterir, confirm(soru) True dönerse yeni sürümü kaydeder.
    Çıkış: 0 kaydedildi, 2 hata/değişiklik yok, 3 kullanıcı onaylamadı."""
    out = out or print
    meta = _meta(run_dir)
    if meta.get("finished"):
        out(_("Çalışma bitmiş; görev tanımı güncellenemez.", "The work has finished. The brief cannot be updated."))
        return 2
    if not reason.strip():
        out(_("--reason boş olamaz: bu sürümün neden yazıldığını kısaca yazın.",
              "--reason cannot be empty. Briefly explain why this version was written."))
        return 2
    new_text = new_file.read_text(encoding="utf-8")
    current = run_dir / "input" / "brief.md"
    versions = list(meta.get("brief_versions") or [])
    # Karşılaştırma etkin kayda göre yapılır (kopya, kesintiden ötürü eski kalmış olabilir).
    old_text = (run_dir / versions[-1]["file"] if versions else current).read_text(encoding="utf-8")
    cur_no = versions[-1]["version"] if versions else 1
    if new_text == old_text:
        out(_(f"Yeni görev tanımı, geçerli sürümle (v{cur_no}) aynı; bir şey kaydedilmedi.",
              f"The new brief matches the current version (v{cur_no}). Nothing was saved."))
        return 2
    from_round = next_round_for_brief(run_dir)
    old_limit = versions[-1]["word_limit"] if versions else meta.get("word_limit")
    new_limit = parse_word_limit(new_text)
    out(_(f"--- görev tanımı farkı (v{cur_no} → v{cur_no + 1}) ---", f"--- görev tanımı diff (v{cur_no} → v{cur_no + 1}) ---"))
    out(brief_diff(old_text, new_text, f"input/brief.v{cur_no}.md", f"input/brief.v{cur_no + 1}.md").rstrip())
    out("---")
    out(_(f"Gerekçe: {reason.strip()}", f"Reason: {reason.strip()}"))
    out(_(f"Geçerli olacağı ilk tur: {from_round}", f"First round using this version: {from_round}")
        + (_(f" (tur {from_round - 1} bu sürümü görmeden çalıştı; kalan adımları eski sürümle tamamlanır)",
             f" (round {from_round - 1} started with the previous version and will finish with it)")
           if from_round > 1 and round_started(run_dir / f"tur-{from_round - 1:02d}") else ""))
    accept = meta.get("awaiting_final_acceptance")
    if accept:
        out(_(f"DİKKAT: çalışma son kabul bekliyor ({accept['reason']}). Kaydederseniz son kabul geçersiz olur; ",
              f"WARNING: the work is awaiting final acceptance ({accept['reason']}). Saving will revoke it. ")
            + (_(f"tur {from_round} yeni sürümle çalışır.", f"Round {from_round} will use the new version.")
               if from_round <= meta["max_rounds"] else
               _("tur sınırı dolu olduğu için ek tur ya da incelemeden bitirme kararı istenir.",
                 "The round limit was reached. You will be asked to add a round or finish without reviewing it.")))
    if old_limit != new_limit:
        out(_(f"Uzunluk sınırı değişiyor: {old_limit or 'yok'} → {new_limit or 'yok'} kelime",
              f"Word limit changes: {old_limit or 'none'} → {new_limit or 'none'} words"))
    if not confirm(_(f"Görev tanımı v{cur_no + 1} olarak kaydedilsin mi?", f"Save as brief v{cur_no + 1}?")):
        out(_("Kaydedilmedi.", "Nothing was saved."))
        return 3

    now = datetime.datetime.now().isoformat(timespec="seconds")
    if not versions:  # ilk güncelleme: çalışmanın başındaki brief v1 olarak korunur
        (run_dir / "input" / "brief.v1.md").write_text(old_text, encoding="utf-8")
        versions.append({"version": 1, "file": "input/brief.v1.md", "from_round": 1, "sha256": _sha(old_text),
                         "word_limit": old_limit, "reason": _("çalışmanın başlangıç görev tanımı", "initial görev tanımı"),
                         "created": meta["created"]})
    no = versions[-1]["version"] + 1
    rel = f"input/brief.v{no}.md"
    (run_dir / rel).write_text(new_text, encoding="utf-8")   # 1. yeni dosyalar (etkin bağlamı değiştirmez)
    versions.append({"version": no, "file": rel, "from_round": from_round, "sha256": _sha(new_text),
                     "word_limit": new_limit, "reason": reason.strip(), "created": now})
    meta["brief_versions"] = versions
    if accept:  # son kabul, yeni sürümü hiçbir hakem görmeden verilemez
        from . import asama
        if from_round > meta["max_rounds"]:
            asama.ayarla(meta, asama.Asama.BRIEF_BEKLIYOR, {"round": from_round - 1, "version": no,
                                                            "reason": accept["reason"],
                                                            "final_draft": accept["final_draft"]})
        else:
            asama.ayarla(meta, asama.Asama.TUR)
        meta.setdefault("revoked_final_acceptance", []).append(dict(accept, revoked_by_brief=no))
    meta["word_limit"] = new_limit                  # en son sürümün sınırı (yalnızca özet; turlar sürüme bakar)
    meta.setdefault("inputs", {})[f"brief.v{no}.md"] = _sha(new_text)
    write_json(run_dir / "run.json", meta)          # 2. sürümü etkinleştiren tek kayıt
    from . import gunluk
    gunluk.ekle(run_dir, "brief_guncellendi", surum=no, ilk_tur=from_round, neden=reason.strip(),
                sha256=_sha(new_text), son_kabul_iptal=True if accept else None)
    review = run_dir / "son-kabul.md"
    if accept and review.exists():
        review.replace(run_dir / f"son-kabul.iptal-v{no}.md")
    current.write_text(new_text, encoding="utf-8")  # 3. kopyalar
    top = run_dir / "brief.md"                      # kullanıcının klasör üstündeki kopyası da güncel kalsın
    if top.resolve() != new_file.resolve():
        top.write_text(new_text, encoding="utf-8")
    from .summary import write_summary
    write_summary(run_dir)
    commit_path(run_dir, _(f"{run_dir.name}: görev tanımı v{no} (tur {from_round}'den itibaren)",
                           f"{run_dir.name}: brief v{no} (from round {from_round})"))
    out(_(f"Görev tanımı v{no} kaydedildi: {rel} (tur {from_round}'den itibaren geçerli; önceki sürümler input/ altında).",
          f"Brief v{no} saved to {rel} (effective from round {from_round}, previous versions in input/)."))
    return 0
