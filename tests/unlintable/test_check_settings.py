import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "unlintable"
CHECK_SKILL = PLUGIN / "skills" / "check" / "SKILL.md"
RULE_CHECKER = PLUGIN / "agents" / "rule-checker.md"

# The most that check may do without asking the user. Adding an entry loosens a read-only skill: see CLAUDE.md.
PRE_APPROVED = {
    "Bash(git diff *)",
    "Bash(git merge-base *)",
    "Bash(git ls-files *)",
    "Bash(git symbolic-ref --short refs/remotes/origin/HEAD)",
    "Bash(git log *)",
    "Bash(git rev-parse *)",
    "Bash(git status *)",
    'Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/review_input.py" *)',
    "Read(/${CLAUDE_PLUGIN_ROOT}/rules/**)",
    "Glob(/${CLAUDE_PLUGIN_ROOT}/rules/**)",
    "Grep(/${CLAUDE_PLUGIN_ROOT}/rules/**)",
}
BLOCKED = {"Edit", "Write", "NotebookEdit", "Bash(git diff *--output*)", "Bash(git log *--output*)"}
AGENT_TOOLS = {"Read", "Grep", "Glob"}


def read_tool_list(path: Path, field: str) -> set[str]:
    """Read a frontmatter field written as `field: A, B` or as a `- A` list. A missing field gives an empty set."""
    frontmatter = path.read_text(encoding="utf-8").split("---\n")[1].splitlines()
    for number, line in enumerate(frontmatter):
        name, _, value = line.partition(":")
        if name != field:
            continue
        if value.strip():
            return {tool.strip() for tool in value.split(",")}
        tools = set()
        for item in frontmatter[number + 1 :]:
            if not item.startswith("  - "):
                break
            tools.add(item.removeprefix("  - ").strip())
        return tools
    return set()


def read_field(path: Path, field: str) -> str | None:
    """Read a one-line frontmatter field."""
    for line in path.read_text(encoding="utf-8").split("---\n")[1].splitlines():
        name, _, value = line.partition(":")
        if name == field:
            return value.strip()
    return None


class CheckRunsApartTests(unittest.TestCase):
    def test_check_runs_forked_on_a_fixed_model_and_effort(self):
        # When
        settings = {field: read_field(CHECK_SKILL, field) for field in ("context", "model", "effort", "background")}

        # Then: each one decides what a review costs, or whether the user gets the report in the same turn
        self.assertEqual(settings, {"context": "fork", "model": "sonnet", "effort": "medium", "background": "false"})

    def test_check_gets_the_request_it_cannot_read_from_the_conversation(self):
        # When
        text = CHECK_SKILL.read_text(encoding="utf-8")

        # Then
        self.assertIn("$ARGUMENTS", text)


class CheckStaysReadOnlyTests(unittest.TestCase):
    def test_check_pre_approves_only_known_commands(self):
        # When
        allowed = read_tool_list(CHECK_SKILL, "allowed-tools")

        # Then
        self.assertEqual(allowed - PRE_APPROVED, set())

    def test_check_blocks_the_tools_that_write_files(self):
        # When
        disallowed = read_tool_list(CHECK_SKILL, "disallowed-tools")

        # Then
        self.assertEqual(BLOCKED - disallowed, set())

    def test_rule_checker_has_only_read_tools(self):
        # When
        tools = read_tool_list(RULE_CHECKER, "tools")

        # Then: equal, not a subset, because an agent without a `tools` field gets every tool
        self.assertEqual(tools, AGENT_TOOLS)
