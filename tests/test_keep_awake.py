"""Keeping the machine awake during a run (``awake``), offline: the inhibitor
processes and Windows' ``SetThreadExecutionState`` are faked."""

from __future__ import annotations

import subprocess
import sys
import types
from typing import ClassVar

import httpx
import pytest
import yaml

from evalblink import awake, main, runner
from evalblink.validator import validate

# The real functions: conftest replaces them with no-ops for every test.
REAL_COMMAND = awake._command
REAL_START_WINDOWS = awake._start_windows


class FakeProc:
    """A ``subprocess.Popen`` stand-in that records how it was ended."""

    started: ClassVar[list] = []

    def __init__(self, command, **kwargs):
        self.command = command
        self.kwargs = kwargs
        self.returncode = None
        self.terminated = self.killed = False
        self.hang = False
        FakeProc.started.append(self)

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        if not self.hang:
            self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9

    def wait(self, timeout=None):
        if self.returncode is None:
            raise subprocess.TimeoutExpired(self.command, timeout)
        return self.returncode


@pytest.fixture
def procs(monkeypatch):
    """``caffeinate`` as on a Mac, with a fake ``Popen``: returns the started
    processes."""
    FakeProc.started = []
    monkeypatch.setattr(awake, "_command", REAL_COMMAND)
    monkeypatch.setattr(awake.sys, "platform", "darwin")
    monkeypatch.setattr(awake.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(awake.subprocess, "Popen", FakeProc)
    return FakeProc.started


# ── the inhibitor per platform ───────────────────────────────────────────────


def test_macos_runs_caffeinate_tied_to_our_pid(monkeypatch):
    monkeypatch.setattr(awake.sys, "platform", "darwin")
    monkeypatch.setattr(awake.shutil, "which", lambda name: "/usr/bin/caffeinate")
    assert REAL_COMMAND(4242) == ["caffeinate", "-i", "-w", "4242"]


def test_linux_runs_systemd_inhibit_when_available(monkeypatch):
    monkeypatch.setattr(awake.sys, "platform", "linux")
    monkeypatch.setattr(awake.shutil, "which", lambda name: f"/usr/bin/{name}")
    command = REAL_COMMAND(7)
    # Idle only: `sleep` would also block a suspend the user asks for.
    assert command[:2] == ["systemd-inhibit", "--what=idle"]
    assert command[-4:] == ["tail", "--pid=7", "-f", "/dev/null"]


@pytest.mark.parametrize("platform", ["darwin", "linux", "freebsd14"])
def test_nothing_to_run_without_the_program(monkeypatch, platform):
    monkeypatch.setattr(awake.sys, "platform", platform)
    monkeypatch.setattr(awake.shutil, "which", lambda name: None)
    assert REAL_COMMAND(7) is None
    monkeypatch.setattr(awake, "_command", REAL_COMMAND)
    assert awake.acquire() is None  # nothing to say: it just doesn't apply
    assert not awake.active()


def test_windows_sets_and_resets_the_execution_state(monkeypatch):
    states = []

    def set_state(flags):
        states.append(flags)
        return 0x80000000  # the previous state: success

    kernel32 = types.SimpleNamespace(SetThreadExecutionState=set_state)
    fake = types.SimpleNamespace(windll=types.SimpleNamespace(kernel32=kernel32))
    monkeypatch.setitem(sys.modules, "ctypes", fake)
    monkeypatch.setattr(awake.sys, "platform", "win32")
    monkeypatch.setattr(awake, "_start_windows", REAL_START_WINDOWS)
    with awake.keep_awake():
        assert awake.active()
        assert states == [awake.ES_CONTINUOUS | awake.ES_SYSTEM_REQUIRED]
    assert states[-1] == awake.ES_CONTINUOUS
    assert not awake.active()


def test_windows_failure_is_a_note_not_an_error(monkeypatch):
    kernel32 = types.SimpleNamespace(SetThreadExecutionState=lambda flags: 0)
    fake = types.SimpleNamespace(windll=types.SimpleNamespace(kernel32=kernel32))
    monkeypatch.setitem(sys.modules, "ctypes", fake)
    monkeypatch.setattr(awake.sys, "platform", "win32")
    monkeypatch.setattr(awake, "_start_windows", REAL_START_WINDOWS)
    assert "could not keep the machine awake" in awake.acquire()
    assert not awake.active()


# ── acquire / release ────────────────────────────────────────────────────────


def test_the_process_is_detached_and_ended_on_release(procs):
    with awake.keep_awake():
        [proc] = procs
        assert proc.command[0] == "caffeinate"
        # Its own session: a Ctrl-C reaches evalblink, which ends it.
        assert proc.kwargs["start_new_session"] is True
        assert proc.kwargs["stdout"] is subprocess.DEVNULL
        assert not proc.terminated
    assert proc.terminated and not proc.killed


def test_a_process_that_ignores_terminate_is_killed(procs):
    with awake.keep_awake():
        procs[0].hang = True
    assert procs[0].terminated and procs[0].killed


def test_a_process_already_gone_is_left_alone(procs):
    with awake.keep_awake():
        procs[0].returncode = 1  # e.g. systemd-inhibit refused
    assert not procs[0].terminated


def test_release_twice_and_acquire_twice_are_harmless(procs):
    assert awake.acquire() is None and awake.acquire() is None
    assert len(procs) == 1
    awake.release()
    awake.release()
    assert procs[0].terminated


@pytest.mark.parametrize(
    "exc", [RuntimeError("boom"), SystemExit(1), KeyboardInterrupt()]
)
def test_released_on_every_way_out(procs, exc):
    with pytest.raises(type(exc)), awake.keep_awake():
        raise exc
    assert procs[0].terminated and not awake.active()


def test_disabled_starts_nothing(procs):
    with awake.keep_awake(enabled=False):
        assert not awake.active()
    assert procs == []


def test_a_program_that_cannot_start_is_a_dim_note(monkeypatch, procs):
    def broken(*a, **k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(awake.subprocess, "Popen", broken)
    printed = []
    console = types.SimpleNamespace(print=lambda text, **kw: printed.append((text, kw)))
    ran = False
    with awake.keep_awake(True, console):
        ran = True
    assert ran
    [(text, kw)] = printed
    assert "could not keep the machine awake" in text and kw == {"style": "dim"}


# ── the CLI ──────────────────────────────────────────────────────────────────


def _config(tmp_path, **overrides):
    cfg = {
        "name": "Awake",
        "models": ["m/a"],
        "concurrency": 1,
        "prompts": [{"id": "v1", "template": "Q: {{ q }}"}],
        "test_cases": [
            {
                "id": "c1",
                "evaluation": "exact_match",
                "expected_output": "yes",
                "variables": {"q": "1"},
            }
        ],
    }
    cfg.update(overrides)
    path = tmp_path / "bench.yaml"
    path.write_text(yaml.dump(cfg))
    return path


def _ok(content="yes"):
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "cost": 0.0},
        },
    )


