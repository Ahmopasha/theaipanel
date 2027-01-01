"""Model çağırmadan CLI kurulumunu, sürümlerini ve rol hazırlığını denetler."""
from __future__ import annotations

import json
import shutil

from . import conditions
from .adapters import ADAPTERS, AdapterInfo, catalog
from .adapters.base import AUTH_TIMEOUT, _auth_timeout_override, _ek_env_baglami
from .config import ek_env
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
    kullanilan, kullanilmayan = info.anahtarlar(ek_env(cfg, cli))
    # Anahtarla çalışacak araçta kayıtlı girişe bakılmaz: çağrılar onu kullanmaz.
    logged_in = True if path and kullanilan else ADAPTERS[cli].login_status(path) if path and has_auth else None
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
    elif path and kullanilan:
        login_status = translate(f"anahtarla ({', '.join(kullanilan)})", f"with a key ({', '.join(kullanilan)})")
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
        "api_keys": {"used": kullanilan, "unused": kullanilmayan},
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

    vs = report.get("vscode") or {}
    if vs.get("kurulu") or vs.get("eklenti") or vs.get("kayitlar"):
        kaynak = [_(f"eklenti ({e['pazar']}{', ' + str(e['surum']) if e.get('surum') else ''}"
                    f"{'' if e.get('etkin') else ', kapalı'})",
                    f"plugin ({e['pazar']}{', ' + str(e['surum']) if e.get('surum') else ''}"
                    f"{'' if e.get('etkin') else ', disabled'})") for e in vs.get("eklenti") or []]
        kaynak += [f"{k['dosya']} → {k['anahtar']}" for k in vs.get("kayitlar") or [] if "hata" not in k]
        print(f"VS Code | {_('MCP kaynağı', 'MCP source')} {'; '.join(kaynak) or _('yok', 'none')}")

    config = report["config"]
    path = config["path"] or _("yok, ", "missing, ") + config["init_hint"]
    print(f"\n{_('Yapılandırma', 'Configuration')} {path}")
    defined, undefined = _("tanımlı", "defined"), _("tanımlı değil", "not defined")
    editor = defined if config["editor_defined"] else undefined
    reviser = defined if config["reviser_defined"] else undefined
    print(f"{_('Etkin hakem', 'Enabled reviewers')} {config['enabled_reviewers']} | editör {editor} "
          f"| {_('düzeltici', 'reviser')} {reviser} "
          f"| min_reviewers {config['min_reviewers']} | works_dir {config['works_dir']}")
    if report["engeller"]:
        print("\n" + _("Engeller (bunlar giderilmeden inceleme başlamaz):",
                       "Blockers (a review cannot start until these are fixed):"))
        for satir in report["engeller"]:
            print(f"  - {satir}")
    if report["uyarilar"]:
        print("\n" + _("Uyarılar (inceleme başlar ama bilmeniz gerekir):",
                       "Warnings (a review can start, but you should know):"))
        for satir in report["uyarilar"]:
            print(f"  - {satir}")
    if not report["engeller"] and not report["uyarilar"]:
        print("\n" + _("Engel ya da uyarı yok.", "No blockers or warnings."))
    print("\n" + _("Sonraki adım: ", "Next step: ") + report["sonraki"])


