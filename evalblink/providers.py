"""Where a model runs: OpenRouter, a vendor's own API, or a local / self-hosted
OpenAI-compatible server.

A model id names its provider before the first colon — ``ollama:llama3.2``,
``lmstudio:qwen/qwen3-8b``, ``vllm:Qwen/Qwen2.5-7B-Instruct`` — and is sent to
that server's ``/chat/completions`` with the prefix removed. Every other id goes
to OpenRouter: its ids always have a ``vendor/`` before any colon
(``openai/gpt-4o:free``), so a prefix without ``/`` is never one of them.

``openai:``, ``anthropic:``, ``google:`` and ``mistral:`` (``CLOUD``) call the
vendor directly with its key. Four servers are built in at their default local address; the config's
``providers:`` block moves one (``ollama: {base_url: http://gpu-box:11434/v1}``)
or adds any other OpenAI-compatible endpoint — a company LLM gateway included,
with its own auth header, extra headers, CA bundle and ``${VAR}`` references to
the environment. Lookup only (it reads environment variables, never the
network): the requests themselves stay in ``openrouter``.
"""

from __future__ import annotations

import ipaddress
import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

import httpx

OPENROUTER = "openrouter"

# Defaults for the servers people run on their own machine. `start` / `pull`
# are the hints printed when the server is down or lacks the model.
BUILTIN = {
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "start": "ollama serve",
        "pull": "ollama pull {model}",
    },
    "lmstudio": {
        "base_url": "http://localhost:1234/v1",
        "start": "lms server start, or Developer → Start Server in LM Studio",
        "pull": "lms get {model}",
    },
    "llamacpp": {
        "base_url": "http://localhost:8080/v1",
        "start": "llama-server -m <model.gguf>",
        # llama-server answers with whichever model it loaded, whatever the name.
        "any_model": True,
    },
    "vllm": {
        "base_url": "http://localhost:8000/v1",
        "start": "vllm serve <model>",
    },
}

# Vendors' own APIs, called directly with the user's key through their
# OpenAI-compatible endpoint. `catalog` is the vendor's prefix in OpenRouter's
# catalog, which prices a model `pricing` doesn't; the others are the ways the
# API departs from the request evalblink builds.
CLOUD = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "catalog": "openai",
        # `max_tokens` is deprecated, and refused by the reasoning models.
        "rename": {"max_tokens": "max_completion_tokens"},
    },
    "anthropic": {
        "base_url": "https://api.anthropic.com/v1",
        "api_key_env": "ANTHROPIC_API_KEY",
        "catalog": "anthropic",
    },
    "google": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "api_key_env": "GEMINI_API_KEY",
        "catalog": "google",
    },
    "mistral": {
        "base_url": "https://api.mistral.ai/v1",
        "api_key_env": "MISTRAL_API_KEY",
        "catalog": "mistralai",
        "rename": {"seed": "random_seed"},
    },
}

# What a `providers:` entry may set.
KEYS = {
    "base_url",
    "api_key_env",
    "api_key_header",
    "api_key_prefix",
    "headers",
    "ca_bundle",
    "check_models",
    "concurrency",
    "timeout",
    "request_interval",
    "pricing",
}
# `pricing:` prices are USD per million tokens, as gateways publish them; an
# Endpoint carries them per token. The "*" entry prices every model not listed.
PER_MILLION = 1_000_000
ANY_MODEL = "*"
PRICE_KEYS = ("input", "output")
# One request at a time to a built-in server: a local server queues the rest,
# and the queue wait would be measured as latency. A provider of your own (a
# gateway, a shared vLLM) shares the run's `concurrency` unless it sets one.
DEFAULT_CONCURRENCY = 1
# Seconds per request: a local model on a laptop can take minutes.
DEFAULT_TIMEOUT = 600
OPENROUTER_TIMEOUT = 120

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
# `${CUSTOM_URL}`: an environment variable read when the request is built.
VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
# An HTTP header name (RFC 9110 token).
HEADER_NAME = re.compile(r"\A[!#$%&'*+.^_`|~0-9A-Za-z-]+\Z")
# `ca_bundle: system` trusts the operating system's certificates (truststore).
SYSTEM_CA = "system"


