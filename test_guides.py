import base64
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError

from firstpr import (
    SAMPLE, Guide, GuideSection, load_guides, main, retrieve_section, split_sections,
    starting_plan,
)


REPO = "demo/rows"
ROOT = f"https://api.github.com/repos/{REPO}/"
LINK = f"https://github.com/{REPO}/blob/stable/"


def github_file(name, text):
    record = {
        "name": name,
        "html_url": LINK + name,
        "encoding": "base64",
        "content": base64.encodebytes(text.encode()).decode(),
    }
    return io.BytesIO(json.dumps(record).encode())


def failure(status):
    return HTTPError(ROOT, status, "Error", {}, io.BytesIO())


@patch("firstpr.urlopen")
class GuideTests(unittest.TestCase):
    def test_sample_reads_both_files_offline(self, opener):
        readme, contributing = load_guides()
        self.assertEqual(readme.source, "examples/guides/README.md")
        self.assertIn("RowScope", readme.text)
        self.assertEqual(contributing.source, "examples/guides/CONTRIBUTING.md")
        self.assertIn("tests/test_reader.py", contributing.text)
        opener.assert_not_called()

    def test_public_guides_keep_text_and_source(self, opener):
        text = "# Résumé\n" + "Sample row. " * 10
        opener.side_effect = [
            github_file("Readme.md", text),
            github_file("CONTRIBUTING.md", "## Tests\nCheck CSV rows.\n"),
        ]
        readme, contributing = load_guides(REPO)
        self.assertEqual(readme.text, text)
        self.assertEqual(readme.source, LINK + "Readme.md")
        self.assertEqual(contributing.text, "## Tests\nCheck CSV rows.\n")
        self.assertEqual(contributing.source, LINK + "CONTRIBUTING.md")
        self.assertEqual(
            [call.args[0].full_url for call in opener.call_args_list],
            [ROOT + "readme", ROOT + "contents/CONTRIBUTING.md"],
        )
        for call in opener.call_args_list:
            self.assertEqual(call.kwargs["timeout"], 10)

    def test_missing_contribution_guide_keeps_public_readme(self, opener):
        opener.side_effect = [github_file("README.md", "Hello"), failure(404)]
        with redirect_stdout(io.StringIO()) as out:
            main(["--repo", REPO, "--guides"])
        self.assertEqual(
            out.getvalue(),
            "README.md (5 characters)\nNo CONTRIBUTING.md found at the repository root.\n",
        )

    def test_missing_readme_does_not_use_sample(self, opener):
        opener.side_effect = failure(404)
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as exit_status:
                main(["--guides", "--repo", REPO])
        self.assertEqual(exit_status.exception.code, 1)
        self.assertIn("public README", err.getvalue())
        self.assertEqual(out.getvalue(), "")
        opener.assert_called_once()

    def test_failed_second_request_is_not_a_missing_file(self, opener):
        for response, message in [
            (failure(429), "rate limit"),
            (TimeoutError(), "timed out"),
            (io.BytesIO(b'{"encoding":"none"}'), "Could not read project guides"),
        ]:
            with self.subTest(message=message):
                opener.side_effect = [github_file("README.md", "Hello"), response]
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                    with self.assertRaises(SystemExit) as exit_status:
                        main(["--guides", "--repo", REPO])
                self.assertEqual(exit_status.exception.code, 1)
                self.assertIn(message, err.getvalue())
                self.assertEqual(out.getvalue(), "")

    def test_guide_mode_rejects_search_flags_before_fetch(self, opener):
        for flags in (["--skill", "python"], ["--method", "text"], ["--interest", "csv"]):
            with self.subTest(flags=flags), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exit_status:
                    main(["--guides", "--repo", REPO, *flags])
                self.assertEqual(exit_status.exception.code, 2)
        opener.assert_not_called()


