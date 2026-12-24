"""All output for a benchmark run: terminal table, JSON, Markdown.

This module makes no decisions — it only formats and writes the raw results it
is handed. ``write`` is the single entry point.
"""

from __future__ import annotations

import json
import os
import re
from decimal import Decimal

from rich.cells import cell_len
from rich.console import Console
from rich.table import Table

from . import analysis, providers
from . import labels as label_scores
from .compare import CHANGED_TRANSITIONS
from .openrouter import is_number
from .schemas import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    ERROR_LABELS,
    SCHEMA_VERSION,
    setting,
)

RESULTS_DIR = "results"

# The llm_judge pass mark when `evaluation.judge_threshold` is unset
# (evaluator.evaluate_llm_judge's default).
DEFAULT_JUDGE_THRESHOLD = 0.70


def make_console(stderr: bool = False) -> Console:
    """The console for all terminal output.

    Markup and emoji codes are off: nearly everything printed (benchmark name,
    model / prompt / test-case ids, tags, error messages, model output) is user-
    or model-supplied, and Rich would otherwise crash on a stray ``[/x]`` or
    silently swallow ``[bold]``. Style whole lines with ``style=`` instead.
    """
    return Console(markup=False, emoji=False, stderr=stderr)


def _combo_label(combo) -> str:
    return f"{combo['model']} / {combo['prompt_id']}"


def _fmt_score(combo) -> str:
    """``86.0%``, or ``—`` for a combo with nothing scored (no score, not 0)."""
    score = analysis.combo_score(combo)
    return "—" if score is None else f"{score:.1f}%"


def _fmt_ci(combo) -> str:
    """The score's 95 % interval, ``86–99%``, or ``—`` with nothing scored."""
    interval = analysis.score_interval(combo)
    if interval is None:
        return "—"
    return f"{interval[0]:.0f}–{interval[1]:.0f}%"


def _fmt_seconds(value) -> str:
    return "—" if value is None else f"{value:.2f} s"


def _latency(combo, key) -> float | None:
    """A combo's latency statistic: stored, else computed from its cases."""
    value = combo.get(key)
    if value is None:
        value = analysis.latency_stats(combo.get("test_cases") or [])[key]
    return value


def _fmt_dollars(value, sign: str = "") -> str:
    """A dollar amount to 4 decimals, or 6 when 4 would read as zero."""
    value += 0.0  # -0.0 → 0.0: no "-0.0000"
    text = f"{value:{sign}.4f}"
    if value and float(text) == 0:
        text = f"{value:{sign}.6f}"
    return text


def _fmt_cost(value) -> str:
    """A combo's cost: ``$0.0012``, ``$0.000034``, or ``<$0.000001`` for a paid
    run that even 6 decimals would show as free."""
    text = _fmt_dollars(value)
    return "<$0.000001" if value and float(text) == 0 else f"${text}"


def fmt_parts(parts) -> str:
    """A weighted_match case's parts: ``use_case 1.00 · percent 0.50 ·
    order 0.00``, or why there are none."""
    if not isinstance(parts, dict):
        return "none: the reply isn't a JSON list of {use_case, percent, order} rows"
    return " · ".join(
        f"{name} {value:.2f}" for name, value in parts.items() if is_number(value)
    )


def fmt_usd(value) -> str:
    """A cost to 6 decimals (results table, Markdown, ``-v``, ``history``), or
    ``<$0.000001`` for a paid amount that 6 decimals would show as free."""
    text = f"${value + 0.0:.6f}"
    return "<$0.000001" if value and text == "$0.000000" else text


def fmt_total(entry) -> str:
    """The cost of a combo, a case or a run: ``unknown`` when no price covers
    it, or the known part and a ``?`` (``$0.000420 + ?``)."""
    if not entry.get("cost_unknown"):
        return fmt_usd(entry["total_cost"])
    known = entry["total_cost"]
    return f"{fmt_usd(known)} + ?" if known else "unknown"


def _cache_text(summary) -> str | None:
    """What the run read from the cache, when it did: its costs and latencies
    are then those of the first fetch, and its replies may be old."""
    use = (summary or {}).get("cache")
    if not use or not use["cached"]:
        return None
    spent = fmt_total(
        {"total_cost": use["spent"], "cost_unknown": use["spent_unknown"]}
    )
    return (
        f"{use['cached']} of {use['replies']} replies came from the cache, with the"
        f" cost and latency of their first fetch. This run spent {spent}."
        " For fresh replies: --no-cache."
    )


def _tag_flag(row) -> str:
    """A tag row's last cell: a warning, or why a low score isn't one."""
    return "⚠️" if row["warn"] else "few cases" if row["few"] else ""


def _value_text(summary, per: str = "") -> str:
    """The best-value pick, or why there is none; says when combos without a
    known cost were left out of it."""
    value = summary["best_value"]
    if value is None:
        return "none — no scored combo has a known cost"
    cost = _fmt_cost(value["total_cost"])
    left_out = " — among combos with a known cost" if summary["cost_unknown"] else ""
    return f"{_combo_label(value)} ({_fmt_score(value)} · {cost}{per}){left_out}"


def _fmt_number(value) -> str:
    """A threshold as written: ``0.7``, ``80``, ``0.825``, ``99.99995``."""
    return f"{value:.15g}"


def _text(value) -> str:
    """A record field for display: ``—`` when it is missing."""
    return "—" if value is None else str(value)


# A confusion matrix wider than this many labels is listed, not drawn.
_MATRIX_MAX_LABELS = 12
_NOT_A_LABEL = "not a label"


def _fmt_rate(value) -> str:
    """A 0-1 rate as a whole percentage, ``—`` when undefined."""
    return "—" if value is None else f"{value * 100:.0f}%"


