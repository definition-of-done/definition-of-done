# Trace: UC-0004
r"""Red tests for collateral schema validation — DD-0005 §3 (schema), §4
(validation API), §6 (error rows).

Why: these tests are the executable form of the amended DD-0005 contract:
the §3 field table (required keys, ``kind`` enum, ``COL-\d{4}`` ids with
cross-file uniqueness, ``tags`` grammar per G8, the FR-2 honesty rule,
optional-field formats), the §4 collecting API (``validate`` returns ALL
errors, never stops at the first — HLD-0002 §8.1), and the §6 error rows
rendered verbatim (HLD-0001 §9.3 3-bit standard). Written before the
implementation (tests-first, AGENTS.md §5): the stub body in
``src/dod/collateral_schema.py`` makes every behavioural test red with
``NotImplementedError("DD-0005f: validate (DD-0005 §4)")`` — never a
collection error (DD-0002b lesson). Data-shape tests on the real
``Entry``/``CollateralError`` classes are green by design (DD-0002
precedent: data pinned as real, behaviour stubbed).

Message discipline (DD-0005e plan, "nothing invented"): texts pinned
verbatim in §6 are asserted character-for-character; rows whose template
is pinned but whose concrete value varies reuse that template verbatim
(the rows pin "error naming the value and the allowed set"). Behaviours
the §3 rules mandate but §6 gives no row for (tags with no ``REQ-``
member, non-boolean ``verified``, whitespace-only ``claim``, bad
``date``/``supersedes`` beyond the "same shape" note) are pinned at the
level the doc pins them — exact error count, ``path:line`` loc, and the
offending key/value named — never with invented wording. Those gaps are
recorded in ``DD-0005e.plan`` work state for human review; any wording
change flows doc → test → code.

Anchor: UC-0004 (the entry format serves capture; compilation is
UC-0005/DD-0007 — DD-0005.plan). Fixtures build ``Entry`` objects
DIRECTLY — the real frozen dataclass from slice b — so these tests have
no parser coupling and need no ``tmp_path`` (STD-0001 §7; the loader's
``tmp_path`` goldens land with DD-0005g).
"""

from __future__ import annotations

import pytest

from dod.collateral import CollateralError, Entry
from dod.collateral_schema import validate

# Why this path: every DD-0005 §6 message example is rendered against
# ``docs/collateral/trace-graph.md``, so the fixtures below are laid out
# to reproduce the pinned texts at their exact geometry (HLD-0001 §9.3:
# the pinned texts render verbatim).
PATH = "docs/collateral/trace-graph.md"

# Why verbatim: copied character-for-character from the DD-0005 §6 table
# (the contract). The full-pinned examples carry a specific value and
# line; the parameterised constants below reuse the SAME pinned template
# with only the offending value substituted — the row pins "error naming
# the value", so the value is the only degree of freedom.
MISSING_CLAIM_12 = (
    "docs/collateral/trace-graph.md:12: entry 1 is malformed "
    "(missing required key 'claim') — add 'claim: <one sentence>'"
)
UNKNOWN_KEY_15 = (
    "docs/collateral/trace-graph.md:15: entry 1 is malformed "
    "(unknown key 'owner' (allowed: id, kind, claim, tags, evidence, "
    "verified, date, supersedes)) — remove the key or fix its spelling"
)
DUPLICATE_ID_30 = (
    "docs/collateral/trace-graph.md:30: entry 2 is malformed "
    "(id 'COL-0007' already defined at docs/collateral/trace-graph.md:12) "
    "— give the second entry an unused COL-NNNN id"
)
BAD_TAGS_MEMBER_14 = (
    "docs/collateral/trace-graph.md:14: entry 1 is malformed "
    "(tags value '{value}' does not match REQ-NNNN, UC-NNNN, or "
    "feature-slug) — write the full artifact id, e.g. UC-0001"
)
BAD_KIND_13 = (
    "docs/collateral/trace-graph.md:13: entry 1 is malformed "
    "(kind '{value}' is not one of selling-point, pro, con, caveat, "
    "competitive, demo) — fix the kind"
)
VERIFIED_NO_EVIDENCE_12 = (
    "docs/collateral/trace-graph.md:12: entry 1 is malformed "
    "(verified: true requires evidence) — add an evidence path or "
    "set verified: false"
)
BAD_ID_12 = (
    "docs/collateral/trace-graph.md:12: entry 1 is malformed "
    "(id '{value}' does not match COL-NNNN) — write the full 4-digit id, "
    "e.g. COL-0007"
)

