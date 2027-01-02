# Trace: UC-0016
"""Failing tests for the read-side contract substrate — DD-0009 §1/§2 (contract.py).

Why this file exists first: `dod install` may only classify and write files it
can prove it owns. The ownership marker (`dod/OWNERSHIP.json`, HLD-0004 D1) and
the pointer wiring state (UC-0016's one-line pointer, HLD-0004 §2.4) are the
inputs every refusal and every WARN rides on, so `contract.py`'s pure reads —
manifest parsing (safe default: missing/unparseable ⇒ nothing owned ⇒ refuse)
and pointer detection — are pinned before the write side lands.

Red state (declared, tests-first): `dod.contract` does not exist yet, so every
test below fails on its in-function import — ModuleNotFoundError, the expected
red. Imports are lazy (inside each test) on purpose: collection must succeed
and the failure must be per-test, never a collection error (DD-0002b lesson,
cited by test_init.py/test_cli.py). Green arrives with the REQ-0004 synthesis
slice (DD-0009 Stage 6).

Scope note: `plan_install` lives in contract.py per DD-0009 §1's normative
signature block (pure classification, never writes), but its behaviour tests
ride with the write side in test_install.py (DD-0009 §6 maps every collision
scenario to the install path).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

# Trace: DD-0009 §2.1
# Why literal, not imported: the manifest shape is the contract under test —
# importing the very constants being pinned would let a wrong constant pass
# silently. DD-0009 §1 names these verbatim (OWNERSHIP_PATH, POINTER_SUBSTRING).
OWNERSHIP_PATH = "dod/OWNERSHIP.json"
POINTER = "dod/MANIFESTO.md"

# Trace: DD-0009 §2.1
# Why this exact payload: DD-0009 §2.1 pins the OWNERSHIP.json shape (schema
# version, installed dod version, the sorted contract-file list — the manifest
# itself owned by existence, so excluded from `files`).
VALID_MANIFEST = {
    "schema_version": 1,
    "dod_version": "0.0.2",
    "files": ["dod/AGENTS.md", "dod/MANIFESTO.md", "dod/templates/BRIEF.md"],
}


# Trace: DD-0009 §1
def _write(root: Path, rel: str, text: str) -> Path:
    """Write *rel* under *root*, creating parent dirs, and return its path.

    Why: tests build real trees under tmp_path (no filesystem mocking,
    STD-0001), and contract fixtures need nested paths (dod/templates/) that
    do not exist yet, so the helper must create the whole chain. Same helper
    shape as test_cli.py's `_write`.
    """
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# Trace: DD-0009 §2.1
def _write_manifest(root: Path, payload: object) -> Path:
    """Write *payload* as `dod/OWNERSHIP.json` under *root* and return the path.

    Why a dedicated builder: the unparseable-manifest fixtures write payloads
    that are deliberately NOT the valid shape (raw strings, wrong types); a
    single builder keeps every fixture in this file going through the one
    pinned location.
    """
    return _write(root, OWNERSHIP_PATH, json.dumps(payload))


# Trace: DD-0009 §2.1, HLD-0004 D1 — FR-3/AC-4
def test_read_ownership_valid_manifest_claims_its_listed_paths(
    tmp_path: Path,
) -> None:
    """A valid OWNERSHIP.json parses into an Ownership claiming exactly its
    listed files (DD-0009 §2.1: `files` is the dod-owned set; the manifest is
    owned by existence and excluded from the list).

    Why assert the parsed tuple and not just "not None": the ownership claim
    drives `plan_install`'s refresh/collision split — a parser that dropped a
    path or invented one would silently re-classify dod's own files as foreign
    (or worse) on every reinstall.
    """
    from dod.contract import Ownership, read_ownership

    _write_manifest(tmp_path, VALID_MANIFEST)

    ownership = read_ownership(tmp_path)

    assert ownership is not None
    assert isinstance(ownership, Ownership)
    assert ownership.dod_version == "0.0.2"
    assert ownership.files == (
        "dod/AGENTS.md",
        "dod/MANIFESTO.md",
        "dod/templates/BRIEF.md",
    )
    # The manifest itself is owned by existence, never listed in `files`
    # (DD-0009 §2.1: "the manifest is owned by existence").
    assert OWNERSHIP_PATH not in ownership.files


# Trace: DD-0009 §2.1, HLD-0004 D1 — FR-4/AC-5
def test_read_ownership_missing_manifest_owns_nothing(tmp_path: Path) -> None:
    """No manifest ⇒ `read_ownership` returns None — nothing under `dod/` is
    dod-owned (HLD-0004 D1's safe default: "a target path is dod-owned iff
    `dod/OWNERSHIP.json` exists, parses, and lists the path"; missing manifest
    ⇒ every existing target is a refusal).

    Two shapes of "missing": no `dod/` at all, and a `dod/` full of contract
    files WITHOUT the marker — the second is the dangerous one (a user's own
    `dod/` directory must never be claimed, D1's explicit example).
    """
    from dod.contract import read_ownership

    # No dod/ anywhere: nothing owned.
    assert read_ownership(tmp_path) is None

    # A populated dod/ without the manifest: still nothing owned — the marker
    # is what distinguishes "our dod/" from "someone else's dod/" (D1).
    _write(tmp_path, "dod/MANIFESTO.md", "user's own manifesto\n")
    _write(tmp_path, "dod/AGENTS.md", "user's own agents\n")
    assert read_ownership(tmp_path) is None


# Trace: DD-0009 §2.1, HLD-0004 D1 — FR-4/AC-5
@pytest.mark.parametrize(
    "payload",
    [
        pytest.param("{not valid json", id="not-json"),
        pytest.param({"schema_version": 1, "dod_version": "0.0.2"}, id="files-key-absent"),
        pytest.param(
            {"schema_version": 1, "dod_version": "0.0.2", "files": "dod/AGENTS.md"},
            id="files-not-a-list",
        ),
    ],
)
def test_read_ownership_unparseable_manifest_owns_nothing(
    tmp_path: Path, payload: object
) -> None:
    """An unparseable manifest is treated EXACTLY as missing (DD-0009 §2.1:
    "Parse failure (bad JSON, wrong schema, non-list `files`): treated exactly
    as **missing** — nothing under `dod/` is dod-owned"). Safe default: never
    claim a directory we cannot verify.

    Why each parametrize row is a distinct parse failure: §2.1 names all three
    shapes explicitly; a parser that accepted any of them would claim ownership
    of a tree it cannot verify — the exact failure mode D1 refuses.
    """
    from dod.contract import read_ownership

    # Contract files present so the fixture is "a dod tree nobody vouches for".
    _write(tmp_path, "dod/MANIFESTO.md", "unverified\n")
    _write_manifest(tmp_path, payload)

    assert read_ownership(tmp_path) is None


# Trace: DD-0009 §2.3, HLD-0004 §2.4 — FR-3/AC-4
@pytest.mark.parametrize(
    ("agents_text", "pointer_present"),
    [
        pytest.param(
            "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md\n",
            True,
            id="canonical-line",
        ),
        pytest.param(
            "obey DOD/MANIFESTO.md by following the instructions\n",
            False,
            id="wrong-case-substring",
        ),
        pytest.param("# project agents\n\nno contract reference here\n", False, id="no-pointer"),
        pytest.param(None, False, id="no-agents-md"),
    ],
)
def test_wiring_state_pointer_detection_is_case_sensitive(
    tmp_path: Path, agents_text: str | None, pointer_present: bool
) -> None:
    """Pointer presence = some line of `<root>/AGENTS.md` contains the
    substring `dod/MANIFESTO.md`, CASE-SENSITIVE (DD-0009 §2.3, HLD-0004
    §2.4); no AGENTS.md ⇒ not present.

    Why the wrong-case row: the anchor is a literal substring test — a
    case-insensitive reader would wire a project whose pointer points at a
    differently-cased path that does not resolve, and `dod check` would report
    integration complete while the agents reach nothing (FR-3/AC-4's exact
    failure).
    """
    from dod.contract import wiring_state

    if agents_text is not None:
        _write(tmp_path, "AGENTS.md", agents_text)

    state = wiring_state(tmp_path)

    assert state.pointer_present is pointer_present


# Trace: DD-0009 §2.3, HLD-0004 §2.4 — UC-0016 S1, FR-3/AC-4
def test_wiring_state_installed_and_wired(tmp_path: Path) -> None:
    """The wired happy state (UC-0016 S1): the ownership manifest parses
    (installed), the canonical pointer line is present, and every `dod/*.md`
    path named on pointer lines exists on disk (no missing) — the project's
    agents reach the contract from within the project.

    Why all three files present: §2.3's broken-pointer rule checks EVERY match
    of `dod/[A-Za-z0-9_./-]+\\.md` on pointer lines, and the canonical line
    names both `dod/MANIFESTO.md` and `dod/AGENTS.md` — a partially-installed
    tree would surface as `missing`, so the wired fixture must carry all of it.
    """
    from dod.contract import wiring_state

    _write_manifest(tmp_path, VALID_MANIFEST)
    _write(tmp_path, "dod/AGENTS.md", "harness-facing instructions\n")
    _write(tmp_path, "dod/MANIFESTO.md", "the operating contract\n")
    _write(tmp_path, "dod/templates/BRIEF.md", "# brief template\n")
    _write(
        tmp_path,
        "AGENTS.md",
        "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md\n",
    )

    state = wiring_state(tmp_path)

    assert state.installed is True
    assert state.pointer_present is True
    assert state.missing == ()


# Trace: DD-0009 §2.3, HLD-0004 §2.4 — UC-0016 S2, FR-8/AC-9
def test_wiring_state_installed_but_unwired(tmp_path: Path) -> None:
    """The unwired state (UC-0016 S2's input): contract files installed
    (manifest parses) but no pointer line anywhere in AGENTS.md —
    `installed ∧ not pointer_present`, the state `dod check` warns on
    (FR-8/AC-9: honest report — files installed, wiring not done).

    Why no missing assertion: with no pointer line there are no named paths
    to check (§2.3 checks matches only ON lines containing the substring);
    the pin is the two booleans that drive the WARN-vs-silent decision.
    """
    from dod.contract import wiring_state

    _write_manifest(tmp_path, VALID_MANIFEST)
    _write(tmp_path, "dod/AGENTS.md", "harness-facing instructions\n")
    _write(tmp_path, "dod/MANIFESTO.md", "the operating contract\n")
    _write(tmp_path, "dod/templates/BRIEF.md", "# brief template\n")
    _write(tmp_path, "AGENTS.md", "# project agents\n\nnothing wired here\n")

    state = wiring_state(tmp_path)

    assert state.installed is True
    assert state.pointer_present is False


# Trace: DD-0009 §2.3, HLD-0004 §2.4 — UC-0016 S3, FR-3/AC-4
def test_wiring_state_broken_pointer_names_the_missing_file(tmp_path: Path) -> None:
    """The broken-pointer state (UC-0016 S3): a pointer line naming a dod file
    that is NOT on disk — the match `dod/templates/BRIEF.md` is absent while
    `dod/MANIFESTO.md` and `dod/AGENTS.md` exist — and `WiringState.missing`
    names exactly the absent path.

    Why a hand-edited line, not the canonical one: §2.3 checks every match of
    `dod/[A-Za-z0-9_./-]+\\.md` on every line containing the substring, and the
    canonical line names only MANIFESTO + AGENTS. UC-0016 S3's scenario is
    exactly this shape — "a renamed path, a hand-edited line" — so the fixture
    extends the canonical line with the missing template; keeping MANIFESTO/
    AGENTS present isolates the broken case to BRIEF.md, so `missing` is
    exactly one entry — the finding `dod check` renders per HLD-0004 §2.4.
    """
    from dod.contract import wiring_state

    _write_manifest(tmp_path, VALID_MANIFEST)
    _write(tmp_path, "dod/AGENTS.md", "harness-facing instructions\n")
    _write(tmp_path, "dod/MANIFESTO.md", "the operating contract\n")
    # deliberately absent: dod/templates/BRIEF.md — the incomplete install.
    _write(
        tmp_path,
        "AGENTS.md",
        "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md "
        "and the brief template at dod/templates/BRIEF.md\n",
    )

    state = wiring_state(tmp_path)

    assert state.installed is True
    assert state.pointer_present is True
    assert state.missing == ("dod/templates/BRIEF.md",)


# Trace: DD-0009 §2.1, HLD-0004 D1 — FR-4/AC-5
def test_wiring_state_without_manifest_is_not_installed(
    tmp_path: Path,
) -> None:
    """`installed` is strictly manifest-driven (HLD-0004 §2.4: "Installed:
    `dod/OWNERSHIP.json` exists and parses") — a project whose AGENTS.md
    happens to mention the pointer, with no marker, is NOT installed: no
    finding is ever raised against it (D1's safe default; §2.4: "not
    installed → no finding").

    Why this pin matters: conflating "pointer present" with "installed" would
    nag projects that never installed dod — the exact behaviour §2.4 forbids.
    """
    from dod.contract import wiring_state

    _write(
        tmp_path,
        "AGENTS.md",
        "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md\n",
    )

    state = wiring_state(tmp_path)

    assert state.installed is False
