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

from dod.collateral import CollateralError, Entry, load_collateral, parse_entries
from dod.gates import CheckResult, Finding, GateContext, register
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

# Why a named constant: the integrated-chain edge set is the pinned query
# (DD §4, ruling G10) — one place, so the coverage check and any future
# reader of "what counts as integrated" cannot drift apart. Plain language:
# these three edge types are the code->DD, DD->HLD, and HLD->REQ legs of
# HLD-0001 §3.1's edges 4/5/7, read child->parent. dd_fulfills_req is
# EXCLUDED on purpose: a DD tracing a REQ directly (no HLD) does not count
# as integration — the reviewer flag, approved as written 2026-12-21 (#30).
_INTEGRATED_CHAIN_TYPES = frozenset(
    {"code_implements_dd", "dd_details_hld", "hld_fulfills_req"}
)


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
    # Why strip at the FIRST '#': anchors name a section, not a file, and
    # HLD-0002 §4 does not deep-check them — the path part is all that can
    # resolve. Why the empty guard: an empty path part has nothing to test,
    # and DD §5 pins the empty value to False. Why join to *root*: evidence
    # is repo-relative (DD-0005's schema requires it), so the workspace root
    # is the only sane base — a bare exists() would depend on the caller's
    # cwd and break determinism (HLD-0001 §9.2).
    target = evidence.split("#", 1)[0]
    if not target:
        return False
    return (root / target).exists()


