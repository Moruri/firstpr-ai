"""Exercise the workshop form with Streamlit's offline test runner."""

import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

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
            "Repository: Offline sample (8 fictional issues)",
            "Skills: python, pytest",
            "Interests: Any",
        ])
        opener.assert_not_called()

    def test_empty_skills_clear_preview_and_explain_how_to_fix_it(self):
        self.assertTrue(self.submit())
        for value in ("", "   ", " , , "):
            with self.subTest(value=value):
                self.app.text_input[1].set_value(value)
                self.assertEqual(self.submit(), [])
                self.assertIn("Enter at least one skill", self.app.error[0].value)
                self.assertIn("python", self.app.error[0].value)
        self.app.text_input[1].set_value("docs")
        self.assertIn("Skills: docs", self.submit())
        self.assertFalse(self.app.error)

    @patch("firstpr.urlopen")
    def test_custom_preview_keeps_multiword_interests_without_fetching(self, opener):
        self.app.text_input[0].set_value(" Moruri/firstpr-ai ")
        self.app.text_input[1].set_value(" Python , , docs ")
        self.app.text_input[2].set_value(" data science, CSV, ")
        self.assertEqual(self.submit(), [
            "Repository: Moruri/firstpr-ai",
            "Skills: Python, docs",
            "Interests: data science, CSV",
        ])
        opener.assert_not_called()

    def test_bad_repository_shows_the_expected_format(self):
        self.app.text_input[0].set_value("owner/name/issues")
        self.assertEqual(self.submit(), [])
        self.assertIn("owner/name", self.app.error[0].value)
