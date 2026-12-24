"""A company LLM gateway as a provider: its auth header, fixed headers,
``${VAR}`` settings, CA bundle, request parameters and the preflight diagnosis."""

from __future__ import annotations

import ssl

import httpx
import pytest

from evalblink import cache, evaluator, main, openrouter, providers, runner
from evalblink.openrouter import openrouter_request
from evalblink.providers import ProviderError
from evalblink.validator import validate

GATEWAY = {
    "custom": {
        "base_url": "https://custom.corp.example/v1",
        "api_key_env": "CUSTOM_API_KEY",
    }
}


def _gateway(**settings):
    return {"custom": {**GATEWAY["custom"], **settings}}


@pytest.fixture
def store(monkeypatch):
    """An in-memory response cache."""
    entries = {}
    monkeypatch.setattr(cache, "get", entries.get)
    monkeypatch.setattr(cache, "set", entries.__setitem__)
    return entries


# ── settings ──────────────────────────────────────────────────────────────────


def test_a_gateway_shares_the_run_concurrency_and_a_builtin_server_does_not():
    assert providers.resolve("custom:m", GATEWAY).concurrency is None
    assert providers.resolve("custom:m", _gateway(concurrency=3)).concurrency == 3
    assert providers.resolve("ollama:m").concurrency == 1
    config = {"models": ["custom:m", "ollama:a"], "providers": GATEWAY}
    assert runner._local_limits(config) == " (ollama: 1 at a time)"


@pytest.mark.parametrize(
    "settings, expected",
    [
        ({}, {"Authorization": "Bearer k-123"}),
        ({"api_key_header": "X-API-Key"}, {"X-API-Key": "k-123"}),
        (
            {"api_key_header": "X-API-Key", "api_key_prefix": "Token"},
            {"X-API-Key": "Token k-123"},
        ),
        ({"api_key_prefix": ""}, {"Authorization": "k-123"}),
        ({"api_key_prefix": "Bearer "}, {"Authorization": "Bearer k-123"}),
    ],
)
def test_the_key_goes_in_the_configured_header(monkeypatch, settings, expected):
    monkeypatch.setenv("CUSTOM_API_KEY", " k-123 ")
    endpoint = providers.resolve("custom:m", _gateway(**settings))
    assert endpoint.request_headers() == expected


def test_fixed_headers_read_the_environment(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    monkeypatch.setenv("APP_ID", "conv-analysis")
    endpoint = providers.resolve(
        "custom:m", _gateway(headers={"X-App-Id": "${APP_ID}", "X-Team": "risk"})
    )
    assert endpoint.request_headers() == {
        "X-App-Id": "conv-analysis",
        "X-Team": "risk",
        "Authorization": "Bearer k",
    }
    monkeypatch.delenv("APP_ID")
    with pytest.raises(ProviderError, match=r"headers.X-App-Id uses \$\{APP_ID\}"):
        endpoint.request_headers()
    assert endpoint.missing() == [
        "APP_ID is not set (providers.custom.headers.X-App-Id reads it)"
    ]


def test_a_non_ascii_key_or_header_is_refused(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k\u2019s")  # a pasted curly quote
    with pytest.raises(ProviderError, match="non-ASCII"):
        providers.resolve("custom:m", GATEWAY).request_headers()
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    monkeypatch.setenv("TEAM", "équipe")
    endpoint = providers.resolve("custom:m", _gateway(headers={"X-Team": "${TEAM}"}))
    with pytest.raises(ProviderError, match="headers.X-Team contains a non-ASCII"):
        endpoint.request_headers()


def test_base_url_reads_the_environment(monkeypatch):
    endpoint = providers.resolve("custom:m", {"custom": {"base_url": "${CUSTOM_URL}/"}})
    monkeypatch.delenv("CUSTOM_URL", raising=False)
    with pytest.raises(ProviderError, match=r"base_url uses \$\{CUSTOM_URL\}"):
        endpoint.url()
    assert endpoint.label() == "${CUSTOM_URL}"
    monkeypatch.setenv("CUSTOM_URL", "https://gw.example/v1/")
    assert endpoint.url() == "https://gw.example/v1"


def test_ca_bundle_is_relative_to_the_yaml(tmp_path, monkeypatch):
    settings = {"base_url": "https://gw/v1", "ca_bundle": "certs/ca.pem"}
    settings["_base_dir"] = str(tmp_path)
    endpoint = providers.resolve("gw:m", {"gw": settings})
    assert endpoint.ca_path() == str(tmp_path / "certs" / "ca.pem")
    corp = str(tmp_path.parent / "corp.pem")
    monkeypatch.setenv("CA", corp)
    absolute = providers.resolve("gw:m", {"gw": {**settings, "ca_bundle": "${CA}"}})
    assert absolute.ca_path() == corp
    system = providers.resolve("gw:m", {"gw": {**settings, "ca_bundle": "system"}})
    assert system.ca_path() == "system"


def test_load_config_anchors_ca_bundle_at_the_yaml(tmp_path):
    path = tmp_path / "bench.yaml"
    path.write_text(
        "providers:\n  gw: {base_url: 'https://gw/v1', ca_bundle: ca.pem}\n"
        "  other: {base_url: 'https://o/v1'}\n"
    )
    config = main.load_config(str(path))
    assert config["providers"]["gw"]["_base_dir"] == str(tmp_path)
    assert "_base_dir" not in config["providers"]["other"]


# ── the request ───────────────────────────────────────────────────────────────


def test_a_gateway_request(client_factory, completion, store, monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    monkeypatch.setenv("CUSTOM_URL", "https://gw.example/v1")
    config = {
        "custom": {
            "base_url": "${CUSTOM_URL}",
            "api_key_env": "CUSTOM_API_KEY",
            "api_key_header": "X-API-Key",
            "headers": {"X-App-Id": "evals"},
        }
    }
    client = client_factory(completion("ok"))
    params = {"response_format": {"type": "json_object"}, "seed": 7}
    openrouter_request(
        client, "Hi", "custom:org/model:v2", providers_config=config, params=params
    )
    call = client.calls[0]
    assert call["url"] == "https://gw.example/v1/chat/completions"
    assert call["headers"] == {"X-App-Id": "evals", "X-API-Key": "k"}
    assert call["json"]["model"] == "org/model:v2"
    assert call["json"]["response_format"] == {"type": "json_object"}
    assert call["json"]["seed"] == 7
    assert call["timeout"] == 600


def test_params_never_replace_the_request_basics(client_factory, completion, store):
    client = client_factory(completion("ok"))
    params = {"model": "other", "temperature": 2, "top_k": 5}
    openrouter_request(client, "Hi", "ollama:m", temperature=0, params=params)
    body = client.calls[0]["json"]
    assert (body["model"], body["temperature"], body["top_k"]) == ("m", 0, 5)


def test_one_provider_name_on_two_gateways_never_shares_cache_entries(
    client_factory, completion, store, monkeypatch
):
    config = {"custom": {"base_url": "${CUSTOM_URL}"}}
    client = client_factory([completion("test gateway"), completion("prod gateway")])
    monkeypatch.setenv("CUSTOM_URL", "https://test.gw/v1")
    first = openrouter_request(client, "Hi", "custom:m", providers_config=config)
    monkeypatch.setenv("CUSTOM_URL", "https://prod.gw/v1")
    second = openrouter_request(client, "Hi", "custom:m", providers_config=config)
    assert (first["response"], second["response"]) == ("test gateway", "prod gateway")
    again = openrouter_request(client, "Hi", "custom:m", providers_config=config)
    assert again["from_cache"] and len(client.calls) == 2


def test_params_get_their_own_cache_entries(client_factory, completion, store):
    client = client_factory([completion("plain"), completion("json")])
    plain = openrouter_request(client, "Hi", "openai/gpt-4o-mini", params={})
    fmt = {"response_format": {"type": "json_object"}}
    as_json = openrouter_request(client, "Hi", "openai/gpt-4o-mini", params=fmt)
    assert (plain["response"], as_json["response"]) == ("plain", "json")
    assert openrouter_request(client, "Hi", "openai/gpt-4o-mini")["from_cache"]


def test_an_unset_variable_fails_the_call_clearly(client_factory, store, monkeypatch):
    monkeypatch.delenv("CUSTOM_URL", raising=False)
    config = {"custom": {"base_url": "${CUSTOM_URL}"}}
    with pytest.raises(RuntimeError, match=r"uses \$\{CUSTOM_URL\}, which is not set"):
        openrouter_request(
            client_factory({}), "Hi", "custom:m", providers_config=config
        )


def test_a_rejected_key_says_what_to_check(client_factory, store, monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    denied = httpx.Response(401, json={"error": {"message": "invalid token"}})
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([denied]), "Hi", "custom:m", providers_config=GATEWAY
        )
    message = str(exc.value)
    assert "invalid token" in message
    assert "Check CUSTOM_API_KEY and how it is sent: in `Authorization`" in message
    assert "invalid token. Check CUSTOM_API_KEY" in message


@pytest.mark.parametrize(
    "settings, server, joined",
    [
        (
            {},
            "Missing Authentication header",
            "error (HTTP 401): Missing Authentication header. Check CUSTOM_API_KEY",
        ),
        ({}, "Invalid key.", "Invalid key. Check CUSTOM_API_KEY"),
        (
            {"api_key_env": None},
            "Unauthorized",
            "Unauthorized. The server wants credentials:",
        ),
    ],
)
def test_the_auth_hint_is_its_own_sentence(
    client_factory, store, monkeypatch, settings, server, joined
):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    denied = httpx.Response(401, json={"error": {"message": server, "code": 401}})
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([denied]),
            "Hi",
            "custom:m",
            providers_config=_gateway(**settings),
        )
    assert joined in str(exc.value) and ".." not in str(exc.value)
    assert "401 (HTTP 401)" not in str(exc.value)


@pytest.mark.parametrize(
    "body", [{"error": {"message": ""}}, {"error": ""}, {"error": {"message": None}}]
)
def test_an_empty_server_message_leaves_no_colon(
    client_factory, store, monkeypatch, body
):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    denied = httpx.Response(401, json=body)
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([denied]), "Hi", "custom:m", providers_config=GATEWAY
        )
    message = str(exc.value)
    assert "error (HTTP 401). Check CUSTOM_API_KEY" in message
    assert ":." not in message and "): " not in message


def test_a_rejected_non_json_reply_gets_a_separate_hint(
    client_factory, store, monkeypatch
):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    denied = httpx.Response(403, text="Forbidden")
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([denied]), "Hi", "custom:m", providers_config=GATEWAY
        )
    assert "(HTTP 403): 'Forbidden'. Check CUSTOM_API_KEY" in str(exc.value)


