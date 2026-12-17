# Trace: UC-0002
"""Failing tests for TraceGraph.build — DD-0002 §1 (graph construction), §5.

Why: `dod trace` begins from one graph built over the repository's artifacts.
DD-0002 §1 (as amended 2026-12-17) pins that build contract: nodes come from
the DD-0001 loader, edges from the structured front-matter fields (the
legality filter keeps only pairs named in the real EDGE_TYPES table — so
SPEC `# req:`/`@REQ-` tags yield NO graph edge; no (SPEC, REQ) type exists);
build is deterministic (nodes sorted by id, edges by (type, frm, to, file,
line); front-matter dict-iteration order never leaks); a duplicate node id
raises TraceBuildError naming both paths and the fix; degraded (WA001)
artifacts are skipped as nodes, never crashing the build; and edges() is a
filtered, sorted view whose empty result is [], never None. §5 governs the
graph rules the later slices of this file build on.

Red-state note: `dod.collection.Workspace` is still a stub whose constructor
raises NotImplementedError, so these tests go red in fixture setup — that is
the accepted behavioural red (DD-0001e precedent: red is behavioural, never
a collection error). The tests use the real Workspace throughout; it is never
faked or subclassed. GREEN arrives with slices DD-0002g (Workspace) and
DD-0002h (TraceGraph). Prose and query sections append beneath the banner at
the foot of this file (DD-0002c.plan).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dod.collection import Workspace
from dod.trace import EDGE_TYPES, TraceBuildError, TraceGraph


def _write(root: Path, rel: str, text: str) -> Path:
    """Write *rel* under *root*, creating parent dirs, and return its path.

    Why: tests build real trees under tmp_path (no filesystem mocking,
    STD-0001), and fixtures need nested paths (docs/sub/) that do not exist
    yet, so the helper must create the whole chain.
    """
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _md(id_: str, fields: dict[str, str], body: str) -> str:
    """Return a valid artifact document: 'id:' plus *fields* in front matter.

    Why: build() reads structured edges (req:, hld:) off real front matter,
    and the dict order is the WRITTEN order — determinism tests reverse it
    to prove dict iteration never leaks into the edge list.
    """
    lines = [f"id: {id_}", *(f"{k}: {v}" for k, v in fields.items())]
    return "---\n" + "\n".join(lines) + "\n---\n" + body


def _feature(rel: str, headers: dict[str, str], body: str) -> str:
    """Return feature-file text with the commented header block from *headers*.

    Why: SPEC headers are commented (# id:, # uc:, # req:) per DD-0002 §2,
    which load_artifact cannot read. *rel* names where the caller writes the
    file (via _write) so each fixture reads as one unit: path + headers +
    body; the header dict order is the WRITTEN order, like _md.
    """
    lines = ["# ---", *(f"# {k}: {v}" for k, v in headers.items()), "# ---"]
    return "\n".join(lines) + "\n\n" + body


# ---- build ----


def test_uc_req_field_yields_uc_covers_req_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — a UC's structured `req:` field is a uc_covers_req
    # edge running child → parent (UC → the REQ it covers), and nothing
    # else in a two-file tree may produce an edge.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("uc_covers_req", "UC-0001", "REQ-0001")]


def test_hld_req_field_yields_hld_fulfills_req_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — an HLD's `req:` field is hld_fulfills_req (HLD →
    # REQ), child → parent like every structured edge.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/HLD-0001.md", _md("HLD-0001", {"req": "REQ-0001"}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("hld_fulfills_req", "HLD-0001", "REQ-0001")]


def test_dd_hld_field_yields_dd_details_hld_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — a DD's `hld:` field is dd_details_hld (DD → HLD).
    _write(tmp_path, "docs/HLD-0001.md", _md("HLD-0001", {}, "body text\n"))
    _write(
        tmp_path, "docs/DD-0001.md",
        _md("DD-0001", {"hld": "HLD-0001"}, "body text\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("dd_details_hld", "DD-0001", "HLD-0001")]


def test_dd_req_field_yields_dd_fulfills_req_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — a DD's `req:` field is dd_fulfills_req (DD → REQ);
    # a DD may carry both hld: and req: fields, each yielding its own edge.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(
        tmp_path, "docs/DD-0001.md",
        _md("DD-0001", {"req": "REQ-0001"}, "body text\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("dd_fulfills_req", "DD-0001", "REQ-0001")]


def test_spec_uc_header_yields_edge_while_req_tags_yield_none(tmp_path: Path) -> None:
    # Why: DD-0002 §1 (amended 2026-12-17) — SPEC `# uc:` is spec_implements_uc
    # (SPEC → UC), but `# req:` and @REQ- tags yield NO graph edge: no
    # (SPEC, REQ) pair exists in EDGE_TYPES, so the legality filter drops
    # them. The REQ node is present so a bogus spec→req edge could not hide
    # as a dangling one.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {}, "body text\n"))
    _write(
        tmp_path, "specs/UC-0001.feature",
        _feature(
            "specs/UC-0001.feature",
            {"id": "SPEC-UC-0001", "uc": "UC-0001", "req": "REQ-0001"},
            "Feature: x\n  Scenario: body cites @REQ-0001 directly.\n",
        ),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("spec_implements_uc", "SPEC-UC-0001", "UC-0001")]


def test_edge_types_table_is_the_exact_twelve_entry_dict() -> None:
    # Why: DD-0002 §1 — the table is REAL data in the stub and its names are
    # frozen so edge names never change later; exact equality pins all twelve
    # name → (from_kind, to_kind) pairs. This pin may pass while behaviour is
    # red (DD-0002c.plan: the table exists to be tested as data).
    assert EDGE_TYPES == {
        "uc_covers_req": ("UC", "REQ"),
        "spec_implements_uc": ("SPEC", "UC"),
        "hld_fulfills_req": ("HLD", "REQ"),
        "dd_details_hld": ("DD", "HLD"),
        "dd_fulfills_req": ("DD", "REQ"),
        "test_covers_uc": ("CODE", "UC"),
        "test_covers_dd": ("CODE", "DD"),
        "code_implements_dd": ("CODE", "DD"),
        "role_serves_uc": ("ROLE", "UC"),
        "role_enforces_req": ("ROLE", "REQ"),
        "entry_supports": ("ENTRY", "REQ"),
        "entry_evidence": ("ENTRY", "CODE"),
    }
    assert len(EDGE_TYPES) == 12


def test_edges_come_back_sorted_by_type_frm_to_file_line(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — edges() is deterministic: sorted by (type, frm, to,
    # file, line), so report order never depends on walk order or dict order.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))
    _write(tmp_path, "docs/HLD-0001.md", _md("HLD-0001", {"req": "REQ-0001"}, "body text\n"))
    _write(
        tmp_path, "docs/DD-0001.md",
        _md("DD-0001", {"hld": "HLD-0001", "req": "REQ-0001"}, "body text\n"),
    )
    _write(
        tmp_path, "specs/UC-0001.feature",
        _feature(
            "specs/UC-0001.feature",
            {"id": "SPEC-UC-0001", "uc": "UC-0001", "req": "REQ-0001"},
            "Feature: x\n",
        ),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges()
    assert [(e.type, e.frm, e.to) for e in got] == [
        ("dd_details_hld", "DD-0001", "HLD-0001"),
        ("dd_fulfills_req", "DD-0001", "REQ-0001"),
        ("hld_fulfills_req", "HLD-0001", "REQ-0001"),
        ("spec_implements_uc", "SPEC-UC-0001", "UC-0001"),
        ("uc_covers_req", "UC-0001", "REQ-0001"),
    ]
    # The file/line tie-break is part of the sort key (HLD-0001 §9.2); pin
    # the whole key without fabricating the file/line values themselves.
    assert got == sorted(got, key=lambda e: (e.type, e.frm, e.to, e.file, e.line))


def test_two_builds_over_the_same_populated_tree_are_equal(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — build is a pure function of tree contents, so two
    # builds over the identically populated tree must give == edge lists.
    # Same root on purpose: Edge.file names the artifact path, and identical
    # trees (one root, built twice) keep those paths comparable.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))
    workspace = Workspace(tmp_path)

    first, second = TraceGraph(), TraceGraph()
    first.build(workspace)
    second.build(workspace)
    assert first.edges()  # non-vacuous: the tree really carries an edge
    assert first.edges() == second.edges()


def test_reversed_front_matter_field_order_yields_the_same_sorted_list(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §1 — front-matter dict-iteration order must never leak:
    # rewriting the same DD document with its fields in reversed written
    # order must yield the identical sorted edge list.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/HLD-0001.md", _md("HLD-0001", {"req": "REQ-0001"}, "body text\n"))
    _write(
        tmp_path, "docs/DD-0001.md",
        _md("DD-0001", {"hld": "HLD-0001", "req": "REQ-0001"}, "body text\n"),
    )

    canonical = TraceGraph()
    canonical.build(Workspace(tmp_path))
    before = canonical.edges()

    _write(
        tmp_path, "docs/DD-0001.md",
        _md("DD-0001", {"req": "REQ-0001", "hld": "HLD-0001"}, "body text\n"),
    )
    rebuilt = TraceGraph()
    rebuilt.build(Workspace(tmp_path))
    after = rebuilt.edges()

    assert before  # non-vacuous: the DD carries two field edges
    assert before == after


def test_duplicate_node_id_raises_error_naming_both_paths_and_the_fix(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §1 — node identity is the bare id string alone (global,
    # any kinds), because Edge.frm/to reference bare ids; two files sharing
    # one id are a TraceBuildError whose message names both paths and the
    # fix (rename one id or delete one file, HLD §9.3). Substrings, not the
    # full wording.
    first = _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))
    second = _write(tmp_path, "docs/sub/UC-0001.md", _md("UC-0001", {}, "body text\n"))

    with pytest.raises(TraceBuildError) as excinfo:
        TraceGraph().build(Workspace(tmp_path))

    message = str(excinfo.value)
    assert str(first) in message  # both offending paths are named
    assert str(second) in message
    assert "UC-0001" in message  # the duplicated id itself
    assert "rename" in message.lower()  # the fix choices, per HLD §9.3
    assert "delete" in message.lower()


def test_degraded_artifact_is_skipped_and_build_does_not_raise(tmp_path: Path) -> None:
    # Why: DD-0002 §1 with §2's WA001 — a malformed '---' block degrades the
    # file (degraded=True) and build skips it as a node: the build must not
    # raise, and the good artifacts around it must still build. Its warning
    # stays visible via all_artifacts() (slice b's contract).
    _write(tmp_path, "docs/REQ-9999.md", "---\nid: REQ-9999\nno closing fence\n")
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))  # must not raise on the degraded file
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("uc_covers_req", "UC-0001", "REQ-0001")]


def _full_tree(root: Path) -> None:
    """Populate *root* with the five structured artifacts every filter test
    needs: REQ-0001, UC-0001 (req), HLD-0001 (req), DD-0001 (hld+req) and
    SPEC-UC-0001 (# uc + # req), yielding five edges of five distinct types.

    Why: the filter tests assert which subsets of one known edge set come
    back; a shared five-file fixture keeps each assertion about filtering,
    not about tree shape.
    """
    _write(root, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(root, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))
    _write(root, "docs/HLD-0001.md", _md("HLD-0001", {"req": "REQ-0001"}, "body text\n"))
    _write(
        root, "docs/DD-0001.md",
        _md("DD-0001", {"hld": "HLD-0001", "req": "REQ-0001"}, "body text\n"),
    )
    _write(
        root, "specs/UC-0001.feature",
        _feature(
            "specs/UC-0001.feature",
            {"id": "SPEC-UC-0001", "uc": "UC-0001", "req": "REQ-0001"},
            "Feature: x\n",
        ),
    )


def test_edges_filter_by_type_frm_and_to(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — edges(type=, frm=, to=) select from the sorted list;
    # each single filter returns exactly the matching subset, still sorted.
    _full_tree(tmp_path)
    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    assert [(e.type, e.frm, e.to) for e in graph.edges(type="dd_details_hld")] == [
        ("dd_details_hld", "DD-0001", "HLD-0001")
    ]
    assert [(e.type, e.frm, e.to) for e in graph.edges(frm="DD-0001")] == [
        ("dd_details_hld", "DD-0001", "HLD-0001"),
        ("dd_fulfills_req", "DD-0001", "REQ-0001"),
    ]
    assert [(e.type, e.frm, e.to) for e in graph.edges(to="REQ-0001")] == [
        ("dd_fulfills_req", "DD-0001", "REQ-0001"),
        ("hld_fulfills_req", "HLD-0001", "REQ-0001"),
        ("uc_covers_req", "UC-0001", "REQ-0001"),
    ]


def test_edges_filter_combinations_and_empty_result_is_empty_list(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — filters combine (AND), and a filter matching nothing
    # returns [] — never None — so callers never special-case absence.
    _full_tree(tmp_path)
    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    assert [
        (e.type, e.frm, e.to) for e in graph.edges(type="dd_fulfills_req", frm="DD-0001")
    ] == [("dd_fulfills_req", "DD-0001", "REQ-0001")]
    assert [
        (e.type, e.frm, e.to) for e in graph.edges(type="uc_covers_req", to="REQ-0001")
    ] == [("uc_covers_req", "UC-0001", "REQ-0001")]
    assert graph.edges(to="REQ-9999") == []  # unmatched endpoint: [] not None
    assert graph.edges(type="no_such_type") == []  # unknown type: [] not None
