# Trace: UC-0001, UC-0003
"""Red tests for dod.test.no-skip-xfail — DD-0003 §10 (TS001, ruling 2026-12-26).

Why: UC-0003-S3's mechanically-checkable half — AGENTS.md §7's "no skipped,
flaky, or deleted tests" line has no owning gate until this check. The §10
ruling (2026-12-26, owner: "implement"): one FAIL per pytest skip/xfail
marker found under `tests/`, naming file:line; a clean suite passes;
non-skip marks (e.g. parametrize) are not flagged. HLD-0001 §5 row:
stage 6, severity F ("the scenario says the gate FAILS").

Anchors: @UC-0001 (gate pass/fail — the FAIL and clean-pass shapes below)
and @UC-0003 (registry smoke — the pin move 19→20 rides this same red
commit, #37 precedent 7c24f09; DD-0003 §10's landing rule).

RED mechanism: checks.py is untouched by this slice, so the check is
imported lazily inside the test bodies (_no_skip_xfail_check below) — the
failure is an ImportError in a test body, never a collection error
(DD-0001e/DD-0002c red discipline, echoed by test_fixes.py and
test_collateral_checks.py). DodTestNoSkipXfail follows the
Dod+CamelCase(canonical id) convention of the 19 existing classes.

Self-cleanliness: this file lives under tests/ and is itself scanned by the
check once implemented — a literal skip/xfail decorator line here would
make the gate FAIL on this very repo. Every simulated marker is therefore
assembled at runtime (_marker_line below), so marker text exists only in
the files the fixtures WRITE under tmp_path, never in this source. The
parametrize literal is the exception: parametrize is not a skip/xfail
marker, so it matches nothing the check looks for.
"""

from __future__ import annotations

from pathlib import Path

from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import GateContext, RunOptions
from dod.trace import TraceGraph


