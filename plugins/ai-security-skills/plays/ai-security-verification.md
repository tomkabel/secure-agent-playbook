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
3. Mark requirements `N/A` when the governed component or activity is absent, or the explicit scope exclusion below applies. Record the reason.

| If the system has no | Usually `N/A` | Check before excluding |
|---|---|---|
| Applicable training or fine-tuning | Only requirements for an absent training or fine-tuning activity | Check both the organization and in-scope providers. A hosted model can have training data even if the organization never trains it. Check feedback loops, embedding model tuning and adapters. C1.3.3 applies to any model used in security-relevant decisions |
| Self-operated model or accelerators | Nothing for this reason alone | Apply the provider rule to C4.1 and C4.2. Determine applicability from the governed workload, component or activity. For example, loading a model brings C4.1.3 into scope. Confirmed absence of pre-load attestation fails that check. C3.2.3, C6.2 and C11 stay in scope. Assess C4.1 section guidance for sensitive workloads even when a capability-specific numbered check is inapplicable. |
| Edge and distributed AI components | C4.3 requirements whose governed device, runtime or packaged artifact is absent | Check edge devices that authenticate to central infrastructure, runtimes at edge gateways, and mobile or desktop apps that ship a model. |
| Vector store, RAG or agent memory | The C8 requirements for the absent component, plus C7.4.1 to C7.4.3 when there is no RAG | Check vector-backed semantic caches and conversation memory. C7.4.4 applies to generated media independently of RAG |
| Agents or tool calls | C9 controls that require the absent agent or tool, and C12.4.1 and C12.4.2 if there are no autonomous or security-critical proactive actions | C9.1.2, C9.5.3, C9.6.1 and C12.4.3 can apply to a plain model call |
| MCP client, server or intermediary | C10 requirements whose governed component is absent | Check coding agents, IDE integrations, proxies and other intermediaries in the pipeline. |
| Multiple tenants | C5.3 | Internal teams with separate data can be tenants. Apply C8.1.1’s within-tenant key uniqueness check whenever the deployment uses a vector store, including a single-tenant store. |

Provider rule: apply the same evidence rules to applicable controls operated by an in-scope provider. Identify the deployed model or service in the evidence. Record `Pass` when evidence shows the requirement is met, `Fail` when evidence shows it is unmet, or `Not tested` when evidence is unavailable or inconclusive. The user may explicitly exclude a requirement outside the organization's control. Record `N/A` with the reason and who decided. Lack of evidence for an in-scope requirement is `Not tested`.

## Status rules

Give every requirement in scope exactly one status. These are AISVS verification results. The requirement table uses `Pass` and `Fail`; the Coverage table of the report template uses `Finding` and `No finding`.

| Status | When | Evidence to record |
|---|---|---|
| `Pass` | The control covers every path the requirement names | Enforcement point, deployed configuration, dated test or log output identifying the evaluated model version or artifact when applicable, primary artifact, or deployment-specific vendor record that substantiates the requirement |
| `Fail` | The control is absent, bypassable, or covers only some paths | The unprotected path (file:line or configuration), or the search that found no control |
| `N/A` | The governed component or activity is absent, or the user explicitly excluded a requirement outside the organization’s control | The reason and what shows it |
| `Not tested` | The evidence was not provided or could not be reached, or the check needs an unauthorized active test | What is missing and who can supply it |

A comment, a policy statement or a verbal "yes" is not enough for `Pass`.

Missing documents: if the requirement asks for the artifact itself (inventory, registry, AI BOM, test suite, classification) and you searched every place it would be kept, or the owner says none exists, record `Fail`. If you were not given access or do not know where it would be kept, record `Not tested`. A document that only describes a control never replaces evidence that the control runs.

## Phase 2: chapter checks

Each table pairs the verbatim pinned requirement with an inspection starting point. Judge the requirement’s full wording. Before giving a status, read the surrounding section in `../data/aisvs/C<x>.<y>.md`, apply its exact wording, and cite the requirement as `v1.01-Cx.y.z`. `../data/aisvs/README.md` lists all sections with counts per level. L1, L2 and L3 after the IDs give their level. C10.2.6 was removed from the standard and has no status.

### C1 Training Data Integrity & Traceability

Sections: `../data/aisvs/C1.1.md`, `../data/aisvs/C1.2.md`, `../data/aisvs/C1.3.md`.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C1.1.1 L1 | Training schema, pipeline and model purpose | **Verify that** training data includes only features, attributes, and fields required for the model's stated purpose. |
| C1.1.2 L2 | Inventory, loaders and source records | **Verify that** an up-to-date inventory is kept of every training-data source, including its origin, responsible party, license, collection method, intended use constraints, and processing history. |
| C1.1.3 L2 | Storage and transfer controls for training data | **Verify that** data integrity is provided when training data is stored and transferred. |
| C1.1.4 L2 | Training-data monitoring configuration and records | **Verify that** integrity monitoring is applied to guard against unauthorized modifications or corruption of training data. |
| C1.1.5 L3 | Dataset watermarking and validation results | **Verify that** datasets are watermarked so their use can be attributed and any unauthorized use detected. |
| C1.2.1 L1 | Labeling platform roles | **Verify that** labeling platforms enforce access controls that restrict who can create, modify, or approve annotations. |
| C1.2.2 L2 | Labeling artifact protection | **Verify that** cryptographic integrity is applied to labeling artifacts. |
| C1.2.3 L2 | Label processing before sensitive information is used in artifacts | **Verify that** sensitive information in labels is redacted, anonymized, or encrypted before being used in any labeling artifact. |
| C1.3.1 L2 | Detection configuration for training and fine-tuning pipelines | **Verify that** training and fine-tuning pipelines implement poisoning detection techniques to identify potential data poisoning or unintentional corruption in training data. |
| C1.3.2 L2 | Auto-labeling thresholds and consistency checks | **Verify that** automatically generated labels are subject to confidence thresholds and consistency checks to detect misleading or low-confidence labels. |
| C1.3.3 L2 | Model usage and bias evaluation records | **Verify that** models used in security-relevant decisions are evaluated for bias patterns. |
| C1.3.4 L2 | Pre-training content filters and results | **Verify that** disallowed content is detected and removed before training. |
| C1.3.5 L3 | Training defenses | **Verify that** defenses against clean-label poisoning attacks are implemented. |

