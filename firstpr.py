"""Find issues and load project guides from the sample or a public repository."""

import argparse
import base64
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


def github_get(repo, endpoint):
    """Open a GitHub REST response for the caller to read and close."""
    request = Request(
        f"https://api.github.com/repos/{repo}/{endpoint}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "FirstPR"},
    )
    return urlopen(request, timeout=10)


@dataclass(frozen=True)
class Guide:
    name: str
    source: str
    text: str


@dataclass(frozen=True)
class GuideSection:
    source: str
    line: int
    heading: str
    text: str


def _prose_lines(lines):
    """Yield original line indices and text outside Markdown code examples."""
    fence = None
    for index, raw in enumerate(lines):
        line = raw.rstrip("\r\n")
        if fence:
            closing = line.rstrip().lstrip(" ")
            if (
                not line.startswith("    ")
                and closing.startswith(fence)
                and not closing.strip(fence[0])
            ):
                fence = None
            continue

        opening = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if opening:
            # Closing fences need the same character and at least the opening length.
            fence = opening[1]
            continue

        if not line.startswith(("    ", "\t")):
            yield index, line


def _headings(lines):
    """Yield the index, heading text and number of heading lines outside code fences."""
    underline = None
    for index, line in _prose_lines(lines):
        if index == underline:
            continue
        hashes = re.match(r" {0,3}#{1,6}(?=[ \t]|$)", line)
        if hashes:
            title = line[hashes.end():].rstrip()
            trimmed = title.rstrip("#")
            if trimmed.endswith((" ", "\t")):
                title = trimmed
            yield index, title.strip(), 1
        elif (
            line.strip()
            and index + 1 < len(lines)
            and re.fullmatch(r" {0,3}(?:=+|-+)[ \t]*", lines[index + 1].rstrip("\r\n"))
        ):
            underline = index + 1
            yield index, line.strip(), 2


def split_sections(guide):
    """Keep sections in file order, with one-based source lines and verbatim bodies."""
    lines = guide.text.splitlines(keepends=True)
    headings = list(_headings(lines))
    first = headings[0][0] if headings else len(lines)
    if any(line.strip() for line in lines[:first]):
        headings.insert(0, (0, "", 0))

    sections = []
    for position, (start, heading, width) in enumerate(headings):
        end = headings[position + 1][0] if position + 1 < len(headings) else len(lines)
        body = "".join(lines[start + width:end])
        sections.append(GuideSection(guide.source, start + 1, heading, body))
    return sections


_GUIDE_ALIASES = {
    "test": "testing", "tests": "testing", "pytest": "testing",
    "doc": "documentation", "docs": "documentation", "document": "documentation",
}
_COMMON_WORDS = set("a an and as at by for from in of on or the to with".split())


def _guide_terms(text):
    return {
        _GUIDE_ALIASES.get(word, word)
        for word in term_counts(text)
        if word not in _COMMON_WORDS
    }


def retrieve_section(issue, task, sections):
    """Return the best nonempty section for this task, or None without a match."""
    task_terms = _guide_terms(task)
    if not task_terms:
        return None
    topic = _guide_terms(issue["title"] + " " + (issue.get("body") or "")) - task_terms
    best = None
    best_score = None
    for section in sections:
        if not section.text.strip():
            continue
        heading = _guide_terms(section.heading)
        terms = heading | _guide_terms(section.text)
        if not task_terms <= terms:
            continue

        # Prefer issue-specific guidance, then a dedicated task heading.
        score = (len(topic & terms), task_terms <= heading, len(topic & heading))
        if best_score is None or score > best_score:
            best, best_score = section, score
    return best


_STEP_VERBS = (
    "add check create edit ensure follow install keep open put read review run "
    "set start test update use verify write"
).split()
_STEP_START = re.compile(
    r"^(?:for [^,]+,\s*)?(?:" + "|".join(_STEP_VERBS) + r")\b", re.IGNORECASE
)


def _guide_sentences(line):
    """Keep inline code intact and discard an unfinished code span."""
    start = 0
    delimiter = None
    for match in re.finditer(r"`+|(?<=[.!?])\s+", line):
        token = match[0]
        if token.startswith("`"):
            if delimiter is None:
                delimiter = token
            elif token == delimiter:
                delimiter = None
        elif delimiter is None:
            yield line[start:match.start()]
            start = match.end()
    if delimiter is None:
        yield line[start:]


def _guide_step(issue, task, section):
    """Pick one short, verbatim instruction from the retrieved section."""
    task_terms = _guide_terms(task)
    topic = _guide_terms(issue["title"] + " " + (issue.get("body") or "")) - task_terms
    # A task label or a shared verb like "add" cannot establish relevance.
    topic.difference_update(_STEP_VERBS)
    heading = _guide_terms(section.heading)
    best = None
    best_score = 0
    for _, line in _prose_lines(section.text.splitlines()):
        for sentence in _guide_sentences(line.strip()):
            sentence = re.sub(r"^(?:[-*+]|\d+\.)\s+", "", sentence)
            if len(sentence) > 240 or not _STEP_START.match(sentence):
                continue
            terms = _guide_terms(sentence)
            if not task_terms <= (heading | terms):
                continue
            score = len(topic & terms)
            if score > best_score:
                best, best_score = sentence, score
    return best


