# ---
# id: SPEC-UC-0008
# uc: UC-0008
# req: REQ-0003
# status: delivered
# ---
# Behavior contract for UC-0008 — Spawn and monitor parallel background workers.
# 1:1 with docs/UC-0008.md scenarios S1–S5 (ARCH-0001 §4).

Feature: Parallel workers spawn on distinct items, stay contained, and resize on demand

  @UC-0008-S1 @happy
  Scenario: N workers spawn, each on a distinct item, each flagged
    Given decomposed work ready to run in the plan trees
    When the owner runs the "dod sessions 5" skill
    Then five background workers spawn, each on a distinct work item (AC-2)
    And each started item carries an open started-marker with enough state to find and resume it (AC-3)
    And the target count of 5 is recorded in files

  @UC-0008-S2 @happy
  Scenario: The worker count changes mid-flight, file-first
    Given N background workers running
    When the owner changes the worker count to more or fewer
    Then the new target is recorded in files first
    And growth spawns more workers, each flagged like a first spawn
    And shrinkage winds workers down at item boundaries, because no cross-process kill exists and graceful drain is the only stop primitive
    And any observed-vs-target disagreement is surfaced in the status view, never silently reconciled (AC-5)

  @UC-0008-S3 @edge
  Scenario: A request that outruns the ready work spawns short, and claims never collide
    Given the requested worker count exceeds the number of distinct ready items, or two workers claim the same item
    When the skill dispatches
    Then it spawns only as many workers as there are distinct ready items
    And it reports the shortfall plainly
    And marker claims are first-writer-wins, and a collision is surfaced, never double-assigned

  @UC-0008-S4 @failure
  Scenario: A spawn whose containment cannot be verified is refused, not trusted
    Given a worker spawn
    When the harness gives no verifiable evidence that AGENTS.md and the global rules reach the child session
    Then the spawn is refused with a plain-language reason, because containment is a requirement (ruling 4), not an inference (U6)
    And where a worker does run, dispatch declares its scope whitelist
    And the worker's first act is to read AGENTS.md and the global rules and restate its scope
    And a write outside the declared scope is flagged as a containment violation

  @UC-0008-S5 @failure
  Scenario: A worker that dies right after spawn is not silently lost
    Given a spawned worker whose session ends abnormally before its item finishes
    When the marker is checked against observed liveness
    Then the open marker remains
    And the item is reported stalled (UC-0009 S2)
    And the item is eligible for resume (UC-0007 S1)
    And nothing is deleted and nothing is silently dropped