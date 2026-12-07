"""`request_interval`: seconds between two requests to one server.

Most tests run the pacer on a fake clock: ``time.monotonic`` reads it, and the
pacer's ``_wait`` advances it instead of sleeping, so each test records exactly
when every request started.
"""

from __future__ import annotations

import contextlib
import itertools
import threading
import time

import httpx
import pytest

from evalblink import cache, openrouter, providers, runner
from evalblink.openrouter import openrouter_request
from evalblink.validator import validate


@pytest.fixture(autouse=True)
def _fresh_pacers(monkeypatch):
    monkeypatch.setattr(openrouter, "_pacers", {})
    monkeypatch.setattr(openrouter, "_slots", {})


@pytest.fixture
def clock(monkeypatch):
    """A fake clock: ``clock.now``, the waits the pacer made, and the start
    time of each request a :class:`Server` received."""

    class Clock:
        def __init__(self):
            self.now = 0.0
            self.waits = []

    clock = Clock()

    def wait(seconds):
        clock.waits.append(round(seconds, 6))
        clock.now += seconds
        return False

    monkeypatch.setattr(openrouter.time, "monotonic", lambda: clock.now)
    monkeypatch.setattr(openrouter, "_wait", wait)
    return clock


class Server:
    """A fake client whose every request takes ``duration`` seconds on the
    fake clock and records when it started (and its URL)."""

    def __init__(self, clock, body, duration=1.0):
        self.clock, self.body, self.duration = clock, body, duration
        self.starts: list = []
        self.urls: list = []

    def post(self, **kwargs):
        self.starts.append(self.clock.now)
        self.urls.append(kwargs["url"])
        self.clock.now += self.duration
        body = self.body(len(self.starts)) if callable(self.body) else self.body
        return body if isinstance(body, httpx.Response) else _response(body)

    get = post


def _response(body):
    return httpx.Response(200, json=body)


# ── which interval applies ────────────────────────────────────────────────────


def test_the_run_interval_applies_to_every_server():
    assert providers.resolve("m/x", None, 3).request_interval == 3
    assert providers.resolve("ollama:m", None, 3).request_interval == 3
    block = {"custom": {"base_url": "https://gw.example/v1"}}
    assert providers.resolve("custom:m", block, 2.5).request_interval == 2.5


def test_a_provider_interval_replaces_the_run_one():
    block = {
        "ollama": {"request_interval": 10},
        "vllm": {"request_interval": 0},  # this one is not paced
        "lmstudio": {"request_interval": None},  # null: the run's
    }
    assert providers.resolve("ollama:m", block, 3).request_interval == 10
    assert providers.resolve("vllm:m", block, 3).request_interval == 0
    assert providers.resolve("lmstudio:m", block, 3).request_interval == 3
    assert providers.resolve("ollama:m", block, None).request_interval == 10


def test_no_interval_by_default():
    assert providers.resolve("m/x").request_interval == 0
    assert providers.resolve("ollama:m").request_interval == 0


# ── pacing ────────────────────────────────────────────────────────────────────


def test_one_request_at_a_time_pauses_after_each_reply(
    clock, completion, disable_cache
):
    server = Server(clock, completion("ok"), duration=1.0)
    for i in range(3):
        openrouter_request(server, f"q{i}", "ollama:m", request_interval=3)
    # Each request takes 1 s; the next starts 3 s after it ended.
    assert server.starts == [0.0, 4.0, 8.0]
    assert clock.waits == [3.0, 3.0]


def test_no_wait_when_the_interval_has_already_passed(clock, completion, disable_cache):
    server = Server(clock, completion("ok"), duration=1.0)
    openrouter_request(server, "q0", "m/x", request_interval=3)
    clock.now += 10  # scoring, or another server's turn
    openrouter_request(server, "q1", "m/x", request_interval=3)
    assert server.starts == [0.0, 11.0]
    assert clock.waits == []


def test_the_wait_is_not_latency(monkeypatch, completion, disable_cache):
    # Real time: a 0.2 s interval and instant replies.
    monkeypatch.setattr(openrouter, "_wait", lambda s: time.sleep(s) or False)

    class Instant:
        def post(self, **kwargs):
            return _response(completion("ok"))

    openrouter_request(Instant(), "q0", "m/x", request_interval=0.2)
    started = time.perf_counter()
    result = openrouter_request(Instant(), "q1", "m/x", request_interval=0.2)
    assert time.perf_counter() - started >= 0.15  # it did wait
    assert result["latency_s"] < 0.1  # and the wait is not the model's latency


