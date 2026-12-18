"""The single API choke point: OpenRouter, and local OpenAI-compatible servers.

One job: turn a prompt into a completion (with usage accounting), reusing a
caller-supplied ``httpx.Client`` and consulting the SHA256 cache so identical
requests never hit the network twice. Both the candidate loop (``runner``) and
the LLM judge (``evaluator``) go through here, which is why it lives in its own
leaf module — keeping it out of ``runner`` avoids a runner<->evaluator import
cycle. A model id with a provider prefix (``ollama:llama3.2``, see
``providers``) goes to that server instead of OpenRouter, through the same
cache, retries and checks — with the provider's headers, and its own
``httpx.Client`` when it sets a ``ca_bundle``.
"""

from __future__ import annotations

import base64
import contextlib
import json
import math
import os
import random
import re
import ssl
import sys
import threading
import time
from urllib.parse import quote, quote_plus, unquote, unquote_plus, urlsplit

import httpx

from . import cache, providers
from .providers import Endpoint, ProviderError

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
# Live model catalog (pricing + context) is cached on disk for a day so a
# dry-run estimate doesn't refetch it on every invocation (docs/internal/PRD.md §15).
MODELS_CACHE_PATH = os.path.join(cache.CACHE_DIR, cache.CATALOG_FILE)
# Bumped when the cached fields change; an older cache file is refetched.
MODELS_CACHE_FORMAT = 2
MODELS_TTL_SECONDS = 24 * 3600

# OpenRouter / upstream errors that are worth retrying: gateway timeouts and
# transient overload from the provider it routes to (529 is Anthropic's
# "overloaded"), plus rate limiting.
RETRYABLE_CODES = {408, 429, 502, 503, 504, 529}
# A rate limit (429) that no wait lifts: OpenAI's codes for an account without
# credits.
NO_CREDIT_CODES = {"insufficient_quota", "credit_balance_exhausted"}
MAX_RETRIES = 4
# Free models are rate-limited per minute and upstream providers return 429 for
# tens of seconds: back off much longer than for a flaky gateway (5s, 10s, 20s).
RATE_LIMIT_BACKOFF = 5
MAX_BACKOFF = 60
RATE_LIMIT_HINT = (
    "Rate-limited: free models allow few calls per minute. Retry later, lower"
    " `concurrency`, or add a paid model (e.g. openai/gpt-oss-20b)."
)
# The most `run`'s check of a local server's GET /models waits, whatever the
# provider's own (completion) timeout.
MODELS_CHECK_TIMEOUT = 30


def _backoff(attempt: int, rate_limited: bool, retry_after=None) -> float:
    """Seconds to wait before retry ``attempt + 1``.

    ``Retry-After`` (seconds) wins when the server sends it; rate limits get
    jitter so parallel workers don't all retry at the same instant.
    """
    try:
        wait = float(retry_after)
    except (TypeError, ValueError):
        wait = math.nan
    if not (math.isfinite(wait) and wait >= 0):
        if not rate_limited:
            return 2**attempt
        wait = RATE_LIMIT_BACKOFF * 2**attempt + random.uniform(0, 1)
    return min(wait, MAX_BACKOFF)


def is_number(value) -> bool:
    """A real number that converts to a finite float.

    The one numeric gate for anything read from a config, an API response, a
    cache entry or a results file: rejects bools (an int subclass), ``inf`` /
    ``nan``, and ints too large for a float (``1`` followed by 400 zeros), which
    would otherwise overflow later in arithmetic or formatting.
    """
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def clean_text(text: str) -> str:
    """``text`` with lone UTF-16 surrogates (e.g. a ``"\\ud800"`` JSON escape)
    replaced, so it can be UTF-8 encoded for the request body, files and the
    terminal."""
    return text.encode("utf-8", "replace").decode("utf-8")


def _own_text(exc: BaseException) -> str:
    """``exc``'s message: its single string argument as is — ``str()`` of an
    ``OSError`` with one argument is the tuple ``('…',)`` — else ``str(exc)``."""
    args = getattr(exc, "args", ())
    if len(args) == 1 and isinstance(args[0], BaseException):
        return _own_text(args[0])
    if len(args) == 1 and isinstance(args[0], str):
        return args[0].strip()
    return str(exc).strip()


def _timeout_seconds(exc: BaseException) -> float | None:
    """The timeout (seconds) an ``httpx.TimeoutException`` ran into, read from
    its request; ``None`` when unknown."""
    phase = {
        httpx.ConnectTimeout: "connect",
        httpx.ReadTimeout: "read",
        httpx.WriteTimeout: "write",
        httpx.PoolTimeout: "pool",
    }.get(type(exc))
    try:
        seconds = exc.request.extensions["timeout"][phase]
    except (RuntimeError, AttributeError, KeyError, TypeError):
        return None
    return seconds if is_number(seconds) else None


def _seconds(value) -> str:
    return f"{value:g}" if is_number(value) else str(value)


def error_text(exc: BaseException) -> str:
    """``exc`` as plain text for the user: a timeout with the seconds it ran
    into, else the message of the deepest exception in its chain that carries
    the same text — httpx repeats ``str()`` of its cause, which for
    truststore's one-argument ``SSLCertVerificationError`` is a tuple repr —
    with no-break spaces as spaces; the type's name when there is no text."""
    if isinstance(exc, httpx.TimeoutException):
        seconds = _timeout_seconds(exc)
        if seconds is not None:
            return f"timed out after {_seconds(seconds)} s"
    chain = list(_chain(exc))
    same = [e for e in chain if str(e) == str(exc)]
    for e in [*reversed(same), *chain]:
        text = _own_text(e).replace("\xa0", " ").replace(" ", " ")
        if text:
            return clean_text(text)
    return type(exc).__name__


def with_hint(text: str, hint: str) -> str:
    """``text`` followed by the sentence ``hint``, with a period between them
    unless ``text`` already ends a sentence; a trailing colon (a detail that
    turned out empty) is dropped. A hint the text already holds is not repeated."""
    text, hint = text.rstrip().removesuffix(":").rstrip(), hint.strip()
    if not hint or hint in text:
        return text
    if text and not text.endswith((".", "!", "?")):
        text += "."
    return f"{text} {hint}" if text else hint


# The most of a server's own error text a message quotes, and a retry line.
ERROR_DETAIL_MAX = 500
RETRY_DETAIL_MAX = 200
# Where servers put an error's text, the most specific first; `error` nests
# (an upstream body passed on as is).
_MESSAGE_KEYS = ("message", "detail", "details", "error_description", "msg", "error")


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _message_of(value, depth: int = 0) -> str:
    """The text of an error value, on one line: a string (read as JSON when it
    holds some: OpenRouter passes a provider's body on as text), the message
    field of a mapping, each item of a list (FastAPI's ``detail``). A mapping
    without a message is shown as JSON; nothing to say is ``""``."""
    if value is None or depth > 5:
        return ""
    if isinstance(value, str):
        text = " ".join(clean_text(value).split())
        if text.startswith(("{", "[")):
            with contextlib.suppress(ValueError, RecursionError):
                return _message_of(json.loads(text), depth + 1) or text
        return text
    if isinstance(value, list):
        found = (_message_of(item, depth + 1) for item in value)
        return "; ".join(dict.fromkeys(text for text in found if text))
    if isinstance(value, dict):
        for key in _MESSAGE_KEYS:
            text = _message_of(value.get(key), depth + 1)
            if text:
                return text
        # The code and OpenRouter's metadata are shown on their own.
        rest = {
            k: v
            for k, v in value.items()
            if k not in ("code", "metadata") and v not in (None, "", [], {})
        }
        return clean_text(json.dumps(rest, ensure_ascii=False)) if rest else ""
    return clean_text(str(value))


