# Trace: UC-0002
"""Trace graph and `dod trace` rendering — DD-0002 §1, §3, §4.

Why: every M3 command (trace, index, check) consumes one TraceGraph built
from the repository's artifacts, spec headers, and injected Trace sources.
This module is the STUB that lets the DD-0002c/d/e red tests fail for
behaviour reasons (NotImplementedError) instead of at import — DD-0001e's
precedent: "never at import/collection". The zero-logic declarations (the
EDGE_TYPES table, the TraceSource Protocol, the Edge dataclass, the two
module-local error classes) are REAL because the tests pin them as data
(DD-0002 §1, §10 G9); only behaviour is stubbed. Slice DD-0002h replaces
every stub body with the §1/§3 contract; the signatures are already pinned
there.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from dod.collection import Workspace
from dod.errors import DodError

__all__ = [
    "EDGE_TYPES",
    "Edge",
    "TraceBuildError",
    "TraceGraph",
    "TraceNotFound",
    "TraceSource",
    "explain",
]

# Why: the table exists so edge names never change later (DD-0002 §1), and
# the direction convention is child -> parent (G1: `uc_covers_req` runs from
# the UC to the REQ it covers). Copied exactly from docs/DD-0002.md §1.
# ROLE/ENTRY are public surface only in this slice: M3 collects no role
# manifests or collateral packs (DD-0005 owns collateral; roles deferred).
EDGE_TYPES: dict[str, tuple[str, str]] = {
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


class TraceSource(Protocol):
    """One source of Trace-comment citations (DD-0002 §1, gap G2).

    Why a Protocol: DD-0003 §2's `CodeIndex` satisfies this structurally via
    its `traces` attribute, so M3 never imports M4's code scanner and
    `dod trace` works without touching source files when those edges are not
    requested (§1).
    """

    traces: dict[str, list[tuple[Path, int]]]  # cited id -> [(file, line)]


@dataclass(frozen=True)
class Edge:
    """One directed edge (DD-0002 §1, §10 G9).

    `file`/`line` name where the citation lives — the source artifact's path
    for field/prose edges, the citing code file for TraceSource edges — so
    findings can point at it (HLD-0001 §9.2 rule 3). `dangling` is True when
    `to` has no node: kept, never dropped (§4). Frozen so edges are
    comparable values and `edges()` has a total sort order (G9).
    """

    type: str
    frm: str
    to: str
    file: Path | None
    line: int | None
    dangling: bool = False


class TraceBuildError(DodError):
    """Build-time graph defect: a duplicate node id (DD-0002 §1, §4).

    Why module-local (G6): `errors.py` is DD-0001-owned during the
    verification window and gains no classes; `FrontMatterError` in
    `front_matter.py` is the precedent.
    """


class TraceNotFound(DodError):
    """`explain` on an id the graph does not hold (DD-0002 §3)."""


class TraceGraph:
    """Nodes from the DD-0001 loader, edges from fields and prose (§1).

    Stub: every behavioural body raises NotImplementedError until slice
    DD-0002h lands the §1/§3 contract. Why stubbed rather than absent: an
    import error would interrupt pytest for the whole suite, hiding the
    green tests behind a collection error (DD-0002.plan constraint).
    `__init__` is real even in the stub: zero-logic edge storage (G10),
    same category as the EDGE_TYPES table — cycle tests must be able to
    seed edges before slice h lands.
    """

    def __init__(self, edges: Iterable[Edge] = ()) -> None:
        # Why verbatim: the seam takes edges as given — legality filtering
        # is build()'s job (§1), and §5's cycle hook needs pairs the table
        # would reject (G10, DD-0002 §10).
        self._edges: list[Edge] = list(edges)

    def build(self, ws: Workspace, trace_sources: Iterable[TraceSource] = ()) -> None:
        raise NotImplementedError("DD-0002h: TraceGraph.build (DD-0002 §1)")

    @property
    def self_edges(self) -> list[tuple[Path, int, str]]:
        raise NotImplementedError("DD-0002h: TraceGraph.self_edges (DD-0002 §1)")

    def edges(
        self,
        *,
        type: str | None = None,
        frm: str | None = None,
        to: str | None = None,
    ) -> list[Edge]:
        raise NotImplementedError("DD-0002h: TraceGraph.edges (DD-0002 §1)")

    def reachable(
        self, node: str, *, direction: str, types: set[str] | None = None
    ) -> set[str]:
        raise NotImplementedError("DD-0002h: TraceGraph.reachable (DD-0002 §1)")

    def orphans(self, kind: str) -> set[str]:
        raise NotImplementedError("DD-0002h: TraceGraph.orphans (DD-0002 §1)")


def explain(graph: TraceGraph, node_id: str, *, fmt: str = "text") -> str:
    raise NotImplementedError("DD-0002h: explain (DD-0002 §3)")
