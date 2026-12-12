"""``providers.<name>.pricing``: token prices (USD per million tokens) for a
gateway or local server, used by ``--dry-run`` and by the run's cost."""

from __future__ import annotations

import json
import math

import httpx
import pytest
import yaml

from evalblink import (
    cache,
    estimate,
    main,
    openrouter,
    providers,
    reporter,
    runner,
    starter,
)
from evalblink.openrouter import openrouter_request
from evalblink.validator import validate

PRICING = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "*": {"input": 1.00, "output": 4.00},
}
GATEWAY = {
    "gateway": {
        "base_url": "https://llm.example.com/v1",
        "api_key_env": "GATEWAY_API_KEY",
        "pricing": PRICING,
    }
}


def _gateway(pricing=PRICING, **settings):
    entry = {**GATEWAY["gateway"], **settings}
    if pricing is None:
        entry.pop("pricing")
    else:
        entry["pricing"] = pricing
    return {"gateway": entry}


def _config(models=("gateway:gpt-4o",), provider=None, **extra):
    return {
        "name": "Pricing",
        "models": list(models),
        "providers": _gateway() if provider is None else provider,
        "inference": {"temperature": 0, "max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Label: {{ text }}"}],
        "test_cases": [
            {
                "id": "a",
                "variables": {"text": "x" * 40},  # 10 tokens + "Label: " (2)
                "evaluation": "exact_match",
                "expected_output": "ok",
            }
        ],
        **extra,
    }


@pytest.fixture
def store(monkeypatch):
    """An in-memory response cache."""
    entries = {}
    monkeypatch.setattr(cache, "get", entries.get)
    monkeypatch.setattr(cache, "set", entries.__setitem__)
    return entries


# ── providers: resolution ─────────────────────────────────────────────────────


def test_pricing_is_a_provider_key():
    assert "pricing" in providers.KEYS


def test_an_exact_model_entry_wins_over_star():
    endpoint = providers.resolve("gateway:gpt-4o", GATEWAY)
    assert endpoint.price == pytest.approx((2.50e-6, 10.00e-6))
    assert endpoint.has_pricing


def test_star_prices_every_other_model():
    endpoint = providers.resolve("gateway:mistral-large", GATEWAY)
    assert endpoint.price == pytest.approx((1.00e-6, 4.00e-6))


def test_a_model_name_keeps_its_slash_and_colons():
    pricing = {"openai/gpt-4o:v2": {"input": 3, "output": 6}}
    endpoint = providers.resolve("gateway:openai/gpt-4o:v2", _gateway(pricing))
    assert endpoint.price == pytest.approx((3e-6, 6e-6))


def test_no_entry_and_no_star_leaves_the_model_unpriced():
    pricing = {"gpt-4o": {"input": 2.5, "output": 10}}
    endpoint = providers.resolve("gateway:other", _gateway(pricing))
    assert endpoint.price is None and endpoint.has_pricing


def test_a_provider_without_pricing_has_no_price():
    endpoint = providers.resolve("gateway:gpt-4o", _gateway(None))
    assert endpoint.price is None and not endpoint.has_pricing
    assert providers.resolve("ollama:llama3.2").price is None
    assert providers.resolve("openai/gpt-4o").price is None  # OpenRouter's own


def test_a_builtin_server_can_be_priced():
    config = {"ollama": {"pricing": {"*": {"input": 0.1, "output": 0.2}}}}
    endpoint = providers.resolve("ollama:llama3.2", config)
    assert endpoint.price == pytest.approx((0.1e-6, 0.2e-6))
    assert endpoint.base_url == "http://localhost:11434/v1"  # built-in kept


def test_a_null_pricing_or_entry_counts_as_absent():
    assert not providers.resolve("gateway:m", _gateway(pricing=None)).has_pricing
    config = {"gateway": {**GATEWAY["gateway"], "pricing": None}}
    assert not providers.resolve("gateway:m", config).has_pricing
    pricing = {"gpt-4o": None, "*": {"input": 1, "output": 2}}
    endpoint = providers.resolve("gateway:gpt-4o", _gateway(pricing))
    assert endpoint.price == pytest.approx((1e-6, 2e-6))  # falls back to "*"