def starting_plan(issue, task, sections):
    """Draft a plain-text first step or a question, without contacting anyone."""
    number = issue["number"]
    lines = [f"#{number} {issue['title']}"]
    if issue.get("url"):
        lines.append(issue["url"])

    section = retrieve_section(issue, task, sections)
    step = _guide_step(issue, task, section) if section else None
    if step:
        lines.append(f'First step from the guide — “{step}”')
        lines.append(f"{section.heading or 'Guide'} — {section.source}#L{section.line}")
    else:
        lines.append("No matching step found in the project guides.")
        lines.append(
            f'Question for the maintainer — “Where should I start with {task} '
            f'for #{number}, and how can I verify the change?”'
        )
    return "\n".join(lines)


def fetch_guide(repo, endpoint):
    """Read the file returned by GitHub without following links in its contents."""
    with github_get(repo, endpoint) as response:
        record = json.load(response)
    if not isinstance(record, dict) or record.get("encoding") != "base64":
        raise ValueError("Expected a GitHub file with inline content")
    if not all(isinstance(record.get(key), str) for key in ("name", "html_url", "content")):
        raise ValueError("Invalid GitHub file metadata")
    if not record["name"].isprintable():
        raise ValueError("Invalid guide name")
    data = base64.b64decode("".join(record["content"].split()), validate=True)
    return Guide(record["name"], record["html_url"], data.decode("utf-8"))


def load_guides(repo=None):
    """Read the project README and an optional root contribution guide."""
    if repo is None:
        folder = SAMPLE.parent / "guides"
        return [
            Guide(name, f"examples/guides/{name}", (folder / name).read_text(encoding="utf-8"))
            for name in ("README.md", "CONTRIBUTING.md")
        ]

    readme = fetch_guide(repo, "readme")
    try:
        contributing = fetch_guide(repo, "contents/CONTRIBUTING.md")
    except HTTPError as error:
        if error.code != 404:
            raise
        error.close()
        return [readme]
    return [readme, contributing]


def fetch_issues(repo):
    """Keep the first available copy of each issue number in this repository."""
    issues = {}
    for page in range(1, MAX_PAGES + 1):
        with github_get(repo, f"issues?state=open&page={page}") as response:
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


def show_guides(repo):
    guides = load_guides(repo)
    for guide in guides:
        print(f"{guide.name} ({len(guide.text)} characters)")
    if len(guides) == 1:
        print("No CONTRIBUTING.md found at the repository root.")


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


def match_reason(match):
    """Explain the shared labels or words and score in both interfaces."""
    if isinstance(match, TextMatch):
        detail = f"cosine {match.score:.3f}"
    else:
        count = len(match.shared)
        unit = "skill" if count == 1 else "skills"
        detail = f"score {match.score} = {count} {unit} + {match.beginner_bonus} beginner bonus"
    return f"[{', '.join(match.shared)}] ({detail})"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Find available issues or load guides from the sample or a public repository."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--guides", action="store_true", help="List loaded project guides and their sizes."
    )
    mode.add_argument(
        "--skill",
        action="append",
        help="Skill to match against labels or text. Repeat for multiple skills.",
    )
    parser.add_argument(
        "--method", choices=("labels", "text"),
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
        help=f"Load public guides or search up to {MAX_PAGES} pages of open issues on GitHub.",
    )
    args = parser.parse_args(argv)
    if args.guides and (args.method or args.interest):
        parser.error("--method and --interest apply only to issue searches")
    if args.interest and args.method != "text":
        parser.error("--interest requires --method text")

    if args.guides or args.repo:
        resource = "guides" if args.guides else "issues"
        try:
            if args.guides:
                return show_guides(args.repo)
            issues = fetch_issues(args.repo)
        except HTTPError as error:
            with error:
                if error.code == 404 and args.guides:
                    parser.exit(1, f"Could not find a public README for {args.repo}.\n")
                if error.code == 404:
                    parser.exit(
                        1, f"Repository {args.repo} not found. Check the name and public access.\n"
                    )
                if is_rate_limited(error):
                    parser.exit(1, "GitHub rate limit reached. Try again later.\n")
                parser.exit(1, f"Could not fetch GitHub {resource}.\n")
        except ValueError:
            parser.exit(1, f"Could not read project {resource}.\n")
        except OSError as error:
            if not args.repo:
                parser.exit(1, "Could not read sample guides.\n")
            if isinstance(getattr(error, "reason", error), TimeoutError):
                parser.exit(1, "GitHub request timed out. Try again later.\n")
            parser.exit(1, f"Could not fetch GitHub {resource}.\n")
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
        print(f"#{issue['number']} {issue['title']} {match_reason(match)}")
        if issue.get("url"):
            print(issue["url"])


if __name__ == "__main__":
    main()
