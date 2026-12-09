"""keep_awake: holding the computer awake during a run, per operating system."""

from __future__ import annotations

import io
import subprocess

import httpx
import pytest
import yaml

from evalblink import awake, main
from evalblink.validator import validate

# ── The command per system ───────────────────────────────────────────────────


def _which(found):
    return lambda name: f"/usr/bin/{name}" if name in found else None


def test_macos_uses_caffeinate_tied_to_our_pid(monkeypatch):
    monkeypatch.setattr(awake.shutil, "which", _which({"caffeinate"}))
    argv, problem = awake._helper_command("darwin", 4242)
    assert problem is None
    assert argv == ["/usr/bin/caffeinate", "-i", "-s", "-w", "4242"]


def test_linux_uses_systemd_inhibit_holding_a_tail_on_our_pid(monkeypatch):
    monkeypatch.setattr(awake.shutil, "which", _which({"systemd-inhibit", "tail"}))
    argv, problem = awake._helper_command("linux", 4242)
    assert problem is None
    assert argv[0] == "/usr/bin/systemd-inhibit"
    assert "--what=idle:sleep" in argv and "--mode=block" in argv
    # The held command ends by itself when evalblink exits.
    assert argv[-4:] == ["/usr/bin/tail", "--pid=4242", "-f", "/dev/null"]


@pytest.mark.parametrize(
    "platform, found, reason",
    [
        ("darwin", set(), "caffeinate was not found"),
        ("linux", {"tail"}, "systemd-inhibit was not found"),
        ("linux", {"systemd-inhibit"}, "tail was not found"),
        ("freebsd14", {"caffeinate", "systemd-inhibit", "tail"}, "not supported"),
    ],
)
def test_a_missing_mechanism_is_a_reason_not_a_crash(
    monkeypatch, platform, found, reason
):
    monkeypatch.setattr(awake.shutil, "which", _which(found))
    argv, problem = awake._helper_command(platform, 1)
    assert argv is None and reason in problem


# ── The helper process ───────────────────────────────────────────────────────


class FakeProc:
    def __init__(self, exits_with=None, stderr=b""):
        self.exits_with = exits_with
        self.terminated = False
        self.stderr = io.BytesIO(stderr)

    def wait(self, timeout=None):
        if self.exits_with is not None:
            return self.exits_with
        if self.terminated:
            return -15
        raise subprocess.TimeoutExpired("helper", timeout)

    def terminate(self):
        self.terminated = True

    def kill(self):  # pragma: no cover - only when terminate hangs
        self.terminated = True


def _popen(monkeypatch, proc=None, error=None):
    started = []

    def fake(argv, **kwargs):
        started.append(argv)
        if error:
            raise error
        return proc

    monkeypatch.setattr(awake.subprocess, "Popen", fake)
    return started


def test_the_helper_holds_for_the_block_and_is_stopped_after(monkeypatch):
    monkeypatch.setattr(awake.shutil, "which", _which({"caffeinate"}))
    proc = FakeProc()
    started = _popen(monkeypatch, proc)
    with awake.keep_awake("darwin") as problem:
        assert problem is None
        assert started and not proc.terminated
    assert proc.terminated


def test_a_helper_that_exits_at_once_is_a_reason(monkeypatch):
    monkeypatch.setattr(awake.shutil, "which", _which({"systemd-inhibit", "tail"}))
    _popen(monkeypatch, FakeProc(exits_with=1))
    with awake.keep_awake("linux") as problem:
        assert problem == "systemd-inhibit refused (exit code 1)"


def test_a_refusal_quotes_the_helpers_own_first_line(monkeypatch):
    monkeypatch.setattr(awake.shutil, "which", _which({"systemd-inhibit", "tail"}))
    said = b"Failed to connect to bus: No such file or directory\nmore\n"
    _popen(monkeypatch, FakeProc(exits_with=1, stderr=said))
    with awake.keep_awake("linux") as problem:
        assert problem == (
            "systemd-inhibit refused (exit code 1: Failed to connect to bus:"
            " No such file or directory)"
        )


def test_a_helper_that_cannot_start_is_a_reason(monkeypatch):
    monkeypatch.setattr(awake.shutil, "which", _which({"caffeinate"}))
    _popen(monkeypatch, error=PermissionError(13, "Permission denied"))
    with awake.keep_awake("darwin") as problem:
        assert problem == "caffeinate could not start (Permission denied)"


# ── Windows ──────────────────────────────────────────────────────────────────


class FakeKernel32:
    def __init__(self, previous=1):
        self.previous = previous
        self.calls = []

    def SetThreadExecutionState(self, flags):  # the Windows name
        self.calls.append(flags)
        return self.previous


