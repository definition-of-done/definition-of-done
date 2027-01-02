# Trace: UC-0002
"""Trace graph and `dod trace` rendering — DD-0002 §1, §3, §4.

Why: every M3 command (trace, index, check) consumes one TraceGraph built
from the repository's artifacts, spec headers, and injected Trace sources.
Slice DD-0002h implements the §1/§3 contract: node admission (degraded and
empty-id artifacts skipped, duplicate ids fatal), structured field edges,
legality-filtered prose edges, TraceSource code edges, dropped self-edge
recording, the query API (edges/reachable/orphans), and the explain report
in text and JSON. The zero-logic declarations (the EDGE_TYPES table, the
TraceSource Protocol, the Edge dataclass, the two module-local error
classes) were already real in the stub — the tests pin them as data
(DD-0002 §1, §10 G9); every signature below is the one §1/§3 pin. Stdlib
only, zero runtime dependencies.
"""

from __future__ import annotations

import difflib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from dod.artifact import Artifact
from dod.collection import Workspace
from dod.errors import DodError

__all__ = [
    "EDGE_TYPES",
    "Edge",
    "TraceBuildError",
    "TraceGraph",
    "TraceNotFound",
    "TraceSource",
    "explain",
]

# Trace: DD-0002 §1
# Why: the table exists so edge names never change later (DD-0002 §1), and
# the direction convention is child -> parent (G1: `uc_covers_req` runs from
# the UC to the REQ it covers). Copied exactly from docs/DD-0002.md §1.
# ROLE/ENTRY are public surface only in this slice: M3 collects no role
# manifests or collateral packs (DD-0005 owns collateral; roles deferred).
# RFC joins with the other REQ-anchored kinds (DD-0002 §10 G12): research is
# a child of the REQ it informs, never a peer of the delivery chain.
# PERSONA joins with the v6 amendment (DD-0002 §10, OW-19: human ruling
# 2026-12-25, product owner, in session; signed off 2026-12-26): the UC
# `personas:` field references a PERSONA artifact. PERSONA is a new kind with
# one child->parent edge, so G10's acyclicity argument is unaffected.
EDGE_TYPES: dict[str, tuple[str, str]] = {
    "uc_covers_req": ("UC", "REQ"),
    "spec_implements_uc": ("SPEC", "UC"),
    "hld_fulfills_req": ("HLD", "REQ"),
    "dd_details_hld": ("DD", "HLD"),
    "dd_fulfills_req": ("DD", "REQ"),
    "rfc_informs_req": ("RFC", "REQ"),
    "test_covers_uc": ("CODE", "UC"),
    "test_covers_dd": ("CODE", "DD"),
    "code_implements_dd": ("CODE", "DD"),
    "role_serves_uc": ("ROLE", "UC"),
    "role_enforces_req": ("ROLE", "REQ"),
    "entry_supports": ("ENTRY", "REQ"),
    "entry_evidence": ("ENTRY", "CODE"),
    # v6 amendment (ruling 2026-12-25; signed off 2026-12-26 — human
    # ruling 2026-12-25, product owner, in session, OW-19): UC
    # `personas:` (list of PERSONA-\d{4} ids) → PERSONA artifact.
    "uc_references_persona": ("UC", "PERSONA"),
}

# In plain terms: finds artifact names written in ordinary prose —
# "REQ-0001", "UC-0002", "HLD-0003", "DD-0004" — a name standing on its
# own, so "XREQ-0001" hidden inside a longer word does not count.
# Why: §1 fixes the prose candidate pattern — a mention is exactly
# REQ/UC/HLD/DD plus a four-digit serial, word-bounded so "XREQ-0001"
# never matches. The capture group names the target kind the legality
# filter needs; the regex runs over artifact bodies only (the `id:` line
# is front matter, not prose — §1).
_PROSE_RE = re.compile(r"\b(REQ|UC|HLD|DD)-\d{4}\b")

