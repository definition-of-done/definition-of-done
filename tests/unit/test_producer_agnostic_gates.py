# Trace: UC-0006
"""Contract pins for UC-0006 S1/S4 — the gates don't care who wrote the code.

Why this file exists: specs/UC-0006.feature is the approved behavior contract
for producer-agnostic gates (REQ-0001: artifacts and gates are the product;
agents are optional producers). S1 (hand-written artifacts pass the same
gates) and S4 (untraceable hand-written code is flagged with no producer
assumption) were the GAP slice of the test suite: no existing file pins them
end-to-end — test_gates.py pins the framework plumbing, test_checks.py pins
per-check mechanisms, test_trace.py pins the graph build contract. S3 (the
air-gap clause: every gate passes or fails on local files alone) was added
on the owner's 2026-12-29 ruling — INCLUDE, transitive reading. These
tests PIN LIVE behavior: every assertion here must pass as written against
the current code. A failing pin means contract-vs-code divergence and stops
the slice — never fix code or weaken the contract to make a pin pass.

Scenario coverage:

- S1 — a hand-authored fixture (REQ, UC, HLD, DD, PERSONA, spec, traced
  code, clean tests/) carrying no agent/producer marker anywhere, run
  through the full `dod check` pipeline (cmd_check's construction, direct
  API): zero findings across exactly the 20 canonical checks, trace markers
  resolve, and the report's schema, text, and JSON carry no
  producer/author/model dimension.
- S3 — the air-gap clause, pinned STATICALLY (owner ruling 2026-12-29:
  INCLUDE, transitive reading): a first-party import-graph walk from the
  gates package roots (dod.gates, dod.gates.checks) collects every
  absolute top-level module name the gate path imports, transitively, and
  the union must intersect the spec's literal forbidden set {socket,
  urllib, requests, httpx} EMPTY. Violations are diagnostic (module,
  importing file, line); an anti-vacuity guard pins that the walk actually
  traversed the graph instead of passing on an empty visit set.
- S4 — the same tree plus an untraced src/hacked.py: exactly one finding
  (dod.code.trace-public WARN), flagged exactly like an agent orphan — the
  same Finding schema, the same rendered report form, no producer
  distinction. The orphan-report form itself (dod.graph.orphan) is pinned
  on a minimal lone-PERSONA tree, the reference report S4 names.

Mapping notes (an honest record of what the contract's wording maps to):

- S4's WHEN says "`dod trace` runs", but the trace forest itself never
  carries code (G17's node vocabulary is artifacts and specs only); the
  live machinery for untraceable code is the check pipeline's
  dod.code.trace-public — named as such in docs/UC-0006.md's S4 note. S4
  is therefore pinned on the check pipeline, with the forest's JSON
  surface pinned separately as the producer-free node/edge schema.
- S1's THEN "tests exist and pass" has NO gate that executes a test suite
  (the gates consume files only — S3's air-gap design). The pinbable
  proxy: the fixture's tests/ tree exists, is discovered by the code
  scanner, carries a resolvable Trace citation, and dod.test.no-skip-xfail
  stays silent. The literal "pass" half is reported, not pinned.
- The forest's exit code IS now pinned — tests/unit/test_cli.py §3 pins
  the 2026-12-29 owner ruling (DD-0004 §1 PERSONA attachment amendment,
  issue #43; chain e86ef65/5cce8c3/35b8896): a cited PERSONA attaches
  under its citing UC (exit 0), a zero-citation PERSONA stays flagged
  (exit 1). The quirk this note once recorded (the cited PERSONA in an
  "unattached:" tail) is fixed; this file still pins the JSON schema
  only, never the exit.
- S3's four THENs map as follows. Clause 1 ("every gate passes or fails on
  local files alone") is enforced STRUCTURALLY: the S1 fixture tests run
  the whole pipeline over tmp_path files and nothing else (test_s1_*).
  Clause 2 ("the gate path makes no network calls") has exactly one static
  enforcement point in Python — importing a network module — and the
  import-graph scan IS that point; subprocess/ctypes workarounds are out
  of contract scope. Clause 3 ("imports no network module") is pinned
  literally on the spec's own four-name list, deliberately not widened
  (see _FORBIDDEN_NETWORK_MODULES). Clause 4 ("the full suite completes
  with no network access") is NOT unit-pinable without network isolation —
  it stays documented rationale, with true dynamic verification being a
  CI-level job (network-disabled container), explicitly out of scope here.
  Scope of "gate path": per ARCH-0001 §3 the L1 verify layer is the gates
  package plus its first-party transitive dependencies; cli.py is the §8
  runtime wrapper and is OUT of this pin.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterator
from dataclasses import fields
from pathlib import Path

import pytest

from dod.cli import _render_forest
from dod.codescan import CodeIndex
from dod.collection import Workspace
from dod.gates import _REGISTRY, CheckResult, Finding, GateContext, RunOptions, run_all
from dod.gates.checks import _TRACE_PUBLIC_SEVERITY, register_all
from dod.report import render_json, render_text
from dod.trace import TraceGraph


@pytest.fixture(autouse=True)
def _registered_gates() -> Iterator[None]:
    """Snapshot dod.gates._REGISTRY, register the 20 substrate checks, restore.

    Why registration lives in the fixture, not the test bodies: the
    determinism tests run the whole pipeline TWICE inside ONE test, and a
    second register_all() in one process raises DuplicateCheckError (the
    CLI's _checks_registered flag exists for the same once-per-process
    rule). Registering once per test here keeps every test's run_all()
    whole. Why snapshot/restore: the repo keeps no conftest.py (STD-0001
    §7) and the global registry must stay clean between files (gap G10) —
    the in-place restore keeps the module-level list's identity, exactly
    the test_gates.py `_restore_registry` pattern.
    """
    saved = list(_REGISTRY)
    register_all()
    yield
    _REGISTRY[:] = saved


# --- fixture content: a hand-authored workspace, no agent anywhere ----------
#
# Why this exact field set: HLD-0001 §2.2's required-fields table drives
# dod.artifact.fields (REQ: title/status/priority with the REQ-only status
# enum and the shared priority enum; UC: req/status/priority/personas;
# HLD: req/arch/status with arch presence-only; DD: hld/status; PERSONA:
# name). Bodies stay plain "body text" so the prose scanner (_PROSE_RE over
# artifact bodies) emits no accidental edges — the fixture's only edges are
# the declared ones. Literal "# Trace:" strings inside fixture constants
# are the established test_checks.py precedent.

_REQ_MD = """\
---
id: REQ-0001
title: Search must be fast
status: approved
priority: must
---
body text
"""

_UC_MD = """\
---
id: UC-0001
req: REQ-0001
status: draft
priority: should
personas: [PERSONA-0001]
---
body text
"""

_HLD_MD = """\
---
id: HLD-0001
req: REQ-0001
arch: ARCHITECTURE.md
status: approved
---
body text
"""

_DD_MD = """\
---
id: DD-0001
hld: HLD-0001
status: approved
---
body text
"""

_PERSONA_MD = """\
---
id: PERSONA-0001
name: Vera
---
body text
"""

# Why this exact feature text: the test_checks.py _FEATURE_OK precedent —
# a header comment block (id/uc/req) plus one valid Gherkin scenario. The
# `# req:` line yields NO graph edge (the 2026-12-17 amendment: no
# (SPEC, REQ) pair exists), so it cannot perturb the zero-finding pin.
_FEATURE_OK = """\
# ---
# id: SPEC-UC-0001
# uc: UC-0001
# req: REQ-0001
# ---

