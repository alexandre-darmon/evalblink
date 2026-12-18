"""The benchmark ``advanced-reco --variants`` writes: the original config with
the variant prompts added.

Pure text work (no I/O beyond :func:`numbered_path`'s existence check): the
original YAML text is kept as it is — comments, test cases, a
``test_cases: {file: …}`` reference — and the variants are inserted at the end
of its top-level ``prompts:`` block list, each with comments (strategy, length
against the base, rationale, possible leaks). When that block can't be located
safely (flow style, an anchor, an odd layout), :func:`dump` writes the whole
document again with ``yaml.safe_dump``, without the comments. ``main`` checks
the result by loading it like ``load_config`` before writing anything.
"""

from __future__ import annotations

import os
import re
import textwrap

import yaml

COMMENT_WIDTH = 88

# The top-level `prompts:` key with nothing after it but a comment.
_PROMPTS_KEY = re.compile(r"prompts[ \t]*:(?:[ \t]+#[^\n]*)?[ \t]*\r?\n?")
# A block-list item: its dash's indentation and the spaces after the dash.
_ITEM = re.compile(r"( *)-( +)\S")
# A column-0 line that ends a top-level block: a key, `---` or `...`.
_DOC_MARK = re.compile(r"(---|\.\.\.)(\s|$)")


def default_path(config_path) -> str:
    """``<stem>.variants.yaml`` next to the config."""
    stem = os.path.splitext(os.path.basename(config_path))[0]
    return os.path.join(os.path.dirname(config_path), f"{stem}.variants.yaml")


def numbered_path(config_path) -> str:
    """:func:`default_path`, or the first free ``<stem>.variants-N.yaml``
    (N ≥ 2): ``run``'s ``auto`` never overwrites a file."""
    path = default_path(config_path)
    n = 1
    while os.path.lexists(path):
        n += 1
        stem = os.path.splitext(os.path.basename(config_path))[0]
        path = os.path.join(os.path.dirname(config_path), f"{stem}.variants-{n}.yaml")
    return path


def out_problem(out, config_path) -> str | None:
    """Why ``--out`` can't be the variants file, or ``None``: it must sit in
    the config's directory (the config's relative paths are read from there)
    and must not be the config itself."""
    here = os.path.realpath(os.path.dirname(os.path.abspath(config_path)))
    there = os.path.realpath(os.path.dirname(os.path.abspath(out)))
    if here != there:
        folder = os.path.dirname(config_path) or "."
        return (
            f"--out must be in the config's directory ({folder}): the benchmark's"
            " relative paths (a test-case file, python scorers, a ca_bundle) are"
            " read from there"
        )
    if os.path.isdir(out):
        return f"{out} is a directory — pass a file path"
    if os.path.exists(out) and os.path.samefile(out, config_path):
        return f"{out} is the benchmark itself — pass another path"
    return None


def _clean(text) -> str:
    """One comment's text: every line break or control character a space (a
    YAML comment ends at a line break, U+2028 included)."""
    return "".join(c if c.isprintable() else " " for c in text)


def comment_lines(text, indent=0, prefix="") -> list:
    """``text`` as YAML comment lines of about :data:`COMMENT_WIDTH` columns;
    the lines after the first are indented under ``prefix``."""
    pad = " " * indent
    width = max(20, COMMENT_WIDTH - indent - 2)
    wrapped = textwrap.wrap(
        _clean(text),
        width=width,
        initial_indent=prefix,
        subsequent_indent=" " * len(prefix),
        break_long_words=False,
        break_on_hyphens=False,
    )
    return [f"{pad}# {line}".rstrip() for line in wrapped] or [f"{pad}#"]


def _scalar(value) -> str:
    """``value`` as a one-line YAML scalar."""
    style = '"' if isinstance(value, str) and "\n" in value else None
    out = yaml.safe_dump(
        value, allow_unicode=True, width=float("inf"), default_style=style
    )
    out = out.removesuffix("...\n").rstrip("\n")
    if "\n" in out:  # never expected; double quotes always fit on one line
        out = yaml.safe_dump(
            value, allow_unicode=True, width=float("inf"), default_style='"'
        ).rstrip("\n")
    return out


def _literal_ok(text) -> bool:
    """Whether ``text`` round-trips as a literal ``|`` / ``|-`` block: several
    lines, printable, no leading space, no trailing whitespace on a line, at
    most one final newline."""
    return (
        "\n" in text
        and not text.endswith("\n\n")
        and not text.startswith((" ", "\t", "\n"))
        and all(c in "\n\t" or c.isprintable() for c in text)
        and all(line == line.rstrip(" \t") for line in text.split("\n"))
    )


def _value_lines(key, value, indent) -> list:
    """``key: value`` lines at ``indent`` (the key's column) for the text
    after the key's own indentation."""
    if isinstance(value, str) and _literal_ok(value):
        chomp = "" if value.endswith("\n") else "-"
        body = value.removesuffix("\n")
        pad = " " * (indent + 2)
        return [f"{key}: |{chomp}"] + [
            f"{pad}{line}" if line else "" for line in body.split("\n")
        ]
    return [f"{key}: {_scalar(value)}"]


