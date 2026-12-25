"""Drift guards: docs, shipped benchmarks and the CLI must agree with the code.

Offline. Catches a README/PRD example that no longer validates, a shipped
benchmark that breaks, a flag documented in the CLI reference that the
parser doesn't have, a README that grew long again, and a link between the
docs that no longer resolves.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
import pytest
import yaml

from evalblink import dataset, main, reco, validator
from evalblink.openrouter import openrouter_request
from evalblink.validator import validate

ROOT = Path(__file__).resolve().parent.parent
DOCS = [
    "README.md",
    "docs/internal/PRD.md",
    # reference, configuration, connections, recipes, prompt recommendations…
    *sorted(p.relative_to(ROOT).as_posix() for p in ROOT.glob("docs/*.md")),
    *sorted(p.relative_to(ROOT).as_posix() for p in ROOT.glob("docs/guides/*.md")),
]
# The shipped configs: one per evaluation mode, the larger benchmarks in their own
# folder, one per setup.
BENCHMARKS = sorted([*ROOT.glob("benchmarks/**/*.yaml"), *ROOT.glob("examples/*.yaml")])


def _yaml_blocks(doc):
    text = (ROOT / doc).read_text()
    return re.findall(r"```yaml\n(.*?)```", text, flags=re.DOTALL)


def _complete_configs():
    """Every doc YAML block that is a whole benchmark config (not a fragment)."""
    for doc in DOCS:
        for i, block in enumerate(_yaml_blocks(doc)):
            data = yaml.safe_load(block)
            if (
                isinstance(data, dict)
                and {"name", "models", "prompts", "test_cases"} <= data.keys()
            ):
                yield pytest.param(data, id=f"{doc}#{i}")


@pytest.mark.parametrize("path", BENCHMARKS, ids=lambda p: p.name)
def test_shipped_benchmarks_validate(path):
    # load_config: a benchmark may load its test cases from a file.
    errors, _ = validate(main.load_config(str(path)))
    assert errors == []


def test_docs_contain_complete_examples():
    # Guards the guard: if the regex stops matching, the test below goes vacuous.
    assert len(list(_complete_configs())) >= 4


@pytest.mark.parametrize("config", list(_complete_configs()))
def test_doc_examples_validate(config):
    errors, _ = validate(config)
    assert errors == []


def _subcommands(parser):
    """{"run": subparser, "cache clear": subparser, ...} including nested ones."""
    out = {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, sub in action.choices.items():
                out[name] = sub
                out.update({f"{name} {k}": v for k, v in _subcommands(sub).items()})
    return out


SUBCOMMANDS = _subcommands(main.build_parser())


@pytest.mark.parametrize("name", sorted(SUBCOMMANDS))
def test_every_subcommand_has_help(name, capsys):
    with pytest.raises(SystemExit) as exc:
        main.build_parser().parse_args([*name.split(), "--help"])
    assert exc.value.code == 0


def _documented_invocations():
    """`evalblink ...` lines from the reference's Commands block."""
    text = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
    section = text.split("\n### Commands\n", 1)[1]
    block = re.search(r"```bash\n(.*?)```", section, flags=re.DOTALL).group(1)
    for line in block.splitlines():
        line = line.split("#", 1)[0].strip()
        if line.startswith("evalblink "):
            yield shlex.split(line)[1:]


def test_cli_reference_is_parsed():
    assert len(list(_documented_invocations())) >= 10


@pytest.mark.parametrize("argv", list(_documented_invocations()), ids=" ".join)
def test_documented_flags_exist(argv):
    words = [w for w in argv if not w.startswith("-")]
    # Longest documented subcommand prefix, e.g. "cache clear" before "cache".
    name = next(
        " ".join(words[:n]) for n in (2, 1) if " ".join(words[:n]) in SUBCOMMANDS
    )
    known = {s for a in SUBCOMMANDS[name]._actions for s in a.option_strings}
    flags = {w.split("=", 1)[0] for w in argv if w.startswith("-")}
    assert flags <= known, f"`evalblink {' '.join(argv)}`: unknown {flags - known}"


# ── README visuals ────────────────────────────────────────────────────────────

RAW_ASSETS = (
    "https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/"
)
_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


