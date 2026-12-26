"""Tests for the exit status and default destination of extract_fiasse_sections.py."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_fiasse_sections as fiasse  # noqa: E402


class TestMain(unittest.TestCase):
    def test_missing_sections_give_a_non_zero_exit(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "framework.md"
            source.write_text("# Not the framework\n", encoding="utf-8")
            argv = ["x", str(source), str(Path(temp) / "out")]
            err = io.StringIO()
            with mock.patch.object(sys, "argv", argv), contextlib.redirect_stderr(err), \
                    self.assertRaises(SystemExit) as stop:
                fiasse.main()
            self.assertIn("not found", str(stop.exception))

    def test_usage_names_the_plugin_folder_as_default(self):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x"]), contextlib.redirect_stdout(out), \
                self.assertRaises(SystemExit):
            fiasse.main()
        self.assertIn("default: plugins/code-security-skills/data/fiasse", out.getvalue())


if __name__ == "__main__":
    unittest.main()
