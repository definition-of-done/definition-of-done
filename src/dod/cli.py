# Trace: UC-0001
"""CLI entry-point — DD-0004 §1 (dispatch), §4 (init), §5 (version), §6 (errors).

Why: pyproject.toml declares the ``dod`` console script (``dod.cli:main``);
this module owns the command tree and is the ONLY module that calls
``sys.exit`` (DD-0004 header — everything below it returns). The tree mirrors
HLD-0001 §4 exactly (G1, resolved 2026-12-18 — §8): the closed table
``check``, ``trace``, ``init``, ``pack``, ``version``; nothing else ships, and
flags outside that table are argparse usage errors (exit 2).

Exit mapping (G2 — HLD wins, DD-0004 §1): handlers return 0/1/2 only; exit 3+
is reserved. argparse errors surface as ``SystemExit(2)`` from ``parse_args``;
``main`` catches ``SystemExit`` and returns its code (§7 test hooks call
``main`` in-process and read the code, never a raised ``SystemExit``).

Still stubs (declared, not this slice): ``cmd_check``/``cmd_trace``/``cmd_pack``
raise ``NotImplementedError("DD-0004h: ...")`` (slice-b precedent — their
semantics, workspace discovery, and WS001/G6 rendering land in slices g/h).
``register_all()`` startup wiring is slice h's job (G9) and is deliberately
absent here: it raises ``NotImplementedError`` until DD-0003i lands. The
internal-bug crash note (HLD §9.3 / G2) is likewise not added — not pinned by
slice c's tests; carried to g/h.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import sys
from pathlib import Path

from dod.init import cmd_init

__all__ = ["cmd_check", "cmd_init", "cmd_pack", "cmd_trace", "cmd_version", "main"]


# Trace: DD-0004 §2, HLD-0001 §4
def cmd_check(args: argparse.Namespace, ws: Path) -> int:
    """Stub — the check pipeline lands with slice DD-0004h (DD-0004 §2).

    Why a raising stub and not a silent no-op: HLD-0001 §4 binds the surface
    ("No other commands" — and no fake success); an unimplemented command that
    fails loudly is the slice-b precedent. *ws* carries the pre-discovery start
    directory for now: discovery wiring (incl. WS001/G6 rendering) is slice
    g/h's job, and the stub raises before reading it.
    """
    raise NotImplementedError("DD-0004h: cmd_check (DD-0004 §2)")


# Trace: DD-0004 §1, HLD-0001 §4
def cmd_trace(args: argparse.Namespace, ws: Path) -> int:
    """Stub — the trace rendering lands with slice DD-0004h (DD-0004 §1/§3.3).

    Same stub contract as :func:`cmd_check`: the surface is pinned, the
    behaviour is slice h's; *ws* is unused until discovery wiring lands.
    """
    raise NotImplementedError("DD-0004h: cmd_trace (DD-0004 §1)")


# Trace: DD-0004 §1 (G4), HLD-0001 §4
def cmd_pack(args: argparse.Namespace, ws: Path) -> int:
    """Stub — pack audit lands with DD-0006 (G4: honest refusal, never fake
    success).

    Same stub contract as :func:`cmd_check`; *ws* is unused until the handler
    lands.
    """
    raise NotImplementedError("DD-0006: cmd_pack (DD-0004 §1, G4)")


# Trace: DD-0004 §5 (G8)
def cmd_version() -> int:
    """Print the installed distribution version and return 0.

    Why ``importlib.metadata.version("dod")`` (G8, resolved 2026-12-18): the
    single source is pyproject's ``name = "dod"`` — the former
    ``"definition-of-done"`` citation would raise ``PackageNotFoundError``, and
    ``src/`` carries no ``__version__`` to read (HLD §1's expectation is
    recorded drift, §8).
    """
    print(importlib.metadata.version("dod"))
    return 0


# Trace: DD-0004 §1
def _build_parser() -> argparse.ArgumentParser:
    """Build the closed command tree of HLD-0001 §4 (G1).

    Why a closed tree built here: HLD-0001 §4 is the approved command surface
    ("No other commands"); argparse rejects anything outside it with the
    built-in usage error (exit 2, §6), so the table needs no hand-rolled
    validation.

    ``--cwd`` choices (documented, per slice DD-0004c's test-side pin):
    per-command on the four workspace-taking commands (``check``, ``trace``,
    ``init``, ``pack``) — §1 pins it as global behavior ("workspace discovery
    happens once per command; --cwd overrides the start directory"), and
    test_cli.py pins the per-command argv form ``["init", "--cwd", <dir>]``
    (HLD-0001 §4's table convention: flags after the command). ``version``
    takes no workspace, so it takes no ``--cwd``.

    ``check``'s stage is a POSITIONAL (HLD-0001 §4 ``dod check [stage]``,
    default ``all``), not a ``--stage`` flag — DD-0004 §6 as amended pins
    flag-form ``--stage`` as an argparse error. The value shape is open
    question G10 (§8), so it parses as a plain string now; the semantics
    (name vs number, the mapping table) are slice g/h's, pending the human's
    ruling.
    """
    parser = argparse.ArgumentParser(
        prog="dod",
        description="Definition of Done — document-driven SDLC toolchain.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    cwd_help = "start directory for workspace discovery (defaults to cwd)"

    check = sub.add_parser("check", help="run the M4 check groups")
    check.add_argument("stage", nargs="?", default="all", help="stage to check (default: all)")
    check.add_argument("--json", action="store_true", help="emit the JSON report")
    check.add_argument("--fix", action="store_true", help="apply fixable findings, then re-run")
    check.add_argument("--cwd", help=cwd_help)

    trace = sub.add_parser("trace", help="print the forward trace forest")
    trace.add_argument("--require", metavar="REQ-xxxx", help="only this REQ's subtree")
    trace.add_argument("--json", action="store_true", help="emit the JSON forest")
    trace.add_argument("--cwd", help=cwd_help)

    init = sub.add_parser("init", help="scaffold the .dod/ workspace layout")
    init.add_argument("--cwd", help=cwd_help)

    pack = sub.add_parser("pack", help="audit one collateral pack")
    pack.add_argument("file", help="the collateral pack file to audit")
    pack.add_argument("--cwd", help=cwd_help)

    sub.add_parser("version", help="print the dod version")

    return parser


# Trace: DD-0004 §1
def main(argv: list[str] | None = None) -> int:
    """Dispatch *argv* and return the exit code (0/1/2; exit 3+ reserved).

    Why the optional *argv*: the console script (pyproject.toml) calls main()
    with no arguments — ``parse_args(None)`` then reads ``sys.argv[1:]`` —
    while DD-0004 §7 test hooks call main(argv) in-process and read the
    returned code.

    Why ``SystemExit`` is caught here and nowhere else: argparse signals
    usage errors (unknown command, out-of-table flag, missing command) with
    ``SystemExit(2)`` (§6); in-process callers must receive the code, not an
    exception. The only ``sys.exit`` in the package lives in this module's
    ``__main__`` guard below (DD-0004 header).
    """
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code is None else int(exc.code)

    # --cwd overrides the start directory (§1); init scaffolds relative to
    # it (§4: "defaults to cwd"). Conversion to Path happens here — the
    # dispatch layer is the only one that knows about argv shapes. getattr
    # because `version` takes no workspace (§5) and therefore has no --cwd.
    cwd = getattr(args, "cwd", None)
    ws_dir = Path(cwd) if cwd else Path.cwd()

    match args.command:
        case "init":
            return cmd_init(args, ws_dir)
        case "version":
            return cmd_version()
        # The three stubs raise before reading ws; dispatch shape is pinned
        # now, discovery wiring lands with slices g/h.
        case "check":
            return cmd_check(args, ws_dir)
        case "trace":
            return cmd_trace(args, ws_dir)
        case "pack":
            return cmd_pack(args, ws_dir)

    # Unreachable: subparsers(dest="command", required=True) admits exactly
    # the five branches above (G1's closed table).
    raise AssertionError(f"unreachable dispatch for command {args.command!r}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
