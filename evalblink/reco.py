"""``advanced-reco``: ask an LLM how to improve a run's prompts from its failures.

Pure: reads the benchmark config's ``advanced_reco:`` block (:func:`settings`),
builds the request from a finished run's record — its failed cases, pass rates,
and the prompts and test-case inputs it stores (a v3 record) or the config's
(an older one) — and formats the Markdown report. The call and every exit live
in ``main`` (``cmd_advanced_reco``, and ``_auto_reco`` after ``run``).

The advisor is told to keep its advice general: the test cases are a sample,
and a prompt tuned to them overfits.

A failed case is a scored one that didn't pass. Pipeline errors
(``match_score`` null: API, judge, scorer or internal errors) are not prompt
failures: they are counted, never sent.
"""

from __future__ import annotations

import json
import math

from . import analysis, reporter
from .schemas import DEFAULT_JUDGE_MAX_TOKENS
from .schemas import DEFAULT_MAX_TOKENS as DEFAULT_CANDIDATE_MAX_TOKENS

DEFAULT_MAX_FAILURES = 30
# Recommendations are long (a revised template per prompt), and reasoning
# models spend part of the budget before they answer.
DEFAULT_MAX_TOKENS = 8192
# Seconds per OpenRouter attempt: a long answer from a large reasoning model
# takes minutes (the 120 s default timed out live, 4 attempts in a row).
TIMEOUT = 600
# Characters of one value (a reply, an expected output, a variable) sent as is.
CLIP = 2000

# What each scorer checks, so the advisor knows what a passing reply looks like.
MODES = {
    "exact_match": "the whole reply, trimmed, must equal the expected output"
    " (case-insensitive); nothing else may surround it",
    "contains": "the reply must contain every expected text (case-insensitive)",
    "not_contains": "the reply must contain none of the expected texts"
    " (case-insensitive)",
    "regex": "the Python regular expression must match somewhere in the trimmed"
    " reply (case-sensitive unless it starts with (?i))",
    "json_match": "the reply must be JSON (a code fence is allowed) holding the"
    " expected values: extra keys ignored, strings compared case-insensitively;"
    " graded, passes only at 1.0",
    # `evaluation.json_match_case_sensitive: true` swaps in CASE_SENSITIVE_JSON.
    "json_schema": "the reply must be JSON (a code fence is allowed) valid against"
    " the expected JSON Schema",
    "python": "a custom Python scorer function decides; its note says why",
    "weighted_match": "the reply must be a JSON array of {use_case, percent, order}"
    " objects close to the expected one; graded against a threshold",
    "llm_judge": "an LLM judge scores the reply from 1 to 5 against the criteria"
    " (and the reference, when given); it sees the rendered prompt, not the"
    " system message",
}

CASE_SENSITIVE_JSON = MODES["json_match"].replace(
    "case-insensitively", "case-sensitively (only surrounding spaces ignored)"
)


def mode_text(mode, record) -> str:
    """What ``mode`` checks, as the run (its ``record``) scored it."""
    if mode == "json_match" and record.get("json_match_case_sensitive") is True:
        return CASE_SENSITIVE_JSON
    return MODES[mode]


SYSTEM = """\
You are an expert prompt engineer. You review the results of a prompt \
benchmark: the prompt templates, the test cases they failed, the model replies \
and why the scorer rejected them. Recommend changes that make the prompts \
better in general, for every input the prompt will see in production, not \
only for these test cases.

The test cases are a sample: a prompt tuned to them overfits and gets worse \
on real inputs. So:
- Look for the general cause behind several failures (an unclear instruction, \
a missing output-format rule, an ambiguous definition) and fix that cause. \
Cite the case ids as evidence, never as targets.
- Write edits as general rules and principles. Never copy a test case's input, \
expected output or wording into a prompt, never add a rule that only exists to \
pass one case, and never add examples taken from the test cases.
- Prefer a few broad edits to many narrow ones. If a failure is a one-off, say \
so and leave the prompt alone.
- Keep each template's Jinja2 variables ({{ name }}): the test cases fill them.
- A passing reply must satisfy the scorer described for its case: for \
exact_match, the bare answer and nothing around it.
- When a failure comes from the model's limits or from a doubtful expected \
output rather than from the prompt, say so instead of changing the prompt.

Answer in Markdown, with one section per prompt that has failed cases:

## Prompt `<id>`
### Failure patterns
- <general pattern> — <case ids that show it>
### Concrete edits
1. <general edit> — <why it helps, and the pattern it addresses>
### Revised template
```jinja
<the full revised template>
```

Write the revised template as plain template text, without the <template> or \
<system> tags used to show the current ones. Add a "### Revised system \
message" block the same way when the system message \
should change (or a new one would help). End with a "## Other observations" \
section only if something in the test data or the scoring itself looks wrong."""