### C2 Input Validation

Sections: `../data/aisvs/C2.1.md`, `../data/aisvs/C2.2.md`. Trace every channel that reaches the model: user text, files, retrieved text, tool results, stored memory.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C2.1.1 L1 | Preprocessing call sites | **Verify that** input normalization is applied before tokenization or embedding. |
| C2.1.2 L1 | Encoding and representation checks and mitigation policy | **Verify that** encoding and representation smuggling in inputs is detected and mitigated. Approved mitigations include canonicalization, strict schema validation, policy-based rejection, or explicit marking. |
| C2.1.3 L1 | Input trust boundaries, detector configuration and blocking paths | **Verify that** all inputs that could steer model behavior are treated as untrusted and screened by a prompt injection detection ruleset or classifier, with flagged inputs blocked. |
| C2.1.4 L1 | Context-window limits and over-limit handling | **Verify that** input length controls prevent content from exceeding the context window. The controls must reject inputs that exceed token limits rather than truncating them. |
| C2.1.5 L1 | Character allow-list and supported languages and uses | **Verify that** the system implements a character set restriction for all inputs. The restriction must use an allow-list approach derived from the languages and use cases the system supports, permitting only characters that are explicitly required. |
| C2.1.6 L2 | Instruction hierarchy and retrieval, tool and persistent context assembly | **Verify that** the system enforces an instruction hierarchy in which system and developer messages override user instructions and other untrusted inputs, even after user instructions have been processed. Untrusted content cannot acquire higher instruction priority through retrieval, tool processing, or persistence across conversation turns. |
| C2.1.7 L2 | Tokenizer configuration and input processing | **Verify that** reserved special tokens are encoded as literal characters and cannot be injected into the model context. |
| C2.1.8 L3 | Many-shot pattern detector and evaluation results | **Verify that** the system can detect many-shot jailbreaking patterns. |
| C2.2.1 L1 | Prompt classifier categories, settings and enforcement paths | **Verify that** every prompt is scored by a content classifier for violence, self-harm, hate, and sexual content against configurable thresholds. Prompts that exceed those thresholds are rejected or sanitized before reaching the model context. |
| C2.2.2 L1 | Language evaluation records | **Verify that** prompt content classification is evaluated for unsupported languages. |
| C2.2.3 L2 | Image, video and audio screening | **Verify that** non-text inputs (image/video/audio) are checked for adversarial perturbations, steganographic payloads, hidden or embedded content, or known attack patterns. |
| C2.2.4 L3 | Cross-modality screening and blocking results | **Verify that** coordinated attacks spanning multiple input types (e.g., steganographic payloads in images combined with prompt injection in text) are detected and blocked. |

### C3 Model Lifecycle Management & Change Control

Sections: `../data/aisvs/C3.1.md`, `../data/aisvs/C3.2.md`, `../data/aisvs/C3.3.md`, `../data/aisvs/C3.4.md`, `../data/aisvs/C3.5.md`.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C3.1.1 L1 | Model registry and deployed inventory | **Verify that** a model registry maintains an inventory of all deployed model artifacts and their origin. |
| C3.1.2 L2 | Authorized signers and model artifact signatures | **Verify that** all model artifacts (weights, configurations, tokenizers, base models, fine-tunes, adapters, and safety/policy models) are cryptographically signed by authorized entities. |
| C3.1.3 L2 | Deployment admission policy and model loader | **Verify that** model cryptographic signatures are verified at deployment admission and on load. |
| C3.2.1 L1 | Pre-deployment CI and model test results | **Verify that** models undergo automated input validation testing, safety evaluation testing, and output sanitization testing before deployment. |
| C3.2.2 L2 | Compressed artifact and safety and alignment results | **Verify that** models subjected to post-training quantization are re-evaluated against the same safety and alignment test suite on the compressed artifact before deployment. |
| C3.2.3 L3 | Provider model, version and routing records and evaluation results | **Verify that** provider model, version, or routing changes trigger security re-evaluation before continued use. |
| C3.3.1 L2 | Production deployment configuration | **Verify that** production deployments implement rollout mechanisms with automated rollback triggers. |
| C3.3.2 L2 | Rollback configuration and restoration records | **Verify that** rollback capabilities restore the complete model state. |
| C3.3.3 L2 | State and resource allocation for parallel model deployments | **Verify that** model versions running in parallel use isolated runtime state so that AI-specific shared resources are not shared across deployments. |
| C3.4.1 L1 | Environment and runtime resource inventory | **Verify that** AI-specific runtime components are not shared across environment boundaries (e.g., development, staging, production). |
| C3.4.2 L2 | Training, fine-tuning and production infrastructure | **Verify that** model training and fine-tuning environments are isolated from production environments. |
| C3.5.1 L2 | RLHF model versions and pre-run verification | **Verify that** models used in RLHF fine-tuning are versioned and integrity-verified before use in a training run. |
| C3.5.2 L3 | Detection controls in RLHF training stages | **Verify that** RLHF training stages include automated detection of reward hacking or reward model over-optimization. |
| C3.5.3 L3 | Fine-tuning stage outputs and verification steps | **Verify that** in multi-stage fine-tuning pipelines, each stage's output is integrity-verified before it is consumed by the next stage. |
| C3.5.4 L3 | Checkpoint registry | **Verify that** fine-tuning checkpoints are registered as distinct artifacts. |

