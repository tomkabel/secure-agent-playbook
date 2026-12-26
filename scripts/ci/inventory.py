#!/usr/bin/env python3
"""List every component on disk, so later steps cannot skip a new file.

    inventory.py [--root DIR] [--write inventory.json]

Paths in the output are relative to the repository root.
"""
import argparse
import json
import os
import sys
from pathlib import Path


def markdown(folder, pattern="*.md"):
    return sorted(folder.glob(pattern))


def build(root):
    root = Path(root).resolve()

    def rel(paths):
        return [p.relative_to(root).as_posix() for p in paths]

    plugins = []
    for plugin in sorted(p for p in (root / "plugins").iterdir() if p.is_dir()):
        plugins.append({
            "name": plugin.name,
            "path": plugin.relative_to(root).as_posix(),
            "skills": rel(markdown(plugin, "skills/*/SKILL.md")),
            "plays": rel(markdown(plugin, "plays/**/*.md")),
            "agents": rel(markdown(plugin, "agents/**/*.md")),
            "references": rel(sorted(markdown(plugin, "references/**/*.md")
                                     + markdown(plugin, "skills/*/references/**/*.md"))),
            "templates": rel(markdown(plugin, "templates/**/*.md")),
        })
    manifests, symlinks = [], []
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "dist", "node_modules"))
        for name in sorted(dirs + files):
            path = Path(base, name)
            if path.is_symlink():
                symlinks.append({"path": path.relative_to(root).as_posix(),
                                 "target": os.readlink(path)})
            if Path(base).name == ".claude-plugin" and name.endswith(".json"):
                manifests.append(path.relative_to(root).as_posix())
    return {"plugins": plugins, "manifests": manifests, "symlinks": symlinks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=Path(__file__).resolve().parents[2])
    parser.add_argument("--write", help="write JSON to this file instead of stdout")
    args = parser.parse_args()
    inventory = build(args.root)
    text = json.dumps(inventory, indent=2) + "\n"
    if args.write:
        Path(args.write).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    for plugin in inventory["plugins"]:
        print(plugin["name"] + ": " + ", ".join(
            f"{len(v)} {k}" for k, v in plugin.items() if isinstance(v, list)), file=sys.stderr)


if __name__ == "__main__":
    main()
