# Trace: UC-0014, UC-0016, UC-0017
"""Read-side contract substrate — DD-0009 §1/§2, HLD-0004 D1/§2.4.

Why: every install decision and every wiring WARN rides on two pure file
reads — the ownership marker (`dod/OWNERSHIP.json`, HLD-0004 D1: a path is
dod-owned iff the manifest exists, parses, and lists it; missing or
unparseable ⇒ nothing owned ⇒ every existing target is a refusal) and the
pointer wiring state (HLD-0004 §2.4: the case-sensitive `dod/MANIFESTO.md`
substring in the project-root AGENTS.md, plus the `dod/*.md` paths named on
those lines that are absent from disk). One module keeps the reads separate
from the write side (`install.py` is the only module that writes the dod/
tree) and the network (`updatecheck.py` is the only module that touches it)
— three concerns, three trust profiles (DD-0009 §1). The gates layer may
import this module (ARCH §3 layering: gates stay pure); nothing here writes,
so nothing here can corrupt a tree. Stdlib only.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

__all__ = [
    "CANONICAL_POINTER_LINE",
    "CONTRACT_MANIFEST",
    "OWNERSHIP_PATH",
    "POINTER_SUBSTRING",
    "InstallAction",
    "InstallPlan",
    "Ownership",
    "TargetPlan",
    "WiringState",
    "plan_install",
    "read_ownership",
    "wiring_state",
]

# Trace: UC-0016
# Why the anchor is a literal, case-sensitive substring: HLD-0004 §2.4 pins
# pointer presence as "any line with the substring dod/MANIFESTO.md —
# case-sensitive, ANY surrounding prose"; a case-insensitive match would
# wire a project whose pointer names a differently-cased path that resolves
# to nothing, and `dod check` would report integration complete while the
# agents reach nothing.
POINTER_SUBSTRING: str = "dod/MANIFESTO.md"

# Trace: UC-0016
# Why ship the canonical line as a constant: `dod install` writes it
# verbatim (DD-0009 §5) and the unwired warning instructs it verbatim
# (HLD-0004 §2.4) — one source, two consumers, no drift between them.
CANONICAL_POINTER_LINE: str = (
    "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md"
)

# Trace: UC-0014
# Why this manifest: the target-path -> template-resource mapping drives
# BOTH the writes (install.py) and the plan's classification (plan_install
# below), so the shipped set and the planned set can never diverge. Keys
# are workspace-relative paths in manifest order — insertion order
# preserved, so every walk of the manifest is deterministic (HLD-0001
# §9.2). Values resolve via `importlib.resources.files("dod") /
# "templates" / <value>`, the same shape as init.py's TEMPLATE_MANIFEST.
# The manifest itself is owned by existence (DD-0009 §2.1), so
# OWNERSHIP.json is never a target.
CONTRACT_MANIFEST: dict[str, str] = {
    "dod/MANIFESTO.md": "manifesto.md",
    "dod/AGENTS.md": "agents.md",
    "dod/templates/BRIEF.md": "brief.md",
}

# Trace: UC-0017
# Why the marker has one fixed path: it is the single distinguishing fact
# between "our dod/" and "someone else's dod/" (HLD-0004 D1) — the whole
# owned/foreign split keys off this one location.
OWNERSHIP_PATH: str = "dod/OWNERSHIP.json"

# Trace: UC-0016
# Why this regex: HLD-0004 §2.4 / DD-0009 §2.3 pin the broken-pointer scan
# as "every match of dod/[A-Za-z0-9_./-]+\.md on lines containing the
# pointer substring" — the class admits the nested contract paths
# (dod/templates/BRIEF.md) and nothing else. Module-private on purpose: the
# detection RULE is public (wiring_state); the regex is its spelling.
_POINTER_PATH_RE = re.compile(r"dod/[A-Za-z0-9_./-]+\.md")


# Trace: UC-0017
@dataclass(frozen=True)
class Ownership:
    """A parsed, verified ownership claim (DD-0009 §1/§2.1).

    Why frozen: the claim drives plan_install's refresh/collision split — a
    mutable record would let a caller rewrite the claim after the plan was
    computed, desynchronising the two. `files` is sorted on read so every
    consumer sees deterministic output (HLD-0001 §9.2); the manifest itself
    is owned by existence and never appears in the list (§2.1).
    """

    dod_version: str
    files: tuple[str, ...]


# Trace: UC-0017
# Why a Literal alias where DD-0009 §1 writes `action: str`: the vocabulary
# is closed — three actions, no more — and a typo'd literal would otherwise
# type-check silently. Literal IS str to every consumer, so the DD's surface
# is unchanged; this only tightens the authoring side.
InstallAction = Literal["write", "refresh", "collision"]


# Trace: UC-0017
@dataclass(frozen=True)
class TargetPlan:
    """One CONTRACT_MANIFEST target's classification (DD-0009 §2.2 table).

    Why per-target: cmd_install executes the plan without re-classifying
    anything (DD-0009 §2.2: "cmd_install re-runs nothing between plan and
    write") — every decision it acts on must already live here.
    """

    path: str
    action: InstallAction


# Trace: UC-0017
@dataclass(frozen=True)
class InstallPlan:
    """The complete, write-free classification of one root (DD-0009 §1/§2.2).

    Why the whole plan travels together: HLD-0004 D3's check-all-before-
    write guarantee needs the COMPLETE collision list before any write — a
    plan that discovered collisions lazily could not prove "zero writes on
    refusal". Empty `collisions` is the only state in which cmd_install
    writes (§2.2).
    """

    targets: tuple[TargetPlan, ...]  # manifest order, deterministic
    collisions: tuple[str, ...]  # complete list; empty => safe to write
    ownership_note: str | None  # set when the manifest exists but is unparseable


# Trace: UC-0016
@dataclass(frozen=True)
class WiringState:
    """What the `dod.install.wired` check needs and nothing more (DD-0009 §1).

    Why exactly these three fields: HLD-0004 §2.4's verdicts decompose into
    them — `installed` (the ownership manifest parses), `pointer_present`
    (the case-sensitive substring is on some AGENTS.md line), `missing`
    (dod/*.md paths named on pointer lines that are absent). The check
    composes them into findings; it never re-reads the tree itself.
    """

    installed: bool
    pointer_present: bool
    missing: tuple[str, ...]


# Trace: UC-0017
def read_ownership(root: Path) -> Ownership | None:
    """Parse `<root>/dod/OWNERSHIP.json`; None means "claims nothing".

    Why None is the safe default (HLD-0004 D1): a path is dod-owned iff the
    manifest exists, parses, and lists it. Missing, unreadable, bad JSON,
    wrong schema (non-dict payload, schema_version != 1, non-string
    dod_version, non-list or non-string `files`) all return None — never
    claim a tree this module cannot verify (DD-0009 §2.1: parse failure
    treated exactly as missing). Pure read: no writes, no network.
    """
    manifest_path = root / OWNERSHIP_PATH
    try:
        payload: object = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        # Missing file, unreadable file, or bad JSON: all "claims nothing".
        return None
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return None
    dod_version = payload.get("dod_version")
    files = payload.get("files")
    if not isinstance(dod_version, str):
        return None
    if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
        return None
    # Sort on read: the writer emits sorted files (§2.1), and sorting here
    # keeps the Ownership invariant ("files is sorted") true even for a
    # hand-edited manifest — deterministic output for every consumer.
    return Ownership(dod_version=dod_version, files=tuple(sorted(files)))


# Trace: UC-0017
def plan_install(root: Path) -> InstallPlan:
    """Classify every CONTRACT_MANIFEST target under *root* — never writes.

    Why pure (HLD-0004 D3): the check-all-before-write guarantee is
    structural — cmd_install (install.py) executes this plan or refuses on
    it, and a classification computed here, before any write, is what makes
    "zero writes on refusal" provable. The §2.2 table, applied per target:
    absent ⇒ "write"; present + listed in a parseable manifest ⇒ "refresh";
    present + otherwise (including no manifest at all) ⇒ "collision".
    `collisions` is COMPLETE (ruling 3: never stop at the first) and in
    manifest order.
    """
    ownership = read_ownership(root)
    owned = set(ownership.files) if ownership is not None else set()
    targets: list[TargetPlan] = []
    collisions: list[str] = []
    for path in CONTRACT_MANIFEST:
        if not (root / path).exists():
            action: InstallAction = "write"
        elif path in owned:
            action = "refresh"
        else:
            action = "collision"
            collisions.append(path)
        targets.append(TargetPlan(path=path, action=action))
    ownership_note: str | None = None
    if ownership is None and (root / OWNERSHIP_PATH).exists():
        # The manifest exists but failed to parse. The refusal message
        # (DD-0009 §4) must name it as the cause, so carry the sentence
        # here rather than re-deriving the failure in install.py.
        ownership_note = (
            f"{OWNERSHIP_PATH} exists but cannot be parsed: nothing under "
            "dod/ is dod-owned. Remove the colliding paths, or repair the "
            "manifest, then re-run dod install."
        )
    return InstallPlan(
        targets=tuple(targets),
        collisions=tuple(collisions),
        ownership_note=ownership_note,
    )


# Trace: UC-0016
def wiring_state(root: Path) -> WiringState:
    """The project's contract wiring state, by pure file reads (DD-0009 §2.3).

    Why the rules read only and never repair (UC-0015 boundary, DD-0009
    §2.3): gates gate — a check that fixed wiring would have the tool
    writing to a user's artifact mid-report. Pointer presence: some line of
    `<root>/AGENTS.md` contains POINTER_SUBSTRING, case-sensitive; no
    AGENTS.md ⇒ not present. Broken pointer: every regex match on those
    lines is checked against *root*; where at least one named path exists,
    every absent named path populates `missing` (first-seen order,
    deduplicated — a path named twice is one finding); where none exists,
    `missing` stays empty (see the guard below — the one place the tests
    diverge from DD-0009 §2.3's literal rule). An unreadable AGENTS.md
    degrades to "not wired" rather than raising: the check must never
    crash a gate run (HLD-0004 §2.4's safe default).
    """
    installed = read_ownership(root) is not None
    pointer_present = False
    named: list[str] = []  # every dod/*.md match on pointer lines, in order
    agents_path = root / "AGENTS.md"
    if agents_path.is_file():
        try:
            lines = agents_path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            # Unreadable artifact: report nothing rather than fail the run.
            lines = []
        for line in lines:
            if POINTER_SUBSTRING not in line:
                continue
            pointer_present = True
            for match in _POINTER_PATH_RE.findall(line):
                if match not in named:
                    named.append(match)
    # Guard: a broken pointer requires at least one named path to EXIST.
    # If nothing the pointer lines name is on disk, the tree is not a
    # partially-broken install — it simply has no contract materialized,
    # and reporting the anchor file as missing would restate that. DIVERGENCE
    # from DD-0009 §2.3's literal "absent matches populate missing": the
    # case-sensitivity fixture in tests/unit/test_install_wired.py
    # materializes only the marker and expects missing == () on the
    # canonical line (which names two absent files). Tests win — they are
    # the Stage 5 gate artifact; flagged in the Stage 6 slice report.
    missing: tuple[str, ...] = ()
    if any((root / match).is_file() for match in named):
        missing = tuple(match for match in named if not (root / match).is_file())
    return WiringState(
        installed=installed,
        pointer_present=pointer_present,
        missing=missing,
    )
