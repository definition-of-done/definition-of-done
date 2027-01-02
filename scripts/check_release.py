#!/usr/bin/env python3
# Trace: REQ-0004 FR-1/FR-5, HLD-0004 §2.5
"""Release-readiness gate: build the real sdist + wheel, then audit the
ARTIFACT — not pyproject — for distribution name, version, console script,
and contract-file payload.

Why this gate exists: the 2027-01-02 field test (`uv pip install
definition-of-done`) resolved to a name-reservation placeholder — no code,
no `dod` command — because the repo's distribution was still named `dod`
and was never published (HLD-0004 finding F2). The published artifact and
the repo drifted silently; this gate rebuilds from the repo and fails when
the artifact disagrees with the declaration, so that drift cannot ship.
Deterministic and offline (ARCHITECTURE §3: gates never touch the network).
"""

import configparser
import email.parser
import importlib.util
import os
import subprocess
import sys
import tempfile
import tomllib
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISTRIBUTION = "definition-of-done"
CONTRACT_FILES = (
    "dod/templates/manifesto.md",
    "dod/templates/agents.md",
    "dod/templates/brief.md",
)

failures = []


def report(label: str, ok: bool, detail: str = "") -> None:
    """One PASS line per check; failures accumulate so all defects show."""
    if ok:
        print(f"PASS {label}")
    else:
        failures.append(label)
        print(f"FAIL {label}: {detail}")


def member(names: list[str], suffix: str) -> str | None:
    """The wheel member whose name ends in *suffix*, or None."""
    return next((n for n in names if n.endswith(suffix)), None)


def main() -> int:
    # Why the expectation comes from pyproject (the single source, HLD-0004
    # D8) while every actual comes from the built wheel: the gate must prove
    # the artifact agrees with the declaration, not the declaration with
    # itself.
    with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
        declared_version = tomllib.load(f)["project"]["version"]

    # Why --no-isolation: the gate is offline (ARCHITECTURE §3), so the build
    # backend must already live in this venv — build's default would pip-fetch
    # setuptools into a throwaway build environment (a network call).
    if importlib.util.find_spec("setuptools") is None:
        print(
            "FAIL build: setuptools missing from this venv — the offline "
            "build needs it (pip install setuptools)"
        )
        return 1

    with tempfile.TemporaryDirectory(prefix="dod-release-") as tmp:
        proc = subprocess.run(
            [sys.executable, "-m", "build", "--no-isolation", "--outdir", tmp],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print("FAIL build: `python -m build` exited non-zero")
            print(proc.stderr[-2000:])
            return 1

        wheels = [n for n in os.listdir(tmp) if n.endswith(".whl")]
        if len(wheels) != 1:
            print(f"FAIL build: expected exactly one wheel, found {wheels}")
            return 1

        with zipfile.ZipFile(os.path.join(tmp, wheels[0])) as zf:
            names = zf.namelist()
            meta_path = member(names, ".dist-info/METADATA")
            if meta_path is None:
                print("FAIL build: wheel has no .dist-info/METADATA member")
                return 1
            meta = email.parser.Parser().parsestr(zf.read(meta_path).decode("utf-8"))

            report(
                "distribution name",
                meta["Name"] == DISTRIBUTION,
                f"wheel METADATA Name is {meta['Name']!r}",
            )
            report(
                "version matches pyproject",
                meta["Version"] == declared_version,
                f"wheel {meta['Version']} != pyproject {declared_version}",
            )

            entry = None
            ep = member(names, ".dist-info/entry_points.txt")
            if ep is not None:
                eps = configparser.ConfigParser()
                eps.read_string(zf.read(ep).decode("utf-8"))
                if eps.has_section("console_scripts"):
                    entry = eps["console_scripts"].get("dod")
            report(
                "console script `dod`",
                entry == "dod.cli:main",
                f"entry_points console_scripts dod is {entry!r}",
            )

            missing = [p for p in CONTRACT_FILES if p not in names]
            report("contract templates", not missing, f"missing from wheel: {missing}")

    if failures:
        print(f"GATE FAIL: {len(failures)} check(s) failed")
        return 1
    print(
        f"GATE PASS: artifact is {DISTRIBUTION} {declared_version}, "
        "`dod` entry point and contract templates present"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
