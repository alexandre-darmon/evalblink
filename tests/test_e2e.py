"""End to end, offline: the real command, in its own process, over real HTTP,
against a fake server on 127.0.0.1. The other tests fake the HTTP client; these
cover what only shows when everything runs together. CI also runs them against
the installed wheel (``EVALBLINK_E2E_PYTHON``)."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import threading

import pytest
import yaml
from e2e import (
    VENDORS,
    FakeServer,
    command,
    environment,
    evalblink,
    everything_written,
    records,
    reply,
)

KEYS = {
    "OPENROUTER_API_KEY": "e2e-openrouter-secret",
    "OPENAI_API_KEY": "e2e-openai-secret",
    "ANTHROPIC_API_KEY": "e2e-anthropic-secret",
    "GW_KEY": "e2e-gateway-secret",
}
CATALOG = {
    "data": [
        {
            "id": i,
            "pricing": {"prompt": "0.000001", "completion": "0.000004"},
            "top_provider": {"max_completion_tokens": 1000},
        }
        for i in (
            "v/good",
            "v/judge",
            "v/advisor",
            "openai/gpt-x",
            "anthropic/claude-opus-5.5",
        )
    ]
}


def _answer(request):
    """The models: the prompt says what to reply (``SAY <text>``); ``wrong``
    never does; the judge gives a 5 to ``good answer``, else a 1."""
    if request["path"].endswith("/models"):
        return CATALOG if request["provider"] == "openrouter" else (500, {})
    body = request["body"]
    model, text = body["model"], body["messages"][-1]["content"]
    if model.endswith("judge"):
        score = 5 if "good answer" in text else 1
        return reply(json.dumps({"reasoning": "because", "score": score}))
    if model.endswith("advisor"):
        return reply(_advice(body))
    if model.endswith("wrong"):
        return reply("nope")
    said = re.search(r"SAY (.*)", text)
    return reply(said.group(1) if said else "hello")


def _advice(body):
    if "JSON" not in body["messages"][0]["content"]:
        return "## Failure patterns\n\nThe label is missing."
    variant = {
        "strategy": "fix",
        "rationale": "Say what to reply.",
        "template": "Reply exactly.\nSAY {{ say }}",
        "system": None,
    }
    return json.dumps({"patterns": [], "variants": [variant]})


@pytest.fixture
def server():
    fake = FakeServer(_answer)
    yield fake
    fake.close()


@pytest.fixture
def run(server, tmp_path):
    """``run("run", "b.yaml")`` → the command's :class:`e2e.Result`."""

    def call(*argv, **env):
        return evalblink(tmp_path, *argv, server=server, **{**KEYS, **env})

    return call


def _write(folder, name="b.yaml", **config):
    config = {
        "name": "E2E",
        "models": ["v/good"],
        "prompts": [{"id": "v1", "template": "SAY {{ say }}"}],
        "test_cases": [_case("a", "billing"), _case("b", "bug")],
        "keep_awake": False,
        **config,
    }
    (folder / name).write_text(yaml.safe_dump(config), encoding="utf-8")
    return config


def _case(case_id, say, evaluation="exact_match", **fields):
    if not fields:
        fields = {"expected_output": say}
    return {
        "id": case_id,
        "variables": {"say": say},
        "evaluation": evaluation,
        **fields,
    }


