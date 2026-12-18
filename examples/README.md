# Examples

Complete, commented benchmarks. Most label the same support tickets (`billing`, `bug`, `account`, `other`), so you can see what changes from one to the next. Copy the closest one and change the models, prompts and test cases.

- [By setup](#by-setup): where the models run
- [By topic](#by-topic): what you want to do
- [By scoring mode](#by-scoring-mode): how a reply is checked
- [By setting](#by-setting): which file shows a given key

## By setup

| File | Where the models run | You need | Run it |
|---|---|---|---|
| [`openrouter.yaml`](openrouter.yaml) | OpenRouter (hosted) | `OPENROUTER_API_KEY` | `evalblink run examples/openrouter.yaml` |
| [`vendors.yaml`](vendors.yaml) | OpenAI and Anthropic, called directly | each vendor's key, and evalblink 0.3.0 or later | `evalblink run examples/vendors.yaml` |
| [`free_models.yaml`](free_models.yaml) | OpenRouter's free models, $0 and rate-limited | `OPENROUTER_API_KEY` | `evalblink run examples/free_models.yaml` |
| [`local.yaml`](local.yaml) | Your machine (Ollama; LM Studio, llama.cpp and vLLM in comments) | `ollama pull qwen3:4b`, no key | `evalblink run examples/local.yaml` |
| [`company_gateway.yaml`](company_gateway.yaml) | A company gateway (LiteLLM, an internal "LLM as a service", Azure OpenAI behind a proxy) | `CUSTOM_URL` and `CUSTOM_API_KEY` | `evalblink run examples/company_gateway.yaml` |
| [`gateway_auth.yaml`](gateway_auth.yaml) | A gateway with its own key header, certificate and limits | `CUSTOM_URL`, `CUSTOM_API_KEY`, `CUSTOM_APP_ID` and `CUSTOM_CA_BUNDLE` | `evalblink run examples/gateway_auth.yaml` |
| [`mixed.yaml`](mixed.yaml) | OpenRouter and your machine in one table | `OPENROUTER_API_KEY` and `ollama pull qwen3:4b` | `evalblink run examples/mixed.yaml` |

## By topic

These run on OpenRouter, with `OPENROUTER_API_KEY`.

| You want to | File |
|---|---|
| Keep test cases in a spreadsheet or a JSONL export | [`test_cases_file.yaml`](test_cases_file.yaml), with [`cases/tickets.csv`](cases/tickets.csv) or [`cases/tickets.jsonl`](cases/tickets.jsonl) |
| Get JSON and check it, set request parameters | [`json_output.yaml`](json_output.yaml) |
| Grade open-ended replies with a judge | [`llm_judge.yaml`](llm_judge.yaml) |
| Fail a build when quality drops | [`ci_gate.yaml`](ci_gate.yaml) |
| Get advice on a prompt from its failed cases | [`advanced_reco.yaml`](advanced_reco.yaml) |
| Get new variants of a prompt, ready to test | [`prompt_variants.yaml`](prompt_variants.yaml) |

## By scoring mode

| Mode | File |
|---|---|
| `exact_match` | every file above except `json_output.yaml` and `llm_judge.yaml`; [`exact_match_classification.yaml`](../benchmarks/exact_match_classification.yaml) uses only this mode |
| `contains`, `not_contains`, `regex` | [`text_checks.yaml`](../benchmarks/text_checks.yaml) |
| `json_match`, `json_schema` | [`json_output.yaml`](json_output.yaml), [`structured_output.yaml`](../benchmarks/structured_output.yaml) |
| `python` | [`structured_output.yaml`](../benchmarks/structured_output.yaml), with [`scorers.py`](../benchmarks/scorers.py) |
| `llm_judge` | [`llm_judge.yaml`](llm_judge.yaml), [`llm_as_judge.yaml`](../benchmarks/llm_as_judge.yaml) |
| `weighted_match` | [`weighted_match_config.yaml`](../benchmarks/weighted_match_config.yaml) |

## By setting

| Setting | File |
|---|---|
| `providers`: `base_url`, `api_key_env`, `headers`, `timeout`, `concurrency`, `pricing` | [`company_gateway.yaml`](company_gateway.yaml) |
| `providers`: `api_key_header`, `api_key_prefix`, `ca_bundle`, `check_models`, `request_interval` | [`gateway_auth.yaml`](gateway_auth.yaml) |
| `inference`: `response_format`, `seed`, `top_p`, `extra_body` | [`json_output.yaml`](json_output.yaml) |
| `evaluation`: one scorer for every case; `judge`: `model`, `threshold`, `max_tokens` | [`llm_judge.yaml`](llm_judge.yaml) (needs evalblink above 0.2.3) |
| `evaluation`: `judge_model`, the older form of `judge` | [`openrouter.yaml`](openrouter.yaml) |
| `evaluation`: `quality_threshold`, `variables` | [`weighted_match_config.yaml`](../benchmarks/weighted_match_config.yaml) |
| `quality_threshold`, `gate`, `max_cost_usd`, `repeats` | [`ci_gate.yaml`](ci_gate.yaml) |
| `concurrency`, `request_interval`, `keep_awake` | [`free_models.yaml`](free_models.yaml) |
| `advanced_reco`: every key | [`prompt_variants.yaml`](prompt_variants.yaml) |
| `test_cases`: `file`, `evaluation` | [`test_cases_file.yaml`](test_cases_file.yaml) |
| `tags` | [`openrouter.yaml`](openrouter.yaml) |

Every key in one annotated file: [configuration](../docs/configuration.md#every-key-in-one-annotated-file).

## What the setup files also show

- **`openrouter.yaml`:** two prompts, `exact_match`, `contains` and `llm_judge` cases, tags, `repeats`, a CI gate on one model and a cost budget.
- **`vendors.yaml`:** one model per vendor, each with its own key, and how to set a price.
- **`local.yaml`:** the four built-in local servers, and how to move one or add a server under `providers:`.
- **`company_gateway.yaml`:** every gateway setting: the key header and prefix, extra headers, `${VAR}`, CA bundle, timeout, concurrency, request parameters, and a judge through the gateway.
- **`mixed.yaml`:** a local model next to hosted ones, and how the model order decides which results come first.
- **`advanced_reco.yaml`:** every `advanced_reco` setting, an advisor on OpenRouter, a gateway or your machine, and a deliberately vague prompt with tricky cases (mixed topics, French) so the advisor has failures to explain.

## Before a run

```bash
pipx install evalblink                          # or: pip install evalblink
git clone https://github.com/alexandre-darmon/evalblink && cd evalblink   # for the example files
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

More: every config key in the [reference](../docs/reference.md), and [recipes](../docs/recipes.md) for common situations.
