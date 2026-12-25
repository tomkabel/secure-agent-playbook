"""Tests for build_asvs_index.py — run via: python scripts/test_build_asvs_index.py -v"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_asvs_index import DATA, INDEX, PLUGIN, build


def _section(data_dir: Path, number: str, heading: str = "") -> None:
    (data_dir / f"V{number}.md").write_text(
        f'---\ntitle: "V{number} Title"\nsummary: "Summary {number}."\n---\n{heading}\n',
        encoding="utf-8",
    )


class TestBuild(unittest.TestCase):
    def test_numeric_order_and_chapter_grouping(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            _section(data, "10.1", "# V10 Ten")
            _section(data, "2.10")
            _section(data, "2.2", "# V2 Two")
            found = re.findall(r"^(?:## |- )(V[\d.]+)", build(data), re.M)
        self.assertEqual(found, ["V2", "V2.2", "V2.10", "V10", "V10.1"])

    def test_missing_chapter_heading_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            _section(Path(tmp), "3.1")
            with self.assertRaises(ValueError):
                build(Path(tmp))


class TestShippedIndex(unittest.TestCase):
    def test_index_is_current(self):
        self.assertEqual(INDEX.read_text(encoding="utf-8"), build())

    def test_every_section_listed_and_every_link_resolves(self):
        links = re.findall(r"\]\(([^)]+)\)", INDEX.read_text(encoding="utf-8"))
        self.assertEqual(
            sorted((INDEX.parent / link).resolve() for link in links),
            sorted(p.resolve() for p in DATA.glob("V*.md")),
        )

    def test_skill_names_every_chapter(self):
        skill = (PLUGIN / "skills" / "security-guidance" / "SKILL.md").read_text(encoding="utf-8")
        for chapter in re.findall(r"^## (V\d+ .+)$", INDEX.read_text(encoding="utf-8"), re.M):
            self.assertIn(chapter.replace(" ", " | ", 1), skill)


if __name__ == "__main__":
    unittest.main()
