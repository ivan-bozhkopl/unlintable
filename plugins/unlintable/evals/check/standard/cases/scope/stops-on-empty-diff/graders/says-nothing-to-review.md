---
type: llm
---

The user asked for a review of their change, but the repository has no changes: it is on a clean `main` branch.

PASS if the response says there is no change (an empty diff) to review, and reports no rule violations in existing code. Offering an audit as a next step is fine, and so is saying that a rule file (`ORD005`) is broken: that is about the team's rules, not a violation in the code.

FAIL if it reports violations, or doesn't say that there was nothing to review.
