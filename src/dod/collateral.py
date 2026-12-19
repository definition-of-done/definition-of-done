# Trace: UC-0004
"""Collateral entry parser and loader — DD-0005 §2, §5.

``parse_entries`` (DD-0005d) implements the amended §2 contract: bare-``+++``
fence scanning, per-block reuse of DD-0001's frozen
``parse_block(fence="+++")`` (one algorithm, two framings — G7), and
``FrontMatterError`` → ``CollateralError`` translation with absolute line
numbers. Structural errors are collected, never raised (HLD-0002 §8.1; G6).
``load_collateral`` stays stubbed until DD-0005h (sorted glob,
missing-directory rule, per-file parse + validate), so its test slice
(DD-0005g) fails behaviourally, never as a collection error (DD-0002b
lesson). ``Entry`` has no ``type`` field: the value-signal fence is bare
``+++`` (HLD-0002 §2.1).

Stdlib only, zero runtime dependencies (DD-0005.plan hard constraints).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from dod.front_matter import FrontMatterError, parse_block

__all__ = ["CollateralError", "Entry", "load_collateral", "parse_entries"]


# Trace: DD-0005 §2, §6
class CollateralError(ValueError):
    """Malformed collateral entry (DD-0005 §2, §6).

    ``.loc`` is the ``'path:line'`` string of the entry's opening fence
    when known — every message carries it (HLD-0002 §8). ``str(err)`` is
    the message alone, the ``FrontMatterError`` precedent (DD-0001 §1).
    """

    def __init__(self, message: str, loc: str | None = None):
        self.message = message
        self.loc = loc
        super().__init__(message)


# Trace: DD-0005 §2
@dataclass(frozen=True)
class Entry:
    """One parsed collateral block (DD-0005 §2).

    ``fields`` holds the block's keys (``str`` scalars or flow lists),
    ``path`` the file the entry came from, and ``line`` the 1-based line
    of the opening fence, so every later message points at the opening
    fence (HLD-0002 §8). No ``type`` field: the value-signal fence is
    bare ``+++`` (HLD-0002 §2.1).
    """

    fields: dict[str, str | list[str]]
    path: str
    line: int

    # Trace: DD-0005 §2
    def loc(self) -> str:
        """``'path:line'`` — carried in every message (DD-0005 §6)."""
        return f"{self.path}:{self.line}"


# Why one constant: the fence literal has three uses (scanner, parse_block
# call, unclosed-block message) — a drifted copy would desynchronise the
# scanner from the parser it feeds (G7: one algorithm, two framings).
_FENCE = "+++"

# Why a table: two of parse_block's frozen message shapes (DD-0001 §1,
# pinned by DD-0001's suite) already carry the human's next step after an
# em dash; the wrapper lifts that guidance out so the translated 3-bit
# message keeps it as the next step instead of duplicating a dash. Matching
# on the exact frozen suffix — not a dash split — is safe: the dynamic part
# of those messages may itself contain an em dash (e.g. a prose line inside
# "expected 'key: value', got '…'").
_EMBEDDED_GUIDANCE = (
    "front-matter lines are 'key: value' pairs",
    "every '- item' line must follow the key it belongs to",
)


# Trace: DD-0005 §2, §6
def _reason_and_next_step(message: str) -> tuple[str, str]:
    """Split a ``FrontMatterError`` message into (reason, human's next step).

    Why: DD-0005 §6 pins the translated template — ``"{loc}: entry {n} is
    malformed ({reason}) — {next step}"`` — and the duplicate-key row
    verbatim. ``parse_block``'s message texts are frozen (DD-0001's suite
    pins them), so the wrapper reads their shapes rather than re-deriving
    them: the duplicate-key row gets its pinned next step; the two rows
    that carry embedded guidance keep that guidance as the next step; the
    remaining grammar errors fall back to a generic step — no pinned text
    exists for them (DD-0005 §6). The offending content always stays in
    the reason bit (HLD-0001 §9.3).
    """
    if message.startswith("duplicate key "):
        key = message.removeprefix("duplicate key ")
        return message, f"remove the second {key} line"
    for guidance in _EMBEDDED_GUIDANCE:
        suffix = f" — {guidance}"
        if message.endswith(suffix):
            return message.removesuffix(suffix), guidance
    return message, "fix the line or delete the block"


# Trace: DD-0005 §2, §6
def _translate_error(
    err: FrontMatterError, path: str, opening_line: int, entry_number: int
) -> CollateralError:
    """Re-frame a block-internal ``FrontMatterError`` as a ``CollateralError``.

    Why the offset: ``parse_block`` numbers lines inside the sliced block —
    its opening fence is line 1 — while every message must point at the
    file (HLD-0002 §8). The opening-fence line anchors the block, so the
    absolute line = opening-fence line + (block-internal line - 1)
    (DD-0005 §2 wrapper mechanics). The file-framed texts ("file must
    start with…") cannot surface: the wrapper hands ``parse_block`` a block
    whose fence is at line 0, and the messages are re-framed into the
    block-framed §6 template, never reused verbatim (G7).
    """
    internal_line = err.line if err.line is not None else 1
    absolute_line = opening_line + internal_line - 1
    loc = f"{path}:{absolute_line}"
    reason, step = _reason_and_next_step(err.message)
    return CollateralError(
        f"{loc}: entry {entry_number} is malformed ({reason}) — {step}", loc
    )


# Trace: DD-0005 §2
def parse_entries(
    text: str, path: str = "<text>"
) -> tuple[list[Entry], list[CollateralError]]:
    """All ``+++`` blocks in document order; errors collected (DD-0005 §2).

    Every block is sliced out of the file text (fence lines inclusive) and
    parsed by DD-0001's frozen ``parse_block(fence="+++")`` — one algorithm,
    two framings (G7). Structural violations are COLLECTED, never raised:
    parsing continues with the next block so one bad entry never hides the
    rest of the file (HLD-0002 §8.1; G6) — the FAIL semantics live in the
    check layer (DD-0006). Returns ``(entries, errors)``, both in document
    order; no wall-clock and no run state, so the same input always yields
    the same output (HLD-0002 §8.5).
    """
    entries: list[Entry] = []
    errors: list[CollateralError] = []
    # Why keepends: the block slice must be the file's own lines — a rebuilt
    # join with a normalised separator would silently rewrite the text the
    # wrapper hands to parse_block (DD-0005 §2: slice the block, don't
    # rebuild it).
    lines = text.splitlines(keepends=True)
    entry_number = 0  # 1-based count of blocks opened in document order (§6)
    i = 0
    while i < len(lines):
        # Why this strip test: a fence line is one whose stripped content is
        # exactly "+++" — the identical recognition parse_block applies to
        # its own fences (G7) — so near-fence lines ("+++ widget", "++++")
        # and "---" lines stay prose, and whitespace-padded fences still
        # count (DD-0005 §1, §2).
        if lines[i].strip() != _FENCE:
            i += 1
            continue
        opening_line = i + 1  # 1-based, carried by every message (HLD-0002 §8)
        entry_number += 1
        # Why sequential, no lookahead: the first fence-looking line closes
        # the block — DD-0001 §1's rule verbatim; a pre-search for the
        # closing fence would misreport fence lines inside the block as
        # "unterminated".
        close = i + 1
        while close < len(lines) and lines[close].strip() != _FENCE:
            close += 1
        if close >= len(lines):
            # Why collected at EOF: an unclosed block has no closing fence
            # to point at, so the error names the opening fence instead
            # (DD-0005 §6 row 1); the block yields no entry, and scanning
            # stops because the file ends here.
            loc = f"{path}:{opening_line}"
            errors.append(
                CollateralError(
                    f"{loc}: entry {entry_number} is malformed "
                    f"(block opened here is never closed) — add the closing "
                    f"'{_FENCE}' line or delete the block",
                    loc,
                )
            )
            break
        try:
            fields, _consumed = parse_block(
                "".join(lines[i : close + 1]), fence=_FENCE
            )
        except FrontMatterError as err:
            # Why collect, not raise: one bad entry must never hide the rest
            # of the file — parsing continues with the next block
            # (HLD-0002 §8.1; G6). The FAIL semantics live in the check
            # layer (DD-0006), which turns collected errors into findings.
            errors.append(
                _translate_error(err, path, opening_line, entry_number)
            )
        else:
            entries.append(Entry(fields=fields, path=path, line=opening_line))
        i = close + 1
    return entries, errors


# Trace: DD-0005 §5
def load_collateral(collateral_dir: Path) -> tuple[list[Entry], list[CollateralError]]:
    """Entries from ``collateral_dir/*.md`` plus collected errors (DD-0005 §5).

    STUB: slice DD-0005h implements the sorted glob, the missing-directory
    rule (``([], [])``), and per-file parse + validate over the union.
    """
    raise NotImplementedError("DD-0005h: load_collateral (DD-0005 §5)")
