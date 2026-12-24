"""The evaluators: the text checks (exact_match, contains, not_contains,
regex), json_match, json_schema, user-written Python scorers, weighted_match
and llm_judge.

Pure scoring logic (a Python scorer runs the user's own code). ``evaluate_llm_judge`` makes an API call, but it receives
the ``httpx.Client`` as a parameter rather than creating one — that keeps this
module testable in isolation and free of any runner dependency.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import re
import threading
import unicodedata
from itertools import accumulate, repeat

import httpx
import jsonschema

from . import providers
from .openrouter import is_number, openrouter_request
from .schemas import DEFAULT_JUDGE_MAX_TOKENS


def _extract_json(raw):
    """Parse JSON from a model response, tolerating a markdown code fence.

    Models often wrap JSON in ```` ```json … ``` ````. Strip a leading/trailing
    fence before parsing so both the judge and weighted_match accept fenced output.
    Raises ``json.JSONDecodeError`` if the stripped text still isn't valid JSON
    — including JSON Python refuses to build (nested thousands deep, or an
    integer literal past the 4300-digit int-conversion limit).
    """
    text = raw.strip()
    if text.startswith("```"):
        # Strip the opening fence (with optional language tag) and the closing fence,
        # whether or not they sit on their own lines.
        text = re.sub(r"^```[a-zA-Z0-9]*\s*", "", text)
        # Not re.sub(r"\s*```$"), which is quadratic in a run of whitespace.
        text = text.removesuffix("```").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise
    except (RecursionError, ValueError) as exc:  # "[[[[…" / a 5000-digit int
        raise json.JSONDecodeError(f"unparseable JSON ({exc})", text, 0) from None


_DECODER = json.JSONDecoder()
# Where a verdict can start: "{" then a key, or a "{" that ends the reply (cut
# off right after it). The scan reads only the end of the reply (where the
# verdict is), from the end, and tries a bounded number of starts, so a
# degenerate reply ("{"a":{"a":…", a repetition loop) can't hold a worker
# thread: each failed parse builds an error that counts lines up to it.
_VERDICT_START = re.compile(r'\{\s*(?:"|\Z)')
_VERDICT_SCAN = 32_768
_VERDICT_MAX_TRIES = 1_000
# A markdown fence line, as in CommonMark: a run of 3+ backticks or tildes at
# the start of a line (up to 3 spaces of indent; a tab is 4 columns, so a
# tab-indented one is indented code), then the rest of the line, which can't
# hold a backtick after backticks ("```json``` is…" starts with inline code).
# A ``` inside a sentence ("omits the ``` fence") is prose.
_FENCE_LINE = re.compile(r"(?m)^ {0,3}(`{3,}(?=[^`\n]*$)|~{3,})(.*)")
# A fence that opens right before an object, at the end of a line of text
# ("Score: 5/5```json"). A line that starts with ``` is no line of text: a
# fence line there (a block's closing ``` too) is followed by _open_fence, and
# a tab-indented one is indented code.
_FENCE_BEFORE = re.compile(r"```[\w.+-]*\Z")
# A ``` right after the object, on its line, and the rest of that line.
_FENCE_AFTER = re.compile(r"[ \t]*(`{3,})(.*)")
# A language tag glued to a fence ("```json").
_TAG = re.compile(r"[\w.+-]+")
# How the text after the last object ends when the reply is cut off before
# the next one began: a label ("Final verdict:", "**Verdict:**"), an inline
# fence opener ("Final verdict ```json", "Final verdict: ```"), the start of
# one ("Final verdict:\n``", "~~"), or a "[" (a verdict in a list).
_CUT_END = re.compile(
    r"(?i)(?:(?:```|~~~)[ \t]*json\w*|:[*_]*(?:\s*(?:```|~~~)|\s+(?:``?|~~?))?|\[)\Z"
)
# A naive brace count (strings ignored), to tell which object holds which.
_BRACES = {"{": 1, "}": -1}
# What comes right before an object that is a value inside a structure: a
# key's colon ('"criteria": [' too) or the comma after an object in a list.
_VALUE_BEFORE = re.compile(r"(?:[\"']\s*:\s*\[?|\}\s*,)\s*\Z")
# An object that starts like a verdict but isn't JSON: a single-quoted or
# bare key, a comment, or an invisible character before the key ("{'score':
# 4}", "{score: 4}", "{ // final", "{<U+200B>"score""). After the last object
# that parses, it is a final verdict that replaces it.
_LOOSE_START = re.compile(
    r"\{\s*(?:'[^'\n]*'\s*:|[A-Za-z_]\w*\s*:|//|/\*|[\u200b-\u200d\u2060\ufeff])"
)


def _closes(line, fence):
    """Whether fence line ``line`` closes a block opened by ``fence``: the same
    character, at least as many, and nothing else on the line."""
    run, rest = line[1], line[2]
    return run[0] == fence[0] and len(run) >= len(fence) and not rest.strip()


def _announces(text) -> bool:
    """Whether ``text`` ends in a label for what follows ("Final verdict:",
    "**Verdict:**")."""
    return text.rstrip().rstrip("*_").endswith(":")


def _open_fence(text, stop=None, start=0, fence=None):
    """The fence of the block left open by the fence lines from ``start`` on
    that start before ``stop`` (``None`` when none is; ``fence`` is the one
    open at ``start``), and the last of those lines.

    As in CommonMark, a fence line opens a block, and only a fence line of at
    least as many of the same character and nothing else closes it: inside a
    block, a ```` ```python ```` line is content.
    """
    last = None
    for line in _FENCE_LINE.finditer(text, start):
        if stop is not None and line.start() >= stop:
            break
        if fence is None:
            fence = line[1]
        elif _closes(line, fence):
            fence = None
        last = line
    return fence, last


def _held(text, failed, begin):
    """Whether the object at ``begin`` is held by a start before it that
    doesn't parse (``failed``: ``(start, error position)`` pairs), and if so
    whether that start is still open at the end of ``text``.

    Returns ``None`` (not held), ``False`` (held by an object that is complete
    but broken: a verdict quoting another one without escaping its quotes) or
    ``True`` (held by one never closed: the reply looks cut off). A start
    holds the object when its parse ran into the object, or when its braces,
    counted naively (strings ignored), are still open where the object starts
    and close after it. A start whose braces never close and whose parse
    failed before the object (an abandoned draft, a truncated JSON quoted
    from the candidate) doesn't hold it.
    """
    before = [(at, pos) for at, pos in failed if at < begin]  # from the end
    if not before:
        return None
    depth = list(accumulate(map(_BRACES.get, text, repeat(0))))
    after = min(depth[begin:])
    low, stop, held = math.inf, begin, None
    for at, pos in before:
        low, stop = min(low, min(depth[at:stop])), at
        inside = low >= depth[at]  # its braces are still open at the object
        if pos > begin or inside and after < depth[at]:
            held = held or inside and after >= depth[at]
    return held


def _last_object(raw):
    """The last top-level JSON object in the end of ``raw``, and what follows.

    Returns ``(value, problem, cut, final)``: ``value`` is ``None`` when no
    object parses; ``problem`` says why that object can't be the verdict
    though it parses (an object that starts after it and doesn't parse, or
    one before it that doesn't parse and holds it, see :func:`_held`; a
    key's colon or a ``},`` right before it, which makes it a value in a
    structure that doesn't parse; an ending in :data:`_CUT_END`; or a markdown fence opened after it and never
    closed), else ``None``; ``cut`` is whether the reply looks cut off (a
    problem other than a broken object holding it, or the object's own block
    never closed); ``final`` is whether nothing follows it but whitespace,
    and fence characters if it is in a block of its own (its closing fence).

    The object sits in a fenced block when one is open before it (following
    the fence lines of the whole reply, not only the scanned end; see
    :func:`_open_fence`), when a ```` ``` ```` ends the line of text right
    before it, or when it sits right between a fence line and a closing one
    (```` ```\\n{…}\\n``` ````, whatever came before: judges nest quoted fences
    badly). If the last fence line before the object is right before it or a
    short line up (a label, a comment, a ``[``), the block's first closing
    fence line after the object closes it, even after some text; a block
    opened further up (a quoted reply cut off mid-code) is closed by a fence
    line right after the object, or by one that more text follows. Any other
    fence line after the object opens a block that must be closed, and so
    does a closing one after a label (``Final verdict:``); inside the
    object's own block only a ```` ```json ```` line opens one (a new
    verdict), the rest is content. After an object whose block is closed (or
    in no block), a bare fence line (no info string) left open is a stray closing fence or a rule
    (``~~~~~~``), and the fence lines after it are read on their own, unless
    a label announces it or it ends the reply after more text
    (``Let me reconsider.\\n```\\n``). Only fence lines count, so a
    ```` ``` ```` in a sentence or in one of the object's strings changes
    nothing.
    """
    text = raw[-_VERDICT_SCAN:]
    starts = [m.start() for m in _VERDICT_START.finditer(text)]
    # From the end: the first object that parses is the last one; an earlier
    # start whose object ends at or after it contains it (the verdict around a
    # nested object). Starts that don't parse are remembered, with where they
    # fail: one after the verdict means the reply ends in an unfinished
    # object, and one before it may hold it (see _held).
    value = begin = end = None
    failed = []
    for at in reversed(starts[-_VERDICT_MAX_TRIES:]):
        try:
            found, stop = _DECODER.raw_decode(text, at)
        except (ValueError, RecursionError) as exc:
            failed.append((at, getattr(exc, "pos", -1)))
            continue
        if value is None or stop >= end:
            value, begin, end = found, at, stop
    if value is None:
        return None, None, False, False
    if any(at >= end for at, _ in failed) or _CUT_END.search(
        text[end:].rstrip()[-80:]
    ):  # An unfinished object, or a label ("Final verdict:") with nothing after.
        return value, "the reply looks cut off after its last object", True, False
    if _LOOSE_START.search(text, end):  # a final verdict that isn't JSON
        return value, "the reply ends in an object that isn't valid JSON", False, False
    held = _held(text, failed, begin)
    if held is None and _VALUE_BEFORE.search(text[max(0, begin - 256) : begin]):
        held = False  # a value in a structure that doesn't parse
    if held is not None:
        problem = "the reply's last object is inside one that doesn't parse"
        return value, problem, held, False
    offset = len(raw) - len(text)
    fence, last = _open_fence(raw, offset + begin)
    gap = raw[last.end() : offset + begin].strip() if last else None
    near = gap is not None and "\n" not in gap and len(gap) <= 64
    before = text[:begin].rstrip()
    line = before[before.rfind("\n") + 1 :]
    inline = not line.lstrip().startswith("```") and _FENCE_BEFORE.search(line[-64:])
    if fence is None and inline:  # "Score: 5/5```json"
        fence, near = "```", True
    glued = _FENCE_AFTER.match(text, end)  # "{…}```", on the object's line
    tight = _FENCE_LINE.search(text, end)  # the next fence line, if right after
    if tight and text[end : tight.start()].strip():
        tight = None
    if fence is None and gap == "":  # "```\n{…}\n```" after misnested quotes
        bare = glued and not glued[2].strip()
        fence = last[1] if bare or tight and _closes(tight, last[1]) else None
    own = fence  # the object's own block, if any
    rest = text[end:]  # all a reply that used its whole budget may end in
    final = (
        not rest.strip() or own and not rest.replace("`", "").replace("~", "").strip()
    )
    inner = None  # a block opened after the object
    if glued:
        tag = glued[2].rstrip()
        if not _TAG.fullmatch(tag):
            fence = None  # "{…}```": the end of the object's block, if any
        elif fence is None or tag.lower().startswith("json"):
            inner = glued[1]  # "{…}```json": a new block
    far, opened, opener = fence is not None and not near, inner, None
    for line in _FENCE_LINE.finditer(text, end):  # from the next line on
        if inner is not None:
            if _closes(line, inner):
                inner = None
        elif fence is not None and _closes(line, fence):
            if tight and line.start() == tight.start():
                fence = None
            elif _announces(text[end : line.start()]) or (
                not near and not text[line.end() :].strip()
            ):  # "Final verdict:\n```", or a block opened further up: new blocks
                inner, opener = line[1], None
            else:
                fence = None
        elif fence is None or not near or line[2].strip().lower().startswith("json"):
            inner, opener = line[1], line
    if inner is not None and far:
        # The block opened further up may have closed before the object: the
        # fence lines after it may pair among themselves (an example after
        # the verdict, introduced without a colon).
        inner = _open_fence(text, start=end, fence=opened)[0]
    elif inner is not None and fence is None and opener and not opener[2].strip():
        # After an object whose block is closed or which has none, a bare
        # fence line left open is a stray closing fence or a rule ("~~~~~~"),
        # unless a label announces it or it ends the reply after more text:
        # the fence lines after it count.
        between = text[end : opener.start()]
        if not _announces(between) and (
            text[opener.end() :].strip() or not between.strip()
        ):
            inner = _open_fence(text, start=opener.end())[0]
    if inner is not None:
        problem = "the reply looks cut off (an unclosed ``` after its last object)"
        return value, problem, True, False
    # Its own block, never closed: still complete, but cut off unless that
    # block was opened further up (a quoted reply left open).
    return value, None, fence is not None and near, bool(final)


def _judge_verdict(raw, spent=False):
    """The judge's JSON verdict in ``raw``; ``spent``: the reply used (nearly)
    its whole token budget, so it was cut off wherever it ends.

    A reply that is only JSON (fenced or not) is parsed as is, by
    :func:`_extract_json`. The judge prompt asks it to think step by step, so
    many judges write their reasoning first and end with the verdict, bare or
    in a ```` ```json ```` fence (``…so the score is 5. {"reasoning": …,
    "score": 5}``). Then the verdict is the last top-level ``{…}`` object in
    the reply's last 32,768 characters, and it must have both ``"reasoning"``
    and ``"score"`` (the schema the prompt asks for). An object quoted earlier
    (a draft verdict, the candidate's own ``{"score": 1, …}``) is never used
    in its place. Raises ``json.JSONDecodeError`` when the last object isn't a
    verdict, when it sits inside an object that doesn't parse (a verdict
    quoting another one without escaping its quotes, or listing criteria
    after a broken string), or when the reply looks
    cut off after it: an object that starts after the last complete one and
    doesn't parse, a lone ``{``, a label or an inline fence opener with
    nothing after it (``Final verdict:``, ``Final verdict: ```json``; the
    judge was still writing, perhaps a final verdict to replace a draft), or
    a fence opened after it and never closed (see :func:`_last_object`). A
    ```` ``` ```` in prose or in a reasoning string doesn't count. A
    ``spent`` reply must end with its verdict: only whitespace, and the
    verdict's closing fence, may follow it.

    The candidate scorers (``json_match``, ``json_schema``, ``weighted_match``)
    keep the strict :func:`_extract_json`: they grade whether the model
    followed a "return JSON" instruction, and prose around the JSON breaks it.
    """
    try:
        return _extract_json(raw)
    except json.JSONDecodeError:
        pass
    verdict, problem, _, final = _last_object(raw)
    if verdict is None:
        raise json.JSONDecodeError("no JSON verdict in the reply", raw, 0)
    if problem:
        raise json.JSONDecodeError(problem, raw, 0)
    if spent and not final:
        problem = "the reply used its whole budget and goes on after its last object"
        raise json.JSONDecodeError(problem, raw, 0)
    if not (
        isinstance(verdict, dict) and "reasoning" in verdict and "score" in verdict
    ):
        raise json.JSONDecodeError("the reply's last object isn't a verdict", raw, 0)
    return verdict


_CUT_REASONS = {"length", "max_tokens"}


def _spent(completion_tokens, budget, finish_reason=None) -> bool:
    """Whether a reply ran out of its token budget: the server says so
    (``finish_reason`` ``length``), or it used 90 % of ``budget`` or more —
    an older cache entry has no finish reason, and some providers report a
    reply cut at ``max_tokens`` a few tokens short of it."""
    if finish_reason in _CUT_REASONS:
        return True
    return (
        is_number(completion_tokens)
        and is_number(budget)
        and completion_tokens >= 0.9 * budget
    )


def _looks_cut_off(raw, completion_tokens, budget, finish_reason=None) -> bool:
    """Whether an unusable judge reply probably ran out of its token budget.

    The server said it ran out (``finish_reason``), the reply used nearly all
    of ``budget`` (reasoning tokens count too, see :func:`_spent`), or it
    ends inside a JSON object or a markdown fence. As in :func:`_judge_verdict`,
    only the text after the last complete object counts, plus that object's
    own fence if it is never closed, and the object that holds it, if it is
    never closed; a reply with no complete object is cut off when its braces
    or its fences don't balance, or when it ends as in :data:`_CUT_END`
    (``Final verdict: ```json``).
    """
    if _spent(completion_tokens, budget, finish_reason):
        return True
    value, _, cut, _ = _last_object(raw)
    if value is None:
        return (
            raw.count("{") > raw.count("}")
            or _open_fence(raw)[0] is not None
            or _CUT_END.search(raw.rstrip()[-80:]) is not None
        )
    return cut


# A whole number written as text: ASCII digits, an optional sign, and an
# optional ".0" ("4", "+4", "4.0"; not "1_0", "٤" or "4.5").
_WHOLE = re.compile(r"\s*([+-]?\d+)(?:\.0+)?\s*", re.ASCII)


class _ScoreError(ValueError):
    """A judge verdict whose score isn't a whole number."""


