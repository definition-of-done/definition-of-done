# Trace: DD-0002 §2
"""Failing tests for the golden-document templates exclusion — owner ruling
2026-12-30, issue #42 (contract: DD-0002 §2 + §10's 2026-12-30 entry).

Why: `docs/templates/` holds writing templates — golden documents that
operate outside the rules of other artifacts — and NOT artifact kinds. The
concrete case is the PR-7 brief template `docs/templates/BRIEF.md` (landed
`11521c5`): a human-facing writing template, not a governed artifact, with
no front matter and no id. The generic `docs_dir/**/*.md` walk in
`all_artifacts()` over-collected it: `load_artifact` raised AR002 ("field
'id' is required") and the `dod.fm.load` channel reported the template as a
broken artifact — measured 2026-12-30 at `3022aba`, 1 of 3 FAILs under
`dod check all` (issue #42).

The live ruling: any `.md` under `docs/templates/` — the first path segment
relative to docs_dir is `templates`, any depth below — is a golden
document, never an artifact candidate, excluded from every discovery walk
by default; `dod check --include-templates` is the opt-in audit switch, on
`dod check` only (every other command keeps the default exclusion). This
file pins the default exclusion, the first-segment boundary (a sibling
`docs/other/templates/` is NOT exempt), the opt-in, the AR002 guardrail
for real artifacts outside templates/, and the CLI surface. Rejected
alternatives (recorded in §10): front-matter the template — forces a fake
id/status onto a non-artifact; fm.load-side filter — exclusion knowledge
belongs in discovery (#39's 2026-12-29 entry already rejected that
placement).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dod.cli import main
from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import GateContext, RunOptions
from dod.gates.checks import DodFmLoad
from dod.trace import TraceGraph


def _write(path: Path, text: str) -> Path:
    """Write *text* to *path*, creating parent dirs; return the path.

    Why: fixtures build real trees under tmp_path (STD-0001 §7: no mocking,
    the repo tree is never touched), and several need nested dirs that do
    not exist yet.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _md(id_: str) -> str:
    """Minimal VALID artifact document whose front-matter id is *id_*."""
    return f"---\nid: {id_}\n---\nbody\n"


def _template_md() -> str:
    """The real BRIEF.md shape: NO front matter, prose on line 1.

    Why this shape: it mirrors the actual `docs/templates/BRIEF.md` (the
    PR-7 template) — a writing template with no metadata block, so
    `load_artifact` parses no front matter and raises AR002 on the missing
    `id`: exactly the defect the walk used to record for the template.
    """
    return (
        "# Brief template (PR-7)\n"
        "\n"
        "How to write any human-facing question, decision brief, signoff\n"
        "request, or check-in.\n"
    )


# Trace: DD-0002 §2
def test_template_excluded_by_default(tmp_path: Path) -> None:
    """The golden template never enters the artifact walk by default, and
    its (non-)id never lands in problems or in the fm.load channel."""
    # Why: owner ruling 2026-12-30 (issue #42) — templates are golden
    # documents operating outside the rules of other artifacts, so a
    # `docs/templates/` file is never an artifact candidate. Red state: the
    # walk loads BRIEF.md, raises AR002, records it in problems → the
    # `problems == []` and the fm.load-silence asserts fail (the real
    # repo's `dod check all` shows this exact FAIL, measured 2026-12-30 at
    # `3022aba`). The valid sibling artifact pins that the walk still runs
    # around the excluded file.
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "templates" / "BRIEF.md", _template_md())
    req = _write(tmp_path / "docs" / "REQ-0001.md", _md("REQ-0001"))

    ws = Workspace(tmp_path)
    arts = ws.all_artifacts()

    assert [a.path for a in arts] == [req]  # template excluded, REQ kept
    assert ws.problems == []  # no AR002 recorded for the template

    graph = TraceGraph()
    graph.build(ws)  # the walk that used to record the template's AR002
    ctx = GateContext(
        ws=ws,
        graph=graph,
        specs=ws.all_specs(),
        code=CodeIndex(),
        options=RunOptions(),
    )
    assert DodFmLoad().run(ctx).findings == ()


# Trace: DD-0002 §2
def test_nested_template_excluded(tmp_path: Path) -> None:
    """Any `.md` at any depth under `docs/templates/` is golden — a nested
    template is excluded too (the first-segment rule, not the exact path)."""
    # Why: the ruling exempts the whole `docs/templates/` subtree — "any
    # depth below" — so the skip keys on the path's first segment relative
    # to docs_dir, never on the exact file (the 2026-12-29 stem ruling's
    # reach, applied to the templates directory). Red state: both
    # templates are walked and both AR002s recorded → `problems == []`
    # fails (missing exclusion).
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "templates" / "BRIEF.md", _template_md())
    _write(tmp_path / "docs" / "templates" / "sub" / "x.md", _template_md())

    ws = Workspace(tmp_path)
    arts = ws.all_artifacts()

    assert arts == []  # both templates excluded
    assert ws.problems == []


