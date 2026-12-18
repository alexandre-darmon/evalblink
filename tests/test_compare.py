"""Tests for the run-to-run diff: matching, deltas, missing combos, schema."""

from __future__ import annotations

import json

import pytest

from evalblink import compare, reporter


def _combo(model, prompt_id, score, cost):
    return {"model": model, "prompt_id": prompt_id, "score": score, "total_cost": cost}


def _record(run_id, combos, schema_version=1):
    return {
        "schema_version": schema_version,
        "run_id": run_id,
        "results": combos,
    }


def test_diff_computes_score_and_cost_deltas_for_matched_combos():
    a = _record("run_a", [_combo("m/x", "v1", 80.0, 0.10)])
    b = _record("run_b", [_combo("m/x", "v1", 86.0, 0.12)])
    result = compare.diff(a, b)

    [row] = result["rows"]
    assert row["present_in"] == "both"
    assert row["score_delta"] == 6.0
    assert round(row["cost_delta"], 4) == 0.02
    assert result["run_a"] == "run_a" and result["run_b"] == "run_b"
    assert "1/1" in result["verdict"] or "all 1" in result["verdict"]


def test_diff_flags_combos_present_in_only_one_run():
    a = _record("run_a", [_combo("m/x", "v1", 80.0, 0.10)])
    b = _record(
        "run_b",
        [_combo("m/x", "v1", 80.0, 0.10), _combo("m/y", "v1", 90.0, 0.20)],
    )
    rows = {(r["model"], r["prompt_id"]): r for r in compare.diff(a, b)["rows"]}

    assert rows[("m/x", "v1")]["present_in"] == "both"
    only = rows[("m/y", "v1")]
    assert only["present_in"] == "b_only"
    assert only["score_a"] is None
    assert only["score_delta"] is None


def test_load_record_defaults_missing_schema_version_to_zero(tmp_path):
    path = tmp_path / "legacy.json"
    # A legacy record written before schema_version existed.
    path.write_text(
        json.dumps({"run_id": "old", "benchmark": "b", "timestamp": "t", "results": []})
    )
    record = compare.load_record(str(path))
    assert record["schema_version"] == 0


def test_diff_notes_version_mismatch_but_still_compares():
    a = _record("run_a", [_combo("m/x", "v1", 80.0, 0.10)], schema_version=0)
    b = _record("run_b", [_combo("m/x", "v1", 90.0, 0.10)], schema_version=1)
    result = compare.diff(a, b)

    assert result["version_note"] is not None
    assert "v0" in result["version_note"] and "v1" in result["version_note"]
    # Mismatch must not stop the comparison.
    assert result["rows"][0]["score_delta"] == 10.0


def test_diff_with_no_common_combos():
    a = _record("run_a", [_combo("m/x", "v1", 80.0, 0.10)])
    b = _record("run_b", [_combo("m/y", "v2", 90.0, 0.10)])
    result = compare.diff(a, b)
    assert "No combos in common" in result["verdict"]
    assert {r["present_in"] for r in result["rows"]} == {"a_only", "b_only"}


# --- test-level diff (--detailed) -------------------------------------------


def _case(case_id, result, score, tags=None):
    """A test-case result dict; ``score=None`` models a pipeline (judge) error."""
    return {
        "id": case_id,
        "tags": tags or [],
        "match_result": result,
        "match_score": score,
    }


def _combo_tc(model, prompt_id, cases, score=0.0, cost=0.0):
    return {
        "model": model,
        "prompt_id": prompt_id,
        "score": score,
        "total_cost": cost,
        "test_cases": cases,
    }


def test_classify_case_covers_every_transition():
    cl = compare._classify_case
    assert cl(_case("c", True, 1.0), _case("c", False, 0.0)) == "regressed"
    assert cl(_case("c", False, 0.0), _case("c", True, 1.0)) == "improved"
    assert cl(_case("c", True, 1.0), _case("c", True, 1.0)) == "unchanged"
    assert cl(_case("c", True, 1.0), _case("c", False, None)) == "new_error"
    assert cl(_case("c", False, None), _case("c", True, 1.0)) == "recovered"
    assert cl(_case("c", False, None), _case("c", False, None)) == "still_error"


def test_new_error_is_not_counted_as_a_regression():
    # A pass that becomes a judge error is a pipeline failure, never a real fail.
    a = _combo_tc("m/x", "v1", [_case("c1", True, 1.0)])
    b = _combo_tc("m/x", "v1", [_case("c1", False, None)])
    cd = compare.case_diff(a, b)
    assert cd["rollup"]["new_error"] == 1
    assert cd["rollup"]["regressed"] == 0