# Why the mask (issue #40, DD-0002 §1; owner ruling 2026-12-30: "code
# formatting is not prose"; sources: issue #40 comments 8200637911,
# 8210050924, 8225878713): a citation inside a code span or a fenced block
# is an example, not a claim, so the prose scanner must never see it. The
# mask replaces every character of code formatting with 'x' — equal length,
# newlines verbatim, so every match offset (and the line numbers computed
# from them) stay identical to the human-visible ones — and 'x' matches no
# id prefix and cannot merge two citations, because the text between
# masked regions is real. A bare-prose citation of a nonexistent id still
# scans (TR001 guard): only code-formatted occurrences are removed.
_MASK_CHAR = "x"
_BACKTICK_RUN_RE = re.compile(r"`+")
# Why a table, not a per-call compile: re.search takes FLAGS as its third
# positional argument — there is no string-offset form — so the closer
# patterns are pre-compiled here and searched via .search(line, pos), the
# one search form that accepts a start offset. Index k-1 is the closer for
# a run of k backticks (k in 1..5); the look-arounds keep it MAXIMAL — a
# longer run (say 4 backticks closing a 3-open) is a different span opener
# in CommonMark, never this span's closer.
_SPAN_CLOSER_RES: tuple[re.Pattern[str], ...] = tuple(
    re.compile(rf"(?<!`)`{{{k}}}(?!`)") for k in range(1, 6)
)
# Why these two fence patterns: an opening fence is 0-3 leading spaces plus
# a run of >=3 backticks or tildes; a closing fence is the SAME character,
# a run at least as long as the opening, optionally followed by trailing
# whitespace only (so a line with fence chars plus content never closes).
_OPEN_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_CLOSE_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*$")

# Why these two: the TR002 self-citation exemptions of owner ruling
# 2026-12-30 (DD-0003 §10/§3). (1) The document's own FIRST H1 title
# line carries its id by definition — a name, not a citation. Indent
# 0-3 follows the same CommonMark window the fence patterns use, and
# "# " (space required) keeps "#tag" prose from matching. (2) An id
# occurrence immediately followed by "." + a lowercase letter is a
# filename token naming a sibling file ("DD-0002.plan" is a different
# artifact whose name contains this id). Both are deliberately NARROW:
# hyphen compounds ("DD-0002-owned") and sentence periods ("DD-0001.
# Done.") are NOT exempt — they remain genuine self-citations, or the
# check stops catching the copy-paste errors it exists for.
_H1_RE = re.compile(r"^ {0,3}# ")
_FILENAME_TAIL_RE = re.compile(r"\.[a-z]")


def _first_h1_line(text: str) -> int | None:
    """Return the 1-based line number of *text*'s first H1 line, else None.

    Why a first-match scan: the ruling exempts "the document's own first
    H1 title line" — the deterministic reading is the first heading line
    of the file text; the corpus carries exactly one H1 per document.
    """
    for i, ln in enumerate(text.split("\n"), 1):
        if _H1_RE.match(ln):
            return i
    return None


def _mask_inline_spans(line: str) -> str:
    """Mask CommonMark inline code spans in one non-fence line.

    Why per-line pairing: code spans never cross a newline, and fence
    masking takes precedence (callers only reach here for non-fence lines).
    A run of 1-5 backticks opens a span iff closed LATER ON THE SAME LINE
    by a maximal run of EXACTLY the same length; the delimiters plus
    interior are masked. An unclosed opener stays literal (CommonMark: an
    unmatched backtick run is literal text) — conservative, aligned with
    the TR001 guard. Runs longer than 5 are not spans (issue #40,
    DD-0002 §1).
    """
    chars = list(line)
    pos = 0
    while (match := _BACKTICK_RUN_RE.search(line, pos)) is not None:
        run_len = len(match.group(0))
        if run_len > 5:
            pos = match.end()
            continue
        # Why .search(line, pos): the compiled closer finds the first
        # maximal run of exactly run_len at or after the opener's end —
        # "closed LATER ON THE SAME LINE" (issue #40, DD-0002 §1).
        closer = _SPAN_CLOSER_RES[run_len - 1].search(line, match.end())
        if closer is None:
            pos = match.end()  # unclosed opener: stays literal
            continue
        for i in range(match.start(), closer.end()):
            chars[i] = _MASK_CHAR
        pos = closer.end()
    return "".join(chars)


def _mask_code(text: str) -> str:
    """Replace inline code spans and fenced blocks in *text* with 'x'.

    Why equal-length and newline-preserving: _prose_edges computes each
    citation's line from match offsets in this very string, so any length
    drift would misreport every line below the first masked region
    (DD-0002 §1, issue #40). Fence masking takes precedence over span
    masking: the body is processed line by line, and span pairing runs
    only on lines outside a fence. An unclosed opening fence masks to end
    of text (CommonMark: it runs to EOF).
    """
    out: list[str] = []
    fence_char = ""  # "" while outside a fence; "`" or "~" inside one
    fence_len = 0
    for line in text.split("\n"):
        if fence_char:
            # Inside a fence: mask the line (content AND the closing fence
            # line are masked), then check whether it closes the block.
            out.append(_MASK_CHAR * len(line))
            closer = _CLOSE_FENCE_RE.match(line)
            if (
                closer is not None
                and closer.group(1)[0] == fence_char
                and len(closer.group(1)) >= fence_len
            ):
                fence_char = ""
                fence_len = 0
            continue
        opener = _OPEN_FENCE_RE.match(line)
        if opener is not None:
            fence_char = opener.group(1)[0]
            fence_len = len(opener.group(1))
            out.append(_MASK_CHAR * len(line))
            continue
        out.append(_mask_inline_spans(line))
    return "\n".join(out)


