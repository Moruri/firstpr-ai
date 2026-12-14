"""Match a contributor's skills against the offline FirstPR sample."""

import argparse
import json
from pathlib import Path

SAMPLE = Path(__file__).resolve().parent / "examples" / "issues.json"


def issue_matches(issues, skills):
    """Yield each available issue with its shared labels in request order."""
    if isinstance(skills, str):
        skills = [skills]
    requested = dict.fromkeys(skill.strip().casefold() for skill in skills)
    requested.pop("", None)
    seen = set()
    for issue in issues:
        if issue["state"] != "open" or issue["assigned"]:
            continue
        labels = {
            label.strip().casefold()
            for label in (issue.get("labels") or [])
            if isinstance(label, str)
        }
        shared = [skill for skill in requested if skill in labels]
        if shared and issue["number"] not in seen:
            seen.add(issue["number"])
            yield issue, shared


def matching_issues(issues, skill):
    """Return the original issue records for one skill or a collection of skills."""
    return [issue for issue, _ in issue_matches(issues, skill)]


def main():
    parser = argparse.ArgumentParser(
        description="Find open, unassigned issues in the offline sample."
    )
    parser.add_argument(
        "--skill",
        action="append",
        required=True,
        help="Issue label, case-insensitive. Repeat to match any supplied skill.",
    )
    args = parser.parse_args()

    issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
    for issue, shared in issue_matches(issues, args.skill):
        suffix = f" [{', '.join(shared)}]" if len(args.skill) > 1 else ""
        print(f"#{issue['number']} {issue['title']}{suffix}")


if __name__ == "__main__":
    main()
