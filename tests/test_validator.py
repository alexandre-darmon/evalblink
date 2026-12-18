"""Tests for evalblink.validator — all offline, no API calls."""

from __future__ import annotations

import pytest

from evalblink.evaluator import regex
from evalblink.validator import validate

INF = float("inf")
NAN = float("nan")
HUGE = 10**400  # an int no float can hold


def _exact_match_config(**overrides) -> dict:
    base = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Classify: {{ text }}"}],
        "variables": {"text": "hello"},
        "test_cases": [
            {"id": "tc_001", "evaluation": "exact_match", "expected_output": "greeting"}
        ],
    }
    base.update(overrides)
    return base


def _llm_judge_config(**overrides) -> dict:
    base = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 512},
        "evaluation": {"judge_model": "openai/gpt-4o", "judge_threshold": 0.70},
        "prompts": [{"id": "v1", "template": "Summarize: {{ text }}"}],
        "variables": {"text": "hello"},
        "test_cases": [
            {
                "id": "tc_001",
                "evaluation": "llm_judge",
                "criteria": "Is it a good summary?",
            }
        ],
    }
    base.update(overrides)
    return base


# --- valid configs ---


def test_valid_exact_match_returns_no_issues():
    errors, warnings = validate(_exact_match_config())
    assert errors == []
    assert warnings == []


def test_valid_llm_judge_returns_no_issues():
    errors, warnings = validate(_llm_judge_config())
    assert errors == []
    assert warnings == []


# --- required field errors ---


def test_missing_name_is_an_error():
    cfg = _exact_match_config()
    del cfg["name"]
    errors, _ = validate(cfg)
    assert any("'name'" in e for e in errors)


def test_missing_models_is_an_error():
    cfg = _exact_match_config()
    del cfg["models"]
    errors, _ = validate(cfg)
    assert any("'models'" in e for e in errors)


def test_missing_prompts_is_an_error():
    cfg = _exact_match_config()
    del cfg["prompts"]
    errors, _ = validate(cfg)
    assert any("'prompts'" in e for e in errors)


def test_missing_test_cases_is_an_error():
    cfg = _exact_match_config()
    del cfg["test_cases"]
    errors, _ = validate(cfg)
    assert any("'test_cases'" in e for e in errors)


# --- evaluation-mode-specific errors ---


def test_exact_match_without_expected_output_is_an_error():
    cfg = _exact_match_config()
    del cfg["test_cases"][0]["expected_output"]
    errors, _ = validate(cfg)
    assert any("expected_output" in e for e in errors)


def test_llm_judge_without_criteria_is_an_error():
    cfg = _llm_judge_config()
    del cfg["test_cases"][0]["criteria"]
    errors, _ = validate(cfg)
    assert any("criteria" in e for e in errors)


def test_llm_judge_without_judge_model_is_an_error():
    cfg = _llm_judge_config()
    cfg["evaluation"] = {}
    errors, _ = validate(cfg)
    assert any("'judge.model' is not set" in e for e in errors)


def test_unknown_evaluation_type_is_an_error():
    cfg = _exact_match_config()
    cfg["test_cases"][0]["evaluation"] = "magic_scorer"
    errors, _ = validate(cfg)
    assert any("magic_scorer" in e for e in errors)


def test_weighted_match_without_evaluation_variables_is_an_error():
    cfg = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "evaluation": {"quality_threshold": 0.5},
        "prompts": [{"id": "v1", "template": "Hi"}],
        "test_cases": [
            {"id": "tc_001", "evaluation": "weighted_match", "expected_output": []}
        ],
    }
    errors, _ = validate(cfg)
    assert any("evaluation.variables" in e for e in errors)


# --- structural errors ---


def test_duplicate_test_case_ids_is_an_error():
    cfg = _exact_match_config()
    cfg["test_cases"].append(
        {"id": "tc_001", "evaluation": "exact_match", "expected_output": "other"}
    )
    errors, _ = validate(cfg)
    assert any("Duplicate test_case id" in e for e in errors)


def test_duplicate_prompt_ids_is_an_error():
    cfg = _exact_match_config()
    cfg["prompts"].append({"id": "v1", "template": "Other: {{ text }}"})
    errors, _ = validate(cfg)
    assert any("Duplicate prompt id" in e for e in errors)


def test_prompt_missing_template_is_an_error():
    cfg = _exact_match_config()
    cfg["prompts"] = [{"id": "v1"}]
    errors, _ = validate(cfg)
    assert any("template" in e for e in errors)


# --- template variable coverage errors ---


def test_template_var_missing_from_test_case_is_an_error():
    cfg = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Classify: {{ text }}"}],
        "test_cases": [
            {"id": "tc_001", "evaluation": "exact_match", "expected_output": "y"}
        ],
    }
    errors, _ = validate(cfg)
    assert any("text" in e for e in errors)


def test_template_var_provided_globally_is_ok():
    cfg = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Classify: {{ text }}"}],
        "variables": {"text": "hello"},
        "test_cases": [
            {"id": "tc_001", "evaluation": "exact_match", "expected_output": "y"}
        ],
    }
    errors, _ = validate(cfg)
    assert not any("text" in e for e in errors)


