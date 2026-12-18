"""Live: the real command against real models.

Skipped unless EVALBLINK_LIVE_TESTS=1. Run by .github/workflows/live-tests.yml
weekly, by hand, and before each PyPI release. Needs OPENROUTER_API_KEY, and
better OPENAI_API_KEY or ANTHROPIC_API_KEY too: the tests then run on a small
paid model (under a cent in all) instead of a free one, which is often
rate-limited. They check evalblink, not the model: a wrong answer is fine, an
unscored case is not.
"""

from __future__ import annotations

import os

import pytest
import yaml
from e2e import evalblink, everything_written, records

from evalblink.providers import CLOUD

pytestmark = pytest.mark.skipif(
    os.environ.get("EVALBLINK_LIVE_TESTS") != "1",
    reason="live test; set EVALBLINK_LIVE_TESTS=1 and OPENROUTER_API_KEY",
)

FREE = [
    "google/gemma-4-31b-it:free",
    "z-ai/glm-5.3:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
    "liquid/lfm-3-1.7b:free",
]
VENDOR_MODELS = {
    "OPENAI_API_KEY": "openai:gpt-5.4-mini",
    "ANTHROPIC_API_KEY": "anthropic:claude-haiku-5-5",
}
NAMES = ("OPENROUTER_API_KEY", *VENDOR_MODELS)
KEYS = {n: k for n in NAMES if (k := (os.environ.get(n) or "").strip())}
PAID = [model for name, model in VENDOR_MODELS.items() if name in KEYS]


def _run(folder, *argv, **env):
    done = evalblink(folder, *argv, timeout=900, **{**KEYS, **env})
    # Never through an assert on the text: pytest would print the key.
    shown = done.out + done.err + everything_written(folder)
    leaked = [name for name, key in KEYS.items() if key in shown]
    assert leaked == [], "a key was shown or written"
    return done


def _write(folder, model, name="b.yaml", **config):
    config = {
        "name": "Live",
        "models": [model],
        "inference": {"max_tokens": 3000},
        "concurrency": 1,
        "request_interval": 3,
        "prompts": [{"id": "v1", "template": "{{ task }}"}],
        "keep_awake": False,
        **config,
    }
    (folder / name).write_text(yaml.safe_dump(config), encoding="utf-8")


def _case(case_id, task, evaluation, **fields):
    return {
        "id": case_id,
        "variables": {"task": task},
        "evaluation": evaluation,
        **fields,
    }


HELLO = _case(
    "hello", "Reply with the word hello.", "contains", expected_output="hello"
)


def _all_scored(folder):
    [combo] = records(folder)[-1]["results"]
    cases = combo["test_cases"]
    problems = [(c["id"], c.get("error")) for c in cases if c["match_score"] is None]
    assert cases and problems == []
    return combo


def _first_that_answers(models, tmp_path_factory):
    """``(model or None, why the others failed)``."""
    reasons = []
    for candidate in models:
        folder = tmp_path_factory.mktemp("probe")
        _write(folder, candidate, test_cases=[HELLO])
        done = _run(folder, "run", "b.yaml")
        if done.code == 0:
            return candidate, reasons
        reasons.append(f"{candidate}: {done.err[-400:]}")
    return None, reasons


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    assert KEYS, "no API key is set (in CI: the repository's secrets)"
    free = FREE if "OPENROUTER_API_KEY" in KEYS else []
    found, reasons = _first_that_answers([*PAID, *free], tmp_path_factory)
    assert found, "no model answers:\n" + "\n".join(reasons)
    return found


def test_openrouter(tmp_path_factory):
    assert "OPENROUTER_API_KEY" in KEYS, "OPENROUTER_API_KEY is not set"
    found, reasons = _first_that_answers(FREE, tmp_path_factory)
    if not found and PAID and all("Rate-limited" in reason for reason in reasons):
        pytest.skip("every free model is rate-limited; the paid ones ran")
    assert found, "no free model answers:\n" + "\n".join(reasons)


def test_the_modes_the_judge_and_the_cache(model, tmp_path):
    cases = [
        HELLO,
        _case(
            "label",
            "Label 'I was charged twice' as billing or bug. Reply with the label only.",
            "exact_match",
            expected_output="billing",
        ),
        _case(
            "json",
            'Reply with this JSON only: {"city": "Paris"}',
            "json_match",
            expected_output={"city": "Paris"},
        ),
        _case(
            "judged",
            "Say thank you in one short sentence.",
            "llm_judge",
            criteria="The reply thanks someone.",
        ),
    ]
    _write(tmp_path, model, test_cases=cases, evaluation={"judge_model": model})
    assert _run(tmp_path, "run", "b.yaml", "--dry-run").code == 0
    done = _run(tmp_path, "run", "b.yaml")
    assert done.code == 0, done
    first = _all_scored(tmp_path)
    assert first["score"] > 0 and first["latency_p50_s"] > 0

    # The rerun replays the same replies, without a working key.
    again = _run(tmp_path, "run", "b.yaml", **dict.fromkeys(KEYS, "not-a-key"))
    assert again.code == 0, again
    replies = [
        [c["response"] for c in r["results"][0]["test_cases"]]
        for r in records(tmp_path)
    ]
    assert replies[0] == replies[1]
    assert _run(tmp_path, "compare", "--fail-on-regression", "0").code == 0


def test_a_real_gateway(model, tmp_path):
    """The model's server declared as a company gateway. OpenAI's refuses
    ``max_tokens`` and Claude ``temperature``: the request must adapt."""
    vendor, _, name = model.rpartition(":") if model in PAID else ("", "", model)
    url = CLOUD[vendor]["base_url"] if vendor else "https://openrouter.ai/api/v1"
    variable = CLOUD[vendor]["api_key_env"] if vendor else "OPENROUTER_API_KEY"
    gateway = {"gw": {"base_url": url, "api_key_env": "GW_KEY"}}
    _write(tmp_path, f"gw:{name}", providers=gateway, test_cases=[HELLO])
    no_keys = dict.fromkeys(KEYS, "")
    done = _run(tmp_path, "run", "b.yaml", **no_keys, GW_KEY=KEYS[variable])
    assert done.code == 0, done
    _all_scored(tmp_path)


def test_advice_from_a_failed_run(model, tmp_path):
    never = _case("no", "Say hi.", "contains", expected_output="a purple elephant")
    reco = {"model": model, "max_tokens": 6000}
    _write(tmp_path, model, test_cases=[never], advanced_reco=reco)
    assert _run(tmp_path, "run", "b.yaml").code == 0
    done = _run(tmp_path, "advanced-reco", "b.yaml")
    assert done.code == 0 and list(tmp_path.glob("results/*.reco-*.md")), done


@pytest.mark.parametrize("variable, vendor", sorted(VENDOR_MODELS.items()))
def test_a_vendors_endpoint(variable, vendor, tmp_path):
    """With its key, one small paid call; without, the refusal must be clear."""
    _write(tmp_path, vendor, test_cases=[HELLO])
    done = _run(tmp_path, "run", "b.yaml", **{variable: KEYS.get(variable, "bad-key")})
    if variable in KEYS:
        assert done.code == 0, done
        _all_scored(tmp_path)
    else:
        assert done.code == 1 and "key" in done.err.lower(), done
        assert "HTTP 40" in done.err, done