# Why one list: the §3 enum row — the complete allowed set, in the order
# §6's pinned text renders it.
VALID_KINDS = ("selling-point", "pro", "con", "caveat", "competitive", "demo")


def _entry(
    fields: dict[str, str | list[str]], line: int = 12, path: str = PATH
) -> Entry:
    """Build a real ``Entry`` directly (slice-b dataclass) — no parser.

    Why a helper: every behavioural test needs a well-formed base entry
    plus exactly one violation; the helper keeps each test's fields dict
    the single readable payload (STD-0001 §7: fixtures over factories;
    this is a data constructor, not hidden setup).
    """
    return Entry(fields=fields, path=path, line=line)


def _valid(
    fields: dict[str, str | list[str]], line: int = 12, path: str = PATH
) -> Entry:
    """A fully schema-valid base entry (DD-0005 §3), overlaid with
    ``fields`` — each test therefore carries exactly one violation, and
    the exact-error-count assertions below stay unambiguous."""
    base: dict[str, str | list[str]] = {
        "id": "COL-0001",
        "kind": "selling-point",
        "claim": "Gate checks run fully offline.",
        "tags": ["REQ-0001"],
    }
    base.update(fields)
    return _entry(base, line=line, path=path)


# --------------------------------------------------------- 1. required keys


# Trace: UC-0004
def test_validate_missing_claim_yields_one_error_with_the_pinned_text() -> None:
    # Why: DD-0005 §6 row "Missing required key" verbatim — the fixture
    # reproduces the pinned geometry exactly: entry 1 at line 12, claim
    # absent, every other §3 field valid, so exactly ONE error.
    entry = _valid({}, line=12)
    del entry.fields["claim"]
    errors = validate([entry])
    assert len(errors) == 1
    assert errors[0].message == MISSING_CLAIM_12
    assert errors[0].loc == f"{PATH}:12"


# Trace: UC-0004
@pytest.mark.parametrize("key", ["id", "kind", "tags"])
def test_validate_missing_required_key_names_the_key(key: str) -> None:
    # Why: §6's row is generic — "Error naming the key" — and only the
    # 'claim' instance is pinned verbatim above. The example demonstrates
    # the phrasing "(missing required key '<key>')", so these pin that
    # phrase plus the 3-bit location (HLD-0002 §8: every message carries
    # path:line) and the exact count. The next-step wording for these
    # keys is NOT pinned in §6 — asserted nowhere here; any wording flows
    # doc → test → code (slice-d precedent).
    entry = _valid({}, line=12)
    del entry.fields[key]
    errors = validate([entry])
    assert len(errors) == 1
    assert f"missing required key '{key}'" in errors[0].message
    assert errors[0].loc == f"{PATH}:12"


# ------------------------------------------------------------- 2. unknown key


# Trace: UC-0004
def test_validate_unknown_key_yields_one_error_with_the_pinned_text() -> None:
    # Why: §6 row "Unknown key" verbatim — the fixture reproduces the
    # pinned geometry exactly: entry 1 at line 15, one 'owner' key
    # outside the §3 table, every other field valid, so exactly ONE
    # error. The rule exists for the misspelling failure §3 names
    # ("a misspelled 'verfied' silently downgrading a verified claim").
    entry = _valid({"owner": "someone"}, line=15)
    errors = validate([entry])
    assert len(errors) == 1
    assert errors[0].message == UNKNOWN_KEY_15
    assert errors[0].loc == f"{PATH}:15"


