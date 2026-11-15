# Trace: UC-0003
"""Strict front-matter parser and renderer — DD-0001 §2.

Why: the whole trust model of the project depends on a deterministic,
dependency-free parser whose every input decision is written down in
DD-0001 §2.2. This module implements exactly that algorithm and nothing
else: no YAML, no implicit conversions, no leniency beyond the documented
recovery rules. The renderer is the exact inverse of :func:`parse` so the
CLI can rewrite a file's front matter without reformatting its body.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

__all__ = ["FrontMatterError", "parse", "render"]

# Why: one compiled pattern per scalar shape, tried in the order DD-0001 §2.2
# fixes them (null → bool → int → float → quoted string → plain string).
# Anchoring both ends means anything that merely *starts* like a number falls
# through to the string rules instead of being silently coerced.
_NULL_RE = re.compile(r"^(?:~|null|Null|NULL|)$")
_TRUE_RE = re.compile(r"^(?:true|True|TRUE)$")
_FALSE_RE = re.compile(r"^(?:false|False|FALSE)$")
_INT_RE = re.compile(r"^[-+]?\d+$")
_FLOAT_RE = re.compile(r"^[-+]?(\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)$")
_PLAIN_SAFE_RE = re.compile(r"^[A-Za-z0-9 _./\\-]+$")
_HEX_RE = re.compile(r"[0-9a-fA-F]{2}")


class FrontMatterError(ValueError):
    """Invalid front matter. Carries the 1-based document line number.

    Why: the CLI prints ``<path>:<line>: <message>`` (DD-0001 §6), so every
    error must know its line; line 1 is the document's first line, not the
    front matter's second.
    """

    def __init__(self, message: str, line: int):
        super().__init__(f"{message} (line {line})")
        self.line = line


def parse(text: str) -> tuple[dict[str, Any], str, list[str]]:
    """Split *text* into ``(data, body, warnings)`` — DD-0001 §2.2.

    Why: a single function owns every lenient decision (fence normalisation,
    tab rejection, duplicate keys, block-list quirks) so the rules are
    auditable in one place; callers never re-implement them.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.startswith("---\n"):
        # Recovery: no front matter at all is a warning, not an error.
        return {}, text, ["missing front matter"]

    lines = text.split("\n")
    close = _find_closing_fence(lines)
    if close is None:
        return {}, text, ["unterminated front matter"]

    body = "\n".join(lines[close + 1:])
    warnings: list[str] = []
    data: dict[str, Any] = {}
    _parse_mapping(lines, 1, close, data, warnings)
    return data, body, warnings


def _find_closing_fence(lines: list[str]) -> int | None:
    """Return the index of the closing ``---`` line, or None.

    Why: the opening fence is only a front-matter fence when a second one
    exists; otherwise the document is prose that merely starts with ``---``
    (DD-0001 §2.2 step 1).
    """
    for i in range(1, len(lines)):
        if lines[i].rstrip() == "---":
            return i
    return None


@dataclass
class _PendingList:
    """A ``key:`` line whose block list has not been flushed yet.

    Why: a block list is only recognised by its first ``- `` item, which
    appears on the line *after* the key; the pending record holds the target
    mapping and key until that item (or a non-item line) settles the choice.
    """

    mapping: dict[str, Any]
    key: str
    items: list[Any]


def _parse_mapping(
    lines: list[str],
    start: int,
    end: int,
    target: dict[str, Any],
    warnings: list[str],
) -> None:
    """Parse front-matter lines ``lines[start:end]`` into *target*.

    Why: the §2.2 line scan is a flat loop with an explicit indent stack —
    the parser never recurses, which keeps line numbering, error reporting
    and the one-level nesting rule trivial to audit.
    """
    pending: _PendingList | None = None
    # Stack of (indent, mapping); the root mapping starts at column 0.
    stack: list[tuple[int, dict[str, Any]]] = [(0, target)]
    for i in range(start, end):
        doc_line = i + 1
        raw = lines[i]
        if raw.strip() == "":
            if pending is not None:
                # Why: a blank line inside a block list is an empty-string
                # item, not a separator — YAML drops it silently, we don't.
                pending.items.append("")
            continue
        if raw.lstrip(" ").startswith("\t"):
            raise FrontMatterError("tab-indentation", doc_line)
        stripped = raw.lstrip(" ")
        if stripped.startswith("#"):
            continue  # whole-line comment
        if stripped.startswith("- ") or stripped == "-":
            if pending is None:
                raise FrontMatterError("bad-indentation", doc_line)
            pending.items.append(_parse_scalar(_item_value(stripped), doc_line))
            continue

        # A key line settles any pending block list before anything else.
        if pending is not None:
            pending.mapping[pending.key] = pending.items
            pending = None

        line_indent = len(raw) - len(stripped)
        while line_indent < stack[-1][0]:
            stack.pop()
        if line_indent > stack[-1][0]:
            raise FrontMatterError("bad-indentation", doc_line)

        key, value = _split_key(stripped, doc_line)
        current = stack[-1][1]
        if key in current:
            raise FrontMatterError(f"duplicate-key: {key}", doc_line)
        if value == "":
            child_indent, child_is_item = _lookahead(lines, i + 1, end)
            if child_indent is None:
                current[key] = None
            elif child_is_item:
                pending = _PendingList(current, key, [])
            else:
                child: dict[str, Any] = {}
                current[key] = child
                stack.append((child_indent, child))
        else:
            current[key] = _parse_scalar(value, doc_line)

    if pending is not None:
        pending.mapping[pending.key] = pending.items


