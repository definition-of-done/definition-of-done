# Trace: UC-0001, UC-0003
"""Failing tests for the front-matter parser — DD-0001 §1, §6 (FM001, FM002).

Why: these tests are the executable form of the DD-0001 §1 grammar and the
HLD-0001 §2.1 recovery rules. They pin the exact return shape
``(data, consumed_lines)``, the exact 1-based error lines, and the exact
degraded-document shape so the implementation can never drift from the
contract. Written before the implementation (tests-first, AGENTS.md §5).

Scenario coverage: @UC-0001-S5, @UC-0001-S6 — Stage 5 evidence for the parser
half of the door contract: clean parse and render round-trip (S5), and named
rejection of grammar-breaking lines with their exact line numbers (S6). Also
@UC-0003-S1's Stage 5 evidence for the tests-first and declared-scope clauses
(written before implementation, tests/ only, AGENTS.md §6); UC-0003 S2-S4 remain
enforced by the Stage 6/7 gates and trace tooling (DD-0002-0004), which cite
these suites as they land. The S5-S6 scenarios await Stage 3 signoff with the
rest of specs/UC-0001.feature.
"""

from __future__ import annotations

import pytest

from dod.front_matter import FrontMatterError, parse, parse_block, render


def _block(*lines: str) -> str:
    """Join lines into a fenced ``---`` block with a trailing body line."""
    return "---\n" + "".join(f"{line}\n" for line in lines) + "---\nbody\n"


# ---------------------------------------------------------------- parse_block


# Trace: UC-0001, UC-0003
def test_parse_block_returns_data_and_consumed_lines() -> None:
    text = _block("id: UC-0003", "status: approved")
    data, consumed = parse_block(text)
    assert data == {"id": "UC-0003", "status": "approved"}
    # Why: consumed counts every block line including both fences (DD-0001 §1):
    # fence, 2 keys, fence = 4, and the body must start at text.splitlines()[4].
    assert consumed == 4
    assert text.splitlines()[consumed] == "body"


# Trace: UC-0001, UC-0003
def test_parse_block_empty_block() -> None:
    assert parse_block("---\n---\nbody\n") == ({}, 2)


# Trace: UC-0001, UC-0003
def test_parse_block_strips_spaces_and_keeps_inner_spaces() -> None:
    data, _ = parse_block(_block("id:    UC-0003  ", "title: Hello   World"))
    assert data["id"] == "UC-0003"
    assert data["title"] == "Hello   World"


# Trace: UC-0001, UC-0003
def test_parse_block_quotes_are_stripped() -> None:
    data, _ = parse_block(_block('id: "UC-0003"', "title: 'The Quick Fox'"))
    assert data["id"] == "UC-0003"
    assert data["title"] == "The Quick Fox"


# Trace: UC-0001, UC-0003
def test_parse_block_inline_comment_requires_space_prefix() -> None:
    data, _ = parse_block(_block("id: UC-0003 # trailing comment"))
    assert data["id"] == "UC-0003"
    # Why: '#' only starts a comment when preceded by whitespace or at line
    # start (HLD-0001 §2.1), so these must survive verbatim:
    data, _ = parse_block(_block("id: UC-0003#4", "note: #leading"))
    assert data["id"] == "UC-0003#4"
    assert data["note"] == "#leading"


# Trace: UC-0001, UC-0003
def test_parse_block_flow_list() -> None:
    data, _ = parse_block(_block("tags: [a, b,c]"))
    assert data["tags"] == ["a", "b", "c"]


# Trace: UC-0001, UC-0003
def test_parse_block_empty_flow_list_is_empty_list() -> None:
    # Why: "[]" is a valid flow list with zero elements; the inner text is
    # empty, not the "" that a naive split would produce (DD-0001 §1).
    data, _ = parse_block(_block("tags: []"))
    assert data["tags"] == []


# Trace: UC-0001, UC-0003
def test_parse_block_block_list() -> None:
    # Why: the grammar HLD-0001 §2.1 includes ``- item`` lines, and the
    # loader contract DD-0002 §2 reads list values. Consecutive item lines
    # accumulate into one list under the last key.
    data, consumed = parse_block(_block("tags: ", "- a", "- b"))
    assert data == {"tags": ["a", "b"]}
    # Why: consumed counts every block line including both fences (DD-0001 §1):
    # fence, key, 2 items, closing fence = 5 lines, so consumed == 5 and the
    # body starts at text.splitlines()[5] (same indexing test 1 pins).
    assert consumed == 5


# Trace: UC-0001, UC-0003
def test_parse_block_block_list_after_scalar_replaces_value() -> None:
    # Why: a ``- item`` line attaches to the last key; the scalar it
    # replaces was never a complete value under the grammar.
    data, _ = parse_block(_block("id: UC-0003", "tags: x", "- a", "- b"))
    assert data["id"] == "UC-0003"
    assert data["tags"] == ["a", "b"]


