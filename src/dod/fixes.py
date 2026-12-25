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

from pathlib import Path

from dod.front_matter import render
from dod.gates import CheckResult, Finding, GateContext
from dod.index import sync_index

# Why this exact pair: §4's fixable list is exhaustive and closed, and
# both index ids share one repair call - sync_index's own branches cover
# create (no file), rewrite (paired sentinels), and append (no
# sentinels), and it returns False and writes nothing when the file is
# already current (DD-0002 §2/§5). Idempotent by construction, so a
# second finding over the same file is a no-op, not a double write.
_INDEX_CHECKS = frozenset({"dod.index.drift", "dod.index.expected"})

# In plain terms: the "---" fence line that opens and closes every
# front-matter block.
# Why a local constant: DD-0001 §1 pins the fence shape, but
# front_matter.py exposes no public constant for it (render hardcodes the
# block shape), and the FM002 repair must locate the closing fence
# itself.
_FENCE = "---"


# Trace: DD-0003 §4
def apply_fixes(ctx: GateContext, results: list[CheckResult]) -> None:
    """Apply every fixable finding in *results*, in place (DD-0003 §4).

    Why the verbatim signature (DD-0004 §1 mirror pin): the CLI call site
    is pinned to apply_fixes(ctx, results) followed by a full re-run of
    the suite; a different signature would force a silent adaptation
    across a module boundary - DD-0004 §1 says STOP and hand off to the
    human instead, never adapt silently.

    Landed at slice j2 - dispatch by check id over the exhaustive §4
    list only: the two index ids (dod.index.drift, dod.index.expected)
    both call sync_index, whose branches own create and rewrite;
    dod.fm.degraded synthesizes the block per finding (id from the
    filename stem, body preserved byte-for-byte, DD-0001 §4/§5); every
    other check id is ignored - no write, no crash. fixable=False
    findings are skipped entirely: the tool cannot invent intent, only
    formatting (§4 verbatim).

    Error mechanics (DD-0004 §1; recorded reading, DD-0003j.plan): an
    OSError from any attempt (an unwritable path, a vanished file) is
    caught and appended as ONE new FAIL CheckResult under the triggering
    check's id - CheckResult and Finding are frozen (DD-0003 §1), so
    under the verbatim -> None signature the in-place append to the
    passed list is the caller's only window, and the 13-name id set
    stays binding (no coined ids). An UNCLOSED malformed block (no
    closing fence) has no safe extraction point and inventing one would
    change semantics, so it is treated as unrepairable the same way -
    one FAIL finding, no write (flagged for human review at j3).
    """
    # Why a snapshot: the hook appends its own error results in place
    # while iterating; the snapshot pins the work set to the caller's
    # original list, so a result this hook appended can never re-enter
    # dispatch - the error channel never offers a fix, and re-dispatching
    # one would be a silent contract break waiting for a future edit.
    for result in list(results):
        for finding in result.findings:
            if not finding.fixable:
                # Why skip: §4 verbatim - a finding whose fix would
                # change semantics is never applied; fixable=False is
                # the check's own statement that the repair is not
                # mechanical (pinned by the no-op red).
                continue
            try:
                if finding.check in _INDEX_CHECKS:
                    # Why one call for both ids: sync_index owns create,
                    # rewrite, and append as its own branches and reports
                    # False (writing nothing) when already current
                    # (DD-0002 §2/§5) - the same call fixes a missing
                    # index and rewrites a drifted one, idempotently.
                    sync_index(ctx.ws, ctx.graph)
                elif finding.check == "dod.fm.degraded":
                    # Why delegated: FM002's repair is per-finding and
                    # needs its own unrepairable channel (the unclosed
                    # block), so it lives in one named helper below.
                    _synthesize_degraded_block(finding, results)
                # Why no else: §4's fixable list is exhaustive - a
                # fixable finding outside it gets no write and no crash,
                # today or when a future check gains fixable=True
                # (pinned by the exhaustiveness red).
            except OSError as exc:
                # Why catch here: DD-0004 §1 - workspace errors inside
                # --fix become findings, not crashes. Message per the
                # crash-note standard (HLD-0001 §9.3): what failed,
                # where (the triggering path), why ({exc!r} as cause),
                # next step (repair by hand, re-run --fix).
                _append_fix_error(
                    results,
                    finding,
                    f"--fix could not repair {finding.path}: {exc!r}; "
                    f"repair the file or its permissions by hand, then "
                    f"re-run dod check --fix",
                )