@pytest.mark.parametrize(
    "entry",
    [
        {"input": 1},
        {"input": 1, "output": 2, "extra": 3},
        {"input": -1, "output": 2},
        {"input": "1", "output": 2},
        {"input": True, "output": 2},
        {"input": math.inf, "output": 2},
        [1, 2],
    ],
)
def test_a_malformed_entry_gives_no_price(entry):
    # `validate` rejects these first; resolution never crashes on them.
    endpoint = providers.resolve("gateway:m", _gateway({"m": entry}))
    assert endpoint.price is None


def test_a_zero_price_is_a_price():
    endpoint = providers.resolve(
        "gateway:m", _gateway({"m": {"input": 0, "output": 0}})
    )
    assert endpoint.price == (0.0, 0.0)


# ── validate ──────────────────────────────────────────────────────────────────


def test_validate_accepts_good_pricing():
    config = _config(
        models=["gateway:gpt-4o", "gateway:mistral-large"],
        provider=_gateway(
            {
                "gpt-4o": {"input": 2.5, "output": 10},
                "mistral-large": {"input": 0, "output": 6},  # ints and 0
                "*": {"input": 1e-1, "output": 4.0},
            }
        ),
    )
    assert validate(config) == ([], [])


def test_validate_accepts_star_alone():
    config = _config(provider=_gateway({"*": {"input": 1, "output": 1}}))
    assert validate(config) == ([], [])


@pytest.mark.parametrize(
    "pricing, message",
    [
        (
            [1, 2],
            "providers.gateway.pricing must be a mapping of model → {input, output}",
        ),
        ("cheap", "pricing must be a mapping"),
        ({"gpt-4o": 2.5}, "providers.gateway.pricing.gpt-4o must be {input: <USD>"),
        (
            {"gpt-4o": {"input": 2.5}},
            "providers.gateway.pricing.gpt-4o.output is required",
        ),
        ({"gpt-4o": {"output": 2.5}}, "pricing.gpt-4o.input is required"),
        ({"gpt-4o": {}}, "pricing.gpt-4o.input is required"),
        (
            {"gpt-4o": {"input": -1, "output": 2}},
            (
                "pricing.gpt-4o.input must be a number of USD per million tokens,"
                " 0 or more (got -1)"
            ),
        ),
        (
            {"gpt-4o": {"input": "2.5", "output": 2}},
            "pricing.gpt-4o.input must be a number",
        ),
        (
            {"gpt-4o": {"input": 1, "output": True}},
            "pricing.gpt-4o.output must be a number",
        ),
        (
            {"gpt-4o": {"input": 1, "output": math.inf}},
            "pricing.gpt-4o.output must be a number",
        ),
        (
            {"gpt-4o": {"input": math.nan, "output": 1}},
            "pricing.gpt-4o.input must be a number",
        ),
        (
            {"gpt-4o": {"input": 10**400, "output": 1}},
            "pricing.gpt-4o.input must be a number",
        ),
        (
            {"gpt-4o": {"inptu": 1, "output": 2}},
            "pricing.gpt-4o: unknown key 'inptu' — did you mean 'input'?",
        ),
        (
            {"gpt-4o": {"input": 1, "output": 2, "currency": "EUR"}},
            "pricing.gpt-4o: unknown key 'currency' (only input and output)",
        ),
        ({1: {"input": 1, "output": 2}}, "a model name must be text — quote it"),
        (
            {"": {"input": 1, "output": 2}},
            (
                "providers.gateway.pricing: an empty model name — use the name the"
                ' server knows, or "*" for every model'
            ),
        ),
    ],
)
def test_validate_rejects_bad_pricing(pricing, message):
    errors, _ = validate(_config(provider=_gateway(pricing)))
    assert any(message in e for e in errors), errors


def test_an_empty_model_name_is_not_called_non_text():
    errors, _ = validate(_config(provider=_gateway({"": {"input": 1, "output": 2}})))
    assert not any("must be text" in e for e in errors), errors


def test_a_null_entry_validates_and_falls_back_to_star():
    # `validate` and `resolve` agree: a null entry is absent, like a null setting.
    pricing = {"gpt-4o": None, "*": {"input": 1, "output": 2}}
    config = _config(provider=_gateway(pricing))
    assert validate(config) == ([], [])
    endpoint = providers.resolve("gateway:gpt-4o", config["providers"])
    assert endpoint.price == pytest.approx((1e-6, 2e-6))
    assert _est(config)["rows"][0]["est_cost"] is not None


