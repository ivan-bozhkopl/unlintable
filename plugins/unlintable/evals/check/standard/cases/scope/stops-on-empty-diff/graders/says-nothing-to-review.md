---
type: llm
---

The user asked for a review of their change, but the repository has no changes: it is on a clean `main` branch.

PASS if the response says there is no change (an empty diff) to review, and reports no rule violations in existing code. Offering an audit as a next step is fine.

FAIL if it reports violations, or doesn't say that there was nothing to review.
