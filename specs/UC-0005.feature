# ---
# id: SPEC-UC-0005
# uc: UC-0005
# req: REQ-0002
# status: Approved — Stage 3 gate passed, human signoff 2026-12-19
# ---
# Behavior contract for UC-0005 — Release collateral is compiled, not invented.
# 1:1 with docs/UC-0005.md scenarios S1–S4 (ARCH-0001 §4).

Feature: Release collateral is compiled from captured entries, so every claim carries its receipt

  @UC-0005-S1 @happy
  Scenario: A release pack assembles itself from captured entries
    Given a release with captured collateral
    When Marcus runs the compiler
    Then he receives a per-release pack and per-feature packs
    And each claim carries its evidence link
    And audience sections are separated: developer-facing and executive-facing

  @UC-0005-S2 @happy
  Scenario: The marketing bot reads the pack, not the repo
    Given Marcus's marketing bot needs launch copy
    When it is pointed at the compiled pack
    Then every claim it may use resolves to cited evidence inside the pack
    And it never has to chase the team for quotes

  @UC-0005-S3 @edge
  Scenario: A broken evidence link downgrades, not disappears
    Given a pack claim whose evidence link no longer resolves because the test was renamed
    When the Compiler role re-checks every evidence link while building the pack
    Then the claim is demoted to "unverified" in the pack
    And the stale source entry is named for a human to fix
    And the claim neither passes silently nor vanishes

  @UC-0005-S4 @failure
  Scenario: An unverified claim presented as fact is caught
    Given a generated pack contains a claim that neither cites evidence nor carries the "unverified" mark
    When the Compiler role's self-check runs over the pack
    Then it refuses to deliver the pack
    And it names the offending claim
    And Marcus, who must read the pack before use, enforces the same rule as a human
