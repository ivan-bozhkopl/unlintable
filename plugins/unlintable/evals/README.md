# Eval strategy

For people and agents changing the engine: `check`, its `rule-checker` agent or the rules used to test them. It says what to run, when a change passes and what to do on a failure. How to run `check`'s evals is in [`check/README.md`](check/README.md). Teams testing their own rules follow [`rules/README.md`](rules/README.md).

Evals are real, billed model runs. Say what you will run and what it may cost, and ask first.

## Model

Run all evals on Sonnet 5.6 (`--model claude-sonnet-5-6`). A pass says nothing about other models. LLM graders keep the default judge model.

## What to run

**While iterating**, run only the affected groups, once each (`--runs 1`):

| You change | Affected groups |
| --- | --- |
| `check` Step 1 (scope) | `scope` |
| `check` Steps 2 and 3 (loading and selecting rules) | `rule-selection`, `no-rules` |
| `check` Steps 4 and 5, or `rule-checker` | `review` |
| `check` Step 6 (report) | `report` |
| `check` "Never reported" | `review`, `scope` |
| `check`'s description | `trigger` |

If a change fits no row, or you aren't sure, treat every group as affected. A change to `allowed-tools` also needs the [smoke test](check/README.md#smoke-test).

**Before merging** a change to `check` or `rule-checker`:

1. Run all of `check`'s evals once, including `no-rules`. `SKILL.md` is one prompt, so an edit to one step can break another.
2. Run the affected groups once more.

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
