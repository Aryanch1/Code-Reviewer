"""Tests for tools/quick_scan.py.

Run from the project root with either:

    python3 -m unittest discover -s tests -v
    python3 -m pytest tests/ -q        (if pytest is installed)

Every rule gets one positive case (the pattern is flagged) and one
negative case (safe code that must NOT be flagged).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from quick_scan import scan_source  # noqa: E402


def rules_for(source: str) -> list[str]:
    return [finding.rule for finding in scan_source(source, "sample.py")]


class TestHardcodedSecret(unittest.TestCase):
    def test_positive(self):
        self.assertIn("hardcoded-secret", rules_for('api_key = "sk-live-12345"\n'))

    def test_positive_password(self):
        self.assertIn("hardcoded-secret", rules_for('DB_PASSWORD = "s3cret-value"\n'))

    def test_negative_env_lookup(self):
        self.assertNotIn(
            "hardcoded-secret",
            rules_for('import os\napi_key = os.environ["API_KEY"]\n'),
        )

    def test_negative_placeholder(self):
        self.assertNotIn("hardcoded-secret", rules_for('password = "changeme"\n'))

    def test_negative_unrelated_assignment(self):
        self.assertNotIn("hardcoded-secret", rules_for('greeting = "hello world"\n'))


class TestEvalExec(unittest.TestCase):
    def test_positive_eval(self):
        self.assertIn("eval-exec", rules_for("result = eval(user_input)\n"))

    def test_positive_exec(self):
        self.assertIn("eval-exec", rules_for("exec(code_string)\n"))

    def test_negative_similar_word(self):
        self.assertNotIn("eval-exec", rules_for("value = evaluate(score)\n"))

    def test_negative_no_call(self):
        self.assertNotIn("eval-exec", rules_for("total = sum(values)\n"))


class TestBareExcept(unittest.TestCase):
    def test_positive(self):
        source = "try:\n    risky()\nexcept:\n    pass\n"
        self.assertIn("bare-except", rules_for(source))

    def test_negative_named_exception(self):
        source = "try:\n    risky()\nexcept ValueError:\n    pass\n"
        self.assertNotIn("bare-except", rules_for(source))


class TestMutableDefault(unittest.TestCase):
    def test_positive_list(self):
        self.assertIn("mutable-default", rules_for("def f(item, items=[]):\n    pass\n"))

    def test_positive_dict(self):
        self.assertIn("mutable-default", rules_for("def f(opts={}):\n    pass\n"))

    def test_negative_none_default(self):
        source = "def f(item, items=None):\n    items = items or []\n"
        self.assertNotIn("mutable-default", rules_for(source))

    def test_negative_immutable_default(self):
        self.assertNotIn("mutable-default", rules_for("def f(count=0):\n    pass\n"))


class TestSqlFormatting(unittest.TestCase):
    def test_positive_percent_in_execute(self):
        source = 'cursor.execute("SELECT * FROM t WHERE id = %s" % uid)\n'
        self.assertIn("sql-formatting", rules_for(source))

    def test_positive_percent_building_query(self):
        source = 'query = "SELECT * FROM users WHERE name = \'%s\'" % name\n'
        self.assertIn("sql-formatting", rules_for(source))

    def test_positive_format_method(self):
        source = 'query = "SELECT * FROM t WHERE id = {}".format(uid)\n'
        self.assertIn("sql-formatting", rules_for(source))

    def test_positive_fstring(self):
        source = 'query = f"SELECT * FROM t WHERE id = {uid}"\n'
        self.assertIn("sql-formatting", rules_for(source))

    def test_negative_parameterized(self):
        source = 'cursor.execute("SELECT * FROM t WHERE id = ?", (uid,))\n'
        self.assertNotIn("sql-formatting", rules_for(source))

    def test_negative_plain_percent_math(self):
        self.assertNotIn("sql-formatting", rules_for("remainder = total % 7\n"))


class TestShellTrue(unittest.TestCase):
    def test_positive(self):
        source = 'subprocess.run("ls " + name, shell=True)\n'
        self.assertIn("shell-true", rules_for(source))

    def test_negative_shell_false_list_args(self):
        source = 'subprocess.run(["ls", name], shell=False)\n'
        self.assertNotIn("shell-true", rules_for(source))

    def test_negative_no_shell_argument(self):
        source = 'subprocess.run(["ls", name])\n'
        self.assertNotIn("shell-true", rules_for(source))


class TestTodoFixme(unittest.TestCase):
    def test_positive_todo(self):
        self.assertIn("todo-fixme", rules_for("# TODO: handle the empty case\n"))

    def test_positive_fixme(self):
        self.assertIn("todo-fixme", rules_for("# FIXME: this breaks on Windows\n"))

    def test_negative_plain_comment(self):
        self.assertNotIn("todo-fixme", rules_for("# Returns the total price.\n"))


class TestFindingShape(unittest.TestCase):
    def test_finding_carries_file_line_rule_and_message(self):
        findings = scan_source("eval(x)\n", "demo.py")
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding.file, "demo.py")
        self.assertEqual(finding.line, 1)
        self.assertEqual(finding.rule, "eval-exec")
        self.assertTrue(finding.message)
        self.assertEqual(
            str(finding), f"demo.py:1: [eval-exec] {finding.message}"
        )

    def test_clean_code_has_no_findings(self):
        source = (
            "def greet(name):\n"
            '    return f"Hello, {name}"\n'
        )
        self.assertEqual(scan_source(source, "clean.py"), [])


if __name__ == "__main__":
    unittest.main()
