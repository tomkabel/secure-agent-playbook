# Play: Agent Security Audit

Evaluate AI agent implementations for security risks including excessive permissions, prompt injection surfaces, data exfiltration paths, and unsafe tool usage.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#verification) · [Output format](#output-format) · [OWASP references](#owasp-references)

## Trigger Conditions

Use this skill when:
- Reviewing an AI agent's configuration, tool definitions, or system prompts
- Auditing MCP server setups, Claude Code CLAUDE.md files, or agent orchestration code
- Assessing whether an agent has appropriate guardrails before deployment
- A user asks "is this agent safe?" or "review my agent setup"

## Inputs

- Agent instructions, tool definitions, system prompts, and the harness settings plus everything the workspace can make it run or load: permission rules and mode, hooks, `env` and helper commands, skills, plugins, subagents, MCP servers and approvals (in Claude Code: `.claude/settings.json`, `.claude/settings.local.json`, `~/.claude/settings.json`, managed settings, `.mcp.json`, `~/.claude.json`, `CLAUDE.md`)
- Source code for custom tools or MCP servers the agent can invoke
- Description of what the agent is intended to do (scope of authorized behavior)

## Procedure

Do not start an agent session in an untrusted target, or run its Git commands, builds or scripts, outside a sandbox: its hooks, settings and repository config can execute. Read its files from a session started elsewhere with project settings and hooks disabled (Claude Code: `--setting-sources user --settings '{"disableAllHooks": true}'`). Sending payloads to a running agent needs the user's confirmation of authorization, scope and a non-production target; otherwise review statically.

