5th conversation — the skeptical-engineer live audit (issue #7, OW-14)

Prepared 2026-12-24 (agent) for the human product owner; updated
2026-12-25 — the product gate now runs end-to-end, which changes the demo
(see "Honest gaps"). This is the last of the 5 market-validation
conversations. Profile from §2's mix spec: a skeptical engineer who'd never
trust AI output without checks. The three prior surveys (AH/VV/AF)
independently asked to SEE the method, not hear it — so this conversation is
a demonstration, not a pitch.

Format: 20–30 min. Either a live screen-share audit of this repo, or send the
auditor the dossier below and take their verdict async. Both are valid; live
is stronger evidence for the credibility box.

---

## The demo (what the auditor walks)

Open with the honest frame: "The product runs — and the first thing it does
when you point it at this repo is fail. Audit the process and the evidence
instead of taking the pitch. Here is a real project running the chain, with
its governance record open AND its own gate output on the table."

Evidence path table (all verified in-tree 2026-12-25 unless noted):

| What it proves | Where |
| --- | --- |
| Stage 0: problem, JTBD, value story, human GO signoff (pappes, 2026-11-06) | `docs/REQ-0001.md` (Stage 0 exit gate + signoff block at end) |
| Requirements flow down to named use cases with personas | `docs/UC-0001.md` … `docs/UC-0006.md` (`personas:` front-matter: Vera, Priya, Marcus, Sam) |
| Behavior locked as Gherkin before code; signoff dates in-file | `specs/UC-0001.feature` … `specs/UC-0006.feature` (e.g. UC-0004/0005: "Approved — Stage 3 gate passed, human signoff 2026-12-19") |
| High-level + detailed design contracts, each human-approved | `docs/HLD-0001.md`, `docs/HLD-0002.md`, `docs/DD-0001.md` … `docs/DD-0007.md` |
| Tests exist per module, red-before-green discipline | `tests/unit/` (17 test files) |
| A deterministic gate runs TODAY on the artifact chain — and it is the product itself | `dod check all` → 18 checks, ~18.4k findings, honest verdict (exit 1 on this repo — see Honest gaps; verified 2026-12-25). Interim docs gate: `.venv/bin/python scripts/check_specs.py` → `GATE PASS: 6 specs parse, all cover happy+edge+failure, all scenarios tagged and structured` |
| Governance record: every human ruling dated + sourced, same day | `## Work state` sections of `OUTSTANDING-WORK.plan` and the `*.plan` trees (e.g. `2ebcf50` records OW-08's ruling the day it was made) |
| Commit discipline: every increment committed, typed, traced | `git log --oneline` (e.g. `681256b` spec signoff, `8ea4ac8`/`38eff71` DD-0003 Stage-5 closeout, #19/#20 closed) |
| The human-ask queue is a living artifact | `human_actions.md` |

Honest gaps — state these unprompted, they are part of the credibility play.
Updated 2026-12-25: the CLI landed (DD-0004 + DD-0007 closed), so `dod check
all` now runs end-to-end — and it FAILS on this repo. That is the demo, not
a caveat to bury. Walk the auditor through every FAIL class, one by one:

- **REQ-0003 FAILs (`dod.uc.coverage`, `dod.design.hld-per-req`)** — EXPECTED
  BY DESIGN. REQ-0003's Stage 1 is deliberately deferred pending research
  (RFC-0001); the gate refuses to let an un-flowed-down requirement pass.
  Line to use: "the gate is doing exactly its job — it will not let a
  requirement exist on paper without its use cases and design."
- **`docs/ARCHITECTURE.md` FAIL (`dod.id.integrity`)** — a REAL collision
  between two human-approved decisions: the 2026-12-23 naming ruling (file
  renamed to ARCHITECTURE.md, artifact id stays ARCH-0001) and the gate's
  stem==id rule. The gate caught a genuine tension in the project's own
  governance; the owner's ruling is pending. Show it, don't hide it — a gate
  that finds problems in its own house is the whole point.
- **`docs/index.md` FAILs (`dod.fm.load` ×4) + `docs/UC-0001.md` FAIL
  (`dod.trace.dangling` citing REQ-0101)** — genuine findings: discovery
  over-captures a non-artifact index document, and the dangling-citation
  check can't tell a narrative example ("the Analyst drafts REQ-0101") from a
  real traceability edge. Both are real defects in real check behavior, found
  by the product on its first production run against its own repo.
- **~18.4k WARNs** (mostly `dod.code.trace-public` on test files) — don't
  claim the WARN surface is clean; the honest line is that triage policy for
  WARN volume is an open owner question.
- The test suite: it was green at DD-0003 slice-j signoff (529/0, 2026-12-25)
  and DD-0005 has since taken its Stage-5 signoff (`1c3345c`) — but parallel
  sessions land mid-flight, so re-check the owning plan trees' work states
  right before the conversation. Do not claim pytest-green on memory.
- Parallel sessions are actively landing work — the repo is a live example of
  the containment rules (pathspec commits, plan-tree work states, artifact
  handoff) in operation. Point at that; it IS the demo.

---

## Questions (in order)

1. **The credibility box (the one OW-14 needs).** After walking the chain:
   do the artifact gates look *credible* as a way to maintain AI-generated
   code? Push on with the pinned line: "gates are deterministic checks —
   agents never auto-pass a stage." Record: credible / not credible /
   credible-under-conditions (conditions quoted verbatim).
2. **The retrofit question (added 2026-12-23, OW-08 ruling b — feeds #11,
   not part of REQ-0001 §8).** Inherited-code pain: ask about untraceable
   legacy code they've inherited — what did they actually do, and would they
   trust a tool that reconstructs intent from it? Record verbatim; a negative
   answer closes #11 with "no" (valid per the Stage-0 gate).
3. **Optional probe (AF's unprompted angle, 2026-11-14).** Non-technical execs
   vibe-coding features then handing them to IT: is governance demand broader
   than the vibe-coder cohort? One line of answer is enough.

---

## Scoring + recording (after the conversation)

- Score the same five boxes as steve/AH/VV/AF (rule: a box counts only if the
  answer solidly meets it; partial/reluctant recorded honestly).
- Write the raw note as `market-surveys/<name> survey` (steve precedent).
- Post a summary note in #7: persona, verdict on each box, quotes. If a
  finding contradicts REQ-0001, open a new issue — do not edit the approved
  REQ (#7's rule).
- OW-14 Done: 5/5 signals summarized in #7. That unblocks OW-16 (#26
  closeout), which is the last Phase-4 dependency.
