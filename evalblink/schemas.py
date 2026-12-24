"""Data shapes for evalblink — config and result dicts.

TypedDicts for type-checking and IDE autocomplete only; zero runtime effect.
Runtime validation is handled by ``validator.validate()``, which is called
explicitly at the CLI boundary (``cmd_run``, ``cmd_validate``). Plain dicts
flow through the whole pipeline unchanged.

No Pydantic — the validator produces explicit, actionable error messages that
Pydantic's generic ValidationError cannot match for YAML config authoring.
"""

from __future__ import annotations

from typing import Any, TypedDict

# How a pipeline-error case (match_score is None) reads in run progress and
# the Markdown table.
ERROR_LABELS = {
    "api_error": "API error",
    "judge_api_error": "judge API error",
    "judge_error": "judge error",
    "internal_error": "internal error",
    "scorer_error": "scorer error",
}

# Bumped whenever the persisted run-record shape changes incompatibly. Written
# into every record by ``reporter._build_data`` and read by ``compare`` so it can
# degrade gracefully across versions instead of hard-blocking. Legacy records
# written before this field existed are treated as version 0.
# v2 (additive): per-case `latency_s` and `sample`; per-combo `score_ci`,
# `latency_p50_s` / `latency_p95_s` / `latency_mean_s`, `repeats`, `flaky`.
# v3 (additive): top-level `prompts`, `variables` and `test_cases` — the
# templates and test-case inputs that ran, read by `advanced-reco`.
# v4 (additive): per-combo `labels` — per label field, precision / recall / F1,
# confusions and findings (`labels.metrics`); per-case `parts` of weighted_match.
# Optional fields added since without a bump, as `compare` reads none of them (a
# bump makes it note that the versions differ): per-case `from_cache`,
# `judge_from_cache` and `spent_unknown`, `insights.cache`, and `few` per row of
# `insights.tag_breakdown`.
SCHEMA_VERSION = 4

# Applied when a config omits ``inference:`` or one of its keys. Shared by the
# runner, reporter, estimator and validator so they can never disagree.
DEFAULT_TEMPERATURE = 0
DEFAULT_MAX_TOKENS = 100
# The judge reasons before its JSON verdict; reasoning models (e.g. the free
# nemotron-3.5-lightning, 2k-6k) need thousands of tokens. `judge.max_tokens`.
DEFAULT_JUDGE_MAX_TOKENS = 4096


# ----------------------------------------------------------------------------
# Config side — the shape of a parsed benchmark YAML file.
# ----------------------------------------------------------------------------


def setting(block: dict, key: str, default):
    """``block[key]``, or ``default`` when it is absent or left empty (null)."""
    value = block.get(key)
    return default if value is None else value


class InferenceConfig(TypedDict, total=False):
    temperature: float
    max_tokens: int
    # Sent as is in each candidate call's body (never the judge's).
    top_p: float
    seed: int
    response_format: str | dict  # "json_object", or {type: json_schema, json_schema}
    extra_body: dict  # more body fields; not model / messages / the keys above


class EvaluationParam(TypedDict, total=False):
    """One weighted dimension for ``weighted_match`` (use_case / percent / order)."""

    name: str
    weight: float
    tolerance: float


class EvaluationConfig(TypedDict, total=False):
    # weighted_match
    quality_threshold: float
    variables: list[EvaluationParam]
    # llm_judge
    judge_model: str
    judge_threshold: float
    judge_max_tokens: int


class JudgeConfig(TypedDict, total=False):
    """The ``judge:`` block; ``dataset.settle`` copies it to ``evaluation``."""

    model: str
    threshold: float
    max_tokens: int


class Prompt(TypedDict, total=False):
    id: str
    system: str
    template: str


class TestCase(TypedDict, total=False):
    id: str
    variables: dict[str, Any]
    evaluation: str  # a TEXT_CHECKS key (exact_match, contains, not_contains,
    # regex) | "json_match" | "json_schema" | "python" | "weighted_match" | "llm_judge"
    expected_output: Any
    criteria: str
    scorer: str  # python: "scorers.py:function", relative to the YAML
    tags: list[str]


class ProviderConfig(TypedDict, total=False):
    """One ``providers:`` entry. Text settings may read ``${VAR}``."""

    base_url: str  # the API root, e.g. https://gateway/v1
    api_key_env: str  # the variable holding the key
    api_key_header: str  # default Authorization
    api_key_prefix: str  # default "Bearer" in Authorization, none elsewhere
    headers: dict[str, str]  # sent with every request
    ca_bundle: str  # a PEM file (relative to the YAML) or "system"
    # `run` checks GET /models lists each model: default true for a built-in
    # server, false (no request) for a provider you add
    check_models: bool
    concurrency: int  # default 1 for a built-in server, the run's for others
    timeout: float  # seconds per request (default 600)
    request_interval: float  # seconds between two requests (default: the run's)
    # model name (or "*") -> {input, output}, USD per million tokens
    pricing: dict[str, dict[str, float]]


class BenchmarkConfig(TypedDict, total=False):
    name: str
    providers: dict[str, ProviderConfig]
    inference: InferenceConfig
    evaluation: EvaluationConfig  # or a scorer name, the cases' default
    judge: JudgeConfig
    prompts: list[Prompt]
    models: list[str]
    variables: dict[str, Any]
    test_cases: list[TestCase]
    repeats: int  # runs of each model × prompt × test case (default 1)
    request_interval: float  # seconds between two requests to a server (default 0)
    keep_awake: bool  # hold off idle sleep during `run` (default true)