def test_a_null_entry_without_star_leaves_the_model_unpriced():
    pricing = {"gpt-4o": None, "other": {"input": 1, "output": 2}}
    config = _config(models=["gateway:gpt-4o", "gateway:other"])
    config["providers"] = _gateway(pricing)
    errors, warnings = validate(config)
    assert errors == []
    assert warnings == [
        (
            'gateway:gpt-4o has no price in providers.gateway.pricing (and no "*"'
            " entry): its cost is unknown in --dry-run, and only what the server"
            " reports in a run"
        )
    ]
    assert providers.resolve("gateway:gpt-4o", config["providers"]).price is None
    assert _est(config)["missing_pricing"] == ["gateway:gpt-4o"]


def test_a_null_entry_for_an_unused_model_is_not_warned():
    pricing = {"gpt-4o": {"input": 1, "output": 2}, "typo": None}
    assert validate(_config(provider=_gateway(pricing))) == ([], [])


def test_a_null_star_is_no_star():
    pricing = {"gpt-4o": {"input": 1, "output": 2}, "*": None}
    config = _config(models=["gateway:gpt-4o", "gateway:other"])
    config["providers"] = _gateway(pricing)
    _, warnings = validate(config)
    assert any(w.startswith("gateway:other has no price") for w in warnings)


def test_a_null_pricing_is_absent_for_validate():
    config = _config(provider={"gateway": {**GATEWAY["gateway"], "pricing": None}})
    assert validate(config) == ([], [])


def test_pricing_under_a_builtin_server_validates():
    config = _config(
        models=["ollama:llama3.2"],
        provider={"ollama": {"pricing": {"llama3.2": {"input": 0, "output": 0.5}}}},
    )
    assert validate(config) == ([], [])


def test_validate_warns_on_a_price_for_an_unused_model():
    pricing = {
        "gpt-4o": {"input": 2.5, "output": 10},
        "gpt-4o-mni": {"input": 1, "output": 2},
    }
    config = _config(models=["gateway:gpt-4o", "gateway:gpt-4o-mini"])
    config["providers"] = _gateway({**pricing, "*": {"input": 1, "output": 1}})
    errors, warnings = validate(config)
    assert errors == []
    assert warnings == [
        (
            "providers.gateway.pricing.gpt-4o-mni: no gateway:gpt-4o-mni in models, the"
            " judge or the advisor, so this price is never used — did you mean"
            " 'gpt-4o-mini'?"
        )
    ]


def test_a_price_for_the_judge_or_the_advisor_is_used():
    pricing = {
        "gpt-4o": {"input": 2.5, "output": 10},
        "judge": {"input": 1, "output": 2},
        "advisor": {"input": 1, "output": 2},
    }
    config = _config(
        provider=_gateway(pricing),
        evaluation={"judge_model": "gateway:judge"},
        advanced_reco={"model": "gateway:advisor"},
    )
    assert validate(config) == ([], [])


def test_a_price_for_another_providers_model_is_unused():
    config = _config(
        models=["gateway:gpt-4o", "ollama:llama3.2"],
        provider={
            **_gateway(
                {
                    "gpt-4o": {"input": 1, "output": 1},
                    "llama3.2": {"input": 1, "output": 1},
                }
            ),
        },
    )
    _, warnings = validate(config)
    assert any("pricing.llama3.2: no gateway:llama3.2" in w for w in warnings)


def test_validate_warns_on_a_called_model_left_unpriced():
    config = _config(
        models=["gateway:gpt-4o", "gateway:mistral-large"],
        provider=_gateway({"gpt-4o": {"input": 2.5, "output": 10}}),
    )
    errors, warnings = validate(config)
    assert errors == []
    assert warnings == [
        (
            'gateway:mistral-large has no price in providers.gateway.pricing (and no "*"'
            " entry): its cost is unknown in --dry-run, and only what the server"
            " reports in a run"
        )
    ]


def test_an_unpriced_judge_is_warned_only_when_it_is_called():
    pricing = {"gpt-4o": {"input": 2.5, "output": 10}}
    config = _config(
        provider=_gateway(pricing), evaluation={"judge_model": "gateway:judge"}
    )
    assert validate(config) == ([], [])  # no llm_judge case: never called
    config["test_cases"].append(
        {
            "id": "j",
            "variables": {"text": "y"},
            "evaluation": "llm_judge",
            "criteria": "Says ok.",
        }
    )
    _, warnings = validate(config)
    assert any(w.startswith("gateway:judge has no price") for w in warnings)


