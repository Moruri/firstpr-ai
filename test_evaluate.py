import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stdout

from evaluate import (
    DEVELOPMENT, HELD_OUT, Score, combined_ids, compare, label_predictions, main, score,
)


class BaselineTests(unittest.TestCase):
    def test_counts_profiles_and_stops_at_three(self):
        predictions = [
            ([7, 8], [7, 8]),       # Two suitable issues count as one hit.
            ([9], [1, 2, 9]),       # Third place counts.
            ([9], [1, 2, 3, 9]),    # Fourth place misses.
            ([7], []),              # A missed recommendation stays in this group.
            ([], []),               # Correctly empty.
            ([], [1]),              # Unwanted recommendation.
        ]
        self.assertEqual(score(predictions), Score(2, 4, 1, 2))

    def test_absent_groups_have_zero_counts(self):
        self.assertEqual(score([]), Score())
        self.assertEqual(score([([], [])]), Score(0, 0, 1, 1))
        self.assertEqual(score([([4], [4])]), Score(1, 1, 0, 0))

    def test_baseline_uses_only_skills_to_query_labels(self):
        data = {
            "issues": [
                {"number": 1, "state": "open", "assigned": True, "labels": ["sql"]},
                {"number": 2, "state": "open", "assigned": False, "labels": ["sql"]},
                {"number": 3, "state": "open", "assigned": False, "labels": ["docs"]},
            ],
            "cases": [
                {"skills": ["SQL"], "interests": ["docs"], "expected_ids": [3]},
                {"skills": ["SQL"], "interests": [], "expected_ids": [2]},
                {"skills": ["rust"], "interests": ["sql"], "expected_ids": []},
            ],
        }
        self.assertEqual(list(label_predictions(data)), [([3], [2]), ([2], [2]), ([], [])])

    def test_development_report_matches_manual_counts(self):
        # Hits D03, D04, D06, D08, D09. Correct empty lists D07 and D10.
        with redirect_stdout(io.StringIO()) as output:
            main()
        self.assertEqual(
            output.getvalue(),
            "Label baseline on development profiles\n"
            "Top-three hits: 5/8\n"
            "Correct empty shortlists: 2/2\n",
        )


def candidate(number, title, labels, state="open", assigned=False):
    return {
        "number": number, "title": title, "labels": labels,
        "state": state, "assigned": assigned,
    }


class ComparisonTests(unittest.TestCase):
    def test_exact_text_cannot_restore_unavailable_issues(self):
        issues = [
            candidate(1, "Python CSV", ["python", "good first issue"], state="closed"),
            candidate(2, "Python CSV", [], assigned=True),
            candidate(3, "CSV guide", []),
        ]
        self.assertEqual(combined_ids(issues, ["python"], ["CSV"]), [3])
        self.assertEqual(combined_ids(issues[:2], ["python"], ["CSV"]), [])

    def test_combine_before_cutoff_and_break_ties_by_number(self):
        # Issue 8 ranks fourth on both signals but is the only one matching both.
        issues = [candidate(n, "Guide", ["python"]) for n in (3, 2, 1)]
        issues += [candidate(n, "Python", []) for n in (6, 5, 4)]
        issues.append(candidate(8, "Python", ["python"]))
        self.assertEqual(combined_ids(issues, ["python"], []), [8, 4, 5])

    def test_label_normalization_ignores_repeats_and_blanks(self):
        issues = [
            candidate(1, "Guide", ["python", "good first issue"]),
            candidate(2, "Python", []),
        ]
        self.assertEqual(combined_ids(issues, [" Python ", "python", " "], []), [1, 2])
        self.assertEqual(combined_ids(issues, ["python", "sql"], []), [2, 1])

    def test_development_comparison(self):
        data = json.loads(DEVELOPMENT.read_text(encoding="utf-8"))
        results = compare(data)
        self.assertEqual(score(results["labels"]), Score(5, 8, 2, 2))
        for method in ("text", "combined"):
            self.assertEqual(score(results[method]), Score(8, 8, 2, 2))
        for predictions in results.values():
            self.assertEqual(len(predictions), 10)
            for case, (expected, ids) in zip(data["cases"], predictions):
                self.assertEqual(expected, case["expected_ids"])
                self.assertLessEqual(len(ids), 3)
                self.assertEqual(len(ids), len(set(ids)))


class HeldOutTests(unittest.TestCase):
    def test_held_out_command_reports_only_reserved_cases(self):
        result = subprocess.run(
            [sys.executable, "-m", "evaluate", "--held-out"],
            cwd=HELD_OUT.parent.parent, capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stderr, "")
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], "Held-out shortlists in rank order")
        self.assertEqual(
            [row.split()[0] for row in lines[2:-3]],
            [f"H{i:02d}" for i in range(1, 11)],
        )
        self.assertEqual(lines[-3:], [
            "labels: 4/8 top-three hits, 2/2 correct empty shortlists",
            "text: 8/8 top-three hits, 1/2 correct empty shortlists",
            "combined: 8/8 top-three hits, 1/2 correct empty shortlists",
        ])

    def test_calendar_false_positive_and_description_match(self):
        data = json.loads(HELD_OUT.read_text(encoding="utf-8"))
        results = compare(data)
        by_case = {case["id"]: i for i, case in enumerate(data["cases"])}
        self.assertEqual(results["labels"][by_case["H03"]], ([], []))
        self.assertEqual(results["labels"][by_case["H06"]], ([206], []))
        for method in ("text", "combined"):
            self.assertEqual(results[method][by_case["H03"]], ([], [208, 216]))
            self.assertEqual(results[method][by_case["H06"]], ([206], [206]))

    def test_compare_still_defaults_to_development(self):
        with redirect_stdout(io.StringIO()) as output:
            main(compare_methods=True)
        self.assertIn("Development shortlists", output.getvalue())
        self.assertIn("D01", output.getvalue())
        self.assertNotIn("H01", output.getvalue())
