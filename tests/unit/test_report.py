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


# Trace: DD-0004 §3, UC-0003
def test_render_text_renders_each_finding_as_the_pinned_line_format() -> None:
    # Why: §3 pins the finding line as `path:line: SEVERITY [id] message`, and
    # HLD-0001 §9.3 pins messages to render verbatim (the report never rewrites
    # a check's text) — so every field must appear exactly, in that order.
    results = _clean_results()
    text = render_text(results, color=False)
    for result in results:
        for finding in result.findings:
            assert _finding_line(finding) in text


# Trace: DD-0004 §3, UC-0003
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


# Trace: DD-0004 §3, UC-0003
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


# Trace: DD-0004 §3, UC-0003
def test_render_text_of_reversed_input_builds_renders_identically() -> None:
    # Why: determinism (HLD-0001 §9.2) — the same findings in a different input
    # order must render byte-identically; input order never leaks into output.
    results = _scrambled_results()
    forward = render_text(results, color=False)
    backward = render_text(list(reversed(results)), color=False)
    assert forward == backward


# Trace: DD-0004 §3, UC-0003
def test_render_text_footer_passes_when_every_result_is_ok() -> None:
    # Why: §3 pins the footer `n checks, m findings (k fixable) -> PASS|FAIL`;
    # PASS holds iff every CheckResult.ok (no FAIL findings anywhere).
    text = render_text(_clean_results(), color=False)
    assert "2 checks, 3 findings (1 fixable) -> PASS" in text


# Trace: DD-0004 §3, UC-0003
def test_render_text_footer_fails_when_any_result_carries_a_fail_finding() -> None:
    # Why: one FAIL finding anywhere flips the verdict to FAIL — the WARN-only
    # run above passes with identical counts, so the verdict tracks severity.
    text = render_text(_dirty_results(), color=False)
    assert "2 checks, 3 findings (1 fixable) -> FAIL" in text


# Trace: DD-0004 §3, UC-0003
def test_render_text_empty_results_render_the_footer_alone() -> None:
    # Why: §3 — `dod check` on a clean repo prints one line, not a shrug: the
    # footer alone, with nothing above it.
    text = render_text([], color=False)
    assert text.strip() == "0 checks, 0 findings (0 fixable) -> PASS"
    assert len(text.strip().splitlines()) == 1


# -------------------------------------------------------- render_text: color


# Trace: DD-0004 §3, UC-0003
def test_render_text_without_color_emits_no_ansi_escapes() -> None:
    # Why: §3 — ANSI is opt-in (color=True); plain output must carry no escape
    # at all (CI logs, redirected output, non-TTY runs).
    for results in (_clean_results(), _dirty_results(), []):
        assert "\x1b" not in render_text(results, color=False)


# Trace: DD-0004 §3, UC-0003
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


# Trace: DD-0004 §3, UC-0003
def test_render_text_contains_no_glyphs_in_either_color_mode() -> None:
    # Why: §3 — no glyphs (Windows terminals, CI logs); every character of the
    # output must be plain ASCII in both color modes.
    for results in (_clean_results(), _dirty_results()):
        for color in (True, False):
            assert render_text(results, color=color).isascii()


# -------------------------------------------------------- render_json: schema


# Trace: DD-0004 §3, UC-0003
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


# Trace: DD-0004 §3, UC-0003
def test_render_json_sorts_the_keys_of_every_object() -> None:
    # Why: §3 — keys sorted (sort_keys). json.loads' plain dict preserves
    # document order, so list(...) reads the raw key order off the wire.
    data = json.loads(render_json(_clean_results(), started_ms=_now_ms()))
    assert list(data) == sorted(data)
    for entry in data["checks"]:
        assert list(entry) == sorted(entry)


# Trace: DD-0004 §3, UC-0003
def test_render_json_uses_lf_endings_and_has_no_trailing_whitespace() -> None:
    # Why: §3 — LF line endings, no trailing whitespace (byte-level contract
    # under HLD-0001 §9.2 determinism).
    text = render_json(_clean_results(), started_ms=_now_ms())
    assert "\r" not in text
    for line in text.split("\n"):
        assert line == line.rstrip()


# ------------------------------------------------------ render_json: timing


