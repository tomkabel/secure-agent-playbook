#!/usr/bin/env python3
"""
Split OWASP AISVS chapter markdown into one file per section.

Reads the `en/` directory of an AISVS release (or one chapter file) and writes
C<x>.<y>.md for every `## C<x>.<y>` section, with frontmatter derived from the
source. A directory run also writes a README.md index. Section files in the
destination that the source no longer has are removed.

Usage:
    python scripts/extract_aisvs_sections.py <path/to/1.01/en> <dest_dir> --commit <sha>
    python scripts/extract_aisvs_sections.py <chapter.md> <dest_dir>

The source directory (or the chapter file's parent) must contain
0x00-Header.yaml with a "Version x.y" field value.
"""

import argparse
import re
import sys
from pathlib import Path

CHAPTER_GLOB = "0x10-C*.md"
CHAPTER_RE = re.compile(r"^# C(\d+)\s+(.+?)\s*$", re.MULTILINE)
# The "C" is optional: some upstream revisions write "## 10.1 Title".
SECTION_RE = re.compile(r"^## C?(\d+\.\d+)\s+(.+?)\s*$", re.MULTILINE)
NEXT_H2_RE = re.compile(r"^## ", re.MULTILINE)
REQUIREMENT_RE = re.compile(r"^\|\s*\*\*(\d+\.\d+\.\d+)\*\*\s*\|\s*(.*?)\s*\|\s*([123])\s*\|\s*$")
# A retired identifier keeps its row, without a level; it is not a requirement.
REMOVED_RE = re.compile(r"^\|\s*\*\*\d+\.\d+\.\d+\*\*\s*\|\s*Requirement removed\.\s*\|\s*\|\s*$")
VERSION_RE = re.compile(r"Version (\d+(?:\.\d+)+)")
SECTION_FILE_RE = re.compile(r"^C(\d+)\.\d+\.md$")


def parse_chapter(text: str) -> dict:
    """Parse one chapter into {number, title, sections}. Raises ValueError."""
    chapter = CHAPTER_RE.search(text)
    if not chapter:
        raise ValueError("no '# C<n> Title' chapter heading")
    number = int(chapter.group(1))
    sections = []
    seen = set()
    for match in SECTION_RE.finditer(text):
        section_id = match.group(1)
        if int(section_id.split(".")[0]) != number:
            raise ValueError(f"section C{section_id} is in chapter C{number}")
        if section_id in seen:
            raise ValueError(f"duplicate section C{section_id}")
        seen.add(section_id)
        end = NEXT_H2_RE.search(text, match.end())
        body = text[match.start() : end.start() if end else len(text)].strip()
        body = body.removesuffix("---").rstrip()
        requirements = []
        for line in body.splitlines():
            if not (line.startswith("|") and line[1:].lstrip().startswith("**")) or REMOVED_RE.match(line):
                continue
            row = REQUIREMENT_RE.match(line)
            if not row or not row.group(1).startswith(f"{section_id}."):
                raise ValueError(f"unreadable requirement row in C{section_id}: {line[:80]}")
            requirements.append((row.group(1), row.group(2), int(row.group(3))))
        if not requirements:
            raise ValueError(f"section C{section_id} has no requirement rows")
        sections.append(
            {"id": f"C{section_id}", "title": match.group(2), "body": body, "requirements": requirements}
        )
    if not sections:
        raise ValueError(f"no sections matched in chapter C{number}")
    return {"number": number, "title": chapter.group(2), "sections": sections}


def read_version(source_dir: Path) -> str:
    header = source_dir / "0x00-Header.yaml"
    match = VERSION_RE.search(header.read_text(encoding="utf-8")) if header.is_file() else None
    if not match:
        raise ValueError(f"no 'Version x.y' in {header}")
    return match.group(1)


def load(source: Path) -> list[dict]:
    """Parse a chapter file, or every chapter file in a directory, in chapter order."""
    if source.is_dir():
        paths = list(source.glob(CHAPTER_GLOB))
        if not paths:
            raise ValueError(f"no chapter files ({CHAPTER_GLOB}) in {source}")
    elif source.is_file():
        paths = [source]
    else:
        raise ValueError(f"not a file or directory: {source}")
    chapters = []
    for path in paths:
        try:
            chapters.append(parse_chapter(path.read_text(encoding="utf-8")))
        except ValueError as error:
            raise ValueError(f"{path.name}: {error}") from error
    chapters.sort(key=lambda c: c["number"])
    numbers = [c["number"] for c in chapters]
    if source.is_dir() and numbers != list(range(1, len(numbers) + 1)):
        raise ValueError(f"chapters missing or duplicated in {source}: found {numbers}")
    return chapters


