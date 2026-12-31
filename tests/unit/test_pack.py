# Trace: UC-0005
"""Red tests for the pack module — DD-0007 §2 (parse) + §3-§4 (audit).

Why: these tests are the executable form of the approved DD-0007 contract
(approved as written 2026-12-22, #30 — all 8 flags as proposed). The §2
section pins the parse: the H1 gate (flag 2), bullet claims, the receipt
zone (flag 1), the four receipt states and their precedence (flags 2/3),
and the citation grammar (§2.2). The §3-§4 section pins the audit:
``audit_pack``'s exit codes (0/1/2), the exact §4 message texts, the
staleness verdict on the SOURCE entry's evidence (flag 4), stdout
one-line-per-claim with no summary (flag 7), and the missing-dir /
duplicate-id edge rules.

Written before the implementation (tests-first, AGENTS.md §5). The §2
behavioural tests are GREEN (parsing landed, ``9934b11``); the §3-§4
audit tests are RED through the ``audit_pack`` stub with
``NotImplementedError("DD-0007f: ...")`` — never a collection error
(DD-0002b lesson).

Declared exception: the citation-grammar tests pin the ``_CITATION_RE``
constant verbatim from §2.2 — GREEN by design (the DD §1 surface row:
"tests pin the grammar directly"); they are grammar pins, not false reds.

Anchors: UC-0005 S3 (a broken evidence link downgrades, not disappears —
the marked/malformed states + the no-evidence/stale refusals) and S4 (an
unverified claim is caught — the ungrounded refusal). Filesystem fixtures
use ``tmp_path`` (STD-0001 §5/§7 — no ``conftest.py``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dod.collection import Workspace
from dod.pack import _CITATION_RE, audit_pack, parse_pack

# Trace: DD-0007 §2 (file-level anchor UC-0005; restated on each pin).


def _pack(tmp_path: Path, text: str, name: str = "pack.md") -> Path:
    """Write a pack file under *tmp_path* and return its path.

    Why: every parse fixture is a real file on disk (parse_pack takes a
    Path — DD-0007 §2); one helper keeps each test's setup to a single
    line so the assertion stays the subject (the test_collateral_checks.py
    _write precedent).
    """
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# §2.1 rule 1 — the H1 gate (flag 2: no H1 → unparseable → audit exit 2)
# ---------------------------------------------------------------------------
# Trace: DD-0007 §2.1 rule 1


def test_first_nonempty_line_must_be_h1(tmp_path: Path) -> None:
    """Blank lines before the H1 are fine; the FIRST NON-EMPTY line is the gate.

    Why: §2.1 rule 1 says "the first non-empty line must be an H1 title" —
    leading blank lines do not make a file unparseable (authors pad files).
    """
    path = _pack(tmp_path, "\n\n# Title\n\n- a claim\n")
    claims = parse_pack(path)
    assert claims is not None
    assert [c.line for c in claims] == [5]


# Trace: UC-0005
def test_leading_text_is_unparseable(tmp_path: Path) -> None:
    """A file whose first non-empty line is prose is not a pack (→ None).

    Why: §2.1 rule 1 / flag 2 — a pack without a title is audited as
    unparseable (exit 2), never as noise with zero claims.
    """
    path = _pack(tmp_path, "Some intro prose.\n\n# Title\n")
    assert parse_pack(path) is None


# Trace: UC-0005
def test_h2_first_is_unparseable(tmp_path: Path) -> None:
    """An H2 as the first line is not an H1 gate pass (→ None).

    Why: rule 1 pins "#" + space + non-empty title; "##" is a different
    heading level and the gate says so explicitly.
    """
    path = _pack(tmp_path, "## Section\n\n- a claim\n")
    assert parse_pack(path) is None


# Trace: UC-0005
def test_h1_requires_space_after_hash(tmp_path: Path) -> None:
    """"#Title" (no space) is not an H1 (→ None).

    Why: rule 1's shape is "#" + SPACE + non-empty title — the CommonMark
    form; "#Title" is not a heading at all.
    """
    path = _pack(tmp_path, "#Title\n\n- a claim\n")
    assert parse_pack(path) is None


# Trace: UC-0005
def test_h1_requires_nonempty_title(tmp_path: Path) -> None:
    """A bare "#" or "# " with an empty title is not an H1 (→ None).

    Why: rule 1 requires a non-empty title; a title-less heading gives the
    pack no identity, so the audit refuses it as unparseable.
    """
    assert parse_pack(_pack(tmp_path, "#\n\n- a claim\n")) is None
    assert parse_pack(_pack(tmp_path, "# \n\n- a claim\n")) is None


# Trace: UC-0005
def test_empty_file_is_unparseable(tmp_path: Path) -> None:
    """A zero-byte file has no H1 → None (the file EXISTS; this is parse, not existence).

    Why: §3.1 puts "file does not exist" on the audit (exit 2 with its own
    message); parse's job is the H1 gate, and an empty file fails it.
    """
    assert parse_pack(_pack(tmp_path, "")) is None


# Trace: UC-0005
def test_whitespace_only_file_is_unparseable(tmp_path: Path) -> None:
    """Whitespace-only content has no non-empty line → no H1 → None.

    Why: same gate as the empty file — "first NON-EMPTY line" over
    whitespace-only content finds nothing to gate on.
    """
    assert parse_pack(_pack(tmp_path, "   \n\t\n\n")) is None


# ---------------------------------------------------------------------------
# §2.1 rule 2 — claims are bullet lines
# ---------------------------------------------------------------------------
# Trace: DD-0007 §2.1 rule 2


def test_h1_without_claims_is_empty_list(tmp_path: Path) -> None:
    """A valid H1 with no bullets parses to [] — NOT None (flag 2's other half).

    Why: flag 2 (ruled) — zero claims under a valid H1 is a VACUOUS PASS at
    the audit (exit 0); the parse layer's half is an empty list. None means
    "not a pack"; [] means "a pack with nothing in it".
    """
    path = _pack(tmp_path, "# Title\n\n## Developer\n\nnothing claim-shaped here\n")
    assert parse_pack(path) == []


# Trace: UC-0005
def test_numbered_items_are_not_claims(tmp_path: Path) -> None:
    """Numbered list items (1. ...) do not open claims.

    Why: §2.1 rule 2 — "numbered list items are NOT claims"; the HLD's own
    example is a bullet, and pinning more shape than the HLD shows is
    invention (reviewer flag 2).
    """
    path = _pack(tmp_path, "# Title\n\n1. first item\n2. second item\n")
    assert parse_pack(path) == []


# Trace: UC-0005
def test_claim_line_number_is_one_based(tmp_path: Path) -> None:
    """A claim's line is its 1-based bullet line — its identity in every message.

    Why: §2.1 rule 2 + §4 — messages name claims by `path:line`; the
    numbering base is pinned here so the audit's messages cannot drift.
    """
    path = _pack(tmp_path, "# Title\n\n<!-- not a claim -->\n- the claim\n")
    claims = parse_pack(path)
    assert claims is not None
    assert len(claims) == 1
    assert claims[0].line == 4


# Trace: UC-0005
def test_multiple_claims_keep_file_order(tmp_path: Path) -> None:
    """Claims come back in file order — the audit's reporting order (§8.5).

    Why: HLD-0002 §8.5 determinism — output order is file order, no set or
    dict iteration leaks; a three-claim file pins the sequence.
    """
    path = _pack(tmp_path, "# Title\n\n- alpha\n\n- beta\n\n- gamma\n")
    claims = parse_pack(path)
    assert claims is not None
    assert [c.line for c in claims] == [3, 5, 7]


# ---------------------------------------------------------------------------
# §2.1 rule 3 — the receipt zone (flag 1)
# ---------------------------------------------------------------------------
# Trace: DD-0007 §2.1 rule 3


def test_indented_comment_after_bullet_grounds(tmp_path: Path) -> None:
    """The HLD's own example shape: comment on the indented line after the bullet.

    Why: flag 1 (ruled) — the receipt zone is the bullet line PLUS the
    immediately-following indented lines; the HLD §5 example puts the
    comment there, and the parse is pinned against it.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- Gate checks run fully offline — no data leaves the machine.\n"
        "  <!-- Collateral: COL-0007; Evidence: docs/ARCHITECTURE.md#5-gates -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert len(claims) == 1
    assert claims[0].state == "grounded"
    assert claims[0].citation == "COL-0007"
    assert claims[0].evidence == "docs/ARCHITECTURE.md#5-gates"


# Trace: UC-0005
def test_comment_on_the_bullet_line_grounds(tmp_path: Path) -> None:
    """A receipt comment on the bullet's own line also grounds the claim.

    Why: flag 1 — the zone starts AT the bullet line, so a same-line
    comment is inside it; authors who keep it on one line are not punished.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- Offline gates <!-- Collateral: COL-0001; Evidence: docs/X.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "grounded"
    assert claims[0].citation == "COL-0001"


# Trace: UC-0005
def test_indented_text_joins_the_zone(tmp_path: Path) -> None:
    """Indented continuation text is claim text; a comment later in the zone grounds it.

    Why: rule 3 — the zone is the bullet PLUS following indented lines;
    wrapped claim prose is part of the claim, and the grammar search runs
    over the whole zone text, not just the bullet.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- A claim that wraps\n"
        "    onto a second indented line\n"
        "    <!-- Collateral: COL-0002; Evidence: docs/Y.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "grounded"
    assert claims[0].citation == "COL-0002"


# Trace: UC-0005
def test_blank_line_ends_the_zone(tmp_path: Path) -> None:
    """A comment after a blank line is an orphan — invisible; the claim stays ungrounded.

    Why: flag 1 (ruled) — the zone ends at a blank line; an orphaned
    comment does not ground. This is the flag's cost, pinned.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- An ungrounded claim\n"
        "\n"
        "  <!-- Collateral: COL-0003; Evidence: docs/Z.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "ungrounded"
    assert claims[0].citation is None


# Trace: UC-0005
def test_next_bullet_ends_the_zone(tmp_path: Path) -> None:
    """Another bullet ends the previous claim's zone; the next claim gets its own.

    Why: rule 3 — "another bullet ... ends the claim"; without this pin, a
    greedy zone would let claim B's receipt ground claim A (double grounding).
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- Claim one, no receipt\n"
        "- Claim two\n"
        "  <!-- Collateral: COL-0004; Evidence: docs/W.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert [c.state for c in claims] == ["ungrounded", "grounded"]
    assert [c.line for c in claims] == [3, 4]
    assert claims[1].citation == "COL-0004"


# Trace: UC-0005
def test_heading_ends_the_zone(tmp_path: Path) -> None:
    """A heading ends the claim; indented lines after it belong to no claim.

    Why: rule 3 — "a blank line, another bullet, a heading, or EOF ends the
    claim"; a receipt comment under a new heading is orphaned, not borrowed.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- A claim\n"
        "    indented continuation\n"
        "## Developer\n"
        "    <!-- Collateral: COL-0005; Evidence: docs/V.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "ungrounded"


# ---------------------------------------------------------------------------
# §2.1 rules 4-7 — the four receipt states
# ---------------------------------------------------------------------------
# Trace: DD-0007 §2.1 rules 4-7


def test_grounded_claim_carries_citation_and_evidence(tmp_path: Path) -> None:
    """A grounded claim carries the COL id and the verbatim Evidence text.

    Why: §2.1 rule 4 — first match wins and "the cited COL id is the
    claim's citation"; the audit's staleness verdict (flag 4) reads the
    ENTRY's field, but the claim still records what the compiler wrote.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n- Claim\n  <!-- Collateral: COL-0042; Evidence: docs/A.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "grounded"
    assert claims[0].citation == "COL-0042"
    assert claims[0].evidence == "docs/A.md"


# Trace: UC-0005
def test_evidence_value_kept_verbatim_with_anchor(tmp_path: Path) -> None:
    """The Evidence value keeps its text verbatim — anchors included.

    Why: §2.2 — "the Evidence value keeps its text verbatim (anchors
    included) — it is what the compiler recorded"; the parse must not
    strip the #anchor fragment.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- Claim\n"
        "  <!-- Collateral: COL-0006; Evidence: docs/ARCHITECTURE.md#5-gates -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].evidence == "docs/ARCHITECTURE.md#5-gates"


# Trace: UC-0005
def test_first_match_wins(tmp_path: Path) -> None:
    """Two comments in one zone: the FIRST well-formed citation grounds the claim.

    Why: §2.1 rule 4 — "first match wins"; a duplicated receipt is a
    drafting artifact, and the audit must be deterministic about which one
    it reports.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- Claim\n"
        "  <!-- Collateral: COL-0007; Evidence: docs/first.md -->\n"
        "  <!-- Collateral: COL-0008; Evidence: docs/second.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "grounded"
    assert claims[0].citation == "COL-0007"
    assert claims[0].evidence == "docs/first.md"


# Trace: UC-0005
def test_marked_suffix_state(tmp_path: Path) -> None:
    """A bullet ending with the literal "[unverified]" is marked (S3's demoted claim).

    Why: §2.1 rule 5 — marked claims pass WITHOUT resolution; UC-0005 S3's
    broken-evidence claim survives as a demoted, honest claim instead of
    disappearing.
    """
    path = _pack(tmp_path, "# Title\n\n- A claim with no receipt [unverified]\n")
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "marked"
    assert claims[0].citation is None
    assert claims[0].evidence is None


# Trace: UC-0005
def test_marked_suffix_is_case_sensitive(tmp_path: Path) -> None:
    """"[UNVERIFIED]" does not mark — the literal is case-sensitive.

    Why: §2.1 rule 5 pins the literal "[unverified]" (case-sensitive); an
    uppercase variant is ordinary prose and stays ungrounded (refused).
    """
    path = _pack(tmp_path, "# Title\n\n- A claim [UNVERIFIED]\n")
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "ungrounded"


# Trace: UC-0005
def test_marked_suffix_trailing_whitespace_stripped(tmp_path: Path) -> None:
    """Trailing whitespace after "[unverified]" does not defeat the mark.

    Why: §2.1 rule 5 — "the bullet line (trailing whitespace stripped)
    ends with the literal"; editors leave trailing spaces, authors should not.
    """
    path = _pack(tmp_path, "# Title\n\n- A claim [unverified]   \n")
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "marked"


# Trace: UC-0005
def test_marked_suffix_must_end_the_bullet(tmp_path: Path) -> None:
    """A mid-line "[unverified]" is not the marker — the claim stays ungrounded.

    Why: rule 5 pins the suffix at the END of the bullet line; a mid-line
    occurrence is decorative text, and treating it as a mark would let
    claims launder themselves anywhere in the line.
    """
    path = _pack(tmp_path, "# Title\n\n- [unverified] the claim continues\n")
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "ungrounded"


# Trace: UC-0005
def test_ungrounded_plain_bullet(tmp_path: Path) -> None:
    """A bullet with neither a receipt nor the marker is ungrounded (S4's catch).

    Why: §2.1 rule 7 — the default state; UC-0005 S4's "unverified claim
    presented as fact" is exactly this claim, and the audit refuses it.
    """
    path = _pack(tmp_path, "# Title\n\n- We are the best, trust us\n")
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "ungrounded"
    assert claims[0].citation is None
    assert claims[0].evidence is None


# ---------------------------------------------------------------------------
# §2.1 rules 4-7 precedence (flags 2/3) + the malformed trigger
# ---------------------------------------------------------------------------
# Trace: DD-0007 §2.1 closing rule; flag 3


def test_grounded_comment_beats_unverified_suffix(tmp_path: Path) -> None:
    """A well-formed comment grounds the claim outright, suffix or no suffix.

    Why: §2.1's closing rule — a rule-4 claim is "never also judged by
    rules 5-7"; the comment wins over any "[unverified]" on the same claim.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- A claim [unverified]\n"
        "  <!-- Collateral: COL-0009; Evidence: docs/B.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "grounded"
    assert claims[0].citation == "COL-0009"


# Trace: UC-0005
def test_malformed_comment_beats_unverified_suffix(tmp_path: Path) -> None:
    """Flag 3 (ruled): a broken receipt is refused even on a marked claim.

    Why: §2.1 rule 6 runs before rule 5 — authored noise (a Collateral
    comment that does not parse) is a defect the author must clean up,
    not something the suffix launders away.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- A claim [unverified]\n"
        "  <!-- Collateral: COL-99; Evidence: docs/C.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "malformed"


# Trace: UC-0005
def test_malformed_col_id_shape(tmp_path: Path) -> None:
    """A Collateral comment whose id is not COL-<four digits> is malformed.

    Why: §2.2 — the id grammar is DD-0005 §3's exactly; "COL-99" is a
    broken receipt (rule 6), not a citation and not silence.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n- A claim\n  <!-- Collateral: COL-99; Evidence: docs/D.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "malformed"
    assert claims[0].citation is None


# Trace: UC-0005
def test_malformed_missing_evidence_part(tmp_path: Path) -> None:
    """A Collateral comment with the id but no Evidence part is malformed.

    Why: §2.2 requires the "Evidence:" part; its absence makes the comment
    a broken receipt (rule 6) — FR-2 wants every claim to cite evidence.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n- A claim\n  <!-- Collateral: COL-0010 -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "malformed"


# Trace: UC-0005
def test_lowercase_collateral_trigger_is_ungrounded_not_malformed(tmp_path: Path) -> None:
    """The malformed trigger is case-sensitive: lowercase "collateral:" is invisible.

    Why: §2.1 rule 6 pins "<!--" + "Collateral:" (case-sensitive); a
    lowercase comment never triggers rule 6, so the claim falls to rule 7
    (ungrounded) — a different refusal message, not a malformed one.
    """
    path = _pack(
        tmp_path,
        "# Title\n\n"
        "- A claim\n"
        "  <!-- collateral: COL-0011; Evidence: docs/E.md -->\n",
    )
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "ungrounded"


# ---------------------------------------------------------------------------
# §2.2 — the citation grammar (pins slice b's landed constant; GREEN by design)
# ---------------------------------------------------------------------------
# Trace: DD-0007 §2.2


def test_grammar_whitespace_between_parts_is_flexible() -> None:
    """Whitespace after "Collateral:" and after ";" is flexible; the shape still matches.

    Why: §2.2's "\\s*" sits after "Collateral:" and after ";"; the id
    itself must come right after the colon-run and the ";" right after
    the four digits. "<!--Collateral:COL-0001;Evidence:x-->" (no spaces
    anywhere) and the spaced form are the same citation.
    """
    tight = _CITATION_RE.search("<!--Collateral:COL-0001;Evidence:x-->")
    assert tight is not None
    assert tight.group(1) == "COL-0001"
    assert tight.group(2) == "x"
    spaced = _CITATION_RE.search("<!--  Collateral:  COL-0002;  Evidence: y -->")
    assert spaced is not None
    assert spaced.group(1) == "COL-0002"


# Trace: UC-0005
def test_grammar_rejects_short_id() -> None:
    """"COL-99" (two digits) does not match — the id needs exactly four digits.

    Why: §2.2 — "COL-99 ... [is a] malformed comment, not [a] citation".
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-99; Evidence: x -->") is None


# Trace: UC-0005
def test_grammar_rejects_long_id() -> None:
    """"COL-00001" (five digits) does not match — the semicolon must follow four digits.

    Why: §2.2 — the id grammar is DD-0005 §3's exactly; a fifth digit makes
    the comment malformed rather than a near-miss citation.
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-00001; Evidence: x -->") is None


# Trace: UC-0005
def test_grammar_rejects_trailing_char_id() -> None:
    """"COL-0001x" does not match — no stray character may follow the four digits.

    Why: §2.2 — "COL-0001x [is a] malformed comment, not [a] citation";
    the ";" must come right after the digits.
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-0001x; Evidence: x -->") is None


# Trace: UC-0005
def test_grammar_requires_closing_comment() -> None:
    """Without the closing "-->" there is no citation — the grammar requires it.

    Why: §2.2 — "the closing --> is required"; an unterminated comment is
    authored noise, and the parse must not invent a receipt from it.
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-0012; Evidence: x") is None


# Trace: UC-0005
def test_grammar_captures_evidence_verbatim() -> None:
    """Group 2 captures the Evidence text verbatim, anchors and all, up to "-->".

    Why: §2.2 — "the Evidence value keeps its text verbatim (anchors
    included)"; the lazy capture stops at the first "-->" and strips only
    surrounding whitespace.
    """
    match = _CITATION_RE.search(
        "<!-- Collateral: COL-0013; Evidence: docs/ARCHITECTURE.md#5-gates -->"
    )
    assert match is not None
    assert match.group(2) == "docs/ARCHITECTURE.md#5-gates"


# ---------------------------------------------------------------------------
# §3-§4 — the audit: audit_pack exit codes + the exact §4 message texts
# ---------------------------------------------------------------------------
# Trace: DD-0007 §3, §4 (file-level anchor UC-0005; restated per test).


# The seven §4 findings, verbatim (placeholders filled per test). Plain
# language: each template is one row of the §4 table — what happened /
# where+why / what to do next — with claims named path:line and source
# entries by their own loc. Pinned once here so every test asserts against
# the exact string the implementation must emit (DD §4 forbids rewording;
# the em dashes and § are part of the contract, not decoration).
MSG_NOT_FOUND = "{path}: pack file not found — no such file; check the path, or build the pack first"
MSG_NO_H1 = "{path}: not a collateral pack — a pack's first line is '# <title>' (HLD-0002 §5); fix the file or point 'dod pack' at a real pack"
MSG_UNGROUNDED = "{path}:{line}: claim is ungrounded — it carries neither a Collateral citation nor '[unverified]'; add '<!-- Collateral: COL-xxxx; Evidence: <path> -->' under it or append '[unverified]' to it"
MSG_MALFORMED = "{path}:{line}: claim's Collateral comment is malformed — expected '<!-- Collateral: COL-xxxx; Evidence: <path> -->'; fix the comment or replace it with '[unverified]'"
MSG_NONEXISTENT = "{path}:{line}: claim cites '{col}' — no such collateral entry — create an entry with that id in {docs_dir}/collateral/ or correct the citation"
MSG_NO_EVIDENCE = "{path}:{line}: claim cites '{col}' — its entry carries no evidence path — add 'evidence: <path>' at {entry_loc} or re-mark the claim '[unverified]'"
MSG_STALE = "{path}:{line}: claim cites '{col}' — its evidence does not resolve: '{evidence}' does not exist in the repo — fix the evidence path at {entry_loc} or re-mark the claim '[unverified]'"


def _entry_block(entry_id: str, evidence: str | None = None) -> str:
    """One collateral entry as a ``+++`` fence block (DD-0005 §2 format).

    Why minimal (id + optional evidence): the audit reads only the entry's
    id (the map key) and its evidence field (§3.2); the other fields
    (kind, claim, tags) are irrelevant to the pack audit and would only add
    fixture noise. Omitting ``evidence`` models the §3.2 "no evidence" case
    (field absent) faithfully — a non-string or empty value behaves the same
    way (§4: "absent, empty, or non-string").
    """
    lines = ["+++", f"id: {entry_id}"]
    if evidence is not None:
        lines.append(f"evidence: {evidence}")
    lines.append("+++")
    return "\n".join(lines) + "\n"


def _audit_setup(
    tmp_path: Path,
    *,
    pack_text: str,
    entries: str = "",
    evidence_files: tuple[str, ...] = (),
) -> tuple[Workspace, Path]:
    """Build a Workspace + collateral entries + evidence files + a pack.

    Returns ``(ws, pack_path)``. The collateral dir is
    ``ws.docs_dir / "collateral"`` (tmp_path/docs/collateral — no ``.dod/``,
    so Workspace resolves the root layout, DD-0002 §2); ``entries`` is
    written to ``entries.md`` there ONLY when non-empty, so a test can
    exercise the missing-dir rule by passing nothing. Each name in
    ``evidence_files`` is created under ``ws.root`` (tmp_path) so
    ``resolve_evidence`` — which joins evidence to ws.root — can find it.
    The pack lives at ``tmp_path/pack.md``; its path is what §4's ``{path}``
    renders (audit_pack uses *path* as given, no containment check).
    """
    ws = Workspace(tmp_path)
    collateral_dir = ws.docs_dir / "collateral"
    if entries:
        collateral_dir.mkdir(parents=True, exist_ok=True)
        (collateral_dir / "entries.md").write_text(entries, encoding="utf-8")
    for rel in evidence_files:
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("evidence\n", encoding="utf-8")
    pack_path = tmp_path / "pack.md"
    pack_path.write_text(pack_text, encoding="utf-8")
    return ws, pack_path


# Trace: DD-0007 §3.1 (exit 0 — the deliverable verdict).


def test_audit_all_grounded_and_resolved_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A grounded claim whose ENTRY evidence resolves → exit 0, no output.

    Why: the verdict table's pass condition (HLD-0002 §5) — "every claim
    cites a resolvable COL-xxxx whose evidence resolves". The evidence that
    resolves is the ENTRY's field (docs/real.md, created under ws.root); the
    pack comment's ``Evidence:`` text is NOT resolved (flag 4), so the audit
    passes on the source even though the comment is not re-read.
    """
    entries = _entry_block("COL-0001", evidence="docs/real.md")
    pack = (
        "# Title\n\n"
        "- Offline gates.\n"
        "  <!-- Collateral: COL-0001; Evidence: docs/real.md -->\n"
    )
    ws, path = _audit_setup(
        tmp_path, pack_text=pack, entries=entries, evidence_files=("docs/real.md",)
    )
    assert audit_pack(ws, path) == 0
    assert capsys.readouterr().out == ""


# Trace: UC-0005
def test_audit_marked_claim_passes_without_resolution(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An ``[unverified]`` claim passes with no entry and no output (S3).

    Why: §2.1 rule 5 + the verdict table — marked claims pass WITHOUT
    resolution. No collateral dir is even needed; the claim is honest about
    being unverified, so the audit delivers it (UC-0005 S3's demoted claim).
    """
    pack = "# Title\n\n- A claim we could not verify [unverified]\n"
    ws, path = _audit_setup(tmp_path, pack_text=pack)
    assert audit_pack(ws, path) == 0
    assert capsys.readouterr().out == ""


# Trace: UC-0005
def test_audit_zero_claims_is_a_vacuous_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Flag 2 (ruled): a valid pack with no claims passes — exit 0, no output.

    Why: "every claim ... passes" is vacuously true with zero claims. The
    no-H1 case is exit 2, but a PARSEABLE pack (H1 present) with nothing
    claim-shaped is a deliverable, not a refusal.
    """
    pack = "# Title\n\n## Developer\n\nNo bullet claims here.\n"
    ws, path = _audit_setup(tmp_path, pack_text=pack)
    assert audit_pack(ws, path) == 0
    assert capsys.readouterr().out == ""


# Trace: UC-0005
def test_audit_mixed_grounded_and_marked_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Grounded+resolved and marked claims together → exit 0, no output.

    Why: the pass condition is per-claim; a pack may mix receipts. This pins
    that one marked claim does not poison a grounded one (and vice versa).
    """
    entries = _entry_block("COL-0002", evidence="docs/real.md")
    pack = (
        "# Title\n\n"
        "- Grounded.\n"
        "  <!-- Collateral: COL-0002; Evidence: docs/real.md -->\n"
        "- Marked. [unverified]\n"
    )
    ws, path = _audit_setup(
        tmp_path, pack_text=pack, entries=entries, evidence_files=("docs/real.md",)
    )
    assert audit_pack(ws, path) == 0
    assert capsys.readouterr().out == ""


# Trace: DD-0007 §3.1, §4 (exit 1 — the refuse verdict, exact texts).


def test_audit_ungrounded_claim_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A claim with neither citation nor marker → exit 1 + the exact §4 text.

    Why: UC-0005 S4 — "unverified claim presented as fact" is the core
    catch. The message names the claim by path:line and gives the author
    both fixes (add a receipt, or mark it).
    """
    pack = "# Title\n\n- We are the best, trust us\n"
    ws, path = _audit_setup(tmp_path, pack_text=pack)
    assert audit_pack(ws, path) == 1
    expected = MSG_UNGROUNDED.format(path=path, line=3)
    assert capsys.readouterr().out == expected + "\n"


# Trace: UC-0005
def test_audit_malformed_comment_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A Collateral comment that does not parse → exit 1 + the exact §4 text.

    Why: flag 3 (ruled) — a broken receipt is a defect. COL-99 is not a
    valid id (needs four digits), so the comment is malformed even though it
    looks like a receipt; the author must fix it, not launder it.
    """
    pack = (
        "# Title\n\n"
        "- A claim\n"
        "  <!-- Collateral: COL-99; Evidence: docs/x.md -->\n"
    )
    ws, path = _audit_setup(tmp_path, pack_text=pack)
    assert audit_pack(ws, path) == 1
    expected = MSG_MALFORMED.format(path=path, line=3)
    assert capsys.readouterr().out == expected + "\n"


# Trace: UC-0005
def test_audit_nonexistent_entry_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A grounded claim citing an id absent from the map → exit 1 + §4 text.

    Why: §3.2 step 1 — the citation is looked up in the id→entry map; not
    found → refusal (message 5), naming the docs_dir to create the entry in.
    The map has COL-0001 but the pack cites COL-0002.
    """
    entries = _entry_block("COL-0001", evidence="docs/real.md")
    pack = (
        "# Title\n\n"
        "- A claim\n"
        "  <!-- Collateral: COL-0002; Evidence: docs/real.md -->\n"
    )
    ws, path = _audit_setup(
        tmp_path, pack_text=pack, entries=entries, evidence_files=("docs/real.md",)
    )
    assert audit_pack(ws, path) == 1
    expected = MSG_NONEXISTENT.format(
        path=path, line=3, col="COL-0002", docs_dir=ws.docs_dir
    )
    assert capsys.readouterr().out == expected + "\n"


# Trace: UC-0005
def test_audit_entry_without_evidence_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Flag 8 (ruled): a cited entry with no evidence field → exit 1, not a pass.

    Why: the verdict table's pass condition requires evidence to RESOLVE;
    "no evidence does not resolve" (§4) — the vacuous-pass reading is
    rejected. The message names the entry's own loc so a human knows where
    to add ``evidence:``. The entry's fence opens at line 1 of entries.md.
    """
    entries = _entry_block("COL-0001")  # no evidence field
    pack = (
        "# Title\n\n"
        "- A claim\n"
        "  <!-- Collateral: COL-0001; Evidence: docs/x.md -->\n"
    )
    ws, path = _audit_setup(tmp_path, pack_text=pack, entries=entries)
    entry_loc = f"{ws.docs_dir / 'collateral' / 'entries.md'}:1"
    assert audit_pack(ws, path) == 1
    expected = MSG_NO_EVIDENCE.format(
        path=path, line=3, col="COL-0001", entry_loc=entry_loc
    )
    assert capsys.readouterr().out == expected + "\n"


# Trace: UC-0005
def test_audit_stale_evidence_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A cited entry whose evidence path does not exist → exit 1 + §4 text.

    Why: flag 4 (ruled) — the staleness verdict resolves the ENTRY's
    evidence field (not the pack comment's). docs/missing.md is deliberately
    not created, so ``resolve_evidence`` is False → refusal naming the
    evidence verbatim and the entry's loc.
    """
    entries = _entry_block("COL-0001", evidence="docs/missing.md")
    pack = (
        "# Title\n\n"
        "- A claim\n"
        "  <!-- Collateral: COL-0001; Evidence: docs/missing.md -->\n"
    )
    ws, path = _audit_setup(tmp_path, pack_text=pack, entries=entries)
    entry_loc = f"{ws.docs_dir / 'collateral' / 'entries.md'}:1"
    assert audit_pack(ws, path) == 1
    expected = MSG_STALE.format(
        path=path,
        line=3,
        col="COL-0001",
        evidence="docs/missing.md",
        entry_loc=entry_loc,
    )
    assert capsys.readouterr().out == expected + "\n"


# Trace: DD-0007 §3.1 (exit 2 — bad path / unparseable).


def test_audit_missing_pack_file_is_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A path that does not exist → exit 2 + the not-found text, nothing else.

    Why: §3.1/§3.3 — "file does not exist" is the audit's own exit-2 case
    with its own message; parse_pack is never reached, and nothing is said
    about claims. The pack is simply not there.
    """
    ws = Workspace(tmp_path)
    missing = tmp_path / "nope.md"
    assert audit_pack(ws, missing) == 2
    expected = MSG_NOT_FOUND.format(path=missing)
    assert capsys.readouterr().out == expected + "\n"


# Trace: UC-0005
def test_audit_no_h1_is_exit_2_and_says_nothing_about_claims(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file whose first line is not an H1 → exit 2 + the no-H1 text only.

    Why: §3.3 — "a pack that is not a pack is not audited": the exit-2 case
    prints its own message and NOTHING about claims, even though the file
    contains an ungrounded bullet. Flag 2 (ruled).
    """
    pack = "Some intro prose.\n\n- An ungrounded claim\n"
    ws, path = _audit_setup(tmp_path, pack_text=pack)
    assert audit_pack(ws, path) == 2
    expected = MSG_NO_H1.format(path=path)
    assert capsys.readouterr().out == expected + "\n"


# Trace: DD-0007 §3.3 (output discipline) + §3.2 (map edge rules).


def test_audit_one_line_per_claim_in_file_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two offending claims → two stdout lines, in line order, no summary.

    Why: flag 7 (ruled) + §3.3 — one message per offending claim, in
    claim-file order, no summary line. The two ungrounded claims are at
    lines 3 and 5; output must be exactly those two messages, ordered.
    """
    pack = "# Title\n\n- First ungrounded\n\n- Second ungrounded\n"
    ws, path = _audit_setup(tmp_path, pack_text=pack)
    assert audit_pack(ws, path) == 1
    line3 = MSG_UNGROUNDED.format(path=path, line=3)
    line5 = MSG_UNGROUNDED.format(path=path, line=5)
    assert capsys.readouterr().out == line3 + "\n" + line5 + "\n"


# Trace: UC-0005
def test_audit_missing_collateral_dir_is_refusals_not_a_crash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No collateral dir → ``([], [])`` → every citation nonexistent; refuse.

    Why: HLD-0002 §8.3's theme (absence of evidence is a finding, not a
    crash), same as the coverage check. ``load_collateral`` on a missing dir
    is ``([], [])``; the map is empty; COL-0001 is not found → message 5.
    """
    pack = (
        "# Title\n\n"
        "- A claim\n"
        "  <!-- Collateral: COL-0001; Evidence: docs/x.md -->\n"
    )
    ws, path = _audit_setup(tmp_path, pack_text=pack)  # no entries → no dir
    assert audit_pack(ws, path) == 1
    expected = MSG_NONEXISTENT.format(
        path=path, line=3, col="COL-0001", docs_dir=ws.docs_dir
    )
    assert capsys.readouterr().out == expected + "\n"


# Trace: UC-0005
def test_audit_duplicate_id_keeps_the_first_entry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two entries with the same id: the map keeps the FIRST, so resolved-
    first + stale-second still passes (exit 0).

    Why: §3.2 — "duplicates keep the FIRST occurrence" (uniqueness is
    ``load_collateral``'s collected error, not the audit's — §2.3, no double
    jeopardy). Entry 1 (resolved) precedes entry 2 (stale); first-wins means
    the audit uses entry 1 → pass. If the map kept the last, this refuses.
    """
    entries = (
        _entry_block("COL-0001", evidence="docs/real.md")
        + "\n"
        + _entry_block("COL-0001", evidence="docs/missing.md")
    )
    pack = (
        "# Title\n\n"
        "- A claim\n"
        "  <!-- Collateral: COL-0001; Evidence: docs/real.md -->\n"
    )
    ws, path = _audit_setup(
        tmp_path, pack_text=pack, entries=entries, evidence_files=("docs/real.md",)
    )
    assert audit_pack(ws, path) == 0
    assert capsys.readouterr().out == ""
