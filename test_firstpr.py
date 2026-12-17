import json
import random
import subprocess
import sys
import unittest
from pathlib import Path

from firstpr import SAMPLE, issue_matches, matching_issues


class FirstPRTests(unittest.TestCase):
    def invoke_cli(self, *flags):
        return subprocess.run(
            [sys.executable, "-m", "firstpr", *flags],
            cwd=Path(__file__).resolve().parent,
            text=True,
            capture_output=True,
        )

    def run_cli(self, *skills):
        flags = [arg for skill in skills for arg in ("--skill", skill)]
        result = self.invoke_cli(*flags)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_repo_accepts_owner_and_name_without_showing_sample_issues(self):
        result = self.invoke_cli("--repo", "Demo-Team/first_pr.ai", "--skill", "python")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            result.stdout,
            "Valid repository format: Demo-Team/first_pr.ai. No issues fetched.\n",
        )

    def test_repo_rejects_malformed_paths_before_matching(self):
        invalid = (
            "", "demo", "/app", "demo/", "demo/app/issues", "demo/a b",
            "demo/..", "demo-/app", "https://github.com/demo/app",
        )
        for repo in invalid:
            with self.subTest(repo=repo):
                result = self.invoke_cli("--skill", "python", "--repo", repo)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("argument --repo: expected owner/name", result.stderr)

    def test_python_cli_prints_only_the_available_python_issue(self):
        self.assertEqual(
            self.run_cli("python"),
            "#12 Add a test for a blank CSV row [python] "
            "(score 2 = 1 skill + 1 beginner bonus)\n",
        )

    def test_cli_explains_an_empty_shortlist(self):
        self.assertEqual(
            self.run_cli("rust"),
            "No matching open, unassigned issues. Try another skill.\n",
        )

    def test_cli_shows_both_shared_labels_once(self):
        result = self.run_cli("python", "pytest")
        self.assertEqual(
            result,
            "#12 Add a test for a blank CSV row [python, pytest] "
            "(score 3 = 2 skills + 1 beginner bonus)\n",
        )

    def test_cli_matches_either_skill_and_shows_only_shared_labels(self):
        result = self.run_cli(" Python ", "docs", "PYTHON", " ")
        self.assertEqual(
            result.splitlines(),
            [
                "#12 Add a test for a blank CSV row [python] "
                "(score 2 = 1 skill + 1 beginner bonus)",
                "#18 Correct the installation guide [docs] "
                "(score 1 = 1 skill + 0 beginner bonus)",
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

    def test_cli_ranks_by_skill_count_and_beginner_bonus(self):
        output = self.run_cli("javascript", "css")
        self.assertEqual(
            output.splitlines(),
            [
                "#52 Show a loading indicator during search [javascript, css] "
                "(score 3 = 2 skills + 1 beginner bonus)",
                "#37 Keep the active filter visible [javascript, css] "
                "(score 2 = 2 skills + 0 beginner bonus)",
                "#41 Improve keyboard focus contrast [css] "
                "(score 2 = 1 skill + 1 beginner bonus)",
            ],
        )

    def test_top_three_survive_shuffling_and_repeated_skills(self):
        issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
        rng = random.Random(42)
        for _ in range(20):
            rng.shuffle(issues)
            matches = matching_issues(issues, ["javascript", "css", " JavaScript "])
            self.assertEqual([issue["number"] for issue in matches], [52, 37, 41])

    def test_numeric_tie_break_at_cutoff_and_single_bonus(self):
        def issue(number, *labels):
            return {
                "number": number,
                "state": "open",
                "assigned": False,
                "labels": list(labels),
            }

        issues = [
            issue(10, "css"),
            issue(2, "css"),
            issue(20, "css", " Good First Issue ", "good-first-issue"),
            issue(15, "css", "javascript"),
            issue(1, "good first issue"),
        ]
        matches = matching_issues(issues, ["css", "javascript"])
        self.assertEqual([item["number"] for item in matches], [15, 20, 2])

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