def _check_svg(path):
    svg = path.read_text("utf-8")
    ET.fromstring(svg)  # well-formed
    # An SVG in <img> can't load anything, so nothing may depend on it.
    assert not re.search(r"<script|<text|<image|<style|https?://(?!www\.w3\.org)", svg)


@pytest.mark.skipif(
    not (ROOT / "docs" / "assets").is_dir(), reason="the sdist ships no docs/assets"
)
def test_readme_visuals_exist_and_are_self_contained():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    images = [
        (alt, url)
        for alt, url in _IMAGE.findall(readme)
        if not url.startswith("https://img.shields.io/")  # the badges
    ]
    assert [url.removeprefix(RAW_ASSETS) for _, url in images] == [
        "banner.svg",
        "demo.svg",
    ]
    for alt, url in images:
        assert alt, url
        # Absolute: PyPI shows the README without the repo around it.
        assert url.startswith(RAW_ASSETS), url
        _check_svg(ROOT / "docs" / "assets" / url.removeprefix(RAW_ASSETS))


@pytest.mark.skipif(
    not (ROOT / "docs" / "assets").is_dir(), reason="the sdist ships no docs/assets"
)
def test_every_drawn_visual_is_shown_and_self_contained():
    """Each SVG make_visuals.py draws is shown by the README or a docs page."""
    shown = set()
    for doc in [
        "README.md",
        *(p.relative_to(ROOT).as_posix() for p in ROOT.glob("docs/*.md")),
    ]:
        for alt, url in _IMAGE.findall((ROOT / doc).read_text(encoding="utf-8")):
            if url.startswith("https://img.shields.io/"):
                continue
            assert alt, (doc, url)
            path = ROOT / "docs" / url if doc != "README.md" else None
            if url.startswith(RAW_ASSETS):
                path = ROOT / "docs" / "assets" / url.removeprefix(RAW_ASSETS)
            assert path is not None and path.is_file(), (doc, url)
            _check_svg(path)
            shown.add(path.name)
    drawn = {p.name for p in (ROOT / "docs" / "assets").glob("*.svg")}
    assert drawn <= shown, drawn - shown


def test_readme_badges_come_from_shields_io():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    badges = [url for _, url in _IMAGE.findall(readme) if "shields.io" in url]
    assert len(badges) == 4  # PyPI version, Python versions, CI, license
    assert all(url.startswith("https://img.shields.io/") for url in badges)
    assert not any(word in url for url in badges for word in ("coverage", "stars"))


# `evalblink demo` as a terminal shows it: on Windows, Rich takes a pipe for an
# old console and draws plainer borders.
_DEMO = """
import rich.console
rich.console.detect_legacy_windows = lambda: False
from evalblink import main
main.main(["demo"])
"""


def _demo_output() -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("FORCE_COLOR", "TERM")}
    env |= {"COLUMNS": "100", "NO_COLOR": "1", "PYTHONIOENCODING": "utf-8"}
    out = subprocess.run(
        [sys.executable, "-c", _DEMO],
        capture_output=True,
        check=True,
        cwd=ROOT,
        encoding="utf-8",
        env=env,
    ).stdout
    return "\n".join(line.rstrip() for line in out.splitlines()).strip()


def test_readme_demo_text_is_what_the_demo_prints():
    """The text under demo.svg is `evalblink demo`'s real output, at 100 columns."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("## Try it now", 1)[1].split("\n## ", 1)[0]
    block = re.search(r"<details>.*?\n```\n(.*?)\n```", section, re.DOTALL)[1]
    assert block.strip() == _demo_output()


# ── The README stays short ───────────────────────────────────────────────────

README_MAX_WORDS = 1200
README_SECTIONS = [
    "Try it now",
    "How to read the output",
    "Your own data",
    "Commands",
    "A real result",
    "Why evalblink",
    "Go further",
    "Contributing and license",
]


def _prose_lines(text: str) -> list[str]:
    """``text``'s lines outside HTML comments and fenced code blocks."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    lines, fence = [], None
    for line in text.splitlines():
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            closes = m and m[1][0] == fence[0] and len(m[1]) >= len(fence)
            if closes and not m[2].strip():
                fence = None
            continue
        if m:
            fence = m[1]
            continue
        lines.append(line)
    return lines


def readme_words(text: str) -> int:
    """Words of a Markdown file, as this test counts them: the whitespace-separated
    tokens of its source outside fenced code blocks (``` or ~~~) and HTML
    comments. Markup counts as it stands: a link or a badge is one token, a
    ``-`` bullet another, and ``<details>`` one more."""
    return len(" ".join(_prose_lines(text)).split())


