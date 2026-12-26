---
id: PERSONA-0003
name: Marcus
---

# PERSONA-0003 — Marcus, marketer / solo founder

**Role:** Marcus, solo founder acting as his own marketing department, plus the marketing
bot he points at the repo (docs/ARCHITECTURE.md:312-314). At release, the Compiler role
reads `docs/collateral/` and generates audience-targeted Markdown packs per feature and
per release; the marketing bot consumes compiled packs only, never raw entries, so every
claim it may use resolves to cited evidence inside the pack
(docs/UC-0005.md:16-21). Marcus must read the pack before use and enforces the same
verification rule as a human — the traceability discipline of code, applied to marketing
(docs/UC-0005.md:42-47).

**Goal (docs/UC-0005.md:11-13, cited there to REQ-0002 §6):** "assemble release messaging
with near-zero fresh invention, in a form a technical reader can verify in minutes."
Source note: REQ-0001 §2's JTBD table lists only the vibe coder (JTBD-1) and the engineer
(JTBD-2) — no marketer row (docs/REQ-0001.md:40-43) — so this goal is sourced from the UC
body and ARCHITECTURE §15, not from a REQ JTBD entry.

## Slug mapping

Referenced as `marketer` in docs/UC-0005.md:6 (front-matter `personas:` list); the UC body
names Marcus (docs/UC-0005.md:11). The same front-matter line also lists `engineer`, which
the UC body does not attribute to any named persona — its slug→id mapping is a later owner
decision, surfaced here for auditability only.

## Sources

- docs/UC-0005.md:11-21 — persona line + Context; :42-47 — S4 (Marcus reads the pack as a human)
- docs/REQ-0001.md:40-43 — §2 JTBD table (cited to record that no marketer row exists)
- docs/ARCHITECTURE.md:312-314 — §15 decision context ("Marcus (marketer/solo founder)")