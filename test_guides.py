import base64
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError

from firstpr import load_guides, main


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
