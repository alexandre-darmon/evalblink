# Methodology guides

How to use evalblink well: what to put in a test set, how to write a prompt a rule can check, how to read a run, and how to iterate until a prompt is good enough to ship. The [README](https://github.com/alexandre-darmon/evalblink#readme) covers getting started, and the [reference](../reference.md) covers every key and option.

| Guide | Covers |
|---|---|
| [1. Design your test set](01_design_your_test_set.md) | Real inputs, unambiguous expected outputs, choosing a scoring mode, how many cases for the precision you need, 50/30/20 difficulty, tags, a holdout split, contamination, stable ids |
| [2. Write a testable prompt](02_write_a_testable_prompt.md) | Outputs a rule can check, inputs in variables, settings that add noise, one change per version, judge criteria, anti-patterns |
| [3. Read your results](03_read_your_results.md) | Pipeline errors first, scores with their intervals, ties within noise, per-tag scores, sorting the failed cases |
| [4. Refine your prompt](04_refine_your_prompt.md) | The run → read → change → compare loop, `compare --detailed`, deciding, growing the test set, locking it in CI |

They follow one example, labeling customer conversations, and take about ten minutes each. Read them in order the first time.
