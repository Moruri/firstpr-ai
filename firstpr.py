"""Match a contributor's skill against the offline FirstPR sample."""

import argparse
import json
from pathlib import Path

SAMPLE = Path(__file__).resolve().parent / "examples" / "issues.json"


def matching_issues(issues, skill):
    """Match whole labels without changing the original issue data."""
    skill = skill.strip().casefold()
    if not skill:
        return []

    return [
        issue
        for issue in issues
        if issue["state"] == "open"
        and not issue["assigned"]
        and any(
            isinstance(label, str) and label.strip().casefold() == skill
            for label in (issue.get("labels") or [])
        )
    ]


def main():
    parser = argparse.ArgumentParser(
        description="Find open, unassigned issues in the offline sample."
    )
    parser.add_argument("--skill", required=True, help="Issue label, case-insensitive")
    args = parser.parse_args()

    issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
    for issue in matching_issues(issues, args.skill):
        print(f"#{issue['number']} {issue['title']}")


if __name__ == "__main__":
    main()
