"""`evalblink init`: a few questions, then a commented starter that validates and
runs, plus the next steps for the chosen connection."""

from __future__ import annotations

import itertools
import json
import os
import subprocess
from collections import deque

import httpx
import pytest
import yaml
from rich.text import Text

from evalblink import main, starter
from evalblink.evaluator import load_scorer
from evalblink.validator import validate

FREE = {"prompt": 0.0, "completion": 0.0, "context_length": 32768}
CATALOG = {
    starter.DEFAULT_MODEL: FREE,
    starter.JUDGE_MODEL: FREE,
    "a/b": {"prompt": 1e-6, "completion": 1e-6, "context_length": 8000},
}
# name, connection, models, checks (Enter = defaults); the reco question is a confirm.
DEFAULTS = ["", "", "", ""]


def _scripted(answers):
    """A ``Prompt``/``Confirm`` stand-in that, like Rich, returns the default
    for an empty answer."""

    class Scripted:
        @classmethod
        def ask(cls, question, **kwargs):
            Text.from_markup(question)  # Rich renders the question as markup
            answer = answers.popleft()
            if answer == "" and "default" in kwargs:
                return kwargs["default"]
            return answer

    return Scripted


@pytest.fixture(autouse=True)
def _no_key(monkeypatch):
    for name in ("OPENROUTER_API_KEY", "GATEWAY_URL", "GATEWAY_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def _init(
    monkeypatch,
    argv,
    prompts=(),
    confirms=(),
    catalog=CATALOG,
    local=(True, ["qwen3:8b", "llama3.2:latest"]),
):
    def fetch(client, use_cache=True):
        if isinstance(catalog, Exception):
            raise catalog
        return catalog

    probed = []

    def local_models(server):
        probed.append(server)
        return local

    monkeypatch.setattr(main.openrouter, "fetch_models", fetch)
    monkeypatch.setattr(main, "_local_models", local_models)
    prompts, confirms = deque(prompts), deque(confirms)
    monkeypatch.setattr(main, "Prompt", _scripted(prompts))
    monkeypatch.setattr(main, "Confirm", _scripted(confirms))
    with pytest.raises(SystemExit) as exc:
        main.main(["init", *argv])
    assert not prompts and not confirms, "unused scripted answers"
    return exc.value.code


def _load(path):
    config = main.load_config(str(path))
    assert validate(config) == ([], [])
    return config


def _meant_to_fail(config):
    return [tc["id"] for tc in config["test_cases"] if starter.FAIL_TAG in tc["tags"]]


def _ambiguous(config):
    return [
        tc["id"] for tc in config["test_cases"] if starter.AMBIGUOUS_TAG in tc["tags"]
    ]


# ── The default path ──────────────────────────────────────────────────────────


def test_enter_at_every_question_writes_a_valid_openrouter_starter(
    monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    assert _init(monkeypatch, [], prompts=DEFAULTS, confirms=[""]) == 0
    config = _load(tmp_path / "benchmarks" / "my-benchmark.yaml")
    assert config["name"] == "My benchmark"
    assert config["models"] == [starter.DEFAULT_MODEL]
    assert "providers" not in config
    assert config["inference"] == {"temperature": 0, "max_tokens": 2048}
    assert config["concurrency"] == 2  # free models rate-limit parallel bursts
    assert {tc["evaluation"] for tc in config["test_cases"]} == {"exact_match"}
    assert len(config["test_cases"]) == 8
    assert _meant_to_fail(config) == ["em_unknown_label"]
    assert _ambiguous(config) == [
        "em_ambiguous_delivery_fee",
        "em_ambiguous_tracking_page",
    ]
    # Two prompts to compare: v2 is v1 plus definitions, on the same variables.
    v1, v2 = config["prompts"]
    assert (v1["id"], v2["id"]) == ("v1", "v2")
    assert v1["template"] == v2["template"]
    assert v1["system"] == starter.SYSTEM
    assert v2["system"].startswith(v1["system"] + "\n\nDefinitions and rules:\n- ")
    assert "billing = money" in v2["system"]
    assert config["advanced_reco"] == {"model": starter.JUDGE_MODEL, "auto": False}


def test_yes_asks_nothing_and_never_overwrites(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert _init(monkeypatch, ["--yes"]) == 0  # no scripted answers: none asked
    path = tmp_path / "benchmarks" / "my-benchmark.yaml"
    assert _load(path)["models"] == [starter.DEFAULT_MODEL]
    path.write_text("mine")
    code = _init(monkeypatch, ["-y"])
    assert isinstance(code, str) and "already exists" in code
    assert path.read_text() == "mine"


def test_the_absolute_path_of_the_written_file_is_printed(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.chdir(tmp_path)
    assert _init(monkeypatch, ["--yes"]) == 0
    path = tmp_path / "benchmarks" / "my-benchmark.yaml"
    out = capsys.readouterr().out
    assert f"Created {path}\n" in out
    assert (
        "8 example test cases: 5 clear, 2 ambiguous (tagged ambiguous), 1 meant to"
        " fail (tagged meant_to_fail)."
    ) in out
    assert "2 prompts to compare: v1 (short) and v2" in out


def _fake_completions(monkeypatch, content="billing"):
    """Every completion call answers ``content``; returns the calls made."""
    calls = []

    def post(self, **kwargs):
        calls.append(kwargs)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "cost": 0.0},
            },
        )

    monkeypatch.setattr(httpx.Client, "post", post)
    return calls