def test_template_var_provided_per_case_is_ok():
    cfg = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Classify: {{ text }}"}],
        "test_cases": [
            {
                "id": "tc_001",
                "evaluation": "exact_match",
                "expected_output": "y",
                "variables": {"text": "hello"},
            }
        ],
    }
    errors, _ = validate(cfg)
    assert not any("text" in e for e in errors)


# --- warnings ---


def test_single_brace_in_template_is_a_warning():
    cfg = _exact_match_config()
    cfg["prompts"] = [{"id": "v1", "template": "Choose from: {labels}"}]
    cfg["variables"]["labels"] = "a,b"
    _, warnings = validate(cfg)
    assert any("labels" in w and "single-brace" in w for w in warnings)


def test_double_brace_does_not_trigger_single_brace_warning():
    cfg = _exact_match_config()
    _, warnings = validate(cfg)
    assert not any("single-brace" in w for w in warnings)


def test_low_max_tokens_with_llm_judge_is_a_warning():
    cfg = _llm_judge_config()
    cfg["inference"]["max_tokens"] = 50
    _, warnings = validate(cfg)
    assert any("max_tokens" in w and "50" in w for w in warnings)


def test_adequate_max_tokens_with_llm_judge_is_not_a_warning():
    cfg = _llm_judge_config()
    cfg["inference"]["max_tokens"] = 200
    _, warnings = validate(cfg)
    assert not any("max_tokens" in w for w in warnings)


def test_long_expected_output_relative_to_max_tokens_is_a_warning():
    cfg = _exact_match_config()
    cfg["inference"]["max_tokens"] = 10
    cfg["test_cases"][0]["expected_output"] = "x" * 500
    _, warnings = validate(cfg)
    assert any("expected_output is long" in w for w in warnings)


# --- type checks for list fields ---


def test_non_list_prompts_is_an_error():
    cfg = _exact_match_config()
    cfg["prompts"] = "not a list"
    errors, _ = validate(cfg)
    assert any("'prompts' must be a list" in e for e in errors)


def test_non_list_test_cases_is_an_error():
    cfg = _exact_match_config()
    cfg["test_cases"] = "not a list"
    errors, _ = validate(cfg)
    assert any("'test_cases' must be a list" in e for e in errors)


def test_non_list_models_is_an_error():
    cfg = _exact_match_config()
    cfg["models"] = "openai/gpt-4o"
    errors, _ = validate(cfg)
    assert any("'models' must be a list" in e for e in errors)


# --- falsy-value edge cases ---


def test_quality_threshold_zero_is_not_an_error():
    cfg = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "evaluation": {
            "quality_threshold": 0.0,
            "variables": [{"name": "use_case", "weight": 1.0}],
        },
        "prompts": [{"id": "v1", "template": "Hi"}],
        "test_cases": [
            {"id": "tc_001", "evaluation": "weighted_match", "expected_output": []}
        ],
    }
    errors, _ = validate(cfg)
    assert not any("quality_threshold" in e for e in errors)


def test_float_max_tokens_is_an_error():
    # The API takes an int; 100.0 is rejected rather than silently truncated.
    cfg = _exact_match_config()
    cfg["inference"]["max_tokens"] = 100.0
    errors, _ = validate(cfg)
    assert any(
        "max_tokens must be a positive whole number like 100" in e for e in errors
    )


# --- jinja2 filter variable detection ---


def test_filtered_template_variable_is_detected():
    cfg = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Classify: {{ text | upper }}"}],
        "test_cases": [
            {"id": "tc_001", "evaluation": "exact_match", "expected_output": "y"}
        ],
    }
    errors, _ = validate(cfg)
    assert any("text" in e for e in errors)


def test_filtered_variable_provided_globally_is_ok():
    cfg = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "inference": {"temperature": 0, "max_tokens": 100},
        "prompts": [{"id": "v1", "template": "Classify: {{ text | upper }}"}],
        "variables": {"text": "hello"},
        "test_cases": [
            {"id": "tc_001", "evaluation": "exact_match", "expected_output": "y"}
        ],
    }
    errors, _ = validate(cfg)
    assert not any("text" in e for e in errors)


# --- malformed values: clear errors instead of crashes later in the run ---


def _weighted_config(**overrides) -> dict:
    base = {
        "name": "Test",
        "models": ["openai/gpt-4o"],
        "evaluation": {
            "quality_threshold": 0.5,
            "variables": [
                {"name": "use_case", "weight": 0.5},
                {"name": "percent", "weight": 0.25, "tolerance": 0.2},
                {"name": "order", "weight": 0.25},
            ],
        },
        "prompts": [{"id": "v1", "template": "Hi"}],
        "test_cases": [
            {
                "id": "tc_001",
                "evaluation": "weighted_match",
                "expected_output": [{"use_case": "A", "percent": 1.0, "order": 1}],
            }
        ],
    }
    base.update(overrides)
    return base


def _set(path, value, base=_exact_match_config):
    """A builder: ``base()`` with the dotted ``path`` (list indexes as ints) set."""

    def build():
        cfg = base()
        *parents, last = path.split(".")
        node = cfg
        for key in parents:
            node = node[int(key)] if isinstance(node, list) else node[key]
        node[int(last) if isinstance(node, list) else last] = value
        return cfg

    return build


