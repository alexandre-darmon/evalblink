# PRD — evalblink
## Multi-LLM Evaluation & Benchmark Kit

**Author:** Alexandre Darmon  
**Version:** 7.0  
**Status:** Living document  
**Last updated:** November 2026

> **Reading this document:** sections tagged `[V1 — shipped]` describe the current implementation. Sections tagged `[V1.1]` and `[V2]` describe planned future work. Nothing in future sections is implemented today.

---

## 1. Problem Statement

Enterprise teams building LLM-powered products face the same recurring challenge: making evidence-based decisions on a stack that changes constantly.

Three problems compound each other.

**Model selection.** Which model performs best on this specific use case — not on academic benchmarks, but on the team's actual prompts and data?

**Prompt iteration.** Which version of a prompt delivers the best quality/cost tradeoff across a given model? How does changing one sentence in a system prompt affect results at scale?

**Progress tracking.** How do you prove that the LLM product improved between sprint 3 and sprint 7? Without structured history, every evaluation starts from scratch.

The current process is manual, slow, and non-reproducible: copy-pasting prompts across interfaces, comparing outputs visually, making decisions based on intuition rather than data.

Tools like PromptFoo pioneered structured LLM evaluation but were built for JavaScript developers, and promptfoo agreed to join OpenAI (announced March 2026). Enterprise data teams — working in Python, routing across vendors via OpenRouter, and operating in regulated industries — need a vendor-neutral, Python-native alternative with built-in cost estimation, live model metadata, and a versioned results workflow.

**evalblink** is that workflow.

> **On contamination:** public LLM benchmarks are increasingly unreliable — models are trained on web corpora that include the benchmarks themselves, inflating scores. evalblink is designed around the opposite principle: you bring your own data, your own prompts, your own labels. Evaluation runs on inputs the model has never seen in training, which is the only contamination-free evaluation that exists.

---

## 2. Target Users

**Primary:** AI Product Managers and Data Scientists in enterprise teams integrating LLMs — evaluating model selection, prompt iteration, or cost/quality tradeoffs.

**Secondary:** Developers building LLM-powered features who need evidence before committing to a model in production.

**Context:** Users are comfortable with a CLI and YAML files. They do not need to write Python code to use the tool.

---

## 3. Goals

### `[V1 — shipped]`

- Run a structured benchmark across N prompts × N models × N test cases in one command
- Evaluate responses via exact match, contains / not contains / regex, JSON match, JSON Schema, user-written Python scorers, LLM-as-judge, or weighted match
- Measure quality, cost and latency per combination — judge costs included; p50 / p95 latency of the candidate calls
- Report each score with a 95 % confidence interval, flag combos within noise of the best (and quality changes within noise in `compare`), and run each case several times with `repeats` to expose flaky cases
- Cache results locally to avoid redundant API calls during prompt iteration
- Run API calls concurrently using `ThreadPoolExecutor`
- Retry failed API calls with exponential backoff (manual retry loop, no external library)
- Estimate cost before a run with `--dry-run` (no completion calls and no API key; only the public model catalog is fetched)
- Validate configs statically with `evalblink validate` (no API calls)
- Generate a versioned Markdown report and JSON record per run
- Store results history locally and compare runs with `evalblink compare` (quality + cost deltas; per-case transitions with `--detailed`)
- Browse live OpenRouter model catalog with pricing and context length via `evalblink models`
- Write a working starter benchmark from a few questions (connection, models, checks, advisor) via `evalblink init`
- Run in GitHub Actions with the repository's own composite action (`action.yml`): gate, regression check, report in the job summary
- Benchmark local and self-hosted models next to OpenRouter ones: `provider:model` ids (`ollama:llama3.2`) for Ollama, LM Studio, llama.cpp, vLLM or any OpenAI-compatible server (`providers:` block), so test data never leaves the machine and no OpenRouter key is needed. Cost reads $0; latency is the local inference time, one request at a time per server by default; `run` checks each server and model before the first call
- Benchmark on a company LLM gateway (an internal "LLM as a service", LiteLLM, Azure OpenAI behind a proxy) as a provider: its own key header, extra headers, a company CA bundle, `${VAR}` settings read from the environment
- Pace requests to rate-limited servers with `request_interval` (seconds between two requests to a server, per provider or for the run)
- Teach the evaluation workflow in four methodology guides (`docs/guides/`): test-set design, testable prompts, reading results, iterating
- Recommend prompt improvements with `evalblink advanced-reco`: an advisor model of the user's choice (hosted, gateway or local) reads a run's failed cases and returns failure patterns, concrete edits and a revised template per prompt, kept general to avoid overfitting; the user applies, reruns and compares (`auto: true` asks after every run); `--variants N` instead writes N rewrites of one prompt (fix, concise, restructured, alternatives) into a copy of the benchmark with the same test cases, ready to run

### `[V1.1 — planned]`

