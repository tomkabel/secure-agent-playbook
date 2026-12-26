#!/usr/bin/env python3
"""Advisory: report newer releases of the bundled standards and pinned tools.

    drift.py [--root DIR]

Writes a Markdown table to stdout. GH_TOKEN, when set, is used for the GitHub
API to raise its rate limit.
"""
import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

CODE = "plugins/code-security-skills"
WORKFLOW = ".github/workflows/conformance.yml"
# Standard: repository, files to read the bundled version from, pattern.
STANDARDS = {
    "ASVS": ("OWASP/ASVS", f"{CODE}/data/asvs/README.md", r"ASVS (\d+\.\d+(?:\.\d+)?)"),
    "MASVS": ("OWASP/masvs", f"{CODE}/data/masvs/*.md", r"MASVS v(\d+\.\d+\.\d+)"),
    "AISVS": ("OWASP/AISVS", "data/aisvs/*.md plugins/*/plays/*.md", r"AISVS v?(\d+\.\d+)"),
    "FIASSE": ("OWASP/FIASSE", f"{CODE}/data/fiasse/S*.md", r'fiasse_version: "([\d.]+)"'),
}
TOOLS = {
    "claude-code": (WORKFLOW, r"@anthropic-ai/claude-code@([\d.]+)",
                    "https://registry.npmjs.org/@anthropic-ai/claude-code/latest", "version"),
    "PyYAML": ("scripts/requirements.txt", r"PyYAML==([\d.]+)",
               "https://pypi.org/pypi/PyYAML/json", "info.version"),
    "actionlint": (WORKFLOW, r"ACTIONLINT_VERSION: ([\d.]+)",
                   "https://api.github.com/repos/rhysd/actionlint/releases/latest", "tag_name"),
    "shellcheck": (WORKFLOW, r"SHELLCHECK_VERSION: ([\d.]+)",
                   "https://api.github.com/repos/koalaman/shellcheck/releases/latest", "tag_name"),
    "skills-ref": (WORKFLOW, r"agentskills/agentskills@([0-9a-f]{40})",
                   "https://api.github.com/repos/agentskills/agentskills/commits"
                   "?path=skills-ref&per_page=1", "0.sha"),
}


def get_json(url):
    headers = {"User-Agent": "playbook-drift-check"}
    if url.startswith("https://api.github.com/") and os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GH_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as reply:
        return json.load(reply)


def bundled(root, patterns, pattern):
    for glob in patterns.split():
        for path in sorted(root.glob(glob)):
            match = re.search(pattern, path.read_text(encoding="utf-8"))
            if match:
                return match[1]
    return None


def numbers(version):
    parts = [int(n) for n in re.findall(r"\d+", version)]
    return tuple(parts + [0] * (3 - len(parts)))


def newest_tag(repo):
    """Highest version among the tags, such as v2.1.0 or v5.0.0_release."""
    tags = get_json(f"https://api.github.com/repos/{repo}/tags?per_page=100")
    names = [t["name"] for t in tags if re.fullmatch(r"v?\d+(\.\d+)+(_release)?", t["name"])]
    return max(names, key=numbers).removeprefix("v").removesuffix("_release")


def standard_row(root, name):
    repo, files, pattern = STANDARDS[name]
    have, latest = bundled(root, files, pattern), newest_tag(repo)
    newer = have is None or numbers(latest) > numbers(have)
    return name, have, latest, newer


def mastg_row(root):
    """MASTG is bundled from a commit, so ask whether the newest tag is ahead of it."""
    have = bundled(root, f"{CODE}/data/mastg/*.md", r"upstream_tag: ['\"]?([0-9a-f]{7,40}|v[\d.]+)")
    latest = newest_tag("OWASP/mastg")
    state = get_json(f"https://api.github.com/repos/OWASP/mastg/compare/{have}...v{latest}")
    return "MASTG", have, latest, state["status"] in ("ahead", "diverged")


def tool_row(root, name):
    file, pattern, url, field = TOOLS[name]
    have, value = bundled(root, file, pattern), get_json(url)
    for key in field.split("."):
        value = value[int(key)] if key.isdigit() else value[key]
    latest = value.removeprefix("v")
    return name, have, latest, latest != have


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=Path(__file__).resolve().parents[2])
    root = Path(parser.parse_args().root).resolve()
    checks = [(n, lambda n=n: standard_row(root, n)) for n in STANDARDS]
    checks.append(("MASTG", lambda: mastg_row(root)))
    checks += [(n, lambda n=n: tool_row(root, n)) for n in TOOLS]
    print("## Drift\n\n| Item | Pinned | Latest | Update available |\n| --- | --- | --- | --- |")
    for name, check in checks:
        try:
            _, have, latest, newer = check()
            print(f"| {name} | {have} | {latest} | {'yes' if newer else 'no'} |", flush=True)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            print(f"| {name} | | | check failed: {error} |", flush=True)


if __name__ == "__main__":
    main()