def render_section(chapter: dict, section: dict, version: str) -> str:
    levels = sorted({level for _, _, level in section["requirements"]})
    title = section["title"].replace('"', '\\"')
    chapter_title = chapter["title"].replace('"', '\\"')
    return (
        "---\n"
        f'title: "{title}"\n'
        f'aisvs_chapter: "C{chapter["number"]} {chapter_title}"\n'
        f'aisvs_version: "{version}"\n'
        f"levels: [{', '.join(map(str, levels))}]\n"
        f"requirement_count: {len(section['requirements'])}\n"
        "---\n\n"
        f"{section['body']}\n"
    )


def render_index(chapters: list[dict], version: str, commit: str) -> str:
    lines = [
        f"# OWASP AISVS {version}: section index",
        "",
        f"One file per section of the [OWASP Artificial Intelligence Security Verification Standard](https://github.com/OWASP/AISVS) {version}, "
        f"generated from commit `{commit}` by `scripts/extract_aisvs_sections.py`. Do not edit by hand.",
        "",
        "Copyright 2025-2026 The AISVS Project. Licensed under "
        "[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). "
        "Changes: chapters are split into section files and frontmatter is added; requirement text is unchanged.",
        "",
        f"Cite a requirement as `v{version}-Cx.y.z`.",
        "",
        "| Chapter | Title | Sections | L1 | L2 | L3 | Total |",
        "|---|---|---|---|---|---|---|",
    ]
    totals = [0, 0, 0]
    for chapter in chapters:
        counts = [0, 0, 0]
        for section in chapter["sections"]:
            for _, _, level in section["requirements"]:
                counts[level - 1] += 1
        totals = [t + c for t, c in zip(totals, counts)]
        links = ", ".join(f"[{s['id']}]({s['id']}.md)" for s in chapter["sections"])
        lines.append(
            f"| C{chapter['number']} | {chapter['title']} | {links} | "
            f"{counts[0]} | {counts[1]} | {counts[2]} | {sum(counts)} |"
        )
    lines.append(f"| All | | | {totals[0]} | {totals[1]} | {totals[2]} | {sum(totals)} |")
    return "\n".join(lines) + "\n"


def extract(source: Path, dest_dir: Path, commit: str | None = None) -> list[Path]:
    """Write section files (and, for a directory, README.md). Returns section paths.

    Everything is parsed before anything is written or removed. A single-file run
    only replaces that chapter's section files and leaves README.md alone.
    """
    source, dest_dir = Path(source), Path(dest_dir)
    if source.is_dir() and not commit:
        raise ValueError("a directory run needs the source commit for README.md")
    chapters = load(source)
    version = read_version(source if source.is_dir() else source.parent)
    files = {
        f"{s['id']}.md": render_section(c, s, version) for c in chapters for s in c["sections"]
    }

    dest_dir.mkdir(parents=True, exist_ok=True)
    numbers = {c["number"] for c in chapters}
    for old in dest_dir.glob("C*.md"):
        match = SECTION_FILE_RE.match(old.name)
        if match and old.name not in files and (source.is_dir() or int(match.group(1)) in numbers):
            old.unlink()
    for name, content in files.items():
        (dest_dir / name).write_bytes(content.encode("utf-8"))
    if source.is_dir():
        (dest_dir / "README.md").write_bytes(render_index(chapters, version, commit).encode("utf-8"))
    return [dest_dir / name for name in files]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("source", type=Path, help="AISVS en/ directory or one chapter file")
    parser.add_argument("dest", type=Path, help="output directory")
    parser.add_argument("--commit", help="OWASP/AISVS commit of the source (required for a directory)")
    args = parser.parse_args(argv)
    try:
        paths = extract(args.source, args.dest, args.commit)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Wrote {len(paths)} section(s) to {args.dest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
