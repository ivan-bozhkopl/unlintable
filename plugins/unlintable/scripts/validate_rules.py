#!/usr/bin/env python3
"""Validate unlintable rule files against the format in rules/README.md.

Usage: validate_rules.py <rules-dir> [<rules-dir> ...]

Prints one line per problem ("<path>: <message>") and a summary line.
Exit code: 0 when there are no problems, 1 otherwise, 2 on bad usage.
Standard library only: the frontmatter is a strict YAML subset on purpose.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Iterator
from pathlib import Path

GROUP_RE = re.compile(r"^(?P<prefix>[A-Z]{2,5})-[a-z0-9]+(?:-[a-z0-9]+)*$")
FILE_RE = re.compile(r"^(?P<id>[A-Z]{2,5}[0-9]{3})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
ID_RE = re.compile(r"^(?P<prefix>[A-Z]{2,5})[0-9]{3}$")
KEY_RE = re.compile(r"^(?P<key>[a-z_]+):(?: (?P<value>.*))?$")
# As in Markdown, up to three spaces may come before a heading or a code fence; more makes the line code.
HEADING_RE = re.compile(r"^ {0,3}##[ \t]+(?P<name>.*)$")
FENCE_RE = re.compile(r"^ {0,3}(?P<mark>`{3,}|~{3,})(?P<rest>.*)$")

REQUIRED_FIELDS = ("id", "title", "source", "severity", "applies_when", "status")
ALLOWED_VALUES = {
    "severity": {"high", "medium", "low"},
    "status": {"active", "draft", "retired"},
}
SECTIONS = ("Rule", "Why", "Violation", "Not a violation", "Examples")
NO_FRONTMATTER = "must start with a `---` frontmatter block closed by `---`"


def parse_frontmatter(lines: list[str]) -> tuple[dict[str, str], list[str]]:
    """Parse the strict subset: `key: value`, or `key: >` plus indented lines folded into one."""
    fields: dict[str, str] = {}
    problems: list[str] = []
    folding: str | None = None

    for number, line in enumerate(lines, start=2):
        if folding is not None and line.startswith((" ", "\t")) and line.strip():
            fields[folding] = (fields[folding] + " " + line.strip()).strip()
            continue

        folding = None
        if not line.strip():
            continue

        match = KEY_RE.match(line)
        if not match:
            problems.append(f"line {number}: not `key: value` or `key: >` (comments and lists are not allowed)")
            continue

        key, value = match["key"], (match["value"] or "").strip()
        if key in fields:
            problems.append(f"line {number}: duplicate field `{key}`")

        if value == ">":
            fields[key] = ""
            folding = key
        else:
            fields[key] = value
    return fields, problems


def find_headings(body: list[str]) -> tuple[list[tuple[int, str]], int | None]:
    """Return the `##` headings outside code blocks, and the index where an unclosed block opened."""
    headings: list[tuple[int, str]] = []
    fence, opened = "", None

    for index, line in enumerate(body):
        match = FENCE_RE.match(line)
        if fence:
            # Only the same character, at least as many times and nothing after it, closes a block.
            if match and match["mark"].startswith(fence) and not match["rest"].strip():
                fence, opened = "", None
        elif match and not (match["mark"].startswith("`") and "`" in match["rest"]):
            fence, opened = match["mark"], index
        elif heading := HEADING_RE.match(line):
            headings.append((index, heading["name"].strip()))
    return headings, opened


def check_sections(body: list[str], first_line: int) -> list[str]:
    """`first_line` is the file line number of `body[0]`."""
    headings, unclosed = find_headings(body)
    if unclosed is not None:
        return [f"code block opened on line {first_line + unclosed} is never closed"]

    names = [name for _, name in headings]
    if names != list(SECTIONS):
        return [f"sections must be exactly {', '.join(SECTIONS)} in this order; found {', '.join(names) or 'none'}"]
    
    problems = []
    bounds = [index for index, _ in headings] + [len(body)]
    for position, (index, name) in enumerate(headings):
        if not any(line.strip() for line in body[index + 1 : bounds[position + 1]]):
            problems.append(f"section `{name}` is empty")
    return problems


def split_frontmatter(lines: list[str]) -> tuple[list[str] | None, list[str], list[str]]:
    """Return (frontmatter lines, body lines, problems). The frontmatter is None when it can't be found."""
    if lines and lines[0].startswith("\ufeff"):
        return None, [], ["starts with a byte-order mark; save it as UTF-8 without one"]

    delimiters = [index for index, line in enumerate(lines) if line.rstrip() == "---"]
    if len(delimiters) < 2 or delimiters[0] != 0:
        return None, [], [NO_FRONTMATTER]

    end = delimiters[1]
    for index in (0, end):
        if lines[index] != "---":
            return None, [], [f"line {index + 1}: `---` must have nothing after it"]
    return lines[1:end], lines[end + 1 :], []


