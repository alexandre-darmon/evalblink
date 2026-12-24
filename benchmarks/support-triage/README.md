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

The cost is for the 120 messages.

- **Seven combos can't be told apart from the best**, `labels` with `mistral-5-flash`. Only `labels` with `gemini-3.1-flash-lite` and with `gpt-5.6-terra` are behind it beyond noise.
- **The gain from `definitions` is a lead, not a proof.** Five models were tested, and with five tests one p-value of 0.012 is weaker evidence than it looks.
- **Part of the errors come from the labels.** Two messages failed in all ten combos: "I am waiting for my card to arrive." and "my card was not in the mail again can you advise?" are published as `card_delivery_estimate`, and every model answered `card_arrival`.
- **One run, one day.** Each message was sent once per combo, and hosted models change.

## Source and license

The messages and labels are a sample of **Banking77**, by PolyAI, from [PolyAI-LDN/task-specific-datasets](https://github.com/PolyAI-LDN/task-specific-datasets) (`banking_data/test.csv`), under the [Creative Commons Attribution 4.0 license](https://creativecommons.org/licenses/by/4.0/). It was published with:

> Iñigo Casanueva, Tadas Temčinas, Daniela Gerz, Matthew Henderson and Ivan Vulić. *Efficient Intent Detection with Dual Sentence Encoders.* 2020. [arXiv:2003.04807](https://arxiv.org/abs/2003.04807)

Changes: 120 of the 3,080 test messages were kept, and the `id` and `tags` columns were added. `cases.csv` stays under that license; the rest of this folder is under evalblink's MIT license.

To rebuild `cases.csv`, download `test.csv` from that repository and run:

```bash
python benchmarks/support-triage/make_cases.py path/to/test.csv
```
