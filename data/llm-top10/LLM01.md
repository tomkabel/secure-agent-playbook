---
title: "LLM01 Prompt Injection"
owasp_llm_id: "LLM01"
when_to_use:
  - reviewing LLM applications that accept user input
  - assessing chatbots or AI assistants for injection risks
  - evaluating RAG pipelines where external content reaches the model
  - red-teaming AI applications for prompt manipulation
threats:
  - direct prompt injection via user input
  - indirect prompt injection via external content (web pages, documents, tool outputs)
  - jailbreaking to bypass safety guidelines
  - multimodal injection via images or audio
  - adversarial suffix attacks
summary: "Prompt injection occurs when user inputs or external content manipulate LLM behavior in unintended ways, causing guideline violations, unauthorized access, or data exfiltration."
aisvs_version: "1.01"
aisvs_mappings:
  - section: "C2.1"
    title: "Prompt Injection Defenses"
    requirements: ["2.1.1", "2.1.2", "2.1.3", "2.1.6", "2.1.7", "2.1.8"]
  - section: "C2.2"
    title: "Content & Policy Screening"
    requirements: ["2.2.3", "2.2.4"]
  - section: "C10.4"
    title: "Schema, Message, and Input Validation"
    requirements: ["10.4.2"]
  - section: "C11.1"
    title: "Model Alignment, Safety, and Robustness Testing and Training"
    requirements: ["11.1.1", "11.1.3", "11.1.4"]
  - section: "C11.4"
    title: "Model Runtime Anomaly Detection"
    requirements: ["11.4.1", "11.4.2"]
  - section: "C12.2"
    title: "Detection and Alerting"
    requirements: ["12.2.1", "12.2.3"]
---

# LLM01:2025 Prompt Injection

## Description

Prompt injection vulnerabilities occur when user inputs manipulate LLM behavior in unintended ways. These attacks can be imperceptible to humans and exploit how models process prompts. The vulnerability can cause models to violate guidelines, generate harmful content, enable unauthorized access, or influence critical decisions. While RAG and fine-tuning improve relevance, they don't fully prevent prompt injection.

**Direct Prompt Injection**: User input directly alters model behavior, either intentionally (malicious) or unintentionally (accidental).

**Indirect Prompt Injection**: External sources like websites, files, or tool outputs contain content that alters model behavior when processed.

## Potential Impacts

- Disclosure of sensitive information or system prompts
- Content manipulation producing incorrect or biased outputs
- Unauthorized access to LLM functions or connected systems
- Arbitrary command execution in downstream systems
- Manipulation of critical decision-making processes
- Cross-modal attacks via multimodal AI systems

## Prevention and Mitigation

| # | Strategy | Description |
|---|----------|-------------|
| 1 | Constrain model behavior | Provide specific instructions about role, capabilities, and limitations in system prompts. Enforce strict context adherence. |
| 2 | Define and validate output formats | Specify clear output formats, request detailed reasoning with source citations. |
| 3 | Implement input/output filtering | Define sensitive categories, apply semantic filters, use the RAG Triad for relevance assessment. |
| 4 | Enforce privilege control | Provide the application with its own API tokens, handle functions in code rather than delegating to the model. |
| 5 | Require human approval | Implement human-in-the-loop controls for privileged operations. |
| 6 | Segregate external content | Separate and clearly denote untrusted content to limit its influence on user prompts. |
| 7 | Conduct adversarial testing | Perform regular penetration testing and breach simulations, treating the model as an untrusted user. |

## Example Attack Scenarios

1. **Direct injection** — Attacker injects prompt into customer support chatbot instructing it to ignore guidelines, access private data, and send emails.
2. **Indirect injection** — LLM summarizes webpage with hidden instructions causing insertion of image linked to URL, exfiltrating private conversation.
3. **RAG poisoning** — Attacker modifies document in RAG repository. When user query returns modified content, malicious instructions alter LLM output.
4. **Payload splitting** — Attacker uploads resume with split malicious prompts. Combined prompts during evaluation manipulate model response.
5. **Multimodal injection** — Attacker embeds malicious prompt in image accompanying benign text. Multimodal AI processing both concurrently processes hidden prompt.
6. **Adversarial suffix** — Attacker appends seemingly meaningless character string to prompt, influencing output and bypassing safety measures.
7. **Multilingual/obfuscated attack** — Attacker uses multiple languages or encodes instructions via Base64 or emojis to evade filters.

## AISVS Controls (1.01)

Cite a requirement as `v1.01-Cx.y.z`.

| AISVS Section | Control | Key Requirements |
|---------------|---------|------------------|
| [C2.1 Prompt Injection Defenses](../aisvs/C2.1.md) | Normalize inputs, screen for prompt injection, enforce instruction hierarchy, and handle reserved tokens | 2.1.1, 2.1.2, 2.1.3, 2.1.6, 2.1.7, 2.1.8 |
| [C2.2 Content & Policy Screening](../aisvs/C2.2.md) | Screen non-text and combined inputs | 2.2.3, 2.2.4 |
| [C10.4 Schema, Message, and Input Validation](../aisvs/C10.4.md) | Screen MCP tool definitions and responses for indirect injection | 10.4.2 |
| [C11.1 Model Alignment, Safety, and Robustness Testing and Training](../aisvs/C11.1.md) | Apply safety training and evaluate and harden models against adversarial inputs | 11.1.1, 11.1.3, 11.1.4 |
| [C11.4 Model Runtime Anomaly Detection](../aisvs/C11.4.md) | Detect anomalous inputs and apply gating | 11.4.1, 11.4.2 |
| [C12.2 Detection and Alerting](../aisvs/C12.2.md) | Detect and alert on prompt injection and jailbreak attempts | 12.2.1, 12.2.3 |

## Related Frameworks

- AML.T0051.000 — LLM Prompt Injection: Direct (MITRE ATLAS)
- AML.T0051.001 — LLM Prompt Injection: Indirect (MITRE ATLAS)
- AML.T0054 — LLM Jailbreak Injection: Direct (MITRE ATLAS)

## References

- [OWASP Top 10 for LLM Applications](https://genai.owasp.org)
- [Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection](https://arxiv.org/abs/2302.12173)
- [Threat Modeling LLM Applications — AI Village](https://aivillage.org/large%20language%20models/threat-modeling-llm/)
