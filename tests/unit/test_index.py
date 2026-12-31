# Trace: UC-0002
"""Failing tests for the index renderer and sync — DD-0002 §2, §4, §5.

Why: `docs/index.md` is generated and its format is a public contract
(HLD-0001 §3). DD-0002 §2 pins that contract: the sentinel-wrapped table
(`<!-- dod:index:begin -->` / `<!-- dod:index:end -->`), the header row, the
separator, rows = REQ nodes only (a dangling target gets no row — §4: it
surfaces as a TR001 finding, "not as index fiction"), the five column
derivations, the collapse rule for >6 ids, the repo-root-relative Tests
column, and the `—` Collateral column until DD-0005 collects collateral.
§5's hooks govern this file: golden before/after, sentinel preservation with
hostile surrounding text, idempotence of `sync_index`. §4's ownership split
(G3) keeps `index_state` a bare detection primitive — the IX001/IX002/IX003
Finding texts belong to DD-0003, so these tests pin only 'ok'/'unpaired'/
'absent' and never Finding formatting.

Red-state note: `dod.collection.Workspace`'s stub constructor raises
NotImplementedError, so the ws-based tests go red in fixture setup — that is
the accepted behavioural red (DD-0001e precedent: red is behavioural, never a
collection error). The seeded-graph tests bypass Workspace entirely (the G10
seam) and go red inside the `dod.index` stub bodies. The real Workspace is
used throughout; it is never faked or subclassed. GREEN arrives with slice
DD-0002i.
"""

from __future__ import annotations

import re
from pathlib import Path

from dod.collection import Workspace
from dod.index import index_state, render_table, sync_index
from dod.trace import Edge, TraceGraph

# Why verbatim constants: §2 pins the two sentinel strings as part of the
# public file format, so every sync test hardcodes them exactly (the module
# under test deliberately exposes no sentinel API — §2 does not pin one).
_BEGIN = "<!-- dod:index:begin -->"
_END = "<!-- dod:index:end -->"

# The two table-frame lines §2's example block fixes verbatim. Held once so
# the golden and the structural tests pin the SAME strings (HLD-0001 §3: the
# format is a public contract — a drift here is a contract break).
_HEADER = "| REQ | UCs | Specs | HLDs | DDs | Tests | Collateral |"
_SEPARATOR = "| --- | --- | --- | --- | --- | --- | --- |"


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


def _row(table: str, req_id: str) -> list[str]:
    """Return *req_id*'s row as stripped cells, in column order.

    Why: §2 fixes the row FRAME (`| id | cell | … |`, one space padding) but
    not every cell's content, so column assertions read cells by position
    instead of re-pinning the whole frame per test. Column order is the §2
    header order: REQ, UCs, Specs, HLDs, DDs, Tests, Collateral.
    """
    for line in table.splitlines():
        if line.startswith(f"| {req_id} |"):
            return [cell.strip() for cell in line.strip().strip("|").split("|")]
    raise AssertionError(f"no row for {req_id} in rendered table:\n{table}")


def _index_block(table: str) -> str:
    """Wrap a rendered *table* in the §2 sentinel block, as the file holds it.

    Why: sync_index's contract is about the FILE ("replace between sentinels;
    append the block if absent"), so the ws tests need the expected file
    bytes expressed once, from the same §2 strings the golden pins.
    """
    return f"{_BEGIN}\n{table}\n{_END}\n"


# ---- render_table: the golden ----


