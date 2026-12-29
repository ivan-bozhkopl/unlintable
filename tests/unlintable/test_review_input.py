import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins" / "unlintable" / "scripts"
RULE = """---
id: {rule_id}
title: A title
source: The team
severity: medium
applies_when: >
  Code does something.
status: {status}
---

## Rule

Text of {rule_id}.

## Why

A reason.

## Violation

- One.

## Not a violation

- Another.

## Examples

None.
"""


class ReviewInputCase(unittest.TestCase):
    """Runs a copy of the script, because it reads the rules folder next to its own folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        for name in ("review_input.py", "validate_rules.py"):
            self.write(f"plugin/scripts/{name}", (SCRIPTS / name).read_text(encoding="utf-8"))
        (self.root / "plugin/rules").mkdir()

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def add_rule(self, rule_id: str, status: str = "active", text: str = RULE) -> None:
        self.write(f"plugin/rules/{rule_id[:-3]}-topic/{rule_id}-slug.md", text.format(rule_id=rule_id, status=status))

    def git(self, *args: str) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", *identity, *args], cwd=self.repo, check=True, capture_output=True, text=True).stdout

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def start_branch(self) -> None:
        self.git("init", "-q", "-b", "main")
        self.write("repo/old.py", "".join(f"line {number}\n" for number in range(1, 61)))
        self.commit("base")
        self.git("switch", "-q", "-c", "feat/x")

    def run_script(self, *args: str) -> str:
        script = str(self.root / "plugin/scripts/review_input.py")
        environment = {**os.environ, "GIT_CEILING_DIRECTORIES": str(self.root)}
        done = subprocess.run(
            [sys.executable, script, *args], cwd=self.repo, env=environment, capture_output=True, text=True
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout


class RulesTests(ReviewInputCase):
    def test_prints_active_rules_and_lists_the_others(self):
        # Given
        self.add_rule("ABC001")
        self.add_rule("ABC002", status="draft")
        self.add_rule("ABC003", status="retired")

        # When
        output = self.run_script("rules")

        # Then
        self.assertIn("Text of ABC001.", output)
        self.assertNotIn("Text of ABC002.", output)
        self.assertIn("Not shown: ABC002 (draft), ABC003 (retired).", output)

    def test_named_rules_and_groups_include_drafts_but_never_retired_rules(self):
        # Given
        self.add_rule("ABC001")
        self.add_rule("ABC002", status="draft")
        self.add_rule("ABC003", status="retired")
        self.add_rule("XYZ001")

        # When
        output = self.run_script("rules", "ABC")

        # Then
        self.assertIn("Text of ABC001.", output)
        self.assertIn("Text of ABC002.", output)
        self.assertNotIn("Text of ABC003.", output)
        self.assertNotIn("Text of XYZ001.", output)

    def test_reports_an_unknown_name(self):
        # Given
        self.add_rule("ABC001")

        # When
        output = self.run_script("rules", "ABC009")

        # Then
        self.assertIn("No valid rule or group is named ABC009.", output)

    def test_names_an_invalid_rule_file_instead_of_showing_it(self):
        # Given
        self.add_rule("ABC001", text=RULE.replace("source: The team\n", ""))

        # When
        output = self.run_script("rules")

        # Then
        self.assertIn("Config issue: ABC-topic/ABC001-slug.md: missing or empty field `source`", output)
        self.assertNotIn("Text of ABC001.", output)

    def test_every_rule_is_in_exactly_one_part(self):
        # Given: more text than fits in one part
        for number in range(1, 31):
            self.add_rule(f"ABC{number:03d}", text=RULE + "Padding.\n" * 200)

        # When
        parts = [self.run_script("rules", "--part", str(number)) for number in (1, 2, 3)]

        # Then
        self.assertIn("This is part 1 of 3.", parts[0])
        for number in range(1, 31):
            self.assertEqual("".join(parts).count(f"Text of ABC{number:03d}."), 1)
        self.assertLess(max(map(len, parts)), 30_000)


class ChangeTests(ReviewInputCase):
    def test_numbers_lines_as_in_the_new_file(self):
        # Given
        self.start_branch()
        lines = (self.repo / "old.py").read_text(encoding="utf-8").splitlines()
        self.write("repo/old.py", "\n".join(["new first", *lines[:39], "changed 40", *lines[40:]]) + "\n")
        self.commit("edit")

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("    1 +new first\n", output)
        self.assertIn("      -line 40\n", output)
        self.assertIn("   41 +changed 40\n", output)
        self.assertIn("   42  line 41\n", output)

    def test_includes_committed_uncommitted_and_untracked_work(self):
        # Given
        self.start_branch()
        self.write("repo/committed.py", "a = 1\n")
        self.commit("add")
        self.write("repo/old.py", "edited\n")
        self.write("repo/untracked.py", "b = 2\nc = 3\n")

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("Change: feat/x vs main", output)
        self.assertIn("3 files, +4/-60", output)
        self.assertIn("    1 +a = 1", output)
        self.assertIn("    1 +edited", output)
        self.assertIn("    2 +c = 3", output)

    def test_leaves_out_what_main_gained_after_the_branch_started(self):
        # Given
        self.start_branch()
        self.write("repo/mine.py", "a = 1\n")
        self.commit("mine")
        self.git("switch", "-q", "main")
        self.write("repo/theirs.py", "b = 2\n")
        self.commit("theirs")
        self.git("switch", "-q", "feat/x")

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("mine.py", output)
        self.assertNotIn("theirs.py", output)

    def test_never_shows_an_untracked_env_file(self):
        # Given
        self.start_branch()
        self.write("repo/.env.local", "TOKEN=secret-value\n")

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("untracked, not shown: .env.local", output)
        self.assertNotIn("secret-value", output)

    def test_narrows_to_paths_relative_to_the_current_folder(self):
        # Given
        self.start_branch()
        self.write("repo/src/a.py", "a = 1\n")
        self.write("repo/other/b.py", "b = 2\n")
        self.commit("add")

        # When
        output = self.run_script("change", "src")

        # Then
        self.assertIn("a.py", output)
        self.assertNotIn("b.py", output)

    def test_staged_shows_only_staged_work(self):
        # Given
        self.start_branch()
        self.write("repo/staged.py", "a = 1\n")
        self.git("add", "staged.py")
        self.write("repo/loose.py", "b = 2\n")

        # When
        output = self.run_script("change", "--staged")

        # Then
        self.assertIn("staged.py", output)
        self.assertNotIn("loose.py", output)

    def test_says_when_the_change_is_empty(self):
        # Given
        self.start_branch()

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("The change is empty.", output)

    def test_a_long_change_loses_no_line_between_parts(self):
        # Given: one file longer than a part
        self.start_branch()
        self.write("repo/long.py", "".join(f"value_{number} = {number}\n" for number in range(2_000)))
        self.commit("add")

        # When
        first = self.run_script("change")
        total = int(first.rsplit(" of ", 1)[1].split(".")[0])
        text = first + "".join(self.run_script("change", "--part", str(number)) for number in range(2, total + 1))

        # Then
        for number in range(2_000):
            self.assertEqual(text.count(f"+value_{number} = "), 1)

    def test_git_failure_is_reported_without_failing(self):
        # When: the folder is not a git repo
        output = self.run_script("change")

        # Then
        self.assertIn("Git failed, so there is no change to review:", output)

    def test_changes_nothing_in_the_repo_or_the_plugin(self):
        # Given
        self.start_branch()
        self.add_rule("ABC001")
        self.write("repo/old.py", "edited\n")
        before = {path: path.stat().st_mtime_ns for path in self.root.rglob("*")}

        # When
        self.run_script("change")
        self.run_script("rules")

        # Then
        self.assertEqual({path: path.stat().st_mtime_ns for path in self.root.rglob("*")}, before)


class FilesTests(ReviewInputCase):
    def test_lists_tracked_source_files_with_their_lines(self):
        # Given
        self.start_branch()
        self.write("repo/src/a.py", "a = 1\nb = 2\n")
        self.write("repo/src/vendor/lib.py", "c = 3\n")
        self.commit("add")
        self.write("repo/src/untracked.py", "d = 4\n")

        # When
        output = self.run_script("files")

        # Then
        self.assertIn("Audit: src: 1 files, 2 lines.", output)
        self.assertIn("src/a.py (2)", output)
        self.assertNotIn("lib.py", output)
        self.assertNotIn("untracked.py", output)
        self.assertNotIn("Part 1", output)

    def test_splits_a_large_audit_into_parts_of_whole_files(self):
        # Given: more lines than one session audits
        self.start_branch()
        for number in range(6):
            self.write(f"repo/src/m{number}.py", "x = 1\n" * 2_000)
        self.commit("add")

        # When
        output = self.run_script("files", "src")

        # Then
        self.assertIn("Too large for one session: 3 parts, one agent each.", output)
        self.assertEqual(output.count("(4000 lines)"), 3)
        for number in range(6):
            self.assertEqual(output.count(f"src/m{number}.py"), 1)

    def test_gives_a_file_longer_than_a_part_its_own_part(self):
        # Given
        self.start_branch()
        self.write("repo/src/a.py", "x = 1\n")
        self.write("repo/src/b.py", "x = 1\n" * 12_000)
        self.commit("add")

        # When
        output = self.run_script("files")

        # Then
        self.assertIn("2 parts", output)
        self.assertIn("(12000 lines)\nsrc/b.py (12000)", output)

    def test_git_failure_is_reported_without_failing(self):
        # When: the folder is not a git repo
        output = self.run_script("files")

        # Then
        self.assertIn("Git failed, so there is no file list:", output)



class GeneratedFilesTests(ReviewInputCase):
    def test_leaves_lockfiles_and_generated_code_out_of_the_change(self):
        # Given
        self.start_branch()
        self.write("repo/app.py", "real_work()\n")
        self.write("repo/web/package-lock.json", '{"locked": true}\n')
        self.write("repo/web/app.min.js", "minified()\n")
        self.write("repo/api_pb2.py", "stubs()\n")
        self.write("repo/client.go", "// Code generated by tool. DO NOT EDIT.\nfunc generated() {}\n")
        self.write("repo/schema.ts", "/**\n * @generated\n */\nexport const made = 1\n")
        self.commit("add")
        self.write("repo/yarn.lock", "untracked-lock\n")

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("real_work()", output)
        for hidden in ("locked", "minified()", "stubs()", "generated()", "made = 1", "untracked-lock"):
            self.assertNotIn(hidden, output)
        self.assertIn(": 1 files, +1/-0", output)
        self.assertIn(
            "Left out, lockfiles and generated code (6): api_pb2.py, client.go, schema.ts, "
            "web/app.min.js, web/package-lock.json, yarn.lock",
            output,
        )

    def test_keeps_hand_written_files_that_only_mention_editing(self):
        # Given
        self.start_branch()
        self.write("repo/app.py", "# Do not edit the order of these.\nSTEPS = (1, 2)\n")
        self.commit("add")

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("STEPS = (1, 2)", output)
        self.assertNotIn("Left out", output)

    def test_shows_a_generated_file_the_user_names(self):
        # Given
        self.start_branch()
        self.write("repo/api_pb2.py", "stubs()\n")
        self.commit("add")

        # When
        output = self.run_script("change", "api_pb2.py")

        # Then
        self.assertIn("stubs()", output)

    def test_says_when_only_left_out_files_changed(self):
        # Given
        self.start_branch()
        self.write("repo/poetry.lock", "locked\n")
        self.commit("add")

        # When
        output = self.run_script("change")

        # Then
        self.assertIn("Only lockfiles and generated code changed.", output)
        self.assertNotIn("locked\n", output)

    def test_leaves_lockfiles_and_generated_code_out_of_an_audit(self):
        # Given
        self.start_branch()
        self.write("repo/src/app.py", "x = 1\n")
        self.write("repo/src/uv.lock", "locked\n")
        self.write("repo/src/api_pb2.py", "stubs()\n")
        self.commit("add")

        # When
        output = self.run_script("files")

        # Then
        self.assertIn("1 files, 1 lines.", output)
        self.assertIn("Left out, lockfiles and generated code (2): src/api_pb2.py, src/uv.lock", output)
