# FirstPR

Find open GitHub issues that match your skills and get a first step from the project’s contribution guide.

> I know Python and pytest. Which issue could I start with?

## Milestone 1 demo · Find an issue offline

Run from the repository root with Python 3. No third-party packages or GitHub credentials are needed.

```sh
python -m firstpr --skill python
```

```text
#12 Add a test for a blank CSV row [python] (score 2 = 1 skill + 1 beginner bonus)
```

Issue #12 earns one point for matching Python and one for its `good first issue` label. The score explains the ranking. It does not estimate how long the task will take.

### An unknown skill

```sh
python -m firstpr --skill rust
```

```text
No matching open, unassigned issues. Try another skill.
```

The sample has no Rust issue. An empty search exits successfully.

### Matching rules

The matcher checks whole labels in [the sample data](examples/issues.json). It ignores capitalization and surrounding whitespace on both the skill and the label. For example, `python -m firstpr --skill " Python "` also returns only #12.

Only open, unassigned issues with a matching label appear. Unlabeled issues are skipped, and blank skills are ignored. Try `--skill docs` to find the documentation issue.

The offline sample contains eight fictional issues. Only #12 is open, unassigned and tagged with Python. Issue #21 is closed and #25 already has a contributor.

### Search with several skills

Repeat `--skill` to find issues matching **any** requested skill. Each issue appears once. Brackets show the matching labels in the order you requested them.

```sh
python -m firstpr --skill python --skill pytest
```

```text
#12 Add a test for a blank CSV row [python, pytest] (score 3 = 2 skills + 1 beginner bonus)
```

Try replacing `pytest` with `docs` to see both #12 and #18, each with its own matching label.

### Rank the top three

Each distinct matching skill earns one point. A matching issue with the `good first issue` or `good-first-issue` label earns one extra point. Higher scores come first. The lower issue number wins a tie.

```sh
python -m firstpr --skill javascript --skill css
```

```text
#52 Show a loading indicator during search [javascript, css] (score 3 = 2 skills + 1 beginner bonus)
#37 Keep the active filter visible [javascript, css] (score 2 = 2 skills + 0 beginner bonus)
#41 Improve keyboard focus contrast [css] (score 2 = 1 skill + 1 beginner bonus)
```

Four issues qualify. Issues #37 and #41 tie at two points, so #37 comes first. Issue #31 earns one point and falls outside the top three.

Run the offline tests with `python -m unittest -v`.

## Milestone 2 demo · Switch between GitHub and the offline sample

Search the public FirstPR repository with an internet connection. Pass the owner and repository name separated by one slash. Omit the GitHub URL and any extra path such as `/issues`.

```sh
python -m firstpr --repo Moruri/firstpr-ai --skill python
```

Run the same search offline by omitting `--repo`. Both commands use the same ranking rules. The sample returns only #12. Live results depend on current issues and labels.

```sh
python -m firstpr --skill python
```

| Repository search outcome | What to do | Exit code |
| --- | --- | --- |
| Repository not found | Check the spelling and whether the repository is public. | 1 |
| GitHub rate limit reached | Wait before trying again. | 1 |
| No open, unassigned issues found | The search succeeded. Try a different repository. | 0 |
| Available issues exist but no labels match | Try a different skill. | 0 |

Failures go to standard error. A failed request never substitutes sample issues.

With `--repo`, FirstPR reads up to three pages of GitHub results. It skips pull requests, closed issues and issues with one or more assignees before ranking the remaining issues. Each match includes its GitHub link. FirstPR keeps the description for later use.

If an issue appears on multiple pages, FirstPR keeps the first eligible copy of its number within that repository. If GitHub lists another page after page three, FirstPR prints `Results truncated after 3 pages.` to standard error. The shortlist covers only the pages searched.

Each request uses a 10-second timeout. A timeout exits with code 1 and leaves the shortlist empty.

To reproduce the repository search offline, run the test below. It uses a [fictional GitHub response](tests/fixtures/github_issues.json) containing five records. Only #73 is an open, unassigned issue, so the CLI shows just that issue and its link.

```sh
python -m unittest -v test_firstpr.FirstPRTests.test_repo_ranks_saved_page_without_showing_sample_issues
```

To check pagination offline, run these tests. The first places issue #73 on two pages and adds #91 on the second. The second checks the warning with and without a fourth page.

