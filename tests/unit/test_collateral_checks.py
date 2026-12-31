# Trace: UC-0004
"""Red tests for the collateral checks - DD-0006 §2-§8.

Why: these tests are the executable form of the approved DD-0006 contract:
the two entry edge types (§2), the five checks (§3, exact 3-bit texts from
§6, load order, (file, index) ordering), and the registration entry point
(§7). Written before the implementation (tests-first, AGENTS.md §5); the
stub bodies in ``src/dod/collateral_checks.py`` make every behavioural
test red with ``NotImplementedError`` - never a collection error
(DD-0002b lesson).

Anchors: UC-0004 S4 (a silent feature is flagged - the coverage check) and
UC-0005 S3 (a broken evidence link is named, not lost - the evidence
check). Loader-backed sections build their goldens inline via ``tmp_path``
(STD-0001 §5/§7 - no ``conftest.py``); the edge section is pure (inline
``Entry`` values, no filesystem); coverage builds its graph with the fake
TraceSource shape DD §8 pins.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from dod.codescan import CodeIndex
from dod.collateral import CollateralError, Entry
from dod.collateral_checks import (
    DodCollateralCoverage,
    DodCollateralEmpty,
    DodCollateralEvidence,
    DodCollateralSchema,
    DodCollateralTagResolve,
    entry_edges,
    register_collateral_checks,
)
from dod.collection import Workspace
from dod.gates import (
    _REGISTRY,
    DuplicateCheckError,
    Finding,
    GateContext,
    RunOptions,
    registry,
)
from dod.trace import TraceGraph

# Trace: DD-0006 §7 (file-level anchor UC-0004; restated on each pin below).


@pytest.fixture(autouse=True)
def _restore_registry() -> Iterator[None]:
    """Snapshot dod.gates._REGISTRY before each test; restore it after.

    Why file-local and autouse: the repo keeps no conftest.py (STD-0001 §7),
    and the registration tests below register the real five checks through
    register(). Without snapshot/restore a leaky test would change what
    later tests see (the test_gates.py precedent).
    """
    saved = list(_REGISTRY)
    yield
    _REGISTRY[:] = saved


def _write(path: Path, text: str) -> None:
    """Write *text* to *path*, creating parent directories as needed.

    Why: every loader-backed fixture places collateral files under tmp_path;
    one line per file keeps each test's setup readable (STD-0001 §7).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _ctx(tmp_path: Path) -> GateContext:
    """Minimal real GateContext for check tests (the test_checks.py precedent).

    Why minimal: the contract under test is what each check reads from the
    workspace — not registry plumbing — so every field gets the cheapest
    real value: Workspace over tmp_path (so docs_dir resolves to
    tmp_path/docs), empty TraceGraph, no specs, empty CodeIndex, RunOptions.
    """
    return GateContext(
        ws=Workspace(tmp_path),
        graph=TraceGraph(),
        specs=[],
        code=CodeIndex(),
        options=RunOptions(),
    )


def _collateral_file(tmp_path: Path, name: str, text: str) -> Path:
    """Write one collateral file under docs/collateral/ (loader path)."""
    path = tmp_path / "docs" / "collateral" / name
    _write(path, text)
    return path


def _entry(
    entry_id: str,
    *,
    tags: list[str] | None = None,
    evidence: str | None = None,
    path: str = "docs/collateral/value-signals.md",
    line: int = 1,
) -> Entry:
    """One entry with the fields ``entry_edges`` reads (DD §2)."""
    fields: dict[str, str | list[str]] = {"id": entry_id}
    if tags is not None:
        fields["tags"] = tags
    if evidence is not None:
        fields["evidence"] = evidence
    return Entry(fields=fields, path=path, line=line)


