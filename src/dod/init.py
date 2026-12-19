# Trace: DD-0004 §4
"""The `dod init` scaffold — DD-0004 §4 (as amended by slice a).

Why: `dod init` is the only writing command (DD-0004.plan hard constraints):
it scaffolds the G3 layout — `.dod/docs/index.md` (the DD-0002 §2 sentinel
pair), `.dod/specs/.gitkeep`, root `marketing/claims.md` (schema-pointing
placeholder), root `.dodignore` — and refuses (exit 2, listing EVERY
collision) if ANY target exists: it never overwrites, and it never creates a
git repo or touches git config (the harness's job, §4).

Why templates are package data: §4 pins the scaffold files as human-editable
files under `dod/templates/*` (shipped via `[tool.setuptools.package-data]`),
never generated strings — user-facing docs belong in files a human edits.
`TEMPLATE_MANIFEST` below enumerates every scaffold target and drives both
the future scaffold (slice DD-0004d) and the §7 manifest test ("success tree
matches template manifest", DD-0004 §7).

STUB: slice DD-0004d implements `cmd_init` (refusal lists every collision;
success materialises the manifest via `importlib.resources`); the signature
is already pinned in DD-0004 §1/§4, so slice DD-0004c's tests fail
behaviourally, never at import (DD-0002b lesson).
"""

from __future__ import annotations

import argparse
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
    "marketing/claims.md": "claims.md",
    ".dodignore": "dodignore",
}


# Trace: DD-0004 §4
def cmd_init(args: argparse.Namespace, ws_dir: Path) -> int:
    """Scaffold the G3 layout relative to *ws_dir* (DD-0004 §4).

    STUB: slice DD-0004d implements the contract — refuse (exit 2, listing
    EVERY collision) if ANY manifest target exists, never overwrite; on
    success materialise every target from `dod/templates/*` via
    `importlib.resources` and return 0. No git init, no git config (§4 —
    the harness's job).

    Why *args* carries `argparse.Namespace`: §1 pins the handler signature
    without annotating *args*, but mypy strict (disallow_incomplete_defs)
    requires a complete signature, and the value crossing §1's dispatch
    layer IS an argparse.Namespace — §2's handlers read attributes off it
    (`args.stage`, `args.fix`, `args.json`). The annotation names the
    incoming value's type; init.py keeps no argparse machinery of its own
    (§1: "no argparse types past this layer").
    """
    raise NotImplementedError("DD-0004d: cmd_init (DD-0004 §4)")
