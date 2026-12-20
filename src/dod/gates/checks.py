# Trace: DD-0003 §3
"""The substrate checks — one class per canonical `dod.*` id (DD-0003 §3).

Why: `dod check` runs these checks against one GateContext. The canonical-id
rule (2026-12-18 human decision G1-a) makes the dotted `dod.*` names the
public surface: registry ids, `Finding.check` values, and messages all use
them. The §10 mapping table in docs/DD-0003.md is the only place the short
codes (FM0xx, ID001, COV001-4, TR001/2, ORP001, IX001-3, TC001, RL001)
appear, as DD-0003-internal aliases.

Why explicit `register_all()` (gap G10): no import-time side effects — the
CLI (DD-0004) calls it at startup, so pytest's collection never touches the
global registry. This file is the slice-b skeleton: the `id`/`severity`/
`stage` attributes are REAL (pure data, pinned by the §3 table and the §10
mapping table); every `run()` body and `register_all()` raise
NotImplementedError until slice DD-0003i — red tests must fail behaviourally,
never at import.
"""

from __future__ import annotations

from dod.gates import CheckResult, GateContext

__all__ = [
    "DodCodeTracePublic",
    "DodDesignDdPerHld",
    "DodDesignHldPerReq",
    "DodFmDegraded",
    "DodFmLoad",
    "DodGraphOrphan",
    "DodIdIntegrity",
    "DodIndexDrift",
    "DodIndexExpected",
    "DodIndexSentinel",
    "DodRoleManifest",
    "DodRoleSchema",
    "DodSpecFilePerUc",
    "DodSpecParse",
    "DodTraceDangling",
    "DodTraceSelfEdge",
    "DodUcCoverage",
    "DodUcNoReq",
    "register_all",
]

# Why a named constant: §3 (TC001) — the WARN-at-first/FAIL-after-migration
# severity flip must be a one-line, spec-tracked change, so the severity lives
# here and nowhere else.
_TRACE_PUBLIC_SEVERITY: str = "WARN"


