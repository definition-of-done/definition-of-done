# Trace: DD-0003 §2
"""The `// Trace:` code scanner and code index (DD-0003 §2).

Why: M3/M4 need to know which artifact ids code files cite, so every check
reads Trace citations from one place instead of re-scanning. This file is the
slice-b skeleton: `TRACE_RE` is REAL because the §2 prose is the contract and
the regex is its encoding, while `CodeIndex`'s methods raise
NotImplementedError until slice DD-0003f — red tests must fail behaviourally,
never at import.

Why regex and not AST (DD-0003 §2): Trace comments must work in any language
(REQ-0001 §2.3 harness-agnosticism), and the comment form is identical in the
languages the repo ships examples for.

The scanner stays pure — it collects Trace comments only (gap G11); TC001's
def detection is check-local over `files()`. And it is the single reader of
`.dodignore` (gap G12): `ignore`/`warnings` carry the patterns and WARNs, so
no check ever re-reads the file (no double reads, no duplicate WARNs).
"""

from __future__ import annotations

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

# Trace: DD-0003 §2
class CodeIndex:
    """Scanned code files and their Trace citations (DD-0003 §2).

    Why this shape: `traces` has exactly DD-0002's TraceSource shape
    (`dict[str, list[tuple[Path, int]]]`), so a CodeIndex satisfies that
    Protocol structurally — `dod trace` consumes it without importing this
    module. `ignore`/`warnings` are the single `.dodignore` reader's output
    (gap G12; the >1 MiB skip and unreadable WARNs land in `warnings`, the
    Artifact.warnings/WA001 precedent). Stub bodies land with slice DD-0003f.
    """

    traces: dict[str, list[tuple[Path, int]]]
    ignore: tuple[str, ...]
    warnings: tuple[str, ...]

    # Trace: DD-0003 §2
    @classmethod
    def scan(
        cls,
        root: Path,
        include: tuple[str, ...] = ("*.py", "*.ts", "*.js"),
    ) -> CodeIndex:
        """Scan `root` for Trace comments; read `.dodignore` exactly once."""
        raise NotImplementedError("DD-0003f: CodeIndex.scan (DD-0003 §2)")

    # Trace: DD-0003 §2
    def files(self) -> Iterable[Path]:
        """Every scanned code file (TC001's check-local def pass runs here)."""
        raise NotImplementedError("DD-0003f: CodeIndex.files (DD-0003 §2)")
