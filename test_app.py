"""Exercise the workshop form with Streamlit's offline test runner."""

import subprocess
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from firstpr import text_matches
from test_firstpr import github_page

if find_spec("streamlit"):
    from streamlit.testing.v1 import AppTest
else:
    AppTest = None


@unittest.skipIf(AppTest is None, "Install requirements-ui.txt for the Streamlit tests")
class FormTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()
        self.assertFalse(self.app.exception)

    def submit(self):
        self.app.button[0].click().run()
        self.assertFalse(self.app.exception)
        return [line.value for line in self.app.text]

    @patch("firstpr.urlopen")
    def test_default_profile_uses_offline_sample(self, opener):
        self.assertEqual(
            [(field.label, field.value) for field in self.app.text_input],
            [("Repository", ""), ("Skills", "python, pytest"), ("Interests (optional)", "")],
        )
        self.assertFalse(self.app.error)
        self.assertFalse(self.app.text)
        self.assertEqual(self.submit(), [
            "#12 Add a test for a blank CSV row",
            "Matching labels [python, pytest] (score 3 = 2 skills + 1 beginner bonus)",
        ])
        self.assertEqual(self.app.caption[-1].value, "Offline sample (8 fictional issues)")
        self.assertFalse(self.app.get("link_button"))
        opener.assert_not_called()

    def test_empty_skills_clear_results_and_explain_how_to_fix_it(self):
        self.assertTrue(self.submit())
        for value in ("", "   ", " , , "):
            with self.subTest(value=value):
                self.app.text_input[1].set_value(value)
                self.assertEqual(self.submit(), [])
                self.assertIn("Enter at least one skill", self.app.error[0].value)
                self.assertIn("python", self.app.error[0].value)
        self.app.text_input[1].set_value("docs")
        self.assertIn("#18 Correct the installation guide", self.submit())
        self.assertFalse(self.app.error)

    def test_top_three_match_cli_in_order_with_the_same_reasons(self):
        self.app.text_input[1].set_value("javascript, css")
        lines = self.submit()
        self.assertEqual([line.split()[0] for line in lines[::2]], ["#52", "#37", "#41"])
        self.assertEqual(len(lines), 6)
        rendered = [
            f"{title} {reason.removeprefix('Matching labels ')}"
            for title, reason in zip(lines[::2], lines[1::2])
        ]
        cli = subprocess.run(
            [sys.executable, "-m", "firstpr", "--skill", "javascript", "--skill", "css"],
            cwd=Path(__file__).parent, text=True, capture_output=True, check=True,
        )
        self.assertEqual(rendered, cli.stdout.splitlines())

    @patch("firstpr.urlopen")
    def test_public_search_uses_fixture_and_links_only_the_eligible_issue(self, opener):
        opener.return_value = github_page()
        self.app.text_input[0].set_value(" Demo-Team/first_pr.ai ")
        self.app.text_input[1].set_value(" Python , , docs ")
        self.assertEqual(self.submit(), [
            "#73 Explain how to read a CSV header",
            "Matching labels [python] (score 2 = 1 skill + 1 beginner bonus)",
        ])
        opener.assert_called_once()
        self.assertIn("/repos/Demo-Team/first_pr.ai/issues?", opener.call_args.args[0].full_url)
        link, = self.app.get("link_button")
        self.assertEqual(link.proto.url, "https://github.com/Demo-Team/first_pr.ai/issues/73")

    @patch("firstpr.text_matches", wraps=text_matches)
    def test_interests_switch_to_text_ranking_and_keep_phrases(self, rank):
        self.app.text_input[1].set_value(" csv , ")
        self.app.text_input[2].set_value(" blank row, ")
        self.assertEqual(self.submit(), [
            "#12 Add a test for a blank CSV row",
            "Shared words [csv, blank, row] (cosine 0.588)",
        ])
        self.assertEqual(rank.call_args.args[1:], (["csv"], ["blank row"]))

    @patch("firstpr.fetch_issues")
    def test_external_title_is_plain_text_and_untrusted_link_is_omitted(self, fetch):
        title = "[Example](https://example.invalid)"
        fetch.return_value = [{
            "number": 8, "title": title, "state": "open", "assigned": False,
            "labels": ["python"], "url": "https://github.com.example.invalid/issues/8",
        }]
        self.app.text_input[0].set_value("demo/rows")
        self.assertEqual(self.submit()[0], f"#8 {title}")
        self.assertFalse(self.app.get("link_button"))

    def test_bad_repository_shows_the_expected_format(self):
        self.app.text_input[0].set_value("owner/name/issues")
        self.assertEqual(self.submit(), [])
        self.assertIn("owner/name", self.app.error[0].value)