# Trace: DD-0004 §3, UC-0003
def test_render_json_duration_ms_is_a_non_negative_int() -> None:
    # Why: G11 pins `duration_ms` to the monotonic-clock difference — an int
    # of integer milliseconds, never a float and never negative.
    duration = json.loads(render_json(_clean_results(), started_ms=_now_ms()))["duration_ms"]
    assert isinstance(duration, int) and not isinstance(duration, bool)
    assert duration >= 0


# Trace: DD-0004 §3, UC-0003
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


# Trace: DD-0004 §3, UC-0003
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


# Trace: DD-0004 §3, UC-0003
def test_render_json_of_reversed_input_builds_renders_identically_after_normalization() -> None:
    # Why: HLD-0001 §9.2 rule 5 — the same findings in a different input order
    # must produce identical output; `duration_ms` is normalized per G11 (the
    # one field allowed to vary between calls).
    results = _scrambled_results()
    forward = render_json(results, started_ms=_now_ms())
    backward = render_json(list(reversed(results)), started_ms=_now_ms())
    assert _normalize_duration(forward) == _normalize_duration(backward)


# Trace: DD-0004 §3, UC-0003
def test_render_json_orders_check_entries_by_stage_and_id() -> None:
    # Why: §9.2 rule 5's sort key leads with (stage, check_id) — the checks
    # array must follow it, or the output would depend on input order (the
    # input here is scrambled against the sort order).
    data = json.loads(render_json(_scrambled_results(), started_ms=_now_ms()))
    order = [(entry["stage"], entry["id"]) for entry in data["checks"]]
    assert order == sorted(order)


# e-extension (2026-12-20): the G13 + G14 public-surface pins, ruled in
# DD-0004 §8 AFTER slice e committed — this test-first increment lands before
# slice f implements them (Golden Rule: tests precede implementation). G13:
# JSON finding elements mirror the `Finding` dataclass fields verbatim
# (`check`, `severity`, `path`, `line`, `message`, `fixable`). G14: a
# `line=None` finding omits the line component in text and renders
# `"line": null` in JSON; a `stage=None` check renders `"stage": null`; None
# ranks FIRST in both sorts (a None `line` before any int, a None `stage`
# before 0). Red state: every test here fails through the stub bodies'
# NotImplementedError("DD-0004f: ..."), exactly like slice e's 18.


# ----------------------------------------------- G13/G14: helpers + fixtures


def _lineless_finding_line(finding: Finding) -> str:
    """The G14-pinned rendering of a lineless finding (DD-0004 §8).

    Why this shape: `Finding.line=None` omits the line component —
    `path: SEVERITY [id] message` — never the string "None" (Python's None
    repr leaking into output) and never a coerced 0 (the ruling's rejected
    alternative: "no line" must never conflate with line 0).
    """
    return f"{finding.path}: {finding.severity} [{finding.check}] {finding.message}"


def _lineless_results() -> list[CheckResult]:
    """Two checks carrying G14's None cases, input order against sort order.

    Why this shape: TST.zulu (stage 5) leads the input against the sorted
    order, mirroring _scrambled_results — input order must never leak into
    output. TST.alpha's three findings share one path with lines [2, None, 1]:
    the path tie isolates the line sort, so the rendered order (None, 1, 2 —
    G14: None ranks first) can only come from the sort. TST.zulu carries a
    second None case (a file-level finding beside a numbered one), so both
    checks exercise None placement.
    """
    return [
        _result(
            "TST.zulu",
            5,
            (
                Finding(
                    check="TST.zulu",
                    severity="WARN",
                    path="docs/TST-zfile.md",
                    line=None,
                    message="zulu file-level defect",
                ),
                _finding("TST.zulu", "WARN", "docs/TST-zfile.md", 3, "zulu numbered defect"),
            ),
        ),
        _result(
            "TST.alpha",
            2,
            (
                _finding("TST.alpha", "WARN", "docs/TST-same.md", 2, "second numbered defect"),
                Finding(
                    check="TST.alpha",
                    severity="WARN",
                    path="docs/TST-same.md",
                    line=None,
                    message="no line at all",
                ),
                _finding("TST.alpha", "WARN", "docs/TST-same.md", 1, "first numbered defect"),
            ),
        ),
    ]