Feature: UC-0001 gate pass
  Scenario: happy path
    Given a clean workspace
    When dod check runs
    Then all findings are absent
"""

# Why the geometry: the Trace comment sits on line 4, the def on line 5 —
# inside TC001's literal 3-preceding-lines window (lines 2-4), so the
# citation resolves and the check stays silent.
_IMPL_PY = '''\
"""The answer module, hand-written."""


# Trace: DD-0001
def answer() -> int:
    return 42
'''

# Why this shape: the Trace citation on line 1 resolves the def on line 2
# (window = line 1), giving the graph its test_covers_uc edge; no
# skip/xfail marker keeps dod.test.no-skip-xfail silent. The body is a
# true assertion (6 * 7 == 42) — the fixture's tests would pass if run,
# which is exactly why their existence, tracedness, and marker-cleanliness
# are the only pinbable halves of S1's "tests exist and pass" (see the
# module docstring's mapping notes).
_TEST_IMPL_PY = """\
# Trace: UC-0001
def test_answer_contract_holds() -> None:
    assert 6 * 7 == 42
"""

# Why this geometry: docstring on line 1, blanks on 2-3, def on line 4 —
# the 3-line window (lines 1-3) carries no Trace comment, so TC001 flags
# the def at line 4. The only untraced public def in the S4 tree.
_HACKED_PY = (
    '"""A late-Friday shortcut, straight into main."""\n'
    "\n"
    "\n"
    "def quick_patch(data: list[int]) -> list[int]:\n"
    "    return [n + 1 for n in data]\n"
)


def _write(path: Path, text: str) -> None:
    """Write *text* to *path*, creating parent directories as needed.

    Why: fixtures place the hand-authored workspace under tmp_path; one
    line per file keeps each test's setup readable (STD-0001 §7: tmp_path
    only, the repo tree is never touched).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _hand_authored_workspace(root: Path, *, hacked: bool = False) -> None:
    """Populate *root* with the full hand-authored fixture chain.

    Why the full chain (REQ→UC→HLD→DD + PERSONA + spec + traced code +
    clean tests/): S1's THEN "the result is exactly what an agent's change
    must pass" means a CLEAN run — zero findings — and a partial chain
    fails artifact.fields/coverage/dangling checks for reasons that have
    nothing to do with producer-agnosticism. The full chain is the only
    fixture shape that isolates the contract under test.

    Why no roles/, AGENTS.md, or .dod/ anywhere: the GIVEN says "hand-
    authored with no agent anywhere" — the fixture carries no agent-workforce
    machinery, so no gate output could be reading it.
    """
    _write(root / "docs" / "REQ-0001.md", _REQ_MD)
    _write(root / "docs" / "UC-0001.md", _UC_MD)
    _write(root / "docs" / "HLD-0001.md", _HLD_MD)
    _write(root / "docs" / "DD-0001.md", _DD_MD)
    _write(root / "docs" / "PERSONA-0001.md", _PERSONA_MD)
    _write(root / "specs" / "UC-0001.feature", _FEATURE_OK)
    _write(root / "src" / "impl.py", _IMPL_PY)
    _write(root / "tests" / "test_impl.py", _TEST_IMPL_PY)
    if hacked:
        _write(root / "src" / "hacked.py", _HACKED_PY)