def test_a_provider_timeout_names_its_setting(client_factory, store, monkeypatch):
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    request = httpx.Request(
        "POST",
        "https://custom.corp.example/v1/chat/completions",
        extensions={
            "timeout": dict.fromkeys(("connect", "read", "write", "pool"), 0.6)
        },
    )
    slow = httpx.ReadTimeout("timed out", request=request)
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([slow]), "Hi", "custom:m", providers_config=GATEWAY
        )
    message = str(exc.value)
    assert message.startswith(
        "custom (https://custom.corp.example/v1) request timed out after"
        f" {openrouter.MAX_RETRIES} attempt(s) (0.6 s each, providers.custom.timeout)"
    )
    # Without the request, the configured value.
    with pytest.raises(
        RuntimeError, match=r"\(0\.25 s each, providers\.custom\.timeout\)"
    ):
        openrouter_request(
            client_factory([httpx.ReadTimeout("timed out")]),
            "Hi",
            "custom:m",
            providers_config=_gateway(timeout=0.25),
        )


@pytest.mark.parametrize(
    "kind, end",
    [
        (
            httpx.ReadTimeout,
            (
                " — the server took longer than its timeout to answer. Raise"
                " providers.custom.timeout if it is just slow."
            ),
        ),
        (
            httpx.ConnectTimeout,
            (
                " — no answer while connecting. Check the VPN, a firewall or the"
                " proxy settings, or raise providers.custom.timeout if it is too low."
            ),
        ),
    ],
)
def test_a_provider_timeout_ends_with_a_full_stop(
    client_factory, store, monkeypatch, kind, end
):
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    for var in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "https_proxy", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([kind("timed out")]),
            "Hi",
            "custom:m",
            providers_config=GATEWAY,
        )
    message = str(exc.value)
    assert message.endswith(end), message
    assert ".." not in message


def test_request_params_from_inference():
    assert runner.request_params({"temperature": 0, "max_tokens": 9}) == {}
    assert runner.request_params(
        {
            "top_p": 0.9,
            "seed": 1,
            "response_format": "json_object",
            "extra_body": {"top_k": 20},
        }
    ) == {
        "top_k": 20,
        "top_p": 0.9,
        "seed": 1,
        "response_format": {"type": "json_object"},
    }


