# Trace: UC-0003
"""Artifact loader — DD-0001 §3 (AR001, AR002, AR003, WA001 recovery).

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

from .errors import ArtifactNotFound, InvalidArtifact, InvalidId
from .front_matter import FrontMatterError, parse_block

__all__ = ["Artifact", "load_artifact"]

# Why: exact texts are contract (DD-0001 §3, pinned by tests) — tests and
# users match on them, so they are constants here, never inline format
# strings. Private per STD-0001 §2: the raise sites below are the only
# consumers; they are not part of the declared public interface.
_AR001 = "Artifact not found: {path}. Run 'dod init' to create a workspace."
_AR002 = "Invalid artifact {path}: field 'id' is required (line 1)."
_AR003 = (
    "Invalid artifact {path}: field 'id' is not a clean token ({id!r}); "
    "ids start with a letter and use only letters, digits, '-' or '_'."
)
_WA001 = (
    "Warning [WA001] {path}:1: malformed front matter; treating file as "
    "having no metadata. Fix the '---' block."
)

# In plain terms: an id is only accepted when it is spelled like
# "REQ-0001" or "ARCH" — it must begin with a letter and may continue
# with letters, numbers, hyphens, or underscores. "0001" (a digit first),
# "REQ 0001" (a space inside), and "REQ-0001" with a stray newline at the
# end all fail this check and are refused as AR003.
# Why: DD-0001 §3 (human ruling 2026-12-18) — an id is a clean token: a
# letter first, then letters/digits/'-'/'_', the same alphabet as the §1
# front-matter key grammar. Anything else (leading digit, interior
# whitespace, escape-smuggled '\n' or '\t') is refused as AR003, never
# normalized away: the door reports defects instead of guessing at them,
# so `type` derived below is always a clean word.
_ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")

# In plain terms: find the number at the very end of an id — together
# with the hyphen in front of it — and delete it, leaving the type word:
# "REQ-0001" becomes "REQ", and an id with no number ("ARCH") is left
# whole. A number glued on without a hyphen ("REQ0001") is stripped too.
# Why: ARCH-0001 §3 derives the type by stripping the trailing serial
# number ("REQ-0001" -> "REQ"); an id without a serial keeps its whole
# name ("ARCH" -> "ARCH"). The "-" in "-?\d+$" is there so the joiner is
# stripped with the serial — bare "\d+$" would leave "REQ-" — and optional
# so a joiner-less serial ("REQ0001") reduces cleanly too.
# The "$" anchor is safe because the AR003 gate above admits only clean
# tokens: no accepted id can contain a newline, so "$" and "\Z" agree on
# every input that reaches this line (audit finding #4, ruled 2026-12-18).
_SERIAL_RE = re.compile(r"-?\d+$")


# Trace: UC-0003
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


# Trace: UC-0003
def load_artifact(path: Path) -> Artifact:
    """Read one artifact file (DD-0001 §3).

    Why: raises ArtifactNotFound (AR001) for a missing file,
    InvalidArtifact (AR002) when the required ``id`` is absent, empty, or
    not a scalar, and InvalidId (AR003) when ``id`` is not a clean token
    (edge spaces stripped, then ``[A-Za-z][A-Za-z0-9_-]*``); malformed
    blocks degrade instead of raising (WA001).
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

    # Why: space padding is ignored at the door (human ruling 2026-12-18);
    # anything that is not a clean token after stripping spaces is a defect
    # to report, never to normalize — so escape-smuggled whitespace and
    # interior whitespace raise AR003 instead of poisoning `type`. The
    # normalized value goes in `id`/`type`; `data` keeps the parsed form.
    clean_id = raw_id.strip(" ")
    if not _ID_RE.fullmatch(clean_id):
        raise InvalidId(_AR003.format(path=path, id=raw_id))

    return Artifact(
        id=clean_id,
        type=_SERIAL_RE.sub("", clean_id),
        path=path,
        data=data,
        body=body,
        warnings=[],
        degraded=False,
    )
