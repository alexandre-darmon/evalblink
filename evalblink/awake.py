"""Keep the machine from idle-sleeping while a run calls models.

A long benchmark (a local model on a laptop) must not stop halfway because the
machine went to sleep. :func:`keep_awake` holds an idle-sleep inhibitor for the
duration of a ``with`` block:

- macOS: ``caffeinate -i -w <pid>`` (``-w`` ends it with this process, even
  one that crashes or exits through ``os._exit``);
- Windows: ``SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)``
  (reset by the system when the process ends);
- Linux: ``systemd-inhibit --what=idle:sleep … tail --pid=<pid> -f /dev/null``
  when both programs exist, else nothing.

It prevents *idle* sleep only: closing a laptop's lid still sleeps it. It never
fails a run: an inhibitor that can't start is at most a dim note.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys

# Windows execution-state flags (winbase.h).
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

WHY = "evalblink is running a benchmark"

_held = None  # the active inhibitor's release function, or None


def _command(pid: int) -> list[str] | None:
    """The inhibitor process to start on this platform, or ``None``."""
    if sys.platform == "darwin":
        if shutil.which("caffeinate"):
            return ["caffeinate", "-i", "-w", str(pid)]
        return None
    if sys.platform.startswith("linux"):
        if shutil.which("systemd-inhibit") and shutil.which("tail"):
            return [
                "systemd-inhibit",
                "--what=idle:sleep",
                f"--why={WHY}",
                "--who=evalblink",
                "--mode=block",
                "tail",
                f"--pid={pid}",
                "-f",
                "/dev/null",
            ]
    return None


def _start_process(command):
    proc = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        # Its own process group: a Ctrl-C reaches evalblink, which releases it.
        start_new_session=True,
    )

    def release():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    return release


def _start_windows():
    import ctypes

    set_state = ctypes.windll.kernel32.SetThreadExecutionState
    if not set_state(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
        raise OSError("SetThreadExecutionState failed")

    def release():
        set_state(ES_CONTINUOUS)

    return release


def acquire() -> str | None:
    """Start inhibiting idle sleep. ``None`` when it started (or nothing on this
    platform can), else a one-line reason it couldn't."""
    global _held
    if _held is not None:
        return None
    try:
        if sys.platform == "win32":
            _held = _start_windows()
        else:
            command = _command(os.getpid())
            if command is not None:
                _held = _start_process(command)
    except (OSError, AttributeError, ValueError) as exc:
        return f"could not keep the machine awake ({exc})"
    return None


def release() -> None:
    """Let the machine sleep again. Safe to call twice, or with nothing held."""
    global _held
    held, _held = _held, None
    if held is not None:
        with contextlib.suppress(OSError, AttributeError, ValueError):
            held()


def active() -> bool:
    """Whether an inhibitor is held."""
    return _held is not None


@contextlib.contextmanager
def keep_awake(enabled: bool = True, console=None):
    """Hold an idle-sleep inhibitor for the block (when ``enabled``); released on
    every way out: normal end, exception, ``sys.exit`` or Ctrl-C."""
    if not enabled:
        yield
        return
    problem = acquire()
    if problem and console is not None:
        console.print(f"·  {problem}; idle sleep may pause the run.", style="dim")
    try:
        yield
    finally:
        release()
