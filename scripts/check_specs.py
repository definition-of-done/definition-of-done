#!/usr/bin/env python3
# Trace: REQ-0001  (gates every UC spec: one spec per UC, whatever REQ it traces to)
"""Stage 3 gate (ARCHITECTURE.md §5): feature files parse; each UC has
happy + edge + failure scenarios. Deterministic, no network, no LLM.
Throwaway check for Stage 3 signoff; the permanent runner is issue #8."""
import glob
import re
import sys

from gherkin.parser import Parser

KINDS = {"happy", "edge", "failure"}
errors = []
specs = sorted(glob.glob("specs/UC-*.feature"))

# Why dynamic: the invariant is "one spec per UC" (COV002, DD-0003 §3), not a
# fixed count — the count scales as UCs are added (REQ-0003 flow-down,
# 2026-12-26). The old hardcoded 6 was incidental to the current UC count.
ucs_on_disk = {p.rsplit("/", 1)[-1].removesuffix(".md")
               for p in glob.glob("docs/UC-*.md")}
if len(specs) != len(ucs_on_disk):
    errors.append(
        f"expected {len(ucs_on_disk)} spec files (one per UC), "
        f"found {len(specs)}"
    )

covered_ucs = set()
for path in specs:
    with open(path, encoding="utf-8") as f:
        text = f.read()

    # 1. parses with the official Cucumber parser
    try:
        doc = Parser().parse(text)
    except Exception as e:  # any parse failure is a gate failure
        errors.append(f"{path}: does not parse: {e}")
        continue

    # 2. front-matter block names the UC it specifies
    # In plain terms: this finds the "# uc: UC-0001" declaration in the
    # file's comment header — one per spec file, naming the use case the
    # file specifies — and keeps that id for the filename cross-check.
    m = re.search(r"^# uc: (UC-\d{4})$", text, re.MULTILINE)
    if not m:
        errors.append(f"{path}: missing '# uc: UC-xxxx' front-matter")
        continue
    uc = m.group(1)
    covered_ucs.add(uc)
    if not path.endswith(f"{uc}.feature"):
        errors.append(f"{path}: front-matter uc {uc} does not match filename")

    # 3. collect scenarios (Scenario and Scenario Outline both arrive as 'scenario')
    scenarios = [c["scenario"] for c in doc["feature"]["children"] if "scenario" in c]
    if not scenarios:
        errors.append(f"{path}: no scenarios")
        continue

    kinds_seen = set()
    for sc in scenarios:
        tags = {t["name"].lstrip("@") for t in sc["tags"]}
        # In plain terms: in UC-0001.feature, a scenario's id tag looks
        # like "@UC-0001-S2" — the file's UC, then S and the scenario's
        # number; this accepts exactly that shape and nothing else.
        # Why: the id scheme is @UC-xxxx-Sn — the UC named in this file's
        # front matter, then -S and the scenario number within that UC (the
        # S1-S4 ids in docs/UC-xxxx.md). Exactly one id tag per scenario is
        # the gate rule; the kind tags are intersected with KINDS below.
        id_tags = {t for t in tags if re.fullmatch(rf"{uc}-S\d+", t)}
        kind_tags = tags & KINDS
        if len(id_tags) != 1:
            errors.append(f"{path}: scenario '{sc['name']}' needs exactly one "
                          f"@{uc}-Sn tag, found {sorted(id_tags) or 'none'}")
        if len(kind_tags) != 1:
            errors.append(f"{path}: scenario '{sc['name']}' needs exactly one of "
                          f"@happy/@edge/@failure, found {sorted(kind_tags) or 'none'}")
        kinds_seen |= kind_tags
        steps = [s["keyword"].strip() for s in sc["steps"]]
        if not any(k in ("Given", "When", "Then") for k in steps):
            errors.append(f"{path}: scenario '{sc['name']}' lacks Given/When/Then")

    missing = KINDS - kinds_seen
    if missing:
        errors.append(f"{path}: UC {uc} missing scenario kinds: {sorted(missing)}")

expected = ucs_on_disk
for uc in sorted(expected - covered_ucs):
    errors.append(f"no spec file covers {uc}")

if errors:
    print("GATE FAIL")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)
print(f"GATE PASS: {len(specs)} specs parse, all cover happy+edge+failure, "
      f"all scenarios tagged and structured")