def check_file_name(name: str) -> list[str]:
    if FILE_RE.match(name):
        return []
    return ["file name must be `<ID>-<short-slug>.md`, e.g. `RES001-external-call-timeout.md`"]


def check_fields(fields: dict[str, str]) -> list[str]:
    problems = [f"missing or empty field `{key}`" for key in REQUIRED_FIELDS if not fields.get(key)]
    problems += [f"unknown field `{key}`" for key in fields if key not in REQUIRED_FIELDS]

    for key, allowed in ALLOWED_VALUES.items():
        if fields.get(key) and fields[key] not in allowed:
            problems.append(f"`{key}` must be one of {', '.join(sorted(allowed))}; got `{fields[key]}`")
    return problems


def check_rule_id(rule_id: str | None, file_name: str, group_prefix: str | None) -> list[str]:
    """A missing id is reported by check_fields, not here."""
    if not rule_id:
        return []

    problems = []
    id_match = ID_RE.match(rule_id)
    if not id_match:
        problems.append(f"id `{rule_id}` must be `<PREFIX><3 digits>`, e.g. `RES001`")
    elif group_prefix and id_match["prefix"] != group_prefix:
        problems.append(f"id `{rule_id}` does not match its group prefix `{group_prefix}`")
    file_match = FILE_RE.match(file_name)
    if file_match and file_match["id"] != rule_id:
        problems.append(f"id `{rule_id}` does not match the file name")
    return problems


def check_rule_file(path: Path, group_prefix: str | None) -> tuple[str | None, list[str]]:
    """Return the rule's id (if readable) and its problems."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        return None, [f"cannot read ({error})"]

    problems = check_file_name(path.name)
    frontmatter, body, split_problems = split_frontmatter(lines)
    problems += split_problems
    if frontmatter is None:
        return None, problems

    fields, parse_problems = parse_frontmatter(frontmatter)
    rule_id = fields.get("id")
    problems += parse_problems
    problems += check_fields(fields)
    problems += check_rule_id(rule_id, path.name, group_prefix)
    problems += check_sections(body, len(lines) - len(body) + 1)
    return rule_id, problems


def list_dir(directory: Path) -> tuple[list[Path], list[str]]:
    """Return the sorted entries, or a problem line when the folder can't be read."""
    try:
        return sorted(directory.iterdir()), []
    except OSError as error:
        return [], [f"{directory}: cannot read ({error})"]


def find_group_files(group: Path) -> Iterator[str | tuple[Path, str | None]]:
    """Yield, in order, problem lines and (rule file, group prefix) pairs for one group folder."""
    group_match = GROUP_RE.match(group.name)
    if not group_match:
        yield f"{group}: group folder must be `<PREFIX>-<topic>`, e.g. `RES-resilience`"

    prefix = group_match["prefix"] if group_match else None

    entries, problems = list_dir(group)
    yield from problems

    for path in entries:
        if path.name == "README.md" or path.name.startswith("."):
            continue
        if path.is_dir() or path.suffix != ".md":
            yield f"{path}: only rule files (.md) belong in a group folder"
        else:
            yield path, prefix


def find_rule_files(rules_dir: Path) -> Iterator[str | tuple[Path, str | None]]:
    """Yield, in order, problem lines and (rule file, group prefix) pairs for one rules folder."""
    if not rules_dir.is_dir():
        yield f"{rules_dir}: not a directory"
        return

    entries, problems = list_dir(rules_dir)
    yield from problems

    for entry in entries:
        if entry.name == "README.md" or entry.name.startswith("."):
            continue
        if entry.is_dir():
            yield from find_group_files(entry)
        else:
            yield f"{entry}: only group folders and README.md belong in the rules folder"


def validate(rules_dirs: list[Path]) -> tuple[int, list[str]]:
    """Check every rule file in the given folders, and that no ID is used twice.

    Return the number of rule files and one line per problem.
    """
    problems: list[str] = []
    seen: dict[str, Path] = {}
    count = 0

    for rules_dir in rules_dirs:
        for found in find_rule_files(rules_dir):
            if isinstance(found, str):
                problems.append(found)
                continue

            path, prefix = found
            count += 1

            rule_id, file_problems = check_rule_file(path, prefix)
            problems += [f"{path}: {message}" for message in file_problems]

            if not rule_id:
                continue
            if rule_id in seen:
                problems.append(f"{path}: id `{rule_id}` is already used by {seen[rule_id]}")
            else:
                seen[rule_id] = path
    return count, problems


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="validate_rules.py",
        description="Validate unlintable rule files against the format in rules/README.md.",
        epilog="Exit code: 0 when there are no problems, 1 otherwise, 2 on bad usage.",
    )
    parser.add_argument("rules_dirs", nargs="+", type=Path, metavar="rules-dir", help="a folder of rule groups")

    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    count, problems = validate(parse_args(argv).rules_dirs)

    for line in problems:
        print(line)

    print(f"validate_rules: {count} rule file(s), {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
