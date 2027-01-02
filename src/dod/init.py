# Trace: DD-0004 §4
"""The `dod init` scaffold — DD-0004 §4 (as amended by slice a).

Why: `dod init` is the only writing command (DD-0004.plan hard constraints):
it scaffolds the G3 layout — `.dod/docs/index.md` (the DD-0002 §2 sentinel
pair), `.dod/specs/.gitkeep`, `.dod/docs/collateral/.gitkeep` (the
collateral library's home, HLD-0002 §2 — OW-28), root `marketing/claims.md`
(schema-pointing placeholder), root `.dodignore` — and refuses (exit 2,
listing EVERY collision) if ANY target exists: it never overwrites, and it
never creates a git repo or touches git config (the harness's job, §4).

Why templates are package data: §4 pins the scaffold files as human-editable
files under `dod/templates/*` (shipped via `[tool.setuptools.package-data]`),
never generated strings — user-facing docs belong in files a human edits.
`TEMPLATE_MANIFEST` below enumerates every scaffold target and drives both
the scaffold and the §7 manifest test ("success tree matches template
manifest", DD-0004 §7).
"""

from __future__ import annotations

import argparse
import sys
from importlib import resources
from pathlib import Path

__all__ = ["TEMPLATE_MANIFEST", "cmd_init"]

# Trace: DD-0004 §4
# Why this mapping: §4 pins "the template manifest (the constant enumerating
# every scaffold target)" as the driver of both the scaffold and the §7
# manifest test. Keys are workspace-relative target paths in the G3 order
# (§4/§8): the complete `.dod/` artifact chain first, then the two root
# files. Values are the template resource names under `dod/templates`
# (DD-0004-internal names, not upstream API — dotless so the `templates/*`
# package-data glob matches every file); resolve them with
# `importlib.resources.files("dod") / "templates" / <value>`. Insertion
# order is preserved, so any walk of the manifest is deterministic
# (HLD-0001 §9.2).
TEMPLATE_MANIFEST: dict[str, str] = {
    ".dod/docs/index.md": "index.md",
    ".dod/specs/.gitkeep": "gitkeep",
    # Trace: DD-0004 §8
    # Why here (OW-28, owner dispatch 2027-01-02): the collateral library's
    # home — `docs/collateral/` relative to the artifact root (HLD-0002
    # §2) — must exist from the first scaffold, or the capture rule's
    # directory never does. Directory-only, via the same .gitkeep
    # placeholder specs/ uses: a starter entry would FAIL
    # dod.collateral.tag-resolve on arrival (every entry must tag ≥1 REQ-
    # member, DD-0005 §3, and a fresh tree has zero REQs to resolve it
    # against), and any .md here would enter the artifact walk, where
    # fm.load demands a front-matter id. Inserted inside the .dod/ chain:
    # G3 order is artifact chain first, root files last.
    ".dod/docs/collateral/.gitkeep": "gitkeep",
    "marketing/claims.md": "claims.md",
    ".dodignore": "dodignore",
}


# Trace: DD-0004 §4
def cmd_init(args: argparse.Namespace, ws_dir: Path) -> int:
    """Scaffold the G3 layout relative to *ws_dir* (DD-0004 §4).

    Refusal first, writes never (HLD-0001 §9.3 order): if ANY manifest target
    exists under *ws_dir*, list EVERY colliding path and return 2 without
    writing anything — `dod init` never overwrites (§4). On success,
    materialise every target from `dod/templates/*` via
    `importlib.resources` (package data, not generated strings) and return 0.
    No git init, no git config (§4 — the harness's job); no writes anywhere
    except the init target tree (DD-0004.plan hard constraints).

    Why *args* carries `argparse.Namespace` but reads nothing: HLD-0001 §4
    pins no flags for `dod init` (no --json, no --require — those belong to
    check/trace), and §1 pins the handler signature, not the contents; the
    annotation names the incoming value's type so mypy strict
    (disallow_incomplete_defs) passes. init.py keeps no argparse machinery of
    its own (§1: "no argparse types past this layer").
    """
    collisions = [target for target in TEMPLATE_MANIFEST if (ws_dir / target).exists()]
    if collisions:
        # §9.3 three parts, one block: what happened (refusal), where + why
        # (every colliding path, named), next step (remove or rename — init
        # never overwrites). Only EXISTING targets are listed: an absent
        # target is not a collision and naming it would misdescribe the tree.
        listed = "\n".join(f"  {target}" for target in collisions)
        print(
            "ERROR: dod init refused — the workspace already has files where "
            "the scaffold would write:\n"
            f"{listed}\n"
            "dod init never overwrites: remove or rename these files, then "
            "run 'dod init' again.",
            file=sys.stderr,
        )
        return 2

    for target, template_name in TEMPLATE_MANIFEST.items():
        dest = ws_dir / target
        # Parent dirs come into existence with the first file under them:
        # ".dod/" needs docs/ + specs/ created before either file lands, and
        # mkdir(parents=True) covers a not-yet-existing ws_dir too — the only
        # directories ever created are manifest targets' parents.
        dest.parent.mkdir(parents=True, exist_ok=True)
        template_text = resources.files("dod").joinpath(
            "templates", template_name
        ).read_text(encoding="utf-8")
        dest.write_text(template_text, encoding="utf-8")
    return 0