### C4 Infrastructure, Configuration & Deployment Security

Sections: `../data/aisvs/C4.1.md`, `../data/aisvs/C4.2.md`, `../data/aisvs/C4.3.md`.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C4.1.1 L1 | Model execution environment and sandbox configuration | **Verify that** AI models execute in isolated sandboxes. |
| C4.1.2 L1 | Model artifact loaders and serialization allow-lists | **Verify that** model artifact loading enforces an explicit allow-list of serialization formats that do not permit arbitrary code execution during deserialization. |
| C4.1.3 L3 | Workload attestation policy and model loader | **Verify that** workload attestation is performed before model loading to provide proof that the execution environment has not been tampered with. |
| C4.1.4 L3 | Confidential inference execution settings | **Verify that** confidential inference services protect model weights during runtime through isolated execution environments. |
| C4.2.1 L2 | GPU firmware versions, signatures and boot records | **Verify that** AI accelerator (GPU) firmware is version-pinned, signed, and attested at boot. |
| C4.2.2 L3 | TEE settings and workload evidence | **Verify that** execution within a trusted execution environment (TEE) provides hardware-enforced isolation, memory encryption, and integrity protection. |
| C4.2.3 L3 | Hardware attestation configuration and workload records | **Verify that** AI accelerator (GPU) integrity is validated using hardware-based attestation mechanisms before each workload executes. |
| C4.2.4 L3 | Accelerator memory partitioning and job cleanup | **Verify that** accelerator (GPU) memory is isolated between workloads through partitioning mechanisms with memory sanitization between jobs. |
| C4.2.5 L3 | Accelerator topology and endpoint authentication policy | **Verify that** accelerator interconnects are restricted to approved topologies and authenticated endpoints. |
| C4.3.1 L1 | Edge device authentication to central infrastructure | **Verify that** edge AI devices authenticate to central infrastructure using strong authentication mechanisms. |
| C4.3.2 L2 | Packaging signatures and runtime validation against a trusted signing identity or authenticated expected checksum | **Verify that** models deployed to edge or mobile devices are cryptographically signed during packaging, and that the on-device runtime validates these signatures or checksums before loading or inference. |
| C4.3.3 L3 | Inference runtime policy | **Verify that** inference runtimes enforce process, memory, and file access isolation. |
| C4.3.4 L3 | Local weights and sensitive parameters, hardware-backed key use | **Verify that** model weights and sensitive parameters stored locally are encrypted using hardware-backed key stores or secure enclaves. |
| C4.3.5 L3 | Mobile, IoT and embedded packages and runtime decryption | **Verify that** models packaged within mobile, IoT, or embedded applications are encrypted at rest, and decrypted only inside a trusted runtime or secure enclave, preventing direct extraction from the app package or filesystem. |

### C5 Access Control & Identity for AI Components & Users

Sections: `../data/aisvs/C5.1.md`, `../data/aisvs/C5.2.md`, `../data/aisvs/C5.3.md`.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C5.1.1 L3 | Identity-provider policy for deployment, weight export, training data access and production configuration changes | **Verify that** high-risk AI operations (model deployment, weight export, training data access, production configuration changes) require step-up authentication. |
| C5.1.2 L3 | Agent token and authentication policy for federated or multi-system deployments | **Verify that** AI agents in federated or multi-system deployments authenticate using short-lived, minimal-scoped, cryptographically signed tokens. |
| C5.2.1 L2 | Policies for datasets, endpoints, vector collections, embedding indices and compute | **Verify that** every AI resource (datasets, endpoints, vector collections, embedding indices, compute instances) enforces access controls with explicit allow-lists and default-deny policies. |
| C5.2.2 L2 | Identity and authorization checks throughout retrieval and assembly | **Verify that** retrieval pipelines (e.g., RAG queries, embedding lookups) enforce the end-user's authorization context at each retrieval and assembly stage, rather than relying solely on the service account's permissions. |
| C5.2.3 L2 | Sensitive data inventory and retrieval paths | **Verify that** sensitive data is retrieved via retrieval pipelines (e.g., RAG queries, embedding lookups) to prevent permanent storage in models. |
| C5.2.4 L2 | Response filtering and requester access policy | **Verify that** post-inference filtering mechanisms prevent responses from including data that the requester is not authorized to receive. |
| C5.2.5 L2 | Policy decision service isolation and evidence the agent lacks policy-store write or administrative access | **Verify that** the policy decision point for agent authorization is isolated from the agent's execution environment. |
| C5.2.6 L3 | Privileged access to weights, training pipelines and production AI configuration | **Verify that** privileged access to model weights, training pipelines, and production AI configuration is granted just in time, with a defined maximum session duration and automatic expiry. Zero Standing Privilege (ZSP) to these resources is encouraged. |
| C5.2.7 L3 | Downstream classification propagation, including embeddings, prompt caches and outputs | **Verify that** data classification labels propagate to downstream resources (embeddings, prompt caches, model outputs). |
| C5.3.1 L2 | Serving isolation for fine-tuning, inference and embeddings | **Verify that** shared model serving infrastructure prevents one tenant's fine-tuning, inference, or embedding operations from influencing or observing another tenant's operations. |
| C5.3.2 L3 | Shared compute isolation policy and enforcement | **Verify that** one tenant cannot influence or observe another tenant's operations through shared compute resources. Satisfying this requirement typically requires hardware partitioning, confidential computing, or dedicated per-tenant compute allocation. |

### C6 Supply Chain Security for Models