def _split_key(stripped: str, doc_line: int) -> tuple[str, str]:
    """Split ``key: value`` on the first colon and validate the key.

    Why: the key character set is the one hard structural rule of the format
    (DD-0001 §2.1); rejecting anything else here keeps the renderer's output
    parseable by this same parser.
    """
    colon = stripped.find(":")
    if colon == -1:
        raise FrontMatterError("bad-key", doc_line)
    key = stripped[:colon]
    if not key or not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        raise FrontMatterError("bad-key", doc_line)
    return key, stripped[colon + 1:]


def _lookahead(lines: list[str], start: int, end: int) -> tuple[int | None, bool]:
    """Find the next content line: ``(indent or None, is_list_item)``.

    Why: ``key:`` with an empty value is only a container when a deeper line
    follows; blank and comment lines are transparent to that decision.
    """
    for i in range(start, end):
        raw = lines[i]
        if raw.strip() == "" or raw.lstrip(" ").startswith("#"):
            continue
        stripped = raw.lstrip(" ")
        is_item = stripped.startswith("- ") or stripped == "-"
        return len(raw) - len(stripped), is_item
    return None, False


def _item_value(stripped: str) -> str:
    """Extract the scalar text after a ``- `` list-item marker."""
    return stripped[2:] if stripped.startswith("- ") else ""


def _parse_scalar(value: str, doc_line: int) -> Any:
    """Convert one scalar *value* text to a Python value — DD-0001 §2.2.

    Why: every conversion is explicit and ordered; anything ambiguous (a
    leading zero, a bare word like ``ON``) stays a string so no data is ever
    silently reinterpreted.
    """
    if _NULL_RE.match(value):
        return None
    if _TRUE_RE.match(value):
        return True
    if _FALSE_RE.match(value):
        return False
    if _INT_RE.match(value):
        return int(value)
    if _FLOAT_RE.match(value):
        return float(value)
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return _unquote(value, doc_line)
    if value == "" or not _PLAIN_SAFE_RE.match(value):
        raise FrontMatterError("bad-scalar", doc_line)
    return value


def _unquote(value: str, doc_line: int) -> str:
    """Return the unescaped interior of a quoted scalar."""
    quote, inner = value[0], value[1:-1]
    if quote == '"':
        return _unescape_double(inner, doc_line)
    return inner.replace("\\'", "'").replace("\\\\", "\\")


def _unescape_double(inner: str, doc_line: int) -> str:
    """Expand double-quoted escapes; reject unknown ones.

    Why: a half-supported escape (``\\q``) would silently corrupt data;
    DD-0001 §2.2 makes it an error instead.
    """
    out: list[str] = []
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= len(inner):
            raise FrontMatterError("bad-escape", doc_line)
        nxt = inner[i + 1]
        if nxt == "x":
            if i + 3 >= len(inner) + 1 or not _HEX_RE.fullmatch(inner[i + 2:i + 4]):
                raise FrontMatterError("bad-escape", doc_line)
            out.append(chr(int(inner[i + 2:i + 4], 16)))
            i += 4
            continue
        simple = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"'}
        if nxt not in simple:
            raise FrontMatterError("bad-escape", doc_line)
        out.append(simple[nxt])
        i += 2
    return "".join(out)


def render(data: dict[str, Any], body: str) -> str:
    """Serialise *data* and prepend it to *body* — DD-0001 §2.3.

    Why: the exact inverse of :func:`parse` (insertion order, two-space
    indent, block lists, minimal quoting), so the CLI can rewrite front
    matter without touching the body.
    """
    lines = ["---"]
    _render_mapping(data, lines, 0)
    lines.append("---")
    return "\n".join(lines) + "\n" + body


def _render_mapping(data: dict[str, Any], lines: list[str], depth: int) -> None:
    """Append *data* as YAML mapping lines indented *depth* levels."""
    pad = "  " * depth
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{pad}{key}:")
            _render_mapping(value, lines, depth + 1)
        elif isinstance(value, list):
            lines.append(f"{pad}{key}:")
            for item in value:
                lines.append(f"{pad}  - {_render_scalar(item)}")
        else:
            lines.append(f"{pad}{key}: {_render_scalar(value)}")


def _render_scalar(value: Any) -> str:
    """Render one Python value as a scalar token — DD-0001 §2.3."""
    if value is None:
        return ""
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if _PLAIN_SAFE_RE.match(value) and not _INT_RE.match(value) and value != "":
        return value
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'
