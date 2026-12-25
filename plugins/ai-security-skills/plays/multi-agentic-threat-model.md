# Play: Multi-Agentic System Threat Modeling

Produce a threat model of a system of cooperating agents in which every entry is tied to an artifact, rated from recorded facts and given a mitigation. Layers and layer threat names follow the Cloud Security Alliance (CSA) MAESTRO framework; rows and sections marked "added" are this playbook's additions to it.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Procedure](#procedure) · [Verification](#verification) · [Not checked](#not-checked) · [Output](#output) · [References](#references)

## Trigger conditions

Use this play when two or more agents communicate, delegate work, or share memory or tools: supervisor and worker, hierarchical or peer-to-peer designs, built on a framework or on custom orchestration. Run it at design review, before deployment, and when an agent, tool, credential or channel is added.

## Inputs

- Source of orchestration code, agent definitions, system prompts and tool bindings
- Tool, MCP and agent-to-agent configuration; identity and access policy
- Deployment manifests, IaC, dependency lockfiles, image names and digests
- Logging, tracing and evaluation configuration, with a sample of real logs
- Architecture documents, used where no artifact exists

Ask for what is missing. A threat seen only in a document is a `Finding`: rate it, keep the `Assumption:` prefix and give it confidence LOW.

## Procedure

### 1. Map the architecture

Fill one row per agent, tool, shared memory store and message channel. The last three columns decide most ratings.

| Component | Kind | MAESTRO layer | Acts as (principal, credential) | Reads from | Writes to | Who can write to it | Source (file:line) |
|-----------|------|---------------|---------------------------------|------------|-----------|---------------------|--------------------|
| [name] | [agent, tool, memory, channel] | [1 to 7] | [identity, secret name, scopes] | [components] | [components] | [users, agents, external parties] | [path:line] |

Draw a trust boundary wherever "who can write to it" includes a less trusted party than the reader.

### 2. Analyze each layer

For each row below, inspect the artifact and record a register entry (step 7) when the result matches. Record `No finding` with the same evidence when it does not, `N/A` when the component is absent, and `Not tested` with the reason when neither an artifact nor a document lets you judge it.

#### Layer 7: Agent Ecosystem

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Compromised Agents; Agent Impersonation; Agent Identity Attack | Code and config that accept a message or registration from an agent | The sender's identity comes from a name or field in the payload, one secret is shared by several agents, or an unvetted party can add an agent | Handler file:line, credential config |
| Agent Tool Misuse | Tool bindings per agent | An agent holds a tool or scope that its role does not call, or untrusted input can drive a tool it needs with arguments or effects beyond the task and no control outside the model | Binding list against role definition |
| Agent Goal Manipulation | Paths from user input, retrieved content and peer messages into prompts | Such text is placed in the system or instruction part, or can replace the task, and a state-changing tool is reachable afterwards | Prompt assembly file:line |
| Integration Risks | API and SDK endpoints that connect agents to other systems | An endpoint accepts calls without authentication or does not validate the arguments | Route or client definition |
| Repudiation | Action logs | A state-changing action cannot be traced to one agent, the requesting user and the arguments | Log sample, logging call file:line |
| Inaccurate Agent Capability Description | Agent cards or descriptions that the router reads | The description claims less or more than the bound tools, and routing or trust depends on it | Description next to tool list |
| Compromised Agent Registry; Malicious Agent Discovery (any registry or discovery service, internal or public) | Who can add, edit and rank entries, and what verifies them | An unvetted party can add, alter, promote or hide an entry | Registry code and access policy |
| Marketplace Manipulation; Agent Pricing Model Manipulation (marketplace only) | Rating, ranking and pricing inputs | One party can forge ratings or set the values that decide selection or charges | Marketplace code |
| Horizontal/Vertical Solution Vulnerabilities (industry or function agents only) | Domain rules the agent must enforce | A domain limit or approval exists only in the prompt | Rule source, prompt and dispatcher |

#### Layer 6: Security and Compliance

