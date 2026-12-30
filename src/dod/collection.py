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
    def __init__(self, root: Path, include_templates: bool = False) -> None:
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
        # Why the flag lives here (owner ruling 2026-12-30, issue #42): the
        # templates exclusion is a property of the walk (§2), so its opt-in
        # is a constructor knob — default False keeps every existing
        # Workspace(root) caller unchanged; only `dod check` passes True
        # (the ruling's named audit switch). See the skip's why-comment in
        # all_artifacts() for the decision chain.
        self._include_templates = include_templates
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
        recursive `*.md`, path-sorted, never fatal on one bad file. Three
        amendments shape it (§10): the 2026-12-29 entry (issue #39) — every
        `index.md` at any depth is a hub doc, never an artifact candidate,
        and each distinct defect message is recorded at most once per
        Workspace instance — and the 2026-12-30 entry (issue #42) — every
        `.md` under `docs/templates/` is a golden document, excluded by
        default. See the skips' and the dedupe's why-comments.
        """
        artifacts: list[Artifact] = []
        if not self._docs_dir.is_dir():
            # Why: a missing docs/ is an empty result, not an error (§2) —
            # discovery already validated the root, and this view never
            # creates directories.
            return artifacts
        # Why the index skip (decision → reason → rejected alternative):
        # DECISION — the skip keys on the `index.md` STEM: any index.md at
        # any depth under docs_dir is a hub doc, never an artifact candidate.
        # The hub-doc concept is the shared set DEFINED in DD-0003 §10
        # (issue #38): {docs-root `ARCHITECTURE.md` id `ARCH-0001`;
        # `index.md`} — cited here, never redefined. REASON — the index is
        # the generated traceability table (HLD-0001 §3, DD-0002 §2); it
        # carries no artifact id and will never have one (owner ruling
        # 2026-12-26), so collected it raised AR002 on every walk and the
        # fm.load channel reported a hub doc as a broken artifact. Ruling
        # chain: issue #39 comments 2026-12-26 09:28 (draft), 09:59 (owner:
        # "index.md is a stem"), 2026-12-29 re-confirmation (comment
        # 8168657339); contract home: DD-0002 §10's 2026-12-29 entry. The
        # nested blind spot is knowingly accepted (owner re-opened the
        # design 2026-12-29): a real artifact named index.md anywhere is
        # also skipped. REJECTED — the exact-path skip (571857a, the 09:28
        # draft's guardrail, reversed at 09:59: it left nested index.md
        # collectable and the AR002 noise alive at any depth); the
        # front-matter-presence candidate rule (a typo'd real artifact is
        # indistinguishable from a hub doc — it would silently drop
        # malformed-but-intended artifacts, weakening FM001+FM002). Every
        # other .md keeps the AR002 → problems channel (HLD-0001 §9.2
        # rule 2: nothing else is silently skipped).
        # Why rglob + sorted: §2 walks docs_dir/**/*.md — recursive, because
        # nested subdirectories carry artifacts too — and the path sort makes
        # the order deterministic (HLD-0001 §9.2: directory order never
        # leaks). Non-.md files are simply not matched.
        for path in sorted(self._docs_dir.rglob("*.md")):
            if path.name == "index.md":
                # A hub doc at any depth: not an artifact kind, never loaded
                # (why above). Skipped before the try so its id-less body
                # never reaches load_artifact's AR002 channel.
                continue
            # Why the templates skip (decision → reason → rejected alternative):
            # DECISION — any `.md` under `docs/templates/` (the first path
            # segment relative to docs_dir is `templates`, any depth below)
            # is a golden document: never an artifact candidate, skipped
            # before the loader unless the caller opted in — `include_templates`
            # (the `dod check --include-templates` audit switch, DD-0002 §2
            # amendment 2026-12-30). REASON — templates operate outside the
            # rules of other artifacts (owner ruling 2026-12-30, issue #42):
            # the PR-7 brief template `docs/templates/BRIEF.md` (landed
            # `11521c5`) is a human-facing writing template, not a governed
            # artifact; collected by the generic walk it raised a
            # `dod.fm.load` FAIL ("field 'id' is required") on every tree
            # containing it (measured 2026-12-30 at `3022aba`: 1 of 3 FAILs).
            # REJECTED — an fm.load-side filter (leaves `ws.problems`
            # recording defects and moves exclusion knowledge into DD-0003;
            # #39's 2026-12-29 entry rejected that placement); front-mattering
            # the template (forces a fake `id`/`status` onto a non-artifact).
            # First-segment rule ONLY: `docs/other/templates/` is an ordinary
            # directory — the ruling names the docs/templates directory, so
            # its files are collected like any other.
            if not self._include_templates and (
                path.relative_to(self._docs_dir).parts[0] == "templates"
            ):
                # A golden document at any depth under docs/templates/: not
                # an artifact candidate, never loaded (why above). Skipped
                # before the try, exactly like the hub-doc skip.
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
                # Why the dedupe (decision → reason → rejected alternative):
                # DECISION — each distinct defect message is appended at
                # most once per Workspace instance (DD-0002 §10, 2026-12-29
                # entry, clause 2; issue #39 comments 09:28/09:59/2026-12-29
                # re-confirmation). REASON — the channel was non-idempotent:
                # every walk re-appended the same AR002, so ONE defect
                # reported 5/3/14 fm.load FAILs across invocations (measured,
                # issue #39) — the finding count was invocation-dependent,
                # and DD-0003 §3's FM001 is "one FAIL per recorded defect".
                # Dedupe keys on the exact message string; messages embed
                # the path, so distinct files never collide. REJECTED —
                # reset-per-walk: a consumer's view would depend on which
                # checks ran last.
                message = str(exc)
                if message not in self._problems:
                    self._problems.append(message)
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
