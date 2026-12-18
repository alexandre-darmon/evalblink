"""Static validation for benchmark YAML configs — no API calls.

The one side effect: a ``python`` case's scorer file is imported, to check that
its function exists (each file once per process).
"""

from __future__ import annotations

import difflib
import importlib.util
import json
import os
import re
from urllib.parse import urlsplit, urlunsplit

import jinja2
import jinja2.meta

from . import providers, reco
from .dataset import JUDGE_KEYS, judge_setting, settle
from .evaluator import TEXT_CHECKS, ScorerError, load_scorer, plain_text, schema_problem
from .openrouter import is_number as _is_number
from .openrouter import json_problem
from .runner import JINJA_ENV, render_template, request_params
from .schemas import DEFAULT_MAX_TOKENS, DEFAULT_TEMPERATURE, setting

KNOWN_EVAL_TYPES = {
    *TEXT_CHECKS,
    "json_match",
    "json_schema",
    "python",
    "weighted_match",
    "llm_judge",
}
# Hardcoded in ``evaluator.weighted_match`` — every one must be weighted.
WEIGHTED_DIMENSIONS = ("use_case", "percent", "order")

# Weights such as 0.33 / 0.33 / 0.33 are meant to sum to 1.
WEIGHT_SUM_MARGIN = 0.02

# httpx's default pool holds 100 connections; more workers would only queue
# (and time out) on it.
MAX_CONCURRENCY = 100
# Each repeat is a paid call per model × prompt × test case.
MAX_REPEATS = 100
# `request_interval`, in seconds: above a minute it is likely meant in
# milliseconds (warning); above an hour it is refused.
MAX_REQUEST_INTERVAL = 3600
LONG_REQUEST_INTERVAL = 60

_SINGLE_BRACE_RE = re.compile(r"(?<!\{)\{(\w+)\}(?!\})")

# Every key the pipeline reads, per section. A misspelled key is otherwise
# silently ignored — `qualty_threshold:` would turn the CI gate off.
KNOWN_KEYS = {
    "": {
        "name",
        "models",
        "prompts",
        "test_cases",
        "variables",
        "inference",
        "evaluation",
        "judge",
        "quality_threshold",
        "gate",
        "concurrency",
        "max_cost_usd",
        "repeats",
        "request_interval",
        "providers",
        "advanced_reco",
        "keep_awake",
    },
    "providers.*": providers.KEYS,
    "advanced_reco": reco.KEYS,
    "inference": {
        "temperature",
        "max_tokens",
        "top_p",
        "seed",
        "response_format",
        "extra_body",
    },
    "evaluation": {
        "judge_model",
        "judge_threshold",
        "judge_max_tokens",
        "quality_threshold",
        "variables",
    },
    "evaluation.variables[]": {"name", "weight", "tolerance"},
    "judge": set(JUDGE_KEYS),
    "gate": {"model", "prompt"},
    "prompts[]": {"id", "template", "system"},
    "test_cases[]": {
        "id",
        "evaluation",
        "variables",
        "expected_output",
        "criteria",
        "reference",
        "tags",
        "scorer",  # python: "scorers.py:function"
        "human_score",  # collected now, read by the planned `calibrate`
    },
}


# How close an unknown key must be to a known one to count as a typo of it:
# `max_token` and `judge_treshold` are, `top_k` (next to `top_p`) is not.
TYPO_RATIO = 0.85


def _is_typo(name: str, known: str) -> bool:
    """Whether ``name`` is ``known`` misspelled, or written ``maxTokens``."""
    a, b = (re.sub(r"[-_ ]", "", key).lower() for key in (name, known))
    return difflib.SequenceMatcher(None, a, b).ratio() >= TYPO_RATIO


def _user_keys(mapping: dict) -> list:
    """The keys evalblink reads: not the free ``_`` / ``x-`` ones."""
    return [k for k in mapping if not str(k).startswith(("_", "x-"))]


def _unknown_keys(config: dict) -> tuple[list[str], list[str]]:
    """Errors for unknown top-level keys, warnings for unknown nested ones.

    A misspelled ``inference`` or ``evaluation`` key is an error too: the
    default used instead (100 output tokens) would be paid for on every call.
    Not when the real key is set too (``max_tokens_2`` next to ``max_tokens``).

    Keys starting with ``_`` or ``x-`` are free for the user (YAML anchors,
    notes), as in docker-compose.
    """
    errors: list[str] = []
    warnings: list[str] = []

    def check(mapping, section, where, out, typos=None):
        if not isinstance(mapping, dict):
            return
        known = KNOWN_KEYS[section]
        for key in mapping:
            name = str(key)
            if name in known or name.startswith(("_", "x-")):
                continue
            if section == "evaluation" and name == "judge":
                out.append(
                    "evaluation: 'judge' is a block of its own — move it to the"
                    " top level, next to 'evaluation'"
                )
                continue
            typo_of = [k for k in sorted(known) if _is_typo(name, k)]
            close = difflib.get_close_matches(name, known, n=1) or typo_of
            hint = f" — did you mean '{close[0]}'?" if close else ""
            misspelled = any(mapping.get(k) is None for k in typo_of)
            dest = typos if typos is not None and misspelled else out
            dest.append(f"{where}unknown key '{name}'{hint}")

    check(config, "", "", errors)
    check(config.get("inference"), "inference", "inference: ", warnings, errors)
    evaluation = config.get("evaluation")
    check(evaluation, "evaluation", "evaluation: ", warnings, errors)
    if isinstance(evaluation, dict) and isinstance(evaluation.get("variables"), list):
        for i, var in enumerate(evaluation["variables"]):
            check(
                var, "evaluation.variables[]", f"evaluation.variables[{i}]: ", warnings
            )
    check(config.get("gate"), "gate", "gate: ", errors)
    check(config.get("judge"), "judge", "judge: ", errors)
    # A misspelled `auto` would silently turn the advisor off: an error.
    check(config.get("advanced_reco"), "advanced_reco", "advanced_reco: ", errors)
    block = config.get("providers")
    for name, settings in block.items() if isinstance(block, dict) else []:
        check(settings, "providers.*", f"providers.{name}: ", warnings)
    for section, field in (("prompts[]", "prompts"), ("test_cases[]", "test_cases")):
        items = config.get(field)
        for i, item in enumerate(items if isinstance(items, list) else []):
            if isinstance(item, dict):
                item_id = item.get("id")
                label = f"'{item_id}'" if isinstance(item_id, str) and item_id else i
                check(item, section, f"{field}[{label}]: ", warnings)
    return errors, warnings


def _template_vars(text: str) -> set[str]:
    """Return variable names used in a Jinja2 template, including filtered ones.

    Raises ``jinja2.TemplateSyntaxError`` on a malformed template.
    """
    return jinja2.meta.find_undeclared_variables(JINJA_ENV.parse(text))


