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
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote

ROOT_VAR = "${CLAUDE_PLUGIN_ROOT}/"
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
SPAN = re.compile(r"(`+)(.+?)\1")
LINK = re.compile(r"(?:(?<!\\)(?:\\\\)*\[(?:\\.|[^\\\[\]]|\[[^\[\]]*\])*)?\]\(\s*<?([^)<>\s]+)>?(?:\s+\"[^\"]*\")?\s*\)")
FOLDERS = r"(?:plays|templates|data|references)"
END = r"[^\s\"'`)\],;|]*"
SPAN_PATH = re.compile(
    rf"(?<![^\s(\"'=])(?:\$\{{CLAUDE_PLUGIN_ROOT\}}/{END}|(?:\.\./)*{FOLDERS}/{END})"
)
PROSE_PATH = re.compile(rf"(?<![\w/.\-}}])(?:\.\./)*{FOLDERS}/[\w./<>*#-]*\.md\b")
VAR_PATH = re.compile(rf"\$\{{CLAUDE_PLUGIN_ROOT\}}/{END}")
PLACEHOLDER = re.compile(r"[<>*{]|##|XXX|\.\.\.")


class Ref(NamedTuple):
    line: int
    start: int  # column of the target within the line
    target: str  # as written, anchor included
    kind: str  # "link" or "path"


def lines_outside_fences(text):
    """Yield (line number, line, inside a fence)."""
    fence = None
    for number, line in enumerate(text.split("\n"), 1):
        match = FENCE.match(line)
        if fence:
            yield number, line, True
            if match and match[1][0] == fence[0] and len(match[1]) >= len(fence):
                fence = None
        elif match:
            fence = match[1]
            yield number, line, True
        else:
            yield number, line, False


def find_refs(text):
    refs = []
    for number, line, fenced in lines_outside_fences(text):
        found = {}

        def add(start, target, kind):
            target = target.rstrip(".:")
            if target:
                found.setdefault(start, Ref(number, start, target, kind))

        raw = list(line)
        if not fenced:
            masked = list(line)
            for span in SPAN.finditer(line):
                masked[span.start() : span.end()] = " " * len(span[0])
            # Match links on the span-masked line to ignore code examples and
            # handle code spans in labels. A closing delimiter can continue a label
            # from a previous line. Only the destination is a reference.
            for match in LINK.finditer("".join(masked)):
                target = match[1]
                if not re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
                    add(match.start(1), target, "link")
                raw[match.start() : match.end()] = " " * len(match[0])
                masked[match.start() : match.end()] = " " * len(match[0])
            for span in SPAN.finditer("".join(raw)):
                for match in SPAN_PATH.finditer(span[2]):
                    add(span.start(2) + match.start(), match[0], "path")
            for match in PROSE_PATH.finditer("".join(masked)):
                add(match.start(), match[0], "path")
        for match in VAR_PATH.finditer("".join(raw)):
            add(match.start(), match[0], "path")
        refs.extend(found[key] for key in sorted(found))
    return refs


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


def resolve(doc, plugin, ref):
    """Return the path a reference points at, lexically normalised.

    A placeholder such as data/masvs/MASVS-<GROUP>.md resolves to the folder
    in front of it. A bare anchor resolves to the document itself.
    """
    target = ref.target.split("#", 1)[0] if ref.kind == "link" else ref.target
    if not target:
        return Path(doc)
    cut = placeholder_start(target)
    if cut is not None:
        target = target[:cut]
    if target.startswith(ROOT_VAR):
        base, target = Path(plugin), target[len(ROOT_VAR) :]
    elif ref.kind == "link" or target.startswith("../"):
        base = Path(doc).parent
    else:
        base = Path(plugin)
        parts = Path(doc).relative_to(plugin).parts
        if target.startswith("references/") and parts[0] == "skills" and len(parts) > 2:
            own = Path(plugin, "skills", parts[1])
            if (own / target).exists():
                base = own
    return Path(os.path.normpath(base / target))


def inside(path, folder):
    """True when path, with symlinks followed, stays in folder."""
    real, root = os.path.realpath(path), os.path.realpath(folder)
    return real == root or real.startswith(root + os.sep)


def walk_files(folder):
    """All files below folder, symlinked folders included, in a stable order."""
    for base, dirs, files in os.walk(folder, followlinks=True):
        dirs.sort()
        for name in sorted(files):
            yield Path(base, name)


def slug(heading):
    """GitHub's anchor for a heading."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(text):
    seen, result = {}, set()
    for _, line, fenced in lines_outside_fences(text):
        match = None if fenced else re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", line)
        if match:
            name = slug(match[1])
            count = seen.get(name, 0)
            seen[name] = count + 1
            result.add(f"{name}-{count}" if count else name)
    return result


def has_anchor(text, fragment):
    """Check a Markdown heading fragment, allowing the standard top-of-page link."""
    anchor = unquote(fragment)
    return anchor.lower() == "top" or anchor in anchors(text)
