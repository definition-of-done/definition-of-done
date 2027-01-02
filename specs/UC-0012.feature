# ---
# id: SPEC-UC-0012
# uc: UC-0012
# req: REQ-0003
# status: Approved — Stage 3 gate passed, human signoff 2027-01-02
# ---
# Behavior contract for UC-0012 — Spawn and resize parallel workers.
# 1:1 with docs/UC-0012.md scenarios S1–S5 (HLD-0003 §7, §8.2).

Feature: The owner changes the worker count on invocation — spawn the difference, drain the surplus, kill nothing

  @UC-0012-S1 @happy
  Scenario: Raise the target: spawn the difference, distinct items, cost stated
    Given the plan tree holds distinct open items and the owner invokes "dod sessions N"
    When the skill runs
    Then it records N in the target file and states the ≈N× token cost before spawning (HLD-0003 §7.3)
    And it reconciles target × actual (spawn records × feed) and spawns the difference as a loop of idempotent creates (§7.1)
    And each worker lands on a distinct open item the plan tree already scoped (REQ-0003 §4; AC-2, FR-2)
    And each worker carries the containment chain in its dispatch prompt (§5.1) and writes its own marker as its first action (UC-0010 S1; AC-3)
    And the spawner records each spawn in ".work/spawns.jsonl" (§6.2); the new workers appear in status (UC-0013; AC-5)

  @UC-0012-S2 @happy
  Scenario: Lower the target: drain, never kill
    Given N background workers running and the owner invokes "dod sessions M" with M < N
    When the skill runs
    Then M is recorded in the target file first
    And the surplus stops being assigned new items, and the running workers finish their current items (HLD-0003 §7.2, drain)
    And the new count is reflected in status (AC-5 → UC-0013 header)
    And nothing is killed: a delete primitive exists but is silent to observers and transcripts die with the session (§7.2) — drain stays correct
    And manual kill remains the owner's override, not the design

  @UC-0012-S3 @edge
  Scenario: Reconciliation runs on invocation — there is no daemon
    Given workers spawned by an earlier invocation and no invocation since — a worker may have died, actual may have drifted
    When the owner next invokes "dod sessions" or "dod status"
    Then reconciliation (target × actual) runs then and only then (HLD-0003 §7.2; ARCH §8: no service in scope)
    And "dod status" renders the gap (UC-0013 header), "dod sessions" acts on it
    And idempotent creates make the retry safe — no documented dedup exists, so the spawner reconciles count vs target before retrying (§7.1)

  @UC-0012-S4 @edge
  Scenario: The request outruns the ready work
    Given the target exceeds the number of distinct open items in the plan tree
    When the spawner reconciles
    Then it spawns only as many workers as there are distinct open items and reports the shortfall plainly (HLD-0003 §8.2 — partial spawn)
    And status shows actual vs target (UC-0013)
    And it never double-assigns an item (AC-2) and never invents work the plan does not scope (REQ-0003 §4)

  @UC-0012-S5 @failure
  Scenario: A refused spawn is reported, never retried in a loop
    Given a spawn is refused — e.g. the spawner's "subagent" permission denies it
    When the skill hits the refusal
    Then it reports the refusal plainly and does not retry in a loop (HLD-0003 §8.2 — no documented dedup; a retry loop would multiply the refusal)
    And the target file still records the owner's count and status shows actual vs target (AC-5; UC-0013), so the gap is visible for the owner to resolve
    And a worker that does spawn but cannot be containment-verified is marked "containment unverified" in the view and the owner rules (HLD-0003 §5.3)
    And the spawner does not proceed on restated rules alone (§5.1 dispatch self-report)