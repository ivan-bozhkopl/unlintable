# CLAUDE.md

Guidance for AI agents and people changing this repo.

## What this repo is

`unlintable` is a Claude Code plugin marketplace with one plugin. Its skill `check` reviews code against a team's written, judgment-based conventions and reports like a linter; its skill `write-rule` writes those conventions as rule files.

```
.claude-plugin/marketplace.json          marketplace listing
plugins/unlintable/
  .claude-plugin/plugin.json             manifest (no version)
  skills/check/SKILL.md                  the review engine (read-only)
  skills/write-rule/SKILL.md             the rule authoring skill
  agents/rule-checker.md                 read-only agent that check fans out to
  rules/README.md                        the rule format (only file upstream)
  scripts/validate_rules.py              checks rule files against the format
  evals/check/                           skill evals for check, with invented rules
  evals/rules/README.md                  how teams test their rules (only file upstream)
examples/rules/RES-resilience/           example rules RES001, RES002 (status: draft)
examples/evals/                          evals for the example rules
README.md  LICENSE  CLAUDE.md
tests/unlintable/                        unit tests for the scripts and check's read-only settings
```

Local scratch and tooling folders (such as `docs/` drafts and `*-workspace/` results) are not part of the repo: check `git status` and stage files by explicit path, never `git add -A` or `git add .`.

## Invariants (don't break these)

- **Judgment rules only.** A rule covers what a linter can't decide because the answer depends on what the code is for. Mechanical conventions (line length, naming patterns) are refused.
- **`check` is read-only.** Its `disallowed-tools` blocks the file-editing tools and git's `--output` flag, its `allowed-tools` pre-approves only the commands it needs, and its instructions cover the rest of Bash. This prevents accidental edits; it is not a sandbox. The `rule-checker` agent's `tools` (`Read, Grep, Glob`) keep its fan-out read-only. Subagents don't inherit a skill's tool limits, so check fans out only to that agent, with the rule's text in the prompt. Never loosen any of these; `tests/unlintable/test_check_settings.py` guards the tool lists.
- **Precision beats recall.** A false alarm costs trust; a missed finding costs little. When unsure, don't report.
- **Engine and rules are strictly split.** Skills never hard-code a rule or a team's convention. Behaviour that belongs to one rule goes in that rule file.
- **Only rule files are rules.** Just the files in the rules folder, in the format of `rules/README.md`, are checked.
- **It runs only when asked.** No hooks, no automatic triggers on commit or push.
- **Two fixed contracts:** the report format (the template in `skills/check/SKILL.md`, "Step 6: Report") and the rule format (`rules/README.md`, enforced by `scripts/validate_rules.py`). Change either only through the playbooks below.
- **IDs are never reused.** Retire a rule (`status: retired`), keep the file.
- **Upstream `plugins/unlintable/rules/` and `plugins/unlintable/evals/rules/` hold only their `README.md`.** Example rules stay in `examples/rules/` as `draft`, so they never fire for users by accident. Their evals stay in `examples/evals/`.
- **`plugin.json` has no `version`.** Updates follow commit SHAs; releases are git tags.
- **Never mention any specific organisation's internal standards or projects** in any committed file. Describe problems in general terms.

## Playbooks

### Change a skill
1. Invoke `skill-creator` (see next section).
2. Keep prescribed shell commands to one plain command per Bash call: no `$(…)`, pipes, `&&`, `cd`, `echo` or `cat`. The frontmatter `allowed-tools` patterns only pre-approve plain commands, so anything else prompts the user.
3. For `check`, re-run its evals and the example rule evals (see Testing). Add or adjust a case when behaviour changes.
4. If the report output changed, update the sample in `README.md`.

### Fix a false alarm or tune a rule
1. Use `/unlintable:write-rule`.
2. Fix the rule (usually a "Not a violation" line), never work around it in the engine. The engine stays rule-agnostic.

### Change the rule format
One change must touch all of: `rules/README.md`, `scripts/validate_rules.py`, both skills, the example rules and the rule files in `evals/`. A partial change leaves skills and validator disagreeing.

### Add an example rule
Only for a convention that needs no background, clearly can't be a linter rule, and applies broadly. It goes in `examples/rules/<PREFIX>-<topic>/` as `draft`, and the validator must pass on it. Add its two evals to `examples/evals/` (`<ID>-violations` and `<ID>-look-alikes`): teams copy them.

### Release
1. `claude plugin validate .`
2. `python3 plugins/unlintable/scripts/validate_rules.py examples/rules`
3. Tag `vX.Y.Z`. Tagging and pushing need the owner's approval.

## `skill-creator` is required