def test_case_diff_handles_added_and_removed_cases():
    a = _combo_tc("m/x", "v1", [_case("c1", True, 1.0)])
    b = _combo_tc("m/x", "v1", [_case("c2", True, 1.0)])
    cd = compare.case_diff(a, b)
    by_id = {r["id"]: r for r in cd["rows"]}
    assert by_id["c1"]["transition"] == "removed"
    assert by_id["c2"]["transition"] == "added"
    assert cd["rollup"]["removed"] == 1 and cd["rollup"]["added"] == 1


def test_detailed_diff_aggregates_totals_worst_and_tags():
    # conv_002 regresses in BOTH combos; conv_001 improves in one.
    a = _record(
        "run_a",
        [
            _combo_tc(
                "m/x",
                "v1",
                [
                    _case("conv_001", False, 0.0, ["easy"]),
                    _case("conv_002", True, 1.0, ["edge_case"]),
                ],
            ),
            _combo_tc(
                "m/y",
                "v1",
                [_case("conv_002", True, 1.0, ["edge_case"])],
            ),
        ],
    )
    b = _record(
        "run_b",
        [
            _combo_tc(
                "m/x",
                "v1",
                [
                    _case("conv_001", True, 1.0, ["easy"]),
                    _case("conv_002", False, 0.0, ["edge_case"]),
                ],
            ),
            _combo_tc(
                "m/y",
                "v1",
                [_case("conv_002", False, 0.0, ["edge_case"])],
            ),
        ],
    )
    result = compare.detailed_diff(a, b)
    summary = result["summary"]

    assert summary["improved"] == 1  # conv_001 in m/x
    assert summary["regressed"] == 2  # conv_002 in both combos
    assert summary["net"] == -1

    # conv_002 is the systematic regression: 2 of 2 combos.
    worst = {item["id"]: item["count"] for item in summary["worst_regressed"]}
    assert worst["conv_002"] == 2

    # Tag net: edge_case -2 (two regressions), easy +1 (one improvement).
    tag_net = {item["tag"]: item["net"] for item in summary["tag_net"]}
    assert tag_net["edge_case"] == -2
    assert tag_net["easy"] == 1
    # Worst-first ordering puts edge_case ahead of easy.
    assert summary["tag_net"][0]["tag"] == "edge_case"


@pytest.mark.parametrize(
    "improved, regressed, direction",
    [
        (0, 5, "(net 5 case(s) regressed)"),
        (6, 0, "(net 6 case(s) improved)"),
        (2, 2, "(no net quality change)"),
    ],
)
def test_the_case_verdict_states_the_net_without_a_sign(improved, regressed, direction):
    totals = {
        "improved": improved,
        "regressed": regressed,
        "new_error": 0,
        "recovered": 0,
    }
    verdict = compare._case_verdict(totals)
    assert verdict == f"Run B: {improved} improved, {regressed} regressed {direction}."
    assert "-" not in verdict and "+" not in verdict


def test_detailed_diff_only_includes_shared_combos():
    a = _record("run_a", [_combo_tc("m/x", "v1", [_case("c1", True, 1.0)])])
    b = _record(
        "run_b",
        [
            _combo_tc("m/x", "v1", [_case("c1", True, 1.0)]),
            _combo_tc("m/y", "v1", [_case("c1", True, 1.0)]),
        ],
    )
    result = compare.detailed_diff(a, b)
    keys = {(c["model"], c["prompt_id"]) for c in result["case_combos"]}
    assert keys == {("m/x", "v1")}  # m/y is b_only, gets no case diff


def test_diff_flags_combos_whose_pipeline_errors_changed():
    a = _record("a", [{**_combo("m/x", "v1", 50.0, 0.1), "errors": 0}])
    b = _record(
        "b",
        [
            {**_combo("m/x", "v1", 100.0, 0.1), "errors": 3},
            {**_combo("m/y", "v1", 90.0, 0.1), "errors": 2},
        ],
    )
    result = compare.diff(a, b)
    rows = {r["model"]: r for r in result["rows"]}
    assert (rows["m/x"]["errors_a"], rows["m/x"]["errors_b"]) == (0, 3)
    assert (rows["m/y"]["errors_a"], rows["m/y"]["errors_b"]) == (None, 2)
    assert result["verdict"].startswith("No like-for-like shared combos.")
    assert "1 shared combo(s) left out" in result["verdict"]