def _run(argv):
    with pytest.raises(SystemExit) as exc:
        main.main(["run", *argv])
    return exc.value.code


def test_init_then_run_compares_two_prompts(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    assert _init(monkeypatch, ["--yes"]) == 0
    capsys.readouterr()
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    calls = _fake_completions(monkeypatch)
    assert _run(["--no-cache"]) == 0  # the only YAML in benchmarks/
    assert len(calls) == 16  # 1 model × 2 prompts × 8 cases
    [record] = (tmp_path / "results").glob("*.json")
    results = json.loads(record.read_text())["results"]
    assert [(r["model"], r["prompt_id"]) for r in results] == [
        (starter.DEFAULT_MODEL, "v1"),
        (starter.DEFAULT_MODEL, "v2"),
    ]
    out = capsys.readouterr().out
    note = "8 cases only show large differences. Aim for 50 or more before you decide."
    assert f"\n{note}\n" in out
    assert out.index("Results saved to") < out.index(note)


def test_the_small_sample_note_is_never_in_a_dry_run(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    assert _init(monkeypatch, ["--yes"]) == 0
    capsys.readouterr()
    monkeypatch.setattr(main.openrouter, "fetch_models", lambda *a, **k: CATALOG)
    assert _run(["--dry-run"]) == 0
    assert "only show large differences" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("ids", "note"),
    [
        (["a"], "1 case only shows large differences."),
        (["a", "b", "a"], "2 cases only show large differences."),  # repeats: once
        ([f"c{i}" for i in range(29)], "29 cases only show large differences."),
        ([f"c{i}" for i in range(30)], None),
        ([], None),
    ],
)
def test_the_small_sample_note_counts_distinct_test_cases(ids, note):
    results = [
        {"test_cases": [{"id": i} for i in ids]},
        {"test_cases": [{"id": i} for i in ids[:1]]},
    ]
    found = main._small_sample_note(results)
    if note is None:
        assert found is None
    else:
        assert found == f"{note} Aim for 50 or more before you decide."


# ── Checks ────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("1", ["exact_match"]),
        ("7, 1", ["exact_match", "llm_judge"]),  # CHECKS order, whatever the input
        ("regex,contains,regex", ["contains", "regex"]),
        ("3,JSON_MATCH, 8", ["not_contains", "json_match", "python"]),
    ],
)
def test_checks_by_number_or_name(answer, expected):
    assert main._check_names(answer) == expected


@pytest.mark.parametrize("answer", ["", " , ", "0", "9", "fuzzy", "1,x"])
def test_bad_checks_are_refused(answer):
    with pytest.raises(ValueError):
        main._check_names(answer)


def test_a_bad_checks_answer_is_asked_again(monkeypatch, tmp_path, capsys):
    out = tmp_path / "x.yaml"
    prompts = ["X", "", "", ",", "12", "2,3"]
    assert _init(monkeypatch, [str(out)], prompts, confirms=[""]) == 0
    config = _load(out)
    assert {tc["evaluation"] for tc in config["test_cases"]} == {
        "contains",
        "not_contains",
    }
    assert capsys.readouterr().out.count("Enter numbers from 1 to 8") == 2


@pytest.mark.parametrize("k", range(1, len(starter.CHECKS) + 1))
def test_eight_cases_two_ambiguous_one_to_fail_or_one_per_check(k):
    for checks in itertools.combinations(starter.CHECKS, k):
        cases = starter.cases(checks)
        assert len(cases) == max(starter.TOTAL_CASES, k) == 8
        assert [c["evaluation"] for c in cases] == sorted(
            (c["evaluation"] for c in cases), key=list(starter.CHECKS).index
        )
        assert {c["evaluation"] for c in cases} == set(checks)  # every check shown
        kinds = [c["tag"] for c in cases]
        assert kinds[-1] == starter.FAIL_TAG and kinds.count(starter.FAIL_TAG) == 1
        assert kinds.count(starter.AMBIGUOUS_TAG) == starter.AMBIGUOUS_CASES == 2
        assert len({c["id"] for c in cases}) == len(cases)
        for c in cases:
            # Every ambiguous or failing case says why, in its YAML comment.
            assert bool(c["why"]) == bool(c["tag"])
            assert starter.tags(c) == [c["evaluation"], *filter(None, [c["tag"]])]
        # Within a check: clear cases, then ambiguous ones, then the failing one.
        for check in checks:
            own = [c["tag"] for c in cases if c["evaluation"] == check]
            order = [None, starter.AMBIGUOUS_TAG, starter.FAIL_TAG]
            assert own == sorted(own, key=order.index)


def test_every_check_can_fill_the_starter_alone():
    for check, spec in starter.CHECKS.items():
        assert len(spec.passing) >= starter.TOTAL_CASES - starter.AMBIGUOUS_CASES - 1
        assert len(spec.ambiguous) == starter.AMBIGUOUS_CASES
        assert all(c["why"].startswith("Ambiguous: ") for c in spec.ambiguous)
        assert spec.failing["why"].startswith("Meant to fail: ")
        assert spec.rules, check  # v2 has something to add for every check