```sh
python -m unittest -v test_firstpr.FirstPRTests.test_duplicate_across_pages test_firstpr.FirstPRTests.test_three_page_limit_warns_only_if_more_results_exist
```

## Milestone 3 · Evaluation data

Each fictional profile considers every issue in its own file. The [development set](evaluation/development.json) has 10 profiles and 16 candidate issues. A separate [held-out set](evaluation/held_out.json) has 10 different profiles and 16 different issues. Use only development cases to tune ranking. Reserve the held-out cases for the final comparison after the settings are fixed.

Use `skills` and `interests` as the contributor input. The `expected_ids` list contains the issue numbers judged suitable for that profile, and `reason` explains the choice. Keep both fields out of ranking inputs. An empty list means no available task fits. These judgments are fictional and may differ from a real contributor's preferences.

For example, D01 asks for pytest experience with CSV imports. Issue #101 mentions pytest only in its description. In D02, #102 has Python in the title but requires a CSS fix. The installation walkthrough in #103 fits the profile.

Check the file structure, split and expected IDs offline without scoring either set.

```sh
python -m unittest -v test_evaluation_data
```

### Score the label baseline

Run this offline from the repository root. The label matcher uses only each profile's skills. The evaluator compares the returned issue numbers with the expected IDs after ranking.

```sh
python -m evaluate
```

```text
Label baseline on development profiles
Top-three hits: 5/8
Correct empty shortlists: 2/2
```

Of the eight profiles with a suitable issue, D03, D04, D06, D08 and D09 had at least one in the top three. D08 counts once even though both #110 and #113 appeared. D01 returned nothing and counts as a miss because #101 was suitable.

Only D07 and D10 had no suitable issue. Both received empty shortlists. This baseline command reads only the development set.

To check the arithmetic by hand, see [the six example profiles](test_evaluate.py). Two of four positive cases succeed, including a third-place hit. A fourth-place match and an empty prediction miss. Of the other two cases, one correctly returns nothing and one returns an unwanted issue.

### Search titles and descriptions

The offline sample has no `csv` label. Try the default label search, then search the issue text with an interest in blank rows.

```sh
python -m firstpr --skill csv
python -m firstpr --method text --skill csv --interest "blank row"
```

The label search returns no matches. Text search finds the words in the title of #12.

```text
#12 Add a test for a blank CSV row [csv, blank, row] (cosine 0.588)
```

Use `--method text` with the sample or with `--repo`. Repeat `--skill` and `--interest` to add more terms. The default `--method labels` uses skills alone.

Text search weights words using TF-IDF, giving more weight to words that occur in fewer available issues. It ranks by cosine similarity between the profile and each title plus description. Brackets show shared words. Only issues with a shared word qualify, and lower issue numbers break ties. A score measures word overlap and can miss synonyms.

For a description-only match, run `python -m unittest -v test_text_search`. The D01 test finds #101 first because its description mentions pytest and CSV, even though its only label is `testing`.

### Compare ranking methods on development profiles

Run the offline comparison to see each shortlist in rank order and the counts below.

```sh
python -m evaluate --compare
```

| Method | Suitable issue in top three | Correct empty shortlist |
| --- | --- | --- |
| Labels | 5/8 | 2/2 |
| Text | 8/8 | 2/2 |
| Combined | 8/8 | 2/2 |

The experiment gives equal weight to text cosine similarity and normalized label points. Divide the label score by the number of distinct nonblank skills plus one for the possible beginner bonus. A missing signal contributes zero. Both methods exclude closed and assigned issues. Combine all matching candidates before taking the top three, breaking ties by lower issue number.

A top-three hit can still include a poor suggestion. Here are three examples from the fictional development set.

- **Labels, D01.** Issue #101 mentions pytest in the description but has only a testing label. Label search returned nothing.
- **Text, D06.** The contributor wants screen reader support. Text ranked the relevant #107 first, then included translation task #106 because its title mentions a welcome screen.
- **Combined, D03.** The CSS label and beginner bonus pushed hero image #116 ahead of keyboard focus fix #104. Text alone ranked #104 first.

The `--compare` command uses only the ten development profiles.

## Milestone 3 demo · Does reading the issue description help?

Run the three methods offline on the [10 held-out profiles and 16 candidate issues](evaluation/held_out.json).

```sh
python -m evaluate --held-out
```