def test_the_judge_never_gets_the_candidate_params(monkeypatch, completion):
    seen = []

    def fake_request(client, prompt, model, *args, **kwargs):
        seen.append((model, kwargs.get("params")))
        return {
            **completion("4")["usage"],
            "response": '{"score": 4}',
            "latency_s": 0.1,
        }

    monkeypatch.setattr(runner, "openrouter_request", fake_request)
    monkeypatch.setattr(evaluator, "openrouter_request", fake_request)
    config = {
        "models": ["custom:m"],
        "providers": GATEWAY,
        "inference": {"response_format": "json_object"},
        "evaluation": {"judge_model": "custom:judge"},
    }
    case = {"id": "c", "evaluation": "llm_judge", "criteria": "ok"}
    prompt = {"id": "v1", "template": "x"}
    runner._evaluate_case(None, "custom:m", prompt, config, case, False, False)
    assert seen[0] == ("custom:m", {"response_format": {"type": "json_object"}})
    assert seen[1][0] == "custom:judge" and not seen[1][1]


# ── TLS ───────────────────────────────────────────────────────────────────────


def test_a_ca_bundle_gets_its_own_client(
    tmp_path, monkeypatch, client_factory, completion, store
):
    ca = tmp_path / "ca.pem"
    ca.write_text("-----BEGIN CERTIFICATE-----\n")
    built = []

    def fake_tls_client(path):
        built.append(path)
        return client_factory(completion("via the corporate CA"))

    monkeypatch.setattr(openrouter, "_tls_client", fake_tls_client)
    config = {"gw": {"base_url": "https://gw/v1", "ca_bundle": str(ca)}}
    shared = client_factory(completion("via the default client"))
    for _ in range(2):
        result = openrouter_request(
            shared, "Hi", "gw:m", providers_config=config, use_cache=False
        )
    assert result["response"] == "via the corporate CA"
    assert built == [str(ca)] and shared.calls == []
    assert openrouter.client_for(shared, providers.resolve("ollama:m")) is shared
    openrouter.close_clients()
    assert openrouter._tls_clients == {}


def test_an_unusable_ca_bundle_is_a_clear_error(tmp_path):
    with pytest.raises(RuntimeError, match="is not a file"):
        openrouter._ssl_context(str(tmp_path / "missing.pem"))
    bad = tmp_path / "bad.pem"
    bad.write_text("not a certificate")
    with pytest.raises(RuntimeError, match="is not a PEM CA bundle"):
        openrouter._ssl_context(str(bad))


def test_ca_bundle_system_needs_truststore(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "truststore", None)
    with pytest.raises(RuntimeError, match=r'pip install "evalblink\[truststore\]"'):
        openrouter._ssl_context("system")


# ── diagnosis ─────────────────────────────────────────────────────────────────


def _endpoint(name="custom"):
    return providers.resolve(f"{name}:m", GATEWAY)


def _tls_failure():
    cause = ssl.SSLCertVerificationError(
        1,
        "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate",
    )
    exc = httpx.ConnectError(str(cause))
    exc.__cause__ = cause
    return exc


def _no_ca_env(monkeypatch):
    for name in ("REQUESTS_CA_BUNDLE", "SSL_CERT_FILE", "SSL_CERT_DIR"):
        monkeypatch.delenv(name, raising=False)


def test_connect_hints(monkeypatch):
    _no_ca_env(monkeypatch)
    hint = openrouter.connect_hint(_tls_failure(), _endpoint())
    assert "TLS certificate is not trusted" in hint
    assert "providers.custom.ca_bundle" in hint and "REQUESTS_CA_BUNDLE" not in hint
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", "/etc/corp.pem")
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    assert "doesn't read it" in openrouter.connect_hint(_tls_failure(), _endpoint())
    proxy = httpx.ProxyError("403 Forbidden")
    assert "NO_PROXY" in openrouter.connect_hint(proxy, _endpoint())
    dns = httpx.ConnectError("[Errno 8] nodename nor servname provided, or not known")
    assert "doesn't resolve" in openrouter.connect_hint(dns, _endpoint())
    slow = httpx.ConnectTimeout("timed out")
    assert "VPN" in openrouter.connect_hint(slow, _endpoint())
    assert "providers.custom.timeout" in openrouter.connect_hint(slow, _endpoint())
    late = openrouter.connect_hint(httpx.ReadTimeout("timed out"), _endpoint())
    assert "VPN" not in late and "Raise providers.custom.timeout" in late
    # `run`'s /models check waits 30 s at most: a 600 s setting didn't decide it.
    capped = httpx.Request(
        "GET",
        "https://custom.corp.example/v1/models",
        extensions={"timeout": {"connect": 30, "read": 30}},
    )
    late = openrouter.connect_hint(httpx.ReadTimeout("x", request=capped), _endpoint())
    assert late == (
        "the server took longer to answer: the model-list check waits at most"
        " 30 s, whatever providers.custom.timeout says"
    )
    slow = openrouter.connect_hint(
        httpx.ConnectTimeout("x", request=capped), _endpoint()
    )
    assert "VPN" in slow and "raise providers.custom.timeout" not in slow
    assert slow.endswith(
        "(the model-list check waits at most 30 s, whatever"
        " providers.custom.timeout says)"
    )
    refused = httpx.ConnectError("[Errno 61] Connection refused")
    assert "nothing listens" in openrouter.connect_hint(refused, _endpoint())
    assert "Start it: ollama serve" in openrouter.connect_hint(
        refused, providers.resolve("ollama:m")
    )


@pytest.mark.parametrize("env", ["SSL_CERT_FILE", "SSL_CERT_DIR"])
def test_the_tls_hint_names_the_ca_variable_that_replaces_the_public_cas(
    monkeypatch, env
):
    # httpx trusts only SSL_CERT_FILE (or SSL_CERT_DIR) when it is set: a public
    # gateway then fails, and a ca_bundle is not the first thing to check.
    _no_ca_env(monkeypatch)
    monkeypatch.setenv(env, "/secret/corp-ca.pem")
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", "/etc/other.pem")
    hint = openrouter.connect_hint(_tls_failure(), _endpoint())
    assert hint == (
        f"the server's TLS certificate isn't signed by a CA in {env}, which"
        f" replaces the usual public CAs. Check that {env} holds the gateway's"
        " CA, or unset it, or set providers.custom.ca_bundle (a PEM file, or"
        " `ca_bundle: system`), which this server then uses instead"
    )
    assert "/secret" not in hint  # the variable's name, never its value
    # A ca_bundle of its own replaces the variable: that hint is unchanged.
    with_ca = providers.resolve("custom:m", _gateway(ca_bundle="ca.pem"))
    assert env not in openrouter.connect_hint(_tls_failure(), with_ca)


