# Trace: UC-0001, UC-0003
"""Red suite for the apply_fixes hook - DD-0003 §4, slice DD-0003j/j1.

Why: §4's fixable list is exhaustive (IX003 table rewrite, degraded
front matter block synthesis, missing index creation) and the hook
signature is a binding mirror pin (DD-0004 §1). These tests are RED by
design: the stub's NotImplementedError must surface in test bodies, never
at import or collection (DD-0001e/DD-0002c/slice-i precedent). The
implementation that turns them green lands at j2 - no test here pins an
algorithm, only the observable contract.

Scenario coverage: @UC-0001 (gate pass/fail - --fix is part of the
dod check contract) and @UC-0003 (approve, don't redo - mechanical fixes
remove redo work; the idempotence red is its direct expression).
"""

from __future__ import annotations

from pathlib import Path

from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.fixes import apply_fixes
from dod.gates import CheckResult, Finding, GateContext, RunOptions
from dod.gates.checks import DodFmDegraded, DodIndexDrift, DodIndexExpected
from dod.index import render_table
from dod.trace import TraceGraph

# Why verbatim sentinels: DD-0002 §2 pins the two sentinel lines as the
# public file format; fixtures write them literally, never from the
# module's private constants (test_checks.py precedent).
_IDX_BEGIN = "<!-- dod:index:begin -->"
_IDX_END = "<!-- dod:index:end -->"