def test_valid_weighted_config_returns_no_issues():
    assert validate(_weighted_config()) == ([], [])


@pytest.mark.parametrize(
    "build, message",
    [
        (lambda: None, "Config file is empty"),
        (lambda: ["a", "b"], "must be a YAML mapping"),
        (_set("name", 123), "'name' must be a string"),
        (_set("quality_threshold", "high"), "between 0 and 100"),
        (_set("quality_threshold", 150), "between 0 and 100"),
        (_set("quality_threshold", True), "between 0 and 100"),
        (_set("concurrency", 0), "concurrency must be a whole number"),
        (_set("concurrency", "4"), "concurrency must be a whole number"),
        (_set("concurrency", 2.5), "concurrency must be a whole number"),
        (_set("inference", "fast"), "'inference' must be a mapping"),
        (_set("evaluation", ["x"]), "'evaluation' must be a scorer name"),
        (_set("inference.temperature", "hot"), "inference.temperature must be"),
        (_set("prompts.0.id", 1), "'id' must be a string"),
        (_set("test_cases.0.id", 1), "'id' must be a string"),
        (_set("prompts.0.template", "{{ text "), "template: Jinja2 syntax error"),
        (_set("prompts.0.system", "{% if %}"), "system: Jinja2 syntax error"),
        (_set("test_cases.0.expected_output", True), "quote it"),
        (_set("test_cases.0.expected_output", 3), "quote it"),
        (
            _set(
                "evaluation.variables",
                [{"name": "use_case", "weight": 1}],
                _weighted_config,
            ),
            "missing weighted_match dimension(s): percent, order",
        ),
        (
            _set("test_cases.0.expected_output", [], _weighted_config),
            "non-empty list",
        ),
        (
            _set("test_cases.0.expected_output", "A", _weighted_config),
            "non-empty list",
        ),
        # Beyond the core list: other values that would crash mid-run.
        (_set("models.0", 7), "models[0] must be a model ID string"),
        (_set("max_cost_usd", "1$"), "max_cost_usd must be"),
        (_set("variables", ["text"]), "'variables' must be a mapping"),
        (_set("test_cases.0.variables", "x"), "variables' must be a mapping"),
        (_set("test_cases.0.tags", "easy"), "'tags' must be a list of strings"),
        (_set("prompts.0", "v1"), "prompts[0] must be a mapping"),
        (_set("test_cases.0", "tc"), "test_cases[0] must be a mapping"),
        (_set("test_cases.0.evaluation", ["exact_match"]), "unknown evaluation"),
        (
            _set("evaluation.judge_threshold", "high", _llm_judge_config),
            "judge_threshold must be",
        ),
        (_set("test_cases.0.criteria", 5, _llm_judge_config), "'criteria' must be"),
        (
            _set("evaluation.judge_model", ["a/b"], _llm_judge_config),
            "judge_model must be a model ID string",
        ),
        (
            _set("evaluation.quality_threshold", 80, _weighted_config),
            "evaluation.quality_threshold must be",
        ),
        (
            _set("evaluation.variables.1.weight", "x", _weighted_config),
            "'percent': weight",
        ),
        (
            _set("evaluation.variables.0", "use_case", _weighted_config),
            "evaluation.variables must be a list of",
        ),
        (
            _set("test_cases.0.expected_output", [{"use_case": "A"}], _weighted_config),
            "every weighted_match expected_output item",
        ),
        # Round 2: bounds, non-finite numbers, integer max_tokens, duplicates.
        (_set("quality_threshold", -1), "between 0 and 100"),
        (_set("concurrency", True), "concurrency must be a whole number"),
        (_set("quality_threshold", INF), "between 0 and 100"),
        (_set("quality_threshold", NAN), "between 0 and 100"),
        (_set("max_cost_usd", INF), "max_cost_usd must be"),
        (_set("inference.temperature", NAN), "inference.temperature must be"),
        (_set("inference.max_tokens", INF), "whole number like 100"),
        (_set("inference.max_tokens", 50.5), "whole number like 100"),
        (_set("inference.max_tokens", True), "whole number like 100"),
        (_set("inference.max_tokens", 100.0), "whole number like 100"),
        # Round 3: ints too large for a float are rejected, never an OverflowError.
        (_set("quality_threshold", HUGE), "between 0 and 100"),
        (_set("max_cost_usd", HUGE), "max_cost_usd must be"),
        (_set("concurrency", HUGE), "concurrency must be a whole number"),
        (_set("inference.temperature", HUGE), "inference.temperature must be"),
        (_set("inference.max_tokens", HUGE), "whole number like 100"),
        (
            _set("evaluation.judge_threshold", HUGE, _llm_judge_config),
            "judge_threshold must be",
        ),
        (
            _set("evaluation.quality_threshold", HUGE, _weighted_config),
            "evaluation.quality_threshold must be",
        ),
        (
            _set("evaluation.variables.0.weight", HUGE, _weighted_config),
            "'use_case': weight",
        ),
        (
            _set("test_cases.0.expected_output.0.percent", HUGE, _weighted_config),
            "every weighted_match expected_output item",
        ),
        # judge_model is type-checked even when no case uses llm_judge.
        (_set("evaluation", {"judge_model": 5}), "judge_model must be a model ID"),
        (_set("evaluation", {"judge_model": ["a"]}), "judge_model must be a model ID"),
        (_set("models", ["a/b", "a/b"]), "Duplicate model: 'a/b'"),
        (
            _set("evaluation.judge_threshold", NAN, _llm_judge_config),
            "judge_threshold must be",
        ),
        (
            _set("evaluation.quality_threshold", INF, _weighted_config),
            "evaluation.quality_threshold must be",
        ),
        (
            _set("evaluation.variables.0.weight", INF, _weighted_config),
            "'use_case': weight",
        ),
        (
            _set(
                "test_cases.0.expected_output",
                [{"use_case": "A", "percent": NAN, "order": 1}],
                _weighted_config,
            ),
            "every weighted_match expected_output item",
        ),
    ],
)
def test_malformed_value_is_an_error(build, message):
    errors, _ = validate(build())
    assert any(message in e for e in errors), errors


