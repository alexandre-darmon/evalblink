# Examples

One benchmark per way of running evalblink. They all label the same support tickets (`billing`, `bug`, `account`, `other`), so you can see what changes from one setup to the next. Copy the closest one and change the models, prompts and test cases.

| File | Where the models run | You need | Run it |
|---|---|---|---|
| [`openrouter.yaml`](openrouter.yaml) | OpenRouter (hosted) | `OPENROUTER_API_KEY` | `evalblink run examples/openrouter.yaml` |
| [`vendors.yaml`](vendors.yaml) | OpenAI, Anthropic, Google and Mistral, called directly | each vendor's key | `evalblink run examples/vendors.yaml` |
| [`local.yaml`](local.yaml) | Your machine (Ollama; LM Studio, llama.cpp and vLLM in comments) | `ollama pull qwen3:4b`, no key | `evalblink run examples/local.yaml` |
| [`company_gateway.yaml`](company_gateway.yaml) | A company gateway (LiteLLM, an internal "LLM as a service", Azure OpenAI behind a proxy) | `CUSTOM_URL` and `CUSTOM_API_KEY` | `evalblink run examples/company_gateway.yaml` |
| [`mixed.yaml`](mixed.yaml) | OpenRouter and your machine in one table | both of the above | `evalblink run examples/mixed.yaml` |
| [`advanced_reco.yaml`](advanced_reco.yaml) | OpenRouter, with an advisor that reads the failed cases | `OPENROUTER_API_KEY` | `evalblink run examples/advanced_reco.yaml`, then `evalblink advanced-reco examples/advanced_reco.yaml` |

Each file shows more than its setup:

- **`openrouter.yaml`:** two prompts, `exact_match`, `contains` and `llm_judge` cases, tags, `repeats`, a CI gate on one model and a cost budget.
- **`vendors.yaml`:** one model per vendor, each with its own key, and how to set a price.
- **`local.yaml`:** the four built-in local servers, and how to move one or add a server under `providers:`.
- **`company_gateway.yaml`:** every gateway setting: the key header and prefix, extra headers, `${VAR}`, CA bundle, timeout, concurrency, request parameters, and a judge through the gateway.
- **`mixed.yaml`:** a local model next to hosted ones, and how the model order decides which results come first.
- **`advanced_reco.yaml`:** every `advanced_reco` setting, an advisor on OpenRouter, a gateway or your machine, and a deliberately vague prompt with tricky cases (mixed topics, French) so the advisor has failures to explain.

## Before a run

```bash
pipx install evalblink                          # or: pip install evalblink
cp .env.example .env                            # then fill in the keys the example needs
evalblink validate examples/openrouter.yaml     # offline: catches config mistakes, no call made
evalblink run examples/openrouter.yaml --dry-run  # the estimated cost, no completion call
```

Variables come from the environment or from a `.env` file in the current folder or a parent; a variable already set in the environment wins. The YAML files hold no secret: `api_key_env` and `${VAR}` name variables, never values.

## After a run

Each run writes `results/<timestamp>_<name>.json` and `.md`. Then:

```bash
evalblink compare             # the latest run vs the previous run of the same benchmark (same filters)
evalblink history             # every run, its best score and total cost
evalblink run examples/openrouter.yaml -m openai/gpt-oss-20b --tag edge_case   # only part of it
evalblink advanced-reco examples/advanced_reco.yaml   # prompt advice from the latest run's failed cases
evalblink advanced-reco examples/advanced_reco.yaml --variants 3   # or 3 prompt variants → examples/advanced_reco.variants.yaml
```

The `advanced-reco` loop: read `results/<run>.reco-<advisor>.md`, add the revised template you agree with as a new prompt next to the old one, run again, then `evalblink compare`.

More: every config key in the [reference](../docs/reference.md), and one benchmark per evaluation mode in [`benchmarks/`](../benchmarks) (JSON, JSON Schema, Python scorers, weighted match, test cases from a CSV).
