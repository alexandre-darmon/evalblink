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
import re

from . import analysis, reporter
from .schemas import DEFAULT_JUDGE_MAX_TOKENS, setting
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
    "json_schema": "the reply must be JSON (a code fence is allowed) valid against"
    " the expected JSON Schema",
    "python": "a custom Python scorer function decides; its note says why",
    "weighted_match": "the reply must be a JSON array of {use_case, percent, order}"
    " objects close to the expected one; graded against a threshold",
    "llm_judge": "an LLM judge scores the reply from 1 to 5 against the criteria"
    " (and the reference, when given); it sees the rendered prompt, not the"
    " system message",
}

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
KEYS = {
    "model",
    "auto",
    "instructions",
    "max_failures",
    "max_tokens",
    "prompts",
    "variants",
}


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
        # Prompt variants to write as a new benchmark instead of the advice
        # (``None``: off). ``advanced-reco --variants`` replaces it.
        "variants": block.get("variants"),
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
    lines += [f"- {mode}: {MODES[mode]}" for mode in modes]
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
    characters), and an answer of the full ``max_tokens``. With ``variants``,
    the larger request of :func:`build_variants_request`; its N full
    templates are in the answer, which ``max_tokens`` already bounds."""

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
    reply = min(setting(inference, "max_tokens", DEFAULT_CANDIDATE_MAX_TOKENS), clipped)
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
    fixed += sum(tokens(MODES[m]) + 5 for m in modes if m in MODES)
    fixed += sum(tokens(p["template"]) + tokens(p.get("system")) + 50 for p in prompts)
    fixed += 20 * len(config["models"]) * len(prompts)  # the pass-rate lines
    if s.get("variants"):
        # One prompt's request (a bound: every prompt in scope is counted), with
        # its own system message and the task: the strategies and variables.
        fixed += max(0, tokens(VARIANTS_SYSTEM) - tokens(SYSTEM))
        fixed += sum(tokens(t) + 10 for t in STRATEGY_TEXT.values()) + 150
    return math.ceil(fixed + failures), s["max_tokens"]


def call_summary(result) -> str:
    """``1,234 prompt + 567 completion tokens, $0.000123``."""
    unknown = result.get("cost_unknown")
    cost = "cost unknown" if unknown else reporter.fmt_usd(result["cost"])
    text = (
        f"{result['prompt_tokens']:,} prompt + {result['completion_tokens']:,}"
        f" completion tokens, {cost}"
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


# ── variants: `advanced-reco --variants N` ───────────────────────────────────
#
# One advisor call writes N rewrites of one prompt (the base), each by its own
# strategy; `main` checks them, inserts them as new prompts into a copy of the
# benchmark (`variants.render`) and writes a Markdown report.

MAX_VARIANTS = 5
# The first N are used: with 2 or more, `concise` is always one of them.
STRATEGIES = ("fix", "concise", "restructured", "alternative", "alternative")

STRATEGY_TEXT = {
    "fix": "minimal, general edits to the base prompt that address the failure"
    " patterns; keep everything else as it is",
    "tighten": "minimal edits that tighten and clarify the base prompt (no case"
    " failed: make ambiguous instructions precise and the output format explicit);"
    " keep everything else as it is",
    "concise": "the shortest prompt that keeps every general rule and the"
    " behaviour, for production efficiency: about half the base's length or less"
    " (template and system message together); drop repetition, filler and"
    " politeness, never a rule",
    "restructured": "the same rules in a different structure: a role, numbered"
    " rules, the output format, definitions of the terms used",
    "alternative": "a different approach from every other variant (for example a"
    " decision procedure, a checklist or contrastive definitions); still general",
}

# Scorers that read only a short answer: a concise prompt may ask for one.
SHORT_REPLY_MODES = {"exact_match", "json_match", "json_schema", "weighted_match"}

VARIANTS_SYSTEM = """\
You are an expert prompt engineer. You review the results of a prompt \
benchmark: one prompt template, its pass rates, the test cases it failed, the \
model replies and why the scorer rejected them. You write variants of that \
prompt, each by the strategy you are given, to be benchmarked against it on \
the same test cases.

