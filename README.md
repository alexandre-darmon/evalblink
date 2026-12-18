# evalblink

![evalblink: benchmark LLM prompts × models. Quality, cost and latency in one command.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/banner.svg)

[![PyPI version](https://img.shields.io/pypi/v/evalblink)](https://pypi.org/project/evalblink/)
[![Python versions](https://img.shields.io/pypi/pyversions/evalblink)](https://pypi.org/project/evalblink/)
[![CI](https://github.com/alexandre-darmon/evalblink/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/alexandre-darmon/evalblink/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/alexandre-darmon/evalblink/blob/main/LICENSE)

**Which model and which prompt work best on your own data, and for how much?** Describe your test cases in a YAML file, run one command, and compare quality, cost and latency, with the confidence interval that tells you whether a difference is real.

```bash
pipx install evalblink          # or: uv tool install evalblink / pip install evalblink
evalblink init                  # a few questions → a ready benchmark, and how to set your API key
evalblink run                   # results in the terminal, as Markdown and as JSON
```

![Results of evalblink run: a progress line per case, a table of six model and prompt combinations with score and 95% interval, pass count, errors, tokens, cost and p50 latency, quality by tag, precision and recall per label, a recommendation with the combos within noise and the fastest one, and a PASS verdict.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/run-output.svg)

[Quickstart](https://github.com/alexandre-darmon/evalblink#quickstart) · [Examples](https://github.com/alexandre-darmon/evalblink#examples) · [Scoring](https://github.com/alexandre-darmon/evalblink#scoring) · [Models](https://github.com/alexandre-darmon/evalblink#models) · [Commands](https://github.com/alexandre-darmon/evalblink#commands) · [CI/CD](https://github.com/alexandre-darmon/evalblink#cicd) · [Documentation](https://github.com/alexandre-darmon/evalblink#documentation)

## Why evalblink

- **Your data, not public benchmarks.** Public benchmarks leak into training data. Your prompts, inputs and labels don't.
- **Any model, side by side.** OpenRouter, OpenAI, Anthropic, models on your machine and your company's LLM gateway, in one table. Not owned by a vendor you're evaluating.
- **Honest numbers.** Every score has a 95 % interval, and combos that can't be told apart are marked *within noise*: 2 points on 50 cases isn't a winner.
- **Costs under control.** Judge calls are counted, a dry run estimates the bill before you spend a cent, and a local cache makes reruns free.
- **Your data can stay in-house.** With local or gateway models only, nothing goes to openrouter.ai.
- **Ready for CI.** Exit codes, a quality gate, a regression check and a GitHub Action.

## Quickstart

You need Python 3.10+ and, for hosted models, an [OpenRouter key](https://openrouter.ai/keys) (it has free models).

```bash
export OPENROUTER_API_KEY=your_key_here      # or put it in a .env file
```

`evalblink init` writes a first benchmark for you. Or write your own:

```yaml
# my_benchmark.yaml
name: "Ticket triage"

models:
  - "openai/gpt-4o-mini"
  - "mistralai/mistral-small-2603"

inference:
  max_tokens: 1024            # reasoning models think in this budget

evaluation:
  judge_model: "google/gemini-2.5-flash-lite"   # grades the llm_judge cases

prompts:
  - id: "v1"
    template: "Label this ticket: billing, bug or account. Ticket: {{ ticket }}"
  - id: "v2"
    template: |
      Label this ticket with one of: billing, bug, account.
      Answer with the label only, in lowercase.

      Ticket: {{ ticket }}

test_cases:
  - id: "double_charge"
    variables: {ticket: "I was charged twice this month."}
    evaluation: exact_match
    expected_output: "billing"
  - id: "freeze_and_silence"
    variables: {ticket: "The app freezes on export and nobody answered my emails."}
    evaluation: llm_judge
    criteria: "The reply is the label bug: the freeze is what needs fixing. Anything else fails."
```

```bash
evalblink validate my_benchmark.yaml         # finds mistakes, no API call
evalblink run my_benchmark.yaml --dry-run    # estimates the cost, no key needed
evalblink run my_benchmark.yaml
```

How to read the results:

- **Score (95% CI)** is the pass rate, and the range it would plausibly take on other cases like yours.
- **Errors** are cases that couldn't be scored: a failed API call, an unreadable judge reply. They are left out of the score, but the CI gate counts them as failures.
- **Within noise** lists the combos that tie with the best: choose on cost or speed, or add test cases.
- **Quality by tag** shows where the best combo breaks. A 96 % average can hide 50 % on non-English messages.
- **Labels**, when the expected outputs are labels: precision, recall and F1 per label, what it is most often mistaken for, and a **To fix first** list of what to change in the prompt. Details: [labeling tasks](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#labeling-tasks-precision-recall-and-confusions).

## Examples

Copy the closest one and change the models, prompts and test cases. Each is a complete, commented file.

| You want to | Start from |
|---|---|
| Compare hosted models through OpenRouter | [`openrouter.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/openrouter.yaml) |
| Run for $0 on free models | [`free_models.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/free_models.yaml) |
| Call OpenAI or Anthropic with your own key | [`vendors.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/vendors.yaml) |
| Use models on your machine | [`local.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/local.yaml) |
| Use your company's LLM gateway | [`company_gateway.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/company_gateway.yaml), [`gateway_auth.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/gateway_auth.yaml) |
| Compare local and hosted models | [`mixed.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/mixed.yaml) |
| Keep test cases in a spreadsheet | [`test_cases_file.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/test_cases_file.yaml) |
| Check JSON replies, set request parameters | [`json_output.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/json_output.yaml) |
| Grade open-ended replies with a judge | [`llm_judge.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/llm_judge.yaml) |
| Fail a build when quality drops | [`ci_gate.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/ci_gate.yaml) |
| Get advice on a prompt, or new variants of it | [`advanced_reco.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/advanced_reco.yaml), [`prompt_variants.yaml`](https://github.com/alexandre-darmon/evalblink/blob/main/examples/prompt_variants.yaml) |

[All examples, by setup, scoring mode and setting](https://github.com/alexandre-darmon/evalblink/blob/main/examples/README.md) · [Every key in one annotated file](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#configuration-reference)

## Scoring

Each test case picks its check with `evaluation:`, and one benchmark can mix them. Only `llm_judge` makes an extra model call.

| Mode | Passes when |
|---|---|
| `exact_match` | the reply is the expected label (case and surrounding spaces ignored) |
| `contains` / `not_contains` | every / none of the expected texts appears in the reply |
| `regex` | a Python regular expression matches the reply |
| `json_match` | the reply's JSON has the expected values |
| `json_schema` | the reply's JSON satisfies a JSON Schema |
| `python` | your own function says so |
| `llm_judge` | a judge model scores the reply high enough against your `criteria` |
| `weighted_match` | a JSON list of labels, shares and ranks is close enough to the expected one |

Options and edge cases: [evaluation modes](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#evaluation-modes). To know whether a model is stable, `repeats: 3` runs each case three times and reports the ones whose answer flips: [statistics](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#statistics-intervals-noise-and-repeats).

## Models

The prefix says where a model runs. All of them work in one run, as candidates or as the judge.

| Where | Write | You need |
|---|---|---|
| [OpenRouter](https://openrouter.ai) | `openai/gpt-4o-mini` | `OPENROUTER_API_KEY` |
| [OpenAI, Anthropic](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#vendor-apis) | `openai:gpt-5.4-mini`, `anthropic:claude-haiku-5-5` | `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` |
| [Your machine](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#local-and-self-hosted-models) | `ollama:llama3.2`, or `lmstudio:`, `llamacpp:`, `vllm:` | the server running, no key |
| [Your gateway](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#company-llm-gateways), or any OpenAI-compatible server | `custom:mistral-large` | a `providers:` entry |

`openai:` and `anthropic:` need a version above 0.2.3. A gateway is declared once, and the YAML never holds a secret:

```yaml
providers:
  custom:                              # any name
    base_url: "${CUSTOM_URL}"          # read from the environment or .env
    api_key_env: CUSTOM_API_KEY        # the variable's name, never the key
    pricing:                           # optional, USD per million tokens
      "*": {input: 1.00, output: 4.00}
```

## Commands

| Command | What it does |
|---|---|
| `evalblink init` | Writes a benchmark for your setup (`--csv`: with its test cases in a spreadsheet) |
| `evalblink validate FILE` | Checks a benchmark offline, with a suggestion for each typo |
| `evalblink run FILE` | Runs it. `--dry-run` estimates the cost, `--limit 5` runs the first 5 cases, `-m` / `-p` / `-t` pick models, prompts, tags |
| `evalblink compare` | Compares the last two runs: quality, cost and latency. `--detailed` shows each case (and label) that changed |
| `evalblink advanced-reco FILE` | Asks a model you choose how to fix the prompt from its failed cases. `--variants 3` writes three new prompts, ready to test |
| `evalblink history`, `report`, `models`, `cache` | Past runs, the Markdown report again, OpenRouter's models and prices, the local cache |

![Output of evalblink compare: quality, cost and p50 latency changes per model and prompt between two runs; both quality gains are flagged within noise.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/compare.svg)

Every option: `evalblink COMMAND -h`, or the [command reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#commands).

## CI/CD

```yaml
# .github/workflows/llm-eval.yml
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: alexandre-darmon/evalblink@v0.2.3
        with:
          config: benchmarks/my-benchmark.yaml
          openrouter-api-key: ${{ secrets.OPENROUTER_API_KEY }}
          baseline: benchmarks/baseline.json   # optional: a run you kept, to catch regressions
```

The report goes to the job summary, and the job fails below your `quality_threshold` or on a regression. In any other CI, use the exit code of `evalblink run`. Details: [CI/CD integration](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#cicd-integration).

## Documentation

- **[Guides](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/README.md):** [design your test set](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/01_design_your_test_set.md), [write a testable prompt](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/02_write_a_testable_prompt.md), [read your results](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/03_read_your_results.md), [refine your prompt](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/04_refine_your_prompt.md)
- **[Recipes](https://github.com/alexandre-darmon/evalblink/blob/main/docs/recipes.md):** settings for common situations
- **[Troubleshooting](https://github.com/alexandre-darmon/evalblink/blob/main/docs/troubleshooting.md):** error messages and what to do
- **[Reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md):** every key, command, file and exit code, and the [limitations](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#limitations)
- **[Changelog](https://github.com/alexandre-darmon/evalblink/blob/main/CHANGELOG.md)**

## Roadmap

Planned, not available yet:

- **Test your own application:** an HTTP endpoint or a command as the "model", for a RAG pipeline or an agent
- **`evalblink calibrate`:** check the judge's scores against human labels
- **Pairwise judge:** compare two replies, with the order swapped to detect ties
- **Subgroup diagnosis** in `advanced-reco`: find where failures concentrate, then advise per group
- **Later:** a web dashboard, and multi-turn conversations

## Contributing

Bug reports, ideas and pull requests are welcome: [open an issue](https://github.com/alexandre-darmon/evalblink/issues/new/choose), or read [CONTRIBUTING.md](https://github.com/alexandre-darmon/evalblink/blob/main/CONTRIBUTING.md) to set up the project (the tests run offline, without a key). To report a vulnerability, see [SECURITY.md](https://github.com/alexandre-darmon/evalblink/blob/main/SECURITY.md).

## License

[MIT](https://github.com/alexandre-darmon/evalblink/blob/main/LICENSE)
