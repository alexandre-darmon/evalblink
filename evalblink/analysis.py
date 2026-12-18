"""Derives insights from a finished run's raw results.

Pure functions over the ``results`` list that ``runner.run`` returns — no I/O, no
network. This module owns the *decisions* the reporter is forbidden to make:
which combo wins on quality, which wins on value, and how each combo's quality
breaks down per tag. The reporter only formats what ``summarize`` returns.

A "combo" is one ``model × prompt`` entry of ``results``; each carries a ``score``
(pass-rate % over its scored cases, ``None`` when none was scored) and a
``test_cases`` list whose entries hold ``tags``, ``match_result`` and ``latency_s``.

It also owns the statistics: the 95 % interval on a score (:func:`score_interval`),
whether two scores differ beyond noise (:func:`within_noise`), latency
percentiles (:func:`latency_stats`), cases whose repeats disagree
(:func:`flaky_cases`); ``summarize`` adds the best combo's per-label scores
for a labeling task (``labels.metrics``).
"""

from __future__ import annotations

import math

from . import labels as label_scores

# Any tag whose pass-rate falls below this gets flagged (docs/reference.md: "below 70%").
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


def within_noise(a, b) -> bool:
    """Whether combos ``a`` and ``b``'s scores could differ by chance alone.

    Newcombe's hybrid-score interval (method 10) for the difference of two
    proportions, built from each side's Wilson interval: when it contains 0 the
    gap is within noise at 95 %. Treats the two samples as independent, which
    is conservative when they share test cases. A combo with nothing scored is
    never "within noise" (there is nothing to compare).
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

    Returns ``[{"tag", "cases", "scored", "errors", "quality", "warn"}, ...]``. A
    test case carrying several tags counts toward each of them. Quality is the
    pass-rate over **scored** cases only (mean of ``match_result`` as 0/1);
    pipeline failures (``match_score is None`` — a judge API/parse error) are
    excluded from the denominator and tallied under ``errors`` rather than counted
    as a real failure. A tag with no scored cases has ``quality=None`` and never
    warns. Untagged cases are omitted. Sorted warnings-first, then by tag name.
    """
    passed: dict[str, int] = {}
    scored: dict[str, int] = {}
    counts: dict[str, int] = {}
    for tc in combo["test_cases"]:
        errored = tc.get("match_score") is None
        for tag in tc.get("tags") or []:
            counts[tag] = counts.get(tag, 0) + 1
            if errored:
                continue
            scored[tag] = scored.get(tag, 0) + 1
            if tc["match_result"]:
                passed[tag] = passed.get(tag, 0) + 1

    rows = []
    for tag, n in counts.items():
        n_scored = scored.get(tag, 0)
        quality = passed.get(tag, 0) / n_scored * 100 if n_scored else None
        warn = quality is not None and quality < WARN_THRESHOLD
        rows.append(
            {
                "tag": tag,
                "cases": n,
                "scored": n_scored,
                "errors": n - n_scored,
                "quality": quality,
                "warn": warn,
            }
        )
    rows.sort(key=lambda r: (not r["warn"], r["tag"]))
    return rows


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
    return combo.get("success", 0) / total * 100 if total else 0.0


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
    tied = sorted(
        (c for c in ranked if c is not top and within_noise(top, c)),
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
        if scored and c.get("success", 0) / scored * 100 >= quality_threshold:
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
        "within_noise": [_brief(c) for c in tied],
        "fastest": _brief(fastest) if fastest else None,
        "flaky": sum(len(flaky_cases(c)) for c in results),
        "tag_breakdown": breakdown,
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
