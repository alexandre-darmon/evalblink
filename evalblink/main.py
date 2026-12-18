"""Benchmark LLM prompts and models on your own data: quality, cost and latency, and whether the difference is real."""

from __future__ import annotations

import argparse
import datetime
import difflib
import importlib.resources
import json
import math
import os
import re
import subprocess
import sys
import tempfile

import httpx
import yaml
from dotenv import find_dotenv, load_dotenv
from rich.markup import escape
from rich.prompt import Confirm, Prompt
from rich.table import Table

from evalblink import (
    __version__,
    analysis,
    awake,
    cache,
    compare,
    dataset,
    estimate,
    openrouter,
    providers,
    reco,
    reporter,
    runner,
    schemas,
    starter,
    variants,
)
from evalblink.validator import validate as _validate_config

DEFAULT_CONFIG = "benchmarks/exact_match_classification.yaml"
RESULTS_DIR = "results"


def load_config(filepath, command="run"):
    """Load a benchmark YAML — with ``test_cases: {file: …}`` expanded from its
    CSV/TSV/JSONL file — exiting with a clear message on failure. ``command``
    is the one the not-found hint suggests."""
    config = _read_yaml(filepath, command)
    try:
        config, warnings = dataset.expand(config, os.path.dirname(filepath))
    except dataset.DatasetError as exc:
        sys.exit(f"Invalid test cases in {filepath}: {exc}")
    for warning in warnings:
        print(f"⚠  {warning}", file=sys.stderr)
    _set_base_dir(config, filepath)
    return config


def _set_base_dir(config, filepath) -> None:
    """Where a loaded config's relative paths are read from: the YAML's
    directory."""
    if isinstance(config, dict):
        # `python` scorers are files next to the YAML, like test-case files.
        config["_base_dir"] = os.path.dirname(os.path.abspath(filepath))
        # So is a provider's `ca_bundle`.
        block = config.get("providers")
        for settings in block.values() if isinstance(block, dict) else []:
            if isinstance(settings, dict) and "ca_bundle" in settings:
                settings["_base_dir"] = config["_base_dir"]


def _config_from_text(text, filepath):
    """``text`` loaded as if it were the YAML at ``filepath`` (as
    :func:`load_config` would, quietly). Raises ``ValueError`` with the reason."""
    try:
        data = yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        raise ValueError(f"invalid YAML ({exc})") from None
    try:
        config, _ = dataset.expand(data, os.path.dirname(filepath))
    except dataset.DatasetError as exc:
        raise ValueError(f"invalid test cases ({exc})") from None
    _set_base_dir(config, filepath)
    return config


def _read_yaml(filepath, command="run"):
    try:
        # Binary: YAML detects UTF-8/16 itself and reports bad bytes as a YAMLError.
        with open(filepath, "rb") as stream:
            return yaml.safe_load(stream)
    except FileNotFoundError:
        sys.exit(
            f"Config not found: {filepath}\n"
            "Create one with `evalblink init` or pass another path:"
            f" evalblink {command} <config.yaml>"
        )
    except (yaml.YAMLError, ValueError) as exc:  # ValueError: a 5000-digit int
        sys.exit(f"Invalid YAML in {filepath}: {exc}")
    except RecursionError:
        sys.exit(f"Invalid YAML in {filepath}: nested too deeply")
    except OSError as exc:  # a directory, no permission, ...
        sys.exit(f"Cannot read config {filepath}: {exc.strerror or exc}")


def _default_config(command):
    """The config ``run``/``validate`` use without a path: the only YAML in
    ``benchmarks/`` (what ``init`` writes), else the repo's example config."""
    try:
        found = sorted(
            f
            for f in os.listdir("benchmarks")
            if f.endswith((".yaml", ".yml"))
            and not f.startswith(".")  # editor/OS junk such as macOS ._x.yaml
            and os.path.isfile(os.path.join("benchmarks", f))
        )
    except OSError:
        found = []
    if not found:  # DEFAULT_CONFIG, a YAML in benchmarks/, is missing too
        sys.exit(
            "No benchmark config in benchmarks/.\n"
            "Create one with `evalblink init` or pass a path:"
            f" evalblink {command} <config.yaml>"
        )
    if len(found) == 1:
        return os.path.join("benchmarks", found[0])
    if not os.path.exists(DEFAULT_CONFIG):
        sys.exit(
            "Several configs in benchmarks/ — pass the one to use:\n"
            + "\n".join(f"  benchmarks/{f}" for f in found)
        )
    return DEFAULT_CONFIG


def _config_path(path, command):
    """``path``, or the default config announced on stderr."""
    if path:
        return path
    path = _default_config(command)
    print(f"Using {path}", file=sys.stderr)
    return path


def _is_text_model(meta) -> bool:
    """Text in, text-only out; kept when the catalog doesn't say."""
    return meta.get("text") is not False


def _fetch_models(**kwargs):
    """The OpenRouter pricing catalog, exiting cleanly if it can't be fetched."""
    try:
        with openrouter.make_client() as client:
            return openrouter.fetch_models(client, **kwargs)
    except (RuntimeError, httpx.HTTPError) as exc:
        sys.exit(f"Could not fetch the OpenRouter model catalog: {exc}")


def _filtered(config, args):
    """A valid ``config`` narrowed by ``run --model/--prompt/--tag/--limit``.

    Unknown names exit with the available ones. The filters are recorded as
    ``_filters`` (a key the validator leaves alone) for the run record.
    """
    config = dict(config)

    def keep(field, wanted, key, what):
        items = config.get(field)
        if not wanted or not isinstance(items, list):
            return
        have = [key(x) for x in items]
        missing = [w for w in wanted if w not in have]
        if missing:
            sys.exit(
                f"No {what} {', '.join(map(repr, missing))} in the config."
                f" Available: {', '.join(map(str, have))}"
            )
        config[field] = [x for x, k in zip(items, have) if k in wanted]

    def item_id(x):
        return x.get("id") if isinstance(x, dict) else x

    keep("models", args.model, lambda m: m, "model")
    keep("prompts", args.prompt, item_id, "prompt")
    cases = config.get("test_cases")
    limit = args.limit
    if isinstance(cases, list) and (args.tag or args.limit):
        if args.tag:
            cases = [
                tc
                for tc in cases
                if isinstance(tc, dict) and set(tc.get("tags") or []) & set(args.tag)
            ]
        if args.tag and not cases:
            sys.exit(f"No test case has tag {' or '.join(map(repr, args.tag))}.")
        if limit and limit >= len(cases):
            if limit > len(cases):
                tagged = " with the given tag(s)" if args.tag else ""
                found = _plural(len(cases), "test case")
                print(
                    f"Note: --limit {limit} is above the {found}{tagged}: running all.",
                    file=sys.stderr,
                )
            limit = None  # it cuts nothing: `compare` reads this as a whole run
        cases = cases[:limit]
        config["test_cases"] = cases

    gate = config.get("gate")
    if isinstance(gate, dict) and (
        (args.model and gate.get("model") not in (None, *args.model))
        or (args.prompt and gate.get("prompt") not in (None, *args.prompt))
    ):
        print("Note: gate ignored — its combo is filtered out.", file=sys.stderr)
        config.pop("gate")
    filters = {
        k: v
        for k, v in (
            # Sorted: `--tag a --tag b` and `--tag b --tag a` are the same slice.
            ("model", sorted(args.model or [])),
            ("prompt", sorted(args.prompt or [])),
            ("tag", sorted(args.tag or [])),
            ("limit", limit),
        )
        if v
    }
    if filters:
        config["_filters"] = filters
        sizes = [len(config.get(f) or []) for f in ("models", "prompts", "test_cases")]
        print(
            "Filtered: {} model(s) × {} prompt(s) × {} case(s)".format(*sizes),
            file=sys.stderr,
        )
    return config


def _with_catalog_prices(config, called, console):
    """``config`` with a price for each called vendor model (``openai:…``) that
    ``providers.<name>.pricing`` doesn't price: the vendors' APIs report no
    cost, and a paid model must not read $0. The price is the same model's in
    OpenRouter's public catalog; without one its cost is unknown, and said so.
    ``_max_output`` holds the output limits that catalog gives these models."""
    wanted = {}
    for model in called:
        if providers.is_local(model):
            endpoint = providers.resolve(model, config.get("providers"))
            if endpoint.cloud and endpoint.price is None:
                wanted[model] = endpoint
    if not wanted:
        return config
    try:
        with openrouter.make_client() as client:
            catalog = openrouter.fetch_models(client)
    except (RuntimeError, httpx.HTTPError):
        catalog = {}
    block = dict(config.get("providers") or {})
    priced, unpriced, limits = [], [], {}
    for model in filter(providers.is_local, called):  # also the priced ones
        endpoint = providers.resolve(model, config.get("providers"))
        meta = catalog.get(providers.catalog_id(endpoint)) or {}
        if meta.get("max_output"):
            limits[model] = meta["max_output"]
    for model, endpoint in wanted.items():
        name = endpoint.provider
        entry = dict(block.get(name) or {})
        pricing = dict(entry.get("pricing") or {})
        meta = catalog.get(providers.catalog_id(endpoint)) or {}
        costs = (meta.get("prompt"), meta.get("completion"))
        if None in costs:
            unpriced.append(model)
        else:
            pricing[endpoint.model] = {
                key: cost * providers.PER_MILLION
                for key, cost in zip(providers.PRICE_KEYS, costs)
            }
            priced.append(model)
        # Even empty, `pricing` makes an unpriced model "unknown", not $0.
        block[name] = {**entry, "pricing": pricing}
    if priced:
        console.print(
            f"·  Prices of {', '.join(priced)}: OpenRouter's catalog (set"
            " providers.<name>.pricing for yours)",
            style="dim",
        )
    if unpriced:
        why = "not in OpenRouter's catalog" if catalog else "catalog unavailable"
        console.print(
            f"⚠  No price for {', '.join(unpriced)} ({why}): its cost is unknown."
            " Set providers.<name>.pricing.",
            style="yellow",
        )
    return {
        **config,
        "providers": block,
        "_catalog_priced": priced,
        "_max_output": limits,
    }


def _check_local_servers(config, called, console):
    """Exit before any call when a local server is down, rejects the
    credentials, lacks a model, or misses an environment variable it reads.

    Each server with ``check_models`` on (the default for a built-in server
    only) is asked once for its model list (``GET /models``); a server that
    doesn't list models is trusted. The others get no request: only their
    settings are checked. Ollama's ``llama3.2`` matches its
    listed ``llama3.2:latest``, in any case (Ollama resolves names that way);
    another server's name listed only in another case gets "Did you mean".
    """
    servers: dict = {}
    for model in called:
        if providers.is_local(model):
            endpoint = providers.resolve(
                model, config.get("providers"), config.get("request_interval")
            )
            servers.setdefault((endpoint.provider, endpoint.base_url), []).append(
                endpoint
            )
    if not servers:
        return
    # Every unset variable at once, before any request.
    missing = list(
        dict.fromkeys(m for group in servers.values() for m in group[0].missing())
    )
    if missing:
        them = "them" if len(missing) > 1 else "it"
        sys.exit(
            f"✗  {'; '.join(missing)}. Export {them}, or add {them} to a .env file."
        )
    with openrouter.make_client() as client:
        for (name, _), endpoints in servers.items():
            first = endpoints[0]
            base_url = first.label()
            try:
                if not first.check_models:
                    openrouter.check_settings(client, first)
                    continue
                listed = openrouter.fetch_local_models(client, first)
            except httpx.HTTPError as exc:
                detail = openrouter.error_text(exc)
                hint = openrouter.connect_hint(exc, first)
                sys.exit(
                    f"✗  Can't reach {name} at {base_url} ({detail})."
                    + (f" {hint[0].upper()}{hint[1:]}." if hint else "")
                )
            except openrouter.Rejected as exc:
                sys.exit(f"✗  {name} at {base_url}: {exc}")
            except RuntimeError as exc:  # a bad key or URL, an unusable ca_bundle
                sys.exit(f"✗  {name}: {exc}")
            if listed is None or first.any_model:
                note = (
                    "doesn't list its models"
                    if listed is None
                    else "serves the model it loaded"
                )
                console.print(
                    f"·  {name} at {base_url} answers ({note}): model names not checked",
                    style="dim",
                )
                continue
            for endpoint in endpoints:
                wanted = {endpoint.model, f"{endpoint.model}:latest"}
                if wanted & set(listed):
                    continue
                # Same name, other case: Ollama (the server with its pull hint)
                # serves it, the others refuse it.
                folded = {m.casefold() for m in wanted}
                other_case = [m for m in listed if m.casefold() in folded]
                if other_case and endpoint.pull == providers.BUILTIN["ollama"]["pull"]:
                    continue
                if other_case:
                    hint = f" Did you mean '{other_case[0]}'?"
                elif endpoint.pull:
                    hint = f" Get it: {endpoint.pull.format(model=endpoint.model)}."
                else:
                    hint = ""
                sys.exit(
                    f"✗  {name} at {base_url} has no model '{endpoint.model}'."
                    f"{hint} Available: {', '.join(listed) or 'none'}"
                )
            console.print(
                f"✓  {name} at {base_url}:"
                f" {', '.join(e.model for e in endpoints)} ready",
                style="green",
            )