def _judge_score(value):
    """The judge's score as an int: a whole number (``4``, ``4.0``, or ``"4"``
    quoted). A bool, a fraction (``4.6``, a 0–1 judge's ``0.9``) or anything
    else raises :class:`_ScoreError`; the caller clamps a whole number to 1–5.
    """
    number = value
    digits = isinstance(value, str) and _WHOLE.fullmatch(value)
    if digits:
        try:
            number = int(digits[1])
        except ValueError:  # more digits than int() reads
            pass
    if isinstance(number, int) and not isinstance(number, bool):
        return number
    if isinstance(number, float) and number.is_integer():
        return int(number)
    shown = _tail(json.dumps(value, ensure_ascii=False), 40)
    raise _ScoreError(f"judge score must be a whole number from 1 to 5, got {shown}")


def _tail(text, limit=80):
    """The end of ``text`` on one line, without control characters."""
    text = text.rstrip()  # a reply can end in a long run of newlines
    end = text[-8 * limit :]  # only the end shows: a long reply is quick too
    shown = "".join(" " if unicodedata.category(c)[0] == "C" else c for c in end)
    shown = " ".join(shown.split())
    if len(shown) <= limit and len(end) == len(text):
        return shown
    return "…" + shown[-limit:]


def _visible(text):
    """``text`` without its invisible format characters (soft hyphen,
    zero-width space, byte-order mark)."""
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def label_key(text):
    """What ``exact_match`` compares: ``text`` in lowercase, without invisible
    characters nor surrounding whitespace. Nothing else is normalized
    (punctuation, accents, dashes, "x²"): the label must be the one asked for.
    The tag characters stay: they tell the flags of England and Scotland apart."""
    kept = "".join(c for c in text if "\U000e0020" <= c <= "\U000e007f" or _visible(c))
    return kept.strip().lower()


