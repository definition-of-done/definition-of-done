# ---
# id: SPEC-UC-0011
# uc: UC-0011
# req: REQ-0003
# status: Approved — Stage 3 gate passed, human signoff 2027-01-02
# ---
# Behavior contract for UC-0011 — Resume interrupted work.
# 1:1 with docs/UC-0011.md scenarios S1–S6 (HLD-0003 §3, §8.2).

Feature: Stalled work is reported with its evidence and resumed by the owner — detection decides nothing

  @UC-0011-S1 @happy
  Scenario: A stalled item is reported and resumed
    Given an item carries an open started-marker and its worker session is dead (open marker × dead session — HLD-0003 §3.2)
    When the owner runs the "dod continue" skill
    Then the skill presents the item as stalled (FR-4, AC-4) with both sides' evidence — the open marker (declared side) and the last observations (observed side)
    And on the owner's resume the item continues from its saved plan state, reading artifacts and never chat logs (AC-1, FR-1)
    And detection never auto-resumed — the owner runs the resume (HLD-0003 §3.2)
    And the resuming worker rewrites the marker fresh (HLD-0003 §2.2; UC-0010 S4), and the item is resume-eligible per AC-4 → AC-1

  @UC-0011-S2 @edge
  Scenario: Suspect is a review tier, and slow is not a fault
    Given an open marker whose session is idle beyond the inactivity threshold — not dead
    When the stall test runs
    Then the item is reported Suspect — "idle, no completion — review" (HLD-0003 §3.1) — and a human decides
    And detection never auto-resumes suspect items
    And a busy session holding an open marker is Running: normal status only, no stall report — slow is not a fault (§3.1)
    And the threshold value is a parameter the design owns, unvalidated, and is reported as such

  @UC-0011-S3 @edge
  Scenario Outline: A stale or down feed degrades honestly, and says so
    Given the liveness feed is <feed condition>
    When the stall test runs
    Then the skill degrades honestly, and says so (HLD-0003 §3.3)
    And <degradation>
    And the report never claims stalled on stale evidence
    And the polling-cadence and freshness-window assumptions are unverified (U8) — the report says so rather than guessing
    And degraded liveness never blocks resume: resume reads artifacts, not the feed

    Examples:
      | feed condition | degradation |
      | stale — no observation within the staleness window | reports "liveness unknown — feed stale (last observation <time>)" |
      | unavailable entirely (feed down) | falls back to the declared side — open marker plus plan-recency heuristic — flagged "heuristic — liveness unconfirmed" |

  @UC-0011-S4 @failure
  Scenario: Death before the first marker write is invisible
    Given a worker dies before writing its first marker (HLD-0003 §2.3, row 3)
    When stall detection runs
    Then nothing is reported — there is no open marker, no plan-tree entry, no git record: invisible
    And this is the protocol's one failure the flag cannot catch
    And the window is minimized by flag-first (UC-0010 S1) and stated here, not smoothed
    And detection reports what the declared side records — it does not invent work to report

  @UC-0011-S5 @edge
  Scenario: Several stalled items: the list, and the owner picks
    Given two or more items carry open markers whose sessions are dead
    When the owner runs "dod continue"
    Then the skill lists every stalled item with its evidence
    And the owner picks which to resume
    And the others stay open and flagged for the next resume (HLD-0003 §8.2 — detection decides nothing)

  @UC-0011-S6 @edge
  Scenario: No open markers: "nothing to resume", stated
    Given no open marker exists
    When the owner runs "dod continue"
    Then the skill states "nothing to resume" plainly and stops
    And it never invents work — the plan tree decides (REQ-0003 §4; HLD-0003 §8.2)