def _pipeline(root: Path) -> tuple[list[CheckResult], GateContext]:
    """Run the whole `dod check` pipeline over *root*; return (results, ctx).

    Why this exact construction: it mirrors cmd_check line for line (one
    Workspace, one CodeIndex.scan reused as the graph's trace source AND
    the GateContext.code, TraceGraph.build with trace_sources=(code,),
    all_specs(), GateContext, run_all) — the only difference is the CLI
    wrapper (discover, argv, stdout), which is not what UC-0006 contracts.
    RunOptions() defaults mean stage=None ("all"), fix=False, json=False:
    every registered check runs, exactly as `dod check` with no flags.
    """
    workspace = Workspace(root)
    code = CodeIndex.scan(root)
    graph = TraceGraph()
    graph.build(workspace, trace_sources=(code,))
    specs = workspace.all_specs()
    ctx = GateContext(
        ws=workspace,
        graph=graph,
        specs=specs,
        code=code,
        options=RunOptions(),
    )
    return run_all(ctx), ctx


# Why this exact set: transcribed from the registry smoke test's literal
# (test_checks.py) — the 20 canonical dod.* ids, never guessed (TR002
# retired 2027-01-02, DD-0003 §10). The 20th, dod.install.wired, came from
# REQ-0004's D6 decision (registered through register_all). S1 pins
# "the result is exactly what an agent's change must pass": the gate set is
# fixed, so a producer cannot face a different (or extra) bar than anyone
# else.
_CANONICAL_20 = frozenset({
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
    "dod.install.wired",
})

# Why this word list: S1's THEN "no gate finding or output assumes a model
# wrote any of it" — the scan is the mechanical reading of that clause.
# Word-bounded, case-insensitive matching, so "ai" never matches inside
# "maintain" and every hit names a real producer assumption. Returning the
# HIT LIST (not a bool) means a failing pin names the offending word.
_PRODUCER_WORDS: tuple[str, ...] = (
    "agent", "agents", "model", "models", "llm", "llms", "ai",
    "claude", "gpt", "copilot", "cursor", "openai", "anthropic",
    "author", "authors", "producer", "producers", "wrote",
    "human", "humans", "vendor", "vendors",
)


def _producer_vocabulary_hits(text: str) -> list[str]:
    """Every producer-assumption word appearing in *text*, as a hit list."""
    lowered = text.lower()
    return [word for word in _PRODUCER_WORDS if re.search(rf"\b{word}\b", lowered)]


# --- S1: hand-written artifacts pass the same gates -------------------------


