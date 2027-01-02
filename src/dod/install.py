# Trace: UC-0014, UC-0016, UC-0017
"""The `dod install` write side — DD-0009 §1/§2/§4/§5, HLD-0004 D1/D3/D9.

Why this module exists: it is the ONLY module that writes the `dod/` tree
(DD-0009 §1), the `init.py` parallel at the L4 surface. Every write decision
is already made upstream by `contract.plan_install` — a pure, write-free
classification (HLD-0004 D3: check-all-before-write; refusal is structural,
not best-effort). This module executes that plan or refuses on it; it never
re-classifies anything between plan and write (§2.2: "cmd_install re-runs
nothing between plan and write").

Why zero writes on refusal (D3, ruling 3's totality): the `dod init`
precedent — a collision ANYWHERE refuses the WHOLE run, including dod-owned
refreshes that would otherwise be safe (HLD-0004 §2.6). The plan is computed
from the tree BEFORE any write, so "no half-scaffold" needs no rollback
machinery: nothing was written.

Why the ownership manifest is written LAST (DD-0009 §2.1): a crash mid-write
cannot then leave a manifest claiming files that are not on disk.

Why pointer-ensure runs AFTER the manifest writes (DD-0009 §5, HLD-0004
§2.6): `dod install` IS the explicit invocation that may touch the
project-root AGENTS.md (ruling 2's refinement) — but only once a clean
plan's contract writes have succeeded; a refusal writes nothing at all,
including no pointer append. Stdlib only.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import sys
from importlib import resources
from pathlib import Path

from dod.contract import (
    CANONICAL_POINTER_LINE,
    CONTRACT_MANIFEST,
    OWNERSHIP_PATH,
    POINTER_SUBSTRING,
    InstallPlan,
    plan_install,
)

__all__ = ["cmd_install"]


# Trace: UC-0017
def _refuse(plan: InstallPlan) -> int:
    """Render the DD-0009 §4 refusal block on stderr and return exit code 2.

    Why ONE block with every colliding path (ruling 3: "never stop at the
    first"): the user must see the COMPLETE list in one read, mirroring
    cmd_init's pinned rendering style (init.py: indented path lines) so both
    refusals read alike (DD-0009 §4). The ownership note — set by plan_install
    iff OWNERSHIP.json exists but is unparseable — names the manifest as the
    cause (§4 row 2); §4's row is unconditional, so an unparseable manifest
    refuses even with zero collisions: never claim a tree this tool cannot
    verify (DD-0009 §2.1's safe default).
    """
    message = "ERROR: dod install refused"
    if plan.collisions:
        listed = "\n".join(f"  {path}" for path in plan.collisions)
        message += (
            " — the workspace already has files where the contract would "
            f"write:\n{listed}\n"
            "dod install never overwrites anything it does not own."
        )
    if plan.ownership_note is not None:
        message += f"\n{plan.ownership_note}"
    message += (
        "\nNext: remove or rename the files listed above, repair "
        f"{OWNERSHIP_PATH} if named, then re-run 'dod install'."
    )
    print(message, file=sys.stderr)
    return 2


# Trace: UC-0014
def _write_ownership(ws_dir: Path) -> None:
    """Write `dod/OWNERSHIP.json` claiming exactly the CONTRACT_MANIFEST files.

    Why last and why sorted `files`: §2.1/§2.6 — the marker must never claim
    files that are not on disk, so it lands after every contract file;
    `files` is sorted for deterministic output (HLD-0001 §9.2) and lists the
    contract files only (the manifest itself is owned by existence).
    `dod_version` comes from the installed distribution metadata — the same
    single source `dod version` reads (G8); the tests deliberately leave the
    version slot unpinned, so the bytes that ship are what matter.
    """
    payload = {
        "schema_version": 1,
        "dod_version": importlib.metadata.version("definition-of-done"),
        "files": sorted(CONTRACT_MANIFEST),
    }
    dest = ws_dir / OWNERSHIP_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


# Trace: UC-0016
def _ensure_pointer(ws_dir: Path) -> None:
    """Apply DD-0009 §5's pointer-ensure table to the project-root AGENTS.md.

    Why this runs after a clean plan's writes (and never on refusal): `dod
    install` IS ruling 2's explicitly-invoked command that may update
    AGENTS.md — nothing else ever writes to it (HLD-0004 §4: the default
    remains the human's hand). The three rows, exactly:
    absent ⇒ create containing exactly CANONICAL_POINTER_LINE + newline (a
    NEW dod-created file — no pre-existing artifact touched, FR-4 holds);
    present, POINTER_SUBSTRING absent ⇒ ensure a trailing newline, then
    append the pointer line — existing bytes are NEVER modified, only
    appended to (test-pinned, UC-0016 S4); present with the pointer ⇒
    no-op (idempotent — the upgrade re-run path, HLD-0004 §2.6). The
    canonical line and the detection anchor come from contract.py — one
    source shared with the `dod.install.wired` check's verdict.
    """
    agents_path = ws_dir / "AGENTS.md"
    if not agents_path.is_file():
        agents_path.write_text(CANONICAL_POINTER_LINE + "\n", encoding="utf-8")
        return
    existing = agents_path.read_text(encoding="utf-8")
    if POINTER_SUBSTRING in existing:
        # Already wired: no-op, whatever the surrounding prose is.
        return
    # Append-only: existing bytes are preserved exactly; a missing trailing
    # newline gets one first so the pointer lands on its own line. An empty
    # file has no bytes to separate, so the newline step is a no-op there.
    prefix = existing
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    agents_path.write_text(prefix + CANONICAL_POINTER_LINE + "\n", encoding="utf-8")


# Trace: UC-0014, UC-0016, UC-0017
def cmd_install(args: argparse.Namespace, ws_dir: Path) -> int:
    """Execute the install plan for *ws_dir*: write, or refuse with zero writes.

    Why this shape (DD-0009 §1/§4, HLD-0004 D3/D9): the plan is computed
    first and in full (contract.plan_install — pure, never writes); ANY
    collision OR an unparseable ownership manifest refuses the whole run
    (exit 2, every colliding path listed, ZERO writes — including no refresh
    of dod-owned paths: ruling 3's totality). Only an empty `collisions` AND
    no ownership note reach the write leg: every new/refresh target is
    materialized from its package-data template (the init.py precedent —
    human-editable files under dod/templates/, never generated strings),
    then OWNERSHIP.json is rewritten LAST (§2.1), then pointer-ensure runs
    (DD-0009 §5: create/append/no-op the project-root AGENTS.md pointer —
    never on refusal). I/O failure mid-write is
    the §4 crash path: what/where/next on stderr, exit 2 (partial writes
    possible ONLY after a clean plan — the accepted residual; the
    pre-existing tree is untouched because only dod-owned/new paths are
    written).

    Why *args* carries `argparse.Namespace` but reads nothing: DD-0009 §1
    pins the signature, not the contents (the cmd_init precedent — HLD-0001
    §4 pins no flags for the command beyond --cwd, which main() resolves);
    the annotation names the incoming value's type so mypy strict passes.
    """
    plan = plan_install(ws_dir)
    if plan.collisions or plan.ownership_note is not None:
        return _refuse(plan)

    try:
        for target in plan.targets:
            # Parents come into existence with the first file under them
            # (init.py's precedent): "dod/" and "dod/templates/" need no
            # separate mkdir pass — mkdir(parents=True) covers both the
            # not-yet-existing tree and a partially-materialized one.
            dest = ws_dir / target.path
            dest.parent.mkdir(parents=True, exist_ok=True)
            template_text = (
                resources.files("dod")
                .joinpath("templates", CONTRACT_MANIFEST[target.path])
                .read_text(encoding="utf-8")
            )
            dest.write_text(template_text, encoding="utf-8")
        # Trace: UC-0014 — the marker rides last so a crash mid-write can
        # never leave it claiming files that are not on disk (DD-0009 §2.1).
        _write_ownership(ws_dir)
    except OSError as exc:
        # HLD-0001 §9.3 crash path: what (write failed), where (the target),
        # next (the re-run repairs — the operation is idempotent).
        print(
            "ERROR: dod install could not finish writing the contract "
            f"files — {exc}. The tree may be partially written; fix the "
            "permissions or disk condition, then re-run 'dod install' "
            "(a re-run refreshes every target and is safe).",
            file=sys.stderr,
        )
        return 2
    # Trace: UC-0016 — pointer-ensure runs AFTER the contract writes and the
    # marker (DD-0009 §5, HLD-0004 §2.6's order): only a clean plan's
    # successful writes unlock the one file install may touch outside dod/ —
    # a refusal above has already returned with zero writes. Its own §4 row
    # ("AGENTS.md append failure"): the contract-file writes that already
    # succeeded are reported as done; a re-run repairs (idempotent).
    try:
        _ensure_pointer(ws_dir)
    except OSError as exc:
        print(
            "ERROR: dod install could not update AGENTS.md — "
            f"{exc}. The contract files are installed; fix the permissions "
            "or disk condition, then re-run 'dod install' (a re-run is safe "
            "and idempotent).",
            file=sys.stderr,
        )
        return 2
    return 0
