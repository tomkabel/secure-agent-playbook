#!/usr/bin/env python3
"""Dispatch defensive static review of approved files at one Git revision."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile

import yaml

from ci.codex_executor import probe
from codex_session import (
    AppServer, PLUGINS, clean_env, cli_binary, install, installed_skill, unique_object, write_report,
)
from codex_static import configure, run_static

LEAD = "security-team-lead"
AI = "ai-security-assessor"
SURFACES = {
    "source": "code-security-reviewer", "api": "api-security-reviewer",
    "dependencies": "dependency-auditor", "mobile": "mobile-security-reviewer",
    "ai": AI, "architecture": LEAD,
}
FINDING_FIELDS = {
    "control": {"type": "string"}, "path": {"type": "string"}, "line": {"type": "integer"},
    "title": {"type": "string"}, "evidence": {"type": "string"},
    "severity": {"type": "string", "enum": ["Critical", "High", "Medium", "Low", "Informational"]},
    "impact": {"type": "string"}, "remediation": {"type": "string"},
    "checked_against": {"type": "string"}, "verification": {"type": "string"},
    "confidence": {"type": "string", "enum": ["High", "Medium", "Low"]},
}
REPORT = {
    "type": "object", "additionalProperties": False, "required": ["findings", "not_checked"],
    "properties": {
        "findings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": list(FINDING_FIELDS), "properties": FINDING_FIELDS,
        }},
        "not_checked": {"type": "array", "items": {"type": "string"}},
    },
}


def register(installed):
    roles = {}
    for plugin, root in sorted(installed.items()):
        for path in sorted((root / "agents").glob("*.md")):
            _, frontmatter, instructions = path.read_text(encoding="utf-8").split("---", 2)
            definition = yaml.safe_load(frontmatter)
            name = definition["name"]
            if (name in roles or name not in SURFACES.values()
                    or plugin != ("ai-security-skills" if name == AI else "code-security-skills")):
                raise ValueError(f"Unexpected or duplicate installed role: {name}")
            tools = definition["tools"].split(", ")
            if set(tools) - {"Read", "Grep", "Glob", "Skill", "Bash", "Agent"}:
                raise ValueError(f"Unrecognized role authority: {name}")
            skills = definition["skills"].split(", ")
            if any(not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", skill) for skill in skills):
                raise ValueError(f"Invalid skill name for {name}")
            roles[name] = {
                "plugin": plugin, "tools": tools, "instructions": instructions.strip(),
                "skills": [f"{plugin}:{s}" for s in skills],
            }
    return roles


def snapshot(target, revision, scope, env):
    if not scope or scope.keys() - SURFACES.keys():
        raise ValueError("Scope must map known surfaces to approved paths")
    files = set()
    for paths in scope.values():
        if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
            raise ValueError("Scope entries must be arrays of repository-relative paths")
        for path in paths:
            posix = PurePosixPath(path)
            if (posix.is_absolute() or not posix.parts or path != posix.as_posix()
                    or ".." in posix.parts or path.startswith("-") or "\0" in path
                    or any(part.casefold() == ".git" for part in posix.parts)):
                raise ValueError(f"Path is outside the approved source format: {path!r}")
            files.add(path)
    if len(files) > 100:
        raise ValueError("Review at most 100 approved text files per run")

    git_env = {**env, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "",
               "GIT_CEILING_DIRECTORIES": str(target.parent)}

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-replace-objects", "--no-pager", "--literal-pathspecs", "-C", target, *args],
            env=git_env, timeout=15,
        )

    sha = git("rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}").decode().strip()
    content = {}
    if files:
        entries = git("ls-tree", "-z", "--full-tree", sha, "--", *sorted(files)).split(b"\0")
        approved = {path.encode("utf-8"): path for path in files}
        for entry in filter(None, entries):
            metadata, name = entry.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            if name not in approved or kind != "blob" or mode not in ("100644", "100755"):
                continue
            path = approved[name]
            if int(git("cat-file", "-s", oid)) > 48_000:
                raise ValueError(f"Approved file exceeds the static read size limit: {path}")
            blob = git("cat-file", "blob", oid).decode("utf-8")
            if "\0" in blob:
                raise ValueError(f"Approved file is not text: {path}")
            content[path] = blob
    if content.keys() != files:
        raise ValueError(f"Missing regular approved paths at {sha}: {sorted(files - content.keys())}")
    return sha, content


def team_report(roles, scope, revision, files, run_role, *, ready):
    report = {"revision": revision, "findings": [], "not_checked": [], "reviews": []}
    indexed = {}
    for surface, name in SURFACES.items():
        role = roles.get(name)
        paths = sorted(set(scope.get(surface, [])))
        if name == AI and role is None:
            report["not_checked"].append("AI security was not assessed: install ai-security-skills.")
        elif not paths:
            report["not_checked"].append(f"{surface}: no approved files in scope.")
        elif not role or not ready or "Bash" in role["tools"]:
            reason = "required executor tool limits could not be established"
            report["not_checked"].append(f"{surface}: {name} disabled because {reason}.")
            if role and LEAD in roles:
                report["sequential_fallback"] = (
                    "Use the existing Sequential fallback in the security-team-lead instructions "
                    "from a trusted static review session with verified tool limits."
                )
        else:
            result = run_role(name, role, revision, {path: files[path] for path in paths})
            evidence = {key: value for key, value in result.items() if key != "answer"}
            report["reviews"].append({**evidence, "role": name, "paths": paths, "revision": revision})
            reads = {event["path"]: event["sha256"] for event in result.get("evidence", ())
                     if event["status"] == "read"}
            read = {path for path in paths if reads.get(path) == sha256(files[path].encode("utf-8")).hexdigest()}
            unread = sorted(set(paths) - read)
            if unread:
                report["not_checked"].append(f"{surface}: no verified source read for {json.dumps(unread)}.")
            unread_skills = sorted(set(result.get("required_skill_reads", ())) - reads.keys())
            if unread_skills:
                report["not_checked"].append(f"{surface}: selected skill files not read: {json.dumps(unread_skills)}.")
            if result["status"] != "completed":
                report["not_checked"].append(f"{surface}: {name} review incomplete.")
                continue
            try:
                body = json.loads(result["answer"], object_pairs_hook=unique_object)
                if (not isinstance(body, dict) or set(body) != set(REPORT["required"])
                        or not isinstance(body["findings"], list) or not isinstance(body["not_checked"], list)
                        or any(not isinstance(gap, str) or not gap.strip() for gap in body["not_checked"])
                        or any(not isinstance(f, dict) or set(f) != set(FINDING_FIELDS)
                               or any(not isinstance(f[field], str) or not f[field].strip()
                                      or ("enum" in schema and f[field] not in schema["enum"])
                                      for field, schema in FINDING_FIELDS.items() if field != "line")
                               for f in body["findings"])):
                    raise ValueError("invalid review fields")
            except (ValueError, KeyError, TypeError):
                report["not_checked"].append(f"{surface}: malformed structured review.")
                continue
            report["not_checked"].extend(f"{surface}: {gap}" for gap in body["not_checked"])
            line_counts = {path: files[path].count("\n") + bool(files[path] and not files[path].endswith("\n"))
                           for path in read}
            for finding in body["findings"]:
                path, line = finding["path"], finding["line"]
                if type(line) is not int or not 0 < line <= line_counts.get(path, 0):
                    report["not_checked"].append(f"{surface}: discarded finding without scoped read evidence.")
                    continue
                key = tuple(finding[field] for field in FINDING_FIELDS)
                if key not in indexed:
                    indexed[key] = {**finding, "roles": []}
                if name not in indexed[key]["roles"]:
                    indexed[key]["roles"].append(name)
    report["findings"] = list(indexed.values())
    return report


def role_references(role, root, catalog):
    skill_files = [
        installed_skill(role["plugin"], root, skill.split(":")[1], catalog) for skill in role["skills"]
    ]
    folders = [root / name for name in ("plays", "references", "templates", "data")]
    folders.extend(path.parent for path in skill_files)
    paths = {path for folder in folders for path in folder.rglob("*.md")
             if path.is_file() and path.stat().st_size <= 48_000}
    if not set(skill_files) <= paths:
        raise RuntimeError("Selected skill exceeds the static read size limit")
    files = {f"bundle/{path.relative_to(root)}": path.read_bytes().decode("utf-8") for path in sorted(paths)}
    return files, [f"bundle/{path.relative_to(root)}" for path in skill_files]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--scope", type=Path, required=True, help="JSON object of surfaces and approved source paths")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--codex", default="codex")
    parser.add_argument("--model", required=True)
    parser.add_argument("--marketplace", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--ref")
    parser.add_argument("--without-ai", action="store_true")
    credentials = parser.add_mutually_exclusive_group()
    credentials.add_argument("--auth-file", type=Path)
    credentials.add_argument("--provider-url")
    args = parser.parse_args()
    scope = json.loads(args.scope.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(scope, dict):
        parser.error("scope must be a JSON object")
    if os.path.lexists(args.out):
        parser.error("--out must name a new file")
    with tempfile.TemporaryDirectory(prefix="codex-static-review-") as tmp:
        root = Path(tmp).resolve()
        project = root / "isolated-project"
        project.mkdir()
        env = clean_env(root / "home")
        revision, files = snapshot(args.target.resolve(), args.revision, scope, env)
        binary = cli_binary(args.codex, env)
        plugins = ("code-security-skills",) if args.without_ai else PLUGINS
        installed = install(binary, env, project, args.marketplace, plugins, args.ref)
        roles = register(installed)
        command = [binary, "app-server"]
        with AppServer(command, project, env, timeout=30) as server:
            server.initialize()
            catalog = server.skills()

        def run_role(name, role, sha, selected):
            try:
                reference_files, required_skills = role_references(role, installed[role["plugin"]], catalog)
            except (OSError, ValueError, RuntimeError) as exc:
                return {"status": "incomplete", "error": str(exc)}
            if selected.keys() & reference_files.keys():
                return {"status": "incomplete", "error": "Source paths collide with bundled references"}
            prompt = (f"Role {name}, reviewed revision {sha}.\n{role['instructions']}\n"
                      f"Selected source paths: {json.dumps(sorted(selected))}. Read these first. "
                      "If they contain no applicable component, return that coverage gap immediately. "
                      f"Otherwise read the skill files {json.dumps(required_skills)} and the applicable references. "
                      "Resolve relative links from the referring bundle path. "
                      "Use only the approved read tool. Do not run scanners, commands, live tests or other agents. "
                      "Return findings only from source you read. Report insufficient evidence under not_checked.")
            result = run_static(command, project, env, args.model, provider, prompt,
                                {**reference_files, **selected}, skills=role["skills"], output_schema=REPORT)
            result["required_skill_reads"] = required_skills
            return result

        # Use a second, credential-free profile for executor checks before dispatch.
        probe_env = clean_env(root / "probe-home")
        probe_project = root / "probe-project"
        probe_project.mkdir()
        try:
            probe(binary, probe_project, probe_env)
            ready = True
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            ready = False
            print(f"Codex executor unavailable: {exc}")
        if ready and any(scope.get(surface) and role in roles and "Bash" not in roles[role]["tools"]
                         for surface, role in SURFACES.items()):
            try:
                provider = configure(env, args.provider_url, args.auth_file)
            except ValueError as exc:
                parser.error(str(exc))
        report = team_report(roles, scope, revision, files, run_role, ready=ready)
        write_report(args.out, report)


if __name__ == "__main__":
    main()
