"""Tests for the insight layer: tag breakdown, winners, and the CI gate.

All pure — no API, no I/O.
"""

from __future__ import annotations

import itertools

import pytest

from evalblink.analysis import (
    best_quality,
    best_value,
    cache_use,
    combo_score,
    fail_safe_score,
    summarize,
    tag_breakdown,
)

_AUTO = object()


_IDS = itertools.count()


def _case(tags, match_result, match_score=_AUTO):
    # A real (scored) case derives match_score from match_result; pass
    # match_score=None to model a pipeline error (judge API/parse failure).
    if match_score is _AUTO:
        match_score = 1.0 if match_result else 0.0
    return {
        "id": f"c{next(_IDS)}",
        "tags": tags,
        "match_result": match_result,
        "match_score": match_score,
    }


def _error_case(tags):
    return _case(tags, match_result=False, match_score=None)


def _combo(model, prompt_id, score, total_cost, cases):
    return {
        "model": model,
        "prompt_id": prompt_id,
        "score": score,
        "total_cost": total_cost,
        "test_cases": cases,
    }


def test_tag_breakdown_counts_multi_tag_cases_toward_each_tag():
    combo = _combo(
        "m",
        "p",
        50.0,
        0.0,
        [
            _case(["easy", "order"], True),
            _case(["easy"], True),
            _case(["edge_case", "order"], False),
        ],
    )
    rows = {r["tag"]: r for r in tag_breakdown(combo)}
    assert rows["easy"] == {
        "tag": "easy",
        "cases": 2,
        "scored": 2,
        "errors": 0,
        "quality": 100.0,
        "warn": False,
        "few": False,
    }
    # "order" appears on a passing and a failing case → 50%, on too few to warn.
    assert rows["order"]["cases"] == 2
    assert rows["order"]["quality"] == 50.0
    assert rows["order"]["warn"] is False
    assert rows["order"]["few"] is True
    assert rows["edge_case"]["quality"] == 0.0


def test_tag_breakdown_excludes_pipeline_errors_from_denominator():
    # One pass + one judge error on the same tag → 100% over 1 scored case,
    # not 50%. The error is tallied separately and never warns.
    combo = _combo("m", "p", 100.0, 0.0, [_case(["t"], True), _error_case(["t"])])
    row = tag_breakdown(combo)[0]
    assert row == {
        "tag": "t",
        "cases": 2,
        "scored": 1,
        "errors": 1,
        "quality": 100.0,
        "warn": False,
        "few": False,
    }


def test_tag_breakdown_all_errors_tag_has_no_quality_and_no_warn():
    combo = _combo("m", "p", 0.0, 0.0, [_error_case(["t"])])
    row = tag_breakdown(combo)[0]
    assert row["scored"] == 0
    assert row["errors"] == 1
    assert row["quality"] is None
    assert row["warn"] is False


def test_tag_breakdown_warn_boundary_at_70():
    # 7/10 = exactly 70% → not a warning; 69% would warn.
    at_70 = _combo("m", "p", 0, 0, [_case(["t"], i < 7) for i in range(10)])
    below = _combo("m", "p", 0, 0, [_case(["t"], i < 6) for i in range(10)])
    assert tag_breakdown(at_70)[0]["warn"] is False
    assert tag_breakdown(below)[0]["warn"] is True


def test_tag_breakdown_warns_from_five_scored_test_cases_on():
    def row(cases):
        [row] = tag_breakdown(_combo("m", "p", 0, 0, cases))
        return row["warn"], row["few"]

    four = [_case(["t"], False) for _ in range(4)]
    assert row(four) == (False, True)
    assert row([*four, _case(["t"], False)]) == (True, False)
    # A pipeline error is no evidence, and neither is a repeat of a case.
    assert row([*four, _error_case(["t"])]) == (False, True)
    repeats = [{**tc, "sample": n} for tc in four for n in range(3)]
    assert row(repeats) == (False, True)
    # At or above 70 % there is nothing to say, however few the cases.
    assert row([_case(["t"], True)]) == (False, False)


