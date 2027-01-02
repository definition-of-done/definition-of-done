# ---
# id: SPEC-UC-0015
# uc: UC-0015
# req: REQ-0004
# status: draft — Stage 3, pending owner signoff
# ---
# Behavior contract for UC-0015 — Run the deterministic checks in an installed project.
# 1:1 with docs/UC-0015.md scenarios S1–S3.
# Note: the unwired-contract warning (FR-8) appears in UC-0015's boundaries but is
# pinned as a scenario in UC-0016 S2; this file stays 1:1 with the UC's scenarios.

Feature: The same governed gates run in an installed project and report honestly — never crash, never pass silently, never fake a green

  @UC-0015-S1 @happy
  Scenario: The gates run against the installed project
    Given an existing project repo with no dod artifacts
    When the owner installs "dod" (UC-0014) and runs the deterministic checks (owner's example: "dod check")
    Then the checks run against that project and gate its artifacts (FR-2, AC-3)
    And the gates are the same governed gates this repo runs — same checks, same meanings, no local weakening (FR-2)

  @UC-0015-S2 @edge
  Scenario: A project with no artifacts yet gets a report, not a crash
    Given a project in which the checks find no artifacts to evaluate — none written yet, or a chain that has not started
    When the deterministic checks run
    Then they report the absence as a finding: which artifacts are missing and what the chain expects (FR-2)
    And they never crash, never exit silently, and never report a pass over nothing (FR-2; AGENTS §8.4 — verification is executed, not asserted)

  @UC-0015-S3 @failure
  Scenario: Malformed artifacts are reported, never waved through
    Given a project whose artifacts exist but are malformed — unparseable, missing required IDs, broken traceability links
    When the deterministic checks run
    Then each malformed artifact is reported as a finding with its reason, and the gate fails for that project (FR-2, AC-3)
    And a malformed artifact is never treated as absent — that would hide it — and never treated as valid — that would fake a green (FR-2, AC-3)
    And the report is readable by a human who has read nothing else (AGENTS §9)