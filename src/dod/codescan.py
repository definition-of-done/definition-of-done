# Trace: DD-0003 §2
"""The `// Trace:` code scanner and code index (DD-0003 §2).

Why: M3/M4 need to know which artifact ids code files cite, so every check
reads Trace citations from one place instead of re-scanning. `TRACE_RE` is
REAL because the §2 prose is the contract and the regex is its encoding;
slice DD-0003f landed `CodeIndex.scan`/`files` (the slice-b stubs once raised
NotImplementedError — red tests failed behaviourally, never at import).

Why regex and not AST (DD-0003 §2): Trace comments must work in any language
(REQ-0001 §2.3 harness-agnosticism), and the comment form is identical in the
languages the repo ships examples for. Each line is scanned independently —
no multi-line block-comment parsing exists — which is exactly why the `*`
continuation style is a valid marker on its own.

The scanner stays pure — it collects Trace comments only (gap G11); TC001's
# Trace: DD-0003 §2
def detection is check-local over `files()`. And it is the single reader of
`.dodignore` (gap G12): `ignore`/`warnings` carry the patterns and WARNs, so
no check ever re-reads the file (no double reads, no duplicate WARNs).
"""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Iterable
from pathlib import Path

__all__ = ["TRACE_RE", "CodeIndex"]

# In plain terms: finds a "Trace:" citation written in any of the five
# comment styles (//, #, <!--, /*, *) and reads the list of artifact ids
# that follows it — e.g. "// Trace: UC-0001, DD-0002". The inline comments
# inside the pattern below walk through each piece.
# Why verbatim: the §2 prose is the contract and this regex is its encoding —
# the five comment styles, optional whitespace around the keyword, and the
# comma-separated id list are all pinned in docs/DD-0003.md §2; copy it
# exactly, never "simplify" it.
# Trace: DD-0003 §2
TRACE_RE = re.compile(r"""
    (?P<marker>                   # one of the supported comment styles…
        //                        #   C-like line comment:    // Trace: UC-0001
      | \#                        #   scripting line comment: # Trace: UC-0001
      | <!--                      #   markup comment:         <!-- Trace: UC-0001 -->
      | /\*                       #   block comment opener:   /* Trace: UC-0001 */
      | \*                        #   block continuation:      * Trace: UC-0001
    )
    \s* Trace:\s*                 # the keyword, whitespace around it optional
    (?P<ids>                      # one or more artifact ids, comma-separated
        [A-Z]+-\d{4}              #   e.g. UC-0001
        (?: ,\s* [A-Z]+-\d{4} )*  #   more ids: comma, optional space
    )
""", re.VERBOSE)

# Why a constant: §2 skips files strictly OVER the 1 MiB scan limit — a file
# at exactly 1 MiB is scanned silently — and the WARN text must name the
# limit verbatim; pinning the byte count here keeps check and message from
# drifting apart.
_MAX_SCAN_BYTES = 1024 * 1024


def _read_dodignore(root: Path) -> tuple[tuple[str, ...], str | None]:
    """The single reader of <root>/.dodignore (G7/G12): one read per scan.

    Returns the glob patterns plus, when the file exists but cannot be read,
    the WARN naming path and cause (§5): an unreadable file is treated as
    empty and the scan proceeds; a missing file is legal (docs-only repos,
    §5) and stays silent.
    """
    path = root / ".dodignore"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return (), None
    except OSError as exc:
        # Why OSError and not one narrower class: any read failure (a
        # directory placed in its place, a closed permission bit) must WARN
        # and proceed — the single reader never crashes the run (§5), and
        # {exc!r} carries the cause the WARN names.
        warning = (
            f"could not read {path}: {exc!r} — treating it as empty; "
            f"the scan proceeds without ignore patterns"
        )
        return (), warning
    patterns: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            patterns.append(stripped)
    return tuple(patterns), None


def _candidate_files(
    root: Path,
    include: tuple[str, ...],
    ignore: tuple[str, ...],
) -> list[Path]:
    """Sorted include-glob matches under *root*, minus ignored paths.

    Why a missing root yields nothing silently (§5): a docs-only repo is
    legal, and the "no code files" WARN is report-side — the scanner never
    invents one. Sorted here so no consumer ever sees walk order.
    """
    if not root.is_dir():
        return []
    kept: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if not any(fnmatch.fnmatch(path.name, glob) for glob in include):
            continue
        relative = path.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(relative, pattern) for pattern in ignore):
            continue
        kept.append(path)
    return kept


