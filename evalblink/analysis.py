"""Derives insights from a finished run's raw results.

Pure functions over the ``results`` list that ``runner.run`` returns — no I/O, no
network. This module owns the *decisions* the reporter is forbidden to make:
which combo wins on quality, which wins on value, and how each combo's quality
breaks down per tag. The reporter only formats what ``summarize`` returns.

A "combo" is one ``model × prompt`` entry of ``results``; each carries a ``score``
(pass-rate % over its scored cases, ``None`` when none was scored) and a
``test_cases`` list whose entries hold ``tags``, ``match_result`` and ``latency_s``.

It also owns the statistics: the 95 % interval on a score (:func:`score_interval`),
whether two scores differ beyond noise (:func:`noise_test`: a paired
sign-flip test over the cases both scored, :func:`within_noise`), latency
percentiles (:func:`latency_stats`), cases whose repeats disagree
(:func:`flaky_cases`); ``summarize`` adds the best combo's per-label scores
for a labeling task (``labels.metrics``).
"""

from __future__ import annotations

import bisect
import math
import operator
import random
from fractions import Fraction

from . import labels as label_scores
from .openrouter import is_number

# Any tag whose pass-rate falls below this gets flagged (docs/reference.md: "below
# 70%"), from ``labels.FEW_CASES`` test cases on: fewer give a lead, not a measure.
WARN_THRESHOLD = 70.0

# Floor on cost so best-value ranking never divides by zero (free models cost $0).
_COST_FLOOR = 1e-4


# z for a two-sided 95 % interval.
_Z = 1.959963984540054


def case_key(tc) -> tuple:
    """A case result's identity: its test-case id, plus its repeat index when
    the run used ``repeats`` (records without ``sample`` are single runs)."""
    return (str(tc.get("id")), tc.get("sample") or 0)


def case_label(tc) -> str:
    """``conv_001``, or ``conv_001 #2`` for the second repeat."""
    sample = tc.get("sample")
    return str(tc.get("id")) if sample is None else f"{tc.get('id')} #{sample + 1}"


def wilson(passed: float, n: float) -> tuple[float, float] | None:
    """95 % Wilson score interval (as fractions) for ``passed`` out of ``n``.

    Unlike ``p ± 1.96·SE`` it stays inside 0–1 and is honest at 0 % and 100 %
    with few cases. ``None`` when ``n`` is 0.
    """
    if n <= 0:
        return None
    p = passed / n
    z2 = _Z * _Z
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = _Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def _scored_cases(combo) -> int:
    """Distinct test cases with at least one scored repeat — the sample size.

    Repeats steady each case's verdict, but they are not new cases: the
    interval stays as wide as the number of test cases allows.
    """
    return len(
        {
            str(tc.get("id"))
            for tc in combo.get("test_cases") or []
            if tc.get("match_score") is not None
        }
    )


def _rate_and_n(combo) -> tuple[float, int] | None:
    """``(pass rate as a fraction, number of scored test cases)``."""
    scored = combo.get("scored", combo.get("total"))
    if not scored:
        return None
    n = _scored_cases(combo) if combo.get("test_cases") else scored
    return combo.get("success", 0) / scored, n or scored


def score_interval(combo) -> tuple[float, float] | None:
    """The combo's 95 % interval on its score, in percent, or ``None``."""
    rate = _rate_and_n(combo)
    if rate is None:
        return None
    p, n = rate
    low, high = wilson(p * n, n)
    return low * 100, high * 100


