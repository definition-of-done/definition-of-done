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


# ---- prose ----


class _FakeTraceSource:
    """Structural TraceSource stand-in: one `traces` dict, cited id → [(file, line)].

    Why: DD-0002 §1 defines TraceSource as a Protocol whose only attribute is
    `traces: dict[str, list[tuple[Path, int]]]` — the same shape DD-0003 §2's
    CodeIndex carries — so a two-line double suffices. Cited paths need not
    exist on disk: the dict is data, and the build must resolve typing from
    the citing location alone (M3 never imports M4's scanner, §1).
    """

    def __init__(self, traces: dict[str, list[tuple[Path, int]]]) -> None:
        self.traces = traces


def test_uc_body_mentioning_req_yields_uc_covers_req_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — a `\b(REQ|UC|HLD|DD)-\d{4}\b` candidate in a UC body
    # is typed by kind-pair legality against the source node's kind: (UC, REQ)
    # is legal, so the mention of REQ-0001 is kept as uc_covers_req (§5 hook).
    # REQ-0001 is a real node so a kept edge cannot hide as a dangling one.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {}, "The use case traces to REQ-0001.\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("uc_covers_req", "UC-0001", "REQ-0001")]


def test_dd_body_mentioning_req_yields_dd_fulfills_req_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 with §5 — a DD body mentioning REQ-0001 is kept as
    # dd_fulfills_req ((DD, REQ) is legal, child → parent), the mirror of the
    # UC case: the same regex and the same legality filter, a different source
    # node kind.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(
        tmp_path, "docs/DD-0001.md",
        _md("DD-0001", {}, "This design fulfills REQ-0001.\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("dd_fulfills_req", "DD-0001", "REQ-0001")]


def test_uc_body_mentioning_another_uc_is_dropped_silently(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — EDGE_TYPES has no (UC, UC) pair, so a UC body
    # mentioning UC-0002 matches no legal edge type and is dropped silently:
    # no exception, no edge. UC-0002 is a real node here, so the drop cannot
    # be explained away as a dangling target (DD-0002 §5: cross-references in
    # prose are normal — the checker resolves, it does not police grammar).
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {}, "See UC-0002 for context.\n"))
    _write(tmp_path, "docs/UC-0002.md", _md("UC-0002", {}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))  # must not raise on the illegal pair
    assert graph.edges() == []


