# Support triage

120 messages from bank customers, each to be sorted into one of 8 intents. Two prompts, five models, scored by `exact_match`: the reply must be the label and nothing else.

```bash
evalblink run benchmarks/support-triage/benchmark.yaml --dry-run   # what it would cost
evalblink run benchmarks/support-triage/benchmark.yaml
```

## The test cases

`cases.csv` holds 15 messages for each intent. The intents come in four pairs that are easy to mix up, and the pair is each case's tag:

| Tag | Intents |
|---|---|
| `delivery` | `card_arrival`, `card_delivery_estimate` |
| `card_security` | `lost_or_stolen_card`, `compromised_card` |
| `unexpected_payment` | `card_payment_not_recognised`, `transaction_charged_twice` |
| `refund` | `request_refund`, `Refund_not_showing_up` |

- **Nobody picked the messages.** `make_cases.py` draws them at random, with a fixed seed. An id such as `row_0282` is the message's position in the original `test.csv`, header not counted.
- **The labels are the published ones, unchanged**, including the debatable ones: "I am waiting for my card to arrive." is a `card_delivery_estimate`. Don't expect 100 %.
- **The dataset is public**, so a model may have seen these messages in training. Read the scores as a comparison between prompts and models, not as what they would score on your own messages.

## The prompts

`labels` gives the label names alone. `definitions` adds one line on what each label means, and a rule for messages that fit two labels. Both were written before any model ran.

## The result

Run on 24 December 2026, through OpenRouter: 1,200 calls, no errors, $0.16 in total. [`result.md`](result.md) is evalblink's report of that run, unedited.

| Model | `labels` | `definitions` | Is the change real? |
|---|---|---|---|
| `mistralai/mistral-5-flash` | 94.2 % · $0.0051 | 90.8 % · $0.0069 | within noise (p = 0.34) |
| `anthropic/claude-haiku-5.5` | 93.3 % · $0.0034 | 90.8 % · $0.0054 | within noise (p = 0.45) |
| `openai/gpt-5.6-luna` | 92.5 % · $0.0078 | 92.5 % · $0.0090 | no change |
| `openai/gpt-5.6-terra` | 86.7 % · $0.0410 | 93.3 % · $0.0707 | within noise (p = 0.057) |
| `google/gemini-3.1-flash-lite` | 85.8 % · $0.0039 | 93.3 % · $0.0078 | beyond noise (p = 0.012) |

