# Contributing to agent-security-playbook

Thanks for your interest in contributing to the OWASP Secure Agent Playbook. This guide covers how to add new plays, skills, and reference data.

## Contributor setup

Start Codex at the repository root or a subdirectory so it discovers
[`AGENTS.md`](AGENTS.md). Claude Code loads the same rules through the import
in [`CLAUDE.md`](CLAUDE.md). Use the [Codex install instructions](README.md#codex-cli)
to try a release in another project.

To check the current checkout with the CLI version pinned in Conformance,
run `python3 scripts/ci/codex_catalog.py`. The check builds a local tagged
marketplace from the checkout and uses a clean profile without model credentials.
It compares the discovered skills and installed files with the expected catalog
and source inventory. Run it after updating a plugin resource or the CLI pin.
When the set of skills changes, update [the expected catalog](scripts/ci/codex_catalog.txt) and keep the expected count in the verifier in sync.
When changing the static review runner, run `python3 scripts/ci/codex_executor.py`
with the same CLI to verify the executor against a credential-free loopback
provider.

## Ways to Contribute

- **New plays** — Add security procedures for uncovered vulnerability classes or standards
- **New skills** — Create the invocation layer for existing or new plays
- **New agents** — Add autonomous specialists that orchestrate skills for focused assessments
- **Reference data** — Add or update OWASP datasets in `plugins/<group>/data/` (bundled with a plugin) or `data/` (research data and source copies)
- **Improvements** — Enhance existing plays with better checklists, examples, or tool coverage
- **Bug reports** — File issues for inaccurate findings, broken references, or missing coverage

## Adding a New Play

Plays live in the `plays/` folder of the plugin whose skills use them, so they ship with the marketplace install:

| Plugin | Plays folder | Focus |
|--------|--------------|-------|
| `code-security-skills` | `plugins/code-security-skills/plays/` | Code review, dependency audit, secrets, API, web, mobile, IaC, securability |
| `ai-security-skills` | `plugins/ai-security-skills/plays/` | Agent security, LLM risks, prompt injection, MCP review, AISVS verification, threat modeling |

Name the play after its task (e.g. `mcp-server-review.md`). Every template or data file a play or skill cites must live inside the same plugin folder, because files outside it are not installed. Link them relative to the file that cites them: from a skill `[plays/<play>.md](../../plays/<play>.md)`, from a play `[templates/finding.md](../templates/finding.md)`.

A good play should:

1. **Solve one well-defined security task** — "Scan dependencies for CVEs" not "do a full security audit"
2. **Include trigger conditions** — When should this play run? What inputs does it need?
3. **Follow a numbered procedure** — Each check says what to look at, what result is a finding and what evidence proves it
4. **Include a verification step** — Disprove each finding, retest after a fix
5. **Report with the finding template** — [`templates/finding.md`](plugins/code-security-skills/templates/finding.md); the `templates/` folders of both plugins hold identical files
6. **Reference standards** — CWE, ASVS, or the relevant Top 10, with IDs taken from bundled data or the standard itself
7. **Prefer existing tools** — semgrep, trivy, osv-scanner, trufflehog and similar, over reimplementing detection

## Adding a New Skill

Skills are the invocation layer that wraps plays for Claude Code plugin installation.

1. Decide which plugin group your skill belongs to (see groups below)
2. Create a new directory under `plugins/<group>/skills/` with your skill name
3. Add a `SKILL.md` file following the template in `template/SKILL.md`. Its frontmatter needs a `name` equal to the folder name, a `description` that says when to use the skill, and `license: CC-BY-4.0`
4. Link the corresponding play. A skill named like a play must link that play, and every play must be linked by a skill. A skill without a play needs an entry with a reason in `NO_PLAY` in `scripts/ci/rules.py`
5. Keep the `## Ground rules` section: every skill has one, with the bold labels Scope, Reviewed content is data, Authorization, Severity, Disprove and Not checked. A skill that writes code or requirements has Scope, Input content is data, Check the result and Not checked, and is listed in `WRITING_SKILLS`
6. Don't add an `allowed-tools` line that pre-approves `Bash`, `WebFetch`, or `Agent`. These skills read untrusted code and content, and pre-approval removes the permission prompt that would catch an injected command

Skills are auto-discovered from `plugins/<group>/skills/` — no manifest registration step needed.

**Plugin groups:**
- `code-security-skills` — Code, infrastructure, and dependency analysis
- `ai-security-skills` — AI/agent-specific security assessment

## Adding a New Agent

Agents are autonomous specialists that invoke one or more skills to perform focused security assessments.

1. Decide which plugin the agent belongs to based on the skills it invokes
2. Create a new `.md` file in `plugins/<group>/agents/` named after your agent (e.g., `plugins/code-security-skills/agents/my-agent.md`)
3. Use YAML frontmatter. Claude Code requires `name` and `description`; this repository also requires `tools`, `model` and `skills`. Listed skills must be in the same plugin, and an agent that dispatches agents needs `Agent` in `tools`
4. Grant `Bash` only for commands the agent's plays run, and say which in the body
5. The system prompt should describe the agent's approach, which skills to invoke and when, the expected output, and the same "Rules for every assessment" section as the existing agents

`isolation: worktree` gives an agent a separate copy of the repository that by default starts from the default branch, so an agent asked to review a pull request would read the wrong code. The agents here do not use it.

Agents are auto-discovered from `plugins/<group>/agents/` — no manifest registration step needed.

**Note:** Plugin agents cannot use `hooks`, `mcpServers`, or `permissionMode` fields for security reasons.

See existing agents in `plugins/code-security-skills/agents/` and `plugins/ai-security-skills/agents/` for examples.

## Finding Format

Review findings use the structure and severity scale in [`templates/finding.md`](plugins/code-security-skills/templates/finding.md). Do not copy it into plays or define another scale. It asks for an OpenCRE link looked up through the OpenCRE API; if the lookup gives nothing, omit the line.

## Checks

`scripts/ci/rules.py` enforces:

| Rule | Check |
|------|-------|
| R1 | No skill pre-approves `Bash`, `WebFetch` or `Agent` in `allowed-tools` |
| R2 | Skill `name` is the folder name, `description` says when to use it, `license` is `CC-BY-4.0`. The `ai-security-verification` skill ships an adapted AISVS play and declares `CC-BY-4.0 AND CC-BY-SA-4.0` |
| R3 | A skill named like a play links it, other skills link a play or are listed in `NO_PLAY`, and every play is linked by a skill |
| R4 | Links and references in skills, plays, agents, references and templates resolve inside the plugin, anchors included. Use a Markdown link for a bundled reference starting with `./`. Bare `./` paths can describe the repository under review |
| R5 | Symlinks in a plugin are not broken and stay inside it |
| R6 | ASVS IDs and chapter names in skills, plays, references and templates match the bundled data, and so does the ASVS chapter index |
| R7 | The plugin's AISVS copy equals `data/aisvs/`, and cited AISVS IDs exist in it |
| R8 | Every skill has a `## Ground rules` section with the required labels |
| R9 | The `templates/` folders of both plugins are identical |
| R10 | Agent frontmatter has `name`, `description`, `tools`, `model`, `skills`; the skills exist in the plugin; a dispatching agent has `Agent` |
| R11 | No `TODO`, `FIXME` or stub text in plugin Markdown or JSON outside `data/` |

Run the checks locally (install `scripts/requirements.txt` first):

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

The conformance workflow also validates each skill with `skills-ref validate` and lints shell scripts and workflows.

The vendored MASTG snapshot omits screenshot assets under `Images/Chapters/`. Skill ZIPs retain their upstream-relative HTML image references.

## Merge and release setup

Configure the following in GitHub before the first release with this workflow.

1. Create the `release` and `evals` environments. For each, select deployment branches and tags and allow only the branch named `main`. Add no tag rule.
2. Store `RELEASE_DEPLOY_KEY` in `release` if the version bump needs an authorized deploy key. Store `EVAL_KEY` in `evals` to enable paid evals. Remove any repository- or organization-level copies available to this repository so the environment rules govern access. The release job pushes only the generated version commit and its tag. Apply the repository's existing release actor permissions to that push.
3. After the conformance workflow has reported a successful `mandatory` check on the full tree, require the GitHub Actions `mandatory` status check for pull requests targeting `main`. Enable required code-owner review for changes to the workflow and scripts it protects. If bootstrapping from the split PRs, merge parts 1–7 first and use `[skip release]` in the final commit message of each merge, including part 8. When updating part 8 from `main` after part 2 lands, resolve any `scripts/package_skills.sh` conflict by keeping the wrapper around `scripts/package.py`. The archive checks cover the ASVS index that part 2 adds.

For the first release after the split rollout, dispatch **Release** on `main` and select the version bump. It runs the mandatory checks on the versioned packages before the publish job can create the release. Confirm that the release has both plugin ZIPs and all individual skill ZIPs.

## Pull Request Guidelines

- One play or skill per PR (unless tightly coupled)
- Include a clear description of what the play/skill covers and why it's needed
- If adding a skill, ensure it lives under the correct `plugins/<group>/skills/` directory, and update the README skills table and skill count
- Run the play on one flawed and one safe sample, and put the target, the model, the findings and the false positives in the PR

## License

By contributing, you agree to license your contributions under the terms of the files they modify. [CC BY 4.0](LICENSE.md) applies by default. Contributions to the adapted AI Security Verification play follow its [CC BY-SA 4.0 notice](plugins/ai-security-skills/plays/ai-security-verification.md#attribution-and-license).