# Trace: UC-0004
@pytest.mark.parametrize("key", ["verfied", "stage"])
def test_validate_unknown_key_message_names_key_and_allowed_set(key: str) -> None:
    # Why: the §6 row pins the template — name the offending key and the
    # allowed set, give the next step. 'verfied' is §3's own misspelling
    # example; 'stage' is the workforce-schema leftover the amended §8
    # records as dissolved. Both render the pinned template with only the
    # key substituted (the row pins "naming the offending key").
    entry = _valid({key: "value"}, line=15)
    errors = validate([entry])
    assert len(errors) == 1
    assert errors[0].message == (
        f"{PATH}:15: entry 1 is malformed "
        f"(unknown key '{key}' (allowed: id, kind, claim, tags, evidence, "
        "verified, date, supersedes)) — remove the key or fix its spelling"
    )
    assert errors[0].loc == f"{PATH}:15"


# ---------------------------------------------------------------- 3. kind enum


# Trace: UC-0004
@pytest.mark.parametrize("kind", VALID_KINDS)
def test_validate_every_valid_kind_is_clean(kind: str) -> None:
    # Why: §3 row — the enum is exactly these six values; each accepted
    # with no errors (the clean half of the pin).
    errors = validate([_valid({"kind": kind})])
    assert errors == []


# Trace: UC-0004
def test_validate_bad_kind_yields_one_error_with_the_pinned_text() -> None:
    # Why: §6 row "Bad kind" verbatim — 'feature' at line 13, entry 1,
    # the pinned geometry exactly.
    errors = validate([_valid({"kind": "feature"}, line=13)])
    assert len(errors) == 1
    assert errors[0].message == BAD_KIND_13.format(value="feature")
    assert errors[0].loc == f"{PATH}:13"


# Trace: UC-0004
@pytest.mark.parametrize("kind", ["Feature", "selling_point", "pro-con"])
def test_validate_invalid_kind_message_names_value_and_allowed_set(
    kind: str,
) -> None:
    # Why: the row pins "Error naming the value and the allowed set" —
    # the pinned template with the offending value substituted (case
    # matters: 'Feature' ≠ 'feature'; spelling matters: 'selling_point'
    # is not 'selling-point'; neither is a hyphenless mashup). The
    # fixture reproduces the template's pinned geometry — entry 1 at
    # line 13, the same as the verbatim sibling test above (mechanical
    # repair per the 2026-12-20 human ruling; the message stays
    # verbatim).
    errors = validate([_valid({"kind": kind}, line=13)])
    assert len(errors) == 1
    assert errors[0].message == BAD_KIND_13.format(value=kind)
    assert errors[0].loc == f"{PATH}:13"


# ------------------------------------------------- 4. id format + uniqueness


# Trace: UC-0004
@pytest.mark.parametrize("id_value", ["COL-0001", "COL-0007", "COL-9999"])
def test_validate_valid_id_format_is_clean(id_value: str) -> None:
    # Why: §3 row — ``COL-\d{4}`` boundaries: the first and last valid
    # 4-digit forms, plus the §6 example's own id, all accepted.
    errors = validate([_valid({"id": id_value})])
    assert errors == []


# Trace: UC-0004
def test_validate_malformed_id_yields_one_error_with_the_pinned_text() -> None:
    # Why: §6 row "Bad id" verbatim — 'COL-7' at line 12, entry 1, the
    # pinned geometry exactly ("write the full 4-digit id, e.g.
    # COL-0007" is the pinned next step).
    errors = validate([_valid({"id": "COL-7"})])
    assert len(errors) == 1
    assert errors[0].message == BAD_ID_12.format(value="COL-7")
    assert errors[0].loc == f"{PATH}:12"