def test_windows_requires_the_system_until_the_block_ends(monkeypatch):
    kernel32 = FakeKernel32()
    monkeypatch.setattr(awake, "_kernel32", lambda: kernel32)
    with awake.keep_awake("win32") as problem:
        assert problem is None
        assert kernel32.calls == [awake.ES_CONTINUOUS | awake.ES_SYSTEM_REQUIRED]
    assert kernel32.calls[-1] == awake.ES_CONTINUOUS  # back to normal


def test_windows_refusal_is_a_reason(monkeypatch):
    monkeypatch.setattr(awake, "_kernel32", lambda: FakeKernel32(previous=0))
    with awake.keep_awake("win32") as problem:
        assert problem == "Windows refused SetThreadExecutionState"


def test_windows_without_kernel32_is_a_reason(monkeypatch):
    def missing():
        raise AttributeError("module 'ctypes' has no attribute 'windll'")

    monkeypatch.setattr(awake, "_kernel32", missing)
    with awake.keep_awake("win32") as problem:
        assert problem.startswith("SetThreadExecutionState is unavailable")


# ── `run` ────────────────────────────────────────────────────────────────────


def _ok(content):
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "cost": 0.0},
        },
    )


@pytest.fixture
def bench(monkeypatch, tmp_path):
    """A one-case benchmark in ``tmp_path``, the API faked, ``keep_awake`` spied."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(httpx.Client, "post", lambda self, **kw: _ok("yes"))
    held = []

    def install(problem=None, **overrides):
        class Hold:
            def __enter__(self):
                held.append("in")
                return problem

            def __exit__(self, *exc):
                held.append("out")

        monkeypatch.setattr(main.awake, "keep_awake", lambda: Hold())
        cfg = {
            "name": "Awake",
            "models": ["m/a"],
            "prompts": [{"id": "v1", "template": "Q: {{ q }}"}],
            "test_cases": [
                {
                    "id": "c1",
                    "evaluation": "exact_match",
                    "expected_output": "yes",
                    "variables": {"q": "1"},
                }
            ],
            **overrides,
        }
        path = tmp_path / "bench.yaml"
        path.write_text(yaml.dump(cfg))
        return str(path), held

    return install


def _run(argv):
    with pytest.raises(SystemExit) as exc:
        main.main(argv)
    return exc.value.code


def test_run_holds_the_computer_awake_when_the_config_asks(bench, capsys):
    path, held = bench(keep_awake=True)
    assert _run(["run", path, "--no-cache"]) == 0
    assert held == ["in", "out"]
    assert "Keeping the computer awake until the run ends" in capsys.readouterr().err


def test_run_keep_awake_flag_without_the_config_key(bench):
    path, held = bench()
    assert _run(["run", path, "--no-cache", "--keep-awake"]) == 0
    assert held == ["in", "out"]


def test_no_keep_awake_flag_overrides_the_config(bench):
    path, held = bench(keep_awake=True)
    assert _run(["run", path, "--no-cache", "--no-keep-awake"]) == 0
    assert held == []


def test_run_does_not_hold_by_default_nor_on_a_dry_run(bench, monkeypatch):
    path, held = bench()
    assert _run(["run", path, "--no-cache"]) == 0
    monkeypatch.setattr(main, "_fetch_models", lambda **kw: {})
    assert _run(["run", path, "--dry-run", "--keep-awake"]) in (0, 1)
    assert held == []


def test_run_warns_and_goes_on_when_the_computer_cannot_be_held(bench, capsys):
    path, held = bench(problem="caffeinate was not found", keep_awake=True)
    assert _run(["run", path, "--no-cache"]) == 0
    err = capsys.readouterr().err
    assert "⚠  keep_awake: caffeinate was not found. The run goes on" in err
    assert held == ["in", "out"]  # entered and released all the same


# ── validate ─────────────────────────────────────────────────────────────────


def _config(**overrides):
    return {
        "name": "x",
        "models": ["m/a"],
        "prompts": [{"id": "v1", "template": "hi"}],
        "test_cases": [
            {"id": "c", "evaluation": "exact_match", "expected_output": "a"}
        ],
        **overrides,
    }


@pytest.mark.parametrize("value", [True, False, None])
def test_validate_accepts_a_boolean_keep_awake(value):
    errors, _ = validate(_config(keep_awake=value))
    assert errors == []


@pytest.mark.parametrize("value", ["yes", 1, "true"])
def test_validate_rejects_a_non_boolean_keep_awake(value):
    errors, _ = validate(_config(keep_awake=value))
    assert errors == [f"keep_awake must be true or false (got {value!r})"]
