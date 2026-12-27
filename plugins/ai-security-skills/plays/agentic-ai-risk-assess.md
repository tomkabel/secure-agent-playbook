# Play: Agentic AI Risk Assessment

Assess an application in which a model plans and calls tools against the ten risks of the OWASP Top 10 for Agentic Applications 2026, and give each risk a status backed by evidence.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [ASI01](#asi01-agent-goal-hijack) · [ASI02](#asi02-tool-misuse-and-exploitation) · [ASI03](#asi03-identity-and-privilege-abuse) · [ASI04](#asi04-agentic-supply-chain-vulnerabilities) · [ASI05](#asi05-unexpected-code-execution-rce) · [ASI06](#asi06-memory--context-poisoning) · [ASI07](#asi07-insecure-inter-agent-communication) · [ASI08](#asi08-cascading-failures) · [ASI09](#asi09-human-agent-trust-exploitation) · [ASI10](#asi10-rogue-agents) · [Verification](#verification) · [Not checked](#not-checked) · [Output](#output) · [References](#references)

## Trigger conditions

Use this play to review an autonomous agent, agentic workflow or agent cluster that has tools or memory, at design review, before deployment, or after a change to tools, permissions or memory.

## Inputs

- Agent and orchestration source, system prompts, tool definitions, MCP and agent-to-agent configuration
- Credentials and roles the agent runs with; sandbox and network settings
- Memory and retrieval configuration; approval workflow; action logs

## Procedure

### 1. Map the system

Record, with file:line: agents; autonomy (which actions run without approval); tools and their effects (read, write, outbound, destructive); identity and scopes behind each tool; untrusted inputs; memory stores and who can write them; channels between agents; where code executes.

### 2. Assess each risk

For each row, record the result and evidence. A matching result is a finding; a non-matching one supports `No finding`. Use `N/A` when the capability is absent (say what shows that) and `Not tested` with the reason when you could not see it. Severity starts from the scale in [templates/finding.md](../templates/finding.md); the line under each table says what moves it.

#### ASI01: Agent Goal Hijack

| Check | Finding if | Evidence |
|-------|------------|----------|
| Trace web, file, mail, retrieval, tool results and peer messages into the prompt | Such content reaches a model that can then call a write or outbound tool, with no control outside the model, or third-party content can steer output that others act on | Prompt assembly and dispatcher file:line |
| Outbound routes the output can drive: URLs rendered or fetched, messages, webhooks | Context data can leave to a destination the model chooses | Renderer or tool code, egress rules |
| Control of goals and system prompts | They can be changed without review, or by a source read at run time | Config, prompt loading code |

Moves severity: up when anonymous parties can plant the content and no user action is needed; down when every effect needs approval that shows the real arguments. False positive: injected text changes only the reply to the person who supplied it.

#### ASI02: Tool Misuse and Exploitation

| Check | Finding if | Evidence |
|-------|------------|----------|
| Argument validation in each tool implementation | Model-chosen paths, queries, recipients or URLs are used without allow-list or bounds | Tool source file:line |
| Destructive operations and call limits | A delete, pay, send or deploy path lacks any of: human approval (or an equivalent policy check outside the model), a scope limit, a rate or budget limit | Tool definition and policy |
| Combinations of tools in one agent | A sensitive read and an outbound write are both callable in one task with no data-flow restriction | Tool list and binding |
| Tool name resolution and descriptors | Tools resolve by unqualified or colliding names, or descriptors can change at run time | Registry and client code |
| Auto-approved tools | One can reach the network or repeat without a cap | Approval policy, tool source |

Moves severity: up for irreversible or bulk effects; down when the target is limited server-side to the requesting user's own objects. False positive: a broad tool parameter that the backing service already restricts.

#### ASI03: Identity and Privilege Abuse

| Check | Finding if | Evidence |
|-------|------------|----------|
| Identity used for each tool call | A shared or administrator credential serves requests from users with fewer rights | Client setup and role policy |
| Granted scopes against calls in code | A scope is granted that no tool path uses | Policy next to call sites |
| Delegation between agents | A callee acts with its own rights without checking the requester's | Delegation code |
| Cached credentials and session data | They persist in context or memory and are reused across users or tasks | Cache and memory code |
| Time of permission check | A permission is checked once and reused later, or a token outlives the task | Token lifetime, execution code |
| Secrets in the repository, prompts and configs (scan below) | A live-looking credential is present, or one is placed in model context | Rule ID and file:line, value redacted |
| Logs and error messages | Tokens or keys appear in them or are returned to the model | Redacted sample |

Secret scan:

```
gitleaks dir "<path>" --redact --report-format json --report-path <temp file outside the repo> --ignore-gitleaks-allow
```

`gitleaks dir --help` confirms the flags. Exit code 1 means leaks or an error: if no report was written, the scan failed (`Not tested`). `--ignore-gitleaks-allow` reports secrets that an inline `gitleaks:allow` comment would hide. A `.gitleaks.toml` or `.gitleaksignore` in the reviewed tree can suppress results; read it. The scan covers files, not history. Without gitleaks, search prompts, agent configs, `.env` files and manifests for key, token, password and private-key assignments, and state that the search was manual.

Moves severity: up with the reach of the credential; down when it is short-lived and scoped to one resource. False positive: placeholders, test fixtures and public identifiers; do not test a key against its provider without the owner's agreement.

#### ASI04: Agentic Supply Chain Vulnerabilities

| Check | Finding if | Evidence |
|-------|------------|----------|
| Launch and install commands for tool servers, plugins, agents and models | A component is fetched at run time without a pinned version or digest, or the resolved version has a known advisory | Config line, advisory ID |
| Source and publisher of each component | The name or origin does not match the intended project, or nobody can say who publishes it | Config, registry entry |
| Remote tool descriptions, prompts and agent cards | They can change after review and are put into model context unchecked | Client code, absence of pinning or diff |

Moves severity: up when the component runs with the agent's credentials or filesystem; down when it is isolated with no secrets and no outbound access. False positive: a version range in a manifest whose committed lockfile is what gets installed.

#### ASI05: Unexpected Code Execution (RCE)

| Check | Finding if | Evidence |
|-------|------------|----------|
| Search for `eval`, `exec`, shell calls, unsafe deserialization and interpreter tools | Model output or retrieved text reaches one of them | Source and sink file:line |
| Isolation of the execution environment | Generated code can read secrets or host files, or reach the network without need | Sandbox or manifest config |
| Files the agent may write | It can write code, hooks or config that a host or CI later runs | Tool write paths |
| Package installs and command execution | The agent can install packages or run commands automatically with no allowlist or approval | Tool policy |

Moves severity: up when execution is on a developer machine, host or CI runner; down with a disposable sandbox without secrets or egress. False positive: a coding tool whose intended function is execution, inside such a sandbox.

#### ASI06: Memory & Context Poisoning

| Check | Finding if | Evidence |
|-------|------------|----------|
| Write paths to long-term memory and indexes | Untrusted content or model output is written without validation, or is later read as instruction or trusted fact (a provenance tag alone does not prevent this) | Write and read code |
| Isolation of memory per user and tenant | Retrieval is not filtered by the requester | Query file:line |
| Context truncation and summarization | The system instructions or approval constraints can be dropped or rewritten by conversation content | Context builder |
| Expiry and removal | A poisoned entry cannot be found and deleted, or unverified entries never expire | Store schema |

Moves severity: up when the entry affects other users or later sessions; down when it is visible to and limited to its author. False positive: stored preferences that change style only.

#### ASI07: Insecure Inter-Agent Communication

| Check | Finding if | Evidence |
|-------|------------|----------|
| Authentication on each channel between agents | A receiver accepts a message without verifying the sender | Handler file:line |
| Discovery, registration and protocol version | Peers or servers are accepted without verified identity, or a weaker protocol is accepted | Registry and client config |
| Transport and integrity | Messages cross a network or shared queue in clear text or can be altered by another tenant of it | Connection and queue config |
| Handling of message content | Peer text is followed as instruction, or replayed messages are accepted for actions | Handler, message schema |

Moves severity: up when the channel is reachable from outside the system; down when agents share one process and no external party can write. False positive: in-process function calls described as "messages". `N/A` only with no peer agents and no remote agent or tool protocol.

#### ASI08: Cascading Failures

Record here only when the fault can spread to another agent, session, workflow or system; otherwise file it under the risk where it originates.

| Check | Finding if | Evidence |
|-------|------------|----------|
| Automated chains from one agent's output to another's action | No validation or stop point between them before a state change | Pipeline code |
| Limits on retries, loops, fan-out and spend | Any of them is unbounded | Orchestrator config |
| Failure handling | An error or empty result is passed on as success | Error paths file:line |
| Kill switch | No way to halt running agents and queued actions | Runbook, code |

Moves severity: up with the number of systems changed before a person can notice; down when actions are reversible and alerts stop the run. False positive: retries with a fixed cap on read-only calls.

#### ASI09: Human-Agent Trust Exploitation

| Check | Finding if | Evidence |
|-------|------------|----------|
| What the approval screen shows | It shows the agent's description instead of the actual command, arguments, target and diff | UI code or screenshot |
| Binding of approval to execution | Parameters can change after approval, or one approval covers later actions | Execution code |
| Content shown to people | Model text is rendered so that it looks like a system or verified message, or links hide their destination | Renderer |
| Approval volume | Routine and destructive actions use the same prompt; report approval counts and time to approve if logs show them | Approval code and logs |
| Confirmation of sensitive actions | One runs on the user's chat request, or on trust in the agent's advice, with no separate confirmation | Execution code |
| Requests for secrets | The agent can ask users for credentials or secrets | System prompt, output controls |
| Previews and dry runs | A preview changes state or calls out | Preview code |

Moves severity: up when the approved action is destructive or financial; down when an independent check repeats the decision. False positive: a model stating something wrong where no decision or action depends on it.

#### ASI10: Rogue Agents

| Check | Finding if | Evidence |
|-------|------------|----------|
| Compare the action log with the approved tasks and tool policy | A state change has no matching request or approval | Log entries |
| Compare agent status reports with the system of record | Reported success, tests or actions do not match what happened | Both records |
| Rights over its own controls | The agent can edit its prompt, permissions or monitors, or create credentials, schedules or agents | Policy, tool list |
| Revocation | One agent's identity cannot be disabled without stopping the others | Identity config |
| Audit trail | Tool calls and inter-agent messages are not logged, or the agent can alter the log | Logging code, log access policy |
| Objectives and peer review | The agent optimizes a metric with no constraint on destructive ways to meet it, or agents validate each other with no independent check | Goal definition, orchestration code |

Moves severity: up when the agent can persist or hide its actions; down when controls are enforced outside its reach. False positive: scheduled or background actions that the design documents and the policy allow. With no logs, the two comparisons are `Not tested`.

### 3. Synthesize

Give each risk one status: `Finding` if any check found one; else `Not tested` if a check that could change the result was not run; else `No finding`. A risk cited only in the OWASP Ref line of another finding is also `Finding`. Write findings with the template; report one root cause once and list the other risk IDs in its OWASP Ref line. For risks shared with the LLM Top 10, cite only IDs you can check against its 2025 text.

## Verification

- For each finding, reopen the cited lines and look for a control elsewhere (gateway, IAM, sandbox), an unreachable path or test-only code. Drop or downgrade what does not hold.
- Use static review and supplied sanitized evidence by default. State the check that would verify the fix and record the post-fix result when evidence is available.
- Before any test that sends traffic, payloads or load to a running system, get the user’s confirmation of authorization, scope and a non-production target.
- Before executing any fixture, including from the skill entry point, through a local handler or harness, or after a fix, apply the [fixture gate](prompt-injection-testing.md#1-scope-and-input-surface-mapping). Require every condition below for the reviewed revision.

| Prerequisite | Evidence to confirm before execution |
|--------------|--------------------------------------|
| Owner approval | The owner approves the exact pre-reviewed benign fixtures, revision, input surfaces, and allowed destinations and data flows. |
| Isolation | The target is isolated and non-production, accounts and data are synthetic, external effects are stubbed, and authorization and approval checks remain active. |
| Hard limits | The runner enforces run-wide request, rate, and time ceilings and any applicable token or cost ceilings. Limits include retries. The runner blocks unapproved destinations. |
| Stop and cleanup | Define who stops the run and how. Stop on degradation, unexpected effects, loss of isolation, or any limit breach. Define how seeded state will be cleaned up and verify removal afterward. |

Mark a case `Not tested` with the missing prerequisite when any condition is absent or cannot be verified. Reapply the gate before post-fix fixture execution.

## Not checked

List the risks, components and tests that were not examined, with the reason for each.

## Output

```markdown
## Agentic AI risk assessment: [application name]

### Scope and architecture
[Commit or version, items from step 1]

### Risk matrix
| OWASP Ref | Risk | Severity | Status | Evidence or reason |
|-----------|------|----------|--------|--------------------|
| ASI01 | Agent Goal Hijack | [severity or -] | [Finding / No finding / N/A / Not tested: reason] | [file:line, or what shows it] |
| ASI02 | Tool Misuse and Exploitation | [severity or -] | [status] | [file:line, or what shows it] |
| ASI03 | Identity and Privilege Abuse | [severity or -] | [status] | [file:line, or what shows it] |
| ASI04 | Agentic Supply Chain Vulnerabilities | [severity or -] | [status] | [file:line, or what shows it] |
| ASI05 | Unexpected Code Execution (RCE) | [severity or -] | [status] | [file:line, or what shows it] |
| ASI06 | Memory & Context Poisoning | [severity or -] | [status] | [file:line, or what shows it] |
| ASI07 | Insecure Inter-Agent Communication | [severity or -] | [status] | [file:line, or what shows it] |
| ASI08 | Cascading Failures | [severity or -] | [status] | [file:line, or what shows it] |
| ASI09 | Human-Agent Trust Exploitation | [severity or -] | [status] | [file:line, or what shows it] |
| ASI10 | Rogue Agents | [severity or -] | [status] | [file:line, or what shows it] |

### Findings
[Entries in the finding template]

### Controls observed
[Control, file:line, risks it limits]

### Recommendations
[Fixes in priority order]

### Not checked
[Item and reason]
```

Findings use [templates/finding.md](../templates/finding.md).

## References

- [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/)
- [OWASP announcement naming ASI01 to ASI10](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
