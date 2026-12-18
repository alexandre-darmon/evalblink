![evalblink: benchmark LLM prompts × models. Quality, cost and latency in one command.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/banner.svg)

Vendor-neutral Python CLI to benchmark LLM prompts and models on your own data: quality, cost and latency, with the confidence interval that tells you whether a difference is real.

```bash
pipx install evalblink        # or: uv tool install evalblink
evalblink init                # a few questions (Enter = defaults) → a benchmark that runs as-is
evalblink run benchmarks/my-benchmark.yaml
```

Rather keep your test cases in a spreadsheet? `evalblink init --csv` writes them as `benchmarks/my-benchmark.csv`, next to the YAML.

Ready-made configs, one per setup, in [`examples/`](https://github.com/alexandre-darmon/evalblink/tree/main/examples): [OpenRouter](https://github.com/alexandre-darmon/evalblink/blob/main/examples/openrouter.yaml), [local models](https://github.com/alexandre-darmon/evalblink/blob/main/examples/local.yaml), a [company gateway](https://github.com/alexandre-darmon/evalblink/blob/main/examples/company_gateway.yaml), [local and hosted in one table](https://github.com/alexandre-darmon/evalblink/blob/main/examples/mixed.yaml), and [prompt recommendations](https://github.com/alexandre-darmon/evalblink/blob/main/examples/advanced_reco.yaml).

New to prompt evaluation? Four short [methodology guides](https://github.com/alexandre-darmon/evalblink/tree/main/docs/guides) walk through the workflow: [design your test set](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/01_design_your_test_set.md), [write a testable prompt](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/02_write_a_testable_prompt.md), [read your results](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/03_read_your_results.md) and [refine your prompt](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/04_refine_your_prompt.md).

**Contents:** [Quickstart](https://github.com/alexandre-darmon/evalblink#quickstart) · [Configuration](https://github.com/alexandre-darmon/evalblink#configuration) ([environment variables](https://github.com/alexandre-darmon/evalblink#environment-variables), [test cases from a file](https://github.com/alexandre-darmon/evalblink#test-cases-from-a-file)) · [Evaluation modes](https://github.com/alexandre-darmon/evalblink#evaluation-modes) · [Local models](https://github.com/alexandre-darmon/evalblink#local-models) · [Company LLM gateways](https://github.com/alexandre-darmon/evalblink#company-llm-gateways) · [Numbers you can trust](https://github.com/alexandre-darmon/evalblink#numbers-you-can-trust) · [Cost estimation](https://github.com/alexandre-darmon/evalblink#cost-estimation) · [Comparing runs](https://github.com/alexandre-darmon/evalblink#comparing-runs) · [Prompt recommendations](https://github.com/alexandre-darmon/evalblink#prompt-recommendations) · [Recipes](https://github.com/alexandre-darmon/evalblink#recipes) · [CI/CD](https://github.com/alexandre-darmon/evalblink#cicd) · [Troubleshooting](https://github.com/alexandre-darmon/evalblink#troubleshooting) · [CLI reference](https://github.com/alexandre-darmon/evalblink#cli-reference) · [Methodology guides](https://github.com/alexandre-darmon/evalblink/tree/main/docs/guides) · [Full reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md)

---

## Why evalblink

- **Python-native.** `pip install` and a YAML file. No Node.js, no SDK to wrap your code in.
- **Vendor-neutral.** Every major model through [OpenRouter](https://openrouter.ai) with one API key, models on your own machine, and your company's LLM gateway, side by side. Not owned by any vendor you're evaluating.
- **Your data can stay in-house.** With local or gateway models (judge and advisor included), nothing goes to openrouter.ai.
- **Your data, not public benchmarks.** Public benchmarks leak into training data; your prompts, inputs and labels don't.
- **Quality, cost and latency together.** Cost per model × prompt (judge calls included), p50 / p95 latency, and a dry run that estimates the bill before you spend a cent.
- **Honest numbers.** Every score comes with a 95 % interval, and the recommendation says which combos are within noise of the best — so 2 points on 50 cases isn't read as a winner.
- **CI-ready.** Exit codes, a quality gate, a regression check against a baseline, and a ready-made GitHub Action.

---

## Features at a glance

| | evalblink |
|---|---|
| Install | `pip` / `pipx` / `uv tool`, Python 3.10+ |
| Models | Every OpenRouter model with one key, OpenAI, Anthropic, Google and Mistral directly with theirs, local ones (Ollama, LM Studio, llama.cpp, vLLM) and any OpenAI-compatible server or company gateway, side by side in one table |
| Scoring | `exact_match`, `contains` / `not_contains` / `regex`, `json_match`, `json_schema`, `weighted_match`, Python scorers and an LLM judge, mixed in one benchmark |
| LLM judge | Reference-guided, bias guardrails, self-preference warning |
| Statistics | A 95 % interval on every score, the combos within noise of the best, `repeats` with a flaky-case report |
| Cost | Per call, judge calls included; a dry-run estimate and a budget |
| Latency | p50 / p95 per combo, and its change in `compare` |
| Per-category breakdown | Tags, with automatic warnings |
| Labeling tasks | Precision, recall and F1 per label (one or several labels per case, in text or JSON), what to fix first, a confusion matrix, and their change in `compare --detailed` |
| Run comparison | `compare`, per-case transitions with `--detailed`, a CI regression gate |
| Prompt advice | `advanced-reco`: a model of your choice reads the failed cases and proposes general prompt edits and a revised template; `--variants N` writes N rewrites of a prompt (one much more concise) into a new benchmark, ready to run on the same test cases |
| CI | Exit codes, a quality gate, a GitHub Action |
| Reports | Terminal, JSON, Markdown |
| Cache | Every reply cached locally: a rerun is reproducible and makes no new paid call |

---

## What it does

Define a benchmark in YAML. Run one command. Get a results matrix, a Markdown report, a JSON record, and a local cache so prompt iteration costs almost nothing.

![Results of evalblink run: a progress line per case, a table of six model and prompt combinations with score and 95% interval, pass count, errors, tokens, cost and p50 latency, quality by tag, precision and recall per label, a recommendation with the combos within noise and the fastest one, and a PASS verdict.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/run-output.svg)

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

</details>

A sample 50-case run (3 models × 2 prompts, `quality_threshold: 85`) in which three calls timed out. Read it this way:

- **Score (95% CI)** is the pass rate over the cases that could be scored, and the range it would plausibly take on other cases like yours. A failed API call or judge reply is a *pipeline error*: counted under **Errors**, never as a wrong answer.
- **Within noise** lists the combos that can't be told apart from the best one. Here, with 50 cases, five combos tie: pick on cost (**Best value**) or speed (**Fastest**), or add cases.
- **Quality by tag** shows where the best combo breaks: a 96 % average can hide 50 % on non-English messages.
- **Labels** appears when the expected outputs are labels (`exact_match`, or a text field of `json_match` / `weighted_match` rows, one or several per case): per label, how often the model is right when it gives it (**Precision**), how many of its cases it gets (**Recall**), both together (**F1**), and what it most often gave instead. When something stands out, a **TO FIX FIRST** list says what to change in the prompt: a format problem, the label pair most often confused, a label missed or overused, too many labels per reply. Here nothing does: one `account` message was labeled `billing`, once. The Markdown report adds every combo's confusions.
- The last line is the CI gate. Progress goes to stderr and results to stdout, so `evalblink run bench.yaml > results.txt` keeps only the results.

---

## Quickstart

**1. Install and set your key**

```bash
pipx install evalblink        # or: uv tool install evalblink / pip install evalblink
export OPENROUTER_API_KEY=your_key_here    # or put it in a .env file
```

`validate` and `run --dry-run` need no key, and neither do local or gateway models. On macOS, where `pip` is often missing, use `pipx` (`brew install pipx && pipx ensurepath`) or `python3 -m pip install evalblink`. Check with `evalblink --version`; upgrade with `pipx upgrade evalblink`. Developing evalblink itself? `pip install -e ".[dev]"` from the repo root.

**2. Write a benchmark** — or let `evalblink init` write one for you.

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

Templates are Jinja2: `{{ variable }}`, double braces. Past a handful of cases, load them from a [CSV, TSV or JSONL file](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#test-cases-from-a-csv-or-jsonl-file) instead.

**3. Check, estimate, run**

```bash
evalblink validate my_benchmark.yaml          # static check: typos, missing variables, bad patterns — no API calls
evalblink run my_benchmark.yaml --dry-run     # cost estimate, no completion calls
evalblink run my_benchmark.yaml               # then open results/<run>.md
```

Want a $0 first run? The configs in [`benchmarks/`](https://github.com/alexandre-darmon/evalblink/tree/main/benchmarks) use only free (`:free`) OpenRouter models, which are rate-limited, so expect the occasional retry:

```bash
git clone https://github.com/alexandre-darmon/evalblink && cd evalblink
evalblink run benchmarks/exact_match_classification.yaml
```

---

## Configuration

A benchmark is one YAML file. Only `name`, `models`, `prompts` and `test_cases` are required; everything else has a default. Run `evalblink validate <file>` after every edit: it checks every key offline, suggests the right name for a typo (`qualty_threshold` → `quality_threshold`) and trial-renders every prompt against every test case.

<details>
<summary>Every key in one annotated file</summary>

```yaml
# benchmark.yaml — every key, with its default when it has one.
name: "Ticket triage"                   # shown in reports; `compare` pairs runs of the same name

models:                                 # one row per model × prompt
  - "openai/gpt-4o-mini"                # OpenRouter: vendor/model (needs OPENROUTER_API_KEY)
  - "ollama:qwen3:8b"                   # local: ollama: / lmstudio: / llamacpp: / vllm: (no key)
  # - "anthropic:claude-haiku-5-5"      # a vendor's own API: openai: / anthropic: / google: / mistral: (its key)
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

</details>

| Key | Default | What it does |
|---|---|---|
| `name` | required | The benchmark's name, in reports and results file names; `compare` pairs runs of the same name |
| `models` | required | The models to compare: `vendor/model` on OpenRouter, `provider:model` for a vendor's own API, a local server or a gateway |
| `providers` | built-in local servers | Where a `provider:` prefix points: a company gateway, a server on another machine or port |
| `prompts` | required | The prompt versions to compare: `id`, `template`, optional `system` |
| `variables` | none | Values every template can use; a test case's own `variables` override them |
| `test_cases` | required | The cases, inline or from a CSV / TSV / JSONL file |
| `inference` | `temperature: 0`, `max_tokens: 100` | Settings of every candidate call |
| `evaluation` | none | The judge (`judge_model`, `judge_threshold`, `judge_max_tokens`) and `weighted_match` settings |
| `quality_threshold` | no gate | The CI gate, a pass rate in % |
| `gate` | the best combo | Which model and/or prompt the gate checks |
| `max_cost_usd` | no budget | The budget `--dry-run` checks |
| `concurrency` | `5` | Requests in flight at once |
| `request_interval` | `0` | Seconds between two requests to one server |
| `repeats` | `1` | Runs of each case, to measure flakiness |
| `advanced_reco` | off | The advisor model for `evalblink advanced-reco` |
| `keep_awake` | `true` | Keep the machine from idle-sleeping while `run` and `advanced-reco` call models |

Every key, its accepted values and what `validate` checks: [Configuration reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#configuration-reference).

### Environment variables

Secrets never go in the YAML. evalblink reads them from the environment or from a `.env` file in the folder you run it from (or a parent); a variable already set in the environment wins. Start from [`.env.example`](https://github.com/alexandre-darmon/evalblink/blob/main/.env.example).

| Variable | When you need it |
|---|---|
| `OPENROUTER_API_KEY` | Any OpenRouter model, judge or advisor. Not for `validate`, `--dry-run`, or a run whose models are all local or on a gateway |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `MISTRAL_API_KEY` | The vendor's own API: `openai:`, `anthropic:`, `google:` or `mistral:` models |
| The variables your `providers:` name | A gateway's key (`api_key_env: CUSTOM_API_KEY`) and every `${VAR}` in `base_url`, `headers` or `ca_bundle` |
| `HTTPS_PROXY`, `NO_PROXY` | Behind a corporate proxy: put an internal gateway's host in `NO_PROXY` |
| `SSL_CERT_FILE` | A CA bundle for every request (or `ca_bundle` for one provider) |

`run` and `advanced-reco` write `results/` and `.evalblink_cache/` in the folder you run them from. Keep both out of git (`results/*` and `.evalblink_cache/` in `.gitignore`), and commit a results JSON by hand when you want it as a `compare` baseline.

### Test cases from a file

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
{"id": "chat_042", "conversation": "Customer: I can't log in.\nAgent: Did you reset it?", "expected_output": "account"}
```

`id`, `evaluation`, `expected_output`, `criteria`, `reference`, `scorer` and `tags` (`;`-separated in a CSV) are test-case fields; every other column is a template variable (`{{ ticket }}`, `{{ conversation }}`). JSONL is the easier format for multi-line text such as conversations. Excel's "CSV UTF-8" and `;`-separated exports work. Details: [Test cases from a CSV or JSONL file](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#test-cases-from-a-csv-or-jsonl-file).

---


## Evaluation modes

Each test case picks its scorer with `evaluation:`, and one benchmark can mix them.

| Mode | Passes when | Cost |
|---|---|---|
| `exact_match` | the reply is the expected label (case and surrounding spaces ignored) | free |
| `contains` / `not_contains` | every / none of the expected texts appears in the reply | free |
| `regex` | a Python regular expression matches the reply | free |
| `json_match` | the reply's JSON has the expected values (extra keys ignored; partial credit shown) | free |
| `json_schema` | the reply's JSON satisfies a JSON Schema | free |
| `python` | your own function says so — `scorer: "scorers.py:my_check"` | free |
| `llm_judge` | a judge model scores the reply ≥ `judge_threshold` against your `criteria` (1–5, chain of thought first, with verbosity and style guardrails and a self-preference warning) | one judge call |
| `weighted_match` | a JSON list of `{use_case, percent, order}` scores above `evaluation.quality_threshold` | free |

```yaml
  - id: "double_charge"
    evaluation: "json_match"
    expected_output: {label: "billing", priority: 1, needs_human: true}
  - id: "short_summary"
    evaluation: "python"
    scorer: "scorers.py:short_summary"   # def short_summary(response, case) -> bool | {"passed", "score", "reason"}
```

Every mode, its options and its edge cases: [Evaluation modes](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#evaluation-modes). Working examples: [`benchmarks/`](https://github.com/alexandre-darmon/evalblink/tree/main/benchmarks).

---

## Vendor APIs without OpenRouter

Have a key from OpenAI, Anthropic, Google or Mistral? Call the vendor directly: prefix its model name with `openai:`, `anthropic:`, `google:` or `mistral:`.

```yaml
models:
  - "openai:gpt-5.4-mini"             # OPENAI_API_KEY
  - "anthropic:claude-haiku-5-5"      # ANTHROPIC_API_KEY
  - "google:gemini-3.5-flash-lite"    # GEMINI_API_KEY
  - "mistral:mistral-small-2603"      # MISTRAL_API_KEY
```

A colon calls the vendor, a slash (`openai/gpt-4o-mini`) goes through OpenRouter; both work in one run, and as the judge or the advisor. Costs use the list prices of OpenRouter's public catalog unless you set `pricing`. Example: [`examples/vendors.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/vendors.yaml). Details: [Vendor APIs](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#vendor-apis).

---

## Local models

Benchmark models on your own machine next to hosted ones: the data stays on it, local calls cost nothing, and a run of local models needs no OpenRouter key. Prefix the model with its server:

```yaml
models:
  - "ollama:llama3.2"         # Ollama on localhost:11434
  - "lmstudio:qwen/qwen3-8b"  # LM Studio on localhost:1234
  - "openai/gpt-4o-mini"      # OpenRouter, in the same table
```

`ollama:`, `lmstudio:`, `llamacpp:` and `vllm:` are built in at their default addresses; a `providers:` block moves one or adds any OpenAI-compatible server (`base_url`, optional `api_key_env`), a company LLM gateway included: its own key header, extra headers, CA bundle, and `${VAR}` settings read from the environment. Before the first call, `run` checks that each server answers and has its models, and says how to fix it (`Start it: ollama serve`, `Get it: ollama pull llama3.2`). Each built-in server gets one request at a time by default, so its queue never counts as latency.

```bash
ollama pull llama3.2
evalblink run benchmarks/local_models.yaml
```

Details: [Local and self-hosted models](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#local-and-self-hosted-models). A company gateway: see the next section.

---

## Company LLM gateways

A company gateway that speaks the OpenAI chat completions API (an internal "LLM as a service", LiteLLM, a proxy in front of Azure OpenAI or vLLM) is a provider you declare under `providers:`. When every model and the judge use its prefix, nothing goes to openrouter.ai and no OpenRouter key is needed.

**1. Put the address and the key in the environment.** The YAML holds no secret, so one file serves a test and a production gateway:

```bash
# .env in the current folder or a parent (or export them)
CUSTOM_URL=https://llm-gateway.example.com/v1   # the API root, before /chat/completions
CUSTOM_API_KEY=your_gateway_key
```

**2. Declare the gateway and use its models:**

```yaml
# gateway_benchmark.yaml
name: "Ticket triage on the company gateway"

providers:
  custom:                              # any name; models below are "custom:<name on the gateway>"
    base_url: "${CUSTOM_URL}"          # ${VAR} reads the environment (also in headers and ca_bundle)
    api_key_env: CUSTOM_API_KEY        # the variable's NAME, never the key itself
    # api_key_header: X-API-Key        # if the key doesn't go in "Authorization: Bearer <key>"
    # api_key_prefix: ""               # "" sends the bare key (the default outside Authorization)
    headers:                           # sent with every request
      X-Team: "evals"
    # ca_bundle: certs/company-ca.pem  # your company's CA (PEM), relative to this file; or `system`
    # check_models: true               # ask GET /models for the model names before the run (default: no request)
    timeout: 300                       # seconds per attempt (default 600)
    concurrency: 4                     # requests at a time to this gateway (default: the run's)
    # request_interval: 3              # seconds between two requests to it (default: the run's, 0)
    pricing:                           # USD per million tokens, for --dry-run and the run's costs
      "*": {input: 1.00, output: 4.00}   # every model of this gateway (or one entry per model name)

models:                                # names as the gateway knows them
  - "custom:mistral-large"
  - "custom:llama-3.3-70b"

inference:
  temperature: 0
  max_tokens: 1024                     # headroom for reasoning models

evaluation:
  judge_model: "custom:gpt-4.1"        # the judge runs on the gateway too; pick one you don't benchmark

quality_threshold: 80                  # `run` exits 1 below an 80 % pass rate (cases that hit an error count as failures)

prompts:
  - id: "v1"
    template: |
      Label this support ticket: billing, bug, account or other. Answer with the label only.

      Ticket: {{ ticket }}

test_cases:
  - id: "double_charge"
    variables: {ticket: "I was charged twice this month."}
    evaluation: exact_match
    expected_output: "billing"
  - id: "export_crash"
    variables: {ticket: "The export button crashes the app."}
    evaluation: exact_match
    expected_output: "bug"
  - id: "freeze_and_silence"
    variables: {ticket: "The app freezes on export and nobody answered my last two emails."}
    evaluation: llm_judge
    criteria: "The reply is the label bug: the freeze is what needs fixing, not the slow support. Any other label, or more than the label, fails."
```

**3. Check, then run:**

```bash
evalblink validate gateway_benchmark.yaml   # offline: settings, base_url shape, templates
evalblink run gateway_benchmark.yaml
```

Before the first call, `run` checks that every variable is set. It doesn't ask the gateway for its models, so a problem with the gateway shows on each case as an API error with the cause and the fix: try a new gateway with `run --limit 1` first. The usual ones:

- **An untrusted certificate** (`CERTIFICATE_VERIFY_FAILED`): set `ca_bundle` to your company's CA, or `system` for the operating system's certificates (`pip install "evalblink[truststore]"`).
- **A host name that doesn't resolve:** you may need the VPN.
- **A proxy in the way:** add the gateway's host to `NO_PROXY`.
- **Refused credentials (401 / 403):** check the key's variable, `api_key_header` and `api_key_prefix`.
- **A model name the gateway doesn't serve:** the message is the gateway's own.

With `check_models: true`, `run` first asks the gateway for its models (`GET {base_url}/models`) and stops before any call on these problems; for an unknown model name, it lists the names the gateway has.

The prompt advisor can run there too (`advanced_reco: {model: "custom:gpt-4.1"}`), so a run, its judge and its [recommendations](https://github.com/alexandre-darmon/evalblink#prompt-recommendations) never leave the gateway. Calls through the gateway are retried, cached and timed like OpenRouter ones. Their cost comes from the provider's `pricing` (USD per million input and output tokens, per model name or `"*"` for all; it wins over a cost the gateway reports): `--dry-run`, `max_cost_usd` and the results' costs use it. Without `pricing` they cost $0 unless the gateway reports `usage.cost` in its replies, and `--dry-run` counts them at $0. Gateway models and OpenRouter or local ones can share one table. Request parameters (`response_format`, `seed`, `top_p`, `extra_body`) go under `inference:`.

Details: [Company LLM gateways](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#company-llm-gateways) (proxies, TLS, `${VAR}` rules, URL masking). The same with every setting commented: [`examples/company_gateway.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/company_gateway.yaml). Another example: [`benchmarks/custom_labeling.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/benchmarks/custom_labeling.yaml), with test cases from a CSV.

---

## Numbers you can trust

- **Intervals.** Each score's 95 % interval comes from the number of test cases: 48/50 reads `96.0% (87–99)`. The recommendation and `compare` flag differences that are **within noise**.
- **Repeats.** `repeats: 3` runs every case three times. Models aren't deterministic, even at `temperature: 0`: the score covers every repeat, and cases whose repeats disagree are reported as **flaky**.
- **Latency.** Every call's latency is measured (retries and backoff excluded): p50 per combo in the table, p50 and p95 in the report, the **Fastest** combo in the recommendation, and the change in `compare`.
- **Pipeline errors are not failures.** A timeout, an unusable judge reply or a crashing scorer is counted apart and excluded from the score; the CI gate counts it as a failure, so a broken run can't pass.

How each number is computed: [Statistics](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#statistics-intervals-noise-and-repeats) and [Latency](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#latency).

---

## Cost estimation

```bash
evalblink run my_benchmark.yaml --dry-run    # the Quickstart config above
```

![Output of evalblink run --dry-run: estimated tokens and cost per model and prompt, $0.037360 in total, within the $10 budget.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/dry-run.svg)

<details>
<summary>Full output as text</summary>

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

</details>

The estimate is a ceiling (every reply assumed to use `max_tokens`), from OpenRouter's public price list, with no key and no completion call; a gateway or local model is priced from its provider's [`pricing`](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#token-prices-for-a-gateway) (unknown if that `pricing` has no price for it), else $0. With `max_cost_usd` set, it exits 1 over budget; a misspelled model ID exits 1 with a `did you mean`. Every response is cached, so rerunning after a prompt change only pays for the new calls.

---

## Comparing runs

```bash
evalblink compare                       # the latest run vs the previous one with the same filters
evalblink compare <run_a> <run_b> --detailed   # which test cases (and labels) changed
```

![Output of evalblink compare: quality, cost and p50 latency changes per model and prompt between two runs; both quality gains are flagged within noise.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/compare.svg)

<details>
<summary>Full output as text</summary>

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

</details>

---

## Prompt recommendations

`evalblink advanced-reco` sends a finished run's failed cases to a model of your choice, the **advisor**, and asks how to improve the prompts. You get, per prompt, the failure patterns, concrete edits and a revised template. Nothing is applied for you: you decide, rerun and `compare`.

**1. Add an `advanced_reco:` block to the benchmark:**

```yaml
advanced_reco:
  model: "openai/gpt-oss-20b"   # the advisor: an OpenRouter ID or provider:model (required)
  auto: false                   # default false; true: `run` asks the advisor after each run with a failure
  instructions: |               # optional: who uses the prompt, what must not change
    The labels feed an automatic router: keep one lowercase label, nothing else.
    Tickets come in English and French.
  max_failures: 30              # default 30: failed cases sent at most, in turn from each model × prompt
  max_tokens: 8192              # default 8192: the advisor's answer budget; raise it if the answer is cut
  prompts: [v1]                 # default: every prompt of the run
  # variants: 3                 # optional, 1-5: write prompt variants as a new benchmark (below)
```

**2. Pick where the advisor runs.** It reads your test cases' inputs, so put it where your data may go:

| Advisor | `model:` | Data goes to | Needs |
|---|---|---|---|
| Hosted | `openai/gpt-oss-20b`, `anthropic/claude-sonnet-4.6` … | OpenRouter and the model's vendor | `OPENROUTER_API_KEY` |
| Company gateway | `custom:gpt-4.1` (a provider of `providers:`) | your gateway only | the gateway's variables |
| Local | `ollama:qwen3:8b` | nowhere: your machine | `ollama pull qwen3:8b` |

A stronger model gives better advice; it can differ from the models you benchmark. `-m` picks another advisor for one call: `evalblink advanced-reco bench.yaml -m ollama:qwen3:8b`.

**3. Run, ask, apply, compare:**

```bash
evalblink run bench.yaml                     # 1. a run with some failed cases
evalblink advanced-reco bench.yaml           # 2. the advice on its latest run (or --run <run id>)
# 3. read results/<run>.reco-<advisor>.md; add the revised template you agree with as prompt v2
evalblink run bench.yaml                     # 4. v1 and v2 side by side (v1 comes from the cache, free)
evalblink compare                            # 5. is the gain beyond noise?
```

With `auto: true`, step 2 happens at the end of every `run` that has a failed case: `run` checks the advisor before it starts, prints the path of the recommendations and their cost after the results, and `--dry-run` adds the advisor's worst-case cost to the estimate. A failed advisor call is only a warning: it never changes `run`'s exit code. Each run then pays for one more call, so keep `auto: false` in CI.

**Prompt variants, ready to run.** `--variants N` (1 to 5) asks the advisor for N rewrites of one prompt instead of advice, and writes a new benchmark next to the config: the same file, comments and test cases untouched, with the variants added as new prompts.

```bash
evalblink advanced-reco bench.yaml --variants 3      # → bench.variants.yaml (+ results/<run>.variants-<advisor>.md)
evalblink run bench.variants.yaml                    # the original prompt comes from the cache; each variant is scored
evalblink compare                                    # the original prompt didn't move (a filtered run: name both)
```

The new run's results table is where the variants are compared with their base: each score with its 95 % interval, `within noise` when a difference isn't real, and the **Best value** line. `evalblink compare` lists the variants only as new combos (`only in B`): it checks that the prompts both runs share didn't move.

The strategies come in this order: `fix` (minimal general edits for the failure patterns), `concise` (about half the length or less, for production cost; with 2 variants or more it is always one of them), `restructured` (role, rules, output format, definitions), then `alternative` approaches. The base prompt is the run's best among the config's prompts (`--prompt ID` picks another of them); with no failed case, `fix` tightens it instead. No test case is added or changed. The advisor is told never to copy a test case into a prompt, and each variant is checked: one that drops a variable of the base or uses one no test case provides is dropped, and text it shares with a test case (6 words in a row, a code like `STAFF50`, a number like `9.90` or `1,200`) is flagged as a possible leak. The variants were written from these same test cases' results, so a gain on them may not carry over: confirm it on new inputs before shipping, and remember that a difference "within noise" is not a gain. `advanced_reco.variants: 3` does the same without the flag (`--variants 0` then gives the advice), and after every run with `auto: true` (not of a generated file: running it never writes more variants).

<details>
<summary>What the advisor gets, and an example of what you get</summary>

**Sent:** each prompt's template and system message, its pass rate per model, the global `variables`, your `instructions`, and for each failed case (up to `max_failures`, each value cut at 2,000 characters): its variables, the expected output (or the judge's criteria and reference, or the Python scorer), the reply, and the judge's reasoning. Pipeline errors (API, judge, scorer errors) are counted, never sent: they aren't prompt failures. The advisor is told to fix general causes, cite case ids only as evidence, never copy a test case into a prompt (that would overfit), and say when a failure looks like a model limit or a doubtful expected output.

**Saved** as `results/<run>.reco-<advisor>.md`. An illustrative example, abridged (the advice is in the advisor's own words):

````markdown
# Prompt recommendations — Ticket triage (prompt recommendations)

- **Run ID:** 2026-12-09_075541_ticket-triage-prompt-recommendations
- **Advisor model:** openai/gpt-oss-20b
- **Prompts:** v1
- **Failed cases sent:** 5
- **Advisor call:** 1980 prompt + 1450 completion tokens, $0.000412

## Pass rates

| Model | Prompt | Score | Pass/Scored | Errors |
| --- | --- | --- | --- | --- |
| liquid/lfm-3-1.7b:free | v1 | 62.5% | 5/8 | 0 |
| openai/gpt-oss-20b | v1 | 75.0% | 6/8 | 0 |

## Recommendations

## Prompt v1

### Failure patterns
- Tickets that mix a crash and a charge get `bug` when the customer asks for money back (refund_after_crash).
- Some replies add a full stop or a sentence after the label (locked_out), which exact_match rejects.

### Concrete edits
1. Say which need wins in a mixed ticket: what the customer asks for in the end.
2. State the output format as a rule: one lowercase label, no punctuation.

### Revised template
```
Labels: {{ labels }}.
When a ticket mixes topics, pick what the customer asks for in the end.
Answer with one lowercase label, no punctuation, nothing else.

Ticket: {{ ticket }}
```

## Other observations
- Only two cases cover mixed tickets: add more before trusting a gain on them.
````

</details>

A ready-to-run example: [`examples/advanced_reco.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/advanced_reco.yaml). Which run is analysed, timeouts and exit codes: [Prompt recommendations](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#prompt-recommendations).

---

## Recipes

Settings for common situations. Each goes in the benchmark YAML unless said otherwise.

| You want to | Set |
|---|---|
| Use a reasoning model (`gpt-oss`, `qwen3`, `gemma4`, `nemotron`…) | `inference.max_tokens: 2048` or more: the thinking comes out of the same budget, and a reply that runs out comes back empty |
| Stay within free-tier rate limits | `concurrency: 1` and `request_interval: 5`; free models also fail more: add `openai/gpt-oss-20b` as a paid reference |
| Reproduce a run exactly | `temperature: 0` (the default) and keep `.evalblink_cache/`: a rerun of unchanged prompts is read from the cache, free |
| Measure fresh (latency, a model update) | `evalblink run bench.yaml --no-cache` |
| Know if a model is stable | `repeats: 3`: the report lists the cases whose answers flip |
| Get JSON back and check it | `inference.response_format: json_object` and `evaluation: json_match` (values) or `json_schema` (shape) |
| Accept a label inside a sentence | `evaluation: contains` instead of `exact_match` (but `exact_match` tells you the model can't keep the format) |
| Grade open-ended answers | `evaluation: llm_judge`, `criteria:` per case, a `judge_model` from another vendor than the candidates |
| Gate CI on the model you ship, not the best one | `gate: {model: "openai/gpt-4o-mini", prompt: "v2"}` with `quality_threshold` |
| Cap spending | `max_cost_usd: 2.00`, and `evalblink run bench.yaml --dry-run` before each run |
| Iterate on a slice | `evalblink run bench.yaml -m <model> -p v2 -t edge_case -n 10` |
| Keep confidential data in-house | every model, the judge and the advisor on a gateway (`custom:…`) or local (`ollama:…`): nothing goes to openrouter.ai |
| Run a long benchmark on a laptop | Nothing: `run` keeps the machine from idle-sleeping until it ends (`--no-keep-awake` or `keep_awake: false` to allow it). Closing the lid still sleeps it, so keep it open and plugged in |
| Separate two prompts that score alike | more test cases: the 95 % interval narrows with their number, not with repeats |

---

## CI/CD

Use the GitHub Action: it runs the benchmark, puts the report in the job summary, and fails the job when the best combo is below `quality_threshold`, when nothing could be scored, when a combo drops against a kept baseline, or when the run can't be compared with it (other `args` filters, a renamed benchmark, no shared combo with a score).

```yaml
# .github/workflows/llm-eval.yml
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: alexandre-darmon/evalblink@v0.2.3
        with:
          config: benchmarks/my-benchmark.yaml
          openrouter-api-key: ${{ secrets.OPENROUTER_API_KEY }}
          baseline: benchmarks/baseline.json   # optional: a run record kept from a good run
          max-drop: 2                          # pass-rate points the baseline tolerates
```

Or call the CLI in any CI: `evalblink run` exits 1 on the gate, and `evalblink compare <baseline> --fail-on-regression 2` on a regression. Inputs, outputs and exit codes: [CI/CD integration](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#cicd-integration).

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `zsh: command not found: pip` (macOS) | Use `pipx install evalblink` (`brew install pipx && pipx ensurepath` first) or `python3 -m pip install evalblink` |
| `evalblink --version` shows an old version | Upgrade the install you use (`pipx upgrade evalblink`, or `python3 -m pip install -U evalblink`); `which -a evalblink` shows whether two installs compete |
| `OPENROUTER_API_KEY is not set` | Export it or put it in `.env` in the folder you run from. Not needed when every model, the judge and the advisor are local or on a gateway |
| `Several configs in benchmarks/ — pass the one to use` | Name the file: `evalblink run benchmarks/my.yaml` |
| `unknown key 'qualty_threshold' — did you mean 'quality_threshold'?` | A typo in the YAML: `validate` names the key and its place |
| A template warning about single braces `{ticket}` | Templates are Jinja2: write `{{ ticket }}` |
| `⚠ API error: … returned null content. Increase max_tokens. (finish_reason: length)` | A reasoning model spent its budget thinking: raise `inference.max_tokens` (2048+) |
| `Rate-limited: free models allow few calls per minute` | Lower `concurrency`, add `request_interval`, retry later, or use a paid model |
| `✗ Unknown model '…': not in the OpenRouter catalog` | A misspelled or retired ID: the message suggests the closest one; `evalblink models` lists them |
| Every `exact_match` case fails although the answers look right | The model adds punctuation or a sentence (`Billing.`): tighten the prompt ("the label only, no punctuation") or use `contains` |
| `⚠ judge error: …` | The judge's reply was cut or unreadable: raise `evaluation.judge_max_tokens` (verbose reasoning judges need 2k–6k) |
| `CERTIFICATE_VERIFY_FAILED` on a gateway | Set the provider's `ca_bundle` to your company's CA, or `system` (`pip install "evalblink[truststore]"`) |
| The gateway's host doesn't resolve, or the proxy refuses it | Connect the VPN; put the gateway's host in `NO_PROXY` |
| `… refused the credentials (HTTP 401)` | Check the key's variable, `api_key_header` and `api_key_prefix` |
| A local model seems to ignore the end of a long input | The server's context window is too small and it truncates silently: raise it in the server (Ollama: `OLLAMA_CONTEXT_LENGTH=8192 ollama serve`) |
| A local run is slow | A built-in local server gets one request at a time, so latency isn't inflated by its queue; if it serves requests in parallel, raise `providers.<name>.concurrency` |
| The machine slept in the middle of a long run | `run` prevents idle sleep (macOS `caffeinate`, Windows, Linux with `systemd-inhibit`), not the sleep of a closed lid or a low battery: keep the lid open and the laptop plugged in |
| `advanced-reco` answer cut off | Raise `advanced_reco.max_tokens`, or send fewer cases (`max_failures`, `prompts`) |
| `Nothing to improve: every scored case passed.` | `advanced-reco` has no failed case to analyse: add harder test cases |

Every check `validate` runs, every error and every exit code: [reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md).

---

## CLI Reference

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

`evalblink --version` prints the installed version, and `evalblink <command> -h` lists a command's options. Every option, every validation rule and every output file is in the [reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md).

---

## Roadmap

**V1 — CLI (current):** everything in [Features at a glance](https://github.com/alexandre-darmon/evalblink#features-at-a-glance).

**V1.1**
- **Evaluate your own application** — an HTTP endpoint or a command as the "model", to test a RAG pipeline or an agent end to end, not just a prompt
- `evalblink calibrate` — check judge scores against human labels (Pearson, Cohen's kappa)
- Pairwise judge mode with order-swap tie detection
- **Subgroup diagnosis in `advanced-reco`** — evalblink first works out where the failures concentrate (per-tag failure rates, cases every model fails, replies cut off at `max_tokens`), then the advisor proposes changes aimed at each group, each with the `run -t` command that tests it; you decide what to apply

**V2**
- Web dashboard
- Multi-turn conversation test cases

---

## License

MIT
