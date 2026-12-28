---
name: write-rule
description: Writes or edits unlintable rule files, the team's judgment-based coding conventions that /unlintable:check enforces. Use it when the user wants to turn a convention into a rule, turn a standards document (wiki page, ADR, style guide) into rules, fix a false alarm from check, or clarify an existing rule. Do not use it to run a review.
argument-hint: "[convention, rule ID, or pasted document]"
allowed-tools:
  - Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/validate_rules.py" *)
  - Bash(git rev-parse *)
  - Bash(git status *)
  - Bash(git diff *)
---

# unlintable: write-rule

Write a team convention down as a rule file that `/unlintable:check` can enforce, or fix an existing rule after a false alarm.

A rule is only as good as its edges. `check` is a model reading code, and it flags anything that resembles the rule unless the rule says which look-alikes are fine. So the work here is mostly pinning down what counts and what doesn't, not wording the headline.

How to work:

- **Files:** read with Read, Grep and Glob; write rule files with Write and Edit. Use Bash only for the validator and the read-only git commands in the frontmatter, one plain command per call, without `cd`, `$(…)`, pipes or `&&`. Those exact commands are pre-approved, so the user isn't interrupted by permission prompts. No `echo`, `cat`, `ls` or inline `python3 -c`.
- **Ask one question at a time,** and only what the user hasn't already told you. A user who gave the reason, the exceptions and the source up front should not be asked for them again.
- **Where you choose** (a group name, a severity, the wording), choose, say what you chose, and move on. The user can correct it.

## Step 1: Check where you are

Rules live in `plugins/unlintable/rules/` of a **clone of the plugin repo**: the team keeps its own copy of the `unlintable` repo (a fork or a private repository), adds rules there, and installs that copy. Before anything else, confirm the current repo is such a clone:

1. `git rev-parse --show-toplevel` prints the repo root, `<root>`. Paths below are written relative to it, but always use them as absolute paths built from `<root>` (`<root>/plugins/unlintable/rules/README.md`) in Read, Write, Edit, Glob and Bash calls. The session may have started in a subfolder of the clone, and `cd` is not available, so a relative path could point at the wrong place.
2. Read `<root>/.claude-plugin/marketplace.json`. It must exist and list a plugin whose `name` is `unlintable`.

If either check fails, **stop without writing anything**, and explain:

- Rules aren't kept in the project being reviewed; they live in the team's own copy of the plugin repo, so every developer who installs it gets the same rules.
- To set one up: if the team has no copy yet, make one as "Set up for your team" in the README describes: a fork if the rules may be public, otherwise a private repository, because GitHub forks of a public repository are always public. Clone the copy, open Claude Code in the clone, and install it from there with `/plugin marketplace add <path to the clone>` and `/plugin install unlintable@unlintable`; teammates add the copy's URL instead.
- Then rerun `/unlintable:write-rule` in the clone, with the same request.

Never write under `${CLAUDE_PLUGIN_ROOT}`. That is the installed copy of the plugin, and the next update replaces it, rules and all.

## Step 2: Read the format and the existing rules

Read before writing:

1. `plugins/unlintable/rules/README.md`: the rule format. It is the single source of truth for fields, sections, IDs and lifecycle; follow it over anything you remember.
2. Every existing rule: `plugins/unlintable/rules/*/*.md`. You need them for the overlap check and for the next free ID.
3. `examples/rules/*/*.md`, if present: models of good rules. Match their tone, their concreteness and the shape of their "Not a violation" lists. They are examples, not the team's rules: they don't count for overlaps or IDs.

Then pick the path that matches the request: a document (Step 3), a new rule (Step 4), or a change to an existing rule (Step 5).

## Step 3: From a document

When the user pastes or points to a standards document (a wiki page, an ADR, a style guide):

