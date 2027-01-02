# Trace: UC-0001, UC-0002, UC-0003
"""Failing tests for the root-only substrate checks — DD-0003 §3, §5, §6.

Why: TC001 (`dod.code.trace-public`) and RL001's two graduated classes
(`dod.role.schema` WARN, `dod.role.manifest` FAIL) need only the workspace
root and the code index, so slice g lands them first; slice h appends part 2
to this file. Red must be behavioural: the slice-b stubs' NotImplementedError
surfacing in test bodies, never an import or collection error
(DD-0001e/DD-0002c precedent). Checks are exercised by direct instantiation
(`CheckClass().run(ctx)`) — the full-registry path is slice i's smoke test.

The id/severity/stage pins are green by design: slice b made those attributes
REAL (§3: "the id/severity/stage attributes are REAL"), and §6 makes the exact
canonical ids/severities the public contract to assert.

Scenario coverage: @UC-0001 (gate pass/fail), @UC-0002 (trace checks), and
@UC-0003 (registry smoke) — DD-0003 §6 names these as the spec anchors for
the check suite.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from gherkin.errors import CompositeParserException
from gherkin.parser import Parser

from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import _REGISTRY, GateContext, RunOptions, registry
from dod.gates.checks import (
    _TRACE_PUBLIC_SEVERITY,
    DodCodeTracePublic,
    DodDesignDdPerHld,
    DodDesignHldPerReq,
    DodFmDegraded,
    DodFmLoad,
    DodGraphOrphan,
    DodIdIntegrity,
    DodIndexDrift,
    DodIndexExpected,
    DodIndexSentinel,
    DodRoleManifest,
    DodRoleSchema,
    DodSpecFilePerUc,
    DodSpecParse,
    DodTraceDangling,
    DodTraceSelfEdge,
    DodUcCoverage,
    DodUcNoReq,
    register_all,
)
from dod.index import sync_index
from dod.trace import TraceGraph


def _write(path: Path, text: str) -> None:
    """Write *text* to *path*, creating parent directories as needed.

    Why: fixtures place code files and role manifests under tmp_path; the
    helper keeps each test's setup to one line per file (STD-0001 §7: tmp_path
    only, the repo tree is never touched).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _ctx(tmp_path: Path, *, code: CodeIndex | None = None) -> GateContext:
    """Build a REAL GateContext for direct-instantiation check tests (DD-0003 §1).

    Why minimal: the contract under test is what each check reads from the
    workspace and the code index — not registry plumbing — so every field gets
    the cheapest real value that constructs: Workspace over tmp_path, empty
    TraceGraph, no specs, the caller's CodeIndex (empty by default), RunOptions.
    """
    return GateContext(
        ws=Workspace(tmp_path),
        graph=TraceGraph(),
        specs=[],
        code=CodeIndex() if code is None else code,
        options=RunOptions(),
    )


def _scanned_ctx(tmp_path: Path) -> GateContext:
    """A GateContext whose CodeIndex is a real scan of the tmp tree.

    Why a real scan: TC001's def pass runs over ctx.code.files(), so the
    fixture's code files must be discovered by the production scanner — a
    hand-built index would bypass the contract under test (§3, G11).
    """
    return _ctx(tmp_path, code=CodeIndex.scan(tmp_path))


# Why this shape: HLD-0001 §6 is "the format the checker validates" —
# agentskills front-matter (name, description) plus the dod: block exactly as
# §6 shows it. The block sits after the front-matter because §2.1's
# front-matter subset has no nesting; slice i's parser must read this shape.
_VALID_ROLE = """\
---
name: implementer
description: Implement one module from its approved DD, inside the task's write scope.
---

dod:
  stage: 3
  may_touch: ["docs/UC-*", "specs/*"]
  forbidden: ["src/**", "tests/**"]
  produces: ["specs/UC-*.feature"]
"""


# ------------------------------------------------- TC001: dod.code.trace-public pins


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_pins_id_severity_stage() -> None:
    # Why: §6 — check ids/severities are the public contract. The severity is
    # asserted via the module constant, never the literal: §3's planned
    # WARN→FAIL flip is a one-line change to _TRACE_PUBLIC_SEVERITY alone, and
    # this pin must not fight it.
    assert DodCodeTracePublic.id == "dod.code.trace-public"
    assert DodCodeTracePublic.severity == _TRACE_PUBLIC_SEVERITY
    assert DodCodeTracePublic.stage == 6


