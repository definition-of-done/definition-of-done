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

from dod.collateral import Entry, load_collateral
from dod.collateral_checks import resolve_evidence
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

# Trace: DD-0007 §3.2
# Plain language: the literal text "COL-" followed by exactly four digits
# (a collateral entry id, e.g. "COL-0001") and nothing else; fullmatch()
# rejects "COL-1", "col-0001" and "COL-00001". This is DD-0005 §3's id
# grammar — the shape §2.2's citation grammar embeds — used to key the
# audit's id→entry map so only well-formed ids become keys (§3.2 step 1).
_COL_ID_RE = re.compile(r"COL-\d{4}")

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


# Trace: DD-0007 §2.1
# Plain language: decides ONE claim's receipt state from its bullet line and
# its receipt-zone text. The ORDER of the checks is the contract, and it is
# easy to misread from §2.1's numbered rules, so it is pinned here: a
# well-formed comment grounds the claim outright (rule 4); a BROKEN Collateral
# comment is then refused as malformed (rule 6) EVEN when the claim also wears
# an "[unverified]" suffix. Flag 3 (ruled), rule 6's own parenthetical ("a
# broken receipt is a defect even on an otherwise-marked claim"), and the §2.1
# closing rule ("the authoring is contradictory only when the comment is
# malformed") all put malformed ABOVE marked. Only a claim with no receipt at
# all reaches the suffix check (rule 5); failing that, ungrounded (rule 7).
# Split from parse_pack so the file-geometry loop stays about geometry and
# this stays about receipt semantics.
def _judge_claim(bullet: str, zone_text: str, line_no: int) -> Claim:
    """One claim's receipt state from its bullet line and zone text (§2.1)."""
    # Rule 4 — grounded: re.search scans in order, so the FIRST well-formed
    # citation in the zone grounds the claim (a duplicated receipt is a
    # drafting artifact; the earliest one is what the audit reports).
    match = _CITATION_RE.search(zone_text)
    if match is not None:
        return Claim(
            line=line_no,
            state="grounded",
            citation=match.group(1),
            evidence=match.group(2),
        )
    # Rule 6 — malformed: a Collateral comment present but NOT matching the
    # grammar. The trigger is case-sensitive ("<!--" + "Collateral:"); a
    # lowercase or absent trigger is not a broken receipt and falls through.
    if "<!--" in zone_text and "Collateral:" in zone_text:
        return Claim(line=line_no, state="malformed")
    # Rule 5 — marked: the BULLET LINE (not the whole zone) ends with the
    # literal, case-sensitive "[unverified]" once trailing whitespace is off.
    if bullet.rstrip().endswith("[unverified]"):
        return Claim(line=line_no, state="marked")
    # Rule 7 — ungrounded: no receipt, no mark.
    return Claim(line=line_no, state="ungrounded")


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
    # A missing path is the AUDIT's concern (§3.1 gives "file does not
    # exist" its own exit-2 message); this function reads the file and lets
    # an OSError propagate — audit_pack checks existence before calling.
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # Rule 1 — the H1 gate: the first NON-EMPTY line must be "# " + a
    # non-empty title. "Non-empty" is read as strip-non-blank, so leading
    # blank lines are tolerated (authors pad files); a prose first line, an
    # H2, "#Title", or an empty title makes the pack UNPARSEABLE (None →
    # the audit's exit 2, flag 2). A file with no non-empty line at all has
    # no H1 and is likewise unparseable.
    start = 0
    found_h1 = False
    for index, line in enumerate(lines):
        if line.strip():
            if not line.startswith("# ") or not line[2:].strip():
                return None
            found_h1 = True
            start = index + 1  # claims can only follow the H1 line
            break
    if not found_h1:
        return None

    # Rules 2-3 — walk the file collecting bullet claims and each claim's
    # receipt zone. A zone is the bullet line PLUS the immediately following
    # lines that start with whitespace AND are not blank; a blank line, an
    # unindented bullet, an unindented heading, or EOF ends it (flag 1: an
    # indented comment after a blank line is an orphan, never collected).
    claims: list[Claim] = []
    index = start
    total = len(lines)
    while index < total:
        line = lines[index]
        if not line.startswith("- "):
            index += 1
            continue
        zone = [line]
        cursor = index + 1
        while (
            cursor < total
            and lines[cursor][:1].isspace()
            and bool(lines[cursor].strip())
        ):
            zone.append(lines[cursor])
            cursor += 1
        # Rules 4-7 — judge the claim. Line numbers are 1-based: the claim's
        # identity in every audit message (§4 names claims by path:line).
        claims.append(_judge_claim(line, "\n".join(zone), index + 1))
        index = cursor
    return claims