# Why: kinds whose bodies yield NO prose edges. The prose regex alone does
# not decide this: _prose_type() types a prose edge by the SCANNING artifact's
# own kind, so legalising (RFC, REQ) in EDGE_TYPES is what would let an RFC
# body's mention of a REQ resolve — and duplicate the structured edge — with
# or without RFC in the regex. DD-0002 §10 G12: the front-matter `req:` field
# is the declared parent and a prose mention is a reference, not parenthood,
# so RFC bodies are suppressed here explicitly. DD and HLD stay OUT of this
# set on purpose: their bodies keep yielding both a structured and a prose
# edge for the same pair (a ruling, not an oversight), and a global dedupe of
# parallel edges was rejected because it would strip exactly those.
_PROSE_EXCLUDED_KINDS: frozenset[str] = frozenset({"RFC"})

# Why: §1's structured-field contract as data: one edge type per
# (artifact kind, front-matter key), child → parent (G1). Every name
# exists in EDGE_TYPES; kinds absent here carry no structured edges, and
# SPEC `# uc:` is handled apart because a SpecHeader is not an Artifact
# (§2). SPEC `# req:`/`@REQ-` tags yield NO edge: no (SPEC, REQ) pair
# exists in the table (2026-12-17 amendment).
# UC's second key, `personas`, joins with the v6 amendment (DD-0002 §10,
# OW-19, signed off 2026-12-26; HLD-0001 §2.2's UC row): list-valued and
# id-valued, one edge per id — `_field_targets` already carries lists, so
# no change there. PERSONA stays out of `_PROSE_RE` on the RFC precedent:
# the front-matter field is the only source of the edge; a prose mention
# is a reference, not parenthood (and no (PERSONA, X) prose pair is legal
# anyway — the filter drops it silently).
_STRUCTURED_FIELDS: dict[str, dict[str, str]] = {
    "UC": {"req": "uc_covers_req", "personas": "uc_references_persona"},
    "HLD": {"req": "hld_fulfills_req"},
    "DD": {"req": "dd_fulfills_req", "hld": "dd_details_hld"},
    "RFC": {"req": "rfc_informs_req"},
}

# Why: the reverse of EDGE_TYPES, keyed (source kind, target kind) — the
# lookup the prose legality filter uses (§1: "the same kind-pair legality
# filter"). setdefault keeps the first table name for a pair; only
# (CODE, DD) has two names, and a CODE source never reaches this map from
# prose (CODE nodes are not artifacts).
_LEGAL_TYPE_BY_PAIR: dict[tuple[str, str], str] = {}
for _name, (_src_kind, _dst_kind) in EDGE_TYPES.items():
    _LEGAL_TYPE_BY_PAIR.setdefault((_src_kind, _dst_kind), _name)

# Why: §3 fixes the roll-up kind order (UC, HLD, DD, SPEC, CODE, ROLE, ENTRY,
# RFC) and the display words, because HLD-0001 §9.2 forbids dict-order leakage
# in human-facing output: the words read as humans, the order never drifts.
# RFC sits at the tail by owner ruling (DD-0002 §10 G12): "Put RFCs at the end.
# They will be rarely used."
# PERSONA's position is a code-slice choice, flagged for the owner: DD-0002
# §10 (OW-19) names the roll-up order a code-slice consequence but pins no
# position. Chosen: immediately after UC, PERSONA's only citing kind — the
# §3 convention of keeping interacting kinds adjacent (child near parent).
# The delivery chain (HLD..CODE), collateral (ROLE, ENTRY) and research (RFC,
# tail-pinned by the G12 ruling) have no edge relation to PERSONA, and RFC
# cannot move off the tail. Note: in a real build PERSONA never enters any
# in-closure (PERSONA is never an edge source — the same reason REQ is absent
# from this list), so the position only pins order totality for seeded graphs
# (G10) and future kinds; it is unobservable in `dod trace` output today.
_ROLLUP_KINDS: tuple[str, ...] = (
    "UC",
    "PERSONA",
    "HLD",
    "DD",
    "SPEC",
    "CODE",
    "ROLE",
    "ENTRY",
    "RFC",
)
_ROLLUP_WORDS: dict[str, str] = {
    "UC": "UCs",
    "PERSONA": "personas",
    "HLD": "HLDs",
    "DD": "DDs",
    "SPEC": "specs",
    "CODE": "tests",
    "ROLE": "roles",
    "ENTRY": "entries",
    "RFC": "RFCs",
}


