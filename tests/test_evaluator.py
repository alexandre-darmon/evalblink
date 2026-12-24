"""Tests for the three evaluators and the shared JSON-extraction helper."""

from __future__ import annotations

import json
import time

import pytest

from evalblink import evaluator
from evalblink.evaluator import (
    _extract_json,
    evaluate_llm_judge,
    exact_match,
    judge_vendor_warning,
    weighted_match,
)

WEIGHTED_PARAMS = {
    "variables": [
        {"name": "use_case", "weight": 0.5},
        {"name": "percent", "weight": 0.25, "tolerance": 0.2},
        {"name": "order", "weight": 0.25},
    ]
}
EXPECTED = [
    {"use_case": "A", "percent": 0.7, "order": 1},
    {"use_case": "B", "percent": 0.3, "order": 2},
]


# --- exact_match ------------------------------------------------------------


def test_exact_match_is_case_and_whitespace_insensitive():
    assert exact_match("Billing", "billing")
    assert exact_match("  billing\n", "billing")
    assert not exact_match("order_issue", "billing")


def test_exact_match_ignores_invisible_characters_and_nothing_more():
    for reply in (
        "billing\u200b",
        "\ufeffbilling",
        "bill\u00ading",
        "billing \u200b\n",
    ):
        assert exact_match(reply, "billing"), ascii(reply)
        assert exact_match("billing", reply), ascii(reply)
    # Visible differences still fail, the ones NFKC would hide included.
    for reply, expected in (
        ("billing.", "billing"),
        ("x\u00b2", "x2"),
        ("a\u2013b", "a-b"),
        ("order  issue", "order issue"),
        # The flags of England and Scotland differ by their tag characters only.
        ("\U0001f3f4\U000e0067\U000e007f", "\U0001f3f4\U000e0073\U000e007f"),
    ):
        assert not exact_match(reply, expected), ascii(reply)


# --- _extract_json ----------------------------------------------------------


def test_extract_json_plain_and_fenced():
    assert _extract_json('{"a": 1}') == {"a": 1}
    assert _extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert _extract_json('```\n{"a": 1}\n```') == {"a": 1}


def test_extract_json_raises_on_garbage():
    with pytest.raises(json.JSONDecodeError):
        _extract_json("not json at all")


@pytest.mark.parametrize(
    "reply, value",
    [
        ('```json {"a": 1}```', {"a": 1}),
        ('```json\n{"a": 1}  \n \t```', {"a": 1}),
        ('```\n{"a": "x  "}\n```', {"a": "x  "}),
        ('{"a": "```"}', {"a": "```"}),
    ],
)
def test_extract_json_strips_the_closing_fence(reply, value):
    assert _extract_json(reply) == value


def test_extract_json_is_linear_in_a_whitespace_run():
    # re.sub(r"\s*```$", …) took 8.5 s on 100,000 spaces.
    started = time.perf_counter()
    for reply in (
        '```json\n{"a": "' + " " * 100_000 + "x",
        "```json\n" + " " * 100_000 + "x" + " " * 100_000 + "```",
    ):
        with pytest.raises(json.JSONDecodeError):
            _extract_json(reply)
    assert evaluator.json_match('```json\n{"a": "' + " " * 100_000, {"a": 1}) == 0.0
    assert time.perf_counter() - started < 0.5


# --- judge_vendor_warning ---------------------------------------------------


def test_vendor_warning_fires_on_shared_vendor():
    msg = judge_vendor_warning(
        "anthropic/claude-sonnet-4-6", ["anthropic/claude-haiku"]
    )
    assert msg is not None
    assert "anthropic" in msg
    assert "anthropic/claude-haiku" in msg


def test_vendor_warning_silent_when_no_overlap():
    assert (
        judge_vendor_warning("anthropic/claude-sonnet", ["openai/gpt-4o", "m/x"])
        is None
    )


def test_vendor_warning_silent_without_judge():
    assert judge_vendor_warning(None, ["anthropic/claude"]) is None


def test_vendor_warning_local_judge_grading_itself_is_the_same_model():
    msg = judge_vendor_warning("ollama:qwen3.8:27b-mlx", ["ollama:qwen3.8:27b-mlx"])
    assert msg is not None
    assert "is the same model as a candidate" in msg
    assert "shares vendor" not in msg


@pytest.mark.parametrize(
    "judge, candidate",
    [
        ("ollama:qwen3:8b", "ollama:qwen3:4b"),  # the provider is not a vendor
        ("ollama:gemma4:31b-mlx", "ollama:qwen3.8:27b-mlx"),
        ("qwen/qwen3-32b", "ollama:qwen3:4b"),  # a local id names no vendor
        ("ollama:llama3.2", "meta-llama/llama-3.3-70b-instruct"),
    ],
)
def test_vendor_warning_silent_for_different_local_models(judge, candidate):
    assert judge_vendor_warning(judge, [candidate]) is None


def test_vendor_warning_reads_the_vendor_of_a_provider_model_id():
    # lmstudio / a gateway serving `vendor/model` ids: the vendor is after the ":".
    msg = judge_vendor_warning(
        "google/gemini-2.5-flash-lite", ["lmstudio:google/gemma-3-4b", "openai/x"]
    )
    assert msg is not None
    assert "shares vendor 'google' with candidate(s): lmstudio:google/gemma-3-4b" in msg
    assert "openai/x" not in msg


def test_vendor_warning_names_both_risks():
    msg = judge_vendor_warning(
        "anthropic/claude-haiku", ["anthropic/claude-haiku", "anthropic/claude-opus"]
    )
    assert "is the same model as a candidate and shares vendor 'anthropic'" in msg
    assert msg.endswith(
        "with candidate(s): anthropic/claude-opus. Judge scores for these may be"
        " inflated."
    )


# --- weighted_match ---------------------------------------------------------


def test_weighted_match_perfect_score():
    response = json.dumps(EXPECTED)
    assert weighted_match(WEIGHTED_PARAMS, response, EXPECTED) == pytest.approx(1.0)


def test_weighted_match_accepts_fenced_json():
    response = "```json\n" + json.dumps(EXPECTED) + "\n```"
    assert weighted_match(WEIGHTED_PARAMS, response, EXPECTED) == pytest.approx(1.0)


def test_weighted_match_malformed_returns_zero():
    assert weighted_match(WEIGHTED_PARAMS, "not json", EXPECTED) == 0.0


