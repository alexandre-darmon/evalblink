"""`advanced-reco` and `advanced_reco.auto`: a model's recommendations from a
run's failed cases.

Offline: ``httpx.Client.post`` is faked (the run's calls, then the advisor's),
and the OpenRouter catalog is a stub.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import yaml

from evalblink import estimate, main, reco, reporter
from evalblink.validator import validate

ADVICE = "## Prompt `v1`\n### Failure patterns\n- answers no — c2"
ADVISOR = {"model": "m/advisor"}


def _reply(content, prompt_tokens=1, completion_tokens=1, cost=0.0, finish=None):
    choice = {"message": {"content": content}}
    if finish:
        choice["finish_reason"] = finish
    return httpx.Response(
        200,
        json={
            "choices": [choice],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost": cost,
            },
        },
    )


CATALOG = {
    "m/a": {"prompt": 0, "completion": 0},
    "m/advisor": {"prompt": 1e-6, "completion": 2e-6, "max_output": 4000},
}


@pytest.fixture
def http(monkeypatch, tmp_path):
    """Run from ``tmp_path`` with a key, no cache, a stub catalog and a fake
    ``post``: ``http(*responses)`` queues them (the last repeats) and returns
    the recorded calls."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(main.cache, "get", lambda key: None)
    monkeypatch.setattr(main.cache, "set", lambda key, value: None)
    monkeypatch.setattr(
        main.openrouter, "fetch_models", lambda client, use_cache=True: CATALOG
    )

    def install(*responses):
        calls = []

        def post(self, **kwargs):
            calls.append(kwargs)
            item = responses[min(len(calls), len(responses)) - 1]
            if isinstance(item, BaseException):
                raise item
            return item

        monkeypatch.setattr(httpx.Client, "post", post)
        return calls

    return install


def _cfg(**overrides) -> dict:
    cfg = {
        "name": "Reco",
        "models": ["m/a"],
        "concurrency": 1,  # the queued replies go to the cases in order
        "variables": {"lang": "en"},
        "prompts": [
            {"id": "v1", "system": "Answer yes or no.", "template": "Q: {{ q }}"}
        ],
        "test_cases": [
            {
                "id": f"c{i}",
                "evaluation": "exact_match",
                "expected_output": "yes",
                "variables": {"q": f"question {i}"},
            }
            for i in (1, 2, 3)
        ],
        "advanced_reco": dict(ADVISOR),
    }
    cfg.update(overrides)
    return cfg


def _config(tmp_path, **overrides) -> Path:
    path = tmp_path / "bench.yaml"
    path.write_text(yaml.dump(_cfg(**overrides)))
    return path


def _cli(argv) -> int:
    with pytest.raises(SystemExit) as exc:
        main.main(argv)
    return exc.value.code


def _run(http, tmp_path, *replies, **overrides) -> Path:
    """Run the benchmark on ``replies`` and return its record."""
    http(*replies)
    assert _cli(["run", str(_config(tmp_path, **overrides))]) in (0, 1)
    [record] = (tmp_path / "results").glob("*.json")
    return record


def _sent(call) -> tuple[str, str]:
    """The advisor call's (system, user) messages."""
    messages = call["json"]["messages"]
    return messages[0]["content"], messages[-1]["content"]


def _exit_message(argv) -> str:
    with pytest.raises(SystemExit) as exc:
        main.main(argv)
    assert isinstance(exc.value.code, str), exc.value.code
    assert "\n" not in exc.value.code.strip()
    return exc.value.code


# ── the record stores what ran ───────────────────────────────────────────────


def test_record_stores_prompts_variables_and_case_inputs(http, tmp_path):
    path = _run(http, tmp_path, _reply("yes"), _reply("no"), _reply("yes"))
    record = json.loads(path.read_text())
    assert record["schema_version"] == 3
    assert record["prompts"] == [
        {"id": "v1", "template": "Q: {{ q }}", "system": "Answer yes or no."}
    ]
    assert record["variables"] == {"lang": "en"}
    assert record["test_cases"][1] == {"id": "c2", "variables": {"q": "question 2"}}