1. Split it into candidate conventions, one per thing the code must or must not do.
2. Classify each one:
   - **Judgment:** the answer depends on what the code is for. Belongs here.
   - **Mechanical:** a short script could check it with no false alarms (formatting, naming, imports, line length, complexity limits). Name the tool that fits: a linter rule (with its setting, such as ruff's `line-length`), a pre-commit hook or a CI job.
   - **Procedure:** something people do rather than something the code is (deploying, releasing, reviewing). It doesn't belong in a rule.
   - **Too vague:** "write clean code". Say what is missing before it could become a rule: what counts as a violation, or what is allowed.
3. Show the list as a numbered table (candidate, class, a short note) and let the user choose which judgment ones to write.
4. Write each chosen one with Step 4, one at a time, finishing one before starting the next. The document is usually the `source`.

## Step 4: New rule

### 4.1 Interview

If the request is plainly **mechanical** or a **procedure** (definitions in Step 3), such as a line length, a naming pattern or a release step, skip the interview and go straight to 4.2: asking for a reason and a source only to refuse wastes the user's time.

Otherwise ask, one question at a time, until these four are specific:

- **The violation:** what code breaks it, concretely enough that two reviewers would agree.
- **The allowed cases:** what looks like a violation but is fine. Push on this one: ask what the team would wave through in review, and suggest likely look-alikes yourself (test code, generated code, a requirement met somewhere other than the flagged line, a case already handled by a framework).
- **The reason:** why the team cares, in a sentence.
- **The `source`:** where it was agreed (a link, `ADR 12`, `Team retro, 2026-11`). If nobody can say, use what the user gives you, such as `Agreed in chat, 2026-12`, and say that a real reference makes findings more convincing.

Skip any question the request already answers.

### 4.2 Classify

If the convention is **mechanical** or a **procedure** (definitions in Step 3), stop and write no file. Say where it belongs instead, naming the tool and setting when you can: "max line length 100" is ruff's or flake8's `line-length`/`max-line-length`, or the formatter's line length, not a rule. A mechanical check written as a rule costs a model call on every review and still produces false alarms a linter wouldn't.

### 4.3 Overlap check

Compare the new rule with every existing rule. Report any **duplicate** (an existing rule already covers it; offer to extend that rule's text instead) and any **conflict** (one rule would flag what the other requires). Let the user decide before writing. With no overlap, say so in one line and continue.

### 4.4 Place it

- **Group:** use an existing group whose topic fits. Otherwise create one: `<PREFIX>-<topic>`, a prefix of 2–5 uppercase letters that no existing group uses, and a lowercase hyphenated topic (`DATA-data-access`, `SEC-security`).
- **ID:** the group prefix plus the next free number: one more than the highest number used in that group, counting retired rules, whose numbers stay taken. The first rule in a new group is `001`. The ID must not exist anywhere else in `plugins/unlintable/rules/`.
- **File:** `plugins/unlintable/rules/<group>/<ID>-<short-slug>.md`.

### 4.5 Write

Write the file in the README format: the six frontmatter fields and the five sections, in order, none empty. Set `status: active`: the pull request that adds the rule is its review. Use `draft` only when the user says the rule isn't ready for everyone, because a draft runs only when someone names it.

Put the most effort into:

- **`## Not a violation`:** the rule's defence against false alarms. List every look-alike from the interview, plus the ones a reader of the code would reasonably mistake for a violation. Several concrete lines beat one general one.
- **`## Examples`:** at least a bad snippet, the fixed version and a look-alike from "Not a violation". Add another only when it shows something different, such as a second form of the violation: `check` reads all of them on every review. The fixed version must be complete. When the fix stops the code doing something, show what it does instead, so nobody fills the gap with a new defect.

Also: `applies_when` in plain language, naming the language if the rule is language-specific; `severity` by the README's scale (`high` only for security and correctness); `## Violation` stated concretely, with the patterns a reviewer would look for.

### 4.6 Validate

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/validate_rules.py" <root>/plugins/unlintable/rules`, with `<root>` written out as the absolute path from Step 1 (one plain command, no other variables). Only this exact form is pre-approved: it runs the installed plugin's validator, which only reads, on the clone's rules. It prints one `<path>: <message>` line per problem and a summary. Fix every problem in the new file and run it again until it reports `0 problem(s)`.

Then show the file: paste its full content in your reply, in a fenced `markdown` block, followed by a short note on the choices you made. The user reviews the rule there before committing it, so a summary is not enough: they need to read the exact "Not a violation" lines and examples that `check` will use.

### 4.7 Next step

Tell the user what to do next:

1. **Try it on a real service before merging.** This is a recommendation, not a requirement: a reviewer can judge the text, but only a run shows what the rule flags. Run `/reload-plugins` if the plugin is installed from this clone; otherwise start Claude Code in that service with `claude --plugin-dir <root>/plugins/unlintable`. Then run `/unlintable:check <ID>`. Each false alarm becomes a new "Not a violation" line (`/unlintable:write-rule` again).
2. **Commit the file and open a pull request** (you don't commit). In a team's copy, members get the rule once it is merged and they update the plugin.

## Step 5: Edit a rule

Usually this is a false alarm from `check`.

1. **Get the false alarm:** the code that was flagged, the finding, and why it's wrong. Ask for whichever is missing. Read the rule file.
2. **Make the smallest change that fixes it,** usually one new line under `## Not a violation` that describes the allowed case in general terms (the pattern, not this one file), so the next look-alike is covered too. Leave every other line alone. If an existing line already covers the case, say so instead of adding a duplicate: the false alarm is then a `check` mistake, not a rule gap.
3. **If the request changes what the rule means** (it stops forbidding something it forbade, or starts forbidding something new), make the change only if the user still wants it, and say that it should go back to where `source` was agreed, since the rule now says something the team didn't agree to.
4. **Validate** with the same command as 4.6, then **show the diff:** run `git diff -- <root>/<rule file>` and paste its output in your reply, in a fenced `diff` block, so the user sees exactly what changed. If the file is untracked (`git status --short -- <root>/<rule file>` shows `??`), `git diff` prints nothing: paste the whole file in a fenced `markdown` block instead. Close with the same next steps as 4.7: load the change, rerun `/unlintable:check <ID>` on the flagged code, then commit.

To remove a rule, retire it: set `status: retired` and keep the file, so its ID stays taken and old findings never point at a different rule.

## Never

- **Commit,** push or open a merge request. The user reviews and commits.
- **Change an existing rule's `status`** unless the user asks for it.
- **Delete a rule file.** Retire it instead.
- **Edit anything outside `plugins/unlintable/rules/`,** such as the validator, the examples or `${CLAUDE_PLUGIN_ROOT}`. Inside it, change only rule files, never its `README.md`.
