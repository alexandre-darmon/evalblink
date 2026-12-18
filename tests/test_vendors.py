"""``openai:`` and ``anthropic:``: the vendors' own APIs."""

from __future__ import annotations

import importlib.util
import io
from pathlib import Path

import httpx
import pytest

from evalblink import estimate, main, openrouter, providers, reporter
from evalblink.evaluator import judge_vendor_warning
from evalblink.openrouter import openrouter_request
from evalblink.validator import validate

KEYS = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}
CATALOG = {
    "openai/gpt-x": {"prompt": 1e-6, "completion": 4e-6},
    "anthropic/claude-haiku-5.5": {"prompt": 2e-6, "completion": 8e-6},
}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(openrouter, "_refused_by", {})
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    for name, env in KEYS.items():
        monkeypatch.setenv(env, f"{name}-test-key")


def _config(*models, **extra):
    return {
        "name": "Vendors",
        "models": list(models),
        "inference": {"max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Label: {{ t }}"}],
        "test_cases": [
            {
                "id": "a",
                "variables": {"t": "x"},
                "evaluation": "exact_match",
                "expected_output": "ok",
            }
        ],
        **extra,
    }


def _reply(content="ok", **usage):
    usage = {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12, **usage}
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": usage,
        },
    )


def _console():
    out = io.StringIO()
    console = reporter.make_console()
    console.file, console.width = out, 200
    return console, out


@pytest.mark.parametrize("name", sorted(KEYS))
def test_each_vendor_gets_its_key_at_its_address(client_factory, name):
    client = client_factory([_reply()])
    openrouter_request(client, "p", f"{name}:m", use_cache=False)
    call = client.calls[0]
    assert call["url"] == providers.CLOUD[name]["base_url"] + "/chat/completions"
    assert call["headers"] == {"Authorization": f"Bearer {name}-test-key"}
    assert call["json"]["model"] == "m"


def test_the_request_uses_the_vendors_field_names(client_factory):
    sent = {}
    for model in ("openai:m", "anthropic:m"):
        client = client_factory([_reply()])
        openrouter_request(
            client, "p", model, max_tokens=7, use_cache=False, params={"seed": 3}
        )
        body = client.calls[0]["json"]
        sent[model] = {k: v for k, v in body.items() if v in (3, 7)}
    assert sent["openai:m"] == {"max_completion_tokens": 7, "seed": 3}
    assert sent["anthropic:m"] == {"max_tokens": 7, "seed": 3}


def _refusal(message="`temperature` is not supported by this model", param=None):
    return httpx.Response(400, json={"error": {"message": message, "param": param}})


def test_a_refused_temperature_is_dropped_and_said_once(client_factory, capsys):
    client = client_factory([_refusal(), _reply(), _reply()])
    for prompt in ("p", "q"):
        result = openrouter_request(client, prompt, "anthropic:m", use_cache=False)
        assert result["response"] == "ok"
    assert ["temperature" in c["json"] for c in client.calls] == [True, False, False]
    err = capsys.readouterr().err
    assert err.count("anthropic:m doesn't accept temperature 0") == 1
    # Another model still gets it.
    other = client_factory([_reply()])
    openrouter_request(other, "p", "anthropic:n", use_cache=False)
    assert other.calls[0]["json"]["temperature"] == 0


ANTHROPIC_JSON_REFUSAL = {
    "type": "error",
    "error": {
        "type": "invalid_request_error",
        "message": "response_format.type: Input should be 'json_schema'",
    },
}
JSON_MODE = {"response_format": {"type": "json_object"}}


@pytest.mark.parametrize("kind", ["json_object", "text"])
def test_a_refused_format_hint_is_dropped_and_said_once(client_factory, capsys, kind):
    params = {"response_format": {"type": kind}}
    refusal = httpx.Response(400, json=ANTHROPIC_JSON_REFUSAL)
    client = client_factory([refusal, _reply("{}"), _reply("{}")])
    for prompt in ("p", "q"):
        result = openrouter_request(
            client, prompt, "anthropic:m", use_cache=False, params=params
        )
        assert result["response"] == "{}"
    sent = ["response_format" in c["json"] for c in client.calls]
    assert sent == [True, False, False]
    # The temperature and the rest of the request are kept.
    assert client.calls[1]["json"]["temperature"] == 0
    err = capsys.readouterr().err
    assert err.count(f"anthropic:m doesn't accept response_format {kind}") == 1