# Trace: UC-0006
def test_s1_hand_authored_tree_passes_the_full_pipeline_clean(tmp_path: Path) -> None:
    # Why: S1's whole THEN chain in one run — GIVEN the hand-authored tree
    # (pinned below: no roles/, no AGENTS.md, no .dod/ — no agent machinery
    # anywhere), WHEN the pipeline gates run, THEN the spec parses (the
    # dod.spec.parse result runs and stays silent), trace markers resolve
    # (the positive edge assertions below: the code citation and the test
    # citation both exist and nothing dangles), and the result is exactly
    # what an agent's change must pass — the fixed canonical 20-check gate
    # set, verdict PASS, zero findings. The per-check silences pin the
    # checks that WOULD fire on malformed input (spec.parse, trace.dangling,
    # trace-public, no-skip-xfail): their quiet here is the contract, not
    # an absence of execution.
    _hand_authored_workspace(tmp_path)
    # GIVEN pins: the fixture carries no agent-workforce machinery, so no
    # gate output could be reading a producer from it.
    assert not (tmp_path / "roles").exists()
    assert not (tmp_path / "AGENTS.md").exists()
    assert not (tmp_path / ".dod").exists()

    results, ctx = _pipeline(tmp_path)

    # The gate set is fixed: exactly the 20 canonical checks ran.
    assert len(results) == 20
    assert {r.check_id for r in results} == _CANONICAL_20
    assert all(r.ok for r in results)
    findings = [f for r in results for f in r.findings]
    assert findings == []

    # Per-THEN silences: the four checks that fire on malformed input.
    by_id = {r.check_id: r for r in results}
    assert by_id["dod.spec.parse"].findings == ()
    assert by_id["dod.trace.dangling"].findings == ()
    assert by_id["dod.code.trace-public"].findings == ()
    assert by_id["dod.test.no-skip-xfail"].findings == ()

    # "Tests exist and pass" proxy (the module docstring's mapping note):
    # the fixture's tests/ tree is discovered by the scanner — it exists as
    # far as the gates are concerned — and its traced, marker-clean shape is
    # what dod.test.no-skip-xfail's silence above attests. No gate executes
    # the suite (files-only by design), so the literal "pass" half is not
    # pinnable by any gate; the proxy is the contract's observable half.
    assert (tmp_path / "tests" / "test_impl.py") in ctx.code.files()

    # "Trace markers resolve": both code citations exist as edges, and no
    # edge in the graph dangles (a dangling citation would be a lie TR001
    # owns — its silence above plus these positive edges is the pin).
    impl_edges = ctx.graph.edges(type="code_implements_dd")
    assert len(impl_edges) == 1
    assert impl_edges[0].frm == str(tmp_path / "src" / "impl.py")
    assert impl_edges[0].to == "DD-0001"
    test_edges = ctx.graph.edges(type="test_covers_uc")
    assert len(test_edges) == 1
    assert test_edges[0].frm == str(tmp_path / "tests" / "test_impl.py")
    assert test_edges[0].to == "UC-0001"
    assert all(not edge.dangling for edge in ctx.graph.edges())

    # The verdict CI greps, byte-exact: 20 checks, zero findings, PASS.
    assert render_text(results, color=False) == (
        "20 checks, 0 findings (0 fixable) -> PASS\n"
    )
    payload = json.loads(render_json(results, started_ms=0))
    assert payload["version"] == 1
    assert payload["ok"] is True


# Trace: UC-0006
def test_s1_report_output_carries_no_producer_vocabulary(tmp_path: Path) -> None:
    # Why: S1's final THEN — "no gate finding or output assumes a model
    # wrote any of it". Both report surfaces (the text report and the JSON
    # report) are scanned for producer-assumption vocabulary; on the clean
    # tree the text surface is the footer alone and the JSON surface is the
    # SchemaVersion-1 skeleton, so the scan is over the exact bytes `dod
    # check` would emit. The hit-list helper means a divergence names the
    # word instead of just failing.
    _hand_authored_workspace(tmp_path)
    results, _ctx = _pipeline(tmp_path)
    text = render_text(results, color=False)
    payload = json.loads(render_json(results, started_ms=0))
    assert _producer_vocabulary_hits(text) == []
    assert _producer_vocabulary_hits(json.dumps(payload)) == []