def test_run_inputs_keep_judge_and_scorer_fields():
    config = {
        "prompts": [{"id": "p", "template": "t"}],
        "test_cases": [
            {"id": "j", "evaluation": "llm_judge", "criteria": "polite", "tags": ["x"]},
            {"id": "s", "evaluation": "python", "scorer": "s.py:f", "reference": "r"},
        ],
    }
    inputs = reporter.run_inputs(config)
    assert inputs["variables"] == {}
    assert inputs["test_cases"] == [
        {"id": "j", "criteria": "polite"},
        {"id": "s", "reference": "r", "scorer": "s.py:f"},
    ]


# ── the advanced_reco block ──────────────────────────────────────────────────


@pytest.mark.parametrize(
    "block, error",
    [
        ({"auto": True}, "advanced_reco.model is required with auto: true"),
        ({"model": 3}, "advanced_reco.model must be a model ID string"),
        ({"model": "olama:x"}, "advanced_reco.model: 'olama:x' names an unknown"),
        ({"model": "m/x", "auto": "yes"}, "advanced_reco.auto must be true or false"),
        ({"model": "m/x", "instructions": ["a"]}, "instructions must be a text"),
        ({"model": "m/x", "max_failures": 0}, "max_failures must be a positive"),
        ({"model": "m/x", "max_tokens": 10.5}, "max_tokens must be a positive"),
        ({"model": "m/x", "prompts": ["v9"]}, "'v9' is not one of the config's"),
        ({"model": "m/x", "prompts": "v1"}, "must be a list of prompt ids"),
        ({"model": "m/x", "atuo": True}, "unknown key 'atuo' — did you mean 'auto'?"),
        ("m/x", "'advanced_reco' must be a mapping"),
    ],
)
def test_block_errors(block, error):
    errors, _ = validate(_cfg(advanced_reco=block))
    assert any(error in e for e in errors), errors


def test_valid_block_and_settings_defaults():
    block = {"model": "ollama:qwen3:8b", "instructions": "Be brief.", "prompts": ["v1"]}
    config = _cfg(advanced_reco=block)
    assert validate(config) == ([], [])
    assert reco.settings(config) == {
        "model": "ollama:qwen3:8b",
        "auto": False,
        "instructions": "Be brief.",
        "max_failures": reco.DEFAULT_MAX_FAILURES,
        "max_tokens": reco.DEFAULT_MAX_TOKENS,
        "prompts": ["v1"],
    }
    assert reco.settings(config, "m/other")["model"] == "m/other"
    assert reco.advisor(config) is None  # auto is off
    assert reco.advisor(_cfg(advanced_reco={**block, "auto": True})) == block["model"]


# ── end to end ───────────────────────────────────────────────────────────────


