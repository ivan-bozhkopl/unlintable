import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins" / "unlintable" / "scripts"
sys.dont_write_bytecode = True  # keep __pycache__ out of the plugin folder
sys.path.insert(0, str(SCRIPTS))

import validate_rules  # noqa: E402

# One valid rule file. Tests start from it and change only what they are about.
VALID_SECTIONS = ("Rule", "Why", "Violation", "Not a violation", "Examples")
VALID_FIELDS = {
    "id": "RES001",
    "title": "A title",
    "source": "ADR 1",
    "severity": "medium",
    "applies_when": "Python code calls HTTP.",
    "status": "draft",
}
VALID_FILE_NAME = "RES001-a-rule.md"
VALID_GROUP_NAME = "RES-resilience"

NO_FRONTMATTER_MESSAGE = "must start with a `---` frontmatter block closed by `---`"


FILE_NAME_MESSAGE = "file name must be `<ID>-<short-slug>.md`, e.g. `RES001-external-call-timeout.md`"
GROUP_NAME_MESSAGE = "group folder must be `<PREFIX>-<topic>`, e.g. `RES-resilience`"
NOT_A_FIELD_MESSAGE = "not `key: value` or `key: >` (comments and lists are not allowed)"


def build_rule_text(fields=None, sections=VALID_SECTIONS, extra=""):
    """Build a valid rule file. Override a field, or pass None as its value to drop it."""
    merged = {**VALID_FIELDS, **(fields or {})}
    head = "".join(f"{key}: {value}\n" for key, value in merged.items() if value is not None)
    body = "".join(f"\n## {name}\n\ntext\n" for name in sections)
    return f"---\n{head}---\n{body}{extra}"