# Trace: DD-0002 §2
def test_sibling_templates_dir_not_excluded(tmp_path: Path) -> None:
    """The exemption keys on the FIRST segment: `docs/other/templates/` is
    an ordinary directory whose files are collected, while the real
    `docs/templates/` stays excluded in the same tree."""
    # Why: the ruling names the `docs/templates` directory — a first-
    # segment rule, not "any directory named templates". This pin guards
    # the over-broad implementation: `"templates" in path.parts` would
    # exempt `docs/other/templates/` too and silently drop real artifacts
    # living there. Both halves live in one tree because the rule is a
    # boundary — the sibling must be collected WHILE the real template is
    # excluded. Red state: no exclusion exists yet → BRIEF.md's AR002
    # lands in problems → `problems == []` fails (missing exclusion); the
    # sibling assertion passes today and must keep passing after the fix.
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "templates" / "BRIEF.md", _template_md())
    z = _write(
        tmp_path / "docs" / "other" / "templates" / "z.md", _md("Z-0001")
    )

    ws = Workspace(tmp_path)
    arts = ws.all_artifacts()

    assert [a.path for a in arts] == [z]  # sibling templates/ NOT exempt
    assert ws.problems == []  # the real template's defect stays out


# Trace: DD-0002 §2
def test_include_templates_collects(tmp_path: Path) -> None:
    """The opt-in works: `include_templates=True` collects templates as
    usual — a well-formed one joins the artifacts, and the defective
    one's AR002 surfaces through problems and the fm.load channel."""
    # Why: the ruling makes `--include-templates` an AUDIT switch, not a
    # weakened gate — under it, templates are collected as usual and their
    # defects surface as usual. Two fixtures pin both halves of that
    # sentence: GUIDE-0001 (well-formed) proves collection (it appears in
    # all_artifacts()); BRIEF.md (real shape, no front matter) proves the
    # defect channel still bites (exactly one fm.load FAIL naming it —
    # the real repo's template FAIL, measured 2026-12-30 at `3022aba`).
    # Red state: Workspace has no include_templates parameter yet →
    # TypeError at construction (missing flag).
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "templates" / "BRIEF.md", _template_md())
    guide = _write(
        tmp_path / "docs" / "templates" / "GUIDE-0001.md", _md("GUIDE-0001")
    )
    req = _write(tmp_path / "docs" / "REQ-0001.md", _md("REQ-0001"))

    ws = Workspace(tmp_path, include_templates=True)
    arts = ws.all_artifacts()

    assert [a.path for a in arts] == [req, guide]  # templates collected
    assert any(
        "BRIEF.md" in p and "field 'id' is required" in p for p in ws.problems
    )  # the defect is recorded

    graph = TraceGraph()
    graph.build(ws)
    ctx = GateContext(
        ws=ws,
        graph=graph,
        specs=ws.all_specs(),
        code=CodeIndex(),
        options=RunOptions(),
    )
    findings = DodFmLoad().run(ctx).findings
    assert len(findings) == 1  # the template FAIL returns under the opt-in
    assert "BRIEF.md" in findings[0].path


# Trace: DD-0002 §2
def test_gate_not_weakened(tmp_path: Path) -> None:
    """AR002 guardrail: an id-less REAL artifact outside templates/ still
    FAILs — recorded exactly once — while the template's own defect stays
    out of the channel."""
    # Why: DD-0002 §10's 2026-12-30 guardrail — AR002/FM001 behavior for
    # real artifacts is UNCHANGED; the exemption must not become a hole in
    # the gate. The tree pairs the id-less real artifact (docs/REQ-9999.md)
    # with the defective template so the pin proves both halves at once:
    # the real artifact's defect is still recorded exactly once across
    # repeated walks (the 2026-12-29 dedupe is untouched), and the
    # template's is not. Red state: no exclusion yet → problems holds BOTH
    # AR002 records → `len(ws.problems) == 1` fails (missing exclusion).
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "templates" / "BRIEF.md", _template_md())
    _write(
        tmp_path / "docs" / "REQ-9999.md", "---\ntitle: No id here\n---\nbody\n"
    )

    ws = Workspace(tmp_path)
    first = ws.all_artifacts()
    second = ws.all_artifacts()

    assert first == [] and second == []  # nothing collectable remains
    assert len(ws.problems) == 1  # the real artifact, exactly once
    assert "REQ-9999.md" in ws.problems[0]  # names the defective file
    assert "field 'id' is required" in ws.problems[0]  # AR002's message


# Trace: DD-0002 §2
def test_check_include_templates_flag_accepted_and_default_silent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """CLI pin (test_cli.py pattern: main() in-process, return code read,
    never a raised SystemExit): `dod check --include-templates` is accepted
    on a tree holding a template and its defect surfaces; default
    `dod check` does not report template defects."""
    # Why: the ruling pins the switch to the `dod check` command line —
    # the flag must parse (an unknown flag exits 2 at argparse), and the
    # DEFAULT run must stay silent about templates while the opt-in run
    # surfaces the template's fm.load FAIL (audit switch, not a weakened
    # gate). Red state: `--include-templates` does not exist yet → the
    # opt-in run exits 2 (usage error, missing flag); the default run
    # reports BRIEF.md's FAIL (missing exclusion).
    (tmp_path / ".git").mkdir()  # discovery marker (DD-0001 §2)
    (tmp_path / "docs").mkdir()
    (tmp_path / "specs").mkdir()
    _write(tmp_path / "docs" / "templates" / "BRIEF.md", _template_md())

    main(["check", "--cwd", str(tmp_path)])
    rendered = capsys.readouterr().out
    assert "BRIEF.md" not in rendered  # default: template stays out

    code = main(["check", "--include-templates", "--cwd", str(tmp_path)])
    rendered = capsys.readouterr().out
    assert code in (0, 1)  # the flag parsed — not a usage error (2)
    assert "BRIEF.md" in rendered  # the opt-in surfaces the defect