def test_an_unpriced_auto_advisor_is_warned():
    pricing = {"gpt-4o": {"input": 2.5, "output": 10}}
    config = _config(
        provider=_gateway(pricing), advanced_reco={"model": "gateway:adv", "auto": True}
    )
    errors, warnings = validate(config)
    assert errors == []
    assert any(w.startswith("gateway:adv has no price") for w in warnings), warnings
    # Without `auto`, `run` never calls it: no coverage warning.
    config["advanced_reco"] = {"model": "gateway:adv"}
    assert validate(config) == ([], [])


def test_no_coverage_warning_without_pricing():
    assert validate(_config(provider=_gateway(None))) == ([], [])


def test_pricing_validation_stops_at_shape_errors():
    # A malformed entry: no misleading coverage warning on top of the error.
    config = _config(
        models=["gateway:gpt-4o", "gateway:other"],
        provider=_gateway({"gpt-4o": {"input": -1, "output": 1}}),
    )
    errors, warnings = validate(config)
    assert errors and not any("has no price" in w for w in warnings)


def test_no_unused_price_warning_on_shape_errors():
    config = _config(
        provider=_gateway(
            {
                "gpt-4o": {"input": -1, "output": 1},
                "typo": {"input": 1, "output": 1},
            }
        ),
    )
    errors, warnings = validate(config)
    assert errors and not any("never used" in w for w in warnings), warnings


# ── --dry-run estimate ────────────────────────────────────────────────────────


def _est(config):
    return estimate.estimate(config, {})


def test_a_priced_gateway_model_is_estimated_at_its_price():
    est = _est(_config())
    [row] = est["rows"]
    prompt_tok = row["est_prompt_tokens"]
    assert row["est_completion_tokens"] == 100
    assert row["est_cost"] == pytest.approx(prompt_tok * 2.5e-6 + 100 * 10e-6)
    assert est["total_cost"] == pytest.approx(row["est_cost"])
    assert est["missing_pricing"] == [] and est["unknown_models"] == []
    assert est["priced_local_models"] == ["gateway:gpt-4o"]
    assert est["local_models"] == []


def test_star_prices_a_model_in_the_estimate():
    est = _est(_config(models=["gateway:other"]))
    [row] = est["rows"]
    assert row["est_cost"] == pytest.approx(
        row["est_prompt_tokens"] * 1e-6 + 100 * 4e-6
    )


def test_repeats_multiply_the_priced_cost():
    once = _est(_config())["total_cost"]
    assert _est(_config(repeats=3))["total_cost"] == pytest.approx(3 * once)


def test_the_judge_on_the_gateway_is_priced():
    config = _config(
        provider=_gateway(
            {
                "gpt-4o": {"input": 2.5, "output": 10},
                "judge": {"input": 1, "output": 2},
            }
        ),
        evaluation={"judge_model": "gateway:judge", "judge_max_tokens": 50},
    )
    config["test_cases"][0] = {
        "id": "a",
        "variables": {"text": "x" * 40},
        "evaluation": "llm_judge",
        "criteria": "c" * 40,
    }
    est = _est(config)
    [row] = est["rows"]
    judge_prompt = row["est_prompt_tokens"] + 10 + 100  # prompt + criteria + reply
    assert row["est_judge_cost"] == pytest.approx(judge_prompt * 1e-6 + 50 * 2e-6)
    assert est["judge_cost"] == pytest.approx(row["est_judge_cost"])
    assert est["total_cost"] == pytest.approx(row["est_cost"] + row["est_judge_cost"])
    assert est["priced_local_models"] == ["gateway:gpt-4o", "gateway:judge"]


def test_an_unpriced_model_of_a_priced_provider_is_unknown():
    config = _config(
        models=["gateway:gpt-4o", "gateway:other"],
        provider=_gateway({"gpt-4o": {"input": 2.5, "output": 10}}),
    )
    est = estimate.estimate(config, {"openai/gpt-4o": {"prompt": 1, "completion": 1}})
    priced, unpriced = est["rows"]
    assert unpriced["est_cost"] is None
    assert est["missing_pricing"] == ["gateway:other"]
    # Never "not in the OpenRouter catalog": a gateway model never is.
    assert est["unknown_models"] == []
    assert est["total_cost"] == pytest.approx(priced["est_cost"])
    assert est["local_models"] == []
    assert est["priced_local_models"] == ["gateway:gpt-4o"]