def cmd_run(args):
    """Run a benchmark, write the report, and exit on the CI quality gate."""
    config_path = _config_path(args.config, "run")
    config = load_config(config_path)

    # The whole config first, so a filter never hides one of its mistakes.
    errors, warnings = _validate_config(config)
    # Diagnostics go to stderr, so stdout carries only the results.
    console = reporter.make_console(stderr=True)
    _print_findings(console, errors, warnings)
    if errors:
        sys.exit(1)
    config = _filtered(config, args)

    called = providers.called_models(config)
    remote = [m for m in called if not providers.is_local(m)]
    if args.dry_run:
        # Estimate cost from the pricing catalog only — no completion calls.
        # A local model costs its provider's `pricing`, else $0: a local-only
        # config needs no network.
        config = _with_catalog_prices(config, called, console)
        models_meta = _fetch_models() if remote else {}
        est = estimate.estimate(config, models_meta)
        reporter.render_estimate(est)
        sys.exit(1 if est["over_budget"] or est["unknown_models"] else 0)

    # Fail fast: without a key every candidate call would come back as an error.
    if remote and not (os.getenv("OPENROUTER_API_KEY") or "").strip():
        console.print(
            "✗  OPENROUTER_API_KEY is not set — export it or add it to"
            " a .env file in this directory. `--dry-run` works without it.",
            style="red",
        )
        sys.exit(1)
    _check_local_servers(config, called, console)
    config = _with_catalog_prices(config, called, console)
    # `advanced_reco.auto`: its key and server are checked above (called_models).
    advisor = reco.advisor(config)
    advisor_limit = _advisor_limit(advisor, config, console) if advisor else None

    # Check before paying for any call: results are written at the very end.
    try:
        os.makedirs(RESULTS_DIR, exist_ok=True)
    except OSError as exc:
        sys.exit(f"Cannot create {RESULTS_DIR}/: {exc.strerror or exc}")
    if not os.access(RESULTS_DIR, os.W_OK | os.X_OK):
        sys.exit(f"Cannot write to {RESULTS_DIR}/ — results would be lost.")

    use_cache = not args.no_cache
    # No idle sleep while models are called (released on every way out).
    with awake.keep_awake(_keep_awake(args, config), console):
        results, timestamp = runner.run(
            config, verbose=args.verbose, use_cache=use_cache
        )
        try:
            result = reporter.write(config, results, timestamp)
        except (OSError, ValueError) as exc:
            sys.exit(f"Could not write results: {exc}")

        # Pipeline errors (api_error / judge errors) are excluded from scores;
        # say so loudly, and fail outright when nothing at all could be scored.
        errors, total = _warn_pipeline_errors(results, console)
        if advisor:  # never changes the exit code below
            _auto_reco(
                result["json"], config, advisor_limit, use_cache, console, config_path
            )
    small = _small_sample_note(results)
    if small:
        print(f"\n{small}")
    if errors and errors == total:
        print("\nFAIL: no case could be scored — every call hit a pipeline error.")
        sys.exit(1)

    # Top-level CI gate (0-100 %); separate from the per-case scorer thresholds
    # under `evaluation:`.
    threshold = config.get("quality_threshold")
    if threshold is None:
        print("\nGate: no quality_threshold set — not enforcing pass/fail.")
        sys.exit(0)
    gate = config.get("gate") or {}
    gated = " / ".join(gate[k] for k in ("model", "prompt") if gate.get(k))
    subject = f"{gated} score" if gated else "best score"
    if result["passed"]:
        print(f"\nPASS: {subject} meets quality_threshold ({threshold}).")
        sys.exit(0)
    # The gate's own reading of the failure (see analysis.summarize).
    summary = analysis.summarize(results, threshold, gate)
    blamed = summary["gate_blamed"]
    if blamed:
        unscored = sum(c["errors"] for c in blamed)
        where = ""
        if summary["gate_combos"] > 1:  # the subject doesn't already name the combo
            where = " of " + ", ".join(
                f"{c['model']} / {c['prompt_id']}" for c in blamed
            )
        print(
            f"\nFAIL: {subject} is below quality_threshold ({threshold}) once the"
            f" {unscored} case(s){where} that could not be scored count as failures."
        )
        sys.exit(1)
    if not summary["gate_scored"]:
        print(
            f"\nFAIL: {gated or 'the run'} has no score: every gated case hit a"
            " pipeline error."
        )
        sys.exit(1)
    print(f"\nFAIL: {subject} is below quality_threshold ({threshold}).")
    sys.exit(1)


# Below this many distinct test cases, `run` says only large differences show.
SMALL_SAMPLE = 30


def _small_sample_note(results) -> str | None:
    """The advice `run` prints when it ran fewer than :data:`SMALL_SAMPLE`
    distinct test cases (repeats count once), else ``None``."""
    ids = {
        str(tc.get("id")) for combo in results for tc in combo.get("test_cases") or []
    }
    if not ids or len(ids) >= SMALL_SAMPLE:
        return None
    n = len(ids)
    shows = "only shows" if n == 1 else "only show"
    return (
        f"{n} case{'' if n == 1 else 's'} {shows} large differences."
        " Aim for 50 or more before you decide."
    )


def _keep_awake(args, config) -> bool:
    """Whether to hold off idle sleep: on unless ``--no-keep-awake`` or the
    config's ``keep_awake: false``."""
    if getattr(args, "no_keep_awake", False):
        return False
    return config.get("keep_awake") is not False


def _warn_pipeline_errors(results, console) -> tuple[int, int]:
    """Say loudly how many cases hit a pipeline error (excluded from scores);
    return that count and the run's total."""
    errors = sum(_combo_errors(r) for r in results)
    total = sum(r["total"] for r in results)
    if errors:
        console.print(
            f"\n⚠  {errors} of {total} case(s) hit a pipeline error"
            f" ({_error_kinds(results)}) and are excluded from scores.",
            style="bold red",
        )
    return errors, total


def _combo_errors(combo) -> int:
    """The combo's pipeline-error count: its ``errors``, or, in a record from
    before that field, its cases with no score."""
    if combo.get("errors") is not None:
        return combo["errors"]
    return sum(tc.get("match_score") is None for tc in combo.get("test_cases") or [])


def _error_kinds(results) -> str:
    """The kinds of pipeline error the run's unscored cases hit, as labels:
    ``scorer error``, or ``API error, judge error`` (in ``ERROR_LABELS`` order)."""
    seen = {
        tc.get("status")
        for combo in results
        for tc in combo.get("test_cases") or []
        if tc.get("match_score") is None
    }
    kinds = [label for key, label in schemas.ERROR_LABELS.items() if key in seen]
    if seen - set(schemas.ERROR_LABELS):  # no status, or one this release lacks
        kinds.append("error")
    return ", ".join(kinds)


def _run_order(path, record) -> tuple:
    """Sort key of a run record, oldest first. Same-second reruns share a
    timestamp; the reporter numbers them ``<timestamp>_<slug>-2``, ``-3``… (see
    ``reporter.write``), which orders them however the files were copied. The
    file's mtime is the last resort."""
    base = f"{record['timestamp']}_{reporter._slugify(record['benchmark'])}"
    suffix = str(record.get("run_id") or "").removeprefix(base)
    rerun = int(suffix[1:]) if suffix[:1] == "-" and suffix[1:].isdigit() else 1
    return record["timestamp"], rerun, os.path.getmtime(path), path


def _run_records():
    """Readable run records in ``results/``, newest first, as (path, record)."""
    try:
        names = os.listdir(RESULTS_DIR)
    except OSError:
        return []
    found = []
    for name in names:
        if name.endswith(".json"):
            path = os.path.join(RESULTS_DIR, name)
            try:
                found.append((path, compare.load_record(path)))
            except compare.RecordError:
                continue
    found.sort(key=lambda pr: _run_order(*pr), reverse=True)
    return found


def _record_path(arg):
    """A results file from a path, or from a run ID (or a unique prefix of one)."""
    if os.path.exists(arg) or os.sep in arg or arg.endswith(".json"):
        return arg
    try:
        names = sorted(os.listdir(RESULTS_DIR))
    except OSError:
        names = []
    if f"{arg}.json" in names:
        return os.path.join(RESULTS_DIR, f"{arg}.json")
    matches = [n for n in names if n.endswith(".json") and n.startswith(arg)]
    if len(matches) == 1:
        return os.path.join(RESULTS_DIR, matches[0])
    if matches:
        sys.exit(
            f"Run ID {arg!r} matches several runs:\n"
            + "\n".join(f"  {n[:-5]}" for n in matches)
        )
    return arg  # load_record reports it as not found


def _load(path):
    try:
        return compare.load_record(path)
    except compare.RecordError as exc:
        sys.exit(str(exc))


def _benchmark_names(runs, limit=3) -> str:
    """The benchmarks of ``runs`` (newest first), each once: ``'A', 'B', …``."""
    names = list(dict.fromkeys(record["benchmark"] for _, record in runs))
    shown = ", ".join(repr(name) for name in names[:limit])
    return shown + (", …" if len(names) > limit else "")


def _filters(record):
    """A run record's ``filters``, without a ``--limit`` above its number of
    test cases: it cut nothing, and only 0.2.3 and older recorded it."""
    filters = record.get("filters")
    if not isinstance(filters, dict) or not openrouter.is_number(filters.get("limit")):
        return filters
    cases = {
        str(tc.get("id")) for c in record["results"] for tc in c.get("test_cases") or []
    }
    if not cases or filters["limit"] <= len(cases):
        return filters
    return {k: v for k, v in filters.items() if k != "limit"} or None


def _fmt_filters(filters) -> str:
    """A run record's ``filters`` as the `run` flags that made them."""
    if not filters:
        return "no filters"
    if not isinstance(filters, dict):
        return str(filters)
    return " ".join(
        f"--{name} {value}"
        for name, values in filters.items()
        for value in (values if isinstance(values, list) else [values])
    )


def cmd_compare(args):
    """Print the quality/cost delta between two persisted run records."""
    if args.file_b is not None:
        record_a = _load(_record_path(args.file_a))
        record_b = _load(_record_path(args.file_b))
    else:
        # One run: it is the baseline for the latest run of its benchmark,
        # whatever that run's `run` filters — an older run that matches the
        # baseline must not stand in for it (a stale check passes) — when that
        # run is newer than the baseline. None: the latest run against the
        # latest earlier run with the same filters.
        runs = _run_records()
        if args.file_a is not None:
            path_a = _record_path(args.file_a)
            record_a = _load(path_a)
            # Not the baseline itself, even when it is a copy of a results file.
            run_id = record_a.get("run_id")
            own = [
                os.path.abspath(path) == os.path.abspath(path_a)
                or (run_id is not None and record.get("run_id") == run_id)
                for path, record in runs
            ]
            # Nor a run older than it: when its run is in results/, only the
            # runs listed before it (newest first) were made after it. Not by
            # timestamp alone: it is local time, so a CI run can read earlier
            # than a baseline made on a laptop east of UTC.
            since = any(own)  # its run is there: the pool is the runs since
            pool = runs[: own.index(True) if since else None]
            if not pool and len(runs) > sum(own):
                # Runs there are, none made after the baseline: never compare
                # back (nor call a run of another benchmark a rename).
                message = (
                    f"No run of {record_a.get('benchmark')!r} in {RESULTS_DIR}/"
                    " newer than the baseline to compare with."
                )
                if args.fail_on_regression is not None:
                    print(f"{message} Nothing to check.")
                    sys.exit(0)
                sys.exit(message)
        else:
            if not runs:
                sys.exit(f"No run records in {RESULTS_DIR}/ — run a benchmark first.")
            path_a, record_a, since = None, None, False
            pool = runs
        key = record_a or pool[0][1]
        what = repr(key.get("benchmark"))
        others = [pr for pr in pool if pr[1]["benchmark"] == key.get("benchmark")]
        if record_a is None:
            # Not the latest run itself, nor a copy of it (the same run_id).
            run_id = key.get("run_id")
            others = [
                pr
                for pr in others[1:]
                if run_id is None or pr[1].get("run_id") != run_id
            ]
            same = [pr for pr in others if _filters(pr[1]) == _filters(key)]
            others = same or others
        if not others:
            if since and pool:
                message = (
                    f"No run of {what} in {RESULTS_DIR}/ newer than the baseline"
                    " to compare with."
                )
            else:
                message = f"No other run of {what} in {RESULTS_DIR}/ to compare with."
            if args.fail_on_regression is not None:
                if record_a is not None and pool:
                    # Runs there are, none of the baseline's benchmark: a
                    # renamed config would otherwise pass every check unseen.
                    where = (
                        " made after the baseline: the runs since are"
                        if since
                        else ": the latest runs are"
                    )
                    print(
                        f"FAIL: no regression check possible. No run of {what} in"
                        f" {RESULTS_DIR}/{where} of other benchmarks"
                        f" ({_benchmark_names(pool)}). Renamed the benchmark?"
                        " Refresh the baseline."
                    )
                    sys.exit(1)
                print(f"{message} Nothing to check.")
                sys.exit(0)
            sys.exit(message)
        path, other = others[0]
        if _filters(other) != _filters(key):
            # Made with other `run` filters, it ran other test cases: there is
            # nothing to check — fail closed, not open.
            filters = _fmt_filters(_filters(key))
            used = f"{path}, used {_fmt_filters(_filters(other))}"
            if record_a is None:
                message = (
                    f"No other run of {what} in {RESULTS_DIR}/ with the same filters"
                    f" as the latest run ({filters}): its latest other run, {used}."
                )
            else:
                message = (
                    f"The latest run of {what} in {RESULTS_DIR}/, {used}, not the"
                    f" same filters as the baseline ({filters})."
                )
            if args.fail_on_regression is not None:
                # Naming both runs would fail the check too: nothing to compare.
                if record_a is None:
                    message += " Run the benchmark with the same filters as that run."
                else:
                    message += (
                        " Run the benchmark with the same filters as the baseline,"
                        " or refresh the baseline."
                    )
                print(f"FAIL: no regression check possible. {message}")
                sys.exit(1)
            message += (
                " Run the benchmark with the same filters, or name both runs to"
                " compare them anyway."
            )
            sys.exit(message)
        if record_a is None:
            (path_b, record_b), (path_a, record_a) = pool[0], (path, other)
        else:
            path_b, record_b = path, other
        print(f"Comparing {path_a} → {path_b}", file=sys.stderr)
    if args.detailed:
        reporter.render_detailed(compare.detailed_diff(record_a, record_b))
    else:
        reporter.render_comparison(compare.diff(record_a, record_b))
    if args.fail_on_regression is None:
        sys.exit(0)
    result = compare.diff(record_a, record_b)
    if not compare.compared(result):
        # Fail closed: a renamed model or an edited test set must not turn the
        # CI check into a silent pass.
        if compare.unscored_shared(result):
            print(
                "FAIL: nothing to compare — no shared combo with the same test"
                " cases has a score in either run (every case hit a pipeline"
                " error)."
            )
        elif any(r["repeats_change"] for r in result["rows"]):
            print(
                "FAIL: nothing to compare — the runs repeat their test cases a"
                " different number of times (`repeats`). Refresh the baseline."
            )
        else:
            print(
                "FAIL: nothing to compare — the runs share no model × prompt combo"
                " with the same test cases. Refresh the baseline."
            )
        sys.exit(1)
    dropped = compare.regressions(result, args.fail_on_regression)
    for row in dropped:
        print(
            f"REGRESSION: {row['model']} / {row['prompt_id']} pass rate"
            f" {row['gate_delta']:+.1f} points (unscored cases count as failures)"
        )
    if dropped:
        sys.exit(1)
    print(f"No regression beyond {args.fail_on_regression:g} point(s).")
    sys.exit(0)


