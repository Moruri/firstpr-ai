"""Compare issue ranking methods on offline contributor profiles."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from firstpr import matching_issues, ranked_matches, text_matches

DATA = Path(__file__).resolve().parent / "evaluation"
DEVELOPMENT = DATA / "development.json"
HELD_OUT = DATA / "held_out.json"


@dataclass
class Score:
    hits: int = 0
    suitable_cases: int = 0
    correct_empty: int = 0
    empty_cases: int = 0


def score(predictions):
    """Count each profile once, grouped by whether a suitable issue exists."""
    result = Score()
    for expected_ids, ranked_ids in predictions:
        if expected_ids:
            result.suitable_cases += 1
            if set(expected_ids).intersection(ranked_ids[:3]):
                result.hits += 1
        else:
            result.empty_cases += 1
            if not ranked_ids:
                result.correct_empty += 1
    return result


def label_predictions(data):
    for case in data["cases"]:
        matches = matching_issues(data["issues"], case["skills"])
        yield case["expected_ids"], [issue["number"] for issue in matches]


def combined_ids(issues, skills, interests):
    """Average normalized label points and cosine before taking the top three."""
    max_points = len({s.strip().casefold() for s in skills if s.strip()}) + 1
    labels = {
        match.issue["number"]: match.score / max_points
        for match in ranked_matches(issues, skills, limit=None)
    }
    text = {
        match.issue["number"]: match.score
        for match in text_matches(issues, skills, interests, limit=None)
    }
    scores = {
        number: (labels.get(number, 0) + text.get(number, 0)) / 2
        for number in labels.keys() | text.keys()
    }
    return sorted(scores, key=lambda number: (-scores[number], number))[:3]


def compare(data):
    """Return the three methods' shortlists on the same profiles."""
    results = {"labels": list(label_predictions(data)), "text": [], "combined": []}
    for case in data["cases"]:
        args = data["issues"], case["skills"], case["interests"]
        text_ids = [match.issue["number"] for match in text_matches(*args)]
        results["text"].append((case["expected_ids"], text_ids))
        results["combined"].append((case["expected_ids"], combined_ids(*args)))
    return results


def print_comparison(data, split="Development"):
    results = compare(data)
    print(f"{split} shortlists in rank order")
    print(f"{'Case':6} {'Expected':17} {'Labels':17} {'Text':17} Combined")
    for index, case in enumerate(data["cases"]):
        rows = [case["expected_ids"]] + [values[index][1] for values in results.values()]
        columns = " ".join(f"{str(ids):17}" for ids in rows)
        print(f"{case['id']:6} {columns.rstrip()}")
    for method, predictions in results.items():
        result = score(predictions)
        print(f"{method}: {result.hits}/{result.suitable_cases} top-three hits, "
              f"{result.correct_empty}/{result.empty_cases} correct empty shortlists")


def main(compare_methods=False, *, held_out=False):
    path = HELD_OUT if held_out else DEVELOPMENT
    data = json.loads(path.read_text(encoding="utf-8"))
    if compare_methods or held_out:
        print_comparison(data, "Held-out" if held_out else "Development")
        return
    result = score(label_predictions(data))
    print("Label baseline on development profiles")
    print(f"Top-three hits: {result.hits}/{result.suitable_cases}")
    print(f"Correct empty shortlists: {result.correct_empty}/{result.empty_cases}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compare", action="store_true", help="Compare labels, text and combined scores."
    )
    parser.add_argument(
        "--held-out", action="store_true",
        help="Compare all three methods on the reserved profiles using the same settings.",
    )
    args = parser.parse_args()
    main(args.compare, held_out=args.held_out)
