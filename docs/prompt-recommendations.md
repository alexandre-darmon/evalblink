# Prompt recommendations

`evalblink advanced-reco` sends a finished run's failed cases to a model of your choice, the **advisor**, and asks how to improve the prompts. You get, per prompt, the failure patterns, concrete edits and a revised template. Nothing is applied for you: you decide, rerun and `compare`. With `--variants N`, you get N rewritten prompts instead, ready to run as a new benchmark.

- [Set up the advisor](#set-up-the-advisor)
- [The loop: run, ask, apply, compare](#the-loop-run-ask-apply-compare)
- [Prompt variants, ready to run](#prompt-variants-ready-to-run)
- [What the advisor gets, and what you get](#what-the-advisor-gets-and-what-you-get)

## Set up the advisor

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

## The loop: run, ask, apply, compare

```bash
evalblink run bench.yaml                     # 1. a run with some failed cases
evalblink advanced-reco bench.yaml           # 2. the advice on its latest run (or --run <run id>)
# 3. read results/<run>.reco-<advisor>.md; add the revised template you agree with as prompt v2
evalblink run bench.yaml                     # 4. v1 and v2 side by side (v1 comes from the cache, free)
evalblink compare                            # 5. is the gain beyond noise?
```

With `auto: true`, step 2 happens at the end of every `run` that has a failed case: `run` checks the advisor before it starts, prints the path of the recommendations and their cost after the results, and `--dry-run` adds the advisor's worst-case cost to the estimate. A failed advisor call is only a warning: it never changes `run`'s exit code. Each run then pays for one more call, so keep `auto: false` in CI.

## Prompt variants, ready to run

`--variants N` (1 to 5) asks the advisor for N rewrites of one prompt instead of advice, and writes a new benchmark next to the config: the same file, comments and test cases untouched, with the variants added as new prompts.

```bash
evalblink advanced-reco bench.yaml --variants 3      # → bench.variants.yaml (+ results/<run>.variants-<advisor>.md)
evalblink run bench.variants.yaml                    # replies already in the cache are reused; each variant is scored
evalblink compare                                    # checks the prompts both runs share (after `run -m` / `-p`: name both)
```

The new run's results table is where the variants are compared with their base: each score with its 95 % interval, `within noise` when a difference isn't real, and the **Best value** line. `evalblink compare` lists the variants only as new combos (`only in B`): it checks that the prompts both runs share didn't move.

The strategies come in this order: `fix` (minimal general edits for the failure patterns), `concise` (about half the length or less, for production cost; with 2 variants or more it is always one of them), `restructured` (role, rules, output format, definitions), then `alternative` approaches. The base prompt is the run's best among the config's prompts (`--prompt ID` picks another of them); with no failed case, `fix` tightens it instead. No test case is added or changed. The advisor is told never to copy a test case into a prompt, and each variant is checked: one that drops a variable of the base or uses one no test case provides is dropped, and text it shares with a test case (6 words in a row, a code like `STAFF50`, a number like `9.90` or `1,200`) is flagged as a possible leak. The variants were written from these same test cases' results, so a gain on them may not carry over: confirm it on new inputs before shipping, and remember that a difference "within noise" is not a gain. `advanced_reco.variants: 3` does the same without the flag (`--variants 0` then gives the advice), and after every run with `auto: true` (not of a generated file: running it never writes more variants).

## What the advisor gets, and what you get

**Sent:** each prompt's template and system message, its pass rate per model, the global `variables`, your `instructions`, and for each failed case (up to `max_failures`, each value cut at 2,000 characters): its variables, the expected output (or the judge's criteria and reference, or the Python scorer), the reply, and the judge's reasoning. Pipeline errors (API, judge, scorer errors) are counted, never sent: they aren't prompt failures. The advisor is told to fix general causes, cite case ids only as evidence, never copy a test case into a prompt (that would overfit), and say when a failure looks like a model limit or a doubtful expected output.

**Saved** as `results/<run>.reco-<advisor>.md`. An illustrative example, abridged (the advice is in the advisor's own words):

````markdown
# Prompt recommendations — Ticket triage (prompt recommendations)

- **Run ID:** 2026-12-09_075541_ticket-triage-prompt-recommendations
- **Advisor model:** openai/gpt-oss-20b
- **Prompts:** v1
- **Failed cases sent:** 5
- **Advisor call:** 1,980 prompt + 1,450 completion tokens, $0.000412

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

A ready-to-run example: [`examples/advanced_reco.yaml`](../examples/advanced_reco.yaml). Which run is analysed, timeouts and exit codes: [Prompt recommendations](reference.md#prompt-recommendations).
