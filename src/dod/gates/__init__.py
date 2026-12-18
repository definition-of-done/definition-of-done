# Trace: DD-0003 §1
"""The gate framework: Check protocol, registry, and run loop (DD-0003 §1).

Why: `dod check` builds one GateContext per run and executes every registered
check against it, collecting Findings; collateral checks (DD-0005/6/7) register
through this same framework. This file is the slice-b skeleton: the pure-data
shapes below are REAL, while `register`/`registry`/`run_all` raise
NotImplementedError until slice DD-0003e — the DD-0001e/DD-0002b precedent:
red tests must fail behaviourally, never at import.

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
# (repo keeps no conftest.py).
_REGISTRY: list[Check] = []


# Trace: DD-0003 §1
def register(check: Check) -> None:
    """Add `check` to the registry; a duplicate id raises DuplicateCheckError.

    Stub: the registry itself lands with slice DD-0003e (DD-0003 §1).
    """
    raise NotImplementedError("DD-0003e: register (DD-0003 §1)")


# Trace: DD-0003 §1
def registry() -> tuple[Check, ...]:
    """Every registered check, sorted by id — deterministic order (DD-0003 §1).

    Stub: lands with slice DD-0003e.
    """
    raise NotImplementedError("DD-0003e: registry (DD-0003 §1)")


# Trace: DD-0003 §1
def run_all(ctx: GateContext) -> list[CheckResult]:
    """Run every check matching `ctx.options.stage`, in registry order.

    A check runs when `check.stage is None or check.stage == ctx.options.stage`;
    a crashing check becomes one crash-note FAIL finding and never aborts the
    other checks (HLD-0001 §9.1, DD-0003 §1). Stub: lands with slice DD-0003e.
    """
    raise NotImplementedError("DD-0003e: run_all (DD-0003 §1)")