- **Evaluate your own application** — an HTTP endpoint or a command as the "model", so a RAG pipeline or an agent is tested end to end, not only a prompt
- `evalblink calibrate` — validate judge scores against human-labelled cases (Pearson + Cohen's Kappa)
- Pairwise judge mode with double-pass order-swap tie detection
- **Subgroup diagnosis in `advanced-reco`** — evalblink first works out where the failures concentrate (per-tag failure rates, cases every model fails, replies cut off at `max_tokens`), then the advisor proposes changes aimed at each group, each with the `run -t` command that tests it; you decide what to apply (replaces the `evalblink suggest` vision: see §25)

### `[V2 — planned]`

- Streamlit dashboard
- Multi-turn conversation test cases

---

## 4. Out of Scope (V1)

- Web UI / dashboard (→ V2)
- Red teaming or adversarial testing
- Real-time guardrails or production monitoring
- Authentication or multi-user support
- Cloud storage or remote result sync
- Fine-tuned model support

---

## 5. `[V1 — shipped]` Benchmark Configuration

Every benchmark is defined in a single YAML file.

### Minimal example (exact match)

```yaml
name: "Customer Support Classification"
quality_threshold: 85         # CI/CD gate: exit 1 if best combo score < 85%

inference:
  temperature: 0
  max_tokens: 50

models:
  - "openai/gpt-4o-mini"
  - "anthropic/claude-sonnet-4.6"

variables:
  labels: "order_issue, billing, product_question, other"

prompts:
  - id: "v1"
    template: >
      Classify this conversation.
      Return only the label — no JSON, no explanation.
      Choose from: {{ labels }}.
      Conversation: {{ conversation }}

test_cases:
  - id: "conv_001"
    variables:
      conversation: "I cannot find my last order."
    expected_output: "order_issue"
    evaluation: "exact_match"
    tags: ["order", "easy"]
```

### Mixed-mode example (exact match + llm_judge)

```yaml
name: "Customer Support Classification"
quality_threshold: 85
max_cost_usd: 10.00

inference:
  temperature: 0
  max_tokens: 200

evaluation:
  judge_model: "google/gemini-2.5-flash-lite"
  judge_threshold: 0.70

models:
  - "openai/gpt-4o-mini"
  - "anthropic/claude-sonnet-4.6"

variables:
  labels: "order_issue, billing, product_question, other"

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
      conversation: "Bonjour, je ne trouve pas ma commande."
    expected_output: "order_issue"
    evaluation: "exact_match"
    tags: ["order", "non_english"]
```

### Configuration reference

The full reference, every key with its accepted values and every check `validate` runs, lives in [`docs/reference.md`](../reference.md#configuration-reference); [`docs/configuration.md`](../configuration.md#every-key-in-one-annotated-file) shows every key in one annotated file. The top-level keys:

| Key | Default | What it does |
|---|---|---|
| `name` | required | The benchmark's name, in reports and results file names; `compare` pairs runs of the same name |
| `models` | required | The models to compare: `vendor/model` on OpenRouter, `provider:model` for a local server or a company gateway |
| `providers` | built-in local servers | Where a `provider:` prefix points (`base_url`, key header and prefix, headers, CA bundle, timeout, concurrency, `request_interval`) |
| `prompts` | required | The prompt versions to compare: `id`, `template`, optional `system` |
| `variables` | none | Values every template can use; a test case's own `variables` override them |
| `test_cases` | required | The cases, inline or from a CSV / TSV / JSONL file |
| `inference` | `temperature: 0`, `max_tokens: 100` | Settings of every candidate call, plus request parameters (`top_p`, `seed`, `response_format`, `extra_body`) |
| `evaluation` | none | The default scorer's name, or a mapping with the `weighted_match` settings |
| `judge` | none | The judge: `model`, `threshold`, `max_tokens` (older form: `evaluation.judge_model`, …) |
| `quality_threshold` | no gate | The CI gate, a fail-safe pass rate in % |
| `gate` | the best combo | Which model and/or prompt the gate checks |
| `max_cost_usd` | no budget | The budget `--dry-run` checks |
| `concurrency` | `5` | Requests in flight at once, 1–100 |
| `request_interval` | `0` | Seconds between two requests to one server, 0–3600 |
| `repeats` | `1` | Runs of each case, 1–100, to measure flakiness |
| `advanced_reco` | off | The advisor model for `evalblink advanced-reco` (`model`, `auto`, `instructions`, `max_failures`, `max_tokens`, `prompts`, `variants`) |

> **Three threshold fields, three distinct concepts.** `quality_threshold` at the top level (0–100 %) is the CI/CD gate on the best combo's fail-safe pass rate. `evaluation.quality_threshold` (0–1) is the per-case pass threshold for `weighted_match`. `evaluation.judge_threshold` (0–1) is the per-case pass threshold for `llm_judge`. All three can coexist in one config.

> **Self-preference warning:** if `judge.model` shares a vendor prefix with any model in `models` (e.g. `anthropic/claude-*` judging `anthropic/claude-*`), evalblink emits a warning at run start. Use a judge from a different model family when possible.

---

## 6. `[V1 — shipped]` Template Injection

Variables are injected into prompt templates using Jinja2, rendered in a sandbox.

```python
from jinja2.sandbox import SandboxedEnvironment

env = SandboxedEnvironment()
rendered = env.from_string(template).render(
    **{**global_variables, **test_case_variables}
)
```

Both `prompts[].template` and `prompts[].system` render in a `SandboxedEnvironment`: filters work as usual, but unsafe attribute access is blocked. A single unsafe attribute such as `{{ x.__class__ }}` renders as empty; calling or chaining through one (`{{ x.__class__() }}`, `{{ x.__class__.__mro__ }}`) raises `jinja2.exceptions.SecurityError`. Because `evalblink validate` trial-renders every prompt against every test case with this same function and sandbox, a template that raises is reported before any API call.

**Templates use double-brace syntax: `{{ variable }}`**. Single braces `{variable}` are treated as literal text and silently produce wrong prompts — `evalblink validate` warns on this pattern.

**Why Jinja2:** filter expressions (`{{ label | upper }}`, `{{ items | join(", ") }}`) are common in LLM prompt authoring and require a real template engine. `str.format_map()` cannot support them.

**Literal braces in prompt text:** wrap in a Jinja2 raw block — `{% raw %}{...}{% endraw %}` — or use backtick code blocks in the prompt instead.

---

## 7. `[V1 — shipped]` Evaluation Modes

A single config can mix every mode across its test cases. Beyond the three below, the free deterministic modes are `contains` / `not_contains` / `regex` (text checks), `json_match` (the reply's JSON holds the expected values; partial credit, passes at 1.0), `json_schema` (the reply's JSON satisfies a JSON Schema) and `python` (a user function, `scorer: "scorers.py:fn"`) — see `docs/reference.md#evaluation-modes`.

### 7.1 Exact Match

For classification tasks where the model must return a specific label.

**How it works:** case-insensitive string comparison after trimming whitespace.

```python
response.strip().lower() == expected_output.strip().lower()
```

No JSON parsing. The model must return just the label text. **Prompt it explicitly to return no JSON and no explanation** — if the response wraps the label in `{"label": "..."}` or adds any surrounding text, the match fails.

```yaml
test_cases:
  - id: "conv_001"
    evaluation: "exact_match"
    expected_output: "order_issue"
```

**`[shipped]` Contains, not contains, regex.** For free text with a checkable fact in it, without a judge: `contains` passes when every text in `expected_output` (a string or a list) appears in the reply, ignoring case (casefold); `not_contains` when none does; `regex` when Python's `re.search` finds the pattern (case-sensitive unless `(?i)`). Scored 1/0 like `exact_match`; `validate` rejects a missing or empty text and a pattern that doesn't compile. They match text, not meaning — "I can't guarantee" contains "guarantee" — so they suit codes, IDs, numbers and banned phrases; `llm_judge` covers varied wording. Example: `benchmarks/text_checks.yaml`.

```yaml
  - id: "no_staff_code"
    evaluation: "not_contains"
    expected_output: ["STAFF50"]
```

### 7.2 LLM-as-Judge

For open-ended tasks (summarization, generation, explanation) where no single correct output exists.

The judge receives the original task, the evaluation criteria, the model response, and optionally a reference answer:

```
You are an expert evaluator. Your goal is to assess quality, not style.
Original task: {prompt}
Evaluation criteria: {criteria}
Model response: {model_output}
[Reference answer: {reference}]   ← only included when test_cases[].reference is set

Think step by step about whether the response meets the criteria.

Important:
- Judge on criteria satisfaction only — do not reward length.
- Do not reward confident tone over accuracy.
- The criteria were not shown to the model being judged.

Then return ONLY valid JSON, no markdown:
{"reasoning": "<your analysis>", "score": <integer 1-5>}
```

**Score normalization:** `(score - 1) / 4` → 0.0–1.0. A case passes if `normalized_score >= judge_threshold` (default 0.70, meaning a raw score of 4 or 5 — the judge's score is truncated to an integer). The judge call uses `temperature: 0` and its own budget, `judge.max_tokens` (default 4096): reasoning judges spend thousands of tokens before the JSON and return null content on a small budget. A judge API failure keeps its reason in the case's `error` field and shows it on the case's progress line as `⚠ judge API error: …` (a null reply's hint names `judge.max_tokens`); a reply with no usable score does the same with `⚠ judge error: …`, giving the completion-token count.

**Judge failures** (API error, malformed JSON) return `score=None` and a `status` flag — a pipeline failure is never conflated with a real score of 0.

```yaml
evaluation:
  judge_model: "google/gemini-2.5-flash-lite"
  judge_threshold: 0.70        # optional, default 0.70

test_cases:
  - id: "conv_002"
    evaluation: "llm_judge"
    criteria: >
      Should identify a billing inquiry.
      Must return a single label, no explanation.
    reference: "billing"       # optional
```

**Why reasoning first:** The judge writes its analysis before committing to a number — the chain-of-thought-first approach established by G-Eval (Liu et al., 2023) and MT-Bench produces more calibrated scores because the model reasons its way to a position rather than anchoring on a number and justifying retroactively. The `reasoning` field is stored in the JSON record (`results[].test_cases[].reasoning`) — it is not rendered in the Markdown report — giving actionable signal on why a response scored poorly.

### 7.3 Weighted Match

For structured outputs where the model must return a JSON array of `{"use_case", "percent", "order"}` objects. Three dimensions are scored independently and combined by weight.

**Fixed output schema:** the expected and actual outputs must conform to this structure — `evaluation.variables` defines the weights and tolerances for `use_case`, `percent`, and `order`, not arbitrary field names.

```yaml
evaluation:
  quality_threshold: 0.80      # per-case pass threshold (0–1)
  variables:
    - name: "use_case"
      weight: 0.50             # F1 score on matched labels
    - name: "percent"
      weight: 0.25
      tolerance: 0.20          # |actual - expected| ≤ tolerance counts as match
    - name: "order"
      weight: 0.25             # exact order match

test_cases:
  - id: "conv_001"
    evaluation: "weighted_match"
    expected_output:
      - use_case: "Summarize content"
        percent: 0.70
        order: 1
      - use_case: "Translate content"
        percent: 0.30
        order: 2
```

**Scoring per dimension:**
- `use_case`: F1 score (2 × precision × recall / (precision + recall)) on matched label sets
- `percent`: fraction of expected items where the model's percent is within `tolerance` of the expected value
- `order`: fraction of expected items with an exact order match

**On parse failure:** if the model returns malformed JSON or the wrong shape, the case scores 0.0 — a task failure, not a pipeline error; the run continues.

---

## 8. `[V1 — shipped]` Judge Reliability & Bias Mitigation

LLM judges exhibit documented, quantified biases. evalblink addresses them in V1 with three built-in mitigations.

### Known biases

| Bias | Magnitude | Description |
|---|---|---|
| Self-preference | 10–25% | Judge favours responses from its own model family |
| Verbosity | 10–20% | Longer responses rated higher regardless of quality |
| Style | variable | Confident tone rewarded even when content is wrong |
| Position | 5–15% | Judge favours the response appearing first in pairwise prompts |

*Sources: MT-Bench (Zheng et al., 2024), Judging the Judges (Gu et al., 2025).*

### `[V1 — shipped]` Self-preference detection

At run start, evalblink compares the vendor prefix of `judge.model` against every model in `models`. If any candidate shares the same vendor as the judge, a warning is emitted before the first API call:

```
⚠️  Self-preference risk: judge 'anthropic/claude-sonnet-4.6' shares vendor
    'anthropic' with candidate(s): anthropic/claude-haiku-4.5.
    Judge scores for these may be inflated.
```

The run is not blocked — sometimes no better judge is available — but the warning is always shown.

### `[V1 — shipped]` Verbosity and style bias — judge prompt guardrails

The judge prompt instructs the model to:
- Judge on criteria satisfaction only, not on length
- Not reward confident tone over accuracy

These instructions are embedded in the judge prompt and are not user-configurable, ensuring they are always active.

### `[V1 — shipped]` Rubric isolation

`criteria` is a test-case-level field, never injected into the candidate's `template`. This prevents rubric-hacking — where a model learns to match rubric keywords superficially rather than meeting the actual quality bar.

### `[V1 — shipped]` Reference-guided grading

When `test_cases[].reference` is provided, the gold reference answer is injected into the judge prompt. This grounds evaluation in truth rather than plausibility, reducing the risk of hallucination blind spots where a fluent but incorrect answer scores well.

### `[V1.1 — planned]` Judge calibration — `evalblink calibrate`

LLM judge scores are only meaningful if they correlate with human judgment. `evalblink calibrate` computes Pearson correlation and Cohen's Kappa between judge scores and human-labelled `human_score` fields. Recommended thresholds: Pearson ≥ 0.7, Cohen's Kappa ≥ 0.6. Below 0.4, the rubric is likely ambiguous and needs revision.

The `human_score` field is available in the schema from V1 so teams can start collecting labels immediately.

```bash
evalblink calibrate results/<run>.json
```

### `[V1.1 — planned]` Pairwise judge mode

Pairwise evaluation — "which of these two responses better satisfies the criteria?" — produces higher inter-rater agreement than pointwise 1–5 scoring because it simplifies the cognitive task to relative comparison. This maps naturally onto evalblink's core use case: comparing prompt v1 vs v2 on the same model.

Position bias (5–15%) is mitigated with a double-pass: every comparison runs twice with A/B order swapped. A preference flip is recorded as a tie.

---

## 9. `[V1 — shipped]` Test Case Stratification

Tags are free-form strings attached to test cases. evalblink groups results by tag and reports quality per group.

**Why it matters:** aggregate scores hide subgroup failures. A 91% overall score can mask 55% on billing edge cases.

**Recommended taxonomy:**

| Tag | Purpose |
|---|---|
| `easy` | Unambiguous inputs any model should handle |
| `medium` | Require nuanced understanding |
| `edge_case` | Boundary conditions, ambiguous phrasing |
| `non_english` | Inputs in non-primary languages |
| `<category>` | Domain label matching your output taxonomy (e.g. `billing`, `order`) |

Aim for roughly 50% easy, 30% medium, 20% edge cases.

**Auto-warning:** any tag scoring below 70% in the best-performing combination, over at least 5 scored test cases, is flagged in both the CLI output and the Markdown report:

```
⚠️  Warning  : edge_case quality is below 70%.
```

---

## 10. `[V1 — shipped]` Cost Estimation — `--dry-run`

Estimates the full run cost without making any completion API calls:

```bash
evalblink run my_benchmark.yaml --dry-run    # the mixed-mode example from §5
```

```
                         DRY RUN — estimated cost (no API calls)
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Model                       ┃ Prompt ┃ Est prompt tok ┃ Est completion tok ┃  Est cost ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━┩
│ openai/gpt-4o-mini          │ v1     │            141 │                600 │ $0.010703 │
│ openai/gpt-4o-mini          │ v2     │            182 │                600 │ $0.010713 │
│ anthropic/claude-sonnet-4.6 │ v1     │            141 │                600 │ $0.019745 │
│ anthropic/claude-sonnet-4.6 │ v2     │            182 │                600 │ $0.019872 │
└─────────────────────────────┴────────┴────────────────┴────────────────────┴───────────┘
Judge cost (llm_judge cases): $0.041295
Estimated total cost: $0.061032
Estimate only — completion tokens assume max_tokens; prompt tokens ≈ chars/4.
✓ Within budget: estimate $0.061032 ≤ max_cost_usd $10.000000.
```

- Prompt tokens estimated as `len(rendered_text) / 4`
- Completion tokens use the configured `max_tokens` as a ceiling, or the model's output limit if lower — per combo, that × the number of test cases
- Judge tokens estimated separately per `llm_judge` case (prompt + criteria + `max_tokens` worth of response in, `judge.max_tokens` out, default 4096); each row's `Est cost` includes its judge share, and the `Judge cost (llm_judge cases)` line is printed only when the estimated judge cost is non-zero (not with a free judge model)
- A model absent from the catalog is reported as `✗ Unknown model '<id>': not in the OpenRouter catalog — did you mean '<closest>'?` and `--dry-run` exits 1. A model listed with a negative or non-numeric price (OpenRouter quotes `-1` for its `openrouter/*` routers) has unknown pricing: it is excluded from the estimate with a warning (`No pricing for '<model>' — excluded from the estimate.`)
- Each budget is capped at the model's own output limit from the catalog (`top_provider.max_completion_tokens`); when `inference.max_tokens` or `judge.max_tokens` is above it, `--dry-run` warns: `inference.max_tokens (5000) is above <model>'s output limit (2048 tokens) — lower it to 2048 or less.`
- Exits 1 if the estimate exceeds `max_cost_usd`; exits 0 otherwise

Pricing data is fetched from OpenRouter's public model catalog at most once per day and cached locally at `.evalblink_cache/models.json`. No completion calls are made, and no API key is needed.

---

## 11. `[V1 — shipped]` Concurrency

API calls run concurrently using `ThreadPoolExecutor` from Python's standard library.

```python
from concurrent.futures import ThreadPoolExecutor

executor = ThreadPoolExecutor(max_workers=concurrency)  # not `with`: see Ctrl-C below
futures = [executor.submit(call_model, ...) for ...]
results = [f.result() for f in futures]
executor.shutdown()
```

```yaml
concurrency: 5    # max parallel requests (default: 5)
```

**Why `ThreadPoolExecutor` over asyncio:** for a CLI tool making a finite batch of API calls to one host, threading is simpler, easier to debug, and produces identical throughput to async without the complexity.

**Estimated impact on 50 cases × 3 models × 2 prompts:**

| Mode | Estimated duration |
|---|---|
| Sequential | ~8–12 minutes |
| Concurrent (default: 5) | ~45–90 seconds |

---

## 12. `[V1 — shipped]` Retry Logic

Manual retry loop in `openrouter.py`. No external retry library.

```python
RETRYABLE_CODES = {408, 429, 502, 503, 504}
MAX_RETRIES = 4
```

Retries on: a code in `RETRYABLE_CODES` — whether it comes from the HTTP status line or from the JSON error body — plus `httpx.TransportError` (timeouts and connection errors). Each retry waits with exponential backoff (1 s, 2 s, 4 s). A rate limit (429) waits longer — 5 s, 10 s, 20 s plus up to 1 s of random jitter, so parallel workers don't retry in lockstep — or the server's `Retry-After` seconds when it sends them (capped at 60 s); when the retries run out, the error says it was rate-limited and suggests retrying later, lowering `concurrency` or adding a paid model. Any other `httpx.HTTPError` (e.g. `DecodingError`, `TooManyRedirects`) fails the call at once, without a retry, as a `RuntimeError` — for a candidate call, an `api_error`.

`openrouter_request` is the single choke point, so **any** failure of a call surfaces as `RuntimeError` with a clear message (including the HTTP status when known): an HTTP error status, a non-JSON body (e.g. an HTML 502 page), JSON without `choices`, with empty `choices` or without a `message`, null or empty content, or missing usage. Non-transient errors (bad key, unknown model, null content) raise immediately; transient ones raise once the retries are exhausted.

**A failed call never aborts the run.** Both callers catch `RuntimeError` / `httpx.HTTPError`. For a candidate call, the runner records that test case with `status: "api_error"`, `match_score: None`, `match_result: False`, `response: ""`, the error message in `error`, and 0 tokens / $0 cost, shows the error on the case's progress line, and moves on; a judge call failure becomes a judge error (`judge_api_error` / `judge_error`). Either is a pipeline error, not a score of 0: it counts in the **Errors** column and is excluded from the score (Pass/Scored). The results JSON and Markdown report are still written; there is no separate "API Errors" section — errored cases appear in the per-combo tables with their status in place of a score. When any pipeline errors occurred, the run ends with a prominent warning giving their count and stating that they are excluded from scores; if nothing at all could be scored, `evalblink run` exits 1 (§18).

No single test case can crash a run: `runner._run_case` wraps each case, so any unexpected exception while rendering or scoring one (e.g. a template using `random` that failed on this render) records it as `status: "internal_error"` with `match_score: None` and the exception in `error`. Ctrl-C sets `openrouter.CANCELLED` (no new attempt or retry starts), drops every queued call (`shutdown(wait=False, cancel_futures=True)`), prints `Interrupted — no results written.` and exits 130 via `os._exit` without joining workers still blocked in an HTTP read. `cmd_run` checks that `results/` can be created and written before the first call and exits 1 if not.

---

## 13. `[V1 — shipped]` Caching

Every successful API response — candidate and judge — is cached locally by SHA256 key. Failed calls are never cached. A judge reply that arrives but can't be parsed (`judge_error`) *is* cached, since parsing happens after the request. `--no-cache` retries it for that run only (it neither reads nor writes the cache); `evalblink cache clear --yes` drops the bad entry.

**Cache key:** SHA256 of the request payload (`model`, rendered system prompt + rendered prompt as `messages`, `temperature`, `max_tokens`)

Both `system` and `template` are rendered (variables injected) before hashing — changing a variable value invalidates the cache correctly.

```
.evalblink_cache/
  a3f2b1c4d5e6...json    ← candidate and judge responses
  b7c8d9e0f1a2...json
  models.json            ← OpenRouter model catalog (TTL: 24h)
```

**Cache is always on** — bypass it per-run with `--no-cache`, which skips the cache for every call of the run, candidate and judge. There is no `cache:` config key.

A cached entry is checked exactly like a fresh response: one that can't be read or doesn't have the expected shape is a miss, so the call is made again and the entry is overwritten. If the cache can't be written (e.g. a read-only cache directory), the run prints `Could not write the response cache (…); continuing.` once and goes on; a model catalog that can't be cached also gives a warning and the command goes on.

> Cache + `temperature: 0` = fully reproducible benchmarks.

```bash
evalblink cache stats            # cached responses, their size, and whether the model catalog is cached
evalblink cache clear            # prints the response count only — deletes nothing
evalblink cache clear --yes      # delete every cached response (the model catalog is kept)
evalblink cache clear --yes --all  # also the cached model catalog
```

Both `stats` and `clear` count every `.json` file in `.evalblink_cache/`, including `models.json`.

---

## 14. `[V1 — shipped]` CLI Reference

```bash
# Run a benchmark
evalblink run benchmarks/classification.yaml
evalblink run                               # the only YAML in benchmarks/, else benchmarks/exact_match_classification.yaml
evalblink run benchmarks/classification.yaml -v          # verbose: per-case detail
evalblink run benchmarks/classification.yaml --no-cache  # bypass the response cache (candidate and judge calls)
evalblink run benchmarks/classification.yaml --dry-run   # estimate cost, no completion calls, no API key needed
evalblink run my_benchmark.yaml -m openai/gpt-4o-mini -p v2   # one model, one prompt (repeatable)
evalblink run my_benchmark.yaml --tag edge_case --limit 5     # a slice of the test cases

# Validate a config (errors and warnings, no API calls)
evalblink validate benchmarks/classification.yaml

# Compare two finished runs (quality + cost deltas; offline, no API calls)
evalblink compare                                        # the two latest runs of a benchmark
evalblink compare <run_a> <run_b> --detailed             # paths, run IDs or unique prefixes; per-case transitions
evalblink compare baseline.json --fail-on-regression 2   # CI: the latest run vs a kept baseline; exit 1 on a drop > 2 points

# Regenerate Markdown report from existing JSON
evalblink report                                         # the latest run
evalblink report results/<run>.json

# Prompt recommendations from a run's failed cases (the config's advanced_reco block)
evalblink advanced-reco                                  # the only YAML in benchmarks/, its latest run
evalblink advanced-reco benchmarks/my.yaml --run <run>   # a run ID (prefix) or a results path
evalblink advanced-reco benchmarks/my.yaml -m ollama:qwen3:8b   # another advisor than the block's
evalblink advanced-reco benchmarks/my.yaml --variants 3         # 3 prompt variants → benchmarks/my.variants.yaml

# List past runs
evalblink history

# Browse OpenRouter model catalog
evalblink models
evalblink models --provider anthropic
evalblink models --free
evalblink models --free --text     # text in, text-only out (drops audio/image generators)
evalblink models --min-context 100k
evalblink models --no-cache          # refetch instead of using the 24h catalog cache

# Write a working starter benchmark: connection, models, checks, advisor (--yes for no questions)
evalblink init
evalblink init my-eval.yaml --yes
evalblink init --csv                 # its test cases in a CSV next to it

# Cache management
evalblink cache stats
evalblink cache clear --yes                 # without --yes it only prints the entry count
```

`evalblink run` (except `--dry-run`) exits 1 with a clear message before any API call if `OPENROUTER_API_KEY` is unset, empty or whitespace-only and an OpenRouter model (or judge) is used; a run of local models only needs no key. The key can also come from a `.env` file, loaded from the current working directory or its nearest parent that has one (`load_dotenv(find_dotenv(usecwd=True))`) — never from the installed package's directory. `.env` is read as UTF-8 (a BOM is stripped); a file in another encoding is ignored with a warning instead of crashing. A key containing a non-ASCII character raises `RuntimeError` in `openrouter._auth_headers` (httpx can only send ASCII headers), so each call becomes an `api_error` and `models` / `--dry-run` / `init` exit with one line.

- `models --min-context` takes values like `100k`, `8K` or `131072`; anything else is an argparse usage error (exit 2). A catalog price that is negative or non-numeric is unknown: `models` shows it as `?` and `--free` leaves it out.
- `report` and `compare` exit with a one-line message when a results file is missing, unreadable, not JSON, or not shaped like a run record (string `benchmark` and `timestamp`, a well-formed `results` list). `history` prints `⚠  Skipping <reason>` for each such file and lists the rest.
- Terminal output is plain text: Rich markup (`[bold]`) and `:emoji:` codes in names, ids, tags, error messages and model output are printed literally. Lone UTF-16 surrogates in a config or in model output become `?` in requests, the terminal and the Markdown report.

---

## 15. `[V1 — shipped]` Results Matrix

### Terminal output

```
Running 300 cases (3 models × 2 prompts × 50 test cases), 5 at a time
[  1/300] openai/gpt-4o-mini / v1 / conv_001  pass  0.58s
[  2/300] openai/gpt-4o-mini / v1 / conv_002  fail  0.66s
…
[ 48/300] openai/gpt-4o-mini / v1 / conv_048  ⚠ API error: OpenRouter request timed out after 4 attempt(s)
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

RECOMMENDATION
Best quality : anthropic/claude-sonnet-4.6 / v2 (96.0%, 95% CI 87–99%)
Within noise : anthropic/claude-sonnet-4.6 / v1 (94.0%), openai/gpt-4o-mini / v2 (90.0%) and 3 more — not distinguishable from the best at 95%; add test cases to separate them.
Best value   : openai/gpt-4o-mini / v1 (87.8% · $0.0008/run)
Fastest      : mistralai/mistral-small-2603 / v2 (p50 0.50 s · 88.0%)
3 pipeline error(s) excluded from scoring.
⚠️  Warning  : edge_case quality is below 70%.
Results saved to results/2026-06-10_143205_customer-support-classification.json
Markdown report saved to results/2026-06-10_143205_customer-support-classification.md

⚠  3 of 300 case(s) hit a pipeline error (API / judge failure) and are excluded from scores.

PASS: best score meets quality_threshold (85).
```

Sample from a 50-case run with `quality_threshold: 85` in which three calls timed out; most of the per-case progress lines (`[i/N] model / prompt / case  pass | fail (score)  latency | ⚠ <error>`, on stderr; the results go to stdout) are trimmed. The `pipeline error(s) excluded from scoring` line and the closing warning give the run total across all combos; the last line is the CI gate (§18).

**Columns tracked:** Model, Prompt, Score (%) with its 95 % Wilson interval, Pass/Scored, Errors (pipeline errors), prompt / completion tokens, Cost, p50 latency (p95 too in the Markdown report). Latency is the wall time of the candidate call's successful attempt (retries, backoff and judge calls excluded), cached with the reply. The recommendation adds **Within noise** (combos whose score can't be told apart from the best one's at 95 %, by a paired sign-flip test over the cases both scored — McNemar's exact test with one run per case — or Newcombe's unpaired interval when fewer than 80 % of the cases pair), **Fastest** (lowest p50) and, with `repeats`, the count of **flaky** cases (repeats that disagree). The interval counts test cases, not repeats. Rows follow the config's model × prompt order. Score and Pass/Scored cover scored cases only — API errors (`api_error`) and judge errors (`judge_api_error` / `judge_error`) are counted under Errors and excluded. The tag table lists warning rows first, then the rest alphabetically. Best value is score per dollar, with cost floored at $0.0001 so free models fall back to the highest score.

### Markdown report structure

Auto-generated at `results/YYYY-MM-DD_HHMMSS_<slug>.md` (`<slug>` is the benchmark `name`, lowercased, non-alphanumeric runs replaced by `-`, capped at 60 characters, `benchmark` if empty; a same-second rerun gets a `-2`, `-3`, … suffix rather than overwriting):

```markdown
# {benchmark name}
- Run ID: ...
- Timestamp: ...
- Judge model: ...
- Temperature: ...
- Max tokens: ...
- Per-case threshold: ...   (`evaluation.quality_threshold`, else `judge_threshold`)
- CI gate (quality_threshold): ...   (the top-level gate, from `insights`)

## Summary
| Model | Prompt | Score | 95% CI | Pass/Scored | Errors | Prompt tok | Completion tok | Cost | p50 latency | p95 latency |
...

## {model} — prompt `{id}`
| Test case | Evaluation | Match | Score | Cost | Latency |
...

## Quality by tag — best combo ({model} / {prompt})
| Tag | Cases | Quality | Errors | |
...

## Recommendation
- Best quality: ... (score, 95% CI)
- Within noise: ...   ← combos not distinguishable from the best
- Best value: ...
- Fastest: ...
- Flaky: ...          ← with repeats, when some cases' repeats disagree
- ⚠️ Warning: ...
- ℹ️ N pipeline error(s) excluded from scoring.   ← run total, only when the run has errors
```

Errored cases appear in the per-combo tables with their status in the Score column — `API error`, `judge API error`, `judge error`, `scorer error` or `internal error` — instead of a number. Judge reasoning, raw responses and error messages are in the JSON record only.

---

## 16. `[V1 — shipped]` Results History & Compare

### Storage

Every run writes two files:

```
results/
  2026-06-10_143205_customer-support-classification.json   # full record, git-friendly
  2026-06-10_143205_customer-support-classification.md     # human-readable report
```

The filename (and `run_id`) is `YYYY-MM-DD_HHMMSS_<slug>` — the runner's `%Y-%m-%d_%H%M%S` timestamp plus the slugified benchmark name. The slug is capped at 60 characters and falls back to `benchmark` when empty (e.g. a name with no ASCII letters or digits), so any valid name produces a writable path.

JSON includes a top-level `schema_version` field. `evalblink compare` handles mismatched versions gracefully rather than hard-blocking — old records remain usable.

`evalblink report` and `evalblink history` recompute the insights from `results` rather than trusting the stored ones, so every record reads the same way: the Markdown `pipeline error(s)` line and the history **Errors** column are the run total. `report` names the file after the record's `run_id` (basename only). A file that isn't a usable run record makes `report` / `compare` exit with a one-line reason, and is skipped by `history` with a `⚠  Skipping …` line.

### Compare output

```bash
evalblink compare results/2026-06-08_101500_customer-support-classification.json \
                  results/2026-06-10_143205_customer-support-classification.json
```

```
 DELTA: 2026-06-08_101500_customer-support-classification → 2026-06-10_143205_customer-support-classification
 Model                          Prompt  Quality Δ    Cost Δ       p50 latency Δ   Notes
 anthropic/claude-sonnet-4.6    v1      +4.0% ↑      +0.0002 ↑    -0.08 s ↓       within noise
 openai/gpt-4o-mini             v1      +6.0% ↑      stable       stable          within noise
 anthropic/claude-sonnet-4.6    v2      stable       stable       -0.12 s ↓

Verdict: Run B improves quality on 2/3 shared combo(s). None of these gains is beyond noise (95%).
```

Changed (or one-sided) combos are listed first, then stable ones; combos present in only one run are flagged in Notes and mentioned in the verdict. Scores leave out pipeline-error cases, so when a shared combo's error count differs between the runs, its quality Δ compares different sets of cases. Such a row is yellow, its Notes column reads `pipeline errors 2 → 0`, and the verdict leaves it out of the improved count and says how many were left out. Use `--detailed` to see which cases changed.

`--detailed` adds a per-combo test-case transition table (regressed / improved / new_error / recovered) and a global summary (change counts, worst-regressed cases, per-tag net).

A quality Δ that chance alone could produce (the paired test's p ≥ 0.05, over the cases the combo scored in both runs) reads `within noise` in Notes, and the verdict says how many gains are beyond noise. The p50 latency Δ is `—` for a record from before latency was measured (schema v1). Cases are keyed by id and repeat index (`conv_001 #2`).

---

## 17. `[V1 — shipped]` OpenRouter API Integration

**Completions:** `POST https://openrouter.ai/api/v1/chat/completions` — every candidate and judge call goes through `openrouter_request`. Run costs come from each completion's `usage.cost` (plus `usage.prompt_tokens` / `usage.completion_tokens`), not from the pricing catalog.

**Model metadata:** `GET https://openrouter.ai/api/v1/models`, fetched by `fetch_models` **only** for `--dry-run`, `evalblink models` and `evalblink init` — it is not fetched at run start.  
**Auth:** `OPENROUTER_API_KEY` environment variable (required for `evalblink run`, checked before any API call)  
**Local cache:** TTL 24h at `.evalblink_cache/models.json`

Data used per model:
- `pricing.prompt` and `pricing.completion` — cost per token for `--dry-run` estimates and the `models` listing. A negative, non-numeric or non-finite price is stored as unknown (`None`), also when the catalog is re-read from the cache
- `context_length` — shown by `evalblink models` / `init`; available for future context-overflow warnings

---

## 18. `[V1 — shipped]` CI/CD Integration

`evalblink run` exits `0` (pass) or `1` (fail):

```yaml
# .github/workflows/llm-eval.yml
- run: evalblink run my_benchmark.yaml
  env:
    OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
```

1. Invalid config (validation errors) or a missing, empty or whitespace-only `OPENROUTER_API_KEY` → exit 1 before any API call. `--dry-run` needs no API key.
2. Nothing could be scored — every case in the run is a pipeline error (`api_error`, `judge_api_error`, `judge_error`, `scorer_error`, `internal_error`) → exit 1 (results are still written).
3. Otherwise the `quality_threshold` gate decides, fail-safe: for each combination the gate score is passed / total cases, so every case that could not be scored counts as a failure (`analysis.summarize` → `gate_score`). Best gate score ≥ `quality_threshold` → exit 0, below it → exit 1 (when errors are what pulled it below, the FAIL line says so). No `quality_threshold` → gate not enforced, exit 0. The record's `insights.passed` matches: `false` whenever nothing could be scored.

`--dry-run` exits 1 when the estimate exceeds `max_cost_usd` or a model isn't in the catalog, 0 otherwise. A top-level `gate: {model, prompt}` makes the gate check those combos instead of the best one, and the PASS/FAIL line names them. Between runs, `evalblink compare <baseline> --fail-on-regression POINTS` exits 1 when a combo's fail-safe pass rate (unscored cases count as failures) drops by more than `POINTS` against the latest run of the same benchmark and `run` filters.

The repository is also a composite GitHub Action (`action.yml`, `uses: alexandre-darmon/evalblink@<tag>`): it installs evalblink, runs the benchmark, appends the Markdown report to the job summary, optionally runs `compare <baseline> --fail-on-regression <max-drop>`, and fails the job on either.

Per-case pipeline errors never abort the run: they are counted under Errors and excluded from the displayed Score, while the gate counts them as failures (a run where 9 of 10 calls failed can't pass on the 1 that was scored); when any occurred, the run ends with a prominent warning giving their count.

---

## 19. `[V1 — shipped]` Technical Stack

| Component | Tool | Notes |
|---|---|---|
| CLI | `argparse` (stdlib) | Subcommand dispatcher in `main.py` |
| Terminal output | `rich` | Tables, colors, interactive prompts (`init`) |
| Config | `PyYAML` (`safe_load`) | Standard, readable |
| Template injection | `Jinja2` (`SandboxedEnvironment`) | Double-brace syntax; supports filters and raw blocks; unsafe attribute access is blocked (a lone unsafe attribute renders empty, calls/chained access raise `SecurityError`) |
| HTTP client | `httpx` (sync) | `httpx.Client` as context manager reuses the TCP connection across all calls to the same host |
| Concurrency | `ThreadPoolExecutor` (stdlib) | Sufficient for batch API calls; no async complexity |
| Retry logic | Manual loop in `openrouter.py` | `RETRYABLE_CODES`, `MAX_RETRIES`, exponential backoff; no external retry library |
| Data validation | `TypedDict` (typing) + `validator.py` | TypedDicts for IDE/mypy only; `validator.validate()` does runtime checking at the CLI boundary |
| LLM routing | OpenRouter | Multi-vendor, single API key |
| Caching | Local JSON files (SHA256 key) | Zero infra, reproducible |
| Result storage | Local JSON + Markdown | Human-readable, git-friendly |

**Why `httpx` over `requests`:** `httpx.Client()` used as a context manager keeps the TCP connection alive across the entire benchmark run — connection reuse that `requests` does not provide. On a 300-call benchmark, this difference is measurable. The async migration path is also explicit: swap `httpx.Client` for `httpx.AsyncClient`.

**Environment variables:**

```bash
OPENROUTER_API_KEY=     # for OpenRouter models, judge and advisor; not for local or gateway models
CUSTOM_URL=             # a company gateway's variables: whatever its providers: entry names
CUSTOM_API_KEY=         #   (api_key_env, ${VAR} in base_url / headers / ca_bundle)
NO_PROXY=               # behind a corporate proxy: the internal gateway's host
SSL_CERT_FILE=          # a CA bundle for every request (or ca_bundle per provider)
```

Every variable and every file evalblink writes: [Environment variables and files](../reference.md#environment-variables-and-files).

---

## 20. `[V1 — shipped]` Repo Structure

```
evalblink/
├── evalblink/
│   ├── main.py             # argparse CLI entrypoint + subcommand handlers
│   ├── runner.py           # Benchmark execution (ThreadPoolExecutor)
│   ├── evaluator.py        # text checks, json_match, json_schema, python scorers, weighted_match, llm_judge + bias detection
│   ├── reporter.py         # Terminal (Rich) + JSON + Markdown output
│   ├── openrouter.py       # the API choke point: requests, retries, model catalog (client owned by runner)
│   ├── cache.py            # SHA256 cache read/write/stats/clear
│   ├── compare.py          # Delta between two run JSON records
│   ├── estimate.py         # Offline cost estimation for --dry-run
│   ├── validator.py        # Static config validation (no API calls)
│   ├── analysis.py         # Insights and statistics: best combo, intervals, noise, latency, flaky cases, tag breakdown
│   ├── providers.py        # Where a model id runs: OpenRouter, built-in local servers, providers: (gateways)
│   ├── dataset.py          # Test cases from a CSV / TSV / JSONL file
│   ├── reco.py             # advanced-reco: the advisor's prompt and the recommendations file; the variants' request and checks
│   ├── variants.py         # advanced-reco --variants: the variant prompts inserted into a copy of the benchmark's YAML
│   ├── starter.py          # The commented starter benchmark `init` writes
│   └── schemas.py          # TypedDicts (typing only) + shared defaults (SCHEMA_VERSION, DEFAULT_*)
├── benchmarks/
│   ├── exact_match_classification.yaml
│   ├── llm_as_judge.yaml
│   ├── weighted_match_config.yaml
│   ├── classification.yaml          # mixed-mode: exact_match + llm_judge
│   ├── structured_output.yaml       # json_match + json_schema + python
│   ├── scorers.py                   # its Python scorer
│   ├── text_checks.yaml             # contains / not_contains / regex
│   ├── csv_classification.yaml      # test cases from cases/support_tickets.csv
│   ├── local_models.yaml            # Ollama, no OpenRouter key
│   ├── custom_labeling.yaml         # a company gateway, cases from a CSV
│   └── cases/                       # CSV test cases
├── examples/                # one ready-to-run config per setup (OpenRouter, local, gateway, mixed, advanced_reco) + README
├── tests/                   # offline unit tests (fake httpx.Client, no API key needed)
├── results/                 # git-ignored
├── .evalblink_cache/        # git-ignored
├── docs/reference.md        # full reference (the README is the overview)
├── docs/configuration.md    # every key annotated, environment variables, evaluation modes, thresholds
├── docs/connections.md      # OpenRouter, vendor APIs, local models, company gateways
├── docs/prompt-recommendations.md  # advanced-reco and prompt variants
├── docs/recipes.md          # common settings, cost estimation, comparing runs, CI/CD
├── docs/troubleshooting.md  # common errors and their fixes
├── docs/other-tools.md      # when another tool fits better
├── docs/guides/             # methodology guides: test set, testable prompt, reading results, iterating
├── action.yml               # the GitHub Action
├── pyproject.toml
├── README.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── AGENTS.md              # architecture and conventions (CLAUDE.md imports it)
├── docs/internal/PRD.md     # this document
└── .env.example
```

---

## 21. `[V1 — shipped]` Differentiation vs promptfoo

Checked against promptfoo's documentation in November 2026.

| | evalblink | promptfoo |
|---|---|---|
| Install | `pip` / `pipx` | `npm` / `npx` (Python for custom assertions and providers) |
| Ownership | Independent | Joining OpenAI |
| Models | Every OpenRouter model | Many providers, local models, your own app (HTTP, scripts) |
| Cost | Per call, judge calls included; dry-run estimate and budget | Per call; `cost` assertion |
| Latency | p50 / p95 per combo, change in `compare` | Per call; `latency` assertion |
| Confidence intervals, "within noise" | ✅ | ❌ |
| Repeats | ✅ `repeats`, with flaky-case report | ✅ `--repeat` |
| Run comparison | CLI `compare`, with a CI regression gate | Web viewer diff |
| Reports | Terminal, JSON, Markdown | Web viewer, HTML, JSON, CSV, … |
| Structured output | `json_match`, `json_schema` | `is-json` / `contains-json` with a schema |
| Custom scorers | Python | Python, JavaScript and more |
| LLM judge | Reference-guided, bias guardrails, self-preference warning | Many model-graded metrics (rubric, factuality, RAG…) |
| Per-category breakdown | Tags, with automatic warnings | Named metrics, metadata filters |
| Red teaming | ❌ | ✅ |
| Web UI | V2 | ✅ |

---

## 22. `[V1 — shipped]` Evaluation Methodology — [`docs/guides/`](../guides/README.md)

Four practitioner guides covering the full evaluation workflow, on one running example (labeling customer conversations). Their complete YAML configs are validated by `tests/test_docs_drift.py`.

| Guide | What it covers |
|---|---|
| [`01_design_your_test_set.md`](../guides/01_design_your_test_set.md) | Real inputs, unambiguous expected outputs, scoring mode per case, test-set size from the precision needed (a table computed with evalblink's own intervals), 50/30/20 distribution, tag taxonomy, holdout split, contamination risk, stable ids |
| [`02_write_a_testable_prompt.md`](../guides/02_write_a_testable_prompt.md) | Checkable output formats, variable isolation, noise-reducing settings, one change per version, judge criteria, common anti-patterns |
| [`03_read_your_results.md`](../guides/03_read_your_results.md) | Pipeline errors first, scores with their intervals and ties within noise, aggregate vs subgroup scores, sorting failures (wrong answer, format, wrong expected output, ambiguous), parse errors |
| [`04_refine_your_prompt.md`](../guides/04_refine_your_prompt.md) | The run → read → change → compare loop, `advanced-reco` as hypotheses, `compare --detailed`, deciding, when to expand the test set, locking it in CI |

---

## 23. `[V1 — shipped]` Interactive Scaffolding — `evalblink init` (`[V1.1 — planned]` extension)

> **Status:** `evalblink init` shipped in V1. It asks the connection (OpenRouter, a local server, a company gateway), the models, the checks to show and whether to ask an advisor after each run, and writes a commented starter that runs as-is instead of collecting every field at the prompt (the full behaviour is in docs/reference.md, under Commands). V1.1 will extend the starter with pre-structured test case distributions (50/30/20 easy/medium/edge_case) and inline references to the `/docs/skills/` guides.

Shipped behavior:
- Questions, each with a default (Enter accepts it) and an option for scripts: the benchmark name (`My benchmark`); the connection (`openrouter`, `local` with the server and the models it lists, `gateway` with its base URL or `${GATEWAY_URL}`, the key always from `GATEWAY_API_KEY`); the models to compare, comma-separated (trimmed and deduplicated; an empty list or an ID with spaces is asked again); the checks the examples show (at least one of eight, `weighted_match` left out); and `advanced_reco.auto`. The default model is the free `liquid/lfm-3-1.7b:free` (chosen on 2026-12-02, when OpenRouter retired `particle-ai/particle-1:free`, by running the example benchmarks on every free text model outside the judge's vendor, then rerunning the three usable ones: they scored within noise of each other, 43–48 of 58 case runs (29 cases × 2); it is the fastest of the three (median 2.6 s per call) and a full release, its only errors were rate limits, while the preview that scored 48 ran out of tokens twice), or the first free catalog model if OpenRouter has retired it. A model absent from the catalog gets a warning.
- Shows up to five free text models from the catalog, sorted by ID: text in, text-only out, judged from the catalog's `architecture` modalities (a model the catalog gives no modalities for is kept). Below them, a small paid option without free-tier rate limits, `openai/gpt-oss-20b`, with its catalog price, shown only while the catalog lists it and never preselected. If the catalog can't be fetched, `init` warns and continues without suggestions.
- Writes a complete, commented starter (`evalblink/starter.py`): one support-desk scenario, two prompts to compare (`v1` short, `v2` the same plus explicit definitions and output rules), eight short test cases over the checks picked (with a single check, inline, named once as the top-level `evaluation`; clear ones, two tagged `ambiguous` with a comment on why, one tagged `meant_to_fail` with a comment on the fix; one per check past eight), `temperature: 0`, `max_tokens: 2048`, `concurrency: 2` (free models rate-limit bursts), for `llm_judge` the free judge `nvidia/nemotron-3-ultra-550b-a55b:free` (on OpenRouter; the first model elsewhere) with `judge.threshold: 0.70`, an `advanced_reco` block, and for `python` a scorer file next to it. Optional keys (`quality_threshold`, `request_interval`, `max_cost_usd`, `judge.max_tokens`) are present as comments. The file validates and runs as-is; the user replaces the example test cases in an editor. It then prints the next steps for the connection (the variables to set, never their values; a local server to start or a model to pull).
- Output path: the optional positional argument, or `benchmarks/<slug>.yaml`, relative to the current directory (never the install directory); the absolute path is printed after writing using the results-file slug (`benchmarks/benchmark.yaml` for a name with no letters or digits). An existing file is overwritten only after confirmation.
- `--yes` / `-y` asks nothing: the options given, else the defaults (OpenRouter, `My benchmark`, the default model, `exact_match`, no advisor); it exits 1 rather than overwrite an existing file.
- Runs `validate` on the generated config and exits 1 without writing if there are errors; a write failure exits with a clear message.

---

## 24. `[V2 — planned]` Streamlit Dashboard

Visual interface for running benchmarks and sharing results with non-technical stakeholders.

**Planned screens:**
- **Configure** — Upload YAML or build from form. Model selector with live OpenRouter metadata. Cost preview.
- **Run** — Select prompt × model combinations. Dry-run toggle. Progress bar per combination. Live cost counter.
- **Results** — Interactive heatmap (prompts × models). Drill down per cell → individual test case results. Tag breakdown. Export Markdown or PDF.
- **Compare** — Two-run delta view. Highlight improved/regressed cells.
- **History** — List of all runs: name, date, best score, total cost. Search, filter, delete.
- **Models** — Full OpenRouter model table. Filter by provider, context size, price.

### `[V2 — planned]` Multi-turn Conversation Tests

Multi-turn test cases specify the full conversation history and the expected behaviour at each turn:

```yaml
test_cases:
  - id: "multi_001"
    type: "multi_turn"
    tags: ["context_retention", "edge_case"]
    turns:
      - role: "user"
        content: "I can't find my last order."
      - role: "assistant"
        evaluation: "exact_match"
        expected_output: "order_issue"
      - role: "user"
        content: "Actually, I think I was also charged twice."
      - role: "assistant"
        evaluation: "llm_judge"
        criteria: >
          Should acknowledge both the missing order and the billing issue.
          Must not contradict the previous turn.
```

**Why V2 and not V1:** multi-turn test cases are more complex to author — this complexity lands on the user's YAML and increases the learning curve. V1 targets zero-to-benchmark in under 5 minutes.

---

## 25. `[V1.1 — planned]` Subgroup diagnosis in `advanced-reco`

> This section replaces the V3 `evalblink suggest` vision (a command that diagnoses subgroup failures and proposes hypotheses). `evalblink advanced-reco` (§3, shipped) already does most of it: it reads a run's failed cases, has an advisor model name failure patterns and propose general, concrete edits, and leaves the decision to the user. A separate command would duplicate it; what's missing is the *subgroup* part, planned as an extension of `advanced-reco`.

**What `advanced-reco` lacks today:**

- **Tags.** Each case's `tags` are in the run record but never sent to the advisor, and nothing tells it where failures concentrate: it sees up to `max_failures` cases, not that `non_english` fails at 50 % while `billing` passes at 100 %.
- **Signals evalblink can compute itself.** A case that every model × prompt fails is more likely a wrong expected output or an ambiguous case than a prompt problem; a reply whose `completion_tokens` reached `max_tokens` was cut off, so its failure says nothing about the prompt. The advisor can only guess these from a sample.
- **Case selection by group.** `select` balances failures across models × prompts, not across tags, so a large failing group can crowd out a small one.
- **A next step to run.** Recommendations don't say how to check them.

**Planned behaviour (still one command, still one advisor call):**

1. **Diagnose, deterministically, before the call.** Per analysed combo: each tag's failure rate with its number of cases (only tags with enough cases, the 70 % warning rule of the per-tag table), the cases failed by every combo, the replies cut off at `max_tokens`. Pure logic in `reco.py` over the record; no model involved, so the numbers are exact.
2. **Send it with the cases.** The diagnosis goes into the request as its own block; each `<case>` carries its tags; `select` takes failures in turn from each failing tag as well as each combo.
3. **Ask for targeted, general advice.** The advisor groups its failure patterns by subgroup, says which edit targets which group, and keeps the rule against quoting test cases. Suspected test-case problems and cut-off replies are reported as such, not turned into prompt edits.
4. **Print the diagnosis and the next step.** The saved Markdown opens with the diagnosis table; each recommendation ends with the command that tests it (`evalblink run <config> -t non_english`), and the report reminds to compare with `evalblink compare --detailed`.

```
evalblink advanced-reco benchmarks/classification.yaml

DIAGNOSIS — anthropic/claude-sonnet-4.6 / v2 (96.0%, 48/50)
  non_english   2/4 passed   ⚠ below 70%
  edge_case     3/5 passed   ⚠ below 70%
  Failed by every combo: conv_017 (check its expected output)
  Cut off at max_tokens: none

Advice saved to results/<run>.reco-<advisor>.md
  non_english → state that conversations may be in any language and labels stay in English
                test: evalblink run benchmarks/classification.yaml -t non_english
```

**The human stays in the decision loop.** evalblink diagnoses, the advisor hypothesises, the human decides what to test next and writes the new prompt version. `advanced-reco` never edits the config or starts a run on its own. This preserves the core value proposition: understanding *why* one prompt is better, not just optimising a metric.

**Why not a fully autonomous agent:** a fully autonomous agent that generates test cases and optimises against them in the same loop produces overfitting by design — a system that scores well on its own benchmark and fails in production. The human checkpoint between hypothesis and validation is not a limitation; it is the architecture.

---

## 26. Success Metrics

| Metric | V1 Target |
|---|---|
| GitHub stars | 100+ in first month |
| Time to first benchmark | < 5 minutes from `pip install` |
| README clarity | A non-engineer runs the example without help |
| Personal use | Validated on a real production benchmark |

---

*evalblink V7.0 — PRD updated to reflect V1 shipped state. All V1 sections describe the current implementation exactly. Sources: G-Eval (Liu et al., 2023), MT-Bench (Zheng et al., 2024), Judging the Judges (Gu et al., 2025).*
