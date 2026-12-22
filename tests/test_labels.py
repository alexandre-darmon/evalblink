"""Per-label precision / recall / F1, confusions and what to fix first."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from evalblink import analysis, compare, labels, reporter, runner


def _case(case_id, expected, reply, *, evaluation="exact_match", ok=None, error=False):
    if ok is None:
        ok = (
            isinstance(expected, str)
            and reply.strip().lower() == expected.strip().lower()
        )
    return {
        "id": case_id,
        "evaluation": evaluation,
        "expected": expected,
        "response": reply,
        "match_score": None if error else float(ok),
        "match_result": False if error else ok,
        "total_cost": 0.0,
        "tags": [],
    }


# Expected label, reply: billing 2/3 right, other never given, refund 2/2.
_PAIRS = [
    ("billing", "billing"),
    ("billing", "refund"),
    ("Refund", "refund"),
    ("refund", "Refund "),
    ("other", "billing"),
    ("other", "I think it is other"),
    ("billing", "Billing"),
]


def _combo(pairs=_PAIRS, model="m", prompt="p", evaluation="exact_match"):
    return {
        "model": model,
        "prompt_id": prompt,
        "test_cases": [
            _case(f"c{i}", e, r, evaluation=evaluation)
            for i, (e, r) in enumerate(pairs)
        ],
    }


def _one(combo):
    (entry,) = labels.metrics(combo)
    return entry


def _row(entry, label):
    return next(r for r in entry["labels"] if r["label"] == label)


def _conf(expected, predicted, count, cases=1, not_a_label=False):
    return {
        "expected": expected,
        "predicted": predicted,
        "count": count,
        "cases": cases,
        "not_a_label": not_a_label,
    }


# ── one label per case (exact_match) ──────────────────────────────────────────


def test_metrics_per_label():
    m = _one(_combo())
    assert (m["field"], m["mode"], m["kind"]) == (None, "exact_match", "single")
    # The first spelling met names a label; alphabetical, case-insensitive.
    assert [r["label"] for r in m["labels"]] == ["billing", "other", "Refund"]
    billing = _row(m, "billing")
    assert (billing["support"], billing["predicted"], billing["correct"]) == (3, 3, 2)
    assert billing["precision"] == pytest.approx(2 / 3)
    other = _row(m, "other")
    assert other["precision"] is None  # never given
    assert (other["recall"], other["f1"]) == (0.0, 0.0)
    assert _row(m, "Refund")["f1"] == pytest.approx(0.8)
    assert m["matrix"] == [[2, 0, 1, 0], [1, 0, 0, 1], [0, 0, 2, 0]]
    assert (m["other"], m["cases"]) == (1, 7)
    assert m["accuracy"] == pytest.approx(4 / 7)
    assert m["macro_f1"] == pytest.approx((2 / 3 + 0 + 0.8) / 3)
    assert m["confusions"] == [
        _conf("billing", "Refund", 1),
        _conf("other", "billing", 1),
        _conf("other", None, 1, not_a_label=True),
    ]
    assert m["example"] == "I think it is other"


def test_findings_put_the_format_first_and_say_what_to_change():
    findings = _one(_combo())["findings"]
    assert findings[0] == (
        '1 of 7 replies were not one of the labels (e.g. "I think it is other"):'
        " ask for the label alone, from the list, and fix this first."
    )
    assert findings[1].startswith('"other" is found in 0 of 2 cases (recall 0%)')
    assert findings[1].endswith("(on 2 case(s): a lead, not a measure).")


def test_a_format_problem_hides_the_judgement_findings():
    pairs = [("a", "It is a"), ("a", "a"), ("b", "Label: b"), ("b", "maybe b")]
    assert _one(_combo(pairs))["findings"] == [
        (
            '3 of 4 replies were not one of the labels (e.g. "It is a"): ask for the'
            " label alone, from the list, and fix this first."
        )
    ]


def test_most_frequent_confusion_is_named_with_its_fix():
    pairs = [("a", "a"), ("a", "b"), ("b", "a"), ("b", "a"), ("b", "b"), ("a", "a")]
    m = _one(_combo(pairs))
    assert m["confusions"][0] == _conf("b", "a", 2, cases=2)
    assert m["findings"][0] == (
        'Most frequent confusion: "b" labeled "a" (2 cases). Make the boundary'
        " between these two labels explicit in the prompt, with an example of each."
    )


def test_an_overused_label():
    pairs = [("a", "a"), ("a", "a"), ("b", "a"), ("c", "a"), ("b", "b"), ("c", "c")]
    findings = _one(_combo(pairs))["findings"]
    assert any(
        f.startswith('"a" is given 4 times and right 2 (precision 50%)')
        for f in findings
    )


def test_nothing_stands_out():
    pairs = [("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")]
    assert _one(_combo(pairs))["findings"] == []


def test_only_scored_label_cases_count():
    combo = _combo()
    combo["test_cases"] += [
        _case("e1", "billing", "", error=True),  # an API error: no prediction
        _case("j1", "billing", "refund", evaluation="contains"),
        _case("x1", ["billing"], "refund"),
    ]
    assert _one(combo)["cases"] == 7


def test_each_repeat_counts_once_in_the_rates_but_cases_are_test_cases():
    cases = []
    for i, label in enumerate(["a", "a", "b", "b"]):
        for s in range(3):
            cases.append({**_case(f"c{i}", label, label), "sample": s})
    m = _one({"test_cases": cases})
    assert (m["cases"], m["replies"]) == (4, 12)
    a = _row(m, "a")
    assert (a["support"], a["cases"], a["cases_given"]) == (6, 2, 2)


def _repeated(pairs, repeats):
    return {
        "test_cases": [
            {**_case(f"c{i}", e, r), "sample": s}
            for i, (e, r) in enumerate(pairs)
            for s in range(repeats)
        ]
    }


def test_repeats_never_turn_one_wrong_test_case_into_a_pattern():
    # One test case (b: billing → shipping) wrong, repeated 3 times: still
    # one test case, so no "most frequent confusion" and the caveat stays.
    pairs = [
        ("billing", "billing"),
        ("billing", "shipping"),
        ("shipping", "shipping"),
        ("shipping", "shipping"),
        ("tech", "tech"),
        ("tech", "tech"),
    ]
    once, thrice = _one(_combo(pairs)), _one(_repeated(pairs, 3))
    assert (thrice["cases"], thrice["replies"]) == (6, 18)
    assert thrice["confusions"][0] == _conf("billing", "shipping", 3)
    assert [r["cases"] for r in thrice["labels"]] == [2, 2, 2]
    assert not any("Most frequent confusion" in f for f in thrice["findings"])
    assert once["findings"][0] == (
        '"billing" is found in 1 of 2 cases (recall 50%): describe it more'
        " precisely, or add an example of it (on 2 case(s): a lead, not a measure)."
    )
    assert thrice["findings"][0] == (
        '"billing" is found in 3 of 6 replies over 2 test case(s) (recall 50%):'
        " describe it more precisely, or add an example of it (on 2 case(s): a"
        " lead, not a measure)."
    )
    assert any(f.endswith("a lead, not a measure).") for f in thrice["findings"][1:])
    # The Cases column counts test cases; the line says how many replies.
    md = "\n".join(reporter._label_markdown(thrice))
    assert "over 6 case(s) (18 replies), 3 labels" in md
    assert "| Label | Cases | Given (replies) |" in md
    assert "| billing | 2 | 3 |" in md
    # Two test cases with the same confusion: a pattern again.
    pairs[2] = ("shipping", "billing")
    pairs[3] = ("billing", "shipping")
    assert any(
        f.startswith(
            'Most frequent confusion: "billing" labeled "shipping" (6 replies over'
            " 2 test case(s))."
        )
        for f in _one(_repeated(pairs, 3))["findings"]
    )


@pytest.mark.parametrize(
    "pairs",
    [
        [("yes", "yes")] * 6,  # one label
        [("4", "4"), ("Paris", "Paris"), ("blue", "red"), ("7", "7")],  # Q&A
        [("a", "a"), ("b", "b"), ("c", "c"), ("a", "a"), ("b", "b")],  # < 2 per label
        [],
    ],
)
def test_not_a_labeling_task(pairs):
    assert labels.metrics(_combo(pairs)) == []


def test_a_pipeline_error_hides_neither_the_task_nor_a_label():
    combo = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")])
    for tc in combo["test_cases"][2:]:
        tc.update(match_score=None, match_result=False, response="")
    m = _one(combo)
    b = _row(m, "b")
    assert (b["support"], b["recall"], b["f1"], b["precision"]) == (0, None, None, None)
    assert m["macro_f1"] == 1.0  # over the labels with a scored case
    assert "| b | 0 | 0 | — | — | — | — |" in "\n".join(reporter._label_markdown(m))


def test_nothing_scored_shows_nothing():
    combo = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")])
    for tc in combo["test_cases"]:
        tc.update(match_score=None, match_result=False)
    assert labels.metrics(combo) == []


# ── JSON fields, one label per case ───────────────────────────────────────────


def _json_combo(rows, evaluation="json_match"):
    """``rows``: (expected object, reply text)."""
    return {
        "model": "m",
        "prompt_id": "p",
        "test_cases": [
            _case(f"c{i}", expected, reply, evaluation=evaluation, ok=False)
            for i, (expected, reply) in enumerate(rows)
        ],
    }


def _obj(label, urgency="low", **extra):
    return {"label": label, "urgency": urgency, **extra}


def test_each_json_text_field_is_its_own_task():
    rows = [
        (
            _obj("billing", "high", score=3),
            '```json\n{"label": "billing", "urgency": "low"}\n```',
        ),
        (_obj("billing", "high", score=4), '{"label": "billing", "urgency": "high"}'),
        (_obj("bug", "low", score=1), '{"label": "bug", "urgency": "low"}'),
        (_obj("bug", "low", score=2), '{"label": "Bug ", "urgency": "low"}'),
    ]
    entries = labels.metrics(_json_combo(rows))
    # `score` is a number: no label field.
    assert [(e["field"], e["kind"]) for e in entries] == [
        ("label", "single"),
        ("urgency", "single"),
    ]
    label, urgency = entries
    assert label["accuracy"] == 1.0  # json_match compares case- and space-insensitively
    assert urgency["confusions"] == [_conf("high", "low", 1)]


def test_a_field_whose_values_all_differ_is_no_label():
    rows = [
        ({"label": "a", "summary": f"text {i}"}, '{"label": "a"}') for i in range(2)
    ] + [({"label": "b", "summary": f"other {i}"}, '{"label": "b"}') for i in range(2)]
    assert [e["field"] for e in labels.metrics(_json_combo(rows))] == ["label"]


def test_json_replies_with_no_usable_label():
    rows = [
        (_obj("billing"), "billing"),  # not JSON
        (_obj("billing"), '{"urgency": "low"}'),  # no label
        (_obj("bug"), '{"label": "bugs", "urgency": "low"}'),  # made up
        (_obj("bug"), '[{"label": "bug"}, {"label": "billing"}]'),  # several
    ]
    label = labels.metrics(_json_combo(rows))[0]
    assert (label["unreadable"], label["missing"], label["several"]) == (1, 1, 1)
    assert label["other"] == 4
    assert label["invented"] == [{"value": "bugs", "count": 1}]
    assert label["findings"][:3] == [
        (
            "2 of 4 replies had no readable `label` (not JSON, or the field is"
            " missing): fix the output format first; `run -v` shows the replies."
        ),
        (
            'Labels no case expects: "bugs" (1). List the allowed `label` values in'
            " the prompt."
        ),
        "1 reply gave several labels where one was expected: ask for exactly one.",
    ]


# ── several labels per case ───────────────────────────────────────────────────


def _rows(*names):
    return [
        {"use_case": n, "percent": 1 / len(names), "order": i + 1}
        for i, n in enumerate(names)
    ]


def _reply(*names):
    return json.dumps(_rows(*names))


def _multi(pairs, evaluation="weighted_match"):
    return _json_combo([(_rows(*e), r) for e, r in pairs], evaluation)


_MULTI = [
    (("billing", "refund"), _reply("billing", "account")),  # refund → account
    (("billing",), _reply("billing")),
    (("refund",), _reply("billing")),  # refund → billing
    (("account", "billing"), _reply("account")),  # billing missed outright
    (("account",), _reply("account", "billing")),  # billing extra
    (("refund", "account"), "sorry"),  # unreadable: both missed outright
]


def test_several_labels_per_case():
    m = _one(_multi(_MULTI))
    assert (m["field"], m["kind"]) == ("use_case", "multi")
    billing = _row(m, "billing")
    # expected in 3 cases, found in 2; given in 4 (two wrongly)
    assert (billing["support"], billing["correct"], billing["predicted"]) == (3, 2, 4)
    assert billing["recall"] == pytest.approx(2 / 3)
    assert billing["precision"] == 0.5
    assert m["confusions"] == [
        _conf("account", None, 1),
        _conf("billing", None, 1),
        _conf("refund", "account", 1),
        _conf("refund", "billing", 1),
        _conf("refund", None, 1),
    ]
    assert m["extras"] == [{"label": "billing", "count": 1}]
    assert m["exact_sets"] == pytest.approx(1 / 6)
    assert m["avg_expected"] == pytest.approx(9 / 6)
    assert m["avg_given"] == pytest.approx(7 / 6)
    hits, misses, extra = 4, 5, 3
    p, r = hits / (hits + extra), hits / (hits + misses)
    assert m["micro_f1"] == pytest.approx(2 * p * r / (p + r))
    assert m["unreadable"] == 1
    assert "matrix" not in m


def test_one_case_with_several_rows_makes_the_field_multi():
    pairs = [
        (("a",), _reply("a")),
        (("a",), _reply("a")),
        (("b",), _reply("b")),
        (("a", "b"), _reply("a", "b")),
    ]
    assert _one(_multi(pairs))["kind"] == "multi"


def test_multi_findings():
    over = [
        (("a", "b"), _reply("a", "b", "c")),
        (("a",), _reply("a", "b", "c")),
        (("b",), _reply("b", "a", "c")),
        (("c",), _reply("a", "b", "c")),
        (("c",), _reply("c", "a")),
        (("b",), _reply("b", "a", "c")),
    ]
    assert any(
        f.startswith("Replies give 2.8 labels per case for 1.2 expected: ask only")
        for f in _one(_multi(over))["findings"]
    )
    under = [
        (("a", "b"), _reply("a")),
        (("a", "b"), _reply("b")),
        (("a", "b"), _reply("a")),
        (("b",), _reply("b")),
    ]
    assert any(
        f.endswith("ask for every label that applies.")
        for f in _one(_multi(under))["findings"]
    )
    dup = [
        (("a",), _reply("a", "a")),
        (("a", "b"), _reply("a", "b")),
        (("b",), _reply("b")),
        (("b",), _reply("b")),
    ]
    assert (
        "1 reply repeated a label (weighted_match keeps only the last row's percent):"
        " ask for each label once." in _one(_multi(dup))["findings"]
    )
    swaps = [
        (("a", "c"), _reply("a", "b")),
        (("a", "c"), _reply("a", "b")),
        (("b",), _reply("b")),
        (("c",), _reply("c")),
        (("a",), _reply("a")),
        (("b",), _reply("b")),
    ]
    assert _one(_multi(swaps))["findings"][0].startswith(
        'Most frequent confusion: "c" missed while "b" was given (2 cases).'
    )


def test_multi_rows_in_json_match_too():
    pairs = [
        (("a", "b"), _reply("a", "b")),
        (("a",), _reply("a")),
        (("b",), _reply("b")),
        (("a",), _reply("b")),
    ]
    entries = labels.metrics(_multi(pairs, "json_match"))
    assert [(e["field"], e["kind"]) for e in entries] == [("use_case", "multi")]


def test_multi_markdown():
    md = "\n".join(reporter._label_markdown(_one(_multi(_MULTI))))
    assert "### Labels — `use_case`" in md
    assert "exact label set 17% · labels per case: 1.5 expected, 1.2 given" in md
    assert "- refund → account: 1" in md
    assert "- billing → nothing: 1" in md
    assert "Labels given on top of all the right ones:" in md
    assert "Confusion matrix" not in md


# ── a run ─────────────────────────────────────────────────────────────────────

_WEIGHTED = {
    "quality_threshold": 0.7,
    "variables": [
        {"name": "use_case", "weight": 0.5},
        {"name": "percent", "weight": 0.3, "tolerance": 0.1},
        {"name": "order", "weight": 0.2},
    ],
}


def _config(expected, mode="exact_match", **extra):
    return {
        "name": "Labels",
        "models": ["m/x"],
        "prompts": [{"id": "v1", "template": "{{ q }}"}],
        "test_cases": [
            {
                "id": f"c{i}",
                "evaluation": mode,
                "variables": {"q": "x"},
                "expected_output": label,
            }
            for i, label in enumerate(expected)
        ],
        "concurrency": 1,
        **extra,
    }


def _run(monkeypatch, config, replies, verbose=False):
    replies = iter(replies)

    def fake(client, prompt, model, *a, **k):
        return {
            "response": next(replies),
            "prompt_tokens": 1,
            "completion_tokens": 1,
            "cost": 0.0,
            "latency_s": 0.1,
            "from_cache": False,
        }

    monkeypatch.setattr(runner, "openrouter_request", fake)
    return runner.run(config, verbose=verbose)[0]


def test_run_report_and_record(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = _config(["billing", "billing", "refund", "refund"])
    results = _run(monkeypatch, config, ["billing", "refund", "refund", "sorry?"])
    out = reporter.write(config, results, "2026-01-01_000000")
    printed = capsys.readouterr().out
    assert "LABELS — best combo (m/x / v1)" in printed
    assert "Most often given instead" in printed
    assert "1 reply was not a label" in printed
    assert "TO FIX FIRST" in printed
    assert '1. 1 of 4 replies were not one of the labels (e.g. "sorry?")' in printed

    record = json.loads(Path(out["json"]).read_text())
    assert record["schema_version"] == 4
    (entry,) = record["results"][0]["labels"]
    assert entry["matrix"] == [[1, 1, 0], [0, 1, 1]]
    assert record["insights"]["labels"] == [entry]

    md = Path(out["markdown"]).read_text()
    assert "### Labels" in md
    assert "**To fix first**" in md
    assert "| billing | 2 | 1 | 100% | 50% | 67% | refund (1) |" in md
    assert "| Expected | billing | refund | not a label |" in md


def test_weighted_match_run_shows_its_parts(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    expected = [_rows("a", "b"), _rows("a"), _rows("b"), _rows("a")]
    config = _config(expected, "weighted_match", evaluation=_WEIGHTED)
    good = [_reply("a", "b"), _reply("a"), _reply("b")]
    results = _run(monkeypatch, config, [*good, "not json"])
    cases = results[0]["test_cases"]
    assert cases[0]["parts"] == {"use_case": 1.0, "percent": 1.0, "order": 1.0}
    assert cases[3]["parts"] is None
    out = reporter.write(config, results, "2026-01-01_000000")
    md = Path(out["markdown"]).read_text()
    assert "| 1.0000 (use_case 1.00 · percent 1.00 · order 1.00) |" in md
    assert "none: the reply isn't a JSON list of {use_case, percent, order} rows" in md
    assert "LABELS: use_case — best combo" in capsys.readouterr().out


def test_verbose_shows_the_parts(monkeypatch, capsys):
    config = _config([_rows("a", "b")], "weighted_match", evaluation=_WEIGHTED)
    _run(monkeypatch, config, [_reply("b", "a")], verbose=True)
    assert "Parts: use_case 1.00 · percent 1.00 · order 0.00" in capsys.readouterr().out


def test_no_label_section_without_a_labeling_task(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = _config(["yes", "yes"])
    results = _run(monkeypatch, config, ["yes", "no"])
    assert results[0]["labels"] == []
    out = reporter.write(config, results, "2026-01-01_000000")
    assert "LABELS" not in capsys.readouterr().out
    assert "### Labels" not in Path(out["markdown"]).read_text()


def test_many_labels_are_listed_not_drawn():
    names = [f"l{i:02d}" for i in range(reporter._MATRIX_MAX_LABELS + 1)]
    pairs = [(n, n) for n in names] * 2 + [("l00", "l01")]
    md = "\n".join(reporter._label_markdown(_one(_combo(pairs))))
    assert "Confusion matrix" not in md
    assert "- l00 → l01: 1" in md


def test_a_label_with_a_pipe_stays_in_its_cell():
    pairs = [("a|b", "a|b"), ("a|b", "a|b"), ("c", "c"), ("c", "c")]
    md = "\n".join(reporter._label_markdown(_one(_combo(pairs))))
    assert "| a\\|b | 2 | 2 |" in md


def test_report_of_an_old_record_shows_labels(monkeypatch, tmp_path, capsys):
    # A v3 record has no `labels`: they are computed from its cases.
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = _config(["billing", "billing", "refund", "refund"])
    results = _run(monkeypatch, config, ["billing", "refund", "refund", "refund"])
    for combo in results:
        del combo["labels"]
    record = {**reporter._build_data(config, results, "ts"), "schema_version": 3}
    md = Path(reporter.write_from_record(record)).read_text()
    assert "### Labels" in md
    assert "LABELS — best combo" in capsys.readouterr().out


def test_summarize_gives_the_best_combo_labels():
    weak = _combo([("a", "b"), ("a", "b"), ("b", "b"), ("b", "b")], model="weak")
    strong = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")], model="strong")
    for combo, success in ((weak, 2), (strong, 4)):
        combo.update(success=success, scored=4, total=4, errors=0, total_cost=0.0)
        combo["score"] = success / 4 * 100
    summary = analysis.summarize([weak, strong], None)
    assert summary["labels"][0]["macro_f1"] == 1.0


# ── compare --detailed ────────────────────────────────────────────────────────


def _scored(combo):
    cases = combo["test_cases"]
    success = sum(tc["match_result"] for tc in cases)
    combo.update(
        success=success,
        scored=len(cases),
        total=len(cases),
        errors=0,
        score=success / len(cases) * 100,
        total_cost=0.0,
        total_prompt_tokens=0,
        total_completion_tokens=0,
    )
    return combo


def _record(run_id, combo):
    return {"run_id": run_id, "benchmark": "b", "timestamp": run_id, "results": [combo]}


def test_label_diff():
    a = _combo([("a", "a"), ("a", "b"), ("b", "b"), ("b", "b"), ("c", "c"), ("c", "c")])
    b = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b"), ("c", "c"), ("c", "c")])
    (field,) = labels.diff(a, b)
    rows = {r["label"]: r for r in field["rows"]}
    assert rows["a"]["changed"] and rows["a"]["f1_delta"] == pytest.approx(1 / 3)
    assert rows["b"]["changed"]  # its precision moved: 2/3 → 1
    assert not rows["c"]["changed"]
    assert field["macro_f1_b"] == 1.0
    assert labels.diff(_combo([("a", "a")]), _combo([("a", "a")])) == []


def test_label_diff_with_a_label_or_a_field_on_one_side():
    a = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")])
    b = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b"), ("c", "c"), ("c", "c")])
    rows = {r["label"]: r for r in labels.diff(a, b)[0]["rows"]}
    assert rows["c"]["f1_a"] is None and rows["c"]["changed"]
    (only_b,) = labels.diff(_combo([("x", "x")]), b)
    assert only_b["macro_f1_a"] is None and only_b["macro_f1_b"] == 1.0


def test_detailed_compare_shows_label_changes_drops_first(capsys):
    before = _scored(
        _combo([("a", "a"), ("a", "b"), ("b", "b"), ("b", "b"), ("c", "c"), ("c", "c")])
    )
    after = _scored(
        _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b"), ("c", "a"), ("c", "c")])
    )
    result = compare.detailed_diff(_record("1", before), _record("2", after))
    reporter.render_detailed(result)
    out = capsys.readouterr().out
    table = out[out.index("LABEL CHANGES — m / p") :]
    assert table.index("│ c ") < table.index("│ b ")  # the drop first
    assert "macro F1" in table


def test_detailed_compare_multi_field(capsys):
    a = _scored(
        _multi(
            [
                (("a", "b"), _reply("a")),
                (("a",), _reply("a")),
                (("b",), _reply("b")),
                (("b",), _reply("b")),
            ]
        )
    )
    b = _scored(
        _multi(
            [
                (("a", "b"), _reply("a", "b")),
                (("a",), _reply("a")),
                (("b",), _reply("b")),
                (("b",), _reply("b")),
            ]
        )
    )
    reporter.render_detailed(compare.detailed_diff(_record("1", a), _record("2", b)))
    out = capsys.readouterr().out
    assert "LABEL CHANGES: use_case — m / p" in out
    assert "micro F1 89% → 100%" in out


def test_detailed_compare_without_label_changes(capsys):
    pairs = [("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]
    result = compare.detailed_diff(
        _record("1", _scored(_combo(pairs))), _record("2", _scored(_combo(pairs)))
    )
    reporter.render_detailed(result)
    assert "m / p: no label changes (macro F1 73% → 73%)" in capsys.readouterr().out


# ── review fixes ──────────────────────────────────────────────────────────────


def test_made_up_labels_count_against_micro_f1_and_as_not_a_label():
    # Each reply gives the right labels plus a made-up one: the scorer's own
    # use_case F1 is below 1, and so is micro F1.
    pairs = [
        (("refund", "delay"), _reply("refund", "delay", f"made_up_{i}"))
        for i in range(3)
    ] + [(("billing",), _reply("billing", f"made_up_{i}")) for i in range(3, 6)]
    m = _one(_multi(pairs))
    hits, made_up = 9, 6
    p, r = hits / (hits + made_up), 1.0
    assert m["micro_f1"] == pytest.approx(2 * p * r / (p + r))
    assert m["macro_f1"] == 1.0  # per label: no known label is wrong
    # A missed label with a made-up one given in its place: "not a label".
    swapped = [
        (("refund", "delay"), _reply("refund", "invented")),
        (("refund", "delay"), _reply("refund", "delay")),
        (("billing",), _reply("billing")),
        (("billing",), _reply("billing")),
        (("delay",), _reply("delay")),
        (("delay",), _reply("delay")),
    ]
    m = _one(_multi(swapped))
    assert m["confusions"] == [_conf("delay", None, 1, not_a_label=True)]
    assert reporter._instead(m, "delay") == "not a label (1)"
    md = "\n".join(reporter._label_markdown(m))
    assert "- delay → not a label: 1" in md
    # Nothing in its place is still "nothing".
    dropped = [*swapped[1:], (("refund", "delay"), _reply("refund"))]
    m = _one(_multi(dropped))
    assert m["confusions"] == [_conf("delay", None, 1)]
    assert reporter._instead(m, "delay") == "nothing (1)"


def _printed_labels(entry):
    console = reporter.make_console()
    with console.capture() as capture:
        reporter._print_labels(entry, {"model": "m", "prompt_id": "p"}, console)
    return capture.get()


def test_the_markdown_pointer_leads_to_something():
    names = [f"l{i:02d}" for i in range(reporter._MATRIX_MAX_LABELS + 1)]
    right = [(n, n) for n in names] * 2
    out = _printed_labels(_one(_combo(right)))
    md = "\n".join(reporter._label_markdown(_one(_combo(right))))
    assert "onfusion" not in md and "the Markdown report" not in out
    # Past the matrix's size, with confusions: they are listed.
    out = _printed_labels(_one(_combo([*right, ("l00", "l01")])))
    assert "Every confusion: the Markdown report." in " ".join(out.split())
    # Up to it: the matrix.
    out = _printed_labels(_one(_combo([("a", "a"), ("a", "a"), ("b", "b")] * 2)))
    assert "Confusion matrix: the Markdown report." in " ".join(out.split())
    # A multi field with neither confusion nor extra: nothing to point at.
    clean = [
        (("a", "b"), _reply("a", "b")),
        (("a",), _reply("a")),
        (("b",), _reply("b")),
        (("b",), _reply("b")),
    ]
    assert "the Markdown report" not in _printed_labels(_one(_multi(clean)))


def test_a_change_within_a_point_is_no_label_change(capsys):
    # 2000 cases: 1 then 2 replies of "a" labeled "b" move its rates by a
    # tenth of a point, every one shown 100% → 100% with a Δ of 0: no change.
    def run(wrong):
        pairs = [("a", "a")] * (1000 - wrong) + [("a", "b")] * wrong
        return _scored(_combo(pairs + [("b", "b")] * 1000))

    (field,) = labels.diff(run(1), run(2))
    assert not any(r["changed"] for r in field["rows"])
    result = compare.detailed_diff(_record("1", run(1)), _record("2", run(2)))
    reporter.render_detailed(result)
    assert "m / p: no label changes" in capsys.readouterr().out
    # A change that moves a shown figure shows a Δ that matches it.
    (field,) = labels.diff(run(1), run(20))
    a = next(r for r in field["rows"] if r["label"] == "a")
    assert a["changed"]
    delta = reporter._rate_points_delta(a["f1_a"], a["f1_b"])
    assert delta == labels.points(a["f1_b"]) - labels.points(a["f1_a"]) == -1
    assert reporter._fmt_rate_delta(delta) == "-1 ↓"
    # A label on one side only: Δ "—".
    assert reporter._fmt_rate_delta(reporter._rate_points_delta(None, 1.0)) == "—"
    b = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b"), ("c", "c"), ("c", "c")])
    result = compare.detailed_diff(
        _record("1", _scored(_combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")]))),
        _record("2", _scored(b)),
    )
    reporter.render_detailed(result)
    out = capsys.readouterr().out
    row = next(line for line in out.splitlines() if line.startswith("│ c "))
    assert "—" in row


def test_several_labels_count_against_no_precision():
    # "billing, refund" where one label is expected: a missed label, not a
    # prediction of both (the matrix has it under "not a label").
    pairs = [
        ("billing", '{"label": "billing"}'),
        ("billing", '[{"label": "billing"}, {"label": "refund"}]'),
        ("refund", '{"label": "refund"}'),
        ("refund", '{"label": "billing"}'),
    ]
    combo = _combo([({"label": e}, r) for e, r in pairs], evaluation="json_match")
    entry = _one(combo)
    assert entry["several"] == 1 and entry["other"] == 1
    billing, refund = _row(entry, "billing"), _row(entry, "refund")
    assert (billing["predicted"], billing["precision"], billing["recall"]) == (
        2,
        0.5,
        0.5,
    )
    assert (refund["predicted"], refund["precision"], refund["recall"]) == (1, 1.0, 0.5)
    for i, row in enumerate(entry["labels"]):
        assert sum(line[i] for line in entry["matrix"]) == row["predicted"]


def test_an_empty_list_gives_no_label_and_is_readable():
    two = [{"use_case": "a"}, {"use_case": "b"}]
    one = [{"use_case": "a"}]
    pairs = [(two, json.dumps(two)), (one, "[]"), (one, "[1]"), (two, json.dumps(two))]
    entry = _one(_combo(pairs, evaluation="weighted_match"))
    assert entry["kind"] == "multi"
    assert entry["unreadable"] == 1 and entry["missing"] == 0  # only `[1]`
    assert _row(entry, "a")["recall"] == 0.5


def test_an_empty_list_is_no_label_where_one_is_expected():
    pairs = [
        ({"k": v}, r)
        for v, r in [
            ("a", '{"k": "a"}'),
            ("a", "[]"),
            ("b", '{"k": "b"}'),
            ("b", '{"k": "b"}'),
        ]
    ]
    entry = _one(_combo(pairs, evaluation="json_match"))
    assert entry["other"] == 1 and entry["missing"] == 1
    assert "1 of 4 replies had no readable `k`" in labels.findings(entry)[0]


def test_a_reply_an_older_record_failed_gives_no_label():
    """exact_match once failed `billing` plus an invisible character: the labels
    of such a record must not call it right next to a score that says fail."""

    def case(i, label, passed):
        return {
            "id": f"c{i}",
            "evaluation": "exact_match",
            "expected": label,
            "response": label + "\u200b",
            "match_result": passed,
            "match_score": float(passed),
        }

    names = ["bug", "bug", "billing", "billing"]
    [old] = labels.metrics(
        {"test_cases": [case(i, n, False) for i, n in enumerate(names)]}
    )
    assert old["accuracy"] == 0 and len(old["invented"]) == 2
    [new] = labels.metrics(
        {"test_cases": [case(i, n, True) for i, n in enumerate(names)]}
    )
    assert new["accuracy"] == 1 and not new["invented"]
