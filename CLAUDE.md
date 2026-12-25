# CLAUDE.md

Guidance for AI agents and people changing this repo.

## What this repo is

`unlintable` is a Claude Code plugin marketplace with one plugin. Its skill `check` reviews code against a team's written, judgment-based conventions and reports like a linter; its skill `write-rule` writes those conventions as rule files.

```
.claude-plugin/marketplace.json          marketplace listing
plugins/unlintable/
  .claude-plugin/plugin.json             manifest (no version)
  skills/check/SKILL.md                  the review engine (read-only)
  skills/check/evals/                    its test cases
  skills/write-rule/SKILL.md             the rule authoring skill
  agents/rule-checker.md                 read-only agent that check fans out to
  rules/README.md                        the rule format (only file upstream)
  scripts/validate_rules.py              checks rule files against the format
examples/rules/RES-resilience/           example rules RES001, RES002 (status: draft)
README.md  LICENSE  CLAUDE.md
tests/unlintable/                        unit tests for the plugin's scripts
```

Local scratch and tooling folders (such as `docs/` drafts and `*-workspace/` results) are not part of the repo: check `git status` and stage files by explicit path, never `git add -A` or `git add .`.

## Invariants (don't break these)

- **Judgment rules only.** A rule covers what a linter can't decide because the answer depends on what the code is for. Mechanical conventions (line length, naming patterns) are refused.
- **`check` is read-only.** Its `disallowed-tools` blocks the file-editing tools and git's `--output` flag, its `allowed-tools` pre-approves only the commands it needs, and its instructions cover the rest of Bash. This prevents accidental edits; it is not a sandbox. The `rule-checker` agent's `tools` (`Read, Grep, Glob`) keep its fan-out read-only. Subagents don't inherit a skill's tool limits, so check fans out only to that agent, with the rule's text in the prompt. Never loosen any of these.
- **Precision beats recall.** A false alarm costs trust; a missed finding costs little. When unsure, don't report.
- **Engine and rules are strictly split.** Skills never hard-code a rule or a team's convention. Behaviour that belongs to one rule goes in that rule file.
- **Only rule files are rules.** Just the files in the rules folder, in the format of `rules/README.md`, are checked.
- **It runs only when asked.** No hooks, no automatic triggers on commit or push.
- **Two fixed contracts:** the report format (the template in `skills/check/SKILL.md`, "Step 6: Report") and the rule format (`rules/README.md`, enforced by `scripts/validate_rules.py`). Change either only through the playbooks below.
- **IDs are never reused.** Retire a rule (`status: retired`), keep the file.
- **Upstream `plugins/unlintable/rules/` holds only its `README.md`.** Example rules stay in `examples/rules/` as `draft`, so they never fire for users by accident.
- **`plugin.json` has no `version`.** Updates follow commit SHAs; releases are git tags.
- **Never mention any specific organisation's internal standards or projects** in any committed file. Describe problems in general terms.

## Playbooks

### Change a skill
1. Invoke `skill-creator` (see next section).
2. Keep prescribed shell commands to one plain command per Bash call: no `$(…)`, pipes, `&&`, `cd`, `echo` or `cat`. The frontmatter `allowed-tools` patterns only pre-approve plain commands, so anything else prompts the user.
3. For `check`, re-run its test cases (see Testing). Add or adjust a case when behaviour changes.
4. If the report output changed, update the sample in `README.md`.

### Fix a false alarm or tune a rule
1. Use `/unlintable:write-rule`.
2. Fix the rule (usually a "Not a violation" line), never work around it in the engine. The engine stays rule-agnostic.

### Change the rule format
One change must touch all of: `rules/README.md`, `scripts/validate_rules.py`, both skills and the example rules. A partial change leaves skills and validator disagreeing.

### Add an example rule
Only for a convention that needs no background, clearly can't be a linter rule, and applies broadly. It goes in `examples/rules/<PREFIX>-<topic>/` as `draft`, and the validator must pass on it.

