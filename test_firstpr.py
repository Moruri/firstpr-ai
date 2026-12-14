import subprocess
import sys
import unittest
from pathlib import Path

from firstpr import issue_matches, matching_issues


class FirstPRTests(unittest.TestCase):
    def run_cli(self, *skills):
        flags = [arg for skill in skills for arg in ("--skill", skill)]
        result = subprocess.run(
            [sys.executable, "-m", "firstpr", *flags],
            cwd=Path(__file__).resolve().parent,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_python_cli_prints_only_the_available_python_issue(self):
        self.assertEqual(self.run_cli("python"), "#12 Add a test for a blank CSV row\n")

    def test_cli_shows_both_shared_labels_once(self):
        result = self.run_cli("python", "pytest")
        self.assertEqual(result, "#12 Add a test for a blank CSV row [python, pytest]\n")

    def test_cli_matches_either_skill_and_shows_only_shared_labels(self):
        result = self.run_cli(" Python ", "docs", "PYTHON", " ")
        self.assertEqual(
            result.splitlines(),
            [
                "#12 Add a test for a blank CSV row [python]",
                "#18 Correct the installation guide [docs]",
            ],
        )

    def test_duplicate_labels_and_issue_numbers_do_not_repeat_results(self):
        issue = {
            "number": 12,
            "state": "open",
            "assigned": False,
            "labels": ["Python", " python ", "pytest"],
        }
        issues = [issue, issue.copy()]
        skills = ["pytest", " PYTHON ", "python"]
        matches = list(issue_matches(issues, skills))
        self.assertEqual(matches, [(issue, ["pytest", "python"])])
        self.assertEqual(matching_issues(issues, skills), [issue])

    def test_cli_ignores_case_and_surrounding_spaces(self):
        self.assertEqual(self.run_cli(" Python "), self.run_cli("python"))

    def test_normalizes_labels_and_skips_unlabeled_issues(self):
        available = {"state": "open", "assigned": False}
        match = dict(available, number=4, labels=[None, "  Good First Issue "])
        issues = [
            dict(available, number=1),
            dict(available, number=2, labels=[]),
            dict(available, number=3, labels=None),
            match,
        ]
        self.assertEqual(matching_issues(issues, "good first issue"), [match])
        self.assertEqual(match["labels"], [None, "  Good First Issue "])

    def test_blank_skill_does_not_match_a_blank_label(self):
        issue = {"state": "open", "assigned": False, "labels": [" "]}
        self.assertEqual(matching_issues([issue], " "), [])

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
