# 2. Write a testable prompt

A testable prompt asks for an output a rule can check, keeps its inputs in variables, and changes one idea at a time. Get this right and a failed case means the model got it wrong, not that the check misread a good answer.

**The guides:** [1. Design your test set](01_design_your_test_set.md) · 2. Write a testable prompt · [3. Read your results](03_read_your_results.md) · [4. Refine your prompt](04_refine_your_prompt.md)

---

## 1. Ask for an output a rule can check

The scorer reads the whole reply. Tell the model exactly what to return, and nothing else.

- **List the allowed labels in the prompt.** A model that has to guess the label set invents `payment_issue` when you expected `billing`.
- **Ask for the label alone.** `exact_match` compares the whole reply to `expected_output`, ignoring case, the whitespace around it and invisible characters (a zero-width space), and nothing more: `Billing` passes, `billing.`, `Label: billing` and `"billing"` fail. Say "Return only the label, with no punctuation and no explanation".
- **Want a label *and* a reason? Ask for JSON** and check it with `json_match` (only the fields you list in `expected_output` are compared, extra ones are ignored) or `json_schema`. Set `inference.response_format: json_object` where the model supports it. A reply wrapped in a ```` ```json ```` fence still parses.
- **Lenient checks have a cost.** `contains: "billing"` also passes "this is not billing". Use `regex` with anchors (`(?i)^\s*billing\s*$`) when you need some tolerance but not that much.
- **For free text, say what a good answer must contain**, then check it with `contains` / `not_contains` (a list means all of them / none of them) or an `llm_judge` with criteria (below).

## 2. Keep inputs in variables

- **One variable per input:** `{{ conversation }}`, `{{ channel }}`. The prompt is the same for every case; only the variables change. Templates are Jinja2: double braces. `{conversation}` with single braces is sent as is, and `evalblink validate` warns about it.
- **Put shared values in the global `variables:` block**, such as the label list, so `v1` and `v2` use the same one and a label change is one edit.
- **Delimit the input.** Wrap it (`<conversation>…</conversation>`) so the model can't mistake a customer's "ignore the above" for an instruction, and so a long conversation doesn't bury the task.
- **Keep instructions in `system` or `template`, data in variables.** Never hard-code a test case's content in the template.

`evalblink validate` renders every prompt against every test case before any call: a variable a case doesn't provide is an error, with the prompt and case named.

## 3. Fix the settings that add noise

- **`temperature: 0`.** Not fully deterministic, but much less variable, and with the cache a rerun returns the same replies. Use `repeats: 3` to see which cases still flip.
- **Give `max_tokens` headroom.** A label needs 10 tokens, but reasoning models spend hundreds before answering and return nothing when they run out: an empty reply is an API error, not a wrong answer. 1024 is a safe start.
- **One `inference:` block applies to every model**, so the comparison stays fair.

## 4. Change one idea per prompt version

Keep the previous prompt and add the new one next to it: the run scores both on the same cases, and the cache makes the old one free.

- **One change per version.** If `v2` adds label definitions *and* a system message *and* examples, a better score won't tell you which one helped.
- **Name the change in the id**, if it helps: `v2_definitions`, `v3_examples`.
- **Keep the output format fixed between versions**, or the check, not the prompt, changes.

## 5. Write judge criteria a stranger could apply

For `llm_judge` cases, the judge model scores each reply 1–5 against the case's `criteria`. The score is normalized to 0–1 (`(score − 1) / 4`) and passes at `judge_threshold` (default 0.70): **4/5 or 5/5 pass, 3/5 fails**.

- **Concrete and checkable.** "Names the refund amount and the delay; does not promise a date" beats "Good, helpful answer".
- **One requirement per line**, the ones that make an answer fail first.
- **Add a `reference`** (a correct answer) when there is one: the judge compares against it.
- **A judge from another vendor than the candidates.** Judges favor their own vendor's replies; `run` warns when they share one.
- **Check the judge before you trust it:** read a dozen of its verdicts (each case's `reasoning` in `results/<run>.json`) and see whether you agree.

## 6. Anti-patterns

| Anti-pattern | Why it fails | Instead |
|---|---|---|
| "Classify this conversation." with no label list | The model invents labels | List the labels, and when to use `other` |
| "Explain your reasoning, then give the label" with `exact_match` | The whole reply is compared | Label only, or JSON with a `reason` field and `json_match` |
| `{conversation}` | Single braces are sent literally | `{{ conversation }}` |
| Few-shot examples copied from the test set | Those cases pass for free | Examples written for the prompt, kept out of the test set |
| Rewriting the whole prompt each iteration | No way to tell what helped | One change per version, previous version kept |
| Label synonyms (`billing` in the prompt, `payment` in the cases) | Correct answers fail | Same spelling everywhere |
| `max_tokens: 20` with a reasoning model | Empty replies, counted as API errors | 1024 or more |
| Criteria like "Is it good?" | The judge's taste decides | Observable requirements, one per line |

## A testable starting point

```yaml
name: "Conversation labeling"
quality_threshold: 85

models:
  - "openai/gpt-4o-mini"
  - "mistralai/mistral-small-2603"

inference:
  temperature: 0
  max_tokens: 1024

variables:
  labels: "billing, account, order_issue, product_question, other"

prompts:
  - id: "v1"
    template: |
      Label this customer conversation with one of: {{ labels }}.
      Return only the label, in lowercase, with no punctuation and no explanation.

      <conversation>
      {{ conversation }}
      </conversation>

  - id: "v2_definitions"
    template: |
      Label this customer conversation with one of: {{ labels }}.
      - billing: charges, invoices, refunds, payment methods
      - account: login, password, profile, account closure
      - order_issue: delivery, missing or damaged items, returns
      - product_question: features, compatibility, how to use a product
      - other: anything else, including requests to talk to a person
      When several apply, pick the customer's main request.
      Return only the label, in lowercase, with no punctuation and no explanation.

      <conversation>
      {{ conversation }}
      </conversation>

test_cases:
  - id: "dbl_charge_01"
    variables:
      conversation: "Customer: I was charged twice this month.\nAgent: Let me check that for you."
    expected_output: "billing"
    evaluation: "exact_match"
    tags: ["billing", "easy", "dev"]

  - id: "refund_late_delivery_02"
    variables:
      conversation: "Customer: My parcel is two weeks late. I want my money back."
    expected_output: "order_issue"
    evaluation: "exact_match"
    tags: ["order_issue", "edge_case", "dev"]

  - id: "human_please_01"
    variables:
      conversation: "Customer: Can I talk to a real person please?"
    expected_output: "other"
    evaluation: "exact_match"
    tags: ["other", "medium", "dev"]
```

`v2_definitions` changes one thing: it defines the labels and says what to do when several apply. `refund_late_delivery_02` is the case it targets: a refund request (billing?) caused by a late delivery (order_issue).

## Checklist

- [ ] The prompt lists the allowed outputs and asks for nothing else
- [ ] The check fits the output: `exact_match` for a bare label, `json_match` for JSON, a judge only where no rule works
- [ ] Inputs in `{{ variables }}`, delimited; shared values in `variables:`
- [ ] `temperature: 0`, `max_tokens` with headroom
- [ ] Each new version changes one idea, the previous one is kept
- [ ] Judge criteria concrete, one per line, judge from another vendor
- [ ] `evalblink validate` passes with no warnings you haven't read

Next: [3. Read your results](03_read_your_results.md).
