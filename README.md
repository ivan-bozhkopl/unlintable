# unlintable

**Lint the unlintable: AI checks for the team rules your linter can't catch.**

`unlintable` is a Claude Code plugin for teams. You write down the coding standards and conventions (rules) you've agreed on, keep them in one shared place, and every developer can check their code against the same rules before opening a pull request.

It has two commands:

- **`/unlintable:write-rule`** helps you write a clear rule.
- **`/unlintable:check`** reviews a branch or existing code against your rules and reports like a linter.

Part of a report:

```
MEDIUM
  RES002  src/whois_svc/enrich.py:10  @tenacity.retry has no retry= predicate, so it retries every exception, including 4xx from raise_for_status() and JSON parse errors
          Why: retrying a failure that will fail again the same way adds load and delays the real error. (source: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
          Fix: add an is_transient(error) predicate that returns True for httpx.TransportError, and for httpx.HTTPStatusError only when the status is >= 500 or is 408/429. Pass it as retry=tenacity.retry_if_exception(is_transient).

Checked: RES001, RES002
Skipped: —
```

## The problem

Teams agree on rules for their code, but the rules live in a wiki or in people's heads. Whether a change follows them depends on who reviews it and what they remember.

Linters solve this for deterministic rules, such as formatting, naming or types: a script can decide them, the same way every time. Other rules are not deterministic, because the answer depends on what the code is for: is this failure worth retrying? Does this logic belong in this layer?

`unlintable` checks the rules that aren't deterministic. It doesn't replace your linter: a rule that a script can decide belongs there, where it is cheaper and more reliable.

## Where the rules live

The plugin comes with no rules: your team writes its own. Rules are part of the plugin, so the team:

1. makes its own copy of this repo;
2. writes its rules into that copy, in `plugins/unlintable/rules/`;
3. installs the plugin from that copy, not from this repo.

Everyone then checks against the same rules, and no rule files go into the projects you check. [Set up for your team](#set-up-for-your-team) has the commands.

## Quick start

Try it on your own machine with two example rules. You need [Claude Code](https://code.claude.com) and Python 3. Each check uses tokens, and large ones cost more.

1. Clone the repo and copy the example rules into the rules folder:

   ```bash
   git clone https://github.com/ivan-bozhkopl/unlintable ~/code/unlintable
   cd ~/code/unlintable
   cp -R examples/rules/RES-resilience plugins/unlintable/rules/
   ```

2. Install the plugin from your clone. In Claude Code:

   ```
   /plugin marketplace add ~/code/unlintable
   /plugin install unlintable@unlintable
   ```

3. Open a Python project and run the two examples. They are drafts, so you name them:

   ```
   /unlintable:check against RES001 and RES002
   ```

4. To write your own rule, open Claude Code in `~/code/unlintable` and run `/unlintable:write-rule`. Then run `/reload-plugins` to load it.

## Set up for your team

1. **Make the copy.** If your rules can be public, fork this repo on GitHub. Forks of a public repo are always public, so for private rules create an empty private repository and push a clone to it:

   ```bash
   git clone https://github.com/ivan-bozhkopl/unlintable
   cd unlintable
   git remote rename origin upstream
   git remote add origin <your-empty-private-repo-url>
   git push -u origin main
   ```

2. **Add your rules** in a clone of the copy. Install the plugin from that clone (`/plugin marketplace add <path to the clone>`, then `/plugin install unlintable@unlintable`), run `/unlintable:write-rule`, then commit and push the new rules.

3. **Each developer installs the copy:**

   ```
   /plugin marketplace add <your-copy-url>
   /plugin install unlintable@unlintable
   ```

   Then turn on auto-update in `/plugin` → Marketplaces. It is off by default, and without it people keep running old rules. For a private repository, git must be able to reach it without asking for a password.

4. **Take engine updates when you want them.** In a clone of a fork, first add this repo as `upstream`; a private copy made as above already has it:

   ```bash
   git remote add upstream https://github.com/ivan-bozhkopl/unlintable   # fork only
   git fetch upstream
   git merge upstream/main
   ```

## Using `check`

| Command | What it reviews |
| --- | --- |
| `/unlintable:check` | Your branch, including uncommitted and new files. With no changes, the existing code |
| `/unlintable:check audit src/billing` | Existing code in that folder |
| `/unlintable:check RES001` | Your branch, against that rule only. A group also works: `the RES rules` |
| `/unlintable:check include all drafts` | Your branch, against active and draft rules |

With no changes and no path, it audits `src/`, or the whole repo if there is no `src/`, so name a folder in a large project.

The end of the report shows what was covered:

- **`Checked:`** the rules that applied to this code.
- **`Skipped:`** the rules that didn't, and why. If nothing is listed under `Checked:`, "No findings." doesn't mean the code passed.
- **`Config issues:`** rule files that are broken and were not used.

`check` only reports. To fix a finding, ask after you have the report.

It runs apart from your conversation on Sonnet, whatever model your session uses, which keeps the cost down. To change that, edit `model:` in `plugins/unlintable/skills/check/SKILL.md` in your copy. It leaves out lockfiles, minified files and generated code unless you name the file.

## Writing rules

A rule is one Markdown file: what must hold, why, what breaks it, what looks wrong but is fine, and examples. See [a complete rule](examples/rules/RES-resilience/RES002-retry-transient-only.md) or the [full format](plugins/unlintable/rules/README.md).

Run `write-rule` in a clone of your copy. It interviews you and writes the file, or points you to a linter when a script could check the rule. It can also start from a document, such as a wiki page, and pick out the rules that fit. It never commits.

- **Try a rule before sharing it.** Start Claude Code in a real project with `claude --plugin-dir <your clone>/plugins/unlintable`, then run `/unlintable:check <ID>`.
- **Fix false alarms in the rule.** Run `write-rule` with the flagged code, and it adds the exception.
- **Control when a rule runs.** `active` rules run by default, `draft` rules run only when you ask for them, and `retired` rules never run.
- **Test important rules.** [Rule evals](plugins/unlintable/evals/rules/README.md) show whether a rule still works after a change.

## Ways to make unlintable stronger

- **Review rules before the team gets them.** Add rules through pull requests (merge requests), so the team can discuss and approve each one before everyone is checked against it.

## Working alone

`unlintable` is designed for teams, but there are two ways to use it on your own:

- **Keep your own copy,** as in the Quick start. This works well if you want the same rules in several projects.
- **Ask your AI agent to adapt it to your project.** The plugin packaging is there to share rules, so one project doesn't need it. Point your agent at this repo and ask it to add the rule format and a simple check to your project.

## Limitations

- **It checks only your written rules.** It is not a general review: no bug hunting and no security scan. Keep your linters.
- **It runs only when someone runs it.** There is no ready-made CI check yet.
- **Results can vary.** An AI makes the judgment, so two runs can disagree. When unsure, `check` is told to leave a finding out.
- **You can't suppress a single finding.** Add an exception to the rule instead.
- **The example rules are for Python.** Your own rules can cover any language.
- **It works only in Claude Code.**

## Contributing

See [`CLAUDE.md`](CLAUDE.md).

## License

MIT. See [`LICENSE`](LICENSE).