def test_sends_failures_prints_and_saves_recommendations(http, tmp_path, capsys):
    # c1 passes, c2 fails, c3 is an API error; then the advisor answers.
    path = _run(
        http,
        tmp_path,
        _reply("yes"),
        _reply("no"),
        httpx.Response(400, text="bad"),
        advanced_reco={**ADVISOR, "instructions": "Users are French."},
    )
    capsys.readouterr()
    calls = http(_reply(ADVICE, prompt_tokens=1200, completion_tokens=300, cost=0.002))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    out, err = capsys.readouterr()

    [call] = calls
    assert call["json"]["model"] == "m/advisor"
    assert call["json"]["temperature"] == 0
    assert call["json"]["max_tokens"] == 4000  # capped at the catalog's max_output
    assert call["timeout"] == reco.TIMEOUT == 600  # not OpenRouter's 120 s
    system, user = _sent(call)
    assert "prompt engineer" in system
    assert "overfits" in system and "Never copy a test case's input" in system
    assert "<context>Users are French.</context>" in user
    assert "<template>Q: {{ q }}</template>" in user
    assert "<system>Answer yes or no.</system>" in user
    assert '{"lang": "en"}' in user  # the global variables
    assert '<case id="c2" model="m/a" evaluation="exact_match">' in user
    assert '<variables>{"q": "question 2"}</variables>' in user
    assert "<expected>yes</expected>" in user and "<response>no</response>" in user
    assert 'id="c1"' not in user and 'id="c3"' not in user  # passed / API error
    assert "1 case run(s) hit a pipeline error" in user
    assert "- m/a: 1/2 scored cases passed (50.0%), 1 pipeline error" in user
    assert "exact_match: the whole reply" in user

    assert f"Using results/{path.name}" in err
    assert (
        "Asking m/advisor about 1 failed case of 1 prompt (1 pipeline error left out)"
        in err
    )
    assert "lowered from 8192" in err
    assert out.startswith(ADVICE)
    assert "Advisor call: 1,200 prompt + 300 completion tokens, $0.002000" in out
    [md] = (tmp_path / "results").glob("*.reco-m-advisor.md")
    assert md.name == f"{path.stem}.reco-m-advisor.md"
    assert f"Recommendations saved to results/{md.name}" in out
    text = md.read_text()
    assert "# Prompt recommendations — Reco" in text
    assert "- **Advisor model:** m/advisor" in text
    assert "- **Failed cases sent:** 1" in text
    assert "- **Pipeline errors left out:** 1" in text
    assert "| m/a | v1 | 50.0% | 1/2 | 1 |" in text
    assert text.rstrip().endswith(ADVICE)


def test_latest_run_of_the_benchmark_and_run_option(http, tmp_path, capsys):
    first = _run(http, tmp_path, _reply("no"))
    # A newer run of another benchmark is not this config's.
    other = json.loads(first.read_text())
    other.update(benchmark="Other", run_id="2999-01-01_000000_other")
    other["timestamp"] = "2999-01-01_000000"
    (tmp_path / "results" / "2999-01-01_000000_other.json").write_text(
        json.dumps(other)
    )
    http(_reply(ADVICE))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert f"Using results/{first.name}" in capsys.readouterr().err

    assert _cli(["advanced-reco", "bench.yaml", "--run", "2999"]) == 0
    assert "is a run of 'Other', not of 'Reco'" in capsys.readouterr().err
    assert list((tmp_path / "results").glob("2999-*.reco-m-advisor.md"))


def test_model_option_replaces_the_blocks(http, tmp_path):
    path = _run(http, tmp_path, _reply("no"), advanced_reco=None)
    calls = http(_reply(ADVICE))
    argv = ["advanced-reco", "bench.yaml", "-r", path.stem[:15], "-m", "m/a"]
    assert _cli(argv) == 0
    assert calls[0]["json"]["model"] == "m/a"
    assert list((tmp_path / "results").glob("*.reco-m-a.md"))


def test_prompts_setting_and_a_prompt_that_passed(http, tmp_path):
    prompts = [
        {"id": "v1", "template": "Q: {{ q }}"},
        {"id": "v2", "template": "Question: {{ q }}"},
    ]
    # v1 fails every case, v2 passes every case.
    path = _run(http, tmp_path, *[_reply("no")] * 3, _reply("yes"), prompts=prompts)
    calls = http(_reply(ADVICE))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    _, user = _sent(calls[0])
    assert "<template>Question: {{ q }}</template>" in user
    assert "No failed case: this prompt passed every scored case." in user

    _config(tmp_path, prompts=prompts, advanced_reco={**ADVISOR, "prompts": ["v2"]})
    capture = http(_reply(ADVICE))
    assert _cli(["advanced-reco", "bench.yaml", "--run", str(path)]) == 0
    assert capture == []  # v2 has nothing to improve