def test_diff_without_error_changes_adds_no_note():
    a = _record("a", [{**_combo("m/x", "v1", 50.0, 0.1), "errors": 1}])
    b = _record("b", [{**_combo("m/x", "v1", 60.0, 0.1), "errors": 1}])
    assert "pipeline errors" not in compare.diff(a, b)["verdict"]
    old = _record("old", [_combo("m/x", "v1", 50.0, 0.1)])  # no errors key
    assert "pipeline errors" not in compare.diff(old, old)["verdict"]


def test_uneven_combos_are_not_counted_as_improved_and_sort_first():
    a = _record(
        "a",
        [
            {**_combo("m/x", "v1", 50.0, 0.1), "errors": 0},
            {**_combo("m/y", "v1", 50.0, 0.1), "errors": 0},
            {**_combo("m/a", "v1", 50.0, 0.1), "errors": 0},
            {**_combo("m/z", "v1", 50.0, 0.1), "errors": 0},
        ],
    )
    b = _record(
        "b",
        [
            {**_combo("m/x", "v1", 100.0, 0.1), "errors": 2},  # "better" via errors
            {**_combo("m/y", "v1", 60.0, 0.1), "errors": 0},  # real improvement
            {**_combo("m/a", "v1", 50.0, 0.1), "errors": 0},  # stable
            {**_combo("m/z", "v1", 50.0, 0.1), "errors": 1},  # same score, uneven
        ],
    )
    result = compare.diff(a, b)
    assert result["verdict"].startswith("Run B improves quality on 1/2 shared")
    assert "2 shared combo(s) left out" in result["verdict"]
    assert result["rows"][-1]["model"] == "m/a"  # only the stable row sorts last


def test_a_record_without_error_counts_compares_as_zero_errors():
    old = _record("old", [_combo("m/x", "v1", 50.0, 0.1)])  # pre-0.1.1: no errors
    new = _record("new", [{**_combo("m/x", "v1", 60.0, 0.1), "errors": 0}])
    result = compare.diff(old, new)
    assert result["rows"][0]["errors_a"] == 0
    assert "left out" not in result["verdict"]


def _gate_row(gate_delta, same_cases=True, errors=(0, 0)):
    return {
        "present_in": "both",
        "same_cases": same_cases,
        "gate_delta": gate_delta,
        "errors_a": errors[0],
        "errors_b": errors[1],
    }


def test_regressions_boundaries():
    def hits(delta, tolerance, **kw):
        return len(compare.regressions({"rows": [_gate_row(delta, **kw)]}, tolerance))

    assert hits(-0.01, 0) == 0  # float noise is not a drop
    assert hits(-0.1, 0) == 1
    assert hits(-2.0, 2) == 0  # "more than POINTS"
    assert hits(-2.1, 2) == 1
    assert hits(-50, 0, same_cases=False) == 0  # a different slice of cases
    assert hits(-50, 0, errors=(0, 3)) == 1  # broke with new errors: a regression
    rows = [{"present_in": "a_only", "gate_delta": None, "same_cases": None}]
    assert compare.regressions({"rows": rows}, 0) == []


# ── the verdict counts regressions ────────────────────────────────────────────


def _counted(model, success, total=10):
    """A combo with counts, so ``within_noise`` can judge its score."""
    return {
        **_combo(model, "v1", success / total * 100, 0.1),
        "success": success,
        "total": total,
        "errors": 0,
    }


def test_the_verdict_tells_a_regression_from_no_change():
    a = _record("a", [_combo("m/x", "v1", 80.0, 0.1)])
    worse = _record("b", [_combo("m/x", "v1", 60.0, 0.1)])
    assert compare.diff(a, worse)["verdict"] == (
        "Run B regresses quality on all 1 shared combo(s)."
    )
    assert compare.diff(a, a)["verdict"] == (
        "Run B leaves quality unchanged on all 1 shared combo(s)."
    )
    assert compare.diff(worse, a)["verdict"] == (
        "Run B improves quality on all 1 shared combo(s)."
    )


def test_the_verdict_names_gains_and_drops_together():
    a = _record(
        "a",
        [
            _combo("m/x", "v1", 50.0, 0.1),
            _combo("m/y", "v1", 50.0, 0.1),
            _combo("m/z", "v1", 50.0, 0.1),
        ],
    )
    b = _record(
        "b",
        [
            _combo("m/x", "v1", 70.0, 0.1),
            _combo("m/y", "v1", 30.0, 0.1),
            _combo("m/z", "v1", 50.0, 0.1),
        ],
    )
    assert compare.diff(a, b)["verdict"] == (
        "Run B improves quality on 1/3 shared combo(s) and regresses on 1/3."
    )
    only_down = _record("b", [_combo("m/x", "v1", 50.0, 0.1), *b["results"][1:]])
    assert compare.diff(a, only_down)["verdict"] == (
        "Run B regresses quality on 1/3 shared combo(s)."
    )


