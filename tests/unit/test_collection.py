# Trace: UC-0002
"""Failing tests for the Workspace collection — DD-0002 §2.

Why: every M3 command (trace, index, check) begins from a Workspace that
collects the repository's artifacts and spec headers. DD-0002 §2 (as amended
by the §10 G4/G5/G7/G8 entries) pins that collection contract: a thin frozen
view over an already-discovered root with no discovery logic of its own,
`.dod/`-aware `docs_dir`/`specs_dir` resolution, a walk that never dies on one
bad file (HLD-0001 §9.2 rule 2: never silently skip), and a lightweight
commented-header scanner for feature files that `load_artifact` cannot read.
These tests are red at import — `dod.collection` does not exist yet; green
arrives with the implementation slice.
"""

from __future__ import annotations

from pathlib import Path

from dod.collection import SpecHeader, Workspace

from dod.workspace import discover

# Exact texts pinned by DD-0001 §3 and re-pinned here because the collection
# walk is the channel that surfaces them (DD-0002 §2): AR002 for an id-less
# file lands in `problems`; WA001 rides along on a degraded artifact.
AR002 = "Invalid artifact {path}: field '{field}' is required (line 1)."
WA001 = (
    "Warning [WA001] {path}:1: malformed front matter; treating file as "
    "having no metadata. Fix the '---' block."
)


def _write(root: Path, rel: str, text: str) -> Path:
    """Write *rel* under *root*, creating parent dirs, and return its path.

    Why: tests build real trees under tmp_path (no filesystem mocking,
    STD-0001), and several fixtures need nested paths (docs/sub/, .dod/specs/)
    that do not exist yet, so the helper must create the whole chain.
    """
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _md(id_: str) -> str:
    """Return a minimal VALID artifact document whose front-matter id is *id_*.

    Why: all_artifacts() loads every .md with DD-0001's load_artifact, which
    raises AR002 when 'id' is absent; clean fixtures must carry a valid id or
    the walk would record a problem instead of returning the artifact.
    """
    return f"---\nid: {id_}\n---\nbody\n"


def _complete_dod(root: Path) -> Path:
    """Create a COMPLETE .dod/ layout (.dod/docs + .dod/specs); return root.

    Why: DD-0002 §2 resolves docs_dir/specs_dir under .dod/ only when BOTH
    subdirectories exist; most fixtures need that complete layout first.
    """
    (root / ".dod").mkdir(parents=True)
    (root / ".dod" / "docs").mkdir()
    (root / ".dod" / "specs").mkdir()
    return root


# --------------------------------------------------- layout: directory resolution


# Trace: UC-0002
def test_complete_dod_layout_wins_over_root_dirs(tmp_path: Path) -> None:
    # Why: DD-0002 §2 (G7) — a COMPLETE .dod/ (both docs/ and specs/) wins over
    # root docs/ + specs/, so .dod/-layout workspaces keep their directories.
    _complete_dod(tmp_path)
    (tmp_path / "docs").mkdir()  # root dirs exist too...
    (tmp_path / "specs").mkdir()  # ...but must NOT be the ones selected
    ws = Workspace(tmp_path)
    assert ws.root == tmp_path
    assert ws.docs_dir == tmp_path / ".dod" / "docs"
    assert ws.specs_dir == tmp_path / ".dod" / "specs"


# Trace: UC-0002
def test_bare_workspace_uses_root_dirs(tmp_path: Path) -> None:
    # Why: with no .dod/ at all the layout is the root docs/ + specs/ (DD-0002 §2).
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    ws = Workspace(tmp_path)
    assert ws.docs_dir == tmp_path / "docs"
    assert ws.specs_dir == tmp_path / "specs"