def _stageless_results() -> list[CheckResult]:
    """Three checks, one stage-less (stage=None), input order against sort order.

    Why this shape: stage-less checks are real (HLD-0001 §9.2 rule 3;
    DD-0003 §1 — ID001, ORP001, TR001/TR002 run at every stage), and G14 pins
    their sort placement: a None stage ranks before any stage number. The
    input puts TST.zulu (stage 5) first and TST.mike (stage None) second —
    against the sorted order (None, 2, 5) — so the JSON checks-array order
    under test can only come from the sort, never from input order.
    """
    return [
        _result(
            "TST.zulu",
            5,
            (_finding("TST.zulu", "WARN", "docs/TST-z.md", 9, "zulu warning"),),
        ),
        # Why constructed directly: _result types stage as int; the stage-less
        # case is the real CheckResult shape (stage: int | None, DD-0003 §1).
        CheckResult(
            check_id="TST.mike",
            stage=None,
            findings=(_finding("TST.mike", "WARN", "docs/TST-m.md", 4, "mike warning"),),
        ),
        _result(
            "TST.alpha",
            2,
            (_finding("TST.alpha", "WARN", "docs/TST-a.md", 1, "alpha warning"),),
        ),
    ]


# ---------------------------------------------------- G13: JSON element keys


# Trace: DD-0004 §3, UC-0003
def test_render_json_finding_elements_mirror_the_finding_dataclass_fields() -> None:
    # Why: G13 ruled 2026-12-20 (DD-0004 §8) — the element shape inside
    # `findings: [...]` mirrors the `Finding` dataclass fields verbatim:
    # `check`, `severity`, `path`, `line`, `message`, `fixable`; no translation
    # layer, no second public vocabulary. The container key sets are frozen by
    # slice e; this pins the ELEMENT shape — the dataclass is the canonical
    # shape. The element's values must equal the dataclass fields; §3's "keys
    # sorted" applies to every object, elements included.
    results = [
        _result(
            "TST.alpha",
            2,
            (
                _finding(
                    "TST.alpha", "WARN", "docs/TST-one.md", 4, "every field populated", fixable=True
                ),
            ),
        ),
    ]
    data = json.loads(render_json(results, started_ms=_now_ms()))
    elements = data["checks"][0]["findings"]
    assert len(elements) == 1
    element = elements[0]
    assert set(element) == {"check", "severity", "path", "line", "message", "fixable"}
    assert list(element) == sorted(element)
    assert element == {
        "check": "TST.alpha",
        "severity": "WARN",
        "path": "docs/TST-one.md",
        "line": 4,
        "message": "every field populated",
        "fixable": True,
    }


# ------------------------------------------------ G14: None rendering + sort


# Trace: DD-0004 §3, UC-0003
def test_render_text_renders_a_lineless_finding_without_a_line_component() -> None:
    # Why: G14 ruled 2026-12-20 (DD-0004 §8) — a `line=None` finding renders
    # `path: SEVERITY [id] message`: the line component is OMITTED. Neither
    # the string "None" (Python's None repr leaking into output) nor a coerced
    # `:0:` may appear anywhere in the text (the ruling's rejected alternative:
    # coercion to 0 is lossy — "no line" must never conflate with line 0).
    finding = Finding(
        check="TST.alpha",
        severity="WARN",
        path="docs/TST-one.md",
        line=None,
        message="file-level defect: whole file",
    )
    text = render_text([_result("TST.alpha", 2, (finding,))], color=False)
    assert _lineless_finding_line(finding) in text
    assert "None" not in text
    assert ":0:" not in text


# Trace: DD-0004 §3, UC-0003
def test_render_text_sorts_a_lineless_finding_before_numbered_lines() -> None:
    # Why: G14 ruled 2026-12-20 (DD-0004 §8) — None ranks FIRST: a None `line`
    # sorts before any int (before 1). HLD-0001 §9.2 rule 5's within-check key
    # is (path, line); the fixture's three TST.alpha findings share one path,
    # so the rendered order isolates the line sort: None, then 1, then 2 —
    # regardless of the input order [2, None, 1].
    text = render_text(_lineless_results(), color=False)
    none_pos = text.index("no line at all")
    first_pos = text.index("first numbered defect")
    second_pos = text.index("second numbered defect")
    assert none_pos < first_pos < second_pos


