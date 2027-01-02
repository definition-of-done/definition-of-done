---
id: agent-orchestration
---

Value signals for REQ-0003 (Agent Orchestration — resume + parallel background
work), FR-1 and FR-2. OW-22 capture, 2027-01-02. Entries are unverified
until the capability ships: REQ-0003 cleared Stage 0 on 2026-12-22 and its
Stage 1 design is signed off (HLD-0003, 2026-12-31), but the feature is not
implemented — the evidence receipt documents the approved direction, not a
working capability. Flip via a superseding entry at ship time (append-only).

+++
id: COL-0007
kind: selling-point
claim: Interrupted work resumes where it left off — a session that ends mid-task leaves the task flagged for pickup, not lost.
tags: [REQ-0003]
evidence: docs/REQ-0003.md
verified: false
date: 2027-01-02
+++

+++
id: COL-0008
kind: selling-point
claim: The owner spawns N background workers on decomposed work, changes the worker count on the fly, and watches status across all of them.
tags: [REQ-0003]
evidence: docs/REQ-0003.md
verified: false
date: 2027-01-02
+++
