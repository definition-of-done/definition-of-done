# AGENTS.md — harness instructions for this project

You are working in a project governed by the dod operating contract. This file
tells you where the contract lives and what you must do; it is not the
contract itself.

## Obey the contract

- The operating contract is `dod/MANIFESTO.md`. Read it before starting work
  and obey it on every task: document-driven specification, deterministic
  gates, never prompt-to-code.
- Any change re-enters the pipeline at the artifact that governs it — specs
  first, code last. Editing code to make a test pass without touching the
  spec that produced it is a contract violation, not a shortcut.

## Run the deterministic checks

- The project's gates run through the `dod` CLI: `dod check` runs the check
  suite; `dod trace` prints the trace forest. Run them after every increment
  and before declaring anything done.
- A failing gate is fixed by correcting the governing artifact and
  regenerating — never by weakening the spec, the test, or the check.

## Use the shipped templates

- `dod/templates/BRIEF.md` is the template for every human-facing brief,
  question, or signoff request: subject, context, example, recommendation,
  the ask. Write it for a reader who has read nothing else.

## Keep dod current — human-confirmed only

- `dod version` reports the installed version and, when a newer published
  version exists, an availability line.
- When you see that availability line, surface it to the human: ask "a new
  version is available, do you want to update now?" Proceed **only** on
  explicit human confirmation. On confirmation, the human (or you) runs
  `pip install -U definition-of-done`, then `dod install` at the project
  root.
- On decline: change nothing. The availability line will re-appear on the
  next run; never nag in a loop.

The full command surface is closed: `dod check`, `dod trace`, `dod init`,
`dod pack`, `dod version`, `dod install`. Do not invent other commands.