@pytest.mark.parametrize("key", ["inference", "evaluation", "variables"])
def test_null_block_is_treated_as_absent(key):
    cfg = _exact_match_config()
    cfg[key] = None
    cfg["prompts"] = [{"id": "v1", "template": "Hi"}]  # no variables needed
    assert validate(cfg) == ([], [])


# --- trial render: anything that would raise at run time fails validate ---


@pytest.mark.parametrize(
    "template, system, variables, exc_name",
    [
        ("{{ text.a.b }}", None, {"text": "x"}, "UndefinedError"),
        ("{{ 1 / 0 }}", None, {"text": "x"}, "ZeroDivisionError"),
        ("{{ ''.__class__.__mro__ }}", None, {"text": "x"}, ""),
        ("{{ text + 1 }}", None, {"text": "x"}, "TypeError"),
        ("{% include 'x.j2' %}", None, {"text": "x"}, "TypeError"),
        ("Hi {{ text }}", "{{ text.nope.deeper }}", {"text": "x"}, "UndefinedError"),
        # A non-string variable name can't become a render keyword.
        ("Hi {{ text }}", None, {"text": "x", 1: "y"}, "TypeError"),
    ],
)
def test_template_that_fails_to_render_is_a_validate_error(
    template, system, variables, exc_name
):
    prompt = {"id": "v1", "template": template}
    if system:
        prompt["system"] = system
    cfg = _exact_match_config(prompts=[prompt], variables=variables)
    errors, _ = validate(cfg)
    [error] = [e for e in errors if "failed to render" in e]
    assert "prompts['v1']" in error and "test_cases['tc_001']" in error
    assert exc_name in error


def test_trial_render_uses_per_case_variables():
    # Only the second case lacks the nested attribute — only it is reported.
    cfg = _exact_match_config(
        prompts=[{"id": "v1", "template": "{{ text.upper() }} {{ obj.k.z }}"}],
        variables={"text": "hello"},
        test_cases=[
            {
                "id": "ok",
                "evaluation": "exact_match",
                "expected_output": "y",
                "variables": {"obj": {"k": {"z": 1}}},
            },
            {
                "id": "bad",
                "evaluation": "exact_match",
                "expected_output": "y",
                "variables": {"obj": "flat"},
            },
        ],
    )
    [error] = validate(cfg)[0]
    assert "test_cases['bad']" in error and "UndefinedError" in error


# ── round 4 ──────────────────────────────────────────────────────────────────


def test_self_referencing_alias_is_an_error():
    import yaml

    config = _exact_match_config()
    config["test_cases"][0]["expected_output"] = yaml.safe_load("&a [*a]")
    errors, _ = validate(config)
    assert errors == ["Config contains a self-referencing YAML alias (e.g. `&a [*a]`)"]


@pytest.mark.parametrize("value, ok", [(100, True), (101, False)])
def test_concurrency_is_capped(value, ok):
    errors, _ = validate(_exact_match_config(concurrency=value))
    assert (errors == []) is ok


def test_unhashable_weighted_use_case_is_an_error():
    config = _exact_match_config(
        evaluation={
            "quality_threshold": 0.8,
            "variables": [
                {"name": "use_case", "weight": 0.5},
                {"name": "percent", "weight": 0.25},
                {"name": "order", "weight": 0.25},
            ],
        },
        test_cases=[
            {
                "id": "w1",
                "evaluation": "weighted_match",
                "expected_output": [{"use_case": {"a"}, "percent": 1, "order": 1}],
            }
        ],
    )
    errors, _ = validate(config)
    assert any("needs use_case" in e for e in errors), errors


@pytest.mark.parametrize(
    "value, ok", [(4096, True), (None, True), (0, False), (1.5, False), ("4k", False)]
)
def test_judge_max_tokens_must_be_a_positive_int(value, ok):
    config = _llm_judge_config()
    config["evaluation"]["judge_max_tokens"] = value
    errors, _ = validate(config)
    assert (errors == []) is ok, errors