def _modes(tmp_path):
    """Each mode once passing (``+``) and once failing (``-``)."""
    (tmp_path / "scorers.py").write_text(
        "def short(response, case):\n    return len(response) < 10\n", encoding="utf-8"
    )
    schema = {"type": "object", "required": ["a"]}
    usage = [{"use_case": "x", "percent": 100, "order": 1}]
    checks = {
        "exact_match": ("Billing", "billing.", {"expected_output": "billing"}),
        "contains": ("it is billing", "it is a bug", {"expected_output": "billing"}),
        "not_contains": ("fine", "sorry", {"expected_output": "sorry"}),
        "regex": ("ID-42", "ID-x", {"expected_output": r"^ID-\d+$"}),
        "json_match": ('{"a": 1}', '{"a": 2}', {"expected_output": {"a": 1}}),
        "json_schema": ('{"a": 3}', '{"b": 1}', {"expected_output": schema}),
        "python": ("short", "much too long", {"scorer": "scorers.py:short"}),
        "weighted_match": (json.dumps(usage), "no", {"expected_output": usage}),
        "llm_judge": ("good answer", "bad", {"criteria": "Is it helpful?"}),
    }
    cases = []
    for mode, (good, bad, fields) in checks.items():
        cases += [
            _case(f"{mode}+", good, mode, **fields),
            _case(f"{mode}-", bad, mode, **fields),
        ]
    dimensions = [
        {"name": "use_case", "weight": 0.5},
        {"name": "percent", "weight": 0.3},
        {"name": "order", "weight": 0.2},
    ]
    evaluation = {
        "judge_model": "v/judge",
        "quality_threshold": 0.8,
        "variables": dimensions,
    }
    return {"test_cases": cases, "evaluation": evaluation}


def test_every_mode_scores_and_a_rerun_comes_from_the_cache(run, server, tmp_path):
    _write(tmp_path, **_modes(tmp_path), quality_threshold=50)
    assert run("validate", "b.yaml").code == 0
    first = run("run", "b.yaml")
    assert first.code == 0, first
    [record] = records(tmp_path)
    [combo] = record["results"]
    wrong = [
        tc["id"]
        for tc in combo["test_cases"]
        if tc["match_result"] is not tc["id"].endswith("+")
    ]
    assert wrong == [] and combo["score"] == 50.0
    assert len(server.calls()) == 18 + 2  # and the judge's
    assert list((tmp_path / "results").glob("*.md"))

    assert "From cache" not in first.out and "(cached)" not in first.err

    again = run("run", "b.yaml")
    assert again.code == 0 and len(server.calls()) == 20  # nothing new
    assert "From cache: 20 of 20 replies" in again.out, again
    assert "This run spent $0.000000." in again.out
    assert again.err.count("(cached)") == 18  # one progress line per case
    use = records(tmp_path)[-1]["insights"]["cache"]
    assert (use["replies"], use["cached"], use["spent"]) == (20, 20, 0)
    last = sorted((tmp_path / "results").glob("*.md"), key=lambda p: p.stat().st_mtime)
    assert "**From cache:** 20 of 20" in last[-1].read_text(encoding="utf-8")
    compared = run("compare", "--fail-on-regression", "0")
    assert compared.code == 0, compared
    assert run("history").out.count("E2E") >= 2


def test_the_gate_sets_the_exit_code(run, tmp_path):
    _write(tmp_path, models=["v/good", "v/wrong"], quality_threshold=80)
    assert run("run", "b.yaml").code == 0  # the best combo decides
    failed = run("run", "b.yaml", "-m", "v/wrong")
    assert failed.code == 1 and "FAIL" in failed.out


def test_dry_run_estimates_without_a_key_or_a_call(run, server, tmp_path):
    _write(tmp_path, inference={"max_tokens": 1000}, max_cost_usd=0.001)
    done = run("run", "b.yaml", "--dry-run", OPENROUTER_API_KEY="")
    # 2 cases × 1000 tokens × $4 per million, above the budget.
    assert done.code == 1 and "$0.008" in done.out, done
    assert server.calls() == [] and records(tmp_path) == []


def test_limit(run, server, tmp_path):
    _write(tmp_path)
    assert run("run", "b.yaml", "--limit", "1").code == 0
    assert len(server.calls()) == 1
    above = run("run", "b.yaml", "--limit", "9")
    assert above.code == 0 and "--limit 9 is above the 2 test cases" in above.err
    assert [r["filters"] for r in records(tmp_path)] == [{"limit": 1}, None]


def _gateway(server, **settings):
    entry = {"base_url": f"{server.url}/gw", "api_key_env": "GW_KEY", **settings}
    return {"gw": entry}


