# Contributing

A bug or an idea: open an issue with one of the [issue forms](https://github.com/alexandre-darmon/evalblink/issues/new/choose). A question: ask in [Discussions](https://github.com/alexandre-darmon/evalblink/discussions). A vulnerability: see [SECURITY.md](SECURITY.md), never a public issue.

```bash
git clone https://github.com/alexandre-darmon/evalblink && cd evalblink
pip install -e ".[dev]"
pytest -q                         # offline, ~30 s: no API key, no network
ruff check . && ruff format .
```

- **Tests stay offline.** `tests/conftest.py` fails any real HTTP request; use the `client_factory` fake or a fake `httpx.Client.post`. Besides `tests/test_live.py` (below), two live suites are skipped unless asked for: `tests/test_models_live.py` (the shipped OpenRouter ids) with `EVALBLINK_NETWORK_TESTS=1`, weekly in CI (`models-check.yml`), and `tests/test_vendors_live.py` (each vendor whose key is set, and Ollama) with `EVALBLINK_VENDOR_TESTS=1`, in `vendors.yml` on pushes to `main`, pull requests that touch the API code, weekly and on demand. `tests/conftest.py` gives every test an 80-column terminal (`COLUMNS`).
- **End to end.** `tests/test_e2e.py` runs the real command in its own process against a fake server on `127.0.0.1` (`tests/e2e.py`): add a test there for a change that crosses modules or touches a request, an exit code or what is printed. They run with `pytest`, and in CI on the built wheel too.
- **Live tests.** `tests/test_live.py` runs the command on real models, a small paid one when `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` is set (under a cent), else free ones, often rate-limited: `EVALBLINK_LIVE_TESTS=1 OPENROUTER_API_KEY=… pytest -q --tb=short tests/test_live.py`. In CI (`live-tests.yml`) they run weekly, from the Actions tab, and before every PyPI release, with the repository secrets `OPENROUTER_API_KEY` and, better, one of the other two.
- **Docs are tested.** `tests/test_docs_drift.py` checks that every complete YAML config in README.md, docs/*.md, docs/internal/PRD.md and docs/guides/ validates, that every file in `benchmarks/` and `examples/` validates, that every flag in the reference's Commands block exists, that every config key and CLI option is documented, that links between the docs resolve (files and heading anchors), and that the README keeps its sections, lists every command in its table, stays within 1200 words (code blocks pinned, so prose can't hide in one) and shows `evalblink demo`'s real output. Update the docs with the code.
- **Where docs go.** A user-visible change usually touches several places:
  - `README.md`: the short overview (at most 1200 words): the demo, how to read its output, getting started, the commands table and why evalblink. Its links are absolute (`https://github.com/alexandre-darmon/evalblink/blob/main/…`) so they work on PyPI. Anything longer goes in a docs page.
  - `docs/configuration.md`: the annotated config (every key), environment variables, test cases from a file, evaluation modes, thresholds, what a run prints.
  - `docs/config-prompt.md`: the prompt that turns existing tests into a benchmark file, and an example. A new scorer or a change to the YAML format goes there too.
  - `docs/connections.md`: OpenRouter, vendor APIs, local models, company gateways.
  - `docs/prompt-recommendations.md`: `advanced-reco` and prompt variants.
  - `docs/recipes.md`: common settings, cost estimation, comparing runs, CI/CD.
  - `docs/troubleshooting.md`: install problems and common errors with their fixes.
  - `docs/other-tools.md`: when another tool fits better.
  - `docs/reference.md`: the exhaustive reference: every key, every validation rule, every mode, output file, exit code and command.
  - `docs/assets/`: the images, drawn by `make_visuals.py`; the text next to each image shows the same output.
  - Links among the docs pages are relative (`connections.md#local-models`).
  - `docs/guides/`: the methodology guides (test set, testable prompt, reading results, iterating), indexed in `docs/guides/README.md`: how to use evalblink well, not what each key does.
  - `examples/`: one ready-to-run config per setup or topic (every config key is in at least one), indexed in `examples/README.md`; `benchmarks/`: one per evaluation mode, plus `benchmarks/support-triage/`, a 120-case benchmark on public data (its README has the source and license).
  - `CHANGELOG.md` under "Unreleased", and `AGENTS.md` when a module's job or the config schema changes.
- **Architecture.** AGENTS.md (which `CLAUDE.md` imports) describes each module's job and the config schema the code actually reads. `openrouter.py` is the only module that calls the API.
- **Changes.** One topic per pull request, with a test for each behaviour change and an entry under "Unreleased" in CHANGELOG.md.
- **The README describes what is on PyPI.** A feature goes into the README in the release pull request that publishes it, not before: until then it lives in CHANGELOG.md under "Unreleased" and in `docs/reference.md`, marked *unreleased*. Someone who reads the README and runs `pipx install evalblink` must get what they read.

## Releasing

1. Bump `__version__` in `evalblink/__init__.py`, date the CHANGELOG section, and move every version pin to the new one: `action.yml` (`package` default and usage comment), the `@vX.Y.Z` examples in `docs/recipes.md` and `docs/reference.md` (`tests/test_workflows.py` checks the action's), and `CITATION.cff` (`version` and `date-released`, which `tests/test_community.py` checks against `__version__` and the CHANGELOG date). Add the unreleased features to the README in this pull request.
2. Merge to `main` with CI green.
3. `git tag -a vX.Y.Z -m "evalblink X.Y.Z" && git push origin vX.Y.Z`. The publish workflow checks the tag against the version and that it is on `main`, runs the live tests (a failed one blocks the release; when only the free models were down, re-run the job), then waits for approval of the `pypi` environment.
4. After the upload, the workflow's `verify-pypi` job installs that version from PyPI in a clean environment and validates every file in `examples/` and `benchmarks/` with it.