def test_the_verdict_says_when_a_drop_is_within_noise():
    result = compare.diff(
        _record("a", [_counted("m/x", 9)]), _record("b", [_counted("m/x", 8)])
    )
    assert result["rows"][0]["noise"] is True
    assert result["verdict"] == (
        "Run B regresses quality on all 1 shared combo(s)."
        " None of these drops is beyond noise (95%)."
    )
    big = compare.diff(
        _record("a", [_counted("m/x", 90, 100), _counted("m/y", 9)]),
        _record("b", [_counted("m/x", 20, 100), _counted("m/y", 8)]),
    )
    assert big["verdict"].endswith("1 of these drops is beyond noise (95%).")
    three = compare.diff(
        _record(
            "a",
            [_counted("m/x", 90, 100), _counted("m/y", 90, 100), _counted("m/z", 9)],
        ),
        _record(
            "b",
            [_counted("m/x", 20, 100), _counted("m/y", 20, 100), _counted("m/z", 8)],
        ),
    )
    assert three["verdict"].endswith("2 of these drops are beyond noise (95%).")


def test_unscored_shared_counts_combos_left_out_for_having_no_score():
    unscored = {**_combo("m/x", "v1", None, 0.0), "total": 3, "errors": 3}
    scored = _combo("m/y", "v1", 50.0, 0.0)
    result = compare.diff(
        _record("a", [unscored, scored]), _record("b", [unscored, scored])
    )
    assert compare.unscored_shared(result) == 1 and compare.compared(result) == 1
    only = compare.diff(_record("a", [unscored]), _record("b", [unscored]))
    assert compare.unscored_shared(only) == 1 and compare.compared(only) == 0


# ── a combo with no scored case has score None ────────────────────────────────


def _unscored(model="m/x", total=3):
    return {
        **_combo(model, "v1", None, 0.0),
        "success": 0,
        "total": total,
        "errors": total,
    }


def test_load_record_accepts_a_null_score(tmp_path):
    case = {"id": "c1", "match_score": None, "total_cost": 0.0}
    combo = {
        **_unscored(total=1),
        "total_prompt_tokens": 0,
        "total_completion_tokens": 0,
        "test_cases": [case],
    }
    record = {"benchmark": "b", "timestamp": "t", "results": [combo]}
    path = tmp_path / "r.json"
    path.write_text(json.dumps(record))
    assert compare.load_record(str(path))["results"][0]["score"] is None
    combo.pop("score")
    for broken in ({**combo, "score": "80"}, {**combo, "score": 1e999}, combo):
        path.write_text(json.dumps({**record, "results": [broken]}))
        with pytest.raises(compare.RecordError, match=r"results\[0\]\.score is miss"):
            compare.load_record(str(path))


def test_an_unscored_combo_has_no_quality_delta(capsys):
    result = compare.diff(
        _record("a", [_counted("m/x", 8)]), _record("b", [_unscored(total=10)])
    )
    [row] = result["rows"]
    assert (row["score_a"], row["score_b"], row["score_delta"]) == (80.0, None, None)
    assert row["noise"] is False
    # Still a regression for the fail-safe check: it broke with new errors.
    assert row["gate_delta"] == -80.0
    assert compare.regressions(result, 0) == [row]
    assert "left out" in result["verdict"]  # its error count changed
    reporter.render_comparison(result)  # no crash on the None score
    assert "pipeline errors" in capsys.readouterr().out
    # Both sides unscored: no quality on either side, so left out of the verdict.
    both = compare.diff(_record("a", [_unscored()]), _record("b", [_unscored()]))
    assert both["rows"][0]["score_delta"] is None
    assert both["verdict"] == (
        "No like-for-like shared combos. 1 shared combo(s) left out: nothing could"
        " be scored in either run."
    )


def test_an_old_unscored_record_compares_with_a_new_one():
    old = {**_unscored(), "score": 0.0}  # how records stored it before
    result = compare.diff(_record("a", [old]), _record("b", [_unscored()]))
    assert result["rows"][0]["score_a"] is None  # 0.0 over no scored case
    assert result["rows"][0]["score_delta"] is None
    assert compare.regressions(result, 0) == []  # fail-safe rate 0 → 0
    assert compare.diff(_record("a", [old]), _record("b", [old]))["verdict"] == (
        "No like-for-like shared combos. 1 shared combo(s) left out: nothing could"
        " be scored in either run."
    )


