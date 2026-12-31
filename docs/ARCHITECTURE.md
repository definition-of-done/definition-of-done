---
id: ARCH-0001
type: arch
status: approved
status_note: v4, runtime dependency amendment — gherkin-official, human signoff 2026-12-19 (§13); v3 Stage-4 baseline pointer recorded 2026-11-07 (v2 Stage 1 gate passed, signed off by human product owner 2026-11-06)
owner: architect
stage: stage-4
traces_to: [REQ-0001, REQ-0002]
date: 2026-11-06
---

# ARCH-0001 — Product architecture

Inputs: REQ-0001 (approved), REQ-0002 (approved, Stage 0 gate passed 2026-11-06),
AGENTS.md (operating contract), owner-approved decisions of 2026-11-06 (runtime split,
HLD→DD parent, DD→code/test parent, full traceability graph — recorded in §4 (traceability),
§6 (roles), §7 (collateral), §8 (runtime))

---

## 1. What we are building, in one paragraph

Definition of Done is a **repo-local engineering substrate**: a set of artifact schemas, a
deterministic gate runner, roles shipped as standard Agent Skills, and thin harness adapters.
It installs into a project as a CLI (`dod`) plus files in the repo. It never talks to a model
itself. The user's own harness — Claude Code, OpenCode, a homegrown local stack — reads the
artifacts and skills and runs the agents. We own the contracts and the gates; the harness
owns execution.

It serves the full spectrum — from the vibiest of vibe coders to the most traditional
old-school engineer. Keep prompting the prototype into existence; the substrate turns it
into software someone else can inherit.

**We do not build:** a model, an agent loop, a harness, an IDE, a hosted service, telemetry.
(REQ-0001 §6; constraint §4.3: "artifacts and gates are the product; agent runtimes are pluggable.")

## 2. System context

```
 user's repo ─────────────────────────────────────────────────┐
 │  docs/ specs/ tests/ src/          ← the user's project   │
 │  .dod/  ← installed: schemas, roles, gates config         │
 └───────────────▲───────────────────────────────▲───────────┘
                 │ read/write artifacts          │ role manifests, prompts
        ┌────────┴────────┐            ┌─────────┴──────────┐
        │  dod CLI (us)   │            │  user's harness    │
        │  validate, trace│            │  Claude Code,      │
        │  gate, scaffold │            │  OpenCode, custom  │
        └─────────────────┘            └────────────────────┘
```

The CLI and the harness never call each other. They meet only through **files in the repo**.
This is the decoupling that makes us harness-agnostic: any tool that can read a Markdown file
and respect a write-scope list is a valid harness.

## 3. Layers and modules

Four layers, dependencies point downward only. One module, one concern (AGENTS.md §3.6).

| Layer | Module | Concern (single sentence) | May import |
| --- | --- | --- | --- |
| L0 substrate | `artifacts` | Define and validate artifact schemas (REQ, UC, feature, HLD, DD, review, ADR) and their IDs. | stdlib |
| L1 verify | `trace` | Build the `REQ → UC → spec → test → code → docs` graph from artifact IDs and `// Trace:` markers; report breaks. | `artifacts` |
| L1 verify | `gates` | Run stage exit gates as pure functions: repo state in, verdict + reasons out. | `artifacts`, `trace` |
| L2 orchestrate | `roles` | Ship each role as a standard Agent Skill (`SKILL.md` + YAML front-matter): stage, inputs, write scope, forbidden actions, stop condition. | `artifacts` |
| L3 adapt | `adapters/*` | Install skills into each harness's native layout (subagent files, plugin dirs); generic fallback is AGENTS.md. | `roles` |
| L4 surface | `cli` | `dod new/check/trace/gate/run-stage` commands; human- and CI-readable output. Every message a human could see is actionable — problem, cause, next step (HLD-0001 §9.3). | all above |
| harness side | orchestration adapter (HLD-0003 §4) | Reads opencode-server session state into `.work/feed.jsonl`; observation only, decides nothing. Outside the `dod` package — unrelated to the `adapters/*` module above. | — (harness API, read-only) |
| harness side | worker agents + skills (HLD-0003 §5, §8) | `.opencode/agents/` definitions and the `dod-continue` / `dod-sessions` / `dod-status` skills: model-executed workflows over the marker protocol. Outside the `dod` package. | — |