def test_a_cached_reply_never_waits(clock, monkeypatch, completion):
    stored = {}
    monkeypatch.setattr(cache, "get", stored.get)
    monkeypatch.setattr(cache, "set", stored.__setitem__)
    server = Server(clock, completion("ok"))
    openrouter_request(server, "q", "m/x", request_interval=3)
    again = openrouter_request(server, "q", "m/x", request_interval=3)
    assert again["from_cache"] is True
    assert len(server.starts) == 1
    assert clock.waits == []


def test_each_server_has_its_own_interval(clock, completion, disable_cache):
    server = Server(clock, completion("ok"), duration=1.0)
    openrouter_request(server, "q", "ollama:m", request_interval=3)
    openrouter_request(server, "q", "vllm:m", request_interval=3)  # no wait
    openrouter_request(server, "q", "ollama:m", request_interval=3)  # 1 s left
    assert server.starts == [0.0, 1.0, 4.0]
    assert clock.waits == [2.0]


def test_models_on_one_server_share_its_interval(clock, completion, disable_cache):
    server = Server(clock, completion("ok"), duration=0.5)
    openrouter_request(server, "q", "openai/gpt-4o-mini", request_interval=3)
    openrouter_request(server, "q", "anthropic/claude-haiku-4.5", request_interval=3)
    assert server.starts == [0.0, 3.5]


def test_a_retry_waits_the_interval_too(clock, completion, disable_cache):
    busy = httpx.Response(503, json={"error": {"code": 503, "message": "busy"}})
    server = Server(clock, lambda n: busy if n == 1 else completion("ok"), duration=1.0)
    result = openrouter_request(server, "q", "ollama:m", request_interval=3)
    assert result["response"] == "ok"
    assert server.starts == [0.0, 4.0]  # the backoff sleep is patched out


def test_the_model_list_check_counts_as_a_request(clock, completion, disable_cache):
    endpoint = providers.resolve("ollama:m", None, 3)
    listed = Server(clock, {"data": [{"id": "m"}]}, duration=0.5)
    assert openrouter.fetch_local_models(listed, endpoint) == ["m"]
    server = Server(clock, completion("ok"))
    openrouter_request(server, "q", "ollama:m", request_interval=3)
    assert server.starts == [3.5]


def test_ctrl_c_during_the_wait_sends_nothing(
    clock, monkeypatch, completion, disable_cache
):
    server = Server(clock, completion("ok"))
    openrouter_request(server, "q0", "m/x", request_interval=3)
    monkeypatch.setattr(openrouter, "_wait", lambda s: True)  # Ctrl-C meanwhile
    with pytest.raises(RuntimeError, match="cancelled"):
        openrouter_request(server, "q1", "m/x", request_interval=3)
    assert len(server.starts) == 1