class RecoError(ValueError):
    """A one-line reason the run can't be analysed."""


# The benchmark config's `advanced_reco:` block (validator.KNOWN_KEYS reads it).
KEYS = {"model", "auto", "instructions", "max_failures", "max_tokens", "prompts"}


def settings(config, model=None) -> dict:
    """The ``advanced_reco:`` block of a validated config with its defaults;
    ``model`` (``advanced-reco -m``) replaces the block's. A null value counts
    as absent."""
    block = config.get("advanced_reco") or {}
    return {
        "model": model or block.get("model"),
        "auto": block.get("auto") is True,
        "instructions": block.get("instructions"),
        "max_failures": block.get("max_failures") or DEFAULT_MAX_FAILURES,
        "max_tokens": block.get("max_tokens") or DEFAULT_MAX_TOKENS,
        "prompts": block.get("prompts"),
    }


def advisor(config) -> str | None:
    """The model ``run`` calls after the run: the block's, when ``auto`` is on."""
    s = settings(config)
    return s["model"] if s["auto"] and isinstance(s["model"], str) else None


def is_failure(tc) -> bool:
    """A scored case that didn't pass (a pipeline error is not a failure)."""
    return tc.get("match_score") is not None and not tc.get("match_result")


def _problem(inputs) -> str | None:
    """What makes stored or configured inputs unusable, or ``None``."""
    prompts = inputs.get("prompts")
    if not isinstance(prompts, list):
        return "'prompts' is not a list"
    for i, p in enumerate(prompts):
        if not (
            isinstance(p, dict)
            and isinstance(p.get("id"), str)
            and isinstance(p.get("template"), str)
            and isinstance(p.get("system"), (str, type(None)))
        ):
            return f"prompts[{i}] is not an object with a string 'id' and 'template'"
    if not isinstance(inputs.get("variables"), (dict, type(None))):
        return "'variables' is not an object"
    cases = inputs.get("test_cases")
    if not isinstance(cases, (list, type(None))):
        return "'test_cases' is not a list"
    for i, tc in enumerate(cases or []):
        if not (isinstance(tc, dict) and isinstance(tc.get("id"), str)):
            return f"test_cases[{i}] is not an object with a string 'id'"
        if not isinstance(tc.get("variables"), (dict, type(None))):
            return f"test_cases[{i}].variables is not an object"
    return None


def stored_inputs(record, path="the record") -> dict | None:
    """The prompts and test-case inputs a record stores (v3), or ``None`` for a
    record written before it stored them. Raises :class:`RecoError` when they
    are there but malformed."""
    if "prompts" not in record:
        return None
    inputs = {k: record.get(k) for k in ("prompts", "variables", "test_cases")}
    problem = _problem(inputs)
    if problem:
        raise RecoError(f"{path} is not an evalblink run record: {problem}")
    return inputs


def config_inputs(config) -> dict:
    """The same inputs from a (validated) benchmark config."""
    return reporter.run_inputs(config)


def gather(record, prompts=None) -> dict:
    """The combos to analyse (all, or those of the ``prompts`` ids) and their
    failed cases.

    Returns ``{combos, failures, errors}``: ``failures`` is a list of
    ``(combo, case)`` in record order, ``errors`` the pipeline-error count.
    """
    combos = [
        c for c in record["results"] if prompts is None or c["prompt_id"] in prompts
    ]
    failures = [(c, tc) for c in combos for tc in c["test_cases"] if is_failure(tc)]
    errors = sum(
        1 for c in combos for tc in c["test_cases"] if tc["match_score"] is None
    )
    return {"combos": combos, "failures": failures, "errors": errors}