def test_tag_breakdown_sorts_warnings_then_few_then_by_name():
    combo = _combo(
        "m",
        "p",
        0,
        0,
        [
            _case(["aaa"], True),  # 100%
            *(_case(["zebra"], False) for _ in range(5)),  # 0%: warns
            *(_case(["yak"], False) for _ in range(5)),  # 0%: warns
            _case(["mule"], False),  # 0% of one case: few
        ],
    )
    assert [r["tag"] for r in tag_breakdown(combo)] == ["yak", "zebra", "mule", "aaa"]


def test_tag_breakdown_omits_untagged_cases():
    combo = _combo("m", "p", 0, 0, [_case([], True), _case(None, True)])
    assert tag_breakdown(combo) == []


def test_best_quality_breaks_ties_by_lower_cost():
    a = _combo("a", "p", 90.0, 0.50, [])
    b = _combo("b", "p", 90.0, 0.10, [])
    assert best_quality([a, b]) is b


def test_best_value_prefers_score_per_dollar():
    pricey = _combo("pricey", "p", 96.0, 0.45, [])
    cheap = _combo("cheap", "p", 88.0, 0.04, [])
    assert best_value([pricey, cheap]) is cheap


def test_best_value_breaks_ties_under_the_cost_floor_by_lower_cost():
    # Both cost under the floor: the same score per (floored) dollar.
    pricier = _combo("openai/gpt-oss-20b", "p", 66.7, 0.000023, [])
    cheaper = _combo("google/gemini-flash-lite", "p", 66.7, 0.000006, [])
    assert best_value([pricier, cheaper]) is cheaper
    assert best_value([cheaper, pricier]) is cheaper


def test_best_value_falls_back_to_top_score_when_all_free():
    low = _combo("low", "p", 70.0, 0.0, [])
    high = _combo("high", "p", 95.0, 0.0, [])
    assert best_value([low, high]) is high


def test_summarize_gate_above_below_and_at_threshold():
    top = _combo("m", "p", 85.0, 0.0, [_case(["t"], True)])
    assert summarize([top], 80)["passed"] is True
    assert summarize([top], 85)["passed"] is True  # at threshold passes
    assert summarize([top], 90)["passed"] is False


def test_summarize_no_threshold_passes():
    top = _combo("m", "p", 10.0, 0.0, [_case(["t"], False) for _ in range(5)])
    s = summarize([top], None)
    assert s["passed"] is True
    assert s["warnings"] == ["t"]


def test_summarize_reports_single_combo_error_total():
    top = {
        "model": "m",
        "prompt_id": "p",
        "score": 100.0,
        "total_cost": 0.0,
        "errors": 2,
        "test_cases": [_case(["t"], True)],
    }
    assert summarize([top], None)["errors"] == 2


def test_summarize_empty_results_is_none():
    assert summarize([], 90) is None


def test_summarize_errors_is_the_run_total_not_the_best_combo():
    best = {**_combo("m", "a", 100.0, 0.0, [_case(["t"], True)]), "errors": 0}
    worse = {**_combo("m", "b", 50.0, 0.0, [_case(["t"], False)]), "errors": 3}
    assert summarize([best, worse], None)["errors"] == 3


def test_gate_counts_unscored_cases_as_failures():
    from evalblink.analysis import summarize

    # 1 of 10 scored (and passed): 100% of scored, but 10% for the gate.
    combo = {
        "model": "m",
        "prompt_id": "v1",
        "score": 100.0,
        "success": 1,
        "total": 10,
        "total_cost": 0.0,
        "errors": 9,
        "test_cases": [],
    }
    summary = summarize([combo], 80)
    assert summary["gate_score"] == 10.0 and summary["passed"] is False
    assert summarize([combo], 10)["passed"] is True
    assert summarize([combo], None)["passed"] is True  # no gate configured


def test_nothing_scored_never_passes_even_with_a_zero_threshold():
    combo = {**_combo("m", "p", 0.0, 0.0, [_error_case([])]), "total": 1}
    combo.update(success=0, errors=1)
    assert summarize([combo], 0)["passed"] is False
    assert summarize([combo], None)["passed"] is False
    scored = {**combo, "success": 0, "errors": 0}
    assert summarize([scored], 0)["passed"] is True
    assert summarize([scored], None)["passed"] is True