# Trace: DD-0004 §3, UC-0003
def test_render_text_of_reversed_input_builds_renders_identically_with_none_cases() -> None:
    # Why: determinism (HLD-0001 §9.2) — the same results in a different input
    # order must render byte-identically; input order never leaks into output.
    # Mirrors slice e's reversed-identity test on a fixture carrying G14's None
    # cases (a None line in every check, checks in scrambled order): reversing
    # the results list must not move a single line.
    results = _lineless_results()
    forward = render_text(results, color=False)
    backward = render_text(list(reversed(results)), color=False)
    assert forward == backward


# Trace: DD-0004 §3, UC-0003
def test_render_json_renders_a_lineless_finding_with_a_null_line() -> None:
    # Why: G14 ruled 2026-12-20 (DD-0004 §8) — `Finding.line=None` is real
    # (file-level findings exist, HLD-0001 §9.2 rule 3) and renders as JSON
    # `"line": null` — never the string "None", never a coerced 0 (the ruling's
    # rejected alternative: coercion is lossy; "no line" must never conflate
    # with line 0).
    results = [
        _result(
            "TST.alpha",
            2,
            (
                Finding(
                    check="TST.alpha",
                    severity="WARN",
                    path="docs/TST-one.md",
                    line=None,
                    message="file-level defect: whole file",
                ),
            ),
        ),
    ]
    data = json.loads(render_json(results, started_ms=_now_ms()))
    element = data["checks"][0]["findings"][0]
    assert element["line"] is None


# Trace: DD-0004 §3, UC-0003
def test_render_json_renders_a_stageless_check_with_a_null_stage() -> None:
    # Why: G14 ruled 2026-12-20 (DD-0004 §8) — `CheckResult.stage=None`
    # renders as `"stage": null`. The per-check key set {id, stage, ok,
    # findings} is frozen (slice e), so the key stays and carries null — the
    # ruling's rejected alternative: omitting `stage` would break the frozen
    # key set.
    data = json.loads(render_json(_stageless_results(), started_ms=_now_ms()))
    by_id = {entry["id"]: entry for entry in data["checks"]}
    assert by_id["TST.mike"]["stage"] is None


# Trace: DD-0004 §3, UC-0003
def test_render_json_sorts_stageless_check_entries_first() -> None:
    # Why: G14 ruled 2026-12-20 (DD-0004 §8) — a None `stage` ranks before any
    # stage number (before 0): stage-less checks lead their group. The input
    # runs against the sorted order (zulu 5, mike None, alpha 2), so the order
    # asserted below can only come from the sort itself, never input order.
    data = json.loads(render_json(_stageless_results(), started_ms=_now_ms()))
    order = [(entry["stage"], entry["id"]) for entry in data["checks"]]
    assert order == [(None, "TST.mike"), (2, "TST.alpha"), (5, "TST.zulu")]


# Trace: DD-0004 §3, UC-0003
def test_render_json_sorts_lineless_findings_first_within_a_check() -> None:
    # Why: G14 ruled 2026-12-20 (DD-0004 §8) — within one check, a None `line`
    # leads the findings array (None ranks first; file-level findings lead
    # their group). Both fixture checks carry a None case: TST.alpha's input
    # lines are [2, None, 1], TST.zulu's are [None, 3]; both must render
    # None-first.
    data = json.loads(render_json(_lineless_results(), started_ms=_now_ms()))
    by_id = {entry["id"]: entry for entry in data["checks"]}
    assert [element["line"] for element in by_id["TST.alpha"]["findings"]] == [None, 1, 2]
    assert [element["line"] for element in by_id["TST.zulu"]["findings"]] == [None, 3]


# Trace: DD-0004 §3, UC-0003
def test_render_json_of_reversed_input_builds_renders_identically_with_none_cases() -> None:
    # Why: HLD-0001 §9.2 rule 5 — the same results in a different input order
    # must produce identical output; `duration_ms` is normalized per G11 (the
    # one field allowed to vary between calls — never assert a fixed value).
    # Mirrors slice e's reversed-identity test on the G14 None-case fixtures:
    # the None-first sorts must not depend on input order.
    for results in (_lineless_results(), _stageless_results()):
        forward = render_json(results, started_ms=_now_ms())
        backward = render_json(list(reversed(results)), started_ms=_now_ms())
        assert _normalize_duration(forward) == _normalize_duration(backward)
