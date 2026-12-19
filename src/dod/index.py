# Trace: UC-0002
"""Index file rendering and sentinel-based sync — DD-0002 §2.

Why: `docs/index.md` is generated, and its format is a public contract
(HLD-0001 §3): a sentinel-wrapped markdown table whose rows are REQ nodes
only, whose cells derive deterministically from the trace graph, and which
`sync_index` rewrites without ever touching text outside the sentinels.
Slice DD-0002i implements the §2 contract — the three signatures the stub
already pinned — under the readings §10's G11 settled (the example row is
illustrative; the normative derivations govern).

The sentinel strings and table frame are private constants below: §2 fixes
them as part of the FILE format, not this module's API (§2 pins no sentinel
API), so the tests hardcode the same strings verbatim. No timestamps
anywhere — two syncs from identical graphs produce identical bytes
(HLD-0001 §9.2: byte-stable output; §5's determinism hook).
"""

from __future__ import annotations

from collections.abc import Iterable

from dod.collection import Workspace
from dod.trace import EDGE_TYPES, TraceGraph

__all__ = ["index_state", "render_table", "sync_index"]

# Trace: DD-0002 §2
# Why verbatim constants: §2's block example pins the two sentinels and the
# table frame as part of the public file format (HLD-0001 §3: a drift here
# is a contract break). Private because §2 pins no sentinel API — the tests
# hold the same strings and read them from the file, never from this module.
_BEGIN = "<!-- dod:index:begin -->"
_END = "<!-- dod:index:end -->"
_HEADER = "| REQ | UCs | Specs | HLDs | DDs | Tests | Collateral |"
_SEPARATOR = "| --- | --- | --- | --- | --- | --- | --- |"

# In plain terms: the em dash that marks an empty cell.
# Why a constant and one glyph: §2 says "a row (dashes)" without fixing the
# glyph, and the format already spends `—` on empty Collateral — G11 settles
# it as one glyph for every empty cell; the hyphen "-" is the rejected
# alternative (a second empty-cell glyph in one table).
_EMPTY = "—"

# Why the bound: §2 collapses a cell holding MORE THAN 6 ids; exactly 6 stay
# fully listed (the boundary test pins both sides, G11).
_MAX_CELL_ENTRIES = 6


# Trace: DD-0002 §2
def _cell(entries: Iterable[str]) -> str:
    """One cell's text: sorted entries joined ", "; more than 6 collapse to
    `first, … (+N)` with N the HIDDEN count; empty → `—`.

    Why the sort lives here: every column derives into a set, so this is the
    single place order and dedupe are fixed — determinism by construction,
    never by caller discipline (HLD-0001 §9.2). Why the collapse applies to
    every column, Tests included: §2 states the rule for cells, and the
    Tests column shares the formatter — one rule, no second collapsing
    style to maintain. (+N) counts the ids HIDDEN after the shown first
    (G11): 7 render `first, … (+6)`; N = total would double-count.
    """
    ordered = sorted(set(entries))
    if not ordered:
        return _EMPTY
    if len(ordered) > _MAX_CELL_ENTRIES:
        return f"{ordered[0]}, … (+{len(ordered) - 1})"
    return ", ".join(ordered)


# Trace: DD-0002 §2
def _req_ids(graph: TraceGraph) -> list[str]:
    """The REQ nodes of *graph*, sorted — the row set (§2: rows are REQ
    nodes only; a dangling target gets no row — §4: it surfaces as a TR001
    finding and `(missing)` in explain, "not as index fiction").

    Why the union of two sources: a BUILT graph's node table holds every
    REQ — including edge-less ones, which still get a dashes row (§2: the
    index shows gaps on purpose) — and `orphans` reads that table through
    the public API. A SEEDED graph (G10) carries no node table, so its REQ
    nodes are exactly the non-dangling targets of legal REQ-targeting
    edges: the dangling flag is the graph's own signal of node existence
    (§4: dangling means the target has no node). Unknown edge types in a
    seeded graph name no kind pair, so they add no row.
    """
    reqs = set(graph.orphans("REQ"))
    for edge in graph.edges():
        pair = EDGE_TYPES.get(edge.type)
        if pair is not None and pair[1] == "REQ" and not edge.dangling:
            reqs.add(edge.to)
    return sorted(reqs)


