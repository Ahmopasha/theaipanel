"""Çalışma klasörünü git ile sürümleme (isteğe bağlı; config → git_commit: true).

Yalnızca çalışma klasörü bir git deposunun içindeyse ve kullanıcı açtıysa commit edilir;
yalnızca verilen yol commit'lenir. Varsayılan kapalı.
"""
from __future__ import annotations

import pathlib
import subprocess

ENABLED = False   # komut satırı config → git_commit ile açar


def commit_path(path: pathlib.Path, message: str) -> str | None:
    """Yolu ekleyip yalnızca onu commit'ler. Kapalıysa, değişiklik yoksa ya da depo yoksa None."""
    if not ENABLED:
        return None
    path = pathlib.Path(path)
    cwd = path if path.is_dir() else path.parent

    def git(*args):
        from .adapters.base import sirsiz_env
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=sirsiz_env())
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        return None
    git("add", "--", str(path))
    if git("diff", "--cached", "--quiet", "--", str(path)).returncode == 0:
        return None
    res = git("commit", "-q", "-m", message, "--", str(path))
    if res.returncode != 0:
        raise RuntimeError(f"git commit basarisiz: {res.stderr.strip()}")
    return git("rev-parse", "--short", "HEAD").stdout.strip()
