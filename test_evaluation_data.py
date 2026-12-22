"""Validate the fictional cases without ranking any held-out examples."""

import json
import unittest
from pathlib import Path

DATA = Path(__file__).parent / "evaluation"


def load(split):
    return json.loads((DATA / f"{split}.json").read_text(encoding="utf-8"))


class EvaluationDataTests(unittest.TestCase):
    def test_split_is_fixed_and_disjoint(self):
        development, held_out = load("development"), load("held_out")
        profiles, numbers, titles = set(), set(), set()
        for prefix, data in (("D", development), ("H", held_out)):
            self.assertCountEqual(
                [case["id"] for case in data["cases"]],
                [f"{prefix}{i:02d}" for i in range(1, 11)],
            )
            for case in data["cases"]:
                profile = (frozenset(case["skills"]), frozenset(case["interests"]))
                self.assertNotIn(profile, profiles)
                profiles.add(profile)
            for issue in data["issues"]:
                self.assertNotIn(issue["number"], numbers)
                self.assertNotIn(issue["title"], titles)
                numbers.add(issue["number"])
                titles.add(issue["title"])

    def test_expected_ids_belong_to_available_candidates(self):
        for split in ("development", "held_out"):
            data = load(split)
            available = set()
            for issue in data["issues"]:
                self.assertIs(type(issue["number"]), int)
                self.assertIn(issue["state"], ("open", "closed"))
                self.assertIsInstance(issue["assigned"], bool)
                self.assertTrue(issue["title"].strip() and issue["body"].strip())
                self.assertIsInstance(issue["labels"], list)
                if issue["state"] == "open" and not issue["assigned"]:
                    available.add(issue["number"])
            self.assertGreater(len(available), 3)
            sizes = set()
            for case in data["cases"]:
                with self.subTest(case=case["id"]):
                    for key in ("skills", "interests"):
                        self.assertIsInstance(case[key], list)
                        self.assertTrue(case[key] and all(s.strip() for s in case[key]))
                    self.assertTrue(case["reason"].strip())
                    expected = case["expected_ids"]
                    self.assertIsInstance(expected, list)
                    self.assertEqual(len(expected), len(set(expected)))
                    self.assertLessEqual(set(expected), available)
                    sizes.add(len(expected))
            self.assertTrue({0, 1, 2}.issubset(sizes))

    def test_description_and_misleading_title_examples(self):
        data = load("development")
        issues = {issue["number"]: issue for issue in data["issues"]}
        cases = {case["id"]: case for case in data["cases"]}
        self.assertIn("pytest", cases["D01"]["skills"])
        self.assertIn(101, cases["D01"]["expected_ids"])
        self.assertIn("pytest", issues[101]["body"].lower())
        self.assertNotIn("pytest", issues[101]["title"].lower())
        self.assertNotIn("pytest", issues[101]["labels"])
        self.assertIn("python", cases["D02"]["skills"])
        self.assertIn("python", issues[102]["title"].lower())
        self.assertIn("css", issues[102]["body"].lower())
        self.assertNotIn(102, cases["D02"]["expected_ids"])
        self.assertIn(103, cases["D02"]["expected_ids"])
