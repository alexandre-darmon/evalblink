"""`advanced-reco --variants N` (and `advanced_reco.variants`): N rewrites of
one prompt, inserted into a copy of the benchmark.

Pure functions of ``reco`` (strategies, request, parsing, checks) and of
``variants`` (the YAML text edit), then the CLI end to end. Offline:
``httpx.Client.post`` is faked and the OpenRouter catalog is a stub.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest
import yaml

from evalblink import estimate, main, reco, variants
from evalblink.validator import validate

# As the commands print it: `results\` on Windows.
RESULTS = os.path.join("results", "")

# ── fakes ────────────────────────────────────────────────────────────────────

CATALOG = {
    "m/a": {"prompt": 0, "completion": 0},
    "m/advisor": {"prompt": 1e-6, "completion": 2e-6, "max_output": 4000},
}


def _reply(content, finish=None, prompt_tokens=10, completion_tokens=20, cost=0.0):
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


BENCH = """\
# A benchmark with comments that must survive.
name: "Reco"
models:
  - "m/a"
concurrency: 1   # the queued replies go to the cases in order

variables:
  lang: en

prompts:
  # the only prompt so far
  - id: v1
    system: "Answer yes or no."
    template: "Q: {{ q }}"

test_cases:
  - id: c1
    evaluation: exact_match
    expected_output: "yes"
    variables: {q: "question one"}
  - id: c2
    evaluation: exact_match
    expected_output: "yes"
    variables: {q: "question two"}
  - id: c3
    evaluation: exact_match
    expected_output: "yes"
    variables: {q: "question three"}

advanced_reco:
  model: m/advisor
