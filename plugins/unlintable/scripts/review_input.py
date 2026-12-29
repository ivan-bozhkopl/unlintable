#!/usr/bin/env python3
"""Print what a review needs in one go: the rules, or the change with line numbers. Read-only.

Usage: review_input.py rules [--part N] [ID or group ...]
       review_input.py change [--part N] [--staged | --range A..B] [path ...]
       review_input.py files [--part N] [path ...]

`rules` prints every valid active rule in full and lists the others. With IDs (RES001) or groups (RES),
it prints exactly those, drafts included.
`change` prints the diff against the merge-base with the default branch, plus uncommitted and untracked files.
Both leave out lockfiles, minified files and generated code, and name what they left out. A file named as a path
is never left out.
`files` lists the tracked files of an audit (by default src/, or else the repo) with their line counts, and splits
them into parts for agents when they are too many for one session.
Long output is split into parts, because Claude Code cuts a command's output at about 30,000 characters.
Exit code: 0 even when git fails, because a failing command would stop the skill from loading; 2 on bad usage.
"""

from __future__ import annotations

import argparse
import itertools
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from validate_rules import parse_frontmatter, split_frontmatter, validate  # noqa: E402

RULES_DIR = Path(__file__).resolve().parent.parent / "rules"
PART_SIZE = 26_000
MAX_LINE = 500
CONTEXT_LINES = 15
AUDIT_LIMIT = 10_000  # lines that one session audits itself
AUDIT_PART = 5_000  # lines that one agent gets
SKIPPED_FOLDERS = {".venv", "venv", "node_modules", "build", "dist", "vendor", "third_party"}
LOCKFILES = {
    "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "poetry.lock",
    "Pipfile.lock", "uv.lock", "pdm.lock", "Cargo.lock", "go.sum", "Gemfile.lock", "composer.lock",
}  # fmt: skip
GENERATED_SUFFIXES = (".min.js", ".min.css", ".map", ".snap", "_pb2.py", "_pb2.pyi", "_pb2_grpc.py", ".pb.go")
# A marker that tools write at the top of a file, not a comment that only asks people not to edit.
GENERATED_RE = re.compile(r"^\W*(?:@generated\b|Code generated .*DO NOT EDIT)")
MARKER_LINES = 5
NAMES_SHOWN = 20
HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(?P<start>\d+)(?:,\d+)? @@")


class GitError(Exception):
    """Git could not answer."""