class SectionTests(unittest.TestCase):
    def test_repeated_headings_keep_distinct_locations_and_bodies(self):
        source = LINK + "README.md"
        guide = Guide("README.md", source, "## Tests\nUnit\n## Tests\nIntegration")
        self.assertEqual(split_sections(guide), [
            GuideSection(source, 1, "Tests", "Unit\n"),
            GuideSection(source, 3, "Tests", "Integration"),
        ])

    def test_no_heading_preserves_whole_file(self):
        text = "See #12.\r\n\r\n#12 is open.\r\n    # indented code"
        guide = Guide("README.md", "docs/README.md", text)
        self.assertEqual(split_sections(guide), [GuideSection(guide.source, 1, "", text)])

    def test_blank_file_has_no_sections(self):
        self.assertEqual(split_sections(Guide("README.md", "README.md", "  \n")), [])

    def test_preamble_and_adjacent_headings(self):
        text = "Intro\n\n# Résumé\n### C# ##\nDetails\n"
        guide = Guide("README.md", "README.md", text)
        self.assertEqual(split_sections(guide), [
            GuideSection(guide.source, 1, "", "Intro\n\n"),
            GuideSection(guide.source, 3, "Résumé", ""),
            GuideSection(guide.source, 4, "C#", "Details\n"),
        ])

    def test_underlined_titles_keep_original_line_numbers(self):
        text = "Setup\n=====\nInstall\n\nTesting\n-------\nRun tests"
        guide = Guide("README.md", "README.md", text)
        self.assertEqual(split_sections(guide), [
            GuideSection(guide.source, 1, "Setup", "Install\n\n"),
            GuideSection(guide.source, 5, "Testing", "Run tests"),
        ])

    def test_fenced_headings_stay_in_the_example(self):
        for marker in ("`", "~"):
            with self.subTest(marker=marker):
                example = f"{marker * 4}sh\n# comment\n{marker * 3}\n## example\n{marker * 5}\n"
                guide = Guide("README.md", "README.md", "# Setup\n" + example + "# Tests")
                self.assertEqual(split_sections(guide), [
                    GuideSection(guide.source, 1, "Setup", example),
                    GuideSection(guide.source, 7, "Tests", ""),
                ])

    def test_sample_sections_point_back_to_their_own_files(self):
        readme, contributing = load_guides()
        install = split_sections(readme)[1]
        testing = split_sections(contributing)[1]
        self.assertEqual((install.source, install.line, install.heading),
                         ("examples/guides/README.md", 5, "Installation"))
        self.assertEqual((testing.source, testing.line, testing.heading),
                         ("examples/guides/CONTRIBUTING.md", 3, "Testing the CSV reader"))
        self.assertIn("tests/test_reader.py", testing.text)
        self.assertNotIn("Documentation", testing.text)