# ------------------------------------------------- TC001: the def-level window (§3, G11)


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_def_with_trace_in_window_has_no_finding(tmp_path: Path) -> None:
    # Why: §3's happy path — a public def with a `# Trace:` comment within the
    # 3 preceding lines passes.
    _write(
        tmp_path / "src" / "mod.py",
        "# Trace: UC-0002\ndef run():\n    pass\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_def_without_trace_is_flagged(tmp_path: Path) -> None:
    # Why: §3 — a public def with no Trace comment in the 3 preceding lines
    # gets one finding (§9.3: file:line, the def, the next step).
    _write(tmp_path / "src" / "mod.py", "def run():\n    pass\n")
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.code.trace-public"
    assert finding.severity == _TRACE_PUBLIC_SEVERITY
    assert finding.path.endswith("mod.py")
    assert finding.line == 1
    assert "run" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_trace_exactly_three_lines_above_passes(tmp_path: Path) -> None:
    # Why: §3's window boundary — "the literal 3 preceding lines" is inclusive:
    # a Trace comment 3 lines above the def is still in the window.
    _write(
        tmp_path / "src" / "mod.py",
        "# Trace: UC-0002\nx = 1\ny = 2\ndef run():\n    pass\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_trace_four_lines_above_is_flagged(tmp_path: Path) -> None:
    # Why: the other side of the boundary — a Trace comment 4 lines above is
    # outside the literal 3-line window, so the def is still flagged.
    _write(
        tmp_path / "src" / "mod.py",
        "# Trace: UC-0002\nx = 1\ny = 2\nz = 3\ndef run():\n    pass\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert len(result.findings) == 1
    assert result.findings[0].line == 5


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_private_def_is_not_flagged(tmp_path: Path) -> None:
    # Why: G11 — public means the name is not `_`-prefixed; private defs need
    # no Trace comment (§3).
    _write(
        tmp_path / "src" / "mod.py",
        "def _helper():\n    pass\n\nclass _Hidden:\n    pass\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_ts_function_and_class_are_flagged(tmp_path: Path) -> None:
    # Why: G11 — ts/js `function`/`class` defs get the same check-local def
    # pass as python; each untraced one is flagged.
    _write(
        tmp_path / "src" / "mod.ts",
        "function alpha(): void {}\n\nclass Beta {}\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert len(result.findings) == 2
    messages = [finding.message for finding in result.findings]
    assert any("alpha" in message for message in messages)
    assert any("Beta" in message for message in messages)


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_js_trace_comment_counts(tmp_path: Path) -> None:
    # Why: §3 — the check reads the same 3-line window regardless of comment
    # style; a `// Trace:` above a js def satisfies it (and pins the export
    # function variant passing).
    _write(
        tmp_path / "src" / "mod.js",
        "// Trace: UC-0002\nexport function gamma(): void {}\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_export_variants_are_flagged(tmp_path: Path) -> None:
    # Why: G11 — the `export` variants of function/class are public defs too,
    # flagged the same way.
    _write(
        tmp_path / "src" / "mod.js",
        "export function delta(): void {}\n\nexport class Epsilon {}\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert len(result.findings) == 2
    messages = [finding.message for finding in result.findings]
    assert any("delta" in message for message in messages)
    assert any("Epsilon" in message for message in messages)


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_init_py_is_excluded(tmp_path: Path) -> None:
    # Why: §3/G11 — `__init__.py` is excluded from TC001's def pass (the HLD
    # `dod.code.trace` precedent), so its untraced public defs stay silent even
    # though the scanner indexes the file.
    _write(tmp_path / "pkg" / "__init__.py", "def untraced():\n    pass\n")
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_empty_code_index_has_no_findings(tmp_path: Path) -> None:
    # Why: §5 — a docs-only repo has an empty CodeIndex (the zero-argument
    # call yields it); TC001 finds nothing and does not crash — the
    # "no code files" WARN is report-side.
    result = DodCodeTracePublic().run(_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_public_dodignore_listed_file_never_scanned(tmp_path: Path) -> None:
    # Why: G12 — .dodignore has exactly one reader (the scanner); a listed
    # file never enters ctx.code.files(), so its untraced defs produce no
    # TC001 findings while the unlisted file's do.
    _write(tmp_path / ".dodignore", "vendor/*\n")
    _write(tmp_path / "vendor" / "gen.py", "def generated():\n    pass\n")
    _write(tmp_path / "src" / "kept.py", "def kept():\n    pass\n")
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert len(result.findings) == 1
    assert result.findings[0].path.endswith("kept.py")


# ------------------------------------------------- RL001: graduated role classes (§3) pins


# Trace: UC-0001, UC-0002, UC-0003
def test_role_schema_pins_id_severity_stage() -> None:
    # Why: §6/§3 — `dod.role.schema` is HLD-0001 §6's existing id, kept
    # operative by the 2026-12-20 graduated ruling; §6 makes it public contract.
    assert DodRoleSchema.id == "dod.role.schema"
    assert DodRoleSchema.severity == "WARN"
    assert DodRoleSchema.stage == 1


# Trace: UC-0001, UC-0002, UC-0003
def test_role_manifest_pins_id_severity_stage() -> None:
    # Why: §3/§10 — `dod.role.manifest` is the coined structural FAIL id; §6
    # makes the exact id/severity the public contract.
    assert DodRoleManifest.id == "dod.role.manifest"
    assert DodRoleManifest.severity == "FAIL"
    assert DodRoleManifest.stage == 1


# Trace: UC-0001, UC-0002, UC-0003
def test_role_valid_manifest_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — a well-formed SKILL.md in HLD-0001 §6's exact shape
    # produces no findings from either graduated class.
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", _VALID_ROLE)
    ctx = _ctx(tmp_path)
    assert DodRoleSchema().run(ctx).findings == ()
    assert DodRoleManifest().run(ctx).findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_role_schema_unknown_key_is_one_warn(tmp_path: Path) -> None:
    # Why: HLD-0001 §6's verbatim rule — "No other `dod:` keys (unknown key →
    # WARN `dod.role.schema`)"; the 2026-12-20 ruling keeps this the soft class
    # (§3). The WARN names file, key, offending value, next step (§9.3).
    text = _VALID_ROLE.replace("  produces:", "  verbosity: chatty\n  produces:")
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleSchema().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.role.schema"
    assert finding.severity == "WARN"
    assert finding.path.endswith("SKILL.md")
    assert "verbosity" in finding.message
    assert "chatty" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_role_manifest_missing_required_key_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 — structural malformation: a `dod:` block without the required
    # `stage` key is malformed (every stage rule presupposes the key's presence).
    text = _VALID_ROLE.replace("  stage: 3\n", "")
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleManifest().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.role.manifest"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("SKILL.md")
    assert "stage" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_role_manifest_stage_out_of_range_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 — `stage` outside 0-8 is structural malformation (AGENTS.md §5's
    # stages end at 8; 9 is outside). One FAIL naming the rule broken.
    text = _VALID_ROLE.replace("  stage: 3\n", "  stage: 9\n")
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleManifest().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.role.manifest"
    assert finding.severity == "FAIL"
    assert "stage" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_role_manifest_stage_non_int_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 — a non-int `stage` is structural malformation; both the stage
    # filter and the containment whitelist need an int.
    text = _VALID_ROLE.replace("  stage: 3\n", "  stage: three\n")
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleManifest().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.role.manifest"
    assert finding.severity == "FAIL"
    assert "stage" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_role_manifest_stage_upper_bound_is_valid(tmp_path: Path) -> None:
    # Why: §3 — the range is inclusive ("outside 0-8"): stage 8 is the boundary
    # and a well-formed manifest carrying it must not be flagged.
    text = _VALID_ROLE.replace("  stage: 3\n", "  stage: 8\n")
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleManifest().run(_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_role_manifest_may_touch_not_a_list_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 — `may_touch` must be a list; a bare scalar is structural
    # malformation (the harness-side containment whitelist is generated from it).
    text = _VALID_ROLE.replace(
        '  may_touch: ["docs/UC-*", "specs/*"]\n', "  may_touch: docs/UC-*\n"
    )
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleManifest().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.role.manifest"
    assert finding.severity == "FAIL"
    assert "may_touch" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_role_manifest_forbidden_not_a_list_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 — `forbidden` must be a list too; the belt-and-braces statement
    # is only meaningful as a list of globs.
    text = _VALID_ROLE.replace(
        '  forbidden: ["src/**", "tests/**"]\n', "  forbidden: src/**\n"
    )
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleManifest().run(_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.role.manifest"
    assert finding.severity == "FAIL"
    assert "forbidden" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_role_no_roles_dir_has_no_findings(tmp_path: Path) -> None:
    # Why: §5's missing-code-dir row mirrored for roles — the repo itself has
    # no roles/ yet ("roles deferred", DD-0002); with no directory, both
    # classes find nothing and do not crash.
    ctx = _ctx(tmp_path)
    assert DodRoleSchema().run(ctx).findings == ()
    assert DodRoleManifest().run(ctx).findings == ()


def _h1_ctx(
    tmp_path: Path, *, build: bool = True,
    ignore: tuple[str, ...] = (), fix: bool = False,
) -> GateContext:
    """A GateContext whose Workspace scans real artifacts under tmp_path/docs.

    Why separate from _ctx: the h1a checks (FM001/FM002/ID001) read the
    artifact layer, so fixtures place real files under docs/ and the
    production loader walks them. build=True runs the real TraceGraph build
    (DD-0003 §1's shape); build=False skips it for fixtures the build would
    reject before any check runs, so the finding can only come from the check
    — never from the fixture (DD-0003 §5's crash channel is not the contract).

    ignore/fix extend for h2: ORP001's exclusions consume
    ctx.code.ignore (G12 single reader); IX002's WARN trigger is
    RunOptions.fix (§3).
    """
    ws = Workspace(tmp_path)
    graph = TraceGraph()
    if build:
        graph.build(ws)
    return GateContext(ws=ws, graph=graph, specs=ws.all_specs(),
                       code=CodeIndex(ignore=ignore),
                       options=RunOptions(fix=fix))


# ------------------------------------------------- h1a pins: FM001/FM002/ID001 id/severity/stage (§3)


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_load_pins_id_severity_stage() -> None:
    # Why: §6/§3 — `dod.fm.load` is the canonical id; §3 (amended e035f6e)
    # fixes FAIL severity and stage None: the load channel runs at every stage.
    assert DodFmLoad.id == "dod.fm.load"
    assert DodFmLoad.severity == "FAIL"
    assert DodFmLoad.stage is None


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_degraded_pins_id_severity_stage() -> None:
    # Why: §3/§6 — `dod.fm.degraded` is the coined companion id (FM002);
    # WARN severity, stage None (§3's WA001 degraded channel).
    assert DodFmDegraded.id == "dod.fm.degraded"
    assert DodFmDegraded.severity == "WARN"
    assert DodFmDegraded.stage is None


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_pins_id_severity_stage() -> None:
    # Why: §3/§10 — `dod.id.integrity` is the coined id (ID001); severity
    # FAIL by human ruling 2026-12-19 (gap G14); stage None per G9 (the
    # run_all equality filter cannot represent a stage range).
    assert DodIdIntegrity.id == "dod.id.integrity"
    assert DodIdIntegrity.severity == "FAIL"
    assert DodIdIntegrity.stage is None


# ------------------------------------------------- FM001: dod.fm.load — the ws.problems channel (§3 amended, G6)


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_load_clean_workspace_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — a well-formed block loads cleanly; the loader
    # records nothing in ws.problems, so FM001 stays silent.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodFmLoad().run(_h1_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_load_missing_id_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 (amended e035f6e, G6) — the loader never propagates
    # FrontMatterError: hard defects are caught during the ws.all_artifacts()
    # walk and recorded in Workspace.problems (DD-0001's documented channel),
    # and FM001 consumes that channel — one FAIL per recorded defect, naming
    # file + cause. AR002: front matter without an id.
    _write(tmp_path / "docs" / "REQ-0002.md", "---\ntitle: x\n---\nbody\n")
    result = DodFmLoad().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.fm.load"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0002.md")
    assert "REQ-0002" in finding.message
    assert "id" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_load_dirty_id_is_one_fail(tmp_path: Path) -> None:
    # Why: §3's other hard-defect class, AR003: an id outside the grammar
    # `[A-Za-z][A-Za-z0-9_-]*` ("0001" starts with a digit). Same
    # ws.problems channel as AR002 — one FAIL naming file + cause, with the
    # offending content in the message (§9.3). build=False: the DD-0001
    # loader propagates InvalidId through the artifact walk instead of
    # recording it, so the fixture must not walk before run() — the loader
    # gap is DD-0001's to close, not this slice's to improvise around.
    _write(tmp_path / "docs" / "REQ-0003.md", "---\nid: 0001\n---\nb\n")
    result = DodFmLoad().run(_h1_ctx(tmp_path, build=False))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.fm.load"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0003.md")
    assert "0001" in finding.message


# ------------------------------------------------- FM002: dod.fm.degraded — the WA001 channel (§3, §4)


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_degraded_malformed_block_is_one_fixable_warn(tmp_path: Path) -> None:
    # Why: §3 — a malformed-but-present block is WA001's degraded channel,
    # FM002's, not FM001's: load_artifact returns the file with
    # degraded=True and one WA001 warning, and FM002 reads
    # Artifact.warnings/degraded. §4 makes degraded front matter fixable
    # ("synthesize block"), so the finding is flagged fixable and the
    # message names the file + the fix command (§3; §9.3's next step).
    _write(tmp_path / "docs" / "REQ-0004.md", "---\nid REQ-0001\n---\nbody\n")
    result = DodFmDegraded().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.fm.degraded"
    assert finding.severity == "WARN"
    assert finding.path.endswith("REQ-0004.md")
    assert "REQ-0004" in finding.message
    assert "--fix" in finding.message
    assert finding.fixable


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_degraded_plain_doc_without_block_is_not_degraded(tmp_path: Path) -> None:
    # Why: §3 — WA001 fires only on malformed-but-present blocks; a plain
    # document with no front-matter block at all is not degraded, so FM002
    # stays silent. (Its missing id is FM001's channel, not this class's.)
    _write(tmp_path / "docs" / "REQ-0005.md", "Just body text, no front matter.\n")
    result = DodFmDegraded().run(_h1_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_fm_degraded_clean_workspace_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — a well-formed block is not degraded; no finding.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodFmDegraded().run(_h1_ctx(tmp_path))
    assert result.findings == ()


# ------------------------------------------------- ID001: dod.id.integrity — uniqueness, stem match, padding (§3, G9/G14)


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_stem_mismatch_is_one_fail(tmp_path: Path) -> None:
    # Why: §3's filename↔id rule — the artifact stem must equal the
    # front-matter id; docs/REQ-0002.md carrying id REQ-0001 breaks it.
    # One FAIL naming the file + the expected id (§9.3).
    _write(tmp_path / "docs" / "REQ-0002.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.id.integrity"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0002.md")
    assert "REQ-0002" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_duplicate_id_is_one_fail(tmp_path: Path) -> None:
    # Why: §3's per-kind uniqueness — two artifacts claiming id REQ-0001.
    # The fixture isolates the collision rule: both stems match their id and
    # both are zero-padded, so uniqueness is the ONLY broken rule (§3: FAIL
    # per broken id rule — an incidental second violation would make this
    # one-finding pin contract-inconsistent). Subdirectory placement because
    # two files cannot share a stem in one directory. build=False:
    # TraceGraph.build raises TraceBuildError on duplicate ids, so the
    # finding must come from the check, not the fixture.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "sub" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path, build=False))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.id.integrity"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0001.md")
    assert "REQ-0001" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_unpadded_id_is_one_fail(tmp_path: Path) -> None:
    # Why: §3's zero-padding rule — ids are 4-digit zero-padded (REQ-0001,
    # not REQ-1); docs/REQ-1.md with id REQ-1 loads fine, so the broken
    # format is ID001's to surface: one FAIL naming the offending id.
    _write(tmp_path / "docs" / "REQ-1.md", "---\nid: REQ-1\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.id.integrity"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-1.md")
    assert "REQ-1" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_clean_workspace_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — unique, stem-matched, zero-padded ids produce no
    # findings.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path))
    assert result.findings == ()


# --- ID001 hub-doc exemption: pair (docs-root ARCHITECTURE.md, id ARCH-0001) — #38, DD-0003 §3/§10 ---


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_hub_doc_exempt_is_no_fail(tmp_path: Path) -> None:
    # Why: §3's hub-doc exemption (ruling 2026-12-26, §10 entry; issue #38) —
    # rule 2's stem==id match does not apply to the pair (docs-root
    # ARCHITECTURE.md, id ARCH-0001). The fixture mirrors the real hub shape
    # (stem ARCHITECTURE, id ARCH-0001, zero-padded, unique), so the
    # exemption is the only reason this workspace can be silent.
    _write(tmp_path / "docs" / "ARCHITECTURE.md", "---\nid: ARCH-0001\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_exemption_does_not_leak_to_other_id_on_hub_name(tmp_path: Path) -> None:
    # Why: the exemption binds BOTH sides of the pair (§3/§10) — it is not a
    # filename whitelist: ARCHITECTURE.md carrying any other id still FAILs
    # rule 2. One FAIL naming the file + the id found on it (§9.3).
    _write(tmp_path / "docs" / "ARCHITECTURE.md", "---\nid: DD-9999\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.id.integrity"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("ARCHITECTURE.md")
    assert "DD-9999" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_exempt_id_at_other_path_still_fails(tmp_path: Path) -> None:
    # Why: the exemption is path-bound, not id-bound (§3/§10) — id ARCH-0001
    # at any OTHER path keeps the default stem==id rule. The fixture carries
    # the exempt id at a non-docs-root path whose stem mismatches
    # (docs/sub/ARCHITECTURE.md), so an id-only exemption — or a pair match
    # that skips the docs-root check — would wrongly suppress the FAIL; this
    # test pins that it does not.
    _write(tmp_path / "docs" / "sub" / "ARCHITECTURE.md", "---\nid: ARCH-0001\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.id.integrity"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("ARCHITECTURE.md")
    assert "ARCH-0001" in finding.message


# Trace: UC-0001, UC-0002, UC-0003
def test_id_integrity_hub_doc_still_subject_to_uniqueness(tmp_path: Path) -> None:
    # Why: §3's hub-doc exemption covers rule 2 ONLY — rules 1 and 3 apply
    # to the hub doc unchanged. The hub fixture plus a second artifact
    # claiming ARCH-0001 breaks uniqueness; exactly one FAIL (the collision,
    # naming the hub as first claimant in path order) must remain.
    # build=False: TraceGraph.build raises TraceBuildError on duplicate ids,
    # so the finding must come from the check, not the fixture (same pattern
    # as test_id_integrity_duplicate_id_is_one_fail).
    _write(tmp_path / "docs" / "ARCHITECTURE.md", "---\nid: ARCH-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "sub" / "ARCH-0001.md", "---\nid: ARCH-0001\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path, build=False))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.id.integrity"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("ARCHITECTURE.md")
    assert "claimed by 2 artifacts" in finding.message


# --- slice h1b: coverage checks (COV001-COV004, DD-0003 §3) ---

_FEATURE_OK = (
    "# ---\n"
    "# id: SPEC-UC-0001\n"
    "# uc: UC-0001\n"
    "# req: REQ-0001\n"
    "# ---\n"
    "\n"
    "Feature: UC-0001 gate pass\n"
    "  Scenario: happy path\n"
    "    Given a clean workspace\n"
    "    When dod check runs\n"
    "    Then all findings are absent\n"
)


# Trace: UC-0001, UC-0002, UC-0003
def test_uc_coverage_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.uc.coverage (COV001) at stage 2, FAIL severity.
    assert DodUcCoverage.id == "dod.uc.coverage"
    assert DodUcCoverage.severity == "FAIL"
    assert DodUcCoverage.stage == 2


# Trace: UC-0001, UC-0002, UC-0003
def test_uc_no_req_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.uc.no-req (COV001 companion) at stage 2, FAIL.
    assert DodUcNoReq.id == "dod.uc.no-req"
    assert DodUcNoReq.severity == "FAIL"
    assert DodUcNoReq.stage == 2


# Trace: UC-0001, UC-0002, UC-0003
def test_spec_file_per_uc_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.spec.file-per-uc (COV002) at stage 3, FAIL.
    assert DodSpecFilePerUc.id == "dod.spec.file-per-uc"
    assert DodSpecFilePerUc.severity == "FAIL"
    assert DodSpecFilePerUc.stage == 3


# Trace: UC-0001, UC-0002, UC-0003
def test_spec_parse_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.spec.parse (COV003) at stage 3, FAIL.
    assert DodSpecParse.id == "dod.spec.parse"
    assert DodSpecParse.severity == "FAIL"
    assert DodSpecParse.stage == 3


# Trace: UC-0001, UC-0002, UC-0003
def test_design_hld_per_req_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.design.hld-per-req (COV004) at stage 4, FAIL.
    assert DodDesignHldPerReq.id == "dod.design.hld-per-req"
    assert DodDesignHldPerReq.severity == "FAIL"
    assert DodDesignHldPerReq.stage == 4


# Trace: UC-0001, UC-0002, UC-0003
def test_design_dd_per_hld_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.design.dd-per-hld (COV004) at stage 4, FAIL.
    assert DodDesignDdPerHld.id == "dod.design.dd-per-hld"
    assert DodDesignDdPerHld.severity == "FAIL"
    assert DodDesignDdPerHld.stage == 4


# Trace: UC-0001, UC-0002, UC-0003
def test_cov_parse_gherkin_api_shape() -> None:
    # Why: pins the COV003 runtime API shape before slice i implements the
    # body — the official parser returns a dict (feature/comments keys) and
    # rejects non-gherkin text with CompositeParserException. Tests the
    # library, not the stub, so it is green by design (§6 real-shape pin).
    good = Parser().parse("Feature: f\n  Scenario: s\n    Given x\n")
    assert isinstance(good, dict)
    assert "feature" in good
    assert "comments" in good
    with pytest.raises(CompositeParserException):
        Parser().parse("just prose, not gherkin\n")


# Trace: UC-0001, UC-0002, UC-0003
def test_uc_coverage_uncovered_req_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 COV001 — every REQ needs a covering UC (uc_covers_req edge).
    # docs/REQ-0002.md has none. Fixable is False: the tool cannot invent
    # intent (§4).
    _write(tmp_path / "docs" / "REQ-0002.md", "---\nid: REQ-0002\n---\nbody text\n")
    result = DodUcCoverage().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.uc.coverage"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0002.md")
    assert "REQ-0002" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_uc_no_req_missing_req_field_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 COV001 — a UC with no req: field forms no uc_covers_req edge;
    # it covers nothing. Fixable False (§4).
    _write(tmp_path / "docs" / "UC-0001.md", "---\nid: UC-0001\n---\nbody text\n")
    result = DodUcNoReq().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.uc.no-req"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("UC-0001.md")
    assert "UC-0001" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_full_chain_has_no_coverage_findings(tmp_path: Path) -> None:
    # Why: §3 — the full REQ→UC→HLD→DD chain plus a matching feature file
    # satisfies every COV rule; all six coverage checks stay silent.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "UC-0001.md", "---\nid: UC-0001\nreq: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "HLD-0001.md", "---\nid: HLD-0001\nreq: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "DD-0001.md", "---\nid: DD-0001\nhld: HLD-0001\n---\nbody text\n")
    _write(tmp_path / "specs" / "UC-0001.feature", _FEATURE_OK)
    ctx = _h1_ctx(tmp_path)
    assert DodUcCoverage().run(ctx).findings == ()
    assert DodUcNoReq().run(ctx).findings == ()
    assert DodSpecFilePerUc().run(ctx).findings == ()
    assert DodSpecParse().run(ctx).findings == ()
    assert DodDesignHldPerReq().run(ctx).findings == ()
    assert DodDesignDdPerHld().run(ctx).findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_spec_file_per_uc_missing_feature_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 COV002 — every UC needs a matching feature file
    # (docs/UC-0001.md ↔ specs/UC-0001.feature). Missing → FAIL naming the UC.
    # Fixable False (§4).
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "UC-0001.md", "---\nid: UC-0001\nreq: REQ-0001\n---\nbody text\n")
    result = DodSpecFilePerUc().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.spec.file-per-uc"
    assert finding.severity == "FAIL"
    assert "UC-0001" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_spec_file_per_uc_with_feature_is_none(tmp_path: Path) -> None:
    # Why: §3 COV002 — the matching feature file satisfies the rule.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "UC-0001.md", "---\nid: UC-0001\nreq: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "specs" / "UC-0001.feature", _FEATURE_OK)
    result = DodSpecFilePerUc().run(_h1_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_spec_parse_bad_feature_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 COV003 — every feature file must parse with the official
    # gherkin parser. Prose is not gherkin. Fixable False (§4).
    _write(tmp_path / "specs" / "UC-0001.feature", "just prose, not gherkin\n")
    result = DodSpecParse().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.spec.parse"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("UC-0001.feature")
    assert "UC-0001" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_design_hld_per_req_missing_hld_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 COV004 — every REQ needs an HLD fulfilling it
    # (hld_fulfills_req edge). REQ-0002 has none. Fixable False (§4).
    _write(tmp_path / "docs" / "REQ-0002.md", "---\nid: REQ-0002\n---\nbody text\n")
    result = DodDesignHldPerReq().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.design.hld-per-req"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0002.md")
    assert "REQ-0002" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_design_dd_per_hld_missing_dd_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 COV004 — every HLD needs a DD detailing it
    # (dd_details_hld edge). HLD-0001 has none. Fixable False (§4).
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "HLD-0001.md", "---\nid: HLD-0001\nreq: REQ-0001\n---\nbody text\n")
    result = DodDesignDdPerHld().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.design.dd-per-hld"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("HLD-0001.md")
    assert "HLD-0001" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_design_dd_per_hld_draft_hld_is_exempt(tmp_path: Path) -> None:
    # Why: owner ruling 2026-12-30 — an HLD with `status: draft` is
    # exempt from dd-per-hld until promoted; a draft awaiting architect
    # signoff must not FAIL the substrate gate for lacking a DD. The
    # test above is the non-draft control: no `status` field → still FAIL.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "HLD-0001.md", "---\nid: HLD-0001\nreq: REQ-0001\nstatus: draft\n---\nbody text\n")
    result = DodDesignDdPerHld().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 0


# Trace: UC-0001, UC-0002, UC-0003
def test_design_dd_per_hld_approved_hld_without_dd_still_fails(tmp_path: Path) -> None:
    # Why: only the literal string `draft` exempts — `status: approved`
    # is a promoted HLD, so the DD requirement returns (owner ruling
    # 2026-12-30, DD-0003 §10 revision-log entry).
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "HLD-0001.md", "---\nid: HLD-0001\nreq: REQ-0001\nstatus: approved\n---\nbody text\n")
    result = DodDesignDdPerHld().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    assert result.findings[0].check == "dod.design.dd-per-hld"
    assert result.findings[0].severity == "FAIL"


# ------------------------------------------------- h2 pins: TR/ORP/IX id/severity/stage (§3)


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_dangling_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.trace.dangling (TR001) at every stage (stage None),
    # FAIL — a trace that resolves to nothing is a lie (ARCH §4.2).
    assert DodTraceDangling.id == "dod.trace.dangling"
    assert DodTraceDangling.severity == "FAIL"
    assert DodTraceDangling.stage is None


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_self_edge_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.trace.self-edge (TR002) at every stage, WARN.
    assert DodTraceSelfEdge.id == "dod.trace.self-edge"
    assert DodTraceSelfEdge.severity == "WARN"
    assert DodTraceSelfEdge.stage is None


# Trace: UC-0001, UC-0002, UC-0003
def test_graph_orphan_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.graph.orphan (ORP001) at every stage — §3 names no
    # stage, so it runs at all of them — WARN.
    assert DodGraphOrphan.id == "dod.graph.orphan"
    assert DodGraphOrphan.severity == "WARN"
    assert DodGraphOrphan.stage is None


# Trace: UC-0001, UC-0002, UC-0003
def test_index_sentinel_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.index.sentinel (IX001) at stage 8, FAIL.
    assert DodIndexSentinel.id == "dod.index.sentinel"
    assert DodIndexSentinel.severity == "FAIL"
    assert DodIndexSentinel.stage == 8


# Trace: UC-0001, UC-0002, UC-0003
def test_index_expected_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.index.expected (IX002) at stage 8, WARN.
    assert DodIndexExpected.id == "dod.index.expected"
    assert DodIndexExpected.severity == "WARN"
    assert DodIndexExpected.stage == 8


# Trace: UC-0001, UC-0002, UC-0003
def test_index_drift_pins_id_severity_stage() -> None:
    # Why: §3 pins dod.index.drift (IX003) at stage 8, FAIL.
    assert DodIndexDrift.id == "dod.index.drift"
    assert DodIndexDrift.severity == "FAIL"
    assert DodIndexDrift.stage == 8


# --- slice h2: trace, orphan, and index checks (TR001/2, ORP001, IX001-3) ---

# Why verbatim sentinels: DD-0002 §2 pins the two sentinel lines as the
# public file format; index.py's own comment says the tests hold the same
# strings and read them from the file, never from the module's private
# constants — fixtures write them literally.
_IDX_BEGIN = "<!-- dod:index:begin -->"
_IDX_END = "<!-- dod:index:end -->"


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_dangling_unresolved_target_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 TR001 — a front-matter target with no node stays a dangling
    # edge (kept, never dropped); DD-0003 FORMATS it as one FAIL naming the
    # citing file and the unresolved id (§9.3), never re-detecting (G6).
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\nreq: REQ-9999\n---\nbody text\n")
    result = DodTraceDangling().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.trace.dangling"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("UC-0001.md")
    assert "REQ-9999" in finding.message
    # Why: dangling is never fixable — --fix cannot invent the missing
    # target; it may only reformat (§4: fixes never change semantics).
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_self_edge_citation_is_one_warn(tmp_path: Path) -> None:
    # Why: §3 TR002 — a body-prose citation of the artifact's own id is
    # dropped at build and recorded as (path, line, id); the check surfaces
    # one WARN naming file + line for the human who must delete or correct
    # the mention. Line 4: three front-matter lines precede the body, and
    # the citation is the body's first line. Not fixable (§4's list is
    # exhaustive: IX003, degraded front matter, missing index).
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\n---\nThis spec mentions UC-0001 again.\n")
    result = DodTraceSelfEdge().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.trace.self-edge"
    assert finding.severity == "WARN"
    assert finding.path.endswith("UC-0001.md")
    assert finding.line == 4
    assert "UC-0001" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_self_edge_h1_title_is_no_finding(tmp_path: Path) -> None:
    # Why: human ruling 2026-12-30 (DD-0003 §10 TR002) — the own-H1-title
    # exemption is a detection rule (trace.py records no self-edge for the
    # title line), so the check sees clean data: a title-only document
    # yields zero findings. Pins the user-visible contract end to end.
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\n---\n# UC-0001 — Gated agent workforce\nBody text.\n")
    result = DodTraceSelfEdge().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 0


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_self_edge_sibling_filename_is_no_finding(tmp_path: Path) -> None:
    # Why: human ruling 2026-12-30 (DD-0003 §10 TR002) — a filename token
    # (`UC-0001.plan`, a sibling file) is not a citation of this artifact;
    # the check must emit no finding for it. BARE token on purpose: a
    # backticked token is masked as code before the scan (#40, DD-0002 §1)
    # and never reaches the exemption rule.
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\n---\nPlan lives in UC-0001.plan.\n")
    result = DodTraceSelfEdge().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 0


# Trace: UC-0001, UC-0002, UC-0003
def test_graph_orphan_unconnected_node_is_one_warn(tmp_path: Path) -> None:
    # Why: §3 ORP001 — a node with zero edges of any type is an orphan:
    # one WARN. UC-0002 carries no req: field and nothing cites it.
    _write(tmp_path / "docs" / "UC-0002.md",
           "---\nid: UC-0002\n---\nbody text\n")
    result = DodGraphOrphan().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.graph.orphan"
    assert finding.severity == "WARN"
    assert finding.path.endswith("UC-0002.md")
    assert "UC-0002" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_graph_orphan_ignore_exclusion_has_no_findings(tmp_path: Path) -> None:
    # Why: §3 ORP001 — exclusions consume ctx.code.ignore (G12 single
    # reader, never a re-read of .dodignore): a node whose path matches an
    # ignore pattern never orphans, even with zero edges.
    _write(tmp_path / "docs" / "REQ-0009.md",
           "---\nid: REQ-0009\n---\nbody text\n")
    ctx = _h1_ctx(tmp_path, ignore=("docs/REQ-0009.md",))
    assert DodGraphOrphan().run(ctx).findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_graph_orphan_full_chain_has_no_findings(tmp_path: Path) -> None:
    # Why: §3 ORP001 — the full chain connects every node (uc_covers_req,
    # hld_fulfills_req, dd_details_hld); no orphans remain in any kind.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\nreq: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "HLD-0001.md",
           "---\nid: HLD-0001\nreq: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "DD-0001.md",
           "---\nid: DD-0001\nhld: HLD-0001\n---\nbody text\n")
    assert DodGraphOrphan().run(_h1_ctx(tmp_path)).findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_index_sentinel_unpaired_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 IX001 — begin without end: index_state 'unpaired', one FAIL
    # carrying §3's exemplar wording ("index block start without end
    # marker"). Not fixable: §4's fixable list is exhaustive (IX003,
    # degraded front matter, missing index).
    _write(tmp_path / "docs" / "index.md", f"{_IDX_BEGIN}\nbroken, no end\n")
    result = DodIndexSentinel().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.index.sentinel"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("index.md")
    assert "end marker" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_index_sentinel_synced_is_none(tmp_path: Path) -> None:
    # Why: §3 IX001 — a paired block (as sync_index writes it) is 'ok':
    # no sentinel findings.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    ctx = _h1_ctx(tmp_path)
    sync_index(ctx.ws, ctx.graph)
    assert DodIndexSentinel().run(ctx).findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_index_expected_plain_check_passes(tmp_path: Path) -> None:
    # Why: §3 IX002 — a missing index only WARNs when --fix was requested
    # (the "existing index is expected" trigger has no RunOptions surface
    # today); a plain check passes.
    assert DodIndexExpected().run(_h1_ctx(tmp_path)).findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_index_expected_missing_under_fix_is_one_warn(tmp_path: Path) -> None:
    # Why: §3 IX002 + §4 — with --fix requested, a missing index WARNs and
    # is fixable: §4's fixable list includes "missing index (create)".
    ctx = _h1_ctx(tmp_path, fix=True)
    result = DodIndexExpected().run(ctx)
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.index.expected"
    assert finding.severity == "WARN"
    assert finding.path.endswith("index.md")
    assert "index.md" in finding.message
    assert finding.fixable is True


# Trace: UC-0001, UC-0002, UC-0003
def test_index_drift_wrong_table_is_one_fail(tmp_path: Path) -> None:
    # Why: §3 IX003 — paired sentinels whose table content differs from
    # render_table(graph) byte-for-byte: one FAIL. Fixable: §4 lists IX003
    # (rewrite table). The wrong table needs no REQ rows to be wrong —
    # any interior text that is not render_table's output drifts.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    _write(tmp_path / "docs" / "index.md",
           f"{_IDX_BEGIN}\n| WRONG | table |\n{_IDX_END}\n")
    result = DodIndexDrift().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.index.drift"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("index.md")
    assert finding.fixable is True


# Trace: UC-0001, UC-0002, UC-0003
def test_index_drift_synced_is_none(tmp_path: Path) -> None:
    # Why: §3 IX003 — the table sync_index just wrote matches
    # render_table(graph) byte-for-byte: no drift.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    ctx = _h1_ctx(tmp_path)
    sync_index(ctx.ws, ctx.graph)
    assert DodIndexDrift().run(ctx).findings == ()


# ------------------------------------------------- i5: the registry smoke test (full-registry path)


@pytest.fixture()
def _registry_restored() -> Iterator[None]:
    """Snapshot dod.gates._REGISTRY before the smoke test; restore after.

    Why file-local (and no conftest — STD-0001 §7): the smoke test is the
    only test in this file that touches the global registry; without
    snapshot/restore its 19 registrations would leak into later files
    (test_gates.py's registry assertions expect a clean start). Mirrors
    test_gates.py's _restore_registry: in-place restore keeps the
    module-level list's identity.
    """
    saved = list(_REGISTRY)
    yield
    _REGISTRY[:] = saved


# Trace: UC-0001, UC-0002, UC-0003
def test_registry_smoke_covers_all_nineteen_checks(
    _registry_restored: None,
) -> None:
    # Why: UC-0001 (gate pass/fail) — `dod check` only runs what the
    # registry holds, so a check missing from register_all() silently never
    # runs; UC-0002 (trace checks) — the 19 substrate checks are the
    # trace-contract enforcement surface; UC-0003 (approve, don't redo) —
    # this one test is the approval evidence: one call proves the whole
    # suite is wired, sorted, and canonical.
    # G10 pre-state: importing this module registered NOTHING — the global
    # registry stays empty until the CLI (or this test) calls register_all().
    assert registry() == ()
    register_all()
    registered = registry()
    ids = [check.id for check in registered]
    # The §10 mapping table is the public contract (DD-0003 §6): exactly
    # these 19 canonical ids — transcribed from the approved table, never
    # guessed (TR002 retired 2027-01-02, DD-0003 §10 — the row is kept
    # there as a dead-check record); registration order must never leak
    # (HLD-0001 §9.2 rule 5).
    assert set(ids) == {
        "dod.artifact.fields",
        "dod.fm.load",
        "dod.fm.degraded",
        "dod.id.integrity",
        "dod.uc.coverage",
        "dod.uc.no-req",
        "dod.spec.file-per-uc",
        "dod.spec.parse",
        "dod.design.hld-per-req",
        "dod.design.dd-per-hld",
        "dod.trace.dangling",
        "dod.graph.orphan",
        "dod.index.sentinel",
        "dod.index.expected",
        "dod.index.drift",
        "dod.code.trace-public",
        "dod.test.no-skip-xfail",
        "dod.role.manifest",
        "dod.role.schema",
    }
    assert len(ids) == 19
    assert ids == sorted(ids)
    assert all(check_id.startswith("dod.") for check_id in ids)


# ------------------------------------------------- j: ORP001 checks RFC (DD-0002 §10 G12)

# Why: DD-0002 §10 G12 ruling 3 (2026-12-24) — ORP001's checked kinds grow
# from ("REQ", "UC", "HLD", "DD") to include "RFC": an RFC artifact with no
# edges at all (a missing `req:` field) must surface as one WARN rather than
# join the graph silently. Red today — the kind tuple in checks.py still
# excludes RFC — behavioural, never a collection error (DD-0002j.plan).


# Trace: UC-0001, UC-0002, UC-0003
def test_graph_orphan_rfc_node_without_edges_is_one_warn(tmp_path: Path) -> None:
    # Why: DD-0002 §10 G12 ruling 3 — exact mirror of
    # test_graph_orphan_unconnected_node_is_one_warn above, same mechanics,
    # one RFC node instead of one UC: an RFC-xxxx with no `req:` field and
    # nothing citing it carries zero edges of any type, so ORP001 must
    # surface exactly one WARN. The check's id/severity/stage are UNCHANGED
    # (test_graph_orphan_pins_id_severity_stage untouched). Note (G12): an
    # RFC whose `req:` points at a MISSING REQ carries a dangling edge —
    # kept and flagged, surfaced as TR001, not here — so this pin is the
    # zero-edge case only.
    _write(tmp_path / "docs" / "RFC-0001.md",
           "---\nid: RFC-0001\n---\nbody text\n")
    result = DodGraphOrphan().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.graph.orphan"
    assert finding.severity == "WARN"
    assert finding.path.endswith("RFC-0001.md")
    assert "RFC-0001" in finding.message
    assert finding.fixable is False


# ------------------------------------------------- #37: dod.artifact.fields (DD-0003 §10, owner ruling 2026-12-24/25)

# Why this section: DD-0003 §10's 2026-12-25 #37 entry rules the §2.2
# field-enforcement check to be built now (issue #37) — the loader enforces
# `id` only (AR002), so every other §2.2 rule is unowned. Scope pinned by
# the owner ruling: required-field presence beyond `id` per type (REQ
# title/status; UC req/status; RFC req/status; HLD req/arch/status; DD
# hld/status); format regex (`req` matches REQ-\d{4} on UC/RFC, `hld`
# matches HLD-\d{4} on DD, `arch` presence-only); enums (REQ status in
# {draft, approved, deprecated} — D-β makes UC status PRESENCE ONLY);
# single-valued `req` (RFC) / `hld` (DD) cardinality (D1). Severity F
# ("FAIL") per HLD-0001 §2.2/:70 ("missing required → FAIL"); stage None —
# cross-cutting, runs via `all` (HLD-0001 §5 row; G9: the run_all equality
# filter cannot represent a "—" stage).
#
# RETIRED 2026-12-29 (DD-0003 §10 last entry, owner ruling): the `priority`
# field left the artifact schema and this check's scope — not required, and
# a `priority:` line present with ANY value (valid or not) is silently
# ignored (the unknown-field WARN half of §2.2 is D2 — deferred and unbuilt,
# so ignored stays silent). The pins below carry that contract; the
# retirement removes enforcement and adds none — no check id, no name.
#
# Short codes per the one-family-per-check convention (DD-0003-internal
# aliases, named in comments only — Findings carry the canonical
# `dod.artifact.fields`, never a short code): AF001 missing-required,
# AF002 format, AF003 enum, AF004 cardinality.
#
# Guardrails (DD-0003 §10 #37): field RESOLUTION stays owned by
# dod.trace.dangling/hld-per-req/dd-per-hld; structural rules (HLD sections,
# REQ body sections) stay deferred (dod.design.sections / dod.req.structure);
# spec tags stay in OW-06 batch 1 (dod.spec.tags); unknown-field WARN (D2)
# is a recorded future extension. No fixture below may assert any of those.
#
# RED mechanism: checks.py is untouched by this slice, so the class is
# imported lazily inside the test bodies (_artifact_fields_cls below) — the
# failure is an ImportError in a test body, never a collection error
# (DD-0001e/DD-0002c red discipline, echoed by test_fixes.py and
# test_collateral_checks.py). DodArtifactFields follows the
# Dod+CamelCase(canonical id) convention of the 18 existing classes.


def _artifact_fields_cls():
    """Lazily import DodArtifactFields so RED surfaces in the test body.

    Why lazy: a module-level import of a not-yet-existing name would make
    this file a COLLECTION error; the repo's red discipline is
    red-behavioural-only (DD-0001e/DD-0002c precedent, echoed by
    test_collateral_checks.py). The name follows the Dod+CamelCase(canonical
    id) convention, so the implementation's class name is pinned here.
    """
    from dod.gates.checks import DodArtifactFields

    return DodArtifactFields


def _fields_ctx(tmp_path: Path) -> GateContext:
    """A GateContext for field checks: real artifact layer, no graph build.

    Why build=False: dod.artifact.fields reads front matter only — the
    TraceGraph is irrelevant to its contract — and skipping the build keeps
    the fixtures isolated from graph-rejection channels (DD-0003 §5's crash
    channel is not the contract).
    """
    return _h1_ctx(tmp_path, build=False)


# --- AF pins: id/severity/stage (#37; HLD-0001 §5 row) ---


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_pins_id_severity_stage() -> None:
    # Why: §6/§3 — the id/severity/stage attributes are the public contract.
    # #37 fixes canonical id `dod.artifact.fields`, severity F = "FAIL"
    # (HLD-0001 §2.2/:70: "missing required → FAIL"), stage None —
    # cross-cutting, runs via `all` (G9: the equality filter cannot
    # represent a "—" stage).
    cls = _artifact_fields_cls()
    assert cls.id == "dod.artifact.fields"
    assert cls.severity == "FAIL"
    assert cls.stage is None


# --- PASS: well-formed front matter across the five kinds → silence ---


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_valid_req_has_no_finding(tmp_path: Path) -> None:
    # Why: §2.2's REQ row — id, title, status present and well-formed
    # (status approved, in-enum) → zero findings. No `priority:` line: the
    # field is RETIRED (DD-0003 §10, owner ruling 2026-12-29) — no longer
    # required, so a REQ without it must stay silent. The body is irrelevant
    # to this check (§4.2's ARCH sections are dod.req.structure's, deferred
    # — guardrail).
    _write(tmp_path / "docs" / "REQ-0001.md",
           "---\nid: REQ-0001\ntitle: Search must be fast\nstatus: approved\n"
           "---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_valid_uc_has_no_finding(tmp_path: Path) -> None:
    # Why: §2.2's UC row under the SIGNED-OFF v6 amendment — id, req
    # (matches REQ-\d{4}), status (draft, in the presence-only vocabulary),
    # personas ([PERSONA-0001], well-formed) → zero findings. The personas
    # flip (Optional → Required, id-valued) was ruled 2026-12-25 and signed
    # off 2026-12-26 (OW-19, HLD-0001 §2.2); this fixture pins the amended
    # row's happy path. No `priority:` line — the field is RETIRED (DD-0003
    # §10, owner ruling 2026-12-29), so its absence must stay silent too.
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\nreq: REQ-0001\nstatus: draft\n"
           "personas: [PERSONA-0001]\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_valid_rfc_has_no_finding(tmp_path: Path) -> None:
    # Why: §2.2's RFC row — id, req (REQ-\d{4}, single-valued per D1),
    # status (draft, in-enum) → zero findings. Resolution of req to an
    # existing REQ is dod.trace.dangling's, not this check's (guardrail).
    _write(tmp_path / "docs" / "RFC-0001.md",
           "---\nid: RFC-0001\nreq: REQ-0001\nstatus: draft\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_valid_hld_has_no_finding(tmp_path: Path) -> None:
    # Why: §2.2's HLD row — id, req (REQ-\d{4}), arch, status (approved) →
    # zero findings. The arch value is a plain path, not an id: #37 pins
    # `arch` as PRESENCE-ONLY (no format regex), so a non-id value must not
    # FAIL.
    _write(tmp_path / "docs" / "HLD-0001.md",
           "---\nid: HLD-0001\nreq: REQ-0001\narch: ARCHITECTURE.md\n"
           "status: approved\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_valid_dd_has_no_finding(tmp_path: Path) -> None:
    # Why: §2.2's DD row — id, hld (HLD-\d{4}, single-valued per D1),
    # status (approved) → zero findings. DD's `hld` carries the same
    # single-value cardinality rule as RFC's `req` (ARCH §4.1).
    _write(tmp_path / "docs" / "DD-0001.md",
           "---\nid: DD-0001\nhld: HLD-0001\nstatus: approved\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_uc_status_is_presence_only_has_no_finding(
    tmp_path: Path,
) -> None:
    # Why: D-β — UC `status` is PRESENCE ONLY: "in-review" is outside the
    # REQ enum {draft, approved, deprecated}, yet the check must stay silent
    # (the enum is REQ's; UC's status vocabulary is not pinned here). This
    # fixture pins the asymmetry — a REQ with status: wip FAILs (AF003),
    # a UC with it may not. The well-formed `personas` keeps the fixture
    # valid under the signed-off v6 row (2026-12-26, OW-19) — the pin below
    # is the status asymmetry only.
    _write(tmp_path / "docs" / "UC-0003.md",
           "---\nid: UC-0003\nreq: REQ-0003\nstatus: in-review\n"
           "priority: could\npersonas: [PERSONA-0002]\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_priority_value_is_ignored_has_no_finding(
    tmp_path: Path,
) -> None:
    # Why: retirement contract (2) — a `priority:` line PRESENT with ANY
    # value, valid or not, yields zero findings: the field is silently
    # ignored (DD-0003 §10, owner ruling 2026-12-29). "nonsense" was in no
    # vocabulary that ever existed — the check must not FAIL an enum it no
    # longer owns, and must not WARN either (the unknown-field WARN half of
    # §2.2 is D2 — deferred and unbuilt, so ignored stays silent). The
    # fixture's remaining fields are well-formed, so the silence is the
    # priority pin alone.
    _write(tmp_path / "docs" / "REQ-0004.md",
           "---\nid: REQ-0004\ntitle: Ignore must be silent\nstatus: approved\n"
           "priority: nonsense\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# --- FAIL: one finding per violation family (AF001-AF004) ---


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_missing_required_field_is_one_fail(
    tmp_path: Path,
) -> None:
    # Why: AF001 (missing-required) — §2.2's REQ row requires title, status
    # beyond `id` (priority is RETIRED, DD-0003 §10 owner ruling 2026-12-29:
    # the fixture's `priority: must` line is silently ignored, not required);
    # this REQ omits `status` → exactly one FAIL naming the missing field.
    # Granularity-agnostic pin: one missing field → one finding under either
    # per-field or per-file reporting. fixable is False: DD-0003 §4's
    # fixable list is exhaustive (IX003, degraded front matter, missing
    # index) and a field-presence FAIL is what --fix cannot repair.
    _write(tmp_path / "docs" / "REQ-0002.md",
           "---\nid: REQ-0002\ntitle: Export must be auditable\n"
           "priority: must\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.artifact.fields"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0002.md")
    assert "status" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_bad_format_is_one_fail(tmp_path: Path) -> None:
    # Why: AF002 (format) — §2.2's UC row: `req` must match REQ-\d{4};
    # "REQ-1" is not zero-padded → exactly one FAIL quoting the offending
    # value. status/personas are valid here (personas well-formed per the
    # signed-off v6 row, 2026-12-26; the `priority: could` line is
    # RETIRED-ignored, DD-0003 §10 owner ruling 2026-12-29), so the format
    # finding is the only one (resolution to an existing REQ is
    # dod.trace.dangling's, not this check's — guardrail).
    _write(tmp_path / "docs" / "UC-0002.md",
           "---\nid: UC-0002\nreq: REQ-1\nstatus: draft\n"
           "priority: could\npersonas: [PERSONA-0001]\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.artifact.fields"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("UC-0002.md")
    assert "REQ-1" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_bad_enum_value_is_one_fail(tmp_path: Path) -> None:
    # Why: AF003 (enum) — §2.2's REQ row: status in {draft, approved,
    # deprecated} (the deferred dod.req.status vocabulary, subsumed per D3);
    # "wip" is outside → exactly one FAIL quoting the offending value.
    # priority is RETIRED (DD-0003 §10, owner ruling 2026-12-29) — the
    # fixture's `priority: should` line is silently ignored, so the status
    # enum finding is the only one.
    _write(tmp_path / "docs" / "REQ-0003.md",
           "---\nid: REQ-0003\ntitle: Retention must be explicit\n"
           "status: wip\npriority: should\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.artifact.fields"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("REQ-0003.md")
    assert "wip" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_cardinality_violation_is_one_fail(
    tmp_path: Path,
) -> None:
    # Why: AF004 (cardinality, D1) — ARCH §4.1's single-parent rule: RFC's
    # `req` is single-valued (HLD-0001 §2.2's RFC row, v5 amendment
    # 2026-12-24). The inline list parses to two well-formed REQ ids, so
    # format and resolution are clean — only cardinality fires → exactly one
    # FAIL naming the field. DD's `hld` carries the same rule (same family,
    # same code).
    _write(tmp_path / "docs" / "RFC-0001.md",
           "---\nid: RFC-0001\nreq: [REQ-0001, REQ-0002]\n"
           "status: draft\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.artifact.fields"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("RFC-0001.md")
    assert "req" in finding.message
    assert finding.fixable is False


# --- SKIP: out-of-scope inputs stay silent (scope ruling, DD-0003 §10 #37)


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_feature_file_is_skipped(tmp_path: Path) -> None:
    # Why: scope ruling — the check covers REQ/UC/RFC/HLD/DD markdown WITH
    # front matter; Gherkin specs are out (spec tags are OW-06 batch 1,
    # dod.spec.tags). The feature lives under specs/ and never reaches the
    # artifact walk, so the check must stay silent.
    _write(tmp_path / "specs" / "UC-0001.feature", _FEATURE_OK)
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_arch_legacy_bold_form_is_skipped(
    tmp_path: Path,
) -> None:
    # Why: scope ruling — the legacy bold-header form (HLD-0001 §2.2's note:
    # REQ-0001/0002, ARCHITECTURE.md) is FM002's channel, not this check's.
    # With no front-matter block the loader raises AR002 (missing id) and
    # records it in ws.problems — the file never becomes an artifact, so the
    # check can never see it; this fixture pins that the check neither
    # crashes on nor consumes the problems channel.
    _write(tmp_path / "docs" / "ARCHITECTURE.md",
           "# Architecture\n\n**ID:** ARCHITECTURE\n**Status:** approved\n\n"
           "body text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_artifact_without_front_matter_is_skipped(
    tmp_path: Path,
) -> None:
    # Why: scope ruling — the check's scope is artifacts WITH front matter.
    # A plain .md under docs/ with no front-matter block has no `id`, so the
    # loader raises AR002 and records it in ws.problems — it never becomes an
    # artifact, so the check can never see it. (Degraded WA001 files are
    # likewise out of the check's kind scope.)
    _write(tmp_path / "docs" / "REQ-0009.md",
           "# REQ-0009\n\nPlain body with no front matter at all.\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# ------------------------------------------------- k: OW-19 PERSONA (DD-0002 §10; ruling 2026-12-25, signed off 2026-12-26)

# Why this section: the v6 amendment (OW-19) lands the `uc_references_persona`
# edge (DD-0002 §1, fourteenth entry) and the PERSONA kind in the trace graph.
# HLD-0001 §5's `dod.uc.personas` row rides TR001 (`dod.trace.dangling`)
# INSTANCE coverage — zero new check code, no new check id, the registry stays
# at 19 (DD-0003 §10 OW-19: no OW-05 coined-name slot is burned). ORP001's
# kind tuple gains "PERSONA": DD-0003 §10 names it "the silent-miss point — a
# PERSONA node absent from it would orphan silently, so the code slice must
# update it". Red today — the kind tuple in checks.py still excludes PERSONA
# and the graph emits no personas edge — behavioural, never a collection error
# (DD-0001e/DD-0002c discipline). The two silence pins below each pin the OTHER
# half of a ruling (resolved ids never FAIL TR001; referenced PERSONAs never
# orphan) so a partial implementation cannot pass: the TR001 one is green by
# construction today and stays green; the ORP001 one is red today for a second
# legitimate reason (with no personas edge, the fixture's UC-0001 itself
# orphans) and turns green only when the edge lands.


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_dangling_uc_personas_unresolved_target_is_one_fail(
    tmp_path: Path,
) -> None:
    # Why: HLD-0001 §5's `dod.uc.personas` row is enforced as an INSTANCE of
    # dod.trace.dangling (TR001) — no dedicated check class (DD-0003 §10
    # OW-19, mirroring how `dod.uc.trace` is covered). A UC whose `personas:`
    # names PERSONA-9999 with no such node yields exactly the finding shape
    # of every other structured-field dangling target (mirror of
    # test_trace_dangling_unresolved_target_is_one_fail above): one FAIL
    # naming the citing file and the unresolved id, carrying the personas
    # instance context (the citing UC and the target id) through the generic
    # edge formatting — never re-detected (G6).
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\npersonas: [PERSONA-9999]\n---\nbody text\n")
    result = DodTraceDangling().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    # Why this id: the instance's finding carries TR001's canonical id — the
    # amendment burns no coined name, so a `dod.uc.personas` finding here
    # would be the OW-05 violation DD-0003 §10 rules out.
    assert finding.check == "dod.trace.dangling"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("UC-0001.md")
    assert "UC-0001" in finding.message  # the citing side (instance context)
    assert "PERSONA-9999" in finding.message  # the unresolved target
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_trace_dangling_uc_personas_resolved_target_has_no_findings(
    tmp_path: Path,
) -> None:
    # Why: the other half of the instance ruling — `personas: [PERSONA-0001]`
    # with PERSONA-0001 present resolves to a real node, the edge is kept and
    # NOT dangling, so TR001 is silent. This is the repo-state expectation
    # for the landed amendment (all four PERSONA artifacts exist, every UC
    # persona id resolves): ZERO new TR001 findings at green-landing time.
    _write(tmp_path / "docs" / "PERSONA-0001.md",
           "---\nid: PERSONA-0001\nname: Vera\n---\nbody text\n")
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\npersonas: [PERSONA-0001]\n---\nbody text\n")
    assert DodTraceDangling().run(_h1_ctx(tmp_path)).findings == ()


# Trace: UC-0001, UC-0002, UC-0003
def test_graph_orphan_persona_node_without_edges_is_one_warn(
    tmp_path: Path,
) -> None:
    # Why: DD-0003 §10 OW-19 — ORP001's kind tuple gains "PERSONA": a PERSONA
    # artifact with zero edges of any type (nothing references it) must
    # surface as one WARN rather than orphan silently — the exact mirror of
    # test_graph_orphan_rfc_node_without_edges_is_one_warn above (the RFC
    # precedent, DD-0002 §10 G12; §3's kind list is an implementation choice,
    # never a §3 pin, per DD-0003 §10's ORP001 entry). The check's
    # id/severity/stage are UNCHANGED — no new check class, registry stays 19.
    _write(tmp_path / "docs" / "PERSONA-0001.md",
           "---\nid: PERSONA-0001\nname: Vera\n---\nbody text\n")
    result = DodGraphOrphan().run(_h1_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.graph.orphan"
    assert finding.severity == "WARN"
    assert finding.path.endswith("PERSONA-0001.md")
    assert "PERSONA-0001" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_graph_orphan_referenced_persona_is_not_flagged(tmp_path: Path) -> None:
    # Why: the other half of the kind-tuple ruling — a PERSONA referenced by
    # a UC's `personas:` field carries an incoming uc_references_persona edge
    # and is NOT an orphan. Red today for a second legitimate reason: with no
    # personas edge emitted, the fixture's UC-0001 itself orphans, so the
    # check is not yet silent; once the tuple gains "PERSONA" AND the graph
    # emits the edge, this pin is what keeps the referenced case out — it
    # goes red again if the tuple grows without the edge, the exact
    # partial-implementation the DD-0003 §10 guardrail forbids.
    _write(tmp_path / "docs" / "PERSONA-0001.md",
           "---\nid: PERSONA-0001\nname: Vera\n---\nbody text\n")
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\npersonas: [PERSONA-0001]\n---\nbody text\n")
    assert DodGraphOrphan().run(_h1_ctx(tmp_path)).findings == ()


# ------------------------------------------------- l: OW-19 §2.2 personas enforcement (#37 check; v6 signed off 2026-12-26)

# Why this section: the v6 amendment's UC row (HLD-0001 §2.2, ruling
# 2026-12-25, human signoff 2026-12-26, OW-19) flipped `personas`
# Optional → Required and made it id-valued: every item must match
# PERSONA-\d{4}. #37's tables deliberately held it out as DRAFT (the
# pre-signoff comment in checks.py); the signoff closes that deferral, so
# this slice enforces presence (AF001) and format (AF002) inside the
# existing dod.artifact.fields — no new check id, the registry is untouched.
# Resolution — the ids must point at existing PERSONA artifacts — stays
# dod.trace.dangling's INSTANCE coverage (HLD-0001 §5's dod.uc.personas
# row, live since 02a9660): no fixture below may assert it, and the valid
# fixture needs no PERSONA file at all. The PERSONA row (Required `id` +
# `name`, Optional `status`/`date`) joins the same presence table: `id` is
# the loader's (AR002 — an id-less file never becomes an artifact), so
# `name` is the only field this check owns for the kind.
#
# RED mechanism: behavioural, not an import error — DodArtifactFields
# already exists (d5429ba), so the red tests fail because the tables do
# not yet list `personas`/PERSONA (the presence/format passes stay
# silent), never because a name is missing (DD-0001e/DD-0002c
# discipline). The two PASS pins are green by construction today and
# stay green: they pin the amended contract's happy paths, so a partial
# implementation cannot claim the slice.

# --- AF001/AF002: UC `personas` presence + format (v6 §2.2 UC row) ---


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_uc_missing_personas_is_one_fail(tmp_path: Path) -> None:
    # Why: AF001 (missing-required) — §2.2's UC row (v6 amendment, signed
    # off 2026-12-26) requires `personas` beyond req/status (priority is
    # RETIRED, DD-0003 §10 owner ruling 2026-12-29 — the fixture's
    # `priority: should` line is silently ignored, not required); this UC
    # omits `personas` → exactly one FAIL naming the missing field. The
    # fixture is otherwise valid, so the presence finding is the only one —
    # the same granularity-agnostic pin as the REQ status fixture above.
    _write(tmp_path / "docs" / "UC-0007.md",
           "---\nid: UC-0007\nreq: REQ-0001\nstatus: draft\n"
           "priority: should\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.artifact.fields"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("UC-0007.md")
    assert "personas" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_uc_bad_persona_format_is_one_fail(tmp_path: Path) -> None:
    # Why: AF002 (format) — §2.2's UC row: every `personas` item must
    # match PERSONA-\d{4}. "vibe-coder" is the pre-amendment slug form
    # (de4dd68 migrated the six UCs off it), and it stays a list member:
    # one FAIL quoting the offending item, while the well-formed
    # PERSONA-0001 item beside it stays silent — the list is checked
    # item-by-item (the parser's own shape; AF002's existing list
    # semantics, unchanged by this slice).
    _write(tmp_path / "docs" / "UC-0008.md",
           "---\nid: UC-0008\nreq: REQ-0001\nstatus: draft\n"
           "priority: should\npersonas: [PERSONA-0001, vibe-coder]\n"
           "---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.artifact.fields"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("UC-0008.md")
    assert "vibe-coder" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_uc_valid_personas_has_no_finding(tmp_path: Path) -> None:
    # Why: the amended contract's happy path — `personas: [PERSONA-0001]`
    # present and well-formed → zero findings. Resolution (the id must
    # point at an existing PERSONA artifact) is dod.trace.dangling's
    # (HLD-0001 §5's dod.uc.personas row), not this check's — so no
    # PERSONA file exists here and none is needed.
    _write(tmp_path / "docs" / "UC-0001.md",
           "---\nid: UC-0001\nreq: REQ-0001\nstatus: draft\n"
           "priority: should\npersonas: [PERSONA-0001]\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()


# --- AF001: PERSONA row — `name` presence (v6 §2.2 PERSONA row) ---


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_persona_missing_name_is_one_fail(tmp_path: Path) -> None:
    # Why: AF001 (missing-required) — §2.2's PERSONA row (v6 amendment,
    # signed off 2026-12-26): Required `id` + `name`. `id` is the loader's
    # (AR002 — an id-less file never reaches this check), so `name` is the
    # field this check owns; omitting it → exactly one FAIL naming it.
    _write(tmp_path / "docs" / "PERSONA-0009.md",
           "---\nid: PERSONA-0009\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.check == "dod.artifact.fields"
    assert finding.severity == "FAIL"
    assert finding.path.endswith("PERSONA-0009.md")
    assert "name" in finding.message
    assert finding.fixable is False


# Trace: UC-0001, UC-0002, UC-0003
def test_artifact_fields_persona_complete_has_no_finding(tmp_path: Path) -> None:
    # Why: the PERSONA row's happy path — id + name present → silence.
    # `status`/`date` are Optional on the row: their absence must not
    # FAIL (the row lists them in the Optional column).
    _write(tmp_path / "docs" / "PERSONA-0009.md",
           "---\nid: PERSONA-0009\nname: Vera\n---\nbody text\n")
    result = _artifact_fields_cls().run(_fields_ctx(tmp_path))
    assert result.findings == ()