# Trace: DD-0006 §2
def test_entry_supports_one_edge_per_req_tag_in_tag_order() -> None:
    """A REQ tag member yields one entry_supports edge, tag order, full shape."""
    entries = [_entry("COL-0001", tags=["REQ-0001", "REQ-0002"])]
    edges = entry_edges(entries)
    supports = [e for e in edges if e.type == "entry_supports"]
    assert [(e.frm, e.to) for e in supports] == [
        ("COL-0001", "REQ-0001"),
        ("COL-0001", "REQ-0002"),
    ]
    # The shape pin: file/line are the entry's own loc, dangling stays False
    # (the seeding seam takes edges as given - DD §2, DD-0002 §1 G10).
    for e in supports:
        assert e.file == Path("docs/collateral/value-signals.md")
        assert e.line == 1
        assert e.dangling is False


# Trace: DD-0006 §2
def test_entry_evidence_edge_strips_anchor_from_target() -> None:
    """Evidence 'docs/X.md#anchor' yields one edge whose 'to' drops the anchor."""
    entries = [_entry("COL-0002", evidence="docs/ARCHITECTURE.md#5-gates")]
    edges = entry_edges(entries)
    evidence_edges = [e for e in edges if e.type == "entry_evidence"]
    assert len(evidence_edges) == 1
    e = evidence_edges[0]
    assert (e.frm, e.to) == ("COL-0002", "docs/ARCHITECTURE.md")
    assert e.file == Path("docs/collateral/value-signals.md")
    assert e.line == 1
    assert e.dangling is False


# Trace: DD-0006 §2
def test_evidence_without_anchor_kept_whole() -> None:
    """An anchor-free evidence value is its own 'to', unchanged."""
    edges = entry_edges([_entry("COL-0003", evidence="docs/DD-0006.md")])
    evidence_edges = [e for e in edges if e.type == "entry_evidence"]
    assert [(e.frm, e.to) for e in evidence_edges] == [
        ("COL-0003", "docs/DD-0006.md")
    ]


# Trace: DD-0006 §2
def test_entry_without_evidence_field_yields_no_evidence_edge() -> None:
    """No 'evidence' key -> no entry_evidence edge (tags still produce edges)."""
    edges = entry_edges([_entry("COL-0004", tags=["REQ-0009"])])
    assert [e.type for e in edges] == ["entry_supports"]


# Trace: DD-0006 §2
def test_malformed_id_entries_are_skipped_entirely() -> None:
    """Ids not fully matching COL-<4 digits> produce NO edges of any kind."""
    bad_ids = ["COL-1", "col-0001", "REQ-0001", "junk", "", "COL-00001"]
    entries = [
        _entry(bad, tags=["REQ-0001"], evidence="docs/X.md") for bad in bad_ids
    ]
    # One clean control entry proves the function itself works.
    entries.append(_entry("COL-0007", tags=["REQ-0002"]))
    edges = entry_edges(entries)
    assert [(e.frm, e.to) for e in edges] == [("COL-0007", "REQ-0002")]


# Trace: DD-0006 §2
def test_uc_and_slug_tag_members_yield_no_support_edges() -> None:
    """Only REQ-<4 digits> members become edges; UC ids and slugs are ignored."""
    entries = [_entry("COL-0008", tags=["UC-0003", "REQ-0001", "trace-graph"])]
    edges = entry_edges(entries)
    supports = [e for e in edges if e.type == "entry_supports"]
    assert [(e.frm, e.to) for e in supports] == [("COL-0008", "REQ-0001")]


# Trace: DD-0006 §2
def test_document_order_preserved_across_entries() -> None:
    """Edges follow entry list order; malformed entries drop out silently."""
    entries = [
        _entry("COL-0001", tags=["REQ-0002", "REQ-0001"], line=3),
        _entry("nope", tags=["REQ-0003"]),  # malformed id: skipped
        _entry("COL-0004", tags=["REQ-0004"], evidence="docs/Y.md", line=9),
    ]
    edges = entry_edges(entries)
    supports = [(e.frm, e.to) for e in edges if e.type == "entry_supports"]
    assert supports == [
        ("COL-0001", "REQ-0002"),
        ("COL-0001", "REQ-0001"),
        ("COL-0004", "REQ-0004"),
    ]
    evidence_edges = [(e.frm, e.to, e.line) for e in edges if e.type == "entry_evidence"]
    assert evidence_edges == [("COL-0004", "docs/Y.md", 9)]


