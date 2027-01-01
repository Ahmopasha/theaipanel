from __future__ import annotations

import importlib
import pkgutil

from ..config import ek_env
from .base import Adapter, AdapterInfo, CallResult, call_with_retry
from .fake import FakeAdapter
from .sahte import SahteAdapter


def _discover_adapters() -> dict[str, type[Adapter]]:
    found = {}
    for module_info in pkgutil.iter_modules(__path__, f"{__name__}."):
        module = importlib.import_module(module_info.name)
        for cls in vars(module).values():
            if not isinstance(cls, type) or not issubclass(cls, Adapter) or cls.__module__ != module.__name__:
                continue
            info = cls.__dict__.get("info")
            if isinstance(info, AdapterInfo):
                if info.name in found and found[info.name] is not cls:
                    raise ValueError(f"araç adı birden çok kez tanımlı: {info.name}")
                found[info.name] = cls
    return found


ADAPTERS = _discover_adapters()
_OPTION_KEYS = ("reasoning_effort", "effort", "edit", "max_arg_bytes")


def catalog() -> list[AdapterInfo]:
    """Giriş sorgusu olan CLI'lar önce, demo en sonda."""
    infos = (cls.info for cls in ADAPTERS.values())
    return sorted(infos, key=lambda info: (info.name == "sahte", info.auth_args is None, info.name))


def make_adapter(entry: dict, cfg: dict) -> Adapter:
    """entry: config'teki bir reviewers/editor/reviser kaydı (adapter, model, ...)."""
    kind = entry["adapter"]
    if kind not in ADAPTERS:
        raise ValueError(f"bilinmeyen araç: {kind}")
    cls = ADAPTERS[kind]
    bin_path = cfg["bins"].get(kind)
    if not bin_path and cls.info.bin_name is not None:
        raise ValueError(f"{kind} bulunamadı: PATH'te yok ve config.yaml → bins.{kind} tanımlı değil")
    options = {k: entry[k] for k in _OPTION_KEYS if entry.get(k) is not None}
    options["pass_env"] = ek_env(cfg, kind)
    options.update(cls.config_options(entry, cfg))
    return cls(bin_path, model=entry.get("model"), isolation_root=cfg["isolation_root"], **options)


__all__ = ["Adapter", "AdapterInfo", "CallResult", "call_with_retry", "make_adapter", "FakeAdapter", "SahteAdapter",
           "ADAPTERS", "catalog"]
