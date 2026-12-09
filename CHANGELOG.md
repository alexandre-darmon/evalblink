# Changelog

All notable changes to evalblink. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- **Methodology guides** in `docs/guides/`: [design your test set](docs/guides/01_design_your_test_set.md) (real inputs, unambiguous expected outputs, how many cases for the precision you need, 50/30/20 difficulty, tags, a holdout split, contamination), [write a testable prompt](docs/guides/02_write_a_testable_prompt.md) (checkable outputs, variables, one change per version, judge criteria, anti-patterns), [read your results](docs/guides/03_read_your_results.md) (pipeline errors first, intervals and noise, per-tag scores, sorting failures) and [refine your prompt](docs/guides/04_refine_your_prompt.md) (the run → read → change → compare loop, `compare --detailed`, when to grow the test set, locking it in CI). Linked from the README and the reference; their YAML examples are validated by the docs tests.

### Changed
- **Documentation.** The README gains a contents line, a **Configuration** section (every key in one annotated, validated file, a table of top-level keys with their defaults, environment variables, test cases from a CSV or JSONL file), a full **Prompt recommendations** guide (every `advanced_reco` setting, where the advisor can run and where the failed cases then go, the run → advise → rerun → compare loop, `auto: true`, what is sent and an example of the saved file), **Recipes** for common settings and a **Troubleshooting** table; macOS install notes (`pip` missing). The reference gains where the advisor runs, the advice loop, the saved file's header, and an **Environment variables and files** section (every variable read, every file written, what records hold). New `examples/advanced_reco.yaml`; `examples/company_gateway.yaml` runs its advisor on the gateway; `.env.example` adds `NO_PROXY` and `SSL_CERT_FILE`. The PRD's goals, configuration table, CLI reference, environment variables and repository structure catch up with gateways, `request_interval` and `advanced-reco`, and CONTRIBUTING says where each kind of doc goes.

## [0.2.2] — 2026-12-08

### Added
- **Prompt recommendations.** `evalblink advanced-reco [CONFIG] [--run RUN] [-m MODEL]` sends a run's failed cases to an advisor model set in the benchmark's new `advanced_reco:` block (`model`, `instructions`, `max_failures`, `max_tokens`, `prompts`): each prompt's template and system message, its pass rates, and per failed case its variables, expected output (or judge criteria and reference, or Python scorer), reply and judge reasoning. Pipeline errors are counted, never sent. The advisor answers with failure patterns, concrete edits and a revised template per prompt, told to keep its advice general so the prompts don't overfit the test cases. The reply is printed and saved as `results/<run>.reco-<model>.md`, with the call's tokens and cost. With `auto: true` (default `false`), `run` checks the advisor before the run and asks it after the run; a failed advisor call is only a warning, never a change of exit code, and `--dry-run` adds its estimated cost at its worst. When the advisor runs out of tokens, the error names `advanced_reco.max_tokens`, or says the model is at its own output limit; `run -h` lists `advanced_reco` and `request_interval`.
- Run records store the prompts that ran, the global `variables` and each test case's own inputs (`prompts`, `variables`, `test_cases`; `schema_version` 3, additive). `compare` between a new record and an older one notes the version difference, as before.
- `request_interval: 3` (top-level, seconds from 0 to 3600) puts 3 s between two requests to a server: with `concurrency: 1`, a pause after each reply; with several at a time, never two starts less than 3 s apart. It covers every completion request — to OpenRouter, a local server, a company gateway or Open WebUI as a provider — candidate, judge and advisor calls and retries, plus a local server's model-list check before the run (not OpenRouter's daily-cached catalog); a reply from the cache doesn't wait, and the wait is never counted as latency. Each server keeps its own interval, and a provider's `request_interval` replaces the run's for that server (`0` turns it off there). The progress header shows it (`1 at a time, 3 s between requests`), Ctrl-C stops a wait at once, and `validate` rejects a value outside 0–3600 and warns above 60 (seconds, not milliseconds). The reference also shows Open WebUI as a provider.

## [0.2.1] — 2026-12-05