def _md_cell(text) -> str:
    """Free text (a label, an id, a tag) safe inside a Markdown table cell."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def _instead(entry, label) -> str:
    """What was most often given instead of ``label``: ``refund (3)``,
    ``not a label (2)`` or, for several labels per case, ``nothing (2)``."""
    for c in entry["confusions"]:
        if c["expected"] == label:
            return f"{_given_instead(c)} ({c['count']})"
    return "—"


def _given_instead(confusion) -> str:
    """A confusion's reply: the label given, ``not a label`` or ``nothing``.
    Records from before ``not_a_label`` read ``None`` as single fields did."""
    if confusion["predicted"]:
        return confusion["predicted"]
    return _NOT_A_LABEL if confusion.get("not_a_label", True) else "nothing"


def _label_title(entry) -> str:
    """``LABELS`` for an exact_match label, ``LABELS: use_case`` for a field."""
    return "LABELS" if entry["field"] is None else f"LABELS: {entry['field']}"


def _repeated(entry) -> bool:
    """Whether some test case gave several scored replies (``repeats``)."""
    return entry.get("replies", entry["cases"]) > entry["cases"]


def _labels_line(entry) -> str:
    """The field's headline figures, in one line."""
    count = len(entry["labels"])
    n = f"{entry['cases']} case(s)"
    if _repeated(entry):
        n += f" ({entry['replies']} replies)"
    if entry["kind"] == "multi":
        return (
            f"Micro F1 {_fmt_rate(entry['micro_f1'])} · macro F1"
            f" {_fmt_rate(entry['macro_f1'])} over {n}, {count} labels ·"
            f" exact label set {_fmt_rate(entry['exact_sets'])} · labels per case:"
            f" {entry['avg_expected']:.1f} expected, {entry['avg_given']:.1f} given"
        )
    other = entry["other"]
    tail = (
        f" · {other} repl{'y was' if other == 1 else 'ies were'} not a label"
        if other
        else ""
    )
    return (
        f"Macro F1 {_fmt_rate(entry['macro_f1'])} · accuracy"
        f" {_fmt_rate(entry['accuracy'])} over {n}, {count} labels{tail}"
    )


def _label_markdown(entry) -> list:
    """A combo's label section for one field: headline, what to fix first,
    per-label scores, then the confusions."""
    title = "Labels" if entry["field"] is None else f"Labels — `{entry['field']}`"
    lines = ["", f"### {title}", "", _labels_line(entry) + "."]
    if entry["findings"]:
        lines += ["", "**To fix first**", ""]
        lines += [f"{i}. {text}" for i, text in enumerate(entry["findings"], 1)]
    given = "Given (replies)" if _repeated(entry) else "Given"
    lines += [
        "",
        (
            f"| Label | Cases | {given} | Precision | Recall | F1 | Most often given"
            " instead |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in entry["labels"]:
        lines.append(
            f"| {_md_cell(row['label'])} | {_label_cases(row)} | {row['predicted']} |"
            f" {_fmt_rate(row['precision'])} | {_fmt_rate(row['recall'])} |"
            f" {_fmt_rate(row['f1'])} |"
            f" {_md_cell(_instead(entry, row['label']))} |"
        )
    lines += [
        "",
        (
            "*Precision*: when the model gives the label, how often it is right."
            " *Recall*: of the cases expecting it, how many get it. *F1*: both"
            " together."
            + (
                " With repeats, each reply counts once in the rates and the"
                " counts below; *Cases* counts test cases."
                if _repeated(entry)
                else ""
            )
        ),
    ]
    if entry["kind"] == "multi":
        if entry["confusions"]:
            lines += [
                "",
                "Labels missed, and what the same reply gave instead:",
                "",
            ]
            lines += [
                f"- {_md_cell(c['expected'])} → {_md_cell(_given_instead(c))}:"
                f" {c['count']}"
                for c in entry["confusions"]
            ]
        if entry["extras"]:
            lines += ["", "Labels given on top of all the right ones:", ""]
            lines += [
                f"- {_md_cell(x['label'])}: {x['count']}" for x in entry["extras"]
            ]
        return lines
    names = [row["label"] for row in entry["labels"]]
    if len(names) > _MATRIX_MAX_LABELS:
        if entry["confusions"]:
            lines += ["", "Confusions (expected → reply):", ""]
            lines += [
                f"- {_md_cell(c['expected'])} →"
                f" {_md_cell(_given_instead(c))}: {c['count']}"
                for c in entry["confusions"]
            ]
        return lines
    columns = names + ([_NOT_A_LABEL] if entry["other"] else [])
    lines += [
        "",
        "Confusion matrix (rows: expected label, columns: the reply):",
        "",
        "| Expected | " + " | ".join(_md_cell(c) for c in columns) + " |",
        "| --- |" + " --- |" * len(columns),
    ]
    for name, row in zip(names, entry["matrix"]):
        cells = row[: len(columns)]
        lines.append(
            f"| {_md_cell(name)} | " + " | ".join(str(n) for n in cells) + " |"
        )
    return lines


def _label_cases(row) -> int:
    """A label's test cases (``support`` in records from before ``cases``)."""
    return row.get("cases", row["support"])


def _markdown_pointer(entry) -> str:
    """Where the Markdown report has more than the terminal: the confusion
    matrix (single, up to ``_MATRIX_MAX_LABELS`` labels), else the list of
    confusions when there are any (and a multi field's extras)."""
    if entry["kind"] == "single" and len(entry["labels"]) <= _MATRIX_MAX_LABELS:
        return " Confusion matrix: the Markdown report."
    if entry["confusions"]:
        return " Every confusion: the Markdown report."
    if entry.get("extras"):
        return " Labels given on top of the right ones: the Markdown report."
    return ""


def _print_labels(entry, top, console: Console, report: bool = True) -> None:
    """The best combo's per-label scores for one field, then what to fix.
    ``report``: a Markdown report was written, so point to its full detail."""
    table = Table(title=f"{_label_title(entry)} — best combo ({_combo_label(top)})")
    table.add_column("Label", overflow="fold")
    for header in ("Cases", "Precision", "Recall", "F1"):
        table.add_column(header, justify="right", overflow="fold")
    table.add_column("Most often given instead", overflow="fold")
    for row in entry["labels"]:
        weak = row["f1"] is not None and row["f1"] * 100 < analysis.WARN_THRESHOLD
        table.add_row(
            row["label"],
            str(_label_cases(row)),
            _fmt_rate(row["precision"]),
            _fmt_rate(row["recall"]),
            _fmt_rate(row["f1"]),
            _instead(entry, row["label"]),
            style="yellow" if weak else None,
        )
    console.print(table)
    where = ""
    if report:
        where = _markdown_pointer(entry)
    console.print(_labels_line(entry) + "." + where, style="dim")
    if entry["findings"]:
        console.print("TO FIX FIRST", style="bold")
        for i, text in enumerate(entry["findings"], 1):
            console.print(f"{i}. {text}")


def _modes(results) -> set:
    """The evaluation modes the run's cases used."""
    return {
        tc.get("evaluation")
        for combo in results
        for tc in combo.get("test_cases") or []
        if isinstance(tc, dict)
    }


def _stored_gate(gate) -> dict | None:
    """A record's ``insights.gate`` (the config's ``gate``), or ``None``."""
    if not isinstance(gate, dict):
        return None
    kept = {k: gate[k] for k in ("model", "prompt") if isinstance(gate.get(k), str)}
    return kept or None


def _settings_lines(data) -> list:
    """The Markdown header's run settings: only those that applied to the run."""
    modes = _modes(data["results"])
    judged = "llm_judge" in modes
    lines = []
    if judged and isinstance(data.get("judge_model"), str):
        lines.append(f"- **Judge model:** {data['judge_model']}")
    for label, key in (("Temperature", "temperature"), ("Max tokens", "max_tokens")):
        if data.get(key) is not None:
            lines.append(f"- **{label}:** {data[key]}")
    # `quality_threshold` is evaluation.quality_threshold, else judge_threshold.
    threshold = data.get("quality_threshold")
    recorded = "judge_threshold" in data  # in records since 0.2.1
    judge = data.get("judge_threshold")
    if not recorded and threshold is None:  # an older record: neither was set
        judge = DEFAULT_JUDGE_THRESHOLD
    if judged and is_number(judge):
        lines.append(f"- **Judge threshold:** {_fmt_number(judge)}")
    if "weighted_match" in modes and is_number(threshold):
        lines.append(
            f"- **Per-case threshold (weighted_match):** {_fmt_number(threshold)}"
        )
    elif not recorded and judged and is_number(threshold):
        # An older record doesn't say which of the two thresholds this is
        # (without a judged or weighted_match case, neither applied).
        lines.append(f"- **Per-case threshold:** {_fmt_number(threshold)}")
    insights = data.get("insights") or {}
    gate = insights.get("quality_threshold")
    if is_number(gate):
        scope = _stored_gate(insights.get("gate"))
        named = ", ".join(f"{k} {v}" for k, v in (scope or {}).items())
        lines.append(
            f"- **CI gate (quality_threshold):** {_fmt_number(gate)}"
            + (f" (gate: {named})" if named else "")
        )
    else:
        lines.append("- **CI gate:** none")
    return lines


def _slugify(name: str) -> str:
    """Filename-safe slug: lowercase, non-alphanumeric runs → single hyphen.

    Capped at 60 chars so any name yields a writable path; a name with no ASCII
    alphanumerics (e.g. all punctuation or non-Latin script) falls back to
    ``benchmark``.
    """
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower())[:60].strip("-")
    return slug or "benchmark"


def _build_data(config, results, timestamp) -> dict:
    """The canonical run record — the exact shape persisted as JSON."""
    benchmark_name = config["name"]
    inference = config.get("inference") or {}
    evaluation = config.get("evaluation") or {}
    run_id = f"{timestamp}_{_slugify(benchmark_name)}"
    judge_threshold = evaluation.get("judge_threshold")
    if judge_threshold is None:
        judge_threshold = DEFAULT_JUDGE_THRESHOLD
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "benchmark": config["name"],
        "judge_model": evaluation.get("judge_model"),
        "temperature": setting(inference, "temperature", DEFAULT_TEMPERATURE),
        "max_tokens": setting(inference, "max_tokens", DEFAULT_MAX_TOKENS),
        "quality_threshold": evaluation.get(
            "quality_threshold", evaluation.get("judge_threshold")
        ),
        # The llm_judge pass mark in force; None when no case was judged.
        "judge_threshold": judge_threshold if "llm_judge" in _modes(results) else None,
        "timestamp": timestamp,
        # `run --model/--prompt/--tag/--limit`, so `compare` pairs like with like.
        "filters": config.get("_filters"),
        **run_inputs(config),
        "results": results,
    }


