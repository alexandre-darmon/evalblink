# Security policy

## Supported versions

Fixes go into the latest release on [PyPI](https://pypi.org/project/evalblink/). Upgrade before reporting: `pipx upgrade evalblink`.

## Reporting a vulnerability

Please don't open a public issue. Use [GitHub's private report](https://github.com/alexandre-darmon/evalblink/security/advisories/new) (the repository's **Security** tab, **Report a vulnerability**) and include:

- the version (`evalblink --version`) and your system
- the steps or the benchmark file that show the problem, **without any real key or private data**
- what an attacker could do with it

You'll be told whether the report is confirmed, and when a fix is released.

## What evalblink does with your data

- Keys are read from the environment or a `.env` file. They are never written to the results, the cache or the reports, and are masked when a server quotes them back in an error.
- Prompts and test cases go only to the models you name: the candidates, the judge, and the advisor of `advanced-reco`. A `vendor/model` id goes through [OpenRouter](https://openrouter.ai), which passes the request on to a provider; a `provider:model` id goes straight to that server. With local or gateway models only, nothing goes to openrouter.ai.
- Results and cached replies stay on your machine, in `results/` and `.evalblink_cache/`. They hold your test cases and the replies, so keep both out of a public repository.

**A benchmark file can run code.** A `python` case imports the scorer file it names, during `validate` too. Only use benchmark files you trust, as you would a script. Prompt templates run in a Jinja2 sandbox.
