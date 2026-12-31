# Trace: DD-0004 §3
"""Deterministic report rendering — DD-0004 §3 (as amended by slice a).

Why: `dod check` must render its results identically on every run
(HLD-0001 §9.2): this module is the only place that turns a run's
`list[CheckResult]` into the human-readable text report or the
SchemaVersion-1 JSON report. Both renderers return strings — the CLI
(DD-0004 §1) is the only stdout writer above it; rendering never prints.

Input shape (recorded in §8): §3's `list[CheckResult]` input supersedes
HLD §1's M6 flat-`findings` shape (`render_text(findings)` /
`render_json(findings)`); the HLD is untouched (not DD-0004-owned), and
this supersession is the record.

Determinism (HLD-0001 §9.2 rule 5, G14 2026-12-20 §8): one sort pass per
call — results by (stage, check_id) and findings by (path, line), None
ranks FIRST (a None `stage` before 0, a None `line` before 1) — so input
order never leaks into output. G11 (2026-12-20 §8): `render_json` is the
one impure report function — it reads the monotonic end clock for
`duration_ms`; no wall-clock read, nothing else time-derived.
"""

from __future__ import annotations

import json
import time

from dod.gates import CheckResult, Finding

__all__ = ["render_json", "render_text"]

# Why a module constant: §3 pins the color mapping (WARN yellow, FAIL red,
# PASS green) as data — the renderers never hardcode SGR codes ad hoc, and
# the codes 33/31/32 are the ANSI standard for exactly those colors.
_SEVERITY_SGR: dict[str, int] = {"WARN": 33, "FAIL": 31}
_PASS_SGR = 32
_RESET_SGR = "\x1b[0m"


def _stage_sort_key(result: CheckResult) -> tuple[bool, int, str]:
    """Sort key for one check result (DD-0004 §3, G14).

    Why the triple: Python cannot compare None with int, so the None-first
    rule (G14: a None `stage` ranks before 0, not merely before None) is
    encoded as (stage-present-flag, stage-or-0, check_id) — False < True
    puts stage-less checks first, and the stage-or-0 keeps the int order
    intact. Sorted by (stage, check_id) per HLD-0001 §9.2 rule 5.
    """
    return (
        result.stage is not None,
        result.stage if result.stage is not None else 0,
        result.check_id,
    )


def _finding_sort_key(finding: Finding) -> tuple[str, bool, int]:
    """Sort key for one finding (DD-0004 §3, G14).

    Why the triple: within a check the key is (path, line) with G14's
    None-first rule — a None `line` (file-level finding) ranks before any
    int (before 1), never conflated with line 0. Same flag-or-0 encoding
    as the stage key.
    """
    return (
        finding.path,
        finding.line is not None,
        finding.line if finding.line is not None else 0,
    )


def _sorted_results(results: list[CheckResult]) -> list[tuple[CheckResult, tuple[Finding, ...]]]:
    """The ONE sort pass (HLD-0001 §9.2 rule 5): results by (stage, check_id),
    each result's findings by (path, line), None ranks first (G14).

    Why shared by both renderers: determinism means the sort happens before
    ANY output, once — a renderer that sorted separately (or relied on dict
    order) could let input order leak into output. Returning the sorted
    findings alongside each result keeps the two renderers on one ordering.
    """
    return [
        (result, tuple(sorted(result.findings, key=_finding_sort_key)))
        for result in sorted(results, key=_stage_sort_key)
    ]


def _finding_line(finding: Finding, *, color: bool) -> str:
    """One finding as its §3-pinned line (DD-0004 §3, G14).

    Why the conditional location: `line=None` omits the line component
    (`path: SEVERITY [id] message`) — never the string "None" (Python's
    repr leaking into output) and never a coerced `:0:` (the ruling's
    rejected alternative: "no line" must never conflate with line 0).
    Color wraps only the severity token (SGR + reset) so no escape bleeds
    into the path/message bytes; messages render verbatim (HLD §9.3).
    """
    location = finding.path if finding.line is None else f"{finding.path}:{finding.line}"
    severity = finding.severity
    sgr = _SEVERITY_SGR.get(severity)
    if color and sgr is not None:
        severity = f"\x1b[{sgr}m{severity}{_RESET_SGR}"
    return f"{location}: {severity} [{finding.check}] {finding.message}"


