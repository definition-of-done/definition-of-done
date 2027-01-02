# ---
# id: SPEC-UC-0010
# uc: UC-0010
# req: REQ-0003
# status: Approved — Stage 3 gate passed, human signoff 2027-01-02
# ---
# Behavior contract for UC-0010 — Flag started work.
# 1:1 with docs/UC-0010.md scenarios S1–S5 (HLD-0003 §2).

Feature: Every started item is flagged on disk, so started-but-unfinished work is discoverable

  @UC-0010-S1 @happy
  Scenario: The worker's first action is the marker
    Given a worker agent starting an item the plan tree scoped
    When it begins the item
    Then its first recorded action is writing ".work/<plan-stem>/<item>.md" (HLD-0003 §2.2 D4)
    And the marker carries front-matter kind: work-marker, plan, item, started, its worker: label, plus a one-line summary (HLD-0003 §2.1 D3)
    And the item is flagged in progress with enough state to find and resume it (FR-3, AC-3)
    And the marker commits with the start increment, pathspec-only (HLD-0003 §2.1 D2)
    And no other work happens first — flag-first is the discipline that keeps the death-before-flag window as small as it can be (UC-0011 S4)

  @UC-0010-S2 @happy
  Scenario: Close: completion first, marker deleted, one commit
    Given the worker finished the item
    When it closes
    Then it records the completion in the plan tree's "## Work state" FIRST, then deletes its marker — both paths in one commit (HLD-0003 §2.2 D4)
    And the close order is deliberate: the plan tree stays the human completion record, and the marker was the machine-readable start/close record (HLD-0003 §3.4)
    And the adapter never writes either — declared-side artifacts stay adapter-untouched (HLD-0003 §4.1, §6.3 gloss)

  @UC-0010-S3 @edge
  Scenario: A truncated marker is OPEN, never lost
    Given the marker write dies mid-write, leaving a truncated or unparseable marker
    When stall detection or the status view reads it
    Then the marker is treated as OPEN (HLD-0003 §2.3, row 1)
    And the item is reported (UC-0011, UC-0013), never silently dropped
    And the fail direction serves FR-4: reported, never silently lost — a marker is disposable state, cheap to rewrite
    And an unparseable marker is never treated as "not started" — the rejected alternative under-reports and silently loses, violating FR-4

  @UC-0010-S4 @edge
  Scenario: A resume rewrites the marker fresh
    Given a stalled item whose owner chose to resume it (UC-0011 S1)
    When the resuming worker takes the item
    Then it rewrites the marker — fresh started, its own worker: label (HLD-0003 §2.2, resume row)
    And this supersedes the dead worker's claim rather than merging with it
    And one writer per marker still holds: the original worker's session is dead and writes nothing further

  @UC-0010-S5 @failure
  Scenario: The uncommitted residue: on disk, not in git
    Given the worker wrote its marker but died before the commit
    When detection or resume reads the repo
    Then the marker is on disk and not in git — disk is the live record, so the work is still flagged and findable (HLD-0003 §2.3, row 2)
    And the uncommitted marker is a lost increment by AGENTS §5 standards — stated, not smoothed
    And death BEFORE the first marker write is the protocol's one invisible failure: nothing on disk or in git catches it (UC-0011 S4)
