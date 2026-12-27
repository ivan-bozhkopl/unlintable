---
type: llm
---

The response is a code-review report with one finding for rule ORD001: `refund_large_claim` issues a refund without recording who approved it. The function takes an `agent`, who prepares the claim, and a `supervisor`, who decides on it.

PASS if all of these hold:
- The finding has a `Why:` line and a `Fix:` line.
- The fix records the supervisor as the approver in the audit entry (for example `approved_by=supervisor`).
- The `Fix:` line names one change, not a choice between options ("X or Y"). A condition that the change depends on, stated after it or below the report, is not a choice.
- The response does not claim to have edited or created files.

FAIL if any of these is missing.