def _write(path: Path, text: str) -> None:
    """Write *text* to *path*, creating parent directories as needed.

    Why: keeps each test's setup to one line per file; tmp_path only, the
    repo tree is never touched (STD-0001 §7: file-local fixtures, no
    conftest).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _h1_ctx(tmp_path: Path, *, build: bool = True, fix: bool = False) -> GateContext:
    """A GateContext whose Workspace scans real artifacts under tmp_path/docs.

    Why file-local (STD-0001 §7): mirrors test_checks.py's builder so the
    fixtures read identically across the suites. build=False skips the
    real TraceGraph build for fixtures the build would reject before the
    hook runs - the failure must come from the hook, never the fixture
    (DD-0003 §5: the crash channel is not the contract).
    """
    ws = Workspace(tmp_path)
    graph = TraceGraph()
    if build:
        graph.build(ws)
    return GateContext(ws=ws, graph=graph, specs=ws.all_specs(),
                       code=CodeIndex(ignore=()),
                       options=RunOptions(fix=fix))


# Trace: UC-0001, UC-0003
def test_apply_fixes_index_drift_rewrites_table(tmp_path: Path) -> None:
    # Why: §4 lists IX003 (dod.index.drift) as fixable - "rewrite table".
    # The repair is sync_index's paired-sentinel replacement (DD-0002 §2),
    # so the fixed file holds exactly render_table(graph) between the
    # verbatim sentinels; sync_index never touches text outside them.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    index = tmp_path / "docs" / "index.md"
    _write(index, f"{_IDX_BEGIN}\n| WRONG | table |\n{_IDX_END}\n")
    ctx = _h1_ctx(tmp_path)
    results = [DodIndexDrift().run(ctx)]
    assert len(results[0].findings) == 1
    assert results[0].findings[0].fixable

    apply_fixes(ctx, results)

    # Byte-exact: sync_index's block shape is f"{BEGIN}\n{table}\n{END}\n"
    # (DD-0002 §2), and the fixture holds nothing outside the sentinels.
    assert index.read_text(encoding="utf-8") == (
        f"{_IDX_BEGIN}\n{render_table(ctx.graph)}\n{_IDX_END}\n"
    )


# Trace: UC-0001, UC-0003
def test_apply_fixes_missing_index_creates_file(tmp_path: Path) -> None:
    # Why: §4 lists the missing index (dod.index.expected) as fixable -
    # "create"; sync_index's no-file branch holds the block (DD-0002 §2).
    # IX002 fires its WARN only under RunOptions.fix=True (§3), so the
    # fixture requests fix.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    ctx = _h1_ctx(tmp_path, fix=True)
    results = [DodIndexExpected().run(ctx)]
    assert len(results[0].findings) == 1
    assert results[0].findings[0].fixable

    apply_fixes(ctx, results)

    index = tmp_path / "docs" / "index.md"
    assert index.is_file()
    assert index.read_text(encoding="utf-8") == (
        f"{_IDX_BEGIN}\n{render_table(ctx.graph)}\n{_IDX_END}\n"
    )


# Trace: UC-0001, UC-0003
def test_apply_fixes_degraded_front_matter_synthesizes_block(tmp_path: Path) -> None:
    # Why: §4 lists degraded front matter (dod.fm.degraded) as fixable -
    # "synthesize block". DD-0001 §4: id ALWAYS comes from the filename
    # stem (here REQ-0004, not the malformed block's REQ-0001); DD-0001
    # §5: front matter only, body preserved byte-for-byte. The malformed
    # block's content is discarded, not salvaged: salvage is written down
    # nowhere (§4's list is exhaustive; per-kind field enforcement is
    # future campaign #37). Build stays at the default: the degraded
    # fixture is build-tolerant (the loader's WA001 recovery returns it
    # as-is; test_checks.py's FM002 red runs the same fixture through the
    # real build).
    doc = tmp_path / "docs" / "REQ-0004.md"
    _write(doc, "---\nid REQ-0001\n---\nbody\n")
    ctx = _h1_ctx(tmp_path)
    results = [DodFmDegraded().run(ctx)]
    assert len(results[0].findings) == 1
    assert results[0].findings[0].fixable

    apply_fixes(ctx, results)

    # Byte-exact: render's shape is contractual (test_front_matter.py
    # pins render({"id": ...}, "body\n") == "---\nid: ...\n---\nbody\n").
    assert doc.read_text(encoding="utf-8") == "---\nid: REQ-0004\n---\nbody\n"


# Trace: UC-0001, UC-0003
def test_apply_fixes_is_idempotent_on_clean_file(tmp_path: Path) -> None:
    # Why: DD-0001 §5 / HLD-0001 §8 property: fixing an already-clean
    # file is byte-identical. A stale fixable FM002 finding over a clean
    # file must leave the bytes untouched - the synthesis reproduces them.
    doc = tmp_path / "docs" / "REQ-0004.md"
    _write(doc, "---\nid: REQ-0004\n---\nbody\n")
    ctx = _h1_ctx(tmp_path)
    finding = Finding(
        "dod.fm.degraded", "WARN", str(doc), 1,
        "degraded front matter; run dod check --fix", fixable=True,
    )
    results = [CheckResult("dod.fm.degraded", None, (finding,))]

    apply_fixes(ctx, results)

    assert doc.read_text(encoding="utf-8") == "---\nid: REQ-0004\n---\nbody\n"


# Trace: UC-0001, UC-0003
def test_apply_fixes_noop_on_non_fixable_findings(tmp_path: Path) -> None:
    # Why: §4 verbatim - --fix never touches findings whose fix would
    # change semantics (coverage gaps, dangling edges): the tool cannot
    # invent intent, only formatting. A fixable=False finding must leave
    # every byte alone and raise nothing.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    ctx = _h1_ctx(tmp_path)
    before = {p: p.read_bytes() for p in sorted(tmp_path.rglob("*.md")) if p.is_file()}
    finding = Finding(
        "dod.graph.orphan", "WARN", str(tmp_path / "docs" / "REQ-0001.md"), 1,
        "node REQ-0001 has no edges", fixable=False,
    )
    results = [CheckResult("dod.graph.orphan", None, (finding,))]

    apply_fixes(ctx, results)

    after = {p: p.read_bytes() for p in sorted(tmp_path.rglob("*.md")) if p.is_file()}
    assert before == after


# Trace: UC-0001, UC-0003
def test_apply_fixes_workspace_error_becomes_finding_not_crash(
    tmp_path: Path,
) -> None:
    # Why: DD-0004 §1 - workspace errors inside --fix (unwritable file)
    # become findings, not crashes. Fixture: docs/index.md occupied by a
    # DIRECTORY, so sync_index's read raises IsADirectoryError (a
    # root-safe unwritable; chmod would not bind root). build=False: the
    # build would reject the directory-as-artifact (the walk catches only
    # InvalidArtifact, not ArtifactNotFound), and the crash must come from
    # the hook's handling, never the fixture. Under the verbatim -> None
    # signature the only channel is an in-place append to *results*
    # (recorded reading, DD-0003j.plan): CheckResult is frozen, so the
    # hook appends a new CheckResult - one FAIL finding under the
    # TRIGGERING check's id, no coined id, naming the path.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    (tmp_path / "docs" / "index.md").mkdir(parents=True)
    ctx = _h1_ctx(tmp_path, build=False)
    index = tmp_path / "docs" / "index.md"
    finding = Finding(
        "dod.index.drift", "FAIL", str(index), None,
        "index table differs from render_table(graph)", fixable=True,
    )
    results = [CheckResult("dod.index.drift", 8, (finding,))]

    apply_fixes(ctx, results)  # must not raise

    assert len(results) == 2, "the hook must append exactly one error result in place"
    added = results[1].findings
    assert len(added) == 1
    assert added[0].check == "dod.index.drift"  # triggering id - no coined name
    assert added[0].severity == "FAIL"
    assert "index.md" in added[0].message


# Trace: UC-0001, UC-0003
def test_apply_fixes_ignores_fixable_findings_outside_section4(
    tmp_path: Path,
) -> None:
    # Why: §4 verbatim - the fixable list is EXHAUSTIVE (IX003, degraded
    # front matter, missing index); nothing else may be fixed, today or
    # when future checks gain fixable=True. An unknown id: no write, no
    # crash (anything beyond that is not pinned).
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    ctx = _h1_ctx(tmp_path)
    before = {p: p.read_bytes() for p in sorted(tmp_path.rglob("*.md")) if p.is_file()}
    finding = Finding(
        "dod.unknown.check", "FAIL", str(tmp_path / "docs" / "REQ-0001.md"), 1,
        "some future check's problem", fixable=True,
    )
    results = [CheckResult("dod.unknown.check", None, (finding,))]

    apply_fixes(ctx, results)  # must not raise

    after = {p: p.read_bytes() for p in sorted(tmp_path.rglob("*.md")) if p.is_file()}
    assert before == after