def test_validate_compiles_each_template_once():
    from evalblink import runner

    runner._compile.cache_clear()
    cases = [
        {"id": f"c{i}", "evaluation": "exact_match", "expected_output": "x"}
        for i in range(50)
    ]
    template = "Classify {{ text }} #" + "unique-template-for-this-test"
    config = _exact_match_config(
        prompts=[{"id": "v1", "template": template}], test_cases=cases
    )
    assert validate(config)[0] == []
    info = runner._compile.cache_info()
    assert info.misses <= 2 and info.hits >= 49  # compiled once, reused per case


# ── unknown keys ──────────────────────────────────────────────────────────────


def test_unknown_top_level_key_is_an_error_with_a_suggestion():
    errors, _ = validate(_exact_match_config(qualty_threshold=85))
    assert errors == [
        "unknown key 'qualty_threshold' — did you mean 'quality_threshold'?"
    ]


def test_unknown_nested_keys_are_warnings_naming_their_place():
    config = _llm_judge_config()
    config["inference"]["top_k"] = 40  # a real parameter, not a misspelled top_p
    config["evaluation"]["notes"] = "x"
    config["prompts"][0]["sytem"] = "s"
    config["test_cases"][0]["tag"] = ["a"]
    errors, warnings = validate(config)
    assert errors == []
    assert any(w.startswith("inference: unknown key 'top_k'") for w in warnings)
    assert "evaluation: unknown key 'notes'" in warnings
    assert "prompts['v1']: unknown key 'sytem' — did you mean 'system'?" in warnings
    assert "test_cases['tc_001']: unknown key 'tag' — did you mean 'tags'?" in warnings


@pytest.mark.parametrize(
    ("section", "key", "meant"),
    [
        ("inference", "max_token", "max_tokens"),
        ("inference", "maxTokens", "max_tokens"),
        ("inference", "max-tokens", "max_tokens"),
        ("inference", "maxToken", "max_tokens"),
        ("inference", "MAXTOKENS", "max_tokens"),
        ("inference", "temprature", "temperature"),
        ("evaluation", "judge_modle", "judge_model"),
        ("evaluation", "judge_treshold", "judge_threshold"),
    ],
)
def test_a_misspelled_inference_or_evaluation_key_is_an_error(section, key, meant):
    config = _llm_judge_config()
    config[section][key] = 1
    config[section].pop(meant, None)
    errors, warnings = validate(config)
    errors = [e for e in errors if "is not set" not in e]  # judge_model
    assert errors == [f"{section}: unknown key '{key}' — did you mean '{meant}'?"]
    assert not any("unknown key" in w for w in warnings)


def test_a_spare_key_next_to_the_real_one_is_a_warning():
    config = _llm_judge_config()
    config["evaluation"]["judge_model_2"] = "a/b"
    errors, warnings = validate(config)
    assert errors == []
    assert warnings == [
        "evaluation: unknown key 'judge_model_2' — did you mean 'judge_model'?"
    ]


def test_user_keys_starting_with_underscore_or_x_dash_are_free():
    config = _exact_match_config(_anchors={"a": 1}, **{"x-owner": "me"})
    config["test_cases"][0]["x-note"] = "why this case"
    assert validate(config) == ([], [])


def test_an_unknown_key_without_a_close_match_has_no_suggestion():
    errors, _ = validate(_exact_match_config(zzzz=1))
    assert errors == ["unknown key 'zzzz'"]


def test_keys_read_outside_the_readme_table_are_known():
    from evalblink.validator import KNOWN_KEYS

    assert {"quality_threshold", "gate", "concurrency", "max_cost_usd"} <= KNOWN_KEYS[
        ""
    ]
    assert {"reference", "human_score", "tags"} <= KNOWN_KEYS["test_cases[]"]


# ── gate ──────────────────────────────────────────────────────────────────────


def test_gate_must_name_a_model_and_prompt_of_the_config():
    ok = _exact_match_config(
        quality_threshold=80, gate={"model": "openai/gpt-4o", "prompt": "v1"}
    )
    assert validate(ok) == ([], [])
    bad = _exact_match_config(
        quality_threshold=80, gate={"model": "x/y", "prompt": ["v1"]}
    )
    errors, _ = validate(bad)
    assert "gate.model 'x/y' is not one of the config's models" in errors
    assert "gate.prompt ['v1'] is not one of the config's prompts" in errors
    errors, _ = validate(_exact_match_config(quality_threshold=80, gate={"modle": "x"}))
    assert errors == ["gate: unknown key 'modle' — did you mean 'model'?"]
    errors, _ = validate(_exact_match_config(gate="openai/gpt-4o"))
    assert any("'gate' must be a mapping" in e for e in errors)


def test_gate_without_a_threshold_warns():
    _, warnings = validate(_exact_match_config(gate={"prompt": "v1"}))
    assert "gate has no effect without a top-level quality_threshold" in warnings


def test_unknown_keys_in_weighted_variables_are_warnings():
    config = _weighted_config()
    config["evaluation"]["variables"][0]["wieght"] = 1
    _, warnings = validate(config)
    assert (
        "evaluation.variables[0]: unknown key 'wieght' — did you mean 'weight'?"
        in warnings
    )


