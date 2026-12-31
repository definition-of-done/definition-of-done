# Trace: UC-0001, UC-0003
"""Failing tests for the artifact loader — DD-0001 §3, errors AR001/AR002/AR003/WA001.

Why: the loader is the single door through which every downstream consumer
(validator, tracer, CLI) reads an artifact. These tests pin the exact
AR001/AR002/AR003 texts (HLD-0001 §9.2), the degraded-document fallback
(WA001), and the id/derived-type rules so error handling can never drift.

Scenario coverage: @UC-0001-S5, @UC-0001-S6, @UC-0001-S7 — Stage 5 evidence for
the artifact-door behavior contract: clean read with derived type (S5), refusal of
missing/unnamed/dirty artifacts by name — AR001/AR002/AR003 (S6), and WA001
degradation without exception (S7). Also @UC-0003-S1's Stage 5 evidence for the
tests-first and declared-scope clauses (written before implementation, tests/
only, AGENTS.md §6); UC-0003 S2-S4 remain enforced by the Stage 6/7 gates and
trace tooling (DD-0002-0004), which cite these suites as they land. The S5-S7
scenarios await Stage 3 signoff with the rest of specs/UC-0001.feature.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dod.artifact import load_artifact
from dod.errors import ArtifactNotFound, InvalidArtifact

AR001 = "Artifact not found: {path}. Run 'dod init' to create a workspace."
AR002 = "Invalid artifact {path}: field '{field}' is required (line 1)."
AR003 = (
    "Invalid artifact {path}: field 'id' is not a clean token ({id!r}); "
    "ids start with a letter and use only letters, digits, '-' or '_'."
)
WA001 = (
    "Warning [WA001] {path}:1: malformed front matter; treating file as "
    "having no metadata. Fix the '---' block."
)


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_workspace(root: Path) -> Path:
    (root / ".dod" / "docs").mkdir(parents=True)
    (root / ".dod" / "specs").mkdir(parents=True)
    return root


# ------------------------------------------------------------------- happy path


# Trace: UC-0001, UC-0003
def test_load_reads_all_fields_and_body(tmp_path: Path) -> None:
    root = _make_workspace(tmp_path)
    path = _write(
        root,
        ".dod/docs/REQ-0001.md",
        "---\nid: REQ-0001\ntitle: Example\nstatus: approved\ntags: [a, b]\n---\n# Body\n",
    )
    art = load_artifact(path)
    assert art.id == "REQ-0001"
    assert art.type == "REQ"
    assert art.path == path
    assert art.data == {
        "id": "REQ-0001",
        "title": "Example",
        "status": "approved",
        "tags": ["a", "b"],
    }
    assert art.body == "# Body\n"
    assert art.degraded is False
    assert art.warnings == []


# Trace: UC-0001, UC-0003
def test_derived_type_strips_trailing_digits(tmp_path: Path) -> None:
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/UC-0003.md", "---\nid: UC-0003\n---\nb\n")
    assert load_artifact(path).type == "UC"


# Trace: UC-0001, UC-0003
def test_derived_type_keeps_letters_when_id_has_no_digits(tmp_path: Path) -> None:
    # Why: ARCH-0001 §3 derives the type by stripping the trailing serial;
    # an id without digits has nothing to strip, so the whole id is the type.
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/ARCH.md", "---\nid: ARCH\n---\nb\n")
    assert load_artifact(path).type == "ARCH"


# Trace: UC-0001, UC-0003
def test_load_file_without_front_matter_is_not_degraded(tmp_path: Path) -> None:
    # Why: "no front matter" is a legal plain document (parse returns {});
    # only a MALFORMED block degrades. Missing 'id' is still AR002.
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/NOTE.md", "# Just a note\n")
    with pytest.raises(InvalidArtifact) as exc:
        load_artifact(path)
    assert str(exc.value) == AR002.format(path=path, field="id")


# ---------------------------------------------------------------- AR001 missing


# Trace: UC-0001, UC-0003
def test_load_missing_file_raises_ar001(tmp_path: Path) -> None:
    root = _make_workspace(tmp_path)
    missing = root / ".dod" / "docs" / "REQ-9999.md"
    with pytest.raises(ArtifactNotFound) as exc:
        load_artifact(missing)
    assert str(exc.value) == AR001.format(path=missing)


# Trace: UC-0001, UC-0003
def test_artifact_not_found_is_dod_error() -> None:
    from dod.errors import DodError, InvalidId

    assert issubclass(ArtifactNotFound, DodError)
    assert issubclass(InvalidArtifact, DodError)
    assert issubclass(InvalidId, DodError)


# ---------------------------------------------------------------- AR002 invalid


# Trace: UC-0001, UC-0003
def test_load_missing_id_raises_ar002(tmp_path: Path) -> None:
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", "---\ntitle: No id\n---\nbody\n")
    with pytest.raises(InvalidArtifact) as exc:
        load_artifact(path)
    assert str(exc.value) == AR002.format(path=path, field="id")


# Trace: UC-0001, UC-0003
def test_load_empty_id_raises_ar002(tmp_path: Path) -> None:
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", "---\nid:\n---\nbody\n")
    with pytest.raises(InvalidArtifact) as exc:
        load_artifact(path)
    assert str(exc.value) == AR002.format(path=path, field="id")


# Trace: UC-0001, UC-0003
def test_load_list_id_raises_ar002(tmp_path: Path) -> None:
    # Why: 'id' must be a scalar; a flow list is the only other value the
    # parser can produce and it is just as invalid.
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", "---\nid: [a, b]\n---\nbody\n")
    with pytest.raises(InvalidArtifact) as exc:
        load_artifact(path)
    assert str(exc.value) == AR002.format(path=path, field="id")


# --------------------------------------------------------------- AR003 id token


# Trace: UC-0001, UC-0003
def test_load_id_with_leading_digit_raises_ar003(tmp_path: Path) -> None:
    # Why: human ruling 2026-12-18 — no leading numbers on artifact types;
    # "0001" would derive type "", a trace node with no type at all.
    from dod.errors import InvalidId

    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", "---\nid: 0001\n---\nbody\n")
    with pytest.raises(InvalidId) as exc:
        load_artifact(path)
    assert str(exc.value) == AR003.format(path=path, id="0001")


# Trace: UC-0001, UC-0003
def test_load_id_with_trailing_newline_raises_ar003(tmp_path: Path) -> None:
    # Why: a quoted "\n" escape is legal grammar producing an illegal id
    # character; the door refuses the defect instead of normalizing it
    # (DD-0001 §3, human ruling 2026-12-18).
    from dod.errors import InvalidId

    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", '---\nid: "REQ-0001\\n"\n---\nbody\n')
    with pytest.raises(InvalidId) as exc:
        load_artifact(path)
    assert str(exc.value) == AR003.format(path=path, id="REQ-0001\n")


# Trace: UC-0001, UC-0003
def test_load_id_with_tab_raises_ar003(tmp_path: Path) -> None:
    # Why: a tab is escape-smuggled whitespace exactly like \n; only space
    # padding is ignored (DD-0001 §3).
    from dod.errors import InvalidId

    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", '---\nid: "REQ-\t0001"\n---\nbody\n')
    with pytest.raises(InvalidId):
        load_artifact(path)


# Trace: UC-0001, UC-0003
def test_load_id_with_interior_whitespace_raises_ar003(tmp_path: Path) -> None:
    from dod.errors import InvalidId

    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", '---\nid: "REQ 0001"\n---\nbody\n')
    with pytest.raises(InvalidId) as exc:
        load_artifact(path)
    assert str(exc.value) == AR003.format(path=path, id="REQ 0001")


# Trace: UC-0001, UC-0003
def test_load_id_space_padding_is_stripped(tmp_path: Path) -> None:
    # Why: human ruling 2026-12-18 — space padding is ignored, never stored;
    # `data` still keeps the front matter exactly as parsed (DD-0001 §3).
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", '---\nid: " REQ-0001 "\n---\nbody\n')
    art = load_artifact(path)
    assert art.id == "REQ-0001"
    assert art.type == "REQ"
    assert art.data["id"] == " REQ-0001 "


# Trace: UC-0001, UC-0003
def test_load_spaces_only_id_raises_ar002_not_ar003(tmp_path: Path) -> None:
    # Why: a whitespace-only id strips to empty — it is "missing" (AR002),
    # not "dirty" (AR003); the AR002 check runs first (DD-0001 §3).
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", '---\nid: "   "\n---\nbody\n')
    with pytest.raises(InvalidArtifact) as exc:
        load_artifact(path)
    assert str(exc.value) == AR002.format(path=path, field="id")


# ---------------------------------------------------------- WA001 degraded mode


# Trace: UC-0001, UC-0003
def test_malformed_front_matter_degrades_not_fails(tmp_path: Path) -> None:
    # Why: HLD-0001 §2.1 recovery — a malformed block must not make the file
    # unreadable: id="", whole text as body, degraded flag and one WA001
    # warning for the CLI to surface.
    root = _make_workspace(tmp_path)
    text = "---\nid REQ-0001\n---\nbody\n"
    path = _write(root, ".dod/docs/REQ-0001.md", text)
    art = load_artifact(path)
    assert art.id == ""
    assert art.type == ""
    assert art.data == {}
    assert art.body == text
    assert art.degraded is True
    assert art.warnings == [WA001.format(path=path)]


# Trace: UC-0001, UC-0003
def test_unclosed_front_matter_degrades(tmp_path: Path) -> None:
    root = _make_workspace(tmp_path)
    text = "---\nid: REQ-0001\nno closing fence\n"
    path = _write(root, ".dod/docs/REQ-0001.md", text)
    art = load_artifact(path)
    assert art.degraded is True
    assert art.body == text
    assert art.warnings == [WA001.format(path=path)]


# Trace: UC-0001, UC-0003
def test_degraded_field_is_false_on_good_files(tmp_path: Path) -> None:
    root = _make_workspace(tmp_path)
    path = _write(root, ".dod/docs/REQ-0001.md", "---\nid: REQ-0001\n---\nb\n")
    assert load_artifact(path).degraded is False
