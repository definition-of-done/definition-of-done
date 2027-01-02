# Trace: UC-0018
"""Failing tests for the version check — DD-0009 §1/§3 (updatecheck.py),
HLD-0004 D4/D5, specs/UC-0018.feature.

Why this file exists first: `dod version` must report the installed version
FIRST, then the availability line only when a newer published version
resolves — and the check must never break the primary job (FR-6: silent fail,
exit 0, registry lookup only; D5: non-interactive, dod never shells out to
pip). These tests pin the CLI-observable half of UC-0018 before the
implementation lands: availability inline after the installed line (S1), and
silence under no connection / timeout / registry error (S2).

Red state (declared, tests-first): `dod.updatecheck` does not exist yet, so
every test fails on its in-function import — ModuleNotFoundError, the
expected red. Imports are lazy (inside each test) on purpose: collection must
succeed and the failure must be per-test, never a collection error (DD-0002b
lesson, the test_install.py/test_contract.py precedent). Green arrives with
the REQ-0004 synthesis slice (DD-0009 Stage 6), which lands updatecheck.py
and wires cmd_version to it (HLD-0001 §12.B).

Network discipline (D4; DD-0009 §6): every test patches the network boundary
BEFORE calling `dod version` — the real network is never touched. Patching
at the `urllib.request.urlopen` level (not at `fetch_latest_version`)
exercises the real silent-fail conversion the design pins (ANY exception →
None → no availability line); DD-0009 §6's S2 row names "urlopen
monkeypatched" as the endorsed mechanism. The autouse tripwire fixture below
is belt-and-suspenders for any future test that forgets.

Scenario mapping: spec S2 covers all three failure shapes in one sentence
("no network connection, or a version check that times out or errors at the
registry"), so tests 2-4 are S2's three facets. Test 5 pins S1's boundary
side: the availability line appears only when a newer version resolves (D4:
"Second line appears only when a newer published version resolves"; DD-0009
§3: cmd_version prints it only when `is_newer` is True).

Wording note: the exact availability-line sentence is pinned only in the
draft HLD-0004 §2.2's example, not in the spec's Then clauses — the tests
assert the pinned STRUCTURE (order, the newer version's presence, endpoint,
timeout) and never the full sentence, so they neither over-pin nor under-pin.
"""

from __future__ import annotations

import importlib.metadata
import json
import urllib.error
import urllib.request
from collections.abc import Iterator
from types import ModuleType

import pytest

import dod.cli
from dod.cli import main
from dod.gates import _REGISTRY

# Trace: HLD-0004 D4 (endpoint pinned verbatim)
# Why a constant: D4 names the PyPI JSON API endpoint; FR-6's "registry
# lookup only" holds by construction iff the one request is exactly this.
PYPI_JSON_URL = "https://pypi.org/pypi/definition-of-done/json"


# Trace: DD-0009 §3 (fetch reads info.version)
class _FakeRegistryResponse:
    """Stand-in for the registry HTTP response (what urlopen returns).

    Why a stand-in and not a real fetch: the tests pin the contract (JSON
    body → info.version → availability line), never the network. read()
    returns the pinned PyPI JSON shape; the status/code attributes and the
    context-manager hooks cover whatever reasonable response surface the
    implementation touches — the contract pins the body, not the attributes.
    """

    def __init__(self, payload: bytes) -> None:
        self._payload = payload
        self.status = 200
        self.code = 200

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> _FakeRegistryResponse:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


