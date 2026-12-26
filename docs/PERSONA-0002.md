---
id: PERSONA-0002
name: Priya
---

# PERSONA-0002 — Priya, seasoned engineer

**Role:** Priya, seasoned software engineer (docs/ARCHITECTURE.md:312-314). She does not
trust agent output and has opted out of the productivity: reviewing code she never asked
for costs more than writing it herself (docs/REQ-0001.md:33; docs/UC-0003.md:17-20). The
product must invert that — gates decide what merges, the diff is explainable, and her
review time buys confidence, not rework. In UC-0004 she also supervises agent roles,
capturing marketing-relevant discoveries — differentiators, trade-offs, caveats, demo
moments — as collateral while the work happens, not as a bolted-on chore
(docs/UC-0004.md:11-21).

**Goal (JTBD-2, docs/REQ-0001.md:43):** "Make agents produce software to engineering
standards — specified, tested, traceable — so I can approve work instead of redoing it."
UC-0004's job (cited there to REQ-0002 §1): stop marketing-relevant discoveries from
evaporating into chat logs.

## Slug mapping

Referenced as `PERSONA-0002` in docs/UC-0003.md:6 and docs/UC-0004.md:6 (front-matter
`personas:` lists) — was `engineer` pre-migration (owner ruling 2026-12-26, OW-19); both UC
bodies name Priya (docs/UC-0003.md:11, docs/UC-0004.md:11). The shared `engineer` slug:
resolved — owner ruling 2026-12-26: UC-0005's `engineer` occurrence dropped (no body
support); UC-0006's mapped to Sam (PERSONA-0004); mapping final.

## Sources

- docs/UC-0003.md:11-20 — persona line + Context
- docs/UC-0004.md:11-21 — persona line + Context
- docs/REQ-0001.md:33 — problem-group row ("Seasoned software engineers"); :43 — JTBD-2
- docs/ARCHITECTURE.md:312-314 — §15 decision context ("Priya (engineer)")