# 3. Read your results

A run gives you a table in the terminal, a Markdown report and a JSON record in `results/`. This guide reads them in the order that avoids the usual mistakes: check the run worked, then the scores and how sure they are, then where they break, then the failed cases themselves.

**The guides:** [1. Design your test set](01_design_your_test_set.md) · [2. Write a testable prompt](02_write_a_testable_prompt.md) · 3. Read your results · [4. Refine your prompt](04_refine_your_prompt.md)

---

## 1. First, did the run work?

Before reading any score, look at the **Errors** column and the last lines of the output.

A *pipeline error* is a case that couldn't be scored: the API call failed after its retries (`API error`), the judge didn't answer or answered something unusable (`judge API error`, `judge error`), or a Python scorer crashed (`scorer error`). It is counted under **Errors** and **left out of the score**: it is not a wrong answer. The end of the run says how many there were:

```
⚠  3 of 300 case(s) hit a pipeline error (API error) and are excluded from scores.
```

- **A few errors** (rate limits, a timeout): rerun the benchmark. Every reply already received comes from the cache; only the failed calls are made again.
- **Many errors on one model:** read the case's error on its progress line (`⚠ API error: …`). Common causes: a free model's rate limit (lower `concurrency`, add `request_interval`), an empty reply from a reasoning model that ran out of tokens (raise `inference.max_tokens`), a model that's gone from the catalog.
- **Judge errors:** usually a judge that ran out of tokens mid-verdict. Raise `judge.max_tokens`, as the error says.

Scores built on very different numbers of scored cases aren't comparable: fix the errors, then read on. The CI gate (the minimum score for your automated checks, `quality_threshold`; here CI means continuous integration, not confidence interval) counts errors as failures, so a broken run never passes.

## 2. Read each score with its interval

```
┃ Model                        ┃ Prompt ┃ Score (95% CI) ┃ Pass/Scored ┃ Errors ┃ … ┃ p50 latency ┃
│ openai/gpt-4o-mini           │ v1     │  87.8% (76–94) │       43/49 │      1 │ … │      0.61 s │
│ anthropic/claude-sonnet-4.6  │ v2     │  96.0% (87–99) │       48/50 │      0 │ … │      1.53 s │
```

- **Score** is the pass rate over the *scored* cases (**Pass/Scored**: 43 of 49, the 50th was an error).
- **The interval** (`76–94`) is the score's 95 % *confidence interval*, its margin of error. It isn't a second score: it comes from the same 43 of 49, and is the range where the true score on cases like yours plausibly is. With 50 cases it spans 10–20 points: that is the precision you have, whatever the decimals say. It depends on how many cases you have:

  | Passed | Score | 95 % interval |
  |---|---|---|
  | 7 of 8 | 87.5 % | 53–98 % |
  | 70 of 80 | 87.5 % | 78–93 % |
  | 700 of 800 | 87.5 % | 85–90 % |

  It says how precise the score is, not whether your test cases are good ones: on easy cases only, the score in production can be well below the range.
- **Within noise**, in the recommendation, lists the combos too close to the best one to call: the gap is small enough to be luck (at 95 %). Treat them as ties. The test is paired: both combos answered the same cases, so it looks at the cases where they disagree. A difference is real when p < 0.05, i.e. chance alone would produce it less than 5 % of the time. With fewer than 80 % of the cases scored on both sides, it falls back to an unpaired test, and says so for the combos it lists as within noise (`compare` marks every such row). For example:

```
Best quality : anthropic/claude-sonnet-4.6 / v2 (96.0%, 95% CI 87–99%)
Within noise : anthropic/claude-sonnet-4.6 / v1 (94.0%), openai/gpt-4o-mini / v2 (90.0%) and 3 more — not distinguishable from the best at 95%; add test cases to separate them.
Best value   : openai/gpt-4o-mini / v1 (87.8% · $0.0008/run)
Fastest      : mistralai/mistral-small-2603 / v2 (p50 0.50 s · 88.0%)
```

