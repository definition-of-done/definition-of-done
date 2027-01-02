# Trace: UC-0006
"""Failing tests for `dod init` — DD-0004 §4 (as amended by slice a), §7.

Why: `dod init` is the only writing command (DD-0004.plan hard constraints):
it scaffolds the G3 layout — `.dod/docs/index.md` (the DD-0002 §2 sentinel
pair), `.dod/specs/.gitkeep`, root `marketing/claims.md` (the schema-pointing
placeholder), root `.dodignore` — and refuses (exit 2, listing EVERY
collision) if ANY target exists: it never overwrites, and it never creates a
git repo or touches git config (the harness's job, §4). These tests pin that
contract before the implementation slice (DD-0004d) lands: `cmd_init` is
still the slice-b stub whose body raises `NotImplementedError("DD-0004d:
...")`, so every test here is red behaviourally — the module and its names
import cleanly (DD-0002b lesson: red is behavioural, never a collection
error). Green arrives with slice DD-0004d.

Spec anchor: UC-0006 — DD-0004 §7's "init on retrofit" hook: the scaffold
must leave an existing project discoverable (DD-0001 §2's complete `.dod/`
marker) without rewriting what the project already has (§4: never
overwrites). Out of scope (declared, DD-0004c.plan): the `main(["init"])`
dispatch path — it lives in test_cli.py section 1; the workspace-not-found
rendering (G6) belongs to slice g.

OW-28 (owner dispatch 2027-01-02) extends the manifest with one more
target — the collateral library's home, `.dod/docs/collateral/`
(HLD-0002 §2) — pinned by `test_init_scaffolds_collateral_directory`.
"""

from __future__ import annotations

import argparse
import re
from importlib import resources
from pathlib import Path

import pytest

from dod.init import TEMPLATE_MANIFEST, cmd_init
from dod.workspace import discover

# Trace: DD-0002 §2 — the sentinel pair the scaffolded index must carry
# byte-exact (DD-0004 §4: ".dod/docs/index.md (sentinel pair per DD-0002
# §2)"). DD-0002's sync_index replaces the text BETWEEN the sentinels and
# never touches text outside them, so the scaffold must plant the pair
# exactly as pinned.
INDEX_BEGIN = "<!-- dod:index:begin -->"
INDEX_END = "<!-- dod:index:end -->"

# Trace: DD-0005 §2.2 — the collateral entry schema's allowed key set
# (read-only upstream), used here as the universe of fields the claims.md
# placeholder must NOT restate ("no invented fields", DD-0004 §4;
# AGENTS §8.8).
CLAIMS_SCHEMA_KEYS = (
    "id",
    "kind",
    "claim",
    "tags",
    "evidence",
    "verified",
    "date",
    "supersedes",
)


def _args() -> argparse.Namespace:
    """An empty argument namespace for direct `cmd_init` calls.

    Why empty: HLD-0001 §4 pins no flags for `dod init` (no --json, no
    --require — those belong to check/trace), so there is nothing for the
    handler to read off *args*; §1 pins the signature, not the contents.
    """
    return argparse.Namespace()


def _relative_tree(root: Path) -> set[str]:
    """Return the workspace-relative paths of every file under *root*.

    Why a set of relative paths: "nothing written or overwritten" and "the
    created tree matches the template manifest exactly" (DD-0004 §4/§7) are
    tree-level claims, and this is the mechanism-free way to compare them.
    rglob sees dotfiles (.dod/, .gitkeep, .dodignore) — where the whole
    scaffold lives.
    """
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


# Trace: DD-0004 §4, §7
def test_init_refusal_lists_every_collision(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """ALL four targets pre-existing: exit 2, every collision listed, and
    nothing written or overwritten (§4: "Refuses (exit 2, listing every
    collision) if ANY target exists — never overwrites").

    Why all four at once: §7's hook is "init refusal lists all collisions" —
    a refusal naming only the first would hide the rest of the user's tree
    from them (HLD-0001 §9.3 part 2: the precise location of every problem).
    """
    originals: dict[str, str] = {}
    for target in TEMPLATE_MANIFEST:
        path = tmp_path / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"PRE-EXISTING {target}\n", encoding="utf-8")
        originals[target] = f"PRE-EXISTING {target}\n"
    before = _relative_tree(tmp_path)

    code = cmd_init(_args(), tmp_path)
    captured = capsys.readouterr()

    assert code == 2
    output = captured.out + captured.err
    for target in TEMPLATE_MANIFEST:
        assert target in output, f"refusal must list every collision: {target}"
    for target, original in originals.items():
        assert (tmp_path / target).read_text(encoding="utf-8") == original
    assert _relative_tree(tmp_path) == before