def test_parallel_requests_start_an_interval_apart(
    monkeypatch, completion, disable_cache
):
    # Real threads and time: with no slot (OpenRouter), 4 requests at once.
    monkeypatch.setattr(openrouter, "_wait", lambda s: time.sleep(s) or False)
    starts = []
    lock = threading.Lock()

    class Instant:
        def post(self, **kwargs):
            with lock:
                starts.append(time.monotonic())
            return _response(completion("ok"))

    threads = [
        threading.Thread(
            target=openrouter_request,
            args=(Instant(), f"q{i}", "m/x"),
            kwargs={"request_interval": 0.05},
        )
        for i in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    starts.sort()
    gaps = [b - a for a, b in itertools.pairwise(starts)]
    assert len(starts) == 4
    assert min(gaps) >= 0.045


# ── the run ───────────────────────────────────────────────────────────────────


def _judged_config(**extra):
    return {
        "name": "Paced",
        "models": ["ollama:m"],
        "prompts": [{"id": "v1", "template": "{{ q }}"}],
        "evaluation": {"judge_model": "ollama:judge"},
        "test_cases": [
            {"id": f"c{i}", "variables": {"q": str(i)}, "criteria": "ok"}
            | {"evaluation": "llm_judge"}
            for i in range(2)
        ],
        "concurrency": 1,
        **extra,
    }


def test_a_run_paces_candidate_and_judge_calls(
    clock, monkeypatch, completion, disable_cache, capsys
):
    def body(n):  # candidate, judge, candidate, judge
        if n % 2:
            return completion("an answer")
        return completion('{"reasoning": "fine", "score": 5}')

    server = Server(clock, body, duration=1.0)
    monkeypatch.setattr(runner, "make_client", lambda: contextlib.nullcontext(server))
    [combo], _ = runner.run(_judged_config(request_interval=3))
    assert combo["scored"] == 2
    assert server.starts == [0.0, 4.0, 8.0, 12.0]
    assert "1 at a time, 3 s between requests" in capsys.readouterr().err


def test_a_provider_interval_shows_in_the_run_header():
    config = _judged_config(
        request_interval=3,
        providers={"ollama": {"request_interval": 10}},
        models=["ollama:m", "m/x"],
    )
    assert runner._intervals(config) == (
        ", ollama: 10 s, openrouter: 3 s between requests"
    )
    config["providers"]["ollama"]["request_interval"] = 3
    assert runner._intervals(config) == ", 3 s between requests to each server"
    config["providers"]["ollama"]["request_interval"] = None
    assert runner._intervals(config) == ", 3 s between requests to each server"
    config["request_interval"] = 0
    assert runner._intervals(config) == ""


def test_the_header_names_the_paced_servers_when_some_are_not():
    # The run's 3 s, but Ollama turned off: OpenRouter alone is paced.
    config = _judged_config(
        request_interval=3,
        providers={
            "ollama": {"request_interval": 0},
            "custom": {"base_url": "https://gw.example/v1"},
        },
        models=["ollama:m", "m/x"],
    )
    assert runner._intervals(config) == ", openrouter: 3 s between requests"
    config["models"].append("custom:m")
    assert runner._intervals(config) == (
        ", openrouter: 3 s, custom: 3 s between requests"
    )
    # Only the gateway paced: never read as every request.
    config = _judged_config(
        providers={
            "custom": {"base_url": "https://gw.example/v1", "request_interval": 0.5}
        },
        models=["m/x", "custom:m"],
    )
    assert runner._intervals(config) == ", custom: 0.5 s between requests"


# ── validate ──────────────────────────────────────────────────────────────────


def _config(**extra):
    return {
        "name": "Paced",
        "models": ["m/x"],
        "prompts": [{"id": "v1", "template": "{{ q }}"}],
        "test_cases": [
            {
                "id": "c1",
                "variables": {"q": "a"},
                "expected_output": "a",
                "evaluation": "exact_match",
            }
        ],
        **extra,
    }


@pytest.mark.parametrize("value", [0, 3, 2.5, 60, None])
def test_valid_intervals(value):
    assert validate(_config(request_interval=value)) == ([], [])
    block = {"ollama": {"request_interval": value}}
    assert validate(_config(providers=block)) == ([], [])


@pytest.mark.parametrize(
    "value", [-1, "3", True, float("inf"), float("nan"), 3601, 10**400, [3]]
)
def test_invalid_intervals(value):
    errors, _ = validate(_config(request_interval=value))
    assert errors == [
        f"request_interval must be a number of seconds from 0 to 3600 (got {value!r})"
    ]
    errors, _ = validate(_config(providers={"ollama": {"request_interval": value}}))
    assert errors == [
        (
            "providers.ollama.request_interval must be a number of seconds from 0"
            f" to 3600 (got {value!r})"
        )
    ]


def test_an_interval_above_a_minute_looks_like_milliseconds():
    errors, warnings = validate(_config(request_interval=3000))
    assert errors == []
    assert warnings == [
        (
            "request_interval is in seconds: 3000 waits 50 minutes between two"
            " requests to a server (3 for 3 seconds)"
        )
    ]
    _, warnings = validate(_config(providers={"ollama": {"request_interval": 90}}))
    assert warnings == [
        (
            "providers.ollama.request_interval is in seconds: 90 waits 1.5 minutes"
            " between two requests to a server (3 for 3 seconds)"
        )
    ]