CSA calls this a vertical layer that cuts across the others, and its threats concern AI agents used as security controls. Without such an agent, mark those rows `N/A` and check the added rows.

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Evasion of Security AI Agents | What the security agent reads and what it can block | It judges text written by the party it polices, and no deterministic control backs its verdict | Guard prompt and call site |
| Compromised Security AI Agents | Its credentials, and who can change its prompt, policy or model | A monitored agent or ordinary developer path can change it, or it can disable other controls alone | Access policy, repository rules |
| Lack of Explainability in Security AI Agents | Records of its allow and deny decisions | A decision is stored without its input and the rule or reason | Log sample |
| Regulatory Non-Compliance by AI Security Agents | Data it reads and keeps, against the stated obligations | It stores or sends personal data that the obligations do not permit | Config, data flow, obligation section |
| Missing authorization at execution (added) | Tool dispatch code | A tool call runs on the model's decision alone, with no check of the requesting user's rights outside the model | Dispatcher file:line |
| Security Agent Data Poisoning (learning agents only) | Write paths into the data the security agent learns from | A monitored party can write it | Ingestion code, access rules |
| Bias in Security AI Agents (learning agents only) | Coverage and error rates per protected system or user group | Some are excluded or never evaluated | Policy scope, evaluation results |
| Model Extraction of AI Security Agents (exposed as a service only) | Who can query it and how often | Unauthenticated or unlimited queries return its verdicts | Endpoint config |

#### Layer 5: Evaluation and Observability

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Data Leakage through Observability | Trace and log configuration, real log sample, dashboard access | Prompts, tool results or credentials are stored unredacted and readable by more people than the source data | Redacted log excerpt, access config |
| Poisoning Observability Data; Compromised Observability Tools | Who can write, edit or delete logs; how the monitoring agent or plugin is installed | An agent can alter or delete its own records, or monitoring code is loaded unpinned | IAM policy, sink config, lockfile |
| Evasion of Detection | Alert rules against the tool list | A destructive or outbound action produces no event that a rule reads | Rule files, event schema |
| Manipulation of Evaluation Metrics | Who can change test sets, graders and release thresholds | The evaluated agent or its author can change them without review | Repository rules, CI config |
| Denial of Service on Evaluation Infrastructure | Behavior of releases and actions when evaluation or monitoring is unavailable or disrupted | A release or action proceeds anyway | Gate code, CI config |

#### Layer 4: Deployment and Infrastructure

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Compromised Container Images | Image references; scan result (below) | A base or agent image is referenced by mutable tag, or the scan reports a secret or a reachable vulnerability | Manifest line, scan report entry |
| Orchestration Attacks | Workload manifests and service accounts | An agent runs privileged, mounts the host or container socket, or its service account can create or exec into workloads | Manifest, role binding |
| Lateral Movement | Network policy and secrets mounted per workload | An agent can reach services or hold secrets that its role does not use | Policy and manifest |
| Infrastructure-as-Code (IaC) Manipulation | Who can change and apply IaC | Changes apply without review, or modules are unpinned | Branch rules, pipeline, module source |
| Denial of Service (DoS) Attacks; Resource Hijacking | Limits on compute, concurrency, agent steps and spend | A request can start work with no upper bound on steps, spawned agents or cost | Orchestrator config, manifest limits |
| Communication Channel Attack (CSA multi-agent pattern) | Connection and protocol config of agent-to-agent channels (HTTP, agent-to-agent, MCP) | Messages cross a network without authenticated encryption, or a weaker mode is accepted | Client and server config |

Scan each image that you are allowed to pull:

```
trivy image --scanners vuln,secret --format json --output <temp file outside the repo> <name>
```

A non-zero exit means the scan did not complete: record `Not tested` with the error. On exit 0, read `Results[].Vulnerabilities` and `Results[].Secrets`; a `Results` entry without them reports nothing for that target. Enter a vulnerability only after checking that the package is used by the running agent, and do not copy secret values into the report. This scan does not detect injected malicious code; compare the deployed digest with the build record for that.

#### Layer 3: Agent Frameworks

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Supply Chain Attacks; Compromised Framework Components | Lockfiles, plugin and tool server launch commands | A component is resolved at run time without a pinned version, or a dependency audit reports a known vulnerable or malicious package | Launch config, audit output |
| Input Validation Attacks | Code that turns model output into tool arguments | Arguments reach a shell, query, path, template or URL without schema and allow-list checks | Source file:line |
| Framework Evasion | Where framework guards, step limits and approvals are enforced | Some path calls a tool without passing them | Both call paths |
| Denial of Service on Framework APIs | Exposed framework endpoints | They accept unauthenticated or unlimited requests | Server config |
| Backdoor Attacks (suspect component only) | Installed package against the published source for that version | They differ without explanation | Hashes, diff |

