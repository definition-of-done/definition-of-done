# Trace: UC-0004
"""Collateral entry parser and loader — DD-0005 §2, §5.

Why the skeleton split: the data shapes here are real — ``CollateralError``
carries ``loc``, ``Entry`` is the frozen value the tests pin as data (the
DD-0002 ``trace.py`` precedent: real declarations, stubbed behaviour) —
while behaviour is stubbed with ``NotImplementedError`` naming the slice
that implements it (DD-0005d: ``parse_entries``; DD-0005h:
``load_collateral``), so the test slices (DD-0005c, DD-0005g) fail
behaviourally, never as collection errors (DD-0002b lesson). ``Entry`` has
no ``type`` field: the value-signal fence is bare ``+++`` (HLD-0002 §2.1).

Stdlib only, zero runtime dependencies (DD-0005.plan hard constraints);
the ``front_matter.parse_block(fence="+++")`` reuse lands with the
implementation slice (DD-0005d), not with this skeleton.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

__all__ = ["CollateralError", "Entry", "load_collateral", "parse_entries"]


# Trace: DD-0005 §2, §6
class CollateralError(ValueError):
    """Malformed collateral entry (DD-0005 §2, §6).

    ``.loc`` is the ``'path:line'`` string of the entry's opening fence
    when known — every message carries it (HLD-0002 §8). ``str(err)`` is
    the message alone, the ``FrontMatterError`` precedent (DD-0001 §1).
    """

    def __init__(self, message: str, loc: str | None = None):
        self.message = message
        self.loc = loc
        super().__init__(message)


# Trace: DD-0005 §2
@dataclass(frozen=True)
class Entry:
    """One parsed collateral block (DD-0005 §2).

    ``fields`` holds the block's keys (``str`` scalars or flow lists),
    ``path`` the file the entry came from, and ``line`` the 1-based line
    of the opening fence, so every later message points at the opening
    fence (HLD-0002 §8). No ``type`` field: the value-signal fence is
    bare ``+++`` (HLD-0002 §2.1).
    """

    fields: dict[str, str | list[str]]
    path: str
    line: int

    # Trace: DD-0005 §2
    def loc(self) -> str:
        """``'path:line'`` — carried in every message (DD-0005 §6)."""
        return f"{self.path}:{self.line}"


# Trace: DD-0005 §2
def parse_entries(
    text: str, path: str = "<text>"
) -> tuple[list[Entry], list[CollateralError]]:
    """All ``+++`` blocks in document order; errors collected (DD-0005 §2).

    STUB: slice DD-0005d implements the per-block slicing and the
    ``front_matter.parse_block(fence="+++")`` reuse.
    """
    raise NotImplementedError("DD-0005d: parse_entries (DD-0005 §2)")


# Trace: DD-0005 §5
def load_collateral(collateral_dir: Path) -> tuple[list[Entry], list[CollateralError]]:
    """Entries from ``collateral_dir/*.md`` plus collected errors (DD-0005 §5).

    STUB: slice DD-0005h implements the sorted glob, the missing-directory
    rule (``([], [])``), and per-file parse + validate over the union.
    """
    raise NotImplementedError("DD-0005h: load_collateral (DD-0005 §5)")
