# ---
# id: SPEC-UC-0009
# uc: UC-0009
# req: REQ-0003
# status: delivered
# ---
# Behavior contract for UC-0009 — Detect stalled work; one status view.
# 1:1 with docs/UC-0009.md scenarios S1–S4 (ARCH-0001 §4).

Feature: Stalled work is reported, and one view shows every worker's state and item

  @UC-0009-S1 @happy
  Scenario: One view shows every worker and its item, and done means delivered
    Given one or more background workers, running, stalled, or done
    When the owner views status via the "dod status" skill
    Then a single view shows each worker's state and its work item (AC-6)
    And the view joins files (identity, markers) with feed (liveness)
    And a done item reads "delivered", produced pending review, never "approved" (ruling 6)
    And signoff stays human (REQ-0003 §4)

  @UC-0009-S2 @happy
  Scenario: A killed worker's item is detected, reported, and resume-eligible
    Given an item whose open started-marker belongs to a worker session that is no longer active
    And composite liveness says ended: idle_outcome interrupted or failed, or seq stalled past the adapter's threshold
    When stall detection runs
    Then the item is reported as stalled (FR-4, AC-4)
    And the item is eligible for resume (UC-0007 S1)
    And nothing is silently lost
    And a slow-but-advancing worker, seq moving and session busy, is not flagged, because the threshold measures elapsed time, not busyness

  @UC-0009-S3 @edge
  Scenario: A stale or down feed degrades honestly, and says so
    Given the liveness feed is unavailable, or stale — its seq stalled below "log.synced" beyond the threshold
    When the status view renders
    Then it states the feed's condition plainly
    And it falls back to files-only timestamp suspicion
    And it labels that suspicion "unconfirmed", never silently pretending to see
    And the "dod continue" path still works off files alone, because resume reads artifacts, not the feed

  @UC-0009-S4 @failure
  Scenario: Disagreement is surfaced, never silently merged
    Given files and feed disagree about one work item
    And the disagreement is: the marker says the item is claimed and open while the feed says its session ended long ago, or a closed marker sits beside a session the feed still reports busy
    When the status view renders
    Then it shows both sides and the disagreement per item
    And each value's source is named, files or feed
    And a human adjudicates
    And no smoothed state is ever produced (ruling 5)