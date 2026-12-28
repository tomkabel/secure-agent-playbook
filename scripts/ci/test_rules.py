"""One passing and one failing fixture for every rule in rules.py."""
import http.client
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import links  # noqa: E402
import rules  # noqa: E402

CODE = "plugins/code-security-skills"
AI = "plugins/ai-security-skills"
SKILL = f"{CODE}/skills/demo/SKILL.md"
PLAY = f"{CODE}/plays/demo.md"
AGENT = f"{CODE}/agents/lead.md"

GROUND = "## Ground rules\n\n" + "".join(f"- **{n}**: x\n" for n in rules.REVIEW_LABELS)
SKILL_TEXT = f"""---
name: demo
description: Use when reviewing a demo.
license: CC-BY-4.0
---

# Demo

Read [plays/demo.md](../../plays/demo.md) first.

{GROUND}
## Steps

Cite V1.1, V1.1.1, v5.0.0-1.1.1 and V1 (Encoding and Sanitization). See [steps](#steps).
"""
BASE = {
    SKILL: SKILL_TEXT,
    PLAY: "# Play\n\nReport with [template](../templates/finding.md).\n",
    AGENT: ("---\nname: lead\ndescription: d\ntools: Read, Agent\nmodel: sonnet\n"
            "skills: demo\n---\n\nDispatch specialist agents. "
            "Use `${CLAUDE_PLUGIN_ROOT}/templates/finding.md`.\n"),
    f"{CODE}/templates/finding.md": "# Finding\n",
    f"{AI}/templates/finding.md": "# Finding\n",
    f"{CODE}/data/asvs/V1.1.md": ("# V1 Encoding and Sanitization\n\n# V1.1 Architecture\n\n"
                                  "| **1.1.1** | Verify. | 1 |\n"),
    f"{CODE}/data/asvs/README.md": "| V1 | Encoding and Sanitization | V1.1 |\n",
    "data/aisvs/C1.1.md": "| **1.1.1** | Verify. | 1 |\n",
    f"{AI}/data/aisvs/C1.1.md": "| **1.1.1** | Verify. | 1 |\n",
}


class RuleTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for path, text in BASE.items():
            self.write(path, text)

    def write(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text, encoding="utf-8")

    def replace(self, path, old, new):
        text = (self.root / path).read_text(encoding="utf-8")
        self.assertIn(old, text)
        self.write(path, text.replace(old, new))

    def assert_passes(self, name):
        self.assertEqual(rules.check(self.root, only={name}), [])

    def assert_fails(self, name, path, fragment):
        found = rules.check(self.root, only={name})
        self.assertTrue(any(f[1] == path and fragment in f[3] for f in found), found)

    def test_advisory_urls_include_html_blocks_but_skip_code_fences(self):
        self.write(PLAY, '<details>\n<a href="https://owasp.org/guide">Guide</a>\n<video src="https://owasp.org/media.mp4" poster="https://owasp.org/poster.png"></video>\n</details>\n\n'
                   '```text\nhttps://owasp.org/literal\n```\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/guide", urls)
        self.assertIn("https://owasp.org/media.mp4", urls)
        self.assertIn("https://owasp.org/poster.png", urls)
        self.assertNotIn("https://owasp.org/literal", urls)

    def test_advisory_keeps_html_queries_and_citations_and_skips_nested_fences(self):
        self.write(PLAY, '<details>\nhttps://owasp.org/guide?view=full&lang=en\n'
                   '<blockquote cite="https://owasp.org/citation">Quote</blockquote>\n'
                   '<link rel="canonical" href="https://owasp.org/canonical">\n'
                   '<embed src="https://owasp.org/embedded.pdf">\n'
                   '<object data="https://owasp.org/object.pdf"></object>\n'
                   '<script src="https://owasp.org/script.js">"https://owasp.org/literal-script"</script>\n'
                   '<form action="https://owasp.org/search"></form>\n'
                   '<img srcset="https://owasp.org/small.png 1x, data:image/png;base64,AAAA 2x, '
                   'https://owasp.org/large.png 3x">\n'
                   '```text\nhttps://owasp.org/example-path\n\n```\n</details>\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/guide?view=full&lang=en", urls)
        self.assertIn("https://owasp.org/citation", urls)
        self.assertIn("https://owasp.org/canonical", urls)
        self.assertIn("https://owasp.org/embedded.pdf", urls)
        self.assertIn("https://owasp.org/object.pdf", urls)
        self.assertIn("https://owasp.org/script.js", urls)
        self.assertIn("https://owasp.org/search", urls)
        self.assertNotIn("https://owasp.org/literal-script", urls)
        self.assertIn("https://owasp.org/small.png", urls)
        self.assertIn("https://owasp.org/large.png", urls)
        self.assertNotIn("https://owasp.org/example-path", urls)

    def test_advisory_keeps_unquoted_html_query_values(self):
        url = "https://owasp.org/guide?view=full&lang=en"
        self.write(PLAY, f"<div><a href={url}>Guide</a></div>\n")
        urls, _, _ = links.cited(self.root)
        self.assertIn(url, urls)
        self.assertNotIn("https://owasp.org/guide?view", urls)

    def test_advisory_encodes_spaces_and_recovers_from_an_invalid_url(self):
        with mock.patch.object(links.urllib.request, "urlopen", side_effect=http.client.InvalidURL("invalid URL")) as open_url:
            self.assertEqual(links.fetch("https://owasp.org/reading notes", 0), ("invalid URL", b""))
        self.assertEqual(open_url.call_args.args[0].full_url, "https://owasp.org/reading%20notes")

    def test_advisory_applies_the_same_prose_url_boundary_inside_html(self):
        self.write(PLAY, "<div>See [https://owasp.org/guide]</div>\n")
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/guide", urls)
        self.assertNotIn("https://owasp.org/guide]", urls)

    def test_advisory_preserves_parsed_html_url_punctuation(self):
        self.write(PLAY, '<div><a href="https://owasp.org/guide?label=one&#41;two&amp;view=full;">Guide</a></div>\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/guide?label=one)two&view=full;", urls)
        self.assertNotIn("https://owasp.org/guide?label=one", urls)

    def test_advisory_decodes_quoted_metadata_urls_at_the_physical_line(self):
        scalar = r'"See\n<a href=\"https://owasp.org/guide?label=one&#41;two\">Guide</a>."'
        for number, metadata in ((3, f"name: demo\ndescription: {scalar}"), (2, f"{{name: demo, description: {scalar}}}")):
            with self.subTest(metadata=metadata):
                self.write(PLAY, f"---\n{metadata}\n---\n")
                urls, _, _ = links.cited(self.root)
                self.assertEqual(urls["https://owasp.org/guide?label=one)two"], f"{PLAY}:{number}")

    def test_advisory_folds_a_wrapped_html_url_in_metadata(self):
        self.write(PLAY, '---\ndescription: >\n  See <a href="https://owasp.org/reading\n'
                   '  notes">Guide</a>.\n---\n')
        urls, _, _ = links.cited(self.root)
        self.assertEqual(urls["https://owasp.org/reading notes"], f"{PLAY}:3")

    def test_advisory_locates_urls_after_a_yaml_line_continuation(self):
        first_line = 'description: "Read ' + chr(92)
        last_line = r'  <a href=\"https://owasp.org/continued\">Guide</a>"'
        self.write(PLAY, "\n".join(("---", first_line, last_line, "---", "")))
        urls, _, _ = links.cited(self.root)
        self.assertEqual(urls["https://owasp.org/continued"], f"{PLAY}:3")

    def test_advisory_collects_urls_from_top_level_yaml_flow_mapping(self):
        self.write(PLAY, '---\n{"name":"demo","docs.url":"See https://owasp.org/flow-metadata for guidance."}\n---\n')
        urls, _, _ = links.cited(self.root)
        self.assertEqual(urls["https://owasp.org/flow-metadata"], f"{PLAY}:2")

    def test_advisory_ignores_fences_in_anchored_yaml_scalars(self):
        self.write(PLAY, '---\ndescription: &shared |\n  ```text\n  https://owasp.org/example\n'
                   '  ```\n\n  https://owasp.org/citation\nreuse: *shared\n---\n')
        urls, _, _ = links.cited(self.root)
        self.assertNotIn("https://owasp.org/example", urls)
        self.assertEqual(urls["https://owasp.org/citation"], f"{PLAY}:7")

    def test_advisory_ignores_a_fenced_example_in_a_yaml_sequence_mapping(self):
        self.write(PLAY, '---\nmetadata:\n  - title: "Example"\n    description: |\n'
                   '      ```text\n      https://owasp.org/example\n      ```\n\n'
                   '      https://owasp.org/citation\n---\n')
        urls, _, _ = links.cited(self.root)
        self.assertNotIn("https://owasp.org/example", urls)
        self.assertEqual(urls["https://owasp.org/citation"], f"{PLAY}:9")

    def test_advisory_scans_each_flow_item_without_markdown_state_from_neighbors(self):
        self.write(PLAY, "---\nlinks: ['a tick `',\n  'https://owasp.org/between',\n  '` another']\n---\n")
        urls, _, _ = links.cited(self.root)
        self.assertEqual(urls["https://owasp.org/between"], f"{PLAY}:3")

    def test_advisory_collects_urls_in_yaml_sequences_and_multiline_values(self):
        self.write(PLAY, '---\nlinks: [https://owasp.org/first,https://owasp.org/second]\n'
                   'mapping: {primary: https://owasp.org/mapping}\nsources:\n- https://owasp.org/list\nsource: >\n  https://owasp.org/folded\n'
                   'description: |\n  See https://owasp.org/description for details.\n'
                   '  <a href="https://owasp.org/metadata-link">Guide</a>\n  ```text\n'
                   '  https://owasp.org/example-only\n  ```\n---\n')
        urls, _, _ = links.cited(self.root)
        for path in ("first", "second", "mapping", "list", "folded", "description", "metadata-link"):
            self.assertIn(f"https://owasp.org/{path}", urls)
        self.assertNotIn("https://owasp.org/example-only", urls)

    def test_advisory_keeps_plain_metadata_urls_but_ignores_non_http_destinations(self):
        self.write(PLAY, '---\nsource: "https://owasp.org/metadata"\n---\n\n'
                   '<details>\n<a href="mailto:contact@example.org?body=https://owasp.org/embedded">Email</a>\n'
                   'Read https://owasp.org/visible-text.\n</details>\n')
        urls, _, _ = links.cited(self.root)
        self.assertEqual(urls["https://owasp.org/metadata"], f"{PLAY}:2")
        self.assertIn("https://owasp.org/visible-text", urls)
        self.assertNotIn("https://owasp.org/embedded", urls)

    def test_advisory_does_not_pair_backticks_across_raw_html_paragraphs(self):
        self.write(PLAY, '<div>\n<p>One literal `.</p>\n'
                   '<p><a href="https://owasp.org/real">Guide</a></p>\n'
                   '<p>Another literal `.</p>\n</div>\n')
        urls, _, _ = links.cited(self.root)
        self.assertEqual(urls["https://owasp.org/real"], f"{PLAY}:3")

    def test_advisory_ignores_backticked_html_inside_a_raw_block(self):
        self.write(PLAY, '<details>\n`<a href="https://owasp.org/example">Example</a>`\n'
                   '<a href="https://owasp.org/real">Guide</a>\n</details>\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/real", urls)
        self.assertNotIn("https://owasp.org/example", urls)

    def test_advisory_handles_mixed_relative_and_http_html_url_lists(self):
        self.write(PLAY, 'See <a href="https://owasp.org/guide" ping="../relative https://owasp.org/ping">Guide</a>.\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/ping", urls)
        self.assertIn("https://owasp.org/guide", urls)

    def test_advisory_parses_inline_html_targets_without_tooltip_examples(self):
        self.write(PLAY, 'See <span title="Example `https://owasp.org/tooltip`">tip</span> and '
                   '<a href="https://owasp.org/actual">the guide</a>.\n\n<https://owasp.org/autolink>\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/actual", urls)
        self.assertIn("https://owasp.org/autolink", urls)
        self.assertNotIn("https://owasp.org/tooltip", urls)

    def test_advisory_ignores_code_contents_in_inline_html(self):
        self.write(PLAY, r'---' + "\n" + r'description: "Read <code>https:\/\/owasp.org/example</code>."'
                   + "\n---\n\n" + "See <code><span>https://owasp.org/inline-example</span> "
                   "[Example](https://owasp.org/inline-markdown)</code> and https://owasp.org/real.\n")
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/real", urls)
        for path in ("example", "inline-example", "inline-markdown"):
            self.assertNotIn(f"https://owasp.org/{path}", urls)

    def test_advisory_excludes_code_inside_text_that_resembles_a_link_title(self):
        self.write(PLAY, 'See ](notes.md "example `https://owasp.org/example`") and https://owasp.org/real.\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/real", urls)
        self.assertNotIn("https://owasp.org/example", urls)

    def test_advisory_skips_multiline_code_spans_in_paragraphs(self):
        self.write(PLAY, "Example follows\n    ```\n"
                   "    https://owasp.org/literal-inline\n    ```\n\nhttps://owasp.org/visible\n")
        urls, _, _ = links.cited(self.root)
        self.assertNotIn("https://owasp.org/literal-inline", urls)
        self.assertIn("https://owasp.org/visible", urls)

    def test_advisory_html_entities_preserve_the_physical_source_line(self):
        self.write(PLAY, "<p>Read &#10;&#10;https://owasp.org/physical-line?one=1&amp;two=2</p>\n")
        urls, _, _ = links.cited(self.root)
        self.assertEqual(urls["https://owasp.org/physical-line?one=1&two=2"], f"{PLAY}:1")

    def test_advisory_resets_unclosed_preformatted_state_between_markdown_containers(self):
        self.write(PLAY, '> <pre>\n> https://owasp.org/literal\n\n'
                   'Read <a href="https://owasp.org/real">the citation</a>.\n')
        urls, _, _ = links.cited(self.root)
        self.assertNotIn("https://owasp.org/literal", urls)
        self.assertEqual(urls["https://owasp.org/real"], f"{PLAY}:4")

    def test_advisory_urls_skip_preformatted_html_example_text(self):
        self.write(PLAY, '<details>\n<a href="https://owasp.org/guide">Guide</a>\n'
                   '<pre>```text\nhttps://owasp.org/literal\n```</pre>\n'
                   '<p><code>https://owasp.org/inline-literal</code></p>\n'
                   '<pre>Read <a href="https://owasp.org/preformatted-guide">the guide</a></pre>\n'
                   '<code><a href="https:&#47;&#47;owasp.org/coded-guide">the guide</a></code>\n</details>\n')
        urls, _, _ = links.cited(self.root)
        self.assertIn("https://owasp.org/guide", urls)
        self.assertNotIn("https://owasp.org/literal", urls)
        self.assertNotIn("https://owasp.org/preformatted-guide", urls)
        self.assertNotIn("https://owasp.org/coded-guide", urls)
        self.assertNotIn("https://owasp.org/inline-literal", urls)

    def test_r1_allowed_tools(self):
        self.replace(SKILL, "license:", "allowed-tools: Read, Grep\nlicense:")
        self.assert_passes("R1")
        self.replace(SKILL, "Read, Grep", "Read, Bash(git:*)")
        self.assert_fails("R1", SKILL, "Bash")

    def test_r2_frontmatter(self):
        self.assert_passes("R2")
        self.replace(SKILL, "Use when reviewing a demo.", "Reviews a demo.")
        self.replace(SKILL, "name: demo", "name: other")
        self.replace(SKILL, "CC-BY-4.0", "MIT")
        for fragment in ("when to use", "folder name", "license"):
            self.assert_fails("R2", SKILL, fragment)

    def test_r2_requires_both_licenses_for_the_aisvs_bundle(self):
        path = f"{AI}/skills/ai-security-verification/SKILL.md"
        frontmatter = SKILL_TEXT.replace("name: demo", "name: ai-security-verification")
        self.write(path, frontmatter)
        self.assert_fails("R2", path, "CC-BY-4.0 AND CC-BY-SA-4.0")
        self.write(path, frontmatter.replace("CC-BY-4.0", "CC-BY-4.0 AND CC-BY-SA-4.0"))
        self.assert_passes("R2")

    def test_r3_citations(self):
        self.assert_passes("R3")
        self.write(f"{CODE}/plays/orphan.md", "# Orphan\n")
        self.assert_fails("R3", f"{CODE}/plays/orphan.md", "no SKILL.md")
        self.replace(SKILL, "Read [plays/demo.md](../../plays/demo.md) first.", "")
        self.assert_fails("R3", SKILL, "does not cite its play")

    def test_r3_requires_a_play_citation_beyond_an_image(self):
        self.write(SKILL, '<img src="../../plays/demo.md" alt="Demo">\n')
        self.assert_fails("R3", SKILL, "does not cite its play")
        self.write(SKILL, '<a href="../../plays/demo.md">Read the play</a>\n')
        self.assert_passes("R3")

    def test_r3_uses_the_actual_destination_with_a_repeated_path_label(self):
        self.write(f"{CODE}/skills/demo/plays/demo.md", "# Local play\n")
        self.replace(SKILL, "[plays/demo.md](../../plays/demo.md)", "[`plays/demo.md`](plays/demo.md)")
        self.assert_fails("R3", SKILL, "does not cite its play")

    def test_r4_reports_invalid_decoded_paths_at_the_reference(self):
        self.write(SKILL, "[Invalid](../../references/guide%00.md)\n")
        self.assert_fails("R4", SKILL, "guide%00.md has an invalid destination")

    def test_r4_references(self):
        self.write(f"{CODE}/skills/demo/references/index.md", "[one](../../../data/asvs/V1.1.md)\n")
        self.replace(SKILL, "## Steps\n", "## Steps\n\nSee `references/index.md`.\n"
                     "```\n[not a link](../../../../nowhere.md)\n```\n")
        self.replace(SKILL, "## Steps\n", "## Steps\n\n[play](../../plays/demo.md#play)\n")
        self.assert_passes("R4")
        for text, fragment in (
            ("[x](../../plays/gone.md)", "does not exist"),
            ("`data/opencre/CWE-XXX.md`", "does not exist"),
            ("See templates/gone.md for it.", "does not exist"),
            ("[x](../../../../data/aisvs/C1.1.md)", "outside the plugin"),
            ("[x](#no-such-heading)", "no heading"),
            ("[x](../../plays/demo.md#no-such-heading)", "no heading"),
        ):
            with self.subTest(text):
                self.write(SKILL, SKILL_TEXT + text + "\n")
                self.assert_fails("R4", SKILL, fragment)
        self.write(AGENT, "`${CLAUDE_PLUGIN_ROOT}/data/gone/`\n")
        self.assert_fails("R4", AGENT, "does not exist")

    def test_r4_play_data_paths(self):
        self.write(SKILL, SKILL_TEXT + "`data/asvs/V1.1.md`\n")
        for text in (
            "`../data/asvs/V1.1.md`",
            "`../data/asvs/V<section>.md`",
            "`${CLAUDE_PLUGIN_ROOT}/data/asvs/V1.1.md`",
        ):
            with self.subTest(text):
                self.write(PLAY, text + "\n")
                self.assert_passes("R4")
        for text, fragment in (
            ("`data/asvs/V1.1.md`", "must be relative to the play"),
            ("See data/asvs/V1.1.md", "must be relative to the play"),
            ("[section](data/asvs/V1.1.md)", "must be relative to the play"),
            ("`../data/asvs/V1.1.md#no-such-heading`", "no heading"),
            ("`../data/asvs/missing.md`", "does not exist"),
            ("[section](data/asvs/missing.md)", "does not exist"),
        ):
            with self.subTest(text):
                self.write(PLAY, text + "\n")
                self.assert_fails("R4", PLAY, fragment)

    def test_r4_uses_the_link_destination_for_a_path_label(self):
        self.write(PLAY, "[`data/asvs/V1.1.md`](../data/asvs/V1.1.md)\n")
        self.assert_passes("R4")

    def test_r4_checks_inline_fragment_in_link_label_independently(self):
        self.write(PLAY, "[`../data/asvs/V1.1.md#missing`](../data/asvs/V1.1.md)\n")
        self.assert_fails("R4", PLAY, "no heading")

    def test_r4_accepts_a_multiline_link_label(self):
        self.write(PLAY, "[`data/asvs/V1.1.md`\ncontinued](../data/asvs/V1.1.md)\n")
        self.assert_passes("R4")

    def test_r4_enforces_relative_paths_for_distinct_data_in_exact_labels(self):
        self.write(PLAY, "[`data/notes.md#overview`](data/notes.md#overview)\n")
        self.write(f"{CODE}/data/notes.md", "# Other heading\n")
        self.write(f"{CODE}/plays/data/notes.md", "# Overview\n")
        self.assert_fails("R4", PLAY, "must be relative to the play")

    def test_r4_validates_the_fragment_on_plain_prose_paths(self):
        self.write(PLAY, "See ../data/asvs/V1.1.md#missing.\n")
        self.assert_fails("R4", PLAY, "no heading")

    def test_r4_accepts_nested_play_local_data_links(self):
        nested = f"{CODE}/plays/mobile"
        self.write(f"{nested}/checks.md", "[`data/asvs/local.md`](data/asvs/local.md)\n")
        self.write(f"{nested}/data/asvs/local.md", "content\n")
        self.assert_passes("R4")

    def test_r4_does_not_omit_template_in_directory_link_label(self):
        self.write(PLAY, "[Use `data/asvs/V<section>.md`](../data/asvs/)\n")
        self.assert_fails("R4", PLAY, "must be relative to the play")

    def test_r4_suggests_data_paths_relative_to_nested_plays(self):
        nested = f"{CODE}/plays/mobile/checks.md"
        self.write(nested, "`data/asvs/V1.1.md`\n")
        self.assert_fails("R4", nested, "(../../data/asvs/V1.1.md)")
        self.write(nested, "`../../data/asvs/V1.1.md`\n")
        self.assert_passes("R4")

    def test_r5_symlinks(self):
        os.symlink("../templates", self.root / CODE / "plays" / "inside")
        self.assert_passes("R5")
        os.symlink("../../../data", self.root / CODE / "plays" / "outside")
        self.assert_fails("R5", f"{CODE}/plays/outside", "leaves its plugin")

    def test_r6_asvs(self):
        self.assert_passes("R6")
        self.write(PLAY, "V1.9\nv5.0.0-1.1.7\nV1: Injection\n")
        for fragment in ("V1.9", "v5.0.0-1.1.7", "chapter name"):
            self.assert_fails("R6", PLAY, fragment)
        self.replace(f"{CODE}/data/asvs/README.md", "Encoding and Sanitization", "Encoding")
        self.assert_fails("R6", f"{CODE}/data/asvs/README.md", "data heading")

    def test_r7_aisvs(self):
        self.write(f"{AI}/plays/a.md", "C1.1, C1.1.1 and v1.01-C1.1.1\n")
        self.assert_passes("R7")
        self.write(f"{AI}/plays/a.md", "v1.01-C1.1.9\n")
        self.assert_fails("R7", f"{AI}/plays/a.md", "not in the bundled AISVS")
        self.write(f"{AI}/data/aisvs/C1.1.md", "changed\n")
        self.assert_fails("R7", f"{AI}/data/aisvs/C1.1.md", "differs")

    def test_r8_ground_rules(self):
        self.assert_passes("R8")
        self.replace(SKILL, "**Disprove**", "Disprove")
        self.assert_fails("R8", SKILL, "Disprove")
        writer = f"{CODE}/skills/security-guidance/SKILL.md"
        self.write(writer, "## Ground rules\n\n"
                   + "".join(f"- **{n}**: x\n" for n in rules.WRITING_LABELS))
        self.assertFalse([f for f in rules.check(self.root, only={"R8"}) if f[1] == writer])

    def test_r9_templates(self):
        self.assert_passes("R9")
        self.write(f"{AI}/templates/finding.md", "# Other\n")
        self.assertTrue(rules.check(self.root, only={"R9"}))

    def test_r10_agents(self):
        self.assert_passes("R10")
        self.replace(AGENT, "Read, Agent", "Read")
        self.replace(AGENT, "skills: demo", "skills: missing")
        self.replace(AGENT, "model: sonnet\n", "")
        for fragment in ("lacks Agent", "skill missing", "lacks model"):
            self.assert_fails("R10", AGENT, fragment)

    def test_r11_stubs(self):
        self.write(f"{CODE}/data/mastg/t.md", "// TODO upstream\n")
        self.assert_passes("R11")
        self.write(PLAY, "Status: Stub\n")
        self.assert_fails("R11", PLAY, "stub")


if __name__ == "__main__":
    unittest.main()