class ProviderError(ValueError):
    """A model id whose provider prefix names no known provider, or a setting
    whose ``${VAR}`` is not set."""


def variables(text) -> list[str]:
    """The ``${VAR}`` names ``text`` reads, in order."""
    return VAR.findall(text) if isinstance(text, str) else []


def unset(names) -> list[str]:
    """The names among ``names`` with no non-blank value in the environment."""
    return [n for n in names if not (os.environ.get(n) or "").strip()]


def expand(text: str, where: str) -> str:
    """``text`` with each ``${VAR}`` replaced by its value (surrounding blanks
    stripped); raises :class:`ProviderError` naming ``where`` when one is unset."""

    def value(match):
        name = match.group(1)
        found = (os.environ.get(name) or "").strip()
        if not found:
            raise ProviderError(f"{where} uses ${{{name}}}, which is not set")
        return found

    return VAR.sub(value, text)


def has_control(text: str) -> bool:
    """True when ``text`` holds a line break or another control character
    (a tab excepted): never valid in an HTTP header."""
    return any((ord(c) < 32 and c != "\t") or ord(c) == 127 for c in text)


def display_url(url: str) -> str:
    """``url`` with everything up to its last ``@`` after the scheme shown as
    ``***`` — a user:password, however odd. For URLs as written in the YAML
    or the environment; masking too much is harmless."""
    return re.sub(
        r"\A((?:[A-Za-z][A-Za-z0-9+.-]*://)?).*@", r"\1***@", url, flags=re.DOTALL
    )


def safe_url(url: str) -> str:
    """How messages and records show a URL :func:`url_problem` accepts:
    ``scheme://host:port/path``, with ``***@`` for a user:password and ``?…``
    for a query — either may hold a secret read through ``${VAR}``."""
    parts = urlsplit(url)
    user = "***@" if "@" in parts.netloc else ""
    host = parts.netloc.rpartition("@")[2]
    query = "?…" if parts.query else ""
    return f"{parts.scheme}://{user}{host}{parts.path}{query}"


def shown_url(text: str) -> str:
    """A URL as written (in the YAML or the environment), for a message:
    :func:`display_url`'s mask, and ``?…`` for a query. Never fails."""
    text = display_url(text)
    head, sep, _ = text.partition("?")
    return f"{head}?…" if sep else text


def url_problem(url: str) -> str | None:
    """Why ``url`` can't be a ``base_url``, or ``None``. The reasons never
    quote the URL: it may hold a secret read through ``${VAR}``."""
    rest = url.partition("://")[2]
    at = rest.rfind("@")
    if at >= 0 and any(c in rest[:at] for c in "/?#"):
        return (
            "an '@' comes after a '/', '?' or '#': percent-encode those in a"
            " user:password (%2F, %3F, %23), or an '@' in the query (%40)"
        )
    try:
        parts = urlsplit(url)
        port = parts.port  # ValueError when not a number or out of range
    except ValueError:
        return "a bad host or port"
    if parts.scheme.lower() not in ("http", "https"):
        return "it must start with http:// or https://"
    if not parts.hostname:
        return "it has no host"
    if port == 0:
        return "port 0"
    if parts.fragment:
        return "it ends in a #fragment"
    try:
        if not httpx.URL(url).host:  # decodes an IDNA (xn--) host, as a request will
            return "it has no host"
    except (httpx.InvalidURL, ValueError):
        return "a bad host or port"
    return None


