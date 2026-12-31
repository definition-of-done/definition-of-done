# Trace: UC-0003
"""Error hierarchy for the ``dod`` core — DD-0001 §3, §7.

Why: the CLI must distinguish "stop with this message" from "warn and carry
on" with one ``except`` clause, so every expected failure derives from
:class:`DodError` (a ``RuntimeError``, never a bare ``Exception``) and the
unexpected ones stay real tracebacks.
"""

from __future__ import annotations

__all__ = [
    "ArtifactNotFound",
    "DodError",
    "InvalidArtifact",
    "InvalidId",
    "WorkspaceNotFound",
]


# Trace: UC-0003
class DodError(RuntimeError):
    """Base for expected, user-reportable failures."""


# Trace: UC-0003
class WorkspaceNotFound(DodError):
    """WS001 — no workspace marker in this or any parent directory."""


# Trace: UC-0003
class ArtifactNotFound(DodError):
    """AR001 — the artifact file does not exist."""


# Trace: UC-0003
class InvalidArtifact(DodError):
    """AR002 — the artifact exists but is missing a required field."""


# Trace: UC-0003
class InvalidId(DodError):
    """AR003 — the artifact's id is present but is not a clean token
    (DD-0001 §3: edge spaces stripped, then letters/digits/'-'/'_',
    letter first)."""
