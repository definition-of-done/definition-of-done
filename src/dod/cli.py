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

Handler state (DD-0004 slice h3a): ``cmd_check`` is wired — workspace
discovery with the WS001/G6 refusal, the §2 GateContext + run_all pipeline,
the §3 report dispatch, and the §6 BrokenPipeError courtesy. ``cmd_trace``
is wired for ``--require`` (discovery + the WS001/G16 refusal, the §3
explain surface, the G15/G18 exit row); the plain forest stays a declared
stub (its 8 reds land with increment h3b). ``cmd_pack`` remains a declared
stub (its red lands with h4).
``register_all()`` runs exactly once per process at startup, before dispatch
(§1's G9 pin; never at import time). The internal-bug crash note (HLD §9.3 /
G2) is still not added — not pinned by the committed tests; carried forward.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import os
import sys
import time
from pathlib import Path

from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.errors import WorkspaceNotFound
from dod.gates import GateContext, RunOptions, run_all
from dod.gates.checks import register_all
from dod.init import cmd_init
from dod.report import render_json, render_text
from dod.trace import TraceGraph, TraceNotFound, explain
from dod.workspace import discover

__all__ = ["cmd_check", "cmd_init", "cmd_pack", "cmd_trace", "cmd_version", "main"]

# Trace: DD-0004 §8 (G10)
# Why a dict and not two parallel lists: it is the ONE source for both the
# parser's `choices` and cmd_check's name→AGENTS-stage mapping (DD-0004 §8's
# table), so the accepted argv set and the mapped stage number can never
# drift apart. `all` maps to None = "no filter — run everything" (G12, §8;
# run_all has honoured stage=None since a7f4ec4).
_STAGE_BY_GROUP: dict[str, int | None] = {
    "req": 0,
    "uc": 2,
    "spec": 3,
    "design": 4,
    "code": 6,
    "collateral": 7,
    "all": None,
}

# Trace: DD-0004 §6 (G6)
# Why a constant: G6 pins the next-step line verbatim ("Run 'dod init' to
# start one."); the CLI renders it, so the text lives here — next to the only
# place that prints it.
_INIT_HINT = "Run 'dod init' to start one."

# Trace: DD-0004 §1 (G9)
# Why a module flag: §1 pins register_all() to run "exactly once per process,
# before dispatch, inside main's path" — and register() crashes on a duplicate
# id (DD-0003 §1), so a second register_all() in one process would raise. The
# flag makes the startup pin literally once; in-process main() calls (the §7
# test hooks) stay safe.
_checks_registered = False


