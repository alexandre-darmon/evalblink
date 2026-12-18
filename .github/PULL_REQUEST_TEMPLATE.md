## What and why

<!-- What this pull request changes, and the problem it solves. One topic per pull request. Link the issue if there is one. -->

## How it was tested

<!-- What you ran and checked. -->

- [ ] `pytest -q` passes (offline, no API key)
- [ ] `ruff check .` and `ruff format --check .` are clean

## Checklist

- [ ] A test for each behaviour change
- [ ] An entry under "Unreleased" in `CHANGELOG.md`
- [ ] `docs/reference.md` updated for a user-visible change (marked *unreleased*)
- [ ] An example in `examples/` for a new config key
- [ ] `AGENTS.md` updated if a module's job or the config schema changed
- [ ] `README.md` untouched, unless this is a release pull request (see CONTRIBUTING.md)
