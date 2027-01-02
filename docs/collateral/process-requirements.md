---
id: process-requirements
---

Value signals for the process requirements PR-1..PR-6 (REQ-0001 §4, owner
direction 2026-12-20/21) — the artifact-chain discipline that is this
product's differentiator (REQ-0001 §3). OW-22 capture, 2027-01-02. PR ids
appear as lowercase feature-slug tags: the frozen tag grammar
(DD-0005 §3) admits only `REQ-`, `UC-`, or `[a-z][a-z0-9-]*` members.

+++
id: COL-0001
kind: selling-point
claim: No requirement is implemented in isolation — every new requirement flows down to the use cases, designs, and plans it governs, and the flow-down is tracked, not assumed.
tags: [REQ-0001, pr-1]
evidence: docs/REQ-0001.md
verified: true
date: 2027-01-02
+++

+++
id: COL-0002
kind: selling-point
claim: Every question an agent asks carries context, a human-readable example, and a recommendation — never a bare ask.
tags: [REQ-0001, pr-2]
evidence: docs/REQ-0001.md
verified: true
date: 2027-01-02
+++

+++
id: COL-0003
kind: selling-point
claim: Every use case references a defined persona — no feature is built for an undefined user.
tags: [REQ-0001, pr-3]
evidence: docs/REQ-0001.md
verified: true
date: 2027-01-02
+++

+++
id: COL-0004
kind: selling-point
claim: All work is executed from a saved plan, decomposed into small verifiable slices — no ad-hoc coding.
tags: [REQ-0001, pr-4]
evidence: docs/REQ-0001.md
verified: true
date: 2027-01-02
+++

+++
id: COL-0005
kind: selling-point
claim: Plans stay honest — stale and superfluous information is pruned when plans are updated.
tags: [REQ-0001, pr-5]
evidence: docs/REQ-0001.md
verified: true
date: 2027-01-02
+++

+++
id: COL-0006
kind: selling-point
claim: Modular architecture is the default; a deviation requires an explicit human request.
tags: [REQ-0001, pr-6]
evidence: docs/REQ-0001.md
verified: true
date: 2027-01-02
+++
