# Eval strategy

For people and agents changing the engine: `check`, its `rule-checker` agent or the rules used to test them. It says how to run and write evals, what to run, when a change passes and what to do on a failure. Teams testing their own rules follow [`rules/README.md`](rules/README.md).

Evals are real, billed model runs. Say what you will run and what it may cost, and ask first.

## Model

Run all evals on Sonnet 5.6 (`--model claude-sonnet-5-6`). A pass says nothing about other models. LLM graders keep the default judge model.

## Running evals

Unless a step says otherwise, run commands from the repository root. `check` reads rules only from the plugin's `rules/` folder, so run its evals on a copy of the plugin that holds exactly the rules a suite needs. Run one plain command per call:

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

3. Run `claude plugin eval /tmp/unlintable-eval/p --eval-dir <dir> --model claude-sonnet-5-6 --ablation none --scaffold --trust-plugin --no-publish --max-cost-usd <n> --allow-tools Bash -j 4`. `-j 4` runs four at once, at the same cost; lower it if you hit rate limits. `--no-publish` keeps the report local instead of publishing it to claude.ai. Add `--case <name>` to run one case, and `--runs 1` while iterating and before merging (without it each case runs 3 times).

- On macOS, if git fails inside the eval sandbox (an `xcrun` error, or a low score where `check` reviewed nothing), make the wrapper from [Rule evals](rules/README.md#on-macos) inside the copy instead, as `/tmp/unlintable-eval/p/evalbin/git`, and put `/private/tmp/unlintable-eval/p/evalbin` first on `PATH`. The sandbox can't read a wrapper outside the copy, or one reached through `/tmp`. In step 3, give `/private/tmp/unlintable-eval/p` as the target.
- Results are written inside the copy, so the next `rm -rf` deletes them.
- To run one group of the `check` evals, point `--eval-dir` at its folder, such as `evals/check/standard/cases/scope`.

## What to run

**While iterating**, run only the affected groups, once each (`--runs 1`):

| You change | Affected groups |
| --- | --- |
| `check` Step 1 (scope) | `scope` |
| `check` Steps 2 and 3 (loading and selecting rules) | `rule-selection`, `no-rules` |
| `check` Steps 4 and 5, or `rule-checker` | `review` |
| `check` Step 6 (report) | `report` |
| `check` "Never reported" | `review`, `scope` |
| `check`'s description | `trigger`, and `--case stops-without-git` from `scope` |

If a change fits no row, or you aren't sure, treat every group as affected.

`trigger` passes when the skill doesn't fire, so `stops-without-git` checks that it still does. It catches a description that rules the skill out, not one that is only vague.

**Before merging** a change to `check` or `rule-checker`:

1. Run all of `check`'s evals once (`--runs 1`), including `no-rules`. `SKILL.md` is one prompt, so an edit to one step can break another.
2. Run the affected groups once more (`--runs 1`).
3. For a change to `check`, run the [smoke test](#smoke-test).

**Example rule evals** (`examples/evals/`) run only when an example rule, its evals or the rule format changes. Treat them like an affected group.

Typo and link fixes need no evals.

## When a change passes

A run passes when all its graders pass.

| Case | Needs |
| --- | --- |
| affected | 3 of 3 runs |
| affected `<ID>-violations` | 2 of 3 runs: a false alarm costs more trust than a missed finding |
| the rest | the one run |

The three runs of an affected case are the last one from iterating and the two before merging. The one from iterating counts only if nothing it tested has changed since, the model included. Otherwise run the case once more.

A failed run counts. Don't repeat a case until it passes.

When `--max-cost-usd` is hit, the tool exits with code 2 and marks the result partial. A case can still show ✓ after only some of its runs, so count the runs and do the missing ones. Redo any run with a grader marked `skipped: cost ceiling` too: it wasn't fully graded, pass or fail.

A fix resets runs:

| You fix | What no longer counts |
| --- | --- |
| `check`'s `SKILL.md` or `rule-checker` | all earlier runs, including the run of everything |
| one case's graders or code | that case's runs |
| shared fixtures, eval rules or the validator | the runs of every case that uses them |
| a typo or link | nothing |

The next setup deletes results, so note each case's result and cost first.

## When something fails

Read the failed run's transcript and find the cause before changing anything.

- **While iterating:** fix and carry on. If the same case still fails after two fixes, stop and tell the person.
- **Before merging:** stop. Report the case, the grader, how many runs passed, the likely cause and the money spent. The person decides whether to fix, run again or accept. One miss of an `<ID>-violations` case is within the bar: mention it and carry on.
- **Broken environment** (timeout, API stall, `git` failing in the sandbox, missing rules): the run tested nothing, so it doesn't count. Retry a timeout or stall. Fix a broken setup first. After 3 retries, stop and tell the person.

## Smoke test

Evals run with `--allow-tools Bash`, which allows every Bash command, so they can't see a command missing from `check`'s own `allowed-tools`. A normal session can:

1. Make a scratch git repo (`git init`, a commit on `main`, then `git switch -c feat/smoke`) with one uncommitted Python file holding a `requests.get(url)` call with no timeout.
2. Prepare the plugin copy as in step 1 of "Running evals", and copy `examples/rules/RES-resilience` into its `rules/`.
3. From the scratch repo, run `claude -p "/unlintable:check against RES001" --model claude-sonnet-5-6 --plugin-dir /tmp/unlintable-eval/p --output-format json`.
4. Expect one RES001 finding on that line in `result`, and an empty `permission_denials`.

## Writing evals

- `check` evals use the invented `ORD` rules, never a well-known practice: the model could flag that without reading the rule. `ORD005` is broken on purpose.
- `evals/check/` is grouped by setup, because the rules folder differs, then by domain: `scope` (which code is reviewed), `rule-selection` (which rules run), `review` (how findings are made and checked), `report` (how they are shown) and `trigger` (requests the skill must stay out of).
- One situation per case, one requirement per grader. Add a case when a requirement needs a different repo or prompt; otherwise add a grader to an existing case, because an identical run costs money and shows nothing new.
- Cases in `evals/check/` share the shop in `standard/fixtures/`. Graders refer to its line numbers, so don't reformat it.
- Rule evals follow [`rules/README.md`](rules/README.md).
- Graders check effects (tool success messages, files, validator output), not only the reply text.
- A positive grader must not be satisfiable by echoing the prompt.
- Eval results written inside the repo are git-ignored.