Sections: `../data/aisvs/C6.1.md`, `../data/aisvs/C6.2.md`.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C6.1.1 L1 | Model import jobs and malicious code scan records | **Verify that** models are scanned for malicious code before import. |
| C6.1.2 L1 | Download configuration and approved source list | **Verify that** model weights, datasets, and fine-tuning adapters are downloaded only from approved sources. |
| C6.1.3 L2 | Third-party model inventory and integrity verification material | **Verify that** every third-party model artifact can be integrity-verified. |
| C6.1.4 L2 | Promotion gates and behavioral acceptance results | **Verify that** models pass a behavioral acceptance test suite before being promoted to any non-development environment. |
| C6.2.1 L1 | Published AI BOMs and version history | **Verify that** every model artifact publishes a version-controlled, machine-readable AI BOM listing datasets, weights, licenses, and data-origin statements. |
| C6.2.2 L2 | AI BOM signing step and deployment records | **Verify that** AI BOMs are cryptographically signed before deployment. |
| C6.2.3 L2 | AI BOM build checks | **Verify that** AI BOM completeness checks fail the build if any component metadata is missing. |

### C7 Model Behavior, Output Control & Safety Assurance

Sections: `../data/aisvs/C7.1.md`, `../data/aisvs/C7.2.md`, `../data/aisvs/C7.3.md`, `../data/aisvs/C7.4.md`. Follow model output from the API response to every consumer.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C7.1.1 L1 | Output schema, validation and rejection handling | **Verify that** the application validates all model outputs against a defined schema and rejects any output that does not match. |
| C7.1.2 L1 | Output length and termination controls | **Verify that** model-generated output is bounded by length limits and termination controls. |
| C7.1.3 L2 | Decision handling for AI-directed actions | **Verify that**, when an application uses an AI response to decide whether to perform an action, it does not perform that action if the AI refuses the request, reports a failure, or returns a response the application cannot correctly read or understand. |
| C7.2.1 L2 | Answer confidence estimation | **Verify that** the system assesses the reliability of generated answers using a confidence estimation method. |
| C7.2.2 L2 | Score threshold and automatic response handling | **Verify that** the application automatically blocks answers or switches to a fallback message if the confidence score drops below a defined threshold. |
| C7.2.3 L3 | High-risk response policy and checks | **Verify that** for responses classified as high-risk by policy, the system performs an additional verification step. |
| C7.3.1 L1 | Response classifier and blocking at all output paths | **Verify that** automated classifiers scan every response and block content that matches defined harmful content categories. |
| C7.3.2 L2 | Output filters and response paths | **Verify that** output filters detect and block responses that disclose system prompt content or backend data. |
| C7.3.3 L2 | Output processing, rendering and outbound request policy | **Verify that** model-generated output is prevented from triggering outbound requests. |
| C7.3.4 L3 | Output checks for homoglyphs, formatting, metadata and structured fields | **Verify that** model outputs are checked for hidden, encoded, or misleading content created through homoglyphs, formatting, metadata, or structured fields. |
| C7.4.1 L1 | RAG response attribution | **Verify that** responses generated using retrieval-augmented generation (RAG) include attribution to the source documents. |
| C7.4.2 L1 | RAG attribution construction | **Verify that** RAG attributions are derived from retrieval metadata and are not generated by the model, so provenance cannot be fabricated. |
| C7.4.3 L2 | RAG claim-to-chunk records and the supporting chunk content | **Verify that** claims in a RAG response can be traced to the retrieved chunk. |
| C7.4.4 L3 | Generated media and watermark verification | **Verify that** generated media is watermarked to prove it was AI-generated. |

### C8 Memory, Embeddings & Vector Database Security

Sections: `../data/aisvs/C8.1.md`, `../data/aisvs/C8.2.md`, `../data/aisvs/C8.3.md`.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C8.1.1 L1 | Vector identifier and namespace construction | **Verify that** vector identifiers and namespaces enforce uniqueness per tenant and prevent cross-tenant collisions. |
| C8.1.2 L2 | Document metadata write and update permissions | **Verify that** document metadata tags are immutable after the initial write. |
| C8.1.3 L2 | Scope enforcement on retrieval operations | **Verify that** retrieval operations enforce scope constraints. |
| C8.2.1 L1 | Sensitive field detection and embedding ingestion | **Verify that** sensitive fields are detected before embedding and are masked, tokenized, or dropped. |
| C8.2.2 L2 | Vector clustering checks and production index admission | **Verify that** vectors that fall outside normal clustering patterns are flagged and quarantined before entering production indices. |
| C8.2.3 L2 | Trusted memory write paths reachable from agent execution | **Verify that** no component reachable from agent execution can write agent outputs or tool outputs to trusted agent memory without explicit source validation. |
| C8.2.4 L3 | Content screening and disposition before vectorization | **Verify that** content crafted to manipulate retrieval results is detected and rejected or quarantined before vectorization. |
| C8.2.5 L3 | Checks of new memory writes against stored content and resulting conflict alerts | **Verify that** new content written to memory is checked for contradictions with what is already stored and that conflicts trigger alerts. |
| C8.3.1 L2 | Vector expiry and retrieval filtering | **Verify that** expired vectors are excluded from retrieval results. |
| C8.3.2 L2 | Memory reset capability | **Verify that** memory can be reset. |
| C8.3.3 L3 | Quarantine storage and retrieval filtering | **Verify that** quarantined content is retained but excluded from all retrieval results. |

### C9 Orchestration & Agentic Security

Sections: `../data/aisvs/C9.1.md`, `../data/aisvs/C9.2.md`, `../data/aisvs/C9.3.md`, `../data/aisvs/C9.4.md`, `../data/aisvs/C9.5.md`, `../data/aisvs/C9.6.md`. List every tool with its side effects first.

