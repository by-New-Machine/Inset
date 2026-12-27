"""Bound the lifetime of a command and its helper processes on macOS and Linux."""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
from pathlib import Path


def _tool_environment(env: dict[str, str] | None, cwd: str | None) -> dict[str, str]:
    # POSIX resolves relative PATH entries after changing into the target repository.
    base = os.environ if env is None else env
    excluded = {Path.cwd(), Path(cwd or ".").resolve()}
    search = []
    for entry in os.get_exec_path(base):
        if not os.path.isabs(entry):
            continue
        location = Path(os.path.realpath(entry))
        if location in excluded or location.parts[-2:] == ("node_modules", ".bin"):
            continue
        search.append(entry)
    if not search:
        raise OSError("No trusted executable directory in PATH. Add an absolute tool directory.")
    return {**base, "PATH": os.pathsep.join(search)}


def _signal_group(proc: subprocess.Popen[bytes], sig: int) -> bool:
    # Once reaped, the original leader's PID may refer to a different process.
    if proc.returncode is not None:
        try:
            os.getpgid(proc.pid)
        except ProcessLookupError:
            pass
        else:
            return False
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        return False
    except PermissionError:
        # macOS can return EPERM during exit. Only ESRCH confirms the group is gone.
        if sig != 0:
            raise
    return True


def _stop_group(proc: subprocess.Popen[bytes]) -> None:
    for sig, grace in ((signal.SIGTERM, 0.25), (signal.SIGKILL, 2)):
        if not _signal_group(proc, sig):
            return
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            proc.poll()
            if not _signal_group(proc, 0):
                return
            time.sleep(0.01)
    raise RuntimeError(f"Unable to stop the process group for {proc.args[0]}")


def _exit_on_signal(signum: int, _frame: object) -> None:
    raise SystemExit(128 + signum)


def _communicate(proc: subprocess.Popen[bytes], timeout: float) -> tuple[bytes, bytes]:
    # Default termination bypasses finally, leaving the new session running.
    # Respect custom handlers installed by the caller.
    restore = []
    try:
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGTERM, signal.SIGHUP):
                if signal.getsignal(sig) == signal.SIG_DFL:
                    signal.signal(sig, _exit_on_signal)
                    restore.append(sig)
        return proc.communicate(timeout=timeout)
    finally:
        for sig in restore:
            signal.signal(sig, signal.SIG_DFL)


def run_process(
    command: list[str], *, timeout: float, cwd: str | None = None, env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    with subprocess.Popen(
        command, cwd=cwd, env=_tool_environment(env, cwd), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, start_new_session=True,
    ) as proc:
        try:
            stdout, stderr = _communicate(proc, timeout)
        finally:
            _stop_group(proc)
        return subprocess.CompletedProcess(
            command, proc.returncode, stdout.decode("utf-8", "replace"), stderr.decode("utf-8", "replace"),
        )