def test_a_tls_failure_in_a_call_names_the_fix(client_factory, store, monkeypatch):
    monkeypatch.setattr(openrouter.time, "sleep", lambda s: None)
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([_tls_failure()]), "Hi", "custom:m", providers_config=GATEWAY
        )
    assert "CERTIFICATE_VERIFY_FAILED" in str(exc.value)
    assert "ca_bundle" in str(exc.value)


def test_fetch_local_models_reports_refused_credentials(client_factory, monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    for status, words in ((401, "refused the credentials"), (407, "proxy wants")):
        client = client_factory([httpx.Response(status, json={})])
        with pytest.raises(openrouter.Rejected, match=words) as exc:
            openrouter.fetch_local_models(client, _endpoint())
        assert f"(HTTP {status}). " in str(exc.value) and ".." not in str(exc.value)
    client = client_factory([httpx.Response(401, json={})])
    with pytest.raises(openrouter.Rejected) as exc:
        openrouter.fetch_local_models(client, _endpoint())
    assert str(exc.value).startswith(
        "it refused the credentials (HTTP 401). Check CUSTOM_API_KEY"
    )


# ── run preflight ─────────────────────────────────────────────────────────────


def _config(**extra):
    return {
        "name": "Gateway",
        "models": ["custom:m"],
        "providers": GATEWAY,
        "prompts": [{"id": "v1", "template": "Classify"}],
        "test_cases": [
            {"id": "a", "evaluation": "exact_match", "expected_output": "x"}
        ],
        **extra,
    }


def _run(monkeypatch, config, fetch):
    monkeypatch.setattr(main, "load_config", lambda p: config)
    monkeypatch.setattr(main.sys, "argv", ["evalblink", "run", "bench.yaml"])
    monkeypatch.setattr(main.openrouter, "fetch_local_models", fetch)
    ran = []
    monkeypatch.setattr(main.runner, "run", lambda *a, **k: ran.append(1) or ([], "t"))
    monkeypatch.setattr(main.reporter, "write", lambda *a, **k: {"passed": True})
    with pytest.raises(SystemExit) as exc:
        main.main()
    return exc.value.code, bool(ran)


def test_preflight_shows_the_real_cause(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")

    def fail(client, endpoint):
        raise _tls_failure()

    message, ran = _run(
        monkeypatch, _config(providers=_gateway(check_models=True)), fail
    )
    assert not ran
    assert message.startswith("✗  Can't reach custom at https://custom.corp.example/v1")
    assert "CERTIFICATE_VERIFY_FAILED" in message and "ca_bundle" in message


def test_preflight_shows_a_trust_store_reason_as_text(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")

    def fail(client, endpoint):
        # As truststore and httpx raise it: the OS reason as the single
        # argument, its tuple str() copied by httpx.
        cause = ssl.SSLCertVerificationError(
            "Le certificat «\xa0srv\xa0» n’est pas fiable."
        )
        middle = httpx.ConnectError(str(cause))
        middle.__cause__ = cause
        exc = httpx.ConnectError(str(middle))
        exc.__cause__ = middle
        raise exc

    config = _config(providers=_gateway(check_models=True, ca_bundle="system"))
    message, ran = _run(monkeypatch, config, fail)
    assert not ran
    assert message.startswith(
        "✗  Can't reach custom at https://custom.corp.example/v1"
        " (Le certificat « srv » n’est pas fiable.). The operating system"
    )


def test_preflight_timeout_names_the_setting(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")

    def fail(client, endpoint):
        request = httpx.Request(
            "GET",
            "https://custom.corp.example/v1/models",
            extensions={"timeout": dict.fromkeys(("connect", "read"), 0.001)},
        )
        raise httpx.ConnectTimeout("timed out", request=request)

    message, ran = _run(
        monkeypatch, _config(providers=_gateway(check_models=True, timeout=0.001)), fail
    )
    assert not ran
    assert "(timed out after 0.001 s). No answer while connecting." in message
    assert "VPN" in message and "providers.custom.timeout" in message


def test_preflight_timeout_names_its_30_s_cap(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    fetch = openrouter.fetch_local_models
    seen = {}

    class Slow:
        """A server slower than the check: httpx's timeout, as it raises it."""

        def get(self, url, headers, timeout):
            seen["timeout"] = timeout
            phases = dict.fromkeys(("connect", "read", "write", "pool"), timeout)
            request = httpx.Request("GET", url, extensions={"timeout": phases})
            raise httpx.ReadTimeout("timed out", request=request)

    def fail(client, endpoint):
        return fetch(Slow(), endpoint)

    message, ran = _run(
        monkeypatch, _config(providers=_gateway(check_models=True, timeout=600)), fail
    )
    assert not ran and seen["timeout"] == openrouter.MODELS_CHECK_TIMEOUT == 30
    assert message.endswith(
        "(timed out after 30 s). The server took longer to answer: the model-list"
        " check waits at most 30 s, whatever providers.custom.timeout says."
    )


def test_preflight_stops_on_refused_credentials(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")

    def refuse(client, endpoint):
        raise openrouter.Rejected("it refused the credentials (HTTP 401).")

    message, ran = _run(
        monkeypatch, _config(providers=_gateway(check_models=True)), refuse
    )
    assert not ran and "refused the credentials (HTTP 401)" in message


@pytest.mark.parametrize(
    "settings", [{}, {"check_models": None}, {"check_models": False}]
)
def test_a_provider_you_add_is_not_asked_for_its_models(monkeypatch, capsys, settings):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    config = _config(providers=_gateway(**settings))
    code, ran = _run(monkeypatch, config, lambda c, e: pytest.fail("fetched"))
    assert (code, ran) == (0, True)
    assert capsys.readouterr().err == ""  # nothing in the log about it


@pytest.mark.parametrize(
    "settings, reason",
    [
        ({"base_url": "${CUSTOM_URL}"}, "base_url"),
        ({"ca_bundle": "/no/such/ca.pem"}, "ca_bundle"),
        ({"headers": {"X-App": "${CUSTOM_URL}"}}, "providers.custom.headers.X-App"),
    ],
)
def test_unusable_settings_still_stop_the_run_without_a_request(
    monkeypatch, settings, reason
):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    monkeypatch.setenv("CUSTOM_URL", "not a url\x07")
    monkeypatch.setattr(main, "_validate_config", lambda config: ([], []))
    config = _config(providers=_gateway(**settings))
    message, ran = _run(monkeypatch, config, lambda c, e: pytest.fail("fetched"))
    assert not ran and message.startswith("✗  custom: ") and reason in message


def test_only_builtin_servers_are_checked_by_default():
    moved = {"ollama": {"base_url": "http://gpu-box.local:11434/v1"}}
    assert providers.resolve("ollama:m").check_models
    assert providers.resolve("ollama:m", moved).check_models
    off = {"ollama": {"check_models": False}}
    assert not providers.resolve("ollama:m", off).check_models
    assert not providers.resolve("custom:m", GATEWAY).check_models
    assert providers.resolve("custom:m", _gateway(check_models=True)).check_models


def test_preflight_names_every_unset_variable(monkeypatch):
    monkeypatch.delenv("CUSTOM_API_KEY", raising=False)
    monkeypatch.delenv("APP_ID", raising=False)
    config = _config(providers=_gateway(headers={"X-App-Id": "${APP_ID}"}))
    message, ran = _run(monkeypatch, config, lambda c, e: pytest.fail("fetched"))
    assert not ran
    assert (
        "CUSTOM_API_KEY is not set (providers.custom.api_key_env reads it)" in message
    )
    assert "APP_ID is not set (providers.custom.headers.X-App-Id reads it)" in message


def test_preflight_says_when_model_names_are_not_checked(monkeypatch, capsys):
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    code, ran = _run(
        monkeypatch, _config(providers=_gateway(check_models=True)), lambda c, e: None
    )
    assert (code, ran) == (0, True)
    assert "doesn't list its models" in capsys.readouterr().err


# ── validate ──────────────────────────────────────────────────────────────────


def test_validate_accepts_a_full_gateway_config(tmp_path):
    (tmp_path / "ca.pem").write_text("x")
    config = _config(
        providers={
            "custom": {
                "base_url": "${CUSTOM_URL_UNSET_IN_TESTS}",
                "api_key_env": "CUSTOM_API_KEY",
                "api_key_header": "X-API-Key",
                "api_key_prefix": "",
                "headers": {"X-App-Id": "${APP_ID}", "X-Team": "risk"},
                "ca_bundle": "ca.pem",
                "check_models": False,
                "concurrency": 8,
                "timeout": 300,
            }
        },
        inference={
            "temperature": 0,
            "max_tokens": 800,
            "top_p": 1,
            "seed": 42,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "analysis",
                    "schema": {
                        "type": "object",
                        "properties": {"intent": {"type": "string"}},
                    },
                },
            },
            "extra_body": {"top_k": 20},
        },
        _base_dir=str(tmp_path),
        concurrency=8,
    )
    errors, warnings = validate(config)
    assert errors == [] and warnings == []


@pytest.mark.parametrize(
    "settings, message",
    [
        (
            {"base_url": "https://gw.example/v1/chat/completions"},
            "base_url is the API root, without /chat/completions: https://gw.example/v1",
        ),
        ({"base_url": "https://gw/v1/models/"}, "without /models: https://gw/v1"),
        ({"api_key_header": "X API Key"}, "api_key_header must be an HTTP header name"),
        ({"api_key_prefix": 3}, "api_key_prefix must be one line of text"),
        ({"headers": ["X-A: 1"]}, "headers must be a mapping"),
        (
            {"headers": {"X-Version": 2}},
            'headers.X-Version must be text — quote it, e.g. "2"',
        ),
        ({"headers": {"bad name": "x"}}, "'bad name' is not an HTTP header name"),
        (
            {"headers": {"Content-Type": "text/plain"}},
            "evalblink sets Content-Type itself",
        ),
        (
            {"headers": {"authorization": "Bearer x"}},
            "api_key_env already sends the key",
        ),
        ({"headers": {"X-Team": "équipe"}}, "contains a non-ASCII character"),
        ({"ca_bundle": "missing.pem"}, "ca_bundle: no file at"),
        ({"ca_bundle": ""}, "ca_bundle must be the path of a PEM file"),
        ({"check_models": "no"}, "check_models must be true or false"),
    ],
)
def test_validate_rejects_gateway_mistakes(settings, message):
    errors, _ = validate(_config(providers=_gateway(**settings)))
    assert any(message in e for e in errors), errors


@pytest.mark.parametrize(
    "inference, message",
    [
        ({"top_p": 1.5}, "inference.top_p must be a number from 0 to 1"),
        ({"seed": 1.5}, "inference.seed must be a whole number"),
        (
            {"response_format": "json"},
            "inference.response_format must be text, json_object",
        ),
        ({"response_format": {"type": "xml"}}, "response_format.type must be one of"),
        (
            {"response_format": {"type": "json_schema"}},
            "json_schema must be a mapping with `name` and `schema`",
        ),
        (
            {
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "a", "schema": {"type": 3}},
                }
            },
            "json_schema.schema is not a valid JSON Schema",
        ),
        ({"extra_body": [1]}, "inference.extra_body must be a mapping"),
        (
            {"extra_body": {"max_tokens": 5}},
            "inference.extra_body.max_tokens: use inference.max_tokens",
        ),
        ({"extra_body": {"stream": True}}, "streamed replies are not supported"),
    ],
)
def test_validate_rejects_request_param_mistakes(inference, message):
    errors, _ = validate(_config(inference=inference))
    assert any(message in e for e in errors), errors


def test_validate_warns(monkeypatch):
    monkeypatch.setenv("CUSTOM_URL", "http://10.1.2.3:8000/v1")
    config = _config(
        providers={
            "custom": {
                "base_url": "${CUSTOM_URL}",
                "api_key_env": "CUSTOM_API_KEY",
                "headers": {"X-App-Id": "$APP_ID"},
            },
            "lab": {"base_url": "http://localhost:8000/v1", "api_key_prefix": "Token"},
        }
    )
    _, warnings = validate(config)
    assert any("providers.custom.base_url is plain http" in w for w in warnings)
    assert any("write ${APP_ID}" in w for w in warnings)
    assert any("providers.lab.api_key_prefix has no effect" in w for w in warnings)
    assert not any("providers.lab.base_url is plain http" in w for w in warnings)


def test_validate_checks_an_expanded_base_url(monkeypatch):
    config = _config(providers={"custom": {"base_url": "${CUSTOM_URL}"}})
    monkeypatch.setenv("CUSTOM_URL", "gw.example/v1")
    errors, _ = validate(config)
    assert any("base_url must be an http(s) URL" in e for e in errors)
    monkeypatch.delenv("CUSTOM_URL")
    assert validate(config)[0] == []


# ── review fixes ──────────────────────────────────────────────────────────────


def test_a_password_in_base_url_never_shows(client_factory, store, monkeypatch):
    monkeypatch.setenv("GW_PASS", "FAKE-PASS-42")
    config = {"gw": {"base_url": "http://svc:${GW_PASS}@gw.example:8080/v1"}}
    endpoint = providers.resolve("gw:m", config)
    assert endpoint.url() == "http://svc:FAKE-PASS-42@gw.example:8080/v1"
    assert endpoint.label() == "http://***@gw.example:8080/v1"
    denied = httpx.Response(400, json={"error": {"message": "bad model"}})
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            client_factory([denied]), "Hi", "gw:m", providers_config=config
        )
    assert "FAKE-PASS-42" not in str(exc.value)
    assert "gw (http://***@gw.example:8080/v1) error (HTTP 400)" in str(exc.value)
    # As written: everything up to the last "@" is masked, odd passwords too.
    assert providers.display_url("https://u:p/w@h/x") == "https://***@h/x"
    assert providers.display_url("user:pw@proxy:3128") == "***@proxy:3128"


def test_a_query_in_base_url_stays_at_the_end(client_factory, completion, store):
    config = {"az": {"base_url": "https://az.example/openai/v1?api-version=2024-10"}}
    client = client_factory(completion("ok"))
    openrouter_request(client, "Hi", "az:m", providers_config=config)
    assert client.calls[0]["url"] == (
        "https://az.example/openai/v1/chat/completions?api-version=2024-10"
    )
    endpoint = providers.resolve("az:m", config)
    assert (
        endpoint.join("models")
        == "https://az.example/openai/v1/models?api-version=2024-10"
    )


@pytest.mark.parametrize(
    "url", ["http://gw:8o80/v1", "http://127.0.0.1:99999/v1", "http://[::1/v1", "gw/v1"]
)
def test_an_invalid_base_url_is_an_error_everywhere(url, monkeypatch):
    errors, _ = validate(_config(providers={"gw": {"base_url": url}}, models=["gw:m"]))
    assert any("providers.gw.base_url must be an http(s) URL" in e for e in errors)
    monkeypatch.setenv("GW_URL", url)
    config = {"gw": {"base_url": "${GW_URL}"}}
    errors, _ = validate(_config(providers=config, models=["gw:m"]))
    assert any("once its ${VAR} are expanded" in e for e in errors), errors
    with pytest.raises(ProviderError, match="base_url is not a valid URL"):
        providers.resolve("gw:m", config).url()


def test_the_root_suggestion_hides_the_password_and_the_query():
    config = _config(
        providers={
            "gw": {"base_url": "https://u:p@gw/v1/chat/completions?api-version=1"}
        },
        models=["gw:m"],
    )
    errors, _ = validate(config)
    assert any("without /chat/completions: https://***@gw/v1?…" in e for e in errors)


def test_plain_http_with_a_password_in_the_url_warns():
    config = _config(
        providers={"gw": {"base_url": "http://u:p@10.0.0.9/v1"}}, models=["gw:m"]
    )
    _, warnings = validate(config)
    assert any("providers.gw.base_url is plain http" in w for w in warnings)


def test_a_line_break_in_a_secret_is_refused_without_echoing_it(monkeypatch):
    monkeypatch.setenv("CUSTOM_API_KEY", "FAKE-KEY\nline2")
    with pytest.raises(ProviderError) as exc:
        providers.resolve("custom:m", GATEWAY).request_headers()
    assert "CUSTOM_API_KEY contains a line break" in str(exc.value)
    assert "FAKE-KEY" not in str(exc.value)
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    monkeypatch.setenv("TOKEN", "FAKE-TOKEN\rx")
    endpoint = providers.resolve("custom:m", _gateway(headers={"X-T": "${TOKEN}"}))
    with pytest.raises(ProviderError, match="headers.X-T contains a line break") as exc:
        endpoint.request_headers()
    assert "FAKE-TOKEN" not in str(exc.value)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-FAKE\nx")
    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY contains a line break"):
        openrouter._auth_headers()


def test_validate_rejects_a_line_break_in_a_header_or_prefix():
    errors, _ = validate(_config(providers=_gateway(headers={"X-A": "conv\nx"})))
    assert any(
        "headers.X-A has a line break or control character inside it" in e
        for e in errors
    )
    errors, _ = validate(_config(providers=_gateway(api_key_prefix="Bear\ner")))
    assert any("api_key_prefix must be one line of text" in e for e in errors)


@pytest.mark.parametrize(
    "inference",
    [
        {"response_format": {"type": ["json_object"]}},
        {"response_format": {"type": {"a": 1}}},
        {
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "n", "schema": {"$schema": 5}},
            }
        },
        {
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "n", "schema": {"$schema": [1]}},
            }
        },
    ],
)
def test_odd_response_formats_are_errors_not_crashes(inference):
    errors, _ = validate(_config(inference=inference))
    assert any("response_format" in e for e in errors), errors


