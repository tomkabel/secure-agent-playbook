# Secure Agent Playbook

An open-source security playbook for AI agents. Structured, OWASP-grounded procedures that enable agents to perform security engineering tasks — from code review to AI agent security audits.

## Table of Contents

- [Why Use This?](#why-use-this)
- [What This Is](#what-this-is)
- [Quick Start](#quick-start)
- [Skills Catalog](#skills-catalog)
- [Agents](#agents)
- [Example Output](#example-output)
- [Plays](#plays)
- [Architecture](#architecture)
- [OWASP Foundation](#owasp-foundation)
- [Related Projects](#related-projects)
- [Contributing](#contributing)

## Why Use This?

A play gives the agent a fixed procedure for one task: what to look at, what counts as a finding, what evidence to record and how to report it. The review skills report findings with severity, CWE, evidence, remediation and confidence. `securability-engineering`, `prd-securability-enhancement` and `security-guidance` produce code, requirements or guidance instead.

- **Fixed procedure and report format**: results still vary between runs and models, so review them before you act. [`evals/`](evals/README.md) holds two small evals (does the right skill load, are labelled flaws reported); they are not evidence of how well the plugins find flaws.
- **Evidence-based output**: the [finding template](plugins/code-security-skills/templates/finding.md) asks for a location, evidence, the controls searched for and a confidence level.
- **Cross-standard references**: the finding template asks for an OpenCRE link, looked up through the [OpenCRE](https://www.opencre.org) API by CWE, and for ASVS, MASVS or LLM Top 10 IDs where they apply.
- **18 security skills**: from dependency CVE scanning to prompt injection testing to multi-agent threat modeling.
- **Plain Markdown plays**: skills and agents are packaged for Claude Code. Another agent can read the plays from a clone; this repository does not test that.

## What This Is

This is not a framework or a library. There is no code to import.

Each **play** is a step-by-step security procedure with checks, decision criteria and an output format, written for an AI agent to execute.

## Quick Start

**With Claude Code (recommended):**

**Step 1** — Register the plugin marketplace:
```
/plugin marketplace add OWASP/secure-agent-playbook
```

**Step 2** — Install a skill set:
```
/plugin install code-security-skills@agent-security-playbook
/plugin install ai-security-skills@agent-security-playbook
```

**Step 3** — Use the skills by mentioning the task in conversation:

```
"Review this code for security issues"
"Scan my dependencies for CVEs"
"Audit this MCP server configuration"
"Test this chatbot for prompt injection"
```

Claude chooses a skill from its description and does not always load one. To make sure, call it by name, for example `/code-security-skills:sca-audit`. See [Skills Catalog](#skills-catalog) for all available skills and [Example Output](#example-output) for what the results look like.

### What these skills run

- **Local tools**, when they are installed and you allow the command: osv-scanner, npm audit, pip-audit, govulncheck, trivy, gitleaks, trufflehog, Semgrep or Opengrep, Checkov, cfn-lint, ZAP, garak and Giskard. Some plays install a tool into a virtual environment.
- **Network**: dependency scanners query advisory services and registries (OSV.dev, deps.dev, the npm registry, PyPI, vuln.go.dev, the trivy database), Semgrep registry rulesets are downloaded from semgrep.dev, and OpenCRE lookups go to opencre.org. Prompt injection probes send traffic to the system under test and, with some tools, to a model provider; the plays ask for your authorization first.
- **Untrusted repositories**: keep the default permission mode, so that each command asks for approval, or work in a sandbox.
- **Version pinning**: to stay on one release, add the marketplace with a tag from the releases page: `/plugin marketplace add OWASP/secure-agent-playbook#<tag>`.

**Organization plugin** — For Claude organization admins installing via [Organization Plugins](https://claude.ai/admin-settings/plugins):

1. Go to the [latest release](https://github.com/OWASP/secure-agent-playbook/releases/latest)
2. Download `code-security-skills.zip` and `ai-security-skills.zip` from the release assets
3. Upload each zip at **Organization settings > Plugins > Add plugin**

If the release still lists only `secure-agent-playbook.zip` as its plugin archive, build the separate archives from a current checkout with `scripts/package_plugins.sh` and upload them from `dist/plugins/`.

> **Note:** Use the release asset zips, not GitHub's "Download ZIP" button. That archive holds the whole repository inside one top-level folder, so neither plugin is at its root; `claude plugin validate` on the extracted outer folder reports that it has no manifest.

**Organization skills** — For Claude organization admins uploading individual skills at [Organization settings > Skills](https://claude.ai/admin-settings/skills):

1. Go to the [latest release](https://github.com/OWASP/secure-agent-playbook/releases/latest)
2. Download the zip for each skill you want (e.g. `web-security-review.zip`)
3. Upload it at **Organization settings > Skills > Upload a skill**

> **Note:** The skills upload rejects zips with more than 200 files, so a full plugin zip cannot be uploaded there — use the per-skill zips. To build them from a clone, run `scripts/package_skills.sh` and upload from `dist/skills/`.

**Local development** — To test from a local clone instead of GitHub:
```
/plugin marketplace add /path/to/secure-agent-playbook
/plugin install code-security-skills@agent-security-playbook
/plugin install ai-security-skills@agent-security-playbook
```

**Without Claude Code:**

Reference plays directly as procedures for any AI agent or manual use:
- Point your agent at a play: *"Follow the procedure in `plugins/ai-security-skills/plays/agent-security-audit.md`"*
- Or use the plays as checklists for manual security reviews

## Skills Catalog

### Code & Infrastructure Security (`code-security-skills`)

| Skill | What It Does | Say This | OWASP Ref |
|-------|-------------|----------|-----------|
| `code-review-security` | Security code review mapped to Top 10 + ASVS | "Review this code for security issues" | Top 10, ASVS |
| `sca-audit` | Dependency CVE scanning with reachability analysis | "Scan my dependencies for CVEs" | A06:2021 |
| `secrets-scan` | Detect hardcoded credentials and API keys | "Scan for hardcoded secrets" | CWE-798 |
| `api-security-review` | API review against OWASP API Top 10 (2023) | "Review this API for security" | API Top 10 |
| `web-security-review` | Web app review against OWASP Top 10 (2021) | "Review this web app for OWASP Top 10" | Top 10 |
| `mobile-code-review` | Native Android/iOS source review against OWASP MASVS v2.1.0 | "Review this mobile app for security" | MASVS v2.1.0 |
| `iac-security-review` | IaC security (Terraform, K8s, CloudFormation) | "Review this Terraform for security" | Top 10 A05:2021 |
| `securability-engineering` | Generate inherently securable code (FIASSE v1.0.4) | "Generate secure code for..." | FIASSE v1.0.4 |
| `securability-engineering-review` | Assess code securability (0-10 SSEM scoring) | "Assess the securability of this code" | FIASSE v1.0.4/SSEM |
| `prd-securability-enhancement` | Harden PRDs/specs with ASVS coverage and FIASSE SSEM requirements before code is written | "Harden this PRD" / "Map features to ASVS" | ASVS, FIASSE v1.0.4 |
| `security-guidance` | ASVS requirements for a security feature you are implementing | "Which requirements apply to this login form?" | ASVS 5.0 |

### AI & Agent Security (`ai-security-skills`)

| Skill | What It Does | Say This | OWASP Ref |
|-------|-------------|----------|-----------|
| `agent-security-audit` | Audit agent permissions, injection surfaces, data exfil paths | "Audit this agent's security" | LLM Top 10 |
| `llm-risk-assess` | LLM app assessment against LLM Top 10 2025 | "Assess LLM risks for this app" | LLM Top 10 |
| `agentic-ai-risk-assess` | Agentic app assessment against Top 10 Agentic 2026 | "Assess agentic AI risks" | Agentic Top 10 |
| `mcp-server-review` | MCP server security review | "Review this MCP server" | LLM Top 10 |
| `prompt-injection-test` | Prompt injection testing (Arcanum PI Taxonomy) | "Test for prompt injection" | LLM01 |
| `multi-agentic-threat-model` | CSA MAESTRO 7-layer threat modeling | "Model threats for this multi-agent system" | CSA MAESTRO |
| `ai-security-verification` | AI application verification against OWASP AISVS 1.01 (12 chapters, 213 requirements) | "Verify this AI app against AISVS" | AISVS |

## Agents

Agents are autonomous security specialists that invoke skills and produce structured reports. Each agent has a focused system prompt, scoped tool access, and preloaded skills. Use them individually or as a coordinated team.

| Agent | Focus | Skills Invoked |
|-------|-------|---------------|
| `code-security-reviewer` | Code vulnerabilities, secrets, web security | code-review-security, secrets-scan, web-security-review |
| `dependency-auditor` | Supply chain and dependency CVE risks | sca-audit |
| `api-security-reviewer` | API security against OWASP API Top 10 | api-security-review |
| `mobile-security-reviewer` | Native Android/iOS source against OWASP MASVS v2.1.0 | mobile-code-review |
| `ai-security-assessor` | Agent configs, MCP servers, LLM app risks | agent-security-audit, mcp-server-review, llm-risk-assess, prompt-injection-test |
| `security-team-lead` | Coordinates specialists, consolidates report | securability-engineering-review |

**Standalone usage** — invoke any agent directly:
```
"Use code-security-reviewer to review src/"
"Use dependency-auditor to scan this project"
```

**Team assessment**: start a session as the team lead, which dispatches the specialists as subagents and consolidates their findings:
```
claude --agent code-security-skills:security-team-lead
```
```
"Run a full security assessment of this project"
```

The team lead scopes the target, dispatches the relevant specialists (skipping those whose focus area is not present), deduplicates findings, identifies cross-domain risk chains and writes one report using `templates/report.md`, including the domains it did not assess. No experimental flag is needed. The AI security specialist needs the `ai-security-skills` plugin.

## Example Output

Running `"Review src/auth/ for security issues"` on a Node.js/Express codebase produces findings like this:

```
Security Code Review — src/auth/
Scope: Node.js/Express, server-side, processes user credentials
Findings: CRITICAL 1 | HIGH 2 | MEDIUM 1 | LOW 0
```

### [CRITICAL] SQL Injection in User Lookup

- **ID**: F-01
- **CWE**: [CWE-89](https://cwe.mitre.org/data/definitions/89.html)
- **OpenCRE**: [CRE-732-873](https://www.opencre.org/cre/732-873) — Lock/precompile queries (parameterization) to avoid injection attacks
- **OWASP Ref**: Top 10 A03:2021, ASVS v5.0.0-1.2.4
- **Location**: `src/auth/login.js:42`
- **Impact**: An unauthenticated attacker can read the users table through the `id` parameter.
- **Evidence**:
  ```js
  // src/auth/login.js:42
  const user = await db.query("SELECT * FROM users WHERE id=" + req.params.id);
  ```
- **Remediation**: Use a parameterized query:
  ```js
  const user = await db.query("SELECT * FROM users WHERE id = $1", [req.params.id]);
  ```
- **Checked against**: No validation of `req.params.id` in the route (`src/auth/login.js:30-45`) or in middleware (`src/app.js:1-60`).
- **Confidence**: HIGH

> This example is invented. Review skills report findings in this format.
> [`examples/`](examples/) holds a sample `sca-audit` report and small mobile review fixtures.

## Plays

### AI/Agent Security plays

The differentiator — security procedures purpose-built for the AI agent era. Bundled inside the `ai-security-skills` plugin.

| Play | What It Does |
|------|-------------|
| [agent-security-audit](plugins/ai-security-skills/plays/agent-security-audit.md) | Audit agent permissions, prompt injection surfaces, data exfiltration paths, guardrails |
| [agentic-ai-risk-assess](plugins/ai-security-skills/plays/agentic-ai-risk-assess.md) | Assess agentic AI applications against OWASP Top 10 for Agentic Applications 2026 |
| [ai-security-verification](plugins/ai-security-skills/plays/ai-security-verification.md) | Verify AI-driven applications against the OWASP AI Security Verification Standard (AISVS) |
| [llm-risk-assess](plugins/ai-security-skills/plays/llm-risk-assess.md) | Assess LLM applications against OWASP Top 10 for LLM Applications |
| [mcp-server-review](plugins/ai-security-skills/plays/mcp-server-review.md) | Review MCP server implementations for overpermissioning, injection, data exposure |
| [multi-agentic-threat-model](plugins/ai-security-skills/plays/multi-agentic-threat-model.md) | Threat-model multi-agent systems using the CSA MAESTRO 7-layer framework and OWASP Multi-Agentic System Guide v1.0 |
| [prompt-injection-testing](plugins/ai-security-skills/plays/prompt-injection-testing.md) | Test LLM apps with 15 attack intents, 20 techniques and 20 evasions |


### Code & Dependency Analysis plays

Immediate, practical value for any codebase. Bundled inside the `code-security-skills` plugin.

| Play | What It Does |
|------|-------------|
| [sca-audit](plugins/code-security-skills/plays/sca-audit.md) | Scan dependencies for known CVEs with reachability analysis |
| [code-review-security](plugins/code-security-skills/plays/code-review-security.md) | Systematic security code review mapped to OWASP Top 10 and ASVS |
| [secrets-scan](plugins/code-security-skills/plays/secrets-scan.md) | Detect hardcoded credentials, API keys, and tokens |
| [api-security-review](plugins/code-security-skills/plays/api-security-review.md) | Review APIs against OWASP API Security Top 10 |
| [owasp-top10-web-review](plugins/code-security-skills/plays/owasp-top10-web-review.md) | Web application review against OWASP Top 10 (2021) |
| [mobile-code-review](plugins/code-security-skills/plays/mobile-code-review.md) | Native Android/iOS source code review against OWASP MASVS v2.1.0 |
| [iac-security-review](plugins/code-security-skills/plays/iac-security-review.md) | Review Terraform, Kubernetes, CloudFormation with a scanner pass and manual checks |
| [securability-engineering-review](plugins/code-security-skills/plays/securability-engineering-review.md) | Assess code against FIASSE v1.0.4/SSEM securable attributes: Maintainability, Trustworthiness, Reliability, and Transparency |
| [securable-generation](plugins/code-security-skills/plays/securable-generation.md) | Full-loop mode of `securability-engineering`: enhance requirements, generate, review, fix, review again |

Two skills have no play: `security-guidance` and `prd-securability-enhancement` hold their procedure in `SKILL.md`.

### Planned

- **Tier 2**: Threat modeling, ASVS verification, infrastructure hardening
- **Tier 3**: WSTG testing checklist, DAST orchestration, attack surface mapping
- **Tier 5**: SAMM maturity assessment, compliance mapping, aggregate reporting

## Architecture

Three-layer design — every layer lives inside the plugin source folder so the marketplace install bundles everything the skills need:

- **`plugins/<name>/agents/`** — Autonomous security specialists with focused system prompts, co-located inside each plugin. Each agent invokes one or more skills, operates in an isolated context, and produces structured reports. Can work solo or as a coordinated team.
- **`plugins/<name>/skills/`** — `SKILL.md` files following the [Agent Skills spec](https://agentskills.io/specification), registered through `.claude-plugin/marketplace.json`. Each skill references a play in the same plugin, except `security-guidance` and `prd-securability-enhancement`.
- **`plugins/<name>/plays/`** — Reference procedures with checks, decision criteria and examples.
- **`plugins/<name>/templates/`**, **`data/`** and **`references/`** — Output templates (`finding.md`, `report.md`), bundled standard data (ASVS, FIASSE, MASVS, MASTG, AISVS, secure-code prompts) and reference files. Skills can also hold their own `references/` folder.

Agents orchestrate, skills execute, plays provide the full procedure. Contributors edit plays.

## OWASP Foundation

Each play draws on one or more of these OWASP projects and standards:

- [OWASP Top 10](https://owasp.org/www-project-top-ten/) — Web application risks
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — API-specific risks
- [OWASP Top 10 for LLM Applications](https://genai.owasp.org) — AI/LLM risks
- [OWASP Agentic Security Initiative](https://genai.owasp.org/initiatives/agentic-security-initiative/) — Autonomous-agent risks (Top 10 for Agentic Applications)
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — Security verification requirements
- [OWASP MASVS](https://mas.owasp.org/MASVS/) — Mobile Application Security Verification Standard
- [OWASP AISVS](https://github.com/OWASP/AISVS) — AI Security Verification Standard
- [OWASP WSTG](https://owasp.org/www-project-web-security-testing-guide/) — Testing methodology
- [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org) — Developer security guidance
- [OWASP FIASSE](https://owasp.org/www-project-fiasse) — Framework for Inherently Adaptive and Securable Engineering (v1.0.4)

## Related Projects

| Project | Relationship |
|---------|-------------|
| [OWASP Agent Skills Project](https://github.com/eoftedal/owasp-agent-skills-project) | Proactive ASVS 5.0 guidance for AI coding agents — helps agents **write** secure code. We use their ASVS reference data in `plugins/code-security-skills/data/asvs/`. Complementary: they guide code generation, we find vulnerabilities in existing code. |
| [Securability Engineering](https://github.com/Securability-Engineering) | GitHub organization for securable code generation with OWASP FIASSE, including a Claude Code plugin. |
| [Arcanum PI Taxonomy](https://github.com/Arcanum-Sec/arc_pi_taxonomy) | Prompt injection attack classification by Jason Haddix. Our `prompt-injection-testing` play is adapted from this taxonomy. CC BY 4.0. |
| [OpenCRE](https://www.opencre.org) | Cross-standard requirement mappings (CWE, ASVS, WSTG, NIST 800-53). The finding template asks for an OpenCRE link, looked up through its API. |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

New plays should:
- Solve one well-defined security task
- Include clear trigger conditions (when should this play run?)
- Follow a structured procedure with checkpoints
- Produce findings using the in-plugin `templates/finding.md` format (review plays)
- Reference OWASP standards where applicable
- Prefer existing tools (semgrep, trivy, osv-scanner, trufflehog) over reimplementing detection
- Live inside the appropriate plugin's `plays/` folder so they ship with the marketplace install

## License

The default license is [Creative Commons Attribution 4.0 International](LICENSE.md). The third-party notices list upstream licenses and identify the adapted AISVS play as CC BY-SA 4.0. [Third-Party Notices](THIRD_PARTY_NOTICES.md)