For C9.2, apply trusted approval checkpoints to permitted agent actions that are privileged, high-impact or hard to reverse. Assess the explicit human approval gate in C9.2.1 and the runtime enforcement options in C9.2.4 against their numbered wording. Record every confirmed missing trusted checkpoint under the section guidance and cross-reference any related numbered finding.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C9.1.1 L1 | Tool runtime quotas and timeouts | **Verify that** per-tool quotas and timeouts (e.g., CPU, memory, disk, egress, and execution time) are enforced by the runtime. |
| C9.1.2 L1 | Runtime configuration for per-execution budgets such as depth, tokens and spend | **Verify that** per-execution budgets (e.g., max recursion depth, token use, and monetary spend) are enforced by the runtime. |
| C9.1.3 L2 | Swarm-level kill switch and halt records | **Verify that** a swarm-level kill-switch exists that can halt all active agent instances. |
| C9.2.1 L1 | Runtime gates for privileged or irreversible actions | **Verify that** the agent runtime blocks execution of privileged or irreversible actions until explicit human approval is received and verified. |
| C9.2.2 L2 | Approval display and canonical action parameters | **Verify that** approval requests display canonicalized and complete action parameters, such as diffs, commands, recipients, amounts, resources, and scopes, without truncation or unsafe transformation. |
| C9.2.3 L2 | Reversibility classification for each high-impact action | **Verify that** each high-impact action has a trusted reversibility classification, such as read-only, reversible, externally reversible, or irreversible. |
| C9.2.4 L2 | Runtime enforcement of reversibility classifications | **Verify that** the agent runtime enforces reversibility classifications by blocking, requiring approval, or restricting actions based on their impact and ability to be reversed. |
| C9.2.5 L2 | Runtime boundaries for agent self-modification | **Verify that** any self-modification capability (e.g., prompt rewriting, tool-list changes, parameter updates) is restricted by boundaries that are enforced by the runtime and cannot be changed or bypassed by the agent. |
| C9.2.6 L2 | High-risk action workflow and deterministic policy gate | **Verify that** agentic systems include an AI-augmented review of planned high-risk actions before execution that adds to, and does not replace, the deterministic policy gate. |
| C9.2.7 L2 | AI-augmented review input safeguards | **Verify that** the AI-augmented review mechanism is protected against manipulation by adversarial inputs, and cannot be overridden or bypassed through prompt injection. |
| C9.2.8 L3 | Approval binding and rejection logic | **Verify that** approvals are cryptographically bound to action parameters, requester identity, execution context, and a unique single-use nonce, and are rejected if any bound value changes or the nonce is reused. |
| C9.2.9 L3 | Approval issuer and runtime credential access | **Verify that** cryptographic key material or credentials used to issue approvals are isolated from the agent runtime, and that the runtime can neither read them nor use them to issue approvals. |
| C9.2.10 L3 | Approval gates and source of multi-step or multi-agent chain definitions | **Verify that** approval gates for multi-step or multi-agent action chains enforce the highest-impact reversibility classification present anywhere in the chain, where the chain is established by a component outside the control of the agent being gated. |
| C9.2.11 L3 | Approval and accumulated chain enforcement | **Verify that** agent execution which would exceed the approved action chain is blocked until a new approval is obtained, and that the new approval enforces the highest-impact reversibility classification present across the cumulative chain. |
| C9.3.1 L1 | Tool and plugin sandbox privileges and model separation | **Verify that** each tool/plugin executes in a least-privilege sandbox or is otherwise isolated from model operations. |
| C9.3.2 L1 | Tool output schema and validation | **Verify that** tool outputs are validated against schemas. |
| C9.3.3 L2 | Tool manifests | **Verify that** tool manifests declare required privileges, resource limits, and output validation requirements. |
| C9.3.4 L2 | Runtime enforcement against tool manifests | **Verify that** the runtime enforces the privileges, resource limits, and output-validation requirements declared in tool manifests. |
| C9.3.5 L2 | Architecture of untrusted data processing and tool-calling capabilities | **Verify that** components processing untrusted data are isolated from tool-calling capabilities, ensuring that compromised data processing cannot trigger unauthorized tool invocations. |
| C9.3.6 L2 | Architecture of tool output processing and agent operations | **Verify that** there is architectural separation between processing of untrusted tool outputs and agent operations. |
| C9.3.7 L2 | Resource allow-list or approved registry checks | **Verify that** external resources named in model output are verified against an approved allow-list or registry before the agent installs or invokes them. |
| C9.3.8 L3 | Tool containment rules and event records | **Verify that** policy violations trigger automatic containment of affected tools, such as stopping their execution, isolating them, or revoking their permissions. |
| C9.3.9 L2 | Isolation policy and enforcement in services reachable from agent or tool sandboxes | **Verify that** services reachable from agent or tool sandboxes enforce the defined run, task, or tenant isolation policy on agent-writable state, including object names. |
| C9.4.1 L2 | Instance identities and downstream authentication | **Verify that** each agent instance has a unique cryptographic identity and authenticates as a first-class principal to downstream systems. |
| C9.4.2 L2 | Execution chain records and binding verification | **Verify that** agent-initiated actions are cryptographically bound to each step of the execution chain for non-repudiation. |
| C9.4.3 L3 | Agent identity credential rotation schedule and records | **Verify that** agent identity credentials rotate on a defined schedule. |
| C9.4.4 L3 | Persisted agent state protection | **Verify that** agent state persisted between invocations is integrity-protected. |
| C9.5.1 L2 | Runtime policy for tool invocations and values | **Verify that** agent actions are authorized against fine-grained policies enforced by the runtime that restrict which tools an agent may invoke, and which parameter values it may supply. |
| C9.5.2 L2 | User authorization token propagation and enforcement | **Verify that** when an agent acts on a user's behalf, the runtime propagates an integrity-protected, scope-limited token that carries the user's authorization context and is enforced at every downstream call. |
| C9.5.3 L2 | Application access controls or policy-engine rules | **Verify that** all access control decisions are enforced by application logic or a policy engine, never by the AI model itself. |
| C9.5.4 L2 | Model-visible context, system prompts and tool call parameters | **Verify that** secrets and credentials required by an agent at runtime are not exposed within the model's observable context, including the context window, system prompts, or tool call parameters. |
| C9.5.5 L2 | Delegation authorization policy and enforcement | **Verify that** inter-agent task delegation is restricted by an explicit authorization policy. |
| C9.5.6 L3 | Backend policy checks for privileged actions during long sessions | **Verify that** long-running agent sessions re-evaluate current backend authorization policy on every privileged action. |
| C9.5.7 L2 | Effective authority while the delegated grant remains active | **Verify that** authority derived through delegation never exceeds the delegating agent's current authority. |
| C9.6.1 L1 | Manual kill switch and halt records | **Verify that** a manual kill-switch mechanism exists to immediately halt AI model inference and outputs. |
| C9.6.2 L2 | Human-approval deadline and expiry handling | **Verify that** when a human-approval gate is not satisfied within the defined approval time, the system blocks the pending action. |
| C9.6.3 L3 | Kill-switch command routing | **Verify that** kill-switch commands are implemented through an out-of-band channel that is isolated from the agent runtime. |