def is_loopback(url: str) -> bool:
    """True for a URL on this machine (``localhost``, ``127.0.0.1``, ``[::1]``)."""
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return False
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class Endpoint:
    provider: str  # "openrouter", or the prefix of a local id
    model: str  # the name the server knows: the id without its prefix
    base_url: str  # no trailing slash; may hold ${VAR} (see `url`)
    api_key_env: str | None = None
    api_key_header: str = "Authorization"
    api_key_prefix: str | None = None  # None: "Bearer" for Authorization, else none
    headers: tuple = ()  # ((name, value with ${VAR}), …)
    ca_bundle: str | None = (
        None  # a PEM file (${VAR}, ~, relative to base_dir) or "system"
    )
    base_dir: str | None = None  # the YAML's directory, for a relative ca_bundle
    concurrency: int | None = None  # None: only the run's `concurrency`
    timeout: float = OPENROUTER_TIMEOUT
    request_interval: float = 0  # seconds between two requests to this server
    check_models: bool = True  # `run` asks GET /models first (see `resolve`)
    any_model: bool = False  # a built-in server that serves whatever it loaded
    # `pricing`: (input, output) USD per token for this model, or None.
    price: tuple | None = None
    has_pricing: bool = False  # the provider sets `pricing` (priced model or not)
    start: str | None = None
    pull: str | None = None
    cloud: bool = False  # a vendor's own API (CLOUD), at its own address
    rename: tuple = ()  # ((our request field, the vendor's), …)

    @property
    def local(self) -> bool:
        return self.provider != OPENROUTER

    @property
    def builtin(self) -> bool:
        return self.provider in BUILTIN

    def url(self) -> str:
        """``base_url`` with its ``${VAR}`` expanded; raises
        :class:`ProviderError` for an unset variable or a URL that isn't one."""
        where = f"providers.{self.provider}.base_url"
        url = expand(self.base_url, where)
        problem = url_problem(url)
        if problem:
            raise ProviderError(f"{where} is not a valid URL ({problem})")
        parts = urlsplit(url)  # a trailing "/" of the path only, not of a query
        return urlunsplit(parts._replace(path=parts.path.rstrip("/")))

    def join(self, path: str) -> str:
        """``url()`` with ``/path`` added to its path, keeping a query such as
        ``?api-version=…`` at the end."""
        parts = urlsplit(self.url())
        return urlunsplit(parts._replace(path=f"{parts.path.rstrip('/')}/{path}"))

    def label(self) -> str:
        """``base_url`` expanded when it can be, as written otherwise; a
        user:password and a query are masked (:func:`safe_url`)."""
        try:
            shown = safe_url(self.url())
        except ProviderError:
            return shown_url(self.base_url)
        # A ${VAR} that holds a piece of the URL (a token in the path) shows as
        # written; one that holds the whole URL shows expanded, masked above.
        for name in variables(self.base_url):
            value = (os.environ.get(name) or "").strip()
            if value and "://" not in value:
                shown = shown.replace(value, f"${{{name}}}")
        return shown

    def missing(self) -> list[str]:
        """``"CUSTOM_API_KEY is not set (providers.custom.api_key_env reads
        it)"`` for every environment variable this endpoint reads that is unset."""
        where = f"providers.{self.provider}"
        if self.cloud and self.api_key_env == CLOUD[self.provider]["api_key_env"]:
            key = [
                f"{name} is not set ({self.provider}: models need it)"
                for name in unset([self.api_key_env])
            ]
        else:
            key = None
        reads = []
        if self.api_key_env and key is None:
            reads.append(("api_key_env", [self.api_key_env]))
        fields = [("base_url", self.base_url), ("ca_bundle", self.ca_bundle)]
        fields += [(f"headers.{name}", value) for name, value in self.headers]
        reads += [(field, variables(text)) for field, text in fields]
        return (key or []) + [
            f"{name} is not set ({where}.{field} reads it)"
            for field, names in reads
            for name in unset(names)
        ]

    def request_headers(self) -> dict:
        """The headers every request to this server carries: the API key (when
        ``api_key_env`` is set and non-blank) and the fixed ``headers``, with
        their ``${VAR}`` expanded. Raises :class:`ProviderError` for an unset
        ``${VAR}``, or a value with a non-ASCII or control character — naming
        the setting, never the value, which may be a secret."""
        where = f"providers.{self.provider}"
        out = {}
        for name, value in self.headers:
            if not HEADER_NAME.match(str(name)):
                raise ProviderError(f"{where}.headers: {name!r} is not a header name")
            text = expand(str(value), f"{where}.headers.{name}").strip()
            _check_header_text(text, f"{where}.headers.{name}")
            out[name] = text
        key = (os.getenv(self.api_key_env) or "").strip() if self.api_key_env else ""
        # httpx would fail building the header, quoting the whole value.
        # Typical cause: a pasted no-break space, curly quote or line break.
        _check_header_text(key, str(self.api_key_env))
        if key:
            prefix = self.api_key_prefix
            if prefix is None:
                prefix = (
                    "Bearer" if self.api_key_header.lower() == "authorization" else ""
                )
            prefix = str(prefix).strip()
            _check_header_text(prefix, f"{where}.api_key_prefix")
            out[self.api_key_header] = f"{prefix} {key}" if prefix else key
        return out

    def ca_path(self) -> str | None:
        """The CA bundle to verify this server with: ``"system"``, an absolute
        path, or ``None`` (httpx's default: certifi, or ``SSL_CERT_FILE``)."""
        if not self.ca_bundle:
            return None
        if self.ca_bundle == SYSTEM_CA:
            return SYSTEM_CA
        path = os.path.expanduser(
            expand(self.ca_bundle, f"providers.{self.provider}.ca_bundle")
        )
        return os.path.abspath(os.path.join(self.base_dir or "", path))