def test_uc_body_mentioning_hld_is_dropped(tmp_path: Path) -> None:
    # Why: DD-0002 §5 pins this exact hook — a UC body mentioning HLD-0001 is
    # dropped: no (UC, HLD) pair exists in EDGE_TYPES. HLD-0001 is a real node
    # so the drop is about legality, not about a missing target.
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {}, "See HLD-0001 for detail.\n"))
    _write(tmp_path, "docs/HLD-0001.md", _md("HLD-0001", {}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    assert graph.edges() == []


def test_self_citations_are_dropped_at_build_and_recorded_with_exact_lines(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §4 — a self-citation (X traces to X) is dropped at build
    # AND recorded in graph.self_edges as (path, line, id) tuples, sorted, so
    # DD-0003's TR002 Finding can name the file and the self-referencing line
    # (§1: "sorted"; the ownership split of §4 gives this slice the record).
    # Lines are computed from the fixture text, not hardcoded, and every
    # mention sits in a body only — the front-matter `id:` line is not body
    # text (§1: the regex runs over bodies).
    dd_doc = _md("DD-0001", {}, "This design fulfills DD-0001.\n")
    hld_doc = _md(
        "HLD-0001", {},
        "First mention of HLD-0001 here.\n\nA second HLD-0001 mention below.\n",
    )
    dd_path = _write(tmp_path, "docs/DD-0001.md", dd_doc)
    hld_path = _write(tmp_path, "docs/HLD-0001.md", hld_doc)

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    # The drop is visible: none of the self-citations produced an edge.
    assert graph.edges() == []
    assert graph.self_edges == [
        (dd_path, dd_doc.splitlines().index("This design fulfills DD-0001.") + 1, "DD-0001"),
        (hld_path, hld_doc.splitlines().index("First mention of HLD-0001 here.") + 1, "HLD-0001"),
        (hld_path, hld_doc.splitlines().index("A second HLD-0001 mention below.") + 1, "HLD-0001"),
    ]


def test_body_citing_missing_req_keeps_edge_marked_dangling(tmp_path: Path) -> None:
    # Why: DD-0002 §4 — a body citing REQ-9999 when no such node exists keeps
    # the edge, marked dangling and queryable via edges(); build raises
    # nothing. The candidate is still legality-filtered first: (UC, REQ) is
    # legal, so only the missing target — not the kind pair — matters here.
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {}, "Traces to REQ-9999.\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))  # dangling must not raise at build

    got = graph.edges(to="REQ-9999")  # dangling edges are queryable (§4)
    assert [(e.type, e.frm, e.to) for e in got] == [("uc_covers_req", "UC-0001", "REQ-9999")]
    assert all(e.dangling is True for e in got)


def test_field_citing_missing_req_keeps_edge_marked_dangling(tmp_path: Path) -> None:
    # Why: DD-0002 §4 applies to structured fields too: `req: REQ-9999` with
    # no REQ-9999 node keeps the edge, marked dangling and queryable via
    # edges(); build raises nothing. Same keep-and-flag semantics as prose.
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-9999"}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    got = graph.edges(to="REQ-9999")
    assert [(e.type, e.frm, e.to) for e in got] == [("uc_covers_req", "UC-0001", "REQ-9999")]
    assert all(e.dangling is True for e in got)


def test_trace_source_under_tests_citing_dd_yields_test_covers_dd(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — cited ids coming from TraceSources are typed by the
    # citing file's location + target kind: a file under tests/ citing DD-0001
    # is CODE → DD, i.e. test_covers_dd. DD-0001 is a real node so the edge is
    # a plain kept edge, not a dangling one.
    _write(tmp_path, "docs/DD-0001.md", _md("DD-0001", {}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path), trace_sources=[_FakeTraceSource(
        {"DD-0001": [(Path("tests/unit/test_example.py"), 42)]},
    )])
    got = graph.edges()
    assert len(got) == 1
    assert got[0].type == "test_covers_dd"
    assert got[0].to == "DD-0001"


def test_trace_source_under_tests_citing_uc_yields_test_covers_uc(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — the other tests/-location type: a file under tests/
    # citing UC-0002 is CODE → UC, i.e. test_covers_uc. UC-0002 is a real node
    # so the edge is kept, not dangling.
    _write(tmp_path, "docs/UC-0002.md", _md("UC-0002", {}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path), trace_sources=[_FakeTraceSource(
        {"UC-0002": [(Path("tests/unit/test_trace.py"), 7)]},
    )])
    got = graph.edges()
    assert len(got) == 1
    assert got[0].type == "test_covers_uc"
    assert got[0].to == "UC-0002"


def test_trace_source_outside_tests_citing_dd_yields_code_implements_dd(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §1 — "any other file yields code_implements_dd": a citing
    # file outside tests/ (here src/) citing DD-0001 is CODE → DD typed as
    # code_implements_dd. The location, not the kind, picks the type: DD-0001
    # cited from tests/ yields test_covers_dd instead (test above).
    _write(tmp_path, "docs/DD-0001.md", _md("DD-0001", {}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path), trace_sources=[_FakeTraceSource(
        {"DD-0001": [(Path("src/dod/trace.py"), 3)]},
    )])
    got = graph.edges()
    assert len(got) == 1
    assert got[0].type == "code_implements_dd"
    assert got[0].to == "DD-0001"


def test_trace_source_citing_pair_without_legal_type_is_dropped_silently(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §1 — a cited id whose (source role, target kind) pair has
    # no legal edge type is dropped by the same kind-pair filter as prose. A
    # tests/ file citing REQ-0001 has no (CODE, REQ) pair in EDGE_TYPES, so
    # the citation yields nothing — silently, with no exception. REQ-0001 is a
    # real node here: the drop is legality, not dangling.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path), trace_sources=[_FakeTraceSource(
        {"REQ-0001": [(Path("tests/unit/test_example.py"), 10)]},
    )])
    assert graph.edges() == []


def test_default_trace_sources_yield_no_code_edges(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — trace_sources defaults to (), so a build over a tree
    # with no source files produces zero CODE edges yet still builds all the
    # structured edges: `dod trace` works without touching source files and
    # M3 never imports M4's scanner. The fixture tree carries no code files
    # at all; a build that demanded them would fail here.
    _full_tree(tmp_path)

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))  # no trace_sources argument at all

    code_types = {name for name, (src, _dst) in EDGE_TYPES.items() if src == "CODE"}
    got = graph.edges()
    assert got  # non-vacuous: the tree's structured edges are all present
    assert all(e.type not in code_types for e in got)


def test_prose_edge_carries_citing_file_and_line(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — prose edges carry the citing file and line "so
    # findings can name them (HLD-0001 §9.2 rule 3)": for a prose edge the
    # citation lives in the citing artifact (Edge docstring: the source
    # artifact's path for field/prose edges), so file is that artifact's path
    # and line is the mention's line, computed from the fixture text.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    uc_doc = _md("UC-0001", {}, "Intro line.\n\nTraces to REQ-0001 here.\n")
    uc_path = _write(tmp_path, "docs/UC-0001.md", uc_doc)

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges()
    assert len(got) == 1
    assert got[0].file == uc_path
    assert got[0].line == uc_doc.splitlines().index("Traces to REQ-0001 here.") + 1


def test_trace_source_edges_carry_citing_file_and_line(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — source-derived edges carry the citing file and line
    # from the TraceSource dict itself (HLD-0001 §9.2 rule 3), so a finding
    # can point at the exact code location. The dict values are the contract
    # data: pin them exactly, paths included — they need not exist on disk.
    _write(tmp_path, "docs/DD-0001.md", _md("DD-0001", {}, "body text\n"))
    cited = Path("src/dod/trace.py")

    graph = TraceGraph()
    graph.build(Workspace(tmp_path), trace_sources=[_FakeTraceSource(
        {"DD-0001": [(cited, 3)]},
    )])
    got = graph.edges()
    assert len(got) == 1
    assert got[0].file == cited
    assert got[0].line == 3