@pytest.mark.parametrize("old_side", [False, True])
def test_compare_renders_a_combo_unscored_in_both_runs(capsys, old_side):
    a = {**_unscored(), "score": 0.0} if old_side else _unscored()
    result = compare.diff(
        _record("a", [a, _counted("m/y", 5)]),
        _record("b", [_unscored(), _counted("m/y", 7)]),
    )
    reporter.render_comparison(result)  # no TypeError on the None Δ
    out = capsys.readouterr().out
    assert "no score in either run" in out
    assert "Verdict: Run B improves quality on all 1 shared combo(s)." in out
    assert result["verdict"].endswith(
        " 1 shared combo(s) left out: nothing could be scored in either run."
    )


def test_detailed_diff_handles_an_unscored_combo():
    passed = {"id": "c1", "match_score": 1.0, "match_result": True}
    failed = {"id": "c1", "match_score": None, "match_result": False}
    a = _record("a", [{**_counted("m/x", 1, 1), "test_cases": [passed]}])
    b = _record("b", [{**_unscored(total=1), "test_cases": [failed]}])
    assert compare.detailed_diff(a, b)["summary"]["new_error"] == 1


def _run_of(run_id, passed, total, samples=1, case_ids=None):
    """A run of one combo: the first ``passed`` results of ``total``."""
    ids = case_ids or [f"c{i:02}" for i in range(total // samples)]
    cases = [{**_case(i, None, None), "sample": s} for i in ids for s in range(samples)]
    for n, case in enumerate(cases):
        case.update(match_result=n < passed, match_score=float(n < passed))
    combo = _combo_tc("m", "v1", cases, score=100 * passed / total)
    combo.update(success=passed, scored=total, total=total, errors=0)
    return _record(run_id, [combo])


@pytest.mark.parametrize(
    "before, after, tolerance, fails",
    [(30, 29, 2, False), (30, 28, 2, True), (30, 29, 1.9, True), (15, 14, 2, False)],
)
def test_a_drop_of_exactly_the_tolerance_passes(before, after, tolerance, fails):
    result = compare.diff(_run_of("a", before, 50), _run_of("b", after, 50))
    assert bool(compare.regressions(result, tolerance)) is fails


def test_no_float_rounding_turns_an_allowed_drop_into_a_regression():
    for total in (7, 30, 50, 110):
        for tolerance in (1, 2, 5, 10):
            for a in range(total + 1):
                for b in range(a + 1):
                    result = {
                        "rows": [
                            {
                                "present_in": "both",
                                "same_cases": True,
                                "gate_delta": 100 * b / total - 100 * a / total,
                            }
                        ]
                    }
                    beyond = 100 * (a - b) > tolerance * total  # exact integers
                    assert bool(compare.regressions(result, tolerance)) is beyond


def test_a_change_of_repeats_is_named():
    result = compare.diff(_run_of("a", 8, 10), _run_of("b", 27, 30, samples=3))
    [row] = result["rows"]
    assert row["same_cases"] is False and row["repeats_change"] == "1 → 3"
    assert "a different number of times (`repeats`)" in result["verdict"]
    assert "slice" not in result["verdict"]
    note, _ = reporter._comparison_note_and_style(row)
    assert note == "different repeats (1 → 3)"
    assert compare.compared(result) == 0


def test_other_cases_with_other_repeats_stay_other_cases():
    b = _run_of("b", 2, 4, samples=2, case_ids=["x", "y"])
    result = compare.diff(_run_of("a", 1, 2), b)
    [row] = result["rows"]
    assert row["same_cases"] is False and row["repeats_change"] is None
    assert "slice" in result["verdict"]


def test_added_and_removed_cases_are_no_silent_no_change():
    a = _run_of("a", 2, 2, case_ids=["x", "y"])
    b = _run_of("b", 3, 3, case_ids=["x", "z", "w"])
    summary = compare.detailed_diff(a, b)["summary"]
    assert summary["one_run"] == 3
    assert summary["verdict"] == (
        "No result changed on the test cases both runs share."
        " 3 result(s) in only one run."
    )
    other = _run_of("b", 2, 2, case_ids=["z", "w"])
    assert compare.detailed_diff(a, other)["summary"]["verdict"] == (
        "The two runs share no test case. 4 result(s) in only one run."
    )
    same = compare.detailed_diff(a, a)["summary"]["verdict"]
    assert same == "No test-case changes across shared combos."