def cmd_report(args):
    """Regenerate the Markdown report from an existing JSON result file."""
    if args.file is None:
        runs = _run_records()
        if not runs:
            sys.exit(f"No run records in {RESULTS_DIR}/ — run a benchmark first.")
        path, record = runs[0]
        print(f"Using {path}", file=sys.stderr)
    else:
        record = _load(_record_path(args.file))
    try:
        reporter.write_from_record(record)
    except (OSError, ValueError) as exc:  # read-only .md, NUL / too-long run_id
        sys.exit(f"Could not write the report: {exc}")
    sys.exit(0)


# The recorded run `demo` replays, shipped as package data (evalblink/data/).
DEMO_RECORD = "demo_run.json"

_MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def _long_date(timestamp) -> str:
    """``2026-12-18_072551`` → ``18 December 2026`` (the timestamp as is when
    it doesn't start with a date)."""
    try:
        day = datetime.date.fromisoformat(str(timestamp)[:10])
    except ValueError:
        return str(timestamp)
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def cmd_demo(args):
    """Replay the recorded run shipped with evalblink: the end of what `run`
    prints, with no API key, no network call and no file written."""
    resource = importlib.resources.files("evalblink") / "data" / DEMO_RECORD
    try:
        record = compare.checked_record(
            json.loads(resource.read_text(encoding="utf-8")), DEMO_RECORD
        )
    except (OSError, ValueError, RecursionError) as exc:  # RecordError included
        sys.exit(f"The demo run can't be read: {exc}. Reinstall evalblink.")
    print(
        f"Replaying a recorded run from {_long_date(record['timestamp'])}."
        " No API call is made."
    )
    console = reporter.make_console()
    shown = reporter.show_record(record, console)
    _warn_pipeline_errors(shown["results"], console)
    small = _small_sample_note(shown["results"])
    if small:
        print(f"\n{small}")
    print("\nTry it on your data: evalblink init")
    sys.exit(0)


def _advisor_limit(model, config, console):
    """Exit when the OpenRouter ``model`` isn't in the catalog; return its output
    limit (``None``: unknown, a local model, or no catalog to check against)."""
    if providers.is_local(model):  # a vendor's: see _with_catalog_prices
        return (config.get("_max_output") or {}).get(model)
    try:
        with openrouter.make_client() as client:
            catalog = openrouter.fetch_models(client)
    except (RuntimeError, httpx.HTTPError):
        console.print(
            "·  OpenRouter model catalog unavailable: advisor model not checked",
            style="dim",
        )
        return None
    if catalog and model not in catalog:
        close = difflib.get_close_matches(model, catalog, n=1)
        hint = f" Did you mean '{close[0]}'?" if close else ""
        sys.exit(
            f"✗  Unknown advisor model '{model}': not in the OpenRouter catalog.{hint}"
            " List them with `evalblink models`."
        )
    return (catalog.get(model) or {}).get("max_output")


def _reco_scope(record, settings):
    """The prompt ids to analyse: ``advanced_reco.prompts`` among those that ran
    (``None``: every prompt)."""
    wanted = settings["prompts"]
    if wanted is None:
        return None
    ran = {c["prompt_id"] for c in record["results"]}
    return [p for p in wanted if p in ran]


def _advise(
    record, inputs, gathered, config, settings, max_tokens, use_cache, limit=None
):
    """Ask the advisor and write ``results/<run>.reco-<model>.md``.

    Returns ``(path, result, info)``. The call's ``RuntimeError`` /
    ``httpx.HTTPError`` and the write's ``OSError`` / ``ValueError`` propagate:
    ``advanced-reco`` exits on them, ``run`` only warns. ``limit`` is the
    advisor's catalog output limit, for the out-of-tokens hint.
    """
    model = settings["model"]
    system, prompt, info = reco.build_request(
        record, inputs, gathered, settings["max_failures"], settings["instructions"]
    )
    result = _call_advisor(config, model, system, prompt, max_tokens, use_cache, limit)
    path = _reco_path(record, reco.file_name, model)
    text = reco.markdown(
        record,
        model,
        info,
        result,
        max_tokens,
        datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        limit,
    )
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        f.write(text)
    return path, result, info


def _reco_path(record, name, model) -> str:
    """``results/<run_id>.<kind>-<model>.md`` (``name``: ``reco.file_name`` or
    ``reco.variants_file_name``)."""
    run_id = record.get("run_id")
    if not isinstance(run_id, str) or not os.path.basename(run_id):
        run_id = f"{record['timestamp']}_{reporter._slugify(record['benchmark'])}"
    return os.path.join(RESULTS_DIR, name(os.path.basename(run_id), model))


def _variants_report_path(record, model) -> str:
    """The first free ``results/<run_id>.variants-<model>[-N].md``: each
    variants file keeps the report that explains it."""
    first = _reco_path(record, reco.variants_file_name, model)
    stem = os.path.basename(first).removesuffix(".md")
    path, n = first, 1
    while os.path.lexists(path):
        n += 1
        path = os.path.join(RESULTS_DIR, f"{stem}-{n}.md")
    return path


def _call_advisor(config, model, system, prompt, max_tokens, use_cache, limit):
    """One advisor call (temperature 0, the config's providers and
    request_interval); an empty reply out of tokens names
    ``advanced_reco.max_tokens``. ``RuntimeError`` / ``httpx.HTTPError``
    propagate."""
    try:
        with openrouter.make_client() as client:
            result = openrouter.openrouter_request(
                client,
                prompt,
                model,
                temperature=0,
                max_tokens=max_tokens,
                system=system,
                # OpenRouter's 120 s is short for a long answer from a reasoning
                # model; a local server keeps its provider timeout.
                timeout=reco.TIMEOUT,
                use_cache=use_cache,
                providers_config=config.get("providers"),
                # Paced like the run's own calls to that server.
                request_interval=config.get("request_interval"),
                timeout_setting="the advisor's for OpenRouter",
            )
    except RuntimeError as exc:
        # The advisor's budget is advanced_reco.max_tokens, not inference's.
        message = str(exc)
        if "Increase max_tokens." in message:
            hint = reco.budget_hint(model, max_tokens, limit)
            if hint.startswith("raise "):  # a sentence; a model id keeps its case
                hint = f"R{hint[1:]}"
            message = message.replace("Increase max_tokens.", f"{hint}.")
            raise RuntimeError(message) from exc
        raise
    finally:
        openrouter.close_clients()
    return result


def _asking(console, model, info, errors) -> None:
    """``Asking <model> about 12 failed cases of 2 prompts (1 pipeline error left out)…``."""
    sent = _plural(info["failures"], "failed case")
    if info["included"] < info["failures"]:
        sent = f"{info['included']} of {sent} (advanced_reco.max_failures)"
    left_out = f" ({_plural(errors, 'pipeline error')} left out)" if errors else ""
    console.print(
        f"Asking {model} about {sent} of {_plural(len(info['prompts']), 'prompt')}"
        f"{left_out}…"
    )


def _variants_problem(text, path, original, new_prompts) -> str | None:
    """What makes ``text`` not the benchmark it must be — the original config
    (``original``, loaded) plus ``new_prompts`` and nothing else, valid — or
    ``None``. Loaded as ``load_config`` loads ``path``."""
    try:
        config = _config_from_text(text, path)
    except ValueError as exc:
        return str(exc)
    if not isinstance(config, dict):
        return "it is not a mapping"
    errors, _ = _validate_config(config)
    if errors:
        return errors[0]
    count = len(original["prompts"])
    if config.get("test_cases") != original.get("test_cases"):
        return "its test cases differ from the benchmark's"
    if config["prompts"][:count] != original["prompts"]:
        return "its original prompts changed"
    if config["prompts"][count:] != new_prompts:
        return "its new prompts differ from the variants"

    def rest(c):
        return {k: v for k, v in c.items() if k != "prompts"}

    if rest(config) != rest(original):
        return "its other settings differ from the benchmark's"
    return None


def _write_atomic(path, text) -> None:
    """Write ``text`` to ``path`` through a temporary file in its directory,
    so a failure never leaves a half-written benchmark."""
    folder = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".evalblink-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(tmp, 0o666 & ~mask)  # mkstemp's file is private
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class _BadReply(reco.RecoError):
    """The advisor answered, but its reply gives no variant: it is cached, so
    the same command would read it again."""


def _variants(
    record,
    inputs,
    config,
    config_path,
    settings,
    count,
    base,
    max_tokens,
    use_cache,
    limit,
    out_path,
):
    """Ask the advisor for ``count`` variants of prompt ``base``, check them,
    write the new benchmark ``out_path`` (the config with the variants added)
    and ``results/<run>.variants-<model>.md``.

    Returns the summary :func:`_print_variants` prints. Raises
    ``reco.RecoError`` with a one-line reason (an unusable reply, no usable
    variant, a new file that fails its check: nothing written but the report),
    the call's ``RuntimeError`` / ``httpx.HTTPError``, and ``OSError`` on a
    read or write.
    """
    model = settings["model"]
    gathered = reco.gather(record, [base])
    wanted = reco.strategies(count)
    system, prompt, info = reco.build_variants_request(
        record,
        inputs,
        gathered,
        base,
        wanted,
        settings["max_failures"],
        settings["instructions"],
    )
    # Read the benchmark before paying for the call. Loaded as if it were the
    # new file: `_base_dir` is then the same however --out spells the folder.
    with open(config_path, "rb") as f:
        raw = f.read()
    try:
        original = _config_from_text(raw, out_path)
        raw_data = yaml.safe_load(raw)
    except (ValueError, yaml.YAMLError) as exc:
        raise reco.RecoError(f"cannot read {config_path}: {exc}") from None

    result = _call_advisor(config, model, system, prompt, max_tokens, use_cache, limit)
    md_path = _variants_report_path(record, model)
    generated = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def report(**kwargs):
        text = reco.variants_markdown(
            record,
            model,
            info,
            result,
            generated,
            max_tokens=max_tokens,
            limit=limit,
            **kwargs,
        )
        with open(md_path, "w", encoding="utf-8", errors="replace") as f:
            f.write(text)

    try:
        parsed = reco.parse_variants(result["response"], wanted)
    except reco.RecoError as exc:
        reason = str(exc)
        if result.get("finish_reason") == "length":
            reason += (
                f" (cut off at {max_tokens} tokens:"
                f" {reco.budget_hint(model, max_tokens, limit)})"
            )
        report(error=reason)
        raise _BadReply(f"{reason}; the reply is saved in {md_path}") from None

    base_prompt = next(p for p in inputs["prompts"] if p["id"] == base)
    edited = reco.edited_prompts(inputs["prompts"], original["prompts"])
    texts = reco.case_texts(record, inputs)
    ids = reco.variant_ids(base, wanted, [p["id"] for p in original["prompts"]])
    kept, dropped = [], []
    for pid, variant in zip(ids, parsed["variants"]):
        problem = reco.variant_problem(variant, base_prompt, inputs)
        if problem:
            dropped.append(
                {"id": pid, "strategy": variant["strategy"], "reason": problem}
            )
            continue
        change = reco.length_change(variant, base_prompt)
        entry = {"id": pid, "template": variant["template"]}
        if variant["system"]:
            entry["system"] = variant["system"]
        kept.append(
            {
                **variant,
                "id": pid,
                "change": change,
                "length": reco.fmt_length(change),
                "leaks": reco.leaks(variant, base_prompt, texts),
                "prompt": entry,
            }
        )
    if not kept:
        report(parsed=parsed, dropped=dropped)
        reasons = "; ".join(f"{d['strategy']}: {d['reason']}" for d in dropped)
        raise _BadReply(f"no usable variant ({reasons}); see {md_path}")

    run_label = record.get("run_id") or record["timestamp"]
    head = variants.header(
        run_label,
        model,
        base,
        auto=settings["auto"] and bool(settings["variants"]),
        edited=base in edited,
    )
    candidates = []
    try:
        inserted = variants.insert(raw.decode("utf-8-sig"), kept, head)
    except UnicodeDecodeError:  # UTF-16: YAML reads it, the text edit doesn't
        inserted = None
    if inserted is not None:
        candidates.append((inserted, True))
    if isinstance(raw_data, dict) and isinstance(raw_data.get("prompts"), list):
        source = os.path.basename(config_path)
        candidates.append((variants.dump(raw_data, kept, head, source), False))
    new_prompts = [e["prompt"] for e in kept]
    problem = "the benchmark's prompts: block could not be read"
    for text, preserved in candidates:
        problem = _variants_problem(text, out_path, original, new_prompts)
        if problem is None:
            break
    else:
        report(parsed=parsed, kept=kept, dropped=dropped)
        raise _BadReply(
            f"the new benchmark failed its check ({problem}): nothing written;"
            f" the variants are in {md_path}"
        )
    _write_atomic(out_path, text)
    report(parsed=parsed, kept=kept, dropped=dropped, out_path=out_path)
    return {
        "base": base,
        "edited": edited,
        "tighten": info["tighten"],
        "kept": kept,
        "dropped": dropped,
        "out": out_path,
        "report": md_path,
        "preserved": preserved,
        "config": config_path,
        "result": result,
        "run": run_label,
        "filters": record.get("filters"),
    }


