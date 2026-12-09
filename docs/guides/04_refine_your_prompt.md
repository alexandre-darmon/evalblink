# 4. Refine your prompt

Prompt work goes in a loop: run, read the failures, change one thing, run again, compare. evalblink's cache makes each turn cheap (unchanged calls aren't made again), and `compare` tells you whether a change helped beyond noise and which cases it moved.

**The guides:** [1. Design your test set](01_design_your_test_set.md) · [2. Write a testable prompt](02_write_a_testable_prompt.md) · [3. Read your results](03_read_your_results.md) · 4. Refine your prompt

---

## The loop

```bash
evalblink run bench.yaml -t dev        # 1. baseline on the dev cases
# 2. read the failures (guide 3), pick one cause, write v2 next to v1
evalblink run bench.yaml -t dev        # 3. v1 comes from the cache, only v2 is called
evalblink compare --detailed           # 4. which cases moved, beyond noise or not
# 5. keep v2, drop it, or grow the test set; then repeat from 2
evalblink run bench.yaml -t holdout    # 6. once settled: check on cases you never tuned on
```

## 1. Form one hypothesis from the failures

From the failures you sorted in [guide 3](03_read_your_results.md#4-read-the-failed-cases-themselves), pick the **most frequent cause**, not the most striking case:

- 6 failures are a label plus an explanation → the output instruction isn't followed.
- 4 failures mix up `billing` and `order_issue` on refund requests → the label boundary is unclear.
- 3 failures are French conversations → the prompt doesn't say the input can be in any language.

Write the hypothesis down ("defining each label will fix the refund cases"), then make the **one** change that tests it. A change that fixes a cause you haven't seen in the failures is a guess.

**Getting a second opinion:** `evalblink advanced-reco` sends the run's failed cases to an advisor model of your choice and returns failure patterns, concrete edits and a revised template per prompt, in `results/<run>.reco-<model>.md`. Treat it as a list of hypotheses: apply one edit at a time, and reject any edit that quotes a test case (it would pass that case without being better). See [Prompt recommendations](../reference.md#prompt-recommendations).

## 2. Add the new version next to the old one

```yaml
prompts:
  - id: "v1"                # keep it: same cases, same run, and free from the cache
    template: |
      …
  - id: "v2_definitions"    # v1 + label definitions, nothing else
    template: |
      …
```

- **Keep the previous version in the config.** Both run on the same cases in the same run, side by side in the table, and the recommendation says whether they are within noise.
- **Change one thing.** Wording, an example, a definition, the system message: one per version. If the model, `temperature` or `max_tokens` also changes, you won't know which change did it.
- **Models are a separate axis.** The run already crosses every model with every prompt: a prompt that only helps one model shows up as such.
- **Reruns cost only the new calls.** Unchanged prompt × model × case calls come from the cache; `--dry-run` shows the worst case before you pay.

## 3. Compare the runs

In one run, the table and the **Within noise** line already compare `v1` with `v2`. Between runs, `compare`:

```bash
evalblink compare                                  # latest run vs the previous one with the same filters
evalblink compare <run_a> <run_b> --detailed       # which test cases changed
```

- **The Quality Δ column** shows each combo's change, `within noise` when it could be chance. The verdict says how many gains or drops are beyond noise: `Run B improves quality on 2/3 shared combo(s). None of these gains is beyond noise (95%).`
- **`--detailed`** lists, per combo, the cases that **regressed** (pass → fail), **improved** (fail → pass), hit a **new error** or **recovered** from one, then a global summary: counts, the **worst-regressed cases** (the ones that regressed in the most combos) and the **net change per tag**.
- **Read the regressions, not only the net.** "+6 improved, −4 regressed" is a different prompt, not a slightly better one: the 4 regressions are what your change broke. A regression concentrated in one tag (`non_english −3`) is a lead for the next version.
- **A combo shown in yellow** had a different number of pipeline errors in each run, so its scores cover different cases: rerun to fill the errors before concluding.
- **Did the test set change?** Fixing a wrong expected output moves the score without any prompt change. Compare prompts within one run, on the same cases, whenever you can.

## 4. Decide

| What you see | Do |
|---|---|
| v2 better beyond noise, few regressions | Keep v2 as the new baseline; drop v1 from the config, or keep it as a reference |
| v2 better but within noise | Not proven: add cases where the two differ, or keep the simpler / cheaper prompt |
| v2 fixes its target cases but regresses others | Read the regressions: refine v2, or the change trades one kind of case for another |
| v2 no better | Drop it, and the hypothesis; try the next most frequent cause |
| Dev score high, holdout clearly lower | You're fitting the dev cases: make the prompt more general, add dev cases like the holdout failures |

## 5. Grow the test set where it matters

The test set isn't fixed: grow it as you learn.

- **When the best combos are within noise** and the choice matters (cost, latency), add cases, about the kind where they disagree. `repeats` won't help: they don't narrow the interval.
- **When a tag has too few cases** to trust its pass rate (under 5–10).
- **When you fix a failure,** add 2–3 new cases of the same kind: if the fix only passes the case it was written for, it doesn't generalize.
- **When dev scores near 100 %:** the set no longer separates prompts. Add harder cases, from production failures if you have them.
- **When production shows a failure the set doesn't cover.** That case belongs in the test set, with a new id.

New cases change the score: compare prompts within one run after adding them, rather than with a run made before.

## 6. Stop, and lock it in

Stop when the prompt meets your bar **on the holdout cases**, and the next changes are all within noise. Then make sure it stays there:

```yaml
quality_threshold: 90                          # CI fails below a 90 % pass rate (errors count as failures)
gate: {model: "openai/gpt-4o-mini", prompt: "v2_definitions"}   # the combo you ship, not the best of the run
```

```bash
cp results/<run>.json benchmarks/baseline.json                    # keep a baseline record
evalblink compare benchmarks/baseline.json --fail-on-regression 2 # in CI: exit 1 on a drop of more than 2 points
```

The [GitHub Action](../reference.md#github-action) runs the benchmark, writes the report into the job summary and runs the regression check. See [CI/CD integration](../reference.md#cicd-integration).

## Checklist

- [ ] One hypothesis per iteration, from the most frequent failure cause
- [ ] One change per new version, the previous version kept in the config
- [ ] Regressions read, not just the net change
- [ ] Within-noise gains treated as unproven
- [ ] Test cases added where the decision was unclear, and after each fix
- [ ] Final prompt checked on the holdout cases
- [ ] `quality_threshold`, `gate` and a baseline with `--fail-on-regression` in CI
