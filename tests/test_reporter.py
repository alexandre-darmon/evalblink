"""Tests for reporter helpers: slugified run ids and the run-record builder."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

from evalblink import reporter
from evalblink.reporter import _build_data, _slugify, write


def test_every_test_sees_an_80_column_terminal():
    # Tests that read wrapped tables pass whatever COLUMNS the shell exports
    # (conftest pins it).
    assert reporter.make_console().width == 80


def test_slugify_lowercases_and_hyphenates():
    assert (
        _slugify("Customer Support Classification") == "customer-support-classification"
    )
    assert _slugify("a/b  c!") == "a-b-c"


def test_build_data_without_evaluation_block():
    # exact_match configs have no `evaluation:` block — must not KeyError.
    config = {"name": "X Y", "inference": {"temperature": 0, "max_tokens": 50}}
    data = _build_data(config, [], "2026-01-01_000000")
    assert data["run_id"] == "2026-01-01_000000_x-y"
    assert data["judge_model"] is None
    assert data["quality_threshold"] is None


def test_build_data_falls_back_to_judge_threshold():
    config = {
        "name": "X",
        "inference": {"temperature": 0, "max_tokens": 100},
        "evaluation": {"judge_model": "j/model", "judge_threshold": 0.7},
    }
    data = _build_data(config, [], "ts")
    assert data["judge_model"] == "j/model"
    assert data["quality_threshold"] == 0.7


def _results():
    return [
        {
            "model": "m/cheap",
            "prompt_id": "v1",
            "success": 1,
            "scored": 2,
            "errors": 0,
            "total": 2,
            "score": 50.0,
            "total_prompt_tokens": 10,
            "total_completion_tokens": 5,
            "total_cost": 0.0,
            "test_cases": [
                {
                    "id": "c1",
                    "tags": ["easy"],
                    "evaluation": "exact_match",
                    "status": "scored",
                    "match_result": True,
                    "match_score": 1.0,
                    "total_cost": 0.0,
                },
                {
                    "id": "c2",
                    "tags": ["edge_case"],
                    "evaluation": "exact_match",
                    "status": "scored",
                    "match_result": False,
                    "match_score": 0.0,
                    "total_cost": 0.0,
                },
            ],
        }
    ]


def test_write_embeds_insights_in_json_and_markdown(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = {
        "name": "Gate Demo",
        "inference": {"temperature": 0, "max_tokens": 50},
        "quality_threshold": 80,  # top-level CI gate (0-100 %)
    }
    out = write(config, _results(), "2026-01-01_000000")

    # Best combo scores 50% < 80% threshold → gate fails.
    assert out["passed"] is False

    data = json.loads(Path(out["json"]).read_text())
    assert data["schema_version"] == 4
    insights = data["insights"]
    assert insights["best_quality"]["model"] == "m/cheap"
    assert insights["warnings"] == []  # one case is too few to warn
    assert insights["passed"] is False

    md = Path(out["markdown"]).read_text()
    assert "Quality by tag" in md
    assert "- **CI gate (quality_threshold):** 80\n" in md
    # exact_match only: no judge, no per-case threshold.
    assert "None" not in md
    assert "threshold:**" not in md.replace("CI gate (quality_threshold):**", "")
    assert "Judge model" not in md
    assert "Recommendation" in md
    assert "| edge_case | 1 | 0% | 0 | few cases |" in md
    assert "quality is below" not in md
    assert "From cache" not in md  # the cases don't say where they came from


def test_write_passes_gate_when_no_threshold(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = {"name": "No Gate", "inference": {"temperature": 0, "max_tokens": 50}}
    out = write(config, _results(), "ts")
    assert out["passed"] is True


@pytest.mark.parametrize(
    "name, slug",
    [("!!!", "benchmark"), ("日本語ベンチ", "benchmark"), ("", "benchmark")],
)
def test_slugify_falls_back_when_empty(name, slug):
    assert _slugify(name) == slug


def test_slugify_caps_length_without_trailing_hyphen():
    slug = _slugify("a" * 59 + " " + "b" * 5000)
    assert len(slug) <= 60 and not slug.endswith("-")


def test_any_name_writes_results(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    for name in ("x" * 5000, "!!!"):
        out = write({"name": name}, _results(), "ts")
        assert Path(out["json"]).exists() and Path(out["markdown"]).exists()


@pytest.mark.parametrize(
    "status, label",
    [
        ("api_error", "API error"),
        ("judge_api_error", "judge API error"),
        ("judge_error", "judge error"),
        ("internal_error", "internal error"),
    ],
)
def test_markdown_shows_pipeline_error_status(tmp_path, monkeypatch, status, label):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = _results()
    results[0]["test_cases"][1].update(
        status=status, match_score=None, match_result=False
    )
    out = write({"name": "E"}, results, "ts")
    md = Path(out["markdown"]).read_text()
    # Unscored, not a fail: Match is blank, the Score column says why.
    assert f"| c2 | exact_match | — | {label} |" in md
    assert "| c2 | exact_match | False |" not in md
    # The JSON keeps the documented match_result false.
    data = json.loads(Path(out["json"]).read_text())
    assert data["results"][0]["test_cases"][1]["match_result"] is False


def test_yaml_dates_in_results_are_json_serialized(tmp_path, monkeypatch):
    # An unquoted `expected_output: 2024-01-01` loads as a datetime.date.
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = _results()
    results[0]["test_cases"][0]["expected"] = datetime.date(2024, 1, 1)
    out = write({"name": "D"}, results, "ts")
    data = json.loads(Path(out["json"]).read_text())
    assert data["results"][0]["test_cases"][0]["expected"] == "2024-01-01"


def test_unserializable_record_leaves_no_truncated_json(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = _results()
    loop = []
    loop.append(loop)
    results[0]["test_cases"][0]["expected"] = loop
    with pytest.raises(ValueError):
        write({"name": "L"}, results, "ts")
    assert list(tmp_path.iterdir()) == []


def _rendered(render, data):
    from rich.console import Console

    console = Console(record=True, width=200, markup=False, emoji=False)
    render(data, console=console)
    return console.export_text()


def test_estimate_warns_about_a_budget_above_the_output_limit():
    est = {
        "rows": [],
        "total_cost": 0.0,
        "judge_cost": 0.0,
        "missing_pricing": [],
        "max_cost_usd": None,
        "over_budget": False,
        "over_output_limit": [
            {
                "model": "j/x",
                "setting": "judge.max_tokens",
                "budget": 4096,
                "limit": 2048,
            }
        ],
    }
    out = _rendered(reporter.render_estimate, est)
    assert "judge.max_tokens (4096) is above j/x's output limit (2048" in out


def _estimate_row(model, cost, judge_cost=0.0):
    return {
        "model": model,
        "prompt_id": "v1",
        "est_prompt_tokens": 13,
        "est_completion_tokens": 100,
        "est_cost": cost,
        "est_judge_cost": judge_cost,
    }


def test_estimate_shows_an_unpriced_model_as_unknown_not_free():
    est = {
        "rows": [
            _estimate_row("m/real", 0.000038),
            _estimate_row("m/typo", None),
            _estimate_row("m/router", None),
        ],
        "total_cost": 0.000038,
        "judge_cost": 0.0,
        "missing_pricing": ["m/router"],
        "unknown_models": [{"model": "m/typo", "suggestion": "m/real"}],
        "over_output_limit": [],
        "max_cost_usd": 1.0,
        "over_budget": False,
    }
    out = _rendered(reporter.render_estimate, est)
    [typo] = [line for line in out.splitlines() if "m/typo" in line and "│" in line]
    assert "unknown" in typo and "$" not in typo
    assert "$0.000038" in out and "$0.000000" not in out
    assert "The total leaves out m/typo, m/router: no price, cost unknown." in out
    assert "No pricing for" not in out and out.count("m/router") == 2  # row + line
    # No clean "✓ Within budget" when part of the run has no price.
    assert "✓" not in out
    assert "Within budget without the unpriced models" in out


def test_estimate_shows_the_known_part_of_a_row_with_an_unpriced_judge():
    est = {
        "rows": [
            _estimate_row("m/real", 0.00006, judge_cost=None),
            _estimate_row("m/none", None, judge_cost=None),
        ],
        "total_cost": 0.00006,
        "judge_cost": 0.0,
        "missing_pricing": ["m/none", "j/none"],
        "over_output_limit": [],
        "max_cost_usd": 1.0,
        "over_budget": False,
    }
    out = _rendered(reporter.render_estimate, est)
    [real] = [line for line in out.splitlines() if "m/real" in line]
    [none] = [line for line in out.splitlines() if "m/none" in line and "│" in line]
    # The candidate's cost is known and in the total: the row shows it.
    assert "$0.000060 + judge ?" in real
    assert "unknown" in none and "$" not in none  # an unpriced candidate
    assert "Judge cost (llm_judge cases): unknown (the judge has no price)" in out
    assert "Estimated total cost: $0.000060" in out
    assert "The total leaves out m/none, j/none: no price, cost unknown." in out
    # Named once, by the line above — no second per-model warning.
    assert "No pricing for" not in out
    assert out.count("j/none") == 1


def test_estimate_shows_a_priced_judge_share_of_an_unpriced_candidate():
    est = {
        "rows": [_estimate_row("m/none", None, judge_cost=0.000022)],
        "total_cost": 0.000022,
        "judge_cost": 0.000022,
        "missing_pricing": ["m/none"],
        "over_output_limit": [],
        "max_cost_usd": None,
        "over_budget": False,
    }
    out = _rendered(reporter.render_estimate, est)
    [row] = [line for line in out.splitlines() if "m/none" in line and "│" in line]
    # The judge's share is in the total, so the row shows it too.
    assert "? + judge $0.000022" in row
    assert "Estimated total cost: $0.000022" in out


def test_estimate_of_priced_models_is_unchanged():
    est = {
        "rows": [_estimate_row("m/real", 0.25, judge_cost=0.25)],
        "total_cost": 0.5,
        "judge_cost": 0.25,
        "missing_pricing": [],
        "over_output_limit": [],
        "max_cost_usd": 1.0,
        "over_budget": False,
    }
    out = _rendered(reporter.render_estimate, est)
    assert "$0.500000" in out and "leaves out" not in out
    assert "✓ Within budget: estimate $0.500000 ≤ max_cost_usd $1.000000." in out


def _tiny_estimate(total, budget):
    return {
        "rows": [_estimate_row("m/tiny", total)],
        "total_cost": total,
        "judge_cost": 0.0,
        "missing_pricing": [],
        "over_output_limit": [],
        "max_cost_usd": budget,
        "over_budget": total > budget,
    }


@pytest.mark.parametrize(
    "total, budget, row, line",
    [
        # A paid estimate too small for 6 decimals is not shown as free, and
        # the budget reads as written, not rounded to $0.000000; the budget
        # line shows the estimate to as many decimals as the budget.
        (
            1e-7,
            4e-7,
            "<$0.000001",
            "✓ Within budget: estimate $0.0000001 ≤ max_cost_usd $0.0000004.",
        ),
        (
            1e-6,
            0,
            "$0.000001",
            "✗ Over budget: estimate $0.000001 exceeds max_cost_usd $0.000000.",
        ),
        (
            3e-10,
            0,
            "<$0.000001",
            "✗ Over budget: estimate <$0.000001 exceeds max_cost_usd $0.000000.",
        ),
        (
            5e-7,
            1e-7,
            "<$0.000001",
            "✗ Over budget: estimate $0.0000005 exceeds max_cost_usd $0.0000001.",
        ),
        (
            0.0,
            0.123456789,
            "$0.000000",
            "✓ Within budget: estimate $0.000000 ≤ max_cost_usd $0.123456789.",
        ),
        # 6 decimals would read the other way from the verdict.
        (
            1.37e-6,
            0.0000012,
            "$0.000001",
            "✗ Over budget: estimate $0.0000014 exceeds max_cost_usd $0.0000012.",
        ),
        (
            1.7e-6,
            0.0000018,
            "$0.000002",
            "✓ Within budget: estimate $0.0000017 ≤ max_cost_usd $0.0000018.",
        ),
        # Even the budget's decimals would show the same figure: exact.
        (
            1.0000001,
            1,
            "$1.000000",
            "✗ Over budget: estimate $1.0000001 exceeds max_cost_usd $1.000000.",
        ),
        (
            0.30000000000000004,
            0.3,
            "$0.300000",
            (
                "✗ Over budget: estimate $0.30000000000000004 exceeds max_cost_usd"
                " $0.300000."
            ),
        ),
        # No trailing zeros past 6 decimals, and an integer budget exactly.
        (
            0.5,
            0.1234567,
            "$0.500000",
            "✗ Over budget: estimate $0.500000 exceeds max_cost_usd $0.1234567.",
        ),
        (
            0.5,
            2**53 + 1,
            "$0.500000",
            (
                "✓ Within budget: estimate $0.500000 ≤ max_cost_usd"
                " $9007199254740993.000000."
            ),
        ),
    ],
)
def test_estimate_never_rounds_a_tiny_cost_or_budget_to_zero(total, budget, row, line):
    out = _rendered(reporter.render_estimate, _tiny_estimate(total, budget))
    [table_row] = [x for x in out.splitlines() if "m/tiny" in x]
    assert row in table_row
    assert f"Estimated total cost: {row}" in out
    assert line in out


def test_estimate_rows_and_judge_cost_never_round_a_paid_amount_to_zero():
    est = {
        "rows": [
            _estimate_row("m/a", 1e-7, judge_cost=None),
            _estimate_row("m/b", None, judge_cost=1e-7),
            _estimate_row("m/c", 1e-7, judge_cost=1e-7),
        ],
        "total_cost": 4e-7,
        "judge_cost": 2e-7,
        "missing_pricing": [],
        "over_output_limit": [],
        "max_cost_usd": None,
        "over_budget": False,
    }
    out = _rendered(reporter.render_estimate, est)
    assert "$0.000000" not in out
    assert "<$0.000001 + judge ?" in out and "? + judge <$0.000001" in out
    est["rows"] = est["rows"][2:]  # every judge priced: the judge line shows
    out = _rendered(reporter.render_estimate, est)
    assert "Judge cost (llm_judge cases): <$0.000001" in out


# ── combos with nothing scored, and the results table's layout ──────────────


def _all_errors(model="m/dead", prompt_id="v1", score=None):
    """A combo whose every case hit a pipeline error (``score`` ``0.0``: an
    old record from before such a combo got no score)."""
    return {
        "model": model,
        "prompt_id": prompt_id,
        "success": 0,
        "scored": 0,
        "errors": 2,
        "total": 2,
        "score": score,
        "total_prompt_tokens": 0,
        "total_completion_tokens": 0,
        "total_cost": 0.0,
        "test_cases": [
            {
                "id": f"c{i}",
                "tags": ["easy"],
                "evaluation": "exact_match",
                "status": "api_error",
                "match_result": False,
                "match_score": None,
                "total_cost": 0.0,
            }
            for i in range(2)
        ],
    }


@pytest.mark.parametrize("score", [None, 0.0])  # 0.0: an old record
def test_a_combo_with_nothing_scored_shows_no_score(tmp_path, monkeypatch, score):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = [*_results(), _all_errors(score=score)]
    out = write({"name": "E"}, results, "ts")
    md = Path(out["markdown"]).read_text()
    assert "| m/dead | v1 | — | — | 0/0 | 2 |" in md
    assert "| m/dead | v1 | 0.0% |" not in md
    data = {"benchmark": "E", "run_id": "ts_e", "results": results}
    table = _rendered(reporter._print_table, data)
    [row] = [line for line in table.splitlines() if "m/dead" in line]
    assert "│ — │" in " ".join(row.split()) and "0.0%" not in row
    assert json.loads(Path(out["json"]).read_text())["results"][1]["score"] == score


@pytest.mark.parametrize(
    "cost, text, column",
    [(1e-7, "<$0.000001", "<$0.000001"), (-0.0, "$0.0000", "$0.000000")],
)
def test_best_value_line_shows_a_tiny_cost_as_paid(
    tmp_path, monkeypatch, capsys, cost, text, column
):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    [combo] = _results()
    cases = [{**tc, "total_cost": cost} for tc in combo["test_cases"]]
    combo = {**combo, "total_cost": cost, "test_cases": cases}
    out = write({"name": "Tiny"}, [combo], "ts")
    md = Path(out["markdown"]).read_text()
    assert f"- **Best value:** m/cheap / v1 (50.0% · {text})" in md
    printed = capsys.readouterr().out
    assert f"Best value   : m/cheap / v1 (50.0% · {text}/run)" in printed
    # The results table, the Markdown summary and per-case rows agree with it.
    [row] = [line for line in printed.splitlines() if "m/cheap" in line and "│" in line]
    assert f" {column} " in row
    assert f"| 10 | 5 | {column} |" in md
    assert f"| exact_match | True | 1.0000 | {column} |" in md


@pytest.mark.parametrize(
    "cost, text",
    [
        (0, "$0.000000"),
        (0.0, "$0.000000"),
        (-0.0, "$0.000000"),
        (1e-7, "<$0.000001"),
        (4.99e-7, "<$0.000001"),
        (5.0000001e-7, "$0.000001"),
        (1e-6, "$0.000001"),
        (4.9e-5, "$0.000049"),
        (0.0012345, "$0.001234"),
        (2.5, "$2.500000"),
    ],
)
def test_fmt_usd_never_shows_a_paid_cost_as_free(cost, text):
    assert reporter.fmt_usd(cost) == text


def test_nothing_scored_gives_no_recommendation(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = [_all_errors(prompt_id="v1"), _all_errors(prompt_id="v2")]
    out = write({"name": "Dead"}, results, "ts")
    printed = capsys.readouterr().out
    md = Path(out["markdown"]).read_text()
    for text in (printed, md):
        assert "No recommendation: no case could be scored." in text
        assert "Best quality" not in text and "Best value" not in text
        assert "best combo" not in text.lower()
        assert "4 pipeline error(s)" in text
    assert out["passed"] is False


def test_report_from_an_old_record_with_an_unscored_combo(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    record = {
        "run_id": "2026-01-01_000000_old",
        "benchmark": "Old",
        "timestamp": "2026-01-01_000000",
        "results": [_all_errors(score=0.0)],
    }
    md = Path(reporter.write_from_record(record)).read_text()
    assert "| m/dead | v1 | — |" in md
    assert "No recommendation: no case could be scored." in md


def _wide_results():
    def combo(model, prompt_id, success, scored, tokens, cost):
        return {
            "model": model,
            "prompt_id": prompt_id,
            "success": success,
            "scored": scored,
            "errors": 1,
            "total": scored + 1,
            "score": success / scored * 100,
            "total_prompt_tokens": tokens[0],
            "total_completion_tokens": tokens[1],
            "total_cost": cost,
            "latency_p50_s": 12.345,
            "test_cases": [
                {
                    "id": f"c{i}",
                    "match_result": i < success,
                    "match_score": float(i < success),
                    "total_cost": 0.0,
                }
                for i in range(scored)
            ],
        }

    return {
        "benchmark": "Customer support classification",
        "run_id": "2026-12-03_101010_customer-support-classification",
        "results": [
            combo(
                "nvidia/nemotron-3-ultra-550b-a55b:free",
                "v1",
                5,
                5,
                (3540, 2148),
                0.0,
            ),
            combo("mistralai/mistral-small-2603", "v2", 12, 18, (9354, 4214), 0.0123),
        ],
    }


@pytest.mark.parametrize("width", [80, 100, 120, 200])
def test_results_table_never_splits_a_number(width):
    from rich.console import Console

    console = Console(record=True, width=width, markup=False, emoji=False)
    reporter._print_table(_wide_results(), console)
    lines = console.export_text().splitlines()
    text = "\n".join(lines)
    assert all(len(line) <= width for line in lines)
    for value in (
        "3540/2148",
        "9354/4214",
        "$0.000000",
        "$0.012300",
        "100.0%",
        "(57–100",
        "66.7%",
        "(44–84",
        "12/18",
        "12.35 s",
    ):
        assert value in text, (width, value)
    # Model ids fold, never cut with "…".
    assert "…" not in text
    flat = "".join(
        cell.strip() for line in lines for cell in line.split("│")[1:2] if cell
    )
    assert "nvidia/nemotron-3-ultra-550b-a55b:free" in flat


def test_results_table_keeps_one_line_headers_when_they_fit():
    out = _rendered(reporter._print_table, _wide_results())  # 200 columns
    assert "Score (95% CI)" in out and "Pass/Scored" in out
    assert "100.0% (57–100)" in out
    assert "┃ Model " in out and "┃ Prompt " in out


def test_comparison_notes_pipeline_error_counts():
    row = {
        "model": "m/x",
        "prompt_id": "v1",
        "score_delta": 50.0,
        "cost_delta": 0.0,
        "present_in": "both",
        "errors_a": 0,
        "errors_b": 3,
    }
    out = _rendered(
        reporter.render_comparison,
        {"run_a": "a", "run_b": "b", "rows": [row], "verdict": "v"},
    )
    assert "pipeline errors 0 → 3" in out


@pytest.mark.parametrize(
    "row, note, style",
    [
        (
            {"errors_a": 0, "errors_b": 3, "score_delta": 50.0},
            "pipeline errors 0 → 3",
            "yellow",
        ),
        (
            {"errors_a": 2, "errors_b": 2, "score_delta": 50.0},
            "pipeline errors 2 → 2",
            "green",
        ),
        ({"errors_a": 0, "errors_b": 0, "score_delta": -9.0}, "", "red"),
        ({"errors_a": 0, "errors_b": 0, "score_delta": 0.0}, "", None),
        ({"present_in": "a_only", "errors_a": 2, "errors_b": None}, "only in A", None),
        ({"present_in": "b_only", "errors_a": None, "errors_b": 1}, "only in B", None),
    ],
)
def test_comparison_row_note_and_style(row, note, style):
    row = {"present_in": "both", "score_delta": None, **row}
    assert reporter._comparison_note_and_style(row) == (note, style)


def test_the_tag_table_only_shows_with_tags(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = {"name": "Tags", "inference": {"temperature": 0, "max_tokens": 50}}
    write(config, _results(), "a")
    assert "QUALITY BY TAG" in capsys.readouterr().out
    untagged = _results()
    for case in untagged[0]["test_cases"]:
        del case["tags"]
    write(config, untagged, "b")
    assert "QUALITY BY TAG" not in capsys.readouterr().out
    md = (tmp_path / "b_tags.md").read_text()
    assert "Quality by tag" not in md
    assert "## Recommendation" in md
    assert "Quality by tag" in (tmp_path / "a_tags.md").read_text()


def _judged_results():
    results = _results()
    results[0]["test_cases"][1]["evaluation"] = "llm_judge"
    return results


def _header(md: str) -> str:
    return md.split("## Summary")[0]


@pytest.mark.parametrize(
    "evaluation, expected",
    [
        # The default pass mark applies: shown, never None.
        (
            {"judge_model": "j/model"},
            ["- **Judge model:** j/model", "- **Judge threshold:** 0.7"],
        ),
        (
            {"judge_model": "j/model", "judge_threshold": 0.85},
            ["- **Judge model:** j/model", "- **Judge threshold:** 0.85"],
        ),
    ],
)
def test_the_markdown_header_shows_the_judge_settings_in_force(
    tmp_path, monkeypatch, evaluation, expected
):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    config = {"name": "J", "evaluation": evaluation}
    out = write(config, _judged_results(), "ts")
    header = _header(Path(out["markdown"]).read_text())
    for line in expected:
        assert line + "\n" in header
    assert "None" not in header
    assert "- **CI gate:** none\n" in header
    assert "weighted_match" not in header
    data = json.loads(Path(out["json"]).read_text())
    assert data["judge_threshold"] == evaluation.get("judge_threshold", 0.7)


def test_the_markdown_header_omits_the_judge_when_no_case_is_judged(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    # A judge configured, but this run (e.g. `run --tag`) judged no case.
    config = {"name": "J", "evaluation": {"judge_model": "j/model"}}
    out = write(config, _results(), "ts")
    header = _header(Path(out["markdown"]).read_text())
    assert "Judge" not in header and "None" not in header
    assert json.loads(Path(out["json"]).read_text())["judge_threshold"] is None


def test_the_markdown_header_names_the_weighted_match_threshold(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = _judged_results()
    results[0]["test_cases"][0]["evaluation"] = "weighted_match"
    config = {
        "name": "W",
        "evaluation": {
            "judge_model": "j/model",
            "judge_threshold": 0.6,
            "quality_threshold": 0.8,
        },
        "quality_threshold": 75,
    }
    out = write(config, results, "ts")
    header = _header(Path(out["markdown"]).read_text())
    assert "- **Judge threshold:** 0.6\n" in header
    assert "- **Per-case threshold (weighted_match):** 0.8\n" in header
    assert "- **CI gate (quality_threshold):** 75\n" in header


@pytest.mark.parametrize(
    "gate, shown", [(99.99995, "99.99995"), (80, "80"), (80.0, "80"), (0.825, "0.825")]
)
def test_the_markdown_header_shows_the_gate_as_written(
    tmp_path, monkeypatch, gate, shown
):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    out = write({"name": "G", "quality_threshold": gate}, _results(), "ts")
    header = _header(Path(out["markdown"]).read_text())
    assert f"- **CI gate (quality_threshold):** {shown}\n" in header


@pytest.mark.parametrize(
    "record_threshold, modes, expected",
    [
        # Neither threshold was set: the judge's default applied.
        (None, ("exact_match", "llm_judge"), "- **Judge threshold:** 0.7\n"),
        # Either of the two: an older record doesn't say which.
        (0.8, ("exact_match", "llm_judge"), "- **Per-case threshold:** 0.8\n"),
        (0.8, ("weighted_match", "exact_match"), "(weighted_match):** 0.8\n"),
        # Neither a judged nor a weighted_match case: no threshold applied.
        (0.8, ("exact_match", "contains"), "- **Max tokens:** 100\n"),
    ],
)
def test_the_header_of_a_record_without_judge_threshold(
    tmp_path, monkeypatch, record_threshold, modes, expected
):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = _results()
    for case, mode in zip(results[0]["test_cases"], modes):
        case["evaluation"] = mode
    record = {
        "run_id": "2025-01-01_000000_old",
        "benchmark": "Old",
        "timestamp": "2025-01-01_000000",
        "judge_model": "j/model",
        "temperature": 0,
        "max_tokens": 100,
        "quality_threshold": record_threshold,
        "results": results,
    }
    header = _header(Path(reporter.write_from_record(record)).read_text())
    assert expected in header
    assert "None" not in header
    assert "- **CI gate:** none\n" in header
    if "llm_judge" not in modes and "weighted_match" not in modes:
        assert "threshold" not in header.lower()


@pytest.mark.parametrize("old", [False, True])
def test_report_regenerates_the_markdown_of_the_run(tmp_path, monkeypatch, old):
    from evalblink.compare import load_record

    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    results = _judged_results()
    results.append({**_judged_results()[0], "model": "m/other"})
    config = {
        "name": "Gated",
        "inference": {"temperature": 0, "max_tokens": 50},
        "evaluation": {"judge_model": "j/model"},
        "quality_threshold": 40,
        "gate": {"model": "m/other", "prompt": "v1"},
    }
    out = write(config, results, "2026-01-01_000000")
    md = Path(out["markdown"])
    original = md.read_text()
    assert (
        "- **CI gate (quality_threshold):** 40 (gate: model m/other, prompt v1)\n"
        in original
    )
    record = load_record(out["json"])
    if old:  # a record from before `judge_threshold` was saved
        del record["judge_threshold"]
    md.unlink()
    assert Path(reporter.write_from_record(record)) == md
    assert md.read_text() == original


def test_report_of_a_record_from_before_gates_has_no_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    record = {
        "run_id": "2025-01-01_000000_old",
        "benchmark": "Old",
        "timestamp": "2025-01-01_000000",
        "results": _results(),
        "insights": {"best_quality": None},  # no quality_threshold, no gate
    }
    md = Path(reporter.write_from_record(record)).read_text()
    assert "- **CI gate:** none\n" in md
    assert "None" not in md


@pytest.mark.parametrize(
    "delta, text",
    [
        (0.0, "stable"),
        (-0.0, "stable"),
        (4.99e-7, "stable"),
        (-4.99e-7, "stable"),
        (9.9e-7, "stable"),
        (-9.9e-7, "stable"),
        (1e-6, "+0.000001 ↑"),
        (-1e-6, "-0.000001 ↓"),
        (4.3e-5, "+0.000043 ↑"),
        (-4.1e-5, "-0.000041 ↓"),
        (4.9e-5, "+0.000049 ↑"),
        (-4.9e-5, "-0.000049 ↓"),
        (5e-5, "+0.0001 ↑"),  # reads as 0.0001 at 4 decimals: kept
        (-5e-5, "-0.0001 ↓"),
        (1e-4, "+0.0001 ↑"),
        (-1e-4, "-0.0001 ↓"),
        (0.0002, "+0.0002 ↑"),
        (0.12345, "+0.1235 ↑"),
        (None, "—"),
    ],
)
def test_cost_delta_never_reads_zero_with_an_arrow(delta, text):
    assert reporter._fmt_cost_delta(delta) == text


@pytest.mark.parametrize(
    "cost, text",
    [
        (0, "$0.0000"),
        (0.0, "$0.0000"),
        (-0.0, "$0.0000"),  # not "$-0.0000"
        (1e-7, "<$0.000001"),
        (4.99e-7, "<$0.000001"),  # 6 decimals would read $0.000000: free
        (5e-7, "<$0.000001"),  # 4.99…e-7 in binary
        (1e-6, "$0.000001"),
        (3.4e-5, "$0.000034"),
        (4.9e-5, "$0.000049"),
        (5e-5, "$0.0001"),
        (1e-4, "$0.0001"),
        (0.0008, "$0.0008"),
    ],
)
def test_best_value_cost_never_reads_zero_for_a_paid_run(cost, text):
    assert reporter._fmt_cost(cost) == text


def test_comparison_title_without_run_ids():
    out = _rendered(
        reporter.render_comparison,
        {"run_a": None, "run_b": None, "rows": [], "verdict": "v"},
    )
    assert "None" not in out and "DELTA: run A → run B" in out


def test_pipes_in_ids_and_tags_stay_in_their_cell(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "RESULTS_DIR", str(tmp_path))
    [combo] = _results()[:1]
    combo.update(model="m|x", prompt_id="v|1")
    combo["test_cases"] = [
        {
            "id": "a|b",
            "evaluation": "exact_match",
            "match_score": 1.0,
            "match_result": True,
            "total_cost": 0.0,
            "tags": ["t|u"],
        }
    ]
    config = {"name": "X", "inference": {"temperature": 0, "max_tokens": 50}}
    write(config, [combo], "2026-01-01_000000")
    [path] = tmp_path.glob("*.md")
    rows = [x for x in path.read_text().splitlines() if x.startswith("|")]
    for escaped in ("m\\|x", "v\\|1", "a\\|b", "t\\|u"):
        assert any(escaped in row for row in rows), escaped
    width = None
    for row in rows:  # every row of a table has its header's number of cells
        cells = row.replace("\\|", "").count("|")
        if set(row) <= set("| -"):
            assert cells == width
        width = cells


@pytest.mark.parametrize(
    "spent, unknown, shown",
    [(0.003, False, "$0.003000"), (0.003, True, "$0.003000 + ?"), (0, True, "unknown")],
)
def test_the_cache_line_never_shows_an_unknown_cost_as_free(spent, unknown, shown):
    use = {"replies": 5, "cached": 4, "spent": spent, "spent_unknown": unknown}
    line = reporter._cache_text({"cache": use})
    assert line.startswith("4 of 5 replies came from the cache")
    assert f"This run spent {shown}. For fresh replies" in line
    assert reporter._cache_text({"cache": {**use, "cached": 0}}) is None
