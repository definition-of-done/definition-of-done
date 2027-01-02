# STATUS-REPORT template — owner refresh cycle

Purpose: a repeatable status report for "check status again" requests. It
correlates GitHub issues, OW tracker items, artifact chains, and REQ
deliveries so no unit of work is tracked under two names and nothing
falls through the cracks.

Golden document (docs/templates/): a writing template, not a governed
artifact — no front matter, excluded from `dod check` discovery by the
golden-document rule.

## Filling rules

1. Run every verification command in §8 BEFORE writing. Never report
   state from memory — parallel sessions commit and push continuously.
2. Every open GitHub issue appears exactly once in §3. Where an OW item,
   DD, or REQ covers the same unit of work, correlate them in that row.
3. Attribute working-tree changes to their owning chain. Never stage,
   stash, or "fix" another session's WIP; the shared tree is append-only
   across sessions.
4. Gate numbers are cited as measured, with the measuring SHA and a
   dirty-tree caveat. Do not re-run the full suite on a dirty tree.
5. Every owner-facing ask follows PR-7 (AGENTS.md §9): context + example
   + recommendation, self-contained. Long explanation goes in the session
   text; the pinned question widget carries only short options, and every
   option set includes "Repeat the explanation" first.

---

## 1. Header

- **HEAD:** `<sha>` · **Date:** `<date>`
- **Pushed:** `<yes / no — list unpushed SHAs>`
- **Tree WIP:** `<files — attributed to <chain>; hands off>` or `clean`

## 2. Deltas since last refresh

Only what changed since the previous report. One line each: what landed
and why it matters.

| Landed | What it means |
| --- | --- |
| `<sha>` | <one line> |

## 3. Master correlation — all open GitHub issues

| GH | OW ref | Owning artifact / chain | Status | Size / next action |
| --- | --- | --- | --- | --- |
| #<n> | <OW-n or "—"> | <DD / REQ / plan file> | <open / in flight / fixed-closeout-owed / deferred> | <S/M/L + who acts> |

Rules:

- Deferred items keep the owner-ruling date that deferred them.
- "Fixed, closeout owed" is a real status — an issue whose fix landed
  but whose flip is pending still appears here, never silently dropped.
- A row with no GH counterpart goes in §4 instead; no work is double-listed.

## 4. OW roster (OUTSTANDING-WORK.plan)

Open items + anything newly closed since the last refresh. Every OW row
resolves to a GH issue, a REQ delivery, or an explicit "no GH counterpart"
note. Newly closed items get one line: what closed them and the closing SHA.

## 5. REQ deliveries

| REQ | Stage reached | Remaining |
| --- | --- | --- |
| REQ-<n> | <stage / CLOSED> | <what is left, named; "nothing" if done> |

Include in-flight chains (what is running, in whose tree) and blocked
chains (what unblocks them). Partial delivery is normal — name it plainly.

## 6. Gate state

| Gate | Result | Measured at |
| --- | --- | --- |
| `check_specs` | <PASS/FAIL + counts> | <sha / "recorded — tree dirty"> |
| `ruff check` | <errors, fixable?> | <sha> |
| pytest | <green / N failed — attributed> | <sha of last clean run> |
| `dod check all` census | <checks / findings / FAIL> | <sha> |

Attribute every non-green result to its chain. Distinguish honest
in-flight red (expected until a chain lands) from regression (surprise —
investigate before reporting).

## 7. Owner decision queue

Numbered list, PR-7 format per ask: one plain sentence of context → one
concrete example → recommendation. Include bookkeeping S-items an agent
can execute on approval (issue flips, tracker outcome lines). End with
the standing offer line.

## 8. Verification commands (run before writing)

```sh
git fetch origin
git log --oneline -15                     # what landed
git log --oneline origin/main..main       # unpushed
git status --short                        # WIP to attribute — never stage

gh issue list --state open --json number,title,updatedAt \
  --jq '.[] | "#\(.number) | \(.title) | \(.updatedAt)"'
gh issue list --state closed --search "closed:><last-refresh-date>" \
  --json number,title --jq '.[] | "#\(.number) \(.title)"'

# Gates — run only on a clean tree; otherwise cite the recorded census:
.venv/bin/python scripts/check_specs.py
.venv/bin/ruff check --output-format=concise
# Never full pytest/mypy on a dirty tree — parallel WIP pollutes state.
```

Correlation sources, in order of authority: `OUTSTANDING-WORK.plan`
(work state + Next move), the per-chain `*.plan` files, issue bodies and
comments (owner rulings are recorded there with dates). When sources
disagree, the dated record wins and the discrepancy is reported, not
argued.