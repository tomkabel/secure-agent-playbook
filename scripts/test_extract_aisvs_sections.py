"""Tests for extract_aisvs_sections.py — run via: python scripts/test_extract_aisvs_sections.py -v"""
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_aisvs_sections import REQUIREMENT_RE, extract, main, parse_chapter

CHAPTER = textwrap.dedent("""\
    # C2 Input Validation

    ## Control Objective

    Objective text.

    ---

    ## C2.1 Prompt Injection Defenses

    Intro.

    | # | Description | Level |
    | :--: | --- | :---: |
    | **2.1.1** | **Verify that** first. | 1 |
    | **2.1.2** | **Verify that** second. | 3 |

    ---

    ## 2.2 Content Screening

    | # | Description | Level |
    | :--: | --- | :---: |
    | **2.2.1** | **Verify that** third. | 2 |
    | **2.2.2** | Requirement removed. | |

    ---

    ## References

    * A reference.
    """)

FIRST = textwrap.dedent("""\
    # C1 Training Data

    ## C1.1 Origin

    | # | Description | Level |
    | :--: | --- | :---: |
    | **1.1.1** | **Verify that** origin. | 1 |
    """)


def requirements(paths):
    found = set()
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            row = REQUIREMENT_RE.match(line)
            if row:
                found.add(row.groups())
    return found


class TestParseChapter(unittest.TestCase):
    def test_sections_and_requirements(self):
        chapter = parse_chapter(CHAPTER)
        self.assertEqual((chapter["number"], chapter["title"]), (2, "Input Validation"))
        self.assertEqual([s["id"] for s in chapter["sections"]], ["C2.1", "C2.2"])
        self.assertEqual(chapter["sections"][0]["requirements"][1], ("2.1.2", "**Verify that** second.", 3))
        self.assertNotIn("References", chapter["sections"][1]["body"])

    def test_requirement_rows_allow_optional_spacing(self):
        chapter = parse_chapter(CHAPTER.replace("| **", "|  **").replace("|  **2.1.2", "|**2.1.2"))
        self.assertEqual([len(s["requirements"]) for s in chapter["sections"]], [2, 1])

    def test_no_sections(self):
        with self.assertRaisesRegex(ValueError, "no sections matched"):
            parse_chapter("# C2 Input Validation\n\n### C2.1 Changed heading level\n")

    def test_bad_row_is_not_dropped(self):
        with self.assertRaisesRegex(ValueError, "unreadable requirement row"):
            parse_chapter(CHAPTER.replace("| **2.2.1** | **Verify that** third. | 2 |",
                                          "|  **2.2.1** | **Verify that** third. | two |"))


class TestExtract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "en"
        self.dest = self.root / "out"
        self.source.mkdir()
        self.dest.mkdir()
        (self.source / "0x00-Header.yaml").write_text('subtitle: "Version 1.01"\n', encoding="utf-8")
        (self.source / "0x10-C01-A.md").write_text(FIRST, encoding="utf-8")
        (self.source / "0x10-C02-B.md").write_text(CHAPTER, encoding="utf-8")

    def test_requirement_set_matches_source(self):
        paths = extract(self.source, self.dest, "abc123")
        self.assertEqual(requirements(paths), requirements(self.source.glob("0x10-*.md")))
        self.assertEqual(len(requirements(paths)), 4)
        text = (self.dest / "C2.1.md").read_text(encoding="utf-8")
        self.assertIn('aisvs_chapter: "C2 Input Validation"\naisvs_version: "1.01"\nlevels: [1, 3]\nrequirement_count: 2\n', text)
        index = (self.dest / "README.md").read_text(encoding="utf-8")
        self.assertIn("`abc123`", index)
        self.assertIn("| All | | | 2 | 1 | 1 | 4 |", index)

    def test_stale_sections_removed_and_output_stable(self):
        (self.dest / "C13.1.md").write_text("old", encoding="utf-8")
        (self.dest / "notes.md").write_text("keep", encoding="utf-8")
        extract(self.source, self.dest, "abc123")
        first = {p.name: p.read_bytes() for p in self.dest.iterdir()}
        self.assertEqual(first["notes.md"], b"keep")
        extract(self.source, self.dest, "abc123")
        self.assertEqual(first, {p.name: p.read_bytes() for p in self.dest.iterdir()})
        self.assertEqual(sorted(first), ["C1.1.md", "C2.1.md", "C2.2.md", "README.md", "notes.md"])

    def test_single_file_keeps_other_chapters(self):
        (self.dest / "C1.1.md").write_text("other", encoding="utf-8")
        (self.dest / "C2.9.md").write_text("old", encoding="utf-8")
        extract(self.source / "0x10-C02-B.md", self.dest)
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["C1.1.md", "C2.1.md", "C2.2.md"])

        self.assertEqual((self.dest / "C1.1.md").read_text(encoding="utf-8"), "other")

    def test_duplicate_sections_leave_destination_untouched(self):
        existing = self.dest / "C2.1.md"
        existing.write_text("keep", encoding="utf-8")
        (self.source / "0x10-C02-B.md").write_text(CHAPTER + CHAPTER[CHAPTER.index("## C2.1"):], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate section C2.1"):
            extract(self.source, self.dest, "abc123")
        self.assertEqual(list(self.dest.iterdir()), [existing])
        self.assertEqual(existing.read_text(encoding="utf-8"), "keep")

    def test_failures_exit_non_zero_and_leave_destination(self):
        (self.dest / "C1.1.md").write_text("keep", encoding="utf-8")
        empty = self.root / "empty"
        empty.mkdir()
        (self.root / "none.md").write_text("# C3 Title\n", encoding="utf-8")
        for source in (empty, self.root / "none.md", self.root / "missing"):
            self.assertNotEqual(main([str(source), str(self.dest), "--commit", "x"]), 0, source)
        (self.source / "0x10-C01-A.md").unlink()  # leaves a gap: chapter 2 without 1
        self.assertNotEqual(main([str(self.source), str(self.dest), "--commit", "x"]), 0)
        self.assertEqual([p.name for p in self.dest.iterdir()], ["C1.1.md"])
        self.assertEqual((self.dest / "C1.1.md").read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
