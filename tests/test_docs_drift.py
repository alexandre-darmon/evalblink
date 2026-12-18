"""Drift guards: docs, shipped benchmarks and the CLI must agree with the code.

Offline. Catches a README/PRD example that no longer validates, a shipped
benchmark that breaks, or a flag documented in the CLI reference that the
parser doesn't have.
"""

from __future__ import annotations

import argparse
import re
import shlex
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

from evalblink import main, validator
from evalblink.validator import validate

ROOT = Path(__file__).resolve().parent.parent
DOCS = [
    "README.md",
    "PRD.md",
    *sorted(str(p.relative_to(ROOT)) for p in ROOT.glob("docs/**/*.md")),
]
# The shipped configs: one per evaluation mode, one per setup.
BENCHMARKS = sorted([*ROOT.glob("benchmarks/*.yaml"), *ROOT.glob("examples/*.yaml")])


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
    """`evalblink ...` lines from the reference's command list."""
    text = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
    section = text.split("\n## Commands\n", 1)[1]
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


@pytest.mark.skipif(
    not (ROOT / "docs" / "assets").is_dir(), reason="the sdist ships no docs/assets"
)
def test_visuals_exist_and_are_self_contained():
    text = "".join((ROOT / doc).read_text(encoding="utf-8") for doc in DOCS)
    images = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", text)
    badges = [url for _, url in images if not url.endswith(".svg")]
    badges += [url for _, url in images if "/badge.svg" in url]
    images = [(alt, url) for alt, url in images if url not in badges]
    base = (
        "https://raw.githubusercontent.com/alexandre-darmon/evalblink/main/docs/assets/"
    )
    assert len(images) == 4
    for alt, url in images:
        assert alt, url
        # Absolute: PyPI shows the README without the repo around it.
        assert url.startswith(base), url
        svg = (ROOT / "docs" / "assets" / url.removeprefix(base)).read_text("utf-8")
        ET.fromstring(svg)  # well-formed
        # An SVG in <img> can't load anything, so nothing may depend on it.
        assert not re.search(
            r"<script|<text|<image|<style|https?://(?!www\.w3\.org)", svg
        )


# ── Every config key and CLI option is documented ────────────────────────────

REFERENCE = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
# Sections whose keys the reference names in full (`inference.seed`).
_QUALIFIED = {"": "{}", "inference": "inference.{}", "evaluation": "evaluation.{}"}
_QUALIFIED |= {"prompts[]": "prompts[].{}", "test_cases[]": "test_cases[].{}"}
_QUALIFIED["advanced_reco"] = "advanced_reco.{}"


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
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert option in REFERENCE or option in readme, f"evalblink {name} {option}"


# ── Key lists that claim to be complete ──────────────────────────────────────


def _every_key_block() -> str:
    """The reference's annotated `# benchmark.yaml — every key` config."""
    start = REFERENCE.index("# benchmark.yaml — every key")
    return REFERENCE[start : REFERENCE.index("```", start)]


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


# ── Every config key has an example ──────────────────────────────────────────


def _keys_used(config):
    """(section, key) pairs a config sets, for the sections of KNOWN_KEYS."""
    yield from (("", key) for key in config)
    for section in ("inference", "evaluation", "gate", "advanced_reco"):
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


# ── Links between the docs ───────────────────────────────────────────────────

REPO = "https://github.com/alexandre-darmon/evalblink"
LINKED = [*DOCS, "examples/README.md", "CONTRIBUTING.md"]


def _anchors(path):
    """The anchors GitHub gives the headings of a Markdown file."""
    text = re.sub(
        r"^(`{3,}).*?^\1",
        "",
        path.read_text(encoding="utf-8"),
        flags=re.MULTILINE | re.DOTALL,
    )
    found = set()
    for title in re.findall(r"^#{1,6} (.+)$", text, flags=re.MULTILINE):
        slug = re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")
        n = 0
        while (name := f"{slug}-{n}" if n else slug) in found:
            n += 1
        found.add(name)
    return found


def _broken_links(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    for url in re.findall(r"\]\(([^)\s]+)\)", text):
        target, _, anchor = url.partition("#")
        if target == REPO:
            path = ROOT / "README.md"
        elif match := re.match(rf"{REPO}/(?:blob|tree)/main/(.+)", target):
            path = ROOT / match.group(1)
        elif "://" in target:
            continue
        else:
            path = ((ROOT / doc).parent / target) if target else ROOT / doc
        if (
            not path.exists()
            or anchor
            and anchor != "readme"
            and anchor not in _anchors(path)
        ):
            yield url


@pytest.mark.skipif(
    not (ROOT / ".github").is_dir(), reason="the sdist lacks some linked files"
)
@pytest.mark.parametrize("doc", LINKED)
def test_links_between_the_docs_lead_somewhere(doc):
    assert list(_broken_links(doc)) == []


def test_readme_links_work_on_pypi():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    urls = re.findall(r"\]\(([^)\s]+)\)", readme)
    assert [url for url in urls if not url.startswith("https://")] == []
