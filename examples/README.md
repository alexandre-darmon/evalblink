# Examples

One benchmark per way of running evalblink. They all label the same support tickets (`billing`, `bug`, `account`, `other`), so you can see what changes from one setup to the next. Copy the closest one and change the models, prompts and test cases.

| File | Where the models run | You need | Run it |
|---|---|---|---|
| [`openrouter.yaml`](openrouter.yaml) | OpenRouter (hosted) | `OPENROUTER_API_KEY` | `evalblink run examples/openrouter.yaml` |
| [`local.yaml`](local.yaml) | Your machine (Ollama; LM Studio, llama.cpp and vLLM in comments) | `ollama pull qwen3:4b`, no key | `evalblink run examples/local.yaml` |
| [`company_gateway.yaml`](company_gateway.yaml) | A company gateway (LiteLLM, an internal "LLM as a service", Azure OpenAI behind a proxy) | `CUSTOM_URL` and `CUSTOM_API_KEY` | `evalblink run examples/company_gateway.yaml` |
| [`mixed.yaml`](mixed.yaml) | OpenRouter and your machine in one table | both of the above | `evalblink run examples/mixed.yaml` |

Each file shows more than its setup:

- **`openrouter.yaml`:** two prompts, `exact_match`, `contains` and `llm_judge` cases, tags, `repeats`, a CI gate on one model and a cost budget.
- **`local.yaml`:** the four built-in local servers, and how to move one or add a server under `providers:`.
- **`company_gateway.yaml`:** every gateway setting: the key header and prefix, extra headers, `${VAR}`, CA bundle, timeout, concurrency, request parameters, and a judge through the gateway.
- **`mixed.yaml`:** a local model next to hosted ones, and how the model order decides which results come first.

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
```

More: every config key in the [reference](../docs/reference.md), and one benchmark per evaluation mode in [`benchmarks/`](../benchmarks) (JSON, JSON Schema, Python scorers, weighted match, test cases from a CSV).