# Trace: DD-0003 §4
def _synthesize_degraded_block(finding: Finding, results: list[CheckResult]) -> None:
    """Synthesize the front-matter block for one degraded artifact (FM002).

    Why minimal synthesis (DD-0003j.plan's recorded scope): the only
    written-down behavior is id from the filename stem (DD-0001 §4) -
    the malformed block's content is discarded, not salvaged, because
    salvage is written down nowhere (§4's list is exhaustive; per-kind
    field enforcement is future campaign #37). Front matter only, never
    bodies (DD-0001 §5): the body is everything after the closing fence
    and is preserved byte-for-byte; render() writes the block back with
    LF endings (the repo's utf-8 write idiom, index.py/artifact.py
    precedent), so an already-clean file is reproduced byte-identically
    and the fix is idempotent for free (HLD-0001 §8 property) - no
    read-compare-write special-casing the reds do not ask for.

    An unclosed block (no closing fence) has no safe extraction point:
    inventing one would change semantics, so nothing is written and one
    FAIL finding is appended under the triggering id - flagged for human
    review at j3.
    """
    path = Path(finding.path)
    text = path.read_text(encoding="utf-8")
    # Why keepends: the body must come back byte-identical (DD-0001
    # §6), including the absence of a trailing newline.
    lines = text.splitlines(keepends=True)
    # Why scan from line 1: a degraded file (WA001) always opens with
    # the fence at line 0 - the loader marks a file degraded only when a
    # block was present but malformed - so the first fence line at or
    # after index 1 is the closing one (DD-0001 §1: a line equal to the
    # fence, trailing whitespace tolerated).
    closing: int | None = None
    for index in range(1, len(lines)):
        if lines[index].strip() == _FENCE:
            closing = index
            break
    if closing is None:
        # Why refuse instead of guessing an extraction point: with no
        # closing fence there is no safe place to split block from body,
        # and inventing one would change the file's meaning - §4 forbids
        # that (the tool cannot invent intent, only formatting).
        _append_fix_error(
            results,
            finding,
            f"{finding.path}: no closing front-matter fence - there is no "
            f"safe extraction point, and inventing one would change the "
            f"file's meaning; repair the '---' block by hand",
        )
        return
    body = "".join(lines[closing + 1:])
    path.write_text(render({"id": path.stem}, body), encoding="utf-8")


# Trace: DD-0003 §4
def _append_fix_error(results: list[CheckResult], finding: Finding, message: str) -> None:
    """Append one FAIL CheckResult reporting a failed fix attempt.

    Why append and not mutate: CheckResult and Finding are frozen
    (DD-0003 §1), and the verbatim -> None signature (DD-0004 §1 mirror
    pin) leaves the passed list as the caller's only window - the
    recorded reading for workspace errors (DD-0003j.plan, flagged for
    j3: the DD-0004 call-site wiring must preserve or re-emit these).
    Why the triggering id and no coined one: the 13-name id set is
    binding public surface (HLD-0001 §5), so the error borrows the id of
    the check that asked for the fix. Why stage None: the failure is the
    fix hook's own, not a stage-specific check outcome, and a None stage
    ranks first in the report sort (HLD-0001 §9.2 rule 5), putting
    repair failures on top of the report.
    """
    results.append(
        CheckResult(
            check_id=finding.check,
            stage=None,
            findings=(
                Finding(
                    check=finding.check,
                    severity="FAIL",
                    path=finding.path,
                    line=None,
                    message=message,
                ),
            ),
        )
    )
