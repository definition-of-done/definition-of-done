# Trace: UC-0002
"""Workspace collection — DD-0002 §2.

Why: every M3 command (trace, index, check) begins from a Workspace that
collects the repository's artifacts and spec headers. This module is the
STUB that lets the DD-0002b red tests fail for behaviour reasons
(NotImplementedError) instead of at import — DD-0001e's precedent: "never at
import/collection". Slice DD-0002g replaces every stub body with the §2
contract; the signatures are already pinned there.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from dod.artifact import Artifact

__all__ = ["SpecHeader", "Workspace"]


@dataclass(frozen=True)
class SpecHeader:
    """One feature file's header: id, uc, reqs (DD-0002 §2, gap G5).

    Why a real dataclass in the stub: it is a pure data shape with zero
    logic, and mypy needs the concrete fields for the test assertions to
    typecheck against; only behaviour is stubbed.
    """

    id: str
    uc: str
    reqs: list[str]


class Workspace:
    """Thin frozen view over an already-discovered root (DD-0002 §2).

    Stub: the constructor and every accessor raise NotImplementedError until
    slice DD-0002g lands the §2 contract. Why stubbed rather than absent: an
    import error would interrupt pytest for the whole suite, hiding the 64
    green DD-0001 tests behind a collection error.
    """

    def __init__(self, root: Path) -> None:
        raise NotImplementedError("DD-0002g: Workspace collection (DD-0002 §2)")

    @property
    def docs_dir(self) -> Path:
        raise NotImplementedError("DD-0002g: Workspace.docs_dir (DD-0002 §2)")

    @property
    def specs_dir(self) -> Path:
        raise NotImplementedError("DD-0002g: Workspace.specs_dir (DD-0002 §2)")

    @property
    def problems(self) -> list[str]:
        raise NotImplementedError("DD-0002g: Workspace.problems (DD-0002 §2)")

    def all_artifacts(self) -> list[Artifact]:
        raise NotImplementedError("DD-0002g: Workspace.all_artifacts (DD-0002 §2)")

    def all_specs(self) -> list[SpecHeader]:
        raise NotImplementedError("DD-0002g: Workspace.all_specs (DD-0002 §2)")
