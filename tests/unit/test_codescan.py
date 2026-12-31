# Trace: UC-0002
"""Failing tests for the Trace-comment code scanner — DD-0003 §2, §5, §6.

Why: every check that touches code reads Trace citations from CodeIndex
instead of re-scanning (§2), so this suite pins the §2 contract — the five
comment styles, the unanchored position, the optional whitespace, the
comma-separated id list, the 1 MiB skip, and the single `.dodignore` reader
— before slice DD-0003f implements it. Red must be behavioural: the slice-b
stubs' NotImplementedError surfacing in test bodies, never an import or
collection error (DD-0001e/DD-0002c precedent).

The TRACE_RE tests and the TraceSource shape pin are green by design — the
slice-c precedent (9R/7G): slice b made TRACE_RE and the CodeIndex class
annotations REAL (§2: "the prose is the contract, the regex below is its
encoding"), so pinning the encoding early is intended, not a slipped gate.

Scenario coverage: @UC-0002 — S2 ("why does this exist?" resolves through
Trace comments) and S3 (orphan code is flagged by the absence of a Trace
marker) consume exactly what this scanner indexes; DD-0003 §6 names UC-0002
(trace checks) as the codescan anchor.
"""

from __future__ import annotations

from pathlib import Path
from typing import get_type_hints

from dod.codescan import TRACE_RE, CodeIndex
from dod.trace import TraceSource


