# ---
# id: SPEC-UC-0018
# uc: UC-0018
# req: REQ-0004
# status: draft — Stage 3, pending owner signoff
# ---
# Behavior contract for UC-0018 — Keep the install current.
# 1:1 with docs/UC-0018.md scenarios S1–S3.

Feature: Version reporting tells the human what is installed and whether a newer release exists, and an update happens only on explicit human confirmation

  @UC-0018-S1 @happy
  # The update executor (package upgrade + dod-owned file refresh) is Stage 1
  # design; this contract fixes the observable outcome only.
  Scenario: A newer version ships; the human says yes
    Given a newer "dod" version published on the registry and an older one installed
    When the owner runs "dod version"
    Then the output reports the installed version and that a newer version is available, inline (FR-6, AC-7)
    And the check is a registry lookup only — no project data leaves the machine (FR-6)
    And the agent-facing surface prompts — "a new version is available, do you want to update now?" (FR-7)
    When the human confirms
    Then the update proceeds (FR-7, AC-8)
    And the confirmation is explicit: the update happens because a human said so (FR-7, AC-8)
    And the reported version after the update equals the new release's version (FR-5)

  @UC-0018-S2 @failure
  Scenario: No connection — the check vanishes, the command does not
    Given no network connection, or a version check that times out or errors at the registry
    When the owner runs "dod version"
    Then the installed version is still reported promptly and the command succeeds (FR-6, AC-6)
    And the availability check fails silently — nothing hangs, nothing blocks, no error wall (FR-6, AC-6)
    And the primary job — telling the user what they have — never depends on the network (FR-6)

  @UC-0018-S3 @edge
  Scenario: The human declines — nothing changes, no nagging
    Given a newer version is available and the prompt is shown
    When the human declines
    Then nothing changes: no silent update (FR-7, AC-8)
    And no repeated nagging beyond the surface's normal behavior (FR-7, AC-8)
    And the version report stays honest about what is installed (FR-5)
    And no nagging loop is pushed either way (FR-7, AC-8); whether a decline persists across runs is Stage 1 design — not pinned here