### Added
- `examples/`: one ready-to-run config per setup, all on the same ticket-labeling task: OpenRouter (`openrouter.yaml`: two prompts, a judge, repeats, a gate on one model, a cost budget), local models (`local.yaml`: Ollama, with LM Studio, llama.cpp, vLLM and a server elsewhere in comments), a company gateway (`company_gateway.yaml`: every provider setting) and local next to hosted models in one table (`mixed.yaml`), indexed by `examples/README.md`. The README gains a "Company LLM gateways" section with a complete example, and `.env.example` the gateway's variables.

### Changed
- `benchmarks/exact_match_classification.yaml` (the default benchmark) gives its reasoning model `max_tokens: 2048` instead of 1024: about one run in three of its product case ran out of tokens and was an API error.
- The README's comparison with promptfoo is replaced by a table of evalblink's own features.
- The reference fills the gaps a docs audit found when new users set evalblink up from the docs alone: what the LLM judge sees (never the `system` prompt) and how `judge_threshold` maps its 1–5 score, what `quality_threshold` is compared with, reasoning models and `max_tokens`, choosing models and a judge, a provider settings table and common local setups, timeouts and retries, the cost a cached rerun shows, run filters, choosing `--fail-on-regression` points, a budget step for CI, and the limitations. A test now fails when a config key or CLI option is undocumented.
- The company-gateway example is now `benchmarks/custom_labeling.yaml`, with a provider named `custom` (`custom:<model>`) and the variables `CUSTOM_URL` / `CUSTOM_API_KEY` (was `llmaas_labeling.yaml`, `llmaas`, `LLMAAS_*`). Rename those variables in your `.env` if you ran the old example.