The cost is for the 120 messages. [Six more models](#six-more-models), then [newer versions of three of these](#newer-versions-of-three-models), ran with `labels` only.

- **Seven combos can't be told apart from the best**, `labels` with `mistral-5-flash`. Only `labels` with `gemini-3.1-flash-lite` and with `gpt-5.6-terra` are behind it beyond noise.
- **The gain from `definitions` is a lead, not a proof.** Five models were tested, and with five tests one p-value of 0.012 is weaker evidence than it looks.
- **Part of the errors come from the labels.** Two messages failed in all ten combos, and with the six models below: "I am waiting for my card to arrive." and "my card was not in the mail again can you advise?" are published as `card_delivery_estimate`, and every model answered `card_arrival`.
- **One run, one day.** Each message was sent once per combo, and hosted models change.

## Six more models

[`more-models.yaml`](more-models.yaml) runs the same 120 messages, the same `labels` prompt and the same settings on six models whose weights are published. Run on 24 December 2026, after the first run: 720 calls, one without an answer, $0.03 in total. All eleven models with `labels`:

| Model | Correct | Cost | Behind the best? |
|---|---|---|---|
| `mistralai/mistral-5-flash` | 113 · 94.2 % | $0.0051 | the best |
| `anthropic/claude-haiku-5.5` | 112 · 93.3 % | $0.0034 | within noise (p = 1.0) |
| `openai/gpt-5.6-luna` | 111 · 92.5 % | $0.0078 | within noise (p = 0.73) |
| `openai/gpt-oss-120b` (new) | 110 · 91.7 % | $0.0054 | within noise (p = 0.51) |
| `google/gemma-4-31b-it` (new) | 105 · 87.5 % | $0.0020 | beyond noise (p = 0.021) |
| `z-ai/glm-5.3-flash` (new) | 105 · 87.5 % | $0.0052 | beyond noise (p = 0.008) |
| `qwen/qwen4-35b-a3b` (new) | 104 · 86.7 % | $0.0040 | beyond noise (p = 0.012) |
| `openai/gpt-5.6-terra` | 104 · 86.7 % | $0.0410 | beyond noise (p = 0.035) |
| `google/gemini-3.1-flash-lite` | 103 · 85.8 % | $0.0039 | beyond noise (p = 0.002) |
| `deepseek/deepseek-v4.1-flash` (new) | 102 · 85.0 % | $0.0080 | beyond noise (p = 0.002) |
| `minimax/minimax-m3.1-flash` (new) | 93 · 77.5 % | $0.0063 | beyond noise (p < 0.001) |

- **Four models are too close to call**, from 91.7 % to 94.2 %.
- **Half of MiniMax's errors are a spelling slip.** 13 of its 27 wrong replies are `Refund_not_showingup`, the right label without one underscore. `exact_match` fails them, as code that reads the label would. Counted as correct, they give 106 of 120 (88.3 %), within noise of the best (p = 0.065). No other model did this.
- **DeepSeek left one message unanswered**: it used its 2,048 tokens before replying. The table counts it as wrong; evalblink's report leaves it out of the score (102 of 119, 85.7 %).
- **Ten comparisons with the best** make a p-value just under 0.05 weaker evidence than it looks.
- **Only `labels` was tried on the six new models.** `definitions` changed the order of the first five, and could change this one.

The reports are unedited: [`result-more-models.md`](result-more-models.md) for five of the models, [`result-minimax.md`](result-minimax.md) for MiniMax, which ran on its own a minute later.

## Newer versions of three models

The first run used two OpenAI models and one Google model that already had a newer version. [`newer-versions.yaml`](newer-versions.yaml) runs those versions with the same messages, the same `labels` prompt and the same settings. Run on 25 December 2026: 360 calls, no errors, $0.04 in total.

| Earlier version | Newer version | Is the change real? |
|---|---|---|
| `openai/gpt-5.6-luna`: 111 · 92.5 % · $0.0078 | `openai/gpt-6-luna`: 108 · 90.0 % · $0.0039 | within noise (p = 0.55) |
| `openai/gpt-5.6-terra`: 104 · 86.7 % · $0.0410 | `openai/gpt-6.1-terra`: 112 · 93.3 % · $0.0318 | beyond noise (p = 0.039) |
| `google/gemini-3.1-flash-lite`: 103 · 85.8 % · $0.0039 | `google/gemini-3.5-flash-lite`: 101 · 84.2 % · $0.0051 | within noise (p = 0.73) |

- **`mistral-5-flash` stays first**, with 113, but `gpt-6.1-terra` is one message behind it (p = 1.0), at 6 times its cost.
- **Five of the eleven current models are too close to call**: `mistral-5-flash`, `claude-haiku-5.5`, `gpt-6.1-terra`, `gpt-oss-120b` and `gpt-6-luna` (p = 0.27). `gemini-3.5-flash-lite` is behind the best beyond noise (p = 0.002).
- **These runs weren't all made on the same day**, and hosted models change.

evalblink's report, unedited: [`result-newer-versions.md`](result-newer-versions.md).

## Source and license

The messages and labels are a sample of **Banking77**, by PolyAI, from [PolyAI-LDN/task-specific-datasets](https://github.com/PolyAI-LDN/task-specific-datasets) (`banking_data/test.csv`), under the [Creative Commons Attribution 4.0 license](https://creativecommons.org/licenses/by/4.0/). It was published with:

> Iñigo Casanueva, Tadas Temčinas, Daniela Gerz, Matthew Henderson and Ivan Vulić. *Efficient Intent Detection with Dual Sentence Encoders.* 2020. [arXiv:2003.04807](https://arxiv.org/abs/2003.04807)

Changes: 120 of the 3,080 test messages were kept, and the `id` and `tags` columns were added. `cases.csv` stays under that license; the rest of this folder is under evalblink's MIT license.

To rebuild `cases.csv`, download `test.csv` from that repository and run:

```bash
python benchmarks/support-triage/make_cases.py path/to/test.csv
```
