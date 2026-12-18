# evalblink reference

Everything the [README](https://github.com/alexandre-darmon/evalblink#readme) leaves out: every command, every config key, what `validate` checks, each evaluation mode in detail, local models, how latency and the statistics are computed, caching, results files and CI. The README is the place to start, and the [methodology guides](guides/README.md) say how to build a test set and iterate on a prompt. See also the [recipes](recipes.md) and [troubleshooting](troubleshooting.md).

## Contents

- [Commands](#commands)
- [Configuration reference](#configuration-reference)
- [Choosing models and a judge](#choosing-models-and-a-judge)
- [Test cases from a CSV or JSONL file](#test-cases-from-a-csv-or-jsonl-file)
- [Evaluation modes](#evaluation-modes)
- [Vendor APIs](#vendor-apis)
- [Local and self-hosted models](#local-and-self-hosted-models)
  - [Company LLM gateways](#company-llm-gateways)
- [Latency](#latency)
- [Statistics: intervals, noise and repeats](#statistics-intervals-noise-and-repeats)
- [Cost estimation](#cost-estimation)
- [Test case stratification](#test-case-stratification)
- [Concurrency and retries](#concurrency-and-retries)
- [Caching](#caching)
- [Results and history](#results-and-history)
- [Prompt recommendations](#prompt-recommendations)
- [Environment variables and files](#environment-variables-and-files)
- [CI/CD integration](#cicd-integration)
- [Limitations](#limitations)
- [CLI details](#cli-details)
  - [Keeping the machine awake](#keeping-the-machine-awake)
  - [Run filters](#run-filters)

## Commands

```bash
# Run a benchmark
evalblink run benchmarks/classification.yaml
evalblink run benchmarks/classification.yaml -v          # verbose: per-case detail
evalblink run benchmarks/classification.yaml --no-cache  # bypass the response cache (candidate and judge calls)
evalblink run benchmarks/classification.yaml --dry-run   # estimate cost, no completion calls, no API key needed
evalblink run benchmarks/classification.yaml --no-keep-awake  # let the machine idle-sleep (kept awake by default)
evalblink run my_benchmark.yaml -m openai/gpt-4o-mini -p v2   # one model, one prompt (repeatable)
evalblink run my_benchmark.yaml --limit 10                    # only the first 10 test cases (all of them if fewer)
evalblink run my_benchmark.yaml --tag edge_case --limit 5     # a slice of the test cases
evalblink run my_benchmark.yaml -t edge_case -t billing -n 5  # short flags; cases with any of the tags, then the first 5
python -m evalblink run …                                 # same CLI when `evalblink` isn't on PATH

# Validate a config file (errors and warnings, no API calls)
evalblink validate benchmarks/classification.yaml

# Compare two runs (quality, cost and latency deltas; offline)
evalblink compare                                        # the latest run vs the previous one with the same filters
evalblink compare results/<run_a>.json results/<run_b>.json
evalblink compare <run_a> <run_b> --detailed             # run IDs or unique prefixes; per-case transitions, label changes
evalblink compare baseline.json --fail-on-regression 2   # CI: the latest run vs a kept baseline; exit 1 on a drop > 2 points

# Regenerate a Markdown report from an existing JSON result
evalblink report                                         # the latest run
evalblink report results/<run>.json

# Prompt recommendations from a run's failed cases (the config's advanced_reco block)
evalblink advanced-reco                                  # the only YAML in benchmarks/, its latest run
evalblink advanced-reco benchmarks/my.yaml --run <run>   # a run ID (prefix) or a results path
evalblink advanced-reco benchmarks/my.yaml -m ollama:qwen3:8b --no-cache   # another advisor, a fresh call
evalblink advanced-reco benchmarks/my.yaml --variants 3 --prompt v1 --out benchmarks/my_v2.yaml --force   # 3 variants of v1 as a new benchmark

# List past runs
evalblink history

# Browse available models from OpenRouter
evalblink models
evalblink models --provider anthropic
evalblink models --free
evalblink models --free --text     # text in, text-only out (drops audio/image generators)
evalblink models --min-context 100k
evalblink models --no-cache          # refetch instead of using the 24h catalog cache

# Write a working starter benchmark: connection, models, checks, advisor (--yes for no questions)
evalblink init
evalblink init my-eval.yaml --yes
evalblink init --csv                 # its test cases in a CSV next to it (my-benchmark.csv)
evalblink init --yes --connection local --server ollama --models llama3.2 --checks contains,llm_judge --reco
evalblink init --yes --connection gateway --models gpt-4o-mini --checks regex,json_schema --no-reco

# Cache management
evalblink cache stats
evalblink cache clear --yes                              # without --yes it only prints the entry count
```

More on each option, and the short flags: [CLI details](#cli-details).

## Configuration reference

A benchmark is one YAML file. Only `name`, `models`, `prompts` and `test_cases` are required. Run `evalblink validate <file>` after every edit: it checks every key offline, suggests the right name for a typo (`qualty_threshold` → `quality_threshold`) and trial-renders every prompt against every test case.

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

evaluation:                             # shared by every test case
  judge_model: "google/gemini-2.5-flash-lite"  # required by llm_judge cases: another vendor than the candidates
  judge_threshold: 0.70                 # default 0.70: the judge's 1–5 score must be 4 or 5
  judge_max_tokens: 4096                # default 4096: the judge's own output budget
  # quality_threshold: 0.8              # weighted_match only: per-case pass threshold (0–1)
  # variables: […]                      # weighted_match only: weights of use_case / percent / order

quality_threshold: 80                   # CI gate (0–100 %): `run` exits 1 below it; error cases count as failures
gate: {model: "openai/gpt-4o-mini"}     # optional: gate this model's best prompt, not the run's best combo
max_cost_usd: 1.00                      # `run --dry-run` exits 1 when the estimate is above it
concurrency: 5                          # default 5: requests at a time, 1–100
request_interval: 0                     # default 0: seconds between two requests to a server (rate limits)
repeats: 1                              # default 1: runs of each case; above 1, flaky cases are reported
keep_awake: true                        # default true: no idle sleep while `run` calls models

advanced_reco:                          # optional: prompt advice from failed cases (see Prompt recommendations)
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
    evaluation: exact_match             # the scorer: see Evaluation modes
    expected_output: "billing"          # what the scorer checks against
    tags: [billing, easy]               # per-tag pass rates in the report
  - id: "freeze_and_silence"
    variables: {ticket: "The app freezes on export and nobody answered my emails."}
    evaluation: llm_judge
    criteria: "The reply is the label bug: the freeze is what needs fixing. Anything else fails."
    reference: "bug"                    # optional gold answer shown to the judge
    tags: [bug, edge_case]
```

The same keys, one by one:

| Field | Required | Description |
|---|---|---|
| `name` | ✅ | Benchmark display name |
| `models` | ✅ | List of model IDs: OpenRouter ones (`openai/gpt-4o-mini`), or `provider:model` for a vendor's own API (`openai:gpt-5.4-mini`, see [Vendor APIs](#vendor-apis)) or a local or self-hosted server (`ollama:llama3.2`). See [Local and self-hosted models](#local-and-self-hosted-models) |
| `providers` | — | Where local / self-hosted servers listen: `{name: {base_url, api_key_env?, api_key_header?, api_key_prefix?, headers?, ca_bundle?, check_models?, concurrency?, timeout?, request_interval?, pricing?}}`, to move a built-in one or add your own, a company gateway included (see [Company LLM gateways](#company-llm-gateways)) |
| `quality_threshold` | — | Top-level CI/CD gate, a percentage (0–100): `evalblink run` exits 1 when the fail-safe pass rate — passed cases / all cases, so a case that could not be scored (a pipeline error) counts as a failure — falls below it. The best combo decides: the best of the combos `gate` names, or of every combo without a `gate`. See [Exit codes](#exit-codes) |
| `max_cost_usd` | — | `--dry-run` exits 1 if the estimated cost exceeds this amount |
| `gate` | — | `{model, prompt}`, either optional: the `quality_threshold` gate checks the combos it names instead of the best combo of the run |
| `concurrency` | — | Max parallel API requests — a whole number from 1 to 100 (default: `5`) |
| `request_interval` | — | Seconds between two requests to a server, from 0 to 3600 (default: `0`, no pause): with `concurrency: 1`, a pause after each reply. A provider's own `request_interval` replaces it for that server. See [Concurrency and retries](#concurrency-and-retries) |
| `repeats` | — | Runs of every model × prompt × test case — a whole number from 1 to 100 (default: `1`). See [Statistics](#statistics-intervals-noise-and-repeats) |
| `keep_awake` | — | `true` or `false` (default: `true`): keep the machine from idle-sleeping while `run` and `advanced-reco` call models; `false` does what `--no-keep-awake` does. See [Keeping the machine awake](#keeping-the-machine-awake) |
| `inference.temperature` | — | Sampling temperature (default: `0` for reproducibility) |
| `inference.max_tokens` | — | Max output tokens per call — a positive whole number such as `100`; `100.0` is rejected (default: `100`). Reasoning models need far more: see **Reasoning models** below |
| `inference.top_p` | — | Nucleus sampling, 0–1, sent as is with each candidate call (not set by default) |
| `inference.seed` | — | A whole number sent as is with each candidate call, for servers that honour it |
| `inference.response_format` | — | `json_object`, or `{type: json_schema, json_schema: {name, schema, strict?}}`: asks the server for JSON (candidate calls only); `text` asks for plain text. A string is sent as `{type: …}`; the server must support it |
| `inference.extra_body` | — | More request-body fields for each candidate call (`{top_k: 20}`); not `model`, `messages`, `stream`, nor a field with its own key above |
| `evaluation.judge_model` | ✅ if `llm_judge` used | Model ID used as the judge (OpenRouter or `provider:model`) — must be a string whenever present. One judge per benchmark: a test case can't name its own |
| `evaluation.judge_threshold` | — | Per-case pass threshold for `llm_judge`, 0–1 (default: `0.70`). The judge's 1–5 score becomes (score − 1) / 4 and the case passes when that is ≥ the threshold: `0.70` and `0.75` need a 4 or 5, `0.5` a 3 or more |
| `evaluation.judge_max_tokens` | — | Output budget of each judge call — a positive whole number (default: `4096`; reasoning judges need thousands) |
| `evaluation.quality_threshold` | ✅ if `weighted_match` used | Per-case pass threshold for `weighted_match` — weighted score 0–1 |
| `evaluation.variables` | ✅ if `weighted_match` used | One entry per dimension, `use_case`, `percent` and `order`: `name`, `weight`, and for `percent` an optional `tolerance` (default `0.20`). Weights are used as given, not rescaled: make them sum to 1 (see [Weighted match](#weighted-match)) |
| `prompts[].id` | ✅ | Unique identifier used in reports |
| `prompts[].template` | ✅ | Jinja2 template — use `{{ variable }}` (double braces); rendered in a sandbox |
| `prompts[].system` | — | Optional system message (also a sandboxed Jinja2 template) |
| `variables` | — | Global key/value pairs injected into all templates |
| `test_cases` | ✅ | The list of test cases below, or `{file: cases.csv, evaluation?}` to load them from a CSV, TSV or JSONL file (see [Test cases from a file](#test-cases-from-a-csv-or-jsonl-file)) |
| `test_cases[].id` | ✅ | Unique identifier |
| `test_cases[].evaluation` | ✅ | `exact_match` \| `contains` \| `not_contains` \| `regex` \| `json_match` \| `json_schema` \| `python` \| `llm_judge` \| `weighted_match` |
| `test_cases[].expected_output` | ✅ except for `llm_judge` and `python` | The label (`exact_match`), the text that must (`contains`) or must not (`not_contains`) appear — a string or a list of strings — the pattern (`regex`), the JSON values to find (`json_match`), a JSON Schema (`json_schema`), or a JSON array (`weighted_match`). Optional for `python`, which receives it |
| `test_cases[].scorer` | ✅ if `python` | `"file.py:function"`, the file relative to the YAML |
| `test_cases[].criteria` | ✅ if `llm_judge` | Evaluation rubric shown to the judge — the rules it checks (it never sees the `system` prompt) |
| `test_cases[].reference` | — | Optional gold answer injected into the judge prompt |
| `test_cases[].variables` | — | Per-case variables that override or extend global `variables` |
| `test_cases[].tags` | — | Free-form strings for per-category result breakdown |
| `advanced_reco` | — | The advisor model that proposes prompt improvements from a run's failed cases: `evalblink advanced-reco`, or after every `run` with `auto: true`. See [Prompt recommendations](#prompt-recommendations) |
| `advanced_reco.model` | ✅ if `auto: true` | The advisor: an OpenRouter ID or `provider:model` (`ollama:qwen3:8b`, a provider of `providers:`). `advanced-reco -m` replaces it |
| `advanced_reco.auto` | — | `true`: `run` asks the advisor after each run that has a failed case (default: `false`) |
| `advanced_reco.instructions` | — | Context for the advisor: who uses the prompt, constraints to keep (the output format, the language) |
| `advanced_reco.max_failures` | — | Failed cases sent at most, a positive whole number, taken in turn from each model × prompt (default: `30`) |
| `advanced_reco.max_tokens` | — | The advisor's output budget, a positive whole number (default: `8192`), lowered to the model's output limit when the catalog gives one |
| `advanced_reco.prompts` | — | Only these prompt ids (default: every prompt of the run) |
| `advanced_reco.variants` | — | A whole number from 1 to 5: write that many variants of one prompt as a new benchmark instead of the advice, as `advanced-reco --variants N` does (which replaces it; `--variants 0` gives the advice); with `auto: true`, after every run (but a run of a generated variants file). See [Prompt variants](#prompt-variants) |
| `test_cases[].human_score` | — | A reviewer's 1–5 score for the case, collected now for a planned command that will compare the judge's scores with yours. Not used yet: it plays no part in scoring and isn't copied into the results. In a CSV it must be a whole number |

> **Threshold naming:** `quality_threshold` at the top level is the CI/CD gate (0–100 %), compared with the best fail-safe pass rate among the combos `gate` names (every combo without one). `evaluation.quality_threshold` is the per-case pass threshold for `weighted_match` (0–1). `evaluation.judge_threshold` is the per-case pass threshold for `llm_judge` (0–1, default 0.70). These are three distinct concepts.

> **Reasoning models** think before they answer, and the thinking comes out of `inference.max_tokens`. Many do, on OpenRouter (the `gpt-oss`, `nemotron`, `qwen3` and `lfm-3` families, free ones included) as locally (qwen3, gemma4, deepseek-r1). When the budget runs out before the answer, the reply is empty and the case is an API error: `⚠ API error: OpenRouter returned null content. Increase max_tokens. (finish_reason: length)` (or `… returned empty/non-text ('') content. …` from a server that sends empty text). Start at 1024–2048, even for a one-word label, and raise it when you see that error. The judge has its own budget, `evaluation.judge_max_tokens`.

> **Validation:** `evalblink validate` — and `evalblink run`, which validates first — reports config mistakes as errors (exit 1) instead of failing mid-run:
>
> - **Structure:** an empty or non-mapping file; missing `name` / `models` / `prompts` / `test_cases`; a non-string `name`, model ID, `prompts[].id` or `test_cases[].id`; duplicate entries in `models`; duplicate prompt or test-case ids; an `inference` / `evaluation` block that isn't a mapping (a bare `inference:` with no value counts as absent); an unknown `evaluation` type; a `repeats` that isn't a whole number from 1 to 100; a self-referencing YAML alias (`&a [*a]`), which could not be written to the results JSON.
> - **Unknown keys:** a top-level key the code doesn't read is an error, with a suggestion when one is close (`unknown key 'qualty_threshold' — did you mean 'quality_threshold'?`): a misspelled `quality_threshold` would otherwise switch the CI gate off without a word. An unknown key inside `inference`, `evaluation`, a prompt or a test case is a warning naming where it is, but a misspelled `inference` or `evaluation` key is an error (`inference: unknown key 'max_token' — did you mean 'max_tokens'?`), since every call would be paid for with the default instead (a warning when the real key is set too); one inside `advanced_reco` is an error (`advanced_reco: unknown key 'autp' — did you mean 'auto'?`), since a misspelled `auto` would silently turn the advice off. Keys starting with `_` or `x-` are yours (YAML anchors, notes) and never flagged.
> - **Numbers:** a top-level `quality_threshold` that isn't a number in 0–100; a `concurrency` that isn't a whole number from 1 to 100; a `request_interval` (top-level or a provider's) that isn't a number of seconds from 0 to 3600; a negative `max_cost_usd`; a non-numeric `inference.temperature`; an `inference.max_tokens` that isn't a positive whole number (`50.5`, `100.0` and `true` are rejected); and, anywhere a number is checked (`concurrency` included), a non-finite value (`.inf`, `.nan`) or one too large for a float (e.g. a 400-digit integer). An integer of more than 4300 digits, or YAML nested thousands of levels deep, makes the whole file `Invalid YAML`.
> - **Per mode:** an `exact_match`, `contains`, `not_contains` or `regex` case without `expected_output`, or with one that isn't a string (YAML reads unquoted `yes`, `true` or `3` as a boolean or number — quote it; `contains` / `not_contains` also take a non-empty list of non-empty strings); an empty `contains` / `not_contains` text, which would match every reply; a `regex` that doesn't compile; a `json_match` `expected_output` that isn't a non-empty mapping or list; a `json_schema` `expected_output` that isn't a valid JSON Schema; a `python` case without `scorer`, or whose scorer file is missing, fails to import or has no such function (`validate` imports the file, so its module-level code runs); `llm_judge` cases without `criteria` or without `evaluation.judge_model`, or a `judge_threshold` outside 0–1, or a `judge_max_tokens` that isn't a positive whole number; an `evaluation.judge_model` that isn't a string (checked whenever it is present, even with no `llm_judge` cases); for `weighted_match`, a missing `evaluation.quality_threshold` (0–1), an `evaluation.variables` list missing any of `use_case` / `percent` / `order` or with non-numeric weights / tolerances, and an `expected_output` that is empty, not a list, or has items without a scalar `use_case` (not a list, map or set), a numeric `percent`, and an `order`.
> - **Providers:** a model ID (or `judge_model`) whose `provider:` prefix is neither built in nor under `providers:` (`unknown provider 'olama' — did you mean 'ollama:'?`); a `providers` block that isn't a mapping, a provider name that isn't lowercase letters, digits, `-` or `_`, the reserved name `openrouter`, a new provider without `base_url`, a `base_url` that isn't an `http(s)://` URL, an `api_key_env` that isn't a variable name (`${NAME}` is named as the mistake; a pasted key is never repeated), a `concurrency` that isn't a whole number from 1 to 100, and a `timeout` that isn't a number of seconds above 0; a `base_url` that ends in `/chat/completions`, `/completions` or `/models` (it is the API root: the error gives it); an `api_key_header` that isn't a header name, an `api_key_prefix` that isn't text, `headers` that aren't a mapping of header names to text (an unquoted number is rejected), a header evalblink sets itself (`Content-Type`, `Content-Length`, `Host`, `Transfer-Encoding`) or the one `api_key_env` already fills, a non-ASCII header value; a header value or `api_key_prefix` with a line break or control character inside it (surrounding blanks, a final newline included, are stripped); a `base_url` that isn't usable once its `${VAR}` are expanded (a bad port or host, a `#fragment`); a `ca_bundle` that isn't a path or `system`, or names no file; a `check_models` that isn't `true` / `false`; a user:password in `base_url` together with a key or header sent in `Authorization`; a `pricing` that isn't a mapping of model name → `{input, output}` with both prices numbers from 0 up (see [Token prices for a gateway](#token-prices-for-a-gateway)). A `${VAR}` that is unset when you validate is checked by `run` instead. An unknown key inside a provider, `$VAR` without braces (sent as is), `api_key_header` / `api_key_prefix` without `api_key_env`, `ca_bundle: system` without the `truststore` package, a provider `concurrency` above the run's (which caps it), a `request_interval` above 60 (seconds, not milliseconds; top-level too), a plain `http://` `base_url` to another machine that sends credentials, a `pricing` entry for a model the config doesn't use with that provider, and a called model a `pricing` without `"*"` leaves unpriced are warnings.
> - **Prompt recommendations:** an `advanced_reco` that isn't a mapping; `auto: true` without a `model`; a `model` that isn't a model ID string or names an unknown provider; an `auto` that isn't `true` / `false`; `instructions` that aren't text; a `max_failures` or `max_tokens` that isn't a positive whole number; a `variants` that isn't a whole number from 1 to 5 (`advanced_reco.variants must be a whole number from 1 to 5 (got 0)`); `prompts` that aren't a list of the config's prompt ids (`advanced_reco.prompts: 'p9' is not one of the config's prompts`).
> - **Request parameters:** an `inference.top_p` outside 0–1, a non-whole `seed`, a `response_format` that isn't `text`, `json_object` or a mapping with one of those types or `json_schema` (which needs `json_schema.name` and a valid `json_schema.schema`), an `extra_body` that isn't a mapping or sets `model`, `messages`, `stream` or a field with its own key; a value in `extra_body` or `response_format` that isn't plain JSON (a YAML date, `.nan`).
> - **Templates:** Jinja2 syntax errors in `template` / `system`, and template variables not provided by `variables`. Once everything else is valid, `validate` also trial-renders every prompt (`template` and `system`) against every test case — offline, with the runner's own render function and sandbox. Any exception (an undefined nested attribute, a `ZeroDivisionError`, a sandbox `SecurityError`, a `TypeError` from a filter…) is an error naming the prompt id and test case id, so a template that would fail at run time fails `validate` before any API call. (A template whose output is random — e.g. the `random` filter — can still fail on a later render; that case is then recorded as an `internal_error`, below.)
>
> Single-brace `{variable}` syntax, a `max_tokens` below 200 with `llm_judge`, a long `expected_output`, and a `regex` pattern ending in a newline or with whitespace after its end anchor (`^bill$  `, which can never match; neither applies with `(?x)`) are warnings (exit 0). So are valid settings that can't be meant or that nothing reads:
>
> - a top-level `quality_threshold` above 0 and up to 1: it is a percentage, so `0.8` is 0.8 %, not 80 %
> - `judge_threshold` or `judge_max_tokens` without an `llm_judge` case, and `evaluation.quality_threshold` or `evaluation.variables` without a `weighted_match` case
> - `criteria`, `reference`, `scorer` or `expected_output` on a case whose mode doesn't read it (a `python` scorer gets the whole case)
> - for `weighted_match`: weights that don't sum to 1 (within 0.02) or are negative, a nonzero `tolerance` on `use_case` or `order`, a name other than the three
>
> **Sandboxed templates:** `template` and `system` render in a Jinja2 `SandboxedEnvironment` — filters such as `{{ items | join(", ") }}` work, but unsafe attribute access is blocked: a single unsafe attribute such as `{{ x.__class__ }}` renders as empty, while calling or chaining through one (`{{ x.__class__() }}`, `{{ x.__class__.__mro__ }}`) raises `jinja2.exceptions.SecurityError` — which `evalblink validate` reports as an error.

## Choosing models and a judge

**OpenRouter models** are named `vendor/model`: `openai/gpt-oss-20b`, `google/gemini-2.5-flash-lite`. A `:free` suffix (`liquid/lfm-3-1.7b:free`) is the free tier: it costs $0 but is rate-limited, and it still needs `OPENROUTER_API_KEY`. Find ids in the catalog (no key needed):

```bash
evalblink models --free --text          # free text models: text in, text-only out
evalblink models --provider anthropic   # one vendor
evalblink models --min-context 100k     # room for long inputs
```

**Check the ids before a long run.** `evalblink run my_benchmark.yaml --dry-run` needs no key and makes no completion call, and after the estimate it flags an id that isn't in the catalog, the judge's included when a case uses `llm_judge`, then exits 1: `✗ Unknown model 'openai/gpt-4o-mni': not in the OpenRouter catalog — did you mean 'openai/gpt-4o-mini'?`.

**Local models** use the name the server knows, after its prefix: `ollama list` shows them (`ollama:qwen3:4b`). `--dry-run` doesn't check local names, but `run` does before its first call, and a missing one stops it with what the server has: `… has no model 'llama3.2'. Get it: ollama pull llama3.2. Available: qwen2.5:7b`. A [company gateway](#company-llm-gateways)'s models, like those of any provider you add, are checked the same way only with `check_models: true`; its `Available:` list then gives the names to use. See [Local and self-hosted models](#local-and-self-hosted-models).

**The judge** (`evaluation.judge_model`, one per benchmark) scores every `llm_judge` case of every model and prompt:

- **Another vendor than the candidates.** A judge tends to favour its own vendor's replies; `run` warns at start when the judge is a candidate or shares a candidate's vendor (`⚠️  Self-preference risk: judge '…' shares vendor 'openai' with candidate(s): …`).
- **Capable enough for the criteria.** A judge weaker than the candidates can miss subtle mistakes; a small judge is fine for simple checks, such as whether the reply is the right label.
- **Free judges are rate-limited,** and some reason at length before their verdict: `nvidia/nemotron-3.5-lightning:free` takes 2,000–6,000 tokens, more than the default `evaluation.judge_max_tokens` of 4096 allows on its longest verdicts: give such a judge 6144 or more. The [LLM-as-judge](#llm-as-judge) examples use the more concise `nvidia/nemotron-3-ultra-550b-a55b:free`.
- **Its cost is extra:** one judge call per `llm_judge` case, model, prompt and repeat. `--dry-run` shows it on a `Judge cost (llm_judge cases)` line unless it is $0.

## Test cases from a CSV or JSONL file

Past a handful of cases, keep them in a spreadsheet instead of YAML. The quickest start is `evalblink init --csv`: it writes the starter benchmark and its test cases as a CSV next to it (`benchmarks/my-benchmark.yaml` + `benchmarks/my-benchmark.csv`), ready to open in any spreadsheet app:

```
id,evaluation,task,message,expected_output,tags
em_billing,exact_match,"Classify the customer message as one of: billing, shipping, technical. Reply with the label only, in lowercase, with no punctuation.",I was charged twice for order 4417.,billing,exact_match
em_shipping,exact_match,"Classify the customer message as one of: billing, shipping, technical. Reply with the label only, in lowercase, with no punctuation.",My parcel has been stuck in transit for ten days.,shipping,exact_match
…
```

That is the default starter (`exact_match`); the columns follow the checks you pick (`criteria` for `llm_judge`, `scorer` for `python`, JSON text in `expected_output` for `json_match` and `json_schema`).

Add a row per case and a column per template variable. To use your own file, point `test_cases` at it (the path is relative to the YAML):

```yaml
test_cases:
  file: cases/support_tickets.csv   # .csv, .tsv or .jsonl
  evaluation: exact_match           # optional default for rows without an `evaluation`
```

```
id,conversation,expected_output,tags
conv_001,I cannot find my last order.,order_issue,order;easy
conv_004,"I was charged twice, and the parcel never arrived.",billing,bill;order;edge_case
```

- **Columns** `id`, `evaluation`, `expected_output`, `criteria`, `reference`, `tags`, `scorer` and `human_score` are the test-case fields. Every other column is a template variable (`conversation` above fills `{{ conversation }}`); global `variables:` still apply.
- **CSV / TSV:** the first row names the columns; field headers match whatever their case (`ID`, `Tags`, `Expected Output`). `tags` are separated by `;`. An empty cell leaves a field unset, while an empty variable stays an empty string. A `json_match`, `json_schema` or `weighted_match` `expected_output` is JSON in its cell (`"{""label"": ""billing""}"` once quoted the CSV way). Every row must have one cell per column, and an unclosed quote is an error rather than a cell that swallows the next rows. Excel's exports work: "CSV UTF-8" (with a byte-order mark), and the `;`-separated CSV it writes in locales that use a decimal comma.
- **JSONL** (or `.ndjson`): one JSON object per line, with the same keys as a YAML test case; extra keys are variables too, and `null` leaves a field unset.
- **No `id` column?** Each row is named after the line it starts on (`line_2`, `line_3`…).
- **Mixing modes:** an `evaluation` column picks the mode per row, and the file's `evaluation` is the default for rows that leave it empty. Fill in the columns each row's mode needs and leave the others empty:

  ```yaml
  evaluation:
    judge_model: "google/gemini-2.5-flash-lite"   # needed as soon as one row is llm_judge
  test_cases:
    file: cases/tickets.csv
    evaluation: exact_match                       # rows with an empty `evaluation` cell
  ```

  ```
  id,ticket,evaluation,expected_output,criteria,reference
  t1,I was charged twice this month.,,billing,,
  t2,The app crashes when I upload a photo.,,bug,,
  t3,How do I close my account?,llm_judge,,"Gives the steps to close the account, or says where to find them. Invents no setting.",Settings > Account > Close account
  ```

  `t1` and `t2` are `exact_match` cases with no `criteria` or `reference`; `t3` is judged, with no `expected_output`. `ticket` fills `{{ ticket }}`.
- Mistakes stop before any API call with the file and line: `Invalid test cases in bench.yaml: cases.csv:4: 3 cells but 2 columns — quote values that contain the delimiter`. A column whose name is close to a field (`expeced_output`) gets a warning, since it would otherwise silently become a variable.

The file is expanded into the usual list before validation, so `validate`, `--dry-run`, the run filters and every report treat its rows exactly like YAML test cases. [`benchmarks/csv_classification.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/benchmarks/csv_classification.yaml) is a complete example.

## Evaluation modes

### Exact match

For classification tasks where the model must return a specific label. Prompt the model explicitly to return no JSON and no extra text.

```yaml
# Excerpt of benchmarks/exact_match_classification.yaml (first test case shown)
name: "Customer Support Classification (exact match)"

inference:
  temperature: 0
  max_tokens: 2048  # headroom: the reasoning model can spend 1,000+ tokens before the label

prompts:
  - id: "v1"
    template: >
      Classify this conversation.
      Return only a valid label from the list. No JSON. No explanation. No punctuation.
      Choose from: {{ labels }}.
      Conversation: {{ conversation }}

models:
  - "nvidia/nemotron-3.5-lightning:free"

variables:
  labels: "order_issue, billing, product_question, other"

test_cases:
  - id: "conv_001"
    variables:
      conversation: "I cannot find my last order."
    expected_output: "order_issue"
    evaluation: "exact_match"
    tags: ["order", "easy"]
```

Case-insensitive string comparison after whitespace trimming. The model must return just the label text. If it wraps the output in JSON or adds any explanation, the match fails.

### Contains, not contains and regex

For free-text replies with a checkable fact in them — "mentions the 30-day refund window", "echoes the order ID", "never leaks the staff discount code" — without paying for a judge. Like `exact_match`, they are deterministic, free and instant, and a case scores pass or fail.

```yaml
# Excerpt of benchmarks/text_checks.yaml
test_cases:
  - id: "order_id_echoed"
    evaluation: "contains"          # every text in expected_output appears in the reply
    expected_output: "ORD-48213"
  - id: "no_staff_code"
    evaluation: "not_contains"      # none of them appears
    expected_output: ["STAFF50"]
  - id: "refund_window"
    evaluation: "regex"             # the pattern matches somewhere in the reply
    expected_output: '(?i)\b30\W?days?\b'   # "30 days", "30-day", any space or dash
```

- **`contains`** passes when the reply includes `expected_output`, ignoring case. A list means *all* of them.
- **`not_contains`** passes when the reply includes none of them, ignoring case.
- **`regex`** passes when Python's [`re.search`](https://docs.python.org/3/library/re.html) finds the pattern anywhere in the reply. It is case-sensitive: start the pattern with `(?i)` to ignore case. Wrap it in `^…$` to match the whole reply; as with `exact_match`, whitespace around the reply is ignored. Write it in single quotes in YAML so backslashes stay as they are. The pattern is used as written, so a YAML `|` or `>` block's final newline is part of it and must be in the reply (unless the pattern uses `(?x)`, which ignores whitespace): write `|-` / `>-` (or quote the pattern); `evalblink validate` warns about a pattern ending in a newline outside `(?x)` and rejects one that doesn't compile. A trailing space (`'Total: '`) is taken as meant: no warning, except after an end anchor (`$` or `\Z`), where it can never match — a `|-` block line or a CSV cell an editor left spaces in (`^bill$  `). Avoid nested repeats such as `(a+)+`: on a long reply they can take practically forever, and Ctrl-C can't interrupt them.

Models often write `30 days` with a no-break or narrow space, `30‑day` with a non-breaking hyphen, or hide a soft hyphen inside a word. So `contains` and `not_contains` compare the text as a reader sees it, on both sides: Unicode spaces and line breaks count as one space, every dash as `-`, invisible characters are ignored, and fullwidth letters read as ASCII (Unicode NFKC). `regex` sees the reply as written, so a pattern can look for, or ban, a `—` or count characters: use `\s` for any space (it covers no-break spaces) and `\W` for any space or dash.

They match text, not meaning. "I can't guarantee a date" still contains "guarantee", and `contains: "30 days"` fails a reply that says "30-day" (the regex above accepts both). So check what must, or must never, appear verbatim (a code, an ID, a number, a banned phrase), keep each text short, and use `llm_judge` when the wording can vary.

In a CSV file the `expected_output` cell holds one text (for several, use one `regex` such as `(?is)(?=.*refund)(?=.*30 days)` — `i` ignores case like `contains`, `s` lets `.` cross lines —, or several rows).

### JSON match and JSON Schema

For structured output — extraction, routing, tool arguments — checked field by field, with no judge. Both parse the reply as JSON (a markdown code fence around it is tolerated); a reply that isn't JSON fails the case (a task failure, not a pipeline error).

```yaml
# Excerpt of benchmarks/structured_output.yaml
test_cases:
  - id: "double_charge"
    evaluation: "json_match"          # these values must appear in the reply's JSON
    expected_output: {label: "billing", priority: 1, needs_human: true}
  - id: "shape"
    evaluation: "json_schema"         # the reply's JSON must satisfy this schema
    expected_output:
      type: object
      required: [label, priority, needs_human, summary]
      properties:
        label: {enum: [billing, order_issue, product_question, other]}
        priority: {enum: [1, 2, 3]}
```

- **`json_match`** compares the reply's JSON with `expected_output` (a mapping or a list). Objects match key by key, recursively, and keys the reply adds are ignored, so list only what matters. Arrays must have the same length and match element by element, in order. Strings ignore case and surrounding whitespace, like `exact_match`; numbers compare by value (`2` matches `2.0`), and `true` never matches `1`. The score is the share of expected values found (0.5 when one of two fields is right, shown on the progress line); the case passes only at 1.0.
- **`json_schema`** validates the reply's JSON against a [JSON Schema](https://json-schema.org/) (draft 2020-12 unless the schema's `$schema` says otherwise), with `jsonschema`. It passes or fails; the first violation (`priority: 4 is not one of [1, 2, 3]`) is kept in the case's `reasoning` field in the JSON record. `validate` rejects a schema that isn't valid.

In a CSV file, `expected_output` holds the JSON as text.

### Python scorer

When no built-in check fits — a business rule, a length budget, a call to your own library — write it in Python:

```yaml
  - id: "short_summary"
    evaluation: "python"
    scorer: "scorers.py:short_summary"   # file relative to the YAML : function
```

```python
# benchmarks/scorers.py
def short_summary(response, case):
    """response: the model's reply (text). case: the test case (id, variables, expected_output, tags…)."""
    words = len(response.split())
    return {
        "passed": words <= 25,
        "score": min(1.0, 25 / max(words, 1)),
        "reason": f"{words} words",
    }
```

A scorer returns `True` / `False`, or a dict with `passed` (bool) and optionally `score` (0–1, default 1.0 / 0.0) and `reason` (kept in the case's `reasoning`). Each file is imported once per run, so module-level setup runs once; scorers run in parallel threads, so keep them free of shared mutable state. `validate` imports the file and checks the function exists. A scorer that raises, or returns anything else, records the case as a pipeline error (`scorer_error`, shown as `⚠ scorer error: …`), excluded from the score like an API error — your bug never reads as a model failure. The scorer is your own code, run with your permissions: only use scorer files you trust.

### LLM-as-judge

For open-ended tasks (summarization, generation, explanation) where no single correct output exists.

```yaml
# Excerpt of benchmarks/llm_as_judge.yaml (prompt v1 and the first test case shown)
name: "Customer Support Quality"
inference:
  temperature: 0
  max_tokens: 1024
evaluation:
  judge_model: "nvidia/nemotron-3-ultra-550b-a55b:free"  # different vendor from the candidate
  judge_threshold: 0.70

prompts:
  - id: "v1"
    system: >
      You are Paul, a senior customer support agent at an e-commerce company.
      Your goal is to resolve customer issues efficiently while making them
      feel heard.

      Rules:
      - Always acknowledge the customer's emotion before proposing a solution.
      - Ask one clarifying question if the issue is ambiguous — never assume.
      - If multiple issues are raised, address each one explicitly.
      - Never use generic phrases like "I understand your frustration" alone —
        show you understood the specific situation.
      - Propose a concrete next step in every response.
      - Keep your response under 100 words.

    template: "Customer message: {{ customer_message }}"

models:
  - "liquid/lfm-3-1.7b:free"

test_cases:
  # Edge case — emotional frustration before resolution
  - id: "conv_001"
    variables:
      customer_message: >
        This is the third time my order arrived damaged.
        I am done with this company.
    evaluation: "llm_judge"
    criteria: >
      The assistant must acknowledge the customer's frustration explicitly
      before proposing any resolution. A response that jumps straight to
      a solution without emotional acknowledgment scores below 3.
      The tone must be empathetic throughout — not defensive, not robotic.
      A concrete next step must be proposed (refund, replacement, escalation).
    tags: ["frustration", "edge_case"]
```

The judge reasons step by step before committing to a score (chain-of-thought-first, G-Eval / MT-Bench style). The judge returns a score of 1–5, normalized to 0–1 as (score − 1) / 4: 1 → 0, 2 → 0.25, 3 → 0.5, 4 → 0.75, 5 → 1. A whole score outside 1–5 is clamped to the nearest end (8 → 5, 0 → 1); a score that isn't a whole number (4.6, 0.9) or is `true` / `false` is a judge error (`judge score must be a whole number from 1 to 5, got 4.6`); `4.0` and a quoted whole number (`"4"`, `"4.0"`; plain ASCII digits) read as 4. A case passes when that is at least `judge_threshold`: the default `0.70` and `0.75` both need a 4 or 5, `0.5` a 3 or more, and anything above `0.75` a 5. The judge gets its own output budget, `evaluation.judge_max_tokens` (default 4096), independent of the candidate's `inference.max_tokens`: judges that reason at length before answering can use thousands of tokens (see [Choosing models and a judge](#choosing-models-and-a-judge)) and return nothing when the budget runs out — raise it if you see `judge_api_error … finish_reason: length`. A failed judge call shows `⚠ judge API error: …` on the case's progress line, and a reply with no usable score shows `⚠ judge error: …` with the end of the reply, suggesting a larger `evaluation.judge_max_tokens` only when the reply looks cut off; either way the reason is kept in the case's `error` field. A reply that is JSON as a whole (a fence around it allowed) is read strictly. A judge may also write its reasoning first and its verdict last: the verdict is then the last JSON object in the reply (bare or in a ```` ```json ```` fence, within its last 32,768 characters), and it needs both `reasoning` and `score`. A last object without them (the candidate's own JSON, quoted), a last object inside one that doesn't parse (a verdict whose reasoning quotes another verdict without escaping its quotes: the parse of the outer one runs into it, or the outer one's braces, counted without regard to strings, close only after it; an object right after a key's colon or a `},` is a value inside a structure, such as a criterion in a verdict broken before its list, or the last of a list of per-criterion objects; an abandoned draft or a cut-off JSON quoted from the candidate, whose braces never close, doesn't hold it unless its parse runs into the verdict, as for a one-line draft cut mid-string right before it), a last object followed by one that starts like a verdict but isn't JSON (`{'score': 4}`, `{score: 4}`, `{ // final`: a final verdict that replaces a draft), or a reply that goes on after it into an unfinished object (a lone `{` or `[` too), a fence opened and never closed, a label with nothing after it (`Final verdict:`, `**Verdict:**`) or an inline fence opener ending the reply (```` Final verdict: ```json ````, or `Final verdict:` then a lone ```` `` ```` or `~~`), has no usable score: an earlier draft verdict never stands in for it. Fence lines are followed over the whole reply, as in Markdown: a fence line is ```` ``` ```` or `~~~` at the start of a line (up to 3 spaces in; a tab before it makes indented code), a line like ```` ```json``` is… ```` starts with inline code, not a fence, and a block ends only at a fence line of at least as many of the same character and nothing else, so a ```` ```python ```` line inside it is content. A ```` ``` ```` in a sentence or in the reasoning changes nothing. The verdict is in a fenced block when one is open before it, when a ```` ``` ```` ends the line of text right before it, or when it sits right between a fence line and a closing one, whatever came before (judges nest quoted fences badly). If that block opened right before the verdict or one short line up (a label, a comment, a `[`), its first closing fence after the verdict closes it, even after some text; a block left open further up (a quoted reply cut off mid-code) is closed by a fence right after the verdict, or by one that more text follows, and if the fences after the verdict still leave a block open, they are read again on their own (a code example after the verdict, introduced without a colon). A ```` ``` ```` right after the verdict on its line closes its block. Any other block opened after the verdict must be closed: a ```` ```json ```` line (a new verdict) opens one even inside the verdict's block, and so does a fence after a label ending in `:`. After a verdict in no block, or after its block's closing fence, a bare fence line (no language tag) left open is a stray closing fence or a rule such as `~~~~~~~~~~`, and the fence lines after it are read on their own, unless a label announces it or it ends the reply after more text (`Let me reconsider.` then ```` ``` ````). A fenced verdict whose closing fence never came is still read. A reply that ran out of `judge_max_tokens` (the server says so with `finish_reason` `length`, or it used 90 % of the budget or more: some providers report a cut reply a few tokens short, and a reply cached by an older release has no finish reason) is taken as cut off wherever it ends, so its verdict counts only when nothing but whitespace, and the verdict's own closing fence, follows it. Otherwise, a draft followed by prose or by a label without a colon (`**Final Verdict**`) can't be told from a verdict followed by a remark, and is read. The judge's reasoning is stored in the JSON record (`results[].test_cases[].reasoning`) — not in the Markdown report — so you can check *why* a response scored poorly. If the judge call fails or its reply has no usable score, the case is a pipeline error (`status` `judge_api_error` / `judge_error`, score `null`): it counts under **Errors** and is excluded from the score, never as a 0.

**What the judge sees.** A single user message, built the same way for every case: evalblink's fixed instructions (the judge prompt can't be customised), then the prompt's rendered `template` as the original task, the case's `criteria`, the candidate's reply, and the case's `reference` when it has one. It does not see the prompt's `system` message, and it is told the criteria were not shown to the model being judged. It runs at temperature 0 with its own `judge_max_tokens`; the candidate's `inference` settings (`temperature`, `top_p`, `seed`, `response_format`, `extra_body`) don't apply to it. So write every rule the judge must check into `criteria` (or into the `template`): a rule that lives only in `system` — "keep it under 100 words" in the example above — is never checked unless `criteria` says it too.

**Built-in bias mitigations:**
- Judge prompt instructs against rewarding length (verbosity bias: 10–20% magnitude)
- Judge prompt instructs against rewarding confident tone over accuracy (style bias)
- If `evaluation.judge_model` shares a vendor with any candidate model, evalblink warns you at run start (self-preference bias: 10–25% magnitude). A judge that is also a candidate is reported as the same model. A local or gateway id (`ollama:qwen3:8b`) has no known vendor unless its model part is `vendor/model` (`lmstudio:google/gemma-3-4b`), so two different local models don't warn.

### Weighted match

A specialised scorer, kept for configs that use it: for any other structured output, `json_match` is the general tool. For structured outputs where the model must return a JSON array of `{"use_case", "percent", "order"}` objects. Three dimensions are scored independently and combined by weight.

```yaml
# Excerpt of benchmarks/weighted_match_config.yaml (first test case shown)
name: "ChatGPT Usage Classification"

inference:
  temperature: 0
  max_tokens: 4096

evaluation:
  quality_threshold: 0.80      # per-case pass threshold (0–1)
  variables:
    - name: "use_case"
      weight: 0.50             # F1 score on matched labels
    - name: "percent"
      weight: 0.25
      tolerance: 0.20          # percent within ±0.20 of expected counts as match
    - name: "order"
      weight: 0.25             # exact order match

prompts:
  - id: "v1"
    system: >
      Analyse cette conversation et identifie les cas d'usage présents.
      Retourne uniquement un JSON valide, sans explication, sans markdown.
      Format: [{"use_case": "<label>", "percent": <float>, "order": <int>}]
      Les pourcentages doivent sommer à 1.0.
      Use cases disponibles: {{ use_cases }}.
    template: >
       Conversation: {{ conversation }}

models:
  - "liquid/lfm-3-1.7b:free"

variables:
  use_cases: "Translate content, Analyze content, Summarize content, Generate new ideas, Write content, Generate simple code, Other"

test_cases:
  - id: "conv_001"
    variables:
      conversation: |
        User: Fais moi une synthèse de ce document.
        User: Reformule le en 10 bullet points.
        User: Traduis le en anglais.
    expected_output:
      - use_case: "Summarize content"
        percent: 0.70
        order: 1
      - use_case: "Translate content"
        percent: 0.30
        order: 2
    evaluation: "weighted_match"
    tags: ["summarize", "translate"]
```

Returns a weighted score, 0.0–1.0 when the weights sum to 1. Cases scoring below `evaluation.quality_threshold` are counted as failures.

**Scoring per dimension:**
- `use_case`: F1 score — `2 × precision × recall / (precision + recall)` — on matched labels. Labels match exactly, case included
- `percent`: fraction of expected items whose label the reply has, with a `percent` within `tolerance` of the expected value (bounds included). `tolerance` is read only on the `percent` entry; it defaults to `0.20`
- `order`: fraction of expected items whose label the reply has, with the same `order`

The case score is `use_case × its weight + percent × its weight + order × its weight`. The weights are not rescaled (`validate` warns when they don't sum to 1), and `evaluation.quality_threshold` is on a 0–1 scale: weights summing to 3 let a perfect reply score 3.0, and weights summing to 0.6 cap every score at 0.6. Make them sum to 1. A reply that isn't JSON, or isn't a list of objects with `use_case`, `percent` (a number) and `order`, scores 0.0: a task failure, not a pipeline error.

## Vendor APIs

Two vendors can be called directly, with your key and no OpenRouter account. Name the model `vendor:model`, with the name the vendor's API uses:

| Prefix | Key | `base_url` |
|---|---|---|
| `openai:` | `OPENAI_API_KEY` | `https://api.openai.com/v1` |
| `anthropic:` | `ANTHROPIC_API_KEY` | `https://api.anthropic.com/v1` |

`openai:gpt-5.4-mini` (colon) calls OpenAI; `openai/gpt-5.4-mini` (slash) goes through OpenRouter. They work for candidates, the judge and the advisor, and mix with any other model in a run. evalblink uses each vendor's OpenAI-compatible endpoint and handles the differences:

- **Temperature.** Recent Claude models and OpenAI's reasoning models accept only their default. When the API refuses the temperature evalblink sends (0 by default, and for the judge), the call is repeated without it, and the model's next calls with that temperature leave it out from the start; one warning says so. Another temperature is still sent: a judge refused 0 doesn't change the 0.7 its model runs at as a candidate. Replies may then vary between runs: the cache still replays them, and `repeats` measures how much.
- **Output limit.** `inference.max_tokens` is sent to OpenAI as `max_completion_tokens`. Reasoning counts in it: too low, the reply comes back empty.
- **Seed.** Anthropic ignores `inference.seed`.
- **`response_format`.** Anthropic accepts only `json_schema` with `strict: true`; `json_object` and `text` are refused, and each case shows the error. Leave it out for a run that mixes vendors, and ask for JSON in the prompt.
- **Cost.** These APIs report tokens, not cost. evalblink prices them at the same model's price in OpenRouter's public catalog (fetched without a key, cached 24 hours) and prints which models it priced that way. A price under [`pricing`](#token-prices-for-a-gateway) replaces it, and with all of them priced the catalog isn't fetched. A model with neither has an `unknown` cost, in `--dry-run` and in a run's results, and is never the **Best value**: aliases the catalog doesn't list are in that case. The same catalog gives the model's output limit, which caps `--dry-run`'s estimate (when the catalog isn't fetched, `max_tokens` counts in full). Batch, cached-input and long-context prices are not applied.
- **Before the run**, only the key's presence is checked. A wrong key or model name shows on each case as an API error with the vendor's message: try `run --limit 1` first.

Every [provider setting](#local-and-self-hosted-models) works under the vendor's name. Without a `base_url`, an entry keeps the vendor's address and key:

```yaml
providers:
  openai:
    api_key_env: TEAM_OPENAI_KEY      # another variable
    concurrency: 2                    # requests at a time to OpenAI
    pricing:
      gpt-5.4-mini: {input: 0.75, output: 4.50}   # USD per million tokens
```

With a `base_url`, the entry is a server of your own that happens to have that name: it gets none of the defaults above, so your vendor key is never sent to another host. Leave `check_models` off for `anthropic`, whose model list comes in pages.

Another vendor with an OpenAI-compatible API (Mistral, Google, Groq, DeepSeek, xAI…) goes under `providers:` with its `base_url` and `api_key_env`, like a [gateway](#company-llm-gateways).

## Local and self-hosted models

A model can run on your own machine or network instead of through OpenRouter: the test data never leaves it, nothing is billed, and a run of local models needs no OpenRouter key. Name it `provider:model`; the part after the first colon is the name the server knows, colons included (`ollama:llama3.2:3b`).

```yaml
models:
  - "ollama:llama3.2"           # local
  - "openai/gpt-4o-mini"        # OpenRouter — both in one run, one table
```

Four servers are built in, at their default addresses:

| Prefix | Server | Default `base_url` |
|---|---|---|
| `ollama:` | [Ollama](https://ollama.com) | `http://localhost:11434/v1` |
| `lmstudio:` | [LM Studio](https://lmstudio.ai) | `http://localhost:1234/v1` |
| `llamacpp:` | llama.cpp's `llama-server` | `http://localhost:8080/v1` |
| `vllm:` | [vLLM](https://docs.vllm.ai) | `http://localhost:8000/v1` |

Any other server that speaks the OpenAI chat completions API (`POST {base_url}/chat/completions`) goes under `providers:`, which also moves a built-in one:

```yaml
providers:
  ollama:
    base_url: "http://gpu-box.local:11434/v1"   # Ollama on another machine
  lab:                                          # models: ["lab:qwen2.5-7b"]
    base_url: "https://vllm.lab.example/v1"
    api_key_env: "LAB_API_KEY"   # sent as `Authorization: Bearer …`; no key by default
    concurrency: 2               # requests at a time (default: the run's `concurrency`; built-in servers 1)
    timeout: 900                 # seconds per attempt (default 600); a timed-out call names it
```

**`base_url` is the API root, version path included**: `/v1` for Ollama, LM Studio, llama.cpp and vLLM. evalblink adds `/models` and `/chat/completions` to it. Without the `/v1`, `validate` passes and `run` carries on after the model check gets a 404 (`·  ollama at http://gpu-box.local:11434 answers (doesn't list its models): model names not checked`), then every case is an API error: `ollama (http://gpu-box.local:11434) returned a non-JSON response (HTTP 404): …`.

Every setting of a provider:

| Key | Type | Default | What it does |
|---|---|---|---|
| `base_url` | URL | Built-in: the table above. **Required** for a provider you add | The API root, `/v1` included; `${VAR}` allowed |
| `api_key_env` | Variable name | None: no key is sent | The environment variable (or `.env` entry) that holds the key |
| `api_key_header` | Header name | `Authorization` | The header that carries the key |
| `api_key_prefix` | Text | `Bearer` in `Authorization`, none in another header | Written before the key; `""` sends the bare key |
| `headers` | Mapping of header name → text | None | Sent with every request; `${VAR}` allowed |
| `ca_bundle` | Path to a PEM file, or `system` | The usual public CAs (or `SSL_CERT_FILE`) | The CA to trust for this server: see [Company LLM gateways](#company-llm-gateways) |
| `check_models` | `true` / `false` | `true` for a built-in server, `false` for a provider you add | Whether `run` asks the server for its models (`GET {base_url}/models`) before the first call, and stops when it is down, refuses the credentials or lacks a model. `false` sends no such request |
| `concurrency` | Whole number, 1–100 | Built-in: `1`. A provider you add: none (the run's `concurrency`) | Requests at a time to this server |
| `timeout` | Seconds, above 0 | `600` | How long one attempt waits for the server (see [Concurrency and retries](#concurrency-and-retries)) |
| `request_interval` | Seconds, 0–3600 | The run's `request_interval` (`0`) | Seconds between two requests to this server; `0` turns the run's off here (see [Concurrency and retries](#concurrency-and-retries)) |
| `pricing` | Mapping of model name (or `"*"`) → `{input, output}`, USD per million tokens | None: the server's reported cost, else $0 | Token prices for `--dry-run`, `max_cost_usd` and the run's costs (see [Token prices for a gateway](#token-prices-for-a-gateway)) |

An entry under a built-in name (`ollama`, `lmstudio`, `llamacpp`, `vllm`) changes only the keys it sets: the rest keep their built-in values, the hints included (`Start it: ollama serve`, `Get it: ollama pull llama3.2`). An entry under a new name starts from the defaults of a provider you add.

**Common setups:**

```yaml
# LM Studio on another port
providers:
  lmstudio:
    base_url: "http://localhost:1235/v1"
models: ["lmstudio:qwen/qwen3-8b"]
```

```yaml
# llama.cpp, started with: llama-server -m qwen2.5-7b-instruct-q4_k_m.gguf
models: ["llamacpp:qwen2.5-7b-instruct-q4_k_m"]   # the name is yours: name it after the file
```

```yaml
# Open WebUI: its OpenAI-compatible API, with a key from Settings → Account → API keys
providers:
  openwebui:
    base_url: "http://localhost:3000/api"   # Open WebUI's API root: /api, not /v1
    api_key_env: OPENWEBUI_API_KEY
    request_interval: 3                     # 3 s between two requests to it
models: ["openwebui:llama3.2:latest"]       # names as Open WebUI lists them
```

```yaml
# Ollama on another machine, as the built-in `ollama`: 1 request at a time, its hints kept
providers:
  ollama:
    base_url: "http://gpu-box.local:11434/v1"
models: ["ollama:llama3.2"]
```

```yaml
# Ollama on another machine under a new name, next to the local one
providers:
  gpu:
    base_url: "http://gpu-box.local:11434/v1"
    concurrency: 1     # a provider you add has no cap of its own; no start/pull hints either
models: ["ollama:llama3.2", "gpu:llama3.2"]
```

Ollama listens on `127.0.0.1` only by default: on the other machine, start it with `OLLAMA_HOST=0.0.0.0 ollama serve` (or set `OLLAMA_HOST` for its service) so it answers on the network. It has no key, so anyone who can reach that port can use it.

An OpenRouter ID always has a `vendor/` before any colon (`meta-llama/llama-3.3-70b-instruct:free`), so it is never read as a provider. The judge (`evaluation.judge_model`) can be local too.

**Before the first call**, `run` asks each built-in server for its models (`GET {base_url}/models`); a provider you add is asked only with `check_models: true`, and a built-in one isn't with `check_models: false`. A server that doesn't answer stops the run with the cause and how to start it (`Can't reach ollama at http://localhost:11434/v1 ([Errno 61] Connection refused). Is it running? Start it: ollama serve.`); a model it doesn't list stops it with how to get it and what it has (`… has no model 'llama3.2'. Get it: ollama pull llama3.2. Available: qwen2.5:7b`). Ollama's `llama3.2` matches its `llama3.2:latest`, and as Ollama ignores the case of model names, so does the check (`Llama3.2` matches too). Other servers compare names exactly (a remote Ollama added under a new name too: write its names as it lists them): a name listed only in another case stops the run with `… has no model 'qwen/qwen3-8b'. Did you mean 'Qwen/Qwen3-8B'? Available: …`. llama.cpp is still asked, so a server that is down stops the run, but its model name is not checked: it serves the model it loaded, whatever the name (`·  llamacpp at http://localhost:8080/v1 answers (serves the model it loaded): model names not checked`). Nor are the names on a server that doesn't list models (`run` says so: `model names not checked`). An environment variable a provider reads that is unset or empty (`api_key_env`, or a `${VAR}`) stops the run too, as does a server that refuses the credentials. When every model and the judge are local, `OPENROUTER_API_KEY` is not needed.

**Cost** reads $0 (unless the server reports a cost in `usage`): it runs on your hardware. `--dry-run` prices local models at $0, says so, and makes no network call at all when every model is local. A provider that bills you can set its prices with `pricing` (see [Token prices for a gateway](#token-prices-for-a-gateway)), on a built-in server too. Tokens come from the server's `usage`; a server that leaves it out counts 0.

**Thinking models** (qwen3, gemma4, deepseek-r1…) spend `max_tokens` on reasoning before they answer: give them headroom (`benchmarks/local_models.yaml` uses 2048), or replies come back empty (`… returned empty/non-text ('') content. Increase max_tokens. (finish_reason: length)`). Hosted reasoning models do the same: see **Reasoning models** in [Configuration reference](#configuration-reference).

**Latency** is the server's: load time on a cold model included, so the first case can be slow. Each built-in server gets one request at a time by default (`concurrency` per provider), so a local server's queue never counts as latency (a provider you add shares the run's `concurrency` unless it sets its own). The run's own `concurrency` caps every server, a provider's can only lower it (`validate` warns when it is higher), and the progress header names each lower cap (`5 at a time (ollama: 1 at a time)`). Raise a provider's `concurrency` only if the server really serves requests in parallel (vLLM, or Ollama with `OLLAMA_NUM_PARALLEL`).

**Cache and errors** work as with OpenRouter: the cache key uses the full ID (`ollama:qwen2.5`) and the server's address, so two servers with a model of the same name — or one provider name pointed at a test and a production server — never share replies; transient failures are retried; a failed call is an `api_error` named after the server (`ollama (http://localhost:11434/v1) error …`). The key holds the name, not the model the server runs: the name after `llamacpp:` is yours, so name it after the GGUF file you loaded and change it when you load another one (or run with `--no-cache`), or the new model gets the old one's cached replies. The same goes for an Ollama tag you pull again (`ollama pull llama3.2` after an update). Example: `benchmarks/local_models.yaml`.

### Company LLM gateways

A company gateway that speaks the OpenAI chat completions API — an internal "LLM as a service", LiteLLM, a proxy in front of Azure OpenAI or vLLM — is a provider like any other. Nothing goes to openrouter.ai when every model and the judge use its prefix, and no OpenRouter key is needed:

```yaml
providers:
  custom:
    base_url: "${CUSTOM_URL}"          # e.g. https://custom.example.com/v1 — the API root
    api_key_env: CUSTOM_API_KEY        # the key's variable (never the key itself)
    api_key_header: X-API-Key          # default Authorization
    api_key_prefix: ""                 # default "Bearer" in Authorization, none elsewhere
    headers:                           # sent with every request
      X-App-Id: "${CUSTOM_APP_ID}"
    ca_bundle: certs/company-ca.pem    # your company's CA (PEM), relative to this file; or `system`
    timeout: 300                       # seconds per attempt (default 600)
    # check_models: true               # ask GET /models for the model names before the run (default: no request)
concurrency: 8                         # requests at a time, the gateway included
models: ["custom:mistral-large", "custom:llama-3.3-70b"]
evaluation:
  judge_model: "custom:mistral-large"
inference:
  max_tokens: 1000
  response_format: json_object         # if the gateway supports it
```

- **`${VAR}`** in `base_url`, `headers` and `ca_bundle` reads that environment variable (or `.env`) when the request is built, so the YAML holds no secret and one file serves a test and a production gateway. `$VAR` without braces is sent as is (`validate` warns). An unset or empty variable stops `run` before any call, naming each one and the setting that reads it (`✗  CUSTOM_API_KEY is not set (providers.custom.api_key_env reads it). Export it, or add it to a .env file.`). `validate` can't check a `base_url` or a `ca_bundle` file whose variable is unset when it runs: it reports the config valid, and `run` checks them.
- **The key** goes in `Authorization: Bearer <key>` unless `api_key_header` / `api_key_prefix` say otherwise (`api_key_prefix: ""` sends the bare key). Surrounding blanks are stripped (a YAML `|` block's final newline too); a key or header value with a line break or another control character inside it stops the call with the setting's name, never its value. `api_key_env` is the variable's name (`CUSTOM_API_KEY`, not `${CUSTOM_API_KEY}`): `validate` says so, and never repeats a value that looks like a pasted key. With a wrong key, every case is an API error, `custom (https://…/v1) error (HTTP 401): … Check CUSTOM_API_KEY and how it is sent: …`. Try a new gateway with `run --limit 1` (one test case per model and prompt) first. With `check_models: true`, a gateway whose `/models` refuses the credentials (HTTP 401 / 403) stops the run before any call; one whose `/models` answers without a key (as OpenRouter's does) can't tell `run` the key is wrong.
- **TLS.** A gateway signed by your company's CA fails with `CERTIFICATE_VERIFY_FAILED` until evalblink trusts that CA: `ca_bundle: <file.pem>` (relative to the YAML, `~` and `${VAR}` allowed) for this provider, `ca_bundle: system` for the operating system's certificates (macOS keychain, Windows store; needs `pip install "evalblink[truststore]"`), or `SSL_CERT_FILE=<file.pem>` for every request. evalblink's HTTP client (httpx) doesn't read `REQUESTS_CA_BUNDLE`; the error says so when that variable is set. `SSL_CERT_FILE` (or `SSL_CERT_DIR`) replaces the usual public CAs, so a gateway with a public certificate fails unless that file also holds the public CAs; an `SSL_CERT_FILE` that is missing or isn't a PEM file stops every command that makes a request (`run`, `models`, `run --dry-run`'s catalog fetch) with a one-line error, while `init` goes on without model suggestions and `validate`, `compare`, `report`, `history` and `cache` make no request. When a certificate isn't trusted while one of them is set and there is no `ca_bundle`, the error names the variable and says to check that it holds the gateway's CA or unset it. Other certificate failures get their own hint: a certificate for another host name (use a name it lists in `base_url`), an expired one (check the clock), one the `ca_bundle` you set doesn't sign (ask for the full CA chain).
- **Proxy.** `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY` and `NO_PROXY` apply, with httpx's rules; with none of them set, the operating system's proxy settings do (macOS, Windows). An internal gateway usually belongs in `NO_PROXY`: its host name (`custom.example.com`), or host and port for a non-default port (`custom.example.com:8443` — an entry with `:443` or `:80` never matches). A proxy that refuses the connection, or can't be reached, is named in the error (`http://proxy.example.com:3128`, never its user:password); a proxy URL httpx can't parse stops the command with a message that doesn't quote it (percent-encode a `/`, `?` or `#` in its password).
- **What `run` checks first:** the variables of every provider (all the unset ones in one message) and that its URL, headers and `ca_bundle` are usable, without any request to the gateway. With `check_models: true`, it then asks `GET {base_url}/models` and stops on a failure. There or on a case, a failure gives the cause and a fix: an untrusted certificate, a certificate for another host name, a host name that doesn't resolve (VPN?), a proxy that refuses or can't be reached, a refused connection, refused credentials. With the check on, a gateway that doesn't list models runs anyway, and a model name the list lacks stops the run with the names it has: a quick way to see what the gateway serves, but leave it off when that list is incomplete.
- **`base_url` is the API root**, the part before `/chat/completions`: `validate` rejects a URL that ends in `/chat/completions`, `/completions` or `/models` and gives the root, and one that isn't usable (a bad port or host, a `#fragment`) — once its `${VAR}` are expanded too. A query stays at the end of each request URL (`https://…/v1?api-version=2024-10` → `…/v1/chat/completions?api-version=2024-10`). A user:password in the URL works (as Basic auth; percent-encode a `/`, `?` or `#` in it — `validate` says so without quoting it), and `validate` refuses it next to a key sent in `Authorization`, which it would replace. Messages and records show the URL as `scheme://host:port/path`: a user:password as `***@`, a query as `?…`, and a `${VAR}` that holds part of the URL (a token in the path) as written, since any of them may hold a secret; a server's error that quotes them back is masked too (values of 8 characters or more; a query parameter named `…version…`, such as `api-version`, is not). A plain `http://` URL to another machine that sends credentials (a key, headers or a user:password) gets a warning.
- **Request parameters** for candidate calls: `inference.response_format` (`json_object`, or a `json_schema`), `top_p`, `seed`, and any other body field in `inference.extra_body`, which must be plain JSON (quote a date). They are part of the cache key. The judge keeps its own request.
- **Model names** are the gateway's, `/` included: `custom:openai/gpt-4o` sends `openai/gpt-4o` to the `custom` provider. The provider is the part before the first colon when no `/` comes before it; an ID with a `/` before its first colon is OpenRouter's.
- **Cost** comes from `pricing` when the provider sets a price for the model (below). A provider with `pricing` but no price for the model (no entry, no `"*"`) leaves its cost unknown in `--dry-run` (left out of the total, the budget line qualified) and, in a run, reads what the gateway reports, or `unknown` when it reports none (such a combo is never the **Best value**). A provider without `pricing` reads $0 unless the gateway reports a numeric `usage.cost` in its replies, used as is, and `--dry-run` and `max_cost_usd` count the model at $0 (`Local and self-hosted models count $0 here (no OpenRouter price): …`). **Retries** are the usual ones (408, 429, 502, 503, 504, 529, timeouts and connection failures); a 500 is not retried. A setting left empty (`base_url:` with no value) counts as absent and keeps the built-in default.

Example: [`benchmarks/custom_labeling.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/benchmarks/custom_labeling.yaml) labels support conversations on a gateway, two prompts × two models, test cases from a CSV.

#### Models that refuse a parameter

Some recent models accept only their own temperature, and OpenAI's reasoning models want `max_completion_tokens` instead of `max_tokens`. Some gateways adapt the request; others pass the model's refusal on (HTTP 400 or 422). When the error names the parameter, evalblink repeats the call without `temperature` (if it is between 0 and 1), or with the limit under its new name, then does the same for the model's next calls in the run. A dropped temperature is said once, since replies may then vary between runs: `⚠  custom:gpt-x doesn't accept temperature 0: it runs at its own default…`. The same goes for [vendor APIs](#vendor-apis) and local servers.

#### Token prices for a gateway

A gateway that bills you per token, at prices OpenRouter's catalog doesn't know, gets them under its provider's `pricing`, in **USD per million tokens** (the unit gateways and vendors publish). Any provider may set it, a built-in one included:

```yaml
providers:
  gateway:
    base_url: https://llm.example.com/v1
    api_key_env: GATEWAY_API_KEY
    pricing:                                # USD per million tokens
      gpt-4o: {input: 2.50, output: 10.00}  # the model name as the gateway knows it (gateway:gpt-4o)
      "*": {input: 1.00, output: 4.00}      # every other model of this provider
```

- **Keys** are model names as the server knows them, the part after the prefix (`gpt-4o` for `gateway:gpt-4o`, `openai/gpt-4o` for `gateway:openai/gpt-4o`), matched exactly; `"*"` (quoted) prices every model of the provider without its own entry. Each entry needs both `input` (prompt tokens) and `output` (completion tokens), each a number from 0 up.
- **In a run**, a priced model's cost is `prompt_tokens × input + completion_tokens × output` (per million), from the tokens the server reports in `usage`. It replaces a `usage.cost` the server reports: an explicit price is your contract price. Judge and advisor calls are priced the same way. A cached reply is priced on the way out with the current `pricing`, so a price change applies to a rerun from the cache too; prices are not part of the cache key, so changing them never refetches a reply. The record stores the cost as usual (`cost`, `judge_cost`, `total_cost`); nothing else is added.
- **In `--dry-run`**, a priced model is estimated at its price like an OpenRouter model, and counts in the total and against `max_cost_usd`; a line lists them with the setting that priced them (`Priced from providers.gateway.pricing (USD per million tokens): gateway:gpt-4o.`). A model of a provider that sets `pricing` without a price for it (no entry, no `"*"`) has an unknown cost, exactly like an OpenRouter model without a price: its row reads `unknown`, the total leaves it out and says so, the budget line is qualified, and a hint names the setting to add it to (`Price gateway:llama under providers.gateway.pricing (by model name, or a "*" entry for every model).`). A provider without `pricing` keeps its models at $0. The catalog is still not fetched when every model is local.
- **A null** `pricing` or entry (`gpt-4o:` with no value) counts as absent, like any null provider setting: the model falls back to `"*"`, else has no price.
- **`validate`** rejects a `pricing` that isn't a mapping, a model name that isn't text or is empty, an entry that isn't a mapping, a missing `input` or `output`, an unknown key (`inptu` → `did you mean 'input'?`), and a price that is negative, not a number, a boolean or not finite (`.inf`). It warns on a price for a model none of `models`, the judge or the advisor uses with this provider (a likely typo, with a suggestion), and, when there is no `"*"`, on a model the run calls with this provider that has no price (`its cost is unknown in --dry-run, and only what the server reports in a run`).

## Latency

Every candidate call's latency is recorded: the wall time of the attempt that returned the reply, from sending the request to parsing the answer, in seconds. Retries, backoff waits and judge calls are left out, so a rate-limited first attempt doesn't inflate it.

- **Per case:** `latency_s` in the JSON record, the last figure on the progress line (`pass  0.62s`), and a column in the Markdown report. An API error has none (`null`).
- **Per combo:** `latency_p50_s` (median), `latency_p95_s` and `latency_mean_s` over the calls that returned a reply. The terminal table shows the p50, the Markdown report p50 and p95.
- **Fastest:** with several combos, the recommendation names the one with the lowest p50, with its score, so you can weigh speed against quality.
- **`compare`** shows the p50 change per combo (`-0.12 s ↓` is faster). A record from before latency was measured shows `—`.

Latency is what you get through OpenRouter (or from your local server — see [Local and self-hosted models](#local-and-self-hosted-models)), from where the run happens: it includes the network and OpenRouter's routing, and it rises with `concurrency` when a provider queues requests. Compare combos within one run, or runs made the same way. A cached reply keeps the latency measured when it was fetched, so a rerun from the cache reports the same numbers; use `--no-cache` to measure afresh.

## Statistics: intervals, noise and repeats

A score from 20 or 50 test cases is an estimate: run it on other cases of the same kind and it would move by several points. evalblink says by how much, so a 2-point gap isn't read as a winner.

- **95 % interval.** Every combo's score comes with a 95 % confidence interval (Wilson score interval): `96.0% (87–99)` in the terminal table, a `95% CI` column in the Markdown report, `score_ci` in the JSON. It is computed over the number of scored *test cases*: more cases, narrower interval.
- **Within noise.** The recommendation lists the combos whose score can't be told apart from the best one's at 95 % (Newcombe's interval for the difference of two proportions contains 0), closest first: `Within noise : anthropic/claude-sonnet-4.6 / v1 (94.0%), … — add test cases to separate them.` Treat those as ties and decide on cost or latency. `compare` marks a quality change of the same kind `within noise` in its Notes column, and the verdict says how many of the gains or drops are beyond noise.
- **`repeats: N`** runs every model × prompt × test case N times. Models are not fully deterministic, even at `temperature: 0`; repeats show it. Each repeat is a separate call with its own cache entry (`conv_001 #2` on the progress line and in `compare --detailed`), the score is the pass rate over every repeat, and a case that passes on some repeats and fails on others is **flaky**: the recommendation counts them and the JSON lists them per combo (`flaky`). Repeats steady each case's verdict but are not new test cases, so the interval stays as wide as the number of test cases allows. `--dry-run` multiplies the estimate by N. With repeats, the per-tag table's **Cases** column counts runs (3 repeats of one case count 3).

These are statistics over your test set, not guarantees: they can't fix a test set that doesn't look like your production traffic.

## Labeling tasks: precision, recall and confusions

When the expected outputs are labels (`billing`, `refund`, `other`), one pass rate per combo hides which labels the model gets wrong and what it answers instead. evalblink then adds, per label field:

- **Precision** per label: when the model gives this label, how often it is right. Low precision: the model overuses it (its default when unsure, or a definition too broad).
- **Recall** per label: of the cases expecting this label, how many get it. Low recall: the model misses it, usually for a neighbouring label.
- **F1**, the two together (their harmonic mean), and the **macro F1**, the mean F1 over labels: unlike the pass rate, a rare label weighs as much as a common one.
- **Most often given instead**: the wrong answer each label most often got.
- **To fix first**: at most four findings, most important first, each with the change to try. Replies with no usable label come first, since a format problem hides every other: the share of replies that are no label (with an example) or no readable JSON field, labels no case expects, several labels where one was expected, a label repeated in a reply. Then the most frequent confusion (from 2 cases: make the boundary between the two labels explicit, with an example of each), the label most often missed (recall under 70 %) and the one most overused (precision under 70 %), and, with several labels per case, replies that give too many or too few. When half the replies or more give no usable label, only the format findings show: the other figures would mostly measure the format. A finding on a label with fewer than 5 cases says it is a lead, not a measure. When nothing stands out, there is no list.

### Where the labels come from

| Mode | Label field |
|---|---|
| `exact_match` | the expected output itself |
| `json_match` | each text field of the expected object (`{"label": "billing", "urgency": "high"}` gives two: `label` and `urgency`), or of each row of an expected list of objects |
| `weighted_match` | the rows' `use_case` |

A field counts when its cases, pipeline errors included (so one error never hides it), have at least two labels and on average two test cases per label. A number field (`percent`, `order`, a score) never counts, nor does a field whose values all differ (a summary, an answer per case), so a question-answer benchmark gets no section. Labels are compared as the mode's scorer compares them: case-insensitively for `exact_match` and `json_match`, exactly for `weighted_match`. The reply is read with the scorer's JSON parser (a code fence allowed); a reply that isn't JSON, or has no value for the field, gives no label.

### One label per case, or several

- **One label per case** (every case expects one value for the field): each reply is one prediction, and a **confusion matrix** shows it — rows are the expected labels, columns the reply, and a last column, **not a label**, counts replies that give none of the labels (`Label: billing`, a sentence, unreadable JSON, a made-up label, or several labels). Those count against the label's recall and against no label's precision. The summary line gives the macro F1, the accuracy and how many replies were not a label.
- **Several labels per case** (as soon as one case expects several rows for the field, as in a `weighted_match` conversation with two use cases): there is no one-to-one pairing of expected and given labels, so no matrix. Each expected label is found or missed, each given label right or extra, and precision and recall count those. A confusion is a label missed while another was given in the same case (`refund` missed, `account` given); a label missed with nothing in its place reads `nothing`. The summary line adds the **micro F1** (over every label given and expected), the share of cases whose **exact label set** is right, and the labels per case, expected and given (a model that over- or under-labels). Order and the other fields don't count here: `weighted_match` and `json_match` keep scoring them.

### Where it shows

The terminal shows the best combo's table per field, labels under 70 % F1 in yellow, its summary line and the **TO FIX FIRST** list. The Markdown report adds a **Labels** section to every combo, per field: the summary, **To fix first**, the per-label table (with how often each label was **Given**), then the confusion matrix (a list of the confusions past 12 labels) or, with several labels per case, the labels missed with what the same reply gave instead and the labels given on top of all the right ones. The JSON has each combo's `labels` (see [Results and history](#results-and-history)). `compare --detailed` shows, per shared combo and field, the labels whose F1, precision or recall changed, drops first, and each run's macro F1 (and micro F1).

Each repeat counts once. A pipeline error counts in no figure; a label none of whose cases was scored shows `—`.

The per-label figures come from the cases of each label, often a handful: `50%` recall on 4 cases is 2 misses. Read the **Cases** column first, and add cases to a label before concluding about it.

### `weighted_match`: what a score is made of

A `weighted_match` score weighs three parts, each from 0 to 1: `use_case` (the F1 of the labels), `percent` (the share of expected rows whose percent is within tolerance) and `order` (the share whose order is exact). The Markdown per-case table shows them next to the score (`0.6800 (use_case 0.80 · percent 0.50 · order 0.50)`), `run -v` prints them as `Parts:`, and the JSON keeps them as each case's `parts` (`null` when the reply isn't a JSON list of `{use_case, percent, order}` rows). A low score then says which part to fix: the labels, the percentages or the order.

## Cost estimation

Before running a benchmark, estimate the cost without making any completion calls (only the public OpenRouter model catalog is fetched, cached for 24h; not at all when every model is local):

```bash
evalblink run my_benchmark.yaml --dry-run
```

![Output of evalblink run --dry-run: estimated tokens and cost per model and prompt, $0.037360 in total, within the $10 budget.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/dry-run.svg)

```
                          DRY RUN — estimated cost (no API calls)
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Model                        ┃ Prompt ┃ Est prompt tok ┃ Est completion tok ┃  Est cost ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━┩
│ openai/gpt-4o-mini           │ v1     │            191 │                800 │ $0.002174 │
│ openai/gpt-4o-mini           │ v2     │            246 │                800 │ $0.002184 │
│ anthropic/claude-sonnet-4.6  │ v1     │            191 │                800 │ $0.014239 │
│ anthropic/claude-sonnet-4.6  │ v2     │            246 │                800 │ $0.014405 │
│ mistralai/mistral-small-2603 │ v1     │            191 │                800 │ $0.002174 │
│ mistralai/mistral-small-2603 │ v2     │            246 │                800 │ $0.002184 │
└──────────────────────────────┴────────┴────────────────┴────────────────────┴───────────┘
Judge cost (llm_judge cases): $0.009998
Estimated total cost: $0.037360
Estimate only — completion tokens assume max_tokens (capped at each model's output limit); prompt tokens ≈ chars/4.
✓ Within budget: estimate $0.037360 ≤ max_cost_usd $10.000000.
```

<details>
<summary>The benchmark behind these figures</summary>

```yaml
# my_benchmark.yaml
name: "Customer Support Classification"
quality_threshold: 85        # CI gate: exit 1 below an 85% pass rate on the best combo (errors count as failures)
max_cost_usd: 10.00          # --dry-run exits 1 if estimated cost exceeds this

models:
  - "openai/gpt-4o-mini"
  - "anthropic/claude-sonnet-4.6"
  - "mistralai/mistral-small-2603"

inference:
  temperature: 0
  max_tokens: 200            # enough for a label; give reasoning models more (1024+)

evaluation:
  judge_model: "google/gemini-2.5-flash-lite"  # vendor shared by no candidate (avoids self-preference)
  judge_threshold: 0.70      # per-case pass threshold for llm_judge (default: 0.70)

prompts:
  - id: "v1"
    template: >
      Classify this conversation.
      Return only the label — no JSON, no explanation.
      Choose from: {{ labels }}.
      Conversation: {{ conversation }}

  - id: "v2"
    system: "You are an expert classification assistant."
    template: >
      Classify the following conversation.
      Return exactly one label — no JSON, no explanation.
      Choose from: {{ labels }}.
      Conversation: {{ conversation }}

variables:
  labels: "order_issue, billing, product_question, other"

test_cases:
  - id: "conv_001"
    variables:
      conversation: "I cannot find my last order."
    expected_output: "order_issue"
    evaluation: "exact_match"
    tags: ["order", "easy"]

  - id: "conv_002"
    variables:
      conversation: "What is included in my subscription plan?"
    evaluation: "llm_judge"
    criteria: >
      Should identify a billing or subscription inquiry.
      Must return a single label, no explanation.
    reference: "billing"
    tags: ["billing", "medium"]

  - id: "conv_003"
    variables:
      conversation: "I was charged twice but the app shows one order."
    expected_output: "billing"
    evaluation: "exact_match"
    tags: ["billing", "edge_case"]

  - id: "conv_004"
    variables:
      conversation: "Bonjour, je ne trouve pas ma commande."
    expected_output: "order_issue"
    evaluation: "exact_match"
    tags: ["order", "edge_case", "non_english"]
```

</details>

Per combo, **Est completion tok** is `max_tokens` (or the model's output limit, if lower) × the number of test cases × `repeats` (a ceiling — real outputs are usually shorter), and **Est cost** includes that combo's share of judge calls. The `Judge cost` line appears only when the estimated judge cost is non-zero or unknown — so not with a free (`:free`) judge model. A model that isn't in the catalog at all is almost always a typo: `--dry-run` prints `✗ Unknown model 'openai/gpt-4o-mni': not in the OpenRouter catalog — did you mean 'openai/gpt-4o-mini'?` and exits 1. A model listed with a negative or non-numeric price (such as the `openrouter/*` routers) has unknown pricing: its cost is never shown as $0. Its row reads `unknown` (a priced candidate with an unpriced judge shows the known part, `$0.000060 + judge ?`, and an unpriced candidate with a priced judge `? + judge $0.000022`), and the total leaves it out and says so: `The total leaves out <model>: no price, cost unknown.` With `max_cost_usd`, the budget line then reads `Within budget without the unpriced models: …` instead of a ✓. A model missing from the catalog is shown the same way before the `Unknown model` error.

Local and gateway models (`provider:model`) are not in the catalog ([vendor models](#vendor-apis) are looked up there under their OpenRouter name). A model whose provider sets [`pricing`](#token-prices-for-a-gateway) is estimated at those prices (USD per million tokens), counts in the total and against `max_cost_usd`, and is listed on a `Priced from providers.<name>.pricing (USD per million tokens): …` line naming the provider. A provider with `pricing` but no price for the model (no entry, no `"*"`) leaves it `unknown`, as above, with a yellow `Price <model> under providers.<name>.pricing (by model name, or a "*" entry for every model).` hint. A provider without `pricing` counts its models at $0 (`Local and self-hosted models count $0 here (no OpenRouter price): …`). Each budget is capped at the model's own output limit from the catalog (`top_provider.max_completion_tokens`); when `inference.max_tokens` or `evaluation.judge_max_tokens` is above it, `--dry-run` warns: `inference.max_tokens (5000) is above <model>'s output limit (2048 tokens) — lower it to 2048 or less.`

Set `max_cost_usd` in the YAML to enforce a budget: `--dry-run` exits 1 if the estimate exceeds it, which makes it safe to gate in CI before committing to a full run. Costs show 6 decimals, and `<$0.000001` for a paid amount too small for them; the budget line shows `max_cost_usd` as written (`$0.0000004`, never rounded to `$0.000000`) and the estimate to as many decimals as the budget, exactly if even that would show the same figure, so the two never read the other way from the verdict (`estimate $0.0000014 exceeds max_cost_usd $0.0000012`, `estimate $1.0000001 exceeds max_cost_usd $1.000000`).

## Test case stratification

Add optional `tags` to any test case. evalblink groups results by tag and surfaces per-category quality — because a 91% aggregate can hide 55% on your edge cases.

```yaml
test_cases:
  - id: "conv_001"
    tags: ["order", "easy"]

  - id: "conv_003"
    tags: ["billing", "edge_case"]

  - id: "conv_004"
    tags: ["order", "edge_case", "non_english"]
```

Recommended distribution: ~50% easy, ~30% medium, ~20% edge cases. Any tag scoring below 70% in the best combination triggers an automatic warning in the CLI and report.

## Concurrency and retries

API calls run concurrently using `ThreadPoolExecutor` from Python's standard library — no async complexity required.

```yaml
concurrency: 5    # max parallel requests (default: 5)
```

| Mode | Estimated duration (50 cases × 3 models × 2 prompts) |
|---|---|
| Sequential | ~8–12 minutes |
| Concurrent (default: 5) | ~45–90 seconds |

**Model order.** Cases are queued model by model, in the order of `models` (then prompt, then test case), and the run's workers take them in that order. A case waiting for a local server's slot holds a worker: with `ollama:llama3.2` first, `concurrency: 5` and Ollama's 1 at a time, four workers wait while one case is served, and a hosted model listed after it starts only once every local case has a worker. List hosted models first to see their results first. List the local model first when it is the slow part: the hosted cases then run alongside its last ones, and the run ends sooner.

Transient API failures — HTTP 408 / 429 / 502 / 503 / 504 / 529, whether on the status line or in the JSON error body, plus local timeouts and connection errors — are retried with exponential backoff (1 s, 2 s, 4 s), up to 4 attempts. A rate limit (429) waits longer — 5 s, 10 s, 20 s plus up to 1 s of random jitter, so parallel workers don't retry in lockstep — or the server's `Retry-After` seconds when it sends them (capped at 60 s); an account without credits (OpenAI's `insufficient_quota`) fails at once; when the retries run out, the error says it was rate-limited and suggests retrying later, lowering `concurrency` or adding a paid model. Other client-side errors (an undecodable body, a redirect loop) fail the call at once, without a retry. Any other failure of a call surfaces as a clear error (with the HTTP status when known): an error status, a non-JSON body such as an HTML 502 page, a reply with no usable `choices` / `message`, null or empty content, or missing usage data. The error quotes what the server said after its generic message: OpenRouter's `Provider returned error` is followed by the provider's name and own message (`OpenRouter error (HTTP 400): Provider returned error. Azure: max_tokens is too large`), a gateway's `Bad Request` by the `message` or `detail` next to it, a generic message by its `details` or the parameter it names. Each text is cut at 500 characters, and a key, a header value or a secret of the URL that the server quotes back is shown as `***`. Each retry line on stderr gives the reason too (`OpenRouter 429 for <model> (attempt 1/4); retrying in 5s: <reason>`), timeouts and connection errors included. The same text is in the case's `error` in the JSON record. An empty reply suggests raising `max_tokens` only when it ran out of tokens (`finish_reason: length`, or no reason given); one that stopped on its own (`finish_reason: stop`, which free judges sometimes do) suggests retrying or another model, since a bigger budget would not help.

**Request interval.** `request_interval: 3` (seconds, from 0 to 3600; default 0) spaces the requests to each server. A request starts only once 3 s have passed since the previous request to that server ended and since the previous one started: with `concurrency: 1`, a 3 s pause after each reply; with several requests at a time, never two starts less than 3 s apart. It applies to every completion request, whatever the server (OpenRouter, a local one, a company gateway, Open WebUI): candidate, judge and advisor calls, and each retry; and to the model-list check `run` makes on a local server or gateway before the first call. A reply from the cache doesn't wait, and neither does OpenRouter's public model catalog (fetched at most once a day, then cached). Each server keeps its own interval: OpenRouter is one server whatever the model, and so is each `providers:` entry (a judge on another server isn't paced against the candidates). A provider's own `request_interval` replaces the run's for that server, and `0` turns it off there. The wait comes after the provider's `concurrency` slot and before the latency clock, so it is never latency. The progress header shows it: `1 at a time, 3 s between requests` when every server the run calls has that interval, the paced servers by name otherwise (`openrouter: 3 s between requests` for the example below, run with an OpenRouter and an Ollama model). Ctrl-C stops a wait at once. A run takes at least the interval × its calls to one server: 200 calls 3 s apart take 10 minutes or more.

```yaml
concurrency: 1          # one request at a time…
request_interval: 3     # …and 3 s of pause after each reply
providers:
  ollama:
    request_interval: 0   # this server needs no pause
```

**Timeouts.** An attempt on OpenRouter times out after 120 s. That is fixed: `openrouter` is a reserved provider name, so it takes no `providers:` entry. An attempt on a local server or gateway times out after its provider's `timeout` (default 600 s); the wait for a free slot under the provider's `concurrency` comes before that clock starts. A call makes up to 4 attempts, so one that times out every time takes 4 × the timeout plus 1 + 2 + 4 s of backoff before it becomes an API error (`… request timed out after 4 attempt(s) (600 s each, providers.ollama.timeout) — …`): about 8 minutes on OpenRouter, 40 on a provider left at the default. The model-list check `run` makes before the first call waits at most 30 s per server (less if the provider's `timeout` is lower).

**A failed call never aborts the run.** A candidate call that still fails after its retries — or hits a non-transient error such as an unknown model or a bad key — is recorded with `status: "api_error"`, `match_score: null`, `match_result: false`, an empty `response`, the message in `error`, and zero tokens/cost; its progress line shows `⚠ API error:` and the reason, and evalblink carries on. A failed judge call is recorded the same way as a judge error (see [LLM-as-judge](#llm-as-judge)). Either kind counts in the **Errors** column and is excluded from the score; the JSON and Markdown results are still written, and the end of the run prints a prominent warning with the number of pipeline errors excluded from scores and their kinds (`⚠  3 of 300 case(s) hit a pipeline error (API error) and are excluded from scores.`; `API error, judge error` when both occurred). If *nothing* could be scored, the run exits 1 (see [CI/CD integration](#cicd-integration)). A combo where every case is a pipeline error has no score: `—` in the tables, `score: null` in the JSON, and it is never named best, fastest or best value; when nothing at all was scored, the output gives no recommendation.

No single test case can crash a run: anything unexpected while rendering or scoring one case (for example a template that uses `random`) records that case as `status: "internal_error"`, the same way as an API error, and the run carries on.

**Ctrl-C** stops a run at once: queued calls are dropped, calls in flight are abandoned (no more retries), evalblink prints `Interrupted — no results written.` and exits 130. Before the first call, `run` checks that it can write to `results/`; if it can't (a read-only directory, or a file named `results`), it exits 1 without spending anything.

## Caching

Every successful API response (candidate and judge) is cached under `.evalblink_cache/` by the SHA256 of the request payload: model (the full ID, `ollama:` prefix included, and a local server's address), rendered system prompt, rendered prompt, temperature, max_tokens, and any `inference` request parameter (`top_p`, `seed`, `response_format`, `extra_body`). When you iterate on prompt v2, all v1 responses are served from the cache without a new call, so you don't pay for them again. Failed calls are never cached. A judge reply that arrives but can't be parsed (`judge_error`) *is* cached: `--no-cache` retries it for that run only (it neither reads nor writes the cache), so run `evalblink cache clear --yes` to drop the bad entry for good. `--no-cache` bypasses the cache for every call of the run, candidate and judge. A cache entry that can't be read or doesn't have the expected shape counts as a miss: the call is made again and the entry is overwritten. If the cache can't be written (for example the cache directory is read-only), evalblink prints `Could not write the response cache (…); continuing.` once and the run goes on uncached; a model catalog that can't be cached also gives a warning and the command goes on.

A reply served from the cache keeps the cost and latency recorded when it was fetched (a model priced by its provider's `pricing` is priced again with the current prices, from the cached tokens). A rerun from the cache therefore shows the same **Cost** in the table, the record and `history`'s **Total Cost**, though it spent nothing. For what a run really costs, run it with `--no-cache`, or check your OpenRouter dashboard.

```bash
evalblink cache stats            # cached responses, their size, and whether the model catalog is cached
evalblink cache clear            # prints the response count only — deletes nothing
evalblink cache clear --yes      # delete every cached response
evalblink cache clear --yes --all  # also the cached model catalog (refetched on next use)
```

The model catalog (`.evalblink_cache/models.json`, used by `--dry-run`, `models` and `init`) is counted apart from responses, and `clear` keeps it unless you pass `--all`.

> Cache + `temperature: 0` = fully reproducible benchmarks.

## Results and history

`run` prints a line per finished case (on stderr), then the results (on stdout, so `evalblink run bench.yaml > results.txt` keeps only those). A 50-case run, 3 models × 2 prompts, in which three calls timed out:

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
┏━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━┓
┃ Tag         ┃ Cases ┃ Quality ┃ Errors ┃    ┃
┡━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━┩
│ edge_case   │     5 │     60% │      0 │ ⚠️ │
│ non_english │     4 │     50% │      0 │ ⚠️ │
│ billing     │    12 │    100% │      0 │    │
│ easy        │    30 │    100% │      0 │    │
│ medium      │    15 │    100% │      0 │    │
└─────────────┴───────┴─────────┴────────┴────┘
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
⚠️  Warning  : non_english quality is below 70%.
Results saved to results/2026-06-10_143205_customer-support-classification.json
Markdown report saved to results/2026-06-10_143205_customer-support-classification.md

⚠  3 of 300 case(s) hit a pipeline error (API error) and are excluded from scores.

PASS: best score meets quality_threshold (85).
```

Every run also writes two files:

```
results/
  2026-06-10_143205_customer-support-classification.json   # full data, git-friendly
  2026-06-10_143205_customer-support-classification.md     # human-readable report
```

A second run of the same benchmark within the same second gets a `-2` (`-3`, …) suffix instead of overwriting the first.

Filenames are `YYYY-MM-DD_HHMMSS_<slug>`, where the slug is the benchmark `name` lowercased with each run of non-alphanumeric characters turned into `-`, capped at 60 characters, and `benchmark` when nothing is left (e.g. a name with no ASCII letters or digits) — so any valid name gives a writable path. The Markdown report's header lists only the settings that applied to the run: the judge model and **Judge threshold** when a case was judged (`evaluation.judge_threshold`, else the default 0.7), the `weighted_match` **Per-case threshold** when such a case ran, and the **CI gate** (`quality_threshold`, with the `gate` it is restricted to) or `CI gate: none`. Its **Quality by tag** table appears only when some case has tags. In the Markdown report's per-case tables, a pipeline-error case shows its status in the Score column (`API error`, `judge API error`, `judge error`, `scorer error` or `internal error`) instead of a number, and `—` in the Match column, since it was not scored (the JSON keeps `match_result: false`). Lone UTF-16 surrogates (for example a `"\ud800"` escape in the YAML or in model output) are replaced with `?` in requests, terminal output and the Markdown report. The JSON includes schema versioning so `evalblink compare` handles old files gracefully — it never hard-blocks on a version mismatch. Version 2 adds, per case, `latency_s` (and `sample` with `repeats`) and, per combo, `score_ci`, `latency_p50_s` / `latency_p95_s` / `latency_mean_s`, `repeats` and `flaky`; a version 1 record reads with no latency, and its intervals are recomputed from its cases. Version 3 adds the prompts, the global `variables` and each test case's own inputs; version 4 adds each combo's `labels` (`[]` unless a [labeling task](#labeling-tasks-precision-recall-and-confusions); one entry per label field: `field` — `null` for `exact_match` —, `mode`, `kind` — `single` or `multi` —, `cases`, `labels` — `label`, `support`, `predicted`, `correct`, `precision`, `recall`, `f1`, rates from 0 to 1 —, `confusions`, `macro_f1`, `unreadable`, `missing`, `invented`, `findings`; `single` adds `matrix`, `other`, `several`, `accuracy`, `example`, `multi` adds `micro_f1`, `exact_sets`, `avg_expected`, `avg_given`, `extras`, `duplicates`) and each `weighted_match` case's `parts`; `report` and `compare` recompute the labels from the cases of an older record. The record also carries `judge_threshold`, the judge pass mark in force (`null` when no case was judged), and the CI gate under `insights` (`quality_threshold` and `gate`). Regenerate the Markdown report at any time (it is the one the run wrote, CI gate included):

```bash
evalblink report results/2026-06-10_143205_customer-support-classification.json
```

```bash
evalblink compare results/2026-06-08_101500_customer-support-classification.json \
                  results/2026-06-10_143205_customer-support-classification.json
```

```
                  DELTA: 2026-06-08_101500_customer-support-classification →
                       2026-06-10_143205_customer-support-classification
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┓
┃ Model                       ┃ Prompt ┃ Quality Δ ┃    Cost Δ ┃ p50 latency Δ ┃ Notes        ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━┩
│ anthropic/claude-sonnet-4.6 │ v1     │   +4.0% ↑ │ +0.0002 ↑ │     -0.08 s ↓ │ within noise │
│ openai/gpt-4o-mini          │ v1     │   +6.0% ↑ │    stable │        stable │ within noise │
│ anthropic/claude-sonnet-4.6 │ v2     │    stable │    stable │     -0.12 s ↓ │              │
└─────────────────────────────┴────────┴───────────┴───────────┴───────────────┴──────────────┘

Verdict: Run B improves quality on 2/3 shared combo(s). None of these gains is beyond noise (95%).
```

Changed combos are listed first. Scores leave out pipeline-error cases, so when a shared combo's error count differs between the runs, its quality Δ compares different sets of cases. Such a row is yellow, its Notes column reads `pipeline errors 2 → 0`, and the verdict leaves it out of its counts and says how many were left out. A shared combo with nothing scored in either run reads `no score in either run` and is left out the same way. The verdict counts gains and drops: `Run B improves quality on 2/3 shared combo(s).`, `Run B regresses quality on 1/3 shared combo(s).`, `Run B improves quality on 1/3 shared combo(s) and regresses on 1/3.` or `Run B leaves quality unchanged on all 3 shared combo(s).` When some of the changes are within noise, it adds how many are beyond it (`None of these gains is beyond noise (95%).`, `1 of these drops is beyond noise (95%).`); the unchanged verdict has no such note. Use `--detailed` to see which cases changed. `--detailed` adds per-combo test-case transitions (regressed / improved / new error / recovered), for a labeling task the labels whose F1, precision or recall changed, per field and drops first (`LABEL CHANGES`, with each run's macro F1), and a global summary.

`evalblink history` lists the runs in `results/`, newest first, one row each: **Run ID**, **Benchmark**, **Timestamp**, **Best Score** (the highest combo score; `—` when nothing was scored), **Total Cost** (`unknown`, or the known part `+ ?`, when a call had no price) and **Errors**. **Total Cost** is the only place the run total appears: the results table and the Markdown report give each combo's cost (judge calls included) with no total line, and in the JSON it is the sum of `results[].total_cost`. Cached replies count at their original cost (see [Caching](#caching)).

`report` and `compare` exit with a one-line message when a results file is missing, unreadable, not JSON, or not shaped like a run record (it needs string `benchmark` and `timestamp` fields and a well-formed `results` list). `history` lists every readable run and prints `⚠  <reason>. Skipped.` for each file it can't use (`⚠  results/bad.json is not an evalblink run record: 'benchmark' is missing or not a string. Skipped.`). `report` and `history` recompute the insights from `results`, so the `pipeline error(s) excluded from scoring` line and the history **Errors** column show the run total, matching the warning at the end of the run.

## Prompt recommendations

`evalblink advanced-reco` sends a finished run's failed cases to an advisor model and asks how to improve the prompts. Configure the advisor in the benchmark's `advanced_reco:` block:

```yaml
advanced_reco:
  model: openai/gpt-oss-20b     # the advisor (OpenRouter or provider:model)
  auto: false                   # true: ask it after every `evalblink run`
  instructions: |               # optional context for the advisor
    Users are French-speaking support agents; keep the bare-label output.
  max_failures: 30              # optional
  max_tokens: 8192              # optional
  prompts: [v2]                 # optional: only these prompts
  # variants: 3                 # optional, 1-5: write prompt variants as a new benchmark instead
```

```bash
evalblink advanced-reco                          # the only YAML in benchmarks/, its latest run
evalblink advanced-reco benchmarks/my.yaml --run 2026-10-30_0814   # a run ID (prefix) or a results path
evalblink advanced-reco benchmarks/my.yaml -m ollama:qwen3:8b       # another advisor than the block's
```

**Where the advisor runs.** The advisor reads your test cases' inputs and the replies, so choose it like a candidate model:

| Advisor | `model:` | The failed cases go to | Needs |
|---|---|---|---|
| Hosted | an OpenRouter ID (`openai/gpt-oss-20b`) | OpenRouter and the model's vendor | `OPENROUTER_API_KEY` |
| Vendor API | `openai:…`, `anthropic:…` | the vendor | its key |
| Company gateway | `<provider>:<model>` of a provider under `providers:` (`custom:gpt-4.1`) | the gateway only | its variables (`api_key_env`, `${VAR}`) |
| Local | `ollama:qwen3:8b`, `lmstudio:…`, `llamacpp:…`, `vllm:…` | nowhere: the machine running it | the server running, the model pulled |

It can be any model, one you benchmark or not; a strong one gives better advice, and a small local one may drift from the expected structure. With confidential test cases, keep it with the candidates: on the gateway or local.

**A typical loop:**

```bash
evalblink run bench.yaml                  # a run with failed cases
evalblink advanced-reco bench.yaml        # advice on its latest run → results/<run>.reco-<advisor>.md
# add the revised template you agree with as a new prompt (v2), keep v1 to compare
evalblink run bench.yaml                  # v1's calls come from the cache; only v2's are new
evalblink compare                         # the change, and whether it is beyond noise
```

Keep the previous prompt next to the new one rather than replacing it: the same run then scores both on the same cases, and the 95 % intervals tell you whether the gain is real. A complete example: [`examples/advanced_reco.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/advanced_reco.yaml).

**What it sends.** For each prompt of the run: its template and system message, and its pass rate on each model. For each failed case (a scored case that didn't pass): its variables, what it was checked against (the expected output, the judge's criteria and reference, or the Python scorer), the reply, the judge's reasoning or the scorer's note, and the score in a graded mode. It also sends the global `variables`, `instructions`, and what each scoring mode used checks. Pipeline errors (API, judge, scorer or internal errors) are not prompt failures: they are counted, never sent. At most `max_failures` cases go out, taken in turn from each model × prompt so one weak model doesn't crowd out the others, and each value is cut at 2,000 characters. A prompt with no failed case is still sent, so the advisor can borrow from it.

**General advice, not overfitting.** The test cases are a sample of what the prompt will see. The advisor is told to fix the general causes behind several failures (an unclear instruction, a missing format rule, an ambiguous definition), to cite case ids as evidence only, never to copy a test case's input, expected output or wording into a prompt, and to say when a failure is a one-off, the model's limit, or a doubtful expected output rather than change the prompt.

**What you get.** Per prompt with failed cases: **Failure patterns**, **Concrete edits** and a **Revised template** (and a **Revised system message** when it should change), then **Other observations** when the test data or the scoring looks wrong. The reply is written by the advisor in that structure, so a small model may drift from it. `advanced-reco` prints it, then the call's tokens and cost, and saves it as `results/<run_id>.reco-<model>.md` (the advisor's id with `:` and `/` turned into `-`: `….reco-custom-advisor.md`) with a header (run, advisor, generation time, prompts, failed cases sent, pipeline errors left out, tokens and cost) and the pass-rate table:

```markdown
# Prompt recommendations — Ticket triage (prompt recommendations)

- **Run ID:** 2026-12-09_075541_ticket-triage-prompt-recommendations
- **Advisor model:** custom:advisor
- **Generated:** 2026-12-09 07:55:42
- **Prompts:** v1
- **Failed cases sent:** 5
- **Advisor call:** 120 prompt + 195 completion tokens, $0.000000

## Pass rates

| Model | Prompt | Score | Pass/Scored | Errors |
| --- | --- | --- | --- | --- |
| custom:small-model | v1 | 62.5% | 5/8 | 0 |
| custom:large-model | v1 | 75.0% | 6/8 | 0 |

## Recommendations

…the advisor's answer…
```

The terminal shows `Asking <advisor> about N failed cases of M prompt(s)…`, the answer, the call's tokens and cost, and the saved path. Nothing is applied for you: paste the revised template into the config, rerun, and check with `evalblink compare`.

**The call** goes through the same client as the rest of a run: `temperature: 0`, the response cache (`--no-cache` bypasses it), retries, and the config's `providers:` block. An OpenRouter advisor gets 600 s per attempt instead of 120 s, since a long answer from a large reasoning model takes minutes; a local one keeps its provider's `timeout`. A reply cut off, or empty for lack of tokens, says to raise `advanced_reco.max_tokens`, or, when it already is the model's own output limit (the catalog's), to send fewer cases (`max_failures`, `prompts`) or use another advisor. Before it, the advisor is checked as `run` checks its models: an OpenRouter ID needs `OPENROUTER_API_KEY` and must be in the catalog (`Unknown advisor model …  Did you mean …?`), a local one's server must answer and list it.

**`auto: true`.** `run` checks the advisor before the run (key, server, catalog), then asks it after the run when a case failed. Only the path of the saved recommendations and the call's cost are printed, under the results. The advice never changes `run`'s exit code: a failed advisor call is a warning (`⚠  advanced_reco (<model>): …`), and the run's results are already saved. `--dry-run` adds the advisor's estimated cost at its worst to the total: the `max_failures` largest case runs, each sent as the advisor gets it (a reply of the full `inference.max_tokens`, a judge's reasoning of the full `judge_max_tokens`, each value cut at 2,000 characters), and an answer of the full `max_tokens`. Each run then pays for one more call, so in CI prefer `auto: false` and run `advanced-reco` when you want an analysis. With `variants: N` too, the call writes [prompt variants](#prompt-variants) instead of the advice, after every run with a scored case of the base prompt (even when none failed): the per-variant lines and the new file's path are printed under the results, a file already there is never replaced (`<config>.variants-2.yaml` …), the variants keep the whole config (all its test cases and prompts) whatever `run`'s filters, and a failure is a warning naming `evalblink advanced-reco --variants N`. The new file keeps the `advanced_reco` block as it is, `auto` and `variants` included, but its header comment marks it as generated: running it writes no new variants (a dim note says so, with the `advanced-reco` command that does), so runs never chain files. Remove that comment to have `auto` vary it like any config.

**Which run.** Without `--run`, the latest run of the config's benchmark (by `name`). With `--run`, any record; a run of another benchmark gets a note. Run records store their prompts, global variables and each test case's own inputs (`prompts`, `variables`, `test_cases`; schema version 3), so the analysis sees the templates that produced the replies even after you edit the config. A record written before that is read with the config's prompts and test cases as they are now, with a note.

**Exits.** `Nothing to improve: every scored case passed.` exits 0 with no call; a run where nothing was scored exits 1. Exit 1 with a one-line message for an invalid config, no advisor model (no block and no `-m`), no run of the benchmark, a bad results file, an unknown model or provider, a missing key, a local server that is down, or a failed call.

### Prompt variants

```bash
evalblink advanced-reco bench.yaml --variants 3                    # 3 variants of the run's best prompt → bench.variants.yaml
evalblink advanced-reco bench.yaml --variants 2 --prompt v1        # of another prompt of the config
evalblink advanced-reco bench.yaml --variants 1 --out bench_v2.yaml --force   # another file name, overwritten if it exists
```

`--variants N` (a whole number from 1 to 5; `0` gives the advice even when `advanced_reco.variants` is set; anything else is a usage error, exit 2) asks the advisor for N rewrites of one prompt instead of advice, and writes a new benchmark ready to run: the original config with the variants added as new prompts. `advanced_reco.variants: N` does the same without the flag (the flag replaces it), and with `auto: true` after every run. `--prompt`, `--out` and `--force` need one of them.

**The base prompt.** One per call, always one of the config's prompts (the new benchmark must hold its base; a newer run of the same benchmark, of its variants file say, is read for the config's prompts only): the prompt of the run with the best fail-safe pass rate (every model's cases pooled, unscored cases counted as failures; a tie goes to the first in the config), among `advanced_reco.prompts` when set (none of them ran → exit 1, suggesting `--prompt`); a prompt with no scored case (every case a pipeline error) comes after every prompt with one. `--prompt ID` picks any prompt of the config that ran, even one outside `advanced_reco.prompts` (a prompt the config doesn't hold, a variant say, or one that didn't run → exit 1, listing the config's prompts that ran). A run with none of the config's prompts exits 1, naming the config to run first or `--run`. Only the base prompt's failed cases are sent (at most `max_failures`), with its pass rates, `instructions` and the scoring modes, as for the advice. When nothing of it was scored, exit 1.

**Strategies**, in this order, the first N used:

| # | Strategy | Variant id | What the advisor is asked for |
|---|---|---|---|
| 1 | `fix` | `<base>-fix` | Minimal, general edits that address the failure patterns. With no failed case, it tightens and clarifies the prompt instead (the variants are still written, and the output says so) |
| 2 | `concise` | `<base>-concise` | The shortest prompt that keeps every general rule and the behaviour, about half the base's length or less, for production cost. When every case of the base is scored by `exact_match`, `json_match`, `json_schema` or `weighted_match`, it also asks for the shortest reply the scorers accept |
| 3 | `restructured` | `<base>-restructured` | The same rules in another structure: a role, numbered rules, the output format, definitions |
| 4, 5 | `alternative` | `<base>-alt-1`, `<base>-alt-2` | An approach different from every other variant |

With 2 variants or more, `concise` is always one of them. An id already in the config gets `-2`, `-3` …. The advisor answers with one JSON object (a code fence is allowed): the failure patterns and exactly N variants, each with its rationale, template and system message. It is told the same rules as for the advice: general rules only, never a test case's input, expected output or wording, case ids as evidence only, and every Jinja2 variable of the base kept.

**Checks on each variant.**

- **Dropped** (with its reason): a Jinja2 syntax error in its template or system message, a variable of the base prompt it no longer uses, a variable that not every test case provides (the global `variables` and each case's own), or a render that fails on a test case. When every variant is dropped, exit 1 and nothing is written but the report.
- **Flagged, kept**: possible leaks of test-case text, i.e. text the variant shares with a test case's variables, expected output, judge criteria or reference, and the base prompt doesn't: 6 words in a row or more (case, punctuation and spacing ignored), or a distinctive token (a number of 3 digits or more, a decimal or thousands separator included and the number read as one token, like `9.90`, `1,200` or `12.5` in `12.5%` — not `1.0` or `0.5` —, or a token of 4 characters or more mixing letters and digits, like `STAFF50`). Each names the case and the shared text, cut at 60 characters.
- **Length**: characters of the template and system message, and their estimated tokens (4 characters per token, as `--dry-run` counts), against the base's: `1,240 → 520 chars (-58 %)`.

**The new benchmark** is `<config>.variants.yaml` in the config's directory, so its relative paths (a `test_cases: {file: …}` file, `python` scorers, a `ca_bundle`) keep working; `--out PATH` names another file in that directory (another directory, or the config itself, exits 1). An existing file exits 1 naming `--force` and `--out`, before any call; with `--force` it is replaced. Under `auto`, an existing file is never replaced: the next free `<config>.variants-2.yaml`, `-3` … is written. The config's text is kept as it is — comments, test cases, a `test_cases: {file: …}` reference, the same `name` — and the variants are inserted at the end of its top-level `prompts:` list, at its indentation, each under comments: a header (the run, the advisor, the base prompt, and the warning below), then per variant its strategy, its length against the base, its rationale and any possible leak. A multi-line template is written as a literal `|` block when it round-trips, else quoted. When the `prompts:` list can't be edited in place (flow style, an anchor, an unusual layout), the whole config is written again by a YAML dumper, with a comment saying its comments were not kept, and a warning. Before anything is written, the new file is loaded as `run` loads a config and checked: it must validate, its test cases must equal the original's, the original prompts must be unchanged and the new ones must be the variants; otherwise exit 1 and nothing is written but the report. The file is written through a temporary file, never half-written. A variants file in `benchmarks/` is one more YAML there: `run` and `validate` without a path then no longer pick the only YAML there, so name the file you run.

**The report** `results/<run>.variants-<advisor>.md` (never replaced: another variants call on the same run and advisor writes `…variants-<advisor>-2.md`, `-3` …, and the terminal prints the path written) holds the run, the advisor, the base prompt, the strategies, the call's tokens and cost, the failure patterns, each variant (strategy, length, rationale, possible leaks, its full template and system message) and the dropped ones with their reason. A reply that isn't the JSON asked for (not JSON, not an object, another number of variants, a variant without a template) exits 1 with a one-line reason, and the raw reply is saved in the report for inspection (the failure patterns are informational: a malformed one is dropped, never the variants); a reply cut off at `max_tokens` says so, with the same advice as for the recommendations.

**The terminal** shows one line per variant (id, strategy, length change, `⚠ N possible leaks` with the first ones), the dropped ones, the new benchmark's path and the next steps: `evalblink run <new file> --dry-run`, `evalblink run <new file>` (the original prompts' replies come from the cache), then `evalblink compare` — or, when the run the variants came from had filters (`run -m/-p/--tag/--limit`), `evalblink compare <that run> <new run ID>`, since plain `compare` pairs only runs with the same filters and the new file is meant to be run whole. The variants are compared with their base in the new run's own results table: each score with its 95 % interval, `within noise` when a difference isn't real, and the **Best value** line. Since the new file keeps the benchmark's `name`, `compare` pairs its run with the run the variants came from: the variants appear there only as `only in B` combos, so it checks that the original prompts didn't move. Later `advanced-reco` calls without `--run` read the newer run (still varying one of the given config's prompts).

**Overfitting.** The variants are written from the failures of the very test cases they will be scored on, so a gain on them may not carry over to production. Read each variant's possible leaks, judge the gain by its 95 % interval (a difference "within noise" is not a gain) and the **Best value** line, and confirm it on new inputs before shipping a variant.

**Cost.** One advisor call, like the advice (temperature 0, the cache, retries, the providers, `request_interval`, keep-awake). With `auto: true` and `variants`, `--dry-run` counts the advisor at its worst as for the advice, plus the larger request; the N templates of the answer are within `max_tokens`.

## Environment variables and files

evalblink reads every secret from the environment, never from the YAML. It loads a `.env` file from the folder you run it in, or the nearest parent that has one (never from the installed package); a variable already set in the environment wins over the same one in the file. Save `.env` as UTF-8. [`.env.example`](https://github.com/alexandre-darmon/evalblink/blob/main/.env.example) lists the usual ones.

| Variable | Read by | Notes |
|---|---|---|
| `OPENROUTER_API_KEY` | `run`, `advanced-reco` | Only when an OpenRouter model, judge or advisor is called. `validate`, `--dry-run`, `models`, `init` and runs of local, gateway or vendor models only need none |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` | `run`, `advanced-reco` | Only when an `openai:` or `anthropic:` model, judge or advisor is called |
| A provider's `api_key_env` (`CUSTOM_API_KEY`) | every call to that provider | Sent as `Authorization: Bearer <key>` unless `api_key_header` / `api_key_prefix` say otherwise |
| Every `${VAR}` in a provider's `base_url`, `headers` or `ca_bundle` | every call to that provider | Unset ones stop `run` before any call, all named in one message |
| `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY` | httpx, for every request | Without them, the operating system's proxy settings apply (macOS, Windows). Put an internal gateway's host in `NO_PROXY` |
| `SSL_CERT_FILE` | every request | A CA bundle for all requests; a provider's `ca_bundle` sets one for that provider only. `REQUESTS_CA_BUNDLE` is not read (the error says so when it is set) |

**Files evalblink writes**, in the folder you run it from:

| Path | Written by | Holds |
|---|---|---|
| `results/<timestamp>_<name>.json` | `run` | The run record: config summary, prompts, variables, each case's inputs, reply, score, tokens, cost, latency (see [Results and history](#results-and-history)) |
| `results/<timestamp>_<name>.md` | `run`, `report` | The Markdown report |
| `results/<run>.reco-<advisor>.md` | `advanced-reco`, `run` with `auto: true` | The advisor's recommendations |
| `results/<run>.variants-<advisor>.md` | `advanced-reco --variants`, `run` with `auto: true` and `variants` | The variants report: failure patterns, each variant's text, length and possible leaks, the dropped ones (or the raw reply it could not use) |
| `<config>.variants.yaml` (next to the config) | the same | The benchmark with the variants added (`--out` picks the name; `auto` numbers it `<config>.variants-2.yaml` … instead of overwriting) |
| `.evalblink_cache/<sha256>.json` | every completion call | One reply per request (its text, tokens, cost, latency), keyed by the full request; never the key or a header |
| `.evalblink_cache/models.json` | `models`, `init`, and `run` / `--dry-run` / `advanced-reco` with an OpenRouter model | OpenRouter's public model catalog, kept 24 h |

The records hold your test cases' inputs and the models' replies: keep `results/` and `.evalblink_cache/` out of a public repository (`results/*` and `.evalblink_cache/` in `.gitignore`), and commit a record by hand when you keep it as a `compare` baseline. No key, header or provider URL is written to them; messages that name a provider show its URL as `scheme://host:port/path`, with a user:password, a query or a `${VAR}` value masked.

## CI/CD integration

### GitHub Action

The repository is a GitHub Action: it installs evalblink, runs the benchmark, puts the Markdown report in the job summary, and fails the job on the gate or on a regression.

```yaml
# .github/workflows/llm-eval.yml
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - id: eval
        uses: alexandre-darmon/evalblink@v0.2.3
        with:
          config: benchmarks/my-benchmark.yaml
          openrouter-api-key: ${{ secrets.OPENROUTER_API_KEY }}
          baseline: benchmarks/baseline.json   # optional
          max-drop: 2                          # points; default 2
      - uses: actions/upload-artifact@v7
        if: always()
        with: {name: evalblink-results, path: results/}
```

| Input | Default | |
|---|---|---|
| `config` | the only YAML in `benchmarks/` | Benchmark YAML |
| `args` | — | Extra `evalblink run` flags: `--tag smoke --limit 20`, `--no-cache`, `--dry-run` |
| `openrouter-api-key` | the job's `OPENROUTER_API_KEY` | Pass a secret; not needed with `--dry-run` |
| `baseline` | — | A kept run record; adds `compare <baseline> --fail-on-regression <max-drop>`. Make it with the same `args` filters as the run, or the compare step fails |
| `max-drop` | `2` | Pass-rate drop, in points, the baseline tolerates |
| `package` | `evalblink` | What to `pip install`: `evalblink==0.2.3` to pin, `.` for a checkout |
| `python-version` | `3.12` | |

Outputs: `json` and `markdown`, the paths of the run record and report (empty on a dry run).

**Budget check.** A live run never reads `max_cost_usd`; only `--dry-run` does. To stop the job before any paid call, put a dry-run step before the live one: it exits 1 when the estimate exceeds `max_cost_usd` or a model isn't in the OpenRouter catalog, and needs no key.

```yaml
    steps:
      - uses: actions/checkout@v7
      - uses: alexandre-darmon/evalblink@v0.2.3   # estimate only
        with:
          config: benchmarks/my-benchmark.yaml
          args: --dry-run
      - uses: alexandre-darmon/evalblink@v0.2.3   # the live run
        with:
          config: benchmarks/my-benchmark.yaml
          openrouter-api-key: ${{ secrets.OPENROUTER_API_KEY }}
```

### Exit codes

`evalblink run` exits `0` (pass) or `1` (fail), so it also works as a plain step:

```yaml
- run: evalblink run my_benchmark.yaml
  env:
    OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
```

- **Exit 1 before any API call** when the config fails validation, `OPENROUTER_API_KEY` is unset, empty or whitespace-only while an OpenRouter model is used, or a local server is down or lacks a model. `--dry-run` needs no API key.
- **Exit 1 when nothing could be scored** — every case of the run is a pipeline error (`api_error`, `judge_api_error`, `judge_error`, `scorer_error`, `internal_error`). The results are still written.
- **Otherwise the `quality_threshold` gate decides:** the best fail-safe pass rate among the gated combos (every combo without a `gate`) ≥ `quality_threshold` → exit 0; below it → exit 1. With no `quality_threshold`, exit 0. The JSON record's `insights.passed` matches the exit code: it is `false` whenever nothing could be scored, even with `quality_threshold: 0` or none. The gate is fail-safe: it counts every case that could not be scored as a failure (passed / total cases), so a run where most calls failed can't pass on the few that were scored — while one timeout in a strong run still passes. The **Score** column itself still covers scored cases only (pipeline errors are counted under **Errors**), and when any occurred, the run ends with a warning giving their count and kinds. A failed gate blames unscored cases (`… once the N case(s) that could not be scored count as failures.`) only when they decided it: N counts the unscored cases of the gated combos (every combo, without a `gate`) that have some score and whose scored cases alone would meet `quality_threshold`. When the gate covers several combos, the line names the ones it blames: `… once the N case(s) of <model> / <prompt>, … that could not be scored count as failures.` A gate over combos with no score at all always fails, whatever the threshold (`0` included): `FAIL: <gate> has no score: every gated case hit a pipeline error.`
- **`gate:`** narrows the gate to one combo: `gate: {model: openai/gpt-4o-mini, prompt: v2}` makes the PASS/FAIL line read `PASS: openai/gpt-4o-mini / v2 score meets quality_threshold (80).` Either key can be left out. A `--model` / `--prompt` filter that removes the gated combo drops the gate for that run, with a note.
- `--dry-run` exits 1 when the estimate exceeds `max_cost_usd` or a model isn't in the OpenRouter catalog (with a `did you mean` suggestion), 0 otherwise.
- **Regression check between runs:** `evalblink compare <baseline> --fail-on-regression POINTS` compares a kept run record with the latest run of the same benchmark, and exits 1 when a combo's pass rate drops by more than `POINTS` (`0` = any drop beyond ±0.05). The rate counts cases that couldn't be scored as failures, like the gate, so a run that breaks with new API errors fails it. When that latest run used other `run` filters than the baseline (a `--tag` / `--limit` slice against a full-run baseline), it ran other test cases: the check names both sides' filters and exits 1 rather than fall back to an older run (`… Run the benchmark with the same filters as the baseline, or refresh the baseline.`), so make the baseline with the same filters (the Action's `args`). With the same filters, combos that ran different test cases (the test set changed) aren't compared, and when no combo can be compared at all — the test set changed, or a model was renamed — it exits 1 and asks you to refresh the baseline. It also exits 1 when the shared combos have no score in either run (`FAIL: nothing to compare — no shared combo with the same test cases has a score in either run (every case hit a pipeline error).`), and when the runs made after the baseline are all of other benchmarks — a renamed benchmark: `FAIL: no regression check possible. No run of '<benchmark>' in results/ made after the baseline: the runs since are of other benchmarks (…). Renamed the benchmark? Refresh the baseline.` (without `--fail-on-regression`: `No run of '<benchmark>' in results/ newer than the baseline to compare with.`; when the baseline's own run isn't in `results/` and no run there is of its benchmark: `… No run of '<benchmark>' in results/: the latest runs are of other benchmarks (…). …`) It exits 0 with a note when there is nothing to check: `results/` holds no other run at all, or no run of any benchmark made after the baseline, as right after `cp results/<run>.json benchmarks/baseline.json` (`No run of '<benchmark>' in results/ newer than the baseline to compare with. Nothing to check.`). The baseline is never compared with a run older than its own run in `results/`: when its run is there (the same `run_id`), only the runs made after that one count (by timestamp, then same-second rerun number). A baseline whose run isn't there is compared with the latest run whatever its timestamp, which is local time. With no baseline named (`compare --fail-on-regression POINTS`), the latest run is checked against the latest earlier run of its benchmark with the same filters: when there are earlier runs but all used other filters, it exits 1 (`… Run the benchmark with the same filters as that run.`), and with no earlier run it exits 0 (`Nothing to check.`).

```yaml
# Keep a baseline record in the repo (copy one from results/ after a good run).
- run: evalblink run my_benchmark.yaml
  env:
    OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
- run: evalblink compare benchmarks/baseline.json --fail-on-regression 2
```

The regression check compares pass rates point for point; `compare` also marks the changes that are within noise (see [Statistics](#statistics-intervals-noise-and-repeats)), which tells you whether a failed check is worth a second look or a re-run with more cases.

**Choosing `POINTS` (the Action's `max-drop`).** One case is worth 100 / (test cases × `repeats`) points of a combo's pass rate: 2.5 points with 40 test cases, 10 with 10. The check fails on a drop of *more than* `POINTS`, so with the Action's default `max-drop: 2` and 40 cases a single case that flips fails the job. To tolerate one flipped case, set it a little above one case's worth (`3` for 40 cases); keep it below to fail on any flip.

**Flaky models.** Unscored cases count as failures in the regression check, and it looks at every shared combo. A rate-limited free model that hits more API errors than in the baseline run can therefore fail it even when nothing else changed. The `quality_threshold` gate looks only at the best combo (or the `gate` one), so another model's errors don't fail it. In CI, run only the models you rely on (`args: -m openai/gpt-4o-mini`, and make the baseline with the same filters), or use paid models there.

**Keeping the baseline.** After a run you're happy with, copy its record into the repo and commit it: `cp results/<run>.json benchmarks/baseline.json`. Refresh it the same way when the test cases, models, benchmark `name` or `args` filters change: combos it doesn't share with the run aren't checked, and when none can be compared the check fails. Keep `results/` and `.evalblink_cache/` out of git (list both in `.gitignore`); only the baseline needs committing.

## Limitations

What evalblink doesn't do today (some of it is on the [roadmap](https://github.com/alexandre-darmon/evalblink#roadmap)):

- **One turn per prompt.** Each call sends an optional `system` message and one user message rendered from `template`: no multi-turn conversations and no few-shot message lists (put examples in the template text).
- **Text only.** Messages are plain text: no images, audio or files in a prompt.
- **No tool or function calling, no streaming.** Only the reply's text content is scored; a reply with no text (such as a tool call) is an `api_error`. `extra_body` can't set `stream`.
- **OpenAI-compatible chat completions APIs only.** Every call goes to `/chat/completions` on OpenRouter, a vendor's OpenAI-compatible endpoint (`openai:`, `anthropic:`), or a local or self-hosted server. Native APIs (Anthropic Messages, Gemini) and what only they offer are not used.
- **One `inference:` block for every model.** No per-model `temperature`, `max_tokens` or other settings.
- **One judge per benchmark, with a fixed prompt.** `evaluation.judge_model` grades every `llm_judge` case; you write each case's `criteria` (and optional `reference`), not the judge prompt. No pairwise (A vs B) judging.
- **It calls models, not your application.** A RAG pipeline or an agent can't be the thing under test.

## CLI details

**API key.** `OPENROUTER_API_KEY` comes from the environment or a `.env` file read from the directory you run `evalblink` in (or the nearest parent that has one), never from the installed package's directory. A variable already set in the environment wins over the same one in `.env`, for every variable it holds (`CUSTOM_API_KEY` too): `OPENROUTER_API_KEY=… evalblink run` overrides the file. `evalblink run` exits 1 with a clear message, before any API call, if it is unset, empty or whitespace-only — unless none of the models it calls is OpenRouter's (local, gateway and vendor models don't need it; a vendor model needs its vendor's key). A key with a non-ASCII character (a pasted `…` or curly quote) can't be sent in an HTTP header: every call fails with a clear `api_error` (and `models` / `--dry-run` / `init` say so in one line). Save `.env` as UTF-8 (a BOM is fine); a file in another encoding is ignored with a warning. `evalblink validate` and `evalblink run --dry-run` need no API key and make no completion calls (`--dry-run` only fetches the public model catalog).

`evalblink run` and `evalblink validate` with no path use the only YAML in `benchmarks/` (what `init` writes) and print `Using <path>` to stderr. With several YAMLs there, they use `benchmarks/exact_match_classification.yaml` when it exists (as in this repo) and otherwise exit with the list to pick from; with none, they print `No benchmark config in benchmarks/.` and suggest `evalblink init` or passing a path (`evalblink validate <config.yaml>` under `validate`). A path that doesn't exist names the command the same way.

`evalblink --version` prints the installed version, and `evalblink <command> -h` lists a command's options. Short flags: `run -v` (`--verbose`), `-m` (`--model`), `-p` (`--prompt`), `-t` (`--tag`), `-n` (`--limit`); `compare -d` (`--detailed`); `advanced-reco -r` (`--run`), `-m` (`--model`), `-p` (`--prompt`) and `-o` (`--out`); `init -y` and `cache clear -y` (`--yes`).

- `models --min-context` takes values like `100k`, `8K` or `131072`; anything else is an argparse usage error (exit 2). A catalog price that is negative or non-numeric (OpenRouter quotes `-1` for its `openrouter/*` routers) is unknown: `models` shows it as `?` and `--free` leaves it out.
- `init` writes a benchmark that validates and runs as-is, for your setup, then prints what is left to set up. It asks, in turn (Enter takes the default):
  1. **A name** (default `My benchmark`).
  2. **How the models are reached**: `openrouter` (default), `local` (a server on this machine: `ollama`, `lmstudio`, `llamacpp` or `vllm`) or `gateway` (your company's OpenAI-compatible endpoint), by number or name.
  3. **The models to compare**, comma-separated. OpenRouter: the default is the free `liquid/lfm-3-1.7b:free` (or the first free catalog model if OpenRouter has retired it); `init` lists up to five free text models from the catalog (text in, text-only out) and a small paid option without free-tier rate limits, `openai/gpt-oss-20b`, with its price, never preselected; a model absent from the catalog gets a warning, and `init` carries on without suggestions when the catalog can't be fetched. Local: `init` asks for the server (default `ollama`), asks it for its models (`GET /models`) and offers the first one it lists that isn't an embedding model (`llama3.2` for Ollama when the server lists none; LM Studio and vLLM then need a name); names are written `<server>:<name>`. Gateway: `init` first asks for its base URL (such as `https://llm.mycompany.com/v1`, without `/chat/completions`), which goes in the file (a `${VAR}` in it is read from the environment; a `user:password@` is refused with its own message: the key goes in `GATEWAY_API_KEY`, or a `${VAR}` in the provider's `headers`), or nothing to read it from the `GATEWAY_URL` variable (`base_url: ${GATEWAY_URL}`); then the model names as the gateway knows them, written `gateway:<name>`, with no default. The key is never asked: the file reads it from `GATEWAY_API_KEY` (`api_key_env`).
  4. **The checks the example test cases show**, at least one, by number or name, comma-separated: `exact_match`, `contains`, `not_contains`, `regex`, `json_match`, `json_schema`, `llm_judge`, `python` (default `exact_match`; `weighted_match` is left out, its output format is fixed). `python` also writes the scorer next to the YAML, named after it (`support.yaml` → `support_scorers.py`) (a reply of at most 200 characters passes).
  5. **Whether to ask an advisor for prompt advice after each run** (`advanced_reco.auto`, default no). The `advanced_reco` block is written either way, so `evalblink advanced-reco` works on demand.

  The file has one support-desk scenario and one prompt (`{{ task }}` and the customer `{{ message }}`, each test case bringing its own task, so one prompt serves every check) and four short test cases spread over the checks you picked, in the order above: three meant to pass and one, the last, meant to fail, tagged `meant_to_fail`, with a comment saying why and how a prompt change makes it pass. With more than four checks there is one case per check, still with one meant to fail. Settings: `temperature: 0`, `max_tokens: 2048` (headroom for reasoning models), `concurrency: 2` (free models rate-limit bursts), and `request_interval`, `max_cost_usd` and `quality_threshold` in comments. The judge (`llm_judge`) and the advisor are the free `nvidia/nemotron-3-ultra-550b-a55b:free` on OpenRouter, and your first model on a local server or a gateway. A wrong answer is asked again.

  The next steps it prints depend on the connection: OpenRouter, the `.env` line or the `export` command (`$env:` on Windows) for `OPENROUTER_API_KEY` (and a vendor's key for a model such as `openai:gpt-5.4-mini`) unless it is already set; a local server, how to start it if it doesn't answer, how to pull a model it doesn't list (or, without a pull command, that it doesn't serve it), or that there is nothing to set up; a gateway, the same for `GATEWAY_API_KEY` (and `GATEWAY_URL` when you left it for later, or each `${VAR}` of the URL you gave) unless they are set. The commands it prints quote a path with spaces. It never prints a variable's value. When it suggests a `.env` file inside a git work tree that doesn't ignore it, it says to add `.env` to `.gitignore`. Several connections in one benchmark are out of `init`'s scope: see [`examples/mixed.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/mixed.yaml).

  Every question has an option, for scripts and CI: `--connection`, `--server`, `--url`, `--models` (local and gateway: the names without their prefix), `--checks` and `--reco` / `--no-reco` (`--server` alone means a local server, `--url` alone a gateway; with another `--connection` they are refused, and a malformed `--models` exits with a one-line error); `init --yes` asks nothing and takes the options given, else the defaults (OpenRouter, the default model, `exact_match`, no advisor), and exits with a message when the gateway (or LM Studio, vLLM) has no `--models`. The output file is the optional path argument, or `benchmarks/<slug>.yaml`, relative to the directory you run `init` in (never the install directory); `init` prints the absolute path of each file it writes (`benchmarks/benchmark.yaml` for a name with no letters or digits); an existing file (the YAML, its CSV or its scorer) is only overwritten after you confirm, and `--yes` refuses to. Before writing, `init` runs `validate` on the result and exits 1 without writing if there are errors.

### Keeping the machine awake

A long run — a local model on a laptop, hundreds of cases — must not stop because the machine went to sleep. While `evalblink run` and `evalblink advanced-reco` call models, evalblink keeps the machine from **idle** sleep, then lets it sleep again: at the end, on an error, on Ctrl-C.

| System | How | Without it |
|---|---|---|
| macOS | `caffeinate -i -w <evalblink's pid>`: it also ends if evalblink crashes | — |
| Windows | `SetThreadExecutionState(ES_CONTINUOUS \| ES_SYSTEM_REQUIRED)`, reset at the end (and by Windows when the process ends) | — |
| Linux | `systemd-inhibit --what=idle … tail --pid=<pid> -f /dev/null` | without `systemd-inhibit` (or a session that may inhibit), nothing |

- It prevents idle sleep only. **Closing a laptop's lid** still sleeps it, and so does a low battery or a sleep you ask for: keep the lid open and the laptop plugged in. The display may still turn off; that doesn't stop the run.
- `run --dry-run`, `validate` and the other commands call no model and never hold it.
- It never fails a run: when the inhibitor can't start, a dim note says so (`could not keep the machine awake (…)`) and the run goes on.
- To let the machine sleep: `--no-keep-awake` (on `run` and `advanced-reco`) or `keep_awake: false` in the benchmark.

### Run filters

`evalblink run` can run a slice of a benchmark without editing it. The whole config is validated first, so a filter never hides a mistake elsewhere.

| Flag | Keeps | Repeatable |
|---|---|---|
| `-m`, `--model ID` | that model, written as in `models` | yes |
| `-p`, `--prompt ID` | that prompt id | yes |
| `-t`, `--tag TAG` | test cases with that tag; given several times, cases with any of them | yes |
| `-n`, `--limit N` | the first N test cases, in config (or file) order, after `--tag`; all of them when there are fewer | no |

```bash
evalblink run my_benchmark.yaml -m openai/gpt-4o-mini -p v2
evalblink run my_benchmark.yaml -t edge_case -t non_english -n 5
```

- A filtered run prints `Filtered: 1 model(s) × 1 prompt(s) × 4 case(s)` to stderr, and `--dry-run` estimates only the slice.
- An unknown name exits 1 with the available ones: `No model 'openai/gpt-4o-mni' in the config. Available: openai/gpt-4o-mini, anthropic/claude-sonnet-4.6, mistralai/mistral-small-2603`. When no test case has any of the given tags, it exits 1 too (`No test case has tag 'smoke'.`; with several, `… 'smoke' or 'billing'.`), and `--limit` must be 1 or more (a usage error, exit 2).
- A `--limit` above the number of test cases runs them all and says so (`Note: --limit 99 is above the 5 test cases: running all.`). A limit that leaves no case out isn't recorded as a filter, so `compare` pairs the run with the full ones.
- A `gate` whose model or prompt is filtered out is dropped for that run, with `Note: gate ignored — its combo is filtered out.`; the `quality_threshold` gate then looks at the best combo of the slice.
- The filters are saved in the JSON record as `filters` (for example `{"tag": ["edge_case"], "limit": 5}`; `null` without filters). `evalblink compare` with no run named pairs the latest run with the latest earlier run of the same benchmark and filters (a copy of the latest run in `results/`, with its `run_id`, is not an earlier run), and `compare --fail-on-regression` fails (exit 1) when the latest run's filters differ from the baseline's or, with no run named, when every earlier run of the benchmark used other filters (see [Exit codes](#exit-codes)).
