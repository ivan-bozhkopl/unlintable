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
  scripts/review_input.py                prints the rules and the change for check (read-only)
  evals/README.md                        how to run evals and what passes
  evals/check/                           skill evals for check, with invented rules
  evals/rules/README.md                  how teams test their rules (only file upstream)
examples/rules/RES-resilience/           example rules RES001, RES002 (status: draft)
examples/evals/                          evals for the example rules
README.md  LICENSE  CLAUDE.md
tests/unlintable/                        unit tests for the scripts and check's read-only settings
```

## Design decisions

The skills and the rule format say how things work. These are choices that are easy to undo by accident while improving them, so changing one needs the owner's approval.

- **`check` only reports and stays read-only.** It has no fix mode. Never loosen its `allowed-tools` or `disallowed-tools`, or the `rule-checker` agent's `tools`; `tests/unlintable/test_check_settings.py` guards those lists. Subagents don't inherit a skill's limits, so `check` fans out only to that agent. This prevents accidental edits but is not a sandbox, so the skill's instructions must still forbid writing through Bash.
- **`check` runs forked, on Sonnet at medium effort.** A review then costs the same whatever model and history the session has, and the evals run on the model users get. The fork doesn't see the conversation, so the request reaches it only through `$ARGUMENTS`.
- **Only rule files are rules, and only for judgment.** Nothing a linter could decide, nothing read from a project's own docs, and no rules stored in the reviewed project: a team shares them through its copy of the plugin.
- **Precision beats recall.** A false alarm costs trust; a missed finding costs little.
- **Skills never contain a rule.** Behaviour that belongs to one rule goes in that rule file.
- **It runs only when asked.** No hooks, no automatic triggers on commit or push.
- **`plugin.json` has no `version`.** Updates follow commit SHAs; releases are git tags.

## Upstream only

These keep the public repo generic. A team's copy doesn't follow them.

- `plugins/unlintable/rules/` and `plugins/unlintable/evals/rules/` hold only their `README.md`. Example rules stay in `examples/rules/` as `draft`, so they never fire for users by accident. Their evals stay in `examples/evals/`.
- No committed file mentions a specific organisation's internal standards or projects. Describe problems in general terms. A team's copy may name its own, for example as a rule's `source`.

## Playbooks

### Change a skill
1. Invoke `skill-creator` (see below).
2. Keep prescribed shell commands to one plain command per Bash call: no `$(…)`, pipes, `&&`, `cd`, `echo` or `cat`. The frontmatter `allowed-tools` patterns only pre-approve plain commands, so anything else prompts the user.
3. For a behaviour change to `check`, add or adjust a case ([how](plugins/unlintable/evals/README.md#writing-evals)), then run evals as the [eval strategy](plugins/unlintable/evals/README.md) says. Evals are billed: say what you will run and what it may cost, and ask first. If one fails before merge, stop and report it.
4. If the report output changed, update the sample in `README.md`.

### Fix a false alarm or tune a rule
1. For a team's rule, use `/unlintable:write-rule`. Edit the rules in `examples/rules/` directly: `write-rule` doesn't change them.
2. Fix the rule (usually a "Not a violation" line). Never work around it in a skill.

### Change the rule format
One change must touch all of: `rules/README.md`, `scripts/validate_rules.py`, both skills, the example rules and the rule files in `evals/`. A partial change leaves skills and validator disagreeing.

### Add an example rule
Only for a convention that needs no background, clearly can't be a linter rule, and applies broadly. It goes in `examples/rules/<PREFIX>-<topic>/` as `draft`, and the validator must pass on it. Add its two evals to `examples/evals/` (`<ID>-violations` and `<ID>-look-alikes`): teams copy them.

### Release
1. Run the checks that apply to every change (see Testing).
2. Tag `vX.Y.Z`. Tagging and pushing need the owner's approval.

## `skill-creator` is required

Use the `skill-creator` skill (Anthropic's skills plugin) to write or change the text of a `SKILL.md` or an agent, including its description. If it isn't available, say so and stop. A typo or link fix needs neither it nor evals.

Running the existing evals doesn't need it. When it does run evals, the [eval strategy](plugins/unlintable/evals/README.md) overrides its defaults, such as baseline runs.

## Testing

A change is done when every check that applies passes, and you've reported what you ran and saw, including failures and anything skipped.

| Check | Command or place | Run when |
| --- | --- | --- |
| Unit tests: the scripts work and `check` is still read-only | `python3 -m unittest discover -s tests` | every change |
| Rule files are valid | `python3 plugins/unlintable/scripts/validate_rules.py`, once with `examples/rules` and once with `plugins/unlintable/rules` | every change |
| The plugin is valid | `claude plugin validate .` | every change |
| Skill evals: `check` follows its instructions | `plugins/unlintable/evals/check/` | `check` or `rule-checker` changes |
| Rule evals: catches violations, leaves look-alikes alone | `examples/evals/`; a team's own in its copy's `plugins/unlintable/evals/rules/` | an example rule, its evals or the rule format changes; a team's own when its rule changes |
| Smoke test: no permission denials, expected finding | [the steps](plugins/unlintable/evals/README.md#smoke-test) | `check` changes |

Each folder under `tests/` needs an empty `__init__.py`, or it is skipped.

Evals are real, billed model runs. How to run and write them, when a change passes and what to do on a failure are in [`evals/README.md`](plugins/unlintable/evals/README.md).

## Commits

Conventional Commits with scopes `check`, `write-rule`, `rules`, `examples`: `fix(check): …`, `docs(rules): …`. Types: `feat`, `fix`, `docs`, `test`, `chore`, `refactor`. Stage files by explicit path, never `git add -A` or `git add .`: local drafts and tool output may be lying around. Work on a branch; merging, pushing and tagging need the owner's approval.

## Writing style

The README and rule text are read by people new to the project. Keep them short and say why.