@pytest.mark.parametrize(
    "id_value",
    # Why each: one digit short; lowercase prefix; non-digit in place of
    # the dash; the old kebab-case id from the dissolved workforce
    # schema (§8); one digit too many. All fail ``COL-\d{4}`` (§3).
    ["COL-12", "col-0001", "COLX-0001", "product-manager", "COL-00001"],
)
# Trace: UC-0004
def test_validate_malformed_id_message_names_value_and_expected_form(
    id_value: str,
) -> None:
    # Why: the row pins the template — name the value and the expected
    # form — so each invalid id renders the pinned text with only the
    # value substituted.
    errors = validate([_valid({"id": id_value})])
    assert len(errors) == 1
    assert errors[0].message == BAD_ID_12.format(value=id_value)
    assert errors[0].loc == f"{PATH}:12"


# Trace: UC-0004
def test_validate_duplicate_id_errors_at_second_occurrence() -> None:
    # Why: §6 row "Duplicate id" verbatim — the pinned geometry exactly:
    # entry 1 at line 12, entry 2 at line 30, same file, same id
    # COL-0007. The error sits at the SECOND occurrence and names the
    # first file:line; the first entry yields no error of its own.
    first = _valid({"id": "COL-0007"}, line=12)
    second = _valid({"id": "COL-0007"}, line=30)
    errors = validate([first, second])
    assert len(errors) == 1
    assert errors[0].message == DUPLICATE_ID_30
    assert errors[0].loc == f"{PATH}:30"


# Trace: UC-0004
def test_validate_cross_file_duplicate_id_errors_at_second_occurrence() -> None:
    # Why: §3 row — ids are "unique across all collateral files", and
    # the DD-0005e DoD pins cross-file uniqueness: two different paths,
    # same id. The §6 row pins "Error at the second occurrence, naming
    # the first file:line" — the template renders with the real paths,
    # so this asserts the pinned template with only the paths varied
    # (the row's whole point is that they differ).
    first = _valid({"id": "COL-0007"}, line=12, path="docs/collateral/trace-graph.md")
    second = _valid(
        {"id": "COL-0007"}, line=4, path="docs/collateral/ux-feedback.md"
    )
    errors = validate([first, second])
    assert len(errors) == 1
    assert errors[0].message == (
        "docs/collateral/ux-feedback.md:4: entry 2 is malformed "
        "(id 'COL-0007' already defined at docs/collateral/trace-graph.md:12) "
        "— give the second entry an unused COL-NNNN id"
    )
    assert errors[0].loc == "docs/collateral/ux-feedback.md:4"


# ---------------------------------------------------------------- 5. tags


@pytest.mark.parametrize(
    "tags",
    # Why each: the G8 member grammar — REQ-\d{4} ✓, UC-\d{4} ✓ as an
    # optional extra, feature slugs ^[a-z][a-z0-9-]*$ ✓. Every list
    # carries one REQ- member so the ≥1-REQ rule (§3) is satisfied and
    # exactly zero errors are expected.
    [
        ["REQ-0001"],
        ["REQ-0001", "UC-0003"],
        ["REQ-0001", "trace-graph"],
        ["REQ-0001", "ux"],
        ["REQ-0001", "feature-x"],
    ],
)
# Trace: UC-0004
def test_validate_valid_tag_members_are_clean(tags: list[str]) -> None:
    errors = validate([_valid({"tags": tags})])
    assert errors == []


# Trace: UC-0004
def test_validate_bad_tag_member_yields_one_error_with_the_pinned_text() -> None:
    # Why: §6 row "Bad tags member" verbatim — 'UC-1' at line 14, entry
    # 1, the pinned geometry exactly. The entry also carries a valid
    # REQ- member, so the ≥1-REQ rule is satisfied and the member-
    # grammar error is the ONE error (exact count).
    errors = validate([_valid({"tags": ["REQ-0001", "UC-1"]}, line=14)])
    assert len(errors) == 1
    assert errors[0].message == BAD_TAGS_MEMBER_14.format(value="UC-1")
    assert errors[0].loc == f"{PATH}:14"


