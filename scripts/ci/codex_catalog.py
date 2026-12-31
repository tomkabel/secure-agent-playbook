#!/usr/bin/env python3
"""Check the pinned Codex CLI against a credential-free tagged marketplace."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from inventory import build

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codex_session import AppServer, CODEX_VERSION, PLUGINS, clean_env, cli_binary, install


def check_catalog(root, project, binary, env, installed):
    inventory = build(root)
    expected = Path(__file__).with_suffix(".txt").read_text(encoding="utf-8").splitlines()
    indexed = {}
    for item in inventory["plugins"]:
        plugin = item["name"]
        source = root / item["path"]
        cached = installed[plugin]
        manifests = json.loads((source / ".claude-plugin/plugin.json").read_bytes())
        if cached.name != manifests["version"]:
            raise RuntimeError(f"Installed version differs for {plugin}")
        source_files = {p.relative_to(source) for p in source.rglob("*") if p.is_file()}
        cache_files = {p.relative_to(cached) for p in cached.rglob("*") if p.is_file()}
        if source_files != cache_files:
            raise RuntimeError(f"Resource inventory differs for {plugin}: {source_files ^ cache_files}")
        for path in sorted(source_files):
            if (source / path).read_bytes() != (cached / path).read_bytes():
                raise RuntimeError(f"Installed resource differs: {plugin}/{path}")
        for skill in item["skills"]:
            path = (root / skill).relative_to(source)
            indexed[f"{plugin}:{path.parent.name}"] = (plugin, cached / path)
    if len(expected) != 18 or sorted(indexed) != sorted(expected):
        raise RuntimeError("Source inventory differs from the fixed 18-skill catalog")

    with AppServer([binary, "app-server"], project, env, timeout=45) as server:
        server.initialize()
        skills = [s for s in server.skills() if s["scope"] != "system" or s.get("pluginId")]
    if sorted(s["name"] for s in skills) != sorted(expected):
        raise RuntimeError(f"Unexpected installed catalog: {[s['name'] for s in skills]}")
    for skill in skills:
        plugin, path = indexed[skill["name"]]
        if (not skill["enabled"] or Path(skill["path"]) != path
                or skill["pluginId"] != f"{plugin}@agent-security-playbook"):
            raise RuntimeError(f"Invalid installed skill entry: {skill['name']}")
    print(f"Codex {CODEX_VERSION}: all {len(skills)} playbook skills and both resource trees verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", default="codex")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    root = args.root.resolve()
    with tempfile.TemporaryDirectory(prefix="playbook-codex-") as tmp:
        scratch = Path(tmp).resolve()
        env = clean_env(scratch / "home")
        binary = cli_binary(args.codex, env)
        source = scratch / "marketplace"
        project = scratch / "unrelated-project"
        project.mkdir()
        shutil.copytree(root / ".claude-plugin", source / ".claude-plugin", symlinks=True)
        for plugin in PLUGINS:
            shutil.copytree(root / "plugins" / plugin, source / "plugins" / plugin, symlinks=True)
        if any(path.is_symlink() for path in source.rglob("*")):
            raise RuntimeError("The tagged Codex marketplace unexpectedly contains symlinks")

        git_env = {**env, "GIT_AUTHOR_NAME": "Conformance", "GIT_COMMITTER_NAME": "Conformance",
                   "GIT_AUTHOR_EMAIL": "conformance@example.invalid",
                   "GIT_COMMITTER_EMAIL": "conformance@example.invalid"}
        for command in (["init", "-q"], ["add", "."], ["commit", "-qm", "Release candidate"]):
            subprocess.run(["git", *command], cwd=source, env=git_env, check=True, timeout=45)
        versions = {
            json.loads((source / "plugins" / name / ".claude-plugin/plugin.json").read_bytes())["version"]
            for name in PLUGINS
        }
        if len(versions) != 1:
            raise RuntimeError("Release candidate plugin versions differ")
        tag = f"v{versions.pop()}"
        subprocess.run(["git", "tag", tag], cwd=source, env=git_env, check=True, timeout=15)
        # Codex accepts HTTPS Git sources, not file URLs. Git stays offline.
        url = "https://example.invalid/secure-agent-playbook.git"
        env.update({
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{source.as_uri()}.insteadOf",
            "GIT_CONFIG_VALUE_0": url, "GIT_ALLOW_PROTOCOL": "file",
        })
        installed = install(binary, env, project, url, ref=f"refs/tags/{tag}")
        check_catalog(root, project, binary, env, installed)


if __name__ == "__main__":
    main()