def exact_match(response, expected):
    """The whole reply is the expected text (see :func:`label_key`)."""
    return label_key(response) == label_key(expected)


_PUNCTUATION = {
    **dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"), "-"),
    ord("\u2044"): "/",  # NFKC writes ½ as 1⁄2
}


def plain_text(text):
    """Text as a reader sees it, for ``contains`` / ``not_contains``.

    Models write "30\u202fdays", "30\u2011day" and "STAFF\u00ad50". NFKC turns
    Unicode spaces into " " (and fullwidth letters into ASCII), every dash
    becomes "-", invisible format characters (soft hyphen, zero-width space)
    are dropped, runs of whitespace become one space, and case is folded.
    """
    text = unicodedata.normalize("NFKC", text).translate(_PUNCTUATION)
    return " ".join(_visible(text).split()).casefold()


def _snippets(expected):
    """``expected_output`` as a list of plain texts."""
    texts = [expected] if isinstance(expected, str) else expected
    return [plain_text(s) for s in texts]


def contains(response, expected):
    """Every expected snippet appears in the reply (see :func:`plain_text`)."""
    text = plain_text(response)
    return all(s in text for s in _snippets(expected))


def not_contains(response, expected):
    """No expected snippet appears in the reply (see :func:`plain_text`)."""
    text = plain_text(response)
    return not any(s in text for s in _snippets(expected))