# Why the sentinels: file/line are optional (field edges carry no line),
# and None is not orderable against str/int — a raw tuple sort would raise
# TypeError the moment two edges tie on type/frm/to. Mapping None to
# "" / -1 keeps the (type, frm, to, file, line) order total and
# deterministic (HLD-0001 §9.2; DD-0002 §1).
def _edge_sort_key(edge: Edge) -> tuple[str, str, str, str, int]:
    return (
        edge.type,
        edge.frm,
        edge.to,
        "" if edge.file is None else str(edge.file),
        -1 if edge.line is None else edge.line,
    )


def _field_targets(value: object) -> list[str]:
    """Normalize one front-matter value into the ids it names.

    Why: §1's field grammar yields a scalar or a list (front_matter's
    parser returns str | list[str]); an edge needs one target per id, and
    an empty scalar names nothing.
    """
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str) and item]
    return []


def _prose_type(source_kind: str, target_kind: str) -> str | None:
    """The legal edge name for a prose citation, or None to drop it.

    Why legality and not section parsing: prose is for humans, so the
    filter resolves ids instead of policing grammar (ARCH §4.2 "resolve,
    not suggest"); a pair EDGE_TYPES does not name yields no edge and no
    exception — cross-references in prose are normal (DD-0002 §1).
    """
    return _LEGAL_TYPE_BY_PAIR.get((source_kind, target_kind))


def _trace_source_type(citing_file: Path, target_kind: str) -> str | None:
    """The legal edge name for a TraceSource citation, or None to drop it.

    Why: §1 types a citation by the citing file's location plus the target
    kind — a file under tests/ yields test_covers_uc / test_covers_dd, any
    other file yields code_implements_dd. Every other pair (e.g. a REQ
    target — no (CODE, REQ) entry in the table) has no legal name and is
    dropped silently, the same kind-pair filter prose uses.
    """
    if "tests" in citing_file.parts:
        return {"UC": "test_covers_uc", "DD": "test_covers_dd"}.get(target_kind)
    return "code_implements_dd" if target_kind == "DD" else None


def _id_kind(node_id: str) -> str:
    """The kind an id spells for itself: the token before its first '-'.

    Why: an admitted artifact's type is derived from its id the same way,
    so a cited id that is not a node (a dangling TraceSource target) still
    carries its kind in its spelling — the fallback keeps it typeable.
    """
    return node_id.partition("-")[0]


# Trace: DD-0002 §1
class TraceSource(Protocol):
    """One source of Trace-comment citations (DD-0002 §1, gap G2).

    Why a Protocol: DD-0003 §2's `CodeIndex` satisfies this structurally via
    its `traces` attribute, so M3 never imports M4's code scanner and
    `dod trace` works without touching source files when those edges are not
    requested (§1).
    """

    traces: dict[str, list[tuple[Path, int]]]  # cited id -> [(file, line)]


# Trace: DD-0002 §1
@dataclass(frozen=True)
class Edge:
    """One directed edge (DD-0002 §1, §10 G9).

    `file`/`line` name where the citation lives — the source artifact's path
    for field/prose edges, the citing code file for TraceSource edges — so
    findings can point at it (HLD-0001 §9.2 rule 3). `dangling` is True when
    `to` has no node: kept, never dropped (§4). Frozen so edges are
    comparable values and `edges()` has a total sort order (G9).
    """

    type: str
    frm: str
    to: str
    file: Path | None
    line: int | None
    dangling: bool = False


# Trace: DD-0002 §1
class TraceBuildError(DodError):
    """Build-time graph defect: a duplicate node id (DD-0002 §1, §4).

    Why module-local (G6): `errors.py` is DD-0001-owned during the
    verification window and gains no classes; `FrontMatterError` in
    `front_matter.py` is the precedent.
    """


# Trace: DD-0002 §3
class TraceNotFound(DodError):
    """`explain` on an id the graph does not hold (DD-0002 §3)."""


