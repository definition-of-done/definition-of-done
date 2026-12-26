# ---
# id: SPEC-UC-0006
# uc: UC-0006
# req: REQ-0001
# status: Approved — Stage 3 gate passed, human signoff 2026-12-26
# ---
# Behavior contract for UC-0006 — The gates don't care who wrote the code.
# Rewritten 1:1 from docs/UC-0006.md per owner ruling 2026-12-26 (the #29
# precedent); supersedes the b3cff26 draft contract.

# Context (docs/UC-0006.md): Sam, old-school engineer on a homegrown local
# stack, writes every line by hand — no agent workforce. He is the honesty
# check on the agnosticism claims (REQ-0001 §4, constraints 2–3): artifacts
# and gates are the product; agents are optional producers. Sam uses `dod
# init`, the artifact templates, and `dod check`/`dod trace` — the same pure
# gates every agent must pass.

# Out of scope (docs/UC-0006.md): agent roles Sam does not run (every role
# is opt-in; the substrate never requires one); IDE or editor integrations;
# tooling to help him write artifacts faster (templates and plain Markdown
# are the tool).

Feature: The gates don't care who wrote the code

  # S1 — hand-written code passes the same gates
  @UC-0006-S1 @happy
  Scenario: Hand-written artifacts pass the same gates as an agent's work
    Given fixture artifacts (REQ, UC, spec, and code) hand-authored with no agent anywhere
    When `dod check` runs the pipeline gates on them
    Then the spec parses
    And tests exist and pass
    And trace markers resolve
    And the result is exactly what an agent's change must pass
    And no gate finding or output assumes a model wrote any of it

  # S2 — the homegrown stack is a first-class harness
  # Rationale (docs/UC-0006.md, untestable literally): the pipeline behaves
  # identically to running under Claude Code or OpenCode, and no feature
  # requires a specific vendor's runtime. The testable core is contracted
  # below; the sentence is kept as rationale only.
  @UC-0006-S2 @happy
  Scenario: The CLI runs with no harness environment present
    Given `dod` wired into Sam's own local tooling (scripts, a terminal loop)
    When the tools exchange nothing but files and exit codes (ARCH-0001 §8)
    Then the pipeline's interface is files and exit codes only
    And the gate path contains no vendor-specific imports
    And the CLI runs with no harness environment present

  # S3 — it works with the network unplugged
  # Note (docs/UC-0006.md): only role work that needs a model is affected,
  # never verification. Role machinery that needs a model is deferred, so
  # this stays a note, not a THEN clause — contracts precede code.
  @UC-0006-S3 @edge
  Scenario: Every gate passes or fails on local files alone
    Given Sam's environment is air-gapped
    When he runs the full gate suite
    Then every gate passes or fails on local files alone
    And the gate path makes no network calls (ARCH-0001 §3)
    And the gate path imports no network module (socket, urllib, requests, httpx)
    And the full suite completes with no network access

  # S4 — hand-hacked code is caught like an agent orphan
  # Golden Rule (docs/UC-0006.md), process guidance for Sam: fix the
  # governing artifact first, regenerate, resubmit. Noted, not contracted —
  # the machinery below is live (code.trace-public / orphan checks).
  @UC-0006-S4 @failure
  Scenario: Untraceable hand-written code is flagged with no producer assumption
    Given Sam skips the artifact chain one late Friday and hacks code directly
    When `dod trace` runs
    Then his untraceable code is flagged
    And the report has the same form as an agent orphan's report — no human/agent distinction
