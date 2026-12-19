# Trace: UC-0004
"""Collateral entry schema validation — DD-0005 §3, §4.

Why the import direction: schema imports the data shapes from
``dod.collateral`` (``Entry``, ``CollateralError``) and ``collateral``
never imports schema — one direction, no circularity (DD-0005 §4); the
loader composes both inside ``collateral.py``'s ``load_collateral``
(slice DD-0005h).

Why collect, not raise: collateral is authored in packs, so an author
fixing a directory of entries wants the full error list in one run, not
one error per invocation (DD-0005 §4; HLD-0002 §8.1). Every rule below
appends its ``CollateralError`` and moves on; the only failure modes left
are programming bugs, which the CLI crash path handles (HLD-0001 §9.1) —
nothing here raises for content, nothing calls ``sys.exit``.

Why deterministic output: errors come out in entry order and every map
used is an insertion-ordered dict — no set iteration leaks into results
(HLD-0002 §8.5; HLD-0001 §9.2). Identical input always yields an
identical list.

Unpinned-wording discipline (slice-d precedent): §6 pins only SOME error
texts verbatim. The categories it does not pin (missing ``id``/``kind``/
``tags``, tags without a ``REQ-`` member, non-boolean ``verified``,
empty/whitespace-only ``claim``, bad ``date``/``supersedes``, evidence
format) follow §6's 3-bit template with implementer-chosen wording;
every choice is flagged for human review in ``DD-0005f.plan`` work
state. Any wording change flows doc → test → code, never the reverse.
"""

from __future__ import annotations

import re

from dod.collateral import CollateralError, Entry

__all__ = ["validate"]


# Trace: DD-0005 §3
# Why this table: its source is DD-0005 §3's schema table — the
# human-approved contract. The order is the §3 row order, which is also
# the order §6's pinned unknown-key message renders the allowed set; one
# table feeds both the check and the message, so they cannot drift apart.
_ALLOWED_KEYS = (
    "id",
    "kind",
    "claim",
    "tags",
    "evidence",
    "verified",
    "date",
    "supersedes",
)

# Why this table: §3's kind enum row — the complete allowed set, in the
# order §6's pinned bad-kind message renders it.
_VALID_KINDS = (
    "selling-point",
    "pro",
    "con",
    "caveat",
    "competitive",
    "demo",
)

# Why a constant + dict pair: §3's four bold rows are the required keys;
# §6 pins one template for all of them ("Missing required key") but only
# the 'claim' next step verbatim. The other three steps are
# implementer-chosen wording following §6's shape (flagged for human
# review in DD-0005f.plan work state) — kept in one table so the choice
# is auditable in a single place.
_REQUIRED_KEYS = ("id", "kind", "claim", "tags")
_MISSING_KEY_STEPS = {
    "id": "add 'id: COL-NNNN'",
    "kind": "add 'kind: <one of selling-point, pro, con, caveat, competitive, demo>'",
    "claim": "add 'claim: <one sentence>'",
    "tags": "add 'tags: [REQ-NNNN, ...]'",
}

# Trace: DD-0005 §3
# Why these patterns: the exact grammars §3 pins — COL-\d{4} for id and
# supersedes, the G8 tag-member grammar (REQ-\d{4}, UC-\d{4}, or feature
# slug), and the ISO date shape YYYY-MM-DD. fullmatch anchors both ends,
# so near-misses like "COL-0001x" are rejected, not silently accepted.
# The patterns are the doc's, character for character — nothing broader,
# nothing narrower.
_ID_RE = re.compile(r"COL-\d{4}")
_REQ_RE = re.compile(r"REQ-\d{4}")
_UC_RE = re.compile(r"UC-\d{4}")
_SLUG_RE = re.compile(r"[a-z][a-z0-9-]*")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


# Trace: DD-0005 §6
def _malformed(loc: str, number: int, reason: str, step: str) -> CollateralError:
    """Build one §6 message: the 3-bit standard in a single place.

    Why one builder: every §6 row shares the pinned shape
    ``"{loc}: entry {n} is malformed ({reason}) — {step}"`` (HLD-0001
    §9.3 — problem, where+why, next step). Building every message here
    keeps the template in one auditable place so no row can drift from
    it; callers supply only the reason and the next step. ``loc`` is
    carried on the error too, because every message must point at the
    entry (HLD-0002 §8).
    """
    return CollateralError(
        f"{loc}: entry {number} is malformed ({reason}) — {step}", loc
    )


