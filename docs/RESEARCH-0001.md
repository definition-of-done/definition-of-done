---
id: RESEARCH-0001
---
# RESEARCH-0001 — Industry agent-orchestration patterns (input to REQ-0006)

**Provenance.** Adopted into the repo 2027-01-02 by owner ruling A (REQ-0003
S-h close; recorded in REQ-0003.plan's Work state). Commissioned web research,
produced by a research agent. Original research date 2027-01-02 — the memo
body's date line below reads "2026-01-02"; that is a typo, corrected to
2027-01-02 in the copied body, and noted here. Document class: research input
— NOT a pipeline artifact (REQ/UC/HLD/DD); it exists to evidence REQ-0006
Stage-0 and the Stage-1 architecture gate's per-decision citations. Evidence
tags [D]/[M]/[U]/community are preserved as defined in the memo body.

---

# Decision memo: has industry solved agent orchestration?

Scratch memo for the sdlc-agents "Agent Orchestration" successor REQ. Date: 2027-01-02.
Scope: branch/PR-based agent isolation + handoff, and multi-instance/multi-client agent
coordination. Web research only; no repo writes.

Evidence tags used throughout:

- **[D]** documented in vendor/product docs
- **[M]** marketing claim, not independently documented
- **[U]** undocumented (I will not infer it)
- Community-practice sources are labelled as such.

---

## 1. Honest headline

**Partially. The PR-as-handoff / CI-as-gate / isolated-worker pattern is real,
documented, and shipping — but every product runs it through one supervisor, and
nobody ships coordinator-less peer coordination across separate clients.**

What industry has solved and documents: each agent task gets an isolated
environment (cloud VM, git worktree, or dedicated branch), commits there, and
hands off via a pull request that CI gates. Humans review, agents are notified,
workers are resumable by ID. This is a mature, converged pattern family across
GitHub, Devin, Jules, Codex, Cursor, OpenHands, and Factory. [D]

What nobody has solved (or ships): live cross-branch liveness between agents,
and peer supervision across independent clients with no coordinator. Every
documented product uses a single supervisor/orchestrator that spawns workers,
tracks them, and resumes them. Even Claude Code's experimental "agent teams"
(shared task list, self-claim, JSON mailboxes) still runs under one supervisor
process with documented limitations. [D]

For our design that means: our current single-host, one-checkout, direct-to-main
shape is *not* what industry converged on — industry converged on isolated
workers + supervisor + PR gate. But the multi-client shape we feared we were
missing does not exist anywhere; we should not wait for it.

---

## 2. Per-solution table

Questions asked of each solution:

- **(a)** Isolation of parallel agent work (branch / worktree / VM)?
- **(b)** Handoff / completion mechanism (PR? notification? who merges)?
- **(c)** Multi-agent coordination (supervisor, registry, messaging)?
- **(d)** Human re-entry (review, resume, interrupt)?
- **(e)** Conflict / race protection (locks, claims, leases, fences)?

| Solution | (a) Isolation | (b) Handoff | (c) Coordination | (d) Human re-entry | (e) Race protection |
| --- | --- | --- | --- | --- | --- |
| GitHub Copilot coding agent [D] | Own `copilot/` branch per task; agent restricted to it; runs in GitHub Actions | Opens PR per task; one PR per task; cannot self-merge or approve its own PR; requester cannot approve | Single agent per assignment; sessions resumable across clients; no peer-agent mechanism documented | PR review + approve required to merge; 59-min Actions session cap | Branch-scoped write restriction + PR review are the guards; no lock/lease vocabulary [U] |
| Devin [D] | Each Devin in its own isolated VM; coordinator session can spawn managed Devins | Opens PRs; branch protection still applies; coordinator notified when a child finishes or needs input | Explicit coordinator pattern: one session spawns/monitors/sleeps/terminates child Devins; ACU monitoring | Human can take over any Devin session; children needable via input prompts | VM isolation per worker; coordinator tracks children; no lease/fence docs [U] |
| Google Jules [D] | Per-task VM; works on a branch | Can publish branch or open PR; `automationMode: AUTO_CREATE_PR` | Single worker per task; GitHub label `jules` triggers tasks; pause/resume | Pause/resume; PR review | Per-task VM isolation; no multi-agent claim docs [U] |
| OpenAI Codex [D] | Cloud: per-task isolated VM workspace with published environments. Local: git worktrees; Local↔Worktree handoff | Cloud produces PR; local worktree changes hand back to local checkout | One task per environment; no cross-task coordination documented | Review PR / take back local changes; environments published for reproducibility | One-checkout-per-branch limit locally; VM isolation in cloud; no lease/fence docs [U] |
| Claude Code [D] | `--worktree` flag / agent view places agents in `.claude/worktrees/`; worktree isolation enforced | Agents surface PR status; completion surfaced in supervisor view | Agent view = one supervisor process tracking agents (Working / Needs input / Idle / Completed / Failed / Stopped + PR labels). Experimental agent teams: shared task list, self-claim, JSON mailboxes in `~/.claude/teams/{team}/inboxes/` — still one host, documented limitations | Supervisor view is the human re-entry point; needs-input state pulls human in | Self-claim on shared task list (first-writer-wins claim, no fencing documented) [D for claim, U for correctness guarantees] |
| Cursor Cloud Agents [D] | Isolated VM per agent; separate branch | PR handoff with artifacts | No peer coordination documented; plan-level concurrency caps | Review PR; multi-player surfaces | VM + branch isolation; concurrency cap is the only documented throttle [U for the rest] |
| OpenHands [D] | SDK runs in containerized runtime per session | Produces code; handoff is up to the caller | Event-sourced append-only event log; `TaskToolSet` synchronous sub-agents resumable by task ID; `tool_concurrency_limit`; blocking `DelegateTool` (`thread.join()`) | Caller drives; events are inspectable | Event log as single source of truth; concurrency limit, not leases [U] |
| Factory.ai droids / Workstreams [D] | Agents work on branches/tasks; orchestrator assigns | PRs tab with CI status; tasks get "Waiting on you" state; failing checks route back to owning agent | Explicit orchestrator: splits work, agents report back, shared folder | "Waiting on you" tasks; CI failure routing | Orchestrator owns assignment; no lease/fence vocabulary [U] |
| LangGraph / CrewAI / AG2 (context) [D] | Not a product concern; frameworks | Not applicable | LangGraph: checkpoint/resume durable state; CrewAI: hierarchical process with manager agent; AG2: group chat with speaker selection | Human can inject at graph/manager boundaries | Checkpointing is the consistency mechanism; no cross-process leases [U] |

Notes on the table: "U" in column (e) means no vendor documents locks, leases, or
fencing tokens anywhere in the orchestration layer. The closest things to race
protection in production products are: branch-scoped write restrictions, one
worker per branch/VM, and PR review. Claim-on-assign exists only in Claude
Code's experimental teams, documented with limitations.

Community git-worktree practice [community sources: gitworktree.org, randima.dev,
dev.to/battyterm, forasoft.com] describes the same shape informally: one human,
several worktrees off one checkout, each worktree = one agent = one branch,
merge back manually. Nothing there adds leases, fencing, or live liveness;
it is manual claim discipline plus branch isolation. Consistent with the
vendor picture: isolation is the solved half, coordination is the unsolved half.

---

## 3. Extracted named patterns

Eight patterns recur across ≥2 documented products:

1. **PR-gated completion.** Agent work is not done until a PR exists and CI is
   green; merge is a human (or policy) decision. GitHub, Devin, Jules, Codex,
   Cursor, Factory. [D]
2. **Claim-on-assign.** Work is claimed by assigning the task to the agent;
   the agent is then the only writer for it. GitHub issue assignment, Factory
   orchestrator assignment. Claude Code teams add self-claim on a shared task
   list. [D]
3. **Per-worker isolated environment.** Branch, worktree, or VM per task.
   Every product in the table. [D]
4. **Single supervisor + registry.** One orchestrator/supervisor spawns workers,
   tracks their state (a registry or status view), and routes their output.
   Devin coordinator, Claude agent view, Factory Workstreams, CrewAI manager,
   OpenHands caller. [D]
5. **CI as liveness oracle.** Failing checks are the signal that routes work
   back to the owning agent; CI status is the shared truth about progress.
   Factory, GitHub, Cursor. [D]
6. **Human-in-the-loop resume.** Workers pause in a "needs input" / "waiting on
   you" state; a human re-enters, and the worker resumes by ID/session.
   Devin, Claude Code, Jules pause/resume, Codex local↔worktree handoff,
   OpenHands resumable task IDs. [D]
7. **Event-sourced progress log.** Progress is an append-only log that can be
   replayed/inspected rather than live-mutated shared state. OpenHands events;
   LangGraph checkpoints are the durable-state analogue. [D]
8. **Concurrency caps instead of locks.** Where products throttle parallelism
   they cap counts (Cursor plan caps, OpenHands `tool_concurrency_limit`)
   rather than building lock/lease machinery. [D]

Absent everywhere: distributed locks, lease expiry, fencing tokens, live
cross-agent liveness, coordinator-less peer supervision. Leases/fencing are
vocabulary from distributed systems (Kleppmann) that no agent product has
adopted. [D/U — the absence is documented by exhaustive absence across the
vendor docs above.]

---

## 4. Mapping onto our two conditions

Condition 1 asked: *is branch/PR-based agent isolation + handoff solved?*
**Yes.** Patterns 1–3 are converged, documented, deployed, and cheap: an agent
gets a branch (worktree locally, VM+branch in cloud), works there, and a PR
with CI is the handoff. Our repo's own gate chain (behavior → CI → review) is
exactly pattern 1 + 5 applied to agents. Nothing in industry contradicts our
direction here; it confirms it.

Condition 2 asked: *is multi-instance / multi-client agent coordination
solved?* **No — and the shape we were waiting for does not exist.** Blunt
answer: "a separate client per agent, coordinating as peers, with no
coordinator" is not a shipped product shape anywhere. Every documented product
is fan-out from one supervisor (pattern 4). Where products do coordinate
peers (Claude Code agent teams), it is: one host, one shared task list,
self-claim, file/JSON mailboxes — i.e. still one supervisor process, and the
vendor documents its limitations. Notably, Claude Code teams' shape is the
closest commercial analogue to our current `.work/` design: shared state on
one host, claim discipline, message files — and even there the vendor flags it
as experimental.

What this means concretely for the design gaps we already know about:

- **Join visibility** → pattern 4/6: a supervisor registry with an explicit
  state per worker (Working / Needs input / Idle / Completed / Failed) solves
  it without any new coordination protocol. Industry does exactly this.
- **Distinct-item guarantee (double-claims)** → pattern 2: claim-on-assign by
  the dispatcher, or self-claim on a shared task list with first-writer-wins.
  No industry product uses leases here; the accepted answer is "one assigner."
- **Merge-gated Done** → pattern 1: Done = PR merged, not agent-asserted.
  This is already our stated gate philosophy; industry confirms it.
- **`.work/` merge semantics** → no vendor precedent found [U]; closest
  analogue is OpenHands' append-only event log: design `.work/` as
  append-only records rather than mutable shared markers, and the merge
  question mostly dissolves.
- **Live cross-branch liveness** → genuinely unsolved industry-wide. Nobody
  ships it. Do not put it in scope; CI + supervisor status (patterns 4, 5) is
  the substitute everyone actually uses.

---

## 5. Recommendation for the successor REQ's Stage-0 scope

Adopt the **single-supervisor + isolated-worker + PR-gate** pattern family
(patterns 1–7). Reject coordinator-less peer coordination as out of scope —
it does not exist to adopt.

Proposed Stage-0 FRs, one line each:

- **FR-1** Each agent task runs in an isolated checkout (git worktree on the
  single host; branch named per task). No agent writes outside its worktree.
- **FR-2** Work is claimed by assignment: the dispatcher assigns a task to at
  most one agent; self-claim is permitted only on a shared task list with
  first-writer-wins semantics recorded in the spawn-record.
- **FR-3** Completion means an opened PR; Done means the PR passed CI and a
  human merged it. Agents never merge or approve their own PR.
- **FR-4** One supervisor view lists every worker with a state
  (Working / Needs input / Idle / Completed / Failed / Stopped); the human
  re-enters through the Needs-input state.
- **FR-5** Coordination records under `.work/` are append-only event records
  (spawn, claim, state-change, completion), replayable, never mutated in place.
- **FR-6** Workers are resumable by task ID after interruption; state lives in
  the event log, not in the worker process.
- **FR-7** Parallelism is capped by count (configurable max active workers),
  not by locks or leases.
- **FR-8** Out of scope: live cross-branch liveness, multi-client/multi-host
  coordination, distributed locks, leases, fencing tokens.

Why this scope: every FR maps to a pattern with ≥2 documented product
precedents (§3), so the Stage-1 architecture gate can cite industry evidence
per decision. FR-8 exists because the research shows these are unsolved;
excluding them keeps Stage-0 honest rather than aspirational.

---

## 6. Stage-4 signoff verdict

**Sign off the single-host design as-is; commission the successor REQ on the
adopted pattern family above.**

Reasoning, plainly:

1. The current design (one host, one checkout, direct commits, `.work/`
   markers) is *weaker* than every documented industry shape on isolation and
   handoff, but the research did not find any evidence that the known
   breakages (join visibility, double-claims, merge-gated Done, `.work/`
   merge semantics) require new protocol invention. Each has a documented,
   shippable pattern: registry + assign + PR-gate + append-only log.
2. The one gap we cannot fill from industry — live cross-branch liveness — is
   unsolved everywhere; keeping it out of scope is evidence-based, not
   avoidance.
3. Caveat for the signoff: the current design lets agents commit directly to
   `main`, which *no* surveyed product permits (all use branch/worktree/VM +
   PR). The successor REQ's FR-1/FR-3 fix this; until they land, the current
   design remains a known-deviation single-host arrangement and should be
   signed off as "interim, single-host, deviation documented," not as
   industry-aligned.

Verdict: **GO** on commissioning the new REQ at the scope in §5. **No-go** on
any scope that includes multi-client peer coordination or lease/fencing
machinery — there is no industry evidence it works, only evidence it is
unsolved.

---

## 7. Sources

| Source | Note |
| --- | --- |
| docs.github.com — Copilot cloud agent (about / manage-and-track / risks-and-mitigations / working-on-an-issue) | [D] Issue assignment, `copilot/` branch restriction, no self-merge/approve, requester cannot approve, 59-min Actions cap, one PR per task, resumable sessions |
| docs.devin.ai — advanced-capabilities, when-to-use, sdlc-integration | [D] Coordinator session, managed Devins in isolated VMs, child finish/input notifications, ACU monitoring, sleep/terminate children, PR + branch protection |
| code.claude.com/docs — worktrees, agent-view, agent-teams | [D] `.claude/worktrees/`, supervisor states + PR labels, experimental teams: shared task list, self-claim, JSON mailboxes, documented limitations |
| developers.openai.com/codex — cloud-environments, git-worktrees; help.openai.com Codex cloud article | [D] Per-task VM, published environments, local worktrees, Local↔Worktree handoff, one-checkout-per-branch limit |
| cursor.com/docs/background-agent | [D] Isolated VMs, separate branch, PR handoff with artifacts, multiplayer surfaces, plan concurrency caps |
| jules.google/docs — running-tasks, tasks-repos, changelog | [D] Per-task VM, publish branch or PR, `AUTO_CREATE_PR`, `jules` label trigger, pause/resume |
| docs.openhands.dev — sdk/arch/overview, task-tool-set, events | [D] Append-only event log, synchronous resumable sub-agents by task ID, `tool_concurrency_limit`, blocking `DelegateTool` |
| factory.ai/docs/workstreams/overview | [D] Orchestrator splits work, agents report back, shared folder, PRs tab with CI status, "Waiting on you", failure routed to owning agent |
| docs.langchain.com — LangGraph overview + checkpointers | [D] Checkpoint/resume durable graph state |
| docs.crewai.com — hierarchical-process | [D] Manager-agent delegation pattern |
| docs.ag2.ai — groupchat | [D] Group chat with speaker selection |
| martin.kleppmann.com — how to do distributed locking | Vocabulary only: leases + fencing tokens; used in §3 to name what industry has *not* adopted |
| gitworktree.org/cases/parallel-ai-agents; randima.dev blog; dev.to/battyterm; forasoft.com | [community] Parallel worktrees per agent, manual claim discipline; no locks/leases/liveness claimed |