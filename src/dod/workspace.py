# Trace: UC-0003
"""Workspace discovery — DD-0001 §2.

Why: commands run from anywhere inside a checkout, so discovery walks up
from the start directory and stops at the first ancestor that holds a
marker. ``.dod/`` is authoritative but must be a *complete* layout; a
half-created ``.dod/`` is skipped, not fatal, so discovery keeps going up
and a plain ``.git/`` ancestor still works (DD-0001 §2).
"""

from __future__ import annotations

from pathlib import Path

from .errors import WorkspaceNotFound

__all__ = ["discover"]

# Exact WS001 text — DD-0001 §2 (pinned by tests/unit/test_workspace.py).
_WS001 = "No workspace found: no .dod/ or .git/ in this or any parent directory."


def _is_dod_workspace(path: Path) -> bool:
    """True when *path*/.dod contains both required subdirectories.

    Why: a stray ``.dod/`` without ``docs/`` and ``specs/`` cannot serve any
    command, and pretending it is a workspace would trade one clear error
    (WS001) for a confusing missing-file error later.
    """
    dod = path / ".dod"
    return dod.is_dir() and (dod / "docs").is_dir() and (dod / "specs").is_dir()


# Trace: UC-0003
def discover(start: Path) -> Path:
    """Return the workspace root at or above *start*.

    Raise :class:`WorkspaceNotFound` (WS001) when no ancestor holds a valid
    ``.dod/`` layout or a ``.git/`` directory.
    """
    for candidate in (start, *start.parents):
        if _is_dod_workspace(candidate) or (candidate / ".git").exists():
            return candidate
    raise WorkspaceNotFound(_WS001)