def test_v2_adds_each_rule_once_in_check_order():
    rules = starter.v2_rules(["json_schema", "exact_match"])
    assert rules == list(starter.CHECKS["json_schema"].rules)  # categories once
    system = starter.v2_system(["json_schema", "exact_match"])
    head = starter.SYSTEM + "\n\nDefinitions and rules:\n"
    assert system.startswith(head)
    # One list item per rule, wrapped under its dash.
    items = system.removeprefix(head).replace("\n  ", " ").split("\n")
    assert items == [f"- {rule}" for rule in rules]
    assert max(len(line) for line in system.split("\n")) <= 74


def test_v2_rules_about_replies_in_sentences_say_so():
    # v2 runs on every case, a label, number or JSON task included: a rule that
    # adds text to a reply is scoped to replies in sentences, and the order
    # number rule defers to the format the task asks for (rx_order_number).
    rules = starter.v2_rules(list(starter.CHECKS))
    adds = [r for r in rules if "30-day window, in digits" in r or "return it" in r]
    assert adds and all(r.startswith("When you answer in sentences") for r in adds)
    assert any("in the format the task asks for" in r for r in rules)
    assert not any("number only" in r for r in rules)


def test_the_init_help_describes_the_starter(capsys):
    with pytest.raises(SystemExit):
        main.build_parser().parse_args(["init", "-h"])
    help_text = " ".join(capsys.readouterr().out.split())
    assert "two prompts to compare" in help_text
    assert "eight example test cases" in help_text
    assert "four example" not in help_text


@pytest.mark.parametrize("connection", list(starter.CONNECTIONS))
def test_every_connection_and_set_of_checks_validates_clean(connection, tmp_path):
    models = {
        "openrouter": ["a/b", "c/d:free"],
        "local": ["ollama:qwen3:8b"],
        "gateway": ["gateway:gpt-4o-mini", "gateway:openai/gpt-oss"],
    }[connection]
    (tmp_path / "s.py").write_text(starter.SCORER)
    for k in range(1, len(starter.CHECKS) + 1):
        for checks in itertools.combinations(starter.CHECKS, k):
            for csv_file in (None, "cases.csv"):
                s = starter.Starter(
                    name="X",
                    connection=connection,
                    models=models,
                    checks=list(checks),
                    judge=models[0],
                    advisor=models[0],
                    auto_reco=k % 2 == 0,
                    server="ollama" if connection == "local" else None,
                    scorer_file="s.py" if "python" in checks else None,
                    csv_file=csv_file,
                )
                if csv_file:
                    (tmp_path / csv_file).write_text(starter.cases_csv(s))
                (tmp_path / "b.yaml").write_text(starter.render(s))
                config = _load(tmp_path / "b.yaml")
                assert len(config["test_cases"]) == max(8, k)
                v1, v2 = config["prompts"]
                assert v2["system"] == starter.v2_system(checks)
                assert v1["system"] == starter.SYSTEM


def test_the_csv_holds_the_same_cases_as_the_inline_starter(tmp_path):
    (tmp_path / "s.py").write_text(starter.SCORER)
    common = {
        "name": "X",
        "connection": "openrouter",
        "models": ["a/b"],
        "checks": list(starter.CHECKS),
        "judge": "a/b",
        "advisor": "a/b",
        "scorer_file": "s.py",
    }
    inline = starter.Starter(**common)
    in_csv = starter.Starter(**common, csv_file="c.csv")
    (tmp_path / "a.yaml").write_text(starter.render(inline))
    (tmp_path / "c.csv").write_text(starter.cases_csv(in_csv))
    (tmp_path / "b.yaml").write_text(starter.render(in_csv))
    assert (
        _load(tmp_path / "a.yaml")["test_cases"]
        == _load(tmp_path / "b.yaml")["test_cases"]
    )


def test_python_writes_its_scorer_next_to_the_yaml(monkeypatch, tmp_path, capsys):
    out = tmp_path / "evals" / "support.yaml"
    assert _init(monkeypatch, [str(out), "--yes", "--checks", "python"]) == 0
    scorer = tmp_path / "evals" / "support_scorers.py"
    assert scorer.read_text() == starter.SCORER
    config = _load(out)
    assert {tc["scorer"] for tc in config["test_cases"]} == {
        "support_scorers.py:short_reply"
    }
    stdout = capsys.readouterr().out
    assert (
        f"Created {scorer}\n" in stdout and "support_scorers.py, next to it" in stdout
    )


def test_the_starter_scorer_passes_short_replies_only(tmp_path):
    (tmp_path / "s.py").write_text(starter.SCORER)
    short_reply = load_scorer("s.py:short_reply", str(tmp_path))
    assert short_reply("Yes, you can.", {})["passed"] is True
    assert short_reply("x" * 201, {})["passed"] is False


def test_an_existing_scorer_is_never_overwritten_with_yes(monkeypatch, tmp_path):
    (tmp_path / "b_scorers.py").write_text("mine")
    code = _init(monkeypatch, [str(tmp_path / "b.yaml"), "-y", "--checks", "8"])
    assert isinstance(code, str) and "b_scorers.py already exists" in code
    assert not (tmp_path / "b.yaml").exists()


