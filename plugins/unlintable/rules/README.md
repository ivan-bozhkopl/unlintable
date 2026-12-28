# Rules

This folder holds your team's rules. It is empty in the original repository. To add your own, make your own copy of the repository (a fork, or a private repository if the rules must not be public), put your rules here, and have your team install the plugin from your copy instead of the original: the rules are part of the plugin, so everyone who installs your copy gets them (see "Set up for your team" in the main README).

Every rule is one Markdown file. `check` reads every rule here on every review; `write-rule` writes them in this format; `scripts/validate_rules.py` checks it.

## What belongs here

Only **judgment** rules: conventions where the answer depends on what the code is for, such as "business logic stays out of request handlers", "a behaviour change comes with tests" or "external calls have a timeout".

- Can it be written as a short script with no false alarms (formatting, naming, imports, complexity limits)? It is **mechanical**: use a linter, pre-commit hook or CI job instead.
- Is it something you *do* rather than something the code *is* (deploying, releasing)? It is a **procedure**: it doesn't belong here.

Only rule files are rules. A repo's own style guide or `CLAUDE.md` helps `check` understand the code; it is never enforced as a rule.

## Layout

```
rules/
  README.md                          this file
  RES-resilience/                    one folder per topic group
    RES001-external-call-timeout.md  one file per rule
    RES002-retry-transient-only.md
```

- **Group folder:** `<PREFIX>-<topic>`. The prefix is 2–5 uppercase letters; the topic is lowercase words joined by hyphens: `RES-resilience`, `ARCH-architecture`, `SEC-security`.
- **Rule file:** `<ID>-<short-slug>.md`, for example `RES001-external-call-timeout.md`.
- **ID:** the group prefix plus three digits: `RES001`. Unique in this folder.
- **New rule:** takes the next free number in its group. A new topic gets a new group.
- **IDs are never reused.** To remove a rule, set `status: retired` and keep the file. A retired rule is never checked, and its number stays taken, so old findings never point at a different rule.

## Frontmatter

A strict subset of YAML, so it can be read without a YAML library. Each field is `key: value` on one line, or `key: >` followed by indented lines that are joined into one. No comments, no lists, no other fields.

```yaml
---
id: RES001
title: External calls never wait forever
source: https://example.com/where-this-was-agreed
severity: medium
applies_when: >
  Python code makes or configures a call to an external system
  (HTTP, database, message broker, cache, gRPC, raw socket).
status: active
---
```

| Field | Meaning |
| --- | --- |
| `id` | The rule's ID. Every finding cites it |
| `title` | The rule in a few words |
| `source` | Where the convention was agreed: a link, or a short reference such as `ADR 12` or `Team retro, 2026-11`. Findings name it, so developers can see where a rule comes from |
| `severity` | `high`: security and correctness only. `medium`: resilience, configuration, typing, architecture. `low`: conventions |
| `applies_when` | In plain language, what the code must be doing for the rule to be worth checking. Name the language if the rule is language-specific. Not file globs: a path pattern can't say "adds a network call" |
| `status` | `active`: checked on every review. `draft`: checked only when someone names it. `retired`: never checked; keeps its ID taken |

## Sections

All five are required, in this order, and none may be empty. No other `##` headings are allowed (headings inside code blocks don't count, and every code block must be closed).

1. `## Rule`: one or two sentences on what must hold.
2. `## Why`: the reason, in a sentence or two. `check` shows it, shortened to one line, with every violation it reports, so put the main point first.
3. `## Violation`: what counts, stated concretely enough that two reviewers would agree.
4. `## Not a violation`: cases that look like a violation but are allowed. This is the rule's main defence against false alarms: a model checking code tends to flag anything that resembles the rule, and this list says which look-alikes to leave alone. When a false alarm shows up, the fix is usually a new line here.
5. `## Examples`: at least a bad snippet, the fixed version, and a look-alike from "Not a violation". Add another only when it shows something different, such as a second form of the violation: `check` reads all of them on every review. The fixed version must be complete. When the fix stops the code doing something, show what the code does instead, so nobody fills the gap with a new defect.

## Lifecycle

A new rule is `active`: the pull request that adds it is its review, and once merged it runs for everyone who installs your copy.

**Recommended before merging:** run it on a real service with `/unlintable:check <ID>`. A reviewer can judge the text, but only a run shows what the rule flags. Turn each false alarm into a new line under "Not a violation": that section decides whether people trust the rule.

Use `draft` for a rule that isn't ready for everyone. It runs only when someone names it.

## Check your rules

```bash
python3 plugins/unlintable/scripts/validate_rules.py plugins/unlintable/rules
```