def _error_texts(error, body=None) -> list[str]:
    """Everything the server says about ``error`` (a body's ``error`` field, or
    a choice's), uncut: its message, then what a generic one ("Provider returned
    error", "Bad Request") leaves out — its other fields (``details``), the
    upstream provider's own message and the moderation reasons in OpenRouter's
    ``metadata``, and the message next to ``error`` in ``body``."""
    more = [_message_of(error)]
    if isinstance(error, dict):
        more += [_message_of(_readable(error.get(k))) for k in _MESSAGE_KEYS]
    metadata = error.get("metadata") if isinstance(error, dict) else None
    if isinstance(metadata, dict):
        raw = _message_of(metadata.get("raw"))
        name = _message_of(metadata.get("provider_name"))
        if raw:
            more.append(f"{name}: {raw}" if name and name not in raw else raw)
        elif name:
            more.append(f"Provider: {name}")
        reasons = _message_of(metadata.get("reasons"))
        if reasons:
            more.append(f"Reasons: {reasons}")
    if isinstance(body, dict):
        more += [_message_of(body.get(k)) for k in _MESSAGE_KEYS if k != "error"]
    return [text for text in more if text]


def _readable(details):
    """``details`` without the typed entries that hold no message, as a gateway
    passes Gemini's on (``{"@type": "…ErrorInfo", …}``): noise after the message."""
    if not isinstance(details, list):
        return details
    return [
        d
        for d in details
        if not (isinstance(d, dict) and "@type" in d)
        or any(d.get(k) for k in _MESSAGE_KEYS)
    ]


def _error_detail(error, body=None, secrets: dict | None = None) -> str:
    """:func:`_error_texts` as one message, without the request's ``secrets``.
    Each text is masked before it is cut: a cut in the middle of a key would
    leave its start unrecognised."""
    text = ""
    for part in _error_texts(error, body):
        text = with_hint(text, _cut(_masked(part, secrets), ERROR_DETAIL_MAX))
    named = [
        _cut(_masked(name, secrets), RETRY_DETAIL_MAX)
        for name in sorted(_named_fields(body if body is not None else error))
        if name.lower() not in text.lower()
    ]
    if text and named:
        text = with_hint(text, _cut(f"Parameter: {', '.join(named)}", ERROR_DETAIL_MAX))
    return text


def _secrets(endpoint: Endpoint, headers: dict) -> dict:
    """What the request carries that must not be shown, should the server quote
    it back, each with what replaces it: the values of ``headers`` (the key with
    and without its prefix, and each ``${VAR}`` in them) and, in a ``base_url``,
    the user:password, the query values and what each ``${VAR}`` holds (shown as
    written, as in the label)."""
    found = {}
    for name, value in headers.items():
        if name in ("HTTP-Referer", "X-OpenRouter-Title"):  # evalblink's own
            continue
        for secret in (str(value), str(value).rpartition(" ")[2]):
            found[secret] = "***"
    pair = None
    if endpoint.local:
        for _, value in endpoint.headers:
            for name in providers.variables(value):  # `Token token=${VAR}`
                found[(os.environ.get(name) or "").strip()] = "***"
        parts = urlsplit(_endpoint_url(endpoint))
        if "@" in parts.netloc:
            user, password = parts.username or "", parts.password or ""
            pair = f"{unquote(user)}:{unquote(password)}"
            basic = base64.b64encode(pair.encode()).decode()
            hidden = [password, unquote(password), basic]
            # Without a password, the user is the token.
            hidden += [] if password else [user, unquote(user)]
            found.update(dict.fromkeys(hidden, "***"))
        for field in parts.query.split("&"):
            name, _, value = field.partition("=")
            if "version" not in name.lower():  # Azure's api-version: no secret
                for secret in (value, unquote(value), unquote_plus(value)):
                    found[secret] = "***"
        for name in providers.variables(endpoint.base_url):
            value = (os.environ.get(name) or "").strip()
            if "://" not in value:  # a whole URL: its secret parts are above
                for secret in (value, unquote(value)):
                    found.setdefault(secret, f"${{{name}}}")
    # Shorter than 8: a word like "risk", not a secret.
    found = {secret: shown for secret, shown in found.items() if len(secret) >= 8}
    if pair and not pair.endswith(":"):  # even a short password, with its user
        found[pair] = "***"
    return found


def _masked(text: str, secrets: dict | None) -> str:
    """``text`` with each of ``secrets`` replaced, in any case, as is or as a
    server may write it: URL-encoded, or escaped in JSON or a Python repr."""
    shown = {}
    for secret, mask in (secrets or {}).items():
        escaped = [json.dumps(secret)[1:-1], repr(secret)[1:-1]]
        escaped += [f(e)[1:-1] for e in escaped for f in (json.dumps, repr)]  # twice
        encoded = (quote(secret, safe=""), quote(secret), quote_plus(secret))
        for form in (secret, *escaped, *encoded):
            shown.setdefault(form.lower(), mask)
    if not shown:
        return text
    # The longest first: a key with its prefix before the key alone.
    forms = sorted(shown, key=len, reverse=True)
    pattern = re.compile("|".join(map(re.escape, forms)), re.IGNORECASE)
    return pattern.sub(lambda m: shown.get(m.group().lower(), "***"), text)


# The fields of a completion result, as returned and as cached.
_RESULT_KEYS = ("response", "prompt_tokens", "completion_tokens", "cost")


def _result_problem(result) -> str | None:
    """Why a completion result (fresh or cached) is unusable, or ``None``."""
    content = result.get("response")
    if not isinstance(content, str) or not content.strip():
        what = (
            "null"
            if content is None
            else f"empty/non-text ({_cut(repr(content), RETRY_DETAIL_MAX)})"
        )
        return f"{what} content"
    if not all(is_number(result.get(k)) for k in _RESULT_KEYS[1:]):
        return "malformed usage: " + str({k: result.get(k) for k in _RESULT_KEYS[1:]})
    return None


def _empty_hint(problem: str, finish) -> str:
    """What to do about an unusable reply. A larger budget only helps when the
    reply ran out of it (``length``, or no reason given); a model that stopped
    on its own (``stop``, ``content_filter``…) won't answer with more tokens."""
    if not problem.endswith(" content"):
        return ""
    if finish in (None, "length"):
        return " Increase max_tokens."
    return (
        " The model stopped without text, not for lack of tokens:"
        " retry, or try another model."
    )


_cache_write_warned = False

# Set by the runner on Ctrl-C so worker threads stop retrying and calling.
CANCELLED = threading.Event()


def _cache_set(key: str, value: dict) -> None:
    """Persist to the cache; a write failure warns once and never aborts a run."""
    global _cache_write_warned
    try:
        cache.set(key, value)
    except OSError as exc:
        if not _cache_write_warned:
            _cache_write_warned = True
            print(
                f"⚠️  Could not write the response cache ({error_text(exc)}); continuing.",
                file=sys.stderr,
            )


