# Recipes

Settings for common situations. Each goes in the benchmark YAML unless said otherwise.

| You want to | Set |
|---|---|
| Use a reasoning model (`gpt-oss`, `qwen3`, `gemma4`, `nemotron`…) | `inference.max_tokens: 2048` or more: the thinking comes out of the same budget, and a reply that runs out comes back empty |
| Stay within free-tier rate limits | `concurrency: 1` and `request_interval: 5`; free models also fail more: add `openai/gpt-oss-20b` as a paid reference |
| Reproduce a run exactly | `temperature: 0` (the default) and keep `.evalblink_cache/`: a rerun of unchanged prompts is read from the cache, free |
| Measure fresh (latency, a model update) | `evalblink run bench.yaml --no-cache` |
| Know if a model is stable | `repeats: 3`: the report lists the cases whose answers flip |
| Get JSON back and check it | `inference.response_format: json_object` and `evaluation: json_match` (values) or `json_schema` (shape) |
| Accept a label inside a sentence | `evaluation: contains` instead of `exact_match` (but `exact_match` tells you the model can't keep the format) |
| Grade open-ended answers | `evaluation: llm_judge`, `criteria:` per case, a `judge: {model: …}` from another vendor than the candidates |
| Use one scorer for every case | `evaluation: exact_match` at the top level; a case can still set its own. If the file has an `evaluation:` block with `judge_model`, [move it to `judge:`](reference.md#default-scorer) first |
| Gate CI on the model you ship, not the best one | `gate: {model: "openai/gpt-4o-mini", prompt: "v2"}` with `quality_threshold` |
| Cap spending | `max_cost_usd: 2.00`, and `evalblink run bench.yaml --dry-run` before each run |
| Iterate on a slice | `evalblink run bench.yaml -m <model> -p v2 -t edge_case -n 10` |
| Keep confidential data in-house | every model, the judge and the advisor on a gateway (`custom:…`) or local (`ollama:…`): nothing goes to openrouter.ai |
| Run a long benchmark on a laptop | Nothing: `run` keeps the machine from idle-sleeping until it ends (`--no-keep-awake` or `keep_awake: false` to allow it). Closing the lid still sleeps it, so keep it open and plugged in |
| Separate two prompts that score alike | more test cases: the 95 % interval narrows with their number, not with repeats |

Every key: [configuration reference](reference.md#configuration-reference). Complete configs, one per setup: [`examples/`](../examples/README.md).
