"""Match a contributor's skills against the offline FirstPR sample."""

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

SAMPLE = Path(__file__).resolve().parent / "examples" / "issues.json"
BEGINNER_LABELS = {"good first issue", "good-first-issue"}


@dataclass
class Match:
    issue: dict
    shared: list
    beginner_bonus: int

    @property
    def score(self):
        return len(self.shared) + self.beginner_bonus


def ranked_matches(issues, skills):
    """Keep the scoring details for the top three available issues."""
    if isinstance(skills, str):
        skills = [skills]
    requested = dict.fromkeys(skill.strip().casefold() for skill in skills)
    requested.pop("", None)
    seen = set()
    matches = []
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
            bonus = int(not labels.isdisjoint(BEGINNER_LABELS))
            matches.append(Match(issue, shared, bonus))

    matches.sort(key=lambda match: (-match.score, match.issue["number"]))
    return matches[:3]


def issue_matches(issues, skills):
    """Yield each shortlisted issue and its shared labels in request order."""
    for match in ranked_matches(issues, skills):
        yield match.issue, match.shared


def matching_issues(issues, skill):
    """Return the top three matching records for one or more skills."""
    return [issue for issue, _ in issue_matches(issues, skill)]


def parse_repo(value):
    """Validate the repository path locally without checking its existence."""
    owner, _, name = value.partition("/")
    if (
        not re.fullmatch(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", owner)
        or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
        or name in {".", ".."}
    ):
        raise argparse.ArgumentTypeError("expected owner/name")
    return value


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
    parser.add_argument(
        "--repo",
        type=parse_repo,
        metavar="owner/name",
        help="Check the repository format offline without fetching issues.",
    )
    args = parser.parse_args()

    if args.repo:
        print(f"Valid repository format: {args.repo}. No issues fetched.")
        return

    issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
    matches = ranked_matches(issues, args.skill)
    if not matches:
        print("No matching open, unassigned issues. Try another skill.")
        return

    for match in matches:
        issue = match.issue
        count = len(match.shared)
        unit = "skill" if count == 1 else "skills"
        print(
            f"#{issue['number']} {issue['title']} [{', '.join(match.shared)}] "
            f"(score {match.score} = {count} {unit} + {match.beginner_bonus} beginner bonus)"
        )


if __name__ == "__main__":
    main()