# Trace: DD-0005 §3
def _scalar(
    entry: Entry, number: int, errors: list[CollateralError], key: str
) -> str | None:
    """Return the entry's value for ``key`` when it is a scalar string.

    Why: §3 gives every scalar field a scalar rule, so a flow or block
    list written for one (e.g. ``id: [COL-0001]``) is a content
    violation — collected as an error here, never raised, and the caller
    skips that field's format checks when this returns None.
    """
    value = entry.fields[key]
    if not isinstance(value, str):
        errors.append(
            _malformed(
                entry.loc(),
                number,
                f"{key} must be a single value, not a list",
                f"write '{key}' as one 'key: value' line",
            )
        )
        return None
    return value


# Trace: DD-0005 §3
def _check_entry(
    entry: Entry,
    number: int,
    errors: list[CollateralError],
    seen_ids: dict[str, str],
) -> None:
    """Run every §3 rule on one entry; collect violations, never raise.

    Why this order: missing keys and unknown keys first (the structural
    rules), then each field's rule in §3 row order — a human reading the
    errors meets them in the schema's own order (determinism,
    HLD-0002 §8.5). The id uniqueness check runs inline with the id rule
    so both id errors stay adjacent; ``seen_ids`` is shared across the
    whole run because §3 makes uniqueness cross-file.
    """
    fields = entry.fields
    loc = entry.loc()

    # §3's bold rows — one error per missing key, row order, §6's pinned
    # template with the per-key next step from _MISSING_KEY_STEPS.
    for key in _REQUIRED_KEYS:
        if key not in fields:
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"missing required key '{key}'",
                    _MISSING_KEY_STEPS[key],
                )
            )

    # Unknown keys — §3: "unknown keys are errors"; the rule exists for
    # the misspelling failure §3 names ("a misspelled 'verfied' silently
    # downgrading a verified claim"). Iterating ``fields`` reports them
    # in the parser's line order (insertion-ordered dict — determinism).
    for key in fields:
        if key not in _ALLOWED_KEYS:
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"unknown key '{key}' "
                    f"(allowed: {', '.join(_ALLOWED_KEYS)})",
                    "remove the key or fix its spelling",
                )
            )

    # id — §3: COL-\d{4}, unique across all collateral files. Format
    # first; only a format-valid id enters the uniqueness map (a
    # malformed id is already reported by its own rule, and recording it
    # would pair later entries against a defect instead of a real id).
    if "id" in fields:
        id_value = _scalar(entry, number, errors, "id")
        if id_value is not None:
            if not _ID_RE.fullmatch(id_value):
                errors.append(
                    _malformed(
                        loc,
                        number,
                        f"id '{id_value}' does not match COL-NNNN",
                        "write the full 4-digit id, e.g. COL-0007",
                    )
                )
            elif id_value in seen_ids:
                # §6: the error sits at the SECOND occurrence and names
                # the first file:line — the first entry stays clean.
                errors.append(
                    _malformed(
                        loc,
                        number,
                        f"id '{id_value}' already defined at "
                        f"{seen_ids[id_value]}",
                        "give the second entry an unused COL-NNNN id",
                    )
                )
            else:
                seen_ids[id_value] = loc

    # kind — §3 enum: exact match (case and hyphenation matter).
    if "kind" in fields:
        kind = _scalar(entry, number, errors, "kind")
        if kind is not None and kind not in _VALID_KINDS:
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"kind '{kind}' is not one of {', '.join(_VALID_KINDS)}",
                    "fix the kind",
                )
            )

    # claim — §3: non-empty string; whitespace-only is empty in
    # substance, so it is collected too. ("One sentence, no marketing
    # fog" is review-gated, not code-gated — §3 — so nothing here
    # judges wording.)
    if "claim" in fields:
        claim = _scalar(entry, number, errors, "claim")
        if claim is not None and not claim.strip():
            errors.append(
                _malformed(
                    loc,
                    number,
                    "claim is empty or whitespace-only",
                    "replace it with the one-sentence claim",
                )
            )

    # tags — §3: a list with ≥1 REQ-\d{4} member; UC/feature ids are
    # optional extras; every member matches the G8 grammar. Member-
    # grammar errors come first, in list order; the missing-REQ rule
    # follows so the two rule kinds never interleave.
    if "tags" in fields:
        tags = entry.fields["tags"]
        if not isinstance(tags, list):
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"tags must be a list, got '{tags}'",
                    "write the tags as a flow list, e.g. tags: [REQ-0001]",
                )
            )
        else:
            for member in tags:
                if not (
                    _REQ_RE.fullmatch(member)
                    or _UC_RE.fullmatch(member)
                    or _SLUG_RE.fullmatch(member)
                ):
                    errors.append(
                        _malformed(
                            loc,
                            number,
                            f"tags value '{member}' does not match "
                            "REQ-NNNN, UC-NNNN, or feature-slug",
                            "write the full artifact id, e.g. UC-0001",
                        )
                    )
            if not any(_REQ_RE.fullmatch(member) for member in tags):
                errors.append(
                    _malformed(
                        loc,
                        number,
                        f"tags [{', '.join(tags)}] has no REQ-NNNN member",
                        "add at least one REQ-NNNN tag, e.g. REQ-0001",
                    )
                )

    # evidence — §3: repo-relative path, optionally #anchor. Shape-only:
    # whether the path resolves is DD-0006's dod.collateral.evidence
    # check (§3; HLD-0002 §4), never this check's business.
    if "evidence" in fields:
        evidence = _scalar(entry, number, errors, "evidence")
        if evidence is not None and not evidence.split("#", 1)[0].strip():
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"evidence '{evidence}' is not a repo-relative path",
                    "write the path to the committed report or log, "
                    "optionally with #anchor",
                )
            )

    # verified — §3: only the strings "true"/"false" (the parser keeps
    # scalars as strings, no coercion). Anything else is collected, never
    # coerced: a silently coerced "yes" would trust a claim nobody
    # verified.
    if "verified" in fields:
        verified = _scalar(entry, number, errors, "verified")
        if verified is not None and verified not in ("true", "false"):
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"verified '{verified}' is not 'true' or 'false'",
                    "write verified: true or verified: false — or remove "
                    "the field (it defaults to false)",
                )
            )

    # Honesty rule (FR-2, §3): verified: true requires evidence present
    # and non-empty — presence only; resolution is DD-0006's. It runs
    # after the verified and evidence rules so an invalid verified value
    # or a malformed evidence path is reported by its own rule first; an
    # entry can therefore carry both this error and an evidence error
    # when the evidence is empty (two rules, two violations — §4
    # collects every violation).
    if fields.get("verified") == "true":
        evidence_value = fields.get("evidence")
        if evidence_value is None or evidence_value == "":
            errors.append(
                _malformed(
                    loc,
                    number,
                    "verified: true requires evidence",
                    "add an evidence path or set verified: false",
                )
            )

    # date — §3: ISO YYYY-MM-DD. Shape check only: the pattern §3 pins
    # is the rule; validity beyond the pattern (calendar checks) is not
    # pinned and is not invented here.
    if "date" in fields:
        date = _scalar(entry, number, errors, "date")
        if date is not None and not _DATE_RE.fullmatch(date):
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"date '{date}' is not an ISO date YYYY-MM-DD",
                    "write the date as YYYY-MM-DD, e.g. 2026-11-07",
                )
            )

    # supersedes — §3: COL-\d{4} or absent; §6: "same shape" as the id
    # rule. Whether the target id exists is not this check's business
    # (corrections are append-only; nothing polices history, §3).
    if "supersedes" in fields:
        supersedes = _scalar(entry, number, errors, "supersedes")
        if supersedes is not None and not _ID_RE.fullmatch(supersedes):
            errors.append(
                _malformed(
                    loc,
                    number,
                    f"supersedes '{supersedes}' does not match COL-NNNN",
                    "write the full 4-digit id, e.g. COL-0007",
                )
            )


# Trace: DD-0005 §3, §4
def validate(entries: list[Entry]) -> list[CollateralError]:
    """Schema (DD-0005 §3) + cross-entry id uniqueness; ALL errors.

    Returns every violation in entry order and never stops at the first
    (DD-0005 §4; HLD-0002 §8.1) — collateral is authored in packs, so an
    author fixing a directory of entries wants the full list in one run,
    not one error per invocation. Determinism: entry order in, entry
    order out; insertion-ordered maps only, no wall-clock, no set
    iteration in results (HLD-0002 §8.5). Identical input always yields
    an identical list.
    """
    errors: list[CollateralError] = []
    # Why this map: §3 — ids are unique "across all collateral files",
    # so the map must live across the whole run, not per entry or file.
    # It records id → the first occurrence's 'path:line', which is what
    # §6's duplicate row names at the second occurrence. A plain dict
    # (insertion order) — no set iteration leaks into results.
    seen_ids: dict[str, str] = {}
    for number, entry in enumerate(entries, start=1):
        _check_entry(entry, number, errors, seen_ids)
    return errors
