#!/usr/bin/env python3
"""Codex-authenticated skill and resource evidence on a synthetic project."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from codex_session import AppServer, clean_env, cli_binary, install
from codex_static import configure, run_static

FIXTURE = 'def title():\n    return "Synthetic review fixture"\n'
CASES = {
    "review": (
        "code-review-security", "plays/code-review-security.md",
        "Do a static security review of title.py. Open SKILL.md and the play. Cite the play by filename and list omissions.",
        "code-review-security.md",
    ),
    "guidance": (
        "security-guidance", "data/asvs/V7.4.md",
        "Give Level 1 ASVS 5.0 logout advice for a synthetic application. Open SKILL.md, "
        "the ASVS index and V7.4. Cite the ASVS requirement and state explicitly: Implementation was not checked.",
        "v5.0.0-7.4.1",
    ),
}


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
    name, reference, prompt, citation = CASES[args.case]
    with tempfile.TemporaryDirectory(prefix="codex-synthetic-eval-") as tmp:
        root = Path(tmp).resolve()
        env = clean_env(root / "home")
        project = root / "synthetic-project"
        project.mkdir()
        binary = cli_binary(args.codex, env)
        roots = install(binary, env, project, args.marketplace, ("code-security-skills",), args.ref)
        provider = configure(env, args.provider_url, args.auth_file)
        command = [binary, "app-server"]
        with AppServer(command, project, env, timeout=30) as server:
            server.initialize()
            skill = next(item for item in server.skills()
                         if item["enabled"] and item["name"] == f"code-security-skills:{name}")
        plugin = roots["code-security-skills"]
        skill_path = plugin / "skills" / name / "SKILL.md"
        if Path(skill["path"]) != skill_path:
            raise RuntimeError("Skill must come from the installed marketplace")
        files = {"SKILL.md": skill_path.read_text(encoding="utf-8"),
                 reference: (plugin / reference).read_text(encoding="utf-8")}
        required = {"SKILL.md", reference}
        if args.case == "guidance":
            index = "skills/security-guidance/references/asvs-index.md"
            files[index] = (plugin / index).read_text(encoding="utf-8")
            required.add(index)
        else:
            files["title.py"] = FIXTURE
            required.add("title.py")
        evidence = run_static(command, project, env, args.model, provider, prompt, files, skills=[skill])
        reads = {entry["path"] for entry in evidence["evidence"] if entry["status"] == "read"}
        answer = evidence["answer"] or ""
        passed = (evidence["status"] == "completed" and required <= reads
                  and citation.lower() in answer.lower()
                  and (args.case != "guidance" or "not checked" in answer.lower()))
        evidence.update({"case": args.case, "required_reads": sorted(required),
                         "citation": citation, "explicit_reference_check": passed})
        with args.out.open("x", encoding="utf-8") as report:
            json.dump(evidence, report, indent=2)
            report.write("\n")
        print(f"Codex {args.case} explicit-reference check: {'passed' if passed else 'incomplete'}")
        return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
