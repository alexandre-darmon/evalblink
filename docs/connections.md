# Connections

Where the models run. One benchmark can mix all of these in one results table: a model id with a slash (`openai/gpt-4o-mini`) goes through OpenRouter, and a `provider:model` id goes to that provider.

| Where | Write | You need |
|---|---|---|
| [OpenRouter](#openrouter) | `openai/gpt-4o-mini` | `OPENROUTER_API_KEY` |
| [OpenAI, Anthropic](#vendor-apis-without-openrouter) | `openai:gpt-5.4-mini`, `anthropic:claude-haiku-5-5` | `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` (evalblink 0.3.0 or later) |
| [Your machine](#local-models) | `ollama:llama3.2`, or `lmstudio:`, `llamacpp:`, `vllm:` | the server running, no key |
| [Your gateway](#company-llm-gateways), or any OpenAI-compatible server | `custom:mistral-large` | a `providers:` entry |

- [OpenRouter](#openrouter)
- [Vendor APIs without OpenRouter](#vendor-apis-without-openrouter)
- [Local models](#local-models)
- [Company LLM gateways](#company-llm-gateways)

The judge (`evaluation.judge_model`) and the prompt advisor (`advanced_reco.model`) take the same ids, so they can run anywhere a candidate can. Every connection setting, the TLS and proxy rules and URL masking are in the reference: [Vendor APIs](reference.md#vendor-apis), [Local and self-hosted models](reference.md#local-and-self-hosted-models), [Company LLM gateways](reference.md#company-llm-gateways).

## OpenRouter

[OpenRouter](https://openrouter.ai) serves hundreds of models from many vendors behind one API key. Write the model as OpenRouter lists it, `vendor/model`:

```bash
export OPENROUTER_API_KEY=your_key_here    # or put it in a .env file
evalblink models --provider anthropic      # browse the catalog and its prices
evalblink models --free --text             # free text models
```

`validate` and `run --dry-run` need no key, and neither do local or gateway models. The key comes from the environment or from a `.env` file in the folder you run evalblink from (or a parent).

Want a $0 first run? The configs in [`benchmarks/`](../benchmarks) use only free (`:free`) OpenRouter models, which are rate-limited, so expect the occasional retry:

```bash
git clone https://github.com/alexandre-darmon/evalblink && cd evalblink
evalblink run benchmarks/exact_match_classification.yaml
```

Free models allow few calls per minute: `concurrency: 1` and `request_interval: 5` keep a run within their limits ([recipes](recipes.md)). A commented example with two prompts, three scoring modes, tags, `repeats`, a CI gate and a budget: [`examples/openrouter.yaml`](../examples/openrouter.yaml).

## Vendor APIs without OpenRouter

Have a key from OpenAI or Anthropic? Call the vendor directly: prefix its model name with `openai:` or `anthropic:`.

```yaml
models:
  - "openai:gpt-5.4-mini"             # OPENAI_API_KEY
  - "anthropic:claude-haiku-5-5"      # ANTHROPIC_API_KEY
```

A colon calls the vendor, a slash (`openai/gpt-4o-mini`) goes through OpenRouter; both work in one run, and as the judge or the advisor. Costs use the list prices of OpenRouter's public catalog unless you set `pricing`. Example: [`examples/vendors.yaml`](../examples/vendors.yaml). Details: [Vendor APIs](reference.md#vendor-apis).

Another vendor with an OpenAI-compatible API (Mistral, Google, Groq, DeepSeek, xAI…) goes under `providers:` with its `base_url` and `api_key_env`, like a [company gateway](#company-llm-gateways).

## Local models

Benchmark models on your own machine next to hosted ones: the data stays on it, local calls cost nothing, and a run of local models needs no OpenRouter key. Prefix the model with its server:

```yaml
models:
  - "ollama:llama3.2"         # Ollama on localhost:11434
  - "lmstudio:qwen/qwen3-8b"  # LM Studio on localhost:1234
  - "openai/gpt-4o-mini"      # OpenRouter, in the same table
```

`ollama:`, `lmstudio:`, `llamacpp:` and `vllm:` are built in at their default addresses; a `providers:` block moves one or adds any OpenAI-compatible server (`base_url`, optional `api_key_env`), a company LLM gateway included: its own key header, extra headers, CA bundle, and `${VAR}` settings read from the environment. Before the first call, `run` checks that each server answers and has its models, and says how to fix it (`Start it: ollama serve`, `Get it: ollama pull llama3.2`). Each built-in server gets one request at a time by default, so its queue never counts as latency.

```bash
ollama pull llama3.2
evalblink run benchmarks/local_models.yaml
```

`evalblink init --connection local` writes a starter benchmark for a server on this machine, with the models it lists. Examples: [`examples/local.yaml`](../examples/local.yaml) (the four built-in servers, and how to add one) and [`examples/mixed.yaml`](../examples/mixed.yaml) (local and hosted in one table). Details: [Local and self-hosted models](reference.md#local-and-self-hosted-models).

## Company LLM gateways

A company gateway that speaks the OpenAI chat completions API (an internal "LLM as a service", LiteLLM, a proxy in front of Azure OpenAI or vLLM) is a provider you declare under `providers:`. When every model and the judge use its prefix, nothing goes to openrouter.ai and no OpenRouter key is needed. `evalblink init --connection gateway` writes a starter benchmark for one.

**1. Put the address and the key in the environment.** The YAML holds no secret, so one file serves a test and a production gateway:

```bash
# .env in the current folder or a parent (or export them)
CUSTOM_URL=https://llm-gateway.example.com/v1   # the API root, before /chat/completions
CUSTOM_API_KEY=your_gateway_key
```

**2. Declare the gateway and use its models:**

```yaml
# gateway_benchmark.yaml
name: "Ticket triage on the company gateway"

providers:
  custom:                              # any name; models below are "custom:<name on the gateway>"
    base_url: "${CUSTOM_URL}"          # ${VAR} reads the environment (also in headers and ca_bundle)
    api_key_env: CUSTOM_API_KEY        # the variable's NAME, never the key itself
    # api_key_header: X-API-Key        # if the key doesn't go in "Authorization: Bearer <key>"
    # api_key_prefix: ""               # "" sends the bare key (the default outside Authorization)
    headers:                           # sent with every request
      X-Team: "evals"
    # ca_bundle: certs/company-ca.pem  # your company's CA (PEM), relative to this file; or `system`
    # check_models: true               # ask GET /models for the model names before the run (default: no request)
    timeout: 300                       # seconds per attempt (default 600)
    concurrency: 4                     # requests at a time to this gateway (default: the run's)
    # request_interval: 3              # seconds between two requests to it (default: the run's, 0)
    pricing:                           # USD per million tokens, for --dry-run and the run's costs
      "*": {input: 1.00, output: 4.00}   # every model of this gateway (or one entry per model name)

models:                                # names as the gateway knows them
  - "custom:mistral-large"
  - "custom:llama-3.3-70b"

inference:
  temperature: 0
  max_tokens: 1024                     # headroom for reasoning models

evaluation:
  judge_model: "custom:gpt-4.1"        # the judge runs on the gateway too; pick one you don't benchmark

quality_threshold: 80                  # `run` exits 1 below an 80 % pass rate (cases that hit an error count as failures)

prompts:
  - id: "v1"
    template: |
      Label this support ticket: billing, bug, account or other. Answer with the label only.

      Ticket: {{ ticket }}

test_cases:
  - id: "double_charge"
    variables: {ticket: "I was charged twice this month."}
    evaluation: exact_match
    expected_output: "billing"
  - id: "export_crash"
    variables: {ticket: "The export button crashes the app."}
    evaluation: exact_match
    expected_output: "bug"
  - id: "freeze_and_silence"
    variables: {ticket: "The app freezes on export and nobody answered my last two emails."}
    evaluation: llm_judge
    criteria: "The reply is the label bug: the freeze is what needs fixing, not the slow support. Any other label, or more than the label, fails."
```

**3. Check, then run:**

```bash
evalblink validate gateway_benchmark.yaml   # offline: settings, base_url shape, templates
evalblink run gateway_benchmark.yaml
```

Before the first call, `run` checks that every variable is set. It doesn't ask the gateway for its models, so a problem with the gateway shows on each case as an API error with the cause and the fix: try a new gateway with `run --limit 1` first. The usual ones:

- **An untrusted certificate** (`CERTIFICATE_VERIFY_FAILED`): set `ca_bundle` to your company's CA, or `system` for the operating system's certificates (`pip install "evalblink[truststore]"`).
- **A host name that doesn't resolve:** you may need the VPN.
- **A proxy in the way:** add the gateway's host to `NO_PROXY`.
- **Refused credentials (401 / 403):** check the key's variable, `api_key_header` and `api_key_prefix`.
- **A model name the gateway doesn't serve:** the message is the gateway's own.

With `check_models: true`, `run` first asks the gateway for its models (`GET {base_url}/models`) and stops before any call on these problems; for an unknown model name, it lists the names the gateway has.

The prompt advisor can run there too (`advanced_reco: {model: "custom:gpt-4.1"}`), so a run, its judge and its [recommendations](prompt-recommendations.md) never leave the gateway. Calls through the gateway are retried, cached and timed like OpenRouter ones. Their cost comes from the provider's `pricing` (USD per million input and output tokens, per model name or `"*"` for all; it wins over a cost the gateway reports): `--dry-run`, `max_cost_usd` and the results' costs use it. Without `pricing` they cost $0 unless the gateway reports `usage.cost` in its replies, and `--dry-run` counts them at $0. Gateway models and OpenRouter or local ones can share one table. Request parameters (`response_format`, `seed`, `top_p`, `extra_body`) go under `inference:`.

Details: [Company LLM gateways](reference.md#company-llm-gateways) (proxies, TLS, `${VAR}` rules, URL masking). The same with every setting commented: [`examples/company_gateway.yaml`](../examples/company_gateway.yaml). Another example: [`benchmarks/custom_labeling.yaml`](../benchmarks/custom_labeling.yaml), with test cases from a CSV.
