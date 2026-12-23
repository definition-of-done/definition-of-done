# Trace: DD-0007
"""Pack format parsing and the `dod pack` audit (DD-0007; HLD-0002 §5).

Why one module (ruling G2, 2026-12-20): the HLD calls the artifact a pack,
so the audit logic lives beside the parser — `cli.py` stays DD-0004's file
until their slice i closes (ruling G5 protocol); slice h then dispatches
`cmd_pack` to this module's `audit_pack`.

Why the audit is read-only (HLD-0002 §8.4): `dod pack` never rewrites the
pack; it only reports. Fixing is the compiler role's or a human's job —
the auditor does not edit the audited (AGENTS.md §6: no agent approves its
own work).

Why the resolver is imported, not re-implemented (ruling G6, 2026-12-20):
`resolve_evidence` is DD-0006's single implementation (landed `7f7d090`);
the staleness verdict (flag 4, ruled as proposed 2026-12-22) resolves the
cited ENTRY's evidence field through it — the same logic
`dod.collateral.evidence` uses.

Why nothing here judges collateral schema health or pack sections: schema
errors are `dod.collateral.schema`'s findings (no double jeopardy — DD-0006
§3.1 precedent), and audience selection is the compiler's judgment, not an
audit verdict (flag 5; HLD-0002 §5's split: "the CLI does the audit").
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dod.collection import Workspace

__all__ = ["Claim", "ReceiptState", "audit_pack", "parse_pack"]

# Trace: DD-0007 §2.2
# Plain language: matches an HTML comment that opens with the word
# "Collateral:", then an entry id of the shape "COL-" followed by exactly
# four digits, then a semicolon, then the word "Evidence:", then a path
# (anything at all, up to the comment's closing "-->"). Whitespace between
# the parts is flexible; the closing "-->" is required. Group 1 captures
# the entry id; group 2 captures the Evidence text verbatim (anchors
# included). The id grammar is DD-0005 §3's exactly, so "COL-99" and
# "COL-0001x" do NOT match — they are malformed comments, not citations.
_CITATION_RE = re.compile(
    r"<!--\s*Collateral:\s*(COL-\d{4});\s*Evidence:\s*(.+?)\s*-->"
)

# Trace: DD-0007 §2.1
# The four receipt states a claim can be in, in the order §2.1's rules
# judge them: grounded (a well-formed citation comment), marked (the
# literal "[unverified]" suffix), malformed (a Collateral comment that
# does not match the citation grammar), ungrounded (neither). A claim in
# "grounded" is never also judged by the other three (§2.1 closing rule).
ReceiptState = Literal["grounded", "marked", "malformed", "ungrounded"]


# Trace: DD-0007 §2.1
@dataclass(frozen=True)
class Claim:
    """One pack claim: its line and its receipt state (DD-0007 §2.1).

    Why frozen: claims are facts about the file as parsed, never mutated
    downstream (the audit only reads them — HLD-0002 §8.4).

    *line* is the claim bullet's 1-based line number — its identity in
    every message (§4 names claims by `path:line`). *citation* and
    *evidence* are set only when *state* is "grounded": the comment's COL
    id and its verbatim Evidence: text (anchors included — whether IT
    resolves is a separate question, flag 4).
    """

    line: int
    state: ReceiptState
    citation: str | None = None
    evidence: str | None = None


# Trace: DD-0007 §2
def parse_pack(path: Path) -> list[Claim] | None:
    """The pack's claims in file order, or None when unparseable (§2.1).

    Pinned rules (DD-0007 §2.1, approved as written 2026-12-22):

    1. The first non-empty line must be an H1 title ("#" + space +
       non-empty title); otherwise the pack is UNPARSEABLE and this
       returns None (the audit turns that into exit 2 — flag 2).
    2. A line starting with "- " (hyphen + space) opens one claim; its
       1-based line number is the claim's identity. Numbered list items
       are NOT claims.
    3. A claim's text is its bullet line PLUS the immediately following
       lines that start with whitespace (the receipt zone — flag 1). A
       blank line, another bullet, a heading, or EOF ends the claim; an
       indented comment after a blank line is an orphan, invisible here.
    4. Grounded: the text contains a comment matching `_CITATION_RE`
       (§2.2); first match wins; the cited COL id is the citation.
    5. Marked: otherwise the bullet line (trailing whitespace stripped)
       ends with the literal "[unverified]" (case-sensitive).
    6. Malformed: otherwise the text contains "<!--" + "Collateral:"
       (case-sensitive) that does NOT match the citation grammar (flag 3:
       a broken receipt is a defect even on an otherwise-marked claim).
    7. Ungrounded: otherwise.

    Why a list and not a dict keyed by line: file order IS the audit's
    reporting order (HLD-0002 §8.5 determinism), and line numbers are
    unique per file, so a list preserves both without a second sort.
    """
    raise NotImplementedError("DD-0007d: parse_pack (DD-0007 §2)")


# Trace: DD-0007 §3
def audit_pack(ws: Workspace, path: Path) -> int:
    """Audit one collateral pack; return the exit code (HLD-0002 §5).

    0 deliverable — every claim grounded and resolved, or marked
    '[unverified]'. 1 refuse — one or more offending claims, each named
    by line. 2 bad path / unparseable — the file does not exist, or it
    is not a pack (no H1). The pack is never written (HLD-0002 §8.4).

    Why *ws* and not *ws_dir* (flag 6, ruled as proposed): the caller —
    the CLI handler, slice h — constructs the Workspace after DD-0004 §1's
    discovery (the `GateContext.ws` precedent); WS001 rendering stays
    DD-0004's job. *path* is used AS GIVEN (standard path semantics —
    relative resolves against the process cwd, NOT against *ws*): the
    file to audit may live anywhere; no containment check (HLD-0002 §5).

    Why messages print to stdout (flag 7): the audit report is the
    command's product; the exit code carries the verdict. One line per
    offending claim, in claim-file order, no summary line.
    """
    raise NotImplementedError("DD-0007f: audit_pack (DD-0007 §3)")