def _print_variants(console, summary) -> None:
    """One line per variant, the new benchmark and the next steps."""
    kept = summary["kept"]
    note = (
        " (no failed case: the fix variant tightens it)" if summary["tighten"] else ""
    )
    print(f"\nVariants of prompt '{summary['base']}'{note}:")
    edited = summary["edited"]
    if summary["base"] in edited:
        console.print(
            f"⚠  Prompt '{summary['base']}' was edited since run {summary['run']}:"
            " these variants, and their lengths, start from the version that ran,"
            " not from the one in the new benchmark. To vary the current one, run"
            f" {summary['config']} again first.",
            style="yellow",
            soft_wrap=True,
        )
    width = max(len(v["id"]) for v in kept)
    for v in kept:
        line = f"  {v['id']:<{width}}  {v['strategy']:<12}  {v['length']}"
        if v["leaks"]:
            line += f"  ⚠ {_plural(len(v['leaks']), 'possible leak')} of test-case text"
        print(line)
        for leak in v["leaks"][:3]:
            print(f'      ⚠ {leak["case"]}: "{leak["text"]}"')
        if len(v["leaks"]) > 3:
            print(f"      … {len(v['leaks']) - 3} more in the report")
    for d in summary["dropped"]:
        print(f"  ✗ {d['strategy']} dropped: {d['reason']}")
    if not summary["preserved"]:
        console.print(
            f"⚠  The comments and layout of {summary['config']} could not be kept:"
            " the new benchmark was written again by a YAML dumper.",
            style="yellow",
            soft_wrap=True,
        )
    print(f"\nNew benchmark: {summary['out']}")
    print(f"Report: {summary['report']} ({reco.call_summary(summary['result'])})")
    path = _shell_path(summary["out"])
    if edited:
        names = ", ".join(f"'{p}'" for p in edited)
        kept_still = f"edited since that run: {names}"
        cached = f"only the prompts not edited since ({names} is)"
        if len(edited) > 1:
            cached = f"only the prompts not edited since ({names} are)"
        cached += " come from the cache"
    else:
        kept_still = "the original prompts didn't move"
        cached = "the original prompts' replies come from the cache"
    if summary.get("filters"):
        # Plain `compare` pairs runs with the same filters only: name both.
        compare_step = (
            f"evalblink compare {_shell_path(str(summary['run']))} <new run ID>",
            (
                f"{kept_still} (that run used"
                f" {_fmt_filters(summary['filters'])}: name both runs)"
            ),
        )
    else:
        compare_step = ("evalblink compare", kept_still)
    steps = [
        (f"evalblink run {path} --dry-run", "its cost"),
        (f"evalblink run {path}", cached),
        compare_step,
    ]
    width = max(len(command) for command, _ in steps)
    print("\nNext:")
    for command, why in steps:
        print(f"  {command:<{width}}   # {why}")
    print(
        "The new run's results table compares the variants with their base: each"
        " score\nwith its 95% interval, and the Best value line the best score per"
        ' dollar.\nA difference "within noise" is not a real gain. `compare` shows'
        " the variants\nonly as new combos: it checks the prompts both runs share."
        " The variants were\nwritten from these test cases' results: confirm a gain"
        " on new inputs before\nshipping."
    )


def _variants_base(
    wanted, record, inputs, scope, scope_names, path, source, config_ids, config_path
) -> str:
    """The prompt to vary, always one of the config's prompts (``config_ids``:
    the new benchmark must hold its base): ``--prompt`` (any of them that ran,
    even one outside ``advanced_reco.prompts``), else the run's best
    (:func:`reco.pick_base`, within ``scope``: ``advanced_reco.prompts`` that
    ran, ``None`` for all; ``scope_names`` is the setting, for the message)."""
    ran = list(dict.fromkeys(c["prompt_id"] for c in record["results"]))
    mine = [p for p in ran if p in config_ids]  # the config's prompts that ran
    if not mine:
        sys.exit(
            f"None of the prompts of {config_path} ({', '.join(config_ids)}) ran"
            f" in {path}: it is a run of another config of '{record['benchmark']}'."
            f" Run {config_path} first, or pass its run with --run."
        )
    if wanted is None:
        if scope == []:
            sys.exit(
                f"None of advanced_reco.prompts ({', '.join(scope_names)}) ran in"
                f" {path}: pass --prompt ID to vary another prompt of the config."
            )
        within = mine if scope is None else [p for p in scope if p in config_ids]
        if not within:
            sys.exit(
                f"None of advanced_reco.prompts ({', '.join(scope_names)}) is a"
                f" prompt of {config_path} that ran in {path}: pass --prompt with"
                f" one of {', '.join(mine)}."
            )
        base = reco.pick_base(record, [p["id"] for p in inputs["prompts"]], within)
        if base not in {p["id"] for p in inputs["prompts"]}:
            sys.exit(f"No template for prompt '{base}' of this run in {source}.")
        return base
    if wanted not in config_ids:
        sys.exit(
            f"Prompt '{wanted}' is not in {config_path}: pass one of"
            f" {', '.join(mine)}, or run advanced-reco on the config that holds it."
        )
    if wanted not in ran:
        sys.exit(
            f"Prompt '{wanted}' did not run in {path}: pass one of {', '.join(mine)}."
        )
    if wanted not in {p["id"] for p in inputs["prompts"]}:
        sys.exit(f"No template for prompt '{wanted}' of this run in {source}.")
    return wanted


def _variants_out(out, force, config_path) -> str:
    """The new benchmark's path, checked before any call: ``--out`` (in the
    config's directory), else ``<stem>.variants.yaml`` next to the config;
    an existing file needs ``--force``."""
    if out is None:
        path = variants.default_path(config_path)
    else:
        problem = variants.out_problem(out, config_path)
        if problem:
            sys.exit(f"✗  {problem}.")
        path = out
    if os.path.isdir(path):
        sys.exit(f"{path} is a directory — pass a file path with --out.")
    if os.path.exists(path) and not force:
        sys.exit(
            f"{path} already exists: pass --force to overwrite it, or --out to"
            " write another file."
        )
    return path


def _asking_variants(console, model, count, base, gathered, max_failures) -> None:
    """``Asking <model> for 3 variants of prompt 'v1' (2 failed cases)…``."""
    failed = len(gathered["failures"])
    sent = _plural(failed, "failed case")
    if max_failures < failed:
        sent = f"{max_failures} of {sent} (advanced_reco.max_failures)"
    errors = gathered["errors"]
    left_out = f", {_plural(errors, 'pipeline error')} left out" if errors else ""
    console.print(
        f"Asking {model} for {_plural(count, 'variant')} of prompt '{base}'"
        f" ({sent}{left_out})…"
    )


def _cut_off(console, result, model, max_tokens, limit) -> None:
    if result.get("finish_reason") == "length":
        console.print(
            f"⚠  The advisor's reply was cut off at {max_tokens} tokens:"
            f" {reco.budget_hint(model, max_tokens, limit)}.",
            style="yellow",
            soft_wrap=True,
        )


def _auto_reco(json_path, config, limit, use_cache, console, config_path) -> None:
    """``advanced_reco.auto``: the advisor's recommendations after ``run``.

    Never changes the run's exit code: a failure is a warning, the run's
    results are already saved and ``advanced-reco`` can retry.
    """
    settings = reco.settings(config)
    max_tokens = min(settings["max_tokens"], limit or settings["max_tokens"])
    try:
        _ask_after_run(
            json_path,
            config,
            settings,
            max_tokens,
            limit,
            use_cache,
            console,
            config_path,
        )
    except KeyboardInterrupt:
        sys.stdout.flush()
        print(
            "\nInterrupted — the run's results are saved; ask the advisor again"
            f" with `evalblink advanced-reco {_shell_path(config_path)}`.",
            file=sys.stderr,
        )
        sys.stderr.flush()
        awake.release()  # os._exit skips the `with` that holds it
        os._exit(130)


def _ask_after_run(
    json_path, config, settings, max_tokens, limit, use_cache, console, config_path
):
    """:func:`_auto_reco`'s work, once its Ctrl-C is handled."""
    model = settings["model"]
    count = settings["variants"]
    retry = f"evalblink advanced-reco {_shell_path(config_path)}"
    if count:
        retry += f" --variants {count}"
    try:
        record = compare.load_record(json_path)
        inputs = reco.stored_inputs(record, json_path)
        scope = _reco_scope(record, settings)
        if scope == []:
            console.print(
                "advanced_reco: none of advanced_reco.prompts"
                f" ({', '.join(settings['prompts'])}) ran — no recommendations.",
                style="dim",
            )
            return
        if count and _generated(config_path):
            console.print(
                f"advanced_reco: {config_path} was written by advanced-reco"
                " --variants — no new variants of it (run `evalblink advanced-reco"
                f" {_shell_path(config_path)} --variants {count}` to vary it again).",
                style="dim",
                soft_wrap=True,
            )
            return
        if count:
            base = reco.pick_base(record, [p["id"] for p in inputs["prompts"]], scope)
            gathered = reco.gather(record, [base])
            if _nothing_scored(gathered):
                console.print(
                    f"advanced_reco: no case of prompt '{base}' was scored — no"
                    " variants.",
                    style="dim",
                )
                return
            sys.stdout.flush()  # the run's results first, even through a pipe
            _asking_variants(
                console, model, count, base, gathered, settings["max_failures"]
            )
            summary = _variants(
                record,
                inputs,
                config,
                config_path,
                settings,
                count,
                base,
                max_tokens,
                use_cache,
                limit,
                variants.numbered_path(config_path),
            )
        else:
            summary = None
            gathered = reco.gather(record, scope)
        if summary is None and not gathered["failures"]:
            if any(
                tc["match_score"] is not None
                for c in gathered["combos"]
                for tc in c["test_cases"]
            ):
                console.print(
                    "advanced_reco: nothing to improve — every scored case passed.",
                    style="dim",
                )
            return
        if summary is None:
            _, _, info = reco.build_request(
                record, inputs, gathered, settings["max_failures"]
            )
            sys.stdout.flush()  # the run's results first, even through a pipe
            _asking(console, model, info, gathered["errors"])
            path, result, _ = _advise(
                record, inputs, gathered, config, settings, max_tokens, use_cache, limit
            )
    except (RuntimeError, httpx.HTTPError, OSError, ValueError) as exc:
        reason = openrouter.error_text(exc).rstrip(".")
        free = variants.numbered_path(config_path)
        if count and free != variants.default_path(config_path):
            retry += f" --out {_shell_path(free)}"  # it never overwrites a file
        if isinstance(exc, _BadReply) and use_cache:
            retry += " --no-cache"  # else the same reply, from the cache
        console.print(
            f"⚠  advanced_reco ({model}): {reason}. The run's results are saved;"
            f" retry with `{retry}`.",
            style="yellow",
            soft_wrap=True,
        )
        return
    if summary is not None:
        _cut_off(console, summary["result"], model, max_tokens, limit)
        _print_variants(console, summary)
        return
    _cut_off(console, result, model, max_tokens, limit)
    print(f"Recommendations saved to {path} ({reco.call_summary(result)})")


def _generated(config_path) -> bool:
    """Whether the config is a benchmark ``--variants`` wrote (its header
    comment): ``auto`` writes no variants of it, so runs never chain files."""
    try:
        with open(config_path, "rb") as f:
            text = f.read().decode("utf-8-sig", errors="replace")
    except OSError:
        return False
    return variants.is_generated(text)


def _nothing_scored(gathered) -> bool:
    return all(
        tc["match_score"] is None for c in gathered["combos"] for tc in c["test_cases"]
    )


def _ready_advisor(config, model, settings, console):
    """Before paying for the call, as ``run`` does: the key or the local
    server, the catalog, ``results/``. Returns ``(config, max_tokens, limit)``:
    the config with a vendor advisor's price, and the advisor's budget, lowered
    to its catalog output ``limit``."""
    if providers.is_local(model):
        _check_local_servers(config, [model], console)
    elif not (os.getenv("OPENROUTER_API_KEY") or "").strip():
        console.print(
            "✗  OPENROUTER_API_KEY is not set — export it or add it to"
            " a .env file in this directory.",
            style="red",
        )
        sys.exit(1)
    max_tokens = settings["max_tokens"]
    config = _with_catalog_prices(config, [model], console)
    limit = _advisor_limit(model, config, console)
    if limit and max_tokens > limit:
        console.print(
            f"·  {model} writes at most {limit} tokens: max_tokens lowered"
            f" from {max_tokens}",
            style="dim",
        )
        max_tokens = limit
    try:
        os.makedirs(RESULTS_DIR, exist_ok=True)
    except OSError as exc:
        sys.exit(f"Cannot create {RESULTS_DIR}/: {exc.strerror or exc}")
    if not os.access(RESULTS_DIR, os.W_OK | os.X_OK):
        sys.exit(f"Cannot write to {RESULTS_DIR}/ — the recommendations would be lost.")
    return config, max_tokens, limit


