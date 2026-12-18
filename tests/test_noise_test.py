"""The paired noise test: sign flips over per-case differences (McNemar's
exact test with one run per case), its Monte Carlo branch, the unpaired
fallback, and how summarize / compare / the reporter use it."""

import itertools
import json
import random
import time
from fractions import Fraction

import pytest

from evalblink import analysis, compare, reporter


def _combo(model, passes, prompt="v1", samples=None):
    """A combo whose case ``i`` passes when ``passes[i]`` (``None``: a
    pipeline error). ``samples`` repeats each case: a list per case."""
    cases = []
    runs = samples or [[p] for p in passes]
    for i, verdicts in enumerate(runs):
        for s, passed in enumerate(verdicts):
            case = {
                "id": f"c{i}",
                "match_score": None if passed is None else float(passed),
                "match_result": bool(passed),
            }
            if samples:
                case["sample"] = s
            cases.append(case)
    scored = [tc for tc in cases if tc["match_score"] is not None]
    success = sum(tc["match_result"] for tc in scored)
    return {
        "model": model,
        "prompt_id": prompt,
        "score": success / len(scored) * 100 if scored else None,
        "success": success,
        "scored": len(scored),
        "total": len(cases),
        "errors": len(cases) - len(scored),
        "total_cost": 0.0,
        "test_cases": cases,
    }


def _discordant(n, a_only, b_only, both):
    """Two combos over ``n`` cases: ``both`` pass on both sides, ``a_only``
    pass only in A, ``b_only`` only in B, the rest fail on both."""
    a = [True] * both + [True] * a_only + [False] * b_only
    b = [True] * both + [False] * a_only + [True] * b_only
    a += [False] * (n - len(a))
    b += [False] * (n - len(b))
    return _combo("m/a", a), _combo("m/b", b)


@pytest.mark.parametrize(
    "n, a_only, b_only, both, scores, p, real",
    [
        (100, 7, 0, 88, (95.0, 88.0), 0.016, True),
        (100, 10, 3, 85, (95.0, 88.0), 0.092, False),
        (50, 6, 0, 42, (96.0, 84.0), 0.031, True),
    ],
)
def test_paired_test_reproduces_mcnemar(n, a_only, b_only, both, scores, p, real):
    a, b = _discordant(n, a_only, b_only, both)
    assert (a["score"], b["score"]) == scores
    test = analysis.noise_test(a, b)
    assert test["paired"] is True and test["pairs"] == n
    assert round(test["p_value"], 3) == p
    assert test["within_noise"] is (not real)
    assert analysis.within_noise(a, b) is (not real)
    # Two-sided: the order of the two combos doesn't matter.
    assert analysis.noise_test(b, a)["p_value"] == test["p_value"]


def test_same_score_on_other_cases_is_within_noise():
    a, b = _discordant(20, 5, 5, 5)
    assert a["score"] == b["score"]
    assert analysis.noise_test(a, b)["p_value"] == 1.0
    assert analysis.sign_flip_p([]) == 1.0
    assert analysis.sign_flip_p([0, 0]) == 1.0


def _brute_force(diffs):
    nonzero = [Fraction(d) for d in diffs if d]
    observed = abs(sum(nonzero))
    flips = list(itertools.product((1, -1), repeat=len(nonzero)))
    hits = sum(abs(sum(s * d for s, d in zip(f, nonzero))) >= observed for f in flips)
    return hits / len(flips)


def test_exact_p_matches_every_subset_enumerated():
    rng = random.Random(7)
    for _ in range(40):
        diffs = [
            Fraction(rng.randint(-3, 3), rng.choice((1, 2, 3, 4)))
            for _ in range(rng.randint(1, 12))
        ]
        assert analysis.sign_flip_p(diffs) == pytest.approx(_brute_force(diffs))


