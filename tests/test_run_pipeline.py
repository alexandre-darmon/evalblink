"""End-to-end pipeline tests: drive the real ``runner.run`` for every eval mode.

No network — the two API seams (``runner.openrouter_request`` for candidate calls,
``evaluator.openrouter_request`` for judge calls) are monkeypatched with queued
canned bodies. Each test runs a config through ``runner.run`` and, where relevant,
on through ``analysis.summarize`` and ``reporter.write`` to prove the report is
correct for that mode.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import httpx
import pytest

from evalblink import analysis, estimate, evaluator, reporter, runner
from evalblink.validator import validate


def _resp(content, cost=0.0):
    """A candidate/judge completion as ``openrouter_request`` returns it."""
    return {
        "response": content,
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "cost": cost,
        "from_cache": False,
    }


def _run(monkeypatch, config, candidate_responses, judge_responses=None):
    cand = iter(candidate_responses)

    def fake_candidate(client, prompt, model, *a, **k):
        return next(cand)

    monkeypatch.setattr(runner, "openrouter_request", fake_candidate)

    if judge_responses is not None:
        jud = iter(judge_responses)

        def fake_judge(client, *a, **k):
            item = next(jud)
            if isinstance(item, Exception):
                raise item
            return item

        monkeypatch.setattr(evaluator, "openrouter_request", fake_judge)

    results, _ = runner.run(config)
    return results


def _config(test_cases, evaluation=None, prompt=None):
    config = {
        "name": "Pipeline Test",
        "inference": {"temperature": 0, "max_tokens": 50},
        "models": ["m/x"],
        "prompts": [prompt or {"id": "v1", "template": "{{ q }}"}],
        "variables": {},
        "test_cases": test_cases,
        # Force sequential execution so iterator-based mocks remain deterministic.
        "concurrency": 1,
    }
    if evaluation is not None:
        config["evaluation"] = evaluation
    return config


# --- exact_match ----------------------------------------------------------


def test_exact_match_pipeline(monkeypatch):
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "a"},
                "expected_output": "order",
                "evaluation": "exact_match",
                "tags": ["easy"],
            },
            {
                "id": "c2",
                "variables": {"q": "b"},
                "expected_output": "order",
                "evaluation": "exact_match",
                "tags": ["edge"],
            },
        ]
    )
    [combo] = _run(monkeypatch, config, [_resp("order"), _resp("nope")])
    assert combo["success"] == 1
    assert combo["scored"] == 2
    assert combo["errors"] == 0
    assert combo["score"] == 50.0
    statuses = {tc["id"]: tc["status"] for tc in combo["test_cases"]}
    assert statuses == {"c1": "scored", "c2": "scored"}


def test_text_check_pipeline_scores_pass_or_fail(monkeypatch):
    def case(i, evaluation, expected):
        return {
            "id": f"c{i}",
            "variables": {"q": str(i)},
            "evaluation": evaluation,
            "expected_output": expected,
        }

    config = _config(
        [
            case(1, "contains", "30 days"),
            case(2, "not_contains", ["guarantee"]),
            case(3, "regex", r"ORD-\d{5}"),
            case(4, "contains", ["refund", "30 days"]),
        ]
    )
    replies = ["Within 30 days.", "We guarantee it.", "Order ORD-12345", "30 days"]
    [combo] = _run(monkeypatch, config, [_resp(r) for r in replies])
    got = {
        tc["id"]: (tc["match_result"], tc["match_score"]) for tc in combo["test_cases"]
    }
    assert got == {
        "c1": (True, 1.0),
        "c2": (False, 0.0),
        "c3": (True, 1.0),
        "c4": (False, 0.0),  # "refund" is missing
    }
    assert (combo["success"], combo["scored"], combo["errors"]) == (2, 4, 0)


# Absent key, and a bare `inference:` line in YAML (parsed as None).
@pytest.mark.parametrize("inference", ["absent", None])
def test_missing_inference_block_uses_defaults(monkeypatch, inference):
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "a"},
                "expected_output": "order",
                "evaluation": "exact_match",
            }
        ]
    )
    if inference == "absent":
        del config["inference"]
    else:
        config["inference"] = inference
    seen = []

    def fake_candidate(client, prompt, model, temperature, max_tokens, *a, **k):
        seen.append((temperature, max_tokens))
        return _resp("order")

    monkeypatch.setattr(runner, "openrouter_request", fake_candidate)
    results, _ = runner.run(config)
    assert seen == [(0, 100)]
    assert results[0]["score"] == 100.0

    data = reporter._build_data(config, results, "2026-01-01_00-00")
    assert (data["temperature"], data["max_tokens"]) == (0, 100)


# --- weighted_match -------------------------------------------------------


def test_weighted_match_pipeline(monkeypatch):
    evaluation = {
        "quality_threshold": 0.5,
        "variables": [
            {"name": "use_case", "weight": 0.5},
            {"name": "percent", "weight": 0.25, "tolerance": 0.2},
            {"name": "order", "weight": 0.25},
        ],
    }
    expected = [{"use_case": "A", "percent": 0.5, "order": 1}]
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "x"},
                "expected_output": expected,
                "evaluation": "weighted_match",
                "tags": ["w"],
            }
        ],
        evaluation=evaluation,
    )
    # Candidate echoes the expected array exactly → perfect score of 1.0.
    [combo] = _run(monkeypatch, config, [_resp(json.dumps(expected))])
    tc = combo["test_cases"][0]
    assert tc["match_score"] == 1.0
    assert tc["match_result"] is True
    assert combo["scored"] == 1
    assert combo["errors"] == 0


# --- llm_judge: success ---------------------------------------------------


def test_llm_judge_pipeline_pass_and_fail(monkeypatch):
    evaluation = {"judge_model": "j/m", "judge_threshold": 0.7}
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "x"},
                "evaluation": "llm_judge",
                "criteria": "be good",
                "tags": ["j"],
            },
            {
                "id": "c2",
                "variables": {"q": "y"},
                "evaluation": "llm_judge",
                "criteria": "be good",
                "tags": ["j"],
            },
        ],
        evaluation=evaluation,
    )
    [combo] = _run(
        monkeypatch,
        config,
        candidate_responses=[_resp("answer one"), _resp("answer two")],
        judge_responses=[
            _resp(json.dumps({"reasoning": "great", "score": 5})),
            _resp(json.dumps({"reasoning": "poor", "score": 1})),
        ],
    )
    assert combo["success"] == 1  # score 5 passes, score 1 fails
    assert combo["scored"] == 2
    assert combo["errors"] == 0
    assert combo["score"] == 50.0


# --- llm_judge: pipeline failure (the conflation fix) ---------------------


def test_llm_judge_pipeline_failure_excluded_from_scoring(monkeypatch):
    evaluation = {"judge_model": "j/m", "judge_threshold": 0.7}
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "x"},
                "evaluation": "llm_judge",
                "criteria": "be good",
                "tags": ["edge_case"],
            }
        ],
        evaluation=evaluation,
    )
    # Judge returns malformed JSON → pipeline error, not a real 0.
    [combo] = _run(
        monkeypatch,
        config,
        candidate_responses=[_resp("an answer")],
        judge_responses=[_resp("{not json")],
    )
    tc = combo["test_cases"][0]
    assert tc["status"] == "judge_error"
    assert tc["match_score"] is None
    assert combo["scored"] == 0
    assert combo["errors"] == 1
    assert combo["score"] is None  # no scored cases: no score, not a 0% failure

    # The error must NOT trigger a tag warning or count in the tag denominator.
    summary = analysis.summarize([combo], None)
    assert summary["errors"] == 1
    assert summary["warnings"] == []
    assert summary["best_quality"] is None  # nothing scored: nothing to crown
    [row] = analysis.tag_breakdown(combo)
    assert row["scored"] == 0 and row["errors"] == 1 and row["quality"] is None


# --- candidate API failure: recorded, run continues -----------------------


@pytest.mark.parametrize(
    "exc",
    [RuntimeError("OpenRouter error 400: bad model"), httpx.ConnectError("refused")],
)
def test_candidate_api_error_is_recorded_and_run_continues(
    tmp_path, monkeypatch, capsys, exc
):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    cases = [
        {
            "id": f"c{i}",
            "variables": {"q": str(i)},
            "expected_output": "ok",
            "evaluation": "exact_match",
            "tags": ["t"],
        }
        for i in range(3)
    ]
    config = _config(cases)
    responses = iter([_resp("ok", cost=0.1), exc, _resp("ok", cost=0.1)])

    def fake_candidate(client, prompt, model, *a, **k):
        item = next(responses)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(runner, "openrouter_request", fake_candidate)
    results, ts = runner.run(config)
    assert f"m/x / v1 / c1  ⚠ API error: {exc}" in capsys.readouterr().err
    [combo] = results
    assert (combo["success"], combo["scored"], combo["errors"]) == (2, 2, 1)
    assert combo["score"] == 100.0  # the error is excluded, not a real fail
    failed = combo["test_cases"][1]
    assert failed["status"] == "api_error"
    assert failed["match_score"] is None and failed["match_result"] is False
    assert failed["response"] == "" and failed["error"] == str(exc)
    assert failed["total_cost"] == 0.0 and failed["prompt_tokens"] == 0
    assert "error" not in combo["test_cases"][0]

    out = reporter.write(config, results, ts)
    data = json.loads(Path(out["json"]).read_text())
    assert data["results"][0]["test_cases"][1]["status"] == "api_error"
    assert data["insights"]["errors"] == 1
    assert "| c1 | exact_match | — | API error |" in Path(out["markdown"]).read_text()


# A bare `evaluation:` line in YAML parses as None — must read as absent.
def test_null_evaluation_block_through_runner_estimate_reporter(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "a"},
                "expected_output": "ok",
                "evaluation": "exact_match",
            }
        ]
    )
    config["evaluation"] = None
    assert validate(config) == ([], [])
    est = estimate.estimate(config, {"m/x": {"prompt": 0.0, "completion": 0.0}})
    assert est["judge_cost"] == 0.0
    results = _run(monkeypatch, config, [_resp("ok")])
    out = reporter.write(config, results, "2026-01-01_000000")
    data = json.loads(Path(out["json"]).read_text())
    assert data["judge_model"] is None and data["quality_threshold"] is None


# --- robustness -----------------------------------------------------------


def test_missing_tags_and_variables_do_not_crash(monkeypatch):
    config = _config(
        [
            # No `tags`, no `variables` keys at all.
            {"id": "c1", "expected_output": "ok", "evaluation": "exact_match"}
        ],
        prompt={"id": "v1", "template": "static prompt"},
    )
    [combo] = _run(monkeypatch, config, [_resp("ok")])
    assert combo["success"] == 1
    assert combo["test_cases"][0]["tags"] == []


def test_unexpected_case_failure_is_recorded_not_raised(monkeypatch):
    # The validator rejects this typo; if anything still slips past it, that one
    # case becomes an internal_error pipeline error and the run survives.
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "x"},
                "evaluation": "exactmatch",  # typo
                "expected_output": "x",
            },
            {
                "id": "c2",
                "variables": {"q": "x"},
                "evaluation": "exact_match",
                "expected_output": "x",
            },
        ]
    )
    results = _run(monkeypatch, config, [_resp("x"), _resp("x")])
    bad, good = results[0]["test_cases"]
    assert bad["status"] == "internal_error"
    assert bad["match_score"] is None
    assert "exactmatch" in bad["error"]
    assert good["match_result"] is True
    assert results[0]["errors"] == 1


# --- mixed config: all three modes in one run -----------------------------


def test_mixed_modes_report_renders(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    expected = [{"use_case": "A", "percent": 0.5, "order": 1}]
    evaluation = {
        "judge_model": "j/m",
        "judge_threshold": 0.7,
        "quality_threshold": 0.5,
        "variables": [
            {"name": "use_case", "weight": 0.5},
            {"name": "percent", "weight": 0.25, "tolerance": 0.2},
            {"name": "order", "weight": 0.25},
        ],
    }
    config = _config(
        [
            {
                "id": "ex",
                "variables": {"q": "x"},
                "expected_output": "ok",
                "evaluation": "exact_match",
                "tags": ["exact"],
            },
            {
                "id": "wt",
                "variables": {"q": "y"},
                "expected_output": expected,
                "evaluation": "weighted_match",
                "tags": ["weighted"],
            },
            {
                "id": "jg",
                "variables": {"q": "z"},
                "evaluation": "llm_judge",
                "criteria": "be good",
                "tags": ["judge"],
            },
        ],
        evaluation=evaluation,
    )
    results = _run(
        monkeypatch,
        config,
        candidate_responses=[_resp("ok"), _resp(json.dumps(expected)), _resp("ans")],
        judge_responses=[_resp(json.dumps({"score": 5}))],
    )
    out = reporter.write(config, results, "2026-01-01_000000")
    data = json.loads(Path(out["json"]).read_text())
    # All three eval modes present and well-formed in the persisted insights.
    assert data["insights"] is not None
    evals = {tc["evaluation"] for r in data["results"] for tc in r["test_cases"]}
    assert evals == {"exact_match", "weighted_match", "llm_judge"}


# --- concurrency ----------------------------------------------------------


def test_concurrency_preserves_config_order(monkeypatch):
    """With workers > 1 and completion order reversed, results stay in config order.

    Responses are keyed by rendered prompt (not a shared iterator) so the mock is
    thread-safe, and each worker sleeps inversely to its index so earlier-submitted
    cases finish *last* — proving the runner collects by submission order, not by
    whichever future resolves first.
    """
    n = 6
    cases = [
        {
            "id": f"c{i}",
            "variables": {"q": str(i)},
            "expected_output": "ok",
            "evaluation": "exact_match",
        }
        for i in range(n)
    ]
    config = _config(cases)
    config["concurrency"] = 3

    # Even-indexed cases match ("ok"); odd ones miss. Keyed by rendered prompt.
    responses = {str(i): _resp("ok" if i % 2 == 0 else "miss") for i in range(n)}

    def fake_candidate(client, prompt, model, *a, **k):
        # Earlier index → longer sleep → finishes later. Reverses completion order.
        time.sleep((n - int(prompt)) * 0.01)
        return responses[prompt]

    monkeypatch.setattr(runner, "openrouter_request", fake_candidate)

    [combo] = runner.run(config)[0]
    ids = [tc["id"] for tc in combo["test_cases"]]
    assert ids == [f"c{i}" for i in range(n)]  # submission/config order preserved
    assert combo["success"] == 3  # i = 0, 2, 4 matched "ok"
    assert combo["scored"] == n


@pytest.mark.parametrize("concurrency", [0, None])
def test_concurrency_clamped_to_minimum_one(monkeypatch, concurrency):
    """A non-positive ``concurrency`` is clamped to 1 instead of crashing.

    ``ThreadPoolExecutor(max_workers=0)`` raises ``ValueError`` — the runner must
    guard against a config that sets ``concurrency: 0``. A bare ``concurrency:``
    (None) falls back to the default.
    """
    config = _config(
        [
            {
                "id": "c1",
                "variables": {"q": "x"},
                "expected_output": "ok",
                "evaluation": "exact_match",
            }
        ]
    )
    config["concurrency"] = concurrency
    [combo] = _run(monkeypatch, config, [_resp("ok")])
    assert combo["success"] == 1
    assert combo["scored"] == 1


def test_no_cache_also_bypasses_the_judge_cache(monkeypatch):
    seen = []

    def fake(client, *a, use_cache=True, **k):
        seen.append(use_cache)
        return _resp('{"score": 5}')

    monkeypatch.setattr(runner, "openrouter_request", fake)
    monkeypatch.setattr(evaluator, "openrouter_request", fake)
    config = _config(
        [{"id": "j", "evaluation": "llm_judge", "criteria": "c"}],
        evaluation={"judge_model": "j/m"},
    )
    runner.run(config, use_cache=False)
    assert seen == [False, False]  # candidate and judge


# ── run output ────────────────────────────────────────────────────────────────


def test_each_finished_case_prints_one_progress_line_on_stderr(monkeypatch, capsys):
    cases = [
        {
            "id": f"c{i}",
            "variables": {"q": str(i)},
            "expected_output": "ok",
            "evaluation": "exact_match",
        }
        for i in range(2)
    ]
    config = {**_config(cases), "models": ["m/a", "m/b"], "concurrency": 1}
    _run(monkeypatch, config, [_resp("ok"), _resp("no")] * 2)
    out, err = capsys.readouterr()
    assert out == ""  # stdout is left to the results table
    assert err.splitlines() == [
        "Running 4 cases (2 models × 1 prompt × 2 test cases), 1 at a time",
        "[1/4] m/a / v1 / c0  pass",
        "[2/4] m/a / v1 / c1  fail",
        "[3/4] m/b / v1 / c0  pass",
        "[4/4] m/b / v1 / c1  fail",
    ]


def test_progress_shows_the_score_and_the_pipeline_error():
    def line(**tc):
        case = {"id": "c", "evaluation": "llm_judge", "status": "scored", **tc}
        return runner._progress_line(
            3, 12, {"model": "m", "prompt_id": "p", "test_case": case}
        )

    assert line(match_score=0.75, match_result=True) == "[ 3/12] m / p / c  pass (0.75)"
    assert line(match_score=0.0, match_result=False) == "[ 3/12] m / p / c  fail (0.00)"
    # A 1/0 text check shows no score.
    assert line(evaluation="contains", match_score=1.0, match_result=True) == (
        "[ 3/12] m / p / c  pass"
    )
    assert (
        line(
            match_score=None, match_result=False, status="judge_error", error="bad JSON"
        )
        == "[ 3/12] m / p / c  ⚠ judge error: bad JSON"
    )


def test_verbose_prints_each_case_as_one_block(monkeypatch, capsys):
    # Both calls wait for each other, so both cases are mid-flight at once:
    # line-by-line prints would mix the two cases' lines.
    both_started = threading.Barrier(2, timeout=5)

    def fake_candidate(client, prompt, model, *a, **k):
        both_started.wait()
        return {**_resp(f"reply-{prompt[-1]}"), "latency_s": 0.01}

    monkeypatch.setattr(runner, "openrouter_request", fake_candidate)
    cases = [
        {
            "id": f"c{i}",
            "variables": {"q": f"q{i}"},
            "expected_output": f"reply-{i}",
            "evaluation": "exact_match",
        }
        for i in range(2)
    ]
    config = {**_config(cases), "concurrency": 2}
    runner.run(config, verbose=True)
    blocks = [b for b in capsys.readouterr().out.split("\n\n") if b.strip()]
    assert len(blocks) == 2
    for block in blocks:
        lines = block.splitlines()
        case = lines[0].removeprefix("Test case: m/x / v1 / c")
        assert case in ("0", "1"), lines[0]
        assert lines[1:3] == [
            f"Rendered prompt: q{case}",
            f"Raw response: reply-{case}",
        ]
        assert lines[-2:] == [f"Expected: reply-{case}", "Match result: True"]


def test_verbose_names_the_repeat_and_the_error(monkeypatch, capsys):
    def fake_candidate(*a, **k):
        raise RuntimeError("OpenRouter error 404: gone")

    monkeypatch.setattr(runner, "openrouter_request", fake_candidate)
    case = {"id": "c0", "variables": {"q": "x"}, "expected_output": "y"}
    config = {**_config([{**case, "evaluation": "exact_match"}]), "repeats": 2}
    runner.run(config, verbose=True)
    out = capsys.readouterr().out
    assert "Test case: m/x / v1 / c0 #1\n" in out
    assert "Test case: m/x / v1 / c0 #2\n" in out
    assert out.count("Error: OpenRouter error 404: gone\n") == 2


def test_verbose_still_prints_a_case_that_crashes(monkeypatch, capsys):
    # A scorer step raising mid-case: the case becomes an internal_error, and
    # -v still shows what was sent and received — the case worth debugging.
    def boom(response, expected):
        raise TypeError("cannot compare")

    monkeypatch.setitem(runner.TEXT_CHECKS, "exact_match", boom)
    monkeypatch.setattr(
        runner, "openrouter_request", lambda *a, **k: _resp("raw reply")
    )
    case = {"id": "c0", "variables": {"q": "hello"}, "expected_output": "y"}
    config = _config([{**case, "evaluation": "exact_match"}])
    results, _ = runner.run(config, verbose=True)
    [tc] = results[0]["test_cases"]
    assert tc["status"] == "internal_error"
    out = capsys.readouterr().out
    assert "Test case: m/x / v1 / c0\n" in out
    assert "Rendered prompt: hello\n" in out
    assert "Raw response: raw reply\n" in out
    assert "Error: TypeError: cannot compare\n" in out


def _verbose_block(capsys):
    [block] = [b for b in capsys.readouterr().out.split("\n\n") if b.strip()]
    return block.splitlines()


def test_verbose_shows_a_pipeline_error_as_not_scored(monkeypatch, capsys):
    def fake_candidate(*a, **k):
        raise RuntimeError("OpenRouter error (HTTP 503): down")

    monkeypatch.setattr(runner, "openrouter_request", fake_candidate)
    case = {"id": "c0", "variables": {"q": "x"}, "expected_output": "y"}
    runner.run(_config([{**case, "evaluation": "exact_match"}]), verbose=True)
    lines = _verbose_block(capsys)
    assert lines[-2:] == ["Expected: y", "Match result: not scored (API error)"]
    assert "Match result: False" not in lines


def test_verbose_shows_a_judge_case_criteria_not_expected(monkeypatch, capsys):
    evaluation = {"judge_model": "j/m"}
    case = {
        "id": "c1",
        "variables": {"q": "x"},
        "evaluation": "llm_judge",
        "criteria": "be polite",
        "reference": "Thanks!",
    }
    monkeypatch.setattr(runner, "openrouter_request", lambda *a, **k: _resp("hi"))
    verdict = _resp(json.dumps({"reasoning": "fine", "score": 5}))
    monkeypatch.setattr(evaluator, "openrouter_request", lambda *a, **k: verdict)
    runner.run(_config([case], evaluation=evaluation), verbose=True)
    lines = _verbose_block(capsys)
    assert lines[-3:] == [
        "Criteria: be polite",
        "Reference: Thanks!",
        "Match result: True",
    ]
    assert not any(line.startswith("Expected:") for line in lines)


def test_verbose_keeps_a_yaml_block_value_in_the_case_block(monkeypatch, capsys):
    # YAML `>` / `|` blocks end with "\n": no blank line may split the block.
    case = {
        "id": "c1",
        "variables": {"q": "x"},
        "evaluation": "llm_judge",
        "criteria": "be polite\nand short\n",
        "reference": "Thanks!\n",
    }
    monkeypatch.setattr(runner, "openrouter_request", lambda *a, **k: _resp("hi"))
    verdict = _resp(json.dumps({"reasoning": "fine", "score": 5}))
    monkeypatch.setattr(evaluator, "openrouter_request", lambda *a, **k: verdict)
    runner.run(_config([case], evaluation={"judge_model": "j/m"}), verbose=True)
    lines = _verbose_block(capsys)
    assert lines[-4:] == [
        "Criteria: be polite",
        "and short",
        "Reference: Thanks!",
        "Match result: True",
    ]


def test_verbose_keeps_a_yaml_block_expected_output_in_the_case_block(
    monkeypatch, capsys
):
    monkeypatch.setattr(runner, "openrouter_request", lambda *a, **k: _resp("x"))
    case = {"id": "c0", "variables": {"q": "x"}, "expected_output": "billing\n"}
    runner.run(_config([{**case, "evaluation": "contains"}]), verbose=True)
    lines = _verbose_block(capsys)
    assert lines[-2:] == ["Expected: billing", "Match result: False"]


def test_verbose_keeps_a_yaml_block_variable_in_the_case_block(monkeypatch, capsys):
    # A `|` block variable ends in "\n", and so does the rendered prompt; a
    # blank line inside the prompt is its content and stays.
    monkeypatch.setattr(runner, "openrouter_request", lambda *a, **k: _resp("ok"))
    case = {
        "id": "c0",
        "variables": {"q": "Customer message:\n\nI was charged twice.\n"},
        "expected_output": "ok",
    }
    runner.run(_config([{**case, "evaluation": "exact_match"}]), verbose=True)
    out = capsys.readouterr().out
    assert (
        "Rendered prompt: Customer message:\n\nI was charged twice.\nRaw response: ok\n"
    ) in out


def test_verbose_keeps_a_reply_ending_in_a_newline_in_the_case_block(
    monkeypatch, capsys
):
    monkeypatch.setattr(
        runner, "openrouter_request", lambda *a, **k: _resp("billing\n\n")
    )
    case = {"id": "c0", "variables": {"q": "x"}, "expected_output": "billing"}
    runner.run(_config([{**case, "evaluation": "exact_match"}]), verbose=True)
    lines = _verbose_block(capsys)
    assert "Raw response: billing" in lines
    assert lines[-1] == "Match result: True"


def test_verbose_shows_a_tiny_cost_as_paid(monkeypatch, capsys):
    # A gateway reporting usage.cost 1e-7: 6 decimals would read as free.
    monkeypatch.setattr(
        runner, "openrouter_request", lambda *a, **k: _resp("ok", cost=1e-7)
    )
    case = {"id": "c0", "variables": {"q": "x"}, "expected_output": "ok"}
    runner.run(_config([{**case, "evaluation": "exact_match"}]), verbose=True)
    lines = _verbose_block(capsys)
    assert "Prompt tokens: 10 Completion tokens: 5 Cost: <$0.000001" in lines


def test_verbose_shows_a_judge_error_as_not_scored(monkeypatch, capsys):
    case = {"id": "c1", "variables": {"q": "x"}, "evaluation": "llm_judge"}
    monkeypatch.setattr(runner, "openrouter_request", lambda *a, **k: _resp("hi"))

    def judge_down(*a, **k):
        raise RuntimeError("OpenRouter error (HTTP 401): User not found.")

    monkeypatch.setattr(evaluator, "openrouter_request", judge_down)
    config = _config([{**case, "criteria": "c"}], evaluation={"judge_model": "j/m"})
    runner.run(config, verbose=True)
    lines = _verbose_block(capsys)
    assert lines[-2:] == ["Criteria: c", "Match result: not scored (judge API error)"]
    assert "Judge status: judge_api_error" in lines
    assert not any("match result: False" in line.lower() for line in lines)


def test_verbose_shows_a_scored_judge_with_its_score(monkeypatch, capsys):
    case = {"id": "c1", "variables": {"q": "x"}, "evaluation": "llm_judge"}
    monkeypatch.setattr(runner, "openrouter_request", lambda *a, **k: _resp("hi"))
    verdict = '{"reasoning": "good", "score": 5}'
    monkeypatch.setattr(evaluator, "openrouter_request", lambda *a, **k: _resp(verdict))
    config = _config([{**case, "criteria": "c"}], evaluation={"judge_model": "j/m"})
    runner.run(config, verbose=True)
    lines = _verbose_block(capsys)
    assert "Judge status: success raw: 5 score: 1.0 match result: True" in lines
    assert lines[-1] == "Match result: True"


def test_verbose_shows_a_python_case_scorer(monkeypatch, capsys):
    monkeypatch.setattr(runner, "openrouter_request", lambda *a, **k: _resp("hi"))
    monkeypatch.setattr(runner, "load_scorer", lambda spec, base: None)
    monkeypatch.setattr(runner, "python_score", lambda fn, r, c: (True, 1.0, None))
    case = {
        "id": "c1",
        "variables": {"q": "x"},
        "evaluation": "python",
        "scorer": "check.py:score",
    }
    runner.run(_config([case]), verbose=True)
    lines = _verbose_block(capsys)
    assert lines[-2:] == ["Scorer: check.py:score", "Match result: True"]
    assert not any(line.startswith("Expected:") for line in lines)


def test_each_case_says_which_replies_came_from_the_cache(monkeypatch):
    def case(i):
        return {
            "id": f"c{i}",
            "variables": {"q": str(i)},
            "criteria": "polite",
            "evaluation": "llm_judge",
        }

    config = _config([case(i) for i in range(4)], {"judge_model": "v/judge"})
    verdict = '{"reasoning": "ok", "score": 5}'
    unpriced = {"cost_unknown": True}
    [combo] = _run(
        monkeypatch,
        config,
        [
            {**_resp("a", 0.25), "from_cache": True, **unpriced},
            _resp("b", 0.25),
            {**_resp("c", 0.25), "from_cache": True},
            {**_resp("d", 0.0), **unpriced},
        ],
        [
            _resp(verdict, 0.5),
            RuntimeError("down"),  # no reply: neither fresh nor cached
            {**_resp("not JSON", 0.5), "from_cache": True},  # unusable, but a reply
            {**_resp(verdict, 0.5), "from_cache": True},
        ],
    )
    keys = ("from_cache", "judge_from_cache", "spent_unknown")
    assert [tuple(tc.get(k) for k in keys) for tc in combo["test_cases"]] == [
        (True, False, None),  # the unpriced reply was not paid for again
        (False, None, None),
        (True, True, None),
        (False, True, True),
    ]
    assert analysis.cache_use([combo]) == {
        "replies": 7,
        "cached": 4,
        "spent": 0.75,  # c0's judge and c1's candidate
        "spent_unknown": True,
    }


@pytest.mark.parametrize("cached, spent", [(False, True), (True, None)])
def test_an_unpriced_judge_call_is_unknown_only_when_the_run_made_it(
    monkeypatch, cached, spent
):
    case = {"id": "c", "variables": {"q": "a"}, "criteria": "polite"}
    config = _config([{**case, "evaluation": "llm_judge"}], {"judge_model": "v/judge"})
    judge = {**_resp('{"reasoning": "ok", "score": 5}'), "cost_unknown": True}
    [combo] = _run(
        monkeypatch, config, [_resp("a", 0.25)], [{**judge, "from_cache": cached}]
    )
    [tc] = combo["test_cases"]
    assert tc["cost_unknown"] is True  # the Cost column's, cached or not
    assert tc.get("spent_unknown") is spent