**Boundary rules**

- `gates` is pure: no network, no subprocess to any model, no LLM calls. Deterministic
  verification beats probabilistic generation (AGENTS.md §2). A Review Agent's opinion is an
  *artifact* a human reads — never an automatic pass.
- `adapters` are leaves: nothing imports them; users delete the ones they don't use.
- Adapters translate, never add logic. If adapter code grows a decision, that decision belongs
  in `roles` or `gates`.
- The artifact files themselves are the API between us and the world. Schema changes follow
  semver; a v1 repo must stay readable by v2 tooling.
- The two harness-side rows are listed per the REQ-0003 Stage-1 gate requirement (HLD-0003
  §9 items 4 and 11, signed off 2026-12-31): they import nothing from the `dod` package, and
  the `dod` package gains nothing from them. Naming note: the orchestration adapter READS
  server state; the `adapters/*` module INSTALLS skills into harness layouts — same word,
  different things (HLD-0003 §4).

## 4. The artifact substrate (L0)

Artifacts are plain Markdown with a YAML front-matter block — human-auditable in any editor,
machine-parseable without a Markdown AST dependency.

| Artifact | Path | Key fields | Written by |
| --- | --- | --- | --- |
| Requirement | `docs/REQ-xxxx.md` | id, status, jtbd, value, non_goals | Product Analyst |
| Architecture | `docs/ARCHITECTURE.md` | id, status, boundaries, deps | Architect |
| Use case | `docs/UC-xxxx.md` | id, req (parent), scenarios | Spec Writer |
| Behavior contract | `specs/UC-xxxx.feature` | Gherkin, 1:1 with UC | Spec Writer |
| Design | `docs/HLD-xxxx.md`, `docs/DD-xxxx.md` | id, parent (HLD → one REQ; DD → exactly one HLD), interfaces | Architect |
| Review notes | `docs/review/UC-xxxx.md` | id, verdict, refactor_orders | Review Agent |
| ADR | `docs/adr/NNNN-*.md` | decision, reason, rejected | Docs Agent |
| Collateral | `docs/collateral/*.md` | id, tags (req/uc/feature), evidence link, verified flag | All roles (capture); Compiler (packs) |

Trace markers: every public code unit carries `// Trace: DD-xxxx §N` (language-appropriate
comment) — the design document is the direct parent of code. Tests additionally cite the UC
scenario they exercise. `docs/index.md` is the generated traceability table — generated by
`dod trace`, never hand-edited, so it cannot drift.

### 4.1 Traceability graph

`dod trace` builds one directed graph from artifact front-matter and Trace markers — files
only, no database or graph store. Forward edges prove coverage; reverse checks detect orphans.

| Edge | Link source | Reverse (orphan) check |
| --- | --- | --- |
| REQ → UC | UC front-matter `req:` | UC without a REQ fails Stage 2 |
| REQ → HLD | HLD front-matter `req:` | HLD without a REQ fails Stage 1 |
| REQ → RFC | RFC front-matter `req:` | RFC without a REQ fails Stage 1 |
| HLD → DD | DD front-matter `hld:` (exactly one parent) | orphan DD and zero-DD HLD fail Stage 4 |
| UC → spec | `specs/UC-xxxx.feature` + front-matter | spec without a UC fails Stage 3 |
| spec → test | test cites UC scenario ID | scenario with no test fails Stage 5 |
| DD → code | `// Trace: DD-xxxx §N` | code without a Trace marker fails Stage 6 |
| DD → test | test cites DD component | test with no DD component fails Stage 5 |
| REQ → collateral | collateral tag `req:` | zero-collateral feature flagged at integration (REQ-0002) |
| UC → docs | changelog/README cite UC IDs | shipped UC with no doc mention fails Stage 8 |
| UC → PERSONA *(v6 amendment, ruling 2026-12-25; signed off 2026-12-26)* | UC front-matter `personas:` (list of `PERSONA-\d{4}` ids) | an unresolved `personas:` item is a dangling edge — TR001 (`dod.trace.dangling`) FAIL, instance coverage `dod.uc.personas`; a PERSONA no UC references is orphan-flagged |

