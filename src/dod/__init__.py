"""Definition of Done — document-driven SDLC toolchain.

Public API for the trace core (DD-0001). Library consumers import from
here; the CLI is an adapter over these functions (ARCH-0001 §4).
"""

from __future__ import annotations

from .artifact import Artifact, load
from .errors import Diagnostic, ErrorCode, Severity, error_class
from .front_matter import ParseError, parse, parse_block, render
from .workspace import Workspace

__all__ = [
    "Artifact",
    "Diagnostic",
    "ErrorCode",
    "ParseError",
    "Severity",
    "Workspace",
    "error_class",
    "load",
    "parse",
    "parse_block",
    "render",
]
