# F-precedent — brief

Track: REQ-0001 (term lives in the DD-0004 track; the ledger spans REQ-0001/REQ-0002).
Written 2026-12-26 as a review aid for the slice-j f-precedent picks. Canonical
definition: `docs/DD-0004.md` §8 ("unpinned, f-precedent: the implementer picks
minimal and records"). Sources: plan files cited per item.

## The convention

When an implementation detail is pinned by nothing — no locked Gherkin, no
committed test, no golden, no contract text — the implementer does not silently
absorb it. Human-ratified 2026-12-22 (DD-0004 g/h batch): **pick minimal, record
verbatim, review at the slice report.**

1. **Pick minimal.** The smallest option that satisfies the contract as written;
   no speculative generalization.
2. **Record verbatim.** In the slice plan's Decision items or work-state entry —
   the wording itself, not a summary of it.
3. **Review at the slice report.** The human sees every pick. An overturn amends
   the governing artifact first (Golden Rule), then contract → test → code
   regenerates. A pick is never argued into acceptance.
4. **Ruling moves an item out.** A human batch ruling that pins an item (G17–G19,
   2026-12-22) converts it from precedent into contract text.

**Scope boundary:** f-precedent applies only to genuinely unpinned detail.
Behavior pinned anywhere is contract, not precedent — editing it to fit code is
a gate failure (AGENTS §8), not a pick.

**Origin:** the practice predates the name — DD-0005 slices d/f wording picks,
human ruling 2026-12-20 ("slice-f chosen wording must be flagged the same way as
slice d"). The term was fixed in the DD-0004 g-extension (2026-12-22: gap notes
1–3 "→ slice-f precedent (h chooses minimally, records)"); the same day's human
batch confirmed notes 1–2 "stay f-precedent — h picks minimal, records, human
reviews at the slice report."

## Ledger

| # | Pick | Recorded in | Status |
|---|------|-------------|--------|
| 1 | DD-0005 slices d+f: translation + next-step wordings for the five unpinned §6 schema-error categories (tests assert structurally: count + `path:line` + named key/value) | `DD-0005.plan` work state 2026-12-20; verbatim in `DD-0005f.plan` | Presented at DD-0005 closeout (signoff `1c3345c`); no objection on record |
| 2 | DD-0004 g gap notes 1–2: blank lines / separators between trees, empty-tail header, `unattached:` entry grammar (text-layout cosmetics) | `DD-0004g.plan` execution log; `DD-0004.plan` 2026-12-22 | Human dispositioned same day: stay f-precedent |
| 3 | DD-0004 h: minimal picks on gap notes 1–2 + the `cmd_pack` refusal next-step wording beyond the "pack audit lands with DD-0007" marker (unpinned per ruling #30) | `DD-0004h.plan` execution log + slice report | Landed; DD-0004 closed (Stage-5 signoff `3bd75f1`); no objection on record |
| 4 | **DD-0004 j D1 — preserve, not emit pre+post** | `DD-0004j.plan` Decision items (verbatim) | **Awaiting human review** |
| 5 | **DD-0004 j D2 — snapshot-length merge** | `DD-0004j.plan` Decision items (verbatim) | **Awaiting human review** |
| 6 | **DD-0004 j fixture mechanism — `chmod 0o444`** | `DD-0004j.plan` execution log (pre-picked at planning) | **Awaiting human review** |

## The live items — verbatim (slice j, `DD-0004j.plan` §Decision items)

- **D1 — preserve, not emit pre+post.** The human recorded both as acceptable
  ("emit pre+post or preserve"). Preserve chosen: minimal — §3's report shape,
  goldens, and JSON schema stay intact; §1's stated purpose ("reports the
  post-fix state (so the user sees what remains)") is a single post-fix report;
  a second pre-fix report would change the stdout shape and complicate `--json`.
  The preserved crash-notes ride the post-fix report as same-id adjacent blocks
  (the sort pass groups by `(stage, check_id)`, stable — two entries with one
  id render as separate blocks; JSON `checks` is a per-result array).
- **D2 — snapshot-length mechanism.** `n_pre = len(results)` before the hook;
  `hook_errors = results[n_pre:]` after. Rationale: the hook's documented
  contract is in-place append-to-end of the caller's list (fixes.py: "the
  in-place append to the passed list is the caller's only window"; its internal
  `list(results)` snapshot pins the work set, so appended results never
  re-enter dispatch). No hook-side change, no identity diffing.
- **Fixture mechanism (test-only).** `Path.chmod(0o444)` on the index file —
  the drift check reads it (finding fires), `sync_index`'s in-place write
  raises PermissionError → the hook appends the crash-note; mode restored in a
  finally-block. Non-root reliance noted in the test banner (suite runs as
  `dj`; no CI exists). Rejected alternative: test_fixes' directory-occupancy
  trick is root-safe but breaks the pre-fix drift finding at CLI level.

## If an item is overturned

1. Record the overturn in the slice plan / work state.
2. Amend the governing artifact first — for D1/D2 that is `docs/DD-0004.md`
   (§1 amendment + §8 G20 entry).
3. Regenerate contract → test → code; gates as usual (`pytest -o addopts= -q`,
   `scripts/check_specs.py`, ruff + mypy --strict on changed files).

Per AGENTS §5: the fix goes into the artifact that allowed it — never argued
around, never absorbed silently.