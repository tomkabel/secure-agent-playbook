# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project purpose

**agent-security-playbook** is an open-source security playbook for AI agents: procedures ("plays") in Markdown that agents follow for security tasks such as code review and agent security audits, packaged as two Claude Code plugins. It is not a framework or a library.

The audience is security contributors, AppSec engineers and developers.

## Role and principles

Work as a security researcher and engineer.

- **Defensive only**: defense, detection and authorized testing. Never produce tools for unauthorized access.
- **Evidence-based**: cite CWE, CVE and OWASP IDs taken from bundled data or a checked source, never from memory.
- **Actionable**: a finding has severity, impact, evidence and a concrete fix. The format and the severity scale are in `plugins/<plugin>/templates/finding.md`.
- **Context**: severity depends on deployment. Ask when it is unclear.

## Layout

Each plugin under `plugins/` (`code-security-skills`, `ai-security-skills`) is installed on its own, so its agents, skills, plays, templates, data and references must not point outside its folder; root `data/` holds research data and source copies, `scripts/` holds data extraction, packaging and the conformance checks (`scripts/ci/`), `evals/` holds two small evals (skill triggering and flaw detection, see [evals/README.md](evals/README.md) for their limits), and `examples/` holds a sample report and review fixtures.

Agents orchestrate, skills are the invocation layer and plays usually hold the procedure. Conformance rule R3 lists two exceptions. The standalone `prd-securability-enhancement` skill embeds its short procedure in `SKILL.md`. The `security-guidance` skill answers directly from its index and the bundled ASVS data. Contributor rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Checks

Run before a pull request (needs `pip install -r scripts/requirements.txt`):

```bash
python3 -B scripts/ci/rules.py
python3 -B scripts/build_asvs_index.py --check
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 -B -m unittest discover -s scripts/ci -p 'test_*.py'
python3 -B -m unittest discover -s evals -p 'test_*.py'
scripts/package_plugins.sh && scripts/package_skills.sh
claude plugin validate --strict .
claude plugin validate --strict plugins/code-security-skills
claude plugin validate --strict plugins/ai-security-skills
```

## Data sources

Licenses and attribution: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). `code/` below is `plugins/code-security-skills/`, `ai/` is `plugins/ai-security-skills/`.

| Dataset | Source | Used by (skills and plays) | Lives at |
|---------|--------|---------------------------------------|----------|
| ASVS 5.0 | `eoftedal/owasp-agent-skills-project` | code-review-security, prd-securability-enhancement, securability-engineering, security-guidance, web-security-review | `code/data/asvs/` |
| FIASSE v1.0.4 | `OWASP/FIASSE` | prd-securability-enhancement, securability-engineering, securability-engineering-review | `code/data/fiasse/` |
| MASVS v2.1.0 | `OWASP/masvs` | mobile-code-review | `code/data/masvs/` |
| MASTG | `OWASP/mastg` | mobile-code-review | `code/data/mastg/` |
| Secure-code prompts | SecCodePrompts (theJonMccoy) | iac-security-review | `code/data/secure-code-prompts/` |
| AISVS 1.01 | `OWASP/AISVS` | ai-security-verification | `ai/data/aisvs/`, copy of `data/aisvs/` |
| LLM Top 10 (research, not bundled) | OWASP Top 10 for LLM Applications | none | `data/llm-top10/` |
| OpenCRE (research, not bundled) | [opencre.org](https://www.opencre.org) | none; the finding template looks IDs up through the OpenCRE API | `data/opencre/` |
