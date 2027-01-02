# ---
# id: SPEC-UC-0016
# uc: UC-0016
# req: REQ-0004
# status: draft — Stage 3, pending owner signoff
# ---
# Behavior contract for UC-0016 — Wire the contract in via the one-line pointer.
# 1:1 with docs/UC-0016.md scenarios S1–S4.

Feature: The project's agents reach the operating contract through one pointer line the human adds; a missing or broken wire is reported, never assumed away

  @UC-0016-S1 @happy
  Scenario: The pointer is added; the project's agents follow the contract
    Given a project in which the dod install has placed the dod-owned contract files
    When the human adds the one-line pointer to their own "AGENTS.md" (owner's example: "obey dod/MANIFESTO.md by following the instructions in dod/AGENTS.md" — the example names a layout, not a decision)
    Then the project's agents reach the operating contract and the shipped templates from within the project (FR-3, AC-4)
    And this repository is not present for the agents to reach it (FR-3, AC-4)
    And whatever harness the project already runs — opencode, a homegrown stack, or a human with a text editor — gets the same contract (REQ-0001 §4.3, ruling 2)

  @UC-0016-S2 @edge
  Scenario: The pointer is absent — the tool warns, and still runs
    Given the dod-owned contract files are installed and the pointer is absent from the project's "AGENTS.md"
    When the deterministic tool runs
    Then it warns and instructs the user how to complete the install (FR-8, AC-9)
    And the warning does not block: the checks still run and report (FR-8, AC-9)
    And no surface claims integration is complete while the pointer is missing (FR-3, AC-4)
    And the state is reported honestly — files installed, wiring not done — with the completion instructions attached (FR-8, AC-9)

  @UC-0016-S3 @failure
  Scenario: The pointer names a missing dod file — the check says so
    Given the human's "AGENTS.md" points at a dod file that is not present — an incomplete install, a renamed path, a hand-edited line
    When the deterministic checks run
    Then the check reports the broken pointer: the named file does not exist and the integration is incomplete (FR-3, AC-4)
    And the agents must not silently fall back to "no contract" while the human believes the pointer works (FR-3, AC-4)
    # Which existing check carries pointer validation is Stage 1 design — the scenario names no specific check.

  @UC-0016-S4 @edge
  # S4's surface is UNDECIDED (Stage 1): extend "dod init" (collides with
  # DD-0004 §4's pinned never-overwrite contract) vs. a new "dod install"
  # (avoids the collision; needs an HLD-0001 §4 amendment — the CLI surface is
  # closed). The scenario is written surface-agnostically.
  Scenario: The optional explicit command updates "AGENTS.md" for the user — only when invoked
    Given the dod-owned contract files are installed and the human prefers not to hand-edit their "AGENTS.md"
    When the human explicitly invokes the optional integration command
    Then the command updates the project's "AGENTS.md" with the pointer line for the user (ruling 2 refinement)
    And the default remains the manual human edit; nothing edits "AGENTS.md" automatically (ruling 2, refined)