def _auth_headers() -> dict:
    """Standard OpenRouter request headers with the Bearer key from the env."""
    key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    if not key.isascii():
        # httpx would raise UnicodeEncodeError building the header; every caller
        # handles RuntimeError. Typical cause: a pasted no-break space or quote.
        raise RuntimeError("OPENROUTER_API_KEY contains a non-ASCII character")
    if providers.has_control(key):  # httpx's error would quote the whole key
        raise RuntimeError(
            "OPENROUTER_API_KEY contains a line break or control character"
        )
    headers = {
        "HTTP-Referer": "localhost",  # Optional. Site URL for rankings on openrouter.ai.
        "X-OpenRouter-Title": "evalblink",  # Optional. Site title for rankings on openrouter.ai.
    }
    # No key: the public /models catalog works without one, and "Bearer " is
    # an illegal header value.
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _endpoint_headers(endpoint: Endpoint) -> dict:
    """OpenRouter's headers, or a local server's (``Endpoint.request_headers``:
    its key, under its header, and its fixed headers)."""
    if not endpoint.local:
        return _auth_headers()
    try:
        return endpoint.request_headers()
    except ProviderError as exc:  # callers handle RuntimeError
        raise RuntimeError(str(exc)) from exc


def _endpoint_url(endpoint: Endpoint, path: str | None = None) -> str:
    """A local server's ``base_url`` with its ``${VAR}`` expanded, and ``path``
    added (before any query); ``RuntimeError`` when it isn't usable."""
    try:
        return endpoint.join(path) if path else endpoint.url()
    except ProviderError as exc:
        raise RuntimeError(str(exc)) from exc


def _label(endpoint: Endpoint) -> str:
    """How errors name the server: ``OpenRouter`` or ``ollama (http://…/v1)``."""
    if not endpoint.local:
        return "OpenRouter"
    return f"{endpoint.provider} ({endpoint.label()})"


# One client per CA bundle a provider names, shared by every thread (an
# httpx.Client is thread-safe); see `client_for`.
_tls_clients: dict = {}
_tls_lock = threading.Lock()


def _ssl_context(ca: str) -> ssl.SSLContext:
    """Verification against ``ca``: a PEM file, or ``"system"`` (the OS trust
    store, through the optional ``truststore`` package)."""
    if ca == providers.SYSTEM_CA:
        try:
            import truststore
        except ImportError:
            raise RuntimeError(
                "ca_bundle: system needs the truststore package:"
                ' pip install "evalblink[truststore]"'
            ) from None
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if not os.path.isfile(ca):
        raise RuntimeError(f"ca_bundle {ca} is not a file")
    try:
        return ssl.create_default_context(cafile=ca)
    except (ssl.SSLError, OSError, ValueError) as exc:
        raise RuntimeError(
            f"ca_bundle {ca} is not a PEM CA bundle ({error_text(exc)})"
        ) from exc


class ClientSetupError(RuntimeError):
    """The environment's proxy or CA settings can't make an HTTP client."""


def make_client(**kwargs) -> httpx.Client:
    """``httpx.Client(**kwargs)``; a proxy URL from the environment that httpx
    can't parse, or an ``SSL_CERT_FILE`` it can't load, is a
    :class:`ClientSetupError` whose message never quotes it (httpx's would
    show the start of a password with a ``/`` in it)."""
    try:
        return httpx.Client(**kwargs)
    except OSError:  # ssl.SSLError too: httpx loads SSL_CERT_FILE here
        if not os.environ.get("SSL_CERT_FILE"):
            raise
        raise ClientSetupError(
            "SSL_CERT_FILE doesn't name a readable PEM CA file: fix it or unset it"
        ) from None
    except (httpx.InvalidURL, ValueError):
        raise ClientSetupError(
            "a proxy setting (HTTPS_PROXY, HTTP_PROXY, ALL_PROXY, or the"
            " operating system's) is not a usable URL: check it, and"
            " percent-encode a /, ? or # in its password (%2F, %3F, %23)"
        ) from None


def _tls_client(ca: str) -> httpx.Client:
    return make_client(verify=_ssl_context(ca))


def client_for(client, endpoint: Endpoint):
    """``client``, or — for a provider with a ``ca_bundle`` — a client that
    verifies its server against that bundle (built once per bundle). Raises
    ``RuntimeError`` for an unusable bundle."""
    if not endpoint.local or not endpoint.ca_bundle:
        return client
    try:
        ca = endpoint.ca_path()
    except ProviderError as exc:
        raise RuntimeError(str(exc)) from exc
    with _tls_lock:
        if ca not in _tls_clients:
            _tls_clients[ca] = _tls_client(ca)
        return _tls_clients[ca]


def close_clients() -> None:
    """Close the clients :func:`client_for` built."""
    with _tls_lock:
        for tls_client in _tls_clients.values():
            with contextlib.suppress(Exception):
                tls_client.close()
        _tls_clients.clear()


