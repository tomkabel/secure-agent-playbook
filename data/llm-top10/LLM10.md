---
title: "LLM10 Unbounded Consumption"
owasp_llm_id: "LLM10"
when_to_use:
  - reviewing LLM API configurations for rate limiting and cost controls
  - assessing LLM applications for denial of service risks
  - evaluating model API exposure for extraction or replication attacks
  - auditing cloud-deployed LLMs for resource consumption controls
threats:
  - denial of service via resource-intensive queries
  - denial of wallet via cost exploitation in pay-per-use models
  - model extraction through systematic API querying
  - context window overflow causing excessive computation
  - side-channel attacks extracting model architecture details
summary: "Unbounded consumption occurs when LLM applications permit excessive inferences without rate limiting, cost controls, or resource management — enabling denial of service, denial of wallet, and model extraction attacks."
aisvs_version: "1.01"
aisvs_mappings:
  - section: "C2.1"
    title: "Prompt Injection Defenses"
    requirements: ["2.1.4"]
  - section: "C7.1"
    title: "Output Format Enforcement"
    requirements: ["7.1.2"]
  - section: "C9.1"
    title: "Execution Budgets, Loop Control, and Circuit Breakers"
    requirements: ["9.1.1", "9.1.2", "9.1.3"]
  - section: "C9.6"
    title: "Shutdown and Graceful Degradation"
    requirements: ["9.6.1"]
  - section: "C10.4"
    title: "Schema, Message, and Input Validation"
    requirements: ["10.4.3", "10.4.5", "10.4.13"]
  - section: "C11.2"
    title: "Membership-Inference and Model-Inversion Mitigation"
    requirements: ["11.2.2"]
  - section: "C11.3"
    title: "Model-Extraction Defense"
    requirements: ["11.3.1", "11.3.3", "11.3.4", "11.3.5"]
  - section: "C12.2"
    title: "Detection and Alerting"
    requirements: ["12.2.4", "12.2.5"]
---

# LLM10:2025 Unbounded Consumption

## Description

This vulnerability describes how LLM applications permit excessive, uncontrolled inferences, creating risks including denial of service, financial losses, model theft, and degraded performance. The computational intensity of LLMs, particularly in cloud settings, makes them susceptible to resource exploitation.

## Common Examples

1. **Variable-length input flood** — Overwhelming systems with numerous inputs of varying sizes to deplete resources
2. **Denial of wallet (DoW)** — Initiating high volumes of operations to exploit cost-per-use pricing models
3. **Continuous input overflow** — Sending inputs exceeding context windows causing excessive computation
4. **Resource-intensive queries** — Submitting demanding queries with complex language patterns
5. **Model extraction via API** — Using carefully crafted inputs to replicate or create shadow models
6. **Functional model replication** — Generating synthetic training data to fine-tune equivalent models
7. **Side-channel attacks** — Exploiting input filtering to harvest model weights and architecture details

## Prevention and Mitigation

| # | Strategy | Description |
|---|----------|-------------|
| 1 | Input validation | Implement strict input validation with reasonable size limits. |
| 2 | Restrict logits | Limit exposure of logits and logprobs in API responses. |
| 3 | Rate limiting | Apply rate limiting and per-user quotas on requests. |
| 4 | Resource management | Monitor and manage resource allocation dynamically. |
| 5 | Timeouts | Set timeouts and throttle resource-intensive operations. |
| 6 | Sandboxing | Restrict LLM access to external resources. |
| 7 | Monitoring | Deploy comprehensive logging, monitoring, and anomaly detection. |
| 8 | Watermarking | Implement watermarking frameworks for unauthorized use detection. |
| 9 | Graceful degradation | Design systems to degrade gracefully under heavy load. |
| 10 | Access controls | Enforce strong RBAC and least privilege principles. |
| 11 | Model inventory | Maintain centralized ML model inventory with governance workflows. |

## Example Attack Scenarios

1. **Uncontrolled input size** — Large inputs cause memory exhaustion and system crashes.
2. **Repeated requests** — High-volume API requests deplete computational resources.
3. **Denial of wallet** — Excessive operations exploit pay-per-use pricing, causing unexpected costs.
4. **Model replication** — Attacker uses API to generate synthetic training data, cloning the model's capabilities.

## AISVS Controls (1.01)

Cite a requirement as `v1.01-Cx.y.z`.

| AISVS Section | Control | Key Requirements |
|---------------|---------|------------------|
| [C2.1 Prompt Injection Defenses](../aisvs/C2.1.md) | Reject input that exceeds context limits | 2.1.4 |
| [C7.1 Output Format Enforcement](../aisvs/C7.1.md) | Limit generated output length and enforce termination | 7.1.2 |
| [C9.1 Execution Budgets, Loop Control, and Circuit Breakers](../aisvs/C9.1.md) | Enforce per-tool and per-execution limits and support swarm shutdown | 9.1.1, 9.1.2, 9.1.3 |
| [C9.6 Shutdown and Graceful Degradation](../aisvs/C9.6.md) | Provide manual inference shutdown | 9.6.1 |
| [C10.4 Schema, Message, and Input Validation](../aisvs/C10.4.md) | Bound MCP request and validation costs and payload size | 10.4.3, 10.4.5, 10.4.13 |
| [C11.2 Membership-Inference and Model-Inversion Mitigation](../aisvs/C11.2.md) | Apply per-principal and global inference rate limits | 11.2.2 |
| [C11.3 Model-Extraction Defense](../aisvs/C11.3.md) | Detect and respond to model copying, fingerprint models and constrain untrusted decoding parameters | 11.3.1, 11.3.3, 11.3.4, 11.3.5 |
| [C12.2 Detection and Alerting](../aisvs/C12.2.md) | Log extraction-alert query metadata and attribute token usage | 12.2.4, 12.2.5 |

## Related Frameworks

- CWE-400 — Uncontrolled Resource Consumption
- CWE-770 — Allocation of Resources Without Limits or Throttling

## References

- [OWASP Top 10 for LLM Applications](https://genai.owasp.org)
- [Stealing Part of a Production Language Model](https://arxiv.org/abs/2403.06634)
- [Sponge Examples: Energy-Latency Attacks on Neural Networks](https://arxiv.org/abs/2006.03463)
