# Trace: UC-0001
"""Failing tests for the CLI surface — DD-0004 §1/§5/§6 (as amended by
slice a), HLD-0001 §4: section 1 of 2 — dispatch, version, usage errors.

Why this section first: `dod version` and the `init` dispatch are the two
command surfaces slice DD-0004d lands; slice DD-0004g appends the
check/trace section beneath the banner at the foot of this file (the file
grows across slices — DD-0001 precedent, DD-0004.plan taxonomy). Pinned
here: G8 (version = `importlib.metadata.version("definition-of-done")` —
distribution renamed 2027-01-02 per HLD-0004 F2; single source = pyproject's
`name`), §1's `--cwd` override routing `init` to
`cmd_init(args, ws_dir)`, G1's closed command tree (HLD-0001 §4: "No other
commands"), and the G2 usage-error mapping (exit 2, no run — HLD-0001
§9.1).

Red state: `dod.cli.main` is still the `3c0b64c` stub — it returns 2 and a
"not implemented" stderr line for every argv, ignoring it. So `version` and
the init dispatch fail behaviourally (declared reds: the stub never writes
and never dispatches), while the usage-error tests already pass against it
(exit 2 for everything — declared expected pass, DD-0002c precedent; slice
d keeps them green honestly). Both imports resolve cleanly: red is
behavioural, never a collection error (DD-0002b lesson).

Out of scope (declared, DD-0004c.plan): the workspace-not-found rendering
(G6) needs a discovery-performing command (`check`/`trace`), which does not
exist until slice h — it belongs to slice g's argv tables, not here. The
check/trace/pack handler bodies are out of this slice's scope too (their
surface is slice g/h's); only the closed set they belong to is pinned.
"""

from __future__ import annotations

import argparse
import importlib.metadata
from collections.abc import Iterator
from pathlib import Path

import pytest

import dod.cli
import dod.init
from dod.cli import main
from dod.gates import _REGISTRY

# ---- section 1 — dispatch, version, usage errors (slice DD-0004c) ----

# Why: DD-0004g appends the check/trace argv tables beneath this banner
# (DD-0004.plan: "test_cli.py grows across c and g — DD-0001 precedent").


# Trace: DD-0004 §5 (G8)
def test_version_prints_distribution_version(capsys: pytest.CaptureFixture[str]) -> None:
    """`dod version` prints `importlib.metadata.version("definition-of-done")` and returns
    0 (§5 as amended by G8; distribution renamed to `definition-of-done`
    2027-01-02 per HLD-0004 F2 — single source = pyproject's `name`;
    src/ carries no `__version__` to read).

    Why read the expected string from the same metadata source: the test
    pins the wiring (the handler must consult the installed distribution),
    never a copy of the number, which would drift with every release.
    """
    code = main(["version"])
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out.strip() == importlib.metadata.version("definition-of-done")


# Trace: DD-0004 §1, §4
def test_init_dispatch_routes_cwd_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`init` routes to `cmd_init(args, ws_dir)` with `--cwd` as ws_dir
    (§1: "--cwd overrides the start directory (tests and CI runners use
    it)"; §4: cmd_init scaffolds "relative to ws_dir (the --cwd-overridden
    start directory; defaults to cwd)").

    Why patch both wiring points: §1 pins the handler signature but not
    where cli imports it from; a module-level `from dod.init import
    cmd_init` binding lives in dod.cli, a call-time import reads dod.init —
    patching both covers either legal wiring without pinning an unpinned
    import style. The asserted contract is the same either way: exactly one
    call, with ws_dir == the --cwd target, and main returns the handler's
    code. (--cwd's argv placement is pinned nowhere; the per-command form
    follows HLD-0001 §4's table convention of flags after the command.)
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws_dir: Path) -> int:
        calls.append((args, ws_dir))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_init", recorder, raising=False)
    monkeypatch.setattr(dod.init, "cmd_init", recorder)
    ws_dir = tmp_path / "ws"
    ws_dir.mkdir()

    code = main(["init", "--cwd", str(ws_dir)])

    assert code == 0
    assert len(calls) == 1
    assert calls[0][1] == ws_dir


# Trace: DD-0004 §1 (G1), HLD-0001 §4
@pytest.mark.parametrize("command", ["index", "explain", "gate", "report", "role"])
def test_out_of_set_commands_are_usage_errors(command: str) -> None:
    """The command tree is exactly `check`, `trace`, `init`, `pack`,
    `version` (G1 — HLD-0001 §4's closed table, "No other commands");
    `index`/`explain`/`role validate`/`report`/`gate` do not ship unless
    HLD §4 is amended (DD-0004 §1/§8 G1 — their library surfaces stay
    importable, never CLI rows), so each is a usage error → exit 2 (G2
    mapping; HLD-0001 §9.1: "argparse message, no run").
    """
    assert main([command]) == 2