def _chain(exc: BaseException):
    """``exc`` and its causes / contexts."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        yield exc
        exc = exc.__cause__ or exc.__context__


def connect_hint(exc: BaseException, endpoint: Endpoint) -> str:
    """What to try when a request to ``endpoint`` failed before any reply:
    an untrusted certificate, a proxy, a name that doesn't resolve, a server
    that is down. ``""`` when there is nothing specific to say."""
    text = " ".join(str(e) for e in _chain(exc))
    lowered = text.lower()
    where = f"providers.{endpoint.provider}"
    cert_errors = [
        e for e in _chain(exc) if isinstance(e, ssl.SSLCertVerificationError)
    ]
    system = endpoint.ca_bundle == providers.SYSTEM_CA
    # truststore (`ca_bundle: system`) reports the OS's codes (OSStatus,
    # HRESULT), not OpenSSL's: its text decides.
    codes = set() if system else {getattr(e, "verify_code", None) for e in cert_errors}
    codes -= {None}
    is_cert = bool(cert_errors) or any(
        s in lowered for s in ("certificate verify failed", "certificate_verify_failed")
    )
    # X509_V_ERR_HOSTNAME_MISMATCH (62), X509_V_ERR_IP_ADDRESS_MISMATCH (64):
    # the CA is trusted, the certificate names another host.
    if codes & {62, 64} or (
        is_cert
        and any(
            s in lowered
            for s in ("hostname mismatch", "address mismatch", "name does not match")
        )
    ):
        return (
            "the server's TLS certificate doesn't name the host in base_url. Use"
            f" in {where}.base_url a host name the certificate lists (an IP"
            " address only if the certificate names it)"
        )
    # X509_V_ERR_CERT_NOT_YET_VALID (9), X509_V_ERR_CERT_HAS_EXPIRED (10).
    if codes & {9, 10} or (
        is_cert and not codes and ("expired" in lowered or "not yet valid" in lowered)
    ):
        return (
            "the server's TLS certificate is expired or not yet valid (check this"
            " machine's clock); a ca_bundle won't help"
        )
    # Unknown issuer, self-signed, incomplete chain (2, 18, 19, 20, 21) — or a
    # failure that names no OpenSSL code.
    if codes & {2, 18, 19, 20, 21} or (is_cert and not codes):
        if system:
            return (
                "the operating system doesn't trust the server's TLS certificate:"
                " add your company's CA to its certificates, or set"
                f" {where}.ca_bundle to that CA's PEM file"
            )
        if endpoint.ca_bundle:
            return (
                f"the server's TLS certificate isn't signed by a CA in {where}.ca_bundle"
                " (or the server doesn't send its intermediate certificates). Ask"
                " for the CA chain that signs this gateway"
            )
        # httpx trusts only SSL_CERT_FILE (else SSL_CERT_DIR) when it is set,
        # instead of the usual public CAs. Its name only: never the value.
        env = next((v for v in ("SSL_CERT_FILE", "SSL_CERT_DIR") if os.getenv(v)), None)
        if env:
            return (
                f"the server's TLS certificate isn't signed by a CA in {env}, which"
                f" replaces the usual public CAs. Check that {env} holds the"
                f" gateway's CA, or unset it, or set {where}.ca_bundle (a PEM file,"
                " or `ca_bundle: system`), which this server then uses instead"
            )
        hint = (
            "the server's TLS certificate is not trusted. Set"
            f" {where}.ca_bundle to your company's CA bundle (a PEM file), or"
            " `ca_bundle: system` to use the operating system's certificates"
        )
        if os.getenv("REQUESTS_CA_BUNDLE"):
            hint += (
                " (REQUESTS_CA_BUNDLE is set, but evalblink's HTTP client"
                " doesn't read it: point ca_bundle, or SSL_CERT_FILE, at that file)"
            )
        return hint
    if codes:
        return "the server's TLS certificate was rejected (see the reason above)"
    if isinstance(exc, httpx.ProxyError):
        proxy = _env_proxy(endpoint)
        named = f" {proxy}" if proxy else ""
        return (
            f"the HTTP proxy{named} refused the connection. For an internal server,"
            " add its host to NO_PROXY; otherwise check the proxy settings"
        )
    proxy = _env_proxy(endpoint)
    if proxy and isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        return (
            f"the connection went through the proxy {proxy} and failed. For an"
            " internal server, add its host to NO_PROXY; otherwise check that"
            " proxy (HTTPS_PROXY / HTTP_PROXY / ALL_PROXY)"
        )
    if any(
        s in lowered
        for s in (
            "name or service not known",
            "nodename nor servname",
            "getaddrinfo failed",
            "temporary failure in name resolution",
            "no address associated",
        )
    ):
        return "the host name doesn't resolve. Check base_url, and the VPN if it is internal"
    if isinstance(exc, httpx.TimeoutException):
        # The setting only matters when it set this timeout: `run`'s /models
        # check waits at most MODELS_CHECK_TIMEOUT whatever it says.
        seconds = _timeout_seconds(exc)
        setting = seconds is None or seconds >= endpoint.timeout
        # The cap, not the setting, set it: say so, or "600 s" and "30 s" clash.
        capped = not setting and seconds == MODELS_CHECK_TIMEOUT
        check = (
            f"the model-list check waits at most {_seconds(seconds)} s,"
            f" whatever {where}.timeout says"
        )
        if isinstance(exc, httpx.ConnectTimeout):
            return "no answer while connecting. Check the VPN, a firewall or the" + (
                f" proxy settings, or raise {where}.timeout if it is too low"
                if setting
                else " proxy settings" + (f" ({check})" if capped else "")
            )
        if capped:
            return f"the server took longer to answer: {check}"
        return "the server took longer than its timeout to answer" + (
            f". Raise {where}.timeout if it is just slow" if setting else ""
        )
    if isinstance(exc, httpx.ConnectError):
        if endpoint.start:
            return f"is it running? Start it: {endpoint.start}"
        if "refused" in lowered:
            return "nothing listens at that address. Check base_url and that the server is up"
    return ""


def _env_proxy(endpoint: Endpoint) -> str | None:
    """The proxy httpx routes ``endpoint`` through, shown as
    ``scheme://host:port`` (never its user:password), or ``None``. Asks httpx
    itself: its ``*_PROXY`` / OS proxy settings and its ``NO_PROXY`` rules."""
    try:
        from httpx._utils import URLPattern, get_environment_proxies

        url = httpx.URL(endpoint.url())
        mounts = sorted(
            get_environment_proxies().items(), key=lambda m: URLPattern(m[0])
        )
        proxy = next((p for k, p in mounts if URLPattern(k).matches(url)), None)
        if not proxy:
            return None
        # httpx reads a proxy without a scheme as http://.
        shown = httpx.URL(proxy if "://" in proxy else f"http://{proxy}")
        port = f":{shown.port}" if shown.port else ""
        return f"{shown.scheme}://{shown.host}{port}"
    except (
        ProviderError,
        ImportError,
        AttributeError,
        TypeError,
        ValueError,
        httpx.InvalidURL,
    ):
        return None


def auth_hint(endpoint: Endpoint) -> str:
    """What to check when ``endpoint`` rejects the request's credentials."""
    if not endpoint.local:
        return "Check OPENROUTER_API_KEY."
    where = f"providers.{endpoint.provider}"
    if endpoint.cloud and endpoint.api_key_env:
        return f"Check {endpoint.api_key_env}."
    if endpoint.api_key_env:
        return (
            f"Check {endpoint.api_key_env} and how it is sent: in"
            f" `{endpoint.api_key_header}`, set by {where}.api_key_header and"
            " api_key_prefix."
        )
    return f"The server wants credentials: set {where}.api_key_env or headers."


class Rejected(RuntimeError):
    """A server refused the credentials (HTTP 401 / 403) or the proxy wants
    its own (407)."""


# One semaphore per local server, sized by its `concurrency`: requests beyond it
# wait here, before the latency timer starts, instead of in the server's queue.
_slots: dict = {}
_slots_lock = threading.Lock()


def _slot(endpoint: Endpoint):
    if endpoint.concurrency is None:
        return contextlib.nullcontext()
    key = (endpoint.provider, endpoint.base_url, endpoint.concurrency)
    with _slots_lock:
        if key not in _slots:
            _slots[key] = threading.BoundedSemaphore(endpoint.concurrency)
        return _slots[key]


# `request_interval`: one pacer per server. A request starts only once the
# interval has passed since the last request to that server started and since
# the last one ended — with one request at a time, a pause of that length
# after each reply; with several, never two starts closer than that. Taken
# after the server's slot and before the latency timer: the wait is not the
# model's latency. A reply from the cache never waits.
class _Pacer:
    def __init__(self, seconds: float):
        self.seconds = seconds
        self.lock = threading.Lock()
        self.ready = 0.0  # time.monotonic() from which the next request may start


_pacers: dict = {}
_pacers_lock = threading.Lock()


def _wait(seconds: float) -> bool:
    """Wait ``seconds``; ``True`` when Ctrl-C (``CANCELLED``) cut it short."""
    return CANCELLED.wait(seconds)