#### Layer 2: Data Operations

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Data Poisoning; Compromised RAG Pipelines | Ingestion sources and write paths to indexes and memory | A less trusted party can add content that another user's or a more privileged agent reads as context | Ingestion code, index access rules |
| Data Tampering | Write rights and transport on stores and queues | An agent or network peer can change records that others trust, with no integrity check or author field | Schema, connection config |
| Data Exfiltration | Data available to each agent, outbound destinations, and recipient authorization | Sensitive data can reach a destination or recipient without authorization, even if the initial read was authorized | Source classification, caller and recipient policy, sink and egress rules |
| Context leakage between users or agents (added) | Keys used to store and fetch memory, cache and history | The key or filter omits the user or tenant, or a sub-agent receives the full parent context without need | Query code file:line |
| Denial of Service on Data Infrastructure (store shared with untrusted load only) | Query, write and connection limits | One party can exhaust the store that agents depend on | Store and client config |

#### Layer 1: Foundation Models

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Adversarial Examples (here including prompt injection, added) | Untrusted content that reaches each model, and what its output can trigger or decide | Injected text can lead to a state-changing or outbound action, or a decision others act on, with no control outside the model | Data flow, dispatcher file:line |
| Denial of Service (DoS) Attacks | Token, request and loop limits on model calls | One user or one loop can consume the shared quota or budget | Gateway or client config |
| Model Stealing | Who can call the model endpoint | A privately hosted or tuned model is callable without authentication or rate limit | Endpoint config |
| Backdoor Attacks; Data Poisoning (Training Phase) (own or hosted weights only) | Source and hash of weights; write access to training data | No recorded source and hash, or training data changes without review | Model record, access policy |
| Membership Inference Attacks (trained or tuned on private data only) | Who can query the model and what scores it returns | Untrusted callers get confidence scores or log probabilities | Endpoint config |
| Reprogramming Attacks (general model behind the system's credential only) | What tasks a caller can make the model perform | Callers can use it for unrelated tasks | Prompt assembly, gateway config |

### 3. Trace cross-layer chains

Join entries from step 2 into chains along the reads and writes of the map. A chain is an entry only if each link has its own evidence; an unproven link makes it an assumption.

| Chain | Links to verify | Threat entry if | Evidence |
|-------|-----------------|-----------------|----------|
| Supply Chain Attacks | Unpinned component → the process that loads it → its credentials | The component would run with credentials that reach other layers | Lockfile, deployment config |
| Lateral Movement | One compromised workload → reachable stores and services → what reads them | It can write what another agent later treats as trusted | Network policy, grants |
| Privilege Escalation | Low-privilege agent or user → delegation call → higher-privilege agent | The callee acts with its own rights and does not check the origin's rights | Delegation code, both identities |
| Data Leakage | Sensitive read → memory, log or message → a wider audience | Some reader of the sink may not read the source | Flow with access rules |
| Goal Misalignment Cascades | Untrusted content → one agent's output → another agent's instructions | Peer output is executed as instruction without a check against the original task | Handoff code, prompts |

### 4. Check delegation failures (added)

These five threats are this playbook's additions to MAESTRO; the CSA page does not define them.

| Threat | Inspect | Threat entry if | Evidence |
|--------|---------|-----------------|----------|
| Reasoning Collapse: an upstream error is accepted and built on | Handoff code and schema | A conclusion is acted on downstream without its source data or any validation | Handoff file:line, trace |
| Emergent Covert Coordination: agents exchange content that reviewers cannot read | Inter-agent message formats and logs | Free-form or encoded fields pass between agents and are not logged in readable form | Message schema, log sample |
| Heterogeneous Multi-Agent Exploits: agents that are safe alone are unsafe together | Combined tool sets along each delegation path | One path joins untrusted input, sensitive data and an outbound or destructive tool, and no single control covers the whole path | Path with tool list |
| Goal Drift in Delegated Chains | How the original request and its constraints travel | A later agent receives only a paraphrase, with no original request, limits or depth count | Delegation payload |
| Trust Misuse Between Legitimate Agents: a valid agent misreports | How success and confidence are accepted | An agent's claim of completion or approval triggers the next action without checking the system of record | Orchestrator file:line |

### 5. Check the architecture pattern (added)

Apply the rows for each pattern that the map shows. Hierarchical, distributed ecosystem, human in the loop and self-learning are CSA patterns; the supervisor row and all the checks are this playbook's.

| Pattern | Inspect | Threat entry if | Evidence |
|---------|---------|-----------------|----------|
| Supervisor | Supervisor inputs and rights; worker registration | Untrusted text reaches the supervisor's routing, or any process can register as a worker | Router prompt, registry code |
| Hierarchical | Rights passed down each level; stop path | A child gets the parent's full credential, or a top-level stop does not halt descendants | Spawn code |
| Distributed agent ecosystem (peer-to-peer) | Membership and voting or consensus rules | One party can create several identities, or a result is decided by unauthenticated or uncounted votes | Join and decision code |
| Human in the loop | Approval request and the call that follows it | The approver sees an agent's summary instead of the actual action and arguments, or the arguments can change after approval | Approval UI and execution code |
| Human in the loop: manipulation of human input or feedback | Who can write approvals, ratings and corrections that change later behavior | Feedback changes behavior for others without authentication, review or an audit trail | Feedback store and update code |
| Self-learning and adaptive | What the agent learns from and how an update is accepted | Untrusted interactions change its behavior or training data with no validation or rollback | Training or memory update code |

### 6. Rate each threat (added scale)

Pick the likelihood row by who can supply the triggering input before any compromise. Lower it one level for each further precondition (a required compromise, counted once; an approval or operator action; a non-default setting; a timing window), not below Low.

| Likelihood | Who can supply the input |
|------------|--------------------------|
| High | An unauthenticated or external party, including authors of web pages, mail or documents that an agent reads, or any ordinary user |
| Medium | A user with a specific role, a partner, or the publisher of a selected software component |
| Low | An operator or administrator |

Impact is the worst data or action that the evidence shows is reached. Take the highest row that applies.

| Impact | Data or action reached |
|--------|------------------------|
| High | Code execution on a host, control of the orchestrator or of credentials that reach the whole system, secrets, regulated data or many users' data, or an irreversible or money-moving action |
| Medium | Extra rights limited to one agent's tools, another single user's or internal data, a reversible state change, or an outage of the workflow |
| Low | Only the attacker's own session or non-sensitive data, or lower output quality |

| Impact \ Likelihood | High | Medium | Low |
|---------------------|------|--------|-----|
| High | CRITICAL | HIGH | MEDIUM |
| Medium | HIGH | MEDIUM | LOW |
| Low | LOW | LOW | LOW |

This matrix sets severity in this play. It weighs likelihood, so it can differ from the criteria in [templates/finding.md](../templates/finding.md); findings use the matrix result. Every assessor must record the facts behind each level: supplier, preconditions, and data or action reached. Two assessors with the same facts get the same rating; if their ratings differ, settle the facts from the artifacts.

Worked example: a mail-reading agent hands requests to a billing agent that can issue refunds without approval. Any sender can supply the text and nothing else is needed, so likelihood is High. A refund moves money, so impact is High. Rating: CRITICAL. If a person must approve each refund and sees the amount and payee, that approval is one precondition: likelihood Medium, rating HIGH.

### 7. Write the threat register

One row per threat. Use `cross` in the Layer column for rows from steps 3 to 5. Mitigations name a change to a component in the map, preferably a control outside the model (authorization at dispatch, scoped credential, authenticated channel, pinned component) over a prompt instruction.

| ID | Layer | Component | Threat | Evidence source (file:line or document section) | Likelihood facts | Impact facts | Rating | Existing control | Mitigation | Status |
|----|-------|-----------|--------|-------------------------------------------------|------------------|--------------|--------|------------------|------------|--------|
| T-01 | [1 to 7 or cross] | [name] | [name] | [source; prefix "Assumption:" if only a document] | [supplier, preconditions; level] | [data or action; level] | [rating or -] | [control or none] | [change] | [Finding, No finding, N/A, or Not tested: reason] |

## Verification

- Before reporting a row as `Finding`, reopen the cited lines and look for a control at another layer, an unreachable path or test-only code. Drop or re-rate what does not hold.
- Check that each link of a chain has evidence and that every document-only row keeps the `Assumption:` prefix and confidence LOW.
- After a mitigation, repeat the same check and record the new result. Rate residual risk from the new facts.

## Not checked

List layers, components, images and chains that were not examined, the reason for each, and the artifact that would be needed.

## Output

```markdown
## Multi-agent threat model: [system name]

### Scope and sources
[What was reviewed, versions or commits, assumptions]

### Architecture map
[Table from step 1 and trust boundaries]

### Threat register
[Table from step 7, sorted by rating]

### Cross-layer chains
[Each chain with its links and register IDs]

### Findings
[One entry per register row with status Finding, using the finding template]

### Not checked
[Item, reason, artifact needed]
```

Findings use [templates/finding.md](../templates/finding.md) and keep the register ID in the title.

## References

- [CSA: Agentic AI Threat Modeling Framework: MAESTRO](https://cloudsecurityalliance.org/blog/2025/02/06/agentic-ai-threat-modeling-framework-maestro)
- [OWASP Multi-Agentic System Threat Modeling Guide v1.0](https://genai.owasp.org/resource/multi-agentic-system-threat-modeling-guide-v1-0/)
