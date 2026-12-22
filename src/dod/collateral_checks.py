# Trace: DD-0006
"""Collateral graph edges and checks (DD-0006; HLD-0002 §3-§4, §8).

Why one module (ruling G1, 2026-12-20): `collateral.py` stays
parser/schema-only (DD-0005) and `gates/checks.py` stays DD-0003's, so the
collateral surface needs a home of its own: the two entry edge types
(`entry_edges`), the five `dod.collateral.*` checks, the registration entry
point, and the single evidence resolver (`resolve_evidence`, ruling G6 -
DD-0007's `dod pack` imports it rather than re-implementing resolution).

Why explicit registration and no import-time side effects (DD-0006 §7,
DD-0003 §1's registry discipline): pytest collects every test file before
running any test, so import-time registration would pollute the global
registry with half-built checks; the CLI calls `register_collateral_checks()`
at startup instead (wiring is a record-only handoff to DD-0004's `cli.py`,
ruling G5 protocol).

Why the checks self-load (ruling G8): each derives the collateral directory
from `ctx.ws` itself - `GateContext` is frozen and gains no field, and
`load_collateral` is pure and cheap (determinism over micro-optimisation,
DD-0006 §3).
"""

from __future__ import annotations

import re
from pathlib import Path

from dod.collateral import Entry
from dod.gates import CheckResult, GateContext
from dod.trace import Edge

__all__ = [
    "DodCollateralCoverage",
    "DodCollateralEmpty",
    "DodCollateralEvidence",
    "DodCollateralSchema",
    "DodCollateralTagResolve",
    "entry_edges",
    "register_collateral_checks",
    "resolve_evidence",
]


# Why two compiled grammars: the id/tag rules (DD-0005 §3, DD-0006 §4) are
# used in more than one place (edges here, tag-resolve later); one constant
# each keeps the wording from drifting between call sites.
# Trace: DD-0006 §4
# Plain language: matches the literal text "COL-" followed by exactly four
# digits (a collateral entry id, e.g. "COL-0001"). Used with fullmatch(), so
# anything longer, shorter, differently cased, or carrying extra text is
# rejected - "COL-1", "col-0001" and "COL-00001" all fail.
_COL_ID = re.compile(r"COL-\d{4}")

# Trace: DD-0006 §4
# Plain language: matches the literal text "REQ-" followed by exactly four
# digits (a requirement id, e.g. "REQ-0002"). Used with fullmatch(), so UC
# ids ("UC-0003"), feature slugs ("trace-graph") and malformed serials are
# all rejected - they are not REQ members and yield no support edge.
_REQ_ID = re.compile(r"REQ-\d{4}")


# Trace: DD-0006 §2
def entry_edges(entries: list[Entry]) -> list[Edge]:
    """The graph edges collateral entries carry (HLD-0002 §3, DD-0006 §2).

    Per entry, in list order (load order is (file, index) - HLD-0002 §8.5):
    entries whose `id` is not a clean `COL-\\d{4}` token are SKIPPED (a
    malformed entry already FAILs `dod.collateral.schema`); one
    `entry_supports` edge per `tags` member that is a clean `REQ-\\d{4}`
    token; one `entry_evidence` edge when `evidence` is present, with
    everything from the first `#` stripped (anchors are not graph surface,
    HLD-0002 §4). Every edge carries the entry's own loc
    (`file=Path(entry.path)`, `line=entry.line`) and `dangling=False`: the
    seeding seam takes edges as given (DD-0002 §1, G10), and resolution is
    `dod.collateral.evidence`'s finding, not the edge flag.
    """
    # Why skip malformed ids instead of emitting edges: a junk id would put
    # unresolvable nodes in the graph that no check could name (DD §2 -
    # `dod.collateral.schema` already FAILs the entry; silence here avoids
    # double jeopardy). Why `isinstance` guards on tags/evidence: the schema
    # layer (DD-0005) owns malformed field shapes; this function reads only
    # well-formed values and stays out of that business.
    edges: list[Edge] = []
    for entry in entries:
        entry_id = entry.fields.get("id")
        if not isinstance(entry_id, str) or not _COL_ID.fullmatch(entry_id):
            continue
        file = Path(entry.path)
        tags = entry.fields.get("tags")
        if isinstance(tags, list):
            for tag in tags:
                if isinstance(tag, str) and _REQ_ID.fullmatch(tag):
                    edges.append(
                        Edge(
                            type="entry_supports",
                            frm=entry_id,
                            to=tag,
                            file=file,
                            line=entry.line,
                        )
                    )
        evidence = entry.fields.get("evidence")
        if isinstance(evidence, str):
            # Why strip at the FIRST '#': anchors are not graph surface
            # (HLD-0002 §4); the path part is what the graph can resolve.
            target = evidence.split("#", 1)[0]
            edges.append(
                Edge(
                    type="entry_evidence",
                    frm=entry_id,
                    to=target,
                    file=file,
                    line=entry.line,
                )
            )
    return edges


