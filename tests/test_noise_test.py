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


def test_uneven_repeats_pair_only_cases_scored_as_many_times():
    # c0: 3 scored repeats in A (one error), 4 in B: unpaired. The other
    # cases pair on their difference in passes, which adds up to the pooled
    # score's (A 25/27, B 22/28).
    samples_a = [[True, True, None, True]] + [[True] * 4] * 6
    samples_b = [[True] * 4] + [[True, True, True, False]] * 6
    a = _combo("m/a", None, samples=samples_a)
    b = _combo("m/b", None, samples=samples_b)
    assert analysis.case_tallies(a)["c0"] == (3, 3)
    test = analysis.noise_test(a, b)
    assert test["paired"] is True and test["pairs"] == 6
    # Six differences of +1: 2 of 64 sign flips reach |6|.
    assert test["p_value"] == 2 / 64
    # Fractions still work in sign_flip_p itself (scaled to integers).
    assert analysis.sign_flip_p([Fraction(1, 2), Fraction(1, 3)]) == 0.5


def test_paired_evidence_against_the_score_gap_is_never_beyond_noise():
    # Pooled over repeats, A scores 80 % (c0-c9 4/4, c10-c19 0/1) and B 60 %
    # (c0-c9 1/1, c10-c19 2/4), with 30 pipeline errors each; per case, B is
    # as good as A or better. The paired test must not call A's lead real.
    a = _combo(
        "m/a", None, samples=[[True] * 4] * 10 + [[False, None, None, None]] * 10
    )
    b = _combo(
        "m/a",
        None,
        samples=[[True, None, None, None]] * 10 + [[True, True, False, False]] * 10,
    )
    assert (a["score"], b["score"], a["errors"], b["errors"]) == (80, 60, 30, 30)
    test = analysis.noise_test(a, b)
    assert test["paired"] is False and test["within_noise"] is True
    result = compare.diff(_record("a", a), _record("b", b))
    [row] = result["rows"]
    assert row["noise"] is True and row["paired"] is False
    assert "None of these drops is beyond noise" in result["verdict"]
    # Even counts per case, but the unpaired cases decide the scores' order:
    # the 20 pairs lean to D (9 vs 10 passes), the scores to C (13/24 vs
    # 10/20), C's 4 extra passes being errors in D.
    c = _combo("m/c", [True] * 9 + [False] * 11 + [True] * 4)
    d = _combo("m/d", [True] * 10 + [False] * 10 + [None] * 4)
    assert c["score"] > d["score"]
    test = analysis.noise_test(c, d)
    assert (test["paired"], test["pairs"]) == (False, 20)


def test_one_run_per_case_is_mcnemar_s_exact_test_beyond_20_cases(monkeypatch):
    # 51 differing cases, 33 / 18: McNemar's exact p is 0.0489 (real); the
    # Monte Carlo estimate read 0.051 (within noise).
    a, b = _discordant(60, 33, 18, 0)
    exact = 2 * sum(analysis.math.comb(51, k) for k in range(19)) / 2**51
    assert exact < analysis.NOISE_ALPHA
    test = analysis.noise_test(a, b)
    assert test["p_value"] == pytest.approx(exact, rel=1e-12)
    assert test["within_noise"] is False
    b = {**b, "model": "m/a"}
    result = compare.diff(_record("a", a), _record("b", b))
    assert result["rows"][0]["noise"] is False
    assert "beyond noise" not in result["verdict"]
    # Large too: 1000 cases, exact and quick.
    big_a, big_b = _discordant(1000, 300, 250, 100)
    start = time.perf_counter()
    p = analysis.noise_test(big_a, big_b)["p_value"]
    assert time.perf_counter() - start < 0.5
    tail = sum(analysis.math.comb(550, k) for k in range(251))
    assert p == pytest.approx(2 * tail / 2**550, rel=1e-12)

    def no_monte_carlo(*args):
        raise AssertionError("Monte Carlo on all-equal differences")

    monkeypatch.setattr(analysis, "_monte_carlo_p", no_monte_carlo)
    start = time.perf_counter()
    analysis.sign_flip_p([1] * 1800 + [-1] * 1600)
    analysis.sign_flip_p([1, 2, 3, 4, 5] * 40 + [-2] * 30)  # repeats: 1-5
    assert time.perf_counter() - start < 2.0  # about 0.2 s
    # Far more: the counts of sign flips grow too large, so Monte Carlo.
    monkeypatch.undo()
    start = time.perf_counter()
    assert analysis.sign_flip_p([1] * 10_000 + [-1] * 9_000) < 0.001
    assert time.perf_counter() - start < 2.0


def test_many_distinct_differences_use_reproducible_monte_carlo(monkeypatch):
    rng = random.Random(21)
    diffs = [
        Fraction(rng.randint(1, 97), rng.randint(97, 101)) * rng.choice((1, 1, -1))
        for _ in range(60)
    ]
    first = analysis.sign_flip_p(diffs)
    assert analysis.sign_flip_p(diffs) == first  # fixed seed
    # The order of the differences (set order, which varies) changes nothing.
    assert analysis.sign_flip_p(sorted(diffs)) == first
    shuffled = list(diffs)
    random.Random(3).shuffle(shuffled)
    assert analysis.sign_flip_p(shuffled) == first

    def no_exact(*args):
        raise AssertionError("exact branch on a large uneven table")

    monkeypatch.setattr(analysis, "_exact_p", no_exact)
    assert analysis.sign_flip_p(diffs) == first
    # 20 differing cases: always exact.
    with pytest.raises(AssertionError):
        analysis.sign_flip_p(diffs[:20])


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
        "Unpaired test for 1 of them: fewer than 80% of the cases are scored in"
        " both, as many times, or those cases lean the other way from the scores."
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
    # 3 pipeline errors on each side, on other cases: 4 of 7 cases pair.
    a = _combo("m/a", [True] * 7 + [None] * 3)
    b = _combo("m/a", [None] * 3 + [True, False, False, False] + [True] * 3)
    result = compare.diff(_record("a", a), _record("b", b))
    [row] = result["rows"]
    assert row["paired"] is False and row["p_value"] is None
    assert reporter._comparison_note_and_style(row) == (
        "within noise (unpaired test)",
        None,
    )
    reporter.render_comparison(result)
    out = capsys.readouterr().out
    assert "Unpaired test for 1 combo(s): fewer than 80% of the cases" in out