# Trace: DD-0007 §4
# The seven audit findings, verbatim from the §4 table (approved as written
# 2026-12-22). Plain language: each carries the 3 bits in order — what
# happened / where and why / what to do next — with claims named path:line
# and source entries by their own loc. The test suite pins these same
# strings byte-for-byte (slice e), so any drift here surfaces as a red;
# that is the point of exact-text pins. Placeholders: {path} is the audited
# file as given, {line} the claim bullet's 1-based line, {col} the cited
# entry id, {docs_dir} ws.docs_dir, {entry_loc} the cited entry's own loc,
# {evidence} the entry's evidence value verbatim.
_MSG_NOT_FOUND = "{path}: pack file not found — no such file; check the path, or build the pack first"
_MSG_NO_H1 = "{path}: not a collateral pack — a pack's first line is '# <title>' (HLD-0002 §5); fix the file or point 'dod pack' at a real pack"
_MSG_UNGROUNDED = "{path}:{line}: claim is ungrounded — it carries neither a Collateral citation nor '[unverified]'; add '<!-- Collateral: COL-xxxx; Evidence: <path> -->' under it or append '[unverified]' to it"
_MSG_MALFORMED = "{path}:{line}: claim's Collateral comment is malformed — expected '<!-- Collateral: COL-xxxx; Evidence: <path> -->'; fix the comment or replace it with '[unverified]'"
_MSG_NONEXISTENT = "{path}:{line}: claim cites '{col}' — no such collateral entry — create an entry with that id in {docs_dir}/collateral/ or correct the citation"
_MSG_NO_EVIDENCE = "{path}:{line}: claim cites '{col}' — its entry carries no evidence path — add 'evidence: <path>' at {entry_loc} or re-mark the claim '[unverified]'"
_MSG_STALE = "{path}:{line}: claim cites '{col}' — its evidence does not resolve: '{evidence}' does not exist in the repo — fix the evidence path at {entry_loc} or re-mark the claim '[unverified]'"


# Trace: DD-0007 §3.2
def _resolve_grounded_claim(
    ws: Workspace, path: Path, line: int, citation: str, id_map: dict[str, Entry]
) -> str | None:
    """Resolve one grounded claim's cited entry; None when it passes (§3.2).

    Why a helper: only the grounded state needs resolution, and it has two
    sequential failure points (§3.2 steps 1-2 — the entry exists, then its
    evidence resolves). The other three states are decided in ``audit_pack``
    itself. ``None`` means "pass"; a string is the offending claim's §4
    message. *citation* is the COL id, already narrowed to ``str`` by the
    caller (a grounded claim always carries one — §2.1 rule 4).
    """
    # Step 1 — the cited entry exists. Looked up in the id→entry map; not
    # found → refusal naming the docs dir to create the entry in (§4).
    entry = id_map.get(citation)
    if entry is None:
        return _MSG_NONEXISTENT.format(
            path=path, line=line, col=citation, docs_dir=ws.docs_dir
        )
    # Step 2 — the ENTRY's evidence resolves (flag 4: the comment's
    # Evidence: text is NOT re-read; the source entry is what a human
    # fixes). Absent, empty, or non-string counts as no evidence (§4: the
    # no-evidence row fires for all three — an empty string must NOT fall
    # through to resolve_evidence, which would mislabel it stale). A
    # non-empty string is run through resolve_evidence — DD-0006's single
    # implementation (ruling G6), rooted at ws.root. Unresolvable → stale.
    evidence = entry.fields.get("evidence")
    if not isinstance(evidence, str) or not evidence:
        return _MSG_NO_EVIDENCE.format(
            path=path, line=line, col=citation, entry_loc=entry.loc()
        )
    if not resolve_evidence(evidence, ws.root):
        return _MSG_STALE.format(
            path=path,
            line=line,
            col=citation,
            evidence=evidence,
            entry_loc=entry.loc(),
        )
    return None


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
    # §3.1/§3.3: a missing file is the audit's OWN exit-2 case, with its own
    # §4 message; parse_pack is never reached and nothing is said about
    # claims. Why exists() and not a try/except around the read: the DD
    # names "the file does not exist" as this specific case; a path that
    # exists but fails to read is an I/O surprise the caller's crash path
    # owns (HLD-0001 §9.1), not a verdict invented here.
    if not path.exists():
        print(_MSG_NOT_FOUND.format(path=path))
        return 2

    # §3.1/§3.3: an unparseable pack (no H1) is exit 2 with the no-H1 text
    # and NOTHING about claims — "a pack that is not a pack is not audited"
    # (flag 2). parse_pack returns None for exactly this case.
    claims = parse_pack(path)
    if claims is None:
        print(_MSG_NO_H1.format(path=path))
        return 2

    # §3.2 step 1: the id→entry map. load_collateral on a missing dir is
    # ([], []) (sorted glob; HLD-0002 §8.3), so every citation is then
    # nonexistent → refusals, never a crash. Only string ids fully matching
    # the COL grammar become keys, and duplicates keep the FIRST occurrence
    # (§3.2; uniqueness is load_collateral's collected error, not re-judged
    # here — §2.3, no double jeopardy, so the error list is discarded).
    entries, _ = load_collateral(ws.docs_dir / "collateral")
    id_map: dict[str, Entry] = {}
    for entry in entries:
        entry_id = entry.fields.get("id")
        if (
            isinstance(entry_id, str)
            and _COL_ID_RE.fullmatch(entry_id)
            and entry_id not in id_map
        ):
            id_map[entry_id] = entry

    # §3.2/§3.3: judge each claim in file order (parse_pack preserves it);
    # collect the offending messages, then print one line per claim, in
    # order, no summary. A "marked" claim passes without resolution (§2.1
    # rule 5) and prints nothing.
    offending: list[str] = []
    for claim in claims:
        if claim.state == "grounded":
            # §2.1 rule 4 guarantees a grounded claim carries its citation
            # (set from the grammar's group 1); the guard narrows the type
            # for mypy and is unreachable in practice.
            citation = claim.citation
            if citation is not None:
                message = _resolve_grounded_claim(
                    ws, path, claim.line, citation, id_map
                )
                if message is not None:
                    offending.append(message)
        elif claim.state == "malformed":
            offending.append(_MSG_MALFORMED.format(path=path, line=claim.line))
        elif claim.state == "ungrounded":
            offending.append(_MSG_UNGROUNDED.format(path=path, line=claim.line))

    for message in offending:
        print(message)
    return 1 if offending else 0