# Trace: UC-0001, UC-0003
def test_parse_block_comment_and_blank_lines_ignored() -> None:
    data, consumed = parse_block(_block("# a comment", "", "id: UC-0003"))
    assert data == {"id": "UC-0003"}
    # Why: consumed counts every block line including both fences (DD-0001 §1):
    # fence, comment, blank, key, closing fence = 5 lines, consumed == 5;
    # the body starts at text.splitlines()[5] (same indexing test 1 pins).
    assert consumed == 5


# Trace: UC-0001, UC-0003
def test_parse_block_custom_fence() -> None:
    text = "+++\nid: UC-0003\n+++\nbody\n"
    data, consumed = parse_block(text, fence="+++")
    assert data == {"id": "UC-0003"}
    assert consumed == 3


# Trace: UC-0001, UC-0003
def test_parse_block_rejects_missing_opening_fence() -> None:
    with pytest.raises(FrontMatterError) as exc:
        parse_block("id: UC-0003\n")
    assert exc.value.line == 1


# Trace: UC-0001, UC-0003
def test_parse_block_rejects_non_matching_fence_line() -> None:
    with pytest.raises(FrontMatterError) as exc:
        parse_block("---\nid: UC-0003\n+++\n")
    assert exc.value.line == 3


# Trace: UC-0001, UC-0003
def test_parse_block_rejects_unclosed_block() -> None:
    with pytest.raises(FrontMatterError) as exc:
        parse_block("---\nid: UC-0003\n")
    # Why: the block is unterminated at EOF (FM001); the error points at the
    # last line that was read.
    assert exc.value.line == 2


# Trace: UC-0001, UC-0003
def test_parse_block_rejects_bad_key() -> None:
    for bad in ("1id: x", ": x", "a b: x", "-id: x"):
        with pytest.raises(FrontMatterError) as exc:
            parse_block(_block(bad))
        assert exc.value.line == 2


# Trace: UC-0001, UC-0003
def test_parse_block_rejects_line_without_colon() -> None:
    with pytest.raises(FrontMatterError) as exc:
        parse_block(_block("just words"))
    assert exc.value.line == 2


# Trace: UC-0001, UC-0003
def test_parse_block_rejects_block_list_item_before_any_key() -> None:
    with pytest.raises(FrontMatterError) as exc:
        parse_block(_block("- a"))
    assert exc.value.line == 2


# Trace: UC-0001, UC-0003
def test_parse_block_rejects_duplicate_key() -> None:
    with pytest.raises(FrontMatterError) as exc:
        parse_block(_block("id: a", "id: b"))
    assert exc.value.line == 3


# Trace: UC-0001, UC-0003
def test_parse_block_error_carries_message_and_line() -> None:
    # Why: FrontMatterError is a ValueError with an optional 1-based .line
    # (DD-0001 §1) — callers format it into WA001-style messages.
    err = FrontMatterError("boom", 7)
    assert isinstance(err, ValueError)
    assert err.line == 7
    assert str(err) == "boom"


# Trace: UC-0001, UC-0003
def test_parse_block_line_numbers_count_from_one() -> None:
    # Why: FM001/FM002 error positions are 1-based line numbers in the block
    # text, so a bad key on the 4th physical line reports line 4.
    with pytest.raises(FrontMatterError) as exc:
        parse_block("---\nid: a\n\n# c\nbad key\n")
    assert exc.value.line == 5


# --------------------------------------------------------------------- parse


# Trace: UC-0001, UC-0003
def test_parse_no_front_matter() -> None:
    # Why: a document that does not start with the fence has no front matter;
    # the caller gets an empty mapping and the whole text back (DD-0001 §1).
    assert parse("# Hello\nworld\n") == ({}, "# Hello\nworld\n")


# Trace: UC-0001, UC-0003
def test_parse_empty_text() -> None:
    assert parse("") == ({}, "")


# Trace: UC-0001, UC-0003
def test_parse_splits_body_at_consumed_lines() -> None:
    text = _block("id: UC-0003")
    data, body = parse(text)
    assert data == {"id": "UC-0003"}
    assert body == "body\n"


# Trace: UC-0001, UC-0003
def test_parse_body_without_trailing_newline() -> None:
    text = "---\nid: UC-0003\n---\nbody"
    data, body = parse(text)
    assert data == {"id": "UC-0003"}
    assert body == "body"