def test_a_refused_json_mode_leaves_a_schema_alone(client_factory):
    # Remembered for json_object only: a schema is still sent, and its own
    # refusal is the user's to see.
    refusal = httpx.Response(400, json=ANTHROPIC_JSON_REFUSAL)
    client = client_factory([refusal, _reply("{}")])
    openrouter_request(client, "p", "anthropic:m", use_cache=False, params=JSON_MODE)
    schema = {
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "x", "schema": {"type": "object"}},
        }
    }
    bad_schema = httpx.Response(
        400, json={"error": {"message": "response_format: invalid schema"}}
    )
    other = client_factory([bad_schema])
    with pytest.raises(RuntimeError, match="invalid schema"):
        openrouter_request(other, "p", "anthropic:m", use_cache=False, params=schema)
    assert other.calls[0]["json"]["response_format"]["type"] == "json_schema"


def test_a_gateway_names_the_refused_json_mode_by_param(client_factory):
    refusal = _refusal("Unsupported value", "response_format.type")
    client = client_factory([refusal, _reply("{}")])
    openrouter_request(
        client, "p", "gw:m", use_cache=False, providers_config=GW, params=JSON_MODE
    )
    assert "response_format" not in client.calls[1]["json"]


OPENAI_JSON_WORD = {
    "error": {
        "message": "'messages' must contain the word 'json' in some form, to use"
        " 'response_format' of type 'json_object'.",
        "type": "invalid_request_error",
        "param": "messages",
        "code": None,
    }
}


@pytest.mark.parametrize(
    "body",
    [
        OPENAI_JSON_WORD,
        # The same message, passed on by a gateway without its `param`.
        {"error": {"message": OPENAI_JSON_WORD["error"]["message"]}},
    ],
)
def test_a_prompt_without_the_word_json_is_the_users_error(
    client_factory, capsys, body
):
    # OpenAI takes JSON mode, but only when the prompt says "json": the
    # server's message says how to fix the prompt, and JSON mode stays on.
    client = client_factory([httpx.Response(400, json=body)])
    with pytest.raises(RuntimeError, match="must contain the word 'json'"):
        openrouter_request(client, "p", "openai:m", use_cache=False, params=JSON_MODE)
    assert len(client.calls) == 1 and openrouter._refused_by == {}
    assert "accept" not in capsys.readouterr().err


def test_json_mode_is_kept_when_the_error_is_elsewhere(client_factory):
    client = client_factory([_refusal("model m not found")])
    with pytest.raises(RuntimeError, match="not found"):
        openrouter_request(
            client, "p", "anthropic:m", use_cache=False, params=JSON_MODE
        )
    assert len(client.calls) == 1 and openrouter._refused_by == {}


def _anthropic_error(message):
    error = {"type": "invalid_request_error", "message": message}
    return httpx.Response(400, json={"type": "error", "error": error})


def test_a_refused_top_p_is_dropped_and_said_once(client_factory, capsys):
    refusal = _anthropic_error("`top_p` is deprecated for this model.")
    client = client_factory([refusal, _reply(), _reply()])
    for prompt in ("p", "q"):
        openrouter_request(
            client, prompt, "anthropic:m", use_cache=False, params={"top_p": 0.9}
        )
    assert ["top_p" in c["json"] for c in client.calls] == [True, False, False]
    assert client.calls[1]["json"]["temperature"] == 0
    err = capsys.readouterr().err
    assert err.count("anthropic:m doesn't accept top_p 0.9") == 1
    assert "temperature still applies" in err and "vary" not in err
    # Another value is still sent.
    other = client_factory([_reply()])
    openrouter_request(
        other, "p", "anthropic:m", use_cache=False, params={"top_p": 0.5}
    )
    assert other.calls[0]["json"]["top_p"] == 0.5


VLLM_RANGE = {"object": "error", "message": "top_p must be in (0, 1], got 0.0."}
TGI_RANGE = {"error": "`top_p` must be > 0.0 and < 1.0"}


@pytest.mark.parametrize(
    "refusal",
    [httpx.Response(400, json=VLLM_RANGE), httpx.Response(422, json=TGI_RANGE)],
)
def test_a_top_p_out_of_the_servers_range_is_shown(client_factory, refusal):
    client = client_factory([refusal])
    with pytest.raises(RuntimeError, match="top_p"):
        openrouter_request(client, "p", "vllm:m", use_cache=False, params={"top_p": 0})
    assert len(client.calls) == 1 and openrouter._refused_by == {}


