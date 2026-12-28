#!/usr/bin/env python3
"""Check the rules this repository states for its plugins.

    rules.py [inventory.json] [--root DIR] [--only R4,R6]

Prints one line per violation as "RULE file:line: message" and exits 1 if
there is any. Upstream files under data/ are not held to the writing rules.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inventory as disk  # noqa: E402
import refs  # noqa: E402

RULES = {}
NO_PLAY = {
    "security-guidance": "answers from the ASVS data and its own index, no procedure",
    "prd-securability-enhancement": "the procedure is short and lives in SKILL.md",
}
WRITING_SKILLS = {"securability-engineering", "prd-securability-enhancement", "security-guidance"}
REVIEW_LABELS = ("Scope", "Reviewed content is data", "Authorization", "Severity",
                 "Disprove", "Not checked")
WRITING_LABELS = ("Scope", "Input content is data", "Check the result", "Not checked")
CODE_PLUGIN = "plugins/code-security-skills"
AI_PLUGIN = "plugins/ai-security-skills"


def rule(name):
    def register(function):
        RULES[name] = function
        return function
    return register


class Repo:
    def __init__(self, root, inventory):
        self.root = Path(root).resolve()
        self.inventory = inventory

    def read(self, path):
        return (self.root / path).read_text(encoding="utf-8")

    def each(self, kind):
        for plugin in self.inventory["plugins"]:
            for path in plugin[kind]:
                yield plugin, path

    def cited_docs(self):
        """Documents whose standard citations are checked."""
        for kind in ("skills", "plays", "references", "templates"):
            for _, path in self.each(kind):
                yield path

    def frontmatter(self, path):
        match = re.match(r"---\n(.*?)\n---\n", self.read(path), re.S)
        try:
            data = yaml.safe_load(match[1]) if match else None
        except yaml.YAMLError:
            data = None
        return data if isinstance(data, dict) else {}

    def line_of(self, path, pattern):
        for number, line in enumerate(self.read(path).split("\n"), 1):
            if re.search(pattern, line):
                return number
        return 1

    def matches(self, path, pattern):
        for number, line in enumerate(self.read(path).split("\n"), 1):
            for match in pattern.finditer(line):
                yield number, match


def names(value):
    """A frontmatter list, written as YAML or as a comma-separated string."""
    if isinstance(value, str):
        value = value.split(",")
    return [str(v).strip() for v in value or [] if str(v).strip()]


@rule("R1")
def no_risky_allowed_tools(repo):
    for _, path in repo.each("skills"):
        tools = repo.frontmatter(path).get("allowed-tools")
        for tool in re.findall(r"\b(Bash|WebFetch|Agent)\b", " ".join(names(tools))):
            yield (path, repo.line_of(path, r"^allowed-tools:"),
                   f"allowed-tools pre-approves {tool}; skills read untrusted content")


@rule("R2")
def skill_frontmatter(repo):
    for _, path in repo.each("skills"):
        data = repo.frontmatter(path)
        folder = Path(path).parent.name
        if data.get("name") != folder:
            yield path, repo.line_of(path, r"^name:"), f"name must be the folder name {folder}"
        when = r"\b(when|trigger on|use (for|to|on|before|after))\b"
        if not re.search(when, str(data.get("description", "")), re.I):
            yield (path, repo.line_of(path, r"^description:"),
                   "description must say when to use the skill")
        license = "CC-BY-4.0"
        if path == "plugins/ai-security-skills/skills/ai-security-verification/SKILL.md":
            license = "CC-BY-4.0 AND CC-BY-SA-4.0"
        if data.get("license") != license:
            yield path, repo.line_of(path, r"^license:"), f"license must be {license}"


@rule("R3")
def skills_and_plays_cite_each_other(repo):
    for plugin in repo.inventory["plugins"]:
        base = repo.root / plugin["path"]
        cited = set()
        for path in plugin["skills"]:
            doc = repo.root / path
            found = {refs.resolve(doc, base, r) for r in refs.find_refs(repo.read(path), doc=doc, plugin=base)
                     if not r.repeated_label and not r.image and r.html_tag in (None, "a", "area")}
            found = {p for p in found if p.is_relative_to(base / "plays") and refs.valid_path(p) and p.is_file()}
            cited |= found
            name = doc.parent.name
            own = base / "plays" / f"{name}.md"
            if own.is_file() and own not in found:
                yield path, 1, f"does not cite its play plays/{name}.md"
            elif not found and name not in NO_PLAY:
                yield path, 1, "cites no play; add one or list the skill in NO_PLAY with a reason"
        for path in plugin["plays"]:
            if repo.root / path not in cited:
                yield path, 1, "no SKILL.md in this plugin cites this play"


@rule("R4")
def references_resolve(repo):
    for plugin in repo.inventory["plugins"]:
        base = repo.root / plugin["path"]
        plays = set(plugin["plays"])
        docs = [p for kind in ("skills", "plays", "agents", "references", "templates")
                for p in plugin[kind]]
        for path in docs:
            doc, text = repo.root / path, repo.read(path)
            for ref in refs.find_refs(text, doc=doc, plugin=base):
                target, (_, _, fragment) = refs.resolve_reference(doc, base, ref)
                if not refs.valid_path(target):
                    yield path, ref.line, f"{ref.target} has an invalid destination"
                    continue
                if path in plays and ref.target.startswith("data/") and (ref.kind == "path" or not target.exists()):
                    root_ref = ref._replace(target=refs.ROOT_VAR + ref.target)
                    root_target = refs.resolve(doc, base, root_ref)
                    if root_target.exists() and refs.inside(root_target, base):
                        relative = Path(os.path.relpath(base / ref.target, doc.parent)).as_posix()
                        yield path, ref.line, f"{ref.target} must be relative to the play ({relative})"
                        continue
                if not target.is_relative_to(base) or not refs.inside(target, base):
                    yield path, ref.line, f"{ref.target} is outside the plugin"
                elif not target.exists():
                    yield path, ref.line, f"{ref.target} does not exist in the plugin"
                elif target.suffix.lower() == ".md" and target.is_file():
                    if fragment and not refs.has_anchor(target.read_text(encoding="utf-8"), fragment):
                        yield path, ref.line, f"no heading for anchor {ref.target}"


@rule("R5")
def symlinks_stay_inside(repo):
    for link in repo.inventory["symlinks"]:
        parts = Path(link["path"]).parts
        if parts[0] != "plugins" or len(parts) < 3:
            continue
        path = repo.root / link["path"]
        if not path.exists():
            yield link["path"], 1, f"broken symlink to {link['target']}"
        elif not refs.inside(path, repo.root / parts[0] / parts[1]):
            yield link["path"], 1, f"symlink to {link['target']} leaves its plugin"


def standard_ids(folder, letter):
    """Chapter, section and requirement IDs that the bundled files hold."""
    ids = set()
    for path in sorted(folder.glob(f"{letter}*.md")):
        match = re.fullmatch(rf"{letter}(\d+)\.(\d+)", path.stem)
        if not match:
            continue
        ids |= {match[1], f"{match[1]}.{match[2]}"}
        ids |= set(re.findall(r"^\|\s*\**(\d+\.\d+\.\d+)\**\s*\|", path.read_text("utf-8"), re.M))
    return ids


def missing_ids(repo, ids, patterns, label):
    for path in repo.cited_docs():
        for pattern in patterns:
            for number, match in repo.matches(path, pattern):
                if match[1] not in ids:
                    yield path, number, f"{match[0]} is not in the bundled {label} data"


@rule("R6")
def asvs_citations(repo):
    data = repo.root / CODE_PLUGIN / "data" / "asvs"
    if not data.is_dir():
        yield f"{CODE_PLUGIN}/data/asvs", 1, "ASVS data folder is missing"
        return
    chapters = {}
    for path in sorted(data.glob("V*.md")):
        for number, title in re.findall(r"^# V(\d+) (.+?)\s*$", path.read_text("utf-8"), re.M):
            chapters[number] = title
    readme = f"{CODE_PLUGIN}/data/asvs/README.md"
    listed = {}
    for number, match in repo.matches(readme, re.compile(r"^\|\s*V(\d+)\s*\|\s*([^|]+?)\s*\|")):
        listed[match[1]] = match[2]
        if chapters.get(match[1]) != match[2]:
            yield (readme, number, f"V{match[1]} is named {match[2]!r}; the data heading is "
                   f"{chapters.get(match[1])!r}")
    for number in sorted(set(chapters) - set(listed), key=int):
        yield readme, 1, f"chapter index has no row for V{number}"
    patterns = [
        re.compile(r"(?<![\w.])V(\d{1,2}\.\d{1,2}(?:\.\d{1,3})?)(?!\w|\.\d)"),
        re.compile(r"\bv5\.0\.0-V?(\d{1,2}\.\d{1,2}(?:\.\d{1,3})?)(?!\w|\.\d)"),
    ]
    yield from missing_ids(repo, standard_ids(data, "V"), patterns, "ASVS")
    named = re.compile(r"(?<![\w.])(?<!MASTG )V(\d{1,2})(?: \(|: | )(?=[A-Z][a-z])")
    for path in repo.cited_docs():
        for number, match in repo.matches(path, named):
            name = chapters.get(match[1])
            after = match.string[match.end():].lower()
            if name is None or not after.startswith(name.lower()):
                yield (path, number, f"V{match[1]} is not followed by its bundled chapter name "
                       f"{name!r}")


@rule("R7")
def aisvs_citations(repo):
    copy, source = repo.root / AI_PLUGIN / "data" / "aisvs", repo.root / "data" / "aisvs"
    if not copy.is_dir():
        print(f"R7 notice: {AI_PLUGIN}/data/aisvs is absent; AISVS checks skipped",
              file=sys.stderr)
        return

    def tree(folder):
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in refs.walk_files(folder)}

    mine, theirs = tree(copy), tree(source)
    for name in sorted(set(mine) | set(theirs)):
        if mine.get(name) != theirs.get(name):
            yield f"{AI_PLUGIN}/data/aisvs/{name}", 1, f"differs from data/aisvs/{name}"
    patterns = [
        re.compile(r"(?<![\w.-])C(\d{1,2}\.\d{1,2}(?:\.\d{1,3})?)(?!\w|\.\d)"),
        re.compile(r"\bv1\.\d+-C?(\d{1,2}\.\d{1,2}(?:\.\d{1,3})?)(?!\w|\.\d)"),
    ]
    yield from missing_ids(repo, standard_ids(copy, "C"), patterns, "AISVS")


@rule("R8")
def ground_rules(repo):
    for _, path in repo.each("skills"):
        text = repo.read(path)
        section = re.search(r"^## Ground rules\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        if not section:
            yield path, 1, 'has no "## Ground rules" section'
            continue
        labels = WRITING_LABELS if Path(path).parent.name in WRITING_SKILLS else REVIEW_LABELS
        missing = [label for label in labels if f"**{label}**" not in section[1]]
        if missing:
            yield (path, repo.line_of(path, r"^## Ground rules"),
                   "ground rules lack the bold label(s): " + ", ".join(missing))


@rule("R9")
def templates_identical(repo):
    sets = {}
    for plugin in repo.inventory["plugins"]:
        prefix = plugin["path"] + "/templates/"
        sets[prefix] = {p[len(prefix):]: repo.read(p) for p in plugin["templates"]}
    if not sets:
        return
    first, *others = sets
    for other in others:
        for name in sorted(set(sets[first]) | set(sets[other])):
            if sets[first].get(name) != sets[other].get(name):
                yield other + name, 1, f"differs from {first}{name}"


@rule("R10")
def agent_frontmatter(repo):
    for plugin, path in repo.each("agents"):
        data = repo.frontmatter(path)
        for key in ("name", "description", "tools", "model", "skills"):
            if not data.get(key):
                yield path, 1, f"frontmatter lacks {key}"
        have = {Path(s).parent.name for s in plugin["skills"]}
        for skill in names(data.get("skills")):
            if skill.removeprefix(plugin["name"] + ":") not in have:
                yield (path, repo.line_of(path, rf"\b{re.escape(skill)}\b"),
                       f"skill {skill} is not in this plugin")
        body = repo.read(path).split("\n---\n", 1)[-1]
        dispatch = r"\b(dispatch|spawn)\w*\b[^\n]*\bagents?\b"
        if re.search(dispatch, body, re.I) and "Agent" not in names(data.get("tools")):
            yield (path, repo.line_of(path, dispatch),
                   "dispatches other agents but tools lacks Agent")


@rule("R11")
def no_stub_text(repo):
    stub = re.compile(r"\bTODO\b|\bFIXME\b|Status: Stub")
    for plugin in repo.inventory["plugins"]:
        base = repo.root / plugin["path"]
        for file in refs.walk_files(base):
            parts = file.relative_to(base).parts
            if parts[0] == "data" or file.suffix not in (".md", ".json"):
                continue
            path = file.relative_to(repo.root).as_posix()
            for number, match in repo.matches(path, stub):
                yield path, number, f"unresolved stub text: {match[0]}"


def check(root, inventory=None, only=None):
    repo = Repo(root, inventory or disk.build(root))
    found = []
    for name, function in RULES.items():
        if only and name not in only:
            continue
        found += sorted({(name, path, line, text) for path, line, text in function(repo)},
                        key=lambda f: (f[1], f[2], f[3]))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", nargs="?")
    parser.add_argument("--root", default=Path(__file__).resolve().parents[2])
    parser.add_argument("--only", help="comma-separated rule IDs")
    args = parser.parse_args()
    inventory = None
    if args.inventory:
        inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    only = set(args.only.split(",")) if args.only else None
    found = check(args.root, inventory, only)
    for name, path, line, text in found:
        print(f"{name} {path}:{line}: {text}")
    failed = sorted({f[0] for f in found}, key=lambda n: int(n[1:]))
    print(f"{len(found)} violation(s)" + (f" in {', '.join(failed)}" if failed else ""))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