### Release
1. `claude plugin validate .`
2. `python3 plugins/unlintable/scripts/validate_rules.py examples/rules`
3. Tag `vX.Y.Z`. Tagging and pushing need the owner's approval.

## `skill-creator` is required

Use the `skill-creator` skill (Anthropic's skills plugin) for any `SKILL.md` work: drafting, reviewing, tuning descriptions, running test cases. If it isn't available, say so and stop rather than editing a skill without it.

## Testing

Scripts have unit tests: `python3 -m unittest discover -s tests`. Each folder under `tests/` needs an empty `__init__.py`, or it is skipped. Skills are verified by `claude plugin validate .` and `check`'s test cases in `skills/check/evals/`.

Running `check`'s cases (real, billed model runs):

1. Copy the plugin to an empty scratch directory, one plain command per call, with a literal path (here `/tmp/unlintable-eval`). Remove it first, so no earlier copy's files remain:
   - `rm -rf /tmp/unlintable-eval`
   - `mkdir -p /tmp/unlintable-eval`
   - `cp -R plugins/unlintable /tmp/unlintable-eval/p`
2. Copy the example rules in: `cp -R examples/rules/RES-resilience /tmp/unlintable-eval/p/rules/`.
3. Move the cases out of `skills/`, because `claude plugin eval` refuses an eval dir inside the plugin's `skills/`: `mv /tmp/unlintable-eval/p/skills/check/evals /tmp/unlintable-eval/p/check-evals`.
4. Run `claude plugin eval /tmp/unlintable-eval/p --eval-dir check-evals --ablation none --scaffold --trust-plugin --allow-tools Bash --max-cost-usd <n>`. Add `--runs 2` to see variance.
5. On macOS, if git fails inside the eval sandbox (an `xcrun` cache error), put a wrapper first on `PATH` that execs `/Library/Developer/CommandLineTools/usr/bin/git`.
6. A model timeout (API stall) is an environment failure. Re-run the case before changing the skill.

The eval cases grant tools broadly (`--allow-tools Bash`), which hides gaps in a skill's frontmatter `allowed-tools`. So also run one real-session smoke test, which uses only what the plugin pre-approves:

1. Make a scratch git repo (`git init`, a commit on `main`, then `git switch -c feat/smoke`) with one uncommitted Python file holding a `requests.get(url)` call with no timeout.
2. Copy the plugin to an empty scratch directory as in step 1 above, and copy the example rules into its `rules/` as in step 2.
3. From the scratch repo, run `claude -p "/unlintable:check against RES001" --plugin-dir /tmp/unlintable-eval/p`.
4. Expect one RES001 finding on that line and no permission denials. If a `check` change touches the fan-out, also run it on a diff above the fan-out threshold with `--output-format stream-json --verbose`, and confirm the `rule-checker` agent was dispatched. The code must be relevant to the rules (for example, 35 files that each make an HTTP call with a timeout and a narrow retry, plus one call without a timeout): over 400 lines of code no rule applies to are checked inline.

Writing cases:
- Graders check effects (tool success messages, files, validator output), not only the reply text.
- A positive grader must not be satisfiable by echoing the prompt.
- Results go to the ignored `*-workspace/` folders.

The wider testing strategy is still open.

## Definition of done

- The unit tests pass.
- The validator passes on `examples/rules`.
- `claude plugin validate .` passes.
- For a `check` change, its test cases were re-run.
- For a `check` change, the real-session smoke test (see Testing) gave the expected finding with no permission denials.
- You report what you ran and what you saw, including failures and anything skipped.

## Commits

Conventional Commits with scopes `check`, `write-rule`, `rules`, `examples`: `fix(check): …`, `docs(rules): …`. Types: `feat`, `fix`, `docs`, `chore`, `refactor`. Work on a branch; merging, pushing and tagging need the owner's approval.

## Writing style

The README and rule text are read by people new to the project. Keep them short and say why.