Among tied combos, choose on cost (**Best value**) or speed (**Fastest**), or add test cases until one pulls ahead ([guide 1](01_design_your_test_set.md#3-choose-the-size-from-the-precision-you-need) says how many).

When you compare many combos at once, some "real" differences are chance: at 5 % each, about one in 20 comparisons reads real when it isn't. Before you settle on a winner picked among many, confirm it on new cases or a rerun.

- **With `repeats`**, a **Flaky** line counts the cases whose repeats disagree. A flaky case is one the model gets right by luck: read it before trusting its pass.
- **From cache**, under the results table, says how many replies were read from the cache instead of asked again, and what the run really spent. Those replies are as old as their first fetch: to test a model as it is today, run with `--no-cache`.
- **Cost** is per combo for the whole run, judge calls included, cached replies at the cost of their first fetch; **p50 latency** is the median call time. Latency depends on the network and on `concurrency`: compare it within a run, not between a laptop run and a CI run.

## 3. Look past the average: subgroups

A 96 % average can hide 50 % on the cases that matter. The **Quality by tag** table breaks the best combo's score down by tag, and warns under 70 %, from 5 test cases on:

```
│ edge_case   │     5 │     60% │      0 │ ⚠️        │
│ non_english │     4 │     50% │      0 │ few cases │
│ billing     │    12 │    100% │      0 │           │
```

- **Look at the size before the percentage.** 50 % on 4 cases is 2 failures: a lead to follow, not a measure. That is what `few cases` says, in place of the warning. Add cases to a tag before concluding about it.
- **A weak tag is your next prompt change**, or a sign the label definitions are unclear for that kind of input.
- **With `dev` / `holdout` tags**, a dev score well above the holdout one means the prompt fits the dev cases more than the task.
- **For another combo than the best, or a single tag:** rerun a slice from the cache, `evalblink run bench.yaml -m <model> -p <prompt>` or `-t non_english`. The cache makes it free.

### Labels: which ones the model mixes up

When the expected outputs are labels (`exact_match`, or a text field of `json_match` / `weighted_match` rows), a **Labels** table gives each label's precision, recall and F1, and what the model most often gave instead. Under it, **TO FIX FIRST** says what to change, in the order to change it:

```
TO FIX FIRST
1. 1 of 10 replies had no readable `use_case` (not JSON, or the field is missing): fix the output format first; `run -v` shows the replies.
2. Most frequent confusion: "refund" missed while "account" was given (3 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.
3. "billing" is given 5 times and right 2 (precision 40%): say when not to use it.
```

- **Fix the format first.** Replies that are no label (a sentence, `Label: billing`, unreadable JSON) hide every other problem.
- **One confusion, one change.** Low recall on one label and low precision on another usually point at the same pair: two definitions that overlap. Sharpen that boundary, rerun, and `compare --detailed` shows whether those two labels moved.
- **Several labels per case** (several rows for one conversation): the summary line compares the labels per case, expected and given. A model that gives more is over-labeling: ask only for the labels that clearly apply.
- **Macro F1** weighs a rare label as much as a common one: a pass rate of 90 % with a macro F1 of 70 % means a small label is failing.
- **With `weighted_match`**, each case's score shows its three parts in the Markdown report (`use_case 0.80 · percent 0.50 · order 0.50`): a low score is the labels, the percentages or the order.
- As with tags, read the **Cases** column before the percentage. The reference has [every rule](../reference.md#labeling-tasks-precision-recall-and-confusions).

## 4. Read the failed cases themselves

Scores say how often; the failed cases say why. Open `results/<run>.md`: each combo has a table with every case's score, pass / fail and latency. For the replies themselves, rerun with `-v` (cached, so free and instant):

```bash
evalblink run bench.yaml -v -m openai/gpt-4o-mini -p v1 -t edge_case
```

Each case prints what it was checked against (`Expected:`, `Criteria:` or `Scorer:`), the raw reply, and the result. Sort each failure into one of four kinds:

| Kind | Looks like | Fix |
|---|---|---|
| **Wrong answer** | `order_issue` for a double charge | The prompt ([guide 4](04_refine_your_prompt.md)) or the model |
| **Right answer, wrong format** | `Billing.`, `Label: billing`, a label plus an explanation | The prompt's output instructions, or a more tolerant check (`regex`) |
| **Wrong expected output** | The model is right, the test case isn't | Fix the test case, and say so when comparing runs |
| **Ambiguous case** | Two labels are defensible | Clarify the label definitions, or drop the case |

The second kind is worth checking first: format failures are often half the failures, and they are cheap to fix. With JSON modes (`json_match`, `json_schema`, `weighted_match`), a reply that isn't valid JSON scores 0 like any wrong answer, so check whether failures are unparseable replies or wrong values.

**Judged cases:** `-v` shows the judge's raw 1–5 score (`Judge status: fail raw: 3 …`), and the JSON record keeps its reasoning (each case's `reasoning`). Read a few passes as well as failures: if you disagree with the judge, change the criteria before changing the prompt.

## 5. The gate line, and later runs

- **`PASS` / `FAIL`** at the end compares the best combo (or the one in `gate`) with the top-level `quality_threshold`, counting pipeline errors as failures. Without `quality_threshold` there is no gate and the run exits 0.
- **The JSON record** (`results/<run>.json`) has everything: every case, every reply, the inputs, the filters. `evalblink report <run>` rewrites the Markdown from it; `evalblink history` lists every run with its best score, total cost and errors.
- **To see what changed since the last run**, use `evalblink compare` ([guide 4](04_refine_your_prompt.md#3-compare-the-runs)).

## Checklist

- [ ] Pipeline errors fixed or explained before reading scores
- [ ] Each score read with its interval; "within noise" combos treated as ties
- [ ] Per-tag scores checked, with their number of cases
- [ ] Failed cases read and sorted: wrong answer / wrong format / wrong expected output / ambiguous
- [ ] Test cases corrected where the model was right
- [ ] Judge verdicts spot-checked

Next: [4. Refine your prompt](04_refine_your_prompt.md).
