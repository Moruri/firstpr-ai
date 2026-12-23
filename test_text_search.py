import io
import json
import math
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import firstpr
from evaluate import DEVELOPMENT


def issue(number, title, **changes):
    return dict({"number": number, "title": title, "state": "open", "assigned": False}, **changes)


class TextSearchTests(unittest.TestCase):
    def test_description_finds_unlabeled_skill_in_development_case(self):
        data = json.loads(DEVELOPMENT.read_text(encoding="utf-8"))
        profile = next(c for c in data["cases"] if c["id"] == "D01")
        issues = data["issues"]
        self.assertEqual(firstpr.matching_issues(issues, profile["skills"]), [])
        matches = firstpr.text_matches(issues, profile["skills"], profile["interests"])
        self.assertEqual(matches[0].issue["number"], 101)
        self.assertIn("pytest", matches[0].shared)
        self.assertNotIn("pytest", matches[0].issue["labels"])

    def test_term_frequency_and_smoothed_idf_in_cosine(self):
        issues = [issue(1, "csv csv python"), issue(2, "csv")]
        (match,) = firstpr.text_matches(issues, ["PYTHON"])
        # CSV occurs in both documents. Python occurs only in the first.
        rare = 1 + math.log(3 / 2)
        self.assertAlmostEqual(match.score, rare / math.sqrt(4 + rare ** 2))

    def test_interest_changes_order_and_excludes_unavailable_issues(self):
        issues = [
            issue(1, "Python"),
            issue(2, "Python", body="CSV imports"),
            issue(3, "Python CSV imports", assigned=True),
            issue(4, "Python CSV imports", state="closed"),
        ]
        matches = firstpr.text_matches(issues, ["python"], ["CSV imports"])
        self.assertEqual([m.issue["number"] for m in matches], [2, 1])
        self.assertAlmostEqual(matches[0].score, 1.0)

    def test_empty_vectors_and_label_only_overlap_do_not_match(self):
        issues = [issue(1, "", body=None), issue(2, "Install", labels=["python"])]
        self.assertEqual(firstpr.text_matches([], ["python"]), [])
        self.assertEqual(firstpr.text_matches(issues, ["python"]), [])
        self.assertEqual(firstpr.text_matches(issues, ["  "]), [])

    def test_ties_and_duplicates_at_cutoff(self):
        issues = [issue(n, "CSV") for n in [5, 3, 3, 1, 2]]
        matches = firstpr.text_matches(issues, ["csv"])
        self.assertEqual([m.issue["number"] for m in matches], [1, 2, 3])

    @patch("firstpr.fetch_issues")
    def test_cli_searches_body_and_preserves_link(self, fetch):
        fetch.return_value = [
            issue(9, "Guide", body="Python charts", labels=[], url="https://example.org/9")
        ]
        with redirect_stdout(io.StringIO()) as out:
            firstpr.main([
                "--repo", "demo/app", "--method", "text",
                "--skill", "python", "--interest", "charts",
            ])
        self.assertEqual(
            out.getvalue(),
            "#9 Guide [python, charts] (cosine 0.816)\nhttps://example.org/9\n",
        )

    def test_label_mode_does_not_silently_ignore_interests(self):
        with redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as failure:
                firstpr.main(["--skill", "python", "--interest", "charts"])
        self.assertEqual(failure.exception.code, 2)
        self.assertIn("--interest requires --method text", err.getvalue())
