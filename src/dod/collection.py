# Trace: UC-0002
"""Workspace collection — DD-0002 §2, implemented by slice DD-0002g.

Why: every M3 command (trace, index, check) begins from a Workspace that
collects the repository's artifacts and spec headers. This module is the
§2 collection contract as amended by §10 G4/G5/G7/G8: a thin frozen view
over an already-discovered root — no discovery logic inside; callers
compose it with DD-0001's `discover` — with `.dod/`-aware docs/specs
resolution, an artifact walk that records per-file defects in `problems`
instead of dying on them (HLD-0001 §9.2: never silently skip), and a
lightweight commented-header scanner for feature files that `load_artifact`
cannot read.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .artifact import Artifact, load_artifact
from .errors import InvalidArtifact

__all__ = ["SpecHeader", "Workspace"]

# In plain terms: the first three find one header line each in a feature
# file — a comment like "# id: SPEC-UC-0001", "# uc: UC-0001",
# "# req: REQ-0001" — and keep whatever follows the colon as the value;
# one pattern per key means a missing key simply yields nothing instead of
# breaking the scan. The fourth finds scenario tags like "@REQ-0001" and
# keeps the id without the "@".
# Why: feature-file headers are Gherkin comments (`# id: ...`), so
# load_artifact would raise AR002 on every spec (DD-0002 §2, gap G5); one
# pattern per key keeps the scan tolerant of missing keys, and the capture
# group yields the value directly. The tag pattern captures the id WITHOUT
# the '@' marker: the '@' says "this is a tag", the id is what keys the graph.
_ID_RE = re.compile(r"^#\s*id:(.*)$", re.MULTILINE)
_UC_RE = re.compile(r"^#\s*uc:(.*)$", re.MULTILINE)
_REQ_RE = re.compile(r"^#\s*req:(.*)$", re.MULTILINE)
_TAG_RE = re.compile(r"@(REQ-\d{4})")


# Trace: DD-0002 §2
@dataclass(frozen=True)
class SpecHeader:
    """One feature file's header: id, uc, reqs (DD-0002 §2, gap G5).

    Why a frozen dataclass: a header is pure collected data with no
    behaviour, and frozen keeps a collected header from being mutated after
    the fact. `id` falls back to the filename stem when `# id:` is absent;
    `uc` is empty when `# uc:` is absent; `reqs` merges the `# req:` value
    with every `@REQ-xxxx` tag, deduplicated and sorted.
    """

    id: str
    uc: str
    reqs: list[str]


def _scan_spec_header(path: Path) -> SpecHeader:
    """Read one feature file's commented header into a SpecHeader (§2, G5).

    Why a scanner instead of load_artifact: the header keys are Gherkin
    comments, which the loader's front-matter parser rejects (AR002) — so
    this is a regex pass, never a Gherkin parse (that is DD-0003's
    check_spec_coverage job). Missing keys are tolerated, never fatal: the
    id falls back to the filename stem, uc and reqs fall back to empty.
    """
    text = path.read_text(encoding="utf-8")
    id_match = _ID_RE.search(text)
    uc_match = _UC_RE.search(text)
    req_match = _REQ_RE.search(text)
    spec_id = id_match.group(1).strip() if id_match is not None else ""
    if not spec_id:
        # Why the fallback: an absent OR empty '# id:' key yields the
        # filename stem, never an empty id (§2: id from '# id:', fallback
        # stem) — an empty id would key the graph on nothing.
        spec_id = path.stem
    # Why a set merge: one REQ can appear both in the '# req:' header and
    # as an @REQ-xxxx tag; §2 pins one entry per REQ, deduplicated and
    # sorted, so the order never depends on where it was found.
    reqs = set(_TAG_RE.findall(text))
    if req_match is not None:
        reqs.update(req_match.group(1).split())
    return SpecHeader(
        id=spec_id,
        uc=uc_match.group(1).strip() if uc_match is not None else "",
        reqs=sorted(reqs),
    )


# Trace: DD-0002 §2
class Workspace:
    """Thin frozen view over an already-discovered root (DD-0002 §2, G4).

    Why here rather than in DD-0001's workspace.py: DD-0001 is under
    verification in a parallel session, and one-DD-one-module keeps the
    boundary clean (§10 G4). The constructor takes an already-discovered
    root — no discovery logic inside; callers compose it with DD-0001's
    `discover(start)`. Directory resolution (§2, G7): `.dod/docs` +
    `.dod/specs` when a complete `.dod/` exists, else the root `docs/` +
    `specs/`.
    """

    # Trace: DD-0002 §2
    def __init__(self, root: Path) -> None:
        # Why: resolve the layout once, at construction, so every accessor
        # sees the same directories for the life of the view. Completeness
        # means BOTH .dod/docs and .dod/specs exist — a half-created .dod/
        # is incomplete and falls back to the root dirs (§2, G7); the check
        # mirrors discover's own completeness rule without importing its
        # private helper (DD-0001 is read-only here).
        self._root = root
        dod = root / ".dod"
        if (dod / "docs").is_dir() and (dod / "specs").is_dir():
            self._docs_dir = dod / "docs"
            self._specs_dir = dod / "specs"
        else:
            self._docs_dir = root / "docs"
            self._specs_dir = root / "specs"
        self._problems: list[str] = []

    # Trace: DD-0002 §2
    @property
    def root(self) -> Path:
        """The workspace root this view was constructed over (§2)."""
        return self._root

    # Trace: DD-0002 §2
    @property
    def docs_dir(self) -> Path:
        """The directory all_artifacts() walks (§2): .dod/docs or root docs/."""
        return self._docs_dir

    # Trace: DD-0002 §2
    @property
    def specs_dir(self) -> Path:
        """The directory all_specs() reads (§2): .dod/specs or root specs/."""
        return self._specs_dir

    # Trace: DD-0002 §2
    @property
    def problems(self) -> list[str]:
        """Per-file defect messages the artifact walk recorded (§2, G8).

        Why a copy: the list is the view's internal record; handing out the
        live list would let a caller mutate it from outside the view.
        """
        return list(self._problems)

    # Trace: DD-0002 §2
    def all_artifacts(self) -> list[Artifact]:
        """Every markdown artifact under docs_dir, sorted by path (§2).

        Why: the walk is the single door through which M3 commands read
        artifacts, so its determinism and its defect handling are contract:
        recursive `*.md`, path-sorted, never fatal on one bad file. The one
        exclusion is the generated index (`docs_dir/index.md`): it is the
        traceability INDEX, never an artifact (owner ruling 2026-12-26,
        #39 flag 2a/2b — see the skip's why-comment below).
        """
        artifacts: list[Artifact] = []
        if not self._docs_dir.is_dir():
            # Why: a missing docs/ is an empty result, not an error (§2) —
            # discovery already validated the root, and this view never
            # creates directories.
            return artifacts
        # Why the index skip (owner ruling 2026-12-26, #39 flag 2a/2b):
        # docs_dir/index.md is the traceability INDEX — a generated,
        # sentinel-wrapped table (HLD-0001 §3, DD-0002 §2; `dod init`
        # scaffolds it) — and NOT an artifact kind: HLD-0001 §2.2's
        # required-fields table gives it no row, and the index will NEVER
        # carry an `id`. Collected by the generic walk below, it would raise
        # AR002 ("field 'id' is required") on every walk and the defect
        # channel (problems → dod.fm.load) would report the index as a
        # broken artifact. The skip is the EXACT path (#39 amendment:
        # "exact-path skip of docs_dir/index.md") — narrower and truer than
        # a stem/filename allowlist, which would silently swallow unexpected
        # .md files (the defect class #39 rejected for the
        # front-matter-presence rule): every other .md keeps the AR002 →
        # problems channel, so nothing is silently skipped (HLD-0001 §9.2
        # rule 2). A nested docs/sub/index.md is an ordinary file, not the
        # index, and stays collectable.
        index_path = self._docs_dir / "index.md"
        # Why rglob + sorted: §2 walks docs_dir/**/*.md — recursive, because
        # nested subdirectories carry artifacts too — and the path sort makes
        # the order deterministic (HLD-0001 §9.2: directory order never
        # leaks). Non-.md files are simply not matched.
        for path in sorted(self._docs_dir.rglob("*.md")):
            if path == index_path:
                # The generated index: not an artifact kind, never loaded
                # (why above). Skipped before the try so its id-less body
                # never reaches load_artifact's AR002 channel.
                continue
            try:
                artifacts.append(load_artifact(path))
            except InvalidArtifact as exc:
                # Why record and continue (G8, HLD-0001 §9.2 rule 2): one
                # id-less file must not make the whole collection
                # unbuildable, and a silent skip would hide the defect —
                # `problems` is the surfacing channel (DD-0003's checks
                # report them). Degraded (WA001) files never raise here:
                # load_artifact returns them with the warning attached, so
                # they are collected as-is.
                self._problems.append(str(exc))
        return artifacts

    # Trace: DD-0002 §2
    def all_specs(self) -> list[SpecHeader]:
        """Every feature file's header under specs_dir, sorted by id (§2).

        Why: the spec headers are the SPEC data M3 commands report on, and
        §2 pins id order — report order must never depend on directory or
        filename order (pinned by test_all_specs_sorted_by_id).
        """
        headers: list[SpecHeader] = []
        if not self._specs_dir.is_dir():
            # Why: a missing specs/ is an empty result, not an error (§2),
            # the same rule as the artifact walk.
            return headers
        # Why non-recursive glob: §2 reads specs_dir/*.feature — feature
        # files live at the top of specs_dir, unlike docs/ where nesting
        # carries artifacts too.
        for path in sorted(self._specs_dir.glob("*.feature")):
            headers.append(_scan_spec_header(path))
        headers.sort(key=lambda header: header.id)
        return headers
