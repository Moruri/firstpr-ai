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

Only D07 and D10 had no suitable issue. Both received empty shortlists. The evaluator leaves the held-out set unscored.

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