class ValidatorTest(unittest.TestCase):
    """Base class with no tests, only helpers to write rule files and run the validator."""

    def write_rules_folder(self, files):
        """Write {relative path: text or bytes} into a temporary rules folder."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for relative, content in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return root

    def validate_rule_text(self, text, file_name=VALID_FILE_NAME, group_name=VALID_GROUP_NAME):
        """Validate one rule file and return its problem messages, without the path prefix."""
        root = self.write_rules_folder({f"{group_name}/{file_name}": text})
        _, problems = validate_rules.validate([root])
        return [problem.split(": ", 1)[1] for problem in problems]

    def run_script(self, *args, env=None):
        command = [sys.executable, "-B", str(SCRIPTS / "validate_rules.py"), *args]
        return subprocess.run(command, capture_output=True, text=True, env=env)


class RuleFileTests(ValidatorTest):
    """The name and contents of one rule file, checked through validate()."""

    def test_valid_rule_has_no_problems(self):
        # Given
        text = build_rule_text()

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_folded_field_value_is_accepted(self):
        # Given
        text = build_rule_text({"applies_when": ">\n  Python code\n  calls HTTP."})

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_file_name_without_an_id_is_reported(self):
        # Given
        text = build_rule_text()

        # When
        messages = self.validate_rule_text(text, file_name="rule.md")

        # Then
        self.assertEqual(
            messages,
            ["file name must be `<ID>-<short-slug>.md`, e.g. `RES001-external-call-timeout.md`"],
        )

    def test_file_that_is_not_utf8_is_reported_as_unreadable(self):
        # Given
        content = b"\xff\xfe\x00"

        # When
        [message] = self.validate_rule_text(content)

        # Then
        self.assertTrue(message.startswith("cannot read ("), message)

    def test_comment_and_duplicate_field_are_reported_with_line_numbers(self):
        # Given
        text = build_rule_text().replace("title: A title\n", "title: A title\n# note\ntitle: Again\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(
            messages,
            [
                "line 4: not `key: value` or `key: >` (comments and lists are not allowed)",
                "line 5: duplicate field `title`",
            ],
        )

    def test_missing_unknown_and_disallowed_fields_are_all_reported(self):
        # Given
        text = build_rule_text({"source": None, "owner": "me", "severity": "urgent"})

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(
            messages,
            [
                "missing or empty field `source`",
                "unknown field `owner`",
                "`severity` must be one of high, low, medium; got `urgent`",
            ],
        )

    def test_malformed_id_is_reported(self):
        # Given
        text = build_rule_text({"id": "res1"})

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(
            messages,
            [
                "id `res1` must be `<PREFIX><3 digits>`, e.g. `RES001`",
                "id `res1` does not match the file name",
            ],
        )

    def test_id_with_another_group_prefix_is_reported(self):
        for rule_id in ("SEC001", "ARCH001"):
            with self.subTest(rule_id):
                # Given
                text = build_rule_text({"id": rule_id})

                # When
                messages = self.validate_rule_text(text, file_name=f"{rule_id}-a.md")

                # Then
                self.assertEqual(messages, [f"id `{rule_id}` does not match its group prefix `RES`"])

    def test_missing_sections_are_reported(self):
        # Given
        text = build_rule_text(sections=("Rule",))

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(
            messages,
            ["sections must be exactly Rule, Why, Violation, Not a violation, Examples in this order; found Rule"],
        )

    def test_empty_section_is_reported(self):
        for content in ("", "   "):
            with self.subTest(content):
                # Given
                text = build_rule_text().replace("## Why\n\ntext\n", f"## Why\n{content}\n")

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, ["section `Why` is empty"])

    def test_heading_inside_a_code_block_is_not_a_section(self):
        # Given
        text = build_rule_text(extra="\n```python\n## a comment\n```\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_every_allowed_status_and_severity_is_accepted(self):
        for fields in ({"status": "active"}, {"severity": "high"}, {"severity": "low"}):
            with self.subTest(fields):
                # Given
                text = build_rule_text(fields)

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, [])

    def test_unknown_status_is_reported(self):
        # Given
        text = build_rule_text({"status": "superseded"})

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, ["`status` must be one of active, draft, retired; got `superseded`"])

    def test_each_missing_or_empty_field_is_reported(self):
        for key in VALID_FIELDS:
            for value in (None, "", ">"):
                with self.subTest(key=key, value=value):
                    # Given
                    text = build_rule_text({key: value})

                    # When
                    messages = self.validate_rule_text(text)

                    # Then
                    self.assertEqual(messages, [f"missing or empty field `{key}`"])

    def test_field_with_nothing_after_the_colon_is_reported_as_empty(self):
        # Given
        text = build_rule_text().replace("title: A title\n", "title:\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, ["missing or empty field `title`"])

    def test_line_that_is_not_a_field_is_reported(self):
        for line in ("title:x", "Title: x", "my key: x", ": x", "- item", "  indented"):
            with self.subTest(line):
                # Given
                text = build_rule_text().replace("source:", f"{line}\nsource:")

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, [f"line 4: {NOT_A_FIELD_MESSAGE}"])

    def test_blank_line_in_frontmatter_is_skipped(self):
        # Given a blank line, then a mistake that must still be found
        text = build_rule_text().replace("source:", "\n  \n# note\nsource:")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [f"line 6: {NOT_A_FIELD_MESSAGE}"])

    def test_blank_line_ends_a_folded_value(self):
        for blank in ("", "   "):
            with self.subTest(blank):
                # Given
                text = build_rule_text({"applies_when": f">\n  Python code\n{blank}\n  calls HTTP."})

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, [f"line 9: {NOT_A_FIELD_MESSAGE}"])

    def test_frontmatter_that_is_missing_unclosed_or_not_first_is_reported(self):
        cases = {
            "empty file": "",
            "missing": "## Rule\n",
            "unclosed": "---\nid: RES001\n",
            "not first": "intro\n" + build_rule_text(),
        }
        for case, text in cases.items():
            with self.subTest(case):
                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, [NO_FRONTMATTER_MESSAGE])

    def test_no_sections_are_reported_as_none(self):
        # Given
        text = build_rule_text(sections=())

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(
            messages,
            ["sections must be exactly Rule, Why, Violation, Not a violation, Examples in this order; found none"],
        )

    def test_text_right_under_a_heading_with_extra_spaces_is_accepted(self):
        # Given
        text = build_rule_text().replace("## Why\n\ntext\n\n", "##  Why \ntext\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_horizontal_rule_in_the_body_is_accepted(self):
        # Given
        text = build_rule_text(extra="\n---\n\nmore text\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_value_that_starts_with_a_digit_is_accepted(self):
        # Given
        text = build_rule_text({"title": "3 retries at most"})

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_id_that_differs_from_the_file_name_is_reported(self):
        for rule_id in ("RES000", "RES002"):
            with self.subTest(rule_id):
                # Given
                text = build_rule_text({"id": rule_id})

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, [f"id `{rule_id}` does not match the file name"])

    def test_section_heading_may_be_indented_or_use_a_tab(self):
        for heading in (" ## Why", "   ## Why", "##\tWhy"):
            with self.subTest(heading):
                # Given
                text = build_rule_text().replace("## Why", heading)

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, [])

    def test_extra_heading_that_is_indented_or_uses_a_tab_is_reported(self):
        for heading in (" ## Extra", "   ## Extra", "##\tExtra"):
            with self.subTest(heading):
                # Given
                text = build_rule_text(extra=f"\n{heading}\n\ntext\n")

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(
                    messages,
                    [
                        "sections must be exactly Rule, Why, Violation, Not a violation, Examples in this order; "
                        "found Rule, Why, Violation, Not a violation, Examples, Extra"
                    ],
                )

    def test_heading_without_a_name_is_reported(self):
        # Given
        text = build_rule_text(extra="\n## \n\ntext\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(
            messages,
            [
                "sections must be exactly Rule, Why, Violation, Not a violation, Examples in this order; "
                "found Rule, Why, Violation, Not a violation, Examples, "
            ],
        )

    def test_line_that_only_looks_like_a_section_heading_is_ignored(self):
        for line in ("    ## Code", "\t## Code", "##NoSpace", "### Deeper", "text ## Middle"):
            with self.subTest(line):
                # Given
                text = build_rule_text(extra=f"\n{line}\n")

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, [])


class FolderTests(ValidatorTest):
    """The rules folder as a whole: stray entries, duplicate IDs and a missing folder."""

    def test_stray_entries_are_reported_in_path_order(self):
        # Given
        root = self.write_rules_folder(
            {
                "README.md": "",
                ".hidden": "",
                "notes.txt": "",
                "bad/README.md": "",
                "RES-resilience/draft.txt": "",
                f"RES-resilience/{VALID_FILE_NAME}": build_rule_text(),
            }
        )

        # When
        count, problems = validate_rules.validate([root])

        # Then
        self.assertEqual(count, 1)
        self.assertEqual(
            problems,
            [
                f"{root / 'RES-resilience' / 'draft.txt'}: only rule files (.md) belong in a group folder",
                f"{root / 'bad'}: group folder must be `<PREFIX>-<topic>`, e.g. `RES-resilience`",
                f"{root / 'notes.txt'}: only group folders and README.md belong in the rules folder",
            ],
        )

    def test_id_used_in_two_groups_is_reported(self):
        # Given
        root = self.write_rules_folder(
            {"RES-a/RES001-a.md": build_rule_text(), "RES-b/RES001-b.md": build_rule_text()}
        )

        # When
        _, problems = validate_rules.validate([root])

        # Then
        self.assertEqual(
            problems,
            [f"{root / 'RES-b' / 'RES001-b.md'}: id `RES001` is already used by {root / 'RES-a' / 'RES001-a.md'}"],
        )

    def test_missing_rules_folder_is_reported(self):
        # Given
        missing = self.write_rules_folder({}) / "missing"

        # When
        result = validate_rules.validate([missing])

        # Then
        self.assertEqual(result, (0, [f"{missing}: not a directory"]))

    def test_group_names_that_fit_the_format_are_accepted(self):
        for prefix, group_name in (("AB", "AB-a"), ("ABCDE", "ABCDE-a1-b2-c3"), ("RES", "RES-ab-cd")):
            with self.subTest(group_name):
                # Given
                text = build_rule_text({"id": f"{prefix}001"})

                # When
                messages = self.validate_rule_text(text, f"{prefix}001-a.md", group_name)

                # Then
                self.assertEqual(messages, [])

    def test_group_names_that_break_the_format_are_reported(self):
        prefixes = ("R-a", "ABCDEF-a", "Res-a", "R1S-a")
        topics = ("RES", "RES-", "RES-Ab", "RES-a-B", "RES-a--b", "RES-a-", "RES-a_b")
        for group_name in prefixes + topics:
            with self.subTest(group_name):
                # Given
                text = build_rule_text()

                # When
                messages = self.validate_rule_text(text, group_name=group_name)

                # Then
                self.assertEqual(messages, [GROUP_NAME_MESSAGE])

    def test_readme_and_hidden_files_in_a_group_are_skipped(self):
        # Given
        root = self.write_rules_folder(
            {"RES-a/.hidden": "", "RES-a/README.md": "", "RES-a/RES001-a.md": build_rule_text()}
        )

        # When
        result = validate_rules.validate([root])

        # Then
        self.assertEqual(result, (1, []))

    def test_folder_inside_a_group_is_reported(self):
        # Given
        root = self.write_rules_folder({"RES-a/nested.md/file.txt": ""})

        # When
        result = validate_rules.validate([root])

        # Then
        nested = root / "RES-a" / "nested.md"
        self.assertEqual(result, (0, [f"{nested}: only rule files (.md) belong in a group folder"]))

    def test_files_without_an_id_do_not_stop_the_check_or_count_as_duplicates(self):
        # Given
        no_id = build_rule_text({"id": None})
        root = self.write_rules_folder(
            {"RES-a/RES001-a.md": no_id, "RES-a/RES002-b.md": no_id, "RES-a/RES003-c.md": build_rule_text()}
        )

        # When
        count, problems = validate_rules.validate([root])

        # Then
        group = root / "RES-a"
        self.assertEqual(count, 3)
        self.assertEqual(
            problems,
            [
                f"{group / 'RES001-a.md'}: missing or empty field `id`",
                f"{group / 'RES002-b.md'}: missing or empty field `id`",
                f"{group / 'RES003-c.md'}: id `RES001` does not match the file name",
            ],
        )

    def test_id_used_in_two_rules_folders_is_reported(self):
        # Given
        first = self.write_rules_folder({"RES-a/RES001-a.md": build_rule_text()})
        second = self.write_rules_folder({"RES-a/RES001-a.md": build_rule_text()})

        # When
        result = validate_rules.validate([first, second])

        # Then
        path = Path("RES-a") / "RES001-a.md"
        self.assertEqual(result, (2, [f"{second / path}: id `RES001` is already used by {first / path}"]))

    def test_rule_file_that_cannot_be_opened_is_reported(self):
        # Given a link to a file that does not exist
        root = self.write_rules_folder({"RES-a/README.md": ""})
        link = root / "RES-a" / "RES001-a.md"
        link.symlink_to(root / "missing.md")

        # When
        count, [problem] = validate_rules.validate([root])

        # Then
        self.assertEqual(count, 1)
        self.assertRegex(problem, r"RES001-a\.md: cannot read \(\[Errno .*'\)$")

    def test_folder_that_cannot_be_listed_is_reported(self):
        # Given
        root = self.write_rules_folder({"RES-a/RES001-a.md": build_rule_text()})
        real_iterdir = Path.iterdir

        for blocked in (root, root / "RES-a"):
            def iterdir(path, blocked=blocked):
                if path == blocked:
                    raise PermissionError("denied")
                return real_iterdir(path)

            with self.subTest(blocked.name), mock.patch.object(Path, "iterdir", iterdir):
                # When
                result = validate_rules.validate([root])

                # Then
                self.assertEqual(result, (0, [f"{blocked}: cannot read (denied)"]))

    def test_stray_files_that_sort_before_the_readme_are_reported(self):
        # Given
        root = self.write_rules_folder({"A.txt": "", "RES-a/A.json": ""})

        # When
        _, problems = validate_rules.validate([root])

        # Then
        self.assertEqual(
            problems,
            [
                f"{root / 'A.txt'}: only group folders and README.md belong in the rules folder",
                f"{root / 'RES-a' / 'A.json'}: only rule files (.md) belong in a group folder",
            ],
        )


class CommandLineTests(ValidatorTest):
    """Exit codes and output of the script, run as a separate process."""

    def test_valid_folder_exits_0_with_a_summary(self):
        # Given
        root = self.write_rules_folder({f"{VALID_GROUP_NAME}/{VALID_FILE_NAME}": build_rule_text()})

        # When
        result = self.run_script(str(root))

        # Then
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "validate_rules: 1 rule file(s), 0 problem(s)\n")

    def test_folder_with_problems_exits_1(self):
        # Given
        root = self.write_rules_folder({"notes.txt": ""})

        # When
        result = self.run_script(str(root))

        # Then
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stdout.endswith("validate_rules: 0 rule file(s), 1 problem(s)\n"))

    def test_no_arguments_exits_2_with_usage(self):
        # When
        result = self.run_script()

        # Then
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: validate_rules.py", result.stderr)
        self.assertIn("the following arguments are required: rules-dir", result.stderr)

    def test_every_problem_is_printed_before_the_summary(self):
        # Given two folders, each with a problem
        first = self.write_rules_folder({"a.txt": "", "b.txt": ""})
        second = self.write_rules_folder({"c.txt": ""})

        # When
        result = self.run_script(str(first), str(second))

        # Then
        message = "only group folders and README.md belong in the rules folder"
        self.assertEqual(
            result.stdout.splitlines(),
            [
                f"{first / 'a.txt'}: {message}",
                f"{first / 'b.txt'}: {message}",
                f"{second / 'c.txt'}: {message}",
                "validate_rules: 0 rule file(s), 3 problem(s)",
            ],
        )

    def test_rule_is_read_as_utf8_whatever_the_system_encoding(self):
        # Given
        text = build_rule_text({"title": "Caf\u00e9"})
        root = self.write_rules_folder({f"{VALID_GROUP_NAME}/{VALID_FILE_NAME}": text})
        env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}

        # When
        result = self.run_script(str(root), env=env)

        # Then
        self.assertEqual(result.returncode, 0, result.stdout)


class CodeBlockTests(ValidatorTest):
    """How code fences open and close, so headings inside them are not read as sections."""

    # A section after the code block is reported only if the block really ended.
    EXTRA_SECTION = "\n## Extra\n\ntext\n"
    EXTRA_SECTION_MESSAGES = [
        "sections must be exactly Rule, Why, Violation, Not a violation, Examples in this order; "
        "found Rule, Why, Violation, Not a violation, Examples, Extra"
    ]

    def test_other_marker_does_not_close_a_block(self):
        # Given
        text = build_rule_text(extra="\n~~~\n```\n~~~\n" + self.EXTRA_SECTION)

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, self.EXTRA_SECTION_MESSAGES)

    def test_shorter_marker_does_not_close_a_block(self):
        # Given
        text = build_rule_text(extra="\n````md\n```\n## Inner\n```\n````\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_marker_followed_by_text_does_not_close_a_block(self):
        # Given
        text = build_rule_text(extra="\n```\n```python\n## Inner\n```\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_inline_backticks_do_not_open_a_block(self):
        # Given
        text = build_rule_text(extra="\n```x``` is inline\n" + self.EXTRA_SECTION)

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, self.EXTRA_SECTION_MESSAGES)

    def test_unclosed_block_is_reported_with_its_line(self):
        # Given
        text = build_rule_text(extra="\n```\n" + self.EXTRA_SECTION)
        opening_line = text.splitlines().index("```") + 1

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [f"code block opened on line {opening_line} is never closed"])

    def test_two_markers_do_not_open_a_block(self):
        for marker in ("``", "~~"):
            with self.subTest(marker):
                # Given
                text = build_rule_text(extra=f"\n{marker}\n" + self.EXTRA_SECTION)

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, self.EXTRA_SECTION_MESSAGES)

    def test_backtick_after_a_tilde_marker_still_opens_a_block(self):
        # Given
        text = build_rule_text(extra="\n~~~ `x`\n## Inner\n~~~\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_unclosed_block_line_counts_a_folded_value(self):
        # Given frontmatter one line longer than usual
        text = build_rule_text({"applies_when": ">\n  Python code calls HTTP."}, extra="\n```\n")
        opening_line = text.splitlines().index("```") + 1

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [f"code block opened on line {opening_line} is never closed"])

    def test_marker_indented_like_code_does_not_open_a_block(self):
        for indent in ("    ", "\t"):
            with self.subTest(indent):
                # Given
                text = build_rule_text(extra=f"\n{indent}```\n" + self.EXTRA_SECTION)

                # When
                messages = self.validate_rule_text(text)

                # Then
                self.assertEqual(messages, self.EXTRA_SECTION_MESSAGES)

    def test_marker_indented_like_code_does_not_close_a_block(self):
        # Given
        text = build_rule_text(extra="\n```\n    ```\n## Inner\n```\n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])

    def test_marker_indented_by_three_spaces_opens_and_closes_a_block(self):
        # Given
        text = build_rule_text(extra="\n   ```\n## Inner\n   ```  \n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [])


class FunctionTests(unittest.TestCase):
    """Single functions called directly, without the helpers of ValidatorTest."""

    def test_split_frontmatter_separates_block_from_body(self):
        # Given
        lines = ["---", "id: X", "---", "body"]

        # When
        result = validate_rules.split_frontmatter(lines)

        # Then
        self.assertEqual(result, (["id: X"], ["body"], []))

    def test_split_frontmatter_reports_a_missing_block(self):
        # Given
        lines = ["body"]

        # When
        result = validate_rules.split_frontmatter(lines)

        # Then
        self.assertEqual(result, (None, [], [NO_FRONTMATTER_MESSAGE]))

    def test_list_dir_reports_a_folder_it_cannot_read(self):
        # Given
        missing = SCRIPTS / "missing"

        # When
        entries, [problem] = validate_rules.list_dir(missing)

        # Then
        self.assertEqual(entries, [])
        self.assertTrue(problem.startswith(f"{missing}: cannot read ("), problem)

    def test_check_fields_accepts_valid_fields(self):
        # Given
        fields = VALID_FIELDS

        # When
        problems = validate_rules.check_fields(fields)

        # Then
        self.assertEqual(problems, [])

    def test_check_rule_id_accepts_a_matching_id(self):
        # Given
        rule_id = "RES001"

        # When
        problems = validate_rules.check_rule_id(rule_id, VALID_FILE_NAME, "RES")

        # Then
        self.assertEqual(problems, [])

    def test_check_rule_id_ignores_a_missing_id(self):
        # Given a missing id, which check_fields reports instead
        rule_id = None

        # When
        problems = validate_rules.check_rule_id(rule_id, VALID_FILE_NAME, "RES")

        # Then
        self.assertEqual(problems, [])

    def test_parse_frontmatter_trims_values_and_joins_folded_lines(self):
        # Given
        lines = ["title:  A title ", "applies_when: >", "  Python code  ", "\tcalls HTTP."]

        # When
        result = validate_rules.parse_frontmatter(lines)

        # Then
        self.assertEqual(result, ({"title": "A title", "applies_when": "Python code calls HTTP."}, []))

    def test_check_file_name_accepts_every_form_the_format_allows(self):
        for file_name in ("AB001-a.md", "ABCDE001-a1-b2-c3.md", "RES001-ab-cd.md"):
            with self.subTest(file_name):
                # When
                problems = validate_rules.check_file_name(file_name)

                # Then
                self.assertEqual(problems, [])

    def test_check_file_name_rejects_names_that_break_the_format(self):
        full_width_digits = "\uff10\uff10\uff11"
        prefixes = ("rule.md", "R001-a.md", "ABCDEF001-a.md", "res001-a.md", "Res001-a.md", "R-S001-a.md")
        numbers = ("RES01-a.md", "RES0001-a.md", "RES01x-a.md", f"RES{full_width_digits}-a.md")
        slugs = ("RES001.md", "RES001-.md", "RES001-Ab.md", "RES001-a-B.md", "RES001-a--b.md", "RES001-a_b.md")
        endings = ("RES001-a.mdx", "RES001-a_md")
        for file_name in prefixes + numbers + slugs + endings:
            with self.subTest(file_name):
                # When
                problems = validate_rules.check_file_name(file_name)

                # Then
                self.assertEqual(problems, [FILE_NAME_MESSAGE])

    def test_check_rule_id_accepts_prefixes_of_two_to_five_letters(self):
        for rule_id in ("AB001", "ABCDE999"):
            with self.subTest(rule_id):
                # Given
                file_name = f"{rule_id}-a.md"

                # When
                problems = validate_rules.check_rule_id(rule_id, file_name, None)

                # Then
                self.assertEqual(problems, [])

    def test_check_rule_id_rejects_ids_that_break_the_format(self):
        full_width_digits = "\uff10\uff10\uff11"
        prefixes = ("R001", "ABCDEF001", "Res001", "R-S001")
        numbers = ("RES01", "RES0001", "RES01x", "RES001x", f"RES{full_width_digits}")
        for rule_id in prefixes + numbers:
            with self.subTest(rule_id):
                # Given
                file_name = "rule.md"  # not a valid name, so the ID is not compared with it

                # When
                problems = validate_rules.check_rule_id(rule_id, file_name, None)

                # Then
                self.assertEqual(problems, [f"id `{rule_id}` must be `<PREFIX><3 digits>`, e.g. `RES001`"])


class ArgumentTests(ValidatorTest):
    """Command-line options: --help and unknown options."""

    def test_help_option_describes_the_arguments(self):
        # Given
        option = "--help"

        # When
        result = self.run_script(option)

        # Then
        self.assertEqual(result.returncode, 0)
        self.assertIn("rules-dir", result.stdout)

    def test_unknown_option_exits_2(self):
        # Given
        option = "--nope"

        # When
        result = self.run_script(option, ".")

        # Then
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments: --nope", result.stderr)


class FrontmatterMessageTests(ValidatorTest):
    """Specific messages for easy-to-miss mistakes: a byte-order mark or a space after `---`."""

    def test_byte_order_mark_is_reported(self):
        # Given
        text = "\ufeff" + build_rule_text()

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, ["starts with a byte-order mark; save it as UTF-8 without one"])

    def test_space_after_opening_dashes_is_reported(self):
        # Given
        text = build_rule_text().replace("---\n", "--- \n", 1)

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, ["line 1: `---` must have nothing after it"])

    def test_space_after_closing_dashes_is_reported(self):
        # Given
        text = build_rule_text().replace("status: draft\n---\n", "status: draft\n--- \n")

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, ["line 8: `---` must have nothing after it"])
