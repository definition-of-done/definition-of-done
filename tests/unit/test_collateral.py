# Trace: UC-0004
"""Red tests for the collateral parser and loader — DD-0005 §2 (parser API),
§5 (loader), §6 (errors), §7 (strategy).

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
UC-0005/DD-0007 — DD-0005.plan). The parser section never touches the
filesystem (``parse_entries`` takes text); the loader section
(DD-0005g) builds its goldens inline via ``tmp_path`` (STD-0001 §5/§7 —
no ``conftest.py``, no ``examples/``; G10).
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from dod.collateral import CollateralError, Entry, load_collateral, parse_entries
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


# Trace: UC-0004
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
        "evidence: docs/ARCHITECTURE.md#5-gates",  # 14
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
        "evidence": "docs/ARCHITECTURE.md#5-gates",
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


# Trace: UC-0004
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


# Trace: UC-0004
def test_parse_entries_empty_and_prose_only_files_are_valid_zero_entry_files() -> None:
    # Why: DD-0005 §1/§6 — everything outside blocks is prose; a file with
    # zero blocks is valid (HLD-0002 §8.3 spirit) and yields ([], []).
    assert parse_entries("", PATH) == ([], [])
    assert parse_entries("# Hello\nworld\n", PATH) == ([], [])
    # Why: near-fence-only text contains no fences at all — still valid,
    # still no error.
    assert parse_entries("+++ widget\n++++\n---\n", PATH) == ([], [])


# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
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
        (["evidence: 'docs/ARCHITECTURE.md'"], {"evidence": "docs/ARCHITECTURE.md"}),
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
            ["evidence: docs/ARCHITECTURE.md#5-gates"],
            {"evidence": "docs/ARCHITECTURE.md#5-gates"},
        ),
        (["note: #leading"], {"note": "#leading"}),
        (["id: COL-0001", "", "# c", "kind: pro"], {"id": "COL-0001", "kind": "pro"}),
    ],
)
# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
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


# Trace: UC-0004
def test_entry_loc_renders_path_and_line() -> None:
    # Why: DD-0005 §2 — Entry is a real frozen dataclass (slice b) and
    # loc() is 'path:line', carried in every message (HLD-0002 §8).
    entry = Entry(fields={"id": "COL-0001"}, path=PATH, line=12)
    assert entry.loc() == f"{PATH}:12"


# Trace: UC-0004
def test_entry_is_frozen() -> None:
    # Why: DD-0005 §2 pins @dataclass(frozen=True) — entries are immutable
    # values once parsed.
    entry = Entry(fields={}, path=PATH, line=1)
    with pytest.raises(FrozenInstanceError):
        entry.line = 2


# Trace: UC-0004
def test_collateral_error_carries_message_and_loc() -> None:
    # Why: DD-0005 §2 — CollateralError is a ValueError whose str() is the
    # message alone (FrontMatterError precedent, DD-0001 §1); .loc carries
    # 'path:line' when known.
    error = CollateralError("boom", f"{PATH}:12")
    assert isinstance(error, ValueError)
    assert error.message == "boom"
    assert error.loc == f"{PATH}:12"
    assert str(error) == "boom"


# ---------------------------------------------------------------- loader (DD-0005g)
# Trace: UC-0004 (file-level anchor; restated on the golden-pack pin below).
#
# Why this section lives here: G9 — parser and loader share
# ``tests/unit/test_collateral.py``. The contract is DD-0005 §5 as amended:
# glob ``*.md`` sorted; missing directory → ``([], [])``, no error
# (HLD-0002 §8.3); per-file ``parse_entries``, THEN ``validate`` over the
# union (cross-file id uniqueness); errors collected in (file, index) order
# (HLD-0002 §8.5); never raises for content. Fixtures are tmp_path-only
# (G10; STD-0001 §5/§7 — no ``conftest.py``, no ``examples/``).
#
# Ordering verification (DD-0005g step 5): the plan claims parse-then-schema
# error order. §5's own pipeline sequences it that way — ``parse_entries``
# runs per file, THEN ``validate`` runs over the union — so schema errors
# can only be collected after the parse pass; "(file, index) order" is the
# §8.5 determinism property (sorted files, document order within file),
# which holds within each phase. No contradiction with §5 — the exact list
# is asserted in that order (see the golden-pack test).
#
# Red discipline: every test below is red via the ``load_collateral`` stub's
# ``NotImplementedError("DD-0005h: load_collateral (DD-0005 §5)")`` — never
# a collection error (DD-0002b lesson). The data shapes (``Entry``,
# ``CollateralError``) are already pinned green by the section above.


def _broken_pack(tmp_path: Path) -> Path:
    """Build the golden broken pack (DD-0005g step 5 / G10); return the dir.

    Why a helper: two tests share one exact tree — the exact-error-list pin
    and the byte-stability pin — so the geometry cannot drift between them.

    Geometry — file 1 ``trace-graph.md`` (sorts before ``ux-feedback.md``),
    blocks in document order:

    - entry 1 (fence line 3): schema violation — unknown key ``owner``.
    - entry 2 (fence line 11): schema violation — missing required 'claim'.
    - entry 3 (fence line 17): schema violation — ``verified: true`` with
      no ``evidence`` (the FR-2 honesty rule, §3).
    - entry 4 (fence line 25): parse violation — malformed subset grammar
      (duplicate ``id``; §6 row 2's pinned translation).
    - entry 5 (fence line 33): parse violation — unclosed block; it MUST be
      last because an unclosed block consumes EOF (§6 row 1), so no block
      can follow it.

    File 2 ``ux-feedback.md``: one entry duplicating file 1's COL-0001 —
    the cross-file uniqueness rule (HLD-0002 §2.2; DD-0005 §3 id row).
    Every schema-violating block is otherwise fully §3-valid, so each
    yields exactly one error and the expected list stays unambiguous.
    """
    collateral_dir = tmp_path / "docs" / "collateral"
    collateral_dir.mkdir(parents=True)
    (collateral_dir / "trace-graph.md").write_text(
        _doc(
            "# Trace Graph collateral",  # 1
            "",  # 2
            "+++",  # 3  <- entry 1: unknown key 'owner'
            "id: COL-0001",  # 4
            "kind: selling-point",  # 5
            "claim: Gate checks run fully offline.",  # 6
            "tags: [REQ-0001]",  # 7
            "owner: someone",  # 8  <- the unknown key (§3's rule)
            "+++",  # 9
            "",  # 10
            "+++",  # 11  <- entry 2: missing required key 'claim'
            "id: COL-0002",  # 12
            "kind: con",  # 13
            "tags: [REQ-0002]",  # 14
            "+++",  # 15
            "",  # 16
            "+++",  # 17  <- entry 3: verified: true without evidence
            "id: COL-0003",  # 18
            "kind: caveat",  # 19
            "claim: Packs are append-only.",  # 20
            "tags: [REQ-0002]",  # 21
            "verified: true",  # 22  <- no 'evidence' key (FR-2 honesty rule)
            "+++",  # 23
            "",  # 24
            "+++",  # 25  <- entry 4: duplicate key (malformed grammar)
            "id: COL-0004",  # 26  (block-internal line 2)
            "id: COL-0004",  # 27  <- duplicate, block-internal line 3:
            #                       25 + 3 - 1 = 27 (§2 wrapper mechanics)
            "kind: pro",  # 28
            "claim: Fine as is.",  # 29
            "tags: [REQ-0001]",  # 30
            "+++",  # 31
            "",  # 32
            "+++",  # 33  <- entry 5: unclosed block (opening fence line 33)
            "id: COL-0005",  # 34
            "kind: demo",  # 35
            "claim: Never closed.",  # 36
            "tags: [REQ-0001]",  # 37
            # EOF — no closing fence (§6 row 1: the error names the opening).
        ),
        encoding="utf-8",
    )
    (collateral_dir / "ux-feedback.md").write_text(
        _doc(
            "# UX Feedback collateral",  # 1
            "",  # 2
            "+++",  # 3
            "id: COL-0001",  # 4  <- duplicates file 1's COL-0001 (line 3)
            "kind: selling-point",  # 5
            "claim: Onboarding drop-offs halve with guided setup.",  # 6
            "tags: [REQ-0002]",  # 7
            "+++",  # 8
        ),
        encoding="utf-8",
    )
    return collateral_dir


# ------------------------------------------------------- 1. happy path (§5)


# Trace: UC-0004
def test_load_collateral_happy_path_returns_entries_in_file_index_order(
    tmp_path: Path,
) -> None:
    # Trace: DD-0005 §5 (file anchor UC-0004).
    # Why: DD-0005 §5 / HLD-0002 §8.5 — the happy path: two valid ``*.md``
    # files (2-3 entries each, distinct ids) under one collateral dir. All
    # entries come back in (file, index) order — sorted filename, document
    # order within file; zero errors; ``Entry.path`` is the globbed file's
    # path string and ``loc()`` is ``path:line`` (DD-0005 §2).
    collateral_dir = tmp_path / "docs" / "collateral"
    collateral_dir.mkdir(parents=True)
    gates = collateral_dir / "gates.md"
    packs = collateral_dir / "packs.md"
    gates.write_text(
        _doc(
            "# Gates collateral",  # 1
            "",  # 2
            "+++",  # 3  <- entry 1
            "id: COL-0001",  # 4
            "kind: selling-point",  # 5
            "claim: Gate checks run fully offline — no data leaves the machine.",  # 6
            "tags: [REQ-0001, UC-0003]",  # 7
            "evidence: docs/ARCHITECTURE.md#5-gates",  # 8
            "verified: true",  # 9
            "date: 2026-11-07",  # 10
            "+++",  # 11
            "",  # 12
            "Prose between blocks is ignored.",  # 13
            "",  # 14
            "+++",  # 15  <- entry 2
            "id: COL-0002",  # 16
            "kind: con",  # 17
            "claim: Coverage misses a REQ when tags drift.",  # 18
            "tags: [REQ-0002]",  # 19
            "verified: false",  # 20
            "+++",  # 21
        ),
        encoding="utf-8",
    )
    packs.write_text(
        _doc(
            "# Packs collateral",  # 1
            "",  # 2
            "+++",  # 3  <- entry 1
            "id: COL-0003",  # 4
            "kind: caveat",  # 5
            "claim: Packs are append-only; corrections supersede.",  # 6
            "tags: [REQ-0002, packs]",  # 7
            "date: 2026-12-01",  # 8
            "+++",  # 9
            "",  # 10
            "+++",  # 11  <- entry 2
            "id: COL-0004",  # 12
            "kind: demo",  # 13
            "claim: A demo pack renders from entries alone.",  # 14
            "tags: [REQ-0002]",  # 15
            "+++",  # 16
            "",  # 17
            "+++",  # 18  <- entry 3
            "id: COL-0005",  # 19
            "kind: pro",  # 20
            "claim: One command audits every claim.",  # 21
            "tags: [REQ-0002, ux]",  # 22
            "supersedes: COL-0001",  # 23  (§3: COL-NNNN or absent)
            "+++",  # 24
        ),
        encoding="utf-8",
    )
    entries, errors = load_collateral(collateral_dir)
    assert errors == []
    # Why this tuple list: (file, index) order — sorted filename first
    # ("gates.md" < "packs.md"), document order within file; ``path`` is the
    # globbed path string, ``line`` the 1-based opening fence (DD-0005 §2).
    assert [(e.path, e.line, e.fields["id"]) for e in entries] == [
        (str(gates), 3, "COL-0001"),
        (str(gates), 15, "COL-0002"),
        (str(packs), 3, "COL-0003"),
        (str(packs), 11, "COL-0004"),
        (str(packs), 18, "COL-0005"),
    ]
    assert [e.loc() for e in entries] == [
        f"{gates}:3",
        f"{gates}:15",
        f"{packs}:3",
        f"{packs}:11",
        f"{packs}:18",
    ]


# --------------------------------------------- 2. missing dir (HLD-0002 §8.3)


# Trace: UC-0004
def test_load_collateral_missing_directory_returns_no_entries_and_no_errors(
    tmp_path: Path,
) -> None:
    # Why: HLD-0002 §8.3 / DD-0005 §5 — a missing collateral directory is
    # not an error: ``([], [])``, no exception, no error object. Absence of
    # evidence is a finding for DD-0006's coverage check, not a crash here.
    collateral_dir = tmp_path / "docs" / "collateral"  # never created
    entries, errors = load_collateral(collateral_dir)
    assert entries == []
    assert errors == []


# ------------------------------------------ 3. zero-block files (DD-0005 §6)


# Trace: UC-0004
def test_load_collateral_zero_block_files_contribute_nothing_and_stay_silent(
    tmp_path: Path,
) -> None:
    # Why: DD-0005 §6's last row ("File with no blocks — valid") composed
    # through the loader: a prose-only file and an empty file contribute
    # zero entries and zero errors. The loader stays SILENT on empty files —
    # the zero-entry WARN is DD-0006's ``dod.collateral.empty`` check
    # (HLD-0002 §8.2), never this slice's contract.
    collateral_dir = tmp_path / "docs" / "collateral"
    collateral_dir.mkdir(parents=True)
    (collateral_dir / "prose-only.md").write_text(
        _doc("# Notes", "", "No collateral blocks in this file.", ""),
        encoding="utf-8",
    )
    (collateral_dir / "empty.md").write_text("", encoding="utf-8")
    entries, errors = load_collateral(collateral_dir)
    assert entries == []
    assert errors == []


# -------------------------------------------- 4. glob semantics (DD-0005 §5)


# Trace: UC-0004
def test_load_collateral_reads_only_md_files_in_sorted_order(tmp_path: Path) -> None:
    # Why: DD-0005 §5 — the loader globs ``*.md`` only: ``notes.txt`` and
    # ``notes.markdown`` in the same dir are ignored. The decoys hold
    # content that WOULD error if parsed (a closed block carrying a
    # duplicate ``id``), so ``errors == []`` proves the ignoring — a loader
    # reading any non-``.md`` file would collect an error here. Files
    # created OUT of alphabetical order still come back sorted
    # (HLD-0002 §8.5 determinism): ``zeta.md`` is written first,
    # ``alpha.md`` second; the return order is alpha-first.
    collateral_dir = tmp_path / "docs" / "collateral"
    collateral_dir.mkdir(parents=True)
    (collateral_dir / "zeta.md").write_text(
        _doc(
            "# Zeta",  # 1
            "",  # 2
            "+++",  # 3  <- the only entry, from zeta.md
            "id: COL-0009",  # 4
            "kind: pro",  # 5
            "claim: Zeta entries load too.",  # 6
            "tags: [REQ-0009]",  # 7
            "+++",  # 8
        ),
        encoding="utf-8",
    )
    (collateral_dir / "alpha.md").write_text(
        _doc(
            "# Alpha",  # 1
            "",  # 2
            "+++",  # 3  <- the only entry, from alpha.md
            "id: COL-0001",  # 4
            "kind: selling-point",  # 5
            "claim: Alpha sorts first.",  # 6
            "tags: [REQ-0001]",  # 7
            "+++",  # 8
        ),
        encoding="utf-8",
    )
    # Why this decoy: a well-formed closed block whose ONLY defect is the
    # duplicate 'id' — if parsed, §6 row 2's error appears and this test
    # fails; if ignored (the contract), nothing surfaces.
    decoy = _doc("+++", "id: COL-0006", "id: COL-0006", "+++")
    (collateral_dir / "notes.txt").write_text(decoy, encoding="utf-8")
    (collateral_dir / "notes.markdown").write_text(decoy, encoding="utf-8")
    entries, errors = load_collateral(collateral_dir)
    assert errors == []  # the decoys were never parsed
    assert [(e.path, e.line, e.fields["id"]) for e in entries] == [
        (str(collateral_dir / "alpha.md"), 3, "COL-0001"),
        (str(collateral_dir / "zeta.md"), 3, "COL-0009"),
    ]


# --------------------------------- 5. golden broken pack (G10, the centerpiece)


# Trace: UC-0004
def test_load_collateral_broken_pack_collects_the_exact_error_list(
    tmp_path: Path,
) -> None:
    # Trace: UC-0004 (file-level anchor; restated on this new pin).
    # Why: DD-0005g step 5 / G10 — the centerpiece: one tree, the EXACT
    # error list. File 1 (``trace-graph.md``) holds five violations — an
    # unclosed block, a malformed subset-grammar line (duplicate key), an
    # unknown key, a missing required key ('claim'), and ``verified: true``
    # without ``evidence``; file 2 (``ux-feedback.md``) holds one entry
    # duplicating file 1's COL-0001 (HLD-0002 §2.2 — ids unique across all
    # collateral files; §8.1 — one bad entry never hides the rest).
    #
    # Ordering (plan step 5, verified against amended §5 — see the section
    # banner): parse errors in file/document order FIRST (§5 runs
    # ``parse_entries`` per file before ``validate``), THEN schema errors in
    # union-entry order (the union is (file, index) order: sorted files,
    # document order within file; schema-error entry numbers are union
    # positions — the slice-e cross-file pin). Every ``.loc`` is the
    # ``path:line`` of the offending block/entry.
    #
    # Message discipline (slice-c/e precedent): all six categories are
    # §6-pinned, so every message asserts VERBATIM — the §6 template at
    # this fixture's geometry (f-strings vary only loc/entry-number/values,
    # the slice-e pattern for non-pinned geometry). This pack deliberately
    # contains NO unpinned category, so no structural-only assertion is
    # needed and no implementation wording is pinned beyond the doc's.
    collateral_dir = _broken_pack(tmp_path)
    p1 = str(collateral_dir / "trace-graph.md")
    p2 = str(collateral_dir / "ux-feedback.md")
    entries, errors = load_collateral(collateral_dir)
    # Why these entries: the three schema-violating blocks of file 1 parse
    # structurally clean (schema violations are validate's, not the parser's)
    # plus file 2's duplicate-id entry; the duplicate-key and unclosed
    # blocks yield NO entries (HLD-0002 §8.1: the bad entries never hide
    # the rest).
    assert [(e.path, e.line, e.fields["id"]) for e in entries] == [
        (p1, 3, "COL-0001"),
        (p1, 11, "COL-0002"),
        (p1, 17, "COL-0003"),
        (p2, 3, "COL-0001"),
    ]
    # Why this exact list: count (6) + order + verbatim texts. Parse errors
    # first (file 1, document order: entry 4 duplicate key at line 27,
    # entry 5 unclosed at line 33 — the unclosed block is last because it
    # consumes EOF), then schema errors in union-entry order (file 1's
    # entries 1-3, then entry 4 = file 2's duplicate id at the SECOND
    # occurrence — its loc is that entry's OPENING FENCE (line 3), not the
    # id line — naming the first file:line).
    assert [(error.message, error.loc) for error in errors] == [
        (
            f"{p1}:27: entry 4 is malformed (duplicate key 'id') "
            "— remove the second 'id' line",
            f"{p1}:27",
        ),
        (
            f"{p1}:33: entry 5 is malformed (block opened here is never "
            "closed) — add the closing '+++' line or delete the block",
            f"{p1}:33",
        ),
        (
            f"{p1}:3: entry 1 is malformed (unknown key 'owner' "
            "(allowed: id, kind, claim, tags, evidence, verified, date, "
            "supersedes)) — remove the key or fix its spelling",
            f"{p1}:3",
        ),
        (
            f"{p1}:11: entry 2 is malformed (missing required key 'claim') "
            "— add 'claim: <one sentence>'",
            f"{p1}:11",
        ),
        (
            f"{p1}:17: entry 3 is malformed (verified: true requires "
            "evidence) — add an evidence path or set verified: false",
            f"{p1}:17",
        ),
        (
            f"{p2}:3: entry 4 is malformed (id 'COL-0001' already defined "
            f"at {p1}:3) — give the second entry an unused COL-NNNN id",
            f"{p2}:3",
        ),
    ]


# ------------------------------------------- 6. byte-stable output (§8.5)


# Trace: UC-0004
def test_load_collateral_same_tree_twice_yields_identical_output(
    tmp_path: Path,
) -> None:
    # Why: HLD-0002 §8.5 determinism — two consecutive ``load_collateral``
    # calls over the same tree return equal lists: same entries, same
    # errors, same order. No timestamps, no iteration-order leakage (set
    # iteration, filesystem order, wall clock) can survive the comparison.
    # The broken pack gives the comparison both lists: entries AND the
    # collected errors.
    collateral_dir = _broken_pack(tmp_path)
    first_entries, first_errors = load_collateral(collateral_dir)
    second_entries, second_errors = load_collateral(collateral_dir)
    assert first_entries == second_entries
    assert [(error.message, error.loc) for error in first_errors] == [
        (error.message, error.loc) for error in second_errors
    ]
