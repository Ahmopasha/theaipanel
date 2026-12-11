"""Model çağırmadan CLI kurulumunu, sürümlerini ve rol hazırlığını denetler."""
from __future__ import annotations

import json
import shutil
import subprocess  # Doctor testleri zaman aşımı istisnasına buradan erişir.

from . import conditions
from .adapters import ADAPTERS, AdapterInfo, catalog
from .adapters.base import AUTH_TIMEOUT, _auth_timeout_override
from .dil import _


def _inspect_cli(info: AdapterInfo, bins: dict, roles: list[str], verified_version: str | None, translate=_,
                 cfg: dict | None = None) -> dict:
    cli = info.name
    default_command = info.bin_name
    command = bins.get(cli, default_command)
    if info.yerlesik:
        path = "yerlesik" if ADAPTERS[cli].kurulu_mu() else None
    else:
        path = shutil.which(command) if command else None
    version = None if info.yerlesik else conditions.cli_version(path)
    if info.yerlesik:
        version_status = translate("CLI yok, doğrudan API", "no CLI, direct API")
    elif verified_version is None:
        version_status = translate("hiç doğrulanmadı", "never verified")
    elif version is None:
        version_status = translate("bilinmiyor", "unknown")
    else:
        version_status = translate("aynı", "matches") if version == verified_version else translate("farklı", "differs")

    has_auth = info.auth_args is not None
    logged_in = ADAPTERS[cli].login_status(path) if path and has_auth else None
    durum = ADAPTERS[cli].config_status(cfg or {})
    if info.yerlesik and path is None and durum and durum.get("ready"):
        path = "yerlesik"                    # program bu bilgisayarda bulunamadı ama servisi yanıt veriyor
    problems = []
    if durum is not None:                    # giriş yerine yapılandırma + ortam değişkeni
        logged_in, problems = durum["ready"], durum["problems"]
        if not logged_in:
            login_status = translate("hazır değil", "not ready")
        elif durum.get("api_key_env"):
            login_status = translate(f"hazır ({durum['api_key_env']} tanımlı)", f"ready ({durum['api_key_env']} is set)")
        else:
            login_status = translate("hazır", "ready")
    elif logged_in is None:
        login_status = translate("bilinmiyor", "unknown")
        if not has_auth:
            login_status += translate(" (theaipanel preflight ile denetleyin)", " (check with theaipanel preflight)")
    else:
        login_status = translate("giriş yapılmış", "signed in") if logged_in else translate("giriş yapılmamış", "signed out")

    return {
        "installed": path is not None,
        "path": path or (command if command != default_command else None),
        "version": version,
        "verified_version": verified_version,
        "version_status": version_status,
        "logged_in": logged_in,
        "login_status": login_status,
        "roles": roles,
        "install_url": info.install_url if not path and roles else None,
        "endpoint": ADAPTERS[cli].configured_endpoint(cfg or {}),
        "problems": problems,
    }


def _print_report(report: dict) -> None:
    for cli, row in report["clis"].items():
        installed = _("kurulu", "installed") if row["installed"] else _("kurulu değil", "not installed")
        roles = ", ".join(row["roles"]) or _("yok", "none")
        version = row["version"] or _("bilinmiyor", "unknown")
        if row["path"] == "yerlesik":                  # CLI değil: sürüm sorulmaz
            surum = row["version_status"]
        else:
            surum = (f"{_('ikili', 'binary')} {row['path'] or '-'} | {_('sürüm', 'version')} {version} "
                     f"({row['version_status']}, {_('doğrulanmış', 'verified')} {row['verified_version'] or '-'})")
        line = f"{cli} | {installed} | {surum} | {row['login_status']} | {_('roller', 'roles')} {roles}"
        if row["install_url"]:
            line += f" | {_('kurulum', 'install')} {row['install_url']}"
        if row.get("endpoint"):
            line += f" | {_('adres', 'endpoint')} {row['endpoint']['host']} ({row['endpoint']['env']})"
        print(line)
    if report["sahte"]:
        demo = report["sahte"]
        print(f"{demo['status']} | {_('roller', 'roles')} {', '.join(demo['roles'])}")

    config = report["config"]
    path = config["path"] or _("yok, ", "missing, ") + config["init_hint"]
    print(f"\n{_('Yapılandırma', 'Configuration')} {path}")
    defined, undefined = _("tanımlı", "defined"), _("tanımlı değil", "not defined")
    editor = defined if config["editor_defined"] else undefined
    reviser = defined if config["reviser_defined"] else undefined
    print(f"{_('Etkin hakem', 'Enabled reviewers')} {config['enabled_reviewers']} | editör {editor} "
          f"| {_('düzeltici', 'reviser')} {reviser} "
          f"| min_reviewers {config['min_reviewers']} | works_dir {config['works_dir']}")
    for warning in report["warnings"]:
        print(f"{_('UYARI', 'WARNING')} | {warning}")


