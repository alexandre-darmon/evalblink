"""Keep the computer from going to sleep while a run is in progress.

A sleeping computer suspends every program, evalblink included, so nothing can
run *during* sleep: ``keep_awake`` asks the operating system not to go to idle
sleep until the run ends, with the mechanism each system provides:

- macOS: ``caffeinate -i -s -w <pid>`` (idle sleep, and system sleep on AC
  power), which ends by itself when evalblink exits;
- Windows: ``SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)``,
  reset at the end and released by Windows when the process exits;
- Linux: ``systemd-inhibit --what=idle:sleep`` holding ``tail --pid=<pid>``,
  which ends by itself when evalblink exits.

None of this is required: when the mechanism is missing or refused, the context
manager yields the reason and the run goes on as usual. A laptop whose lid is
closed may still sleep, as the system's own settings decide.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys

# How long a helper process gets to fail on start (a refused inhibitor exits at once).
START_CHECK_S = 0.2

# Windows SetThreadExecutionState flags.
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def _helper_command(platform: str, pid: int) -> tuple[list[str] | None, str | None]:
    """The command that holds the computer awake on ``platform``, or why there is
    none: ``(argv, None)`` or ``(None, reason)``."""
    if platform == "darwin":
        exe = shutil.which("caffeinate")
        if not exe:
            return None, "caffeinate was not found"
        return [exe, "-i", "-s", "-w", str(pid)], None
    if platform.startswith("linux"):
        inhibit, tail = shutil.which("systemd-inhibit"), shutil.which("tail")
        if not inhibit:
            return None, "systemd-inhibit was not found (it needs systemd)"
        if not tail:
            return None, "tail was not found"
        return [
            inhibit,
            "--what=idle:sleep",
            "--who=evalblink",
            "--why=evalblink run in progress",
            "--mode=block",
            tail,
            f"--pid={pid}",
            "-f",
            "/dev/null",
        ], None
    return None, f"not supported on this system ({platform})"


@contextlib.contextmanager
def _helper(argv: list[str]):
    """Run ``argv`` for the duration of the block; yield ``None`` or why it failed."""
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        yield f"{os.path.basename(argv[0])} could not start ({exc.strerror or exc})"
        return
    try:
        code = proc.wait(timeout=START_CHECK_S)
    except subprocess.TimeoutExpired:
        code = None  # still holding: the expected case
    if code is not None:
        said = _first_line(proc.stderr.read() if proc.stderr else b"")
        yield f"{os.path.basename(argv[0])} refused (exit code {code}{': ' + said if said else ''})"
        return
    try:
        yield None
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _first_line(data: bytes) -> str:
    """The helper's first line of error output, short and printable."""
    text = data.decode("utf-8", "replace").strip()
    return text.splitlines()[0][:200] if text else ""


def _kernel32():
    """Windows' kernel32 (a seam for tests)."""
    import ctypes

    return ctypes.windll.kernel32


@contextlib.contextmanager
def _windows():
    try:
        kernel32 = _kernel32()
        previous = kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    except (AttributeError, OSError) as exc:
        yield f"SetThreadExecutionState is unavailable ({exc})"
        return
    if not previous:
        yield "Windows refused SetThreadExecutionState"
        return
    try:
        yield None
    finally:
        kernel32.SetThreadExecutionState(ES_CONTINUOUS)


def mechanism(platform: str | None = None) -> str:
    """What holds the computer awake on ``platform`` (default: this one), for messages."""
    platform = platform or sys.platform
    if platform == "darwin":
        return "caffeinate"
    if platform == "win32":
        return "SetThreadExecutionState"
    if platform.startswith("linux"):
        return "systemd-inhibit"
    return platform


@contextlib.contextmanager
def keep_awake(platform: str | None = None):
    """Keep the computer awake for the duration of the block.

    Yields ``None`` when it does, or a one-line reason when it can't (the
    caller warns and carries on)."""
    platform = platform or sys.platform
    if platform == "win32":
        with _windows() as problem:
            yield problem
        return
    argv, problem = _helper_command(platform, os.getpid())
    if argv is None:
        yield problem
        return
    with _helper(argv) as problem:
        yield problem
