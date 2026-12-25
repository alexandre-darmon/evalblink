![evalblink: benchmark LLM prompts × models. Quality, cost and latency in one command.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/banner.svg)

[![PyPI version](https://img.shields.io/pypi/v/evalblink)](https://pypi.org/project/evalblink/) [![Python versions](https://img.shields.io/pypi/pyversions/evalblink)](https://pypi.org/project/evalblink/) [![CI](https://img.shields.io/github/actions/workflow/status/alexandre-darmon/evalblink/ci.yml?branch=main&label=CI)](https://github.com/alexandre-darmon/evalblink/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/alexandre-darmon/evalblink/blob/main/LICENSE)

Benchmark LLM prompts and models on your own data: quality, cost and latency, and whether the difference is real.

## Try it now

```bash
uvx evalblink demo          # or: pipx run evalblink demo
```

It replays a real recorded run, two models labeling eight support tickets, as `evalblink run` prints it. No API key, no network call, no file written.

![Output of evalblink demo: a results table of two models with each score's 95% interval, errors, tokens, cost and p50 latency; quality by tag; precision, recall and F1 per label with what to fix first; a recommendation saying the two models are within noise; and a note that eight cases only show large differences.](https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/demo.svg)

<details>
<summary>The same output as text</summary>

```
Replaying a recorded run from 18 December 2026. No API call is made.
                          Ticket triage (prompt recommendations) —
                   2026-12-18_072551_ticket-triage-prompt-recommendations
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━┓
┃                             ┃    Score ┃  Pass/ ┃        ┃   Tokens ┃           ┃     p50 ┃
┃ Model / Prompt              ┃ (95% CI) ┃ Scored ┃ Errors ┃   in/out ┃      Cost ┃ latency ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━┩
│ liquid/lfm-3-1.7b:free / v1 │    85.7% │    6/7 │      1 │ 744/1659 │ $0.000000 │  1.97 s │
│                             │  (49–97) │        │        │          │           │         │
│ openai/gpt-oss-20b / v1     │    87.5% │    7/8 │      0 │ 1267/483 │ $0.000121 │  0.93 s │
│                             │  (53–98) │        │        │          │           │         │
└─────────────────────────────┴──────────┴────────┴────────┴──────────┴───────────┴─────────┘
QUALITY BY TAG — best combo (openai/gpt-oss-20b / v1)
┏━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━┓
┃ Tag         ┃ Cases ┃ Quality ┃ Errors ┃           ┃
┡━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━┩
│ bug         │     3 │     67% │      0 │ few cases │
│ edge_case   │     3 │     67% │      0 │ few cases │
│ account     │     1 │    100% │      0 │           │
│ billing     │     3 │    100% │      0 │           │
│ easy        │     4 │    100% │      0 │           │
│ non_english │     1 │    100% │      0 │           │
│ other       │     1 │    100% │      0 │           │
└─────────────┴───────┴─────────┴────────┴───────────┘
              LABELS — best combo (openai/gpt-oss-20b / v1)
┏━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━┳━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Label   ┃ Cases ┃ Precision ┃ Recall ┃   F1 ┃ Most often given instead ┃
┡━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━╇━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ account │     1 │       50% │   100% │  67% │ —                        │
│ billing │     3 │      100% │   100% │ 100% │ —                        │
│ bug     │     3 │      100% │    67% │  80% │ account (1)              │
│ other   │     1 │      100% │   100% │ 100% │ —                        │
└─────────┴───────┴───────────┴────────┴──────┴──────────────────────────┘
Macro F1 87% · accuracy 88% over 8 case(s), 4 labels.
TO FIX FIRST
1. "bug" is found in 2 of 3 cases (recall 67%): describe it more precisely, or add an example of it
(on 3 case(s): a lead, not a measure).
2. "account" is given 2 times and right 1 (precision 50%): say when not to use it (on 2 case(s): a
lead, not a measure).

RECOMMENDATION
Best quality : openai/gpt-oss-20b / v1 (87.5%, 95% CI 53–98%)
Within noise : liquid/lfm-3-1.7b:free / v1 (85.7%) — not distinguishable from the best at 95%; add
test cases to separate them.
Best value   : liquid/lfm-3-1.7b:free / v1 (85.7% · $0.0000/run)
Fastest      : openai/gpt-oss-20b / v1 (p50 0.93 s · 87.5%)
1 pipeline error(s) excluded from scoring.

⚠  1 of 16 case(s) hit a pipeline error (API error) and are excluded from scores.

8 cases only show large differences. Aim for 50 or more before you decide.

Try it on your data: evalblink init
```

</details>

## How to read the output

In the demo, two models each label eight support tickets.

- **Score (95% CI): how often it is right.** Here 7 of 8 scored cases, or 87.5 %. The range next to it, 53–98 %, is its *confidence interval*, the margin of error: 8 cases are too few to know the true score on tickets like these, but it is plausibly in that range. More test cases make it narrower.
- **Errors: cases that got no score.** The API call failed, or the judge's reply was unusable, so there was no answer to grade. That says nothing about the model's quality, so these cases are left out of the score: one model reads 6 of 7, not 6 of 8. The minimum score you can set for automated checks (`quality_threshold`) does count them as failures.
- **Within noise: too close to call.** 87.5 % against 85.7 % looks like a win, but on 8 cases a gap that small can be luck. evalblink compares the two case by case, and lists here every model and prompt it can't separate from the best one. Add cases, or choose on cost or speed.
- **Cost and p50 latency: the price and the speed.** Cost covers all the calls, the judge's included. p50 latency is the median time of a call. **Best value** and **Fastest** pick from them.
- **Quality by tag: where it is weak.** The best result's score for each tag you gave your cases, so an average can't hide a weak category.
- **Labels: which labels get mixed up.** When the answers are labels: how often each one is right when given (precision), how many of its cases are found (recall), both together (F1), and what was given instead. **To fix first** says what to change in the prompt. Details: [labeling tasks](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#labeling-tasks-precision-recall-and-confusions).

More: [Read your results](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/03_read_your_results.md).

## Your own data

```bash
pipx install evalblink          # or: uv tool install evalblink
evalblink init                  # a few questions; Enter takes the defaults
evalblink run benchmarks/my-benchmark.yaml
evalblink compare               # after a change: the latest run against the previous one
```

evalblink needs Python 3.10 or later. `init` writes a benchmark that runs as-is: two prompts to compare and eight test cases. It asks how you reach the models: OpenRouter (one key for hundreds of models), a local server such as Ollama (no key), or your company's LLM gateway. It then prints what is left to set up.

For OpenRouter, [create a key](https://openrouter.ai/keys) and put `OPENROUTER_API_KEY=…` in a `.env` file where you run evalblink. Keep that file out of git. To call OpenAI or Anthropic with their own keys, write the models as `openai:…` or `anthropic:…`. `init --csv` puts the test cases in a spreadsheet file.

Then make it yours. A benchmark is one YAML file:

```yaml
name: "Ticket triage"
models:
  - "openai/gpt-4o-mini"          # OpenRouter; "ollama:llama3.2" for a local model
  - "mistralai/mistral-small-2603"
prompts:
  - id: "v1"
    template: |
      Label this ticket: billing, bug, account or other. Answer with the label only.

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
```

`evalblink validate` checks it offline. `evalblink run --dry-run` estimates the cost without a key. Each run saves a JSON record and a Markdown report in `results/`. `evalblink compare` shows what changed between two runs, and whether each change is beyond noise.

## Commands

| Command | What it does |
|---|---|
| `evalblink demo` | Replays a recorded run. No API key. |
| `evalblink init` | Writes a starter benchmark from a few questions. |
| `evalblink validate` | Checks a benchmark file. No API call. |
| `evalblink run` | Runs a benchmark. `--dry-run` only estimates its cost. |
| `evalblink compare` | Shows what changed between two runs. |
| `evalblink report` | Rebuilds a run's Markdown report from its JSON. |
| `evalblink history` | Lists past runs. |
| `evalblink advanced-reco` | Asks a model how to improve a prompt, from a run's failed cases. |
| `evalblink models` | Lists OpenRouter's models and prices. |
| `evalblink cache stats` | Shows the size of the reply cache. |
| `evalblink cache clear` | Empties the reply cache, with `--yes`. |

`evalblink <command> --help` lists the options. Examples of each: [all commands](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#commands).

## A real result

[`benchmarks/support-triage/`](https://github.com/alexandre-darmon/evalblink/blob/main/benchmarks/support-triage/README.md): five models sort 120 public bank messages into 8 intents, from label names alone or with definitions. 1,200 calls, $0.16, on 24 December 2026.

- **Eight of ten model and prompt pairs are too close to call**, from 90.8 % to 94.2 %.
- **Price didn't buy quality here.** `anthropic/claude-haiku-5.5` ($0.0034 for all 120) and `openai/gpt-5.6-terra` ($0.0707) both reached 93.3 %, each with its better prompt.
- **The prompt with definitions moved one model beyond noise**: `google/gemini-3.1-flash-lite`, from 85.8 % to 93.3 %.

[Full report](https://github.com/alexandre-darmon/evalblink/blob/main/benchmarks/support-triage/result.md), [nine more models](https://github.com/alexandre-darmon/evalblink/blob/main/benchmarks/support-triage/README.md#six-more-models), [limits](https://github.com/alexandre-darmon/evalblink/blob/main/benchmarks/support-triage/README.md#the-result).

## Why evalblink

- **It says when a difference is real.** Every score has a 95 % Wilson interval, and a paired test on the shared test cases says which combos are within noise of the best.
- **Quality, cost and latency together.** Each model × prompt gets its pass rate, its cost (judge calls included) and its p50 and p95 latency. `--dry-run` estimates the bill first.
- **Any model.** OpenRouter with one key, the OpenAI and Anthropic APIs, local servers (Ollama, LM Studio, llama.cpp, vLLM) and company gateways, in one table. With local or gateway models only, nothing goes to openrouter.ai.
- **Label metrics.** For classification tasks: precision, recall and F1 per label, a confusion matrix, and what to fix first.
- **Offline cache.** Every reply is cached locally. A rerun is reproducible and only pays for new calls.
- **Built for continuous integration.** Exit codes, a minimum score to pass, a regression check against a kept baseline, and a GitHub Action.

## Go further

- [Generate a benchmark from your tests](https://github.com/alexandre-darmon/evalblink/blob/main/docs/config-prompt.md): a prompt for your AI assistant.
- [Configuration](https://github.com/alexandre-darmon/evalblink/blob/main/docs/configuration.md): every key in one annotated file, environment variables, test cases from CSV or JSONL, evaluation modes, thresholds.
- [Connections](https://github.com/alexandre-darmon/evalblink/blob/main/docs/connections.md): OpenRouter, vendor APIs, local models, company gateways.
- [Prompt recommendations](https://github.com/alexandre-darmon/evalblink/blob/main/docs/prompt-recommendations.md): an advisor model reads the failed cases and proposes prompt edits, or variants ready to run.
- [Recipes](https://github.com/alexandre-darmon/evalblink/blob/main/docs/recipes.md): common settings, cost estimates, comparing runs, continuous integration.
- [Troubleshooting](https://github.com/alexandre-darmon/evalblink/blob/main/docs/troubleshooting.md): common errors and fixes.
- [Reference](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md): every key, check, mode, command and exit code.
- [Methodology guides](https://github.com/alexandre-darmon/evalblink/blob/main/docs/guides/README.md): design a test set, write a testable prompt, read results, refine a prompt.
- [Examples](https://github.com/alexandre-darmon/evalblink/blob/main/examples/README.md): ready-to-run configs, by setup, topic, scoring mode and setting.
- [GitHub Action](https://github.com/alexandre-darmon/evalblink/blob/main/docs/reference.md#cicd-integration): the minimum score and the regression check in your workflows.
- [Other tools](https://github.com/alexandre-darmon/evalblink/blob/main/docs/other-tools.md): when promptfoo, DeepEval or another tool fits better.
- [Changelog](https://github.com/alexandre-darmon/evalblink/blob/main/CHANGELOG.md).

## Contributing and license

Ask questions in [Discussions](https://github.com/alexandre-darmon/evalblink/discussions). Report bugs and request features with the [issue forms](https://github.com/alexandre-darmon/evalblink/issues/new/choose). [CONTRIBUTING.md](https://github.com/alexandre-darmon/evalblink/blob/main/CONTRIBUTING.md) covers setup, tests and docs. Report a vulnerability privately, as [SECURITY.md](https://github.com/alexandre-darmon/evalblink/blob/main/SECURITY.md) explains, never in a public issue.

evalblink is released under the [MIT license](https://github.com/alexandre-darmon/evalblink/blob/main/LICENSE).
