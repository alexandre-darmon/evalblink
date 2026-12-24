# Configuration

A benchmark is one YAML file. Only `name`, `models`, `prompts` and `test_cases` are required; everything else has a default. Run `evalblink validate <file>` after every edit: it checks every key offline, suggests the right name for a typo (`qualty_threshold` → `quality_threshold`) and trial-renders every prompt against every test case.

This page covers the keys and what a run reports. Every accepted value and every check `validate` runs are in the [configuration reference](reference.md#configuration-reference).

- [Every key in one annotated file](#every-key-in-one-annotated-file)
- [Top-level keys](#top-level-keys)
- [Environment variables](#environment-variables)
- [Test cases from a file](#test-cases-from-a-file)
- [Evaluation modes](#evaluation-modes)
- [Three thresholds](#three-thresholds)
- [Numbers you can trust](#numbers-you-can-trust)
- [What a run prints](#what-a-run-prints)

To have an AI assistant write the file from tests you already have, use [this prompt](config-prompt.md).

## Every key in one annotated file

```yaml
# benchmark.yaml — every key, with its default when it has one.
name: "Ticket triage"                   # shown in reports; `compare` pairs runs of the same name

models:                                 # one row per model × prompt
  - "openai/gpt-4o-mini"                # OpenRouter: vendor/model (needs OPENROUTER_API_KEY)
  - "ollama:qwen3:8b"                   # local: ollama: / lmstudio: / llamacpp: / vllm: (no key)
  # - "anthropic:claude-haiku-5-5"      # a vendor's own API: openai: / anthropic: (its key)
  # - "custom:mistral-large"            # a server you declare under providers: (a company gateway)

# providers:                            # only for a server that isn't built in, or a built-in one that moved
#   custom:                             # any lowercase name; models are "custom:<name on the server>"
#     base_url: "${CUSTOM_URL}"         # the API root, before /chat/completions; ${VAR} reads the environment
#     api_key_env: CUSTOM_API_KEY       # the variable's NAME, never the key
#     api_key_header: X-API-Key         # default: Authorization
#     api_key_prefix: ""                # default: "Bearer" in Authorization, nothing elsewhere
#     headers: {X-Team: "evals"}        # sent with every request
#     ca_bundle: certs/company-ca.pem   # your company's CA (PEM, relative to this file), or `system`
#     check_models: false               # true: check model names against GET /models first (built-in servers: true)
#     timeout: 600                      # seconds per attempt
#     concurrency: 4                    # requests at a time to this server (built-in local servers: 1)
#     request_interval: 0               # seconds between two requests to this server
#     pricing: {"*": {input: 1.00, output: 4.00}}  # USD per million tokens, for --dry-run and the run's costs (default: none: $0 unless the server reports usage.cost)

inference:                              # the same for every candidate call (not the judge)
  temperature: 0                        # default 0: with the cache, a rerun is reproducible
  max_tokens: 1024                      # default 100; reasoning models need 1024–2048 even for a label
  # top_p: 0.9                          # request parameters, sent only when set
  # seed: 42
  # response_format: json_object        # or {type: json_schema, json_schema: {name: …, schema: {…}}}
  # extra_body: {top_k: 20}             # any other request-body field

evaluation: exact_match                 # the scorer of every test case without its own
                                        # (weighted_match needs a mapping of settings here instead)
judge:                                  # for llm_judge cases
  model: "google/gemini-2.5-flash-lite" # required: another vendor than the candidates
  threshold: 0.70                       # default 0.70: the judge's 1–5 score must be 4 or 5
  max_tokens: 4096                      # default 4096: the judge's own output budget

quality_threshold: 80                   # CI gate (0–100 %): `run` exits 1 below it; error cases count as failures
gate: {model: "openai/gpt-4o-mini"}     # optional: gate this model's best prompt, not the run's best combo
max_cost_usd: 1.00                      # `run --dry-run` exits 1 when the estimate is above it
concurrency: 5                          # default 5: requests at a time, 1–100
request_interval: 0                     # default 0: seconds between two requests to a server (rate limits)
repeats: 1                              # default 1: runs of each case; above 1, flaky cases are reported
keep_awake: true                        # default true: no idle sleep while `run` calls models

advanced_reco:                          # optional: prompt advice from failed cases (see prompt-recommendations.md)
  model: "openai/gpt-oss-20b"           # the advisor: OpenRouter or provider:model
  auto: false                           # default false; true asks it after every run with a failure
  instructions: "Keep the bare-label output."  # context for the advisor
  max_failures: 30                      # default 30: failed cases sent at most
  max_tokens: 8192                      # default 8192: the advisor's output budget
  # prompts: [v1]                       # default: every prompt of the run
  # variants: 3                         # write 3 prompt variants as a new benchmark instead (1-5)

variables:                              # shared by every prompt; a test case's own variables win
  labels: "billing, bug, account, other"

prompts:
  - id: "v1"                            # unique; shown in every table
    system: "You route support tickets."  # optional system message (the judge never sees it)
    template: |                         # Jinja2: {{ variable }}, double braces
      Label this ticket with one of: {{ labels }}. Answer with the label only.

      Ticket: {{ ticket }}

test_cases:                             # this list, or {file: cases.csv, evaluation: exact_match}
  - id: "double_charge"                 # unique
    variables: {ticket: "I was charged twice this month."}
    expected_output: "billing"          # what the scorer checks against
    tags: [billing, easy]               # per-tag pass rates in the report
  - id: "freeze_and_silence"
    variables: {ticket: "The app freezes on export and nobody answered my emails."}
    evaluation: llm_judge               # its own scorer: see Evaluation modes
    criteria: "The reply is the label bug: the freeze is what needs fixing. Anything else fails."
    reference: "bug"                    # optional gold answer shown to the judge
    tags: [bug, edge_case]
```

Templates are Jinja2: `{{ variable }}`, with double braces. Single braces are sent as they are, and `validate` warns about them.

## Top-level keys

| Key | Default | What it does |
|---|---|---|
| `name` | required | The benchmark's name, in reports and results file names; `compare` pairs runs of the same name |
| `models` | required | The models to compare: `vendor/model` on OpenRouter, `provider:model` for a vendor's own API, a local server or a gateway ([connections](connections.md)) |
| `providers` | built-in local servers | Where a `provider:` prefix points: a company gateway, a server on another machine or port |
| `prompts` | required | The prompt versions to compare: `id`, `template`, optional `system` |
| `variables` | none | Values every template can use; a test case's own `variables` override them |
| `test_cases` | required | The cases, inline or from a CSV / TSV / JSONL file |
| `inference` | `temperature: 0`, `max_tokens: 100` | Settings of every candidate call |
| `evaluation` | none | The scorer of every test case without its own ([default scorer](reference.md#default-scorer)), or a mapping with the `weighted_match` settings |
| `judge` | none | The judge of `llm_judge` cases: `model`, `threshold`, `max_tokens` (`evaluation.judge_model`, `judge_threshold` and `judge_max_tokens` in an older file) |
| `quality_threshold` | no gate | The CI gate: the minimum pass rate, in %, for your automated checks (continuous integration) |
| `gate` | the best combo | Which model and/or prompt the gate checks |
| `max_cost_usd` | no budget | The budget `--dry-run` checks |
| `concurrency` | `5` | Requests in flight at once |
| `request_interval` | `0` | Seconds between two requests to one server |
| `repeats` | `1` | Runs of each case, to measure flakiness |
| `advanced_reco` | off | The advisor model for `evalblink advanced-reco` ([prompt recommendations](prompt-recommendations.md)) |
| `keep_awake` | `true` | Keep the machine from idle-sleeping while `run` and `advanced-reco` call models |

Every key, its accepted values and what `validate` checks: [configuration reference](reference.md#configuration-reference).

## Environment variables

Secrets never go in the YAML. evalblink reads them from the environment or from a `.env` file in the folder you run it from (or a parent); a variable already set in the environment wins. Start from [`.env.example`](../.env.example).

| Variable | When you need it |
|---|---|
| `OPENROUTER_API_KEY` | Any OpenRouter model, judge or advisor. Not for `validate`, `--dry-run`, or a run whose models are all local or on a gateway |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` | The vendor's own API: `openai:` or `anthropic:` models |
| The variables your `providers:` name | A gateway's key (`api_key_env: CUSTOM_API_KEY`) and every `${VAR}` in `base_url`, `headers` or `ca_bundle` |
| `HTTPS_PROXY`, `NO_PROXY` | Behind a corporate proxy: put an internal gateway's host in `NO_PROXY` |
| `SSL_CERT_FILE` | A CA bundle for every request (or `ca_bundle` for one provider) |

`run` and `advanced-reco` write `results/` and `.evalblink_cache/` in the folder you run them from. Keep both out of git (`results/*` and `.evalblink_cache/` in `.gitignore`), and commit a results JSON by hand when you want it as a `compare` baseline. Every variable read and every file written: [Environment variables and files](reference.md#environment-variables-and-files).

## Test cases from a file

Past a handful of cases, keep them in a spreadsheet or a JSONL export, next to the YAML:

```yaml
test_cases:
  file: cases/tickets.csv        # or .tsv / .jsonl, relative to the YAML
  evaluation: exact_match        # for rows that don't name their own
```

```csv
id,ticket,expected_output,tags
double_charge,I was charged twice this month.,billing,billing;easy
locked_out,"I can't log in since I changed my password, help.",account,account;medium
```

```json
{"id": "double_charge", "ticket": "I was charged twice this month.", "expected_output": "billing", "tags": ["billing", "easy"]}
{"id": "chat_042", "ticket": "Customer: I can't log in.\nAgent: Did you reset it?", "expected_output": "account"}
```

`id`, `evaluation`, `expected_output`, `criteria`, `reference`, `scorer` and `tags` (`;`-separated in a CSV) are test-case fields; every other column (or JSONL key) is a template variable (`{{ ticket }}`), and every case must have each variable the prompts use. JSONL is the easier format for multi-line text such as conversations. Excel's "CSV UTF-8" and `;`-separated exports work. `evalblink init --csv` writes its starter cases this way. Details: [Test cases from a CSV or JSONL file](reference.md#test-cases-from-a-csv-or-jsonl-file).

## Evaluation modes

Each test case picks its scorer with `evaluation:`, and one benchmark can mix them. A top-level `evaluation: exact_match` is the scorer of every case that names none.

| Mode | Passes when | Cost |
|---|---|---|
| `exact_match` | the reply is the expected label (case, surrounding spaces and invisible characters ignored) | free |
| `contains` / `not_contains` | every / none of the expected texts appears in the reply | free |
| `regex` | a Python regular expression matches the reply | free |
| `json_match` | the reply's JSON has the expected values (extra keys ignored; partial credit shown) | free |
| `json_schema` | the reply's JSON satisfies a JSON Schema | free |
| `python` | your own function says so — `scorer: "scorers.py:my_check"` | free |
| `llm_judge` | a judge model scores the reply ≥ `judge.threshold` against your `criteria` (1–5, chain of thought first, with verbosity and style guardrails and a self-preference warning) | one judge call |
| `weighted_match` | a JSON list of `{use_case, percent, order}` scores above `evaluation.quality_threshold` | free |

```yaml
  - id: "double_charge"
    evaluation: "json_match"
    expected_output: {label: "billing", priority: 1, needs_human: true}
  - id: "short_summary"
    evaluation: "python"
    scorer: "scorers.py:short_summary"   # def short_summary(response, case) -> bool | {"passed", "score", "reason"}
```

Every mode, its options and its edge cases: [Evaluation modes](reference.md#evaluation-modes). Working examples, one per mode: [`benchmarks/`](../benchmarks).

## Three thresholds

Three settings are called thresholds. They coexist in one config and do different jobs:

| Setting | Scale | What it decides |
|---|---|---|
| `quality_threshold` (top level) | 0–100 % | The CI gate (CI as in continuous integration): `run` exits 1 when the best combo's pass rate (or the `gate` combo's) is below it. Cases that hit a pipeline error count as failures here |
| `judge.threshold` | 0–1, default 0.70 | When an `llm_judge` case passes: the judge's 1–5 score is mapped to 0–1, so 0.70 means 4 or 5 |
| `evaluation.quality_threshold` | 0–1 | When a `weighted_match` case passes |

## Numbers you can trust

- **Intervals.** `95% CI` is a 95 % *confidence interval* (nothing to do with the CI gate): the range where the true score plausibly is, given how few or many test cases measured it. 48/50 reads `96.0% (87–99)`. The recommendation and `compare` flag differences that are **within noise**, with a paired test on the test cases both sides answered.
- **Repeats.** `repeats: 3` runs every case three times. Models aren't deterministic, even at `temperature: 0`: the score covers every repeat, and cases whose repeats disagree are reported as **flaky**. Repeats don't narrow the interval: more test cases do.
- **Latency.** Every call's latency is measured (retries and backoff excluded): p50 per combo in the table, p50 and p95 in the report, the **Fastest** combo in the recommendation, and the change in `compare`.
- **Pipeline errors are not failures.** A timeout, an unusable judge reply or a crashing scorer is counted apart and excluded from the score; the CI gate counts it as a failure, so a broken run can't pass.
- **Small test sets.** Under 30 test cases, `run` says that only large differences show, and suggests 50 or more.

How each number is computed: [Statistics](reference.md#statistics-intervals-noise-and-repeats) and [Latency](reference.md#latency). How many cases you need for the precision you want: [Design your test set](guides/01_design_your_test_set.md).

## What a run prints

An illustrative run of 50 test cases, 3 models × 2 prompts, with `quality_threshold: 85`, in which three calls timed out. The figures are made up to show every part of the output; `evalblink demo` replays a real, smaller run.

![Results of evalblink run: a progress line per case, a table of six model and prompt combinations with score and 95% interval, pass count, errors, tokens, cost and p50 latency, quality by tag, precision and recall per label, a recommendation with the combos within noise and the fastest one, and a PASS verdict.](assets/run-output.svg)

<details>
<summary>Full output as text</summary>

```
Running 300 cases (3 models × 2 prompts × 50 test cases), 5 at a time
[  1/300] openai/gpt-4o-mini / v1 / conv_001  pass  0.58s
[  2/300] openai/gpt-4o-mini / v1 / conv_002  fail  0.66s
…
[ 48/300] openai/gpt-4o-mini / v1 / conv_048  ⚠ API error: OpenRouter request timed out after 4 attempt(s) (120 s each, the default for OpenRouter).
…
                    Customer Support Classification — 2026-06-10_143205_customer-support-classification
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━┓
┃ Model                        ┃ Prompt ┃ Score (95% CI) ┃ Pass/Scored ┃ Errors ┃ Tokens in/out ┃      Cost ┃ p50 latency ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━┩
│ openai/gpt-4o-mini           │ v1     │  87.8% (76–94) │       43/49 │      1 │      4018/294 │ $0.000784 │      0.61 s │
│ openai/gpt-4o-mini           │ v2     │  90.0% (79–96) │       45/50 │      0 │      5000/300 │ $0.000960 │      0.71 s │
│ anthropic/claude-sonnet-4.6  │ v1     │  94.0% (84–98) │       47/50 │      0 │      4100/300 │ $0.017500 │      1.54 s │
│ anthropic/claude-sonnet-4.6  │ v2     │  96.0% (87–99) │       48/50 │      0 │      5000/300 │ $0.021000 │      1.53 s │
│ mistralai/mistral-small-2603 │ v1     │  85.4% (73–93) │       41/48 │      2 │      3936/288 │ $0.000768 │      0.52 s │
│ mistralai/mistral-small-2603 │ v2     │  88.0% (76–94) │       44/50 │      0 │      5000/300 │ $0.000960 │      0.50 s │
└──────────────────────────────┴────────┴────────────────┴─────────────┴────────┴───────────────┴───────────┴─────────────┘
             QUALITY BY TAG — best combo
          (anthropic/claude-sonnet-4.6 / v2)
┏━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━┓
┃ Tag         ┃ Cases ┃ Quality ┃ Errors ┃           ┃
┡━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━┩
│ edge_case   │     5 │     60% │      0 │ ⚠️        │
│ non_english │     4 │     50% │      0 │ few cases │
│ billing     │    12 │    100% │      0 │           │
│ easy        │    30 │    100% │      0 │           │
│ medium      │    15 │    100% │      0 │           │
└─────────────┴───────┴─────────┴────────┴───────────┘
           LABELS — best combo (anthropic/claude-sonnet-4.6 / v2)
┏━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━┳━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Label     ┃ Cases ┃ Precision ┃ Recall ┃   F1 ┃ Most often given instead ┃
┡━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━╇━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ account   │    14 │       93% │    93% │  93% │ billing (1)              │
│ billing   │    12 │       92% │   100% │  96% │ —                        │
│ other     │     8 │      100% │    88% │  93% │ account (1)              │
│ technical │    16 │      100% │   100% │ 100% │ —                        │
└───────────┴───────┴───────────┴────────┴──────┴──────────────────────────┘
Macro F1 96% · accuracy 96% over 50 case(s), 4 labels. Confusion matrix: the Markdown report.

RECOMMENDATION
Best quality : anthropic/claude-sonnet-4.6 / v2 (96.0%, 95% CI 87–99%)
Within noise : anthropic/claude-sonnet-4.6 / v1 (94.0%), openai/gpt-4o-mini / v2 (90.0%) and 3 more — not distinguishable from the best at 95%; add test cases to separate them.
Best value   : openai/gpt-4o-mini / v1 (87.8% · $0.0008/run)
Fastest      : mistralai/mistral-small-2603 / v2 (p50 0.50 s · 88.0%)
3 pipeline error(s) excluded from scoring.
⚠️  Warning  : edge_case quality is below 70%.
Results saved to results/2026-06-10_143205_customer-support-classification.json
Markdown report saved to results/2026-06-10_143205_customer-support-classification.md

⚠  3 of 300 case(s) hit a pipeline error (API error) and are excluded from scores.

PASS: best score meets quality_threshold (85).
```

</details>

Read it this way:

- **Score (95% CI)** is the pass rate over the cases that could be scored, then its confidence interval: the range where the true score on cases like yours plausibly is.
- **Errors** are the cases that got no score: the API call failed, or the judge's reply was unusable, so there was no answer to grade. They are left out of the score, never counted as wrong answers. The docs also call them *pipeline errors*.
- **Within noise** means too close to call: the gap with the best one is small enough to be luck. Here, with 50 cases, five combos tie: pick on cost (**Best value**) or speed (**Fastest**), or add cases.
- **Quality by tag** shows where the best combo breaks: a 96 % average can hide 60 % on edge cases. Under 70 % a tag gets a warning, or `few cases` when it has fewer than 5: a lead, not a measure.
- **Labels** appears when the expected outputs are labels (`exact_match`, or a text field of `json_match` / `weighted_match` rows, one or several per case): per label, how often the model is right when it gives it (**Precision**), how many of its cases it gets (**Recall**), both together (**F1**), and what it most often gave instead. When something stands out, a **TO FIX FIRST** list says what to change in the prompt: a format problem, the label pair most often confused, a label missed or overused, too many labels per reply. Here nothing does: one `account` message was labeled `billing`, once. The Markdown report adds every combo's confusions.
- The last line is the CI gate. Progress goes to stderr and results to stdout, so `evalblink run bench.yaml > results.txt` keeps only the results.

The methodology guide [Read your results](guides/03_read_your_results.md) goes further: pipeline errors first, then intervals, ties, tags and the failed cases.