def test_a_gateway_run_is_quiet_priced_and_stays_on_the_gateway(run, server, tmp_path):
    pricing = {"*": {"input": 1.0, "output": 10.0}}
    _write(tmp_path, models=["gw:m"], providers=_gateway(server, pricing=pricing))
    done = run("run", "b.yaml", OPENROUTER_API_KEY="")
    assert done.code == 0, done
    assert {r["provider"] for r in server.requests} == {"gw"}
    assert not [r for r in server.requests if r["method"] == "GET"]  # no /models
    assert "⚠" not in done.err and "✗" not in done.err
    [record] = records(tmp_path)
    # 2 calls × (100 tokens × $1 + 10 × $10) per million.
    assert record["results"][0]["total_cost"] == pytest.approx(0.0004)


def test_a_gateway_model_that_refuses_parameters_still_runs(run, server, tmp_path):
    def picky(request):
        body = request["body"]
        if "max_tokens" in body:
            return 400, {"error": {"message": "Use 'max_completion_tokens' instead."}}
        if "temperature" in body:
            return 422, {"detail": "temperature is not supported"}
        return _answer(request)

    server.answer = picky
    _write(tmp_path, models=["gw:m"], providers=_gateway(server), concurrency=1)
    done = run("run", "b.yaml")
    assert done.code == 0 and "2/2" in done.out, done
    assert done.err.count("doesn't accept temperature 0") == 1
    assert len(server.calls()) == 4  # two refusals, then one request per case


def test_errors_say_what_the_server_said_and_never_the_key(run, server, tmp_path):
    seen = []

    def failing(request):
        seen.append(request)
        if len(seen) == 1:
            return 503, {"error": "busy", "message": "no GPU free"}
        key = request["headers"]["authorization"]
        return 400, {"error": "Bad Request", "message": f"{key} may not use m"}

    server.answer = failing
    _write(tmp_path, models=["gw:m"], providers=_gateway(server), concurrency=1)
    done = run("run", "b.yaml", "-v")
    assert done.code == 1, done
    assert "retrying in 1s: busy. no GPU free" in done.err
    assert re.search(r"Bad Request\. .*\*\*\* may not use m", done.err)
    shown = done.out + done.err + everything_written(tmp_path)
    assert (
        "may not use m" in records(tmp_path)[0]["results"][0]["test_cases"][0]["error"]
    )
    assert [k for k in KEYS.values() if k in shown] == []


def test_vendors_get_their_own_key_fields_and_prices(run, server, tmp_path):
    models = [
        "openai:gpt-x",
        "anthropic:claude-opus-5-5",
    ]
    _write(tmp_path, models=models, inference={"max_tokens": 50, "seed": 3})
    done = run("run", "b.yaml", OPENROUTER_API_KEY="")
    assert done.code == 0, done
    for vendor in VENDORS:
        calls = server.calls(vendor)
        sent = {c["headers"]["authorization"] for c in calls}
        assert sent == {f"Bearer e2e-{vendor}-secret"}
        body = calls[0]["body"]
        limit = "max_completion_tokens" if vendor == "openai" else "max_tokens"
        assert (body[limit], body["seed"]) == (50, 3)
    assert server.calls("openrouter") == []
    [record] = records(tmp_path)
    for combo in record["results"]:  # 2 × (100 × $1 + 10 × $4) per million
        assert combo["total_cost"] == pytest.approx(0.00028), combo["model"]


def test_a_vendors_key_never_goes_to_your_own_server(run, server, tmp_path):
    own = {"openai": {"base_url": f"{server.url}/gw"}}
    _write(tmp_path, models=["openai:m"], providers=own)
    assert run("run", "b.yaml").code == 0
    assert all("authorization" not in r["headers"] for r in server.requests)


def test_a_missing_key_stops_before_any_call(run, server, tmp_path):
    _write(tmp_path, models=["anthropic:claude-x"])
    done = run("run", "b.yaml", ANTHROPIC_API_KEY="")
    assert done.code == 1 and "ANTHROPIC_API_KEY is not set" in done.err, done
    assert server.calls() == []


def test_advice_then_variants_that_run(run, tmp_path):
    _write(
        tmp_path,
        prompts=[{"id": "v1", "template": "About {{ say }}:"}],
        advanced_reco={"model": "v/advisor"},
    )
    assert run("run", "b.yaml").code == 0
    advice = run("advanced-reco", "b.yaml")
    assert advice.code == 0 and list(tmp_path.glob("results/*.reco-*.md")), advice
    varied = run("advanced-reco", "b.yaml", "--variants", "1")
    assert varied.code == 0, varied
    assert run("validate", "b.variants.yaml").code == 0
    done = run("run", "b.variants.yaml")
    assert done.code == 0, done
    scores = {c["prompt_id"]: c["score"] for c in records(tmp_path)[-1]["results"]}
    assert scores == {"v1": 0.0, "v1-fix": 100.0}