def select(failures, limit) -> list:
    """At most ``limit`` failures, taken in turn from each model × prompt combo
    so one weak model doesn't crowd out the others; record order is kept."""
    groups: dict = {}
    for combo, tc in failures:
        groups.setdefault((combo["model"], combo["prompt_id"]), []).append((combo, tc))
    picked = set()
    queues = [list(g) for g in groups.values()]
    while len(picked) < min(limit, len(failures)):
        for queue in queues:
            if queue and len(picked) < limit:
                combo, tc = queue.pop(0)
                picked.add(id(tc))
    return [(c, tc) for c, tc in failures if id(tc) in picked]


def _clip(value) -> str:
    text = (
        value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, default=str)
    )
    if len(text) <= CLIP:
        return text
    return f"{text[:CLIP]}… [{len(text) - CLIP} more characters]"


def _rate(combo) -> str:
    """``7/10 scored cases passed (70.0%), 1 pipeline error``."""
    scored = combo.get("scored", combo["total"])
    score = analysis.combo_score(combo)
    line = f"{combo['success']}/{scored} scored cases passed" + (
        f" ({score:.1f}%)" if score is not None else ""
    )
    errors = combo.get("errors") or 0
    if errors:
        line += f", {errors} pipeline error{'s' if errors != 1 else ''}"
    return line


def _case_block(combo, tc, case_input) -> list:
    evaluation = tc.get("evaluation")
    attrs = f'id="{analysis.case_label(tc)}" model="{combo["model"]}"'
    attrs += f' evaluation="{evaluation}"'
    if evaluation in ("json_match", "weighted_match", "llm_judge", "python"):
        attrs += f' score="{tc["match_score"]:.2f}"'
    lines = [f"<case {attrs}>"]
    if case_input is None:
        lines.append("<variables>(unknown: this case is not in the config)</variables>")
    elif case_input.get("variables"):
        lines.append(f"<variables>{_clip(case_input['variables'])}</variables>")
    if evaluation == "llm_judge":
        criteria = (case_input or {}).get("criteria")
        lines.append(f"<criteria>{_clip(criteria or '(unknown)')}</criteria>")
        if (case_input or {}).get("reference") is not None:
            lines.append(f"<reference>{_clip(case_input['reference'])}</reference>")
    elif evaluation == "python":
        scorer = (case_input or {}).get("scorer")
        lines.append(f"<scorer>{scorer or '(unknown)'}</scorer>")
    else:
        lines.append(f"<expected>{_clip(tc.get('expected'))}</expected>")
    lines.append(f"<response>{_clip(tc.get('response') or '')}</response>")
    if tc.get("reasoning"):
        tag = "judge_reasoning" if evaluation == "llm_judge" else "scorer_note"
        lines.append(f"<{tag}>{_clip(tc['reasoning'])}</{tag}>")
    lines.append("</case>")
    return lines