@contextlib.contextmanager
def _paced(endpoint: Endpoint):
    seconds = endpoint.request_interval
    if not seconds:
        yield
        return
    key = (endpoint.provider, endpoint.base_url, seconds)
    with _pacers_lock:
        pacer = _pacers.setdefault(key, _Pacer(seconds))
    while True:
        with pacer.lock:
            now = time.monotonic()
            if now >= pacer.ready:
                pacer.ready = now + seconds
                break
            wait = pacer.ready - now
        if _wait(wait):  # Ctrl-C: no new request
            raise RuntimeError("cancelled")
    try:
        yield
    finally:
        with pacer.lock:
            pacer.ready = max(pacer.ready, time.monotonic() + seconds)


def json_problem(value) -> None:
    """Raise ``TypeError`` / ``ValueError`` when ``value`` can't be both the
    request's JSON body and its cache key (``cache.sha256_key``): a YAML date,
    ``.nan``, a lone surrogate, a mapping with mixed key types."""
    json.dumps(value, allow_nan=False, sort_keys=True, ensure_ascii=False).encode(
        "utf-8"
    )


def _usage_value(usage: dict, key: str, endpoint: Endpoint):
    """A usage field; a local server or gateway that leaves one out counts it
    as 0, and a cost it reports (LiteLLM does) is used when it is a number
    from 0 up — anything else counts 0: the cost is informational there, never
    a reason to fail the call. OpenRouter must send all three."""
    if not endpoint.local:
        return usage[key]
    value = usage.get(key)
    if key == "cost" and not (is_number(value) and value >= 0):
        return 0
    return 0 if value is None else value


def _content_text(content):
    """A reply's text. A reasoning model may answer with a list of chunks
    (Mistral's ``thinking`` then ``text``): its text ones, joined. Anything
    else is returned as is, for ``_result_problem`` to judge."""
    if isinstance(content, list):
        texts = [
            c["text"]
            for c in content
            if isinstance(c, dict)
            and c.get("type") == "text"
            and isinstance(c.get("text"), str)
        ]
        if texts:
            return "".join(texts)
    return content


# (provider, address, model) → what that model refuses: (field, value) pairs,
# the value None for a field refused whatever it holds (`max_tokens`).
_refused_by: dict = {}
# Refusals remembered with the value refused (another value is still sent).
_BY_VALUE = ("temperature", "top_p", "response_format")
# `response_format` values that only hint at the reply's form: dropped when
# refused, since the prompt asks for the form too. A schema never is.
FORMAT_HINTS = ({"type": "json_object"}, {"type": "text"})
_refused_lock = threading.Lock()


def _served(endpoint: Endpoint) -> tuple:
    return endpoint.provider, endpoint.base_url, endpoint.model


def _named_fields(value, depth: int = 0) -> set[str]:
    """The request fields an error body points at: each ``param`` / ``field`` /
    ``loc`` (FastAPI: ``["body", "temperature"]``) in it. Never any other text,
    such as the request FastAPI quotes back under ``input``."""
    if depth > 5:
        return set()
    if isinstance(value, list):
        return set().union(*(_named_fields(v, depth + 1) for v in value))
    if not isinstance(value, dict):
        return set()
    found = set()
    for key in ("param", "field", "loc"):
        named = value.get(key)
        named = named if isinstance(named, list) else [named]
        # `body` is FastAPI's word for where the field is; LiteLLM sends "None".
        found |= {
            n
            for n in named
            if isinstance(n, str) and n.lower() not in ("", "body", "none", "null")
        }
    for key in (*_MESSAGE_KEYS, "errors"):
        found |= _named_fields(value.get(key), depth + 1)
    return found


_UNSUPPORTED = re.compile(
    r"unsupported|not (supported|permitted|allowed)|unrecogni[sz]ed|unknown",
    re.IGNORECASE,
)
_REFUSED_TOP_P = re.compile(r"deprecated|cannot both|only one", re.IGNORECASE)


def _refused_field(
    endpoint: Endpoint, status, error, full, body: dict, text: str = ""
) -> str | None:
    """The field of ``body`` a vendor or gateway says its model doesn't take:
    ``temperature`` or ``top_p`` (recent Claude models and OpenAI's reasoning
    models accept only their default), ``max_tokens`` (OpenAI's reasoning models want
    ``max_completion_tokens``) or a ``json_object`` / ``text``
    ``response_format`` (Anthropic takes only ``json_schema``). ``text`` is the raw body, read when it isn't a
    JSON object (``full`` is None). OpenRouter adapts the request itself."""
    if not endpoint.local or status not in (400, 422):
        return None
    said = " ".join(_error_texts(error, full)) or _message_of(full) or text
    named = _named_fields(full)
    # Named without its new name: only when refused, not for a value too large.
    if "max_tokens" in body and (
        "max_completion_tokens" in said
        or ("max_tokens" in named and _UNSUPPORTED.search(said))
    ):
        return "max_tokens"
    # `top_p` first: "`temperature` and `top_p` cannot both be specified"
    # (Anthropic) keeps the run's temperature, 0 by default for repeatable
    # replies. "`top_p` is deprecated for this model" (recent Claude models).
    # Only a refusal: a value out of the server's range ("top_p must be in
    # (0, 1], got 0.0", vLLM) is the user's error to see.
    if (
        is_number(body.get("top_p"))
        and ("top_p" in said.lower() or "top_p" in named)
        and (_UNSUPPORTED.search(said) or _REFUSED_TOP_P.search(said))
    ):
        return "top_p"
    # A value outside 0–1 may just be out of range: the user's error to see.
    sent = body.get("temperature")
    in_range = is_number(sent) and 0 <= sent <= 1
    if in_range and ("temperature" in said.lower() or "temperature" in named):
        return "temperature"
    # JSON or text mode is a hint (the prompt asks for the form too); a schema
    # the user wrote is theirs to see refused. Only an error aimed at the field
    # itself: its `param` (OpenAI) or, with none named, a message saying it is
    # refused (Anthropic: "response_format.type: Input should be
    # 'json_schema'"). OpenAI's "'messages' must contain the word 'json' …
    # to use 'response_format'" (`param: messages`) is about the prompt.
    if body.get("response_format") in FORMAT_HINTS:
        if named:
            if any(n.startswith("response_format") for n in named):
                return "response_format"
        elif (
            "response_format" in said.lower()
            and (_UNSUPPORTED.search(said) or "input should be" in said.lower())
            and "must contain" not in said.lower()
        ):
            return "response_format"
    return None


def _without(body: dict, refused: str) -> dict:
    """``body`` without ``refused``; ``max_tokens`` under its newer name."""
    kept = {k: v for k, v in body.items() if k != refused}
    if refused == "max_tokens" and refused in body:
        kept.setdefault("max_completion_tokens", body[refused])
    return kept


def _remember_refusal(endpoint: Endpoint, refused: str, model, value, sent) -> None:
    """Spare the model's next calls the refusal — of that value only: a model
    that refuses the judge's temperature 0 may take the candidates' 0.7. A
    dropped temperature or JSON mode changes the replies, so it is said, once
    per model and value. ``value``: what the refused field held; ``sent``: the
    body the model answered."""
    entry = (refused, value if refused in _BY_VALUE else None)
    with _refused_lock:
        known = _refused_by.get(_served(endpoint), ())
        if entry in known:
            return
        _refused_by[_served(endpoint)] = (*known, entry)
    if refused == "top_p":
        still = ", and its temperature still applies" if "temperature" in sent else ""
        print(
            f"⚠  {model} doesn't accept top_p {value:g}: it is left out{still}",
            file=sys.stderr,
            flush=True,
        )
    elif refused == "temperature":
        print(
            f"⚠  {model} doesn't accept temperature {value:g}: it runs at its"
            " own default, so its replies may vary from one run to the next",
            file=sys.stderr,
            flush=True,
        )
    elif refused == "response_format":
        kind = value.get("type") if isinstance(value, dict) else value
        print(
            f"⚠  {model} doesn't accept response_format {kind}: it runs without"
            " it, so only the prompt asks for that form",
            file=sys.stderr,
            flush=True,
        )


