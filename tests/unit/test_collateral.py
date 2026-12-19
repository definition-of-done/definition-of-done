# Trace: UC-0004
"""Red tests for the collateral parser — DD-0005 §2 (API), §6 (errors), §7 (strategy).

Why: these tests are the executable form of the amended DD-0005 contract:
bare-``+++`` fence scanning reusing DD-0001's frozen ``parse_block`` (one
algorithm, two framings — G7), the collecting tuple shape (G6), exact
absolute line numbers, and the 3-bit messages rendered verbatim from the
§6 table. Written before the implementation (tests-first, AGENTS.md §5);
the stub bodies in ``src/dod/collateral.py`` make every behavioural test
red with ``NotImplementedError`` — never a collection error (DD-0002b
lesson). Data-shape tests on the real ``Entry``/``CollateralError``
classes are green by design (DD-0002 precedent: data pinned as real,
behaviour stubbed).

Anchor: UC-0004 (the entry format serves capture; compilation is
UC-0005/DD-0007 — DD-0005.plan). The filesystem is never touched:
``parse_entries`` takes text, so no ``tmp_path`` is needed here
(STD-0001 §7; the loader's ``tmp_path`` goldens land with DD-0005g).
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from dod.collateral import CollateralError, Entry, parse_entries
from dod.front_matter import parse_block

# Why this path: every DD-0005 §6 message example is rendered against
# ``docs/collateral/trace-graph.md``, so the fixtures below are laid out to
# reproduce the pinned texts at their exact geometry (HLD-0001 §9.3: the
# pinned texts render verbatim).
PATH = "docs/collateral/trace-graph.md"

# Why verbatim: copied character-for-character from the DD-0005 §6 table
# (the contract), against the fixture geometry that reproduces their line
# numbers. The parser must render these exactly — no paraphrase (HLD-0001
# §9.3; DD-0005 §7 "pinned texts render verbatim").
UNCLOSED_12 = "docs/collateral/trace-graph.md:12: entry 1 is malformed (block opened here is never closed) — add the closing '+++' line or delete the block"
DUPLICATE_14 = "docs/collateral/trace-graph.md:14: entry 1 is malformed (duplicate key 'id') — remove the second 'id' line"


def _doc(*lines: str) -> str:
    """Join the given lines into file text (one ``\\n`` per line, trailing).

    Why: fixtures are written as literal line lists so every expected 1-based
    line number can be read straight off the fixture — DD-0005 §2 carries
    line numbers so every message points at them (HLD-0002 §8).
    """
    return "".join(f"{line}\n" for line in lines)


# ---------------------------------------------------------------- happy path


def test_parse_entries_happy_path_returns_entries_in_document_order() -> None:
    # Why: DD-0005 §2/§7 — prose, a ``---`` front-matter block, and three
    # valid ``+++`` blocks coexist in one file. The front matter is ignored
    # (§1 prose rule: everything outside blocks is prose), and every block
    # becomes one Entry in document order.
    doc = _doc(
        "---",  # 1
        "feature: trace-graph",  # 2
        "uc: UC-0004",  # 3
        "---",  # 4
        "# Trace Graph collateral",  # 5
        "",  # 6
        "Collateral for the trace-graph feature.",  # 7
        "",  # 8
        "+++",  # 9  <- opening fence, entry 1
        "id: COL-0001",  # 10
        "kind: selling-point",  # 11
        "claim: Gate checks run fully offline — no data leaves the machine.",  # 12
        "tags: [REQ-0001, UC-0003]",  # 13
        "evidence: docs/ARCH-0001.md#5-gates",  # 14
        "verified: true",  # 15
        "date: 2026-11-07",  # 16
        "+++",  # 17
        "",  # 18
        "Prose between blocks is ignored.",  # 19
        "",  # 20
        "+++",  # 21  <- opening fence, entry 2
        "id: COL-0002",  # 22
        "kind: con",  # 23
        "claim: Coverage misses a REQ when tags drift.",  # 24
        "tags: [REQ-0002]",  # 25
        "verified: false",  # 26
        "+++",  # 27
        "",  # 28
        "More prose.",  # 29
        "",  # 30
        "+++",  # 31  <- opening fence, entry 3
        "id: COL-0003",  # 32
        "kind: caveat",  # 33
        "claim: Packs are append-only; corrections supersede.",  # 34
        "tags: [REQ-0002, trace-graph]",  # 35
        "date: 2026-12-01",  # 36
        "+++",  # 37
    )
    entries, errors = parse_entries(doc, PATH)
    assert errors == []
    # Why: document order, and Entry.line is the 1-based opening-fence line
    # (DD-0005 §2) — 9, 21, 31 exactly as laid out above.
    assert [entry.line for entry in entries] == [9, 21, 31]
    assert [entry.path for entry in entries] == [PATH, PATH, PATH]
    assert [entry.loc() for entry in entries] == [
        f"{PATH}:9",
        f"{PATH}:21",
        f"{PATH}:31",
    ]
    # Why: the DD-0001 §1 subset (reused verbatim under fence="+++") parses
    # scalars as str with no coercion — "true"/"false" stay strings; the
    # schema layer interprets them (DD-0005 §3) — and flow lists as
    # list[str]. Exact-dict equality also proves the ignored ``---`` front
    # matter's keys ("feature", "uc") never leak into an entry.
    assert entries[0].fields == {
        "id": "COL-0001",
        "kind": "selling-point",
        "claim": "Gate checks run fully offline — no data leaves the machine.",
        "tags": ["REQ-0001", "UC-0003"],
        "evidence": "docs/ARCH-0001.md#5-gates",
        "verified": "true",
        "date": "2026-11-07",
    }
    assert entries[1].fields == {
        "id": "COL-0002",
        "kind": "con",
        "claim": "Coverage misses a REQ when tags drift.",
        "tags": ["REQ-0002"],
        "verified": "false",
    }
    assert entries[2].fields == {
        "id": "COL-0003",
        "kind": "caveat",
        "claim": "Packs are append-only; corrections supersede.",
        "tags": ["REQ-0002", "trace-graph"],
        "date": "2026-12-01",
    }


# ------------------------------------------------------------ fence scanning


def test_parse_entries_only_bare_plus_plus_lines_are_fences() -> None:
    # Why: DD-0005 §1 — a block begins at a line whose content is exactly
    # ``+++`` (bare fence, no type word). Near-fence lines (``+++ widget``,
    # ``++++``) and ``---`` lines (front matter, heading underlines) are
    # prose, not fences.
    doc = _doc(
        "---",  # 1
        "id: UC-0004",  # 2
        "---",  # 3
        "# Collateral",  # 4
        "",  # 5
        "+++ widget",  # 6  not a fence — content is not exactly "+++"
        "++++",  # 7  not a fence
        "---",  # 8  not a fence
        "",  # 9
        "+++",  # 10 <- the only real opening fence
        "id: COL-0001",  # 11
        "kind: selling-point",  # 12
        "claim: Offline gates.",  # 13
        "tags: [REQ-0001]",  # 14
        "+++",  # 15
    )
    entries, errors = parse_entries(doc, PATH)
    assert errors == []
    assert len(entries) == 1
    assert entries[0].line == 10
    assert entries[0].fields == {
        "id": "COL-0001",
        "kind": "selling-point",
        "claim": "Offline gates.",
        "tags": ["REQ-0001"],
    }


def test_parse_entries_empty_and_prose_only_files_are_valid_zero_entry_files() -> None:
    # Why: DD-0005 §1/§6 — everything outside blocks is prose; a file with
    # zero blocks is valid (HLD-0002 §8.3 spirit) and yields ([], []).
    assert parse_entries("", PATH) == ([], [])
    assert parse_entries("# Hello\nworld\n", PATH) == ([], [])
    # Why: near-fence-only text contains no fences at all — still valid,
    # still no error.
    assert parse_entries("+++ widget\n++++\n---\n", PATH) == ([], [])


def test_parse_entries_fence_lines_tolerate_surrounding_whitespace() -> None:
    # Why: G7 — fence recognition reuses parse_block's strip semantics
    # (DD-0001 §1 steps 1-2 tolerate trailing whitespace; the frozen parser
    # strips both ends), identical under both framings.
    doc = _doc(
        "  +++",  # 1  leading whitespace — still a fence after strip
        "id: COL-0001",  # 2
        "kind: selling-point",  # 3
        "claim: Offline gates.",  # 4
        "tags: [REQ-0001]",  # 5
        "+++   ",  # 6  trailing whitespace — still a fence after strip
    )
    entries, errors = parse_entries(doc, PATH)
    assert errors == []
    assert len(entries) == 1
    assert entries[0].line == 1


# --------------------------------------------------------- unclosed blocks


def test_parse_entries_unclosed_block_collects_one_error_at_the_opening_fence() -> None:
    # Why: DD-0005 §6 row 1 — a block opened and never closed yields one
    # collected error at EOF naming the opening fence, message verbatim.
    # The fixture reproduces the pinned geometry exactly: the opening fence
    # on line 12, and this is the file's first (and only) block = entry 1.
    doc = _doc(
        "---",  # 1
        "feature: trace-graph",  # 2
        "uc: UC-0004",  # 3
        "---",  # 4
        "# Trace Graph collateral",  # 5
        "",  # 6
        "Some prose.",  # 7
        "",  # 8
        "More prose.",  # 9
        "",  # 10
        "Still more prose.",  # 11
        "+++",  # 12 <- the opening fence the error names
        "id: COL-0001",  # 13
        "kind: selling-point",  # 14
        # EOF — no closing fence.
    )
    entries, errors = parse_entries(doc, PATH)
    assert entries == []  # the unclosed block never produced an entry
    assert len(errors) == 1
    # Why verbatim: the §6-pinned 3-bit text, rendered exactly (HLD-0001
    # §9.3; DD-0005 §7).
    assert errors[0].message == UNCLOSED_12
    assert errors[0].loc == "docs/collateral/trace-graph.md:12"


def test_parse_entries_entries_before_an_unclosed_block_are_still_returned() -> None:
    # Why: HLD-0002 §8.1 / DD-0005 §2 — one bad entry never hides the rest
    # of the file: the valid block before the unclosed one is still returned.
    doc = _doc(
        "---",  # 1
        "feature: trace-graph",  # 2
        "---",  # 3
        "Intro.",  # 4
        "",  # 5
        "+++",  # 6  <- entry 1 (valid)
        "id: COL-0001",  # 7
        "kind: selling-point",  # 8
        "claim: Offline gates.",  # 9
        "tags: [REQ-0001]",  # 10
        "+++",  # 11
        "",  # 12
        "+++",  # 13 <- entry 2, opened and never closed
        "id: COL-0002",  # 14
        "kind: con",  # 15
        # EOF — no closing fence.
    )
    entries, errors = parse_entries(doc, PATH)
    assert len(entries) == 1
    assert entries[0].fields["id"] == "COL-0001"
    assert entries[0].line == 6
    assert len(errors) == 1
    # Why "entry 2": §6 — entries are numbered in document order, and the
    # unclosed block is the file's second block. The parenthesised reason and
    # the next step are the §6-pinned text; the error names the opening
    # fence's line (13), per the §6 row.
    assert errors[0].message == (
        "docs/collateral/trace-graph.md:13: entry 2 is malformed "
        "(block opened here is never closed) — add the closing '+++' line "
        "or delete the block"
    )
    assert errors[0].loc == "docs/collateral/trace-graph.md:13"


# ------------------------------------------------- comments and blank lines


def test_parse_entries_ignores_comments_and_blank_lines_in_blocks() -> None:
    # Why: DD-0001 §1 step 2 (reused under fence="+++"): comments and blank
    # lines are ignored everywhere — including inside a block list, where
    # they never reset the key the list attaches to (recovery rule).
    doc = _doc(
        "Prose.",  # 1
        "",  # 2
        "+++",  # 3  <- opening fence
        "# comment before any key",  # 4
        "",  # 5
        "id: COL-0001",  # 6
        "kind: selling-point",  # 7
        "claim: Offline gates.",  # 8
        "tags:",  # 9  block list starts here
        "- REQ-0001",  # 10
        "# comment inside the block list",  # 11  skipped; list keeps its key
        "- UC-0003",  # 12
        "",  # 13
        "verified: true",  # 14  the block list ended at this key line
        "date: 2026-11-07",  # 15
        "+++",  # 16
    )
    entries, errors = parse_entries(doc, PATH)
    assert errors == []
    assert len(entries) == 1
    assert entries[0].line == 3
    assert entries[0].fields == {
        "id": "COL-0001",
        "kind": "selling-point",
        "claim": "Offline gates.",
        "tags": ["REQ-0001", "UC-0003"],
        "verified": "true",
        "date": "2026-11-07",
    }


# --------------------------------------------- differential grammar table (G7)


@pytest.mark.parametrize(
    ("interior", "expected"),
    [
        # Why: each case is a DD-0001 §1 subset behaviour; the table pins
        # that parse_entries renders it identically under fence="+++" to the
        # frozen --- framing (G7: one algorithm, two framings).
        (["id: COL-0001"], {"id": "COL-0001"}),
        (["claim: Gates  run  offline"], {"claim": "Gates  run  offline"}),
        (["note:"], {"note": ""}),
        (
            ["tags: [REQ-0001, UC-0003, trace-graph]"],
            {"tags": ["REQ-0001", "UC-0003", "trace-graph"]},
        ),
        (["tags: [REQ-0001, , UC-0003]"], {"tags": ["REQ-0001", "UC-0003"]}),
        (["tags: []"], {"tags": []}),
        (['claim: "fully offline"'], {"claim": "fully offline"}),
        (["evidence: 'docs/ARCH-0001.md'"], {"evidence": "docs/ARCH-0001.md"}),
        (['note: "line\\nbreak"'], {"note": "line\nbreak"}),
        (["tags:", "- REQ-0001", "- UC-0003"], {"tags": ["REQ-0001", "UC-0003"]}),
        (
            ["id: COL-0001", "tags: x", "- REQ-0001", "- UC-0003"],
            {"id": "COL-0001", "tags": ["REQ-0001", "UC-0003"]},
        ),
        (
            ["tags:", "- REQ-0001", "# interior comment", "- UC-0003"],
            {"tags": ["REQ-0001", "UC-0003"]},
        ),
        (["id: COL-0001 # trailing note"], {"id": "COL-0001"}),
        (
            ["evidence: docs/ARCH-0001.md#5-gates"],
            {"evidence": "docs/ARCH-0001.md#5-gates"},
        ),
        (["note: #leading"], {"note": "#leading"}),
        (["id: COL-0001", "", "# c", "kind: pro"], {"id": "COL-0001", "kind": "pro"}),
    ],
)
def test_parse_entries_grammar_matches_the_front_matter_framing(
    interior: list[str], expected: dict[str, str | list[str]]
) -> None:
    plus_doc = "+++\n" + "".join(f"{line}\n" for line in interior) + "+++\n"
    dash_doc = "---\n" + "".join(f"{line}\n" for line in interior) + "---\n"
    entries, errors = parse_entries(plus_doc, PATH)
    assert errors == []
    assert len(entries) == 1
    # Why both comparisons: the +++ framing must produce exactly the fields
    # DD-0001 §1 defines, and exactly what the frozen --- framing produces
    # from the same interior — one algorithm, two framings (G7). DD-0001's
    # own suite is frozen and untouched; this table is its differential
    # successor for the collateral framing.
    assert entries[0].fields == expected
    dash_data, _ = parse_block(dash_doc)
    assert entries[0].fields == dash_data


# ---------------------------------------------------- collecting shape (G6)


def test_parse_entries_duplicate_key_message_renders_the_pinned_text() -> None:
    # Why: DD-0005 §6 row 2 verbatim — the fixture reproduces the pinned
    # geometry exactly: opening fence on line 12, duplicate 'id' on line 14
    # (opening-fence line 12 + block-internal line 3 - 1), entry 1.
    doc = _doc(
        "---",  # 1
        "feature: trace-graph",  # 2
        "---",  # 3
        "# Trace Graph collateral",  # 4
        "",  # 5
        "Some prose.",  # 6
        "",  # 7
        "More prose.",  # 8
        "",  # 9
        "Still prose.",  # 10
        "",  # 11
        "+++",  # 12 <- opening fence
        "id: COL-0001",  # 13 (block-internal line 2)
        "id: COL-0002",  # 14 <- duplicate, block-internal line 3
        "kind: selling-point",  # 15
        "claim: Offline gates.",  # 16
        "tags: [REQ-0001]",  # 17
        "+++",  # 18
    )
    entries, errors = parse_entries(doc, PATH)
    assert entries == []  # the malformed block never produced an entry
    assert len(errors) == 1
    assert errors[0].message == DUPLICATE_14  # §6 row 2, verbatim
    assert errors[0].loc == "docs/collateral/trace-graph.md:14"


def test_parse_entries_bad_block_between_good_blocks_collects_one_error() -> None:
    # Why: G6 / HLD-0002 §8.1 — the bad block never hides the rest: blocks 1
    # and 3 are returned, exactly one error is collected for block 2, and
    # parsing continued past it. The message applies the §6 template at this
    # fixture's geometry: the bad block is document-order entry 2 (§6:
    # "Entries are numbered in document order"), and the duplicate sits on
    # line 19 (opening fence 17 + block-internal line 3 - 1).
    doc = _doc(
        "---",  # 1
        "feature: trace-graph",  # 2
        "---",  # 3
        "# Collateral",  # 4
        "",  # 5
        "First block.",  # 6
        "",  # 7
        "+++",  # 8  <- block 1 (valid)
        "id: COL-0001",  # 9
        "kind: selling-point",  # 10
        "claim: Offline gates.",  # 11
        "tags: [REQ-0001]",  # 12
        "+++",  # 13
        "",  # 14
        "Second block (malformed).",  # 15
        "",  # 16
        "+++",  # 17 <- block 2 (duplicate key)
        "id: COL-0002",  # 18 (block-internal line 2)
        "id: COL-0002",  # 19 <- duplicate, block-internal line 3
        "+++",  # 20
        "",  # 21
        "Third block.",  # 22
        "",  # 23
        "+++",  # 24 <- block 3 (valid)
        "id: COL-0003",  # 25
        "kind: caveat",  # 26
        "claim: Append-only packs.",  # 27
        "tags: [REQ-0002]",  # 28
        "+++",  # 29
    )
    entries, errors = parse_entries(doc, PATH)
    assert [(entry.fields["id"], entry.line) for entry in entries] == [
        ("COL-0001", 8),
        ("COL-0003", 24),
    ]
    assert len(errors) == 1
    assert errors[0].message == (
        "docs/collateral/trace-graph.md:19: entry 2 is malformed "
        "(duplicate key 'id') — remove the second 'id' line"
    )
    assert errors[0].loc == "docs/collateral/trace-graph.md:19"


def test_parse_entries_two_bad_blocks_collect_two_errors_in_document_order() -> None:
    # Why: G6 — errors accumulate in document order (§6: entries numbered in
    # document order; HLD-0002 §8.5 ordering). The bad blocks are entries 1
    # and 3; the good block between them (entry 2) is still returned.
    doc = _doc(
        "Prose header.",  # 1
        "",  # 2
        "+++",  # 3  <- block 1 (bad: duplicate key)
        "id: COL-0001",  # 4
        "id: COL-0001",  # 5  <- duplicate, block-internal line 3 (3 + 3 - 1 = 5)
        "+++",  # 6
        "",  # 7
        "+++",  # 8  <- block 2 (valid)
        "id: COL-0002",  # 9
        "kind: pro",  # 10
        "claim: Fine as is.",  # 11
        "tags: [REQ-0001]",  # 12
        "+++",  # 13
        "",  # 14
        "+++",  # 15 <- block 3 (bad: duplicate key)
        "id: COL-0003",  # 16
        "id: COL-0003",  # 17 <- duplicate, block-internal line 3 (15 + 3 - 1 = 17)
        "+++",  # 18
    )
    entries, errors = parse_entries(doc, PATH)
    assert [(entry.fields["id"], entry.line) for entry in entries] == [("COL-0002", 8)]
    assert [(error.message, error.loc) for error in errors] == [
        (
            "docs/collateral/trace-graph.md:5: entry 1 is malformed "
            "(duplicate key 'id') — remove the second 'id' line",
            "docs/collateral/trace-graph.md:5",
        ),
        (
            "docs/collateral/trace-graph.md:17: entry 3 is malformed "
            "(duplicate key 'id') — remove the second 'id' line",
            "docs/collateral/trace-graph.md:17",
        ),
    ]


# ------------------------------------------------- error translation (G7)


def test_parse_entries_translated_error_carries_absolute_line_and_block_framing() -> None:
    # Why: DD-0005 §2 wrapper mechanics — a FrontMatterError from parse_block
    # surfaces as a CollateralError whose .loc is the absolute line
    # (opening-fence line + block-internal line - 1), and the message is
    # block-framed: never the file-framed "file must start with..." text
    # parse_block would raise if handed the whole file instead of the sliced
    # block (the file's first line here is prose).
    doc = _doc(
        "# Collateral",  # 1
        "",  # 2
        "Intro prose.",  # 3
        "",  # 4
        "+++",  # 5  <- opening fence (block-internal line 1)
        "# comment",  # 6  (block-internal line 2)
        "",  # 7  (block-internal line 3)
        "id: COL-0001",  # 8  (block-internal line 4)
        "id: COL-0002",  # 9  <- duplicate, block-internal line 5: 5 + 5 - 1 = 9
        "+++",  # 10
    )
    entries, errors = parse_entries(doc, PATH)
    assert entries == []
    assert len(errors) == 1
    assert errors[0].loc == "docs/collateral/trace-graph.md:9"
    assert errors[0].message == (
        "docs/collateral/trace-graph.md:9: entry 1 is malformed "
        "(duplicate key 'id') — remove the second 'id' line"
    )
    # Why this assertion: the file-framed message would mean the wrapper
    # passed whole-file text to parse_block instead of the sliced block.
    assert "file must start with" not in errors[0].message


# ------------------------------------------- defaults and determinism


def test_parse_entries_default_path_is_text() -> None:
    # Why: DD-0005 §2 — the path parameter defaults to "<text>"; entries and
    # collected errors carry it in loc()/messages like any other path.
    doc = _doc(
        "Prose.",  # 1
        "",  # 2
        "+++",  # 3  <- entry 1 (valid)
        "id: COL-0001",  # 4
        "kind: selling-point",  # 5
        "claim: Offline gates.",  # 6
        "tags: [REQ-0001]",  # 7
        "+++",  # 8
        "",  # 9
        "+++",  # 10 <- entry 2, never closed
        "id: COL-0002",  # 11
    )
    entries, errors = parse_entries(doc)  # no path argument
    assert len(entries) == 1
    assert entries[0].path == "<text>"
    assert entries[0].loc() == "<text>:3"
    assert len(errors) == 1
    # Why: the same §6 template rendered with the default path; the unclosed
    # block is document-order entry 2.
    assert errors[0].loc == "<text>:10"
    assert errors[0].message == (
        "<text>:10: entry 2 is malformed "
        "(block opened here is never closed) — add the closing '+++' line "
        "or delete the block"
    )


def test_parse_entries_same_input_twice_yields_identical_output() -> None:
    # Why: HLD-0002 §8.5 determinism — no wall-clock, no run state, no
    # ordering dependence: the same input renders the same entries and the
    # same (message, loc) pairs, every time.
    doc = _doc(
        "Prose.",  # 1
        "",  # 2
        "+++",  # 3
        "id: COL-0001",  # 4
        "id: COL-0001",  # 5  bad block (duplicate key)
        "+++",  # 6
        "",  # 7
        "+++",  # 8
        "id: COL-0002",  # 9
        "kind: pro",  # 10
        "claim: Fine as is.",  # 11
        "tags: [REQ-0001]",  # 12
        "+++",  # 13
    )
    first_entries, first_errors = parse_entries(doc, PATH)
    second_entries, second_errors = parse_entries(doc, PATH)
    assert first_entries == second_entries
    assert [(error.message, error.loc) for error in first_errors] == [
        (error.message, error.loc) for error in second_errors
    ]


# ------------------------------------------- data shapes (green by design)


def test_entry_loc_renders_path_and_line() -> None:
    # Why: DD-0005 §2 — Entry is a real frozen dataclass (slice b) and
    # loc() is 'path:line', carried in every message (HLD-0002 §8).
    entry = Entry(fields={"id": "COL-0001"}, path=PATH, line=12)
    assert entry.loc() == f"{PATH}:12"


def test_entry_is_frozen() -> None:
    # Why: DD-0005 §2 pins @dataclass(frozen=True) — entries are immutable
    # values once parsed.
    entry = Entry(fields={}, path=PATH, line=1)
    with pytest.raises(FrozenInstanceError):
        entry.line = 2


def test_collateral_error_carries_message_and_loc() -> None:
    # Why: DD-0005 §2 — CollateralError is a ValueError whose str() is the
    # message alone (FrontMatterError precedent, DD-0001 §1); .loc carries
    # 'path:line' when known.
    error = CollateralError("boom", f"{PATH}:12")
    assert isinstance(error, ValueError)
    assert error.message == "boom"
    assert error.loc == f"{PATH}:12"
    assert str(error) == "boom"
