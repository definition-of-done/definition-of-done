# Trace: DD-0003 §1
"""The gate framework: Check protocol, registry, and run loop (DD-0003 §1).

Why: `dod check` builds one GateContext per run and executes every registered
check against it, collecting Findings; collateral checks (DD-0005/6/7) register
through this same framework. Implemented by slice DD-0003e: the registry sorts
by id (registration order never leaks into run order — HLD-0001 §9.2 rule 5),
a duplicate id crashes loudly at registration time, and a crashing check
becomes exactly one crash-note FAIL finding without aborting its siblings
(HLD-0001 §9.1, DD-0003 §1/§5).

Why explicit registration, not import-time (gap G10): pytest collects every
test file before running any test, so import-time registration would pollute
the global registry with stub checks in tests, and this repo keeps a
conftest-free tree (file-local fixtures — STD-0001 §7), so no fixture hook
exists to undo the pollution. The CLI (DD-0004) calls `checks.register_all()`
at startup instead — the same observable effect, with a clean registry for
tests.

Check ids are the canonical dotted `dod.*` names (2026-12-18 human decision,
G1-a); the mapping table in DD-0003 §10 is the only place the short codes
(FM0xx…RL001) appear, as DD-0003-internal aliases.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Protocol

from dod.codescan import CodeIndex
from dod.collection import SpecHeader, Workspace
from dod.errors import DodError
from dod.trace import TraceGraph

__all__ = [
    "SEVERITY_RANK",
    "Check",
    "CheckResult",
    "DuplicateCheckError",
    "Finding",
    "GateContext",
    "RunOptions",
    "register",
    "registry",
    "run_all",
]


# Why: severity ordering as data — one place defines WARN < FAIL so checks and
# the CLI never compare severity strings ad hoc (DD-0003 §1).
# Trace: DD-0003 §1
SEVERITY_RANK: dict[str, int] = {"WARN": 0, "FAIL": 1}


# Trace: DD-0003 §1
@dataclass(frozen=True)
class Finding:
    """One reported problem: what, where, how bad, how to fix (DD-0003 §1).

    Why frozen: findings are pure values, compared and sorted deterministically
    (HLD-0001 §9.2) — nothing mutates a finding after it is raised.
    """

    check: str
    severity: str
    path: str
    line: int | None
    message: str
    fixable: bool = False


# Trace: DD-0003 §1
@dataclass(frozen=True)
class CheckResult:
    """One check's outcome: its canonical id, stage, and findings (DD-0003 §1)."""

    check_id: str
    stage: int | None
    findings: tuple[Finding, ...]

    # Trace: DD-0003 §1
    @property
    def ok(self) -> bool:
        """True when no finding has severity FAIL (DD-0003 §1)."""
        return not any(f.severity == "FAIL" for f in self.findings)


# Trace: DD-0003 §1
class Check(Protocol):
    """One gate check (DD-0003 §1).

    Why a Protocol: checks satisfy this shape structurally — collateral checks
    (DD-0005/6/7) register without importing or subclassing the framework, so
    the registry stays open and the framework is unaffected.
    """

    id: str
    severity: str
    stage: int | None

    def run(self, ctx: GateContext) -> CheckResult: ...


# Trace: DD-0003 §1
@dataclass(frozen=True)
class RunOptions:
    """One `dod check` run's knobs (DD-0003 §1, gap G3).

    Why these four: §1 pins the field names only (stage, fix, only, json); the
    types and defaults here are the data-shape reading — CLI flags remain
    DD-0004's, and slice i verifies this shape against the tests.
    """

    stage: int | None = None
    fix: bool = False
    only: tuple[str, ...] = ()
    json: bool = False


# Trace: DD-0003 §1
@dataclass(frozen=True)
class GateContext:
    """Everything a check may read, built once per `dod check` run (DD-0003 §1).

    Why frozen dataclass: the repo idiom for pure data shapes (Edge,
    SpecHeader precedent) — b.plan listed "GateContext construction" as a stub,
    but amended §1 defines it as a plain attribute class and construction is
    zero-logic, so the shape is REAL here. `collateral` (DD-0005/6/7) is
    deferred: the registry is open, the framework is unaffected (gap G3).
    """

    ws: Workspace
    graph: TraceGraph
    specs: list[SpecHeader]
    code: CodeIndex
    options: RunOptions


# Trace: DD-0003 §1
class DuplicateCheckError(DodError):
    """A check id is already in the registry (DD-0003 §1, gap G8).

    Why module-local: `errors.py` is DD-0001-owned and gains no classes — the
    TraceBuildError precedent (DD-0002 G6). Check ids are public surface, so a
    silent collision would make CI results depend on import order; the registry
    crashes loudly in dev the first time someone adds a bad check.
    """


