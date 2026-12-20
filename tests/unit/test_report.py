# Trace: DD-0004 §3, UC-0003
"""Failing tests for report rendering — DD-0004 §3 (as amended by G11, 2026-12-20).

Why: `dod check` must render identically on every run (HLD-0001 §9.2): this
suite pins what slice DD-0004f's `render_text`/`render_json` must produce —
grouping, the finding-line format, the footer verdict, the color rules, and
the SchemaVersion-1 JSON key snapshot — before any of it exists. Red must be
behavioural: the slice-b stubs import cleanly, and every failure surfaces from
the stub bodies' `NotImplementedError("DD-0004f: ...")` on a call/assert path
(DD-0002b lesson). No data-pin exceptions: the stubs carry no real data, so
nothing here can pass yet.

G11 ruling (2026-12-20, DD-0004 §8): `duration_ms` is derived inside
`render_json` from the end clock, so two renders of identical input differ in
it — the byte-stability test asserts `duration_ms` is an int >= 0, replaces it
with a fixed value, and compares everything else byte-exactly. No test asserts
a fixed `duration_ms` value.

Scope note: the CLI-side NO_COLOR/TTY decision (§2's `emit`, exercised through
`main()` per §7) is deliberately NOT tested here — `cmd_check`/`cmd_trace` are
`DD-0004h` stubs, so a main()-level test would red on the wrong slice and stay
red after slice f. This suite pins the renderers' pinned surface directly; the
main()-level seam is a gap-for-human (recorded in DD-0004e's report).

Scenario coverage: @UC-0003 — CI integration: the report is the artifact CI
greps (footer verdict, `--json` schema); DD-0004 §7 anchors this file to
UC-0003.
"""

from __future__ import annotations

import json
import re
import time

from dod.gates import CheckResult, Finding
from dod.report import render_json, render_text


def _finding(
    check: str,
    severity: str,
    path: str,
    line: int,
    message: str,
    *,
    fixable: bool = False,
) -> Finding:
    """One canned Finding with distinct values per field (DD-0003 §1's real shape).

    Why distinct values: the renderer must place every field
    (`path:line: SEVERITY [id] message`), so each field carries a unique,
    recognizable value — identical placeholders would let a misplaced or
    dropped field pass unnoticed.
    """
    return Finding(
        check=check,
        severity=severity,
        path=path,
        line=line,
        message=message,
        fixable=fixable,
    )


def _result(check_id: str, stage: int, findings: tuple[Finding, ...]) -> CheckResult:
    """One CheckResult wrapping the given findings (DD-0003 §1's real shape)."""
    return CheckResult(check_id=check_id, stage=stage, findings=findings)


def _finding_line(finding: Finding) -> str:
    """The §3-pinned rendering of one finding: `path:line: SEVERITY [id] message`."""
    return f"{finding.path}:{finding.line}: {finding.severity} [{finding.check}] {finding.message}"


def _clean_results() -> list[CheckResult]:
    """A passing run: two checks, WARN-only findings, one fixable (DD-0004 §3).

    2 checks / 3 findings / 1 fixable, no FAIL — the footer must read
    `2 checks, 3 findings (1 fixable) -> PASS`. Counts stay plural on purpose:
    §3 pins the template `n checks, m findings (k fixable)`, not its
    singular/plural agreement, so no fixture asserts a singular form.
    """
    return [
        _result(
            "TST.alpha",
            2,
            (
                _finding(
                    "TST.alpha",
                    "WARN",
                    "docs/TST-one.md",
                    1,
                    "first alpha warning: fix now",
                    fixable=True,
                ),
                _finding("TST.alpha", "WARN", "docs/TST-two.md", 7, "second alpha warning"),
            ),
        ),
        _result(
            "TST.beta",
            3,
            (_finding("TST.beta", "WARN", "docs/TST-three.md", 3, "beta warning"),),
        ),
    ]


