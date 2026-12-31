# Trace: UC-0001
"""Failing tests for the gate framework — DD-0003 §1 and §5's check-raises row.

Why: `dod check` is a list of CheckResults built by the registry + run_all
contract; this suite pins that contract before slice DD-0003e implements it.
Red must be behavioural — the slice-b stubs' NotImplementedError surfacing in
test bodies, never an import or collection error (DD-0001e/DD-0002c precedent).
The data-shape tests (CheckResult.ok, RunOptions, GateContext) are green by
design: slice b made those REAL per the §1 sketch, so only the registry,
run_all, and crash-isolation behaviour is red here.

Scenario coverage: @UC-0001 — gate pass/fail is decided by exactly this
contract (registry order, stage filter, crash isolation); DD-0003 §6 names
UC-0001 (gate pass/fail) as the framework's spec anchor.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import fields
from pathlib import Path

import pytest

from dod.codescan import CodeIndex
from dod.collection import SpecHeader, Workspace
from dod.errors import DodError
from dod.gates import (
    _REGISTRY,
    CheckResult,
    DuplicateCheckError,
    Finding,
    GateContext,
    RunOptions,
    register,
    registry,
    run_all,
)
from dod.trace import TraceGraph


@pytest.fixture(autouse=True)
def _restore_registry() -> Iterator[None]:
    """Snapshot dod.gates._REGISTRY before each test; restore it after.

    Why file-local and autouse: the repo keeps no conftest.py (STD-0001 §7),
    and every behavioural test here registers TST stubs through register().
    Without snapshot/restore a leaky test would change what later tests see,
    and the real registry (the CLI's register_all() target) must stay clean
    of test checks (gap G10). The in-place restore keeps the module-level
    list's identity — nothing else ever rebinds it.
    """
    saved = list(_REGISTRY)
    yield
    _REGISTRY[:] = saved


class _TstCheck:
    """A minimal structural Check for framework tests (DD-0003 §1).

    Why hand-rolled with recorded state: the registry is id-agnostic, so
    tests need cheap, inspectable stubs — this one counts run() calls (the
    stage-filter and crash-isolation assertions) and either returns canned
    findings or raises a canned exception. TST-prefixed ids on purpose:
    canonical dod.* ids belong to slices g/h, not to framework tests.
    """

    def __init__(
        self,
        check_id: str,
        *,
        severity: str,
        stage: int | None,
        findings: tuple[Finding, ...] = (),
        raises: BaseException | None = None,
    ) -> None:
        self.id = check_id
        self.severity = severity
        self.stage = stage
        self._findings = findings
        self._raises = raises
        self.runs = 0

    # Trace: UC-0001
    def run(self, ctx: GateContext) -> CheckResult:
        self.runs += 1
        if self._raises is not None:
            raise self._raises
        return CheckResult(check_id=self.id, stage=self.stage, findings=self._findings)


def _finding(check_id: str, severity: str) -> Finding:
    """One canned Finding for CheckResult shape tests (DD-0003 §1).

    Why canned: `.ok` reads only severity, so path/line/message carry no
    contract weight here — the cheapest valid values keep the tests about
    the property under test.
    """
    return Finding(
        check=check_id,
        severity=severity,
        path="docs/TST.md",
        line=1,
        message="canned finding for shape tests",
    )


def _make_ctx(tmp_path: Path, *, stage: int | None = None) -> GateContext:
    """Build a minimal REAL GateContext for run_all tests (DD-0003 §1).

    Why minimal: the contract under test is registry/filter/order/crash
    isolation — not what checks read — so every field gets the cheapest
    real value that constructs: Workspace over tmp_path, empty TraceGraph,
    one SpecHeader, a bare CodeIndex, RunOptions.
    """
    header = SpecHeader(id="TST-UC-0001", uc="UC-0001", reqs=["REQ-0001"])
    return GateContext(
        ws=Workspace(tmp_path),
        graph=TraceGraph(),
        specs=[header],
        code=CodeIndex(),
        options=RunOptions(stage=stage),
    )


# --------------------------------------------------------------- registry: register/registry


# Trace: UC-0001
def test_register_accepts_check_and_registry_returns_it() -> None:
    # Why: explicit registration is the contract (gap G10) — the CLI calls
    # register_all() at startup; tests register TST stubs through the same
    # register() and read them back through registry().
    check = _TstCheck("TST.alpha", severity="FAIL", stage=None)
    register(check)
    assert [c.id for c in registry()] == ["TST.alpha"]


# Trace: UC-0001
def test_registry_returns_checks_sorted_by_id() -> None:
    # Why: sorted-by-id is the determinism rule (DD-0003 §1) — registration
    # order must never leak into run order (HLD-0001 §9.2 rule 5).
    register(_TstCheck("TST.zulu", severity="FAIL", stage=None))
    register(_TstCheck("TST.alpha", severity="FAIL", stage=None))
    register(_TstCheck("TST.mike", severity="FAIL", stage=None))
    assert [c.id for c in registry()] == ["TST.alpha", "TST.mike", "TST.zulu"]


# Trace: UC-0001
def test_registry_is_stable_across_calls() -> None:
    # Why: registry() is a read-only surface — repeated calls must return
    # the same tuple (DD-0003 §1: "sorted by id, deterministic"), so nothing
    # mutates it between calls.
    register(_TstCheck("TST.beta", severity="FAIL", stage=None))
    first = registry()
    second = registry()
    assert isinstance(first, tuple)
    assert first == second


# Trace: UC-0001
def test_register_duplicate_id_raises_duplicate_check_error() -> None:
    # Why: check ids are public surface (HLD-0001 §5); a silent collision
    # would make CI results depend on import order, so the second
    # registration of the same id crashes loudly in dev (DD-0003 §1, G8).
    register(_TstCheck("TST.alpha", severity="FAIL", stage=None))
    with pytest.raises(DuplicateCheckError) as excinfo:
        register(_TstCheck("TST.alpha", severity="FAIL", stage=None))
    # Why markers not full text: §9.3 requires the message to name both
    # registrations; the offending id is the offending content they share.
    assert "TST.alpha" in str(excinfo.value)


# Trace: UC-0001
def test_duplicate_check_error_is_dod_error() -> None:
    # Why: the CLI catches the DodError base class only; the hierarchy is
    # contractual (DD-0001 §5, DD-0003 §1 G8 — module-local subclass).
    assert issubclass(DuplicateCheckError, DodError)


# --------------------------------------------------------------- CheckResult.ok (real shape)


# Trace: UC-0001
def test_check_result_ok_is_true_for_zero_findings() -> None:
    # Why: §1 defines ok as "no FAIL findings" — the empty case is ok.
    result = CheckResult(check_id="TST.ok", stage=None, findings=())
    assert result.ok is True


# Trace: UC-0001
def test_check_result_ok_is_true_for_warn_only_findings() -> None:
    # Why: §1 — WARN findings do not fail the gate; only FAIL does.
    result = CheckResult(
        check_id="TST.warn",
        stage=None,
        findings=(_finding("TST.warn", "WARN"), _finding("TST.warn", "WARN")),
    )
    assert result.ok is True


# Trace: UC-0001
def test_check_result_ok_is_false_when_any_fail_finding_present() -> None:
    # Why: §1 — one FAIL finding anywhere fails the result, even alongside
    # WARN findings.
    result = CheckResult(
        check_id="TST.fail",
        stage=None,
        findings=(_finding("TST.fail", "WARN"), _finding("TST.fail", "FAIL")),
    )
    assert result.ok is False


# --------------------------------------------------------------- run_all: stage filter


# Trace: UC-0001
def test_run_all_runs_check_whose_stage_matches_options_stage(tmp_path: Path) -> None:
    # Why: §1's filter is equality — a check runs when its stage equals the
    # run's stage.
    check = _TstCheck("TST.stage2", severity="FAIL", stage=2)
    register(check)
    results = run_all(_make_ctx(tmp_path, stage=2))
    assert [r.check_id for r in results] == ["TST.stage2"]
    assert check.runs == 1


# Trace: UC-0001
def test_run_all_skips_check_whose_stage_differs_from_options_stage(tmp_path: Path) -> None:
    # Why: the other half of §1's iff — a stage-mismatched check does not
    # run and contributes no result.
    check = _TstCheck("TST.stage2", severity="FAIL", stage=2)
    register(check)
    results = run_all(_make_ctx(tmp_path, stage=3))
    assert results == []
    assert check.runs == 0


# Trace: UC-0001
def test_run_all_runs_stage_none_check_at_every_stage(tmp_path: Path) -> None:
    # Why: stage None means "every stage" (G9 — the equality filter cannot
    # represent a range); ID001-style integrity checks depend on this.
    check = _TstCheck("TST.every", severity="WARN", stage=None)
    register(check)
    run_all(_make_ctx(tmp_path, stage=0))
    run_all(_make_ctx(tmp_path, stage=8))
    assert check.runs == 2


# Trace: UC-0001
def test_run_all_with_stage_none_runs_every_registered_check(tmp_path: Path) -> None:
    # Why: G12, human ruling 2026-12-23 (DD-0004 §8) — options.stage=None is
    # "no filter — run everything" per HLD §5 ("`all` runs everything"), not
    # "stage-less checks only". Red owned by DD-0004 slice h; flips green with
    # the one-line special case in src/dod/gates/__init__.py.
    register(_TstCheck("TST.stage6", severity="FAIL", stage=6))
    register(_TstCheck("TST.stage2", severity="FAIL", stage=2))
    results = run_all(_make_ctx(tmp_path, stage=None))
    assert {r.check_id for r in results} == {"TST.stage6", "TST.stage2"}


# --------------------------------------------------------------- run_all: order


# Trace: UC-0001
def test_run_all_returns_results_in_registry_id_order(tmp_path: Path) -> None:
    # Why: §1 pins execution to registry order (id-sorted), so report order
    # never depends on registration order — registered zulu-then-alpha here.
    register(_TstCheck("TST.zulu", severity="FAIL", stage=None))
    register(_TstCheck("TST.alpha", severity="FAIL", stage=None))
    results = run_all(_make_ctx(tmp_path, stage=None))
    assert [r.check_id for r in results] == ["TST.alpha", "TST.zulu"]


# --------------------------------------------------------------- run_all: crash isolation


# Trace: UC-0001
def test_run_all_crashed_check_becomes_crash_note_and_neighbors_still_run(
    tmp_path: Path,
) -> None:
    # Why: HLD-0001 §9.1 — a crashed check is an internal error: one
    # crash-note FAIL finding (never a traceback, never an aborted run)
    # while siblings keep going; the message follows §9.3's crash-note
    # standard, so the tests assert its markers (what/where/next step plus
    # the {exc!r} detail), never the full text.
    crashing = _TstCheck(
        "TST.crash", severity="FAIL", stage=None, raises=RuntimeError("boom")
    )
    before = _TstCheck("TST.aaa", severity="FAIL", stage=None)
    after = _TstCheck("TST.zzz", severity="FAIL", stage=None)
    register(before)
    register(crashing)
    register(after)

    results = run_all(_make_ctx(tmp_path, stage=None))

    assert [r.check_id for r in results] == ["TST.aaa", "TST.crash", "TST.zzz"]
    assert before.runs == 1
    assert after.runs == 1
    crash = results[1]
    assert len(crash.findings) == 1  # exactly one finding, per §5's row
    finding = crash.findings[0]
    assert finding.severity == "FAIL"
    assert finding.check == "TST.crash"
    assert crash.ok is False  # a crashed check fails the run (§9.1)
    message = finding.message
    assert "TST.crash" in message  # where: the check id
    assert str(tmp_path) in message  # where: the workspace path
    assert "tool bug" in message  # what: framing — not the user's workspace
    assert "file a bug" in message  # next step: the escalation path
    assert "RuntimeError('boom')" in message  # {exc!r} appended as detail


# --------------------------------------------------------------- RunOptions / GateContext


# Trace: UC-0001
def test_run_options_defaults_are_constructible_without_args() -> None:
    # Why: §1 pins RunOptions to stage/fix/only/json as data shape only
    # (CLI flags are DD-0004's, G3); all four must default so a bare
    # RunOptions() is a valid no-knob run.
    options = RunOptions()
    assert options.stage is None
    assert options.fix is False
    assert options.only == ()
    assert options.json is False


# Trace: UC-0001
def test_gate_context_construction_with_minimal_real_values_succeeds(
    tmp_path: Path,
) -> None:
    # Why: GateContext is the amended §1 shape (G3) — ws/graph/specs/code/
    # options, all constructible with zero framework logic, so `dod check`
    # (DD-0004) can build one per run without touching stubbed behaviour.
    ws = Workspace(tmp_path)
    graph = TraceGraph()
    header = SpecHeader(id="TST-UC-0001", uc="UC-0001", reqs=["REQ-0001"])
    code = CodeIndex()
    options = RunOptions()
    ctx = GateContext(ws=ws, graph=graph, specs=[header], code=code, options=options)
    assert ctx.ws is ws
    assert ctx.graph is graph
    assert isinstance(ctx.specs, list)
    assert ctx.specs == [header]
    assert ctx.code is code
    assert ctx.options is options


# Trace: UC-0001
def test_gate_context_field_set_excludes_collateral() -> None:
    # Why: gap G3 defers collateral to DD-0005/6/7 — the framework must NOT
    # carry a collateral field; the open registry is what keeps collateral
    # checks out of this contract (DD-0003 §10 G3).
    names = {f.name for f in fields(GateContext)}
    assert names == {"ws", "graph", "specs", "code", "options"}
    assert "collateral" not in names
