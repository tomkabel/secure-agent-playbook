# OWASP Top 10 for LLM Applications — Reference Data

10 structured risk files sourced from the [OWASP Top 10 for Large Language Model Applications v2.0](https://genai.owasp.org) (2025 edition).

## Source & License

Content is derived from the [OWASP www-project-top-10-for-large-language-model-applications](https://github.com/OWASP/www-project-top-10-for-large-language-model-applications) repository. OWASP materials are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## File Format

Each file has YAML frontmatter with:

```yaml
---
title: "LLM01 Prompt Injection"
owasp_llm_id: "LLM01"
when_to_use:                          # Task-matching triggers
  - reviewing LLM applications that accept user input
  - assessing chatbots for injection risks
threats:                              # Relevant threat categories
  - direct prompt injection via user input
  - indirect prompt injection via external content
summary: "Brief description of the risk."
aisvs_version: "1.01"
aisvs_mappings:                       # OWASP AISVS 1.01 controls
  - section: "C2.1"
    title: "Prompt Injection Defenses"
    requirements: ["2.1.1", "2.1.2", "2.1.3"]
---
```

Followed by the risk description, common examples, prevention/mitigation table, AISVS controls table, attack scenarios, related frameworks, and references.

## Usage in Skills

### LLM Risk Assessment (`/llm-risk-assess`)

When assessing an LLM application, reference specific risk IDs:

```markdown
- **OWASP Ref**: LLM01 Prompt Injection
```

### Task-Based Lookup

Use the `when_to_use` frontmatter to match tasks to relevant LLM risks. For example, if reviewing code that renders LLM output in a web page, check:
- `LLM05` — Improper Output Handling
- `LLM01` — Prompt Injection (indirect injection via output)

### Agent Security Audit

Cross-reference with the agent security audit skill:
- `LLM06` — Excessive Agency (tool overpermissioning)
- `LLM01` — Prompt Injection (via tool outputs and MCP resources)
- `LLM07` — System Prompt Leakage (CLAUDE.md and system prompt review)

## Risk Index

| ID | Risk | Key Concern |
|----|------|-------------|
| [LLM01](LLM01.md) | Prompt Injection | Direct and indirect manipulation of LLM behavior |
| [LLM02](LLM02.md) | Sensitive Information Disclosure | PII, credentials, or proprietary data in outputs |
| [LLM03](LLM03.md) | Supply Chain | Poisoned models, vulnerable dependencies, LoRA adapters |
| [LLM04](LLM04.md) | Data and Model Poisoning | Training data manipulation, backdoors, sleeper agents |
| [LLM05](LLM05.md) | Improper Output Handling | XSS, SQLi, RCE via unsanitized LLM output |
| [LLM06](LLM06.md) | Excessive Agency | Overpermissioned tools, missing human-in-the-loop |
| [LLM07](LLM07.md) | System Prompt Leakage | Credentials or business logic in extractable prompts |
| [LLM08](LLM08.md) | Vector and Embedding Weaknesses | RAG poisoning, tenant isolation, embedding inversion |
| [LLM09](LLM09.md) | Misinformation | Hallucination, fabricated references, package squatting |
| [LLM10](LLM10.md) | Unbounded Consumption | DoS, denial of wallet, model extraction |

## OWASP AISVS Cross-Reference

Each LLM risk file includes `aisvs_mappings` in the YAML frontmatter linking to specific [OWASP AI Security Verification Standard (AISVS)](https://github.com/OWASP/AISVS) 1.01 controls. The section files are in [`data/aisvs/`](../aisvs/README.md).

### AISVS Coverage by LLM Risk

| LLM Risk | Primary AISVS Chapters |
|----------|----------------------|
| LLM01 Prompt Injection | C2 (Input Validation), C11 (Adversarial Robustness), C12 (Monitoring, Logging & Anomaly Detection) |
| LLM02 Sensitive Information Disclosure | C1 (Training Data Integrity & Traceability), C5 (Access Control & Identity for AI Components & Users), C7 (Model Behavior, Output Control & Safety Assurance), C8 (Memory, Embeddings & Vector Database Security), C11 (Adversarial Robustness) |
| LLM03 Supply Chain | C3 (Model Lifecycle Management & Change Control), C6 (Supply Chain Security for Models) |
| LLM04 Data and Model Poisoning | C1 (Training Data Integrity & Traceability), C3 (Model Lifecycle Management & Change Control), C11 (Adversarial Robustness), C12 (Monitoring, Logging & Anomaly Detection) |
| LLM05 Improper Output Handling | C2 (Input Validation), C7 (Model Behavior, Output Control & Safety Assurance), C9 (Orchestration & Agentic Security) |
| LLM06 Excessive Agency | C5 (Access Control & Identity for AI Components & Users), C9 (Orchestration & Agentic Security) |
| LLM07 System Prompt Leakage | C2 (Input Validation), C5 (Access Control & Identity for AI Components & Users), C7 (Model Behavior, Output Control & Safety Assurance), C9 (Orchestration & Agentic Security), C12 (Monitoring, Logging & Anomaly Detection) |
| LLM08 Vector and Embedding Weaknesses | C5 (Access Control & Identity for AI Components & Users), C8 (Memory, Embeddings & Vector Database Security), C12 (Monitoring, Logging & Anomaly Detection) |
| LLM09 Misinformation | C7 (Model Behavior, Output Control & Safety Assurance), C11 (Adversarial Robustness), C12 (Monitoring, Logging & Anomaly Detection) |
| LLM10 Unbounded Consumption | C2 (Input Validation), C7 (Model Behavior, Output Control & Safety Assurance), C9 (Orchestration & Agentic Security), C11 (Adversarial Robustness), C12 (Monitoring, Logging & Anomaly Detection) |

### AISVS Chapter Index

| Chapter | Title | Mapped From |
|---------|-------|-------------|
| C1 | Training Data Integrity & Traceability | LLM02, LLM04 |
| C2 | Input Validation | LLM01, LLM05, LLM07, LLM10 |
| C3 | Model Lifecycle Management & Change Control | LLM03, LLM04 |
| C4 | Infrastructure, Configuration & Deployment Security | *(none)* |
| C5 | Access Control & Identity for AI Components & Users | LLM02, LLM06, LLM07, LLM08 |
| C6 | Supply Chain Security for Models | LLM03 |
| C7 | Model Behavior, Output Control & Safety Assurance | LLM02, LLM05, LLM07, LLM09, LLM10 |
| C8 | Memory, Embeddings & Vector Database Security | LLM02, LLM08 |
| C9 | Orchestration & Agentic Security | LLM05, LLM06, LLM07, LLM10 |
| C10 | Model Context Protocol (MCP) Security | *(none)* |
| C11 | Adversarial Robustness | LLM01, LLM02, LLM04, LLM09, LLM10 |
| C12 | Monitoring, Logging & Anomaly Detection | LLM01, LLM04, LLM07, LLM08, LLM09, LLM10 |

## Updating

To refresh from upstream:

```bash
# Check for updates to the OWASP LLM Top 10 source
cd /tmp && git clone --depth 1 https://github.com/OWASP/www-project-top-10-for-large-language-model-applications.git
ls /tmp/www-project-top-10-for-large-language-model-applications/2_0_vulns/
```

Then update individual files as needed, preserving the YAML frontmatter format.
