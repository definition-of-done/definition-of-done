# Trace: DD-0003 §3
"""The substrate checks — one class per canonical `dod.*` id (DD-0003 §3).

Why: `dod check` runs these checks against one GateContext. The canonical-id
rule (2026-12-18 human decision G1-a) makes the dotted `dod.*` names the
public surface: registry ids, `Finding.check` values, and messages all use
them. The §10 mapping table in docs/DD-0003.md is the only place the short
codes (FM0xx, ID001, COV001-4, TR001, ORP001, IX001-3, TC001, RL001,
AF001-4, TS001) appear, as DD-0003-internal aliases.

Why explicit `register_all()` (gap G10): no import-time side effects — the
CLI (DD-0004) calls it at startup, so pytest's collection never touches the
global registry; the registry smoke test (tests/unit/test_checks.py) is the
only test exercising it. Slice DD-0003i made this file REAL: every `run()`
body landed across i1-i4 (front matter, ids, coverage, trace, orphans,
index, code, roles) and `register_all` at i5; the `id`/`severity`/`stage`
attributes are the public contract (§3/§6/§10) — pure data, pinned per
class. Collateral checks (DD-0005/6/7) register through
collateral_checks' own startup wiring, never here.
"""

from __future__ import annotations

import re

# Why translate: RL001's glob guard (§3 defense-in-depth) needs the regex
# form of a glob to probe syntax; i3's ORP001 keeps using fnmatch() below.
from fnmatch import fnmatch, translate
from pathlib import Path

from gherkin.errors import CompositeParserException
from gherkin.parser import Parser

from dod.artifact import Artifact, load_artifact
from dod.codescan import TRACE_RE
from dod.contract import CANONICAL_POINTER_LINE, wiring_state
from dod.errors import InvalidArtifact, InvalidId
from dod.gates import CheckResult, Finding, GateContext, register
from dod.index import index_state, render_table

__all__ = [
    "DodArtifactFields",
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
    "DodInstallWired",
    "DodRoleManifest",
    "DodRoleSchema",
    "DodSpecFilePerUc",
    "DodSpecParse",
    "DodTestNoSkipXfail",
    "DodTraceDangling",
    "DodUcCoverage",
    "DodUcNoReq",
    "register_all",
]

# Why a named constant: §3 (TC001) — the WARN-at-first/FAIL-after-migration
# severity flip must be a one-line, spec-tracked change, so the severity lives
# here and nowhere else.
_TRACE_PUBLIC_SEVERITY: str = "WARN"

# Why verbatim copies: DD-0002 §2 pins the sentinels as the public FILE
# format, not index.py's API (its own constants are private, and the red
# tests hold the same strings verbatim); the drift check reads them FROM
# the file, so it holds the same two strings — the single-reader rule
# (G12) applies to .dodignore only, never to file format.
_INDEX_BEGIN = "<!-- dod:index:begin -->"
_INDEX_END = "<!-- dod:index:end -->"

# Why separate def/class regexes with a shared leading-whitespace allowance:
# TC001's def pass must catch methods too (any indentation — a public method
# is still a public function, §3), and python has no `export` form; the
# `_`-prefix privacy rule is applied per §3's python clause, not in the regex.
_PY_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+(\w+)")
_PY_CLASS_RE = re.compile(r"^\s*class\s+(\w+)")
# Why one combined regex with the keyword in group 1: ts/js §3 pins only
# function/class (+ their export variants) — no declare/abstract, do not
# invent — and the message needs the keyword, so group 1 carries it.
_TSJS_DEF_RE = re.compile(r"^\s*(?:export\s+)?(function|class)\s+(\w+)")

# Why this exact set: HLD-0001 §6 ("the format the checker validates") adds
# exactly stage, may_touch, forbidden, produces to the dod: block — the set is
# both required and allowed; any other key is DodRoleSchema's WARN (§3).
_ROLE_ALLOWED_KEYS: tuple[str, ...] = ("stage", "may_touch", "forbidden", "produces")


# Trace: DD-0003 §3
class DodFmLoad:
    """`dod.fm.load` (alias FM001): every artifact loads without FrontMatterError."""

    id: str = "dod.fm.load"
    severity: str = "FAIL"
    stage: int | None = None

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per load defect, from two channels that never double-count (§3, G6).

        AR002 defects (missing/empty/non-scalar id) arrive verbatim through
        ws.problems — the loader walk records them there. AR003 defects (an id
        outside the clean-token grammar) are re-detected by a direct per-file
        walk, because the loader propagates InvalidId out of all_artifacts()
        instead of recording it; the direct walk skips InvalidArtifact files,
        since the problems channel already reported them.
        """
        findings: list[Finding] = []
        # Why consume ws.problems verbatim (G6): problems carries DD-0001's
        # AR002 messages as-is, and DD-0001 §3 pins their format, so the path
        # is the only structured datum the channel exposes — recover it by
        # format, never re-detect the defect (one channel, one finding).
        for problem in ctx.ws.problems:
            head, _, _ = problem.partition(": ")
            defect_path = head.removeprefix("Invalid artifact ")
            findings.append(Finding(self.id, self.severity, defect_path, None, problem))
        # Why a second, direct walk: InvalidId propagates out of
        # all_artifacts() (a DD-0001 loader-channel gap), so AR003 files never
        # reach ws.problems — re-loading each file is the only way to surface
        # them. The is_dir guard mirrors the loader's "missing docs/ is empty,
        # not an error" rule (DD-0002 §2).
        if ctx.ws.docs_dir.is_dir():
            for path in sorted(ctx.ws.docs_dir.rglob("*.md")):
                try:
                    load_artifact(path)
                except InvalidId as exc:
                    findings.append(
                        Finding(self.id, self.severity, str(path), None, str(exc)))
                except InvalidArtifact:
                    # Why pass: an AR002 defect is already recorded in
                    # ws.problems by the loader walk — emitting a second
                    # finding here would double-count one file (G6
                    # single-channel rule).
                    pass
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodFmDegraded:
    """`dod.fm.degraded` (alias FM002): one WARN per degraded file, naming the fix command."""

    id: str = "dod.fm.degraded"
    severity: str = "WARN"
    stage: int | None = None

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One fixable WARN per degraded artifact (WA001), naming file + fix (§3, §4).

        `degraded` is the loader's WA001 recovery flag: a malformed-but-present
        '---' block never raises — load_artifact returns the file with
        degraded=True and one warning attached — so this is the loader's own
        channel, not a re-detection. §4 makes degraded front matter fixable
        ("synthesize block"), so the finding carries fixable=True and names
        the --fix remedy (§9.3: what, where, why, next).
        """
        findings: list[Finding] = []
        # Why all_artifacts(): it is the single door that returns degraded
        # artifacts as-is (the loader never raises on WA001 files), sorted by
        # path — so findings are deterministic and one per degraded file.
        for artifact in ctx.ws.all_artifacts():
            if artifact.degraded:
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"{artifact.path}: malformed front matter (WA001); repair the "
                    "'---' block or re-run with --fix to synthesize a clean block.",
                    fixable=True,
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Why this constant: DD-0003 §10's hub-doc exemption (owner ruling
# 2026-12-26, issue #38) — the architecture hub doc is exempt from rule 2's
# stem==id match ONLY, and only when BOTH sides hold: id ARCH-0001 at the
# docs-root file ARCHITECTURE.md. Keyed (id, filename); the docs-root side
# is compared against ctx.ws.docs_dir at the rule-2 call site because
# Artifact.path inherits Workspace.root's rootedness (absolute under pytest
# tmp_path, root-relative under a relative-root CLI invocation) — a
# hard-coded path string would break one or the other (OW-38 investigation
# §4). The shared hub-doc concept ({ARCHITECTURE.md/ARCH-0001; index.md})
# is DEFINED in DD-0003 §10; index.md carries no artifact id, never reaches
# ID001, and its hub status is implemented by #39's discovery skip — no
# entry for it here (no dead exemption code).
_HUB_DOC_EXEMPT = frozenset({("ARCH-0001", "ARCHITECTURE.md")})