def test_repeats_pair_by_test_case_with_fractional_differences():
    # 2 repeats per case: c0 2/2 vs 0/2 (d = 1), c1 1/2 vs 0/2 (d = 1/2),
    # c2 2/2 vs 2/2 (d = 0). Sign flips of (1, 1/2): sums ±1.5, ±0.5.
    a = _combo("m/a", None, samples=[[True, True], [True, False], [True, True]])
    b = _combo("m/b", None, samples=[[False, False], [False, False], [True, True]])
    assert analysis.case_rates(a) == {"c0": 1, "c1": Fraction(1, 2), "c2": 1}
    test = analysis.noise_test(a, b)
    assert test["pairs"] == 3  # by id, not by (id, repeat)
    assert test["p_value"] == 0.5


def test_uneven_repeats_use_each_case_s_scored_repeats():
    # c0: 1 of 3 scored repeats passed in A (one was an error: 1/2), none in B.
    a = _combo("m/a", None, samples=[[True, False, None], [True, True, True]])
    b = _combo("m/b", None, samples=[[False, False, False], [True, False, True]])
    assert analysis.case_rates(a)["c0"] == Fraction(1, 2)
    # d = 1/2 and 1/3: scaled by 6 to 3 and 2; sums ±5, ±1.
    assert analysis.noise_test(a, b)["p_value"] == 0.5
    assert analysis.sign_flip_p([Fraction(1, 2), Fraction(1, 3)]) == 0.5


def test_more_than_20_differing_cases_use_reproducible_monte_carlo(monkeypatch):
    a, b = _discordant(100, 20, 10, 60)  # 30 differing cases
    first = analysis.noise_test(a, b)["p_value"]
    # Exact McNemar: 2 · P(X ≤ 10), X ~ Binomial(30, 1/2) = 0.0987…
    exact = 2 * sum(analysis.math.comb(30, k) for k in range(11)) / 2**30
    assert first == pytest.approx(exact, abs=0.01)
    assert analysis.noise_test(a, b)["p_value"] == first  # fixed seed
    # The order of the cases (set order, which varies) changes nothing.
    shuffled = {**a, "test_cases": list(reversed(a["test_cases"]))}
    assert analysis.noise_test(shuffled, b)["p_value"] == first
    diffs = [Fraction(1, 2)] * 15 + [Fraction(-1)] * 6 + [1] * 5
    random.Random(3).shuffle(diffs)
    assert analysis.sign_flip_p(diffs) == analysis.sign_flip_p(sorted(diffs))

    def no_exact(*args):
        raise AssertionError("exact branch above EXACT_MAX")

    monkeypatch.setattr(analysis, "_exact_p", no_exact)
    assert analysis.noise_test(a, b)["p_value"] == first
    # 20 differing cases: still exact.
    with pytest.raises(AssertionError):
        analysis.sign_flip_p([1] * 20)
    assert analysis.sign_flip_p([1] * 21) < 0.001


def test_too_few_paired_cases_fall_back_to_the_unpaired_test(monkeypatch, tmp_path):
    # A scored 10 cases, B only 7 of them (3 pipeline errors): 70 % pair.
    a = _combo("m/a", [True] * 9 + [False])
    b = _combo("m/b", [True] * 5 + [False, True] + [None] * 3)
    test = analysis.noise_test(a, b)
    assert test == {
        "within_noise": analysis.unpaired_within_noise(a, b),
        "p_value": None,
        "paired": False,
        "pairs": 7,
    }
    # 8 of 10 pair: paired.
    c = _combo("m/c", [True] * 5 + [False, True, True] + [None] * 2)
    assert analysis.noise_test(a, c)["paired"] is True

    summary = analysis.summarize([a, b], None)
    [entry] = summary["within_noise"]
    assert (entry["model"], entry["paired"], entry["p_value"]) == ("m/b", False, None)
    text = reporter._noise_text(summary)
    assert text.endswith(
        "Unpaired test for 1 of them: fewer than 80% of the cases are scored in both."
    )


def test_summary_entries_carry_the_p_value():
    a, b = _discordant(100, 10, 3, 85)
    summary = analysis.summarize([a, b], None)
    [entry] = summary["within_noise"]
    assert entry["paired"] is True and round(entry["p_value"], 3) == 0.092
    assert "Unpaired" not in reporter._noise_text(summary)
    real_a, real_b = _discordant(100, 7, 0, 88)
    assert analysis.summarize([real_a, real_b], None)["within_noise"] == []
    # A record from before the paired test: entries without `paired`.
    old = {
        **summary,
        "within_noise": [{"model": "m/b", "prompt_id": "v1", "score": 88}],
    }
    assert "Unpaired" not in reporter._noise_text(old)