# Module-private backing store for register()/registry() (DD-0003 §1 sketch); the
# file-local hermeticity fixture in tests/unit/test_gates.py snapshots/restores it
# (repo keeps no conftest.py). No second module-level store exists on purpose:
# anything else would leak between tests, since the fixture restores _REGISTRY
# alone.
_REGISTRY: list[Check] = []


def _defining_file(check: Check) -> str:
    """The file the check's class is defined in (DD-0003 §1: a duplicate's message names files).

    Why the defining module and not the register() call site: it needs no
    side-state (the test fixture snapshots/restores only _REGISTRY — a second
    store would leak between tests), and in this repo the two coincide: every
    canonical check is defined AND registered from checks.py (G10's
    register_all()), and test stubs from their own module. Falls back to the
    bare module name when the module has no __file__ (builtins, namespace
    packages).
    """
    cls = type(check)
    module = sys.modules.get(cls.__module__)
    if module is None:
        return cls.__module__
    path = getattr(module, "__file__", None)
    return path if isinstance(path, str) else cls.__module__


# Trace: DD-0003 §1
def register(check: Check) -> None:
    """Add `check` to the registry; a duplicate id raises DuplicateCheckError.

    Why a linear scan: ids are unique by this rule, so the first match is the
    only existing registration — the crash is deterministic no matter when
    the first check was added, and the message names both files per §1/§9.3
    (what/where/next: a silent collision would make results depend on import
    order; rename one check).
    """
    for existing in _REGISTRY:
        if existing.id == check.id:
            raise DuplicateCheckError(
                f"duplicate check id: '{check.id}' is already registered — "
                f"the existing check is defined in {_defining_file(existing)} "
                f"and the new one in {_defining_file(check)}; check ids are "
                f"public surface (HLD-0001 §5), so a silent collision would "
                f"make results depend on import order — rename one of the "
                f"checks so every id is unique"
            )
    _REGISTRY.append(check)


# Trace: DD-0003 §1
def registry() -> tuple[Check, ...]:
    """Every registered check, sorted by id — deterministic order (DD-0003 §1).

    Why sort at call time: ids are unique (register enforces it), so the
    sorted tuple is total and stable across calls, and registration order
    never leaks into run order (HLD-0001 §9.2 rule 5).
    """
    return tuple(sorted(_REGISTRY, key=lambda check: check.id))


def _crash_note(check: Check, ctx: GateContext, exc: Exception) -> Finding:
    """One crash-note FAIL finding for a check whose run() raised (DD-0003 §1, §5).

    Why this message shape: HLD-0001 §9.3's crash-note standard — what (the
    check crashed: a tool bug, not a problem with the user's workspace),
    where (check id + workspace path), next step (the rest of the report was
    still written; file a bug at the project tracker); `{exc!r}` is appended
    as detail, never the message itself. Severity is pinned FAIL here: a
    crashed check fails the run (§9.1) regardless of the check's own severity.
    """
    return Finding(
        check=check.id,
        severity="FAIL",
        path=str(ctx.ws.root),
        line=None,
        message=(
            f"check {check.id} crashed — this is a tool bug, not a problem "
            f"with your workspace (workspace: {ctx.ws.root}); the rest of "
            f"the report was still written; file a bug at the project "
            f"tracker with this output: {exc!r}"
        ),
    )


# Trace: DD-0003 §1
def run_all(ctx: GateContext) -> list[CheckResult]:
    """Run every check matching `ctx.options.stage`, in registry order.

    A check runs when `ctx.options.stage is None` — no filter, every registered
    check runs (2026-12-23 ruling: stage=None means "all", G12, DD-0004 §8;
    HLD §5) — or when `check.stage is None or check.stage ==
    ctx.options.stage` (DD-0003 §1); a crashing check becomes one crash-note
    FAIL finding and never aborts the other checks (HLD-0001 §9.1, DD-0003 §5's
    check-raises row). Non-crashing checks' results are used as-is.
    """
    results: list[CheckResult] = []
    for check in registry():
        if ctx.options.stage is None or check.stage is None or check.stage == ctx.options.stage:
            try:
                results.append(check.run(ctx))
            except Exception as exc:
                # Why Exception, not BaseException: KeyboardInterrupt and
                # SystemExit are not exceptions from a check — they must stay
                # real tracebacks (errors.py's own rule). "Every exception"
                # in §1 reads as every Exception subclass, which is what the
                # test's RuntimeError exercises.
                results.append(
                    CheckResult(
                        check_id=check.id,
                        stage=check.stage,
                        findings=(_crash_note(check, ctx, exc),),
                    )
                )
    return results