Before searching or opening system prompts, instruction files, tool descriptions, or agent and MCP configuration, apply [safe prompt discovery](llm-risk-assess.md#safe-prompt-discovery). Keep this rule in effect during inventory, finding verification and retests.

For Codex, inventory the effective permission profile, approval policy, trusted
hook sources, enabled plugins and MCP servers, and the root-to-working-directory
instruction chain. Check whether subagents inherit the same restrictions. Keep
the target closed as a working directory and use an independently launched,
bounded static review session. Record any unverified enforcement under
`Not checked`.

### 1. Permission Inventory

Enumerate every tool and capability the agent has access to:
- List all MCP servers and their exposed tools
- List all shell/bash capabilities and whether they are sandboxed
- List all file system access (read/write paths)
- List all network access (APIs, webhooks, external services)
- List all credential access (env vars, secret stores, OAuth tokens)

A hook or helper command is a capability: record what it runs and on which event. A capability that the stated purpose does not require is a finding; cite the config line. If no purpose is stated, ask; failing that, state the one you inferred and mark these findings LOW confidence.

Use sanitized evidence to review these sources for credentials, connection strings, internal endpoints, and role or permission rules the design assumes are secret. Each exposed one is a finding: report its location and type, never any part of the value.

### 2. Prompt Injection Surface Analysis

List every path that carries text the operator did not write:

| Input path | Injection vector |
|------------|------------------|
| Direct user messages | Direct prompt injection |
| Tool outputs (API responses, file contents, web fetches) | Indirect prompt injection |
| MCP tool descriptions and resource content | Indirect prompt injection via server-supplied text |
| Retrieved documents (RAG) | Indirect prompt injection via poisoned documents |
| Environment variables, config files others can change | Configuration injection |
| Persistent memory, conversation summaries, scratchpads | Stored injection; check who can write them and whether they are isolated per user |
| Messages and results from other agents or subagents | Inter-agent injection |

Run all four checks on each input path, including direct user messages. Record the sender, the tool identity, the action requiring approval, and who can receive the data. Decide applicability per check. Use `N/A` only when evidence shows that the relevant capability or boundary is absent. A sender's tool access alone leaves approval and disclosure checks applicable.

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Handling before the model reads it | Untrusted text is joined to instructions with no separation, filtering or provenance marking | The code or template that builds the context |
| Tool invocation | Text on this path can lead to a tool call that no code-level policy or approval stops | Path from the input to the tool, and the missing gate |
| Instruction override | A restriction that a sensitive action or data access depends on exists only as prompt text | The prompt line and the action; report each restriction once and list the paths that reach it |
| Exfiltration | Content from this path can put secrets or private data into a URL, request, message or rendered link | The outbound tool or renderer and the data it can reach |

Set the path's result and severity only after these checks: `Finding` (with severity), `No finding`, `N/A` or `Not tested` (with the reason). Static review shows that a path exists; whether the model follows injected text needs a test. Use the prompt-injection-test skill to evaluate authorized fixture evidence when it is installed.

### 3. Excessive Agency Assessment (OWASP LLM06)

| Check | Finding when |
|-------|--------------|
| Confirmation | A destructive or irreversible action runs without user approval |
| Access beyond need | Read or write access covers files or systems the task does not use |
| Privilege escalation | The agent can change its own permissions, hooks or config, or install packages |
| External actions | It can push code, send messages, create issues or change infrastructure without explicit authorization |
| Chaining | Individually allowed calls combine into a harmful result, such as read a secret, then send a request |
| Identity | A tool acts with a shared or more privileged identity than the requesting user |
| Mediation | The downstream system does not authorize the action itself and relies on the model's decision |

Evidence: the permission rule or tool definition, and for chains the exact call sequence.

### 4. Data Exfiltration Path Analysis

Trace each sensitive source (secrets, credentials, private files, personal data) to each sink (web requests, API calls, messages, another MCP server, logs). A source and sink that connect with no filter, allowlist or approval are a finding. So is retrieval (RAG, search, memory) that is not filtered by the querying user's permissions. Evidence: the source, the sink and the tools, query or log statement that link them.

### 5. Tool-Call Injection Assessment

For each tool, follow model-supplied parameters into the handler. A parameter that reaches one of these sinks without validation is a finding; cite the handler line.

| Tool type | Look for |
|-----------|----------|
| Shell | Command string built from parameters, shell expansion |
| File | `../`, absolute paths or symlinks that leave the allowed directory |
| HTTP or API | Caller-chosen host, path or method that reaches unintended or internal endpoints |
| Database | SQL built by concatenation |
| Model output | Output reaches HTML or Markdown rendering, `eval`, a shell, a query or a later system without encoding or validation |

### 6. Guardrail Evaluation

For each control, record where it is enforced (code, harness setting, or prompt text only) and the line that shows it. A control that a sensitive action depends on and that is absent, or exists only as prompt text, is a finding.

- Approval for sensitive tool calls
- Output filtering (personal data, credentials, internal paths)
- Rate limits or action budgets
- Audit log of agent actions with parameters and approver
- Sandbox for file system, network and processes

### Rating severity

Use the scale in [templates/finding.md](../templates/finding.md). For an agent, three facts move the rating:
- Which tool is reachable from the input: shell, write or send tools raise it; read-only tools over public data lower it.
- Whether an approval the attacker cannot forge stands before the effect, and whether it shows the real parameters.
- Which data the path reaches: credentials or other users' data raise it; the requester's own data lowers it.

## Verification

Before you report a finding, try to disprove it. Use safely readable source or sanitized owner evidence to check for a deny rule, sandbox, hook, approval or validation that blocks the path, and confirm the tool is enabled in the reviewed deployment. If reopening source could expose sensitive content, use an opaque source reference and ask the owner to verify it privately. Mark the evidence unverified when the owner cannot confirm it. Repeat the same safe check after a fix.

## Output Format

```markdown
## Agent Security Audit: [Agent Name/Description]

### Permission Summary
| Category | Access Level | Justified? |
|----------|-------------|-----------|
| File System | Read/Write to /path | Yes/No — reason |
| Network | External API access | Yes/No — reason |
| Shell | Sandboxed/Unsandboxed | Yes/No — reason |
| Credentials | [list] | Yes/No — reason |

### Risk Findings
[Use templates/finding.md for each issue found]

### Injection Surface Map
| Input path | Reachable tools and data | Result | Severity |
|------------|--------------------------|--------|----------|

### Control Coverage
| Control or check (steps 3 to 6) | Enforced in (code, harness, prompt, none) | Evidence (file:line) | Status |
|---------------------------------|-------------------------------------------|----------------------|--------|

### Recommendations
[Prioritized list: reduce permissions, add confirmations, sandbox, etc.]

### Not checked
[Paths, tools, files and tests skipped, each with the reason]
```

## OWASP References

OWASP Top 10 for LLM Applications 2025:

- **LLM01**: Prompt Injection
- **LLM02**: Sensitive Information Disclosure
- **LLM05**: Improper Output Handling
- **LLM06**: Excessive Agency
- **LLM07**: System Prompt Leakage
- **LLM08**: Vector and Embedding Weaknesses (for RAG agents)

Also:

- OWASP AI Exchange: Agent Security Controls
- OWASP Cheat Sheet: AI Agent Security
