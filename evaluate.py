"""Score the existing label matcher on the offline development set."""

import json
from dataclasses import dataclass
from pathlib import Path

from firstpr import matching_issues

DEVELOPMENT = Path(__file__).resolve().parent / "evaluation" / "development.json"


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


def main():
    data = json.loads(DEVELOPMENT.read_text(encoding="utf-8"))
    result = score(label_predictions(data))
    print("Label baseline on development profiles")
    print(f"Top-three hits: {result.hits}/{result.suitable_cases}")
    print(f"Correct empty shortlists: {result.correct_empty}/{result.empty_cases}")


if __name__ == "__main__":
    main()
