# Contributing

```bash
git clone https://github.com/alexandre-darmon/evalblink && cd evalblink
pip install -e ".[dev]"
pytest -q                         # offline, under a minute: no API key, no network
ruff check . && ruff format .
```

- **Tests stay offline.** `tests/conftest.py` fails any real HTTP request; use the `client_factory` fake or a fake `httpx.Client.post`. `tests/test_models_live.py` (model IDs still exist) only runs with `EVALBLINK_NETWORK_TESTS=1`, weekly in CI.
- **End to end.** `tests/test_e2e.py` runs the real command in its own process against a fake server on `127.0.0.1` (`tests/e2e.py`): add a test there for a change that crosses modules or touches a request, an exit code or what is printed. They run with `pytest`, and in CI on the built wheel too.
- **Live tests.** `tests/test_live.py` runs the command on real models, a small paid one when `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` is set (under a cent), else free ones, often rate-limited: `EVALBLINK_LIVE_TESTS=1 OPENROUTER_API_KEY=… pytest -q --tb=short tests/test_live.py`. In CI (`live-tests.yml`) they run weekly, from the Actions tab, and before every PyPI release, with the repository secrets `OPENROUTER_API_KEY` and, better, one of the other two.
- **Docs are tested.** `tests/test_docs_drift.py` checks that every complete YAML config in README.md, PRD.md, docs/reference.md and docs/guides/ validates, that every file in `benchmarks/` and `examples/` validates, that every flag in the reference's command list exists, that every config key and CLI option is documented, that every config key has an example file, and that the links between the docs lead somewhere. Update the docs with the code.
- **Where docs go.** A user-visible change usually touches several places:
  - `README.md`: the overview, for someone who doesn't know evalblink: keep it short (about 200 lines) and link to the rest. Links are absolute (`https://github.com/alexandre-darmon/evalblink#…`) so they work on PyPI.
  - `docs/reference.md`: the exhaustive reference: every command, the annotated config (every key), every validation rule, every mode, output file and exit code.
  - `docs/guides/`: the methodology guides (test set, testable prompt, reading results, iterating), indexed in `docs/guides/README.md`: how to use evalblink well, not what each key does.
  - `docs/recipes.md` and `docs/troubleshooting.md`: settings for a situation, error messages and their fix.
  - `examples/`: one ready-to-run config per setup or topic, indexed in `examples/README.md`; `benchmarks/`: one per evaluation mode.
  - `CHANGELOG.md` under "Unreleased", and `CLAUDE.md` when a module's job or the config schema changes.
- **Architecture.** CLAUDE.md describes each module's job and the config schema the code actually reads. `openrouter.py` is the only module that calls the API.
- **Changes.** One topic per pull request, with a test for each behaviour change and an entry under "Unreleased" in CHANGELOG.md.
- **The README describes what is on PyPI.** A feature goes into the README in the release pull request that publishes it, not before: until then it lives in CHANGELOG.md under "Unreleased" and in `docs/reference.md`, marked *unreleased*. Someone who reads the README and runs `pipx install evalblink` must get what they read.

## Releasing

1. Bump `__version__` in `evalblink/__init__.py`, date the CHANGELOG section, and move every version pin to the new one: `action.yml` (`package` default and usage comment), the `@vX.Y.Z` examples in README.md and `docs/reference.md` (`tests/test_workflows.py` checks the action's). Add the unreleased features to the README in this pull request.
2. Merge to `main` with CI green.
3. `git tag -a vX.Y.Z -m "evalblink X.Y.Z" && git push origin vX.Y.Z`. The publish workflow checks the tag against the version and that it is on `main`, runs the live tests (a failed one blocks the release; when only the free models were down, re-run the job), then waits for approval of the `pypi` environment.
4. After the upload, the workflow's `verify-pypi` job installs that version from PyPI in a clean environment and validates every file in `examples/` and `benchmarks/` with it.