def item_lines(prompt, indent=2, offset=2) -> list:
    """One block-list item for ``prompt`` (``id``, ``template``, ``system``):
    the dash at ``indent``, its keys ``offset`` columns further."""
    lines = []
    keys = [k for k in ("id", "template", "system") if prompt.get(k) is not None]
    for n, key in enumerate(keys):
        lead = (
            " " * indent + "-" + " " * (offset - 1)
            if n == 0
            else " " * (indent + offset)
        )
        first, *rest = _value_lines(key, prompt[key], indent + offset)
        lines += [lead + first, *rest]
    return lines


def _lines(text) -> list:
    """``text`` split after each ``\\n`` only (``splitlines`` also splits on
    characters a quoted YAML scalar may hold)."""
    return re.findall(r"[^\n]*\n|[^\n]+$", text)


def _locate(lines):
    """``(insert_at, indent, offset)`` for a new item of the top-level
    ``prompts:`` block list, or ``None`` when it can't be found safely."""
    starts = [i for i, line in enumerate(lines) if _PROMPTS_KEY.fullmatch(line)]
    if len(starts) != 1:
        return None
    start = starts[0]
    end = len(lines)
    for i in range(start + 1, len(lines)):
        line = lines[i]
        head = line[:1]
        if head in ("", " ", "\n", "\r", "#"):
            continue
        if head == "-" and not _DOC_MARK.match(line):
            continue
        end = i
        break
    body = [
        i
        for i in range(start + 1, end)
        if lines[i].strip() and not lines[i].lstrip(" ").startswith("#")
    ]
    if not body:
        return None
    first = _ITEM.match(lines[body[0]])
    if not first:
        return None
    indent = len(first.group(1))
    offset = 1 + len(first.group(2))
    for i in body:
        line = lines[i]
        if "\t" in line[: len(line) - len(line.lstrip(" \t"))]:
            return None  # a tab in an indentation
        if len(line) - len(line.lstrip(" ")) < indent:
            return None
    # After the last line of the block that isn't a column-0 comment.
    last = max(
        i
        for i in range(start + 1, end)
        if lines[i].strip() and not lines[i].startswith("#")
    )
    return last + 1, indent, offset


# Opens the header comment: `run`'s `advanced_reco.auto` writes no variants of
# a file that holds it (:func:`is_generated`), so runs never chain new files.
MARK = "Prompt variants written by evalblink advanced-reco"
_MARK_LINE = re.compile(r"^[ \t]*#[ \t]*" + re.escape(MARK), re.MULTILINE)


def is_generated(text) -> bool:
    """Whether ``text`` (a benchmark's YAML) was written by ``--variants``:
    one of its comment lines starts with :data:`MARK`."""
    return bool(_MARK_LINE.search(text))


def header(run_id, model, base, auto=False, edited=False) -> list:
    """The comment that heads the variants (before the indentation). With
    ``auto`` (the config asks ``run`` for variants), a line saying that
    running this file writes none. ``edited``: the config's base prompt is no
    longer the one that ran, which the variants start from."""
    lines = [
        f"{MARK} from run {run_id} with {model}, base prompt '{base}'.",
        (
            "⚠ They were written from the results of these same test cases: a gain"
            " here may not carry over. Confirm it on new inputs before shipping."
        ),
    ]
    if edited:
        lines.append(
            f"⚠ They start from the version of '{base}' that ran: it was edited"
            " since, so it differs from the one in this file."
        )
    if auto:
        lines.append(
            "advanced_reco.auto writes no variants of this file when it runs"
            " (this comment marks it): to vary it again, run"
            " `evalblink advanced-reco <this file> --variants N`."
        )
    return lines


def entry_comments(entry) -> list:
    """The comment texts of one variant: strategy and length, rationale,
    possible leaks."""
    texts = [f"{entry['id']}: {entry['strategy']}, {entry['length']}"]
    if entry.get("rationale"):
        texts.append(entry["rationale"])
    for leak in entry.get("leaks") or []:
        texts.append(
            f"⚠ possible leak of test case '{leak['case']}': \"{leak['text']}\""
        )
    return texts


def insert(text, entries, head) -> str | None:
    """``text`` with ``entries`` (``{prompt, id, strategy, length, rationale,
    leaks}``) inserted at the end of the top-level ``prompts:`` block list,
    after the ``head`` comment texts; ``None`` when that list can't be located
    safely."""
    lines = _lines(text)
    found = _locate(lines)
    if found is None:
        return None
    at, indent, offset = found
    nl = "\r\n" if lines[0].endswith("\r\n") else "\n"
    new = [""]
    for t in head:
        new += comment_lines(t, indent)
    for entry in entries:
        new.append("")
        for t in entry_comments(entry):
            new += comment_lines(t, indent)
        new += item_lines(entry["prompt"], indent, offset)
    before = lines[:at]
    if before and not before[-1].endswith("\n"):
        before[-1] += nl
    return (
        "".join(before) + "".join(f"{line}{nl}" for line in new) + "".join(lines[at:])
    )


def dump(data, entries, head, source) -> str:
    """The fallback: the raw config ``data`` with the variants appended to its
    prompts, written again by ``yaml.safe_dump`` under a comment saying the
    comments of ``source`` were not preserved."""
    data = dict(data)
    data["prompts"] = list(data["prompts"]) + [e["prompt"] for e in entries]
    top = [
        *head,
        (
            f"The comments and layout of {source} were not preserved: its prompts:"
            " block could not be edited in place."
        ),
    ]
    for entry in entries:
        top += entry_comments(entry)
    lines = [line for t in top for line in comment_lines(t)]
    body = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    return "\n".join(lines) + "\n" + body