# Trace: UC-0002
def test_incomplete_dod_falls_back_to_root_dirs(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — completeness requires BOTH .dod/docs AND .dod/specs. A
    # .dod/ holding only docs/ is incomplete, so root docs/ + specs/ win and the
    # partial .dod/docs must not be chosen.
    (tmp_path / ".dod" / "docs").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    ws = Workspace(tmp_path)
    assert ws.docs_dir == tmp_path / "docs"
    assert ws.specs_dir == tmp_path / "specs"
    assert ws.docs_dir != tmp_path / ".dod" / "docs"


# Trace: UC-0002
def test_missing_dirs_yield_empty_walks(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — a missing docs/ or specs/ directory is an empty result,
    # not an error; the walks must return [] and never raise.
    (tmp_path / ".git").mkdir()  # a valid workspace marker; no docs/ or specs/
    ws = Workspace(tmp_path)
    assert ws.all_artifacts() == []
    assert ws.all_specs() == []


# Trace: UC-0002
def test_workspace_root_matches_discover(tmp_path: Path) -> None:
    # Why: Workspace is a thin frozen view over an ALREADY-discovered root
    # (DD-0002 §2, G4 — no discovery logic inside), so composing it with
    # DD-0001's discover() must round-trip the same root.
    (tmp_path / ".git").mkdir()
    start = tmp_path / "nested" / "dir"
    start.mkdir(parents=True)
    root = discover(start)
    assert root == tmp_path
    assert Workspace(root).root == root


# ------------------------------------------------------------- all_artifacts() walk


# Trace: UC-0002
def test_all_artifacts_returns_sorted_markdown_only(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — the walk covers docs_dir/**/*.md (recursive, so a nested
    # subdir .md is included), skips non-.md files, and returns a deterministic
    # path-sorted order (HLD-0001 §9.2 rule 5).
    _complete_dod(tmp_path)
    req = _write(tmp_path, ".dod/docs/REQ-0001.md", _md("REQ-0001"))
    uc = _write(tmp_path, ".dod/docs/UC-0001.md", _md("UC-0001"))
    nested = _write(tmp_path, ".dod/docs/sub/UC-0002.md", _md("UC-0002"))
    _write(tmp_path, ".dod/docs/notes.txt", "not an artifact\n")  # ignored

    paths = [a.path for a in Workspace(tmp_path).all_artifacts()]
    assert paths == sorted(paths)  # sorted by path
    assert set(paths) == {req, uc, nested}  # .txt excluded, nested .md included


# Trace: UC-0002
def test_degraded_artifact_is_included_with_wa001_warning(tmp_path: Path) -> None:
    # Why: DD-0002 §2 (WA001) — a malformed front-matter block degrades the file
    # (degraded=True, one WA001 warning) but is still COLLECTED; it is neither
    # dropped nor fatal.
    _complete_dod(tmp_path)
    bad = _write(tmp_path, ".dod/docs/REQ-0001.md", "---\nid: REQ-0001\nno closing fence\n")
    good = _write(tmp_path, ".dod/docs/UC-0001.md", _md("UC-0001"))

    by_path = {a.path: a for a in Workspace(tmp_path).all_artifacts()}
    assert set(by_path) == {bad, good}  # both collected, walk did not stop
    assert by_path[bad].degraded is True
    assert by_path[bad].warnings == [WA001.format(path=bad)]
    assert by_path[good].degraded is False


# Trace: UC-0002
def test_id_less_file_lands_in_problems_and_walk_continues(tmp_path: Path) -> None:
    # Why: DD-0002 §2 (G8, HLD-0001 §9.2 rule 2) — an id-less file raises AR002,
    # which the walk records in problems and moves past; it never aborts the walk
    # and never silently skips the defect.
    _complete_dod(tmp_path)
    id_less = _write(tmp_path, ".dod/docs/REQ-9999.md", "---\ntitle: No id here\n---\nbody\n")
    good = _write(tmp_path, ".dod/docs/UC-0001.md", _md("UC-0001"))

    ws = Workspace(tmp_path)
    arts = ws.all_artifacts()
    assert [a.path for a in arts] == [good]  # walk continued; good file returned
    assert ws.problems == [AR002.format(path=id_less, field="id")]  # the AR002 message


# Trace: UC-0002
def test_problems_starts_empty_on_a_clean_tree(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — problems accumulates only defects; a clean tree leaves it
    # empty before AND after the walk.
    _complete_dod(tmp_path)
    _write(tmp_path, ".dod/docs/REQ-0001.md", _md("REQ-0001"))
    ws = Workspace(tmp_path)
    assert ws.problems == []
    ws.all_artifacts()
    assert ws.problems == []


# ---------------------------------------------------------- all_specs() header scan


# Trace: UC-0002
def test_full_commented_header_is_extracted(tmp_path: Path) -> None:
    # Why: DD-0002 §2 (G5) — feature headers are COMMENTED (# id:, # uc:,
    # # req:), which load_artifact cannot read; the scanner extracts them into a
    # SpecHeader(id, uc, reqs).
    _complete_dod(tmp_path)
    _write(
        tmp_path,
        ".dod/specs/UC-0002.feature",
        "# ---\n"
        "# id: SPEC-UC-0002\n"
        "# uc: UC-0002\n"
        "# req: REQ-0001\n"
        "# ---\n"
        "\n"
        "Feature: traceability\n",
    )
    headers = Workspace(tmp_path).all_specs()
    assert len(headers) == 1
    header = headers[0]
    assert isinstance(header, SpecHeader)
    assert header.id == "SPEC-UC-0002"
    assert header.uc == "UC-0002"
    assert header.reqs == ["REQ-0001"]


# Trace: UC-0002
def test_missing_id_falls_back_to_filename_stem(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — when '# id:' is absent the id falls back to the filename
    # stem (UC-0002.feature -> UC-0002), never to an empty value.
    _complete_dod(tmp_path)
    _write(
        tmp_path,
        ".dod/specs/UC-0002.feature",
        "# ---\n# uc: UC-0002\n# req: REQ-0001\n# ---\n\nFeature: no id key\n",
    )
    headers = Workspace(tmp_path).all_specs()
    assert len(headers) == 1
    assert headers[0].id == "UC-0002"


# Trace: UC-0002
def test_req_tags_merge_with_req_header_dedup_and_sort(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — reqs is the '# req:' value PLUS every @REQ-xxxx tag in
    # the file, deduplicated and sorted; REQ-0002 (header and tag) appears once.
    _complete_dod(tmp_path)
    _write(
        tmp_path,
        ".dod/specs/UC-0003.feature",
        "# ---\n"
        "# id: SPEC-UC-0003\n"
        "# uc: UC-0003\n"
        "# req: REQ-0002\n"
        "# ---\n"
        "\n"
        "Feature: tagged\n"
        "  Body cites @REQ-0001, @REQ-0002 and @REQ-0003.\n",
    )
    headers = Workspace(tmp_path).all_specs()
    assert len(headers) == 1
    assert headers[0].reqs == ["REQ-0001", "REQ-0002", "REQ-0003"]


# Trace: UC-0002
def test_headerless_feature_yields_empty_uc_and_tag_reqs(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — a feature file with NO header keys still yields a
    # SpecHeader (missing keys -> empty values, never raise): id falls back to the
    # stem, uc is empty, reqs comes only from the @REQ tag.
    _complete_dod(tmp_path)
    _write(
        tmp_path,
        ".dod/specs/UC-0004.feature",
        "Feature: legacy, no header\n"
        "  Scenario: still collected\n"
        "    Then it references @REQ-0005\n",
    )
    headers = Workspace(tmp_path).all_specs()
    assert len(headers) == 1
    header = headers[0]
    assert header.id == "UC-0004"  # filename stem
    assert header.uc == ""  # no '# uc:' key
    assert header.reqs == ["REQ-0005"]  # only from the @REQ tag


# Trace: UC-0002
def test_all_specs_sorted_by_id(tmp_path: Path) -> None:
    # Why: DD-0002 §2 — all_specs() is deterministic, sorted by SpecHeader.id
    # (not filename), so report order never depends on directory order.
    _complete_dod(tmp_path)
    # Filenames deliberately disagree with ids so the sort key is proven.
    _write(tmp_path, ".dod/specs/z.feature", "# ---\n# id: SPEC-0001\n# ---\n\nFeature: z\n")
    _write(tmp_path, ".dod/specs/a.feature", "# ---\n# id: SPEC-0002\n# ---\n\nFeature: a\n")
    _write(tmp_path, ".dod/specs/m.feature", "# ---\n# id: SPEC-0003\n# ---\n\nFeature: m\n")
    ids = [h.id for h in Workspace(tmp_path).all_specs()]
    assert ids == ["SPEC-0001", "SPEC-0002", "SPEC-0003"]