# Trace: DD-0002 §1
class TraceGraph:
    """Nodes from the DD-0001 loader, edges from fields and prose (§1).

    Slice DD-0002h implements the contract: build admits nodes (degraded
    and empty-id artifacts skipped, duplicate ids fatal), collects
    structured field edges, legality-filtered prose edges and injected
    TraceSource code edges, and records dropped self-citations. Queries
    (edges/reachable/orphans) and explain render from that state, and
    nothing leaks dict or walk order (HLD-0001 §9.2).
    """

    def __init__(self, edges: Iterable[Edge] = ()) -> None:
        # Why verbatim: the seam takes edges as given — legality filtering
        # is build()'s job (§1), and §5's cycle hook needs pairs the table
        # would reject (G10, DD-0002 §10).
        self._edges: list[Edge] = list(edges)
        # Why here: build fills these after the seeded list; keeping them
        # instance state means queries and explain behave the same on a
        # seeded graph (empty node table — kinds come from EDGE_TYPES via
        # the edges) and on a built one.
        self._nodes: dict[str, str] = {}  # node id -> kind
        self._self_edges: list[tuple[Path, int, str]] = []

    # Trace: DD-0002 §1
    def build(self, ws: Workspace, trace_sources: Iterable[TraceSource] = ()) -> None:
        """Nodes and edges from *ws* plus injected Trace sources (§1).

        Deterministic by construction: nodes are admitted sorted by id,
        edges append to the seeded list and every query sorts them, so two
        builds over the same tree are equal lists. Duplicate ids abort the
        build (TraceBuildError, §1); degraded and empty-id artifacts are
        skipped as nodes (G8); missing targets stay as dangling edges (§4).
        """
        artifacts = ws.all_artifacts()
        specs = ws.all_specs()

        # Why admission first: edges reference bare ids, so the node table
        # must be complete and duplicate-free before any dangling check or
        # kind lookup can trust it. Identity is the id string alone, global
        # across kinds (§1): two files sharing one id make every endpoint
        # ambiguous, so the duplicate is fatal, naming both paths and the
        # fix (HLD-0001 §9.3).
        nodes: dict[str, str] = {}
        paths: dict[str, Path] = {}
        for artifact in artifacts:
            if artifact.degraded or not artifact.id:
                # Why skip: a degraded (WA001) file has no metadata key
                # (G8) and an empty id keys nothing; the warning surfaces
                # through Workspace.problems / DD-0003, never the graph.
                continue
            first_path = paths.get(artifact.id)
            if first_path is not None:
                raise TraceBuildError(
                    f"duplicate node id {artifact.id!r}: {first_path} and "
                    f"{artifact.path} — rename one id or delete one file."
                )
            nodes[artifact.id] = artifact.type
            paths[artifact.id] = artifact.path
        for header in specs:
            if header.id in nodes:
                # Why fatal here too: the id string is the node key
                # globally (§1), so a spec colliding with an artifact id is
                # the same defect as two files sharing an id. A SpecHeader
                # carries no path (§2), so only the artifact side is named.
                where = f" and {paths[header.id]}" if header.id in paths else ""
                raise TraceBuildError(
                    f"duplicate node id {header.id!r}{where} — rename one "
                    f"id or delete one file."
                )
            nodes[header.id] = "SPEC"
        # Why sorted storage: §1 admits nodes sorted by id so no consumer
        # ever sees walk or dict order (HLD-0001 §9.2).
        self._nodes = dict(sorted(nodes.items()))

        edges: list[Edge] = []
        self_edges: list[tuple[Path, int, str]] = []
        for artifact in artifacts:
            if artifact.degraded or not artifact.id:
                continue
            edges.extend(self._structured_edges(artifact))
            edges.extend(self._prose_edges(artifact, self_edges))
        for header in specs:
            if header.uc:
                # Why no file/line: SpecHeader carries no path (§2's header
                # scanner keeps id/uc/reqs only); the edge names the pair.
                edges.append(
                    Edge("spec_implements_uc", header.id, header.uc, None, None)
                )
        edges.extend(self._source_edges(trace_sources))

        # Why append: build APPENDS to the seeded list — seeds are taken
        # verbatim, never re-filtered (G10); queries sort, so the storage
        # order is free. Self-citations are recorded sorted (§1).
        self._edges.extend(edges)
        self._self_edges = sorted(self_edges)

    # Trace: DD-0002 §1
    def _structured_edges(self, artifact: Artifact) -> list[Edge]:
        """Edges from one artifact's front-matter fields (§1).

        Why field-driven: a structured field is the author's explicit
        claim, so it bypasses prose's legality guess — _STRUCTURED_FIELDS
        says which key yields which edge, child → parent (G1). A target
        with no node stays as a dangling edge (§4), never an error.
        """
        fields = _STRUCTURED_FIELDS.get(artifact.type)
        if fields is None:
            return []
        edges: list[Edge] = []
        for key, edge_type in fields.items():
            for target in _field_targets(artifact.data.get(key)):
                edges.append(
                    Edge(
                        edge_type,
                        artifact.id,
                        target,
                        artifact.path,
                        None,  # a field names no line (§1 leaves it open)
                        dangling=target not in self._nodes,
                    )
                )
        return edges

    # Trace: DD-0002 §1
    def _prose_edges(
        self, artifact: Artifact, self_edges: list[tuple[Path, int, str]]
    ) -> list[Edge]:
        """Legality-filtered edges from one artifact's body prose (§1).

        Why body-only: front matter is metadata, not prose — the `id:`
        line is not a citation. Why the re-read: findings must name the
        line a human sees (§1: a prose edge carries the line of the
        mention), and Artifact keeps the body but not the front-matter
        offset; the body is the exact suffix of the file text (DD-0001
        §3), so len(text) - len(body) recovers the offset without
        re-parsing anything.

        Kinds in _PROSE_EXCLUDED_KINDS yield no prose edges at all —
        their body is a reference surface, not a citation surface
        (§10 G12; see that constant for the mechanism).

        Citations inside code formatting are not prose (§1, issue #40):
        the body is masked with _mask_code before the regex runs. The mask
        is equal-length and newline-preserving, so every offset — and every
        line number computed from one — stays identical to the unmasked
        body's; the finditer, the legality filter and the self-edge
        recording below are untouched and ride the same match stream.

        Self-citations are narrowed further by owner ruling 2026-12-30
        (DD-0003 §3/§10 TR002): the first H1 title line and bare sibling
        filename tokens ("DD-0002.plan") carry the document's name, not a
        citation, and are not recorded — see the exemption check in the
        self-edge branch below.
        """
        if artifact.type in _PROSE_EXCLUDED_KINDS:
            return []
        masked = _mask_code(artifact.body)
        matches = list(_PROSE_RE.finditer(masked))
        if not matches:
            return []
        text = artifact.path.read_text(encoding="utf-8")
        prefix_newlines = text[: len(text) - len(artifact.body)].count("\n")
        # Why per artifact, not per match: the H1 scan runs once per build
        # over the file text and every self-edge candidate compares against
        # the same line number.
        first_h1_line = _first_h1_line(text)
        edges: list[Edge] = []
        for match in matches:
            target = match.group(0)
            line = (
                prefix_newlines
                + artifact.body.count("\n", 0, match.start())
                + 1
            )
            if target == artifact.id:
                # Why exempt before recording (ruling 2026-12-30, DD-0003
                # §10 TR002): (1) the first H1 title line carries the id
                # as the document's name; (2) an id followed by "." + a
                # lowercase letter is a sibling FILENAME token — a
                # different artifact (the suffix check runs on the masked
                # text, so a backticked token is already gone via #40).
                # Everything else — hyphen compounds, sentence periods,
                # body mentions — stays recorded.
                if line == first_h1_line or _FILENAME_TAIL_RE.match(
                        masked, match.end()):
                    continue
                # Why before legality: a self-citation is dropped and
                # recorded whatever its kind pair would be (§4's TR002
                # data source; the record names file and line for the
                # human who must delete or correct the mention).
                self_edges.append((artifact.path, line, target))
                continue
            edge_type = _prose_type(artifact.type, match.group(1))
            if edge_type is None:
                continue  # illegal pair: dropped silently (§1)
            edges.append(
                Edge(
                    edge_type,
                    artifact.id,
                    target,
                    artifact.path,
                    line,
                    dangling=target not in self._nodes,
                )
            )
        return edges

    # Trace: DD-0002 §1
    def _source_edges(self, trace_sources: Iterable[TraceSource]) -> list[Edge]:
        """Edges from injected Trace sources (§1, gap G2).

        Why injected: M3 never imports M4's code scanner — a source
        satisfies the TraceSource protocol structurally, so `dod trace`
        builds with zero code edges by default. The citing file is the
        edge's frm (CODE nodes are citing files, not artifacts), and the
        edge carries file+line from the source dict so a finding can point
        at the citation (HLD-0001 §9.2 rule 3).
        """
        edges: list[Edge] = []
        for source in trace_sources:
            for cited, citations in source.traces.items():
                kind = self._nodes.get(cited)
                if kind is None:
                    kind = _id_kind(cited)  # dangling target: spell it out
                for file, line in citations:
                    edge_type = _trace_source_type(file, kind)
                    if edge_type is None:
                        continue  # no legal pair for this location+kind
                    edges.append(
                        Edge(
                            edge_type,
                            str(file),
                            cited,
                            file,
                            line,
                            dangling=cited not in self._nodes,
                        )
                    )
        return edges

    # Trace: DD-0002 §1
    @property
    def self_edges(self) -> list[tuple[Path, int, str]]:
        """(path, line, id) of self-citations dropped at build (§1, §4).

        Why an accessor: §4 promises the record exists for TR002, and
        DD-0003's check_trace is its only consumer (G9) — without it the
        promise is untestable. Sorted by (path, line, id): deterministic.
        """
        return list(self._self_edges)

    # Trace: DD-0002 §1
    def edges(
        self,
        *,
        type: str | None = None,
        frm: str | None = None,
        to: str | None = None,
    ) -> list[Edge]:
        """Filtered view, sorted by (type, frm, to, file, line) (§1).

        Why the tie-break: repeated citations of one pair stay
        deterministic (HLD-0001 §9.2: dict order never leaks). A filter
        matching nothing returns [] — never None — so callers never
        special-case absence.
        """
        selected = [
            edge
            for edge in self._edges
            if (type is None or edge.type == type)
            and (frm is None or edge.frm == frm)
            and (to is None or edge.to == to)
        ]
        return sorted(selected, key=_edge_sort_key)

    # Trace: DD-0002 §1
    def reachable(
        self, node: str, *, direction: str, types: set[str] | None = None
    ) -> set[str]:
        """Nodes reached from *node* via ≥1 edge (§1, G9).

        Why the frontier seed: every successor of a reached node is
        reached via ≥1 edge, and the start itself joins the result only
        when a cycle returns to it — §1's rule, pinned by the chain and
        cycle tests. An id no edge touches yields the empty set, so
        "unknown node" needs no node table (the G10 seam seeds graphs
        without one). The expanded set terminates cycles (§5): a node on
        a cycle is expanded once, so traversal always ends.
        """
        if direction not in ("out", "in"):
            raise ValueError(f"direction must be 'out' or 'in', got {direction!r}")
        reached: set[str] = set()
        expanded: set[str] = set()
        frontier: list[str] = [node]
        while frontier:
            current = frontier.pop()
            if current in expanded:
                continue
            expanded.add(current)
            for edge in self._edges:
                if types is not None and edge.type not in types:
                    continue
                if direction == "out":
                    if edge.frm != current:
                        continue
                    successor = edge.to
                else:
                    if edge.to != current:
                        continue
                    successor = edge.frm
                reached.add(successor)
                if successor not in expanded:
                    frontier.append(successor)
        return reached

    # Trace: DD-0002 §1
    def orphans(self, kind: str) -> set[str]:
        """Nodes of *kind* with zero edges of any type (§1, ORP001).

        Why "zero edges" and not "missing a parent": the parent-check
        direction lives in DD-0003's coverage checks; an orphan is a node
        the graph never connects, in either direction, and foreign kinds
        never appear — even when they are orphans too.
        """
        connected: set[str] = set()
        for edge in self._edges:
            connected.add(edge.frm)
            connected.add(edge.to)
        return {
            node_id
            for node_id, node_kind in self._nodes.items()
            if node_kind == kind and node_id not in connected
        }


