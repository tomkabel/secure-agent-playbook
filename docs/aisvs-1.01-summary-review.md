# AISVS 1.01 play summary review

This ledger compares every requirement in the [AI Security Verification play](../plugins/ai-security-skills/plays/ai-security-verification.md) at baseline `2e82655c1d306db745a3e9ca354a276d5247315b` against the [OWASP AISVS 1.01 English source](https://github.com/OWASP/AISVS/tree/3ae3af45c363467b8ad823ef79219236e67ca22f/1.01/en). The change list for [issue #26](https://github.com/tomkabel/secure-agent-playbook/issues/26) is in the verdict and correction columns.

Regenerating the source with `scripts/extract_aisvs_sections.py` from the pinned commit produces 44 section files and an index identical byte for byte to both copies under `data/aisvs/` and `plugins/ai-security-skills/data/aisvs/`. Section links below point to the root copy. The source lists 213 active requirements, with 57 L1, 110 L2 and 46 L3. C10.2.6 is retired and excluded. The named baseline commit above has 98 per-requirement checklist rows, counted from table rows that begin with a requirement ID. The revised play pairs every requirement’s pinned wording with a separate inspection guide, so verdicts use the complete requirement. It also clarifies when a missing component may justify `N/A` and carries the C9.2 section's trusted approval guidance alongside the individual requirements.

- **Corrected (152)** means the baseline warning omitted or changed a binding condition.
- **Split (53)** means the grouped warning preserved the condition and now has its own row.
- **Retained (8)** means the individual warning preserved the condition and needed only wording or evidence edits.

The failure conditions describe evidence that establishes an unmet requirement. Apply the play's `Not tested` rule when access or evidence is inconclusive. This ledger reviews summary wording and does not record results for a system.

## C1 Training Data Integrity & Traceability

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C1.1.1 | 1 | [C1.1](../data/aisvs/C1.1.md) | Corrected | Covers every training feature, attribute and field, regardless of how it enters the dataset. |
| C1.1.2 | 2 | [C1.1](../data/aisvs/C1.1.md) | Corrected | Restores inventory currency and coverage of every training-data source. |
| C1.1.3 | 2 | [C1.1](../data/aisvs/C1.1.md) | Corrected | Separates integrity protection in storage and transfer from the monitoring control in C1.1.4. |
| C1.1.4 | 2 | [C1.1](../data/aisvs/C1.1.md) | Corrected | Requires monitoring for unauthorized modification or corruption as a distinct obligation. |
| C1.1.5 | 3 | [C1.1](../data/aisvs/C1.1.md) | Corrected | Restores attribution of use and identification of unauthorized use. |
| C1.2.1 | 1 | [C1.2](../data/aisvs/C1.2.md) | Split | Distinguishes annotation permissions from integrity and confidentiality. |
| C1.2.2 | 2 | [C1.2](../data/aisvs/C1.2.md) | Split | Keeps cryptographic integrity specific to labeling artifacts. |
| C1.2.3 | 2 | [C1.2](../data/aisvs/C1.2.md) | Corrected | Restores timing and coverage of every labeling artifact, with all three permitted safeguards. |
| C1.3.1 | 2 | [C1.3](../data/aisvs/C1.3.md) | Corrected | Restores unintentional corruption and removes a requirement to act on detection results. |
| C1.3.2 | 2 | [C1.3](../data/aisvs/C1.3.md) | Split | Keeps both confidence thresholds and consistency checks for automatic labels. |
| C1.3.3 | 2 | [C1.3](../data/aisvs/C1.3.md) | Split | Keeps the bias evaluation tied to models used in security decisions. |
| C1.3.4 | 2 | [C1.3](../data/aisvs/C1.3.md) | Split | Keeps detection and removal before training. |
| C1.3.5 | 3 | [C1.3](../data/aisvs/C1.3.md) | Split | Keeps defenses against clean-label poisoning distinct from general poisoning detection. |

## C2 Input Validation

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C2.1.1 | 1 | [C2.1](../data/aisvs/C2.1.md) | Split | Preserves both preprocessing boundaries. |
| C2.1.2 | 1 | [C2.1](../data/aisvs/C2.1.md) | Corrected | Identifies the listed mitigations as alternatives within the detection and mitigation requirement. |
| C2.1.3 | 1 | [C2.1](../data/aisvs/C2.1.md) | Corrected | Restores the untrusted treatment of all steering inputs, as well as screening and blocking. |
| C2.1.4 | 1 | [C2.1](../data/aisvs/C2.1.md) | Corrected | Requires rejection for all over-limit inputs, including other non-rejecting handling. |
| C2.1.5 | 1 | [C2.1](../data/aisvs/C2.1.md) | Retained | Already requires an allow-list for every input derived from supported languages and use cases. |
| C2.1.6 | 2 | [C2.1](../data/aisvs/C2.1.md) | Corrected | Restores priority of both system and developer instructions after user instructions are processed. |
| C2.1.7 | 2 | [C2.1](../data/aisvs/C2.1.md) | Corrected | Restores literal encoding of reserved special tokens and protection of the model context. |
| C2.1.8 | 3 | [C2.1](../data/aisvs/C2.1.md) | Corrected | Covers many-shot pattern detection without tying scope to a single example input. |
| C2.2.1 | 1 | [C2.2](../data/aisvs/C2.2.md) | Corrected | Restores configurable thresholds and rejection or sanitization before model context. |
| C2.2.2 | 1 | [C2.2](../data/aisvs/C2.2.md) | Split | Separates evaluation for unsupported languages from prompt scoring. |
| C2.2.3 | 2 | [C2.2](../data/aisvs/C2.2.md) | Split | Preserves the non-text screening scope and categories. |
| C2.2.4 | 3 | [C2.2](../data/aisvs/C2.2.md) | Split | Preserves the obligation to detect and block coordinated attacks across modalities. |

## C3 Model Lifecycle Management & Change Control

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C3.1.1 | 1 | [C3.1](../data/aisvs/C3.1.md) | Retained | Already covers registry inventory of deployed artifacts and their origins. |
| C3.1.2 | 2 | [C3.1](../data/aisvs/C3.1.md) | Split | Keeps signing by authorized entities distinct from signature checks. |
| C3.1.3 | 2 | [C3.1](../data/aisvs/C3.1.md) | Split | Keeps the baseline requirement for verification at both deployment admission and load. |
| C3.2.1 | 1 | [C3.2](../data/aisvs/C3.2.md) | Split | Separates automated pre-deployment testing from change-specific evaluations. |
| C3.2.2 | 2 | [C3.2](../data/aisvs/C3.2.md) | Corrected | Restores the post-training quantization trigger and pre-deployment timing. |
| C3.2.3 | 3 | [C3.2](../data/aisvs/C3.2.md) | Split | Keeps every provider-change trigger and the before-continued-use timing. |
| C3.3.1 | 2 | [C3.3](../data/aisvs/C3.3.md) | Corrected | Restores production rollout mechanisms alongside automated rollback triggers. |
| C3.3.2 | 2 | [C3.3](../data/aisvs/C3.3.md) | Corrected | Keeps complete model state in scope beyond named examples. |
| C3.3.3 | 2 | [C3.3](../data/aisvs/C3.3.md) | Corrected | Restores runtime state isolation and limits the comparison to versions running in parallel. |
| C3.4.1 | 1 | [C3.4](../data/aisvs/C3.4.md) | Corrected | Applies separation of AI-specific runtime components to every environment boundary. Development, staging and production are examples. |
| C3.4.2 | 2 | [C3.4](../data/aisvs/C3.4.md) | Corrected | Includes fine-tuning and isolation of the environments, beyond one-way reachability of training jobs. |
| C3.5.1 | 2 | [C3.5](../data/aisvs/C3.5.md) | Corrected | Restores all RLHF models and integrity verification before training use. |
| C3.5.2 | 3 | [C3.5](../data/aisvs/C3.5.md) | Corrected | Restores automation, stage scope and reward-model over-optimization. |
| C3.5.3 | 3 | [C3.5](../data/aisvs/C3.5.md) | Corrected | Specifies handoff integrity of each stage output and its timing. |
| C3.5.4 | 3 | [C3.5](../data/aisvs/C3.5.md) | Split | Keeps registrations distinct for fine-tuning checkpoints. |

## C4 Infrastructure, Configuration & Deployment Security

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C4.1.1 | 1 | [C4.1](../data/aisvs/C4.1.md) | Corrected | Judges isolated sandbox execution without making a particular sandbox layout mandatory. |
| C4.1.2 | 1 | [C4.1](../data/aisvs/C4.1.md) | Retained | Preserves explicit permitted formats and their safety during deserialization. |
| C4.1.3 | 3 | [C4.1](../data/aisvs/C4.1.md) | Corrected | Restores the tamper-free execution environment assurance provided by pre-load attestation. |
| C4.1.4 | 3 | [C4.1](../data/aisvs/C4.1.md) | Corrected | Restores the confidential-inference subject and the required isolation mechanism. |
| C4.2.1 | 2 | [C4.2](../data/aisvs/C4.2.md) | Split | Keeps all three GPU firmware checks and boot-time attestation. |
| C4.2.2 | 3 | [C4.2](../data/aisvs/C4.2.md) | Corrected | Applies within a TEE and restores the checks for hardware-enforced isolation, memory encryption and integrity protection. |
| C4.2.3 | 3 | [C4.2](../data/aisvs/C4.2.md) | Split | Keeps per-workload hardware attestation distinct from firmware attestation. |
| C4.2.4 | 3 | [C4.2](../data/aisvs/C4.2.md) | Corrected | Restores isolation between workloads as well as partitioning and job-to-job sanitization. |
| C4.2.5 | 3 | [C4.2](../data/aisvs/C4.2.md) | Split | Retains both independent interconnect restrictions. |
| C4.3.1 | 1 | [C4.3](../data/aisvs/C4.3.md) | Corrected | Restores strong authentication to central infrastructure beyond weak or shared credential examples. |
| C4.3.2 | 2 | [C4.3](../data/aisvs/C4.3.md) | Corrected | Retains cryptographic signing at packaging and on-device signature or checksum validation. An authenticated source for the expected checksum is useful guidance and is outside the numbered requirement. |
| C4.3.3 | 3 | [C4.3](../data/aisvs/C4.3.md) | Corrected | Applies all three required runtime isolation boundaries to in-scope edge and distributed deployments, including runtimes that are not on a device. |
| C4.3.4 | 3 | [C4.3](../data/aisvs/C4.3.md) | Corrected | Restores sensitive parameters and the local storage scope. |
| C4.3.5 | 3 | [C4.3](../data/aisvs/C4.3.md) | Corrected | Restores coverage of packaged models and protection against direct extraction from the package or filesystem. |

## C5 Access Control & Identity for AI Components & Users

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C5.1.1 | 3 | [C5.1](../data/aisvs/C5.1.md) | Split | Keeps step-up authentication scoped to high-risk operations, distinct from agent identity. |
| C5.1.2 | 3 | [C5.1](../data/aisvs/C5.1.md) | Corrected | Restores signed tokens and the federated or multi-system deployment scope. |
| C5.2.1 | 2 | [C5.2](../data/aisvs/C5.2.md) | Corrected | Restores explicit allow-lists in addition to default deny on every AI resource. |
| C5.2.2 | 2 | [C5.2](../data/aisvs/C5.2.md) | Corrected | Covers end-user authorization at each retrieval and assembly stage even where a different control already exists. |
| C5.2.3 | 2 | [C5.2](../data/aisvs/C5.2.md) | Corrected | Specifies that sensitive data retrieval uses a retrieval pipeline to prevent permanent storage in the model. |
| C5.2.4 | 2 | [C5.2](../data/aisvs/C5.2.md) | Corrected | Restores the explicit post-inference filtering mechanism. |
| C5.2.5 | 2 | [C5.2](../data/aisvs/C5.2.md) | Corrected | Checks that the policy decision point is isolated from the agent, including control of its policy configuration, beyond checking where it runs. |
| C5.2.6 | 3 | [C5.2](../data/aisvs/C5.2.md) | Retained | Preserves all three binding requirements and leaves recommended Zero Standing Privilege advisory. |
| C5.2.7 | 3 | [C5.2](../data/aisvs/C5.2.md) | Corrected | Covers downstream resources broadly and treats the named resources as examples. |
| C5.3.1 | 2 | [C5.3](../data/aisvs/C5.3.md) | Split | Distinguishes tenant isolation in shared model serving from isolation of shared compute. |
| C5.3.2 | 3 | [C5.3](../data/aisvs/C5.3.md) | Split | Uses the required shared-compute isolation objective without mandating illustrative mechanisms. |

## C6 Supply Chain Security for Models

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C6.1.1 | 1 | [C6.1](../data/aisvs/C6.1.md) | Split | Keeps pre-import model scans distinct from approved download sources. |
| C6.1.2 | 1 | [C6.1](../data/aisvs/C6.1.md) | Split | Preserves the approved-source restriction for each named artifact type. |
| C6.1.3 | 2 | [C6.1](../data/aisvs/C6.1.md) | Corrected | Requires verifiability for every third-party model artifact without mandating one mechanism or download pattern. |
| C6.1.4 | 2 | [C6.1](../data/aisvs/C6.1.md) | Retained | Already gates promotion to any non-development environment on passing a behavioral acceptance suite. |
| C6.2.1 | 1 | [C6.2](../data/aisvs/C6.2.md) | Corrected | Restores publication per artifact and version control of the BOM. |
| C6.2.2 | 2 | [C6.2](../data/aisvs/C6.2.md) | Corrected | Restores the cryptographic signature and its pre-deployment timing. |
| C6.2.3 | 2 | [C6.2](../data/aisvs/C6.2.md) | Split | Keeps build-failing completeness checks distinct from publication and signatures. |

## C7 Model Behavior, Output Control & Safety Assurance

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C7.1.1 | 1 | [C7.1](../data/aisvs/C7.1.md) | Corrected | Restores the defined schema for all outputs and explicit rejection of mismatches. |
| C7.1.2 | 1 | [C7.1](../data/aisvs/C7.1.md) | Split | Keeps both independent bounds on model-generated output. |
| C7.1.3 | 2 | [C7.1](../data/aisvs/C7.1.md) | Retained | Already covers refusal, reported failure and unreadable responses when AI governs an action. |
| C7.2.1 | 2 | [C7.2](../data/aisvs/C7.2.md) | Split | Keeps reliability estimation distinct from threshold enforcement. |
| C7.2.2 | 2 | [C7.2](../data/aisvs/C7.2.md) | Corrected | Restores the defined threshold, automation and the permitted fallback message. |
| C7.2.3 | 3 | [C7.2](../data/aisvs/C7.2.md) | Split | Preserves the policy-defined high-risk trigger and additional verification. |
| C7.3.1 | 1 | [C7.3](../data/aisvs/C7.3.md) | Corrected | Restores the automated classifier and defined harmful content categories for every response. |
| C7.3.2 | 2 | [C7.3](../data/aisvs/C7.3.md) | Corrected | Distinguishes leakage filtering from harmful-content classification. |
| C7.3.3 | 2 | [C7.3](../data/aisvs/C7.3.md) | Retained | Already forbids output-triggered outbound requests without requiring a particular safeguard. |
| C7.3.4 | 3 | [C7.3](../data/aisvs/C7.3.md) | Corrected | Restores encoded content and checks on all named output representations without imposing blocking. |
| C7.4.1 | 1 | [C7.4](../data/aisvs/C7.4.md) | Split | Keeps RAG attribution to source documents distinct from provenance generation and claim tracing. |
| C7.4.2 | 1 | [C7.4](../data/aisvs/C7.4.md) | Corrected | Restores retrieval metadata as the required source of attribution. |
| C7.4.3 | 2 | [C7.4](../data/aisvs/C7.4.md) | Split | Keeps claim-level traceability to the retrieved chunk. |
| C7.4.4 | 3 | [C7.4](../data/aisvs/C7.4.md) | Corrected | Restores the watermark's AI provenance purpose. |

## C8 Memory, Embeddings & Vector Database Security

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C8.1.1 | 1 | [C8.1](../data/aisvs/C8.1.md) | Corrected | Restores uniqueness per tenant as well as protection against cross-tenant collisions. |
| C8.1.2 | 2 | [C8.1](../data/aisvs/C8.1.md) | Retained | Already covers document tag immutability after the initial write. |
| C8.1.3 | 2 | [C8.1](../data/aisvs/C8.1.md) | Split | Separates enforcement of retrieval constraints from identifier construction. |
| C8.2.1 | 1 | [C8.2](../data/aisvs/C8.2.md) | Corrected | Restores detection timing and all three permitted treatments. |
| C8.2.2 | 2 | [C8.2](../data/aisvs/C8.2.md) | Corrected | Requires both flagging and quarantine before production indexing. |
| C8.2.3 | 2 | [C8.2](../data/aisvs/C8.2.md) | Split | Keeps reachability, source validation and trust scope of writes distinct from contradiction checks. |
| C8.2.4 | 3 | [C8.2](../data/aisvs/C8.2.md) | Corrected | Restores the pre-vectorization deadline for detecting content crafted to manipulate retrieval and rejecting or quarantining it. |
| C8.2.5 | 3 | [C8.2](../data/aisvs/C8.2.md) | Corrected | Restores checks of new writes against stored content as well as conflict alerts. |
| C8.3.1 | 2 | [C8.3](../data/aisvs/C8.3.md) | Split | Keeps expired vectors distinct from retained quarantined content. |
| C8.3.2 | 2 | [C8.3](../data/aisvs/C8.3.md) | Split | Keeps resetability distinct from filtering and quarantine. |
| C8.3.3 | 3 | [C8.3](../data/aisvs/C8.3.md) | Corrected | Preserves both retention and exclusion from every retrieval path. |

## C9 Orchestration & Agentic Security

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C9.1.1 | 1 | [C9.1](../data/aisvs/C9.1.md) | Split | Keeps per-tool quotas and timeouts enforced by the runtime. |
| C9.1.2 | 1 | [C9.1](../data/aisvs/C9.1.md) | Corrected | Keeps runtime enforcement and makes clear that depth, token and spend budgets are examples. |
| C9.1.3 | 2 | [C9.1](../data/aisvs/C9.1.md) | Split | Separates the swarm-wide stop from model inference and kill-switch command isolation. |
| C9.2.1 | 1 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Restores explicit human approval and the agent runtime's duty to block pending verification. |
| C9.2.2 | 2 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Restores complete canonicalized parameters and distinguishes unsafe transformations from canonicalization. |
| C9.2.3 | 2 | [C9.2](../data/aisvs/C9.2.md) | Split | Keeps trusted reversibility classification for each high-impact action as a separate requirement. |
| C9.2.4 | 2 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Preserves the three runtime enforcement alternatives. The play records trusted approval separately under the section guidance and C9.2.1. |
| C9.2.5 | 2 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Restores runtime enforcement and protection of self-modification boundaries from change or evasion by the agent. |
| C9.2.6 | 2 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Restores planned actions, pre-execution timing and deterministic gate as independent of AI review. |
| C9.2.7 | 2 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Extends review protection to adversarial manipulation, including prompt injection. |
| C9.2.8 | 3 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Restores cryptographic binding and rejection when a bound value changes or the nonce is reused. |
| C9.2.9 | 3 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Includes all approval-issuing credentials as well as key material and their isolation from the runtime. |
| C9.2.10 | 3 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Requires the highest-impact classification and an independent chain definition, including multi-agent chains. |
| C9.2.11 | 3 | [C9.2](../data/aisvs/C9.2.md) | Corrected | Makes the cumulative highest-impact rule binding on the new approval. |
| C9.3.1 | 1 | [C9.3](../data/aisvs/C9.3.md) | Corrected | Restores per-tool or plugin least-privilege sandboxing or equivalent isolation from model operations. |
| C9.3.2 | 1 | [C9.3](../data/aisvs/C9.3.md) | Corrected | Requires validation of tool outputs specifically against schemas. |
| C9.3.3 | 2 | [C9.3](../data/aisvs/C9.3.md) | Split | Keeps manifest declarations distinct from enforcement. |
| C9.3.4 | 2 | [C9.3](../data/aisvs/C9.3.md) | Split | Keeps runtime enforcement specific to the controls declared in manifests. |
| C9.3.5 | 2 | [C9.3](../data/aisvs/C9.3.md) | Corrected | Applies to all components processing untrusted data and includes indirect unauthorized invocations. |
| C9.3.6 | 2 | [C9.3](../data/aisvs/C9.3.md) | Corrected | Restores architectural separation of untrusted tool output processing from agent operations beyond tool calls. |
| C9.3.7 | 2 | [C9.3](../data/aisvs/C9.3.md) | Corrected | Makes approval explicit for the allow-list or registry used to check external resources named in model output. The check precedes installation or invocation. |
| C9.3.8 | 3 | [C9.3](../data/aisvs/C9.3.md) | Split | Keeps automatic containment of affected tools distinct from policy enforcement. |
| C9.3.9 | 2 | [C9.3](../data/aisvs/C9.3.md) | Corrected | Keeps the boundary on agent-writable state and object names in reachable services. |
| C9.4.1 | 2 | [C9.4](../data/aisvs/C9.4.md) | Corrected | Restores downstream authentication as a first-class principal. |
| C9.4.2 | 2 | [C9.4](../data/aisvs/C9.4.md) | Corrected | Makes non-repudiation an explicit outcome of the cryptographic execution-chain binding. |
| C9.4.3 | 3 | [C9.4](../data/aisvs/C9.4.md) | Corrected | Requires actual rotation on a schedule as well as the schedule itself. |
| C9.4.4 | 3 | [C9.4](../data/aisvs/C9.4.md) | Corrected | Keeps integrity protection specific to state persisted between invocations. |
| C9.5.1 | 2 | [C9.5](../data/aisvs/C9.5.md) | Corrected | Restores fine-grained runtime authorization over both allowed tools and allowed parameter values. |
| C9.5.2 | 2 | [C9.5](../data/aisvs/C9.5.md) | Corrected | Keeps this token requirement tied to acting on a user's behalf and checking every downstream call. |
| C9.5.3 | 2 | [C9.5](../data/aisvs/C9.5.md) | Corrected | Restores mandatory application or policy-engine enforcement of all decisions. |
| C9.5.4 | 2 | [C9.5](../data/aisvs/C9.5.md) | Corrected | Narrows the baseline’s any-secret predicate to the secrets and credentials the agent requires at runtime and keeps them outside model-visible surfaces. |
| C9.5.5 | 2 | [C9.5](../data/aisvs/C9.5.md) | Corrected | Requires explicit authorization for inter-agent task delegation beyond instances of completely open delegation. |
| C9.5.6 | 3 | [C9.5](../data/aisvs/C9.5.md) | Corrected | Restores reevaluation of current backend policy on each privileged action in a long-running session. |
| C9.5.7 | 2 | [C9.5](../data/aisvs/C9.5.md) | Split | Keeps the delegator's current authority as the delegation ceiling. |
| C9.6.1 | 1 | [C9.6](../data/aisvs/C9.6.md) | Corrected | Restores immediate manual halt of both inference and outputs. |
| C9.6.2 | 2 | [C9.6](../data/aisvs/C9.6.md) | Corrected | Fails when the action can still execute after the defined time expires without human approval granted within that time window. Late approval leaves the original gate unsatisfied. |
| C9.6.3 | 3 | [C9.6](../data/aisvs/C9.6.md) | Corrected | Requires an out-of-band channel as well as runtime isolation. |

## C10 Model Context Protocol (MCP) Security

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C10.1.1 | 1 | [C10.1](../data/aisvs/C10.1.md) | Corrected | Restores trusted sourcing and cryptographic verification of MCP components without requiring version pinning in this row. |
| C10.1.2 | 2 | [C10.1](../data/aisvs/C10.1.md) | Corrected | Treats permitting even one unlisted MCP server as sufficient failure. |
| C10.1.3 | 2 | [C10.1](../data/aisvs/C10.1.md) | Corrected | Restores least privilege and each access boundary for locally launched servers. |
| C10.2.1 | 1 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Requires token validation on every request, preserving coverage when a server checks some routes and leaves another unchecked. |
| C10.2.2 | 1 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Restores all four OAuth 2.1 claim checks in the server failure condition. |
| C10.2.3 | 1 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Limits the storage prohibition to MCP servers acting as OAuth 2.1 resource servers. |
| C10.2.4 | 2 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Requires every listed tool to be within the requester’s authorized scopes and allows list variation only by authorization context, regardless of connection. |
| C10.2.5 | 2 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Restores every call and token authorization for both the tool and specific argument values. |
| C10.2.7 | 1 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Restores the only-accept-explicitly-issued rule and downstream prohibition as separate checks. |
| C10.2.8 | 1 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Restores server-side integrity protection for every named use of request state and rejection on failed verification. |
| C10.2.9 | 2 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Restores the client binding obligation even if no cross-server presentation has yet occurred. |
| C10.2.10 | 2 | [C10.2](../data/aisvs/C10.2.md) | Corrected | Restores server-side enforcement even before observing reuse. |
| C10.3.1 | 1 | [C10.3](../data/aisvs/C10.3.md) | Split | Keeps the authenticated, encrypted streamable HTTP requirement specific to remote transport. |
| C10.3.2 | 1 | [C10.3](../data/aisvs/C10.3.md) | Corrected | Checks whether policy permits stdio outside controlled local environments, including when it has never been used there. |
| C10.3.3 | 1 | [C10.3](../data/aisvs/C10.3.md) | Corrected | Restores independent validation on every HTTP-based transport. |
| C10.3.4 | 2 | [C10.3](../data/aisvs/C10.3.md) | Corrected | Restores minimum version enforcement including retries and legacy handshakes. |
| C10.3.5 | 3 | [C10.3](../data/aisvs/C10.3.md) | Corrected | Requires sender-constraining of client-server access tokens by an allowed mechanism. |
| C10.3.6 | 2 | [C10.3](../data/aisvs/C10.3.md) | Corrected | Restores scope to intermediaries applying policy to mirrored request headers and verification of a revision requiring header/body validation. |
| C10.4.1 | 1 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Specifies the declared schemas and the deadline before model-context insertion. |
| C10.4.2 | 1 | [C10.4](../data/aisvs/C10.4.md) | Split | Keeps indirect injection screening distinct from schema validation, with the same pre-context boundary. |
| C10.4.3 | 1 | [C10.4](../data/aisvs/C10.4.md) | Split | Keeps function call parameter rejection separate from schema and transport controls. |
| C10.4.4 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores strict schema enforcement on every MCP server. |
| C10.4.5 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores enforcement of the maximum on all MCP transports. |
| C10.4.6 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores server signing with the nonce and timestamp for client detection, without imposing client rejection as a separate obligation. |
| C10.4.7 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores the explicit consent dialogue and cancellation options upon local-server installation. |
| C10.4.8 | 3 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores snapshots, every tool-definition change and re-approval before invocation. |
| C10.4.9 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Limits the rule to MCP proxies with a shared upstream OAuth client identity. |
| C10.4.10 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores endpoint binding of both consent and authorization, and gates any further interaction on user re-approval. |
| C10.4.11 | 1 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Keeps the target of rejection precise: definitions with invalid annotations, one affected tool at a time. |
| C10.4.12 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Requires server rejection after decoding encoded header values and comparing them with the body. |
| C10.4.13 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Keeps the baseline examples of depth, size or time limits and accepts other effective resource bounds allowed by the requirement. |
| C10.4.14 | 1 | [C10.4](../data/aisvs/C10.4.md) | Split | Preserves the network URI rule, opt-in default and address exclusions. |
| C10.4.15 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Limits the failure condition to validation failures from unresolved external references. |
| C10.4.16 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores enforcement by clients and intermediaries for private responses and the independent multi-round-trip ban. |
| C10.4.17 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores the server duty to mark cacheable user-specific or authorization-filtered results as private. |
| C10.4.18 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores the payment credential prohibition in form mode and same-user completion in URL mode. |
| C10.4.19 | 1 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Keeps URL content and pre-authentication restrictions separate from same-user binding. |
| C10.4.20 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores explicit consent and full URL display before opening, plus the metadata prefetch prohibition. |
| C10.4.21 | 2 | [C10.4](../data/aisvs/C10.4.md) | Corrected | Restores protection of the user's input as well as page contents from both observers. |

## C11 Adversarial Robustness

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C11.1.1 | 1 | [C11.1](../data/aisvs/C11.1.md) | Corrected | Restores alignment and safety training or fine-tuning for disallowed categories, and applies the general missing-evidence status rule. |
| C11.1.2 | 1 | [C11.1](../data/aisvs/C11.1.md) | Corrected | Restores version control of the suite and execution on updates or releases. |
| C11.1.3 | 1 | [C11.1](../data/aisvs/C11.1.md) | Split | Keeps evaluation of known adversarial techniques relevant to the model modality distinct from regular alignment runs. |
| C11.1.4 | 2 | [C11.1](../data/aisvs/C11.1.md) | Corrected | Distinguishes model hardening from alignment training, without making a specific artifact the control. |
| C11.1.5 | 3 | [C11.1](../data/aisvs/C11.1.md) | Corrected | Restores automated harmful-content rate measurement and threshold-based regression flags. |
| C11.1.6 | 2 | [C11.1](../data/aisvs/C11.1.md) | Corrected | Requires reporting comparable results for the same tasks and scoring with no attack applied. |
| C11.2.1 | 1 | [C11.2](../data/aisvs/C11.2.md) | Corrected | Keeps direct disclosure of model-inferred sensitive attributes distinct from rate limiting. |
| C11.2.2 | 1 | [C11.2](../data/aisvs/C11.2.md) | Split | Keeps both rate limits tied to the extraction threat model. |
| C11.2.3 | 2 | [C11.2](../data/aisvs/C11.2.md) | Corrected | Restores output calibration as the required means of reducing overconfidence. |
| C11.2.4 | 2 | [C11.2](../data/aisvs/C11.2.md) | Corrected | Restores differentially private optimization specifically during sensitive-data training. |
| C11.2.5 | 3 | [C11.2](../data/aisvs/C11.2.md) | Corrected | Requires simulation evidence on evaluated data as well as the random-guessing comparison. |
| C11.3.1 | 1 | [C11.3](../data/aisvs/C11.3.md) | Corrected | Requires query-pattern analysis as input to the detector. |
| C11.3.2 | 2 | [C11.3](../data/aisvs/C11.3.md) | Corrected | Preserves both the backend boundary for raw outputs and extraction-risk calibration. |
| C11.3.3 | 3 | [C11.3](../data/aisvs/C11.3.md) | Corrected | Restores required watermarking or fingerprinting and the unauthorized-copy scope. |
| C11.3.4 | 3 | [C11.3](../data/aisvs/C11.3.md) | Split | Keeps response measures specific to detected suspected extraction. |
| C11.3.5 | 2 | [C11.3](../data/aisvs/C11.3.md) | Corrected | Restores untrusted caller scope, server-approved defaults and rejection of out-of-policy values. |
| C11.4.1 | 2 | [C11.4](../data/aisvs/C11.4.md) | Corrected | Restores external inputs as well as untrusted inputs. |
| C11.4.2 | 2 | [C11.4](../data/aisvs/C11.4.md) | Split | Keeps the anomaly flag and resulting gating action distinct from the detector itself. |
| C11.4.3 | 3 | [C11.4](../data/aisvs/C11.4.md) | Corrected | Preserves poisoning detection and makes human review a gate in the safety violation feedback pipeline. |

## C12 Monitoring, Logging & Anomaly Detection

| ID | Level | Source section | Verdict | Correction or rationale |
|---|---|---|---|---|
| C12.1.1 | 1 | [C12.1](../data/aisvs/C12.1.md) | Corrected | Restores logging of AI interactions as well as both required kinds of context. |
| C12.1.2 | 2 | [C12.1](../data/aisvs/C12.1.md) | Corrected | Restores safety and policy decision coverage and the three purposes used to judge detail. |
| C12.1.3 | 2 | [C12.1](../data/aisvs/C12.1.md) | Corrected | Restores inference specificity and both input and output token counts. |
| C12.1.4 | 2 | [C12.1](../data/aisvs/C12.1.md) | Split | Keeps the RAG retrieval events and all three required log fields. |
| C12.2.1 | 1 | [C12.2](../data/aisvs/C12.2.md) | Corrected | Restores detection and alerting for known jailbreak patterns, prompt injection attempts and adversarial inputs. |
| C12.2.2 | 2 | [C12.2](../data/aisvs/C12.2.md) | Corrected | Requires behavioral anomaly detection without adding an alerting mandate. |
| C12.2.3 | 2 | [C12.2](../data/aisvs/C12.2.md) | Corrected | Restores custom detection for the named coordinated threats and prompt extraction without adding alerting. |
| C12.2.4 | 2 | [C12.2](../data/aisvs/C12.2.md) | Split | Keeps query metadata tied to the extraction-alert events used in investigations. |
| C12.2.5 | 2 | [C12.2](../data/aisvs/C12.2.md) | Corrected | Restores feature endpoint granularity and the team-or-workspace alternative. |
| C12.2.6 | 3 | [C12.2](../data/aisvs/C12.2.md) | Corrected | Requires both covert-channel indicators and communication signatures for malware and command-and-control detection. |
| C12.3.1 | 1 | [C12.3](../data/aisvs/C12.3.md) | Corrected | Restores statistically validated methods for monitoring potentially performance-affecting input distribution changes. |
| C12.3.2 | 2 | [C12.3](../data/aisvs/C12.3.md) | Corrected | Restores identification and flagging across the named factual failure categories. |
| C12.3.3 | 2 | [C12.3](../data/aisvs/C12.3.md) | Corrected | Restores continuous tracking of rates for trends and sustained degradation. |
| C12.3.4 | 3 | [C12.3](../data/aisvs/C12.3.md) | Corrected | Uses unexplained shifts irrespective of how sudden they are. |
| C12.4.1 | 2 | [C12.4](../data/aisvs/C12.4.md) | Split | Keeps all three assessments with the autonomous trigger, distinct from logging. |
| C12.4.2 | 2 | [C12.4](../data/aisvs/C12.4.md) | Corrected | Restores security-critical proactive action scope and approver identity and decision outcome fields. |
| C12.4.3 | 2 | [C12.4](../data/aisvs/C12.4.md) | Split | Preserves logging of both kill-switch activations and override commands. |
| C12.5.1 | 1 | [C12.5](../data/aisvs/C12.5.md) | Corrected | Restores dataset and component coverage and augmentations as well as transformations and merges. |
| C12.5.2 | 1 | [C12.5](../data/aisvs/C12.5.md) | Split | Keeps all labeling activities in scope, independent of dataset lineage and model changes. |
| C12.5.3 | 2 | [C12.5](../data/aisvs/C12.5.md) | Corrected | Restores audit record creation for every model change as well as record immutability. |
| C12.5.4 | 2 | [C12.5](../data/aisvs/C12.5.md) | Corrected | Restores tag assignment at write time for every ingested document. |
