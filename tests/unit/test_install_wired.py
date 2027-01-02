# Trace: UC-0015, UC-0016
"""Failing tests for the unwired-contract check `dod.install.wired` — HLD-0004
D6/§2.4, DD-0009 §1/§2.3/§6 (contract.py carries `wiring_state`; the check
delegates to it and registers through register_all()).

Why this file exists first: the install path ships the contract files but the
project's agents only REACH them through the one-line pointer in the
project-root AGENTS.md (UC-0016). An installed-but-unwired project must be
WARNed with the completion instructions and must never be blocked (FR-8,
AC-9); a broken pointer (a dod/*.md named on the pointer line that does not
exist) is a finding, never assumed away (UC-0016 S3). These tests pin the
check's behavior and the `wiring_state` inputs before the implementation
lands.

Red state (declared, tests-first): `dod.contract` does not exist yet, so the
wiring_state tests fail on their in-function import — ModuleNotFoundError,
the expected red. `dod.install.wired` is not registered yet, so the check
tests fail by MISSING REGISTRATION (assertion, not ImportError) — the check
is obtained through the registry by its canonical id, the same way `dod check`
finds it, so no class name (unpinned by DD-0009) is asserted. Imports of
dod.contract are lazy (inside each test) on purpose: collection must succeed
and the failure must be per-test, never a collection error (test_install.py's
header, DD-0002b lesson). Green arrives with the REQ-0004 synthesis slice
(DD-0009 Stage 6).

Verdict-vocabulary reading (flagged for owner eyes): gates/__init__.py and
checks.py carry exactly two severities (WARN, FAIL) and CheckResult.ok —
there is NO skip/pass/N-A verdict. The repo's existing idiom for "this check
has nothing to say about this workspace" (DodIndexExpected without --fix,
DodRoleManifest with no roles/ dir) is a CheckResult with ZERO findings.
So "not installed → the check skips/N/A" is tested here as "not installed →
zero findings, result.ok is True" (HLD-0004 §2.4: "not installed → no
finding — a project that never installed dod is never nagged").
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import _REGISTRY, GateContext, RunOptions, registry, run_all
from dod.gates.checks import register_all
from dod.trace import TraceGraph

# Trace: DD-0009 §1
# Why literal paths: the fixtures ARE the wiring scenarios, so they name the
# contract targets independently of the constants under test (test_install.py's
# precedent).
MANIFESTO = "dod/MANIFESTO.md"
CONTRACT_AGENTS = "dod/AGENTS.md"
BRIEF = "dod/templates/BRIEF.md"
OWNERSHIP = "dod/OWNERSHIP.json"

# Trace: DD-0009 §1 — case-sensitive detection anchor.
POINTER_SUBSTRING = "dod/MANIFESTO.md"

# Trace: HLD-0004 §2.4 (the owner's example, canonical verbatim — the warning
# instructs it verbatim, so the message assertion drives from it).
CANONICAL_POINTER = (
    "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md"
)

# Trace: HLD-0004 D6 — the canonical id is the public contract (G1-a).
CHECK_ID = "dod.install.wired"


# Trace: DD-0009 §1
def _write(root: Path, rel: str, text: str) -> Path:
    """Write *rel* under *root*, creating parent dirs, and return its path.

    Why: tests build real trees under tmp_path (no filesystem mocking,
    STD-0001); the wiring fixtures need nested paths (dod/templates/) and
    pre-existing project files, so the helper creates the whole chain.
    """
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# Trace: DD-0009 §2.1
def _write_manifest(root: Path) -> Path:
    """Write a valid `dod/OWNERSHIP.json` at *root* and return its path.

    Why the same pinned shape as test_install.py's builder (§2.1:
    schema_version, dod_version, sorted files list): "installed" for every
    fixture here means exactly that the manifest parses (HLD-0004 §2.4's
    definition), and one builder keeps the fixtures honest.
    """
    payload = {
        "schema_version": 1,
        "dod_version": "0.0.2",
        "files": sorted([MANIFESTO, CONTRACT_AGENTS, BRIEF]),
    }
    return _write(root, OWNERSHIP, json.dumps(payload))


# Trace: DD-0009 §2.1, §2.3
def _install(tmp_path: Path) -> None:
    """Materialize a minimal installed dod/ tree (manifest + all contract
    files).

    Why every contract file present: the wiring tests are about the POINTER
    and the paths it NAMES — a half-materialized tree would make every broken-
    pointer test ambiguous about whether the defect is the pointer or the
    missing file. The broken-pointer tests below then remove exactly one named
    path, so the defect is isolated.
    """
    _write_manifest(tmp_path)
    for target in (MANIFESTO, CONTRACT_AGENTS, BRIEF):
        _write(tmp_path, target, f"installed contract content for {target}\n")


# Trace: DD-0003 §1 (GateContext shape)
def _ctx(tmp_path: Path) -> GateContext:
    """A minimal REAL GateContext for direct check instantiation.

    Why the same cheapest-real construction as test_checks.py's _ctx: the
    contract under test reads only the workspace root's files (DD-0009 §1:
    wiring_state is pure file reads), not the graph, specs, or code index —
    so every field gets the cheapest real value that constructs.
    """
    return GateContext(
        ws=Workspace(tmp_path),
        graph=TraceGraph(),
        specs=[],
        code=CodeIndex(),
        options=RunOptions(),
    )


# Trace: DD-0009 §1 (the check registers through register_all, DD-0003 §1)
def _wired_check():
    """The registered `dod.install.wired` instance, or a loud missing-
    registration failure.

    Why via the registry and not a class import: the check id is the public
    contract (G1-a); DD-0009 does not pin a class name, and `dod check` itself
    finds the check by id. Pre-implementation this fails as an assertion
    (registration missing) — the declared red — not as an ImportError.
    """
    register_all()
    matches = [check for check in registry() if check.id == CHECK_ID]
    assert len(matches) == 1, (
        f"expected exactly one registered check '{CHECK_ID}', found "
        f"{len(matches)} — register_all() must wire the new check (DD-0009 §1)"
    )
    return matches[0]


@pytest.fixture()
def _registry_restored() -> Iterator[None]:
    """Snapshot dod.gates._REGISTRY before each test; restore after.

    Why file-local (and no conftest — STD-0001 §7): these tests call
    register_all(), which mutates the global registry; without
    snapshot/restore the registrations would leak into later files
    (test_checks.py's registry smoke test expects a clean start). Mirrors
    test_checks.py's _registry_restored: in-place restore keeps the
    module-level list's identity.
    """
    saved = list(_REGISTRY)
    yield
    _REGISTRY[:] = saved


# ---- registration + attribute pins (HLD-0004 D6/§2.4) ----


# Trace: UC-0016 S2 — FR-8, AC-9; HLD-0004 D6/§2.4
def test_wired_check_registered_stageless_and_warn(
    _registry_restored: None,
) -> None:
    """The check is registered, stage-less, and WARN — D6's three pins.

    Why these attributes are the contract: HLD-0004 §2.4 — `dod.install.wired`
    is "stage-less (runs at every named stage and under `all`)" (the existing
    vocabulary's expression of stage-less is `stage is None`, the G9 idiom
    DodFmLoad/DodTraceDangling already use) and "severity WARN — WARN never
    blocks (FR-8/AC-9)". A FAIL here would violate AC-9's "the warning does
    not block"; a stage number would hide the check from some `dod check`
    runs (UC-0015 S1: the gates run in an installed project, at any stage).
    """
    check = _wired_check()
    assert check.severity == "WARN"
    assert check.stage is None


# ---- the check's four states (HLD-0004 §2.4) ----


# Trace: UC-0016 S2 — FR-8, AC-9; HLD-0004 §2.4 ("not installed → no finding")
def test_wired_check_not_installed_is_silent(_registry_restored: None,
                                            tmp_path: Path) -> None:
    """A project that never installed dod produces ZERO findings — the check
    skips itself; it never nags a non-dod project.

    Why empty-findings is the "skip" reading: the verdict vocabulary (gates/
    __init__.py) has no SKIP/N-A state — only WARN/FAIL findings and
    CheckResult.ok. The repo's existing idiom for "nothing to say about this
    workspace" (DodIndexExpected without --fix; DodRoleManifest with no
    roles/ dir) is a CheckResult with zero findings, and HLD-0004 §2.4 pins
    this case as "not installed → no finding". `ok` is asserted True because
    WARN is the only severity this check may ever carry (FR-8).
    """
    check = _wired_check()
    result = check.run(_ctx(tmp_path))
    assert result.findings == ()
    assert result.ok is True


# Trace: UC-0016 S1 — FR-3, AC-4
def test_wired_check_installed_and_wired_is_silent(
    _registry_restored: None, tmp_path: Path
) -> None:
    """Installed + the pointer line present (in any surrounding prose) →
    zero findings: the integration is complete and the agents reach the
    contract through the pointer (UC-0016 S1's happy path).

    Why prose around the pointer: HLD-0004 §2.4 — the pointer is "any line
    with the substring dod/MANIFESTO.md — case-sensitive, ANY surrounding
    prose"; a check that demanded the whole line verbatim would fail the
    owner's ruling-2 manual-edit path.
    """
    _install(tmp_path)
    _write(
        tmp_path, "AGENTS.md",
        f"# project agents\n\nThe contract governs everything here:\n"
        f"{CANONICAL_POINTER}\n",
    )
    result = _wired_check().run(_ctx(tmp_path))
    assert result.findings == ()
    assert result.ok is True


# Trace: UC-0016 S2 — FR-8, AC-9; UC-0015 S2 (the tool still reports)
def test_wired_check_pointer_absent_is_one_unblockable_warn(
    _registry_restored: None, tmp_path: Path
) -> None:
    """Installed + pointer ABSENT → exactly one WARN carrying the completion
    instructions (the exact canonical line, or `dod install`), and it does not
    block: the result carries no FAIL, so `dod check`'s exit code is
    unaffected (FR-8: "the warning does not block"; AC-9).

    Why the message pins: UC-0016 S2 — "it warns and instructs the user how to
    complete the install" and "the state is reported honestly — files
    installed, wiring not done — with the completion instructions attached".
    HLD-0004 §2.4 pins the next step: add the exact owner's line, OR run
    `dod install` — both remedies must be findable in the message.
    """
    _install(tmp_path)
    _write(tmp_path, "AGENTS.md", "# project agents\n\nno pointer here\n")
    result = _wired_check().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == CHECK_ID
    assert finding.severity == "WARN"
    # The completion instructions: the exact line (canonical verbatim) AND the
    # command alternative, per HLD-0004 §2.4.
    assert CANONICAL_POINTER in finding.message
    assert "dod install" in finding.message
    # WARN never blocks: no FAIL severity anywhere in the result (CheckResult.ok).
    assert result.ok is True


# Trace: UC-0015 S2, S3 — FR-2, AC-3; UC-0016 S2 — FR-8, AC-9
def test_wired_check_warn_does_not_block_the_rest_of_the_suite(
    _registry_restored: None, tmp_path: Path
) -> None:
    """The carrier test for "the checks still run and report" (UC-0015 S2/S3,
    UC-0016 S2): a full run_all on an installed-but-unwired fixture returns a
    result for the wired check AND results for the sibling checks — the WARN
    neither suppresses the suite nor crashes the run.

    Why run_all and not the single check: AC-9's guarantee is about the whole
    gate run ("the warning does not block: the checks still run and report");
    only the run loop can pin that a WARN finding is one result among many,
    never a run-stopper. The fixture is a bare project tree (no docs/, no
    specs/) — the UC-0015 S2 shape — so the sibling checks must report
    honestly over an empty workspace instead of crashing.

    Why register_all() is called HERE and not only via _wired_check(): the
    file's _registry_restored fixture restores the global registry after
    every test, so this test starts from an EMPTY registry — run_all() would
    iterate nothing and the "more than one result" assertion would be
    unsatisfiable. Registering inside the test (the same path the CLI takes)
    is what makes run_all see the real suite; the assertions are unchanged.
    """
    register_all()
    _install(tmp_path)
    _write(tmp_path, "AGENTS.md", "# project agents\n\nno pointer here\n")
    results = run_all(_ctx(tmp_path))
    # The wired check's result is present, WARN-only, and does not block.
    wired = [r for r in results if r.check_id == CHECK_ID]
    assert len(wired) == 1
    assert wired[0].findings != ()
    assert all(f.severity == "WARN" for f in wired[0].findings)
    assert wired[0].ok is True
    # The rest of the suite ran and reported alongside it (more than one
    # check produced a result; the run was not aborted or filtered to the WARN).
    assert len(results) > 1


# Trace: UC-0016 S3 — FR-3, AC-4
def test_wired_check_pointer_names_missing_file_is_broken_warn(
    _registry_restored: None, tmp_path: Path
) -> None:
    """Installed + pointer line present + a dod/*.md named on that line is
    ABSENT from disk → one WARN naming the missing path (the broken-pointer
    finding), with the fix hint (repair the line or re-run `dod install`).

    Why the fixture removes exactly one named file: the canonical line names
    dod/MANIFESTO.md AND dod/AGENTS.md; with MANIFESTO.md on disk and
    dod/AGENTS.md removed, `dod/AGENTS.md` is the ONLY missing path — the
    message assertion therefore isolates the broken-pointer defect from the
    fixture's own shape (UC-0016 S3: "an incomplete install, a renamed path,
    a hand-edited line").
    """
    _install(tmp_path)
    # The incomplete install: MANIFESTO.md kept, dod/AGENTS.md removed.
    (tmp_path / CONTRACT_AGENTS).unlink()
    _write(tmp_path, "AGENTS.md", f"# project agents\n\n{CANONICAL_POINTER}\n")
    result = _wired_check().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == CHECK_ID
    assert finding.severity == "WARN"
    # The finding names the missing path (HLD-0004 §2.4: "WARN naming each
    # missing path") and offers the fix (UC-0016 S3's remedy).
    assert CONTRACT_AGENTS in finding.message
    assert "dod install" in finding.message
    # Broken wiring is a WARN, never a FAIL — it cannot block (FR-8/AC-9).
    assert result.ok is True


# ---- wiring_state() inputs (DD-0009 §2.3 — the check's only input) ----


# Trace: UC-0016 S1 — FR-3, AC-4; HLD-0004 §2.4 (case-sensitive detection)
def test_wiring_state_pointer_detection_is_case_sensitive(tmp_path: Path) -> None:
    """The pointer substring is matched CASE-SENSITIVELY: `dod/MANIFESTO.md`
    in any case form is NOT a pointer; the exact-case substring on some line
    of the project-root AGENTS.md is.

    Why both directions in one test: HLD-0004 §2.4 pins "case-sensitive" as a
    rule, and a case-insensitive implementation passes the wired fixture while
    silently accepting `Obey Dod/Manifesto.md` — the wrong-case twin is the
    only fixture that distinguishes the two readings. No AGENTS.md at all →
    not present (DD-0009 §2.3's third clause) rides along as the baseline.
    """
    from dod.contract import wiring_state

    # Baseline: installed, no AGENTS.md → pointer not present, nothing missing.
    _write_manifest(tmp_path)
    state = wiring_state(tmp_path)
    assert state.installed is True
    assert state.pointer_present is False
    assert state.missing == ()

    # Wrong case → still not present (the substring must match exactly).
    _write(tmp_path, "AGENTS.md", "Obey Dod/Manifesto.md and follow it\n")
    state = wiring_state(tmp_path)
    assert state.pointer_present is False
    assert state.missing == ()

    # Exact case on some line, any surrounding prose → present.
    _write(tmp_path, "AGENTS.md", f"# agents\n\n{CANONICAL_POINTER}\n")
    state = wiring_state(tmp_path)
    assert state.pointer_present is True
    assert state.missing == ()


# Trace: UC-0016 S3 — FR-3, AC-4
def test_wiring_state_hand_edited_line_naming_missing_template(
    tmp_path: Path,
) -> None:
    """A HAND-EDITED pointer line (not the canonical one) naming a missing
    dod template: pointer_present is True (the line carries the substring),
    and `missing` names exactly the dod/*.md path on that line that does not
    exist — the named file present on disk is never reported.

    Why a hand-edited line specifically: UC-0016 S3 names "a hand-edited
    line" as a defect source, and DD-0009 §2.3's rule is per-match, not
    per-canonical-line — a broken-pointer detector that only understood the
    canonical line would miss this fixture entirely. dod/MANIFESTO.md exists
    on disk; dod/templates/BRIEF.md does not — the assertion pins that the
    missing tuple carries exactly the absent one.
    """
    from dod.contract import wiring_state

    _install(tmp_path)
    (tmp_path / BRIEF).unlink()  # the renamed/missing template
    _write(
        tmp_path, "AGENTS.md",
        f"# agents\n\nhand-edited: obey {POINTER_SUBSTRING}; the brief "
        f"template lives at dod/templates/BRIEF.md\n",
    )
    state = wiring_state(tmp_path)
    assert state.installed is True
    assert state.pointer_present is True
    # The named file that exists (dod/MANIFESTO.md) is NOT reported; the one
    # that is gone is — exactly one entry.
    assert state.missing == (BRIEF,)
