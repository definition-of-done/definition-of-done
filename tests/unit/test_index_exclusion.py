# Trace: DD-0002 §2
"""Failing tests for the index.md exclusion — owner ruling, issue #39
(stem ruling 2026-12-26; design re-opened and re-confirmed 2026-12-29).

Why: `docs/index.md` is the traceability INDEX — a generated, sentinel-wrapped
table (HLD-0001 §3, DD-0002 §2; `dod init` scaffolds it) — and NOT an artifact
kind: HLD-0001 §2.2's required-fields table gives `index` no row, and the
index "will NEVER have an `id`" (owner ruling 2026-12-26). The generic
`docs_dir/**/*.md` walk in `all_artifacts()` over-collected it: `load_artifact`
raised AR002 ("field 'id' is required") on every walk, the defect landed in
`Workspace.problems`, and `dod.fm.load` reported the index as a broken
artifact (5 copies on the real repo — the non-idempotent walk re-appends per
call, measured 2026-12-26 in OUTSTANDING-WORK #39).

The live ruling (DD-0002 §10's 2026-12-29 entry; issue #39 comments 09:28
draft + 09:59 clarification + 2026-12-29 re-confirmation, comment 8168657339):
the discovery skip keys on the `index.md` STEM — any index.md at any depth
under docs_dir is a hub doc (the shared set DEFINED in DD-0003 §10, issue
#38), never an artifact candidate — and the problems channel records each
distinct defect message at most once per Workspace instance. The 09:28
draft's exact-path guardrail is REVERSED (its clause 2, the dedupe, rides
along unchanged). This file pins the stem skip, the dedupe, and the
gate-not-weakened pins; the three mechanism-independent tests (root-index
exclusion, id-carried exclusion, fm.load silence) stood from the 571857a
slice.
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
def test_nested_index_md_is_also_skipped(tmp_path: Path) -> None:
    """Any `index.md` at any depth is a hub doc — the STEM ruling, not the
    exact path: a nested index.md is skipped too, knowingly."""
    # Why: the owner re-opened #39's design and re-confirmed (2026-12-29,
    # issue #39 comment 8168657339; DD-0002 §10's 2026-12-29 entry): the
    # discovery skip keys on the `index.md` STEM — any index.md at any depth
    # under docs_dir is a hub doc (DD-0003 §10's shared set), never an
    # artifact candidate. This REPLACES the exact-path pin (571857a's
    # guardrail, reversed by the 09:59 clarification): the nested file
    # carries a valid id and is STILL skipped — the stem keys on the name,
    # not the content, and the owner knowingly accepted the blind spot (a
    # real artifact named index.md anywhere is also skipped).
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "index.md", _index_md())  # root hub → skipped
    _write(
        tmp_path / "docs" / "sub" / "index.md", _md("INDEX-0001")
    )  # nested, id-carrying → STILL skipped

    ws = Workspace(tmp_path)
    arts = ws.all_artifacts()

    assert [a.path for a in arts] == []  # both index.md files skipped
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


# Trace: DD-0002 §2
def test_repeated_walks_record_each_defect_once(tmp_path: Path) -> None:
    """The problems channel is idempotent: three walks over one id-less
    artifact record ONE entry, not three (one-record-per-defect)."""
    # Why: DD-0002 §10's 2026-12-29 entry, clause 2 (issue #39) — the walk
    # appends each distinct defect message at most once per Workspace
    # instance. The append site is non-idempotent today: every
    # all_artifacts() call re-appends the same AR002, which is the
    # multiplicity that made ONE defect report 5/3/14 fm.load FAILs across
    # invocations (#39's measured class). Rejected alternative: reset-per-
    # walk — a consumer's view would depend on which checks ran last. Red
    # reason: three walks → three identical entries.
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "REQ-9999.md", "---\ntitle: No id here\n---\nbody\n")

    ws = Workspace(tmp_path)
    ws.all_artifacts()
    ws.all_artifacts()
    arts = ws.all_artifacts()

    assert arts == []  # the defective file is never collected
    assert len(ws.problems) == 1  # ONE record across three walks


# Trace: DD-0002 §2
def test_id_less_real_artifact_still_fails_ar002_exactly_once(
    tmp_path: Path,
) -> None:
    """Gate-not-weakened pin: an id-less REAL artifact at a non-index path
    still FAILs AR002 — recorded exactly once, even across repeated walks."""
    # Why: the stem skip excludes hub docs, never real artifacts. DD-0002
    # §10's 2026-12-29 guardrail: AR002/AR003 FAIL behavior for real
    # artifacts is UNCHANGED — an id-less file at any path that is not an
    # index.md still FAILs, exactly once. A stem-based implementation that
    # swallowed too much, or a dedupe keyed on something other than the
    # exact message, breaks this pin. Red reason: two walks → two entries
    # (the dedupe clause is not yet implemented); the AR002 record itself
    # already works — the gate bites, it just bites twice today.
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "REQ-9999.md", "---\ntitle: No id here\n---\nbody\n")
    good = _write(tmp_path / "docs" / "REQ-0001.md", _md("REQ-0001"))

    ws = Workspace(tmp_path)
    first = ws.all_artifacts()
    second = ws.all_artifacts()

    assert [a.path for a in first] == [good]  # the walk continued
    assert [a.path for a in second] == [good]
    assert len(ws.problems) == 1  # exactly once across two walks
    assert "REQ-9999.md" in ws.problems[0]  # names the defective file
    assert "field 'id' is required" in ws.problems[0]  # AR002's message