### C10 Model Context Protocol (MCP) Security

Sections: `../data/aisvs/C10.1.md`, `../data/aisvs/C10.2.md`, `../data/aisvs/C10.3.md`, `../data/aisvs/C10.4.md`. Record whether the system is client, server, proxy or several.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C10.1.1 L1 | MCP component sources and verification records | **Verify that** MCP components are obtained only from trusted sources and cryptographically verified. |
| C10.1.2 L2 | MCP server allow-list and enforcement | **Verify that** only allow-listed MCP servers are permitted. |
| C10.1.3 L2 | Local MCP server sandbox profile | **Verify that** locally launched MCP servers run in a least-privilege sandbox with restricted file system, network, and system access. |
| C10.2.1 L1 | MCP server request middleware | **Verify that** MCP servers validate access tokens for each request and do not rely on transport security alone. |
| C10.2.2 L1 | Server OAuth 2.1 claim validation | **Verify that** MCP servers validate the presented access token's issuer, audience, expiration, and scope claims in accordance with OAuth 2.1. |
| C10.2.3 L1 | Storage paths in an MCP OAuth 2.1 resource server | **Verify that** MCP servers acting as OAuth 2.1 resource servers do not store or persist access tokens or user credentials. |
| C10.2.4 L2 | MCP `tools/list` authorization and response filtering | **Verify that** MCP tools/list returns only tools permitted by the requester's authorized scopes, and that list responses vary only by authorization context, never by connection. |
| C10.2.5 L2 | Server invocation handler and argument authorization | **Verify that** MCP servers enforce access control on every tool invocation, validating that the user's access token authorizes both the requested tool and the specific argument values supplied. |
| C10.2.7 L1 | Server token audience and downstream token handling | **Verify that** MCP servers only accept tokens explicitly issued for them, and do not pass tokens issued for other services through to downstream APIs. |
| C10.2.8 L1 | Server uses and integrity checks of `requestState` | **Verify that** MCP servers protect the integrity of `requestState` that influences authorization, resource access, or business logic, and reject state that fails verification. |
| C10.2.9 L2 | Client storage of OAuth credentials and authorization server binding | **Verify that** MCP clients bind persisted OAuth client credentials to the issuing authorization server and do not present them to a different authorization server. |
| C10.2.10 L2 | Server-side consumption of `requestState` | **Verify that** MCP servers enforce single use server-side for `requestState` that must be consumed at most once. |
| C10.3.1 L1 | Remote MCP transport settings | **Verify that** authenticated, encrypted streamable HTTP is used for MCP transport for remote services. |
| C10.3.2 L1 | stdio transport policy | **Verify that** stdio transport is permitted only in controlled local environments. |
| C10.3.3 L1 | Origin and Host checks on server HTTP transports | **Verify that** MCP servers validate both the Origin header and the Host header independently on all HTTP-based transports to prevent DNS rebinding attacks. |
| C10.3.4 L2 | Client protocol negotiation and retry logic | **Verify that** MCP clients enforce a minimum acceptable protocol version and do not retry with, or fall back to, a protocol version or legacy handshake below that minimum. |
| C10.3.5 L3 | MCP client-server mTLS or DPoP token binding | **Verify that** access tokens between the MCP client and server are sender-constrained using mTLS or DPoP. |
| C10.3.6 L2 | Intermediary policy and protocol version checks | **Verify that** MCP intermediaries enforcing policy on mirrored request headers confirm that the protocol version indicates a revision requiring header and body validation before trusting those headers. |
| C10.4.1 L1 | Declared schemas and validation of `tools/list` and `tools/call` responses | **Verify that** MCP tools/list and tools/call responses are validated against their declared schemas before being injected into the model context. |
| C10.4.2 L1 | Screening of `tools/list` and `tools/call` responses | **Verify that** MCP tools/list and tools/call responses are screened for indirect prompt injection before being injected into the model context. |
| C10.4.3 L1 | Server function-call handling | **Verify that** MCP servers reject unrecognized or oversized parameters in function calls. |
| C10.4.4 L2 | Schema validator settings and handlers on MCP servers | **Verify that** all MCP servers enforce strict schema validation. |
| C10.4.5 L2 | Payload size limits on all MCP transports | **Verify that** all MCP transports enforce maximum payload size limits. |
| C10.4.6 L2 | Tool-response signatures, nonces, timestamps and replay detection support | **Verify that** MCP servers sign tool responses with a unique nonce and timestamp so MCP clients can detect replay attempts. |
| C10.4.7 L2 | Client installation flow for a local server | **Verify that** MCP clients present users with explicit consent dialogue and cancellation options upon installation of a local MCP server. |
| C10.4.8 L3 | Client tool definition snapshots and re-approval gate | **Verify that** MCP clients maintain a snapshot of tool definitions and that any change to a tool definition triggers re-approval before the modified tool can be invoked. |
| C10.4.9 L2 | Proxy authorization for each requesting client under a shared upstream OAuth client identity | **Verify that** MCP proxy servers using a shared upstream OAuth client identity do not allow a requesting MCP client to inherit authorization established for a different MCP client. |
| C10.4.10 L2 | Client endpoint binding and re-approval workflow | **Verify that** MCP clients bind each approved MCP server's granted consent and authorization to the connection endpoint approved for that server, and require user re-approval before any further interaction once that endpoint changes. |
| C10.4.11 L1 | Client checks of mirrored-header annotations | **Verify that** MCP clients reject tool definitions containing invalid mirrored-header annotations, excluding the affected tool rather than the entire tool list. |
| C10.4.12 L2 | Server decoding and comparison of mirrored request headers | **Verify that** MCP servers reject requests where mirrored request headers do not match the corresponding request body values, after decoding any encoded header values. |
| C10.4.13 L2 | Schema validator resource bounds, such as depth, element count or time limits | **Verify that** MCP implementations apply resource bounds to schema validation, such as a maximum schema depth, a cap on the total number of nested schema elements, or a per-validation time budget. |
| C10.4.14 L1 | JSON Schema `$ref` resolver settings and external address policy | **Verify that** MCP implementations do not automatically dereference JSON Schema `$ref` values that resolve to network URIs, and that any opt-in external resolution is disabled by default and rejects loopback, link-local, and private network addresses. |
| C10.4.15 L2 | Schema validation error handling for external `$ref` | **Verify that** MCP implementations reject schemas that fail to validate due to an unresolved external `$ref` rather than treating them as permissive. |
| C10.4.16 L2 | Client and intermediary response caches | **Verify that** MCP clients and intermediaries reuse cached responses marked with a private cache scope only within the authorization context that produced them, and do not cache results of multi round-trip requests. |
| C10.4.17 L2 | Server cache-scope metadata for cacheable results | **Verify that** MCP servers mark cacheable results containing user-specific or authorization-filtered data with a private cache scope. |
| C10.4.18 L2 | Server form-mode prompts and URL-mode user binding | **Verify that** MCP servers do not use form-mode elicitation to request secrets or payment credentials, and that in URL-mode elicitation the user completing the flow is the same user who initiated it. |
| C10.4.19 L1 | Server-issued URL-mode elicitation URLs | **Verify that** MCP servers exclude end-user credentials and personal data from URL-mode elicitation URLs, and do not issue URLs that are pre-authenticated to a protected resource. |
| C10.4.20 L2 | Client URL-mode consent display and fetch settings | **Verify that** MCP clients require explicit user consent and display the full URL before opening any URL-mode elicitation target, and do not pre-fetch the URL or its metadata. |
| C10.4.21 L2 | Client isolation of URL-mode elicitation pages | **Verify that** MCP clients open URL-mode elicitation targets so that neither the client nor the model can observe the page contents or the user's input. |

