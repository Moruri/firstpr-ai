import subprocess
import sys
import unittest
from pathlib import Path

from firstpr import matching_issues


class FirstPRTests(unittest.TestCase):
    def test_python_cli_prints_only_the_available_python_issue(self):
        result = subprocess.run(
            [sys.executable, "-m", "firstpr", "--skill", "python"],
            cwd=Path(__file__).resolve().parent,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(result.stdout, "#12 Add a test for a blank CSV row\n")
        self.assertEqual(result.stderr, "")

    def test_filters_closed_assigned_and_unrelated_issues(self):
        available = {"state": "open", "assigned": False, "labels": ["docs"]}
        issues = [
            dict(available, number=1, state="closed"),
            dict(available, number=2, assigned=True),
            dict(available, number=3, labels=["docs-tools"]),
        ]
        self.assertEqual(matching_issues(issues, "docs"), [])

    def test_keeps_all_available_matches(self):
        issues = [
            {"number": 1, "state": "open", "assigned": False, "labels": ["docs"]},
            {"number": 2, "state": "open", "assigned": False, "labels": ["ui", "docs"]},
        ]
        self.assertEqual(matching_issues(issues, "docs"), issues)