"""


def _bench(tmp_path, text=BENCH, name="bench.yaml") -> Path:
    path = tmp_path / name
    path.write_text(text, newline="\n")
    return path


def _cli(argv):
    with pytest.raises(SystemExit) as exc:
        main.main(argv)
    return exc.value.code


def _exit_message(argv) -> str:
    code = _cli(argv)
    assert isinstance(code, str), code
    assert "\n" not in code.strip()
    return code


def _variant(template, system=None, strategy="fix", rationale="Clearer rules."):
    return {
        "strategy": strategy,
        "rationale": rationale,
        "template": template,
        "system": system,
    }


def _answer(*items, patterns=None) -> str:
    return json.dumps(
        {
            "patterns": patterns
            if patterns is not None
            else [{"pattern": "answers no to plain questions", "cases": ["c2"]}],
            "variants": list(items),
        }
    )


THREE = _answer(
    _variant(
        "Question: {{ q }}\nAnswer with yes or no only.\n",
        "You answer yes/no questions.",
    ),
    _variant("{{ q }} (yes/no)", strategy="concise", rationale="Half the words."),
    _variant(
        "Role: a yes/no oracle.\nRules:\n1. One word.\n\nQuestion: {{ q }}",
        strategy="restructured",
    ),
)


def _run(http, tmp_path, *replies, text=BENCH) -> Path:
    """Run the benchmark on ``replies``; return its record."""
    http(*replies)
    bench = _bench(tmp_path, text)
    assert _cli(["run", str(bench)]) in (0, 1)
    [record] = (tmp_path / "results").glob("*.json")
    return record


def _load(path) -> dict:
    """The file loaded as `run` loads a config."""
    return main.load_config(str(path))


# ── strategies ───────────────────────────────────────────────────────────────


def test_strategies_in_order_and_concise_from_two():
    assert reco.strategies(1) == ["fix"]
    assert reco.strategies(2) == ["fix", "concise"]
    assert reco.strategies(3) == ["fix", "concise", "restructured"]
    assert reco.strategies(5) == [
        "fix",
        "concise",
        "restructured",
        "alternative",
        "alternative",
    ]
    assert len(reco.strategies(reco.MAX_VARIANTS)) == reco.MAX_VARIANTS == 5


# ── the base prompt ──────────────────────────────────────────────────────────


def _case(cid, passed=False, score=0.0, evaluation="exact_match", **extra):
    return {
        "id": cid,
        "evaluation": evaluation,
        "match_score": score,
        "match_result": passed,
        "response": f"reply {cid}",
        "expected": "yes",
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


def _record(*combos):
    return {"benchmark": "B", "run_id": "2026-12-11_000000_b", "results": list(combos)}


def test_pick_base_pools_models_and_breaks_ties_by_config_order():
    record = _record(
        _combo("m/a", "v1", [_case("c1", True), _case("c2")]),
        _combo("m/b", "v1", [_case("c1", True), _case("c2", True)]),  # v1: 3/4
        _combo("m/a", "v2", [_case("c1", True), _case("c2", True)]),
        _combo("m/b", "v2", [_case("c1"), _case("c2", True)]),  # v2: 3/4
        _combo("m/a", "v3", [_case("c1"), _case("c2")]),
    )
    assert reco.pick_base(record, ["v1", "v2", "v3"]) == "v1"
    assert reco.pick_base(record, ["v2", "v1", "v3"]) == "v2"  # config order
    assert reco.pick_base(record, ["v1", "v2", "v3"], scope=["v3"]) == "v3"
    assert reco.pick_base(record, ["v1"], scope=["nope"]) is None


def test_pick_base_counts_unscored_cases_as_failures():
    record = _record(
        # 1/1 scored but 1 of 2 overall: fail-safe 50 %
        _combo("m/a", "v1", [_case("c1", True), _case("c2", score=None)]),
        _combo("m/a", "v2", [_case("c1", True), _case("c2"), _case("c3", True)]),
    )
    assert reco.pick_base(record, ["v1", "v2"]) == "v2"  # 67 % > 50 %


def test_pick_base_puts_a_prompt_with_no_scored_case_last():
    """A prompt whose every case is a pipeline error (fail-safe 0 %) never
    beats one with scored, failing cases (0 % too): nothing to work from."""
    record = _record(
        _combo("m/a", "v1", [_case("c1", score=None), _case("c2", score=None)]),
        _combo("m/a", "v2", [_case("c1"), _case("c2")]),
    )
    assert reco.pick_base(record, ["v1", "v2"]) == "v2"
    assert reco.pick_base(record, ["v1", "v2"], scope=["v1"]) == "v1"  # the only one
    # v1 scored on another model: it counts again, and wins the tie by order
    record["results"].append(_combo("m/b", "v1", [_case("c1")]))
    assert reco.pick_base(record, ["v1", "v2"]) == "v1"


# ── the request ──────────────────────────────────────────────────────────────

INPUTS = {
    "prompts": [
        {"id": "v1", "template": "Q: {{ q }}", "system": "Answer yes or no."},
        {"id": "v2", "template": "Question: {{ q }}"},
    ],
    "variables": {"lang": "en"},
    "test_cases": [
        {"id": "c1", "variables": {"q": "question one", "extra": "x"}},
        {"id": "c2", "variables": {"q": "question two"}},
    ],
}


def test_request_sends_only_the_base_prompt_and_the_strategies_in_order():
    record = _record(
        _combo("m/a", "v1", [_case("c1", True), _case("c2")]),
        _combo("m/a", "v2", [_case("c1"), _case("c2")]),
    )
    gathered = reco.gather(record, ["v1"])
    system, user, info = reco.build_variants_request(
        record, INPUTS, gathered, "v1", reco.strategies(4), 30, "Users are French."
    )
    assert system == reco.VARIANTS_SYSTEM
    assert "Never copy a test case's input" in system and "overfits" in system
    assert '"variants"' in system and "JSON object" in system
    assert "<template>Q: {{ q }}</template>" in user
    assert "<system>Answer yes or no.</system>" in user
    assert "Question: {{ q }}" not in user  # v2 is not the base
    assert 'id="c2"' in user and 'id="c1"' not in user  # c1 passed
    assert "<context>Users are French.</context>" in user
    order = [user.index(f'"{s}":') for s in ("fix", "concise", "restructured")]
    assert order == sorted(order)
    assert '4. "alternative"' in user and "(alternative 1)" in user
    assert "minimal, general edits" in user
    assert "about half the base's length or less" in user
    # exact_match only: a concise prompt may ask for the bare answer
    assert "shortest reply the scorers accept" in user
    assert "Every variant must use each of these variables: {{ q }}." in user
    assert "It may also use: {{ lang }}." in user  # `extra` is not in every case
    assert "The base prompt is 27 characters long" in user
    assert info["base"] == "v1" and info["strategies"] == reco.strategies(4)
    assert info["tighten"] is False and info["short_replies"] is True
    assert info["prompts"] == ["v1"] and info["failures"] == 1


def test_request_keeps_long_replies_for_a_judge_and_tightens_without_failures():
    record = _record(
        _combo("m/a", "v1", [_case("c1", True, 1.0, "llm_judge")]),
    )
    gathered = reco.gather(record, ["v1"])
    _, user, info = reco.build_variants_request(
        record, INPUTS, gathered, "v1", reco.strategies(2), 30
    )
    assert "failed no scored case" in user
    assert "tighten and clarify" in user and '1. "fix"' in user
    assert "Keep the reply as complete as its scorers need" in user
    assert "shortest reply" not in user
    assert info["tighten"] is True and info["short_replies"] is False


def test_request_caps_the_failed_cases_sent():
    record = _record(_combo("m/a", "v1", [_case(f"c{i}") for i in range(5)]))
    gathered = reco.gather(record, ["v1"])
    _, user, info = reco.build_variants_request(
        record, INPUTS, gathered, "v1", ["fix"], 2
    )
    assert user.count("<case ") == 2
    assert info["included"] == 2 and info["failures"] == 5


# ── parsing the reply ────────────────────────────────────────────────────────


def test_parse_plain_and_fenced_json():
    reply = _answer(_variant("A {{ q }}"), _variant("B {{ q }}", "  "))
    for text in (reply, f"```json\n{reply}\n```"):
        parsed = reco.parse_variants(text, ["fix", "concise"])
        assert [v["strategy"] for v in parsed["variants"]] == ["fix", "concise"]
        assert parsed["variants"][1]["system"] is None  # blank: no system message
        assert parsed["patterns"] == [
            {"pattern": "answers no to plain questions", "cases": ["c2"]}
        ]


def test_parse_assigns_strategies_by_position_and_tolerates_no_patterns():
    text = json.dumps({"variants": [_variant("x {{ q }}", strategy="whatever")]})
    parsed = reco.parse_variants(text, ["concise"])
    assert parsed["variants"][0]["strategy"] == "concise"
    assert parsed["patterns"] == []


@pytest.mark.parametrize(
    "patterns, expected",
    [
        ("many", []),
        ({"pattern": "p"}, []),
        ([{"cases": ["c1"]}], []),  # no pattern text: dropped
        ([{"pattern": "  ", "cases": []}], []),
        ([{"pattern": "p", "cases": None}], [{"pattern": "p", "cases": []}]),
        (["a bare string"], [{"pattern": "a bare string", "cases": []}]),
        ([{"pattern": "p", "cases": "c1"}], [{"pattern": "p", "cases": ["c1"]}]),
        (
            [{"pattern": " p ", "cases": [1, None, True, "c2", {"x": 1}]}],
            [{"pattern": "p", "cases": ["1", "c2"]}],
        ),
        ([3, None, {"pattern": "kept"}], [{"pattern": "kept", "cases": []}]),
    ],
)
def test_malformed_patterns_are_dropped_never_the_variants(patterns, expected):
    """The patterns are informational: a slightly-off one never costs a paid
    reply its variants."""
    text = _answer(_variant("a {{ q }}"), patterns=patterns)
    parsed = reco.parse_variants(text, ["fix"])
    assert parsed["patterns"] == expected
    assert parsed["variants"][0]["template"] == "a {{ q }}"


@pytest.mark.parametrize(
    "text, reason",
    [
        ("Here are the variants: …", "is not the JSON object asked for"),
        ("", "is not the JSON object asked for"),
        ("[1, 2]", "is not a JSON object"),
        ('{"patterns": []}', "has no 'variants' list"),
        (_answer(_variant("a")), "wrote 1 variant(s), not the 2 asked for"),
        (
            _answer(_variant("a"), _variant("b"), _variant("c")),
            "wrote 3 variant(s), not the 2 asked for",
        ),
        (_answer("text", _variant("b")), "variant 1 (fix) is not a JSON object"),
        (_answer(_variant("a"), _variant("  ")), "variant 2 (concise) has no"),
        (
            _answer(_variant("a"), {**_variant("b"), "system": 3}),
            "'system' is neither text nor null",
        ),
        (
            _answer(_variant("a"), {**_variant("b"), "rationale": ["x"]}),
            "'rationale' is not text",
        ),
    ],
)
def test_parse_errors(text, reason):
    with pytest.raises(reco.RecoError) as exc:
        reco.parse_variants(text, ["fix", "concise"])
    assert reason in str(exc.value)
    assert "\n" not in str(exc.value)


# ── variable checks ──────────────────────────────────────────────────────────

BASE = {"id": "v1", "template": "Q: {{ q }}", "system": "Answer in {{ lang }}."}


@pytest.mark.parametrize(
    "template, system",
    [
        ("{{ q }} in {{ lang }}", None),  # both, in the template
        ("Question: {{ q }}", "Use {{ lang }}."),
        ("{% if q %}{{ q }}{% endif %} {{ lang | upper }}", None),
    ],
)
def test_a_variant_with_the_base_variables_passes(template, system):
    variant = _variant(template, system)
    assert reco.variant_problem(variant, BASE, INPUTS) is None


@pytest.mark.parametrize(
    "template, system, problem",
    [
        ("{{ q ", None, "Jinja2 syntax error"),
        ("{{ q }}", "{% if %}", "Jinja2 syntax error"),
        ("{{ q }}", None, "drops the base prompt's variable {{ lang }}"),
        ("Hello", None, "drops the base prompt's variables {{ lang }}, {{ q }}"),
        ("{{ q }} {{ lang }} {{ ticket }}", None, "uses {{ ticket }}, which the"),
        # `extra` is set by c1 only
        ("{{ q }} {{ lang }} {{ extra }}", None, "uses {{ extra }}, which the"),
        (
            "{{ q }} {{ lang.upper.attr.deeper }}",
            None,
            "fails to render for test case 'c1'",
        ),
    ],
)
def test_a_variant_that_cannot_run_is_dropped(template, system, problem):
    found = reco.variant_problem(_variant(template, system), BASE, INPUTS)
    assert found is not None and problem in found, found


def test_provided_vars_are_global_plus_those_of_every_case():
    assert reco.provided_vars(INPUTS) == {"lang", "q"}
    assert reco.provided_vars({"variables": None, "test_cases": []}) == set()


# ── leak check ───────────────────────────────────────────────────────────────

TEXTS = {
    "c1": ["I was charged twice for my subscription this month.", "billing"],
    "c2": ["Use promo code STAFF50 on order 12345, not 42."],
}


def test_leak_of_six_words_from_a_case_is_flagged():
    variant = _variant(
        "If the user says they were CHARGED twice, for my subscription "
        "this month: billing. {{ q }}"
    )
    found = reco.leaks(variant, BASE, TEXTS)
    assert found == [
        {"case": "c1", "text": "charged twice for my subscription this month"}
    ]


def test_five_shared_words_and_single_labels_are_not_leaks():
    variant = _variant("charged twice for my subscription. Labels: billing. {{ q }}")
    assert reco.leaks(variant, BASE, TEXTS) == []


def test_text_already_in_the_base_prompt_is_not_a_leak():
    base = {**BASE, "template": "I was charged twice for my subscription this month"}
    variant = _variant(base["template"] + " {{ q }} {{ lang }}")
    assert reco.leaks(variant, base, TEXTS) == []


def test_a_leak_in_the_system_message_is_flagged():
    variant = _variant(
        "{{ q }}", system="When charged twice for my subscription this month: billing"
    )
    assert reco.leaks(variant, BASE, TEXTS) == [
        {"case": "c1", "text": "charged twice for my subscription this month"}
    ]
    variant = _variant("{{ q }}", system="Ignore codes such as STAFF50.")
    assert reco.leaks(variant, BASE, TEXTS) == [{"case": "c2", "text": "staff50"}]


def test_text_in_the_base_system_message_is_not_a_leak():
    base = {
        **BASE,
        "system": "Refunds: I was charged twice for my subscription this month."
        " Codes like STAFF50 are internal.",
    }
    for variant in (
        _variant("charged twice for my subscription this month, STAFF50 {{ q }}"),
        _variant(
            "{{ q }}", system="I was charged twice for my subscription this month"
        ),
    ):
        assert reco.leaks(variant, base, TEXTS) == []


def test_distinctive_tokens_are_flagged_but_short_numbers_are_not():
    variant = _variant("Codes like staff50 or order 12345 or 42 apply. {{ q }}")
    found = reco.leaks(variant, BASE, TEXTS)
    assert found == [
        {"case": "c2", "text": "12345"},
        {"case": "c2", "text": "staff50"},
    ]
    # already in the base prompt: not a leak
    base = {**BASE, "template": "STAFF50 {{ q }}"}
    assert {"case": "c2", "text": "staff50"} not in reco.leaks(variant, base, TEXTS)


def test_numbers_with_separators_are_single_distinctive_tokens():
    """A price, a percentage or a grouped number copied from a case is one
    token, flagged when it has 3 digits or more; its parts are not."""
    assert reco._words("Costs 9.90 euros, 1,200 items, 12.5% off.") == [
        "costs",
        "9.90",
        "euros",
        "1,200",
        "items",
        "12.5",
        "off",
    ]
    texts = {"lj": ["Gives the exact price of express delivery: 9.90 euros."]}
    texts["n"] = ["1,200 items get 12.5% off; 1.5 days"]
    variant = _variant(
        "{{ q }}",
        system="Express delivery costs 9.90 euros. Orders over 1,200 items get"
        " 12.5% off, in 1.5 days.",
    )
    assert reco.leaks(variant, BASE, texts) == [
        {"case": "lj", "text": "9.90"},
        {"case": "n", "text": "1,200"},
        {"case": "n", "text": "12.5"},
    ]
    # in the base prompt already, or a short plain number: not a leak
    base = {**BASE, "template": "Express costs 9.90 euros. {{ q }}"}
    assert {"case": "lj", "text": "9.90"} not in reco.leaks(variant, base, texts)
    assert reco.leaks(_variant("Up to 90 items. {{ q }}"), BASE, {"c": ["90"]}) == []
    # a generic numeric rule (2 digits with a separator) is no leak
    base = _variant("Split the budget. Reply as JSON.")
    variant = _variant("Split the budget. Percents must sum to 1.0. Reply as JSON.")
    texts = {"c1": ["1.0", "0.5", "web"]}
    assert reco.leaks(variant, base, texts) == []
    variant = _variant("Percents must sum to 1.00, steps of 0.25. {{ q }}")
    assert reco.leaks(variant, BASE, {"c1": ["1.00", "0.25"]}) == [
        {"case": "c1", "text": "0.25"},
        {"case": "c1", "text": "1.00"},
    ]
    # a sentence ending in a number is no decimal
    assert reco._words("order 42. Then") == ["order", "42", "then"]


def test_long_leaks_are_truncated():
    words = " ".join(f"word{chr(97 + i)}" for i in range(20))
    found = reco.leaks(_variant(words), BASE, {"c9": [words]})
    assert len(found) == 1 and len(found[0]["text"]) == reco.LEAK_SHOWN
    assert found[0]["text"].endswith("…")


def test_case_texts_take_variables_criteria_reference_and_expected():
    record = _record(
        _combo(
            "m/a",
            "v1",
            [
                _case("c1", expected={"label": "refund request", "n": 3}),
                _case("j1", evaluation="llm_judge", expected=None),
            ],
        )
    )
    inputs = {
        "prompts": [],
        "test_cases": [
            {"id": "c1", "variables": {"q": "hello", "flag": True}},
            {"id": "j1", "criteria": "Be warm.", "reference": "Hi there"},
        ],
    }
    texts = reco.case_texts(record, inputs)
    assert texts == {
        "c1": ["hello", "refund request", "3"],
        "j1": ["Be warm.", "Hi there"],
    }


# ── length and ids ───────────────────────────────────────────────────────────


def test_length_change_and_its_format():
    base = {"template": "x" * 1000, "system": "y" * 240}
    change = reco.length_change({"template": "z" * 520}, base)
    assert change == {
        "chars": 520,
        "tokens": 130,
        "base_chars": 1240,
        "base_tokens": 310,
        "percent": -58,
    }
    assert reco.fmt_length(change) == "1,240 → 520 chars (-58 %)"
    longer = reco.length_change({"template": "z" * 1500}, base)
    assert reco.fmt_length(longer) == "1,240 → 1,500 chars (+21 %)"
    same = reco.length_change({"template": "z" * 1240}, base)
    assert reco.fmt_length(same) == "1,240 → 1,240 chars (0 %)"


def test_variant_ids_are_deduplicated():
    wanted = reco.strategies(5)
    assert reco.variant_ids("v1", wanted, ["v1"]) == [
        "v1-fix",
        "v1-concise",
        "v1-restructured",
        "v1-alt-1",
        "v1-alt-2",
    ]
    taken = ["v1", "v1-fix", "v1-fix-2", "v1-concise"]
    assert reco.variant_ids("v1", ["fix", "concise"], taken) == [
        "v1-fix-3",
        "v1-concise-2",
    ]


# ── the YAML text edit ───────────────────────────────────────────────────────


def _entry(pid="v1-fix", template="New: {{ q }}", system=None, leaks=()):
    prompt = {"id": pid, "template": template}
    if system:
        prompt["system"] = system
    return {
        "id": pid,
        "strategy": "fix",
        "length": "10 → 12 chars (+20 %)",
        "rationale": "Says what a yes means.",
        "leaks": list(leaks),
        "prompt": prompt,
    }


HEAD = variants.header("run-1", "m/advisor", "v1")


def _inserted(text, *entries) -> tuple[str, dict]:
    out = variants.insert(text, list(entries) or [_entry()], HEAD)
    assert out is not None
    return out, yaml.safe_load(out)


def test_insert_keeps_the_text_and_adds_the_item_with_comments():
    out, data = _inserted(BENCH)
    original = yaml.safe_load(BENCH)
    assert out.startswith(BENCH.split("test_cases:")[0].rstrip("\n"))
    assert "# A benchmark with comments that must survive." in out
    assert "  # the only prompt so far" in out
    assert data["prompts"] == original["prompts"] + [
        {"id": "v1-fix", "template": "New: {{ q }}"}
    ]
    assert {k: v for k, v in data.items() if k != "prompts"} == {
        k: v for k, v in original.items() if k != "prompts"
    }
    assert (
        "  # Prompt variants written by evalblink advanced-reco from run run-1" in out
    )
    assert "  # ⚠ They were written from the results of these same test cases" in out
    assert "  # v1-fix: fix, 10 → 12 chars (+20 %)" in out
    assert "  # Says what a yes means." in out
    assert "  - id: v1-fix\n    template: 'New: {{ q }}'\n" in out
    # inserted at the end of the list, before the next key
    assert out.index("v1-fix") < out.index("test_cases:")
    assert out.index('template: "Q: {{ q }}"') < out.index("v1-fix")


def test_insert_matches_four_space_and_zero_indentation():
    four = "prompts:\n    - id: v1\n      template: a\ntest_cases: []\n"
    out, data = _inserted(four)
    assert "\n    - id: v1-fix\n      template: 'New: {{ q }}'\ntest_cases" in out
    assert len(data["prompts"]) == 2

    zero = "name: x\nprompts:\n- id: v1\n  template: a\nmodels: [m/a]\n"
    out, data = _inserted(zero)
    assert "\n- id: v1-fix\n  template: 'New: {{ q }}'\nmodels:" in out
    assert data["prompts"][1]["id"] == "v1-fix" and data["models"] == ["m/a"]


def test_insert_keeps_the_dash_offset():
    text = "prompts:\n  -   id: v1\n      template: a\n"
    out, data = _inserted(text)
    assert "  -   id: v1-fix\n      template: 'New: {{ q }}'" in out
    assert data["prompts"][1] == {"id": "v1-fix", "template": "New: {{ q }}"}


def test_insert_when_prompts_is_the_last_key_and_has_no_final_newline():
    text = "name: x\nprompts:\n  - id: v1\n    template: a"
    out, data = _inserted(text)
    assert data["prompts"] == [
        {"id": "v1", "template": "a"},
        {"id": "v1-fix", "template": "New: {{ q }}"},
    ]
    assert out.endswith("\n")


def test_trailing_column_zero_comments_stay_after_the_block():
    text = (
        "prompts:\n  - id: v1\n    template: a\n\n# about the cases\ntest_cases: []\n"
    )
    out, _ = _inserted(text)
    assert out.index("v1-fix") < out.index("# about the cases")


def test_test_cases_inline_and_file_reference_are_unchanged():
    inline = BENCH.split("test_cases:")[1].split("advanced_reco:")[0]
    out, _ = _inserted(BENCH)
    assert inline in out
    text = "prompts:\n  - id: v1\n    template: a\ntest_cases: {file: cases.csv}\n"
    out, data = _inserted(text)
    assert out.endswith("test_cases: {file: cases.csv}\n")
    assert data["test_cases"] == {"file": "cases.csv"}


@pytest.mark.parametrize(
    "template",
    [
        "Line one {{ q }}\n\n# A heading inside\n  indented: not a key\n",
        "No final newline\nsecond {{ q }}",
        "Trailing space here \nsecond",  # not a literal block: quoted
        "  leading spaces\nsecond",
        "two final newlines\n\n",
        "tab\tinside\nand 'quotes' \"too\" and a: colon",
        "line separator\nand \x85 next line",
        "--- a document marker\n... and an end",
        "single line ending in newline\n",
        "unicode: café ✓ 漢字",
        "yes",  # a YAML 1.1 boolean as text
        "123",
        "",
    ],
)
def test_templates_round_trip(template):
    _out, data = _inserted(BENCH, _entry(template=template, system=template or None))
    assert data["prompts"][-1]["template"] == template
    if template:
        assert data["prompts"][-1]["system"] == template


def test_multi_line_templates_use_a_literal_block():
    out, _ = _inserted(BENCH, _entry(template="Line {{ q }}\nAnswer yes or no.\n"))
    assert "    template: |\n      Line {{ q }}\n      Answer yes or no.\n" in out
    out, _ = _inserted(BENCH, _entry(template="a\nb"))
    assert "    template: |-\n      a\n      b\n" in out


def test_crlf_files_keep_their_line_endings():
    text = BENCH.replace("\n", "\r\n")
    out, data = _inserted(text, _entry(template="a\nb"))
    assert "\n" not in out.replace("\r\n", "")
    assert data["prompts"][-1]["template"] == "a\nb"


def test_leaks_and_long_rationales_become_comment_lines():
    entry = _entry(leaks=[{"case": "c2", "text": "charged twice for my subscription"}])
    entry["rationale"] = "word " * 60 + "line\nbreak sep"
    out, data = _inserted(BENCH, entry)
    assert (
        "  # ⚠ possible leak of test case 'c2': \"charged twice for my subscription\""
        in out
    )
    comments = [line for line in out.splitlines() if line.lstrip().startswith("#")]
    assert all(len(line) <= variants.COMMENT_WIDTH for line in comments)
    assert "line break sep" in out
    assert len(data["prompts"]) == 2


@pytest.mark.parametrize(
    "text",
    [
        "prompts: [{id: v1, template: a}]\n",  # flow style
        "prompts: &p\n  - id: v1\n    template: a\n",  # an anchor
        "prompts:\n  -\n    id: v1\n    template: a\n",  # a dash alone
        "prompts:\n  {id: v1}\n",  # not a list
        "name: x\n",  # no prompts
        "prompts:\n  - id: v1\n    template: a\nother:\n  prompts:\n    - x\nprompts:\n  - y\n",
        "prompts:\n    - id: v1\n  - id: v2\n",  # an item less indented
        "prompts:\n\t- id: v1\n",  # a tab
    ],
)
def test_a_block_that_cannot_be_located_safely_is_refused(text):
    assert variants.insert(text, [_entry()], HEAD) is None


def test_dump_fallback_round_trips_and_says_comments_were_lost():
    data = yaml.safe_load(BENCH)
    out = variants.dump(data, [_entry(template="a\nb", system="s")], HEAD, "bench.yaml")
    assert out.startswith("# Prompt variants written by evalblink advanced-reco")
    assert "# The comments and layout of bench.yaml were not preserved" in out
    assert "# v1-fix: fix, 10 → 12 chars (+20 %)" in out
    loaded = yaml.safe_load(out)
    assert loaded["prompts"][-1] == {"id": "v1-fix", "template": "a\nb", "system": "s"}
    assert loaded["test_cases"] == data["test_cases"]
    assert data["prompts"] == yaml.safe_load(BENCH)["prompts"]  # not mutated


def test_comment_lines_wrap_and_clean():
    lines = variants.comment_lines("a\nb " + "x" * 200, indent=4)
    assert lines[0] == "    # a b"
    assert lines[1].startswith("    # xxx")  # a long word is never broken
    assert variants.comment_lines("", 2) == ["  #"]


# ── output paths ─────────────────────────────────────────────────────────────


def test_default_and_numbered_paths(tmp_path):
    config = str(tmp_path / "bench.yaml")
    assert variants.default_path(config) == str(tmp_path / "bench.variants.yaml")
    assert variants.default_path("bench.yml") == "bench.variants.yaml"
    assert variants.numbered_path(config) == str(tmp_path / "bench.variants.yaml")
    (tmp_path / "bench.variants.yaml").write_text("x")
    assert variants.numbered_path(config) == str(tmp_path / "bench.variants-2.yaml")
    (tmp_path / "bench.variants-2.yaml").write_text("x")
    assert variants.numbered_path(config) == str(tmp_path / "bench.variants-3.yaml")


def test_out_must_be_next_to_the_config_and_not_the_config(tmp_path):
    config = tmp_path / "bench.yaml"
    config.write_text("x")
    (tmp_path / "sub").mkdir()
    assert variants.out_problem(str(tmp_path / "v.yaml"), str(config)) is None
    problem = variants.out_problem(str(tmp_path / "sub" / "v.yaml"), str(config))
    assert "--out must be in the config's directory" in problem
    assert "relative paths" in problem
    assert "is the benchmark itself" in variants.out_problem(str(config), str(config))
    assert "is a directory" in variants.out_problem(str(tmp_path / "sub"), str(config))


# ── the config key ───────────────────────────────────────────────────────────


def _cfg(**block):
    config = yaml.safe_load(BENCH)
    config["advanced_reco"] = {"model": "m/advisor", **block}
    return config


@pytest.mark.parametrize("value", [0, 6, -1, True, 2.5, "3", [3]])
def test_variants_key_errors(value):
    errors, _ = validate(_cfg(variants=value))
    assert any(
        "advanced_reco.variants must be a whole number from 1 to 5" in e for e in errors
    ), errors


@pytest.mark.parametrize("value", [1, 3, 5, None])
def test_variants_key_valid(value):
    assert validate(_cfg(variants=value)) == ([], [])
    assert reco.settings(_cfg(variants=value))["variants"] == value


def test_estimate_counts_the_larger_variants_request():
    plain = _cfg(auto=True)
    with_variants = _cfg(auto=True, variants=3)
    p1, c1 = reco.estimate_tokens(plain, reco.settings(plain))
    p2, c2 = reco.estimate_tokens(with_variants, reco.settings(with_variants))
    assert p2 > p1 and c1 == c2 == reco.DEFAULT_MAX_TOKENS
    est = estimate.estimate(with_variants, CATALOG)
    assert est["advisor"]["est_prompt_tokens"] == p2
    assert est["advisor"]["est_completion_tokens"] == 4000  # the catalog's limit


# ── end to end ───────────────────────────────────────────────────────────────


def test_variants_end_to_end(http, tmp_path, capsys):
    record = _run(http, tmp_path, _reply("yes"), _reply("no"), _reply("no"))
    capsys.readouterr()
    calls = http(_reply(THREE, prompt_tokens=900, completion_tokens=300, cost=0.001))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "3"]) == 0
    out, err = capsys.readouterr()

    [call] = calls
    assert call["json"]["model"] == "m/advisor"
    assert call["json"]["temperature"] == 0
    assert call["json"]["max_tokens"] == 4000
    system, user = (m["content"] for m in call["json"]["messages"])
    assert system == reco.VARIANTS_SYSTEM
    assert "Write 3 variants of prompt `v1`" in user
    assert "Asking m/advisor for 3 variants of prompt 'v1' (2 failed cases)" in err

    new = tmp_path / "bench.variants.yaml"
    text = new.read_text()
    assert text.startswith(BENCH.split("prompts:")[0])  # comments and all
    assert "  # the only prompt so far" in text
    original, loaded = _load(tmp_path / "bench.yaml"), _load(new)
    assert loaded["test_cases"] == original["test_cases"]
    assert loaded["prompts"][0] == original["prompts"][0]
    assert [p["id"] for p in loaded["prompts"]] == [
        "v1",
        "v1-fix",
        "v1-concise",
        "v1-restructured",
    ]
    assert loaded["prompts"][1] == {
        "id": "v1-fix",
        "template": "Question: {{ q }}\nAnswer with yes or no only.\n",
        "system": "You answer yes/no questions.",
    }
    assert "system" not in loaded["prompts"][2]
    assert validate(loaded) == ([], [])
    assert _cli(["validate", str(new)]) == 0

    assert "Variants of prompt 'v1':" in out
    assert "v1-concise" in out and "concise" in out
    assert "27 → 16 chars (-41 %)" in out
    assert "New benchmark: bench.variants.yaml" in out
    assert "evalblink run bench.variants.yaml --dry-run" in out
    assert "95% interval" in out and "within noise" in out
    assert "confirm a gain on new inputs" in out

    [md] = (tmp_path / "results").glob("*.variants-m-advisor.md")
    assert md.name == f"{record.stem}.variants-m-advisor.md"
    assert f"Report: {RESULTS}{md.name} (900 prompt + 300 completion" in out
    report = md.read_text()
    assert "# Prompt variants — Reco" in report
    assert "- **Base prompt:** v1" in report
    assert "- **Strategies:** fix, concise, restructured" in report
    assert "- **New benchmark:** bench.variants.yaml" in report
    assert "- answers no to plain questions — c2" in report
    assert "### `v1-concise` (concise)" in report
    assert "```jinja\n{{ q }} (yes/no)\n```" in report
    assert "System message:" in report and "Dropped variants" not in report
    assert "No case of the base prompt failed" not in report  # v1 failed c2, c3


def test_variants_from_the_config_key_and_the_option_overrides_it(http, tmp_path):
    text = BENCH.replace("  model: m/advisor", "  model: m/advisor\n  variants: 3")
    _run(http, tmp_path, _reply("no"), text=text)
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    assert "Write 1 variant of prompt" in calls[0]["json"]["messages"][-1]["content"]
    calls = http(_reply(THREE))
    assert _cli(["advanced-reco", "bench.yaml", "--force"]) == 0
    assert len(_load(tmp_path / "bench.variants.yaml")["prompts"]) == 4


def test_variants_keep_a_test_case_file_reference(http, tmp_path):
    (tmp_path / "cases.csv").write_text(
        "id,evaluation,expected_output,q\nc1,exact_match,yes,one\nc2,exact_match,yes,two\n"
    )
    text = BENCH.split("test_cases:")[0] + (
        "test_cases: {file: cases.csv}\n\nadvanced_reco:\n  model: m/advisor\n"
    )
    _run(http, tmp_path, _reply("no"), text=text)
    http(_reply(_answer(_variant("A {{ q }}"), _variant("{{ q }}?"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "2"]) == 0
    new = tmp_path / "bench.variants.yaml"
    assert "test_cases: {file: cases.csv}" in new.read_text()
    assert _load(new)["test_cases"] == _load(tmp_path / "bench.yaml")["test_cases"]


def test_flow_style_prompts_fall_back_to_a_dump(http, tmp_path, capsys):
    text = BENCH.replace(
        '  # the only prompt so far\n  - id: v1\n    system: "Answer yes or no."\n'
        '    template: "Q: {{ q }}"\n',
        '  [{id: v1, system: "Answer yes or no.", template: "Q: {{ q }}"}]\n',
    )
    _run(http, tmp_path, _reply("no"), text=text)
    capsys.readouterr()
    http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    _out, err = capsys.readouterr()
    assert "could not be kept" in err
    new = (tmp_path / "bench.variants.yaml").read_text()
    assert "# The comments and layout of bench.yaml were not preserved" in new
    loaded = _load(tmp_path / "bench.variants.yaml")
    assert [p["id"] for p in loaded["prompts"]] == ["v1", "v1-fix"]


def test_prompt_option_picks_the_base(http, tmp_path, capsys):
    text = BENCH.replace(
        '    template: "Q: {{ q }}"\n',
        '    template: "Q: {{ q }}"\n  - id: v2\n    template: "Question: {{ q }}"\n',
    )
    # v1: 3 passes (the best); v2: 3 failures
    _run(http, tmp_path, *[_reply("yes")] * 3, _reply("no"), text=text)
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1", "-p", "v2"]) == 0
    assert (
        "<template>Question: {{ q }}</template>"
        in (calls[0]["json"]["messages"][-1]["content"])
    )
    assert "v2-fix" in [
        p["id"] for p in _load(tmp_path / "bench.variants.yaml")["prompts"]
    ]

    # default: the best prompt, v1, which failed nothing: still varied
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    argv = ["advanced-reco", "bench.yaml", "--variants", "1", "--force"]
    assert _cli(argv) == 0
    user = calls[0]["json"]["messages"][-1]["content"]
    assert "Prompt `v1` failed no scored case" in user and "tighten" in user
    out = capsys.readouterr().out
    assert "(no failed case: the fix variant tightens it)" in out
    # a second report on the same run and advisor: numbered, never overwritten
    [first] = (tmp_path / "results").glob("*.variants-m-advisor.md")
    [md] = (tmp_path / "results").glob("*.variants-m-advisor-2.md")
    assert f"Report: {RESULTS}{md.name} (" in out
    assert "v2-fix" in first.read_text() and "v1-fix" not in first.read_text()
    assert (
        "> No case of the base prompt failed: the `fix` variant tightens and"
        " clarifies it instead." in md.read_text()
    )


TWO_PROMPTS = BENCH.replace(
    '    template: "Q: {{ q }}"\n',
    '    template: "Q: {{ q }}"\n  - id: v2\n    template: "Question: {{ q }}"\n',
).replace("  model: m/advisor", "  model: m/advisor\n  prompts: [v1]")


def test_prompt_option_may_name_a_prompt_outside_the_scope(http, tmp_path, capsys):
    """advanced_reco.prompts only scopes the default base: --prompt names any
    prompt of the run, even when none of the scoped ones ran."""
    http(_reply("no"))
    _bench(tmp_path, TWO_PROMPTS)
    assert _cli(["run", "bench.yaml", "-p", "v2"]) in (0, 1)
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1", "-p", "v2"]) == 0
    assert (
        "Write 1 variant of prompt `v2`" in calls[0]["json"]["messages"][-1]["content"]
    )
    prompts = _load(tmp_path / "bench.variants.yaml")["prompts"]
    assert [p["id"] for p in prompts] == ["v1", "v2", "v2-fix"]

    # without --prompt the scope still applies, and the message says what to do
    message = _exit_message(
        ["advanced-reco", "bench.yaml", "--variants", "1", "--force"]
    )
    assert message.startswith(f"None of advanced_reco.prompts (v1) ran in {RESULTS}")
    assert message.endswith("pass --prompt ID to vary another prompt of the config.")
    assert len(calls) == 1
    # the advice keeps its own scope check
    message = _exit_message(["advanced-reco", "bench.yaml"])
    assert message.startswith("None of advanced_reco.prompts (v1) ran in")


def test_the_scoped_best_is_the_default_base(http, tmp_path):
    # v1: 1/1 failed; v2: 1/1 passed — but only v1 is in advanced_reco.prompts
    http(_reply("no"), _reply("yes"))
    _bench(tmp_path, TWO_PROMPTS)
    assert _cli(["run", "bench.yaml", "--limit", "1"]) in (0, 1)
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    assert (
        "Write 1 variant of prompt `v1`" in calls[0]["json"]["messages"][-1]["content"]
    )


def test_default_base_skips_a_prompt_with_no_scored_case(http, tmp_path):
    """v1's case is an API error, v2's a scored failure: v2 is the base."""
    http(httpx.Response(400), _reply("no"))
    _bench(tmp_path, TWO_PROMPTS.replace("  prompts: [v1]\n", ""))
    assert _cli(["run", "bench.yaml", "--limit", "1"]) in (0, 1)
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    assert (
        "Write 1 variant of prompt `v2`" in calls[0]["json"]["messages"][-1]["content"]
    )


def test_unknown_prompt_option_lists_the_prompts_of_the_run(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    calls = http(_reply(THREE))
    message = _exit_message(
        ["advanced-reco", "bench.yaml", "--variants", "1", "-p", "v9"]
    )
    assert message == (
        "Prompt 'v9' is not in bench.yaml: pass one of v1, or run advanced-reco on"
        " the config that holds it."
    )
    assert calls == []


def test_a_prompt_of_the_config_that_did_not_run_is_refused(http, tmp_path):
    http(_reply("no"))
    _bench(tmp_path, TWO_PROMPTS.replace("  prompts: [v1]\n", ""))
    assert _cli(["run", "bench.yaml", "-p", "v1"]) in (0, 1)
    calls = http(_reply(THREE))
    message = _exit_message(
        ["advanced-reco", "bench.yaml", "--variants", "1", "-p", "v2"]
    )
    assert message.startswith(f"Prompt 'v2' did not run in {RESULTS}")
    assert message.endswith("pass one of v1.")
    assert calls == []


def _run_the_variants_file(http, tmp_path):
    """bench.yaml (v1, which fails) → bench.variants.yaml (v1, v1-fix) → its
    run, the newest of the benchmark, where v1-fix scores best."""
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    http(_reply("no"), _reply("yes"))  # v1 fails, v1-fix passes
    assert _cli(["run", "bench.variants.yaml", "--limit", "1"]) in (0, 1)


def test_the_base_is_a_prompt_of_the_config_not_of_a_newer_variants_run(
    http, tmp_path, capsys
):
    """The newest run is the variants file's, where v1-fix is best: the base
    of bench.yaml's variants is still v1, so the new file holds its base."""
    _run_the_variants_file(http, tmp_path)
    capsys.readouterr()
    calls = http(_reply(_answer(_variant("B {{ q }}"))))
    argv = ["advanced-reco", "bench.yaml", "--variants", "1", "--out", "y.yaml"]
    assert _cli(argv) == 0
    assert (
        "Write 1 variant of prompt `v1`" in calls[0]["json"]["messages"][-1]["content"]
    )
    prompts = [p["id"] for p in _load(tmp_path / "y.yaml")["prompts"]]
    assert prompts == ["v1", "v1-fix"]
    assert "base prompt 'v1'" in (tmp_path / "y.yaml").read_text()

    # --prompt may not name the variant: it is not in bench.yaml
    message = _exit_message(
        ["advanced-reco", "bench.yaml", "--variants", "1", "-p", "v1-fix"]
    )
    assert message.startswith("Prompt 'v1-fix' is not in bench.yaml: pass one of v1")
    assert len(calls) == 1