def test_llm_judge_on_openrouter_uses_the_free_judge(monkeypatch, tmp_path):
    out = tmp_path / "j.yaml"
    code = _init(
        monkeypatch, [str(out), "-y", "--checks", "llm_judge", "--models", "a/b"]
    )
    assert code == 0
    config = _load(out)
    assert config["evaluation"]["judge_model"] == starter.JUDGE_MODEL
    assert config["models"] == ["a/b"]


# ── OpenRouter ────────────────────────────────────────────────────────────────


def test_several_models_are_trimmed_deduplicated_and_checked(
    monkeypatch, tmp_path, capsys
):
    out = tmp_path / "judge.yaml"
    prompts = ["Support", "1", " a/b, typo/model ,a/b,", "7"]
    assert _init(monkeypatch, [str(out)], prompts, confirms=[True]) == 0
    config = _load(out)
    assert config["models"] == ["a/b", "typo/model"]
    assert config["advanced_reco"]["auto"] is True
    stdout = capsys.readouterr().out
    assert "typo/model is not in the OpenRouter catalog" in stdout
    assert "a/b is not" not in stdout


def test_invalid_answers_are_asked_again(monkeypatch, tmp_path, capsys):
    out = tmp_path / "x.yaml"
    prompts = ["   ", "X", "4", "nope", "openrouter", ",, ,", "a b", "a/b", ""]
    assert _init(monkeypatch, [str(out)], prompts, confirms=[""]) == 0
    assert _load(out)["models"] == ["a/b"]
    stdout = capsys.readouterr().out
    assert stdout.count("A name is required.") == 1
    assert stdout.count("Pick a number from 1 to 3.") == 2
    assert stdout.count("Enter one or more model IDs") == 2


@pytest.mark.parametrize(
    "failure", [RuntimeError("down"), httpx.ConnectError("offline")]
)
def test_catalog_down_falls_back_to_the_default_model(
    monkeypatch, tmp_path, capsys, failure
):
    out = tmp_path / "x.yaml"
    code = _init(monkeypatch, [str(out)], DEFAULTS, [""], catalog=failure)
    assert code == 0
    assert _load(out)["models"] == [starter.DEFAULT_MODEL]
    stdout = capsys.readouterr().out
    assert "Could not fetch the OpenRouter model catalog" in stdout
    assert "not in the OpenRouter catalog" not in stdout


def test_retired_default_is_replaced_by_a_free_suggestion(
    monkeypatch, tmp_path, capsys
):
    catalog = {
        "a/audio-model": {**FREE, "text": False},  # outputs audio: never suggested
        "a/paid": CATALOG["a/b"],  # never suggested
        **{f"z/text-{i}:free": FREE for i in range(6)},
    }
    out = tmp_path / "x.yaml"
    assert _init(monkeypatch, [str(out)], DEFAULTS, [""], catalog=catalog) == 0
    assert _load(out)["models"] == ["z/text-0:free"]
    stdout = capsys.readouterr().out
    assert "a/paid" not in stdout
    assert "z/text-4:free" in stdout and "z/text-5:free" not in stdout  # top five
    assert "a/audio-model" not in stdout


def test_the_small_paid_model_is_suggested_not_preselected(
    monkeypatch, tmp_path, capsys
):
    catalog = {**CATALOG, starter.PAID_MODEL: {"prompt": 3e-8, "completion": 1.3e-7}}
    out = tmp_path / "x.yaml"
    assert _init(monkeypatch, [str(out)], DEFAULTS, [""], catalog=catalog) == 0
    assert _load(out)["models"] == [starter.DEFAULT_MODEL]
    stdout = capsys.readouterr().out
    assert f"rate limits:\n  {starter.PAID_MODEL} ($0.030 in / $0.130 out" in stdout


def test_the_default_model_is_listed_first(monkeypatch, tmp_path, capsys):
    catalog = {"a/first-by-id:free": FREE, **CATALOG}
    out = tmp_path / "x.yaml"
    assert _init(monkeypatch, [str(out)], DEFAULTS, [""], catalog=catalog) == 0
    stdout = capsys.readouterr().out
    assert stdout.index(starter.DEFAULT_MODEL) < stdout.index("a/first-by-id:free")


def test_no_free_model_in_the_catalog_keeps_the_shipped_default(monkeypatch, tmp_path):
    out = tmp_path / "x.yaml"
    catalog = {"a/b": CATALOG["a/b"]}
    assert _init(monkeypatch, [str(out), "--yes"], catalog=catalog) == 0
    assert _load(out)["models"] == [starter.DEFAULT_MODEL]


def test_retired_judge_is_flagged(monkeypatch, tmp_path, capsys):
    out = tmp_path / "x.yaml"
    catalog = {starter.DEFAULT_MODEL: FREE}
    assert _init(monkeypatch, [str(out), "-y"], catalog=catalog) == 0
    stdout = capsys.readouterr().out
    assert f"{starter.JUDGE_MODEL} is not in the OpenRouter catalog" in stdout
    assert f"{starter.DEFAULT_MODEL} is not" not in stdout


