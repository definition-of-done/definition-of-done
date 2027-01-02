# ---
# id: SPEC-UC-0013
# uc: UC-0013
# req: REQ-0003
# status: Approved — Stage 3 gate passed, human signoff 2027-01-02
# ---
# Behavior contract for UC-0013 — View cross-worker status.
# 1:1 with docs/UC-0013.md scenarios S1–S4 (HLD-0003 §6, §8.2).

Feature: One read-only view shows every worker, its state, and every disagreement — humans adjudicate

  @UC-0013-S1 @happy
  Scenario: One view shows every worker and its item
    Given one or more background workers — running, suspect, stalled, or done
    When the owner views status ("dod status" skill)
    Then a single view shows each worker's state and its work item (AC-6, FR-6)
    And one row per worker carries label, plan + item id, state (the Running / Suspect / Stalled / Done vocabulary, HLD-0003 §3.1), marker path, and last observation + feed-freshness flag (§6.4)
    And the header shows target vs actual worker count (".work/<plan-stem>/target" × spawn records) and feed staleness (§6.4)
    And the join runs marker "worker:" label → spawn record → session id → feed observations (§6.2)
    And a Running item — marker open, session active — shows normal status only; it earns no report (§3.1)
    And Done reads marker absent AND "## Work state" completion present (§6.4) — produced and recorded, never "approved" (signoff stays human, REQ-0003 §4)

  @UC-0013-S2 @edge
  Scenario: A stale or empty feed degrades honestly, and says so
    Given the liveness feed is stale (no observation within the staleness window), empty, or missing
    When the view renders
    Then it reports "liveness unknown — feed stale (last observation <time>)" and never claims stalled on stale evidence (HLD-0003 §3.3)
    And with the feed down entirely it degrades to the declared side — open marker plus plan-recency heuristic — flagged "heuristic — liveness unconfirmed"
    And with no ".work/" at all it states "no started work flagged" (§8.2)
    And the polling-cadence and freshness-window assumptions are unverified (U8) — the view says so rather than guessing
    And degraded liveness never blocks resume (UC-0011 S3): resume reads artifacts, not the feed

  @UC-0013-S3 @failure
  Scenario: Disagreement is surfaced, never silently merged
    Given files and the feed disagree about one work item — a completion recorded beside an open marker (the stale-open marker), or a session the feed reports active with no declared work
    When the view renders
    Then it shows both sides per item with each value's source named (files or feed)
    And the stale-open marker is a disagreement row a human closes (§6.4, HLD-0003 §2.3 row 4)
    And an active session with no marker is an anomaly row, never merged into a work item (§6.2)
    And no smoothed state is ever produced (ruling 5)
    And the view's job is to make the disagreement visible, not to resolve it

  @UC-0013-S4 @edge
  Scenario: Attribution degrades when spawn ids are lost
    Given the spawner lost a child's session id (model-side enumeration undocumented — U5; session-id self-knowledge unverified — U12)
    When the join runs
    Then it falls back to a best-effort session attribution — the marker's open item plus the worker's start time — flagged "liveness unattributed — heuristic" (HLD-0003 §6.2)
    And the view never assumes the session list is complete: "GET /api/session" defaults to the newest 50 sessions
    And the join passes an explicit limit or anchors on markers and "parentID" links (§6.2, probe-verified)
    And the "worker:" label is the join key, never assumed to be a session id (U12)