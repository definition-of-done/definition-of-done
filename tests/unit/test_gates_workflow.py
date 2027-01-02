# Trace: UC-0019, DD-0013
"""Failing tests for the gates.yml dod-step contract — DD-0013 §2/§3.

Why this file exists first: OW-16 (#26) will create `.github/workflows/
gates.yml` against a fixed spec, never improvises (DD-0013 preamble). This
module pins that spec NOW, so #26 builds against a contract and the
forbidden-elements list (DD-0013 §2: `--fix`, check counts, fail-open
shapes, output post-processing, PR/merge-group triggers) is policed by
tests rather than review memory. The seven tests below are DD-0013 §3's
six assertions plus the trigger shape of DD-0013 §2 row 6 / HLD-0005 D7.

Red state (declared, tests-first): `.github/workflows/gates.yml` does not
exist until OW-16 (#26) creates it per DD-0013 §4, so EVERY test below
fails on its existence assertion — the declared, intended red (the
established red-is-behavioural pattern, cf. DD-0002b; see also
test_contract.py's red-state note). Collection succeeds: the loader
returns None for the absent file and each test asserts existence FIRST,
so failures are per-test assertion failures, never collection errors or
tracebacks. No skip/xfail markers appear anywhere — failure is the only
red mechanism.

Parsing note: PyYAML is NOT installed and adding a test/runtime dependency
is forbidden (pyproject.toml), so every assertion is a structural
string/regex check against the raw YAML text — intended for
forbidden-element policing, where raw-text absence checks are exactly the
right tool.
"""

from __future__ import annotations

import re
from pathlib import Path

# Trace: DD-0013 §3
# Why literal, not imported: the workflow path IS the contract under test —
# DD-0013 §3/§4 name `.github/workflows/gates.yml` verbatim, and resolving
# it from this file's location (tests/unit/ → repo root) keeps the test
# independent of the working directory.
GATES_WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "gates.yml"


# Trace: DD-0013 §3
# Why None-on-absent: collection must succeed while the file is missing
# (red discipline, DD-0002b — cf. test_contract.py's lazy imports). Any
# OSError (FileNotFoundError, unreadable path) collapses to None so the
# failure stays a per-test assertion, never an exception.
def _load_gates_text() -> str | None:
    """Return the raw text of `.github/workflows/gates.yml`, or None.

    Why raw text: no YAML parser is available or permitted (module
    docstring's parsing note), and the forbidden-element checks are
    absence checks over the file as written.
    """
    try:
        return GATES_WORKFLOW.read_text(encoding="utf-8")
    except OSError:
        return None


# Trace: DD-0013 §3.1
# Why text-structural: the step is located by line shape — a step starts at
# a `- ` list item and runs to the next one — because a YAML parser is not
# available. The `dod check all` line is the step's identifier (DD-0013
# §3.1: "named or otherwise identifiable as the dod structural check").
def _find_dod_step(text: str) -> str | None:
    """Return the raw text of the dod step, or None if no such step exists.

    A step = the `- ` list item whose block contains `dod check all`.
    Caveat (accepted): a run-block line that itself begins with `- ` would
    split the block early; the contract's run block (DD-0013 §1) has none,
    and a future workflow that adds one must re-adjudicate here.
    """
    lines = text.splitlines()
    hit = next((i for i, line in enumerate(lines) if "dod check all" in line), None)
    if hit is None:
        return None
    start = hit
    while start > 0 and not re.match(r"^\s*-\s", lines[start]):
        start -= 1
    if not re.match(r"^\s*-\s", lines[start]):
        return None  # the hit is not inside any step list item
    end = start + 1
    while end < len(lines) and not re.match(r"^\s*-\s", lines[end]):
        end += 1
    return "\n".join(lines[start:end])