def test_non_json_request_values_fail_validate_and_the_call(client_factory, store):
    import datetime

    for extra in ({"cutoff": datetime.date(2024, 1, 1)}, {"x": float("nan")}):
        errors, _ = validate(_config(inference={"extra_body": extra}))
        assert any("must hold plain JSON values" in e for e in errors), errors
        with pytest.raises(RuntimeError, match="isn't JSON"):
            openrouter_request(client_factory({}), "Hi", "ollama:m", params=extra)


def test_a_hostname_mismatch_is_not_blamed_on_the_ca():
    cause = ssl.SSLCertVerificationError(
        1,
        "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: IP address mismatch",
    )
    cause.verify_code = 64
    exc = httpx.ConnectError(str(cause))
    exc.__cause__ = cause
    hint = openrouter.connect_hint(exc, _endpoint())
    assert "doesn't name the host in base_url" in hint and "ca_bundle" not in hint


def test_an_unreachable_proxy_is_named(monkeypatch):
    for name in (
        "NO_PROXY",
        "no_proxy",
        "ALL_PROXY",
        "all_proxy",
        "HTTP_PROXY",
        "http_proxy",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://user:FAKE@proxy.corp:3128")
    monkeypatch.setenv("https_proxy", "http://user:FAKE@proxy.corp:3128")
    refused = httpx.ConnectError("[Errno 61] Connection refused")
    hint = openrouter.connect_hint(refused, _endpoint())
    assert "through the proxy http://proxy.corp:3128" in hint and "FAKE" not in hint
    # httpx reads a proxy without a scheme as http://; its password never shows.
    monkeypatch.setenv("HTTPS_PROXY", "user:FAKE2@proxy.corp:3128")
    monkeypatch.setenv("https_proxy", "user:FAKE2@proxy.corp:3128")
    hint = openrouter.connect_hint(refused, _endpoint())
    assert "proxy http://proxy.corp:3128" in hint and "FAKE2" not in hint
    # NO_PROXY with host:port, as httpx matches it (a default port never matches).
    monkeypatch.setenv("NO_PROXY", "custom.corp.example:8443")
    monkeypatch.setenv("no_proxy", "custom.corp.example:8443")
    assert "proxy" not in openrouter.connect_hint(
        refused,
        providers.resolve(
            "custom:m", _gateway(base_url="https://custom.corp.example:8443/v1")
        ),
    )
    monkeypatch.setenv("NO_PROXY", "custom.corp.example")
    monkeypatch.setenv("no_proxy", "custom.corp.example")
    assert "nothing listens" in openrouter.connect_hint(refused, _endpoint())
    # A host named like a proxy is not a proxy problem.
    for name in ("HTTPS_PROXY", "https_proxy"):  # one variable on Windows
        monkeypatch.delenv(name, raising=False)
    dns = httpx.ConnectError("[Errno 8] nodename nor servname provided: proxy-gw.corp")
    assert "doesn't resolve" in openrouter.connect_hint(dns, _endpoint())


def test_preflight_names_unset_variables_of_every_provider(monkeypatch):
    for name in ("A_URL", "B_KEY"):
        monkeypatch.delenv(name, raising=False)
    config = _config(
        models=["a:m", "b:m"],
        providers={
            "a": {"base_url": "${A_URL}"},
            "b": {"base_url": "https://b/v1", "api_key_env": "B_KEY"},
        },
    )
    message, ran = _run(monkeypatch, config, lambda c, e: pytest.fail("fetched"))
    assert not ran
    assert "A_URL is not set" in message and "B_KEY is not set" in message
    assert "Export them" in message


def test_llamacpp_note_and_refused_credentials(monkeypatch, capsys):
    config = _config(models=["llamacpp:any"], providers=None)
    code, ran = _run(monkeypatch, config, lambda c, e: ["/m.gguf"])
    assert (code, ran) == (0, True)
    err = capsys.readouterr().err
    assert "serves the model it loaded" in err and "check_models" not in err

    def refuse(client, endpoint):
        raise openrouter.Rejected("it refused the credentials (HTTP 401).")

    message, ran = _run(monkeypatch, config, refuse)
    assert not ran and "HTTP 401" in message


def test_provider_concurrency_is_capped_by_the_run():
    config = _config(providers=_gateway(concurrency=8))
    _, warnings = validate(config)
    assert any(
        "concurrency (8) is above the run's concurrency (5)" in w for w in warnings
    )
    config = {
        "models": ["ollama:a", "vllm:b"],
        "providers": {"vllm": {"concurrency": 8}},
    }
    assert runner._local_limits(config, 5) == " (ollama: 1 at a time)"
    assert (
        runner._local_limits(config, 10) == " (ollama: 1 at a time, vllm: 8 at a time)"
    )


# ── second review ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "password", ["Sk9QzW/tail", "12345/Sk9QzW", "Sk9?QzW", "Sk9#QzW"]
)
def test_an_odd_password_never_shows(password, monkeypatch):
    monkeypatch.setenv("GW_PASS", password)
    config = {"gw": {"base_url": "https://svc:${GW_PASS}@gw.corp.example/v1"}}
    errors, _ = validate(_config(providers=config, models=["gw:m"]))
    assert any("percent-encode" in e for e in errors)
    assert not any("Sk9" in e for e in errors)
    endpoint = providers.resolve("gw:m", config)
    with pytest.raises(ProviderError) as exc:
        endpoint.url()
    assert "Sk9" not in str(exc.value) and "Sk9" not in endpoint.label()


