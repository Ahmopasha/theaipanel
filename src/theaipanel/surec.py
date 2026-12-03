"""Platforma göre alt süreç grubu ve zaman aşımı yönetimi."""
from __future__ import annotations

import os
import signal
import subprocess


def is_windows() -> bool:
    return os.name == "nt"


def is_windows_batch(bin_path: str | None) -> bool:
    return is_windows() and bool(bin_path) and bin_path.rstrip(" .").lower().endswith((".bat", ".cmd"))


def default_max_arg_bytes() -> int:
    # Windows'un 32 767 karakterlik komut satırında diğer argümanlara pay bırakılır. Linux'ta tek argüman
    # MAX_ARG_STRLEN (32 sayfa, 4 KiB sayfada 128 KiB) ile sınırlı; macOS'ta yalnızca toplam ARG_MAX (~1 MB) var.
    if is_windows():
        return 30_000
    import sys
    return 120_000 if sys.platform.startswith("linux") else 700_000


def popen_kwargs() -> dict[str, bool | int]:
    if is_windows():
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _wait(proc: subprocess.Popen) -> None:
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def kill_tree(proc: subprocess.Popen) -> None:
    if is_windows():
        _kill_windows_tree(proc)
        return

    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    _wait(proc)
    # Lider SIGTERM ile çıksa bile grupta sinyali yok sayan alt süreçler kalabilir.
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    _wait(proc)


def _kill_windows_tree(proc: subprocess.Popen) -> None:
    try:
        proc.send_signal(signal.CTRL_BREAK_EVENT)
    except OSError:
        pass  # Konsol yoksa ya da süreç çıkmışsa sinyal gönderilemeyebilir.
    _wait(proc)
    if proc.poll() is not None:
        return  # Lider çıkmışsa PID başka bir sürece verilmiş olabilir.
    try:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       shell=False, timeout=5, check=True)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        # taskkill başarısız olursa en azından hâlâ çalışan lideri durdur.
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
    _wait(proc)
