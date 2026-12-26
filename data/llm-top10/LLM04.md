---
title: "LLM04 Data and Model Poisoning"
owasp_llm_id: "LLM04"
when_to_use:
  - reviewing training data pipelines for integrity risks
  - evaluating fine-tuning processes that use external data
  - assessing RAG knowledge bases for poisoning vectors
  - auditing model integrity and backdoor risks
threats:
  - training data manipulation introducing backdoors or biases
  - split-view and frontrunning data poisoning
  - sleeper agent models with dormant triggers
  - RAG knowledge base poisoning
  - malicious model serialization
summary: "Data poisoning manipulates training data across pre-training, fine-tuning, and embedding stages to introduce vulnerabilities, backdoors, or biases — including 'sleeper agent' models that remain dormant until triggered."
aisvs_version: "1.01"
aisvs_mappings:
  - section: "C1.1"
    title: "Training Data Origin & Data Security"
    requirements: ["1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5"]
  - section: "C1.2"
    title: "Data Labeling and Annotation Security"
    requirements: ["1.2.1", "1.2.2"]
  - section: "C1.3"
    title: "Training Data Quality and Security Assurance"
    requirements: ["1.3.1", "1.3.2", "1.3.4", "1.3.5"]
  - section: "C3.1"
    title: "Model Authorization & Integrity"
    requirements: ["3.1.1", "3.1.2", "3.1.3"]
  - section: "C3.4"
    title: "Secure Development Practices"
    requirements: ["3.4.2"]
  - section: "C3.5"
    title: "Pipeline Fine-Tuning"
    requirements: ["3.5.1", "3.5.3"]
  - section: "C6.1"
    title: "Model Artifact Integrity"
    requirements: ["6.1.2", "6.1.3", "6.1.4"]
  - section: "C11.4"
    title: "Model Runtime Anomaly Detection"
    requirements: ["11.4.1", "11.4.2", "11.4.3"]
  - section: "C12.5"
    title: "Training Data & Model Lifecycle Audit"
    requirements: ["12.5.1", "12.5.2", "12.5.3", "12.5.4"]
---

# LLM04:2025 Data and Model Poisoning

## Description

Data poisoning involves manipulating training data across pre-training, fine-tuning, embedding, and transfer learning stages to introduce vulnerabilities, backdoors, or biases. This integrity attack compromises model security, performance, and ethical behavior. External data sources pose particular risks, and distributed models may contain malware through malicious serialization techniques. Poisoning can implement backdoors that remain dormant until triggered, effectively creating "sleeper agent" models.

## Common Examples

1. **Split-view / frontrunning poisoning** — Malicious actors introduce harmful data using techniques that achieve biased outputs
2. **Direct content injection** — Harmful content injected during training compromises output quality
3. **User-contributed sensitive data** — Users unknowingly introduce sensitive or proprietary information during interactions
4. **Unverified training data** — Insufficient vetting increases risks of biased or erroneous outputs
5. **Insufficient resource restrictions** — Unrestricted data access allows ingestion of unsafe data

## Prevention and Mitigation

| # | Strategy | Description |
|---|----------|-------------|
| 1 | Track data origins | Use OWASP CycloneDX or ML-BOM tools for provenance tracking. |
| 2 | Vet data vendors | Rigorously vet vendors and validate outputs against trusted sources. |
| 3 | Sandboxing | Implement strict sandboxing and anomaly detection to filter adversarial data. |
| 4 | Targeted fine-tuning | Tailor models through specific fine-tuning datasets for defined objectives. |
| 5 | Infrastructure controls | Prevent unintended data source access. |
| 6 | Data version control | Use DVC to track dataset changes and detect manipulation. |
| 7 | Vector database separation | Store user-supplied information in vector databases for adjustment without full retraining. |
| 8 | Red team campaigns | Conduct adversarial testing, including federated learning approaches. |
| 9 | Monitor training loss | Watch for poisoning signs using thresholds for anomaly detection. |
| 10 | RAG grounding | Integrate RAG and grounding techniques during inference to reduce risks. |

## Example Attack Scenarios

1. **Training data manipulation** — Attackers manipulate training data to bias model outputs and spread misinformation.
2. **Toxic data propagation** — Unfiltered toxic data produces harmful outputs that propagate dangerous information.
3. **Falsified training documents** — Malicious actors introduce falsified documents, causing inaccurate model outputs.
4. **Backdoor triggers** — Poisoning techniques embed triggers enabling authentication bypass, data exfiltration, or hidden command execution.

## AISVS Controls (1.01)

Cite a requirement as `v1.01-Cx.y.z`.

| AISVS Section | Control | Key Requirements |
|---------------|---------|------------------|
| [C1.1 Training Data Origin & Data Security](../aisvs/C1.1.md) | Select training fields, inventory sources, verify integrity and watermark datasets | 1.1.1, 1.1.2, 1.1.3, 1.1.4, 1.1.5 |
| [C1.2 Data Labeling and Annotation Security](../aisvs/C1.2.md) | Restrict annotation changes and protect labeling artifacts | 1.2.1, 1.2.2 |
| [C1.3 Training Data Quality and Security Assurance](../aisvs/C1.3.md) | Detect poisoning and check automatic labels and training data | 1.3.1, 1.3.2, 1.3.4, 1.3.5 |
| [C3.1 Model Authorization & Integrity](../aisvs/C3.1.md) | Track, sign and verify deployed model artifacts | 3.1.1, 3.1.2, 3.1.3 |
| [C3.4 Secure Development Practices](../aisvs/C3.4.md) | Keep training environments isolated from production | 3.4.2 |
| [C3.5 Pipeline Fine-Tuning](../aisvs/C3.5.md) | Version and verify models used in RLHF and verify each stage output before reuse | 3.5.1, 3.5.3 |
| [C6.1 Model Artifact Integrity](../aisvs/C6.1.md) | Check sources, artifact integrity and model behavior before adoption | 6.1.2, 6.1.3, 6.1.4 |
| [C11.4 Model Runtime Anomaly Detection](../aisvs/C11.4.md) | Gate anomalous inputs and screen feedback for poisoning with human review | 11.4.1, 11.4.2, 11.4.3 |
| [C12.5 Training Data & Model Lifecycle Audit](../aisvs/C12.5.md) | Log dataset lineage, labeling and model changes, and tag ingested documents | 12.5.1, 12.5.2, 12.5.3, 12.5.4 |

## Related Frameworks

- AML.T0018 — Backdoor ML Model (MITRE ATLAS)
- ML07:2023 — Transfer Learning Attack (OWASP ML Security Top 10)

## References

- [OWASP Top 10 for LLM Applications](https://genai.owasp.org)
- [Sleeper Agents: Training Deceptive LLMs that Persist Through Safety Training — Anthropic](https://arxiv.org/abs/2401.05566)
- [Poisoning Language Models During Instruction Tuning](https://arxiv.org/abs/2305.00944)