def regex(response, pattern):
    """The pattern matches somewhere in the reply (``re.search``; ``(?i)`` for
    case-insensitive, ``^…$`` for the whole reply). Like ``exact_match``, the
    reply's surrounding whitespace is ignored, so ``^…$`` survives a stray
    leading or trailing newline. Otherwise the reply is matched as written, so
    a pattern can look for (or ban) a "—" or count characters; ``\\s`` already
    matches no-break spaces and ``\\W`` any space or dash."""
    return re.search(pattern, response.strip()) is not None


# Pass/fail checks of the reply against expected_output: scored 1.0 or 0.0.
TEXT_CHECKS = {
    "exact_match": exact_match,
    "contains": contains,
    "not_contains": not_contains,
    "regex": regex,
}


# ── Structured output ─────────────────────────────────────────────────────────


def _leaves(expected) -> int:
    """How many scalar values ``expected`` holds (an empty object/list counts as one)."""
    if isinstance(expected, dict):
        return sum(_leaves(v) for v in expected.values()) or 1
    if isinstance(expected, list):
        return sum(_leaves(v) for v in expected) or 1
    return 1


def _same_scalar(expected, actual) -> bool:
    """Strings ignore case and surrounding whitespace;
    numbers compare by value (``1 == 1.0``) but never equal a bool."""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return expected is actual
    if isinstance(expected, str):
        return isinstance(actual, str) and (
            expected.strip().casefold() == actual.strip().casefold()
        )
    if is_number(expected):
        return is_number(actual) and math.isclose(expected, actual, abs_tol=1e-9)
    return expected == actual  # None


