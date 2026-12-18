"""Per-label precision / recall / F1 and the confusion matrix of a labeling task."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from evalblink import analysis, compare, reporter, runner


def _case(
    case_id, expected, reply, *, evaluation="exact_match", error=False, sample=None
):
    ok = reply.strip().lower() == expected.strip().lower()
    case = {
        "id": case_id,
        "evaluation": evaluation,
        "expected": expected,
        "response": reply,
        "match_score": None if error else float(ok),
        "match_result": False if error else ok,
        "total_cost": 0.0,
        "tags": [],
    }
    if sample is not None:
        case["sample"] = sample
    return case


# Expected label, reply: billing 2/3 right, other never predicted, refund 2/2.
_PAIRS = [
    ("billing", "billing"),
    ("billing", "refund"),
    ("Refund", "refund"),
    ("refund", "Refund "),
    ("other", "billing"),
    ("other", "I think it is other"),
    ("billing", "Billing"),
]


def _combo(pairs=_PAIRS, model="m", prompt="p"):
    return {
        "model": model,
        "prompt_id": prompt,
        "test_cases": [_case(f"c{i}", e, r) for i, (e, r) in enumerate(pairs)],
    }


def _row(metrics, label):
    return next(r for r in metrics["labels"] if r["label"] == label)


def test_metrics_per_label():
    m = analysis.label_metrics(_combo())
    # The first spelling met names a label; alphabetical, case-insensitive.
    assert [r["label"] for r in m["labels"]] == ["billing", "other", "Refund"]
    billing = _row(m, "billing")
    assert (billing["support"], billing["predicted"], billing["correct"]) == (3, 3, 2)
    assert billing["precision"] == pytest.approx(2 / 3)
    assert billing["recall"] == pytest.approx(2 / 3)
    other = _row(m, "other")
    assert other["precision"] is None  # never predicted
    assert (other["recall"], other["f1"]) == (0.0, 0.0)
    refund = _row(m, "Refund")
    assert (refund["precision"], refund["recall"]) == (pytest.approx(2 / 3), 1.0)
    assert refund["f1"] == pytest.approx(0.8)
    assert m["matrix"] == [[2, 0, 1, 0], [1, 0, 0, 1], [0, 0, 2, 0]]
    assert m["other"] == 1
    assert m["cases"] == 7
    assert m["accuracy"] == pytest.approx(4 / 7)
    assert m["macro_f1"] == pytest.approx((2 / 3 + 0 + 0.8) / 3)
    assert m["confusions"] == [
        {"expected": "billing", "predicted": "Refund", "count": 1},
        {"expected": "other", "predicted": "billing", "count": 1},
        {"expected": "other", "predicted": None, "count": 1},
    ]


def test_most_frequent_confusion_first():
    pairs = [("a", "a"), ("a", "b"), ("b", "a"), ("b", "a"), ("b", "b"), ("a", "a")]
    m = analysis.label_metrics(_combo(pairs))
    assert m["confusions"][0] == {"expected": "b", "predicted": "a", "count": 2}


def test_only_scored_exact_match_cases_count():
    combo = _combo()
    combo["test_cases"] += [
        _case("e1", "billing", "", error=True),  # an API error: no prediction
        _case("j1", "billing", "refund", evaluation="contains"),
        {**_case("x1", "billing", "refund"), "expected": ["billing"]},
    ]
    assert analysis.label_metrics(combo)["cases"] == 7


def test_a_pipeline_error_hides_neither_the_task_nor_a_label():
    # 4 test cases for 2 labels; an API error leaves 3 scored, `b` none.
    combo = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")])
    for tc in combo["test_cases"][2:]:
        tc.update(match_score=None, match_result=False, response="")
    m = analysis.label_metrics(combo)
    assert m["cases"] == 2
    b = _row(m, "b")
    assert (b["support"], b["recall"], b["f1"], b["precision"]) == (0, None, None, None)
    assert m["macro_f1"] == 1.0  # over the labels with a scored case
    md = "\n".join(reporter._label_markdown(m))
    assert "| b | 0 | 0 | — | — | — | — |" in md


def test_nothing_scored_shows_nothing():
    combo = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")])
    for tc in combo["test_cases"]:
        tc.update(match_score=None, match_result=False)
    assert analysis.label_metrics(combo) is None


def test_each_repeat_counts():
    cases = [
        _case(f"c{i}", label, label, sample=s)
        for i, label in enumerate(["a", "a", "b", "b"])
        for s in range(3)
    ]
    m = analysis.label_metrics({"test_cases": cases})
    assert m["cases"] == 12
    assert _row(m, "a")["support"] == 6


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
    assert analysis.label_metrics(_combo(pairs)) is None


def test_a_missing_or_odd_reply_is_no_label():
    combo = _combo([("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")])
    combo["test_cases"][1]["response"] = None
    assert analysis.label_metrics(combo)["other"] == 1


def test_summarize_gives_the_best_combo_labels():
    weak = _combo([("a", "b"), ("a", "b"), ("b", "b"), ("b", "b")], model="weak")
    strong = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")], model="strong")
    for combo, success in ((weak, 2), (strong, 4)):
        combo.update(success=success, scored=4, total=4, errors=0, total_cost=0.0)
        combo["score"] = success / 4 * 100
    summary = analysis.summarize([weak, strong], None)
    assert summary["labels"]["macro_f1"] == 1.0
    assert analysis.summarize([], None) is None


# ── a run ─────────────────────────────────────────────────────────────────────


def _config(labels):
    return {
        "name": "Labels",
        "models": ["m/x"],
        "prompts": [{"id": "v1", "template": "{{ q }}"}],
        "test_cases": [
            {
                "id": f"c{i}",
                "evaluation": "exact_match",
                "variables": {"q": "x"},
                "expected_output": label,
            }
            for i, label in enumerate(labels)
        ],
        "concurrency": 1,
    }


def _run(monkeypatch, config, replies):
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
    return runner.run(config)[0]


def test_run_report_and_record(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = _config(["billing", "billing", "refund", "refund"])
    results = _run(monkeypatch, config, ["billing", "refund", "refund", "sorry?"])
    out = reporter.write(config, results, "2026-01-01_000000")
    printed = capsys.readouterr().out
    assert "LABELS — best combo (m/x / v1)" in printed
    assert "Most often confused with" in printed
    assert "1 reply was no label" in printed

    record = json.loads(Path(out["json"]).read_text())
    assert record["schema_version"] == 4
    labels = record["results"][0]["labels"]
    assert labels["matrix"] == [[1, 1, 0], [0, 1, 1]]
    assert record["insights"]["labels"] == labels

    md = Path(out["markdown"]).read_text()
    assert "### Labels" in md
    assert "| billing | 2 | 1 | 100% | 50% | 67% | refund (1) |" in md
    assert "| Expected | billing | refund | not a label |" in md
    assert "| refund | 0 | 1 | 1 |" in md


def test_no_label_section_without_a_labeling_task(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = _config(["yes", "yes"])
    results = _run(monkeypatch, config, ["yes", "no"])
    assert results[0]["labels"] is None
    out = reporter.write(config, results, "2026-01-01_000000")
    assert "LABELS" not in capsys.readouterr().out
    assert "### Labels" not in Path(out["markdown"]).read_text()


def test_matrix_column_for_no_label_only_when_needed():
    m = analysis.label_metrics(_combo([("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]))
    md = "\n".join(reporter._label_markdown(m))
    assert "| Expected | a | b |" in md
    assert "| a | 1 | 1 |" in md
    assert "not a label" not in md


def test_many_labels_are_listed_not_drawn():
    labels = [f"l{i:02d}" for i in range(reporter._MATRIX_MAX_LABELS + 1)]
    pairs = [(label, label) for label in labels] * 2 + [("l00", "l01")]
    md = "\n".join(reporter._label_markdown(analysis.label_metrics(_combo(pairs))))
    assert "Confusion matrix" not in md
    assert "- l00 → l01: 1" in md


def test_a_label_with_a_pipe_stays_in_its_cell():
    pairs = [("a|b", "a|b"), ("a|b", "a|b"), ("c", "c"), ("c", "c")]
    md = "\n".join(reporter._label_markdown(analysis.label_metrics(_combo(pairs))))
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
    diff = compare.label_diff(a, b)
    rows = {r["label"]: r for r in diff["rows"]}
    assert rows["a"]["changed"] and rows["a"]["f1_delta"] == pytest.approx(1 / 3)
    assert rows["b"]["changed"]  # its precision moved: 2/3 → 1
    assert rows["b"]["recall_a"] == rows["b"]["recall_b"] == 1.0
    assert not rows["c"]["changed"]
    assert diff["macro_f1_b"] == 1.0
    assert compare.label_diff(_combo([("a", "a")]), _combo([("a", "a")])) is None


def test_label_diff_with_a_label_on_one_side():
    a = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")])
    b = _combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b"), ("c", "c"), ("c", "c")])
    rows = {r["label"]: r for r in compare.label_diff(a, b)["rows"]}
    assert rows["c"]["f1_a"] is None and rows["c"]["f1_delta"] is None
    assert rows["c"]["changed"]
    only_b = compare.label_diff(_combo([("x", "x")]), b)
    assert only_b["macro_f1_a"] is None and only_b["macro_f1_b"] == 1.0


def test_detailed_compare_shows_label_changes(capsys):
    before = _scored(_combo([("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]))
    after = _scored(_combo([("a", "a"), ("a", "a"), ("b", "b"), ("b", "b")]))
    result = compare.detailed_diff(_record("1", before), _record("2", after))
    assert result["case_combos"][0]["labels"]["macro_f1_b"] == 1.0
    reporter.render_detailed(result)
    out = capsys.readouterr().out
    assert "LABEL CHANGES — m / p" in out
    assert "67% → 100%" in out
    assert "+33 ↑" in out
    assert "macro F1 73% → 100% · 0 label(s) unchanged" in out


def test_detailed_compare_without_label_changes(capsys):
    pairs = [("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]
    result = compare.detailed_diff(
        _record("1", _scored(_combo(pairs))), _record("2", _scored(_combo(pairs)))
    )
    reporter.render_detailed(result)
    assert "m / p: no label changes (macro F1 73% → 73%)" in capsys.readouterr().out
