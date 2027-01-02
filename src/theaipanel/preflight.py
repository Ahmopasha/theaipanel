"""panel preflight: her CLI kurulu, giriş yapmış ve çalışıyor mu?"""
from __future__ import annotations

import concurrent.futures
import os
import pathlib
import time

from . import surec
from .adapters import ADAPTERS, make_adapter
from .adapters.base import kesilince_durdur, parse_model_list
from .dil import _, istem

PROMPT = "Sadece TAMAM yaz."


def targets(cfg: dict) -> list[tuple[str, dict]]:
    """Etkin hakemler + editör + revizör (her rol ayrı satır; model/efor karşılaştırması için)."""
    entries = [(r["id"], r) for r in cfg.get("reviewers", []) if r.get("enabled")]
    entries += [(role, cfg[role]) for role in ("editor", "reviser") if cfg.get(role)]
    holdout = cfg.get("holdout") or {}
    if holdout.get("adapter") and (cfg.get("bins") or {}).get(holdout["adapter"]):
        # Kapalıyken de denetlenir: çalışma başına açıldığında hazır olsun (2026-11-23).
        entries.append(("holdout" if holdout.get("enabled") else "holdout*", holdout))
    return entries


def watch_agy_models(cfg: dict, list_text: str | None = None) -> list[str]:
    """İzlenen değerleri agy models çıktısının model adı alanında arar."""
    watch = ((cfg.get("preflight") or {}).get("watch_agy_models")) or []
    if not watch:
        return []
    if list_text is not None:
        models = parse_model_list(list_text)
    else:
        bin_path = cfg["bins"].get("agy")
        models = ADAPTERS["agy"].list_models(bin_path) if bin_path else None
        if models is None:
            return [_("agy models çalıştırılamadı", "Could not run agy models")]
    lines = []
    for name in watch:
        needle = name.lower()
        found = [model for model, _ in models if needle in model.lower()]
        status = f"{_('LISTEDE', 'LISTED')} → {', '.join(found)}" if found else _("listede yok", "not listed")
        lines.append(f"{name}: {status}")
    return lines


def _bin_available(bin_path: str | None) -> bool:
    if not bin_path:
        return False
    if surec.is_windows():
        return pathlib.Path(bin_path).is_file()
    return os.access(bin_path, os.X_OK)


def check_one(name: str, entry: dict, cfg: dict, raw_dir: pathlib.Path, timeout: float) -> dict:
    row = {"name": name, "adapter": entry["adapter"], "model": entry.get("model")}
    bin_path = cfg["bins"].get(entry["adapter"])
    if not _bin_available(bin_path):
        return row | {"ok": False, "detail": _(f"ikili yok ya da çalıştırılamıyor: {bin_path}",
                                             f"binary is missing or not executable: {bin_path}")}
    try:
        adapter = make_adapter(entry, cfg)
        r = adapter.run(istem(PROMPT, "Write only TAMAM."), timeout, raw_dir=raw_dir, label=f"preflight_{name}")
    except ValueError as e:
        return row | {"ok": False, "detail": str(e), "effort": entry.get("effort") or entry.get("reasoning_effort")}
    ok = r.ok and "TAMAM" in r.text
    detail = r.text.strip()[:60] if r.ok else r.error
    return row | {"ok": ok, "detail": detail, "duration_s": r.duration_s, "model": r.model, "effort": r.effort}


def run_preflight(cfg: dict, timeout: float = 180) -> bool:
    raw_dir = pathlib.Path(cfg["isolation_root"]).parent / "preflight" / time.strftime("%Y%m%d-%H%M%S")
    items = targets(cfg)
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(items) or 1) as pool, kesilince_durdur():
        rows = list(pool.map(lambda it: check_one(*it, cfg, raw_dir, timeout), items))
    print(f"{_('rol', 'role'):<10} {_('araç', 'adapter'):<8} {'model':<22} {_('çaba düzeyi', 'effort'):<6} "
          f"{_('durum', 'status'):<6} {_('süre', 'time'):>7}  {_('ayrıntı', 'detail')}")
    for r in rows:
        dur = f"{r['duration_s']:.1f}s" if r.get("duration_s") is not None else "-"
        status = "OK" if r["ok"] else _("HATA", "ERROR")
        model = str(r["model"] or _("varsayılan", "default"))
        print(f"{r['name']:<10} {r['adapter']:<8} {model:<22} "
              f"{str(r.get('effort') or '-'):<6} {status:<6} {dur:>7}  {r['detail']}")
    from .conditions import drift, installed_versions, load_verified
    installed, verified = installed_versions(cfg), load_verified()
    print(f"\n{'cli':<8} {_('kurulu', 'installed'):<14} {_('doğrulanmış', 'verified'):<14} {_('durum', 'status')}")
    for cli, ver in installed.items():
        known = (verified.get(cli) or {}).get("version")
        state = (_("tamam", "verified") if ver and ver == known else
                 _("DOĞRULANMADI", "UNVERIFIED") if ver else _("okunamadı", "unavailable"))
        print(f"{cli:<8} {str(ver or '-'):<14} {str(known or '-'):<14} {state}")
    if drift(cfg, installed, verified):
        from .conditions import kaynak_kurulum_notu
        print(_("Sürüm değişti: yalıtım yeni sürümde sınanmadı. theaipanel verify (gerçek testler, kullanım hakkı harcar)",
                "Version drift: isolation is untested on the installed version. "
                "Run theaipanel verify (real tests, uses quota)."))
        print(kaynak_kurulum_notu())
    if any(r["name"] == "holdout*" for r in rows):
        print(_("\n* holdout: bağımsız hakem kurulu ama kapalı; çalışma başına açılır "
                "(theaipanel holdout <calisma> --on)",
                "\n* holdout: installed and disabled. Enable it per work with theaipanel holdout <work> --on."))
    for line in watch_agy_models(cfg):
        print(f"\n{_('agy model takibi', 'agy model watch')}: {line}")
    print(f"\n{_('Ham çıktılar', 'Raw outputs')}: {raw_dir}")
    return all(r["ok"] for r in rows)