# Trace: DD-0009 §6 (S2: "urlopen monkeypatched")
def _patch_registry(
    monkeypatch: pytest.MonkeyPatch,
    updatecheck: ModuleType,
    *,
    response: object | None = None,
    exc: Exception | None = None,
) -> list[tuple[str, dict[str, object]]]:
    """Point the fetch layer's network boundary at a fake; return the calls.

    Why two patch points for one boundary (test_cli.py's init-recorder
    precedent — patch both wirings): `urllib.request.urlopen` catches the
    `import urllib.request` style; the module-level `urlopen` (raising=False)
    catches a `from urllib.request import urlopen` binding inside
    dod.updatecheck. Whichever style the implementation uses, the fake is
    the one answer — the real network is unreachable from these tests.

    The recorded calls carry the requested URL and kwargs so the D4 pins
    (endpoint, 2.0 s timeout) are assertable, not assumed.
    """
    calls: list[tuple[str, dict[str, object]]] = []

    def fake_urlopen(url: object, *args: object, **kwargs: object) -> object:
        calls.append((str(url), kwargs))
        if exc is not None:
            raise exc
        assert response is not None, "test bug: neither response nor exc given"
        return response

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(updatecheck, "urlopen", fake_urlopen, raising=False)
    return calls


# Trace: HLD-0004 D4 (tests never touch the real network)
@pytest.fixture(autouse=True)
def _block_real_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Belt-and-suspenders tripwire: a real urlopen attempt raises.

    Every test below patches the boundary itself before calling
    `dod version`; this fixture makes any miss loud (a test-harness
    AssertionError) instead of a silent network call. The per-test patches
    are the guarantee; this is the alarm. (An implementation that swallows
    even this exception would still fail the availability tests — it never
    reaches the fake response.)
    """

    def _refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("real network attempted — tests must patch the fetch layer")

    monkeypatch.setattr(urllib.request, "urlopen", _refuse)
    yield


# Trace: DD-0004 §1 (G9), test_cli.py's _restore_registry_and_flag precedent
@pytest.fixture(autouse=True)
def _restore_registry_and_flag() -> Iterator[None]:
    """Snapshot the gates registry and cli's registration flag; restore after.

    Why: main() triggers register_all() exactly once per process (G9), so
    the first `dod version` call here fills the module-global registry.
    pytest collects alphabetically; restoring keeps every later-collected
    file's registry view identical to the pre-suite state (STD-0001
    forbids conftest.py, so the isolation is file-local, as in test_cli.py).
    """
    saved_registry = list(_REGISTRY)
    saved_flag = dod.cli._checks_registered
    yield
    _REGISTRY[:] = saved_registry
    dod.cli._checks_registered = saved_flag


# Trace: FR-5 / test_cli.py's version-golden convention
def _installed_version() -> str:
    """The installed distribution version, read from the SAME metadata
    source the CLI reads (test_cli.py: the test pins the wiring, never a
    copy of the number, which would drift with every release).
    """
    return importlib.metadata.version("definition-of-done")


# Trace: HLD-0004 D8 (plain 0.0.x/0.x.y versions only)
def _newer_than(installed: str) -> str:
    """A plain next-patch version above *installed* ("0.0.1" → "0.0.2")."""
    head, _, last = installed.rpartition(".")
    return f"{head}.{int(last) + 1}"


# Trace: HLD-0004 D8; DD-0009 §3 (is_newer: shorter pads with 0)
def _older_than(installed: str) -> str:
    """A version strictly below *installed*: "0.0.0" sits below every
    shippable version. If 0.0.0 itself is installed there is no older
    neighbour and the value degenerates to the same-version case — harmless
    (the parametrized same case already covers it).
    """
    return "0.0.0" if installed != "0.0.0" else installed


# Trace: UC-0018 S2 (FR-6, AC-6; HLD-0004 D4/§2.2, DD-0009 §4's row)
def _assert_silent_report(code: int, out: str, err: str, installed: str) -> None:
    """The shared silence contract: exit 0, installed version reported, no
    availability line, no error wall, no traceback — the primary job (what
    the user has) never depends on the network (FR-6; AC-6; D4: "Exit code
    is 0 in every case; the check never influences it").

    Why err == "" and len(lines) == 1: "fails silently" (D4) admits no
    stderr warning and no extra stdout line — a half-silent check that
    prints a caveat still nags, and the spec pins "no error wall".
    """
    assert code == 0
    assert err == ""
    assert "Traceback" not in out + err
    assert out.strip(), "the installed version was never printed"
    lines = out.splitlines()
    assert lines[0] == installed
    assert len(lines) == 1, f"availability noise after a failed check: {lines[1:]}"
    lowered = out.lower()
    assert "available" not in lowered and "newer" not in lowered


# Trace: UC-0018 S1 (FR-6, AC-7; the installed line itself: FR-5, AC-2)
def test_newer_version_reports_availability_inline_after_installed_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A newer published version → `dod version` reports the installed
    version FIRST, then the availability line inline, and exits 0 — via a
    bare GET of the pinned PyPI JSON endpoint with D4's 2.0 s timeout
    (FR-6: registry lookup only, no project data leaves the machine;
    HLD-0004 D4/§2.2; DD-0009 §3: cmd_version calls the fetch AFTER the
    installed line prints, and prints the availability line only when
    is_newer is True).

    Why the endpoint + timeout pins ride here: this is the one test that
    observes a SUCCESSFUL lookup — FR-6's "no telemetry" and D4's 2 s
    budget hold by construction only if the single request is the pinned
    registry lookup, so a wrong URL or a missing/longer timeout must fail
    even though the text assertions alone would pass.

    Why patch at urlopen and not at fetch_latest_version: the real
    conversion (JSON body → info.version → is_newer) is part of the
    contract; the stand-in response feeds it the pinned PyPI JSON shape.
    (D5's non-interactive half is covered structurally: the CLI output
    shape is pinned here, and no prompt/handler surface exists to test —
    the prompt is agent-facing contract text, DD-0009 §6's S1 coverage
    note.)

    Red state: `dod.updatecheck` does not exist yet — the in-function
    import below raises ModuleNotFoundError (declared red; lazy on purpose,
    DD-0002b lesson: red is per-test, never a collection error).
    """
    import dod.updatecheck  # lazy import — the declared red

    installed = _installed_version()
    newer = _newer_than(installed)
    payload = json.dumps({"info": {"version": newer}}).encode("utf-8")
    calls = _patch_registry(monkeypatch, dod.updatecheck, response=_FakeRegistryResponse(payload))

    code = main(["version"])
    captured = capsys.readouterr()
    lines = captured.out.splitlines()

    assert code == 0
    assert captured.err == ""
    assert lines[0] == installed  # the primary job completes first (DD-0009 §3)
    # The availability line rides AFTER the installed-version line, inline
    # in the same command's output, and names the newer version. The exact
    # sentence is unpinned at spec level (header note) — structure only.
    assert any(newer in line for line in lines[1:]), (
        f"no availability line after the installed line: {lines!r}"
    )
    assert calls, "the registry was never consulted"
    assert calls[0][0] == PYPI_JSON_URL  # D4's pinned endpoint (FR-6)
    assert calls[0][1].get("timeout") == 2.0  # D4's pinned 2.0 s timeout


# Trace: UC-0018 S2 (FR-6, AC-6)
def test_no_connection_reports_installed_version_silently(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No connection → the check vanishes, the command does not: the
    installed version is still reported, exit 0, no traceback, no error
    wall (FR-6/AC-6; D4's silent-fail contract; spec S2: "the availability
    check fails silently — nothing hangs, nothing blocks, no error wall").

    Why URLError: it is what stdlib urllib raises for an unreachable host —
    the real no-connection shape. The real fetch_latest_version (landing
    with the implementation) converts every exception to None, and
    cmd_version must then print the availability line only for a resolved
    newer version (DD-0009 §3) — so silence is the only legal answer here.

    Red state: `dod.updatecheck` missing — ModuleNotFoundError on the
    in-function import (declared).
    """
    import dod.updatecheck  # lazy import — the declared red

    installed = _installed_version()
    _patch_registry(monkeypatch, dod.updatecheck, exc=urllib.error.URLError("no connection"))

    code = main(["version"])
    captured = capsys.readouterr()

    _assert_silent_report(code, captured.out, captured.err, installed)


# Trace: UC-0018 S2 (FR-6, AC-6)
def test_timeout_reports_installed_version_silently(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A version check that times out fails silently exactly like a dead
    connection: installed version reported, exit 0, no traceback (FR-6:
    "never blocks the network beyond a short timeout"; AC-6; spec S2: "or
    a version check that times out").

    Why TimeoutError: it is the exception stdlib urllib surfaces when the
    socket deadline passes (socket.timeout is its alias since 3.10) — the
    real timeout shape at the boundary D4 pins ("2.0 s on the socket"). The
    injected timeout stands in for the real 2 s wait: the test must not
    burn wall-clock (DD-0009 §6's S2 row: "timeout injected, not real 2 s").

    Red state: `dod.updatecheck` missing — ModuleNotFoundError on the
    in-function import (declared).
    """
    import dod.updatecheck  # lazy import — the declared red

    installed = _installed_version()
    _patch_registry(monkeypatch, dod.updatecheck, exc=TimeoutError("version check timed out"))

    code = main(["version"])
    captured = capsys.readouterr()

    _assert_silent_report(code, captured.out, captured.err, installed)


# Trace: UC-0018 S2 (FR-6, AC-6)
@pytest.mark.parametrize(
    "failure",
    [
        # DD-0009 §3 lists malformed JSON and HTTP error among the
        # exceptions fetch_latest_version converts to None — both shapes
        # must leave `dod version` untouched.
        pytest.param(
            {"response": _FakeRegistryResponse(b"{this is not valid json")},
            id="malformed-json",
        ),
        pytest.param(
            {"exc": urllib.error.HTTPError(PYPI_JSON_URL, 404, "Not Found", {}, None)},
            id="http-error",
        ),
    ],
)
def test_registry_error_reports_installed_version_silently(
    failure: dict[str, object],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A registry error — malformed JSON body or a non-200 HTTP response —
    fails silently exactly like a dead connection: installed version
    reported, exit 0, no traceback (FR-6/AC-6; DD-0009 §3: "converts every
    exception (URLError, timeout, HTTP error, JSON decode, missing key) to
    None"; DD-0009 §4's row: silent, exit 0).

    Why both shapes: D4's silent-fail contract names "non-200, malformed
    JSON" explicitly — one parametrized test pins both registry-side
    failure modes through the same shared silence assertion.

    Red state: `dod.updatecheck` missing — ModuleNotFoundError on the
    in-function import (declared).
    """
    import dod.updatecheck  # lazy import — the declared red

    installed = _installed_version()
    _patch_registry(monkeypatch, dod.updatecheck, **failure)

    code = main(["version"])
    captured = capsys.readouterr()

    _assert_silent_report(code, captured.out, captured.err, installed)


# Trace: UC-0018 S1 boundary (FR-5, AC-2; HLD-0004 D4: second line ONLY when
# a newer published version resolves)
@pytest.mark.parametrize("case", ["same", "older"])
def test_same_or_older_version_prints_no_availability_noise(
    case: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Registry resolves to the SAME or an OLDER version → no availability
    line at all: the output is exactly the installed version, exit 0
    (HLD-0004 D4/§2.2: the second line "appears only when a newer published
    version resolves"; DD-0009 §3: printed only when is_newer is True;
    FR-5/AC-2: the report stays honest about what is installed).

    Why assert the registry WAS consulted: "no noise" must mean "checked,
    found nothing newer" — a check that never ran would pass the text
    assertions while breaking FR-6's inline-reporting job.

    Why both same and older: is_newer's boundary is the pinned rule —
    equal versions are NOT an update (D8's plain-segment comparison), and
    an older published version must never nag either.

    Red state: `dod.updatecheck` missing — ModuleNotFoundError on the
    in-function import (declared).
    """
    import dod.updatecheck  # lazy import — the declared red

    installed = _installed_version()
    latest = installed if case == "same" else _older_than(installed)
    payload = json.dumps({"info": {"version": latest}}).encode("utf-8")
    calls = _patch_registry(monkeypatch, dod.updatecheck, response=_FakeRegistryResponse(payload))

    code = main(["version"])
    captured = capsys.readouterr()

    _assert_silent_report(code, captured.out, captured.err, installed)
    assert calls, "the registry was never consulted"