def test_weighted_match_wrong_shape_returns_zero():
    # Valid JSON, but not a list of objects with the scored keys → 0.0, not a crash.
    assert weighted_match(WEIGHTED_PARAMS, '{"use_case": "A"}', EXPECTED) == 0.0
    assert weighted_match(WEIGHTED_PARAMS, '["A", "B"]', EXPECTED) == 0.0
    assert (
        weighted_match(WEIGHTED_PARAMS, '[{"use_case": "A"}]', EXPECTED) == 0.0
    )  # missing percent/order


@pytest.mark.parametrize(
    "response",
    [
        '[{"use_case": "A", "percent": "50%", "order": 1}]',  # non-numeric percent
        '[{"use_case": ["A"], "percent": 0.5, "order": 1}]',  # unhashable label
    ],
)
def test_weighted_match_wrong_value_types_return_zero(response):
    # Would raise TypeError mid-run without the guard — a task failure instead.
    assert weighted_match(WEIGHTED_PARAMS, response, EXPECTED) == 0.0


def test_weighted_match_partial_percent_out_of_tolerance():
    # B's percent is off by 0.6 (> 0.2 tolerance): labels F1=1, percent=1/2, order=1.
    response = json.dumps(
        [
            {"use_case": "A", "percent": 0.7, "order": 1},
            {"use_case": "B", "percent": 0.9, "order": 2},
        ]
    )
    score = weighted_match(WEIGHTED_PARAMS, response, EXPECTED)
    assert score == pytest.approx(0.5 * 1.0 + 0.25 * 0.5 + 0.25 * 1.0)


# --- evaluate_llm_judge -----------------------------------------------------

JUDGE_PARAMS = {"judge_model": "judge/model", "judge_threshold": 0.7}


def _judge(client_factory, completion, score, reasoning="because"):
    client = client_factory(
        completion(json.dumps({"reasoning": reasoning, "score": score}))
    )
    return evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")


def test_judge_success_above_threshold(disable_cache, client_factory, completion):
    result = _judge(client_factory, completion, 5)
    assert result["status"] == "success"
    assert result["match_result"] is True
    assert result["score_raw"] == 5
    assert result["score_normalized"] == pytest.approx(1.0)
    assert result["reasoning"] == "because"


def test_judge_fail_below_threshold(disable_cache, client_factory, completion):
    result = _judge(client_factory, completion, 2)
    assert result["status"] == "fail"
    assert result["match_result"] is False
    assert result["score_normalized"] == pytest.approx(0.25)


def test_judge_clamps_out_of_range_scores(disable_cache, client_factory, completion):
    assert _judge(client_factory, completion, 9)["score_raw"] == 5
    assert _judge(client_factory, completion, 0)["score_raw"] == 1


def test_judge_accepts_fenced_json(disable_cache, client_factory, completion):
    client = client_factory(completion('```json\n{"reasoning": "ok", "score": 4}\n```'))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "success"
    assert result["score_raw"] == 4


def test_judge_malformed_json_is_pipeline_error(
    disable_cache, client_factory, completion
):
    client = client_factory(completion("totally not json"))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert result["score_normalized"] is None


def test_judge_api_error_is_pipeline_error(disable_cache, client_factory, error_body):
    # 500 is non-retryable: openrouter raises, the judge catches it as an API error.
    client = client_factory(error_body(500, "server blew up"))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_api_error"
    assert result["score_normalized"] is None


def test_judge_requires_judge_model(client_factory, completion):
    client = client_factory(completion("{}"))
    with pytest.raises(ValueError, match="Judge model"):
        evaluate_llm_judge(client, {}, "answer", "task", "criteria")


@pytest.mark.parametrize(
    "reply",
    [
        '{"score": Infinity}',
        '{"score": NaN}',
        '{"score": "four"}',
        '{"score": null}',
        '{"score": [4]}',
        "[4]",
        "[" * 100_000 + "]" * 100_000,
    ],
)
def test_judge_unusable_score_is_pipeline_error(
    disable_cache, client_factory, completion, reply
):
    client = client_factory(completion(reply))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert result["score_normalized"] is None


def test_judge_out_of_range_score_is_clamped(disable_cache, client_factory, completion):
    client = client_factory(completion('{"score": 99}'))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["score_raw"] == 5 and result["score_normalized"] == 1.0


def test_weighted_match_deeply_nested_json_scores_zero():
    deep = "[" * 100_000 + "]" * 100_000
    assert weighted_match(WEIGHTED_PARAMS, deep, EXPECTED) == 0.0


def test_extract_json_huge_int_is_a_decode_error():
    # Past Python's 4300-digit int-conversion limit json.loads raises a plain
    # ValueError; it must surface as JSONDecodeError like any other bad JSON.
    with pytest.raises(json.JSONDecodeError):
        _extract_json("[" + "1" * 5000 + "]")


@pytest.mark.parametrize(
    "percent",
    ["1" * 5000, "1" + "0" * 400, "1e400", "NaN", "-Infinity"],
)
def test_weighted_match_non_finite_percent_scores_zero(percent):
    response = f'[{{"use_case": "x", "percent": {percent}, "order": 1}}]'
    expected = [{"use_case": "x", "percent": 0.5, "order": 1}]
    assert weighted_match(WEIGHTED_PARAMS, response, expected) == 0.0


def test_judge_huge_int_score_is_pipeline_error(
    disable_cache, client_factory, completion
):
    client = client_factory(completion('{"score": ' + "9" * 5000 + "}"))
    result = evaluate_llm_judge(client, {"judge_model": "j/m"}, "r", "t", "c")
    assert result["status"] == "judge_error" and result["score_normalized"] is None