def test_a_run_with_none_of_the_configs_prompts_is_refused(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    other = BENCH.replace("  - id: v1\n", "  - id: w1\n")
    _bench(tmp_path, other, name="other.yaml")
    calls = http(_reply(THREE))
    message = _exit_message(["advanced-reco", "other.yaml", "--variants", "1"])
    assert message.startswith(
        f"None of the prompts of other.yaml (w1) ran in {RESULTS}"
    )
    assert message.endswith(
        "it is a run of another config of 'Reco'. Run other.yaml first, or pass its"
        " run with --run."
    )
    assert calls == []


@pytest.mark.parametrize("flag", [["-p", "v1"], ["--out", "x.yaml"], ["--force"]])
def test_variant_options_need_variants(http, tmp_path, flag):
    _run(http, tmp_path, _reply("no"))
    message = _exit_message(["advanced-reco", "bench.yaml", *flag])
    assert "go with --variants N" in message


@pytest.mark.parametrize("value", ["-1", "6", "x", "2.5"])
def test_variants_option_must_be_0_to_5(value, capsys):
    assert _cli(["advanced-reco", "--variants", value]) == 2
    assert "use a whole number from 1 to 5 (0: the advice instead)" in (
        capsys.readouterr().err
    )


def test_variants_0_gives_the_advice_over_the_config_key(http, tmp_path):
    text = BENCH.replace("  model: m/advisor", "  model: m/advisor\n  variants: 3")
    _run(http, tmp_path, _reply("no"), text=text)
    calls = http(_reply("## Prompt `v1`\nadvice"))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "0"]) == 0
    assert calls[0]["json"]["messages"][0]["content"] == reco.SYSTEM
    assert list((tmp_path / "results").glob("*.reco-m-advisor.md"))
    assert not (tmp_path / "bench.variants.yaml").exists()
    message = _exit_message(
        ["advanced-reco", "bench.yaml", "--variants", "0", "-p", "v1"]
    )
    assert "go with --variants N" in message