# Why the split: the §3 sentence is contract text — the CLI renders it per
# HLD-0001 §9.3 — while the closest-id list is a mechanism (§3 names
# difflib.get_close_matches, n=3) whose formatting is free; an empty graph
# legitimately yields nothing to match against (DD-0002 §3).
def _not_found_message(graph: TraceGraph, node_id: str) -> str:
    message = (
        f"no node {node_id!r} — no matching node in the graph. Check the "
        f"id, or run 'dod trace' to see what the graph contains."
    )
    known = sorted(
        set(graph._nodes)
        | {edge.frm for edge in graph._edges}
        | {edge.to for edge in graph._edges}
    )
    closest = difflib.get_close_matches(node_id, known, n=3)
    if closest:
        message += " Closest ids: " + ", ".join(closest) + "."
    return message


# Why inference: a seeded graph (the G10 seam) carries no node table, and
# §3's golden derives the kind from EDGE_TYPES — UC-0001 is the frm of
# uc_covers_req (UC → REQ) — never from the id's spelling. In a legal
# graph every edge touching a node agrees on its kind; the first edge
# found wins, and an edge whose type is not in the table is skipped.
def _node_kind(graph: TraceGraph, node_id: str) -> str:
    kind = graph._nodes.get(node_id)
    if kind is not None:
        return kind
    for edge in graph._edges:
        pair = EDGE_TYPES.get(edge.type)
        if pair is None:
            continue
        if edge.frm == node_id:
            return pair[0]
        if edge.to == node_id:
            return pair[1]
    return ""


