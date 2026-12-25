"""Match a contributor's skills against sample or public GitHub issues."""

import argparse
import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MAX_PAGES = 3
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


def is_available(issue):
    return issue["state"] == "open" and not issue["assigned"]


def ranked_matches(issues, skills, *, limit=3):
    """Rank available issues. Use limit=None to keep every match for evaluation."""
    if isinstance(skills, str):
        skills = [skills]
    requested = dict.fromkeys(skill.strip().casefold() for skill in skills)
    requested.pop("", None)
    seen = set()
    matches = []
    for issue in issues:
        if not is_available(issue):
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
    return matches[:limit]


@dataclass
class TextMatch:
    issue: dict
    shared: list
    score: float


def term_counts(text):
    return Counter(re.findall(r"\w+(?:\+\+|#)?", text.casefold()))


def unit_vector(counts, idf):
    """Normalize TF-IDF weights so their dot product gives cosine similarity."""
    weights = {term: count * idf[term] for term, count in counts.items() if term in idf}
    length = math.sqrt(sum(weight ** 2 for weight in weights.values()))
    if not length:
        return {}
    return {term: weight / length for term, weight in weights.items()}


def text_matches(issues, skills, interests=(), *, limit=3):
    """Rank available issues using only titles, bodies and the supplied profile."""
    documents = {}
    frequency = Counter()
    for issue in issues:
        number = issue["number"]
        if not is_available(issue) or number in documents:
            continue
        counts = term_counts(issue["title"] + " " + (issue.get("body") or ""))
        documents[number] = (issue, counts)
        frequency.update(counts.keys())

    idf = {
        term: 1 + math.log((1 + len(documents)) / (1 + count))
        for term, count in frequency.items()
    }
    if isinstance(skills, str):
        skills = [skills]
    if isinstance(interests, str):
        interests = [interests]
    profile = unit_vector(term_counts(" ".join([*skills, *interests])), idf)
    matches = []
    for issue, counts in documents.values():
        shared = [term for term in profile if term in counts]
        if shared:
            vector = unit_vector(counts, idf)
            score = sum(profile[term] * vector[term] for term in shared)
            matches.append(TextMatch(issue, shared, score))

    matches.sort(key=lambda match: (-match.score, match.issue["number"]))
    return matches[:limit]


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


def local_issue(record):
    """Convert a GitHub issue to the fields used by FirstPR."""
    return {
        "number": record["number"],
        "title": record["title"],
        "state": record["state"],
        "assigned": bool(record.get("assignees") or record.get("assignee")),
        "labels": [
            label if isinstance(label, str) else label["name"]
            for label in record.get("labels") or []
        ],
        "url": record["html_url"],
        "body": record.get("body") or "",
    }


def fetch_issues(repo):
    """Keep the first available copy of each issue number in this repository."""
    issues = {}
    for page in range(1, MAX_PAGES + 1):
        request = Request(
            f"https://api.github.com/repos/{repo}/issues?state=open&page={page}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "FirstPR"},
        )
        with urlopen(request, timeout=10) as response:
            records = json.load(response)
            links = response.headers.get("Link", "")

        for record in records:
            if "pull_request" in record:
                continue
            issue = local_issue(record)
            if is_available(issue):
                issues.setdefault(issue["number"], issue)

        if 'rel="next"' not in links:
            break
    else:
        print(f"Results truncated after {MAX_PAGES} pages.", file=sys.stderr)
    return list(issues.values())


def is_rate_limited(error):
    """A 403 can also mean access was denied."""
    if error.code == 429:
        return True
    if error.code != 403:
        return False
    headers = error.headers or {}
    return (
        headers.get("X-RateLimit-Remaining") == "0"
        or "Retry-After" in headers
        or b"rate limit" in error.read(4096).lower()
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Find open, unassigned issues in the sample or a public repository."
    )
    parser.add_argument(
        "--skill",
        action="append",
        required=True,
        help="Skill to match against labels or text. Repeat for multiple skills.",
    )
    parser.add_argument(
        "--method", choices=("labels", "text"), default="labels",
        help="Match issue labels (default) or search titles and descriptions.",
    )
    parser.add_argument(
        "--interest", action="append", default=[],
        help="Interest to include with --method text. Repeat for multiple interests.",
    )
    parser.add_argument(
        "--repo",
        type=parse_repo,
        metavar="owner/name",
        help=f"Search up to {MAX_PAGES} pages of open issues on GitHub.",
    )
    args = parser.parse_args(argv)
    if args.interest and args.method != "text":
        parser.error("--interest requires --method text")

    if args.repo:
        try:
            issues = fetch_issues(args.repo)
        except HTTPError as error:
            with error:
                if error.code == 404:
                    parser.exit(
                        1, f"Repository {args.repo} not found. Check the name and public access.\n"
                    )
                if is_rate_limited(error):
                    parser.exit(1, "GitHub rate limit reached. Try again later.\n")
                parser.exit(1, "Could not fetch GitHub issues.\n")
        except OSError as error:
            if isinstance(getattr(error, "reason", error), TimeoutError):
                parser.exit(1, "GitHub request timed out. Try again later.\n")
            parser.exit(1, "Could not fetch GitHub issues.\n")
        if not issues:
            print(f"No open, unassigned issues found in {args.repo}.")
            return
    else:
        issues = json.loads(SAMPLE.read_text(encoding="utf-8"))

    if args.method == "text":
        matches = text_matches(issues, args.skill, args.interest)
    else:
        matches = ranked_matches(issues, args.skill)
    if not matches:
        print("No matching open, unassigned issues. Try another skill.")
        return

    for match in matches:
        issue = match.issue
        if args.method == "text":
            detail = f"cosine {match.score:.3f}"
        else:
            count = len(match.shared)
            unit = "skill" if count == 1 else "skills"
            detail = f"score {match.score} = {count} {unit} + {match.beginner_bonus} beginner bonus"
        print(f"#{issue['number']} {issue['title']} [{', '.join(match.shared)}] ({detail})")
        if issue.get("url"):
            print(issue["url"])


if __name__ == "__main__":
    main()