def test_readme_word_count_rule():
    text = "One two.\n\n```bash\nnot counted\n```\n<!-- nor\nthis -->\n- [a](b) c\n"
    assert readme_words(text) == 5


def test_readme_is_short():
    """A stranger must see a useful result in a minute: at most 1200 words
    (the commands table included), counted by ``readme_words``. Detail goes to docs/*.md."""
    words = readme_words((ROOT / "README.md").read_text(encoding="utf-8"))
    assert words <= README_MAX_WORDS, f"README.md has {words} words"


def test_readme_lists_every_command():
    """The Commands table has one row per command the parser has, and no other."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("\n## Commands\n", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| `evalblink ([^`]+)` \|", section, re.MULTILINE)
    groups = {name.rsplit(" ", 1)[0] for name in SUBCOMMANDS if " " in name}
    assert sorted(rows) == sorted(set(SUBCOMMANDS) - groups)


README_FENCES = ["bash", "", "bash", "yaml"]
README_MAX_CODE_LINES = 40


def _fences(text: str) -> list[tuple[str, int]]:
    """``(info string, line count)`` of each fenced block of ``text``."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    blocks, fence = [], None
    for line in text.splitlines():
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            closes = m and m[1][0] == fence[0] and len(m[1]) >= len(fence)
            if closes and not m[2].strip():
                fence = None
            else:
                blocks[-1][1] += 1
            continue
        if m:
            fence = m[1]
            blocks.append([m[2].strip(), 0])
    return [tuple(b) for b in blocks]


def test_readme_code_blocks_are_pinned():
    """The word count leaves code blocks out, so prose can't hide in one: the
    README holds exactly the try-it command, the demo output (checked against
    `evalblink demo`), the getting-started commands and the config (validated),
    and the blocks other than the demo output stay short."""
    fences = _fences((ROOT / "README.md").read_text(encoding="utf-8"))
    assert [info for info, _ in fences] == README_FENCES
    code = sum(n for info, n in fences if info)
    assert code <= README_MAX_CODE_LINES, f"README.md has {code} lines of code"


def test_readme_sections_in_order():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    headings = [line[3:] for line in _prose_lines(readme) if line.startswith("## ")]
    assert headings == README_SECTIONS
    assert not any(line.startswith("# ") for line in _prose_lines(readme))


# ── Links between the docs resolve ───────────────────────────────────────────

REPO = "https://github.com/alexandre-darmon/evalblink"
LINKED_DOCS = [
    "benchmarks/support-triage/README.md",
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "examples/README.md",
    *(d for d in DOCS if d != "README.md"),
]


def _anchors(path) -> set[str]:
    """GitHub's heading anchors: lowercase, punctuation dropped, spaces to
    hyphens, ``-1``, ``-2`` … for a repeated heading."""
    seen, anchors = {}, set()
    for line in _prose_lines(path.read_text(encoding="utf-8")):
        m = re.match(r"#{1,6}\s+(.*?)\s*$", line)
        if not m:
            continue
        slug = re.sub(r"[^\w\- ]", "", m[1].lower()).replace(" ", "-")
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        anchors.add(slug if n == 0 else f"{slug}-{n}")
    return anchors


def _local_target(doc, target):
    """``(path, anchor)`` a link points to in this checkout, or ``None`` for a
    link elsewhere."""
    raw = "https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/"
    if target.startswith(raw):
        return ROOT / target.removeprefix(raw), None
    if target.startswith(REPO + "#"):
        return ROOT / "README.md", target.split("#", 1)[1]
    for prefix in (REPO + "/blob/main/", REPO + "/tree/main/"):
        if target.startswith(prefix):
            path, _, anchor = target.removeprefix(prefix).partition("#")
            return ROOT / path, anchor or None
    if re.match(r"[a-z]+:", target):
        return None
    path, _, anchor = target.partition("#")
    return ((ROOT / doc).parent / path if path else ROOT / doc), anchor or None


def _links(doc):
    text = "\n".join(_prose_lines((ROOT / doc).read_text(encoding="utf-8")))
    text = re.sub(r"`[^`\n]*`", "", text)  # `[x](y)` in code is not a link
    return re.findall(r"\]\(([^)\s]+)\)", text)