def _check_header_text(text: str, what: str) -> None:
    if not text.isascii():
        raise ProviderError(f"{what} contains a non-ASCII character")
    if has_control(text):
        raise ProviderError(f"{what} contains a line break or control character")


def split(model: str) -> tuple[str | None, str]:
    """``("ollama", "llama3.2:3b")`` for ``ollama:llama3.2:3b``; ``(None, model)``
    for an OpenRouter id."""
    prefix, sep, rest = str(model).partition(":")
    if sep and rest and NAME.match(prefix):
        return prefix, rest
    return None, model


def _entries(providers) -> dict:
    """The config's ``providers:`` block as ``{name: settings}``; a bare
    ``ollama:`` (null) keeps the built-in settings."""
    if not isinstance(providers, dict):
        return {}
    # A null setting counts as absent, as everywhere in a config.
    return {
        name: {k: v for k, v in value.items() if v is not None}
        if isinstance(value, dict)
        else {}
        for name, value in providers.items()
    }


def _per_token(entry) -> tuple | None:
    """A ``pricing`` entry (``{input, output}``, USD per million tokens) as
    ``(input, output)`` USD per token, or ``None`` when it isn't a valid one
    (``validate`` rejects those first)."""
    from .openrouter import is_number  # openrouter imports this module

    if not isinstance(entry, dict) or set(entry) != set(PRICE_KEYS):
        return None
    values = [entry[k] for k in PRICE_KEYS]
    if not all(is_number(v) and v >= 0 for v in values):
        return None
    return tuple(float(v) / PER_MILLION for v in values)


def price_entry(pricing, model: str):
    """The ``pricing`` entry for ``model`` (the name the server knows): its
    own, else ``"*"``'s, else ``None``. A null entry counts as absent."""
    if not isinstance(pricing, dict):
        return None
    entry = pricing.get(model)
    return entry if entry is not None else pricing.get(ANY_MODEL)


def known(providers=None) -> list[str]:
    """Every provider name a model id may use."""
    return sorted(set(BUILTIN) | set(CLOUD) | {str(n) for n in _entries(providers)})


def is_cloud(name, settings) -> bool:
    """Whether provider ``name`` is a vendor's own API (``CLOUD``). An entry
    with its own ``base_url`` is a server of yours that happens to be called
    ``openai``: it gets none of the vendor's defaults, so the vendor's key is
    never sent to another host."""
    own = isinstance(settings, dict) and settings.get("base_url") is not None
    return name in CLOUD and not own


