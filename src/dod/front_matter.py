# Trace: UC-0003
"""Strict front-matter parser and renderer — DD-0001 §1, §6 (FM001, FM002).

Why: the whole trust model of the project depends on a deterministic,
dependency-free parser whose every input decision is written down in
DD-0001 §1. This module implements exactly that grammar and nothing else:
no YAML, no implicit conversions, no leniency beyond the documented
recovery rules. Two doors, one grammar: ``parse_block`` is the strict door
and raises ``FrontMatterError`` with a 1-based line; ``parse`` is the
loader's door and never raises for input shape — a malformed or unclosed
block degrades to ``({}, text)`` so the file stays readable and the defect
reportable (WA001, DD-0001 §3). ``render`` is the exact inverse of the
parser so the CLI can rewrite a file's front matter without reformatting
its body (DD-0001 §5).
"""

from __future__ import annotations

import re

__all__ = ["FrontMatterError", "parse", "parse_block", "render"]


# Trace: UC-0003
class FrontMatterError(ValueError):
    """Malformed block. .line holds the 1-based line number when known.

    Why: ``str(err)`` is the message alone. The check layer (DD-0002) owns
    the finding text and formats position and rule id into it per
    HLD-0001 §9.3; appending "(line N)" here would fight that formatting
    (DD-0001 §1, pinned by test_parse_block_error_carries_message_and_line).
    """

    def __init__(self, message: str, line: int | None = None):
        self.message = message
        self.line = line
        super().__init__(message)


# In plain terms: a key must begin with a letter and may continue with
# letters, numbers, hyphens, or underscores — "id" and "status_note" are
# keys; "1id: x", "a b: x", and an indented "  id: x" are not, and each
# such line is rejected by name rather than guessed at.
# Why: one compiled pattern per scalar shape, tried in order, so the first
# match is the only match. A key is ASCII letters first, then
# letters/digits/underscore/hyphen; digits, hyphens, underscores, spaces and
# leading whitespace may not lead — that is what makes "a b: x" and
# "  id: x" unambiguous rejections (DD-0001 §1 step 2).
_KEY_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
# In plain terms: these match a value wrapped in matching quotes — "like
# this" or 'like this' — running all the way to the end of the line.
# Between the quotes, every character counts as value text if it is an
# ordinary character or a character protected by a backslash, so a quote
# typed as \" inside a value never ends the value early. A value that
# opens with a quote but never closes it properly is not mistaken for
# quoted.
# Why: both quoted patterns share one shape ((?:[^"\\]|\\.)*) — "either a
# run of characters that are neither this quote nor a backslash, or a
# backslash plus any character" — so an escaped quote inside a value never
# ends the string early; \Z pins the closing quote to the final character
# (whether the escape itself is legal is _ESCAPES's job, DD-0001 §1 step 3).
_DOUBLE_QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.)*)"\Z')
_SINGLE_QUOTED_RE = re.compile(r"'((?:[^'\\]|\\.)*)'\Z")
# In plain terms: matches a value that looks like a number — an optional +
# or - sign, digits, and an optional decimal part, like "42", "-3.5",
# "+0.07". render() consults this before writing: a value that looks like
# a number gets quoted on write so it round-trips verbatim (DD-0001 §1).
_NUMBER_RE = re.compile(r"[+-]?\d+(?:\.\d+)?\Z")

# Why: DD-0001 §1 step 3 defines exactly five escapes inside a quoted
# scalar; an unknown escape is a defect to report, not something to guess.
_ESCAPES = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}


def _unescape(raw: str, line: int) -> str:
    """Resolve the documented escapes inside a quoted scalar.

    Why: quotes are the subset's only escape mechanism (DD-0001 §1); both
    quote kinds share one rule so authors never have to remember which.
    """
    out: list[str] = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == "\\":
            if i + 1 >= len(raw) or raw[i + 1] not in _ESCAPES:
                raise FrontMatterError(
                    f"invalid escape sequence in quoted value at position {i + 1}",
                    line,
                )
            out.append(_ESCAPES[raw[i + 1]])
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_scalar(token: str, line: int) -> str:
    """Parse one scalar: a quoted value (one layer stripped, unescaped) or
    a plain value taken verbatim.

    Why: plain scalars are literal — no escape processing and no colon
    rejection — because artifact authors write Windows paths (``C:\\path``)
    and ids with colons, and YAML-style magic would corrupt both
    (DD-0001 §1 step 3).
    """
    if token.startswith('"'):
        match = _DOUBLE_QUOTED_RE.fullmatch(token)
        if match is None:
            raise FrontMatterError(f"unterminated quoted value {token!r}", line)
        return _unescape(match.group(1), line)
    if token.startswith("'"):
        match = _SINGLE_QUOTED_RE.fullmatch(token)
        if match is None:
            raise FrontMatterError(f"unterminated quoted value {token!r}", line)
        return _unescape(match.group(1), line)
    return token


