"""Per-label scores of a labeling task, and what to fix first.

Pure functions over a finished run's combos (no I/O, no network). A run is a
labeling task, field by field, when its expected outputs are a few labels:

- ``exact_match`` — the expected text is the label (field ``None``);
- ``json_match`` — each text field of the expected object, or of each row of
  an expected list of objects;
- ``weighted_match`` — the rows' ``use_case``.

A field counts when its cases (pipeline errors included, so an error never
hides it) have at least two labels and, on average, two test cases per label;
a field whose values are numbers, or all different, never does. It is
**single** when every case expects one label, which gives a confusion matrix,
and **multi** as soon as one case expects several (several rows for one id):
each label is then hit, missed or given extra, and a confusion is a label
missed while another was given in the same case. Labels are compared as the
mode's scorer compares them. Only scored cases count in the figures. With
``repeats``, each scored reply counts once in the rates, the matrix and the
counts of replies, while ``cases`` (per field, per label and per confusion)
counts distinct test cases: the "lead, not a measure" note and the bar for
the most frequent confusion use them, as repeats are not new test cases.

:func:`findings` turns the figures into the few things to fix first, each
with the change to try; :func:`diff` sets two runs of a combo side by side.
"""

from __future__ import annotations

import json
from collections import Counter

from .evaluator import _extract_json, label_key

# Below this, a label's precision / recall / F1 is weak (as the per-tag 70 %).
LOW = 0.70
# A label with fewer cases than this gives a lead, not a measure.
FEW_CASES = 5
# At most this many findings per field: the first things to fix.
MAX_FINDINGS = 4
# A label pair confused in fewer test cases than this is not "the most
# frequent".
MIN_CONFUSIONS = 2
# Replies quoted as examples are cut at this length.
_EXAMPLE = 40
# In a multi field's confusions: a made-up label given in place of a missed
# one (``not_a_label``), apart from nothing given (``None``).
_MADE_UP = "\0made up"

# How each mode's scorer compares two labels.
_KEYS = {
    "exact_match": label_key,
    "json_match": lambda s: s.strip().casefold(),
    "weighted_match": lambda s: s,
}


def _rows(value) -> list | None:
    """A JSON value as rows (objects): an object is one row, a list of
    objects several. ``None`` for any other shape."""
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list) and value and all(isinstance(r, dict) for r in value):
        return value
    return None


def _texts(rows, field) -> list[str]:
    return [
        row[field]
        for row in rows
        if isinstance(row.get(field), str) and row[field].strip()
    ]


def _fields(tc) -> dict:
    """``{field: [expected labels]}`` of one case: the label fields its
    expected output holds (``None`` for an ``exact_match`` label)."""
    mode, expected = tc.get("evaluation"), tc.get("expected")
    if mode == "exact_match":
        if isinstance(expected, str) and expected.strip():
            return {None: [expected]}
        return {}
    rows = _rows(expected) if mode in ("json_match", "weighted_match") else None
    if rows is None:
        return {}
    if mode == "weighted_match":
        names = ["use_case"]
    else:
        names = list(dict.fromkeys(k for row in rows for k in row))
    # A field holding anything but text in some row is no label field.
    out = {}
    for name in names:
        values = [row[name] for row in rows if name in row]
        if values and all(isinstance(v, str) and v.strip() for v in values):
            out[name] = values
    return out


def _given(tc, field) -> tuple[list[str] | None, str | None]:
    """The labels a reply gives for ``field``, and why there are none:
    ``(values, None)``, or ``([], "unreadable" | "missing")``."""
    reply = tc.get("response")
    if not isinstance(reply, str):
        return [], "unreadable"
    if field is None:
        return [reply], None
    try:
        value = _extract_json(reply)
        rows = [] if value == [] else _rows(value)
    except json.JSONDecodeError:
        rows = None
    if rows is None:
        return [], "unreadable"
    if not rows:  # `[]`: the right format, with no label in it
        return [], None
    values = _texts(rows, field)
    return (values, None) if values else ([], "missing")


