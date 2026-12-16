# Trace: UC-0001
"""CLI entry-point stub — DD-0004 §1, HLD-0001 §4.

Why: pyproject.toml declares the ``dod`` console script (``dod.cli:main``), so
the module must exist for the package to install cleanly. The real CLI is the
DD-0004 (M5) slice; this stub only makes the declared entry point resolvable
and fails loudly instead of pretending to work. Exit code 2 follows DD-0004
§1 — "the tool could not do its job" — and no command tree is parsed here:
inventing one would pre-empt the approved surface in HLD-0001 §4.
"""

from __future__ import annotations

import sys

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    """Return the exit code for *argv*; always 2 until the DD-0004 slice lands.

    Why the optional *argv*: the console script (pyproject.toml) calls main()
    with no arguments, while DD-0004 §7 test hooks call main(argv) in-process.
    The stub ignores both; the DD-0004 slice will dispatch on them.
    """
    print(
        "dod: not implemented yet — this build ships the trace-core library; "
        "the CLI lands with the DD-0004 (M5) slice.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