### C11 Adversarial Robustness

Sections: `../data/aisvs/C11.1.md`, `../data/aisvs/C11.2.md`, `../data/aisvs/C11.3.md`, `../data/aisvs/C11.4.md`. Results must name the model version they were measured on.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C11.1.1 L1 | Training or fine-tuning records and model documentation | **Verify that** the model has undergone alignment and safety training or fine-tuning to prevent the model from generating disallowed content categories. |
| C11.1.2 L1 | Alignment suite version history and run records | **Verify that** a version-controlled alignment test suite is run on every model update or release. |
| C11.1.3 L1 | Model evaluation coverage by modality | **Verify that** models are evaluated against known adversarial attack techniques relevant to their modality. |
| C11.1.4 L2 | Model hardening records or provider evidence | **Verify that** models are hardened against adversarial inputs. |
| C11.1.5 L3 | Automated harmful-content evaluator and threshold | **Verify that** an automated evaluator measures harmful-content rate and flags regressions beyond a defined threshold. |
| C11.1.6 L2 | Adversarial evaluation and baseline report | **Verify that** adversarial evaluation results are reported alongside results for the same tasks, scored the same way, with no attack applied. |
| C11.2.1 L1 | Inference response fields and filtering | **Verify that** model-inferred sensitive attributes are not directly returned in outputs. |
| C11.2.2 L1 | Inference endpoint rate limits and extraction threat model | **Verify that** inference endpoints enforce per-principal and global rate limits sized to the extraction threat model, and not solely as a generic API throttle. |
| C11.2.3 L2 | Model output calibration and evaluation | **Verify that** model outputs are calibrated to reduce overconfident predictions. |
| C11.2.4 L2 | Optimization settings for training on sensitive datasets | **Verify that** training on sensitive datasets employs differentially-private optimization. |
| C11.2.5 L3 | Membership-inference simulation results on evaluated data | **Verify that** membership-inference attack simulations demonstrate that attack accuracy does not exceed random guessing on evaluated data. |
| C11.3.1 L1 | Query-pattern analysis and extraction detector | **Verify that** query-pattern analysis feeds an extraction-attempt detector. |
| C11.3.2 L2 | Backend output handling and external response policy | **Verify that** raw model outputs are not directly exposed beyond the application backend, and that externally visible responses are calibrated to the extraction risk level. |
| C11.3.3 L3 | Model watermark or fingerprint and verification records | **Verify that** model watermarking or fingerprinting techniques are applied so that unauthorized copies can be identified. |
| C11.3.4 L3 | Extraction detection and the response it triggers | **Verify that** detection of suspected extraction triggers response measures. |
| C11.3.5 L2 | Inference endpoint policy for caller sampling and decoding parameters | **Verify that** inference endpoints constrain sampling and decoding parameters supplied by untrusted callers (e.g., temperature, top-k, top-p, logit bias, candidate/n count) to server-side approved ranges and defaults, rejecting out-of-policy values. |
| C11.4.1 L2 | Anomaly detection call sites before inference | **Verify that** inputs from external or untrusted sources pass through anomaly detection before model inference. |
| C11.4.2 L2 | Anomaly gating rules and outcomes | **Verify that** inputs flagged as anomalous trigger gating actions. |
| C11.4.3 L3 | Safety violation feedback pipeline controls | **Verify that** the safety violation feedback pipeline includes poisoning detection and human review gates to prevent adversarial manipulation of the improvement mechanism. |