def test_gate_decides_on_the_combo_it_names():
    def combo(model, prompt, success):
        c = _combo(model, prompt, success * 10.0, 0.0, [_case([], True)] * 10)
        return {**c, "success": success, "total": 10, "errors": 0}

    results = [combo("a", "v1", 9), combo("b", "v1", 5), combo("b", "v2", 7)]
    assert summarize(results, 80)["passed"] is True  # best combo: a / v1
    assert summarize(results, 80, {"model": "b"})["passed"] is False
    assert summarize(results, 60, {"model": "b"})["gate_score"] == 70.0
    assert summarize(results, 60, {"model": "b", "prompt": "v1"})["passed"] is False
    assert summarize(results, 60, {"prompt": "v2"})["gate"] == {"prompt": "v2"}


def test_a_gate_matching_no_combo_never_passes():
    combo = {
        **_combo("a", "v1", 100.0, 0.0, [_case([], True)]),
        "success": 1,
        "total": 1,
    }
    summary = summarize([combo], 50, {"model": "nope"})
    assert summary["gate_score"] == 0.0 and summary["passed"] is False


# ── combos with nothing scored (every case a pipeline error) ─────────────────


def _unscored(model, prompt_id, total_cost=0.0, score=None):
    """A combo whose cases all hit a pipeline error: score ``None`` (or the
    ``0.0`` records from before that rule stored)."""
    combo = _combo(model, prompt_id, score, total_cost, [_error_case(["t"])] * 3)
    return {**combo, "success": 0, "scored": 0, "errors": 3, "total": 3}


def _scored(model, prompt_id, success, total_cost):
    cases = [{**_case(["t"], i < success), "id": f"c{i}"} for i in range(3)]
    combo = _combo(model, prompt_id, success / 3 * 100, total_cost, cases)
    return {**combo, "success": success, "scored": 3, "errors": 0, "total": 3}


def test_combo_score_is_none_with_nothing_scored_old_records_included():
    assert combo_score(_unscored("m", "v1")) is None
    assert combo_score(_unscored("m", "v1", score=0.0)) is None  # old record
    # An old record without `scored`: total minus errors gives it away.
    assert combo_score({"score": 0.0, "total": 2, "errors": 2}) is None
    assert combo_score({"score": 0.0, "total": 2, "errors": 0}) == 0.0
    assert combo_score(_scored("m", "v1", 0, 0.0)) == 0.0  # a real 0 %


def test_an_unscored_combo_is_never_best_fastest_or_tied():
    # The scored combo really is 0 % and costs more: before, the all-error
    # combo tied it at 0.0 and won on cost.
    for score in (None, 0.0):  # current records, and old ones
        dead = {**_unscored("m/dead", "v1", score=score), "latency_p50_s": 0.1}
        real = {**_scored("m/real", "v1", 0, 0.0001), "latency_p50_s": 2.0}
        other = {**_scored("m/other", "v1", 1, 0.0002), "latency_p50_s": 3.0}
        assert best_quality([dead, real])["model"] == "m/real"
        assert best_value([dead, real])["model"] == "m/real"
        summary = summarize([dead, real, other], None)
        assert summary["best_quality"]["model"] == "m/other"
        assert summary["fastest"]["model"] == "m/real"  # not the faster dead one
        assert "m/dead" not in [c["model"] for c in summary["within_noise"]]


def test_nothing_scored_names_no_best_combo():
    results = [_unscored("m", "v1"), _unscored("m", "v2")]
    assert best_quality(results) is None and best_value(results) is None
    summary = summarize(results, None)
    assert summary["best_quality"] is None and summary["best_value"] is None
    assert summary["best_interval"] is None and summary["tag_breakdown"] == []
    assert summary["fastest"] is None and summary["within_noise"] == []
    assert summary["errors"] == 6 and summary["passed"] is False
    # An old record of the same run (score 0.0) reads the same.
    old = [_unscored("m", "v1", score=0.0), _unscored("m", "v2", score=0.0)]
    assert summarize(old, None)["best_quality"] is None


