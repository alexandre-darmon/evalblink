"""What an API error shows, hides and triggers (``openrouter_request``)."""

from __future__ import annotations

import base64
from urllib.parse import quote

import httpx
import pytest

from evalblink import openrouter
from evalblink.openrouter import ERROR_DETAIL_MAX, openrouter_request

KEY = 'sk-Abc+def/0123"456\\789xyz=='


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(openrouter, "_refused_by", {})
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    monkeypatch.setenv("GW_KEY", KEY)
    monkeypatch.setenv("TOK", "path-token-9988")
    monkeypatch.setenv("PW", "user/pass-4455")


def _ok(**message):
    message = message or {"content": "ok"}
    usage = {"prompt_tokens": 1, "completion_tokens": 1}
    choice = {"message": message, "finish_reason": "length"}
    return httpx.Response(200, json={"choices": [choice], "usage": usage})


def _gw(base_url="http://gw.test/v1"):
    return {"gw": {"base_url": base_url, "api_key_env": "GW_KEY"}}


def _error(client_factory, *responses, config=None, model="gw:m", capsys=None):
    client = client_factory(list(responses))
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client, "p", model, use_cache=False, providers_config=config or _gw()
        )
    return str(exc.value)


def _json(status, body):
    return httpx.Response(status, json=body)


@pytest.mark.parametrize("padding", range(ERROR_DETAIL_MAX - 30, ERROR_DETAIL_MAX + 2))
def test_a_key_across_the_cut_leaves_no_piece(client_factory, padding):
    text = f"{'x' * padding} {KEY} tail"
    for body in ({"error": "Bad Request", "message": text}, {"error": text}):
        assert "sk-" not in _error(client_factory, _json(400, body))


@pytest.mark.parametrize(
    "quoted",
    [KEY, KEY.lower(), quote(KEY, safe=""), quote(KEY), KEY.replace("\\", "\\\\")],
)
def test_a_key_is_masked_however_it_is_written(client_factory, quoted):
    bodies = [{"error": f"no {quoted} here"}, {"odd": quoted}]
    bodies.append({"error": {"message": "no", "code": quoted}})
    for body in bodies:
        shown = _error(client_factory, _json(400, body))
        assert "***" in shown and "0123" not in shown


def test_the_urls_secrets_are_masked(client_factory):
    url = "http://bob:${PW}@gw.test/${TOK}/v1?sig=abcdefgh1&api-version=2024-10-21"
    config = {"gw": {"base_url": url.replace("${PW}", "pass-4455")}}
    basic = base64.b64encode(b"bob:pass-4455").decode()
    said = f"no /path-token-9988/v1 for pass-4455 ({basic}) sig abcdefgh1 2024-10-21"
    shown = _error(client_factory, _json(404, {"error": said}), config=config)
    assert "no /${TOK}/v1 for *** (***) sig *** 2024-10-21" in shown


@pytest.mark.parametrize(
    "url, said",
    [
        ("http://gw.test/v1?key=abc+def/ghi123==", "/v1?key=abc+def/ghi123=="),
        ("http://gw.test/v1?sig=abc%2Fdef=ghi%2B123", "/v1?sig=abc%2Fdef=ghi%2B123"),
        ("http://gw.test/${ENC}/v1", "/tok+abc/ghi123/v1"),
        ("http://bob:abc123@gw.test/v1", "bob:abc123"),
    ],
)
def test_the_urls_secrets_are_masked_as_written(client_factory, monkeypatch, url, said):
    monkeypatch.setenv("ENC", "tok%2Babc%2Fghi123")
    config = {"gw": {"base_url": url}}
    shown = _error(client_factory, _json(404, {"error": f"no {said}"}), config=config)
    assert "123" not in shown


def test_a_variable_inside_a_header_is_masked(client_factory):
    headers = {"Authorization": "Token token=${TOK}"}
    config = {"gw": {"base_url": "http://gw.test/v1", "headers": headers}}
    body = {"error": "unknown path-token-9988"}
    assert "unknown ***" in _error(client_factory, _json(400, body), config=config)


def test_a_retry_line_masks_the_code(client_factory, capsys):
    busy = _json(503, {"error": {"code": f"bad:{KEY}", "message": "busy"}})
    _bodies(client_factory, busy, _ok())
    assert "bad:***" in capsys.readouterr().err


def test_a_long_main_message_is_cut(client_factory):
    shown = _error(client_factory, _json(400, {"error": {"message": "y" * 20000}}))
    assert len(shown) < ERROR_DETAIL_MAX + 100