def test_every_key_in_the_reference_config_table_is_known():
    import re
    from pathlib import Path

    from evalblink.validator import KNOWN_KEYS

    ref = (Path(__file__).resolve().parent.parent / "docs" / "reference.md").read_text()
    table = ref[
        ref.index("## Configuration reference") : ref.index(
            "## Test cases from a CSV or JSONL file"
        )
    ]
    documented = re.findall(r"^\| `([^`]+)`", table, flags=re.MULTILINE)
    assert len(documented) > 15, "the config table moved — update this test"
    for key in documented:
        *parents, leaf = key.replace("[]", "").split(".")
        section = {
            (): "",
            ("inference",): "inference",
            ("evaluation",): "evaluation",
            ("judge",): "judge",
            ("evaluation", "variables"): "evaluation.variables[]",
            ("prompts",): "prompts[]",
            ("test_cases",): "test_cases[]",
            ("gate",): "gate",
            ("advanced_reco",): "advanced_reco",
        }[tuple(parents)]
        assert leaf in KNOWN_KEYS[section], key


# ── contains / not_contains / regex ───────────────────────────────────────────


def _text_check_config(evaluation, expected):
    case = {"id": "tc_001", "evaluation": evaluation}
    if expected is not ...:
        case["expected_output"] = expected
    return _exact_match_config(test_cases=[case])


@pytest.mark.parametrize(
    "evaluation, expected",
    [
        ("contains", "30 days"),
        ("contains", ["refund", "30 days"]),
        ("not_contains", "guarantee"),
        ("not_contains", ["as an AI", "I cannot"]),
        ("regex", r"(?i)^ORD-\d{5}$"),
    ],
)
def test_text_checks_accept_their_expected_output(evaluation, expected):
    assert validate(_text_check_config(evaluation, expected)) == ([], [])


@pytest.mark.parametrize(
    "evaluation, expected, message",
    [
        ("contains", ..., "contains requires 'expected_output'"),
        ("not_contains", "", "it would match every reply"),
        ("contains", [], "non-empty list of non-empty strings"),
        ("contains", ["ok", ""], "non-empty list of non-empty strings"),
        ("not_contains", ["ok", 3], "non-empty list of non-empty strings"),
        ("contains", 30, "contains expected_output must be a string"),
        ("regex", ["a", "b"], "regex expected_output must be a string"),
        ("regex", "ORD-(\\d+", "not a valid regular expression"),
        ("regex", "", "it would match every reply"),
        ("contains", "   ", "it would match every reply"),
        ("contains", ["ok", "  "], "non-empty list of non-empty strings"),
        ("not_contains", "\u200b\u00ad", "it would match every reply"),  # invisible
        ("contains", ["ok", "\u200b"], "non-empty list of non-empty strings"),
        ("regex", "a{4294967296}", "not a valid regular expression"),  # Overflow
        ("regex", "(" * 2000 + ")" * 2000, "not a valid regular expression"),
        ("exact_match", ["a"], "exact_match expected_output must be a string"),
    ],
)
def test_text_checks_reject_a_bad_expected_output(evaluation, expected, message):
    errors, _ = validate(_text_check_config(evaluation, expected))
    assert any(message in e for e in errors), errors


@pytest.mark.parametrize(
    "pattern", ["bill\n", "^bill$\n", "bill \t\n", "\\bbill\n\n", "bill\r\n"]
)
def test_a_regex_ending_in_a_newline_is_warned_about(pattern):
    # A YAML `|` / `>` block keeps its final newline: the pattern, used as
    # written, then needs it in the reply, whose own end is stripped.
    errors, warnings = validate(_text_check_config("regex", pattern))
    assert errors == []
    [warning] = warnings
    assert "regex expected_output ends with a newline" in warning
    assert "the reply must hold that newline" in warning
    assert "remove the final newline (in YAML, write |- or >-" in warning
    assert "quote" not in warning


@pytest.mark.parametrize(
    "pattern, reply",
    [("Total: ", "Total: 42"), ("Total:\\ ", "Total: 42"), ("bill\t", "bill\tx")],
)
def test_a_regex_ending_in_a_space_is_not_warned_about(pattern, reply):
    # A trailing space or tab is usually meant ("Total: "): it can match.
    errors, warnings = validate(_text_check_config("regex", pattern))
    assert errors == []
    assert warnings == []
    assert regex(reply, pattern)


@pytest.mark.parametrize(
    "pattern",
    ["^bill$  ", "bill$\t", "bill\\Z ", "(?m)^bill$ ", "bill\\\\$ "],
)
def test_a_regex_with_whitespace_after_its_end_anchor_is_warned_about(pattern):
    # `^bill$  ` from a `|-` block line or a CSV cell an editor left spaces
    # in: nothing can follow the end of the stripped reply, so it never matches.
    errors, warnings = validate(_text_check_config("regex", pattern))
    assert errors == []
    [warning] = warnings
    assert "whitespace after its end anchor" in warning
    assert "can never match" in warning
    assert not regex("bill", pattern) and not regex("bill  ", pattern)
    assert not regex("bill\\", pattern)


@pytest.mark.parametrize(
    "pattern, reply",
    [("Total: \\$ ", "Total: $ 5"), ("(?x)^bill$  ", "bill"), ("^\\\\\\$ ", "\\$ x")],
)
def test_a_regex_with_an_escaped_dollar_or_x_before_a_space_is_not_warned(
    pattern, reply
):
    # An escaped `\$` is a literal dollar, and (?x) ignores the space.
    errors, warnings = validate(_text_check_config("regex", pattern))
    assert errors == []
    assert warnings == []
    assert regex(reply, pattern)