# Trace: DD-0006 §2
def test_edges_carry_the_entrys_own_loc_not_a_global_position() -> None:
    """file/line come from the entry itself (HLD-0001 §9.2 rule 3)."""
    entries = [
        _entry("COL-0001", tags=["REQ-0001"], path="docs/collateral/a.md", line=12),
        _entry("COL-0002", tags=["REQ-0002"], path="docs/collateral/b.md", line=77),
    ]
    edges = entry_edges(entries)
    assert [(e.file, e.line) for e in edges] == [
        (Path("docs/collateral/a.md"), 12),
        (Path("docs/collateral/b.md"), 77),
    ]


# Trace: DD-0006 §3.1


def _entry_block(entry_id: str = "COL-0001", **extra: str) -> str:
    """One well-formed loader-backed entry block; *extra* adds/overrides keys.

    Why: the check tests below build real files under tmp_path and let
    ``load_collateral`` parse them — the loader is a frozen dependency
    (DD-0005), so tests pin DD-0006's mapping, not the parser. Defaults
    (id/kind/claim/tags) satisfy the schema; *extra* injects defects or
    optional fields (e.g. ``evidence="docs/missing.md"``).
    """
    fields = {"id": entry_id, "kind": "pro", "claim": "a claim", "tags": "[REQ-0001]"}
    fields.update(extra)
    lines = [f"{key}: {value}" for key, value in fields.items()]
    return "+++\n" + "\n".join(lines) + "\n+++\n"


# Trace: UC-0004
def test_schema_clean_dir_zero_findings(tmp_path: Path) -> None:
    """A valid entry loads clean: the schema check stays silent (DD §3.1)."""
    _collateral_file(tmp_path, "a.md", _entry_block())
    result = DodCollateralSchema().run(_ctx(tmp_path))
    assert result.check_id == "dod.collateral.schema"
    assert result.stage == 7
    assert result.findings == ()


# Trace: UC-0004
def test_schema_one_fail_per_collected_error_verbatim(tmp_path: Path) -> None:
    """Every collected error becomes one FAIL with the DD-0005 text verbatim.

    Why verbatim and hardcoded: DD §3.1 forbids rewording — the expected
    string is written out here (not derived from the loader) so a future
    drift in either layer fails this pin. path/line come from loc split at
    its last ':' (the path contains no colon; the fixture keeps it that way).
    """
    a_path = _collateral_file(
        tmp_path,
        "a.md",
        "+++\nid: COL-0001\nkind: pro\nclaim: a claim\n+++\n",  # no tags key
    )
    result = DodCollateralSchema().run(_ctx(tmp_path))
    expected = Finding(
        check="dod.collateral.schema",
        severity="FAIL",
        path=str(a_path),
        line=1,
        message=(
            f"{a_path}:1: entry 1 is malformed (missing required key 'tags') "
            "— add 'tags: [REQ-NNNN, ...]'"
        ),
        fixable=False,
    )
    assert result.findings == (expected,)


# Trace: UC-0004
def test_schema_loc_none_defensive_shape() -> None:
    """A loc-less error maps to path='', line=None (DD §3.1's defensive row).

    Why the function-level import: ``_schema_finding`` lands with slice f;
    a module-level import of a not-yet-existing name would make this file a
    COLLECTION error, and slice c's discipline is red-behavioural-only
    (DD-0002b lesson, pinned in the index plan). The landed loader always
    sets loc (DD-0005 §6); this row pins the mapping's fallback.
    """
    from dod.collateral_checks import _schema_finding

    finding = _schema_finding(CollateralError("a message without a loc"))
    assert finding.check == "dod.collateral.schema"
    assert finding.path == ""
    assert finding.line is None
    assert finding.message == "a message without a loc"