def test_temperature_and_top_p_together_keep_the_temperature(client_factory):
    refusal = _anthropic_error(
        "`temperature` and `top_p` cannot both be specified for this model."
        " Please use only one."
    )
    client = client_factory([refusal, _reply()])
    openrouter_request(client, "p", "anthropic:m", use_cache=False, params={"top_p": 1})
    retry = client.calls[1]["json"]
    assert "top_p" not in retry and retry["temperature"] == 0


def test_the_whole_anthropic_chain_of_refusals(client_factory, capsys):
    # What a recent Claude model answers, one refusal at a time, to the
    # live test's request: each is dropped and the call goes through.
    client = client_factory(
        [
            httpx.Response(400, json=ANTHROPIC_JSON_REFUSAL),
            _anthropic_error("`top_p` is deprecated for this model."),
            _anthropic_error("`temperature` is deprecated for this model."),
            _reply("{}"),
        ]
    )
    params = {"seed": 7, "top_p": 1, **JSON_MODE}
    result = openrouter_request(
        client, "p", "anthropic:m", use_cache=False, params=params
    )
    assert result["response"] == "{}"
    last = client.calls[-1]["json"]
    assert not {"top_p", "temperature", "response_format"} & set(last)
    assert last["seed"] == 7
    err = capsys.readouterr().err
    for said in ("response_format json_object", "top_p 1", "temperature 0"):
        assert f"anthropic:m doesn't accept {said}" in err


def test_the_param_field_is_enough(client_factory):
    client = client_factory([_refusal("Unsupported value", "temperature"), _reply()])
    openrouter_request(client, "p", "openai:m", use_cache=False)
    assert "temperature" not in client.calls[1]["json"]


@pytest.mark.parametrize(
    "model, temperature, config",
    [
        ("openai:m", 3, None),  # out of range: the user's mistake
        ("openai/m", 0, None),  # OpenRouter adapts the request itself
    ],
)
def test_other_temperature_errors_are_shown(client_factory, model, temperature, config):
    with pytest.raises(RuntimeError, match="temperature"):
        openrouter_request(
            client_factory([_refusal()]),
            "p",
            model,
            temperature=temperature,
            use_cache=False,
            providers_config=config,
        )


def test_an_error_in_a_list_is_read(client_factory):
    body = [{"error": {"code": 400, "message": "API key not valid."}}]
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([httpx.Response(400, json=body)]),
            "p",
            "gw:m",
            use_cache=False,
            providers_config=GW,
        )
    assert "error (HTTP 400): API key not valid." in str(exc.value)


def test_a_refused_key_names_its_variable(client_factory):
    refused = httpx.Response(401, json={"detail": "Unauthorized"})
    with pytest.raises(RuntimeError, match=r"Check ANTHROPIC_API_KEY\.$"):
        openrouter_request(
            client_factory([refused]), "p", "anthropic:m", use_cache=False
        )


def test_thinking_chunks(client_factory):
    chunks = [
        {"type": "thinking", "thinking": [{"type": "text", "text": "hmm"}]},
        {"type": "text", "text": "bil"},
        {"type": "text", "text": "ling"},
    ]
    assert _ask(client_factory([_reply(chunks)]))["response"] == "billing"


def test_your_own_server_under_a_vendors_name_gets_none_of_its_defaults(
    client_factory,
):
    """The vendor's key must never reach another host."""
    own = {"openai": {"base_url": "https://gw.example/v1"}}
    client = client_factory([_reply()])
    openrouter_request(client, "p", "openai:m", use_cache=False, providers_config=own)
    call = client.calls[0]
    assert call["url"].startswith("https://gw.example/") and call["headers"] == {}
    assert "max_tokens" in call["json"]
    assert providers.resolve("openai:m", own).missing() == []


def test_settings_without_a_base_url_keep_the_vendors(monkeypatch):
    block = {"openai": {"api_key_env": "TEAM_KEY", "concurrency": 2}}
    endpoint = providers.resolve("openai:m", block)
    assert endpoint.cloud and endpoint.concurrency == 2 and not endpoint.check_models
    monkeypatch.delenv("TEAM_KEY", raising=False)
    assert endpoint.missing() == [
        "TEAM_KEY is not set (providers.openai.api_key_env reads it)"
    ]
    errors, warnings = validate(_config("openai:m", providers=block))
    assert (errors, warnings) == ([], [])