def _footer(results: list[CheckResult], *, color: bool) -> str:
    """The §3-pinned footer line (DD-0004 §3): the verdict CI greps.

    Why the counts stay plural regardless of value: §3 pins the template
    `n checks, m findings (k fixable) -> PASS|FAIL`, not its
    singular/plural agreement — no fixture asserts a singular form. PASS
    holds iff every CheckResult.ok (no FAIL finding anywhere). Color wraps
    only the verdict word (PASS green / FAIL red, §3).
    """
    n_checks = len(results)
    n_findings = sum(len(result.findings) for result in results)
    n_fixable = sum(sum(1 for f in result.findings if f.fixable) for result in results)
    ok = all(result.ok for result in results)
    verdict = "PASS" if ok else "FAIL"
    if color:
        sgr = _PASS_SGR if ok else _SEVERITY_SGR["FAIL"]
        verdict = f"\x1b[{sgr}m{verdict}{_RESET_SGR}"
    return f"{n_checks} checks, {n_findings} findings ({n_fixable} fixable) -> {verdict}"


# Trace: DD-0004 §3
def render_text(results: list[CheckResult], *, color: bool) -> str:
    """Render the human-readable report as one string (DD-0004 §3).

    Contract (§3): grouped by check id (contiguous blocks — the shared
    sort pass guarantees it); findings as
    `path:line: SEVERITY [id] message` (G14: `line=None` omits the line
    component); footer `n checks, m findings (k fixable) -> PASS|FAIL`;
    ANSI color only when `color=True` (WARN yellow, FAIL red, PASS green);
    no glyphs. Empty results render the footer alone.

    Why the caller owns `color`: §3 puts the TTY/NO_COLOR decision on the
    CLI side (DD-0004 §2's dispatch pin — inlined in cmd_check, slice h) — this function reads nothing
    but its inputs (no env, no TTY probe), so rendering stays testable.
    """
    lines = [
        _finding_line(finding, color=color)
        for _result, findings in _sorted_results(results)
        for finding in findings
    ]
    lines.append(_footer(results, color=color))
    return "\n".join(lines) + "\n"


# Trace: DD-0004 §3
def render_json(results: list[CheckResult], *, started_ms: int) -> str:
    """Render the machine-readable report as one string (DD-0004 §3).

    Contract (§3): SchemaVersion 1 —
    `{"version": 1, "ok": bool, "duration_ms": int, "checks": [{"id",
    "stage", "ok", "findings": [...]}]}`; keys sorted, LF, no trailing
    whitespace. Finding elements mirror the `Finding` dataclass fields
    verbatim (G13: `check`, `severity`, `path`, `line`, `message`,
    `fixable`); `line`/`stage` render `null` when None (G14).

    Why the end-clock read here: G11 (2026-12-20 §8) — `duration_ms =
    int(time.monotonic() * 1000) - started_ms`, both ends integer ms of
    the same monotonic clock, no wall-clock read (HLD §9.2). This makes
    render_json the one impure report function: two renders of identical
    input differ in `duration_ms` only; everything else is byte-stable.

    The schema is public surface: additive changes only; bump the version
    on breaking ones. Per-check `ok` mirrors `CheckResult.ok`; the
    top-level `ok` is all-checks-ok (↔ HLD exit-0 "no FAILs") — the
    recorded assumption from slice e, confirmed here.
    """
    duration_ms = int(time.monotonic() * 1000) - started_ms
    payload = {
        "version": 1,
        "ok": all(result.ok for result in results),
        "duration_ms": duration_ms,
        "checks": [
            {
                "id": result.check_id,
                "stage": result.stage,
                "ok": result.ok,
                "findings": [
                    {
                        "check": finding.check,
                        "severity": finding.severity,
                        "path": finding.path,
                        "line": finding.line,
                        "message": finding.message,
                        "fixable": finding.fixable,
                    }
                    for finding in findings
                ],
            }
            for result, findings in _sorted_results(results)
        ],
    }
    return json.dumps(payload, sort_keys=True)