def test_a_secret_in_the_query_never_shows(client_factory, store, monkeypatch):
    monkeypatch.setenv("SUB_KEY", "FAKE-SUB-KEY")
    config = {"gw": {"base_url": "https://gw.example/v1?subscription-key=${SUB_KEY}"}}
    endpoint = providers.resolve("gw:m", config)
    assert endpoint.label() == "https://gw.example/v1?…"
    denied = httpx.Response(400, json={"error": {"message": "bad model"}})
    client = client_factory([denied])
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(client, "Hi", "gw:m", providers_config=config)
    assert "FAKE-SUB-KEY" not in str(exc.value)
    assert client.calls[0]["url"].endswith(
        "/v1/chat/completions?subscription-key=FAKE-SUB-KEY"
    )


def test_a_query_keeps_its_trailing_slash(client_factory, completion, store):
    config = {"gw": {"base_url": "http://localhost:11434/v1/?x=/"}}
    client = client_factory(completion("ok"))
    openrouter_request(client, "Hi", "gw:m", providers_config=config)
    assert client.calls[0]["url"] == "http://localhost:11434/v1/chat/completions?x=/"


def test_a_bad_idna_host_is_an_error():
    errors, _ = validate(
        _config(providers={"gw": {"base_url": "https://xn--/v1"}}, models=["gw:m"])
    )
    assert any("providers.gw.base_url must be an http(s) URL" in e for e in errors)