def test_openrouter_next_steps_say_how_to_set_the_key(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    assert _init(monkeypatch, ["-y"]) == 0
    stdout = capsys.readouterr().out
    assert "OPENROUTER_API_KEY=<openrouter api key>" in stdout
    how = (
        "$env:OPENROUTER_API_KEY = "
        if os.name == "nt"
        else "export OPENROUTER_API_KEY="
    )
    assert how in stdout
    assert "https://openrouter.ai/keys" in stdout
    assert "evalblink run benchmarks/my-benchmark.yaml --dry-run" in stdout


def test_a_set_key_is_never_printed(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret-value")
    assert _init(monkeypatch, ["-y"]) == 0
    stdout = capsys.readouterr().out
    assert "OPENROUTER_API_KEY is set." in stdout
    assert "sk-or-secret-value" not in stdout


def test_an_unignored_env_file_is_flagged_in_a_git_repository(
    monkeypatch, tmp_path, capsys
):
    if subprocess.run(
        ["git", "--version"], capture_output=True, check=False
    ).returncode:
        pytest.skip("git is not installed")
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    assert _init(monkeypatch, ["-y"]) == 0
    assert ".env is not ignored by git" in capsys.readouterr().out
    (tmp_path / ".gitignore").write_text(".env\n")
    (tmp_path / "benchmarks" / "my-benchmark.yaml").unlink()
    assert _init(monkeypatch, ["-y"]) == 0
    assert ".env is not ignored" not in capsys.readouterr().out


# ── Local server ──────────────────────────────────────────────────────────────


def test_local_lists_the_server_models_and_prefixes_them(monkeypatch, tmp_path, capsys):
    out = tmp_path / "l.yaml"
    prompts = ["Local", "2", "", "qwen3:8b, ollama:llama3.2", "1,7"]
    assert _init(monkeypatch, [str(out)], prompts, confirms=[True]) == 0
    config = _load(out)
    assert config["models"] == ["ollama:qwen3:8b", "ollama:llama3.2"]
    assert config["evaluation"]["judge_model"] == "ollama:qwen3:8b"
    assert config["advanced_reco"] == {"model": "ollama:qwen3:8b", "auto": True}
    assert "providers" not in config  # a built-in server needs no block
    stdout = capsys.readouterr().out
    assert "ollama is running — models: qwen3:8b, llama3.2:latest" in stdout
    assert "Nothing to set up" in stdout and "examples/mixed.yaml" in stdout


def test_local_defaults_to_the_first_listed_model(monkeypatch, tmp_path):
    out = tmp_path / "l.yaml"
    code = _init(monkeypatch, [str(out), "-y", "--connection", "local"])
    assert code == 0
    assert _load(out)["models"] == ["ollama:qwen3:8b"]


def test_a_local_server_down_gets_start_and_pull_steps(monkeypatch, tmp_path, capsys):
    out = tmp_path / "l.yaml"
    argv = [str(out), "-y", "--connection", "local"]
    assert _init(monkeypatch, argv, local=(False, None)) == 0
    assert _load(out)["models"] == ["ollama:llama3.2"]
    stdout = capsys.readouterr().out
    assert "ollama doesn't answer" in stdout
    assert "Start ollama: ollama serve" in stdout
    assert "Get llama3.2: ollama pull llama3.2" in stdout


def test_a_model_the_server_lacks_gets_a_pull_step(monkeypatch, tmp_path, capsys):
    out = tmp_path / "l.yaml"
    argv = [str(out), "-y", "--connection", "local", "--models", "mistral,llama3.2"]
    assert _init(monkeypatch, argv) == 0
    stdout = capsys.readouterr().out
    assert "Get mistral: ollama pull mistral" in stdout
    assert "pull llama3.2" not in stdout  # listed as llama3.2:latest


def test_local_server_without_a_default_model_needs_models_with_yes(
    monkeypatch, tmp_path
):
    argv = [str(tmp_path / "l.yaml"), "-y", "--connection", "local", "--server", "vllm"]
    code = _init(monkeypatch, argv, local=(False, None))
    assert isinstance(code, str) and "needs --models" in code


# ── Company gateway ───────────────────────────────────────────────────────────


def test_gateway_with_a_url(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "g.yaml"
    prompts = ["Gw", "3", "ftp://x", "https://llm.example.com/v1/", "gpt-4o-mini", ""]
    assert _init(monkeypatch, [str(out)], prompts, confirms=[""]) == 0
    config = _load(out)
    assert config["providers"] == {
        "gateway": {
            "base_url": "https://llm.example.com/v1",
            "api_key_env": "GATEWAY_API_KEY",
        }
    }
    assert config["models"] == ["gateway:gpt-4o-mini"]
    stdout = capsys.readouterr().out
    assert "Enter an http:// or https:// base URL" in stdout
    assert "GATEWAY_API_KEY=<gateway api key>" in stdout
    assert "GATEWAY_URL=" not in stdout  # written in the file


def test_gateway_url_left_for_later_reads_the_environment(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "g.yaml"
    argv = [str(out), "-y", "--connection", "gateway", "--models", "m1,openai/m2"]
    assert _init(monkeypatch, argv) == 0
    raw = yaml.safe_load(out.read_text())
    assert raw["providers"]["gateway"]["base_url"] == "${GATEWAY_URL}"
    assert raw["models"] == ["gateway:m1", "gateway:openai/m2"]
    stdout = capsys.readouterr().out
    assert "GATEWAY_URL=<gateway url>" in stdout
    assert "GATEWAY_API_KEY=<gateway api key>" in stdout


def test_gateway_with_its_variables_set(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GATEWAY_URL", "https://llm.example.com/v1")
    monkeypatch.setenv("GATEWAY_API_KEY", "secret-gw-key")
    argv = ["-y", "--connection", "gateway", "--models", "m1"]
    assert _init(monkeypatch, argv) == 0
    stdout = capsys.readouterr().out
    assert "GATEWAY_URL and GATEWAY_API_KEY are set." in stdout
    assert "secret-gw-key" not in stdout


def test_gateway_needs_models_with_yes(monkeypatch, tmp_path):
    code = _init(
        monkeypatch, [str(tmp_path / "g.yaml"), "-y", "--connection", "gateway"]
    )
    assert isinstance(code, str) and "needs --models" in code


@pytest.mark.parametrize(
    "url", ["llm.example.com", "https://x/v1/chat/completions", "https://"]
)
def test_a_bad_gateway_url_option_is_refused(monkeypatch, tmp_path, url):
    argv = [str(tmp_path / "g.yaml"), "-y", "--connection", "gateway", "--url", url]
    code = _init(monkeypatch, [*argv, "--models", "m"])
    assert isinstance(code, str) and "--url must be" in code


# ── Paths, overwrites, input ──────────────────────────────────────────────────


@pytest.mark.parametrize("answer", [False, ""])  # "" = Enter: the default is no
def test_declined_overwrite_leaves_the_file(monkeypatch, tmp_path, answer):
    out = tmp_path / "x.yaml"
    out.write_text("mine")
    assert _init(monkeypatch, [str(out)], ["X", "", "", ""], ["", answer]) == 0
    assert out.read_text() == "mine"


def test_a_directory_is_refused_before_any_overwrite_question(monkeypatch, tmp_path):
    code = _init(monkeypatch, [str(tmp_path), "-y"])  # no confirm asked
    assert isinstance(code, str) and "is a directory" in code


def test_overwrite_prompt_escapes_markup_in_the_path(monkeypatch, tmp_path):
    (tmp_path / "[").mkdir()
    out = tmp_path / "[" / "x].yaml"  # the path contains "[/x]"
    out.write_text("old")
    assert _init(monkeypatch, [str(out)], ["X", "", "", ""], ["", True]) == 0
    assert _load(out)["name"] == "X"


# A name the file system refuses: Windows takes a lone surrogate, not a "|".
_BAD_NAME = "a|b.yaml" if os.name == "nt" else "\ud800.yaml"


@pytest.mark.parametrize("out", ["file/x.yaml", _BAD_NAME])
def test_unwritable_output_path_is_a_clean_error(monkeypatch, tmp_path, out):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "file").write_text("")  # a parent that is a file
    code = _init(monkeypatch, [out, "-y"])
    assert isinstance(code, str) and "Cannot write" in code


def test_eof_is_a_clean_exit(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(main.openrouter, "fetch_models", lambda c, use_cache: {})

    def eof(*a, **k):
        raise EOFError

    monkeypatch.setattr(main.Prompt, "ask", eof)
    with pytest.raises(SystemExit) as exc:
        main.main(["init"])
    assert "No input" in str(exc.value.code)


@pytest.mark.parametrize(
    "name",
    [
        "x",
        "yes",
        "123",
        "null",
        "~",
        "a: b # c",
        "- dash",
        "\"q\" 's'",
        "{x}",
        "{{ x }}",
        "[x]",
        "!tag",
        "@at",
        "%p",
        "é 日本 🙂",
        "x" * 300,
    ],
)
def test_starter_round_trips_any_name_and_validates_clean(name):
    models = ["a/b", "c/d:free"]
    s = starter.Starter(
        name=name,
        connection="openrouter",
        models=models,
        checks=["exact_match", "llm_judge"],
        judge="a/b",
        advisor="a/b",
    )
    config = yaml.safe_load(starter.render(s))
    assert config["name"] == name
    assert config["models"] == models
    assert validate(config) == ([], [])


# ── init --csv ────────────────────────────────────────────────────────────────


def test_csv_writes_the_cases_as_a_spreadsheet_next_to_the_yaml(
    monkeypatch, tmp_path, capsys
):
    out = tmp_path / "evals" / "support.yaml"
    argv = [str(out), "--csv", "-y", "--checks", "exact_match,json_match,python"]
    assert _init(monkeypatch, argv) == 0
    csv_file = tmp_path / "evals" / "support.csv"
    raw = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert raw["test_cases"] == {"file": "support.csv"}
    config = _load(out)
    assert [tc["evaluation"] for tc in config["test_cases"]] == [
        *["exact_match"] * 3,
        *["json_match"] * 3,
        *["python"] * 2,
    ]
    assert config["test_cases"][3]["expected_output"] == {
        "order_id": "4417",
        "issue": "damaged",
    }
    assert config["test_cases"][2]["tags"] == ["exact_match", "ambiguous"]
    assert config["test_cases"][-1]["tags"] == ["python", "meant_to_fail"]
    # The CSV has no comments: the YAML says why each odd case is there.
    text = " ".join(out.read_text(encoding="utf-8").split())
    for case in config["test_cases"][2], config["test_cases"][5]:
        assert "ambiguous" in case["tags"]
        assert f"# {case['id']} — Ambiguous: " in text
    assert "# py_detailed_policy — Meant to fail: " in text
    stdout = capsys.readouterr().out
    assert f"Created {csv_file}\n" in stdout and f"Created {out}\n" in stdout
    assert "Put your test cases in" in stdout


def test_csv_with_yes_never_overwrites_the_spreadsheet(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    csv_file = tmp_path / "benchmarks" / "my-benchmark.csv"
    csv_file.parent.mkdir()
    csv_file.write_text("mine")
    code = _init(monkeypatch, ["--yes", "--csv"])
    assert isinstance(code, str) and "my-benchmark.csv already exists" in code
    assert csv_file.read_text() == "mine"
    assert not (tmp_path / "benchmarks" / "my-benchmark.yaml").exists()


def test_csv_declined_overwrite_writes_nothing(monkeypatch, tmp_path):
    out = tmp_path / "x.yaml"
    (tmp_path / "x.csv").write_text("mine")
    code = _init(monkeypatch, [str(out), "--csv"], ["X", "", "", ""], ["", ""])
    assert code == 0
    assert (tmp_path / "x.csv").read_text() == "mine" and not out.exists()


@pytest.mark.parametrize("name", ["b.CSV", "b.Csv", "b.csv"])
def test_csv_refuses_a_csv_path_in_any_case(monkeypatch, tmp_path, name):
    # On macOS b.CSV and b.csv are one file: the YAML would overwrite the CSV.
    code = _init(monkeypatch, [str(tmp_path / name), "--csv", "--yes"])
    assert isinstance(code, str) and "pass a .yaml path" in code
    assert not list(tmp_path.iterdir())


def test_csv_never_overwrites_an_existing_yaml(monkeypatch, tmp_path):
    out = tmp_path / "b.yaml"
    out.write_text("mine")
    code = _init(monkeypatch, [str(out), "--csv", "--yes"])
    assert isinstance(code, str) and "b.yaml already exists" in code
    assert out.read_text() == "mine" and not (tmp_path / "b.csv").exists()


def test_csv_with_a_long_spaced_name_loads_back(monkeypatch, tmp_path):
    stem = " ".join(["word"] * 17)  # past PyYAML's default 80-column fold
    out = tmp_path / f"{stem}.yaml"
    assert _init(monkeypatch, [str(out), "--csv", "--yes", "--checks", "8"]) == 0
    assert len(_load(out)["test_cases"]) == 8


def test_csv_refuses_a_path_without_a_file_name(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    code = _init(monkeypatch, ["newdir/", "--csv", "--yes"])
    assert isinstance(code, str) and "has no file name" in code
    assert not list(tmp_path.iterdir())


def test_a_read_only_file_is_refused_before_anything_is_written(monkeypatch, tmp_path):
    out = tmp_path / "b.yaml"
    out.write_text("mine")
    out.chmod(0o444)
    if os.access(out, os.W_OK):  # root ignores file permissions
        pytest.skip("this user can write a read-only file")
    (tmp_path / "b.csv").write_text("my rows")
    # Not even asked to overwrite b.yaml: it can't be written.
    code = _init(monkeypatch, [str(out), "--csv"], ["X", "", "", ""], [""])
    assert isinstance(code, str) and "read-only" in code
    assert (tmp_path / "b.csv").read_text() == "my rows"


# ── Review fixes ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "argv",
    [
        ["--models", "a/b c"],
        ["--connection", "gateway", "--models", ","],
        ["--connection", "local", "--models", "a b"],
    ],
)
def test_a_malformed_models_option_is_a_one_line_error(monkeypatch, tmp_path, argv):
    code = _init(monkeypatch, [str(tmp_path / "x.yaml"), "-y", *argv])
    assert isinstance(code, str) and code.startswith("--models:")
    assert not (tmp_path / "x.yaml").exists()


@pytest.mark.parametrize("server", ["llamacpp", "ollama"])
def test_the_local_comment_promises_only_the_checks_run_makes(
    monkeypatch, tmp_path, server
):
    """llama.cpp serves whatever it loaded: `run` checks it is up, never the
    model names."""
    out = tmp_path / "x.yaml"
    argv = [str(out), "-y", "--server", server, "--models", "default"]
    assert _init(monkeypatch, argv) == 0
    text = out.read_text()
    checks_names = "checks the server is up and has them" in text
    assert checks_names == (server != "llamacpp")
    assert "checks the server is up" in text


def test_server_implies_a_local_connection(monkeypatch, tmp_path):
    out = tmp_path / "x.yaml"
    assert _init(monkeypatch, [str(out), "-y", "--server", "ollama"]) == 0
    assert _load(out)["models"] == ["ollama:qwen3:8b"]


def test_url_implies_a_gateway_connection(monkeypatch, tmp_path):
    out = tmp_path / "x.yaml"
    argv = [str(out), "-y", "--url", "https://llm.example.com/v1", "--models", "m"]
    assert _init(monkeypatch, argv) == 0
    assert (
        _load(out)["providers"]["gateway"]["base_url"] == "https://llm.example.com/v1"
    )


@pytest.mark.parametrize(
    "argv",
    [
        ["--connection", "gateway", "--server", "ollama", "--models", "m"],
        ["--connection", "local", "--url", "https://x/v1"],
        ["--connection", "openrouter", "--server", "ollama"],
    ],
)
def test_options_for_another_connection_are_refused(monkeypatch, tmp_path, argv):
    code = _init(monkeypatch, [str(tmp_path / "x.yaml"), "-y", *argv])
    assert isinstance(code, str) and "is for --connection" in code


def test_an_ollama_with_no_models_gets_a_pull_step(monkeypatch, tmp_path, capsys):
    argv = [str(tmp_path / "x.yaml"), "-y", "--connection", "local"]
    assert _init(monkeypatch, argv, local=(True, [])) == 0
    stdout = capsys.readouterr().out
    assert "Get llama3.2: ollama pull llama3.2" in stdout
    assert "Nothing to set up" not in stdout


def test_a_model_vllm_does_not_serve_is_named(monkeypatch, tmp_path, capsys):
    argv = [str(tmp_path / "x.yaml"), "-y", "--server", "vllm", "--models", "a/m"]
    assert _init(monkeypatch, argv, local=(True, ["other/model"])) == 0
    stdout = capsys.readouterr().out
    assert "vllm doesn't serve a/m" in stdout and "Nothing to set up" not in stdout


def test_ollama_names_match_in_any_case(monkeypatch, tmp_path, capsys):
    argv = [
        str(tmp_path / "x.yaml"),
        "-y",
        "--server",
        "ollama",
        "--models",
        "LLAMA3.2",
    ]
    assert _init(monkeypatch, argv) == 0
    stdout = capsys.readouterr().out
    assert "ollama pull" not in stdout and "Nothing to set up" in stdout


def test_an_embedding_model_is_never_the_default(monkeypatch, tmp_path):
    out = tmp_path / "x.yaml"
    listed = ["nomic-embed-text:latest", "qwen3:8b"]
    assert (
        _init(monkeypatch, [str(out), "-y", "--server", "ollama"], local=(True, listed))
        == 0
    )
    assert _load(out)["models"] == ["ollama:qwen3:8b"]


def test_prefixed_names_are_deduplicated(monkeypatch, tmp_path):
    out = tmp_path / "x.yaml"
    argv = [
        str(out),
        "-y",
        "--server",
        "ollama",
        "--models",
        "qwen3:8b,ollama:qwen3:8b",
    ]
    assert _init(monkeypatch, argv) == 0
    assert _load(out)["models"] == ["ollama:qwen3:8b"]


def test_a_gateway_url_with_credentials_is_refused():
    with pytest.raises(ValueError):
        main._gateway_url("https://user:pass@llm.example.com/v1")


def test_a_gateway_url_option_with_credentials_says_why(monkeypatch, tmp_path):
    url = "http://user:secretpw@x/v1"
    argv = [str(tmp_path / "g.yaml"), "-y", "--url", url, "--models", "m"]
    code = _init(monkeypatch, argv)
    assert code == (
        "--url can't hold a user:password: put the key in GATEWAY_API_KEY (in"
        " .env), or use ${VAR} in the provider's headers."
    )
    assert "secretpw" not in code
    assert not (tmp_path / "g.yaml").exists()


def test_an_answered_gateway_url_with_credentials_says_why(
    monkeypatch, tmp_path, capsys
):
    out = tmp_path / "g.yaml"
    answers = ["G", "3", "http://user:secretpw@x/v1", "https://x/v1", "m", "1"]
    assert _init(monkeypatch, [str(out)], answers, [False]) == 0
    shown = capsys.readouterr().out
    assert "A gateway URL can't hold a user:password: put the key in" in shown
    assert "GATEWAY_API_KEY" in shown and "without /chat/completions" not in shown
    assert "secretpw" not in shown
    assert _load(out)["providers"]["gateway"]["base_url"] == "https://x/v1"


def test_variables_in_a_gateway_url_are_in_the_next_steps(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.chdir(tmp_path)
    argv = ["-y", "--url", "https://${LLM_HOST}/v1", "--models", "m"]
    assert _init(monkeypatch, argv) == 0
    stdout = capsys.readouterr().out
    assert "LLM_HOST=<llm host>" in stdout and "GATEWAY_API_KEY=" in stdout
    assert "GATEWAY_URL=" not in stdout


def test_one_set_gateway_variable_reads_well(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GATEWAY_API_KEY", "dummy")
    argv = ["-y", "--url", "https://llm.example.com/v1", "--models", "m"]
    assert _init(monkeypatch, argv) == 0
    assert "GATEWAY_API_KEY is set." in capsys.readouterr().out


def test_a_path_with_a_space_is_quoted_in_the_commands(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    assert _init(monkeypatch, ["my evals/a b.yaml", "-y"]) == 0
    assert 'evalblink run "my evals/a b.yaml" --dry-run' in capsys.readouterr().out


def test_vendor_models_get_their_own_comment():
    def head(*models):
        text = starter._connection(
            starter.Starter(
                name="x",
                connection="openrouter",
                models=list(models),
                checks=["contains"],
            )
        )
        return text.split("models:")[0]

    vendor = head("openai:gpt-x")
    assert "OpenRouter" not in vendor
    assert "# openai:<model>: called at the vendor's own API, with its key." in vendor
    both = head("openai:gpt-x", "a/b", "anthropic:c")
    assert "# OpenRouter model IDs" in both
    assert "# openai:<model> and anthropic:<model>: called" in both
    assert "vendor's own API" not in head("a/b")