def test_max_failures_caps_the_cases_sent(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"), advanced_reco={**ADVISOR, "max_failures": 2})
    calls = http(_reply(ADVICE))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    _, user = _sent(calls[0])
    assert user.count("<case ") == 2
    assert "Failed cases (2 of 3 shown):" in user
    err = capsys.readouterr().err
    assert "about 2 of 3 failed cases (advanced_reco.max_failures)" in err
    [md] = (tmp_path / "results").glob("*.reco-*.md")
    assert "- **Failed cases sent:** 2 of 3" in md.read_text()


def test_cut_off_reply_is_flagged(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"), advanced_reco={**ADVISOR, "max_tokens": 50})
    http(_reply(ADVICE, finish="length"))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert "cut off at 50 tokens" in capsys.readouterr().err
    [md] = (tmp_path / "results").glob("*.reco-*.md")
    assert "cut off at 50 tokens: raise `advanced_reco.max_tokens`" in md.read_text()


# ── nothing to analyse ───────────────────────────────────────────────────────


def test_nothing_to_improve_when_every_case_passed(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("yes"), _reply("yes"), httpx.Response(400))
    capsys.readouterr()
    calls = http(_reply(ADVICE))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert calls == []
    assert (
        "Nothing to improve: every scored case passed (1 pipeline error left out)."
        in capsys.readouterr().out
    )


def test_nothing_scored_exits_1(http, tmp_path):
    _run(http, tmp_path, httpx.Response(400))
    calls = http(_reply(ADVICE))
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert "every case hit a pipeline error" in message
    assert calls == []


# ── one-line exits ───────────────────────────────────────────────────────────


def test_no_run_of_the_benchmark(http, tmp_path):
    _config(tmp_path)
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert message == (
        "No run of 'Reco' in results/ — run it first: evalblink run bench.yaml"
    )


def test_no_advisor_model(http, tmp_path):
    _config(tmp_path, advanced_reco=None)
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert "No advisor model" in message and "-m MODEL" in message


def test_invalid_config_exits_before_anything(http, tmp_path, capsys):
    _config(tmp_path, advanced_reco={"auto": True})
    assert _cli(["advanced-reco", "bench.yaml"]) == 1
    assert "advanced_reco.model is required" in capsys.readouterr().err


def test_bad_record(http, tmp_path):
    _config(tmp_path)
    (tmp_path / "x.json").write_text("{}")
    message = _exit_message(["advanced-reco", "bench.yaml", "--run", "x.json"])
    assert "x.json is not an evalblink run record" in message


def test_malformed_stored_prompts(http, tmp_path):
    path = _run(http, tmp_path, _reply("no"))
    data = json.loads(path.read_text())
    data["prompts"] = [{"id": "v1"}]
    path.write_text(json.dumps(data))
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert "prompts[0] is not an object with a string 'id' and 'template'" in message


def test_unknown_openrouter_model(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    calls = http(_reply(ADVICE))
    message = _exit_message(["advanced-reco", "bench.yaml", "-m", "m/advisr"])
    assert "Unknown advisor model 'm/advisr'" in message and "'m/advisor'" in message
    assert calls == []


def test_unknown_provider_in_model_option(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    message = _exit_message(["advanced-reco", "bench.yaml", "-m", "olama:llama3.2"])
    assert "Unknown provider 'olama'" in message and "ollama" in message


def test_missing_api_key(http, tmp_path, monkeypatch, capsys):
    _run(http, tmp_path, _reply("no"))
    calls = http(_reply(ADVICE))
    monkeypatch.setenv("OPENROUTER_API_KEY", " ")
    assert _cli(["advanced-reco", "bench.yaml"]) == 1
    assert "OPENROUTER_API_KEY is not set" in capsys.readouterr().err
    assert calls == []


def test_api_failure(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    http(httpx.Response(401, json={"error": {"code": 401, "message": "No auth"}}))
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert message.startswith("✗  m/advisor: ") and "401" in message
    assert not list((tmp_path / "results").glob("*.reco-*.md"))


# ── older records, local and configured advisors ─────────────────────────────


def _old_record(path) -> None:
    """Strip what records before schema v3 didn't store."""
    data = json.loads(path.read_text())
    for key in ("prompts", "variables", "test_cases"):
        del data[key]
    data["schema_version"] = 2
    path.write_text(json.dumps(data))


def test_old_record_reads_prompts_from_the_config(http, tmp_path, capsys):
    path = _run(http, tmp_path, _reply("no"))
    _old_record(path)
    calls = http(_reply(ADVICE))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert "stores no prompts" in capsys.readouterr().err
    _, user = _sent(calls[0])
    assert "<template>Q: {{ q }}</template>" in user
    assert '<variables>{"q": "question 2"}</variables>' in user


def test_old_record_with_a_prompt_the_config_lost(http, tmp_path):
    path = _run(http, tmp_path, _reply("no"))
    _old_record(path)
    _config(tmp_path, prompts=[{"id": "other", "template": "{{ q }}"}])
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert message == "No template for prompt 'v1' of this run in bench.yaml."


def test_local_advisor_needs_no_openrouter_key(http, tmp_path, monkeypatch):
    _run(http, tmp_path, _reply("no"), advanced_reco={"model": "ollama:qwen3:8b"})
    calls = http(_reply(ADVICE))
    monkeypatch.delenv("OPENROUTER_API_KEY")
    monkeypatch.setattr(
        main.openrouter, "fetch_local_models", lambda client, e: ["qwen3:8b"]
    )
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert calls[0]["url"] == "http://localhost:11434/v1/chat/completions"
    assert calls[0]["json"]["model"] == "qwen3:8b"
    assert calls[0]["json"]["max_tokens"] == reco.DEFAULT_MAX_TOKENS
    assert list((tmp_path / "results").glob("*.reco-ollama-qwen3-8b.md"))


def test_local_advisor_model_not_pulled(http, tmp_path, monkeypatch):
    _run(http, tmp_path, _reply("no"), advanced_reco={"model": "ollama:qwen3:8b"})
    monkeypatch.setattr(main.openrouter, "fetch_local_models", lambda client, e: [])
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert "has no model 'qwen3:8b'" in message


def test_advisor_call_gets_the_runs_request_interval(http, tmp_path, monkeypatch):
    # A fake clock the pacer's wait advances: no real waiting.
    now = [0.0]

    def wait(seconds):
        now[0] += seconds
        return False

    monkeypatch.setattr(main.openrouter, "_pacers", {})
    monkeypatch.setattr(main.openrouter.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(main.openrouter, "_wait", wait)
    _run(http, tmp_path, _reply("no"), request_interval=2)
    http(_reply(ADVICE))
    seen = {}
    real = main.openrouter.openrouter_request

    def spy(*args, **kwargs):
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(main.openrouter, "openrouter_request", spy)
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert seen["request_interval"] == 2


def test_configured_provider_advisor(http, tmp_path, monkeypatch):
    providers = {"gw": {"base_url": "https://gw.example/v1", "check_models": False}}
    _run(
        http,
        tmp_path,
        _reply("no"),
        providers=providers,
        advanced_reco={"model": "gw:big"},
    )
    calls = http(_reply(ADVICE))
    monkeypatch.setattr(main.openrouter, "fetch_local_models", lambda client, e: None)
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert calls[0]["url"] == "https://gw.example/v1/chat/completions"


# ── auto: after `run` ────────────────────────────────────────────────────────


def test_auto_runs_the_advisor_after_the_run(http, tmp_path, capsys):
    calls = http(_reply("yes"), _reply("no"), _reply("no"), _reply(ADVICE))
    cfg = _config(tmp_path, advanced_reco={**ADVISOR, "auto": True})
    assert _cli(["run", str(cfg)]) == 0  # no gate: the advice never fails the run
    out, err = capsys.readouterr()
    assert len(calls) == 4 and calls[3]["json"]["model"] == "m/advisor"
    assert "Asking m/advisor about 2 failed cases of 1 prompt" in err
    [md] = (tmp_path / "results").glob("*.reco-m-advisor.md")
    assert f"Recommendations saved to results/{md.name} (1 prompt + 1" in out
    assert ADVICE not in out  # the run's own output stays readable


def test_auto_failure_is_only_a_warning(http, tmp_path, capsys):
    http(_reply("yes"), _reply("no"), _reply("yes"), httpx.Response(401))
    cfg = _config(
        tmp_path, quality_threshold=50, advanced_reco={**ADVISOR, "auto": True}
    )
    assert _cli(["run", str(cfg)]) == 0  # the gate decides: 2/3 ≥ 50 %
    err = capsys.readouterr().err
    assert "⚠  advanced_reco (m/advisor):" in err and "evalblink advanced-reco" in err


def test_auto_nothing_to_improve(http, tmp_path, capsys):
    calls = http(_reply("yes"))
    cfg = _config(tmp_path, advanced_reco={**ADVISOR, "auto": True})
    assert _cli(["run", str(cfg)]) == 0
    assert len(calls) == 3
    assert "advanced_reco: nothing to improve" in capsys.readouterr().err


def test_auto_unknown_advisor_stops_before_the_run(http, tmp_path):
    calls = http(_reply("yes"))
    cfg = _config(tmp_path, advanced_reco={"model": "m/nope", "auto": True})
    message = _exit_message(["run", str(cfg)])
    assert "Unknown advisor model 'm/nope'" in message
    assert calls == []


def test_auto_advisor_needs_the_key_before_the_run(http, tmp_path, monkeypatch):
    calls = http(_reply("yes"))
    providers = {"ollama": None}
    cfg = _config(
        tmp_path,
        models=["ollama:qwen3:8b"],
        providers=providers,
        advanced_reco={**ADVISOR, "auto": True},
    )
    monkeypatch.delenv("OPENROUTER_API_KEY")
    assert _cli(["run", str(cfg)]) == 1
    assert calls == []


def test_dry_run_counts_the_advisor(http, tmp_path, capsys):
    cfg = _config(tmp_path, advanced_reco={**ADVISOR, "auto": True})
    assert _cli(["run", str(cfg), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Advisor (advanced_reco, at most one call after the run): m/advisor" in out


def test_estimate_of_the_advisor():
    config = _cfg(advanced_reco={**ADVISOR, "auto": True, "max_failures": 2})
    est = estimate.estimate(config, CATALOG)
    advisor = est["advisor"]
    assert advisor["model"] == "m/advisor"
    assert advisor["est_completion_tokens"] == 4000  # max_tokens capped
    assert advisor["est_prompt_tokens"] > 2 * 100  # two replies of max_tokens 100
    assert advisor["est_cost"] == pytest.approx(
        advisor["est_prompt_tokens"] * 1e-6 + 4000 * 2e-6
    )
    assert est["total_cost"] == pytest.approx(advisor["est_cost"])
    assert estimate.estimate(_cfg(), CATALOG)["advisor"] is None  # auto off


# ── request building ─────────────────────────────────────────────────────────


def _case(cid, evaluation="exact_match", score=0.0, passed=False, **extra):
    return {
        "id": cid,
        "evaluation": evaluation,
        "match_score": score,
        "match_result": passed,
        "status": "scored" if score is not None else "api_error",
        "response": f"reply {cid}",
        "expected": "yes",
        "total_cost": 0.0,
        **extra,
    }


def _combo(model, prompt, cases):
    scored = [c for c in cases if c["match_score"] is not None]
    return {
        "model": model,
        "prompt_id": prompt,
        "success": sum(1 for c in scored if c["match_result"]),
        "scored": len(scored),
        "errors": len(cases) - len(scored),
        "total": len(cases),
        "score": None,
        "test_cases": cases,
    }


def test_select_takes_failures_in_turn_from_each_combo():
    a = _combo("m/a", "v1", [_case(f"a{i}") for i in range(5)])
    b = _combo("m/b", "v1", [_case(f"b{i}") for i in range(2)])
    gathered = reco.gather({"results": [a, b]})
    picked = reco.select(gathered["failures"], 4)
    assert [tc["id"] for _, tc in picked] == ["a0", "a1", "b0", "b1"]
    assert len(reco.select(gathered["failures"], 100)) == 7


def test_judge_reasoning_criteria_and_graded_score_are_sent():
    record = {
        "benchmark": "B",
        "results": [
            _combo(
                "m/a",
                "v1",
                [
                    _case(
                        "j1",
                        "llm_judge",
                        0.25,
                        reasoning="Too curt.",
                        expected=None,
                        sample=1,
                    ),
                    _case("p1", "python", 0.0, reasoning="missing total"),
                ],
            )
        ],
    }
    inputs = {
        "prompts": [{"id": "v1", "template": "{{ x }}"}],
        "variables": {},
        "test_cases": [
            {"id": "j1", "criteria": "Be warm.", "reference": "Hi there!"},
            {"id": "p1", "scorer": "s.py:check"},
        ],
    }
    _, user, info = reco.build_request(record, inputs, reco.gather(record), 10)
    assert '<case id="j1 #2" model="m/a" evaluation="llm_judge" score="0.25">' in user
    assert "<criteria>Be warm.</criteria>" in user
    assert "<reference>Hi there!</reference>" in user
    assert "<judge_reasoning>Too curt.</judge_reasoning>" in user
    assert "<expected>" not in user
    assert "<scorer>s.py:check</scorer>" in user
    assert "<scorer_note>missing total</scorer_note>" in user
    assert "llm_judge: an LLM judge" in user and "python: a custom" in user
    assert "<context>" not in user  # no instructions
    assert info == {"included": 2, "failures": 2, "errors": 0, "prompts": ["v1"]}


def test_long_values_are_clipped():
    long = "x" * (reco.CLIP + 10)
    record = {
        "benchmark": "B",
        "results": [_combo("m", "v1", [_case("c", response=long)])],
    }
    inputs = {"prompts": [{"id": "v1", "template": "t"}], "test_cases": None}
    _, user, _ = reco.build_request(record, inputs, reco.gather(record), 10)
    assert "… [10 more characters]</response>" in user


# ── fixes from the 0.2.2 extended tests ──────────────────────────────────────


def test_dry_run_estimate_bounds_the_real_request_from_above():
    """The estimate is the request's worst case, as build_request sends it:
    long replies clipped, the judge's reasoning counted."""
    config = _cfg(
        inference={"max_tokens": 8000},
        evaluation={"judge_model": "m/a", "judge_max_tokens": 4000},
        test_cases=[
            {"id": "e1", "evaluation": "exact_match", "expected_output": "yes"},
            {"id": "j1", "evaluation": "llm_judge", "criteria": "Be warm."},
        ],
        advanced_reco={**ADVISOR, "auto": True},
    )
    est, _ = reco.estimate_tokens(config, reco.settings(config))
    record = {
        "benchmark": "Reco",
        "results": [
            _combo(
                "m/a",
                "v1",
                [
                    _case("e1", response="x" * 32000),
                    _case(
                        "j1",
                        "llm_judge",
                        0.0,
                        response="x" * 32000,
                        reasoning="r" * 16000,
                        expected=None,
                    ),
                ],
            )
        ],
    }
    inputs = reco.config_inputs(config)
    system, user, _ = reco.build_request(record, inputs, reco.gather(record), 30)
    actual = (len(system) + len(user)) / 4
    assert actual <= est <= 2 * actual


def test_advisor_out_of_tokens_names_its_own_setting(http, tmp_path):
    _run(http, tmp_path, _reply("no"), advanced_reco={**ADVISOR, "max_tokens": 50})
    http(_reply(None, finish="length"))
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert "Raise advanced_reco.max_tokens." in message
    assert "Increase max_tokens" not in message


def test_advisor_at_its_model_limit_is_not_told_to_raise_it(http, tmp_path, capsys):
    # The default 8192 is lowered to the catalog's 4000.
    _run(http, tmp_path, _reply("no"))
    http(_reply(None, finish="length"))
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert "m/advisor writes at most 4000 tokens: lower advanced_reco.max_failures" in (
        message
    )
    http(_reply(ADVICE, finish="length"))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    err = capsys.readouterr().err
    assert "cut off at 4000 tokens: m/advisor writes at most 4000 tokens" in err
    [md] = (tmp_path / "results").glob("*.reco-*.md")
    assert "raise `advanced_reco.max_tokens`" not in md.read_text()


def test_advisor_timeout_names_the_advisors_timeout(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    http(httpx.ReadTimeout("timed out"))
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert "(600 s each, the advisor's for OpenRouter)" in message
    assert "the default for OpenRouter" not in message


def test_auto_says_when_none_of_its_prompts_ran(http, tmp_path, capsys):
    prompts = [
        {"id": "v1", "template": "Q: {{ q }}"},
        {"id": "v2", "template": "Question: {{ q }}"},
    ]
    calls = http(_reply("no"))
    cfg = _config(
        tmp_path,
        prompts=prompts,
        advanced_reco={**ADVISOR, "auto": True, "prompts": ["v2"]},
    )
    assert _cli(["run", str(cfg), "-p", "v1"]) == 0
    assert len(calls) == 3  # no advisor call
    err = capsys.readouterr().err
    assert "advanced_reco: none of advanced_reco.prompts (v2) ran" in err


def test_a_record_case_whose_evaluation_is_not_text(http, tmp_path, capsys):
    path = _run(http, tmp_path, _reply("no"))
    record = json.loads(path.read_text())
    record["results"][0]["test_cases"][0]["evaluation"] = ["exact_match"]
    path.write_text(json.dumps(record))
    calls = http(_reply(ADVICE))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    _, user = _sent(calls[0])
    assert "exact_match: the whole reply" in user  # from the other cases


def test_a_prompt_with_nothing_scored_is_not_called_passing():
    record = {
        "benchmark": "B",
        "results": [
            _combo("m", "v1", [_case("c1")]),
            _combo("m", "v2", [_case("c1", score=None)]),
        ],
    }
    inputs = {
        "prompts": [{"id": "v1", "template": "a"}, {"id": "v2", "template": "b"}],
        "test_cases": None,
    }
    _, user, _ = reco.build_request(record, inputs, reco.gather(record), 10)
    assert "passed every scored case" not in user
    assert "Nothing was scored for this prompt" in user


def test_ctrl_c_during_the_auto_advice_says_the_results_are_saved(
    http, tmp_path, capsys, monkeypatch
):
    def exit_(code):
        raise SystemExit(code)

    monkeypatch.setattr(main.os, "_exit", exit_)
    http(_reply("no"), _reply("no"), _reply("no"), KeyboardInterrupt())
    cfg = _config(tmp_path, advanced_reco={**ADVISOR, "auto": True})
    assert _cli(["run", str(cfg)]) == 130
    err = capsys.readouterr().err
    assert "Interrupted — the run's results are saved" in err
    assert "no results written" not in err
    assert list((tmp_path / "results").glob("*.json"))


def test_run_help_lists_request_interval_and_advanced_reco(capsys):
    assert _cli(["run", "-h"]) == 0
    out = capsys.readouterr().out
    assert "request_interval" in out and "concurrency, timeout, request_interval" in out
    assert "advanced_reco" in out


@pytest.mark.parametrize("flag", [None, False, True])
def test_the_advisor_is_told_how_json_match_compared_strings(flag):
    record = {
        "benchmark": "B",
        "results": [_combo("m", "v1", [_case("c", "json_match", 0.5)])],
    }
    if flag is not None:
        record["json_match_case_sensitive"] = flag
    inputs = {"prompts": [{"id": "v1", "template": "t"}], "test_cases": None}
    _, user, _ = reco.build_request(record, inputs, reco.gather(record), 10)
    if flag:
        assert "strings compared case-sensitively" in user
        assert "case-insensitively" not in user
    else:
        assert "strings compared case-insensitively" in user
