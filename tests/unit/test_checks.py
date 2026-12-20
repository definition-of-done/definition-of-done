# Trace: UC-0001, UC-0002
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

Scenario coverage: @UC-0001 (gate pass/fail) and @UC-0002 (trace checks) —
DD-0003 §6 names these as the spec anchors for the check suite.
"""

from __future__ import annotations

from pathlib import Path

from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import GateContext, RunOptions
from dod.gates.checks import (
    _TRACE_PUBLIC_SEVERITY,
    DodCodeTracePublic,
    DodFmDegraded,
    DodFmLoad,
    DodIdIntegrity,
    DodRoleManifest,
    DodRoleSchema,
)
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


def test_trace_public_pins_id_severity_stage() -> None:
    # Why: §6 — check ids/severities are the public contract. The severity is
    # asserted via the module constant, never the literal: §3's planned
    # WARN→FAIL flip is a one-line change to _TRACE_PUBLIC_SEVERITY alone, and
    # this pin must not fight it.
    assert DodCodeTracePublic.id == "dod.code.trace-public"
    assert DodCodeTracePublic.severity == _TRACE_PUBLIC_SEVERITY
    assert DodCodeTracePublic.stage == 6


# ------------------------------------------------- TC001: the def-level window (§3, G11)


def test_trace_public_def_with_trace_in_window_has_no_finding(tmp_path: Path) -> None:
    # Why: §3's happy path — a public def with a `# Trace:` comment within the
    # 3 preceding lines passes.
    _write(
        tmp_path / "src" / "mod.py",
        "# Trace: UC-0002\ndef run():\n    pass\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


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


def test_trace_public_trace_exactly_three_lines_above_passes(tmp_path: Path) -> None:
    # Why: §3's window boundary — "the literal 3 preceding lines" is inclusive:
    # a Trace comment 3 lines above the def is still in the window.
    _write(
        tmp_path / "src" / "mod.py",
        "# Trace: UC-0002\nx = 1\ny = 2\ndef run():\n    pass\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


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


def test_trace_public_private_def_is_not_flagged(tmp_path: Path) -> None:
    # Why: G11 — public means the name is not `_`-prefixed; private defs need
    # no Trace comment (§3).
    _write(
        tmp_path / "src" / "mod.py",
        "def _helper():\n    pass\n\nclass _Hidden:\n    pass\n",
    )
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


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


def test_trace_public_init_py_is_excluded(tmp_path: Path) -> None:
    # Why: §3/G11 — `__init__.py` is excluded from TC001's def pass (the HLD
    # `dod.code.trace` precedent), so its untraced public defs stay silent even
    # though the scanner indexes the file.
    _write(tmp_path / "pkg" / "__init__.py", "def untraced():\n    pass\n")
    result = DodCodeTracePublic().run(_scanned_ctx(tmp_path))
    assert result.findings == ()


def test_trace_public_empty_code_index_has_no_findings(tmp_path: Path) -> None:
    # Why: §5 — a docs-only repo has an empty CodeIndex (the zero-argument
    # call yields it); TC001 finds nothing and does not crash — the
    # "no code files" WARN is report-side.
    result = DodCodeTracePublic().run(_ctx(tmp_path))
    assert result.findings == ()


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


def test_role_schema_pins_id_severity_stage() -> None:
    # Why: §6/§3 — `dod.role.schema` is HLD-0001 §6's existing id, kept
    # operative by the 2026-12-20 graduated ruling; §6 makes it public contract.
    assert DodRoleSchema.id == "dod.role.schema"
    assert DodRoleSchema.severity == "WARN"
    assert DodRoleSchema.stage == 1


def test_role_manifest_pins_id_severity_stage() -> None:
    # Why: §3/§10 — `dod.role.manifest` is the coined structural FAIL id; §6
    # makes the exact id/severity the public contract.
    assert DodRoleManifest.id == "dod.role.manifest"
    assert DodRoleManifest.severity == "FAIL"
    assert DodRoleManifest.stage == 1


def test_role_valid_manifest_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — a well-formed SKILL.md in HLD-0001 §6's exact shape
    # produces no findings from either graduated class.
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", _VALID_ROLE)
    ctx = _ctx(tmp_path)
    assert DodRoleSchema().run(ctx).findings == ()
    assert DodRoleManifest().run(ctx).findings == ()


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


def test_role_manifest_stage_upper_bound_is_valid(tmp_path: Path) -> None:
    # Why: §3 — the range is inclusive ("outside 0-8"): stage 8 is the boundary
    # and a well-formed manifest carrying it must not be flagged.
    text = _VALID_ROLE.replace("  stage: 3\n", "  stage: 8\n")
    _write(tmp_path / "roles" / "implementer" / "SKILL.md", text)
    result = DodRoleManifest().run(_ctx(tmp_path))
    assert result.findings == ()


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


def test_role_no_roles_dir_has_no_findings(tmp_path: Path) -> None:
    # Why: §5's missing-code-dir row mirrored for roles — the repo itself has
    # no roles/ yet ("roles deferred", DD-0002); with no directory, both
    # classes find nothing and do not crash.
    ctx = _ctx(tmp_path)
    assert DodRoleSchema().run(ctx).findings == ()
    assert DodRoleManifest().run(ctx).findings == ()


def _h1_ctx(tmp_path: Path, *, build: bool = True) -> GateContext:
    """A GateContext whose Workspace scans real artifacts under tmp_path/docs.

    Why separate from _ctx: the h1a checks (FM001/FM002/ID001) read the
    artifact layer, so fixtures place real files under docs/ and the
    production loader walks them. build=True runs the real TraceGraph build
    (DD-0003 §1's shape); build=False skips it for fixtures the build would
    reject before any check runs, so the finding can only come from the check
    — never from the fixture (DD-0003 §5's crash channel is not the contract).
    """
    ws = Workspace(tmp_path)
    graph = TraceGraph()
    if build:
        graph.build(ws)
    return GateContext(ws=ws, graph=graph, specs=ws.all_specs(),
                       code=CodeIndex(), options=RunOptions())


# ------------------------------------------------- h1a pins: FM001/FM002/ID001 id/severity/stage (§3)


def test_fm_load_pins_id_severity_stage() -> None:
    # Why: §6/§3 — `dod.fm.load` is the canonical id; §3 (amended e035f6e)
    # fixes FAIL severity and stage None: the load channel runs at every stage.
    assert DodFmLoad.id == "dod.fm.load"
    assert DodFmLoad.severity == "FAIL"
    assert DodFmLoad.stage is None


def test_fm_degraded_pins_id_severity_stage() -> None:
    # Why: §3/§6 — `dod.fm.degraded` is the coined companion id (FM002);
    # WARN severity, stage None (§3's WA001 degraded channel).
    assert DodFmDegraded.id == "dod.fm.degraded"
    assert DodFmDegraded.severity == "WARN"
    assert DodFmDegraded.stage is None


def test_id_integrity_pins_id_severity_stage() -> None:
    # Why: §3/§10 — `dod.id.integrity` is the coined id (ID001); severity
    # FAIL by human ruling 2026-12-19 (gap G14); stage None per G9 (the
    # run_all equality filter cannot represent a stage range).
    assert DodIdIntegrity.id == "dod.id.integrity"
    assert DodIdIntegrity.severity == "FAIL"
    assert DodIdIntegrity.stage is None


# ------------------------------------------------- FM001: dod.fm.load — the ws.problems channel (§3 amended, G6)


def test_fm_load_clean_workspace_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — a well-formed block loads cleanly; the loader
    # records nothing in ws.problems, so FM001 stays silent.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodFmLoad().run(_h1_ctx(tmp_path))
    assert result.findings == ()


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


def test_fm_degraded_plain_doc_without_block_is_not_degraded(tmp_path: Path) -> None:
    # Why: §3 — WA001 fires only on malformed-but-present blocks; a plain
    # document with no front-matter block at all is not degraded, so FM002
    # stays silent. (Its missing id is FM001's channel, not this class's.)
    _write(tmp_path / "docs" / "REQ-0005.md", "Just body text, no front matter.\n")
    result = DodFmDegraded().run(_h1_ctx(tmp_path))
    assert result.findings == ()


def test_fm_degraded_clean_workspace_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — a well-formed block is not degraded; no finding.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodFmDegraded().run(_h1_ctx(tmp_path))
    assert result.findings == ()


# ------------------------------------------------- ID001: dod.id.integrity — uniqueness, stem match, padding (§3, G9/G14)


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


def test_id_integrity_clean_workspace_has_no_findings(tmp_path: Path) -> None:
    # Why: §3's pass case — unique, stem-matched, zero-padded ids produce no
    # findings.
    _write(tmp_path / "docs" / "REQ-0001.md", "---\nid: REQ-0001\n---\nbody text\n")
    result = DodIdIntegrity().run(_h1_ctx(tmp_path))
    assert result.findings == ()
