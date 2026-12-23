import io
import unittest
from contextlib import redirect_stdout

from evaluate import Score, label_predictions, main, score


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