# Trace: DD-0004 §2, HLD-0001 §4
def cmd_check(args: argparse.Namespace, ws: Path) -> int:
    """Run the M4 check groups over *ws*'s workspace; emit the report.

    Why this shape (DD-0004 §2): discovery runs once per command (§1); a
    missing workspace is an environment error (§9.1) — message plus fix hint
    on stderr, exit 2, no partial report; the §2 construction builds ONE
    CodeIndex reused for both the graph's trace sources and the GateContext;
    emission follows §3 (JSON or text), a dead pipe exits 0 quietly (§6),
    and the exit code is G2's 0/1 (2 belongs to the discovery path only).
    """
    # Trace: DD-0004 §3 (G11)
    # Why monotonic: the JSON report's elapsed clock must not jump with
    # wall-clock adjustments; render_json reads the END clock itself (G11) —
    # this is the start it measures against.
    started_ms = int(time.monotonic() * 1000)

    # Trace: DD-0004 §9.1, §6 (G6)
    # Why stderr and not stdout: G15/G16 ruling — stdout stays clean for
    # report data; the refusal is operational output. str(exc) IS the WS001
    # text (workspace.py raises it verbatim); _INIT_HINT is the next step.
    try:
        root = discover(ws)
    except WorkspaceNotFound as exc:
        sys.stderr.write(f"{exc}\n{_INIT_HINT}\n")
        return 2

    # Trace: DD-0004 §2
    # Why one CodeIndex for both consumers: §2's construction line reuses
    # the scan. CodeIndex is ONE TraceSource (its .traces attribute satisfies
    # the protocol structurally — it is not itself iterable), so the graph
    # takes it as a one-tuple; the same index feeds GateContext.code. Two
    # scans would double the walk for nothing.
    workspace = Workspace(root)
    code = CodeIndex.scan(root)
    graph = TraceGraph()
    graph.build(workspace, trace_sources=(code,))
    specs = workspace.all_specs()

    # Trace: DD-0004 §2, DD-0003 §1
    # Why `only` is not passed: G3 — no CLI flag exists for it, so it keeps
    # RunOptions' empty default (every check registered for the stage runs).
    ctx = GateContext(
        ws=workspace,
        graph=graph,
        specs=specs,
        code=code,
        options=RunOptions(
            stage=_STAGE_BY_GROUP[args.stage],
            # Why fix passes through without effect: the 2026-12-22 §8
            # ruling declares the --fix pipeline a DECLARED GAP — no
            # apply_fixes hook exists (importing one fails mypy) and no
            # committed test exercises the real pipeline. The flag reaches
            # RunOptions so checks can see the intent; application lands
            # with the hook.
            fix=args.fix,
            json=args.json,
        ),
    )
    results = run_all(ctx)

    # Trace: DD-0004 §3
    # Why the stream is read HERE and only here: the TTY/NO_COLOR sniff is
    # the command's sole environment read beyond argv/cwd, and reading
    # sys.stdout at emit time is what lets §7's monkeypatched stand-in
    # (_BrokenPipeStdout — write/flush only, no isatty) drive this path.
    if args.json:
        text = render_json(results, started_ms=started_ms)
    else:
        stream = sys.stdout
        color = (
            "NO_COLOR" not in os.environ
            and hasattr(stream, "isatty")
            and stream.isatty()
        )
        text = render_text(results, color=color)

    # Trace: DD-0004 §6
    # Why exit 0 on a dead pipe: `dod check | head` closes the read end —
    # the report was produced; the closed pipe is the consumer's choice, not
    # a check failure. Quietly: writing a message would trip the same dead
    # stream.
    try:
        sys.stdout.write(text)
        sys.stdout.flush()
    except BrokenPipeError:
        return 0

    # Trace: DD-0004 §1 (G2) — 0 = no FAILs, 1 = at least one FAIL.
    return 0 if all(result.ok for result in results) else 1