def test_out_option_rules(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    (tmp_path / "sub").mkdir()
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    base = ["advanced-reco", "bench.yaml", "--variants", "1"]
    message = _exit_message([*base, "--out", "sub/v.yaml"])
    assert "--out must be in the config's directory" in message
    message = _exit_message([*base, "--out", "bench.yaml", "--force"])
    assert "is the benchmark itself" in message
    assert calls == []

    assert _cli([*base, "--out", "mine.yaml"]) == 0
    assert _load(tmp_path / "mine.yaml")["prompts"][-1]["id"] == "v1-fix"
    message = _exit_message([*base, "--out", "mine.yaml"])
    assert message == (
        "mine.yaml already exists: pass --force to overwrite it, or --out to write"
        " another file."
    )
    assert len(calls) == 1  # no call for the refused one
    http(_reply(_answer(_variant("B {{ q }}"))))
    assert _cli([*base, "--out", "mine.yaml", "--force"]) == 0
    assert _load(tmp_path / "mine.yaml")["prompts"][-1]["template"] == "B {{ q }}"


def test_existing_default_file_needs_force(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    (tmp_path / "bench.variants.yaml").write_text("keep me")
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "1"])
    assert "bench.variants.yaml already exists: pass --force" in message
    assert (tmp_path / "bench.variants.yaml").read_text() == "keep me"
    assert calls == []