@pytest.mark.parametrize(
    "pattern, reply",
    [
        ("(?x)\nbill  # x\n", "the bill"),
        (
            "(?x)\n^\\(?\\d{3}\\)?   # area code\n[-.\\s]?\\d{3}[-.\\s]?\\d{4}$\n",
            "(555) 123-4567",
        ),
        ("(?x) ^ \\d{3} - \\d{4} $\n", "123-4567"),  # a `>` block
        ("(?ix)BILL\n", "the bill"),
    ],
)
def test_a_verbose_regex_ending_in_whitespace_is_not_warned_about(pattern, reply):
    # (?x) ignores whitespace in the pattern, so a `|` block's final newline
    # is harmless: the natural way to write a commented multi-line regex.
    errors, warnings = validate(_text_check_config("regex", pattern))
    assert errors == []
    assert warnings == []
    assert regex(reply, pattern)


@pytest.mark.parametrize(
    "model, message",
    [
        # No close match: a full stop ends the sentence before "Built in:".
        ("zzz:gpt-oss-20b", "unknown provider 'zzz'. Built in: anthropic, llamacpp,"),
        (
            "olama:llama3",
            "unknown provider 'olama' — did you mean 'ollama:'? Built in:",
        ),
    ],
)
def test_unknown_provider_message_is_punctuated(model, message):
    errors, _ = validate(_exact_match_config(models=[model]))
    assert any(message in e for e in errors), errors


# ── settings that are valid but can't be meant, or do nothing ─────────────────


@pytest.mark.parametrize(
    ("threshold", "percent"), [(0.8, "80"), (0.07, "7"), (1, "100")]
)
def test_a_gate_written_as_a_fraction_warns(threshold, percent):
    errors, warnings = validate(_exact_match_config(quality_threshold=threshold))
    assert errors == []
    (warning,) = warnings
    assert warning.startswith("quality_threshold (the CI gate) is a percentage")
    assert warning.endswith(f"write {percent} for {percent} %")


@pytest.mark.parametrize("threshold", [0, 1.5, 80, 100, None])
def test_a_gate_in_percent_does_not_warn(threshold):
    assert validate(_exact_match_config(quality_threshold=threshold)) == ([], [])


def test_a_case_threshold_is_a_fraction_and_does_not_warn():
    assert validate(_weighted_config()) == ([], [])


def test_evaluation_settings_no_case_uses_warn():
    config = _exact_match_config(
        evaluation={"judge_model": "a/b", "judge_threshold": 70, "judge_max_tokens": 9}
    )
    assert validate(config) == (
        [],
        [
            (
                "evaluation: judge_threshold, judge_max_tokens unused — no test case"
                " uses llm_judge"
            )
        ],
    )


def test_a_gate_put_under_evaluation_says_where_it_goes():
    _, warnings = validate(_exact_match_config(evaluation={"quality_threshold": 80}))
    assert warnings == [
        (
            "evaluation: quality_threshold unused — no test case uses weighted_match"
            " (the CI gate is the top-level quality_threshold, from 0 to 100)"
        )
    ]


def test_case_fields_the_mode_does_not_read_warn_once_per_field():
    cases = [
        {
            "id": f"c{i}",
            "evaluation": "exact_match",
            "expected_output": "x",
            "criteria": "polite",
            "reference": "",
        }
        for i in range(5)
    ]
    errors, warnings = validate(_exact_match_config(test_cases=cases))
    assert errors == []
    assert warnings == [
        "test_cases['c0', 'c1', 'c2' and 2 more]: exact_match doesn't read 'criteria'"
    ]


def test_an_expected_output_the_judge_never_sees_warns():
    config = _llm_judge_config()
    config["test_cases"][0]["expected_output"] = "The ideal summary"
    _, warnings = validate(config)
    assert warnings == [
        (
            "test_cases['tc_001']: llm_judge doesn't read 'expected_output' — put the"
            " ideal answer in 'reference'"
        )
    ]


@pytest.mark.parametrize("mode", ["llm_jugde", None, ["llm_judge"]])
def test_a_case_without_a_valid_mode_gets_no_unused_warning(mode):
    config = _llm_judge_config()
    config["test_cases"][0]["evaluation"] = mode
    config["test_cases"] += _exact_match_config()["test_cases"]
    config["test_cases"][1]["id"] = "other"
    errors, warnings = validate(config)
    assert len(errors) == 1 and warnings == []


@pytest.mark.parametrize("field", ["criteria", "reference", "scorer"])
def test_a_field_exact_match_does_not_read_warns(field):
    config = _exact_match_config()
    config["test_cases"][0][field] = "x"
    assert validate(config) == (
        [],
        [f"test_cases['tc_001']: exact_match doesn't read '{field}'"],
    )


def test_a_python_scorer_gets_the_whole_case(tmp_path):
    (tmp_path / "s.py").write_text("def ok(response, case):\n    return True\n")
    case = {
        "id": "a",
        "evaluation": "python",
        "scorer": "s.py:ok",
        "criteria": "x",
        "reference": "y",
        "expected_output": "z",
    }
    config = _exact_match_config(test_cases=[case], _base_dir=str(tmp_path))
    assert validate(config) == ([], [])