def cmd_advanced_reco(args):
    """Ask a model how to improve a run's prompts from its failed cases."""
    config_path = _config_path(args.config, "advanced-reco")
    config = load_config(config_path, "advanced-reco")
    console = reporter.make_console(stderr=True)
    errors, _ = _validate_config(config)
    _print_findings(console, errors, [])
    if errors:
        sys.exit(1)
    settings = reco.settings(config, args.model)
    model = settings["model"]
    if not model:
        sys.exit(
            f"No advisor model: add an advanced_reco block with a model to"
            f" {config_path}, or pass -m MODEL."
        )
    if args.model:  # the block's model is checked by validate
        try:
            providers.resolve(model, config.get("providers"))
        except providers.ProviderError as exc:
            known = ", ".join(providers.known(config.get("providers")))
            sys.exit(
                f"✗  {str(exc)[:1].upper()}{str(exc)[1:]}. Known providers: {known}"
                f" (add others under providers: in {config_path})."
            )

    if args.run is None:
        runs = [
            (path, record)
            for path, record in _run_records()
            if record["benchmark"] == config["name"]
        ]
        if not runs:
            sys.exit(
                f"No run of '{config['name']}' in {RESULTS_DIR}/ — run it first:"
                f" evalblink run {config_path}"
            )
        path, record = runs[0]
        print(f"Using {path}", file=sys.stderr)
    else:
        path = _record_path(args.run)
        record = _load(path)
        if record["benchmark"] != config["name"]:
            console.print(
                f"Note: {path} is a run of '{record['benchmark']}', not of"
                f" '{config['name']}' ({config_path}).",
                style="yellow",
            )
    try:
        inputs = reco.stored_inputs(record, path)
    except reco.RecoError as exc:
        sys.exit(str(exc))
    source = path
    if inputs is None:  # written before records stored their prompts (v3)
        console.print(
            f"Note: {path} stores no prompts (an older evalblink): using the"
            f" prompts and test cases of {config_path}, as they are now.",
            style="yellow",
        )
        inputs = reco.config_inputs(config)
        source = config_path

    # --variants 0: the advice, whatever advanced_reco.variants says.
    count = settings["variants"] if args.variants is None else args.variants
    if not count and (args.prompt is not None or args.out is not None or args.force):
        sys.exit(
            "--prompt, --out and --force go with --variants N (or"
            " advanced_reco.variants)."
        )
    scope = _reco_scope(record, settings)
    if count:
        # --prompt names any prompt of the config that ran: the scope only
        # picks the best.
        base = _variants_base(
            args.prompt,
            record,
            inputs,
            scope,
            settings["prompts"],
            path,
            source,
            [p["id"] for p in config["prompts"]],
            config_path,
        )
        gathered = reco.gather(record, [base])
        if _nothing_scored(gathered):
            sys.exit(
                f"No case of prompt '{base}' in this run was scored — every case hit"
                " a pipeline error; nothing to analyse."
            )
        out_path = _variants_out(args.out, args.force, config_path)
        config, max_tokens, limit = _ready_advisor(config, model, settings, console)
        _asking_variants(
            console, model, count, base, gathered, settings["max_failures"]
        )
        try:
            with awake.keep_awake(_keep_awake(args, config), console):
                summary = _variants(
                    record,
                    inputs,
                    config,
                    config_path,
                    settings,
                    count,
                    base,
                    max_tokens,
                    not args.no_cache,
                    limit,
                    out_path,
                )
        except (RuntimeError, httpx.HTTPError) as exc:
            sys.exit(f"✗  {model}: {openrouter.error_text(exc)}")
        except reco.RecoError as exc:
            again = ""
            if isinstance(exc, _BadReply) and not args.no_cache:
                again = " That reply is cached: add --no-cache to ask for another."
            sys.exit(f"✗  {model}: {exc}.{again}")
        except (OSError, ValueError) as exc:
            sys.exit(f"Could not write the variants: {exc}")
        _cut_off(console, summary["result"], model, max_tokens, limit)
        _print_variants(console, summary)
        sys.exit(0)

    if scope == []:
        sys.exit(
            "None of advanced_reco.prompts"
            f" ({', '.join(settings['prompts'])}) ran in {path}."
        )
    gathered = reco.gather(record, scope)
    missing = reco.missing_prompts(gathered, inputs)
    if missing:
        sys.exit(
            f"No template for prompt {', '.join(map(repr, missing))} of this run"
            f" in {source}."
        )
    errors = gathered["errors"]
    if not gathered["failures"]:
        if _nothing_scored(gathered):
            sys.exit(
                "No case of this run was scored — every case hit a pipeline error;"
                " nothing to analyse."
            )
        left_out = f" ({_plural(errors, 'pipeline error')} left out)" if errors else ""
        print(f"Nothing to improve: every scored case passed{left_out}.")
        sys.exit(0)

    config, max_tokens, limit = _ready_advisor(config, model, settings, console)
    _, _, info = reco.build_request(record, inputs, gathered, settings["max_failures"])
    _asking(console, model, info, errors)
    try:
        with awake.keep_awake(_keep_awake(args, config), console):
            md_path, result, _ = _advise(
                record,
                inputs,
                gathered,
                config,
                settings,
                max_tokens,
                not args.no_cache,
                limit,
            )
    except (RuntimeError, httpx.HTTPError) as exc:
        sys.exit(f"✗  {model}: {openrouter.error_text(exc)}")
    except (OSError, ValueError) as exc:
        sys.exit(f"Could not write the recommendations: {exc}")

    print(result["response"].strip())
    _cut_off(console, result, model, max_tokens, limit)
    print(f"\nAdvisor call: {reco.call_summary(result)}")
    print(f"Recommendations saved to {md_path}")
    sys.exit(0)


def cmd_history(args):
    """List all past runs in the results/ directory."""
    if not os.path.isdir(RESULTS_DIR):
        print("No results directory found. Run a benchmark first.")
        sys.exit(0)

    try:
        fnames = sorted(os.listdir(RESULTS_DIR))
    except OSError as exc:
        sys.exit(f"Cannot read {RESULTS_DIR}/: {exc.strerror or exc}")
    records = []
    for fname in fnames:
        if not fname.endswith(".json"):
            continue
        path = os.path.join(RESULTS_DIR, fname)
        try:
            data = compare.load_record(path)
        except compare.RecordError as exc:
            # The reason names the file: "<path> is not … Skipped."
            print(f"⚠  {str(exc).rstrip('.')}. Skipped.")
            continue
        # Recomputed from results, so every record reads the same way: best
        # combo score, and the run-total pipeline error count.
        # A combo with no scored case has no score (None): never the best —
        # also in an older record that stored 0.0 for it, as report/compare read it.
        scores = [analysis.combo_score(c) for c in data["results"]]
        records.append(
            {
                "order": _run_order(path, data),
                "run_id": data.get("run_id") or fname,
                "benchmark": data["benchmark"],
                "timestamp": data["timestamp"],
                "best_score": max((s for s in scores if s is not None), default=None),
                "total_cost": sum(r["total_cost"] for r in data["results"]),
                "cost_unknown": any(map(analysis.cost_unknown, data["results"])),
                "errors": sum(r.get("errors") or 0 for r in data["results"]),
            }
        )

    if not records:
        print("No run records found in results/.")
        sys.exit(0)

    records.sort(key=lambda r: r["order"], reverse=True)

    console = reporter.make_console()
    table = Table(title="Run History")
    table.add_column("Run ID", overflow="fold")
    table.add_column("Benchmark", overflow="fold")
    table.add_column("Timestamp", overflow="fold")
    table.add_column("Best Score", justify="right", overflow="fold")
    table.add_column("Total Cost", justify="right", overflow="fold")
    table.add_column("Errors", justify="right", overflow="fold")
    for r in records:
        score = "—" if r["best_score"] is None else f"{r['best_score']:.1f}%"
        table.add_row(
            r["run_id"],
            r["benchmark"],
            r["timestamp"],
            score,
            reporter.fmt_total(r),
            str(r["errors"]) if r["errors"] else "—",
        )
    console.print(table)
    sys.exit(0)


def _parse_context(value: str) -> int:
    """Parse a context-length string like '100k', '8K', or '131072' to an int.

    An ``argparse`` type: a bad value is a clean usage error (exit 2).
    """
    v = str(value).strip().lower()
    scale = {"k": 1_000, "m": 1_000_000}.get(v[-1:], 1)
    try:
        return int(float(v[:-1] if scale > 1 else v) * scale)
    except (ValueError, OverflowError):
        raise argparse.ArgumentTypeError(
            f"invalid value {value!r} — use e.g. '100k' or '131072'"
        ) from None


def _positive_int(value) -> int:
    """An ``argparse`` type: a whole number ≥ 1."""
    try:
        number = int(value)
    except ValueError:
        number = 0
    if number < 1:
        raise argparse.ArgumentTypeError(f"invalid value {value!r} — use 1 or more")
    return number


def _variants_count(value) -> int:
    """An ``argparse`` type: a whole number of variants, 1 to ``MAX_VARIANTS``,
    or 0 for the advice instead (over ``advanced_reco.variants``)."""
    try:
        number = int(value)
    except ValueError:
        number = -1
    if not 0 <= number <= reco.MAX_VARIANTS:
        raise argparse.ArgumentTypeError(
            f"invalid value {value!r} — use a whole number from 1 to"
            f" {reco.MAX_VARIANTS} (0: the advice instead)"
        )
    return number


def _points(value) -> float:
    """An ``argparse`` type: a finite number of points ≥ 0."""
    try:
        number = float(value)
    except ValueError:
        number = math.nan
    if not (math.isfinite(number) and number >= 0):
        raise argparse.ArgumentTypeError(f"invalid value {value!r} — use 0 or more")
    return number


def _fmt_ctx(ctx) -> str:
    return f"{ctx // 1000}k" if ctx else "—"


def _fmt_price(price) -> str:
    """Per-1M-token price; ``None`` is unknown pricing in the catalog."""
    if price is None:
        return "?"
    return f"{price * 1_000_000:.3f}" if price else "free"


def cmd_models(args):
    """List available OpenRouter models and their pricing."""
    models_meta = _fetch_models(use_cache=not args.no_cache)

    rows = sorted(models_meta.items())

    if args.provider:
        prefix = args.provider.rstrip("/") + "/"
        rows = [(k, v) for k, v in rows if k.startswith(prefix)]

    if args.free:
        rows = [(k, v) for k, v in rows if v["prompt"] == 0 and v["completion"] == 0]

    if args.text:
        rows = [(k, v) for k, v in rows if _is_text_model(v)]

    if args.min_context:
        rows = [
            (k, v)
            for k, v in rows
            if (v.get("context_length") or 0) >= args.min_context
        ]

    if not rows:
        print("No models match the given filters.")
        sys.exit(0)

    console = reporter.make_console()
    table = Table(title=f"OpenRouter models ({len(rows)} shown)")
    table.add_column("Model ID", overflow="fold")
    table.add_column("Context", justify="right", overflow="fold")
    table.add_column("Prompt $/1M", justify="right", overflow="fold")
    table.add_column("Completion $/1M", justify="right", overflow="fold")
    for model_id, meta in rows:
        table.add_row(
            model_id,
            _fmt_ctx(meta.get("context_length")),
            _fmt_price(meta["prompt"]),
            _fmt_price(meta["completion"]),
        )
    console.print(table)
    sys.exit(0)


def cmd_cache_stats(args):
    """Print cache entry count and total size."""
    try:
        s = cache.stats()
    except OSError as exc:
        sys.exit(f"Cannot read the cache: {exc.strerror or exc}")
    size_kb = s["size_bytes"] / 1024
    print(f"Cached responses : {s['entries']}")
    print(f"Responses size   : {size_kb:.1f} KB")
    print(f"Model catalog    : {'cached (24h)' if s.get('catalog') else 'not cached'}")
    sys.exit(0)


def cmd_cache_clear(args):
    """Delete all cached responses."""
    try:
        if not args.yes:
            s = cache.stats()
            print(
                f"{_plural(s['entries'], 'cached response')}."
                " Pass --yes to delete them (--all also drops the model catalog)."
            )
            sys.exit(0)
        removed = cache.clear(include_catalog=args.all)
    except OSError as exc:
        sys.exit(f"Cannot clear the cache: {exc.strerror or exc}")
    print(f"Cleared {_plural(removed, 'cache file')}.")
    sys.exit(0)


def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


class _Refused(ValueError):
    """An answer refused for a reason of its own: ``_ask`` prints it instead of
    the question's usual hint."""


def _ask(console, question, parse, hint, **kwargs):
    """``Prompt.ask`` until ``parse(answer)`` accepts it (raises ``ValueError``
    to reject, ``_Refused`` with its own message), so every value ``init``
    writes is one ``validate`` accepts."""
    while True:
        try:
            return parse(Prompt.ask(question, **kwargs))
        except _Refused as exc:
            console.print(str(exc), style="yellow", soft_wrap=True)
        except ValueError:
            console.print(hint, style="yellow")


def _name(raw):
    if not raw.strip():
        raise ValueError(raw)
    return raw.strip()


def _model_ids(raw):
    """Comma-separated model IDs, deduplicated in order; no blanks or spaces."""
    ids = list(dict.fromkeys(m.strip() for m in raw.split(",") if m.strip()))
    if not ids or any(len(m.split()) != 1 for m in ids):
        raise ValueError(raw)
    return ids


def _free_suggestions(models_meta, first=None):
    """Up to five free text models, by ID with ``first`` (the default) on top."""
    return sorted(
        (
            (k, v)
            for k, v in models_meta.items()
            if v.get("prompt") == 0 and v.get("completion") == 0 and _is_text_model(v)
        ),
        key=lambda kv: (kv[0] != first, kv[0]),
    )[:5]