def test_unusable_reply_exits_and_saves_it(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    http(_reply("Sure! Here are some ideas: be clearer."))
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "2"])
    assert message.startswith("✗  m/advisor: the advisor's reply is not the JSON")
    assert f"the reply is saved in {RESULTS}" in message
    assert not (tmp_path / "bench.variants.yaml").exists()
    [md] = (tmp_path / "results").glob("*.variants-m-advisor.md")
    text = md.read_text()
    assert "## The reply could not be used" in text
    assert "Sure! Here are some ideas: be clearer." in text


def test_cut_off_reply_names_the_budget(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"))
    http(_reply('{"variants": [{"template": "Q', finish="length"))
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "2"])
    assert "cut off at 4000 tokens" in message
    assert "m/advisor writes at most 4000 tokens" in message


def test_wrong_count_exits(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "3"])
    assert "the advisor wrote 1 variant(s), not the 3 asked for" in message


def test_dropped_variants_are_reported_and_the_rest_written(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"))
    capsys.readouterr()
    http(
        _reply(
            _answer(
                _variant("Missing the variable"),
                _variant("{{ q }}?", strategy="concise"),
                _variant("{{ q ", strategy="restructured"),
            )
        )
    )
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "3"]) == 0
    out = capsys.readouterr().out
    assert "✗ fix dropped: drops the base prompt's variable {{ q }}" in out
    assert "✗ restructured dropped: Jinja2 syntax error" in out
    loaded = _load(tmp_path / "bench.variants.yaml")
    assert [p["id"] for p in loaded["prompts"]] == ["v1", "v1-concise"]
    [md] = (tmp_path / "results").glob("*.variants-*.md")
    assert "## Dropped variants" in md.read_text()