The test cases are a sample: a prompt tuned to them overfits and gets worse \
on real inputs. So, in every variant:
- Fix the general cause behind several failures (an unclear instruction, a \
missing output-format rule, an ambiguous definition). Cite the case ids as \
evidence, never as targets.
- Write general rules and principles. Never copy a test case's input, \
expected output or wording into a prompt, never add a rule that only exists \
to pass one case, and never add examples taken from the test cases.
- Keep every Jinja2 variable ({{ name }}) the base prompt uses, and use no \
variable the test cases don't provide: the test cases fill them.
- A passing reply must satisfy the scorer described for its case: for \
exact_match, the bare answer and nothing around it.
- Keep the task and the output format the scorers expect.

Answer with one JSON object and nothing else (no prose before or after it):
{"patterns": [{"pattern": "<a general failure pattern>", "cases": ["<case id>"]}],
 "variants": [{"strategy": "<the strategy>", "rationale": "<what changed and \
why, in one or two sentences>", "template": "<the full template>", "system": \
"<the full system message, or null for none>"}]}

Write exactly the number of variants asked for, in the order of the \
strategies given. "template" is plain Jinja2 template text, without the \
<template> or <system> tags used to show the current ones."""


def strategies(n) -> list:
    """The strategies of ``n`` variants, in order: ``fix``, ``concise``,
    ``restructured``, then ``alternative``."""
    return list(STRATEGIES[:n])


def pick_base(record, prompt_order, scope=None) -> str | None:
    """The prompt with the best fail-safe pass rate of the run (every model's
    cases pooled; unscored cases count as failures), among ``scope`` when
    given; ties go to the first in ``prompt_order`` (the config's order). A
    prompt with no scored case (every case a pipeline error) comes last: there
    is nothing to work from."""
    totals: dict = {}
    for combo in record["results"]:
        pid = combo["prompt_id"]
        if scope is not None and pid not in scope:
            continue
        passed, total, scored = totals.get(pid, (0, 0, 0))
        totals[pid] = (
            passed + combo.get("success", 0),
            total + combo["total"],
            scored
            + sum(tc.get("match_score") is not None for tc in combo["test_cases"]),
        )
    if not totals:
        return None
    order = {pid: i for i, pid in enumerate(prompt_order)}
    ranked = sorted(
        totals,
        key=lambda pid: (
            not totals[pid][2],
            -(totals[pid][0] / totals[pid][1] if totals[pid][1] else 0.0),
            order.get(pid, len(order)),
        ),
    )
    return ranked[0]


def prompt_vars(prompt) -> set:
    """The Jinja2 variables of a prompt's template and system message.
    Raises ``jinja2.TemplateSyntaxError``."""
    import jinja2.meta

    from .runner import JINJA_ENV

    names: set = set()
    for key in ("template", "system"):
        if prompt.get(key):
            names |= jinja2.meta.find_undeclared_variables(JINJA_ENV.parse(prompt[key]))
    return names


def provided_vars(inputs) -> set:
    """Variables every test case gets: the global ones, plus those each case
    sets itself."""
    cases = inputs.get("test_cases") or []
    own = [set((tc.get("variables") or {}).keys()) for tc in cases]
    common = set.intersection(*own) if own else set()
    return set((inputs.get("variables") or {}).keys()) | common


def _modes(record, base) -> set:
    return {
        tc.get("evaluation")
        for c in record["results"]
        if c["prompt_id"] == base
        for tc in c["test_cases"]
        if isinstance(tc.get("evaluation"), str)
    }


def build_variants_request(
    record, inputs, gathered, base, wanted, max_failures, instructions=None
) -> tuple[str, str, dict]:
    """The advisor's ``(system, prompt)`` for ``wanted`` (:func:`strategies`)
    variants of prompt ``base``, from ``gathered`` (:func:`gather` of that
    prompt alone). The info is :func:`build_request`'s plus ``base``,
    ``strategies`` (``tighten`` stands for ``fix`` when nothing failed) and
    ``short_replies``."""
    _, body, info = build_request(record, inputs, gathered, max_failures, instructions)
    prompt = next(p for p in inputs["prompts"] if p["id"] == base)
    failed = bool(gathered["failures"])
    shown = [s if s != "fix" or failed else "tighten" for s in wanted]
    short = bool(_modes(record, base)) and _modes(record, base) <= SHORT_REPLY_MODES
    used = sorted(prompt_vars(prompt))
    extra = sorted(provided_vars(inputs) - set(used))
    base_chars = size(prompt)[0]

    lines = ["", "## Your task", ""]
    if not failed:
        lines += [
            (
                f"Prompt `{base}` failed no scored case: improve it without breaking"
                " what works."
            ),
            "",
        ]
    lines.append(
        f"Write {len(wanted)} variant{'s' if len(wanted) != 1 else ''} of prompt"
        f" `{base}`, one per strategy, in this order:"
    )
    alt = 0
    for i, strategy in enumerate(shown, 1):
        text = STRATEGY_TEXT[strategy]
        if strategy == "concise":
            text += (
                ". Also ask for the shortest reply the scorers accept (the bare"
                " answer, compact JSON): it costs less in production"
                if short
                else ". Keep the reply as complete as its scorers need"
            )
        if strategy == "alternative":
            alt += 1
            text += f" (alternative {alt})"
        label = "fix" if strategy == "tighten" else strategy
        lines.append(f'{i}. "{label}": {text}.')
    lines += [
        "",
        (
            f"The base prompt is {base_chars:,} characters long (template and"
            " system message)."
        ),
    ]
    if used:
        lines.append(
            "Every variant must use each of these variables: "
            + ", ".join(f"{{{{ {v} }}}}" for v in used)
            + "."
        )
    lines.append(
        "It may also use: " + ", ".join(f"{{{{ {v} }}}}" for v in extra) + "."
        if extra
        else "It may use no other variable."
    )
    lines += ["", "Answer with the JSON object only."]
    info = {
        **info,
        "base": base,
        "strategies": list(wanted),
        "tighten": not failed,
        "short_replies": short,
    }
    return VARIANTS_SYSTEM, body + "\n".join(lines) + "\n", info


def parse_variants(text, wanted) -> dict:
    """The advisor's reply as ``{patterns, variants}``; each variant gets its
    requested strategy by position. Raises :class:`RecoError` with a one-line
    reason on a reply that isn't the JSON asked for."""
    from .evaluator import _extract_json

    try:
        data = _extract_json(text or "")
    except json.JSONDecodeError:
        raise RecoError(
            "the advisor's reply is not the JSON object asked for"
        ) from None
    if not isinstance(data, dict):
        raise RecoError("the advisor's reply is not a JSON object")
    items = data.get("variants")
    if not isinstance(items, list):
        raise RecoError("the advisor's reply has no 'variants' list")
    if len(items) != len(wanted):
        raise RecoError(
            f"the advisor wrote {len(items)} variant(s), not the {len(wanted)} asked"
            " for"
        )
    variants = []
    for i, (item, strategy) in enumerate(zip(items, wanted)):
        where = f"variant {i + 1} ({strategy})"
        if not isinstance(item, dict):
            raise RecoError(f"{where} is not a JSON object")
        template = item.get("template")
        if not isinstance(template, str) or not template.strip():
            raise RecoError(f"{where} has no 'template' text")
        system = item.get("system")
        if system is not None and not isinstance(system, str):
            raise RecoError(f"{where}: 'system' is neither text nor null")
        rationale = item.get("rationale")
        if rationale is not None and not isinstance(rationale, str):
            raise RecoError(f"{where}: 'rationale' is not text")
        variants.append(
            {
                "strategy": strategy,
                "rationale": (rationale or "").strip(),
                "template": template,
                "system": system if system and system.strip() else None,
            }
        )
    # Informational only: a malformed pattern is dropped, never the variants.
    patterns = []
    raw = data.get("patterns")
    for p in raw if isinstance(raw, list) else []:
        if isinstance(p, str):
            p = {"pattern": p}
        if not isinstance(p, dict) or not isinstance(p.get("pattern"), str):
            continue
        if not p["pattern"].strip():
            continue
        cases = p.get("cases")
        if isinstance(cases, (str, int)) and not isinstance(cases, bool):
            cases = [cases]
        cases = [
            str(c)
            for c in (cases if isinstance(cases, list) else [])
            if isinstance(c, (str, int)) and not isinstance(c, bool)
        ]
        patterns.append({"pattern": p["pattern"].strip(), "cases": cases})
    return {"patterns": patterns, "variants": variants}


def variant_problem(variant, base, inputs) -> str | None:
    """Why ``variant`` can't run in place of prompt ``base`` on the run's test
    cases (``inputs``: :func:`stored_inputs` / :func:`config_inputs`), or
    ``None``: a Jinja2 syntax error, a variable of the base it drops, one no
    test case provides, or a render that fails on a test case."""
    import jinja2

    from .runner import render_template

    try:
        used = prompt_vars(variant)
    except jinja2.TemplateSyntaxError as exc:
        return f"Jinja2 syntax error: {exc.message} (line {exc.lineno})"
    needed = prompt_vars(base)
    dropped = sorted(needed - used)
    if dropped:
        names = ", ".join(f"{{{{ {v} }}}}" for v in dropped)
        return (
            f"drops the base prompt's variable{'s' if len(dropped) > 1 else ''} {names}"
        )
    unknown = sorted(used - needed - provided_vars(inputs))
    if unknown:
        names = ", ".join(f"{{{{ {v} }}}}" for v in unknown)
        return f"uses {names}, which the test cases don't all provide"
    for tc in inputs.get("test_cases") or []:
        try:
            render_template(variant, inputs.get("variables"), tc)
        except Exception as exc:  # noqa: BLE001 — any render failure
            return (
                f"fails to render for test case '{tc['id']}':"
                f" {type(exc).__name__}: {exc}"
            )
    return None


# A number keeps its decimal or thousands separators (9.90, 1,200, 12.5):
# one token, as a price or a count is one value.
_NUMBER = re.compile(r"\d+(?:[.,]\d+)+")
_WORD = re.compile(rf"{_NUMBER.pattern}|\w+")
LEAK_WORDS = 6  # a run of this many words shared with a test case is a leak
LEAK_SHOWN = 60  # characters of the shared text shown


def _words(text) -> list:
    """Casefolded word tokens: punctuation and whitespace drop out, except a
    number's inner ``.`` / ``,`` (``9.90`` is one token)."""
    return _WORD.findall(text.casefold())


def _strings(value):
    """The text of every leaf of a (JSON-like) value; keys are not data."""
    if isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _strings(v)
    elif value is not None and not isinstance(value, bool):
        yield str(value)


def case_texts(record, inputs) -> dict:
    """Per test-case id, the texts a prompt must not copy: its variables, its
    expected output (from the record), its judge criteria and reference."""
    texts: dict = {}
    for tc in inputs.get("test_cases") or []:
        for key in ("variables", "criteria", "reference"):
            texts.setdefault(tc["id"], []).extend(_strings(tc.get(key)))
    for combo in record["results"]:
        for tc in combo["test_cases"]:
            if tc.get("expected") is not None:
                texts.setdefault(tc["id"], []).extend(_strings(tc["expected"]))
    return {cid: list(dict.fromkeys(t)) for cid, t in texts.items()}


def _distinctive(token) -> bool:
    """A number of 3+ digits, separators aside (``123``, ``9.90``, ``1,200``,
    ``12.5`` — not ``1.0`` or ``0.5``, which state general rules), or a token
    of 4+ characters mixing letters and digits (``staff50``): too specific to
    be a general rule."""
    if token.isdigit() or _NUMBER.fullmatch(token):
        return sum(c.isdigit() for c in token) >= 3
    return (
        len(token) >= 4
        and any(c.isdigit() for c in token)
        and any(c.isalpha() for c in token)
    )


def _prompt_text(prompt) -> str:
    return prompt["template"] + "\n" + (prompt.get("system") or "")


def _grams(words) -> set:
    return {
        tuple(words[i : i + LEAK_WORDS]) for i in range(len(words) - LEAK_WORDS + 1)
    }


def _shown(text) -> str:
    return text if len(text) <= LEAK_SHOWN else text[: LEAK_SHOWN - 1] + "…"


def leaks(variant, base, texts) -> list:
    """Test-case text the variant holds and the base prompt doesn't: runs of
    :data:`LEAK_WORDS` words or more (casefolded, punctuation ignored), and
    distinctive tokens (:func:`_distinctive`). ``texts`` is
    :func:`case_texts`. Returns ``[{case, text}]``; the variant is kept, its
    leaks are flagged."""
    words = _words(_prompt_text(variant))
    base_words = _words(_prompt_text(base))
    base_grams = _grams(base_words)
    found = []
    for cid, strings in texts.items():
        case_words = [_words(s) for s in strings]
        grams = set().union(*(_grams(w) for w in case_words)) - base_grams
        spans: list = []
        for i in range(len(words) - LEAK_WORDS + 1):
            if tuple(words[i : i + LEAK_WORDS]) in grams:
                end = i + LEAK_WORDS
                if spans and i <= spans[-1][1]:
                    spans[-1][1] = end
                else:
                    spans.append([i, end])
        shared = [" ".join(words[a:b]) for a, b in spans]
        tokens = set().union(*(set(w) for w in case_words)) - set(base_words)
        shared += sorted(
            {t for t in words if t in tokens and _distinctive(t)}
            - {t for s in shared for t in s.split()}
        )
        found += [{"case": cid, "text": _shown(s)} for s in dict.fromkeys(shared)]
    return found


def size(prompt) -> tuple[int, int]:
    """``(characters, estimated tokens)`` of a prompt's template and system
    message: estimate's 4-characters-per-token rule."""
    text = prompt["template"] + (prompt.get("system") or "")
    return len(text), max(1, math.ceil(len(text) / 4)) if text else 0


def length_change(variant, base) -> dict:
    """The variant's size against the base's: ``chars``, ``tokens``,
    ``base_chars``, ``base_tokens`` and ``percent`` (characters, rounded;
    ``None`` for an empty base)."""
    chars, tokens = size(variant)
    base_chars, base_tokens = size(base)
    percent = round((chars - base_chars) / base_chars * 100) if base_chars else None
    return {
        "chars": chars,
        "tokens": tokens,
        "base_chars": base_chars,
        "base_tokens": base_tokens,
        "percent": percent,
    }


def edited_prompts(ran, current) -> list[str]:
    """The ids of the prompts whose text differs between the run (``ran``) and
    the config (``current``), in the config's order."""

    def text(prompt):
        # Jinja drops a final newline: `|` and `|-` send the same prompt.
        template, system = prompt.get("template"), prompt.get("system")
        return (template or "").removesuffix("\n"), (system or "").removesuffix("\n")

    before = {p["id"]: text(p) for p in ran}
    return [p["id"] for p in current if before.get(p["id"], text(p)) != text(p)]


def fmt_length(change) -> str:
    """``1,240 → 520 chars (-58 %)``."""
    text = f"{change['base_chars']:,} → {change['chars']:,} chars"
    if change["percent"] is not None:
        text += f" ({change['percent']:+d} %)".replace("+0 %", "0 %")
    return text


def variant_ids(base, wanted, taken) -> list:
    """``<base>-<strategy>`` (``<base>-alt-<n>`` for the alternatives), with
    ``-2``, ``-3`` … against ``taken`` ids and each other."""
    seen = set(taken)
    ids, alt = [], 0
    for strategy in wanted:
        if strategy == "alternative":
            alt += 1
            stem = f"{base}-alt-{alt}"
        else:
            stem = f"{base}-{strategy}"
        pid, n = stem, 1
        while pid in seen:
            n += 1
            pid = f"{stem}-{n}"
        seen.add(pid)
        ids.append(pid)
    return ids


def variants_file_name(run_id, model) -> str:
    """``<run_id>.variants-<model>.md``: the first report of a run and advisor
    (``main`` numbers the next ones ``-2``, ``-3`` …, never overwriting)."""
    return f"{run_id}.variants-{reporter._slugify(model)}.md"


def _fence(text) -> str:
    """A backtick fence longer than any run of backticks in ``text``."""
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


def _block(text, lang="") -> list:
    fence = _fence(text)
    return [f"{fence}{lang}", text.rstrip("\n"), fence]


def variants_markdown(
    record,
    model,
    info,
    result,
    generated,
    *,
    max_tokens,
    limit=None,
    parsed=None,
    kept=(),
    dropped=(),
    out_path=None,
    error=None,
) -> str:
    """The saved report of a variants call: the run, the call, the patterns,
    each kept variant (strategy, length, rationale, leaks, full text), the
    dropped ones and why; with ``error``, the reason and the raw reply."""
    shown = (
        f"{info['included']} of {info['failures']}"
        if info["included"] < info["failures"]
        else str(info["failures"])
    )
    lines = [
        f"# Prompt variants — {record['benchmark']}",
        "",
        f"- **Run ID:** {record.get('run_id') or record['timestamp']}",
        f"- **Advisor model:** {model}",
        f"- **Generated:** {generated}",
        f"- **Base prompt:** {info['base']}",
        f"- **Strategies:** {', '.join(info['strategies'])}",
        f"- **Failed cases sent:** {shown}",
    ]
    if info["errors"]:
        lines.append(
            f"- **Pipeline errors left out:** {info['errors']} (not prompt failures)"
        )
    lines.append(f"- **Advisor call:** {call_summary(result)}")
    if out_path:
        lines.append(f"- **New benchmark:** {out_path}")
    lines.append("")
    if info.get("tighten"):
        lines += [
            (
                "> No case of the base prompt failed: the `fix` variant tightens and"
                " clarifies it instead."
            ),
            "",
        ]
    lines += [
        (
            "> ⚠ These variants were written from the results of these same test"
            " cases: a gain on them may not carry over. Confirm it on new inputs"
            " before shipping."
        ),
        "",
    ]
    if result.get("finish_reason") == "length":
        hint = budget_hint(model, max_tokens, limit).replace(
            "advanced_reco.max_tokens", "`advanced_reco.max_tokens`"
        )
        lines += [f"> ⚠ The reply was cut off at {max_tokens} tokens: {hint}.", ""]
    if error:
        lines += [
            "## The reply could not be used",
            "",
            f"{error[:1].upper()}{error[1:]}.",
            "",
            "## Raw reply",
            "",
            *_block(result.get("response") or ""),
            "",
        ]
        return "\n".join(lines)
    patterns = (parsed or {}).get("patterns") or []
    if patterns:
        lines += ["## Failure patterns", ""]
        for p in patterns:
            cases = f" — {', '.join(p['cases'])}" if p["cases"] else ""
            lines.append(f"- {p['pattern']}{cases}")
        lines.append("")
    lines += ["## Variants", ""]
    for v in kept:
        lines += [
            f"### `{v['id']}` ({v['strategy']})",
            "",
            (
                f"- **Length:** {fmt_length(v['change'])}, about"
                f" {v['change']['base_tokens']:,} → {v['change']['tokens']:,} tokens"
            ),
        ]
        if v["rationale"]:
            lines.append(f"- **Rationale:** {v['rationale']}")
        for leak in v["leaks"]:
            lines.append(
                f"- ⚠ **Possible leak** of test case `{leak['case']}`: “{leak['text']}”"
            )
        lines += ["", "Template:", "", *_block(v["template"], "jinja"), ""]
        if v.get("system"):
            lines += ["System message:", "", *_block(v["system"]), ""]
    if dropped:
        lines += ["## Dropped variants", ""]
        lines += [f"- **{d['strategy']}**: {d['reason']}" for d in dropped]
        lines.append("")
    return "\n".join(lines)
