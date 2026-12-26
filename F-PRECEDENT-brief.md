# F-precedent — brief

**Subject.** The f-precedent convention: how unpinned implementation details
get decided, recorded, and reviewed. Context, worked examples, and
recommendations — including a recommended disposition for each item awaiting
human review (DD-0004 slice j).

Track: REQ-0001 (the term lives in the DD-0004 track; the ledger spans
REQ-0001/REQ-0002). Updated 2026-12-26. Canonical definition:
`docs/DD-0004.md` §8 ("unpinned, f-precedent: the implementer picks minimal
and records"). Sources: plan files cited per item.

## 1. Context

**The problem, stated plainly.** The DD pins *behavior*; it cannot pin every
*detail* — layout cosmetics, error wording, fixture mechanics, merge strategy.
Those gaps are where the implementer must decide, and they are genuine
choices, not boilerplate: two or more different answers all satisfy the
contract (example B: §1's "report the post-fix state" is silent on what
happens to the hook's crash-notes — emit pre+post and preserve both pass).
Boilerplate is forced and needs no decision; a gap is where discretion lives.

**The danger is silence, not location.** A decision landing in code is
*correct* — a cosmetic choice does not deserve a DD amendment, and pushing
one up is what cost slice h its gated-wait window (failure mode 2 below).
The failure is discretion absorbed **without a record**: an unrecorded pick
is invisible — a later reader cannot tell intentional from accidental, and
cannot overturn it deliberately. The convention therefore keeps the decision
at the code level (where it belongs) and makes it auditable instead.

**Two failure modes without a convention.**

1. *Silent absorption.* The implementer picks and records nothing. The pick
   becomes unauditable drift — indistinguishable from contract, impossible to
   overturn deliberately (AGENTS §1: assume nothing that is not written down).
2. *Block-everything review.* Every cosmetic gap goes to a human batch
   ruling. The G17–G19 batch (2026-12-22) shows what explicit ruling costs: a
   gated-wait window before slice h could dispatch. Right for behavioral
   questions; too heavy for a blank line.

**The convention** (human-ratified 2026-12-22, DD-0004 g/h batch): **pick
minimal, record verbatim, review at the slice report.**

| Step | Rule | Why |
|---|---|---|
| Pick minimal | Smallest option that satisfies the contract as written; no speculative generalization | Minimal is cheapest to overturn |
| Record verbatim | In the slice plan's Decision items / work state — the wording itself, not a summary | An overturn needs the exact artifact, not a paraphrase |
| Review at the slice report | The human sees every pick; approval closes, overturn amends | Review happens once, at a natural boundary |
| Overturn path | Amend the governing artifact first (Golden Rule), then contract → test → code regenerates | A pick never becomes contract by being ignored |

**Where the record lives.** The authoritative record is the slice plan's
Decision items + the slice report — durable artifacts that survive code
regeneration and get presented at a natural review boundary. The code's
"why" comment (AGENTS §7) is a supplementary cross-reference, NOT the
record: code is disposable (AGENTS §1), so a decision recorded only in a
comment dies with the next regeneration and is never reviewed.

**Scope boundary.** f-precedent applies only to genuinely unpinned *details*
of contracted behavior. Two exclusions:

- *Pinned detail* (Gherkin, committed test, golden, contract text) is
  contract — editing it to fit code is a gate failure (AGENTS §8), not a pick.
- A "detail" that is really a **product feature or selling point** — changes
  *what* the feature is or *why* it exists, not merely *how* a contracted
  feature behaves — is **intent, not a pick**. Intent is pinned upstream
  (REQ → UC → Gherkin → DD) before any code exists; finding it unpinned at
  implementation level is drift: stop, record, route back up the chain
  (Golden Rule). The test: does the decision change *how* a contracted
  feature works (→ f-precedent, recorded in the plan) or *what* the feature
  is / *why* it exists (→ back to intent; a code comment never substitutes)?

**How an item leaves the convention.** (a) Human approval at review →
recorded, closed. (b) Human pinning (a batch ruling like G17–G19) → the item
becomes contract text; the precedent evaporates. (c) Overturn → artifact
amended first, code regenerated from it.

**Origin.** The practice predates the name: DD-0005 slices d/f wording picks,
human ruling 2026-12-20 ("slice-f chosen wording must be flagged the same way
as slice d"). The term was fixed in the DD-0004 g-extension (2026-12-22: gap
notes 1–3 "→ slice-f precedent (h chooses minimally, records)"); the same
day's human batch confirmed notes 1–2 "stay f-precedent — h picks minimal,
records, human reviews at the slice report."

## 2. Examples

### Ledger — every recorded pick

| # | Pick | Recorded in | Status |
|---|------|-------------|--------|
| 1 | DD-0005 slices d+f: translation + next-step wordings for the five unpinned §6 schema-error categories (tests assert structurally: count + `path:line` + named key/value) | `DD-0005.plan` work state 2026-12-20; verbatim in `DD-0005f.plan` | Presented at DD-0005 closeout (signoff `1c3345c`); no objection on record |
| 2 | DD-0004 g gap notes 1–2: blank lines / separators between trees, empty-tail header, `unattached:` entry grammar (text-layout cosmetics) | `DD-0004g.plan` execution log; `DD-0004.plan` 2026-12-22 | Human dispositioned same day: stay f-precedent |
| 3 | DD-0004 h: minimal picks on gap notes 1–2 + the `cmd_pack` refusal next-step wording beyond the "pack audit lands with DD-0007" marker (unpinned per ruling #30) | `DD-0004h.plan` execution log + slice report | Landed; DD-0004 closed (Stage-5 signoff `3bd75f1`); no objection on record |
| 4 | **DD-0004 j D1 — preserve, not emit pre+post** | `DD-0004j.plan` Decision items (verbatim) | **Approved (human, 2026-12-26)** |
| 5 | **DD-0004 j D2 — snapshot-length merge** | `DD-0004j.plan` Decision items (verbatim) | **Approved (human, 2026-12-26)** |
| 6 | **DD-0004 j fixture mechanism — `chmod 0o444`** | `DD-0004j.plan` execution log (pre-picked at planning) | **Approved (human, 2026-12-26)** |

### Example A — cosmetic layout (closed; DD-0004 g → h)

**Gap.** The g-extension found three unpinned details in the text-trace
layout: blank lines / separators between trees, the empty-tail header, and
the `unattached:` entry grammar. Nothing pinned them; the committed tests
asserted structure only.

**Minimal handling.** The g reds assert structural subsequences (header +
id-substring assertions), not exact bytes — the smallest assertion surface
that does not over-pin. h's layout picks then landed as recorded picks:
verbatim in the `DD-0004h.plan` execution log and presented in the slice
report. DD-0004 closed (`3bd75f1`) with no objection on record.

**Why it fits the convention.** A blank line is not behavior. Blocking a
batch ruling on it would have cost more than the risk it carried; absorbing
it silently would have made it unauditable. Pick, record, review — done.

### Example B — report shape under `--fix` (LIVE; D1)

**Gap.** §1 says `--fix` "re-runs the full suite after applying fixes and
reports the post-fix state." The hook (`apply_fixes`) appends crash-note
findings in place when a repair cannot be applied — but a bare rebind
(`results = run_all(ctx)`) returns a FRESH list and drops them. The human
hand-off (DD-0003 §10 item 1, ratified 2026-12-25) required the call site to
preserve them, and left "emit pre+post or preserve" open. That openness is
the unpinned detail; the choice is f-precedent.

**The two shapes:**

*Emit pre+post (rejected).* stdout reports findings twice — pre-fix FAIL
blocks, then the post-fix PASS line; `--json` needs a wrapper or a second
array. Changes §3's report shape, goldens, and JSON schema for cosmetics.

*Preserve (chosen).* One post-fix report; the crash-notes ride it as
same-id adjacent blocks under the stable `(stage, check_id)` sort.
Illustrative output (exact wording belongs to fixes.py's and test_fixes.py's
pins, not to this brief):

```text
.dod/docs/index.md: FAIL [dod.index.drift] ...: index table differs from the trace graph — re-run with --fix to rewrite it
.dod/docs/index.md: FAIL [dod.index.drift] ...: --fix could not repair ...: PermissionError(13, 'Permission denied')
19 checks, 2 findings (1 fixable) -> FAIL
```

Exit 1 — the surviving finding and the reason the repair did not happen are
both visible; §3's shape is untouched. Pinned by the committed test:
`count("[dod.index.drift]") == 2` + `"Permission" in captured.out`.

### Example C — snapshot merge (LIVE; D2) + fixture mechanics

**Gap.** Under the pinned signature `apply_fixes(ctx, results) -> None`, how
does the caller see what the hook appended? The signature is contract
(verbatim mirror pin, 2026-12-22 ruling) — changing it or the hook is not on
the table. The merge strategy is unpinned: f-precedent.

**The landed wiring** (`src/dod/cli.py`, j3):

```python
results = run_all(ctx)
if args.fix:
    n_pre = len(results)
    apply_fixes(ctx, results)
    hook_errors = results[n_pre:]   # exactly what the hook appended
    results = run_all(ctx)
    results = results + hook_errors # preserved across the rebind
```

**Why minimal.** The hook's documented contract is in-place append-to-end of
the caller's list ("the in-place append to the passed list is the caller's
only window"); its internal snapshot pins the work set, so appended results
never re-enter dispatch. `n_pre` slices exactly the tail by construction —
no hook-side change (fixes.py is DD-0003-owned, read-only here), no identity
diffing, no signature change.

**Fixture mechanics (test-only pick, same slice).** `Path.chmod(0o444)` on
the index file, step by step: the drift check reads the file (finding
fires) → `sync_index`'s in-place write raises PermissionError → the hook
catches the OSError and appends the crash-note → the mode is restored in a
finally-block. Real filesystem, no mocking (STD-0001). Non-root reliance is
noted in the test banner (the suite runs as `dj`; no CI exists). Rejected
alternative: test_fixes' directory-occupancy trick is root-safe but breaks
the pre-fix drift finding at CLI level — the directory makes `index_state`
non-ok, so the drift check skips.

## 3. Recommendations

| # | Item | Recommendation | Rationale |
|---|------|----------------|-----------|
| R1 | D1 — preserve, not emit pre+post | **Approved (human, 2026-12-26)** | Satisfies the ratified hand-off requirement (crash-notes survive the rebind); §3's shape / goldens / JSON schema stay intact; minimal diff; the rejected alternative is recorded |
| R2 | D2 — snapshot-length merge | **Approved (human, 2026-12-26)** | The only window under the pinned `-> None` signature; exact by construction; no hook-side change |
| R3 | `chmod 0o444` fixture mechanism | **Approved (human, 2026-12-26)** | Real FS per STD-0001 (no mocking); non-root reliance documented; the root-safe alternative breaks the pre-fix finding at CLI level |
| R4 | Disposition recording | **Done (2026-12-26)** — recorded in `DD-0004j.plan` execution log + ledger rows 4–6 flipped to closed | No code change needed — the picks were implemented and gated at slice-j close (suite 545/0 at the time; ruff + mypy --strict clean) |
| R5 | Optional contract pin | **Leave as precedent (human, 2026-12-26)** — same-id adjacent-block rendering stays a recorded pick, test-pinned by count only; no contract amendment, no rendering-test pin | The convention deliberately left the rendering unpinned; adjacency is a robust consequence of the stable (stage, check_id) sort + the crash-note's id reuse, and the user-visible guarantee (crash-note visible, exit 1) is already pinned |

**The ask.** For each live item (rows 4–6): approve (R1–R3) or overturn.
On overturn: record it in `DD-0004j.plan`, amend `docs/DD-0004.md` §1/§8
first, then regenerate contract → test → code with the usual gates
(`pytest -o addopts= -q`, `scripts/check_specs.py`, ruff + mypy --strict on
changed files). Per AGENTS §5: the fix goes into the artifact that allowed
it — never argued around, never absorbed silently.

**Process recommendation (forward-looking).** Keep the ledger in this single
file; present live items verbatim at each slice report (as slice j did); a
human pinning moves an item out of the convention and into contract text.