# Brief template (PR-7)

Implements REQ-0001 §4 PR-7 (owner ruling 2026-12-29). How to write any human-facing
question, decision brief, signoff request, or check-in. The reader may have read none
of the artifacts you cite. If they must open another file to understand a sentence,
rewrite the sentence.

## The five parts

| Part | Purpose |
| --- | --- |
| **Subject** | One sentence: what decision or action is being asked for. |
| **Context** | What is pending, why it exists, and what happens if it waits. Explain every referenced task, artifact, or ID in one plain sentence at the point of mention. |
| **Examples** | A human-readable example — a sample output, a filled-in row, a before/after — so the reader can see what they are approving. |
| **Recommendation** | The agent's preferred option and why, with the alternatives named and why they were rejected. |
| **The ask** | The exact action the human takes: approve, overturn, choose, or sign off. |

## Interactive questions (question tool)

The pinned question widget is small and does not scroll — anything that does not
fit is invisible. An interactive question uses the same three parts as a brief,
split across two surfaces:

1. Write the explanation into the session text FIRST: subject, context, example,
   recommendation. It scrolls and can be re-read.
2. Ask with short options only: a one-line question, labels of 1–5 words,
   descriptions of at most two sentences each.
3. Make "Repeat the explanation" the first option, e.g. label
   `Repeat the explanation` with description "Agent writes the full context and
   example into the session text so you can read it here, or switch sessions."
   Option-only surfaces (the opencode Telegram plugin) need this to be usable.

## Rules

1. Self-contained: no bare commit hashes, section numbers, check IDs, or file paths
   without a one-sentence explanation. Pointers are a bonus, never a substitute.
2. Conversational: short sentences, plain words, no hedging. Jargon only when defined
   on first use.
3. One page maximum. Tables and checklists over prose.
4. Warnings and errors are not briefs: they follow the message standard — what
   happened, where and why, what to do next — which the `dod` tool's CLI messages
   already follow (HLD-0001 §9.3 defines that standard for tool output; it does not
   govern agent-to-human questions).
5. Record the ruling afterward in the governing artifact with date + source
   ("human ruling YYYY-MM-DD").

## Precedent

`F-PRECEDENT-brief.md` at the repo root is the worked example of this structure
(Subject → Context → Examples → Recommendations → The ask).