# Trace: DD-0004 §1, §3.3
def cmd_trace(args: argparse.Namespace, ws: Path) -> int:
    """Discover the workspace, then render one node's report or refuse (§1).

    Why this shape (DD-0004 §1; G15/G16 rulings 2026-12-21/22): discovery
    mirrors cmd_check exactly — one discover per command (§1), a missing
    workspace is an environment error: WS001 + _INIT_HINT on stderr, exit 2,
    no partial report (G16 keeps stdout clean for data). ``--require`` renders
    DD-0002 §3's explain surface — the ONE report, through the existing fmt
    parameter (G13: never a second renderer) — and exits per the G15/G18
    confirmed reading: 0 iff the subtree carries no dangling/missing edge
    targets, 1 = missing citations in the subtree, 2 = environment (unknown
    id included). The plain forest stays a declared stub: its 8 reds are
    pinned for increment h3b.
    """
    # Trace: DD-0004 §9.1, §6 (G6/G16)
    # Why stderr and not stdout: G16's ruling — stdout stays clean for data;
    # the refusal is operational output. str(exc) IS the WS001 text
    # (workspace.py raises it verbatim); _INIT_HINT is the next step.
    try:
        root = discover(ws)
    except WorkspaceNotFound as exc:
        sys.stderr.write(f"{exc}\n{_INIT_HINT}\n")
        return 2

    # Trace: DD-0004 §2 (mirrors cmd_check's composition)
    # Why one CodeIndex for the graph's trace sources: CodeIndex is ONE
    # TraceSource — its .traces attribute satisfies the protocol
    # structurally (it is not itself iterable) — so the graph takes it as a
    # one-tuple. Trace needs no GateContext/run_all: the scan feeds the
    # graph and nothing else.
    workspace = Workspace(root)
    code = CodeIndex.scan(root)
    graph = TraceGraph()
    graph.build(workspace, trace_sources=(code,))

    if args.require is None:
        # Why still a stub: the 8 plain-trace reds are pinned for increment
        # h3b — the forest renders there, not now; do NOT render the forest
        # yet. (The discovery refusal above is the only wired plain-trace
        # behaviour: the [trace] WS001 red calls bare trace with no
        # --require and pins exit 2.)
        raise NotImplementedError("DD-0004h: cmd_trace (DD-0004 §1)")

    # Trace: DD-0004 §3.3 (DD-0002 §3)
    # Why explain's fmt and not a hand-rolled renderer: G13's precedent — §3
    # is the ONE report, two renderings; --json passes the same report
    # through. An unknown id raises TraceNotFound whose str(exc) IS the §3
    # sentence (the id slot is parameterised) — render it, never hardcode.
    try:
        text = explain(graph, args.require, fmt="json" if args.json else "text")
    except TraceNotFound as exc:
        # HLD §9.3's environment-error row: the message plus no partial
        # report; G16's stderr choice mirrors WS001's.
        sys.stderr.write(f"{exc}\n")
        return 2

    # Trace: DD-0004 §1 (G15 + G18 confirmed reading, 2026-12-22)
    # Why direction="in": edges run child → parent (DD-0002 §1 G1), so a
    # REQ's subtree — its descendant closure — is reachable only backwards.
    # Why dangling-only: the confirmed exit-1 trigger is dangling/missing
    # citations (G15's §4-wins row) plus G19's mid-chain breaks — and a
    # mid-chain break is unreachable from every REQ root, so it can never
    # sit in this subtree. Isolated (zero-edge) nodes are exit-neutral
    # (G18). The frontier seed excludes the start node, so the scope adds
    # the required id back: its own citations count as "in the subtree".
    subtree = graph.reachable(args.require, direction="in")
    scope = subtree | {args.require}
    missing_target = any(
        edge.dangling for edge in graph.edges() if edge.frm in scope
    )

    # Trace: DD-0004 §6
    # Why exit 0 on a dead pipe: the report was produced; the closed pipe
    # is the consumer's choice, not a trace failure (mirrors cmd_check).
    try:
        sys.stdout.write(text)
        sys.stdout.flush()
    except BrokenPipeError:
        return 0

    # Trace: DD-0004 §1 (G15/G16) — 0 = subtree resolves, 1 = missing
    # citations in the subtree; 2 belongs to the discovery/unknown-id rows.
    return 1 if missing_target else 0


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
    flag-form ``--stage`` as an argparse error. G10 (§8) is RULED: the
    positional accepts exactly the group names of ``_STAGE_BY_GROUP``
    (DD-0004 §8's table), enforced at parse time by argparse ``choices`` —
    anything else (including numeric stage values) is a usage error, exit 2.
    """
    parser = argparse.ArgumentParser(
        prog="dod",
        description="Definition of Done — document-driven SDLC toolchain.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    cwd_help = "start directory for workspace discovery (defaults to cwd)"

    check = sub.add_parser("check", help="run the M4 check groups")
    # Trace: DD-0004 §8 (G10)
    # Why choices here: the parser's accepted set and cmd_check's name→stage
    # mapping share ONE table (_STAGE_BY_GROUP), so an unknown group — a
    # number, a typo — dies at parse time with argparse's usage error
    # (SystemExit → exit 2, §6) instead of deep inside the command.
    check.add_argument(
        "stage",
        nargs="?",
        default="all",
        choices=list(_STAGE_BY_GROUP),
        help="stage to check (default: all)",
    )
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

    # Trace: DD-0004 §1 (G9)
    # Why here: §1 pins register_all() to run exactly once per process,
    # before dispatch, inside main's path — every command (init/version/pack
    # included) dispatches through here, so no special-casing. The flag is
    # the "once": register() raises on a duplicate id, and §7's test hooks
    # call main() in-process many times. Never at import time (§1):
    # collection must not touch the global registry.
    global _checks_registered
    if not _checks_registered:
        register_all()
        _checks_registered = True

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
