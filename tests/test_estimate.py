"""Unit tests for the offline cost estimator (``evalblink run --dry-run``).

Pure logic — no network. Each test feeds a config plus a fake pricing catalog
(the shape ``openrouter.fetch_models`` returns) and asserts the estimate.
"""

from __future__ import annotations

from evalblink import estimate
from evalblink.estimate import _est_tokens
from evalblink.schemas import DEFAULT_JUDGE_MAX_TOKENS as JUDGE_MAX_TOKENS
from evalblink.schemas import DEFAULT_MAX_TOKENS


def _meta(prompt=0.0, completion=0.0, context_length=8000):
    return {
        "prompt": prompt,
        "completion": completion,
        "context_length": context_length,
    }


def _config(test_cases, evaluation=None, max_tokens=100, max_cost_usd=None):
    config = {
        "name": "Estimate Test",
        "inference": {"temperature": 0, "max_tokens": max_tokens},
        "models": ["m/x"],
        "prompts": [{"id": "v1", "template": "{{ q }}"}],
        "variables": {},
        "test_cases": test_cases,
    }
    if evaluation is not None:
        config["evaluation"] = evaluation
    if max_cost_usd is not None:
        config["max_cost_usd"] = max_cost_usd
    return config


def test_null_inference_uses_default_max_tokens():
    # A bare `inference:` line in YAML parses as None.
    config = _config(
        [{"id": "c1", "variables": {"q": "abcd"}, "evaluation": "exact_match"}]
    )
    config["inference"] = None
    est = estimate.estimate(config, {"m/x": _meta()})
    assert est["rows"][0]["est_completion_tokens"] == DEFAULT_MAX_TOKENS


def test_est_tokens_heuristic():
    assert _est_tokens("") == 0
    assert _est_tokens("a") == 1  # ceil(1/4) floored to min 1
    assert _est_tokens("a" * 8) == 2  # 8 chars / 4


def test_exact_match_cost_uses_prompt_and_completion_pricing():
    config = _config(
        [
            {"id": "c1", "variables": {"q": "abcd"}, "evaluation": "exact_match"},
            {"id": "c2", "variables": {"q": "efgh"}, "evaluation": "exact_match"},
        ],
        max_tokens=10,
    )
    models_meta = {"m/x": _meta(prompt=2.0, completion=3.0)}
    est = estimate.estimate(config, models_meta)

    [row] = est["rows"]
    # Each rendered prompt is 4 chars → 1 prompt token; 2 cases → 2 prompt tokens.
    assert row["est_prompt_tokens"] == 2
    assert row["est_completion_tokens"] == 20  # 2 cases × max_tokens 10
    # cost = 2 prompt_tok * 2.0 + 20 completion_tok * 3.0
    assert row["est_cost"] == 2 * 2.0 + 20 * 3.0
    assert row["est_judge_cost"] == 0.0
    assert est["judge_cost"] == 0.0
    assert est["total_cost"] == row["est_cost"]


def test_llm_judge_adds_judge_cost():
    evaluation = {"judge_model": "j/m", "judge_threshold": 0.7}
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "abcd"},
                "evaluation": "llm_judge",
                "criteria": "be good",
            }
        ],
        evaluation=evaluation,
        max_tokens=10,
    )
    models_meta = {
        "m/x": _meta(prompt=1.0, completion=1.0),
        "j/m": _meta(prompt=2.0, completion=4.0),
    }
    est = estimate.estimate(config, models_meta)
    [row] = est["rows"]

    assert row["est_judge_cost"] > 0
    # Judge completion is the fixed JUDGE_MAX_TOKENS at the judge's completion price.
    assert est["judge_cost"] == row["est_judge_cost"]
    # Total includes both candidate and judge cost.
    assert est["total_cost"] == row["est_cost"] + row["est_judge_cost"]
    # Sanity: judge cost includes the fixed completion budget.
    assert row["est_judge_cost"] >= JUDGE_MAX_TOKENS * 4.0


def test_missing_pricing_is_recorded_and_left_out_of_the_total():
    config = _config(
        [{"id": "c1", "variables": {"q": "abcd"}, "evaluation": "exact_match"}],
    )
    est = estimate.estimate(config, models_meta={})  # no pricing for m/x
    assert est["missing_pricing"] == ["m/x"]
    assert est["rows"][0]["est_cost"] is None  # unknown, not a free $0
    assert est["total_cost"] == 0.0