@pytest.mark.parametrize(
    "member",
    # Why each: 'REQ-1' fails ^REQ-\d{4}$ (one digit short) and the slug
    # grammar (capital); 'Feature' fails all three grammars (capital
    # start). 'req-0001' was REMOVED from this error-case list: it
    # fullmatches the feature-slug grammar ^[a-z][a-z0-9-]*$ per DD §3/G8
    # and the 2026-12-20 human ruling — see the clean-extra-member test
    # below. Each member here renders the pinned template with only the
    # value substituted, at the template's pinned geometry (line 14).
    ["REQ-1", "Feature"],
)
# Trace: UC-0004
def test_validate_bad_tag_member_message_names_value_and_expected_form(
    member: str,
) -> None:
    errors = validate([_valid({"tags": ["REQ-0001", member]}, line=14)])
    assert len(errors) == 1
    assert errors[0].message == BAD_TAGS_MEMBER_14.format(value=member)
    assert errors[0].loc == f"{PATH}:14"


# Trace: UC-0004
def test_validate_lower_case_req_lookalike_is_a_clean_extra_member() -> None:
    # Trace: UC-0004 (file-level anchor; restated on this new pin).
    # Why: human ruling 2026-12-20 — amended DD-0005 §3 + ruling G8 make
    # the tag-member grammar ^REQ-\d{4}$ / ^UC-\d{4}$ / ^[a-z][a-z0-9-]*$
    # the contract LITERAL: 'req-0001' fullmatches the feature-slug
    # grammar, so it is a valid EXTRA member. The ≥1-REQ-\d{4} rule (§3)
    # is satisfied by the first member, so this validates CLEAN. The old
    # error-case expectation came from a planning error, not the contract.
    errors = validate([_valid({"tags": ["REQ-0001", "req-0001"]})])
    assert errors == []


@pytest.mark.parametrize(
    "tags",
    # Why each: §3 — "≥1 entry matching REQ-\d{4}; UC/feature ids
    # optional extras". UC/feature-only lists and the empty list carry
    # zero REQ- members, so each yields exactly one rule error. §6 pins
    # NO message for this situation (its "Bad tags member" row is the
    # member-grammar rule, not the ≥1-REQ rule) — pinned here at the
    # level the doc pins it: exact count + loc. Message wording is an
    # open gap recorded in the plan work state, never invented here.
    [["UC-0003", "trace-graph"], []],
)
# Trace: UC-0004
def test_validate_tags_without_req_member_yield_one_error(tags: list[str]) -> None:
    errors = validate([_valid({"tags": tags})])
    assert len(errors) == 1
    assert errors[0].loc == f"{PATH}:12"


# ------------------------------------------------------- 6. honesty rule (FR-2)


# Trace: UC-0004
def test_validate_verified_true_without_evidence_yields_pinned_error() -> None:
    # Why: §6 row "verified: true without evidence" verbatim — the
    # pinned geometry exactly: entry 1 at line 12, verified true, no
    # evidence, every other field valid, so exactly ONE error. Presence
    # only: resolution is DD-0006's check (§3; HLD-0002 §4).
    errors = validate([_valid({"verified": "true"}, line=12)])
    assert len(errors) == 1
    assert errors[0].message == VERIFIED_NO_EVIDENCE_12
    assert errors[0].loc == f"{PATH}:12"


@pytest.mark.parametrize(
    "evidence",
    # Why each: §3 — repo-relative path, optionally "#anchor"; both
    # forms satisfy the honesty rule's presence requirement, so
    # verified-true + either is clean.
    ["docs/ARCHITECTURE.md", "docs/ARCHITECTURE.md#5-gates"],
)
# Trace: UC-0004
def test_validate_verified_true_with_evidence_is_clean(evidence: str) -> None:
    errors = validate([_valid({"verified": "true", "evidence": evidence})])
    assert errors == []


@pytest.mark.parametrize(
    "fields",
    # Why each: §3 — "evidence without verified: true is legal
    # (recorded, not yet checked)"; verified absent defaults to false.
    # No evidence is present, so the honesty rule never fires.
    [
        {"evidence": "docs/ARCHITECTURE.md"},
        {"evidence": "docs/ARCHITECTURE.md", "verified": "false"},
        {"verified": "false"},
    ],
)
# Trace: UC-0004
def test_validate_evidence_without_verified_or_verified_false_is_clean(
    fields: dict[str, str | list[str]],
) -> None:
    errors = validate([_valid(fields)])
    assert errors == []