# Trace: UC-0004
def test_schema_missing_dir_zero_findings_no_crash(tmp_path: Path) -> None:
    """No docs/collateral/ at all: zero findings, no exception (HLD §8.3)."""
    result = DodCollateralSchema().run(_ctx(tmp_path))
    assert result.findings == ()


# Trace: DD-0006 §3.2


def test_evidence_resolvable_no_findings(tmp_path: Path) -> None:
    """An evidence path that exists under the workspace root: silent."""
    _write(tmp_path / "docs" / "reports" / "x.md", "report body\n")
    _collateral_file(
        tmp_path, "a.md", _entry_block(evidence="docs/reports/x.md")
    )
    result = DodCollateralEvidence().run(_ctx(tmp_path))
    assert result.check_id == "dod.collateral.evidence"
    assert result.stage == 7
    assert result.findings == ()


# Trace: UC-0004
def test_evidence_broken_exact_warn_text(tmp_path: Path) -> None:
    """A missing evidence file yields the exact §6 WARN, named by loc (UC-0005 S3)."""
    a_path = _collateral_file(
        tmp_path, "a.md", _entry_block(evidence="docs/missing.md")
    )
    result = DodCollateralEvidence().run(_ctx(tmp_path))
    expected = Finding(
        check="dod.collateral.evidence",
        severity="WARN",
        path=str(a_path),
        line=1,
        message=(
            f"{a_path}:1: evidence does not resolve — 'docs/missing.md' does "
            "not exist in the repo; fix the evidence path or remove the evidence key"
        ),
        fixable=False,
    )
    assert result.findings == (expected,)