def _parse_value(rest: str, line: int) -> str | list[str]:
    """Parse the text after ``key:`` into a str or list[str].

    Why: split out of parse_block so the quoted-vs-flow-vs-plain decision
    is one auditable function (DD-0001 §1 value grammar). An inline comment
    is cut only at a whitespace-prefixed ``#`` mid-value, so ``UC-0003#4``
    and ``#leading`` survive as value text (HLD-0001 §2.1).
    """
    v = rest.strip()
    if not v:
        return ""
    if v.startswith("["):
        if not v.endswith("]"):
            raise FrontMatterError(f"malformed flow list {v!r}", line)
        # Why: empty items are dropped, so "[]" and "[,]" both mean the
        # empty list and "[a, , b]" means [a, b] (DD-0001 §1 step 3).
        items = [item.strip() for item in v[1:-1].split(",")]
        return [_parse_scalar(item, line) for item in items if item]
    if v.startswith('"') or v.startswith("'"):
        # Why quoted before the comment cut: inside a quoted value '#' is
        # never a comment, and the quotes must be stripped as one unit
        # (DD-0001 §1 step 3, HLD-0001 §2.1).
        return _parse_scalar(v, line)
    cut = v.find(" #")
    if cut != -1:
        v = v[:cut]
    return v


def _block_list_owner(pending: str | None, item_line: str, line: int) -> str:
    """Return the key a ``- item`` line belongs to.

    Why: a block list attaches to the last key seen; a ``- item`` before
    any key has no owner, and that is a defect to report, not something
    to guess (DD-0001 §1 step 3).
    """
    if pending is None:
        raise FrontMatterError(
            f"block list item {item_line!r} before any key — every "
            f"'- item' line must follow the key it belongs to",
            line,
        )
    return pending


def _list_under(data: dict[str, str | list[str]], key: str) -> list[str]:
    """Return the list *key* owns, replacing a scalar value.

    Why: a block list replaces a scalar — under the grammar the scalar was
    never a complete value (DD-0001 §1 step 3, pinned by
    test_parse_block_block_list_after_scalar_replaces_value).
    """
    current = data.get(key)
    return current if isinstance(current, list) else []