def _sonraki(cfg: dict, entries: list, engeller: list[str], translate) -> str:
    """Kullanıcının şimdi çalıştıracağı tek komut."""
    if not cfg.get("_config_path") and not entries:
        return translate("theaipanel setup (kurulu araçlarınızla rolleri kurar; denemek için: theaipanel init --fake)",
                         "theaipanel setup (sets up roles with your installed tools; to try it: theaipanel init --fake)")
    if not entries:
        return translate("theaipanel setup (rolleri kurar)", "theaipanel setup (sets up the roles)")
    if engeller:
        return translate("yukarıdaki engelleri giderin, sonra yeniden: theaipanel doctor",
                         "fix the blockers above, then run again: theaipanel doctor")
    return translate("theaipanel preflight (her role kısa bir deneme isteği gönderir), sonra theaipanel ui",
                     "theaipanel preflight (sends each role a short test request), then theaipanel ui")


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
    env_token = _ek_env_baglami.set({info.name: ek_env(cfg, info.name) for info in infos})
    try:
        clis = {
            info.name: _inspect_cli(
                info, bins, roles.get(info.name, []), (verified.get(info.name) or {}).get("version"), translate, cfg
            )
            for info in infos if info.bin_name is not None or info.yerlesik
        }
    finally:
        _auth_timeout_override.reset(timeout_token)
        _ek_env_baglami.reset(env_token)
    unknown = roles.keys() - ADAPTERS.keys()
    # Engeller: inceleme başlayamaz (rolün aracı yok, kurulu değil, giriş yok).
    # Uyarılar: inceleme başlar; kullanıcı bilmeli (adres, sürüm, genel talimat dosyası, eski ayar).
    engeller = [translate(f"bilinmeyen araç {adapter or 'yok'} | roller {', '.join(names)}",
                          f"unknown adapter {adapter or 'none'} | roles {', '.join(names)}")
                for adapter, names in roles.items() if adapter in unknown]
    warnings = []
    for cli, row in clis.items():
        if not row["roles"]:
            continue
        rol_eki = f" | {translate('roller', 'roles')} {', '.join(row['roles'])}"
        engeller += [f"{cli}: {p}{rol_eki}" for p in row["problems"]]
        if not row["installed"] and not row["problems"]:
            engeller.append(translate(f"{cli} kurulu değil", f"{cli} is not installed")
                            + (f" ({row['install_url']})" if row["install_url"] else "") + rol_eki)
        elif row["installed"] and row["logged_in"] is False and not row["problems"]:
            engeller.append(translate(f"{cli}: giriş yapılmamış ({cli} komutunu bir kez açıp giriş yapın)",
                                      f"{cli}: signed out (open {cli} once and sign in)") + rol_eki)
        ep = row["endpoint"]
        if ep and row["roles"] and "." not in ep["env"]:
            warnings.append(translate(
                f"{cli}: {ep['env']} tanımlı; metin varsayılan sağlayıcıya değil {ep['host']} adresine gider "
                f"| roller {', '.join(row['roles'])}",
                f"{cli}: {ep['env']} is set; text goes to {ep['host']}, not the default provider "
                f"| roles {', '.join(row['roles'])}"))
        anahtarlar = row["api_keys"]
        if anahtarlar["used"]:
            adlar = ", ".join(anahtarlar["used"])
            warnings.append(translate(
                f"{cli}: çağrılar aboneliğinizle değil {adlar} anahtarıyla yapılır ve o anahtardan ücretlendirilir "
                f"(yapılandırmada pass_env){rol_eki}",
                f"{cli}: calls use the {adlar} key, not your subscription, and are billed to that key "
                f"(pass_env in the configuration){rol_eki}"))
        if anahtarlar["unused"]:
            adlar = ", ".join(anahtarlar["unused"])
            warnings.append(translate(
                f"{cli}: {adlar} tanımlı ama kullanılmaz; çağrılar CLI girişinizle (aboneliğinizle) yapılır. Anahtarla "
                f"çalışmak isterseniz yapılandırmaya yazın: pass_env: {{{cli}: [{adlar}]}}{rol_eki}",
                f"{cli}: {adlar} is set but not used; calls use your CLI sign-in (your subscription). To use the key, "
                f"add to the configuration: pass_env: {{{cli}: [{adlar}]}}{rol_eki}"))
    if (clis.get("codex") or {}).get("roles"):
        import os

        from .adapters.codex import ev_ayrilabilir, genel_talimat
        yol = genel_talimat()
        # Çağrılar boş bir Codex klasörüyle yapılınca bu dosya gitmez; yapılamıyorsa her çağrıya eklenir.
        if yol is not None and not ev_ayrilabilir():
            warnings.append(translate(
                f"codex: {yol} her hakem ve düzeltici çağrısına eklenir ve OpenAI'a gider. Codex girişi bir dosyada "
                f"durmadığı ya da bağlantı kurulamadığı için panel onu ayıramıyor. Panelle kullanırken kaldırın ya da "
                f"boşaltın.",
                f"codex: {yol} is added to every reviewer and reviser call and goes to OpenAI. The panel cannot keep it "
                f"out because the Codex sign-in is not stored in a file or a link could not be made. Remove or empty it "
                f"while using the panel."))
        if os.environ.get("OPENAI_BASE_URL", "").strip():
            warnings.append(translate(
                "codex: OPENAI_BASE_URL tanımlı ama Codex onu kullanmaz; metin o adrese değil OpenAI'a gider.",
                "codex: OPENAI_BASE_URL is set but Codex does not use it; text goes to OpenAI, not to that address."))
    raw_minimum = cfg.get("min_reviewers")
    try:
        minimum = 1 if raw_minimum is None else int(raw_minimum)
    except (ValueError, TypeError, OverflowError):
        minimum = 1
        warnings.append(translate(f"min_reviewers sayi değil: {raw_minimum}",
                                  f"min_reviewers is not a number: {raw_minimum}"))
    if minimum > len(reviewers):   # inceleme başlar; her turda eksik hakemle sürdürmek için onay istenir
        warnings.append(translate(f"min_reviewers ({minimum}) etkin hakem sayısından ({len(reviewers)}) büyük.",
                                  f"min_reviewers ({minimum}) exceeds the enabled reviewer count ({len(reviewers)})."))
    eski = [k for k in ("ui_language", "report_language") if k in cfg]
    if eski:
        warnings.append(translate(f"{', '.join(eski)} artık kullanılmıyor: panel her zaman Türkçe. Bu satırı "
                                  f"yapılandırmadan silebilirsiniz.",
                                  f"{', '.join(eski)} is no longer used: the panel is always Turkish."))
    # VS Code: aynı programın eklentiyle ve elle (farklı adlarla) kayıtlı olması araçları ikiler.
    from . import vscode
    vs = vscode.durum("theaipanel")
    warnings += vs["uyarilar"]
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
        "vscode": vs,
        "sahte": {"roles": roles["sahte"],
                  "status": translate("sahte (demo), kurulum gerekmez", "fake (demo), no installation required")}
        if "sahte" in roles else None,
        # warnings: eski alan (bütün satırlar, engeller önce); engeller/uyarilar/sonraki ayrık.
        "warnings": engeller + warnings,
        "engeller": engeller,
        "uyarilar": warnings,
        "sonraki": _sonraki(cfg, entries, engeller, translate),
    }
    if as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        _print_report(report)

    if not entries:
        return 2
    if engeller or any(row["roles"] and (not row["installed"] or row["logged_in"] is False) for row in clis.values()):
        return 1
    return 0
