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

import difflib
import json
from pathlib import Path

import pytest

from dod.collection import Workspace
from dod.trace import EDGE_TYPES, Edge, TraceBuildError, TraceGraph, TraceNotFound, explain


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


# Trace: UC-0002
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


# Trace: UC-0002
def test_hld_req_field_yields_hld_fulfills_req_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 — an HLD's `req:` field is hld_fulfills_req (HLD →
    # REQ), child → parent like every structured edge.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/HLD-0001.md", _md("HLD-0001", {"req": "REQ-0001"}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    triples = [(e.type, e.frm, e.to) for e in graph.edges()]
    assert triples == [("hld_fulfills_req", "HLD-0001", "REQ-0001")]


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
def test_edge_types_table_is_the_exact_fourteen_entry_dict() -> None:
    # Why: DD-0002 §1 — the table is REAL data and its names are frozen so
    # edge names never change later; exact equality pins all fourteen
    # name → (from_kind, to_kind) pairs. The table grew from twelve to
    # thirteen because DD-0002 §10 G12 (owner ruling 2026-12-24, sanctioned
    # by the ARCH §4.1 v5 amendment) added `rfc_informs_req` — the edge name
    # alternatives `rfc_proposes_req` / `rfc_researches_req` were rejected
    # in that same amendment. Thirteen grew to fourteen with the v6
    # amendment (DD-0002 §10, OW-19: human ruling 2026-12-25, product owner,
    # in session; signed off 2026-12-26): `uc_references_persona` — PERSONA
    # is a new kind with one child→parent edge, so G10's acyclicity argument
    # is unaffected there too. This pin is red against today's thirteen-entry
    # table until the OW-19 code slice lands — the intended red (the rename
    # pins the count in the name itself, the DD-0002j.plan precedent).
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
        "rfc_informs_req": ("RFC", "REQ"),
        "uc_references_persona": ("UC", "PERSONA"),
    }
    assert len(EDGE_TYPES) == 14


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
def test_uc_body_mentioning_hld_is_dropped(tmp_path: Path) -> None:
    # Why: DD-0002 §5 pins this exact hook — a UC body mentioning HLD-0001 is
    # dropped: no (UC, HLD) pair exists in EDGE_TYPES. HLD-0001 is a real node
    # so the drop is about legality, not about a missing target.
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {}, "See HLD-0001 for detail.\n"))
    _write(tmp_path, "docs/HLD-0001.md", _md("HLD-0001", {}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    assert graph.edges() == []


# Trace: UC-0002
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


# Trace: UC-0002
def test_self_edge_exempts_own_h1_title(tmp_path: Path) -> None:
    # Why: human ruling 2026-12-30 (DD-0003 §10 TR002) — a document's H1
    # title carries its own id by definition; the mention is the document's
    # name, not a citation, so build() records no self-edge. The exemption
    # pins to the FIRST H1 line of the file text (deterministic: every
    # artifact in the corpus carries exactly one).
    doc = _md("DD-0001", {}, "# DD-0001 — Front-matter parser\nBody text.\n")
    _write(tmp_path, "docs/DD-0001.md", doc)

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    assert graph.self_edges == []


# Trace: UC-0002
def test_self_edge_exempts_sibling_filename_token(tmp_path: Path) -> None:
    # Why: human ruling 2026-12-30 (DD-0003 §10 TR002) — an id occurrence
    # immediately followed by "." + a lowercase letter is a filename token
    # naming a sibling file (`DD-0001.plan` is a different artifact), not a
    # citation of this artifact. BARE token on purpose: a backticked token
    # never reaches this rule — the #40 mask (DD-0002 §1) removes code spans
    # before the scan, and that path has its own tests below. Letter-
    # suffixed slices (`DD-0004j`) never match _PROSE_RE's word boundary,
    # so the extension rule is the whole token class — no second rule.
    doc = _md("DD-0001", {}, "Gaps G1–G8 from DD-0001.plan are listed.\n")
    _write(tmp_path, "docs/DD-0001.md", doc)

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    assert graph.self_edges == []


# Trace: UC-0002
def test_self_edge_token_exemptions_are_narrow(tmp_path: Path) -> None:
    # Why: the 2026-12-30 exemptions cover the H1 title line and filename
    # tokens ONLY. A hyphen compound ("DD-0001-owned") is prose about this
    # artifact — a genuine self-citation — and a sentence period ("DD-0001.
    # Done.") is punctuation, not a filename; both must stay recorded, or
    # the check would stop catching the copy-paste errors it exists for.
    doc = _md(
        "DD-0001", {},
        "A new DD-0001-owned module.\nEnds the sentence DD-0001. Done.\n",
    )
    dd_path = _write(tmp_path, "docs/DD-0001.md", doc)

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    lines = dd_path.read_text(encoding="utf-8").splitlines()
    assert graph.self_edges == [
        (dd_path, lines.index("A new DD-0001-owned module.") + 1, "DD-0001"),
        (dd_path, lines.index("Ends the sentence DD-0001. Done.") + 1, "DD-0001"),
    ]


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
def test_body_citation_inside_fenced_block_yields_no_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §1 (issue #40 amendment) — citations inside code
    # formatting are not prose: a REQ-9999 inside a fenced example block
    # is an example, not a citation, so the scanner must yield no edge for
    # it. RED today: the unamended scanner scans the whole body, fence or
    # no fence, and records the mention as a dangling uc_covers_req.
    _write(tmp_path, "docs/UC-0001.md", _md(
        "UC-0001", {},
        "Intro line.\n"
        "\n"
        "```text\n"
        "See REQ-9999 inside the example.\n"
        "```\n"
        "\n"
        "Closing prose line.\n",
    ))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    assert graph.edges(to="REQ-9999") == []


# Trace: UC-0002
def test_body_citation_inside_inline_code_span_yields_no_edge(tmp_path: Path) -> None:
    # Why: the same ruling, inline half — `REQ-9999` in backticks inside
    # ordinary prose is a code span, not a citation. RED today: the
    # unamended scanner sees the id inside the span and records a dangling
    # uc_covers_req.
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {}, "See `REQ-9999` in the example below.\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    assert graph.edges(to="REQ-9999") == []


# Trace: UC-0002
def test_bare_prose_citation_of_missing_req_still_dangling(tmp_path: Path) -> None:
    # Why: the GUARD of the #40 ruling — masking removes code-formatted
    # occurrences ONLY, so a REQ-9999 in bare prose with no such node must
    # still keep its edge, marked dangling (TR001 stays detectable). This
    # test is the regression pin: it must stay GREEN through the mask.
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {}, "Traces to REQ-9999 in bare prose.\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges(to="REQ-9999")
    assert [(e.type, e.frm, e.to) for e in got] == [("uc_covers_req", "UC-0001", "REQ-9999")]
    assert all(e.dangling is True for e in got)


# Trace: UC-0002
def test_masking_preserves_citation_line_numbers(tmp_path: Path) -> None:
    # Why: the mask must be equal-length and newline-preserving, so a kept
    # edge's line stays the line a human sees. The fixture puts a fenced
    # REQ-9999 above the bare-prose one: today both mentions yield edges
    # (the mask is not implemented yet) and the bare one already reports
    # the correct line; after the mask only the bare edge survives. In
    # either world its line must equal the fixture's human-visible line —
    # that pins offset preservation for the green increment.
    uc_doc = _md(
        "UC-0001", {},
        "Intro line.\n"
        "\n"
        "```text\n"
        "See REQ-9999 inside the example.\n"
        "```\n"
        "\n"
        "The real citation: REQ-9999.\n",
    )
    _write(tmp_path, "docs/UC-0001.md", uc_doc)

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges(to="REQ-9999")
    bare_line = uc_doc.splitlines().index("The real citation: REQ-9999.") + 1
    assert any(e.line == bare_line for e in got)


# Trace: UC-0002
def test_self_citation_inside_code_span_not_recorded(tmp_path: Path) -> None:
    # Why: the #40 ruling covers the whole citation stream — self-citation
    # recording shares the same match stream as edges (DD-0002 §4's TR002
    # data source), so a code-formatted self-mention is not recorded either
    # (TR002 rides along). RED today: the unamended scanner records the
    # backticked UC-0001 in self_edges.
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {}, "This use case is described in `UC-0001` above.\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    assert graph.edges() == []
    assert graph.self_edges == []


# Trace: UC-0002
def test_citation_inside_double_backtick_span_yields_no_edge(tmp_path: Path) -> None:
    # Why: CommonMark pairs backtick runs of equal length — ``REQ-9999``
    # (double backticks) is one code span, and the #40 mask must cover
    # runs of 1-5 backticks, not single backticks only. RED today: the
    # unamended scanner records the mention inside the double-backtick
    # span as a dangling uc_covers_req.
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {}, "See ``REQ-9999`` in the example.\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    assert graph.edges(to="REQ-9999") == []


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# Trace: UC-0002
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


# ---- queries ----

# Why: this section pins DD-0002 §1's query API (reachable, orphans) and §3's
# explain rendering (DD-0002e.plan's inventory). Red-state note: the
# seeded-graph tests bypass Workspace entirely (the G10 seam) and go red
# inside the reachable/orphans/explain stub bodies; the artifact-based tests
# go red in Workspace(tmp_path) setup. Both are accepted behavioural red (the
# DD-0001e precedent); the real Workspace is used throughout, never faked or
# subclassed.


# §3 pins the TraceNotFound sentence verbatim (the CLI renders it per
# HLD-0001 §9.3), so the tests match the exact string — held here as one
# constant instead of being inlined per test.
_NOT_FOUND_SENTENCE = (
    "no node 'UC-0099' — no matching node in the graph. Check the id, "
    "or run 'dod trace' to see what the graph contains."
)


def _chain_graph() -> TraceGraph:
    """Seeded three-node chain SPEC-UC-0001 → UC-0001 → REQ-0001 (G10 seam).

    Why: the reachable tests need a graph whose shape is fully known without
    a Workspace (still a stub): the seam seeds edges verbatim, and both edges
    are legal table pairs, so the fixture reads like a real graph fragment
    while staying hermetic. It contains no cycle, which is what makes the
    start-node-exclusion rule (§1) testable on it.
    """
    return TraceGraph(edges=[
        Edge("spec_implements_uc", "SPEC-UC-0001", "UC-0001", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
    ])


def _orphan_tree(root: Path) -> None:
    """Populate *root* for the orphans tests: REQ-0001, UC-0001 (covers it),
    UC-0002 (no fields, no mentions), HLD-0001 (no fields, no mentions).

    Why: orphans(kind) means "nodes of *kind* with zero edges of any type"
    (§1, G10 index note; matches DD-0003's ORP001) — not "missing a required
    parent" — so the fixture needs one connected UC, one deliberate orphan UC
    of the same kind, and an orphan of another kind to prove foreign kinds
    never appear.
    """
    _write(root, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(root, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))
    _write(root, "docs/UC-0002.md", _md("UC-0002", {}, "body text\n"))
    _write(root, "docs/HLD-0001.md", _md("HLD-0001", {}, "body text\n"))


# Why: §3 fixes the explain text golden's CONTENTS — node summary, outgoing
# edges grouped by type (sorted), incoming likewise, the roll-up
# "reaches N <word>, …" in fixed kind order UC, HLD, DD, SPEC, CODE, ROLE,
# ENTRY skipping zero counts, and "(missing)" for dangling targets (§4) —
# but NOT the line layout. Per DD-0002e.plan this golden IS the layout
# contract for the slice-h implementer, so every line derives from §3's
# rules; the groups below comment each derivation:
#
#   "UC-0001 [UC]"       node summary; the kind comes from EDGE_TYPES (UC-0001
#                        is frm of uc_covers_req: UC → REQ), never from the
#                        id's spelling.
#   "out:" group         outgoing edges sorted by the edges() key (type, frm,
#                        to, file, line): both edges are uc_covers_req, so
#                        REQ-0001 < REQ-9999; the dangling target prints
#                        "(missing)" (§4: kept and flagged).
#   "in:" group          incoming edges, sorted the same way:
#                        spec_implements_uc < test_covers_uc, and within a
#                        type by frm (SPEC-UC-0001 < SPEC-UC-0002,
#                        test_golden.py < test_golden_more.py).
#   "reaches ..."        the roll-up counts the node's IN-reachability by
#                        kind. §3 never restates a direction, but the fixed
#                        kind list only makes sense as the in-closure set:
#                        SPEC, ROLE and ENTRY are never edge TARGETS in §1's
#                        table, so an out-reading could never count them
#                        (their display words would be dead), and §3's own
#                        example ("reaches 2 UCs, 3 specs, 12 tests") is a
#                        REQ's descendant closure — reachable only
#                        backwards. REQ itself is never an edge SOURCE, so
#                        it never appears either — matching its absence from
#                        the kind list. In-closure of UC-0001:
#                        {SPEC-UC-0001, SPEC-UC-0002, the two test files} →
#                        SPEC 2, CODE 2; UC/HLD/DD/ROLE/ENTRY are zero and
#                        skipped; display words specs/tests. Every displayed
#                        count is ≥ 2 (as in §3's example), so the golden
#                        pins no singular/plural rule §3 leaves unstated.
_GOLDEN_EXPLAIN = "\n".join([
    "UC-0001 [UC]",
    "",
    "out:",
    "  uc_covers_req -> REQ-0001",
    "  uc_covers_req -> REQ-9999 (missing)",
    "",
    "in:",
    "  spec_implements_uc <- SPEC-UC-0001",
    "  spec_implements_uc <- SPEC-UC-0002",
    "  test_covers_uc <- tests/unit/test_golden.py",
    "  test_covers_uc <- tests/unit/test_golden_more.py",
    "",
    "reaches 2 specs, 2 tests",
])


def _golden_edges() -> list[Edge]:
    """Seeded edges for the explain goldens, deliberately out of display
    order: explain must sort the text groups and the JSON edge lists, and a
    shuffled seed proves it (the seam takes edges as given — G10).

    Why: every edge is a legal table pair, so kind derivation stays
    unambiguous, and one target (REQ-9999) is dangling so the "(missing)"
    rendering (§4) has something to print. The two test-file ids stand for
    CODE nodes: CODE nodes are citing files, not artifacts (§1).
    """
    return [
        Edge("test_covers_uc", "tests/unit/test_golden_more.py", "UC-0001", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-9999", None, None, dangling=True),
        Edge("spec_implements_uc", "SPEC-UC-0002", "UC-0001", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("test_covers_uc", "tests/unit/test_golden.py", "UC-0001", None, None),
        Edge("spec_implements_uc", "SPEC-UC-0001", "UC-0001", None, None),
    ]


# Trace: UC-0002
def test_reachable_out_follows_frm_to_along_the_chain() -> None:
    # Why: §1 — direction='out' follows frm→to: from the chain's tail
    # (SPEC-UC-0001) both successors are reached via ≥1 edge. The start node
    # is absent — no cycle returns to it (§1; G9 pins "only when a cycle
    # returns to it"). Red inside the reachable stub body (seeded graph, no
    # Workspace).
    graph = _chain_graph()
    assert graph.reachable("SPEC-UC-0001", direction="out") == {"UC-0001", "REQ-0001"}


# Trace: UC-0002
def test_reachable_in_follows_to_frm_along_the_chain() -> None:
    # Why: §1 — direction='in' follows to→frm, the mirror: from the chain's
    # head (REQ-0001 — a sink: no legal edge type runs FROM a REQ) both
    # predecessors are reached; the start stays out (no cycle returns).
    graph = _chain_graph()
    assert graph.reachable("REQ-0001", direction="in") == {"UC-0001", "SPEC-UC-0001"}


# Trace: UC-0002
def test_reachable_types_filter_restricts_traversal_to_named_types() -> None:
    # Why: §1 — types= restricts traversal to the named edge types. From the
    # chain tail, allowing only spec_implements_uc reaches UC-0001 but not
    # REQ-0001 (the UC→REQ edge is uc_covers_req, filtered out); allowing
    # only uc_covers_req traverses nothing (SPEC has no such outgoing edge),
    # and the start stays out because no cycle returns to it.
    graph = _chain_graph()
    assert graph.reachable(
        "SPEC-UC-0001", direction="out", types={"spec_implements_uc"}
    ) == {"UC-0001"}
    assert graph.reachable("SPEC-UC-0001", direction="out", types={"uc_covers_req"}) == set()


# Trace: UC-0002
def test_reachable_terminates_on_seeded_cycle_and_includes_start() -> None:
    # Why: §5 demands cycle termination (visited set) — and no build can
    # supply a cycle: all 12 edge types run child→parent, so the kind graph
    # is acyclic (G10). Only the G10 seam can seed the A→B→A pair verbatim
    # (no legality filter), which is exactly why the seam exists. Both
    # directions terminate and return the finite set; the start node IS
    # included here because the cycle returns to it (§1) — the contrast with
    # the chain tests above pins that rule.
    graph = TraceGraph(edges=[
        Edge("uc_covers_req", "UC-0001", "UC-0002", None, None),
        Edge("uc_covers_req", "UC-0002", "UC-0001", None, None),
    ])
    assert graph.reachable("UC-0001", direction="out") == {"UC-0001", "UC-0002"}
    assert graph.reachable("UC-0001", direction="in") == {"UC-0001", "UC-0002"}


# Trace: UC-0002
def test_reachable_unknown_node_returns_empty_set() -> None:
    # Why: §1 (pinned by G9) — an unknown node yields the empty set in both
    # directions. DD-0002e.plan left "itself only or empty" open; §1's
    # docstring settles it: empty. "Unknown" means no node carries the id,
    # whether or not other nodes exist.
    graph = _chain_graph()
    assert graph.reachable("NO-SUCH-NODE", direction="out") == set()
    assert graph.reachable("NO-SUCH-NODE", direction="in") == set()


# Trace: UC-0002
def test_orphans_returns_the_deliberate_orphan_not_connected_same_kind(
    tmp_path: Path,
) -> None:
    # Why: §1 — orphans(kind) returns nodes of *kind* with zero edges of any
    # type (G10 index note; matches DD-0003's ORP001), NOT "missing a
    # required parent". UC-0001 carries the uc_covers_req edge, so only the
    # deliberate orphan UC-0002 comes back. Red in Workspace setup (stub).
    _orphan_tree(tmp_path)
    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    assert graph.orphans("UC") == {"UC-0002"}


# Trace: UC-0002
def test_orphans_never_contains_other_kinds_nodes(tmp_path: Path) -> None:
    # Why: §1 — "nodes of *kind*": foreign kinds never appear, even when
    # they are orphans too. HLD-0001 is an orphan HLD; the fixture's UC/REQ
    # ids are disjoint from the result by construction, and the disjointness
    # is asserted explicitly rather than inferred from the equality.
    _orphan_tree(tmp_path)
    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    hld_orphans = graph.orphans("HLD")
    assert hld_orphans == {"HLD-0001"}
    assert {"UC-0001", "UC-0002", "REQ-0001"}.isdisjoint(hld_orphans)


# Trace: UC-0002
def test_explain_text_golden() -> None:
    # Why: DD-0002e.plan inventory — the explain text golden. The fixture is
    # seeded (hermetic, exact counts): one node with a real and a dangling
    # outgoing edge, two specs and two tests reaching it, so every line of
    # _GOLDEN_EXPLAIN derives from §3's rules (derivation at the constant).
    # fmt defaults to "text" (§3).
    graph = TraceGraph(edges=_golden_edges())
    assert explain(graph, "UC-0001") == _GOLDEN_EXPLAIN


# Trace: UC-0002
def test_explain_json_shape_keys_and_sorted_edge_objects() -> None:
    # Why: §3 — fmt="json" emits {"node", "out", "in", "reaches"}; out/in
    # list edges as {"type", "frm", "to", "file", "line", "dangling"} objects
    # sorted the way edges() sorts; reaches maps kind → count — here the
    # IN-closure of UC-0001 (SPEC 1, CODE 1), the same single report the
    # text roll-up renders (G9: one report, two renderings). file
    # serialises to str and dangling to a JSON bool; the fixture is seeded
    # out of display order so the sort is exercised, and the dangling edge
    # pins the flag's serialisation.
    graph = TraceGraph(edges=[
        Edge("uc_covers_req", "UC-0001", "REQ-9999", Path("docs/UC-0001.md"), 11,
             dangling=True),
        Edge("test_covers_uc", "tests/unit/test_golden.py", "UC-0001",
             Path("tests/unit/test_golden.py"), 7),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", Path("docs/UC-0001.md"), 9),
        Edge("spec_implements_uc", "SPEC-UC-0001", "UC-0001",
             Path("specs/UC-0001.feature"), 4),
    ])

    data = json.loads(explain(graph, "UC-0001", fmt="json"))

    assert set(data) == {"node", "out", "in", "reaches"}
    assert data["node"] == "UC-0001"
    assert data["reaches"] == {"SPEC": 1, "CODE": 1}
    assert [e["to"] for e in data["out"]] == ["REQ-0001", "REQ-9999"]
    assert data["out"][0] == {
        "type": "uc_covers_req", "frm": "UC-0001", "to": "REQ-0001",
        "file": "docs/UC-0001.md", "line": 9, "dangling": False,
    }
    assert data["out"][1]["dangling"] is True
    assert [e["type"] for e in data["in"]] == ["spec_implements_uc", "test_covers_uc"]
    for edge in data["out"] + data["in"]:
        assert set(edge) == {"type", "frm", "to", "file", "line", "dangling"}


# Trace: UC-0002
def test_explain_json_is_byte_stable_and_edges_sorted_like_edges() -> None:
    # Why: §3 + HLD-0001 §9.2 — the JSON string is byte-stable across calls
    # and carries json.dumps(..., sort_keys=True) semantics, so two runs
    # produce identical bytes; out/in are sorted the same way edges() sorts
    # (type, frm, to, file, line). Every edge carries a file and line so the
    # tie-break is exercised, and the seed is out of order so sorting is
    # what the test observes.
    graph = TraceGraph(edges=[
        Edge("code_implements_dd", "src/dod/trace.py", "DD-0001",
             Path("src/dod/trace.py"), 3),
        Edge("dd_fulfills_req", "DD-0001", "REQ-0001", Path("docs/DD-0001.md"), 4),
        Edge("hld_fulfills_req", "HLD-0001", "REQ-0001", Path("docs/HLD-0001.md"), 5),
        Edge("dd_details_hld", "DD-0001", "HLD-0001", Path("docs/DD-0001.md"), 3),
    ])

    first = explain(graph, "DD-0001", fmt="json")
    second = explain(graph, "DD-0001", fmt="json")
    assert first == second  # byte-stable across two calls (§3)

    data = json.loads(first)
    assert first == json.dumps(data, sort_keys=True)  # sorted-keys canonical form
    assert data["out"] == sorted(
        data["out"], key=lambda e: (e["type"], e["frm"], e["to"], e["file"], e["line"])
    )
    assert data["in"] == sorted(
        data["in"], key=lambda e: (e["type"], e["frm"], e["to"], e["file"], e["line"])
    )
    assert len(data["out"]) == 2 and len(data["in"]) == 1  # non-vacuous


# Trace: UC-0002
def test_explain_unknown_id_raises_trace_not_found_with_closest_ids() -> None:
    # Why: §3 — an unknown id raises TraceNotFound whose message carries the
    # pinned sentence VERBATIM plus the closest ids from
    # difflib.get_close_matches. The mechanism §3 names is pinned (the test
    # computes the expected matches the same way); its formatting is not, so
    # only membership is asserted. The fixture ids UC-0001/UC-0002 sit at
    # ratio 0.714 from "UC-0099" (≥ difflib's 0.6 cutoff), so the closest
    # list is non-empty and the membership assertions are not vacuous.
    graph = TraceGraph(edges=[
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0002", "REQ-0001", None, None),
    ])

    with pytest.raises(TraceNotFound) as excinfo:
        explain(graph, "UC-0099")

    message = str(excinfo.value)
    assert _NOT_FOUND_SENTENCE in message
    ids = sorted({"UC-0001", "UC-0002", "REQ-0001"})
    closest = difflib.get_close_matches("UC-0099", ids, n=3)
    assert closest  # fixture pins closeness (see Why above)
    for candidate in closest:
        assert candidate in message


# Trace: UC-0002
def test_explain_unknown_id_on_empty_graph_raises_trace_not_found() -> None:
    # Why: §3 — the same behaviour on an empty graph: the verbatim sentence,
    # and the closest list may be empty (DD-0002e.plan) because there is
    # nothing to match against. This test pins the sentence, not the list.
    with pytest.raises(TraceNotFound) as excinfo:
        explain(TraceGraph(), "UC-0099")

    assert _NOT_FOUND_SENTENCE in str(excinfo.value)


# Trace: UC-0002
def test_explain_degraded_artifact_id_raises_trace_not_found(tmp_path: Path) -> None:
    # Why: §1 admission with G8 — a degraded (WA001) artifact is skipped as a
    # node: it "has no key" (the loader returns id="" for a malformed '---'
    # block, src/dod/artifact.py), so the id the file would have carried —
    # REQ-9999 here — is unknown to the graph and explain raises
    # TraceNotFound, while the healthy node beside it explains fine. Red in
    # Workspace setup (stub constructor).
    _write(tmp_path, "docs/REQ-9999.md", "---\nid: REQ-9999\nno closing fence\n")
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body text\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))

    with pytest.raises(TraceNotFound):
        explain(graph, "REQ-9999")
    assert explain(graph, "UC-0001")  # healthy node: a report, no raise


# ---- RFC edge (DD-0002 §10 G12, ruled 2026-12-24) ----

# Why: these pins implement the RFC half of the owner's four-part ruling
# recorded in DD-0002 §10 G12 — the structured `req:` field edge (ruling 2),
# its dangling case (§4 keep-and-flag), the deliberate `_PROSE_RE` exclusion
# (ruling 4), and the §3 roll-up tail (ruling 3's display). The thirteenth
# EDGE_TYPES entry itself is pinned in place above (renamed from twelve).
# All are behavioural reds against today's code — "no RFC edge emitted" /
# "RFC missing from the roll-up" — never collection errors (DD-0002j.plan).


# Trace: UC-0002
def test_rfc_req_field_yields_rfc_informs_req_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §10 G12 ruling 2 (2026-12-24) — `_STRUCTURED_FIELDS`
    # gains "RFC": {"req": "rfc_informs_req"}, so an RFC-xxxx's `req:` field
    # is an rfc_informs_req edge running child → parent (RFC → the REQ it
    # informs), the exact mirror of the UC case in the build section above.
    # The edge name it cites is the thirteenth EDGE_TYPES entry (§1, same
    # ruling); RFC-0001 is REQ-0003's research artifact and must live inside
    # the auditable chain, not outside it (G12's stated reason).
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(
        tmp_path, "docs/RFC-0001.md",
        _md("RFC-0001", {"req": "REQ-0001", "status": "approved"}, "body text\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges()
    assert [(e.type, e.frm, e.to) for e in got] == [
        ("rfc_informs_req", "RFC-0001", "REQ-0001")
    ]
    assert got[0].line is None  # a field names no line (§1)
    assert got[0].dangling is False  # REQ-0001 is a real node in the tree


# Trace: UC-0002
def test_rfc_req_field_citing_missing_req_keeps_edge_marked_dangling(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §4 via §10 G12 — the RFC `req:` field follows the same
    # keep-and-flag semantics as every structured field (mirror of
    # test_field_citing_missing_req_keeps_edge_marked_dangling above):
    # `req: REQ-9999` with no REQ-9999 node keeps the rfc_informs_req edge,
    # marked dangling and queryable via edges(); build raises nothing. G12:
    # such an RFC surfaces as TR001, never dropped at build.
    _write(
        tmp_path, "docs/RFC-0001.md",
        _md("RFC-0001", {"req": "REQ-9999"}, "body text\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))  # dangling must not raise at build

    got = graph.edges(to="REQ-9999")  # dangling edges are queryable (§4)
    assert [(e.type, e.frm, e.to) for e in got] == [
        ("rfc_informs_req", "RFC-0001", "REQ-9999")
    ]
    assert all(e.dangling is True for e in got)


# Trace: UC-0002
def test_rfc_body_mentioning_req_yields_only_the_structured_edge(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §1's prose-regex exclusion note with §10 G12 ruling 4 —
    # `_PROSE_RE` stays \b(REQ|UC|HLD|DD)-\d{4}\b: the front-matter `req:`
    # field is the declared parent, a prose mention is a reference, not
    # parenthood. An RFC that BOTH declares `req: REQ-0001` AND mentions
    # REQ-0001 in its body must yield exactly ONE rfc_informs_req edge — the
    # structured one (line None). DD and HLD behave differently ON PURPOSE:
    # their bodies yield both a structured and a prose edge for the same
    # pair (G12: "a ruling, not an oversight"), so this pin must never be
    # generalised. Without it, a future regex or legality-filter "fix" would
    # silently add a duplicate edge for every REQ an RFC body mentions.
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(
        tmp_path, "docs/RFC-0001.md",
        _md("RFC-0001", {"req": "REQ-0001"}, "This RFC informs REQ-0001.\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges()
    assert [(e.type, e.frm, e.to) for e in got] == [
        ("rfc_informs_req", "RFC-0001", "REQ-0001")
    ]
    assert got[0].line is None  # the structured edge, never the prose one
    assert got[0].dangling is False


# Trace: UC-0002
def test_explain_rollup_reaches_rfc_last_with_word_rfc_s() -> None:
    # Why: DD-0002 §3 as amended by §10 G12 ruling 3 (2026-12-24) — the
    # roll-up kind order becomes UC, HLD, DD, SPEC, CODE, ROLE, ENTRY, RFC
    # with display word "RFCs"; the owner's reason, verbatim: "Put RFCs at
    # the end. They will be rarely used." The closure is built the way the
    # golden above builds it — the G10 seeded seam, hermetic and exact: a
    # REQ whose IN-closure holds one UC, one ENTRY and one RFC, so the text
    # roll-up must read "reaches 1 UCs, 1 entries, 1 RFCs" — RFC last,
    # AFTER ENTRY, with the pinned word — and the JSON reaches carries the
    # same three kind counts. The existing explain goldens are seeded
    # without RFC nodes, so their closures never reach an RFC and their
    # roll-up lines must not change (verified by the untouched goldens).
    graph = TraceGraph(edges=[
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("entry_supports", "ENTRY-0001", "REQ-0001", None, None),
        Edge("rfc_informs_req", "RFC-0001", "REQ-0001", None, None),
    ])

    text = explain(graph, "REQ-0001")
    rollup = [line for line in text.splitlines() if line.startswith("reaches ")]
    assert rollup == ["reaches 1 UCs, 1 entries, 1 RFCs"]
    # The tail position IS the ruling, so pin it explicitly: ENTRY precedes
    # RFC and RFC is the last word on the line.
    line = rollup[0]
    assert line.index("entries") < line.index("RFCs")
    assert line.endswith("RFCs")

    data = json.loads(explain(graph, "REQ-0001", fmt="json"))
    assert data["reaches"] == {"UC": 1, "ENTRY": 1, "RFC": 1}


# ---- PERSONA edge (DD-0002 §10 OW-19, ruled 2026-12-25; signed off 2026-12-26) ----

# Why: these pins implement the PERSONA half of the v6 amendment recorded in
# DD-0002 §10 (OW-19) — the fourteenth EDGE_TYPES entry `uc_references_persona`
# (pinned in place above, renamed from thirteen), the UC `personas:` structured
# field (list-valued: one edge per id — `_field_targets` already carries
# lists, and HLD-0001 §2.2's UC row makes the field Required and id-valued),
# and §4's keep-and-flag semantics for an unresolved PERSONA id. PERSONA stays
# OUT of `_PROSE_RE` on the RFC precedent (DD-0002 §10): the front-matter
# field is the only source of the edge; a prose mention is a reference, not
# parenthood. All are behavioural reds against today's code — "no PERSONA
# edge emitted" — never collection errors (DD-0001e/DD-0002c discipline).


# Trace: UC-0002
def test_uc_personas_field_yields_uc_references_persona_edge(tmp_path: Path) -> None:
    # Why: DD-0002 §10 (OW-19) — `_STRUCTURED_FIELDS["UC"]` gains
    # "personas": "uc_references_persona", so a UC's `personas:` field is a
    # uc_references_persona edge running child → parent (UC → the PERSONA it
    # references), the exact mirror of the UC `req:` case in the build section
    # above. HLD-0001 §2.2's UC row (v6 amendment, signed off 2026-12-26)
    # makes the field id-valued; PERSONA-0001 is a real node here so the edge
    # cannot hide as a dangling one. TR001's silence for the resolved case is
    # pinned at check level in test_checks.py (instance coverage, HLD §5's
    # `dod.uc.personas` row).
    _write(tmp_path, "docs/PERSONA-0001.md",
           _md("PERSONA-0001", {"name": "Vera"}, "body text\n"))
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {"personas": "[PERSONA-0001]"}, "body text\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges()
    assert [(e.type, e.frm, e.to) for e in got] == [
        ("uc_references_persona", "UC-0001", "PERSONA-0001")
    ]
    assert got[0].line is None  # a field names no line (§1)
    assert got[0].dangling is False  # PERSONA-0001 is a real node in the tree


# Trace: UC-0002
def test_uc_personas_list_yields_one_edge_per_id(tmp_path: Path) -> None:
    # Why: §1's field grammar yields a scalar or a list and `_field_targets`
    # normalizes one edge per id — the v6 amendment makes `personas:` a LIST
    # (HLD-0001 §2.2: "list of PERSONA-xxxx ids"), so this pin proves the
    # list path end to end through the new field: two ids, two edges, sorted
    # by the edges() key, neither dangling. `_field_targets` needs no change
    # (it already carries lists); this test is the regression guard that
    # keeps it that way for the field the amendment makes Required.
    _write(tmp_path, "docs/PERSONA-0001.md",
           _md("PERSONA-0001", {"name": "Vera"}, "body text\n"))
    _write(tmp_path, "docs/PERSONA-0002.md",
           _md("PERSONA-0002", {"name": "Priya"}, "body text\n"))
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {"personas": "[PERSONA-0001, PERSONA-0002]"}, "body text\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    got = graph.edges()
    assert [(e.type, e.frm, e.to) for e in got] == [
        ("uc_references_persona", "UC-0001", "PERSONA-0001"),
        ("uc_references_persona", "UC-0001", "PERSONA-0002"),
    ]
    assert all(e.dangling is False for e in got)


# Trace: UC-0002
def test_uc_personas_field_citing_missing_persona_keeps_edge_marked_dangling(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §4 applies to the personas field like every structured
    # field (mirror of test_field_citing_missing_req_keeps_edge_marked_dangling
    # above): `personas: [PERSONA-9999]` with no PERSONA-9999 node keeps the
    # uc_references_persona edge, marked dangling and queryable via edges();
    # build raises nothing. HLD-0001 §5's `dod.uc.personas` row rides TR001
    # instance coverage (DD-0003 §10 OW-19): such an id surfaces as a
    # dod.trace.dangling FAIL (pinned at check level in test_checks.py),
    # never dropped at build.
    _write(
        tmp_path, "docs/UC-0001.md",
        _md("UC-0001", {"personas": "[PERSONA-9999]"}, "body text\n"),
    )

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))  # dangling must not raise at build

    got = graph.edges(to="PERSONA-9999")  # dangling edges are queryable (§4)
    assert [(e.type, e.frm, e.to) for e in got] == [
        ("uc_references_persona", "UC-0001", "PERSONA-9999")
    ]
    assert all(e.dangling is True for e in got)
