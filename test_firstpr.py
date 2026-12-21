import io
import json
import random
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import firstpr

from firstpr import SAMPLE, issue_matches, matching_issues


PAGE = Path(__file__).parent / "tests" / "fixtures" / "github_issues.json"


def github_page(records=None, next_page=None):
    data = PAGE.read_bytes() if records is None else json.dumps(records).encode()
    response = io.BytesIO(data)
    response.headers = {}
    if next_page:
        url = "https://api.github.com/repos/Demo-Team/first_pr.ai/issues"
        response.headers["Link"] = (
            f'<{url}?page=1>; rel="first", <{url}?page={next_page}>; rel="next"'
        )
    return response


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

    @patch("firstpr.urlopen")
    def test_fetch_one_page_preserves_issue_details(self, opener):
        opener.return_value = github_page()
        issues = firstpr.fetch_issues("Demo-Team/first_pr.ai")
        opener.assert_called_once()
        request = opener.call_args[0][0]
        self.assertEqual(
            request.full_url,
            "https://api.github.com/repos/Demo-Team/first_pr.ai/issues?state=open&page=1",
        )
        self.assertGreater(opener.call_args[1]["timeout"], 0)
        self.assertEqual(issues[0], {
            "number": 73,
            "title": "Explain how to read a CSV header",
            "state": "open",
            "assigned": False,
            "labels": ["Python", "good first issue"],
            "url": "https://github.com/Demo-Team/first_pr.ai/issues/73",
            "body": "Add a short example.\nKeep the header row.",
        })

    def test_local_issue_handles_assigned_record_with_no_description(self):
        second = firstpr.local_issue(json.loads(PAGE.read_text())[1])
        self.assertTrue(second["assigned"])
        self.assertEqual(second["body"], "")
        self.assertEqual(second["labels"], [])

    @patch("firstpr.urlopen")
    def test_mixed_page_keeps_only_open_unassigned_issues(self, opener):
        opener.return_value = github_page()
        issues = firstpr.fetch_issues("Demo-Team/first_pr.ai")
        self.assertEqual([issue["number"] for issue in issues], [73])

    @patch("firstpr.urlopen")
    def test_single_assignee_alone_excludes_issue(self, opener):
        record = json.loads(PAGE.read_text())[0]
        record["assignee"] = {"login": "demo-writer"}
        opener.return_value = github_page([record])
        self.assertEqual(firstpr.fetch_issues("Demo-Team/first_pr.ai"), [])

    @patch("firstpr.urlopen")
    def test_repo_ranks_saved_page_without_showing_sample_issues(self, opener):
        opener.return_value = github_page()
        with redirect_stdout(io.StringIO()) as output:
            firstpr.main(["--repo", "Demo-Team/first_pr.ai", "--skill", "python"])
        self.assertEqual(
            output.getvalue(),
            "#73 Explain how to read a CSV header [python] "
            "(score 2 = 1 skill + 1 beginner bonus)\n"
            "https://github.com/Demo-Team/first_pr.ai/issues/73\n",
        )

    @patch("firstpr.urlopen")
    def test_duplicate_across_pages(self, opener):
        issue = json.loads(PAGE.read_text())[0]
        another = dict(issue, number=91, html_url=issue["html_url"].replace("73", "91"))
        last = github_page([dict(issue, title="Repeated copy"), another])
        last.headers["Link"] = (
            '<https://api.github.com/repos/Demo-Team/first_pr.ai/issues?page=1>; rel="prev"'
        )
        opener.side_effect = [github_page([issue], 2), last]
        with redirect_stderr(io.StringIO()) as err:
            issues = firstpr.fetch_issues("Demo-Team/first_pr.ai")
        self.assertEqual([item["number"] for item in issues], [73, 91])
        self.assertEqual(issues[0]["title"], issue["title"])
        self.assertEqual(err.getvalue(), "")
        urls = [call.args[0].full_url for call in opener.call_args_list]
        base = "https://api.github.com/repos/Demo-Team/first_pr.ai/issues?state=open"
        self.assertEqual(urls, [base + "&page=1", base + "&page=2"])

    @patch("firstpr.urlopen")
    def test_three_page_limit_warns_only_if_more_results_exist(self, opener):
        assigned = json.loads(PAGE.read_text())[1]
        for next_page in (None, 4):
            with self.subTest(next_page=next_page):
                opener.reset_mock()
                opener.side_effect = [
                    github_page([assigned], 2),
                    github_page([assigned], 3),
                    github_page(next_page=next_page),
                ]
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    firstpr.main(["--repo", "Demo-Team/first_pr.ai", "--skill", "python"])
                self.assertEqual(opener.call_count, 3)
                self.assertTrue(opener.call_args.args[0].full_url.endswith("&page=3"))
                self.assertIn("#73 ", out.getvalue())
                if next_page:
                    self.assertIn("truncated", err.getvalue())
                else:
                    self.assertEqual(err.getvalue(), "")

    @patch("firstpr.urlopen")
    def test_repository_http_errors(self, opener):
        limited = "GitHub rate limit reached. Try again later.\n"
        cases = [
            (404, {}, b"", "Repository demo/app not found. Check the name and public access.\n"),
            (429, {}, b"", limited),
            (403, {"X-RateLimit-Remaining": "0"}, b"", limited),
            (403, {"Retry-After": "60"}, b"", limited),
            (403, {}, b'{"message":"You have exceeded a secondary rate limit."}', limited),
            (403, {}, b"Forbidden", "Could not fetch GitHub issues.\n"),
        ]
        for code, headers, body, expected in cases:
            with self.subTest(code=code, headers=headers, body=body):
                opener.side_effect = HTTPError(
                    "https://api.github.com/repos/demo/app/issues",
                    code, "Error", headers, io.BytesIO(body),
                )
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    with self.assertRaises(SystemExit) as failure:
                        firstpr.main(["--repo", "demo/app", "--skill", "python"])
                self.assertEqual(failure.exception.code, 1)
                self.assertEqual(err.getvalue(), expected)
                self.assertEqual(out.getvalue(), "")

    @patch("firstpr.urlopen")
    def test_empty_repository_results_are_successful(self, opener):
        opener.return_value = github_page([])
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            firstpr.main(["--repo", "demo/app", "--skill", "python"])
        self.assertEqual(out.getvalue(), "No open, unassigned issues found in demo/app.\n")
        self.assertEqual(err.getvalue(), "")

    @patch("firstpr.urlopen")
    def test_available_issues_without_skill_match_suggest_another_skill(self, opener):
        opener.return_value = github_page()
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            firstpr.main(["--repo", "Demo-Team/first_pr.ai", "--skill", "rust"])
        self.assertEqual(out.getvalue(), "No matching open, unassigned issues. Try another skill.\n")
        self.assertEqual(err.getvalue(), "")

    @patch("firstpr.urlopen")
    def test_timeout_exits_without_falling_back_to_sample(self, opener):
        for error in (TimeoutError(), URLError(TimeoutError())):
            with self.subTest(error=error):
                opener.side_effect = error
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                    with self.assertRaises(SystemExit) as failure:
                        firstpr.main(["--repo", "demo/app", "--skill", "python"])
                self.assertEqual(failure.exception.code, 1)
                self.assertIn("timed out", err.getvalue())
                self.assertEqual(out.getvalue(), "")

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
