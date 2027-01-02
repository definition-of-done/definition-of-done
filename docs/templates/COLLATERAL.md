# Collateral template (REQ-0002)

Implements REQ-0002 FR-1/FR-2 (owner-approved 2026-11-06; storage shape pinned
by HLD-0002 §2, amended 2027-01-01). How to record a value signal — a selling
point, pro/con, caveat, competitive note, or demo moment — as collateral.
Capture is a side effect of normal work: when an observation is worth
remembering, write the entry now, while the receipt is fresh. A claim without
a receipt is marked unverified — never dropped, never trusted.

## File shape

One file per feature: `docs/collateral/<feature-slug>.md` (slug = kebab-case
feature name, e.g. `trace-graph.md`). Every library collateral file carries a
file-level front-matter block whose `id` equals the filename stem; entries are
separated by `+++` fences.

```
---
id: <feature-slug>
---

+++
id: COL-0001
kind: selling-point
claim: Gate checks run fully offline — no data leaves the machine.
tags: [REQ-0001, UC-0003]
evidence: docs/ARCHITECTURE.md#5-gates
verified: true
date: 2026-11-07
+++
```

## Entry fields (HLD-0002 §2.2 — the complete set; invent no keys)

| Field | Required | Rule |
| --- | --- | --- |
| `id` | yes | `COL-NNNN`, unique across all collateral files |
| `kind` | yes | `selling-point`, `pro`, `con`, `caveat`, `competitive`, or `demo` |
| `claim` | yes | one sentence; no marketing fog |
| `tags` | yes | inline list; at least one `REQ-NNNN` member; UC/feature ids are optional extras |
| `evidence` | no | repo-relative path, optionally `#anchor`; a test run is cited as the path to its committed report or log |
| `verified` | no | `true` or `false`; defaults to `false` |
| `date` | no | ISO date |
| `supersedes` | no | `COL-NNNN` — the entry this one corrects |

## Rules

1. Claims carry receipts (FR-2): `verified: true` requires `evidence` present
   AND resolving — `dod check collateral` verifies both. Evidence without
   `verified: true` is legal: recorded, not yet checked. A claim with neither
   is legal and renders as unverified.
2. Append-only: entries are added, never edited or deleted. A correction is a
   new entry carrying `supersedes: COL-NNNN`.
3. Tag what the observation concerns: at least one `REQ-NNNN` member, so the
   coverage check finds it (FR-4 — a feature reaching integration with zero
   captured value signals gets flagged).
4. Validate before committing: `dod check collateral` (schema, evidence
   resolution, coverage). A file with zero parseable entries is a WARN, not
   silence — check the `+++` fences.
5. One class boundary: `docs/collateral/` is the traceable library (this
   template's shape). Publishable marketing packs (`marketing/packs/`) are
   compiled from entries by the compiler role and never carry this front
   matter (HLD-0002 §2.1, §5).

## Precedent

`docs/collateral/` — the landed library (process-requirements.md,
agent-orchestration.md, value-signals.md) — is the worked example of this
shape.