def run_doctor(cfg: dict, *, as_json: bool = False) -> int:
    # JSON'un mevcut değerleri arayüz dilinden bağımsız kalır.
    translate = (lambda tr, en: tr) if as_json else _
    infos = catalog()
    reviewers = [r for r in cfg.get("reviewers") or [] if r.get("enabled")]
    entries = [(r.get("id") or f"hakem-{r.get('adapter') or 'yok'}", r) for r in reviewers]
    entries += [(role, cfg[role]) for role in ("editor", "reviser") if cfg.get(role)]
    # Tanımlı son sınav hakemi çalışma bazında açılabilir.
    holdout = cfg.get("holdout") or {}
    if holdout.get("adapter"):
        entries.append(("holdout", holdout))
    roles = {}
    for name, entry in entries:
        roles.setdefault(entry.get("adapter"), []).append(name)

    verified = conditions.load_verified()
    bins = cfg.get("bins") or {}
    # Doctor'ın zaman aşımı ayarını bu koşudaki giriş sorgularına uygula.
    timeout_token = _auth_timeout_override.set(AUTH_TIMEOUT)
    try:
        clis = {
            info.name: _inspect_cli(
                info, bins, roles.get(info.name, []), (verified.get(info.name) or {}).get("version"), translate, cfg
            )
            for info in infos if info.bin_name is not None or info.yerlesik
        }
    finally:
        _auth_timeout_override.reset(timeout_token)
    unknown = roles.keys() - ADAPTERS.keys()
    warnings = [translate(f"bilinmeyen araç {adapter or 'yok'} | roller {', '.join(names)}",
                          f"unknown adapter {adapter or 'none'} | roles {', '.join(names)}")
                for adapter, names in roles.items() if adapter in unknown]
    for cli, row in clis.items():
        if row["roles"]:
            warnings += [f"{cli}: {p} | {translate('roller', 'roles')} {', '.join(row['roles'])}" for p in row["problems"]]
        ep = row["endpoint"]
        if ep and row["roles"] and "." not in ep["env"]:
            warnings.append(translate(
                f"{cli}: {ep['env']} tanımlı; metin varsayılan sağlayıcıya değil {ep['host']} adresine gider "
                f"| roller {', '.join(row['roles'])}",
                f"{cli}: {ep['env']} is set; text goes to {ep['host']}, not the default provider "
                f"| roles {', '.join(row['roles'])}"))
    codex_satiri = clis.get("codex") or {}
    if codex_satiri.get("roles"):
        # Codex, CODEX_HOME'daki genel AGENTS.md'yi (kullanıcının kendi talimatları) her çağrıya ekleyebilir.
        import os
        import pathlib
        ev = pathlib.Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser()
        for ad in ("AGENTS.override.md", "AGENTS.md"):
            yol = ev / ad
            try:
                dolu = yol.is_file() and bool(yol.read_bytes().strip())
            except OSError:
                dolu = False
            if dolu:
                warnings.append(translate(
                    f"codex: {yol} var; Codex bu genel talimatları hakem ve düzeltici çağrılarına da ekleyebilir "
                    f"(içerik sağlayıcıya gider, yalıtımı zayıflatır). Panelle kullanırken kaldırın ya da boşaltın.",
                    f"codex: {yol} exists; Codex may add these global instructions to reviewer and reviser calls "
                    f"(the content goes to the provider and weakens isolation). Remove or empty it while using the "
                    f"panel."))
    raw_minimum = cfg.get("min_reviewers")
    try:
        minimum = 1 if raw_minimum is None else int(raw_minimum)
    except (ValueError, TypeError, OverflowError):
        minimum = 1
        warnings.append(translate(f"min_reviewers sayi değil: {raw_minimum}",
                                  f"min_reviewers is not a number: {raw_minimum}"))
    if minimum > len(reviewers):
        warnings.append(translate(f"min_reviewers ({minimum}) etkin hakem sayısından ({len(reviewers)}) büyük.",
                                  f"min_reviewers ({minimum}) exceeds the enabled reviewer count ({len(reviewers)})."))
    eski = [k for k in ("ui_language", "report_language") if k in cfg]
    if eski:
        warnings.append(translate(f"{', '.join(eski)} artık kullanılmıyor: panel her zaman Türkçe. Bu satırı "
                                  f"yapılandırmadan silebilirsiniz.",
                                  f"{', '.join(eski)} is no longer used: the panel is always Turkish."))
    config_path = cfg.get("_config_path")
    report = {
        "clis": clis,
        "config": {
            "path": config_path,
            "init_hint": None if config_path else "theaipanel init",
            "enabled_reviewers": len(reviewers),
            "editor_defined": bool(cfg.get("editor")),
            "reviser_defined": bool(cfg.get("reviser")),
            "min_reviewers": minimum,
            "works_dir": cfg.get("works_dir") or "-",
        },
        "sahte": {"roles": roles["sahte"],
                  "status": translate("sahte (demo), kurulum gerekmez", "fake (demo), no installation required")}
        if "sahte" in roles else None,
        "warnings": warnings,
    }
    if as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        _print_report(report)

    if not entries:
        return 2
    if unknown or any(row["roles"] and (not row["installed"] or row["logged_in"] is False) for row in clis.values()):
        return 1
    return 0