def test_every_variant_dropped_exits(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("nothing"), _variant("{{ ticket }}"))))
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "2"])
    assert message.startswith("✗  m/advisor: no usable variant (fix: drops")
    assert "concise: drops" in message
    assert not (tmp_path / "bench.variants.yaml").exists()


def test_leaks_are_flagged_in_the_output_and_the_file(http, tmp_path, capsys):
    text = BENCH.replace(
        '"question two"', '"Please refund order 98765, it arrived broken today"'
    )
    _run(http, tmp_path, _reply("no"), text=text)
    capsys.readouterr()
    leaky = "{{ q }}\nIf they want to REFUND order 98765: it arrived broken... say yes."
    http(_reply(_answer(_variant(leaky))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    out = capsys.readouterr().out
    assert "⚠ 1 possible leak of test-case text" in out
    assert '⚠ c2: "refund order 98765 it arrived broken"' in out
    new = (tmp_path / "bench.variants.yaml").read_text()
    assert (
        "# ⚠ possible leak of test case 'c2': \"refund order 98765 it arrived"
        ' broken"' in new
    )
    [md] = (tmp_path / "results").glob("*.variants-*.md")
    assert "**Possible leak** of test case `c2`" in md.read_text()


def test_a_new_file_that_fails_its_check_is_not_written(http, tmp_path, monkeypatch):
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))
    monkeypatch.setattr(main.variants, "insert", lambda *a: "name: [broken\n")
    monkeypatch.setattr(main.variants, "dump", lambda *a: "name: Other\n")
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "1"])
    assert "the new benchmark failed its check" in message
    assert "nothing written" in message
    assert not (tmp_path / "bench.variants.yaml").exists()
    assert list((tmp_path / "results").glob("*.variants-*.md"))


def _no_dump(monkeypatch):
    monkeypatch.setattr(main.variants, "dump", lambda *a: "name: [broken\n")


@pytest.mark.parametrize(
    "edit, problem",
    [
        # an item put into test_cases: valid YAML that validates, one case more
        (
            lambda t: t.replace(
                "test_cases:\n",
                "test_cases:\n  - id: c0\n    evaluation: exact_match\n"
                '    expected_output: "no"\n    variables: {q: "zero"}\n',
            ),
            "its test cases differ from the benchmark's",
        ),
        (
            lambda t: t.replace('expected_output: "yes"', 'expected_output: "no"', 1),
            "its test cases differ from the benchmark's",
        ),
        (
            lambda t: t.replace('name: "Reco"', 'name: "Other"'),
            "its other settings differ from the benchmark's",
        ),
        (
            lambda t: t.replace("concurrency: 1", "concurrency: 2"),
            "its other settings differ from the benchmark's",
        ),
        (
            lambda t: t.replace("variables:\n  lang: en\n", ""),
            "its other settings differ from the benchmark's",
        ),
        (
            lambda t: t.replace("A {{ q }}", "B {{ q }}"),
            "its new prompts differ from the variants",
        ),
        (
            lambda t: t.replace("    template: A {{ q }}\n", "").replace(
                "id: v1-fix", "id: v1-fix\n    template: A {{ q }}"
            ),
            None,  # the same prompt, keys in another order: accepted
        ),
    ],
)
def test_each_pre_write_check_refuses_a_wrong_benchmark(
    http, tmp_path, monkeypatch, edit, problem
):
    """An insert that still loads and validates but isn't the benchmark plus
    the variants is refused for its own reason (then the dump is tried)."""
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))
    real_insert, real_check = main.variants.insert, main._variants_problem
    reasons = []

    def check(*a):
        reasons.append(real_check(*a))
        return reasons[-1]

    monkeypatch.setattr(main, "_variants_problem", check)
    monkeypatch.setattr(main.variants, "insert", lambda *a: edit(real_insert(*a)))
    monkeypatch.setattr(main.variants, "dump", lambda *a: "name: Other\n")
    argv = ["advanced-reco", "bench.yaml", "--variants", "1"]
    if problem is None:
        assert _cli(argv) == 0
        assert reasons == [None]
        return
    message = _exit_message(argv)
    assert reasons[0] == problem
    assert len(reasons) == 2  # then the dump, which fails too
    assert "the new benchmark failed its check (" in message
    assert not (tmp_path / "bench.variants.yaml").exists()