def test_an_unusable_variants_reply_is_not_replayed_by_the_advised_retry(
    run, server, tmp_path
):
    _write(
        tmp_path,
        name="my bench.yaml",
        prompts=[{"id": "v1", "template": "About {{ say }}:"}],
        advanced_reco={"model": "v/advisor", "auto": True, "variants": 1},
    )
    good, asked = server.answer, []

    def prose(request):
        if (request["body"] or {}).get("model") == "v/advisor":
            asked.append(request)
            return reply("Here are some ideas.")
        return good(request)

    server.answer = prose
    done = run("run", "my bench.yaml")
    retry = 'evalblink advanced-reco "my bench.yaml" --variants 1 --no-cache'
    assert done.code == 0 and f"retry with `{retry}`" in done.err, done
    cached = run("advanced-reco", "my bench.yaml", "--variants", "1")
    assert cached.code == 1 and "add --no-cache" in cached.err and len(asked) == 1
    run("advanced-reco", "my bench.yaml", "--variants", "1", "--no-cache")
    assert len(asked) == 2

    # A variants file is there already: the retry must not stop on it.
    (tmp_path / "my bench.variants.yaml").write_text("name: kept\n")
    done = run("run", "my bench.yaml", "--no-cache")
    out = '--variants 1 --out "my bench.variants-2.yaml"`'
    assert f'retry with `evalblink advanced-reco "my bench.yaml" {out}' in done.err
    server.answer = good
    argv = ("--variants", "1", "--out", "my bench.variants-2.yaml", "--no-cache")
    assert run("advanced-reco", "my bench.yaml", *argv).code == 0
    assert (tmp_path / "my bench.variants.yaml").read_text() == "name: kept\n"


def test_an_unknown_cost_is_never_free(run, server, tmp_path):
    """The catalog has no price for one of two models that pass equally."""
    _write(tmp_path, models=["openai:gpt-new", "openai:gpt-x"])
    done = run("run", "b.yaml")
    assert done.code == 0 and "its cost is unknown" in done.err, done
    assert re.search(r"Best quality : openai:gpt-x", done.out), done
    assert re.search(r"Best value   : openai:gpt-x .*known cost", done.out), done
    assert re.search(r"openai:gpt-new .* unknown ", done.out), done
    [report] = (tmp_path / "results").glob("*.md")
    assert "| unknown |" in report.read_text(encoding="utf-8")
    assert " + ?" in run("history").out
    alone = run("run", "b.yaml", "-m", "openai:gpt-new")
    assert alone.code == 0 and "no scored combo has a known cost" in alone.out


def test_an_unpriced_judge_leaves_the_known_part(run, tmp_path):
    case = _case("a", "good answer", "llm_judge", criteria="Helpful?")
    judge = {"judge_model": "openai:the-judge"}
    _write(tmp_path, models=["openai:gpt-x"], test_cases=[case], evaluation=judge)
    done = run("run", "b.yaml")
    assert done.code == 0 and "$0.000140 + ?" in done.out, done
    # Both costs unknown: the smaller known part is no advantage.
    _write(
        tmp_path,
        models=["openai:gpt-x", "openai:gpt-new"],
        test_cases=[case],
        evaluation=judge,
    )
    assert "Best quality : openai:gpt-x" in run("run", "b.yaml").out


def test_dry_run_caps_a_vendor_model_at_its_output_limit(run, tmp_path):
    _write(
        tmp_path,
        models=["openai:gpt-x"],
        inference={"max_tokens": 100000},
        max_cost_usd=0.01,
    )
    done = run("run", "b.yaml", "--dry-run")
    # 2 cases × 1000 tokens × $4 per million: within the budget.
    assert done.code == 0 and "output limit (1000 tokens)" in done.out, done


