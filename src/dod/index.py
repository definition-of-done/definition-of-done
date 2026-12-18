# Trace: UC-0002
"""Index file rendering and sentinel-based sync — DD-0002 §2.

Why: `docs/index.md` is generated, and its format is a public contract
(HLD-0001 §3): a sentinel-wrapped markdown table whose rows are REQ nodes
only, whose cells derive deterministically from the trace graph, and which
`sync_index` rewrites without ever touching text outside the sentinels.
This module is the STUB that lets the DD-0002f red tests fail for behaviour
reasons (NotImplementedError) instead of at import — DD-0001e's precedent:
"never at import/collection". Slice DD-0002i replaces every stub body with
the §2 contract; the three signatures are already pinned there.

No sentinel constants live here: the §2-pinned sentinel strings are part of
the file format, not this module's API, and the tests hardcode them verbatim
(§2: do not create API §2 does not pin).
"""

from __future__ import annotations

from dod.collection import Workspace
from dod.trace import TraceGraph

__all__ = ["index_state", "render_table", "sync_index"]


def render_table(graph: TraceGraph) -> str:
    # Why: rows sorted by REQ id (§2). Returns the table body only — the
    # sentinels belong to the file format sync_index manages, so "replace
    # content between sentinels" can never nest them (§2's block example).
    raise NotImplementedError("DD-0002i: render_table (DD-0002 §2)")


def sync_index(ws: Workspace, graph: TraceGraph) -> bool:
    """Replace between sentinels; append the block if absent. Return
    whether the file changed. Never touches text outside the sentinels."""
    # Why the return value: idempotence is the §5 test hook — a second call
    # on a current file must report False and leave the bytes unchanged.
    raise NotImplementedError("DD-0002i: sync_index (DD-0002 §2)")


def index_state(ws: Workspace) -> str:
    """'ok' | 'unpaired' | 'absent' — the sentinel-detection primitive.

    DD-0003's check_index formats IX001/IX002/IX003 findings from it (the
    §4 ownership split, G3); sync_index itself never repairs an unpaired
    block — rewriting it is DD-0003 §4 `--fix` territory.
    """
    raise NotImplementedError("DD-0002i: index_state (DD-0002 §2)")