@pytest.mark.skipif(
    not (ROOT / "docs" / "assets").is_dir(), reason="the sdist leaves files out"
)
@pytest.mark.parametrize("doc", LINKED_DOCS)
def test_doc_links_resolve(doc):
    broken = []
    for target in _links(doc):
        local = _local_target(doc, target)
        if local is None:
            continue
        path, anchor = local
        if not path.exists():
            broken.append(f"{target}: no such file")
        elif (
            anchor
            and anchor != "readme"
            and path.suffix == ".md"
            and anchor not in _anchors(path)
        ):
            broken.append(f"{target}: no such heading")
    assert not broken, broken


def test_readme_links_are_absolute():
    """PyPI shows the README without the repo: every link is a full URL."""
    for target in _links("README.md"):
        assert re.match(r"https://", target), target


# ── Every config key and CLI option is documented ────────────────────────────

REFERENCE = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
# Sections whose keys the reference names in full (`inference.seed`).
_QUALIFIED = {"": "{}", "inference": "inference.{}", "evaluation": "evaluation.{}"}
_QUALIFIED |= {"prompts[]": "prompts[].{}", "test_cases[]": "test_cases[].{}"}
_QUALIFIED |= {"advanced_reco": "advanced_reco.{}", "judge": "judge.{}"}


def _config_keys():
    for section, keys in validator.KNOWN_KEYS.items():
        for key in sorted(keys):
            yield pytest.param(section, key, id=f"{section or 'top'}:{key}")


@pytest.mark.parametrize("section, key", list(_config_keys()))
def test_every_config_key_is_in_the_reference(section, key):
    if section in _QUALIFIED:
        assert f"`{_QUALIFIED[section].format(key)}`" in REFERENCE
        return
    # gate / evaluation.variables[] / providers.*: the key's row names it.
    row = {
        "gate": "| `gate` |",
        "evaluation.variables[]": "| `evaluation.variables` |",
        "providers.*": "| `providers` |",
    }[section]
    line = next(line for line in REFERENCE.splitlines() if line.startswith(row))
    assert re.search(rf"\b{re.escape(key)}\b", line), f"{key} missing from {row}"


def _options():
    for name, parser in [("", main.build_parser()), *sorted(SUBCOMMANDS.items())]:
        for action in parser._actions:
            for option in action.option_strings:
                if option.startswith("--") and option != "--help":
                    yield pytest.param(
                        name, option, id=f"{name or 'evalblink'} {option}"
                    )


@pytest.mark.parametrize("name, option", list(_options()))
def test_every_cli_option_is_documented(name, option):
    assert option in REFERENCE, f"evalblink {name} {option}"


# ── Key lists that claim to be complete ──────────────────────────────────────


def _every_key_block() -> str:
    """docs/configuration.md's annotated `# benchmark.yaml — every key` config."""
    text = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    start = text.index("# benchmark.yaml — every key")
    return text[start : text.index("```", start)]


@pytest.mark.parametrize("key", sorted(validator.KNOWN_KEYS[""]))
def test_every_key_block_lists_every_top_level_key(key):
    assert re.search(rf"^#? ?{key}:", _every_key_block(), flags=re.MULTILINE), key


@pytest.mark.parametrize("key", sorted(validator.KNOWN_KEYS["providers.*"]))
def test_every_key_block_lists_every_provider_key(key):
    block = _every_key_block()
    providers_part = block[block.index("# providers:") : block.index("\ninference:")]
    assert re.search(rf"^#\s+{key}:", providers_part, flags=re.MULTILINE), key


@pytest.mark.parametrize("key", sorted(validator.KNOWN_KEYS[""]))
def test_run_help_lists_every_top_level_key(key):
    keys = main._RUN_EPILOG.split("YAML CONFIG KEYS\n", 1)[1].split("\n\n", 1)[0]
    assert re.search(rf"^  {key}\b", keys, flags=re.MULTILINE), key


@pytest.mark.parametrize("path", BENCHMARKS, ids=lambda p: p.name)
def test_a_priced_example_does_not_say_its_models_cost_nothing(path):
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not any(
        isinstance(p, dict) and p.get("pricing")
        for p in (config.get("providers") or {}).values()
    ):
        return
    comments = " ".join(
        line.strip().lstrip("#").strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.lstrip().startswith("#")
    )
    assert "always counts" not in comments
    assert not re.search(r"Cost reads \$0 unless", comments)


