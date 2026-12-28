#!/usr/bin/env python3
"""Advisory: check cited URLs, OpenCRE IDs and CWE IDs against the live sources.

    links.py [--root DIR] [--delay SECONDS]

Writes a Markdown report to stdout. Upstream data files, Markdown code blocks,
inline code spans and HTML pre/code elements are excluded. URLs inside code
examples stay excluded even when the example uses clickable HTML markup.
Requests carry no repository or user details beyond the cited URL or ID.
"""
import argparse
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from bisect import bisect_right
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import refs  # noqa: E402

AGENT = "playbook-link-check"
TIMEOUT = 20
CRE_API = "https://www.opencre.org/rest/v1/id/"
CWE_API = "https://cwe-api.mitre.org/api/v1/cwe/"
CRE_ID = re.compile(r"(?:opencre\.org/cre/|OpenCRE:? )(\d{3}-\d{3})\b")
CWE_ID = re.compile(r"\bCWE-(\d+)\b(?:\s*(?:—|–|:)\s*([A-Z][^|;\n\[]+))?")
# Only public host names are requested, never addresses or example hosts.
PUBLIC = re.compile(r"https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(:\d+)?([/?#]|$)")
SKIP = re.compile(r"example\.(com|org|net)|\.(example|internal|local|test|invalid)\b|"
                  r"[{}<>$*]|XXX|CRE-ID|##")


def documents(root):
    yield from sorted(root.glob("*.md"))
    for path in sorted(root.glob("plugins/*/**/*.md")):
        if path.relative_to(root).parts[2] != "data":
            yield path


def url_positions(text):
    contexts, prefixes, html_starts = {}, {}, set()
    blocks = list(refs.lines_outside_fences(text, heading_context=contexts, container_prefixes=prefixes,
                                           html_starts=html_starts))
    blocks = refs.mask_html_examples(text, blocks)
    offsets, inline_blocks, source, _, definitions = refs.inline_regions(blocks, len(text), contexts, prefixes)
    source = "".join(refs.mask_spans(source, refs.inline_spans(source, inline_blocks)))
    markdown_targets = []
    _, images, _ = refs.reference_uses(source, text, inline_blocks, definitions)
    masked = refs.mask_link_markup(source, inline_blocks, markdown_targets, image_labels=images)
    inline_html = "".join(masked)
    html = refs.scan_html(blocks, inline_html, definitions, container_prefixes=prefixes,
                          html_starts=html_starts, inline_urls=True)
    literal_ranges = []
    for (line, column), end in html.literal_ranges:
        first = offsets[line - 1] + column
        last = offsets[end[0] - 1] + end[1] if end is not None else len(text)
        literal_ranges.append((first, last))
        refs.blank_range(masked, first, last)
    for token in refs.HEADING_INLINE.finditer(inline_html):
        if token[0].startswith("<"):
            refs.blank_range(masked, token.start(), token.end())
    prose = "".join(masked).split("\n")
    targets = [(offset, target) for offset, target in markdown_targets
               if not any(first <= offset < last for first, last in literal_ranges)]
    for number, _, block in blocks:
        if block is None:
            for match in refs.BARE_HTTP_URL.finditer(prose[number - 1]):
                targets.append((offsets[number - 1] + match.start(), match[0].rstrip(".,:;")))
    targets.extend((offsets[number - 1] + column, target) for number, column, target in html.urls)
    return sorted(targets)


def document_urls(text):
    offsets = [0, *(match.end() for match in re.finditer("\n", text))]
    targets = {}
    for offset, target in url_positions(text):
        targets.setdefault(bisect_right(offsets, offset), []).append(target)
    for start, values, indent in refs.metadata_values(text.split("\n")):
        for value, decoded, positions in refs.metadata_documents(values, indent):
            raw_lines = [0, *(match.end() for match in re.finditer("\n", value))]
            for offset, target in url_positions(decoded):
                raw = positions[offset][0] if positions else offset
                number = start + bisect_right(raw_lines, raw) - 1
                targets.setdefault(number, []).append(target)
    return targets


def cited(root):
    """Return {url: place}, {cre id: place} and {cwe id: (place, cited names)}."""
    urls, cres, cwes = {}, {}, {}
    for path in documents(root):
        text = path.read_text(encoding="utf-8")
        targets = document_urls(text)
        for number, line in enumerate(text.split("\n"), 1):
            place = f"{path.relative_to(root).as_posix()}:{number}"
            for url in targets.get(number, ()):
                if PUBLIC.match(url) and not SKIP.search(url):
                    urls.setdefault(url, place)
            for cre in CRE_ID.findall(line):
                cres.setdefault(cre, place)
            for cwe, name in CWE_ID.findall(line):
                entry = cwes.setdefault(cwe, (place, set()))
                if name:
                    entry[1].add((name.strip().rstrip("."), place))
    return urls, cres, cwes


def fetch(url, delay):
    """Return (HTTP status or error text, body)."""
    time.sleep(delay)
    try:
        request = urllib.request.Request(url.replace(" ", "%20"), headers={"User-Agent": AGENT})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b""
    except (http.client.InvalidURL, OSError, ValueError) as error:
        return str(getattr(error, "reason", error)), b""


def get_json(url, delay):
    status, body = fetch(url, delay)
    try:
        return status, json.loads(body) if status == 200 else None
    except ValueError:
        return "not JSON", None


def cwe_name(identifier, delay):
    """The API serves weaknesses, categories and views from different paths."""
    status, kind = get_json(CWE_API + identifier, delay)
    if not kind:
        return status, None
    path, key = {"category": ("category/", "Categories"), "view": ("view/", "Views")}.get(
        kind[0]["Type"], ("weakness/", "Weaknesses"))
    status, data = get_json(CWE_API + path + identifier, delay)
    return status, data[key][0]["Name"] if data else None


def normal(name):
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=Path(__file__).resolve().parents[2])
    parser.add_argument("--delay", type=float, default=0.5, help="pause before each request")
    args = parser.parse_args()
    urls, cres, cwes = cited(Path(args.root).resolve())

    print(f"## Links\n\n{len(urls)} unique URLs.\n")
    for url, place in sorted(urls.items()):
        status, _ = fetch(url, args.delay)
        if status != 200:
            print(f"- {status}: {url} ({place})", flush=True)

    print(f"\n## OpenCRE\n\n{len(cres)} IDs. Compare each name with the text that cites it.\n")
    for cre, place in sorted(cres.items()):
        status, data = get_json(CRE_API + cre, args.delay)
        name = data["data"]["name"] if data else f"lookup failed: {status}"
        print(f"- {cre}: {name} ({place})", flush=True)

    print(f"\n## CWE\n\n{len(cwes)} IDs. Listed below: failed lookups and differing names.\n")
    for identifier, (place, given) in sorted(cwes.items(), key=lambda c: int(c[0])):
        status, name = cwe_name(identifier, args.delay)
        if name is None:
            print(f"- CWE-{identifier}: lookup failed: {status} ({place})", flush=True)
            continue
        for text, where in sorted(given):
            if not normal(name).startswith(normal(text)) and not normal(text).startswith(
                    normal(name)):
                print(f"- CWE-{identifier} is {name!r}, cited as {text!r} ({where})", flush=True)


if __name__ == "__main__":
    main()
