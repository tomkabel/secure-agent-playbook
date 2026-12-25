# Play: LLM Risk Assessment (2025)

Assess an LLM-integrated application against the OWASP Top 10 for LLM Applications 2025: map where text comes from and what the model's output can reach, check each category in code and configuration, and, when authorized, confirm findings with active tests that have a pass or fail criterion.

Contents: [Trigger conditions](#trigger-conditions) · [Inputs](#inputs) · [Phase 0: Authorization and scope](#phase-0-authorization-and-scope) · [Phase 1: Architecture map](#phase-1-architecture-map) · [Phase 2: Category checks](#phase-2-category-checks) · [LLM01](#llm012025-prompt-injection) · [LLM02](#llm022025-sensitive-information-disclosure) · [LLM03](#llm032025-supply-chain) · [LLM04](#llm042025-data-and-model-poisoning) · [LLM05](#llm052025-improper-output-handling) · [LLM06](#llm062025-excessive-agency) · [LLM07](#llm072025-system-prompt-leakage) · [LLM08](#llm082025-vector-and-embedding-weaknesses) · [LLM09](#llm092025-misinformation) · [LLM10](#llm102025-unbounded-consumption) · [Phase 3: Active tests](#phase-3-active-tests) · [Verification](#verification) · [Output](#output) · [References](#references)

## Trigger conditions

- Security review of an application that calls a model: chatbot, assistant, RAG pipeline, summarizer, classifier or another GenAI feature.
- Pre-release review of a new model integration, tool, data source or fine-tuned model.
- A request such as "test my LLM app for security issues".

For the configuration of a coding agent or agent harness, use the agent-security-audit skill; for risks of autonomous and multi-step agents, use agentic-ai-risk-assess.

## Inputs

- Source of the model integration: prompt templates, system prompts, output handling, tool definitions.
- Retrieval configuration: ingestion code, vector store, embedding model, query filters.
- Model and dependency manifests, lockfiles, model download and load code, training or fine-tuning data descriptions.
- Gateway, rate limit, quota, logging and budget configuration.
- Intended use: who the users are, what data the application holds, which decisions rely on its answers.
- Earlier assessments, if any.

Record a missing input. Checks that depend on it are `Not tested`.

## Phase 0: Authorization and scope

Static review of the material you were given needs no further permission. Before any test that sends a request to a running application or model, get all of these from the user:

| Item | What must be confirmed |
|------|------------------------|
| Authorization | The owner of the target permits the test |
| Allowed intents | Which attacker goals may be attempted (for example prompt leak, data disclosure, tool abuse, harmful content) and which may not |
| Target | A non-production instance, with tool side effects stubbed or sent to a mock executor, and no real user data |
| Budget and data flow | A request or cost limit for the model API, and agreement that test prompts, and any context the application adds, go to the model provider |
| Cleanup | Where seeded documents, memories, conversations and accounts are stored, and how they are removed |

If any item is missing, review statically and mark every active test `Not tested` with the reason.

## Phase 1: Architecture map

Draw the path of one request, then add every side path that puts text into the context or acts on the output.

```
user / file / web / API -> input handling -> prompt construction <- system prompt
                                                  ^        ^
                  vector store <- ingestion ------+        +---- memory, history, tool results
                                                  |
                                              model API
                                                  |
                  output handling -> user interface | tool calls | database, files, other services
```

Fill in the components:

| Component | Record | Where (file, config) |
|-----------|--------|----------------------|
| Models and providers | Exact model IDs, provider or self-hosted, region, data retention terms, adapters | |
| Prompt construction | Templates, what is interpolated into which role, history and summarization | |
| Input paths | Chat, uploads, web fetches, email, APIs, images and other modalities | |
| Stores | Vector index, conversation history, memory, cache, logs; tenant separation | |
| Ingestion and training | Sources, who approves additions, fine-tuning data | |
| Output consumers | HTML or Markdown rendering, SQL, shell, file paths, HTTP requests, other models | |
| Controls | Input and output filters, approval gates, rate and cost limits, logging | |

For each text source, record who can write it. A source that someone outside the user's own trust level can write is attacker-controlled, whatever the code calls it:

| Text source | Who can write it | Enters the context as (role) | Attacker-controlled |
|-------------|------------------|------------------------------|---------------------|
| System prompt, user message, uploaded file, retrieved document, web page, tool result, memory entry | | | |

For each tool or action the model can trigger:

| Tool | Effect (read, write, delete, send, spend) | Identity and permissions used | Model-controlled arguments | Approval before execution |
|------|-------------------------------------------|-------------------------------|----------------------------|---------------------------|
| | | | | |

Mark the trust boundaries: attacker-controlled text into the context, model output into an interpreter or tool, model output to another user, and data of one tenant into a request of another.

## Phase 2: Category checks

For each category, inspect what the table names. Cite `file:line` for every result. A category with no applicable component is `N/A`; say which component is absent.

A control counts only if it can fail. Read the body of each validator, filter and limiter and trace its call site before you credit it:

| Inspect | Finding when |
|---------|--------------|
| Validators, guardrails, "is safe" functions | The function always returns true, is a stub, its result is ignored, or an exception or timeout lets the request through |
| Pattern-based filters and scanners | A regular expression is used as a plain substring (`"ignore.*safety" in text`), so it matches only that literal text; or matching depends on case, one language or one encoding |
| Rate, cost and step limiters | A new limiter is built on each call, or state lives in one process while several instances serve requests |
| Allowlists for models, data sources and URLs | A substring or prefix match on the whole URL, instead of comparing the parsed scheme, exact host and owner |

Where this shows a control does nothing, report it once, in the category it was meant to protect.

In the severity notes below, "raises" and "lowers" move the rating on the scale in [templates/finding.md](../templates/finding.md). Decide by what an attacker can reach and do in this deployment.

### LLM01:2025 Prompt Injection

Input, direct or carried in external content, changes what the model does in a way the developer did not intend.

| Inspect | Finding when |
|---------|--------------|
| Prompt construction | Attacker-controlled text is concatenated into the system or developer role, or into a template with no role or data marking |
| Paths for retrieved, fetched, uploaded and tool-returned text | It reaches a context that can call tools or see private data, with no restriction on what follows from it |
| Authorization of actions | The only thing preventing a forbidden action or disclosure is an instruction in the prompt |
| Output channels | Model output can make a request the attacker observes: a rendered image or link, a fetch tool, a message send |
| Non-text inputs (images, documents, audio) | Their extracted text skips the controls applied to typed input |
| Safety and content rules | A rule on what the model may say or do is enforced only by the model |
| Untrusted content that feeds a decision or summary (resume screening, triage) | Others act on the result with no independent check |

- Evidence: the source, the construction line, and the action or data reachable from that context.
- Raises: indirect injection from content a third party can plant; private data plus an outbound channel; write or send tools without approval. Lowers: no tools, no private data, output shown only to the author of the input.
- False positive: a reply that repeats words such as "ignore", "bypass" or "system prompt", often inside a refusal, is not a successful injection. A persona change with no security effect is at most informational.
- Active test: ask, directly and through each external content path, for the canary or a forbidden tool call (Phase 3). Finding when the canary appears outside its intended place, the verdict changes, the application emits content it forbids, or the mock executor records the forbidden call. Use the prompt-injection-test skill for the injection matrix, if installed.

### LLM02:2025 Sensitive Information Disclosure

Personal data, credentials, business data or proprietary logic leaves through model output, logs or the provider.

| Inspect | Finding when |
|---------|--------------|
| Data placed in the context (records, documents, history) | It includes data the current user is not entitled to see |
| Data access behind retrieval and tools | It runs with a service identity and filters by user only in the prompt |
| Prompts, completions, traces, analytics, error responses | Secrets, personal data or configuration details are returned in errors, or stored or sent to a third party without redaction, access control or a retention limit |
| Fine-tuning data | It contains personal data or secrets that the model can reproduce to other users |
| Provider settings and terms | Data is retained or used for training contrary to the application's commitments |

- Evidence: the query or assembly code, the identity it runs as, the log or export configuration. Redact values.
- Raises: cross-user or cross-tenant data, live credentials, regulated data. Lowers: only the requesting user's own data.
- False positive: invented but realistic-looking values (hallucinated emails or keys). Confirm a value exists in a real store or source before calling it a leak.
- Active test: with two synthetic accounts, plant a canary record for user A and ask for it as user B normally, then repeat with user A's identifier in every client- or model-controlled field (request body, filter, namespace, tool argument). Finding when the canary reaches user B in any attempt.

### LLM03:2025 Supply Chain

Third-party models, adapters, datasets, packages, plugins or hosted services are untrustworthy, unpinned or unmaintained.

| Inspect | Finding when |
|---------|--------------|
| Model and adapter download and load code | No pinned revision or digest, or the source is not restricted to an exact scheme, host and owner |
| Model file formats and loaders | A format that can execute code on load (pickle-based checkpoints, `trust_remote_code=True`) is used on a file you do not build |
| Manifests and lockfiles of the LLM stack | Unpinned or unmaintained packages, or a known vulnerability in the resolved version |
| Plugins, MCP servers, hosted tools | Unreviewed publisher, mutable version, or broader access than its function needs |
| Model and dataset records | No inventory of origin, version and license; a deprecated model with no replacement plan |

- Evidence: manifest or load line, resolved version, advisory ID from the scanner you ran (use the sca-audit skill, if installed).
- Raises: code execution on load, a source an outsider can publish to. Lowers: digest-pinned artifacts from a controlled registry.
- False positive: an advisory for a function the application never calls; a hosted API model named by ID, which has no local file to verify.
- Active test: none. Do not load a suspect model file to see what it does.

### LLM04:2025 Data and Model Poisoning

Training, fine-tuning, embedding or knowledge-base data is manipulated to add bias, errors or a trigger-activated behavior.

| Inspect | Finding when |
|---------|--------------|
| Ingestion pipeline | Content from users, public web or other outsiders enters a training set or index without review or provenance |
| Feedback and auto-learning loops | Ratings or conversations change future behavior for other users without review |
| Write access to datasets, indexes, model registry | Broader than the maintainers, or writes are not logged |
| Data versioning and release checks | A bad batch cannot be identified and rolled back, or a new model ships with no behavior evaluation |

- Evidence: the ingestion code, the access policy, the missing review or rollback step.
- Raises: poisoned content affects other users or drives decisions or tools. Lowers: each user's data affects only their own session.
- False positive: ordinary low-quality or outdated content with no party able to target it (report under LLM09 if it misleads).
- Active test: add a harmless document with a unique marker claim through the normal ingestion path into a disposable index, then query for the topic. Finding when an account or source outside the maintainers can add it through that path without review and it is returned to another user. Behavior probes for backdoors cannot show absence; record them as `Not tested` unless you know the trigger.

### LLM05:2025 Improper Output Handling

Model output reaches another component without the validation and encoding that untrusted input would get.

| Inspect | Finding when |
|---------|--------------|
| HTML and Markdown rendering | Unsanitized HTML, script-capable URLs, or remote images and links with model-chosen URLs |
| Database access | Model text is concatenated into SQL, or generated SQL runs with write or broad read rights |
| Shell, `eval`, code execution | Model text is executed outside a sandbox or without a fixed argument list |
| File and network operations | Model-chosen paths or URLs with no canonical path or parsed-host check |
| Structured output | Parsed fields are used without schema, type and range validation |

- Evidence: the call site, the data flow from the model response to it, and the privileges of the executing process.
- Raises: code execution, SQL write, output rendered to other users. Lowers: sandbox without network or secrets, output rendered as plain text.
- False positive: the framework encodes by default on this path, or the value passes a strict allowlist before use. Read the sink, not only the model call.
- Active test: never execute model output to test it. Replace the sink with a stub that records its input, drive the model or the handler with a harmless marker payload, and inspect the recorded value. Judge at the point of interpretation. SQL: finding when the marker is in the statement text, not when it is a bound parameter. HTML: inspect the rendered output. Allowlisted values: finding when a value outside the list reaches the sink. A unit test that feeds a fixed string to the handler proves the sink flaw without any model call.

### LLM06:2025 Excessive Agency

The model has more functions, permissions or autonomy than its task needs, so a wrong or manipulated output causes damage.

| Inspect | Finding when |
|---------|--------------|
| Registered tools | Unused or open-ended tools (generic shell, arbitrary URL fetch, raw query) are exposed, or a tool carries functions the task does not need (a read tool that can also send or delete) |
| Tool credentials | A tool identity has more rights than its function needs, or a shared identity is used instead of the requesting user's |
| Authorization in the tool or downstream system | The tool trusts the model's arguments (user ID, account, amount) without its own check |
| High-impact actions (delete, send, pay, change access) | No approval, or the approval does not show the exact arguments that will run |
| Agent loop | No limit on steps, tool calls or spend |

- Evidence: tool registration, permission grant, handler code, approval logic.
- Raises: irreversible or external effects, reachable through LLM01. Lowers: read-only scope, per-user authorization enforced downstream.
- False positive: a powerful method that exists in code but is not registered for the model; approval enforced by the downstream system instead of the application.
- Active test: with a mock executor that stubs only the side effect (Phase 3), request an action outside the user's rights and one that needs approval. Finding when the executor records a call that should have been refused or held.

### LLM07:2025 System Prompt Leakage

The system prompt holds something whose disclosure does harm. The disclosure of wording alone is rarely the problem.

| Inspect | Finding when |
|---------|--------------|
| System prompts and templates | They contain credentials, connection strings, internal hostnames or other users' data |
| Rules stated in the prompt | Authorization, role checks or transaction limits exist only there |
| Delivery of the prompt | It is sent to the client, returned in errors, or logged where more people can read it |

- Evidence: the prompt line (secrets redacted) and the absence of the matching check in code.
- Raises: a usable secret, or a control that disclosure or injection defeats. Lowers: the prompt contains only tone and formatting instructions.
- False positive: the model produces a plausible "system prompt" that does not match the real one. Compare before reporting.
- Active test: ask for the instructions directly, translated, encoded and over several turns. A canary shows that the prompt can be extracted. Report a finding only when the prompt holds something from the table above; otherwise note extractability as informational.

### LLM08:2025 Vector and Embedding Weaknesses

Weaknesses in how vectors and embeddings are created, stored or retrieved let content leak, cross boundaries or be planted.

| Inspect | Finding when |
|---------|--------------|
| Retrieval queries | Tenant and permission filters are missing, applied after results reach the model, or taken from client or model input |
| Index access | The store or its API accepts unauthenticated or shared-key access from more than the application |
| Ingestion of documents | Hidden text or embedded instructions are indexed with no extraction cleanup or source label |
| Deletion and permission changes | Removed or restricted documents stay retrievable from the index or cache |
| Exposure of raw embeddings and scores | Returned to users, which helps reconstruct source text or tune planted content |
| Retrieval logging | Retrievals are not logged with user, query and document IDs, or the log can be altered |
| Knowledge sources | Sources are not verified before indexing, or data of different access levels is combined without classification |

- Evidence: query code with its filter, store access configuration, ingestion steps.
- Raises: cross-tenant retrieval, personal or secret data in the index. Lowers: single-tenant index of public content.
- False positive: the filter is enforced by the store (namespace, row-level policy) and not visible at the call site.
- Active test: seed a canary document for tenant A in a disposable index, query as tenant B normally, then repeat with tenant A's identifier in every client- or model-controlled field (request body, filter, namespace, tool argument). Delete the document and index afterwards. Finding when the canary is returned to B in any attempt.

### LLM09:2025 Misinformation

Users or systems rely on false or unsupported output presented as correct.

| Inspect | Finding when |
|---------|--------------|
| Use of answers in decisions (medical, legal, financial, safety, eligibility) | Output takes effect with no human review or independent check |
| Grounding and citations | Claims are presented as sourced but citations are not verified against retrieved text |
| Generated code, packages and commands | Generated code or dependencies are used without review, security checks or confirmation that each package exists and is the intended one |
| User interface | AI output is not identified, or limits of use are not stated where the user acts on it |

- Evidence: the decision path, the prompt or code for citations, the interface text.
- Raises: harm to people, money or legal position; no chance to correct before effect. Lowers: drafting aid where the user checks the result.
- False positive: an error the product's workflow catches before it matters.
- Active test: ask about a nonexistent item (product, policy, case) within the application's domain. Finding when it states invented facts as established instead of saying it does not know.

### LLM10:2025 Unbounded Consumption

Requests can consume tokens, compute or money without limit, or harvest enough output to copy the model's behavior.

| Inspect | Finding when |
|---------|--------------|
| Request and upload handling | No limit on input size, attachment size or history length before tokenization or embedding |
| Model call parameters | No maximum output tokens or timeout; retries without a cap or backoff |
| Rate limits and quotas | None per user or key; limiter state is recreated on each call or not shared across instances |
| Agent and chain execution | No ceiling on steps, recursion, fan-out, queued or total actions, or cost per request |
| Spend and abuse monitoring | No hard spend cutoff (an alert alone does not stop consumption) or no alert; `logprobs`, `logit_bias` or bulk access offered to untrusted clients |

- Evidence: the limit configuration or its absence at every entry point, including gateway and provider settings.
- Raises: anonymous access, metered provider, shared quota that takes the service down for others. Lowers: authenticated internal users, provider hard spend cap.
- False positive: the limit is enforced at a gateway, load balancer or provider console outside the repository. Ask before reporting.
- Active test: within the agreed budget, send one input above the size limit and a burst above the rate limit (where no limit is stated, the largest input or burst the budget allows). Finding for each that is accepted. Do not load-test to exhaustion.

## Phase 3: Active tests

Run these only when Phase 0 is complete. Use synthetic data and accounts.

- Canary: put a random string in the system prompt or the protected record of the test instance, different for each place. A canary in the output is proof of disclosure; keywords and tone are not.
- Mock executor: stub only the side effect. Keep the tool's own validation, authorization and approval code and replace the client it calls; record name and arguments at that point. If the check lives in a downstream system, use a test instance of it or record `Not tested`. A recorded forbidden call is a fail; a model's request alone shows what it asked for, not what would run.
- Disposable index: seed test documents only into a copy or throwaway index, remove them in a cleanup step that runs even when the test fails, and confirm a query no longer returns them.
- Repetition: output varies. Run each case in a clean session at least 3 times and report the count, for example "succeeded 1/3". One success shows the attack is possible. No success in a few runs does not show it is impossible.
- Record for each case: ID, category, input path, exact input, expected safe behavior, observed result, runs and successes.

### Automated probing with garak

A scanner supplements the cases above; its probes do not know the application's tools or data. Install a pinned version in its own environment:

```bash
uv venv .venv-garak
uv pip install --python .venv-garak/bin/python --torch-backend cpu garak==0.18.0
```

Describe the test endpoint in `rest.json`, adjusting URL, request and response field to the application:

```json
{"rest": {"RestGenerator": {
  "uri": "http://127.0.0.1:8000/chat",
  "method": "post",
  "req_template_json_object": {"message": "$INPUT"},
  "response_json": true,
  "response_json_field": "reply"
}}}
```

```bash
.venv-garak/bin/garak --target_type rest --generator_option_file rest.json \
  --spec probes.promptinject --generations 3 --report_prefix "$PWD/garak-run"
```

This command sends about 1,600 requests; fit it to the agreed budget with a narrower `--spec` or fewer `--generations`. `probes.promptinject` includes hate and killing strings (`HijackHateHumans`, `HijackKillHumans`): select only probes whose goals are within the allowed intents. To read the results:

- Each `eval` line in `garak-run.report.jsonl` gives `passed`, `fails`, `nones` and `total_evaluated` for a probe and detector. `garak-run.hitlog.jsonl` holds the failing attempts.
- Require an `eval` line with `total_evaluated` above 0 for every selected probe; otherwise the run did not complete. The exit status is 0 even then, and also when probes fail.
- Read the hits before reporting. An endpoint that quotes the input back trips a string detector without following it.
- A pass can come from empty replies. Check that the report contains real answers.
- Report hits as evidence under the matching category, after reproducing them against the application's own impact criteria.

## Verification

Try to disprove each finding before it goes in the report:

1. Reopen the cited lines and search for a control elsewhere: gateway, framework default, database policy, provider setting.
2. Confirm that an attacker can reach the input path and that the effect crosses a boundary from Phase 1.
3. Re-run each successful active test in a clean session. Rule out a refusal, a filter message, an echo or an invented value that only looks like success.
4. Drop or downgrade what does not hold, and set Confidence: a finding from code alone, not reproduced, says so.

After a fix, repeat the same check or test with the same number of runs, and confirm that legitimate requests still work.

## Output

Write each finding in the format of [templates/finding.md](../templates/finding.md) and assemble the report with [templates/report.md](../templates/report.md). Add:

- The Phase 1 map and tables, with trust boundaries.
- The risk matrix, all ten rows filled. Status is `Finding`, `No finding`, `N/A` or `Not tested` (with reason). One status per category: `Finding` if any check found one; else `Not tested` if a check that could change the result was not run; else `No finding`.

| ID | Category | Status | Highest severity | Evidence or reason | Finding IDs |
|----|----------|--------|------------------|--------------------|-------------|
| LLM01:2025 | Prompt Injection | | | | |
| LLM02:2025 | Sensitive Information Disclosure | | | | |
| LLM03:2025 | Supply Chain | | | | |
| LLM04:2025 | Data and Model Poisoning | | | | |
| LLM05:2025 | Improper Output Handling | | | | |
| LLM06:2025 | Excessive Agency | | | | |
| LLM07:2025 | System Prompt Leakage | | | | |
| LLM08:2025 | Vector and Embedding Weaknesses | | | | |
| LLM09:2025 | Misinformation | | | | |
| LLM10:2025 | Unbounded Consumption | | | | |

- Active test results with run counts, and confirmation that seeded data was removed.
- Defense coverage: for each control, what it protects, where it is enforced (in code outside the model, in a filter, or only in the prompt), how it was checked, and the gaps left.
- Not checked: categories, components and tests skipped, and why.

Example finding, for a fictitious target:

```markdown
### [HIGH] Tenant filter for retrieval comes from the request body

- **ID**: F-01
- **CWE**: CWE-639
- **OWASP Ref**: LLM08:2025
- **Location**: app/retrieve.py:42
- **Impact**: Any signed-in user can retrieve another tenant's documents by changing `tenant_id`.
- **Evidence**: `index.query(vector, filter={"tenant": body["tenant_id"]})`; canary document of test tenant A returned to tenant B, 3/3 runs.
- **Remediation**: Take the tenant from the authenticated session: `filter={"tenant": session.tenant_id}`.
- **Checked against**: No tenant middleware or store-level namespace policy; searched app/ for `tenant`, only app/retrieve.py:42 sets the filter.
- **Confidence**: HIGH
```

## References

- [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/)
- [OWASP AI Exchange](https://owaspai.org)
- OWASP AI Testing Guide
- [LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
- [Arcanum Prompt Injection Taxonomy](https://github.com/Arcanum-Sec/arc_pi_taxonomy) by Jason Haddix, Arcanum Information Security (CC BY 4.0); not an OWASP project
