# FirstPR · 30 days to a working demo

Help a new contributor choose a first issue in a public GitHub repository. Start with a question a mentor can ask during a workshop.

> I know Python and pytest. Which open issue could I start with, why is it a good fit, and what should I try first?

A good result shows up to three issue links, the reason each one fits and a concrete first step backed by the project's own documentation. Returning zero is fine. A label is a clue about difficulty, never a promise of how long an issue will take.

## Milestone 1 · Find an issue offline

**Demo on Day 05** — A Python beginner gets one useful recommendation and can explain why it won.

- [ ] **Day 01 · Make the first match.** Copy the sample below into `examples/issues.json`. Write a small Python CLI using the standard library. Show open, unassigned issues tagged with the requested skill. Test that `python -m firstpr --skill python` prints only #12 with the sample.
- [ ] **Day 02 · Handle messy inputs.** Trim spaces, ignore letter case and handle missing labels. Test that `" Python "` gives the same result as `"python"` and that an unlabeled issue never crashes the program.
- [ ] **Day 03 · Support several skills.** Accept repeated skill flags. Match any of them, show shared labels and return each issue once. Test Python plus pytest against #12.
- [ ] **Day 04 · Rank the matches.** Add four eligible examples. Award one point per matched skill and one for a good-first-issue label. Break ties by ascending issue number. Verify the top three stay the same when you shuffle the input.
- [ ] **Day 05 · Explain the shortlist.** Show the score breakdown beside every title. Include a clear empty result for an unknown skill. Verify both cases and add the two demo commands to the README.

<details>
<summary>Day 01 sample · fictional issues</summary>

```json
[
  {"number":12,"title":"Add a test for a blank CSV row","state":"open","assigned":false,"labels":["python","pytest","good first issue"]},
  {"number":18,"title":"Correct the installation guide","state":"open","assigned":false,"labels":["docs"]},
  {"number":21,"title":"Improve Python error messages","state":"closed","assigned":false,"labels":["python"]},
  {"number":25,"title":"Test the CSV reader","state":"open","assigned":true,"labels":["python","pytest"]}
]
```

</details>

## Milestone 2 · Read a public repository

**Demo on Day 10** — Switch between an offline sample and a public repository without changing the ranking code.

- [ ] **Day 06 · Accept a repository.** Add a `--repo owner/name` option. Parse it separately from ranking. Test a valid name, an empty name and a path with extra segments.
- [ ] **Day 07 · Fetch one page.** Read public issues using GitHub's REST API. Convert each response to the local format and retain its link and description. Test with a saved synthetic response and a simulated timeout.
- [ ] **Day 08 · Filter the right records.** Drop pull requests, closed issues and items with any assignee. Verify that only a genuine open, unassigned issue survives a mixed response.
- [ ] **Day 09 · Read more than one page.** Fetch at most three pages, deduplicate by issue number within the repo and flag truncated results. Test a duplicate crossing a page boundary.
- [ ] **Day 10 · Make failures clear.** Distinguish a missing repository, a rate limit and a valid empty list. Test all three. Add a demo command for a public project and a second command that works offline.

## Milestone 3 · Measure whether ranking improves

**Demo on Day 15** — Answer “Does reading the issue description help?” with a reproducible comparison.

- [ ] **Day 11 · Build an evaluation set.** Create 20 fictional contributor profiles paired with candidate issues and expected suitable IDs. Include a skill mentioned only in the body and a misleading title. Reserve 10 cases for a final check before tuning anything.
- [ ] **Day 12 · Score the baseline.** For cases with a suitable issue, count how often the first three results contain at least one suitable ID. Report the numerator and denominator. Score empty-result cases separately. Verify both calculations by hand on small examples.
- [ ] **Day 13 · Search the text.** Compare a profile's skills and interests with titles and descriptions using TF-IDF and cosine similarity. Test a useful match that lacks a language label. Keep the label method available.
- [ ] **Day 14 · Compare ranking methods.** Try a combined score on the 10 development cases. Test that text relevance cannot bring back closed or assigned issues. Record one case where each method struggles.
- [ ] **Day 15 · Run the held-out comparison.** Freeze the settings and evaluate all methods on the other 10 cases. Put the actual counts, one failure example and a default-method decision in the README. Describe the limits of this small synthetic sample.

## Milestone 4 · Give a credible first step

**Demo on Day 20** — A contributor can trace a suggested first step back to a real section of the project's guide.

- [ ] **Day 16 · Load project guides.** Read a sample README and contribution guide. Support public copies from the selected project through the existing data layer. Test a project with no contribution guide.
- [ ] **Day 17 · Keep references.** Split Markdown into sections while retaining source links and heading text. Test repeated headings and a file with no headings.
- [ ] **Day 18 · Find useful instructions.** Retrieve the section most relevant to the selected issue and a task such as testing or documentation. Verify a test issue finds the testing section in a fixture.
- [ ] **Day 19 · Draft a starting plan.** Build a short template from the issue and a relevant guide excerpt. Include source links. If the guide has no matching step, say so and suggest a question for the maintainer. Test both paths.
- [ ] **Day 20 · Check the evidence.** Test a guide with no setup command, an irrelevant guide and a guide containing unrelated instructions. Confirm the app quotes only relevant source text and never invents or runs a command.

## Milestone 5 · Make a workshop demo

**Demo on Day 25** — A mentee can go from a skill list to a justified issue choice in a browser.

- [ ] **Day 21 · Build a Streamlit form.** Add fields for a repository, skills and interests. Default to the offline example. Verify empty skills trigger a useful message.
- [ ] **Day 22 · Show the top three.** Display issue titles, links when available and match reasons. Verify the interface agrees with the CLI for one shared input.
- [ ] **Day 23 · Open the starting plan.** Let the user expand an issue to see the first step and source. Check that switching issues changes the cited evidence.
- [ ] **Day 24 · Handle interruptions.** Add visible loading, retry and empty-result states. Simulate a failed second search and confirm it does not show the first search's matches as new results.
- [ ] **Day 25 · Test the workshop flow.** Add a repeatable browser or Streamlit test from entering skills to reading a cited step. Write a 60-second walkthrough that a mentor can use offline.

## Milestone 6 · Prepare a portfolio release

**Demo on Day 30** — Someone starting with a fresh checkout can run the demo, reproduce the ranking comparison and explain a known limitation.

- [ ] **Day 26 · Reproduce the environment.** Record Python and package versions. Verify the CLI, tests and demo startup in a clean environment. Document a single setup path.
- [ ] **Day 27 · Automate checks.** Add a GitHub Actions workflow for the offline tests. Run its test command locally and validate the workflow structure. Separate local results from any later hosted run.
- [ ] **Day 28 · Package the app.** Add a Dockerfile and a documented local run command. Build the image and verify the sample app responds. If Docker is unavailable, leave the build check pending.
- [ ] **Day 29 · Write the case study.** Show one successful recommendation, one failure and the measured ranking comparison. Verify every number against the evaluation output. Include a screenshot or exact CLI output.
- [ ] **Day 30 · Rehearse the release.** Run the documented demo from a clean copy, rerun the evaluation and prepare release notes with known limits. Leave tagging, publishing and any cloud deployment for the owner to decide.
