# Recipes

Settings for common situations, then the three things you do around a run: estimate its cost, compare it with another run, and check it in CI.

- [Common settings](#common-settings)
- [Cost estimation](#cost-estimation)
- [Comparing runs](#comparing-runs)
- [CI/CD](#cicd)

## Common settings

Each setting goes in the benchmark YAML unless said otherwise.

| You want to | Set |
|---|---|
| Use a reasoning model (`gpt-oss`, `qwen3`, `gemma4`, `nemotron`…) | `inference.max_tokens: 2048` or more: the thinking comes out of the same budget, and a reply that runs out comes back empty |
| Stay within free-tier rate limits | `concurrency: 1` and `request_interval: 5`; free models also fail more: add `openai/gpt-oss-20b` as a paid reference |
| Reproduce a run exactly | `temperature: 0` (the default) and keep `.evalblink_cache/`: a rerun of unchanged prompts is read from the cache, free |
| Measure fresh (latency, a model update) | `evalblink run bench.yaml --no-cache` |
| Know if a model is stable | `repeats: 3`: the report lists the cases whose answers flip |
| Get JSON back and check it | `inference.response_format: json_object` and `evaluation: json_match` (values) or `json_schema` (shape) |
| Accept a label inside a sentence | `evaluation: contains` instead of `exact_match` (but `exact_match` tells you the model can't keep the format) |
| Grade open-ended answers | `evaluation: llm_judge`, `criteria:` per case, a `judge: {model: …}` from another vendor than the candidates |
| Use one scorer for every case | `evaluation: exact_match` at the top level; a case can still set its own. If the file has an `evaluation:` block with `judge_model`, [move it to `judge:`](reference.md#default-scorer) first |
| Gate CI on the model you ship, not the best one | `gate: {model: "openai/gpt-4o-mini", prompt: "v2"}` with `quality_threshold` |
| Cap spending | `max_cost_usd: 2.00`, and `evalblink run bench.yaml --dry-run` before each run |
| Iterate on a slice | `evalblink run bench.yaml -m <model> -p v2 -t edge_case -n 10` |
| Keep confidential data in-house | every model, the judge and the advisor on a gateway (`custom:…`) or local (`ollama:…`): nothing goes to openrouter.ai |
| Run a long benchmark on a laptop | Nothing: `run` keeps the machine from idle-sleeping until it ends (`--no-keep-awake` or `keep_awake: false` to allow it). Closing the lid still sleeps it, so keep it open and plugged in |
| Separate two prompts that score alike | more test cases: the 95 % interval narrows with their number, not with repeats |

Every key: [configuration](configuration.md). How to build a test set and iterate on a prompt: the [methodology guides](guides/README.md).

## Cost estimation

`--dry-run` estimates what a run will cost before you make it. This benchmark compares 3 models and 2 prompts on four tickets, one of them graded by a judge. The figures below are a sample: catalog prices change.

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

judge:
  model: "google/gemini-2.5-flash-lite"  # vendor shared by no candidate (avoids self-preference)
  threshold: 0.70            # per-case pass threshold for llm_judge (default: 0.70)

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

```bash
evalblink run my_benchmark.yaml --dry-run    # the config above
```

![Output of evalblink run --dry-run: estimated tokens and cost per model and prompt, $0.037360 in total, within the $10 budget.](assets/dry-run.svg)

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

The estimate is a ceiling (every reply assumed to use `max_tokens`), from OpenRouter's public price list, with no key and no completion call; a gateway or local model is priced from its provider's [`pricing`](reference.md#token-prices-for-a-gateway) (unknown if that `pricing` has no price for it), else $0. With `max_cost_usd` set, it exits 1 over budget; a misspelled model ID exits 1 with a `did you mean`. Every response is cached, so rerunning after a prompt change only pays for the new calls.

## Comparing runs

`compare` reads two run records and shows what changed per model × prompt: quality, cost and p50 latency. It makes no API call. The sample below is illustrative.

```bash
evalblink compare                       # the latest run vs the previous one with the same filters
evalblink compare <run_a> <run_b> --detailed   # which test cases (and labels) changed
```

![Output of evalblink compare: quality, cost and p50 latency changes per model and prompt between two runs; both quality gains are flagged within noise, with their p-values.](assets/compare.svg)

<details>
<summary>Full output as text</summary>

```
                        DELTA: 2026-06-08_101500_customer-support-classification →
                             2026-06-10_143205_customer-support-classification
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Model                       ┃ Prompt ┃ Quality Δ ┃    Cost Δ ┃ p50 latency Δ ┃ Notes                    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ anthropic/claude-sonnet-4.6 │ v1     │   +4.0% ↑ │ +0.0002 ↑ │     -0.08 s ↓ │ within noise (p = 0.500) │
│ openai/gpt-4o-mini          │ v1     │   +6.0% ↑ │    stable │        stable │ within noise (p = 0.250) │
│ anthropic/claude-sonnet-4.6 │ v2     │    stable │    stable │     -0.12 s ↓ │                          │
└─────────────────────────────┴────────┴───────────┴───────────┴───────────────┴──────────────────────────┘

Verdict: Run B improves quality on 2/3 shared combo(s). None of these gains is beyond noise (95%).
```

</details>

A change is flagged `within noise` when the test, paired on the shared test cases, can't tell it from chance at 95 %. `--detailed` lists the test cases whose result changed (newly failed, newly passed, new errors), and, for a labeling task, the labels whose F1, precision or recall changed. Which runs `compare` picks, and the regression check: [Results and history](reference.md#results-and-history) and [Exit codes](reference.md#exit-codes).

## CI/CD

Use the GitHub Action: it runs the benchmark, puts the report in the job summary, and fails the job when the best combo is below `quality_threshold`, when nothing could be scored, when a combo drops against a kept baseline, or when the run can't be compared with it (other `args` filters, a renamed benchmark, no shared combo with a score).

```yaml
# .github/workflows/llm-eval.yml
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: alexandre-darmon/evalblink@v0.3.0   # installs evalblink 0.3.0, the same release
        with:
          config: benchmarks/my-benchmark.yaml
          openrouter-api-key: ${{ secrets.OPENROUTER_API_KEY }}
          baseline: benchmarks/baseline.json   # optional: a run record kept from a good run
          max-drop: 2                          # pass-rate points the baseline tolerates
```

Or call the CLI in any CI: `evalblink run` exits 1 on the gate, and `evalblink compare <baseline> --fail-on-regression 2` on a regression. Inputs, outputs and exit codes: [CI/CD integration](reference.md#cicd-integration).

Keep the baseline up to date: after a run you're happy with, copy its record into the repo (`cp results/<run>.json benchmarks/baseline.json`) and commit it. The reference explains the [GitHub Action](reference.md#github-action)'s inputs and when the regression check fails.