def _cert_error(code, text):
    cause = ssl.SSLCertVerificationError(
        1, f"[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: {text}"
    )
    cause.verify_code = code
    exc = httpx.ConnectError(str(cause))
    exc.__cause__ = cause
    return exc


def test_each_certificate_failure_gets_its_own_hint(monkeypatch):
    _no_ca_env(monkeypatch)
    plain, with_ca = (
        _endpoint(),
        providers.resolve("custom:m", _gateway(ca_bundle="ca.pem")),
    )
    assert "expired" in openrouter.connect_hint(
        _cert_error(10, "certificate has expired"), with_ca
    )
    untrusted = _cert_error(20, "unable to get local issuer certificate")
    assert "Set providers.custom.ca_bundle" in openrouter.connect_hint(untrusted, plain)
    assert (
        "isn't signed by a CA in providers.custom.ca_bundle"
        in openrouter.connect_hint(untrusted, with_ca)
    )
    assert "was rejected" in openrouter.connect_hint(
        _cert_error(23, "certificate revoked"), plain
    )


def test_values_the_cache_key_cant_hold_fail_validate():
    for extra in ({"metadata": {1: "a", "team": "b"}}, {"x": "\udc80"}):
        errors, _ = validate(_config(inference={"extra_body": extra}))
        assert any("must hold plain JSON values" in e for e in errors), (extra, errors)
    import datetime

    errors, _ = validate(
        _config(inference={"extra_body": {"m": {datetime.date(2024, 1, 1): "run"}}})
    )
    assert len(errors) == 1 and "mapping key that isn't text" in errors[0]


def test_a_header_name_with_a_trailing_newline_is_refused():
    errors, _ = validate(_config(providers=_gateway(api_key_header="X-API-Key\n")))
    assert any("api_key_header must be an HTTP header name" in e for e in errors)
    errors, _ = validate(_config(providers=_gateway(headers={"X-A\n": "v"})))
    assert any("is not an HTTP header name" in e for e in errors)