def test_the_judges_refused_temperature_leaves_the_candidates(run, server, tmp_path):
    def picky(request):
        if request["body"].get("temperature") == 0:
            return 400, {"error": {"message": "temperature 0 is not supported"}}
        if "criteria" in request["body"]["messages"][-1]["content"].lower():
            return reply('{"reasoning": "ok", "score": 5}')
        return _answer(request)

    server.answer = picky
    cases = [_case(i, f"reply {i}", "llm_judge", criteria="ok?") for i in "abc"]
    _write(
        tmp_path,
        models=["gw:m"],
        providers=_gateway(server),
        inference={"temperature": 0.7},
        evaluation={"judge_model": "gw:m"},
        test_cases=cases,
        concurrency=1,
    )
    done = run("run", "b.yaml")
    assert done.code == 0, done
    sent = [c["body"].get("temperature") for c in server.calls()]
    assert sent.count(0.7) == 3 and sent.count(0) == 1 and len(sent) == 7


def test_history_orders_runs_of_the_same_second(run, tmp_path):
    _write(tmp_path, test_cases=[_case("a", "billing")])
    assert run("run", "b.yaml").code == 0
    [path] = (tmp_path / "results").glob("*.json")
    record = json.loads(path.read_text(encoding="utf-8"))
    base = record["run_id"]
    for n in range(2, 12):
        record["run_id"] = f"{base}-{n}"
        copy = path.with_name(f"{base}-{n}.json")
        copy.write_text(json.dumps(record), encoding="utf-8")
    shown = re.findall(rf"{base}(-\d+)?", run("history").out)
    assert shown == [f"-{n}" for n in range(11, 1, -1)] + [""]


def test_a_baseline_with_an_idle_limit_still_pairs(run, tmp_path):
    """0.2.3 recorded `--limit 99` as a filter even when it cut nothing."""
    _write(tmp_path)
    assert run("run", "b.yaml").code == 0
    [path] = (tmp_path / "results").glob("*.json")
    baseline = json.loads(path.read_text(encoding="utf-8"))
    path.unlink()

    def compare(limit):
        baseline["filters"] = {"limit": limit}
        (tmp_path / "base.json").write_text(json.dumps(baseline), encoding="utf-8")
        return run("compare", "base.json", "--fail-on-regression", "0")

    baseline["run_id"] = "older"
    assert run("run", "b.yaml").code == 0
    assert compare(99).code == 0
    assert compare(2).code == 1  # may have been cut to 2: not the same filters


def test_init_with_a_vendor_model_asks_for_its_key(run, tmp_path):
    done = run(
        "init", "new.yaml", "--yes", "--models", "openai:gpt-x", OPENAI_API_KEY=""
    )
    text = (tmp_path / "new.yaml").read_text(encoding="utf-8")
    assert done.code == 0 and "OPENAI_API_KEY=<" in done.out, done
    assert "OPENROUTER_API_KEY" not in done.out + text
    assert "openai:gpt-x is not in" not in done.out
    assert "Needs OPENAI_API_KEY in .env" in text
    mixed = run("init", "two.yaml", "--yes", "--models", "openai:gpt-x,v/good")
    assert "OPENROUTER_API_KEY and OPENAI_API_KEY are set" in mixed.out, mixed


def test_init_writes_a_benchmark_that_runs(run, tmp_path):
    assert run("init", "--yes", "new.yaml").code == 0
    assert run("validate", "new.yaml").code == 0
    run("run", "new.yaml")
    assert records(tmp_path)[0]["results"][0]["score"] is not None


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals")
def test_ctrl_c_stops_at_once(server, tmp_path):
    # Events, not time.sleep: conftest makes that one return at once.
    called, done = threading.Event(), threading.Event()

    def slow(request):
        called.set()
        done.wait(60)
        return _answer(request)

    server.answer = slow
    _write(tmp_path)
    process = subprocess.Popen(
        command(["run", "b.yaml"], server),
        cwd=tmp_path,
        env=environment(server, **KEYS),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        assert called.wait(30)
        process.send_signal(signal.SIGINT)
        assert process.wait(timeout=10) == 130
    finally:
        done.set()
        process.kill()
        process.wait()