def _record(run_id, combo):
    return {"schema_version": 4, "run_id": run_id, "results": [combo]}


def test_compare_pairs_the_same_combo_across_runs(capsys):
    a, b = _discordant(100, 7, 0, 88)  # run A 95 %, run B 88 %
    b = {**b, "model": "m/a"}
    result = compare.diff(_record("a", a), _record("b", b))
    [row] = result["rows"]
    assert row["noise"] is False and row["paired"] is True
    assert round(row["p_value"], 3) == 0.016
    assert result["verdict"] == "Run B regresses quality on all 1 shared combo(s)."
    reporter.render_comparison(result)
    out = capsys.readouterr().out
    assert "p = 0.016" in out and "Unpaired" not in out

    a, b = _discordant(100, 10, 3, 85)
    b = {**b, "model": "m/a"}
    result = compare.diff(_record("a", a), _record("b", b))
    [row] = result["rows"]
    assert row["noise"] is True and round(row["p_value"], 3) == 0.092
    assert result["verdict"].endswith("None of these drops is beyond noise (95%).")
    assert reporter._comparison_note_and_style(row) == (
        "within noise (p = 0.092)",
        None,
    )


def test_compare_says_when_its_test_is_unpaired(capsys):
    a = _combo("m/a", [True] * 9 + [False])
    b = _combo("m/a", [True] * 5 + [False, True] + [None] * 3)
    result = compare.diff(_record("a", a), _record("b", b))
    [row] = result["rows"]
    assert row["paired"] is False and row["p_value"] is None
    reporter.render_comparison(result)
    out = capsys.readouterr().out
    assert "Unpaired test for 1 combo(s): fewer than 80% of their cases" in out
    # Its error count changed, so its Notes say that; like-for-like, they'd
    # name the test.
    assert reporter._comparison_note_and_style({**row, "errors_b": 0}) == (
        "within noise (unpaired test)",
        None,
    )


def test_an_unchanged_combo_runs_no_test():
    a, _ = _discordant(10, 0, 0, 8)
    [row] = compare.diff(_record("a", a), _record("b", a))["rows"]
    assert (row["noise"], row["p_value"], row["paired"]) == (False, None, None)
    assert reporter._comparison_note_and_style(row) == ("", None)


def test_old_records_compare_with_the_paired_test(tmp_path):
    # A v1 record: ids, match_score and match_result, nothing newer.
    def v1(run_id, passes):
        combo = _combo("m/x", passes)
        for key in ("scored", "errors"):
            combo.pop(key)
        combo.update(total_prompt_tokens=0, total_completion_tokens=0)
        for case in combo["test_cases"]:
            case["total_cost"] = 0.0
        return {
            "benchmark": "b",
            "timestamp": "2025-01-01_000000",
            "run_id": run_id,
            "results": [combo],
        }

    paths = []
    for run_id, passes in (("a", [True] * 10), ("b", [True] * 3 + [False] * 7)):
        path = tmp_path / f"{run_id}.json"
        path.write_text(json.dumps(v1(run_id, passes)))
        paths.append(str(path))
    result = compare.diff(*(compare.load_record(p) for p in paths))
    [row] = result["rows"]
    assert row["paired"] is True and row["p_value"] == pytest.approx(2 / 2**7)


def test_noise_test_stays_fast_on_100_combos_of_100_cases():
    rng = random.Random(11)

    def run():
        return [
            _combo(f"m/{i}", [rng.random() < 0.5 + i * 0.004 for _ in range(100)])
            for i in range(100)
        ]

    results_a, results_b = run(), run()
    start = time.perf_counter()
    analysis.summarize(results_a, None)
    compare.diff(
        {"run_id": "a", "results": results_a}, {"run_id": "b", "results": results_b}
    )
    # About 0.4 s here; the bound only catches an exponential slip.
    assert time.perf_counter() - start < 2.0