def test_a_gated_combo_with_no_score_fails_the_gate():
    results = [_scored("a", "v1", 3, 0.0), _unscored("b", "v1")]
    assert summarize(results, 0)["passed"] is True  # the best combo decides
    gated = summarize(results, 0, {"model": "b"})
    assert gated["passed"] is False and gated["gate_score"] == 0.0
    # Nothing to blame: 0 % is not below 0, the gate failed on having no score.
    assert gated["gate_scored"] is False and gated["gate_blamed"] == []
    assert gated["gate_combos"] == 1


def _mixed(model, success, errors, total=4):
    """A combo with ``errors`` unscored cases, ``success`` of the rest passed."""
    combo = _combo(model, "v1", None, 0.0, [])
    if total > errors:
        combo["score"] = success / (total - errors) * 100
    return {**combo, "success": success, "total": total, "errors": errors}


@pytest.mark.parametrize(
    "results, threshold, gate, blamed",
    [
        # Passing: nothing to blame.
        ([_mixed("a", 3, 1)], 50, None, []),
        # Its scored cases alone clear the bar: the unscored one decided it.
        ([_mixed("a", 3, 1)], 90, None, [("a", 1)]),
        # It fails on its scored cases anyway.
        ([_mixed("a", 1, 1)], 90, None, []),
        # Only the gated combos' unscored cases count, never another's.
        ([_mixed("a", 3, 1), _mixed("b", 1, 0)], 90, {"model": "b"}, []),
        # A combo with nothing scored, beside one with a score: not blamed.
        ([_mixed("a", 3, 1), _mixed("b", 0, 4)], 90, None, [("a", 1)]),
    ],
)
def test_the_gate_names_the_combos_whose_errors_failed_it(
    results, threshold, gate, blamed
):
    summary = summarize(results, threshold, gate)
    assert [(c["model"], c["errors"]) for c in summary["gate_blamed"]] == blamed
    assert summary["gate_combos"] == (1 if gate else len(results))
    assert summary["gate_scored"] is True
    assert summarize(results, None, gate)["gate_blamed"] == []  # no gate set


@pytest.mark.parametrize("threshold", [0, 50, 80, 100])
def test_a_gate_with_no_score_fails_on_that_at_any_threshold(threshold):
    # Its unscored cases are not "below the threshold once counted as
    # failures": there is no score at all, whatever the bar.
    results = [_mixed("a", 4, 0), _mixed("b", 0, 4)]
    summary = summarize(results, threshold, {"model": "b"})
    assert summary["passed"] is False and summary["gate_scored"] is False
    assert summary["gate_blamed"] == []


def test_a_rate_equal_to_the_threshold_passes_whatever_the_rounding():
    for total in (7, 29, 50, 100, 110):
        for success in range(total + 1):
            if 100 * success % total:
                continue
            combo = {"success": success, "total": total}
            assert fail_safe_score(combo) == 100 * success // total


# ── what came from the cache ──────────────────────────────────────────────────


def _reply(**fields):
    return {**_case([], True), "cost": 0.25, "judge_cost": 0.5, **fields}


def test_cache_use_counts_both_replies_and_only_what_was_spent():
    cases = [
        _reply(from_cache=True, judge_from_cache=False),
        _reply(from_cache=False),  # not judged: no judge reply
        _reply(),  # an API error: no reply at all
    ]
    combos = [_combo("m", "p", 100.0, 0.0, cases[:1])]
    combos.append(_combo("m", "q", 100.0, 0.0, cases[1:]))
    assert cache_use(combos) == {
        "replies": 3,
        "cached": 1,
        "spent": 0.75,
        "spent_unknown": False,
    }
    combos[1]["test_cases"][0]["spent_unknown"] = True
    assert summarize(combos, None)["cache"]["spent_unknown"] is True


@pytest.mark.parametrize("cost", [10**400, float("nan"), True, "1", None])
def test_cache_use_survives_a_damaged_cost(cost):
    use = cache_use(
        [_combo("m", "p", 100.0, 0.0, [_reply(from_cache=False, cost=cost)])]
    )
    assert use["spent"] == 0 and use["spent_unknown"] is True


def test_cache_use_is_none_for_a_record_that_does_not_say():
    assert cache_use([_combo("m", "p", 100.0, 0.0, [_case([], True)])]) is None