### Fixed
- OpenRouter retired `particle-ai/particle-1:free`, so the shipped examples failed ("Unknown model" in a dry run). The new default (`init` and the example benchmarks) is the free `liquid/lfm-3-1.7b:free`, picked by running the six examples on every free text model outside the judge's vendor, then rerunning the three that answered: they scored within noise of each other (43–48 of 58 case runs, 29 cases × 2), and it is the fastest of the three (median 2.6 s per call, against 4.7 s and 40 s), whose only errors were two rate limits. `classification.yaml` compares it with `recursive/flint-v1.1:free`, the successor of `flint-v1.0:free` (43/58, slower), which OpenRouter retired a day later. The free Gemma 4 endpoints were rate-limited upstream on nearly every call, and `scaledown/toolcall:free` only answers with tool calls.
- The README's judge example named `google/gemini-2.5-flash`, which OpenRouter no longer lists; it now uses `google/gemini-2.5-flash-lite`.
- `compare <baseline> --fail-on-regression` no longer passes when the latest run used other `run` filters than the baseline (`--tag`, `--limit`) — the GitHub Action's `args` + `baseline` setup. It printed "No other run" and exited 0, or checked an older matching run; it now names both sides' filters, says how to fix it (run with the same filters as the baseline, or refresh the baseline), and exits 1. `compare --fail-on-regression` with no run named fails the same way when the benchmark's earlier runs all used other filters (it printed "No other run … Nothing to check." and exited 0). It also no longer passes when no shared combo has a score in either run (every case hit a pipeline error in both): it printed `No regression beyond N point(s)` and exited 0; it now prints `FAIL: nothing to compare — … (every case hit a pipeline error).` and exits 1.
- The LLM judge accepts a verdict written after its reasoning (`…Score: 5/5` then a fenced `{"reasoning": …, "score": 5}`), as `google/gemini-2.5-flash-lite` writes every one: a reply that is JSON as a whole is parsed strictly, otherwise the verdict is the last JSON object in the reply and needs `reasoning` and `score`. A reply cut off mid-verdict, or ending with the candidate's quoted JSON, is still a judge error, never an earlier draft's score. The judge error quotes the end of the reply and suggests a larger `judge_max_tokens` only when the reply looks cut off. Fences in the reply are followed as Markdown blocks (```` ``` ```` or `~~~` fence lines, up to 3 spaces in, never a tab; a line that starts with inline code such as ```` ```json``` ```` is not one): a verdict inside a block that opened a line or more before it (after `Final verdict:`, a `// comment` or a `[`) is read, and so is a verdict between a bare fence and a closing one after badly nested quoted fences; a closed draft block, a ```` ```python ```` line inside a block or a code example after the verdict never makes a complete reply look cut off, a fence mentioned in a sentence or in the reasoning changes nothing, and a fenced verdict whose closing fence never came is still read. A reply cut off right after the final verdict's `{` (or `[`), inside an object nested in it, after its ```` ```json ```` line (even inside a block left open earlier, such as a quoted reply cut off mid-code), after an inline opener (```` Final verdict: ```json ````) or after its label (`Final verdict:`) is a judge error, never the draft's or the nested object's score. A verdict-shaped object quoted without escaping inside the final verdict (`{"reasoning": "it printed {"reasoning": "ok", "score": 5}", "score": 1}`) is a judge error, never the quoted score, and so is an object that is a value inside a structure: a criterion listed in a verdict that broke before its list, or the last of a list of per-criterion objects. A reply that ran out of `judge_max_tokens` (the server's `finish_reason` is `length`, or it used 90 % of the budget or more: some providers report a cut reply a few tokens short) counts only if it ends with its verdict, so a reply cut off in prose after a draft, or after a label without a colon (`**Final Verdict**`, `<answer>`, `最终判定：`), no longer gets the draft's score. A stray closing ```` ``` ```` or a `~~~~~~~~~~` rule after a complete verdict no longer makes the reply look cut off. A draft verdict followed by a final one that isn't valid JSON (single quotes, bare keys, a `// comment`) is a judge error, not the draft's score.
- A combo where every case is a pipeline error has no score (`—`, `null` in the JSON) instead of `0.0%`, and is never named best; a run where nothing was scored prints no recommendation. `compare`, `report` and `history` read such records, and old ones with `0.0`, the same way.
- The quality gate's FAIL line counts only the gated combos' own unscored cases and blames them only when they decided the result (it used the run total, even for a combo that failed on its scored cases), and says when the gated combos have no score at all (`has no score: every gated case hit a pipeline error`). Such a gate now always fails (exit 1), even at `quality_threshold: 0`, which 0.2.0 passed: an all-error combo's fail-safe rate of 0 met a threshold of 0.
- `compare`'s one-line verdict counts drops (`Run B regresses quality on 1/3 shared combo(s).`), not only gains, and, when some are within noise, how many are beyond it (`1 of these drops is beyond noise (95%).`).
- `compare <baseline> --fail-on-regression` exits 1 when `results/` holds runs but none of the baseline's benchmark (a renamed benchmark), naming the benchmarks it found; it passed with "No other run". It exits 0 with a note only when `results/` holds no other run at all, or none made after the baseline.
- **Best value** between combos with the same score per dollar (several under $0.0001) is the cheaper one, as for **Best quality**.
- `run`'s closing warning names the kinds of pipeline error it counts (`3 of 300 case(s) hit a pipeline error (API error) …`, or `scorer error`, `judge error` …) instead of always "API / judge failure".
- At 80 columns the results table no longer splits numbers across lines (`$0.0000` over `00`): model and prompt share one column instead.
- `run -v` prints each case's detail as one block, so concurrent cases no longer interleave; a case that crashes prints too. An API, judge or scorer error ends with `Match result: not scored (API error)` (its kind), not `False`; an `llm_judge` case shows its `Criteria:` (and `Reference:`) and a `python` case its `Scorer:` instead of `Expected: None`; a judge that gave no score shows only its status.
- `--dry-run` no longer prices an unknown or unpriced model at $0: its cost reads `unknown` (or the known part) and the total says what it leaves out.
- The judge's self-preference warning no longer treats a local model's whole id as its vendor (`ollama:qwen3:8b`); a judge that is also a candidate is called the same model.
- Error messages: an HTTP status shows once (`error (HTTP 404)`); the credentials hint is its own sentence; a `ca_bundle: system` certificate failure reads as text, not a Python tuple; a timeout names its seconds and `providers.<name>.timeout` (or the OpenRouter default), and the model-list check's 30 s cap, and ends with a full stop; an OpenRouter 401 adds `Check OPENROUTER_API_KEY.` (a 403 is a moderation block, not the key), and a hint already in the message isn't repeated; the `response_format` schema error says "is not a valid JSON Schema" once.
- `compare <baseline> [--fail-on-regression N]` no longer compares in reverse when the baseline is the newest run of its benchmark, as right after `cp results/<run>.json benchmarks/baseline.json`: it picked an older run as run B, so the check could fail or pass falsely. Only runs made after the baseline count; with none, it exits 0 with `No run of '<benchmark>' in results/ newer than the baseline to compare with. Nothing to check.` (plain `compare` exits with that message). A benchmark renamed after the baseline still fails the check, and the message says no run was made after the baseline rather than that `results/` has none of the benchmark. `compare` with no run named no longer pairs the latest run with a copy of itself in `results/` (same `run_id`), which hid a regression from `--fail-on-regression`.
- A judge score that is `true` / `false` or not a whole number (`4.6`, `0.9`) is a judge error (`judge score must be a whole number from 1 to 5, got 4.6`), counted under Errors; it was truncated into a real score (`true` and `0.9` became a fail, `4.6` a 4). `4.0` and `"4"` read as 4, and a whole score outside 1–5 is still clamped to the nearest end, now documented.
- `evalblink report` regenerates the run's own Markdown report: it keeps the run's CI gate (`quality_threshold` and `gate`) instead of writing `CI gate (quality_threshold): None`.
- The Markdown report header lists only the settings that applied, never a literal `None`: the judge model and **Judge threshold** when a case was judged (the default 0.7 included), the `weighted_match` per-case threshold when such a case ran, and the CI gate as written or `CI gate: none`. Run records gain a `judge_threshold` field.
- A run whose test cases have no tags no longer writes an empty **Quality by tag** section in the Markdown report (the terminal table was fixed in 0.2.0).
- `compare` shows a cost change that would read 0.0000 at 4 decimals with 6 decimals (`+0.000043 ↑`) instead of `+0.0000 ↑`, and a **Best value** cost that small the same way instead of `$0.0000/run`. A nonzero cost too small for 6 decimals shows as `<$0.000001` (results table, Markdown report, Best value, `run -v`, `history`) instead of `$0.000000`, and a zero cost never as `$-0.0000`. `compare --detailed` says `net 5 case(s) regressed` instead of `net -5 case(s) regressed`.
- `run -v` no longer puts a blank line inside a case's block when its criteria, reference or expected output is a YAML `>` or `|` block, when the rendered prompt ends with a newline (a `|` template, or a block variable at its end), or when the reply ends with a newline. A blank line inside the rendered prompt is part of the prompt sent, and still shows.
- The local preflight matches Ollama model names in any case, as Ollama does: `ollama:Qwen3.8:27b-mlx` no longer stops the run with `ollama pull` for a model already pulled. On another server, a name listed only in another case gets `Did you mean '<name>'?` instead of a pull hint.
- `run` and `validate` with no path and no config in `benchmarks/` no longer announce `Using benchmarks/exact_match_classification.yaml`, a file that isn't there: they say `No benchmark config in benchmarks/.` and suggest `evalblink init` or the command actually used (`evalblink validate <config.yaml>`). A missing config path names the command too.
- `history` reads correctly when it skips a file: `⚠  results/bad.json is not an evalblink run record: …. Skipped.` instead of `⚠  Skipping results/bad.json is not …`.
- A gateway whose TLS certificate isn't trusted while `SSL_CERT_FILE` (or `SSL_CERT_DIR`) is set gets a hint naming that variable, which replaces the public CAs; an `SSL_CERT_FILE` that is missing or isn't a PEM file stops a command that makes a request (`run`, `models`, the `--dry-run` catalog fetch) with a one-line error naming the variable, instead of a traceback.
- `validate`'s unknown-provider error has a full stop before `Built in:` when there is no did-you-mean suggestion.
- The README and reference `compare` samples show the bordered table the command prints.
- `validate` warns about a `regex` `expected_output` that ends in a newline, such as the one a YAML `|` / `>` block keeps: the pattern is used as written, so the reply would need that newline too. Remove it (in YAML, write `|-` / `>-`). It also warns about whitespace after an end anchor (`^bill$  `, from a `|-` line or a CSV cell), which can never match the stripped reply. A `(?x)` pattern, which ignores whitespace, is not warned about, and neither is a plain trailing space (`'Total: '`), which is taken as meant.
- `--dry-run` shows an estimate too small for 6 decimals as `<$0.000001` (rows, judge cost, total) instead of `$0.000000`, and `max_cost_usd` as written (`$0.0000004`) instead of rounded to `$0.000000`; the budget line shows the estimate to as many decimals as the budget, so it never reads the other way from its verdict (`estimate $0.0000014 exceeds max_cost_usd $0.0000012`).
- The Markdown report's per-case table shows `—` in the Match column for a pipeline-error case, whose Score column already names the error, instead of `False`; the JSON still records `match_result: false`.
- Stripping the closing ```` ``` ```` from a JSON reply (`json_match`, `json_schema`, `weighted_match` and the judge) took seconds on a long run of whitespace (8.5 s on 100,000 spaces); it is now linear.
- `compare -h` states the rules above: only runs made after the baseline count, a filter mismatch fails the check, and the `no score in either run` note.

## [0.2.0] — 2026-12-01

### Added
- **Latency.** Every candidate call's latency is measured: the wall time of the attempt that returned the reply, without retries, backoff or judge calls. It shows on each progress line (`pass  0.62s`), as p50 in the results table, p50 and p95 in the Markdown report, per case and per combo in the JSON (`latency_s`, `latency_p50_s`, `latency_p95_s`, `latency_mean_s`), as a **Fastest** line in the recommendation, and as a `p50 latency Δ` column in `compare`. A cached reply keeps the latency measured when it was fetched.
- **Confidence intervals and noise.** Each score comes with its 95 % interval (Wilson, over the number of test cases): `96.0% (87–99)` in the table, `score_ci` in the JSON. The recommendation lists the combos **within noise** of the best one (not distinguishable at 95 %), and `compare` marks quality changes within noise and says how many gains are beyond it.
- **`repeats: N`** runs every model × prompt × test case N times (each repeat with its own cache entry). The score covers every repeat, cases whose repeats disagree are reported as **flaky**, and `--dry-run` multiplies the estimate by N.
- **`json_match`**: the reply's JSON must hold the values in `expected_output` (extra keys ignored, strings ignore case, partial credit shown). **`json_schema`**: the reply's JSON must satisfy a JSON Schema. **`python`**: your own scorer, `scorer: "scorers.py:my_check"`, returning `True`/`False` or `{passed, score, reason}`; a scorer that raises is a pipeline error (`scorer error`), not a failed case. Example: `benchmarks/structured_output.yaml`.
- **GitHub Action** (`action.yml`): `uses: alexandre-darmon/evalblink@<tag>` runs a benchmark, puts the report in the job summary, and fails the job on the quality gate or, with `baseline`, on a regression.
- **Local and self-hosted models.** A model id `ollama:llama3.2` (or `lmstudio:…`, `llamacpp:…`, `vllm:…`) runs on that server at its default local address, next to OpenRouter models in the same run; a `providers:` block moves a built-in server or adds any OpenAI-compatible one (`base_url`, optional `api_key_env`, `concurrency`, `timeout`). The data stays on your machine, local calls cost $0, and a run of local models needs no OpenRouter key (`--dry-run` then makes no network call). Before the first call, `run` checks each server and model and says how to fix a problem (`Start it: ollama serve`, `Get it: ollama pull llama3.2`). Each built-in server gets one request at a time by default, so its queue never counts as latency. The judge can be local too. Example: `benchmarks/local_models.yaml`.
- **Company LLM gateways** (an internal "LLM as a service", LiteLLM, a proxy in front of Azure OpenAI) as providers. A `providers:` entry can send the key in another header (`api_key_header: X-API-Key`, `api_key_prefix: ""`), add fixed `headers`, trust a company CA (`ca_bundle: ca.pem`, or `system` for the OS certificates with `pip install "evalblink[truststore]"`), and read `${VAR}` from the environment in `base_url`, `headers` and `ca_bundle`. `check_models: false` skips the model-list check, and a query in `base_url` (`?api-version=…`) stays at the end of each request URL. A provider you add shares the run's `concurrency` unless it sets a lower one (built-in servers keep 1). Messages and records show a provider URL without its user:password (`***@`) or query (`?…`), and a proxy without its credentials; a key or header value with a line break inside it is refused without being echoed. Certificate errors get a specific hint (unknown CA, another host name, expired), and an unreachable proxy — from the environment or the OS settings — is named. Before the first call, `run` names every unset variable, stops on refused credentials, and gives the real cause of a connection failure with its fix (an untrusted certificate, a proxy, a host that doesn't resolve, a server that is down). `validate` rejects a `base_url` that ends in `/chat/completions` (and gives the root) or isn't a usable URL (a bad port, even from `${VAR}`), a request parameter that isn't plain JSON (a YAML date, `.nan`), and warns on a plain-http URL that carries credentials. Example: `benchmarks/custom_labeling.yaml` (conversation labeling). Reference: [Company LLM gateways](docs/reference.md#company-llm-gateways).
- **Request parameters** for candidate calls: `inference.response_format` (`json_object`, or a JSON Schema), `top_p`, `seed`, and any other body field in `inference.extra_body`. They are part of the cache key; the judge keeps its own request.
- `docs/reference.md`: the full reference (every config key, validation rule, mode, statistic and output file).

### Changed
- The README is an overview (about a third of its former length), opens with a banner, and its terminal samples are visuals in the same style (`docs/assets/`), each with the full text output in a collapsible block. The details moved to `docs/reference.md`.
- The terminal results table fits an 80-column terminal: `Score (95% CI)`, `Tokens in/out` and `p50 latency` columns. The Markdown report keeps separate columns.
- The comparison with promptfoo was rechecked against its documentation and corrected.
- The roadmap adds evaluating your own application (an HTTP endpoint or a command) for V1.1.
- Run records are `schema_version` 2 (additive: version 1 records still load, compare and report, with no latency).
- New dependency: `jsonschema`.

### Fixed
- OpenRouter retired `cohere/north-mini-code:free` and `dots-studio/dots-3-note-preview:free`, so the shipped examples failed ("Unknown model" in a dry run, 404 in a run). The new default (`init` and the example benchmarks) is the free `particle-ai/particle-1:free`, picked by running the examples on every free text model outside the judge's vendor: it tied the best (17/20) with no errors and was the faster of the two. `classification.yaml` compares it with `liquid/lfm-3-1.7b:free` (15/20, no errors). Both are full releases, not previews, which OpenRouter retires more often.
- A run whose test cases have no tags no longer prints an empty **Quality by tag** table.
- An empty reply only suggests raising `max_tokens` (or `evaluation.judge_max_tokens`) when the reply ran out of tokens (`finish_reason: length`, or none given). A model that stopped on its own with no text, as free judges sometimes do, now gets “retry, or try another model” instead.

## [0.1.5] — 2026-11-02

### Changed
- `poolside/laguna-xs-2.1:free` was retired by OpenRouter, so every shipped example failed with a 404. The new default (`init` and the example benchmarks) is the free `cohere/north-mini-code:free`, picked by running the examples on every free text model plus the cheapest paid ones: it tied the best (34/38 cases over two rounds) with no errors, and isn't from the judge's vendor. The suggested paid option is now `openai/gpt-oss-20b`: as accurate here, and cheaper than `google/gemma-4-31b-it` ($0.03 / $0.13 per 1M tokens in / out, against $0.20 / $0.40).

### Added
- Three free, deterministic scorers for free-text replies, using `expected_output`: `contains` (every text appears, ignoring case; one string or a list), `not_contains` (none appears) and `regex` (Python `re.search`; `(?i)` to ignore case). `contains` / `not_contains` compare text as a reader sees it: Unicode spaces, line breaks and dashes count as ` ` and `-`, and invisible characters are ignored. `regex` sees the reply as written (surrounding whitespace ignored). `validate` rejects a missing or empty text and a pattern that doesn't compile. Example: `benchmarks/text_checks.yaml`.

## [0.1.4] — 2026-10-31

### Changed
- `run` shows one progress line per finished case, `[3/12] model / prompt / case  pass`, with the 0–1 score for `llm_judge` and `weighted_match` and the reason for a pipeline error (`⚠ API error: …`), after a `Running 12 cases (2 models × 2 prompts × 3 test cases), 5 at a time` line. It replaces the `Test case: <id>` lines and the separate per-error warnings.
- Progress and warnings (retry notices, which now name the model, cache warnings, the judge self-preference warning, the pipeline-error count) go to stderr; the results table, saved paths and PASS/FAIL stay on stdout, so `run … > results.txt` keeps only the results.
- The per-combo totals printed before the table (a second copy of it) are gone.
- The `init` starter's comment now holds a ready-to-save `cases.csv` with its own test cases, and the one line to switch to it.
- CI builds the release artifact with the same workflow as a release (`.github/workflows/build.yml`), downloads it the way `publish.yml` does, checks it holds exactly this version's wheel and sdist, installs both and runs the test suite from the sdist. A broken artifact hand-off now fails on a pull request instead of mid-release.
- GitHub Actions upgraded to Node 24: `checkout` v7, `setup-python` v7, `upload-artifact` v7, `download-artifact` v8.

### Added
- `evalblink init --csv` writes the starter with its test cases in a spreadsheet next to it (`benchmarks/my-benchmark.yaml` + `benchmarks/my-benchmark.csv`), ready to edit in any spreadsheet app. Shown in `evalblink --help`, `init --help` and the README Quickstart.

## [0.1.3] — 2026-10-30

### Added
- Test cases from a CSV, TSV or JSONL file: `test_cases: {file: cases.csv, evaluation: exact_match}`, relative to the YAML. Case-field columns keep their meaning (headers match whatever their case), every other column is a template variable, Excel exports (BOM, `;`-separated) work, and errors — a short row, an unclosed quote — name the file and line. Example: `benchmarks/csv_classification.yaml`.
- The `init` starter shows how to switch to a file.

## [0.1.2] — 2026-10-30

### Added
- `run --model / --prompt / --tag / --limit` run part of a benchmark without editing the YAML.
- A top-level `gate: {model, prompt}` makes the CI gate check one combo instead of the best one.
- `compare` with no arguments diffs the two latest runs of a benchmark, and with one run uses it as the baseline for the latest run; `report` with none uses the latest run. Both accept a run ID or a unique prefix of one. Only runs with the same `run` filters (now recorded in the JSON) are paired.
- `compare --fail-on-regression POINTS` exits 1 when a combo's pass rate, with unscored cases counted as failures, drops by more than `POINTS`, and when no combo could be compared at all — for CI against a kept baseline.
- `python -m evalblink`.
- A bare `evalblink` prints the help with a quickstart and the environment variables; every subcommand's help ends with examples.
- `cache clear --all` also drops the cached model catalog.

### Changed
- `validate` rejects unknown top-level keys and warns about unknown nested ones, with a "did you mean" suggestion (`qualty_threshold` used to switch the CI gate off silently). Keys starting with `_` or `x-` are free.
- `run --dry-run` exits 1 on a model ID that isn't in the OpenRouter catalog and suggests the closest one.
- Table cells wrap instead of ending in `…`, so model and run IDs can always be copied.
- `cache stats` and `cache clear` count cached responses apart from the model catalog, which `clear` keeps unless `--all` is given.
- A rate limit (HTTP 429) backs off 5 s / 10 s / 20 s with jitter, or the server's `Retry-After`; when retries run out the error says what to do. The `init` starter sets `concurrency: 2`.
- Jinja2 ≥ 3.1.6 is required (sandbox escape fixes).

## [0.1.1] — 2026-10-30

### Added
- `init` asks three questions and writes a commented starter that validates and runs as-is; `init [path]` and `init --yes`.
- `models --text` (text in, text-only out); `init` suggests free text models and a small paid option.
- `run` and `validate` with no path use the only YAML in `benchmarks/`.

### Changed
- `compare` notes each combo's pipeline-error count and leaves combos whose count changed out of the verdict.
- `--dry-run` caps budgets at each model's output limit and warns when `max_tokens` or `judge_max_tokens` exceeds it.
- `insights.passed` is `false` whenever nothing could be scored, matching exit code 1.

## [0.1.0] — 2026-10-29

First release: `run`, `validate`, `compare` (`--detailed`), `report`, `history`, `models`, `init` and `cache`, with exact-match, weighted-match and LLM-as-judge scoring through OpenRouter.

[Unreleased]: https://github.com/alexandre-darmon/evalblink/compare/v0.2.2...HEAD
[0.2.2]: https://github.com/alexandre-darmon/evalblink/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/alexandre-darmon/evalblink/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/alexandre-darmon/evalblink/compare/v0.1.5...v0.2.0
[0.1.5]: https://github.com/alexandre-darmon/evalblink/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/alexandre-darmon/evalblink/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/alexandre-darmon/evalblink/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/alexandre-darmon/evalblink/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/alexandre-darmon/evalblink/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/alexandre-darmon/evalblink/releases/tag/v0.1.0