# Why sort_keys: HLD-0001 §9.2 forbids dict-order leakage, so the same
# report must serialise to identical bytes every run (§3, byte-stable).
# file serialises to str and dangling to a JSON bool; out/in carry the
# same {"type","frm","to","file","line","dangling"} objects edges() sorts;
# reaches holds only the non-zero kind counts (zero kinds are skipped,
# the same rule as the text roll-up).
def _explain_json(
    node_id: str,
    out_edges: list[Edge],
    in_edges: list[Edge],
    counts: dict[str, int],
) -> str:
    # Trace: UC-0002
    def edge_object(edge: Edge) -> dict[str, object]:
        return {
            "type": edge.type,
            "frm": edge.frm,
            "to": edge.to,
            "file": None if edge.file is None else str(edge.file),
            "line": edge.line,
            "dangling": edge.dangling,
        }

    reaches = {kind: counts[kind] for kind in _ROLLUP_KINDS if counts.get(kind, 0)}
    payload: dict[str, object] = {
        "node": node_id,
        "out": [edge_object(edge) for edge in out_edges],
        "in": [edge_object(edge) for edge in in_edges],
        "reaches": reaches,
    }
    return json.dumps(payload, sort_keys=True)


# Trace: DD-0002 §3
def explain(graph: TraceGraph, node_id: str, *, fmt: str = "text") -> str:
    """One report, two renderings (§3, G9): fmt='text' or fmt='json'.

    Why one function: the CLI's --format flag passes the same report
    through; a second entry point would fork the wording (G9: one report,
    two renderings). Unknown id raises TraceNotFound carrying the §3
    sentence verbatim plus up to three closest ids. The text layout is
    the golden's contract: node summary, out/in groups sorted by the
    edges() key, dangling targets marked "(missing)" (§4), and the roll-up
    over the node's IN-closure in §3's fixed kind order — the in-reading
    is the one that counts (§3's example is a REQ's descendant closure,
    reachable only backwards), and no timestamp ever appears (HLD-0001
    §9.2).
    """
    if fmt not in ("text", "json"):
        raise ValueError(f"unknown fmt {fmt!r} — use 'text' or 'json'")
    # Why known-by-edge too: a seeded graph carries no node table, so an
    # id appearing in any edge is a node of that graph (§3, G10 seam).
    known = node_id in graph._nodes or any(
        node_id == edge.frm or node_id == edge.to for edge in graph._edges
    )
    if not known:
        raise TraceNotFound(_not_found_message(graph, node_id))

    kind = _node_kind(graph, node_id)
    out_edges = sorted(
        (edge for edge in graph._edges if edge.frm == node_id),
        key=_edge_sort_key,
    )
    in_edges = sorted(
        (edge for edge in graph._edges if edge.to == node_id),
        key=_edge_sort_key,
    )
    counts: dict[str, int] = {}
    for reached_id in graph.reachable(node_id, direction="in"):
        reached_kind = _node_kind(graph, reached_id)
        counts[reached_kind] = counts.get(reached_kind, 0) + 1

    if fmt == "json":
        return _explain_json(node_id, out_edges, in_edges, counts)

    lines = [f"{node_id} [{kind}]", "", "out:"]
    for edge in out_edges:
        missing = " (missing)" if edge.dangling else ""
        lines.append(f"  {edge.type} -> {edge.to}{missing}")
    lines.append("")
    lines.append("in:")
    for edge in in_edges:
        lines.append(f"  {edge.type} <- {edge.frm}")
    lines.append("")
    rollup = [
        f"{counts[kind]} {_ROLLUP_WORDS[kind]}"
        for kind in _ROLLUP_KINDS
        if counts.get(kind, 0)
    ]
    if rollup:
        lines.append("reaches " + ", ".join(rollup))
    else:
        # Why: §3 skips zero counts and fixes the order but leaves the
        # all-zero case unstated; "nothing" keeps the line readable.
        lines.append("reaches nothing")
    return "\n".join(lines)