# Trace: UC-0003
def parse_block(text: str, fence: str = "---") -> tuple[dict[str, str | list[str]], int]:
    """Parse a fenced front-matter block; return ``(data, consumed_lines)``.

    ``consumed_lines`` counts every line of the block including both fences,
    so the body starts at ``text.splitlines()[consumed_lines]`` (DD-0001 §1).
    Raises ``FrontMatterError`` with the 1-based line number of the offending
    line. The scan is sequential — one pass, no lookahead — because the
    recovery rules (block lists, comments inside lists) are defined by what
    was read so far, and a pre-search for the closing fence would misreport
    a non-matching fence line inside the block as "unterminated".
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != fence:
        raise FrontMatterError(
            f"file must start with a {fence!r} front-matter block — add a "
            f"{fence!r} metadata block at the top of the file",
            1,
        )

    data: dict[str, str | list[str]] = {}
    pending: str | None = None  # key whose block list is being accumulated
    i = 1
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if stripped == fence:
            return data, i + 1
        if not stripped or stripped.startswith("#"):
            # Blank and comment lines are ignored everywhere, including
            # inside a block list — they never reset `pending` (HLD-0001 §2.1).
            i += 1
            continue
        if stripped.startswith("- "):
            owner = _block_list_owner(pending, stripped, i + 1)
            items = _list_under(data, owner)
            items.append(_parse_scalar(stripped[2:].strip(), i + 1))
            data[owner] = items
            i += 1
            continue
        # Why partition on the UNSTRIPPED raw: leading whitespace before a
        # key is an error (DD-0001 §1 step 2), and stripping first would
        # silently accept "  id: x" as valid.
        key, sep, rest = raw.partition(":")
        if not sep:
            raise FrontMatterError(
                f"expected 'key: value', got {stripped!r} — front-matter "
                f"lines are 'key: value' pairs",
                i + 1,
            )
        key = key.rstrip()
        if not _KEY_RE.fullmatch(key):
            raise FrontMatterError(f"invalid key {key!r}", i + 1)
        if key in data:
            raise FrontMatterError(f"duplicate key {key!r}", i + 1)
        data[key] = _parse_value(rest, i + 1)
        pending = key
        i += 1

    raise FrontMatterError(
        f"unterminated front-matter block — add the closing {fence!r} line "
        f"after the metadata",
        len(lines),  # the last line actually read (DD-0001 §1 step 4)
    )


# Trace: UC-0003
def parse(text: str, fence: str = "---") -> tuple[dict[str, str | list[str]], str]:
    """Split a document into ``(data, body)``, bytes preserved exactly.

    A document that does not start with ``fence`` has no front matter:
    ``({}, text)``. A document that starts with ``fence`` but whose block is
    malformed or unclosed DEGRADES the same way (HLD-0001 §2.1 recovery):
    the whole text stays as body so the file remains readable and the defect
    reportable (the loader emits WA001, DD-0001 §3). ``parse`` never raises
    for input shape — that guarantee is what makes every artifact loadable.
    """
    if not text:
        return {}, ""
    kept = text.splitlines(keepends=True)
    if kept[0].strip() != fence:
        return {}, text
    try:
        data, consumed = parse_block(text, fence)
    except FrontMatterError:
        return {}, text
    # Why keepends: the body must come back byte-identical (DD-0001 §6),
    # including the absence of a trailing newline.
    return data, "".join(kept[consumed:])


def _needs_quoting(value: str) -> bool:
    """True when a scalar would not round-trip verbatim through the parser.

    Why: render's only job is lossless rewriting, so any value the parser
    would read back differently — empty, ambiguous spaces, a leading '#' or
    '[', an inline ' #' or ': ', or something that looks like a number or
    boolean — gets quoted (DD-0001 §1 render spec).
    """
    if not value or value != value.strip():
        return True
    if value[0] in "#[":
        return True
    if ": " in value or " #" in value:
        return True
    if _NUMBER_RE.fullmatch(value):
        return True
    return value in ("true", "false")


def _render_scalar(value: str) -> str:
    """Emit a scalar verbatim when it round-trips; else double-quote it.

    Why: escaping mirrors _unescape exactly (``\\\\ \" \\n \\t``), so
    parse(render(x)) == x holds for every scalar the renderer accepts.
    """
    if not _needs_quoting(value):
        return value
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


# Trace: UC-0003
def render(data: dict[str, str | list[str]], body: str) -> str:
    """Render front matter and body back to document text.

    Shape (DD-0001 §1, pinned byte-exact by the tests): opening fence, one
    ``key: value`` line per entry in insertion order, closing fence, then
    the untouched body. Lists render block-style — a bare ``key:`` line
    followed by column-0 ``- item`` lines, the shape HLD-0001 §2.1 and the
    parser both read; the empty list renders ``key: []``. Raises TypeError
    on non-str scalars or non-str items: the parser only ever produces
    str/list[str], and accepting anything else would hide caller bugs and
    break the round-trip guarantee (DD-0001 §6).
    """
    out: list[str] = ["---\n"]
    for key, value in data.items():
        if isinstance(value, list):
            if not value:
                out.append(f"{key}: []\n")
                continue
            out.append(f"{key}:\n")
            for item in value:
                if not isinstance(item, str):
                    raise TypeError(
                        f"front-matter list item for {key!r} must be str, "
                        f"got {type(item).__name__}"
                    )
                out.append(f"- {_render_scalar(item)}\n")
        else:
            if not isinstance(value, str):
                raise TypeError(
                    f"front-matter value for {key!r} must be str, "
                    f"got {type(value).__name__}"
                )
            out.append(f"{key}: {_render_scalar(value)}\n")
    out.append("---\n")
    out.append(body)
    return "".join(out)
