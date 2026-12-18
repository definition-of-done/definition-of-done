# Trace: UC-0003
"""Definition of Done — document-driven SDLC toolchain.

Public API for the trace core (DD-0001). Library consumers import from
here; the CLI is an adapter over these functions (ARCH-0001 §4).
"""

from __future__ import annotations

from .artifact import Artifact, load_artifact
from .errors import (
    ArtifactNotFound,
    DodError,
    InvalidArtifact,
    InvalidId,
    WorkspaceNotFound,
)
from .front_matter import FrontMatterError, parse, parse_block, render
from .workspace import discover

__all__ = [
    "Artifact",
    "ArtifactNotFound",
    "DodError",
    "FrontMatterError",
    "InvalidArtifact",
    "InvalidId",
    "WorkspaceNotFound",
    "discover",
    "load_artifact",
    "parse",
    "parse_block",
    "render",
]
