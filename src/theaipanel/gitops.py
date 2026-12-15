"""Çalışma klasörünü git ile sürümleme (isteğe bağlı; config → git_commit: true).

Yalnızca çalışma klasörü bir git deposunun içindeyse ve kullanıcı açtıysa commit edilir;
yalnızca verilen yol commit'lenir. Varsayılan kapalı.
"""
from __future__ import annotations

import pathlib
import subprocess

from .dil import _

GIT_SURESI = 60   # saniye


def commit_path(path: pathlib.Path, message: str) -> str | None:
    """Yolu ekleyip yalnızca onu commit'ler. Kapalıysa, değişiklik yoksa ya da depo yoksa None."""
    from .uygulama import aktif
    if not aktif().git_commit:          # config → git_commit (uygulama bağlamı)
        return None
    path = pathlib.Path(path)
    cwd = path if path.is_dir() else path.parent

    def git(*args):
        from .adapters.base import sirsiz_env
        try:   # takılan git (ör. kilitli depo, parola soran kanca) panelin işini sonsuza dek bekletmez
            return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=sirsiz_env(),
                                  timeout=GIT_SURESI, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise RuntimeError(_(f"git {args[0]} {GIT_SURESI} saniyede bitmedi",
                                 f"git {args[0]} did not finish in {GIT_SURESI} seconds")) from None
        except OSError:
            return subprocess.CompletedProcess(args, 127, "", "")
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        return None
    git("add", "--", str(path))
    if git("diff", "--cached", "--quiet", "--", str(path)).returncode == 0:
        return None
    res = git("commit", "-q", "-m", message, "--", str(path))
    if res.returncode != 0:
        raise RuntimeError(_(f"git commit başarısız: {res.stderr.strip()}", f"git commit failed: {res.stderr.strip()}"))
    return git("rev-parse", "--short", "HEAD").stdout.strip()
