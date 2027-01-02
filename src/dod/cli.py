# Trace: UC-0001
"""CLI entry-point — DD-0004 §1 (dispatch), §4 (init), §5 (version), §6 (errors).

Why: pyproject.toml declares the ``dod`` console script (``dod.cli:main``);
this module owns the command tree and is the ONLY module that calls
``sys.exit`` (DD-0004 header — everything below it returns). The tree mirrors
HLD-0001 §4 exactly (G1, resolved 2026-12-18 — §8): the closed table
``check``, ``trace``, ``init``, ``pack``, ``version``, plus ``install``
(HLD-0001 §12 amendment, HLD-0004 D2); nothing else ships, and
flags outside that table are argparse usage errors (exit 2).

Exit mapping (G2 — HLD wins, DD-0004 §1): handlers return 0/1/2 only; exit 3+
is reserved. argparse errors surface as ``SystemExit(2)`` from ``parse_args``;
``main`` catches ``SystemExit`` and returns its code (§7 test hooks call
``main`` in-process and read the code, never a raised ``SystemExit``).

Handler state (DD-0004 slice h, final): every handler is wired. ``cmd_check``
— workspace discovery with the WS001/G6 refusal, the §2 GateContext +
run_all pipeline, the §3 report dispatch, and the §6 BrokenPipeError
courtesy. ``cmd_trace`` — discovery + the WS001/G16 refusal, the plain forest
(text lines and the G17 JSON surface, the G15/G19 exit row), and
``--require``'s explain surface (G13, the G15/G18 exit row). ``cmd_pack`` is
an honest refusal until DD-0007's audit lands (ruling #30): it exits 2 rather
than faking success (G4). ``register_all()`` and
``register_collateral_checks()`` both run exactly once per process at
startup, before dispatch (§1's G9 pin, extended 2026-12-26 for issue #41;
never at import time). The internal-bug crash note (HLD §9.3 / G2) is
still not added — not pinned by the committed tests; carried forward.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import sys
import time
from pathlib import Path

from dod.codescan import CodeIndex
from dod.collateral_checks import register_collateral_checks
from dod.collection import Workspace
from dod.errors import WorkspaceNotFound
from dod.fixes import apply_fixes
from dod.gates import GateContext, RunOptions, run_all
from dod.gates.checks import register_all
from dod.init import cmd_init
from dod.install import cmd_install
from dod.pack import audit_pack
from dod.report import render_json, render_text
from dod.trace import TraceGraph, TraceNotFound, explain
from dod.workspace import discover

__all__ = [
    "cmd_check",
    "cmd_init",
    "cmd_install",
    "cmd_pack",
    "cmd_trace",
    "cmd_version",
    "main",
]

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
    # Trace: DD-0002 §2
    # Why the opt-in passes through here (owner ruling 2026-12-30, issue
    # #42): `dod check` is the ruling's named consumer of the templates
    # exclusion — golden documents under docs/templates/ stay excluded by
    # default, and --include-templates collects them so their defects
    # surface as usual (audit switch, not a weakened gate). Every other
    # Workspace(root) call site keeps the default exclusion.
    workspace = Workspace(root, include_templates=args.include_templates)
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
            # Why fix still passes through: the field carries the user's
            # intent into GateContext (DD-0003 §4's contract surface —
            # checks read ctx, never argv), and the branch after the
            # first run below is what makes the hook reachable. The
            # 2026-12-22 declared gap is now wired (G20, DD-0004j — the
            # hook landed via DD-0003 slice j, `30080bd`).
            fix=args.fix,
            json=args.json,
        ),
    )

    # Trace: DD-0004 §1 (G20)
    # Why snapshot-and-merge instead of a plain rebind: the hook appends
    # its crash-note FAIL results IN PLACE to the caller's list — under
    # the pinned `-> None` signature the list is the only window
    # (fixes.py) — and run_all returns a FRESH list each call, so a bare
    # `results = run_all(ctx)` would drop them. n_pre slices exactly
    # what the hook appended; the merge carries them across the rebind
    # so the report shows why a fix could not be applied (G20 — human
    # hand-off DD-0003 §10 item 1, ratified 2026-12-25; f-precedent D1:
    # preserve, not emit pre+post — §3's shape and goldens stay intact).
    results = run_all(ctx)
    if args.fix:
        n_pre = len(results)
        apply_fixes(ctx, results)
        hook_errors = results[n_pre:]
        results = run_all(ctx)
        results = results + hook_errors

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
    """Discover the workspace, then render the forest or one node's report.

    Why this shape (DD-0004 §1; G15/G16 rulings 2026-12-21/22): discovery
    mirrors cmd_check exactly — one discover per command (§1), a missing
    workspace is an environment error: WS001 + _INIT_HINT on stderr, exit 2,
    no partial report (G16 keeps stdout clean for data). The PLAIN forest
    (no ``--require``) renders the whole graph — text lines by default, the
    G17 JSON surface under ``--json`` — with the G15/G19 exit row: 1 iff an
    unattached node exists (the set carries the PERSONA exception, DD-0004
    §1 — #43) or any edge dangles. ``--require``
    renders DD-0002 §3's explain surface — the ONE report, through the
    existing fmt parameter (G13: never a second renderer) — and exits per
    the G15/G18 confirmed reading: 0 iff the subtree carries no
    dangling/missing edge targets, 1 = missing citations in the subtree,
    2 = environment (unknown id included).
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
        # Trace: DD-0004 §1 (G15/G17/G19), §6
        # Why here: the plain forest IS the default trace report — text by
        # default, the G17 JSON surface under --json; both renderings come
        # from _render_forest, which owns the exit rule so the two branches
        # cannot drift. The write mirrors cmd_check's: a dead pipe exits 0
        # quietly — the report was produced; the closed pipe is the
        # consumer's choice, not a trace failure.
        text, exit_code = _render_forest(graph, as_json=bool(args.json))
        try:
            sys.stdout.write(text)
            sys.stdout.flush()
        except BrokenPipeError:
            return 0
        return exit_code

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


# Trace: DD-0004 §1 (G15, G17, G19; PERSONA attachment, #43)
def _render_forest(graph: TraceGraph, *, as_json: bool) -> tuple[str, int]:
    """Render the whole graph: forest text lines or the G17 JSON surface.

    Why one helper for both surfaces: the plain forest and ``--json`` are
    two renderings of ONE report (G13's one-report rule, extended to the
    forest), and both exits follow the same row — an unattached
    non-isolated node, a zero-citation PERSONA (G18's PERSONA exception,
    DD-0004 §1), or any dangling edge — so the rule lives here once
    and the branches cannot drift. Returns (output, exit code); the caller
    owns the stream write and the §6 BrokenPipeError courtesy.

    Why the node table is read as ``graph._nodes``: trace.py exposes
    ``edges()``/``reachable()``/``orphans()`` but NO node-list accessor,
    and the forest needs every node's kind — including isolated nodes,
    which carry zero edges and so have nothing to infer a kind from.
    ``_nodes`` (id → kind, stored sorted by id at build) is the ONE
    existing source; a public accessor would be a trace.py change, outside
    this increment's scope.
    """
    nodes = graph._nodes  # id → kind; build() stores it sorted by id (§1)
    edges = graph.edges()  # sorted by (type, frm, to, file, line) (§1, G9)

    # Why children keyed by parent, filtered to node endpoints: edges run
    # CHILD → PARENT (DD-0002 §1 G1), so a node's forest children are the
    # frm of edges pointing AT it. Both filters keep the forest honest: a
    # dangling edge's `to` is no node, so it seeds no subtree (it surfaces
    # in the unattached tail instead), and a TraceSource edge's frm is a
    # citing file's path — never an artifact node — so code citations
    # cannot sprout path-string "children" (G17's node vocabulary is
    # artifacts and specs only).
    # Why the one inversion (issue #43, owner ruling 2026-12-29; DD-0004
    # §1 "PERSONA attachment"): a persona-reference edge runs UC →
    # PERSONA like every field edge (child → parent, G1), but the forest
    # hangs a PERSONA UNDER its citing UC — for this edge type the UC is
    # the forest parent, the reverse of G1's direction. Inverting only
    # `uc_references_persona` leaves every other kind's walk untouched,
    # so G18's isolated-node neutrality for non-PERSONA kinds stands.
    children: dict[str, list[str]] = {}
    for edge in edges:
        if edge.frm in nodes and edge.to in nodes:
            if edge.type == "uc_references_persona":
                children.setdefault(edge.frm, []).append(edge.to)
            else:
                children.setdefault(edge.to, []).append(edge.frm)
    for siblings in children.values():
        siblings.sort()  # siblings render sorted by id (pinned: sorted test)

    # Why the printed map spans ALL trees: a node shared by two REQs prints
    # its FULL subtree under the FIRST tree (REQ-id order) containing it
    # and a "(see <first-req>)" back-reference under later trees — the
    # global map is what makes "first" well-defined across trees, and
    # skipping the re-walk keeps the shared subtree from printing twice
    # (pinned: the shared-node test's count == 1). The map also terminates
    # cycles: a node is marked printed BEFORE its children are pushed, so
    # a cycle re-encounters it as a back-reference, never as an infinite
    # walk.
    printed: dict[str, str] = {}  # node id → the REQ root that printed it
    lines: list[str] = []
    # Why an explicit stack: walk order is trees in REQ-id order, each a
    # DFS with siblings ascending — and an explicit stack keeps a
    # pathologically deep chain from meeting Python's recursion limit.
    # Roots push reversed so the first REQ pops first; each item carries
    # its tree's root for the back-reference wording.
    stack: list[tuple[str, int, str]] = [
        (req_id, 0, req_id)
        for req_id in sorted(nodes)
        if nodes[req_id] == "REQ"
    ][::-1]
    while stack:
        node_id, depth, root_id = stack.pop()
        indent = "  " * depth
        if node_id in printed:
            lines.append(f"{indent}{node_id} (see {printed[node_id]})")
            continue  # never re-walk a printed subtree
        printed[node_id] = root_id
        lines.append(f"{indent}{node_id} ({nodes[node_id]})")
        stack.extend(
            (child, depth + 1, root_id)
            for child in reversed(children.get(node_id, []))
        )

    # Why "≥1 edge AND not printed" is the unattached set: G19's break is
    # a node the graph connects but no REQ tree claims — it has edges
    # (never isolated, G18) yet no path back to a REQ root. Isolated nodes
    # are deliberately absent: they are exit-neutral, JSON-only, and must
    # never reach the text (pinned: the isolated test keeps UC-0002 out
    # of `out` entirely).
    # Why the PERSONA exception rides here (owner ruling 2026-12-29;
    # DD-0004 §1): a PERSONA cited by NO UC "has no value" — the real
    # anomaly — so it joins the tail and drives exit 1 even though zero
    # edges make it G18-isolated. The exception is kind-scoped: every
    # other kind's G18 neutrality stands (the isolated-UC test above).
    # `cited` tests edge TARGETS, not nodes — a dangling persona
    # citation names a missing id and flags nothing that exists; a cited
    # persona is attached by the walk above, so it never lands here.
    connected: set[str] = set()
    for edge in edges:
        connected.add(edge.frm)
        connected.add(edge.to)
    cited_personas = {
        edge.to for edge in edges if edge.type == "uc_references_persona"
    }
    unattached = sorted(
        node_id
        for node_id in nodes
        if (node_id in connected and node_id not in printed)
        or (nodes[node_id] == "PERSONA" and node_id not in cited_personas)
    )

    # Trace: DD-0004 §1 (G15, G19)
    # Why this grammar is minimal: the pinned contract requires only the
    # "unattached:" header, each unattached id, and the named missing
    # parents — the entry grammar itself is unpinned (f-precedent). Each
    # line names one unattached node; its dangling outgoing targets follow
    # inline as "(missing: …)", echoing explain's §4 "(missing)" marker so
    # one vocabulary spans both surfaces. The header prints only when the
    # tail is non-empty — a clean forest renders nothing but trees.
    if unattached:
        lines.append("unattached:")
        for node_id in unattached:
            missing = sorted(
                edge.to for edge in edges if edge.frm == node_id and edge.dangling
            )
            if missing:
                lines.append(f"  {node_id} (missing: {', '.join(missing)})")
            else:
                lines.append(f"  {node_id}")

    # Trace: DD-0004 §1 (G15/G19 exit row; PERSONA exception, #43)
    # Why dangling OR unattached: the exit rule composes G15's two clauses
    # — 1 iff an unattached node exists OR any edge dangles. The unattached
    # set now carries the PERSONA exception (a zero-citation PERSONA is
    # flagged and drives the exit, owner ruling 2026-12-29 — DD-0004 §1);
    # every OTHER kind's isolated-node neutrality stands (G18, pinned: the
    # isolated test exits 0); a clean forest is 0.
    dangling = any(edge.dangling for edge in edges)
    exit_code = 1 if (unattached or dangling) else 0

    if as_json:
        # Why sort_keys and as-is: G17 pins the top-level key order
        # (edges, nodes, orphans, schema_version) and byte-stable output —
        # json.dumps(sort_keys=True) is the ONE mechanism (HLD §9.2), and
        # render_json's precedent writes the dumps output as-is: no
        # appended newline.
        # Why orphans go through graph.orphans(): G17's DO-NOT-CONFLATE —
        # the JSON orphans list is trace.py's ZERO-EDGE vocabulary, never
        # the exit-1 unattached set (a mid-chain break node HAS edges and
        # is never an orphan; pinned: the mid-chain test).
        payload: dict[str, object] = {
            "schema_version": 1,
            "nodes": [
                {"id": node_id, "kind": kind}
                for node_id, kind in sorted(nodes.items())
            ],
            "edges": [
                {
                    "type": edge.type,
                    "frm": edge.frm,
                    "to": edge.to,
                    "file": None if edge.file is None else str(edge.file),
                    "line": edge.line,
                    "dangling": edge.dangling,
                }
                for edge in edges
            ],
            "orphans": sorted(
                node_id
                for kind in set(nodes.values())
                for node_id in graph.orphans(kind)
            ),
        }
        return json.dumps(payload, sort_keys=True), exit_code

    # Why one "\n" per line: the text surface is a sequence of lines — each
    # ends with "\n", so an empty forest renders as empty output, never a
    # bare newline.
    return "".join(f"{line}\n" for line in lines), exit_code


# Trace: DD-0004 §1 (G4, #30), DD-0007 §5
def cmd_pack(args: argparse.Namespace, ws: Path) -> int:
    """Audit one collateral pack: discover, then hand off to DD-0007.

    Why this shape (DD-0007 §5): G4's honest refusal ("pack audit lands
    with DD-0007") ended when the audit landed — the handoff discovers the
    workspace once per command (DD-0004 §1), renders a missing workspace
    exactly as cmd_check/cmd_trace render it (WS001 + init hint on stderr,
    exit 2), constructs the Workspace from the discovered root (the
    GateContext.ws precedent), then calls ``audit_pack(ws, Path(args.file))``
    and returns its code verbatim (0/1/2 — handlers return only those,
    DD-0004 §1).

    Why the path is passed AS GIVEN (flag 6): ``--cwd`` moves discovery, not
    the audited file's base — standard path semantics, relative paths resolve
    against the process cwd. The file to audit may live anywhere; no
    containment check (HLD-0002 §5).

    Why no output here: the audit report is DD-0007's product — audit_pack
    prints the findings (stdout, flag 7) and the exit code carries the
    verdict; this handler only routes. No new flags: HLD-0001 §4's command
    tree is closed (out-of-table flags are usage errors, exit 2, argparse's
    doing above this function).
    """
    # Trace: DD-0004 §9.1, §6 (G6)
    # Why stderr and not stdout: the same G15/G16 ruling cmd_check cites —
    # stdout stays clean for data; str(exc) IS the WS001 text (workspace.py
    # raises it verbatim), _INIT_HINT is the next step.
    try:
        root = discover(ws)
    except WorkspaceNotFound as exc:
        sys.stderr.write(f"{exc}\n{_INIT_HINT}\n")
        return 2

    # Trace: DD-0007 §5
    # Why Workspace(root) and not the raw root: audit_pack takes the
    # Workspace type (flag 6's pin) — it reads ws.docs_dir (the collateral
    # location) and ws.root (evidence resolution), both layout-aware.
    workspace = Workspace(root)
    return audit_pack(workspace, Path(args.file))


# Trace: DD-0004 §5 (G8); DD-0009 §3 (version-check boundary)
def cmd_version() -> int:
    """Print the installed distribution version and return 0.

    Why ``importlib.metadata.version("definition-of-done")`` (G8, resolved
    2026-12-18; distribution renamed 2027-01-02 per HLD-0004 F2): the single
    source is pyproject's ``name`` — now ``"definition-of-done"`` (the console
    script and import name stay ``dod``). The pre-rename ``"dod"`` citation
    would now raise ``PackageNotFoundError``; ``src/`` carries no
    ``__version__`` to read (HLD §1's expectation stays recorded drift, §8).

    The availability line (DD-0009 §3 / HLD-0004 D4): AFTER the installed
    line prints, a best-effort PyPI lookup runs; the line appears only when a
    newer published version resolves. ANY failure is silent — exit 0 in
    every case; the check never influences the primary job.
    """
    installed = importlib.metadata.version("definition-of-done")
    print(installed)

    # Trace: DD-0009 §3 (belt and braces — the helper swallows every exception too)
    # Why swallow everything here: D4's silent-fail contract — the primary job
    # (the line above) never depends on the registry, so any failure of the
    # check degrades to "no availability line", never to a traceback or a
    # non-zero exit.
    try:
        from dod.updatecheck import fetch_latest_version, is_newer

        latest = fetch_latest_version()
    except Exception:
        latest = None
    if latest is not None and is_newer(installed, latest):
        print(
            f"A newer dod version is available: {latest} "
            f"(installed: {installed}). "
            "Update: pip install -U definition-of-done"
        )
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
    # Trace: DD-0002 §2
    # Why here, and on `check` only (owner ruling 2026-12-30, issue #42):
    # docs/templates/ files are golden documents — they operate outside the
    # rules of other artifacts — so discovery excludes them by default; the
    # ruling names `dod check` as the carrier of the opt-in ("dod check can
    # have an optional switch ..."). An AUDIT switch, not a weakened gate:
    # under it, template defects surface as usual. No other subcommand gets
    # the flag — trace, pack, collateral keep the default exclusion.
    check.add_argument("--include-templates", action="store_true", help="also collect docs/templates/ golden documents (audit switch; excluded by default)")
    check.add_argument("--cwd", help=cwd_help)

    trace = sub.add_parser("trace", help="print the forward trace forest")
    trace.add_argument("--require", metavar="REQ-xxxx", help="only this REQ's subtree")
    trace.add_argument("--json", action="store_true", help="emit the JSON forest")
    trace.add_argument("--cwd", help=cwd_help)

    init = sub.add_parser("init", help="scaffold the .dod/ workspace layout")
    init.add_argument("--cwd", help=cwd_help)

    # Trace: DD-0009 §1 (HLD-0001 §12 amendment, HLD-0004 D2)
    # Why a separate command: `dod init` is frozen (DD-0004 §4) and must
    # never touch an existing AGENTS.md; `dod install` materializes the
    # dod-owned contract tree and refuses on any foreign collision.
    install = sub.add_parser(
        "install", help="install the dod contract files into this project"
    )
    install.add_argument("--cwd", help=cwd_help)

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
        # Trace: DD-0004 §1 (issue #41 amendment), DD-0006 §7
        # Why here: the same once-per-process guard covers BOTH
        # registrations — collateral joins register_all() immediately
        # (DD-0006 §7's prescribed location, via DD-0004 §1 as amended
        # 2026-12-26); register()'s DuplicateCheckError is the backstop.
        register_collateral_checks()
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
        case "install":
            return cmd_install(args, ws_dir)
        case "version":
            return cmd_version()
        # All four workspace commands are wired; pack's body is an honest
        # refusal until DD-0007's audit lands (ruling #30, G4).
        case "check":
            return cmd_check(args, ws_dir)
        case "trace":
            return cmd_trace(args, ws_dir)
        case "pack":
            return cmd_pack(args, ws_dir)

    # Unreachable: subparsers(dest="command", required=True) admits exactly
    # the six branches above (G1's closed table as amended by HLD-0001 §12).
    raise AssertionError(f"unreachable dispatch for command {args.command!r}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