## 5. Gate model (L1)

Each pipeline stage maps to one gate module: `gate_stage0(req) -> Verdict`, and so on.
`Verdict = pass | fail(reasons[])`. CI runs `dod gate --stage N --diff` on every PR; the
verdict is mechanical, the signoff is human (AGENTS.md §5: an agent never signs its own work).

| Stage | Gate checks (deterministic) |
| --- | --- |
| 0 | REQ has problem, JTBD, value, launch message; exit checklist all checked |
| 1 | ARCHITECTURE exists; new component listed in a boundary; every dependency has a rationale line |
| 2 | Every UC cites a REQ; every REQ covered by ≥1 UC; no orphan IDs |
| 3 | Feature files parse; each UC has happy + edge + failure scenarios |
| 4 | Every REQ has an HLD; every HLD has ≥1 DD (DD has exactly one HLD); interfaces and error handling sections non-empty |
| 5 | Tests compile and fail (pre-implementation) or pass (post); every test cites a UC scenario and a DD component |
| 6 | Suite green; lint/type clean; zero skipped/xfail; no public code unit without a `DD-xxxx §N` Trace marker |
| 7 | Review notes exist and predate merge; clean-code checklist present |
| 8 | Changelog/README/ADR updated in same diff; `dod trace` fully resolves |

## 6. Roles and adapters (L2–L3)

Roles are **standard Agent Skills** (SKILL.md format, agentskills.io — the open,
vendor-backed standard), not a bespoke manifest format. One skill per role; the discipline
of AGENTS.md §6 lives in YAML front-matter plus a short body:

```markdown
---
name: implementer
description: Implement one module from its approved DD, inside the task's write scope.
dod: { stage: 6, inputs: [specs/UC-*.feature, docs/DD-*.md, tests/],
       write: ["src/<module>/**"], forbid: [tests/**, specs/**],
       stop: stage_boundary }
---
Read the DD sections in your inputs. Write only inside `write`. Record collateral as you
work (§7). Stop at the stage boundary and hand back; never run on.
```

Why skills, not custom manifests: one manifest, many harnesses — the ecosystem (Copilot,
Codex, Gemini CLI, VS Code, Cursor) already reads this format; a custom schema would rot
into per-harness translation drift. The `dod:` front-matter block is the extension point:
harnesses ignore it, `dod` enforces it. **AGENTS.md stays the primary harness interface** —
every harness reads it; skills are what it points to.

First-party adapters: **Claude Code** (subagents), **OpenCode** (config), **generic**
(AGENTS.md pointing at the skills directory — works anywhere). Adapter contract: install
the skills and enforce their write scope. No intelligence, no gates. MCP is a possible
future **read-only** adapter (exposing `dod trace`/`gate` as tools); it is not a dependency
and never a write path.

## 7. Collateral capture (REQ-0002)

**Claims carry receipts.** Every role records value signals — selling points, pros/cons,
caveats, competitive notes, demo moments — as a side effect of normal work, never as a
separate marketing task.

- **Shape:** append-only entries in `docs/collateral/`, one file per feature, YAML
  front-matter per entry: `tags` (REQ/UC/feature IDs), `claim`, `evidence` (artifact path,
  test run, benchmark), `verified | unverified`. A claim without an evidence link is
  recorded but marked `unverified` — never silently dropped, never silently trusted.
- **Graph:** entries join the traceability graph as REQ → collateral edges (§4.1);
  `dod trace` flags a feature reaching integration with zero entries (REQ-0002 FR-4).
- **Compilation:** a Compiler role generates audience-targeted packs (developer-facing,
  executive-facing) per feature and per release. The compiler is a role, not a gate: it
  produces an artifact a human reads. Gates stay pure (§3 boundary rule).
- **Consumption:** the marketing bot consumes compiled packs only — the pack is where
  every claim resolves to evidence or an explicit `unverified` mark.