@pytest.fixture
def cli(monkeypatch, tmp_path, procs):
    """Run from ``tmp_path`` with a key and a fake ``post`` that records whether
    the machine was kept awake during each call."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(main.cache, "get", lambda key: None)
    monkeypatch.setattr(main.cache, "set", lambda key, value: None)
    awake_during = []

    def post(self, **kwargs):
        awake_during.append(awake.active())
        return _ok()

    monkeypatch.setattr(httpx.Client, "post", post)

    def run(*argv):
        with pytest.raises(SystemExit) as exc:
            main.main(list(argv))
        return exc.value.code

    run.awake_during = awake_during
    return run


def test_run_keeps_the_machine_awake_while_calling_models(cli, procs, tmp_path):
    assert cli("run", str(_config(tmp_path))) == 0
    assert cli.awake_during == [True]
    [proc] = procs
    assert proc.command[:3] == ["caffeinate", "-i", "-w"]
    assert proc.terminated and not awake.active()


def test_run_no_keep_awake(cli, procs, tmp_path):
    assert cli("run", str(_config(tmp_path)), "--no-keep-awake") == 0
    assert cli.awake_during == [False] and procs == []


def test_config_keep_awake_false(cli, procs, tmp_path):
    assert cli("run", str(_config(tmp_path, keep_awake=False))) == 0
    assert cli.awake_during == [False] and procs == []


def test_dry_run_does_not_keep_awake(cli, procs, tmp_path, monkeypatch):
    monkeypatch.setattr(main.openrouter, "fetch_models", lambda *a, **k: {})
    cli("run", str(_config(tmp_path)), "--dry-run")
    assert procs == []


def test_released_when_the_run_fails(cli, procs, tmp_path, monkeypatch):
    def crash(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(runner, "run", crash)
    with pytest.raises(RuntimeError):
        main.main(["run", str(_config(tmp_path))])
    assert procs[0].terminated and not awake.active()


def test_released_before_ctrl_c_exits(cli, procs, tmp_path, monkeypatch):
    def interrupted(*a, **k):
        assert awake.active()
        raise KeyboardInterrupt

    class Exited(Exception):
        pass

    def os_exit(code):
        assert not awake.active()  # released before the process ends
        raise Exited(code)

    monkeypatch.setattr(runner, "run", interrupted)
    monkeypatch.setattr(main.os, "_exit", os_exit)
    with pytest.raises(Exited):
        main.main(["run", str(_config(tmp_path))])
    assert procs[0].terminated


def test_released_before_ctrl_c_during_the_advisor(cli, procs, monkeypatch):
    class Exited(Exception):
        pass

    def os_exit(code):
        assert not awake.active()
        raise Exited(code)

    def ask(*a, **k):
        assert awake.active()
        raise KeyboardInterrupt

    monkeypatch.setattr(main, "_ask_after_run", ask)
    monkeypatch.setattr(main.os, "_exit", os_exit)
    with pytest.raises(Exited), awake.keep_awake():
        main._auto_reco("x.json", {}, None, True, None, "bench.yaml")


def test_advanced_reco_keeps_the_machine_awake(cli, procs, tmp_path, monkeypatch):
    monkeypatch.setattr(main.openrouter, "fetch_models", lambda *a, **k: {})
    path = _config(tmp_path, advanced_reco={"model": "m/advisor"})
    # One failed case to advise on.
    monkeypatch.setattr(
        httpx.Client,
        "post",
        lambda self, **kw: (cli.awake_during.append(awake.active()), _ok("no"))[1],
    )
    assert cli("run", str(path), "--no-keep-awake") == 0
    assert procs == []
    assert cli("advanced-reco", str(path)) == 0
    assert cli.awake_during == [False, True]
    assert procs[0].terminated and not awake.active()
    assert cli("advanced-reco", str(path), "--no-keep-awake") == 0
    assert cli.awake_during[-1] is False and len(procs) == 1


@pytest.mark.parametrize("value", ["no", 0, "false"])
def test_validate_rejects_a_keep_awake_that_is_not_a_bool(value):
    config = yaml.safe_load(_config_text())
    config["keep_awake"] = value
    errors, _ = validate(config)
    assert any("keep_awake must be true or false" in e for e in errors)


def test_validate_accepts_keep_awake_false():
    config = yaml.safe_load(_config_text())
    config["keep_awake"] = False
    assert validate(config)[0] == []


def _config_text():
    return """
name: A
models: [m/a]
prompts: [{id: v1, template: "Q"}]
test_cases: [{id: c1, evaluation: exact_match, expected_output: "yes"}]
"""
