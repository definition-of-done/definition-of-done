---
id: value-signals
---

Value signal for REQ-0002 (Value & collateral capture) — the collateral
mechanism itself. This closes the coverage gap OW-22 does not reach: the
coverage WARN flags every integrated REQ without a tagged entry, and no OW
action guaranteed a REQ-0002-tagged entry (PLAN-dod-warnings H1, 2027-01-02;
OW-22's own entries tag REQ-0001 and REQ-0003 only). Verified by the
mechanism being live: the coverage gate flagged these three REQs, and this
pack is its first end-to-end response.

+++
id: COL-0009
kind: selling-point
claim: Value signals are captured as receipts tied to requirements — and the gates flag any integrated feature whose value has not been recorded.
tags: [REQ-0002]
evidence: src/dod/collateral_checks.py
verified: true
date: 2027-01-02
+++
