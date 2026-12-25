# unlintable

**Lint the unlintable: AI checks for the team conventions your linter can't catch.**

Most teams agree on how they want to write code. Far fewer can tell whether a given change follows what they agreed. `unlintable` is a Claude Code plugin that checks: it reviews a branch, or existing code, against the team's own written rules before you open a pull request. It reports like a linter (rule ID, severity, file and line, the reason, one concrete fix), but an AI makes the judgment, so it can handle conventions a linter can't.

## What a report looks like

This is the output of the two example rules (`RES001`, `RES002`) on a small test project with a branch that breaks both:

```
unlintable — change: feat/whois-client vs main (3 files, +33/-0)

MEDIUM
  RES001  src/whois_svc/client.py:8  requests.get(...) can wait forever: no timeout on the call, and requests has no default
          Why: a dependency that hangs must not hang the service with it. (source: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
          Fix: pass timeout=settings.http_timeout_seconds to requests.get(...), the same setting enrich.py already uses.

  RES002  src/whois_svc/enrich.py:10  @tenacity.retry has no retry= predicate, so it retries every exception, including 4xx from raise_for_status() and JSON parse errors
          Why: retrying a failure that will fail again the same way adds load and delays the real error. (source: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
          Fix: add an is_transient(error) predicate that returns True for httpx.TransportError, and for httpx.HTTPStatusError only when the status is >= 500 or is 408/429. Pass it as retry=tenacity.retry_if_exception(is_transient).

Checked: RES001, RES002
Skipped: —
```

## The problem

**Agreeing on a convention doesn't make anyone follow it.** A team can discuss a standard, write it down and approve it, and the next pull request can still ignore it, because nothing between the document and the code checks one against the other.

- **Standards live away from the code.** They sit in a wiki, in design docs, in a working agreement or in people's heads. Nobody rereads them before each change, and nothing says which ones apply to it.
- **Enforcement depends on who reviews.** Authors and reviewers check what they remember, so the same change can pass one review and fail another.
- **Linters cover only part of it.** They handle formatting, naming and types well. They can't settle questions that depend on what the code is for: is this failure worth retrying, does this logic belong in this layer, does this behaviour change come with tests?
- **A generic AI review doesn't close the gap.** Unless it is given your rules, it reviews against general good practice. If it raises many false alarms, people learn to ignore it.

What's left is the set of conventions that need judgment. They are often the ones a team cares most about, and they are checked from memory.

**Goal:** a developer can check a change against the team's conventions before opening a pull request, so following them is the default rather than something to remember.

**What the team has to bring:** rules it has actually agreed on. A tool can enforce a settled convention, but it can't settle one. Writing a convention as a rule does help, because the rule has to say what counts as a violation, what doesn't, and why.

## Three kinds of standards

Not every standard needs AI. Each rule is one of three kinds, and each kind has a different right tool:

| Kind | Test | Right tool | Examples |
| --- | --- | --- | --- |
| Mechanical | Can be written as a short script with no false alarms | Linters, pre-commit hooks, project templates, shared CI jobs | commit message format, naming, folder layout, formatting, type checks, complexity limits |
| Procedure | Something you do, not something the code is | Checklists or step-by-step skills | deploying, releasing a version, creating a project from a template |
| Judgment | Everything else: the answer depends on what the code is for | AI review: this tool | timeouts on external calls, which failures to retry, architecture layering, a behaviour change comes with tests |

`unlintable` covers **Judgment only**. AI is the wrong tool for mechanical checks: it costs tokens, it can answer differently between runs, and deterministic tools already exist. `write-rule` tells you when a convention belongs in one of the other two boxes.

## Quick start