The report lists the expected IDs and each ranked shortlist before the totals. We kept the [Day 14 settings](https://github.com/Moruri/firstpr-ai/commit/647714434917315c049846df57b6497b3362febb) fixed, including the top-three cutoff, eligibility rules, TF-IDF weights calculated from available issues and equal weighting of normalized labels and text in the combined score.

| Method | Suitable issue in top three | Correct empty shortlist |
| --- | --- | --- |
| Labels | 4/8 | 2/2 |
| Text | 8/8 | 1/2 |
| Combined | 8/8 | 1/2 |

**Descriptions helped in H06.** The open checkout test #206 mentions Playwright only in its description. Its labels are `testing` and `web`. The Playwright-labeled issue #209 is closed. Labels returned nothing, while text and combined ranking both found #206.

**A shared word misled both text-based methods in H03.** The contributor wanted Kotlin calendar notifications. The reminder task #210 was already assigned. The word “calendar” brought back keyboard help #208 and release notes #216. Neither task involved Kotlin. Labels correctly returned nothing.

**Default decision.** Keep `--method labels` as the default for contributors who want an explicit skill match. Use `--method text` to discover tasks with missing skill labels. The combined score tied text on both counts and remains an evaluation experiment.

Only eight fictional profiles had a suitable issue and only two had none. One error changes the empty-result rate by 50 percentage points. A hit can include unrelated suggestions, and these counts cannot predict real contributor outcomes. Text also uses titles and interests, so the comparison does not isolate the effect of descriptions alone.

## Milestone 4 · Load project guides

Run this offline to load the fictional RowScope [README](examples/guides/README.md) and [contribution guide](examples/guides/CONTRIBUTING.md) that accompany the sample issues.

```sh
python -m firstpr --guides
```

FirstPR lists each file and its character count. It treats the contents as text and never runs commands from a guide. Use `--guides` on its own or with `--repo`. Issue searches make no extra requests for guides.

```sh
python -m firstpr --guides --repo Moruri/firstpr-ai
```

For a public project, FirstPR reads GitHub's README and looks for `CONTRIBUTING.md` at the repository root on the default branch. If that file is missing, you still get the README and a notice. A missing README, rate limit or unreadable file produces an error. Both files must be UTF-8 text included in GitHub's file responses.

### Trace a section to its guide

Run this offline from the repository root to list the six sample sections in file order.

```sh
python - <<'PY'
from firstpr import load_guides, split_sections

for guide in load_guides():
    for section in split_sections(guide):
        print(section.source, section.line, section.heading)
PY
```

For example, `examples/guides/CONTRIBUTING.md 3 Testing the CSV reader` points to [line 3 of the contribution guide](examples/guides/CONTRIBUTING.md#L3). Each section keeps the original file path or GitHub URL, its one-based starting line, heading and body text. Repeated headings stay separate. Introductory text and files without headings use an empty heading.

The splitter recognizes one to six leading hashes and single-line titles underlined with `=` or `-`. It skips headings inside fenced code blocks and leaves inline Markdown in the heading text.

### Find a guide section for a task

Use the selected issue and a task to search the loaded sections. This offline example looks up a test for a blank CSV row and a correction to the installation guide.

```sh
python - <<'PY'
import json
from firstpr import SAMPLE, load_guides, retrieve_section, split_sections

issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
sections = [s for guide in load_guides() for s in split_sections(guide)]
for number, task in [(12, "testing"), (18, "documentation")]:
    issue = next(item for item in issues if item["number"] == number)
    section = retrieve_section(issue, task, sections)
    print(number, section.source, section.line, section.heading)
PY
```

```text
12 examples/guides/CONTRIBUTING.md 3 Testing the CSV reader
18 examples/guides/CONTRIBUTING.md 7 Documentation
```

For #18, the README describes installation. The contribution guide explains how to **document** installation changes. The task helps FirstPR choose the latter.

`retrieve_section` skips empty bodies and requires all task terms in the heading or body. It ignores case and common connecting words, and groups terms such as `tests` and `pytest` with `testing`, and `docs` with `documentation`. If no section qualifies, it returns `None`.

Among qualifying sections, the most distinct words shared with the issue title and description win, excluding the task terms. Ties favor the task in the heading, then more shared issue words in the heading, then the first section in input order. A generic task section can still win when no issue-specific words match.

### Draft a starting plan

Run this offline to compare a plan for fictional issue #12 with the same request when no guides are available.

```sh
python - <<'PY'
import json
from firstpr import SAMPLE, load_guides, split_sections, starting_plan

issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
issue = next(item for item in issues if item["number"] == 12)
sections = [s for guide in load_guides() for s in split_sections(guide)]
print(starting_plan(issue, "testing", sections))
print(starting_plan(issue, "testing", []))
PY
```

With the sample guides, the plan quotes [Testing the CSV reader](examples/guides/CONTRIBUTING.md#L3).

> For a blank row, put an empty line between two records and check that both records survive.

With no matching step, the plan says so and suggests a question you can ask.

> Where should I start with testing for #12, and how can I verify the change?

`starting_plan` returns plain text. It includes the issue URL when available and cites the selected guide section by file path or URL and starting line. It never sends the question or runs guide commands.

The template looks for a single instruction of at most 240 characters in the retrieved section. It recognizes common English action verbs and favors sentences sharing words with the issue. It can miss instructions that wrap across lines or use unfamiliar wording.

## Milestone 4 demo · Trace a first step to its source

A contributor knows Python and pytest. Which issue can they start with, and where does the project explain the first step? Run this offline from the repository root.

```sh
python - <<'PY'
import json
from firstpr import SAMPLE, load_guides, matching_issues, split_sections, starting_plan

issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
issue, = matching_issues(issues, ["python", "pytest"])
sections = [s for guide in load_guides() for s in split_sections(guide)]
print(starting_plan(issue, "testing", sections))
PY
```

```text
#12 Add a test for a blank CSV row
First step from the guide — “For a blank row, put an empty line between two records and check that both records survive.”
Testing the CSV reader — examples/guides/CONTRIBUTING.md#L3
```

Open [Testing the CSV reader](examples/guides/CONTRIBUTING.md#L3) in the fictional RowScope guide. The heading starts on line 3. The second sentence on line 5 is the exact quote. It tells you what input to try and what to check.

A section may match the task while its instructions describe a different issue. FirstPR requires the quoted sentence to share an issue term beyond the task and common action verbs. It skips fenced and indented code examples. Inline commands stay in the quoted text and are never executed. Word overlap can still miss a paraphrase or select a misleading sentence, so check the linked source.

Run `python -m unittest -v test_guides.EvidenceTests` to check missing setup instructions, unrelated text and command handling. When no step qualifies, the plan suggests a question instead of guessing a command.

## Milestone 5 · Find issues in Streamlit

Install the optional Streamlit dependency and launch the form from the repository root.

```sh
python -m pip install -r requirements-ui.txt
python -m streamlit run app.py
```

Open the local URL shown in your terminal. Leave **Repository** and **Interests** blank and select **Find issues**. The default skills `python, pytest` match only #12 in the offline sample. Each result shows its title, matching labels and score breakdown.

- To compare the top three with the CLI, enter `javascript, css` in **Skills**. Both interfaces return #52, #37 and #41 in that order. Run `python -m firstpr --skill javascript --skill css` to check the scores.
- Adding **Interests** switches to text search across titles and descriptions. Separate entries with commas. Try `csv` in **Skills** and `blank row` in **Interests**. Issue #12 matches all three words, with cosine similarity 0.588.
- To search a public repository, enter `Moruri/firstpr-ai` in **Repository**. This makes a GitHub request. When an issue has a GitHub link, use **View #… on GitHub** to open it. Fictional issues have no links.
- Clear **Skills** and submit again. The results disappear and the form asks for at least one skill, with examples.

Run `python -m unittest -v test_app` to exercise the form offline, including a saved GitHub response and a comparison against the CLI. Without Streamlit, the form tests are skipped and the CLI still works with the Python standard library.

## Build plan

Each milestone ends in a demo. Follow the [daily checklist](ROADMAP.md) for the acceptance checks and the sample data.

| Days | Demo |
| --- | --- |
| 01–05 | Rank available issues from an offline sample |
| 06–10 | Read public repository issues and handle API errors |
| 11–15 | Measure whether text matching improves the top three |
| 16–20 | Link a suggested first step to a contribution guide |
| 21–25 | Walk through an issue choice in Streamlit |
| 26–30 | Reproduce the demo and evaluation from a clean checkout |

## How to review a change

Read the change and predict one edge case. Run the demo and tests, then add an example of your own before merging. A checked box in a working copy means its acceptance check passed. It does not record a merge or a release.

## License

[MIT](LICENSE)
