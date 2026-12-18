"""The short forms `evaluation: <scorer>` and `judge:`, and their older,
longer equivalents, which must keep meaning the same thing. Offline."""

from __future__ import annotations

import copy

import pytest
import yaml

from evalblink import dataset, estimate, main, providers, runner
from evalblink.validator import validate

OLD = """
name: n
models: ["a/b"]
evaluation: {judge_model: "j/m", judge_threshold: 0.6, judge_max_tokens: 900}
prompts: [{id: v1, template: "{{ t }}"}]
test_cases:
  - {id: a, variables: {t: x}, evaluation: exact_match, expected_output: x}
  - {id: b, variables: {t: y}, evaluation: exact_match, expected_output: y}
  - {id: c, variables: {t: z}, evaluation: llm_judge, criteria: polite}
"""
NEW = """
name: n
models: ["a/b"]
evaluation: exact_match
judge: {model: "j/m", threshold: 0.6, max_tokens: 900}
prompts: [{id: v1, template: "{{ t }}"}]
test_cases:
  - {id: a, variables: {t: x}, expected_output: x}
  - {id: b, variables: {t: y}, evaluation: , expected_output: y}
  - {id: c, variables: {t: z}, evaluation: llm_judge, criteria: polite}
"""


def _load(text, tmp_path, name="bench.yaml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return main.load_config(str(path))


def _new(**changes):
    return {**yaml.safe_load(NEW), **changes}


def test_both_forms_load_alike(tmp_path):
    old, new = _load(OLD, tmp_path), _load(NEW, tmp_path)
    assert validate(old) == validate(new)
    assert validate(new)[0] == []
    for key in ("evaluation", "test_cases", "prompts", "models"):
        assert old[key] == new[key], key
    assert providers.called_models(new) == providers.called_models(old)
    assert estimate.estimate(new, {}) == estimate.estimate(old, {})


def test_both_forms_send_the_same_requests(tmp_path, monkeypatch):
    def requests(config):
        sent = []

        def request(client, prompt, model, *args, **kwargs):
            sent.append((prompt, model, args, kwargs.get("params")))
            reply = '{"reasoning": "ok", "score": 4}' if model == "j/m" else prompt
            return {
                "response": reply,
                "prompt_tokens": 1,
                "completion_tokens": 1,
                "cost": 0.0,
                "latency_s": 0.1,
                "finish_reason": "stop",
            }

        monkeypatch.setattr(runner, "openrouter_request", request)
        monkeypatch.setattr("evalblink.evaluator.openrouter_request", request)
        results, _ = runner.run(config, use_cache=False)
        scores = [
            (c["id"], c["evaluation"], c["match_score"], c["match_result"])
            for c in results[0]["test_cases"]
        ]
        return sorted(map(repr, sent)), scores

    old = requests(_load(OLD, tmp_path))
    assert len(old[0]) == 4  # three candidate calls, one judge call
    assert requests(_load(NEW, tmp_path)) == old


def test_settle_keeps_its_input_and_is_idempotent():
    raw = _new()
    before = copy.deepcopy(raw)
    once = dataset.settle(raw)
    assert raw == before
    assert dataset.settle(once) == once


def test_the_nearest_scorer_wins(tmp_path):
    (tmp_path / "c.csv").write_text(
        "id,t,evaluation,expected_output\na,x,contains,x\nb,y,,y\n", encoding="utf-8"
    )

    def modes(top, file_default):
        cases = {"file": "c.csv"}
        if file_default:
            cases["evaluation"] = file_default
        text = yaml.safe_dump(_new(evaluation=top, test_cases=cases))
        return [c["evaluation"] for c in _load(text, tmp_path)["test_cases"]]

    assert modes("exact_match", "regex") == ["contains", "regex"]
    assert modes("exact_match", None) == ["contains", "exact_match"]


def test_a_default_json_scorer_parses_csv_cells(tmp_path):
    (tmp_path / "c.csv").write_text(
        'id,t,expected_output\na,x,"{""k"": 1}"\n', encoding="utf-8"
    )
    text = yaml.safe_dump(_new(evaluation="json_match", test_cases={"file": "c.csv"}))
    config = _load(text, tmp_path)
    assert config["test_cases"][0]["expected_output"] == {"k": 1}
    assert validate(config)[0] == []


def test_a_misspelled_default_scorer_is_one_error():
    errors, warnings = validate(_new(evaluation="exact_mach"))
    (error,) = errors
    assert "unknown evaluation type 'exact_mach' — did you mean 'exact_match'?" in error
    assert not any("unused" in w for w in warnings)


@pytest.mark.parametrize("value", [["exact_match"], 3, True])
def test_an_evaluation_of_another_type_is_an_error(value):
    errors, _ = validate(_new(evaluation=value))
    (error,) = errors  # not one more per test case
    assert "'evaluation' must be a scorer name" in error


def test_without_a_default_a_case_still_needs_its_scorer():
    errors, _ = validate(_new(evaluation=None))
    assert "test_cases['a']: missing required field 'evaluation'" in errors


@pytest.mark.parametrize(
    ("judge", "message"),
    [
        ("j/m", "'judge' must be a mapping"),
        ({"model": 3}, "judge.model must be a model ID string"),
        ({"model": "olama:x"}, "judge.model: 'olama:x'"),
        ({"model": "j/m", "threshold": 70}, "judge.threshold must be a number"),
        ({"model": "j/m", "max_tokens": 1.5}, "judge.max_tokens must be a positive"),
        ({"model": "j/m", "max_tokens": 0}, "judge.max_tokens must be a positive"),
        ({"modle": "j/m"}, "judge: unknown key 'modle' — did you mean 'model'?"),
        ({"threshold": 0.7}, "but 'judge.model' is not set"),
        (None, "but 'judge.model' is not set"),
    ],
)
def test_judge_mistakes_name_the_judge_block(judge, message):
    errors, _ = validate(_new(judge=judge))
    assert any(message in e for e in errors), errors


def test_old_and_new_judge_settings_can_be_mixed_but_not_disagree():
    case = yaml.safe_load(OLD)["test_cases"]
    mixed = _new(
        evaluation={"judge_model": "j/m"}, judge={"threshold": 0.5}, test_cases=case
    )
    assert validate(mixed)[0] == []
    mixed["judge"]["model"] = "j/m"  # the same value twice
    assert validate(mixed)[0] == []
    mixed["judge"]["model"] = "other/m"
    assert validate(mixed)[0] == [
        "judge.model and evaluation.judge_model are both set, to different values"
        + " — keep one"
    ]


def test_a_nan_threshold_is_not_called_a_conflict():
    errors, _ = validate(_new(judge={"model": "j/m", "threshold": float("nan")}))
    assert len(errors) == 1 and "judge.threshold must be a number" in errors[0]


def test_unused_judge_settings_are_named_as_written():
    cases = _new()["test_cases"][:2]
    _, warnings = validate(_new(test_cases=cases))
    assert warnings == [
        "judge: threshold, max_tokens unused — no test case uses llm_judge"
    ]


def test_weighted_match_says_it_needs_the_mapping():
    item = {"use_case": "A", "percent": 1.0, "order": 1}
    cases = [{"id": "a", "variables": {"t": "x"}, "expected_output": [item]}]
    errors, _ = validate(
        _new(evaluation="weighted_match", judge=None, test_cases=cases)
    )
    assert len(errors) == 2
    assert all("write 'evaluation' as a mapping" in e for e in errors)


@pytest.mark.parametrize(
    "settings, name",
    [
        (
            {"evaluation": {"judge_model": "j/m", "judge_max_tokens": 900}},
            "evaluation.judge_max_tokens",
        ),
        ({"judge": {"model": "j/m", "max_tokens": 900}}, "judge.max_tokens"),
        ({"evaluation": {"judge_model": "j/m"}}, "judge.max_tokens"),
    ],
)
def test_run_and_dry_run_name_the_judge_budget_as_written(settings, name, monkeypatch):
    config = {
        "name": "n",
        "models": ["a/b"],
        "prompts": [{"id": "p", "template": "x"}],
        "test_cases": [{"id": "c", "evaluation": "llm_judge", "criteria": "ok"}],
        **settings,
    }
    assert validate(config)[0] == []
    config = dataset.settle(config)

    def reply(*args, **kwargs):
        return {
            "response": "thinking",
            "prompt_tokens": 1,
            "completion_tokens": 1,
            "cost": 0.0,
            "finish_reason": "length",
            "latency_s": 0.1,
        }

    monkeypatch.setattr(runner, "openrouter_request", reply)
    monkeypatch.setattr("evalblink.evaluator.openrouter_request", reply)
    [combo], _ = runner.run(config)
    [case] = combo["test_cases"]
    assert f"raise {name} (now " in case["error"]
    price = {"prompt": 0.0, "completion": 0.0}
    over = estimate.estimate(
        config, {"a/b": price, "j/m": {**price, "max_output": 100}}
    )["over_output_limit"]
    assert name in [o["setting"] for o in over if o["model"] == "j/m"]


def test_an_evaluation_of_the_wrong_type_hides_no_judge():
    errors, _ = validate(
        {
            "name": "n",
            "models": ["a/b"],
            "prompts": [{"id": "p", "template": "x"}],
            "test_cases": [{"id": "c", "evaluation": "llm_judge", "criteria": "ok"}],
            "evaluation": ["exact_match"],
            "judge": {"model": "j/m"},
        }
    )
    assert len(errors) == 1 and "must be a scorer name" in errors[0]


@pytest.mark.parametrize("value", [3, ["x"], "strict"])
def test_a_private_key_of_the_same_name_is_the_users(value, tmp_path):
    text = OLD + f"\n_default_evaluation: {value!r}\n"
    assert validate(_load(text, tmp_path))[0] == []


def test_the_judge_block_applies_to_test_cases_from_a_file(tmp_path):
    (tmp_path / "c.csv").write_text(
        "id,t,evaluation,criteria\na,x,llm_judge,polite\n", encoding="utf-8"
    )
    text = yaml.safe_dump(_new(test_cases={"file": "c.csv"}))
    config = _load(text, tmp_path)
    assert config["evaluation"] == {
        "judge_model": "j/m",
        "judge_threshold": 0.6,
        "judge_max_tokens": 900,
    }
    assert providers.called_models(config) == ["a/b", "j/m"]


def test_a_judge_threshold_of_zero_is_kept():
    judge = {"model": "j/m", "threshold": 0}
    config = dataset.settle({"judge": judge})
    assert config["evaluation"] == {"judge_model": "j/m", "judge_threshold": 0}


CASE = {"id": "a", "variables": {"t": "x"}, "expected_output": "x"}


@pytest.mark.parametrize(
    "changes",
    [
        {"test_cases": 3},
        {"test_cases": [3, None]},
        {"test_cases": ["x"]},
        {"evaluation": "zzz"},
        {"evaluation": ""},
        {"evaluation": False},
        {"test_cases": [{**CASE, "evaluation": ""}]},
        {"test_cases": [{**CASE, "evaluation": False}]},
    ],
)
def test_malformed_input_next_to_a_default_is_an_error_not_a_crash(changes, tmp_path):
    assert validate(_new(**changes))[0]
    assert validate(_load(yaml.safe_dump(_new(**changes)), tmp_path))[0]


def test_an_empty_old_judge_model_is_only_a_conflict():
    case = {
        "id": "c",
        "evaluation": "llm_judge",
        "criteria": "x",
        "variables": CASE["variables"],
    }
    errors, _ = validate(_new(evaluation={"judge_model": ""}, test_cases=[case]))
    (error,) = errors
    assert "are both set, to different values" in error


def test_a_judge_block_under_evaluation_is_told_to_move():
    _, warnings = validate(_new(evaluation={"judge": {"model": "j/m"}}))
    assert any("move it to the top level" in w for w in warnings)
    assert not any("did you mean 'judge_model'" in w for w in warnings)