@pytest.mark.parametrize(
    "verified",
    # Why each: §3 — verified is "true | false" and the parser keeps
    # scalars as strings with no coercion (DD-0005 §3; the sibling
    # suite's happy path pins "true"/"false" as strings). "yes", "1",
    # and the empty value are none of those, so each yields exactly one
    # error. §6 pins NO message for a bad verified VALUE (its row is the
    # honesty rule) — pinned at count + loc level; wording is an open
    # gap recorded in the plan work state, never invented here.
    ["yes", "1", ""],
)
# Trace: UC-0004
def test_validate_non_boolean_verified_yields_one_error(verified: str) -> None:
    errors = validate([_valid({"verified": verified})])
    assert len(errors) == 1
    assert errors[0].loc == f"{PATH}:12"


# ----------------------------------------------------- 7. optional-field formats


# Trace: UC-0004
def test_validate_valid_optional_fields_are_clean() -> None:
    # Why: §3 — every optional field at its valid form at once: ISO
    # date, evidence path with anchor, verified true WITH its evidence
    # (honesty satisfied), and a well-formed supersedes pointing at an
    # entry that is not in this list (resolution is not this check's
    # business — nothing pins it here).
    errors = validate(
        [
            _valid(
                {
                    "id": "COL-0002",
                    "date": "2026-11-07",
                    "evidence": "docs/ARCHITECTURE.md#5-gates",
                    "verified": "true",
                    "supersedes": "COL-0001",
                }
            )
        ]
    )
    assert errors == []


# Trace: UC-0004
@pytest.mark.parametrize("date", ["11/07/2026", "not-a-date"])
def test_validate_non_iso_date_yields_one_error_naming_the_value(date: str) -> None:
    # Why: §3 — date is ISO "YYYY-MM-DD"; §6's "Bad id / date /
    # supersedes format" row says "same shape" for a non-ISO date — the
    # shape (name the value and the expected form) is pinned, but the
    # concrete date wording is NOT, so this pins count + loc + the
    # offending value named, never invented text.
    errors = validate([_valid({"date": date})])
    assert len(errors) == 1
    assert date in errors[0].message
    assert errors[0].loc == f"{PATH}:12"


# Trace: UC-0004
@pytest.mark.parametrize("supersedes", ["COL-7", "col-0001"])
def test_validate_malformed_supersedes_yields_one_error_naming_the_value(
    supersedes: str,
) -> None:
    # Why: §3 — supersedes is "COL-\d{4}" or absent; §6's format row
    # says "same shape" for a supersedes that is not COL-NNNN — shape
    # pinned, concrete wording not. Count + loc + value named; no
    # invented text. (A supersedes pointing at a nonexistent COL is
    # unpinned everywhere — deliberately untested.)
    errors = validate([_valid({"supersedes": supersedes})])
    assert len(errors) == 1
    assert supersedes in errors[0].message
    assert errors[0].loc == f"{PATH}:12"


# Trace: UC-0004
def test_validate_whitespace_only_claim_yields_one_error_naming_claim() -> None:
    # Why: DD-0005e plan step 7 — claim is "required non-empty
    # (whitespace-only → error)"; G8 pins "required non-empty string".
    # §6 pins no message for this case, so this pins count + loc + the
    # offending field named ("claim"), never invented wording.
    errors = validate([_valid({"claim": "   "})])
    assert len(errors) == 1
    assert "claim" in errors[0].message
    assert errors[0].loc == f"{PATH}:12"


# ------------------------------------- 8. all errors, never first (HLD-0002 §8.1)


