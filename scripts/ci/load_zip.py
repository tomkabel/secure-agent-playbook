#!/usr/bin/env python3
"""Check that the built archives hold what is on disk.

    load_zip.py inventory.json [--root DIR]

Run package_plugins.sh and package_skills.sh first. Each plugin zip is loaded
with `claude --plugin-dir <zip>` and must expose exactly the skills and agents
of its source folder. Claude Code prints that list in the `init` event before
it needs credentials, so no API key is used: the process gets an empty HOME,
no key and an unreachable API address, and is killed after `init`.

Each freshly built skill zip must hold SKILL.md, the license and an intact inline
path index, have links that resolve and stay within the upload limit.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package  # noqa: E402


def init_event(zip_path, timeout=90):
    with tempfile.TemporaryDirectory() as home:
        env = {"PATH": os.environ["PATH"], "HOME": home,
               "ANTHROPIC_BASE_URL": "http://127.0.0.1:9"}
        process = subprocess.Popen(
            ["claude", "-p", "list", "--output-format", "stream-json", "--verbose",
             "--plugin-dir", str(zip_path)],
            cwd=home, env=env, text=True, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

        def stop():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

        timer = threading.Timer(timeout, stop)
        timer.start()
        try:
            for line in process.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if event.get("type") == "system" and event.get("subtype") == "init":
                    return event
            return None
        finally:
            timer.cancel()
            stop()
            process.wait()
            process.stdout.close()


def expected(root, plugin):
    """Component names as Claude Code reports them: <plugin>:<name>."""
    name = json.loads((root / plugin["path"] / ".claude-plugin" / "plugin.json")
                      .read_text(encoding="utf-8"))["name"]
    skills = {f"{name}:{Path(s).parent.name}" for s in plugin["skills"]}
    agents = set()
    for path in plugin["agents"]:
        match = re.search(r"^name:\s*(\S+)", (root / path).read_text(encoding="utf-8"), re.M)
        agents.add(f"{name}:{match[1] if match else Path(path).stem}")
    return name, skills, agents


def plugin_errors(root, plugin):
    zip_path = root / "dist" / "plugins" / f"{Path(plugin['path']).name}.zip"
    if not zip_path.is_file():
        return [f"{zip_path} is missing"]
    name, skills, agents = expected(root, plugin)
    event = init_event(zip_path)
    if event is None:
        return [f"{zip_path.name}: claude printed no init event"]
    errors = []
    if event.get("plugin_errors"):
        errors.append(f"{zip_path.name}: {event['plugin_errors']}")
    for kind, wanted in (("skills", skills), ("agents", agents)):
        loaded = {c for c in event.get(kind, []) if c.startswith(name + ":")}
        if loaded != wanted:
            errors.append(f"{zip_path.name}: {kind} not loaded {sorted(wanted - loaded)}, "
                          f"unexpected {sorted(loaded - wanted)}")
    if not errors:
        print(f"{zip_path.name}: {len(skills)} skills, {len(agents)} agents loaded")
    return errors


def skill_errors(zip_path, name):
    if not zip_path.is_file():
        return [f"{zip_path} is missing"]
    with zipfile.ZipFile(zip_path) as archive:
        entries = {item.filename: archive.read(item) for item in archive.infolist()}
        comments = {item.filename: item.comment for item in archive.infolist() if item.comment}
        intact = archive.comment == package.inline_path_index(comments)
    if not intact:
        return [f"{zip_path.name}: missing or inconsistent inline path index"]
    errors = [f"{zip_path.name}: {n} is not under {name}/"
              for n in entries if not n.startswith(name + "/")]
    prefix = name + "/"
    inner = {n.removeprefix(prefix): c for n, c in entries.items() if n.startswith(prefix)}
    errors += [f"{zip_path.name}: lacks {n}" for n in ("SKILL.md", "LICENSE.md") if n not in inner]
    if len(entries) > package.LIMIT:
        errors.append(f"{zip_path.name}: {len(entries)} files, limit {package.LIMIT}")
    try:
        recorded = {n.removeprefix(prefix): package.read_inline_paths(n, entries[n], comment)
                    for n, comment in comments.items() if n.startswith(prefix)}
        package.check_links(inner, recorded=recorded)
    except package.PackagingError as error:
        errors.append(f"{zip_path.name}: {error}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory")
    parser.add_argument("--root", default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    root = Path(args.root).resolve()
    plugins = json.loads(Path(args.inventory).read_text(encoding="utf-8"))["plugins"]
    errors, skills = [], 0
    for plugin in plugins:
        errors += plugin_errors(root, plugin)
        for path in plugin["skills"]:
            name = Path(path).parent.name
            errors += skill_errors(root / "dist" / "skills" / f"{name}.zip", name)
            skills += 1
    print(f"{skills} skill zips checked")
    for error in errors:
        print(f"ERROR: {error}")
    return 1 if errors or not plugins else 0


if __name__ == "__main__":
    sys.exit(main())