def test_one_pitch_everywhere():
    """The one-sentence description is the same wherever it is read."""
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    pitch = re.search(r'^description = "(.+)"$', pyproject, re.MULTILINE)[1]
    assert main.__doc__.strip() == pitch
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    first_prose = next(
        line
        for line in readme.splitlines()
        if line.strip() and not line.startswith(("#", "![", "[!["))
    )
    assert first_prose == pitch
    action = ROOT / "action.yml"
    if action.is_file():  # not in the sdist
        assert (
            yaml.safe_load(action.read_text(encoding="utf-8"))["description"] == pitch
        )
    for text in (pitch, main.__doc__):
        assert "via OpenRouter" not in text


def _md_docs():
    return [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]


def test_every_compare_sample_shows_its_noise_test():
    # A row flagged within noise always names its test: `within noise
    # (p = 0.250)` or `(unpaired test)` (reporter._comparison_note_and_style).
    note = re.compile(r"within noise \((p [=<] [0-9.]+|unpaired test)\)")
    for doc in _md_docs():
        for line in doc.read_text(encoding="utf-8").splitlines():
            if line.startswith("│") and "within noise" in line:
                assert note.search(line), f"{doc.name}: {line}"
    script = ROOT / "docs" / "assets" / "make_visuals.py"
    if script.is_file():  # not in the sdist
        cells = re.findall(r'\("(within noise[^"]*)"', script.read_text("utf-8"))
        assert cells and all(note.fullmatch(cell) for cell in cells), cells
    # The same sample in the recipes and the reference.
    start = "DELTA: 2026-06-08_101500_customer-support-classification"

    def sample(name):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        block = text[text.index(start) :]
        return block[: block.index("Verdict:")].strip()

    assert sample("recipes.md") == sample("reference.md")


def test_the_troubleshooting_row_for_a_refused_key_quotes_the_real_error(
    monkeypatch,
):
    # A gateway checks no model list by default: a wrong key shows on each
    # case, worded by openrouter_request.
    class Refusing:
        def post(self, **kwargs):
            request = httpx.Request("POST", kwargs["url"])
            return httpx.Response(
                401, json={"error": {"message": "bad"}}, request=request
            )

    monkeypatch.setenv("GATEWAY_API_KEY", "wrong")
    block = {
        "gw": {"base_url": "https://gw.example/v1", "api_key_env": "GATEWAY_API_KEY"}
    }
    with pytest.raises(RuntimeError) as exc:
        openrouter_request(
            Refusing(), "p", "gw:m", use_cache=False, providers_config=block
        )
    row = next(
        line
        for line in (ROOT / "docs" / "troubleshooting.md").read_text().splitlines()
        if "api_key_prefix" in line and "(HTTP 401)" in line
    )
    for phrase in ("error (HTTP 401)", "and how it is sent"):
        assert phrase in str(exc.value) and phrase in row


def test_the_sample_advisor_report_formats_its_call_like_reco():
    line = reco.call_summary(
        {"prompt_tokens": 1980, "completion_tokens": 1450, "cost": 0.000412}
    )
    text = (ROOT / "docs" / "prompt-recommendations.md").read_text(encoding="utf-8")
    assert f"- **Advisor call:** {line}" in text


# ── Every config key has an example ──────────────────────────────────────────


def _keys_used(config):
    """(section, key) pairs a config sets, for the sections of KNOWN_KEYS."""
    yield from (("", key) for key in config)
    for section in ("inference", "evaluation", "judge", "gate", "advanced_reco"):
        yield from ((section, key) for key in config.get(section) or {})
    for provider in (config.get("providers") or {}).values():
        yield from (("providers.*", key) for key in provider)
    weights = (config.get("evaluation") or {}).get("variables") or []
    for section, items in (
        ("evaluation.variables[]", weights),
        ("prompts[]", config["prompts"]),
        ("test_cases[]", config["test_cases"]),
    ):
        yield from ((section, key) for item in items for key in item)


def test_every_config_key_has_an_example():
    used = {
        pair for path in BENCHMARKS for pair in _keys_used(main.load_config(str(path)))
    }
    known = {
        (section, key) for section, keys in validator.KNOWN_KEYS.items() for key in keys
    }
    # Collected for a command that doesn't exist yet.
    assert known - used == {("test_cases[]", "human_score")}


