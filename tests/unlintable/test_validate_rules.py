import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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

    def run_script(self, *args):
        command = [sys.executable, "-B", str(SCRIPTS / "validate_rules.py"), *args]
        return subprocess.run(command, capture_output=True, text=True)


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

    def test_missing_frontmatter_is_reported(self):
        # Given
        text = "## Rule\n"

        # When
        messages = self.validate_rule_text(text)

        # Then
        self.assertEqual(messages, [NO_FRONTMATTER_MESSAGE])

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
        # Given
        text = build_rule_text({"id": "SEC001"})

        # When
        messages = self.validate_rule_text(text, file_name="SEC001-a.md")

        # Then
        self.assertEqual(messages, ["id `SEC001` does not match its group prefix `RES`"])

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
        # Given
        text = build_rule_text().replace("## Why\n\ntext\n", "## Why\n\n")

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

    def test_check_file_name_accepts_a_valid_name(self):
        # Given
        file_name = VALID_FILE_NAME

        # When
        problems = validate_rules.check_file_name(file_name)

        # Then
        self.assertEqual(problems, [])

    def test_check_file_name_rejects_a_name_without_an_id(self):
        # Given
        file_name = "rule.md"

        # When
        problems = validate_rules.check_file_name(file_name)

        # Then
        self.assertEqual(len(problems), 1)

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