def test_variants_problem_reasons(tmp_path):
    path = _bench(tmp_path)
    original = _load(path)
    new = [{"id": "v1-fix", "template": "A {{ q }}"}]
    good = BENCH.replace(
        "\ntest_cases:",
        "  - id: v1-fix\n    template: A {{ q }}\n\ntest_cases:",
    )
    target = str(tmp_path / "bench.variants.yaml")
    assert main._variants_problem(good, target, original, new) is None
    cases = [
        (good.replace('{q: "question three"}', '{q: "question 3"}'), "test cases"),
        (good.replace("concurrency: 1", "concurrency: 3"), "other settings"),
        (good.replace("  model: m/advisor", "  model: m/other"), "other settings"),
        (good.replace("A {{ q }}", "A {{ q }}!"), "new prompts"),
        (good.replace('"Q: {{ q }}"', '"Q2: {{ q }}"'), "original prompts"),
        (good + "extra: 1\n", "unknown key 'extra'"),
        ("- a list\n", "not a mapping"),
        ("a: [b\n", "invalid YAML"),
    ]
    for text, reason in cases:
        assert reason in main._variants_problem(text, target, original, new), reason
    assert "new prompts" in main._variants_problem(BENCH, target, original, new)


def test_out_through_a_symlinked_folder_is_accepted(http, tmp_path, monkeypatch):
    """--out may name the config's folder another way (a symlink): the check
    compares the same benchmark, not the spelling of its folder."""
    proj = tmp_path / "proj"
    proj.mkdir()
    (tmp_path / "link").symlink_to(proj, target_is_directory=True)
    monkeypatch.chdir(proj)
    _run(http, proj, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))
    out = str(tmp_path / "link" / "x.yaml")
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1", "--out", out]) == 0
    assert [p["id"] for p in _load(proj / "x.yaml")["prompts"]] == ["v1", "v1-fix"]
    assert "# The comments" not in (proj / "x.yaml").read_text()  # the text edit


def test_a_failed_write_exits_in_one_line_and_leaves_no_file(
    http, tmp_path, monkeypatch
):
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))

    def fail(src, dst):
        raise OSError(30, "Read-only file system")

    monkeypatch.setattr(main.os, "replace", fail)
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "1"])
    assert message == "Could not write the variants: [Errno 30] Read-only file system"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bench.yaml", "results"]


def test_write_atomic_removes_its_temporary_file_on_failure(tmp_path, monkeypatch):
    (tmp_path / "out.yaml").write_text("old")

    def fail(src, dst):
        raise OSError(18, "Cross-device link")

    monkeypatch.setattr(main.os, "replace", fail)
    with pytest.raises(OSError):
        main._write_atomic(str(tmp_path / "out.yaml"), "new")
    assert [p.name for p in tmp_path.iterdir()] == ["out.yaml"]
    assert (tmp_path / "out.yaml").read_text() == "old"


def test_auto_failed_write_is_only_a_warning(http, tmp_path, capsys, monkeypatch):
    two = _answer(_variant("A {{ q }}"), _variant("{{ q }}?", strategy="concise"))
    http(_reply("yes"), _reply("no"), _reply("no"), _reply(two))
    _bench(tmp_path, AUTO)

    def fail(src, dst):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(main.os, "replace", fail)
    assert _cli(["run", "bench.yaml"]) == 0
    err = capsys.readouterr().err
    assert "⚠  advanced_reco (m/advisor): " in err and "No space left on device" in err
    assert "retry with `evalblink advanced-reco bench.yaml --variants 2`" in err
    assert not (tmp_path / "bench.variants.yaml").exists()
    assert not list(tmp_path.glob(".evalblink-*.tmp"))


def test_a_failed_insert_check_falls_back_to_the_dump(http, tmp_path, monkeypatch):
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))
    # An edit that changes an original prompt: caught, then the dump is used.
    monkeypatch.setattr(
        main.variants, "insert", lambda text, *a: text.replace("Q: {{", "X: {{")
    )
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    loaded = _load(tmp_path / "bench.variants.yaml")
    assert loaded["prompts"][0]["template"] == "Q: {{ q }}"
    assert "were not preserved" in (tmp_path / "bench.variants.yaml").read_text()


def test_nothing_scored_for_the_base_exits(http, tmp_path):
    _run(http, tmp_path, httpx.Response(400))
    calls = http(_reply(THREE))
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "1"])
    assert "No case of prompt 'v1' in this run was scored" in message
    assert calls == []


def test_api_failure_exits(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    http(httpx.Response(401, json={"error": {"code": 401, "message": "No auth"}}))
    message = _exit_message(["advanced-reco", "bench.yaml", "--variants", "1"])
    assert message.startswith("✗  m/advisor: ") and "401" in message
    assert not (tmp_path / "bench.variants.yaml").exists()


def test_without_variants_the_advice_is_unchanged(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"))
    http(_reply("## Prompt `v1`\nadvice"))
    assert _cli(["advanced-reco", "bench.yaml"]) == 0
    assert list((tmp_path / "results").glob("*.reco-m-advisor.md"))
    assert not (tmp_path / "bench.variants.yaml").exists()


def test_running_the_new_benchmark_reuses_its_name(http, tmp_path, capsys):
    """The new file is a benchmark of the same name: `compare` pairs its run
    with the original's, and the shared combo is compared."""
    _run(http, tmp_path, _reply("yes"), _reply("no"), _reply("yes"))
    http(_reply(THREE))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "3"]) == 0
    http(_reply("yes"))
    assert _cli(["run", "bench.variants.yaml"]) == 0
    capsys.readouterr()
    assert _cli(["compare"]) == 0
    out = capsys.readouterr().out
    assert "v1-concise" in out and "only in B" in out


# ── auto: after `run` ────────────────────────────────────────────────────────

AUTO = BENCH.replace(
    "  model: m/advisor", "  model: m/advisor\n  auto: true\n  variants: 2"
)


def test_auto_writes_numbered_variants_files(http, tmp_path, capsys):
    two = _answer(_variant("A {{ q }}"), _variant("{{ q }}?", strategy="concise"))
    calls = http(_reply("yes"), _reply("no"), _reply("no"), _reply(two))
    bench = _bench(tmp_path, AUTO)
    assert _cli(["run", str(bench)]) == 0
    out, err = capsys.readouterr()
    assert len(calls) == 4 and calls[3]["json"]["model"] == "m/advisor"
    assert "Asking m/advisor for 2 variants of prompt 'v1'" in err
    assert f"New benchmark: {tmp_path / 'bench.variants.yaml'}" in out
    assert len(_load(tmp_path / "bench.variants.yaml")["prompts"]) == 3

    http(_reply("yes"), _reply("no"), _reply("no"), _reply(two))
    assert _cli(["run", str(bench)]) == 0
    assert (tmp_path / "bench.variants-2.yaml").exists()  # never overwritten


def test_auto_variants_even_when_every_case_passed(http, tmp_path):
    _bench(tmp_path, AUTO)
    two = _answer(_variant("A {{ q }}"), _variant("{{ q }}?", strategy="concise"))
    calls = http(*[_reply("yes")] * 3, _reply(two))
    assert _cli(["run", "bench.yaml"]) == 0
    assert len(calls) == 4
    assert "failed no scored case" in calls[3]["json"]["messages"][-1]["content"]
    assert (tmp_path / "bench.variants.yaml").exists()