# Trace: UC-0006
def test_s1_gate_data_shapes_carry_no_producer_dimension(tmp_path: Path) -> None:
    # Why: the schema half of the same THEN — the structures every finding
    # and every report element rides on have no field that could carry a
    # producer dimension (no author, no model, no vendor). Finding and
    # GateContext field sets are pinned from the dataclasses themselves;
    # the JSON report's finding/check/top-level key sets are pinned from a
    # synthetic sample, so the machine-readable surface carries the same
    # producer-free schema as the text surface.
    _hand_authored_workspace(tmp_path)
    assert {f.name for f in fields(Finding)} == {
        "check", "severity", "path", "line", "message", "fixable",
    }
    assert {f.name for f in fields(GateContext)} == {
        "ws", "graph", "specs", "code", "options",
    }
    sample = CheckResult(
        check_id="dod.fm.load",
        stage=None,
        findings=(Finding("dod.fm.load", "FAIL", "docs/REQ-0001.md", 1,
                          "sample defect", False),),
    )
    payload = json.loads(render_json([sample], started_ms=0))
    assert set(payload) == {"version", "ok", "duration_ms", "checks"}
    assert set(payload["checks"][0]) == {"id", "stage", "ok", "findings"}
    assert set(payload["checks"][0]["findings"][0]) == {
        "check", "severity", "path", "line", "message", "fixable",
    }


# Trace: UC-0006
def test_s1_pipeline_output_is_deterministic_across_fresh_runs(tmp_path: Path) -> None:
    # Why: "the result is exactly what an agent's change must pass" is only
    # meaningful if the result is reproducible — two fresh pipeline runs
    # over the same tree (fresh Workspace, CodeIndex, graph, context) must
    # yield identical CheckResult structures and byte-identical text
    # reports. The JSON surface is deliberately excluded from the byte
    # comparison: render_json reads the monotonic end clock for
    # duration_ms (G11) — the one pinned impurity — so two renders differ
    # in that field alone and a byte-compare would pin nothing about S1.
    _hand_authored_workspace(tmp_path)
    results_a, _ctx_a = _pipeline(tmp_path)
    results_b, _ctx_b = _pipeline(tmp_path)
    assert results_a == results_b
    assert render_text(results_a, color=False) == render_text(results_b, color=False)


# --- S3: every gate passes or fails on local files alone (air gap) ----------

# Why this exact set: the spec's literal list — UC-0006 S3 THEN "the gate
# path imports no network module (socket, urllib, requests, httpx)".
# DELIBERATELY NOT WIDENED: http.client, urllib3, aiohttp, etc. are real
# network modules too, but adding them would be a CONTRACT AMENDMENT for
# the owner to rule on, not a test tweak — the spec's THEN list grows first
# (Golden Rule), then this set. Until then, a gate importing http.client is
# out of contract, not a hole this pin pretends to cover.
_FORBIDDEN_NETWORK_MODULES = frozenset({"socket", "urllib", "requests", "httpx"})

# Why the constant: every first-party edge in the scan is dod.*-rooted;
# naming the package once keeps the resolver branches readable.
_PKG = "dod"


