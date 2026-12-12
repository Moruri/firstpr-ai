"""Match a contributor's skill against the offline FirstPR sample."""

import argparse
import json
from pathlib import Path

SAMPLE = Path(__file__).resolve().parent / "examples" / "issues.json"


def matching_issues(issues, skill):
    """Return available issues whose labels include the requested skill."""
    return [
        issue
        for issue in issues
        if issue["state"] == "open"
        and not issue["assigned"]
        and skill in issue["labels"]
    ]


def main():
    parser = argparse.ArgumentParser(
        description="Find open, unassigned issues in the offline sample."
    )
    parser.add_argument("--skill", required=True, help="Exact issue label, e.g. python")
    args = parser.parse_args()

    issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
    for issue in matching_issues(issues, args.skill):
        print(f"#{issue['number']} {issue['title']}")


if __name__ == "__main__":
    main()
