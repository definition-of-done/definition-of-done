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

STUB: slice DD-0004f implements both renderers per §3 — text: grouped by
check id, `path:line: SEVERITY [id] message` findings, footer line, ANSI
only when stdout is a TTY and NO_COLOR unset; JSON: SchemaVersion 1, keys
sorted, LF, no trailing whitespace. The signatures are pinned in §3 / the
binding API summary, so slice DD-0004e's tests fail behaviourally, never
at import (DD-0002b lesson).
"""

from __future__ import annotations

from dod.gates import CheckResult

__all__ = ["render_json", "render_text"]


# Trace: DD-0004 §3
def render_text(results: list[CheckResult], *, color: bool) -> str:
    """Render the human-readable report as one string (DD-0004 §3).

    Contract (§3): grouped by check id; findings as
    `path:line: SEVERITY [id] message`; footer
    `n checks, m findings (k fixable) -> PASS|FAIL`; ANSI color only when
    stdout is a TTY and NO_COLOR is unset (WARN yellow, FAIL red, PASS
    green); no glyphs. Empty results render the footer alone.

    STUB: slice DD-0004f implements the contract. The keyword-only
    `color` flag is pinned as-is — no extra parameters.
    """
    raise NotImplementedError("DD-0004f: render_text (DD-0004 §3)")


# Trace: DD-0004 §3
def render_json(results: list[CheckResult], *, started_ms: int) -> str:
    """Render the machine-readable report as one string (DD-0004 §3).

    Contract (§3): SchemaVersion 1 —
    `{"version": 1, "ok": bool, "duration_ms": int, "checks": [{"id",
    "stage", "ok", "findings": [...]}]}`; keys sorted, LF, no trailing
    whitespace. The schema is public surface: additive changes only; bump
    the version on breaking ones.

    STUB: slice DD-0004f implements the contract. `started_ms` in vs
    `duration_ms` out is open question G11 (§8, `human_actions.md` §5) —
    the signature stays pinned until the human resolves it; no extra
    clock reads, no extra parameters here.
    """
    raise NotImplementedError("DD-0004f: render_json (DD-0004 §3)")