def _first_party_modules(repo_root: Path) -> dict[str, Path]:
    """Walk src/dod/**/*.py → {module name: file}, the scan's universe.

    Why a walk and not importlib: the pin is STATIC — it must describe the
    source as it sits on disk, name the file for every edge, and not depend
    on import order or site-packages layout. __init__.py maps to its
    package name (src/dod/gates/__init__.py → dod.gates); every other .py
    maps to its dotted path (src/dod/gates/checks.py → dod.gates.checks).
    """
    src = repo_root / "src"
    modules: dict[str, Path] = {}
    for py in sorted(src.rglob("*.py")):
        parts = list(py.relative_to(src).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        modules[".".join(parts)] = py
    return modules


def _scan_module(
    py_file: Path, module_name: str, first_party: dict[str, Path]
) -> tuple[set[str], set[str], list[tuple[str, int]], list[tuple[Path, int, str]]]:
    """One module's imports, parsed with ast — no imports executed.

    Returns (absolute top-level names, first-party edges, absolute-import
    (name, line) pairs, anomalies). The four pieces serve the pin:

    - absolute top-level names feed the forbidden-set union (`import a.b.c`
      contributes root "a"; `from a.b import c` contributes root "a").
      Relative imports bind no absolute name. `from __future__ import ...`
      is a compiler directive, not a module import — neither contributes.
    - first-party edges are the BFS's adjacency list: dod.* names resolved
      against *first_party*, relative imports resolved against the
      importing module's own package (level 1 = the package, level 2 = its
      parent, ...).
    - (name, line) pairs let a violation name the importing line, not just
      the module.
    - anomalies are (file, line, statement) for dod.*-rooted absolute
      imports that resolve to NO in-package module, and relative levels
      that climb past the package root. Both would be ImportError at
      runtime; a scan that silently dropped them would under-report the
      graph, so the test fails on them instead of skipping (owner rule:
      never silently skip an unresolvable first-party edge).
    """
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    # Relative level 1 = the importing module's own package: a non-package
    # module (dod.gates.checks) sits in package dod.gates; a package
    # (__init__.py) IS its own base.
    package = (
        module_name
        if py_file.name == "__init__.py"
        else module_name.rsplit(".", 1)[0]
    )

    top_names: set[str] = set()
    edges: set[str] = set()
    abs_imports: list[tuple[str, int]] = []
    anomalies: list[tuple[Path, int, str]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                top_names.add(root)
                abs_imports.append((root, node.lineno))
                if root == _PKG:
                    # `import dod.x.y` binds the full dotted path; it must
                    # exist as a module or the import is broken at runtime.
                    if alias.name in first_party:
                        edges.add(alias.name)
                    else:
                        anomalies.append(
                            (py_file, node.lineno, f"import {alias.name}")
                        )
        elif isinstance(node, ast.ImportFrom):
            stmt = (
                f"from {'.' * node.level}{node.module or ''} "
                f"import {', '.join(a.name for a in node.names)}"
            )
            if node.level == 0:
                if node.module == "__future__":
                    continue  # compiler directive, not a module import
                # A level-0 import always carries a module path (parser
                # guarantee); the root is what the union records.
                root = node.module.split(".", 1)[0]
                top_names.add(root)
                abs_imports.append((root, node.lineno))
                if root == _PKG:
                    # `from dod.a.b import c`: c may itself be a submodule
                    # (dod.a.b.c) or a symbol inside dod.a.b — the module
                    # path must resolve; submodule hits join the edges too.
                    cands = [node.module] + [
                        f"{node.module}.{a.name}"
                        for a in node.names
                        if a.name != "*"
                    ]
                    hits = [c for c in cands if c in first_party]
                    if not hits:
                        anomalies.append((py_file, node.lineno, stmt))
                    edges.update(hits)
            else:
                # Relative: level 1 = the package, level 2 = its parent, ...
                parts = package.split(".")
                drop = node.level - 1
                if drop >= len(parts):
                    anomalies.append(
                        (py_file, node.lineno, stmt + " (climbs past the package root)")
                    )
                    continue
                base = ".".join(parts[: len(parts) - drop])
                if node.module is None:
                    # `from . import x`: x is a submodule of base or a
                    # symbol re-exported from base — either way the
                    # dependency is on base itself, which is always
                    # first-party (it is the package of a module being
                    # scanned). No anomaly in the symbol case: the pattern
                    # is legal and introduces no module edge beyond base.
                    edges.add(base)
                    for alias in node.names:
                        if alias.name != "*" and f"{base}.{alias.name}" in first_party:
                            edges.add(f"{base}.{alias.name}")
                else:
                    # `from .foo import bar`: foo is a module reference and
                    # must resolve — dod.foo missing is an ImportError at
                    # runtime, so it is an anomaly, not a silent skip.
                    full = f"{base}.{node.module}"
                    if full not in first_party:
                        anomalies.append((py_file, node.lineno, stmt))
                        continue
                    edges.add(full)
                    for alias in node.names:
                        if alias.name != "*" and f"{full}.{alias.name}" in first_party:
                            edges.add(f"{full}.{alias.name}")

    return top_names, edges, abs_imports, anomalies


# Trace: UC-0006
def test_s3_gate_path_import_graph_has_no_network_modules() -> None:
    # Why: S3's THEN clauses, pinned statically per the owner ruling
    # (INCLUDE, transitive reading; clause mapping in the module docstring).
    # Clause 3 — "the gate path imports no network module (socket, urllib,
    # requests, httpx)" — has exactly one definitive enforcement point in
    # Python: a network call requires importing a network module first. So
    # the pin walks the gate path's import graph transitively (BFS from the
    # gates package roots, first-party edges only), unions every absolute
    # top-level module name it finds, and asserts the union intersects the
    # forbidden set EMPTY. It is a pure regression guard today (zero
    # network-module imports anywhere in src/): a future check that pulls
    # in `requests` goes red at the ARCH-0001 §3 boundary. Clause 1
    # ("passes or fails on local files alone") is enforced structurally by
    # the S1 fixture tests; clause 2's runtime face IS this scan (a gate
    # calling the network without importing a network module would be
    # subprocess/ctypes shenanigans, out of contract scope); clause 4 is
    # not unit-pinable and stays documented rationale (module docstring).
    #
    # Scope of "gate path": per ARCH-0001 §3 the L1 verify layer is the
    # gates package plus its first-party transitive dependencies. cli.py is
    # the §8 runtime wrapper and is deliberately OUT — and unreachable
    # anyway: only cli imports the gates, never the reverse.
    #
    # Anti-vacuity: a walk that visits nothing passes every intersection
    # check silently, so the guards below pin that the roots were visited,
    # that real first-party edges were crossed (dod.trace is imported by
    # dod.gates itself, dod.index by dod.gates.checks itself — neither is a
    # root, so their presence proves the BFS left the roots in both
    # directions), and that the name-collection half ran at all.
    repo_root = Path(__file__).resolve().parents[2]
    first_party = _first_party_modules(repo_root)

    roots = ("dod.gates", "dod.gates.checks")
    visited: dict[str, Path] = {}
    union: set[str] = set()
    violations: list[tuple[str, Path, int]] = []
    anomalies: list[tuple[Path, int, str]] = []

    queue = list(roots)
    while queue:
        name = queue.pop()
        if name in visited:
            continue
        py_file = first_party[name]
        visited[name] = py_file
        top_names, edges, abs_imports, module_anomalies = _scan_module(
            py_file, name, first_party
        )
        union |= top_names
        anomalies.extend(module_anomalies)
        violations.extend(
            (mod, py_file, line) for mod, line in abs_imports
            if mod in _FORBIDDEN_NETWORK_MODULES
        )
        queue.extend(edges)

    # Anti-vacuity guards (read these before trusting a green result).
    assert set(roots) <= set(visited)
    assert {"dod.trace", "dod.index"} <= set(visited)
    assert union, "name collection returned nothing — the scan itself is broken"

    # Unresolvable first-party edges fail the pin instead of silently
    # shrinking the graph (owner rule: never silently skip).
    assert anomalies == [], f"unresolvable first-party import(s): {anomalies}"

    # The contract: union of every absolute top-level module name on the
    # gate path ∩ forbidden set = ∅. The message names module, file, line.
    assert not violations, (
        "gate path imports a network module (UC-0006 S3 / ARCH-0001 §3): "
        + "; ".join(
            f"{mod} imported at {path}:{line}" for mod, path, line in violations
        )
    )


# --- S4: untraceable hand-written code is flagged with no producer assumption


# Trace: UC-0006
def test_s4_untraced_code_is_flagged_exactly_like_an_orphan(tmp_path: Path) -> None:
    # Why: S4's THENs — Sam skips the artifact chain one late Friday and
    # hacks code directly; his untraceable code is flagged, and the report
    # has the same form as an agent orphan's report — no human/agent
    # distinction. The mapping (module docstring): the live machinery is
    # dod.code.trace-public (docs/UC-0006.md's S4 note), so the pin is the
    # check pipeline's output. "Flagged exactly like an orphan" = the same
    # one-finding-per-defect granularity, the same Finding schema, and the
    # same rendered report form (path:line: SEVERITY [id] message + footer)
    # — the WARN is what an orphan gets: flagged, not fatal, and the run's
    # verdict still reads PASS (WARNs never fail the gate). The exact
    # message pins the what/where/next-step shape (§9.3) with no producer
    # word anywhere; the vocabulary scan is over this run's own bytes.
    _hand_authored_workspace(tmp_path, hacked=True)
    results, _ctx = _pipeline(tmp_path)
    findings = [f for r in results for f in r.findings]
    assert len(findings) == 1
    finding = findings[0]
    hacked_path = str(tmp_path / "src" / "hacked.py")
    assert finding.check == "dod.code.trace-public"
    assert finding.severity == _TRACE_PUBLIC_SEVERITY
    assert finding.path == hacked_path
    assert finding.line == 4
    assert finding.message == (
        f"{hacked_path}:4 — public function `quick_patch` has no Trace "
        f"comment within the 3 preceding lines — add one citing "
        f"the artifact it implements (e.g. # Trace: UC-0001) "
        f"directly above"
    )
    assert finding.fixable is False
    # Exactly one check fires: the traced siblings (impl.py, test_impl.py)
    # stay silent, so the flag is about the hack, not the tree.
    assert {r.check_id for r in results if r.findings} == {"dod.code.trace-public"}
    # The same report form an orphan gets: one rendered line + the footer,
    # WARN verdict PASS (WARNs never fail), producer-free bytes.
    text = render_text(results, color=False)
    assert text == (
        f"{hacked_path}:4: {_TRACE_PUBLIC_SEVERITY} "
        f"[dod.code.trace-public] {finding.message}\n"
        f"20 checks, 1 findings (0 fixable) -> PASS\n"
    )
    assert _producer_vocabulary_hits(text) == []


# Trace: UC-0006
def test_s4_forest_json_schema_carries_no_producer_field(tmp_path: Path) -> None:
    # Why: S4's report-form THEN, on the trace surface itself. The forest
    # (dod trace) is the OTHER report the scenario names, and its JSON
    # surface is pinned as schema: the node vocabulary is artifacts and
    # specs only (G17) — no CODE node, no producer node, no author field
    # on any node or edge. The node set is pinned exactly (five artifacts +
    # one spec, all from the hand-authored chain), the edge key set is
    # pinned, and the orphans list is empty (every node connected).
    #
    # Why this test does not pin the exit: the forest exit IS now pinned
    # in tests/unit/test_cli.py §3 per the 2026-12-29 owner ruling (DD-0004
    # §1 PERSONA attachment amendment, issue #43) — the "unattached
    # PERSONA tail" quirk this note once recorded is fixed (mapping notes
    # above).
    _hand_authored_workspace(tmp_path, hacked=True)
    _results, ctx = _pipeline(tmp_path)
    out, _exit_code = _render_forest(ctx.graph, as_json=True)
    payload = json.loads(out)
    assert set(payload) == {"schema_version", "nodes", "edges", "orphans"}
    assert payload["schema_version"] == 1
    assert {(n["id"], n["kind"]) for n in payload["nodes"]} == {
        ("REQ-0001", "REQ"),
        ("UC-0001", "UC"),
        ("PERSONA-0001", "PERSONA"),
        ("HLD-0001", "HLD"),
        ("DD-0001", "DD"),
        ("SPEC-UC-0001", "SPEC"),
    }
    for node in payload["nodes"]:
        assert set(node) == {"id", "kind"}
    for edge in payload["edges"]:
        assert set(edge) == {"type", "frm", "to", "file", "line", "dangling"}
    assert payload["orphans"] == []
    assert _producer_vocabulary_hits(out) == []


# Trace: UC-0006
def test_s4_lone_persona_orphan_report_is_producer_free(tmp_path: Path) -> None:
    # Why: the orphan-report form itself — S4's "the report has the same
    # form as an agent orphan's report". The minimal reference: a tree with
    # exactly one artifact (docs/PERSONA-0001.md, valid front matter, zero
    # edges) yields exactly one finding — dod.graph.orphan WARN — and every
    # surface of that report (the Finding schema, the message, the rendered
    # line) is producer-free: it names the node, the kind, and the fix
    # (connect or exclude), and nothing else. This is the report shape the
    # hacked-code flag rides on: same schema, same renderer, same form.
    _write(tmp_path / "docs" / "PERSONA-0001.md", _PERSONA_MD)
    results, ctx = _pipeline(tmp_path)
    findings = [f for r in results for f in r.findings]
    assert len(findings) == 1
    finding = findings[0]
    persona_path = str(tmp_path / "docs" / "PERSONA-0001.md")
    assert finding.check == "dod.graph.orphan"
    assert finding.severity == "WARN"
    assert finding.path == persona_path
    assert finding.line is None
    assert finding.message == (
        "PERSONA-0001 is a PERSONA node with no edges in the trace graph — "
        "connect it (add the missing front-matter link) or exclude it "
        "in .dodignore"
    )
    assert finding.fixable is False
    # The mechanism underneath: the graph's own orphan vocabulary agrees.
    assert ctx.graph.orphans("PERSONA") == {"PERSONA-0001"}
    text = render_text(results, color=False)
    assert text == (
        f"{persona_path}: WARN [dod.graph.orphan] {finding.message}\n"
        f"20 checks, 1 findings (0 fixable) -> PASS\n"
    )
    assert _producer_vocabulary_hits(text) == []


# Trace: UC-0006
def test_s4_pipeline_output_is_deterministic_across_fresh_runs(tmp_path: Path) -> None:
    # Why: the S4 flag must be as reproducible as the S1 pass — "flagged
    # exactly like an agent orphan" includes determinism: two fresh
    # pipeline runs over the hacked tree yield identical CheckResult
    # structures and byte-identical text reports (the JSON surface is
    # excluded for the same G11 duration_ms reason as the S1 test).
    _hand_authored_workspace(tmp_path, hacked=True)
    results_a, _ctx_a = _pipeline(tmp_path)
    results_b, _ctx_b = _pipeline(tmp_path)
    assert results_a == results_b
    assert render_text(results_a, color=False) == render_text(results_b, color=False)