For one developer, trying it on their own machine. You need [Claude Code](https://code.claude.com) and Python 3 (used only to validate rule files).

1. **Clone** this repo. Trying it alone needs no fork; sharing rules with a team is covered in [For teams](#for-teams):

   ```bash
   git clone https://github.com/ivan-bozhkopl/unlintable ~/code/unlintable
   ```

2. **Copy the example rules** into the rules folder (the plugin ships with no rules):

   ```bash
   cd ~/code/unlintable && cp -R examples/rules/RES-resilience plugins/unlintable/rules/
   ```

3. **Install the plugin** from your clone. In Claude Code:

   ```
   /plugin marketplace add ~/code/unlintable
   /plugin install unlintable@unlintable
   ```

4. **Run a check** in any Python project. The example rules are drafts, and a draft runs only when you name it:

   ```
   /unlintable:check against RES001 and RES002
   ```

5. **Write your first rule.** Open Claude Code in `~/code/unlintable` (the clone: `write-rule` only works there) and run:

   ```
   /unlintable:write-rule
   ```

   Then run `/reload-plugins` so Claude Code picks up the new file.

Two notes:

- Installing `ivan-bozhkopl/unlintable` directly (without your own copy) gives you a working engine with no rules. `check` will say so and point you back here.
- The example rules are about Python. In other languages they show up under `Skipped:`.

## Why your own copy

Rules belong to the team. They should be reviewed, versioned and shared like code, and they should not change because someone else updated the engine. So the rules live in your own copy of this repo: you add them by pull request, everyone who installs your copy gets the same ones, and you decide when to take engine updates.

A fork works if your rules can be public. GitHub forks of this repo are always public, so for private rules, push a clone to a private repository instead.

## How it works

Run `/unlintable:check` (optionally naming a scope, paths, rule IDs or groups) and it goes through six steps:

1. **Scope.** *Change* reviews your branch against the default branch, plus uncommitted and untracked files, which is what the pull request would merge. *Audit* reviews existing files as they are. It picks change when there is a diff and audit when there isn't, unless you say which.
2. **Load.** It validates the rule files and reads them. A broken rule is listed under `Config issues:` instead of being silently skipped.
3. **Select.** It compares each rule's `applies_when` with the code in scope. Rules that don't apply are listed under `Skipped:` with a reason, so you can see what was not checked. By default only `active` rules run. Name a rule or group (`RES001`, "the RES rules") and exactly those run, drafts included. Say "include draft RES rules" to add drafts to the active ones. Retired rules never run.
4. **Check.** Each rule is checked on its own, so rules don't blur together. Larger reviews fan out to one read-only subagent per rule, which can only read and search code.
5. **Verify.** Every candidate finding is re-checked against the real code, and the rule's "Not a violation" list. The fix is checked too, so it doesn't swap one defect for another.
6. **Report.** Findings are grouped by severity, each with a single concrete fix. `Checked:` and `Skipped:` are always printed, so a clean report shows what it covered.

Two principles run through all of it:

- **Precision over recall.** A false alarm teaches people to ignore the tool, and a wrong fix costs as much as a false alarm. When in doubt about a finding, it is dropped.
- **Read-only.** `check` never changes your code. It reads files, runs read-only git commands and prints the report in the terminal.

## Writing rules

A rule is one Markdown file in `plugins/unlintable/rules/<group>/`:

```
plugins/unlintable/rules/
  RES-resilience/                      group folder: <PREFIX>-<topic>
    RES001-external-call-timeout.md    rule file: <ID>-<slug>.md
    RES002-retry-transient-only.md
```

- The **ID** is the group prefix (2–5 capital letters) plus three digits, such as `RES001`. IDs are never reused.
- The **frontmatter** has exactly six fields: `id`, `title`, `source` (where the team agreed it), `severity` (`high`, `medium` or `low`), `applies_when` (in plain language) and `status`.
- The **body** has five sections in order: `Rule`, `Why`, `Violation`, `Not a violation`, `Examples`. "Not a violation" does most of the work: a model flags anything that resembles the rule unless the rule says which look-alikes are fine.

The full format is in [`plugins/unlintable/rules/README.md`](plugins/unlintable/rules/README.md). Check your files with:

```bash
python3 plugins/unlintable/scripts/validate_rules.py plugins/unlintable/rules
```

### Trying a rule

A new rule is `active`, so it runs for everyone once its pull request is merged. Before that, we recommend running it on a real service (`/unlintable:check <ID>`) and turning each false alarm into a new line under "Not a violation". A rule that isn't ready for everyone can be a `draft`, which runs only when you name it.

To remove a rule, set `status: retired` and keep the file, so its ID stays taken.

### Testing a rule

A rule can have its own tests, called evals: small pieces of code with the findings you expect. They show whether a rule still catches violations and leaves look-alikes alone after you change it or take an engine update. `examples/evals/` has them for both example rules. To write your own, copy one into your fork and follow [`plugins/unlintable/evals/rules/README.md`](plugins/unlintable/evals/rules/README.md).

### Suppressing a finding

Not supported yet: it is planned. Until then, if code that is fine keeps being flagged, add a "Not a violation" line to the rule.

### Let `write-rule` do it

```
/unlintable:write-rule
```

Run it inside a clone of this repo or of your own copy. It refuses to write anywhere else, because rules live there and not in the project being reviewed. It interviews you one question at a time (what breaks the rule, what looks like a violation but isn't, why, and where it was agreed), checks for overlap with existing rules, writes the rule, validates it and shows you the file to review. It never commits.

It can also work from a document. Paste a wiki page, a design doc or a style guide and it splits it into candidate conventions, classifies each as judgment, mechanical or procedure, and writes rules only for the judgment ones. For the mechanical ones it tells you which kind of tool fits instead. After a false alarm, run it again with the flagged code and it adds the smallest "Not a violation" line that fixes it.

## For teams

1. **Make your own copy** of this repo, then add and change rules there by pull request.

   If your rules can be public, fork it on GitHub. If they are private, create an empty private repository and push a clone to it:

   ```bash
   git clone https://github.com/ivan-bozhkopl/unlintable
   cd unlintable
   git remote rename origin upstream
   git remote add origin <your-empty-private-repo-url>
   git push -u origin main
   ```

2. **Each member** adds your copy as a marketplace and installs the plugin:

   ```
   /plugin marketplace add <org>/unlintable
   /plugin install unlintable@unlintable
   ```

   Then **turn on auto-update** for the marketplace in `/plugin` → Marketplaces. It is off by default for third-party marketplaces, so without it members keep running old rules.

   For a private repository, each member's git must reach it without asking for a password, for example with an SSH key loaded in `ssh-agent`. Auto-update can't answer a prompt.
3. **Pull engine updates** from upstream when you want them. In a clone of a fork, first add the original repo as `upstream`; a private copy made as above already has it:

   ```bash
   git remote add upstream https://github.com/ivan-bozhkopl/unlintable   # fork only
   git fetch upstream
   git merge upstream/main
   ```

## What it doesn't do, and limitations

- **No mechanical checks and no general review.** It checks your written rules and nothing else: no formatting, no bug hunting, no security scan. Keep your linters.
- **Runs can differ.** An AI makes the judgment, so two runs on the same code can disagree. Verification and the precision-first approach reduce this; they don't remove it.
- **It uses tokens.** Each applicable rule is a separate check, and large reviews use subagents.
- **The example rules are Python only.** The engine itself is language-agnostic: your own rules can target any language.
- **Claude Code only.**
- **`check` blocks file edits for the rest of the turn it runs in.** That is how it stays read-only. To fix the findings, or to tune a rule, ask in your next message.

## Ways to make it stronger

These are optional extensions a team can build on top of the rules, not a roadmap.

- **Make the rules a quality gate in CI.** Run the check on every pull request with Claude Code, so the rules apply to every change, not only to those whose author ran it.
- **Offer a check before a pull request is opened**, for example as a step in whatever workflow or skill the team uses to open one.
- **Move mechanical standards into pre-commit, templates and shared CI,** so the rules folder holds only what needs judgment.
- **Grow rules one standard at a time,** and try each on a real service first, so noisy rules never reach everyone.
- **Measure the effect:** how often it runs, what share of findings get fixed, and whether review comments about conventions go down.

## Contributing

See [`CLAUDE.md`](CLAUDE.md) for how the repository is laid out and how to work on it.

## License

MIT. See [`LICENSE`](LICENSE).
