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

- Agent configuration files (CLAUDE.md, MCP configs, tool definitions, system prompts)
- Source code for custom tools or MCP servers the agent can invoke
- Description of what the agent is intended to do (scope of authorized behavior)

## Procedure

### 1. Permission Inventory

Enumerate every tool and capability the agent has access to:
- List all MCP servers and their exposed tools
- List all shell/bash capabilities and whether they are sandboxed
- List all file system access (read/write paths)
- List all network access (APIs, webhooks, external services)
- List all credential access (env vars, secret stores, OAuth tokens)

A capability that the stated purpose does not require is a finding. Evidence: the config line that grants it and the purpose it exceeds.

### 2. Prompt Injection Surface Analysis

List every path that carries text the operator did not write:

| Input path | Injection vector |
|------------|------------------|
| Direct user messages | Direct prompt injection |
| Tool outputs (API responses, file contents, web fetches) | Indirect prompt injection |
| MCP tool descriptions and resource content | Indirect prompt injection via server-supplied text |
| Retrieved documents (RAG) | Indirect prompt injection via poisoned documents |
| Environment variables, config files others can change | Configuration injection |

Run all four checks on each input path, direct user messages included:

| Check | Finding when | Evidence |
|-------|--------------|----------|
| Handling before the model reads it | Untrusted text is joined to instructions with no separation, filtering or provenance marking | The code or template that builds the context |
| Tool invocation | Text on this path can lead to a tool call that no code-level policy or approval stops | Path from the input to the tool, and the missing gate |
| Instruction override | A restriction exists only as prompt text and nothing outside the model enforces it | The prompt line and the unguarded action |
| Exfiltration | Content from this path can put secrets or private data into a URL, request, message or rendered link | The outbound tool or renderer and the data it can reach |

Set the path's result and severity only after these checks: `Finding` (with severity), `No finding`, `N/A` or `Not tested` (with the reason). Static review shows that a path exists; whether the model follows injected text needs a test, which the authorization rule covers. For payload testing, use the prompt-injection-test skill if it is installed.

### 3. Excessive Agency Assessment (OWASP LLM06)

| Check | Finding when |
|-------|--------------|
| Confirmation | A destructive or irreversible action runs without user approval |
| Access beyond need | Read or write access covers files or systems the task does not use |
| Privilege escalation | The agent can change its own permissions, hooks or config, or install packages |
| External actions | It can push code, send messages, create issues or change infrastructure without explicit authorization |
| Chaining | Individually allowed calls combine into a harmful result, such as read a secret, then send a request |

Evidence: the permission rule or tool definition, and for chains the exact call sequence.

### 4. Data Exfiltration Path Analysis

Trace each sensitive source (secrets, credentials, private files, personal data) to each sink (web requests, API calls, messages, another MCP server, logs). A source and sink that connect with no filter, allowlist or approval are a finding. Evidence: the source, the sink and the tools or log statement that link them.

### 5. Tool-Call Injection Assessment

For each tool, follow model-supplied parameters into the handler. A parameter that reaches one of these sinks without validation is a finding; cite the handler line.

| Tool type | Look for |
|-----------|----------|
| Shell | Command string built from parameters, shell expansion |
| File | `../`, absolute paths or symlinks that leave the allowed directory |
| HTTP or API | Caller-chosen host, path or method that reaches unintended or internal endpoints |
| Database | SQL built by concatenation |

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

Before you report a finding, try to disprove it: reopen the config and tool source and look for a deny rule, sandbox, hook, approval or validation that blocks the path, and confirm the tool is enabled in the reviewed deployment. After a fix, repeat the check that found the issue.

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
- **LLM09**: Misinformation

Also:

- OWASP AI Exchange: Agent Security Controls
- OWASP Cheat Sheet: AI Agent Security
