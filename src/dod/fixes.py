# Trace: DD-0003 §4
"""The --fix application hook: DD-0003 §4's exhaustive fixable list (M4).

Why a module of its own (2026-12-24 human decision): the gates core
(dod.gates) is read-side - it produces findings and never writes - while
apply_fixes is the write side of the same contract. One module, one
concern (AGENTS §6), and DD-0004's CLI gets a stable import target:
from dod.fixes import apply_fixes.

The fixable list is exhaustive and closed (§4 verbatim): dod.index.drift
(IX003 - rewrite the table), dod.fm.degraded (FM002 - synthesize the
front-matter block), dod.index.expected (IX002 - create the missing
index). --fix never touches findings whose fix would change semantics
(coverage gaps, dangling edges): the tool cannot invent intent, only
formatting (AGENTS §8.2 applies here too).
"""

from __future__ import annotations

from dod.gates import CheckResult, GateContext


# Trace: DD-0003 §4
def apply_fixes(ctx: GateContext, results: list[CheckResult]) -> None:
    """Apply every fixable finding in *results*, in place (DD-0003 §4).

    Why the verbatim signature (DD-0004 §1 mirror pin): the CLI call site
    is pinned to apply_fixes(ctx, results) followed by a full re-run of
    the suite; a different signature would force a silent adaptation
    across a module boundary - DD-0004 §1 says STOP and hand off to the
    human instead, never adapt silently.

    The body lands at slice j2: dispatch by check id over the exhaustive
    §4 list; workspace errors (unwritable paths) become appended FAIL
    findings under the triggering check's id, never crashes (DD-0004 §1;
    the recorded reading lives in DD-0003j.plan).
    """
    raise NotImplementedError