def test_every_example_is_in_the_index():
    index = (ROOT / "examples" / "README.md").read_text(encoding="utf-8")
    missing = [
        p.name for p in ROOT.glob("examples/*.yaml") if f"({p.name})" not in index
    ]
    assert missing == []


def test_the_weekly_model_check_reads_every_shipped_config():
    """tests/test_models_live.py runs only with the network; its reading of the
    configs, both forms of the judge included, is checked here."""
    import test_models_live

    refs = test_models_live._referenced_models()
    judge = "google/gemini-2.5-flash-lite"
    assert ("docs/configuration.md", judge) in refs  # judge: {model: …}
    assert any(source == "llm_judge.yaml" for source, _ in refs)


def test_the_jsonl_sample_runs_as_one_file(tmp_path):
    text = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    section = text.split("## Test cases from a file")[1].split("\n## ")[0]
    sample = section.split("```json\n")[1].split("```")[0]
    (tmp_path / "t.jsonl").write_text(sample, encoding="utf-8")
    config = {
        "name": "x",
        "models": ["a/b"],
        "prompts": [{"id": "v1", "template": "{{ ticket }}"}],
        "test_cases": {"file": "t.jsonl", "evaluation": "exact_match"},
    }
    expanded, _ = dataset.expand(config, str(tmp_path))
    assert validate(expanded)[0] == []


# ── docs/config-prompt.md: the prompt that writes a benchmark from tests ─────


def _config_prompt() -> str:
    text = (ROOT / "docs" / "config-prompt.md").read_text(encoding="utf-8")
    [prompt] = re.findall(
        r"^````text\n(.*?)^````$", text, flags=re.DOTALL | re.MULTILINE
    )
    return prompt


def test_the_config_prompt_offers_scorers_that_exist():
    section = _config_prompt().split("\nSCORERS")[1].split("\nRULES")[0]
    offered = {
        name
        for names in re.findall(r"^- ([a-z_ /]+):", section, flags=re.MULTILINE)
        for name in names.split(" / ")
    }
    # The two left out need a file of code, or weights to choose.
    assert offered == set(validator.KNOWN_EVAL_TYPES) - {"python", "weighted_match"}


def test_the_config_prompt_links_to_files_of_the_repository():
    raw = "https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/"
    urls = re.findall(r"https://\S+", _config_prompt())
    assert f"{REPO}#readme" in urls and len(urls) == 3
    for url in urls:
        if url != f"{REPO}#readme":
            assert url.startswith(raw) and (ROOT / url.removeprefix(raw)).is_file()


def test_both_configs_of_the_prompt_page_are_checked():
    # The format sample inside the prompt, then the example; neither warns.
    blocks = [yaml.safe_load(b) for b in _yaml_blocks("docs/config-prompt.md")]
    assert [validate(b) for b in blocks] == [([], []), ([], [])]


def test_support_triage_labels_match_its_cases():
    folder = ROOT / "benchmarks" / "support-triage"
    config = main.load_config(str(folder / "benchmark.yaml"))
    cases = config["test_cases"]
    labels = config["variables"]["labels"].split()
    defined = [
        line.split(":")[0] for line in config["variables"]["definitions"].splitlines()
    ]
    assert defined == labels
    counts = {label: 0 for label in labels}
    for case in cases:
        counts[case["expected_output"]] += 1
    assert set(counts.values()) == {15}
    assert len({case["variables"]["message"] for case in cases}) == len(cases) == 120
    # The other models are compared with these: same cases, prompt and settings.
    seen = set(config["models"])
    for name in ("more-models.yaml", "newer-versions.yaml"):
        more = main.load_config(str(folder / name))
        assert more["test_cases"] == cases
        assert more["variables"]["labels"] == config["variables"]["labels"]
        assert more["prompts"] == [p for p in config["prompts"] if p["id"] == "labels"]
        assert more["inference"] == config["inference"]
        assert more["evaluation"] == config["evaluation"]
        assert not set(more["models"]) & seen
        seen |= set(more["models"])
    # The dataset's license asks for the credit to travel with the data.
    credit = (folder / "README.md").read_text(encoding="utf-8")
    assert "PolyAI" in credit
    assert "https://creativecommons.org/licenses/by/4.0/" in credit