# Trace: UC-0004
def test_validate_collects_every_error_in_entry_order_never_stops_at_first() -> None:
    # Why: DD-0005 §4 — "Returns ALL errors, never stops at the first";
    # an author fixing a directory of entries wants the full list in one
    # run (HLD-0002 §8.1: one bad entry never hides the rest). Exact
    # count AND exact order (HLD-0002 §8.5: deterministic (file, index)
    # order); one violation per entry keeps the expected order
    # unambiguous. Parse-shaped violations cannot reach validate —
    # malformed blocks never become Entries (DD-0005 §2) — so the mix
    # here is four distinct schema-shaped violations.
    entries = [
        # entry 1 (line 12): missing 'kind' — §6's row is the generic
        # "error naming the key"; the claim example pins the phrase
        # "(missing required key '<key>')", so phrase + count + loc are
        # pinned; the next-step wording is unpinned (not asserted).
        _entry(
            {
                "id": "COL-0001",
                "claim": "Gate checks run fully offline.",
                "tags": ["REQ-0001"],
            },
            line=12,
        ),
        # entries 2-4 each carry a DISTINCT id so the cross-entry
        # uniqueness rule (§3) stays silent and each entry's ONE
        # violation is the one under test — the fixture's intent ("one
        # violation per entry keeps the expected order unambiguous").
        # entry 2 (line 24): bad kind — §6 template at this geometry.
        _valid({"id": "COL-0002", "kind": "feature"}, line=24),
        # entry 3 (line 36): verified true without evidence — template.
        _valid({"id": "COL-0003", "verified": "true"}, line=36),
        # entry 4 (line 48): bad tags member — template.
        _valid({"id": "COL-0004", "tags": ["REQ-0001", "UC-1"]}, line=48),
    ]
    errors = validate(entries)
    assert len(errors) == 4
    assert [error.loc for error in errors] == [entry.loc() for entry in entries]
    assert "missing required key 'kind'" in errors[0].message
    # Why f-strings: the §6 templates rendered at THIS fixture's geometry
    # (line, entry index, offending value) — the sibling parser suite's
    # precedent for non-pinned geometries; the pinned wordings themselves
    # are asserted verbatim in their own tests above.
    assert errors[1].message == (
        f"{PATH}:24: entry 2 is malformed (kind 'feature' is not one of "
        "selling-point, pro, con, caveat, competitive, demo) — fix the kind"
    )
    assert errors[2].message == (
        f"{PATH}:36: entry 3 is malformed (verified: true requires evidence) "
        "— add an evidence path or set verified: false"
    )
    assert errors[3].message == (
        f"{PATH}:48: entry 4 is malformed (tags value 'UC-1' does not match "
        "REQ-NNNN, UC-NNNN, or feature-slug) — write the full artifact id, "
        "e.g. UC-0001"
    )


# Trace: UC-0004
def test_validate_empty_entry_list_returns_no_errors() -> None:
    # Why: DD-0005 §4 — validate over an empty list is valid and yields
    # [] (a file with zero blocks is valid, §6's last row; the union of
    # zero-entry files is still zero entries).
    assert validate([]) == []


# ------------------------------------------- data shapes (green by design)


# Trace: UC-0004
def test_entry_fixture_is_the_real_dataclass_with_loc() -> None:
    # Why: DD-0005 §2 — Entry is the real frozen dataclass from slice b;
    # these tests build entries directly (no parser coupling), so the
    # fixture contract itself is pinned here: fields/path/line in,
    # 'path:line' out (HLD-0002 §8).
    entry = Entry(fields={"id": "COL-0001"}, path=PATH, line=12)
    assert entry.loc() == f"{PATH}:12"
    assert entry.fields == {"id": "COL-0001"}


# Trace: UC-0004
def test_collateral_error_carries_message_and_loc() -> None:
    # Why: DD-0005 §2 — the error type validate returns is real
    # (slice b): a ValueError whose .message is the text and .loc is
    # 'path:line' when known (FrontMatterError precedent).
    error = CollateralError("boom", f"{PATH}:12")
    assert isinstance(error, ValueError)
    assert error.message == "boom"
    assert error.loc == f"{PATH}:12"