def _failure(exc) -> str:
    """What a transport error was, in two words."""
    if isinstance(exc, httpx.TimeoutException):
        return "timed out"
    return "failed to connect"


def _priced(result: dict, endpoint: Endpoint, reported: bool = False) -> dict:
    """``result`` with its cost from the provider's ``pricing`` when it prices
    this model: prompt tokens × input + completion tokens × output. The price
    the user configured (their contract price) wins over a cost the server
    reports. Applied on the way out, to a fresh reply and a cache hit alike,
    so the cache keeps the server's figures and a price change needs no refetch.
    ``reported``: the server gave a cost, 0 included. A paid token count of 0
    means the server didn't count (no reply is empty): the cost is the one the
    server reports, else unknown, never free."""
    if endpoint.price is None:
        # `pricing` without this model, and no cost from the server: unknown,
        # not free — unless the server says 0.
        if endpoint.has_pricing and not (result["cost"] or reported):
            return {**result, "cost_unknown": True}
        return result
    price_in, price_out = endpoint.price
    if (price_in and not result["prompt_tokens"]) or (
        price_out and not result["completion_tokens"]
    ):
        known = result["cost"] or reported  # a 0.2.3 cache entry has no flag
        return result if known else {**result, "cost_unknown": True}
    cost = result["prompt_tokens"] * price_in + result["completion_tokens"] * price_out
    return {**result, "cost": cost}