def _golden_edges() -> list[Edge]:
    """Seeded edges for the golden test, deliberately OUT of display order:
    render_table must sort rows by REQ id and cells within them, and a
    shuffled seed proves it (the G10 seam takes edges as given).

    Why: every edge is a legal table pair, and both REQs carry every column,
    so the golden exercises all five derivations (§2) plus the Collateral
    `—` without touching any cell-semantics §2 leaves unstated. The file
    paths are the contract data (test_trace.py precedent: seeded Edge.file
    values need not exist on disk) and are repo-root-relative as §2 requires.
    """
    return [
        Edge("test_covers_dd", "tests/unit/test_second.py", "DD-0003", None, None),
        Edge("uc_covers_req", "UC-0003", "REQ-0001", None, None),
        Edge("dd_details_hld", "DD-0002", "HLD-0001", None, None),
        Edge("hld_fulfills_req", "HLD-0001", "REQ-0001", None, None),
        Edge("spec_implements_uc", "SPEC-UC-0002", "UC-0002", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("spec_implements_uc", "SPEC-UC-0001", "UC-0001", None, None),
        Edge("test_covers_uc", "tests/unit/test_a.py", "UC-0001", None, None),
        Edge("test_covers_dd", "tests/unit/test_b.py", "DD-0001", None, None),
        Edge("dd_fulfills_req", "DD-0001", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0002", "REQ-0002", None, None),
        Edge("hld_fulfills_req", "HLD-0002", "REQ-0002", None, None),
        Edge("dd_fulfills_req", "DD-0003", "REQ-0002", None, None),
        Edge("spec_implements_uc", "SPEC-UC-0003", "UC-0003", None, None),
        Edge("test_covers_uc", "tests/unit/test_second.py", "UC-0002", None, None),
    ]


# §2 fixes the golden's CONTENTS but not its line layout, so this golden IS
# the layout contract for the slice-i implementer — every line derives from
# §2's rules, commented at the derivation site:
#
#   sentinels        §2's block example pins them verbatim; render_table
#                    returns the table body and sync_index owns the block,
#                    so "replace between sentinels" can never nest them.
#   header row       §2 verbatim: `| REQ | UCs | Specs | HLDs | DDs | Tests
#                    | Collateral |`.
#   separator        §2 verbatim: seven `---` cells.
#   row order        §2: "rows sorted by REQ id" — REQ-0001 precedes
#                    REQ-0002 in the output; the seed interleaves the two
#                    REQs' edges, so the output order is the sort's, never
#                    the seed's.
#   REQ-0001 cells   UCs = frm of uc_covers_req into the REQ: UC-0001,
#                    UC-0003, sorted comma-separated (§2 rule). Specs = SPEC
#                    ids whose spec_implements_uc target sits in the UCs
#                    column: SPEC-UC-0001 (→UC-0001), SPEC-UC-0003
#                    (→UC-0003). HLDs = frm of hld_fulfills_req: HLD-0001.
#                    DDs = frm of dd_fulfills_req (DD-0001) PLUS frm of
#                    dd_details_hld from the HLDs column (DD-0002 →
#                    HLD-0001), sorted. Tests = citing files of
#                    test_covers_uc/test_covers_dd whose target is in the UCs
#                    or DDs column, repo-root-relative: tests/unit/test_a.py
#                    (→UC-0001), tests/unit/test_b.py (→DD-0001).
#   REQ-0002 cells   same derivations over its own edges; test_second.py
#                    covers both UC-0002 and DD-0003 but appears ONCE — the
#                    Tests cell groups the citing files, one entry per file.
#   Collateral       `—` in every row: §2 — "until DD-0005 collects
#                    collateral".
#
# Ambiguity note (§2's example vs its rules): the example row shows
# "UC-0001.feature" in the Specs column and a bare "test_gate.py" in Tests,
# while the normative rule text says "SPEC ids" and "file paths relative to
# repo root". The example's own "…" is inconsistent with the collapse rule
# too, so the example is illustrative shorthand; the derivations paragraph —
# the only step-by-step normative text — wins, and this golden pins it.
_GOLDEN_TABLE = "\n".join([
    _HEADER,
    _SEPARATOR,
    "| REQ-0001 | UC-0001, UC-0003 | SPEC-UC-0001, SPEC-UC-0003 | HLD-0001 "
    "| DD-0001, DD-0002 | tests/unit/test_a.py, tests/unit/test_b.py | — |",
    "| REQ-0002 | UC-0002 | SPEC-UC-0002 | HLD-0002 | DD-0003 "
    "| tests/unit/test_second.py | — |",
])


# Trace: UC-0002
def test_render_table_golden_layout() -> None:
    # Why: DD-0002 §2's golden (DD-0002f inventory) — the whole file body in
    # one equality: header + separator verbatim, rows sorted by REQ id, cells
    # sorted comma-separated, Collateral `—` in every row. The fixture is
    # seeded (hermetic, G10) with the seed out of display order, so every
    # ordering the golden pins is the sort's, not the fixture's. Red inside
    # the render_table stub body (no Workspace involved).
    assert render_table(TraceGraph(edges=_golden_edges())) == _GOLDEN_TABLE


# Trace: UC-0002
def test_render_table_cells_list_ids_sorted_comma_separated() -> None:
    # Why: §2's rule in isolation — "cells list ids sorted, comma-separated"
    # — seeded deliberately reversed so the sort is what the test observes:
    # the UCs cell must come back UC-0001, UC-0002, UC-0003 even though the
    # seed lists them UC-0003, UC-0001, UC-0002, and likewise for the HLDs
    # and DDs cells. One REQ, one row: the assertion is about cell content,
    # not layout (the golden above pins layout).
    graph = TraceGraph(edges=[
        Edge("uc_covers_req", "UC-0003", "REQ-0001", None, None),
        Edge("hld_fulfills_req", "HLD-0002", "REQ-0001", None, None),
        Edge("dd_fulfills_req", "DD-0002", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("dd_fulfills_req", "DD-0001", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0002", "REQ-0001", None, None),
        Edge("hld_fulfills_req", "HLD-0001", "REQ-0001", None, None),
    ])

    cells = _row(render_table(graph), "REQ-0001")
    assert cells[1] == "UC-0001, UC-0002, UC-0003"  # UCs column
    assert cells[3] == "HLD-0001, HLD-0002"  # HLDs column
    assert cells[4] == "DD-0001, DD-0002"  # DDs column


# Trace: UC-0002
def test_render_table_req_with_no_edges_gets_a_dashes_row(tmp_path: Path) -> None:
    # Why: §2 — "a REQ with no edges still gets a row (dashes) — the index
    # shows gaps on purpose". This is the one test a seeded graph CANNOT
    # express: seeding supplies edges, and rows come from REQ nodes, so the
    # edge-less REQ node needs the real build over the real Workspace (G10
    # seam limitation). UC-0006 S4 + UC-0002 S3 are the evidenced scenarios
    # behind DD-0002 §5's "retrofit gaps visible" anchor: untraceable things
    # are flagged and shown, never hidden — the dashes row is the index's
    # version of that. Red in Workspace(tmp_path) setup (stub constructor).
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, "docs/REQ-0002.md", _md("REQ-0002", {}, "body text\n"))
    _write(tmp_path, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body\n"))

    graph = TraceGraph()
    graph.build(Workspace(tmp_path))
    table = render_table(graph)

    # The gap is SHOWN: REQ-0002's row exists with every cell `—` (§2's
    # dashes row, frame spacing per §2's example row).
    assert "| REQ-0002 | — | — | — | — | — | — |" in table
    # The connected REQ's row exists and names its UC; §2 pins no other
    # cell's content for a partial row, so the test stops there.
    assert "UC-0001" in _row(table, "REQ-0001")[1]


# Trace: UC-0002
def test_render_table_more_than_six_ids_collapse_to_first_ellipsis_plus_n() -> None:
    # Why: §2 — "more than 6 ids collapse to `first, … (+N)`". The ellipsis
    # is the single character `…` (U+2026), pinned verbatim; (+N) counts the
    # HIDDEN ids (7 ids shown as first + 6 hidden). The seed is out of order,
    # so "first" is the sorted-first id, not the seed-first one. The second
    # graph pins the boundary from the other side: §2 says MORE THAN 6
    # collapse, so exactly 6 must NOT (all six listed). Red in the stub body.
    seven = TraceGraph(edges=[
        Edge("uc_covers_req", f"UC-{n:04d}", "REQ-0001", None, None)
        for n in (3, 7, 1, 5, 2, 6, 4)
    ])
    table = render_table(seven)
    assert _row(table, "REQ-0001")[1] == "UC-0001, … (+6)"
    assert "UC-0002" not in table  # hidden ids are collapsed away, not listed

    six = TraceGraph(edges=[
        Edge("uc_covers_req", f"UC-{n:04d}", "REQ-0001", None, None)
        for n in (2, 4, 6, 1, 5, 3)
    ])
    assert _row(render_table(six), "REQ-0001")[1] == "UC-0001, UC-0002, UC-0003, UC-0004, UC-0005, UC-0006"


# Trace: UC-0002
def test_render_table_uc_and_hld_columns_come_from_edges_into_the_req() -> None:
    # Why: §2's derivation, step by step — UCs = frm of uc_covers_req edges
    # INTO the REQ; HLDs = frm of hld_fulfills_req edges into it. Both
    # columns are seeded for ONE req and for another, so the test proves the
    # edges are attributed per-REQ, not pooled. Red in the stub body.
    graph = TraceGraph(edges=[
        Edge("hld_fulfills_req", "HLD-0002", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0002", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("hld_fulfills_req", "HLD-0001", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0009", "REQ-0002", None, None),  # other REQ
    ])

    cells = _row(render_table(graph), "REQ-0001")
    assert cells[1] == "UC-0001, UC-0002"  # UCs column
    assert cells[3] == "HLD-0001, HLD-0002"  # HLDs column
    assert _row(render_table(graph), "REQ-0002")[1] == "UC-0009"  # per-REQ


# Trace: UC-0002
def test_render_table_dd_column_is_dd_fulfills_req_plus_details_of_the_hlds() -> None:
    # Why: §2 — DDs = frm of dd_fulfills_req edges into the REQ PLUS frm of
    # dd_details_hld edges FROM the HLDs column. The third DD details
    # HLD-9999, which is NOT in REQ-0001's HLDs column, so DD-0003 must NOT
    # appear: the second step is restricted to the HLDs column's HLDs, not
    # every dd_details_hld edge in the graph. Red in the stub body.
    graph = TraceGraph(edges=[
        Edge("dd_details_hld", "DD-0002", "HLD-0001", None, None),
        Edge("dd_fulfills_req", "DD-0001", "REQ-0001", None, None),
        Edge("dd_details_hld", "DD-0003", "HLD-9999", None, None, dangling=True),
        Edge("hld_fulfills_req", "HLD-0001", "REQ-0001", None, None),
    ])

    assert _row(render_table(graph), "REQ-0001")[4] == "DD-0001, DD-0002"


# Trace: UC-0002
def test_render_table_specs_column_is_specs_targeting_the_ucs_column() -> None:
    # Why: §2 — Specs = SPEC ids whose spec_implements_uc target is in the
    # UCs column. SPEC-UC-0003 targets UC-9999, a real node (it covers
    # REQ-0002) but NOT in REQ-0001's UCs column, so it belongs to no row
    # here: membership in the UCs column is the filter, node existence
    # alone is not. Red in the stub body.
    graph = TraceGraph(edges=[
        Edge("spec_implements_uc", "SPEC-UC-0002", "UC-0002", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("spec_implements_uc", "SPEC-UC-0001", "UC-0001", None, None),
        Edge("uc_covers_req", "UC-0002", "REQ-0001", None, None),
        Edge("spec_implements_uc", "SPEC-UC-0003", "UC-9999", None, None),
        Edge("uc_covers_req", "UC-9999", "REQ-0002", None, None),
    ])

    cells = _row(render_table(graph), "REQ-0001")
    assert cells[2] == "SPEC-UC-0001, SPEC-UC-0002"  # Specs column


# Trace: UC-0002
def test_render_table_tests_column_is_citing_files_relative_to_repo_root() -> None:
    # Why: §2 — Tests = citing files of test_covers_uc/test_covers_dd edges
    # whose target is in the UCs or DDs column, "repo-root-relative". The
    # seeded Edge.file paths are the contract data (test_trace.py precedent:
    # they need not exist on disk) and are already root-relative; the cell
    # lists them sorted, comma-separated. The two decoys pin the column's
    # boundary: a citing file for UC-9998/DD-9999 (targets real nodes, but
    # in NO column of REQ-0001) is excluded, and a code_implements_dd edge
    # from a non-tests file is not a "test" at all (§1 typing). Red in the
    # stub body.
    graph = TraceGraph(edges=[
        Edge("test_covers_uc", "tests/unit/test_one.py", "UC-0001", None, None),
        Edge("test_covers_dd", "tests/unit/test_outsider.py", "DD-9999", None, None),
        Edge("dd_fulfills_req", "DD-0001", "REQ-0001", None, None),
        Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None),
        Edge("test_covers_uc", "tests/unit/test_excluded.py", "UC-9998", None, None),
        Edge("uc_covers_req", "UC-9998", "REQ-0002", None, None),
        Edge("dd_fulfills_req", "DD-9999", "REQ-0002", None, None),
        Edge("code_implements_dd", "src/dod/trace.py", "DD-0001", None, None),
    ])

    assert _row(render_table(graph), "REQ-0001")[5] == "tests/unit/test_one.py"


# Trace: UC-0002
def test_render_table_dangling_target_gets_no_row() -> None:
    # Why: §2 with §4 — "rows are REQ nodes only: a dangling target gets no
    # row — it surfaces as a TR001 finding and as `(missing)` in explain, not
    # as index fiction" (G9: a row for it would fabricate a node the graph
    # does not have). UC-0001's edge into REQ-9999 is seeded dangling (the
    # G10 seam takes edges as given); REQ-9999 must be absent from the
    # output while the real REQ-0001 row is present. Red in the stub body.
    graph = TraceGraph(edges=[
        Edge("uc_covers_req", "UC-0001", "REQ-9999", None, None, dangling=True),
        Edge("uc_covers_req", "UC-0002", "REQ-0001", None, None),
    ])

    table = render_table(graph)
    assert "REQ-9999" not in table  # no index fiction for a missing node
    assert "REQ-0001" in table  # the real node's row is there


# ---- sync_index (ws-based; red in Workspace setup, DD-0001e precedent) ----


# Trace: UC-0002
def test_sync_index_replaces_only_between_sentinels_hostile_text_survives(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §5's hook — "sentinel preservation with hostile
    # surrounding text" — and §2's "never touches text outside the
    # sentinels". The fixture buries a stale table between the sentinels and
    # surrounds it with hand-written text that must survive byte-identical;
    # after the sync, the inside is the new table and the outside is
    # untouched (diff pin). Red in Workspace(tmp_path) setup (stub).
    hostile_before = "# Hand-written notes\n\nDo NOT touch this text — it predates the index.\n\n"
    hostile_after = "\n## Appendix\n\nHand-written; must survive byte-identical.\n"
    stale = _BEGIN + "\n| REQ-0000 | stale | stale | stale | stale | stale | stale |\n" + _END
    index_path = _write(
        tmp_path, "docs/index.md", hostile_before + stale + hostile_after
    )
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    graph = TraceGraph(edges=[Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None)])

    assert sync_index(Workspace(tmp_path), graph) is True  # the file did change

    after = index_path.read_text(encoding="utf-8")
    assert after.startswith(hostile_before)  # before-block: byte-identical
    assert after.endswith(hostile_after)  # after-block: byte-identical
    inner = after.split(_BEGIN, 1)[1].split(_END, 1)[0]
    assert "stale" not in inner  # the old table is gone...
    assert "REQ-0001" in inner  # ...replaced by the fresh table


# Trace: UC-0002
def test_sync_index_appends_the_block_when_absent_and_creates_a_missing_file(
    tmp_path: Path,
) -> None:
    # Why: §2 — "append the block if absent", and DD-0002f: the file "may
    # not exist → created". Two halves in one test because they are one
    # contract: a file WITHOUT sentinels gets the block appended (its
    # existing content preserved), and a file that does not exist is created
    # holding the block. Red in Workspace(tmp_path) setup (stub).
    notes = "# Notes\n\nExisting content, no sentinels anywhere.\n"
    index_path = _write(tmp_path, "docs/index.md", notes)
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    graph = TraceGraph(edges=[Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None)])

    assert sync_index(Workspace(tmp_path), graph) is True
    appended = index_path.read_text(encoding="utf-8")
    assert notes in appended  # the original content survives
    assert appended.index(_BEGIN) > appended.index("Existing content")  # appended, not prepended
    assert _END in appended

    # Second half: the same sync over a root with NO index file creates it.
    other = tmp_path / "fresh"
    _write(other, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    fresh_index = other / "docs" / "index.md"
    assert not fresh_index.exists()
    assert sync_index(Workspace(other), graph) is True
    created = fresh_index.read_text(encoding="utf-8")
    assert _BEGIN in created and _END in created  # created, holding the block
    assert "REQ-0001" in created  # the graph's table made it in


# Trace: UC-0002
def test_sync_index_returns_true_when_changed_false_when_current_idempotent(
    tmp_path: Path,
) -> None:
    # Why: DD-0002 §5's hook — "idempotence of sync_index" — and §2's return
    # contract: True when the file changed, False when already current. The
    # second call on a synced file must report False AND leave the bytes
    # unchanged (a rewrite that differs by a byte would still be a change).
    # Red in Workspace(tmp_path) setup (stub).
    _write(tmp_path, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    graph = TraceGraph(edges=[Edge("uc_covers_req", "UC-0001", "REQ-0001", None, None)])
    ws = Workspace(tmp_path)

    assert sync_index(ws, graph) is True  # first call: file was absent/stale
    index_path = ws.docs_dir / "index.md"
    after_first = index_path.read_bytes()
    assert sync_index(ws, graph) is False  # already current: no change
    assert index_path.read_bytes() == after_first  # bytes unchanged


# Trace: UC-0002
def test_sync_index_is_deterministic_two_syncs_two_identical_trees(
    tmp_path: Path,
) -> None:
    # Why: DD-0002f — "two syncs from identical graphs produce identical
    # bytes; no timestamps in output". Two identically populated trees (one
    # per root, same files) must yield byte-identical index files, and the
    # table must carry no date/time shape (an ISO-date regex stands in: §2
    # pins no timestamp anywhere in the format). Red in Workspace setup.
    # Trace: UC-0002
    def populate(root: Path) -> None:
        _write(root, "docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
        _write(root, "docs/UC-0001.md", _md("UC-0001", {"req": "REQ-0001"}, "body\n"))

    populate(tmp_path / "root-a")
    populate(tmp_path / "root-b")

    bytes_a = _synced_bytes(tmp_path / "root-a")
    bytes_b = _synced_bytes(tmp_path / "root-b")
    assert bytes_a == bytes_b  # identical trees -> identical bytes
    # In plain terms: the pattern matches a date like 2026-12-19; finding
    # none proves no timestamp shape leaked into the synced bytes.
    assert not re.search(rb"\d{4}-\d{2}-\d{2}", bytes_a)


def _synced_bytes(root: Path) -> bytes:
    """Sync a populated *root* and return the index file's bytes.

    Why: the determinism test syncs two trees with the same three steps;
    factoring them keeps the test's assertions about the RESULT, and the
    helper builds the graph from the tree itself (nothing seeded by hand),
    so identical trees can only produce identical bytes.
    """
    ws = Workspace(root)
    graph = TraceGraph()
    graph.build(ws)
    assert sync_index(ws, graph) is True
    return (ws.docs_dir / "index.md").read_bytes()


# ---- index_state (ws-based; detection primitive only — G3 split) ----


# Trace: UC-0002
def test_index_state_paired_sentinels_is_ok(tmp_path: Path) -> None:
    # Why: §2's index_state contract — paired sentinels → 'ok'. The block's
    # interior is deliberately stale: detection reads the SENTINELS, not the
    # table (§2 pins no content check here; IX001/2/3 formatting is
    # DD-0003's, G3). Red in Workspace(tmp_path) setup (stub).
    _write(
        tmp_path, "docs/index.md",
        _index_block("| stale | stale | stale | stale | stale | stale | stale |"),
    )
    assert index_state(Workspace(tmp_path)) == "ok"


# Trace: UC-0002
def test_index_state_begin_without_end_is_unpaired(tmp_path: Path) -> None:
    # Why: §2 — begin without end → 'unpaired' (the IX001 detection input;
    # DD-0003 owns the finding text, G3). Red in Workspace setup (stub).
    _write(tmp_path, "docs/index.md", _BEGIN + "\n| partial | table |\n")
    assert index_state(Workspace(tmp_path)) == "unpaired"


# Trace: UC-0002
def test_index_state_no_file_and_no_sentinels_are_both_absent(tmp_path: Path) -> None:
    # Why: §2 — "no file / no sentinels → absent" (the IX002 detection
    # input). Both halves in one test: the state depends only on the file's
    # existence and sentinel pairing. Red in Workspace setup (stub).
    assert index_state(Workspace(tmp_path)) == "absent"  # no file at all
    _write(tmp_path, "docs/index.md", "# Just notes\n\nNo sentinels here.\n")
    assert index_state(Workspace(tmp_path)) == "absent"  # file, no sentinels
