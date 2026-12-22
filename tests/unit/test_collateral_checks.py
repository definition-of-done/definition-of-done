# Trace: UC-0004
"""Red tests for the collateral edge extraction - DD-0006 §2 (``entry_edges``).

Why: these tests are the executable form of the approved DD-0006 §2
contract: the two entry edge types (``entry_supports`` / ``entry_evidence``)
in the graph's child -> parent direction, malformed-id entries skipped, UC
and slug tag members ignored, anchors stripped from evidence targets, and
document order preserved. Written before the implementation (tests-first,
AGENTS.md §5); the stub body in ``src/dod/collateral_checks.py`` makes every
behavioural test red with ``NotImplementedError`` - never a collection error
(DD-0002b lesson).

Anchors: UC-0004 S4 (a silent feature is flagged - the coverage check these
edges feed, slice g) and UC-0005 S3 (a broken evidence link is named, not
lost - the evidence check, slice e); the edge slice itself serves HLD-0002
§3's graph integration. Fixtures are inline ``Entry`` values - ``entry_edges``
is pure, no filesystem, no ``tmp_path`` needed here (the loader-backed slices
e/g build theirs).
"""

from __future__ import annotations

from pathlib import Path

from dod.collateral import Entry
from dod.collateral_checks import entry_edges

# Trace: DD-0006 §2 (file-level anchor UC-0004; restated on each pin below).


def _entry(
    entry_id: str,
    *,
    tags: list[str] | None = None,
    evidence: str | None = None,
    path: str = "docs/collateral/value-signals.md",
    line: int = 1,
) -> Entry:
    """One entry with the fields ``entry_edges`` reads (DD §2)."""
    fields: dict[str, str | list[str]] = {"id": entry_id}
    if tags is not None:
        fields["tags"] = tags
    if evidence is not None:
        fields["evidence"] = evidence
    return Entry(fields=fields, path=path, line=line)


# Trace: DD-0006 §2
def test_entry_supports_one_edge_per_req_tag_in_tag_order() -> None:
    """A REQ tag member yields one entry_supports edge, tag order, full shape."""
    entries = [_entry("COL-0001", tags=["REQ-0001", "REQ-0002"])]
    edges = entry_edges(entries)
    supports = [e for e in edges if e.type == "entry_supports"]
    assert [(e.frm, e.to) for e in supports] == [
        ("COL-0001", "REQ-0001"),
        ("COL-0001", "REQ-0002"),
    ]
    # The shape pin: file/line are the entry's own loc, dangling stays False
    # (the seeding seam takes edges as given - DD §2, DD-0002 §1 G10).
    for e in supports:
        assert e.file == Path("docs/collateral/value-signals.md")
        assert e.line == 1
        assert e.dangling is False


# Trace: DD-0006 §2
def test_entry_evidence_edge_strips_anchor_from_target() -> None:
    """Evidence 'docs/X.md#anchor' yields one edge whose 'to' drops the anchor."""
    entries = [_entry("COL-0002", evidence="docs/ARCH-0001.md#5-gates")]
    edges = entry_edges(entries)
    evidence_edges = [e for e in edges if e.type == "entry_evidence"]
    assert len(evidence_edges) == 1
    e = evidence_edges[0]
    assert (e.frm, e.to) == ("COL-0002", "docs/ARCH-0001.md")
    assert e.file == Path("docs/collateral/value-signals.md")
    assert e.line == 1
    assert e.dangling is False


# Trace: DD-0006 §2
def test_evidence_without_anchor_kept_whole() -> None:
    """An anchor-free evidence value is its own 'to', unchanged."""
    edges = entry_edges([_entry("COL-0003", evidence="docs/DD-0006.md")])
    evidence_edges = [e for e in edges if e.type == "entry_evidence"]
    assert [(e.frm, e.to) for e in evidence_edges] == [
        ("COL-0003", "docs/DD-0006.md")
    ]


# Trace: DD-0006 §2
def test_entry_without_evidence_field_yields_no_evidence_edge() -> None:
    """No 'evidence' key -> no entry_evidence edge (tags still produce edges)."""
    edges = entry_edges([_entry("COL-0004", tags=["REQ-0009"])])
    assert [e.type for e in edges] == ["entry_supports"]


# Trace: DD-0006 §2
def test_malformed_id_entries_are_skipped_entirely() -> None:
    """Ids not fully matching COL-<4 digits> produce NO edges of any kind."""
    bad_ids = ["COL-1", "col-0001", "REQ-0001", "junk", "", "COL-00001"]
    entries = [
        _entry(bad, tags=["REQ-0001"], evidence="docs/X.md") for bad in bad_ids
    ]
    # One clean control entry proves the function itself works.
    entries.append(_entry("COL-0007", tags=["REQ-0002"]))
    edges = entry_edges(entries)
    assert [(e.frm, e.to) for e in edges] == [("COL-0007", "REQ-0002")]


# Trace: DD-0006 §2
def test_uc_and_slug_tag_members_yield_no_support_edges() -> None:
    """Only REQ-<4 digits> members become edges; UC ids and slugs are ignored."""
    entries = [_entry("COL-0008", tags=["UC-0003", "REQ-0001", "trace-graph"])]
    edges = entry_edges(entries)
    supports = [e for e in edges if e.type == "entry_supports"]
    assert [(e.frm, e.to) for e in supports] == [("COL-0008", "REQ-0001")]


# Trace: DD-0006 §2
def test_document_order_preserved_across_entries() -> None:
    """Edges follow entry list order; malformed entries drop out silently."""
    entries = [
        _entry("COL-0001", tags=["REQ-0002", "REQ-0001"], line=3),
        _entry("nope", tags=["REQ-0003"]),  # malformed id: skipped
        _entry("COL-0004", tags=["REQ-0004"], evidence="docs/Y.md", line=9),
    ]
    edges = entry_edges(entries)
    supports = [(e.frm, e.to) for e in edges if e.type == "entry_supports"]
    assert supports == [
        ("COL-0001", "REQ-0002"),
        ("COL-0001", "REQ-0001"),
        ("COL-0004", "REQ-0004"),
    ]
    evidence_edges = [(e.frm, e.to, e.line) for e in edges if e.type == "entry_evidence"]
    assert evidence_edges == [("COL-0004", "docs/Y.md", 9)]


# Trace: DD-0006 §2
def test_edges_carry_the_entrys_own_loc_not_a_global_position() -> None:
    """file/line come from the entry itself (HLD-0001 §9.2 rule 3)."""
    entries = [
        _entry("COL-0001", tags=["REQ-0001"], path="docs/collateral/a.md", line=12),
        _entry("COL-0002", tags=["REQ-0002"], path="docs/collateral/b.md", line=77),
    ]
    edges = entry_edges(entries)
    assert [(e.file, e.line) for e in edges] == [
        (Path("docs/collateral/a.md"), 12),
        (Path("docs/collateral/b.md"), 77),
    ]