def _scan_file(path: Path) -> list[tuple[str, int]]:
    """(cited id, line number) for every Trace comment line in *path*.

    Why per line: §2 parses no multi-line blocks — each line is scanned
    independently, which is exactly why the `*` continuation style exists.
    """
    citations: list[tuple[str, int]] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, start=1):
        match = TRACE_RE.search(line)
        if match is None:
            continue
        # Why split here: the ids group is §2's comma list ("UC-0001,
        # UC-0002"); every id in it cites this same (file, line).
        for cited in match.group("ids").split(","):
            citations.append((cited.strip(), number))
    return citations


def _oversize_warning(path: Path, size: int) -> str:
    """The §2 WARN for an over-limit file: name, size, limit, and silencer."""
    return (
        f"skipping {path} — {size / _MAX_SCAN_BYTES:.1f} MiB, over the "
        f"1 MiB scan limit; files this large are not scanned for Trace "
        f"comments — exclude it in .dodignore to silence"
    )


# Trace: DD-0003 §2
class CodeIndex:
    """Scanned code files and their Trace citations (DD-0003 §2).

    Why this shape: `traces` has exactly DD-0002's TraceSource shape
    (`dict[str, list[tuple[Path, int]]]`), so a CodeIndex satisfies that
    Protocol structurally — `dod trace` consumes it without importing this
    module. `ignore`/`warnings` are the single `.dodignore` reader's output
    (gap G12; the >1 MiB skip and unreadable WARNs land in `warnings`, the
    Artifact.warnings/WA001 precedent). Slice DD-0003f landed the bodies:
    every field is sorted at scan time, so no walk order, dict order, or
    clock ever reaches a consumer (HLD-0001 §9.2).
    """

    traces: dict[str, list[tuple[Path, int]]]
    ignore: tuple[str, ...]
    warnings: tuple[str, ...]

    def __init__(
        self,
        traces: dict[str, list[tuple[Path, int]]] | None = None,
        ignore: tuple[str, ...] = (),
        warnings: tuple[str, ...] = (),
        files: Iterable[Path] = (),
    ) -> None:
        """Taken as scanned; a zero-argument call yields the empty index (§5).

        Why the None sentinel: a mutable default would be shared across
        instances (ruff B006); `scan` always passes all four explicitly.
        """
        self.traces = {} if traces is None else traces
        self.ignore = ignore
        self.warnings = warnings
        self._files = list(files)

    # Trace: DD-0003 §2
    @classmethod
    def scan(
        cls,
        root: Path,
        include: tuple[str, ...] = ("*.py", "*.ts", "*.js"),
    ) -> CodeIndex:
        """Scan `root` for Trace comments; read `.dodignore` exactly once.

        One pass: include-glob matches, minus `.dodignore` hits, minus
        files over the 1 MiB limit (WARN), each kept file line-scanned with
        TRACE_RE. Deterministic output: files and citation lists are sorted
        (HLD-0001 §9.2). A missing or empty tree yields an empty index with
        zero WARNs (§5) — the "no code files" WARN is report-side.
        """
        ignore, dodignore_warning = _read_dodignore(root)
        warnings: list[str] = []
        if dodignore_warning is not None:
            warnings.append(dodignore_warning)
        raw_traces: dict[str, list[tuple[Path, int]]] = {}
        scanned: list[Path] = []
        for path in _candidate_files(root, include, ignore):
            size = path.stat().st_size
            if size > _MAX_SCAN_BYTES:
                # Why skip, not fail: generated bundles are not hand-traced
                # (§2); the WARN names file, size, limit, and .dodignore fix.
                warnings.append(_oversize_warning(path, size))
                continue
            for cited, line in _scan_file(path):
                raw_traces.setdefault(cited, []).append((path, line))
            scanned.append(path)
        return cls(
            traces={cited: sorted(raw_traces[cited]) for cited in sorted(raw_traces)},
            ignore=ignore,
            warnings=tuple(warnings),
            files=scanned,
        )

    # Trace: DD-0003 §2
    def files(self) -> Iterable[Path]:
        """Every scanned code file, sorted (TC001's check-local def pass runs here)."""
        return list(self._files)