def test_an_unpriced_judge_of_a_priced_provider_is_unknown():
    config = _config(
        provider=_gateway({"gpt-4o": {"input": 2.5, "output": 10}}),
        evaluation={"judge_model": "gateway:judge"},
    )
    config["test_cases"][0].update(evaluation="llm_judge", criteria="ok")
    est = _est(config)
    [row] = est["rows"]
    assert row["est_cost"] is not None and row["est_judge_cost"] is None
    assert est["missing_pricing"] == ["gateway:judge"]


def test_a_provider_without_pricing_still_costs_zero():
    est = _est(_config(provider=_gateway(None)))
    [row] = est["rows"]
    assert row["est_cost"] == 0.0 and est["total_cost"] == 0.0
    assert est["missing_pricing"] == []
    assert est["local_models"] == ["gateway:gpt-4o"]
    assert est["priced_local_models"] == []


def test_priced_and_openrouter_models_add_up():
    catalog = {"openai/gpt-4o-mini": {"prompt": 1e-7, "completion": 2e-7}}
    config = _config(models=["gateway:gpt-4o", "openai/gpt-4o-mini"])
    est = estimate.estimate(config, catalog)
    gateway, hosted = est["rows"]
    assert hosted["est_cost"] == pytest.approx(
        hosted["est_prompt_tokens"] * 1e-7 + 100 * 2e-7
    )
    assert est["total_cost"] == pytest.approx(gateway["est_cost"] + hosted["est_cost"])


def test_max_cost_usd_counts_gateway_prices():
    cost = _est(_config())["total_cost"]
    assert cost > 0
    assert _est(_config(max_cost_usd=cost / 2))["over_budget"] is True
    assert _est(_config(max_cost_usd=cost * 2))["over_budget"] is False
    # Unpriced (no `pricing`): $0, never over a budget.
    assert (
        _est(_config(provider=_gateway(None), max_cost_usd=0))["over_budget"] is False
    )


def test_the_auto_advisor_is_priced_from_its_provider():
    pricing = {
        "gpt-4o": {"input": 2.5, "output": 10},
        "advisor": {"input": 3, "output": 15},
    }
    config = _config(
        provider=_gateway(pricing),
        advanced_reco={"model": "gateway:advisor", "auto": True, "max_tokens": 200},
    )
    est = _est(config)
    advisor = est["advisor"]
    assert advisor["est_cost"] == pytest.approx(
        advisor["est_prompt_tokens"] * 3e-6 + 200 * 15e-6
    )
    assert est["total_cost"] == pytest.approx(
        est["rows"][0]["est_cost"] + advisor["est_cost"]
    )
    assert "gateway:advisor" in est["priced_local_models"]


def test_an_unpriced_auto_advisor_is_unknown():
    config = _config(
        provider=_gateway({"gpt-4o": {"input": 2.5, "output": 10}}),
        advanced_reco={"model": "gateway:advisor", "auto": True},
    )
    est = _est(config)
    assert est["advisor"]["est_cost"] is None
    assert est["missing_pricing"] == ["gateway:advisor"]


def _rendered(est) -> str:
    console = reporter.make_console()
    with console.capture() as capture:
        reporter.render_estimate(est, console)
    return capture.get()


def test_render_names_the_priced_models_and_the_total():
    est = _est(_config(max_cost_usd=10))
    out = _rendered(est)
    assert (
        "Priced from providers.gateway.pricing (USD per million tokens):"
        " gateway:gpt-4o." in out
    )
    assert f"Estimated total cost: {reporter.fmt_usd(est['total_cost'])}" in out
    assert "count $0 here" not in out
    assert "✓ Within budget" in out


def test_render_says_where_to_price_an_unpriced_gateway_model():
    config = _config(
        models=["gateway:gpt-4o", "gateway:other"],
        provider=_gateway({"gpt-4o": {"input": 2.5, "output": 10}}),
        max_cost_usd=10,
    )
    out = _rendered(_est(config))
    assert "The total leaves out gateway:other: no price, cost unknown." in out
    assert "Price gateway:other under providers.gateway.pricing" in out
    assert "<name>" not in out
    assert "Within budget without the unpriced models" in out
    assert "Unknown model" not in out