class RetrievalTests(unittest.TestCase):
    def test_sample_issues_find_their_contribution_sections(self):
        issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
        sections = [s for guide in load_guides() for s in split_sections(guide)]
        cases = [
            (12, "testing", 3, "Testing the CSV reader"),
            (18, "documentation", 7, "Documentation"),
        ]
        for number, task, line, heading in cases:
            with self.subTest(number=number):
                issue = next(item for item in issues if item["number"] == number)
                result = retrieve_section(issue, task, sections)
                self.assertEqual(result.source, "examples/guides/CONTRIBUTING.md")
                self.assertEqual((result.line, result.heading), (line, heading))
                self.assertTrue(result.text.strip())

    def test_task_changes_the_result_for_the_same_issue(self):
        issue = {"title": "CSV imports"}
        docs = GuideSection("guide.md", 1, "Documentation", "Describe CSV imports.")
        tests = GuideSection("guide.md", 4, "Tests", "Check CSV imports.")
        self.assertIs(retrieve_section(issue, "TESTING", [docs, tests]), tests)
        self.assertIs(retrieve_section(issue, "docs", [tests, docs]), docs)

    def test_issue_body_disambiguates_repeated_headings(self):
        issue = {"title": "Add tests", "body": "Handle a blank CSV row"}
        other = GuideSection("guide.md", 1, "Testing", "Check CSV CSV CSV exports.")
        target = GuideSection("guide.md", 4, "Testing", "Check a blank CSV row.")
        self.assertIs(retrieve_section(issue, "test", [other, target]), target)

    def test_task_in_body_and_stable_ties(self):
        issue = {"title": "Search", "body": None}
        first = GuideSection("a.md", 1, "", "Run the search tests.")
        second = GuideSection("b.md", 1, "", "Run the search tests.")
        self.assertIs(retrieve_section(issue, "testing", [first, second]), first)

    def test_no_task_evidence_or_empty_body_returns_none(self):
        issue = {"title": "Add a test for a blank CSV row"}
        sections = [
            GuideSection("guide.md", 1, "Testing", "  "),
            GuideSection("guide.md", 3, "CSV", "Preview a blank CSV row."),
            GuideSection("guide.md", 5, "Contest", "Add a CSV row."),
        ]
        self.assertIsNone(retrieve_section(issue, "testing", sections))
        self.assertIsNone(retrieve_section(issue, "testing", []))
        self.assertIsNone(retrieve_section(issue, "  ", sections))

    def test_task_heading_breaks_equal_issue_overlap(self):
        issue = {"title": "CSV"}
        mention = GuideSection("a.md", 1, "Setup", "Install CSV tests.")
        focused = GuideSection("b.md", 1, "Testing", "Check CSV.")
        self.assertIs(retrieve_section(issue, "testing", [mention, focused]), focused)

    def test_multiword_task_needs_all_terms_across_heading_and_body(self):
        issue = {"title": "CSV import"}
        unit = GuideSection("a.md", 1, "Unit tests", "Check CSV import.")
        integration = GuideSection("a.md", 5, "Integration", "Run pytest on the CSV suite.")
        result = retrieve_section(issue, "integration testing", [unit, integration])
        self.assertIs(result, integration)