def _hashable(value) -> bool:
    """weighted_match keys labels by ``use_case``; a YAML list/map/set can't be one."""
    try:
        hash(value)
    except TypeError:
        return False
    return True


def _mapping(value, label: str, errors: list[str]) -> dict:
    """``value`` as a dict: ``None`` reads as absent, any other non-mapping errors."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        errors.append(
            f"'{label}' must be a mapping of key: value pairs"
            f" (got {type(value).__name__})"
        )
        return {}
    return value


def _provider_problem(model: str, config: dict) -> str | None:
    """Why ``model``'s provider prefix is unusable (``olama:llama3.2``), or ``None``."""
    name, _ = providers.split(model)
    names = providers.known(config.get("providers"))
    if name is None or name in names:
        return None
    close = difflib.get_close_matches(name, names, n=1)
    hint = f" — did you mean '{close[0]}:'?" if close else "."
    return (
        f"'{model}' names an unknown provider '{name}'{hint} Built in:"
        f" {', '.join(sorted({*providers.BUILTIN, *providers.CLOUD}))}; add others under `providers:`"
        " (an OpenRouter id has a vendor/ before any colon)"
    )


# Request-body fields `inference.extra_body` may not set, and why.
_RESERVED_BODY = {
    "model": "set from `models`",
    "messages": "built from the prompt",
    "temperature": "use inference.temperature",
    "max_tokens": "use inference.max_tokens",
    "top_p": "use inference.top_p",
    "seed": "use inference.seed",
    "response_format": "use inference.response_format",
    "stream": "streamed replies are not supported",
}
# Headers httpx sets from the request itself.
_RESERVED_HEADERS = {"content-type", "content-length", "host", "transfer-encoding"}
# The end of a full endpoint URL pasted as `base_url`.
_ENDPOINT_PATH = re.compile(r"/(chat/completions|completions|models)/*$")
_RESPONSE_FORMATS = {"text", "json_object", "json_schema"}


def _check_inference(inference: dict, errors: list[str]) -> None:
    """``top_p``, ``seed``, ``response_format`` and ``extra_body``."""
    before = len(errors)
    top_p = inference.get("top_p")
    if top_p is not None and not (_is_number(top_p) and 0 <= top_p <= 1):
        errors.append(f"inference.top_p must be a number from 0 to 1 (got {top_p!r})")
    seed = inference.get("seed")
    if seed is not None and not (_is_number(seed) and isinstance(seed, int)):
        errors.append(f"inference.seed must be a whole number (got {seed!r})")
    fmt = inference.get("response_format")
    if isinstance(fmt, str):
        if fmt not in ("text", "json_object"):
            errors.append(
                "inference.response_format must be text, json_object, or a mapping"
                f" like {{type: json_schema, json_schema: {{name, schema}}}} (got {fmt!r})"
            )
    elif isinstance(fmt, dict):
        kind = fmt.get("type")
        if not isinstance(kind, str) or kind not in _RESPONSE_FORMATS:
            errors.append(
                "inference.response_format.type must be one of"
                f" {', '.join(sorted(_RESPONSE_FORMATS))} (got {kind!r})"
            )
        elif kind == "json_schema":
            spec = fmt.get("json_schema")
            if not isinstance(spec, dict):
                errors.append(
                    "inference.response_format.json_schema must be a mapping with"
                    " `name` and `schema`"
                )
            else:
                if not isinstance(spec.get("name"), str) or not spec["name"]:
                    errors.append(
                        "inference.response_format.json_schema.name must be a"
                        " non-empty string"
                    )
                schema = spec.get("schema")
                # schema_problem's text starts with its own verb ("is not a
                # valid JSON Schema: …"), as in the json_schema case message.
                problem = (
                    schema_problem(schema)
                    if isinstance(schema, dict)
                    else "must be a mapping (a JSON Schema object)"
                )
                if problem:
                    errors.append(
                        f"inference.response_format.json_schema.schema {problem}"
                    )
    elif fmt is not None:
        errors.append(
            "inference.response_format must be text, json_object, or a mapping"
            f" (got {fmt!r})"
        )
    extra = inference.get("extra_body")
    if extra is not None and not isinstance(extra, dict):
        errors.append(
            f"inference.extra_body must be a mapping of request fields (got {extra!r})"
        )
    for key in extra if isinstance(extra, dict) else []:
        if not isinstance(key, str):
            errors.append(
                f"inference.extra_body: field names are strings (got {key!r})"
            )
        elif key in _RESERVED_BODY:
            errors.append(f"inference.extra_body.{key}: {_RESERVED_BODY[key]}")
    if len(errors) == before:
        # The body is sent as JSON: a YAML date or .nan would fail every call.
        try:
            json_problem(request_params(inference))
        except (TypeError, ValueError, RecursionError) as exc:
            errors.append(
                "inference.extra_body / response_format must hold plain JSON"
                " values — quote dates, use finite numbers, text keys only"
                f" ({type(exc).__name__}: {str(exc)[:120]})"
            )


def _url_problem(base_url) -> str | None:
    """Why ``base_url`` (expanded when its variables are set) can't be one."""
    if not isinstance(base_url, str):
        return "not text"
    url = _probe(base_url)
    if url is None:  # only the run knows a ${VAR} that is unset here
        return None
    problem = providers.url_problem(url.rstrip("/"))
    if problem and url != base_url:
        problem += " once its ${VAR} are expanded"
    return problem


def _probe(text: str) -> str | None:
    """``text`` with its ``${VAR}`` expanded from the environment, or ``None``
    when one is unset (then only the run can check it)."""
    try:
        return providers.expand(text, "")
    except providers.ProviderError:
        return None


def _bare_vars(where: str, text, warnings: list[str]) -> None:
    """Warn on ``$VAR`` written without braces, which is sent as is."""
    if isinstance(text, str):
        bare = re.findall(
            r"(?<!\$)\$([A-Za-z_][A-Za-z0-9_]*)", providers.VAR.sub("", text)
        )
        if bare:
            warnings.append(
                f"{where} has ${bare[0]}, which is sent as is: write ${{{bare[0]}}}"
                " to read the environment variable"
            )