# Trace: DD-0013 §2 row 6, HLD-0005 D7
# Why line-shape capture: the `on:` key sits at column 0; its block is the
# following indented/blank lines until the next top-level key. A top-level
# `on:` written in flow style (`on: [push]`) would yield an empty block and
# fail the trigger test with a clear message — acceptable, since D7's
# contract shape is a block.
def _on_block(text: str) -> str:
    """Return the raw text of the workflow's top-level `on:` block."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^on\s*:", line):
            block = [line]
            for nxt in lines[i + 1:]:
                if nxt.strip() == "" or nxt[:1] in (" ", "\t"):
                    block.append(nxt)
                else:
                    break
            return "\n".join(block)
    return ""


# --- Existence message, shared shape: every test's FIRST assertion is the
# --- file's existence (DD-0013 §3/§4: OW-16/#26 creates it; red until then).

# Trace: DD-0013 §3.1, UC-0019 S1
def test_gates_workflow_contains_dod_step() -> None:
    # Why: UC-0019 S1's precondition — the workflow must contain a step
    # identifiable as the dod structural check. Without it nothing else in
    # the contract can be asserted, so existence is pinned first.
    gates = _load_gates_text()
    assert gates is not None, (
        ".github/workflows/gates.yml must exist — OW-16 (#26) creates it per "
        "DD-0013 §4; this red is declared, tests-first (DD-0013 §3)."
    )

    step = _find_dod_step(gates)
    assert step is not None, (
        "no dod step found in gates.yml — the workflow must contain a step "
        "whose run block runs `dod check all` (DD-0013 §1, §3.1)"
    )


# Trace: DD-0013 §3.2, HLD-0005 D1
def test_dod_step_installs_tree_before_checking() -> None:
    # Why: D1 — the checker and the checked must be the same commit, so the
    # step installs the checked-out tree (`pip install .`) BEFORE the bare
    # check; an install after the check would gate on stale code.
    gates = _load_gates_text()
    assert gates is not None, (
        ".github/workflows/gates.yml must exist — OW-16 (#26) creates it per "
        "DD-0013 §4; this red is declared, tests-first (DD-0013 §3)."
    )

    step = _find_dod_step(gates)
    assert step is not None, (
        "no dod step found in gates.yml — the workflow must contain a step "
        "whose run block runs `dod check all` (DD-0013 §1, §3.1)"
    )

    install = step.find("pip install .")
    check = step.find("dod check all")
    assert install != -1, (
        "dod step must run `pip install .` (HLD-0005 D1: install the "
        "checked-out tree, never a registry install)"
    )
    assert check != -1, (
        "dod step must run `dod check all` (the bare check, HLD-0005 D1)"
    )
    assert install < check, (
        "`pip install .` must come BEFORE `dod check all` (HLD-0005 D1: "
        "the gate verifies the tree it just installed)"
    )


# Trace: DD-0013 §3.3, HLD-0005 D3a, UC-0019 S4
def test_workflow_never_contains_fix_flag() -> None:
    # Why: D3a's verified hazard — `--fix` appends the generated table to
    # the hand-written docs/index.md even on a "0 fixable" run
    # (RFC-0002 §5d). The pin is the literal substring, case-sensitive,
    # anywhere in the file: a mutation hazard has no safe context.
    gates = _load_gates_text()
    assert gates is not None, (
        ".github/workflows/gates.yml must exist — OW-16 (#26) creates it per "
        "DD-0013 §4; this red is declared, tests-first (DD-0013 §3)."
    )

    assert "--fix" not in gates, (
        "`--fix` must not appear in the workflow in any form (HLD-0005 D3a, "
        "UC-0019 S4: the gate never mutates the tree)"
    )


# Trace: DD-0013 §3.4, HLD-0005 D3b, UC-0019 S5
def test_workflow_never_asserts_a_check_count() -> None:
    # Why: D3b — the registry moves (24 → 25 in one day); a count
    # assertion rots and misleads. The regex is deliberately narrow:
    # digits + whitespace + the literal word check/checks only. This is
    # the false-positive guard: ordinary numbers such as
    # `timeout-minutes: 10` or `fetch-depth: 0` have no following
    # "check(s)" word and must NOT match — only a registry-size claim
    # like "25 checks" does.
    gates = _load_gates_text()
    assert gates is not None, (
        ".github/workflows/gates.yml must exist — OW-16 (#26) creates it per "
        "DD-0013 §4; this red is declared, tests-first (DD-0013 §3)."
    )

    match = re.search(r"\b\d+\s+checks?\b", gates, re.IGNORECASE)
    assert match is None, (
        f"workflow must not assert a check count (HLD-0005 D3b, UC-0019 S5) "
        f"— found {match.group(0)!r}; the contract speaks only in exit codes"
    )


# Trace: DD-0013 §3.5, HLD-0005 D4, UC-0019 S6
def test_dod_step_fails_closed() -> None:
    # Why: D4 — the platform fails the step natively; the design forbids
    # the two ways to defeat it: `continue-on-error` on the step and any
    # `|| true` in its run block. Both checks are scoped to the dod step:
    # other steps are out of this contract's scope (DD-0013 §2).
    gates = _load_gates_text()
    assert gates is not None, (
        ".github/workflows/gates.yml must exist — OW-16 (#26) creates it per "
        "DD-0013 §4; this red is declared, tests-first (DD-0013 §3)."
    )

    step = _find_dod_step(gates)
    assert step is not None, (
        "no dod step found in gates.yml — the workflow must contain a step "
        "whose run block runs `dod check all` (DD-0013 §1, §3.1)"
    )

    assert "continue-on-error" not in step, (
        "the dod step must not carry `continue-on-error` (HLD-0005 D4, "
        "UC-0019 S6: a red gate must red the job)"
    )
    assert not re.search(r"\|\|\s*true", step), (
        "the dod step's run block must not contain `|| true` or equivalent "
        "(HLD-0005 D4: the shell-form fail-open defeat is forbidden too)"
    )


# Trace: DD-0013 §3.6, HLD-0005 D2
def test_dod_step_gates_on_exit_code_only() -> None:
    # Why: D2 — the exit code is the stable contract; output formats
    # evolve. What is testable as pure absence: the step declares no
    # `outputs:` key, and the line invoking `dod check all` carries no
    # pipe or redirect (its output is neither captured nor
    # post-processed). This is the softest assertion per DD-0013 §3.
    #
    # Degradation note (DD-0013 §3, the decision is recorded there): the
    # POSITIVE "no output parsing" semantics has no canonical YAML marker,
    # so any residual parsing concern degrades to a review note at this
    # point — a decision, never a silent drop. What is testable as absence
    # is asserted above; a future parser-based check would slot in here.
    gates = _load_gates_text()
    assert gates is not None, (
        ".github/workflows/gates.yml must exist — OW-16 (#26) creates it per "
        "DD-0013 §4; this red is declared, tests-first (DD-0013 §3)."
    )

    step = _find_dod_step(gates)
    assert step is not None, (
        "no dod step found in gates.yml — the workflow must contain a step "
        "whose run block runs `dod check all` (DD-0013 §1, §3.1)"
    )

    assert "outputs:" not in step, (
        "the dod step must not declare `outputs:` — output is not part of "
        "the contract (HLD-0005 D2: exit code only)"
    )
    dod_lines = [ln for ln in step.splitlines() if "dod check all" in ln]
    assert dod_lines, (
        "dod step must contain the `dod check all` invocation line "
        "(DD-0013 §1)"
    )
    for line in dod_lines:
        assert "|" not in line and ">" not in line, (
            f"the `dod check all` line must carry no pipe or redirect "
            f"(HLD-0005 D2: output is neither captured nor post-processed) "
            f"— found: {line.strip()!r}"
        )


# Trace: DD-0013 §2 row 6, HLD-0005 D7
def test_workflow_triggers_on_push_to_main_only() -> None:
    # Why: D7 — push-to-main evaluating the pushed commit is the adopted
    # trigger; the PR flow is not adopted (RFC-0002 §4/§6, zero PR
    # history). `merge_group` is noted for a future queue adoption, NOT
    # now: enabling merge queues would require re-ruling under RFC-0002
    # R7 before this pin changes. Plain substring checks, per the raw-text
    # policing style this file uses throughout.
    gates = _load_gates_text()
    assert gates is not None, (
        ".github/workflows/gates.yml must exist — OW-16 (#26) creates it per "
        "DD-0013 §4; this red is declared, tests-first (DD-0013 §3)."
    )

    on = _on_block(gates)
    assert on, (
        "gates.yml must declare a top-level `on:` block (HLD-0005 D7: the "
        "trigger is the workflow's, not the step's)"
    )
    assert "push" in on, (
        "the `on:` block must include `push` (HLD-0005 D7: push-to-main "
        "evaluates the pushed commit)"
    )
    assert "main" in on, (
        "the `on:` block must scope `push` to `main` (HLD-0005 D7)"
    )
    assert "pull_request" not in gates, (
        "`pull_request` must not appear anywhere in the workflow — the PR "
        "flow is not adopted (HLD-0005 D7, RFC-0002 §4/§6)"
    )
    assert "merge_group" not in gates, (
        "`merge_group` must not appear anywhere in the workflow — queues "
        "are noted for the future, not adopted now; a future adoption "
        "requires re-ruling under RFC-0002 R7 (HLD-0005 D7)"
    )