class StartingPlanTests(unittest.TestCase):
    def setUp(self):
        issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.issues = {issue["number"]: issue for issue in issues}
        self.sections = [s for guide in load_guides() for s in split_sections(guide)]

    def test_blank_row_plan_quotes_one_specific_sentence_and_cites_section(self):
        plan = starting_plan(self.issues[12], "testing", self.sections)
        step = (
            "For a blank row, put an empty line between two records "
            "and check that both records survive."
        )
        self.assertEqual(plan.splitlines(), [
            "#12 Add a test for a blank CSV row",
            f"First step from the guide — “{step}”",
            "Testing the CSV reader — examples/guides/CONTRIBUTING.md#L3",
        ])
        source = next(s for s in self.sections if s.heading == "Testing the CSV reader")
        self.assertIn(step, source.text)

    def test_documentation_plan_cites_both_public_sources(self):
        url = f"https://github.com/{REPO}/issues/18"
        issue = dict(self.issues[18], url=url)
        guide = Guide("CONTRIBUTING.md", LINK + "CONTRIBUTING.md",
                      "# Guide\n\n## Documentation\n- Keep installation steps in the README.")
        plan = starting_plan(issue, "docs", split_sections(guide))
        self.assertIn(url, plan.splitlines())
        self.assertIn("“Keep installation steps in the README.”", plan)
        self.assertIn(LINK + "CONTRIBUTING.md#L3", plan)

    def test_no_matching_section_suggests_a_question_without_a_fake_source(self):
        issue = dict(self.issues[12], url=f"https://github.com/{REPO}/issues/12")
        for sections in ([], self.sections):
            with self.subTest(empty=not sections):
                plan = starting_plan(issue, "benchmarking", sections)
                self.assertIn(issue["url"], plan)
                self.assertIn("No matching step", plan)
                self.assertIn("Question for the maintainer", plan)
                self.assertIn("benchmarking for #12", plan)
                self.assertIn("?", plan)
                self.assertNotIn("#L", plan)

    def test_task_heading_alone_does_not_provide_a_step(self):
        section = GuideSection("guide.md", 1, "Testing", "CSV tests are maintained here.")
        plan = starting_plan(self.issues[12], "testing", [section])
        self.assertIn("No matching step", plan)
        self.assertNotIn(section.text, plan)

    def test_overlong_instruction_is_not_cut_into_a_partial_quote(self):
        section = GuideSection("guide.md", 1, "Testing", "Add a test for " + "x" * 250)
        plan = starting_plan(self.issues[12], "testing", [section])
        self.assertIn("No matching step", plan)
        self.assertNotIn("xxx", plan)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        issues = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.issue = next(issue for issue in issues if issue["number"] == 12)

    def plan(self, markdown, task="testing"):
        guide = Guide("CONTRIBUTING.md", "guide.md", markdown)
        return starting_plan(self.issue, task, split_sections(guide))

    def test_missing_setup_command_does_not_invent_one(self):
        plan = self.plan("# Setup\nThe CSV reader needs Python 3.", "setup")
        self.assertEqual(plan.splitlines(), [
            "#12 Add a test for a blank CSV row",
            "No matching step found in the project guides.",
            "Question for the maintainer — “Where should I start with setup "
            "for #12, and how can I verify the change?”",
        ])

    def test_task_and_generic_verb_do_not_make_an_unrelated_guide_relevant(self):
        for text in ("Run the login tests.", "Add a toolbar icon."):
            with self.subTest(text=text):
                plan = self.plan("# Testing\n" + text)
                self.assertIn("No matching step", plan)
                self.assertNotIn(text, plan)
                self.assertNotIn("guide.md", plan)

    def test_only_the_relevant_prose_is_quoted(self):
        step = "Check that the CSV reader skips empty lines."
        markdown = (
            "# Testing\nAdd a release banner. " + step + " Review the marketing copy.\n"
            "## Releases\nRun the release checklist."
        )
        self.assertEqual(self.plan(markdown).splitlines(), [
            "#12 Add a test for a blank CSV row",
            f"First step from the guide — “{step}”",
            "Testing — guide.md#L1",
        ])

    def test_examples_cannot_supply_a_step_even_when_they_repeat_issue_words(self):
        for marker in ("```", "~~~"):
            with self.subTest(marker=marker):
                markdown = (
                    f"# Testing\n{marker}text\nRun a blank CSV row test in the example.\n"
                    f"{marker}\nCheck the CSV reader with empty lines."
                )
                plan = self.plan(markdown)
                self.assertIn("“Check the CSV reader with empty lines.”", plan)
                self.assertNotIn("example", plan)

    @patch("os.system")
    @patch("subprocess.Popen")
    def test_inline_command_is_quoted_verbatim_without_execution(self, popen, system):
        step = "Run `example-check --case blank` for the CSV row test."
        plan = self.plan("# Testing\n" + step)
        popen.assert_not_called()
        system.assert_not_called()
        self.assertEqual(plan.splitlines(), [
            "#12 Add a test for a blank CSV row",
            f"First step from the guide — “{step}”",
            "Testing — guide.md#L1",
        ])

    def test_inline_command_with_punctuation_stays_intact(self):
        step = "Run `example-check csv . --blank` for the row test."
        plan = self.plan("# Testing\n" + step + " Review the release notes.")
        self.assertIn(f"“{step}”", plan)
        self.assertNotIn("release notes", plan)

    def test_indented_code_alone_cannot_supply_a_step(self):
        plan = self.plan("# Testing\n\n    Run a blank CSV row test.")
        self.assertIn("No matching step", plan)
        self.assertNotIn("Run a blank", plan)

    def test_unclosed_inline_command_cannot_produce_a_partial_step(self):
        plan = self.plan("# Testing\nRun `example-check csv . --blank")
        self.assertIn("No matching step", plan)
        self.assertNotIn("example-check", plan)
