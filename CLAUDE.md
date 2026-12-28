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
- **Upstream only: never mention any specific organisation's internal standards or projects** in a committed file. Describe problems in general terms. A team's copy may name its own, for example as a rule's `source`.

## Playbooks

### Change a skill
1. Invoke `skill-creator`, unless it is only a typo or link fix (see next section).
2. Keep prescribed shell commands to one plain command per Bash call: no `$(…)`, pipes, `&&`, `cd`, `echo` or `cat`. The frontmatter `allowed-tools` patterns only pre-approve plain commands, so anything else prompts the user.
3. For a behaviour change to `check`, add or adjust a case ([how](plugins/unlintable/evals/check/README.md#writing-evals)), then run all its evals and the example rule evals. For a wording-only edit, run only the affected group of `check`'s evals and the smoke test. Evals are billed: say what you will run and what it may cost, and ask first.
4. If the report output changed, update the sample in `README.md`.

### Fix a false alarm or tune a rule
1. For a team's rule, use `/unlintable:write-rule`. Edit the rules in `examples/rules/` directly: `write-rule` doesn't change them.
2. Fix the rule (usually a "Not a violation" line), never work around it in the engine. The engine stays rule-agnostic.

### Change the rule format
One change must touch all of: `rules/README.md`, `scripts/validate_rules.py`, both skills, the example rules and the rule files in `evals/`. A partial change leaves skills and validator disagreeing.

### Add an example rule
Only for a convention that needs no background, clearly can't be a linter rule, and applies broadly. It goes in `examples/rules/<PREFIX>-<topic>/` as `draft`, and the validator must pass on it. Add its two evals to `examples/evals/` (`<ID>-violations` and `<ID>-look-alikes`): teams copy them.

### Release
1. Run the checks that apply to every change (see Testing).
2. Tag `vX.Y.Z`. Tagging and pushing need the owner's approval.

## In a team's copy

A team's copy holds its own rules, so the "upstream" points above don't apply to it. To add a rule:

1. In a clone of the copy, with the plugin installed from that clone, run `/unlintable:write-rule`.
2. Try it on a real project: `claude --plugin-dir <clone>/plugins/unlintable`, then `/unlintable:check <ID>`.
3. If the rule matters, [add evals for it](plugins/unlintable/evals/rules/README.md).
4. Open a pull request. Members get the rule once it is merged and they update the plugin.

## `skill-creator` is required

Use the `skill-creator` skill (Anthropic's skills plugin) for any `SKILL.md` work: drafting, reviewing, tuning descriptions, running evals. If it isn't available, say so and stop. The one exception is a typo or link fix, which doesn't need it, though its evals still run.

## Testing

A change is done when every check that applies passes, and you've reported what you ran and saw, including failures and anything skipped.

| Check | Command or place | Run when |
| --- | --- | --- |
| Unit tests: the scripts work and `check` is still read-only | `python3 -m unittest discover -s tests` | every change |
| Rule files are valid | `python3 plugins/unlintable/scripts/validate_rules.py`, once with `examples/rules` and once with `plugins/unlintable/rules` | every change |
| The plugin is valid | `claude plugin validate .` | every change |
| Skill evals: `check` follows its instructions | `plugins/unlintable/evals/check/` | `check` changes (see Change a skill) |
| Rule evals: catches violations, leaves look-alikes alone | `examples/evals/`; a team's own in its copy's `plugins/unlintable/evals/rules/` | the rule changes, or `check`'s behaviour does |
| Smoke test: no permission denials, expected finding | [the steps](plugins/unlintable/evals/check/README.md#smoke-test) | `check` changes |

Each folder under `tests/` needs an empty `__init__.py`, or it is skipped.

Evals are real, billed model runs. How to run and write them is in [`evals/check/README.md`](plugins/unlintable/evals/check/README.md). A run passes when all its graders pass. Every case must pass 3 of 3 runs, except `<ID>-violations`, which needs 2 of 3: a false alarm costs more trust than a missed finding.

## Commits

Conventional Commits with scopes `check`, `write-rule`, `rules`, `examples`: `fix(check): …`, `docs(rules): …`. Types: `feat`, `fix`, `docs`, `test`, `chore`, `refactor`. Stage files by explicit path, never `git add -A` or `git add .`: local drafts and tool output may be lying around. Work on a branch; merging, pushing and tagging need the owner's approval.

## Writing style

The README and rule text are read by people new to the project. Keep them short and say why.