def openrouter_request(
    client: httpx.Client,
    prompt: str,
    model: str,
    temperature: float = 0,
    max_tokens: int = 4096,
    system: str | None = None,
    timeout: int = 120,
    use_cache: bool = True,
    sample: int = 0,
    providers_config: dict | None = None,
    params: dict | None = None,
    request_interval: float | None = None,
    timeout_setting: str | None = None,
) -> dict:
    """Call the model's server (or the cache) and return ``{response, *_tokens, cost, latency_s, finish_reason}``.

    ``model`` is an OpenRouter id, or a local one (``ollama:llama3.2``) served
    by a provider from ``providers.BUILTIN`` or the config's ``providers:``
    block (``providers_config``). A local server's missing usage fields count
    as 0 (so its reply costs 0 unless it reports a cost), and it gets its own
    ``timeout`` and ``concurrency`` from the provider settings. A provider whose
    ``pricing`` prices the model sets the cost from the tokens instead
    (``_priced``), on a cache hit too; the cache key never includes it.

    ``latency_s`` is the wall time of the attempt that succeeded, in seconds:
    request sent → reply parsed, without the retries and backoff waits before
    it. It is cached with the reply, so a cache hit reports the latency measured
    when the reply was fetched (``None`` for an entry cached before latency was
    recorded). ``sample`` (``repeats``) gives the n-th repeat of an identical
    request its own cache entry; sample 0 keeps the plain request key.

    ``request_interval`` is the run's (the top-level key): seconds between two
    requests to one server, unless its provider sets its own (see ``_paced``).
    ``timeout_setting`` names where an OpenRouter ``timeout`` other than the
    default comes from, for the timeout message (the advisor's).

    ``params`` are more request-body fields (``top_p``, ``seed``,
    ``response_format``, ``inference.extra_body``); they are part of the cache
    key, and leave it unchanged when empty.

    The returned dict carries an extra ``from_cache`` flag so callers can skip
    rate-limit sleeps on a cache hit; that flag is never persisted in the cache.
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": clean_text(system)})
    messages.append({"role": "user", "content": clean_text(prompt)})
    try:
        endpoint = providers.resolve(model, providers_config, request_interval)
    except (
        ProviderError
    ) as exc:  # `validate` catches it first; callers handle RuntimeError
        raise RuntimeError(str(exc)) from exc

    # The request body fully determines the response — it is the cache key.
    payload = {
        "model": clean_text(endpoint.model),
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": messages,
    }
    for name, value in (params or {}).items():
        payload.setdefault(name, value)  # never model / messages / sampling basics
    # The key names the full id (`ollama:qwen2.5`) and the server's address, so
    # two servers that both call a model `qwen2.5` — or one provider name that
    # points at a test and a production gateway — never share entries; for
    # OpenRouter it is the payload itself. Repeats of one request need their own
    # entries, or every repeat would replay the first reply. `sample` is never
    # sent to the API.
    keyed = {**payload, "model": clean_text(model)}
    if endpoint.local:
        keyed["base_url"] = _endpoint_url(endpoint)
    try:  # `validate` rejects these first; httpx would refuse them too
        json_problem(payload)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            f"the request holds a value that isn't JSON ({error_text(exc)}): check"
            " inference.extra_body and inference.response_format"
        ) from exc
    key = cache.sha256_key({**keyed, "sample": sample} if sample else keyed)
    if use_cache:
        cached = cache.get(key)
        # A cache hit is checked exactly like a fresh response; a tampered or
        # stale-format entry is a miss (refetched and overwritten), not a crash.
        if cached is not None and _result_problem(cached) is None:
            latency = cached.get("latency_s")
            return _priced(
                {
                    **{k: cached[k] for k in _RESULT_KEYS},
                    "response": clean_text(cached["response"]),
                    "latency_s": _latency(latency),
                    "finish_reason": _finish(cached.get("finish_reason")),
                    "from_cache": True,
                },
                endpoint,
                cached.get("cost_reported") is True,
            )

    headers = _endpoint_headers(endpoint)
    secrets = _secrets(endpoint, headers)
    label = _label(endpoint)
    # What is sent: the payload under the vendor's field names (the cache key
    # keeps ours), minus what this model is known to refuse (`_adapted`).
    names = dict(endpoint.rename)
    body = {names.get(k, k): v for k, v in payload.items()}
    for refused, value in _refused_by.get(_served(endpoint), ()):
        if value is None or body.get(refused) == value:
            body = _without(body, refused)
    adapted = []  # what this call leaves out after a refusal
    if endpoint.local:
        url = _endpoint_url(endpoint, "chat/completions")
        timeout = endpoint.timeout
        client = client_for(client, endpoint)
    else:
        url = OPENROUTER_URL

    # OpenRouter free/slow models 504 intermittently; retry transient failures so a
    # single flaky call doesn't abort the whole benchmark run. Backoff: 1s, 2s, 4s,
    # longer for rate limits (see _backoff). A transient code may arrive on the
    # HTTP status line or in the JSON error body. A request repeated without a
    # refused field is no retry: it doesn't use up an attempt (each field can be
    # left out only once).
    attempt = 0
    earlier = []  # why each earlier attempt failed
    while True:
        if CANCELLED.is_set():  # Ctrl-C: no new attempt, no more retries
            raise RuntimeError("cancelled")
        last = attempt == MAX_RETRIES - 1
        try:
            # A local server's slot, then the server's request interval, come
            # before the timer starts: waiting for them is not the model's latency.
            with _slot(endpoint), _paced(endpoint):
                started = time.perf_counter()
                response = client.post(
                    url=url,
                    headers=headers,
                    json=body,
                    timeout=timeout,  # default httpx timeout is 5s — too short for free models
                )
                try:
                    full = response.json()
                except ValueError:  # HTML error page, empty body, bad encoding...
                    full = None
                latency = time.perf_counter() - started
        except httpx.HTTPError as exc:
            # Local timeout / connection failure — treat like an upstream 504.
            # Any other client-side error (bad gzip, redirect loop) fails at once.
            if last or not isinstance(exc, httpx.TransportError):
                tries = f"after {attempt + 1} attempt(s)"
                # Attempts that failed otherwise (a rate limit, then a timeout).
                others = list(dict.fromkeys(earlier))
                if others == [_failure(exc)]:
                    others = []
                mixed = f"; earlier attempts: {', '.join(others)}" if others else ""
                if isinstance(exc, httpx.TimeoutException):
                    seconds = _seconds(_timeout_seconds(exc) or timeout)
                    if endpoint.local:
                        setting = f"providers.{endpoint.provider}.timeout"
                    else:
                        setting = timeout_setting or "the default for OpenRouter"
                    what = f"timed out {tries} ({seconds} s each, {setting})"
                    if others:
                        what = (
                            f"timed out on the last of {attempt + 1} attempts"
                            f" ({seconds} s, {setting}{mixed})"
                        )
                elif isinstance(exc, httpx.TransportError):
                    what = f"failed to connect ({error_text(exc)}) {tries}{mixed}"
                else:
                    what = f"failed ({error_text(exc)}) {tries}"
                hint = connect_hint(exc, endpoint) if endpoint.local else ""
                message = f"{label} request {what}" + (f" — {hint}" if hint else "")
                # A timeout reads as a finished sentence (its hint, when there
                # is one, ends without a period of its own).
                if isinstance(exc, httpx.TimeoutException) and not message.endswith(
                    (".", "!", "?")
                ):
                    message += "."
                raise RuntimeError(message) from exc
            print(
                f"{label} request failed for {model} (attempt"
                f" {attempt + 1}/{MAX_RETRIES}); retrying in {2**attempt}s:"
                f" {_cut(error_text(exc), RETRY_DETAIL_MAX)}",
                file=sys.stderr,
                flush=True,
            )
            time.sleep(2**attempt)
            earlier.append(_failure(exc))
            attempt += 1
            continue

        status = response.status_code
        # A gateway to Gemini may pass on its error body as is: in a list.
        if isinstance(full, list) and len(full) == 1 and isinstance(full[0], dict):
            full = full[0] if "error" in full[0] else None
        if not isinstance(full, dict):  # also a bare JSON list / string / null
            full = None
        error = full.get("error") if full is not None else None
        code = error.get("code") if isinstance(error, dict) else None
        kind = error.get("type") if isinstance(error, dict) else None
        no_credit = any(c in NO_CREDIT_CODES for c in (code, kind) if type(c) is str)
        transient = not no_credit and (
            status in RETRYABLE_CODES
            or (isinstance(code, int) and code in RETRYABLE_CODES)
        )
        failed = status >= 400 or full is None or error is not None
        rate_limited = 429 in (status, code)
        raw = "" if full is not None else response.text
        refused = _refused_field(endpoint, status, error, full, body, raw)
        if refused:
            adapted.append((refused, body.get(refused)))
            body = _without(body, refused)
            continue
        if failed and transient and not last:
            headers_in = getattr(response, "headers", None) or {}
            wait = _backoff(attempt, rate_limited, headers_in.get("retry-after"))
            said = _error_detail(error, full, secrets)
            if error is None and not said:  # no message field: the body itself
                said = _masked(_message_of(full or response.text), secrets)
            said = _cut(said, RETRY_DETAIL_MAX)
            print(
                f"{label} {_masked(str(code or status), secrets)} for {model} (attempt {attempt + 1}/{MAX_RETRIES});"
                f" retrying in {wait:.0f}s" + (f": {said}" if said else "..."),
                file=sys.stderr,
                flush=True,
            )
            time.sleep(wait)
            earlier.append(f"HTTP {_masked(str(code or status), secrets)}")
            attempt += 1
            continue
        break

    # The free-model advice is OpenRouter's; a local server's 429 is its own.
    hint = RATE_LIMIT_HINT if rate_limited and not endpoint.local else ""
    # Refused credentials: which key (OPENROUTER_API_KEY, or the provider's).
    # OpenRouter's 403 is a moderation block, not the key: only its 401 is.
    refused = (401, 403) if endpoint.local else (401,)
    if status in refused or code in refused:
        hint = auth_hint(endpoint)
    if error is not None:
        message = _error_detail(error, full, secrets)
        # The body's own code only when it says more than the status line
        # (local servers send `"code": null`).
        shown = ""
        if code is not None and str(code) != str(status):
            shown = f" {_masked(str(code), secrets)}"
        detail = f": {message}" if message else ""
        raise RuntimeError(
            with_hint(f"{label} error{shown} (HTTP {status}){detail}", hint)
        )
    if full is None:
        raise RuntimeError(
            with_hint(
                f"{label} returned a non-JSON response (HTTP {status}):"
                f" {_masked(response.text, secrets)[:ERROR_DETAIL_MAX]!r}",
                hint,
            )
        )
    if status >= 400:
        # `{"object": "error", "message": …}` (vLLM), or a body in no known shape.
        said = _error_detail(None, full, secrets)
        said = said or _masked(str(full), secrets)[:ERROR_DETAIL_MAX]
        raise RuntimeError(with_hint(f"{label} HTTP {status}: {said}", hint))
    for refused, value in adapted:  # it answered without them: the problem
        _remember_refusal(endpoint, refused, model, value, body)
    try:
        usage = full["usage"] if not endpoint.local else full.get("usage") or {}
        request_result = {
            "response": _content_text(full["choices"][0]["message"].get("content")),
            "prompt_tokens": _usage_value(usage, "prompt_tokens", endpoint),
            "completion_tokens": _usage_value(usage, "completion_tokens", endpoint),
            "cost": _usage_value(usage, "cost", endpoint),
            "latency_s": round(latency, 3),
            "finish_reason": _finish(full["choices"][0].get("finish_reason")),
        }
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise RuntimeError(
            f"{label} returned a malformed response (HTTP {status},"
            f" {type(exc).__name__}: {exc}):"
            f" {_masked(str(full), secrets)[:ERROR_DETAIL_MAX]}"
        ) from exc
    problem = _result_problem(request_result)
    if problem:
        finish = full["choices"][0].get("finish_reason")
        reason = f" (finish_reason: {_masked(str(finish), secrets)})" if finish else ""
        # The provider failed midway: OpenRouter puts the error in the choice.
        failure = full["choices"][0].get("error")
        if failure:
            said = _error_detail(failure, secrets=secrets)
            raise RuntimeError(f"{label} returned {problem}{reason}: {said}")
        raise RuntimeError(
            f"{label} returned {problem}.{_empty_hint(problem, finish)}{reason}"
        )
    request_result["response"] = clean_text(request_result["response"])
    cost = usage.get("cost") if endpoint.local else None
    reported = is_number(cost) and cost >= 0
    if use_cache:
        _cache_set(
            key, {**request_result, **({"cost_reported": True} if reported else {})}
        )
    return _priced({**request_result, "from_cache": False}, endpoint, reported)


def _finish(value) -> str | None:
    """The reply's ``finish_reason`` (``"length"`` when cut at ``max_tokens``),
    or ``None`` when the server gives none or an older cache entry lacks it."""
    return value if isinstance(value, str) and value else None


def _latency(value) -> float | None:
    """A cached latency in seconds, or ``None`` when absent or unusable."""
    return float(value) if is_number(value) and value >= 0 else None


def _price(value) -> float | None:
    """A per-token USD price, or ``None`` (unknown) when it is not a finite
    non-negative number — e.g. the ``-1`` OpenRouter quotes for its routers."""
    if value is None:  # unknown — e.g. a router's price as stored in the models cache
        return None
    try:
        price = float(value or 0)  # "" reads as free, as OpenRouter means
    except (TypeError, ValueError, OverflowError):
        return None
    return price if math.isfinite(price) and price >= 0 else None


def _normalize(meta: dict) -> dict:
    """``{prompt, completion, context_length, text, max_output}`` with unknown
    values as ``None``."""
    context = _positive_int(meta.get("context_length"))
    text = meta.get("text")
    return {
        # An absent key reads as free (OpenRouter omits zero prices); None is unknown.
        "prompt": _price(meta.get("prompt", "")),
        "completion": _price(meta.get("completion", "")),
        "context_length": context,
        "text": text if isinstance(text, bool) else None,
        # The provider's cap on completion tokens for this model.
        "max_output": _positive_int(meta.get("max_output")),
    }


def _positive_int(value) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number > 0 else None


def _is_text(architecture) -> bool | None:
    """Text in, text only out; ``None`` when the catalog doesn't say."""
    arch = architecture if isinstance(architecture, dict) else {}
    ins, outs = arch.get("input_modalities"), arch.get("output_modalities")
    if not (isinstance(ins, list) and isinstance(outs, list)):
        return None
    return "text" in ins and outs == ["text"]


