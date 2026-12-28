"""Find and resolve the files that a plugin's Markdown documents cite.

Shared by package.py and ci/rules.py so the gate and the packager agree on
what counts as a reference. A reference is a relative Markdown link, a path
under plays/, templates/, data/ or references/ in an inline code span, such a
path to a .md file in plain text, or a ${CLAUDE_PLUGIN_ROOT}/ path anywhere.
Fenced code blocks are examples and are not read, except for
${CLAUDE_PLUGIN_ROOT}/.
"""
import os
import re
import textwrap
from bisect import bisect_right
from functools import lru_cache
from html import unescape
from html.entities import html5
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple, Optional
from urllib.parse import unquote

try:
    import yaml
except ImportError:
    yaml = None


ROOT_VAR = "${CLAUDE_PLUGIN_ROOT}/"
BLOCK_LINE = re.compile(r"^[ \t]{0,3}(?:#{1,6}(?:[ \t]|$)|(?:=+|-+|\*(?:[ \t]*\*){2,}|_(?:[ \t]*_){2,}|-(?:[ \t]*-){2,})[ \t]*$)")
LIST_ITEM = re.compile(r"^(?:[ \t]*>[ \t]*)*[ \t]*(?:[-+*]|([0-9]{1,9})[.)])(?:[ \t]+|$)")
FOOTNOTE_DEF = re.compile(r"^[ \t]*\[\^[^]\n]+\]:")
TABLE_PIPE = re.compile(r"(?<!\\)(?:\\\\)*\|")
TABLE_DELIMITER = re.compile(r"^[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
PLAIN_LIST_ITEM = re.compile(r"^[ \t]*(?:[-+*]|([0-9]{1,9})[.)])([ \t]+|$)")
QUOTE_START = re.compile(r"^[ \t]{0,3}>[ \t]?(?:[ \t]{0,3}>[ \t]?)*")
FENCE = re.compile(r"^\s*(`{3,}(?!`)|~{3,}(?!~))(.*)$")
SPAN = re.compile(r"(?<![\\`])(?:\\\\)*(?:\\`)?(`+)(?!`)((?:[^\n]|\n(?![ \t]*\n))+?)(?<!`)\1(?!`)")
EXTERNAL_URL = re.compile(
    r"""<[A-Za-z][A-Za-z0-9+.-]{1,31}:[^<>\s]+>|\b(?:https?|ftp)://[^<>\s`|)"']+""", re.I,
)
BARE_HTTP_URL = re.compile(r"""https?://[^\s<>"'`)\]|]+""")
ESCAPED_TAG = re.compile(r"(?<!\\)(?:\\\\)*\\<")
HTML_RAW = re.compile(r"^[ \t]{0,3}(?:<!--|<(pre|script|style|textarea)(?=[ \t>]|$))", re.I)
HTML_BLOCK = re.compile(
    r"^</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|"
    r"dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|"
    r"h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|"
    r"ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|"
    r"title|tr|track|ul)(?=[\s>]|/>|$)", re.I,
)
HTML_INLINE = r"""<!--[\s\S]*?-->|</?[A-Za-z][A-Za-z0-9:-]*(?=[\s>]|/>)(?:[^<>"']|"[^"]*"|'[^']*')*>"""
HTML_DESTINATIONS = {"a": ("href",), "area": ("href",), "audio": ("src",), "blockquote": ("cite",), "button": ("formaction",),
                     "del": ("cite",), "embed": ("src",), "form": ("action",), "iframe": ("src",), "img": ("src", "srcset"), "input": ("formaction", "src"),
                     "ins": ("cite",), "link": ("href",), "object": ("data",), "q": ("cite",), "source": ("src", "srcset"),
                     "track": ("src",), "video": ("src", "poster")}
URL_ATTRIBUTES = {"action", "archive", "background", "cite", "classid", "codebase", "data", "datasrc",
                  "formaction", "href", "icon", "imagesrcset", "itemid", "itemtype", "longdesc", "manifest",
                  "ping", "poster", "profile", "src", "srcset", "usemap", "xlink:href"}
URL_LIST_ATTRIBUTES = {"archive", "itemtype", "ping"}
ATTRIBUTE_ENTITY = re.compile(r"&(#(?:[xX][0-9a-fA-F]+|[0-9]+);?|[A-Za-z][A-Za-z0-9]*;?)")
HTML_ATTR = re.compile(r"""\s+([^\s="'<>/`]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'<>`]+)))?""")
REFERENCE_TITLE = r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^)\\])*\))"""
REFERENCE_NAME = r"^[ \t]{0,3}\[(?!\^)(?P<label>(?:\\.|[^\[\]\\])+)\]:[ \t]*"
REFERENCE_TARGET = r"(?P<target><[^<>\n]*>|\S+)"
REFERENCE_DESTINATION = rf"{REFERENCE_TARGET}(?:[ \t]+(?P<title>{REFERENCE_TITLE}))?"
LINK_DEFINITION = re.compile(rf"{REFERENCE_NAME}(?:{REFERENCE_DESTINATION})?[ \t]*$")
REFERENCE_DESTINATION_LINE = re.compile(rf"[ \t]*{REFERENCE_DESTINATION}[ \t]*$")
REFERENCE_TITLE_LINE = re.compile(rf"[ \t]*{REFERENCE_TITLE}[ \t]*$")
TITLE_OPEN = r"""(?P<opening>["'(])"""
DEFINITION_TITLE_START = re.compile(rf"{REFERENCE_NAME}{REFERENCE_TARGET}[ \t]+{TITLE_OPEN}")
DESTINATION_TITLE_START = re.compile(rf"[ \t]*{REFERENCE_TARGET}[ \t]+{TITLE_OPEN}")
TITLE_LINE_START = re.compile(rf"[ \t]*{TITLE_OPEN}")
URI_AUTOLINK = re.compile(r"<([A-Za-z][A-Za-z0-9+.-]{1,31}:[^<>\s]*)>")
INLINE_FRAGMENT = re.compile(r"(?<=\.md)#", re.I)
HTML_TOKEN = re.compile(HTML_INLINE)
HTML_SCAN_TOKEN = re.compile(HTML_INLINE + r"|<!\[(?!CDATA\[)")
HEADING_INLINE = re.compile(SPAN.pattern + "|" + ESCAPED_TAG.pattern + "|" + HTML_INLINE)
BRACKETS = re.compile(HTML_INLINE + r"|\\[^\n]|[\[\]]|\n[ \t]*\n")
LINE_SPAN = re.compile(r"(`+)(.+?)\1")
LINK_DESTINATION = re.compile(
    r"""\]\([ \t]*<?((?:\\(?:[!-/:-@\[-`{-~]|(?![!-/:-@\[-`{-~]))|[^\\)<>\s])+)>?"""
    r"""(?:(?:[ \t]|\n(?![ \t]*\n))+"""
    r"""(?:"(?:\\.|[^"\\\n]|\n(?![ \t]*\n))*"|'(?:\\.|[^'\\\n]|\n(?![ \t]*\n))*'"""
    r"""|\((?:\\.|[^)\\\n]|\n(?![ \t]*\n))*\)))?[ \t]*\)"""
)
INLINE_TOKEN = re.compile(HEADING_INLINE.pattern + "|" + LINK_DESTINATION.pattern + r"|\\[^\n]|[\[\]]|\n[ \t]*\n")
URI_SCHEME = re.compile(r"[a-z][a-z0-9+.-]*:", re.I)
FOLDERS = r"(?:plays|templates|data|references)"
END = r"[^\s\"'`)\],;|]*"
SPAN_PATH = re.compile(
    rf"(?<![^\s(\[\"'=])(?:\$\{{CLAUDE_PLUGIN_ROOT\}}/{END}|(?:\.\./)*{FOLDERS}/{END})"
)
LINE_SPAN_PATH = re.compile(
    rf"(?<![^\s(\[\"'=])(?:\$\{{CLAUDE_PLUGIN_ROOT\}}/{END}|(?:\.\./)*{FOLDERS}/{END})"
)
PROSE_PATH = re.compile(rf"(?<![\w/.\-}}])(?:\.\./)*{FOLDERS}/[\w./<>*#-]*\.md(?![\w/-]|\.[\w])(?:#[\w./:%#-]+)?")
VAR_PATH = re.compile(rf"\$\{{CLAUDE_PLUGIN_ROOT\}}/{END}")
PLACEHOLDER = re.compile(r"[<>*{]|##|XXX|\.\.\.")


class Ref(NamedTuple):
    line: int
    start: int  # column of the target within the line
    target: str  # as written, anchor included
    kind: str  # "link" or "path"
    raw_target: Optional[str] = None  # original HTML attribute value
    repeated_label: bool = False
    html_tag: Optional[str] = None
    html_attr: Optional[str] = None
    source_target: Optional[str] = None  # physical spelling before YAML or HTML decoding
    yaml_quote: Optional[str] = None
    html_text: bool = False
    image: bool = False
    literal_html: bool = False

    def path_component(self, target):
        return target.partition("?")[0] if self.kind == "link" else target

    def file_path(self, target):
        return unquote(self.path_component(target)) if self.kind == "link" else target

    def partition_target(self, literal_exists=None):
        if self.kind == "link":
            return self.target.partition("#")
        # Inline paths are filenames. A hash after .md can introduce a heading.
        mark = INLINE_FRAGMENT.search(self.target)
        if mark and (literal_exists is None or not literal_exists(self.target)):
            return self.target[:mark.start()], "#", self.target[mark.end():]
        return self.target, "", ""



MARKDOWN_TARGET_TOKEN = re.compile(r"\\([!-/:-@\[-`{-~])|&(#(?:[xX][0-9a-fA-F]+|[0-9]+)|[A-Za-z][A-Za-z0-9]*);")


def local_destination(target):
    return target and not target.startswith("//") and not URI_SCHEME.match(target)


def markdown_ref(line, column, spelling, *, image=False):
    def decode(match):
        escape, entity = match.groups()
        if escape is not None:
            return escape
        if entity.startswith("#"):
            return unescape(match[0])
        return html5.get(entity + ";", match[0])

    target = MARKDOWN_TARGET_TOKEN.sub(decode, spelling)
    return Ref(line, column, target, "link", source_target=spelling if spelling != target else None, image=image)


def attribute_entity(match):
    entity = match[1]
    if entity.startswith("#"):
        return unescape(match[0])
    if not entity.endswith(";") and match.string[match.end():match.end() + 1] == "=":
        return match[0]
    return html5.get(entity, match[0])


def decode_attribute(target):
    return ATTRIBUTE_ENTITY.sub(attribute_entity, target)


def decode_with_offsets(raw, replace):
    decoded, offsets = [], []
    cursor = 0
    for entity in ATTRIBUTE_ENTITY.finditer(raw):
        decoded.append(raw[cursor:entity.start()])
        offsets.extend((index, index + 1) for index in range(cursor, entity.start()))
        value = replace(entity)
        decoded.append(value)
        if value == entity[0]:
            offsets.extend((index, index + 1) for index in range(entity.start(), entity.end()))
        else:
            offsets.extend([entity.span()] * len(value))
        cursor = entity.end()
    decoded.append(raw[cursor:])
    offsets.extend((index, index + 1) for index in range(cursor, len(raw)))
    return "".join(decoded), offsets


def responsive_image_urls(raw):
    value, offsets = decode_with_offsets(raw, attribute_entity)
    cursor = 0
    candidate_url = re.compile(r"[^, \t\r\n\f][^ \t\r\n\f]*")
    while candidate := candidate_url.search(value, cursor):
        first, end = candidate.span()
        target = value[first:end].rstrip(",")
        start = offsets[first][0]
        stop = offsets[first + len(target) - 1][1]
        yield target, start, stop
        if len(target) < end - first:
            cursor = end
        else:
            comma = value.find(",", end)
            if comma == -1:
                break
            cursor = comma + 1


class HTMLLinks(HTMLParser):
    CDATA_CONTENT_ELEMENTS = HTMLParser.CDATA_CONTENT_ELEMENTS + ("iframe", "textarea", "title")

    def __init__(self, block_lines, *, inline_urls=False):
        self.line_offset = 0
        super().__init__(convert_charrefs=False)
        self.inline_urls = inline_urls
        self.block_lines = block_lines
        self.container_prefixes = {}
        self.links = []
        self.urls = []
        self.ids = {}
        self.literal_tags = []
        self.literal_start = None
        self.literal_ranges = []
        self.source_lines = []
        self.text_parts = []
        self.text_origin = None

    def getpos(self):
        line, column = super().getpos()
        return line + self.line_offset, column

    def position_in(self, text, offset, origin=None):
        line, column = origin if origin is not None else self.getpos()
        prefix = text[:offset]
        if "\n" in prefix:
            return line + prefix.count("\n"), len(prefix.rsplit("\n", 1)[1])
        return line, column + offset

    def handle_data(self, data):
        if not self.cdata_elem and "pre" not in self.literal_tags and (
                not self.literal_tags or not self.inline_urls):
            if self.text_origin is None:
                self.text_origin = self.getpos()
            self.text_parts.append(data)

    def handle_entityref(self, name):
        self.handle_reference("&" + name)

    def handle_charref(self, name):
        self.handle_reference("&#" + name)

    def handle_reference(self, spelling):
        line, column = self.getpos()
        end = column + len(spelling)
        if self.source_lines[line - 1][end:end + 1] == ";":
            spelling += ";"
        self.handle_data(spelling)

    def flush_text(self):
        if self.text_origin is None:
            return
        data, origin = "".join(self.text_parts), self.text_origin
        self.text_parts.clear()
        self.text_origin = None

        decoded, offsets = decode_with_offsets(data, lambda match: unescape(match[0])) if "&" in data else (data, None)

        def add_path(start, target, *, inline=False):
            target = target.rstrip(".:")
            end = start + len(target)
            if offsets is not None:
                start, end = offsets[start][0], offsets[end - 1][1]
            line, column = self.position_in(data, start, origin)
            if inline or line in self.block_lines:
                self.links.append(Ref(line, column, target, "path", source_target=data[start:end], html_text=True))

        if "code" in self.literal_tags:
            code = EXTERNAL_URL.sub(lambda match: " " * len(match[0]), decoded)
            for match in SPAN_PATH.finditer(code):
                add_path(match.start(), match[0], inline=True)
            return

        spans = list(SPAN.finditer(decoded))
        for span in spans:
            code = EXTERNAL_URL.sub(lambda match: " " * len(match[0]), span[2])
            for match in SPAN_PATH.finditer(code):
                add_path(span.start(2) + match.start(), match[0])
        prose = mask_spans(decoded, spans)
        visible = "".join(prose)
        for match in BARE_HTTP_URL.finditer(visible):
            start = match.start()
            physical_start = offsets[start][0] if offsets is not None else start
            line, column = self.position_in(data, physical_start, origin)
            if line in self.block_lines:
                self.urls.append((line, column, match[0].rstrip(".,:;")))
        for match in EXTERNAL_URL.finditer(visible):
            blank_range(prose, *match.span())
        for match in PROSE_PATH.finditer("".join(prose)):
            add_path(match.start(), match[0])

    def handle_comment(self, data):
        self.flush_text()

    handle_decl = handle_comment
    handle_pi = handle_comment
    unknown_decl = handle_comment

    def handle_endtag(self, tag):
        self.flush_text()
        if self.literal_tags and tag == self.literal_tags[-1]:
            self.literal_tags.pop()
            if not self.literal_tags:
                self.literal_ranges.append((self.literal_start, self.getpos()))
                self.literal_start = None

    def close(self, end=None):
        super().close()
        self.flush_text()
        if self.literal_start is not None:
            self.literal_ranges.append((self.literal_start, end))
            self.literal_start = None
        self.literal_tags.clear()

    def add_destination(self, target, raw, tag, attribute, line, column, *, bundle):
        if not target or target.startswith("//"):
            return
        if URI_SCHEME.match(target):
            if not self.literal_tags and (line in self.block_lines or self.inline_urls) and (
                    target.lower().startswith(("http://", "https://"))):
                self.urls.append((line, column, target))
        elif bundle:
            self.links.append(Ref(line, column, target, "link", raw, html_tag=tag, html_attr=attribute,
                                  literal_html=bool(self.literal_tags)))

    def handle_starttag(self, tag, attrs):
        self.flush_text()
        if tag in ("pre", "code"):
            if not self.literal_tags:
                self.literal_start = self.getpos()
            self.literal_tags.append(tag)
        bundled = HTML_DESTINATIONS.get(tag, ())
        remaining = URL_ATTRIBUTES | {"id"}
        if tag == "a":
            remaining.add("name")
        text = self.get_starttag_text()
        for attr in HTML_ATTR.finditer(text, len(tag) + 1):
            name = attr[1].lower()
            if name not in remaining:
                continue
            remaining.remove(name)
            for group in (2, 3, 4):
                raw = attr[group]
                if not raw:
                    continue
                offset = attr.start(group)
                if name in ("srcset", "imagesrcset"):
                    for target, start, end in responsive_image_urls(raw):
                        line, column = self.position_in(text, offset + start)
                        self.add_destination(target, raw[start:end], tag, name, line, column, bundle=name in bundled)
                    continue
                line, column = self.position_in(text, offset)
                pieces = raw.split("\n")
                target = "\n".join([pieces[0], *(
                    piece[self.container_prefixes.get(line + offset, 0):] for offset, piece in enumerate(pieces[1:], 1))])
                target = decode_attribute(target)
                if name in ("id", "name"):
                    self.ids.setdefault(target, (line, column))
                    continue
                if name in URL_LIST_ATTRIBUTES:
                    for url in target.split():
                        self.add_destination(url, "", tag, name, line, column, bundle=False)
                    continue
                target = target.replace("\r", "").replace("\n", "").replace("\t", "").strip()
                self.add_destination(target, raw, tag, name, line, column, bundle=name in bundled)
            if not remaining:
                break


def mask_html_code_examples(source, block_lines):
    text = "\n".join(source)
    masked = list(text)
    position, start = 0, None
    for number, line in enumerate([*source, ""], 1):
        if number in block_lines:
            if start is None:
                start = position
        elif start is not None:
            boundaries = [start, *(tag.start() for tag in HTML_TOKEN.finditer(text, start, position)
                                   if HTML_BLOCK.match(tag[0]) and tag.start() > start), position]
            for token in inline_spans(text, zip(boundaries, boundaries[1:])):
                for tag in HTML_TOKEN.finditer(text, token.start(2), token.end(2)):
                    blank_range(masked, *tag.span())
            start = None
        position += len(line) + 1
    return "".join(masked)


def scan_html(lines, inline_source=None, excluded=(), *, container_prefixes=None, html_starts=(), inline_urls=False):
    block_lines = {number for number, _, block in lines if block == "html" and number not in excluded}
    html = HTMLLinks(block_lines, inline_urls=inline_urls)
    html.container_prefixes = container_prefixes or {}
    source = []
    boundaries = []
    previous = None
    inline_lines = inline_source.split("\n") if inline_source is not None else None
    for number, line, block in lines:
        if previous == "html" and (block != "html" or number in html_starts):
            boundaries.append(number - 1)
        previous = block
        if number not in excluded and (block == "html" or (block is None and inline_lines is not None)):
            quote = QUOTE_START.match(line)
            if block is None:
                line = ESCAPED_TAG.sub(lambda match: match[0][:-1] + " ", inline_lines[number - 1])
            if quote:
                line = " " * quote.end() + line[quote.end():]
        else:
            line = " " * len(line)
        source.append(line)
    # Backticks leave raw HTML live, but advisory requests skip apparent examples.
    html_source = mask_html_code_examples(source, block_lines) if inline_urls else "\n".join(source)
    # Only CDATA is a Markdown declaration with this opener.
    html_source = HTML_SCAN_TOKEN.sub(lambda token: " ![" if token[0] == "<![" else token[0], html_source)
    html.source_lines = html_source.split("\n")
    start = 0
    for end in boundaries:
        html.feed("\n".join(html.source_lines[start:end]))
        html.close((end + 1, 0))
        html.reset()
        html.line_offset = end
        start = end
    html.feed("\n".join(html.source_lines[start:]))
    html.close()
    return html


def leading_columns(text, prefix=""):
    margin = text[:len(text) - len(text.lstrip(" \t"))]
    return len((prefix + margin).expandtabs(4)) - len(prefix.expandtabs(4))


def container_prefix_length(content, prefix, indent):
    start_column = len(prefix.expandtabs(4))
    column = start_column
    length = len(prefix)
    for char in content:
        if column - start_column >= indent or char not in " \t":
            break
        column += 4 - column % 4 if char == "\t" else 1
        length += 1
    return length


def consume_list_markers(content, prefix, stack, marker):
    end = 0
    prefix_width = len(prefix.expandtabs(4))
    while marker:
        gap_start = end + marker.start(2)
        end += marker.end()
        before_gap = len((prefix + content[:gap_start]).expandtabs(4)) - prefix_width
        after_gap = len((prefix + content[:end]).expandtabs(4)) - prefix_width
        if after_gap - before_gap > 4:
            # Extra separator spaces belong to indented code in the item.
            stack.append(before_gap + 1)
            return gap_start + 1
        stack.append(max(before_gap + 1, after_gap))
        remainder = content[end:]
        marker = None if BLOCK_LINE.fullmatch(remainder) else PLAIN_LIST_ITEM.match(remainder)
    return end


def lines_outside_fences(text, *, heading_context=None, container_prefixes=None, completed_fences=None,
                         html_starts=None, recognize_html_containers=True):
    """Yield (line number, line, block type), with None for ordinary Markdown."""
    fence, raw_end = None, None
    fence_start = None
    html_block = False
    block_depth, outer_indent, inner_indent = 0, 0, 0
    block_nested_indents = ()
    list_indents = {}
    paragraph_open, previous_depth, indented_code = False, 0, False

    def list_indent(level):
        stack = list_indents.get(level)
        return stack[-1] if stack else 0

    lines = text.replace("\r\n", "\n").split("\n")
    front_matter_end = front_matter(lines)
    for number, line in enumerate(lines, 1):
        if number <= front_matter_end:
            yield number, line, "metadata"
            continue
        quote = QUOTE_START.match(line)
        depth = quote[0].count(">") if quote else 0
        content = line[quote.end():] if quote else line
        quote_prefix = quote[0] if quote else ""
        column = leading_columns(line)
        content_column = leading_columns(content, quote_prefix)
        quote_marks = list(re.finditer(r">[ \t]?", quote_prefix))
        between_quotes = (len(quote_prefix[:right.start()].expandtabs(4)) - len(quote_prefix[:left.end()].expandtabs(4))
                          for left, right in zip(quote_marks, quote_marks[1:]))
        nested_outdent = any(actual < required for actual, required in zip(between_quotes, block_nested_indents))
        if (fence or raw_end) and (depth < block_depth or nested_outdent
                                   or (line.strip() and column < outer_indent)
                                   or (depth == block_depth and content.strip() and content_column < inner_indent)):
            fence, raw_end = None, None
        item = None
        lazy = False
        marker_end = 0
        block_line = BLOCK_LINE.match(content.lstrip())
        if not fence and not raw_end:
            stripped = content.strip()
            if stripped == "-" and not (paragraph_open and previous_depth == depth):
                block_line = None
            lazy = (paragraph_open and depth <= previous_depth and not block_line
                    and not PLAIN_LIST_ITEM.match(content) and not FENCE.match(content)
                    and not HTML_RAW.match(stripped) and not HTML_BLOCK.match(stripped))
            if not lazy:
                list_indents = {level: indent for level, indent in list_indents.items() if level <= depth}
            if quote:
                outer = list_indents.get(0, [])
                while outer and column < outer[-1]:
                    outer.pop()
            stack = list_indents.setdefault(depth, [])
            previous_indent = list_indent(depth)
            if stripped and not lazy:
                while stack and content_column < stack[-1]:
                    stack.pop()
            if not block_line and content_column - list_indent(depth) < 4:
                item = PLAIN_LIST_ITEM.match(content)
            if (item and paragraph_open and previous_depth == depth and content_column >= previous_indent
                    and (not content[item.end():].strip() or (item[1] is not None and int(item[1]) != 1))):
                item = None
            if item:
                marker_end = consume_list_markers(content, quote_prefix, stack, item)
            elif content_column - list_indent(depth) < 4 and FOOTNOTE_DEF.match(content):
                stack.append(content_column + 4)
        if container_prefixes is not None:
            container_prefixes[number] = container_prefix_length(content, quote_prefix, list_indent(depth))
        block_content = content[marker_end:]
        opener_depth = depth
        if item and (inner_quote := QUOTE_START.match(block_content)):
            opener_depth += inner_quote[0].count(">")
            block_content = block_content[inner_quote.end():]
            prefix = line[:len(line) - len(block_content)]
            if leading_columns(block_content, prefix) < 4 and not BLOCK_LINE.fullmatch(block_content):
                inner_item = PLAIN_LIST_ITEM.match(block_content)
                if inner_item:
                    inner_stack = list_indents.setdefault(opener_depth, [])
                    block_content = block_content[consume_list_markers(block_content, prefix, inner_stack, inner_item):]
        if item:
            prefix = line[:len(line) - len(block_content)]
            relative_indent = leading_columns(block_content, prefix)
        else:
            relative_indent = content_column - list_indent(depth)
        if not fence and not raw_end and (
                (relative_indent >= 4 and (indented_code or not paragraph_open or item is not None))
                or (indented_code and not content.strip() and previous_depth == depth)):
            indented_code, paragraph_open, previous_depth = True, False, depth
            yield number, line, "literal"
            continue
        indented_code = False
        if not fence and not raw_end and relative_indent < 4:
            html = block_content.lstrip(" \t")
            raw_start = HTML_RAW.match(html)
            if raw_start:
                html_block = True
                closing = r"</" + raw_start[1] + r"\s*>" if raw_start[1] else "-->"
                raw_end = re.compile(closing, re.I)
            else:
                html_block = recognize_html_containers and bool(HTML_BLOCK.match(html))
                if html_block:
                    raw_end = re.compile(r"^[ \t]*$")
            if raw_end:
                if html_block and html_starts is not None:
                    html_starts.add(number)
                block_depth = opener_depth
                outer_indent = list_indent(0)
                inner_indent = list_indent(opener_depth) if opener_depth else 0
                block_nested_indents = tuple(list_indent(i) for i in range(1, opener_depth))
        if raw_end:
            paragraph_open = False
            yield number, line, "html" if html_block else "literal"
            if raw_end.search(content):
                raw_end = None
            continue
        # Four leading columns after the container indentation indicate indented code.
        match = FENCE.match(block_content) if relative_indent < 4 else None
        if fence:
            paragraph_open = False
            yield number, line, "fence"
            if (match and depth == block_depth and match[1][0] == fence[0]
                    and len(match[1]) >= len(fence) and not match[2].strip()):
                if completed_fences is not None:
                    completed_fences[fence_start] = number
                fence = None
        elif match and (match[1][0] == "~" or "`" not in match[2]):
            paragraph_open = False
            fence, block_depth = match[1], opener_depth
            fence_start = number
            outer_indent = list_indent(0)
            inner_indent = list_indent(opener_depth) if opener_depth else 0
            block_nested_indents = tuple(list_indent(i) for i in range(1, opener_depth))
            yield number, line, "fence"
        else:
            paragraph_open = bool(block_content.strip()) and (
                relative_indent >= 4 or not BLOCK_LINE.match(block_content.lstrip()))
            if heading_context is not None:
                heading_depth = previous_depth if lazy else opener_depth
                heading_context[number] = (block_content, heading_depth, list_indent(heading_depth),
                                           relative_indent, bool(item))
            yield number, line, None
        if not lazy or not paragraph_open:
            previous_depth = opener_depth


HTML_CONTAINER_START = re.compile(r"<([A-Za-z][A-Za-z0-9-]*)(?=[\s>]|/>)")


def mask_html_examples(text, lines):
    if not any(block == "html" for _, _, block in lines):
        return lines
    completed_fences = {}
    without_html_containers = list(lines_outside_fences(
        text, completed_fences=completed_fences, recognize_html_containers=False,
    ))
    result = []
    previous_block = previous_second = None
    container = closing = None
    example, fence_end = False, None
    for (number, line, block), (_, _, second) in zip(lines, without_html_containers):
        content = QUOTE_START.sub("", line).lstrip()
        if block == "html" and previous_block != "html":
            opening = HTML_CONTAINER_START.match(content)
            container = opening[1] if opening else None
        previous_closed = fence_end == number - 1
        if second != "fence" or previous_closed:
            example = False
        if second == "fence" and (previous_second != "fence" or previous_closed) and block == "html":
            example = True
            fence_end = completed_fences.get(number)
            closing = re.compile(r"</" + re.escape(container) + r"\s*>", re.I) if container else None
        if example and fence_end is None and (closing.search(content) if closing else block != "html"):
            example = False
        result.append((number, line, "fence" if example else block))
        previous_block, previous_second = block, second
    return result


def markdown_links(text, start, end):
    """Yield a label start and destination match, including nested images."""
    labels = []
    after_destination = 0
    for token in BRACKETS.finditer(text, start, end):
        if token.start() < after_destination:
            continue
        if token[0] == "[":
            labels.append(token.start())
        elif token[0] == "]" and labels:
            start = labels.pop()
            destination = LINK_DESTINATION.match(text, token.start(), end)
            if destination:
                after_destination = destination.end()
                yield start, destination
        elif token[0].startswith("\n"):
            labels.clear()


def table_columns(line):
    line = line.strip()
    pipes = list(TABLE_PIPE.finditer(line))
    if not pipes:
        return 1
    return 1 + len(pipes) - line.startswith("|") - (pipes[-1].end() == len(line))


def inline_regions(lines, text_length, heading_context=None, container_prefixes=None):
    masked_lines, offsets, cursor = [], [], 0
    boundaries = {0, text_length}
    table_lines, definition_lines = set(), {}
    paragraph_open, in_list, in_table, quote_depth = False, False, False, 0

    def container_line(index):
        number, line, block = lines[index]
        context = heading_context.get(number) if heading_context else None
        quote = QUOTE_START.match(line)
        prefix = quote.end() if quote else 0
        if container_prefixes:
            prefix = max(prefix, container_prefixes.get(number, 0))
        if context:
            prefix = max(prefix, len(line) - len(context[0]))
            depth = context[1]
        else:
            depth = quote[0].count(">") if quote else 0
        return line[prefix:], prefix, depth, block, bool(context and context[4])

    def definition_match(index, pattern, title_start):
        content, _, depth, _, _ = container_line(index)
        match = pattern.fullmatch(content)
        if match:
            return match, index
        opening = title_start.match(content)
        if not opening:
            return None, index
        closing = ")" if opening["opening"] == "(" else opening["opening"]
        delimiter = re.compile(r"(?<!\\)(?:\\\\)*" + re.escape(closing))
        if delimiter.search(content, opening.end()):
            return None, index
        parts = [content]
        for last in range(index + 1, len(lines)):
            following, _, next_depth, block, new_item = container_line(last)
            if block not in (None, "html") or new_item or depth != next_depth or not following.strip():
                break
            parts.append(following)
            if delimiter.search(following):
                return pattern.fullmatch("\n".join(parts)), last
        return None, index

    for index, (_, line, fenced) in enumerate(lines):
        offsets.append(cursor)
        quote = QUOTE_START.match(line)
        depth = quote[0].count(">") if quote else 0
        item = LIST_ITEM.match(line)
        parsed = heading_context.get(index + 1) if heading_context else None
        if parsed and not parsed[4]:
            item = None
        content = line[quote.end():] if quote else line
        structural_content = content.lstrip() if in_list else content
        if not fenced and (item or not paragraph_open) and index + 1 not in definition_lines:
            _, column, definition_depth, _, _ = container_line(index)
            definition, last = definition_match(index, LINK_DEFINITION, DEFINITION_TITLE_START)
            if definition:
                target_match, target_index = definition, index
                if not definition["target"] and index + 1 < len(lines):
                    following, next_column, next_depth, next_block, new_item = container_line(index + 1)
                    if not next_block and not new_item and next_depth == definition_depth:
                        target_match, last = definition_match(index + 1, REFERENCE_DESTINATION_LINE, DESTINATION_TITLE_START)
                        target_index, column = index + 1, next_column
                if target_match and target_match["target"]:
                    target = target_match["target"]
                    column += target_match.start("target")
                    if target.startswith("<") and target.endswith(">"):
                        target, column = target[1:-1], column + 1
                    ref = markdown_ref(target_index + 1, column, target)
                    if not target_match["title"] and last + 1 < len(lines):
                        _, _, next_depth, next_block, new_item = container_line(last + 1)
                        if not next_block and not new_item and next_depth == definition_depth:
                            title, title_end = definition_match(last + 1, REFERENCE_TITLE_LINE, TITLE_LINE_START)
                            if title:
                                last = title_end
                    definition_lines[index + 1] = (definition["label"], ref)
                    for continuation in range(index + 1, last + 1):
                        definition_lines[continuation + 1] = None
        definition_line = index + 1 in definition_lines
        block_start = fenced or BLOCK_LINE.match(structural_content) or item or definition_line
        table_row = not block_start and TABLE_PIPE.search(content)
        if block_start or not content.strip() or depth != quote_depth:
            in_table = False
        if table_row and not in_table and index + 1 < len(lines):
            _, following, next_fenced = lines[index + 1]
            next_quote = QUOTE_START.match(following)
            next_depth = next_quote[0].count(">") if next_quote else 0
            next_content = following[next_quote.end():] if next_quote else following
            in_table = (not next_fenced and next_depth == depth and TABLE_PIPE.search(next_content)
                        and TABLE_DELIMITER.fullmatch(next_content)
                        and table_columns(content) == table_columns(next_content))
        item_content = content
        marker = PLAIN_LIST_ITEM.match(item_content) if item else None
        while marker and not BLOCK_LINE.fullmatch(item_content):
            item_content = item_content[marker.end():]
            marker = PLAIN_LIST_ITEM.match(item_content)
        if item and parsed:
            parsed_content, parsed_depth, _, _, _ = parsed
            if parsed_depth > depth:
                depth, item_content = parsed_depth, parsed_content
        item_heading = item and item_content.lstrip().startswith("#") and BLOCK_LINE.match(item_content.lstrip())
        standalone = (fenced or BLOCK_LINE.match(structural_content) or in_table or definition_line or item_heading
                      or (quote and not content.strip()))
        if not quote and paragraph_open and line.strip() and not standalone and not item:
            depth = quote_depth  # a lazy continuation of the quoted paragraph
        if depth != quote_depth:
            boundaries.add(cursor)
            paragraph_open, in_list, quote_depth = False, False, depth
        if standalone:
            boundaries.update((cursor, cursor + len(line) + 1))
            if in_table:
                table_lines.add(index + 1)
                boundaries.update(cursor + pipe.end() for pipe in TABLE_PIPE.finditer(line))
            paragraph_open, in_list = False, bool(item_heading)
        elif not line.strip():
            paragraph_open = False
        elif item and (in_list or not paragraph_open or item[1] is None or int(item[1]) == 1):
            boundaries.add(cursor)
            paragraph_open, in_list = True, True
        else:
            paragraph_open = True
        cursor += len(line) + 1
        masked_lines.append(" " * len(line) if fenced else line)
    ordered = sorted(boundaries)
    blocks = list(zip(ordered, ordered[1:]))
    return offsets, blocks, "\n".join(masked_lines), table_lines, definition_lines


def inline_spans(source, blocks):
    spans = []
    for start, end in blocks:
        labels = 0
        while token := INLINE_TOKEN.search(source, start, end):
            start = token.end()
            if token[1] is not None:
                spans.append(token)
            elif token[0] == "[":
                labels += 1
            elif token[0] == "]" or token[0].startswith("]("):
                if labels:
                    labels -= 1
                elif token[0] != "]":
                    start = token.start() + 1
            elif token[0].startswith("\n"):
                labels = 0
    return spans


def blank_range(characters, start, end):
    characters[start:end] = ["\n" if char == "\n" else " " for char in characters[start:end]]


def mask_spans(source, spans):
    masked = list(source)
    for span in spans:
        blank_range(masked, span.start(), span.end())
    return masked


def image_link(text, label_start):
    if not label_start or text[label_start - 1] != "!":
        return False
    prefix = text[:label_start - 1]
    return (len(prefix) - len(prefix.rstrip("\\"))) % 2 == 0


REFERENCE_USE = re.compile(r"\[((?:\\.|[^\[\]\\])*)\]")


def normalized_reference(label):
    return " ".join(label.casefold().split())


def named_references(definitions):
    links = {}
    for number in sorted(definitions):
        definition = definitions[number]
        if definition is not None:
            label, ref = definition
            links.setdefault(normalized_reference(label), ref)
    return links


def reference_spans(source, original, start, end, links):
    brackets = []
    skip_until = start
    for token in BRACKETS.finditer(source, start, end):
        if token.start() < skip_until:
            continue
        if token[0] == "[":
            brackets.append(token.start())
        elif token[0] == "]" and brackets:
            opening = brackets.pop()
            inline = LINK_DESTINATION.match(source, token.start(), end)
            if inline:
                skip_until = inline.end()
                continue
            suffix = REFERENCE_USE.match(source, token.end(), end)
            label = original[suffix.start(1):suffix.end(1)] if suffix and suffix[1] else ""
            if not label:
                label = original[opening + 1:token.start()]
            label = normalized_reference(label)
            if label in links:
                skip_until = suffix.end() if suffix else token.end()
                yield opening, token.start(), skip_until, label
        elif token[0].startswith("\n"):
            brackets.clear()


def reference_uses(source, original, blocks, definitions):
    links = named_references(definitions)
    used, images, labels = {}, [], []
    if not links:
        return [], images, labels
    offsets = [0, *(match.end() for match in re.finditer("\n", source)), len(source)]
    visible = list(source)
    for number in definitions:
        blank_range(visible, offsets[number - 1], offsets[number])
    source = "".join(visible)
    for start, end in blocks:
        for opening, closing, close, label in reference_spans(source, original, start, end, links):
            ref = links[label]
            if image_link(original, opening):
                images.append((opening, close))
                used[label] = ref._replace(image=True)
            else:
                used.setdefault(label, ref)
            if local_destination(ref.target):
                display = original[opening + 1:closing].strip().strip("`").strip()
                labels.append((opening, closing, ref.target, display))
    return list(used.values()), images, labels


@lru_cache(maxsize=512)
def markdown_syntax(text, _yaml_parser):
    contexts, prefixes, html_starts = {}, {}, set()
    lines = list(lines_outside_fences(text, heading_context=contexts, container_prefixes=prefixes,
                                    html_starts=html_starts))
    lines = mask_html_examples(text, lines)
    offsets, blocks, source, table_lines, definitions = inline_regions(lines, len(text), contexts, prefixes)
    if definitions:
        visible = list(source)
        for number in definitions:
            offset = offsets[number - 1]
            blank_range(visible, offset, offset + len(lines[number - 1][1]))
        source = "".join(visible)
    spans = inline_spans(source, blocks)
    return contexts, prefixes, html_starts, lines, offsets, blocks, source, table_lines, definitions, spans


def find_refs(text, *, doc=None, plugin=None, archive_has_path=None, inside_metadata=False):
    text = text.replace("\r\n", "\n")
    _, prefixes, html_starts, lines, offsets, blocks, source, _, definitions, spans = markdown_syntax(text, yaml)
    raw = list(text)
    masked = mask_spans(source, spans)
    for tag in HTML_TOKEN.finditer("".join(masked)):
        if tag[0].startswith("<!--"):
            blank_range(masked, *tag.span())
            blank_range(raw, *tag.span())
    source = "".join(masked)

    links = {}
    reference_links, image_labels, labels = reference_uses(source, text, blocks, definitions)
    for ref in reference_links:
        if local_destination(ref.target):
            links.setdefault(ref.line - 1, {})[ref.start] = ref
    destinations = (link for start, end in blocks for link in markdown_links(source, start, end))
    for label_start, match in destinations:
        image = image_link(text, label_start)
        line_index = bisect_right(offsets, match.start(1)) - 1
        start = match.start(1) - offsets[line_index]
        ref = markdown_ref(line_index + 1, start, match[1], image=image)
        if local_destination(ref.target):
            links.setdefault(line_index, {})[start] = ref
            display = text[label_start + 1 : match.start()].strip().strip("`").strip()
            labels.append((label_start, match.start(), ref.target, display))
        if image:
            image_labels.append((label_start, match.start()))
        # Keep independent paths in the label and mask the destination.
        blank_range(raw, match.start(), match.end())
        blank_range(masked, match.start(), match.end())

    for start, end in image_labels:
        for tag in HTML_TOKEN.finditer(source, start, end):
            blank_range(raw, *tag.span())
            blank_range(masked, *tag.span())
    html_source = list(masked)
    for start, end in image_labels:
        blank_range(html_source, start, end)
    html_paths = {}
    for ref in scan_html(lines, "".join(html_source), definitions, container_prefixes=prefixes, html_starts=html_starts).links:
        if ref.kind == "path":
            html_paths.setdefault(ref.line - 1, []).append(ref)
        else:
            keep = True
            if ref.literal_html and doc is not None and not ref.target.startswith(ROOT_VAR):
                target = resolve(doc, plugin, ref)
                keep = target.is_relative_to(plugin) and inside(target, plugin) and target.exists()
            if keep:
                links.setdefault(ref.line - 1, {})[ref.start] = ref
        spelling = ref.raw_target if ref.raw_target is not None else ref.source_target
        if spelling is not None:
            start = offsets[ref.line - 1] + ref.start
            end = start + len(spelling)
            blank_range(raw, start, end)
            blank_range(masked, start, end)

    for match in EXTERNAL_URL.finditer("".join(masked)):
        raw[match.start() : match.end()] = masked[match.start() : match.end()] = " " * len(match[0])

    # Preserve existing same-line destination discovery in Markdown blocks
    # that the structural matcher does not fully model.
    for index, (number, line, fenced) in enumerate(lines):
        if fenced:
            continue
        start = offsets[index]
        masked_line = "".join(masked[start : start + len(line)])
        line_scan = LINE_SPAN.sub(lambda span: " " * len(span[0]), masked_line)
        for _, match in markdown_links(line_scan, 0, len(line_scan)):
            ref = markdown_ref(number, match.start(1), match[1])
            if local_destination(ref.target):
                links.setdefault(index, {}).setdefault(ref.start, ref)
            start = offsets[index] + match.start()
            end = offsets[index] + match.end()
            raw[start:end] = masked[start:end] = " " * len(match[0])

    code_paths = {}
    for span in spans:
        code_lines = "".join(raw[span.start(2) : span.end(2)]).split("\n")
        for index, line in enumerate(code_lines[1:], 1):
            quote = QUOTE_START.match(line)
            if quote:
                code_lines[index] = " " * quote.end() + line[quote.end():]
        code = EXTERNAL_URL.sub(lambda url: " " * len(url[0]), "\n".join(code_lines))
        for match in SPAN_PATH.finditer(code):
            position = span.start(2) + match.start()
            index = bisect_right(offsets, position) - 1
            code_paths.setdefault(index, []).append((position - offsets[index], match[0]))

    refs = []
    for index, (number, line, fenced) in enumerate(lines):
        found = links.get(index, {})
        if number in definitions:
            refs.extend(found[key] for key in sorted(found))
            continue
        start = offsets[index]
        masked_line = "".join(masked[start : start + len(line)])

        def add(column, target, *, html_ref=None):
            target = target.rstrip(".:")
            if not target or column in found:
                return
            ref = html_ref if html_ref is not None else Ref(number, column, target, "path")
            position = start + column
            if (doc is not None or archive_has_path is not None) and placeholder_start(ref.partition_target()[0]) is None:
                for first, last, destination, display in labels:
                    label_link = Ref(number, column, destination, "link")
                    if not first < position < last or placeholder_start(label_link.partition_target()[0]) is not None:
                        continue
                    if ref.html_text:
                        display = unescape(HTML_TOKEN.sub("", display)).strip()
                    repeated = display == ref.target == destination
                    if repeated:
                        ref = ref._replace(repeated_label=True)
                    if doc is not None:
                        path, (_, _, fragment) = resolve_reference(doc, plugin, ref)
                        label_path, (_, _, label_fragment) = resolve_reference(doc, plugin, label_link)
                        if ((repeated and not path.exists())
                                or (path == label_path and (not fragment or unquote(fragment) == unquote(label_fragment)))):
                            return
                    elif repeated and not archive_has_path(ref):
                        return
            found[column] = ref

        for ref in html_paths.get(index, ()):
            add(ref.start, ref.target, html_ref=ref)
        if not fenced:
            for column, target in code_paths.get(index, ()):
                add(column, target)
            # Preserve the inline-path coverage of the line-oriented parser.
            raw_line = "".join(raw[start : start + len(line)])
            for span in LINE_SPAN.finditer(raw_line):
                code = EXTERNAL_URL.sub(lambda url: " " * len(url[0]), span[2])
                for match in LINE_SPAN_PATH.finditer(code):
                    add(span.start(2) + match.start(), match[0])
            for match in PROSE_PATH.finditer(masked_line):
                add(match.start(), match[0])
        if fenced != "metadata":
            for match in VAR_PATH.finditer(line):
                if raw[start + match.start()] == "$":
                    add(match.start(), match[0])
        refs.extend(found[key] for key in sorted(found))
    if inside_metadata:
        return refs
    by_position = {(ref.line, ref.start): ref for ref in refs}
    for first_line, values, indent in metadata_values(text.split("\n")):
        for value, decoded, positions in metadata_documents(values, indent):
            value_lines = value.split("\n")
            offsets = [0, *(match.end() for match in re.finditer("\n", value))]
            decoded_offsets = [0, *(match.end() for match in re.finditer("\n", decoded))]
            for ref in find_refs(decoded, doc=doc, plugin=plugin, archive_has_path=archive_has_path, inside_metadata=True):
                start = decoded_offsets[ref.line - 1] + ref.start
                end = start + len(ref.source_target or ref.raw_target or ref.target)
                quote = None
                if positions:
                    start, end, quote = positions[start][0], positions[end - 1][1], positions[start][2]
                index = bisect_right(offsets, start) - 1
                last = bisect_right(offsets, end) - 1
                column = start - offsets[index] + len(values[index]) - len(value_lines[index])
                end_column = end - offsets[last] + len(values[last]) - len(value_lines[last])
                original = (values[index][column:end_column] if index == last else
                            "\n".join([values[index][column:], *values[index + 1:last], values[last][:end_column]]))
                by_position[first_line + index, column] = ref._replace(
                    line=first_line + index, start=column, source_target=original, yaml_quote=quote)
    return [by_position[position] for position in sorted(by_position)]


def plugin_of(path):
    """The plugins/<name> folder that holds path."""
    parts = Path(path).parts
    index = len(parts) - 1 - parts[::-1].index("plugins")
    return Path(*parts[: index + 2])


def placeholder_start(target):
    """Return the start of the first path component that contains a placeholder."""
    prefix = len(ROOT_VAR) if target.startswith(ROOT_VAR) else 0
    match = PLACEHOLDER.search(target, prefix)
    return target.rfind("/", 0, match.start()) + 1 if match else None


def resolve_reference(doc, plugin, ref):
    parts = ref.partition_target(lambda path: resolve_path(doc, plugin, ref, path, expand_placeholder=False).exists())
    return resolve_path(doc, plugin, ref, parts[0]), parts


def resolve(doc, plugin, ref):
    return resolve_reference(doc, plugin, ref)[0]


def resolve_path(doc, plugin, ref, target, *, expand_placeholder=True):
    """Return the path a reference points at, lexically normalised.

    A placeholder such as data/masvs/MASVS-<GROUP>.md resolves to the folder
    in front of it. A bare anchor resolves to the document itself.
    """
    filename = ref.file_path(target)
    if not valid_path(filename):
        return Path(filename)
    if not filename:
        return Path(doc)
    cut = placeholder_start(ref.path_component(target)) if expand_placeholder else None
    if cut is not None:
        exact = resolve_path(doc, plugin, ref, target, expand_placeholder=False)
        if exact.is_relative_to(plugin) and exact.exists():
            return exact
    target = filename if cut is None else ref.file_path(target[:cut])
    if target.startswith(ROOT_VAR):
        base, target = Path(plugin), target[len(ROOT_VAR) :]
    elif ref.kind == "link" or target.startswith(("../", "./")):
        base = Path(doc).parent
    else:
        base = Path(plugin)
        parts = Path(doc).relative_to(plugin).parts
        if target.startswith("references/") and parts[0] == "skills" and len(parts) > 2:
            own = Path(plugin, "skills", parts[1])
            if (own / target).exists():
                base = own
    return Path(os.path.normpath(base / target))


def valid_path(path):
    return "\0" not in os.fspath(path)


def inside(path, folder):
    """True when path, with symlinks followed, stays in folder."""
    if not valid_path(path):
        return False
    real, root = os.path.realpath(path), os.path.realpath(folder)
    return real == root or real.startswith(root + os.sep)


def walk_files(folder):
    """All files below folder, symlinked folders included, in a stable order."""
    for base, dirs, files in os.walk(folder, followlinks=True):
        dirs.sort()
        for name in sorted(files):
            yield Path(base, name)


def slug(heading, links):
    """GitHub's anchor for a heading."""
    if links:
        blocks = [(0, len(heading))]
        masked = "".join(mask_spans(heading, inline_spans(heading, blocks)))
        spans = list(reference_spans(masked, heading, 0, len(heading), links))
        for opening, closing, end, _ in reversed(spans):
            heading = heading[:opening] + heading[opening + 1:closing] + heading[end:]
    def visible(token):
        if not token[0].startswith("<"):
            return token[0]
        autolink = URI_AUTOLINK.fullmatch(token[0])
        return autolink[1] if autolink else ""

    text = HEADING_INLINE.sub(visible, heading)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


YAML_QUOTED = re.compile(r"""(?:'(?:''|[^'])*'|"(?:\\[\s\S]|[^"\\])*")""")


def metadata_value_end(source, index, end):
    tail = source[end:].split("\n", 1)[0].strip()
    return index + source.count("\n", 0, end) if not tail or tail.startswith("#") else None


YAML_FLOW = re.compile(YAML_QUOTED.pattern + r"|(?:^[ \t]*|[ \t]+)#[^\n]*|[][{}]", re.M)


def flow_end(lines, index, value):
    source = "\n".join([value, *lines[index + 1:]])
    expected = []
    for token in YAML_FLOW.finditer(source):
        char = token[0]
        if char in ("[", "{"):
            expected.append("]" if char == "[" else "}")
        elif char in ("]", "}"):
            if not expected or char != expected.pop():
                return None
            if not expected:
                return metadata_value_end(source, index, token.end())
    return None


YAML_KEY = re.compile(
    r"""(?P<name>"(?:\\.|[^"\\])*"|'(?:''|[^'])*'|[^\s:#\[\]{},'"|>@&*!%`](?:[^:\r\n]|:(?![ \t]|$))*?)"""
    r"[ \t]*:(?=[ \t]|$)[ \t]*(?P<value>.*)"
)


YAML_EXPLICIT_VALUE = re.compile(r":(?=[ \t]|$)[ \t]*(?P<value>.*)")


YAML_PROPERTIES = re.compile(r"(?: (?: &[^\s\[\]{},]+ | !<[^>\n]+> | ![^\s\[\]{},]* ) (?:[ \t]+|$) )*", re.X)


def scalar_start(value):
    return YAML_PROPERTIES.match(value).end()


def metadata_indent(lines):
    for line in lines:
        if line.strip() and not line.lstrip().startswith("#"):
            return len(line) - len(line.lstrip(" "))
    return 0


def flow_mapping_start(lines):
    for index, line in enumerate(lines):
        value = line.lstrip()
        if value and not value.startswith("#"):
            return index if value[scalar_start(value):].startswith("{") else None
    return None


def simple_yaml_mapping(lines):
    flow = flow_mapping_start(lines)
    if flow is not None:
        value = lines[flow].lstrip()
        end = flow_end(lines, flow, value[scalar_start(value):])
        return end is not None and all(not line.strip() or line.lstrip().startswith("#") for line in lines[end + 1:])
    indent = metadata_indent(lines)
    mapping = False
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.strip() and not line.lstrip().startswith("#"):
            width = len(line) - len(line.lstrip(" "))
            if width < indent:
                return False
            if width > indent:
                index += 1
                continue
            line = line[indent:]
            explicit = False
            if line.startswith("? ") and index + 1 < len(lines):
                explicit_value = YAML_EXPLICIT_VALUE.fullmatch(lines[index + 1][indent:])
                if explicit_value:
                    explicit = True
                    index += 1
                    line = lines[index][indent:]
            sequence_item = line.startswith("- ")
            if sequence_item and not mapping:
                return False
            value = line[2:].lstrip() if sequence_item else line
            key = YAML_KEY.fullmatch(value) or (YAML_EXPLICIT_VALUE.fullmatch(value) if explicit else None)
            if key:
                mapping = True
                value = key["value"]
            elif not sequence_item:
                return False
            value = value[scalar_start(value):]
            if value.startswith(("[", "{")):
                end = flow_end(lines, index, value)
                if end is None:
                    return False
                index = end
            elif value.startswith(('"', "'")):
                source = "\n".join([value, *lines[index + 1:]])
                quoted = YAML_QUOTED.match(source)
                end = metadata_value_end(source, index, quoted.end()) if quoted else None
                if end is None:
                    return False
                index = end
            elif not value.startswith(("|", ">")):
                scalar = re.split(r"[ \t]+#", value, maxsplit=1)[0]
                if re.search(r":(?:[ \t]|$)", scalar):
                    return False
        index += 1
    return mapping


@lru_cache(maxsize=512)
def yaml_mapping(body, parser):
    try:
        return isinstance(parser.safe_load(body), dict)
    except (parser.YAMLError, ValueError):
        return False


def front_matter(lines):
    if not lines or lines[0].rstrip() != "---":
        return 0
    for number, line in enumerate(lines[1:], 2):
        if line.rstrip() not in ("---", "..."):
            continue
        body = lines[1:number - 1]
        if yaml is not None:
            return number if yaml_mapping("\n".join(body), yaml) else 0
        # Standalone packaging recognizes the metadata structures used in bundled files.
        return number if simple_yaml_mapping(body) else 0
    return 0


def metadata_values(lines):
    end = front_matter(lines)
    if not end:
        return
    yield from yaml_block_values(lines[1:end - 1], 2)


def yaml_block_values(body, first_line):
    flow = flow_mapping_start(body)
    if flow is not None:
        line = body[flow]
        value = line.lstrip()
        start = len(line) - len(value) + scalar_start(value)
        yield first_line + flow, [" " * start + line[start:], *body[flow + 1:]], 0
        return
    indent = metadata_indent(body)
    index = 0
    while index < len(body):
        line = body[index]
        content = line[indent:]
        sequence = re.match(r"-[ \t]+", content)
        prefix = indent + (sequence.end() if sequence else 0)
        key = YAML_KEY.fullmatch(line[prefix:]) or YAML_EXPLICIT_VALUE.fullmatch(content)
        if sequence and key:
            end = index + 1
            while end < len(body):
                candidate = body[end]
                if candidate.strip() and not candidate.lstrip().startswith("#") and not candidate.startswith(" " * (indent + 1)):
                    break
                end += 1
            item = [" " * prefix + line[prefix:], *body[index + 1:end]]
            yield from yaml_block_values(item, first_line + index)
            index = end
            continue
        if not key and not sequence:
            if line.strip() and not line.lstrip().startswith(("#", "? ")):
                yield first_line + index, [line], indent
            index += 1
            continue
        start = prefix + key.start("value") if key else prefix
        start += scalar_start(line[start:])
        value = line[start:]
        last = index
        if value.startswith(('"', "'")):
            source = "\n".join([value, *body[index + 1:]])
            quoted = YAML_QUOTED.match(source)
            if quoted:
                last = index + source.count("\n", 0, quoted.end())
        elif value.startswith(("[", "{")):
            last = flow_end(body, index, value) or index
        else:
            for next_index in range(index + 1, len(body)):
                candidate = body[next_index]
                nested = candidate.startswith(" " * (indent + 1)) or (
                    key is not None and not sequence and candidate[indent:].startswith("- "))
                if candidate.strip() and not nested:
                    break
                last = next_index
        if last > index and (not value or value.startswith("#")):
            yield from yaml_block_values(body[index + 1:last + 1], first_line + index + 1)
        else:
            scalar_indent = prefix if key else indent
            yield first_line + index, [" " * start + value, *body[index + 1:last + 1]], scalar_indent
        index = last + 1


def metadata_documents(values, indent):
    first = values[0].lstrip()
    block_scalar = re.fullmatch(r"[|>](?P<indicators>[+\-0-9]*)(?:[ \t]+#.*)?", first)
    explicit = re.search(r"[1-9]", block_scalar["indicators"]) if block_scalar else None
    if explicit:
        width = indent + int(explicit[0])
        body = "\n".join(line[width:] for line in values[1:])
    else:
        body = textwrap.dedent("\n".join(values[1:]))
    if block_scalar:
        value = "\n" + body
        if first.startswith(">"):
            decoded, positions = fold_metadata(value)
            yield value, decoded, positions
        else:
            yield value, value, []
        return
    value = first + "\n" + body
    value = YAML_FLOW.sub(lambda token: " " * len(token[0]) if token[0].lstrip().startswith("#")
                         else token[0], value)
    if not value.startswith(("[", "{")):
        decoded, positions = metadata_scalar(value)
        yield value, decoded, positions
        return
    for start, end in flow_scalar_spans(value):
        start += scalar_start(value[start:end])
        decoded, positions = metadata_scalar(value[start:end])
        yield value, decoded, [(start + first, start + last, quote) for first, last, quote in positions]


def metadata_scalar(value):
    if value.startswith(('"', "'")):
        return decode_metadata(value)
    return fold_metadata(value, plain=True)


YAML_FLOW_SEPARATORS = re.compile(YAML_QUOTED.pattern + r"""|[][{},]|:(?=[\s\[\]{},'"]|$)""")


def flow_scalar_spans(value):
    start = 0
    for token in YAML_FLOW_SEPARATORS.finditer(value):
        if token[0].startswith(('"', "'")):
            continue
        if token[0] != ":":
            scalar = value[start:token.start()]
            stripped = scalar.strip()
            if stripped:
                first = start + len(scalar) - len(scalar.lstrip())
                yield first, first + len(stripped)
        start = token.end()


def fold_metadata(value, *, plain=False):
    parts, positions = [], []
    cursor = 0
    separator = (re.compile(r"(?<=\S)[ \t]*\n(?:[ \t]*\n)*[ \t]*(?=\S)") if plain else
                 re.compile(r"(?<=[^\n])\n(?:[ \t]*\n)*(?=[^ \t\n])"))
    for match in separator.finditer(value):
        start, end = match.span()
        line_start = value.rfind("\n", 0, start) + 1
        if not plain and value[line_start] in " \t":
            continue
        parts.append(value[cursor:start])
        positions.extend((index, index + 1, None) for index in range(cursor, start))
        replacement = "\n" * (match[0].count("\n") - 1) or " "
        parts.append(replacement)
        positions.extend((start, end, None) for _ in replacement)
        cursor = end
    parts.append(value[cursor:])
    positions.extend((index, index + 1, None) for index in range(cursor, len(value)))
    return "".join(parts), positions


YAML_ESCAPES = {
    "0": "\0", "a": "\a", "b": "\b", "t": "\t", "n": "\n", "v": "\v", "f": "\f", "r": "\r",
    "e": "\x1b", " ": " ", '"': '"', "\\": "\\", "/": "/", "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029",
}
YAML_QUOTED_BREAK = r"[ \t]*\n(?:[ \t]*\n)*[ \t]*"
YAML_DOUBLE_ESCAPE = re.compile(
    r"""\\(?:x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|\n(?:[ \t]*\n)*[ \t]*|[\s\S])""" + "|" + YAML_QUOTED_BREAK
)
YAML_SINGLE_ESCAPE = re.compile("''|" + YAML_QUOTED_BREAK)


def decode_metadata(value):
    scalar = YAML_QUOTED.match(value)
    if scalar is None:
        return value, []
    parts, positions = [], []
    cursor = 0

    def copy(start, end, quote=None):
        parts.append(value[start:end])
        positions.extend((index, index + 1, quote) for index in range(start, end))

    start, end = scalar.span()
    quote = value[start]
    cursor = start + 1
    escapes = YAML_DOUBLE_ESCAPE if quote == '"' else YAML_SINGLE_ESCAPE
    for escape in escapes.finditer(value, cursor, end - 1):
        copy(cursor, escape.start(), quote)
        code = escape[0][1:]
        if not escape[0].startswith(("\\", "'")):
            decoded = "\n" * (escape[0].count("\n") - 1) or " "
        elif quote == "'":
            decoded = "'"
        elif code.startswith("\n"):
            decoded = "\n" * (code.count("\n") - 1)
        elif len(code) > 1:
            number = int(code[1:], 16)
            decoded = chr(number) if number <= 0x10FFFF else escape[0]
        else:
            decoded = YAML_ESCAPES.get(code, escape[0])
        parts.append(decoded)
        positions.extend((escape.start(), escape.end(), quote) for _ in decoded)
        cursor = escape.end()
    copy(cursor, end - 1, quote)
    cursor = end
    copy(cursor, len(value))
    decoded = "".join(parts)
    if "\r\n" in decoded:
        for match in reversed(list(re.finditer("\r\n", decoded))):
            start, end = match.span()
            positions[start:end] = [(positions[start][0], positions[start + 1][1], positions[start][2])]
        decoded = decoded.replace("\r\n", "\n")
    return decoded, positions


def mask_link_markup(source, blocks, destinations=None, *, image_labels=()):
    masked = list(source)
    for start, end in image_labels:
        blank_range(masked, start, end)
    for start, end in blocks:
        for label_start, match in markdown_links(source, start, end):
            if destinations is not None:
                destinations.append((match.start(1), match[1]))
            first = label_start if image_link(source, label_start) else match.start()
            blank_range(masked, first, match.end())
    return masked


def anchors(text, headings=None, *, explicit_ids=None):
    text = text.replace("\r\n", "\n")
    contexts, prefixes, html_starts, lines, _, blocks, source, table_lines, definitions, spans = markdown_syntax(text, yaml)
    source = "".join(mask_spans(source, spans))
    _, images, _ = reference_uses(source, text, blocks, definitions)
    masked = mask_link_markup(source, blocks, image_labels=images)
    seen, used = {}, set()
    explicit = scan_html(lines, "".join(masked), definitions, container_prefixes=prefixes, html_starts=html_starts).ids
    if explicit_ids is not None:
        explicit_ids.update(explicit)
    result = set(explicit)
    links = named_references(definitions)
    paragraph = []
    previous_container = None
    last_paragraph_position = None
    for number, original, block in lines:
        heading = None
        if not block and number not in table_lines and number not in definitions:
            content, depth, list_indent, indent, item = contexts[number]
            container = (depth, list_indent)
            if item or container != previous_container:
                paragraph.clear()
            previous_container = container
            line = content.lstrip(" \t")
            atx = re.match(r"^#{1,6}\s+(.*?)\s*#*\s*$", line) if indent < 4 else None
            if atx:
                heading = atx[1]
                position = (number, len(original) - len(line) + atx.end(1))
            elif paragraph and indent < 4 and re.fullmatch(r"(?:=+|-+)[ \t]*", line):
                heading = " ".join(paragraph)
                position = last_paragraph_position
            elif line.strip() and not BLOCK_LINE.match(line):
                paragraph.append(line.strip())
                last_paragraph_position = (number, len(original.rstrip(" \t")))
                continue
        paragraph.clear()
        if heading is not None:
            name = slug(heading, links)
            count = seen.get(name, 0)
            anchor = f"{name}-{count}" if count else name
            while anchor in used:
                count += 1
                anchor = f"{name}-{count}"
            seen[name] = count + 1
            used.add(anchor)
            result.add(anchor)
            if headings is not None:
                headings.append((*position, anchor, name))
    return result


@lru_cache(maxsize=512)
def anchor_names(text, _yaml_parser):
    return frozenset(anchors(text))


def has_anchor(text, fragment):
    """Check a Markdown heading fragment, allowing the standard top-of-page link."""
    anchor = unquote(fragment)
    return anchor.lower() == "top" or anchor in anchor_names(text, yaml)