# ----------------------------------------------------------------------------
# Result side — the shape produced by a run and written to disk.
# ----------------------------------------------------------------------------


class RequestResult(TypedDict):
    """A single OpenRouter completion plus its usage accounting."""

    response: str
    prompt_tokens: int
    completion_tokens: int
    cost: float
    latency_s: float | None  # the successful attempt's wall time


class TestCaseResult(TypedDict, total=False):
    id: str
    tags: list[str]
    evaluation: str
    match_result: bool
    match_score: float | None
    response: str
    reasoning: str | None
    expected: Any
    prompt_tokens: int
    completion_tokens: int
    cost: float
    judge_prompt_tokens: int
    judge_completion_tokens: int
    judge_cost: float
    total_cost: float
    cost_unknown: bool  # only when a call has no price (total_cost leaves it out)
    from_cache: bool  # the candidate's reply; absent when it gave none
    judge_from_cache: bool  # the judge's reply; absent when it gave none
    spent_unknown: bool  # only when a call this run made (not cached) has no price
    latency_s: float | None  # candidate call; None for an API error
    parts: dict[str, float] | None  # weighted_match: use_case / percent / order
    sample: int  # repeat index, only with `repeats` > 1


class LabelRow(TypedDict):
    label: str
    support: int  # scored replies expecting this label (each repeat counts)
    predicted: int  # scored replies giving it
    correct: int
    cases: int  # distinct test cases expecting it
    cases_given: int  # distinct test cases whose reply gave it
    precision: float | None  # 0-1; None when never given
    recall: float | None  # 0-1; None when none of its cases was scored
    f1: float | None  # 0-1; None when none of its cases was scored


class Confusion(TypedDict):
    expected: str
    # single: the label given (None: not a label); multi: a label given in
    # the same case (None: a made-up label, not_a_label, or nothing given in
    # its place)
    predicted: str | None
    count: int  # scored replies
    cases: int  # distinct test cases
    not_a_label: bool


class LabelField(TypedDict, total=False):
    """One label field of a combo (``labels.metrics``)."""

    field: str | None  # None: the exact_match label itself
    mode: str  # exact_match / json_match / weighted_match
    kind: str  # single (one label per case) / multi (several)
    cases: int  # scored test cases
    replies: int  # scored replies (more than cases with repeats)
    labels: list[LabelRow]  # alphabetical
    confusions: list[Confusion]  # most frequent first
    macro_f1: float  # 0-1, over the labels with an f1
    unreadable: int  # replies with no readable JSON
    missing: int  # readable replies without the field
    invented: list[dict]  # [{value, count}]: labels no case expects
    findings: list[str]  # what to fix first, most important first
    # single
    matrix: list[list[int]]  # rows: expected; columns: labels, then not a label
    other: int  # replies that were not a label
    several: int  # replies giving several labels
    accuracy: float  # 0-1
    example: str | None  # a reply that was not a label
    # multi
    micro_f1: float
    exact_sets: float  # share of cases whose label set is exactly right
    avg_expected: float  # labels per case
    avg_given: float
    extras: list[dict]  # [{label, count}]: given on top of every right label
    duplicates: int  # replies repeating a label


class RunResult(TypedDict, total=False):
    model: str
    prompt_id: str
    success: int
    total: int
    score: float | None  # None when no case was scored (every case a pipeline error)
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost: float
    cost_unknown: bool  # only when a case has it
    score_ci: list[float] | None  # 95 % Wilson interval on score, in %
    latency_p50_s: float | None
    latency_p95_s: float | None
    latency_mean_s: float | None
    repeats: int
    flaky: list[str]  # test-case ids whose repeats disagree
    labels: list[LabelField]  # v4; [] unless a labeling task
    test_cases: list[TestCaseResult]


class TestCaseInput(TypedDict, total=False):
    """A test case's inputs as stored in a v3 record (``reporter.run_inputs``)."""

    id: str
    variables: dict[str, Any]
    criteria: str
    reference: str
    scorer: str


class RunRecord(TypedDict, total=False):
    """The full record persisted to ``results/<run_id>.json`` by the reporter.

    ``schema_version`` is what ``compare`` reads to stay backward-compatible; a
    record missing the field predates it and is treated as version 0.
    """

    schema_version: int
    run_id: str
    benchmark: str
    judge_model: str | None
    temperature: float
    max_tokens: int
    quality_threshold: float | None
    # The llm_judge pass mark in force (the configured one, else 0.70); None
    # when no case was judged. Absent from records written before 0.2.1.
    judge_threshold: float | None
    timestamp: str
    filters: dict[str, Any] | None  # `run --model/--prompt/--tag/--limit`
    # v3: what ran — the prompts (id, template, system), the global variables,
    # and each test case's id plus its own variables / criteria / reference /
    # scorer (its expected output is in each result). Absent before v3.
    prompts: list[Prompt]
    variables: dict[str, Any]
    test_cases: list[TestCaseInput]
    results: list[RunResult]
    insights: dict[str, Any] | None
