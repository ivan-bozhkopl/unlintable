# Rule evals

This folder holds the tests for your team's rules. It is empty in the original repository, like `rules/`: you add tests in your own copy, next to the rules they test.

A rule eval runs `check` on a small piece of code and compares the report with what you expect. It answers two questions about a rule: does it catch real violations, and does it leave look-alikes alone? Evals are recommended, not required. They help most when you change a rule, or take a new version of the engine.

## Add evals for a rule

1. From the root of your clone, copy the two example cases closest to your rule:

   ```bash
   cp -R examples/evals/RES001-violations plugins/unlintable/evals/rules/ARCH001-violations
   cp -R examples/evals/RES001-look-alikes plugins/unlintable/evals/rules/ARCH001-look-alikes
   ```

2. In each copy, replace:
   - the name, description and tags in `case.yaml`;
   - the rule ID in `prompt.md`;
   - the code in `files/`, keeping it under `src/`, which the prompt audits;
   - the rule ID, paths, line numbers and number of findings in `graders/`.

3. Run them:

   ```bash
   claude plugin eval plugins/unlintable --eval-dir evals/rules --case 'ARCH001-*' --ablation none --scaffold --no-publish --max-cost-usd 3 --allow-tools Bash
   ```

These are real model runs, so they cost money. `--max-cost-usd` sets the limit. `--no-publish` keeps the report, which holds your cases and code, on your machine instead of publishing it to claude.ai.

### On macOS

If you see an `xcrun` error, or `check` reviewed nothing, the eval sandbox can't run the system `git`. Give it a small wrapper inside the plugin (git ignores this folder):

```bash
mkdir -p plugins/unlintable/evalbin
printf '#!/bin/sh\nexec /Library/Developer/CommandLineTools/usr/bin/git "$@"\n' > plugins/unlintable/evalbin/git
chmod +x plugins/unlintable/evalbin/git
```

Then run the command from step 3 with the wrapper first on `PATH`, by its full path. Put this in front of it, on the same line:

```bash
PATH="$(pwd -P)/plugins/unlintable/evalbin:$PATH"
```

## The two cases

| Case | Code | Expected | Passes when |
| --- | --- | --- | --- |
| `<ID>-violations` | breaks the rule | every expected line, and nothing else | at least 2 of 3 runs |
| `<ID>-look-alikes` | resembles a violation, but is allowed | `No findings.` | all 3 runs |

Look-alikes are stricter because a false alarm costs more trust than a missed finding. The tool marks a case as failed unless every run passes, so for `<ID>-violations` read the runs.

## Writing good cases

- **Don't reuse the rule's own examples.** `check` reads them during the review, so repeating them tests copying, not judgment.
- **Don't hint at the answer.** No `# violation` comments and no file called `bad.py`.
- **Name the rule in the prompt.** Then only that rule runs, even if it is a draft.
- **Test each distinct decision once, not every bullet.** Bullets that apply the same decision to another library can share one test. An exception that needs its own reasoning gets its own.
- **Take look-alikes from real false alarms.** They show which exceptions the model gets wrong.
- **Check the result, not the layout.** Test which rule was reported on which line. The report format is tested with the skill.