# Trace: DD-0006 §5
def resolve_evidence(evidence: str, root: Path) -> bool:
    """True when the evidence value's path part exists under *root* (DD §5).

    Everything from the first `#` onward is stripped (anchors are not
    deep-checked, HLD-0002 §4); the remainder is joined to *root* and
    tested with `Path.exists()`. The empty value resolves to False.
    Filesystem-only: `dod` has no git access (HLD-0001 §8 purity). ONE
    implementation, two consumers (ruling G6): `dod.collateral.evidence`
    here and DD-0007's `dod pack` staleness verdict later.
    """
    raise NotImplementedError("DD-0006f: resolve_evidence (DD-0006 §5)")


# Trace: DD-0006 §3
class DodCollateralSchema:
    """`dod.collateral.schema` (FAIL): every error `load_collateral` collected (DD §3.1).

    The `CollateralError` message is forwarded VERBATIM - DD-0005 §6
    already pins 3-bit texts (HLD-0002 §8.1); this check does not reword.
    Every finding is `fixable=False` (DD §3): collateral fixes are
    authoring work, never `--fix` (DD-0003 §4).
    """

    id: str = "dod.collateral.schema"
    severity: str = "FAIL"
    stage: int | None = 7

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per collected error; `path`/`line` from `loc` (DD §3.1)."""
        raise NotImplementedError("DD-0006f: DodCollateralSchema.run (DD-0006 §3)")


# Trace: DD-0006 §3
class DodCollateralEvidence:
    """`dod.collateral.evidence` (WARN): a broken evidence link names its entry (DD §3.2).

    Per entry with an `evidence` field: `resolve_evidence` False yields one
    WARN naming the entry's loc and the offending value (HLD-0002 §4:
    "broken -> name entry + stale path"). Anchors are not deep-checked.
    """

    id: str = "dod.collateral.evidence"
    severity: str = "WARN"
    stage: int | None = 7

    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per unresolvable evidence value (DD §3.2, §6 exact text)."""
        raise NotImplementedError("DD-0006f: DodCollateralEvidence.run (DD-0006 §3)")


# Trace: DD-0006 §3
class DodCollateralTagResolve:
    """`dod.collateral.tag-resolve` (FAIL): a dangling REQ tag names itself (DD §3.3).

    Per entry, per `tags` member that is a clean `REQ-\\d{4}` token: a
    member not in the REQ-id set yields one FAIL naming the member. UC ids
    and feature slugs are not checked (HLD-0002 §4's row is REQ ids only).
    """

    id: str = "dod.collateral.tag-resolve"
    severity: str = "FAIL"
    stage: int | None = 7

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per dangling REQ member, entry-then-tag order (DD §3.3)."""
        raise NotImplementedError("DD-0006f: DodCollateralTagResolve.run (DD-0006 §3)")


# Trace: DD-0006 §3
class DodCollateralCoverage:
    """`dod.collateral.coverage` (WARN): a silent integrated feature is flagged (DD §3.4).

    The FR-4/AC-3 check (UC-0004 S4). *Integrated* = REQs reachable from at
    least one source file via the pinned query (DD §4, ruling G10 -
    `dd_fulfills_req` EXCLUDED, reviewer flag approved as written);
    *covered* = REQ members of `tags` across all loaded entries. One WARN
    per integrated REQ not covered, sorted by REQ id (HLD-0001 §9.2). Zero
    entries - including a missing `docs/collateral/` - flags EVERY
    integrated REQ (HLD-0002 §8.3: absence of evidence is a finding, not a
    crash).
    """

    id: str = "dod.collateral.coverage"
    severity: str = "WARN"
    stage: int | None = 7

    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per uncovered integrated REQ, sorted by id (DD §3.4)."""
        raise NotImplementedError("DD-0006h: DodCollateralCoverage.run (DD-0006 §3)")


# Trace: DD-0006 §3
class DodCollateralEmpty:
    """`dod.collateral.empty` (WARN): a file yielding zero entries is named (DD §3.5).

    Sorted glob of `docs_dir/collateral/*.md`, `parse_entries` per file; a
    file yielding ZERO entries yields one WARN with HLD-0002 §8.2's text
    verbatim. Pinned reading (approved 2026-12-21, #30): the WARN fires
    REGARDLESS of collected parse errors - schema FAILs name the defects
    while `empty` names the silence; the two coexist.
    """

    id: str = "dod.collateral.empty"
    severity: str = "WARN"
    stage: int | None = 7

    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per zero-entry file, sorted glob order (DD §3.5, §6)."""
        raise NotImplementedError("DD-0006f: DodCollateralEmpty.run (DD-0006 §3)")


# Trace: DD-0006 §7
def register_collateral_checks() -> None:
    """Register the five checks through DD-0003's `register()` (DD §7).

    Duplicate id raises `DuplicateCheckError` (DD-0003 §1). Explicit call -
    no import-time side effects (DD-0003 §1's registry discipline). The CLI
    calls it at startup next to `checks.register_all()`; until wired,
    `dod check` does not run the collateral checks (record-only handoff to
    DD-0004's `cli.py`, ruling G5 protocol).
    """
    raise NotImplementedError("DD-0006f: register_collateral_checks (DD-0006 §7)")