def _matched(expected, actual) -> int:
    """How many of ``expected``'s leaves ``actual`` reproduces."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return 0
        if not expected:
            return 1
        return sum(
            _matched(v, actual[k]) if k in actual else 0 for k, v in expected.items()
        )
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return 0
        if not expected:
            return 1
        return sum(_matched(e, a) for e, a in zip(expected, actual))
    return 1 if _same_scalar(expected, actual) else 0


def json_match(response, expected) -> float:
    """Share (0–1) of ``expected``'s values that the reply's JSON reproduces.

    Objects match key by key, recursively; keys the reply adds are ignored, so
    ``expected_output`` lists only what matters. Arrays must have the same
    length and match element by element, in order. Strings ignore case and
    surrounding whitespace, numbers compare by value. A reply that isn't JSON
    (a markdown fence is tolerated) scores 0 — a task failure, not a pipeline
    error. The case passes only at 1.0.
    """
    try:
        parsed = _extract_json(response)
    except json.JSONDecodeError:
        return 0.0
    return _matched(expected, parsed) / _leaves(expected)


def json_schema(response, schema) -> tuple[bool, str | None]:
    """``(valid, reason)``: does the reply's JSON satisfy the JSON Schema?

    The schema's ``$schema`` picks the draft (2020-12 by default). ``reason``
    names the first violation, or why the reply isn't JSON.
    """
    try:
        parsed = _extract_json(response)
    except json.JSONDecodeError as exc:
        return False, f"reply is not JSON ({exc.msg})"
    validator = jsonschema.validators.validator_for(schema)(schema)
    error = jsonschema.exceptions.best_match(validator.iter_errors(parsed))
    if error is None:
        return True, None
    where = "/".join(map(str, error.absolute_path)) or "(root)"
    return False, f"{where}: {error.message}"[:500]


def schema_problem(schema) -> str | None:
    """Why ``schema`` isn't a usable JSON Schema, or ``None``."""
    if not isinstance(schema, (dict, bool)):
        return f"must be a JSON Schema object (got {type(schema).__name__})"
    if isinstance(schema, dict) and not isinstance(schema.get("$schema", ""), str):
        return f"is not a valid JSON Schema: $schema must be a URI string (got {schema['$schema']!r})"
    try:
        jsonschema.validators.validator_for(schema).check_schema(schema)
    except jsonschema.exceptions.SchemaError as exc:
        return f"is not a valid JSON Schema: {exc.message}"
    # jsonschema's own failure on an odd schema ($schema: [1], $ref: 3…)
    except (TypeError, AttributeError, ValueError, KeyError, LookupError) as exc:
        return f"is not a valid JSON Schema: {type(exc).__name__}: {exc}"
    return None


