# Trace: UC-0004
"""Artifact-layer pin: a library collateral file carrying BOTH a file-level
`---` front-matter block and `+++` entries is a fully conformant artifact.

Why: HLD-0002 §2.1 (amended 2027-01-01, owner ruling 2026-12-31) makes
file-level front matter REQUIRED for library collateral (`id` = filename
stem). The collateral-parser side of the coexistence is already pinned
(tests/unit/test_collateral.py's parse-entries happy path); this file pins
the ARTIFACT side end-to-end: `load_artifact` loads the combined file clean
(no AR002/AR003), the workspace walk records no problems and `dod.fm.load`
/ `dod.id.integrity` stay silent (id = stem), and `dod trace` keeps the file
exit-neutral (isolated node — an unknown kind carries no structured edges,
HLD-0001 §3.3). Regression pin: the behavior already exists, so every test
here is green on arrival — it goes red only if the coexistence breaks.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

import dod.cli
from dod.artifact import load_artifact
from dod.cli import main
from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import _REGISTRY, GateContext, RunOptions
from dod.gates.checks import DodFmLoad, DodIdIntegrity
from dod.trace import TraceGraph

SLUG = "trace-graph"


@pytest.fixture(autouse=True)
def _restore_registry() -> Iterator[None]:
    """Snapshot dod.gates._REGISTRY before each test; restore it after.

    Why file-local and autouse: the repo keeps no conftest.py (STD-0001 §7),
    and the CLI test here runs main(), whose registration (register_all +
    register_collateral_checks) mutates the global registry exactly once per
    process and never restores it. Without snapshot/restore every later test
    file in the same process inherits those registrations (the
    test_gates.py `_restore_registry` precedent). The in-place restore keeps
    the module-level list's identity — nothing else ever rebinds it.

    It also restores dod.cli._checks_registered (the test_cli.py precedent):
    a True flag over an emptied registry would make later main() calls skip
    re-registration and silently run zero checks.
    """
    saved_registry = list(_REGISTRY)
    saved_flag = dod.cli._checks_registered
    yield
    _REGISTRY[:] = saved_registry
    dod.cli._checks_registered = saved_flag


# Why this fixture: the amended HLD-0002 §2.1 shape — a leading `---` block
# whose `id` equals the filename stem, then `+++` entries in the body. The
# entry fields are schema-valid (DD-0005 §3) so the file is a real collateral
# file, not a synthetic one.
COLLATERAL_DOC = """\
---
id: trace-graph
---

Collateral for the trace-graph feature.

+++
id: COL-0001
kind: selling-point
claim: Gate checks run fully offline — no data leaves the machine.
tags: [REQ-0001]
verified: false
+++
"""


def _write_collateral(root: Path, docs_subdir: Path) -> Path:
    """Write the collateral fixture under *docs_subdir*, creating parents.

    Why a helper: the loader tests use root ``docs/`` (Workspace falls back
    to it without a ``.dod/`` marker) while the CLI test needs the complete
    ``.dod/`` marker for discovery (DD-0001 §2) — same file, two placements.
    """
    path = root / docs_subdir / "collateral" / f"{SLUG}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(COLLATERAL_DOC, encoding="utf-8")
    return path


def _ctx(tmp_path: Path) -> GateContext:
    """A GateContext over the fixture workspace (test_checks.py `_h1_ctx` shape).

    Why a real graph build: the checks read the artifact layer the production
    walk discovers; the build also proves the slug-kind node admits into the
    trace graph at all (as an isolated node — Evidence B of the amendment
    analysis).
    """
    ws = Workspace(tmp_path)
    graph = TraceGraph()
    graph.build(ws)
    return GateContext(
        ws=ws,
        graph=graph,
        specs=ws.all_specs(),
        code=CodeIndex(),
        options=RunOptions(),
    )


# Trace: UC-0004
def test_collateral_file_with_front_matter_loads_clean(tmp_path: Path) -> None:
    # Why: HLD-0002 §2.1 (amended) — the artifact parser reads the leading
    # `---` block and stops there; the `+++` entries ride in the body
    # byte-preserved. A clean load proves neither AR002 (missing/empty id)
    # nor AR003 (dirty id) fires: the slug id is a clean token.
    path = _write_collateral(tmp_path, Path("docs"))
    art = load_artifact(path)
    assert art.id == SLUG
    assert art.degraded is False
    assert art.warnings == []
    # Why assert the entries survive: the artifact load must not consume or
    # mangle the `+++` blocks — the collateral parser reads them from the
    # same file afterwards (coexistence, DD-0005 §1).
    assert "+++" in art.body
    assert "id: COL-0001" in art.body


# Trace: UC-0004
def test_collateral_file_passes_fm_load_and_id_integrity(tmp_path: Path) -> None:
    # Why: the two gates the amendment activates for library collateral —
    # `dod.fm.load` (the ws.problems channel: the walk records AR002-class
    # defects there) and `dod.id.integrity` (rule 2's stem==id). A conformant
    # collateral file (`id` = filename stem) must produce zero findings in
    # both, and the walk itself must record no problems.
    _write_collateral(tmp_path, Path("docs"))
    ctx = _ctx(tmp_path)
    assert ctx.ws.problems == []
    assert DodFmLoad().run(ctx).findings == ()
    assert DodIdIntegrity().run(ctx).findings == ()


# Trace: UC-0004
def test_trace_stays_exit_neutral_for_collateral_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Why: HLD-0001 §3.3 — isolated nodes never affect the exit code. A
    # collateral file's slug kind carries no structured edges (no REQ/UC
    # citation in front matter), so it is an isolated node: plain `dod trace`
    # exits 0 and omits it from the text surface. Same fixture shape as
    # test_cli.py's isolated-node tests (complete `.dod/` marker, real CLI).
    (tmp_path / ".dod" / "specs").mkdir(parents=True)
    _write_collateral(tmp_path, Path(".dod") / "docs")

    code = main(["trace", "--cwd", str(tmp_path)])
    captured = capsys.readouterr()

    assert code == 0
    assert SLUG not in captured.out