def test_render_names_each_provider_setting():
    config = _config(
        models=["gateway:gpt-4o", "ollama:llama3.2", "gateway:other", "ollama:qwen"],
        provider={
            **_gateway({"gpt-4o": {"input": 2.5, "output": 10}}),
            "ollama": {
                "pricing": {"llama3.2": {"input": 0.1, "output": 0.2}},
            },
        },
    )
    out = _rendered(_est(config))
    assert (
        "Priced from providers.gateway.pricing, providers.ollama.pricing (USD per"
        " million tokens): gateway:gpt-4o, ollama:llama3.2." in out
    )
    assert "Price gateway:other under providers.gateway.pricing (by model" in out
    assert "Price ollama:qwen under providers.ollama.pricing (by model" in out
    assert "<name>" not in out


def test_render_names_a_builtin_server_with_empty_pricing():
    config = _config(models=["ollama:llama3.2"], provider={"ollama": {"pricing": {}}})
    out = _rendered(_est(config))
    assert "Price ollama:llama3.2 under providers.ollama.pricing" in out


def test_render_keeps_the_zero_cost_note_without_pricing():
    out = _rendered(_est(_config(provider=_gateway(None))))
    assert "count $0 here (no OpenRouter price): gateway:gpt-4o." in out
    assert "Priced from" not in out


# ── --dry-run through the CLI ─────────────────────────────────────────────────


def _cli(argv) -> int:
    with pytest.raises(SystemExit) as exc:
        main.main(argv)
    return exc.value.code


def _write(tmp_path, config):
    path = tmp_path / "bench.yaml"
    path.write_text(yaml.safe_dump(config, allow_unicode=True))
    return path


