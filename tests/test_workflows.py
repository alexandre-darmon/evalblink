"""The release path in .github/workflows stays the one CI exercises.

publish.yml only runs on a tag, so a broken artifact hand-off would first
show up mid-release. CI calls the same build workflow and downloads its
artifact the same way; these checks keep it that way, and keep every
publish behind the release gates.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
BUILD = "./.github/workflows/build.yml"
PUBLISH = "pypa/gh-action-pypi-publish"

# The sdist ships the tests but not .github/.
pytestmark = pytest.mark.skipif(
    not WORKFLOWS.is_dir(), reason="no .github/workflows (running from the sdist)"
)


def _load(name):
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _all():
    return {f.name: _load(f.name) for f in sorted(WORKFLOWS.glob("*.y*ml"))}


def _steps(workflow, action):
    """``(job_id, step)`` for every step of ``workflow`` using ``action``."""
    return [
        (job_id, step)
        for job_id, job in workflow["jobs"].items()
        for step in job.get("steps", [])
        if step.get("uses", "").split("@")[0] == action
    ]


def _needs(job):
    needs = job.get("needs", [])
    return {needs} if isinstance(needs, str) else set(needs)


def _uploaded():
    uploads = _steps(_load("build.yml"), "actions/upload-artifact")
    assert len(uploads) == 1, "build.yml must upload exactly one artifact"
    step = uploads[0][1]["with"]
    assert step.get("if-no-files-found") == "error"
    return step["name"], step["path"]


def test_build_workflow_is_reusable_and_builds_both_dists():
    build = _load("build.yml")
    # PyYAML reads a bare `on:` key as True; a quoted "on" stays a string.
    on = build.get(True, build.get("on"))
    assert ({on} if isinstance(on, str) else set(on)) == {"workflow_call"}
    runs = [
        s.get("run", "") for j in build["jobs"].values() for s in j.get("steps", [])
    ]
    assert "python -m build" in runs  # wheel and sdist
    assert any(r.startswith("twine check --strict") for r in runs)


def test_only_the_shared_workflow_builds_and_both_callers_use_it():
    for name, workflow in _all().items():
        if name != "build.yml":
            assert not _steps(workflow, "actions/upload-artifact"), name
    for name in ("ci.yml", "publish.yml"):
        assert _load(name)["jobs"]["build"].get("uses") == BUILD, name


def test_every_download_matches_the_uploaded_artifact():
    name, path = _uploaded()
    downloads = {
        workflow: _steps(_load(workflow), "actions/download-artifact")
        for workflow in ("ci.yml", "publish.yml")
    }
    # CI's package job, and both publish jobs.
    assert [j for j, _ in downloads["ci.yml"]] == ["package"]
    assert sorted(j for j, _ in downloads["publish.yml"]) == [
        "publish-pypi",
        "publish-testpypi",
    ]
    for workflow, steps in downloads.items():
        jobs = _load(workflow)["jobs"]
        for job_id, step in steps:
            assert step["with"] == {"name": name, "path": path}, (workflow, job_id)
            assert "build" in _needs(jobs[job_id]), (workflow, job_id)


def test_every_publish_waits_for_the_release_gates():
    """A release only uploads the shared build, after lint, tests and tag checks."""
    publishers = [
        (name, job_id)
        for name, workflow in _all().items()
        for job_id, _ in _steps(workflow, PUBLISH)
    ]
    assert sorted(publishers) == [
        ("publish.yml", "publish-pypi"),
        ("publish.yml", "publish-testpypi"),
    ]
    jobs = _load("publish.yml")["jobs"]
    assert "checks" in _needs(jobs["build"])
    runs = [s.get("run", "") for s in jobs["checks"]["steps"]]
    for gate in ("ruff check .", "ruff format --check .", "pytest -q"):
        assert gate in runs, gate
    gates = " ".join(runs)
    assert "merge-base --is-ancestor" in gates  # the tag is on main
    assert "__version__" in gates  # the tag matches the package version
    # No PyPI release before the live tests pass.
    assert {"build", "live"} <= _needs(jobs["publish-pypi"])
    assert jobs["live"]["uses"] == "./.github/workflows/live-tests.yml"
    live = _load("live-tests.yml")["jobs"]["live"]["steps"]
    assert "pytest -q --tb=short tests/test_live.py" in [s.get("run") for s in live]
    # PyPI on a v* tag push only; TestPyPI on a manual run only.
    assert jobs["publish-pypi"]["environment"] == "pypi"
    assert jobs["publish-pypi"]["if"] == (
        "github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')"
    )
    assert jobs["publish-testpypi"]["environment"] == "testpypi"
    assert jobs["publish-testpypi"]["if"] == "github.event_name == 'workflow_dispatch'"


def test_each_action_has_one_version_across_workflows():
    """CI must run the same action versions the release does."""
    versions: dict = {}
    for workflow in _all().values():
        for job in workflow["jobs"].values():
            for step in job.get("steps", []):
                action, _, ref = step.get("uses", "").partition("@")
                if ref:
                    versions.setdefault(action, set()).add(ref)
    assert {a: v for a, v in versions.items() if len(v) > 1} == {}


def test_the_action_installs_its_own_release():
    """``uses: …/evalblink@vX.Y.Z`` must run evalblink X.Y.Z, not the latest."""
    from evalblink import __version__

    action = yaml.safe_load(
        (WORKFLOWS.parent.parent / "action.yml").read_text(encoding="utf-8")
    )
    assert action["inputs"]["package"]["default"] == f"evalblink=={__version__}"
    usage = (WORKFLOWS.parent.parent / "action.yml").read_text(encoding="utf-8")
    assert f"alexandre-darmon/evalblink@v{__version__}" in usage


def test_a_release_is_checked_from_pypi_after_the_upload():
    job = _load("publish.yml")["jobs"]["verify-pypi"]
    assert _needs(job) == {"publish-pypi"}
    script = "\n".join(step.get("run", "") for step in job["steps"])
    assert "evalblink==$version" in script
    assert "examples/*.yaml benchmarks/*.yaml benchmarks/*/*.yaml" in script
    assert 'evalblink" validate' in script


def _vendor_steps():
    workflow = _load("vendors.yml")
    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]


def test_the_vendors_summary_names_what_failed():
    # `-rs` alone replaces pytest's default `-rfE`: no FAILED / ERROR line
    # would reach the summary. A required vendor without its key is an ERROR
    # (pytest.fail in a fixture), and a tally can hold only skips and errors.
    runs = [s["run"] for s in _vendor_steps() if "pytest" in s.get("run", "")]
    assert runs
    for run in runs:
        flags = next(w for w in run.split() if w.startswith("-r"))
        assert "a" in flags or {"f", "E", "s"} <= set(flags[2:]), run
    [summary] = [s["run"] for s in _vendor_steps() if s.get("name") == "Summary"]
    pattern = re.search(r'grep -E "([^"]+)" vendors\.txt', summary).group(1)
    output = [
        "FAILED tests/test_vendors_live.py::test_a_run_end_to_end[openai] - assert 0",
        "ERROR tests/test_vendors_live.py::test_judge[openai] - Failed: unset",
        "SKIPPED [1] tests/test_vendors_live.py:90: MISTRAL_API_KEY is unset",
        "1 passed, 28 skipped, 8 deselected, 7 errors in 0.61s",
        "28 skipped, 7 errors in 0.61s",
        "1 failed in 0.01s",
        "....s.F",
    ]
    shown = [line for line in output if re.search(pattern, line)]
    assert shown == [output[0], output[1], *output[3:6]]


def test_the_vendors_pull_request_filter_covers_what_the_live_tests_call():
    # A pull request changing a module the live tests import (the OpenRouter
    # model is starter.PAID_MODEL) runs them.
    workflow = _load("vendors.yml")
    on = workflow.get(True, workflow.get("on"))
    paths = set(on["pull_request"]["paths"])
    source = (WORKFLOWS.parent.parent / "tests" / "test_vendors_live.py").read_text(
        encoding="utf-8"
    )
    imported = re.search(r"^from evalblink import (.+)$", source, re.MULTILINE).group(1)
    modules = {name.strip() for name in imported.split(",")}
    assert modules
    for module in modules:
        assert f"evalblink/{module}.py" in paths, module
    assert {"examples/vendors.yaml", "tests/test_vendors_live.py"} <= paths


@pytest.mark.parametrize(
    "config, args, expected",
    [
        (
            "my benchmarks/a b.yaml",
            "--limit 5",
            ["my benchmarks/a b.yaml", "--limit", "5"],
        ),
        ("", "--dry-run", ["--dry-run"]),
        ("b.yaml", "", ["b.yaml"]),
    ],
)
def test_the_action_passes_the_config_as_one_path(config, args, expected):
    action = yaml.safe_load(
        (WORKFLOWS.parent.parent / "action.yml").read_text(encoding="utf-8")
    )
    [run] = [s["run"] for s in action["runs"]["steps"] if s.get("id") == "run"]
    [line] = [x for x in run.splitlines() if x.strip().startswith("evalblink run")]
    command = line.split("|")[0].replace("evalblink run", "printf '%s\\n'")
    bash = "bash"
    if os.name == "nt":  # Git's, as in the Actions; plain "bash" is WSL's
        bash = Path(shutil.which("git")).parent.parent / "bin" / "bash.exe"
    done = subprocess.run(
        [bash, "-c", command],
        env={**os.environ, "CONFIG": config, "ARGS": args},
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.splitlines() == expected


def test_ci_covers_the_claimed_pythons_and_every_system():
    project = (WORKFLOWS.parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    claimed = re.findall(r"Python :: (3\.\d+)", project)
    matrix = _load("ci.yml")["jobs"]["test"]["strategy"]["matrix"]
    assert matrix["python-version"] == [claimed[0], claimed[-1]]
    systems = {*matrix["os"], *(extra["os"] for extra in matrix["include"])}
    assert systems == {"ubuntu-latest", "windows-latest", "macos-latest"}