def unpaired_within_noise(a, b) -> bool:
    """Whether combos ``a`` and ``b``'s scores could differ by chance alone,
    treating them as two independent samples.

    Newcombe's hybrid-score interval (method 10) for the difference of two
    proportions, built from each side's Wilson interval: when it contains 0 the
    gap is within noise at 95 %. Conservative when the two share test cases;
    :func:`noise_test` falls back to it only when too few cases pair, and the
    planning table of guide 1 uses it (before any case is run). A combo with
    nothing scored is never "within noise" (there is nothing to compare).
    """
    ra, rb = _rate_and_n(a), _rate_and_n(b)
    if ra is None or rb is None:
        return False
    (pa, na), (pb, nb) = ra, rb
    la, ua = wilson(pa * na, na)
    lb, ub = wilson(pb * nb, nb)
    d = pa - pb
    low = d - math.sqrt((pa - la) ** 2 + (ub - pb) ** 2)
    high = d + math.sqrt((ua - pa) ** 2 + (pb - lb) ** 2)
    return low <= 0 <= high


# A difference is "real" below this two-sided p-value (95 %).
NOISE_ALPHA = 0.05
# The paired test needs this share of the cases scored on both sides (of the
# larger side's scored test cases); below it, the unpaired test.
MIN_PAIRED = 0.8
# Up to this many differing cases the p-value is always exact; above, it is
# exact while its sum tables stay small (``EXACT_WORK`` steps: with one run
# per case up to about 3,500 differing cases, or few distinct differences),
# else Monte Carlo.
EXACT_MAX = 20
EXACT_WORK = 200_000
MC_FLIPS = 10_000
# A fixed seed: the same records always give the same p-value.
_MC_SEED = 20_240_501


def case_tallies(combo) -> dict[str, tuple[int, int]]:
    """Per test-case id, ``(passed, scored)`` over its scored repeats
    (``match_result`` of the cases whose ``match_score`` isn't ``None``, as the
    score counts them). Ids with no scored repeat are left out."""
    tally: dict[str, tuple[int, int]] = {}
    for tc in combo.get("test_cases") or []:
        if not isinstance(tc, dict) or tc.get("match_score") is None:
            continue
        cid = str(tc.get("id"))
        passed, runs = tally.get(cid, (0, 0))
        tally[cid] = (passed + bool(tc.get("match_result")), runs + 1)
    return tally


def case_rates(combo) -> dict[str, Fraction]:
    """Per test-case id, the pass rate over its scored repeats
    (:func:`case_tallies`)."""
    return {cid: Fraction(p, n) for cid, (p, n) in case_tallies(combo).items()}


