# Security policy

## Supported versions

Only the latest release on [PyPI](https://pypi.org/project/evalblink/) gets security fixes. Please check that the problem is still there with it (`pip install -U evalblink`, then `evalblink --version`).

## Reporting a vulnerability

Report it privately through GitHub's private vulnerability reporting (the repository's **Security** tab, **Report a vulnerability**):
<https://github.com/alexandre-darmon/evalblink/security/advisories/new>

Never in a public issue, pull request or discussion. Please include the evalblink version, what an attacker can do, and the steps or a config that shows it, with your own keys and data removed.

## What to expect

- An acknowledgement within a week.
- A first assessment, and a fix or a plan, as soon as the problem is understood. You will be kept informed in the advisory.
- Credit in the advisory, unless you prefer not to be named.

## Scope notes

What evalblink protects, and what it does not:

- **API keys.** Keys are read from the environment or a `.env` file (`OPENROUTER_API_KEY`, a vendor's key, `api_key_env` of a provider). They are sent only to the server they belong to. They are never written to the results records, the Markdown reports or the cache key, and error messages mask header values and URLs read through `${VAR}`. A key that ends up in one of those files, or in an error message, is a vulnerability.
- **Your prompts and test cases** go only to the models the benchmark names: the candidates, the judge and the `advanced-reco` advisor. A `vendor/model` id goes through [OpenRouter](https://openrouter.ai), which passes the request on to a provider; a `provider:model` id goes straight to that server. With local or gateway models only, nothing goes to openrouter.ai.
- **Results and cache stay on your machine,** in `results/` and `.evalblink_cache/`. They hold your test cases and the replies: keep both out of a public repository.
- **Templates.** `template` and `system` render in a Jinja2 sandbox (`SandboxedEnvironment`). A template that escapes the sandbox is a vulnerability.
- **A benchmark is code you run on purpose.** The benchmark YAML decides which servers are called, and with which keys and headers. A `python` scorer (`evaluation: python`) is a Python file that evalblink imports and runs, with your permissions, as soon as `validate` or `run` reads the config. Running an untrusted benchmark runs its scorer. Read a benchmark, and any `.py` file next to it, before you run it, as you would any script. That a scorer can run code is not a vulnerability.
- **Model replies are data.** evalblink prints, scores and saves replies; it never runs them. A reply that gets evalblink to run something is a vulnerability.
