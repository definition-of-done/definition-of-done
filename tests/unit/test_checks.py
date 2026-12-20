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