def test_an_unknown_model_has_no_cost_and_stays_out_of_the_total():
    config = _config(
        [{"id": "c1", "variables": {"q": "abcd"}, "evaluation": "exact_match"}],
        max_tokens=10,
    )
    config["models"] = ["m/x", "m/typo"]
    est = estimate.estimate(config, {"m/x": _meta(prompt=1.0, completion=1.0)})
    known, unknown = est["rows"]
    assert known["est_cost"] == 11.0 and unknown["est_cost"] is None
    assert unknown["est_prompt_tokens"] == 1  # tokens are still estimated
    assert est["total_cost"] == 11.0
    assert [u["model"] for u in est["unknown_models"]] == ["m/typo"]


def test_an_unpriced_judge_leaves_the_judge_cost_unknown():
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "abcd"},
                "evaluation": "llm_judge",
                "criteria": "x",
            },
            {"id": "c2", "variables": {"q": "abcd"}, "evaluation": "exact_match"},
        ],
        evaluation={"judge_model": "j/none"},
        max_tokens=10,
    )
    meta = {"m/x": _meta(prompt=1.0, completion=1.0), "j/none": _meta(None, None)}
    est = estimate.estimate(config, meta)
    [row] = est["rows"]
    assert row["est_cost"] == 22.0 and row["est_judge_cost"] is None
    assert est["total_cost"] == 22.0 and est["judge_cost"] == 0.0
    assert est["missing_pricing"] == ["j/none"]


def test_over_budget_flag():
    config = _config(
        [{"id": "c1", "variables": {"q": "abcd"}, "evaluation": "exact_match"}],
        max_tokens=10,
        max_cost_usd=0.0,
    )
    models_meta = {"m/x": _meta(prompt=1.0, completion=1.0)}
    est = estimate.estimate(config, models_meta)
    assert est["max_cost_usd"] == 0.0
    assert est["total_cost"] > 0
    assert est["over_budget"] is True


def test_within_budget_flag():
    config = _config(
        [{"id": "c1", "variables": {"q": "abcd"}, "evaluation": "exact_match"}],
        max_tokens=10,
        max_cost_usd=1000.0,
    )
    models_meta = {"m/x": _meta(prompt=1.0, completion=1.0)}
    est = estimate.estimate(config, models_meta)
    assert est["over_budget"] is False


def test_no_budget_means_not_over_budget():
    config = _config(
        [{"id": "c1", "variables": {"q": "abcd"}, "evaluation": "exact_match"}],
    )
    models_meta = {"m/x": _meta(prompt=1.0, completion=1.0)}
    est = estimate.estimate(config, models_meta)
    assert est["max_cost_usd"] is None
    assert est["over_budget"] is False


def test_negative_or_unknown_catalog_price_is_missing_pricing():
    # openrouter/* routers are priced -1 in the catalog; fetch_models maps that
    # to None, and the estimate must exclude + warn, never go negative.
    config = _config(
        [{"id": "t", "evaluation": "exact_match", "variables": {"q": "x"}}],
        max_cost_usd=0.0,
    )
    for meta in (
        {"prompt": None, "completion": None},
        {"prompt": 0.1, "completion": None},
    ):
        est = estimate.estimate(config, {"m/x": {**meta, "context_length": 1}})
        assert est["missing_pricing"] == ["m/x"]
        assert est["total_cost"] == 0.0
        assert est["over_budget"] is False


def test_budgets_are_capped_at_the_models_output_limit():
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "a"},
                "evaluation": "llm_judge",
                "criteria": "x",
            },
            {
                "id": "c2",
                "variables": {"q": "b"},
                "evaluation": "llm_judge",
                "criteria": "x",
            },
        ],
        evaluation={"judge_model": "j/x"},
        max_tokens=5000,
    )
    meta = {
        "m/x": {**_meta(completion=1.0), "max_output": 2048},
        "j/x": {**_meta(prompt=1.0, completion=1.0), "max_output": 1000},
    }
    est = estimate.estimate(config, meta)
    assert est["rows"][0]["est_completion_tokens"] == 2 * 2048
    assert est["over_output_limit"] == [
        {
            "model": "m/x",
            "setting": "inference.max_tokens",
            "budget": 5000,
            "limit": 2048,
        },
        {
            "model": "j/x",
            "setting": "evaluation.judge_max_tokens",
            "budget": JUDGE_MAX_TOKENS,
            "limit": 1000,
        },
    ]
    assert est["rows"][0]["est_cost"] == 2 * 2048  # candidate prompts are free
    # The judge reads the prompt, the criteria and the capped candidate reply.
    judge_in = 2 * (_est_tokens("a") + _est_tokens("x") + 2048)
    assert est["judge_cost"] == judge_in + 2 * 1000
    at_limit = estimate.estimate(
        config,
        {
            "m/x": {**_meta(), "max_output": 5000},
            "j/x": {**_meta(), "max_output": JUDGE_MAX_TOKENS},
        },
    )
    assert at_limit["over_output_limit"] == []
    assert at_limit["rows"][0]["est_completion_tokens"] == 2 * 5000
