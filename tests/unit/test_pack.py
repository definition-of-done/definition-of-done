# Trace: UC-0005
"""Red tests for pack parsing — DD-0007 §2 (the parse half of the audit).

Why: these tests are the executable form of the approved DD-0007 §2 parse
contract (approved as written 2026-12-22, #30 — all 8 flags as proposed):
the H1 gate (flag 2), bullet claims, the receipt zone (flag 1), the four
receipt states and their precedence (flags 2/3), and the citation grammar
(§2.2). Written before the implementation (tests-first, AGENTS.md §5);
the stub bodies in ``src/dod/pack.py`` (slice b, ``ff6f30b``) make every
behavioural test red with ``NotImplementedError("DD-0007d: ...")`` —
never a collection error (DD-0002b lesson).

Declared exception: the citation-grammar tests pin the ``_CITATION_RE``
constant slice b landed verbatim from §2.2 — they are GREEN at commit by
design (the DD §1 surface row: "tests pin the grammar directly"). They
are grammar pins, not false reds.

Anchors: UC-0005 S3 (a broken evidence link downgrades, not disappears —
the marked/malformed states) and S4 (an unverified claim is caught — the
ungrounded refusal). Filesystem fixtures use ``tmp_path`` (STD-0001 §5/§7
— no ``conftest.py``).
"""

from __future__ import annotations

from pathlib import Path

from dod.pack import _CITATION_RE, parse_pack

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


def test_leading_text_is_unparseable(tmp_path: Path) -> None:
    """A file whose first non-empty line is prose is not a pack (→ None).

    Why: §2.1 rule 1 / flag 2 — a pack without a title is audited as
    unparseable (exit 2), never as noise with zero claims.
    """
    path = _pack(tmp_path, "Some intro prose.\n\n# Title\n")
    assert parse_pack(path) is None


def test_h2_first_is_unparseable(tmp_path: Path) -> None:
    """An H2 as the first line is not an H1 gate pass (→ None).

    Why: rule 1 pins "#" + space + non-empty title; "##" is a different
    heading level and the gate says so explicitly.
    """
    path = _pack(tmp_path, "## Section\n\n- a claim\n")
    assert parse_pack(path) is None


def test_h1_requires_space_after_hash(tmp_path: Path) -> None:
    """"#Title" (no space) is not an H1 (→ None).

    Why: rule 1's shape is "#" + SPACE + non-empty title — the CommonMark
    form; "#Title" is not a heading at all.
    """
    path = _pack(tmp_path, "#Title\n\n- a claim\n")
    assert parse_pack(path) is None


def test_h1_requires_nonempty_title(tmp_path: Path) -> None:
    """A bare "#" or "# " with an empty title is not an H1 (→ None).

    Why: rule 1 requires a non-empty title; a title-less heading gives the
    pack no identity, so the audit refuses it as unparseable.
    """
    assert parse_pack(_pack(tmp_path, "#\n\n- a claim\n")) is None
    assert parse_pack(_pack(tmp_path, "# \n\n- a claim\n")) is None


def test_empty_file_is_unparseable(tmp_path: Path) -> None:
    """A zero-byte file has no H1 → None (the file EXISTS; this is parse, not existence).

    Why: §3.1 puts "file does not exist" on the audit (exit 2 with its own
    message); parse's job is the H1 gate, and an empty file fails it.
    """
    assert parse_pack(_pack(tmp_path, "")) is None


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


def test_numbered_items_are_not_claims(tmp_path: Path) -> None:
    """Numbered list items (1. ...) do not open claims.

    Why: §2.1 rule 2 — "numbered list items are NOT claims"; the HLD's own
    example is a bullet, and pinning more shape than the HLD shows is
    invention (reviewer flag 2).
    """
    path = _pack(tmp_path, "# Title\n\n1. first item\n2. second item\n")
    assert parse_pack(path) == []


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


def test_marked_suffix_is_case_sensitive(tmp_path: Path) -> None:
    """"[UNVERIFIED]" does not mark — the literal is case-sensitive.

    Why: §2.1 rule 5 pins the literal "[unverified]" (case-sensitive); an
    uppercase variant is ordinary prose and stays ungrounded (refused).
    """
    path = _pack(tmp_path, "# Title\n\n- A claim [UNVERIFIED]\n")
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "ungrounded"


def test_marked_suffix_trailing_whitespace_stripped(tmp_path: Path) -> None:
    """Trailing whitespace after "[unverified]" does not defeat the mark.

    Why: §2.1 rule 5 — "the bullet line (trailing whitespace stripped)
    ends with the literal"; editors leave trailing spaces, authors should not.
    """
    path = _pack(tmp_path, "# Title\n\n- A claim [unverified]   \n")
    claims = parse_pack(path)
    assert claims is not None
    assert claims[0].state == "marked"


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


def test_grammar_rejects_short_id() -> None:
    """"COL-99" (two digits) does not match — the id needs exactly four digits.

    Why: §2.2 — "COL-99 ... [is a] malformed comment, not [a] citation".
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-99; Evidence: x -->") is None


def test_grammar_rejects_long_id() -> None:
    """"COL-00001" (five digits) does not match — the semicolon must follow four digits.

    Why: §2.2 — the id grammar is DD-0005 §3's exactly; a fifth digit makes
    the comment malformed rather than a near-miss citation.
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-00001; Evidence: x -->") is None


def test_grammar_rejects_trailing_char_id() -> None:
    """"COL-0001x" does not match — no stray character may follow the four digits.

    Why: §2.2 — "COL-0001x [is a] malformed comment, not [a] citation";
    the ";" must come right after the digits.
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-0001x; Evidence: x -->") is None


def test_grammar_requires_closing_comment() -> None:
    """Without the closing "-->" there is no citation — the grammar requires it.

    Why: §2.2 — "the closing --> is required"; an unterminated comment is
    authored noise, and the parse must not invent a receipt from it.
    """
    assert _CITATION_RE.search("<!-- Collateral: COL-0012; Evidence: x") is None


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
