# Requirements Index

Traceability root: `REQ → UC → spec → test → code → docs`. Every REQ gets a row when
created; the row is only marked done when the full chain resolves (§7 of AGENTS.md).

| REQ | Title | Status | Architecture | Use cases | Specs | Design | Tests | Code | Docs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [REQ-0001](REQ-0001.md) | Founding product requirement | Stage 4 in progress | [approved](ARCHITECTURE.md) | [approved ×4](UC-0001.md) | [✓ ×4](../specs/UC-0001.feature) | draft: [HLD-0001](HLD-0001.md), [DD-0001](DD-0001.md)–[DD-0004](DD-0004.md) | — | — | — |
| [REQ-0002](REQ-0002.md) | Value & collateral capture | Stage 4 in progress | [approved](ARCHITECTURE.md) | [approved ×2](UC-0004.md) | [✓ ×2](../specs/UC-0005.feature) | draft: [HLD-0002](HLD-0002.md), [DD-0005](DD-0005.md) | — | — | — |
| [REQ-0003](REQ-0003.md) | Agent orchestration — resume + parallel background work | Stage 4 approved — chain closed (successor: [REQ-0006](REQ-0006.md)) | [approved](ARCHITECTURE.md) | [approved ×4](UC-0010.md) | [✓ ×4](../specs/UC-0010.feature) | HLD: [approved](HLD-0003.md); DD approved ×4 (interim single-host — see REQ-0006): [DD-0008](DD-0008.md), [DD-0010](DD-0010.md), [DD-0011](DD-0011.md), [DD-0012](DD-0012.md) | — | — | — |
| [REQ-0004](REQ-0004.md) | Distributable packaging — install the agent workforce into any existing project | Stage 6→7 in progress | — | [approved ×5](UC-0014.md) | draft ×5: [UC-0014](../specs/UC-0014.feature)–[UC-0018](../specs/UC-0018.feature) | draft: [HLD-0004](HLD-0004.md), [DD-0009](DD-0009.md) | ✓ 36 green | contract/install/updatecheck + `dod install` + wired check | — |
| [REQ-0006](REQ-0006.md) | Isolated parallel agent orchestration — branch/PR worktree + supervisor registry + PR-gated completion | Stage 0 approved | — | — | — | — | — | — | — |
| [REQ-0007](REQ-0007.md) | Low-context friendliness — packaged LLM-facing artefacts carry current state only | Stage 0 — draft, pending owner signoff | — | — | — | — | — | — | — |

## Conventions

- One row per REQ. Mark a cell `—` until that artifact exists, `draft` when written and awaiting signoff, `✓` when it resolves.
- A REQ may not advance a pipeline stage until its row shows the prior stage's artifact.
- Stage 0 exit requires a GitHub issue for every known activity — see the issue tracker.

## Artifact templates

No skeleton files are needed — the shipped tree is the template. Read the worked chain
in order: [REQ-0001](REQ-0001.md) → its approved UCs → HLD → DD. Trace-comment
convention: [AGENTS.md §5](../AGENTS.md); stage sandbox map: §6.
(Owner ruling 2026-12-24, OW-09 — issue #6 closed as shrunk to this pointer.)