def _parse_models(data: list) -> dict:
    """Reduce the raw ``/models`` payload to ``{id: {prompt, completion, context_length, text, max_output}}``.

    Prices are per-token USD floats (``0`` for free models) or ``None`` when the
    catalog's value is unusable; a malformed entry never sinks the whole catalog.
    """
    models = {}
    for entry in data:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        pricing = entry.get("pricing")
        pricing = pricing if isinstance(pricing, dict) else {}
        top = entry.get("top_provider")
        models[entry["id"]] = _normalize(
            {
                **pricing,
                "context_length": entry.get("context_length"),
                "text": _is_text(entry.get("architecture")),
                "max_output": top.get("max_completion_tokens")
                if isinstance(top, dict)
                else None,
            }
        )
    return models


def fetch_models(client: httpx.Client, use_cache: bool = True) -> dict:
    """Return ``{model_id: {prompt, completion, context_length, text, max_output}}`` from OpenRouter.

    The catalog is cached on disk for ``MODELS_TTL_SECONDS`` (24h); a fresh cache
    is served without a network call. Prices are per-token USD floats, or
    ``None`` when unknown (negative, non-numeric); callers treat ``None`` as
    "no pricing".
    """
    if use_cache and os.path.exists(MODELS_CACHE_PATH):
        try:
            with open(MODELS_CACHE_PATH) as f:
                cached = json.load(f)
            fresh = time.time() - cached.get("fetched_at", 0) < MODELS_TTL_SECONDS
            if fresh and cached.get("format") == MODELS_CACHE_FORMAT:
                return {k: _normalize(v) for k, v in cached["models"].items()}
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            OverflowError,
        ):
            pass  # corrupt cache file — refetch and overwrite it

    response = client.get(
        url=OPENROUTER_MODELS_URL, headers=_auth_headers(), timeout=30
    )
    try:
        full = response.json()
        if "error" in full:
            raise RuntimeError(f"OpenRouter error: {full['error']}")
        models = _parse_models(full.get("data", []))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise RuntimeError(
            "OpenRouter returned an unusable model catalog"
            f" (HTTP {response.status_code}): {type(exc).__name__}: {exc}"
        ) from exc

    try:
        os.makedirs(cache.CACHE_DIR, exist_ok=True)
        with open(MODELS_CACHE_PATH, "w") as f:
            json.dump(
                {
                    "format": MODELS_CACHE_FORMAT,
                    "fetched_at": time.time(),
                    "models": models,
                },
                f,
                indent=4,
            )
    except OSError as exc:
        print(
            f"⚠️  Could not cache the model catalog ({error_text(exc)}); continuing.",
            file=sys.stderr,
        )
    return models


def check_settings(client: httpx.Client, endpoint: Endpoint) -> None:
    """Raise ``RuntimeError`` for settings no request could be sent with (an
    expanded URL that isn't usable, a bad key or header, an unusable
    ``ca_bundle``). Sends nothing: what ``run`` checks of a server it doesn't
    ask for its models (``check_models`` false)."""
    client_for(client, endpoint)
    _endpoint_url(endpoint, "models")
    _endpoint_headers(endpoint)


def fetch_local_models(client: httpx.Client, endpoint: Endpoint) -> list[str] | None:
    """The model names a local server lists at ``GET {base_url}/models``.

    ``None`` when it answers without a usable list (some servers don't implement
    it). An unreachable server raises ``httpx.TransportError`` for the caller to
    report, refused credentials :class:`Rejected`, an unset ``${VAR}`` or an
    unusable ``ca_bundle`` ``RuntimeError``. Used by ``run`` to check, before
    any completion call, that each local server is up and has its models.
    """
    server = client_for(client, endpoint)
    url = _endpoint_url(endpoint, "models")
    headers = _endpoint_headers(endpoint)
    with _paced(endpoint):  # the first completion call waits its interval too
        response = server.get(
            url=url,
            headers=headers,
            timeout=min(MODELS_CHECK_TIMEOUT, endpoint.timeout),
        )
    if response.status_code in (401, 403, 407):
        what = (
            "the proxy wants credentials"
            if response.status_code == 407
            else ("it refused the credentials")
        )
        hint = (
            " Set HTTPS_PROXY with them, or add the host to NO_PROXY."
            if response.status_code == 407
            else auth_hint(endpoint)
        )
        try:
            body = response.json()
        except ValueError:  # an HTML page, an empty body
            body = None
        said = ""
        if isinstance(body, dict):
            said = _error_detail(body.get("error"), body, _secrets(endpoint, headers))
        raise Rejected(with_hint(f"{what} (HTTP {response.status_code}): {said}", hint))
    try:
        data = response.json().get("data") if response.status_code < 400 else None
    except (ValueError, AttributeError):
        return None
    if not isinstance(data, list):
        return None
    return [
        m["id"] for m in data if isinstance(m, dict) and isinstance(m.get("id"), str)
    ]
