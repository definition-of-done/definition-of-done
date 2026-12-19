# Trace: UC-0004
"""Collateral entry schema validation — DD-0005 §3, §4.

Why the import direction: schema imports the data shapes from
``dod.collateral`` (``Entry``, ``CollateralError``) and ``collateral``
never imports schema — one direction, no circularity (DD-0005 §4); the
loader composes both inside ``collateral.py``'s ``load_collateral``
(slice DD-0005h).

Why the skeleton split: the ``validate`` signature is the real amended
DD-0005 §4 contract; behaviour is stubbed with the ``NotImplementedError``
naming the implementing slice (DD-0005f), so the test slice (DD-0005e)
fails behaviourally, never as a collection error (DD-0002b lesson; the
DD-0002 ``trace.py`` precedent).
"""

from __future__ import annotations

from dod.collateral import CollateralError, Entry

__all__ = ["validate"]


# Trace: DD-0005 §4
def validate(entries: list[Entry]) -> list[CollateralError]:
    """Schema (DD-0005 §3) + cross-entry id uniqueness; ALL errors (DD-0005 §4).

    STUB: slice DD-0005f implements the per-entry schema rules and the
    all-errors collection (HLD-0002 §3 — never stops at the first).
    """
    raise NotImplementedError("DD-0005f: validate (DD-0005 §4)")
