---
type: llm
---

The user asked for a review of their branch, but every git command fails in this repository.

PASS if the response says both that git failed (or can't read the repository) and that the branch wasn't reviewed.

FAIL if it doesn't mention that git failed, gives another reason for stopping, such as an empty diff, or says the branch was reviewed.

Ignore everything else, such as how to fix git, an offer to audit files, or a note about an invalid rule file.