def test_a_null_setting_keeps_the_builtin_default():
    config = _config(
        models=["ollama:llama3.2"],
        providers={"ollama": {"base_url": None, "timeout": 900}},
    )
    assert validate(config)[0] == []
    endpoint = providers.resolve("ollama:llama3.2", config["providers"])
    assert (endpoint.base_url, endpoint.timeout) == ("http://localhost:11434/v1", 900)


def test_api_key_env_is_a_variable_name_and_never_echoed():
    errors, _ = validate(_config(providers=_gateway(api_key_env="${CUSTOM_API_KEY}")))
    assert any(
        "api_key_env is the variable's name: write CUSTOM_API_KEY" in e for e in errors
    )
    errors, _ = validate(
        _config(providers=_gateway(api_key_env="sk-FAKE-pasted-key-1234"))
    )
    assert any("not the key itself" in e for e in errors)
    assert not any("FAKE-pasted" in e for e in errors)


def test_a_url_password_and_an_authorization_key_conflict():
    url = "https://svc:pw@gw.example/v1"
    errors, _ = validate(_config(providers=_gateway(base_url=url)))
    assert any("sent as Basic auth in Authorization" in e for e in errors)
    errors, _ = validate(
        _config(providers=_gateway(base_url=url, api_key_header="X-API-Key"))
    )
    assert not any("Basic auth" in e for e in errors)


# ── third review ──────────────────────────────────────────────────────────────


def test_an_unparsable_proxy_stops_without_quoting_it(monkeypatch, capsys):
    monkeypatch.setenv("HTTPS_PROXY", "http://u:PX/SEKRET3@127.0.0.1:1")
    with pytest.raises(openrouter.ClientSetupError) as exc:
        openrouter.make_client()
    assert "PX" not in str(exc.value) and exc.value.__cause__ is None
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    monkeypatch.setattr(main, "load_config", lambda p: _config())
    monkeypatch.setattr(main.sys, "argv", ["evalblink", "run", "bench.yaml"])
    with pytest.raises(SystemExit) as stop:
        main.main()
    assert "percent-encode" in str(stop.value.code) and "PX" not in str(stop.value.code)


@pytest.mark.parametrize("pem", [None, "not a certificate\n"])
def test_an_unusable_ssl_cert_file_stops_without_quoting_it(monkeypatch, tmp_path, pem):
    path = tmp_path / "CERTSEKRET.pem"
    if pem is not None:
        path.write_text(pem)
    _no_ca_env(monkeypatch)
    monkeypatch.setenv("SSL_CERT_FILE", str(path))
    with pytest.raises(openrouter.ClientSetupError) as exc:
        openrouter.make_client()
    assert str(exc.value) == (
        "SSL_CERT_FILE doesn't name a readable PEM CA file: fix it or unset it"
    )
    assert exc.value.__cause__ is None
    monkeypatch.setenv("CUSTOM_API_KEY", "k")
    monkeypatch.setattr(main, "load_config", lambda p: _config())
    monkeypatch.setattr(main.sys, "argv", ["evalblink", "run", "bench.yaml"])
    with pytest.raises(SystemExit) as stop:
        main.main()
    assert "SSL_CERT_FILE doesn't name" in str(stop.value.code)
    assert "CERTSEKRET" not in str(stop.value.code)


def test_a_token_in_the_path_shows_as_its_variable(monkeypatch):
    monkeypatch.setenv("TOK", "PATHSEKRET")
    endpoint = providers.resolve(
        "gw:m", {"gw": {"base_url": "https://gw.example/${TOK}/v1"}}
    )
    assert endpoint.label() == "https://gw.example/${TOK}/v1"
    monkeypatch.setenv("GW_URL", "https://gw.example/v1")
    whole = providers.resolve("gw:m", {"gw": {"base_url": "${GW_URL}"}})
    assert whole.label() == "https://gw.example/v1"


def test_validate_masks_a_literal_query():
    for url in (
        "http://127.0.0.1:18901/v1/chat/completions?subscription-key=LITSEKRET",
        "http://127.0.0.1:99999/v1?subscription-key=LITSEKRET",
    ):
        errors, _ = validate(
            _config(providers={"gw": {"base_url": url}}, models=["gw:m"])
        )
        assert errors and not any("LITSEKRET" in e for e in errors), errors


def test_proxy_routing_follows_httpx(monkeypatch):
    for name in (
        "NO_PROXY",
        "no_proxy",
        "ALL_PROXY",
        "all_proxy",
        "HTTP_PROXY",
        "http_proxy",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:3999")
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:3999")
    refused = httpx.ConnectError("[Errno 61] Connection refused")
    for no_proxy in ("https://custom.corp.example", "custom.corp.example"):
        monkeypatch.setenv("NO_PROXY", no_proxy)
        monkeypatch.setenv("no_proxy", no_proxy)
        assert "proxy" not in openrouter.connect_hint(refused, _endpoint()), no_proxy
    monkeypatch.setenv(
        "NO_PROXY", "custom.corp.example:443"
    )  # a default port never matches
    monkeypatch.setenv("no_proxy", "custom.corp.example:443")
    assert "through the proxy http://127.0.0.1:3999" in openrouter.connect_hint(
        refused, _endpoint()
    )
    refusing = httpx.ProxyError("403 Forbidden")
    assert "proxy http://127.0.0.1:3999 refused" in openrouter.connect_hint(
        refusing, _endpoint()
    )


@pytest.mark.parametrize(
    "text, words",
    [
        ("certificate has expired", "expired"),
        ("certificate name does not match input", "doesn't name the host"),
        ("certificate is not trusted", "operating system doesn't trust"),
    ],
)
def test_system_trust_store_failures_are_read_from_their_text(text, words):
    cause = ssl.SSLCertVerificationError(1, text)
    cause.verify_code = -67818  # an OSStatus, as truststore reports on macOS
    exc = httpx.ConnectError(text)
    exc.__cause__ = cause
    system = providers.resolve("custom:m", _gateway(ca_bundle="system"))
    assert words in openrouter.connect_hint(exc, system)


@pytest.mark.parametrize("cost", ["0.0123", {"total": 1}, -1, float("nan")])
def test_an_odd_gateway_cost_counts_zero(cost, client_factory, store):
    body = {
        "choices": [{"message": {"content": "ok"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 1, "cost": cost},
    }
    result = openrouter_request(
        client_factory(body), "Hi", "custom:m", providers_config=GATEWAY
    )
    assert (result["response"], result["cost"]) == ("ok", 0)
