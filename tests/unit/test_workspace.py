# Trace: UC-0001, UC-0003
"""Failing tests for workspace discovery — DD-0001 §2, error WS001.

Why: every CLI command starts by locating the workspace, and WS001 is the
single error users see when they run outside one. The tests pin the walk-up
rule, the precedence when several markers exist, and the exact WS001 text
(DD-0001 §2) including the "no .git fallback" clause.

Scenario coverage: @UC-0001-S5, @UC-0001-S6, @UC-0001-S7 — Stage 5 evidence for
discovery in the door contract: walk-up to the nearest marker (complete `.dod/`
preferred over bare `.git/`) (S5), WS001 plain-language refusal outside any
workspace (S6), and skipping a half-built marker instead of failing (S7). Also
@UC-0003-S1's Stage 5 evidence for the tests-first and declared-scope clauses
(written before implementation, tests/ only, AGENTS.md §6); UC-0003 S2-S4 remain
enforced by the Stage 6/7 gates and trace tooling (DD-0002-0004), which cite
these suites as they land. The S5-S7 scenarios await Stage 3 signoff with the
rest of specs/UC-0001.feature.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dod.errors import WorkspaceNotFound
from dod.workspace import discover

WS001 = "No workspace found: no .dod/ or .git/ in this or any parent directory."


def _make_dod(root: Path) -> Path:
    """Create a minimal but valid workspace root at *root* and return it.

    Why parents=True: callers pass paths that may not exist yet (e.g. an
    inner workspace one level below an outer one), so the helper must be
    able to create the whole chain, not just the marker directories.
    """
    (root / ".dod").mkdir(parents=True)
    (root / ".dod" / "docs").mkdir()
    (root / ".dod" / "specs").mkdir()
    return root


# Trace: UC-0001, UC-0003
def test_discover_finds_marker_in_start_dir(tmp_path: Path) -> None:
    _make_dod(tmp_path)
    assert discover(tmp_path) == tmp_path


# Trace: UC-0001, UC-0003
def test_discover_walks_up_from_parent_of_start(tmp_path: Path) -> None:
    root = _make_dod(tmp_path)
    nested = tmp_path / "a" / "b" / "c"
    nested.mkdir(parents=True)
    assert discover(nested) == root


# Trace: UC-0001, UC-0003
def test_discover_dod_wins_over_git_in_same_dir(tmp_path: Path) -> None:
    # Why: a workspace repo is often also a git repo; the .dod/ marker is the
    # authoritative one and must win when both live in the same directory.
    root = _make_dod(tmp_path)
    (tmp_path / ".git").mkdir()
    assert discover(root) == root


# Trace: UC-0001, UC-0003
def test_discover_nearest_ancestor_wins(tmp_path: Path) -> None:
    # Why: the walk stops at the FIRST ancestor holding a marker, so an
    # inner workspace shadows an outer one (git-like semantics).
    outer = _make_dod(tmp_path)
    inner = _make_dod(tmp_path / "inner")
    start = inner / "sub"
    start.mkdir()
    assert discover(start) == inner
    assert outer != inner


# Trace: UC-0001, UC-0003
def test_discover_accepts_git_only_dir(tmp_path: Path) -> None:
    # Why: .git/ alone is an accepted fallback marker (DD-0001 §2) so the
    # tool works in a plain clone before .dod/ is created.
    (tmp_path / ".git").mkdir()
    assert discover(tmp_path) == tmp_path


# Trace: UC-0001, UC-0003
def test_discover_rejects_empty_dod_dir(tmp_path: Path) -> None:
    # Why: .dod/ must contain docs/ and specs/ to be a workspace; a stray or
    # half-created .dod/ is not one, and silently accepting it would surface
    # as confusing file-not-found errors later.
    (tmp_path / ".dod").mkdir()
    with pytest.raises(WorkspaceNotFound) as exc:
        discover(tmp_path)
    assert str(exc.value) == WS001


# Trace: UC-0001, UC-0003
def test_discover_rejects_dod_dir_missing_specs(tmp_path: Path) -> None:
    (tmp_path / ".dod").mkdir()
    (tmp_path / ".dod" / "docs").mkdir()
    with pytest.raises(WorkspaceNotFound):
        discover(tmp_path)


# Trace: UC-0001, UC-0003
def test_discover_skips_invalid_dod_and_finds_git_ancestor(tmp_path: Path) -> None:
    # Why: an invalid .dod/ does not abort the walk — discovery keeps going
    # up and can still succeed on a .git/ marker higher in the chain.
    (tmp_path / ".git").mkdir()
    bad = tmp_path / "sub"
    bad.mkdir()
    (bad / ".dod").mkdir()  # no docs/ or specs/ -> invalid
    assert discover(bad) == tmp_path


# Trace: UC-0001, UC-0003
def test_discover_raises_ws001_when_nothing_found(tmp_path: Path) -> None:
    empty = tmp_path / "deep" / "nested"
    empty.mkdir(parents=True)
    with pytest.raises(WorkspaceNotFound) as exc:
        discover(empty)
    assert str(exc.value) == WS001


# Trace: UC-0001, UC-0003
def test_workspace_not_found_is_dod_error() -> None:
    # Why: the CLI catches the DodError base class only; the hierarchy is
    # contractual (DD-0001 §5).
    from dod.errors import DodError

    assert issubclass(WorkspaceNotFound, DodError)
