"""``openai:``, ``anthropic:``, ``google:``, ``mistral:``: the vendors' own APIs."""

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
    "google": "GEMINI_API_KEY",
    "mistral": "MISTRAL_API_KEY",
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
    for model in ("openai:m", "mistral:m", "anthropic:m", "google:m"):
        client = client_factory([_reply()])
        openrouter_request(
            client, "p", model, max_tokens=7, use_cache=False, params={"seed": 3}
        )
        body = client.calls[0]["json"]
        sent[model] = {k: v for k, v in body.items() if v in (3, 7)}
    assert sent["openai:m"] == {"max_completion_tokens": 7, "seed": 3}
    assert sent["mistral:m"] == {"max_tokens": 7, "random_seed": 3}
    assert sent["anthropic:m"] == sent["google:m"] == {"max_tokens": 7, "seed": 3}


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


def test_googles_listed_error_is_read(client_factory):
    body = [{"error": {"code": 400, "message": "API key not valid."}}]
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([httpx.Response(400, json=body)]),
            "p",
            "google:m",
            use_cache=False,
        )
    assert "error (HTTP 400): API key not valid." in str(exc.value)
    assert str(exc.value).endswith("Check GEMINI_API_KEY.")


def test_a_bad_request_about_something_else_names_no_key(client_factory):
    body = {"error": {"message": "Unknown model m", "code": 400}}
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([httpx.Response(400, json=body)]),
            "p",
            "google:m",
            use_cache=False,
        )
    assert "GEMINI_API_KEY" not in str(exc.value)


def test_a_refused_key_names_its_variable(client_factory):
    refused = httpx.Response(401, json={"detail": "Unauthorized"})
    with pytest.raises(RuntimeError, match=r"Check MISTRAL_API_KEY\.$"):
        openrouter_request(client_factory([refused]), "p", "mistral:m", use_cache=False)


def test_thinking_chunks_and_tokens(client_factory):
    chunks = [
        {"type": "thinking", "thinking": [{"type": "text", "text": "hmm"}]},
        {"type": "text", "text": "bil"},
        {"type": "text", "text": "ling"},
    ]
    client = client_factory([_reply(chunks), _reply(total_tokens=60)])
    first = openrouter_request(client, "p", "mistral:m", use_cache=False)
    assert first["response"] == "billing" and first["completion_tokens"] == 2
    # Gemini counts the thinking only in total_tokens, and bills it as output.
    second = openrouter_request(client, "p", "google:m", use_cache=False)
    assert second["completion_tokens"] == 50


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
        ("mistral:mistral-medium-3-5", "mistralai/mistral-medium-3-5"),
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


def test_an_unpriced_vendor_model_costs_0_in_a_run(monkeypatch, client_factory):
    # `--dry-run` calls its cost unknown; a run counts $0 (never None), as
    # the warning says.
    monkeypatch.setattr(openrouter, "fetch_models", lambda client: {})
    console, out = _console()
    config = main._with_catalog_prices(
        _config("openai:gpt-x"), ["openai:gpt-x"], console
    )
    assert "a run counts it as $0" in out.getvalue()
    result = openrouter_request(
        client_factory([_reply()]),
        "p",
        "openai:gpt-x",
        use_cache=False,
        providers_config=config["providers"],
    )
    assert result["cost"] == 0


def _live_module():
    """tests/test_vendors_live.py, imported without running its live tests."""
    path = Path(__file__).with_name("test_vendors_live.py")
    spec = importlib.util.spec_from_file_location("_vendors_live", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _live_combo(passes, cost):
    cases = [
        {"id": f"c{i}", "match_score": float(ok), "latency_s": 0.5}
        for i, ok in enumerate(passes)
    ]
    success = sum(passes)
    return {
        "test_cases": cases,
        "success": success,
        "score": success / len(cases) * 100,
        "latency_p50_s": 0.5,
        "total_cost": cost,
    }


def test_the_live_run_check_holds_its_own_bars():
    check = _live_module().check_run
    check(_live_combo([True, True, False], 0.001), "openai", "")
    # 1 of 3 passing (a score of 33.3 %) is not enough.
    with pytest.raises(AssertionError):
        check(_live_combo([True, False, False], 0.001), "openai", "")
    # Priced: the cost must be positive; unpriced (warned), $0.
    with pytest.raises(AssertionError):
        check(_live_combo([True, True, True], 0.0), "openai", "")
    check(_live_combo([True, True, True], 0.0), "openai", "⚠  No price for openai:x")
    check(_live_combo([True, True, True], 0.0), "ollama", "")


def test_the_judge_warning_knows_the_vendors():
    assert "shares vendor 'openai'" in judge_vendor_warning("openai:a", ["openai/b"])
    assert "mistralai" in judge_vendor_warning("mistralai/a", ["mistral:b"])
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
