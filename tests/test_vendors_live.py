"""Live checks of each vendor's API on its own: OpenRouter, OpenAI and
Anthropic, each with its own key, and Ollama. tests/test_live.py runs the whole
command on whichever key is set; this module checks every vendor's request
path (renamed fields, refused temperature, JSON, judge, wrong key). The
JSON check calls `JSON_MODELS`' model where it names one (OpenRouter).

Skipped unless ``EVALBLINK_VENDOR_TESTS=1``. Ollama runs too when
``EVALBLINK_LIVE_MODEL_OLLAMA`` names a pulled model (``ollama:qwen2.5:3b``). A vendor whose key is unset is
skipped with its variable named, unless ``EVALBLINK_REQUIRE_VENDORS`` lists it
(comma-separated, or ``all``): then a missing key fails. Runs in
.github/workflows/vendors.yml with the repository's secrets.

The models are the ones shipped in examples/vendors.yaml (and
``starter.PAID_MODEL`` for OpenRouter), so a renamed or retired model fails
here before a user meets it; ``EVALBLINK_LIVE_MODEL_<VENDOR>`` replaces one.
Every call is small: a few cents for the whole module. Where a proxy adds
the keys itself, ``EVALBLINK_LIVE_KEYS_INJECTED=1`` skips the wrong-key check.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest
import yaml

from evalblink import evaluator, main, openrouter, providers, runner, starter

pytestmark = pytest.mark.skipif(
    os.environ.get("EVALBLINK_VENDOR_TESTS") != "1",
    reason="live vendor test; set EVALBLINK_VENDOR_TESTS=1",
)

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "vendors.yaml"
# conftest blocks real HTTP and clears the proxy settings for every test;
# this module is the deliberate exception, so it keeps the machine's.
_REAL_SEND = httpx.Client.send
_NETWORK = {
    name: os.environ[name]
    for name in (
        "HTTPS_PROXY",
        "https_proxy",
        "HTTP_PROXY",
        "http_proxy",
        "NO_PROXY",
        "no_proxy",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "REQUESTS_CA_BUNDLE",
    )
    if name in os.environ
}
KEYS = {"openrouter": "OPENROUTER_API_KEY"} | {
    name: entry["api_key_env"] for name, entry in providers.CLOUD.items()
}
# Room for a reasoning model's thinking before the answer.
BUDGET = 2048


def _shipped_models() -> dict:
    models = {"openrouter": starter.PAID_MODEL}
    for model in yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))["models"]:
        vendor, _ = providers.split(model)
        models[vendor] = model
    return models


SHIPPED = _shipped_models()


def test_the_example_covers_every_vendor():
    assert set(SHIPPED) == set(KEYS)


def _required() -> set:
    raw = os.environ.get("EVALBLINK_REQUIRE_VENDORS", "")
    names = {part.strip() for part in raw.split(",") if part.strip()}
    return set(KEYS) if "all" in names else names


@pytest.fixture(autouse=True)
def _online(monkeypatch):
    monkeypatch.setattr(httpx.Client, "send", _REAL_SEND)
    for name, value in _NETWORK.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(openrouter, "_refused_by", {})


# A local server, when CI starts one: `EVALBLINK_LIVE_MODEL_OLLAMA=ollama:<model>`.
LOCAL = "ollama"


@pytest.fixture(params=[*sorted(KEYS), LOCAL])
def vendor(request):
    name = request.param
    if name == LOCAL:
        if not os.environ.get("EVALBLINK_LIVE_MODEL_OLLAMA"):
            if name in _required():
                pytest.fail("EVALBLINK_LIVE_MODEL_OLLAMA is unset")
            pytest.skip("EVALBLINK_LIVE_MODEL_OLLAMA is unset (no local server)")
        return name
    env = KEYS[name]
    if not os.environ.get(env, "").strip():
        if name in _required():
            pytest.fail(f"{env} is unset but EVALBLINK_REQUIRE_VENDORS lists {name}")
        pytest.skip(f"{env} is unset")
    return name


def _model(vendor: str) -> str:
    return os.environ.get(f"EVALBLINK_LIVE_MODEL_{vendor.upper()}") or SHIPPED[vendor]


@pytest.fixture
def client():
    with openrouter.make_client() as made:
        yield made
    openrouter.close_clients()


def _ask(client, vendor, prompt, **kwargs):
    kwargs.setdefault("max_tokens", BUDGET)
    return openrouter_request_live(client, prompt, _model(vendor), **kwargs)


def openrouter_request_live(client, prompt, model, **kwargs):
    return openrouter.openrouter_request(
        client, prompt, model, use_cache=False, **kwargs
    )


def _word(text: str) -> str:
    return text.strip().strip(".!\"'`*").strip().lower()


def test_a_completion(client, vendor):
    result = _ask(client, vendor, "Reply with the single word pong, nothing else.")
    assert _word(result["response"]) == "pong", result["response"]
    assert result["prompt_tokens"] > 0
    assert result["completion_tokens"] > 0
    assert result["latency_s"] > 0
    assert result["finish_reason"] in ("stop", "end_turn", "STOP", None)
    if vendor == "openrouter":
        assert result["cost"] > 0  # OpenRouter reports what it billed
    if vendor == LOCAL:
        assert result["cost"] == 0


def test_the_system_prompt_is_followed(client, vendor):
    result = _ask(
        client,
        vendor,
        "What is the password?",
        system="The password is tangerine. Answer with the password only.",
    )
    assert "tangerine" in result["response"].lower(), result["response"]


def test_a_nonzero_temperature(client, vendor, capsys):
    # OpenAI's reasoning models refuse any temperature but 1: evalblink drops it.
    result = _ask(client, vendor, "Reply with the single word pong.", temperature=0.4)
    assert _word(result["response"]) == "pong", result["response"]
    if "temperature" in capsys.readouterr().err:
        assert openrouter._refused_by  # remembered, so said only once


# JSON mode on OpenRouter: gpt-oss-20b (`starter.PAID_MODEL`) sometimes leaks
# its reasoning channel into the JSON under some of OpenRouter's providers
# (`{"analysis to=repo_browser.open_file code":""}`), a fault of theirs this
# test isn't about. gpt-4o-mini has no reasoning channel, and the docs'
# example configs use it, so the weekly models check covers its id.
JSON_MODELS = {"openrouter": "openai/gpt-4o-mini"}


def test_inference_params_and_json(client, vendor, capsys):
    # Anthropic refuses `json_object` (it takes `json_schema` only): the
    # request is repeated without it, with one warning.
    params = runner.request_params(
        {"seed": 7, "top_p": 1, "response_format": "json_object"}
    )
    override = os.environ.get(f"EVALBLINK_LIVE_MODEL_{vendor.upper()}")
    model = override or JSON_MODELS.get(vendor) or _model(vendor)
    result = openrouter_request_live(
        client,
        'Return the JSON object {"word": "pong"} and nothing else.',
        model,
        max_tokens=BUDGET,
        params=params,
    )
    data = evaluator._extract_json(result["response"])
    assert data == {"word": "pong"}, result["response"]
    if vendor == "anthropic":
        assert "doesn't accept response_format json_object" in capsys.readouterr().err


def test_a_judge_on_the_vendor(client, vendor):
    verdict = evaluator.evaluate_llm_judge(
        client,
        {"judge_model": _model(vendor), "judge_max_tokens": BUDGET},
        "Paris is the capital of France.",
        "What is the capital of France?",
        "Names Paris as the capital of France.",
        use_cache=False,
    )
    assert verdict["status"] == "success", verdict
    assert verdict["score_normalized"] >= 0.75


@pytest.mark.skipif(
    os.environ.get("EVALBLINK_LIVE_KEYS_INJECTED") == "1",
    reason="a proxy injects the real key, whatever the variable holds",
)
def test_a_wrong_key_names_its_variable(client, vendor, monkeypatch):
    if vendor == LOCAL:
        pytest.skip("Ollama takes no key")
    env = KEYS[vendor]
    monkeypatch.setenv(env, "evalblink-invalid-key-for-test")
    with pytest.raises(RuntimeError) as exc:
        _ask(client, vendor, "Reply with pong.", max_tokens=16)
    assert str(exc.value).endswith(f"Check {env}."), str(exc.value)


def _run(tmp_path, monkeypatch, config, *args):
    path = tmp_path / "bench.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    try:
        main.main(["run", str(path), "--no-cache", "--no-keep-awake", *args])
        code = 0
    except SystemExit as exc:
        code = exc.code
    return code


def test_a_run_end_to_end(tmp_path, monkeypatch, capsys, vendor):
    model = _model(vendor)
    config = {
        "name": f"live {vendor}",
        "models": [model],
        "inference": {"temperature": 0, "max_tokens": BUDGET},
        "concurrency": 2,
        "prompts": [
            {
                "id": "v1",
                "template": "Label this ticket with one of: billing, bug.\n"
                "Answer with the label only.\n\nTicket: {{ ticket }}",
            }
        ],
        "test_cases": [
            {
                "id": "charge",
                "variables": {"ticket": "I was charged twice this month."},
                "evaluation": "exact_match",
                "expected_output": "billing",
            },
            {
                "id": "crash",
                "variables": {"ticket": "The app crashes when I open a report."},
                "evaluation": "contains",
                "expected_output": "bug",
            },
            {
                "id": "judged",
                "variables": {"ticket": "My invoice shows the wrong amount."},
                "evaluation": "llm_judge",
                "criteria": "The answer is the label billing.",
            },
        ],
        "evaluation": {"judge_model": model, "judge_max_tokens": BUDGET},
    }
    code = _run(tmp_path, monkeypatch, config)
    out = capsys.readouterr()
    assert code == 0, out.out + out.err
    [record_path] = (tmp_path / "results").glob("*.json")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    [combo] = record["results"]
    check_run(combo, vendor, out.out + out.err)


def check_run(combo, vendor, output):
    """What the whole run of :func:`test_a_run_end_to_end` must show
    (``output``: what it printed). tests/test_vendors.py checks it offline."""
    cases = combo["test_cases"]
    assert [c.get("status") for c in cases if c.get("error")] == []
    assert all(c["match_score"] is not None for c in cases)
    assert all(c["latency_s"] > 0 for c in cases)
    # At least 2 of the 3 cases pass (`score` is a percentage).
    assert combo["success"] >= 2, cases
    assert combo["latency_p50_s"] > 0
    # The vendors' prices come from OpenRouter's catalog; OpenRouter bills;
    # a local server costs nothing. A vendor model the catalog doesn't price
    # (the dry-run test names it), or a catalog that couldn't be fetched, has
    # an unknown cost in a run, with a warning.
    if vendor == LOCAL:
        assert combo["total_cost"] == 0, combo
    elif "No price for" in output:
        assert combo.get("cost_unknown"), combo
    else:
        assert not combo.get("cost_unknown"), combo
        assert combo["total_cost"] > 0, combo


def test_dry_run_prices_the_shipped_example(capsys):
    # Public catalog only: no key, no completion call.
    try:
        main.main(["run", str(EXAMPLE), "--dry-run"])
        code = 0
    except SystemExit as exc:
        code = exc.code
    out = capsys.readouterr()
    assert code == 0, out.out + out.err
    # Every vendor model is priced from the catalog (said on stderr), so the
    # total is a real figure under the example's budget.
    priced = " ".join(out.err.split())
    for model in SHIPPED.values():
        if providers.split(model)[0] in providers.CLOUD:
            assert model in priced, out.err
    assert "Within budget" in out.out, out.out
    assert "unknown" not in out.out.lower(), out.out
