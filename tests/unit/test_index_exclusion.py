# Trace: DD-0002 §2
"""Failing tests for the index.md exclusion — owner ruling 2026-12-26 (#39 flag 2a/2b).

Why: `docs/index.md` is the traceability INDEX — a generated, sentinel-wrapped
table (HLD-0001 §3, DD-0002 §2; `dod init` scaffolds it) — and NOT an artifact
kind: HLD-0001 §2.2's required-fields table gives `index` no row, and the
index "will NEVER have an `id`" (owner ruling 2026-12-26). The generic
`docs_dir/**/*.md` walk in `all_artifacts()` over-collected it: `load_artifact`
raised AR002 ("field 'id' is required") on every walk, the defect landed in
`Workspace.problems`, and `dod.fm.load` reported the index as a broken
artifact (5 copies on the real repo — the non-idempotent walk re-appends per
call, measured 2026-12-26 in OUTSTANDING-WORK #39). The ruling: artifact
discovery must EXCLUDE the index — an exact-path skip of `docs_dir/index.md`
(#39 amendment), never a stem/filename allowlist (which would silently
swallow unexpected .md files — the same defect class #39 rejected for the
front-matter-presence rule). Red at import-time behaviour: the walk currently
collects/flags index.md; green arrives with the collection.py skip.
"""

from __future__ import annotations

from pathlib import Path

from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import GateContext, RunOptions
from dod.gates.checks import DodFmLoad
from dod.trace import TraceGraph


def _write(path: Path, text: str) -> Path:
    """Write *text* to *path*, creating parent dirs; return the path.

    Why: fixtures build real trees under tmp_path (STD-0001 §7: no mocking,
    the repo tree is never touched), and several need nested dirs that do
    not exist yet.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _md(id_: str) -> str:
    """Minimal VALID artifact document whose front-matter id is *id_*."""
    return f"---\nid: {id_}\n---\nbody\n"


def _index_md() -> str:
    """The real repo's index shape: NO front matter, NO id, sentinel table.

    Why this shape: it mirrors the actual `docs/index.md` the owner flagged
    (line 1 is prose, not a `---` fence) — `load_artifact` therefore parses
    no metadata and raises AR002 on the missing `id`, exactly the defect the
    walk used to record for the index.
    """
    return (
        "# Requirements Index\n"
        "\n"
        "<!-- dod:index:begin -->\n"
        "| REQ | UCs | Specs | HLDs | DDs | Tests | Collateral |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
        "<!-- dod:index:end -->\n"
    )


# Trace: DD-0002 §2
def test_all_artifacts_excludes_docs_index_md(tmp_path: Path) -> None:
    """The generated index never enters the artifact walk, and its (non-)id
    never lands in problems."""
    # Why: owner ruling 2026-12-26 (#39 flag 2a/2b) — the index is SPECIAL,
    # will NEVER have an id, and artifact discovery must EXCLUDE it; HLD
    # §2.2 gives it no artifact-type row, so it is not an artifact at all.
    # Red state: the walk loads index.md, raises AR002, records it in
    # problems → the `problems == []` assert fails (and the owner's
    # fm.load FAILs are this exact record, 5 copies per #39's measurement).
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "index.md", _index_md())
    req = _write(tmp_path / "docs" / "REQ-0001.md", _md("REQ-0001"))

    ws = Workspace(tmp_path)
    arts = ws.all_artifacts()

    assert [a.path for a in arts] == [req]  # index.md excluded, REQ kept
    assert ws.problems == []  # no AR002 recorded for the index


# Trace: DD-0002 §2
def test_index_exclusion_is_exact_path_not_filename(tmp_path: Path) -> None:
    """Only `docs_dir/index.md` is the index; a nested `index.md` is an
    ordinary .md file and stays on the normal artifact channel."""
    # Why: the #39 amendment pins an EXACT-PATH skip ("exact-path skip of
    # docs_dir/index.md"). A filename-based exclusion would silently swallow
    # unrelated files named index.md; this test pins the narrowness — the
    # nested file is collected like any other artifact.
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "index.md", _index_md())  # THE index → excluded
    nested = _write(
        tmp_path / "docs" / "sub" / "index.md", _md("INDEX-0001")
    )  # ordinary file → collected

    ws = Workspace(tmp_path)
    arts = ws.all_artifacts()

    assert [a.path for a in arts] == [nested]
    assert ws.problems == []


# Trace: DD-0002 §2
def test_index_md_with_an_id_is_still_excluded(tmp_path: Path) -> None:
    """The exclusion is by PATH, not by content: a stray `id` on index.md
    must not re-admit it as an artifact."""
    # Why: the ruling excludes the index by identity ("index is SPECIAL ...
    # discovery must EXCLUDE it"), never by inspecting front matter. A
    # content-based rule ("skip id-less files") would re-admit an index.md
    # that carries an id (e.g. hand-edited fixtures) and re-subject it to
    # id.integrity / orphan / field checks — the exact over-collection the
    # ruling ends.
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(
        tmp_path / "docs" / "index.md",
        "---\nid: index\n---\n" + _index_md(),
    )

    ws = Workspace(tmp_path)
    assert ws.all_artifacts() == []
    assert ws.problems == []


# Trace: DD-0003 §3
def test_fm_load_is_silent_on_index_md(tmp_path: Path) -> None:
    """End-to-end on the owner's complaint: a workspace holding a real-shape
    index.md plus valid artifacts produces ZERO `dod.fm.load` findings."""
    # Why: the fm.load check consumes two channels — ws.problems (the
    # loader's AR002 records) and a direct re-walk for AR003. The walk skip
    # empties channel 1 for the index, and channel 2 already passes AR002
    # files through (they are recorded, not re-emitted), so the index
    # produces nothing. Red state: graph.build's walk records the index's
    # AR002 in problems → exactly one FAIL finding here (the real repo
    # shows 5 copies because the CLI walks five times before fm.load runs).
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "REQ-0001.md", _md("REQ-0001"))
    _write(tmp_path / "docs" / "index.md", _index_md())

    ws = Workspace(tmp_path)
    graph = TraceGraph()
    graph.build(ws)  # the walk that used to record the index's AR002
    ctx = GateContext(
        ws=ws,
        graph=graph,
        specs=ws.all_specs(),
        code=CodeIndex(),
        options=RunOptions(),
    )

    assert DodFmLoad().run(ctx).findings == ()