## 8. Technology decisions

| Decision | Choice | Reason | Rejected |
| --- | --- | --- | --- |
| Language | Python 3.12+, stdlib-first — **required only for the `dod` gate runner** | deterministic CLI, Gherkin tooling exists, contributor pool matches audience | Go (slower community iteration), Node (audience skews Python; npm shim for install) |
| Runtime split | Everything else runs on the user's runtime: roles execute as SKILL.md skills in the user's harness; the gate runner shells out to the project's own test toolchain | the user's stack stays theirs; we own contracts and verification, not execution | requiring Python of every user (excludes JS/Rust shops from the substrate) |
| Role format | Agent Skills standard (SKILL.md, agentskills.io) | open standard, already read by major harnesses; one manifest, many harnesses | custom YAML manifests (per-harness translation drift) |
| Artifact format | Markdown + YAML front-matter | human-auditable anywhere (AGENTS.md §7), parseable without heavy deps | JSON/YAML bodies (unreadable to humans), pure prose (unparseable) |
| Distribution | PyPI package; npm wrapper later | both audiences, zero-cost install paths | hosted service (REQ-0001 §6) |
| Core dependencies | `gherkin-official` (runtime, spec-parse layer only); everything else stdlib | supply-chain trust preserved by the narrowest viable dep — one pure-Python, Apache-2.0, zero-transitive package for the one grammar with an external authority (Cucumber) we must not diverge from; human decision (c) 2026-12-18, approved in session 2026-12-19 (§13) | `parse-gherkin`-class libs (wider attack surface); vendored minimal parser (would own divergence risk); zero deps at the cost of a second-rate parser |
| State | files in repo, no database | the repo *is* the product's database; auditable by git | SQLite sidecar (hidden state, drift) |

## 9. Relationship to adjacent tools

- **Spec Kit and similar spec-driven frameworks**: they make specs true
  before code; we keep specs true *while code churns*. The missing piece
  they leave is the enforcement layer — machine-checked traceability,
  drift gates, and an audit trail that accumulates as the project ages.
  The primitives are compatible: a Spec Kit spec is an input to our
  pipeline, and `dod init` importing one is a plausible later feature.
- **MCP servers**: an adapter surface, not the product. If an MCP server
  ever exposes our artifacts read-only to MCP-capable clients, it is a
  thin layer over the files, never a second source of truth (§6).
- **CI systems**: we are the checks CI runs, not a CI system.

## 10. Dogfooding rule

This repository runs its own pipeline: REQ-0001 → this file → UCs → specs → code. The first
real user of `dod` is the `dod` repo, and every gate we ship must have caught (or would have
caught) a real slip we made here. If a gate never fires in dogfooding, it is suspect.

## 11. Open questions (do not block Stage 1 signoff)