def build_request(
    record, inputs, gathered, max_failures, instructions=None
) -> tuple[str, str, dict]:
    """The advisor's ``(system, prompt)`` and what went into them.

    ``inputs`` are :func:`stored_inputs` / :func:`config_inputs`; ``gathered``
    is :func:`gather`'s result; ``instructions`` the block's context for the
    advisor. The returned info holds ``included`` / ``failures`` / ``errors``
    counts and the ``prompts`` analysed.
    """
    chosen = select(gathered["failures"], max_failures)
    prompts = {p["id"]: p for p in inputs["prompts"]}
    cases = {tc["id"]: tc for tc in inputs.get("test_cases") or []}
    # A record (or config) without test-case inputs knows no case: say so per
    # case only when inputs were given for some.
    known = inputs.get("test_cases") is not None
    combos = gathered["combos"]
    prompt_ids = list(dict.fromkeys(c["prompt_id"] for c in combos))
    # A record is only shape-checked where report/compare read it: an
    # `evaluation` that isn't text names no scorer.
    modes = sorted(
        {e for _, tc in chosen if isinstance(e := tc.get("evaluation"), str)}
        & MODES.keys()
    )

    lines = [f"Benchmark: {record['benchmark']}"]
    if record.get("run_id"):
        lines.append(f"Run: {record['run_id']}")
    lines += [
        "",
        (
            "Each prompt below was run on each model against the same test cases;"
            " a scorer checked every reply."
        ),
    ]
    if gathered["errors"]:
        lines.append(
            f"{gathered['errors']} case run(s) hit a pipeline error (an API, judge"
            " or scorer failure) and are left out: they say nothing about the"
            " prompts."
        )
    if instructions:
        lines += [
            "",
            "Context from the benchmark's author (take it into account):",
            f"<context>{instructions.strip()}</context>",
        ]
    lines += ["", "How replies were scored:"]
    lines += [f"- {mode}: {mode_text(mode, record)}" for mode in modes]
    if inputs.get("variables"):
        lines += [
            "",
            "Variables shared by every test case (a case's own variables win):",
            _clip(inputs["variables"]),
        ]

    for pid in prompt_ids:
        prompt = prompts[pid]
        own = [(c, tc) for c, tc in chosen if c["prompt_id"] == pid]
        failed = sum(1 for c, _ in gathered["failures"] if c["prompt_id"] == pid)
        lines += ["", f"## Prompt `{pid}`", ""]
        if prompt.get("system"):
            lines += ["System message:", f"<system>{prompt['system']}</system>", ""]
        lines += ["Template (Jinja2):", f"<template>{prompt['template']}</template>"]
        lines += ["", "Pass rates:"]
        lines += [
            f"- {c['model']}: {_rate(c)}" for c in combos if c["prompt_id"] == pid
        ]
        lines.append("")
        if not failed:
            scored = any(
                tc["match_score"] is not None
                for c in combos
                if c["prompt_id"] == pid
                for tc in c["test_cases"]
            )
            lines.append(
                "No failed case: this prompt passed every scored case."
                if scored
                else "Nothing was scored for this prompt: every case hit a pipeline"
                " error, so its quality is unknown. Say nothing about it."
            )
            continue
        shown = f"{len(own)} of {failed} shown" if len(own) < failed else "all shown"
        lines.append(f"Failed cases ({shown}):")
        for combo, tc in own:
            case_input = cases.get(tc["id"]) if known else {}
            lines += _case_block(combo, tc, case_input)

    info = {
        "included": len(chosen),
        "failures": len(gathered["failures"]),
        "errors": gathered["errors"],
        "prompts": prompt_ids,
    }
    return SYSTEM, "\n".join(lines) + "\n", info


def missing_prompts(gathered, inputs) -> list:
    """Prompt ids of the analysed combos that ``inputs`` doesn't hold."""
    have = {p["id"] for p in inputs["prompts"]}
    return list(
        dict.fromkeys(
            c["prompt_id"] for c in gathered["combos"] if c["prompt_id"] not in have
        )
    )


def file_name(run_id, model) -> str:
    """``<run_id>.reco-<model>.md``: one report per run and advisor."""
    return f"{run_id}.reco-{reporter._slugify(model)}.md"