def _clip(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _EXAMPLE else text[: _EXAMPLE - 1] + "…"


def _rates(correct, predicted, support):
    precision = correct / predicted if predicted else None
    recall = correct / support if support else None
    if correct:
        f1 = 2 * precision * recall / (precision + recall)
    else:  # undefined only when the label had no scored case
        f1 = 0.0 if support else None
    return precision, recall, f1


def _field_metrics(mode, field, cases) -> dict | None:
    """One label field's figures over ``cases`` (``(case, expected values)``
    pairs, pipeline errors included), or ``None`` when it is no label field."""
    key = _KEYS[mode]
    names: dict[str, str] = {}
    for tc, values in cases:
        for v in values:
            names.setdefault(key(v), v.strip())
    ids = {str(tc.get("id")) for tc, _ in cases}
    if len(names) < 2 or len(ids) < 2 * len(names):
        return None
    scored = [(tc, vs) for tc, vs in cases if tc.get("match_score") is not None]
    if not scored:
        return None
    multi = any(len({key(v) for v in vs}) > 1 for _, vs in cases)
    order = sorted(names, key=lambda k: (names[k].casefold(), names[k]))
    index = {k: i for i, k in enumerate(order)}

    tp, fn, fp = Counter(), Counter(), Counter()
    support, predicted = Counter(), Counter()
    # Distinct test cases per label expected / given and per confusion.
    support_ids: dict = {}
    given_ids: dict = {}
    confusion_ids: dict = {}
    # (expected key, given key, _MADE_UP or None)
    confusions: Counter = Counter()
    extras: Counter = Counter()  # given on top of every right label
    invented: Counter = Counter()
    reasons: Counter = Counter()  # unreadable / missing / several / duplicate
    example = None  # a reply that gave no label, quoted in a finding
    matrix = [[0] * (len(order) + 1) for _ in order]
    exact = sum_expected = sum_given = made_up_given = 0

    def confused(want, got, cid):
        confusions[(want, got)] += 1
        confusion_ids.setdefault((want, got), set()).add(cid)

    for tc, values in scored:
        cid = str(tc.get("id"))
        expected = {key(v) for v in values}
        given_values, why = _given(tc, field)
        if not multi and not given_values and not why:
            why = "missing"  # `[]` where one label is expected
        if why:
            reasons[why] += 1
        given_keys = [key(v) for v in given_values]
        if mode == "exact_match" and tc.get("match_result") is False:
            # The score stands: a record from before exact_match ignored
            # invisible characters failed this reply, so it gave no label.
            given_keys = ["\0" + k if k in expected else k for k in given_keys]
        known = {k for k in given_keys if k in index}
        made_up = {k: v for v, k in zip(given_values, given_keys) if k not in index}
        for v in made_up.values():
            invented[_clip(v)] += 1
        for k in expected:
            support[k] += 1
            support_ids.setdefault(k, set()).add(cid)
        if multi:
            for k in known:
                predicted[k] += 1
                given_ids.setdefault(k, set()).add(cid)
            if len(given_keys) > len(set(given_keys)):
                reasons["duplicate"] += 1
            missed, extra = expected - known, known - expected
            for k in expected & known:
                tp[k] += 1
            instead = sorted(extra) + ([_MADE_UP] if made_up else [])
            for k in missed:
                fn[k] += 1
                for x in instead or [None]:
                    confused(k, x, cid)
            for k in extra:
                fp[k] += 1
                if not missed:
                    extras[k] += 1
            exact += expected == known and not made_up
            sum_expected += len(expected)
            sum_given += len(known) + len(made_up)
            made_up_given += len(made_up)
            continue
        (want,) = expected
        distinct = known | set(made_up)
        if len(distinct) > 1:
            reasons["several"] += 1
        if len(distinct) == 1 and known:
            (got,) = known
        else:
            got = None
            if example is None and not why and isinstance(tc.get("response"), str):
                example = _clip(tc["response"])
        # `is None`: a reply with no one label counts against no precision.
        if got is not None:
            predicted[got] += 1
            given_ids.setdefault(got, set()).add(cid)
        matrix[index[want]][len(order) if got is None else index[got]] += 1
        if got == want:
            tp[want] += 1
        else:
            confused(want, got, cid)

    labels = []
    for k in order:
        correct = tp[k]
        precision, recall, f1 = _rates(correct, predicted[k], support[k])
        labels.append(
            {
                "label": names[k],
                "support": support[k],
                "predicted": predicted[k],
                "correct": correct,
                "cases": len(support_ids.get(k, ())),
                "cases_given": len(given_ids.get(k, ())),
                "precision": precision,
                "recall": recall,
                "f1": f1,
            }
        )
    scored_f1 = [row["f1"] for row in labels if row["f1"] is not None]
    entry = {
        "field": field,
        "mode": mode,
        "kind": "multi" if multi else "single",
        "cases": len({str(tc.get("id")) for tc, _ in scored}),
        "replies": len(scored),
        "labels": labels,
        # Most frequent first; `predicted` None: no label (single, and
        # `not_a_label`), a made-up label (multi, `not_a_label`) or nothing
        # given in its place (multi).
        "confusions": [
            {
                "expected": names[e],
                "predicted": names.get(g),
                "count": n,
                "cases": len(confusion_ids[(e, g)]),
                "not_a_label": g is _MADE_UP if multi else g is None,
            }
            for (e, g), n in sorted(
                confusions.items(),
                key=lambda kv: (
                    -kv[1],
                    index[kv[0][0]],
                    kv[0][1] is None,
                    kv[0][1] is _MADE_UP,
                ),
            )
        ],
        "macro_f1": sum(scored_f1) / len(scored_f1),
        "unreadable": reasons["unreadable"],
        "missing": reasons["missing"],
        "invented": [{"value": v, "count": n} for v, n in invented.most_common()],
    }
    if multi:
        hits, misses, extra = sum(tp.values()), sum(fn.values()), sum(fp.values())
        # A made-up label is given wrongly too: it counts against precision.
        _, _, micro = _rates(hits, hits + extra + made_up_given, hits + misses)
        entry.update(
            micro_f1=micro or 0.0,
            exact_sets=exact / len(scored),
            avg_expected=sum_expected / len(scored),
            avg_given=sum_given / len(scored),
            extras=[
                {"label": names[k], "count": n}
                for k, n in sorted(extras.items(), key=lambda kv: -kv[1])
            ],
            duplicates=reasons["duplicate"],
        )
    else:
        entry.update(
            matrix=matrix,
            other=sum(row[-1] for row in matrix),
            several=reasons["several"],
            accuracy=sum(tp.values()) / len(scored),
            example=example,
        )
    entry["findings"] = findings(entry)
    return entry


def metrics(combo) -> list[dict]:
    """Every label field of ``combo``, in the order first met (``[]`` when
    the run is no labeling task). Each entry: ``field`` (``None`` for
    ``exact_match``), ``mode``, ``kind`` (``single`` / ``multi``), ``cases``
    (scored test cases) and ``replies`` (scored replies: more with
    ``repeats``), ``labels`` (``[{label, support, predicted, correct, cases,
    cases_given, precision, recall, f1}]``, alphabetical; counts of replies,
    but ``cases`` / ``cases_given``: test cases expecting / given it; rates
    0–1, ``precision`` ``None`` when never given, ``recall`` / ``f1`` when no
    case of the label was scored), ``confusions`` (``{expected, predicted,
    count, cases, not_a_label}``), ``macro_f1``, ``unreadable`` / ``missing`` (replies with no
    readable label), ``invented`` (values no case expects) and ``findings``;
    a single field adds ``matrix`` (rows: expected, columns: labels then *not
    a label*), ``other``, ``several``, ``accuracy`` and ``example``; a multi
    one ``micro_f1``, ``exact_sets``, ``avg_expected`` / ``avg_given``,
    ``extras`` and ``duplicates``.
    """
    groups: dict[tuple, list] = {}
    for tc in combo.get("test_cases") or []:
        for field, values in _fields(tc).items():
            groups.setdefault((tc["evaluation"], field), []).append((tc, values))
    out = []
    for (mode, field), cases in groups.items():
        entry = _field_metrics(mode, field, cases)
        if entry:
            out.append(entry)
    return out


def field_name(entry) -> str:
    """``use_case``, or ``label`` for an ``exact_match`` label."""
    return entry["field"] if entry["field"] is not None else "label"


def _few(n) -> str:
    """The caveat for a figure from ``n`` test cases."""
    return f" (on {n} case(s): a lead, not a measure)" if n < FEW_CASES else ""


def _count(entry, n, cases) -> str:
    """``n`` replies from ``cases`` test cases: ``3 cases``, or with repeats
    ``6 replies over 2 test case(s)``."""
    if entry["replies"] > entry["cases"]:
        return f"{n} replies over {cases} test case(s)"
    return f"{n} cases"


def _replies(n) -> str:
    return f"{n} reply" if n == 1 else f"{n} replies"


def _pct(value) -> str:
    return f"{value * 100:.0f}%"


def findings(entry) -> list[str]:
    """The first things to fix in one label field, most important first:
    replies with no usable label (a format problem comes before any
    judgement), the most frequent confusion, a label the model misses or
    overuses, too many or too few labels per case. Each says the change to
    try. When half the replies or more give no usable label, only the format
    findings: the rest would mostly measure the format. At most
    :data:`MAX_FINDINGS`; none when nothing stands out."""
    out = []
    replies, multi = entry["replies"], entry["kind"] == "multi"
    field = field_name(entry)
    if entry["field"] is None:
        other = entry["other"]
        if other:
            seen = f' (e.g. "{entry["example"]}")' if entry.get("example") else ""
            out.append(
                f"{other} of {replies} replies were not one of the labels{seen}:"
                " ask for the label alone, from the list, and fix this first."
            )
    else:
        broken = entry["unreadable"] + entry["missing"]
        if broken:
            out.append(
                f"{broken} of {replies} replies had no readable `{field}`"
                " (not JSON, or the field is missing): fix the output format"
                " first; `run -v` shows the replies."
            )
    if entry["invented"] and entry["field"] is not None:
        shown = ", ".join(
            f'"{i["value"]}" ({i["count"]})' for i in entry["invented"][:3]
        )
        out.append(
            f"Labels no case expects: {shown}. List the allowed `{field}` values"
            " in the prompt."
        )
    if not multi and entry["several"]:
        out.append(
            f"{_replies(entry['several'])} gave several labels where one was"
            " expected: ask for exactly one."
        )
    if multi and entry["duplicates"]:
        keep = (
            " (weighted_match keeps only the last row's percent)"
            if entry["mode"] == "weighted_match"
            else ""
        )
        out.append(
            f"{_replies(entry['duplicates'])} repeated a label{keep}: ask for each"
            " label once."
        )

    # When most replies give no usable label, the other figures mostly
    # measure the format: fix it before reading them.
    unusable = (
        entry["other"]
        if entry["kind"] == "single"
        else entry["unreadable"] + entry["missing"]
    )
    if 2 * unusable >= replies:
        return out[:MAX_FINDINGS]

    # Seen in one test case only, a confusion is no pattern, however many
    # repeats gave it.
    top = next(
        (
            c
            for c in entry["confusions"]
            if c["predicted"] is not None and c["cases"] >= MIN_CONFUSIONS
        ),
        None,
    )
    named = set()
    if top:
        e, g = top["expected"], top["predicted"]
        what = (
            f'"{e}" missed while "{g}" was given' if multi else f'"{e}" labeled "{g}"'
        )
        out.append(
            f"Most frequent confusion: {what}"
            f" ({_count(entry, top['count'], top['cases'])}). Make the"
            " boundary between these two labels explicit in the prompt, with an"
            " example of each."
        )
        named = {e, g}

    rows = [r for r in entry["labels"] if r["label"] not in named]
    missed = sorted(
        (r for r in rows if r["recall"] is not None and r["recall"] < LOW),
        key=lambda r: (r["recall"], -r["support"]),
    )
    if missed:
        r = missed[0]
        out.append(
            f'"{r["label"]}" is found in {r["correct"]} of'
            f" {_count(entry, r['support'], r['cases'])}"
            f" (recall {_pct(r['recall'])}): describe it more precisely, or add"
            f" an example of it{_few(r['cases'])}."
        )
    overused = sorted(
        (
            r
            for r in rows
            if r["precision"] is not None
            and r["precision"] < LOW
            and r["predicted"] >= 2
        ),
        key=lambda r: (r["precision"], -r["predicted"]),
    )
    if overused:
        r = overused[0]
        out.append(
            f'"{r["label"]}" is given {r["predicted"]} times and right'
            f" {r['correct']} (precision {_pct(r['precision'])}): say when not"
            f" to use it{_few(r['cases_given'])}."
        )
    if multi:
        want, got = entry["avg_expected"], entry["avg_given"]
        if got - want >= 0.3 and got >= 1.25 * want:
            out.append(
                f"Replies give {got:.1f} labels per case for {want:.1f} expected:"
                " ask only for the labels that clearly apply."
            )
        elif want - got >= 0.3 and want >= 1.25 * got:
            out.append(
                f"Replies give {got:.1f} labels per case for {want:.1f} expected:"
                " ask for every label that applies."
            )
    return out[:MAX_FINDINGS]


def diff(combo_a, combo_b) -> list[dict]:
    """Each label field of either run of one combo, side by side.

    ``[{field, mode, kind, rows, macro_f1_a, macro_f1_b, micro_f1_a,
    micro_f1_b}]``; ``rows`` holds every label of either run (alphabetical; a
    label only one run has is ``None`` on the other side), each ``{label,
    f1_a, f1_b, f1_delta, precision_a, precision_b, recall_a, recall_b,
    changed}``. A field only one run has is ``None`` on the other side.
    """
    by_field_a = {(e["mode"], e["field"]): e for e in metrics(combo_a)}
    by_field_b = {(e["mode"], e["field"]): e for e in metrics(combo_b)}
    out = []
    for field_key in dict.fromkeys([*by_field_a, *by_field_b]):
        a, b = by_field_a.get(field_key), by_field_b.get(field_key)
        key = _KEYS[field_key[0]]
        rows_a = {key(r["label"]): r for r in (a or {}).get("labels", [])}
        rows_b = {key(r["label"]): r for r in (b or {}).get("labels", [])}
        names = {k: r["label"] for k, r in {**rows_a, **rows_b}.items()}
        rows = []
        for k in sorted(names, key=lambda k: (names[k].casefold(), names[k])):
            ra, rb = rows_a.get(k) or {}, rows_b.get(k) or {}
            row = {"label": names[k]}
            for f in ("f1", "precision", "recall"):
                row[f"{f}_a"], row[f"{f}_b"] = ra.get(f), rb.get(f)
            row["f1_delta"] = (
                row["f1_b"] - row["f1_a"]
                if row["f1_a"] is not None and row["f1_b"] is not None
                else None
            )
            row["changed"] = not (ra and rb) or any(
                _moved(row[f"{f}_a"], row[f"{f}_b"])
                for f in ("f1", "precision", "recall")
            )
            rows.append(row)
        either = b or a
        out.append(
            {
                "field": either["field"],
                "mode": either["mode"],
                "kind": either["kind"],
                "rows": rows,
                "macro_f1_a": a["macro_f1"] if a else None,
                "macro_f1_b": b["macro_f1"] if b else None,
                "micro_f1_a": (a or {}).get("micro_f1"),
                "micro_f1_b": (b or {}).get("micro_f1"),
            }
        )
    return out


def points(rate) -> int:
    """A 0-1 rate as the whole percentage the reports show it as."""
    return int(f"{rate * 100:.0f}")


def _moved(a, b) -> bool:
    """Whether a rate changed as shown: a change within a whole point is
    printed ``100% → 100%``, so it is no change."""
    if a is None or b is None:
        return (a is None) != (b is None)
    return points(a) != points(b)