# Trace: UC-0004
def test_evidence_anchor_only_difference_resolves(tmp_path: Path) -> None:
    """An anchor is not deep-checked: 'x.md#anchor' resolves when x.md exists."""
    _write(tmp_path / "docs" / "reports" / "x.md", "report body\n")
    _collateral_file(
        tmp_path, "a.md", _entry_block(evidence="docs/reports/x.md#section-2")
    )
    result = DodCollateralEvidence().run(_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0004
def test_evidence_empty_value_warns(tmp_path: Path) -> None:
    """The empty value does not resolve: one WARN with '' as the offending value.

    Why this entry also FAILs schema: ``verified: false`` keeps the entry
    loadable while the schema layer rejects the empty path (DD-0005 §6) —
    this test runs ONLY the evidence check, pinning that '' resolves to
    False (DD §5) without dragging the schema finding in.
    """
    a_path = _collateral_file(
        tmp_path, "a.md", _entry_block(evidence="", verified="false")
    )
    result = DodCollateralEvidence().run(_ctx(tmp_path))
    expected = Finding(
        check="dod.collateral.evidence",
        severity="WARN",
        path=str(a_path),
        line=1,
        message=(
            f"{a_path}:1: evidence does not resolve — '' does not exist in "
            "the repo; fix the evidence path or remove the evidence key"
        ),
        fixable=False,
    )
    assert result.findings == (expected,)


# Trace: UC-0004
def test_evidence_missing_dir_no_findings(tmp_path: Path) -> None:
    """No collateral dir: nothing to resolve, no findings, no crash."""
    result = DodCollateralEvidence().run(_ctx(tmp_path))
    assert result.findings == ()


# Trace: DD-0006 §3.3


def _req_artifact(tmp_path: Path, req_id: str) -> Path:
    """Write a healthy REQ artifact (id front-matter) under docs/."""
    path = tmp_path / "docs" / f"{req_id}.md"
    _write(path, f"---\nid: {req_id}\n---\nbody text\n")
    return path


# Trace: UC-0004
def test_tag_resolve_all_resolving_no_findings(tmp_path: Path) -> None:
    """Every REQ tag member exists as an artifact: silent."""
    _req_artifact(tmp_path, "REQ-0001")
    _collateral_file(tmp_path, "a.md", _entry_block())
    result = DodCollateralTagResolve().run(_ctx(tmp_path))
    assert result.check_id == "dod.collateral.tag-resolve"
    assert result.stage == 7
    assert result.findings == ()


# Trace: UC-0004
def test_tag_resolve_dangling_exact_fail_per_member(tmp_path: Path) -> None:
    """Each dangling REQ member is one FAIL, in entry-then-tag order (DD §3.3)."""
    _req_artifact(tmp_path, "REQ-0001")
    a_path = _collateral_file(
        tmp_path, "a.md", _entry_block(tags="[REQ-0001, REQ-0099, REQ-0098]")
    )
    docs_dir = tmp_path / "docs"
    result = DodCollateralTagResolve().run(_ctx(tmp_path))
    expected = tuple(
        Finding(
            check="dod.collateral.tag-resolve",
            severity="FAIL",
            path=str(a_path),
            line=1,
            message=(
                f"{a_path}:1: tag '{tag}' does not resolve to an existing REQ "
                f"— create {docs_dir}/{tag}.md or correct the tag"
            ),
            fixable=False,
        )
        for tag in ("REQ-0099", "REQ-0098")  # tag order, not sorted order
    )
    assert result.findings == expected


# Trace: UC-0004
def test_tag_resolve_uc_and_slug_members_ignored(tmp_path: Path) -> None:
    """UC ids and feature slugs are not checked (DD §3.3 — REQ members only)."""
    _req_artifact(tmp_path, "REQ-0001")
    _collateral_file(
        tmp_path, "a.md", _entry_block(tags="[UC-0003, trace-graph, REQ-0001]")
    )
    result = DodCollateralTagResolve().run(_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0004
def test_tag_resolve_degraded_req_treated_as_absent(tmp_path: Path) -> None:
    """A REQ file with malformed front-matter (type '') does not count (DD §4).

    Why: the pinned REQ-id query keeps only ``a.type == "REQ"``; a degraded
    file carries ``""`` and never matches, so its serial stays dangling here
    (the defect itself is FM001's finding — no double jeopardy).
    """
    degraded = tmp_path / "docs" / "REQ-0099.md"
    _write(degraded, "---\nid: [oops\n---\nbody text\n")
    a_path = _collateral_file(
        tmp_path, "a.md", _entry_block(tags="[REQ-0099]")
    )
    result = DodCollateralTagResolve().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.severity == "FAIL"
    assert "tag 'REQ-0099' does not resolve" in finding.message
    assert finding.path == str(a_path)
    assert finding.line == 1


# Trace: DD-0006 §3.5


def test_empty_file_with_entries_no_findings(tmp_path: Path) -> None:
    """A file yielding entries: the empty check stays silent."""
    _collateral_file(tmp_path, "a.md", _entry_block())
    result = DodCollateralEmpty().run(_ctx(tmp_path))
    assert result.check_id == "dod.collateral.empty"
    assert result.stage == 7
    assert result.findings == ()


# Trace: UC-0004
def test_empty_prose_only_file_exact_warn(tmp_path: Path) -> None:
    """A file with no '+++' blocks yields the exact HLD-0002 §8.2 WARN."""
    a_path = _collateral_file(tmp_path, "a.md", "just prose, no blocks at all\n")
    result = DodCollateralEmpty().run(_ctx(tmp_path))
    expected = Finding(
        check="dod.collateral.empty",
        severity="WARN",
        path=str(a_path),
        line=None,
        message=(
            f"{a_path}: no collateral entries found — if entries exist, check "
            "the '+++' fences; otherwise delete the file"
        ),
        fixable=False,
    )
    assert result.findings == (expected,)


# Trace: UC-0004
def test_empty_all_blocks_malformed_coexists_with_schema_fails(tmp_path: Path) -> None:
    """Zero-entry file: the WARN fires AND schema FAILs name the defects (§3.5).

    Why an unclosed fence: a block that never closes produces a PARSE error
    and zero entries (the test_collateral.py UNCLOSED precedent); the pinned
    reading (approved 2026-12-21, #30) is that the two checks coexist —
    schema names the defects, empty names the silence.
    """
    _collateral_file(
        tmp_path,
        "a.md",
        "+++\nid: COL-0001\nkind: pro\nclaim: a claim\ntags: [REQ-0001]\n",  # never closed
    )
    ctx = _ctx(tmp_path)
    empty = DodCollateralEmpty().run(ctx)
    schema = DodCollateralSchema().run(ctx)
    assert len(empty.findings) == 1
    assert empty.findings[0].severity == "WARN"
    assert "no collateral entries found" in empty.findings[0].message
    assert len(schema.findings) == 1
    assert schema.findings[0].severity == "FAIL"
    assert "never closed" in schema.findings[0].message


# Trace: UC-0004
def test_empty_sorted_glob_order(tmp_path: Path) -> None:
    """Two zero-entry files: findings follow sorted glob order (a before b).

    Why written b-first: creation order must NOT leak into finding order —
    the glob is sorted (HLD-0001 §9.2: directory order never leaks).
    """
    b_path = _collateral_file(tmp_path, "b.md", "prose only\n")
    a_path = _collateral_file(tmp_path, "a.md", "prose only\n")
    result = DodCollateralEmpty().run(_ctx(tmp_path))
    assert [f.path for f in result.findings] == [str(a_path), str(b_path)]


# Trace: DD-0006 §3.4 (UC-0004 S4 anchor: a silent feature is flagged)


class _FakeSource:
    """Structural TraceSource: cited id -> [(file, line)] (DD-0002 §1).

    Why hand-rolled: the TraceSource protocol is structural (a `traces`
    dict), and DD §8 pins exactly this fixture shape — a fake source
    injected via ``graph.build(ws, trace_sources=[fake])`` produces the
    code edges without a CLI and without scanning real code.
    """

    def __init__(self, traces: dict[str, list[tuple[Path, int]]]) -> None:
        self.traces = traces


def _artifact(tmp_path: Path, name: str, extra_front: str = "") -> Path:
    """Write one healthy artifact with optional extra front-matter fields."""
    path = tmp_path / "docs" / f"{name}.md"
    _write(path, f"---\nid: {name}\n{extra_front}---\nbody text\n")
    return path


def _coverage_ctx(
    tmp_path: Path,
    traces: dict[str, list[tuple[Path, int]]],
    files: list[Path],
) -> GateContext:
    """A GateContext whose graph carries the fake source's code edges.

    Why build over seeding: the field edges (DD ``hld:``, HLD ``req:``)
    come from the artifact walk inside ``build``; only the code edges need
    the fake source. The graph's kind lookup then classifies each cited id
    from the artifact table (DD-0001.md present -> kind DD -> legal
    code_implements_dd pair, trace.py's _trace_source_type).
    """
    ws = Workspace(tmp_path)
    graph = TraceGraph()
    graph.build(ws, trace_sources=[_FakeSource(traces)])
    return GateContext(
        ws=ws,
        graph=graph,
        specs=[],
        code=CodeIndex(files=files),
        options=RunOptions(),
    )


def _integrated_chain(
    tmp_path: Path, req_id: str, dd_id: str, hld_id: str
) -> tuple[list[Path], dict[str, list[tuple[Path, int]]]]:
    """Write REQ/DD/HLD artifacts for one code->DD->HLD->REQ chain.

    Returns (files, traces): the single code file and the fake source's
    traces dict citing *dd_id* from it. The chain's edges exist once the
    graph builds: code_implements_dd (code->DD), dd_details_hld (DD->HLD
    via ``hld:``), hld_fulfills_req (HLD->REQ via ``req:``).
    """
    _artifact(tmp_path, req_id)
    _artifact(tmp_path, dd_id, extra_front=f"hld: {hld_id}\n")
    _artifact(tmp_path, hld_id, extra_front=f"req: {req_id}\n")
    code_file = tmp_path / "src" / "feature.py"
    return [code_file], {dd_id: [(code_file, 1)]}


# Trace: UC-0004
def test_coverage_integrated_and_covered_no_findings(tmp_path: Path) -> None:
    """A covered integrated REQ is silent (DD §3.4's pass case)."""
    files, traces = _integrated_chain(tmp_path, "REQ-0002", "DD-0001", "HLD-0001")
    _collateral_file(
        tmp_path, "a.md", _entry_block("COL-0001", tags="[REQ-0002]")
    )
    result = DodCollateralCoverage().run(
        _coverage_ctx(tmp_path, traces, files)
    )
    assert result.check_id == "dod.collateral.coverage"
    assert result.stage == 7
    assert result.findings == ()


# Trace: UC-0004
def test_coverage_integrated_uncovered_exact_warn(tmp_path: Path) -> None:
    """An integrated REQ with no entry yields the exact §6 WARN (UC-0004 S4).

    Why a collateral dir WITH an entry for another REQ: the check must not
    confuse "entries exist" with "this REQ is covered" — only the tag set
    counts. path is the REQ artifact's path, line=None (§6).
    """
    files, traces = _integrated_chain(tmp_path, "REQ-0002", "DD-0001", "HLD-0001")
    _collateral_file(
        tmp_path, "a.md", _entry_block("COL-0001", tags="[REQ-0001]")
    )
    req_path = tmp_path / "docs" / "REQ-0002.md"  # the chain wrote it already
    docs_dir = tmp_path / "docs"
    result = DodCollateralCoverage().run(
        _coverage_ctx(tmp_path, traces, files)
    )
    expected = Finding(
        check="dod.collateral.coverage",
        severity="WARN",
        path=str(req_path),
        line=None,
        message=(
            f"REQ-0002 has no collateral entries — the feature is integrated "
            f"but no value signal was captured; add an entry to "
            f"{docs_dir}/collateral/ tagging REQ-0002"
        ),
        fixable=False,
    )
    assert result.findings == (expected,)


# Trace: UC-0004
def test_coverage_missing_dir_flags_every_integrated_req(tmp_path: Path) -> None:
    """No collateral dir at all: every integrated REQ is flagged, no crash.

    Why this matters (HLD-0002 §8.3): absence of evidence is a finding, not
    an exception — a fresh repo with integrated code and zero collateral
    files gets the full list, not a silent pass.
    """
    files, traces = _integrated_chain(tmp_path, "REQ-0003", "DD-0002", "HLD-0002")
    files2, traces2 = _integrated_chain(tmp_path, "REQ-0002", "DD-0001", "HLD-0001")
    # Both chains cite from the SAME code file path — merge traces and files.
    merged_traces = {**traces, **traces2}
    merged_files = sorted(set(files + files2))
    result = DodCollateralCoverage().run(
        _coverage_ctx(tmp_path, merged_traces, merged_files)
    )
    assert [f.message.split(" ")[0] for f in result.findings] == [
        "REQ-0002",
        "REQ-0003",
    ]  # sorted by REQ id (HLD-0001 §9.2)
    assert all(f.severity == "WARN" for f in result.findings)


# Trace: UC-0004
def test_coverage_no_code_edges_vacuous_pass(tmp_path: Path) -> None:
    """No source files at all: integrated is empty, so no findings (DD §3.4).

    Why vacuous rather than "everything uncovered": the pinned query walks
    ctx.code.files() — with no code files there are no seeds, and the
    current DD-0004 CLI state injects no TraceSource either. That wiring is
    DD-0004's call site (recorded, not blocked).
    """
    _artifact(tmp_path, "REQ-0002")
    result = DodCollateralCoverage().run(_coverage_ctx(tmp_path, {}, []))
    assert result.findings == ()


# Trace: UC-0004
def test_coverage_dangling_req_mention_excluded(tmp_path: Path) -> None:
    """A chain reaching a REQ with no artifact is not 'integrated' (DD §4).

    Why the membership filter: the pinned query keeps only ids fully
    matching REQ-\\d{4} AND present in the REQ-id set — a dangling mention
    (REQ-9999 cited but no REQ-9999.md) would otherwise invent a finding
    for a requirement nobody wrote.
    """
    _artifact(tmp_path, "DD-0001", extra_front="hld: HLD-0001\n")
    _artifact(tmp_path, "HLD-0001", extra_front="req: REQ-9999\n")
    # No REQ-9999.md on purpose.
    code_file = tmp_path / "src" / "feature.py"
    result = DodCollateralCoverage().run(
        _coverage_ctx(tmp_path, {"DD-0001": [(code_file, 1)]}, [code_file])
    )
    assert result.findings == ()


# Trace: UC-0004
def test_coverage_findings_sorted_by_req_id(tmp_path: Path) -> None:
    """Two uncovered integrated REQs: findings sorted by REQ id, not citation order."""
    files, traces = _integrated_chain(tmp_path, "REQ-0003", "DD-0003", "HLD-0003")
    files2, traces2 = _integrated_chain(tmp_path, "REQ-0001", "DD-0001", "HLD-0001")
    merged = {**traces, **traces2}
    result = DodCollateralCoverage().run(
        _coverage_ctx(tmp_path, merged, sorted(set(files + files2)))
    )
    assert [f.message.split(" ")[0] for f in result.findings] == [
        "REQ-0001",
        "REQ-0003",
    ]


# Trace: DD-0006 §7


def test_register_registers_five_unique_ids() -> None:
    """register_collateral_checks lands the five canonical ids, once each."""
    register_collateral_checks()
    ids = [check.id for check in registry()]
    assert sorted(ids) == [
        "dod.collateral.coverage",
        "dod.collateral.empty",
        "dod.collateral.evidence",
        "dod.collateral.schema",
        "dod.collateral.tag-resolve",
    ]


# Trace: UC-0004
def test_register_double_raises_duplicate() -> None:
    """A second registration of the same ids raises DuplicateCheckError (DD-0003 §1)."""
    register_collateral_checks()
    with pytest.raises(DuplicateCheckError):
        register_collateral_checks()


# Trace: DD-0006 §8 (determinism row)


def test_determinism_two_runs_identical_findings(tmp_path: Path) -> None:
    """Two runs over one fixture tree produce identical finding lists (DD §8).

    Why one tree with every defect kind at once: ordering leaks (dict/set
    iteration, glob order, tag order) show up as cross-run differences
    under mixed inputs, and each check must be reproducible in isolation.
    """
    _req_artifact(tmp_path, "REQ-0001")
    _collateral_file(
        tmp_path,
        "b.md",
        _entry_block("COL-0002", tags="[REQ-0099, UC-0003]", evidence="docs/gone.md"),
    )
    _collateral_file(tmp_path, "a.md", "+++\nid: COL-0003\nkind: pro\n+++\n")
    _collateral_file(tmp_path, "c.md", "prose only\n")
    ctx = _ctx(tmp_path)
    checks = (
        DodCollateralSchema(),
        DodCollateralEvidence(),
        DodCollateralTagResolve(),
        DodCollateralEmpty(),
    )
    first = [check.run(ctx) for check in checks]
    second = [check.run(ctx) for check in checks]
    assert first == second
    # Sanity: the fixture tree actually exercises the defects — a.md is
    # missing 'claim' AND 'tags' (2 schema FAILs), b.md has a broken evidence
    # path (1 WARN) and a dangling REQ tag (1 FAIL), c.md is prose-only
    # (1 empty WARN). a.md's blocks still parse, so it yields no empty WARN.
    assert [len(r.findings) for r in first] == [2, 1, 1, 1]