def estimate_tokens(config, s) -> tuple[int, int]:
    """``--dry-run``'s ``(prompt, completion)`` tokens for the advisor call of
    ``config`` (with :func:`settings` ``s``), at its worst: the
    ``max_failures`` largest case runs fail, each value as :func:`build_request`
    sends it (a reply of the full ``inference.max_tokens``, the judge's
    reasoning of the full ``judge_max_tokens``, each cut at ``CLIP``
    characters), and an answer of the full ``max_tokens``."""

    def tokens(value) -> int:
        if value is None:
            return 0
        text = value if isinstance(value, str) else json.dumps(value, default=str)
        return max(1, math.ceil(len(text) / 4))  # estimate's 4-chars rule

    # A value cut by `_clip`: CLIP characters and the "… [N more characters]" note.
    clipped = math.ceil((CLIP + 30) / 4)

    def sent(value) -> int:
        return min(tokens(value), clipped)

    inference = config.get("inference") or {}
    evaluation = config.get("evaluation") or {}
    reply = min(inference.get("max_tokens", DEFAULT_CANDIDATE_MAX_TOKENS), clipped)
    judge = evaluation.get("judge_max_tokens") or DEFAULT_JUDGE_MAX_TOKENS
    prompts = [
        p for p in config["prompts"] if s["prompts"] is None or p["id"] in s["prompts"]
    ]

    def case_tokens(tc) -> int:
        mode = tc.get("evaluation")
        size = sent(tc.get("variables")) + reply + 40  # the <case …> tags
        if mode == "llm_judge":
            size += sent(tc.get("criteria")) + sent(tc.get("reference"))
            size += min(judge, clipped)  # the judge's reasoning
        elif mode == "python":
            size += tokens(tc.get("scorer")) + clipped  # the scorer's note
        else:
            size += sent(tc.get("expected_output"))
            if mode == "json_schema":
                size += clipped  # the validation error
        return size

    # Every case run, largest first: the worst failures are the largest ones.
    each = len(config["models"]) * len(prompts) * (config.get("repeats") or 1)
    sizes = sorted((case_tokens(tc) for tc in config["test_cases"]), reverse=True)
    failures, budget = 0, s["max_failures"]
    for size in sizes:
        take = min(each, budget)
        failures += take * size
        budget -= take
        if not budget:
            break
    modes = {tc.get("evaluation") for tc in config["test_cases"]}
    fixed = tokens(SYSTEM) + tokens(s["instructions"]) + sent(config.get("variables"))
    scored = {"json_match_case_sensitive": evaluation.get("json_match_case_sensitive")}
    fixed += sum(tokens(mode_text(m, scored)) + 5 for m in modes if m in MODES)
    fixed += sum(tokens(p["template"]) + tokens(p.get("system")) + 50 for p in prompts)
    fixed += 20 * len(config["models"]) * len(prompts)  # the pass-rate lines
    return math.ceil(fixed + failures), s["max_tokens"]


def call_summary(result) -> str:
    """``1,234 prompt + 567 completion tokens, $0.000123``."""
    text = (
        f"{result['prompt_tokens']:,} prompt + {result['completion_tokens']:,}"
        f" completion tokens, {reporter.fmt_usd(result['cost'])}"
    )
    # A cache hit reports the original call's tokens and cost.
    return text + (
        " (cached reply, not charged again)" if result.get("from_cache") else ""
    )


def budget_hint(model, max_tokens, limit) -> str:
    """What to do when the advisor ran out of tokens: raise
    ``advanced_reco.max_tokens``, unless it already is the model's own output
    limit (``limit``, from the catalog)."""
    if limit and max_tokens >= limit:
        return (
            f"{model} writes at most {limit} tokens: lower advanced_reco.max_failures"
            " or advanced_reco.prompts, or use another advisor"
        )
    return "raise advanced_reco.max_tokens"


def markdown(record, model, info, result, max_tokens, generated, limit=None) -> str:
    """The saved report: the run, the advisor call, the pass rates, the reply."""
    tokens = call_summary(result)
    shown = (
        f"{info['included']} of {info['failures']}"
        if info["included"] < info["failures"]
        else str(info["failures"])
    )
    lines = [
        f"# Prompt recommendations — {record['benchmark']}",
        "",
        f"- **Run ID:** {record.get('run_id') or record['timestamp']}",
        f"- **Advisor model:** {model}",
        f"- **Generated:** {generated}",
        f"- **Prompts:** {', '.join(info['prompts'])}",
        f"- **Failed cases sent:** {shown}",
    ]
    if info["errors"]:
        lines.append(
            f"- **Pipeline errors left out:** {info['errors']} (not prompt failures)"
        )
    lines += [f"- **Advisor call:** {tokens}", ""]
    if result.get("finish_reason") == "length":
        hint = budget_hint(model, max_tokens, limit).replace(
            "advanced_reco.max_tokens", "`advanced_reco.max_tokens`"
        )
        lines += [f"> ⚠ The reply was cut off at {max_tokens} tokens: {hint}.", ""]
    lines += [
        "## Pass rates",
        "",
        "| Model | Prompt | Score | Pass/Scored | Errors |",
        "| --- | --- | --- | --- | --- |",
    ]
    for pid in info["prompts"]:
        for combo in record["results"]:
            if combo["prompt_id"] != pid:
                continue
            scored = combo.get("scored", combo["total"])
            lines.append(
                f"| {combo['model']} | {pid} | {reporter._fmt_score(combo)} |"
                f" {combo['success']}/{scored} | {combo.get('errors') or 0} |"
            )
    lines += ["", "## Recommendations", "", result["response"].strip(), ""]
    return "\n".join(lines)