Use the `skill-creator` skill (Anthropic's skills plugin) for any `SKILL.md` work: drafting, reviewing, tuning descriptions, running evals. If it isn't available, say so and stop rather than editing a skill without it.

## Testing

| Kind | Question it answers | Place | Run when |
| --- | --- | --- | --- |
| Unit tests | Do the scripts work, and is `check` still read-only? | `tests/unlintable/` | every change |
| Skill evals | Does `check` follow its instructions? | `plugins/unlintable/evals/check/` | `check` changes |
| Rule evals | Does the rule catch violations and leave look-alikes alone? | `examples/evals/`; a team's own in its copy's `plugins/unlintable/evals/rules/` | the rule or `check` changes |
| Smoke test | Does `check` run without permission denials? | the steps below | `check` changes |

### Unit tests

`python3 -m unittest discover -s tests`. Each folder under `tests/` needs an empty `__init__.py`, or it is skipped.

### Running evals

Evals are real, billed model runs. `check` reads rules only from the plugin's `rules/` folder, so run its evals on a copy of the plugin that holds exactly the rules a suite needs. Run one plain command per call:

1. Copy the plugin without its rules:
   - `rm -rf /tmp/unlintable-eval`
   - `mkdir -p /tmp/unlintable-eval`
   - `cp -R plugins/unlintable /tmp/unlintable-eval/p`
   - `rm -rf /tmp/unlintable-eval/p/rules`
   - `mkdir /tmp/unlintable-eval/p/rules`
   - `cp plugins/unlintable/rules/README.md /tmp/unlintable-eval/p/rules/`
2. Add the rules the suite needs:

   | Suite | Copy | `--eval-dir` |
   | --- | --- | --- |
   | `check` | `cp -R plugins/unlintable/evals/check/standard/rules/ORD-orders /tmp/unlintable-eval/p/rules/` | `evals/check/standard/cases` |
   | `check`, no rules | nothing | `evals/check/no-rules/cases` |
   | example rules | `cp -R examples/rules/RES-resilience /tmp/unlintable-eval/p/rules/`, then `rm -rf /tmp/unlintable-eval/p/evals/rules`, then `cp -R examples/evals /tmp/unlintable-eval/p/evals/rules` | `evals/rules` |

3. Run `claude plugin eval /tmp/unlintable-eval/p --eval-dir <dir> --ablation none --scaffold --trust-plugin --no-publish --max-cost-usd <n> --allow-tools Bash`. `--no-publish` keeps the report local instead of publishing it to claude.ai. Add `--case <name>` to run one case.

A run passes when all its graders pass. Every case must pass 3 of 3 runs, except `<ID>-violations`, which needs 2 of 3: a false alarm costs more trust than a missed finding.

- On macOS, if git fails inside the eval sandbox (an `xcrun` error, or a low score where `check` reviewed nothing), create `/tmp/unlintable-eval/p/evalbin/git`, an executable script that execs `/Library/Developer/CommandLineTools/usr/bin/git "$@"`, and put `/private/tmp/unlintable-eval/p/evalbin` first on `PATH`. The sandbox can't read a wrapper outside the copy, or one reached through `/tmp`. In step 3, give `/private/tmp/unlintable-eval/p` as the target.
- Results are written inside the copy, so the next `rm -rf` deletes them.
- A model timeout (API stall) is an environment failure. Re-run the case before changing the skill.
- To run one domain of the `check` evals, point `--eval-dir` at its folder, such as `evals/check/standard/cases/scope`.

### Smoke test

Evals run with `--allow-tools Bash`, which allows every Bash command, so they can't see a command missing from `check`'s own `allowed-tools`. A normal session can:

1. Make a scratch git repo (`git init`, a commit on `main`, then `git switch -c feat/smoke`) with one uncommitted Python file holding a `requests.get(url)` call with no timeout.
2. Prepare the plugin copy as in step 1 of "Running evals", and copy `examples/rules/RES-resilience` into its `rules/`.
3. From the scratch repo, run `claude -p "/unlintable:check against RES001" --plugin-dir /tmp/unlintable-eval/p --output-format json`.
4. Expect one RES001 finding on that line in `result`, and an empty `permission_denials`.

### Writing evals

- `check` evals use the invented `ORD` rules, never a well-known practice: the model could flag that without reading the rule. `ORD005` is broken on purpose.
- `evals/check/` is grouped by setup, because the rules folder differs, then by domain: `scope` (which code is reviewed), `rule-selection` (which rules run), `review` (how findings are made and checked), `report` (how they are shown) and `trigger` (requests the skill must stay out of).
- One situation per case, one requirement per grader. Add a case when a requirement needs a different repo or prompt; otherwise add a grader to an existing case, because an identical run costs money and shows nothing new.
- Cases in `evals/check/` share the shop in `standard/fixtures/`. Graders refer to its line numbers, so don't reformat it.
- Rule evals follow `plugins/unlintable/evals/rules/README.md`.
- Graders check effects (tool success messages, files, validator output), not only the reply text.
- A positive grader must not be satisfiable by echoing the prompt.
- Eval results written inside the repo are git-ignored.

## Definition of done

- The unit tests pass.
- The validator passes on `examples/rules`.
- `claude plugin validate .` passes.
- For a `check` change, its evals and the example rule evals pass.
- For an example rule change, its evals pass.
- For a `check` change, the smoke test gave the expected finding with no permission denials.
- You report what you ran and what you saw, including failures and anything skipped.

## Commits

Conventional Commits with scopes `check`, `write-rule`, `rules`, `examples`: `fix(check): …`, `docs(rules): …`. Types: `feat`, `fix`, `docs`, `chore`, `refactor`. Work on a branch; merging, pushing and tagging need the owner's approval.

## Writing style

The README and rule text are read by people new to the project. Keep them short and say why.