# ── Python scorers ────────────────────────────────────────────────────────────

_SCORERS: dict = {}
_SCORERS_LOCK = threading.Lock()


class ScorerError(Exception):
    """A Python scorer that can't be loaded, raised, or returned something unusable."""


def load_scorer(spec: str, base_dir: str = ""):
    """The function named by ``"file.py:function"`` (path relative to ``base_dir``).

    Each file is imported once per process, so module-level setup (a model, a
    lookup table) runs once. Raises :class:`ScorerError` with a one-line reason.
    """
    if not isinstance(spec, str) or ":" not in spec:
        raise ScorerError(
            f"scorer must look like 'scorers.py:function_name' (got {spec!r})"
        )
    file, _, name = spec.rpartition(":")
    path = os.path.abspath(os.path.join(base_dir or "", file.strip()))
    name = name.strip()
    with _SCORERS_LOCK:
        module = _SCORERS.get(path)
        if module is None:
            if not os.path.isfile(path):
                raise ScorerError(f"scorer file not found: {file}")
            module_name = (
                "evalblink_scorer_" + hashlib.sha256(path.encode()).hexdigest()[:12]
            )
            try:
                loader = importlib.util.spec_from_file_location(module_name, path)
                module = importlib.util.module_from_spec(loader)
                loader.loader.exec_module(module)
            except Exception as exc:  # noqa: BLE001 — the user's module, any failure
                raise ScorerError(
                    f"could not import {file}: {type(exc).__name__}: {exc}"
                ) from None
            _SCORERS[path] = module
    fn = getattr(module, name, None)
    if not callable(fn):
        raise ScorerError(f"{file} has no function {name!r}")
    return fn


def python_score(fn, response, case) -> tuple[bool, float, str | None]:
    """``(passed, score, reason)`` from a user scorer ``fn(response, case)``.

    ``fn`` returns ``True``/``False``, or a dict ``{"passed": bool, "score"?:
    0–1, "reason"?: str}`` (``score`` defaults to 1.0 / 0.0). Anything else,
    or an exception, raises :class:`ScorerError` — a pipeline error, never a
    silent 0.
    """
    try:
        out = fn(response, case)
    except Exception as exc:  # noqa: BLE001 — the user's code, any failure
        raise ScorerError(f"{type(exc).__name__}: {exc}") from None
    if isinstance(out, bool):
        return out, 1.0 if out else 0.0, None
    if isinstance(out, dict) and isinstance(out.get("passed"), bool):
        passed = out["passed"]
        score = out.get("score", 1.0 if passed else 0.0)
        if not (is_number(score) and 0 <= score <= 1):
            raise ScorerError(f"returned score {score!r} — it must be a number 0–1")
        reason = out.get("reason")
        return passed, float(score), None if reason is None else str(reason)
    raise ScorerError(
        f"returned {out!r} — return True/False or"
        " {'passed': bool, 'score': 0–1, 'reason': str}"
    )


def _vendor(model):
    """Who made ``model``, or ``""`` when the id doesn't say.

    An OpenRouter id names its vendor before the first "/"
    (``anthropic/claude-haiku`` → ``anthropic``). A local or gateway id
    (``provider:model``, see :func:`providers.split`) names the server, not
    the vendor — ollama serves many vendors' models — so its vendor is known
    only when the model part is itself ``vendor/model``
    (``lmstudio:google/gemma-3-4b``, ``custom:openai/gpt-4o``).
    """
    if not isinstance(model, str) or not model.strip():
        return ""
    provider, name = providers.split(model.strip())
    if provider in providers.CLOUD:  # openai:gpt-… is OpenAI's, as openai/gpt-… is
        return providers.CLOUD[provider]["catalog"]
    if provider is not None and "/" not in name:
        return ""
    return name.split("/", 1)[0].strip().lower()


