"""`evalblink demo`: a recorded run replayed offline, with nothing written."""

from __future__ import annotations

import importlib.resources
import json
import re
import time
from pathlib import Path

import pytest

from evalblink import compare, main

SHIPPED = Path(main.__file__).parent / "data" / main.DEMO_RECORD


def _demo(capsys):
    with pytest.raises(SystemExit) as exc:
        main.main(["demo"])
    out, err = capsys.readouterr()
    return exc.value.code, out, err


def test_demo_replays_the_shipped_run_offline_and_writes_nothing(
    tmp_path, monkeypatch, capsys
):
    """conftest's network block fails any HTTP attempt; the cwd stays empty."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    started = time.perf_counter()
    code, out, err = _demo(capsys)
    elapsed = time.perf_counter() - started
    assert code == 0
    assert elapsed < 2, f"demo took {elapsed:.2f} s"
    assert list(tmp_path.iterdir()) == []  # no results/, no .evalblink_cache/
    record = compare.load_record(SHIPPED)
    lines = out.rstrip("\n").splitlines()
    date = main._long_date(record["timestamp"])
    assert lines[0] == f"Replaying a recorded run from {date}. No API call is made."
    assert lines[-1] == "Try it on your data: evalblink init"
    flat = "".join(out.split())  # the table may fold long ids over two lines
    for combo in record["results"]:
        assert "".join(combo["model"].split()) in flat
    assert "RECOMMENDATION" in out
    assert "saved to" not in out + err  # nothing is saved


def test_demo_shows_the_pipeline_error_warning_when_the_record_has_one(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    record = compare.load_record(SHIPPED)
    errors = sum(combo["errors"] for combo in record["results"])
    _, out, _ = _demo(capsys)
    assert ("hit a pipeline error" in out) == bool(errors)


def test_demo_never_points_to_a_report_it_did_not_write(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _, out, _ = _demo(capsys)
    assert "Markdown report" not in out


def _shipped_with(monkeypatch, tmp_path, record):
    data = tmp_path / "pkg" / "data"
    data.mkdir(parents=True)
    (data / main.DEMO_RECORD).write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(importlib.resources, "files", lambda package: data.parent)


def test_demo_replays_an_older_record_without_error_counts(
    tmp_path, monkeypatch, capsys
):
    """A schema 0/1 record has no per-combo `errors` / `scored`: the warning
    counts the unscored cases instead of crashing."""
    record = json.loads(SHIPPED.read_text(encoding="utf-8"))
    errors = sum(combo["errors"] for combo in record["results"])
    for combo in record["results"]:
        combo.pop("errors", None)
        combo.pop("scored", None)
    record["schema_version"] = 1
    _shipped_with(monkeypatch, tmp_path, record)
    monkeypatch.chdir(tmp_path)
    code, out, _ = _demo(capsys)
    assert code == 0
    assert out.rstrip("\n").splitlines()[-1] == "Try it on your data: evalblink init"
    assert (f"{errors} of " in out) == bool(errors)


def test_the_date_comes_from_the_record_timestamp():
    assert main._long_date("2026-12-18_072551") == "18 December 2026"
    assert main._long_date("2027-03-01_000000-2") == "1 March 2027"
    assert main._long_date("sometime") == "sometime"


def test_a_damaged_record_exits_with_one_line(monkeypatch, capsys, tmp_path):
    bad = tmp_path / "data"
    bad.mkdir()
    (bad / main.DEMO_RECORD).write_text('{"benchmark": 3}', encoding="utf-8")
    monkeypatch.setattr(importlib.resources, "files", lambda package: tmp_path)
    with pytest.raises(SystemExit) as exc:
        main.main(["demo"])
    assert "can't be read" in str(exc.value)
    assert "\n" not in str(exc.value)


def test_the_shipped_record_is_small_and_a_valid_run_record():
    assert SHIPPED.stat().st_size < 200 * 1024
    record = compare.load_record(SHIPPED)
    assert record["results"]
    # The package resource is the same file (what a wheel install reads).
    resource = importlib.resources.files("evalblink") / "data" / main.DEMO_RECORD
    assert json.loads(resource.read_text(encoding="utf-8")) == json.loads(
        SHIPPED.read_text(encoding="utf-8")
    )


def test_the_shipped_record_holds_nothing_machine_specific():
    """No absolute path anywhere, and run_id is a basename."""
    record = json.loads(SHIPPED.read_text(encoding="utf-8"))
    assert "/" not in record["run_id"] and "\\" not in record["run_id"]

    def strings(value):
        if isinstance(value, dict):
            for item in value.values():
                yield from strings(item)
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)
        elif isinstance(value, str):
            yield value

    for text in strings(record):
        assert not text.startswith(("/", "~")), text
        assert ":\\" not in text
        assert not re.search(r"/(?:home|Users)/", text), text


def test_the_quickstart_starts_with_demo(capsys):
    with pytest.raises(SystemExit):
        main.main([])
    out = capsys.readouterr().out
    quickstart = out.split("QUICKSTART", 1)[1].strip().splitlines()
    assert quickstart[0].split()[:2] == ["evalblink", "demo"]


def test_demo_says_a_small_test_set_shows_only_large_differences(
    tmp_path, monkeypatch, capsys
):
    record = json.loads(SHIPPED.read_text(encoding="utf-8"))
    ids = {tc["id"] for combo in record["results"] for tc in combo["test_cases"]}
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        main.main(["demo"])
    out = capsys.readouterr().out
    note = main._small_sample_note(record["results"])
    assert (note in out) == (len(ids) < main.SMALL_SAMPLE)
