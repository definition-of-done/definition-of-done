# Trace: UC-0001
"""Failing tests for the CLI surface — DD-0004 §1/§5/§6 (as amended by
slice a), HLD-0001 §4: section 1 of 2 — dispatch, version, usage errors.

Why this section first: `dod version` and the `init` dispatch are the two
command surfaces slice DD-0004d lands; slice DD-0004g appends the
check/trace section beneath the banner at the foot of this file (the file
grows across slices — DD-0001 precedent, DD-0004.plan taxonomy). Pinned
here: G8 (version = `importlib.metadata.version("dod")` — the distribution
is `dod`, pyproject's `name`), §1's `--cwd` override routing `init` to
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
from pathlib import Path

import pytest

import dod.cli
import dod.init
from dod.cli import main

# ---- section 1 — dispatch, version, usage errors (slice DD-0004c) ----

# Why: DD-0004g appends the check/trace argv tables beneath this banner
# (DD-0004.plan: "test_cli.py grows across c and g — DD-0001 precedent").


# Trace: DD-0004 §5 (G8)
def test_version_prints_distribution_version(capsys: pytest.CaptureFixture[str]) -> None:
    """`dod version` prints `importlib.metadata.version("dod")` and returns
    0 (§5 as amended by G8: single source = pyproject's `name = "dod"` —
    the former "definition-of-done" citation would raise
    PackageNotFoundError, and src/ carries no `__version__` to read).

    Why read the expected string from the same metadata source: the test
    pins the wiring (the handler must consult the installed distribution),
    never a copy of the number, which would drift with every release.
    """
    code = main(["version"])
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out.strip() == importlib.metadata.version("dod")


# Trace: DD-0004 §1, §4
def test_init_dispatch_routes_cwd_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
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
    monkeypatch: pytest.MonkeyPatch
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

    def recorder(args: argparse.Namespace) -> int:
        calls.append(args)
        return 0

    monkeypatch.setattr(dod.cli, "cmd_check", recorder, raising=False)
    code = main(["check", "--format=json"])

    assert code == 2
    assert calls == []