def _write(path: Path, text: str) -> None:
    """Write *text* to *path*, creating parent directories as needed.

    Why: fixtures place traced code files (sometimes nested) under tmp_path
    one line at a time; the helper keeps each test's setup to one line per
    file (STD-0001 §7: tmp_path only, the repo tree is never touched).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# ------------------------------------------------- TRACE_RE: the five comment styles


# Trace: UC-0002
def test_trace_re_matches_c_like_line_comment() -> None:
    # Why: §2 lists `//` first among the five comment styles; the doc example
    # is the contract instance, verbatim.
    match = TRACE_RE.search("// Trace: UC-0001")
    assert match is not None
    assert match.group("marker") == "//"
    assert match.group("ids") == "UC-0001"


# Trace: UC-0002
def test_trace_re_matches_scripting_line_comment() -> None:
    # Why: the `#` style serves scripting languages — one regex for every
    # language the repo ships examples for (REQ-0001 §2.3 harness-agnosticism).
    match = TRACE_RE.search("# Trace: UC-0001")
    assert match is not None
    assert match.group("marker") == "#"
    assert match.group("ids") == "UC-0001"


# Trace: UC-0002
def test_trace_re_matches_markup_comment() -> None:
    # Why: the `<!--` style carries the trailing `-->` outside the ids group —
    # the match ends at the last id, never at the comment's closing text.
    match = TRACE_RE.search("<!-- Trace: UC-0001 -->")
    assert match is not None
    assert match.group("marker") == "<!--"
    assert match.group("ids") == "UC-0001"


# Trace: UC-0002
def test_trace_re_matches_block_comment_opener() -> None:
    # Why: the `/*` style pins the opener; the `*` continuation below covers
    # the lines after it (§2: each line is scanned independently).
    match = TRACE_RE.search("/* Trace: UC-0001 */")
    assert match is not None
    assert match.group("marker") == "/*"
    assert match.group("ids") == "UC-0001"


# Trace: UC-0002
def test_trace_re_matches_block_continuation() -> None:
    # Why: a lone `*` line is a valid marker — no multi-line block parsing
    # exists (§2), which is exactly why the continuation style is needed.
    match = TRACE_RE.search("* Trace: UC-0001")
    assert match is not None
    assert match.group("marker") == "*"
    assert match.group("ids") == "UC-0001"


# ------------------------------------------------- TRACE_RE: position and whitespace


# Trace: UC-0002
def test_trace_re_matches_indented_comment() -> None:
    # Why: §2 — position is "anywhere in the line, not anchored"; leading
    # indentation is part of "anywhere".
    match = TRACE_RE.search("    // Trace: UC-0001")
    assert match is not None
    assert match.group("ids") == "UC-0001"


# Trace: UC-0002
def test_trace_re_matches_mid_line_after_code() -> None:
    # Why: unanchored again — a Trace comment trailing real code on the same
    # line still matches (the common `def f(): ...  # Trace: UC-0001` form).
    match = TRACE_RE.search("value = compute()  // Trace: UC-0001")
    assert match is not None
    assert match.group("ids") == "UC-0001"


# Trace: UC-0002
def test_trace_re_matches_with_or_without_whitespace_around_keyword() -> None:
    # Why: §2 — "whitespace around the marker and the colon is optional";
    # both spellings cite the same id.
    for line in ("// Trace: UC-0001", "//Trace:UC-0001"):
        match = TRACE_RE.search(line)
        assert match is not None, line
        assert match.group("ids") == "UC-0001"


# ------------------------------------------------- TRACE_RE: the id list


# Trace: UC-0002
def test_trace_re_captures_comma_separated_ids_with_space_after_comma() -> None:
    # Why: §2 — one comment may cite several ids; whitespace after a comma is
    # optional but allowed.
    match = TRACE_RE.search("// Trace: UC-0001, UC-0002")
    assert match is not None
    assert match.group("ids") == "UC-0001, UC-0002"


# Trace: UC-0002
def test_trace_re_captures_comma_separated_ids_without_space_after_comma() -> None:
    # Why: the other half of §2's comma rule — the tight spelling matches too.
    match = TRACE_RE.search("// Trace: UC-0001,UC-0002")
    assert match is not None
    assert match.group("ids") == "UC-0001,UC-0002"


# Trace: UC-0002
def test_trace_re_space_before_comma_stops_id_list() -> None:
    # Why: §2 — whitespace is allowed AFTER a comma, not before one; the id
    # list ends at UC-0001 because " ," cannot start the continuation group.
    match = TRACE_RE.search("// Trace: UC-0001 ,UC-0002")
    assert match is not None
    assert match.group("ids") == "UC-0001"


# ------------------------------------------------- TRACE_RE: negatives


# Trace: UC-0002
def test_trace_re_rejects_lowercase_id() -> None:
    # Why: ids are uppercase kinds with four digits (§2's `[A-Z]+-\d{4}`);
    # a lowercase citation is not a Trace comment.
    assert TRACE_RE.search("// Trace: uc-0001") is None


# Trace: UC-0002
def test_trace_re_rejects_three_digit_id() -> None:
    # Why: the id grammar demands exactly four digits — UC-001 is not one.
    assert TRACE_RE.search("// Trace: UC-001") is None


# Trace: UC-0002
def test_trace_re_rejects_trace_keyword_without_comment_marker() -> None:
    # Why: a match requires one of the five comment markers; "Trace:" inside
    # a plain string is prose, not a citation (§2's marker-first encoding).
    assert TRACE_RE.search('message = "Trace: UC-0001"') is None


# ------------------------------------------------- scan: include globs


# Trace: UC-0002
def test_scan_default_include_globs_skip_markdown_files(tmp_path: Path) -> None:
    # Why: §2's signature defaults to ("*.py", "*.ts", "*.js") — a .md file
    # is outside the walk until a caller opts it in with include.
    _write(tmp_path / "app.py", "# Trace: UC-0001\n")
    _write(tmp_path / "notes.md", "<!-- Trace: UC-0002 -->\n")
    index = CodeIndex.scan(tmp_path)
    assert set(index.files()) == {tmp_path / "app.py"}
    assert "UC-0002" not in index.traces


# Trace: UC-0002
def test_scan_custom_include_globs_scan_markup_files(tmp_path: Path) -> None:
    # Why: include=("*.md",) opts markup into the walk — this is the `<!--`
    # comment style at scan level; the default globs are replaced, so the
    # .py file stays out.
    _write(tmp_path / "app.py", "# Trace: UC-0001\n")
    _write(tmp_path / "notes.md", "<!-- Trace: UC-0002 -->\n")
    index = CodeIndex.scan(tmp_path, include=("*.md",))
    assert set(index.files()) == {tmp_path / "notes.md"}
    assert index.traces["UC-0002"] == [(tmp_path / "notes.md", 1)]
    assert "UC-0001" not in index.traces


# ------------------------------------------------- scan: .traces and .files()


# Trace: UC-0002
def test_scan_traces_list_citations_in_path_line_order(tmp_path: Path) -> None:
    # Why: HLD-0001 §9.2 — no walk-order leakage: each id's citation list is
    # sorted by (path, line), so two runs over the same tree are equal lists.
    # The nested pkg/ file pins the recursive walk; the two a.py citations
    # pin the line tie-break within one file.
    _write(tmp_path / "a.py", "# Trace: UC-0001\n# filler\n# Trace: UC-0001\n")
    _write(tmp_path / "pkg" / "b.py", "# Trace: UC-0001\n")
    index = CodeIndex.scan(tmp_path)
    assert index.traces["UC-0001"] == [
        (tmp_path / "a.py", 1),
        (tmp_path / "a.py", 3),
        (tmp_path / "pkg" / "b.py", 1),
    ]


# Trace: UC-0002
def test_scan_line_citing_two_ids_appears_under_both(tmp_path: Path) -> None:
    # Why: §2's id list lets one comment cite several ids (DD-0003 §6:
    # "multiple ids per comment") — each id's list carries the same
    # (file, line) of the whole comment.
    _write(tmp_path / "app.py", "# Trace: UC-0001, UC-0002\n")
    index = CodeIndex.scan(tmp_path)
    assert index.traces["UC-0001"] == [(tmp_path / "app.py", 1)]
    assert index.traces["UC-0002"] == [(tmp_path / "app.py", 1)]


# Trace: UC-0002
def test_scan_files_returns_exactly_the_scanned_files(tmp_path: Path) -> None:
    # Why: TC001's check-local def pass runs over files() (§2, G11) — it must
    # see exactly the include-glob matches: the three default extensions in,
    # the .md out.
    _write(tmp_path / "app.py", "# Trace: UC-0001\n")
    _write(tmp_path / "app.ts", "// Trace: UC-0001\n")
    _write(tmp_path / "app.js", "// Trace: UC-0001\n")
    _write(tmp_path / "notes.md", "<!-- Trace: UC-0002 -->\n")
    index = CodeIndex.scan(tmp_path)
    assert set(index.files()) == {
        tmp_path / "app.py",
        tmp_path / "app.ts",
        tmp_path / "app.js",
    }


# ------------------------------------------------- scan: the 1 MiB limit


# Trace: UC-0002
def test_scan_file_over_limit_is_skipped_and_warned(tmp_path: Path) -> None:
    # Why: §2 — generated bundles are not hand-traced: a file over the 1 MiB
    # limit is skipped with a WARN naming the file, its size, the limit, and
    # the .dodignore silencer (HLD-0001 §9.3). Markers, not full text — §2's
    # example sentence is the shape, the substrings are the contract.
    payload = b"// Trace: UC-0001\n"
    huge = tmp_path / "huge.js"
    huge.write_bytes(payload + b"x" * (1024 * 1024 + 1 - len(payload)))
    index = CodeIndex.scan(tmp_path)
    assert list(index.files()) == []
    assert index.traces == {}
    assert len(index.warnings) == 1
    warning = index.warnings[0]
    assert "huge.js" in warning  # which file was skipped
    assert "MiB" in warning  # the size, in §2's example unit
    assert "1 MiB" in warning  # the limit, verbatim from §2's text
    assert ".dodignore" in warning  # the silencer §2's text names


# Trace: UC-0002
def test_scan_file_at_limit_is_scanned(tmp_path: Path) -> None:
    # Why: §2 skips files OVER the limit — a file at exactly 1 MiB is not
    # over it, so it is scanned and the scanner stays silent about it.
    payload = b"// Trace: UC-0001\n"
    exact = tmp_path / "exact.js"
    exact.write_bytes(payload + b"x" * (1024 * 1024 - len(payload)))
    index = CodeIndex.scan(tmp_path)
    assert index.traces["UC-0001"] == [(exact, 1)]
    assert index.warnings == ()


# ------------------------------------------------- scan: .dodignore (G7/G12)


# Trace: UC-0002
def test_scan_dodignore_globs_and_comments_parse_into_ignore(tmp_path: Path) -> None:
    # Why: G12's single-reader rule — CodeIndex.scan reads <root>/.dodignore
    # exactly once; glob lines become .ignore patterns, `#` lines are
    # comments and never patterns.
    _write(tmp_path / ".dodignore", "# generated bundles\nbundle.js\nvendor/*\n")
    _write(tmp_path / "app.py", "# Trace: UC-0001\n")
    index = CodeIndex.scan(tmp_path)
    assert set(index.ignore) == {"bundle.js", "vendor/*"}


# Trace: UC-0002
def test_scan_skips_files_matching_dodignore_globs(tmp_path: Path) -> None:
    # Why: §2 — .dodignore is a skip hint for the scan itself: an ignored
    # file's citations never enter .traces, while the un-ignored files are
    # scanned as usual.
    _write(tmp_path / ".dodignore", "bundle.js\n")
    _write(tmp_path / "bundle.js", "// Trace: UC-0002\n")
    _write(tmp_path / "app.py", "# Trace: UC-0001\n")
    index = CodeIndex.scan(tmp_path)
    assert set(index.files()) == {tmp_path / "app.py"}
    assert "UC-0002" not in index.traces
    assert index.traces["UC-0001"] == [(tmp_path / "app.py", 1)]


# Trace: UC-0002
def test_scan_unreadable_dodignore_warns_and_scan_proceeds(tmp_path: Path) -> None:
    # Why: §5/G7 — an unreadable .dodignore (here: a directory placed in its
    # stead) WARNs naming the path and the cause, is treated as empty, and
    # the scan proceeds — the single reader never crashes the run.
    (tmp_path / ".dodignore").mkdir()
    _write(tmp_path / "app.py", "# Trace: UC-0001\n")
    index = CodeIndex.scan(tmp_path)
    assert len(index.warnings) == 1
    warning = index.warnings[0]
    assert str(tmp_path / ".dodignore") in warning  # the path, named
    assert "directory" in warning.lower()  # the cause, named
    assert index.ignore == ()  # treated as empty
    # the scan proceeded: the un-ignored code file is still indexed
    assert index.traces["UC-0001"] == [(tmp_path / "app.py", 1)]


# ------------------------------------------------- scan: missing/empty code tree


# Trace: UC-0002
def test_scan_missing_root_yields_empty_index_and_silence(tmp_path: Path) -> None:
    # Why: §5 — a missing code dir (e.g. no src/) is a legal docs-only repo:
    # CodeIndex empty, no crash, no WARN. The "no code files" WARN is
    # report-side (§5) — the scanner itself stays silent.
    index = CodeIndex.scan(tmp_path / "no-such-dir")
    assert index.traces == {}
    assert list(index.files()) == []
    assert index.warnings == ()


# Trace: UC-0002
def test_scan_empty_root_yields_empty_index_and_silence(tmp_path: Path) -> None:
    # Why: the same §5 row for an existing-but-empty tree — an empty walk is
    # still no code files, and the scanner stays silent about it.
    index = CodeIndex.scan(tmp_path)
    assert index.traces == {}
    assert list(index.files()) == []
    assert index.warnings == ()


# ------------------------------------------------- CodeIndex: TraceSource shape


# Trace: UC-0002
def test_code_index_traces_annotation_matches_trace_source_protocol() -> None:
    # Why: DD-0002 §1/G2 — CodeIndex satisfies TraceSource structurally via
    # its traces attribute, so `dod trace` consumes code edges without
    # importing this module. This light pin checks the REAL class annotations
    # (green by design, slice-c precedent); the mypy structural check is
    # slice f's DoD, and files() is CodeIndex's own §2 API (TC001's pass).
    source_hints = get_type_hints(TraceSource)
    index_hints = get_type_hints(CodeIndex)
    assert index_hints["traces"] == source_hints["traces"]
    assert callable(CodeIndex.files)