def test_details_and_parameter_follow_a_generic_message(client_factory):
    details = [{"field": "top_k", "issue": "unknown"}]
    error = {"message": "Validation failed", "details": details, "param": "n"}
    shown = _error(client_factory, _json(400, {"error": error}))
    assert "Validation failed." in shown and "top_k" in shown
    assert "Parameter" not in shown  # both in the text already


def test_typed_details_without_a_message_are_left_out(client_factory):
    """Gemini's error, as a gateway passes it on."""
    info = {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "BAD"}
    error = {"message": "Please pass a valid API key", "details": [info], "code": 400}
    shown = _error(client_factory, _json(400, [{"error": error}]))
    assert shown.endswith("error (HTTP 400): Please pass a valid API key")


def test_the_message_of_a_body_without_error_is_enough(client_factory):
    body = {"object": "error", "message": "You need a subscription.", "param": None}
    shown = _error(client_factory, _json(402, {**body, "code": "2314"}))
    assert shown.endswith("HTTP 402: You need a subscription.")


def test_litellms_none_parameter_is_not_named(client_factory):
    error = {"message": "Budget exceeded!", "type": "None", "param": "None"}
    assert _error(client_factory, _json(400, {"error": error})).endswith("exceeded!")


@pytest.mark.parametrize("kind", ["code", "type"])
def test_an_account_without_credits_is_not_retried(client_factory, kind):
    error = {"message": "No credits.", kind: "insufficient_quota"}
    # A single response: a retry would run out of them.
    assert "No credits." in _error(client_factory, _json(429, {"error": error}))


def test_only_thinking_is_quoted_briefly(client_factory):
    thinking = [{"type": "thinking", "thinking": "hmm " * 5000}]
    shown = _error(client_factory, _ok(content=thinking))
    assert "Increase max_tokens." in shown and len(shown) < 500


@pytest.mark.parametrize("reported, unknown", [({"cost": 0}, False), ({}, True)])
def test_a_reported_zero_is_a_known_cost(
    client_factory, monkeypatch, tmp_path, reported, unknown
):
    monkeypatch.setattr(openrouter.cache, "CACHE_DIR", str(tmp_path))
    usage = {"prompt_tokens": 1, "completion_tokens": 1, **reported}
    choice = {"message": {"content": "ok"}}
    client = client_factory([_json(200, {"choices": [choice], "usage": usage})])
    config = {"gw": {**_gw()["gw"], "pricing": {"other": {"input": 1, "output": 1}}}}
    for _ in range(2):  # the second from the cache
        result = openrouter_request(client, "p", "gw:m", providers_config=config)
        assert result.get("cost_unknown", False) is unknown
    assert result["from_cache"]


def test_a_reply_without_content_says_to_raise_max_tokens(client_factory):
    shown = _error(client_factory, _ok(role="assistant"))
    assert "null content. Increase max_tokens." in shown


def _bodies(client_factory, *responses, **kwargs):
    client = client_factory(list(responses))
    openrouter_request(
        client, "p", "gw:m", use_cache=False, providers_config=_gw(), **kwargs
    )
    return [c["json"] for c in client.calls]


TEMPERATURE = "temperature is not supported"


@pytest.mark.parametrize(
    "refusal",
    [
        _json(422, {"detail": [{"loc": ["body", "temperature"], "msg": "Extra"}]}),
        _json(400, {"error": {"message": "No", "details": [{"field": "temperature"}]}}),
        _json(400, {"errors": [{"param": "temperature", "message": "No"}]}),
        _json(400, TEMPERATURE),
        httpx.Response(400, text=TEMPERATURE),
    ],
)
def test_a_refused_temperature_is_read_wherever_it_is(client_factory, refusal):
    first, second = _bodies(client_factory, refusal, _ok())
    assert "temperature" in first and "temperature" not in second


@pytest.mark.parametrize(
    "refusal",
    [
        _json(
            422, {"detail": [{"loc": ["body", "max_tokens"], "msg": "not permitted"}]}
        ),
        _json(400, {"error": {"message": "Unsupported value", "param": "max_tokens"}}),
    ],
)
def test_a_refused_max_tokens_named_by_its_field(client_factory, refusal):
    _, second = _bodies(client_factory, refusal, _ok())
    assert "max_completion_tokens" in second and "max_tokens" not in second


def test_a_max_tokens_too_large_is_not_renamed(client_factory):
    error = {"message": "Must be at most 4096", "param": "max_tokens"}
    shown = _error(client_factory, _json(400, {"error": error}))
    assert shown.endswith("Must be at most 4096. Parameter: max_tokens")