def test_compare_tests_only_the_combos_its_verdict_counts(capsys):
    # The error count changed (0 → 3): left out of the verdict, so no test,
    # and no "Unpaired test" line pointing at a row whose Notes don't say so.
    a = _combo("m/a", [True] * 9 + [False])
    b = _combo("m/a", [True] * 5 + [False, True] + [None] * 3)
    result = compare.diff(_record("a", a), _record("b", b))
    [row] = result["rows"]
    assert (row["noise"], row["p_value"], row["paired"]) == (False, None, None)
    assert "left out" in result["verdict"]
    assert reporter._comparison_note_and_style(row) == (
        "pipeline errors 0 → 3",
        "yellow",
    )
    reporter.render_comparison(result)
    assert "Unpaired" not in capsys.readouterr().out
    # Other test cases: not tested either.
    other = {
        **b,
        "test_cases": [{**tc, "id": f"x{tc['id']}"} for tc in a["test_cases"]],
    }
    other.update(score=b["score"], errors=0)
    [row] = compare.diff(_record("a", a), _record("b", other))["rows"]
    assert row["same_cases"] is False
    assert (row["noise"], row["p_value"], row["paired"]) == (False, None, None)


@pytest.mark.parametrize(
    "n, a_only, b_only, p, note, noise",
    [
        # p = 0.0498: real, so never printed as "0.050".
        (80, 42, 25, 0.0498, "p = 0.0498", False),
        # p = 0.0501: within noise.
        (32, 10, 22, 0.0501, "within noise (p = 0.0501)", True),
    ],
)
def test_compare_never_rounds_a_p_value_across_005(n, a_only, b_only, p, note, noise):
    a, b = _discordant(n, a_only, b_only, 0)
    b = {**b, "model": "m/a"}
    [row] = compare.diff(_record("a", a), _record("b", b))["rows"]
    assert round(row["p_value"], 4) == p and row["noise"] is noise
    assert reporter._comparison_note_and_style(row)[0] == note
    assert reporter._fmt_p(0.04996) == "p = 0.0499"
    assert reporter._fmt_p(0.05) == "p = 0.0500"
    assert reporter._fmt_p(0.0449) == "p = 0.045"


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


def _uneven_run(rng, combos, cases, repeats, errors):
    """``combos`` combos of ``cases`` cases × ``repeats``, each repeat a
    pipeline error with probability ``errors``: uneven scored counts."""
    return [
        _combo(
            f"m/{i}",
            None,
            samples=[
                [
                    None if rng.random() < errors else rng.random() < 0.5 + i * 0.004
                    for _ in range(repeats)
                ]
                for _ in range(cases)
            ],
        )
        for i in range(combos)
    ]


@pytest.mark.parametrize("cases, repeats", [(20, 20), (100, 5)])
def test_noise_test_stays_fast_with_repeats_and_pipeline_errors(cases, repeats):
    # Errors leave each case its own number of scored repeats, so the
    # differences are fractions over many denominators: neither branch may
    # grow with how many distinct values they take.
    rng = random.Random(13)
    results_a = _uneven_run(rng, 100, cases, repeats, 0.1)
    results_b = _uneven_run(rng, 100, cases, repeats, 0.1)
    start = time.perf_counter()
    analysis.summarize(results_a, None)
    compare.diff(
        {"run_id": "a", "results": results_a}, {"run_id": "b", "results": results_b}
    )
    # About 0.2 s (20 × 20) and 1 s (100 × 5) here.
    assert time.perf_counter() - start < 5.0


def test_exact_branch_stays_fast_on_20_uneven_fractions():
    rng = random.Random(5)
    diffs = [
        Fraction(rng.randint(1, 90), rng.randint(90, 100)) * rng.choice((1, -1))
        for _ in range(20)
    ]
    start = time.perf_counter()
    p = analysis.sign_flip_p(diffs)
    assert time.perf_counter() - start < 0.2  # about 1 ms
    assert 0 < p <= 1
    # Meet in the middle agrees with every subset enumerated, on uneven values.
    assert analysis.sign_flip_p(diffs[:14]) == pytest.approx(_brute_force(diffs[:14]))


def test_monte_carlo_agrees_with_the_exact_p_on_uneven_fractions():
    rng = random.Random(9)
    diffs = [
        Fraction(rng.randint(1, 9), rng.randint(7, 10)) * rng.choice((1, -1, 1))
        for _ in range(24)
    ]
    scale = analysis.math.lcm(*(d.denominator for d in diffs))
    values = sorted(abs(int(d * scale)) for d in diffs)
    target = abs(int(sum(diffs) * scale))
    exact = analysis._exact_p(values, target)
    assert analysis.sign_flip_p(diffs) == pytest.approx(exact, abs=0.015)
    # A value shared by more than _BIT_COUNT_MIN cases: drawn as a bit count.
    many = [1] * 40 + [Fraction(1, 2)] * 3 + [-1] * 20
    exact = analysis._exact_p(sorted(abs(int(d * 2)) for d in many), 2 * 20 + 3)
    assert analysis.sign_flip_p(many) == pytest.approx(exact, abs=0.015)
