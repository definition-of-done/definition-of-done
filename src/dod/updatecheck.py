# Trace: UC-0018
"""Version check — the ONE network surface in the package (DD-0009 §1/§3).

Why this module exists: ``dod version`` reports the installed version FIRST,
then — only when a newer published version resolves — the availability line
(HLD-0004 D4/§2.2, UC-0018). The network boundary is localized HERE so the
gates layer stays pure (ARCH §3: gate code never touches the network), the
CLI's ``cmd_version`` is the only caller, and every failure converts to
silence (D4: ANY exception → None; exit 0 never depends on the registry).
"""

from __future__ import annotations

import json
import urllib.request

# Trace: HLD-0004 D4 (endpoint pinned verbatim; FR-6 "registry lookup only")
# Why a module constant: the single request must be exactly this registry
# lookup — no project data, no second registry (ruling 1) — so the URL is
# named once and no caller can widen it.
PYPI_JSON_URL = "https://pypi.org/pypi/definition-of-done/json"


# Trace: UC-0018
def fetch_latest_version(timeout: float = 2.0) -> str | None:
    """Return the latest published version; None on ANY failure.

    Why this shape (HLD-0004 D4): the check is best-effort — no connection,
    timeout, HTTP error, malformed JSON, or missing key all convert to None,
    so ``cmd_version`` stays silent, prompt, and exit-0. One bare GET of the
    pinned endpoint only: no retry, no cache, no user-agent carrying project
    data (FR-6: registry lookup only — no telemetry by construction).
    """
    try:
        with urllib.request.urlopen(PYPI_JSON_URL, timeout=timeout) as response:
            payload = response.read()
        data = json.loads(payload)
        version: object = data["info"]["version"]
    except Exception:
        return None
    return version if isinstance(version, str) else None


# Trace: UC-0018 (private helper — not part of the module surface)
def _segments(version: str) -> tuple[int, ...] | None:
    """Dotted version → integer segments; None if any segment is non-numeric.

    Why int() and not ``str.isdigit()``: isdigit() accepts lookalikes int()
    rejects ("²"); int() is the one truth for "this segment is a number",
    and its ValueError IS the silent-fail side (unparseable → never newer).
    """
    segments: list[int] = []
    for part in version.split("."):
        try:
            segments.append(int(part))
        except ValueError:
            return None
    return tuple(segments)


# Trace: UC-0018
def is_newer(installed: str, latest: str) -> bool:
    """True iff *latest* is strictly above *installed* (plain dotted versions).

    Why numeric-segment comparison (DD-0009 §3): D8 ships plain 0.0.x/0.x.y
    only — segments compare numerically ("0.0.10" > "0.0.9"), a shorter
    version pads with 0 ("0.0" sits below "0.0.1"), and equal versions are
    NOT an update. ANY non-numeric segment (a pre-release like
    "0.0.1.dev0", an unparseable registry answer) returns False — the
    silent-fail side: an unparseable answer never triggers the line.
    """
    installed_segments = _segments(installed)
    latest_segments = _segments(latest)
    if installed_segments is None or latest_segments is None:
        return False
    width = max(len(installed_segments), len(latest_segments))
    installed_padded = installed_segments + (0,) * (width - len(installed_segments))
    latest_padded = latest_segments + (0,) * (width - len(latest_segments))
    return latest_padded > installed_padded
