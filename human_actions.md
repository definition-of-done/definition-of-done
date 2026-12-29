# Human Actions

Everything waiting on a human (you) right now, with exact steps. Ordered by urgency.
When you finish an item, either comment on the linked issue or just say so in session —
the agent records it. This file is kept current; delete rows as they land.

Every action here follows the brief standard (AGENTS.md §9, `docs/templates/BRIEF.md`):
context, example, recommendation — written so you can act without reading any other
file first.

| # | Action | Where | Urgency |
| --- | --- | --- | --- |
| 2 | Market validation — **4 of 5 conversations run and scored** (steve, AH, VV, AF; notes in `market-surveys/`, tally + gap analysis in #7's 2026-12-23 comment). The one unmet signal is "skeptical engineer calls gates credible" — three surveys independently ask to *see* it, not hear it. Cheapest close: offer a skeptical engineer a live repo (this one) to audit; their verdict on the artifact chain + `dod check` output is the missing signal. | [issue #7](https://github.com/definition-of-done/definition-of-done/issues/7) | Before OW-16 closeout |
| 3 | Signoff at every later stage gate | Each stage issue | Recurring |

| 6 | Close the AR003 loader channel gap — `InvalidId` propagates through `Workspace.all_artifacts()` instead of being recorded in `problems` (the walk catches only sibling `InvalidArtifact`); DD-0003's FM001 catches it locally as defense-in-depth, but the surfacing channel belongs to DD-0001/DD-0002 | `src/dod/collection.py` walk catch site; `src/dod/errors.py` (`InvalidId`) | Non-blocking — FM001 workaround lands at slice i; fix belongs to the DD-0001/DD-0002 owner |
| 7 | Cross-session carry from the 2026-12-22 human ruling batch — **CONSUMED 2026-12-24** (DD-0004 closeout): (a) landed — pyproject `requires-python = ">=3.12"`; (b) **LAPSED** — DD-0003 closed (`38eff71`) without landing the `apply_fixes` hook; the mirror pin stands but the hook has no owner → superseded by row 10; (c) record-only, done | `pyproject.toml`; DD-0003 §4; DD-0004 §8 | Done — see row 10 for the lapsed carry |

---

## 1. Stage-4 signoff (issue #10) — RETIRED 2026-12-20

Landed 2026-11-07 (#10 closed); Stage-5 work is deep underway. Section and row
numbers below are kept stable on purpose — other artifacts cite them
(`human_actions.md` §5 in particular).

## 2. Market validation — 5 conversations (issue #7)

Goal: test the REQ-0001 value story before we build the runner. 5 conversations,
15–20 min each. Mix: **2–3 vibe coders** (Cursor/Copilot/Lovable-style users) and
**1–2 skeptical engineers** who'd never trust AI output without checks.

**Progress: 4 of 5 done** (steve, AH, VV, AF — raw notes in `market-surveys/`;
box-level tally + gap analysis in #7's 2026-12-23 comment). The one unmet box
is credibility (0/4 — three surveys independently ask to *see* a worked
example, not hear a pitch). The 5th conversation is the skeptical-engineer
**live audit of this repo**; script + audit dossier prepared 2026-12-24:
`market-surveys/5th conversation script.md`. The checklist below is the
question script; per-box state lives in the #7 tally.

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
- [ ] *(added 2026-12-23 — OW-08 ruling b, for #11; not part of REQ-0001 §8)*
      Inherited-code pain: ask about untraceable legacy code they've inherited —
      what did they actually do, and would they trust a tool that reconstructs
      intent from it? (applies to the remaining conversation(s) only; the
      original §8 boxes are unchanged)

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
  the DD-0003 session; otherwise it rides their closeout. *(Superseded
  2026-12-23 — see §9: DD-0003 closed without consuming it; ownership moved
  to DD-0004 slice h.)*

## 6. G14 severity ruling — DONE (2026-12-19)

You confirmed **FAIL** for both `dod.id.integrity` (ID001) and
`dod.role.manifest` (RL001) — the provisional values stand (no flip). Recorded
in `docs/DD-0003.md` §3 (severity lines) and §10 (G14 entry); gap table closed
in `DD-0003.plan`; the "pending human confirm" comments dropped from
`src/dod/gates/checks.py`. Nothing pending on this item.

## 7. 13 coined check names — APPROVED as listed (2026-12-21)

You approved all 13 coined names as listed — no renames (human ruling
2026-12-21; OW-05). Recorded in `docs/DD-0003.md` §10 (mapping rows flipped
to "approved, human ruling 2026-12-21" + a dated ruling bullet) and
`DD-0003.plan`'s work state. Per the G1-(a) registry rule the names bind as
stable public surface from first release; slice g (`e9708a4`) and h1a's red
suite (`5c4d76f`) already pin five of them — the ruling confirms, never
changes, landed tests. Nothing pending on this item.

## 8. 11 deferred HLD §5 check rows — DISPOSITIONED (2026-12-22)

You ruled on all 11 rows — approved as proposed (human ruling 2026-12-22;
OW-06): 5 scheduled as DD-0003 extensions (batch 1 post-v0: `dod.spec.tags` +
`dod.spec.coverage`, prereq scenario enumeration; batch 2: `dod.code.orphans`,
`dod.test.trace`, `dod.test.orphan`), 2 closed as subsumed (`dod.code.trace` ←
TC001+TR001; `dod.schema.legacy` ← FM002/DD-0001 §4), 4 deferred past v0
(`dod.req.structure`, `dod.req.status`, `dod.design.sections`,
`dod.docs.resolve`). Full dispositions with reasons are in `DD-0003.plan`'s
Deferred steps table (G1-b satisfied — no row silently unowned); `docs/DD-0003.md`
§10 carries the ruling bullet + updated table. One observation flagged for the
OW-16 closeout: §2.2 field rules for UC/HLD/DD beyond `id` have no HLD §5 row.
Nothing pending on this item.

## 9. 2026-12-23 batch — G12 ownership + h dispatch gate — RULED

Both closed by human ruling; full text in `docs/DD-0004.md` §8's
2026-12-23 entry:

- **G12 — hand-off lapsed; ownership → DD-0004 slice h.** DD-0003 closed
  (`38eff71`) without consuming the 2026-12-20 hand-off (missing-context
  drift: the hand-off lived only in DD-0004 artifacts, never in any DD-0003
  file). h lands the one-line `run_all` None-as-no-filter special case in
  `src/dod/gates/__init__.py` AFTER a behavioral red lands in
  `tests/unit/test_gates.py` (pre-h extension; contract → test → code).
  Nothing pending for you.
- **h dispatch gate — wait for DD-0007 slice d.** 30 declared `test_pack.py`
  reds (DD-0007 REQ-0002 parsing reds, `63843d3`) sit between h and its
  "full suite green" exit gate; ruling: dispatch h only after the parallel
  session lands slice d (parsing implementation) — never re-scope the gate.
  Nothing pending for you unless slice d stalls.

## 10. `apply_fixes` hook — no owner (2026-12-24, DD-0004 closeout)

The `--fix` runtime path is a **declared gap** (2026-12-22 §8 ruling;
re-verified at closeout): the mirror pin
`apply_fixes(ctx: GateContext, results: list[CheckResult]) -> None` is ruled
binding (DD-0004 §1 + §8), but the hook was never landed — DD-0003 closed
(`38eff71`) without it, and the row-7(b) carry lapsed with that closeout.
`dod check --fix` currently passes `fix` through to `RunOptions` only (no
import of a nonexistent function); no committed test exercises the real
--fix pipeline. **Decision made (human, 2026-12-24): routed to the
DD-0003 agent** — entry in `DD-0003.plan` (work state + Next move 4);
the hook lands per §4 + the mirror pin, contract → test → code. The
DD-0004-owned CLI call site is a separate follow-up (boundary note in
the DD-0003.plan entry). Nothing else pending; the CLI surface is
complete and green (517/0) without it.

## 11. DD-0005 closeout hand-offs — record-only (2026-12-25, DD-0005 closeout)

Three hand-offs carried from the DD-0005 closeout (slice a + the #23
attribution ruling). The interrupted 2026-12-24 closeout run claimed to
log them but never did — this section is the 2026-12-25 correction
(`DD-0005.plan` / `DD-0005i.plan` work states record the interruption).

- **specs/UC-0004 + UC-0005 feature-header drift vs docs — record-only
  (DD-0005 slice a).** The `.feature` header comments say `req: REQ-0001`,
  `status: draft`; the docs (`docs/UC-0004.md`, `docs/UC-0005.md`) say
  `req: REQ-0002`, approved. The locked Gherkin stays untouched (DD-0004
  G5 precedent). No action — carried so the drift stays visible.
- **HLD-0002 §2.1 optional file front-matter has no parser/check owner —
  record-only (DD-0005 slice a).** The collateral parser ignores
  everything outside `+++` blocks (DD-0005 §1 prose rule) and no check is
  defined for the optional `feature`/`uc` front-matter anywhere. If a
  future DD needs it, that DD parses it. No action.
- **Attribution ruling asks for a `REQ-0002.plan` work-state entry —
  human action (comment on #23, 2026-12-23; owner ratified option a,
  2026-12-24).** Ruling: DD-0005 rides `(REQ-0001)` (roles-dominant
  scope); its HLD-0002 §2 entry half is a recorded cross-chain exception;
  DD-0006/0007 ride `(REQ-0002)`; full record on #31. The ruling also
  asks for a `REQ-0002.plan` work-state entry — outside the DD-0005
  closeout whitelist, so it is handed to you rather than made: write the
  entry yourself or direct the REQ-0002 session to add it. Recorded in
  `DD-0005.plan` Work State.
