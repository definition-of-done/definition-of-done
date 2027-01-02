# ---
# id: SPEC-UC-0019
# uc: UC-0019
# req: REQ-0005
# status: Approved — Stage 3 gate passed, human signoff 2027-01-02 (reviewed SHA `e6a9a9b`)
# ---
# Behavior contract for UC-0019 — CI verifies the artifact graph on every
# push to main. 1:1 with docs/UC-0019.md scenarios S1–S6.
# The gates.yml wiring itself belongs to OW-16 (#26) and Stage 1 design;
# this contract fixes the step's observable behavior only.

Feature: On every push to main, CI runs dod's structural checks; FAIL reddens the check, WARN never does, and the step never mutates the tree or asserts a check count

  @UC-0019-S1 @happy
  # The workflow wiring and runner setup are Stage 1 design; this contract
  # fixes the observable outcome only.
  Scenario: A clean change lands
    Given the artifact graph and codebase pass all dod checks — no FAILs
    When a change is pushed to main and the workflow runs
    Then the dod step runs "dod check all" and exits 0
    And the dod check reports green (REQ-0005 §3)
    And any WARN findings are reported but do not change the outcome (RFC-0002 §2.1)

  @UC-0019-S2 @failure
  Scenario: A traceability regression lands
    Given a change deletes a REQ that UCs still cite, or invalidates front matter, or introduces a coverage gap
    When the change is pushed to main and the workflow runs
    Then the dod step exits non-zero
    And the dod check reports red on main — the regression is visible immediately, not silently landed (UC-0019 Context)
    And the check keeps reporting red until the graph is valid again — fixed forward, not excused

  @UC-0019-S3 @edge
  Scenario: Work in progress carrying WARNs only
    Given a session lands a change whose findings are all WARNs — the normal mid-chain state
    When the change is pushed to main
    Then the dod check stays green
    And the gate never punishes work in progress at the WARN tier (REQ-0005 §3)

  @UC-0019-S4 @edge
  Scenario: The gate never mutates the tree
    Given the workflow runs in CI
    When the dod step runs
    Then the command is the bare check — "--fix" never appears in any form (RFC-0002 §5d, verified hazard)
    And no file in the repository is modified by the gate

  @UC-0019-S5 @edge
  Scenario: The gate never lies about size
    Given the check registry moves — checks are added or retired between runs (24 → 25 during 2027-01-02 alone)
    When the workflow and its documentation describe the gate
    Then no workflow step or document asserts a check count
    And the contract speaks only in exit codes (UC-0019 scenario 5)

  @UC-0019-S6 @failure
  Scenario: The gate fails closed
    Given the dod step itself errors — install failure, crash, or missing binary
    When the workflow runs
    Then the check reports failure, never silence and never a pass (RFC-0002 R5)
    And a gate that cannot run does not pass