# Trace: DD-0004 §4
def test_init_refusal_partial_collision_lists_exactly_existing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A partial collision (only `.dodignore` pre-existing): exit 2, and the
    refusal lists exactly the existing target — absent targets are not
    collisions and must not appear (DD-0004c.plan's inventory: "lists
    exactly the existing targets"). Nothing is created or overwritten.
    """
    ignore = tmp_path / ".dodignore"
    ignore.write_text("PRE-EXISTING\n", encoding="utf-8")
    before = _relative_tree(tmp_path)

    code = cmd_init(_args(), tmp_path)
    captured = capsys.readouterr()

    assert code == 2
    output = captured.out + captured.err
    assert ".dodignore" in output
    for target in (
        ".dod/docs/index.md",
        ".dod/specs/.gitkeep",
        ".dod/docs/collateral/.gitkeep",
        "marketing/claims.md",
    ):
        assert target not in output, f"absent target must not be listed: {target}"
    assert ignore.read_text(encoding="utf-8") == "PRE-EXISTING\n"
    assert _relative_tree(tmp_path) == before


# Trace: DD-0004 §4, §7
def test_init_success_tree_matches_template_manifest(tmp_path: Path) -> None:
    """Clean directory: exit 0; the created files are exactly the manifest
    targets, each carrying its template's content (§7: "success tree matches
    template manifest" — paths AND contents).

    Why read the templates through importlib.resources: §4 pins templates as
    package data and TEMPLATE_MANIFEST as the driver of the §7 manifest test,
    so the test compares against the same shipped resources the scaffold
    resolves — never a copy of their text, which would drift silently.
    """
    code = cmd_init(_args(), tmp_path)

    assert code == 0
    for target, template_name in TEMPLATE_MANIFEST.items():
        template_text = resources.files("dod").joinpath(
            "templates", template_name
        ).read_text(encoding="utf-8")
        assert (tmp_path / target).read_text(encoding="utf-8") == template_text
    assert _relative_tree(tmp_path) == set(TEMPLATE_MANIFEST)


# Trace: DD-0004 §4
def test_init_scaffolds_relative_to_ws_dir(tmp_path: Path) -> None:
    """The tree lands under *ws_dir*, never under the caller's cwd (§4:
    "Scaffold relative to ws_dir (the --cwd-overridden start directory)").

    Why a nested ws_dir: a scaffold that ignored *ws_dir* would write into
    whatever directory the command ran from — the one place §4 forbids
    writing. Everything under tmp_path must be exactly the ws_dir tree.
    """
    ws_dir = tmp_path / "project"
    ws_dir.mkdir()

    code = cmd_init(_args(), ws_dir)

    assert code == 0
    assert _relative_tree(ws_dir) == set(TEMPLATE_MANIFEST)
    assert _relative_tree(tmp_path) == {f"project/{t}" for t in TEMPLATE_MANIFEST}


# Trace: DD-0002 §2, DD-0004 §4
def test_init_scaffolded_index_carries_sentinels(tmp_path: Path) -> None:
    """The scaffolded `.dod/docs/index.md` carries the DD-0002 §2 sentinel
    pair byte-exact — begin before end.

    Why byte-exact: DD-0002 §2's sync_index replaces the text BETWEEN the
    sentinels and never touches text outside them; a scaffolded pair that
    differs by one byte makes the index unwritable later — the sentinels are
    the seam every later index sync cuts along.
    """
    assert cmd_init(_args(), tmp_path) == 0

    index = (tmp_path / ".dod" / "docs" / "index.md").read_text(encoding="utf-8")
    assert INDEX_BEGIN in index
    assert INDEX_END in index
    assert index.index(INDEX_BEGIN) < index.index(INDEX_END)


# Trace: DD-0004 §4, DD-0005 §2.2
def test_init_claims_placeholder_points_at_schema(tmp_path: Path) -> None:
    """`marketing/claims.md` is a comment-header placeholder pointing at
    HLD-0002 §5 / DD-0005 for the schema, restating no fields of its own
    (§4; AGENTS §8.8 — no invented fields).

    Why the field check: DD-0005 §2.2 pins the allowed key set (read-only
    upstream); a placeholder inventing fields would carry one of these as a
    line-leading `key:` definition. The manifest test pins content equality
    with the template; this test pins WHY the content matters.
    """
    assert cmd_init(_args(), tmp_path) == 0

    claims = (tmp_path / "marketing" / "claims.md").read_text(encoding="utf-8")
    assert claims.startswith("<!--")
    assert "HLD-0002" in claims
    assert "DD-0005" in claims
    for key in CLAIMS_SCHEMA_KEYS:
        assert not re.search(rf"^{key}:", claims, re.MULTILINE), (
            f"claims.md placeholder must restate no schema fields, found {key}:"
        )


# Trace: DD-0004 §4 (G3), DD-0001 §2
def test_init_creates_g3_layout(tmp_path: Path) -> None:
    """The G3 layout pins: `.dod/specs/.gitkeep` (the specs half of the
    complete `.dod/` marker — DD-0001 §2 accepts only a complete `.dod/`)
    and the root `.dodignore` (the code scanner's ignore list, DD-0003 §2;
    it stays at root: `.dod/` holds the artifact chain only, G3 part 2).
    """
    assert cmd_init(_args(), tmp_path) == 0

    assert (tmp_path / ".dod" / "specs" / ".gitkeep").is_file()
    assert (tmp_path / ".dodignore").is_file()


# Trace: DD-0004 §8
def test_init_scaffolds_collateral_directory(tmp_path: Path) -> None:
    """`dod init` creates the collateral library's home —
    `.dod/docs/collateral/` — with no starter `.md` file inside it.

    Why the directory and not a sample entry (OW-28's rejected option):
    every collateral entry must tag ≥1 `REQ-` member (DD-0005 §3), and
    `dod.collateral.tag-resolve` FAILs any REQ tag that does not resolve
    against an existing REQ artifact — a freshly scaffolded tree has zero
    REQs, so any sample entry would be red on arrival. Any `.md` file
    here would also enter the artifact walk, where `dod.fm.load` demands
    a front-matter `id`. The directory-only scaffold trips nothing:
    HLD-0002 §8.3 pins a missing or empty collateral directory as never
    an error, so the capture home exists from the first scaffold,
    gate-clean.
    """
    assert cmd_init(_args(), tmp_path) == 0

    collateral = tmp_path / ".dod" / "docs" / "collateral"
    assert collateral.is_dir()
    assert not list(collateral.glob("*.md"))


# Trace: DD-0004 §4
def test_init_creates_no_git_repo(tmp_path: Path) -> None:
    """§4: "dod init does not create a git repo or touch git config (the
    harness's job)" — the mechanism-free observable half: no `.git` anywhere
    in the tree, at the root or nested, after a successful init. (The git-
    config half leaves no observable under tmp_path without inventing a
    mechanism; no-git is what the contract forbids and what a test can pin.)
    """
    assert cmd_init(_args(), tmp_path) == 0

    assert not (tmp_path / ".git").exists()
    assert not [p for p in tmp_path.rglob("*") if p.name == ".git"]


# Trace: DD-0001 §2, DD-0004 §4 (G3)
def test_scaffolded_tree_is_discoverable(tmp_path: Path) -> None:
    """After a clean init the tree is discoverable via DD-0001 `discover()`:
    the complete `.dod/` (docs/ + specs/) is the marker, so init's output is
    a workspace with `.git` never required (G3 part 1, option B).

    Why call the frozen module directly: the integration is the point — init
    is the only writer of the marker (DD-0001 §2), and its output must
    satisfy the reader as-is. discover() is read-only (DD-0001 §2).
    """
    assert cmd_init(_args(), tmp_path) == 0

    assert discover(tmp_path) == tmp_path