def _dirty_results() -> list[CheckResult]:
    """A failing run: same counts as the clean run, one FAIL among them.

    2 checks / 3 findings / 1 fixable, one FAIL — the footer must read
    `2 checks, 3 findings (1 fixable) -> FAIL`: PASS holds iff every
    CheckResult.ok, and CheckResult.ok is False when any finding carries
    severity FAIL (DD-0003 §1).
    """
    return [
        _result(
            "TST.alpha",
            2,
            (
                _finding("TST.alpha", "FAIL", "docs/TST-one.md", 1, "alpha failure"),
                _finding("TST.alpha", "WARN", "docs/TST-two.md", 7, "alpha warning"),
            ),
        ),
        _result(
            "TST.beta",
            3,
            (_finding("TST.beta", "WARN", "docs/TST-three.md", 3, "beta warning", fixable=True),),
        ),
    ]


def _scrambled_results() -> list[CheckResult]:
    """Two checks whose input order runs against the sort order (HLD-0001 §9.2).

    Why scrambled: rule 5 pins output order to (stage, check_id, path, line)
    and forbids input order leaking into output — the input puts TST.zulu
    (stage 5) first with path-scrambled findings, so a renderer that preserves
    input order renders differently from one that sorts.
    """
    return [
        _result(
            "TST.zulu",
            5,
            (
                _finding("TST.zulu", "WARN", "docs/TST-z.md", 9, "zulu second"),
                _finding("TST.zulu", "WARN", "docs/TST-a.md", 1, "zulu first"),
            ),
        ),
        _result(
            "TST.alpha",
            2,
            (
                _finding("TST.alpha", "WARN", "docs/TST-m.md", 5, "alpha second"),
                _finding("TST.alpha", "WARN", "docs/TST-b.md", 2, "alpha first"),
            ),
        ),
    ]


# G11 ruling (2026-12-20, DD-0004 §8): `duration_ms` is the one field allowed
# to vary between renders of the same input (end-clock read inside the call),
# so byte comparisons normalize it — and only it — before comparing.
_DURATION_FIELD = re.compile(r'"duration_ms":\s*\d+')


def _normalize_duration(text: str) -> str:
    """Replace the `duration_ms` value with a fixed one, keeping all other bytes.

    Why: G11 makes `render_json` the one impure report function — two renders
    of identical input differ in `duration_ms` by construction. The
    byte-stability contract is everything else; the int >= 0 assertion on the
    value is made separately, before normalization. Never assert a fixed value.
    """
    return _DURATION_FIELD.sub('"duration_ms": 0', text)


def _now_ms() -> int:
    """Integer milliseconds of the monotonic clock — G11's unit on both ends."""
    return int(time.monotonic() * 1000)


# ------------------------------------------------------ render_text: content


def test_render_text_renders_each_finding_as_the_pinned_line_format() -> None:
    # Why: §3 pins the finding line as `path:line: SEVERITY [id] message`, and
    # HLD-0001 §9.3 pins messages to render verbatim (the report never rewrites
    # a check's text) — so every field must appear exactly, in that order.
    results = _clean_results()
    text = render_text(results, color=False)
    for result in results:
        for finding in result.findings:
            assert _finding_line(finding) in text


def test_render_text_groups_findings_of_one_check_in_a_contiguous_block() -> None:
    # Why: §3 — "grouped by check id": one check's findings form one block,
    # never interleaved with another check's. The block layout itself is
    # unpinned, so the assertion is positional (no interleaving), not textual.
    text = render_text(_scrambled_results(), color=False)
    by_id = {result.check_id: result.findings for result in _scrambled_results()}
    alpha = [text.index(_finding_line(f)) for f in by_id["TST.alpha"]]
    zulu = [text.index(_finding_line(f)) for f in by_id["TST.zulu"]]
    # TST.alpha (stage 2) sorts before TST.zulu (stage 5) — its block is first.
    assert max(alpha) < min(zulu)


