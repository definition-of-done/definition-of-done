# BRIEF W4a — what to do about 90 self-citation warnings in the design docs

**Subject.** Decide how to handle 90 "a document cites its own id" warnings sitting
in the body text of seven approved design documents: mechanically rewrite them,
leave them alone, or extend the checker exemption you already approved to also
cover a class of false positives.

## Context

`dod check all` (the repo's own verification tool) warns — `WARN
[dod.trace.self-edge]` — whenever a document mentions its own id, e.g.
`DD-0003.md` containing the text "DD-0003". The reasoning: a self-citation
carries no trace information, because the document cannot trace itself.

There are 113 such warnings today. They split in two:

- **22 are the document's own H1 title** (`# DD-0001 — Front-matter parser…`).
  A title *is* the document's name; deleting the id from it would be wrong. You
  approved fixing these via a checker exemption on 2026-12-30 (step W4b in
  `PLAN-dod-warnings.plan`). This brief excludes them — W4b owns those 22.
- **90 are body text** in `docs/DD-0001.md` … `docs/DD-0007.md`. These are what
  this brief is about.

The 90 body lines are not homogeneous. Three groups:

| Group | Roughly how many | What it looks like | Can it be rewritten safely? |
| --- | --- | --- | --- |
| Redundant prose | ~55 | "What DD-0002 exposes: dangling edges kept…" | Yes — rephrase to "What this document exposes…" with zero meaning change |
| References to a *sibling* file | ~18 | "gaps G1–G8 from `DD-0002.plan`" — that names a *different* artifact (the plan file); the checker only sees the substring "DD-0002" | No need to — arguably a checker false positive, not a doc defect |
| Historical record | ~17 | "- 2026-12-25 (signoff): human APPROVED DD-0005 — Stage-5 gate passed." — dated decision and signoff logs, plus the DD-0003 §10 catalog table whose owner column reads "DD-0003" | **No.** Rewriting dated audit records to silence a linter falsifies the record (AGENTS §7: auditable truth) |

(Group counts are approximate; the executor produces exact counts before editing.)

## Examples — before / after per group

**Redundant prose (rewrite is safe):**

> before: `` `check_trace` / `check_index`). What DD-0002 exposes: dangling edges kept and flagged ``
> after:  `` `check_trace` / `check_index`). What this document exposes: dangling edges kept and flagged ``

**Sibling-file reference (checker noise, doc is correct as written):**

> flagged: "gaps G1–G8 from `DD-0002.plan`" — the citation names the plan file,
> a different artifact. The checker matches the bare substring "DD-0002" inside
> "DD-0002.plan" and calls it a self-edge.

**Historical record (do not touch):**

> "- 2026-12-16 (Stage-5 planning, gaps G1–G8 from `DD-0002.plan`):" — a dated
> entry in a decision log. Editing it changes what the log says happened.

## Recommendation

Three moves, in order:

1. **Fold the sibling-file fix into the W4b amendment you already approved.**
   The W4b work (exempt each document's own H1 title) touches the same check,
   the same spec line, and the same code. Adding "a citation to another
   artifact whose name contains this id (`DD-0002.plan` ≠ `DD-0002`) is not a
   self-citation" to the same amendment costs nothing extra and removes ~18
   false positives. One amendment, one implementation pass, one re-measure.
2. **Rewrite the ~55 redundant-prose lines** — one task per file, meaning-
   preserving rephrases only ("DD-0002" → "this document" where it reads
   naturally). Docs-only change; commit per file; re-run `dod check all` after
   each to confirm the count only goes down.
3. **Leave the historical-record lines (~17) standing.** They are WARNs, not
   FAILs, and they are honest: the document really does mention itself, in a
   log entry that must not be edited. If the noise bothers you later, the
   durable fix is a record-section exemption in the checker spec — a separate
   ruling, not a drive-by.

**Rejected alternatives:**

- *Rewrite all 90, records included.* Rejected: it edits dated audit trails to
  please a linter. The check's own advice ("delete the mention") cannot apply
  to a signoff log.
- *Leave all 90 alone until the checker amendment lands, then re-measure.*
  Viable but slower: ~55 of them need no ruling at all — they are just clumsy
  prose. Fixing them now shortens the re-measure.

## The ask

Pick one:

- **(a)** Approve the three-move recommendation as written (default if you say
  "go").
- **(b)** Rewrite everything including the record lines — you accept dated logs
  get edited.
- **(c)** Change nothing in the docs; wait for the W4b amendment to land, then
  re-measure and decide again.

Ruling recorded afterward in `PLAN-dod-warnings.plan` with date + source, per
the PR-7 standard.