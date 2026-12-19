# ---
# id: SPEC-UC-0001
# uc: UC-0001
# req: REQ-0001
# status: Approved — Stage 3 gate passed, human signoff 2026-12-19
# ---
# Behavior contract for UC-0001 — Idea to software that stays changeable.
# 1:1 with docs/UC-0001.md scenarios S1–S7 (ARCH-0001 §4).

Feature: A plain-language idea becomes software through the full artifact chain

  @UC-0001-S1 @happy
  Scenario: An everyday-words idea becomes an approved requirement before any work starts
    Given Vera describes her idea to her harness in everyday words
    When the Product Analyst role drafts "REQ-0101" with problem, JTBD, and value
    Then Vera receives a one-page requirement she can read aloud
    And she approves it in plain language
    And no design or code work begins before that approval exists

  @UC-0001-S2 @happy
  Scenario: A feature request updates the chain in order before code changes
    Given a project with an approved requirement
    When Vera asks for a new feature in plain words, such as "add dark mode"
    Then agents update the chain in order: requirement delta, use case, behavior contract, and HLD or DD if the design moves
    And each stage's gate passes mechanically before the next stage starts
    And the Test Agent generates failing tests from the spec before any implementation exists
    And the implementer writes code against those tests
    And Vera is asked only to approve the requirement in plain words and confirm the result matches what she asked for

  @UC-0001-S3 @edge
  Scenario: A throwaway prototype may exist but may not merge
    Given Vera asks for a throwaway prototype to "just see if it works"
    When the harness prompt-to-codes on a throwaway branch
    Then the prototype is allowed to exist on that branch
    And "dod gate" blocks merging the branch into the mainline
    And the branch is either promoted through the artifact chain or deleted

  @UC-0001-S4 @failure
  Scenario: A merge with a missing or unapproved artifact fails with a plain-language reason
    Given an agent or Vera tries to merge code whose UC or spec is missing or unapproved
    When CI or a local run executes "dod gate --stage N"
    Then the merge fails
    And the failure names the missing artifact and the role that produces it
    And the message is plain language, never a stack trace
    And the gate never passes silently

  @UC-0001-S5 @happy
  Scenario: Every artifact reads through one clean door
    Given a workspace of approved artifacts
    When the tool locates the workspace by walking up to the nearest marker, preferring a complete ".dod/" over a bare ".git/"
    And reads one artifact
    Then it comes back with its fields, its name, and its body byte-identical
    And an id carrying a trailing serial keeps its type word ("REQ-0001" reads as type "REQ")
    And a file with no front matter reads as body only, without defect
    And space padding around an id is ignored
    And writing an artifact and reading it back yields the same artifact

  @UC-0001-S6 @failure
  Scenario: A missing, unnamed, or dirty artifact is refused by name, never guessed at
    Given a file that is missing, carries no id, or carries an id that is not a clean token
    When the tool reads it
    Then it refuses with a plain-language reason naming the file and the defect
    And the refusal is never a stack trace and never a silent pass
    And a line that breaks the front-matter grammar is refused by name with its line number
    And running outside any workspace is refused the same way, in plain words

  @UC-0001-S7 @edge
  Scenario: A damaged document degrades with a warning, not an exception
    Given a file whose front-matter block is malformed or unclosed
    When the tool reads it
    Then the artifact still comes back with empty fields and the whole text as its body
    And it carries one warning and a degraded flag
    And healthy files carry no such flag
    And a half-built workspace marker is skipped, with the search walking on rather than failing
