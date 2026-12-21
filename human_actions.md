# Human Actions

Everything waiting on a human (you) right now, with exact steps. Ordered by urgency.
When you finish an item, either comment on the linked issue or just say so in session —
the agent records it. This file is kept current; delete rows as they land.

| # | Action | Where | Urgency |
| --- | --- | --- | --- |
| 2 | Run the remaining 4 market-validation conversations — **1 done** (steve, 3/5 signals; see `market-surveys/steve survey`) | [issue #7](https://github.com/definition-of-done/definition-of-done/issues/7) | Before Stage 5 investment |
| 3 | Signoff at every later stage gate | Each stage issue | Recurring |
| 4 | Approve/rename the 13 coined check ids — before DD-0003 slices g/h land (§7; brief: OW-05 in `OUTSTANDING-WORK.plan`) | `docs/DD-0003.md` §10 + `DD-0003.plan` work state | **Now — slice g's red tests pin the ids** |
| 5 | Disposition the 11 deferred HLD §5 check rows (§8; brief: OW-06 in `OUTSTANDING-WORK.plan`) | `DD-0003.plan` "Deferred steps" table | Before DD-0006/7 scoping + closeout |
| 6 | Close the AR003 loader channel gap — `InvalidId` propagates through `Workspace.all_artifacts()` instead of being recorded in `problems` (the walk catches only sibling `InvalidArtifact`); DD-0003's FM001 catches it locally as defense-in-depth, but the surfacing channel belongs to DD-0001/DD-0002 | `src/dod/collection.py` walk catch site; `src/dod/errors.py` (`InvalidId`) | Non-blocking — FM001 workaround lands at slice i; fix belongs to the DD-0001/DD-0002 owner |

---

## 1. Stage-4 signoff (issue #10) — RETIRED 2026-12-20

Landed 2026-11-07 (#10 closed); Stage-5 work is deep underway. Section and row
numbers below are kept stable on purpose — other artifacts cite them
(`human_actions.md` §5 in particular).

## 2. Market validation — 5 conversations (issue #7)

Goal: test the REQ-0001 value story before we build the runner. 5 conversations,
15–20 min each. Mix: **2–3 vibe coders** (Cursor/Copilot/Lovable-style users) and
**1–2 skeptical engineers** who'd never trust AI output without checks.

**Progress: 1 of 5 done.** steve (vibe coder) filled 3 boxes: confirmed the
prototype-to-zombie-app problem, could repeat the difference, yes to star/try.
Raw notes: `market-surveys/steve survey`. Still empty: the two "skeptical engineer"
boxes and the concrete-app quote — prioritize those personas next.

Pitch to open with (then shut up and listen):
> "An open-source agent workforce that takes you from vibe-coded prototype to
> production-grade software — requirements, tests, review — with human signoff gates
> at every stage, so you can actually maintain what you generated. Works with any
> agent harness."

Confirm each checklist box from the issue:

- [x] They confirm the prototype-to-zombie-app problem (ask: "what broke in your
      weekend project and could you fix it?") — *steve*
- [x] They can repeat the difference from LangChain/Spec Kit/Cursor in one sentence — *steve*
- [x] Star/waitlist/pilot signal — ask directly: "would you star or try this?" — *steve*
- [ ] At least one skeptical engineer calls artifact-gates **credible** (push on:
      "gates are deterministic checks, agents never auto-pass a stage")
- [ ] At least one vibe coder names a **concrete app they could not fix**

Log results as a comment on [#7](https://github.com/definition-of-done/definition-of-done/issues/7)
(one line per person: persona, reaction, quote). If someone flatly contradicts
REQ-0001, say so in the comment — we open a new issue rather than editing the
approved REQ.

---

## 3. Every later stage gate

Standing rule (AGENTS.md §5): no stage advances without human signoff. Expect a
signoff request on each stage issue — after #10 closes: Stage-5 pairs #15–#24,
review #25, docs #26 (plus gate runner #8, templates #6). Same drill: review the
linked artifacts, comment `approved` (or objections — they get fixed and re-requested).

## 4. Plain `dod trace` output shape — DONE (2026-12-18)

Human approved the proposal as-is in session. HLD-0001 amended: §3.3 pins the
forward trace forest + `unattached:` section + `--json` payload; the §4 trace
row cites it. Slice a recorded the amendment in the DD-0004 §8 revision log
(`4b674dd`); slices g/h pin the approved shape in their red tests.

## 5. DD-0004 G10/G11 rulings + G12 hand-off — DONE (2026-12-20)

You ruled in session on both gaps (found while executing slice a); recorded
in `docs/DD-0004.md` §2/§3/§6/§7/§8. Nothing pending on these items.

- **G10 — resolved: positional group names.** `dod check` takes HLD §4's
  positional `[stage]` with values `req`, `uc`, `spec`, `design`, `code`,
  `collateral`, `all` (default `all`); `cmd_check` maps name → AGENTS stage
  number via the mapping table recorded in DD-0004 §8 (source: HLD §5
  registry); `all` → `None`; `RunOptions.stage` stays `int | None`
  internally; unknown values → argparse `choices` rejection, exit 2. No doc
  amendment — HLD §4 stands as written. Unblocks g/h stage argv.
- **G11 — resolved: render_json reads the end clock.**
  `duration_ms = int(time.monotonic() * 1000) - started_ms` computed inside
  `render_json` (both ends integer ms of the same monotonic clock; unit
  reconciliation recorded in §8); no wall-clock read; e/f goldens normalize
  `duration_ms`. Unblocks e/f JSON goldens.
- **G12 — new, found recording G10; resolved by hand-off.** HLD §5 says
  `all` runs everything, but DD-0003's landed+test-pinned filter runs only
  stage-less checks when `RunOptions.stage=None` — no value makes one
  `run_all` call run everything. Your ruling: hand off to DD-0003 —
  `run_all` special-cases `None` as "no filter". Recorded in DD-0004 §8
  (mirror-pin precedent, §2's `apply_fixes`); slice h's all-path waits for
  that landing (named-group paths unaffected). If you want it sooner, direct
  the DD-0003 session; otherwise it rides their closeout.

## 6. G14 severity ruling — DONE (2026-12-19)

You confirmed **FAIL** for both `dod.id.integrity` (ID001) and
`dod.role.manifest` (RL001) — the provisional values stand (no flip). Recorded
in `docs/DD-0003.md` §3 (severity lines) and §10 (G14 entry); gap table closed
in `DD-0003.plan`; the "pending human confirm" comments dropped from
`src/dod/gates/checks.py`. Nothing pending on this item.

## 7. 13 coined check names — approve or rename (DD-0003)

Slice a (2026-12-18) coined `dod.*` ids for checks with no HLD-0001 §5 row.
All 13 are tabulated in `docs/DD-0003.md` §10 ("coined — proposed, human
review") and already coded as constants in `src/dod/gates/checks.py`;
`DD-0003.plan`'s work state flags them for human review — no resolution
record exists yet.

**Ask:** approve each name as listed, or rename with a one-line reason.
**Deadline: before DD-0003 slices g/h land** — their red tests pin the
canonical ids, and the G1-(a) rule binds coined names from first release
(renaming later breaks the stability rule the coining exists for). The ruling
gets recorded in DD-0003 §10 (drop "proposed, human review") + the plan's
work state. Decision brief: OW-05 in `OUTSTANDING-WORK.plan`.

## 8. 11 deferred HLD §5 check rows — disposition (DD-0003)

`DD-0003.plan`'s "Deferred steps" table lists 11 HLD-0001 §5 check rows that
DD-0003 §3 does not implement, each unowned ("Unowned — flagged to human" or
"Near-miss — flagged"). Leaving a row silently unowned violates the G1-b rule.

**Ask:** for each row, pick (a) an owning future DD or (b) explicit deferral
past v0 with a one-line reason. **Deadline:** before DD-0006/7 scoping (OW-13)
and closeout (OW-16) — the backlog must be honest at Stage 8. Recorded in the
plan's Deferred table (owner column). Decision brief: OW-06 in
`OUTSTANDING-WORK.plan`.
