# Play: AI Security Verification (AISVS)

Verify an AI application, model pipeline or agent system against the requirements of the OWASP AI Security Verification Standard (AISVS) 1.01, at a chosen level, and record a status with evidence for each requirement in scope.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Phase 1: scope](#phase-1-scope) · [Status rules](#status-rules) · [Phase 2: chapter checks](#phase-2-chapter-checks) · [Tools](#tools) · [Outside AISVS](#outside-aisvs) · [Verification step](#verification-step) · [Output](#output) · [References](#references)

## Trigger conditions

Use this play when the user asks for an AISVS verification or an AI security requirements check: before a release or audit of an AI feature, or when a customer or assessor asks which AISVS requirements a system meets.

The result is not a certification and not a statement of compliance. It records what the available evidence showed on the date of the check.

## Inputs

- Target level: 1, 2 or 3. Level L puts every requirement of level L or lower in scope. AISVS suggests 1 as the baseline for any AI application, 2 for sensitive business or regulated data or adversarial settings, 3 for high assurance (life safety, critical infrastructure, highly sensitive personal data). Propose one if the user has none.
- System type: hosted model API, self-hosted model, fine-tuned or trained model, RAG, agent, MCP client or server, edge deployment.
- Artefacts: architecture description, application code, infrastructure and runtime configuration, model registry and model cards, AI BOM, dataset records, evaluation results, sample logs and alert rules.

AISVS covers only what is specific to AI. It assumes the application is also verified against ASVS at the same level; say in the report whether that was done.

## Phase 1: scope

1. Name the system, commit, environment and target level.
2. List the components that exist, with the file or document that shows each one.
3. Mark requirements `N/A` only where the component they govern does not exist, and write the reason.

| If the system has no | Usually `N/A` | Check before excluding |
|---|---|---|
| Training or fine-tuning | C1, C3.4.2, C3.5, C12.5.1, C12.5.2 | Feedback loops, embedding model tuning and adapters count as training |
| Self-operated model or accelerators | C4.1.3, C4.1.4, C4.2 | A provider's model is still in scope for C3.2.3, C6.2 and C11; see the provider rule below |
| Edge or on-device inference | C4.3 | Mobile and desktop apps that ship a model |
| Vector store, RAG or agent memory | C8, C7.4.1 to C7.4.3 | Semantic caches and conversation memory |
| Agents or tool calls | Most of C9, C12.4 | C9.1.2, C9.5.3 and C9.6.1 can apply to a plain model call |
| MCP client or server | C10 | Coding agents and IDE integrations in the pipeline |
| Multiple tenants | C5.3, C8.1.1 | Internal teams with separate data can be tenants |

Provider rule: a requirement that the model or platform provider fulfils is not `N/A`. Give it `Pass` on provider evidence that names the model or service in use, otherwise `Not tested`. If the user rules it outside the organisation's control and out of scope, record `N/A` with that reason and who decided.

## Status rules

Give every requirement in scope exactly one status. These are AISVS verification results; in the report, `Fail` is a `Finding` and `Pass` is `No finding`.

| Status | When | Evidence to record |
|---|---|---|
| `Pass` | The control covers every path the requirement names | file:line of the enforcement point, deployed configuration, or test or log output with date and model version |
| `Fail` | The control is absent, bypassable, or covers only some paths | The unprotected path (file:line or configuration), or the search that found no control |
| `N/A` | The governed component does not exist, or the provider rule applies | The reason and what shows it |
| `Not tested` | The evidence was not provided or could not be reached, or the check needs an unauthorized active test | What is missing and who can supply it |

A comment, a policy statement or a verbal "yes" is not enough for `Pass`.

Missing documents: if the requirement asks for the artefact itself (inventory, registry, AI BOM, test suite, classification) and you searched every place it would be kept, or the owner says none exists, record `Fail`. If you were not given access or do not know where it would be kept, record `Not tested`. A document that only describes a control never replaces evidence that the control runs.

## Phase 2: chapter checks

The tables say where to look; they are not the requirement text. Before giving any status, read the section file `data/aisvs/C<x>.<y>.md`, apply its exact wording, and cite the requirement as `v1.01-Cx.y.z`. `data/aisvs/README.md` lists all sections with counts per level. L1, L2 and L3 after the IDs give their level. C10.2.6 was removed from the standard and has no status.

### C1 Training Data Integrity & Traceability

Sections: `data/aisvs/C1.1.md`, `data/aisvs/C1.2.md`, `data/aisvs/C1.3.md`.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C1.1.1 L1 | Feature and column selection in the data pipeline against the stated model purpose | Fields that the purpose does not need reach training | Schema, pipeline code, purpose statement |
| C1.1.2 L2 | Training data inventory | A source used by the pipeline is missing, or has no origin, owner, licence, collection method, use constraints or processing history | Inventory matched to loader configuration |
| C1.1.3 L2, C1.1.4 L2 | Storage and transfer settings, hashes or signatures checked by the training job | Data can change at rest or in transit without the job or a monitor noticing | Bucket policy, checksum verification code, alert rule |
| C1.1.5 L3 | Dataset watermarking and how misuse is detected | No watermark, or no way to detect it | Watermarking step, detection test |
| C1.2.1 L1, C1.2.2 L2, C1.2.3 L2 | Labelling platform roles, integrity of label files, handling of sensitive values in labels | Anyone can create or approve annotations; labelling artefacts are unsigned or unhashed; labels hold sensitive data in clear | Role configuration, signing step, redaction code |
| C1.3.1 L2, C1.3.5 L3 | Poisoning detection in training and fine-tuning jobs, including clean-label attacks | No detection step, or its result does not stop or flag the run | Job definition, detector output |
| C1.3.2 L2, C1.3.3 L2, C1.3.4 L2 | Auto-labelling thresholds, bias evaluation of models used in security decisions, pre-training content filter | Low-confidence labels are accepted; no bias evaluation; disallowed content is not removed | Threshold configuration, evaluation report, filter code |

### C2 Input Validation

Sections: `data/aisvs/C2.1.md`, `data/aisvs/C2.2.md`. Trace every channel that reaches the model: user text, files, retrieved text, tool results, stored memory.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C2.1.1 L1, C2.1.2 L1 | Normalisation before tokenisation or embedding; handling of encoded, invisible and look-alike characters | A channel skips normalisation or smuggling detection | Preprocessing code and its callers, test with zero-width or encoded input |
| C2.1.3 L1 | Injection ruleset or classifier on every input that can steer the model | Any such channel is unscreened, or a flag is only logged and not blocked | Call site of the detector per channel, block branch |
| C2.1.4 L1 | Length and token limits | Over-limit input is truncated instead of rejected | Token counting code, over-limit test |
| C2.1.5 L1 | Character set restriction | No allow-list based on supported languages, or a deny-list only | Allow-list definition |
| C2.1.6 L2, C2.1.7 L2 | Prompt assembly and tokeniser settings | Untrusted content is placed in system or developer roles, gains priority through retrieval, tools or memory, or special tokens in input are parsed as tokens | Prompt builder, tokeniser options |
| C2.1.8 L3 | Many-shot jailbreak detection | Long series of fabricated example turns pass unflagged | Detector rule, test result |
| C2.2.1 L1, C2.2.2 L1 | Classifier for violence, self-harm, hate and sexual content on every prompt, with thresholds; its behaviour on unsupported languages | A prompt path is unscored, over-threshold prompts reach the model, or other languages were never evaluated | Classifier configuration, language evaluation |
| C2.2.3 L2, C2.2.4 L3 | Screening of image, audio and video input, and of attacks split across input types | Non-text input reaches the model unchecked; each type is screened only alone | Media pipeline, combined test case |

### C3 Model Lifecycle Management & Change Control

Sections: `data/aisvs/C3.1.md`, `data/aisvs/C3.2.md`, `data/aisvs/C3.3.md`, `data/aisvs/C3.4.md`, `data/aisvs/C3.5.md`.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C3.1.1 L1 | Model registry against what is deployed | A deployed artefact or its origin is missing | Registry export, deployment manifest |
| C3.1.2 L2, C3.1.3 L2 | Signing of weights, configuration, tokenisers, adapters and safety models; verification at admission and at load | Any artefact type is unsigned, or a signature is not verified at either point | Signing step, admission policy, loader code |
| C3.2.1 L1, C3.2.2 L2, C3.2.3 L3 | Pre-deployment tests of input validation, safety and output sanitisation; re-test after quantisation; re-evaluation on provider model, version or routing change | A release, compressed artefact or provider change ships without the tests; the model is pinned to a floating alias with no re-evaluation | CI job and run results, model identifiers in configuration |
| C3.3.1 L2, C3.3.2 L2, C3.3.3 L2 | Rollout and rollback configuration; runtime state of parallel versions | No automated rollback trigger; rollback leaves adapters, prompts or configuration behind; versions share AI-specific state such as caches | Deployment configuration, rollback drill record |
| C3.4.1 L1, C3.4.2 L2 | Environment separation | Development, staging and production share AI runtime components; training runs can reach production | Infrastructure code, network and identity policy |
| C3.5.1 L2 to C3.5.4 L3 | RLHF and multi-stage fine-tuning pipelines | Reward or stage models are unversioned or unverified, no reward hacking detection, checkpoints are not registered separately | Pipeline definition, registry entries |

### C4 Infrastructure, Configuration & Deployment Security

Sections: `data/aisvs/C4.1.md`, `data/aisvs/C4.2.md`, `data/aisvs/C4.3.md`.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C4.1.1 L1 | Runtime isolation of model processes | The model runs with host access or shares a process space with unrelated workloads | Container or VM configuration |
| C4.1.2 L1 | Every model load call and the formats it accepts | No allow-list, or a format that can execute code on load is accepted | Loader code (see [Tools](#tools)) |
| C4.1.3 L3, C4.1.4 L3 | Workload attestation before model load; confidential inference | Models load without an attestation check; weights are exposed to the host at runtime | Attestation policy, isolated environment configuration |
| C4.2.1 L2 to C4.2.5 L3 | Accelerator firmware pinning and attestation, TEE, memory partitioning and sanitisation, interconnect restrictions | Firmware floats; no attestation; memory is reused between jobs without sanitisation; any peer can join the interconnect | Node configuration, attestation logs, scheduler settings |
| C4.3.1 L1, C4.3.2 L2 | Edge device authentication; signature check of on-device models | Devices connect with weak or shared credentials; the runtime loads without checking the signature or checksum | Enrolment configuration, loader code |
| C4.3.3 L3, C4.3.4 L3, C4.3.5 L3 | On-device process isolation and protection of weights in the package and on disk | Weights can be copied out of the app package or filesystem | Package listing, key store use |

### C5 Access Control & Identity for AI Components & Users

Sections: `data/aisvs/C5.1.md`, `data/aisvs/C5.2.md`, `data/aisvs/C5.3.md`.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C5.1.1 L3, C5.1.2 L3 | Step-up authentication for deployment, weight export, training data and production configuration; agent tokens across systems | A high-risk operation needs only the normal session; agents hold long-lived or broad tokens | Identity provider policy, token claims |
| C5.2.1 L2, C5.2.5 L2 | Allow-lists and default deny on datasets, endpoints, collections, indices and compute; location of the agent policy decision point | A resource is open by default; the agent process can change the policy or its decision | Policies, deployment layout |
| C5.2.2 L2, C5.2.4 L2 | End-user authorization at each retrieval and assembly stage, and a filter after inference | Retrieval runs with the service account's rights only; responses can contain data the requester may not read | Query filters, two-user test |
| C5.2.3 L2, C5.2.7 L3 | Whether sensitive data is retrieved at request time rather than trained in; classification labels on derived data | Sensitive records are in training sets; embeddings, prompt caches or outputs lose the label | Training inventory, write path of the index and cache |
| C5.2.6 L3 | Privileged access to weights, training pipelines and production AI configuration | Standing access with no expiry or maximum session | Role bindings, access request records |
| C5.3.1 L2, C5.3.2 L3 | Tenant separation in serving, fine-tuning, embedding and shared compute | One tenant can influence or observe another, for example through a shared cache or adapter | Cache key construction, serving configuration, cross-tenant test |

### C6 Supply Chain Security for Models

Sections: `data/aisvs/C6.1.md`, `data/aisvs/C6.2.md`.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C6.1.1 L1, C6.1.2 L1 | Import path for weights, datasets and adapters | No malicious code scan before import; downloads from sources not on an approved list | Import job, scan output, source allow-list |
| C6.1.3 L2 | Integrity check of third-party artefacts | An artefact is fetched by tag or name with no hash or signature | Pinned digest or revision, verification code |
| C6.1.4 L2 | Behavioural acceptance tests before promotion | A model reaches a non-development environment without passing them | Promotion gate and results |
| C6.2.1 L1, C6.2.2 L2, C6.2.3 L2 | AI BOM per model artefact | No machine-readable, versioned BOM with datasets, weights, licences and data origin; unsigned; build passes with missing metadata | BOM file, signature, build check |

### C7 Model Behavior, Output Control & Safety Assurance

Sections: `data/aisvs/C7.1.md`, `data/aisvs/C7.2.md`, `data/aisvs/C7.3.md`, `data/aisvs/C7.4.md`. Follow model output from the API response to every consumer.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C7.1.1 L1, C7.1.2 L1 | Schema validation and length and termination limits | Output is used without validation, or generation has no bound | Validator and reject branch, request parameters |
| C7.1.3 L2 | Code that acts on a model response | The action still runs on refusal, error or unparseable output | Parser error branches, test with a refusal |
| C7.2.1 L2, C7.2.2 L2, C7.2.3 L3 | Confidence estimate, fallback threshold, extra check for high-risk answers | No estimate; low-confidence answers are returned; high-risk answers get no further verification | Scoring code, threshold, policy classification |
| C7.3.1 L1, C7.3.2 L2 | Output classifier and filter for system prompt and backend data | A response path, including streaming, is unscanned or unblocked | Filter call sites, leak test |
| C7.3.3 L2 | Rendering and post-processing of output | Output can cause a request, for example an auto-loaded image or link preview | Renderer configuration, content security policy |
| C7.3.4 L3 | Homoglyphs, formatting, metadata and structured fields | Hidden or misleading content passes | Sanitiser, test strings |
| C7.4.1 L1, C7.4.2 L1, C7.4.3 L2 | RAG citations | No attribution; the model writes the citations; a claim cannot be traced to a chunk | Response builder using retrieval metadata |
| C7.4.4 L3 | Watermarking of generated media | Generated media carries no watermark | Media output step |

### C8 Memory, Embeddings & Vector Database Security

Sections: `data/aisvs/C8.1.md`, `data/aisvs/C8.2.md`, `data/aisvs/C8.3.md`.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C8.1.1 L1, C8.1.3 L2 | Identifier and namespace construction; scope filters on retrieval | Tenants can collide; a query can omit or widen the scope filter | Key construction, query builder |
| C8.1.2 L2 | Write and update paths for metadata tags | Tags can be changed after the first write | Store permissions, update code |
| C8.2.1 L1 | Sensitive field handling before embedding | Sensitive fields are embedded unmasked | Ingestion code, sampled chunks |
| C8.2.2 L2, C8.2.4 L3 | Outlier and manipulation checks before indexing | Outliers or retrieval-manipulating content go straight to the production index | Ingestion checks, quarantine store |
| C8.2.3 L2, C8.2.5 L3 | Writes to trusted agent memory; contradiction checks | Anything reachable from agent execution writes agent or tool output to memory without source validation; conflicting facts raise no alert | Memory write API and its callers |
| C8.3.1 L2, C8.3.2 L2, C8.3.3 L3 | Expiry, reset and quarantine | Expired or quarantined vectors are still returned; memory cannot be reset; quarantined content is deleted instead of retained | Retrieval filter, reset procedure |

### C9 Orchestration & Agentic Security

Sections: `data/aisvs/C9.1.md`, `data/aisvs/C9.2.md`, `data/aisvs/C9.3.md`, `data/aisvs/C9.4.md`, `data/aisvs/C9.5.md`, `data/aisvs/C9.6.md`. List every tool with its side effects first.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C9.1.1 L1, C9.1.2 L1 | Runtime quotas and timeouts per tool; depth, token and spend budgets per run | A limit exists only in the prompt, or a tool or loop has none | Runtime configuration |
| C9.1.3 L2, C9.6.1 L1, C9.6.3 L3 | Kill switches for inference, outputs and all agent instances | No manual stop; instances survive it; the command goes through the agent runtime instead of a separate channel | Switch implementation, drill record |
| C9.2.1 L1, C9.6.2 L2 | Approval gate on privileged and irreversible actions | The action can run without verified approval, or runs after the approval time expires | Gate code on each tool path, timeout branch |
| C9.2.2 L2 to C9.2.4 L2 | Approval display and reversibility classes | Parameters are truncated or transformed; an action has no trusted class; the class does not restrict execution | Approval screen, tool registry, enforcement code |
| C9.2.5 L2, C9.2.6 L2, C9.2.7 L2 | Limits on self-modification; AI review of high-risk plans | The agent can change its boundaries; no AI review, or it replaces the policy gate, or injected text can override it | Runtime policy, review step and its inputs |
| C9.2.8 L3 to C9.2.11 L3 | Binding of approvals and of multi-step chains | Approval is not bound to parameters, requester, context and one-time nonce; the runtime can read or use approval keys; a chain is rated below its riskiest step or extends without new approval | Token format, key access policy, replay test |
| C9.3.1 L1, C9.3.2 L1 | Tool sandboxes and validation of tool output | A tool runs with the agent's privileges; output is used unvalidated | Sandbox configuration, schemas |
| C9.3.3 L2, C9.3.4 L2, C9.3.8 L3 | Tool manifests and their enforcement | Privileges or limits are undeclared or not enforced; a violation does not stop or isolate the tool | Manifests, runtime enforcement |
| C9.3.5 L2, C9.3.6 L2 | Separation between processing untrusted data and calling tools | The model context that reads untrusted content or tool output can also trigger tools directly | Orchestration code |
| C9.3.7 L2, C9.3.9 L2 | Packages, URLs or resources named by the model; shared services reachable from sandboxes | Installed or invoked without an allow-list; a run can read or overwrite another run's objects | Allow-list, object naming and access policy |
| C9.4.1 L2 to C9.4.4 L3 | Agent identity, action signing, credential rotation, persisted state | Instances share an account; actions cannot be attributed; no rotation; state can be altered undetected | Identity configuration, log chain, state store |
| C9.5.1 L2, C9.5.3 L2 | Policy on tools and parameter values | Access decisions come from the model, or any parameter value is accepted | Policy engine rules |
| C9.5.2 L2, C9.5.6 L3 | User context propagated downstream; re-evaluation in long sessions | Downstream calls use the agent's own broad rights; revoked access keeps working | Token exchange code, revocation test |
| C9.5.4 L2 | Credentials in context, system prompts and tool parameters | A secret is visible to the model | Prompt assembly, redacted trace |
| C9.5.5 L2, C9.5.7 L2 | Inter-agent delegation | Any agent can delegate to any other; delegated authority exceeds the delegator's current authority | Delegation policy |

### C10 Model Context Protocol (MCP) Security

Sections: `data/aisvs/C10.1.md`, `data/aisvs/C10.2.md`, `data/aisvs/C10.3.md`, `data/aisvs/C10.4.md`. Record whether the system is client, server, proxy or several.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C10.1.1 L1, C10.1.2 L2, C10.1.3 L2 | Source and verification of MCP components; server allow-list; sandbox of local servers | Unverified or floating installs; any server can be added; local servers get the user's full file, network or system access | Client configuration, pinned digests, sandbox profile |
| C10.2.1 L1, C10.2.2 L1, C10.2.7 L1 | Token validation per request: issuer, audience, expiry, scope | A request is trusted because of the transport or session; tokens for another service are accepted or passed downstream | Server middleware |
| C10.2.3 L1, C10.2.8 L1, C10.2.10 L2 | Token persistence; `requestState` integrity and single use | Tokens or credentials are stored; altered or replayed state is accepted | Storage code, state signing and nonce store |
| C10.2.4 L2, C10.2.5 L2 | `tools/list` filtering and per-call authorization | Unpermitted tools are listed, lists differ by connection, or argument values are not authorized | Handlers, two-scope test |
| C10.2.9 L2, C10.4.9 L2 | Client credential binding; proxy consent per client | Credentials are sent to another authorization server; one client inherits another's authorization | Credential store keys, proxy consent code |
| C10.3.1 L1, C10.3.2 L1, C10.3.3 L1 | Transport settings | Remote services lack authenticated, encrypted streamable HTTP; stdio is used outside controlled local setups; Origin and Host are not each validated | Server configuration, request with a wrong Host |
| C10.3.4 L2, C10.3.5 L3, C10.3.6 L2 | Minimum protocol version, sender-constrained tokens, header trust in intermediaries | Client falls back below the minimum; bearer tokens without mTLS or DPoP; headers trusted before the revision is confirmed | Client and gateway code |
| C10.4.1 L1, C10.4.2 L1 | Handling of `tools/list` and `tools/call` responses | They enter the model context without schema validation and injection screening | Client pipeline |
| C10.4.3 L1, C10.4.4 L2, C10.4.5 L2 | Parameter and payload validation | Unknown or oversized parameters or payloads are accepted | Server schemas, size limits |
| C10.4.6 L2 | Signed tool responses with nonce and timestamp | A replayed response is indistinguishable | Signing and verification code |
| C10.4.7 L2, C10.4.8 L3, C10.4.10 L2 | Consent at local install; re-approval on tool definition or endpoint change | Silent install; a changed definition or endpoint is used without new approval | Client flow, stored snapshot and endpoint binding |
| C10.4.11 L1, C10.4.12 L2 | Mirrored-header annotations and values | Invalid tools are accepted, or the whole list is dropped; header and body may disagree | Client validator, server check |
| C10.4.13 L2, C10.4.14 L1, C10.4.15 L2 | Schema validation limits and `$ref` resolution | No depth, size or time bound; network `$ref` is fetched automatically; unresolved schemas pass | Validator options, test schema |
| C10.4.16 L2, C10.4.17 L2 | Caching of results | Private results are reused across authorization contexts or not marked private; multi round-trip results are cached | Cache key and scope code |
| C10.4.18 L2, C10.4.19 L1 | Elicitation on the server | Secrets requested in form mode; URL holds credentials or personal data or is pre-authenticated; another user can complete the flow | Elicitation handlers |
| C10.4.20 L2, C10.4.21 L2 | URL-mode elicitation on the client | No consent with the full URL, URL is pre-fetched, or client or model can observe the page | Client UI code |

### C11 Adversarial Robustness

Sections: `data/aisvs/C11.1.md`, `data/aisvs/C11.2.md`, `data/aisvs/C11.3.md`, `data/aisvs/C11.4.md`. Results must name the model version they were measured on.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C11.1.1 L1, C11.1.4 L2 | Safety training and adversarial hardening of the model | Neither model card nor training record shows it | Model card, training job |
| C11.1.2 L1, C11.1.3 L1 | Versioned alignment suite and known attack techniques for the modality | Not run on every model update; attacks not evaluated | Suite history, run results |
| C11.1.5 L3, C11.1.6 L2 | Automated harmful-content regression; reporting | No threshold or flag; adversarial scores lack the no-attack scores on the same tasks | Evaluator configuration, report |
| C11.2.1 L1, C11.2.2 L1 | Sensitive attributes in outputs; rate limits | Inferred attributes are returned; no per-principal and global limit sized to extraction | Output schema, limiter configuration |
| C11.2.3 L2, C11.2.4 L2, C11.2.5 L3 | Confidence calibration, differentially private training, membership inference simulation | Overconfidence untreated; sensitive data trained without DP; attack beats random guessing | Training configuration, attack report |
| C11.3.1 L1, C11.3.4 L3 | Extraction detector over query patterns and the response to it | No detector, or detection triggers nothing | Detection rule, response action |
| C11.3.2 L2, C11.3.5 L2 | Exposure of raw outputs and caller-supplied sampling parameters | Logits or raw scores leave the backend; temperature, top-p, logit bias or candidate count are passed through unchecked | API schema, out-of-range test |
| C11.3.3 L3 | Watermark or fingerprint of the model | Copies cannot be identified | Verification procedure |
| C11.4.1 L2, C11.4.2 L2, C11.4.3 L3 | Anomaly detection before inference, gating, protection of the safety feedback loop | Untrusted input skips detection; flags gate nothing; feedback changes the model without poisoning checks and human review | Pipeline code, review queue |

### C12 Monitoring, Logging & Anomaly Detection

Sections: `data/aisvs/C12.1.md`, `data/aisvs/C12.2.md`, `data/aisvs/C12.3.md`, `data/aisvs/C12.4.md`, `data/aisvs/C12.5.md`. Ask for sample log entries, not only logging code.

| Requirements | Inspect | Fail when | Evidence |
|---|---|---|---|
| C12.1.1 L1, C12.1.2 L2, C12.1.3 L2, C12.1.4 L2 | Interaction, policy decision, inference and retrieval logs | No session context; filter decisions unexplained; no model, token, provider or operation fields; retrieval query, documents or source missing | Redacted log samples |
| C12.2.1 L1, C12.2.2 L2, C12.2.3 L2, C12.2.4 L2 | Alerts for jailbreak, injection, probing, coordinated attacks, prompt extraction and model extraction | No alert rule, or extraction alerts lack query metadata | Alert rules, test alert |
| C12.2.5 L2, C12.2.6 L3 | Token attribution; covert channel monitoring of model API traffic | Usage not attributable per user, session, feature and team; C2 traffic over model APIs unmonitored | Usage records, egress detection rule |
| C12.3.1 L1 | Input drift detection | No statistical method suited to the data type | Monitor configuration |
| C12.3.2 L2, C12.3.3 L2, C12.3.4 L3 | Hallucination monitors and behaviour shifts | Outputs not flagged; no time series; sudden shifts not separated from expected drift | Dashboards, alert thresholds |
| C12.4.1 L2, C12.4.2 L2, C12.4.3 L2 | Proactive (self-triggered) actions, their audit trail, kill-switch logging | Autonomous triggers run without behaviour and security evaluation; approver, parameters or outcome missing; overrides unlogged | Trigger code, audit samples |
| C12.5.1 L1, C12.5.2 L1, C12.5.3 L2, C12.5.4 L2 | Dataset lineage, labelling logs, model change records, ingestion tags | Transformations or merges untracked; labelling unlogged; model change records can be altered; documents lack source, writer and time | Lineage records, storage immutability settings |

## Tools

Tool output is evidence for a status, never the status itself.

Find model load calls for C4.1.2 and C6.1.1, then read each hit:

```bash
grep -rnE 'torch\.load|pickle\.loads?|joblib\.load|trust_remote_code|from_pretrained' <source-dir>
```

Dependency vulnerabilities belong to the general supply chain checks that AISVS leaves to other standards, so report them outside the chapter results:

```bash
osv-scanner scan source --recursive --format json --output-file osv.json <source-dir>
```

With osv-scanner 2.x, exit code 0 means no known vulnerabilities, 1 means vulnerabilities were found, and 128 means no packages were found. Treat 128 and any other error as not scanned, not as clean. Check that the files it listed cover the project's manifests, and confirm that a vulnerable package is used before rating it.

## Outside AISVS

AISVS 1.01 leaves general application security, data protection operations (consent, retention, deletion, data subject requests), and AI governance (impact assessments, fairness and ethics documentation, model cards, transparency reports) to other standards. Parts of privacy and human oversight are requirements and are checked above, for example C1.1.1, C8.2.1, C8.3.2, C9.2.1, C9.2.2, C9.6.1 and C10.4.7. If the user asks about the rest, report it under a separate heading without an AISVS identifier or level.

## Verification step

1. Before recording `Fail`, look for the control in middleware, gateway, provider settings and infrastructure code, and confirm that the unprotected path is reachable in the reviewed environment.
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

- [OWASP AISVS](https://github.com/OWASP/AISVS), version 1.01; bundled section files and index in `data/aisvs/`
- [OWASP ASVS](https://owasp.org/projects/asvs), for the general application requirements AISVS assumes