def test_a_missing_key_stops_the_run(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    console, _ = _console()
    with pytest.raises(SystemExit) as exc:
        main._check_local_servers(_config(), ["anthropic:m"], console)
    assert "ANTHROPIC_API_KEY is not set (anthropic: models need it)" in str(exc.value)


@pytest.mark.parametrize(
    "model, catalog_id",
    [
        ("openai:gpt-4o-2024-08-06", "openai/gpt-4o-2024-08-06"),
        ("anthropic:claude-opus-5-5", "anthropic/claude-opus-5.5"),
        ("anthropic:claude-opus-5", "anthropic/claude-opus-5"),
        ("anthropic:claude-haiku-4-5-20251001", "anthropic/claude-haiku-4.5"),
        ("anthropic:claude-3-5-haiku-20241022", "anthropic/claude-3.5-haiku"),
        ("ollama:m", None),
    ],
)
def test_catalog_id(model, catalog_id):
    assert providers.catalog_id(providers.resolve(model)) == catalog_id


def test_prices_come_from_the_catalog_unless_set(monkeypatch, client_factory):
    monkeypatch.setattr(openrouter, "fetch_models", lambda client: CATALOG)
    models = ["openai:gpt-x", "anthropic:claude-haiku-5-5", "openai:new", "ollama:m"]
    config = _config(*models)
    console, out = _console()
    priced = main._with_catalog_prices(config, models, console)
    assert "providers" not in config  # the caller's config is left alone
    assert "Prices of openai:gpt-x, anthropic:claude-haiku-5-5" in out.getvalue()
    assert "No price for openai:new" in out.getvalue()
    result = openrouter_request(
        client_factory([_reply()]),
        "p",
        "anthropic:claude-haiku-5-5",
        use_cache=False,
        providers_config=priced["providers"],
    )
    assert result["cost"] == pytest.approx(10 * 2e-6 + 2 * 8e-6)
    est = estimate.estimate(priced, {})
    assert est["missing_pricing"] == ["openai:new"]  # unknown, not $0
    assert est["local_models"] == ["ollama:m"] and est["priced_local_models"] == []

    mine = {"openai": {"pricing": {"*": {"input": 9, "output": 9}}}}
    kept = _config("openai:gpt-x", providers=mine)
    monkeypatch.setattr(openrouter, "fetch_models", lambda c: pytest.fail("fetched"))
    assert main._with_catalog_prices(kept, ["openai:gpt-x"], console) is kept


def test_no_catalog_leaves_the_cost_unknown(monkeypatch):
    def down(client):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(openrouter, "fetch_models", down)
    console, out = _console()
    config = main._with_catalog_prices(
        _config("openai:gpt-x"), ["openai:gpt-x"], console
    )
    assert "catalog unavailable" in out.getvalue()
    assert estimate.estimate(config, {})["missing_pricing"] == ["openai:gpt-x"]


def _live_module():
    """tests/test_vendors_live.py, imported without running its live tests."""
    path = Path(__file__).with_name("test_vendors_live.py")
    spec = importlib.util.spec_from_file_location("_vendors_live", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _live_combo(passes, cost, unknown=False):
    cases = [
        {"id": f"c{i}", "match_score": float(ok), "latency_s": 0.5}
        for i, ok in enumerate(passes)
    ]
    success = sum(passes)
    combo = {
        "test_cases": cases,
        "success": success,
        "score": success / len(cases) * 100,
        "latency_p50_s": 0.5,
        "total_cost": cost,
    }
    if unknown:
        combo["cost_unknown"] = True
    return combo


def test_the_live_run_check_holds_its_own_bars():
    check = _live_module().check_run
    check(_live_combo([True, True, False], 0.001), "openai", "")
    # 1 of 3 passing (a score of 33.3 %) is not enough.
    with pytest.raises(AssertionError):
        check(_live_combo([True, False, False], 0.001), "openai", "")
    # Priced: the cost must be positive; unpriced (warned), unknown.
    with pytest.raises(AssertionError):
        check(_live_combo([True, True, True], 0.0), "openai", "")
    with pytest.raises(AssertionError):
        check(_live_combo([True, True, True], 0.0, unknown=True), "openai", "")
    warned = "⚠  No price for openai:x"
    check(_live_combo([True, True, True], 0.0, unknown=True), "openai", warned)
    with pytest.raises(AssertionError):
        check(_live_combo([True, True, True], 0.0), "openai", warned)
    check(_live_combo([True, True, True], 0.0), "ollama", "")


def test_the_judge_warning_knows_the_vendors():
    assert "shares vendor 'openai'" in judge_vendor_warning("openai:a", ["openai/b"])
    assert "anthropic" in judge_vendor_warning("anthropic/a", ["anthropic:b"])
    assert judge_vendor_warning("openai:a", ["anthropic:b"]) is None


# --- the same refusals behind a gateway ---------------------------------------

GW = {"gw": {"base_url": "https://gw.example/v1"}}
WANTS_NEW_NAME = (
    "Unsupported parameter: 'max_tokens' is not supported with this model."
    " Use 'max_completion_tokens' instead."
)


def _ask(client, model="gw:m", config=GW, **kwargs):
    return openrouter_request(
        client, "p", model, use_cache=False, providers_config=config, **kwargs
    )


@pytest.mark.parametrize(
    "refusal",
    [
        _refusal(),
        httpx.Response(422, json={"detail": "temperature: only 1 is supported"}),
        httpx.Response(400, json={"error": "Bad Request", "message": "Temperature!"}),
    ],
)
def test_a_gateway_model_that_refuses_the_temperature(client_factory, capsys, refusal):
    client = client_factory([refusal, _reply(), _reply()])
    assert _ask(client)["response"] == _ask(client)["response"] == "ok"
    assert ["temperature" in c["json"] for c in client.calls] == [True, False, False]
    assert capsys.readouterr().err.count("gw:m doesn't accept temperature 0") == 1


def test_a_gateway_model_that_wants_max_completion_tokens(client_factory, capsys):
    """An OpenAI reasoning model refuses one field, then the other."""
    client = client_factory(
        [_refusal(WANTS_NEW_NAME, "max_tokens"), _refusal(), _reply(), _reply()]
    )
    _ask(client, max_tokens=7)
    _ask(client, max_tokens=9)
    sent = [c["json"] for c in client.calls]
    assert [b.get("max_tokens") for b in sent] == [7, None, None, None]
    assert [b.get("max_completion_tokens") for b in sent] == [None, 7, 7, 9]
    assert ["temperature" in b for b in sent] == [True, True, False, False]
    assert "max_" not in capsys.readouterr().err  # same limit: nothing to say


def test_an_unrelated_error_that_mentions_temperature_is_not_remembered(
    client_factory, capsys
):
    """A gateway may quote the prompt back: only an answer proves the refusal."""
    quoted = _refusal("Blocked content: 'what is the temperature in Paris'")
    with pytest.raises(RuntimeError, match="Blocked content"):
        _ask(client_factory([quoted]))
    assert openrouter._refused_by == {} and "accept" not in capsys.readouterr().err


def test_what_one_gateway_refuses_is_not_assumed_of_another(client_factory):
    _ask(client_factory([_refusal(), _reply()]))
    other = client_factory([_reply()])
    _ask(other, config={"gw": {"base_url": "https://other.example/v1"}})
    assert other.calls[0]["json"]["temperature"] == 0


def test_the_live_workflow_passes_every_vendors_key():
    workflow = (
        Path(__file__).resolve().parent.parent / ".github" / "workflows" / "vendors.yml"
    )
    if not workflow.is_file():
        pytest.skip("no .github/workflows (running from the sdist)")
    text = workflow.read_text(encoding="utf-8")
    for env in [
        "OPENROUTER_API_KEY",
        *(v["api_key_env"] for v in providers.CLOUD.values()),
    ]:
        assert f"{env}: ${{{{ secrets.{env} }}}}" in text, env


def test_a_refused_top_p_after_a_refused_temperature_claims_neither(
    client_factory, capsys
):
    client = client_factory(
        [
            _anthropic_error("`temperature` is deprecated for this model."),
            _anthropic_error("`top_p` is deprecated for this model."),
            _reply(),
        ]
    )
    openrouter_request(
        client, "p", "anthropic:m", use_cache=False, params={"top_p": 0.9}
    )
    assert not {"temperature", "top_p"} & set(client.calls[-1]["json"])
    err = capsys.readouterr().err
    assert "doesn't accept temperature 0: it runs at its own default" in err
    assert "doesn't accept top_p 0.9: it is left out\n" in err
    assert "still applies" not in err