def _write(path: Path, text: str) -> None:
    """Write *text* to *path*, creating parent directories as needed.

    Why: fixtures place simulated test files under tmp_path/tests; one
    line per file keeps each test's setup readable (STD-0001 §7: tmp_path
    only, the repo tree is never touched).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _ctx(tmp_path: Path) -> GateContext:
    """Minimal real GateContext for direct-instantiation check tests.

    Why minimal: the contract under test is what the check reads from the
    workspace's tests/ tree — not registry plumbing, not the graph — so
    every field gets the cheapest real value that constructs (the
    test_checks.py `_ctx` precedent): Workspace over tmp_path, empty
    TraceGraph, no specs, empty CodeIndex, RunOptions.
    """
    return GateContext(
        ws=Workspace(tmp_path),
        graph=TraceGraph(),
        specs=[],
        code=CodeIndex(),
        options=RunOptions(),
    )


def _no_skip_xfail_check():
    """Lazily import + instantiate DodTestNoSkipXfail so RED surfaces in-body.

    Why lazy: a module-level import of a not-yet-existing name would make
    this file a COLLECTION error; the repo's red discipline is
    red-behavioural-only (DD-0001e/DD-0002c precedent, echoed by
    test_collateral_checks.py). Why an instance, unlike the
    artifact-fields helper: every sibling check except DodArtifactFields
    binds `run` at instance level, and this check follows the sibling
    pattern — the helper imports the class by name (pinning the
    Dod+CamelCase(canonical id) convention) and returns the instance the
    tests call `.run()` on.
    """
    from dod.gates.checks import DodTestNoSkipXfail

    return DodTestNoSkipXfail()


def _marker_line(name: str, args: str = "") -> str:
    """One simulated pytest marker decorator line, assembled at runtime.

    Why assembled, never literal (see the module docstring's
    self-cleanliness note): a source line in this file spelling out the
    skip or xfail decorator in one piece would be flagged by the very
    check this file tests once it lands — the gate must stay green on the
    repo that owns it.
    """
    return "@pytest.mark." + name + args


def _skipped_test_file() -> str:
    """A test file whose only mark is a skip — the S3 goalpost-move shape."""
    return (
        "import pytest\n"
        "\n"
        "\n"
        + _marker_line("skip", "(reason='known-broken')") + "\n"
        "def test_known_broken() -> None:\n"
        "    assert False\n"
    )


def _xfail_test_file() -> str:
    """A test file whose only mark is an xfail."""
    return (
        "import pytest\n"
        "\n"
        "\n"
        + _marker_line("xfail", "(reason='flaky-today')") + "\n"
        "def test_flaky_soon() -> None:\n"
        "    assert False\n"
    )


def _clean_test_file() -> str:
    """A test file with no marks at all — the clean-suite shape."""
    return (
        "import pytest\n"
        "\n"
        "\n"
        "def test_passes() -> None:\n"
        "    assert True\n"
    )


def _parametrized_test_file() -> str:
    """A test file carrying a parametrize mark — the non-skip-mark shape.

    Why literal here: parametrize is not a skip/xfail marker, so the
    contract requires silence, and the line matches nothing the check's
    regex (skip|xfail only, per §10's "non-skip marks are not flagged").
    """
    return (
        "import pytest\n"
        "\n"
        "\n"
        "@pytest.mark.parametrize(\"value\", [1, 2])\n"
        "def test_parametrized(value: int) -> None:\n"
        "    assert value in (1, 2)\n"
    )


# --- TS001 pin: id/severity/stage (HLD-0001 §5 row; DD-0003 §10 ruling) ---


# Trace: UC-0001, UC-0003
def test_no_skip_xfail_pins_id_severity_stage() -> None:
    # Why: §5/§10 — the id/severity/stage attributes are the public
    # contract. Canonical id `dod.test.no-skip-xfail` (the owner's
    # 2026-12-26 delegation, recorded in §10's mapping table); severity F
    # = "FAIL" ("the scenario says the gate FAILS"); stage 6 (synthesis),
    # matching TC001's staging (§3).
    check = _no_skip_xfail_check()
    assert check.id == "dod.test.no-skip-xfail"
    assert check.severity == "FAIL"
    assert check.stage == 6


# --- FAIL: one finding per marker (S3: the goalpost-move is refused) ---


# Trace: UC-0001, UC-0003
def test_skip_marker_under_tests_is_one_fail(tmp_path: Path) -> None:
    # Why: UC-0003-S3 — "When an agent marks it skipped or xfail, Then the
    # Stage 6 gate fails its no-skipped/xfail check". One simulated test
    # file under tests/ carrying one skip mark (line 4 of the written
    # file) → exactly one FAIL naming the file:line. fixable is False:
    # §4's fixable list is exhaustive, and un-skipping a test is intent
    # the tool cannot invent.
    _write(tmp_path / "tests" / "unit" / "test_broken.py", _skipped_test_file())
    result = _no_skip_xfail_check().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.test.no-skip-xfail"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("test_broken.py")
    assert finding.line == 4
    assert "test_broken.py:4" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0003
def test_xfail_marker_under_tests_is_one_fail(tmp_path: Path) -> None:
    # Why: the xfail half of the S3 refusal — same shape, same
    # one-finding-per-marker granularity, xfail instead of skip.
    _write(tmp_path / "tests" / "unit" / "test_flaky.py", _xfail_test_file())
    result = _no_skip_xfail_check().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.test.no-skip-xfail"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("test_flaky.py")
    assert finding.line == 4
    assert "test_flaky.py:4" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0003
def test_two_markers_in_one_file_are_two_fails(tmp_path: Path) -> None:
    # Why: the contract's granularity is one FAIL per MARKER, not per file
    # (§10 ruling: "one FAIL per pytest skip/xfail marker found"). Two
    # marks in one file → two findings, each naming its own line (4 and 9).
    body = (
        "import pytest\n"
        "\n"
        "\n"
        + _marker_line("skip", "(reason='a')") + "\n"
        "def test_a() -> None:\n"
        "    assert False\n"
        "\n"
        "\n"
        + _marker_line("xfail", "(reason='b')") + "\n"
        "def test_b() -> None:\n"
        "    assert False\n"
    )
    _write(tmp_path / "tests" / "unit" / "test_both.py", body)
    result = _no_skip_xfail_check().run(_ctx(tmp_path))
    assert len(result.findings) == 2
    assert [finding.line for finding in result.findings] == [4, 9]
    assert all(finding.path.endswith("test_both.py")
               for finding in result.findings)


# --- PASS: clean suite and non-skip marks stay silent ---


# Trace: UC-0001, UC-0003
def test_clean_test_suite_passes(tmp_path: Path) -> None:
    # Why: "a clean suite passes" (§10 ruling) — a tests/ tree with no
    # marks at all must yield zero findings, so the gate never fires on
    # the healthy state it guards.
    _write(tmp_path / "tests" / "unit" / "test_ok.py", _clean_test_file())
    result = _no_skip_xfail_check().run(_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0003
def test_parametrize_marker_is_not_flagged(tmp_path: Path) -> None:
    # Why: "non-skip marks (e.g. @pytest.mark.parametrize) are not
    # flagged" (§10 ruling) — parametrize is legitimate test hygiene and
    # must stay silent; only skip/xfail markers fire.
    _write(tmp_path / "tests" / "unit" / "test_params.py",
           _parametrized_test_file())
    result = _no_skip_xfail_check().run(_ctx(tmp_path))
    assert result.findings == ()