1. License (issue #4) — MIT vs Apache-2.0; owner decision, blocks first public release only.
2. ~~Gherkin parsing: vendor a minimal parser vs depend on one — Stage 4 design
   decision.~~ **Resolved 2026-12-19 (human decision (c) 2026-12-18, DD-0003 §10
   G2; §8 v4, §13):** depend on `gherkin-official` as the sole runtime dep;
   declared in `pyproject.toml` at DD-0003 slice i. Supersedes the vendored-parser
   direction of DD-0001 §1 (rewritten 2026-12-19).
3. CLI name `dod` — short, typeable; confirm before PyPI placeholder (issue #5).

---

## Stage 1 exit gate

- [x] Every component above fits the existing boundary table (§3); no module crosses layers upward.
- [x] No new runtime dependency is introduced without a rationale line (§8).
- [x] Harness boundary is explicit: CLI and harness meet only through repo files (§2).
- [x] Gates are deterministic; human signoff is never replaced by agent judgment (§5).
- [x] Decision: **APPROVE**

**Signoff:** pappes, human product owner  **Date:** 2026-11-06

---

## 12. Stage-4 baseline pointer

v3 is a pointer-only amendment: §4–§9 are approval-locked and unchanged. It records that the
Stage-4 design set — HLD-0001, HLD-0002, DD-0001..DD-0005 — was signed off by the human
product owner on 2026-11-07 (issue #10, verdict: approved). Those documents are the
implementation baseline for Stage 5; changes to their interfaces require amending them first.

## 13. v4 amendment — runtime dependency (2026-12-19)

- **Decision:** `gherkin-official>=43` is the sole runtime dependency; declared in
  `pyproject.toml` at DD-0003 slice i. Everything else remains stdlib.
- **Signoff:** human product owner, in session 2026-12-19 ("Approve — commit as v4").
  The underlying decision (c) was made 2026-12-18 and is recorded verbatim in
  `DD-0003.plan` and `docs/DD-0003.md` §10 (G2). This amends §8, which §12 marks
  approval-locked: the human director owns intent (AGENTS.md §6), and the Stage-1
  gate rule "no runtime dep without a rationale line" is satisfied by the amended
  §8 row.
- **Reason:** Gherkin has one external authority — Cucumber — that we must not
  diverge from. A supply-chain-trust tool keeps that trust with the narrowest
  viable dep: one pure-Python, Apache-2.0, zero-transitive package for the one
  grammar with an external conformance target.
- **Rejected:** `parse-gherkin`-class libraries (wider attack surface); a vendored
  minimal parser (would own divergence risk); zero deps at the cost of a
  second-rate parser. The zero-install story is not a veto: `pip install dod`
  now pulls one audited package.
- **Chain (Golden Rule — artifacts first):** (1) this amendment; (2)
  `docs/DD-0001.md` §1 rewritten 2026-12-19 as first-class design, revision row
  in its §9; (3) plan trees marked superseded; (4) the dep declaration lands in
  `pyproject.toml` at DD-0003 slice i. HLD-0001 §7's instruction to "record in
  ARCH v3 amendment" is satisfied by this v4 record.

## 14. v5 amendment — RFC informs REQ edge (2026-12-24)

- **Decision:** §4.1 gains a tenth substrate edge, REQ → RFC, extracted from the
  `req:` front-matter key on `RFC-xxxx.md`. An RFC is a research artifact that
  informs a requirement and is a child of that REQ. Required front-matter: `id`
  (`RFC-\d{4}`), `req`, `status`. The trace-graph edge name is `rfc_informs_req`.
- **Signoff:** human product owner, in session 2026-12-24 ("create the edge_types");
  the edge name was ruled `rfc_informs_req` and the artifacts-first chain was ruled
  in the same session. This amends §4.1, which §12 marks approval-locked: the human
  director owns intent (AGENTS.md §6), and the Stage-1 gate rule is satisfied
  because the amendment is recorded here with the owner's signoff.
- **Reason:** REQ-0003's Stage 1 design is deferred pending research (RFC-0001,
  OW-25). The owner ruled the RFC must be a child of a REQ. Without a sanctioned
  edge an RFC artifact is collected by the substrate but carries zero trace edges,
  so `dod trace` cannot see it — research would live outside the auditable chain.
  It does not raise an ORP001 orphan warning: that check enumerates only REQ, UC,
  HLD and DD (`src/dod/gates/checks.py`). Whether RFC joins the orphan-checked
  kinds is a policy ruling at the DD-0002 slice, not a consequence of this
  amendment. Owner ruling 2026-12-22: "Rfc should be a child of req."
- **Rejected:** (i) an untracked standalone research doc with no front-matter —
  rejected by the owner, and it would leave research outside the auditable chain;
  (ii) a `rfc_proposes_req` edge — wrong direction, an RFC proposes a design, not a
  requirement; (iii) `rfc_researches_req` — same pair and fields, rejected only on
  wording, `rfc_informs_req` was ruled; (iv) landing the code first and amending
  afterwards — a §8.2 gate failure and exactly the artifact/code drift this repo's
  gates exist to prevent.
- **Chain (Golden Rule — artifacts first):** (1) this amendment; (2)
  `docs/HLD-0001.md` §2.2 (an `RFC-xxxx.md` row mirroring the HLD row's shape),
  §3.1 (edge row 12), §1 (the M3 edge count, "9 substrate edges" → 10);
  (3) a `docs/DD-0002.md` slice covering trace extraction for the new kind;
  (4) red tests; (5) `src/dod/trace.py` — `EDGE_TYPES` gains
  `rfc_informs_req: ("RFC", "REQ")` and `_STRUCTURED_FIELDS` gains
  `"RFC": {"req": "rfc_informs_req"}`. Steps 2–5 are scheduled, NOT done by this
  commit.

## 15. v6 amendment — PERSONA artifact kind (ruling 2026-12-25; signed off 2026-12-26)

- **Decision (signed off — human signoff 2026-12-26, product owner, in
  session):** personas get a canonical
  home: a new artifact kind **PERSONA** with serial ids
  (`docs/PERSONA-0001.md` onward), holding the definitions of Vera
  (vibe coder), Priya (engineer), Marcus (marketer/solo founder), and Sam
  (homegrown-stack engineer). Content is sourced later from UC body
  `**Persona:**` lines (`docs/UC-000x.md:11`) + REQ-0001 §2; creating
  those files is NOT this amendment's job. §4.1 gains an eleventh edge,
  UC → PERSONA, extracted from the UC front-matter `personas:` list; the
  trace-graph edge name is `uc_references_persona`, spelled
  `("UC", "PERSONA")` in `docs/DD-0002.md` §1 — the canonical edge
  table, copied verbatim by `src/dod/trace.py` (code follows artifacts
  later). UC `personas:` flips Optional → Required (HLD-0001 §2.2) and
  becomes id-valued: items must match `PERSONA-\d{4}` and resolve to an
  existing PERSONA artifact. The new HLD §5 row `dod.uc.personas` rides
  TR001 (`dod.trace.dangling`) instance coverage — zero new check code;
  the id comes from the HLD §5 row itself, NOT a coined name, so no
  OW-05 coined-name slot is burned (the binding count stays 14 after
  #37).
- **Reason:** personas are already declared in UC front-matter
  (`personas:`), but today they are slugs with no artifact to resolve
  to and no edge in the trace graph — no gate can prove a persona
  exists or is used. List-valued structured fields are already
  supported by the trace machinery (`src/dod/trace.py` `_field_targets`),
  so resolution enforcement is zero new check code (TR001 instance),
  and graph membership gives coverage/orphan proof per §4.1 — which a
  standalone doc cannot.
- **Rejected alternatives:** (i) a standalone ARCH-style
  `docs/PERSONAS.md` + a bespoke membership check — rejected: burns the
  15th OW-05 coined-name slot, bespoke parsing code, and personas stay
  invisible to the trace graph (no coverage/orphan proof); (ii) an HLD
  closed-slug vocabulary — rejected: the home ruling chose dedicated
  artifacts; (iii) slug→artifact indirection — rejected: zero precedent
  (every resolving front-matter field targets artifact ids).
- **Signoff:** signed off 2026-12-26 — human product owner, in session
  (OW-19). Source of every ruling
  encoded here: human ruling 2026-12-25, product owner, in session
  (OW-19). This amends §4.1, which §12 marks approval-locked: the human
  director owns intent (AGENTS.md §6), and the Stage-1 gate rule is
  satisfied because the amendment is recorded here; signoff is complete
  (human signoff 2026-12-26, product owner, in session, OW-19), so this
  section is operative.
- **Chain (Golden Rule — artifacts first):** (1) this amendment; (2)
  `docs/HLD-0001.md` §2.2 (UC row: `personas` Required + id-valued;
  `PERSONA-xxxx.md` row), §3.1 (edge row 13), §5
  (`dod.uc.personas` row); (3) `docs/DD-0002.md` §1 (edge table) + §10;
  (4) `docs/DD-0003.md` §10 (TR001 instance coverage + revision entry);
  (5) the PERSONA artifact files — a later slice; (6) the six approved
  UC migrations to id-valued `personas:` — a later slice; (7) red
  tests, then the code slice: `EDGE_TYPES` + `_STRUCTURED_FIELDS`
  (DD-0002), ORP001 kind tuple + roll-up kind order (DD-0003). Steps
  5–7 are scheduled, NOT done by this amendment.