def _choice(options):
    """A parser for one of ``options``, by name or by its 1-based number."""

    def parse(raw):
        raw = raw.strip().lower()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        if raw in options:
            return raw
        raise ValueError(raw)

    return parse


def _check_names(raw):
    """Comma-separated checks, by name or number; at least one, none unknown."""
    names = list(starter.CHECKS)
    picked = []
    for part in (p.strip() for p in str(raw).split(",")):
        if part:
            picked.append(_choice(names)(part))
    if not picked:
        raise ValueError(raw)
    return starter.ordered(picked)


_URL_CREDENTIALS = (
    "can't hold a user:password: put the key in {key} (in .env), or use ${{VAR}}"
    " in the provider's headers."
)


def _gateway_url(raw):
    """A gateway base URL, or ``None`` (Enter) for ``${GATEWAY_URL}``.
    ``_Refused`` for a user:password in it (the secret would be written to the
    YAML); ``ValueError`` for any other problem."""
    url = raw.strip()
    if not url:
        return None
    if "@" in url.partition("://")[2].partition("/")[0]:  # a user:password
        raise _Refused(
            "A gateway URL " + _URL_CREDENTIALS.format(key=starter.GATEWAY_KEY_ENV)
        )
    if providers.url_problem(url) or url.rstrip("/").endswith(
        ("/chat/completions", "/completions", "/models")
    ):
        raise ValueError(raw)
    return url.rstrip("/")


def _prefixed(prefix):
    """A parser for comma-separated model names, each written ``prefix:name``."""

    def parse(raw):
        return list(
            dict.fromkeys(
                m if m.startswith(f"{prefix}:") else f"{prefix}:{m}"
                for m in _model_ids(raw)
            )
        )

    return parse


def _models_option(parse, raw):
    try:
        return parse(raw)
    except ValueError:
        sys.exit("--models: model names separated by commas, without spaces.")


def _local_models(server):
    """``(up, names)``: whether ``server`` answers, and the models it lists
    (``None`` when it lists none)."""
    endpoint = providers.resolve(f"{server}:x")
    try:
        with openrouter.make_client() as client:
            return True, openrouter.fetch_local_models(client, endpoint)
    except (RuntimeError, httpx.HTTPError):
        return False, None


def _menu(console, items):
    for i, (name, about) in enumerate(items, start=1):
        console.print(f"  {i}. {name:<13} {about}", soft_wrap=True)


def _openrouter_models(console, args):
    """The catalog, the default model, and the models to compare (OpenRouter)."""
    try:
        with openrouter.make_client() as client:
            models_meta = openrouter.fetch_models(client, use_cache=True)
    except (RuntimeError, httpx.HTTPError) as exc:
        console.print(
            f"Could not fetch the OpenRouter model catalog ({exc});"
            " continuing without suggestions.",
            style="yellow",
        )
        models_meta = {}
    default_model = starter.DEFAULT_MODEL
    suggestions = _free_suggestions(models_meta, first=default_model)
    if models_meta and default_model not in models_meta and suggestions:
        default_model = suggestions[0][0]  # the shipped default was retired
    if args.models:
        return models_meta, _models_option(_model_ids, args.models)
    if args.yes:
        return models_meta, [default_model]
    if suggestions:
        console.print("\nSome free OpenRouter text models:")
        table = Table(show_header=True, header_style="bold", box=None)
        table.add_column("Model ID", style="cyan", overflow="fold")
        table.add_column("Context", justify="right", overflow="fold")
        for mid, meta in suggestions:
            table.add_row(mid, _fmt_ctx(meta.get("context_length")))
        console.print(table)
        console.print("`evalblink models --free` lists them all.")
    paid = models_meta.get(starter.PAID_MODEL)
    if paid:
        console.print(
            "Small paid option, no free-tier rate limits:\n"
            f"  {starter.PAID_MODEL}"
            f" (${_fmt_price(paid['prompt'])} in / ${_fmt_price(paid['completion'])}"
            " out per 1M tokens)"
        )
    return models_meta, _ask(
        console,
        "Models to compare (comma-separated)",
        _model_ids,
        "Enter one or more model IDs separated by commas, e.g. a/b, c/d",
        default=default_model,
    )


def _local_choice(console, args):
    """``(server, models, up, listed)`` for a local server."""
    server = args.server
    if server is None:
        server = (
            "ollama"
            if args.yes
            else _ask(
                console,
                f"Local server ({', '.join(starter.SERVERS)})",
                _choice(starter.SERVERS),
                f"Pick one of: {', '.join(starter.SERVERS)}.",
                default="ollama",
            )
        )
    up, listed = _local_models(server)
    url = providers.BUILTIN[server]["base_url"]
    if not up:
        console.print(
            f"  {server} doesn't answer at {url} — start it before running"
            f" ({providers.BUILTIN[server]['start']}).",
            style="yellow",
            soft_wrap=True,
        )
    elif listed:
        console.print(
            f"  ✓ {server} is running — models: {', '.join(listed)}", soft_wrap=True
        )
    else:
        console.print(f"  ✓ {server} is running", soft_wrap=True)
    # Not an embedding model: it can't answer a chat completion.
    chat = [m for m in listed or [] if "embed" not in m.lower()]
    default = (chat or [None])[0] or starter.SERVER_DEFAULT_MODEL.get(server)
    parse = _prefixed(server)
    if args.models:
        models = _models_option(parse, args.models)
    elif args.yes:
        if default is None:
            sys.exit(f"--connection local --server {server} needs --models.")
        models = parse(default)
    else:
        kwargs = {"default": default} if default else {}
        models = _ask(
            console,
            "Models to compare (comma-separated)",
            parse,
            "Enter one or more model names separated by commas.",
            **kwargs,
        )
    return server, models, up, listed


def _gateway_choice(console, args):
    """``(base_url or None, models)`` for a company gateway."""
    if args.url is not None:
        try:
            base_url = _gateway_url(args.url)
        except _Refused:
            sys.exit("--url " + _URL_CREDENTIALS.format(key=starter.GATEWAY_KEY_ENV))
        except ValueError:
            sys.exit(
                "--url must be the gateway's base URL (http:// or https://, without"
                " /chat/completions)."
            )
    elif args.yes:
        base_url = None
    else:
        console.print(
            "The gateway's base URL, such as https://llm.mycompany.com/v1."
            f" Enter: set it later as {starter.GATEWAY_URL_ENV} in .env.",
            soft_wrap=True,
        )
        base_url = _ask(
            console,
            "Gateway URL",
            _gateway_url,
            "Enter an http:// or https:// base URL (without /chat/completions),"
            " or nothing.",
            default="",
            show_default=False,
        )
    parse = _prefixed(starter.GATEWAY)
    if args.models:
        return base_url, _models_option(parse, args.models)
    if args.yes:
        sys.exit("--connection gateway needs --models: the names your gateway serves.")
    return base_url, _ask(
        console,
        "Models to compare, as the gateway names them (comma-separated)",
        parse,
        "Enter one or more model names separated by commas, e.g. gpt-4o-mini.",
    )


def cmd_init(args):
    """Write a starter benchmark for a connection and checks, then the next steps."""
    console = reporter.make_console()
    ask = not args.yes
    if ask:
        console.print("\nevalblink init — write a working benchmark\n", style="bold")

    name = (
        "My benchmark"
        if not ask
        else _ask(
            console,
            "Benchmark name",
            _name,
            "A name is required.",
            default="My benchmark",
        )
    )

    connections = list(starter.CONNECTIONS)
    connection = args.connection
    if connection is None and args.server is not None:
        connection = "local"
    elif connection is None and args.url is not None:
        connection = "gateway"
    if connection is None and ask:
        console.print("\nHow do you reach the models?")
        _menu(console, starter.CONNECTIONS.items())
        connection = _ask(
            console,
            "Connection",
            _choice(connections),
            f"Pick a number from 1 to {len(connections)}.",
            default="1",
        )
    connection = connection or "openrouter"
    for option, needs in (("server", "local"), ("url", "gateway")):
        if getattr(args, option) is not None and connection != needs:
            sys.exit(f"--{option} is for --connection {needs}.")

    models_meta, server, base_url, up, listed = {}, None, None, None, None
    if connection == "openrouter":
        models_meta, models = _openrouter_models(console, args)
    elif connection == "local":
        server, models, up, listed = _local_choice(console, args)
    else:
        base_url, models = _gateway_choice(console, args)

    if args.checks is not None:
        try:
            checks = _check_names(args.checks)
        except ValueError:
            sys.exit(f"--checks: use names from {', '.join(starter.CHECKS)}.")
    elif ask:
        console.print("\nWhat should the examples check? (at least one)")
        _menu(console, ((c, about) for c, (about, *_) in starter.CHECKS.items()))
        checks = _ask(
            console,
            "Checks (numbers, comma-separated)",
            _check_names,
            f"Enter numbers from 1 to {len(starter.CHECKS)} separated by commas, e.g. 1,3.",
            default="1",
        )
    else:
        checks = ["exact_match"]

    if args.reco is not None:
        auto_reco = args.reco
    elif ask:
        auto_reco = Confirm.ask(
            "\nAsk an advisor for prompt advice after each run (advanced_reco)?",
            default=False,
        )
    else:
        auto_reco = False

    # Judge and advisor: a capable free model on OpenRouter; elsewhere the
    # first model, the only one known to be reachable.
    helper = starter.JUDGE_MODEL if connection == "openrouter" else models[0]
    if connection == "openrouter":
        written = models + [helper]
        for m in dict.fromkeys(written) if models_meta else []:
            if m not in models_meta and not providers.is_local(m):
                console.print(
                    f"⚠  {m} is not in the OpenRouter catalog — check the ID.",
                    style="yellow",
                )

    out_path = args.path or f"benchmarks/{reporter._slugify(name)}.yaml"
    stem, ext = os.path.splitext(out_path)
    if not os.path.basename(stem):  # `dir/`
        sys.exit(f"{out_path} has no file name — pass a file path.")
    csv_path = stem + ".csv" if args.csv else None
    # Any case: on macOS `b.CSV` and `b.csv` are the same file.
    if csv_path and ext.lower() == ".csv":
        sys.exit(
            f"{out_path} would be both the benchmark and its CSV — pass a .yaml path."
        )
    scorer_path = stem + "_scorers.py" if "python" in checks else None
    if ext.lower() == ".py" and scorer_path:
        sys.exit(f"{out_path} would sit next to its scorer file — pass a .yaml path.")
    for path in filter(None, (out_path, csv_path, scorer_path)):
        _check_writable(path, args.yes)

    s = starter.Starter(
        name=name,
        connection=connection,
        models=models,
        checks=checks,
        judge=helper,
        advisor=helper,
        auto_reco=auto_reco,
        server=server,
        base_url=base_url,
        scorer_file=os.path.basename(scorer_path) if scorer_path else None,
        csv_file=os.path.basename(csv_path) if csv_path else None,
    )
    files = []
    if csv_path:
        files.append((csv_path, starter.cases_csv(s)))
    if scorer_path:
        files.append((scorer_path, starter.SCORER))
    files.append((out_path, starter.render(s)))
    # Last line of defence: never write files `validate` would reject.
    try:
        errors, warnings = _starter_findings(files)
    except (OSError, ValueError) as exc:  # an unwritable name, a DatasetError
        sys.exit(
            f"Cannot write {files[-1][0]}: {getattr(exc, 'strerror', None) or exc}"
        )
    _print_findings(console, errors, warnings)
    if errors:
        sys.exit(1)

    for path, content in files:
        try:
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        except (OSError, ValueError) as exc:  # ValueError: an unencodable path or name
            sys.exit(f"Cannot write {path}: {getattr(exc, 'strerror', None) or exc}")

    # Absolute: relative paths are under the directory init ran in, not the install.
    console.print()
    for path, _ in reversed(files):
        console.print(
            f"✓ Created {os.path.abspath(path)}", style="green", soft_wrap=True
        )
    examples = starter.cases(checks)
    unclear = sum(c["tag"] == starter.AMBIGUOUS_TAG for c in examples)
    console.print(
        f"  {len(examples)} example test cases: {len(examples) - unclear - 1} clear,"
        f" {unclear} ambiguous (tagged {starter.AMBIGUOUS_TAG}), 1 meant to fail"
        f" (tagged {starter.FAIL_TAG}).",
        soft_wrap=True,
    )
    console.print(
        "  2 prompts to compare: v1 (short) and v2 (v1 plus explicit definitions"
        " and rules).",
        soft_wrap=True,
    )
    _next_steps(console, s, out_path, csv_path, up, listed)
    sys.exit(0)


def _shell_path(path) -> str:
    """``path`` as a shell argument: quoted when it holds a space or a quote."""
    if re.search(r"[\s'\"&;|<>()*?#~]", path):
        return '"' + path.replace('"', '\\"') + '"'
    return path


def _env_set(name) -> bool:
    return bool((os.environ.get(name) or "").strip())


def _env_lines(console, names, why):
    """How to set the variables ``names``, for this platform; never a value."""
    dotenv = find_dotenv(usecwd=True)
    where = dotenv or ".env in the folder you run evalblink from"
    console.print(f"Set {why}. Add to {where}:", soft_wrap=True)
    for n in names:
        console.print(
            f"       {n}=<{n.lower().replace('_', ' ')}>", style="cyan", soft_wrap=True
        )
    console.print("     or, for this terminal only:")
    for n in names:
        line = (
            f'$env:{n} = "<{n.lower().replace("_", " ")}>"'
            if sys.platform == "win32"
            else f"export {n}=<{n.lower().replace('_', ' ')}>"
        )
        console.print(f"       {line}", style="cyan", soft_wrap=True)
    if not _git_ignores(dotenv or ".env"):
        console.print(
            "     ⚠  .env is not ignored by git: add it to .gitignore so a key is"
            " never committed.",
            style="yellow",
            soft_wrap=True,
        )


