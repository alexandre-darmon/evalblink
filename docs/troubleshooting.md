# Troubleshooting

## Install

```bash
pipx install evalblink        # or: uv tool install evalblink / pip install evalblink
evalblink --version           # check the install
pipx upgrade evalblink        # upgrade
```

evalblink needs Python 3.10 or later (`python3 --version` shows yours).

On macOS, where `pip` is often missing, use `pipx` (`brew install pipx && pipx ensurepath`) or `python3 -m pip install evalblink`. When `evalblink` isn't on your `PATH`, `python -m evalblink` runs the same CLI. To work on evalblink itself, see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Common errors

| Symptom | Cause and fix |
|---|---|
| `zsh: command not found: pip` (macOS) | Use `pipx install evalblink` (`brew install pipx && pipx ensurepath` first) or `python3 -m pip install evalblink` |
| `evalblink --version` shows an old version | Upgrade the install you use (`pipx upgrade evalblink`, or `python3 -m pip install -U evalblink`); `which -a evalblink` shows whether two installs compete |
| `OPENROUTER_API_KEY is not set` | Export it or put it in `.env` in the folder you run from. Not needed when every model, the judge and the advisor are local, on a gateway or called with a vendor's own key (`openai:`, `anthropic:`) |
| `Several configs in benchmarks/ — pass the one to use` | Name the file: `evalblink run benchmarks/my.yaml` |
| `unknown key 'qualty_threshold' — did you mean 'quality_threshold'?` | A typo in the YAML: `validate` names the key and its place |
| A template warning about single braces `{ticket}` | Templates are Jinja2: write `{{ ticket }}` |
| `⚠ API error: … returned null content. Increase max_tokens. (finish_reason: length)` | A reasoning model spent its budget thinking: raise `inference.max_tokens` (2048+) |
| `Rate-limited: free models allow few calls per minute` | Lower `concurrency`, add `request_interval`, retry later, or use a paid model |
| `✗ Unknown model '…': not in the OpenRouter catalog` | A misspelled or retired ID: the message suggests the closest one; `evalblink models` lists them |
| Every `exact_match` case fails although the answers look right | The model adds punctuation or a sentence (`Billing.`): tighten the prompt ("the label only, no punctuation") or use `contains` |
| `⚠ judge error: …` | The judge's reply was cut or unreadable: raise `judge.max_tokens` (`evaluation.judge_max_tokens` in an older file) (verbose reasoning judges need 2k–6k) |
| `CERTIFICATE_VERIFY_FAILED` on a gateway | Set the provider's `ca_bundle` to your company's CA, or `system` (`pip install "evalblink[truststore]"`) |
| The gateway's host doesn't resolve, or the proxy refuses it | Connect the VPN; put the gateway's host in `NO_PROXY` |
| `⚠ API error: … error (HTTP 401): … Check <KEY> and how it is sent …` on each case, or `… refused the credentials (HTTP 401)` before the run (a built-in server, or `check_models: true`) | Check the key's variable, `api_key_header` and `api_key_prefix` |
| A local model seems to ignore the end of a long input | The server's context window is too small and it truncates silently: raise it in the server (Ollama: `OLLAMA_CONTEXT_LENGTH=8192 ollama serve`) |
| A local run is slow | A built-in local server gets one request at a time, so latency isn't inflated by its queue; if it serves requests in parallel, raise `providers.<name>.concurrency` |
| The machine slept in the middle of a long run | `run` prevents idle sleep (macOS `caffeinate`, Windows, Linux with `systemd-inhibit`), not the sleep of a closed lid or a low battery: keep the lid open and the laptop plugged in |
| `advanced-reco` answer cut off | Raise `advanced_reco.max_tokens`, or send fewer cases (`max_failures`, `prompts`) |
| `Nothing to improve: every scored case passed.` | `advanced-reco` has no failed case to analyse: add harder test cases |

Every check `validate` runs, every error and every exit code: the [reference](reference.md). Gateway errors in more detail: [Company LLM gateways](connections.md#company-llm-gateways). Still stuck? Open an issue with the [bug report form](https://github.com/alexandre-darmon/evalblink/issues/new/choose).