def _grouped(values: list[int]) -> list[tuple[int, int]]:
    """``(value, count)`` of each distinct value, by value."""
    counts: dict[int, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return sorted(counts.items())


def _sums(values: list[int]) -> dict[int, int]:
    """Every signed sum of ``values`` → the number of sign flips giving it.

    Equal values are taken together (``j`` of ``count`` flipped up adds
    ``value * (2j - count)`` in ``C(count, j)`` ways): a dynamic programme
    over the sums instead of one entry per subset.
    """
    dist = {0: 1}
    for value, count in _grouped(values):
        steps = [
            (value * (2 * j - count), math.comb(count, j)) for j in range(count + 1)
        ]
        merged: dict[int, int] = {}
        for total, ways in dist.items():
            for step, weight in steps:
                key = total + step
                merged[key] = merged.get(key, 0) + ways * weight
        dist = merged
    return dist


def _exact_p(values: list[int], target: int) -> float:
    """``P(|S| >= target)`` over all ``2**n`` sign flips of ``values``
    (positive integers), exactly.

    Meet in the middle: the sums of each half (at most ``2**10`` each for
    ``EXACT_MAX`` values, however large or uneven; far fewer when values are
    equal, :func:`_sums`) are counted apart, and for
    each sum of the first half the second half's sums that reach ``target``
    are found by bisection, so the work stays small even when repeats with
    pipeline errors make every value different.
    """
    half = len(values) // 2
    left, right = _sums(values[:half]), _sums(values[half:])
    keys = sorted(right)
    # below[i]: the ways of the first i sums of the second half.
    below = [0]
    for key in keys:
        below.append(below[-1] + right[key])
    hits = 0
    for total, ways in left.items():
        high = below[-1] - below[bisect.bisect_left(keys, target - total)]
        low = below[bisect.bisect_right(keys, -target - total)]
        hits += ways * (high + low)
    return hits / 2 ** len(values)


def _dp_work(values: list[int]) -> int:
    """An upper bound on the steps :func:`_sums` takes over ``values``
    (sorted): each group of equal values multiplies the table by its
    ``count + 1`` steps, and the table never holds more than ``sum + 1``
    sums (they all share the sum's parity)."""
    work, size, total = 0, 1, 0
    for value, count in _grouped(values):
        work += size * (count + 1)
        total += value * count
        size = min(size * (count + 1), total + 1)
    return work


def _exact_is_cheap(values: list[int]) -> bool:
    """Whether :func:`_exact_p` stays within ``EXACT_WORK`` steps on
    ``values`` (sorted): always up to ``EXACT_MAX`` of them, and above with
    one run per case (every value 1: up to about 3,500 differing cases) or
    few distinct values. Each step weighs more as the counts of sign flips
    grow (integers of about ``len(values)`` bits)."""
    if len(values) <= EXACT_MAX:
        return True
    half = len(values) // 2
    work = _dp_work(values[:half]) + _dp_work(values[half:])
    return work * (1 + len(values) // 64) <= EXACT_WORK


# The Monte Carlo branch draws values a byte (8 values) at a time, but a value
# shared by more than this many cases as a count of set bits: one pass over
# the flips for all of them, where bytes take one pass per 8, each about 4
# times cheaper.
_BIT_COUNT_MIN = 32


def _monte_carlo_p(values: list[int], target: int) -> float:
    """``P(|S| >= target)`` estimated over ``MC_FLIPS`` random sign flips of
    ``values`` (positive integers, sorted).

    The flips are drawn for all ``MC_FLIPS`` trials at once, one pass per
    byte: eight values share a byte of random bits, whose 256 sign patterns'
    sums are tabled; a value shared by more than ``_BIT_COUNT_MIN`` cases adds
    ``value * (2k - count)`` with ``k`` the set bits of ``count`` random bits.
    The cost grows with the number of differing cases, not with how many
    distinct values they take.
    """
    rng = random.Random(_MC_SEED)
    totals = [0] * MC_FLIPS
    loose: list[int] = []
    for value, count in _grouped(values):
        if count <= _BIT_COUNT_MIN:
            loose += [value] * count
            continue
        bits = rng.getrandbits
        totals = [t + value * (2 * bits(count).bit_count() - count) for t in totals]
    for start in range(0, len(loose), 8):
        table = [0]
        for value in loose[start : start + 8]:
            table = [t - value for t in table] + [t + value for t in table]
        # 256 entries: a byte's unused high bits pick the same sum.
        table *= 256 // len(table)
        drawn = map(table.__getitem__, rng.randbytes(MC_FLIPS))
        totals = list(map(operator.add, totals, drawn))
    return sum(map(target.__le__, map(abs, totals))) / MC_FLIPS


def sign_flip_p(diffs) -> float:
    """Two-sided p-value of the paired sign-flip test on per-case differences.

    ``diffs`` are the per-case differences (``Fraction`` or ``int``) between two
    pass rates. Under "no difference", each one is as likely to have the other
    sign; the p-value is the share of sign flips whose sum is at least as far
    from 0 as the observed one. Cases that agree (0) don't count. With one run
    per case it is McNemar's exact test (up to about 3,500 differing cases).
    Exact while the sum tables stay small (:func:`_exact_is_cheap`), else
    ``MC_FLIPS`` random flips with a fixed seed.
    """
    nonzero = [Fraction(d) for d in diffs if d]
    observed = sum(nonzero, Fraction(0))
    if not nonzero or observed == 0:
        return 1.0
    # Scaled to integers, so sums compare exactly; sorted, so the Monte Carlo
    # draws don't depend on set or dict order.
    scale = math.lcm(*(d.denominator for d in nonzero))
    values = sorted(abs(int(d * scale)) for d in nonzero)
    target = abs(int(observed * scale))
    if _exact_is_cheap(values):
        return _exact_p(values, target)
    return _monte_carlo_p(values, target)


def noise_test(a, b) -> dict | None:
    """Whether combos ``a`` and ``b``'s scores differ beyond chance, and how
    that was tested.

    Both ran on the same test cases, so the test is paired: cases are matched
    by test-case id over the ones scored on both sides as many times (repeats
    with a pipeline error on one side only leave a case unpaired), and
    :func:`sign_flip_p` gives the two-sided p-value of their differences in
    passes, which add up to the pooled score's; the gap is real when
    ``p < NOISE_ALPHA``. Works for two combos of one run (``summarize``) and
    for one combo across two runs (``compare``). It falls back to
    :func:`unpaired_within_noise` (``paired`` is ``False``, ``p_value`` is
    ``None``) when fewer than ``MIN_PAIRED`` of the cases pair (of the larger
    side's scored cases), when the combos have no cases (a record without
    them), or when the paired cases point the other way from the scores (the
    unpaired cases decide the scores' order).

    Returns ``{within_noise, p_value, paired, pairs}``, or ``None`` when
    either side has nothing scored.
    """
    rate_a, rate_b = _rate_and_n(a), _rate_and_n(b)
    if rate_a is None or rate_b is None:
        return None
    tallies_a, tallies_b = case_tallies(a), case_tallies(b)
    shared = [
        cid
        for cid in tallies_a.keys() & tallies_b.keys()
        if tallies_a[cid][1] == tallies_b[cid][1]
    ]
    if shared and len(shared) >= MIN_PAIRED * max(len(tallies_a), len(tallies_b)):
        diffs = [tallies_a[cid][0] - tallies_b[cid][0] for cid in shared]
        observed, gap = sum(diffs), rate_a[0] - rate_b[0]
        # The pairs must lean the way the scores do: a p-value is attached to
        # the score gap, never to evidence against it.
        if observed == 0 or (gap != 0 and (observed > 0) == (gap > 0)):
            p = sign_flip_p(diffs)
            return {
                "within_noise": p >= NOISE_ALPHA,
                "p_value": p,
                "paired": True,
                "pairs": len(shared),
            }
    return {
        "within_noise": unpaired_within_noise(a, b),
        "p_value": None,
        "paired": False,
        "pairs": len(shared),
    }


def within_noise(a, b) -> bool:
    """Whether combos ``a`` and ``b``'s scores could differ by chance alone
    (:func:`noise_test`). A combo with nothing scored is never "within noise"
    (there is nothing to compare)."""
    test = noise_test(a, b)
    return bool(test and test["within_noise"])


def _percentile(values: list[float], q: float) -> float:
    """Linear-interpolated percentile (``q`` in 0–100) of sorted ``values``."""
    if len(values) == 1:
        return values[0]
    pos = (len(values) - 1) * q / 100
    lo = math.floor(pos)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def latency_stats(test_cases) -> dict:
    """``{latency_p50_s, latency_p95_s, latency_mean_s}`` over the candidate
    calls that returned a reply (``None`` each when none has a latency — an
    all-error combo, or a record from before latency was measured)."""
    values = sorted(
        float(tc["latency_s"])
        for tc in test_cases
        if isinstance(tc.get("latency_s"), (int, float))
        and not isinstance(tc.get("latency_s"), bool)
        and math.isfinite(tc["latency_s"])
    )
    if not values:
        return {"latency_p50_s": None, "latency_p95_s": None, "latency_mean_s": None}
    return {
        "latency_p50_s": round(_percentile(values, 50), 3),
        "latency_p95_s": round(_percentile(values, 95), 3),
        "latency_mean_s": round(sum(values) / len(values), 3),
    }


def latency_p50(combo) -> float | None:
    """The combo's median latency (s): stored, else computed from its cases."""
    value = combo.get("latency_p50_s")
    if value is None:
        value = latency_stats(combo.get("test_cases") or [])["latency_p50_s"]
    return value


def flaky_cases(combo) -> list[str]:
    """Test-case ids whose scored repeats disagree (some pass, some fail)."""
    verdicts: dict[str, set] = {}
    for tc in combo.get("test_cases") or []:
        if tc.get("match_score") is not None:
            verdicts.setdefault(str(tc.get("id")), set()).add(bool(tc["match_result"]))
    return sorted(cid for cid, v in verdicts.items() if len(v) > 1)


def tag_breakdown(combo) -> list[dict]:
    """Per-tag pass-rate for one combo.

    Returns ``[{"tag", "cases", "scored", "errors", "quality", "warn", "few"}, ...]``. A
    test case carrying several tags counts toward each of them. Quality is the
    pass-rate over **scored** cases only (mean of ``match_result`` as 0/1);
    pipeline failures (``match_score is None`` — a judge API/parse error) are
    excluded from the denominator and tallied under ``errors`` rather than counted
    as a real failure. A tag with no scored cases has ``quality=None`` and never
    warns. A quality below ``WARN_THRESHOLD`` warns from ``labels.FEW_CASES``
    scored test cases on (repeats count once); with fewer it is ``few`` instead:
    one failure is enough to get there. Untagged cases are omitted. Sorted
    warnings first, then the ``few``, then by tag name.
    """
    passed: dict[str, int] = {}
    scored: dict[str, int] = {}
    counts: dict[str, int] = {}
    ids: dict[str, set] = {}
    for tc in combo["test_cases"]:
        errored = tc.get("match_score") is None
        for tag in tc.get("tags") or []:
            counts[tag] = counts.get(tag, 0) + 1
            if errored:
                continue
            scored[tag] = scored.get(tag, 0) + 1
            ids.setdefault(tag, set()).add(str(tc.get("id")))
            if tc["match_result"]:
                passed[tag] = passed.get(tag, 0) + 1

    rows = []
    for tag, n in counts.items():
        n_scored = scored.get(tag, 0)
        quality = passed.get(tag, 0) / n_scored * 100 if n_scored else None
        low = quality is not None and quality < WARN_THRESHOLD
        few = low and len(ids[tag]) < label_scores.FEW_CASES
        rows.append(
            {
                "tag": tag,
                "cases": n,
                "scored": n_scored,
                "errors": n - n_scored,
                "quality": quality,
                "warn": low and not few,
                "few": few,
            }
        )
    rows.sort(key=lambda r: (not r["warn"], not r["few"], r["tag"]))
    return rows


def cache_use(results) -> dict | None:
    """How much of a run came from the response cache: ``{replies, cached,
    spent, spent_unknown}`` over every candidate and judge reply. ``spent`` is
    the cost of the calls the run really made (a combo's ``total_cost`` also
    counts what its cached replies cost when they were fetched), and
    ``spent_unknown`` says that some of those calls have no price. ``None`` for
    a record from before the cases said where their replies came from."""
    replies = cached = 0
    spent, unknown = 0.0, False
    for combo in results:
        for tc in combo.get("test_cases") or []:
            for flag, cost in (
                ("from_cache", "cost"),
                ("judge_from_cache", "judge_cost"),
            ):
                if not isinstance(tc.get(flag), bool):  # no reply, or an old record
                    continue
                replies += 1
                if tc[flag]:
                    cached += 1
                elif is_number(tc.get(cost)):
                    spent += tc[cost]
                else:  # a damaged record
                    unknown = True
            unknown = unknown or tc.get("spent_unknown") is True
    if not replies:
        return None
    return {
        "replies": replies,
        "cached": cached,
        "spent": spent,
        "spent_unknown": unknown,
    }


def combo_score(combo) -> float | None:
    """The combo's score (%), or ``None`` when none of its cases was scored.

    Every case a pipeline error leaves the pass rate undefined, not 0: such a
    combo is never ranked, compared or shown as a score. Records from before
    this rule stored ``0.0`` for it; their ``scored`` count gives them away.
    """
    score = combo.get("score")
    scored = combo.get("scored")
    if scored is None and combo.get("total") is not None:
        scored = combo["total"] - (combo.get("errors") or 0)
    if score is None or scored == 0:
        return None
    return score


def _ranked(results) -> list:
    """The combos with a score: the only ones a pick can name."""
    return [c for c in results if combo_score(c) is not None]


def cost_unknown(combo) -> bool:
    """Whether some of the combo's calls have no price: its ``total_cost``
    leaves them out, so it can't be ranked on cost."""
    return bool(combo.get("cost_unknown"))


def best_quality(results) -> dict | None:
    """Combo with the highest score; ties broken by lower total cost, the
    combos whose cost is unknown last, in config order (their known part says
    nothing of the rest). ``None`` when no combo has a score."""
    ranked = _ranked(results)
    if not ranked:
        return None
    return max(
        ranked,
        key=lambda c: (
            combo_score(c),
            not cost_unknown(c),
            0 if cost_unknown(c) else -c["total_cost"],
        ),
    )


def best_value(results) -> dict | None:
    """Combo with the best score-per-dollar (``None`` when none has both a score
    and a known cost).

    ``score / max(total_cost, _COST_FLOOR)`` — with free models (cost 0) the floor
    makes this fall back to the highest-scoring combo; ties are broken by lower
    actual cost. A documented heuristic; easy to retune later.
    """
    ranked = [c for c in _ranked(results) if not cost_unknown(c)]
    if not ranked:
        return None
    # Ties (several combos under the cost floor) go to the cheaper one, as in
    # best_quality: the floor must not make a pricier combo the "best value".
    return max(
        ranked,
        key=lambda c: (
            combo_score(c) / max(c["total_cost"], _COST_FLOOR),
            -c["total_cost"],
        ),
    )


def fail_safe_score(combo) -> float:
    """Pass rate (%) with unscored cases counted as failures."""
    total = combo.get("total")
    if total is None:  # a hand-built combo without counts: its score is all we have
        return combo_score(combo) or 0.0
    # × 100 first: 29 / 50 * 100 is 57.99…, below a threshold of 58.
    return 100 * combo.get("success", 0) / total if total else 0.0


def _gated(results, gate) -> list:
    """The combos the CI gate looks at: all, or those ``gate`` names."""
    gate = gate or {}
    return [
        c
        for c in results
        if gate.get("model") in (None, c["model"])
        and gate.get("prompt") in (None, c["prompt_id"])
    ]


def _brief(combo) -> dict:
    """A combo's identity, score and median latency, for the insights."""
    return {
        "model": combo["model"],
        "prompt_id": combo["prompt_id"],
        "score": combo_score(combo),
        "latency_p50_s": latency_p50(combo),
    }


def summarize(results, quality_threshold, gate=None) -> dict | None:
    """Single entry point: winners, the best combo's tag breakdown, and the gate.

    Only combos with a score (at least one scored case) can be picked: with
    none, ``best_quality`` / ``best_value`` are ``None`` and the breakdown is
    empty (``best_value`` also when no scored combo has a known cost). ``passed`` is the CI/CD verdict against ``quality_threshold``. It is
    fail-safe: ``gate_score`` is the best combo's pass rate with every unscored
    (pipeline-error) case counted as a failure, so a run where most calls failed
    can't pass on the few that were scored. ``gate`` (``{model?, prompt?}``)
    restricts the verdict to the combos it names; by default the best combo of
    the run decides, and gated combos without a score never pass. When
    ``quality_threshold`` is ``None`` no gate is configured, so ``passed`` is
    ``True`` — unless no case at all could be scored, which never passes
    (``run`` exits 1 then too). For ``run``'s FAIL line: ``gate_combos`` counts
    the combos the gate looks at, ``gate_scored`` says whether any has a score,
    and ``gate_blamed`` (``{model, prompt_id, errors}``, empty unless the gate
    failed) names those whose unscored cases decided the failure — only combos
    with some scored case: when no gated combo has a score, the failure is
    that (``gate_scored`` is ``False``), whatever the threshold. Returns
    ``None`` when ``results`` is empty.
    """
    if not results:
        return None
    ranked = _ranked(results)
    top = best_quality(results)
    breakdown = tag_breakdown(top) if top else []
    # Combos whose score is statistically indistinguishable from the best one.
    tests = {id(c): noise_test(top, c) for c in ranked if c is not top}
    tied = sorted(
        (c for c in ranked if (tests.get(id(c)) or {}).get("within_noise")),
        key=lambda c: -combo_score(c),
    )
    timed = [c for c in ranked if latency_p50(c) is not None]
    # Only a choice between combos is worth a line.
    fastest = (
        min(timed, key=lambda c: (latency_p50(c), -combo_score(c)))
        if len(timed) > 1
        else None
    )
    errors = sum(c.get("errors") or 0 for c in results)
    gated = _gated(results, gate)
    gate_score = max((fail_safe_score(c) for c in gated), default=0.0)
    # A gate over combos that scored nothing has nothing to pass on.
    gate_scored = any(combo_score(c) is not None for c in gated)
    total = sum(c.get("total") or 0 for c in results)
    nothing_scored = not ranked or (bool(total) and errors >= total)
    passed = not nothing_scored and (
        quality_threshold is None or (gate_scored and gate_score >= quality_threshold)
    )
    # Blame unscored cases only when they decided a failure: a gated combo's,
    # when its scored cases alone meet the bar. A combo with nothing scored is
    # never blamed: with no gated score at all the gate fails on having none
    # (`gate_scored`), at any threshold.
    blamed = []
    for c in gated:
        unscored = c.get("errors") or 0
        if passed or quality_threshold is None or not unscored:
            continue
        scored = (c.get("total") or 0) - unscored
        if scored and 100 * c.get("success", 0) / scored >= quality_threshold:
            blamed.append(
                {"model": c["model"], "prompt_id": c["prompt_id"], "errors": unscored}
            )
    return {
        "best_quality": top,
        "best_value": best_value(results),
        # A scored combo's cost is unknown: best_value doesn't rank it.
        "cost_unknown": any(cost_unknown(c) for c in ranked),
        "best_interval": score_interval(top) if top else None,
        # Just enough to name them: the full combos are already in `results`.
        # With the test's p-value (``None`` when it fell back to unpaired).
        "within_noise": [
            {
                **_brief(c),
                "p_value": tests[id(c)]["p_value"],
                "paired": tests[id(c)]["paired"],
            }
            for c in tied
        ],
        "fastest": _brief(fastest) if fastest else None,
        "flaky": sum(len(flaky_cases(c)) for c in results),
        "tag_breakdown": breakdown,
        # Replies the run read from the cache, and what it really spent.
        "cache": cache_use(results),
        # Precision / recall per label of the best combo, for a labeling task.
        "labels": label_scores.metrics(top) if top else [],
        "warnings": [r["tag"] for r in breakdown if r["warn"]],
        # Run total (every combo), matching the end-of-run pipeline-error warning.
        "errors": errors,
        "gate_score": gate_score,
        "gate_combos": len(gated),
        "gate_scored": gate_scored,
        "gate_blamed": blamed,
        "passed": passed,
        "quality_threshold": quality_threshold,
        "gate": gate or None,
    }
