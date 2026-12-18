# Trace: UC-0003
"""Artifact loader — DD-0001 §3 (AR001, AR002, WA001 recovery).

Why: the loader is the single door through which every downstream consumer
reads an artifact, so the degradation rule lives here and nowhere else:
a malformed front-matter block never makes a file unreadable (HLD-0001
§2.1). The file is returned with empty metadata, the whole text as body,
and one WA001 warning for the CLI to surface.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ArtifactNotFound, InvalidArtifact
from .front_matter import FrontMatterError, parse_block

__all__ = ["Artifact", "load_artifact"]

# Why: exact texts are contract (DD-0001 §3, pinned by tests) — tests and
# users match on them, so they are constants here, never inline format
# strings. Private per STD-0001 §2: the raise sites below are the only
# consumers; they are not part of the declared public interface.
_AR001 = "Artifact not found: {path}. Run 'dod init' to create a workspace."
_AR002 = "Invalid artifact {path}: field 'id' is required (line 1)."
_WA001 = (
    "Warning [WA001] {path}:1: malformed front matter; treating file as "
    "having no metadata. Fix the '---' block."
)

# Why: ARCH-0001 §3 derives the type by stripping the trailing serial
# number ("REQ-0001" -> "REQ"); an id without a serial keeps its whole
# name ("ARCH" -> "ARCH"). The "-" in "-?\d+$" is there so the joiner is
# stripped with the serial — bare "\d+$" would leave "REQ-" — and optional
# so a joiner-less serial ("REQ0001") reduces cleanly too.
_SERIAL_RE = re.compile(r"-?\d+$")


@dataclass(frozen=True)
class Artifact:
    """One artifact file: its front-matter fields, body, and warnings.

    ``degraded`` is True only when a front-matter block was present but
    malformed (WA001); a plain document without any block is legal and
    not degraded.
    """

    id: str
    type: str
    path: Path
    data: dict[str, Any]
    body: str
    warnings: list[str] = field(default_factory=list)
    degraded: bool = False


def load_artifact(path: Path) -> Artifact:
    """Read one artifact file (DD-0001 §3).

    Why: raises ArtifactNotFound (AR001) for a missing file and
    InvalidArtifact (AR002) when the required ``id`` is absent, empty, or
    not a scalar; malformed blocks degrade instead of raising (WA001).
    """
    if not path.is_file():
        raise ArtifactNotFound(_AR001.format(path=path))

    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)

    if lines and lines[0].strip() == "---":
        try:
            data, consumed = parse_block(text)
        except FrontMatterError:
            # WA001 recovery: keep the file readable with no metadata.
            return Artifact(
                id="",
                type="",
                path=path,
                data={},
                body=text,
                warnings=[_WA001.format(path=path)],
                degraded=True,
            )
        # Why: splitlines(keepends=True) keeps the body byte-identical;
        # the loader must never reformat prose (DD-0001 §3, §6).
        body = "".join(lines[consumed:])
    else:
        data, body = {}, text

    raw_id = data.get("id")
    if not isinstance(raw_id, str) or not raw_id.strip():
        raise InvalidArtifact(_AR002.format(path=path))

    return Artifact(
        id=raw_id,
        type=_SERIAL_RE.sub("", raw_id),
        path=path,
        data=data,
        body=body,
        warnings=[],
        degraded=False,
    )