# Trace: DD-0006 §3.1
def _schema_finding(err: CollateralError) -> Finding:
    """Map one collected error to its FAIL finding (DD §3.1's mapping).

    Why a named helper: the `loc` split is the one piece of DD-0006 logic
    the schema check owns (the message itself is DD-0005's, verbatim — §3.1
    forbids rewording), and the `loc=None` fallback is a pinned defensive
    row with no public surface to reach it through (the landed loader always
    sets loc, DD-0005 §6). One helper keeps the mapping testable in
    isolation.
    """
    path, line = "", None
    if err.loc is not None:
        # Why rpartition: loc is 'path:line' and the path may itself carry
        # colons — the LAST colon is the boundary (DD §3.1). No colon at all
        # leaves line=None rather than crashing (defensive, same spirit).
        path, _, tail = err.loc.rpartition(":")
        line = int(tail) if tail.isdigit() else None
    return Finding(
        check="dod.collateral.schema",
        severity="FAIL",
        path=path,
        line=line,
        message=err.message,
        fixable=False,
    )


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

    # Trace: DD-0006
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per collected error; `path`/`line` from `loc` (DD §3.1)."""
        # Why self-load (ruling G8): GateContext is frozen and gains no
        # collateral field; load_collateral is pure and cheap, so deriving
        # the directory here keeps the framework untouched (DD §3). A
        # missing dir is ([], []) — zero findings, no crash (HLD-0002 §8.3).
        _, errors = load_collateral(ctx.ws.docs_dir / "collateral")
        return CheckResult(
            check_id=self.id,
            stage=self.stage,
            findings=tuple(_schema_finding(err) for err in errors),
        )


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

    # Trace: DD-0006
    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per unresolvable evidence value (DD §3.2, §6 exact text)."""
        # Why per-entry resolve against ctx.ws.root: evidence is
        # repo-relative, and the entry's own loc names it in the message
        # (DD §6 convention — entries by loc, never by index). Anchors are
        # stripped inside resolve_evidence; they are never deep-checked
        # (HLD-0002 §4), so 'x.md#anchor' resolves whenever x.md exists.
        entries, _ = load_collateral(ctx.ws.docs_dir / "collateral")
        findings: list[Finding] = []
        for entry in entries:
            evidence = entry.fields.get("evidence")
            if not isinstance(evidence, str):
                continue
            if resolve_evidence(evidence, ctx.ws.root):
                continue
            findings.append(
                Finding(
                    check=self.id,
                    severity="WARN",
                    path=entry.path,
                    line=entry.line,
                    message=(
                        f"{entry.loc()}: evidence does not resolve — "
                        f"'{evidence}' does not exist in the repo; fix the "
                        "evidence path or remove the evidence key"
                    ),
                    fixable=False,
                )
            )
        return CheckResult(
            check_id=self.id, stage=self.stage, findings=tuple(findings)
        )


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

    # Trace: DD-0006
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per dangling REQ member, entry-then-tag order (DD §3.3)."""
        # Why the REQ-id set from all_artifacts: the pinned query (DD §4)
        # keeps only artifacts whose type is "REQ" — a degraded (id-less)
        # file carries type "" and never matches, so its serial stays
        # dangling here; the defect itself is FM001's finding (no double
        # jeopardy). Why entry-then-tag order: load order is the contract
        # (HLD-0002 §8.5); sorted order would leak a second ordering.
        req_ids = {a.id for a in ctx.ws.all_artifacts() if a.type == "REQ"}
        entries, _ = load_collateral(ctx.ws.docs_dir / "collateral")
        findings: list[Finding] = []
        for entry in entries:
            tags = entry.fields.get("tags")
            if not isinstance(tags, list):
                continue
            for tag in tags:
                # Why the grammar guard: only clean REQ tokens are checked
                # (DD §3.3 — HLD-0002 §4's row is REQ ids only); UC ids and
                # feature slugs carry no resolution promise, so they are
                # skipped, not reported.
                if not isinstance(tag, str) or not _REQ_ID.fullmatch(tag):
                    continue
                if tag in req_ids:
                    continue
                findings.append(
                    Finding(
                        check=self.id,
                        severity="FAIL",
                        path=entry.path,
                        line=entry.line,
                        message=(
                            f"{entry.loc()}: tag '{tag}' does not resolve to "
                            f"an existing REQ — create {ctx.ws.docs_dir}/"
                            f"{tag}.md or correct the tag"
                        ),
                        fixable=False,
                    )
                )
        return CheckResult(
            check_id=self.id, stage=self.stage, findings=tuple(findings)
        )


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

    # Trace: DD-0006
    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per uncovered integrated REQ, sorted by id (DD §3.4)."""
        # Why the id->path map AND the id set from one walk: the pinned
        # query (DD §4) keeps integrated ids that are fully REQ-shaped AND
        # present in the REQ-id set (drops dangling mentions), and every
        # finding's path is the REQ artifact's own path (§6).
        req_paths = {a.id: a.path for a in ctx.ws.all_artifacts() if a.type == "REQ"}
        # Why per-code-file seeds: "integrated" is HLD-0002 §4's definition —
        # a REQ reachable from >=1 source file. No code files (the current
        # DD-0004 CLI state injects no TraceSource) -> no seeds -> integrated
        # is empty -> vacuous pass; that wiring is DD-0004's call site
        # (recorded, not blocked).
        integrated: set[str] = set()
        for code_file in ctx.code.files():
            integrated |= ctx.graph.reachable(
                str(code_file), direction="out", types=set(_INTEGRATED_CHAIN_TYPES)
            )
        integrated = {i for i in integrated if _REQ_ID.fullmatch(i) and i in req_paths}
        # Why covered is a direct set computation: entries' tags are the
        # coverage contract (DD §4), not a graph walk — entry edges seed the
        # graph for `dod trace`, but this check reads the entries themselves.
        # Zero entries (including a missing dir, HLD-0002 §8.3) leaves covered
        # empty, so EVERY integrated REQ is flagged: absence of evidence is a
        # finding, not a crash.
        entries, _ = load_collateral(ctx.ws.docs_dir / "collateral")
        covered: set[str] = set()
        for entry in entries:
            tags = entry.fields.get("tags")
            if isinstance(tags, list):
                covered |= {
                    tag
                    for tag in tags
                    if isinstance(tag, str) and _REQ_ID.fullmatch(tag)
                }
        findings: list[Finding] = []
        # Why sorted(): set iteration order never leaks into output order
        # (HLD-0001 §9.2); REQ ids sort lexicographically, which is the
        # canonical order.
        for req_id in sorted(integrated - covered):
            findings.append(
                Finding(
                    check=self.id,
                    severity="WARN",
                    path=str(req_paths[req_id]),
                    line=None,
                    message=(
                        f"{req_id} has no collateral entries — the feature is "
                        "integrated but no value signal was captured; add an "
                        f"entry to {ctx.ws.docs_dir}/collateral/ tagging "
                        f"{req_id}"
                    ),
                    fixable=False,
                )
            )
        return CheckResult(
            check_id=self.id, stage=self.stage, findings=tuple(findings)
        )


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

    # Trace: DD-0006
    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per zero-entry file, sorted glob order (DD §3.5, §6)."""
        # Why parse_entries and not load_collateral: this check is per-file,
        # so it needs each file's OWN entry count, not the merged tuple —
        # and the path string passed through is the globbed file's, matching
        # DD-0005's landed surface (DD §3.5). Why sorted glob: directory
        # order must never leak into finding order (HLD-0001 §9.2). A
        # missing directory globs to nothing — no crash (HLD-0002 §8.3).
        # Why the WARN fires regardless of collected errors (pinned reading,
        # approved 2026-12-21 #30): a file whose blocks all fail to parse
        # contributes zero entries, so schema FAILs name the defects while
        # `empty` names the silence — the two coexist by design (§3.5).
        collateral_dir = ctx.ws.docs_dir / "collateral"
        findings: list[Finding] = []
        for path in sorted(collateral_dir.glob("*.md")):
            entries, _ = parse_entries(path.read_text(encoding="utf-8"), str(path))
            if entries:
                continue
            findings.append(
                Finding(
                    check=self.id,
                    severity="WARN",
                    path=str(path),
                    line=None,
                    message=(
                        f"{path}: no collateral entries found — if entries "
                        "exist, check the '+++' fences; otherwise delete the file"
                    ),
                    fixable=False,
                )
            )
        return CheckResult(
            check_id=self.id, stage=self.stage, findings=tuple(findings)
        )


# Trace: DD-0006 §7
def register_collateral_checks() -> None:
    """Register the five checks through DD-0003's `register()` (DD §7).

    Duplicate id raises `DuplicateCheckError` (DD-0003 §1). Explicit call -
    no import-time side effects (DD-0003 §1's registry discipline). The CLI
    calls it at startup next to `checks.register_all()`; until wired,
    `dod check` does not run the collateral checks (record-only handoff to
    DD-0004's `cli.py`, ruling G5 protocol).
    """
    # Why all five in one function: the five ids are one surface (DD §7) —
    # registering a subset would let `dod check` silently miss a check.
    # Duplicate ids raise DuplicateCheckError at the SECOND call (DD-0003
    # §1), which is the pinned crash path. Coverage's run() is still a stub
    # until slice h; registration is structural, not behavioural.
    register(DodCollateralSchema())
    register(DodCollateralEvidence())
    register(DodCollateralTagResolve())
    register(DodCollateralCoverage())
    register(DodCollateralEmpty())
