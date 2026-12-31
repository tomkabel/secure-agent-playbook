# Secure Agent Playbook

This is an independently maintained fork of [OWASP Secure Agent Playbook](https://github.com/OWASP/secure-agent-playbook). It keeps the upstream Claude Code plugins for code, infrastructure, and AI security. The fork focuses on making reviews easier to verify, with explicit scope, evidence for findings, and a record of checks that were skipped.

[Install the fork](#install-the-fork) · [Find a skill](#skills) · [Compare with upstream](https://github.com/OWASP/secure-agent-playbook/compare/main...tomkabel:main)

## What changed in this fork

Both projects ship the same two plugin names and skill catalog. The differences below describe the fork’s default branch. Tagged releases contain the changes available at the time of each release.

| Area | What the fork changes |
| --- | --- |
| Review evidence | The shared [finding template](plugins/code-security-skills/templates/finding.md) adds a `Checked against` field for controls the reviewer looked for and where it looked. Review skills ask the reviewer to try to disprove findings and list the files or checks it skipped. |
| Scope and authorization | The updated plays ask reviewers to define the scope, treat material under review as data, and get explicit authorization before testing a running system. See the [code review skill](plugins/code-security-skills/skills/code-review-security/SKILL.md) and [agent security audit](plugins/ai-security-skills/skills/agent-security-audit/SKILL.md). |
| Code and mobile reviews | The existing web, API, infrastructure, dependency, secrets, and mobile reviews have revised procedures and decision criteria. For example, the [mobile play](plugins/code-security-skills/plays/mobile-code-review.md) distinguishes native source review from checks that require a running app and limits confidence when a MASVS control lacks usable MASTG test guidance. |
| AI and agent reviews | The AISVS skill uses bundled [OWASP AISVS 1.01 requirements](plugins/ai-security-skills/data/aisvs/README.md) and records evidence and status per requirement for the selected level. The LLM, agentic AI, MCP, and multi-agent plays also have updated evidence and scope rules. |
| Checks and releases | [Conformance](.github/workflows/conformance.yml) checks plugin manifests, skill structure, standard references, and packaged ZIPs. The [release workflow](.github/workflows/release.yml) runs these checks before publishing. The [evals](evals/README.md) record skill activation and reporting on small, labelled examples. |

The repo contains Markdown procedures, bundled standards, and report templates. Claude Code supports the skills and specialist agents. Codex CLI supports marketplace installation and skill discovery. The skill links below also open the procedures for reading directly.

## Install the fork

In Claude Code:

```text
/plugin marketplace add tomkabel/secure-agent-playbook
/plugin install code-security-skills@agent-security-playbook
/plugin install ai-security-skills@agent-security-playbook
```

The fork and upstream share the marketplace name `agent-security-playbook`. If you already registered upstream or a local checkout under that name, check your source with `/plugin marketplace list`. To switch, run `/plugin marketplace remove agent-security-playbook`, then run the commands above. Removing the marketplace can uninstall its plugins. [Claude Code marketplace troubleshooting](https://code.claude.com/docs/en/plugins/troubleshooting)

For a pinned install, append `#<tag>` to `tomkabel/secure-agent-playbook` in the marketplace command and use a tag from the [fork’s releases](https://github.com/tomkabel/secure-agent-playbook/releases/latest). To try a local clone, use its path in place of the GitHub repository.

### Codex CLI

Use Codex CLI 0.179.0, the version tested by conformance. Choose a tag from the
[fork's releases](https://github.com/tomkabel/secure-agent-playbook/releases).
For example, install both plugins from `v0.2.12`:

```sh
codex plugin marketplace add https://github.com/tomkabel/secure-agent-playbook.git --ref refs/tags/v0.2.12
codex plugin add code-security-skills@agent-security-playbook
codex plugin add ai-security-skills@agent-security-playbook
codex plugin list --marketplace agent-security-playbook
```

Start Codex in the project you want to review. Open `/skills` to inspect the
skill catalog. Type `$` and select the qualified skill name from the picker,
for example `code-security-skills:code-review-security` for a static review
or `code-security-skills:security-guidance` for implementation guidance.
Name the feature or files in scope. Resolve each skill's play and references from
its installed `SKILL.md` location so the relative paths work in any project.

If the marketplace name already points at another source, inspect it with
`codex plugin marketplace list` before changing it. Keep separate Codex profiles
if you need both versions installed.

#### Scoped static review with Codex

From a trusted playbook checkout on Linux, install the Python requirements in
`scripts/requirements.txt` and run `scripts/codex_review.py` with an authorized
Codex login file or `OPENAI_API_KEY` and an explicit model. Supply a commit and
a JSON scope that lists files approved for processing by that provider, for
example `{"mobile": ["app/Main.kt"], "ai": ["config/agent.json"]}`. Use sanitized
copies for sensitive files. The other scope keys are `source`, `dependencies`,
`api`, and `architecture`.

```sh
python3 scripts/codex_review.py --target /path/to/repository --revision <commit> \
  --scope scope.json --model <model> --auth-file /path/to/codex/auth.json \
  --out review.json
```

The runner reads approved regular UTF-8 blobs already available in the local
repository. Each static review uses an isolated
Codex thread whose only tool is a bounded reader for those blobs and installed
Markdown references. Selected skills are supplied as explicit references.
The report records the resolved revision, successful read digests, model
findings tied to those reads, and coverage gaps including approved files the
model skipped. Read evidence establishes access to a file. Findings still
require independent verification.

Each review has a 90-second deadline and a limit of 12 read calls. The
100,000-token cutoff reacts to provider-reported usage. The runner creates a
new private report file.
Use `--without-ai` for a code-plugin-only review. The mobile reviewer, AI
assessor, and team lead's architecture review use a bounded read-only executor.
The code, API, and dependency roles require verified Bash support and are
disabled in this runner. When enforcement is unavailable, the report points to
the team lead's existing sequential fallback for a trusted static review session.

### Organization uploads

- **Organization settings → Skills** accepts individual skill ZIPs. Download them from the [fork’s release assets](https://github.com/tomkabel/secure-agent-playbook/releases/latest) or run [`scripts/package_skills.sh`](scripts/package_skills.sh) from a clone to build them under `dist/skills/`.
- **Organization settings → Plugins** accepts plugin ZIPs. Look for `code-security-skills.zip` and `ai-security-skills.zip` in the fork’s release assets. For a release that lists only the combined `secure-agent-playbook.zip` as a plugin archive, build the two plugin ZIPs from a current checkout with [`scripts/package_plugins.sh`](scripts/package_plugins.sh). They land in `dist/plugins/`.

Use the release assets or generated ZIPs for uploads. GitHub’s source ZIP contains the full repository and its enclosing directory.

## Skills

Open a skill below to see its scope, inputs, and procedure. In Claude Code, name a skill explicitly when you want to invoke it directly. For example, `/code-security-skills:code-review-security` starts a source review.

### Code and infrastructure · `code-security-skills`

| Skill | Use it for |
| --- | --- |
| [`code-review-security`](plugins/code-security-skills/skills/code-review-security/SKILL.md) | Reviewing a source tree or diff using OWASP Top 10 and ASVS. |
| [`sca-audit`](plugins/code-security-skills/skills/sca-audit/SKILL.md) | Checking dependencies for known vulnerabilities and assessing reachability. |
| [`secrets-scan`](plugins/code-security-skills/skills/secrets-scan/SKILL.md) | Finding hardcoded credentials and tokens. |
| [`api-security-review`](plugins/code-security-skills/skills/api-security-review/SKILL.md) | Reviewing an API against OWASP API Security Top 10 (2023). |
| [`web-security-review`](plugins/code-security-skills/skills/web-security-review/SKILL.md) | Reviewing a web application against OWASP Top 10 (2021). |
| [`mobile-code-review`](plugins/code-security-skills/skills/mobile-code-review/SKILL.md) | Reviewing native Android or iOS source against MASVS v2.1.0. |
| [`iac-security-review`](plugins/code-security-skills/skills/iac-security-review/SKILL.md) | Reviewing Terraform, Kubernetes, or CloudFormation. |
| [`securability-engineering`](plugins/code-security-skills/skills/securability-engineering/SKILL.md) | Implementing requirements with FIASSE securability checks. |
| [`securability-engineering-review`](plugins/code-security-skills/skills/securability-engineering-review/SKILL.md) | Assessing existing code against FIASSE and scoring it with SSEM. |
| [`prd-securability-enhancement`](plugins/code-security-skills/skills/prd-securability-enhancement/SKILL.md) | Adding ASVS and FIASSE requirements to a product spec. |
| [`security-guidance`](plugins/code-security-skills/skills/security-guidance/SKILL.md) | Finding the ASVS 5.0 requirements for a feature you are implementing. |

### AI and agent security · `ai-security-skills`

| Skill | Use it for |
| --- | --- |
| [`agent-security-audit`](plugins/ai-security-skills/skills/agent-security-audit/SKILL.md) | Reviewing agent permissions, tools, data flows, and trust boundaries. |
| [`llm-risk-assess`](plugins/ai-security-skills/skills/llm-risk-assess/SKILL.md) | Assessing an LLM app against OWASP Top 10 for LLM Applications (2025). |
| [`agentic-ai-risk-assess`](plugins/ai-security-skills/skills/agentic-ai-risk-assess/SKILL.md) | Assessing an agentic app against OWASP Top 10 for Agentic Applications (2026). |
| [`mcp-server-review`](plugins/ai-security-skills/skills/mcp-server-review/SKILL.md) | Reviewing MCP server code and configuration. |
| [`prompt-injection-test`](plugins/ai-security-skills/skills/prompt-injection-test/SKILL.md) | Reviewing prompt-injection exposure and documenting test coverage. |
| [`multi-agentic-threat-model`](plugins/ai-security-skills/skills/multi-agentic-threat-model/SKILL.md) | Threat modeling a multi-agent system with CSA MAESTRO. |
| [`ai-security-verification`](plugins/ai-security-skills/skills/ai-security-verification/SKILL.md) | Verifying applicable requirements at an OWASP AISVS 1.01 level. |

For a multi-domain review in Claude Code, start a session as the [security team lead](plugins/code-security-skills/agents/security-team-lead.md). The AI specialist requires the `ai-security-skills` plugin.

```sh
claude --agent code-security-skills:security-team-lead
```

## Reports and coverage

Review findings include severity, location, evidence, impact, remediation, and confidence. They cite applicable standard IDs and include an OpenCRE mapping when available. The writing and guidance skills produce implementation, requirements, or guidance. See the [sample dependency audit](examples/sca-audit-sample.md) and [mobile review fixtures](examples/README.md).

Some skills use tools such as OSV-Scanner, Gitleaks, or Semgrep, where installed and permitted. Advisory, ruleset, and OpenCRE lookups can also use the network. The plays specify when these tools apply and record coverage gaps when checks are skipped. Review findings before acting on them.

The [conformance workflow](.github/workflows/conformance.yml) verifies repository rules and package integrity. The [recorded evals](evals/README.md#limits) measure specific model and Claude Code versions on synthetic cases. Detection runs where no skill loaded describe the model. The explicit-invocation runs compare plugin versions with the skill named in the prompt. The evals leave agent orchestration, scanners, large repositories, and report quality outside their scope.

## Contributing

Use the fork’s [issue tracker](https://github.com/tomkabel/secure-agent-playbook/issues) and [pull requests](https://github.com/tomkabel/secure-agent-playbook/pulls) for changes specific to this fork. For an issue with the original distribution, use the [upstream issue tracker](https://github.com/OWASP/secure-agent-playbook/issues).

Each plugin keeps its skills, plays, agents, templates, and bundled reference data together. For file locations and the checks to run before a PR, see [CONTRIBUTING.md](CONTRIBUTING.md).

## License and attribution

The default license is [Creative Commons Attribution 4.0 International](LICENSE.md). The third-party notices list upstream licenses and identify the adapted AISVS play as CC BY-SA 4.0. [Third-Party Notices](THIRD_PARTY_NOTICES.md)
