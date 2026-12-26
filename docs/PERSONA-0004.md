---
id: PERSONA-0004
name: Sam
---

# PERSONA-0004 — Sam, homegrown-stack engineer

**Role:** Sam, old-school engineer on a homegrown local stack, no agent workforce
(docs/ARCHITECTURE.md:312-314). He writes every line by hand on a local model stack he
assembled himself, or with no models at all — the far end of the target range ("from the
vibiest of vibe coders to the most traditional old school engineer") and the honesty check
on the agnosticism claims (docs/UC-0006.md:17-24). The rule that covers him: artifacts and
gates are the product; agents are optional producers. He uses `dod init`, the artifact
templates, and `dod check`/`dod trace` — the same pure gates every agent must pass — and
writes the artifacts and the code himself.

**Goal (docs/UC-0006.md:11-13, cited there to REQ-0001 §4):** "get the discipline — specs,
tests-first, traceability, clean-code gates — without adopting any vendor's model, harness,
or agents at all." REQ-0001 §4 constraint 2 names the homegrown local stack as a
first-class harness: `dod` must be "usable ... from a homegrown local stack by an LLM
enthusiast" (docs/REQ-0001.md:58-59), and constraint 3 makes artifacts and gates the
harness-agnostic product (docs/REQ-0001.md:60).

## Slug mapping

Referenced as `PERSONA-0004` in docs/UC-0006.md:6 (front-matter `personas:` list) — was
`engineer` pre-migration (owner ruling 2026-12-26, OW-19); the UC body names Sam
(docs/UC-0006.md:11). The shared `engineer` slug: docs/UC-0003.md:6 and docs/UC-0004.md:6
mapped to Priya (PERSONA-0002); UC-0005's unattributed occurrence was dropped — resolved —
owner ruling 2026-12-26: no body support; mapping final.

## Sources

- docs/UC-0006.md:11-24 — persona line + Context; :28-38 — S1/S2 (same gates; homegrown stack first-class)
- docs/REQ-0001.md:58-60 — §4 constraints 2–3 (homegrown local stack; harness-agnostic substrate)
- docs/ARCHITECTURE.md:312-314 — §15 decision context ("Sam (homegrown-stack engineer)")