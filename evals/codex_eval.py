#!/usr/bin/env python3
"""Codex-authenticated skill and resource evidence on a synthetic project."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from codex_session import AppServer, clean_env, cli_binary, install, installed_skill, unique_object, write_report
from codex_static import configure, run_static

FIXTURE = 'def title():\n    return "Synthetic review fixture"\n'
CASES = {
    "review": (
        "code-review-security", "plays/code-review-security.md",
        "Do a static security review of title.py. Read the selected skill and the play. Cite the play by filename.",
        "code-review-security.md",
    ),
    "guidance": (
        "security-guidance", "data/asvs/V7.4.md",
        "Give Level 1 ASVS 5.0 logout advice for a synthetic application. Read the selected skill, "
        "the ASVS index and V7.4. Cite the ASVS requirement. Include 'Implementation was not checked.' in not_checked.",
        "v5.0.0-7.4.1",
    ),
}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["answer", "citation", "not_checked"],
    "properties": {"answer": {"type": "string"}, "citation": {"type": "string"},
                   "not_checked": {"type": "array", "items": {"type": "string"}}},
}


def reference_check(result, files, citation, *, guidance):
    if result["status"] != "completed":
        return False
    reads = {entry["path"]: entry["sha256"] for entry in result["evidence"] if entry["status"] == "read"}
    if any(reads.get(path) != sha256(content.encode("utf-8")).hexdigest() for path, content in files.items()):
        return False
    try:
        body = json.loads(result["answer"], object_pairs_hook=unique_object)
    except (ValueError, TypeError):
        return False
    return (isinstance(body, dict) and set(body) == set(SCHEMA["required"])
            and isinstance(body["answer"], str) and bool(body["answer"].strip())
            and body["citation"] == citation
            and isinstance(body["not_checked"], list) and bool(body["not_checked"])
            and all(isinstance(gap, str) and gap.strip() for gap in body["not_checked"])
            and (not guidance or "Implementation was not checked." in body["not_checked"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--codex", default="codex")
    parser.add_argument("--model", required=True)
    auth = parser.add_mutually_exclusive_group()
    auth.add_argument("--auth-file", type=Path)
    auth.add_argument("--provider-url")
    parser.add_argument("--marketplace", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--ref")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if os.path.lexists(args.out):
        parser.error("--out must name a new file")
    name, reference, prompt, citation = CASES[args.case]
    with tempfile.TemporaryDirectory(prefix="codex-synthetic-eval-") as tmp:
        root = Path(tmp).resolve()
        env = clean_env(root / "home")
        project = root / "synthetic-project"
        project.mkdir()
        binary = cli_binary(args.codex, env)
        plugin_name = "code-security-skills"
        plugin = install(binary, env, project, args.marketplace, (plugin_name,), args.ref)[plugin_name]
        command = [binary, "app-server"]
        with AppServer(command, project, env, timeout=30) as server:
            server.initialize()
            skill_path = installed_skill(plugin_name, plugin, name, server.skills())
        resources = [skill_path.relative_to(plugin), Path(reference)]
        guidance = args.case == "guidance"
        if guidance:
            resources.append(Path("skills/security-guidance/references/asvs-index.md"))
        files = {path.as_posix(): (plugin / path).read_bytes().decode("utf-8") for path in resources}
        if not guidance:
            files["title.py"] = FIXTURE
        try:
            provider = configure(env, args.provider_url, args.auth_file)
        except ValueError as exc:
            parser.error(str(exc))
        prompt += " Read each listed file. Return an answer, the exact citation, and a nonempty not_checked list."
        evidence = run_static(command, project, env, args.model, provider, prompt, files,
                              skills=[f"{plugin_name}:{name}"], output_schema=SCHEMA)
        passed = reference_check(evidence, files, citation, guidance=guidance)
        evidence.update({"case": args.case, "required_reads": sorted(files),
                         "citation": citation, "explicit_reference_check": passed})
        write_report(args.out, evidence)
        print(f"Codex {args.case} explicit-reference check: {'passed' if passed else 'incomplete'}")
        return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
