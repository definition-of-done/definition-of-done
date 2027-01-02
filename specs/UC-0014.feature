# ---
# id: SPEC-UC-0014
# uc: UC-0014
# req: REQ-0004
# status: draft — Stage 3, pending owner signoff
# ---
# Behavior contract for UC-0014 — Install the workforce into an existing project.
# 1:1 with docs/UC-0014.md scenarios S1–S5.

Feature: One documented install command puts the workforce into an existing project without this repository, and the tool reports exactly which release it is

  @UC-0014-S1 @happy
  Scenario: One command, from a clean machine, into an existing project
    Given a machine with no access to this repository — no clone, no checkout — holding an existing project dod has never touched
    When the owner runs the documented standard install command ("pip install definition-of-done", ruling 1)
    Then the "dod" CLI lands on PATH (FR-1, AC-1)
    And the dod-owned contract files land in the project as new files (FR-1, AC-1)
    And the install works from the published package alone; this repository is never required (FR-1, AC-1)

  @UC-0014-S2 @happy
  Scenario: The user can tell what they installed
    Given "dod" installed from the published PyPI release (ruling 1)
    When the owner runs "dod version"
    Then the reported version equals the version on the published release package it came from (FR-5, AC-2)
    And the user's window into "what did I get" is exact: the tool reports the release, and the release is findable on the registry (FR-5)

  @UC-0014-S3 @edge
  Scenario: A stale install reports its own published version, not a newer one
    Given a "dod" installed from an older published release, and a newer release exists on PyPI
    When the owner runs "dod version"
    Then the reported version equals the version of the installed package (FR-5, AC-2)
    And the same run also reports inline whether a newer release exists (FR-6; UC-0018)
    And there is no silent self-upgrade: an update proceeds only on explicit human confirmation (FR-7)
    And nothing about the install path modifies a file it did not create (FR-4)

  @UC-0014-S4 @failure
  Scenario: A version that resolves to no published release is a broken install
    Given an installed "dod" whose reported version matches no published release package
    When the owner checks the version against the registry
    Then the mismatch is visible to the owner (FR-5, AC-2)
    And the install fails AC-2: every shipped release must report a version that exists on PyPI (FR-5, AC-2)
    And the chain does not ship a release whose version identity breaks — a gate on the release path, pinned here as the acceptance consequence (FR-5, AC-2)

  @UC-0014-S5 @edge
  Scenario: Reinstall over an existing dod install upgrades; nothing else changes
    Given a project that already has a dod install — dod-owned contract files present, plus its own pre-existing artifacts
    When the owner reinstalls a newer "dod" ("pip install -U definition-of-done")
    Then the dod-owned files refresh to the new version's contract (FR-9, AC-10)
    And every pre-existing artifact dod does not own is byte-identical afterwards (FR-9, AC-10)
    And dod-owned paths upgrade; they are never refused as collisions — the refuse rule (UC-0017, ruling 3) governs pre-existing artifacts not owned by dod only (FR-9)