# ---
# id: SPEC-UC-0004
# uc: UC-0004
# req: REQ-0002
# status: Approved — Stage 3 gate passed, human signoff 2026-12-19
# ---
# Behavior contract for UC-0004 — Selling points are captured while the work happens.
# 1:1 with docs/UC-0004.md scenarios S1–S4 (ARCH-0001 §4).

Feature: Selling points are captured with their evidence while the work happens

  @UC-0004-S1 @happy
  Scenario: A differentiator is recorded at the moment it is proven
    Given an implementer agent discovers its gate-checked module outperforms the common alternative while completing its task
    When it produces its work artifact
    Then a collateral entry tagged to the feature exists citing the benchmark run
    And the entry is machine-checkable

  @UC-0004-S2 @happy
  Scenario: Cons and caveats are captured with the same duty as pros
    Given a Review Agent orders a refactor or an architect records a rejected alternative
    When the role finishes
    Then the trade-off appears as a collateral entry with the review notes or the ADR as its evidence link
    And the pros/cons list is built from honest records, not written fresh for launch

  @UC-0004-S3 @edge
  Scenario: An observation with no evidence yet is kept, honestly labeled
    Given a role notices something marketing-relevant it cannot currently prove, such as a competitive observation
    When it records the entry
    Then the entry exists with "unverified" set
    And the claim is neither dropped nor stated as fact

  @UC-0004-S4 @failure
  Scenario: A silent feature is flagged at integration
    Given a feature reaches integration with zero collateral entries
    When "dod trace" runs its collateral-coverage check
    Then the feature is flagged
    And zero captured value signals is a finding, not a pass