def _check_gateway(where: str, settings: dict, config: dict, errors, warnings) -> None:
    """The keys for a server behind auth or a company CA: ``api_key_header``,
    ``api_key_prefix``, ``headers``, ``ca_bundle``, ``check_models``; and the
    usual ``base_url`` mistakes."""
    base_url = settings.get("base_url")
    if isinstance(base_url, str):
        _bare_vars(f"{where}.base_url", base_url, warnings)
    url = _probe(base_url) if isinstance(base_url, str) else None
    if url is not None and not _url_problem(base_url):
        parts = urlsplit(url)
        match = _ENDPOINT_PATH.search(parts.path)
        if match:
            root = urlunsplit(
                parts._replace(path=parts.path[: match.start()].rstrip("/"))
            )
            # A URL read from ${VAR} may hold a secret: name the fix, not the URL.
            fix = (
                f": {providers.shown_url(root)}"
                if url == base_url
                else f" — remove /{match.group(1)} from the end"
            )
            errors.append(
                f"{where}.base_url is the API root, without"
                f" /{match.group(1)}{fix} (evalblink adds the path)"
            )
        authorization = (
            settings.get("api_key_env")
            and str(settings.get("api_key_header") or "Authorization").lower()
            == "authorization"
        ) or any(
            str(h).lower() == "authorization"
            for h in (
                settings.get("headers") or {}
                if isinstance(settings.get("headers"), dict)
                else {}
            )
        )
        if (parts.username or parts.password) and authorization:
            errors.append(
                f"{where}: a user:password in base_url is sent as Basic auth in"
                " Authorization, and replaces the key or header you set there —"
                " keep one (api_key_header: X-API-Key moves the key elsewhere)"
            )
        sends_secrets = (
            settings.get("api_key_env")
            or settings.get("headers")
            or parts.username
            or parts.password
        )
        if (
            parts.scheme.lower() == "http"
            and sends_secrets
            and not providers.is_loopback(url)
        ):
            warnings.append(
                f"{where}.base_url is plain http: the credentials, headers and"
                " prompts cross the network unencrypted. Use https if the"
                " server has it"
            )
    has_key = bool(settings.get("api_key_env"))
    header = settings.get("api_key_header")
    if header is not None and not (
        isinstance(header, str) and providers.HEADER_NAME.match(header)
    ):
        errors.append(
            f"{where}.api_key_header must be an HTTP header name like X-API-Key"
            f" (got {header!r})"
        )
        header = None
    prefix = settings.get("api_key_prefix")
    if prefix is not None and not (
        isinstance(prefix, str)
        and prefix.isascii()
        and not providers.has_control(prefix.strip())
    ):
        errors.append(
            f'{where}.api_key_prefix must be one line of text like Bearer, or ""'
            f" for none (got {prefix!r})"
        )
    for key in ("api_key_header", "api_key_prefix"):
        if settings.get(key) is not None and not has_key:
            warnings.append(f"{where}.{key} has no effect without api_key_env")
    key_header = (header or "Authorization").lower() if has_key else None
    headers = settings.get("headers")
    if headers is not None and not isinstance(headers, dict):
        errors.append(
            f"{where}.headers must be a mapping of header name → value"
            f" (got {headers!r})"
        )
        headers = {}
    for name, value in (headers or {}).items():
        at = f"{where}.headers.{name}"
        if not (isinstance(name, str) and providers.HEADER_NAME.match(name)):
            errors.append(f"{where}.headers: {name!r} is not an HTTP header name")
            continue
        if name.lower() in _RESERVED_HEADERS:
            errors.append(f"{at}: evalblink sets {name} itself")
        elif name.lower() == key_header:
            errors.append(
                f"{at}: api_key_env already sends the key in {name} — keep one"
            )
        if not isinstance(value, str):
            errors.append(
                f'{at} must be text — quote it, e.g. "{value}" (got {value!r})'
            )
            continue
        _bare_vars(at, value, warnings)
        if not value.isascii():
            errors.append(f"{at} contains a non-ASCII character")
        elif providers.has_control(value.strip()):
            errors.append(
                f"{at} has a line break or control character inside it: write"
                " the value on one line"
            )
    ca = settings.get("ca_bundle")
    if ca is not None:
        if not (isinstance(ca, str) and ca.strip()):
            errors.append(
                f"{where}.ca_bundle must be the path of a PEM file, or system"
                f" (got {ca!r})"
            )
        elif ca == providers.SYSTEM_CA:
            if importlib.util.find_spec("truststore") is None:
                warnings.append(
                    f"{where}.ca_bundle: system needs the truststore package:"
                    ' pip install "evalblink[truststore]"'
                )
        else:
            _bare_vars(f"{where}.ca_bundle", ca, warnings)
            path = _probe(ca)
            if path is not None:
                base = settings.get("_base_dir") or config.get("_base_dir") or ""
                full = os.path.join(base, os.path.expanduser(path))
                if not os.path.isfile(full):
                    errors.append(f"{where}.ca_bundle: no file at {full}")
    check_models = settings.get("check_models")
    if check_models is not None and not isinstance(check_models, bool):
        errors.append(
            f"{where}.check_models must be true or false (got {check_models!r})"
        )


def _provider_models(models, name: str) -> list[str]:
    """The model names (prefix removed) among ``models`` that ``name`` serves."""
    out = []
    for model in models:
        prefix, rest = providers.split(model) if isinstance(model, str) else (None, "")
        if prefix == name and rest not in out:
            out.append(rest)
    return out


def _check_pricing(
    where: str,
    name: str,
    pricing,
    config: dict,
    errors: list[str],
    warnings: list[str],
) -> None:
    """``providers.<name>.pricing``: ``{model: {input, output}}``, USD per
    million tokens, ``"*"`` for every model not listed."""
    where = f"{where}.pricing"
    if not isinstance(pricing, dict):
        errors.append(
            f"{where} must be a mapping of model → {{input, output}} (USD per"
            f" million tokens), e.g. gpt-4o: {{input: 2.50, output: 10.00}}"
            f" (got {type(pricing).__name__})"
        )
        return
    valid = True
    for model, entry in pricing.items():
        if not isinstance(model, str):
            errors.append(
                f"{where}: a model name must be text — quote it (got {model!r})"
            )
            valid = False
            continue
        if not model:
            errors.append(
                f"{where}: an empty model name — use the name the server knows,"
                ' or "*" for every model'
            )
            valid = False
            continue
        if entry is None:  # a null entry counts as absent, like a null setting
            continue
        at = f"{where}.{model}"
        if not isinstance(entry, dict):
            errors.append(
                f"{at} must be {{input: <USD>, output: <USD>}} per million tokens"
                f" (got {entry!r})"
            )
            valid = False
            continue
        for key in entry:
            if key not in providers.PRICE_KEYS:
                close = difflib.get_close_matches(str(key), providers.PRICE_KEYS, n=1)
                hint = f" — did you mean '{close[0]}'?" if close else ""
                errors.append(
                    f"{at}: unknown key '{key}'{hint} (only input and output)"
                )
                valid = False
        for key in providers.PRICE_KEYS:
            value = entry.get(key)
            if value is None:
                errors.append(f"{at}.{key} is required: USD per million {key} tokens")
                valid = False
            elif not (_is_number(value) and value >= 0):
                errors.append(
                    f"{at}.{key} must be a number of USD per million tokens,"
                    f" 0 or more (got {value!r})"
                )
                valid = False
    if not valid:
        return
    # Every model the config names with this provider (the advisor even
    # without `auto`: `advanced-reco` calls it), and those a run calls.
    reco_block = config.get("advanced_reco")
    named = [
        *(config.get("models") if isinstance(config.get("models"), list) else []),
        (config.get("evaluation") or {}).get("judge_model")
        if isinstance(config.get("evaluation"), dict)
        else None,
        reco_block.get("model") if isinstance(reco_block, dict) else None,
    ]
    used = _provider_models(named, name)
    for model, entry in pricing.items():
        if entry is None or model == providers.ANY_MODEL or model in used:
            continue
        close = difflib.get_close_matches(model, used, n=1)
        hint = f" — did you mean '{close[0]}'?" if close else ""
        warnings.append(
            f"{where}.{model}: no {name}:{model} in models, the judge or the"
            f" advisor, so this price is never used{hint}"
        )
    if pricing.get(providers.ANY_MODEL) is not None:
        return
    if providers.is_cloud(name, (config.get("providers") or {}).get(name)):
        return  # priced from OpenRouter's catalog; `run` says when it can't be
    for model in _provider_models(providers.called_models(config), name):
        if pricing.get(model) is None:
            warnings.append(
                f'{name}:{model} has no price in {where} (and no "*" entry):'
                " its cost is unknown in --dry-run, and only what the server"
                " reports in a run"
            )