def git(*args: str, cwd: Path | None = None) -> str:
    environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    try:
        done = subprocess.run(["git", *args], cwd=cwd, env=environment, capture_output=True, check=False)
    except OSError as error:
        raise GitError(str(error)) from error
    if done.returncode:
        raise GitError(done.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return done.stdout.decode("utf-8", "replace")


def split_parts(blocks: list[str]) -> list[str]:
    """Join blocks into parts of at most PART_SIZE characters, cutting inside a block only when it is longer."""
    parts = [""]
    for block in blocks:
        if parts[-1] and len(parts[-1]) + len(block) > PART_SIZE:
            parts.append("")
        for line in block.splitlines(keepends=True):
            if len(parts[-1]) + len(line) > PART_SIZE:
                parts.append("")
            parts[-1] += line
    return parts


def print_part(blocks: list[str], number: int) -> None:
    parts = split_parts(blocks)
    if not 1 <= number <= len(parts):
        print(f"There is no part {number}: the last one is {len(parts)}.")
        return
    print(parts[number - 1], end="")
    if len(parts) > 1:
        print(f"\nThis is part {number} of {len(parts)}. Get each other part with `--part <n>` and the same arguments.")


def print_rules(names: list[str], part: int) -> None:
    _, problems = validate([RULES_DIR])
    shown, others, known = [], [], set()

    for path in sorted(RULES_DIR.glob("*/*.md")):
        if path.name == "README.md" or any(line.startswith(f"{path}: ") for line in problems):
            continue
        text = path.read_text(encoding="utf-8")
        fields, _ = parse_frontmatter(split_frontmatter(text.splitlines())[0] or [])
        rule_id, status = fields["id"], fields["status"]
        matches = {rule_id, rule_id[:-3]} & set(names)
        known |= matches
        if status != "retired" and (matches if names else status == "active"):
            shown.append(f"=== {rule_id}\n{text.strip()}\n\n")
        else:
            others.append(f"{rule_id} ({status})")

    header = f"Rules shown: {len(shown)}. Not shown: {', '.join(others) or 'none'}.\n"
    header += "".join(f"No valid rule or group is named {name}.\n" for name in names if name not in known)
    header += "".join(f"Config issue: {line.removeprefix(f'{RULES_DIR}/')}\n" for line in problems)
    print_part([header + "\n", *shown], part)


def find_base() -> tuple[str, str]:
    """Return the default branch and the commit where the current branch left it."""
    try:
        default = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD").strip().removeprefix("origin/")
        git("rev-parse", "--verify", "--quiet", default)
    except GitError:
        try:
            git("rev-parse", "--verify", "--quiet", "main")
            default = "main"
        except GitError:
            default = "master"
    return default, git("merge-base", "HEAD", default).strip()


def number_lines(diff: str) -> list[str]:
    """Return one block per file, with the new file's line number before each line that it holds."""
    blocks: list[list[str]] = []
    number, in_hunk = 0, False
    for line in diff.split("\n"):
        line = line[:MAX_LINE]
        if line.startswith("diff --git "):
            blocks.append([line])
            in_hunk = False
        elif match := HUNK_RE.match(line):
            blocks[-1].append(line)
            number, in_hunk = int(match["start"]), True
        elif not in_hunk:
            if blocks and line.startswith(("rename ", "deleted ", "new file", "Binary ")):
                blocks[-1].append(line)
        elif line.startswith(("+", " ")):
            blocks[-1].append(f"{number:5d} {line}")
            number += 1
        elif line.startswith("-"):
            blocks[-1].append(f"      {line}")
    return ["\n".join(block) + "\n\n" for block in blocks]


def is_generated(root: Path, name: str, named: list[str]) -> bool:
    """Say whether no rule can mean this file, because a tool wrote it. A file the user names is always reviewed."""
    if name in named:
        return False
    path = root / name
    if path.name in LOCKFILES or path.name.endswith(GENERATED_SUFFIXES):
        return True
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with path.open(encoding="utf-8") as lines:
            return any(GENERATED_RE.match(line) for line in itertools.islice(lines, MARKER_LINES))
    except (OSError, UnicodeDecodeError):
        return False


def left_out_line(names: list[str]) -> str:
    if not names:
        return ""
    more = f" and {len(names) - NAMES_SHOWN} more" if len(names) > NAMES_SHOWN else ""
    return f"Left out, lockfiles and generated code ({len(names)}): {', '.join(sorted(names)[:NAMES_SHOWN])}{more}\n"


def find_generated(root: Path, diff_args: list[str], paths: list[str]) -> tuple[list[str], list[str]]:
    """Return the changed files to leave out, and the pathspecs that keep them out of a diff."""
    fields = iter(git("diff", *diff_args, "--name-status", "-z", "--", *paths, cwd=root).split("\0"))
    skipped, excludes = [], []
    for status in fields:
        if not status:
            continue
        names = [next(fields)]
        if status[0] in "RC":
            names.append(next(fields))
        if is_generated(root, names[-1], paths):
            skipped.append(names[-1])
            excludes += [f":(top,exclude,literal){name}" for name in names]
    return skipped, excludes


def read_untracked(root: Path, name: str) -> tuple[str, int]:
    """Return a new file as a block and its number of lines. Secrets and binary files are named, not shown."""
    path = root / name
    if path.name.startswith(".env") or path.is_symlink():
        return f"untracked, not shown: {name}\n\n", 0
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return f"untracked, not text: {name}\n\n", 0
    body = "\n".join(f"{number:5d} +{line[:MAX_LINE]}" for number, line in enumerate(lines, start=1))
    return f"untracked new file: {name}\n{body}\n\n", len(lines)


def print_change(args: argparse.Namespace) -> None:
    root = Path(git("rev-parse", "--show-toplevel").strip())
    branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    if args.staged:
        target, against = ["--cached"], "the staged changes"
    elif args.range:
        target, against = [args.range], args.range
    else:
        default, base = find_base()
        target, against = [base], f"{default} (merge-base {base[:12]})"

    paths = [os.path.relpath(Path(path).resolve(), root.resolve()) for path in args.names]
    safe = ["--no-ext-diff", "--no-textconv", "--no-color"]
    skipped, excludes = find_generated(root, [*safe, *target], paths)
    specs = [*paths, *excludes]
    counts = git("diff", *safe, "--numstat", *target, "--", *specs, cwd=root).splitlines()
    blocks = number_lines(git("diff", *safe, f"-U{CONTEXT_LINES}", *target, "--", *specs, cwd=root))

    added = sum(int(line.split("\t")[0]) for line in counts if line[0] != "-")
    deleted = sum(int(line.split("\t")[1]) for line in counts if line[0] != "-")
    files = len(counts)
    if not args.staged and not args.range:
        for name in git("ls-files", "-z", "--others", "--exclude-standard", "--", *paths, cwd=root).split("\0"):
            if name and is_generated(root, name, paths):
                skipped.append(name)
            elif name:
                block, lines = read_untracked(root, name)
                blocks.append(block)
                added, files = added + lines, files + 1

    header = f"Change: {branch} vs {against}: {files} files, +{added}/-{deleted}\n"
    header += left_out_line(skipped)
    empty = "Only lockfiles and generated code changed.\n" if skipped else "The change is empty.\n"
    header += f"Repo root: {root}\n\n" if files else empty
    print_part([header, *blocks], args.part)


def count_lines(path: Path) -> int | None:
    """Return a file's number of lines, or None when an audit leaves it out."""
    if path.name.startswith(".env") or path.is_symlink():
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data:
        return None
    return data.count(b"\n") + (not data.endswith(b"\n") and bool(data))


def group_files(counts: list[tuple[str, int]]) -> list[list[tuple[str, int]]]:
    """Keep neighbours together, with at most AUDIT_PART lines a group unless one file is longer."""
    groups: list[list[tuple[str, int]]] = []
    size = 0
    for name, lines in counts:
        if not groups or size + lines > AUDIT_PART:
            groups.append([])
            size = 0
        groups[-1].append((name, lines))
        size += lines
    return groups


def print_files(args: argparse.Namespace) -> None:
    root = Path(git("rev-parse", "--show-toplevel").strip())
    paths = [os.path.relpath(Path(path).resolve(), root.resolve()) for path in args.names]
    paths = paths or (["src"] if (root / "src").is_dir() else ["."])
    counts, skipped = [], []
    for name in git("ls-files", "-z", "--", *paths, cwd=root).split("\0"):
        if name and not SKIPPED_FOLDERS & set(Path(name).parts[:-1]):
            if is_generated(root, name, paths):
                skipped.append(name)
                continue
            lines = count_lines(root / name)
            if lines is not None:
                counts.append((name, lines))

    total = sum(lines for _, lines in counts)
    header = f"Audit: {', '.join(paths)}: {len(counts)} files, {total} lines.\nRepo root: {root}\n"
    header += left_out_line(skipped)
    groups = group_files(counts)
    if total > AUDIT_LIMIT:
        header += f"Too large for one session: {len(groups)} parts, one agent each.\n"
        blocks = [
            f"\n=== Part {number} ({sum(lines for _, lines in group)} lines)\n"
            + "".join(f"{name} ({lines})\n" for name, lines in group)
            for number, group in enumerate(groups, start=1)
        ]
    else:
        blocks = ["\n", *(f"{name} ({lines})\n" for name, lines in counts)]
    print_part([header, *blocks], args.part)


def revision_range(value: str) -> str:
    if value.startswith("-") or ".." not in value:
        raise argparse.ArgumentTypeError("must look like A..B")
    return value


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="review_input.py", description="Print the rules or the change to review.")
    commands = parser.add_subparsers(dest="command", required=True)

    rules = commands.add_parser("rules", help="print the rules")
    rules.add_argument("names", nargs="*", metavar="ID-or-group")
    change = commands.add_parser("change", help="print the change")
    change.add_argument("names", nargs="*", metavar="path")
    scope = change.add_mutually_exclusive_group()
    scope.add_argument("--staged", action="store_true")
    scope.add_argument("--range", type=revision_range, metavar="A..B")
    files = commands.add_parser("files", help="list the files of an audit")
    files.add_argument("names", nargs="*", metavar="path")
    for command in (rules, change, files):
        command.add_argument("--part", type=int, default=1, metavar="N")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    if args.command == "rules":
        print_rules(args.names, args.part)
        return 0
    try:
        print_change(args) if args.command == "change" else print_files(args)
    except GitError as error:
        lost = "change to review" if args.command == "change" else "file list"
        print(f"Git failed, so there is no {lost}: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
