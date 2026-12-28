# Running and writing `check`'s evals

For people and agents changing `check`. Unless a step says otherwise, run commands from the repository root. When to run each kind of test, and how many runs must pass, is in `CLAUDE.md` at the repository root, under Testing.

## Running evals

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

- On macOS, if git fails inside the eval sandbox (an `xcrun` error, or a low score where `check` reviewed nothing), create `/tmp/unlintable-eval/p/evalbin/git`, an executable script that execs `/Library/Developer/CommandLineTools/usr/bin/git "$@"`, and put `/private/tmp/unlintable-eval/p/evalbin` first on `PATH`. The sandbox can't read a wrapper outside the copy, or one reached through `/tmp`. In step 3, give `/private/tmp/unlintable-eval/p` as the target.
- Results are written inside the copy, so the next `rm -rf` deletes them.
- A model timeout (API stall) is an environment failure. Re-run the case before changing the skill.
- To run one domain of the `check` evals, point `--eval-dir` at its folder, such as `evals/check/standard/cases/scope`.

## Smoke test

Evals run with `--allow-tools Bash`, which allows every Bash command, so they can't see a command missing from `check`'s own `allowed-tools`. A normal session can:

1. Make a scratch git repo (`git init`, a commit on `main`, then `git switch -c feat/smoke`) with one uncommitted Python file holding a `requests.get(url)` call with no timeout.
2. Prepare the plugin copy as in step 1 of "Running evals", and copy `examples/rules/RES-resilience` into its `rules/`.
3. From the scratch repo, run `claude -p "/unlintable:check against RES001" --plugin-dir /tmp/unlintable-eval/p --output-format json`.
4. Expect one RES001 finding on that line in `result`, and an empty `permission_denials`.

## Writing evals

- `check` evals use the invented `ORD` rules, never a well-known practice: the model could flag that without reading the rule. `ORD005` is broken on purpose.
- `evals/check/` is grouped by setup, because the rules folder differs, then by domain: `scope` (which code is reviewed), `rule-selection` (which rules run), `review` (how findings are made and checked), `report` (how they are shown) and `trigger` (requests the skill must stay out of).
- One situation per case, one requirement per grader. Add a case when a requirement needs a different repo or prompt; otherwise add a grader to an existing case, because an identical run costs money and shows nothing new.
- Cases in `evals/check/` share the shop in `standard/fixtures/`. Graders refer to its line numbers, so don't reformat it.
- Rule evals follow [`evals/rules/README.md`](../rules/README.md).
- Graders check effects (tool success messages, files, validator output), not only the reply text.
- A positive grader must not be satisfiable by echoing the prompt.
- Eval results written inside the repo are git-ignored.