def test_a_quoted_request_is_not_a_refusal(client_factory):
    detail = [{"loc": ["body", "seed"], "msg": "Bad", "input": {"temperature": 0}}]
    _error(client_factory, _json(422, {"detail": detail}))


def test_a_refusal_uses_up_no_retry(client_factory):
    busy = [httpx.Response(503, text="busy") for _ in range(3)]
    limit = _json(400, {"error": "use 'max_completion_tokens' instead"})
    bodies = _bodies(client_factory, *busy, _json(400, TEMPERATURE), limit, _ok())
    assert len(bodies) == 6
    assert "max_completion_tokens" in bodies[-1] and "temperature" not in bodies[-1]


def test_only_the_refused_temperature_is_left_out(client_factory, capsys):
    _bodies(client_factory, _json(400, TEMPERATURE), _ok(), temperature=0)
    assert "temperature" not in _bodies(client_factory, _ok(), temperature=0)[0]
    assert _bodies(client_factory, _ok(), temperature=0.7)[0]["temperature"] == 0.7
    assert capsys.readouterr().err.count("doesn't accept temperature 0") == 1


def test_an_overloaded_vendor_is_retried(client_factory):
    assert len(_bodies(client_factory, _json(529, {"error": "busy"}), _ok())) == 2


@pytest.mark.parametrize(
    "usage, cost, unknown",
    [
        (None, 0, True),
        ({}, 0, True),
        ({"prompt_tokens": None, "completion_tokens": None}, 0, True),
        ({"prompt_tokens": 10}, 0, True),  # half a count is no cost either
        ({"cost": 0.5}, 0.5, False),  # the server's own figure
        ({"prompt_tokens": 10, "completion_tokens": 2}, 14e-6, False),
    ],
)
def test_a_priced_reply_without_token_counts_is_not_free(
    client_factory, monkeypatch, tmp_path, usage, cost, unknown
):
    monkeypatch.setattr(openrouter.cache, "CACHE_DIR", str(tmp_path))
    body = {"choices": [{"message": {"content": "ok"}}]}
    if usage is not None:
        body["usage"] = usage
    client = client_factory([_json(200, body)])
    config = {"gw": {**_gw()["gw"], "pricing": {"*": {"input": 1, "output": 2}}}}
    for _ in range(2):  # the second from the cache
        result = openrouter_request(client, "p", "gw:m", providers_config=config)
        assert result.get("cost_unknown", False) is unknown
        assert result["cost"] == pytest.approx(cost)
    assert result["from_cache"]


def test_a_price_of_zero_stays_free_without_token_counts(client_factory):
    client = client_factory([_json(200, {"choices": [{"message": {"content": "ok"}}]})])
    config = {"gw": {**_gw()["gw"], "pricing": {"*": {"input": 0, "output": 0}}}}
    result = openrouter_request(
        client, "p", "gw:m", use_cache=False, providers_config=config
    )
    assert result["cost"] == 0 and not result.get("cost_unknown")


def test_a_last_timeout_names_the_earlier_failures(client_factory, monkeypatch):
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    busy = _json(429, {"error": {"message": "busy"}})
    shown = _error(client_factory, busy, busy, busy, httpx.ReadTimeout("timed out"))
    assert "timed out on the last of 4 attempts (" in shown
    assert "; earlier attempts: HTTP 429)" in shown and " s each" not in shown
    refused = httpx.ConnectError("refused")
    shown = _error(client_factory, busy, busy, busy, refused)
    assert "after 4 attempt(s); earlier attempts: HTTP 429" in shown
    late = httpx.ReadTimeout("timed out")
    shown = _error(client_factory, busy, late, late, late)
    assert "; earlier attempts: HTTP 429, timed out)" in shown
    shown = _error(client_factory, late, late, late, refused)
    assert "; earlier attempts: timed out" in shown


@pytest.mark.parametrize(
    "exc", [httpx.ConnectError("refused"), httpx.ReadTimeout("timed out")]
)
def test_the_same_failure_every_time_is_said_once(client_factory, monkeypatch, exc):
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    shown = _error(client_factory, exc)
    assert "after 4 attempt(s)" in shown and "earlier" not in shown


def test_an_old_cache_entry_keeps_the_cost_its_server_reported():
    config = {"gw": {**_gw()["gw"], "pricing": {"*": {"input": 1, "output": 2}}}}
    endpoint = openrouter.providers.resolve("gw:m", config)
    entry = {"cost": 0.5, "prompt_tokens": 0, "completion_tokens": 0}  # no flag
    assert openrouter._priced(entry, endpoint) == entry