# Trace: UC-0001, UC-0003
def test_parse_block_only() -> None:
    # Why: a file that is only a front-matter block has an empty body, and
    # the optional newline after the closing fence (DD-0001 §1 grammar) must
    # not leak into the body.
    assert parse("---\nid: UC-0003\n---\n") == ({"id": "UC-0003"}, "")
    assert parse("---\nid: UC-0003\n---") == ({"id": "UC-0003"}, "")


# Trace: UC-0001, UC-0003
def test_parse_body_can_start_with_dashes() -> None:
    # Why: only the first fence pair belongs to front matter; a later "---"
    # is ordinary markdown content and must stay in the body.
    text = "---\nid: a\n---\nbefore\n---\nafter\n"
    data, body = parse(text)
    assert data == {"id": "a"}
    assert body == "before\n---\nafter\n"


# Trace: UC-0001, UC-0003
def test_parse_degrades_on_malformed_block() -> None:
    # Why: HLD-0001 §2.1 recovery — a file that starts with the fence but has
    # a malformed block yields empty metadata and the WHOLE text as body so
    # the file stays loadable and the defect is reportable (WA001), never a
    # hard failure.
    text = "---\nid UC-0003\n---\nbody\n"
    data, body = parse(text)
    assert data == {}
    assert body == text


# Trace: UC-0001, UC-0003
def test_parse_degrades_on_unclosed_block() -> None:
    text = "---\nid: UC-0003\nbody\n"
    data, body = parse(text)
    assert data == {}
    assert body == text


# Trace: UC-0001, UC-0003
def test_parse_custom_fence() -> None:
    text = "+++\nid: UC-0003\n+++\nbody\n"
    data, body = parse(text, fence="+++")
    assert data == {"id": "UC-0003"}
    assert body == "body\n"


# Trace: UC-0001, UC-0003
def test_parse_lone_fence_line_is_not_front_matter() -> None:
    # Why: a document whose first line is exactly the fence but has no
    # closing fence degrades to ({} , whole text) — same rule as unclosed.
    text = "---\n"
    data, body = parse(text)
    assert data == {}
    assert body == text


# ------------------------------------------------------------- render / round-trip


# Trace: UC-0001, UC-0003
def test_render_shape() -> None:
    # Why: the renderer is the CLI's only way to rewrite front matter, so the
    # exact byte shape is contractual: fence, key: value lines, fence, body.
    assert render({"id": "UC-0003"}, "body\n") == "---\nid: UC-0003\n---\nbody\n"


# Trace: UC-0001, UC-0003
def test_render_empty_data_and_body() -> None:
    assert render({}, "") == "---\n---\n"


# Trace: UC-0001, UC-0003
def test_render_quotes_ambiguous_scalars() -> None:
    # Why: values that could re-parse as something else (empty, look like a
    # number or boolean, contain ':' or '#', or have stray spaces) are
    # double-quoted so round-trip is lossless.
    text = render(
        {
            "empty": "",
            "num": "42",
            "bool": "true",
            "colon": "a: b",
            "hash": "a #b",
            "spaces": " a",
        },
        "",
    )
    data, _ = parse(text)
    assert data == {
        "empty": "",
        "num": "42",
        "bool": "true",
        "colon": "a: b",
        "hash": "a #b",
        "spaces": " a",
    }


# Trace: UC-0001, UC-0003
def test_render_block_lists() -> None:
    text = render({"tags": ["a", "b"]}, "body\n")
    assert text == "---\ntags:\n- a\n- b\n---\nbody\n"
    data, body = parse(text)
    assert data == {"tags": ["a", "b"]}
    assert body == "body\n"


# Trace: UC-0001, UC-0003
def test_render_empty_list_is_empty_flow_list() -> None:
    data, _ = parse(render({"tags": []}, ""))
    assert data == {"tags": []}


# Trace: UC-0001, UC-0003
def test_render_rejects_non_string_scalars() -> None:
    # Why: the parser only ever produces str/list[str]; accepting other types
    # here would hide caller bugs and break the round-trip guarantee.
    with pytest.raises(TypeError):
        render({"n": 1}, "")  # type: ignore[dict-item]
    with pytest.raises(TypeError):
        render({"tags": [1]}, "")  # type: ignore[list-item]


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"id": "UC-0003"},
        {"id": "UC-0003", "status": "approved", "tags": ["a", "b"]},
        {"tags": []},
        {"empty": "", "weird": 'quote " inside', "colon": "a: b"},
        {"unicode": "héllo — wörld 日本語"},
    ],
)
# Trace: UC-0001, UC-0003
def test_round_trip(data: dict) -> None:
    # Why: render∘parse is the identity on parser-reachable documents
    # (DD-0001 §1); the CLI rewrites files with this, so any drift silently
    # corrupts artifacts.
    assert parse(render(data, "body\n")) == (data, "body\n")