def _git_ignores(path) -> bool:
    """False only when ``path`` is in a git work tree and not ignored."""
    try:
        result = subprocess.run(
            ["git", "check-ignore", "-q", path],
            cwd=os.path.dirname(os.path.abspath(path)),
            capture_output=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    return result.returncode != 1  # 0 ignored, 128 not a repository


def _next_steps(console, s, out_path, csv_path, up, listed):
    console.print("\nNext steps", style="bold")
    step = 1
    if s.connection == "openrouter":
        needed = starter.key_variables(s)
        unset = [n for n in needed if not _env_set(n)]
        if unset:
            console.print(f"  {step}. ", end="")
            what = "your API key" + ("s" if len(unset) > 1 else "")
            if unset == [starter.OPENROUTER_KEY_ENV]:
                what = "your OpenRouter key (https://openrouter.ai/keys)"
            _env_lines(console, unset, what)
            step += 1
        elif needed:
            verb = "is" if len(needed) == 1 else "are"
            console.print(
                f"  {step}. {' and '.join(needed)} {verb} set.", soft_wrap=True
            )
            step += 1
    elif s.connection == "local":
        builtin = providers.BUILTIN[s.server]
        names = [m.split(":", 1)[1] for m in s.models]
        if not up:
            console.print(
                f"  {step}. Start {s.server}: {builtin['start']}", soft_wrap=True
            )
            step += 1
        # As `run` checks: Ollama's `x` is `x:latest`, in any case.
        served = {n.casefold() for n in listed or []}
        missing = [
            m
            for m in names
            if listed is not None
            and not builtin.get("any_model")
            and m.casefold() not in served
            and f"{m}:latest".casefold() not in served
        ]
        if not up and builtin.get("pull"):
            missing = names  # unknown: say how to get them
        for m in missing:
            if builtin.get("pull"):
                how = builtin["pull"].format(model=m)
                console.print(f"  {step}. Get {m}: {how}", soft_wrap=True)
            else:
                console.print(
                    f"  {step}. {s.server} doesn't serve {m}: start it with that"
                    " model, or fix the name in the file.",
                    soft_wrap=True,
                )
            step += 1
        if up and not missing:
            console.print(
                f"  {step}. Nothing to set up: {s.server} runs on this machine, no key"
                " needed.",
                soft_wrap=True,
            )
            step += 1
    else:
        url_vars = re.findall(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", s.base_url or "")
        needed = list(
            dict.fromkeys(
                ([starter.GATEWAY_URL_ENV] if s.base_url is None else url_vars)
                + [starter.GATEWAY_KEY_ENV]
            )
        )
        unset = [n for n in needed if not _env_set(n)]
        if unset:
            console.print(f"  {step}. ", end="")
            what = " and ".join(
                "key" if n == starter.GATEWAY_KEY_ENV else "URL" for n in unset
            )
            _env_lines(
                console, unset, f"your gateway {what}".replace("URL and URL", "URL")
            )
        else:
            verb = "is" if len(needed) == 1 else "are"
            console.print(
                f"  {step}. {' and '.join(needed)} {verb} set.", soft_wrap=True
            )
        step += 1
    if csv_path:
        console.print(
            f"  {step}. Put your test cases in {csv_path}, one row per case; the"
            f" prompts are in {out_path}, under `prompts:`.",
            soft_wrap=True,
        )
    else:
        console.print(
            f"  {step}. Make {out_path} yours: the prompts are under `prompts:`, the"
            " examples under `test_cases:`.",
            soft_wrap=True,
        )
    if s.scorer_file:
        console.print(
            f"     The python check's scorer is {s.scorer_file}, next to it.",
            soft_wrap=True,
        )
    step += 1
    console.print(f"  {step}. Check and run it:")
    console.print(f"       evalblink validate {_shell_path(out_path)}", soft_wrap=True)
    console.print(
        f"       evalblink run {_shell_path(out_path)} --dry-run", soft_wrap=True
    )
    console.print(f"       evalblink run {_shell_path(out_path)}", soft_wrap=True)
    if s.connection != "openrouter":
        console.print(
            "  Several connections in one benchmark (OpenRouter and a local model):"
            " see https://github.com/alexandre-darmon/evalblink/blob/main/examples/mixed.yaml",
            style="dim",
            soft_wrap=True,
        )


def _starter_findings(files):
    """``validate``'s ``(errors, warnings)`` for ``files`` (``[(path, text)]``,
    YAML last) as they will load once written: the other files (a CSV, a
    scorer) are written to a scratch directory and the YAML loaded from there,
    as ``load_config`` does."""
    config = yaml.safe_load(files[-1][1])
    with tempfile.TemporaryDirectory() as scratch:
        for path, text in files[:-1]:
            with open(
                os.path.join(scratch, os.path.basename(path)), "w", encoding="utf-8"
            ) as f:
                f.write(text)
        config, _ = dataset.expand(config, scratch)
        config["_base_dir"] = scratch
        return _validate_config(config)  # while the scorer file exists


def _check_writable(path, yes) -> None:
    """Exit unless ``path`` may be written: not a directory, and new or confirmed."""
    if os.path.isdir(path):
        sys.exit(f"{path} is a directory — pass a file path.")
    if os.path.exists(path):
        if not os.access(path, os.W_OK):
            sys.exit(f"{path} exists and is read-only — pass another path.")
        if yes:
            sys.exit(f"{path} already exists — pass another path.")
        if not Confirm.ask(
            f"{escape(path)} already exists — overwrite?", default=False
        ):
            sys.exit(0)


def _print_findings(console, errors, warnings) -> None:
    """Print validation warnings and errors (plain text: they quote user input)."""
    for w in warnings:
        console.print(f"⚠  {w}", style="yellow")
    for e in errors:
        console.print(f"✗  {e}", style="red")
    if errors:
        console.print(
            f"\nConfig has {len(errors)} error(s) — fix before running.", style="red"
        )


def cmd_validate(args):
    """Lint a benchmark YAML — errors and warnings, no API calls."""
    config = load_config(_config_path(args.benchmark, "validate"), "validate")
    errors, warnings = _validate_config(config)
    console = reporter.make_console()
    _print_findings(console, errors, warnings)
    if errors:
        sys.exit(1)
    console.print("✓  Config is valid", style="green")
    sys.exit(0)


_RUN_DESCRIPTION = "Run a benchmark YAML against all model × prompt combinations."

_RUN_EPILOG = """\
YAML CONFIG KEYS
  name                          required
  models                        list of model IDs (required): OpenRouter ones, or
                                provider:model for a vendor's own API (openai:,
                                anthropic: — its key needed)
                                or a local server — ollama:llama3.2,
                                lmstudio:…, llamacpp:…, vllm:…
  providers                     {name: {base_url, api_key_env, api_key_header,
                                api_key_prefix, headers, ca_bundle, check_models,
                                concurrency, timeout, request_interval, pricing}}:
                                move a built-in server or add an OpenAI-compatible
                                one (a company gateway); ${VAR} reads the
                                environment; pricing: {model or "*": {input,
                                output}}, USD per million tokens
  prompts[].id                  prompt identifier             (required)
  prompts[].template            Jinja2 — use {{ var }}        (required)
  prompts[].system              optional system message
  inference.temperature         default: 0
  inference.max_tokens          default: 100
  inference.top_p / seed        sent as is to candidate calls
  inference.response_format     json_object, or {type: json_schema, json_schema: …}
  inference.extra_body          more request-body fields for candidate calls
  variables                     global key/value pairs injected into templates
  quality_threshold             CI gate 0–100; exit 1 if the best score (unscored
                                cases counted as failures) is below
  gate                          {model, prompt}, either optional: the combos the
                                gate checks instead of the run's best
  concurrency                   parallel requests, 1–100 (default: 5)
  repeats                       runs of each case, 1–100 (default: 1); flags flaky cases
  request_interval              seconds between two requests to a server, 0–3600
                                (default: 0); a provider's own value replaces it
  keep_awake                    default: true; false lets the machine idle-sleep
                                during the run (= --no-keep-awake)
  evaluation                    the scorer of every test case without its own, such
                                as exact_match (or weighted_match's settings, below)
  judge.model                   required for llm_judge
  judge.threshold               default: 0.70
  judge.max_tokens              judge output budget (default: 4096)
  evaluation.quality_threshold  per-case pass threshold 0–1, required for weighted_match
  evaluation.variables          use_case/percent/order weights, required for weighted_match
  test_cases                    list of cases, or {file: cases.csv|.tsv|.jsonl,
                                evaluation: <default>} — columns are fields
                                or template variables
  test_cases[].id               required
  test_cases[].evaluation       exact_match | contains | not_contains | regex |
                                json_match | json_schema | python | llm_judge |
                                weighted_match  (required without a default)
  test_cases[].expected_output  required except for llm_judge and python (a list of
                                texts for contains / not_contains; JSON values for
                                json_match; a JSON Schema for json_schema)
  test_cases[].scorer           python: "scorers.py:function", relative to the YAML
  test_cases[].criteria         required for llm_judge
  test_cases[].reference        optional gold answer injected into the judge prompt
  test_cases[].variables        per-case variables
  test_cases[].tags             list of strings for per-category breakdown
  max_cost_usd                  --dry-run exits 1 if the estimate exceeds this
  advanced_reco                 {model, auto, instructions, max_failures, max_tokens,
                                prompts, variants}: the advisor of `evalblink
                                advanced-reco`; auto: true asks it after each run
                                with a failure; variants: N writes N prompt
                                variants as a new benchmark instead

EXAMPLES
  evalblink run                                  # the only YAML in benchmarks/
  evalblink run benchmarks/classification.yaml
  evalblink run my_benchmark.yaml -m openai/gpt-4o-mini -p v2
  evalblink run my_benchmark.yaml --tag edge_case --limit 5
  evalblink run benchmarks/classification.yaml -v
  evalblink run benchmarks/classification.yaml --no-cache
  evalblink run benchmarks/classification.yaml --dry-run
  evalblink run benchmarks/local_models.yaml     # Ollama on this machine, no API key
"""

_COMPARE_DESCRIPTION = (
    "Diff two run records — quality, cost and latency deltas, no API calls."
)

_COMPARE_EPILOG = """\
OUTPUT COLUMNS
  Model / Prompt  the combo being compared
  Quality Δ       pass-rate change B − A: ↑ / ↓, or stable within ±0.05 pp
  Cost Δ          total cost change per combo (models + judge)
  p50 latency Δ   median latency change, in seconds (— for a record without latency)
  Notes           "within noise" when chance alone could explain the quality Δ;
                  "only in A" / "only in B" when a combo is missing from one run;
                  "pipeline errors 2 → 0" when its error count changed (yellow);
                  "different test cases" when the runs ran other cases (yellow);
                  "no score in either run" when nothing was scored (left out)

--fail-on-regression POINTS (for CI) compares the baseline with the latest
run of its benchmark made after it, and exits 1 when a shared combo's pass
rate (unscored cases counted as failures) drops by more than POINTS, when
that run used other `run` filters than the baseline, when no combo could be
compared or none has a score in either run, or when the runs made after the
baseline are all of other benchmarks (a renamed benchmark). It exits 0 with
a note when no run was made after the baseline.

--detailed also shows per-combo case transitions and a global summary:
  regressed   pass → fail
  improved    fail → pass
  new error   scored → None  (pipeline error, not counted as a regression)
  recovered   None → scored

EXAMPLES
  evalblink compare                                   # latest run vs the previous one, same filters
  evalblink compare results/run_a.json results/run_b.json --detailed
  evalblink compare 2026-10-30_0814 2026-10-30_0815   # run ID prefixes
  evalblink compare baseline.json --fail-on-regression 2   # CI: latest run vs a kept baseline
"""


_RECO_DESCRIPTION = (
    "Send a finished run's failed cases — with the prompts, the inputs, the"
    " expected outputs, the replies and the judge's reasoning — to the advisor"
    " model of the benchmark's advanced_reco block, and get back failure"
    " patterns, general edits and a revised template per prompt."
)

_RECO_EPILOG = """\
CONFIG KEYS (advanced_reco: block of the benchmark YAML)
  model         the advisor: an OpenRouter ID, or provider:model (ollama:…, a
                provider of the config's providers: block); required with auto
  auto          true: `run` asks the advisor after each run (default: false)
  instructions  context for the advisor (your users, constraints to keep)
  max_failures  failed cases sent at most, in turn from each model × prompt
                (default: 30)
  max_tokens    the advisor's output budget (default: 8192)
  prompts       only these prompt ids
  variants      1-5: write that many prompt variants as a new benchmark instead
                of the advice (--variants replaces it; --variants 0: the advice)

The advice is kept general: the test cases are a sample, and a prompt tuned to
them would overfit. Pipeline errors (API, judge or scorer failures) are not
prompt failures: they are counted, never sent. The recommendations are printed
and saved as results/<run>.reco-<model>.md, with the call's tokens and cost.

PROMPT VARIANTS (--variants N)
N rewrites (1-5) of one prompt — the run's best, or --prompt ID — by strategy,
in this order: fix (minimal general edits), concise (about half the length or
less), restructured, then alternatives. They are written into a copy of the
benchmark, <config>.variants.yaml next to it (--out: another name in that
directory; --force: overwrite), with its comments and test cases unchanged; a
report goes to results/<run>.variants-<model>.md. A variant that drops a
variable of the base, or uses one the test cases don't provide, is dropped;
text it shares with a test case is flagged as a possible leak. They come from
these test cases' results: confirm a gain on new inputs before shipping.

EXAMPLES
  evalblink advanced-reco                         # the only YAML in benchmarks/, its latest run
  evalblink advanced-reco benchmarks/my.yaml --run 2026-10-30_0814
  evalblink advanced-reco benchmarks/my.yaml -m ollama:qwen3:8b   # another advisor
  evalblink advanced-reco benchmarks/my.yaml --variants 3         # → benchmarks/my.variants.yaml
  evalblink run benchmarks/my.variants.yaml                       # each variant against the original
"""


EXAMPLES_INIT = """\
EXAMPLES
  evalblink init                         # a few questions, Enter = defaults
  evalblink init evals/support.yaml      # choose the file
  evalblink init --yes                   # no questions: OpenRouter, exact_match
  evalblink init --csv                   # test cases in a spreadsheet, next to the YAML
  evalblink init --yes --connection local --server ollama --models llama3.2 \\
      --checks contains,llm_judge --reco
  evalblink init --yes --connection gateway --models gpt-4o-mini --checks regex
"""


_ROOT_EPILOG = """\
QUICKSTART
  evalblink demo              see what a run reports, from a recorded run (no API key)
  evalblink init              write a starter benchmark (a few questions, Enter = defaults)
                              --csv: with its test cases in a CSV file next to it
  evalblink run --dry-run     estimate its cost (no API key needed)
  evalblink run               run it, then open results/<run>.md

ENVIRONMENT
  OPENROUTER_API_KEY          needed by `run` for OpenRouter models (not for local ones,
                              e.g. ollama:llama3.2); get one at https://openrouter.ai/keys.
                              Also read from a .env file in this directory or a parent.

Run `evalblink <command> -h` for a command's options and examples.
"""


def build_parser():
    parser = argparse.ArgumentParser(
        prog="evalblink",
        description=__doc__,
        epilog=_ROOT_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=__version__)
    # Not required: a bare `evalblink` prints the help and the quickstart.
    subparsers = parser.add_subparsers(dest="command")

    # --- demo ---
    demo_p = subparsers.add_parser(
        "demo",
        help="replay a recorded run: what `run` reports, with no API key",
        description=(
            "Replay a run recorded with evalblink and shipped with it: the results"
            " table (score with its 95% interval, cost, latency), the"
            " recommendations, the quality by tag and the label metrics, as"
            " `evalblink run` prints them. No API key, no network call, no file"
            " written."
        ),
        epilog="""EXAMPLES
  evalblink demo
  uvx evalblink demo                     # without installing evalblink
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    demo_p.set_defaults(func=cmd_demo)

    # --- run ---
    run_p = subparsers.add_parser(
        "run",
        help="run a benchmark config against all model × prompt combinations",
        description=_RUN_DESCRIPTION,
        epilog=_RUN_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    run_p.add_argument(
        "config",
        nargs="?",
        help="path to a benchmark YAML (default: the only YAML in benchmarks/,"
        f" else {DEFAULT_CONFIG})",
    )
    run_p.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print per-test-case detail (response, score, status) during the run",
    )
    run_p.add_argument(
        "--no-cache",
        action="store_true",
        help="bypass the local cache and force fresh API calls (candidate and judge)",
    )
    run_p.add_argument(
        "-m",
        "--model",
        action="append",
        metavar="ID",
        help="only this model (repeatable)",
    )
    run_p.add_argument(
        "-p",
        "--prompt",
        action="append",
        metavar="ID",
        help="only this prompt id (repeatable)",
    )
    run_p.add_argument(
        "-t",
        "--tag",
        action="append",
        metavar="TAG",
        help="only test cases with this tag (repeatable: any of them)",
    )
    run_p.add_argument(
        "-n",
        "--limit",
        type=_positive_int,
        metavar="N",
        help="only the first N test cases (after --tag); all of them if fewer",
    )
    run_p.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "estimate cost from the OpenRouter pricing catalog (local and"
            " gateway models: providers.<name>.pricing, else $0) without"
            " running the benchmark"
        ),
    )
    run_p.add_argument(
        "--no-keep-awake",
        action="store_true",
        help="let the machine idle-sleep during the run (by default evalblink keeps"
        " it awake while it calls models)",
    )
    run_p.set_defaults(func=cmd_run)

    # --- compare ---
    compare_p = subparsers.add_parser(
        "compare",
        help="diff two run records — quality, cost and latency deltas, no API calls",
        description=_COMPARE_DESCRIPTION,
        epilog=_COMPARE_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    compare_p.add_argument(
        "file_a",
        nargs="?",
        metavar="RUN_A",
        help="baseline run: a results JSON path or a run ID (prefix). Alone, it"
        " is compared with the latest run of its benchmark made after it; with"
        " no runs, the latest run is compared with the latest earlier run of its"
        " benchmark with the same filters",
    )
    compare_p.add_argument(
        "file_b",
        nargs="?",
        metavar="RUN_B",
        help="candidate run: a results JSON path or a run ID (prefix)",
    )
    compare_p.add_argument(
        "--fail-on-regression",
        type=_points,
        metavar="POINTS",
        help="exit 1 if a combo's pass rate (unscored cases counted as failures)"
        " drops by more than POINTS; 0 = any drop — for CI",
    )
    compare_p.add_argument(
        "-d",
        "--detailed",
        action="store_true",
        help=(
            "drill into per-test-case transitions and show a global summary "
            "(worst-regressed cases, per-tag net change)"
        ),
    )
    compare_p.set_defaults(func=cmd_compare)

    # --- report ---
    report_p = subparsers.add_parser(
        "report",
        help="regenerate the Markdown report from an existing JSON result file",
        epilog="""EXAMPLES
  evalblink report                       # the latest run
  evalblink report 2026-10-30_0814       # a run ID prefix
  evalblink report results/<run>.json
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    report_p.add_argument(
        "file",
        nargs="?",
        metavar="RUN",
        help="a results JSON path or a run ID (prefix); default: the latest run",
    )
    report_p.set_defaults(func=cmd_report)

    # --- advanced-reco ---
    reco_p = subparsers.add_parser(
        "advanced-reco",
        help="ask a model how to improve a run's prompts from its failed cases",
        description=_RECO_DESCRIPTION,
        epilog=_RECO_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    reco_p.add_argument(
        "config",
        nargs="?",
        help="the benchmark YAML, with its advanced_reco block (default: the only"
        f" YAML in benchmarks/, else {DEFAULT_CONFIG})",
    )
    reco_p.add_argument(
        "-r",
        "--run",
        metavar="RUN",
        help="a results JSON path or a run ID (prefix); default: the latest run"
        " of the benchmark",
    )
    reco_p.add_argument(
        "-m",
        "--model",
        metavar="ID",
        help="another advisor than advanced_reco.model: an OpenRouter ID, or"
        " provider:model",
    )
    reco_p.add_argument(
        "--variants",
        metavar="N",
        type=_variants_count,
        help=f"write N variants (1–{reco.MAX_VARIANTS}) of one prompt as a new"
        " benchmark instead of the advice: fix, concise, restructured, then"
        " alternatives (default: advanced_reco.variants; 0: the advice even"
        " when that is set)",
    )
    reco_p.add_argument(
        "-p",
        "--prompt",
        metavar="ID",
        help="with --variants: the prompt to vary, any prompt of the config"
        " that ran (default: the run's best, within advanced_reco.prompts)",
    )
    reco_p.add_argument(
        "-o",
        "--out",
        metavar="PATH",
        help="with --variants: the new benchmark, in the config's directory"
        " (default: <config>.variants.yaml next to it)",
    )
    reco_p.add_argument(
        "--force",
        action="store_true",
        help="with --variants: overwrite the new benchmark if it exists",
    )
    reco_p.add_argument(
        "--no-cache",
        action="store_true",
        help="bypass the local cache and force a fresh call",
    )
    reco_p.add_argument(
        "--no-keep-awake",
        action="store_true",
        help="let the machine idle-sleep during the advisor call (kept awake by"
        " default)",
    )
    reco_p.set_defaults(func=cmd_advanced_reco)

    # --- history ---
    history_p = subparsers.add_parser(
        "history",
        help="list all past runs in the results/ directory",
        epilog="""EXAMPLES
  evalblink history
  evalblink report <run-id>    # regenerate one run's Markdown
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    history_p.set_defaults(func=cmd_history)

    # --- init ---
    init_p = subparsers.add_parser(
        "init",
        help="write a working starter benchmark (a few questions)",
        description="Ask a name, how the models are reached (OpenRouter, a local"
        " server, a company gateway), the models, the checks to show and whether"
        " to ask an advisor after each run; then write a commented benchmark that"
        " validates and runs as-is, with two prompts to compare (v1 short, v2 with"
        " explicit definitions and rules) and eight example test cases (clear"
        " ones, two ambiguous, one meant to fail), and print what is left to set"
        " up.",
        epilog=EXAMPLES_INIT,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    init_p.add_argument(
        "path",
        nargs="?",
        help="output file (default: benchmarks/<name>.yaml)",
    )
    init_p.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="no questions: the answers come from the options below, else the"
        " defaults (OpenRouter, the default model, exact_match, no advisor)",
    )
    init_p.add_argument(
        "--connection",
        choices=list(starter.CONNECTIONS),
        help="how the models are reached (default: asked, or openrouter)",
    )
    init_p.add_argument(
        "--server",
        choices=list(starter.SERVERS),
        help="with --connection local: the server (default: asked, or ollama)",
    )
    init_p.add_argument(
        "--url",
        help="with --connection gateway: its base URL (default: asked, or"
        " ${GATEWAY_URL} from the environment)",
    )
    init_p.add_argument(
        "--models",
        help="comma-separated models to compare (local and gateway: their own"
        " names, without the prefix)",
    )
    init_p.add_argument(
        "--checks",
        help="comma-separated checks for the examples: "
        + ", ".join(starter.CHECKS)
        + " (default: asked, or exact_match)",
    )
    init_p.add_argument(
        "--reco",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="ask an advisor model for prompt advice after each run"
        " (advanced_reco.auto; default: asked, or no)",
    )
    init_p.add_argument(
        "--csv",
        action="store_true",
        help="put the test cases in a CSV file next to the YAML, to edit in a"
        " spreadsheet (support.yaml → support.csv)",
    )
    init_p.set_defaults(func=cmd_init)

    # --- models ---
    models_p = subparsers.add_parser(
        "models",
        help="list available OpenRouter models and their pricing",
        epilog="""EXAMPLES
  evalblink models --free --text         # free text models
  evalblink models --provider anthropic
  evalblink models --min-context 100k
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    models_p.add_argument(
        "--provider",
        metavar="NAME",
        help="filter by provider prefix, e.g. 'anthropic'",
    )
    models_p.add_argument(
        "--free",
        action="store_true",
        help="show only free (zero-cost) models",
    )
    models_p.add_argument(
        "--text",
        action="store_true",
        help="show only text models (text in, text-only out)",
    )
    models_p.add_argument(
        "--min-context",
        metavar="N",
        type=_parse_context,
        help="minimum context window, e.g. '100k' or '131072'",
    )
    models_p.add_argument(
        "--no-cache",
        action="store_true",
        help="bypass the 24h model catalog cache and fetch fresh data",
    )
    models_p.set_defaults(func=cmd_models)

    # --- validate ---
    validate_p = subparsers.add_parser(
        "validate",
        help="lint a benchmark YAML — errors and warnings, no API calls",
        epilog="""EXAMPLES
  evalblink validate                     # the only YAML in benchmarks/
  evalblink validate benchmarks/my-benchmark.yaml
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    validate_p.add_argument(
        "benchmark",
        nargs="?",
        metavar="FILE",
        help="path to a benchmark YAML (default: the only YAML in benchmarks/,"
        f" else {DEFAULT_CONFIG})",
    )
    validate_p.set_defaults(func=cmd_validate)

    # --- cache ---
    cache_p = subparsers.add_parser(
        "cache",
        help="manage the local response cache",
        epilog="""EXAMPLES
  evalblink cache stats
  evalblink cache clear --yes            # keep the model catalog
  evalblink cache clear --yes --all
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    cache_sub = cache_p.add_subparsers(dest="cache_command", required=True)

    stats_p = cache_sub.add_parser("stats", help="show entry count and total size")
    stats_p.set_defaults(func=cmd_cache_stats)

    clear_p = cache_sub.add_parser("clear", help="delete all cached responses")
    clear_p.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="actually delete (without it, only the entry count is printed)",
    )
    clear_p.add_argument(
        "--all",
        action="store_true",
        help="also delete the cached model catalog (refetched on next use)",
    )
    clear_p.set_defaults(func=cmd_cache_clear)

    return parser


def main(argv=None):
    # Names, ids and model output may carry lone surrogates (a "\\ud800" YAML or
    # JSON escape), and a cp1252 pipe can't encode emoji; never let printing one
    # abort a command.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):  # not a TextIOWrapper (redirected)
            pass
    # The .env next to the user's benchmarks — not the installed package's dir.
    # utf-8-sig: a Windows editor's BOM would otherwise become part of the key name.
    try:
        load_dotenv(find_dotenv(usecwd=True), encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"⚠️  Ignoring .env: {exc} (save it as UTF-8).", file=sys.stderr)
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        sys.exit(0)
    try:
        args.func(args)
    except KeyboardInterrupt:
        sys.stdout.flush()  # so the message below comes last
        print("\nInterrupted — no results written.", file=sys.stderr)
        sys.stderr.flush()
        # Skip joining worker threads still blocked in an HTTP read (up to the
        # 120 s timeout); there is nothing left to write.
        awake.release()
        os._exit(130)
    except EOFError:  # `init` with stdin closed
        sys.exit("\nNo input — aborted.")
    except openrouter.ClientSetupError as exc:  # bad proxy URL or SSL_CERT_FILE
        sys.exit(f"✗  {exc}")


if __name__ == "__main__":
    main()
