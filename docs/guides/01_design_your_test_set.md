# 1. Design your test set

Your benchmark can only be as good as its test cases. A prompt that scores 95 % on cases nothing like your real traffic tells you nothing. This guide covers what to put in the test set, how many cases to write, and how to tag them so the results say *where* a prompt breaks.

The example throughout: labeling customer conversations into `billing`, `account`, `order_issue`, `product_question` or `other`.

**The guides:** 1. Design your test set · [2. Write a testable prompt](02_write_a_testable_prompt.md) · [3. Read your results](03_read_your_results.md) · [4. Refine your prompt](04_refine_your_prompt.md)

---

## 1. Start from real inputs

Sample the inputs your prompt will see in production, not the ones you imagine: real conversations are longer, messier, multilingual, full of typos, and about two topics at once.

- **Sample, don't pick.** Take a random sample of recent traffic first (a few weeks, every channel), then add the hard cases you know about. Hand-picked cases drift toward easy, clean ones.
- **Keep sensitive data out.** Run records in `results/` store each test case's inputs (the JSON's `test_cases`), and the cache stores the replies. Use anonymized or synthetic conversations when the data is confidential, keep `results/` and `.evalblink_cache/` out of git, and run on a [local model or your company gateway](../reference.md#local-and-self-hosted-models) when the data must not leave your network.
- **Write synthetic cases from real patterns.** When you can't use real data, write cases that copy its shape: same length, same mix of languages, same ways customers phrase things. A synthetic set of 20 short, polite messages will overrate every prompt.

## 2. Make every expected output unambiguous

A test case is only useful if its right answer is not up for debate.

- **Two people should agree.** Label a sample twice, independently. Where the two labels differ, either the case is ambiguous (drop it, or keep it with a looser check) or the label definitions are unclear (fix the definitions, in your labeling guide *and* in the prompt).
- **One right answer per `exact_match` case.** A conversation about a double charge that also asks for a refund is `billing`, not "billing or order_issue". If two answers are both acceptable, use `contains` / `regex` with an alternation, or an `llm_judge` case with criteria that say so.
- **Cover every label, including the fallback.** Each label needs cases, and `other` needs cases that are tempting but out of scope ("Can I talk to a human?").
- **Pick the scoring mode per case.** A single config can mix them:

| Output | Mode | Expected |
|---|---|---|
| One label from a closed list | `exact_match` | `expected_output: "billing"` (case-insensitive, whole reply) |
| Free text that must mention or avoid something | `contains` / `not_contains` / `regex` | a string, a list (all of them / none of them), or a pattern |
| JSON fields | `json_match` / `json_schema` | the expected values / a JSON Schema |
| Anything a rule can't check (summaries, tone, reasoning) | `llm_judge` | `criteria` (+ an optional `reference`) |
| Your own rule | `python` | `scorer: "scorers.py:my_check"` |

See [Evaluation modes](../reference.md#evaluation-modes) for each one.

## 3. Choose the size from the precision you need

Every score comes with a 95 % interval, computed from the number of test cases. That number decides which differences you can see:

| Test cases | 90 % pass rate reads | A second prompt must reach… to beat it beyond noise |
|---:|---|---|
| 20 | 90 % (70–97) | not possible: even 20/20 is within noise |
| 50 | 90 % (79–96) | 100 % (50/50) |
| 100 | 90 % (83–94) | 98 % |
| 200 | 90 % (85–93) | 95.5 % |
| 400 | 90 % (87–93) | 94 % |

(Computed with evalblink's own Wilson intervals and its unpaired test, both prompts run on the same number of cases. These are planning figures: the test evalblink runs on your results is paired, since both prompts answer the same cases, and it often separates smaller gaps when the two disagree on few cases.)

- **30–50 cases** are enough to find what's broken and to compare prompts that differ a lot.
- **100–200 cases** are what you need to choose between two good prompts, or to set a CI gate you trust.
- **`repeats` don't replace cases.** Running each case 3 times shows which ones are flaky, but the interval stays as wide as the number of test cases allows.

Start small, iterate, and grow the set where the results are unclear ([guide 4](04_refine_your_prompt.md#5-grow-the-test-set-where-it-matters)).

## 4. Spread the difficulty: 50 / 30 / 20

A set of easy cases makes every model look good; a set of edge cases makes every model look bad. Aim for roughly:

- **~50 % easy**: the common, clear-cut cases ("I was charged twice this month.").
- **~30 % medium**: real but less clean: long conversations, two topics where one clearly dominates, indirect wording.
- **~20 % edge cases**: what you know goes wrong: another language, sarcasm, a request that looks like one label but is another, empty or off-topic messages.

Tag each case with its level (`easy`, `medium`, `edge_case`) so the per-tag table shows them apart.

## 5. Tag along a few dimensions

Tags drive the **Quality by tag** table: per-tag pass rate on the best combo, with a warning under 70 % once the tag has 5 test cases. That table is where a 96 % average turns out to hide 50 % on non-English conversations.

- **Use 2–3 dimensions, not a tag cloud.** For example: the expected label (`billing`), the difficulty (`easy` / `medium` / `edge_case`) and a slice that matters to you (`non_english`, `long`, `channel_chat`).
- **Name tags consistently.** `non_english` everywhere, never also `foreign` or `non-english`: each spelling is its own row.
- **Give each tag enough cases.** Below 5–10 cases, a tag's pass rate swings by 10–20 points on one case: treat it as a hint, not a measure.
- **Tags also select cases to run:** `evalblink run bench.yaml -t edge_case` runs only those.

## 6. Keep a holdout, and avoid contamination

If you tune a prompt on every case, its score measures how well you tuned it to those cases, not how it will do on new ones.

- **Hold out 20–30 % of the cases.** Tag every case `dev` or `holdout`. Iterate with `evalblink run bench.yaml -t dev`, and run `-t holdout` only to check a prompt you've settled on. A big gap between the two means you've fitted the dev cases.
- **Don't reuse test cases as prompt examples.** A few-shot example copied from the test set gets that case right for free. Write examples that are *like* your cases, not taken from them.
- **Don't paste test cases into the prompt when you fix it.** The same goes for `advanced-reco`'s suggestions: it is told to keep advice general and cite cases only as evidence; reject any edit that names a specific case.
- **Prefer your own data to public datasets.** Models may have seen public benchmarks during training, so they say less about your task.

## 7. Store it as a file, with stable ids

Past a handful of cases, keep them in a [CSV or JSONL file](../reference.md#test-cases-from-a-csv-or-jsonl-file) next to the YAML. JSONL suits multi-line conversations best:

```json
{"id": "dbl_charge_01", "conversation": "Customer: I was charged twice this month.\nAgent: Let me check.", "expected_output": "billing", "tags": ["billing", "easy", "dev"]}
{"id": "fr_order_03", "conversation": "Client : Je n'ai pas reçu ma commande.", "expected_output": "order_issue", "tags": ["order_issue", "edge_case", "non_english", "holdout"]}
```

```yaml
test_cases:
  file: cases/conversations.jsonl
  evaluation: exact_match
```

- **Give each case a stable, meaningful id** (`dbl_charge_01`, not `1`). `compare --detailed` matches cases across runs by id: renumbering them makes every case look new.
- **Never edit a case in place to change its meaning.** Fix a wrong expected output, yes (and say so when you compare runs); but a different conversation deserves a new id.
- **Check it:** `evalblink validate bench.yaml` catches missing variables, invalid expected outputs and near-miss column names before any call.

## Checklist

- [ ] Cases sampled from real (or realistically synthetic) inputs, no confidential data in the repo
- [ ] Each expected output agreed on by two people, every label covered, `other` included
- [ ] 30–50 cases to start; 100–200 before choosing between close prompts or gating CI
- [ ] ~50 / 30 / 20 easy / medium / edge cases, tagged
- [ ] 2–3 tag dimensions, consistent names, enough cases per tag
- [ ] A `holdout` split you don't iterate on, no test case reused as a prompt example
- [ ] A CSV / JSONL file with stable ids, and `evalblink validate` passes

Next: [2. Write a testable prompt](02_write_a_testable_prompt.md).
