import base64
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError

from firstpr import (
    SAMPLE, Guide, GuideSection, load_guides, main, retrieve_section, split_sections,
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