# Trace: DD-0003 §3
class DodFmLoad:
    """`dod.fm.load` (alias FM001): every artifact loads without FrontMatterError."""

    id: str = "dod.fm.load"
    severity: str = "FAIL"
    stage: int | None = None

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL finding per artifact that raises FrontMatterError (§3)."""
        raise NotImplementedError("DD-0003i: DodFmLoad.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodFmDegraded:
    """`dod.fm.degraded` (alias FM002): one WARN per degraded file, naming the fix command."""

    id: str = "dod.fm.degraded"
    severity: str = "WARN"
    stage: int | None = None

    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per Artifact.warnings/degraded (WA001) naming file + fix (§3)."""
        raise NotImplementedError("DD-0003i: DodFmDegraded.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodIdIntegrity:
    """`dod.id.integrity` (alias ID001): per-kind uniqueness, filename↔id match, zero-padding."""

    # Severity FAIL — human ruling 2026-12-19 (G14; DD-0003 §3/§10).
    id: str = "dod.id.integrity"
    severity: str = "FAIL"
    # Why stage None: G9 — the run_all equality filter cannot represent a
    # range, so the integrity check runs at every stage (§3).
    stage: int | None = None

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL finding per id rule broken (uniqueness, filename, padding) (§3)."""
        raise NotImplementedError("DD-0003i: DodIdIntegrity.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodUcCoverage:
    """`dod.uc.coverage` (alias COV001, first clause): every approved REQ has a covering UC."""

    id: str = "dod.uc.coverage"
    severity: str = "FAIL"
    stage: int | None = 2

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per REQ with no incoming uc_covers_req (§3)."""
        raise NotImplementedError("DD-0003i: DodUcCoverage.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodUcNoReq:
    """`dod.uc.no-req` (alias COV001, second clause — coined companion, §10)."""

    id: str = "dod.uc.no-req"
    severity: str = "FAIL"
    stage: int | None = 2

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per UC with no outgoing uc_covers_req (§3)."""
        raise NotImplementedError("DD-0003i: DodUcNoReq.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodSpecFilePerUc:
    """`dod.spec.file-per-uc` (alias COV002): every UC has specs/UC-xxxx.feature.

    NOT HLD-0001 §5's `dod.spec.coverage` — that row is scenario-tag coverage,
    a different check, deferred (§10).
    """

    id: str = "dod.spec.file-per-uc"
    severity: str = "FAIL"
    stage: int | None = 3

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per UC without a spec file, naming the path to create (§3)."""
        raise NotImplementedError("DD-0003i: DodSpecFilePerUc.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodSpecParse:
    """`dod.spec.parse` (alias COV003): every spec parses with the official Gherkin parser.

    Runtime check per the 2026-12-18 human decision (c): `from gherkin.parser
    import Parser` → `Parser().parse(text)` — the proven shape from
    scripts/check_specs.py, not `gherkin_official.parser.parse` (§3, G2).
    """

    id: str = "dod.spec.parse"
    severity: str = "FAIL"
    stage: int | None = 3

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per ParseError (gherkin line/message) and per empty feature (§3)."""
        raise NotImplementedError("DD-0003i: DodSpecParse.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodDesignHldPerReq:
    """`dod.design.hld-per-req` (alias COV004, first clause): every REQ has an HLD."""

    id: str = "dod.design.hld-per-req"
    severity: str = "FAIL"
    stage: int | None = 4

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per REQ with no incoming hld_fulfills_req (§3)."""
        raise NotImplementedError("DD-0003i: DodDesignHldPerReq.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodDesignDdPerHld:
    """`dod.design.dd-per-hld` (alias COV004, second clause): every HLD has a DD."""

    id: str = "dod.design.dd-per-hld"
    severity: str = "FAIL"
    stage: int | None = 4

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per HLD with no incoming dd_details_hld (§3)."""
        raise NotImplementedError("DD-0003i: DodDesignDdPerHld.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodTraceDangling:
    """`dod.trace.dangling` (alias TR001): a trace that resolves to nothing is a lie."""

    id: str = "dod.trace.dangling"
    severity: str = "FAIL"
    stage: int | None = None

    def run(self, ctx: GateContext) -> CheckResult:
        """Format Findings from DD-0002's flagged dangling edges — no re-detection (G6, §3)."""
        raise NotImplementedError("DD-0003i: DodTraceDangling.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodTraceSelfEdge:
    """`dod.trace.self-edge` (alias TR002): a self-referencing trace citation."""

    id: str = "dod.trace.self-edge"
    severity: str = "WARN"
    stage: int | None = None

    def run(self, ctx: GateContext) -> CheckResult:
        """Format Findings from DD-0002's recorded self_edges (path, line, id) (G6, §3)."""
        raise NotImplementedError("DD-0003i: DodTraceSelfEdge.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodGraphOrphan:
    """`dod.graph.orphan` (alias ORP001): nodes with zero edges of any type.

    Excludes docs/index.md and REQ-0001-adjacent meta files via
    ctx.code.ignore (G12 single-reader rule — never a re-read of .dodignore).
    """

    id: str = "dod.graph.orphan"
    severity: str = "WARN"
    stage: int | None = None

    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per orphan node, exclusions consumed from ctx.code.ignore (§3)."""
        raise NotImplementedError("DD-0003i: DodGraphOrphan.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodIndexSentinel:
    """`dod.index.sentinel` (alias IX001): docs/index.md sentinels are unpaired."""

    id: str = "dod.index.sentinel"
    severity: str = "FAIL"
    stage: int | None = 8

    def run(self, ctx: GateContext) -> CheckResult:
        """Format Findings from DD-0002's index_state — no re-detection (G6, §3)."""
        raise NotImplementedError("DD-0003i: DodIndexSentinel.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodIndexExpected:
    """`dod.index.expected` (alias IX002): a missing index only WARNs under --fix/expectation."""

    id: str = "dod.index.expected"
    severity: str = "WARN"
    stage: int | None = 8

    def run(self, ctx: GateContext) -> CheckResult:
        """WARN only when --fix was requested or an index is expected; else pass (§3)."""
        raise NotImplementedError("DD-0003i: DodIndexExpected.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodIndexDrift:
    """`dod.index.drift` (alias IX003): the index table differs from render_table(graph)."""

    id: str = "dod.index.drift"
    severity: str = "FAIL"
    stage: int | None = 8

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL when the table differs byte-for-byte; --fix available (§3)."""
        raise NotImplementedError("DD-0003i: DodIndexDrift.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodCodeTracePublic:
    """`dod.code.trace-public` (alias TC001): public defs carry a Trace comment.

    Detection is check-local over ctx.code.files() (G11 — the scanner stays
    pure): python def/class (public = name not `_`-prefixed), ts/js
    function/class (+ export variants); `__init__.py` excluded (§3).
    """

    id: str = "dod.code.trace-public"
    # Why the constant: the planned WARN→FAIL migration flip is a one-line,
    # spec-tracked change (§3) — see _TRACE_PUBLIC_SEVERITY above.
    severity: str = _TRACE_PUBLIC_SEVERITY
    stage: int | None = 6

    def run(self, ctx: GateContext) -> CheckResult:
        """One finding per public def with no Trace: comment within the 3 preceding lines (§3)."""
        raise NotImplementedError("DD-0003i: DodCodeTracePublic.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodRoleManifest:
    """`dod.role.manifest` (alias RL001): roles/*/SKILL.md is well-formed (HLD-0001 §6).

    Required keys present, `dod:` block keys exactly the allowed set, stage in
    0-8, may_touch/forbidden are lists, glob syntax compiles (§3).
    """

    # Severity FAIL — human ruling 2026-12-19 (G14; DD-0003 §3/§10).
    id: str = "dod.role.manifest"
    severity: str = "FAIL"
    stage: int | None = 1

    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per malformed role manifest, naming the rule broken (§3)."""
        raise NotImplementedError("DD-0003i: DodRoleManifest.run (DD-0003 §3)")


# Trace: DD-0003 §3
class DodRoleSchema:
    """`dod.role.schema` (alias RL001, soft class): one WARN per unknown `dod:` key.

    Parses roles/*/SKILL.md (HLD-0001 §6). Why a second class: §3 graduated
    ruling 2026-12-20 — one class per canonical id (FM001/FM002 precedent); the
    soft unknown-key case keeps HLD §6's id, structural malformation is
    dod.role.manifest FAIL.
    """

    # Severity WARN — 2026-12-20 graduated ruling (DD-0003 §3/§10): the soft
    # unknown-key counterpart to DodRoleManifest's structural FAIL.
    id: str = "dod.role.schema"
    severity: str = "WARN"
    stage: int | None = 1

    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per unknown `dod:` key, naming file, key, value, next step (§3)."""
        raise NotImplementedError("DD-0003i: DodRoleSchema.run (DD-0003 §3)")


# Trace: DD-0003 §3
def register_all() -> None:
    """Register every substrate check — the CLI (DD-0004) calls this at startup.

    Why explicit (G10): import-time registration would pollute the global
    registry during pytest collection; this repo keeps a conftest-free tree
    (file-local fixtures — STD-0001 §7), so nothing can undo the pollution
    between tests. Stub: lands with slice DD-0003i.
    """
    raise NotImplementedError("DD-0003i: register_all (DD-0003 §3)")
