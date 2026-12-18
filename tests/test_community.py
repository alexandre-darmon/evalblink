"""The community files GitHub reads stay well-formed and in step with the package.

The issue forms and their config only exist in the repository (the sdist ships
no .github/), so those checks skip there, like tests/test_workflows.py.
"""

import re
from pathlib import Path

import pytest
import yaml

from evalblink import __version__

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / ".github" / "ISSUE_TEMPLATE"
CITATION = ROOT / "CITATION.cff"
REPO = "https://github.com/alexandre-darmon/evalblink"
FORMS = ("bug_report.yml", "feature_request.yml")

needs_templates = pytest.mark.skipif(
    not TEMPLATES.is_dir(), reason="no .github/ISSUE_TEMPLATE (running from the sdist)"
)
needs_citation = pytest.mark.skipif(not CITATION.is_file(), reason="no CITATION.cff")


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _pyproject(key):
    """A one-line string, or a list of strings, from pyproject.toml's [project]."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    one = re.search(rf'^{key} = "(.+)"$', text, re.MULTILINE)
    if one:
        return one[1]
    block = re.search(rf"^{key} = \[(.*?)^\]", text, re.MULTILINE | re.DOTALL)[1]
    return re.findall(r'"([^"]+)"', block)


@needs_templates
@pytest.mark.parametrize("name", FORMS)
def test_issue_forms_are_valid(name):
    form = _load(TEMPLATES / name)
    assert isinstance(form, dict)
    for key in ("name", "description", "body"):
        assert form.get(key), f"{name}: missing {key}"
    ids = []
    for element in form["body"]:
        assert element.get("type"), f"{name}: a body element has no type"
        assert element["type"] in {
            "markdown",
            "input",
            "textarea",
            "dropdown",
            "checkboxes",
        }
        assert element.get("attributes"), f"{name}: {element['type']} has no attributes"
        if element["type"] != "markdown":
            assert element.get("id"), f"{name}: {element['type']} has no id"
            assert element["attributes"].get("label")
            ids.append(element["id"])
    assert len(ids) == len(set(ids)), f"{name}: duplicate ids"


@needs_templates
def test_bug_form_asks_what_a_report_needs():
    ids = {e.get("id") for e in _load(TEMPLATES / "bug_report.yml")["body"]}
    assert {"version", "python", "os", "connection", "command", "config"} <= ids
    assert {"happened", "expected"} <= ids
    assert "fix" in _load(TEMPLATES / "bug_report.yml")["labels"]  # the repo's label


@needs_templates
def test_feature_form_asks_the_problem_first():
    form = _load(TEMPLATES / "feature_request.yml")
    ids = [e["id"] for e in form["body"] if "id" in e]
    assert ids[:3] == ["problem", "proposal", "alternatives"]
    assert "feat" in form["labels"]


@needs_templates
def test_issue_config_links_to_this_repo():
    config = _load(TEMPLATES / "config.yml")
    assert config["blank_issues_enabled"] is False
    links = config["contact_links"]
    assert links
    for link in links:
        assert link.get("name") and link.get("about")
        assert link["url"].startswith(REPO + "/")
    urls = {link["url"] for link in links}
    assert f"{REPO}/discussions" in urls
    assert f"{REPO}/security/advisories/new" in urls


@needs_citation
def test_citation_matches_the_package():
    citation = _load(CITATION)
    assert citation["cff-version"] == "1.2.0"
    assert citation["title"] == "evalblink"
    assert citation["type"] == "software"
    assert citation["version"] == __version__
    assert citation["abstract"] == _pyproject("description")
    assert citation["keywords"] == _pyproject("keywords")
    assert citation["license"] == "MIT"
    assert citation["repository-code"] == REPO
    assert citation["authors"]


@needs_citation
def test_citation_date_is_the_release_date():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    dated = re.search(
        rf"^## \[{re.escape(__version__)}\] — (\d{{4}}-\d{{2}}-\d{{2}})$",
        changelog,
        re.MULTILINE,
    )
    assert dated, f"CHANGELOG.md has no dated section for {__version__}"
    assert str(_load(CITATION)["date-released"]) == dated[1]


def test_no_tracked_file_holds_a_home_directory_path():
    """A macOS home directory path never ships in the repo (spec S10)."""
    import subprocess

    try:
        tracked = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=True,
        ).stdout.split(b"\0")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    needle = ("/" + "Users" + "/").encode()
    found = []
    for name in filter(None, tracked):
        path = ROOT / name.decode()
        if path.is_file() and needle in path.read_bytes():
            found.append(name.decode())
    assert found == []
