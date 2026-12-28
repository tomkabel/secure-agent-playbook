"""Tests for package.py on a small throwaway repository."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import package  # noqa: E402
from ci import load_zip  # noqa: E402

PLUGIN = "plugins/demo-plugin"
SKILL = f"{PLUGIN}/skills/demo/SKILL.md"
PLAY = f"{PLUGIN}/plays/demo.md"
FILES = {
    "LICENSE.md": "license\n",
    "THIRD_PARTY_NOTICES.md": "notices\n",
    f"{PLUGIN}/CLAUDE.md": "not shipped\n",
    SKILL: ("[play](../../plays/demo.md) and `references/index.md`; files are under "
            "`../../data/`. [ref](../../references/linked.md)\n"),
    f"{PLUGIN}/skills/demo/references/index.md": "[one](../../../data/asvs/V1.1.md)\n",
    PLAY: ("# Procedure\n\n[other](other.md) [shared](../references/shared.md) "
           "[skill](../skills/demo/SKILL.md)\n"),
    f"{PLUGIN}/plays/other.md": ("[template](../templates/finding.md) "
                                 "`../data/mastg/MASTG-TEST-####.md`\n"),
    f"{PLUGIN}/plays/unused.md": "unused\n",
    f"{PLUGIN}/references/shared.md": "`data/masvs/MASVS-<GROUP>.md`\n",
    f"{PLUGIN}/references/linked.md": "[back](../plays/demo.md#procedure)\n",
    f"{PLUGIN}/templates/finding.md": "finding\n",
    f"{PLUGIN}/data/asvs/V1.1.md": "section\n",
    f"{PLUGIN}/data/asvs/README.md": "not cited\n",
    f"{PLUGIN}/data/masvs/MASVS-A.md": "MASTG-TEST-0001\n",
    f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md": (
        "---\nupstream_path: tests/android/x/MASTG-TEST-0001.md\nupstream_tag: v1\n---\n"
        "[doc](../../../Document/a.md#b)\n"),
    f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md": "unlisted\n",
}


class PackageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for path, text in FILES.items():
            self.write(path, text)

    def write(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text, encoding="utf-8")

    def run_package(self, kind="skills"):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            status = package.main([kind], root=self.root)
        return status, err.getvalue()

    def read_zip(self, path):
        with zipfile.ZipFile(self.root / "dist" / path) as archive:
            return {n: archive.read(n).decode() for n in archive.namelist()}

    def test_follows_references_and_rewrites_links(self):
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertEqual(sorted(n.removeprefix("demo/") for n in files), [
            "LICENSE.md", "SKILL.md", "data/asvs/V1.1.md", "data/mastg/MASTG-TEST-0001.md",
            "data/masvs/MASVS-A.md", "plays/demo.md", "plays/other.md", "references/index.md",
            "references/linked.md", "references/shared.md",
            "templates/finding.md"])
        self.assertEqual(files["demo/SKILL.md"],
                         "[play](plays/demo.md) and `references/index.md`; files are under "
                         "`data/`. [ref](references/linked.md)\n")
        self.assertEqual(files["demo/references/linked.md"], "[back](../plays/demo.md#procedure)\n")
        self.assertEqual(files["demo/references/index.md"], "[one](../data/asvs/V1.1.md)\n")
        self.assertIn("[skill](../SKILL.md)", files["demo/plays/demo.md"])
        self.assertIn("`../data/mastg/MASTG-TEST-####.md`", files["demo/plays/other.md"])
        self.assertIn("(https://github.com/OWASP/mastg/blob/v1/Document/a.md#b)",
                      files["demo/data/mastg/MASTG-TEST-0001.md"])
        self.assertEqual(files["demo/LICENSE.md"], "license\n\nnotices\n")

    def test_pruning_mastg_drops_dependencies_of_unlisted_tests(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/data/mastg/`\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md", "[Control](../masvs/MASVS-A.md)\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md", "# Contents\n[Contents](#contents)\n[Companion](../../references/companion.md)\n")
        self.write(f"{PLUGIN}/references/companion.md", "# Companion\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/mastg/MASTG-TEST-0001.md", files)
        self.assertIn("demo/data/masvs/MASVS-A.md", files)
        self.assertNotIn("demo/data/mastg/MASTG-TEST-0002.md", files)
        self.assertNotIn("demo/references/companion.md", files)
        self.write(f"{PLUGIN}/references/companion.md", "[Unused](missing.md)\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_mastg_pruning_deprioritizes_errors_in_provisional_companions(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/data/mastg/`\n")
        for test, companion in (("0001", "selector"), ("0002", "unused")):
            self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-{test}.md",
                       f"[Companion](../../references/{companion}.md)\n")
        self.write(f"{PLUGIN}/references/selector.md", "[Control](../data/masvs/MASVS-A.md)\n")
        self.write(f"{PLUGIN}/references/unused.md", "[Broken](not-present.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/selector.md", files)
        self.assertNotIn("demo/references/unused.md", files)
        self.write(SKILL, "[Test](../../data/mastg/MASTG-TEST-0002.md)\n")
        self.assert_fails("not-present.md is not in")
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/data/mastg/`\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md", "[Other](MASTG-TEST-0003.md)\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0003.md", "[Other](MASTG-TEST-0002.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        entries = self.read_zip("skills/demo.zip")
        self.assertNotIn("demo/data/mastg/MASTG-TEST-0002.md", entries)
        self.assertNotIn("demo/data/mastg/MASTG-TEST-0003.md", entries)

    def test_pruned_mastg_test_does_not_require_utf8(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/data/mastg/` [Play](../../plays/demo.md)\n")
        self.write(PLAY, "# Procedure\n\n[Control](../data/masvs/MASVS-A.md)\n")
        bad_test = f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md"
        (self.root / bad_test).write_bytes(b"\xff")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertNotIn("demo/data/mastg/MASTG-TEST-0002.md", self.read_zip("skills/demo.zip"))
        self.write(SKILL, "[Test](../../data/mastg/MASTG-TEST-0002.md)\n")
        self.assert_fails("invalid start byte")

    def test_a_masvs_cross_reference_cannot_empty_an_explicit_mastg_catalogue(self):
        self.write(SKILL, "[Catalogue](../../data/mastg/) [Index](../../data/mastg/README.md)\n")
        self.write(f"{PLUGIN}/data/mastg/README.md", "# Catalogue index\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md", "[Control](../masvs/MASVS-A.md) [Sibling](MASTG-TEST-0002.md)\n")
        self.write(f"{PLUGIN}/data/masvs/MASVS-A.md", "MASTG-TEST-9999\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/mastg/MASTG-TEST-0001.md", files)
        self.assertIn("demo/data/mastg/MASTG-TEST-0002.md", files)
        self.assertIn("demo/data/mastg/README.md", files)
        self.assertIn("[Catalogue](data/mastg/)", files["demo/SKILL.md"])

    def test_a_late_applicable_masvs_selector_discards_provisional_companions(self):
        self.write(SKILL, "[Catalogue](../../data/mastg/) [Initial](../../data/masvs/MASVS-A.md)\n")
        self.write(f"{PLUGIN}/data/masvs/MASVS-A.md", "MASTG-TEST-9999\n")
        self.write(f"{PLUGIN}/data/masvs/README.md", "MASTG-TEST-0001\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md", "[Later selector](../masvs/README.md)\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md", "[Companion](../../references/companion.md)\n")
        self.write(f"{PLUGIN}/references/companion.md", "[Broken](missing.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/mastg/MASTG-TEST-0001.md", files)
        self.assertNotIn("demo/data/mastg/MASTG-TEST-0002.md", files)
        self.assertNotIn("demo/references/companion.md", files)

    def test_unreadable_masvs_selector_does_not_break_a_pruned_branch(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/data/mastg/`\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md", "[Control](../masvs/MASVS-A.md)\n")
        invalid = self.root / PLUGIN / "data/masvs/unreadable.md"
        invalid.write_bytes(b"\xff")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertNotIn("demo/data/masvs/unreadable.md", self.read_zip("skills/demo.zip"))
        self.write(SKILL, "[Control](../../data/masvs/MASVS-A.md)\n")
        self.assert_fails("invalid start byte")

    def test_provisional_mastg_test_cannot_block_build_through_another_skill(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/data/mastg/`\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md", "[Control](../masvs/MASVS-A.md)\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md",
                   '<a href="../../skills/other/manual.pdf">Manual</a>\n')
        self.write(f"{PLUGIN}/skills/other/manual.pdf", "manual")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertNotIn("demo/data/mastg/MASTG-TEST-0002.md", self.read_zip("skills/demo.zip"))
        self.write(SKILL, "[Test](../../data/mastg/MASTG-TEST-0002.md)\n")
        self.assert_fails("belongs to another skill")

    def test_pruned_mastg_test_does_not_ship_its_masvs_selector(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/data/mastg/`\n")
        self.write(f"{PLUGIN}/data/mastg/MASTG-TEST-0002.md", "[Control](../masvs/MASVS-A.md)\n")
        self.write(f"{PLUGIN}/data/masvs/MASVS-A.md", "MASTG-TEST-0001\n[Companion](../../references/companion.md)\n")
        self.write(f"{PLUGIN}/references/companion.md", "# Companion\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/mastg/MASTG-TEST-0001.md", files)
        self.assertNotIn("demo/data/mastg/MASTG-TEST-0002.md", files)
        self.assertNotIn("demo/data/masvs/MASVS-A.md", files)
        self.assertNotIn("demo/references/companion.md", files)

    def test_data_manifest_reference_includes_the_dataset_chapters(self):
        self.write(SKILL, "[Manifest](../../data/guide/index.json)\n")
        self.write(f"{PLUGIN}/data/guide/index.json", '{"chapter": "chapter.md"}\n')
        self.write(f"{PLUGIN}/data/guide/chapter.md", "# Chapter\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/guide/index.json", files)
        self.assertIn("demo/data/guide/chapter.md", files)

    def test_bundled_data_html_link_stages_local_dependency(self):
        source = f"{PLUGIN}/data/asvs/V1.1.md"
        self.write(source, '<details>\n<a href="../../references/from-data.md">Guide</a>\n</details>\n')
        self.write(f"{PLUGIN}/references/from-data.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/from-data.md", self.read_zip("skills/demo.zip"))

    def test_wrapped_html_path_reference_is_staged_and_rebased(self):
        self.write(SKILL, "<section>\n`\n../../data/asvs/\n`\n</section>\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/asvs/V1.1.md", files)
        self.assertIn("\ndata/asvs/\n", files["demo/SKILL.md"])

    def test_visible_html_code_span_can_reference_a_data_directory(self):
        self.write(PLAY, "# Procedure\n\n<details>\nSee `../data/extra/`.\n</details>\n")
        self.write(f"{PLUGIN}/data/extra/chapter.md", "# Chapter\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/extra/chapter.md", self.read_zip("skills/demo.zip"))

    def test_vendored_bare_placeholder_is_an_example_in_collection_and_validation(self):
        self.write(SKILL, "[Section](../../data/asvs/V1.1.md)\n")
        self.write(f"{PLUGIN}/data/asvs/V1.1.md", "# Section\n\n`references/section-XXX.md`\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_masvs_binary_asset_is_not_read_as_requirement_text(self):
        self.write(PLAY, '# Procedure\n\n<img src="../data/masvs/overview.png">\n')
        path = self.root / PLUGIN / "data/masvs/overview.png"
        data = b"\x89PNG\r\n"
        path.write_bytes(data)
        self.assertEqual(self.run_package(), (0, ""))
        with zipfile.ZipFile(self.root / "dist/skills/demo.zip") as archive:
            self.assertEqual(archive.read("demo/data/masvs/overview.png"), data)

    def test_mastg_media_outside_the_screenshot_directory_uses_pinned_raw_urls(self):
        asset = ('<picture><source srcset="../../assets/example.webp 2x">'
                 '<img src="../../assets/example.png" alt="Example"></picture>\n')
        source = f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md"
        self.write(source, FILES[source] + "\n" + asset)
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn('src="https://raw.githubusercontent.com/OWASP/mastg/v1/tests/assets/example.png"',
                      files["demo/data/mastg/MASTG-TEST-0001.md"])
        self.assertIn('srcset="https://raw.githubusercontent.com/OWASP/mastg/v1/tests/assets/example.webp 2x"',
                      files["demo/data/mastg/MASTG-TEST-0001.md"])

    def test_mastg_markdown_chapter_images_keep_upstream_resolution(self):
        source = f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md"
        self.write(source, FILES[source] + "\n![Diagram](Images/Chapters/illustration.png)\n")
        self.assertEqual(self.run_package(), (0, ""))
        content = self.read_zip("skills/demo.zip")["demo/data/mastg/MASTG-TEST-0001.md"]
        self.assertIn("![Diagram](https://raw.githubusercontent.com/OWASP/mastg/v1/tests/android/x/Images/Chapters/illustration.png)",
                      content)

    def test_mastg_markdown_images_use_raw_content_for_inline_and_defined_sources(self):
        asset = '![One][diagram] and ![Two](../../assets/second.png).\n\n[diagram]: ../../assets/first.png\n'
        source = f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md"
        self.write(source, FILES[source] + "\n" + asset)
        self.assertEqual(self.run_package(), (0, ""))
        content = self.read_zip("skills/demo.zip")["demo/data/mastg/MASTG-TEST-0001.md"]
        self.assertIn("[diagram]: https://raw.githubusercontent.com/OWASP/mastg/v1/tests/assets/first.png", content)
        self.assertIn("![Two](https://raw.githubusercontent.com/OWASP/mastg/v1/tests/assets/second.png)", content)

    def test_missing_explicit_mastg_plugin_root_file_is_a_local_error(self):
        source = f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md"
        self.write(source, FILES[source] + "\n`${CLAUDE_PLUGIN_ROOT}/references/missing.md`\n")
        self.assert_fails("references/missing.md")

    def test_mastg_upstream_path_encodes_spaces_and_preserves_url_components(self):
        source = f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md"
        self.write(source, FILES[source] + "\n"
                   "[Guide](../../assets/Reading&#32;Notes%20Draft.md?view=full#setup)\n")
        self.assertEqual(self.run_package(), (0, ""))
        content = self.read_zip("skills/demo.zip")["demo/data/mastg/MASTG-TEST-0001.md"]
        self.assertIn("(https://github.com/OWASP/mastg/blob/v1/tests/assets/Reading%20Notes%20Draft.md?view=full#setup)",
                      content)

    def test_unbundled_mastg_screenshot_keeps_its_upstream_relative_spelling(self):
        source = f"{PLUGIN}/data/mastg/MASTG-TEST-0001.md"
        image = '<img src="Images/Chapters/fixture/Screenshot.png" />'
        self.write(source, FILES[source] + image + "\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn(image, self.read_zip("skills/demo.zip")["demo/data/mastg/MASTG-TEST-0001.md"])

    def test_same_content_gives_same_bytes(self):
        self.run_package()
        first = (self.root / "dist/skills/demo.zip").read_bytes()
        os.utime(self.root / PLAY, (0, 2_000_000_000))
        self.run_package()
        self.assertEqual((self.root / "dist/skills/demo.zip").read_bytes(), first)

    def assert_fails(self, fragment):
        status, errors = self.run_package()
        self.assertEqual(status, 1)
        self.assertIn(fragment, errors)

    def test_fails_on_missing_dataset_cited_by_a_play(self):
        self.write(PLAY, "`data/opencre/CWE-XXX.md`\n")
        self.assert_fails("data/opencre")

    def test_fails_on_missing_file(self):
        self.write(PLAY, "[x](gone.md)\n")
        self.assert_fails("gone.md")

    def test_fails_on_file_that_leaves_the_plugin(self):
        self.write("outside.md", "secret\n")
        for folder in ("templates", "data/asvs", "plays", "references"):
            link = self.root / PLUGIN / folder / "link.md"
            os.symlink(self.root / "outside.md", link)
            with self.subTest(folder):
                self.assert_fails("resolves outside")
                self.assertEqual(self.run_package("plugins")[0], 1)
            link.unlink()

    def test_fails_on_link_that_does_not_resolve_in_the_zip(self):
        self.write(f"{PLUGIN}/data/asvs/V1.1.md", "[x](gone.md)\n")
        self.assert_fails("do not resolve")

    def test_multiline_link_label_still_stages_the_sibling_play(self):
        self.write(PLAY, "# Procedure\n\n[sibling play\ncontinued](other.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_skill_root_rebases_the_directory_of_a_filename_template(self):
        self.write(SKILL, FILES[SKILL] + "`../../data/mastg/MASTG-TEST-####.md`\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("`data/mastg/MASTG-TEST-####.md`", self.read_zip("skills/demo.zip")["demo/SKILL.md"])

    def test_linked_image_and_explicit_paths_in_labels_are_staged(self):
        self.write(PLAY, "# Procedure\n"
                   "[![Preview](../references/preview.png)](other.md)\n"
                   "[`${CLAUDE_PLUGIN_ROOT}/data/asvs/README.md`](https://example.invalid)\n")
        self.write(f"{PLUGIN}/references/preview.png", "fixture bytes")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/preview.png", files)
        self.assertIn("demo/plays/other.md", files)
        self.assertIn("demo/data/asvs/README.md", files)

    def test_independent_paths_in_external_link_labels_are_staged(self):
        self.write(PLAY, "# Procedure\n[`../data/asvs/README.md`](https://example.invalid)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/README.md", self.read_zip("skills/demo.zip"))

    def test_external_destination_in_multiline_table_like_label_is_not_a_path(self):
        self.write(PLAY, "# Procedure\n\n[Before\n| example |\nafter](https://example.invalid/?doc=data/asvs/section.md)\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_command_in_inline_code_does_not_require_a_document_relative_file(self):
        self.write(PLAY, "# Procedure\n\n"
                   "Inspect `./README.md` in the repository under review. Then run `cat ./data/sample.md`.\n"
                   "The target also has `./data/sample.md`, used as ./data/sample.md.\n"
                   "The backup is ./data/sample.md.bak.\n"
                   "<https://example.invalid/view?file=./data/schema.md>\n"
                   "https://example.invalid/view?file=./data/schema.md\n"
                   "Run `cat\n./data/sample.md` in that repository.\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_document_relative_dataset_directory_is_checked(self):
        self.write(PLAY, "# Procedure\n\n[Controls](./data/controls/).\n")
        self.assert_fails("is not in")

    def test_pipe_delimited_text_without_a_header_delimiter_stays_in_a_link_label(self):
        self.write(PLAY, "# Procedure\n\n[See `data/asvs/V1.1.md`\n| Level | Required |\n"
                   "for details](../data/asvs/V1.1.md)\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_concrete_document_relative_path_keeps_its_prefix(self):
        self.write(f"{PLUGIN}/skills/demo/references/index.md", "[Section](./data/section.md)\n")
        self.write(f"{PLUGIN}/skills/demo/references/data/section.md", "section\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertEqual(self.read_zip("skills/demo.zip")["demo/references/index.md"], "[Section](data/section.md)\n")

    def test_equal_label_and_destination_spellings_can_cite_two_files(self):
        self.write(PLAY, "# Procedure\n[Compare `references/shared-path.md`](references/shared-path.md)\n")
        self.write(f"{PLUGIN}/plays/references/shared-path.md", "play-local\n")
        self.write(f"{PLUGIN}/references/shared-path.md", "plugin-root\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertEqual(files["demo/plays/references/shared-path.md"], "play-local\n")
        self.assertEqual(files["demo/references/shared-path.md"], "plugin-root\n")

    def test_exact_path_label_can_reference_another_existing_file(self):
        self.write(PLAY, "# Procedure\n\n[`references/dual.md`](references/dual.md)\n")
        self.write(f"{PLUGIN}/plays/references/dual.md", "play-local\n")
        self.write(f"{PLUGIN}/references/dual.md", "plugin-root\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/plays/references/dual.md", files)
        self.assertIn("demo/references/dual.md", files)

    def test_bracket_in_inline_html_does_not_hide_link(self):
        self.write(PLAY, '# Procedure\n[<span title="]">Guide</span>](other.md)\n')
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_explicit_md_path_does_not_match_a_longer_extension(self):
        self.assertEqual(package.refs.find_refs("`./notes.md.bak`"), [])

    def test_rewrite_updates_path_in_link_label_and_destination(self):
        self.write(SKILL, FILES[SKILL] + "[`../../data/asvs/V1.1.md`](../../data/asvs/V1.1.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("[`data/asvs/V1.1.md`](data/asvs/V1.1.md)",
                      self.read_zip("skills/demo.zip")["demo/SKILL.md"])

    def test_bracket_in_html_comment_does_not_hide_link(self):
        self.write(PLAY, "# Procedure\n[Guide <!-- ] -->](other.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_multiline_code_span_masks_label_brackets(self):
        self.write(PLAY, "# Procedure\n[Syntax `open\n] close`](other.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_unclosed_heading_backtick_does_not_mask_paragraph_link(self):
        self.write(PLAY, "# Procedure\n# Example `\n[Sibling](other.md) `\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_unclosed_list_item_backtick_does_not_mask_next_item_link(self):
        for first, second in (("-", "-"), ("1.", "2.")):
            with self.subTest(first=first):
                self.write(PLAY, f"# Procedure\n{first} Example `\n{second} [Sibling](other.md) `\n")
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_escaped_backticks_and_thematic_breaks_do_not_hide_links(self):
        for prefix in ("\\` text\n", "`\n***\n", "`\n- - -\n"):
            with self.subTest(prefix=prefix):
                self.write(PLAY, "# Procedure\n" + prefix + "[Sibling](other.md) `\n")
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_blockquote_and_crlf_boundaries_preserve_links(self):
        for case in ("# Procedure\nLone `\n> [Sibling](other.md) `\n",
                     "# Procedure\r\nLone `\r\n\r\n[Sibling](other.md) `\r\n"):
            with self.subTest(case=case):
                self.write(PLAY, case)
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_nonstarting_ordered_marker_inside_label_preserves_link(self):
        self.write(PLAY, "# Procedure\n[Sibling\n2. continued](other.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_html_backtick_and_separate_table_cells_do_not_hide_links(self):
        for case in ('<span title="`">Example</span>\n[Sibling](other.md) `\n',
                     "| Header |\n| --- |\n| Lone ` |\n| [Sibling](other.md) ` |\n"):
            with self.subTest(case=case):
                self.write(PLAY, "# Procedure\n" + case)
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_lazy_blockquote_continuation_preserves_link(self):
        self.write(PLAY, "# Procedure\n> [Sibling\ncontinued](other.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_quote_only_line_separates_quoted_code_spans(self):
        self.write(PLAY, "# Procedure\n> Lone `\n>\n> `../data/asvs/`\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_quoted_heading_does_not_hide_path(self):
        self.write(PLAY, "# Procedure\n> # Heading `\n> `../data/asvs/`\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_quoted_fence_ignores_example_but_keeps_explicit_root_reference(self):
        self.write(PLAY, "# Procedure\n> ```text\n> ../data/missing/\n"
                   "> ${CLAUDE_PLUGIN_ROOT}/data/asvs/README.md\n> ```\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/README.md", self.read_zip("skills/demo.zip"))

    def test_thematic_break_does_not_set_list_indentation_for_fences(self):
        self.write(PLAY, "# Procedure\n\n- - -\n\n  ```text\n"
                   " [example](not-shipped.md)\n  ```\n\n[Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_split_tag_literals_do_not_hide_the_path_between_code_spans(self):
        self.write(PLAY, '# Procedure\n\nStart with `<span title="`, read '
                   '**../data/asvs/V1.1.md**, and finish with `">`.\n')
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_backticks_in_raw_html_do_not_hide_a_following_markdown_reference(self):
        self.write(PLAY, "# Procedure\n\n<pre>\nliteral `\n</pre>\n\n"
                   "**../data/asvs/V1.1.md** and a literal `\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_list_outdent_ends_raw_html_and_fenced_examples(self):
        for example, guide in (("<pre>", "[Guide](../references/guide.md)"),
                               ("```text", "> [Guide](../references/guide.md)")):
            with self.subTest(example=example):
                self.write(PLAY, f"# Procedure\n\n- Example\n  {example}\n  Contents\n{guide}\n")
                self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_outdented_quote_ends_a_fenced_example_in_a_list(self):
        self.write(PLAY, "# Procedure\n\n- Example\n  > ```text\n  > Example contents\n> [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_indented_examples_do_not_open_html_blocks_or_fences(self):
        for example in ("\t<pre>\n", "    ```text\n    ``` literal\n"):
            with self.subTest(example=example):
                self.write(PLAY, "# Procedure\n\n" + example + "\n[Guide](../references/guide.md)\n")
                self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_indented_code_examples_ignore_literal_links(self):
        self.write(PLAY, "# Procedure\n\n    ```text\n    [Literal](example.md)\n"
                   "    ``` trailing example\n\n[Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_quoted_list_outdent_ends_nested_quote_fence(self):
        self.write(PLAY, "# Procedure\n\n> - Example\n>   > ```text\n>   > Contents\n"
                   "> > [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_bracketed_reference_in_wrapped_code_is_staged(self):
        self.write(PLAY, "# Procedure\n\n`\n[../references/guide.md]\n`\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_url_query_in_wrapped_code_does_not_require_a_local_path(self):
        self.write(PLAY, "# Procedure\n\n`curl\nhttps://example.invalid/?doc=data/reports/`\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_list_quote_with_four_more_spaces_does_not_open_a_fence(self):
        self.write(PLAY, "# Procedure\n\n- >     ```text\n  >\n  > [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_footnote_continuation_keeps_bundled_links_visible(self):
        self.write(PLAY, "# Procedure\n\nSee note[^checks].\n\n[^checks]: Scope\n\n"
                   "    [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_tab_inside_quote_is_measured_from_its_original_column(self):
        self.write(PLAY, "# Procedure\n\n> \t[Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_wrapped_quoted_code_path_needs_no_space_after_quote_marker(self):
        self.write(PLAY, "# Procedure\n\n> `\n>../data/asvs/V1.1.md\n> `\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_lazy_continuation_keeps_a_later_paragraph_in_the_list(self):
        self.write(PLAY, "# Procedure\n\n10. Introduce the checks\n"
                   "a lazy continuation\n\n    [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_blockquote_after_list_marker_can_open_a_fence(self):
        for prefix in ("", "> "):
            with self.subTest(prefix=prefix):
                lines = ("- > ```text", "  > [Literal](example.md)", "  > ```",
                         "  > [Guide](../references/guide.md)")
                self.write(PLAY, "# Procedure\n\n" + "".join(prefix + line + "\n" for line in lines))
                self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_fence_can_resume_in_a_parent_item_after_a_nested_bullet(self):
        self.write(PLAY, "# Procedure\n\n100. Parent\n     - Nested\n\n"
                   "     ```text\n     [Literal](example.md)\n     ```\n"
                   "     [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_literal_paths_inside_html_blocks_are_ignored(self):
        self.write(PLAY, "# Procedure\n\n<div>\n<pre>\n`\n../data/example-only/\n`\n</pre>\n</div>\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_markdown_after_a_comment_with_an_unclosed_html_tag_is_visible(self):
        self.write(PLAY, "# Procedure\n\n<!--\n<pre>\n-->\n"
                   "# Details\n[Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_nonfirst_ordered_marker_in_a_paragraph_does_not_open_a_fence(self):
        for paragraph, indent in (("A paragraph", ""), ("- A paragraph", "  ")):
            with self.subTest(paragraph=paragraph):
                self.write(PLAY, f"# Procedure\n\n{paragraph}\n{indent}2. ```text\n"
                           f"{indent}   [Guide](../references/guide.md)\n")
                self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_marker_only_list_item_separates_inline_code_spans(self):
        self.write(PLAY, "# Procedure\n\n1. Literal `\n2.\n"
                   "   **../data/asvs/V1.1.md** and literal `\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_quoted_list_marker_can_open_a_fence(self):
        self.write(PLAY, "# Procedure\n\n> - ```text\n>   [example](not-shipped.md)\n"
                   ">   ```\n>   [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_quoted_list_closer_uses_indentation_relative_to_the_list(self):
        self.write(PLAY, "# Procedure\n\n> - Example\n>   ```text\n>   Example\n"
                   ">     ```\n>   [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_empty_mailto_destination_is_an_external_link(self):
        self.write(PLAY, "# Procedure\n\n[Email the team](mailto:)\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_quote_list_fence_ends_when_the_list_ends(self):
        self.write(PLAY, "# Procedure\n\n> - Example\n>   ```text\n>   Contents\n"
                   "> [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_table_without_outer_pipes_preserves_dataset_between_literal_backticks(self):
        self.write(PLAY, "# Procedure\n\nResource | Evidence | Notes\n"
                   "--- | --- | ---\nLiteral ` | no link | example\n"
                   "Dataset | ../data/asvs/V1.1.md | literal `\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_mismatched_table_columns_do_not_split_an_inline_code_example(self):
        self.write(PLAY, "# Procedure\n\nLabel `literal | [Example](example.md)`\n"
                   "--- | --- | ---\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_link_to_heading_after_crlf_html_block_is_valid(self):
        self.write(PLAY, "# Procedure\n\n[Details](../references/guide.md#details)\n")
        (self.root / PLUGIN / "references" / "guide.md").write_bytes(b"<div>Notice</div>\r\n\r\n# Details\r\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_backtick_in_link_title_does_not_hide_following_reference(self):
        self.write(PLAY, '# Procedure\n\n[Guide](../references/guide.md "Literal `")\n'
                   '**../data/asvs/V1.1.md** and a literal `\n')
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_ordered_list_one_with_leading_zero_interrupts_paragraph(self):
        self.write(PLAY, "# Procedure\n\nA literal `\n01. **../data/asvs/V1.1.md** followed by `\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_heading_in_a_list_does_not_block_a_nested_ordered_list(self):
        self.write(PLAY, "# Procedure\n\n- ## References\n  10. Additional reading\n\n"
                   "      [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_indented_heading_marker_in_a_paragraph_does_not_hide_links(self):
        self.write(PLAY, "# Procedure\n\nRead the notes below.\n"
                   "    # ordinary paragraph text\n    [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_empty_list_marker_does_not_interrupt_a_paragraph(self):
        self.write(PLAY, "# Procedure\n\nParagraph about a guide\n1.\n"
                   "       [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_list_opening_inside_a_quoted_list_item_keeps_its_indent(self):
        self.write(PLAY, "# Procedure\n\n- > 10. Setup\n  >\n  >        [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_block_containers_keep_linked_files_visible(self):
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        for setup in (
            "-\n    ",
            "- Setup\n  > Quote\nlazy continuation\n\n    ",
            "<details/guide.md>\n",
        ):
            with self.subTest(setup=setup):
                self.write(PLAY, "# Procedure\n\n" + setup + "[Guide](../references/guide.md)\n")
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_dash_distinguishes_empty_list_item_from_setext_heading(self):
        self.write(PLAY, "# Procedure\n\n-\n    ```text\n  [Literal](example.md)\n  ```\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.write(PLAY, "# Procedure\n\nUnderlined heading\n-\n\n    [Literal](example.md)\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_link_definition_title_does_not_mask_a_following_paragraph(self):
        self.write(PLAY, '# Procedure\n\n[label]: https://example.invalid "A literal `"\n'
                   'See **../references/guide.md** and a literal `.\n')
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_html_block_stages_local_href_and_ignores_commented_links(self):
        self.write(PLAY, '# Procedure\n\n<details>\n'
                   '<a\n href="../references/guide.md#guide">Guide</a>\n'
                   '<script>let example = \'<a href="example.md">Example</a>\';</script>\n'
                   '<!-- <a href="../references/example.md">Example</a> -->\n'
                   '</details>\n')
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_quoted_html_link_rewrites_decoded_target_and_preserves_explicit_anchor(self):
        self.write(SKILL, FILES[SKILL] + '\n> <details>\n'
                   '> <a\n>  href="../../references/R&amp;D.md&#35;details">Guide</a>\n> </details>\n')
        self.write(f"{PLUGIN}/references/R&D.md", '<h3 id="details">Notes</h3>\n')
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/R&D.md", files)
        self.assertIn('>  href="references/R&amp;D.md#details"', files["demo/SKILL.md"])

    def test_html_root_link_with_whitespace_is_rewritten_once(self):
        self.write(SKILL, FILES[SKILL] + '\n<details>\n'
                   '<a href=" ${CLAUDE_PLUGIN_ROOT}/references/html-root.md ">Guide</a>\n</details>\n')
        self.write(f"{PLUGIN}/references/html-root.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn('<a href="references/html-root.md">Guide</a>', files["demo/SKILL.md"])
        self.assertIn("demo/references/html-root.md", files)

    def test_unclosed_pre_in_a_quote_cannot_hide_links_after_the_quote(self):
        self.write(SKILL, '> <pre>\n> Example.\n\nRead <a href="../../references/missing.md">Guide</a>.\n')
        self.assert_fails("references/missing.md is not in")

    def test_pre_stages_html_links_and_ignores_markdown_examples(self):
        self.write(SKILL, FILES[SKILL] + '\n<pre>\n'
                   '<a href="../../templates/pre-only.md">Guide</a>\n'
                   '<a href="sample.md">Literal HTML example</a>\n'
                   '[Literal](../../templates/missing.md)\n</pre>\n')
        self.write(f"{PLUGIN}/templates/pre-only.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn('<a href="templates/pre-only.md">Guide</a>', files["demo/SKILL.md"])
        self.assertIn("demo/templates/pre-only.md", files)
        self.assertIn('href="sample.md"', files["demo/SKILL.md"])

    def test_escaped_html_id_is_not_an_anchor(self):
        self.write(PLAY, "# Procedure\n\n[Guide](../references/guide.md#notes)\n")
        self.write(f"{PLUGIN}/references/guide.md", 'Literal HTML: \\<a id="notes">Notes</a>\n')
        self.assert_fails("guide.md#notes (no heading)")

    def test_thematic_breaks_do_not_mask_markdown_as_front_matter(self):
        for prose in ("Guide: [Read the guide](../../references/guide.md)",
                      "Note: setup: [Guide](../../references/guide.md)"):
            text = f"---\n{prose}\n# Guide\n---\n"
            for parser in (package.refs.yaml, None):
                with self.subTest(parser=parser, prose=prose), mock.patch.object(package.refs, "yaml", parser):
                    self.assertIn("../../references/guide.md", [ref.target for ref in package.refs.find_refs(text)])
                    self.assertIn("guide", package.refs.anchors(text))

    def test_markdown_list_between_thematic_breaks_is_not_metadata(self):
        text = "---\nNotes:\n- [Guide](other.md)\n---\n"
        for parser in (package.refs.yaml, None):
            with self.subTest(parser=parser), mock.patch.object(package.refs, "yaml", parser):
                self.assertIn("other.md", [ref.target for ref in package.refs.find_refs(text)])

    def test_html_link_after_comment_closes_remains_visible(self):
        self.write(SKILL, FILES[SKILL] + '\n<!-- <a href="../../references/missing.md">Example</a>\n'
                   'end --> <a href="../../references/after-comment.md">Guide</a>\n')
        self.write(f"{PLUGIN}/references/after-comment.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/after-comment.md", self.read_zip("skills/demo.zip"))

    def test_link_after_raw_html_close_is_visible_without_reading_its_body(self):
        self.write(f"{PLUGIN}/references/after-raw-tag.md", "# Guide\n")
        for tag in ("style", "script", "textarea"):
            with self.subTest(tag=tag):
                self.write(SKILL, FILES[SKILL] + f'\n<{tag}>\n<a href="../../references/missing.md">Example</a>\n'
                           f'</{tag}><a href="../../references/after-raw-tag.md">Guide</a>\n')
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/after-raw-tag.md", self.read_zip("skills/demo.zip"))

    def test_multiline_inline_example_has_no_fallback_link(self):
        self.write(PLAY, "# Procedure\n\nExample follows\n"
                   "    ```\n    [Example](missing.md)\n    ```\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_standalone_front_matter_keeps_multiline_quoted_values_out_of_markdown(self):
        text = ('---\nname: demo\ndescription: "First line\n'
                '`<a href=manual.pdf>Example</a>`"\n---\n# Demo\n')
        with mock.patch.object(package.refs, "yaml", None):
            self.assertEqual(package.refs.anchors(text), {"demo"})
            self.assertEqual(package.refs.find_refs(text), [])

    def test_standalone_front_matter_accepts_flow_values(self):
        text = ('---\n"name": demo\nallowed-tools: [Read, Grep]\nmetadata: {\n'
                '  category: [examples, "other }"],\n  id: test\n}\n'
                'description: |\n  <div>\n\n  `<a href="manual.pdf">Example</a>`\n---\n# Demo\n')
        with mock.patch.object(package.refs, "yaml", None):
            self.assertEqual(package.refs.anchors(text), {"demo"})
            self.assertEqual(package.refs.find_refs(text), [])

    def test_indented_skill_description_keeps_explicit_path_dependencies(self):
        self.write(SKILL, '---\n  name: demo\n  description: |\n'
                   '    Read `../../references/from-description.md` before continuing.\n'
                   '    `<a href="manual.pdf">Example markup</a>`\n---\n# Demo\n')
        self.write(f"{PLUGIN}/references/from-description.md", "# Guide\n")
        for parser in (package.refs.yaml, None):
            with self.subTest(parser=parser), mock.patch.object(package.refs, "yaml", parser):
                self.assertEqual(self.run_package(), (0, ""))
                files = self.read_zip("skills/demo.zip")
                self.assertIn("demo/references/from-description.md", files)
                self.assertIn("`references/from-description.md`", files["demo/SKILL.md"])

    def test_skill_description_fence_ignores_examples_but_keeps_explicit_root(self):
        self.write(SKILL, '---\nname: demo\ndescription: |\n'
                   '  ```text\n  ../../references/example-only.md\n\n'
                   '  [Example](another-example.md)\n'
                   '  ${CLAUDE_PLUGIN_ROOT}/references/required.md\n  ```\n---\n# Demo\n')
        self.write(f"{PLUGIN}/references/required.md", "# Required\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/required.md", self.read_zip("skills/demo.zip"))

    def test_flow_mapping_and_punctuated_metadata_keys_preserve_local_links(self):
        self.write(f"{PLUGIN}/references/metadata-guide.md", "# Guide\n")
        headers = (
            '{"name": "demo", "description": "Read [Guide](../../references/metadata-guide.md)."}',
            'name: demo\ndocs.url: "Read [Guide](../../references/metadata-guide.md)."',
            'name: demo\n? description\n: Read [Guide](../../references/metadata-guide.md).',
        )
        for header in headers:
            for parser in (package.refs.yaml, None):
                with self.subTest(header=header, parser=parser), mock.patch.object(package.refs, "yaml", parser):
                    self.write(SKILL, f"---\n{header}\n---\n# Demo\n")
                    self.assertEqual(self.run_package(), (0, ""))
                    files = self.read_zip("skills/demo.zip")
                    self.assertIn("demo/references/metadata-guide.md", files)
                    self.assertIn("[Guide](references/metadata-guide.md)", files["demo/SKILL.md"])

    def test_quoted_metadata_rewrites_escaped_html_targets(self):
        self.write(f"{PLUGIN}/references/metadata-guide.md", "# Guide\n")
        scalar = r'"See <a href=\"../../references/metadata-\u0067uide.md#guide\">Guide</a>."'
        headers = (f"name: demo\ndescription: {scalar}", f"{{name: demo, description: {scalar}}}",
                   f"name: demo\nmetadata:\n  guide: {scalar}", f"name: demo\nmetadata:\n- {scalar}")
        for metadata in headers:
            for parser in (package.refs.yaml, None):
                with self.subTest(metadata=metadata, parser=parser), mock.patch.object(package.refs, "yaml", parser):
                    self.write(SKILL, f"---\n{metadata}\n---\n")
                    self.assertEqual(self.run_package(), (0, ""))
                    files = self.read_zip("skills/demo.zip")
                    self.assertIn("demo/references/metadata-guide.md", files)
                    self.assertIn(r'href=\"references/metadata-guide.md#guide\"', files["demo/SKILL.md"])

    def test_escaped_yaml_line_break_preserves_markdown_blank_lines(self):
        header = 'description: "Overview' + chr(92) + '\n\n\n'
        header += '  [guide]: ../../references/handbook.md\n\n\n  Read [guide]."\n'
        self.write(SKILL, f"---\nname: demo\n{header}---\n")
        self.write(f"{PLUGIN}/references/handbook.md", "# Handbook\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/handbook.md", self.read_zip("skills/demo.zip"))

    def test_quoted_metadata_preserves_a_three_space_markdown_indent(self):
        self.write(SKILL, '---\nname: demo\ndescription: "   [Guide](../../references/quoted.md)"\n---\n')
        self.write(f"{PLUGIN}/references/quoted.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/quoted.md", files)
        self.assertIn('description: "   [Guide](references/quoted.md)"', files["demo/SKILL.md"])

    def test_metadata_folding_rewrites_a_dependency_with_spaces(self):
        self.write(f"{PLUGIN}/references/reading notes.md", "# Guide\n")
        headers = (
            'description: >\n  See <a href="../../references/reading\n  notes.md#guide">Guide</a>.\n',
            'description: \'See <a href="../../references/reading\n  notes.md#guide">Guide</a>.\'\n',
        )
        for header in headers:
            for parser in (package.refs.yaml, None):
                with self.subTest(header=header, parser=parser), mock.patch.object(package.refs, "yaml", parser):
                    self.write(SKILL, f"---\nname: demo\n{header}---\n")
                    self.assertEqual(self.run_package(), (0, ""))
                    files = self.read_zip("skills/demo.zip")
                    self.assertIn("demo/references/reading notes.md", files)
                    self.assertIn('href="references/reading%20notes.md#guide"', files["demo/SKILL.md"])

    def test_plain_metadata_fold_preserves_a_space_in_a_wrapped_html_url(self):
        self.write(SKILL, '---\nname: demo\ndescription: See <a href="../../references/reading\n'
                   '  notes.md">Guide</a>.\n---\n')
        self.write(f"{PLUGIN}/references/reading notes.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/reading notes.md", files)
        self.assertIn('href="references/reading%20notes.md"', files["demo/SKILL.md"])

    def test_explicit_yaml_indent_keeps_html_examples_as_code(self):
        for indicator in ("|2", ">2", "|-2", ">2-"):
            headers = (f'description: {indicator}\n      <img src="example.png">\n',
                       f'metadata:\n  guide: {indicator}\n        <img src="example.png">\n')
            for header in headers:
                for parser in (package.refs.yaml, None):
                    with self.subTest(header=header, parser=parser), mock.patch.object(package.refs, "yaml", parser):
                        self.write(SKILL, f"---\nname: demo\n{header}---\n")
                        self.assertEqual(self.run_package(), (0, ""))

    def test_anchored_literal_yaml_keeps_fenced_examples_out_of_dependencies(self):
        self.write(SKILL, '---\nname: demo\ndescription: &shared !!str |\n'
                   '  ```html\n  <img src="example.png">\n  ```\n\n'
                   '  [Guide](../../references/guide.md)\nreuse: *shared\n---\n')
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        for parser in (package.refs.yaml, None):
            with self.subTest(parser=parser), mock.patch.object(package.refs, "yaml", parser):
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_yaml_sequence_mapping_keeps_the_complete_description_scalar(self):
        self.write(SKILL, '---\nname: demo\nmetadata:\n  - title: "Example"\n    description: |\n'
                   '      ```html\n      <img src="example.png">\n      ```\n\n'
                   '      [Guide](../../references/guide.md)\n---\n')
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        for parser in (package.refs.yaml, None):
            with self.subTest(parser=parser), mock.patch.object(package.refs, "yaml", parser):
                self.assertEqual(self.run_package(), (0, ""))
                self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_metadata_comments_do_not_supply_links(self):
        self.write(SKILL, '---\nname: demo\ndescription: Review. # <a href="missing.md">Example</a>\n'
                   'other: "Quoted # [Guide](../../references/quoted.md)" # [Missing](also-missing.md)\n'
                   'block: |\n  # [Block guide](../../references/block.md)\n---\n')
        for name in ("quoted", "block"):
            self.write(f"{PLUGIN}/references/{name}.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/quoted.md", files)
        self.assertIn("demo/references/block.md", files)
        self.assertIn('# <a href="missing.md">Example</a>', files["demo/SKILL.md"])

    def test_metadata_html_attribute_rewrites_plugin_root_only_once(self):
        self.write(SKILL, '---\nname: demo\ndescription: |\n'
                   '  <a href=" ${CLAUDE_PLUGIN_ROOT}/templates/finding.md ">Guide</a>\n---\n')
        self.assertEqual(self.run_package(), (0, ""))
        item = self.read_zip("skills/demo.zip")["demo/SKILL.md"]
        self.assertIn('<a href="templates/finding.md">Guide</a>', item)

    def test_ordered_marker_in_a_wrapped_list_label_keeps_the_dependency(self):
        self.write(PLAY, "# Procedure\n\n- [See\n  2. notes](manual.pdf)\n")
        self.write(f"{PLUGIN}/plays/manual.pdf", "manual")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/manual.pdf", self.read_zip("skills/demo.zip"))

    def test_escaped_link_label_does_not_trigger_same_line_fallback(self):
        self.write(SKILL, r"\[Example](sample.md 'optional title')" + "\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_metadata_keeps_markdown_links_and_visible_html_paths(self):
        self.write(SKILL, '---\nname: demo\n'
                   'summary: "Read [the summary guide](../../references/summary.md)."\n'
                   'description: |\n'
                   '  See [the guide](../../references/description-link.md).\n\n'
                   '  <details>\n  Also read ../../references/description-path.md.\n  <a href="../../references/metadata-html.md">Guide</a>\n  </details>\n'
                   '---\n# Demo\n')
        for name in ("description-link", "description-path", "summary", "metadata-html"):
            self.write(f"{PLUGIN}/references/{name}.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("[the guide](references/description-link.md)", files["demo/SKILL.md"])
        self.assertIn("read references/description-path.md.", files["demo/SKILL.md"])
        self.assertIn("[the summary guide](references/summary.md)", files["demo/SKILL.md"])
        self.assertIn("demo/references/description-path.md", files)
        self.assertIn("demo/references/summary.md", files)
        self.assertIn("demo/references/metadata-html.md", files)
        self.assertIn('href="references/metadata-html.md"', files["demo/SKILL.md"])

    def test_inline_url_masking_stops_before_adjacent_quoted_path(self):
        self.write(SKILL, '`["https://owasp.org/","../../references/adjacent.md"]`\n')
        self.write(f"{PLUGIN}/references/adjacent.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/adjacent.md", self.read_zip("skills/demo.zip"))

    def test_local_form_action_is_staged_and_rebased(self):
        self.write(SKILL, '<form action="../../references/quickstart.md">\n'
                   '<button formaction="../../references/button.md">Send</button>\n'
                   '<input type="submit" formaction="../../references/input.md">\n</form>\n')
        for name in ("quickstart", "button", "input"):
            self.write(f"{PLUGIN}/references/{name}.md", "# Quickstart\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/quickstart.md", files)
        self.assertIn('action="references/quickstart.md"', files["demo/SKILL.md"])
        self.assertIn('formaction="references/button.md"', files["demo/SKILL.md"])
        self.assertIn('formaction="references/input.md"', files["demo/SKILL.md"])

    def test_front_matter_html_cannot_hide_the_first_body_link(self):
        self.write(SKILL, '---\nname: demo\ndescription: |\n  <div id="phantom">\n---\n'
                   '# Demo\n[Guide](../../references/after-front-matter.md)\n')
        self.write(f"{PLUGIN}/references/after-front-matter.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/after-front-matter.md", files)
        self.assertEqual(package.refs.anchors(files["demo/SKILL.md"]), {"demo"})

    def test_html_iframe_source_is_a_bundled_reference(self):
        self.write(PLAY, '# Procedure\n\n<iframe src="../references/embedded.md"></iframe>\n')
        self.write(f"{PLUGIN}/references/embedded.md", "# Embedded\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/embedded.md", self.read_zip("skills/demo.zip"))

    def test_multiline_html_attribute_rewrites_its_entire_value(self):
        self.write(SKILL, FILES[SKILL] + '\n> <details>\n> <a href="\n'
                   '>  ../../references/wrapped.md\n> ">Wrapped</a>\n> </details>\n')
        self.write(f"{PLUGIN}/references/wrapped.md", "# Wrapped\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn('<a href="references/wrapped.md">Wrapped</a>', files["demo/SKILL.md"])
        self.assertIn("demo/references/wrapped.md", files)

    def test_multiline_link_title_preserves_offset_for_html_rewrite(self):
        self.write(SKILL, FILES[SKILL] + '\n[Guide](https://owasp.org/guide "Two\nlines")\n'
                   '<a href="../../references/next.md">Next</a>\n')
        self.write(f"{PLUGIN}/references/next.md", "# Next\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn('"Two\nlines")\n<a href="references/next.md">Next</a>', files["demo/SKILL.md"])

    def test_local_srcset_variants_rebase_without_changing_descriptors(self):
        self.write(SKILL, FILES[SKILL] + '\n<img src="../../references/x.png" srcset="'
                   '../../references/x.png&#32;1x, ../../references/x-large.png 2x">\n')
        for name in ("x.png", "x-large.png"):
            self.write(f"{PLUGIN}/references/{name}", "image bytes")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/x-large.png", files)
        self.assertIn('srcset="references/x.png&#32;1x, references/x-large.png 2x"', files["demo/SKILL.md"])

    def test_multiline_html_attribute_backtick_does_not_hide_markdown_link(self):
        self.write(PLAY, '# Procedure\n\nSee <span title="first\nsecond `">tip</span> '
                   '[Guide](../references/multiline.md) and a literal `.\n')
        self.write(f"{PLUGIN}/references/multiline.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/multiline.md", self.read_zip("skills/demo.zip"))

    def test_wrapped_href_inside_list_consumes_list_indentation(self):
        self.write(SKILL, FILES[SKILL] + '\n- <a href="../../references/guid\n  e.md">Guide</a>\n')
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/guide.md", files)
        self.assertIn('<a href="references/guide.md">Guide</a>', files["demo/SKILL.md"])

    def test_html_ids_and_urls_share_attribute_entity_rules(self):
        self.write(SKILL, FILES[SKILL] + '\n<a href="../../references/guide.md#R%26notebook">Guide</a>\n')
        self.write(f"{PLUGIN}/references/guide.md", '<span id="R&notebook">Guide</span>\n')
        self.assertEqual(self.run_package(), (0, ""))

    def test_inline_html_stages_an_image_and_keeps_a_link_fragment(self):
        self.write(SKILL, FILES[SKILL] + '\nSee <img src="../../references/picture.png" alt="Picture"> and '
                   '<a href="../../references/inline.md#notes">the notes</a>.\n')
        self.write(f"{PLUGIN}/references/picture.png", "image bytes")
        self.write(f"{PLUGIN}/references/inline.md", "# Notes\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/picture.png", files)
        self.assertIn('href="references/inline.md#notes"', files["demo/SKILL.md"])

    def test_visible_html_path_is_staged_but_preformatted_example_is_ignored(self):
        self.write(SKILL, FILES[SKILL] + '\n<div>See ../../references/visible.md for details. '
                   '<pre><code>../../references/missing.md</code></pre></div>\n')
        self.write(f"{PLUGIN}/references/visible.md", "# Details\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/visible.md", files)
        self.assertIn("See references/visible.md for details.", files["demo/SKILL.md"])

    def test_html_inline_code_can_cite_a_bundled_path(self):
        self.write(SKILL, '<p>See <code>../../references/inline-code&#46;md</code> for details.</p>\n')
        self.write(f"{PLUGIN}/references/inline-code.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/inline-code.md", files)
        self.assertIn("<code>references/inline-code.md</code>", files["demo/SKILL.md"])

    def test_inline_html_code_in_a_markdown_paragraph_keeps_a_dependency(self):
        self.write(SKILL, "See <code>../../references/inline-code.md</code> for details.\n")
        self.write(f"{PLUGIN}/references/inline-code.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/inline-code.md", self.read_zip("skills/demo.zip"))

    def test_legacy_html_entity_prefix_in_attribute_is_kept_literal(self):
        self.write(SKILL, FILES[SKILL] + '\n<a href="../../references/R&notebook.md">Guide</a>\n')
        self.write(f"{PLUGIN}/references/R&notebook.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/R&notebook.md", files)
        self.assertIn('href="references/R&amp;notebook.md"', files["demo/SKILL.md"])

    def test_rewritten_html_attribute_keeps_filename_template_syntax(self):
        for placeholder in ("*", "&lt;section&gt;"):
            with self.subTest(placeholder=placeholder):
                self.write(SKILL, f'<a href="../../data/asvs/V{placeholder}.md">Sections</a>\n')
                self.assertEqual(self.run_package(), (0, ""))
                files = self.read_zip("skills/demo.zip")
                self.assertIn(f'href="data/asvs/V{placeholder}.md"', files["demo/SKILL.md"])
                self.assertIn("demo/data/asvs/V1.1.md", files)

    def test_indented_html_remains_live_inside_html_containers(self):
        self.write(f"{PLUGIN}/references/indented.md", "# Guide\n")
        for intro in ("# Notes", "<!-- Note -->"):
            with self.subTest(intro=intro):
                self.write(SKILL, f'<details>\n{intro}\n'
                           '    <a href="../../references/indented.md">Guide</a>\n</details>\n')
                self.assertEqual(self.run_package(), (0, ""))
                files = self.read_zip("skills/demo.zip")
                self.assertIn("demo/references/indented.md", files)
                self.assertIn('href="references/indented.md"', files["demo/SKILL.md"])

    def test_backticked_html_link_in_raw_block_is_live_until_the_blank_line(self):
        self.write(SKILL, FILES[SKILL] + '\n<details>\n'
                   '`<a href="../../references/live.md">Guide</a>`\n\n'
                   '`<a href="manual.pdf">Example</a>`\n</details>\n')
        self.write(f"{PLUGIN}/references/live.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/live.md", files)
        self.assertIn('`<a href="references/live.md">Guide</a>`', files["demo/SKILL.md"])
        self.assertIn('`<a href="manual.pdf">Example</a>`', files["demo/SKILL.md"])

    def test_html_fence_mask_cannot_extend_past_its_container(self):
        self.write(SKILL, '> <div>\n> ```\n> </div>\n>\n'
                   '> [Guide](../../references/after-container.md)\n')
        self.write(f"{PLUGIN}/references/after-container.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/after-container.md", self.read_zip("skills/demo.zip"))

    def test_matched_example_fence_can_contain_its_html_closing_tag(self):
        self.write(SKILL, FILES[SKILL] + '\n<details>\n```html\n</details>\n'
                   '<a href="example-only.pdf">Example</a>\n```\n</details>\n')
        self.assertEqual(self.run_package(), (0, ""))

    def test_package_ignores_html_links_in_fenced_example_inside_details(self):
        self.write(SKILL, FILES[SKILL] + '\n<details>\n```html\n'
                   '<a href="manual.pdf">Example</a>\n\n'
                   '${CLAUDE_PLUGIN_ROOT}/references/real.md\n```\n</details>\n')
        self.write(f"{PLUGIN}/references/real.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/real.md", self.read_zip("skills/demo.zip"))

    def test_existing_literal_image_filename_wins_over_placeholder_expansion(self):
        self.write(SKILL, FILES[SKILL] + '\n<img src="../../data/asvs/layoutXXX.png">\n')
        self.write(f"{PLUGIN}/data/asvs/layoutXXX.png", "image bytes")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/asvs/layoutXXX.png", files)
        self.assertIn('src="data/asvs/layoutXXX.png"', files["demo/SKILL.md"])

    def test_percent_encoded_braces_are_literal_in_an_html_asset_name(self):
        self.write(SKILL, FILES[SKILL] + '\n<img src="../../data/diagrams/%7Bdraft%7D.png?view={preview}">\n')
        self.write(f"{PLUGIN}/data/diagrams/{{draft}}.png", "image bytes")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/data/diagrams/{draft}.png", files)
        self.assertIn('src="data/diagrams/%7Bdraft%7D.png?view={preview}"', files["demo/SKILL.md"])

    def test_data_image_does_not_require_a_markdown_dataset(self):
        self.write(PLAY, '# Procedure\n\n<img src="../data/diagrams/overview.png">\n')
        self.write(f"{PLUGIN}/data/diagrams/overview.png", "image bytes")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/diagrams/overview.png", self.read_zip("skills/demo.zip"))

    def test_html_url_path_is_decoded_for_lookup_and_encoded_in_the_archive(self):
        self.write(SKILL, FILES[SKILL] + '\n<details>\n'
                   '<a href="../../references/reading%20notes.md?view=1#notes">Notes</a>\n</details>\n')
        self.write(f"{PLUGIN}/references/reading notes.md", "# Notes\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/reading notes.md", files)
        self.assertIn('href="references/reading%20notes.md?view=1#notes"', files["demo/SKILL.md"])

    def test_image_description_html_is_neither_a_dependency_nor_an_anchor(self):
        self.write(PLAY, '# Procedure\n\n![See <a href="../references/missing.md">Guide</a>]'
                   '(../references/badge.png)\n')
        self.write(f"{PLUGIN}/references/badge.png", "image bytes")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/badge.png", self.read_zip("skills/demo.zip"))
        self.assertFalse(package.refs.has_anchor('![See <span id="notes">Notes</span>](badge.png)', "notes"))

    def test_reference_image_description_does_not_create_an_anchor(self):
        alternative = '<span id="notes">Notes</span>'
        for image, label in ((f"![{alternative}][diagram]", "diagram"),
                             (f"![{alternative}][]", alternative),
                             (f"![{alternative}]", alternative)):
            with self.subTest(image=image):
                content = f"{image}\n\n[{label}]: badge.png\n"
                self.assertFalse(package.refs.has_anchor(content, "notes"))
        self.assertTrue(package.refs.has_anchor(f"![{alternative}][undefined]\n", "notes"))

    def test_inline_html_id_in_wrapped_code_is_not_an_anchor(self):
        self.write(PLAY, "# Procedure\n\n[Guide](../references/guide.md#sample)\n")
        self.write(f"{PLUGIN}/references/guide.md", 'Example `\n<span id="sample">text</span>\n`.\n')
        self.assert_fails("guide.md#sample (no heading)")

    def test_reference_style_label_points_to_the_same_bundled_source(self):
        self.write(PLAY, "# Procedure\n\n[`data/asvs/V1.2.md`][chapter]\n\n"
                   "[chapter]: ../data/asvs/V1.2.md\n")
        self.write(f"{PLUGIN}/data/asvs/V1.2.md", "# Chapter\n")
        source = self.root / PLAY
        plugin = self.root / PLUGIN
        references = package.refs.find_refs(source.read_text(), doc=source, plugin=plugin)
        self.assertEqual([ref.target for ref in references], ["../data/asvs/V1.2.md"])
        self.assertEqual(self.run_package(), (0, ""))

    def test_unsupported_bracketed_declaration_does_not_hide_the_following_link(self):
        self.write(SKILL, 'See <![example]> and <a href="../../references/guide.md">Guide</a>.\n'
                   'See <![unfinished\n\n<a href="../../references/another.md">Another guide</a>.\n')
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.write(f"{PLUGIN}/references/another.md", "# Another guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/guide.md", files)
        self.assertIn("demo/references/another.md", files)
        self.assertIn('<![example]> and <a href="references/guide.md">', files["demo/SKILL.md"])
        self.assertIn('<a href="references/another.md">', files["demo/SKILL.md"])

    def test_html_code_label_uses_the_same_duplicate_dependency_rules(self):
        self.write(PLAY, '# Procedure\n\n[<code>references/guide&#46;md</code>](references/guide.md)\n')
        self.write(f"{PLUGIN}/plays/references/guide.md", "# Local guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/plays/references/guide.md", files)
        self.assertNotIn("demo/references/guide.md", files)
        self.write(f"{PLUGIN}/references/guide.md", "# Root guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_repeated_destination_in_path_label_has_no_archive_root_lookup(self):
        self.write(PLAY, "# Procedure\n\n[`references/guide.md#notes`](references/guide.md#notes)\n")
        self.write(f"{PLUGIN}/plays/references/guide.md", "# Notes\n")
        self.write(f"{PLUGIN}/skills/demo/references/guide.md", "# Skill-local guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_zip_requires_an_independent_inline_label_target_without_a_fragment(self):
        self.write(PLAY, "# Procedure\n\n[`references/dual.md`](references/dual.md)\n")
        self.write(f"{PLUGIN}/references/dual.md", "# Root guide\n")
        self.write(f"{PLUGIN}/plays/references/dual.md", "# Local guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        self.assertEqual(load_zip.skill_errors(archive_path, "demo"), [])
        modified = self.root / "modified.zip"
        with zipfile.ZipFile(archive_path) as original, zipfile.ZipFile(modified, "w") as archive:
            archive.comment = original.comment
            for item in original.infolist():
                if item.filename != "demo/references/dual.md":
                    archive.writestr(item, original.read(item))
        errors = load_zip.skill_errors(modified, "demo")
        self.assertEqual(len(errors), 1)
        self.assertIn("references/dual.md", errors[0])

    def test_zip_checks_an_independent_inline_path_in_a_matching_markdown_label(self):
        self.write(PLAY, "# Procedure\n\n[`references/guide.md#notes`](references/guide.md#notes)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Notes\n")
        self.write(f"{PLUGIN}/plays/references/guide.md", "# Notes\n")
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        self.assertEqual(load_zip.skill_errors(archive_path, "demo"), [])
        modified = self.root / "modified.zip"
        with zipfile.ZipFile(archive_path) as original, zipfile.ZipFile(modified, "w") as archive:
            archive.comment = original.comment
            for item in original.infolist():
                content = original.read(item)
                if item.filename == "demo/references/guide.md":
                    content = b"# Different heading\n"
                archive.writestr(item, content)
        errors = load_zip.skill_errors(modified, "demo")
        self.assertEqual(len(errors), 1)
        self.assertIn("references/guide.md#notes (no heading)", errors[0])

    def test_inline_path_can_name_a_markdown_file_containing_a_hash(self):
        self.write(PLAY, "# Procedure\n\n`../references/C#-guide.md`\n")
        self.write(f"{PLUGIN}/references/C#-guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/C#-guide.md", self.read_zip("skills/demo.zip"))

    def test_literal_directory_with_a_hash_takes_precedence_over_a_fragment(self):
        self.write(PLAY, "# Procedure\n\n`../references/guide.md#draft/`\n")
        self.write(f"{PLUGIN}/references/guide.md#draft/index.md", "# Draft\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md#draft/index.md", self.read_zip("skills/demo.zip"))
        self.assertEqual(load_zip.skill_errors(self.root / "dist/skills/demo.zip", "demo"), [])

    def test_literal_filename_takes_precedence_over_a_fragment(self):
        self.write(PLAY, "# Procedure\n\n`../references/guide.md#notes.md`\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Notes\n")
        self.write(f"{PLUGIN}/references/guide.md#notes.md", "# Actual file\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/guide.md#notes.md", files)
        self.assertNotIn("demo/references/guide.md", files)

    def test_quoted_heading_opening_a_list_does_not_mask_a_link(self):
        self.write(PLAY, "# Procedure\n\n- > # Setup `\n[Guide](../references/list-quote.md) and a literal `.\n")
        self.write(f"{PLUGIN}/references/list-quote.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/list-quote.md", self.read_zip("skills/demo.zip"))

    def test_heading_slug_keeps_escaped_angles_and_autolinks(self):
        self.assertTrue(package.refs.has_anchor(r"# Enter \<name>", "enter-name"))
        self.assertTrue(package.refs.has_anchor("# See <https://owasp.org>", "see-httpsowasporg"))

    def test_heading_slug_keeps_angle_brackets_inside_code(self):
        self.assertTrue(package.refs.has_anchor("# Choose `V<section>.md`\n", "choose-vsectionmd"))

    def test_heading_collision_redirects_links_to_the_original_heading(self):
        self.write(SKILL, "# `${CLAUDE_PLUGIN_ROOT}/data/asvs/`\n\n# dataasvs-1\n\n# `data/asvs/`\n\n"
                   "[Original second heading](#dataasvs)\n")
        self.write(f"{PLUGIN}/skills/demo/references/index.md", "[Same heading](../SKILL.md#dataasvs)\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("[Original second heading](#dataasvs-2)", files["demo/SKILL.md"])
        self.assertIn("../SKILL.md#dataasvs-2", files["demo/references/index.md"])

    def test_heading_redirect_uses_an_unambiguous_alias_when_the_new_slug_is_an_explicit_id(self):
        self.write(SKILL, '<a id="dataasvs-2"></a>\n\n'
                   "# `${CLAUDE_PLUGIN_ROOT}/data/asvs/`\n\n# dataasvs-1\n\n# `data/asvs/`\n\n"
                   "[Original heading](#dataasvs)\n")
        self.assertEqual(self.run_package(), (0, ""))
        skill = self.read_zip("skills/demo.zip")["demo/SKILL.md"]
        self.assertIn('[Original heading](#dataasvs-bundled)', skill)
        self.assertIn('# `data/asvs/` (bundled)', skill)
        self.assertIn('<a id="dataasvs-2"></a>', skill)
        self.assertEqual(load_zip.skill_errors(self.root / "dist/skills/demo.zip", "demo"), [])

    def test_heading_rebase_does_not_redirect_an_earlier_authored_id(self):
        self.write(SKILL, '<a id="claude_plugin_rootdataasvsvxxxmd"></a>\n\n'
                   "# `${CLAUDE_PLUGIN_ROOT}/data/asvs/VXXX.md`\n\n"
                   "[Glossary](#claude_plugin_rootdataasvsvxxxmd)\n")
        self.assertEqual(self.run_package(), (0, ""))
        skill = self.read_zip("skills/demo.zip")["demo/SKILL.md"]
        self.assertIn("[Glossary](#claude_plugin_rootdataasvsvxxxmd)", skill)
        self.assertIn('<a id="claude_plugin_rootdataasvsvxxxmd"></a>', skill)

    def test_inline_html_comment_does_not_supply_a_path_or_fragment(self):
        self.write(SKILL, "Guide. <!-- Historical: ../../references/guide.md#former-heading -->\n"
                   "[Guide](../../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Current heading\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("guide.md#former-heading -->", self.read_zip("skills/demo.zip")["demo/SKILL.md"])

    def test_heading_rewrite_keeps_an_existing_glossary_link_unambiguous(self):
        self.write(SKILL, "# Open `${CLAUDE_PLUGIN_ROOT}/data/asvs/VXXX.md`\n\n"
                   '[Glossary](#open-dataasvsvxxxmd)\n\n<a id="open-dataasvsvxxxmd"></a>\n'
                   '<div aria-labelledby="open-dataasvsvxxxmd">Glossary description.</div>\n\n'
                   "## Glossary\n")
        self.assertEqual(self.run_package(), (0, ""))
        skill = self.read_zip("skills/demo.zip")["demo/SKILL.md"]
        self.assertIn('[Glossary](#open-dataasvsvxxxmd)', skill)
        self.assertIn('<a id="open-dataasvsvxxxmd"></a>', skill)
        self.assertIn('aria-labelledby="open-dataasvsvxxxmd"', skill)
        self.assertIn("# Open `data/asvs/VXXX.md` (bundled)", skill)
        self.assertEqual(load_zip.skill_errors(self.root / "dist/skills/demo.zip", "demo"), [])

    def test_redirect_in_heading_preserves_another_documents_anchor(self):
        entries = {"references/guide.md": b"# Old\n\n# Old\n",
                   "plays/workflow.md": b"# `../references/guide.md#old`\n",
                   "SKILL.md": b"[Workflow](plays/workflow.md#referencesguidemdold)\n"}
        package.redirect_heading_links(entries, {"references/guide.md": {"old": "old-1"}})
        self.assertIn(b"../references/guide.md#old-1", entries["plays/workflow.md"])
        self.assertTrue(package.refs.has_anchor(entries["plays/workflow.md"].decode(), "referencesguidemdold"))
        package.check_links(entries)

    def test_reference_definition_at_the_start_of_a_later_list_item_is_used(self):
        self.write(PLAY, "# Procedure\n\n- Previous item.\n- [guide]: guide.pdf\n\nRead [guide].\n")
        self.write(f"{PLUGIN}/plays/guide.pdf", "PDF bytes")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/guide.pdf", self.read_zip("skills/demo.zip"))

    def test_plugin_root_inside_a_markdown_query_belongs_to_the_link_destination(self):
        self.write(SKILL, "[Guide](../../plays/demo.md?root=${CLAUDE_PLUGIN_ROOT}/data/#procedure)\n"
                   "[Another](../../plays/demo.md?root=${CLAUDE_PLUGIN_ROOT}/missing/)\n")
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        files = self.read_zip("skills/demo.zip")
        self.assertIn("[Guide](plays/demo.md?root=${CLAUDE_PLUGIN_ROOT}/data/#procedure)", files["demo/SKILL.md"])
        self.assertIn("[Another](plays/demo.md?root=${CLAUDE_PLUGIN_ROOT}/missing/)", files["demo/SKILL.md"])
        self.assertEqual(load_zip.skill_errors(archive_path, "demo"), [])

    def test_reference_definition_multiline_titles_do_not_hide_the_destination(self):
        sources = (
            'Read [guide].\n\n[guide]: ../../references/manual.md "First\n  second line"\n',
            'Read [guide].\n\n[guide]:\n  ../../references/manual.md "First\n  second line"\n',
            'Read [guide].\n\n[guide]: ../../references/manual.md\n  "First\n  second line"\n',
        )
        self.write(f"{PLUGIN}/references/manual.md", "# Manual\n")
        for source in sources:
            with self.subTest(source=source):
                self.write(SKILL, source)
                self.assertEqual(self.run_package(), (0, ""))
                files = self.read_zip("skills/demo.zip")
                self.assertIn("demo/references/manual.md", files)
                self.assertNotIn("../../references/manual.md", files["demo/SKILL.md"])
                self.assertIn("second line", files["demo/SKILL.md"])

    def test_markdown_rebasing_does_not_decode_a_query_entity_twice(self):
        self.write(SKILL, "[Guide](../../references/guide.md?mode=&amp;copy;)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("[Guide](references/guide.md?mode=&amp;copy;)", self.read_zip("skills/demo.zip")["demo/SKILL.md"])

    def test_heading_uri_autolinks_contribute_their_visible_text_to_slugs(self):
        self.assertTrue(package.refs.has_anchor("# Source <urn:isbn:9780131103627>\n",
                                                "source-urnisbn9780131103627"))

    def test_reference_definitions_respect_continuations_and_list_indentation(self):
        sources = (
            "Read [guide].\n\n[guide]:\n  ../../references/manual.md\n",
            "100. Read [guide].\n\n     [guide]: ../../references/manual.md\n",
            "> Read [guide].\n>\n> [guide]:\n>   ../../references/manual.md\n",
        )
        self.write(f"{PLUGIN}/references/manual.md", "# Manual\n")
        for source in sources:
            with self.subTest(source=source):
                self.write(SKILL, source)
                self.assertEqual(self.run_package(), (0, ""))
                files = self.read_zip("skills/demo.zip")
                self.assertIn("demo/references/manual.md", files)
                self.assertNotIn("../../references/manual.md", files["demo/SKILL.md"])

    def test_markdown_citations_preserve_url_escapes_queries_and_visible_heading_labels(self):
        self.write(SKILL, "Read [the guide][guide] and [also](../../references/reading%20notes.md?mode=full#reading-notes).\n\n"
                   "[guide]: ../../references/reading%20notes.md?view=full#reading-notes\n")
        self.write(f"{PLUGIN}/references/reading notes.md", "# [Reading notes][source]\n\n[source]: https://owasp.org/\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/reading notes.md", files)
        self.assertIn("[guide]: references/reading%20notes.md?view=full#reading-notes", files["demo/SKILL.md"])
        self.assertIn("[also](references/reading%20notes.md?mode=full#reading-notes)", files["demo/SKILL.md"])
        self.assertEqual(load_zip.skill_errors(self.root / "dist/skills/demo.zip", "demo"), [])

    def test_invalid_url_filename_is_reported_as_a_packaging_error(self):
        self.write(SKILL, "[Invalid](../../references/guide%00.md)\n")
        self.assert_fails("guide%00.md has an invalid destination")

    def test_markdown_link_destinations_keep_trailing_punctuation_and_dot_directories(self):
        self.write(SKILL, "[Guide](../../references/guide.md.) [Skill directory](.) "
                   "[Root](../../plays/demo.md)\n")
        self.write(PLAY, "# Procedure\n\n[Package root](..)\n")
        self.write(f"{PLUGIN}/references/guide.md.", "Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("[Guide](references/guide.md.)", files["demo/SKILL.md"])
        self.assertIn("[Skill directory](.)", files["demo/SKILL.md"])
        self.assertIn("[Package root](..)", files["demo/plays/demo.md"])
        self.assertIn("demo/references/guide.md.", files)

    def test_markdown_network_path_destinations_are_external(self):
        self.write(SKILL, "Read [guide][guide] and [another](//owasp.org/another).\n\n"
                   "[guide]: //owasp.org/guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertEqual(self.read_zip("skills/demo.zip")["demo/SKILL.md"],
                         "Read [guide][guide] and [another](//owasp.org/another).\n\n[guide]: //owasp.org/guide\n")

    def test_reference_definition_decodes_named_entities_in_local_filenames(self):
        self.write(SKILL, "Read [guide][guide].\n\n[guide]: ../../references/guide&amp;notes.md\n")
        self.write(f"{PLUGIN}/references/guide&notes.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/guide&notes.md", files)
        self.assertIn("[guide]: references/guide&notes.md", files["demo/SKILL.md"])

    def test_unfinished_markdown_destination_does_not_hide_the_next_document_link(self):
        self.write(SKILL, r"[Unfinished](Guide\(draft" + "\n\n[Manual](../../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_markdown_destination_entities_and_escapes_resolve_and_preserve_spans(self):
        self.write(SKILL, "Read [local][local], [shared][shared], and [inline](../../references/guide.md#notes&#45;and-details).\n\n"
                   "[local]: #notes&#45;and-details\n"
                   r"[shared]: ../../references/guide\(draft\).md?view=one&#41;two#notes&#45;and-details" "\n\n"
                   "## Notes and details\n")
        for name in ("guide", "guide(draft)"):
            self.write(f"{PLUGIN}/references/{name}.md", "# Notes and details\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/guide(draft).md", files)
        self.assertIn("[shared]: references/guide%28draft%29.md?view=one%29two#notes-and-details", files["demo/SKILL.md"])
        self.assertIn("[inline](references/guide.md#notes-and-details)", files["demo/SKILL.md"])

    def test_unused_definition_does_not_validate_a_path_like_destination(self):
        self.write(SKILL, "[Guide](../../references/manual.md)\n\n"
                   "[retired]: ../../references/manual.md#retired-section\n")
        self.write(f"{PLUGIN}/references/manual.md", "# Manual\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("[retired]: ../../references/manual.md#retired-section",
                      self.read_zip("skills/demo.zip")["demo/SKILL.md"])

    def test_fenced_definition_cannot_shadow_a_live_markdown_reference(self):
        self.write(SKILL, "Read [guide].\n\n```md\n[guide]: example.md\n```\n\n"
                   "[guide]: ../../references/manual.md\n")
        self.write(f"{PLUGIN}/references/manual.md", "# Manual\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("demo/references/manual.md", files)
        self.assertIn("[guide]: references/manual.md", files["demo/SKILL.md"])
        self.assertIn("[guide]: example.md", files["demo/SKILL.md"])

    def test_heading_redirect_checks_used_markdown_reference_definitions(self):
        entries = {
            "references/guide.md": b"# Notes\n\n# Notes\n",
            "SKILL.md": b"See [the Guide][guide].\n\n[Guide]: <references/guide.md#notes>\n[Unused]: missing.md\n",
        }
        package.redirect_heading_links(entries, {"references/guide.md": {"notes": "notes-1"}})
        self.assertIn(b"[Guide]: <references/guide.md#notes-1>", entries["SKILL.md"])
        package.check_links(entries)
        entries["references/guide.md"] = b"# Notes\n"
        with self.assertRaisesRegex(package.PackagingError, r"guide.md#notes-1 .*no heading"):
            package.check_links(entries)

    def test_heading_redirect_can_update_the_same_reference_twice(self):
        entries = {
            "references/a.md": b"# Anchor\n\n# Anchor\n",
            "references/b.md": b"# `../references/a.md#anchor`\n\n# referencesamdanchor\n",
            "SKILL.md": b"[First](references/b.md#initial)\n[Second](references/b.md#initial)\n",
        }
        redirects = {"references/a.md": {"anchor": "anchor-1"}, "references/b.md": {"initial": "referencesamdanchor"}}
        package.redirect_heading_links(entries, redirects)
        self.assertEqual(entries["SKILL.md"].count(b"references/b.md#referencesamdanchor-1"), 2)
        package.check_links(entries)

    def test_heading_redirect_keeps_implicit_checkout_paths_in_data_examples(self):
        entries = {"references/guide.md": b"# Notes\n\n# Notes\n",
                   "data/example.md": b"Use `references/guide.md#notes` and `../references/guide.md#notes`.\n"}
        package.redirect_heading_links(entries, {"references/guide.md": {"notes": "notes-1"}})
        self.assertEqual(entries["data/example.md"],
                         b"Use `references/guide.md#notes` and `../references/guide.md#notes-1`.\n")
        package.check_links(entries)

    def test_heading_redirect_uses_literal_archive_name_with_placeholder_spelling(self):
        entries = {"GuideXXX.md": b"# Newpath\n\n# Newpath\n",
                   "SKILL.md": b"[Jump](GuideXXX.md#newpath)\n"}
        package.redirect_heading_links(entries, {"GuideXXX.md": {"newpath": "newpath-1"}})
        self.assertEqual(entries["SKILL.md"], b"[Jump](GuideXXX.md#newpath-1)\n")

    def test_rebased_inline_fragment_outside_bundle_folders_keeps_its_target(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/skills/demo/guides/manual.md#dataasvs`\n")
        self.write(f"{PLUGIN}/skills/demo/guides/manual.md",
                   "# `${CLAUDE_PLUGIN_ROOT}/data/asvs/`\n\n# dataasvs-1\n\n# `data/asvs/`\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("`guides/manual.md#dataasvs-2`", files["demo/SKILL.md"])

    def test_checkout_example_is_not_a_packaged_dependency(self):
        self.write(SKILL, "Check `./docs/setup.md#environment` in the repository under review.\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_rebased_skill_fragments_redirect_without_touching_a_checkout_example(self):
        self.write(SKILL, "# `${CLAUDE_PLUGIN_ROOT}/data/asvs/`\n\n# dataasvs-1\n\n# `data/asvs/`\n\n"
                   "Checkout example: `SKILL.md#dataasvs`.\n"
                   "Package reference: `${CLAUDE_PLUGIN_ROOT}/skills/demo/SKILL.md#dataasvs`.\n")
        self.write(f"{PLUGIN}/skills/demo/references/index.md",
                   "<div>Package reference: `${CLAUDE_PLUGIN_ROOT}/skills/demo/SKILL.md#dataasvs`.</div>\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("Checkout example: `SKILL.md#dataasvs`.", files["demo/SKILL.md"])
        self.assertIn("Package reference: `SKILL.md#dataasvs-2`.", files["demo/SKILL.md"])
        self.assertIn("Package reference: `../SKILL.md#dataasvs-2`.", files["demo/references/index.md"])

    def test_archive_checker_validates_serialized_inline_paths_outside_bundle_folders(self):
        self.write(SKILL, "Checkout example: `./docs/setup.md#environment`.\n"
                   "Guide: `${CLAUDE_PLUGIN_ROOT}/skills/demo/guides/guide.md#setup`.\n")
        self.write(f"{PLUGIN}/skills/demo/guides/guide.md", "# Setup\n")
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        self.assertEqual(load_zip.skill_errors(archive_path, "demo"), [])
        modified = self.root / "modified.zip"
        with zipfile.ZipFile(archive_path) as original, zipfile.ZipFile(modified, "w") as archive:
            archive.comment = original.comment
            for item in original.infolist():
                content = original.read(item)
                if item.filename == "demo/guides/guide.md":
                    content = b"# Different heading\n"
                archive.writestr(item, content)
        errors = load_zip.skill_errors(modified, "demo")
        self.assertEqual(len(errors), 1)
        self.assertIn("guides/guide.md#setup (no heading)", errors[0])

    def test_archive_checker_rejects_removed_reference_comments(self):
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        for remove_index in (False, True):
            modified = self.root / "stripped.zip"
            with zipfile.ZipFile(archive_path) as original, zipfile.ZipFile(modified, "w") as archive:
                if not remove_index:
                    archive.comment = original.comment
                for name in original.namelist():
                    archive.writestr(name, original.read(name))
            errors = load_zip.skill_errors(modified, "demo")
            self.assertEqual(len(errors), 1)
            self.assertIn("missing or inconsistent inline path index", errors[0])

    def test_archive_comments_are_utf8_for_a_non_ascii_member_name(self):
        item = f"{PLUGIN}/skills/demo/Café.md"
        self.write(item, "`${CLAUDE_PLUGIN_ROOT}/plays/demo.md#procedure`\n")
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        with zipfile.ZipFile(archive_path) as archive:
            info = archive.getinfo("demo/Café.md")
            self.assertTrue(info.flag_bits & 0x800)
            self.assertTrue(info.comment.decode("utf-8").startswith("sap-inline-paths-v1"))
        self.assertEqual(load_zip.skill_errors(archive_path, "demo"), [])

    def test_archive_metadata_handles_many_inline_path_occurrences(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/plays/demo.md`\n" * 22000)
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        with zipfile.ZipFile(archive_path) as archive:
            self.assertLess(len(archive.infolist()), package.LIMIT)
        self.assertEqual(load_zip.skill_errors(archive_path, "demo"), [])

    def test_skill_owned_data_document_keeps_its_inline_anchor_validation(self):
        self.write(f"{PLUGIN}/skills/demo/data/guide.md", "Open `references/manual.md#setup`.\n")
        self.write(f"{PLUGIN}/references/manual.md", "# Overview\n")
        self.assert_fails("references/manual.md#setup (no heading)")
        self.write(f"{PLUGIN}/references/manual.md", "# Setup\n")
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        self.assertEqual(load_zip.skill_errors(archive_path, "demo"), [])
        modified = self.root / "modified.zip"
        with zipfile.ZipFile(archive_path) as original, zipfile.ZipFile(modified, "w") as archive:
            archive.comment = original.comment
            for item in original.infolist():
                content = original.read(item)
                if item.filename == "demo/references/manual.md":
                    content = b"# Different heading\n"
                archive.writestr(item, content)
        errors = load_zip.skill_errors(modified, "demo")
        self.assertEqual(len(errors), 1)
        self.assertIn("references/manual.md#setup (no heading)", errors[0])

    def test_archive_metadata_matches_physical_crlf_yaml_continuations(self):
        self.write(f"{PLUGIN}/references/guide.md", "# Notes\n")
        self.write(f"{PLUGIN}/plays/references/guide.md", "# Notes\n")
        description = 'description: "[`references/guide.md' + chr(92) + '\r\n'
        content = ('---\r\n' + description + '  #notes`](references/guide.md#notes)"\r\n---\r\n'
                   '# Procedure\r\n')
        (self.root / PLAY).write_bytes(content.encode("utf-8"))
        self.assertEqual(self.run_package(), (0, ""))
        self.assertEqual(load_zip.skill_errors(self.root / "dist/skills/demo.zip", "demo"), [])

    def test_archive_checker_rejects_stale_inline_path_metadata(self):
        self.write(SKILL, "Guide: `${CLAUDE_PLUGIN_ROOT}/skills/demo/guides/guide.md#setup`.\n")
        self.write(f"{PLUGIN}/skills/demo/guides/guide.md", "# Setup\n")
        self.assertEqual(self.run_package(), (0, ""))
        archive_path = self.root / "dist/skills/demo.zip"
        modified = self.root / "modified.zip"
        with zipfile.ZipFile(archive_path) as original, zipfile.ZipFile(modified, "w") as archive:
            archive.comment = original.comment
            for item in original.infolist():
                content = original.read(item)
                if item.filename == "demo/SKILL.md":
                    content = content.replace(b"#setup", b"#setup-old")
                archive.writestr(item, content)
        errors = load_zip.skill_errors(modified, "demo")
        self.assertEqual(len(errors), 1)
        self.assertIn("stale rebased inline paths", errors[0])

    def test_rebased_filename_only_fragment_is_validated(self):
        self.write(SKILL, "`${CLAUDE_PLUGIN_ROOT}/skills/demo/SKILL.md#missing`\n")
        self.assert_fails("SKILL.md#missing (no heading)")

    def test_rebased_unquoted_html_url_preserves_query(self):
        self.write(SKILL, "<div><a href=../../references/guide.md?view=full#notes>Guide</a></div>\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Notes\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("href=references/guide.md?view=full#notes", self.read_zip("skills/demo.zip")["demo/SKILL.md"])
        self.write(f"{PLUGIN}/references/guide.md", "# Other heading\n")
        self.assert_fails("guide.md?view=full#notes (no heading)")

    def test_rebased_heading_template_keeps_the_original_anchor(self):
        self.write(SKILL, "# Guide `${CLAUDE_PLUGIN_ROOT}/data/asvs/VXXX.md`\n\n"
                   "[Jump](#guide-claude_plugin_rootdataasvsvxxxmd)\n")
        self.assertEqual(self.run_package(), (0, ""))
        content = self.read_zip("skills/demo.zip")["demo/SKILL.md"]
        self.assertIn("`data/asvs/VXXX.md`", content)
        self.assertTrue(package.refs.has_anchor(content, "guide-claude_plugin_rootdataasvsvxxxmd"))

    def test_shared_play_html_link_rebases_skill_owned_directory(self):
        self.write(PLAY, '# Procedure\n\n<details>\n'
                   '<a href="../skills/demo/references/">References</a>\n</details>\n')
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn('href="../references/"', files["demo/plays/demo.md"])
        self.assertIn("demo/references/index.md", files)

    def test_heading_opening_a_list_does_not_mask_next_paragraph(self):
        self.write(PLAY, "# Procedure\n\n- ## Setup `\n"
                   "  See **../references/guide.md** and a literal `.\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_pipe_in_atx_heading_does_not_start_a_table(self):
        self.assertTrue(package.refs.has_anchor("# Notes | Details\n--- | ---\n", "notes--details"))

    def test_table_followed_by_thematic_break_produces_no_setext_anchor(self):
        table = "| Field | Value |\n| --- | --- |\n| A | B |\n---\n"
        self.assertEqual(package.refs.anchors(table), set())

    def test_front_matter_and_reference_definition_titles_produce_no_anchors(self):
        text = ('---\ntitle: Guide\n---\n\n[ref]: https://owasp.org "<a id=notes>"\n'
                '[next]: https://owasp.org\n  "<a id=phantom>"\n')
        self.assertEqual(package.refs.anchors(text), set())

    def test_html_text_in_a_link_title_is_not_an_anchor(self):
        for title in ('"<a id=notes>"', "'<a id=notes>'", "(<a id=notes>)", '"Visible\n<a id=notes>"'):
            with self.subTest(title=title):
                text = f"[Guide](https://owasp.org/guide {title})\n"
                self.assertFalse(package.refs.has_anchor(text, "notes"))

    def test_setext_heading_keeps_text_within_list_and_quote_containers(self):
        for text in ("- Release\n  notes\n  ---\n", "> Release\n> notes\n> ---\n", "> Release\nnotes\n> ---\n"):
            with self.subTest(text=text):
                self.assertEqual(package.refs.anchors(text), {"release-notes"})

    def test_inline_path_can_reference_a_setext_heading(self):
        self.write(PLAY, "# Procedure\n\n`../references/guide.md#reading-notes`\n")
        self.write(f"{PLUGIN}/references/guide.md", "Reading\nnotes\n------\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_inline_data_path_rebases_and_preserves_fragment(self):
        self.write(SKILL, FILES[SKILL] + "`../../data/asvs/V1.1.md#section`\n")
        self.write(f"{PLUGIN}/data/asvs/V1.1.md", "# Section\n\n`../../data/asvs/V1.1.md#section`\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertIn("`data/asvs/V1.1.md#section`", files["demo/SKILL.md"])
        self.assertIn("`../../data/asvs/V1.1.md#section`", files["demo/data/asvs/V1.1.md"])

    def test_large_list_marker_gap_is_code_indent_inside_the_item(self):
        self.write(PLAY, "# Procedure\n\n10.     [Example](example.md)\n\n"
                   "    [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_nested_list_markers_on_one_line_keep_a_later_link_visible(self):
        self.write(PLAY, "# Procedure\n\n- - - Setup\n\n      [Guide](../references/guide.md)\n")
        self.write(f"{PLUGIN}/references/guide.md", "# Guide\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/references/guide.md", self.read_zip("skills/demo.zip"))

    def test_table_rows_without_cell_separators_stay_separate(self):
        self.write(PLAY, "# Procedure\n\nResource | Evidence\n--- | ---\n"
                   "Literal `\nDataset ../data/asvs/V1.1.md and a literal `\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_external_table_cell_does_not_hide_a_following_local_reference(self):
        self.write(PLAY, "# Procedure\n\n| Resource | Dataset |\n|---|---|\n"
                   "|[Online guide](https://example.invalid/guide)|../data/asvs/V1.1.md|\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_escaped_backtick_before_code_span_does_not_expose_its_link(self):
        self.write(PLAY, "# Procedure\n\n" + r"\``[example](example.md)`" + "\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_link_label_with_a_fragment_does_not_add_a_second_path(self):
        self.write(PLAY, "# Procedure\n\n"
                   "[See `./data/other.md#section`](./data/other.md#section)\n")
        self.write(f"{PLUGIN}/plays/data/other.md", "# Section\n")
        self.assertEqual(self.run_package(), (0, ""))

    def test_heading_nested_in_ordered_list_preserves_data_reference(self):
        self.write(PLAY, "# Procedure\n1. Setup\n    # Heading `\n    `../data/asvs/`\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/V1.1.md", self.read_zip("skills/demo.zip"))

    def test_quoted_inline_backticks_are_not_a_fence_opener(self):
        self.write(PLAY, "# Procedure\n> ```example```\n> [Sibling](other.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_indented_backticks_in_quote_do_not_hide_later_links(self):
        self.write(PLAY, "# Procedure\n>     ```text\n>\n> [Sibling](other.md)\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/plays/other.md", self.read_zip("skills/demo.zip"))

    def test_multiline_code_span_stages_hidden_path(self):
        self.write(PLAY, "# Procedure\n`\n../data/asvs/README.md\n`\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/README.md", self.read_zip("skills/demo.zip"))

    def test_escaped_bracket_does_not_hide_a_path_reference(self):
        self.write(PLAY, "# Procedure\n\n" + r"\[See `../data/asvs/README.md`](https://example.invalid)" + "\n")
        self.assertEqual(self.run_package(), (0, ""))
        self.assertIn("demo/data/asvs/README.md", self.read_zip("skills/demo.zip"))

    def test_template_rebasing_preserves_a_document_relative_directory(self):
        self.write(f"{PLUGIN}/skills/demo/references/index.md", "`../references/data/section-XXX.md`\n")
        self.write(f"{PLUGIN}/skills/demo/references/data/section-one.md", "section\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertEqual(files["demo/references/index.md"], "`../references/data/section-XXX.md`\n")

    def test_root_link_keeps_its_anchor_when_packaged(self):
        self.write(f"{PLUGIN}/data/asvs/V1.1.md", "# Section\n")
        self.write(f"{PLUGIN}/references/linked.md",
                   "[section](${CLAUDE_PLUGIN_ROOT}/data/asvs/V1.1.md#section)\n")
        self.assertEqual(self.run_package(), (0, ""))
        files = self.read_zip("skills/demo.zip")
        self.assertEqual(files["demo/references/linked.md"], "[section](../data/asvs/V1.1.md#section)\n")

    def test_plain_prose_path_keeps_its_fragment_for_archive_validation(self):
        self.write(PLAY, "# Procedure\n\nSee ../references/guidance.md#missing.\n")
        self.write(f"{PLUGIN}/references/guidance.md", "# Guidance\n")
        self.assert_fails("guidance.md#missing (no heading)")

    def test_fails_on_missing_heading_in_packaged_inline_path(self):
        self.write(f"{PLUGIN}/data/asvs/V1.1.md", "# Section\n\n`../../data/asvs/V1.1.md#missing`\n")
        self.assert_fails("V1.1.md#missing (no heading)")

    def test_fails_on_missing_heading_in_packaged_markdown(self):
        self.write(f"{PLUGIN}/references/linked.md",
                   "[back](../plays/demo.md#missing-heading)\n")
        self.assert_fails("demo.md#missing-heading")

    def test_fails_over_the_file_limit(self):
        for number in range(package.LIMIT):
            self.write(f"{PLUGIN}/data/asvs/V9.{number}.md", "x\n")
        self.assert_fails("upload limit")

    def test_plugin_zip_has_the_plugin_as_root_and_the_licenses(self):
        self.assertEqual(self.run_package("plugins"), (0, ""))
        files = self.read_zip("plugins/demo-plugin.zip")
        self.assertIn("skills/demo/SKILL.md", files)
        self.assertIn("LICENSE.md", files)
        self.assertIn("THIRD_PARTY_NOTICES.md", files)
        self.assertNotIn("CLAUDE.md", files)


if __name__ == "__main__":
    unittest.main()