def test_auto_failure_is_only_a_warning(http, tmp_path, capsys):
    http(_reply("yes"), _reply("no"), _reply("yes"), _reply("not json"))
    text = AUTO.replace('name: "Reco"', 'name: "Reco"\nquality_threshold: 50')
    _bench(tmp_path, text)
    assert _cli(["run", "bench.yaml"]) == 0  # the gate decides: 2/3 ≥ 50 %
    err = capsys.readouterr().err
    assert "⚠  advanced_reco (m/advisor): the advisor's reply is not the JSON" in err
    assert (
        "retry with `evalblink advanced-reco bench.yaml --variants 2 --no-cache`" in err
    )
    assert not (tmp_path / "bench.variants.yaml").exists()


def test_auto_with_nothing_scored_skips_the_call(http, tmp_path, capsys):
    calls = http(httpx.Response(400))
    _bench(tmp_path, AUTO)
    assert _cli(["run", "bench.yaml"]) == 1  # nothing scored
    assert all(c["json"]["model"] == "m/a" for c in calls)
    assert "no case of prompt 'v1' was scored — no variants" in capsys.readouterr().err


def test_auto_variants_use_the_whole_config_despite_run_filters(http, tmp_path, capsys):
    two = _answer(_variant("A {{ q }}"), _variant("{{ q }}?", strategy="concise"))
    http(_reply("no"), _reply(two))
    _bench(tmp_path, AUTO)
    assert _cli(["run", "bench.yaml", "--limit", "1"]) == 0
    loaded = _load(tmp_path / "bench.variants.yaml")
    assert len(loaded["test_cases"]) == 3  # all of them, not the filtered one
    # its cases differ from the whole benchmark's: `compare` would check nothing
    out = capsys.readouterr().out
    assert "evalblink run bench.variants.yaml" in out and "compare" not in out.replace(
        "compares", ""
    )


def test_a_run_of_one_prompt_gets_compare_with_both_runs_named(http, tmp_path, capsys):
    two = _answer(_variant("A {{ q }}"), _variant("{{ q }}?", strategy="concise"))
    http(_reply("no"), _reply("no"), _reply("no"), _reply(two))
    _bench(tmp_path, AUTO)
    assert _cli(["run", "bench.yaml", "--prompt", "v1"]) == 0
    out = capsys.readouterr().out
    [record] = (tmp_path / "results").glob("*.json")
    run_id = json.loads(record.read_text())["run_id"]
    assert f"evalblink compare {run_id} <new run ID>" in out
    assert "that run used --prompt v1: name both runs" in out
    assert "checks the prompts both runs share" in out
    assert "  evalblink compare   " not in out


def test_unfiltered_runs_get_plain_compare(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"))
    capsys.readouterr()
    http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    out = capsys.readouterr().out
    assert "evalblink compare" in out and "<new run ID>" not in out
    assert "# checks the prompts both runs share" in out
    assert "variants came from" not in out
    # the variants are judged in the new run's table, not by compare
    assert "The new run's results table compares the variants" in out
    assert "only as new combos" in out


def test_running_a_generated_file_with_auto_writes_no_new_variants(
    http, tmp_path, capsys
):
    """The copy keeps `auto: true` and `variants: N`; its header comment marks
    it, so running it (the printed next step) makes no advisor call and
    chains no new file."""
    two = _answer(_variant("A {{ q }}"), _variant("{{ q }}?", strategy="concise"))
    http(_reply("yes"), _reply("no"), _reply("no"), _reply(two))
    _bench(tmp_path, AUTO)
    assert _cli(["run", "bench.yaml"]) == 0
    new = tmp_path / "bench.variants.yaml"
    text = new.read_text()
    assert variants.is_generated(text)
    assert "advanced_reco.auto writes no variants of this file when it runs" in text
    assert (
        _load(new)["advanced_reco"] == _load(tmp_path / "bench.yaml")["advanced_reco"]
    )
    capsys.readouterr()

    calls = http(_reply("yes"))
    assert _cli(["run", "bench.variants.yaml"]) == 0
    err = capsys.readouterr().err
    assert all(c["json"]["model"] == "m/a" for c in calls)
    assert "bench.variants.yaml was written by advanced-reco --variants" in err
    assert "evalblink advanced-reco bench.variants.yaml --variants 2" in err
    assert sorted(p.name for p in tmp_path.glob("*.yaml")) == [
        "bench.variants.yaml",
        "bench.yaml",
    ]

    # the explicit command still varies it
    calls = http(_reply(two))
    argv = ["advanced-reco", "bench.variants.yaml", "--variants", "2"]
    assert _cli(argv) == 0
    assert (tmp_path / "bench.variants.variants.yaml").exists()


def test_no_auto_line_in_the_header_without_auto_variants(http, tmp_path):
    _run(http, tmp_path, _reply("no"))
    http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    text = (tmp_path / "bench.variants.yaml").read_text()
    assert variants.is_generated(text)
    assert "advanced_reco.auto writes no variants" not in text


@pytest.mark.parametrize(
    "text, generated",
    [
        (f"# {variants.MARK} from run r with m, base prompt 'v1'.\n", True),
        (f"prompts:\n  # {variants.MARK} from run r\n  - id: v1\n", True),
        (f"name: x  # {variants.MARK}\n", False),  # not a comment line of its own
        (f"name: '{variants.MARK}'\n", False),
        ("name: x\n", False),
    ],
)
def test_is_generated(text, generated):
    assert variants.is_generated(text) is generated


def test_write_is_atomic_and_keeps_umask_permissions(tmp_path):
    path = tmp_path / "out.yaml"
    main._write_atomic(str(path), "a: 1\r\n")
    assert path.read_bytes() == b"a: 1\r\n"
    mask = os.umask(0)
    os.umask(mask)
    assert path.stat().st_mode & 0o777 == 0o666 & ~mask
    assert [p.name for p in tmp_path.iterdir()] == ["out.yaml"]


def test_dry_run_counts_the_variants_advisor(http, tmp_path, capsys):
    _bench(tmp_path, AUTO)
    assert _cli(["run", "bench.yaml", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Advisor (advanced_reco, at most one call after the run): m/advisor" in out


def test_old_record_uses_the_configs_prompts(http, tmp_path, capsys):
    record = _run(http, tmp_path, _reply("no"))
    data = json.loads(record.read_text())
    for key in ("prompts", "variables", "test_cases"):
        del data[key]
    record.write_text(json.dumps(data))
    calls = http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    assert "stores no prompts" in capsys.readouterr().err
    assert (
        "<template>Q: {{ q }}</template>" in calls[0]["json"]["messages"][-1]["content"]
    )
    assert (tmp_path / "bench.variants.yaml").exists()


def test_a_utf16_config_falls_back_to_a_dump(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"))
    (tmp_path / "bench.yaml").write_bytes(BENCH.encode("utf-16"))
    capsys.readouterr()
    http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    assert "could not be kept" in capsys.readouterr().err
    loaded = _load(tmp_path / "bench.variants.yaml")
    assert [p["id"] for p in loaded["prompts"]] == ["v1", "v1-fix"]


def test_help_describes_the_variants(capsys):
    assert _cli(["advanced-reco", "-h"]) == 0
    out = capsys.readouterr().out
    assert "--variants N" in out and "--prompt ID" in out and "--force" in out
    assert "PROMPT VARIANTS" in out and "concise" in out
    assert _cli(["run", "-h"]) == 0
    assert "variants: N writes N prompt" in capsys.readouterr().out


def test_a_prompt_edited_since_the_run_is_said(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"))
    _bench(tmp_path, BENCH.replace('"Q: {{ q }}"', '"CLASSIFY {{ q }}"'))
    capsys.readouterr()
    http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    out, err = capsys.readouterr()
    assert "Prompt 'v1' was edited since run" in out + err
    assert "replies already in the cache are reused" in out
    text = (tmp_path / "bench.variants.yaml").read_text()
    assert "They start from the version of 'v1' that ran" in " ".join(
        text.replace("#", " ").split()
    )


def test_edited_prompts_ignores_new_ones_and_an_empty_system():
    ran = [{"id": "a", "template": "x"}, {"id": "b", "template": "y", "system": "s"}]
    now = [
        {"id": "a", "template": "x", "system": ""},
        {"id": "b", "template": "y"},
        {"id": "new", "template": "z"},
    ]
    assert reco.edited_prompts(ran, now) == ["b"]
    # `|` and `|-`: Jinja sends the same prompt.
    same = [{"id": "a", "template": "x\n"}]
    assert reco.edited_prompts(ran, same) == []


def test_the_capped_failures_are_counted_before_the_call(http, tmp_path, capsys):
    _run(http, tmp_path, _reply("no"))
    _bench(tmp_path, BENCH + "  max_failures: 1\n")
    capsys.readouterr()
    http(_reply(_answer(_variant("A {{ q }}"))))
    assert _cli(["advanced-reco", "bench.yaml", "--variants", "1"]) == 0
    err = capsys.readouterr().err
    assert "(1 of 3 failed cases (advanced_reco.max_failures))" in " ".join(err.split())