def test_weights_without_a_weighted_case_warn():
    config = _exact_match_config(evaluation={"variables": [{"name": "percent"}]})
    assert validate(config) == (
        [],
        ["evaluation: variables unused — no test case uses weighted_match"],
    )


def test_weights_that_cannot_be_meant_warn():
    config = _weighted_config()
    config["evaluation"]["variables"] = [
        {"name": "use_case", "weight": 50, "tolerance": 0.1},
        {"name": "percent", "weight": 25, "tolerance": 0.1},
        {"name": "order", "weight": -25},
        {"name": "sentiment", "weight": 1},
    ]
    errors, warnings = validate(config)
    assert errors == []
    text = "\n".join(warnings)
    assert len(warnings) == 4
    assert "never scored: sentiment" in text
    assert "'use_case': tolerance has no effect" in text
    assert "the weight of order is negative" in text
    assert "the weights sum to 50, not 1" in text


def _with_weights(*weights, tolerance=None):
    config = _weighted_config()
    names = ("use_case", "percent", "order")
    config["evaluation"]["variables"] = [
        {"name": n, "weight": w} for n, w in zip(names, weights, strict=True)
    ]
    if tolerance is not None:
        for variable in config["evaluation"]["variables"]:
            variable["tolerance"] = tolerance
    return config


@pytest.mark.parametrize(
    "weights", [(0.33,) * 3, (0.34,) * 3, (0.33, 0.33, 0.32), (1, 0, 0)]
)
def test_rounded_weights_do_not_warn(weights):
    assert validate(_with_weights(*weights)) == ([], [])


@pytest.mark.parametrize(
    ("weights", "total"), [((0.3,) * 3, "0.9"), ((10**308,) * 3, "inf")]
)
def test_weights_that_do_not_sum_to_one_warn(weights, total):
    errors, (warning,) = validate(_with_weights(*weights))
    assert errors == []
    assert f"the weights sum to {total}, not 1" in warning


def test_only_a_nonzero_tolerance_warns_and_only_off_percent():
    assert validate(_with_weights(0.5, 0.25, 0.25, tolerance=0)) == ([], [])
    _, warnings = validate(_with_weights(0.5, 0.25, 0.25, tolerance=0.1))
    assert [w.split(":")[0] for w in warnings] == [
        "evaluation.variables 'use_case'",
        "evaluation.variables 'order'",
    ]


def test_an_empty_inference_value_means_the_default(monkeypatch):
    from evalblink import estimate, reco, reporter, runner

    config = _exact_match_config(inference={"temperature": None, "max_tokens": None})
    assert validate(config) == ([], [])
    absent = _exact_match_config(inference={})
    assert estimate.estimate(config, {}) == estimate.estimate(absent, {})
    advisor = reco.settings(config)
    assert reco.estimate_tokens(config, advisor) == reco.estimate_tokens(
        absent, advisor
    )
    record = reporter._build_data(config, [], "t")
    assert (record["temperature"], record["max_tokens"]) == (0, 100)

    sent = []

    def request(client, prompt, model, temperature, max_tokens, *args, **kwargs):
        sent.append((temperature, max_tokens))
        raise RuntimeError("stop")

    monkeypatch.setattr(runner, "openrouter_request", request)
    runner.run(config, use_cache=False)
    assert sent == [(0, 100)]


@pytest.mark.parametrize(
    "inference, top",
    [
        ({"max_tokens": "400"}, {}),
        ({"max_token": 400}, {}),
        ({}, {"max_tokens": 400}),
        ({}, {"max_token": 400}),
        ({}, {"inferance": {"max_tokens": 400}}),
        ({"extra_body": {"max_tokens": 400}}, {}),
    ],
)
def test_a_wrong_budget_gets_its_error_only(inference, top):
    errors, warnings = validate(_llm_judge_config(inference=inference, **top))
    assert any("max_token" in e or "inferance" in e for e in errors)
    assert not any("too low" in w for w in warnings)


@pytest.mark.parametrize(
    "inference",
    [{}, {"max_tokens": None}, {"max_tokens": 50}, {"_max_tokens": 400}],
)
def test_a_low_budget_for_a_judged_answer_is_still_a_warning(inference):
    errors, warnings = validate(_llm_judge_config(inference=inference))
    assert not errors and any("too low for llm_judge" in w for w in warnings)


@pytest.mark.parametrize(
    "mode, expected, advice",
    [
        ("exact_match", ["billing", "bug"], "use regex ('^(billing|bug)$')"),
        ("exact_match", {"label": "bug"}, "for JSON json_match"),
        ("regex", ["a", "b"], "it takes one pattern"),
        ("contains", {"a": "b"}, "give a string, or a list of strings"),
        ("exact_match", True, "quote it in the YAML"),
    ],
)
def test_the_advice_fits_the_wrong_expected_output(mode, expected, advice):
    case = {"id": "a", "evaluation": mode, "expected_output": expected}
    [error] = validate(_exact_match_config(test_cases=[case]))[0]
    assert advice in error
    assert ("quote it" in error) is (expected is True)