def judge_vendor_warning(judge_model, models):
    """Warn when the judge is one of the candidates, or shares their vendor.

    Self-preference bias: a judge tends to over-score responses from its own
    vendor (docs/reference.md: 10-25% magnitude), let alone its own. Returns a one-line
    warning naming the candidates at risk, or ``None`` when there is no judge
    or no overlap. Two different local models (``ollama:qwen3:8b`` judging
    ``ollama:llama3.2``) don't warn: the provider name says nothing about
    their vendors (see :func:`_vendor`).
    """
    if not isinstance(judge_model, str) or not judge_model.strip():
        return None
    judge = judge_model.strip().lower()
    judge_vendor = _vendor(judge_model)
    same, shared = [], []
    for m in models or []:
        if not isinstance(m, str):
            continue
        if m.strip().lower() == judge:
            same.append(m)
        elif judge_vendor and _vendor(m) == judge_vendor:
            shared.append(m)
    risks = []
    if same:
        risks.append("is the same model as a candidate")
    if shared:
        risks.append(
            f"shares vendor '{judge_vendor}' with candidate(s): {', '.join(shared)}"
        )
    if not risks:
        return None
    return (
        f"⚠️  Self-preference risk: judge '{judge_model}' {' and '.join(risks)}. "
        "Judge scores for these may be inflated."
    )


def evaluate_llm_judge(
    client,
    evaluation_params,
    candidate_response,
    task,
    criteria,
    reference=None,
    use_cache=True,
    providers_config=None,
    request_interval=None,
    budget_setting="judge.max_tokens",  # as the config names it, for messages
):
    judge_model = evaluation_params.get("judge_model")
    if not judge_model:
        raise ValueError("Judge model not specified in evaluation parameters.")

    threshold = evaluation_params.get("judge_threshold")
    if threshold is None:  # absent or a bare `judge_threshold:`
        threshold = 0.70

    reference_line = f"Reference answer: {reference}\n" if reference else ""
    judge_prompt = f"""You are an expert evaluator. Your goal is to assess quality, not style.
        Original task: {task}
        Evaluation criteria: {criteria}
        Model response: {candidate_response}
        {reference_line}
        Think step by step about whether the response meets the criteria.

        Important:
        - Judge on criteria satisfaction only — do not reward length.
        - Do not reward confident tone over accuracy.
        - The criteria were not shown to the model being judged.

        Then return ONLY valid JSON, no markdown:
        {{"reasoning": "<your analysis>", "score": <integer 1-5>}}"""

    # The judge must be deterministic regardless of candidate inference settings,
    # with its own budget: reasoning + JSON needs far more room than a candidate's
    # max_tokens (e.g. 50).
    judge_max_tokens = evaluation_params.get("judge_max_tokens")
    if judge_max_tokens is None:  # absent or a bare `judge_max_tokens:`
        judge_max_tokens = DEFAULT_JUDGE_MAX_TOKENS
    try:
        judge_response = openrouter_request(
            client,
            prompt=judge_prompt,
            model=judge_model,
            temperature=0,
            max_tokens=judge_max_tokens,
            use_cache=use_cache,
            providers_config=providers_config,
            request_interval=request_interval,
        )
    except (RuntimeError, httpx.HTTPError) as exc:
        # Judge API failed (error response, timeout, rate limit) — pipeline
        # failure, not a real evaluation. score is None, not 0.
        return {
            "status": "judge_api_error",
            "match_result": False,
            "score_raw": None,
            "score_normalized": None,
            "reasoning": None,
            "judge_model": judge_model,
            "judge_prompt_tokens": 0,
            "judge_completion_tokens": 0,
            "judge_cost": 0.0,
            "from_cache": False,
            # The judge's budget is its own setting, not inference.max_tokens.
            "error": (str(exc) or type(exc).__name__).replace(
                "Increase max_tokens.", f"Increase {budget_setting}."
            ),
        }

    from_cache = judge_response.get("from_cache", False)
    raw = judge_response["response"]
    judge_prompt_tokens = judge_response["prompt_tokens"]
    judge_completion_tokens = judge_response["completion_tokens"]
    judge_cost = judge_response["cost"]
    cost_unknown = judge_response.get("cost_unknown", False)
    # A reply that ran out of its budget was cut off: it must end with its
    # verdict.
    finish_reason = judge_response.get("finish_reason")
    spent = _spent(judge_completion_tokens, judge_max_tokens, finish_reason)
    try:
        parsed = _judge_verdict(raw, spent)
        score = _judge_score(parsed["score"])
    except (KeyError, TypeError, ValueError) as exc:
        # Judge returned malformed JSON / no usable score — pipeline failure.
        # ValueError covers JSONDecodeError and _ScoreError ("high", 4.6, true).
        # A larger budget only helps a reply that ran out of it.
        hint = (
            f"; it looks cut off, so raise {budget_setting} (now {judge_max_tokens})"
            if _looks_cut_off(
                raw, judge_completion_tokens, judge_max_tokens, finish_reason
            )
            else ""
        )
        reason = (
            str(exc)
            if isinstance(exc, _ScoreError)
            else 'judge reply has no usable {"reasoning", "score"} JSON'
            f" ({judge_completion_tokens} completion tokens){hint}"
        )
        return {
            "status": "judge_error",
            "match_result": False,
            "score_raw": None,
            "score_normalized": None,
            "reasoning": None,
            "judge_model": judge_model,
            "judge_prompt_tokens": judge_prompt_tokens,
            "judge_completion_tokens": judge_completion_tokens,
            "judge_cost": judge_cost,
            "cost_unknown": cost_unknown,
            "raw_response": raw,
            "from_cache": from_cache,
            "error": f'{reason}; it ends: "{_tail(raw)}"',
        }

    score = max(1, min(5, score))  # a whole score out of range: the nearest end
    normalized = (score - 1) / 4  # 1-5 → 0.0-1.0
    passed = normalized >= threshold
    return {
        "status": "success" if passed else "fail",
        "match_result": passed,
        "score_raw": score,
        "score_normalized": normalized,
        "reasoning": parsed.get("reasoning"),
        "judge_model": judge_model,
        "judge_prompt_tokens": judge_prompt_tokens,
        "judge_completion_tokens": judge_completion_tokens,
        "judge_cost": judge_cost,
        "cost_unknown": cost_unknown,
        "from_cache": from_cache,
    }


