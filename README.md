![evalblink: benchmark LLM prompts × models. Quality, cost and latency in one command.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/banner.svg)

Vendor-neutral Python CLI to benchmark LLM prompts and models on your own data: quality, cost and latency, with the confidence interval that tells you whether a difference is real.

```bash
pipx install evalblink        # or: uv tool install evalblink
evalblink init                # 3 questions (Enter = defaults) → a starter benchmark that runs as-is
evalblink run benchmarks/my-benchmark.yaml
```

Rather keep your test cases in a spreadsheet? `evalblink init --csv` writes them as `benchmarks/my-benchmark.csv`, next to the YAML.

Ready-made configs, one per setup, in [`examples/`](https://github.com/alexandre-darmon/evalblink/tree/main/examples): [OpenRouter](https://github.com/alexandre-darmon/evalblink/blob/main/examples/openrouter.yaml), [local models](https://github.com/alexandre-darmon/evalblink/blob/main/examples/local.yaml), a [company gateway](https://github.com/alexandre-darmon/evalblink/blob/main/examples/company_gateway.yaml), and [local and hosted in one table](https://github.com/alexandre-darmon/evalblink/blob/main/examples/mixed.yaml).

---

## Why evalblink

- **Python-native.** `pip install` and a YAML file. No Node.js, no SDK to wrap your code in.
- **Vendor-neutral.** Every major model through [OpenRouter](https://openrouter.ai), with one API key. Not owned by any vendor you're evaluating.
- **Your data, not public benchmarks.** Public benchmarks leak into training data; your prompts, inputs and labels don't.
- **Quality, cost and latency together.** Cost per model × prompt (judge calls included), p50 / p95 latency, and a dry run that estimates the bill before you spend a cent.
- **Honest numbers.** Every score comes with a 95 % interval, and the recommendation says which combos are within noise of the best — so 2 points on 50 cases isn't read as a winner.
- **CI-ready.** Exit codes, a quality gate, a regression check against a baseline, and a ready-made GitHub Action.

---

## Features at a glance

| | evalblink |
|---|---|
| Install | `pip` / `pipx` / `uv tool`, Python 3.10+ |
| Models | Every OpenRouter model with one key, local ones (Ollama, LM Studio, llama.cpp, vLLM) and any OpenAI-compatible server or company gateway, side by side in one table |
| Scoring | `exact_match`, `contains` / `not_contains` / `regex`, `json_match`, `json_schema`, `weighted_match`, Python scorers and an LLM judge, mixed in one benchmark |
| LLM judge | Reference-guided, bias guardrails, self-preference warning |
| Statistics | A 95 % interval on every score, the combos within noise of the best, `repeats` with a flaky-case report |
| Cost | Per call, judge calls included; a dry-run estimate and a budget |
| Latency | p50 / p95 per combo, and its change in `compare` |
| Per-category breakdown | Tags, with automatic warnings |
| Run comparison | `compare`, per-case transitions with `--detailed`, a CI regression gate |
| Prompt advice | `advanced-reco`: a model of your choice reads the failed cases and proposes general prompt edits and a revised template |
| CI | Exit codes, a quality gate, a GitHub Action |
| Reports | Terminal, JSON, Markdown |
| Cache | Every reply cached locally: a rerun is reproducible and makes no new paid call |

---

## What it does

Define a benchmark in YAML. Run one command. Get a results matrix, a Markdown report, a JSON record, and a local cache so prompt iteration costs almost nothing.

![Results of evalblink run: a progress line per case, a table of six model and prompt combinations with score and 95% interval, pass count, errors, tokens, cost and p50 latency, quality by tag, a recommendation with the combos within noise and the fastest one, and a PASS verdict.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/run-output.svg)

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
- The last line is the CI gate. Progress goes to stderr and results to stdout, so `evalblink run bench.yaml > results.txt` keeps only the results.

---

## Quickstart

**1. Install and set your key**

```bash
pipx install evalblink        # or: uv tool install evalblink / pip install evalblink
export OPENROUTER_API_KEY=your_key_here    # or put it in a .env file
```

`validate` and `run --dry-run` need no key. Developing evalblink itself? `pip install -e ".[dev]"` from the repo root.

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
    # check_models: false              # if the gateway's /models list is incomplete
    timeout: 300                       # seconds per attempt (default 600)
    concurrency: 4                     # requests at a time to this gateway (default: the run's)
    # request_interval: 3              # seconds between two requests to it (default: the run's, 0)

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

Before the first call, `run` checks that every variable is set and asks the gateway for its models (`GET {base_url}/models`). When something is wrong, it stops with the cause and the fix:

- **An untrusted certificate** (`CERTIFICATE_VERIFY_FAILED`): set `ca_bundle` to your company's CA, or `system` for the operating system's certificates (`pip install "evalblink[truststore]"`).
- **A host name that doesn't resolve:** you may need the VPN.
- **A proxy in the way:** add the gateway's host to `NO_PROXY`.
- **Refused credentials (401 / 403):** check the key's variable, `api_key_header` and `api_key_prefix`.
- **A model name the gateway doesn't serve:** the message lists the names it has.

With `check_models: false`, refused credentials are only a warning and model names aren't checked.

Calls through the gateway are retried, cached and timed like OpenRouter ones. They cost $0 unless the gateway reports `usage.cost` in its replies, and `--dry-run` counts them at $0. Gateway models and OpenRouter or local ones can share one table. Request parameters (`response_format`, `seed`, `top_p`, `extra_body`) go under `inference:`.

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

The estimate is a ceiling (every reply assumed to use `max_tokens`), from OpenRouter's public price list, with no key and no completion call. With `max_cost_usd` set, it exits 1 over budget; a misspelled model ID exits 1 with a `did you mean`. Every response is cached, so rerunning after a prompt change only pays for the new calls.

---

## Comparing runs

```bash
evalblink compare                       # the latest run vs the previous one with the same filters
evalblink compare <run_a> <run_b> --detailed   # which test cases changed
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

Add an `advanced_reco:` block to the benchmark and ask a model how to improve the prompts from the run's failed cases:

```yaml
advanced_reco:
  model: openai/gpt-oss-20b     # the advisor: OpenRouter or provider:model
  auto: false                   # true: ask it after every run
  instructions: |               # optional context
    Users are French-speaking support agents; keep the bare-label output.
```

```bash
evalblink advanced-reco                 # the latest run of the benchmark
```

It sends each prompt's template, its pass rates and the failed cases (inputs, expected output or criteria, reply, judge reasoning), never the pipeline errors, and gets back, per prompt, the failure patterns, concrete edits and a revised template, saved as `results/<run>.reco-<model>.md` with the call's cost. The advice is kept general on purpose: the test cases are a sample, and a prompt tuned to them would overfit. You stay in the loop: paste the revised template, rerun, and `compare`. Details in the [reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#prompt-recommendations).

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
      - uses: alexandre-darmon/evalblink@v0.2.2
        with:
          config: benchmarks/my-benchmark.yaml
          openrouter-api-key: ${{ secrets.OPENROUTER_API_KEY }}
          baseline: benchmarks/baseline.json   # optional: a run record kept from a good run
          max-drop: 2                          # pass-rate points the baseline tolerates
```

Or call the CLI in any CI: `evalblink run` exits 1 on the gate, and `evalblink compare <baseline> --fail-on-regression 2` on a regression. Inputs, outputs and exit codes: [CI/CD integration](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#cicd-integration).

---

## CLI Reference

```bash
# Run a benchmark
evalblink run benchmarks/classification.yaml
evalblink run benchmarks/classification.yaml -v          # verbose: per-case detail
evalblink run benchmarks/classification.yaml --no-cache  # bypass the response cache (candidate and judge calls)
evalblink run benchmarks/classification.yaml --dry-run   # estimate cost, no completion calls, no API key needed
evalblink run my_benchmark.yaml -m openai/gpt-4o-mini -p v2   # one model, one prompt (repeatable)
evalblink run my_benchmark.yaml --tag edge_case --limit 5     # a slice of the test cases
evalblink run my_benchmark.yaml -t edge_case -t billing -n 5  # short flags; cases with any of the tags, then the first 5
python -m evalblink run …                                 # same CLI when `evalblink` isn't on PATH

# Validate a config file (errors and warnings, no API calls)
evalblink validate benchmarks/classification.yaml

# Compare two runs (quality, cost and latency deltas; offline)
evalblink compare                                        # the latest run vs the previous one with the same filters
evalblink compare results/<run_a>.json results/<run_b>.json
evalblink compare <run_a> <run_b> --detailed             # run IDs or unique prefixes; per-case transitions
evalblink compare baseline.json --fail-on-regression 2   # CI: the latest run vs a kept baseline; exit 1 on a drop > 2 points

# Regenerate a Markdown report from an existing JSON result
evalblink report                                         # the latest run
evalblink report results/<run>.json

# Prompt recommendations from a run's failed cases (the config's advanced_reco block)
evalblink advanced-reco                                  # the only YAML in benchmarks/, its latest run
evalblink advanced-reco benchmarks/my.yaml --run <run>   # a run ID (prefix) or a results path
evalblink advanced-reco benchmarks/my.yaml -m ollama:qwen3:8b --no-cache   # another advisor, a fresh call

# List past runs
evalblink history

# Browse available models from OpenRouter
evalblink models
evalblink models --provider anthropic
evalblink models --free
evalblink models --free --text     # text in, text-only out (drops audio/image generators)
evalblink models --min-context 100k
evalblink models --no-cache          # refetch instead of using the 24h catalog cache

# Write a commented starter benchmark (3 questions; --yes for none)
evalblink init
evalblink init my-eval.yaml --yes
evalblink init --csv                 # its test cases in a CSV next to it (my-benchmark.csv)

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
- Methodology guides: design a test set, write a testable prompt, read results, iterate

**V2**
- Web dashboard
- Multi-turn conversation test cases

---

## License

MIT
