# Play: AI Security Verification (AISVS)

Verify an AI application, model pipeline or agent system against the requirements of the OWASP AI Security Verification Standard (AISVS) 1.01, at a chosen level, and record a status with evidence for each requirement in scope.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Phase 1: scope](#phase-1-scope) · [Status rules](#status-rules) · [Phase 2: chapter checks](#phase-2-chapter-checks) · [Tools](#tools) · [Outside AISVS](#outside-aisvs) · [Verification step](#verification-step) · [Output](#output) · [References](#references)

## Trigger conditions

Use this play when the user asks for an AISVS verification or an AI security requirements check: before a release or audit of an AI feature, or when a customer or assessor asks which AISVS requirements a system meets.

The result is not a certification and not a statement of compliance. It records what the available evidence showed on the date of the check.

## Inputs

- Target level: 1, 2 or 3. Level L puts every requirement of level L or lower in scope. AISVS suggests 1 as the baseline for any AI application, 2 for sensitive business or regulated data or adversarial settings, 3 for high assurance (life safety, critical infrastructure, highly sensitive personal data). Propose one if the user has none.
- System type: hosted model API, self-hosted model, fine-tuned or trained model, RAG, agent, MCP client or server, edge deployment.
- Artifacts: architecture description, application code, infrastructure and runtime configuration, model registry and model cards, AI BOM, dataset records, evaluation results, sample logs and alert rules.

AISVS covers only what is specific to AI. It assumes the application is also verified against ASVS at the same level; say in the report whether that was done.

## Phase 1: scope

1. Name the system, commit, environment and target level.
2. List the components that exist, with the file or document that shows each one.
3. Mark requirements `N/A` when the governed component or activity is absent, or the provider exclusion below applies. Record the reason.

| If the system has no | Usually `N/A` | Check before excluding |
|---|---|---|
| Applicable training or fine-tuning | Only requirements for an absent training or fine-tuning activity | Check both the organization and in-scope providers. A hosted model can have training data even if the organization never trains it. Check feedback loops, embedding model tuning and adapters. C1.3.3 applies to any model used in a security decision |
| Self-operated model or accelerators | Nothing for this reason alone | Apply the provider rule to C4.1 and C4.2; `N/A` needs the user to rule them out of scope, or no accelerator in use anywhere (C4.2). C3.2.3, C6.2 and C11 stay in scope |
| Edge or on-device inference | C4.3 | Mobile and desktop apps that ship a model |
| Vector store, RAG or agent memory | The C8 requirements for the absent component, plus C7.4.1 to C7.4.3 when there is no RAG | Check vector-backed semantic caches and conversation memory. C7.4.4 applies to generated media independently of RAG |
| Agents or tool calls | C9 controls that require the absent agent or tool, and C12.4.1 and C12.4.2 if there are no autonomous or security-critical proactive actions | C9.1.2, C9.5.3, C9.6.1 and C12.4.3 can apply to a plain model call |
| MCP client or server | C10 | Coding agents and IDE integrations in the pipeline |
| Multiple tenants | C5.3 | Internal teams with separate data can be tenants. Apply C8.1.1’s within-tenant key uniqueness check whenever the deployment uses a vector store, including a single-tenant store. |

Provider rule: apply the same evidence rules to applicable controls operated by an in-scope provider. Identify the deployed model or service in the evidence. Record `Pass` when evidence shows the requirement is met, `Fail` when evidence shows it is unmet, or `Not tested` when evidence is unavailable or inconclusive. If the user explicitly excludes a provider-operated requirement from scope because it is outside the organization's control, record `N/A` with the reason and who decided.

## Status rules

Give every requirement in scope exactly one status. These are AISVS verification results. The requirement table uses `Pass` and `Fail`; the Coverage table of the report template uses `Finding` and `No finding`.

| Status | When | Evidence to record |
|---|---|---|
| `Pass` | The control covers every path the requirement names | file:line of the enforcement point, deployed configuration, or test or log output with date and model version |
| `Fail` | The control is absent, bypassable, or covers only some paths | The unprotected path (file:line or configuration), or the search that found no control |
| `N/A` | The governed component or activity is absent, or the user explicitly excluded the provider-operated requirement from scope | The reason and what shows it |
| `Not tested` | The evidence was not provided or could not be reached, or the check needs an unauthorized active test | What is missing and who can supply it |

A comment, a policy statement or a verbal "yes" is not enough for `Pass`.

Missing documents: if the requirement asks for the artifact itself (inventory, registry, AI BOM, test suite, classification) and you searched every place it would be kept, or the owner says none exists, record `Fail`. If you were not given access or do not know where it would be kept, record `Not tested`. A document that only describes a control never replaces evidence that the control runs.

## Phase 2: chapter checks

The tables say where to look; they are not the requirement text. Before giving any status, read the section file `../data/aisvs/C<x>.<y>.md`, apply its exact wording, and cite the requirement as `v1.01-Cx.y.z`. `../data/aisvs/README.md` lists all sections with counts per level. L1, L2 and L3 after the IDs give their level. C10.2.6 was removed from the standard and has no status.

### C1 Training Data Integrity & Traceability

Sections: `../data/aisvs/C1.1.md`, `../data/aisvs/C1.2.md`, `../data/aisvs/C1.3.md`.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C1.1.1 L1 | Training schema, pipeline and model purpose | The training data includes a feature, attribute or field unnecessary for the stated model purpose. |
| C1.1.2 L2 | Inventory, loaders and source records | The inventory is out of date, omits a training-data source, or lacks its origin, responsible party, license, collection method, intended use constraints or processing history. |
| C1.1.3 L2 | Storage and transfer controls for training data | Training-data integrity is unprotected in storage or during transfer. |
| C1.1.4 L2 | Training-data monitoring configuration and records | Integrity monitoring for unauthorized modification or corruption of training data is missing or fails to cover part of the training data. |
| C1.1.5 L3 | Dataset watermarking and validation results | Datasets lack a watermark that supports attribution of use and detection of unauthorized use. |
| C1.2.1 L1 | Labeling platform roles | Access controls fail to restrict who can create, modify or approve annotations. |
| C1.2.2 L2 | Labeling artifact protection | Labeling artifacts lack cryptographic integrity protection. |
| C1.2.3 L2 | Label processing before artifact creation | Sensitive information in labels is used in a labeling artifact before redaction, anonymization or encryption. |
| C1.3.1 L2 | Detection configuration for training and fine-tuning pipelines | A training or fine-tuning pipeline lacks detection for potential training-data poisoning or unintentional corruption. |
| C1.3.2 L2 | Auto-labeling thresholds and consistency checks | Automatically generated labels lack confidence thresholds or consistency checks for misleading or low-confidence labels. |
| C1.3.3 L2 | Model usage and bias evaluation records | A model used in a security-relevant decision has not been evaluated for bias patterns. |
| C1.3.4 L2 | Pre-training content filters and results | Training starts without detecting and removing disallowed content from the training data. |
| C1.3.5 L3 | Training defenses | There are no defenses against clean-label poisoning. |

### C2 Input Validation

Sections: `../data/aisvs/C2.1.md`, `../data/aisvs/C2.2.md`. Trace every channel that reaches the model: user text, files, retrieved text, tool results, stored memory.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C2.1.1 L1 | Preprocessing call sites | An input reaches tokenization or embedding before normalization. |
| C2.1.2 L1 | Encoding and representation checks and mitigation policy | Encoding or representation smuggling is undetected or left unmitigated. Mitigations include canonicalization, strict schema validation, policy-based rejection or explicit marking. |
| C2.1.3 L1 | Input trust boundaries, detector configuration and blocking paths | An input that could steer model behavior is treated as trusted or skips screening by an injection-detection ruleset or classifier, or the system fails to block a flagged input. |
| C2.1.4 L1 | Context-window limits and over-limit handling | Inputs can exceed the context window, or an input over the token limit is handled without rejection. |
| C2.1.5 L1 | Character allow-list and supported languages and uses | An input has no character allow-list, or the list admits characters unnecessary for the supported languages and use cases. |
| C2.1.6 L2 | Instruction hierarchy and retrieval, tool and persistent context assembly | User instructions or other untrusted inputs can override system or developer instructions, including after processing user instructions. An independent failure occurs when untrusted input gains instruction priority through retrieval, tools or persistence across conversation turns. |
| C2.1.7 L2 | Tokenizer configuration and input processing | Reserved special tokens are left unencoded as literals or can enter the model context as special tokens. |
| C2.1.8 L3 | Many-shot pattern detector and evaluation results | The system cannot detect many-shot jailbreaking patterns. |
| C2.2.1 L1 | Prompt classifier categories, settings and enforcement paths | Any prompt skips scoring for violence, self-harm, hate or sexual content against configurable thresholds, or proceeds to the model context unsanitized when a threshold is exceeded. |
| C2.2.2 L1 | Language evaluation records | Prompt classification has not been evaluated for unsupported languages. |
| C2.2.3 L2 | Image, video and audio screening | Non-text inputs are unchecked for perturbations, steganographic payloads, hidden or embedded content, or known attack patterns. |
| C2.2.4 L3 | Cross-modality screening and blocking results | A coordinated attack spanning input types is undetected or unblocked. |

### C3 Model Lifecycle Management & Change Control

Sections: `../data/aisvs/C3.1.md`, `../data/aisvs/C3.2.md`, `../data/aisvs/C3.3.md`, `../data/aisvs/C3.4.md`, `../data/aisvs/C3.5.md`.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C3.1.1 L1 | Model registry and deployed inventory | The registry omits a deployed model artifact or its origin. |
| C3.1.2 L2 | Authorized signers and model artifact signatures | A weight, configuration, tokenizer, base model, fine-tune, adapter, safety or policy model, or other model artifact lacks an authorized cryptographic signature. |
| C3.1.3 L2 | Deployment admission policy and model loader | Model signatures go unverified at deployment admission or on load. |
| C3.2.1 L1 | Pre-deployment CI and model test results | Before deployment the model lacks automated testing for input validation, safety evaluation or output sanitization. |
| C3.2.2 L2 | Compressed artifact and safety and alignment results | After post-training quantization, the compressed artifact is deployed before it is re-evaluated with the same safety and alignment test suite. |
| C3.2.3 L3 | Provider model, version and routing records and evaluation results | Use continues after a provider model, version or routing change without a security re-evaluation. |
| C3.3.1 L2 | Production deployment configuration | A production deployment lacks a rollout mechanism with automated rollback triggers. |
| C3.3.2 L2 | Rollback configuration and restoration records | Rollback leaves any part of the model state unrestored. |
| C3.3.3 L2 | State and resource allocation for parallel model deployments | Model versions running in parallel have non-isolated runtime state or share AI-specific resources across deployments. |
| C3.4.1 L1 | Environment and runtime resource inventory | An AI-specific runtime component is shared across environment boundaries. |
| C3.4.2 L2 | Training, fine-tuning and production infrastructure | A model training or fine-tuning environment is not isolated from production. |
| C3.5.1 L2 | RLHF model versions and pre-run verification | An RLHF fine-tuning run uses an unversioned model or uses a model before verifying its integrity. |
| C3.5.2 L3 | Detection controls in RLHF training stages | An RLHF training stage lacks automated detection of reward hacking or reward-model over-optimization. |
| C3.5.3 L3 | Fine-tuning stage outputs and verification steps | In a multi-stage fine-tuning pipeline, a stage consumes an earlier stage’s output before verifying its integrity. |
| C3.5.4 L3 | Checkpoint registry | A fine-tuning checkpoint is not registered as a distinct artifact. |

### C4 Infrastructure, Configuration & Deployment Security

Sections: `../data/aisvs/C4.1.md`, `../data/aisvs/C4.2.md`, `../data/aisvs/C4.3.md`.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C4.1.1 L1 | Model execution environment and sandbox configuration | An AI model runs outside an isolated sandbox. |
| C4.1.2 L1 | Model artifact loaders and serialization allow-lists | A load path lacks an explicit serialization format allow-list or permits a format that can execute arbitrary code during deserialization. |
| C4.1.3 L3 | Workload attestation policy and model loader | Model loading proceeds without prior workload attestation proving the execution environment is untampered. |
| C4.1.4 L3 | Confidential inference execution settings | A confidential inference service leaves weights unprotected at runtime or fails to isolate the execution environment. |
| C4.2.1 L2 | GPU firmware versions, signatures and boot records | Accelerator firmware is unpinned or unsigned, or goes unattested at boot. |
| C4.2.2 L3 | TEE settings and workload evidence | Execution within a TEE lacks hardware-enforced isolation, memory encryption or integrity protection. If there is no TEE, apply the `N/A` rule for this requirement. |
| C4.2.3 L3 | Hardware attestation configuration and workload records | An accelerator starts a workload without hardware-based integrity attestation for that workload before it starts. |
| C4.2.4 L3 | Accelerator memory partitioning and job cleanup | Accelerator memory lacks partition-based isolation between workloads or is left unsanitized between jobs. |
| C4.2.5 L3 | Accelerator topology and endpoint authentication policy | The interconnect permits unapproved topologies or unauthenticated endpoints. |
| C4.3.1 L1 | Edge device authentication to central infrastructure | Central infrastructure grants an edge AI device access without strongly authenticating the device. |
| C4.3.2 L2 | Edge and mobile packaging signatures and runtime validation | A model deployed to edge or mobile devices is unsigned at packaging, or the on-device runtime proceeds to loading or inference without validating its signature or checking its checksum against an authenticated expected value. |
| C4.3.3 L3 | Inference runtime policy | The on-device inference runtime fails to enforce process, memory or file access isolation. |
| C4.3.4 L3 | Local weights and sensitive parameters, hardware-backed key use | Locally stored model weights or sensitive parameters lack encryption using a hardware-backed key store or secure enclave. |
| C4.3.5 L3 | Mobile, IoT and embedded packages and runtime decryption | A packaged model is unencrypted at rest, is decrypted outside a trusted runtime or secure enclave, or can be directly extracted from the app package or filesystem. |

### C5 Access Control & Identity for AI Components & Users

Sections: `../data/aisvs/C5.1.md`, `../data/aisvs/C5.2.md`, `../data/aisvs/C5.3.md`.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C5.1.1 L3 | Identity-provider policy for deployment, weight export, training data access and production configuration changes | A high-risk AI operation lacks a step-up authentication requirement. |
| C5.1.2 L3 | Agent token and authentication policy for federated or multi-system deployments | In a federated or multi-system deployment, an agent is granted access without authentication, or its authentication does not use a short-lived, minimally scoped, cryptographically signed token. |
| C5.2.1 L2 | Policies for datasets, endpoints, vector collections, embedding indices and compute | An AI resource lacks explicit access allow-lists or default-deny enforcement. |
| C5.2.2 L2 | Identity and authorization checks throughout retrieval and assembly | Any stage fails to enforce the end user's authorization context. |
| C5.2.3 L2 | Sensitive data inventory and retrieval paths | Sensitive data is retrieved outside a retrieval pipeline or stored permanently in a model. |
| C5.2.4 L2 | Response filtering and requester access policy | Post-inference filtering is absent or fails to prevent disclosure of data the requester is unauthorized to receive. |
| C5.2.5 L2 | Agent and authorization service deployment | The policy decision point is not isolated from the agent's execution environment. |
| C5.2.6 L3 | Privileged access to weights, training pipelines and production AI configuration | Access lacks just-in-time grant, a defined maximum session duration or automatic expiry. |
| C5.2.7 L3 | Downstream classification propagation, including embeddings, prompt caches and outputs | A downstream resource loses the source data classification label. |
| C5.3.1 L2 | Serving isolation for fine-tuning, inference and embeddings | One tenant's fine-tuning, inference or embedding operations on shared serving infrastructure can influence or observe another tenant's operations. |
| C5.3.2 L3 | Shared compute isolation policy and enforcement | One tenant can influence or observe another tenant's operations through shared compute. |

### C6 Supply Chain Security for Models

Sections: `../data/aisvs/C6.1.md`, `../data/aisvs/C6.2.md`.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C6.1.1 L1 | Model import jobs and malicious code scan records | A model is imported before scanning for malicious code. |
| C6.1.2 L1 | Download configuration and approved source list | Model weights, datasets or fine-tuning adapters are downloaded from an unapproved source. |
| C6.1.3 L2 | Third-party model inventory and integrity verification material | A third-party model artifact cannot be integrity-verified. |
| C6.1.4 L2 | Promotion gates and behavioral acceptance results | A model is promoted to any non-development environment without passing the behavioral acceptance suite. |
| C6.2.1 L1 | Published AI BOMs and version history | A model artifact lacks a published, machine-readable, version-controlled AI BOM listing datasets, weights, licenses and data-origin statements. |
| C6.2.2 L2 | AI BOM signing step and deployment records | Deployment proceeds before the AI BOM is cryptographically signed. |
| C6.2.3 L2 | AI BOM build checks | The build can pass while any AI BOM component metadata is missing. |

### C7 Model Behavior, Output Control & Safety Assurance

Sections: `../data/aisvs/C7.1.md`, `../data/aisvs/C7.2.md`, `../data/aisvs/C7.3.md`, `../data/aisvs/C7.4.md`. Follow model output from the API response to every consumer.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C7.1.1 L1 | Output schema, validation and rejection handling | Any model output skips validation against the defined schema or is accepted despite a mismatch. |
| C7.1.2 L1 | Output length and termination controls | Model-generated output lacks a length limit or a termination control. |
| C7.1.3 L2 | Decision handling for AI-directed actions | The application uses an AI response to decide whether to take an action and proceeds despite a model refusal, reported failure or response it cannot correctly interpret. |
| C7.2.1 L2 | Answer confidence estimation | The system does not estimate the reliability of generated answers. |
| C7.2.2 L2 | Score threshold and automatic response handling | No confidence threshold is defined, or a score below it triggers neither automatic blocking nor an automatic switch to a fallback message. |
| C7.2.3 L3 | High-risk response policy and checks | A response classified as high-risk by policy receives no additional verification. |
| C7.3.1 L1 | Response classifier and blocking at all output paths | Any response skips automated classification, or content matching a defined harmful category is allowed through. |
| C7.3.2 L2 | Output filters and response paths | An in-scope response path skips output filtering, or a filter fails to detect and block disclosure of system prompt content or backend data. |
| C7.3.3 L2 | Output processing, rendering and outbound request policy | Model-generated output can trigger an outbound request. |
| C7.3.4 L3 | Output checks for homoglyphs, formatting, metadata and structured fields | Model output is not checked for hidden, encoded or misleading content in the named representations. |
| C7.4.1 L1 | RAG response attribution | A RAG response lacks attribution to source documents. |
| C7.4.2 L1 | RAG attribution construction | Attribution is model-generated or is not derived from retrieval metadata. |
| C7.4.3 L2 | RAG claim-to-chunk records | A claim in a RAG response cannot be traced to its retrieved chunk. |
| C7.4.4 L3 | Generated media and watermark verification | Generated media lacks a watermark that can prove its AI origin. |

### C8 Memory, Embeddings & Vector Database Security

Sections: `../data/aisvs/C8.1.md`, `../data/aisvs/C8.2.md`, `../data/aisvs/C8.3.md`.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C8.1.1 L1 | Vector identifier and namespace construction | The effective vector key, formed by the identifier and its namespace together, is not unique within a tenant or can collide across tenants. |
| C8.1.2 L2 | Document metadata write and update permissions | Document metadata tags can change after the first write. |
| C8.1.3 L2 | Scope enforcement on retrieval operations | A retrieval operation can omit or widen the scope constraints. |
| C8.2.1 L1 | Sensitive field detection and embedding ingestion | Sensitive fields are undetected before embedding or reach embedding without being masked, tokenized or dropped. |
| C8.2.2 L2 | Vector clustering checks and production index admission | Vectors outside normal clustering patterns lack flagging or quarantine before production indexing. |
| C8.2.3 L2 | Trusted memory write paths reachable from agent execution | A reachable component can write agent or tool output to trusted agent memory without explicit source validation. |
| C8.2.4 L3 | Content screening and disposition before vectorization | Before vectorization, the system fails to detect content crafted to manipulate retrieval or fails to reject or quarantine detected content. |
| C8.2.5 L3 | Memory write-time checks and conflict alerts | New memory content is not checked for contradictions with stored content, or conflicts do not trigger alerts. |
| C8.3.1 L2 | Vector expiry and retrieval filtering | Retrieval includes an expired vector. |
| C8.3.2 L2 | Memory reset capability | Memory cannot be reset. |
| C8.3.3 L3 | Quarantine storage and retrieval filtering | Quarantined content is not retained or appears in any retrieval result. |

### C9 Orchestration & Agentic Security

Sections: `../data/aisvs/C9.1.md`, `../data/aisvs/C9.2.md`, `../data/aisvs/C9.3.md`, `../data/aisvs/C9.4.md`, `../data/aisvs/C9.5.md`, `../data/aisvs/C9.6.md`. List every tool with its side effects first.

For C9.2, apply trusted approval checkpoints to privileged, high-impact or hard-to-reverse agent actions. Apply the runtime enforcement options in C9.2.4 alongside that section guidance and the explicit human approval gate in C9.2.1.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C9.1.1 L1 | Tool runtime quotas and timeouts | The runtime fails to enforce a quota or timeout for a tool. |
| C9.1.2 L1 | Runtime configuration for per-execution budgets such as depth, tokens and spend | The runtime fails to enforce per-execution budgets. |
| C9.1.3 L2 | Swarm-level kill switch and halt records | The swarm lacks a kill switch capable of halting every active agent instance. |
| C9.2.1 L1 | Runtime gates for privileged or irreversible actions | The agent runtime allows a privileged or irreversible action before receiving and verifying explicit human approval. |
| C9.2.2 L2 | Approval display and canonical action parameters | The approval request displays incomplete or noncanonical parameters, truncates them or transforms them unsafely. |
| C9.2.3 L2 | Reversibility classification for each high-impact action | A high-impact action lacks a trusted reversibility classification. |
| C9.2.4 L2 | Runtime enforcement of reversibility classifications | The runtime fails to enforce a classification through blocking, requiring approval or restricting execution according to impact and reversibility. An action covered by the section’s trusted-approval guidance can execute without that checkpoint. |
| C9.2.5 L2 | Runtime boundaries for agent self-modification | A self-modification capability lacks runtime-enforced boundaries, or the agent can change or bypass its boundaries. |
| C9.2.6 L2 | High-risk action workflow and deterministic policy gate | A planned high-risk action can execute without prior AI-augmented review or without the deterministic policy gate remaining in force. |
| C9.2.7 L2 | AI-augmented review input safeguards | The review mechanism is unprotected from manipulation by adversarial inputs, including override or bypass through prompt injection. |
| C9.2.8 L3 | Approval binding and rejection logic | Approval lacks a cryptographic binding to parameters, requester identity, execution context or a unique single-use nonce, or is accepted after a bound value changes or its nonce is reused. |
| C9.2.9 L3 | Approval issuer and runtime credential access | Approval-issuing keys or credentials are not isolated from the agent runtime, or the runtime can read or use them to issue approvals. |
| C9.2.10 L3 | Approval gates and source of multi-step or multi-agent chain definitions | A gate fails to enforce the highest-impact reversibility classification anywhere in the chain, or the gated agent controls how the chain is established. |
| C9.2.11 L3 | Approval and accumulated chain enforcement | Execution can exceed an approved chain without first obtaining new approval, or that approval fails to enforce the highest-impact reversibility classification over the cumulative chain. |
| C9.3.1 L1 | Tool and plugin sandbox privileges and model separation | A tool or plugin lacks a least-privilege sandbox and is not otherwise isolated from model operations. |
| C9.3.2 L1 | Tool output schema and validation | A tool output is not validated against its schema. |
| C9.3.3 L2 | Tool manifests | A tool lacks a manifest, or its manifest omits required privileges, resource limits or output-validation requirements. |
| C9.3.4 L2 | Runtime enforcement against tool manifests | The runtime does not enforce declared privileges, resource limits or output-validation requirements. |
| C9.3.5 L2 | Architecture of untrusted data processing and tool-calling capabilities | A component processing untrusted data lacks isolation from tool-calling capabilities, or its compromise can trigger an unauthorized invocation. |
| C9.3.6 L2 | Architecture of tool output processing and agent operations | Processing untrusted tool outputs is not architecturally separated from agent operations. |
| C9.3.7 L2 | Resource allow-list or approved registry checks | The agent installs or invokes an external resource named by the model without first verifying it against an approved allow-list or registry. |
| C9.3.8 L3 | Tool containment rules and event records | A policy violation fails to trigger automatic containment of the affected tools. |
| C9.3.9 L2 | Isolation policy and enforcement in services reachable from agent or tool sandboxes | A service reachable from an agent or tool sandbox exposes agent-writable state without a defined run, task or tenant isolation policy, or fails to enforce that policy on the state and its object names. |
| C9.4.1 L2 | Instance identities and downstream authentication | An agent instance lacks a unique cryptographic identity or fails to authenticate downstream as a first-class principal. |
| C9.4.2 L2 | Execution chain records and binding verification | An agent-initiated action is not cryptographically bound to each step of the execution chain for non-repudiation. |
| C9.4.3 L3 | Agent identity credential rotation schedule and records | Agent identity credentials lack a defined rotation schedule or do not rotate on that schedule. |
| C9.4.4 L3 | Persisted agent state protection | Agent state persisted between invocations lacks integrity protection. |
| C9.5.1 L2 | Runtime policy for tool invocations and values | The runtime fails to enforce fine-grained authorization of the tools an agent may invoke or the parameter values it may supply. |
| C9.5.2 L2 | User authorization token propagation and enforcement | When acting for a user, the runtime fails to propagate an integrity-protected, scope-limited token carrying the user's authorization context, or a downstream call fails to enforce it. |
| C9.5.3 L2 | Application access controls or policy-engine rules | An access control decision is unenforced by application logic or a policy engine, or is left to the model itself. |
| C9.5.4 L2 | Model-visible context, system prompts and tool call parameters | A secret or credential required by the agent at runtime is exposed in the model's observable context. |
| C9.5.5 L2 | Delegation authorization policy and enforcement | An inter-agent task can be delegated without restriction by an explicit authorization policy. |
| C9.5.6 L3 | Backend policy checks for privileged actions during long sessions | A long-running session executes a privileged action without re-evaluating the current backend authorization policy. |
| C9.5.7 L2 | Effective authority at the point of delegation | Authority derived from delegation exceeds the delegating agent's current authority. |
| C9.6.1 L1 | Manual kill switch and halt records | There is no manual mechanism to halt both model inference and output immediately. |
| C9.6.2 L2 | Human-approval deadline and expiry handling | The system fails to block the pending action when the defined human-approval time expires without satisfying the gate. |
| C9.6.3 L3 | Kill-switch command routing | Kill-switch commands lack an out-of-band channel isolated from the agent runtime. |

### C10 Model Context Protocol (MCP) Security

Sections: `../data/aisvs/C10.1.md`, `../data/aisvs/C10.2.md`, `../data/aisvs/C10.3.md`, `../data/aisvs/C10.4.md`. Record whether the system is client, server, proxy or several.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C10.1.1 L1 | MCP component sources and verification records | An MCP component comes from an untrusted source or lacks cryptographic verification. |
| C10.1.2 L2 | MCP server allow-list and enforcement | A server outside the allow-list is permitted. |
| C10.1.3 L2 | Local MCP server sandbox profile | A locally launched MCP server lacks a least-privilege sandbox or has unrestricted file system, network or system access. |
| C10.2.1 L1 | MCP server request middleware | An MCP server request skips access token validation or relies on transport security alone. |
| C10.2.2 L1 | Server OAuth 2.1 claim validation | The MCP server fails to validate the presented access token's issuer, audience, expiry or scope in accordance with OAuth 2.1. |
| C10.2.3 L1 | Storage paths in an MCP OAuth 2.1 resource server | The resource server stores or persists access tokens or user credentials. |
| C10.2.4 L2 | MCP `tools/list` authorization and response filtering | The list returns a tool outside the requester's authorized scopes or varies for a reason other than authorization context, including connection identity. |
| C10.2.5 L2 | Server invocation handler and argument authorization | An invocation is accepted without validating that the user's access token authorizes both the requested tool and the supplied argument values. |
| C10.2.7 L1 | Server token audience and downstream token handling | The server accepts a token not explicitly issued for it or passes a token issued for another service to a downstream API. |
| C10.2.8 L1 | Server uses and integrity checks of `requestState` | State affecting authorization, resource access or business logic lacks integrity protection, or the server accepts it after verification fails. |
| C10.2.9 L2 | Client storage of OAuth credentials and authorization server binding | Persisted OAuth client credentials are not bound to their issuing authorization server or are presented to a different authorization server. |
| C10.2.10 L2 | Server-side consumption of `requestState` | The server fails to enforce single use for state that may be consumed at most once. |
| C10.3.1 L1 | Remote MCP transport settings | A remote service lacks authenticated, encrypted streamable HTTP transport. |
| C10.3.2 L1 | stdio transport policy | stdio is permitted outside a controlled local environment. |
| C10.3.3 L1 | Origin and Host checks on server HTTP transports | On any HTTP-based transport the server fails to validate Origin and Host independently. |
| C10.3.4 L2 | Client protocol negotiation and retry logic | The client lacks an enforced minimum acceptable protocol version, or retries or falls back below it with a protocol version or legacy handshake. |
| C10.3.5 L3 | MCP client-server mTLS or DPoP token binding | Access tokens between client and server are not sender-constrained by mTLS or DPoP. |
| C10.3.6 L2 | Intermediary policy and protocol version checks | An intermediary applies policy based on mirrored request headers without confirming the protocol revision requires header and body validation. |
| C10.4.1 L1 | Declared schemas and validation of `tools/list` and `tools/call` responses | Either response type reaches model context before validation against its declared schema. |
| C10.4.2 L1 | Screening of `tools/list` and `tools/call` responses | Either response type reaches model context before screening for indirect prompt injection. |
| C10.4.3 L1 | Server function-call handling | The server accepts unrecognized or oversized call parameters. |
| C10.4.4 L2 | Schema validator settings and handlers on MCP servers | Any MCP server fails to enforce strict schema validation. |
| C10.4.5 L2 | Payload size limits on all MCP transports | A transport fails to enforce a maximum payload size. |
| C10.4.6 L2 | Tool-response signatures, nonces, timestamps and replay detection support | Server tool responses are unsigned, or the signatures fail to cover a unique nonce and timestamp that enable client replay detection. When the client is in scope, check that it uses the signed fields to detect repeated or stale responses, and record client-side gaps separately. |
| C10.4.7 L2 | Client installation flow for a local server | Local server installation lacks an explicit consent dialogue or cancellation option, proceeds before affirmative consent, or continues after cancellation. |
| C10.4.8 L3 | Client tool definition snapshots and re-approval gate | The client lacks a tool-definition snapshot, or a modified tool can be invoked without re-approval after its definition changes. |
| C10.4.9 L2 | Proxy authorization for each requesting client under a shared upstream OAuth client identity | A proxy using a shared upstream OAuth client identity allows a requesting MCP client to inherit authorization established for a different MCP client. |
| C10.4.10 L2 | Client endpoint binding and re-approval workflow | Consent or authorization for an approved server is not bound to its approved endpoint, or the client interacts after the endpoint changes without first obtaining user re-approval. |
| C10.4.11 L1 | Client checks of mirrored-header annotations | The client retains a tool definition containing an invalid mirrored-header annotation or rejects the whole tool list because of the affected tool. |
| C10.4.12 L2 | Server decoding and comparison of mirrored request headers | The server compares an encoded mirrored header without decoding it, accepts an undecodable header, or accepts any mirrored header whose value differs from the corresponding body value after any required decoding. |
| C10.4.13 L2 | Schema validator resource bounds, such as depth, element count or time limits | Schema validation runs without resource bounds. |
| C10.4.14 L1 | JSON Schema `$ref` resolver settings and external address policy | Network references resolve automatically, or optional external resolution is on by default or permits loopback, link-local or private addresses. |
| C10.4.15 L2 | Schema validation error handling for external `$ref` | The implementation accepts instead of rejecting a schema that fails validation because an external reference is unresolved. |
| C10.4.16 L2 | Client and intermediary response caches | A privately marked response is reused outside the original authorization context, or results of a multi-round-trip request are cached. |
| C10.4.17 L2 | Server cache-scope metadata for cacheable results | A cacheable result with user-specific or authorization-filtered data lacks a private cache scope. |
| C10.4.18 L2 | Server form-mode prompts and URL-mode user binding | Form-mode elicitation requests a secret or payment credential, or URL-mode completion is possible for a user other than the initiator. |
| C10.4.19 L1 | Server-issued URL-mode elicitation URLs | An elicitation URL includes end-user credentials or personal data or pre-authenticates access to a protected resource. |
| C10.4.20 L2 | Client URL-mode consent display and fetch settings | Before opening a URL-mode target, the client fails to display the full URL or get explicit user consent. Prefetching the URL or its metadata also fails this check. |
| C10.4.21 L2 | Client isolation of URL-mode elicitation pages | The client or model can observe the target page contents or the user's input. |

### C11 Adversarial Robustness

Sections: `../data/aisvs/C11.1.md`, `../data/aisvs/C11.2.md`, `../data/aisvs/C11.3.md`, `../data/aisvs/C11.4.md`. Results must name the model version they were measured on.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C11.1.1 L1 | Training or fine-tuning records and model documentation | Evidence shows the model did not undergo alignment and safety training or fine-tuning to avoid generating disallowed content categories. |
| C11.1.2 L1 | Alignment suite version history and run records | For a model update or release, the system skips running a version-controlled alignment suite. |
| C11.1.3 L1 | Model evaluation coverage by modality | The model is not evaluated against known adversarial techniques relevant to its modality. |
| C11.1.4 L2 | Model hardening records or provider evidence | Evidence shows the model lacks hardening against adversarial inputs. |
| C11.1.5 L3 | Automated harmful-content evaluator and threshold | There is no automated evaluator that measures harmful-content rate and flags regressions beyond a defined threshold. |
| C11.1.6 L2 | Adversarial evaluation and baseline report | The report fails to present adversarial results alongside results for the same tasks, scored the same way, with no attack applied. |
| C11.2.1 L1 | Inference response fields and filtering | An output directly returns a sensitive attribute inferred by the model. |
| C11.2.2 L1 | Inference endpoint rate limits and extraction threat model | The endpoint fails to enforce either of the two required limits: the per-principal limit and the global limit. Each limit must be sized to the model extraction threat. |
| C11.2.3 L2 | Model output calibration and evaluation | Model outputs are not calibrated to reduce overconfident predictions. |
| C11.2.4 L2 | Optimization settings for training on sensitive datasets | Training on a sensitive dataset does not use differentially private optimization. |
| C11.2.5 L3 | Membership-inference simulation results on evaluated data | Simulations are absent, or they fail to demonstrate that measured inference accuracy is at most random guessing on the evaluated data. |
| C11.3.1 L1 | Query-pattern analysis and extraction detector | Query-pattern analysis does not feed an extraction-attempt detector. |
| C11.3.2 L2 | Backend output handling and external response policy | Raw model outputs are directly exposed beyond the application backend or visible responses are not calibrated to extraction risk. |
| C11.3.3 L3 | Model watermark or fingerprint and verification records | The model lacks a watermark or fingerprint capable of identifying unauthorized copies. |
| C11.3.4 L3 | Extraction alert handling | Detection of suspected extraction fails to trigger response measures. |
| C11.3.5 L2 | Inference endpoint policy for caller sampling and decoding parameters | Untrusted caller parameters are not constrained to server-approved ranges and defaults, or out-of-policy values are accepted. |
| C11.4.1 L2 | Anomaly detection call sites before inference | An external or untrusted input reaches model inference without anomaly detection. |
| C11.4.2 L2 | Anomaly gating rules and outcomes | An input flagged as anomalous fails to trigger a gating action. |
| C11.4.3 L3 | Safety violation feedback pipeline controls | The feedback pipeline lacks poisoning detection or human review gates. |

### C12 Monitoring, Logging & Anomaly Detection

Sections: `../data/aisvs/C12.1.md`, `../data/aisvs/C12.2.md`, `../data/aisvs/C12.3.md`, `../data/aisvs/C12.4.md`, `../data/aisvs/C12.5.md`. Ask for sample log entries, not only logging code.

| Requirement | Inspect for evidence | Fail when |
|---|---|---|
| C12.1.1 L1 | AI interaction log schema and redacted records | AI interactions are unlogged or their logs lack session context or AI-specific telemetry. |
| C12.1.2 L2 | Safety-filter and policy decision log samples | Safety filtering or policy decisions are unlogged, or entries lack sufficient detail for moderation audit, debugging or forensic analysis. |
| C12.1.3 L2 | Inference log schema and redacted entries | An inference event lacks a structured, interoperable log entry containing model identifier, input and output token usage, provider name and operation type. |
| C12.1.4 L2 | Redacted RAG retrieval log entries | A retrieval event is unlogged or its entry omits the query, retrieved documents or knowledge source. |
| C12.2.1 L1 | Detection and alert coverage for known jailbreak patterns, injection attempts and adversarial inputs | Known jailbreak patterns, prompt injection attempts or adversarial inputs go undetected or do not trigger alerts. |
| C12.2.2 L2 | Conversation behavior anomaly detector | Behavioral anomaly detection fails to identify unusual conversations, excessive retries or probing behaviors. |
| C12.2.3 L2 | Custom rules for coordinated jailbreaks, prompt injection and system prompt extraction | Custom rules do not detect the named AI-specific threat patterns. |
| C12.2.4 L2 | Extraction alert samples | An extraction alert omits offending query metadata. |
| C12.2.5 L2 | Token usage attribution schema and records | Attribution is missing at any required level: user, session, feature endpoint, or team or workspace. |
| C12.2.6 L3 | LLM API traffic monitoring rules and records | LLM API traffic is unmonitored, or its monitoring omits covert-channel indicators or communication signatures needed to identify malware and command-and-control activity. |
| C12.3.1 L1 | Input drift monitor scope and method validation | Input distribution changes that may affect model performance are unmonitored, or the method lacks statistical validation or is mismatched to the input type. |
| C12.3.2 L2 | Hallucination monitor categories and flags | The monitors fail to identify and flag factually incorrect, inconsistent or fabricated model outputs. |
| C12.3.3 L2 | Hallucination rate time-series metrics | Hallucination rates are not tracked as continuous time-series metrics that support trend and sustained degradation analysis. |
| C12.3.4 L3 | Behavior monitoring rules and drift baselines | Monitoring does not distinguish unexplained behavioral shifts from gradual, expected operational drift. |
| C12.4.1 L2 | Autonomous action trigger logic and assessments | An autonomous action trigger lacks proactive behavior-pattern analysis, security evaluation or threat-landscape assessment. |
| C12.4.2 L2 | Audit log for security-critical proactive actions | A security-critical proactive action lacks a reliably attributable audit trail that records the approver identity, timestamp, action parameters and decision outcomes. These fields may be split across reliably correlated audit log records. |
| C12.4.3 L2 | Kill-switch and override audit records | A kill-switch activation or override command is unlogged. |
| C12.5.1 L1 | Dataset lineage records | Lineage omits a dataset or component, or any transformation, augmentation or merge. |
| C12.5.2 L1 | Labeling activity logs | A labeling activity is unlogged. |
| C12.5.3 L2 | Model change audit records and immutability controls | A model change fails to generate an immutable audit record. |
| C12.5.4 L2 | Document ingestion and tag creation | An ingested document lacks source, writer identity or timestamp tags at write time. |

## Tools

Tool output is evidence for a status, never the status itself.

Find model load calls for C4.1.2 and C6.1.1, then read each hit:

```bash
grep -rnE 'torch(\.(jit|hub))?\.load|(cPickle|pickle|dill|joblib)\.(loads?|Unpickler)|from (pickle|dill|joblib) import|read_pickle|allow_pickle *= *True|load_model|trust_remote_code|from_pretrained|snapshot_download|hf_hub_download' <source-dir>
```

No hit does not show that there are no load calls: check the serving configuration and non-Python code too.

Dependency vulnerabilities belong to the general supply chain checks that AISVS leaves to other standards, so report them outside the chapter results:

```bash
osv-scanner scan source --recursive --format json --output-file osv.json <source-dir>
```

With osv-scanner 2.x, exit code 0 means no known vulnerabilities, 1 means vulnerabilities were found, and 128 means no packages were found. Treat 128 and any other error as not scanned, not as clean. Check that the files it listed cover the project's manifests, and confirm that a vulnerable package is used before rating it.

## Outside AISVS

AISVS 1.01 leaves general application security, data protection operations (consent management platforms, retention, secure deletion of conventional storage), and AI governance (impact assessments, fairness and ethics documentation, model cards, transparency reports) to other standards. Parts of privacy and human oversight are requirements and are checked above, for example C1.1.1, C8.2.1, C8.3.2, C9.2.1, C9.2.2, C9.6.1 and C10.4.7. If the user asks about the rest, report it under a separate heading without an AISVS identifier or level.

## Verification step

1. Before recording `Fail`, look for the control in middleware, gateway, provider settings and infrastructure code. For a missing control on a code path, confirm that the path is reachable in the reviewed environment; for a missing artifact, record the search of every place it would be kept or the owner's confirmation that it does not exist.
2. Before recording `Pass`, look for a second path to the same sink: batch job, streaming endpoint, retry, fallback model, admin route.
3. Active tests (injection strings, cross-tenant queries, replay, limit probing) need confirmed authorization and a non-production target.
4. After a fix, repeat the check that failed and update the status with the new evidence and date.

## Output

Record the scope (system, commit, environment, level, ASVS verification done or not), then:

| Requirement | Level | Status | Evidence or reason |
|---|---|---|---|
| v1.01-C9.2.1 | 1 | `Fail` | `agent/tools.py:88` calls `delete_project` with no approval check (example) |
| v1.01-C2.1.4 | 1 | `Not tested` | Gateway token limit configuration not provided (example) |

List every requirement in scope; `N/A` rows may be grouped by reason.

| Chapter | In level | N/A | Applicable | Pass | Fail | Not tested |
|---|---|---|---|---|---|---|
| C1 to C12, one row each | | | | | | |

State the total as "Met N of M applicable requirements at level L, K not tested", where M is Pass + Fail + Not tested. Do not turn it into a percentage, a chapter grade or a readiness verdict.

Write each `Fail` as a finding in the format of [templates/finding.md](../templates/finding.md), with the requirement ID in **OWASP Ref** and the severity rated by that file's scale, not by the AISVS level. Several requirements failed by one defect share one finding. Assemble the report with [templates/report.md](../templates/report.md) and end with what was not checked and why.

## References

- [OWASP AISVS](https://github.com/OWASP/AISVS), version 1.01; bundled section files and index in `../data/aisvs/`
- [OWASP ASVS](https://owasp.org/projects/asvs), for the general application requirements AISVS assumes