# Trace: DD-0004 §6, HLD-0001 §4/§9.1
def test_flag_outside_table_is_usage_error_and_runs_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A flag outside the pinned surface is a usage error → exit 2 with no
    run (HLD-0001 §4: "Flags outside this table are usage errors"; §9.1:
    "argparse message, no run"). `--format` is the probe: G7 retired it
    (--json is the only output flag), so it belongs to no command.

    Why the recorder: "no run happens" must hold mechanism-free — the flag
    has to be rejected at parse time, before any handler dispatch. The
    recorder stands in for `cmd_check` (raising=False: it does not exist
    until slice d); if dispatch happened despite the bad flag, the exit
    code would not be 2 (the recorder returns 0; slice d's real handler
    stub would crash to 1 via §1's internal-bug path).
    """
    calls: list[argparse.Namespace] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace) -> int:
        calls.append(args)
        return 0

    monkeypatch.setattr(dod.cli, "cmd_check", recorder, raising=False)
    code = main(["check", "--format=json"])

    assert code == 2
    assert calls == []


# ---- section 2 — check/trace argv, usage, dispatch (slice DD-0004g) ----
#
# Why this section: DD-0004g (issue #21, part 2) appends the check/trace
# surface beneath section 1 (the file grows across slices — DD-0001
# precedent, DD-0004.plan taxonomy). Pinned here: G10's stage argv
# (positional group names from HLD-0001 §4's exact seven, default `all`,
# unknown values rejected — DD-0004 §8), §6's usage rows (flag-form
# `--stage`, `--json` on commands that do not take it, `--require`
# missing its value), G6's WS001 rendering, DD-0002 §3's TraceNotFound
# text, G2's trace exit mapping, §6's BrokenPipeError courtesy, and G4's
# pack refusal. Spec anchor: UC-0001 (all scenarios — the file header
# carries the anchor; @UC-0001-S6's refusal-by-name scenario is the one
# the WS001 test below cites, test_workspace.py's mapping precedent).
#
# Red state (declared, tests-first): `cmd_check`/`cmd_trace`/`cmd_pack`
# are slice-d stubs raising `NotImplementedError` (cmd_check/cmd_trace:
# "DD-0004h: ..."; cmd_pack: "DD-0006: ..." — stale attribution per
# ruling #30) — every
# behavioural test (WS001 rendering, TraceNotFound, trace exit codes,
# BrokenPipe, pack refusal, unknown-stage rejection) goes red through
# those stubs or their assertion paths; green arrives with slice h. The
# argparse-level tests pass today because slice d's parser already
# rejects what §6 pins (declared expected passes, DD-0002c precedent; h
# keeps them honest). Recorder tests (monkeypatched `cmd_check`/
# `cmd_trace`) pin argv → dispatch wiring only: no gate suite runs, and
# nothing here imports or requires `register_all` (a stub until
# DD-0003i).
#
# Deferred to the gate suite (declared, orchestrator constraint): the
# plan's fixture-workspace exit-code tables that need RUNNING gates
# (clean check → 0, FAIL-producing defect → 1, `--fix` post-fix
# reporting, check `--json`/text goldens, the UC-0001 pass/fail scenario
# fixtures) wait until `register_all` is live (DD-0003i); this slice
# pins the argv/usage/dispatch surface plus the stub-red rendering rows.
# The `--require` orphan/missing → exit-1 row is a gap for human: no doc
# pins which subtree defect triggers it (see the report), so it is not
# tested, not invented.


# Why constants, inline per file: STD-0001 forbids conftest.py, and both
# strings are pinned verbatim — WS001 by DD-0001 §2 ("pinned by tests,
# rendered directly by the CLI"), the hint by DD-0004 §8 G6.
WS001 = "No workspace found: no .dod/ or .git/ in this or any parent directory."
INIT_HINT = "Run 'dod init' to start one."


# Trace: DD-0004 §1 (G9)
@pytest.fixture(autouse=True)
def _restore_registry_and_flag() -> Iterator[None]:
    """Snapshot the gates registry and cli's registration flag before each
    test; restore both after.

    Why: h2 (1b893c1) wired register_all() into main()'s path (G9), so the
    first in-process main() call here fills the module-global registry with
    the 18 production checks and nothing clears it. pytest collects
    alphabetically, so this file runs before test_gates.py and
    test_collateral_checks.py — which assert exact registry contents — and
    they would see that pollution. STD-0001 §7 forbids conftest.py, so the
    isolation is file-local and mirrors test_gates.py's _restore_registry
    precedent (in-place restore keeps the list's identity). Resetting
    _checks_registered keeps h2's once-per-process flag honest against the
    restored registry: a True flag over an emptied registry would make
    later main() calls skip re-registration and silently run zero checks.
    """
    saved_registry = list(_REGISTRY)
    saved_flag = dod.cli._checks_registered
    yield
    _REGISTRY[:] = saved_registry
    dod.cli._checks_registered = saved_flag


# Trace: DD-0001 §2
def _make_workspace(root: Path) -> Path:
    """Create the complete `.dod/` marker at *root* (docs/ + specs/) and
    return *root*.

    Why complete: discovery (DD-0001 §2) accepts only a `.dod/` holding
    BOTH subdirectories — a half-built marker makes the walk keep going
    up, which would defeat the `--cwd` isolation these fixtures rely on.
    """
    (root / ".dod" / "docs").mkdir(parents=True)
    (root / ".dod" / "specs").mkdir(parents=True)
    return root


# Trace: DD-0002 §1
def _write(root: Path, rel: str, text: str) -> Path:
    """Write *rel* under *root*, creating parent dirs, and return its path.

    Why: tests build real trees under tmp_path (no filesystem mocking,
    STD-0001), and fixtures need nested paths (.dod/docs/) that do not
    exist yet, so the helper must create the whole chain.
    """
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# Trace: DD-0001 §3
def _md(id_: str, fields: dict[str, str], body: str) -> str:
    """Return a valid artifact document: `id:` plus *fields* in front matter.

    Why: TraceGraph.build (DD-0002 §1) admits nodes from the DD-0001
    loader's `id:` field and reads structured edges (a UC's `req:`) from
    the same front matter, so fixture artifacts must be real loadable
    documents, never stubs.
    """
    lines = [f"id: {id_}", *(f"{k}: {v}" for k, v in fields.items())]
    return "---\n" + "\n".join(lines) + "\n---\n" + body


# Trace: DD-0004 §1 (G2), HLD-0001 §3.3
def _resolved_trace_tree(root: Path) -> Path:
    """Populate a workspace whose REQ-0001 trace subtree fully resolves.

    Why this shape: REQ-0001 plus UC-0001 carrying `req: REQ-0001` give
    the one child its required parent edge (HLD-0001 §3.1 edge 1) and
    leave no edge dangling (DD-0002 §4) — the minimal tree with nothing
    for the exit-1 row (orphan/missing) to bite on, i.e. G2's "trace
    subtree resolves" fixture.
    """
    _make_workspace(root)
    _write(root, ".dod/docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(
        root,
        ".dod/docs/UC-0001.md",
        _md("UC-0001", {"req": "REQ-0001"}, "body text\n"),
    )
    return root


# Trace: DD-0004 §6
class _BrokenPipeStdout:
    """A stdout stand-in whose every write raises BrokenPipeError.

    Why a raising stand-in (§7's monkeypatched-stream hook): a closed
    pipe (``dod check | head``) makes the FIRST write raise, so any
    emission attempt — report or message — trips the contract: the
    output path must catch BrokenPipeError and exit 0 quietly (§6). The
    stand-in IS the assertion: writing without catching fails the test.
    """

    # Trace: UC-0001
    def write(self, text: str) -> int:
        raise BrokenPipeError

    # Trace: UC-0001
    def flush(self) -> None:
        # Why a no-op: on a real closed pipe the failure surfaces at the
        # first write; flush is never the trip point, so nothing here.
        pass


# ---- check argv (G10 + HLD-0001 §4's flags) ----


# Trace: DD-0004 §8 (G10), HLD-0001 §4
def test_check_defaults_to_stage_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """`dod check` with no stage argument runs the `all` group (G10:
    "default `all`"; HLD-0001 §4's `dod check [stage]` row).

    Why a recorder: the pin is the argv → dispatch wiring (the stage
    value reaches cmd_check as `all`), not the run itself — the check
    pipeline (and register_all, still a stub until DD-0003i) stays out
    of this tests-first slice. The recorder returns 0, so the returned
    code proves dispatch happened and main returned the handler's code
    (§1's "subcommand handlers are plain functions").
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_check", recorder)

    assert main(["check"]) == 0
    assert len(calls) == 1
    assert calls[0][0].stage == "all"


# Trace: DD-0004 §8 (G10), HLD-0001 §4
@pytest.mark.parametrize("stage", ["req", "uc", "spec", "design", "code", "collateral", "all"])
# Trace: UC-0001
def test_check_accepts_the_seven_group_names(stage: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each of HLD-0001 §4's seven group names parses and dispatches to
    cmd_check carrying that stage value (G10 — positional group names;
    the name → AGENTS-stage-number mapping is cmd_check's job in slice
    h, never the parser's).

    Why exactly these seven: G10 pins the accepted set to HLD §4's exact
    list; anything else is a usage error (tested below). Why the
    recorder: same wiring-only pin as the default test — §8's mapping
    table is context for h, not argv surface.
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_check", recorder)

    assert main(["check", stage]) == 0
    assert len(calls) == 1
    assert calls[0][0].stage == stage


# Trace: HLD-0001 §4, DD-0004 §2
def test_check_fix_and_json_flags_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    """`--fix` and `--json` are check's repair/output flags (HLD-0001
    §4's table; §2's pipeline reads both off args) and dispatch through
    the parser to cmd_check.

    Why assert parsed values and not behaviour: the behaviours (`--fix`
    re-run + post-fix reporting §2; `--json` render_json §3) belong to
    slice h's pipeline; this slice pins only that the flags exist on
    check and reach the handler. HLD §4's table is exhaustive, so any
    other output-flag spelling (e.g. `--format`, retired by G7) is a
    usage error — section 1's out-of-table test.
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_check", recorder)

    assert main(["check", "--fix", "--json"]) == 0
    assert len(calls) == 1
    assert calls[0][0].fix is True
    assert calls[0][0].json is True


# Trace: DD-0004 §1
def test_check_cwd_overrides_start_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--cwd` overrides the start directory check discovers from (§1:
    "workspace discovery happens once per command; --cwd overrides the
    start directory (tests and CI runners use it)"), mirroring section
    1's init routing pin.

    Why the recorder carries ws_dir: discovery itself is slice h's (its
    WS001 rendering is tested below); what this slice pins is the argv
    contract — the --cwd target arrives at cmd_check as the start
    directory, already a Path (§1: "no argparse types past this layer" —
    the dispatch layer owns the argv → Path conversion).
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_check", recorder)
    ws_dir = tmp_path / "ws"
    ws_dir.mkdir()

    assert main(["check", "--cwd", str(ws_dir)]) == 0
    assert len(calls) == 1
    assert calls[0][1] == ws_dir


# ---- check usage (§6) ----


# Trace: DD-0004 §6 (G10), HLD-0001 §4
def test_check_stage_flag_form_is_usage_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Flag-form stage (`--stage req`) is a usage error → exit 2 with no
    run (DD-0004 §6: "argparse error, exit 2 — HLD §4 pins stage as a
    positional to check; G10 resolved 2026-12-20 (§8): positional group
    names, so flag-form is rejected by construction").

    Why the recorder: "no run happens" must hold mechanism-free — the
    flag has to be rejected at parse time, before any handler dispatch
    (section 1's out-of-table-flag test, same shape).
    """
    calls: list[argparse.Namespace] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace) -> int:
        calls.append(args)
        return 0

    monkeypatch.setattr(dod.cli, "cmd_check", recorder)
    code = main(["check", "--stage", "req"])

    assert code == 2
    assert calls == []


# Trace: DD-0004 §6/§8 (G10)
@pytest.mark.parametrize("value", ["banana", "0"])
def test_check_unknown_stage_value_is_usage_error(value: str) -> None:
    """A stage value outside the seven group names is rejected → exit 2
    (G10: "Unknown values: argparse `choices` rejection → exit 2 (§6)";
    §6's row: "Stage value outside the seven group names → argparse
    `choices` rejection, exit 2 — same path as flag-form").

    Why written to the contract, not to today's parser: slice d parses
    the positional as a plain string (G10 was open when d landed), so
    today this dispatches to the cmd_check stub and raises
    NotImplementedError — a declared red. When h lands the `choices`
    mapping, argparse rejects the value at parse time and the same
    assertion turns green.

    Why no recorder: the test must run the REAL parser + handler — a
    stand-in would swallow the rejection it exists to pin.
    Why "0" besides "banana": G10 rejected positional stage NUMBERS — a
    numeric value must fail as an unknown group name, never parse.
    """
    assert main(["check", value]) == 2


# ---- discovery rendering (§6, G6) — both discovery commands ----


# Trace: DD-0004 §6 (G6), DD-0001 §2 — @UC-0001-S6
@pytest.mark.parametrize("command", ["check", "trace"])
def test_non_workspace_exits_2_with_ws001_and_init_hint(
    command: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Outside any workspace the command exits 2 rendering WS001 verbatim
    (DD-0001 §2, test-pinned) plus the next-step line
    `Run 'dod init' to start one.` (G6; HLD-0001 §4: "exit 2 with a hint
    to run `dod init`"; §9.1's environment-error row: message + fix
    hint, no partial report).

    Why both commands: §1 makes workspace discovery global behavior —
    "workspace discovery happens once per command" — and §6's
    workspace-not-found row is command-agnostic, so check and trace
    render the same refusal (HLD §4's sentence names check; the generic
    §1/§6 pins extend it to trace).

    Why tmp_path bare: no `.dod/` or `.git/` exists anywhere up the
    chain (pytest's tmp root lives under the system temp tree), so
    discovery (DD-0001 §2) must fail; `--cwd` routes the walk at this
    leaf instead of the test session's own cwd (§1's tests-and-CI use).

    Why the assertion reads out + err together: §6 pins the TEXT, not
    the stream — accepting either avoids pinning an unpinned detail.

    Red state: today cmd_check/cmd_trace are stubs that raise before
    discovery, so the rendering fails behaviourally (declared; slice h
    lands discovery + the WS001/G6 rendering).
    """
    code = main([command, "--cwd", str(tmp_path)])
    captured = capsys.readouterr()

    assert code == 2
    rendered = captured.out + captured.err
    assert WS001 in rendered
    assert INIT_HINT in rendered


# ---- trace argv (HLD-0001 §4) ----


# Trace: DD-0004 §1, HLD-0001 §4
def test_trace_bare_dispatches_to_cmd_trace(monkeypatch: pytest.MonkeyPatch) -> None:
    """`dod trace` with no flags is valid argv and dispatches to
    cmd_trace (§1's handler table: `cmd_trace(args, ws) -> int`).

    Why pin dispatch only: the plain-forest rendering is HLD §3.3's
    territory, not argv surface — and the rendering shape is a recorded
    gap (DD-0004g.plan's inventory: "not tested, not invented"; h.plan
    carries it until the human pins it). The recorder keeps this test
    honest about what IS pinned: bare trace reaches its handler.
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_trace", recorder)

    assert main(["trace"]) == 0
    assert len(calls) == 1


# Trace: DD-0004 §1, HLD-0001 §4
def test_trace_require_carries_the_id(monkeypatch: pytest.MonkeyPatch) -> None:
    """`--require REQ-xxxx` parses and reaches cmd_trace with the id
    (HLD-0001 §4's trace row; DD-0004 §1: "`--require REQ-xxxx` — that
    REQ's subtree only").

    Why the id string only: what the handler DOES with the id (resolve
    via HLD §3.3's coverage / DD-0002 §1's reachable, render, exit) is
    slice h's behaviour, pinned by the TraceNotFound and exit-code tests
    below — never re-pinned here as parser facts.
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_trace", recorder)

    assert main(["trace", "--require", "REQ-0001"]) == 0
    assert len(calls) == 1
    assert calls[0][0].require == "REQ-0001"


# Trace: DD-0004 §1, HLD-0001 §4
def test_trace_json_flag_is_parsed(monkeypatch: pytest.MonkeyPatch) -> None:
    """`--json` is a trace flag (HLD-0001 §4's row; G7: `--json` exists
    on check/trace only) and parses to a boolean on args.

    Why a boolean pin: G7 resolved `--json` as a store-true flag (the
    `--format=` value form is retired); the JSON rendering itself
    (DD-0002 §3's shape) is slice h's, not argv surface.
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_trace", recorder)

    assert main(["trace", "--json"]) == 0
    assert len(calls) == 1
    assert calls[0][0].json is True


# Trace: DD-0004 §1
def test_trace_cwd_overrides_start_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--cwd` overrides the start directory trace discovers from (§1's
    global behavior), the trace mirror of section 1's init pin and the
    check pin above.

    Why it matters for trace specifically: every trace behaviour test
    below routes the fixture workspace through `--cwd` — the same
    mechanism, so the routing is pinned once per command rather than
    assumed.
    """
    calls: list[tuple[argparse.Namespace, Path]] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws: Path) -> int:
        calls.append((args, ws))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_trace", recorder)
    ws_dir = tmp_path / "ws"
    ws_dir.mkdir()

    assert main(["trace", "--cwd", str(ws_dir)]) == 0
    assert len(calls) == 1
    assert calls[0][1] == ws_dir


# ---- trace usage (§6, HLD-0001 §9.1) ----


# Trace: HLD-0001 §4, DD-0004 §6
def test_trace_require_without_value_is_usage_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`--require` takes exactly one value (HLD-0001 §4:
    `dod trace [--require REQ-xxxx]`); missing its argument is an
    argparse usage error → exit 2 with no run (§9.1: "argparse message,
    no run").

    Why the recorder: the same mechanism-free "no run" proof as section
    1's out-of-table-flag test — parse-time rejection, dispatch never
    reached.
    """
    calls: list[argparse.Namespace] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace) -> int:
        calls.append(args)
        return 0

    monkeypatch.setattr(dod.cli, "cmd_trace", recorder)
    code = main(["trace", "--require"])

    assert code == 2
    assert calls == []


# ---- trace --require behaviour (DD-0004 §1, HLD-0001 §3.3/§4) — RED ----


# Trace: DD-0004 §1/§6, DD-0002 §3
def test_trace_require_unknown_id_renders_trace_not_found_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`dod trace --require REQ-9999` against a graph that does not hold
    it exits 2 rendering DD-0002 §3's exact sentence (DD-0004 §6:
    "TraceNotFound renders DD-0002 §3's exact text (→ exit 2, §1)"; G2
    maps it to usage/environment → 2).

    Why a fixture workspace: TraceNotFound is a graph-level answer —
    the command must first discover the workspace and build the graph
    (DD-0002 §1) for the id to be "unknown" at all. The resolved tree
    holds REQ-0001, so REQ-9999 has no node; the sentence's id slot
    takes the queried id (DD-0002 §3's example uses 'UC-0099'; the
    shape is what §3 pins, and the library's message parameterises the
    id — read-only evidence, never imported here: the pin is the CLI's
    rendered text).

    Why not assert the closest-ids tail: §3 pins the rendered sentence;
    the difflib closest-ids listing is library-side formatting, not CLI
    golden territory.

    Red state: cmd_trace is a stub raising before discovery — declared
    red; h lands the rendering.
    """
    ws = _resolved_trace_tree(tmp_path)
    code = main(["trace", "--require", "REQ-9999", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 2
    assert (
        "no node 'REQ-9999' — no matching node in the graph. Check the "
        "id, or run 'dod trace' to see what the graph contains." in captured.out + captured.err
    )


# Trace: DD-0004 §1 (G2), HLD-0001 §3.3/§4
def test_trace_require_resolvable_req_exits_0(tmp_path: Path) -> None:
    """`dod trace --require REQ-0001` on the resolved fixture exits 0:
    G2's exit table gives trace "0 | no FAILs | ... trace subtree
    resolves", and HLD-0001 §4's trace row: "0 no forward orphans
    (subtree resolves)".

    Why this fixture is "resolved": the tree's only child (UC-0001)
    carries its required parent edge (`req: REQ-0001`, HLD §3.1 edge 1)
    and no edge dangles (DD-0002 §4) — the minimal tree with nothing
    for the exit-1 row (orphan/missing) to bite on.

    Red state: cmd_trace stub — declared red; h resolves via the pinned
    query surface (HLD §3.3's coverage / DD-0002 §1's reachable) and
    returns 0 on a resolving subtree.
    """
    ws = _resolved_trace_tree(tmp_path)

    assert main(["trace", "--require", "REQ-0001", "--cwd", str(ws)]) == 0


# ---- §6 output courtesy (BrokenPipeError) — RED ----


# Trace: DD-0004 §6/§7
def test_check_with_closed_stdout_exits_0_quietly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With stdout closed (`dod check | head`), the output path catches
    BrokenPipeError and exits 0 quietly — no message, none wanted (§6's
    row; §7's monkeypatched-stream hook; the standard CLI courtesy).

    Why a raising stand-in: a closed pipe makes the FIRST write raise,
    so any emission attempt trips the contract; an implementation that
    writes without catching fails here, one that catches returns 0 (§6)
    — the stand-in IS the assertion (see _BrokenPipeStdout).

    Why the resolved-tree fixture: the command must reach the output
    stage at all — discovery succeeds, the suite runs, emit hits the
    dead stream. No gate findings are asserted: the BrokenPipe row is
    about the output path, whatever the results.

    Red state: cmd_check stub raises before any output — declared red;
    h catches in the output path.
    """
    import sys

    ws = _resolved_trace_tree(tmp_path)
    monkeypatch.setattr(sys, "stdout", _BrokenPipeStdout())

    assert main(["check", "--cwd", str(ws)]) == 0


# ---- --json scope (G7, §6) ----


# Trace: DD-0004 §6 (G7), HLD-0001 §4
@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["init", "--json"], id="init"),
        pytest.param(["pack", "collateral.md", "--json"], id="pack"),
        pytest.param(["version", "--json"], id="version"),
    ],
)
# Trace: UC-0001
def test_json_flag_on_commands_without_it_is_usage_error(
    argv: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--json` exists on check/trace only (G7; HLD-0001 §4's table is
    exhaustive); passing it to init/pack/version is an argparse usage
    error → exit 2 (§6's row: "argparse error, exit 2 (G7 — `--json`
    exists on `check`/`trace` only)").

    Real today: slice d's tree gives `--json` to check/trace alone, so
    argparse rejects all three at parse time (declared expected pass,
    DD-0002c precedent).

    Why the bare exit-2 shape: the rejection is parse-time by
    construction — section 1's out-of-set-command test pins the same
    shape. Why the cmd_init recorder on every parametre: defence in
    depth — if the parser ever regressed to accept `--json` on init,
    dispatch would scaffold into the test session's cwd (the repo
    root); the recorder intercepts, keeps the regression a clean
    assertion failure, and writes nothing anywhere. (pack and
    version need no stand-in: a stubbed pack raises loudly, a printed
    version returns 0 — both fail the assertion without side effects.)
    """
    calls: list[argparse.Namespace] = []

    # Trace: UC-0001
    def recorder(args: argparse.Namespace, ws_dir: Path) -> int:
        calls.append((args, ws_dir))
        return 0

    monkeypatch.setattr(dod.cli, "cmd_init", recorder)

    assert main(argv) == 2
    assert calls == []


# ---- pack dispatch (DD-0007 §5) — RED ----
#
# Why this section: DD-0004's G4 honest-refusal test pinned the STUB era
# ("pack audit lands with DD-0007" + exit 2, unconditional). DD-0007 §5
# supersedes the premise: when the real handler lands, the amendment
# "replaces 'refuses unconditionally' with the audit's real verdicts"
# (Golden Rule: contract → test → code). DD-0007g lands that amendment
# test-first: these tests pin the CLI-level audit contract — every exit
# class (0/1/2) reaches the terminal through `dod pack` itself, with the
# §4/§9.3 findings on stdout (flag 7). The audit's internals (exact §4
# texts byte-for-byte, claim ordering, id-map rules) stay test_pack.py's
# pins; messages here are asserted by MARKER substring — the full texts
# are pinned once, in test_pack.py (slice e), and re-pinning them would
# be triple maintenance.
#
# Red state (declared, tests-first): cmd_pack is still the honest-refusal
# stub (8cba8ae) — stderr refusal + exit 2, no discovery, no audit. Every
# test below fails behaviourally (wrong exit code, or the stub's refusal
# in place of the pinned finding), never a collection or fixture error.
# Green arrives with slice h (cmd_pack → discovery + audit_pack dispatch,
# DD-0007 §5).
#
# Fixture note: the CLI requires the `.dod/` layout (discovery, DD-0001
# §2), so fixtures use _make_workspace — ws.docs_dir is .dod/docs,
# evidence joins under ws.root (tmp_path), and collateral entries live at
# .dod/docs/collateral/entries.md (load_collateral's sorted *.md glob,
# DD-0005 §5): the same shape test_pack.py's _audit_setup builds for the
# root layout.


# Trace: DD-0007 §5 (amends DD-0004 §1 G4's refusal test)
def test_pack_grounded_pass_exits_0_with_empty_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`dod pack <file>` runs the real audit: a pack whose claims all
    resolve exits 0 with empty stdout (DD-0007 §3.3 — the deliverable
    verdict; a passing pack prints nothing).

    Why this test exists (amendment record): it REPLACES
    test_pack_refuses_until_dd0007_lands, which pinned DD-0004's G4
    honest refusal ("pack audit lands with DD-0007" + exit 2,
    unconditional) for the stub era. DD-0007 §5: when the real handler
    lands, that premise is superseded — the amendment "replaces
    'refuses unconditionally' with the audit's real verdicts", and the
    stub's message dies with the stub.

    Why a fully grounded fixture: one claim citing COL-0001 whose ENTRY
    evidence resolves (evidence.md under ws.root — flag 4 resolves the
    source entry, never the comment's Evidence: text) plus one
    [unverified] claim; both pass, so exit 0 and NOTHING on stdout
    (§3.3: one line per OFFENDING claim, in order, no summary). The
    entry + evidence file make the pass real, not vacuous — the
    zero-claims vacuous pass is test_pack.py's pin (flag 2).

    Red state: cmd_pack is still the honest-refusal stub (8cba8ae) —
    exit 2 + stderr refusal; the exit-code assert fails behaviourally.
    """
    ws = _make_workspace(tmp_path)
    _write(
        ws,
        ".dod/docs/collateral/entries.md",
        "+++\nid: COL-0001\nevidence: evidence.md\n+++\n",
    )
    _write(ws, "evidence.md", "evidence\n")
    _write(
        ws,
        "pack.md",
        "# Release pack\n\n"
        "- Gate checks run fully offline.\n"
        "  <!-- Collateral: COL-0001; Evidence: evidence.md -->\n"
        "- A demo claim pending verification. [unverified]\n",
    )
    code = main(["pack", str(ws / "pack.md"), "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out == ""


# Trace: DD-0007 §3.3 (exit 1 — the refuse verdict)
def test_pack_ungrounded_claim_exits_1_with_finding_on_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A pack with one ungrounded claim exits 1 and prints the §4 finding
    on STDOUT (DD-0007 §3.3, flag 7: the audit report is the command's
    product; the exit code carries the verdict).

    Why marker-substring: the §4 texts are byte-pinned in test_pack.py
    (slice e) — re-pinning them here would be triple maintenance. The
    CLI-level contract is only that the finding REACHES stdout through
    the command; "claim is ungrounded" is §4's ungrounded-row marker.

    Red state: the stub exits 2 with its stderr refusal — wrong code and
    no finding on stdout; behavioural red either way.
    """
    ws = _make_workspace(tmp_path)
    _write(ws, "pack.md", "# Release pack\n\n- Gate checks run offline.\n")
    code = main(["pack", str(ws / "pack.md"), "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 1
    assert "claim is ungrounded" in captured.out


# Trace: DD-0007 §3.1 (exit 2 — the file-not-found row)
def test_pack_missing_file_exits_2_with_not_found_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`dod pack` on a nonexistent file exits 2 with the §9.3 not-found
    text (DD-0007 §3.1/§4's first row; HLD-0002 §5: "nonexistent/
    unparseable pack → exit 2") and says NOTHING about claims (§3.3 —
    a pack that is not a pack is not audited).

    Why the workspace still exists: §5's handoff discovers FIRST (WS001
    → exit 2), then audits — without a workspace this test would pin
    WS001, not the file-not-found row (pinned separately below).

    Red state: the stub's exit 2 matches by coincidence (every refusal
    is 2) but carries no §4 message on stdout — the marker assert fails
    behaviourally.
    """
    ws = _make_workspace(tmp_path)
    code = main(["pack", str(tmp_path / "nope.md"), "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 2
    assert "pack file not found" in captured.out


# Trace: DD-0007 §3.1 (exit 2 — the no-H1 row, flag 2)
def test_pack_without_h1_exits_2_with_not_a_pack_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file whose first line is not an H1 exits 2 with the §4 "not a
    collateral pack" text (DD-0007 §3.1, flag 2) and NOTHING about
    claims (§3.3).

    Why the fixture carries a would-pass claim: the file's single
    [unverified] claim would PASS a real audit — proving "not audited"
    means the no-H1 row fires before any claim judgement, not that the
    claim happened to be fine.

    Red state: stub exit 2 by coincidence, no §4 marker on stdout —
    behavioural red.
    """
    ws = _make_workspace(tmp_path)
    _write(ws, "pack.md", "Just prose, no title.\n\n- A claim. [unverified]\n")
    code = main(["pack", str(ws / "pack.md"), "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 2
    assert "not a collateral pack" in captured.out
    assert "claim" not in captured.out


# Trace: DD-0007 §5 (flag 6 — the path is passed as given)
def test_pack_file_path_is_as_given_not_workspace_rooted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A RELATIVE pack path resolves against the PROCESS cwd, not against
    the discovered workspace (DD-0007 §5, flag 6: "--cwd moves discovery,
    not the audited file's base").

    Why this fixture distinguishes: the file exists at the workspace root
    (a real, passing pack), but the command runs from the test session's
    cwd — the repo root, which holds no such path (verified 2026-12-24) —
    so the as-given contract reaches the audit's not-found row: exit 2 +
    the §4 message. A handler that rebased args.file onto ws.root would
    FIND and audit the file (exit 0) and fail this test.

    Red state: the stub's exit 2 matches by coincidence but its stderr
    refusal carries no §4 marker — behavioural red.
    """
    ws = _make_workspace(tmp_path)
    _write(
        ws,
        "marketing/packs/release-v9.md",
        "# Release pack\n\n- A claim. [unverified]\n",
    )
    code = main(["pack", "marketing/packs/release-v9.md", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 2
    assert "pack file not found" in captured.out


# Trace: DD-0004 §1 (G6), DD-0007 §5 — @UC-0001-S6
def test_pack_outside_workspace_exits_2_with_ws001(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Outside any workspace `dod pack <file>` exits 2 rendering WS001
    verbatim plus the init hint (G6; DD-0007 §5 pins pack's handoff as
    "WS001 → exit 2, their rendering" — the same refusal check/trace
    render).

    Why a separate test from the check/trace parametrize: pack's argv
    REQUIRES the file positional (HLD-0001 §4's closed tree), so the
    bare `[command, --cwd]` argv shape does not parse for pack.
    Discovery still runs first (§1: once per command; §5 lists it before
    the audit call), so the refusal fires even for a file that does not
    exist.

    Red state: the stub never discovers — it prints its refusal and
    returns 2 with no WS001; behavioural red until slice h.
    """
    code = main(["pack", str(tmp_path / "pack.md"), "--cwd", str(tmp_path)])
    captured = capsys.readouterr()

    assert code == 2
    rendered = captured.out + captured.err
    assert WS001 in rendered
    assert INIT_HINT in rendered


# ---- section 3 — plain `dod trace` rendering (DD-0004 g-extension) ----
#
# Why this section: the plain-trace shape was pinned and human-approved
# as-is 2026-12-18 (`190c938`; HLD-0001 §3.3/§4 + DD-0004 §8's record), but
# slice g shipped its plain-trace coverage DISPATCH-ONLY (g's gap note 5 —
# the rendering "waits on a human pin"; the pin landed, the tests never
# did). Slice h never writes tests (its DoD), so this test-first increment
# lands BEFORE h implements — the e-extension precedent; DD-0004.plan's
# work state (2026-12-22) queues exactly this. Pinned here, every assertion
# tracing to a contract line: the forward trace forest rooted at every
# discovered REQ, trees sorted by REQ id (§3.3); `ID (kind)` node lines,
# 2-space indent per level, siblings sorted by id (§3.3); `ID (see <req-id>)`
# back-references with no duplicated subtrees (§3.3); the `unattached:` tail
# listing forward orphans and naming each missing parent (§3.3); isolated
# nodes JSON-only and exit-neutral (§3.3); exit 0/1/2 by orphans (§4 row +
# G15's §4-wins reading: exit 1 = orphan/missing, exit 2 = env); `--json` =
# {schema_version: 1, nodes, edges, orphans} with sorted keys (§3.3 +
# DD-0004 §8's record + §1).
#
# Red state (declared, tests-first): every test dispatches the REAL
# `dod trace` against a fixture workspace, so each fails behaviourally on
# the slice-d stub's `NotImplementedError("DD-0004h: cmd_trace (DD-0004 §1)")`
# raised inside `main` — red via the stub, never a collection error, never a
# fixture error (the fixtures reuse section 2's builders: `_make_workspace`,
# `_write`, `_md`, `_resolved_trace_tree`). Green arrives with slice h.
#
# Scope note: trace builds over DD-0002 §1's read-only graph API only — none
# of these tests touch the gate registry or `register_all` (a stub until
# DD-0003i; h's plan step 3 keeps trace off it entirely).
#
# Gaps for human (declared, never invented — the fixtures stay off all of
# them): (1) blank lines / separators between trees, and whether an EMPTY
# orphan tail prints its header, are pinned nowhere — the forest assertions
# below are ordered subsequences of the exact pinned lines, never
# full-output equality; (2) the `unattached:` entry grammar (how an orphan
# and its missing parent share a line) is unpinned — asserted as the
# `unattached:` header plus the id substrings §3.3 names ("lists the forward
# orphans … naming each missing parent"); (3) the element shape inside the
# JSON `nodes`/`edges`/`orphans` arrays is unpinned (DD-0004 §8 freezes the
# top-level keys only) — asserted as key set + schema_version + sortedness +
# array-ness, with the isolated node pinned as an id substring; (4) a
# zero-edge (isolated) node read against §3.3's forward-orphan definition
# ("nodes missing a required parent edge") is textually ambiguous — but
# §3.3's isolated-node carve-out ("never affect the exit code") and DD-0002
# §1's orphan definition ("zero edges of any type") support the reading
# pinned here: a forward orphan cites a parent that is MISSING (a dangling
# edge), an isolated node cites nothing and is JSON-only/exit-neutral; the
# isolated-node tests below pin that reading; (5) a mid-chain break (an edge
# whose target exists but hangs below no REQ) has no missing parent to name —
# §3.3 does not say whether such a node joins the tail; no fixture builds
# one.


# Trace: HLD-0001 §3.3
def _assert_lines_in_order(rendered: str, expected: list[str]) -> None:
    """Assert *expected*'s exact lines appear in *rendered* in order.

    Why a subsequence and not full-output equality: §3.3 pins the node line
    (`ID (kind)`), the 2-space indent per level, the sibling and tree
    ordering, and the `unattached:` tail — but it pins nothing about blank
    lines, separators, or an empty tail's header (gap note 1 above).
    Equality would pin those unpinned details; the subsequence pins exactly
    what the contract pins.
    """
    lines = rendered.splitlines()
    cursor = 0
    for line in expected:
        assert line in lines, f"expected forest line {line!r} never rendered"
        cursor = lines.index(line, cursor) + 1


# Trace: DD-0004 §1 (G2), HLD-0001 §3.3/§4
def test_plain_trace_renders_forest_rooted_at_req_with_sorted_siblings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Plain `dod trace` on the resolved fixture renders one tree per REQ:
    the REQ root, then its UC children as `ID (kind)` lines at 2-space
    indent, siblings sorted by id — and exits 0 (§4's trace row: "0 no
    forward orphans (subtree resolves)"; §3.3: "Exit 0 = no forward
    orphans").

    Why extend `_resolved_trace_tree` with UC-0002: one child cannot
    observe sibling sorting; two UCs under the same REQ pin "siblings sorted
    by id" (§3.3) — UC-0001 renders before UC-0002.

    Red state: the cmd_trace stub raises before rendering — declared red; h
    lands the forest.
    """
    ws = _resolved_trace_tree(tmp_path)
    _write(
        ws,
        ".dod/docs/UC-0002.md",
        _md("UC-0002", {"req": "REQ-0001"}, "body text\n"),
    )

    code = main(["trace", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 0
    _assert_lines_in_order(
        captured.out,
        ["REQ-0001 (REQ)", "  UC-0001 (UC)", "  UC-0002 (UC)"],
    )


# Trace: HLD-0001 §3.3/§4
def test_plain_trace_one_tree_per_req_ordered_by_req_id(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Multiple REQs render one tree each, trees ordered by REQ id (§3.3:
    "rooted at every discovered REQ, sorted by REQ id: one tree per REQ"),
    all resolving → exit 0 (§4 row).

    Why three REQs with one UC each: the ordering pin is only meaningful
    with more than one tree, and each UC's exclusive parent edge
    (`req: REQ-000N`) keeps every node in exactly one tree — no
    back-reference can mask a mis-ordered root.

    Red state: stub — declared red.
    """
    _make_workspace(tmp_path)
    for n in ("0001", "0002", "0003"):
        _write(tmp_path, f".dod/docs/REQ-{n}.md", _md(f"REQ-{n}", {}, "body text\n"))
        _write(
            tmp_path,
            f".dod/docs/UC-{n}.md",
            _md(f"UC-{n}", {"req": f"REQ-{n}"}, "body text\n"),
        )

    code = main(["trace", "--cwd", str(tmp_path)])
    captured = capsys.readouterr()

    assert code == 0
    _assert_lines_in_order(
        captured.out,
        [
            "REQ-0001 (REQ)",
            "  UC-0001 (UC)",
            "REQ-0002 (REQ)",
            "  UC-0002 (UC)",
            "REQ-0003 (REQ)",
            "  UC-0003 (UC)",
        ],
    )


# Trace: HLD-0001 §3.3
def test_plain_trace_shared_node_back_reference_no_duplicated_subtree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A node already printed under an earlier REQ shows `ID (see <req-id>)`
    on its later tree (§3.3, format verbatim), and its subtree is NOT
    re-rendered ("no duplicated subtrees"): SPEC-0001 — UC-0001's only
    child — renders exactly once in the whole output, under the first tree.
    Every edge resolves (two prose uc_covers_req edges + one
    spec_implements_uc edge) → exit 0 (§4 row).

    Why the fixture shape: UC-0001 carries NO `req:` field — its two parent
    edges come from its body prose citing both REQs (DD-0002 §1: prose
    citations are legality-filtered, UC → REQ is legal), so the node truly
    sits under two trees and the second occurrence is the pinned
    back-reference. SPEC-0001 (`# id:`/`# uc:` header per DD-0002 §2) gives
    the shared node a child — what makes "no duplicated subtrees"
    observable at all.

    Red state: stub — declared red.
    """
    _make_workspace(tmp_path)
    _write(tmp_path, ".dod/docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(tmp_path, ".dod/docs/REQ-0002.md", _md("REQ-0002", {}, "body text\n"))
    _write(
        tmp_path,
        ".dod/docs/UC-0001.md",
        _md("UC-0001", {}, "covers REQ-0001 and REQ-0002\n"),
    )
    _write(
        tmp_path,
        ".dod/specs/UC-0001.feature",
        "# ---\n# id: SPEC-0001\n# uc: UC-0001\n# ---\n\nFeature: shared\n",
    )

    code = main(["trace", "--cwd", str(tmp_path)])
    captured = capsys.readouterr()

    assert code == 0
    _assert_lines_in_order(
        captured.out,
        [
            "REQ-0001 (REQ)",
            "  UC-0001 (UC)",
            "    SPEC-0001 (SPEC)",
            "REQ-0002 (REQ)",
            "  UC-0001 (see REQ-0001)",
        ],
    )
    lines = captured.out.splitlines()
    assert lines.count("    SPEC-0001 (SPEC)") == 1  # no duplicated subtree


# Trace: HLD-0001 §3.3/§4
def test_plain_trace_unattached_tail_lists_orphan_and_missing_parent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A UC citing a missing REQ (`req: REQ-9999` — a dangling parent edge,
    DD-0002 §4: kept and flagged) is a forward orphan: §3.3's tail rule
    renders it in an `unattached:` section — verbatim header — that "lists
    the forward orphans above, naming each missing parent", so both the
    orphan id (UC-0002) and the missing parent (REQ-9999) appear, while the
    resolvable part of the forest still renders.

    Why substrings and not the entry line: §3.3 pins the `unattached:`
    header and WHAT the section must name (each missing parent) but not the
    entry grammar (gap note 2 above) — header + the two ids are the pinned
    surface; the line shape is h's free choice.

    Red state: stub — declared red. (The exit-1 companion pin lives in the
    next test — one behavior per test.)
    """
    ws = _resolved_trace_tree(tmp_path)
    _write(
        ws,
        ".dod/docs/UC-0002.md",
        _md("UC-0002", {"req": "REQ-9999"}, "body text\n"),
    )

    main(["trace", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert "unattached:" in captured.out
    assert "UC-0002" in captured.out  # the forward orphan is listed
    assert "REQ-9999" in captured.out  # its missing parent is named
    _assert_lines_in_order(captured.out, ["REQ-0001 (REQ)", "  UC-0001 (UC)"])


# Trace: HLD-0001 §4, DD-0004 §1 (G2/G15)
def test_plain_trace_forward_orphan_exits_1(tmp_path: Path) -> None:
    """A forward orphan in the forest exits 1: HLD-0001 §4's trace row
    ("1 orphan/missing") read through G15's §4-wins ruling (exit 1 =
    orphan/missing; DD-0004 §8). The fixture's defect is a DD whose `hld:`
    cites a missing HLD-9999 — §3.3's own forward-orphan example ("a DD
    with no resolvable hld:"), a dangling edge per DD-0002 §4 — alongside a
    fully resolving REQ→UC chain, so the exit cannot be credited to the
    resolvable part.

    Why a DD/HLD orphan and not the UC/REQ shape above: the exit rule is
    kind-agnostic (§3.3: "1 = ≥1 forward orphan"); a second kind proves the
    trigger is the defect, not the fixture's particular ids.

    Red state: stub — declared red; h returns 1 on forest orphans.
    """
    ws = _resolved_trace_tree(tmp_path)
    _write(
        ws,
        ".dod/docs/DD-0001.md",
        _md("DD-0001", {"hld": "HLD-9999"}, "body text\n"),
    )

    assert main(["trace", "--cwd", str(ws)]) == 1


# Trace: HLD-0001 §3.2/§3.3
def test_plain_trace_omits_isolated_nodes_from_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A UC with no edges at all (no `req:` field, no id cited in its body —
    §3.2's "a file with no extractable IDs is a node with no edges") is an
    ISOLATED node: it appears only in `--json` and never affects the exit
    code (§3.3) — so plain text omits it entirely, and the command still
    exits 0 (no forward orphans; per the banner's gap note 4 reading, an
    isolated node is not one).

    Why the assertion is an absence + an exit: both halves of §3.3's
    isolated-node sentence are pinned ("appear only in --json" / "never
    affect the exit code"); the resolvable tree still renders around them.

    Red state: stub — declared red.
    """
    ws = _resolved_trace_tree(tmp_path)
    _write(ws, ".dod/docs/UC-0002.md", _md("UC-0002", {}, "body text\n"))

    code = main(["trace", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 0
    assert "UC-0002" not in captured.out
    _assert_lines_in_order(captured.out, ["REQ-0001 (REQ)", "  UC-0001 (UC)"])


# Trace: DD-0004 §1/§8, HLD-0001 §3.3
def test_plain_trace_json_sorted_keys_schema_and_isolated_nodes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`dod trace --json` emits {"schema_version": 1, "nodes": [...],
    "edges": [...], "orphans": [...]} — exactly those four top-level keys
    (DD-0004 §8's record + §1), schema_version frozen at 1, keys SORTED in
    the serialized text (§3.3 + HLD-0001 §9.2), the three payload keys
    arrays, and the isolated node present (id substring — the element shape
    inside nodes/edges/orphans is unpinned, banner gap note 3) — and exits
    0 (the isolated node never affects the exit; no forward orphans).

    Why parse rather than golden: the top-level shape is the frozen public
    surface (additive-only), the element shape is not — parsing pins the
    former exactly and the substring the latter's presence without
    inventing a schema. G16 puts data on stdout ("stdout stays clean for
    data"), so the JSON is read from captured.out alone.

    Red state: stub — declared red; h emits the shape.
    """
    # Local import: keeps this slice's diff append-only (section 1's import
    # block stays byte-identical) — the in-test-import precedent is the
    # `import sys` in the BrokenPipe test above.
    import json

    ws = _resolved_trace_tree(tmp_path)
    _write(ws, ".dod/docs/UC-0002.md", _md("UC-0002", {}, "body text\n"))

    code = main(["trace", "--json", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 0
    payload = json.loads(captured.out)
    assert set(payload) == {"schema_version", "nodes", "edges", "orphans"}
    assert payload["schema_version"] == 1
    for key in ("nodes", "edges", "orphans"):
        assert isinstance(payload[key], list)
    ordered = json.loads(captured.out, object_pairs_hook=lambda pairs: pairs)
    assert [key for key, _ in ordered] == [
        "edges",
        "nodes",
        "orphans",
        "schema_version",
    ]
    assert "UC-0002" in captured.out  # isolated node: JSON-only surface


# Trace: DD-0004 §8 (G19), HLD-0001 §3.3/§4
def test_plain_trace_mid_chain_break_renders_unattached_tail_and_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """SPEC-0001 (`# uc: UC-0002`) hangs under UC-0002, which cites no REQ:
    the parent EXISTS in the graph but the chain never reaches a REQ root —
    a MID-CHAIN BREAK (G19, human 2026-12-22, DD-0004 §8 / `bfa98a5`):
    renders under the `unattached:` tail AND drives exit 1 (HLD-0001 §4's
    "1 orphan/missing" via G18's exit reading; §3.3's tail). The
    extension-first ruling (human 2026-12-24, `3a0eb80` + DD-0004h.plan
    work state) lands this red BEFORE h — h conforms to this test and never
    edits it.

    Why this fixture shape: UC-0002 carries no `req:` field yet IS touched
    by SPEC-0001's edge — not isolated (DD-0002 §1: an orphan has zero
    edges of any type), and SPEC-0001's parent exists but reaches no REQ —
    G19's definition verbatim: unreachable from every root, ≥1 edge. Gap
    note 5: no missing parent to name, so the tail carries the break node's
    id — header + id substring, the entry grammar stays free (gap note 2).
    The resolvable forest still renders around the break.

    Why the JSON absence pin: G17's do-not-conflate record — JSON `orphans`
    keeps trace.py's vocabulary (zero-edge nodes only, `orphans()`); the
    break has an edge, so it is ABSENT from `orphans` yet still exits 1:
    the exit-1 trigger set is a DIFFERENT set from the JSON orphans set.

    Red state: stub — declared red (`NotImplementedError("DD-0004h:
    cmd_trace (DD-0004 §1)")`); DD-0004 slice h owns the green."""
    # Local import: the append-only diff precedent (the JSON shape test above).
    import json

    ws = _resolved_trace_tree(tmp_path)
    _write(ws, ".dod/docs/UC-0002.md", _md("UC-0002", {}, "body text\n"))
    _write(
        ws,
        ".dod/specs/UC-0002.feature",
        "# ---\n# id: SPEC-0001\n# uc: UC-0002\n# ---\n\nFeature: broken chain\n",
    )

    code = main(["trace", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 1
    assert "unattached:" in captured.out
    assert "SPEC-0001" in captured.out  # the mid-chain break is named
    _assert_lines_in_order(captured.out, ["REQ-0001 (REQ)", "  UC-0001 (UC)"])

    main(["trace", "--json", "--cwd", str(ws)])
    captured = capsys.readouterr()

    payload = json.loads(captured.out)
    assert "SPEC-0001" not in payload["orphans"]  # G17: orphans = zero-edge only


# ---- PERSONA attachment (issue #43, owner ruling 2026-12-29; DD-0004 §1) — RED ----
#
# Why this sub-section: the 2027-01-02 contract amendment (DD-0004 §1's
# "PERSONA attachment" paragraph + §8's dated entry) rules a PERSONA
# attaches to the UC(s) that cite it via `uc_references_persona` edges (the
# UC's `personas:` field — DD-0002 §10 OW-19): cited by N UCs → renders
# under N parents (reuse, not duplication); cited by NO UC → "has no
# value", stays in the `unattached:` tail and keeps exit 1 — a
# PERSONA-specific exception to G18's isolated-node neutrality, which
# stands for every other kind (the boundary's non-PERSONA half is already
# pinned above: test_plain_trace_omits_isolated_nodes_from_text keeps the
# isolated UC exit-neutral; test_plain_trace_json_sorted_keys_schema_and_isolated_nodes
# keeps the JSON `orphans` zero-edge vocabulary). Empirical red state at
# authoring (clean HEAD): the walk prints every PERSONA as unattached and
# exits 1 (cited), or swallows a zero-citation PERSONA as G18-isolated and
# exits 0 — both halves red against the ruling. Fixtures reuse section 3's
# builders and stay off the gate registry (the trace path never touches
# it — this section's scope note), so the issue #45 registry leak cannot
# interact with these tests.


# Trace: DD-0004 §1 (PERSONA attachment, issue #43)
def test_plain_trace_cited_persona_renders_under_citing_uc_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A PERSONA cited by UC-0001 (`personas: [PERSONA-0001]` → a
    `uc_references_persona` edge) renders UNDER its citing UC in the plain
    forest — `ID (PERSONA)` at the UC's child depth (§3.3: 2-space indent
    per level) — and is absent from the `unattached:` tail; with attachment
    as the only anomaly the command exits 0 (HLD §4: "0 no forward
    orphans"; DD-0004 §1: "a persona cited by N UCs renders under N
    parents").

    Why extend `_resolved_trace_tree` with the citation: the fixture is the
    minimal resolving tree — nothing for G15's exit-1 row to bite on — so
    adding the persona edge makes attachment the ONLY thing the forest can
    get wrong: a tail entry or a non-zero exit can only mean attachment is
    missing.

    Red state (declared, empirical at authoring): the walk prints
    REQ-0001 + UC-0001 but never PERSONA-0001 — the persona lands in the
    `unattached:` tail and the command exits 1. Red via assertion on the
    real forest output, never a fixture error. Green arrives with the
    forest-walk fix (issue #43 chain, next increment).
    """
    ws = _resolved_trace_tree(tmp_path)
    _write(
        ws,
        ".dod/docs/PERSONA-0001.md",
        _md("PERSONA-0001", {"name": "Vera"}, "body text\n"),
    )
    _write(
        ws,
        ".dod/docs/UC-0001.md",
        _md("UC-0001", {"req": "REQ-0001", "personas": "[PERSONA-0001]"}, "body text\n"),
    )

    code = main(["trace", "--cwd", str(ws)])
    captured = capsys.readouterr()

    # Tail absence first: it is the ruling's core evidence — a cited
    # persona is attached, so no tail prints at all (the header prints
    # only for a non-empty tail, per the render contract above).
    assert "unattached:" not in captured.out
    assert code == 0
    _assert_lines_in_order(
        captured.out,
        ["REQ-0001 (REQ)", "  UC-0001 (UC)", "    PERSONA-0001 (PERSONA)"],
    )


# Trace: DD-0004 §1 (PERSONA attachment, issue #43)
def test_plain_trace_zero_citation_persona_stays_flagged_and_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A PERSONA cited by NO UC "has no value" (owner ruling 2026-12-29):
    it stays in the `unattached:` tail and the command keeps exit 1 — the
    PERSONA-specific exception to G18's isolated-node exit neutrality
    ("which stands for every other kind", DD-0004 §1). The resolvable
    forest still renders around the flagged persona.

    Why this is a defect pin, not a preserved-behaviour pin: today the
    zero-citation persona IS isolated (zero edges), and G18's neutrality
    swallows it — exit 0, no tail (empirical at authoring). The ruling
    makes it the real anomaly: flagged, exit 1. The fix must carve
    PERSONA out of G18's neutrality without touching it for any other
    kind — the isolated-UC test above stays green throughout.

    Red state (declared, empirical at authoring): today exit 0 with no
    tail — red on the exit assertion, never a fixture error. Green arrives
    with the forest-walk fix (issue #43 chain, next increment).
    """
    ws = _resolved_trace_tree(tmp_path)
    _write(
        ws,
        ".dod/docs/PERSONA-0001.md",
        _md("PERSONA-0001", {"name": "Vera"}, "body text\n"),
    )

    code = main(["trace", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 1
    assert "unattached:" in captured.out
    assert "PERSONA-0001" in captured.out  # the zero-citation persona is named
    _assert_lines_in_order(captured.out, ["REQ-0001 (REQ)", "  UC-0001 (UC)"])


# Trace: DD-0004 §1 (PERSONA attachment, issue #43)
def test_plain_trace_persona_cited_by_two_ucs_renders_under_both_parents(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One PERSONA cited by TWO UCs renders under BOTH parents — reuse,
    not duplication (owner ruling 2026-12-29: "a persona cited by N UCs
    renders under N parents — the same persona may legitimately serve
    several UCs"). One graph node, two citation edges, one rendered line
    under each citing UC; no `unattached:` tail, exit 0 (attachment is the
    only anomaly).

    Why positions and not exact lines: the ruling pins WHERE the persona
    renders (under each citing UC) but not the second occurrence's exact
    grammar — §3.3's `(see <req-id>)` back-reference and a second full
    `ID (PERSONA)` line both satisfy "renders under N parents", and the
    entry grammar is free per this section's gap-note-2 precedent. The
    pin: exactly two lines carry the persona id, the first inside
    UC-0001's child block (after its line, before UC-0002's), the second
    after UC-0002's — a persona rendered once, under neither UC, at REQ
    depth, or in the tail fails this test.

    Red state (declared, empirical at authoring): PERSONA-0001 is
    connected but never printed — it lands in the `unattached:` tail once,
    the command exits 1, and neither UC has a persona child. Red via
    assertion on the real forest output, never a fixture error. Green
    arrives with the forest-walk fix (issue #43 chain, next increment).
    """
    _make_workspace(tmp_path)
    _write(tmp_path, ".dod/docs/REQ-0001.md", _md("REQ-0001", {}, "body text\n"))
    _write(
        tmp_path,
        ".dod/docs/PERSONA-0001.md",
        _md("PERSONA-0001", {"name": "Vera"}, "body text\n"),
    )
    _write(
        tmp_path,
        ".dod/docs/UC-0001.md",
        _md("UC-0001", {"req": "REQ-0001", "personas": "[PERSONA-0001]"}, "body text\n"),
    )
    _write(
        tmp_path,
        ".dod/docs/UC-0002.md",
        _md("UC-0002", {"req": "REQ-0001", "personas": "[PERSONA-0001]"}, "body text\n"),
    )

    code = main(["trace", "--cwd", str(tmp_path)])
    captured = capsys.readouterr()

    # Tail absence first — same evidence ordering as the cited-persona test.
    assert "unattached:" not in captured.out
    assert code == 0
    lines = captured.out.splitlines()
    uc1 = lines.index("  UC-0001 (UC)")
    uc2 = lines.index("  UC-0002 (UC)")
    positions = [i for i, line in enumerate(lines) if "PERSONA-0001" in line]
    assert len(positions) == 2  # one line under EACH parent — not zero, not one
    assert uc1 < positions[0] < uc2  # first inside UC-0001's child block
    assert positions[1] > uc2  # second inside UC-0002's block


# ---- §1 --fix call site (DD-0004j, G20) — RED ----
#
# Why this section: DD-0004 closed (`3bd75f1`) with `--fix` a declared
# gap — cmd_check passed the flag through to RunOptions only, the hook
# was never called. The hook landed via DD-0003 slice j (`30080bd`) and
# the human hand-off (DD-0003 §10 item 1, ratified at the slice-j
# signoff 2026-12-25) recorded that §1's rebind (`results = run_all(ctx)`
# after the hook) drops the crash-note error findings the hook appends
# in place — the DD-0004-owned call site must preserve them (G20,
# DD-0004 §8). These two tests pin the BEHAVIOR the wiring must have;
# slice j (DD-0004j.plan, j3) lands the call site and turns them green.
#
# Fixture note: the drift-only workspace needs NO artifact files — the
# registry's 20 checks fire nothing else on an empty tree (verified
# 2026-12-26: 20 checks, 0 findings pre-drift). The index file carries
# `id: index` so the stem==id integrity check stays quiet (variant
# verified: any other id fires dod.id.integrity alongside the drift);
# the front matter itself satisfies the loader's required `id` field.
# chmod-based unwritability relies on non-root execution — the suite
# runs as a normal user (no CI exists), and test_fixes.py records the
# same caveat for its synthetic OSError test.


# Trace: DD-0004 §1 (G20)
def _drift_workspace(root: Path) -> Path:
    """Workspace whose ONLY finding is fixable index drift.

    Why this exact shape: `_make_workspace` gives the complete `.dod/`
    marker (DD-0001 §2: discovery needs both docs/ and specs/), and the
    paired sentinels around a WRONG table make `index_state` ok while
    the table differs from render_table(graph) — the one condition
    `dod.index.drift` fires on (DD-0003 §3; sibling checks skip
    non-ok states). The fix for this drift is in §4's fixable list
    (sync_index's paired-sentinel rewrite), which is what makes the
    happy path below a real repair, not a no-op.
    """
    _make_workspace(root)
    _write(
        root,
        ".dod/docs/index.md",
        "---\nid: index\n---\n"
        "<!-- dod:index:begin -->\n| WRONG | table |\n"
        "<!-- dod:index:end -->\n",
    )
    return root


# Trace: DD-0004 §1 (G20)
def test_check_fix_repairs_drift_and_reports_post_fix_state(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`dod check --fix` on a drift-only workspace exits 0 and the report
    shows the POST-FIX state — §1: "re-runs the full suite after applying
    fixes and reports the post-fix state (so the user sees what remains),
    then exits on the post-fix results".

    Why the absence pin: "reports the post-fix state" means the repaired
    check is GONE from the report — a wiring that applied the fix but
    emitted the pre-fix results would exit 1 here and fail the first
    assert; a wiring that emits the post-fix results shows `-> PASS` and
    no drift id at all.

    Red state: cmd_check passes --fix through to RunOptions only — the
    hook is never called, the drift FAIL survives the "re-run", exit 1
    (both asserts fail behaviourally; DD-0004j j3 lands the wiring).
    """
    ws = _drift_workspace(tmp_path)

    code = main(["check", "--fix", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert code == 0
    assert "-> PASS" in captured.out
    assert "dod.index.drift" not in captured.out


# Trace: DD-0004 §1 (G20)
def test_check_fix_preserves_hook_error_findings_across_the_re_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """When the repair cannot be applied, the hook's appended crash-note
    finding SURVIVES to the report: `dod check --fix` exits 1 and stdout
    carries BOTH the surviving drift finding and the hook's error result
    (FAIL under the triggering check's id, naming path + cause — G20 /
    DD-0003 §10 item 1: the §1 rebind must not drop what the hook
    appends in place).

    Why chmod 0o444 on the index file: the drift check READS the file
    (the finding fires), then sync_index's in-place write raises
    PermissionError — an OSError the hook catches and appends as ONE new
    FAIL CheckResult (fixes.py's documented error mechanics). Real
    filesystem, no mocking (STD-0001); verified against the landed hook
    2026-12-26 (crash note: "--fix could not repair <path>:
    PermissionError(13, 'Permission denied')").

    Why count==2 and not a message substring: the two same-id results
    (surviving drift + crash note) render as adjacent blocks under the
    stable (stage, check_id) sort — the count pins "alongside", while
    the exact crash-note wording stays fixes.py's to pin (test_fixes.py
    owns it). "Permission" pins that the CAUSE is named, per G20.

    Red state: no hook call → no crash-note ever appended; the count
    assert fails behaviourally (1 occurrence, no "Permission" anywhere).
    The finally-block restores the mode so the tmp tree tears down
    cleanly regardless of the outcome.
    """
    ws = _drift_workspace(tmp_path)
    index = ws / ".dod" / "docs" / "index.md"
    original_mode = index.stat().st_mode & 0o777
    index.chmod(0o444)
    try:
        code = main(["check", "--fix", "--cwd", str(ws)])
        captured = capsys.readouterr()
    finally:
        index.chmod(original_mode)

    assert code == 1
    assert captured.out.count("[dod.index.drift]") == 2
    assert "Permission" in captured.out


# ---- §1 startup collateral registration (issue #41) — RED ----
#
# Why this section: `register_collateral_checks()` (dod.collateral_checks,
# DD-0006 §7) was never called by the CLI — main()'s G9 guard registered
# only `register_all()`, so `dod check collateral` and `dod check all` ran
# zero `dod.collateral.*` checks: vacuous zero findings (issue #41). The
# contract amendment (DD-0004 §1, 2026-12-26 — product owner ruling, in
# session) pins the second registration into the SAME once-per-process
# guard, immediately after `register_all()`, inside main()'s path — never
# at import time, never inside `cmd_check` (§2's pin covers both). These
# four tests pin that contract through the CLI path only: the behavior of
# the five checks themselves is test_collateral_checks.py's pins; the
# registration wiring is DD-0004's.
#
# Fixture note: the CLI requires the `.dod/` layout (discovery, DD-0001
# §2), so fixtures use _make_workspace — docs_dir is .dod/docs, and the
# collateral file goes under .dod/docs/collateral/ (load_collateral's
# sorted *.md glob, DD-0005 §5; the pack section's fixture precedent).
# Two collision pins shape the file (both verified 2026-12-26 against
# the live checks — the report §5's fixture plan assumed a bare entry;
# the drift is recorded in the commit chain):
#   1. The artifact loader (DD-0002 §2) rglobs docs_dir/**/*.md and
#      requires `---` front matter with an id (AR002) — a BARE `+++`
#      collateral file (test_pack.py's shape) fires dod.fm.load FAILs
#      in EVERY group, because fm.load runs stage-less. DD-0005 §1
#      sanctions the fix: "one file can hold both artifact front matter
#      and collateral blocks". The front-matter id equals the file stem
#      ("entries") so dod.id.integrity's stem==id rule stays quiet too.
#   2. The collateral schema requires ≥1 REQ-NNNN member in tags
#      (DD-0005 §3; collateral_schema.py's validate) — so a
#      schema-clean entry in a tmp workspace WITHOUT a REQ artifact
#      necessarily also fires one dod.collateral.tag-resolve FAIL
#      (DD-0006 §3.3's dangling-tag row; a UC-only tag would instead
#      fire a schema FAIL). Both findings are collateral-native; the
#      substrate stays at ZERO findings on this fixture (verified).
# Net shape: pre-wiring the fixture yields 0 findings / exit 0 (the
# report §5's vacuity, literally); post-wiring exactly two collateral
# findings — the evidence WARN (the pin) + the tag-resolve FAIL (the
# schema's unavoidable companion) — and exit 1.


# Trace: DD-0004 §1 (issue #41 amendment), DD-0006 §7
def _collateral_seed_workspace(root: Path) -> Path:
    """Workspace whose collateral findings are one evidence WARN + one
    dangling-tag FAIL (both from the same seeded entry).

    Why this exact shape: the entry is schema-clean (id/kind/claim/tags
    per DD-0005 §3 — no schema FAIL to muddy the pin), the evidence path
    does not exist under ws.root (resolve_evidence False → exactly one
    `dod.collateral.evidence` WARN, DD-0006 §3.2's exact text), and the
    REQ tag dangles (no REQ artifact in a tmp workspace → one
    `dod.collateral.tag-resolve` FAIL, DD-0006 §3.3). Coverage stays
    vacuous (no code files → no integrated REQs, DD-0006 §3.4) and the
    file yields one entry (no empty WARN, §3.5). The `---` front matter
    keeps the artifact loader (and dod.fm.load / dod.id.integrity)
    quiet — see the section banner's collision pins.
    """
    _make_workspace(root)
    _write(
        root,
        ".dod/docs/collateral/entries.md",
        "---\nid: entries\n---\n\n"
        "+++\nid: COL-0001\nkind: pro\nclaim: a claim\ntags: [REQ-0001]\n"
        "evidence: docs/missing.md\n+++\n",
    )
    return root


# Trace: DD-0004 §1 (issue #41 amendment), DD-0006 §3.2
def test_check_collateral_non_vacuous(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`dod check collateral` on a seeded workspace is NON-VACUOUS: the
    evidence-broken entry produces its `dod.collateral.evidence` WARN on
    stdout, and the report's verdict is exit 1 — the dangling-tag FAIL
    that accompanies it (the schema's ≥1-REQ-member rule, see the banner)
    drives the exit per G2 (FAIL gates; WARN alone would exit 0).

    This is the bug-existence pin for issue #41: today nothing registers
    the collateral checks, so the fixture yields ZERO findings (verified:
    the substrate stays silent on it) and exit 0 — the marker assert
    fails for the RIGHT reason (the orphaned registration, not a broken
    check). Green arrives with the one-line wiring in main()'s G9 guard
    (DD-0004 §1 as amended).
    """
    ws = _collateral_seed_workspace(tmp_path)

    code = main(["check", "collateral", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert "[dod.collateral.evidence]" in captured.out
    assert "evidence does not resolve" in captured.out
    assert code == 1


# Trace: DD-0004 §1 (issue #41 amendment), DD-0006 §7
def test_main_registers_collateral_checks(tmp_path: Path) -> None:
    """After ONE in-process `main()` call, all five `dod.collateral.*`
    ids are in the gates registry (alongside the 20 substrate checks) —
    DD-0006 §7's "five ids, one surface" pinned THROUGH the CLI path,
    not by calling the registrar directly (test_collateral_checks.py
    §7's registration pins do that; this pins DD-0004's call site).

    Red today: the registry holds only register_all()'s 20 ids, so the
    five collateral ids are absent — the direct regression pin for the
    guard violation (a registration that main() never performs).
    """
    ws = _collateral_seed_workspace(tmp_path)

    main(["check", "collateral", "--cwd", str(ws)])
    collateral_ids = sorted(
        check.id for check in _REGISTRY if check.id.startswith("dod.collateral.")
    )

    assert collateral_ids == [
        "dod.collateral.coverage",
        "dod.collateral.empty",
        "dod.collateral.evidence",
        "dod.collateral.schema",
        "dod.collateral.tag-resolve",
    ]


# Trace: DD-0004 §1 (G9 once-per-process guard), DD-0006 §7
def test_check_collateral_registers_once_per_process(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two in-process `main()` calls share the process: the SECOND must
    not raise `DuplicateCheckError` (register()'s backstop, DD-0003 §1)
    and must report the same findings ONCE — no duplicated registrations
    (exactly five collateral ids, not ten), no duplicated findings (one
    evidence WARN per report) (G9's flag makes the §1 pin literally
    once).

    Why both calls in one test: the autouse fixture resets the flag only
    BETWEEN tests, so within this test both calls share the real process
    state — the guard is exercised for real (mirrors the file's flag-
    honesty pin). Deviation from report §5, recorded: the report noted
    this test "passes vacuously today"; the pin here asserts the guard's
    FULL effect (five ids + one finding each), so it is red today too —
    the ids assert fails because nothing registers — and turns green
    only with the wiring. Same root reason as its siblings; strictly
    stronger.
    """
    ws = _collateral_seed_workspace(tmp_path)

    first = main(["check", "collateral", "--cwd", str(ws)])
    out_first = capsys.readouterr().out
    second = main(["check", "collateral", "--cwd", str(ws)])
    out_second = capsys.readouterr().out

    assert first == second  # the verdict is identical across both runs
    ids = [check.id for check in _REGISTRY if check.id.startswith("dod.collateral.")]
    assert len(ids) == 5  # registered once — a second registration duplicates
    assert out_first.count("[dod.collateral.evidence]") == 1
    assert out_second.count("[dod.collateral.evidence]") == 1


# Trace: DD-0004 §1 (issue #41 amendment), DD-0004 §8 (G10 mapping)
def test_check_all_includes_collateral_findings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`dod check all` exercises the collateral surface too: the seeded
    evidence WARN appears in the report (the report §3's recommendation —
    a registration only `collateral` saw would recreate the same vacuity
    in `all`; `_STAGE_BY_GROUP` already maps both groups, so one wiring
    point exercises both commands).

    Red today: `all` runs the 20 substrate checks + zero collateral —
    the marker is absent. Green with the same one-line wiring.
    """
    ws = _collateral_seed_workspace(tmp_path)

    main(["check", "all", "--cwd", str(ws)])
    captured = capsys.readouterr()

    assert "[dod.collateral.evidence]" in captured.out
    assert "evidence does not resolve" in captured.out


# ---- fm.load multiplicity (issue #39: one defect, one FAIL per invocation) ----


# Trace: DD-0002 §2 (issue #39 amendment), DD-0003 §3 (FM001)
def test_fm_load_fail_count_is_invocation_independent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """ONE id-less artifact → exactly ONE `dod.fm.load` FAIL in EVERY
    invocation: `check all`, `check collateral`, and `check --fix` alike.

    Why: #39's multiplicity class — the non-idempotent problems channel
    re-appended the same AR002 on every walk (TraceGraph.build,
    artifact.fields, the two design.* checks, fm.degraded), so ONE defect
    reported 5 FAILs under `all`, 3 under `collateral`, and 14 under
    `--fix` (measured 2026-12-26, issue #39) — the finding count was
    invocation-dependent. DD-0002 §10's 2026-12-29 entry, clause 2, kills
    that class: each distinct defect message is recorded at most once per
    Workspace instance, so the count is 1 everywhere. Red reason: today the
    count is 7/5/18 across the three invocations on this fixture (measured
    2026-12-29; the real repo showed 5/3/14 — issue #39) — the append is
    non-idempotent; the fixture shape (.dod/docs + one id-less artifact,
    _make_workspace precedent) keeps every other check silent — fm.load is
    the only consumer of the problems channel.
    """
    _make_workspace(tmp_path)
    bad = _write(tmp_path, ".dod/docs/REQ-9999.md", "---\ntitle: No id here\n---\nbody\n")

    for argv in (
        ["check", "all"],
        ["check", "collateral"],
        ["check", "--fix"],
    ):
        code = main([*argv, "--cwd", str(tmp_path)])
        captured = capsys.readouterr()

        assert code == 1  # the FAIL gates the run, every invocation
        assert captured.out.count("[dod.fm.load]") == 1, argv
        assert str(bad) in captured.out  # the FAIL names the defective file