# A test case's inputs kept in the record (its expected output is in each result).
CASE_INPUTS = ("variables", "criteria", "reference", "scorer")


def run_inputs(config) -> dict:
    """What a run sent and checked against, for ``advanced-reco``: the prompts
    that ran (``id``, ``template``, ``system``), the global ``variables``, and
    each test case's own inputs (``id`` plus its ``CASE_INPUTS``)."""
    return {
        "prompts": [
            {k: p[k] for k in ("id", "template", "system") if p.get(k) is not None}
            for p in config.get("prompts") or []
        ],
        "variables": config.get("variables") or {},
        "test_cases": [
            {
                "id": tc["id"],
                **{k: tc[k] for k in CASE_INPUTS if tc.get(k) is not None},
            }
            for tc in config.get("test_cases") or []
        ],
    }


def _write_json(data) -> str:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    file_path = f"{RESULTS_DIR}/{data['run_id']}.json"
    # default=str: YAML can hand us dates/timestamps (e.g. an unquoted
    # 2024-01-01 in expected_output) that json can't encode natively.
    # Serialize first so a failure never leaves a truncated file behind.
    text = json.dumps(data, indent=4, default=str)
    with open(file_path, "w") as f:
        f.write(text)
    return file_path


def _write_markdown(data) -> str:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    file_path = f"{RESULTS_DIR}/{data['run_id']}.md"
    lines = [
        f"# {data['benchmark']}",
        "",
        f"- **Run ID:** {data['run_id']}",
        f"- **Timestamp:** {data['timestamp']}",
        *_settings_lines(data),
        "",
        "## Summary",
        "",
        (
            "| Model | Prompt | Score | 95% CI | Pass/Scored | Errors | Prompt tok |"
            " Completion tok | Cost | p50 latency | p95 latency |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for run in data["results"]:
        scored = run.get("scored", run["total"])
        errors = run.get("errors", 0)
        lines.append(
            f"| {_md_cell(run['model'])} | {_md_cell(run['prompt_id'])} | {_fmt_score(run)} | "
            f"{_fmt_ci(run)} | {run['success']}/{scored} | {errors} | "
            f"{run['total_prompt_tokens']} | {run['total_completion_tokens']} | "
            f"{fmt_total(run)} | "
            f"{_fmt_seconds(_latency(run, 'latency_p50_s'))} | "
            f"{_fmt_seconds(_latency(run, 'latency_p95_s'))} |"
        )
    cached = _cache_text(data.get("insights"))
    if cached:
        lines += ["", f"**From cache:** {cached}"]

    for run in data["results"]:
        lines += [
            "",
            f"## {run['model']} — prompt `{run['prompt_id']}`",
            "",
            "| Test case | Evaluation | Match | Score | Cost | Latency |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for tc in run["test_cases"]:
            if tc["match_score"] is None:
                # Unscored: the Score column says why; "False" would read as a fail.
                match, score = "—", ERROR_LABELS.get(tc.get("status"), "error")
            else:
                match = _text(tc.get("match_result"))
                score = f"{tc['match_score']:.4f}"
                if "parts" in tc:  # weighted_match: what the score is made of
                    score += f" ({fmt_parts(tc['parts'])})"
            latency = tc.get("latency_s")
            lines.append(
                f"| {_md_cell(analysis.case_label(tc))} | {_text(tc.get('evaluation'))} |"
                f" {match} | {score} |"
                f" {fmt_total(tc)} |"
                f" {_fmt_seconds(latency if isinstance(latency, (int, float)) else None)} |"
            )
        for entry in label_scores.metrics(run):
            lines += _label_markdown(entry)

    summary = data.get("insights")
    if summary and not summary["best_quality"]:
        lines += ["", "## Recommendation", "", f"- {_NO_PICK}"]
        if summary.get("errors"):
            lines.append(
                f"- ℹ️ **{summary['errors']} pipeline error(s)** excluded from scoring."
            )
    elif summary:
        top = summary["best_quality"]
        if summary["tag_breakdown"]:  # no tags: no empty table
            lines += [
                "",
                f"## Quality by tag — best combo ({_combo_label(top)})",
                "",
                "| Tag | Cases | Quality | Errors | |",
                "| --- | --- | --- | --- | --- |",
            ]
        for row in summary["tag_breakdown"]:
            quality = "—" if row["quality"] is None else f"{row['quality']:.0f}%"
            lines.append(
                f"| {_md_cell(row['tag'])} | {row['cases']} | {quality} | "
                f"{row['errors']} | {_tag_flag(row)} |"
            )
        lines += [
            "",
            "## Recommendation",
            "",
            (
                f"- **Best quality:** {_combo_label(top)} ({_fmt_score(top)},"
                f" 95% CI {_fmt_ci(top)})"
            ),
        ]
        if summary.get("within_noise"):
            lines.append(f"- **Within noise:** {_noise_text(summary)}")
        lines.append(f"- **Best value:** {_value_text(summary)}")
        if summary.get("fastest"):
            lines.append(f"- **Fastest:** {_fastest_text(summary['fastest'])}")
        if summary.get("flaky"):
            lines.append(f"- **Flaky:** {_flaky_text(summary)}")
        for tag in summary["warnings"]:
            lines.append(f"- ⚠️ **Warning:** `{tag}` quality is below 70%.")
        if summary.get("errors"):
            lines.append(
                f"- ℹ️ **{summary['errors']} pipeline error(s)** excluded from scoring."
            )

    # errors="replace": a lone surrogate in a name/id/output can't abort the write.
    with open(file_path, "w", encoding="utf-8", errors="replace") as f:
        f.write("\n".join(lines) + "\n")
    return file_path


# The results table's number columns: one-line headers, and the two-line ones
# of the compact layout an 80-column terminal gets.
_NUMBER_HEADERS = (
    "Score (95% CI)",
    "Pass/Scored",
    "Errors",
    "Tokens in/out",
    "Cost",
    "p50 latency",
)
_COMPACT_HEADERS = (
    "Score\n(95% CI)",
    "Pass/\nScored",
    "Errors",
    "Tokens\nin/out",
    "Cost",
    "p50\nlatency",
)
# A Model column narrower than this reads badly: switch to the compact layout.
_MIN_MODEL_WIDTH = 16
# Narrower than this, the compact layout's Model / Prompt column would be
# unreadable: let the numbers fold too.
_MIN_ID_WIDTH = 8
# Left + right padding of every column.
_PADDING = 2

_NO_PICK = "No recommendation: no case could be scored."


def _width(texts) -> int:
    """The widest line among ``texts`` (each may hold several lines)."""
    return max(cell_len(line) for text in texts for line in text.split("\n"))


def _table_width(widths) -> int:
    """A table's width for these content widths: padding and borders (one
    more than columns) added."""
    return sum(widths) + _PADDING * len(widths) + len(widths) + 1


def _results_table(data, width: int) -> Table:
    """The results table, laid out so no number is ever split across lines.

    Only the id columns may fold. When the one-line layout leaves the Model
    column too little room, model and prompt share a column and the headers and
    the score's interval go on two lines. Numbers fold only on a terminal too
    narrow for even that (better than ``rich`` cropping them silently).
    """
    numbers = []
    for run in data["results"]:
        scored = run.get("scored", run["total"])
        score, ci = _fmt_score(run), _fmt_ci(run).rstrip("%")
        numbers.append(
            [
                score if score == "—" else f"{score} ({ci})",
                f"{run['success']}/{scored}",
                str(run.get("errors", 0)),
                f"{run['total_prompt_tokens']}/{run['total_completion_tokens']}",
                fmt_total(run),
                _fmt_seconds(_latency(run, "latency_p50_s")),
            ]
        )
    columns = list(zip(*numbers)) or [()] * len(_NUMBER_HEADERS)
    models = [run["model"] for run in data["results"]]
    prompts = [run["prompt_id"] for run in data["results"]]
    one_line = [_width([h, *col]) for h, col in zip(_NUMBER_HEADERS, columns)]
    model_room = min(_width(["Model", *models]), _MIN_MODEL_WIDTH)
    compact = (
        _table_width([model_room, _width(["Prompt", *prompts]), *one_line]) > width
    )
    headers = _NUMBER_HEADERS
    if compact:
        headers = _COMPACT_HEADERS
        numbers = [[row[0].replace(" (", "\n(", 1), *row[1:]] for row in numbers]
        columns = list(zip(*numbers)) or [()] * len(headers)
        fixed = [_width([h, *col]) for h, col in zip(headers, columns)]
        no_wrap = _table_width([_MIN_ID_WIDTH, *fixed]) <= width
    else:
        no_wrap = True

    table = Table(title=f"{data['benchmark']} — {data['run_id']}")
    if compact:
        table.add_column("Model / Prompt", overflow="fold")
    else:
        table.add_column("Model", overflow="fold")
        table.add_column("Prompt", overflow="fold")
    for header in headers:
        table.add_column(header, justify="right", no_wrap=no_wrap, overflow="fold")
    for run, row in zip(data["results"], numbers):
        ids = [_combo_label(run)] if compact else [run["model"], run["prompt_id"]]
        table.add_row(*ids, *row)
    return table


def _print_table(data, console: Console) -> None:
    console.print(_results_table(data, console.width))


def _print_insights(summary, console: Console, report: bool = True) -> None:
    top = summary["best_quality"]
    if top is None:  # every case a pipeline error: nothing to rank
        console.print("\nRECOMMENDATION", style="bold")
        console.print(_NO_PICK)
        if summary.get("errors"):
            console.print(
                f"{summary['errors']} pipeline error(s) excluded from scoring.",
                style="dim",
            )
        return

    tags = Table(title=f"QUALITY BY TAG — best combo ({_combo_label(top)})")
    tags.add_column("Tag", overflow="fold")
    tags.add_column("Cases", justify="right", overflow="fold")
    tags.add_column("Quality", justify="right", overflow="fold")
    tags.add_column("Errors", justify="right", overflow="fold")
    tags.add_column("", justify="left", overflow="fold")
    for row in summary["tag_breakdown"]:
        style = "yellow" if row["warn"] else None
        quality = "—" if row["quality"] is None else f"{row['quality']:.0f}%"
        tags.add_row(
            row["tag"],
            str(row["cases"]),
            quality,
            str(row["errors"]),
            _tag_flag(row),
            style=style,
        )
    if summary["tag_breakdown"]:  # no tags: no empty table
        console.print(tags)
    for entry in summary.get("labels") or []:
        _print_labels(entry, top, console, report)

    console.print("\nRECOMMENDATION", style="bold")
    console.print(
        f"Best quality : {_combo_label(top)} ({_fmt_score(top)}, 95% CI {_fmt_ci(top)})"
    )
    if summary.get("within_noise"):
        console.print(f"Within noise : {_noise_text(summary)}", style="yellow")
    console.print(f"Best value   : {_value_text(summary, '/run')}")
    if summary.get("fastest"):
        console.print(f"Fastest      : {_fastest_text(summary['fastest'])}")
    if summary.get("flaky"):
        console.print(f"Flaky        : {_flaky_text(summary)}", style="yellow")
    if summary.get("errors"):
        console.print(
            f"{summary['errors']} pipeline error(s) excluded from scoring.",
            style="dim",
        )
    for tag in summary["warnings"]:
        console.print(f"⚠️  Warning  : {tag} quality is below 70%.", style="yellow")


# Why analysis.noise_test fell back to the unpaired test.
_UNPAIRED_WHY = (
    "fewer than 80% of the cases are scored in both, as many times,"
    " or those cases lean the other way from the scores"
)


def _fmt_p(p) -> str:
    """A test's p-value: ``p = 0.016``, ``p < 0.001``. Never rounded across
    ``analysis.NOISE_ALPHA``: near it, four decimals, and a p-value below it
    never reads as it (``p = 0.0496`` is real, ``p = 0.0501`` within noise,
    ``p = 0.0499`` for 0.04996)."""
    if p < 0.001:
        return "p < 0.001"
    alpha = analysis.NOISE_ALPHA
    if abs(p - alpha) >= 0.005:
        return f"p = {p:.3f}"
    shown = round(p, 4)
    shown = min(shown, alpha - 0.0001) if p < alpha else max(shown, alpha)
    return f"p = {shown:.4f}"


def _noise_text(summary) -> str:
    """The combos the best one can't be told apart from, and what to do."""
    tied = summary["within_noise"]
    names = ", ".join(f"{_combo_label(c)} ({c['score']:.1f}%)" for c in tied[:2])
    more = f" and {len(tied) - 2} more" if len(tied) > 2 else ""
    # Entries from before the paired test have no `paired` key: not unpaired.
    unpaired = sum(c.get("paired") is False for c in tied)
    note = (
        f" Unpaired test for {unpaired} of them: {_UNPAIRED_WHY}." if unpaired else ""
    )
    return (
        f"{names}{more} — not distinguishable from the best at 95%;"
        f" add test cases to separate them.{note}"
    )


def _fastest_text(combo) -> str:
    return (
        f"{_combo_label(combo)} (p50 {_fmt_seconds(analysis.latency_p50(combo))}"
        f" · {combo['score']:.1f}%)"
    )


def _flaky_text(summary) -> str:
    return (
        f"{summary['flaky']} case(s) passed on some repeats and failed on others"
        " — see `flaky` in the JSON."
    )


def write(config, results, timestamp) -> dict:
    """Render the terminal table + insights and write the JSON + Markdown files.

    Returns the written file paths and the CI/CD ``passed`` verdict.
    """
    data = _build_data(config, results, timestamp)
    # The CI gate is a top-level percentage (0-100), distinct from the per-case
    # `evaluation.quality_threshold`/`judge_threshold` (0-1) the scorers consume.
    summary = analysis.summarize(
        results, config.get("quality_threshold"), config.get("gate")
    )
    data["insights"] = summary
    # Two runs of one benchmark in the same second must not overwrite each other.
    base, n = data["run_id"], 2
    while os.path.exists(f"{RESULTS_DIR}/{data['run_id']}.json"):
        data["run_id"], n = f"{base}-{n}", n + 1
    json_path = _write_json(data)
    md_path = _write_markdown(data)
    _print_run(data, make_console())
    print(f"Results saved to {json_path}")
    print(f"Markdown report saved to {md_path}")
    passed = True if summary is None else summary["passed"]
    return {"json": json_path, "markdown": md_path, "passed": passed}


def _replayed(record: dict) -> dict:
    """A persisted record as ``report`` and ``demo`` show it: its ``run_id``
    reduced to a basename (or derived, for records that predate the field) and
    its insights recomputed from ``results`` rather than trusted from the file,
    so old records get current semantics (e.g. the run-total error count), with
    the run's own CI gate: the stored ``insights.quality_threshold`` and
    ``insights.gate`` (a record from before gates has neither: no gate)."""
    run_id = record.get("run_id")
    if not isinstance(run_id, str) or not os.path.basename(run_id):
        run_id = f"{record['timestamp']}_{_slugify(record['benchmark'])}"
    stored = record.get("insights")
    stored = stored if isinstance(stored, dict) else {}
    threshold = stored.get("quality_threshold")
    return {
        **record,
        "run_id": os.path.basename(run_id),
        "insights": analysis.summarize(
            record["results"],
            threshold if is_number(threshold) else None,
            _stored_gate(stored.get("gate")),
        ),
    }


def _print_run(data, console: Console, report: bool = True) -> None:
    """The terminal end of a run: the results table, then the insights.
    ``report``: a Markdown report was written (``demo`` writes none)."""
    _print_table(data, console)
    cached = _cache_text(data.get("insights"))
    if cached:
        console.print(f"From cache: {cached}", style="cyan")
    if data.get("insights"):
        _print_insights(data["insights"], console, report)


def show_record(record: dict, console: Console | None = None) -> dict:
    """Print a persisted record's table and insights, as ``run`` printed them,
    without writing any file (``demo``). Returns the record as shown."""
    data = _replayed(record)
    _print_run(data, console or make_console(), report=False)
    return data


def write_from_record(record: dict) -> str:
    """Regenerate the Markdown report from a persisted JSON record.

    ``record`` comes from ``compare.load_record`` (shape already checked); see
    ``_replayed`` for what is recomputed. The filename is the record's
    ``run_id`` (basename only), or a derived fallback for records that predate
    the field.
    """
    record = _replayed(record)
    md_path = _write_markdown(record)
    _print_run(record, make_console())
    print(f"Markdown report saved to {md_path}")
    return md_path


def _by_pricing_setting(models: list[str]) -> dict[str, list[str]]:
    """Local model ids grouped by the ``providers.<name>.pricing`` setting
    that prices them, in first-seen order."""
    groups: dict[str, list[str]] = {}
    for model in models:
        name = providers.split(model)[0]
        groups.setdefault(f"providers.{name}.pricing", []).append(model)
    return groups


def _pricing_settings(models: list[str]) -> str:
    """The ``providers.<name>.pricing`` settings that price ``models``."""
    return ", ".join(_by_pricing_setting(models))


def render_estimate(est, console: Console | None = None) -> None:
    """Print the ``--dry-run`` cost estimate table, totals, and budget verdict.

    Formatting only — ``estimate.estimate`` produced the numbers. Costs are
    upper-bound estimates (completion tokens assume the configured max_tokens).
    """
    console = console or make_console()
    table = Table(title="DRY RUN — estimated cost (no API calls)")
    table.add_column("Model", overflow="fold")
    table.add_column("Prompt", overflow="fold")
    table.add_column("Est prompt tok", justify="right", overflow="fold")
    table.add_column("Est completion tok", justify="right", overflow="fold")
    table.add_column("Est cost", justify="right", overflow="fold")
    for row in est["rows"]:
        table.add_row(
            row["model"],
            row["prompt_id"],
            str(row["est_prompt_tokens"]),
            str(row["est_completion_tokens"]),
            _fmt_est_cost(row),
        )
    console.print(table)

    unpriced = _unpriced(est)
    if any(row["est_judge_cost"] is None for row in est["rows"]):
        console.print("Judge cost (llm_judge cases): unknown (the judge has no price)")
    elif est["judge_cost"]:
        console.print(f"Judge cost (llm_judge cases): {fmt_usd(est['judge_cost'])}")
    advisor = est.get("advisor")
    if advisor:
        cost = advisor["est_cost"]
        console.print(
            f"Advisor (advanced_reco, at most one call after the run):"
            f" {advisor['model']}, ~{advisor['est_prompt_tokens']} prompt +"
            f" {advisor['est_completion_tokens']} completion tokens,"
            f" {'unknown' if cost is None else fmt_usd(cost)}",
            soft_wrap=True,
        )
    console.print(f"Estimated total cost: {fmt_usd(est['total_cost'])}", style="bold")
    if unpriced:
        console.print(
            f"The total leaves out {', '.join(unpriced)}: no price, cost unknown.",
            style="yellow",
            soft_wrap=True,
        )
    console.print(
        "Estimate only — completion tokens assume max_tokens (capped at each"
        " model's output limit); prompt tokens ≈ chars/4.",
        style="dim",
    )
    if est.get("priced_local_models"):
        priced = est["priced_local_models"]
        console.print(
            f"Priced from {_pricing_settings(priced)} (USD per million tokens):"
            f" {', '.join(priced)}.",
            style="dim",
            soft_wrap=True,
        )
    if est.get("local_models"):
        console.print(
            f"Local and self-hosted models count $0 here (no OpenRouter price):"
            f" {', '.join(est['local_models'])}.",
            style="dim",
            soft_wrap=True,
        )
    unpriced_local = [m for m in unpriced if providers.is_local(m)]
    for where, models in _by_pricing_setting(unpriced_local).items():
        console.print(
            f"Price {', '.join(models)} under {where}"
            ' (by model name, or a "*" entry for every model).',
            style="yellow",
            soft_wrap=True,
        )

    for unknown in est.get("unknown_models", []):
        hint = (
            f" — did you mean '{unknown['suggestion']}'?"
            if unknown["suggestion"]
            else ""
        )
        console.print(
            f"✗ Unknown model '{unknown['model']}': not in the OpenRouter catalog{hint}",
            style="red",
            soft_wrap=True,
        )

    for over in est.get("over_output_limit", []):
        console.print(
            f"⚠️  {over['setting']} ({over['budget']}) is above {over['model']}'s"
            f" output limit ({over['limit']} tokens) — lower it to {over['limit']}"
            " or less.",
            style="yellow",
            soft_wrap=True,
        )

    budget = est["max_cost_usd"]
    if budget is not None:
        total, budget = _budget_figures(est["total_cost"], budget, est["over_budget"])
        if est["over_budget"]:
            console.print(
                f"✗ Over budget: estimate {total} exceeds max_cost_usd {budget}.",
                style="red",
            )
        elif unpriced:
            # The unpriced models could cost anything: no clean bill of health.
            console.print(
                f"Within budget without the unpriced models: estimate"
                f" {total} ≤ max_cost_usd {budget}.",
                style="yellow",
            )
        else:
            console.print(
                f"✓ Within budget: estimate {total} ≤ max_cost_usd {budget}.",
                style="green",
            )


def _fmt_est_cost(row) -> str:
    """A ``--dry-run`` row's cost: the known part, never an unpriced model as $0.

    An unpriced candidate makes the row ``unknown`` (or ``? + judge $x`` when
    its judge is priced, since the total counts that part); a priced candidate
    with an unpriced judge shows its own cost + ``judge ?``.
    """
    cost, judge_cost = row["est_cost"], row["est_judge_cost"]
    if cost is None:
        return f"? + judge {fmt_usd(judge_cost)}" if judge_cost else "unknown"
    if judge_cost is None:
        return f"{fmt_usd(cost)} + judge ?"
    return fmt_usd(cost + judge_cost)


def _fmt_exact_usd(value) -> str:
    """A dollar amount as written, to at least 6 decimals: ``$10.000000``,
    ``$0.0000004`` (never a rounded ``$0.000000``), ``$1000000000000000001.000000``."""
    exact = Decimal(value) if isinstance(value, int) else Decimal(repr(float(value)))
    whole, _, digits = format(exact, "f").partition(".")
    return f"${whole}.{digits.ljust(6, '0')}"


def _budget_figures(total, budget, over) -> tuple:
    """The estimate and ``max_cost_usd`` of the budget line, which never read
    the other way from its verdict.

    The budget is shown as written; the estimate to as many decimals as the
    budget shows (6 at least, never trailing zeros past them), ``<$0.000001``
    for a paid amount too small for them, and exactly when even that would
    contradict the verdict (``$1.0000001 exceeds max_cost_usd $1.000000``).
    """
    shown = _fmt_exact_usd(budget)
    places = len(shown.partition(".")[2])
    text = f"{total + 0.0:.{places}f}"
    if total and not float(text):
        return f"<${Decimal(1).scaleb(-places):f}", shown
    whole, _, digits = text.partition(".")
    estimate = f"${whole}.{digits[:6]}{digits[6:].rstrip('0')}"
    if (Decimal(estimate[1:]) > Decimal(shown[1:])) != over:
        estimate = _fmt_exact_usd(total)
    return estimate, shown


def _unpriced(est) -> list:
    """The models a ``--dry-run`` estimate could not price, in order."""
    unknown = [u["model"] for u in est.get("unknown_models", [])]
    return unknown + [m for m in est["missing_pricing"] if m not in unknown]


# Cost deltas within this many dollars read as "stable" rather than a ±.
_COST_EPS = 1e-6


def _fmt_score_delta(delta) -> str:
    if delta is None:
        return "—"
    if abs(delta) < 0.05:
        return "stable"
    arrow = "↑" if delta > 0 else "↓"
    return f"{delta:+.1f}% {arrow}"


def _fmt_cost_delta(delta) -> str:
    if delta is None:
        return "—"
    if abs(delta) < _COST_EPS:
        return "stable"
    arrow = "↑" if delta > 0 else "↓"
    return f"{_fmt_dollars(delta, '+')} {arrow}"


def _fmt_latency_delta(delta) -> str:
    """``+0.21 s ↑`` (slower) / ``-0.40 s ↓`` (faster); ``—`` without data."""
    if delta is None:
        return "—"
    if abs(delta) < 0.005:
        return "stable"
    arrow = "↑" if delta > 0 else "↓"
    return f"{delta:+.2f} s {arrow}"


def _comparison_note_and_style(row) -> tuple[str, str | None]:
    """A ``compare`` row's Notes text and colour."""
    if row["present_in"] != "both":
        return {"a_only": "only in A", "b_only": "only in B"}[row["present_in"]], None
    if row.get("repeats_change"):
        return f"different repeats ({row['repeats_change']})", "yellow"
    if row.get("same_cases") is False:
        return "different test cases", "yellow"
    errors_a, errors_b = row.get("errors_a"), row.get("errors_b")
    note = f"pipeline errors {errors_a} → {errors_b}" if errors_a or errors_b else ""
    if errors_a != errors_b:
        return note, "yellow"  # scored over different cases: not like-for-like
    delta = row["score_delta"]
    if delta is None:  # every case a pipeline error, on both sides
        return "no score in either run", None
    test = _test_note(row)
    if row.get("noise"):
        # Real-looking arrows, but chance alone can produce a gap this size.
        return f"within noise ({test})" if test else "within noise", None
    if test:
        note = f"{note} · {test}" if note else test
    if delta > 0.05:
        return note, "green"
    if delta < -0.05:
        return note, "red"
    return note, None


def _test_note(row) -> str:
    """How the noise test read a changed row: its p-value, ``unpaired test``,
    or ``""`` when no test ran (an unchanged row, or no counts)."""
    if row.get("paired") is False:
        return "unpaired test"
    if row.get("p_value") is not None:
        return _fmt_p(row["p_value"])
    return ""


def render_comparison(diff_result, console: Console | None = None) -> None:
    """Print the run-to-run delta table (quality + cost) for ``compare``.

    Terminal-only — mirrors ``_print_table``'s columns and styling. ``a_only`` /
    ``b_only`` combos are flagged in a Notes column; the verdict and any schema
    version note follow.
    """
    console = console or make_console()
    # An old record may have no run_id.
    run_a, run_b = diff_result["run_a"] or "run A", diff_result["run_b"] or "run B"
    table = Table(title=f"DELTA: {run_a} → {run_b}")
    table.add_column("Model", overflow="fold")
    table.add_column("Prompt", overflow="fold")
    table.add_column("Quality Δ", justify="right", overflow="fold")
    table.add_column("Cost Δ", justify="right", overflow="fold")
    table.add_column("p50 latency Δ", justify="right", overflow="fold")
    table.add_column("Notes", overflow="fold")
    for row in diff_result["rows"]:
        note, style = _comparison_note_and_style(row)
        table.add_row(
            row["model"],
            row["prompt_id"],
            _fmt_score_delta(row["score_delta"]),
            _fmt_cost_delta(row["cost_delta"]),
            _fmt_latency_delta(row.get("latency_delta")),
            note,
            style=style,
        )
    console.print(table)
    if diff_result.get("version_note"):
        console.print(diff_result["version_note"], style="dim")
    console.print(f"\nVerdict: {diff_result['verdict']}", style="bold")
    unpaired = sum(r.get("paired") is False for r in diff_result["rows"])
    if unpaired:
        console.print(
            f"Unpaired test for {unpaired} combo(s): {_UNPAIRED_WHY}.",
            style="dim",
        )


# How each case transition is labelled and coloured in the detailed view.
_TRANSITION_STYLE = {
    "regressed": ("regressed", "red"),
    "improved": ("improved", "green"),
    "new_error": ("new error", "yellow"),
    "recovered": ("recovered", "green"),
    "added": ("only in B", "dim"),
    "removed": ("only in A", "dim"),
}


def _fmt_case_score_delta(delta) -> str:
    if delta is None:
        return "—"
    if abs(delta) < 1e-9:
        return "0"
    arrow = "↑" if delta > 0 else "↓"
    return f"{delta:+.2f} {arrow}"


def _render_case_combo(combo, console: Console) -> None:
    """One shared combo's changed test cases, with an unchanged-count footer."""
    changed = [r for r in combo["rows"] if r["transition"] in CHANGED_TRANSITIONS]
    label = f"{combo['model']} / {combo['prompt_id']}"
    if not changed:
        console.print(f"{label}: no case changes", style="dim")
        return
    table = Table(title=f"CASE CHANGES — {label}")
    table.add_column("Test case", overflow="fold")
    table.add_column("Change", overflow="fold")
    table.add_column("A → B", overflow="fold")
    table.add_column("Score Δ", justify="right", overflow="fold")
    for row in changed:
        text, style = _TRANSITION_STYLE[row["transition"]]
        a_to_b = f"{row['a_state'] or '—'} → {row['b_state'] or '—'}"
        table.add_row(
            row["id"],
            text,
            a_to_b,
            _fmt_case_score_delta(row["score_delta"]),
            style=style,
        )
    console.print(table)
    rollup = combo["rollup"]
    unchanged = rollup["unchanged"] + rollup["still_error"]
    console.print(f"{unchanged} unchanged", style="dim")


def _fmt_rate_change(a, b) -> str:
    return f"{_fmt_rate(a)} → {_fmt_rate(b)}"


def _rate_points_delta(a, b) -> int | None:
    """``b - a`` in the whole points the two rates are shown as, so the Δ
    always matches ``99% → 100%``; ``None`` when either is undefined."""
    if a is None or b is None:
        return None
    return label_scores.points(b) - label_scores.points(a)


def _fmt_rate_delta(points) -> str:
    """An F1 change in points: ``+12 ↑``, ``0``, ``—``."""
    if points is None:
        return "—"
    if not points:
        return "0"
    return f"{points:+d} {'↑' if points > 0 else '↓'}"


def _render_label_combo(combo, console: Console) -> None:
    """One shared combo's per-label changes, field by field: drops first."""
    for field in combo.get("labels") or []:
        _render_label_field(combo, field, console)


def _render_label_field(combo, field, console: Console) -> None:
    label = f"{combo['model']} / {combo['prompt_id']}"
    title = (
        "LABEL CHANGES"
        if field["field"] is None
        else f"LABEL CHANGES: {field['field']}"
    )
    scores = f"macro F1 {_fmt_rate_change(field['macro_f1_a'], field['macro_f1_b'])}"
    if field["kind"] == "multi":
        micro = _fmt_rate_change(field["micro_f1_a"], field["micro_f1_b"])
        scores = f"micro F1 {micro} · {scores}"
    changed = sorted(
        (r for r in field["rows"] if r["changed"]),
        key=lambda r: (r["f1_delta"] is None, r["f1_delta"] or 0.0),
    )
    if not changed:
        name = "" if field["field"] is None else f" in {field['field']}"
        console.print(f"{label}: no label changes{name} ({scores})", style="dim")
        return
    table = Table(title=f"{title} — {label}")
    table.add_column("Label", overflow="fold")
    table.add_column("F1 A → B", justify="right", overflow="fold")
    table.add_column("F1 Δ", justify="right", overflow="fold")
    table.add_column("Precision A → B", justify="right", overflow="fold")
    table.add_column("Recall A → B", justify="right", overflow="fold")
    for row in changed:
        delta = _rate_points_delta(row["f1_a"], row["f1_b"])
        style = None
        if delta:
            style = "green" if delta > 0 else "red"
        table.add_row(
            row["label"],
            _fmt_rate_change(row["f1_a"], row["f1_b"]),
            _fmt_rate_delta(delta),
            _fmt_rate_change(row["precision_a"], row["precision_b"]),
            _fmt_rate_change(row["recall_a"], row["recall_b"]),
            style=style,
        )
    console.print(table)
    unchanged = len(field["rows"]) - len(changed)
    console.print(f"{scores} · {unchanged} label(s) unchanged", style="dim")


def render_detailed(detailed_result, console: Console | None = None) -> None:
    """Print the combo table, per-combo case changes, and the global summary."""
    console = console or make_console()
    render_comparison(detailed_result, console)

    console.print("\n── TEST-LEVEL CHANGES ──", style="bold")
    if not detailed_result["case_combos"]:
        console.print("No combos shared between the two runs.", style="dim")
        return
    for combo in detailed_result["case_combos"]:
        console.print()
        _render_case_combo(combo, console)
        _render_label_combo(combo, console)

    summary = detailed_result["summary"]
    console.print("\nGLOBAL SUMMARY", style="bold")
    console.print(
        f"{summary['improved']} improved · {summary['regressed']} regressed · "
        f"{summary['new_error']} new error(s) · {summary['recovered']} recovered"
    )
    console.print(f"Verdict: {summary['verdict']}", style="bold")

    if summary["worst_regressed"]:
        total_combos = len(detailed_result["case_combos"])
        worst = Table(title="WORST-REGRESSED CASES")
        worst.add_column("Test case", overflow="fold")
        worst.add_column("Regressed in", justify="right", overflow="fold")
        for item in summary["worst_regressed"]:
            worst.add_row(item["id"], f"{item['count']}/{total_combos} combos")
        console.print(worst)

    if summary["tag_net"]:
        tags = Table(title="PER-TAG CONCENTRATION (net case change)")
        tags.add_column("Tag", overflow="fold")
        tags.add_column("Net", justify="right", overflow="fold")
        for item in summary["tag_net"]:
            net = item["net"]
            style = "red" if net < 0 else "green" if net > 0 else None
            arrow = " ↓" if net < 0 else " ↑" if net > 0 else ""
            tags.add_row(item["tag"], f"{net:+d}{arrow}", style=style)
        console.print(tags)
