# Trace: UC-0017
"""Failing tests for the write-side install path — DD-0009 §1/§2/§4 (install.py
+ contract.py's `plan_install`), HLD-0004 D1/D3/D9.

Why this file exists first: `dod install` is the only module that writes the
`dod/` tree (DD-0009 §1), and the whole safety story rides on two structural
guarantees — check-all-before-write with ZERO writes on refusal (D3, ruling
3's totality: a refusal never writes anything, not even a dod-owned refresh)
and the owned/foreign split that makes reinstall an upgrade instead of a
collision (D9/§2.6). These tests pin both before the implementation lands,
with byte-identity of the whole tree asserted by hashing (DD-0009 §6).

Red state (declared, tests-first): `dod.install` and `dod.contract` do not
exist yet, so every test below fails on its in-function import —
ModuleNotFoundError, the expected red. Imports are lazy (inside each test) on
purpose: collection must succeed and the failure must be per-test, never a
collection error (DD-0002b lesson, cited by test_init.py/test_cli.py). Green
arrives with the REQ-0004 synthesis slice (DD-0009 Stage 6).

Module note: `plan_install` is imported from `dod.contract` — DD-0009 §1's
normative signature block places it under the `# contract.py` heading (pure
classification, never writes; "the gates layer may import contract"), while
install.py "executes a plan". The dispatch reading is recorded in the slice
report for owner eyes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pytest

# Trace: DD-0009 §1
# Why literal target paths: the fixtures ARE the collision scenarios (a file
# placed at a manifest target before any install), so they must name the
# targets independently of the constants under test; assertions that compare
# content or completeness drive from the imported CONTRACT_MANIFEST instead.
MANIFESTO = "dod/MANIFESTO.md"
AGENTS = "dod/AGENTS.md"
BRIEF = "dod/templates/BRIEF.md"
OWNERSHIP = "dod/OWNERSHIP.json"

# Trace: HLD-0004 §2.4 (the owner's example, canonical verbatim)
CANONICAL_POINTER = (
    "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md"
)


# Trace: DD-0009 §1
def _args() -> argparse.Namespace:
    """An empty argument namespace for direct `cmd_install` calls.

    Why empty: no flags are pinned for `dod install` in the DD-0009 surface
    (cmd_install reads nothing off *args* — the DD-0004 §4/cmd_init precedent:
    the signature is pinned, the contents are not).
    """
    return argparse.Namespace()


# Trace: DD-0009 §1
def _write(root: Path, rel: str, text: str) -> Path:
    """Write *rel* under *root*, creating parent dirs, and return its path.

    Why: tests build real trees under tmp_path (no filesystem mocking,
    STD-0001); install fixtures need nested paths (dod/templates/) and
    pre-existing project files, so the helper must create the whole chain.
    """
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# Trace: DD-0009 §6 ("byte-identity asserted by hashing the whole tree
# before/after")
def _tree_digest(root: Path) -> dict[str, str]:
    """Map every file under *root* (relative posix path) to the sha256 of its
    bytes, and return the map.

    Why digests and not test_init.py's path-set: D3's refusal guarantee is
    stronger than "no new paths" — pre-existing bytes must be UNTOUCHED
    (AC-5/AC-10), which a set of names cannot see. One map comparison pins
    membership AND content for the whole tree at once.
    """
    digest: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            digest[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest


# Trace: DD-0009 §2.1
def _write_manifest(root: Path, version: str, files: list[str]) -> Path:
    """Write a valid `dod/OWNERSHIP.json` at *root* and return its path.

    Why a builder: every "this tree is a dod install" fixture needs the same
    pinned shape (§2.1: schema_version, dod_version, sorted files list — the
    manifest itself excluded); one builder keeps the fixtures honest.
    """
    payload = {"schema_version": 1, "dod_version": version, "files": sorted(files)}
    return _write(root, OWNERSHIP, json.dumps(payload))


# ---- plan_install classification (DD-0009 §2.2 table) ----


# Trace: DD-0009 §2.2, HLD-0004 D3 — FR-1/AC-1
def test_plan_install_fresh_tree_classifies_every_target_as_write(
    tmp_path: Path,
) -> None:
    """A project with no `dod/` at all: every CONTRACT_MANIFEST target is
    absent ⇒ action "write" for all of them, and `collisions` is empty —
    the only state in which cmd_install writes (DD-0009 §2.2: "Empty
    `collisions` is the only state in which `cmd_install` writes").

    Why drive from CONTRACT_MANIFEST: the plan must cover exactly the shipped
    targets — a manifest entry the planner skipped would install an
    incomplete contract (FR-3/AC-4's shipped set).
    """
    from dod.contract import CONTRACT_MANIFEST, plan_install

    plan = plan_install(tmp_path)

    assert plan.collisions == ()
    assert {t.path: t.action for t in plan.targets} == dict.fromkeys(CONTRACT_MANIFEST, "write")


# Trace: DD-0009 §2.2, HLD-0004 §2.6 — FR-9/AC-10, FR-4/AC-5
def test_plan_install_owned_refreshes_foreign_collides_new_writes(
    tmp_path: Path,
) -> None:
    """The §2.2 classification table in one fixture: an owned path that
    exists ⇒ "refresh"; an existing path the manifest does not list ⇒
    "collision"; an absent path ⇒ "write".

    Why one mixed fixture: the three rows only mean something against each
    other — a classifier that treated every existing path as a collision
    (the naive refusal) would still pass a pure-collision fixture, and one
    that refreshed everything would still pass a pure-refresh fixture. The
    mixed tree is the only one that pins the owned/foreign split D9 rests on.
    """
    from dod.contract import plan_install, read_ownership

    # Owned + present ⇒ refresh: MANIFESTO exists and the manifest lists it.
    _write_manifest(tmp_path, "0.0.2", [MANIFESTO, BRIEF])
    _write(tmp_path, MANIFESTO, "old contract content\n")
    _write(tmp_path, BRIEF, "old brief\n")
    # Foreign + present ⇒ collision: AGENTS.md exists but the manifest does
    # not list it (someone else's file at our target).
    _write(tmp_path, AGENTS, "the project's own agents file\n")

    plan = plan_install(tmp_path)

    assert {t.path: t.action for t in plan.targets} == {
        MANIFESTO: "refresh",
        AGENTS: "collision",
        BRIEF: "refresh",
    }
    assert plan.collisions == (AGENTS,)
    # Sanity: the fixture really is a parseable install (the refresh row
    # depends on read_ownership succeeding — a silently-unparseable manifest
    # would classify MANIFESTO as a collision and pass this test for the
    # wrong reason).
    assert read_ownership(tmp_path) is not None


# Trace: DD-0009 §2.2 (ruling 3: "never stop at the first") — FR-4/AC-5
def test_plan_install_collision_list_is_complete(
    tmp_path: Path,
) -> None:
    """All three targets pre-existing and foreign (no manifest at all):
    `plan_install.collisions` names EVERY one of them — the list is complete,
    the planner does not stop at the first collision (§2.2: "InstallPlan.
    collisions is the COMPLETE list (ruling 3: never stop at the first)").

    Why no manifest: "missing/unparseable ⇒ nothing owned ⇒ every existing
    target is a collision" (DD-0009 §2.2 row 3) — the user's own `dod/`
    directory without our marker refuses wholesale (HLD-0004 D1).
    """
    from dod.contract import CONTRACT_MANIFEST, plan_install

    for target in CONTRACT_MANIFEST:
        _write(tmp_path, target, f"the project's own {target}\n")

    plan = plan_install(tmp_path)

    assert plan.collisions == tuple(CONTRACT_MANIFEST)


# ---- refusal: check-all-before-write, zero writes (HLD-0004 D3) ----


# Trace: DD-0009 §4/§6, UC-0017 S2 — FR-4/AC-5, ruling 3
def test_install_refusal_lists_every_collision_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three foreign collisions (a manifest-less `dod/` full of the
    project's own files) + an unrelated AGENTS.md WITHOUT the pointer: exit
    2, the refusal names every colliding path, and the whole tree is
    byte-identical before/after — zero writes, including no pointer append
    (UC-0017 S2: "every collision is listed and NOTHING is written"; D3:
    refusal is structural, not best-effort).

    Why the unpointered AGENTS.md rides in the fixture: pointer-ensure runs
    only AFTER a clean plan's writes (§5's step order); a refusal that still
    appended the pointer would pass a targets-only check while mutating a
    pre-existing artifact — the tree digest is what catches it.
    """
    from dod.install import cmd_install

    for target in (MANIFESTO, AGENTS, BRIEF):
        _write(tmp_path, target, f"the project's own {target}\n")
    _write(tmp_path, "AGENTS.md", "# project agents\n\nno pointer here\n")
    _write(tmp_path, "docs/notes.md", "project notes\n")
    before = _tree_digest(tmp_path)

    code = cmd_install(_args(), tmp_path)
    captured = capsys.readouterr()
    output = captured.out + captured.err

    assert code == 2
    for target in (MANIFESTO, AGENTS, BRIEF):
        assert target in output, f"refusal must list every collision: {target}"
    assert _tree_digest(tmp_path) == before


# Trace: DD-0009 §4/§6, UC-0017 S3 — AC-5, ruling 3
def test_install_collision_mid_manifest_leaves_no_half_scaffold(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The mechanism test for check-all-before-write: the LAST manifest target
    (`dod/templates/BRIEF.md`) is a foreign collision while the first two
    targets are absent (would be plain writes). A naive write-as-you-go
    implementation would have materialized MANIFESTO.md and AGENTS.md before
    hitting the collision — the refusal must leave the tree EXACTLY as it
    was: zero writes anywhere (UC-0017 S3: "no half-scaffold"; D3: plan-first
    makes this structural).

    Why the last target specifically: DD-0009 §6 maps S3 to "collision
    discovered 'mid-manifest' (last target collides)" — the only fixture
    shape that distinguishes check-all-before-write from write-then-refuse.
    """
    from dod.install import cmd_install

    _write(tmp_path, BRIEF, "the project's own brief\n")
    _write(tmp_path, "docs/notes.md", "project notes\n")
    before = _tree_digest(tmp_path)

    code = cmd_install(_args(), tmp_path)
    captured = capsys.readouterr()

    assert code == 2
    assert BRIEF in captured.out + captured.err
    assert not (tmp_path / MANIFESTO).exists()
    assert not (tmp_path / AGENTS).exists()
    assert _tree_digest(tmp_path) == before


# Trace: DD-0009 §6, UC-0017 S4 — FR-9/AC-10, ruling 3 totality
def test_install_refresh_does_not_pass_a_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Owned files present + ONE foreign collision elsewhere: refusal wins —
    the owned files do NOT refresh, zero writes happen (HLD-0004 §2.6:
    "ruling 3's totality: owned paths do NOT refresh past a refusal";
    DD-0009 §6: "refusal wins — owned files NOT refreshed, zero writes").

    Why this is the complement of the reinstall test below: that test pins
    the carve-out (owned paths upgrade); this one pins its boundary (a
    collision anywhere vetoes the whole run, including the upgrades that
    would otherwise be safe). A per-target "refresh what you can, refuse the
    rest" implementation passes the carve-out test and fails here.
    """
    from dod.install import cmd_install

    # Valid manifest owning MANIFESTO + BRIEF; AGENTS.md exists WITHOUT being
    # listed ⇒ foreign ⇒ collision; MANIFESTO.md carries old content that a
    # refresh would overwrite.
    _write_manifest(tmp_path, "0.0.1", [MANIFESTO, BRIEF])
    _write(tmp_path, MANIFESTO, "old contract content\n")
    _write(tmp_path, AGENTS, "the project's own agents file\n")
    # BRIEF.md deliberately absent — a clean "write" that must also not land.
    before = _tree_digest(tmp_path)

    code = cmd_install(_args(), tmp_path)
    captured = capsys.readouterr()

    assert code == 2
    assert AGENTS in captured.out + captured.err
    # Owned files did NOT refresh; the clean write did NOT land; the tree is
    # byte-identical (the digest subsumes the content check on MANIFESTO.md).
    assert (tmp_path / MANIFESTO).read_text(encoding="utf-8") == (
        "old contract content\n"
    )
    assert not (tmp_path / BRIEF).exists()
    assert _tree_digest(tmp_path) == before


# ---- happy install + upgrade-on-reinstall ----


# Trace: DD-0009 §6, UC-0014 S1 + UC-0017 S1 — FR-1/AC-1, FR-4/AC-5
def test_install_materializes_contract_tree_and_leaves_project_untouched(
    tmp_path: Path,
) -> None:
    """An existing project (its own wired AGENTS.md, docs/, .dodignore) with
    no collisions: exit 0; the dod/ tree materializes from the package's
    contract templates; OWNERSHIP.json appears and claims exactly the
    contract files; every pre-existing file is byte-identical and no file
    outside dod/ is created (UC-0014 S1's "contract files land as new
    files"; UC-0017 S1: "the install completes using only new paths — every
    pre-existing file is untouched").

    Why the fixture's AGENTS.md already carries the pointer: §5's table makes
    a missing pointer an APPEND (UC-0016 S4's surface); a wired fixture keeps
    "untouched" a pure byte-identity claim on every pre-existing file — the
    append behavior is not this test's subject.
    """
    from importlib import resources

    from dod.contract import CONTRACT_MANIFEST, OWNERSHIP_PATH
    from dod.install import cmd_install

    _write(
        tmp_path, "AGENTS.md",
        f"# project agents\n\n{CANONICAL_POINTER}\n",
    )
    _write(tmp_path, "docs/notes.md", "project notes\n")
    _write(tmp_path, ".dodignore", "dist/\n")
    pre_existing = _tree_digest(tmp_path)

    code = cmd_install(_args(), tmp_path)

    assert code == 0
    # Every contract target lands with the shipped template's content —
    # compared against the same resources cmd_install resolves (test_init.py's
    # manifest-test precedent: never a copy of the text, which drifts).
    for target, template_name in CONTRACT_MANIFEST.items():
        template_text = resources.files("dod").joinpath(
            "templates", template_name
        ).read_text(encoding="utf-8")
        assert (tmp_path / target).read_text(encoding="utf-8") == template_text
    # The ownership marker exists and claims exactly the contract files.
    assert (tmp_path / OWNERSHIP_PATH).is_file()
    manifest = json.loads((tmp_path / OWNERSHIP_PATH).read_text(encoding="utf-8"))
    assert manifest["files"] == sorted(CONTRACT_MANIFEST)
    assert OWNERSHIP_PATH not in manifest["files"]
    # Pre-existing files: byte-identical, and nothing new outside dod/.
    after = _tree_digest(tmp_path)
    for rel, digest in pre_existing.items():
        assert after[rel] == digest, f"pre-existing file touched: {rel}"
    created = set(after) - set(pre_existing)
    assert created == set(CONTRACT_MANIFEST) | {OWNERSHIP_PATH}


# Trace: DD-0009 §6, UC-0014 S5 — FR-9/AC-10
def test_install_reinstall_refreshes_owned_and_leaves_the_rest_untouched(
    tmp_path: Path,
) -> None:
    """Reinstall over an existing dod install (UC-0014 S5 / FR-9, AC-10):
    owned files refresh to the INSTALLED version's contract content; every
    pre-existing artifact dod does not own stays byte-identical; the marker
    is rewritten valid (DD-0009 §2.1: manifest written LAST — after a crash-
    free refresh it must parse and list the contract files).

    Why "refresh" is asserted as template-content equality and not a version
    string: §2.6 pins the ACTION (overwrite with the installed version's
    content) but no doc pins which version value lands in the marker at
    Stage 6 (F2's distribution rename is still pending) — pinning the bytes
    that ship is the drift-free half; the version slot stays unpinned.
    """
    from importlib import resources

    from dod.contract import CONTRACT_MANIFEST, OWNERSHIP_PATH
    from dod.install import cmd_install

    # An existing install at an older version: valid marker + owned files
    # carrying stale content, plus the project's own artifacts.
    _write_manifest(tmp_path, "0.0.1", list(CONTRACT_MANIFEST))
    for target in CONTRACT_MANIFEST:
        _write(tmp_path, target, f"STALE CONTENT for {target}\n")
    _write(
        tmp_path, "AGENTS.md",
        f"# project agents\n\n{CANONICAL_POINTER}\n",
    )
    _write(tmp_path, "docs/notes.md", "project notes\n")
    _write(tmp_path, ".dodignore", "dist/\n")
    pre_existing = _tree_digest(tmp_path)

    code = cmd_install(_args(), tmp_path)

    assert code == 0
    # Owned paths upgraded to the shipped contract content — never refused.
    for target, template_name in CONTRACT_MANIFEST.items():
        template_text = resources.files("dod").joinpath(
            "templates", template_name
        ).read_text(encoding="utf-8")
        assert (tmp_path / target).read_text(encoding="utf-8") == template_text
    # The marker rewritten: valid JSON claiming exactly the contract files.
    manifest = json.loads((tmp_path / OWNERSHIP_PATH).read_text(encoding="utf-8"))
    assert manifest["files"] == sorted(CONTRACT_MANIFEST)
    # Every pre-existing artifact byte-identical (FR-9/AC-10's second
    # clause) — EXCEPT the two things the refresh rewrites by design: the
    # owned contract files (§2.6: refresh overwrites them with the shipped
    # content, already asserted above) and the marker (§2.6: manifest last).
    after = _tree_digest(tmp_path)
    for rel, digest in pre_existing.items():
        if rel == OWNERSHIP_PATH or rel in CONTRACT_MANIFEST:
            continue
        assert after[rel] == digest, f"pre-existing artifact touched: {rel}"
    # No new paths beyond the marker rewrite: the tree is the same set.
    assert set(after) == set(pre_existing)


# ---- pointer-ensure: DD-0009 §5's table, pinned directly (UC-0016 S4) ----


# Trace: DD-0009 §5/§6, UC-0016 S4 — FR-3/AC-4
def test_install_agents_md_absent_is_created_with_exactly_the_pointer(
    tmp_path: Path,
) -> None:
    """AGENTS.md ABSENT at the project root ⇒ cmd_install CREATES it
    containing exactly CANONICAL_POINTER_LINE + newline (DD-0009 §5 row 1).

    Why "exactly" and not "contains": §5 pins the created bytes — a new
    dod-created file carrying nothing else, so FR-4's no-pre-existing-
    artifact-touched claim holds trivially (there was no artifact). The
    fresh-tree fixture has no AGENTS.md at all: this is the row the happy-
    install test above deliberately routes AROUND (its fixture is already
    wired); this test pins the created row directly.
    """
    from dod.install import cmd_install

    code = cmd_install(_args(), tmp_path)

    assert code == 0
    agents_path = tmp_path / "AGENTS.md"
    assert agents_path.is_file()
    assert agents_path.read_text(encoding="utf-8") == CANONICAL_POINTER + "\n"


# Trace: DD-0009 §5/§6, UC-0016 S4 — FR-3/AC-4, FR-4/AC-5
def test_install_agents_md_present_without_pointer_is_appended_bytes_preserved(
    tmp_path: Path,
) -> None:
    """AGENTS.md PRESENT, pointer substring ABSENT ⇒ the pointer line is
    APPENDED: existing bytes are preserved exactly (here: a file with no
    trailing newline — the ensure-a-newline leg), and exactly ONE pointer
    line results (DD-0009 §5 row 2).

    Why the fixture deliberately lacks a trailing newline: §5 says "ensure a
    trailing newline, THEN append" — without this shape the newline leg is
    unexercised and a naive `existing + line` would glue the pointer onto
    the last prose line. The prefix assertion is the byte-identity pin:
    existing bytes never modified, only appended to (UC-0016 S4).
    """
    from dod.contract import POINTER_SUBSTRING
    from dod.install import cmd_install

    existing_text = "# project agents\n\nNo pointer line here yet."
    agents_path = _write(tmp_path, "AGENTS.md", existing_text)
    before_bytes = agents_path.read_bytes()

    code = cmd_install(_args(), tmp_path)

    assert code == 0
    after_bytes = agents_path.read_bytes()
    # Existing bytes untouched, at the byte level: the original file's bytes
    # are an exact prefix of the new file's bytes (the trailing newline was
    # appended BEFORE the pointer, never mixed in).
    assert after_bytes.startswith(before_bytes)
    after_text = after_bytes.decode("utf-8")
    # The pointer line landed on its own line, exactly once, and nothing
    # else was added.
    assert after_text == existing_text + "\n" + CANONICAL_POINTER + "\n"
    assert after_text.count(POINTER_SUBSTRING) == 1


# Trace: DD-0009 §5/§6, UC-0016 S4 — FR-3/AC-4, FR-9/AC-10
def test_install_agents_md_present_with_pointer_is_noop_and_idempotent(
    tmp_path: Path,
) -> None:
    """AGENTS.md PRESENT with the pointer ⇒ no-op, and a SECOND cmd_install
    run (re-install over the wired install) is still a no-op: the pointer
    line's digest is unchanged across both runs (DD-0009 §5 row 3 —
    "idempotent — the upgrade re-run path, HLD-0004 §2.6").

    Why two runs in one test: §5's no-op row covers BOTH the pre-wired
    project (the human hand-added the line, ruling 2's default) and the
    upgrade re-run over an already-wired install — the second run is the
    only one that exercises the refresh path landing on a wired tree, so
    the test pins both in sequence.
    """
    from dod.contract import POINTER_SUBSTRING
    from dod.install import cmd_install

    agents_path = _write(
        tmp_path, "AGENTS.md",
        f"# project agents\n\n{CANONICAL_POINTER}\n",
    )
    before = agents_path.read_bytes()

    assert cmd_install(_args(), tmp_path) == 0
    assert agents_path.read_bytes() == before  # wired ⇒ no-op

    # Re-install over the wired install: refreshes owned files, but the
    # pointer line stays byte-identical (no duplicate, no rewrite).
    assert cmd_install(_args(), tmp_path) == 0
    assert agents_path.read_bytes() == before
    assert agents_path.read_text(encoding="utf-8").count(POINTER_SUBSTRING) == 1