# Trace: DD-0003 §3
class DodIdIntegrity:
    """`dod.id.integrity` (alias ID001): per-kind uniqueness, filename↔id match, zero-padding."""

    # Severity FAIL — human ruling 2026-12-19 (G14; DD-0003 §3/§10).
    id: str = "dod.id.integrity"
    severity: str = "FAIL"
    # Why stage None: G9 — the run_all equality filter cannot represent a
    # range, so the integrity check runs at every stage (§3).
    stage: int | None = None

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per id rule broken — uniqueness, filename↔id, padding (§3).

        Three rules, each broken rule yielding its own finding (a file may
        break more than one): id uniqueness across the workspace (one FAIL per
        colliding id, not one per file), stem↔id match per file, and 4-digit
        zero-padding per id. All findings are unfixable — an id collision or a
        misnamed file needs a human decision about which side to change.
        """
        # Why one walk: all_artifacts() is path-sorted, so every pass below
        # inherits a deterministic order (HLD-0001 §9.2 — directory order
        # never leaks into the report).
        artifacts = ctx.ws.all_artifacts()
        findings: list[Finding] = []
        # Rule 1 — uniqueness: a collision is one defect shared by the
        # claimants, so it is reported once per id (not per file), iterating
        # sorted ids so report order never depends on walk order; the finding
        # names the first claimant in path order and lists every colliding
        # path (§9.3: what, where, why, next).
        by_id: dict[str, list[Artifact]] = {}
        for artifact in artifacts:
            by_id.setdefault(artifact.id, []).append(artifact)
        for artifact_id in sorted(by_id):
            claimants = by_id[artifact_id]
            if len(claimants) > 1:
                paths = ", ".join(str(a.path) for a in claimants)
                findings.append(Finding(
                    self.id, self.severity, str(claimants[0].path), None,
                    f"{artifact_id} is claimed by {len(claimants)} artifacts "
                    f"({paths}); ids must be unique across the workspace",
                ))
        # Rule 2 — stem match: §3's filename↔id rule — the artifact stem must
        # equal the front-matter id; one FAIL per mismatched file, naming both
        # sides so a human can pick which one to change.
        # Why the hub-doc skip: DD-0003 §10's exemption (ruling 2026-12-26,
        # issue #38) covers THIS rule ONLY, and only for the exact pair in
        # _HUB_DOC_EXEMPT — both sides must match AND the file must sit at the
        # docs root (path compared against ctx.ws.docs_dir, never a hard-coded
        # string, so the exemption holds under rooted CLI paths and absolute
        # tmp_path fixture paths alike); every other (id, path) keeps the
        # default rule unchanged.
        for artifact in artifacts:
            if (
                (artifact.id, artifact.path.name) in _HUB_DOC_EXEMPT
                and artifact.path.parent == ctx.ws.docs_dir
            ):
                continue
            if artifact.path.stem != artifact.id:
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"{artifact.path.stem}: front-matter id '{artifact.id}' does "
                    "not match the filename stem; rename the file or fix the id "
                    "so stem == id",
                ))
        # Rule 3 — zero-padding: §3's zero-padded-format rule — serials are
        # 4-digit zero-padded (REQ-0001, not REQ-1); an id whose trailing
        # digit run is not exactly 4 digits fails. Ids without a trailing
        # serial (e.g. ARCH) are not subject to the rule.
        for artifact in artifacts:
            serial = re.search(r"\d+$", artifact.id)
            if serial is not None and len(serial.group()) != 4:
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"id '{artifact.id}' is not zero-padded to 4 digits; serials "
                    "are 4-digit zero-padded (REQ-0001, not REQ-1)",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodUcCoverage:
    """`dod.uc.coverage` (alias COV001, first clause): every approved REQ has a covering UC."""

    id: str = "dod.uc.coverage"
    severity: str = "FAIL"
    stage: int | None = 2

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per REQ with no incoming uc_covers_req (§3).

        Why format-only: the graph DETECTS edges (DD-0002); this check only
        turns missing edges into Findings. A dangling incoming edge still
        counts as coverage — the target may sit outside the workspace, and
        TR001 owns dangling truth (§3).
        """
        # Why one covered-set pass: edges() returns a deterministically
        # sorted view and all_artifacts() is path-sorted, so neither the set
        # membership nor the finding order depends on walk order (HLD-0001
        # §9.2 — directory order never leaks into the report).
        covered: set[str] = {e.to for e in ctx.graph.edges(type="uc_covers_req")}
        findings: list[Finding] = []
        for artifact in ctx.ws.all_artifacts():
            if artifact.type == "REQ" and artifact.id not in covered:
                # §3's COV001 exemplar verbatim as the message template: what
                # is missing, then the next step (§9.3). Coverage findings are
                # never fixable (§4) — the tool cannot invent intent.
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"{artifact.id} has no UC covering it (add a UC whose "
                    f"front-matter lists req: {artifact.id})",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodUcNoReq:
    """`dod.uc.no-req` (alias COV001, second clause — coined companion, §10)."""

    id: str = "dod.uc.no-req"
    severity: str = "FAIL"
    stage: int | None = 2

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per UC with no outgoing uc_covers_req (§3).

        Why a UC with a req: field pointing at a missing REQ is NOT flagged
        here: the edge still exists (dangling edges are kept, never
        dropped), so as far as the graph knows the UC covers something —
        TR001 owns dangling truth (§3).
        """
        # Why the covering set comes from edge sources: a UC "covers" exactly
        # what its outgoing uc_covers_req edges name — no second source of
        # truth, mirroring DD-0003's format-only rule for coverage checks.
        covering: set[str] = {e.frm for e in ctx.graph.edges(type="uc_covers_req")}
        findings: list[Finding] = []
        for artifact in ctx.ws.all_artifacts():
            if artifact.type == "UC" and artifact.id not in covering:
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"{artifact.id} covers no requirement (add a 'req:' field "
                    "to its front matter naming a REQ id)",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodSpecFilePerUc:
    """`dod.spec.file-per-uc` (alias COV002): every UC has specs/UC-xxxx.feature.

    NOT HLD-0001 §5's `dod.spec.coverage` — that row is scenario-tag coverage,
    a different check, deferred (§10).
    """

    id: str = "dod.spec.file-per-uc"
    severity: str = "FAIL"
    stage: int | None = 3

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per UC without a spec file, naming the path to create (§3).

        Why id ↔ filename pairing: §3's rule is the canonical UC-xxxx ↔
        specs/UC-xxxx.feature pairing, never by header contents — a spec
        whose header names another UC does not satisfy it.
        """
        findings: list[Finding] = []
        for artifact in ctx.ws.all_artifacts():
            if artifact.type == "UC":
                spec_path = ctx.ws.specs_dir / f"{artifact.id}.feature"
                if not spec_path.is_file():
                    # Why relative_to(root): the spec directory is specs/ or
                    # .dod/specs/ depending on workspace layout; a
                    # root-relative path keeps the message true in both
                    # layouts and matches §3's exemplar shape ("create
                    # specs/UC-0003.feature").
                    findings.append(Finding(
                        self.id, self.severity, str(artifact.path), None,
                        f"{artifact.id} has no spec — create "
                        f"{spec_path.relative_to(ctx.ws.root)}",
                    ))
        return CheckResult(self.id, self.stage, tuple(findings))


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

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per ParseError (gherkin line/message) and per empty feature (§3).

        The official gherkin parser is the sole oracle: non-gherkin prose
        raises CompositeParserException (the where/why comes from gherkin
        itself), and a parsed feature with zero children has no scenarios
        or rules.
        """
        findings: list[Finding] = []
        # Why the is_dir guard: it mirrors the loader's "missing dir is
        # empty, not an error" rule (DD-0002 §2) — a workspace without
        # specs/ has zero spec defects, not one per missing file.
        if ctx.ws.specs_dir.is_dir():
            # Why sorted glob: finding order must never depend on directory
            # order (HLD-0001 §9.2); the non-recursive glob mirrors
            # Workspace.all_specs()'s §2 read rule.
            for path in sorted(ctx.ws.specs_dir.glob("*.feature")):
                text = path.read_text(encoding="utf-8")
                try:
                    parsed = Parser().parse(text)
                except CompositeParserException as exc:
                    # §3's message shape: what happened (gherkin's own
                    # message is the where/why), where (the path prefix),
                    # then the next step. Coverage findings are never
                    # fixable (§4) — syntax repair needs a human decision.
                    findings.append(Finding(
                        self.id, self.severity, str(path), None,
                        f"{path}: {exc}; fix the Gherkin syntax so the "
                        "official parser accepts it",
                    ))
                    continue
                # Why the children count is the emptiness signal: §3's
                # canonical structure is Rule: blocks, but a bare Scenario
                # also satisfies "not empty" — only zero children is a
                # defect. The pinned fix text is §3's verbatim (§4).
                if not parsed["feature"]["children"]:
                    findings.append(Finding(
                        self.id, self.severity, str(path), None,
                        f"{path}: feature has no scenarios or rules — add at "
                        "least one Rule: block",
                    ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodDesignHldPerReq:
    """`dod.design.hld-per-req` (alias COV004, first clause): every REQ has an HLD."""

    id: str = "dod.design.hld-per-req"
    severity: str = "FAIL"
    stage: int | None = 4

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per REQ with no incoming hld_fulfills_req (§3).

        The Stage-4 mechanical gate (ARCHITECTURE.md §5): design cannot
        start for a REQ nobody has designed against. Like COV001a, this
        check only FORMATS findings from the graph's edges (DD-0002).
        """
        # Why one covered-set pass: same determinism rule as COV001a —
        # edges() is sorted and all_artifacts() is path-sorted, so the
        # finding order never depends on walk order (HLD-0001 §9.2).
        covered: set[str] = {e.to for e in ctx.graph.edges(type="hld_fulfills_req")}
        findings: list[Finding] = []
        for artifact in ctx.ws.all_artifacts():
            if artifact.type == "REQ" and artifact.id not in covered:
                # Parallel to §3's COV001 exemplar: what is missing, then
                # the next step (§9.3). Never fixable (§4).
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"{artifact.id} has no HLD fulfilling it (add an HLD "
                    f"whose front-matter lists req: {artifact.id})",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodDesignDdPerHld:
    """`dod.design.dd-per-hld` (alias COV004, second clause): every HLD has a DD."""

    id: str = "dod.design.dd-per-hld"
    severity: str = "FAIL"
    stage: int | None = 4

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per HLD with no incoming dd_details_hld (§3).

        The Stage-4 mechanical gate's second clause (ARCHITECTURE.md §5):
        an HLD without a DD cannot be implemented. Formats findings from
        the graph's edges only (DD-0002). HLDs whose front-matter
        ``status`` is exactly ``draft`` are exempt (owner ruling
        2026-12-30; HLD-0001 §5).
        """
        # Why one covered-set pass: same determinism rule as COV004a —
        # edges() is sorted and all_artifacts() is path-sorted, so the
        # finding order never depends on walk order (HLD-0001 §9.2).
        covered: set[str] = {e.to for e in ctx.graph.edges(type="dd_details_hld")}
        findings: list[Finding] = []
        for artifact in ctx.ws.all_artifacts():
            # Why the draft skip: owner ruling 2026-12-30 — an HLD whose
            # front-matter `status` is exactly `draft` (awaiting architect
            # signoff) is exempt until promoted; missing or other status
            # values stay subject to the check. Precedent for the
            # data["status"] access: the REQ-status enum pass below.
            if artifact.type == "HLD" and artifact.data.get("status") == "draft":
                continue
            if artifact.type == "HLD" and artifact.id not in covered:
                # Parallel to §3's COV001 exemplar: what is missing, then
                # the next step (§9.3). Never fixable (§4).
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"{artifact.id} has no DD detailing it (add a DD whose "
                    f"front-matter lists hld: {artifact.id})",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodTraceDangling:
    """`dod.trace.dangling` (alias TR001): a trace that resolves to nothing is a lie."""

    id: str = "dod.trace.dangling"
    severity: str = "FAIL"
    stage: int | None = None

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per dangling edge — the cited target has no node (§3).

        Why format-only: DD-0002 DETECTS and keeps dangling edges (§4);
        this check only FORMATS Findings from them (G6 — never re-detect).
        """
        findings: list[Finding] = []
        for edge in ctx.graph.edges():
            if not edge.dangling:
                continue
            # Why the root fallback: `file` is None for spec-cited edges
            # (SpecHeader carries no path, DD-0002 §2) — the workspace root
            # is the honest fallback path, the same one the framework's
            # crash-note uses for workspace-level findings.
            findings.append(Finding(
                self.id, self.severity,
                str(edge.file) if edge.file is not None else str(ctx.ws.root),
                edge.line,
                f"{edge.frm} cites {edge.to}, which has no node in the workspace — "
                f"create {edge.to} or correct the citation",
            ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodGraphOrphan:
    """`dod.graph.orphan` (alias ORP001): nodes with zero edges of any type.

    Excludes docs/index.md and REQ-0001-adjacent meta files via
    ctx.code.ignore (G12 single-reader rule — never a re-read of .dodignore).
    """

    id: str = "dod.graph.orphan"
    severity: str = "WARN"
    stage: int | None = None

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per orphan node, exclusions consumed from ctx.code.ignore (§3).

        Why consume ctx.code.ignore (G12 single reader): exclusions never
        re-read .dodignore; they are matched with the same fnmatch idiom
        codescan uses (identical function — codescan reaches it as
        fnmatch.fnmatch), against the root-relative path. SPEC nodes are
        out of scope: SpecHeader carries no path, so a Finding could not
        honestly name a file. Degraded/empty-id artifacts never become
        nodes (G8), so they cannot orphan. Fixed kind order + sorted ids
        give deterministic output.
        """
        by_id = {a.id: a for a in ctx.ws.all_artifacts()}
        findings: list[Finding] = []
        # Why RFC is checked here (DD-0002 §10 G12): an RFC with no `req:`
        # field carries zero edges and must surface rather than orphan
        # silently. ORP001 is WARN-only, so an RFC joins the auditable
        # chain's reporting without ever blocking a gate on its own.
        # Why PERSONA joins here (DD-0003 §10 OW-19, signed off 2026-12-26):
        # the kind tuple is the silent-miss point — a PERSONA node absent
        # from it orphans silently; the same WARN-only reasoning as RFC.
        # Position: immediately after UC, PERSONA's only citing kind (the
        # §3 roll-up's child-near-parent convention, recorded in trace.py's
        # _ROLLUP_KINDS comment); the tuple order is an implementation
        # choice, never a §3 pin (DD-0003 §10's ORP001 entry).
        for kind in ("REQ", "UC", "PERSONA", "HLD", "DD", "RFC"):
            for node_id in sorted(ctx.graph.orphans(kind)):
                artifact = by_id.get(node_id)
                if artifact is None:
                    continue
                relative = artifact.path.relative_to(ctx.ws.root)
                if any(fnmatch(relative.as_posix(), pattern)
                       for pattern in ctx.code.ignore):
                    continue
                findings.append(Finding(
                    self.id, self.severity, str(artifact.path), None,
                    f"{node_id} is a {kind} node with no edges in the trace graph — "
                    f"connect it (add the missing front-matter link) or exclude it "
                    f"in .dodignore",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: DD-0003 §3
class DodIndexSentinel:
    """`dod.index.sentinel` (alias IX001): docs/index.md sentinels are unpaired."""

    id: str = "dod.index.sentinel"
    severity: str = "FAIL"
    stage: int | None = 8

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL when the index block is unpaired — begin without end (§3).

        Why unfixable: §4's fixable list is exhaustive and sync_index
        deliberately leaves an unpaired block untouched (DD-0002 §2) —
        repair is manual; the message is §3's exemplar as amended
        2026-12-23 (5afe43f), which dropped the stale --fix suggestion.
        """
        if index_state(ctx.ws) != "unpaired":
            return CheckResult(self.id, self.stage, ())
        index_path = ctx.ws.docs_dir / "index.md"
        return CheckResult(self.id, self.stage, (Finding(
            self.id, self.severity, str(index_path), None,
            "index block start without end marker — the index is broken; restore "
            "the file from git or repair the sentinel pair by hand",
        ),))


# Trace: DD-0003 §3
class DodIndexExpected:
    """`dod.index.expected` (alias IX002): a missing index only WARNs under --fix/expectation."""

    id: str = "dod.index.expected"
    severity: str = "WARN"
    stage: int | None = 8

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One fixable WARN when --fix was requested and the index is absent (§3).

        Why the --fix-only trigger: §3 as amended 5afe43f — the former
        "existing index is expected" trigger has no RunOptions surface;
        §4 lists "missing index (create)" as fixable, so the WARN carries
        fixable=True.
        """
        if index_state(ctx.ws) != "absent" or not ctx.options.fix:
            return CheckResult(self.id, self.stage, ())
        index_path = ctx.ws.docs_dir / "index.md"
        return CheckResult(self.id, self.stage, (Finding(
            self.id, self.severity, str(index_path), None,
            f"{index_path} is missing — run with --fix to create it, or create the "
            f"index by hand",
            fixable=True,
        ),))


# Trace: DD-0003 §3
class DodIndexDrift:
    """`dod.index.drift` (alias IX003): the index table differs from render_table(graph)."""

    id: str = "dod.index.drift"
    severity: str = "FAIL"
    stage: int | None = 8

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL when the table differs byte-for-byte; --fix available (§3).

        Why skip non-'ok' states: they belong to sibling checks — unpaired
        is IX001, absent is IX002; one class per canonical id, no overlap.
        """
        if index_state(ctx.ws) != "ok":
            return CheckResult(self.id, self.stage, ())
        index_path = ctx.ws.docs_dir / "index.md"
        text = index_path.read_text(encoding="utf-8")
        begin = text.find(_INDEX_BEGIN)
        end = text.find(_INDEX_END)
        # Why strip() only: sync_index writes "\n" + table + "\n" between
        # the sentinels, so strip normalizes only the sentinel-adjacent
        # newlines; interior differences (internal blank lines, trailing
        # spaces on rows) remain byte mismatches → drift (§3: byte-for-byte).
        interior = text[begin + len(_INDEX_BEGIN):end]
        if interior.strip() == render_table(ctx.graph):
            return CheckResult(self.id, self.stage, ())
        # Why fixable=True: §4 lists IX003 (rewrite table) as fixable, so
        # the message truthfully offers --fix.
        return CheckResult(self.id, self.stage, (Finding(
            self.id, self.severity, str(index_path), None,
            f"{index_path}: the index table differs from the trace graph — re-run "
            f"with --fix to rewrite it",
            fixable=True,
        ),))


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

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One finding per public def with no Trace: comment within the 3 preceding lines (§3).

        Why a check-local def pass (G11): the scanner (DD-0002) stays pure —
        its only job is collecting Trace citations — so TC001 owns def
        detection over ctx.code.files(), whose sorted, .dodignore-filtered
        output makes the finding order deterministic (HLD-0001 §9.2).
        """
        findings: list[Finding] = []
        # Why iterate files() and nothing else: the scanner already applied
        # .dodignore (G12 single reader — never re-read it here) and sorted
        # the paths; re-filtering or re-sorting in the check would duplicate
        # that contract instead of consuming it.
        for path in ctx.code.files():
            if path.name == "__init__.py":
                # §3's exclusion: package re-export stubs stay untraced (the
                # HLD `dod.code.trace` precedent), even though the scanner
                # indexes the file.
                continue
            suffix = path.suffix
            defs: list[tuple[int, str, str]] = []  # (lineno, kind, name)
            if suffix == ".py":
                lines = path.read_text(encoding="utf-8").splitlines()
                for idx, line in enumerate(lines):
                    # Why try def before class: a line can only be one or the
                    # other; the else keeps the passes mutually exclusive.
                    m = _PY_DEF_RE.match(line)
                    if m:
                        defs.append((idx + 1, "function", m.group(1)))
                    else:
                        m = _PY_CLASS_RE.match(line)
                        if m:
                            defs.append((idx + 1, "class", m.group(1)))
            elif suffix in (".ts", ".js"):
                lines = path.read_text(encoding="utf-8").splitlines()
                for idx, line in enumerate(lines):
                    m = _TSJS_DEF_RE.match(line)
                    if m:
                        defs.append((idx + 1, m.group(1), m.group(2)))
            else:
                # Defensive: the scanner only indexes .py/.ts/.js; a new
                # suffix arriving here would mean a scanner change first.
                continue
            for lineno, kind, name in defs:
                if suffix == ".py" and name.startswith("_"):
                    # Why python-only: §3 attaches the `_`-prefix privacy rule
                    # to the python clause; ts/js §3 pins every function/class
                    # as public, export variants included.
                    continue
                # Why this slice: lines[lineno-4 : lineno-1] is exactly the
                # literal 3 preceding lines — the inclusive boundary the red
                # suite pins (3 above passes, 4 above flags).
                window = lines[max(0, lineno - 4) : lineno - 1]
                # Why TRACE_RE: §2's regex is the comment contract's encoding
                # (five comment styles, id list) — never reinvent comment
                # detection, or the window would disagree with the scanner.
                if any(TRACE_RE.search(w) for w in window):
                    continue
                findings.append(Finding(
                    self.id, self.severity, str(path), lineno,
                    f"{path}:{lineno} — public {kind} `{name}` has no Trace "
                    f"comment within the 3 preceding lines — add one citing "
                    f"the artifact it implements (e.g. # Trace: UC-0001) "
                    f"directly above",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Why a line-based parser: no YAML dependency is permitted (zero runtime deps
# beyond the gherkin-official), and HLD-0001 §6's `dod:` block is flat,
# two-space-indented `key: value` — a minimal line parser is the honest
# reading of that format, not a shortcut. Returns (keys, dod_line): each key
# maps to (value text, 1-based lineno); dod_line is the `dod:` header line
# (None when the file carries no block at all).
def _read_role_block(path: Path) -> tuple[dict[str, tuple[str, int]], int | None]:
    """Parse one SKILL.md's additive `dod:` block into (keys, dod_line)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    # Why "stripped == dod:" at any column is unambiguous: §2.1's front-matter
    # subset has no nesting, so the only `dod:` line in a SKILL.md is the
    # additive block's header — the first match wins.
    dod_line: int | None = None
    keys: dict[str, tuple[str, int]] = {}
    for idx, line in enumerate(lines):
        if dod_line is None:
            if line.strip() == "dod:":
                dod_line = idx + 1
            continue
        if not line.strip():
            continue  # blank line inside the block — skip, keep scanning
        m = re.match(r"^\s+([\w-]+):\s*(.*)$", line)
        if m:
            keys[m.group(1)] = (m.group(2), idx + 1)
            continue
        # First non-blank, non-indented line ends the block (§6's shape: the
        # block is the file's tail); anything after it is out of scope.
        break
    if dod_line is None:
        return {}, None
    return keys, dod_line


# Why minimal flow-list parsing: no YAML dependency is permitted, and §6's
# format is a flat flow list (`["a", "b"]`) — this is the minimal honest
# reading. Unbalanced brackets degrade to None ("not a list"), which the
# manifest class then flags; the red suite does not pin that case.
def _parse_flow_list(value: str) -> list[str] | None:
    """Parse a §6 flow list value; None when the value is not a list."""
    stripped = value.strip()
    if not (stripped.startswith("[") and stripped.endswith("]")):
        return None  # scalar (or malformed) — not a list
    inner = stripped[1:-1]
    if not inner.strip():
        return []  # empty flow list is a valid, empty list
    items: list[str] = []
    for part in inner.split(","):
        item = part.strip()
        # Why strip one quote layer: §6's exemplar quotes each glob; a single
        # layer of matching quotes is the format's, not nested structure.
        if len(item) >= 2 and item[0] == item[-1] and item[0] in ("'", '"'):
            item = item[1:-1]
        items.append(item)
    return items


# Why first-broken-rule-wins: §3 — "One FAIL per malformed manifest, naming
# the rule broken" — contrast DodRoleSchema's per-key WARNs: a malformed file
# gets AT MOST ONE finding here, so the rules run in a fixed order and the
# first failure is returned. The fixed order also keeps the message
# deterministic for files that break several rules at once.
def _manifest_violation(
    path: Path,
    keys: dict[str, tuple[str, int]],
    dod_line: int,
) -> Finding | None:
    """First structural rule broken by one `dod:` block, or None if well-formed.

    Why reference DodRoleManifest's pinned attributes: the helper is private
    to this module and exists only for that class — reading id/severity from
    the class at call time keeps the §3 table the single source of truth.
    """
    # Rule 1 — missing required key, in _ROLE_ALLOWED_KEYS order so the
    # reported rule never depends on file layout; line = the dod: header.
    for key in _ROLE_ALLOWED_KEYS:
        if key not in keys:
            return Finding(
                DodRoleManifest.id, DodRoleManifest.severity, str(path), dod_line,
                f"{path} — dod: block is missing the required key '{key}' — "
                f"HLD-0001 §6 requires stage, may_touch, forbidden, produces",
            )
    # Rule 2 — stage must parse as an integer.
    stage_value, stage_lineno = keys["stage"]
    try:
        stage = int(stage_value.strip())
    except ValueError:
        return Finding(
            DodRoleManifest.id, DodRoleManifest.severity, str(path), stage_lineno,
            f"{path}:{stage_lineno} — 'stage' must be an integer, got "
            f"'{stage_value.strip()}' — the stage filter and containment "
            f"whitelist need an int",
        )
    # Rule 3 — stage inside 0-8 inclusive (AGENTS.md §5's stages end at 8).
    if not 0 <= stage <= 8:
        return Finding(
            DodRoleManifest.id, DodRoleManifest.severity, str(path), stage_lineno,
            f"{path}:{stage_lineno} — 'stage' {stage} is outside 0-8 — "
            f"AGENTS.md §5 stages end at 8",
        )
    # Rules 4/5 — may_touch and forbidden must be flow lists (the harness-side
    # containment whitelist is generated from them).
    for key in ("may_touch", "forbidden"):
        value, lineno = keys[key]
        if _parse_flow_list(value) is None:
            return Finding(
                DodRoleManifest.id, DodRoleManifest.severity, str(path), lineno,
                f"{path}:{lineno} — '{key}' must be a list of globs, got "
                f"'{value.strip()}' — the harness-side containment whitelist "
                f"is generated from it",
            )
    # Rule 6 — glob guard. Why defense-in-depth (§3/§10): on every supported
    # interpreter fnmatch.translate cannot raise re.error, so this class is
    # currently UNREACHABLE; the guard exists for a future Python that
    # tightens translate. Unpinned by the red suite, by design.
    for key in ("may_touch", "forbidden"):
        value, lineno = keys[key]
        for glob in _parse_flow_list(value) or []:
            try:
                translate(glob)
            except re.error:
                return Finding(
                    DodRoleManifest.id, DodRoleManifest.severity, str(path), lineno,
                    f"{path}:{lineno} — '{key}' glob '{glob}' does not compile — "
                    f"fnmatch.translate rejects its syntax — fix the glob pattern",
                )
    return None


# Trace: DD-0003 §3
class DodRoleManifest:
    """`dod.role.manifest` (alias RL001): roles/*/SKILL.md is structurally well-formed.

    Required keys present, stage in 0-8, may_touch/forbidden are lists, glob
    syntax compiles (§3). Unknown `dod:` keys are NOT this class's job: the
    2026-12-20 graduated ruling (DD-0003 §3) splits RL001 — DodRoleSchema owns
    the soft unknown-key WARN, this class is structural only.
    """

    # Severity FAIL — human ruling 2026-12-19 (G14; DD-0003 §3/§10).
    id: str = "dod.role.manifest"
    severity: str = "FAIL"
    stage: int | None = 1

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per malformed role manifest, naming the rule broken (§3).

        Why at most one finding per file: §3 — "One FAIL per malformed
        manifest" — contrast the schema class's per-key WARNs;
        _manifest_violation returns the first broken rule in fixed order.

        Why the sorted glob over roles/: determinism (HLD-0001 §9.2), and
        Path.glob on a missing roles/ yields an empty iterator — a
        docs-only/role-less repo passes without a crash (§5's
        missing-code-dir row mirrored for roles).
        """
        findings: list[Finding] = []
        for path in sorted((ctx.ws.root / "roles").glob("*/SKILL.md")):
            keys, dod_line = _read_role_block(path)
            if dod_line is None:
                # Why skip: a SKILL.md with no dod: block is a valid
                # agentskills file — the block is an ADDITIVE extension, so
                # only files that carry it are judged against it (§3,
                # unpinned; see DodRoleSchema's why-comment for the same
                # choice).
                continue
            violation = _manifest_violation(path, keys, dod_line)
            if violation is not None:
                findings.append(violation)
        return CheckResult(self.id, self.stage, tuple(findings))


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

    # Trace: DD-0003 §3
    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN per unknown `dod:` key, naming file, key, value, next step (§3).

        Why one WARN per unknown key (2026-12-20 graduated ruling): an unknown
        key breaks nothing structurally — the block still parses and the four
        required keys may all be present — so it stays the soft signal, in
        contrast DodRoleManifest's at-most-one structural FAIL per file.
        """
        findings: list[Finding] = []
        # Why skip dod-less files: a SKILL.md with no `dod:` block is a valid
        # agentskills file — the block is an ADDITIVE extension (§3, unpinned)
        # — so only files that carry the block are judged against it; a block
        # that parses to zero keys skips for the same reasoning.
        # Why sorted glob: determinism (HLD-0001 §9.2); a missing roles/ dir
        # yields an empty iterator, so role-less repos pass without a crash.
        for path in sorted((ctx.ws.root / "roles").glob("*/SKILL.md")):
            keys, _dod_line = _read_role_block(path)
            if not keys:
                continue
            # Why iterate the parsed dict: insertion order is file order, so
            # the WARN sequence never depends on walk order (§9.2).
            for key, (value, lineno) in keys.items():
                if key not in _ROLE_ALLOWED_KEYS:
                    # Why key AND value in the message (§9.3 + test pin): the
                    # human must see what the offending key holds to decide
                    # removal vs. HLD amendment. Never fixable — §4's list is
                    # exhaustive.
                    findings.append(Finding(
                        self.id, self.severity, str(path), lineno,
                        f"{path}:{lineno} — unknown dod: key '{key}: {value}' — "
                        f"HLD-0001 §6 allows exactly stage, may_touch, forbidden, "
                        f"produces; remove the key or amend the HLD",
                    ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Why a per-kind presence table: HLD-0001 §2.2's required fields beyond
# `id` — the loader enforces `id` itself (AR002), so every other §2.2 rule
# is unowned until this table (#37, DD-0003 §10). UC's `personas` joined
# with the v6 amendment: ruled 2026-12-25, human signoff 2026-12-26
# (OW-19) — §2.2's UC row lists it Required, so the OW-19 enforcement
# slice (this one) enforces presence here. PERSONA's row joins the same
# way: Required `id` + `name`, but `id` stays AR002's (the loader raises
# before an artifact exists), so `name` is this table's half.
_ARTIFACT_FIELDS: dict[str, tuple[str, ...]] = {
    "REQ": ("title", "status"),
    "UC": ("req", "status", "personas"),
    "RFC": ("req", "status"),
    "HLD": ("req", "arch", "status"),
    "DD": ("hld", "status"),
    "PERSONA": ("name",),
}

# Why compiled patterns: §2.2's format rules, in the scope #37 pins — `req`
# on UC/RFC and `hld` on DD are id-valued and zero-padded. HLD's `req` and
# every `arch` carry NO format rule (HLD's `arch` is a plain path, not an
# id — presence-only), so they are absent from this table, not exempted
# inside it. UC's `personas` joined with the v6 amendment (ruled
# 2026-12-25, human signoff 2026-12-26, OW-19): every item of the list must
# match PERSONA-\d{4} — AF002's existing item-by-item list pass (below)
# applies unchanged; resolution of the ids stays dod.trace.dangling's
# (HLD-0001 §5's dod.uc.personas row), not this table's.
_REQ_ID_RE = re.compile(r"REQ-\d{4}")
_HLD_ID_RE = re.compile(r"HLD-\d{4}")
_PERSONA_ID_RE = re.compile(r"PERSONA-\d{4}")
_ARTIFACT_FORMATS: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
    "UC": (("req", _REQ_ID_RE), ("personas", _PERSONA_ID_RE)),
    "RFC": (("req", _REQ_ID_RE),),
    "DD": (("hld", _HLD_ID_RE),),
}

# Why this set: §2.2's REQ row, with the D-β ruling — the status enum is
# REQ's alone (UC status is PRESENCE ONLY; the deferred dod.req.status
# vocabulary is subsumed here, D3). The priority enum that shared this
# comment is RETIRED (DD-0003 §10, owner ruling 2026-12-29): `priority`
# left the artifact schema and this check's scope — not required, and any
# value present is silently ignored (the unknown-field WARN half of §2.2 is
# D2 — deferred and unbuilt) — so status is the only enum left.
_REQ_STATUS_VALUES: tuple[str, ...] = ("draft", "approved", "deprecated")

# Why a single-valued-field map: §2.2's RFC/DD rows — exactly one `req`
# (RFC) / `hld` (DD) value, the ARCH §4.1 single-parent rule (D1,
# DD-0003 §10). Same rule family, same short codes AF001-AF004.
_ARTIFACT_SINGLE: dict[str, str] = {"RFC": "req", "DD": "hld"}


# Trace: DD-0003 §10 (#37)
class DodArtifactFields:
    """`dod.artifact.fields` (#37): §2.2 field rules — presence, format, enum, cardinality.

    Short codes AF001-AF004 (DD-0003-internal aliases, §10 mapping table):
    AF001 missing-required, AF002 format, AF003 enum, AF004 cardinality.
    The codes are named in comments only — findings carry the canonical
    id, never a short code (G1-a).
    """

    # Severity FAIL — HLD-0001 §2.2/:70 ("missing required -> FAIL"); #37
    # owner ruling 2026-12-24/25 (DD-0003 §10).
    id: str = "dod.artifact.fields"
    severity: str = "FAIL"
    # Why stage None: G9 — cross-cutting, runs via `all` (HLD-0001 §5's
    # "—" stage); the run_all equality filter cannot represent a "—".
    stage: int | None = None

    # Why a classmethod, unlike the 18 sibling checks' instance method: #37's
    # fixtures call the check on the CLASS (`DodArtifactFields.run(ctx)`), so
    # `run` must bind at class level. The framework path is unaffected —
    # register_all() registers an instance and run_all() calls instance.run,
    # which a classmethod serves identically, and cls.id/cls.severity/cls.stage
    # resolve to the same class attributes the Check protocol reads.
    # Trace: DD-0003 §10 (#37)
    @classmethod
    def run(cls, ctx: GateContext) -> CheckResult:
        """One FAIL per §2.2 field-rule break, in four fixed passes per artifact.

        Why the artifact layer is the only input: the check reads front
        matter alone, so the Graph is irrelevant and never touched. Files
        without front matter (or with a degraded block) never become
        artifacts — the loader's AR002/WA001 channels own them (ws.problems
        / warnings), so this check neither consumes nor duplicates that
        channel (G6: one channel, one finding).
        """
        findings: list[Finding] = []
        # Why one path-sorted walk: all_artifacts() is sorted, so finding
        # order never depends on directory order (HLD-0001 §9.2); within a
        # file the four passes run in fixed order (AF001 -> AF004) and each
        # iterates its fixed table, so a file breaking several rules
        # reports them deterministically.
        for artifact in ctx.ws.all_artifacts():
            required = _ARTIFACT_FIELDS.get(artifact.type)
            if required is None:
                # Why skip: only the kinds §2.2 gives a row to — this
                # table's six (PERSONA joined with the v6 amendment,
                # signed off 2026-12-26, OW-19) — are in scope;
                # ARCH/STD/index files and degraded (empty-type) artifacts
                # carry no row here and stay silent.
                continue
            data = artifact.data
            # AF001 — missing required fields, in table order so the report
            # never depends on file layout. fixable stays False: §4's list
            # is exhaustive and a missing field is intent the tool cannot
            # invent.
            for field in required:
                if field not in data:
                    findings.append(Finding(
                        cls.id, cls.severity, str(artifact.path), None,
                        f"{artifact.id}: front matter is missing required "
                        f"field '{field}' — HLD-0001 §2.2 requires '{field}' "
                        f"on every {artifact.type} — add it to the "
                        f"front-matter block",
                    ))
            # AF002 — format: id-valued fields must be zero-padded ids. A
            # list value is checked item-by-item (the parser's own shape for
            # inline/block lists); resolution to an existing artifact is
            # dod.trace.dangling's, not this check's (guardrail, #37).
            for field, pattern in _ARTIFACT_FORMATS.get(artifact.type, ()):
                if field not in data:
                    continue  # AF001 already reported the absence
                value = data[field]
                values = value if isinstance(value, list) else (value,)
                for item in values:
                    if pattern.fullmatch(item) is None:
                        findings.append(Finding(
                            cls.id, cls.severity, str(artifact.path), None,
                            f"{artifact.id}: front-matter field '{field}' is "
                            f"'{item}', which does not match {pattern.pattern} "
                            f"— use the zero-padded id form",
                        ))
            # AF003 — enums. The status enum is REQ's alone (D-β: UC status
            # is presence-only; the deferred dod.req.status vocabulary is
            # subsumed here, D3). The priority enum that used to share this
            # pass is RETIRED (DD-0003 §10, owner ruling 2026-12-29): not
            # required, and a `priority:` line present with any value is
            # silently ignored (the unknown-field WARN half of §2.2 is D2 —
            # deferred and unbuilt), so no priority branch exists here.
            if artifact.type == "REQ" and "status" in data:
                status_value = data["status"]
                if status_value not in _REQ_STATUS_VALUES:
                    findings.append(Finding(
                        cls.id, cls.severity, str(artifact.path), None,
                        f"{artifact.id}: front-matter field 'status' is "
                        f"'{status_value}', which is outside the allowed set "
                        f"({', '.join(_REQ_STATUS_VALUES)}) — use one of them",
                    ))
            # AF004 — cardinality (D1): the single-parent rule, exactly one
            # value on RFC's `req` and DD's `hld`. A scalar is single-valued
            # by definition; only a list can break the rule.
            single_field = _ARTIFACT_SINGLE.get(artifact.type)
            if single_field is not None and single_field in data:
                value = data[single_field]
                if isinstance(value, list) and len(value) != 1:
                    findings.append(Finding(
                        cls.id, cls.severity, str(artifact.path), None,
                        f"{artifact.id}: front-matter field '{single_field}' "
                        f"carries {len(value)} values — HLD-0001 §2.2 "
                        f"(ARCH §4.1 single-parent) allows exactly one — "
                        f"keep one value",
                    ))
        return CheckResult(cls.id, cls.stage, tuple(findings))


# Why this exact regex: DD-0003 §10's 2026-12-26 TS001 ruling — pytest
# skip/xfail markers are line-anchored decorator syntax, so the pattern is
# anchored at the decorator position (the leading whitespace covers marks
# indented inside a class body), the two marker names are matched exactly
# (`skipif` is a different marker and stays out: the ruling is marker
# detection only — no execution, no test-semantics parsing), and the
# trailing \b keeps `skip` from matching inside a longer word.
_TEST_SKIP_XFAIL_MARKER_RE = re.compile(
    r"^\s*@pytest\.mark\.(?P<marker>skip|xfail)\b")


# Trace: DD-0003 §10 (TS001)
class DodTestNoSkipXfail:
    """`dod.test.no-skip-xfail` (alias TS001): no skip/xfail markers under tests/.

    AGENTS.md §7's "no skipped, flaky, or deleted tests" line, mechanised
    for UC-0003-S3's goalpost-move path (owner ruling 2026-12-26): one
    FAIL per pytest skip/xfail marker found under `tests/`, naming
    file:line; a clean suite passes; non-skip marks (e.g. parametrize) are
    not flagged. S3's other half — flagging writes outside a role's scope
    as containment violations — is harness-level policy, owner-deferred
    and out of dod's mechanical scope (§10).
    """

    # Canonical id — HLD-0001 §5 row; the 15th coined name against OW-05's
    # binding 14, approved by owner ruling 2026-12-26 (DD-0003 §10).
    id: str = "dod.test.no-skip-xfail"
    # Severity FAIL — HLD-0001 §5 (sev F): the S3 scenario says the gate
    # FAILS, because marking a failing test skipped/xfail is exactly the
    # goalpost-move the scenario refuses.
    severity: str = "FAIL"
    # Why stage 6: synthesis — markers are written while tests are being
    # synthesised; HLD-0001 §5 stages the row like TC001's (§3).
    stage: int | None = 6

    # Trace: DD-0003 §10 (TS001)
    def run(self, ctx: GateContext) -> CheckResult:
        """One FAIL per skip/xfail marker line under <root>/tests (§10 ruling).

        Why a check-local walk and not the code scanner: the scanner is
        Trace-citation-only (G11) and owns .dodignore as its single reader
        (G12); TS001's tree is the workspace root's tests/ itself, and the
        ruling's mechanism is a check-local regex over it — no test
        execution, no collection, no test-semantics parsing. Sorted walk
        so finding order never depends on directory order (HLD-0001 §9.2);
        within a file, line order is the report order.
        """
        findings: list[Finding] = []
        tests_dir = ctx.ws.root / "tests"
        # Why the is_dir guard: a workspace without a tests/ tree
        # (docs-only, or the CLI's drift fixtures) has nothing to flag —
        # silence, never a crash and never an invented finding.
        if not tests_dir.is_dir():
            return CheckResult(self.id, self.stage, ())
        for path in sorted(tests_dir.rglob("*.py")):
            lines = path.read_text(encoding="utf-8").splitlines()
            for lineno, line in enumerate(lines, start=1):
                match = _TEST_SKIP_XFAIL_MARKER_RE.match(line)
                if match is None:
                    continue
                findings.append(Finding(
                    self.id, self.severity, str(path), lineno,
                    f"{path}:{lineno} — pytest {match.group('marker')} "
                    f"marker under tests/ — AGENTS.md §7 forbids "
                    f"skipped/xfail tests (UC-0003-S3: silencing a failure "
                    f"with a marker is the refused goalpost-move) — remove "
                    f"the marker and make the test pass",
                ))
        return CheckResult(self.id, self.stage, tuple(findings))


# Trace: UC-0016
class DodInstallWired:
    """`dod.install.wired`: an installed dod whose AGENTS.md wiring is absent or broken.

    Why WARN and never FAIL (HLD-0004 D6, FR-8/AC-9): the unwired state is a
    completion hint, not a defect — the checks still run and report, and the
    exit code is unaffected. A FAIL here would block a project that merely
    has not finished installing.
    Why the check body is a pure delegation to contract.wiring_state():
    DD-0009 §1 — the read side (contract.py) owns every file read the check
    needs (ownership manifest, pointer lines, named-but-absent paths); the
    check only composes the state into findings and never re-reads the tree
    itself (ARCH §3: gates stay pure; contract is the L1-read substrate the
    gates layer MAY import).
    """

    # Canonical id — HLD-0004 D6; the public contract is the id (G1-a).
    id: str = "dod.install.wired"
    # Severity WARN — D6: "WARN never blocks (FR-8/AC-9)".
    severity: str = "WARN"
    # Why stage None: stage-less (HLD-0004 D6: "runs at every named stage and
    # under `all`") — the G9 idiom the stage-less siblings use (DodFmLoad,
    # DodTraceDangling): a stage number would hide the check from some runs.
    stage: int | None = None

    # Trace: UC-0016
    def run(self, ctx: GateContext) -> CheckResult:
        """One WARN at most per run, for the three wiring states that warrant one.

        Why the verdicts decompose this way (HLD-0004 §2.4, pinned by
        test_install_wired.py): not installed → ZERO findings (a project
        that never installed dod is never nagged — this repo's own tree
        stays silent); installed + wired → zero findings (the happy path,
        ANY surrounding prose around the pointer); installed + pointer
        absent → ONE WARN carrying the completion instructions verbatim —
        the canonical line AND the `dod install` alternative (§2.4 names
        both remedies); installed + pointer naming an absent dod/*.md →
        ONE WARN naming each missing path + the fix hint (repair the line
        or re-run `dod install`). The verdict vocabulary has no SKIP/N-A
        state, so "not installed" IS the zero-findings result (the
        DodIndexExpected-without---fix precedent).
        """
        state = wiring_state(ctx.ws.root)
        agents_path = str(ctx.ws.root / "AGENTS.md")
        if not state.installed:
            return CheckResult(self.id, self.stage, ())
        if not state.pointer_present:
            return CheckResult(self.id, self.stage, (Finding(
                self.id, self.severity, agents_path, None,
                "dod contract files are installed, but the integration is "
                "not wired — AGENTS.md has no pointer line; add this line "
                f"to it:\n  {CANONICAL_POINTER_LINE}\n"
                "or run 'dod install' to wire it for you",
            ),))
        if state.missing:
            missing = ", ".join(state.missing)
            return CheckResult(self.id, self.stage, (Finding(
                self.id, self.severity, agents_path, None,
                f"the pointer in AGENTS.md names {missing}, which is absent "
                "from the project — repair the pointer line to name paths "
                "that exist, or re-run 'dod install' to restore the "
                "contract files",
            ),))
        return CheckResult(self.id, self.stage, ())


# Trace: DD-0003 §3
def register_all() -> None:
    """Register every substrate check — the CLI (DD-0004) calls this at startup.

    Why explicit (G10): import-time registration would pollute the global
    registry during pytest collection; this repo keeps a conftest-free tree
    (file-local fixtures — STD-0001 §7), so nothing can undo the pollution
    between tests.
    Why this module's 20 only: collateral checks (DD-0005/6/7) register
    through collateral_checks' own startup wiring; the CLI calls both.
    """
    # Why an explicit tuple: G10's point — adding a check is a conscious
    # edit HERE, so a new check that is not listed silently never runs
    # (the registry smoke test is the tripwire). Tuple order is irrelevant:
    # registry() sorts by id at call time (HLD-0001 §9.2 rule 5).
    for cls in (
        DodFmLoad,
        DodFmDegraded,
        DodIdIntegrity,
        DodUcCoverage,
        DodUcNoReq,
        DodSpecFilePerUc,
        DodSpecParse,
        DodDesignHldPerReq,
        DodDesignDdPerHld,
        DodTraceDangling,
        DodGraphOrphan,
        DodIndexSentinel,
        DodIndexExpected,
        DodIndexDrift,
        DodCodeTracePublic,
        DodRoleManifest,
        DodRoleSchema,
        DodArtifactFields,
        DodTestNoSkipXfail,
        DodInstallWired,
    ):
        register(cls())
