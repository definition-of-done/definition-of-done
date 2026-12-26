# ---
# id: SPEC-UC-0007
# uc: UC-0007
# req: REQ-0003
# status: delivered
# ---
# Behavior contract for UC-0007 — Resume interrupted work from saved plan state.
# 1:1 with docs/UC-0007.md scenarios S1–S4 (ARCH-0001 §4).

Feature: Interrupted work continues from saved plan state, never from chat logs

  @UC-0007-S1 @happy
  Scenario: A dead session's item continues from its saved plan state
    Given a session died mid-item
    And the item carries an open started-marker
    And the item's saved plan state names its next step
    When the owner runs the "dod continue" skill
    Then the item continues from its saved plan state, reading artifacts and never chat logs (AC-1)
    And the resumed session registers itself against the marker so the status view can observe it

  @UC-0007-S2 @edge
  Scenario: With no open marker, the skill reports nothing to resume and invents nothing
    Given no open started-marker exists in the plan trees
    When the owner runs "dod continue"
    Then the skill reports "nothing to resume" plainly and stops
    And it does not pick new work
    And it does not close a marker it did not open
    And it reconstructs nothing from chat logs

  @UC-0007-S3 @failure
  Scenario: An open marker with no reachable saved state is refused by name
    Given an open started-marker whose saved plan state is missing, unreadable, or points at a nonexistent file
    When "dod continue" runs
    Then the skill refuses with a plain-language reason naming the marker and the defect
    And the item stays open and flagged
    And the skill never fabricates state
    And it never replays a transcript to substitute for it

  @UC-0007-S4 @edge
  Scenario: Several interrupted items resume in the plan's order
    Given two or more items carry open started-markers
    When the owner runs "dod continue"
    Then the skill reports every open item
    And it continues the plan's first open item
    And the others stay open and flagged for the next resume
    And the order comes from the plan tree, because orchestration runs the plan and does not choose it (REQ-0003 §4)