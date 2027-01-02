# ---
# id: SPEC-UC-0017
# uc: UC-0017
# req: REQ-0004
# status: draft — Stage 3, pending owner signoff
# ---
# Behavior contract for UC-0017 — Refuse, never overwrite.
# 1:1 with docs/UC-0017.md scenarios S1–S4.

Feature: Installation refuses rather than overwrites — every collision is listed, a refusal writes nothing, and only dod-owned paths upgrade

  @UC-0017-S1 @happy
  Scenario: A repo dod knows nothing about is safe to install into
    Given an existing project — its own "AGENTS.md", its own "docs/", maybe a ".dodignore" — with no collision against anything the install would write
    When the owner runs the install or scaffold
    Then the install completes using only new paths (FR-4, AC-5)
    And every pre-existing file is untouched — byte-identical (FR-4, AC-5)
    And the tool is safe to run on a repo it knows nothing about (REQ-0004 §6)

  @UC-0017-S2 @edge
  Scenario: Every collision is listed; nothing is written
    Given a repo that already contains files a dod install or scaffold would write — its own "AGENTS.md", a "docs/" entry, a ".dodignore", or any other colliding path NOT owned by dod
    When the install or scaffold runs
    Then every collision is listed and NOTHING is written (FR-4, AC-5, ruling 3)
    And every pre-existing non-dod-owned file is byte-identical afterwards (FR-4, AC-5, ruling 3)
    And the list is complete — the tool does not stop at the first collision — and each entry names the colliding path, so the human can see exactly what conflicts and decide (AC-5, ruling 3)
    And a path that dod itself owns is NOT a collision — it upgrades (FR-9, AC-10; S4)

  @UC-0017-S3 @failure
  Scenario: A refused install leaves no half-scaffold
    Given a collision discovered mid-scaffold — the kind of state a naive write-as-you-go implementation would leave behind
    When the install refuses
    Then partial writes are forbidden: the refusal leaves every pre-existing non-dod-owned file byte-identical and no half-scaffold exists (ruling 3, FR-4, FR-9)
    And the outcome is fixed — zero writes on refusal — while the mechanism (check-all-collisions-before-write vs. atomic rollback) is Stage 1 design (ruling 3 fixes the outcome, not the implementation)
    And a refused install that leaves debris behind fails AC-5 even if its message is perfect (AC-5)

  @UC-0017-S4 @edge
  Scenario: Reinstall over an existing dod install upgrades — the carve-out from refusal
    Given a project that already has a dod install — dod-owned contract files present at dod-owned paths, alongside its own pre-existing artifacts
    When the owner installs a newer "dod" ("pip install -U definition-of-done")
    Then the dod-owned files refresh to the new version's contract (FR-9, AC-10)
    And every pre-existing artifact dod does not own is byte-identical afterwards (FR-9, AC-10)
    And dod-owned paths are never refused as collisions — refusing a reinstall would make upgrades impossible (ruling 3 refinement)
    And the refuse rule stands for everything else: a collision with a non-dod-owned file still refuses, with the complete collision list (FR-4, AC-5, ruling 3; S2)