### C12 Monitoring, Logging & Anomaly Detection

Sections: `../data/aisvs/C12.1.md`, `../data/aisvs/C12.2.md`, `../data/aisvs/C12.3.md`, `../data/aisvs/C12.4.md`, `../data/aisvs/C12.5.md`. Ask for sample log entries, not only logging code.

| Requirement | Inspect for evidence | Pinned requirement text |
|---|---|---|
| C12.1.1 L1 | AI interaction log schema and redacted records | **Verify that** AI interactions are logged with session context and AI-specific telemetry. |
| C12.1.2 L2 | Safety-filter and policy decision log samples | **Verify that** safety filtering and policy decisions are logged with sufficient detail to support audit, debugging, and forensic analysis of content moderation systems. |
| C12.1.3 L2 | Inference log schema and redacted entries | **Verify that** log entries for AI inference events follow a structured, interoperable schema that includes at least the model identifier, token usage (input and output), provider name, and operation type. |
| C12.1.4 L2 | Redacted RAG retrieval log entries | **Verify that** RAG pipeline retrieval events are logged, including the query, documents retrieved, and knowledge source. |
| C12.2.1 L1 | Detection and alert coverage for known jailbreak patterns, injection attempts and adversarial inputs | **Verify that** the system detects and alerts on known jailbreak patterns, prompt injection attempts, and adversarial inputs. |
| C12.2.2 L2 | Conversation behavior anomaly detector | **Verify that** behavioral anomaly detection identifies unusual conversation patterns, excessive retry attempts, or probing behaviors. |
| C12.2.3 L2 | Custom rules for coordinated jailbreaks, prompt injection and system prompt extraction | **Verify that** custom rules detect AI-specific threat patterns for coordinated jailbreak attempts, prompt injection, and system prompt extraction attempts. |
| C12.2.4 L2 | Extraction alert samples | **Verify that** extraction-alert events include offending query metadata to support investigation. |
| C12.2.5 L2 | Token usage attribution schema and records | **Verify that** token usage is tracked at granular attribution levels including per user, per session, per feature endpoint, and per team or workspace. |
| C12.2.6 L3 | LLM API traffic monitoring rules and records | **Verify that** LLM API traffic is monitored for covert-channel indicators and communication signatures to identify malware and command-and-control (C2) activity. |
| C12.3.1 L1 | Input drift monitor scope and method validation | **Verify that** data drift detection monitors input distribution changes that may impact model performance, using statistically validated methods matched to the input data type (e.g., KS test or PSI for tabular numeric features, embedding-distance metrics for text or image). |
| C12.3.2 L2 | Hallucination monitor categories and flags | **Verify that** hallucination detection monitors identify and flag model outputs that contain factually incorrect, inconsistent, or fabricated information. |
| C12.3.3 L2 | Hallucination rate time-series metrics | **Verify that** hallucination rates are tracked as continuous time-series metrics to enable trend analysis and detection of sustained model degradation. |
| C12.3.4 L3 | Behavior monitoring rules and drift baselines | **Verify that** unexplained behavioral shifts are distinguished from gradual, expected operational drift. |
| C12.4.1 L2 | Autonomous action trigger logic and assessments | **Verify that** autonomous action triggers include proactive behavior-pattern analysis, security evaluation, and threat-landscape assessment. |
| C12.4.2 L2 | Audit log for security-critical proactive actions | **Verify that** audit logs capture security-critical proactive actions, including approver identity, timestamp, action parameters, and decision outcomes. |
| C12.4.3 L2 | Kill-switch and override audit records | **Verify that** kill-switch activations and override commands are logged. |
| C12.5.1 L1 | Dataset lineage records | **Verify that** dataset lineage records each dataset and its components, including all transformations, augmentations, and merges. |
| C12.5.2 L1 | Labeling activity logs | **Verify that** all labeling activities are recorded in logs. |
| C12.5.3 L2 | Model change audit records and immutability controls | **Verify that** all model changes generate immutable audit records. |
| C12.5.4 L2 | Document ingestion and tag creation | **Verify that** every ingested document is tagged at write time with source, writer identity, and timestamp. |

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

In a separate **AISVS section guidance** section, record confirmed gaps in unnumbered guidance for the assessed system. Cite the section, the affected component and supporting evidence. Include missing protection for sensitive workloads under C4.1 and missing trusted approval under C9.2 where applicable. Use only numbered requirements in the verification totals.

## References

- [OWASP AISVS](https://github.com/OWASP/AISVS), version 1.01; bundled section files and index in `../data/aisvs/`
- [OWASP ASVS](https://owasp.org/projects/asvs), for the general application requirements AISVS assumes


## Attribution and license

This play incorporates the numbered requirements from [OWASP AISVS 1.01](https://github.com/OWASP/AISVS/tree/3ae3af45c363467b8ad823ef79219236e67ca22f/1.01/en), copyright © 2025–2026 The AISVS Project. The requirement wording is reproduced verbatim. This play adds inspection guidance, applicability rules and reporting instructions.

This play is licensed under [Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/).

SPDX-License-Identifier: CC-BY-SA-4.0