def _check_providers(config: dict, errors: list[str], warnings: list[str]) -> None:
    """The ``providers:`` block, and every model's provider prefix."""
    block = config.get("providers")
    if block is not None and not isinstance(block, dict):
        errors.append(
            "providers must be a mapping of name → {base_url, …}"
            f" (got {type(block).__name__})"
        )
        block = {}
    for name, settings in (block or {}).items():
        where = f"providers.{name}"
        if not isinstance(name, str) or not providers.NAME.match(name):
            errors.append(
                f"{where}: a provider name is lowercase letters, digits, '-' or '_'"
                " (it is the model id prefix, as in ollama:llama3.2)"
            )
            continue
        if name == providers.OPENROUTER:
            errors.append(
                f"{where}: 'openrouter' is reserved — OpenRouter ids need no prefix"
            )
            continue
        if settings is None:  # `ollama:` alone keeps the built-in settings
            settings = {}
        if not isinstance(settings, dict):
            errors.append(f"{where} must be a mapping (got {settings!r})")
            continue
        base_url = settings.get("base_url")
        if base_url is None and name not in {**providers.BUILTIN, **providers.CLOUD}:
            errors.append(
                f"{where}: base_url is required, e.g. http://localhost:8000/v1"
            )
        elif base_url is not None:
            problem = _url_problem(base_url)
            if problem:
                shown = (
                    providers.shown_url(base_url)
                    if isinstance(base_url, str)
                    else base_url
                )
                errors.append(
                    f"{where}.base_url must be an http(s) URL like"
                    f" http://localhost:11434/v1 (got {shown!r}: {problem})"
                )
        key_env = settings.get("api_key_env")
        if key_env is not None and not (
            isinstance(key_env, str)
            and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key_env)
        ):
            # Never echo it: it may be the key itself, pasted by mistake.
            named = re.fullmatch(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?", str(key_env))
            errors.append(
                f"{where}.api_key_env is the variable's name: write {named.group(1)},"
                " not ${…}"
                if named
                else f"{where}.api_key_env must be the name of an environment"
                " variable, like CUSTOM_API_KEY — not the key itself"
                f" (got a {type(key_env).__name__})"
            )
        concurrency = settings.get("concurrency")
        run_concurrency = config.get("concurrency")
        if run_concurrency is None:
            run_concurrency = 5
        if (
            isinstance(concurrency, int)
            and isinstance(run_concurrency, int)
            and concurrency > run_concurrency
        ):
            warnings.append(
                f"{where}.concurrency ({concurrency}) is above the run's"
                f" concurrency ({run_concurrency}), which caps it: raise the"
                " top-level `concurrency` too"
            )
        if concurrency is not None and not (
            _is_number(concurrency)
            and isinstance(concurrency, int)
            and not isinstance(concurrency, bool)
            and 1 <= concurrency <= MAX_CONCURRENCY
        ):
            errors.append(
                f"{where}.concurrency must be a whole number from 1 to"
                f" {MAX_CONCURRENCY} (got {concurrency!r})"
            )
        timeout = settings.get("timeout")
        if timeout is not None and not (_is_number(timeout) and timeout > 0):
            errors.append(
                f"{where}.timeout must be a number of seconds above 0 (got {timeout!r})"
            )
        _check_interval(
            f"{where}.request_interval",
            settings.get("request_interval"),
            errors,
            warnings,
        )
        # A vendor's API has its key variable without the entry naming it.
        cloud = providers.CLOUD[name] if providers.is_cloud(name, settings) else {}
        if cloud and settings.get("api_key_env") is None:
            settings = {**settings, "api_key_env": cloud["api_key_env"]}
        _check_gateway(where, settings, config, errors, warnings)
        if settings.get("pricing") is not None:
            _check_pricing(where, name, settings["pricing"], config, errors, warnings)
    models = config.get("models")
    for i, model in enumerate(models if isinstance(models, list) else []):
        if isinstance(model, str):
            problem = _provider_problem(model, config)
            if problem:
                errors.append(f"models[{i}]: {problem}")


def _check_advanced_reco(config: dict, prompt_ids: set, errors: list[str]) -> None:
    """The ``advanced_reco:`` block: the advisor ``advanced-reco`` (and, with
    ``auto: true``, ``run``) asks for prompt recommendations."""
    block = _mapping(config.get("advanced_reco"), "advanced_reco", errors)
    if not block:
        return
    model = block.get("model")
    if model is None:
        if block.get("auto") is True:
            errors.append("advanced_reco.model is required with auto: true")
    elif not isinstance(model, str) or not model:
        errors.append(f"advanced_reco.model must be a model ID string (got {model!r})")
    else:
        problem = _provider_problem(model, config)
        if problem:
            errors.append(f"advanced_reco.model: {problem}")
    auto = block.get("auto")
    if auto is not None and not isinstance(auto, bool):
        errors.append(f"advanced_reco.auto must be true or false (got {auto!r})")
    instructions = block.get("instructions")
    if instructions is not None and not isinstance(instructions, str):
        errors.append("advanced_reco.instructions must be a text")
    for key in ("max_failures", "max_tokens"):
        value = block.get(key)
        if value is not None and not (
            _is_number(value) and isinstance(value, int) and value > 0
        ):
            errors.append(
                f"advanced_reco.{key} must be a positive whole number (got {value!r})"
            )
    variants = block.get("variants")
    if variants is not None and not (
        _is_number(variants)
        and isinstance(variants, int)
        and 1 <= variants <= reco.MAX_VARIANTS
    ):
        errors.append(
            f"advanced_reco.variants must be a whole number from 1 to"
            f" {reco.MAX_VARIANTS} (got {variants!r})"
        )
    wanted = block.get("prompts")
    if wanted is not None:
        if not isinstance(wanted, list) or not wanted:
            errors.append("advanced_reco.prompts must be a list of prompt ids")
        else:
            for pid in wanted:
                if not (isinstance(pid, str) and pid in prompt_ids):
                    errors.append(
                        f"advanced_reco.prompts: {pid!r} is not one of the config's"
                        " prompts"
                    )


def _check_interval(where: str, value, errors: list, warnings: list) -> None:
    """``request_interval`` (top-level or a provider's): seconds from 0 to
    ``MAX_REQUEST_INTERVAL``; a value above a minute is likely milliseconds."""
    if value is None:
        return
    if not (_is_number(value) and 0 <= value <= MAX_REQUEST_INTERVAL):
        errors.append(
            f"{where} must be a number of seconds from 0 to {MAX_REQUEST_INTERVAL}"
            f" (got {value!r})"
        )
    elif value > LONG_REQUEST_INTERVAL:
        warnings.append(
            f"{where} is in seconds: {value:g} waits {value / 60:.3g} minutes"
            " between two requests to a server (3 for 3 seconds)"
        )


# The case fields only some modes read, and those modes. A Python scorer gets
# the whole case, so nothing in it is unused.
CASE_FIELD_MODES = {
    "criteria": {"llm_judge", "python"},
    "reference": {"llm_judge", "python"},
    "scorer": {"python"},
    "expected_output": KNOWN_EVAL_TYPES - {"llm_judge"},
}
# What to do with a field its mode doesn't read, when there is a likely intent.
_UNREAD_HINTS = {
    ("expected_output", "llm_judge"): "put the ideal answer in 'reference'",
}


def _is_set(value) -> bool:
    return value is not None and value != "" and value != [] and value != {}


def _unused_settings(config: dict) -> list[str]:
    """Warnings for valid settings that nothing reads in this benchmark."""
    cases = config.get("test_cases")
    cases = [c for c in cases if isinstance(c, dict)] if isinstance(cases, list) else []
    evaluation = config.get("evaluation")
    evaluation = evaluation if isinstance(evaluation, dict) else {}
    modes = [c.get("evaluation") for c in cases]
    if not modes or not all(
        isinstance(m, str) and m in KNOWN_EVAL_TYPES for m in modes
    ):
        return []  # a mode is missing or misspelled: reported on its own
    warnings = []
    for mode, keys in (
        # judge_model alone is harmless: a file can keep it for later.
        ("llm_judge", ("judge_threshold", "judge_max_tokens")),
        ("weighted_match", ("quality_threshold", "variables")),
    ):
        unused = [key for key in keys if _is_set(evaluation.get(key))]
        if mode in modes or not unused:
            continue
        if mode == "llm_judge":
            judge = config.get("judge")
            judge = judge if isinstance(judge, dict) else {}
            written = {v: k for k, v in JUDGE_KEYS.items() if _is_set(judge.get(k))}
            new = [written[key] for key in unused if key in written]
            unused = [key for key in unused if key not in written]
            if new:
                warnings.append(
                    f"judge: {', '.join(new)} unused — no test case uses {mode}"
                )
            if not unused:
                continue
        hint = (
            " (the CI gate is the top-level quality_threshold, from 0 to 100)"
            if "quality_threshold" in unused
            else ""
        )
        warnings.append(
            f"evaluation: {', '.join(unused)} unused — no test case uses {mode}{hint}"
        )
    # One line per field and mode: a CSV can hold hundreds of such cases.
    unread: dict[tuple[str, str], list[str]] = {}
    for i, case in enumerate(cases):
        mode = case["evaluation"]
        for field, readers in CASE_FIELD_MODES.items():
            if mode not in readers and _is_set(case.get(field)):
                unread.setdefault((field, mode), []).append(repr(case.get("id", i)))
    for (field, mode), ids in unread.items():
        shown = ", ".join(ids[:3]) + (f" and {len(ids) - 3} more" if ids[3:] else "")
        hint = _UNREAD_HINTS.get((field, mode))
        warnings.append(
            f"test_cases[{shown}]: {mode} doesn't read '{field}'"
            + (f" — {hint}" if hint else "")
        )
    return warnings


def _weight_warnings(by_name: dict) -> list[str]:
    """Warnings for ``weighted_match`` weights that can't be meant."""
    warnings = []
    unknown = [str(name) for name in by_name if name not in WEIGHTED_DIMENSIONS]
    if unknown:
        warnings.append(
            f"evaluation.variables: never scored: {', '.join(unknown)} —"
            " weighted_match only scores use_case, percent and order"
        )
    for dim in ("use_case", "order"):
        if by_name[dim].get("tolerance"):
            warnings.append(
                f"evaluation.variables '{dim}': tolerance has no effect —"
                " only percent has one"
            )
    weights = {dim: by_name[dim]["weight"] for dim in WEIGHTED_DIMENSIONS}
    negative = [dim for dim, weight in weights.items() if weight < 0]
    if negative:
        warnings.append(
            f"evaluation.variables: the weight of {', '.join(negative)} is negative,"
            " so a correct value lowers the score"
        )
    total = sum(float(weight) for weight in weights.values())  # may be inf
    if abs(total - 1) > WEIGHT_SUM_MARGIN + 1e-9:
        warnings.append(
            f"evaluation.variables: the weights sum to {total:g}, not 1 — a perfect"
            f" reply scores {total:g}, and evaluation.quality_threshold is from 0 to 1"
        )
    return warnings


def _ends_anchored(pattern: str) -> bool:
    """Whether a regex, trailing whitespace aside, ends with an end anchor
    (``$``, ``\\Z``, ``\\z``), not an escaped ``\\$``."""
    body = pattern.rstrip()
    for anchor in ("$", "\\Z", "\\z"):
        if body.endswith(anchor):
            head = body[: -len(anchor)]
            return (len(head) - len(head.rstrip("\\"))) % 2 == 0
    return False


def validate(config: dict) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Errors block the run; warnings are advisory."""

    # An empty YAML file loads as None; a bare list or scalar is not a config.
    if config is None:
        return ["Config file is empty"], []
    if not isinstance(config, dict):
        kind = type(config).__name__
        return [
            f"Config must be a YAML mapping of name/models/prompts/… (got {kind})"
        ], []
    # The config is echoed into the results JSON (expected outputs, ids, ...);
    # a self-referencing YAML alias (`&a [*a]`) would only fail there, after
    # every API call has been paid for.
    try:
        json.dumps(config, default=str)
    except (ValueError, RecursionError):
        return ["Config contains a self-referencing YAML alias (e.g. `&a [*a]`)"], []
    except TypeError:  # default=str doesn't apply to mapping keys
        message = (
            "Config has a mapping key that isn't text, a number or a boolean"
            " (a YAML date such as `2024-01-01:`) — quote it"
        )
        return [message], []

    # Already done by `main.load_config`; a config built in code may not be.
    config = settle(config)
    errors, warnings = _unknown_keys(config)

    # Required top-level fields — check presence and type
    for field in ("name", "models", "prompts", "test_cases"):
        val = config.get(field)
        if not val:
            errors.append(f"Missing required field: '{field}'")
        elif field == "name" and not isinstance(val, str):
            errors.append(f"'name' must be a string (got {val!r}) — quote it")
        elif field in ("models", "prompts", "test_cases") and not isinstance(val, list):
            errors.append(f"'{field}' must be a list (got {type(val).__name__})")

    models = config.get("models")
    if isinstance(models, list):
        seen_models: set[str] = set()
        for i, model in enumerate(models):
            if not isinstance(model, str) or not model:
                errors.append(f"models[{i}] must be a model ID string (got {model!r})")
            elif model in seen_models:
                errors.append(f"Duplicate model: '{model}'")
            else:
                seen_models.add(model)

    _check_providers(config, errors, warnings)

    # Top-level scalars
    threshold = config.get("quality_threshold")
    if threshold is not None and not (_is_number(threshold) and 0 <= threshold <= 100):
        errors.append(
            "quality_threshold (the CI gate) must be a number between 0 and 100"
            f" (got {threshold!r})"
        )
    elif threshold is not None and 0 < threshold <= 1:
        warnings.append(
            f"quality_threshold (the CI gate) is a percentage: {threshold:g} means"
            f" {threshold:g} %, so almost any run passes — write"
            f" {threshold * 100:g} for {threshold * 100:g} %"
        )
    concurrency = config.get("concurrency")
    if concurrency is not None and not (
        _is_number(concurrency)
        and isinstance(concurrency, int)
        and not isinstance(concurrency, bool)
        and 1 <= concurrency <= MAX_CONCURRENCY
    ):
        errors.append(
            f"concurrency must be a whole number from 1 to {MAX_CONCURRENCY}"
            f" (got {concurrency!r})"
        )
    _check_interval(
        "request_interval", config.get("request_interval"), errors, warnings
    )
    repeats = config.get("repeats")
    if repeats is not None and not (
        _is_number(repeats)
        and isinstance(repeats, int)
        and not isinstance(repeats, bool)
        and 1 <= repeats <= MAX_REPEATS
    ):
        errors.append(
            f"repeats must be a whole number from 1 to {MAX_REPEATS} (got {repeats!r})"
        )
    keep_awake = config.get("keep_awake")
    if keep_awake is not None and not isinstance(keep_awake, bool):
        errors.append(f"keep_awake must be true or false (got {keep_awake!r})")
    max_cost_usd = config.get("max_cost_usd")
    if max_cost_usd is not None and not (
        _is_number(max_cost_usd) and max_cost_usd >= 0
    ):
        errors.append(
            f"max_cost_usd must be a non-negative number (got {max_cost_usd!r})"
        )

    # Inference
    inference = _mapping(config.get("inference"), "inference", errors)
    max_tokens = setting(inference, "max_tokens", DEFAULT_MAX_TOKENS)
    # The user set a budget, under a wrong value, name or place: an error says
    # so already, and a warning about the default would contradict the file.
    extra_body = inference.get("extra_body")
    misplaced_budget = inference.get("max_tokens") is None and (
        any(_is_typo(str(k), "max_tokens") for k in _user_keys(config))
        or any(
            _is_typo(str(k), "max_tokens") and k != "max_tokens"
            for k in _user_keys(inference)
        )
        or any(
            _is_typo(str(k), "inference") and k != "inference"
            for k in _user_keys(config)
        )
        or (isinstance(extra_body, dict) and "max_tokens" in extra_body)
    )
    # An int: 100.0, 50.5, true, .inf and float-overflowing ints are rejected.
    if not (_is_number(max_tokens) and isinstance(max_tokens, int) and max_tokens > 0):
        errors.append(
            "inference.max_tokens must be a positive whole number like 100"
            f" (got {max_tokens!r})"
        )
        max_tokens = DEFAULT_MAX_TOKENS
        misplaced_budget = True
    temperature = setting(inference, "temperature", DEFAULT_TEMPERATURE)
    if not _is_number(temperature):
        errors.append(f"inference.temperature must be a number (got {temperature!r})")
    _check_inference(inference, errors)

    # Prompts
    prompts = config.get("prompts") or []
    prompt_ids: set[str] = set()
    required_template_vars: set[str] = set()

    for i, prompt in enumerate(prompts if isinstance(prompts, list) else []):
        if not isinstance(prompt, dict):
            errors.append(f"prompts[{i}] must be a mapping with 'id' and 'template'")
            continue
        pid = prompt.get("id")
        template = prompt.get("template") or ""
        system = prompt.get("system") or ""

        if pid is None or pid == "":
            errors.append(f"prompts[{i}]: missing required field 'id'")
        elif not isinstance(pid, str):
            errors.append(
                f"prompts[{i}]: 'id' must be a string (got {pid!r}) — quote it"
            )
        elif pid in prompt_ids:
            errors.append(f"Duplicate prompt id: '{pid}'")
        else:
            prompt_ids.add(pid)

        label = f"'{pid}'" if isinstance(pid, str) and pid else str(i)

        if not template:
            errors.append(f"prompts[{label}]: missing required field 'template'")
        elif not isinstance(template, str):
            errors.append(f"prompts[{label}]: 'template' must be a string")
            template = ""
        if not isinstance(system, str):
            errors.append(f"prompts[{label}]: 'system' must be a string")
            system = ""

        for m in _SINGLE_BRACE_RE.finditer(template + " " + system):
            warnings.append(
                f"prompts[{label}]: template contains single-brace '{{{m.group(1)}}}'"
                f" — did you mean '{{{{ {m.group(1)} }}}}'?"
            )

        for key, text in (("template", template), ("system", system)):
            if not text:
                continue
            try:
                required_template_vars.update(_template_vars(text))
            except jinja2.TemplateSyntaxError as exc:
                errors.append(
                    f"prompts[{label}].{key}: Jinja2 syntax error on line"
                    f" {exc.lineno}: {exc.message}"
                )

    # Evaluation config
    evaluation = config.get("evaluation")
    bad_evaluation = evaluation is not None and not isinstance(evaluation, dict)
    if bad_evaluation:
        errors.append(
            "'evaluation' must be a scorer name such as exact_match (the default"
            f" for every test case) or a mapping of settings (got {evaluation!r})"
        )
        evaluation = None
    evaluation = evaluation or {}
    default_mode = config.get("_default_evaluation")
    if not isinstance(default_mode, str):  # not settle's
        default_mode = None
    if default_mode is not None and default_mode not in KNOWN_EVAL_TYPES:
        close = difflib.get_close_matches(default_mode, KNOWN_EVAL_TYPES, n=1)
        hint = f" — did you mean '{close[0]}'?" if close else ""
        errors.append(
            f"evaluation: unknown evaluation type '{default_mode}'{hint}"
            f" (must be one of: {', '.join(sorted(KNOWN_EVAL_TYPES))})"
        )
    judge = _mapping(config.get("judge"), "judge", errors)
    for key, name in JUDGE_KEYS.items():
        ours, theirs = judge.get(key), evaluation.get(name)
        # `is`: a copied .nan differs from itself.
        if ours is None:
            continue
        if theirs is None:  # settle skips an `evaluation` of the wrong type
            evaluation = {**evaluation, name: ours}
        elif theirs is not ours and theirs != ours:
            errors.append(
                f"judge.{key} and evaluation.{name} are both set, to different"
                " values — keep one"
            )

    # Test cases
    test_cases = config.get("test_cases") or []
    global_vars = set(_mapping(config.get("variables"), "variables", errors))
    tc_ids: set[str] = set()
    has_llm_judge = False
    has_weighted = False

    for i, tc in enumerate(test_cases if isinstance(test_cases, list) else []):
        if not isinstance(tc, dict):
            errors.append(
                f"test_cases[{i}] must be a mapping with 'id' and 'evaluation'"
            )
            continue
        tc_id = tc.get("id")
        label = f"'{tc_id}'" if isinstance(tc_id, str) and tc_id else str(i)

        if tc_id is None or tc_id == "":
            errors.append(f"test_cases[{i}]: missing required field 'id'")
        elif not isinstance(tc_id, str):
            errors.append(
                f"test_cases[{i}]: 'id' must be a string (got {tc_id!r}) — quote it"
            )
        elif tc_id in tc_ids:
            errors.append(f"Duplicate test_case id: '{tc_id}'")
        else:
            tc_ids.add(tc_id)

        eval_type = tc.get("evaluation")
        if eval_type is None:
            if not bad_evaluation:  # reported once, above
                errors.append(
                    f"test_cases[{label}]: missing required field 'evaluation'"
                )
        elif eval_type == default_mode:
            pass  # checked once, above
        elif not isinstance(eval_type, str) or eval_type not in KNOWN_EVAL_TYPES:
            errors.append(
                f"test_cases[{label}]: unknown evaluation type '{eval_type}'"
                f" (must be one of: {', '.join(sorted(KNOWN_EVAL_TYPES))})"
            )

        tags = tc.get("tags")
        if tags is not None and not (
            isinstance(tags, list) and all(isinstance(t, str) for t in tags)
        ):
            errors.append(f"test_cases[{label}]: 'tags' must be a list of strings")

        if isinstance(eval_type, str) and eval_type in TEXT_CHECKS:
            expected = tc.get("expected_output")
            snippets = eval_type in ("contains", "not_contains")
            if expected is None:
                errors.append(
                    f"test_cases[{label}]: {eval_type} requires 'expected_output'"
                )
            elif snippets and isinstance(expected, list):
                if not expected or not all(
                    isinstance(s, str) and plain_text(s) for s in expected
                ):
                    errors.append(
                        f"test_cases[{label}]: {eval_type} expected_output must be"
                        " a string or a non-empty list of non-empty strings"
                        f" (got {expected!r}) — quote numbers and yes/no"
                    )
            elif isinstance(expected, (list, dict)):
                if snippets:
                    fix = "give a string, or a list of strings"
                elif eval_type == "regex":
                    fix = "it takes one pattern, like '^(billing|bug)$'"
                else:
                    fix = (
                        "it takes one text: for several accepted answers use regex"
                        " ('^(billing|bug)$'), for JSON json_match"
                    )
                errors.append(
                    f"test_cases[{label}]: {eval_type} expected_output must be a"
                    f" string (got {expected!r}) — {fix}"
                )
            elif not isinstance(expected, str):
                errors.append(
                    f"test_cases[{label}]: {eval_type} expected_output must be a"
                    f" string (got {expected!r}) — quote it in the YAML; unquoted"
                    " yes/no/true/false and numbers are not parsed as text"
                )
            elif eval_type != "exact_match" and not (
                plain_text(expected) if snippets else expected.strip()
            ):
                errors.append(
                    f"test_cases[{label}]: {eval_type} expected_output is empty —"
                    " it would match every reply"
                )
            elif eval_type == "regex":
                try:
                    compiled = re.compile(expected)
                # Not only re.error: a{4294967296} overflows, deep nesting recurses.
                except (re.error, OverflowError, RecursionError, ValueError) as exc:
                    errors.append(
                        f"test_cases[{label}]: regex expected_output is not a"
                        f" valid regular expression: {exc}"
                    )
                else:
                    # Used as written: a YAML `|` / `>` block's final newline
                    # must be in the reply, whose own end is stripped — unless
                    # (?x) makes whitespace in the pattern insignificant. A
                    # trailing space is usually meant ("Total: "), but not
                    # after an end anchor (`^bill$  ` from a `|-` block or a
                    # CSV cell): nothing can follow the stripped reply's end.
                    verbose = compiled.flags & re.VERBOSE
                    if expected.endswith("\n") and not verbose:
                        warnings.append(
                            f"test_cases[{label}]: regex expected_output ends with"
                            " a newline, such as the one a YAML | or > block"
                            " keeps: the pattern is used as written, so the reply"
                            " must hold that newline, but its own trailing"
                            " whitespace is ignored — remove the final newline"
                            " (in YAML, write |- or >- instead of | or >)"
                        )
                    elif (
                        not verbose
                        and expected != expected.rstrip()
                        and _ends_anchored(expected)
                    ):
                        warnings.append(
                            f"test_cases[{label}]: regex expected_output has"
                            " whitespace after its end anchor ($ or \\Z): the"
                            " reply's own trailing whitespace is ignored, so the"
                            " pattern can never match — remove the trailing"
                            " whitespace"
                        )
            elif eval_type == "exact_match" and len(expected) > max_tokens * 4:
                warnings.append(
                    f"test_cases[{label}]: expected_output is long"
                    f" ({len(expected)} chars) relative to"
                    f" inference.max_tokens ({max_tokens})"
                )

        if eval_type == "json_match":
            expected = tc.get("expected_output")
            if not isinstance(expected, (dict, list)) or not expected:
                errors.append(
                    f"test_cases[{label}]: json_match expected_output must be a"
                    f" non-empty mapping or list — the JSON to find (got {expected!r})"
                )
        if eval_type == "json_schema":
            expected = tc.get("expected_output")
            if expected is None:
                errors.append(
                    f"test_cases[{label}]: json_schema requires 'expected_output'"
                    " (the JSON Schema)"
                )
            else:
                problem = schema_problem(expected)
                if problem:
                    errors.append(
                        f"test_cases[{label}]: json_schema expected_output {problem}"
                    )
        if eval_type == "python":
            spec = tc.get("scorer")
            if spec is None:
                errors.append(
                    f"test_cases[{label}]: python requires 'scorer'"
                    " ('scorers.py:function_name', relative to the YAML)"
                )
            else:
                try:
                    load_scorer(spec, config.get("_base_dir", ""))
                except ScorerError as exc:
                    errors.append(f"test_cases[{label}]: {exc}")

        if eval_type == "llm_judge":
            has_llm_judge = True
            if not tc.get("criteria"):
                errors.append(f"test_cases[{label}]: llm_judge requires 'criteria'")
            elif not isinstance(tc["criteria"], str):
                errors.append(f"test_cases[{label}]: 'criteria' must be a string")

        if eval_type == "weighted_match":
            has_weighted = True
            expected = tc.get("expected_output")
            if expected is None:
                errors.append(
                    f"test_cases[{label}]: weighted_match requires 'expected_output'"
                )
            elif not isinstance(expected, list) or not expected:
                errors.append(
                    f"test_cases[{label}]: weighted_match expected_output must be a"
                    " non-empty list of {use_case, percent, order} items"
                )
            elif not all(
                isinstance(item, dict)
                and set(WEIGHTED_DIMENSIONS) <= item.keys()
                and _hashable(item["use_case"])
                and _is_number(item["percent"])
                for item in expected
            ):
                errors.append(
                    f"test_cases[{label}]: every weighted_match expected_output item"
                    " needs use_case, percent (a number) and order"
                )

        # Template variable coverage
        tc_vars = set(
            _mapping(tc.get("variables"), f"test_cases[{label}].variables", errors)
        )
        available = global_vars | tc_vars
        missing = required_template_vars - available
        if missing:
            errors.append(
                f"test_cases[{label}]: template variable(s) not provided:"
                f" {', '.join(sorted(missing))}"
            )

    # Cross-cutting evaluation config checks. judge_model is type-checked even
    # without llm_judge cases: the runner reads it for the vendor warning.
    judge_model = evaluation.get("judge_model")
    if judge_model is not None and not isinstance(judge_model, str):
        errors.append(
            f"{judge_setting(config, 'judge_model')} must be a model ID string"
            f" (got {judge_model!r})"
        )
    elif has_llm_judge and not judge_model and not judge.get("model"):
        errors.append(
            "One or more test_cases use 'llm_judge' but 'judge.model' is not set"
        )
    if isinstance(judge_model, str) and judge_model:
        problem = _provider_problem(judge_model, config)
        if problem:
            errors.append(f"{judge_setting(config, 'judge_model')}: {problem}")
    if has_llm_judge:
        judge_max_tokens = evaluation.get("judge_max_tokens")
        if judge_max_tokens is not None and not (
            _is_number(judge_max_tokens)
            and isinstance(judge_max_tokens, int)
            and not isinstance(judge_max_tokens, bool)
            and judge_max_tokens >= 1
        ):
            errors.append(
                f"{judge_setting(config, 'judge_max_tokens')} must be a positive whole number"
                " like 4096"
                f" (got {judge_max_tokens!r})"
            )
        judge_threshold = evaluation.get("judge_threshold")
        if judge_threshold is not None and not (
            _is_number(judge_threshold) and 0 <= judge_threshold <= 1
        ):
            errors.append(
                f"{judge_setting(config, 'judge_threshold')} must be a number between 0 and 1"
                f" (got {judge_threshold!r})"
            )

    if has_weighted:
        # `evaluation: <scorer>` leaves no room for weighted_match's settings.
        as_mapping = (
            " — write 'evaluation' as a mapping that holds it, and the scorer on"
            " each test case"
            if default_mode is not None
            else ""
        )
        case_threshold = evaluation.get("quality_threshold")
        if case_threshold is None:
            errors.append(
                "One or more test_cases use 'weighted_match' but"
                " 'evaluation.quality_threshold' is not set"
                f"{as_mapping}"
            )
        elif not (_is_number(case_threshold) and 0 <= case_threshold <= 1):
            errors.append(
                "evaluation.quality_threshold must be a number between 0 and 1"
                f" (got {case_threshold!r})"
            )
        variables = evaluation.get("variables")
        if variables is None:
            errors.append(
                "One or more test_cases use 'weighted_match' but"
                " 'evaluation.variables' is not set"
                f"{as_mapping}"
            )
        elif not isinstance(variables, list) or not all(
            isinstance(v, dict) and isinstance(v.get("name"), str) for v in variables
        ):
            errors.append(
                "evaluation.variables must be a list of {name, weight, tolerance?} items"
            )
        else:
            by_name = {v["name"]: v for v in variables}
            absent = [d for d in WEIGHTED_DIMENSIONS if d not in by_name]
            if absent:
                errors.append(
                    "evaluation.variables is missing weighted_match dimension(s):"
                    f" {', '.join(absent)} — use_case, percent and order all need"
                    " an entry with a weight"
                )
            bad_number = False
            for dim in WEIGHTED_DIMENSIONS:
                v = by_name.get(dim)
                if v is not None and not (
                    _is_number(v.get("weight")) and _is_number(v.get("tolerance", 0))
                ):
                    bad_number = True
                    errors.append(
                        f"evaluation.variables '{dim}': weight (and tolerance, if"
                        " set) must be numbers"
                    )
            if not absent and not bad_number:
                warnings += _weight_warnings(by_name)

    # CI gate on one combo instead of the best one
    gate = _mapping(config.get("gate"), "gate", errors)
    models = config.get("models") if isinstance(config.get("models"), list) else []
    for key, choices in (("model", models), ("prompt", prompt_ids)):
        value = gate.get(key)
        if value is not None and not (isinstance(value, str) and value in choices):
            errors.append(f"gate.{key} {value!r} is not one of the config's {key}s")
    if gate and config.get("quality_threshold") is None:
        warnings.append("gate has no effect without a top-level quality_threshold")

    _check_advanced_reco(config, prompt_ids, errors)

    warnings += _unused_settings(config)

    # Heuristic warnings
    if has_llm_judge and max_tokens < 200 and not misplaced_budget:
        warnings.append(
            f"inference.max_tokens: {max_tokens} may be too low for llm_judge"
            " — the candidate's open-ended answer may be cut off before it is"
            " judged (recommend ≥ 200)"
        )

    # Trial-render every prompt × test case exactly as the runner will (same
    # function, same sandbox), so a template that would raise mid-run — nested
    # attribute on an undefined variable, a sandbox violation, a bad filter
    # argument — fails here, before any API call. Only on an otherwise-valid
    # config: the render relies on the structure checked above.
    if not errors:
        for prompt in prompts:
            for tc in test_cases:
                try:
                    render_template(prompt, config.get("variables"), tc)
                except Exception as exc:  # noqa: BLE001 — any render failure
                    errors.append(
                        f"prompts['{prompt['id']}'] × test_cases['{tc['id']}']:"
                        f" template failed to render — {type(exc).__name__}: {exc}"
                    )

    return errors, warnings