def catalog_id(endpoint: Endpoint) -> str | None:
    """The OpenRouter id of a ``CLOUD`` model, to look up its list price:
    ``claude-haiku-4-5-20251001`` → ``anthropic/claude-haiku-4.5``."""
    if not endpoint.cloud:
        return None
    model = endpoint.model
    if endpoint.provider == "anthropic":  # no date, and a dotted version
        model = re.sub(r"-\d{8}$", "", model)
        model = re.sub(r"(?<=-\d)-(?=\d+(-|$))", ".", model)
    return f"{CLOUD[endpoint.provider]['catalog']}/{model}"


def resolve(model: str, providers=None, request_interval=None) -> Endpoint:
    """The endpoint that serves ``model``; raises :class:`ProviderError` for an
    unknown prefix (``olama:llama3.2``).

    ``request_interval`` is the run's (the top-level key): the seconds between
    two requests to one server, unless the provider sets its own."""
    name, rest = split(model)
    if name is None:
        return Endpoint(
            OPENROUTER,
            model,
            "https://openrouter.ai/api/v1",
            request_interval=request_interval or 0,
        )
    entry = _entries(providers).get(name, {})
    cloud = is_cloud(name, entry)
    settings = {**(CLOUD[name] if cloud else BUILTIN.get(name, {})), **entry}
    interval = settings.get("request_interval")
    if interval is None:  # absent or null: the run's
        interval = request_interval
    base_url = settings.get("base_url")
    if not isinstance(base_url, str) or not base_url:
        raise ProviderError(f"unknown provider '{name}' in model '{model}'")
    headers = settings.get("headers")
    pricing = settings.get("pricing")
    concurrency = settings.get("concurrency")
    if not concurrency:
        concurrency = DEFAULT_CONCURRENCY if name in BUILTIN else None
    check_models = settings.get("check_models")
    if check_models is None:  # absent or null: only a built-in server is asked
        check_models = name in BUILTIN
    return Endpoint(
        provider=name,
        model=rest,
        # A query's own trailing "/" stays; `url()` trims the path's.
        base_url=base_url if "?" in base_url else base_url.rstrip("/"),
        api_key_env=settings.get("api_key_env"),
        api_key_header=settings.get("api_key_header") or "Authorization",
        api_key_prefix=settings.get("api_key_prefix"),
        headers=tuple(headers.items()) if isinstance(headers, dict) else (),
        ca_bundle=settings.get("ca_bundle"),
        base_dir=settings.get("_base_dir"),
        concurrency=concurrency,
        timeout=settings.get("timeout") or DEFAULT_TIMEOUT,
        request_interval=interval or 0,
        check_models=check_models,
        any_model=bool(BUILTIN.get(name, {}).get("any_model")),
        price=_per_token(price_entry(pricing, rest)),
        has_pricing=isinstance(pricing, dict),
        start=settings.get("start"),
        pull=settings.get("pull"),
        cloud=cloud,
        rename=tuple(CLOUD[name].get("rename", {}).items()) if cloud else (),
    )


def called_models(config: dict) -> list[str]:
    """The model ids a run of ``config`` calls: the candidates, plus the judge
    when an ``llm_judge`` case needs it, plus the ``advanced_reco`` advisor
    when ``auto`` is on."""
    models = [m for m in config.get("models") or [] if isinstance(m, str)]
    judge = (config.get("evaluation") or {}).get("judge_model")
    judged = any(
        isinstance(tc, dict) and tc.get("evaluation") == "llm_judge"
        for tc in config.get("test_cases") or []
    )
    if judged and isinstance(judge, str) and judge not in models:
        models.append(judge)
    reco = config.get("advanced_reco")
    if isinstance(reco, dict) and reco.get("auto") is True:
        advisor = reco.get("model")
        if isinstance(advisor, str) and advisor and advisor not in models:
            models.append(advisor)
    return models


def is_local(model: str) -> bool:
    return split(model)[0] is not None