def test_dry_run_cli_prices_the_gateway_without_any_request(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(
        openrouter,
        "fetch_models",
        lambda *a, **k: pytest.fail("no catalog fetch when every model is local"),
    )
    monkeypatch.setattr(httpx.Client, "post", lambda *a, **k: pytest.fail("no request"))
    path = _write(tmp_path, _config(max_cost_usd=10))
    assert _cli(["run", str(path), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Priced from providers.gateway.pricing" in out
    assert "Estimated total cost: $0.0010" in out  # ~12 × 2.5e-6 + 100 × 1e-5


def test_dry_run_cli_exits_1_over_budget_on_gateway_prices(
    tmp_path, monkeypatch, capsys
):
    path = _write(tmp_path, _config(max_cost_usd=0.0001))
    assert _cli(["run", str(path), "--dry-run"]) == 1
    assert "✗ Over budget" in capsys.readouterr().out


def test_dry_run_cli_unpriced_gateway_model_is_not_an_unknown_model(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(
        openrouter,
        "fetch_models",
        lambda *a, **k: {"openai/gpt-4o-mini": {"prompt": 1e-7, "completion": 1e-7}},
    )
    config = _config(
        models=["gateway:gpt-4o", "gateway:other", "openai/gpt-4o-mini"],
        provider=_gateway({"gpt-4o": {"input": 2.5, "output": 10}}),
    )
    assert _cli(["run", str(_write(tmp_path, config)), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Unknown model" not in out
    assert "The total leaves out gateway:other" in out


# ── run cost: openrouter_request ──────────────────────────────────────────────


def test_a_priced_endpoint_computes_the_cost(client_factory, completion, store):
    client = client_factory(completion("ok", prompt_tokens=1000, completion_tokens=200))
    result = openrouter_request(
        client, "Hi", "gateway:gpt-4o", providers_config=GATEWAY
    )
    assert result["cost"] == pytest.approx(1000 * 2.5e-6 + 200 * 10e-6)


def test_the_configured_price_wins_over_a_reported_cost(
    client_factory, completion, store
):
    body = completion("ok", prompt_tokens=1000, completion_tokens=200, cost=99.0)
    result = openrouter_request(
        client_factory(body), "Hi", "gateway:other", providers_config=GATEWAY
    )
    assert result["cost"] == pytest.approx(1000 * 1e-6 + 200 * 4e-6)


def test_without_a_price_the_reported_cost_is_kept(client_factory, completion, store):
    body = completion("ok", prompt_tokens=1000, completion_tokens=200, cost=0.5)
    priced_elsewhere = _gateway({"gpt-4o": {"input": 1, "output": 1}})
    for config in (_gateway(None), priced_elsewhere):
        result = openrouter_request(
            client_factory(body),
            "Hi",
            "gateway:other",
            providers_config=config,
            use_cache=False,
        )
        assert result["cost"] == 0.5


def test_a_server_without_usage_costs_zero_even_when_priced(client_factory, store):
    body = {"choices": [{"message": {"content": "ok"}}]}
    result = openrouter_request(
        client_factory(body), "Hi", "gateway:gpt-4o", providers_config=GATEWAY
    )
    assert result["cost"] == 0


def test_a_cache_hit_is_priced_with_the_current_pricing(
    client_factory, completion, store
):
    client = client_factory(completion("ok", prompt_tokens=1000, completion_tokens=200))
    first = openrouter_request(client, "Hi", "gateway:gpt-4o", providers_config=GATEWAY)
    assert not first["from_cache"]
    cheaper = _gateway({"gpt-4o": {"input": 1, "output": 2}})
    again = openrouter_request(client, "Hi", "gateway:gpt-4o", providers_config=cheaper)
    assert again["from_cache"] and len(client.calls) == 1
    assert again["cost"] == pytest.approx(1000 * 1e-6 + 200 * 2e-6)
    # No pricing any more: the cached server figures (cost 0 here).
    plain = openrouter_request(
        client, "Hi", "gateway:gpt-4o", providers_config=_gateway(None)
    )
    assert plain["from_cache"] and plain["cost"] == 0


def test_the_cache_stores_the_servers_figures(client_factory, completion, store):
    body = completion("ok", prompt_tokens=10, completion_tokens=5, cost=0.25)
    openrouter_request(
        client_factory(body), "Hi", "gateway:gpt-4o", providers_config=GATEWAY
    )
    [entry] = store.values()
    assert entry["cost"] == 0.25
    assert (entry["prompt_tokens"], entry["completion_tokens"]) == (10, 5)


def test_pricing_never_changes_the_cache_key(client_factory, completion, store):
    for config in (GATEWAY, _gateway(None), _gateway({"*": {"input": 9, "output": 9}})):
        openrouter_request(
            client_factory(completion("ok")),
            "Hi",
            "gateway:gpt-4o",
            providers_config=config,
        )
    assert len(store) == 1
    payload = {
        "model": "gateway:gpt-4o",
        "temperature": 0,
        "max_tokens": 4096,
        "messages": [{"role": "user", "content": "Hi"}],
        "base_url": "https://llm.example.com/v1",
    }
    assert list(store) == [cache.sha256_key(payload)]


def test_pricing_is_never_sent(client_factory, completion, store):
    client = client_factory(completion("ok"))
    openrouter_request(client, "Hi", "gateway:gpt-4o", providers_config=GATEWAY)
    body = client.calls[0]["json"]
    assert "pricing" not in json.dumps(body)
    assert "pricing" not in client.calls[0]["headers"]


def test_an_openrouter_model_keeps_its_reported_cost(client_factory, completion, store):
    body = completion("ok", prompt_tokens=1000, completion_tokens=200, cost=0.003)
    result = openrouter_request(
        client_factory(body), "Hi", "openai/gpt-4o", providers_config=GATEWAY
    )
    assert result["cost"] == 0.003


# ── run cost: the runner, end to end ──────────────────────────────────────────


def _reply(content, prompt_tokens, completion_tokens, cost=0.0):
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost": cost,
            },
        },
    )


@pytest.fixture
def posts(monkeypatch):
    """Fake ``httpx.Client.post``: answers by the model name in the request."""
    calls = []

    def install(replies):
        def post(self, **kwargs):
            calls.append(kwargs)
            return replies[kwargs["json"]["model"]]

        monkeypatch.setattr(httpx.Client, "post", post)
        return calls

    return install


def test_the_runner_records_the_priced_cost(posts, monkeypatch):
    monkeypatch.setenv("GATEWAY_API_KEY", "k")
    posts(
        {
            "gpt-4o": _reply("ok", 1000, 200, cost=7.0),  # reported cost ignored
            "judge": _reply('{"reasoning": "fine", "score": 5}', 500, 100),
        }
    )
    config = _config(
        provider=_gateway(
            {
                "gpt-4o": {"input": 2.5, "output": 10},
                "judge": {"input": 1, "output": 2},
            }
        ),
        evaluation={"judge_model": "gateway:judge"},
        concurrency=1,
    )
    config["test_cases"].append(
        {
            "id": "j",
            "variables": {"text": "y"},
            "evaluation": "llm_judge",
            "criteria": "Says ok.",
        }
    )
    [combo], _ = runner.run(config, use_cache=False)
    candidate = 1000 * 2.5e-6 + 200 * 10e-6
    judge = 500 * 1e-6 + 100 * 2e-6
    exact, judged = combo["test_cases"]
    assert exact["cost"] == pytest.approx(candidate)
    assert exact["judge_cost"] == 0
    assert judged["cost"] == pytest.approx(candidate)
    assert judged["judge_cost"] == pytest.approx(judge)
    assert judged["total_cost"] == pytest.approx(candidate + judge)
    assert sum(tc["total_cost"] for tc in combo["test_cases"]) == pytest.approx(
        2 * candidate + judge
    )


def test_run_cli_writes_the_priced_cost_to_the_record(
    posts, tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GATEWAY_API_KEY", "k")
    monkeypatch.setattr(cache, "get", lambda key: None)
    monkeypatch.setattr(cache, "set", lambda key, value: None)
    monkeypatch.setattr(
        openrouter, "fetch_local_models", lambda client, endpoint: ["gpt-4o"]
    )
    posts({"gpt-4o": _reply("ok", 1000, 200)})
    path = _write(tmp_path, _config())
    assert _cli(["run", str(path), "--no-keep-awake"]) == 0
    [record] = (tmp_path / "results").glob("*.json")
    data = json.loads(record.read_text())
    [case] = data["results"][0]["test_cases"]
    assert case["cost"] == pytest.approx(1000 * 2.5e-6 + 200 * 10e-6)
    assert "$0.004500" in capsys.readouterr().out  # the results table's cost


# ── init ──────────────────────────────────────────────────────────────────────


def _gateway_starter(**overrides):
    return starter.Starter(
        **{
            "name": "X",
            "connection": "gateway",
            "models": ["gateway:gpt-4o-mini"],
            "checks": ["exact_match"],
            "judge": "gateway:gpt-4o-mini",
            "advisor": "gateway:gpt-4o-mini",
            "auto_reco": False,
            "server": None,
            "scorer_file": None,
            "csv_file": None,
            **overrides,
        }
    )


def test_the_gateway_starter_shows_where_pricing_goes():
    text = starter.render(_gateway_starter())
    assert "    # pricing:   # USD per million tokens" in text
    assert '    #   "*": {input: 1.00, output: 4.00}' in text


def test_the_other_starters_have_no_pricing_comment():
    for connection, models, server in (
        ("openrouter", ["a/b"], None),
        ("local", ["ollama:qwen3:8b"], "ollama"),
    ):
        text = starter.render(
            _gateway_starter(
                connection=connection,
                models=models,
                judge=models[0],
                advisor=models[0],
                server=server,
            )
        )
        assert "pricing" not in text


def test_the_uncommented_pricing_example_validates_clean(tmp_path):
    text = starter.render(_gateway_starter())
    text = text.replace("    # pricing:", "    pricing:").replace(
        '    #   "*":', '      "*":'
    )
    (tmp_path / "b.yaml").write_text(text)
    config = main.load_config(str(tmp_path / "b.yaml"))
    assert validate(config) == ([], [])
    assert providers.resolve("gateway:gpt-4o-mini", config["providers"]).price == (
        pytest.approx((1e-6, 4e-6))
    )


# ── help text and the documented config shape ────────────────────────────────


def test_run_help_lists_every_provider_key():
    # The `run --help` epilog's provider key list stays in step with KEYS.
    text = " ".join(main._RUN_EPILOG.split())
    start = text.index("providers {name: {") + len("providers {name: {")
    listed = {k.strip() for k in text[start : text.index("}}", start)].split(",")}
    assert listed == providers.KEYS
    assert 'pricing: {model or "*": {input, output}}, USD per million tokens' in text


def test_run_help_mentions_pricing_for_dry_run(capsys):
    with pytest.raises(SystemExit):
        main.main(["run", "--help"])
    out = " ".join(capsys.readouterr().out.split())
    assert "providers.<name>.pricing, else $0" in out
    assert "request_interval, pricing}}" in out


def test_provider_config_typeddict_documents_every_key():
    from evalblink import schemas

    assert set(schemas.ProviderConfig.__annotations__) == providers.KEYS