# Trace: DD-0002 §2
def _row_cells(graph: TraceGraph, req_id: str) -> list[str]:
    """The six content cells for *req_id*, in §2's column order after REQ.

    Why these five queries: §2's derivations paragraph is the only
    step-by-step normative statement (G11: the example row is illustrative),
    so each column is exactly one named derivation — UCs/HLDs/DDs from the
    edges INTO the REQ, DDs extended by dd_details_hld from the row's OWN
    HLDs (not every dd_details_hld in the graph), Specs from
    spec_implements_uc targeting the row's OWN UCs (membership is the
    filter, node existence alone is not), Tests from the citing files of
    test_covers_uc/test_covers_dd targeting the row's UCs-or-DDs. Sets
    dedupe (one Tests entry per file, however many targets it covers) and
    _cell sorts, so no storage order leaks. Collateral is `—` until DD-0005
    collects collateral (§2) — present, all dashes, no collection this slice.
    """
    ucs = {e.frm for e in graph.edges(type="uc_covers_req", to=req_id)}
    hlds = {e.frm for e in graph.edges(type="hld_fulfills_req", to=req_id)}
    dds = {e.frm for e in graph.edges(type="dd_fulfills_req", to=req_id)}
    dds |= {e.frm for e in graph.edges(type="dd_details_hld") if e.to in hlds}
    specs = {e.frm for e in graph.edges(type="spec_implements_uc") if e.to in ucs}
    tested = ucs | dds
    test_edges = graph.edges(type="test_covers_uc") + graph.edges(type="test_covers_dd")
    # Why pass-through: §2 requires repo-root-relative paths, and the
    # contract's data is root-relative already — seeded edges carry
    # pre-relativized paths (test_trace.py precedent: Edge.file values need
    # not exist on disk; the citing file is edge.frm, §1), and render_table's
    # pinned §2 signature receives no Workspace, so there is no root to
    # re-anchor against: whatever the edge carries is what the cell shows.
    tests = {e.frm for e in test_edges if e.to in tested}
    return [
        _cell(ucs),
        _cell(specs),
        _cell(hlds),
        _cell(dds),
        _cell(tests),
        _EMPTY,  # Collateral: `—` until DD-0005 collects collateral (§2)
    ]


# Trace: DD-0002 §2
def render_table(graph: TraceGraph) -> str:
    """The index table body: §2's header and separator, then one row per
    REQ node, sorted by REQ id (§2).

    Why no sentinels: §2's block example wraps the table in the two sentinel
    lines, but the sentinels belong to the FILE format sync_index manages —
    keeping them out of the body means "replace content between sentinels"
    can never nest them. Every ordering in the output is a sort's (rows by
    REQ id, cells sorted), never the graph's storage order (§2,
    HLD-0001 §9.2); an edge-less graph still renders header + separator.
    """
    lines = [_HEADER, _SEPARATOR]
    for req_id in _req_ids(graph):
        lines.append(f"| {req_id} | {' | '.join(_row_cells(graph, req_id))} |")
    return "\n".join(lines)


# Trace: DD-0002 §2
def sync_index(ws: Workspace, graph: TraceGraph) -> bool:
    """Replace between sentinels; append the block if absent. Return
    whether the file changed. Never touches text outside the sentinels.

    Why the branches: §2 pins the file contract — paired sentinels →
    replace the region between them; a file without sentinels → append the
    block (existing bytes kept); no file → create one holding the block —
    and the return value is §5's idempotence hook: a second call on a
    current file must report False and leave the bytes unchanged, so an
    already-current region is compared, not rewritten. An UNPAIRED block is
    left byte-untouched and reported unchanged: §2 keeps repair out of this
    module (rewriting the region is DD-0003 §4 `--fix` territory), so
    sync_index neither compounds a broken block nor pretends to fix one.
    """
    table = render_table(graph)
    block = f"{_BEGIN}\n{table}\n{_END}\n"
    index_path = ws.docs_dir / "index.md"
    if not index_path.exists():
        # Why mkdir: docs_dir is the contract's home for the index (G7),
        # but a freshly populated root may not hold it yet — creating the
        # file must not depend on the docs directory already existing.
        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_path.write_text(block, encoding="utf-8")
        return True
    text = index_path.read_text(encoding="utf-8")
    begin = text.find(_BEGIN)
    end = text.find(_END)
    if begin != -1 and end != -1 and begin < end:
        # Why the slice: everything outside the two sentinels — the hostile
        # surrounding text of §5's hook — is copied verbatim; only the
        # region between them is replaced, and only written when it differs.
        new_text = (
            text[:begin] + _BEGIN + "\n" + table + "\n" + _END + text[end + len(_END):]
        )
        if new_text == text:
            return False  # already current: the §5 idempotence hook
        index_path.write_text(new_text, encoding="utf-8")
        return True
    if begin == -1 and end == -1:
        if text and not text.endswith("\n"):
            # Why: keep the appended block off the file's last line so the
            # begin sentinel starts a line of its own (§2's block shape).
            text += "\n"
        index_path.write_text(text + block, encoding="utf-8")
        return True
    return False  # unpaired: left untouched (repair is DD-0003's --fix)


# Trace: DD-0002 §2
def index_state(ws: Workspace) -> str:
    """'ok' | 'unpaired' | 'absent' — the sentinel-detection primitive.

    Why a bare string and nothing else: §4's ownership split (G3) keeps
    Finding formatting out of this module — DD-0003's check_index turns
    these three states into IX001/IX002/IX003 findings — and sync_index
    never repairs an unpaired block (rewriting it is DD-0003 §4 `--fix`
    territory). Detection reads the SENTINELS only, never the table's
    content: a paired block with a stale interior is still 'ok' (§2 pins
    no content check here). No file, or a file with no sentinels →
    'absent'; begin without end → 'unpaired'.
    """
    index_path = ws.docs_dir / "index.md"
    if not index_path.exists():
        return "absent"
    text = index_path.read_text(encoding="utf-8")
    begin = text.find(_BEGIN)
    end = text.find(_END)
    if begin == -1 and end == -1:
        return "absent"
    if begin != -1 and end != -1 and begin < end:
        return "ok"
    return "unpaired"