def test_judge_use_cache_is_passed_through(monkeypatch):
    seen = {}

    def fake(client, **kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop")

    monkeypatch.setattr(evaluator, "openrouter_request", fake)
    evaluate_llm_judge(None, {"judge_model": "j/m"}, "r", "t", "c", use_cache=False)
    assert seen["use_cache"] is False


def test_judge_null_threshold_uses_the_default(
    disable_cache, client_factory, completion
):
    # A bare `judge_threshold:` loads as None and means "default 0.70".
    client = client_factory(completion(json.dumps({"reasoning": "r", "score": 4})))
    params = {**JUDGE_PARAMS, "judge_threshold": None}
    result = evaluate_llm_judge(client, params, "answer", "task", "criteria")
    assert result["match_result"] is True  # 0.75 >= 0.70


def test_judge_budget_defaults_high_and_is_configurable(
    disable_cache, client_factory, completion
):
    from evalblink.schemas import DEFAULT_JUDGE_MAX_TOKENS

    body = completion(json.dumps({"reasoning": "r", "score": 4}))
    client = client_factory(body)
    evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert client.calls[0]["json"]["max_tokens"] == DEFAULT_JUDGE_MAX_TOKENS >= 4096
    client = client_factory(body)
    params = {**JUDGE_PARAMS, "judge_max_tokens": 777}
    evaluate_llm_judge(client, params, "answer", "task", "criteria")
    assert client.calls[0]["json"]["max_tokens"] == 777


def test_judge_api_error_keeps_the_reason(disable_cache, client_factory, error_body):
    client = client_factory(error_body(400, "model not found"))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_api_error"
    assert "model not found" in result["error"]


def test_judge_errors_name_the_judge_budget(disable_cache, client_factory):
    null_reply = {
        "choices": [{"message": {"content": None}, "finish_reason": "length"}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 9, "cost": 0.0},
    }
    result = evaluate_llm_judge(
        client_factory(null_reply), JUDGE_PARAMS, "answer", "task", "criteria"
    )
    assert result["status"] == "judge_api_error"
    assert "judge.max_tokens" in result["error"]

    # A judge that stops with no text isn't short of budget: no budget advice.
    stopped = {
        "choices": [{"message": {"content": None}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 0, "cost": 0.0},
    }
    result = evaluate_llm_judge(
        client_factory(stopped), JUDGE_PARAMS, "answer", "task", "criteria"
    )
    assert result["status"] == "judge_api_error"
    assert "max_tokens" not in result["error"]
    assert "try another model" in result["error"]

    cut_off = {
        "choices": [{"message": {"content": '{"reasoning": "long and'}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 16, "cost": 0.0},
    }
    result = evaluate_llm_judge(
        client_factory(cut_off), JUDGE_PARAMS, "answer", "task", "criteria"
    )
    assert result["status"] == "judge_error"
    assert "16 completion tokens" in result["error"]
    assert "it looks cut off, so raise judge.max_tokens" in result["error"]


# A judge told to "think step by step" often reasons first, then gives its
# verdict, bare or in a fence (google/gemini-2.5-flash-lite does it every time).
@pytest.mark.parametrize(
    "reply, score",
    [
        (
            (
                "The reply is empathetic and on topic. Score: 5/5"
                '```json\n{"reasoning": "kind and clear", "score": 5}\n```'
            ),
            5,
        ),
        (
            (
                "The model answered 4, which is right.\n\n"
                '{"reasoning": "correct", "score": 4}'
            ),
            4,
        ),
        (
            # The last verdict wins; a placeholder that isn't JSON is skipped.
            (
                'I must return {"reasoning": "<analysis>", "score": <1-5>}.\n'
                'Draft: {"reasoning": "first", "score": 2}\n'
                'Final:\n```json\n{"reasoning": "on reflection", "score": 3,'
                ' "notes": {"score": 1}}\n```'
            ),
            3,
        ),
        (
            # A quoted candidate reply with a "score" is not the verdict.
            (
                'The response returned {"score": 1, "label": "neg"}, as asked. '
                'I said "fine".\n{"reasoning": "matches", "score": 4}\nDone.'
            ),
            4,
        ),
        # Nested objects side by side inside the verdict.
        ('So: {"reasoning": "a", "d": {"k": 1}, "e": {"j": 2}, "score": 3}', 3),
        # A reasoning string that ends with "{": not the start of an object.
        ('Ok: {"reasoning": "the set {", "score": 2} done.', 2),
        # Many unparseable fragments before the verdict don't hide it.
        ('bad {"a" ' * 600 + '{"reasoning": "ok", "score": 4}', 4),
        # Prose after the verdict, with a stray quote.
        ('{"reasoning": "ok", "score": 4} That is 5" tall.', 4),
        # Prose that mentions ``` once, then a fenced verdict: not cut off.
        (
            (
                "The response returns the code without the required ``` fence.\n"
                '```json\n{"reasoning": "no fence", "score": 2}\n```'
            ),
            2,
        ),
        # A ``` inside the verdict's reasoning, bare or fenced.
        ('Thoughts.\n{"reasoning": "it lacks the ``` fence", "score": 2}', 2),
        (
            (
                'Thoughts.\n```json\n{"reasoning": "it lacks the ``` fence",'
                ' "score": 3}\n```\nThat is all.'
            ),
            3,
        ),
        # A fenced verdict whose closing fence never came: still complete.
        ('Verdict:\n```json\n{"reasoning": "ok", "score": 4}', 4),
        # A closed code block after the verdict is fine.
        ('{"reasoning": "ok", "score": 5}\nFor example:\n```\nprint(1)\n```', 5),
        # Text between a fenced verdict and its closing fence.
        ('Verdict:\n```json\n{"reasoning": "ok", "score": 4}\n// end\n```', 4),
        # A space before the language tag (CommonMark allows it).
        ('Verdict:\n``` json\n{"reasoning": "ok", "score": 4}\n```', 4),
        # The closing fence right after the object, on the same line.
        ('```json\n{"reasoning": "ok", "score": 4}```', 4),
        # A ``` inside a sentence after the verdict is prose, not a fence.
        ('{"reasoning": "ok", "score": 4} Note: it omits the ``` fence.', 4),
    ],
)
def test_judge_finds_the_verdict_after_its_reasoning(
    disable_cache, client_factory, completion, reply, score
):
    client = client_factory(completion(reply))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] in ("success", "fail")
    assert result["score_raw"] == score
    assert result["reasoning"] != "<analysis>"


@pytest.mark.parametrize(
    "reply",
    [
        'Some thoughts. {"verdict": "good"} and {"reasoning": "no score"}',
        'Reasoning first. {"reasoning": "r", "score": "high"}',
        'Reasoning first. {"reasoning": "r", "score": <integer 1-5>}',
        # A whole-JSON reply keeps the strict parse: no verdict fished out of it.
        '[{"reasoning": "r", "score": 5}]',
        '{"result": {"reasoning": "r", "score": 5}}',
        # Cut off while writing the final verdict: not the draft's score.
        (
            'Draft: {"reasoning": "first", "score": 2}\n'
            'Final:\n```json\n{"reasoning": "on refl'
        ),
        'Draft: {"reasoning": "first", "score": 2}\nFinal: {"reasoning": "a } b',
        'Draft: {"reasoning": "first", "score": 2}\nFinal: {"reasoning": "a",',
        # The candidate's own JSON, quoted, then cut off: not a verdict.
        (
            'The response returned {"score": 1, "label": "neg"} which matches'
            " the criteria well because"
        ),
        # Cut off after a "}" inside a string of the final verdict.
        'Draft: {"reasoning": "first", "score": 2}\nFinal: {"reasoning": "x}", "score"',
        # A final object without the verdict's keys: never the draft's score.
        'Draft: {"reasoning": "first", "score": 2}\nFinal: {"score": 5}',
        'Draft: {"reasoning": "first", "score": 2}\nFinal: {"reasoning": "none"}',
        # Prose mentioning ```, then a fenced verdict cut off mid-object.
        'It lacks the ``` fence.\n```json\n{"reasoning": "the code is missing its',
        # A complete verdict, then a new fence left open: still writing.
        '{"reasoning": "first", "score": 2}\nOn reflection:\n```\nThe score',
        (
            '```json\n{"reasoning": "first", "score": 2}\n```\n'
            "On reflection:\n```json\nThe score"
        ),
    ],
)
def test_judge_reply_without_a_verdict_is_still_a_pipeline_error(
    disable_cache, client_factory, completion, reply
):
    client = client_factory(completion(reply))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert result["score_normalized"] is None


@pytest.mark.parametrize(
    "reply",
    [
        "{" * 200_000,
        "x{" * 100_000,
        '{"a":' * 20_000,
        '{"a":[' * 20_000,
        '{"' * 100_000,
        'x {"a": 1} ' * 20_000,
    ],
)
def test_judge_verdict_scan_is_fast_on_degenerate_replies(reply):
    # A judge stuck in a repetition loop: the scan must not hold a worker
    # thread for seconds (it took 8.7 s on "{" * 200_000 when it was quadratic).
    started = time.perf_counter()
    with pytest.raises(json.JSONDecodeError):
        evaluator._judge_verdict(reply)
    assert time.perf_counter() - started < 1.0


def test_judge_verdict_is_found_at_the_end_of_a_long_reply():
    reply = "thinking " * 20_000 + '{"reasoning": "ok", "score": 4}'
    assert evaluator._judge_verdict(reply)["score"] == 4


def test_judge_error_blames_the_budget_only_when_the_reply_was_cut_off(
    disable_cache, client_factory, completion
):
    # A complete reply far under budget: quote its end, no budget advice.
    prose = "The answer is fine.\n\tI would rate it\x07 highly overall " + "x" * 100
    client = client_factory(completion(prose, completion_tokens=40))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    error = result["error"]
    assert error.startswith(
        'judge reply has no usable {"reasoning", "score"} JSON (40 completion tokens);'
        ' it ends: "…'
    )
    assert "judge.max_tokens" not in error and "cut off" not in error
    assert error.endswith('x"') and "\x07" not in error and "\n" not in error
    assert len(error) < 200

    short = client_factory(completion("I would rate it highly.", completion_tokens=6))
    result = evaluate_llm_judge(short, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["error"].endswith('it ends: "I would rate it highly."')

    # Nearly the whole budget used (reasoning tokens count): it ran out.
    params = {**JUDGE_PARAMS, "judge_max_tokens": 1000}
    client = client_factory(completion("Let me think about it", completion_tokens=990))
    result = evaluate_llm_judge(client, params, "answer", "task", "criteria")
    assert "it looks cut off, so raise judge.max_tokens (now 1000)" in (result["error"])

    # An unclosed fence is cut off too.
    client = client_factory(completion('Verdict:\n```json\n{"reasoning": "a"}'))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert "judge.max_tokens" in result["error"]

    # Prose mentioning ```, then an opening fence and a truncated verdict.
    reply = 'It lacks the ``` fence.\n```json\n{"reasoning": "the code is missing'
    client = client_factory(completion(reply))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert "it looks cut off, so raise judge.max_tokens" in result["error"]

    # A complete verdict, then a new fence left open: cut off.
    reply = '{"reasoning": "first", "score": 2}\nOn reflection:\n```\nThe score'
    client = client_factory(completion(reply))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert "it looks cut off" in result["error"]


@pytest.mark.parametrize(
    "reply",
    [
        # A ``` in the prose or in a string doesn't make a complete reply cut
        # off: only the text after the last object counts.
        'It lacks the ``` fence. {"reasoning": "r", "score": "high"}',
        '```json\n{"reasoning": "no ``` fence", "score": "high"}\n```',
        'The ``` is missing. Done.\n```json\n{"verdict": "good"}\n```\nThat is all.',
    ],
)
def test_judge_error_ignores_fences_before_the_last_object(
    disable_cache, client_factory, completion, reply
):
    client = client_factory(completion(reply, completion_tokens=40))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert "cut off" not in result["error"]
    assert "judge.max_tokens" not in result["error"]


# --- contains / not_contains / regex ---------------------------------------


@pytest.mark.parametrize(
    "reply, expected, want",
    [
        ("Refunds are accepted within 30 DAYS.", "30 days", True),
        ("Refunds are accepted within a month.", "30 days", False),
        ("Ship to Canada: yes, in 5 days.", ["canada", "5 days"], True),  # all
        ("Ship to Canada: yes.", ["canada", "5 days"], False),
        ("Straße", "STRASSE", True),  # casefold, not lower
    ],
)
def test_contains_needs_every_snippet_ignoring_case(reply, expected, want):
    assert evaluator.contains(reply, expected) is want


@pytest.mark.parametrize(
    "reply, expected, want",
    [
        ("We can help with that.", "guarantee", True),
        ("We GUARANTEE delivery.", "guarantee", False),
        ("Sorry, as an AI I cannot.", ["as an ai", "i cannot"], False),  # any
        ("Here is your answer.", ["as an ai", "i cannot"], True),
    ],
)
def test_not_contains_fails_on_any_snippet(reply, expected, want):
    assert evaluator.not_contains(reply, expected) is want


@pytest.mark.parametrize(
    "reply, pattern, want",
    [
        ("Your order ORD-48213 has shipped.", r"ORD-\d{5}", True),  # anywhere
        ("Your order ord-48213 has shipped.", r"ORD-\d{5}", False),  # case-sensitive
        ("Your order ord-48213 has shipped.", r"(?i)ORD-\d{5}", True),
        ("\n\nbilling\n\n", r"^billing$", True),  # surrounding whitespace ignored
        ("billing issue", r"^billing$", False),
    ],
)
def test_regex_searches_the_reply(reply, pattern, want):
    assert evaluator.regex(reply, pattern) is want


@pytest.mark.parametrize(
    "reply, expected",
    [
        # Seen live: a narrow no-break space and a non-breaking hyphen.
        ("within 30\u202fdays of delivery", "30 days"),
        ("our 30\u2011day window", "30-day"),
        ("within 30 days", "30\u00a0days"),  # in the text too
        ("Refund within 30\n  days", "30 days"),  # a wrapped line, a double space
        ("Code: ＳＴＡＦＦ５０", "STAFF50"),  # fullwidth
        ("use STAFF\u00ad50 or STAFF\u200b50", "STAFF50"),  # soft hyphen, zero-width
        ("Add ½ cup", "1/2 cup"),
    ],
)
def test_contains_reads_the_reply_as_a_reader_sees_it(reply, expected):
    assert evaluator.contains(reply, expected)
    assert not evaluator.not_contains(reply, expected)  # a leak is still caught


def test_regex_sees_the_reply_as_written():
    # \s and \W cover Unicode spaces and dashes; the reply is not rewritten,
    # so a pattern can ban a character or count them.
    assert evaluator.regex("within 30\u202fdays", r"\b30\W?days?\b")
    assert evaluator.regex("our 30\u2011day window", r"\b30\W?days?\b")
    assert not evaluator.regex("Short answer \u2014 really", r"^(?!.*\u2014)")
    assert evaluator.regex("Wait\u2026ok\u2026!", r"^.{1,10}$")  # 9 characters


# --- judge verdict inside a fenced block opened before it --------------------

F = "`" * 3
V = '{"reasoning": "fine", "score": 4}'
D = '{"reasoning": "draft", "score": 2}'


@pytest.mark.parametrize(
    "reply",
    [
        # The block opens a line or more before the verdict and closes after it.
        f"Analysis done.\n{F}\nFinal verdict:\n{V}\n{F}",
        f"Analysis done.\n{F}json\n// verdict\n{V}\n{F}",
        f"Analysis done.\n{F}json\n[\n{V}\n]\n{F}",
        # Controls.
        f"Analysis done.\n{F}json\n{V}\n{F}",
        f"Analysis done. Final verdict:\n{F}json\n{V}\n{F}",
        f"Analysis done.\n{V}",
        f'Analysis.\n{F}json\n{{\n  "reasoning": "fine",\n  "score": 4\n}}\n{F}',
        f"Analysis.\n{F}json\n\n\n{V}\n{F}",
        f"Analysis.\n{F}json\n" + V.replace("fine", "x" * 100) + f"\n{F}",
        # A closed draft block, then a bare verdict (its closing fence line is
        # right before the verdict, and blocks follow it).
        f'{F}json\n{{"reasoning": "draft", "score": 2}}\n{F}\nFinal:\n{V}',
        f"Draft:\n{F}json\n{D}\n{F}\n{V}",
        f"Draft:\n{F}json\n{D}\n{F}\n{V}\nExample:\n{F}\nx\n{F}",
        # A ````-fenced block around a ```json one is closed by its own ````.
        f"Example:\n{F}`\n{F}json\n{V}\n{F}\n{F}`",
        # A block opened earlier (a quoted reply cut off mid-block): a fence
        # line with a language tag inside a block is content, not its end.
        f"Reply:\n{F}python\nprint(1)\n\nVerdict:\n{V}\n\nFix:\n{F}python\nx\n{F}",
        # A fence line indented by a tab is indented code, not a fence (CommonMark).
        f"Thinking.\n{V}\n\t{F}\nx",
        f"Thinking.\n{V}\n\t\t\t{F}\nx",
        f"Thinking.\n\t{F}json\n{V}\nx",
        # The block opened before the last 32,768 characters scanned: fence
        # lines are counted over the whole reply.
        f"Notes.\n{F}\n" + "x " * 20_000 + f"\n{V}\n{F}",
        # A block left open further up (a quoted reply cut off mid-block): a
        # fence line after "Fix:" opens a new block, which closes.
        f"Reply:\n{F}\nprint(1)\n\nVerdict:\n{V}\n\nFix:\n{F}\nx\n{F}",
        f"Reply:\n{F}python\ndef f():\nVerdict: {V}\nThat's all.\n{F}\nThanks.",
        # Judges nest quoted fences badly: "```\n{…}\n```" is a fenced verdict
        # whatever the fence lines before it say.
        f"Q:\n{F}\nHere:\n{F}python\nx = 1\n{F}\n{F}\n\nVerdict:\n{F}\n{V}\n{F}\n",
        f"The response was:\n{F}\ndef f():\n    return 1\n\nVerdict:\n{F}\n{V}\n{F}",
        # A line that starts with inline code is no fence line (CommonMark: a
        # backtick fence's info string has no backtick).
        f"{F}json{F} fences were used.\n\n{F}\n{V}\n{F}\n",
        f"Note:\n{F}js{F} is how it starts.\nVerdict:\n{F}\n{V}\n{F}",
        # A ``` right after the object, on its line: not a fence line...
        f"Thinking.\n{V} {F}",
        f"Thinking.\n{V}{F}",
        # ...but the end of the verdict's block, if any; "```python" opens one.
        f"x\n{F}json\n{V}{F}python\nprint()\n{F}\n",
        # Tilde fences: a ``` inside a ~~~ block is content.
        f"Analysis.\n~~~json\n{V}\n~~~",
        f"The candidate answered:\n~~~\n{F}\n~~~\n\n{F}json\n{V}\n{F}\n",
        # A block left open further up, then the verdict and a code example
        # introduced without a colon: its fences pair up.
        (
            f"Reply:\n{F}python\ndef f(x):\n    return 1\n\nAnalysis.\n{V}\n\n"
            f"Example\n{F}\nx = 1\n{F}\n"
        ),
        # Text after the verdict that only looks like a cut: inline code ending
        # in a colon, a fence mentioned at the end of a sentence, a nested object.
        f"{V}\nThe key was `score:`",
        f"{V}\nThe reply should end with {F}",
        '{"reasoning": "fine", "detail": {"a": 1}, "score": 4}',
        # After a verdict in no block, a bare fence line left open is a stray
        # closing fence or a rule, not a cut: the lines after it count alone.
        f"Thinking.\n\n{V}\n{F}",
        f"Thinking.\n\n{V}\n{F}\nThanks.",
        f"Thinking.\n{V}\n   {F}\nx",
        f"Thinking.\n\n{V}\n\n~~~~~~~~~~\nEnd of evaluation.",
        f"Thinking.\n\n{V}\n\n``````````\nEnd of evaluation.",
        f"~~~~~~~~~~\nThinking.\n~~~~~~~~~~\n{V}\n~~~~~~~~~~\nEnd.",
        f"Thinking.\n{V}\n~~~~~~\nEnd\n~~~~~~\nMore\n~~~~~~\nFin",
        f"Thinking.\n{V}\n\n{F}\nParis is the capital.\n{F}\n",
        # The same after a verdict whose own block is closed.
        f"Thinking.\n{F}json\n{V}\n{F}\n\n~~~~~~~~~~\nEnd of evaluation.",
        f"Thinking.\n{F}json\n{V}\n{F}\n\n``````````\nEnd of evaluation.",
        f"Thinking.\n{F}json\n{V}\n{F}\n{F}\nThanks.",
        # A start before the verdict that doesn't parse and never closes (an
        # abandoned draft, a truncated JSON quoted from the candidate, a brace
        # in prose) doesn't hold it.
        'Draft: {"reasoning": "I think\n\nActually, let me restart.\n' + V,
        'The response `{"items": [1, 2` is cut off.\n\n' + V,
        'The candidate wrote {"name" without closing it.\n' + V,
        'Draft: {"reasoning": "x", "score": 2,}\nFinal: ' + V,
    ],
)
def test_judge_reads_a_verdict_in_a_block_opened_before_it(
    disable_cache, client_factory, completion, reply
):
    assert evaluator._judge_verdict(reply)["score"] == 4
    assert not evaluator._looks_cut_off(reply, 200, 4096)
    client = client_factory(completion(reply, completion_tokens=200))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "success" and result["score_raw"] == 4


@pytest.mark.parametrize(
    "reply",
    [
        # Cut off while writing a final verdict after a complete one.
        f"Analysis done.\n{V}\n{F}json\n" + '{"reasoning": "sec',
        # The verdict's block is closed, then a new one is opened and never closed.
        f"Analysis.\n{F}\nVerdict:\n{V}\n{F}\nOn reflection:\n{F}\nThe score",
        # Three spaces of indent still make a fence line.
        f"Thinking.\n{V}\n   {F}json\nx",
        f"Thinking.\n{V}\nLet me reconsider.\n   {F}\n",
    ],
)
def test_judge_still_rejects_a_reply_cut_off_after_its_verdict(
    disable_cache, client_factory, completion, reply
):
    assert evaluator._looks_cut_off(reply, 200, 4096)
    client = client_factory(completion(reply, completion_tokens=200))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert "it looks cut off, so raise judge.max_tokens" in result["error"]


@pytest.mark.parametrize(
    "reply",
    [
        # A draft, then the final verdict cut off right after its "{" (and
        # whitespace) or its opening fence: never the draft's score.
        f"Draft:\n{F}json\n{D}\n{F}\nWait, let me reconsider.\n\nFinal verdict:\n{{\n",
        f"So: {D}. Hmm, actually the answer is right. Final: {{ ",
        f"Draft: {D}\nFinal verdict: {{",
        f"R\n{F}python\nx=1\n{F}\n{D}\nFinal:\n{F}json\n",
        f"Draft:\n~~~json\n{D}\n~~~\nFinal verdict:\n~~~json\n",
        f"Thinking.\n{F}json\n{D}\nFinal:\n{F}JSON\n",
        f"Thinking.\n{F}json\n{D}{F}json\n",
        # ...or right after a label announcing it.
        f"Draft: {D}\n\nFinal verdict:",
        # The draft in a block left open earlier (a quoted reply cut off
        # mid-code, or quotes nested badly): a ```json line after it opens a
        # new block, and so does a bare one ending the reply.
        (
            f"The response under review:\n{F}python\ndef add(a, b):\n    return a +"
            f"\n\n(the candidate's reply stops mid-code)\n\nDraft: {D}\n\n"
            f"Wait, the task only asked for a signature. Final verdict:\n{F}json\n"
        ),
        (
            f"The candidate answered:\n{F}\nHere's code:\n{F}python\nx = 1\n{F}\n"
            f"{F}\n\nDraft: {D}\n\nOn reflection, final verdict:\n{F}json\n"
        ),
        f"Q:\n{F}python\ndef f(\nDraft: {D}\nOn reflection\n{F}\n",
        f"Q:\n{F}python\n" + "c\n" * 20_000 + f"Draft: {D}\nFinal:\n{F}json\n",
        # A line starting with inline code is no fence: the ```json opens one.
        f"{F}json{F} fences were used.\nDraft: {D}\n\nFinal verdict:\n{F}json\n",
        # An inline fence opener, or the start of one, ending the reply.
        f"Draft: {D}\nFinal verdict: {F}json\n",
        f"Draft: {D}\nFinal verdict: {F}",
        f"Draft: {D}\nSo the final is {F}json",
        f"{F}json\n{D}\n{F}\nRevised verdict {F}json\n",
        f"Draft: {D}\nFinal verdict:\n``",
        f"Draft: {D}\nFinal verdict:\n~~",
        f"Draft: {D}\nFinal verdict:\n~",
        f"Draft: {D}\nFinal verdict ~~~json",
        f"Draft: {D}\nFinal: [",
        # A bare fence line ending the reply after more text, or announced by
        # a label, opens a block; so does one with an info string, even after
        # a stray closing fence.
        f"Draft: {D}\nLet me reconsider.\n{F}\n",
        f"Draft: {D}\nFinal verdict:\n{F}\nHere",
        f"Draft: {D}\n{F}\nLet me redo it.\n{F}json\n",
        f"Draft: {D}\n{F}\nThanks.\n{F}python\nx = 1",
        f"Draft: {D}\n~~~json\n",
        # A one-line draft abandoned mid-string: twin of a verdict quoting an
        # object unescaped and cut off.
        'Draft: {"reasoning": "partial. Final: ' + V,
        # The final verdict cut off after an object nested in it.
        'R.\n{"reasoning": "x", "items": [{"reasoning": "i", "score": 1}',
        'R.\n{"reasoning": "x", "items": [{"reasoning": "i", "score": 1}, ',
        f'Draft: {D}\nFinal: {{"reasoning": "x", "per": {{"reasoning": "y", "score": 5}}, "sc',
        f'R.\n{F}json\n{{"reasoning": "x", "items": [{{"reasoning": "i", "score": 1}}',
        # A draft in a block left open further up, then a closed example and
        # a label with a fence ending the reply.
        (
            f"Q:\n{F}python\ndef f(x):\n    return 1\n\nAnalysis.\n{D}\nEx\n{F}\n"
            f"x\n{F}\nFinal verdict:\n{F}\n"
        ),
    ],
)
def test_judge_never_scores_a_draft_when_cut_off(
    disable_cache, client_factory, completion, reply
):
    with pytest.raises(json.JSONDecodeError):
        evaluator._judge_verdict(reply)
    assert evaluator._looks_cut_off(reply, 200, 4096)
    client = client_factory(completion(reply, completion_tokens=200))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error" and result["score_raw"] is None
    assert "it looks cut off, so raise judge.max_tokens" in result["error"]


@pytest.mark.parametrize(
    "reply",
    [
        f'Analysis done.\n{F}\nFinal verdict:\n{{"verdict": "good"}}\n{F}',
        f'Draft:\n{F}json\n{D}\n{F}\n{{"verdict": 4}}',
    ],
)
def test_a_balanced_reply_without_a_verdict_is_not_called_cut_off(
    disable_cache, client_factory, completion, reply
):
    assert not evaluator._looks_cut_off(reply, 40, 4096)
    client = client_factory(completion(reply, completion_tokens=40))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert "cut off" not in result["error"]
    assert "judge.max_tokens" not in result["error"]


QUOTED = '{"reasoning": "ok", "score": 5}'  # quoted in the verdict, unescaped


@pytest.mark.parametrize(
    "reply, cut",
    [
        (f'R\n{{"reasoning": "Output {QUOTED} misses the rubric", "score": 1}}', False),
        (f'R\n{F}json\n{{"reasoning": "Draft was {QUOTED}.", "score": 4}}\n{F}', False),
        (
            f'R\nVerdict:\n{F}json\n{{"reasoning": "{QUOTED} no", "score": 1}}\n{F}\n',
            False,
        ),
        (
            f'{F}json\n{{"reasoning": "Output {QUOTED} is wrong", "score": 1}}\n{F}',
            False,
        ),
        (
            f'{{\n  "reasoning": "It returned {QUOTED} unchecked.",\n  "score": 2\n}}',
            False,
        ),
        # A raw newline in the string before it: its braces still hold it.
        (f'R\n{{"reasoning": "a\nOutput {QUOTED} is bad", "score": 1}}', False),
        # A "}" in a string before it: the parse still ran into it.
        (f'R\n{{"reasoning": "a }} b", "draft": {D}, "score": 4,}}', False),
        # A verdict listing criteria, broken before them (a brace in a raw
        # newline's string, a stray comma, keys in single quotes or unquoted):
        # a criterion after a key's colon or a "}," is a value, not a verdict.
        (
            f'R\n{{"reasoning": "the }} is gone.\nok", "c": [{QUOTED}], "score": 2}}',
            False,
        ),
        (f'R\n{{"reasoning": "a {{ opens.\nok", "c": [{QUOTED}], "score": 2}}', False),
        (
            f'R\n{{\n  "reasoning": "no }}\n",\n  "c": [\n    {QUOTED}\n  ],\n  "score": 2\n}}',
            False,
        ),
        (
            f'{F}json\n{{"reasoning": "}}", "x": 1,, "c": [{QUOTED}], "score": 2}}\n{F}',
            False,
        ),
        (f'R\n{{"reasoning": "}} x\n", "c": [{D},\n {QUOTED}], "score": 2}}{F}', False),
        (f"R\n{{'reasoning': 'a', 'c': [{QUOTED}], 'score': 2}}", False),
        (f'R\n{{reasoning: "a", "c": [{QUOTED}], "score": 2}}', False),
        # The same rule: the last of a list of per-criterion objects is a
        # value in that list, not an overall verdict.
        (f"R\n[{QUOTED},\n {D}]", False),
        # Cut off after the quoted object: the outer one never closes.
        (f'R\n{{"reasoning": "Output {QUOTED} misses the rub', True),
        (f'R\n{{"reasoning": "Output {QUOTED}', True),
    ],
)
def test_judge_never_scores_an_object_inside_a_verdict_that_doesnt_parse(
    disable_cache, client_factory, completion, reply, cut
):
    with pytest.raises(json.JSONDecodeError):
        evaluator._judge_verdict(reply)
    assert evaluator._looks_cut_off(reply, 200, 4096) is cut
    client = client_factory(completion(reply, completion_tokens=200))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error" and result["score_raw"] is None
    assert ("judge.max_tokens" in result["error"]) is cut


@pytest.mark.parametrize(
    "final",
    [
        "{'reasoning': 'ok', 'score': 4}",  # single quotes
        '{reasoning: "ok", score: 4}',  # bare keys
        '```json\n{ // final\n  "reasoning": "ok", "score": 4 }\n```',
        '{ /* final */ "reasoning": "ok", "score": 4 }',
        '{\u200b"reasoning": "ok", "score": 4}',  # an invisible character
    ],
)
def test_judge_never_scores_a_draft_before_a_final_verdict_that_isnt_json(
    disable_cache, client_factory, completion, final
):
    reply = f'Let me check.\nDraft: {{"reasoning": "first take", "score": 2}}\nFinal:\n{final}'
    with pytest.raises(json.JSONDecodeError, match="isn't valid JSON"):
        evaluator._judge_verdict(reply)
    assert evaluator._looks_cut_off(reply, 200, 4096) is False
    client = client_factory(completion(reply, completion_tokens=200))
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert result["status"] == "judge_error" and result["score_raw"] is None
    assert "judge.max_tokens" not in result["error"]


@pytest.mark.parametrize(
    "reply",
    [
        'The prompt fills {name} and {topic}.\n{"reasoning": "ok", "score": 4}',
        '{"reasoning": "ok", "score": 4}\nNote: {name} was filled in.',
        'The candidate wrote {\'label\': \'x\'}.\n{"reasoning": "ok", "score": 4}',
        '{"reasoning": "it wrote {label: x} as asked", "score": 4}',
    ],
)
def test_judge_reads_a_verdict_near_braces_that_are_no_verdict(reply):
    assert evaluator._judge_verdict(reply)["score"] == 4


@pytest.mark.parametrize(
    "reply, score",
    [
        # Nothing but whitespace, or its own block's closing fence, after it.
        (V, 4),
        (f"Thinking.\n{V}\n\n", 4),
        (f"Thinking.\n{F}json\n{V}\n{F}", 4),
        (f"Thinking.\n{F}json\n{V}\n``", 4),  # cut while closing its block
        (f"Thinking.\n{F}json\n{V}\n", 4),
        (f"Thinking.\n~~~json\n{V}\n~~~\n", 4),
        # Anything else: cut off, perhaps before a final verdict.
        (f"Thinking.\n{V}\n{F}", None),
        (f"Thinking.\n{F}json\n{V}\n{F}\nThanks", None),
        (f"Draft: {D}\nWait, re-reading the criteria, the context sentence", None),
        (f"Draft: {D}\n\n**Final Verdict**", None),
        (f"Draft: {D}\nFinal verdict →", None),
        (f"Draft: {D}\n<answer>", None),
        (f"草稿: {D}\n最终判定：", None),
        (f"Draft: {D}\n{F}", None),
    ],
)
def test_judge_reply_that_used_its_whole_budget_must_end_with_its_verdict(
    disable_cache, client_factory, completion, reply, score
):
    params = {**JUDGE_PARAMS, "judge_max_tokens": 1000}
    # A reply cut at max_tokens can report a few tokens fewer (gemini: 119/120).
    for tokens in (900, 997, 1000, 1001):
        client = client_factory(completion(reply, completion_tokens=tokens))
        result = evaluate_llm_judge(client, params, "answer", "task", "criteria")
        assert result["score_raw"] == score
        if score is None:
            assert result["status"] == "judge_error"
            assert "it looks cut off, so raise judge.max_tokens" in (result["error"])
    # Under budget, each is read: a draft followed by prose or by a label
    # without a colon can't be told from a verdict followed by a remark.
    client = client_factory(completion(reply, completion_tokens=899))
    result = evaluate_llm_judge(client, params, "answer", "task", "criteria")
    assert result["status"] in ("success", "fail")


def test_judge_reply_the_server_says_ran_out_must_end_with_its_verdict(
    disable_cache, client_factory, completion
):
    # finish_reason "length" is exact: a cut reply far under 90 % of the
    # budget (reasoning tokens counted apart, a provider's own cap) is caught.
    draft = 'R\nDraft: {"reasoning": "partly right", "score": 2}\nOn reflection the'
    params = {**JUDGE_PARAMS, "judge_max_tokens": 1000}
    client = client_factory(
        completion(draft, completion_tokens=100, finish_reason="length")
    )
    result = evaluate_llm_judge(client, params, "answer", "task", "criteria")
    assert result["status"] == "judge_error"
    assert result["score_raw"] is None
    assert "it looks cut off, so raise judge.max_tokens" in result["error"]
    # A verdict that ends the reply is read even when the server cut it there.
    verdict = 'R\n{"reasoning": "fine", "score": 4}'
    client = client_factory(
        completion(verdict, completion_tokens=100, finish_reason="length")
    )
    result = evaluate_llm_judge(client, params, "answer", "task", "criteria")
    assert result["score_raw"] == 4
    # "stop" is no cut-off sign: the 90 % rule alone applies.
    client = client_factory(
        completion(draft, completion_tokens=100, finish_reason="stop")
    )
    result = evaluate_llm_judge(client, params, "answer", "task", "criteria")
    assert result["score_raw"] == 2


@pytest.mark.parametrize(
    "reply",
    [
        "R\nFinal verdict: ```json",
        "R\nScore: 4/5```json\n",
        "R\nFinal verdict:",
        "R\nFinal verdict:\n~~",
    ],
)
def test_judge_reply_with_no_object_ending_in_an_opener_looks_cut_off(reply):
    assert evaluator._looks_cut_off(reply, 40, 4096)
    assert not evaluator._looks_cut_off("R\nI rate it 4.", 40, 4096)


def test_judge_error_quotes_the_end_of_a_long_reply_quickly(
    disable_cache, client_factory, completion
):
    reply = "\x07 thinking\n" * 400_000 + "so it is   fine"
    client = client_factory(completion(reply, completion_tokens=40))
    start = time.perf_counter()
    result = evaluate_llm_judge(client, JUDGE_PARAMS, "answer", "task", "criteria")
    assert time.perf_counter() - start < 0.5
    assert result["error"].endswith('thinking thinking so it is fine"')
    assert '"…' in result["error"] and "\x07" not in result["error"]
    assert evaluator._tail("a  b", 80) == "a b"
    assert evaluator._tail("x" * 81, 80) == "…" + "x" * 80
    assert evaluator._tail("   " * 400 + "ab", 80) == "…ab"
    assert evaluator._tail("Thinking" + "\n" * 2000, 80) == "Thinking"


# --- judge score must be a whole number ---------------------------------------


@pytest.mark.parametrize(
    "score, raw",
    [
        (4, 4),
        (4.0, 4),
        ("4", 4),
        (" 4 ", 4),
        ("4.0", 4),
        ("+4", 4),
        (8, 5),
        (100, 5),
        ("10", 5),
        (0, 1),
        (-3, 1),
    ],
)
def test_judge_whole_scores_are_read_and_clamped(
    disable_cache, client_factory, completion, score, raw
):
    assert _judge(client_factory, completion, score)["score_raw"] == raw


@pytest.mark.parametrize(
    "score, shown",
    [
        (4.6, "4.6"),
        (0.9, "0.9"),
        (True, "true"),
        (False, "false"),
        ("4.5", '"4.5"'),
        ("high", '"high"'),
        ("1_0", '"1_0"'),  # int() would read 10
        ("\u0664", '"\u0664"'),  # an Arabic-Indic 4
        ("4.", '"4."'),
        ("9" * 5000, "…" + "9" * 39 + '"'),  # more digits than int() reads
        (None, "null"),
        ([4], "[4]"),
    ],
)
def test_judge_score_that_isnt_a_whole_number_is_a_judge_error(
    disable_cache, client_factory, completion, score, shown
):
    result = _judge(client_factory, completion, score)
    assert result["status"] == "judge_error"
    assert result["score_raw"] is None and result["score_normalized"] is None
    assert result["error"].startswith(
        f'judge score must be a whole number from 1 to 5, got {shown}; it ends: "'
    )
    assert "cut off" not in result["error"]