def test_render_text_orders_findings_by_stage_check_id_path_and_line() -> None:
    # Why: HLD-0001 §9.2 rule 5 — output follows (stage, check_id, path, line)
    # regardless of input order; the scrambled input runs against that order.
    results = _scrambled_results()
    text = render_text(results, color=False)
    expected_order = [
        _finding_line(f)
        for result in sorted(results, key=lambda r: (r.stage, r.check_id))
        for f in sorted(result.findings, key=lambda f: (f.path, f.line))
    ]
    positions = [text.index(line) for line in expected_order]
    assert positions == sorted(positions)


def test_render_text_of_reversed_input_builds_renders_identically() -> None:
    # Why: determinism (HLD-0001 §9.2) — the same findings in a different input
    # order must render byte-identically; input order never leaks into output.
    results = _scrambled_results()
    forward = render_text(results, color=False)
    backward = render_text(list(reversed(results)), color=False)
    assert forward == backward


def test_render_text_footer_passes_when_every_result_is_ok() -> None:
    # Why: §3 pins the footer `n checks, m findings (k fixable) -> PASS|FAIL`;
    # PASS holds iff every CheckResult.ok (no FAIL findings anywhere).
    text = render_text(_clean_results(), color=False)
    assert "2 checks, 3 findings (1 fixable) -> PASS" in text


def test_render_text_footer_fails_when_any_result_carries_a_fail_finding() -> None:
    # Why: one FAIL finding anywhere flips the verdict to FAIL — the WARN-only
    # run above passes with identical counts, so the verdict tracks severity.
    text = render_text(_dirty_results(), color=False)
    assert "2 checks, 3 findings (1 fixable) -> FAIL" in text


def test_render_text_empty_results_render_the_footer_alone() -> None:
    # Why: §3 — `dod check` on a clean repo prints one line, not a shrug: the
    # footer alone, with nothing above it.
    text = render_text([], color=False)
    assert text.strip() == "0 checks, 0 findings (0 fixable) -> PASS"
    assert len(text.strip().splitlines()) == 1


# -------------------------------------------------------- render_text: color


def test_render_text_without_color_emits_no_ansi_escapes() -> None:
    # Why: §3 — ANSI is opt-in (color=True); plain output must carry no escape
    # at all (CI logs, redirected output, non-TTY runs).
    for results in (_clean_results(), _dirty_results(), []):
        assert "\x1b" not in render_text(results, color=False)


def test_render_text_with_color_anchors_warn_yellow_fail_red_pass_green() -> None:
    # Why: §3 pins the mapping WARN yellow / FAIL red / PASS green. The SGR
    # codes 33/31/32 are the ANSI standard for exactly those three colors, so
    # the tests pin the standard reading of the named colors; any other choice
    # is a gap for the human (recorded in the slice report), never invented.
    dirty = render_text(_dirty_results(), color=True)
    assert "\x1b[33m" in dirty  # WARN yellow
    assert "\x1b[31m" in dirty  # FAIL red
    clean = render_text(_clean_results(), color=True)
    assert "\x1b[32m" in clean  # PASS green


def test_render_text_contains_no_glyphs_in_either_color_mode() -> None:
    # Why: §3 — no glyphs (Windows terminals, CI logs); every character of the
    # output must be plain ASCII in both color modes.
    for results in (_clean_results(), _dirty_results()):
        for color in (True, False):
            assert render_text(results, color=color).isascii()


# -------------------------------------------------------- render_json: schema


def test_render_json_schema_version_1_freezes_the_key_sets() -> None:
    # Why: §7's snapshot hook — the version-1 key set is frozen public surface
    # (additive-only contract, §3): removing or renaming a pinned key fails
    # here, and an addition also fails on purpose, forcing a conscious snapshot
    # update plus a schema decision (stay additive, or bump the version).
    results = _clean_results()
    data = json.loads(render_json(results, started_ms=_now_ms()))
    assert set(data) == {"version", "ok", "duration_ms", "checks"}
    assert data["version"] == 1
    assert len(data["checks"]) == len(results)
    by_id = {entry["id"]: entry for entry in data["checks"]}
    for result in results:
        entry = by_id[result.check_id]
        assert set(entry) == {"id", "stage", "ok", "findings"}
        assert entry["stage"] == result.stage
        assert len(entry["findings"]) == len(result.findings)