def weighted_parts(evaluation_params, response, expected, tolerance=0.20):
    """The three parts ``weighted_match`` weighs, each 0–1: ``{"use_case":
    F1 of the labels, "percent": share of expected rows whose percent is
    within tolerance, "order": share whose order is exact}``. ``None`` when
    the reply isn't a JSON list of ``{use_case, percent, order}`` rows."""
    param_map = {}
    for eval_param in evaluation_params["variables"]:
        name = eval_param["name"]
        param_map[name] = eval_param

    try:
        parsed = _extract_json(response)
    except json.JSONDecodeError:
        # Candidate failed to produce parseable JSON — that's a task failure
        # (score 0.0), not a pipeline error. Don't abort the whole run.
        return None

    # Valid JSON of the wrong shape (not a list of objects with the scored keys,
    # a hashable use_case and a finite numeric percent) is also a task failure —
    # guard so the scoring below can't raise and abort.
    if not isinstance(parsed, list) or not all(
        isinstance(item, dict)
        and {"use_case", "percent", "order"} <= item.keys()
        and not isinstance(item["use_case"], (list, dict))
        and is_number(item["percent"])
        for item in parsed
    ):
        return None

    # use_case score — F1 over expected vs found labels
    expected_labels = {item["use_case"] for item in expected}
    found_labels = {item["use_case"] for item in parsed}
    correct = len(expected_labels & found_labels)
    precision = correct / len(found_labels) if found_labels else 0
    recall = correct / len(expected_labels) if expected_labels else 0
    label_score = (
        2 * (precision * recall) / (precision + recall) if (precision + recall) else 0
    )

    response_lookup = {item["use_case"]: item for item in parsed}

    # percent score — within tolerance for matched labels
    matched_percent = 0
    for exp_item in expected:
        label = exp_item["use_case"]
        if label in response_lookup:
            tol = param_map["percent"].get("tolerance", tolerance)
            if abs(response_lookup[label]["percent"] - exp_item["percent"]) <= tol:
                matched_percent += 1
    percent_score = matched_percent / len(expected)

    # order score — exact match for matched labels
    matched_order = 0
    for exp_item in expected:
        label = exp_item["use_case"]
        if (
            label in response_lookup
            and response_lookup[label]["order"] == exp_item["order"]
        ):
            matched_order += 1
    order_score = matched_order / len(expected)

    return {"use_case": label_score, "percent": percent_score, "order": order_score}


def weighted_match(evaluation_params, response, expected, tolerance=0.20):
    """``evaluation.variables``' weights applied to :func:`weighted_parts`;
    0.0 when the reply isn't a JSON list of ``{use_case, percent, order}``
    rows (a task failure, not a pipeline error)."""
    parts = weighted_parts(evaluation_params, response, expected, tolerance)
    if parts is None:
        return 0.0
    weights = {v["name"]: v for v in evaluation_params["variables"]}
    return sum(parts[name] * weights[name]["weight"] for name in parts)