def test_render_json_sorts_the_keys_of_every_object() -> None:
    # Why: §3 — keys sorted (sort_keys). json.loads' plain dict preserves
    # document order, so list(...) reads the raw key order off the wire.
    data = json.loads(render_json(_clean_results(), started_ms=_now_ms()))
    assert list(data) == sorted(data)
    for entry in data["checks"]:
        assert list(entry) == sorted(entry)


def test_render_json_uses_lf_endings_and_has_no_trailing_whitespace() -> None:
    # Why: §3 — LF line endings, no trailing whitespace (byte-level contract
    # under HLD-0001 §9.2 determinism).
    text = render_json(_clean_results(), started_ms=_now_ms())
    assert "\r" not in text
    for line in text.split("\n"):
        assert line == line.rstrip()


# ------------------------------------------------------ render_json: timing


def test_render_json_duration_ms_is_a_non_negative_int() -> None:
    # Why: G11 pins `duration_ms` to the monotonic-clock difference — an int
    # of integer milliseconds, never a float and never negative.
    duration = json.loads(render_json(_clean_results(), started_ms=_now_ms()))["duration_ms"]
    assert isinstance(duration, int) and not isinstance(duration, bool)
    assert duration >= 0


def test_render_json_duration_ms_derives_from_the_passed_started_ms() -> None:
    # Why: G11 pins `duration_ms = int(time.monotonic() * 1000) - started_ms`
    # (both ends integer ms of the same monotonic clock). The range assertion
    # pins that mapping without fixing the value: a renderer that ignored
    # `started_ms` (e.g. emitted the raw clock reading) would blow the bound.
    started = _now_ms()
    text = render_json(_clean_results(), started_ms=started)
    ended = _now_ms()
    duration = json.loads(text)["duration_ms"]
    assert isinstance(duration, int) and not isinstance(duration, bool)
    assert 0 <= duration <= ended - started


# ---------------------------------------------------- render_json: determinism


def test_render_json_is_byte_stable_across_renders_after_duration_normalization() -> None:
    # Why: G11 ruling (2026-12-20, DD-0004 §8) — `render_json` derives
    # `duration_ms` from the end clock inside the call, so two renders of the
    # same input differ there by construction. The contract is: `duration_ms`
    # is an int >= 0 (asserted per render), and everything else is
    # byte-stable. No assertion pins a fixed `duration_ms` value.
    results = _clean_results()
    started = _now_ms()
    first = render_json(results, started_ms=started)
    second = render_json(results, started_ms=started)
    for text in (first, second):
        duration = json.loads(text)["duration_ms"]
        assert isinstance(duration, int) and not isinstance(duration, bool)
        assert duration >= 0
    assert _normalize_duration(first) == _normalize_duration(second)


def test_render_json_of_reversed_input_builds_renders_identically_after_normalization() -> None:
    # Why: HLD-0001 §9.2 rule 5 — the same findings in a different input order
    # must produce identical output; `duration_ms` is normalized per G11 (the
    # one field allowed to vary between calls).
    results = _scrambled_results()
    forward = render_json(results, started_ms=_now_ms())
    backward = render_json(list(reversed(results)), started_ms=_now_ms())
    assert _normalize_duration(forward) == _normalize_duration(backward)


def test_render_json_orders_check_entries_by_stage_and_id() -> None:
    # Why: §9.2 rule 5's sort key leads with (stage, check_id) — the checks
    # array must follow it, or the output would depend on input order (the
    # input here is scrambled against the sort order).
    data = json.loads(render_json(_scrambled_results(), started_ms=_now_ms()))
    order = [(entry["stage"], entry["id"]) for entry in data["checks"]]
    assert order == sorted(order)
